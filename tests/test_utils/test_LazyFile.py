import os
import threading

import pytest

import click
from click.utils import _LazyFile


def test_iter_lazyfile(tmpdir):
    expected = list(map(str, range(10)))
    p = tmpdir.mkdir("testdir").join("testfile")
    p.write("\n".join(expected))
    with p.open() as f:
        with click.utils._LazyFile(f.name) as lf:
            for e_line, a_line in zip(expected, lf, strict=False):
                assert e_line == a_line.strip()


def test_lazy_read_missing_file_fails_early(tmp_path):
    """A missing regular file is still rejected when the lazy file is built."""
    missing = tmp_path / "missing"
    with pytest.raises(FileNotFoundError):
        _LazyFile(os.fspath(missing), "rb")


def test_lazy_fifo_read_keeps_writer_data(tmp_path):
    """A lazy read of a FIFO must not consume the bytes a writer sends."""
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFOs are not available on this platform")

    fifo_path = tmp_path / "pipe"
    os.mkfifo(fifo_path)
    payload = b"hello-fifo\n"
    constructed = threading.Event()
    result = []
    errors = []

    def read_pipe():
        try:
            opened = click.File("rb", lazy=True).convert(
                os.fspath(fifo_path), None, None
            )
            constructed.set()
            result.append(opened.read())
            opened.close()
        except Exception as exc:
            errors.append(exc)

    def write_pipe():
        if not constructed.wait(2):
            return

        with open(fifo_path, "wb") as handle:
            handle.write(payload)

    reader = threading.Thread(target=read_pipe, daemon=True)
    writer = threading.Thread(target=write_pipe, daemon=True)
    reader.start()
    writer.start()
    reader.join(5)
    writer.join(5)

    assert errors == []
    assert not reader.is_alive()
    assert not writer.is_alive()
    assert result == [payload]
