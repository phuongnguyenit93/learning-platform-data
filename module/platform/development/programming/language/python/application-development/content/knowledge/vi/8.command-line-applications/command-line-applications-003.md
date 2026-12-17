# Tổ chức ứng dụng CLI bằng Click hoặc Typer

> **Trọng tâm bài học:** Tổ chức cây lệnh Click hoặc Typer sao cho tham số, cấu hình, đầu ra và mã thoát tạo thành một giao diện có thể kiểm thử. **Nguyên tắc cốt lõi:** Adapter CLI chỉ xử lý tương tác với terminal; nghiệp vụ và dịch vụ đọc tệp phải dùng lại được mà không phụ thuộc Click hoặc Typer.

## Mục tiêu học tập

- Thiết kế cây lệnh có nhóm, đối số và tùy chọn với phạm vi khai báo rõ ràng.
- Tách phép tính thuần, dịch vụ I/O và callback CLI thành các thành phần độc lập.
- Triển khai cùng một dịch vụ qua adapter Click hoặc Typer, có kiểm tra kiểu và giới hạn đầu vào.
- Kiểm chứng độ ưu tiên cấu hình, luồng `stdout`/`stderr` và mã thoát bằng dữ liệu cụ thể.
- Đóng gói entry point và xây dựng kiểm thử ở cả ranh giới nghiệp vụ lẫn tiến trình đã cài đặt.

Một CLI tốt không chỉ nhận được tham số từ terminal. Nó cần có cấu trúc lệnh dễ đoán, thông báo lỗi hữu ích, mã thoát nhất quán và phần nghiệp vụ có thể kiểm thử mà không phải mở terminal. Khi chương trình được đóng gói và phát hành, các chi tiết như tên lệnh, vị trí tùy chọn và cấu trúc đầu ra còn trở thành giao diện mà người dùng và script khác phụ thuộc vào.

Click và Typer giúp xây dựng lớp giao diện đó. Click khai báo tham số bằng decorator và kiểu của Click; Typer dùng type hint của Python để xây dựng lệnh trên nền Click. Cả hai đều phù hợp với ứng dụng Python có nhiều lệnh con. Điểm quan trọng hơn việc chọn thư viện là không để thư viện CLI trở thành nơi chứa toàn bộ nghiệp vụ.

Bài học sử dụng một công cụ đọc tệp văn bản tên `textkit`. Bản hoàn chỉnh dùng Click, sau đó một adapter Typer cho thấy cách thay giao diện mà không viết lại nghiệp vụ. Công cụ chỉ đọc tệp và ghi kết quả ra terminal, không sửa tệp đầu vào.

## 1. Xác định giao diện lệnh trước khi viết callback

CLI là một dạng API dành cho cả con người và chương trình. Trước khi viết mã, hãy phác thảo những câu lệnh mà người dùng sẽ gõ:

```console
textkit --help
textkit file --help
textkit file stats notes.txt
textkit file stats notes.txt --format json
textkit file preview notes.txt --lines 3
textkit --encoding utf-8 --verbose file stats notes.txt
```

Cây lệnh tương ứng:

```text
textkit
├── tùy chọn chung: --encoding, --verbose
└── file
    ├── stats PATH [--format text|json]
    └── preview PATH [--lines N]
```

Ở đây, `file` gom một nhóm thao tác liên quan. Với CLI chỉ có hai thao tác, nhóm này chưa bắt buộc; nó có ích nếu dự kiến có thêm nhóm `config`, `database` hoặc `server`. Không cần tạo nhiều tầng nhóm chỉ để phản ánh cây thư mục mã nguồn.

Phân biệt ba thành phần:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Lệnh con | `stats` | Chọn hành động |
| Đối số vị trí | `notes.txt` | Chỉ ra đối tượng chính của hành động |
| Tùy chọn | `--format json` | Điều chỉnh cách thực hiện hoặc hiển thị |

Trong thiết kế này, `--encoding` và `--verbose` thuộc lệnh gốc. Vì vậy phải đặt chúng trước `file`. Không giả định rằng tùy chọn của lệnh gốc có thể xuất hiện ở bất kỳ vị trí nào:

```console
# Đúng với thiết kế trong bài
textkit --encoding utf-8 file stats notes.txt

# --encoding không phải tùy chọn của stats
textkit file stats notes.txt --encoding utf-8
```

Viết rõ phạm vi tham số trong trợ giúp giúp tránh một lớp lỗi thường gặp ở CLI có lệnh lồng nhau.

### Hợp đồng đầu ra

Công cụ có những quy ước sau:

- `stats` mặc định xuất ba dòng dễ đọc: số ký tự, số từ và số dòng.
- `stats --format json` xuất đúng một đối tượng JSON ra `stdout`.
- `preview` xuất tối đa `N` dòng đầu, không ghi ngược vào tệp.
- Thông báo chẩn đoán khi có `--verbose` đi vào `stderr`.
- Lỗi nhập lệnh như thiếu đối số hoặc `--lines 0` có mã thoát `2`.
- Không đọc được nội dung, chẳng hạn do sai encoding, có mã thoát `1`.
- Thành công và yêu cầu `--help` có mã thoát `0`.

Mã thoát `1` và `2` ở đây là hợp đồng của các nhánh lỗi được triển khai trong bài, không phải khẳng định rằng mọi CLI Python đều phải có đúng các mã này.

## 2. Chọn Click hay Typer

| Tiêu chí | Click | Typer |
|---|---|---|
| Khai báo tham số | `@click.option`, `@click.argument`, kiểu Click | Type hint cùng `typer.Option`, `typer.Argument` |
| Dấu hiệu nhận biết kiểu đầu vào | `type=click.Path(...)`, `click.IntRange(...)` | `Path`, `int`, `Enum`, `Annotated` |
| Chia nhóm lệnh | `Group`, decorator nhóm | `Typer` con và `add_typer` |
| Truyền trạng thái dùng chung | `Context.obj`, `pass_obj` | `Context.obj` |
| Kiểm thử giao diện | `click.testing.CliRunner` | `typer.testing.CliRunner` |
| Cách tổ chức phù hợp | Khai báo giao diện tường minh, kiểm soát trực tiếp Click | Dự án muốn khai báo CLI gần với chữ ký hàm có type hint |

Nên chọn một cách làm nhất quán cho giao diện chính. Không cần trộn decorator Click và decorator Typer trên cùng hàm. Nếu đã có CLI Click ổn định, chỉ đổi sang Typer khi lợi ích cụ thể đáng với chi phí kiểm thử lại giao diện.

Typer suy ra được nhiều thông tin từ kiểu, nhưng không tự hiểu mọi quy tắc nghiệp vụ. Chẳng hạn `int` không tự có nghĩa là số dương, và `Path` không tự có nghĩa là tệp tồn tại. Vẫn cần khai báo ràng buộc hoặc kiểm tra rõ ràng.

## 3. Tách lớp giao diện khỏi nghiệp vụ và I/O

Cấu trúc dự án mẫu:

```text
textkit-project/
├── pyproject.toml
├── src/
│   └── textkit/
│       ├── __init__.py
│       ├── __main__.py
│       ├── domain.py
│       ├── services.py
│       └── cli_click.py
└── tests/
    ├── test_domain.py
    └── test_cli.py
```

`__init__.py` có thể để rỗng. Ba phần chính có trách nhiệm riêng:

```text
Click hoặc Typer
    │ phân tích tham số, hiển thị trợ giúp, chọn định dạng, mã thoát
    ▼
services.py
    │ đọc tệp, chuyển lỗi I/O thành lỗi của ứng dụng
    ▼
domain.py
      tính toán thuần trên chuỗi, không biết terminal là gì
```

Không để `domain.py` gọi `click.echo`, đọc `sys.argv` hay kết thúc tiến trình. Nhờ đó cùng một hàm đếm có thể được gọi từ bài kiểm thử, tác vụ nền hoặc API web trong tương lai.

Luồng xử lý thành công và hai nhóm lỗi chính được tách ngay tại ranh giới chịu trách nhiệm:

```mermaid
flowchart TD
    A["CLI Click hoặc Typer"] --> B["Phân tích và kiểm tra tham số"]
    B -->|Hợp lệ| C["Tạo Settings và gọi callback"]
    C --> D["services.py đọc tệp"]
    D -->|Đọc thành công| E["domain.py tính dữ liệu thuần"]
    E --> F["Callback định dạng stdout và thoát 0"]
    D -->|InputReadError| G["Adapter ghi stderr và thoát 1"]
    B -->|Tham số không hợp lệ| H["Báo lỗi sử dụng và thoát 2"]
```

Sơ đồ mô tả lệnh `stats`; với `preview`, dịch vụ trả về các dòng văn bản mà không cần gọi hàm thống kê. Lỗi lập trình ngoài dự kiến không đi qua nhánh `InputReadError` để tránh che giấu lỗi của mã nguồn.

### 3.1. Nghiệp vụ thuần

Tệp `src/textkit/domain.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class TextStats:
    characters: int
    words: int
    lines: int


def analyze_text(text: str) -> TextStats:
    return TextStats(
        characters=len(text),
        words=len(text.split()),
        lines=len(text.splitlines()),
    )
```

Cần định nghĩa đúng ý nghĩa các phép đếm:

- `characters` là số phần tử của chuỗi Python, không phải số byte của tệp. Nó cũng không bảo đảm bằng số ký tự hiển thị mà mắt người nhìn thấy khi có dấu kết hợp hoặc emoji ghép.
- `words` là số cụm được phân tách bởi khoảng trắng theo `str.split()`. Đây không phải bộ tách từ ngôn ngữ tự nhiên, đặc biệt với tiếng Việt.
- `lines` dùng `splitlines()`: chuỗi rỗng có `0` dòng; dấu xuống dòng ở cuối không tạo thêm một dòng rỗng trong kết quả.

Với chuỗi `"Xin chào\nPython CLI\n"`, kết quả là `20` ký tự, `4` cụm từ theo khoảng trắng và `2` dòng. Các định nghĩa này quan trọng hơn việc gọi chung chung là “đếm từ và ký tự”.

### 3.2. Dịch vụ đọc tệp

Tệp `src/textkit/services.py`:

```python
from pathlib import Path

from .domain import TextStats, analyze_text


class InputReadError(Exception):
    """Không thể đọc đầu vào theo yêu cầu của ứng dụng."""


def read_text(path: Path, encoding: str) -> str:
    try:
        return path.read_text(encoding=encoding)
    except (OSError, UnicodeError, LookupError) as exc:
        raise InputReadError(
            f"Không đọc được tệp {path} với encoding {encoding}: {exc}"
        ) from exc


def analyze_file(path: Path, encoding: str) -> TextStats:
    return analyze_text(read_text(path, encoding))


def preview_file(path: Path, encoding: str, limit: int) -> list[str]:
    if limit < 1:
        raise ValueError("limit phải lớn hơn hoặc bằng 1")
    return read_text(path, encoding).splitlines()[:limit]
```

`OSError` bao gồm các lỗi hệ điều hành như tệp biến mất hoặc không đủ quyền đọc. `UnicodeError` xử lý lỗi giải mã; `LookupError` xử lý tên encoding không tồn tại. Tệp có thể vượt qua kiểm tra tham số rồi vẫn không đọc được vì trạng thái hệ thống đã thay đổi, nên kiểm tra đường dẫn của CLI không thay thế việc bắt lỗi khi mở tệp.

Dịch vụ không quyết định lỗi phải có mã thoát nào. Nó chỉ đưa ra lỗi mà lớp giao diện hiểu được. Dùng `raise ... from exc` giữ lại nguyên nhân cho việc chẩn đoán, trong khi CLI có thể chỉ hiển thị thông báo ngắn.

Ví dụ đọc toàn bộ tệp vào bộ nhớ để giữ trọng tâm ở cấu trúc CLI. `preview_file` cũng đọc toàn bộ tệp rồi mới cắt dòng, không phải cách đọc tiết kiệm bộ nhớ. Với tệp lớn, cần thiết kế đọc theo dòng hoặc theo khối và xem lại thuật toán đếm; không nên quảng bá bản này như công cụ xử lý tệp dung lượng bất kỳ.

## 4. Xây dựng adapter Click hoàn chỉnh

Tệp `src/textkit/cli_click.py`:

```python
from dataclasses import asdict, dataclass
import json
from pathlib import Path

import click

from .services import InputReadError, analyze_file, preview_file


@dataclass(frozen=True)
class Settings:
    encoding: str
    verbose: bool


INPUT_FILE = click.Path(
    exists=True,
    file_okay=True,
    dir_okay=False,
    readable=True,
    path_type=Path,
)


@click.group()
@click.option(
    "--encoding",
    default="utf-8",
    envvar="TEXTKIT_ENCODING",
    show_default=True,
    show_envvar=True,
    help="Encoding dùng để đọc tệp.",
)
@click.option("--verbose", is_flag=True, help="Hiện thông tin chẩn đoán.")
@click.pass_context
def app(ctx: click.Context, encoding: str, verbose: bool) -> None:
    """Đọc và phân tích tệp văn bản."""
    ctx.obj = Settings(encoding=encoding, verbose=verbose)


@app.group("file")
def file_group() -> None:
    """Các thao tác chỉ đọc trên tệp."""


@file_group.command("stats")
@click.argument("path", type=INPUT_FILE)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"], case_sensitive=True),
    default="text",
    show_default=True,
    help="Định dạng kết quả.",
)
@click.pass_obj
def stats(settings: Settings, path: Path, output_format: str) -> None:
    """Đếm ký tự, cụm từ theo khoảng trắng và dòng của PATH."""
    if settings.verbose:
        click.echo(f"Đang đọc {path}", err=True)

    try:
        result = analyze_file(path, settings.encoding)
    except InputReadError as exc:
        raise click.ClickException(str(exc)) from exc

    if output_format == "json":
        click.echo(json.dumps(asdict(result), ensure_ascii=False, sort_keys=True))
    else:
        click.echo(f"Ký tự: {result.characters}")
        click.echo(f"Từ: {result.words}")
        click.echo(f"Dòng: {result.lines}")


@file_group.command("preview")
@click.argument("path", type=INPUT_FILE)
@click.option(
    "--lines",
    "line_limit",
    type=click.IntRange(min=1),
    default=10,
    show_default=True,
    help="Số dòng đầu tối đa cần hiện.",
)
@click.pass_obj
def preview(settings: Settings, path: Path, line_limit: int) -> None:
    """Hiện phần đầu của PATH mà không sửa tệp."""
    if settings.verbose:
        click.echo(f"Đang đọc {path}", err=True)

    try:
        lines = preview_file(path, settings.encoding, line_limit)
    except InputReadError as exc:
        raise click.ClickException(str(exc)) from exc

    for line in lines:
        click.echo(line)


def main() -> None:
    app(prog_name="textkit")


if __name__ == "__main__":
    main()
```

### Những chi tiết đáng chú ý

**Context không phải biến toàn cục.** Callback gốc tạo một `Settings` cho mỗi lần gọi CLI. `@click.pass_obj` lấy đối tượng đó từ context hiện tại hoặc context cha gần nhất có `obj`. Nhóm `file` không ghi đè `obj`, nên các lệnh bên dưới nhận được cấu hình từ gốc. Nếu sau này một nhóm con thay `ctx.obj`, phải thiết kế lại cách lấy cấu hình thay vì giả định luôn nhận đúng kiểu.

**Tên tùy chọn không nhất thiết trùng tên biến Python.** Khai báo `"--format", "output_format"` cho phép giao diện dùng tên ngắn, trong khi hàm nhận biến rõ nghĩa và không che khuất hàm dựng sẵn `format`. Tương tự, `--lines` ánh xạ vào `line_limit`.

**Kiểu của Click thực hiện chuyển đổi và kiểm tra đầu vào.** `path_type=Path` bảo đảm callback nhận `pathlib.Path`, không phải chuỗi. `Choice` giới hạn định dạng, còn `IntRange(min=1)` từ chối `0`, số âm và dữ liệu không phải số nguyên trước khi gọi nghiệp vụ.

**Không bắt `Exception` một cách bao trùm.** Chỉ lỗi dự kiến `InputReadError` được chuyển thành `ClickException`. Nếu lập trình sai, chẳng hạn gọi nhầm thuộc tính, lỗi đó cần xuất hiện trong kiểm thử thay vì bị ngụy trang thành “tệp không hợp lệ”.

**`preview` là đầu ra văn bản đã chuẩn hóa.** Mỗi phần tử của `splitlines()` được xuất thành một dòng terminal. Kết quả không bảo toàn kiểu xuống dòng gốc hoặc việc dòng cuối có dấu xuống dòng hay không. Nếu cần sao chép nguyên byte, đó là chức năng khác và nên có hợp đồng riêng.

## 5. Đóng gói để người dùng gọi bằng tên lệnh

Tệp `pyproject.toml` tối thiểu cho bản Click:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "textkit-example"
version = "0.1.0"
description = "CLI đọc và phân tích tệp văn bản"
requires-python = ">=3.10"
dependencies = ["click>=8.1,<9"]

[project.scripts]
textkit = "textkit.cli_click:main"

[project.optional-dependencies]
test = ["pytest>=7"]

[tool.setuptools.packages.find]
where = ["src"]
```

Tên gói phân phối là `textkit-example`, tên package import là `textkit` và tên lệnh được cài là `textkit`. Ba tên này phục vụ ba mục đích khác nhau, không buộc phải giống nhau.

Tệp `src/textkit/__main__.py`:

```python
from .cli_click import main


if __name__ == "__main__":
    main()
```

Từ thư mục có `pyproject.toml`, tạo môi trường và cài bản phát triển:

```console
python -m venv .venv
# Kích hoạt môi trường theo shell đang dùng, rồi chạy:
python -m pip install -e ".[test]"
textkit --help
python -m textkit --help
```

`[project.scripts]` là điểm vào được công cụ cài đặt tạo ra. `python -m textkit` chạy `__main__.py`. Cả hai đều dẫn tới cùng `main`, tránh việc một cách gọi dùng cấu hình khác cách còn lại.

Cài editable tiện khi phát triển vì thay đổi mã nguồn được dùng trực tiếp trong môi trường đó. Trước phát hành, vẫn cần kiểm thử gói xây dựng trong môi trường sạch, không chỉ kiểm tra checkout đang cài editable:

```console
python -m pip install build
python -m build
```

Bước xây dựng tạo artifact trong `dist/`. Trong một môi trường kiểm thử riêng, cài đúng tệp wheel vừa tạo và thử `textkit --help` cùng một lệnh đọc tệp. Cách này phát hiện thiếu module trong gói, sai điểm vào hoặc phụ thuộc chưa được khai báo. Các khoảng phiên bản trong ví dụ là ràng buộc minh họa, không phải lockfile; dự án thật nên cố định môi trường kiểm thử để kết quả có thể tái lập.

Không cần sửa `sys.path`, yêu cầu người dùng đứng trong `src/` hoặc chạy trực tiếp `python src/textkit/cli_click.py`. Cách chạy trực tiếp tệp bên trong package còn có thể làm hỏng relative import như `from .services import ...`.

## 6. Cấu hình, đầu ra và lỗi là một phần của thiết kế

### 6.1. Độ ưu tiên cấu hình

Trong ví dụ, `--encoding` có giá trị mặc định và có nguồn từ biến môi trường:

```text
giá trị người dùng truyền qua --encoding
    > TEXTKIT_ENCODING
    > mặc định utf-8
```

Ví dụ trong shell POSIX:

```console
TEXTKIT_ENCODING=utf-8 textkit file stats notes.txt
TEXTKIT_ENCODING=ascii textkit --encoding utf-8 file stats notes.txt
```

Lệnh thứ hai vẫn dùng UTF-8 vì tùy chọn truyền trực tiếp có ưu tiên cao hơn biến môi trường. Nếu bổ sung tệp cấu hình, hãy xác định rõ vị trí của nó trong thứ tự ưu tiên và kiểm thử, thay vì để thứ tự các câu lệnh gán biến quyết định ngầm.

Không nên biến mọi cấu hình thành prompt. Prompt chờ nhập liệu có thể treo pipeline hoặc tác vụ nền. Với lệnh dành cho tự động hóa, cần tham số đầy đủ hoặc thông báo thiếu dữ kiện và thoát. Nếu có thao tác phá hủy, thiết kế xác nhận riêng như `--yes` trong phạm vi phù hợp, không hỏi xác nhận trong lệnh chỉ đọc.

### 6.2. Tách `stdout` và `stderr`

Trong shell POSIX:

```console
textkit --verbose file stats notes.txt --format json > stats.json 2> diagnostics.log
```

- `stats.json` chỉ chứa JSON để chương trình khác đọc.
- `diagnostics.log` chứa thông tin như “Đang đọc …”.
- Mã thoát vẫn cần được kiểm tra; tệp đầu ra tồn tại không đồng nghĩa lệnh thành công.

Không thêm lời chào, thanh tiến trình hoặc log vào đầu JSON. Khi cần schema ổn định, cũng không tùy tiện đổi tên khóa `characters`, `words`, `lines` trong một bản vá nhỏ. Người dùng có thể đã viết script dựa vào chúng.

`click.echo` xử lý việc xuất dữ liệu theo môi trường terminal thuận tiện hơn việc rải nhiều lệnh `print`. Với output máy đọc, vẫn phải chủ động chọn dữ liệu và định dạng; thư viện không tự bảo đảm hợp đồng này.

### 6.3. Chọn lớp lỗi thích hợp

| Tình huống | Nơi xử lý | Kết quả trong ví dụ |
|---|---|---|
| Thiếu `PATH` | Bộ phân tích tham số | Usage error, mã `2` |
| `--format xml` | `click.Choice` | Usage error, mã `2` |
| `--lines 0` | `click.IntRange` | Usage error, mã `2` |
| Đường dẫn không tồn tại lúc phân tích tham số | `click.Path` | Usage error, mã `2` |
| Tệp mất sau bước kiểm tra | Dịch vụ đọc tệp | Thông báo lỗi, mã `1` |
| Nội dung không giải mã được | Dịch vụ đọc tệp | Thông báo lỗi, mã `1` |
| Sai sót lập trình ngoài dự kiến | Kiểm thử và cơ chế báo lỗi của ứng dụng | Không đổi thành lỗi người dùng một cách mù quáng |

Nếu có ràng buộc không biểu diễn được bằng kiểu tham số, có thể dùng callback kiểm tra tham số hoặc `click.BadParameter`. Quy tắc nghiệp vụ quan trọng vẫn nên tồn tại ở lớp dịch vụ để những đầu vào không đi qua CLI cũng được kiểm tra.

## 7. Một adapter Typer dùng lại cùng dịch vụ

Nếu muốn dùng Typer, giữ nguyên `domain.py` và `services.py`. Thêm `src/textkit/cli_typer.py` như dưới đây. Ví dụ dùng `typing.Annotated`, cần Python 3.10 trở lên theo cấu hình dự án; phải cài một phiên bản Typer hỗ trợ cách khai báo này và tương thích với Click trong môi trường đã khóa.

```python
from dataclasses import asdict, dataclass
from enum import Enum
import json
from pathlib import Path
from typing import Annotated

import typer

from .services import InputReadError, analyze_file, preview_file


@dataclass(frozen=True)
class Settings:
    encoding: str
    verbose: bool


class OutputFormat(str, Enum):
    text = "text"
    json = "json"


app = typer.Typer(help="Đọc và phân tích tệp văn bản.", no_args_is_help=True)
file_app = typer.Typer(help="Các thao tác chỉ đọc trên tệp.", no_args_is_help=True)
app.add_typer(file_app, name="file")


@app.callback()
def configure(
    ctx: typer.Context,
    encoding: Annotated[
        str,
        typer.Option(
            "--encoding",
            envvar="TEXTKIT_ENCODING",
            help="Encoding dùng để đọc tệp.",
        ),
    ] = "utf-8",
    verbose: Annotated[
        bool,
        typer.Option("--verbose", help="Hiện thông tin chẩn đoán."),
    ] = False,
) -> None:
    ctx.obj = Settings(encoding=encoding, verbose=verbose)


@file_app.command("stats")
def stats(
    ctx: typer.Context,
    path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ],
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Định dạng kết quả."),
    ] = OutputFormat.text,
) -> None:
    settings: Settings = ctx.obj
    if settings.verbose:
        typer.echo(f"Đang đọc {path}", err=True)

    try:
        result = analyze_file(path, settings.encoding)
    except InputReadError as exc:
        typer.echo(f"Lỗi: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if output_format == OutputFormat.json:
        typer.echo(json.dumps(asdict(result), ensure_ascii=False, sort_keys=True))
    else:
        typer.echo(f"Ký tự: {result.characters}")
        typer.echo(f"Từ: {result.words}")
        typer.echo(f"Dòng: {result.lines}")


@file_app.command("preview")
def preview(
    ctx: typer.Context,
    path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ],
    line_limit: Annotated[
        int,
        typer.Option("--lines", min=1, help="Số dòng đầu tối đa cần hiện."),
    ] = 10,
) -> None:
    settings: Settings = ctx.obj
    if settings.verbose:
        typer.echo(f"Đang đọc {path}", err=True)

    try:
        lines = preview_file(path, settings.encoding, line_limit)
    except InputReadError as exc:
        typer.echo(f"Lỗi: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    for line in lines:
        typer.echo(line)


def main() -> None:
    app(prog_name="textkit")


if __name__ == "__main__":
    main()
```

Những khác biệt cần hiểu:

1. `Annotated[Path, typer.Argument(...)]` vừa giữ kiểu `Path` cho Python, vừa cung cấp quy tắc CLI cho Typer.
2. `Enum` mô tả tập giá trị của `--format`; người dùng không thể truyền tùy ý `xml`.
3. `min=1` là ràng buộc bổ sung cho `int`; type hint `int` đơn thuần chưa đủ.
4. Callback gốc vẫn là nơi tạo cấu hình dùng chung. Việc thêm các nhóm bằng `add_typer` không tự tạo hoặc phân giải cấu hình cho ứng dụng.
5. Adapter này chủ động in lỗi vào `stderr` rồi ném `typer.Exit(code=1)`. Dịch vụ không phải import Typer hoặc tự thoát tiến trình.

Để chọn Typer làm giao diện chính, thêm `typer` vào danh sách phụ thuộc, cài lại môi trường rồi đổi điểm vào:

```toml
[project.scripts]
textkit = "textkit.cli_typer:main"
```

Đồng thời đổi import trong `__main__.py` thành `from .cli_typer import main`. Nếu vẫn giữ cả hai adapter để so sánh, có thể dùng hai tên lệnh khác nhau, nhưng phải ghi rõ adapter nào là giao diện được phát hành chính thức. Không định nghĩa cùng một tên script hai lần trong TOML.

Bản Click và bản Typer ở đây tương đương về thao tác và dữ liệu trả về; cách dựng trợ giúp và trình bày lỗi có thể khác. Không nên khẳng định rằng thay adapter sẽ giữ nguyên từng ký tự output mà chưa kiểm thử.

## 8. Kiểm thử ở hai ranh giới

### 8.1. Kiểm thử nghiệp vụ không cần CLI

Tệp `tests/test_domain.py`:

```python
from textkit.domain import TextStats, analyze_text


def test_analyze_text() -> None:
    assert analyze_text("Xin chào\nPython CLI\n") == TextStats(
        characters=20,
        words=4,
        lines=2,
    )


def test_empty_text() -> None:
    assert analyze_text("") == TextStats(characters=0, words=0, lines=0)


def test_trailing_newline_does_not_add_empty_line() -> None:
    assert analyze_text("a\n").lines == 1
```

Những test này xác định định nghĩa phép đếm. Chúng không phụ thuộc tên lệnh, decorator hay cách hiển thị trợ giúp.

### 8.2. Kiểm thử giao diện Click bằng `CliRunner`

Tệp `tests/test_cli.py`:

```python
import json
from pathlib import Path

from click.testing import CliRunner

from textkit.cli_click import app


def make_input(tmp_path: Path) -> Path:
    path = tmp_path / "sample.txt"
    path.write_text("Xin chào\nPython CLI\n", encoding="utf-8")
    return path


def test_help() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "file" in result.output


def test_stats_json(tmp_path: Path) -> None:
    path = make_input(tmp_path)
    result = CliRunner().invoke(
        app,
        ["file", "stats", str(path), "--format", "json"],
        env={"TEXTKIT_ENCODING": "utf-8"},
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "characters": 20,
        "words": 4,
        "lines": 2,
    }


def test_preview(tmp_path: Path) -> None:
    path = make_input(tmp_path)
    result = CliRunner().invoke(
        app,
        ["file", "preview", str(path), "--lines", "1"],
        env={"TEXTKIT_ENCODING": "utf-8"},
    )
    assert result.exit_code == 0, result.output
    assert result.output == "Xin chào\n"


def test_invalid_line_limit(tmp_path: Path) -> None:
    path = make_input(tmp_path)
    result = CliRunner().invoke(
        app, ["file", "preview", str(path), "--lines", "0"]
    )
    assert result.exit_code == 2
    assert "--lines" in result.output


def test_decode_error(tmp_path: Path) -> None:
    path = make_input(tmp_path)
    result = CliRunner().invoke(
        app, ["--encoding", "ascii", "file", "stats", str(path)]
    )
    assert result.exit_code == 1
    assert "Không đọc được tệp" in result.output


def test_explicit_option_overrides_environment(tmp_path: Path) -> None:
    path = make_input(tmp_path)
    result = CliRunner().invoke(
        app,
        ["--encoding", "utf-8", "file", "stats", str(path)],
        env={"TEXTKIT_ENCODING": "ascii"},
    )
    assert result.exit_code == 0, result.output
```

Chạy sau khi cài phần phụ thuộc kiểm thử:

```console
python -m pytest
```

Truyền danh sách tham số cho `invoke`, không truyền một chuỗi mô phỏng shell với dấu nháy tùy tiện. Một đường dẫn có khoảng trắng vẫn là một phần tử danh sách, ví dụ `str(path)`.

`CliRunner` không tạo một tiến trình hệ điều hành độc lập. Nó gọi CLI trong môi trường kiểm thử và thu kết quả, phù hợp để kiểm tra tham số, output và mã thoát. Vì các runner có thể thay đổi trạng thái toàn cục như luồng nhập/xuất trong thời gian gọi, không dùng chung một phiên invoke theo kiểu chạy đồng thời trong nhiều luồng.

Đối với Typer, thay hai import liên quan tới adapter:

```python
from typer.testing import CliRunner
from textkit.cli_typer import app
```

Các test hợp đồng chính có thể giữ cùng dữ liệu đầu vào và kỳ vọng. Cách thu riêng `stdout`/`stderr` của runner có thể khác theo phiên bản Click/Typer; tránh chốt toàn bộ trang trợ giúp hoặc toàn bộ chuỗi lỗi do thư viện sinh ra nếu đó không phải giao diện cần cam kết. Để kiểm tra sự tách luồng quan trọng với pipeline, bổ sung một integration test chạy lệnh đã cài bằng `subprocess.run` với danh sách đối số, `capture_output=True`, `text=True`, `check=False` và kiểm tra `returncode`, `stdout`, `stderr` riêng biệt.

Ngoài các test mẫu, nên có các trường hợp:

- Tệp rỗng, nhiều dòng trống, tên đường dẫn chứa khoảng trắng và ký tự Unicode.
- Đường dẫn không tồn tại hoặc là thư mục.
- Tên encoding không hợp lệ.
- `--format` nằm ngoài tập giá trị cho phép.
- JSON vẫn phân tích được khi bật `--verbose` và thu riêng hai luồng.
- Tệp không bị sửa sau khi gọi cả hai lệnh.
- Entry point hoạt động sau khi cài wheel trong môi trường sạch.

Không cần giả lập terminal thật cho mọi phép tính. Chỉ dùng integration test ở ranh giới mà unit test không bao phủ được, như gói cài đặt, tiến trình và luồng đầu ra.

## 9. Mở rộng khi CLI có nhiều nhóm lệnh

Khi số lệnh tăng, không nên để một tệp adapter dài mãi. Có thể tách như sau:

```text
textkit/
├── domain.py
├── services.py
└── cli/
    ├── __init__.py
    ├── main.py
    ├── context.py
    ├── file_commands.py
    └── config_commands.py
```

Với Click, mỗi module có thể xuất một `Group`, rồi `main.py` đăng ký bằng `app.add_command(file_group)`. Với Typer, mỗi module có thể xuất một `Typer`, rồi đăng ký bằng `app.add_typer(file_app, name="file")`.

Nguyên tắc tách module:

- Tệp gốc lắp ghép cây lệnh, không chứa toàn bộ công việc.
- Cấu hình dùng chung nằm trong một kiểu dữ liệu nhỏ, không biến context thành túi chứa mọi đối tượng.
- Module nhóm lệnh không import ngược CLI gốc để lấy cấu hình. Truyền dữ liệu bằng context hoặc tham số để tránh vòng import.
- Không mở kết nối cơ sở dữ liệu, gọi API hoặc thực hiện tác vụ nền ngay khi import module.
- Không để `--help` cần kết nối dịch vụ bên ngoài mới chạy được.
- Tài nguyên đắt tiền nên được mở khi có lệnh thực sự cần và đóng trong `finally` hoặc context manager.

Nếu CLI bổ sung lệnh quản trị ứng dụng web, cùng một application service có thể được gọi từ CLI và từ lớp HTTP. Tuy vậy, tiến trình CLI là tiến trình riêng: không giả định nó dùng được bộ nhớ hoặc event loop đang tồn tại trong máy chủ WSGI/ASGI. Với nghiệp vụ bất đồng bộ, tạo ranh giới chạy async rõ ràng trong adapter phù hợp thay vì mặc định mọi framework CLI sẽ tự `await` callback.

Không lạm dụng context để ẩn mọi phụ thuộc. Hàm nghiệp vụ có chữ ký rõ ràng như `analyze_file(path, encoding)` dễ đọc và kiểm thử hơn hàm nhận context rồi tự lục lấy mọi cấu hình bên trong.

## 10. Sản phẩm mẫu: phát hành và sử dụng `textkit`

**Bối cảnh và đầu vào.** Một nhóm vận hành cần lấy thống kê JSON để đưa vào script và xem nhanh dòng đầu của báo cáo UTF-8. Dùng nguyên các tệp hoàn chỉnh ở mục 3–5: `domain.py`, `services.py`, `cli_click.py`, `__main__.py`, `pyproject.toml` và `__init__.py` rỗng. Đầu vào `notes.txt` có nội dung chính xác `"Xin chào\nPython CLI\n"`; các lệnh đi qua entry point đã cài, không chạy trực tiếp tệp Python bên trong `src/`.

**Quy trình đầu-cuối.** Từ thư mục dự án, trong môi trường ảo đã kích hoạt, cài ứng dụng rồi tạo dữ liệu và gọi entry point. Các lệnh chuyển hướng dưới đây dùng shell POSIX:

```console
python -m pip install -e ".[test]"
python -c 'from pathlib import Path; Path("notes.txt").write_text("Xin chào\nPython CLI\n", encoding="utf-8")'
textkit --encoding utf-8 --verbose file stats notes.txt --format json > stats.json 2> diagnostics.log
textkit --encoding utf-8 file preview notes.txt --lines 1
python -m pytest
```

**Sản phẩm đầu ra.** Lệnh thống kê thoát `0`; `stats.json` chứa đúng một đối tượng và một dấu xuống dòng cuối:

```json
{"characters": 20, "lines": 2, "words": 4}
```

`diagnostics.log` chứa `Đang đọc notes.txt` cùng dấu xuống dòng; không có thông báo này trong JSON. Lệnh xem trước thoát `0` và in `Xin chào` thành một dòng. Nội dung `notes.txt` không đổi sau cả hai thao tác. Các test ở mục 8 kiểm chứng dữ liệu, tham số, cấu hình và lỗi giải mã; khi nghiệm thu vẫn bổ sung kiểm tra tệp không bị sửa và luồng riêng biệt như đã nêu tại đó.

**Phân tích thiết kế:**

1. Cây `file stats` và `file preview` gom thao tác theo đối tượng thay vì theo tên module. Nhờ vậy có thể thêm nhóm khác mà không thay các lệnh đã phát hành.
2. `TextStats` là dữ liệu thuần, `Settings` là cấu hình theo lần gọi. Việc chuyển sang adapter Typer ở mục 7 không làm thay đổi thuật toán đếm hoặc buộc dịch vụ biết terminal là gì.
3. Chọn JSON có khóa ổn định cho script, văn bản cho người đọc và `stderr` cho log. Script có thể phân tích JSON mà không phải lọc bỏ câu chào hoặc thông báo chẩn đoán.
4. Entry point trỏ tới `main`, còn `__main__.py` dùng lại cùng hàm. Kiểm thử wheel trong môi trường sạch phát hiện lỗi đóng gói mà cài editable có thể bỏ sót.

**Nhánh ngoại lệ và biên.** Với cùng tệp có dấu tiếng Việt, `textkit --encoding ascii file stats notes.txt --format json` thoát `1`, ghi lỗi đọc vào `stderr` và không xuất JSON kết quả ra `stdout`. Với tệp rỗng hợp lệ, thống kê vẫn thành công và trả ba giá trị `0`; không nhầm dữ liệu rỗng với lỗi đọc. `--lines 0` bị từ chối trước khi đọc tệp với mã `2`. Ba nhánh này có hợp đồng riêng nên phải kiểm tra cả mã thoát lẫn dữ liệu, không chỉ xem lệnh có in gì hay không.

Sau khi kiểm thử thành công, xây dựng wheel theo mục 5, cài đúng artifact vào môi trường sạch và lặp lại ca thống kê trên. Sản phẩm được nghiệm thu gồm gói cài được, cây lệnh hoạt động và hợp đồng đầu ra đã kiểm chứng, không chỉ gồm một callback chạy trong trình soạn thảo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết phép đếm và đọc tệp ngay trong callback | Nghiệp vụ gắn với terminal, khó tái sử dụng và kiểm thử độc lập | Đưa phép đếm vào `analyze_text`, I/O vào `analyze_file`; callback chỉ gọi dịch vụ và định dạng kết quả |
| Dùng biến toàn cục để lưu encoding hiện tại | Trạng thái còn lại từ lần gọi trước làm các test ảnh hưởng nhau | Tạo `Settings` trong callback gốc mỗi lần gọi và truyền qua `ctx.obj` / `pass_obj` |
| Chỉ khai báo `Path` hoặc `int`, để `--lines 0` lọt vào dịch vụ | Kiểu dữ liệu không biểu diễn đầy đủ giới hạn nghiệp vụ | Dùng `click.IntRange(min=1)` hoặc `typer.Option(min=1)`; khai báo đường dẫn tồn tại và không phải thư mục |
| In log vào `stdout` cùng JSON | Bộ phân tích JSON của pipeline gặp dữ liệu không hợp lệ | Đổi `click.echo(message)` dành cho log thành `click.echo(message, err=True)` và test hai luồng riêng |
| In lỗi đọc rồi `return` bình thường | Callback kết thúc thành công, script tiếp tục với dữ liệu thiếu | Ném `click.ClickException` hoặc dùng `typer.Exit(code=1)` sau khi ghi lỗi vào `stderr` |
| Gọi `sys.exit` trong hàm nghiệp vụ | Lời gọi từ API hoặc test bị kết thúc thay vì nhận được lỗi để xử lý | Dịch vụ ném `InputReadError`; chỉ adapter chuyển lỗi thành mã thoát |
| Đổi `characters` thành `chars` hoặc đổi tên lệnh trong bản vá | Script cũ không tìm thấy khóa hoặc lệnh đã dùng | Giữ giao diện cũ, thêm test schema/tên lệnh; nếu cần thay đổi phá vỡ thì công bố phiên bản và lộ trình chuyển đổi |
| Luôn dùng prompt nhập encoding dù script đã truyền tham số | Pipeline không có người nhập có thể chờ vô hạn | Nhận cấu hình từ tùy chọn, môi trường hoặc mặc định; thiếu dữ kiện bắt buộc thì báo lỗi và thoát thay vì hỏi |
| Chỉ test `analyze_text`, bỏ qua entry point | Sai decorator, tên script hoặc gói thiếu module vẫn không bị phát hiện | Thêm test `CliRunner` cho tham số và cài wheel trong môi trường sạch để chạy `textkit --help` cùng ca đọc tệp |

Không bắt buộc mọi CLI nhỏ phải có tất cả các tầng như một hệ thống lớn. Mục tiêu là giữ ranh giới hữu ích: phần nào biết terminal, phần nào biết tệp hoặc cơ sở dữ liệu, phần nào chỉ xử lý nghiệp vụ.

## Bài thực hành

### Bài 1. Kiểm chứng thống kê cơ bản

Một tệp UTF-8 `report.txt` chứa chính xác `"A B\nC\n"`. Không có biến môi trường cấu hình bổ sung. Hãy viết lời gọi `textkit` xuất JSON, tính trước ba trường kết quả và viết các assertion với `CliRunner` để kiểm tra mã thoát cùng dữ liệu JSON. Đầu ra nộp gồm câu lệnh, đối tượng JSON dự kiến và test không phụ thuộc thứ tự khóa JSON. Giải thích vì sao dấu xuống dòng cuối không làm số dòng tăng thêm một.

### Bài 2. Từ chối tham số sai trước I/O

Cho tệp UTF-8 tồn tại tên `nhat ky.txt`, nội dung `"mot\nhai\n"`. Tạo ba ca kiểm thử độc lập: `preview --lines 0`, `stats --format xml` và `stats` với đường dẫn `missing.txt` được bảo đảm không tồn tại. Yêu cầu mỗi ca có danh sách đối số đúng, mã thoát dự kiến và một dấu hiệu trong thông báo nhận diện được tham số sai. Thêm một ca hợp lệ xem một dòng đầu từ `nhat ky.txt` để chứng minh khoảng trắng trong tên tệp không bị tách thành hai đối số. Đầu ra nộp là bốn ca test; không yêu cầu chốt nguyên văn toàn bộ thông báo do thư viện sinh ra.

### Bài 3. Bảo vệ pipeline và ưu tiên cấu hình

Cho tệp UTF-8 `accent.txt` chứa chính xác `"ế\n"`. Tiến trình có `TEXTKIT_ENCODING=ascii`, nhưng người dùng gọi `textkit --encoding utf-8 --verbose file stats accent.txt --format json`. Viết integration test bằng `subprocess.run` sau khi cài entry point, thu riêng hai luồng. Test phải kiểm tra thành công, ba giá trị thống kê, chẩn đoán chỉ ở `stderr` và bytes tệp không đổi. Sau đó thêm một ca bỏ tùy chọn `--encoding utf-8`: dự kiến mã thoát, nội dung `stdout` và loại thông báo ở `stderr` là gì? Đầu ra nộp gồm hai ca và giải thích độ ưu tiên cấu hình.

### Bài 4. Thiết kế lệnh tìm kiếm dùng lại dịch vụ

Mở rộng `textkit` bằng lệnh:

```console
textkit file find notes.txt --contains Python
textkit file find notes.txt --contains python --ignore-case
textkit file find notes.txt --contains Python --format json
```

Yêu cầu:

1. `--contains` là tùy chọn bắt buộc và không chấp nhận chuỗi rỗng.
2. Kết quả gồm số dòng tính từ `1` và nội dung dòng khớp, giữ nguyên thứ tự tệp.
3. Tìm chuỗi con, không dùng biểu thức chính quy. `--ignore-case` so sánh bằng `casefold()` nhưng vẫn xuất nguyên văn dòng gốc.
4. `--format text` xuất một kết quả mỗi dòng; `--format json` xuất danh sách đối tượng có hai khóa `line_number` và `text`.
5. Có ít nhất một kết quả thì thoát `0`; không có kết quả thì thoát `1`; lỗi đọc tệp cũng dùng `1` và có thông báo ở `stderr`. Thiếu hoặc sai tham số vẫn là lỗi sử dụng với mã `2`.
6. Khi không khớp và dùng JSON, `stdout` phải là `[]` ngay cả khi mã thoát bằng `1`.
7. Cùng dùng cấu hình encoding và quy tắc log của các lệnh đã có.

Dữ liệu đầu vào để tự làm:

```text
Python CLI
Xin chào
python service
```

Với `--contains Python`, chỉ dòng `1` khớp. Thêm `--ignore-case` thì dòng `1` và `3` khớp.

### Hướng tự đối chiếu sau khi làm

- Hàm tìm kiếm có nhận chuỗi hoặc danh sách dòng và trả về dữ liệu thuần, thay vì tự in hoặc thoát tiến trình không?
- Callback có phân biệt được “không khớp” và “không đọc được tệp” qua output/thông báo, dù chúng cùng dùng mã thoát `1` theo hợp đồng bài tập không?
- Test có kiểm tra đúng JSON `[]` cùng mã thoát `1`, thay vì chỉ kiểm tra tệp output tồn tại không?
- Kiểm tra chuỗi rỗng có nằm ở ranh giới nhập liệu, và hàm dùng lại có quy tắc đầu vào rõ ràng không?
- Nếu đổi adapter từ Click sang Typer, phần tìm kiếm có giữ nguyên không?

Trong các CLI tìm kiếm, mã khác `0` có thể biểu thị “không tìm thấy”, không nhất thiết là lỗi hệ thống. Vì vậy mã thoát cần được giải thích theo từng lệnh, không suy diễn chỉ từ con số.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lệnh là `textkit file stats report.txt --format json`; JSON dự kiến là `{"characters": 6, "words": 3, "lines": 2}`. Hai dấu xuống dòng đều được tính vào chiều dài chuỗi, nhưng `splitlines()` không thêm một phần tử rỗng cho dấu xuống dòng cuối. Có thể thêm test này vào `tests/test_cli.py` với các import ở mục 8:

```python
def test_report_stats(tmp_path: Path) -> None:
    path = tmp_path / "report.txt"
    path.write_text("A B\nC\n", encoding="utf-8")
    result = CliRunner().invoke(
        app,
        ["file", "stats", str(path), "--format", "json"],
        env={"TEXTKIT_ENCODING": "utf-8"},
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "characters": 6,
        "words": 3,
        "lines": 2,
    }
```

So sánh đối tượng sau `json.loads` kiểm tra đúng schema và giá trị, không phụ thuộc thứ tự khóa hay khoảng trắng của bộ định dạng JSON.

**Bài 2.** Ba trường hợp sai đều có mã `2`, do Click từ chối tham số trước khi callback đọc tệp. Dùng mỗi đường dẫn có khoảng trắng như một phần tử danh sách, không thêm dấu nháy shell vào bên trong chuỗi. Test sau tạo bốn lần gọi độc lập và kiểm tra một dấu hiệu thay vì chốt toàn bộ bản trợ giúp:

```python
def test_parameter_boundaries(tmp_path: Path) -> None:
    path = tmp_path / "nhat ky.txt"
    path.write_text("mot\nhai\n", encoding="utf-8")
    missing = tmp_path / "missing.txt"
    assert not missing.exists()
    cases = [
        (["file", "preview", str(path), "--lines", "0"], "--lines"),
        (["file", "stats", str(path), "--format", "xml"], "xml"),
        (["file", "stats", str(missing)], "missing.txt"),
    ]
    for args, clue in cases:
        result = CliRunner().invoke(app, ["--encoding", "utf-8", *args])
        assert result.exit_code == 2, result.output
        assert clue in result.output

    valid = CliRunner().invoke(
        app,
        ["--encoding", "utf-8", "file", "preview", str(path), "--lines", "1"],
    )
    assert valid.exit_code == 0, valid.output
    assert valid.output == "mot\n"
```

Ca hợp lệ chứng minh lỗi trước đó xuất phát từ tham số sai, không phải từ cách truyền tên tệp chứa khoảng trắng. Nếu cần chứng minh dịch vụ không được gọi, có thể bổ sung mock ở ranh giới adapter; không dùng thông báo lỗi đơn thuần để đo số lần I/O.

**Bài 3.** UTF-8 truyền trực tiếp thắng biến môi trường ASCII, nên ca đầu thoát `0` và có thống kê `characters=2`, `words=1`, `lines=1`. Bỏ tùy chọn đó làm ca sau dùng ASCII và không giải mã được `ế`: mã `1`, `stdout` rỗng và lỗi ở `stderr`. Chẩn đoán `--verbose` vẫn xuất hiện ở `stderr` ngay trước khi đọc. Integration test độc lập có thể viết như sau:

```python
import json
import os
from pathlib import Path
import subprocess


def test_installed_streams_and_encoding(tmp_path: Path) -> None:
    path = tmp_path / "accent.txt"
    path.write_text("ế\n", encoding="utf-8")
    before = path.read_bytes()
    env = {**os.environ, "TEXTKIT_ENCODING": "ascii"}
    tail = ["--verbose", "file", "stats", str(path), "--format", "json"]

    good = subprocess.run(
        ["textkit", "--encoding", "utf-8", *tail],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert good.returncode == 0, good.stderr
    assert json.loads(good.stdout) == {"characters": 2, "words": 1, "lines": 1}
    assert "Đang đọc" not in good.stdout
    assert "Đang đọc" in good.stderr
    assert path.read_bytes() == before

    bad = subprocess.run(
        ["textkit", *tail],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert bad.returncode == 1
    assert bad.stdout == ""
    assert "Đang đọc" in bad.stderr
    assert "Không đọc được tệp" in bad.stderr
    assert path.read_bytes() == before
```

Test giả định `textkit` đã được cài trong môi trường chạy test và có trên `PATH`. Việc giải mã hai luồng thu được bằng UTF-8 là thiết lập của test, tách biệt với encoding dùng đọc `accent.txt`. Không dùng `check=True` ở đây vì mã khác `0` của ca lỗi là kết quả cần tự kiểm tra.

**Bài 4.** Tách tìm kiếm thành hàm thuần để hai adapter cùng dùng được. Bổ sung vào `domain.py` đã có import `dataclass`:

```python
@dataclass(frozen=True)
class LineMatch:
    line_number: int
    text: str


def find_text(text: str, needle: str, ignore_case: bool = False) -> list[LineMatch]:
    if needle == "":
        raise ValueError("needle không được rỗng")
    query = needle.casefold() if ignore_case else needle
    matches = []
    for number, line in enumerate(text.splitlines(), start=1):
        candidate = line.casefold() if ignore_case else line
        if query in candidate:
            matches.append(LineMatch(line_number=number, text=line))
    return matches
```

Hàm dịch vụ dùng lại `read_text` để giữ cùng quy tắc lỗi và encoding. Thêm import và hàm sau vào `services.py`, không thay các hàm đang có:

```python
from .domain import LineMatch, find_text


def find_file(
    path: Path, encoding: str, needle: str, ignore_case: bool = False
) -> list[LineMatch]:
    return find_text(read_text(path, encoding), needle, ignore_case)
```

Với bản Click, thêm `find_file` vào import từ `services`. Đặt callback kiểm tra và phần đăng ký lệnh dưới đây **trước** phần gọi `main()` cuối `cli_click.py`; các tên `file_group`, `INPUT_FILE`, `Settings`, `asdict`, `json`, `Path`, `InputReadError`, `click` đã có trong adapter hoàn chỉnh:

```python
def nonempty(ctx: click.Context, param: click.Parameter, value: str) -> str:
    if value == "":
        raise click.BadParameter("không được là chuỗi rỗng")
    return value


@file_group.command("find")
@click.argument("path", type=INPUT_FILE)
@click.option("--contains", "needle", required=True, callback=nonempty)
@click.option("--ignore-case", is_flag=True)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
)
@click.pass_obj
def find(
    settings: Settings,
    path: Path,
    needle: str,
    ignore_case: bool,
    output_format: str,
) -> None:
    if settings.verbose:
        click.echo(f"Đang đọc {path}", err=True)
    try:
        matches = find_file(path, settings.encoding, needle, ignore_case)
    except InputReadError as exc:
        raise click.ClickException(str(exc)) from exc

    if output_format == "json":
        click.echo(json.dumps([asdict(item) for item in matches], ensure_ascii=False))
    else:
        for item in matches:
            click.echo(f"{item.line_number}:{item.text}")

    if not matches:
        raise click.exceptions.Exit(code=1)
```

Kiểm tra chuỗi rỗng ở cả CLI và hàm thuần là có chủ đích: CLI trả lỗi sử dụng `2`, còn người gọi hàm trực tiếp nhận `ValueError` thay vì được phép tìm chuỗi rỗng và khớp mọi dòng. Một chuỗi chỉ gồm khoảng trắng vẫn là chuỗi tìm kiếm hợp lệ theo đề, nên không tự ý gọi `strip()` rồi thay đổi yêu cầu. Chỉ đổi dữ liệu dùng so sánh bằng `casefold()`; kết quả giữ nguyên số dòng và chữ hoa/thường gốc.

Với fixture gồm ba dòng đã cho trong đề và có xuống dòng cuối, cần kiểm tra ít nhất các nhánh sau; mỗi ca chạy độc lập:

| Đầu vào hoặc tình huống | Kết quả cần kiểm tra | Mã thoát và lý do |
|---|---|---|
| `--contains Python --format json` | `[{"line_number": 1, "text": "Python CLI"}]` | `0`, có khớp phân biệt hoa/thường |
| `--contains python --ignore-case --format json` | Dòng `1` là `Python CLI`, dòng `3` là `python service`, đúng thứ tự | `0`, so sánh không phân biệt hoa/thường |
| `--contains Python` | `stdout` là `1:Python CLI` và dấu xuống dòng | `0`, định dạng văn bản theo thiết kế trên |
| `--contains Ruby --format json` | JSON `[]`, không có thông báo lỗi đọc | `1`, không có dòng khớp |
| Thiếu `--contains` hoặc truyền `--contains ""` | Lỗi sử dụng nhận diện được tùy chọn; không có kết quả tìm kiếm | `2`, chưa gọi dịch vụ |
| Đọc fixture bằng `--encoding ascii` ở lệnh gốc | `stdout` rỗng, thông báo lỗi đọc ở `stderr` | `1`, dữ liệu tiếng Việt không giải mã được |
| Tệp UTF-8 rỗng và `--contains Python --format json` | JSON `[]` | `1`, đầu vào hợp lệ nhưng không có dòng khớp |

Ca không khớp vẫn phải xuất `[]` trước khi thoát `1`; nếu thoát ngay khi phát hiện danh sách rỗng thì sẽ phá hợp đồng JSON. Một adapter Typer chỉ cần gọi lại `find_file`, thực hiện kiểm tra chuỗi rỗng tương ứng và giữ các quy tắc đầu ra/mã thoát này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khai báo `int` hoặc `Path` trong chữ ký Typer chưa đủ để bảo vệ đầu vào của `preview`?
2. Với thiết kế `textkit`, vì sao `--encoding` phải đặt trước `file`? Context có tự biến tùy chọn gốc thành tùy chọn của mọi lệnh con không?
3. Khi xuất JSON, vì sao cần kiểm tra riêng mã thoát và hai luồng thay vì chỉ kiểm tra `stats.json` có tồn tại?
4. Nếu `click.Path(exists=True)` đã chấp nhận đường dẫn, vì sao `read_text` vẫn cần bắt lỗi I/O và lỗi giải mã?
5. `CliRunner` khác integration test chạy entry point trong tiến trình mới ở điểm nào? Mỗi cách bắt được loại lỗi gì?
6. Thay adapter Click bằng Typer có bảo đảm giữ nguyên toàn bộ giao diện không? Phần nào nên được giữ ổn định bằng test hợp đồng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `int` chỉ mô tả số nguyên, vẫn cho phép `0` và số âm; `Path` chỉ biểu diễn đường dẫn, không bảo đảm đó là tệp đang đọc được. Cần thêm `min=1`, `exists=True`, `dir_okay=False`, `readable=True` và kiểm tra dịch vụ phù hợp để chặn đầu vào không có nghĩa với lệnh.
2. Bộ phân tích xử lý tùy chọn trong phạm vi lệnh đã khai báo. `--encoding` thuộc gốc, còn context chỉ truyền cấu hình sau phân tích; nó không thay đổi ngữ pháp lệnh để cho phép tùy chọn gốc xuất hiện sau lệnh con.
3. Shell có thể tạo hoặc làm rỗng tệp đích trước khi CLI thất bại. Mã thoát cho biết kết quả thực thi, `stdout` phải là dữ liệu đúng hợp đồng và `stderr` chứa chẩn đoán; thiếu một kiểm tra có thể khiến script tiếp tục với tệp rỗng hoặc JSON lẫn log.
4. Trạng thái tệp có thể thay đổi sau kiểm tra, quyền truy cập có thể không còn, còn khả năng đọc theo hệ điều hành không chứng minh nội dung giải mã được với encoding đã chọn. Dịch vụ bắt các lỗi dự kiến tại thời điểm đọc để adapter báo lỗi `1` thay vì lộ traceback cho lỗi đầu vào thông thường.
5. `CliRunner` gọi ứng dụng trong tiến trình test, thuận tiện để kiểm tra phân tích tham số, dữ liệu và mã thoát, nhưng không chứng minh entry point đã được cài đúng. Tiến trình mới kiểm tra thêm script được cài, đóng gói, môi trường và luồng riêng; đổi lại tốn công thiết lập hơn nên không thay thế mọi unit test.
6. Không. Hai adapter có thể dựng trang trợ giúp, lỗi và kiểu hiển thị khác nhau dù dùng chung dịch vụ. Cần giữ cây lệnh công khai, quy tắc tham số, độ ưu tiên cấu hình, schema dữ liệu, luồng và mã thoát theo hợp đồng; chỉ cam kết nguyên văn thông báo nếu đã chủ động thiết kế và kiểm thử điều đó.

</details>

## Checklist trước khi xuất bản

- [ ] `textkit --help`, `textkit file --help` và trợ giúp từng lệnh chạy không cần kết nối dịch vụ bên ngoài.
- [ ] Tài liệu và test đặt `--encoding`, `--verbose` ở đúng phạm vi lệnh gốc.
- [ ] Các ca thiếu `PATH`, đường dẫn là thư mục, `--format xml` và `--lines 0` bị từ chối với mã `2`.
- [ ] Tệp rỗng, Unicode, tên tệp có khoảng trắng và dấu xuống dòng cuối có kết quả đúng định nghĩa đếm.
- [ ] Test xác nhận tùy chọn `--encoding` thắng `TEXTKIT_ENCODING` và mặc định chỉ dùng khi cả hai vắng mặt.
- [ ] Với `--verbose --format json` ở đúng vị trí, `stdout` phân tích được thành đúng schema JSON và chẩn đoán chỉ ở `stderr`.
- [ ] Lỗi đọc hoặc giải mã trả mã `1`, không xuất kết quả giả và không bị nhầm với lỗi sử dụng mã `2`.
- [ ] Hàm nghiệp vụ không import Click/Typer, không tự in và không gọi `sys.exit`; adapter không bắt trùm mọi `Exception`.
- [ ] So sánh bytes trước/sau chứng minh các lệnh chỉ đọc không sửa tệp; tài liệu nêu giới hạn đọc toàn bộ tệp vào bộ nhớ.
- [ ] Nếu phát hành `find`, test đủ khớp, không khớp, không phân biệt hoa/thường, chuỗi tìm rỗng và JSON `[]` đi cùng mã `1`.
- [ ] Cài wheel trong môi trường sạch rồi thử cả `textkit` và `python -m textkit`; adapter chọn trong hai entry point phải nhất quán.
- [ ] Khóa môi trường kiểm thử Click/Typer và chạy lại các test hợp đồng trước khi nâng phụ thuộc hoặc đổi adapter.

## Kết luận

Click và Typer giải quyết việc chuyển câu lệnh thành lời gọi hàm; chúng không thay thế kiến trúc ứng dụng. Một CLI dễ duy trì có cây lệnh vừa đủ, tham số được kiểm tra, cấu hình có độ ưu tiên rõ ràng, nghiệp vụ tách khỏi terminal và hợp đồng đầu ra ổn định. Khi những ranh giới này được giữ tốt, thêm lệnh mới, đổi adapter hoặc dùng lại nghiệp vụ trong dịch vụ web sẽ ít rủi ro hơn.

## Tài liệu tham khảo

- [Tài liệu chính thức Click](https://click.palletsprojects.com/): Tra cứu commands/groups, phạm vi tùy chọn, context, kiểu tham số, xử lý ngoại lệ và `click.testing.CliRunner`.
- [Tài liệu chính thức Typer](https://typer.tiangolo.com/): Tra cứu khai báo tham số bằng `Annotated`, tùy chọn, nhóm lệnh, callback và kiểm thử ứng dụng Typer.
- [PyPA – Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/): Đối chiếu cách script dòng lệnh được ánh xạ tới đối tượng Python và ranh giới giữa gói phân phối với lệnh được cài.
- [Python – pathlib](https://docs.python.org/3/library/pathlib.html): Tra cứu `Path.read_text`, `write_text` và các thao tác tệp dùng trong dịch vụ cùng fixture kiểm thử.
