"""Banamex y Azteca: solo cuentan los movimientos de la tabla de la cuenta.

PDFs generados al vuelo con el acomodo de los reales; todos los datos son inventados."""

import fitz
import pytest

from Scraping_Bancos_MX.Funciones_Azteca import Scrap_Estado_Azteca
from Scraping_Bancos_MX.Funciones_Banamex import Scrap_Estado_Banamex, TransactionsParser


def _pdf(ruta, *hojas):
    """Cada hoja es una lista de renglones; cada renglón, [(x derecha o izquierda, texto)].
    Los importes se alinean por la derecha, como en el estado real."""
    doc = fitz.open()
    for hoja in hojas:
        page = doc.new_page(width=612, height=792)
        for i, renglon in enumerate(hoja):
            for x, texto in renglon:
                if x > 300:
                    x -= fitz.get_text_length(texto, fontsize=8)
                page.insert_text((x, 100 + 14 * i), texto, fontsize=8)
    doc.save(ruta)
    return str(ruta)


# --- Banamex ----------------------------------------------------------------

CARATULA = [
    [(40, "Periodo del 1 al 31 de enero del 2026")],
    [(40, "(+) 1 Depósitos"), (280, "50.00")],
    [(40, "(-) 1 Retiros/Otros cargos"), (280, "30.00")],
]
ENCABEZADO = [(40, "FECHA"), (90, "CONCEPTO"), (391, "RETIROS"), (478, "DEPÓSITOS"), (561, "SALDO")]
DETALLE = [
    ENCABEZADO,
    [(90, "SALDO ANTERIOR"), (561, "100.00")],
    [(40, "02 ENE"), (90, "PAGO RECIBIDO DE PRUEBA"), (478, "50.00"), (561, "150.00")],
    [(40, "05 ENE"), (90, "PAGO INTERBANCARIO"), (391, "30.00"), (561, "120.00")],
]
RESUMEN_TARJETA = [
    [(40, "Resumen Operaciones Tarjeta")],
    [(40, "CONCEPTO"), (300, "CONSUMOS"), (561, "IMPORTE")],
    [(40, "VARIOS"), (561, "777.00")],
    [(40, "TOTAL GENERAL"), (561, "777.00")],
]
ACLARACIONES = [
    [(40, "Montos en Aclaración")],
    [(40, "Cargos en Aclaración")],
    [(40, "31 DIC"), (90, "Aclaración con Cuenta"), (391, "999.00"), (420, "EN PROCESO")],
]
AHORRO = [
    [(40, "AHORRO FACIL")],
    [(40, "(+) Depósitos"), (280, "20.00")],
    [(40, "FECHA"), (90, "CONCEPTO"), (391, "RETIROS"), (478, "DEPÓSITOS")],
    [(40, "03 ENE"), (90, "DEPOSITO 123"), (478, "20.00"), (561, "20.00")],
]


@pytest.mark.parametrize("hojas", [
    [CARATULA + DETALLE],
    [CARATULA + DETALLE + RESUMEN_TARJETA],
    [CARATULA + DETALLE + ACLARACIONES],
    [CARATULA + DETALLE, AHORRO],
    [CARATULA + DETALLE + RESUMEN_TARJETA, AHORRO],
])
def test_banamex_ignora_lo_que_sigue_a_la_tabla(tmp_path, hojas):
    df = Scrap_Estado_Banamex(_pdf(tmp_path / "edc.pdf", *hojas)).fillna(0)
    assert df["deposito"].astype(float).tolist() == [50.0, 0.0]
    assert df["retiro"].astype(float).tolist() == [0.0, 30.0]
    assert df["saldo"].astype(float).tolist() == [150.0, 120.0]


def test_banamex_sigue_leyendo_en_la_hoja_siguiente(tmp_path):
    hoja_2 = [ENCABEZADO, [(40, "06 ENE"), (90, "PAGO RECIBIDO DE OTRO"), (478, "5.00"), (561, "125.00")]]
    df = Scrap_Estado_Banamex(_pdf(tmp_path / "edc.pdf", CARATULA + DETALLE, hoja_2))
    assert df["saldo"].astype(float).tolist() == [150.0, 120.0, 125.0]


def test_banamex_escaneado_corta_en_la_misma_seccion():
    render = "02 ENE PAGO RECIBIDO DE PRUEBA 50.00 150.00\n"
    cola = "Montos en Aclaración\n31 DIC Aclaración con Cuenta 999.00 EN PROCESO\n"
    parser = TransactionsParser()
    assert parser.parse(render + cola).to_dict() == parser.parse(render).to_dict()
    assert len(parser.parse(render)) == 1


# --- Azteca -----------------------------------------------------------------

SOBRE = [
    [(40, "Nombre del sobre AHORRO")],
    [(40, "Movimientos del mes")],
    [(40, "01/09/2026 DEPOSITO (+) $ 4640.00 AHORRO")],
    [(40, "02/09/2026 RETIRO (-) $ 60.00 AHORRO")],
]
CUENTA = [
    [(40, "Total Depósitos del mes")],
    [(40, "03/09/2026 TRANSFERENCIA SPEI A SU FAVOR (+) $1,500.00 SPEI")],
    [(40, "Total de Retiros del mes")],
    [(40, "04/09/2026 COMPRA TIENDA (-) $200.00 COMPRA CON TARJETA")],
]


@pytest.mark.parametrize("hojas", [[CUENTA], [SOBRE + CUENTA], [SOBRE, SOBRE + CUENTA], [SOBRE + CUENTA[2:]]])
def test_azteca_no_cuenta_los_sobres(tmp_path, hojas):
    df = Scrap_Estado_Azteca(_pdf(tmp_path / "edc.pdf", *hojas))
    con_deposito = CUENTA[1] in hojas[-1]
    assert df["deposito"].sum() == (1500.0 if con_deposito else 0.0)
    assert df["retiro"].sum() == -200.0
    assert not df["descripcion"].str.contains("AHORRO|del mes").any()
