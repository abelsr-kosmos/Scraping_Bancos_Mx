from Scraping_Bancos_MX.Funciones_Santander import ParserTransacciones

from conftest import reconcilia

ENCABEZADO = "SALDO FINAL DEL PERIODO ANTERIOR: 10,000.00\nFECHA FOLIO DESCRIPCION DEPOSITO RETIRO SALDO\n"


def _movimientos(texto):
    return ParserTransacciones(texto).to_dataframe()


def test_fecha_en_la_descripcion_no_es_el_monto():
    df = _movimientos(
        ENCABEZADO
        + "11-MAR-20261000001ABONO POR TRANSFERENCIA PROVEEDOR ABC-04.03.2026 5,000.00 15,000.00\n"
        + "11-MAR-20261000002PAGO TRANSFERENCIA SPEI 1,500.00 13,500.00\n"
    )
    assert df["deposito"].tolist() == [5000.0, 0.0]
    assert df["retiro"].tolist() == [0.0, 1500.0]
    assert df["saldo"].tolist() == [15000.0, 13500.0]
    assert "ABC-04.03.2026" in df.loc[0, "descripcion"]
    assert reconcilia(df).empty


def test_numero_con_decimales_en_la_descripcion_no_es_el_monto():
    df = _movimientos(
        "SALDO FINAL DEL PERIODO ANTERIOR: 20,000.00\n"
        "10-AGO-20261000003ABONO POR PAGO DE FACTURAS RFC XAXX010101000 IVA 0.00 2,000.00 22,000.00\n"
    )
    assert df["deposito"].tolist() == [2000.0]
    assert df["saldo"].tolist() == [22000.0]


def test_comisiones_pendientes_de_pago_no_son_movimientos():
    df = _movimientos(
        ENCABEZADO
        + "31-AGO-20261000004ABONO POR TRANSFERENCIA 100.00 10,100.00\n"
        + "SALDO FINAL DEL PERIODO: 10,100.00\n"
        + "Comisiones pendientes de pago.\n"
        + "CUENTA SANTANDER PYME 00-00000000-0\n"
        + "FECHA DESCRIPCION ENTRADAS\n"
        + "31-AGO-2026 ADMINISTRACION RENTA 50.00\n"
        + "SALDO TOTAL ACUMULADO: 50.00\n"
        + "Detalles de movimientos Dinero Creciente Santander.\n"
        + "FECHA FOLIO DESCRIPCION DEPOSITO RETIRO SALDO\n"
        + "TOTAL 0.00 0.00\n"
    )
    assert len(df) == 1
    assert df.loc[0, "deposito"] == 100.0


# --- Saldo impreso contra saldo reconstruido (datos inventados) ---------------

FILAS = [
    "01-ENE-20261000001PAGO TIENDA UNO 100.00 9,900.00\n",
    "02-ENE-20261000002PAGO TIENDA DOS 117.00 9,783.00\n",
    "03-ENE-20261000003PAGO TIENDA TRES 53.00 9,730.00\n",
    "04-ENE-20261000004TRASPASO RECIBIDO 500.00 10,230.00\n",
    "05-ENE-20261000005PAGO TIENDA CINCO 30.00 10,200.00\n",
]
CIERRE = "SALDO FINAL DEL PERIODO: 10,200.00\n"


def test_una_fila_perdida_se_ve_donde_falta_y_no_arrastra_error():
    df = _movimientos(ENCABEZADO + "".join(FILAS[:1] + FILAS[2:]) + CIERRE)
    assert df["saldo"].tolist() == [9900.0, 9730.0, 10230.0, 10200.0]
    assert reconcilia(df).index.tolist() == [1]
    # "TRASPASO RECIBIDO" no dice abono: el signo sale del saldo impreso
    assert df["deposito"].tolist() == [0.0, 0.0, 500.0, 0.0]


def test_fila_perdida_antes_de_la_ultima_se_confirma_con_el_saldo_final():
    texto = ENCABEZADO + "".join(FILAS[:3] + FILAS[4:])
    assert _movimientos(texto + CIERRE)["saldo"].tolist()[-1] == 10200.0
    assert _movimientos(texto)["saldo"].tolist()[-1] == 9700.0  # sin confirmar: se reconstruye


def test_saldo_mal_leido_se_sigue_reconstruyendo():
    filas = [*FILAS]
    filas[2] = filas[2].replace("9,730.00", "8,730.00")
    df = _movimientos(ENCABEZADO + "".join(filas) + CIERRE)
    assert df["saldo"].tolist() == [9900.0, 9783.0, 9730.0, 10230.0, 10200.0]
    assert reconcilia(df).empty


def test_sobregiro_sin_signo_impreso_se_reconstruye():
    df = _movimientos(
        "SALDO FINAL DEL PERIODO ANTERIOR: 100.00\n"
        "01-ENE-20261000001PAGO UNO 300.00 200.00\n"
        "02-ENE-20261000002PAGO DOS 50.00 250.00\n"
    )
    assert df["saldo"].tolist() == [-200.0, -250.0]
    assert df["retiro"].tolist() == [300.0, 50.0]
