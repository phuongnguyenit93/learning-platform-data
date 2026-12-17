# Kiểm thử CLI qua đối số, stdin, stdout, stderr, mã thoát và chế độ không tương tác

> **Trọng tâm bài học:** Kiểm thử hợp đồng của CLI do dự án sở hữu qua đối số, stdin, stdout, stderr, mã thoát và khả năng kết thúc khi không có người tương tác. **Nguyên tắc cốt lõi:** Kiểm tra đồng thời kết quả, kênh đầu ra và mã thoát bằng fixture tổng hợp ngoại tuyến; dùng đối số lành tính cố định, không qua shell và luôn giới hạn thời gian chờ tiến trình.

## Mục tiêu học tập

- Phân biệt kiểm thử hàm nghiệp vụ, entry point trong cùng tiến trình và CLI qua tiến trình thật.
- Thiết kế ca kiểm thử đối số theo token, đường dẫn có khoảng trắng và dấu `--`.
- Kiểm chứng bộ ba `stdout`, `stderr`, mã thoát cho nhánh thành công và nhánh lỗi.
- Phân biệt EOF, dòng trống và trạng thái terminal khi kiểm thử chế độ không tương tác.
- Xây dựng bộ chạy kiểm thử với fixture tạm, môi trường rõ ràng, `shell=False` và timeout hữu hạn.

Một công cụ dòng lệnh có thể tính đúng nhưng vẫn không dùng được trong hệ thống tự động: ghi lời nhắc vào luồng JSON, chờ người nhập khi chạy trong CI, báo lỗi nhưng trả mã thành công, hoặc chỉ chạy được khi đứng trong thư mục mã nguồn. Vì thế, kiểm thử CLI không chỉ là gọi hàm xử lý nghiệp vụ. Cần kiểm tra hợp đồng mà một tiến trình khác nhìn thấy.

Trong phát triển ứng dụng Python, CLI thường dùng để nhập dữ liệu, thực hiện tác vụ quản trị, chạy công việc nền hoặc khởi động thành phần ứng dụng. Bài học này tập trung vào một CLI do chính dự án sở hữu, chỉ đọc dữ liệu giả lập trên máy và xuất báo cáo. Không cần mạng, cơ sở dữ liệu hay dịch vụ bên ngoài.

## 1. Hợp đồng của một CLI gồm những gì?

Có thể mô hình hóa một lần chạy như sau:

```mermaid
flowchart TD
    A["Test chuẩn bị argv cố định và fixture tạm"] --> B["Khởi chạy CLI với môi trường và cwd rõ ràng"]
    B --> C["Parser kiểm tra đối số và chế độ không tương tác"]
    C --> D{"SOURCE hợp lệ?"}
    D -->|Không| E["stderr mô tả lỗi sử dụng; mã 2"]
    D -->|Có| F["Đọc tệp UTF-8 hoặc stdin đến EOF"]
    F --> G{"Đọc và xác thực thành công?"}
    G -->|Không| H["stdout rỗng; stderr báo lỗi; mã 1 hoặc 3"]
    G -->|Có| I["stdout chứa báo cáo; stderr rỗng; mã 0"]
    E --> J["Test đối chiếu hai luồng, mã thoát và tác động phụ"]
    H --> J
    I --> J
```

Các thành phần này cần được kiểm tra độc lập, đồng thời được kết nối trong ít nhất một nhóm kiểm thử qua tiến trình thật.

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Đối số `argv` | Tham số vị trí, tùy chọn, giá trị mặc định, tùy chọn sai và giá trị thiếu được hiểu thế nào? |
| `stdin` | Dữ liệu có được đọc đến EOF, xử lý đúng dữ liệu rỗng và phát hiện dòng lỗi không? |
| `stdout` | Đây có phải chỉ là kết quả dành cho người dùng hoặc chương trình gọi không? Định dạng và ký tự xuống dòng có ổn định không? |
| `stderr` | Lỗi, cảnh báo và lời nhắc có được tách khỏi dữ liệu kết quả không? |
| Mã thoát | Thành công và từng nhóm lỗi có được phân biệt theo tài liệu không? |
| Chế độ không tương tác | Chương trình có kết thúc mà không hỏi, không mở trình soạn thảo, không chờ xác nhận không? |
| Bối cảnh chạy | Có phụ thuộc thư mục hiện tại, cấu hình cá nhân, mã hóa hay biến môi trường ngoài dự kiến không? |
| Tác động phụ | Có tạo, sửa hoặc xóa tệp ngoài phạm vi đã cam kết không? |

Không coi `stderr` khác rỗng là bằng chứng duy nhất của thất bại. Một ứng dụng có thể ghi cảnh báo vào đó nhưng vẫn thành công. Ngược lại, kết quả có chữ “error” trên màn hình không thay thế được mã thoát khác 0. Ý nghĩa phải được quy định trước rồi mới viết assertion.

## 2. Ví dụ hoàn chỉnh: báo cáo số phút từ dữ liệu tổng hợp

Xây dựng `minute_report.py` với đầu vào hoàn toàn giả lập. Mỗi dòng không rỗng chứa từ một đến sáu chữ số ASCII, biểu diễn số phút không âm. Bỏ qua khoảng trắng bao quanh dòng; không chấp nhận số âm, số thập phân hoặc chú thích trong dòng.

Hợp đồng của công cụ:

| Tình huống | Kết quả |
| --- | --- |
| `SOURCE` là đường dẫn | Đọc tệp văn bản UTF-8 được chỉ định |
| `SOURCE` là `-` | Đọc dữ liệu từ `stdin` đến EOF |
| `--format json` | Xuất đúng một đối tượng JSON và dấu xuống dòng |
| Không chỉ định `--format` | Xuất một dòng văn bản |
| `--label TEXT` | Gắn nhãn báo cáo; mặc định là `sample` |
| Không có `SOURCE` | Chỉ hỏi đường dẫn khi cả `stdin` và `stderr` là terminal, đồng thời không có `--no-input` |
| `--no-input` | Cấm lời nhắc; thiếu `SOURCE` là lỗi sử dụng, không tự đọc dữ liệu thay cho đường dẫn |
| Tệp không đọc được | `stdout` rỗng, thông báo trên `stderr`, mã thoát 1 |
| Đối số không hợp lệ | `stdout` rỗng, hướng dẫn lỗi trên `stderr`, mã thoát 2 |
| Dữ liệu hoặc UTF-8 không hợp lệ | `stdout` rỗng, thông báo trên `stderr`, mã thoát 3 |
| Thành công với SOURCE đã chỉ định, kể cả dữ liệu rỗng | `stderr` rỗng, mã thoát 0 |
| `--help` | Trợ giúp trên `stdout`, `stderr` rỗng, mã thoát 0 |

Các mã 1, 2 và 3 là quyết định của ứng dụng mẫu, không phải quy tắc bắt buộc cho mọi CLI Python. Khi tích hợp một công cụ có sẵn, hãy dùng đúng hợp đồng của công cụ đó.

Với dữ liệu:

```text
15
30
0

```

Báo cáo phải có `count = 3` và `total_minutes = 45`. Số 0 vẫn là một bản ghi; dòng trống thì không.

### Mã ứng dụng mẫu

Cấu trúc dùng cho các ví dụ kiểm thử:

```text
project/
├── minute_report.py
└── tests/
    ├── test_cli_unit.py
    └── test_cli_process.py
```

Nội dung `minute_report.py`:

```python
import argparse
import json
import re
import sys


def build_parser():
    parser = argparse.ArgumentParser(prog="minute-report")
    parser.add_argument("source", nargs="?", help="UTF-8 file, or - for stdin")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--label", default="sample")
    parser.add_argument("--no-input", action="store_true")
    return parser


def summarize(stream):
    count = 0
    total = 0
    for line_number, raw in enumerate(stream, start=1):
        value = raw.strip()
        if not value:
            continue
        if re.fullmatch(r"[0-9]{1,6}", value) is None:
            raise ValueError(
                f"line {line_number}: expected 1-6 ASCII digits"
            )
        count += 1
        total += int(value)
    return count, total


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    source = args.source

    if source is None:
        can_prompt = (
            not args.no_input
            and sys.stdin.isatty()
            and sys.stderr.isatty()
        )
        if not can_prompt:
            parser.error("provide SOURCE; use - to read stdin")
        print("Input file (or -): ", end="", file=sys.stderr, flush=True)
        source = sys.stdin.readline().strip()
        if not source:
            parser.error("SOURCE must not be empty")

    try:
        if source == "-":
            count, total = summarize(sys.stdin)
        else:
            with open(source, encoding="utf-8") as stream:
                count, total = summarize(stream)
    except FileNotFoundError:
        print("error: input file not found", file=sys.stderr)
        return 1
    except OSError:
        print("error: cannot read input file", file=sys.stderr)
        return 1
    except UnicodeError:
        print("error: expected UTF-8 input", file=sys.stderr)
        return 3
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    report = {
        "label": args.label,
        "count": count,
        "total_minutes": total,
    }
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    else:
        print(
            f"{args.label}: count={count}, total_minutes={total}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Kịch bản đầu-cuối và sản phẩm đầu ra

Với ứng dụng trên, chương trình gọi gửi danh sách đối số ứng dụng `["--no-input", "-", "--format", "json", "--label", "demo"]` và chuỗi stdin `"15\n30\n0\n\n"`, rồi đóng đầu ghi để báo EOF. Sau khi parser chọn nguồn `-`, hàm `summarize()` bỏ dòng trống, giữ bản ghi số 0 và tính được ba bản ghi với tổng 45 phút. Chương trình kết thúc với mã 0, `stderr` rỗng và `stdout` chính xác như dưới đây, có một dấu xuống dòng ở cuối:

```json
{"count": 3, "label": "demo", "total_minutes": 45}
```

Các tệp kiểm thử ở mục 4 và 5 là phần nghiệm thu của sản phẩm: một nhóm kiểm tra các nhánh trong bộ nhớ, một nhóm gọi đúng tệp ứng dụng qua tiến trình thật từ thư mục tạm. Bộ chạy không dùng mạng, không đọc dữ liệu cá nhân và không gọi lệnh hệ thống thay cho CLI mẫu.

Có ba quyết định đáng chú ý:

- Chỉ xuất kết quả sau khi đọc và xác thực toàn bộ đầu vào. Nếu dòng cuối sai, không để lại một báo cáo thành công dở dang trên `stdout`.
- `main()` trả số nguyên cho những nhánh do ứng dụng xử lý. Phần khởi chạy chuyển số đó thành mã thoát bằng `SystemExit`. Riêng trợ giúp và lỗi phân tích đối số do `argparse` phát sinh `SystemExit` trực tiếp.
- Luồng chuẩn được truy cập lúc gọi hàm, không được giữ trong đối số mặc định như `stdout=sys.stdout`. Điều này giúp cơ chế capture hoặc thay thế luồng trong kiểm thử hoạt động đúng.

**Nhánh ngoại lệ và biên:** Với stdin `"15\nwrong\n"`, ứng dụng phát hiện lỗi ở dòng 2, trả mã 3, giữ `stdout` rỗng và ghi `error: line 2: expected 1-6 ASCII digits` cùng dấu xuống dòng trên `stderr`. Với stdin rỗng nhưng đã chọn `SOURCE` là `-`, ứng dụng vẫn thành công và trả `count = 0`, `total_minutes = 0`; đây không phải lỗi thiếu đối số. Hai nhánh này được kiểm tra riêng để không nhầm dữ liệu rỗng với lời nhắc nhập đường dẫn.

Ví dụ cố ý nhỏ để thấy rõ giao diện tiến trình. Với dữ liệu lớn, vẫn có thể tính tổng theo luồng như trên; việc giữ lại hay xuất từng phần kết quả phải được quy định riêng nếu ứng dụng thực tế cần streaming output.

## 3. Chọn đúng tầng kiểm thử

Không cần khởi động một tiến trình Python cho mọi trường hợp. Chia thành ba tầng giúp bộ kiểm thử nhanh mà vẫn phát hiện lỗi tích hợp.

| Tầng | Cách kiểm tra | Phát hiện tốt | Không chứng minh được |
| --- | --- | --- | --- |
| Hàm nghiệp vụ | Gọi `summarize(StringIO(...))` | Quy tắc dòng, đếm, tổng, dữ liệu rỗng | Parser, luồng chuẩn, mã thoát hệ điều hành |
| Entry point trong tiến trình kiểm thử | Gọi `main([...])`, dùng `capsys`, `monkeypatch` | Phân luồng kết quả, xử lý lỗi, lời nhắc, nhánh parser | Việc chạy tệp hoặc gói đã cài thực sự |
| Tiến trình con | Dùng `subprocess.run()` với danh sách đối số | `argv` thực, stdin, stdout, stderr, mã thoát, đường dẫn và môi trường | Mọi tổ hợp nghiệp vụ nếu chỉ có vài ca đại diện |

Đừng mock `subprocess.run()` trong nhóm kiểm thử CLI qua tiến trình. Khi đó assertion chỉ xác nhận mock đã được gọi, không chứng minh chương trình khởi động được. Ngược lại, không cần biến mỗi ca kiểm tra số phút thành một lần khởi động interpreter.

## 4. Kiểm thử nhanh trong cùng tiến trình

Các ví dụ sau dùng `pytest`. Toàn bộ fixture là chuỗi hoặc tệp tạm tổng hợp; không dùng thư mục người dùng hay dữ liệu thật.

Nội dung `tests/test_cli_unit.py`:

```python
import io

import pytest

from minute_report import main, summarize


@pytest.mark.parametrize(
    "data, expected",
    [
        ("15\n30\n0\n\n", (3, 45)),
        ("", (0, 0)),
        (" \n\t\n", (0, 0)),
        (" 12 \n3", (2, 15)),
        ("999999\n", (1, 999999)),
    ],
)
def test_summarize_valid(data, expected):
    assert summarize(io.StringIO(data)) == expected


@pytest.mark.parametrize("value", ["-1", "1.5", "abc", "1000000", "１２"])
def test_summarize_rejects_bad_record(value):
    with pytest.raises(ValueError, match="line 2"):
        summarize(io.StringIO("15\n" + value + "\n"))


def test_main_text_output(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("15\n30\n0\n"))

    code = main(["--no-input", "-", "--label", "demo"])
    captured = capsys.readouterr()

    assert code == 0
    assert captured.out == "demo: count=3, total_minutes=45\n"
    assert captured.err == ""


def test_main_bad_data_has_no_partial_stdout(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("15\ninvalid\n"))

    code = main(["--no-input", "-", "--format", "json"])
    captured = capsys.readouterr()

    assert code == 3
    assert captured.out == ""
    assert "line 2" in captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["--no-input", "-", "--format", "csv"],
        ["--no-input", "-", "--unknown"],
        ["--no-input", "-", "--format"],
    ],
)
def test_invalid_arguments_exit_2(argv, capsys):
    with pytest.raises(SystemExit) as raised:
        main(argv)
    captured = capsys.readouterr()

    assert raised.value.code == 2
    assert captured.out == ""
    assert "usage:" in captured.err
    assert "error:" in captured.err


def test_help_exits_successfully(capsys):
    with pytest.raises(SystemExit) as raised:
        main(["--help"])
    captured = capsys.readouterr()

    assert raised.value.code == 0
    assert "--no-input" in captured.out
    assert captured.err == ""


class TTYBuffer(io.StringIO):
    def isatty(self):
        return True


def test_no_input_forbids_prompt_even_with_terminal(monkeypatch):
    fake_in = TTYBuffer("unused-path.txt\n")
    fake_out = io.StringIO()
    fake_err = TTYBuffer()
    monkeypatch.setattr("sys.stdin", fake_in)
    monkeypatch.setattr("sys.stdout", fake_out)
    monkeypatch.setattr("sys.stderr", fake_err)

    with pytest.raises(SystemExit) as raised:
        main(["--no-input"])

    assert raised.value.code == 2
    assert fake_in.tell() == 0
    assert fake_out.getvalue() == ""
    assert "Input file (or -):" not in fake_err.getvalue()
    assert "provide SOURCE" in fake_err.getvalue()


def test_interactive_prompt_uses_stderr(tmp_path, monkeypatch):
    source = tmp_path / "synthetic.txt"
    source.write_text("8\n7\n", encoding="utf-8")
    fake_in = TTYBuffer(str(source) + "\n")
    fake_out = io.StringIO()
    fake_err = TTYBuffer()
    monkeypatch.setattr("sys.stdin", fake_in)
    monkeypatch.setattr("sys.stdout", fake_out)
    monkeypatch.setattr("sys.stderr", fake_err)

    code = main([])

    assert code == 0
    assert fake_out.getvalue() == "sample: count=2, total_minutes=15\n"
    assert fake_err.getvalue() == "Input file (or -): "
```

### Vì sao kiểm tra cả mã và luồng?

Một ca chỉ assert `code == 3` vẫn có thể bỏ sót lỗi ứng dụng đã in JSON dở dang rồi mới báo lỗi. Một ca chỉ assert `"line 2" in stderr` lại có thể bỏ sót việc chương trình trả mã 0. Với mỗi nhánh quan trọng, nên có một bộ ba assertion:

```text
mã thoát đúng + stdout đúng + stderr đúng
```

Đối với chuỗi do ứng dụng tự quy định và xem như giao thức, có thể so sánh toàn bộ. Đối với trợ giúp hoặc lỗi do `argparse` tạo, thường chỉ so sánh thành phần cốt lõi và mã thoát. Việc snapshot cả cách xuống dòng của trợ giúp dễ làm kiểm thử vỡ khi phiên bản Python hoặc độ rộng trình bày thay đổi.

`capsys` phù hợp với ví dụ ghi bằng `print()`. Nếu mã gọi thư viện native ghi trực tiếp vào file descriptor 1 hoặc 2, `capfd` có thể phù hợp hơn. Hai cơ chế này không thay thế việc capture tiến trình con: với `subprocess.run()`, hãy đọc kết quả trong `CompletedProcess`.

## 5. Kiểm thử qua tiến trình Python thật

Một lệnh chạy thành công trong shell của lập trình viên chưa bảo đảm chạy thành công trong CI. Shell đó có thể có alias, package cài sẵn, thư mục làm việc và biến môi trường riêng. Nhóm kiểm thử sau gọi đúng interpreter đang chạy bộ kiểm thử, chỉ định tệp CLI bằng đường dẫn tuyệt đối và đổi thư mục làm việc sang thư mục tạm.

Nội dung `tests/test_cli_process.py`:

```python
import json
import os
from pathlib import Path
import subprocess
import sys


CLI = Path(__file__).resolve().parents[1] / "minute_report.py"


def cli_env():
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_cli(args, tmp_path, *, data=""):
    return subprocess.run(
        [sys.executable, str(CLI), "--no-input", *args],
        input=data,
        text=True,
        encoding="utf-8",
        capture_output=True,
        cwd=tmp_path,
        env=cli_env(),
        timeout=5,
        check=False,
        shell=False,
    )


def test_json_from_stdin(tmp_path):
    result = run_cli(
        ["-", "--format", "json", "--label", "Ca sáng"],
        tmp_path,
        data="15\n30\n0\n\n",
    )

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout.endswith("\n")
    assert json.loads(result.stdout) == {
        "label": "Ca sáng",
        "count": 3,
        "total_minutes": 45,
    }


def test_file_path_with_spaces(tmp_path):
    source = tmp_path / "synthetic minutes.txt"
    source.write_text("4\n6\n", encoding="utf-8")

    result = run_cli([str(source)], tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "sample: count=2, total_minutes=10\n"
    assert result.stderr == ""


def test_empty_stdin_is_a_valid_empty_report(tmp_path):
    result = run_cli(["-", "--format", "json"], tmp_path, data="")

    assert result.returncode == 0
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "label": "sample", "count": 0, "total_minutes": 0
    }


def test_bad_stdin_exits_3_without_result(tmp_path):
    result = run_cli(
        ["-", "--format", "json"], tmp_path, data="15\nwrong\n"
    )

    assert result.returncode == 3
    assert result.stdout == ""
    assert "line 2" in result.stderr


def test_missing_file_exits_1(tmp_path):
    source = tmp_path / "does-not-exist.txt"

    result = run_cli([str(source)], tmp_path)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "error: input file not found\n"


def test_invalid_utf8_exits_3(tmp_path):
    source = tmp_path / "synthetic-invalid-utf8.txt"
    source.write_bytes(b"\xff\n")

    result = run_cli([str(source)], tmp_path)

    assert result.returncode == 3
    assert result.stdout == ""
    assert result.stderr == "error: expected UTF-8 input\n"


def test_bad_option_exits_2(tmp_path):
    result = run_cli(["-", "--format", "csv"], tmp_path)

    assert result.returncode == 2
    assert result.stdout == ""
    assert "error:" in result.stderr
    assert "--format" in result.stderr


def test_help_is_success(tmp_path):
    result = run_cli(["--help"], tmp_path)

    assert result.returncode == 0
    assert "--no-input" in result.stdout
    assert result.stderr == ""


def test_missing_source_does_not_become_a_prompt(tmp_path):
    result = run_cli([], tmp_path)

    assert result.returncode == 2
    assert result.stdout == ""
    assert "provide SOURCE" in result.stderr
    assert "Input file (or -):" not in result.stderr


def test_closed_stdin_does_not_hang_without_source(tmp_path):
    result = subprocess.run(
        [sys.executable, str(CLI), "--no-input"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=tmp_path,
        env=cli_env(),
        timeout=5,
        check=False,
        shell=False,
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert "provide SOURCE" in result.stderr
```

### Giải thích các lựa chọn trong bộ chạy

- `sys.executable` dùng interpreter của môi trường kiểm thử thay vì đoán rằng lệnh `python` trong `PATH` là đúng interpreter.
- `args` là danh sách các token đã biết. Đường dẫn chứa khoảng trắng vẫn là một phần tử duy nhất, không tự thêm dấu nháy vào nội dung phần tử.
- `shell=False` không mở shell để phân tích lệnh. Không ghép lệnh bằng nội suy chuỗi, không dùng `echo ... | ...` để đưa fixture vào chương trình.
- `input=data` gửi chuỗi rồi đóng đầu ghi của stdin, để chương trình con nhận được EOF. Ngay cả chuỗi rỗng cũng là một quyết định rõ ràng, không kế thừa bàn phím đang mở của người chạy test.
- `text=True` và `encoding="utf-8"` làm giao diện kiểm thử nhận chuỗi Unicode. Biến `PYTHONIOENCODING` quy định mã hóa luồng chuẩn của tiến trình Python con; tệp nguồn đã được ứng dụng mở với UTF-8 riêng.
- `capture_output=True` giữ `stdout` và `stderr` tách biệt. Không dùng `stderr=STDOUT` trong những ca cần phát hiện log làm bẩn dữ liệu.
- `check=False` để kiểm tra các mã lỗi mong đợi qua `returncode`. Nếu dùng `check=True`, mã khác 0 phát sinh `CalledProcessError` và cần được kiểm tra như một ngoại lệ.
- `timeout=5` là hàng rào chống treo cho fixture rất nhỏ, không phải cam kết hiệu năng năm giây cho mọi môi trường. Khi timeout xảy ra, ca kiểm thử phải thất bại; không bắt rồi bỏ qua ngoại lệ.
- `cwd=tmp_path` kiểm tra ứng dụng không vô tình dựa vào thư mục repository để đọc fixture. Đường dẫn đến chương trình vẫn là tuyệt đối.

Không truyền đồng thời `input=...` và `stdin=...` trong cùng một lần gọi `subprocess.run()`. Ca `DEVNULL` chủ động đóng nguồn nhập, vì vậy không có tham số `input`.

Bộ chạy kế thừa phần lớn môi trường để giữ các biến cần thiết của hệ điều hành, chỉ chuẩn hóa những yếu tố liên quan đến ví dụ. Đây chưa phải cách ly hoàn toàn. Với CLI đọc cấu hình người dùng, cần thêm đường dẫn cấu hình tạm, thư mục cache tạm và vô hiệu hóa cơ chế cập nhật hoặc telemetry nếu ứng dụng hỗ trợ. Không ghi toàn bộ môi trường vào log vì có thể chứa thông tin bí mật.

## 6. Kiểm tra `argv` theo token, không theo một chuỗi lệnh

Khi gọi trực tiếp `main()`, danh sách truyền vào không chứa tên chương trình:

```python
main(["--no-input", "-", "--format", "json"])
```

Khi gọi tiến trình, danh sách có executable, đường dẫn chương trình và các đối số ứng dụng:

```python
[
    sys.executable,
    str(CLI),
    "--no-input",
    "-",
    "--format",
    "json",
]
```

Không truyền một phần tử `"--format json"` thay cho hai phần tử `"--format"`, `"json"`. Parser sẽ nhìn thấy token khác với ý định.

Những ca nên cân nhắc theo đúng chức năng của CLI:

1. Đối số bắt buộc bị thiếu hoặc xuất hiện thừa.
2. Tùy chọn không tồn tại và tùy chọn có giá trị sai kiểu hoặc ngoài tập cho phép.
3. Giá trị mặc định khi người dùng không truyền tùy chọn.
4. Giá trị có dấu tiếng Việt hoặc khoảng trắng.
5. Dấu `--` kết thúc việc nhận diện tùy chọn khi một tên tệp bắt đầu bằng dấu gạch ngang.
6. Quy tắc nếu một tùy chọn xuất hiện nhiều lần: lấy giá trị cuối, gộp hay báo lỗi.

Ví dụ, nếu fixture do test tạo có tên `-minutes.txt`, đặt nó trong `tmp_path`, chạy với `cwd=tmp_path` và truyền `--` trước tên đó. Tất cả tùy chọn ứng dụng phải nằm trước `--`:

```python
result = run_cli(["--format", "json", "--", "-minutes.txt"], tmp_path)
```

Ca này chỉ có ý nghĩa sau khi test đã tạo tệp giả lập `tmp_path / "-minutes.txt"`. `shell=False` không thay thế kiểm tra đầu vào của ứng dụng: nó tránh cách shell diễn giải token, còn ý nghĩa của token vẫn do parser quyết định. Trong bài này, chỉ dùng bộ đối số cố định, lành tính với chương trình thuộc dự án.

## 7. `stdin`, EOF và tương tác là ba khái niệm khác nhau

`stdin` là kênh nhập, không đồng nghĩa với bàn phím. Nó có thể đến từ tệp, pipe, bộ nhớ giả lập hoặc terminal. EOF là tín hiệu nguồn nhập đã kết thúc, không phải một dòng trống.

Các ca cần phân biệt:

| Đầu vào | Điều cần xác nhận |
| --- | --- |
| Chuỗi rỗng ngay từ đầu | Trả báo cáo rỗng hay báo lỗi theo hợp đồng, không chờ thêm |
| Chỉ có dòng trống | Quy tắc bỏ qua hay giữ bản ghi rỗng |
| Dòng cuối không có `\n` | Dữ liệu cuối vẫn được xử lý |
| Dòng sai sau các dòng đúng | Không trả báo cáo thành công một phần nếu hợp đồng yêu cầu nguyên khối |
| `stdin` không phải terminal | Không tự hỏi người dùng |
| `stdin` đóng bằng `DEVNULL` | Không rơi vào vòng lặp đọc lại vô hạn |

Trong ví dụ, `--no-input -` vẫn đọc `stdin` vì người gọi đã chọn rõ nguồn dữ liệu `-`. Cờ `--no-input` cấm hội thoại, không có nghĩa là cấm đọc dữ liệu. Nếu chương trình cha mở pipe nhưng không gửi EOF, chương trình con vẫn có thể chờ dữ liệu. Vì vậy, bên cạnh cờ không tương tác, test phải đóng đầu ghi bằng `input=...` hoặc dùng `DEVNULL` khi không cần dữ liệu.

Không thử “chống treo” bằng cách thêm nhiều ký tự xuống dòng hoặc tự động gửi câu trả lời “yes”. Cách đó che giấu lời nhắc ngoài dự kiến và có thể xác nhận thao tác mà test không định thực hiện. Thiếu tham số trong chế độ tự động phải thất bại rõ ràng, không đoán một câu trả lời.

## 8. Đặt assertion đúng cho `stdout`, `stderr` và mã thoát

### Dữ liệu có cấu trúc

Với JSON, hãy parse rồi kiểm tra kiểu, khóa và giá trị thay vì phụ thuộc thứ tự khóa hoặc khoảng trắng:

```python
payload = json.loads(result.stdout)
assert payload["count"] == 3
assert payload["total_minutes"] == 45
assert isinstance(payload["count"], int)
```

`json.loads()` cũng giúp phát hiện tiền tố như `Starting...` hoặc một dòng log bị trộn vào kết quả. Nếu hợp đồng yêu cầu đúng một đối tượng và đúng một dòng, bổ sung kiểm tra số dòng. Không dùng riêng phép thử `"45" in stdout`, vì nó có thể vượt qua với dữ liệu sai hoàn toàn.

### Văn bản và thông báo lỗi

So sánh chính xác một dòng văn bản khi nội dung đó là hợp đồng ổn định. Với thông báo phụ thuộc hệ điều hành, nên kiểm tra mã lỗi do ứng dụng ánh xạ và phần thông báo ổn định thay vì toàn bộ `str(OSError)`.

Không gọi `.strip()` lên mọi kết quả theo thói quen. Nó có thể che mất dòng trống hoặc khoảng trắng ngoài dự kiến. Chỉ chuẩn hóa yếu tố mà hợp đồng cho phép khác nhau. Khi đọc ở chế độ text, Python đã chuẩn hóa xuống dòng của luồng; nếu đang kiểm thử giao thức byte, dùng chế độ nhị phân và assert dữ liệu `bytes`.

### Mã thoát thực

Nếu ai đó thay đoạn cuối bằng:

```python
if __name__ == "__main__":
    main()
```

hàm có thể vẫn trả 3 khi gọi trực tiếp, nhưng tiến trình thường kết thúc với mã 0 sau khi bỏ qua giá trị trả về. Ca `test_bad_stdin_exits_3_without_result` qua tiến trình thật sẽ bắt được lỗi mà test `main()` không bắt được.

Khi kiểm thử trên nhiều hệ điều hành, không mặc định mọi kiểu kết thúc bất thường đều là cùng một mã dương. Kết thúc do tín hiệu trên POSIX có cách biểu diễn riêng trong `subprocess`. Đối với hợp đồng ứng dụng thông thường, hãy giữ các mã lỗi nhỏ, có tài liệu và kiểm tra đúng các nhánh đã định nghĩa, không coi mọi mã khác 0 là tương đương.

## 9. Kiểm thử bản đã đóng gói và môi trường tự động

Gọi `minute_report.py` kiểm tra việc chạy script, chưa chứng minh console entry point trong bản phân phối đã được khai báo đúng. Khi dự án chuyển sang một gói cài được, bổ sung một số smoke test trong môi trường tách biệt:

- Khởi chạy qua `python -m ten_goi` nếu đó là cách sử dụng được hỗ trợ.
- Khởi chạy console script thực tế sau khi cài artifact đã build vào môi trường kiểm thử sạch.
- Chạy từ thư mục tạm, không đứng trong source tree để vô tình import mã nguồn chưa đóng gói.
- Xác nhận `--help`, một ca thành công và một ca lỗi vẫn có đúng mã thoát và luồng đầu ra.

Không thay toàn bộ kiểm thử chức năng bằng smoke test đóng gói. Hai nhóm trả lời hai câu hỏi khác nhau: “logic đúng không?” và “người dùng có gọi được bản phân phối không?”.

Trong CI, các ca của bài này có thể được chạy từ thư mục gốc dự án bằng lệnh sau, sau khi môi trường kiểm thử đã có `pytest`:

```text
python -m pytest tests/test_cli_unit.py tests/test_cli_process.py
```

Đây là lệnh minh họa để người học tự dùng trong môi trường của mình. Không cần tải dữ liệu, gọi API hay mở terminal tương tác để xây dựng các fixture.

Với CLI có tác vụ nền, các fixture tích hợp cũng phải giới hạn thời gian, giữ log chẩn đoán và dọn tiến trình con do chính test tạo. Không dùng một thời gian `sleep` cố định để đoán rằng tiến trình đã sẵn sàng. CLI mẫu trong bài không tạo tác vụ nền nên không cần cơ chế đó.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đủ | Rủi ro | Cách thay thế |
| --- | --- | --- |
| Chỉ gọi hàm nghiệp vụ | Bỏ sót parser và mã thoát thực | Thêm test `main()` và một nhóm test tiến trình |
| Chỉ assert mã 0 | Không phát hiện kết quả sai hoặc log lẫn vào JSON | Assert dữ liệu và từng luồng |
| Gộp stderr vào stdout | Không thấy sai kênh đầu ra | Capture riêng hai luồng |
| Dùng lệnh shell với pipe cho fixture | Phụ thuộc quoting và shell của hệ điều hành | Danh sách `argv`, `input=...`, `shell=False` |
| Không đặt timeout | CLI chờ nhập làm treo cả job | Timeout hữu hạn và thất bại rõ ràng |
| Bỏ trống cấu hình stdin | Tiến trình có thể kế thừa nguồn nhập ngoài dự kiến | Gửi chuỗi rõ ràng hoặc `DEVNULL` |
| Snapshot toàn bộ trợ giúp | Dễ vỡ vì thay đổi trình bày không liên quan | Kiểm tra tùy chọn và thông tin cốt lõi |
| Dùng tệp dữ liệu thật | Rò rỉ dữ liệu, kết quả không lặp lại | Tệp tạm tổng hợp do test tạo |
| Chạy test từ đúng một thư mục cố định | Che lỗi phụ thuộc `cwd` | Chạy tiến trình từ thư mục tạm |
| Bắt mọi ngoại lệ rồi cho test đi tiếp | Che timeout và lỗi khởi động | Để lỗi ngoài dự kiến làm test thất bại |

Nếu cần chẩn đoán một ca thất bại, ưu tiên xem danh sách đối số lành tính, `returncode`, `stdout`, `stderr` và đường dẫn fixture tạm. Không đưa dữ liệu thật, token hoặc toàn bộ môi trường vào thông báo lỗi của CI.

## Bài thực hành

Chỉ làm việc với ứng dụng mẫu và dữ liệu giả lập trong thư mục tạm. Không đổi bài tập thành thao tác với lệnh hệ thống, máy chủ hoặc dữ liệu sản xuất.

Các bài dưới đây độc lập, dùng `CLI`, `cli_env()` và `run_cli()` đã định nghĩa ở mục 5; đặt các ca bổ sung trong `tests/test_cli_process.py`. Mỗi bài phải kiểm tra riêng hai luồng và mã thoát, không chỉ nhìn nội dung hiển thị.

1. **Dữ liệu hợp lệ thiếu dấu xuống dòng cuối:** Thêm ca tiến trình nhận stdin `"8\n7"`, chọn nguồn `-`, định dạng JSON và nhãn mặc định. Đầu ra cần chứng minh cả hai bản ghi được tính, kết quả là 15 phút và tiến trình kết thúc thành công mà không có chẩn đoán lỗi.
2. **Lỗi sau dòng trống:** Thêm ca tiến trình nhận stdin `"5\n\n-1\n"`, chọn nguồn `-` và định dạng JSON. Đầu ra cần xác nhận mã lỗi dữ liệu, không có báo cáo thành công một phần và thông báo chỉ đúng số dòng vật lý gây lỗi.
3. **Tên tệp giống tùy chọn:** Tạo fixture UTF-8 `tmp_path / "-minutes.txt"` chứa `"2\n3\n"`. Chạy từ `cwd=tmp_path`, truyền tên tương đối sau dấu `--`, yêu cầu JSON. Ca kiểm thử phải chứng minh parser nhận đúng tên tệp và trả hai bản ghi, tổng 5 phút, không có lỗi.
4. **Thiết kế ca không tương tác không dựa vào cờ:** Không truyền `SOURCE`, cũng không truyền `--no-input`, và cấp stdin bằng `DEVNULL`. Viết ca tiến trình trực tiếp thay vì dùng `run_cli()` vì helper tự thêm cờ. Dùng interpreter, môi trường, cwd tạm, capture tách luồng, timeout và `shell=False` như hợp đồng của bộ chạy. Đầu ra cần xác nhận lỗi thiếu nguồn, không có lời nhắc và tiến trình không chờ nhập. Nêu vì sao không thể suy ra điều này chỉ từ ca thiếu nguồn có cờ `--no-input`.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Dòng cuối vẫn được vòng lặp trên stream cung cấp khi gặp EOF, dù không có `\n`. Vì vậy phải giữ đủ hai bản ghi và nhãn mặc định:

```python
def test_final_record_without_newline(tmp_path):
    result = run_cli(["-", "--format", "json"], tmp_path, data="8\n7")

    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout.endswith("\n")
    assert json.loads(result.stdout) == {
        "label": "sample", "count": 2, "total_minutes": 15
    }
```

**Bài 2.** Số dòng do `enumerate()` đếm trước khi bỏ qua dòng rỗng nên lỗi nằm ở dòng 3, không phải bản ghi số 2. Ứng dụng chỉ in báo cáo sau khi xác thực xong, vì vậy `stdout` phải rỗng:

```python
def test_invalid_record_after_blank_line(tmp_path):
    result = run_cli(
        ["-", "--format", "json"], tmp_path, data="5\n\n-1\n"
    )

    assert result.returncode == 3
    assert result.stdout == ""
    assert result.stderr == "error: line 3: expected 1-6 ASCII digits\n"
```

**Bài 3.** Đặt mọi tùy chọn trước `--`; token sau đó là tên nguồn chứ không phải tùy chọn. Truyền đường dẫn tuyệt đối trong ca này sẽ không kiểm tra được cách xử lý tên tương đối bắt đầu bằng dấu gạch ngang:

```python
def test_filename_starting_with_dash(tmp_path):
    source = tmp_path / "-minutes.txt"
    source.write_text("2\n3\n", encoding="utf-8")

    result = run_cli(
        ["--format", "json", "--", "-minutes.txt"], tmp_path
    )

    assert result.returncode == 0
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "label": "sample", "count": 2, "total_minutes": 5
    }
```

**Bài 4.** `DEVNULL` không phải terminal nên điều kiện `isatty()` phải ngăn lời nhắc ngay cả khi không có cờ. Ca có `--no-input` chỉ chứng minh một nhánh khác, không chứng minh ứng dụng tự nhận biết nguồn nhập không tương tác:

```python
def test_no_source_and_no_flag_with_closed_stdin(tmp_path):
    result = subprocess.run(
        [sys.executable, str(CLI)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=tmp_path,
        env=cli_env(),
        timeout=5,
        check=False,
        shell=False,
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert "provide SOURCE" in result.stderr
    assert "Input file (or -):" not in result.stderr
```

Không thêm `input=` vào ca dùng `stdin=DEVNULL`. Nếu ca bị timeout, để test thất bại thay vì bỏ qua vì đó chính là dấu hiệu vi phạm yêu cầu không chờ nhập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể kết luận CLI thất bại chỉ từ việc `stderr` khác rỗng?
2. Vì sao `--no-input -` vẫn được phép đọc stdin? EOF khác một dòng trống ở điểm nào?
3. `shell=False` có tự kiểm tra tính hợp lệ của giá trị `--format` và làm tên tệp `-minutes.txt` hết giống tùy chọn không?
4. Khi đầu ra là JSON, parse thành công đã đủ chứng minh toàn bộ hợp đồng CLI chưa? Cần kiểm tra thêm gì?
5. Điều gì xảy ra nếu phần khởi chạy gọi `main()` nhưng không dùng `raise SystemExit(main())`? Tầng kiểm thử nào phát hiện được sự khác biệt?
6. Vì sao test `--no-input` với pipe chưa đủ chứng minh cờ này ngăn lời nhắc khi chạy trong terminal? Ca mô phỏng nào trong bài bù khoảng trống đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `stderr` có thể chứa cảnh báo trong một lần chạy vẫn thành công. Phải đối chiếu hợp đồng và mã thoát, đồng thời xác nhận `stdout` có kết quả đúng; không dùng tên luồng như một quy tắc suy đoán kết quả.
2. Cờ cấm hội thoại, không cấm dữ liệu do người gọi chọn rõ bằng `SOURCE=-`. EOF kết thúc nguồn nhập; dòng trống chỉ là một dòng dữ liệu và trong mẫu này bị bỏ qua, không kết thúc lần đọc.
3. Không. `shell=False` tránh shell diễn giải token nhưng parser vẫn chịu trách nhiệm kiểm tra `choices` và nhận diện tùy chọn. Tên tệp tương đối bắt đầu bằng dấu gạch ngang vẫn cần đứng sau dấu `--` theo cách dùng trong bài.
4. Chưa đủ vì JSON hợp lệ vẫn có thể sai khóa, kiểu hoặc giá trị, đi kèm mã lỗi hay chẩn đoán ngoài hợp đồng. Cần assert nội dung đã parse, mã thoát, `stderr` và quy tắc xuống dòng; không dùng `.strip()` để che dấu khoảng trắng không được phép.
5. Giá trị nguyên `main()` trả về bị bỏ qua, nên nhánh trả 3 có thể trở thành mã thoát tiến trình 0. Test gọi hàm chỉ thấy giá trị 3; test tiến trình thật kiểm tra `returncode` mới phát hiện lỗi nối entry point này.
6. Với pipe, `isatty()` đã là `False`; chương trình có thể không hỏi chỉ nhờ điều kiện này ngay cả khi quên kiểm tra cờ. `test_no_input_forbids_prompt_even_with_terminal` dùng `TTYBuffer` có `isatty() == True` để buộc bài kiểm thử đi qua tình huống cờ `--no-input` thực sự phải ngăn lời nhắc. Mô phỏng này kiểm tra nhánh quyết định, không thay thế test terminal thật nếu ứng dụng có xử lý phím hoặc giao diện TTY phức tạp.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi mã 0, 1, 2, 3 có ca đại diện đối chiếu mã thoát, `stdout` và `stderr` theo bảng hợp đồng.
- [ ] Ca JSON kiểm tra đối tượng, giá trị và dấu xuống dòng, không chỉ tìm một chuỗi con trong đầu ra.
- [ ] Ca lỗi dữ liệu sau bản ghi đúng xác nhận `stdout` rỗng, không có báo cáo thành công một phần.
- [ ] Ca stdin rỗng, chỉ có dòng trống và thiếu `\n` cuối phân biệt được các biên tương ứng.
- [ ] Có ca thiếu nguồn với `--no-input`, ca TTY mô phỏng và ca không có cờ nhưng stdin không phải terminal.
- [ ] Fixture chỉ chứa dữ liệu tổng hợp, nằm trong `tmp_path`; không truy cập mạng hay dữ liệu sản xuất.
- [ ] Mọi lần chạy tiến trình dùng danh sách token lành tính, `sys.executable`, đường dẫn CLI rõ ràng và `shell=False`.
- [ ] Mỗi tiến trình có timeout; stdin được cấp chuỗi kèm EOF hoặc `DEVNULL`, không trộn cả hai cách trong một lời gọi.
- [ ] `stdout` và `stderr` được capture riêng; timeout, lỗi khởi động và ngoại lệ ngoài dự kiến làm test thất bại.
- [ ] Ca đường dẫn có khoảng trắng và tên bắt đầu bằng dấu gạch ngang chạy đúng từ thư mục tạm.
- [ ] Môi trường chỉ chuẩn hóa biến cần thiết, không ghi token hay toàn bộ biến môi trường vào log CI.
- [ ] Nếu phát hành gói cài được, smoke test gọi entry point của artifact đã cài ngoài source tree, không dùng kết quả chạy script để thay thế.

## Kết luận

Một bộ kiểm thử CLI đáng tin cậy xác nhận đồng thời cách nhận đối số, việc kết thúc stdin, nội dung và vị trí đầu ra, mã thoát thực và hành vi khi không có người ngồi trước terminal. Giữ phần lớn ca kiểm thử ở tầng hàm, bổ sung một nhóm tiến trình thật có fixture tổng hợp, môi trường rõ ràng và timeout hữu hạn. Khi ứng dụng được đóng gói, tiếp tục kiểm tra đúng entry point mà người dùng sẽ gọi, thay vì chỉ kiểm tra mã nguồn bên trong.

## Tài liệu tham khảo

- [Python: subprocess](https://docs.python.org/3/library/subprocess.html) — Tra cứu `run()`, `input`, `capture_output`, `DEVNULL`, `timeout`, `check` và ý nghĩa `returncode`.
- [Python: argparse](https://docs.python.org/3/library/argparse.html) — Tra cứu đối số vị trí, `choices`, dấu `--`, trợ giúp và lỗi sử dụng do parser tạo.
- [Python: sys](https://docs.python.org/3/library/sys.html) — Tra cứu `sys.executable`, các luồng chuẩn và cơ chế kết thúc tiến trình qua `SystemExit`.
- [pytest: How to capture stdout/stderr output](https://docs.pytest.org/en/stable/how-to/capture-stdout-stderr.html) — Phân biệt capture ở mức `sys` và file descriptor, cách đọc kết quả từ fixture `capsys` và `capfd`.
