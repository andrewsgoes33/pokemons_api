"""
Agrega os ticks salvos pelo example-tick-by-tick-backtest-aspire (MarketData,
Storage:Provider = Csv) em candles de N minutos, num unico CSV pequeno.

Entrada: a pasta do ativo, por exemplo C:\\MarketDataStore\\F\\WINFUT, com um
arquivo por dia (yyyy-MM-dd.csv) e as colunas
Id,Ticker,Exchange,TimestampUtc,Price,Quantity,Type,BuyerId,SellerId.

Saida: um CSV com uma linha por candle:
data,hora,abertura,maxima,minima,fechamento,volume,vol_comprador,vol_vendedor,negocios
  - hora = horario de abertura do candle (HH:MM)
  - vol_comprador / vol_vendedor = contratos negociados com agressao de
    compra (Type = Buyer) / de venda (Type = Seller)

Uso (Python 3, sem bibliotecas extras):
  python agregar_ticks_candles.py C:\\MarketDataStore\\F\\WINFUT winfut_1min.csv
  python agregar_ticks_candles.py C:\\MarketDataStore\\F\\WINFUT winfut_5min.csv --minutos 5
"""
import argparse
import csv
import os
import sys
from datetime import datetime

# O repositorio grava as datas com cultura invariante (MM/dd/yyyy HH:mm:ss);
# os outros formatos ficam de reserva. A data do nome do arquivo desempata.
FORMATOS = [
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M:%S.%f",
]


def ler_data(texto, dia_arquivo):
    texto = texto.strip().rstrip("Z")
    if "." in texto and texto.rsplit(".", 1)[1].isdigit() and len(texto.rsplit(".", 1)[1]) > 6:
        base, frac = texto.rsplit(".", 1)
        texto = base + "." + frac[:6]
    for fmt in FORMATOS:
        try:
            d = datetime.strptime(texto, fmt)
        except ValueError:
            continue
        if d.strftime("%Y-%m-%d") == dia_arquivo:
            return d
    raise ValueError("data nao reconhecida: %r (arquivo %s)" % (texto, dia_arquivo))


def numero(texto):
    return float(texto.strip().replace(",", ".")) if texto.strip() else 0.0


def agregar_dia(caminho, dia, minutos):
    negocios = []
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        for linha in csv.DictReader(f):
            negocios.append((
                int(linha.get("Id") or 0),
                ler_data(linha["TimestampUtc"], dia),
                numero(linha["Price"]),
                numero(linha["Quantity"]),
                (linha.get("Type") or "").strip(),
            ))
    # ordem real dos negocios: horario e, no mesmo segundo, o Id sequencial
    negocios.sort(key=lambda n: (n[1], n[0]))
    candles = {}
    for _id, quando, preco, qtd, tipo in negocios:
        minuto_dia = quando.hour * 60 + quando.minute
        inicio = minuto_dia - minuto_dia % minutos
        c = candles.get(inicio)
        if c is None:
            c = candles[inicio] = [preco, preco, preco, preco, 0.0, 0.0, 0.0, 0]
        c[1] = max(c[1], preco)
        c[2] = min(c[2], preco)
        c[3] = preco
        c[4] += qtd
        if tipo == "Buyer":
            c[5] += qtd
        elif tipo == "Seller":
            c[6] += qtd
        c[7] += 1
    return candles


def main():
    p = argparse.ArgumentParser(description="Agrega ticks diarios em candles de N minutos.")
    p.add_argument("pasta", help="pasta do ativo, ex.: C:\\MarketDataStore\\F\\WINFUT")
    p.add_argument("saida", help="arquivo CSV de saida")
    p.add_argument("--minutos", type=int, default=1, help="tamanho do candle em minutos (padrao 1)")
    a = p.parse_args()

    arquivos = sorted(n for n in os.listdir(a.pasta) if n.lower().endswith(".csv"))
    if not arquivos:
        sys.exit("nenhum .csv em %s (o MarketData precisa estar com Storage:Provider = Csv)" % a.pasta)

    total = 0
    with open(a.saida, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(["data", "hora", "abertura", "maxima", "minima", "fechamento",
                    "volume", "vol_comprador", "vol_vendedor", "negocios"])
        for nome in arquivos:
            dia = nome[:-4]
            candles = agregar_dia(os.path.join(a.pasta, nome), dia, a.minutos)
            for inicio in sorted(candles):
                o, h, l, c, v, vc, vv, n = candles[inicio]
                w.writerow([dia, "%02d:%02d" % divmod(inicio, 60), o, h, l, c,
                            int(v), int(vc), int(vv), n])
            total += len(candles)
            print("%s: %d candles" % (dia, len(candles)))
    print("pronto: %d candles em %s" % (total, a.saida))


if __name__ == "__main__":
    main()
