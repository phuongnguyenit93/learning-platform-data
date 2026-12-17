# Xây dựng lệnh phát triển nhất quán cho chạy, kiểm thử, kiểm tra và đóng gói

> **Trọng tâm bài học:** Xây dựng một hợp đồng lệnh dùng chung cho chạy ứng dụng, kiểm thử, kiểm tra tĩnh và tạo gói, rồi kiểm chứng hợp đồng đó ở máy phát triển lẫn CI. **Nguyên tắc cốt lõi:** Mỗi lệnh phải dùng đúng môi trường, có phạm vi tác động rõ ràng và truyền trạng thái thất bại ra ngoài; cùng tên lệnh chưa đồng nghĩa với môi trường tái lập được.

## Mục tiêu học tập

- Thiết kế một Makefile có các lệnh chuẩn bị, chạy, kiểm tra, tự sửa và đóng gói với trách nhiệm tách biệt.
- Cấu hình các công cụ trong `pyproject.toml` và gọi chúng bằng Python của môi trường dự án.
- Kiểm chứng mã thoát khi kiểm thử, kiểm tra kiểu hoặc đầu vào CLI thất bại, không che lỗi trong lớp điều phối.
- Tạo sdist và wheel, sau đó kiểm tra wheel trong môi trường sạch ngoài kho mã.
- Phân biệt tính nhất quán của giao diện lệnh với khả năng tái lập phụ thuộc và dùng lại hợp đồng lệnh trong CI.

Một dự án Python không chỉ gồm mã trong `src/`. Nó còn có cách khởi động ứng dụng, chạy kiểm thử, kiểm tra chất lượng và tạo gói phát hành. Nếu mỗi người tự ghi nhớ một bộ câu lệnh khác nhau, dự án sẽ nhanh chóng gặp tình trạng “máy tôi chạy được” dù mọi người đang sửa cùng một mã nguồn.

Bài học này xây dựng một giao diện lệnh nhỏ, dùng được từ terminal và có thể gọi lại trong CI. Ví dụ là ứng dụng dòng lệnh, nhưng nguyên tắc cũng áp dụng cho dịch vụ web, tiến trình nền và ứng dụng dùng cơ sở dữ liệu: người phát triển cần biết **gọi lệnh nào, lệnh dùng môi trường nào, thành công nghĩa là gì và khi nào phải dừng**.

## 1. Xem các lệnh như giao diện của dự án

Giả sử một người mới vừa tải kho mã về. Thay vì nhận một trang hướng dẫn với nhiều biến thể của `pip`, `pytest`, lệnh máy chủ và lệnh đóng gói, họ nên tìm được một nhóm thao tác ổn định:

| Lệnh | Trách nhiệm | Có sửa mã nguồn không? |
|---|---|---|
| `make install` | Tạo môi trường nếu chưa có, cài dự án và công cụ phát triển | Không; thay đổi môi trường cục bộ |
| `make run` | Chạy ứng dụng với môi trường của dự án | Không theo thiết kế; ứng dụng vẫn có thể tạo dữ liệu |
| `make test` | Chạy bộ kiểm thử | Không nên sửa mã nguồn; có thể tạo tệp tạm và bộ nhớ đệm |
| `make lint` | Tìm vấn đề tĩnh bằng bộ quy tắc đã thống nhất | Không |
| `make format-check` | Kiểm tra định dạng, không tự sửa | Không |
| `make typecheck` | Kiểm tra kiểu dữ liệu tĩnh | Không |
| `make check` | Gộp các kiểm tra tĩnh không tự sửa | Không |
| `make format` | Định dạng lại mã theo cấu hình | Có |
| `make build` | Tạo gói nguồn và wheel để phân phối | Không sửa mã; tạo sản phẩm trong `dist/` |
| `make verify` | Chạy kiểm tra tĩnh, kiểm thử và đóng gói | Tạo bộ nhớ đệm và sản phẩm xây dựng |

Đây là hợp đồng của **dự án ví dụ**, không phải ý nghĩa mặc định bắt buộc của mọi dự án. Một nhóm có thể chọn `check` bao gồm cả kiểm thử; điều quan trọng là thống nhất, ghi rõ và dùng đúng hợp đồng đó ở cả máy cá nhân lẫn CI.

Một giao diện lệnh tốt có các tính chất sau:

- Tên lệnh diễn tả mục đích thay vì buộc người dùng nhớ tên công cụ bên trong.
- Lệnh kiểm tra trả mã thoát khác `0` khi không đạt; lớp bọc không che mất lỗi.
- Các lệnh dùng đúng Python và phụ thuộc của dự án, không phụ thuộc vào một công cụ cài toàn cục tình cờ có sẵn.
- Lệnh thường ngày không âm thầm cài hoặc cập nhật phụ thuộc.
- Lệnh đọc và lệnh tự sửa được tách biệt.
- Các đối số bổ sung có đường truyền rõ ràng, chẳng hạn chỉ chạy một nhóm kiểm thử.

Nhờ đó, nhóm có thể đổi bộ kiểm tra bên trong mà vẫn giữ `make check` làm điểm vào quen thuộc.

## 2. Chọn một lớp điều phối đủ đơn giản

Có nhiều cách tạo giao diện lệnh: Make, một trình chạy tác vụ Python, môi trường kiểm thử tự động theo ma trận, hoặc script trong kho mã. Không cần dùng tất cả cùng lúc.

Ví dụ trong bài dùng **GNU Make**, Python từ **3.11 trở lên**, và shell trên Linux, macOS hoặc WSL. Các công cụ Python được khai báo trong `pyproject.toml`; Make chỉ điều phối chúng. Trên hệ thống chưa có lệnh `make`, cần cài GNU Make hoặc dùng các lệnh Python tương đương trình bày bên dưới.

Không nên khẳng định Makefile dùng đường dẫn Unix sẽ chạy nguyên trạng trong PowerShell. Trong môi trường Windows bản địa, đường dẫn Python trong môi trường thường là `.venv\Scripts\python.exe`; hãy cung cấp lớp điều phối tương thích và thử trên nền tảng đó nếu dự án cần hỗ trợ. Cùng tên tác vụ không có nghĩa là có thể bỏ qua khác biệt hệ điều hành.

Nguyên tắc thiết kế là **một nơi định nghĩa hành vi**:

```mermaid
flowchart LR
    DEV["Người phát triển"] --> TASK["Makefile: giao diện tác vụ"]
    CI["CI: môi trường đã chuẩn bị"] --> TASK
    TASK --> PY["Python trong .venv"]
    PY --> APP["run: ứng dụng CLI"]
    PY --> STATIC["check: lint, định dạng và kiểu"]
    PY --> TEST["test: pytest"]
    PY --> BUILD["build: sdist và wheel"]
    STATIC --> EXIT["Trạng thái thành công hoặc thất bại"]
    TEST --> EXIT
    BUILD --> EXIT
```

Các nhánh thể hiện các loại tác vụ được gọi, không phải yêu cầu chạy chúng đồng thời. `verify` gom các nhánh kiểm tra, kiểm thử và tạo gói; `run` chỉ khởi động ứng dụng.

Tránh duy trì riêng một chuỗi cờ Ruff trong Makefile, một chuỗi khác ở CI và chuỗi thứ ba trong tài liệu. Những cấu hình có thể lưu trong `pyproject.toml` nên được đặt ở đó.

## 3. Sản phẩm mẫu: giao diện lệnh đầu-cuối cho project-kit

Ứng dụng `project-kit` nhận tên người dùng rồi in lời chào. Quy mô nhỏ giúp thấy rõ phần điều phối mà không bị phân tán bởi cơ sở dữ liệu hay máy chủ web.

**Kịch bản và dữ kiện:** Một thành viên mới có Python từ 3.11 và GNU Make trên shell Unix, nhận kho mã chưa có `.venv`, cần chạy lời chào cho tên `Phuong`, kiểm tra mã và tạo gói phiên bản `0.1.0`. Sản phẩm hoàn chỉnh gồm các file bên dưới, Makefile ở mục 3.4 và luồng nghiệm thu ở mục 3.5. Đầu vào chỉ có khoảng trắng phải bị từ chối thay vì in lời chào rỗng.

```text
project-kit/
├── pyproject.toml
├── Makefile
├── src/
│   └── project_kit/
│       ├── __init__.py
│       ├── __main__.py
│       └── cli.py
└── tests/
    └── test_cli.py
```

Các thư mục như `.venv/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `build/`, `dist/`, `__pycache__/` và thông tin `*.egg-info/` sinh ra trong quá trình làm việc không phải mã nguồn cần đưa vào kho Git. Khi khởi tạo dự án thực, bổ sung quy tắc bỏ qua phù hợp.

Ba tên trong ví dụ có vai trò khác nhau:

- `project-kit`: tên bản phân phối được cài bằng công cụ quản lý gói.
- `project_kit`: tên package được Python import.
- `project-kit`: tên lệnh console được khai báo khi cài ứng dụng.

Chúng có thể trông gần giống nhau, nhưng không nên nhầm tên bản phân phối với tên module.

### 3.1. Cấu hình gói và công cụ

Tạo nội dung sau trong `pyproject.toml` của dự án mẫu:

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "project-kit"
version = "0.1.0"
description = "A small Python CLI with consistent development commands"
requires-python = ">=3.11"
dependencies = []

[project.scripts]
project-kit = "project_kit.cli:main"

[project.optional-dependencies]
dev = [
    "pytest>=8,<9",
    "ruff>=0.6,<1",
    "mypy>=1.11,<2",
    "build>=1.2,<2",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra"

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]

[tool.mypy]
python_version = "3.11"
strict = true
files = ["src", "tests"]
```

Phần `[build-system]` phục vụ quá trình tạo gói. Phần `[project]` mô tả ứng dụng và phụ thuộc cần khi chạy. Nhóm `dev` chứa công cụ dùng trong phát triển, không phải phụ thuộc chạy của người cài ứng dụng thông thường.

Các khoảng phiên bản ở đây là cấu hình minh họa, **không phải tệp khóa phụ thuộc**. Chúng cho phép bộ giải phụ thuộc chọn những phiên bản khác nhau trong khoảng cho phép ở các thời điểm khác nhau. Ta sẽ phân biệt sự nhất quán của lệnh với khả năng tái lập môi trường ở phần sau.

Trong cấu hình này:

- Ruff tìm lỗi cú pháp/ngữ nghĩa thuộc các quy tắc đã bật, import không dùng và vấn đề sắp xếp import; nó không thay thế bộ kiểm thử.
- Ruff formatter quyết định bố cục mã. Kiểm tra lint và kiểm tra định dạng vẫn là hai tác vụ khác nhau.
- mypy kiểm tra tính tương thích của kiểu theo cấu hình nghiêm ngặt. Nó không chứng minh mọi hành vi của chương trình đều đúng.
- pytest chạy các trường hợp kiểm thử trong `tests/`.
- `build` là công cụ điều khiển quá trình xây dựng; backend trong ví dụ là setuptools.

### 3.2. Mã ứng dụng có thể gọi và kiểm thử

File `src/project_kit/__init__.py` có thể để trống.

File `src/project_kit/cli.py`:

```python
import argparse


def greeting(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("Tên không được để trống")
    return f"Xin chào, {cleaned}!"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="In lời chào")
    parser.add_argument("--name", default="Python")
    args = parser.parse_args(argv)

    try:
        message = greeting(args.name)
    except ValueError as exc:
        parser.error(str(exc))

    print(message)
    return 0
```

File `src/project_kit/__main__.py`:

```python
from project_kit.cli import main

raise SystemExit(main())
```

Thiết kế `main(argv)` giúp gọi hàm trong kiểm thử mà không phải thay đổi biến toàn cục `sys.argv`. Khối `__main__.py` chuyển kết quả của hàm thành mã thoát của tiến trình khi gọi `python -m project_kit`.

Đường dẫn console đã khai báo cũng gọi cùng hàm `main`. Không cần tạo hai bản xử lý nghiệp vụ riêng cho lệnh phát triển và lệnh được cài đặt.

### 3.3. Bộ kiểm thử tối thiểu

File `tests/test_cli.py`:

```python
import pytest

from project_kit.cli import greeting, main


def test_greeting_strips_surrounding_spaces() -> None:
    assert greeting("  Phuong  ") == "Xin chào, Phuong!"


def test_greeting_rejects_blank_name() -> None:
    with pytest.raises(ValueError, match="Tên không được để trống"):
        greeting("   ")


def test_main_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--name", "Phuong"]) == 0
    assert capsys.readouterr().out == "Xin chào, Phuong!\n"


def test_main_reports_invalid_input() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--name", "   "])
    assert exc_info.value.code == 2
```

Hai kiểm thử đầu kiểm tra logic thuần. Hai kiểm thử sau kiểm tra lớp giao diện. Với ứng dụng lớn hơn, có thể bổ sung kiểm thử gọi tiến trình thực để kiểm tra tên lệnh, môi trường và mã thoát bên ngoài Python.

Không thêm `src/` vào `sys.path` trong từng file kiểm thử để che việc chưa cài package. Dự án sẽ được cài dạng editable trong môi trường phát triển, giúp các lệnh và kiểm thử import cùng package theo cấu trúc đã khai báo.

### 3.4. Tạo Makefile làm điểm vào chung

Đặt Makefile sau ở thư mục gốc dự án mẫu. **Mỗi dòng công thức bên dưới tên target phải bắt đầu bằng một ký tự TAB thật**, không phải một nhóm dấu cách.

```makefile
.DEFAULT_GOAL := help

PYTHON ?= python3
VENV := .venv
VENV_PYTHON := $(VENV)/bin/python
RUN_ARGS ?=
TEST_ARGS ?=

.PHONY: help venv install run test lint format format-check typecheck check build verify

help:
	@printf '%s\n' 'install: cài dự án và công cụ phát triển'
	@printf '%s\n' 'run: chạy ứng dụng; truyền thêm RUN_ARGS'
	@printf '%s\n' 'test: chạy pytest; truyền thêm TEST_ARGS'
	@printf '%s\n' 'check: lint + format-check + typecheck'
	@printf '%s\n' 'format: sửa định dạng mã'
	@printf '%s\n' 'build: tạo sdist và wheel trong dist/'
	@printf '%s\n' 'verify: check + test + build'

$(VENV_PYTHON):
	$(PYTHON) -m venv "$(VENV)"

venv: $(VENV_PYTHON)

install: venv
	"$(VENV_PYTHON)" -m pip install -e ".[dev]"

run:
	"$(VENV_PYTHON)" -m project_kit $(RUN_ARGS)

test:
	"$(VENV_PYTHON)" -m pytest $(TEST_ARGS)

lint:
	"$(VENV_PYTHON)" -m ruff check .

format:
	"$(VENV_PYTHON)" -m ruff format .

format-check:
	"$(VENV_PYTHON)" -m ruff format --check .

typecheck:
	"$(VENV_PYTHON)" -m mypy

check: lint format-check typecheck

build:
	"$(VENV_PYTHON)" -m build

verify: check test build
```

#### Vì sao gọi công cụ bằng `python -m`?

Lệnh `pytest` đứng một mình được shell tìm qua `PATH`. Nó có thể đến từ môi trường khác. Lệnh `.venv/bin/python -m pytest` gắn việc chạy pytest với đúng trình thông dịch của dự án.

Cách này không cần người dùng nhớ kích hoạt môi trường trước mỗi lần gọi Make. Nó cũng không phụ thuộc vào việc một lần `source .venv/bin/activate` trong công thức có tồn tại sang dòng tiếp theo hay không. Theo cách chạy thông thường của Make, từng dòng công thức được thực thi trong một shell riêng; kích hoạt môi trường ở một dòng rồi trông chờ dòng sau kế thừa là lỗi thường gặp.

#### Vì sao tách `venv` và `install` khỏi các lệnh thường ngày?

Target tạo môi trường dựa vào sự tồn tại của `.venv/bin/python`. Nếu file đó đã có, Make không tạo lại chỉ vì gọi `make venv`. Ngược lại, `install` là target giả nên mỗi lần gọi đều thực hiện lệnh cài đặt.

Không đặt `install` làm điều kiện tiên quyết của `test`, `check` hoặc `run`. Nếu làm vậy, một lần chạy kiểm thử có thể truy cập mạng, cập nhật phiên bản trong khoảng cho phép hoặc bị chậm vì bộ giải phụ thuộc. Việc sửa mã nên được kiểm tra trong môi trường đã chuẩn bị, còn thay đổi môi trường phải là hành động rõ ràng.

Nếu đổi phiên bản Python nền, đừng cho rằng môi trường đã có sẽ tự chuyển sang phiên bản mới. Hãy tạo lại môi trường theo quy trình của dự án rồi cài lại phụ thuộc. Biến `PYTHON` chỉ quyết định trình thông dịch khi cần tạo môi trường; các lệnh sau đó dùng `VENV_PYTHON`.

#### Vì sao khai báo `.PHONY`?

Một target như `test` không đại diện cho file tên `test`; nó đại diện cho hành động. `.PHONY` tránh việc một file hoặc thư mục cùng tên khiến Make kết luận rằng không cần chạy tác vụ.

Các target tổng hợp `check` và `verify` không có công thức riêng. Nếu một target con thất bại, lệnh Make trả kết quả thất bại. Trong quy trình ví dụ, gọi Make ở chế độ mặc định, không dùng `-j`. Nếu bật chạy song song, không được dựa vào thứ tự viết các điều kiện tiên quyết để suy ra một chuỗi thực thi tuần tự.

### 3.5. Luồng làm việc từ lần cài đầu đến trước khi gửi mã

Thực hiện các lệnh tại thư mục chứa `pyproject.toml` và Makefile:

```bash
make help
make install
make run
make run RUN_ARGS="--name Phuong"
make test
make check
make build
```

Kết quả mong đợi khi chạy ứng dụng với tên `Phuong`:

```text
Xin chào, Phuong!
```

Nếu máy có nhiều phiên bản Python và dự án cần chọn một bản cụ thể khi tạo môi trường lần đầu:

```bash
make install PYTHON=python3.11
```

Trình thông dịch được chọn phải đáp ứng `requires-python`. Khi điều tra lỗi môi trường, kiểm tra trực tiếp thay vì đoán theo tên lệnh hệ thống:

```bash
.venv/bin/python --version
.venv/bin/python -m pip --version
```

Các thao tác thường ngày:

```bash
# Chỉ chạy kiểm thử có tên phù hợp biểu thức này.
make test TEST_ARGS="-k greeting"

# Thấy định dạng sai, chủ động sửa rồi kiểm tra lại.
make format
make check

# Chạy toàn bộ cổng kiểm tra cục bộ đã định nghĩa.
make verify
```

`RUN_ARGS` và `TEST_ARGS` được Make đưa vào lệnh shell. Trong ví dụ chúng phục vụ đối số do người phát triển tin cậy nhập tại terminal; không dùng cơ chế ghép chuỗi này để chạy trực tiếp dữ liệu không tin cậy từ API hoặc từ một biểu mẫu web. Khi cần xử lý dữ liệu như vậy, dùng API gọi tiến trình với danh sách đối số và thiết kế giới hạn rõ ràng.

Nếu không dùng Make, các thao tác tương đương trên môi trường Unix là:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m project_kit --name Phuong
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy
.venv/bin/python -m build
```

Phần này giúp hiểu lệnh thực thi bên dưới, không phải lý do để duy trì hai bộ hướng dẫn khác nhau về cờ và cấu hình.

### 3.6. Phân tích thiết kế và nghiệm thu kịch bản

1. **Tách nghiệp vụ khỏi điểm vào:** `greeting(name)` xử lý việc chuẩn hóa và từ chối tên rỗng; `main(argv)` xử lý đối số và thông báo lỗi. Nhờ vậy kiểm thử nghiệp vụ không phụ thuộc terminal, còn kiểm thử CLI vẫn xác nhận hành vi của người dùng.
2. **Một môi trường, nhiều tác vụ:** Make gọi trực tiếp Python trong môi trường dự án, chẳng hạn `.venv/bin/python -m pytest`, thay vì tìm công cụ qua `PATH`. Người mới và CI dùng cùng cấu hình công cụ, không phải đoán môi trường nào đang được kích hoạt.
3. **Chuẩn bị môi trường là thao tác riêng:** `install` không nằm trong các điều kiện tiên quyết của `test` hay `check`. Người dùng quyết định khi nào thay đổi phụ thuộc; một lần kiểm tra thường ngày không bất ngờ cài lại chúng.
4. **Tách kiểm tra khỏi sửa và phát hành:** `format-check` chỉ phát hiện lệch định dạng; `format` chủ động sửa. `build` chỉ tạo sản phẩm, không có quyền tải gói lên kho hay triển khai dịch vụ.

Với tên `Phuong`, `make run RUN_ARGS="--name Phuong"` in đúng một dòng `Xin chào, Phuong!`. Bộ kiểm thử gồm bốn ca phải đạt; `make check` phải hoàn thành cả ba kiểm tra tĩnh. Sau `make build` thành công, đầu ra gồm sdist và wheel phiên bản `0.1.0` có dạng được liệt kê ở mục 5; bước thử wheel ở mục đó hoàn tất nghiệm thu ngoài môi trường editable.

**Nhánh ngoại lệ:** Chạy `make run RUN_ARGS="--name '   '"` để truyền một đối số gồm ba dấu cách. `greeting` phát sinh `ValueError`; `main` chuyển nó thành lỗi sử dụng qua `parser.error`, ghi thông báo `Tên không được để trống` ra stderr và thoát với mã `2` khi gọi Python trực tiếp. Make phải trả trạng thái khác `0` nhưng không nhất thiết giữ nguyên mã `2`; không có lời chào trên stdout. Ca kiểm thử `test_main_reports_invalid_input` đã xác nhận nhánh này, không chỉ kiểm tra đường đi thành công.

## 4. Phân biệt các loại kết quả

Một lệnh duy nhất không thể thay thế mọi lớp xác minh:

| Lớp xác minh | Câu hỏi được trả lời | Điều chưa được bảo đảm |
|---|---|---|
| Lint | Mã có vi phạm những quy tắc tĩnh đã bật không? | Nghiệp vụ đúng trong mọi tình huống |
| Kiểm tra định dạng | Mã có đúng định dạng thống nhất không? | Kiểu dữ liệu và hành vi đúng |
| Kiểm tra kiểu | Việc dùng kiểu có phù hợp mô hình tĩnh đã khai báo không? | Dữ liệu thực tế luôn hợp lệ |
| Kiểm thử | Các hành vi và trường hợp đã viết kiểm thử có đạt không? | Mọi trường hợp chưa được kiểm thử đều đúng |
| Tạo gói | Backend có tạo được sản phẩm phân phối không? | Sản phẩm cài vào máy sạch sẽ chạy được |
| Thử gói trong môi trường sạch | Gói có cài và chạy được trong tình huống thử không? | Mọi tích hợp bên ngoài và mọi nền tảng đều hoạt động |

Lỗi của một lớp không nên bị giấu bằng lớp khác. Ví dụ, nếu pytest không tìm thấy kiểm thử nào và trả mã thoát khác `0`, không thêm `|| true` chỉ để CI chuyển xanh. Cần xác định sai đường dẫn thu thập, sai tên file hay dự án thực sự chưa có kiểm thử.

Trong Make, không đặt dấu `-` trước công thức kiểm tra, vì ký hiệu đó yêu cầu bỏ qua lỗi của công thức. Tương tự, một script bao lệnh kiểm tra không được luôn kết thúc bằng `exit 0`.

Nếu cần vừa lưu log vừa giữ trạng thái lỗi bằng một pipeline có `tee`, phải xử lý mã thoát theo shell đang dùng. Chỉ nhìn mã thoát của lệnh cuối pipeline có thể bỏ sót lỗi của công cụ kiểm tra. Với nhu cầu thông thường, để lệnh kiểm tra chạy trực tiếp là cách đơn giản hơn.

## 5. Đóng gói là tạo sản phẩm, không phải triển khai

Trong ví dụ, `make build` gọi `python -m build`. Theo quy trình mặc định, công cụ tạo bản phân phối nguồn, rồi tạo wheel từ bản nguồn đó. Với dự án Python thuần này, có thể thấy sản phẩm mang dạng:

```text
dist/
├── project_kit-0.1.0.tar.gz
└── project_kit-0.1.0-py3-none-any.whl
```

- **sdist** chứa nguồn và dữ liệu cần để xây dựng gói.
- **wheel** là định dạng gói có thể cài đặt, không phải một môi trường Python đầy đủ hay file thực thi độc lập.
- Tên wheel trên áp dụng cho ví dụ Python thuần này. Dự án có phần mở rộng biên dịch có thể sinh wheel gắn với hệ điều hành, kiến trúc và ABI cụ thể.

Quá trình xây dựng mặc định dùng môi trường xây dựng cô lập để cài các yêu cầu trong `[build-system]`. Vì vậy, dù đã cài nhóm `dev`, bước build vẫn có thể cần truy cập nguồn gói để chuẩn bị backend. Đây là cô lập **phụ thuộc xây dựng**, không phải bảo đảm toàn bộ bản dựng hoạt động ngoại tuyến hay tái lập từng byte.

Không mặc định thêm `--no-isolation` chỉ để làm bước build nhanh hơn. Khi bỏ cô lập, nhóm tự chịu trách nhiệm chuẩn bị đúng các phụ thuộc xây dựng trong môi trường hiện tại.

Cũng không coi `dist/` là bằng chứng của lần build vừa chạy: sản phẩm từ lần cũ có thể còn ở đó. Trong CI phát hành, dùng workspace sạch hoặc thư mục đầu ra riêng; chỉ lựa chọn sản phẩm của lần build thành công hiện tại.

### Thử wheel ở môi trường mới

Cài editable giúp phát triển nhanh nhưng có thể che lỗi thiếu file trong gói. Vì vậy, sau khi tạo gói, cần ít nhất một lần cài wheel trong môi trường sạch và chạy điểm vào ứng dụng.

Ví dụ sau dùng shell Unix, chạy từ gốc dự án sau `make build`. Tên wheel khớp cấu hình phiên bản `0.1.0` ở trên:

```bash
PROJECT_ROOT="$(pwd)"
SMOKE_DIR="$(mktemp -d)"

python3 -m venv "$SMOKE_DIR/venv"
"$SMOKE_DIR/venv/bin/python" -m pip install --no-deps \
  "$PROJECT_ROOT/dist/project_kit-0.1.0-py3-none-any.whl"

(
  cd "$SMOKE_DIR" || exit 1
  "$SMOKE_DIR/venv/bin/python" -m project_kit --name Smoke
  "$SMOKE_DIR/venv/bin/project-kit" --name Smoke
)
```

Cả hai điểm vào cần in `Xin chào, Smoke!`. Môi trường nằm ngoài kho mã, không cài editable và không chạy từ thư mục mã nguồn. Sau khi kiểm tra xong, dọn thư mục tạm được ghi trong `SMOKE_DIR` theo quy trình của máy; không nhầm nó với thư mục dự án.

Tùy chọn `--no-deps` chỉ phù hợp với ví dụ vì `dependencies = []`. Khi ứng dụng có phụ thuộc chạy, phải cài chúng theo chiến lược phụ thuộc đã chọn và kiểm tra trong môi trường tương ứng, không sao chép tùy chọn này một cách máy móc.

Khối lệnh trên minh họa thao tác tương tác. Khi đưa thành một tác vụ tự động, cần dừng ngay khi một bước thất bại, giữ mã thoát và dọn tài nguyên kể cả khi có lỗi. Không chỉ kiểm tra dòng cuối rồi tuyên bố cả chuỗi đã thành công.

`make build` không tải gói lên kho phân phối, không thay đổi máy chủ và không khởi động lại dịch vụ. Các tác vụ phát hành hoặc triển khai, nếu có, phải có tên và quyền hạn tách biệt. Lệnh chạy ở máy phát triển cũng không nên tự thực hiện migration cơ sở dữ liệu sản xuất.

## 6. Dùng lại cùng hợp đồng trong CI

Một job CI tối thiểu cần chuẩn bị đúng Python, GNU Make và thư mục làm việc, sau đó gọi lại giao diện của dự án:

```bash
make install
make verify
```

Trong hệ thống CI thực, đặt chúng thành các bước mà nền tảng coi mã thoát khác `0` là thất bại, hoặc dùng một script có cơ chế dừng khi gặp lỗi. Không chỉ ghép nhiều dòng rồi mặc định rằng mọi bộ chạy shell đều dừng ở dòng lỗi đầu tiên.

Trình tự hợp lý của một pipeline là:

1. Lấy mã nguồn của commit cần kiểm tra.
2. Chuẩn bị phiên bản Python thuộc phạm vi hỗ trợ.
3. Cài phụ thuộc theo cơ chế của dự án.
4. Chạy các kiểm tra và bộ kiểm thử giống hợp đồng cục bộ.
5. Tạo gói và kiểm tra gói trong môi trường sạch nếu đây là cổng trước phát hành.
6. Chỉ lưu hoặc chuyển tiếp sản phẩm của các bước thành công.

Không cần chép lại mọi lệnh Ruff và mypy vào cấu hình CI. CI biết **khi nào** chạy tác vụ, còn cấu hình dự án biết **cách** kiểm tra mã.

Nếu hỗ trợ nhiều phiên bản Python, dùng ma trận để chạy kiểm tra trên từng phiên bản thích hợp. Một lần `make verify` với Python 3.11 không chứng minh ứng dụng hoạt động trên tất cả các phiên bản được khai báo trong `requires-python`.

Với bộ nhớ đệm, ưu tiên dữ liệu tải gói có khóa gắn với cấu hình phụ thuộc và phiên bản môi trường. Không mang nguyên `.venv` tùy tiện giữa các hệ điều hành, phiên bản Python hoặc đường dẫn máy khác nhau. Cache là tối ưu hiệu năng, không phải nguồn xác định tính đúng đắn.

## 7. Nhất quán lệnh khác với tái lập môi trường

Có cùng `make test` giúp hai người gọi cùng **ý định và cấu hình**, nhưng chưa bảo đảm họ dùng cùng bộ phụ thuộc. Muốn tiến gần hơn đến khả năng tái lập, cần xác định thêm:

- Phiên bản Python và nền tảng được hỗ trợ.
- Công cụ quản lý phụ thuộc, định dạng khóa và cách cài theo tệp khóa.
- Phiên bản công cụ kiểm tra, formatter và backend xây dựng.
- Dữ liệu mẫu, biến môi trường và dịch vụ ngoài cần cho kiểm thử.
- Chính sách cập nhật tệp khóa và thời điểm tạo lại môi trường.

Khi dự án dùng một trình quản lý có chế độ cài theo tệp khóa không tự cập nhật, đưa đúng chế độ đó vào `install` hoặc một tác vụ chuẩn bị CI riêng. Không trộn nhiều nguồn xác định phiên bản mà không biết nguồn nào là chuẩn.

`pip freeze` là ảnh chụp các gói đang được cài. Nó không tự giải thích nguồn gốc của chúng, lý do chọn phiên bản, ma trận nền tảng hay đầy đủ yêu cầu của một quy trình build cô lập. Không coi một bản sao tùy tiện từ môi trường làm việc lâu ngày là thiết kế quản lý phụ thuộc hoàn chỉnh.

Hãy ghi rõ mức cam kết: “cùng lệnh kiểm tra” là một mức; “cùng phiên bản phụ thuộc theo khóa” là mức khác; “sản phẩm tái lập từng byte” cần thêm kiểm soát riêng. Không dùng một nhãn “tái lập được” cho cả ba mà không nêu điều kiện.

## 8. Mở rộng cho dịch vụ web và tác vụ nền

Khi ứng dụng có thêm thành phần, giữ các nguyên tắc cũ nhưng tách mục đích rõ hơn:

```text
run              chạy tiến trình phát triển mặc định
run-worker       chạy tiến trình xử lý nền
check            kiểm tra tĩnh, không tự sửa
format           sửa định dạng
 test-unit       kiểm thử không cần dịch vụ ngoài
 test-integration kiểm thử cần hạ tầng thử nghiệm
build            tạo sản phẩm phân phối
```

Các khoảng trắng trước hai tên kiểm thử trong sơ đồ chỉ để trình bày, không phải một phần của tên lệnh. Khi triển khai thực tế, có thể đặt tên `test-unit` và `test-integration` làm các target riêng.

Một lệnh kiểm thử tích hợp cần mô tả chính xác dịch vụ phụ thuộc, cách cấp cấu hình và phạm vi dữ liệu được phép thay đổi. Không để nó tự chọn cơ sở dữ liệu sản xuất vì thiếu biến môi trường. Bí mật không được ghi trực tiếp trong Makefile, mã nguồn hoặc log.

Lệnh khởi động máy chủ phục vụ phát triển có thể có chế độ tự tải lại; lệnh vận hành sản xuất phải được thiết kế riêng với cấu hình WSGI hoặc ASGI, quản lý tiến trình và giới hạn tài nguyên phù hợp. Giữ giao diện lệnh nhất quán không có nghĩa là dùng máy chủ phát triển làm máy chủ sản xuất.

Nếu số tác vụ tăng và Makefile bắt đầu chứa nhiều xử lý chuỗi, nhánh điều kiện, dọn tài nguyên và logic nền tảng, nên chuyển logic đó sang một script hoặc trình chạy tác vụ phù hợp. Lớp điều phối nên mỏng; nó không nên trở thành một ứng dụng thứ hai khó kiểm thử hơn ứng dụng chính.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| `No module named pytest` | Chưa cài nhóm `dev`, hoặc đang dùng sai Python | Chạy bước chuẩn bị và kiểm tra `.venv/bin/python -m pip --version` |
| Không import được `project_kit` | Chưa cài dự án, sai cấu hình tìm package hoặc sai thư mục chạy | Cài editable và kiểm tra cấu trúc `src/`, không vá `sys.path` tùy tiện |
| Make báo `missing separator` | Công thức dùng dấu cách thay TAB | Sửa thụt đầu dòng công thức thành TAB thật |
| Make nói không có target | Đang ở sai thư mục hoặc tên lệnh không thuộc hợp đồng | Chạy ở thư mục gốc, xem `make help` |
| Máy cá nhân đạt, CI trượt định dạng | Khác phiên bản formatter hoặc một nơi không chạy `format-check` | Đồng nhất phiên bản công cụ và dùng lại tác vụ chung |
| Kiểm tra xanh nhưng gói cài không chạy | Kiểm thử chỉ nhìn bản editable; gói thiếu file hoặc điểm vào sai | Thử wheel ở môi trường mới ngoài kho mã |
| Build thất bại khi không có mạng | Môi trường build cô lập cần backend chưa có sẵn | Chuẩn bị nguồn gói/phụ thuộc xây dựng theo quy trình, không vội tắt cô lập |
| `make test` vẫn dùng Python cũ sau khi đổi `PYTHON` | `.venv` đã tồn tại từ trước | Tạo lại môi trường bằng trình thông dịch mong muốn |
| CI xanh dù công cụ báo lỗi | Lớp bọc nuốt mã thoát hoặc chỉ xem lệnh cuối chuỗi | Bỏ bỏ qua lỗi, sửa cách truyền mã thoát |

Khi điều tra, ghi nhận lệnh đầy đủ, thư mục hiện tại, phiên bản Python và thông báo lỗi đầu tiên có ý nghĩa. Không bắt đầu bằng việc xóa mọi cache hoặc cài toàn bộ công cụ lên hệ thống, vì những thao tác đó dễ che mất nguyên nhân.

## Bài thực hành

Các bài độc lập dùng bộ file `project-kit` trong mục 3 làm dữ kiện, trên Python từ 3.11 và shell Unix có GNU Make. Khôi phục mã đúng trước mỗi bài; không dùng môi trường sản xuất. Nếu chưa có kho thử nghiệm, tạo cấu trúc `src/`, cấu hình gói, mã CLI, kiểm thử và Makefile đã cung cấp.

### Bài 1. Bổ sung lệnh kiểm thử có chọn lọc

**Đầu vào:** Kho mẫu chưa có `.venv`; file `tests/test_cli.py` có bốn ca đã nêu. Nhóm muốn target `test-cli` luôn giới hạn vào file này và vẫn truyền tiếp `TEST_ARGS`.

**Yêu cầu đầu ra:** Chuẩn bị môi trường bằng lệnh tường minh, gọi ứng dụng với tên mặc định và tên `Phuong`. Thêm target mới cùng khai báo cần thiết; chứng minh `make test-cli` chạy bốn ca, còn `make test-cli TEST_ARGS="-k rejects_blank_name"` chỉ chạy một ca và bỏ chọn ba ca. Ghi lại một bảng trách nhiệm cho `test`, `lint`, `format-check`, `typecheck` sau khi gọi riêng từng lệnh. Không thêm cài phụ thuộc vào target kiểm thử.

### Bài 2. Phát hiện lớp bọc che mất thất bại

**Đầu vào:** Bản mẫu đã cài nhóm `dev`. Một thay đổi sai làm `test_main_prints_greeting` mong đợi `Hello, Phuong!\n` thay vì lời chào tiếng Việt. Đồng thời có file mới `src/project_kit/label.py`:

```python
def label(count: int) -> str:
    return count
```

Một người đã sửa công thức `typecheck` thành:

```makefile
typecheck:
	"$(VENV_PYTHON)" -m mypy || true
```

**Yêu cầu đầu ra:** Ghi nhận trạng thái `make test` và `make typecheck` khi mã còn sai. Sửa lớp bọc để lỗi kiểu làm Make thất bại, rồi sửa kỳ vọng kiểm thử và hàm `label` để cả hai lệnh đạt. Nộp bảng trước/sau có thông báo lỗi chính và trạng thái `0` hoặc khác `0`, cùng công thức đã sửa. Không sửa bằng cách bỏ kiểm thử, tắt kiểm tra kiểu hoặc thêm `|| true` ở nơi khác.

### Bài 3. Kiểm chứng đầu vào trắng ở giao diện CLI

**Đầu vào:** Giữ nguyên `greeting` và `main` của bản đúng; tên đầu vào là chuỗi `"\t "`, chỉ gồm tab và dấu cách. Kiểm thử hiện tại chỉ xác nhận mã thoát của lỗi nhập liệu.

**Yêu cầu đầu ra:** Viết một kiểm thử mới gọi `main(argv)` để xác nhận đồng thời mã thoát `2`, stdout rỗng và stderr chứa `Tên không được để trống`. Nêu thêm một lệnh `make run` truyền tên gồm ba dấu cách và cách xác nhận Make thất bại. Không so sánh toàn bộ thông báo usage vì tên chương trình có thể thay đổi.

### Bài 4. Thiết kế cổng nghiệm thu wheel không dùng sản phẩm cũ

**Đầu vào:** Phiên bản dự án hiện tại là `0.1.0`, không có phụ thuộc chạy. Thư mục `dist/` đã chứa wheel cũ phiên bản `0.0.9`; yêu cầu không dựa vào thư mục đó. CI có Python phù hợp, GNU Make và quyền tải phụ thuộc xây dựng. Bộ file nguồn đang đúng nhưng có thể cần định dạng lại ở máy phát triển.

**Yêu cầu đầu ra:** Chạy `format`, `check` và `verify` để khảo sát bản mẫu; sau đó thiết kế một thay đổi nhỏ cho target `build` để chọn thư mục đầu ra mà mặc định vẫn là `dist`. Viết script CI gọi `make verify` với thư mục mới riêng cho lần chạy, cài đúng wheel `0.1.0` vào môi trường tạm ngoài kho, chạy cả hai điểm vào từ ngoài kho và dọn thư mục tạm cả khi thất bại. Script phải dừng khi bước trước thất bại. Giải thích vì sao `build` không tự phát hành và vì sao file có sẵn trong `dist/` không đủ chứng minh lần chạy hiện tại đạt.

Trên shell Unix tương tác, có thể xem mã thoát ngay sau lệnh vừa chạy:

```bash
make test
printf 'Mã thoát của make: %s\n' "$?"
```

Không chèn một lệnh khác giữa hai dòng nếu mục đích là đọc trạng thái của `make test`. Mã thoát của Make có thể khác mã cụ thể của công cụ con; yêu cầu cần chứng minh ở đây là thành công trả `0` và thất bại trả khác `0`.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Từ thư mục gốc, chạy `make install`, `make run` rồi `make run RUN_ARGS="--name Phuong"`. Hai lần chạy lần lượt in `Xin chào, Python!` và `Xin chào, Phuong!`. Thêm `test-cli` vào danh sách `.PHONY` và thêm công thức:

```makefile
test-cli:
	"$(VENV_PYTHON)" -m pytest tests/test_cli.py $(TEST_ARGS)
```

Lệnh không truyền thêm cờ thu thập đủ bốn ca trong file; `-k rejects_blank_name` khớp duy nhất `test_greeting_rejects_blank_name`, nên có một ca đạt và ba ca bỏ chọn. Python vẫn lấy từ môi trường dự án, còn `TEST_ARGS` là đối số tin cậy do người phát triển nhập. Bảng đối chiếu cần phân biệt:

| Lệnh | Loại vấn đề có thể phát hiện |
|---|---|
| `test` | Hành vi thực tế khác kỳ vọng trong các ca đã viết |
| `lint` | Vi phạm quy tắc Ruff đã bật, như import không dùng |
| `format-check` | Bố cục mã khác định dạng của Ruff formatter, không tự sửa |
| `typecheck` | Kiểu trả về hay cách dùng kiểu không phù hợp khai báo |

**Bài 2.** Kỳ vọng sai khiến `make test` trả khác `0` vì nội dung stdout không khớp. Với công thức có `|| true`, mypy vẫn in lỗi trả `int` khi hàm khai báo `str`, nhưng shell biến kết quả thành thành công nên `make typecheck` trả `0`. Sửa công thức:

```makefile
typecheck:
	"$(VENV_PYTHON)" -m mypy
```

Chạy lại trước khi sửa hàm phải nhận trạng thái khác `0`, chứng minh lớp bọc đã truyền lỗi. Sau đó khôi phục kỳ vọng `Xin chào, Phuong!\n` và sửa hàm:

```python
def label(count: int) -> str:
    return str(count)
```

Khi không còn lỗi khác, hai lệnh trả `0`. Báo cáo cần có ba thời điểm: mã sai với lớp bọc lỗi, mã sai với lớp bọc đúng, mã đã sửa với lớp bọc đúng. Không yêu cầu Make giữ nguyên số mã thoát của pytest hay mypy; điều cần giữ là ý nghĩa thành công/thất bại.

**Bài 3.** Thêm ca dưới đây vào `tests/test_cli.py`, dùng lại các import đã có:

```python
def test_main_rejects_whitespace_without_greeting(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--name", "\t "])

    captured = capsys.readouterr()
    assert exc_info.value.code == 2
    assert captured.out == ""
    assert "Tên không được để trống" in captured.err
```

`strip()` biến đầu vào thành chuỗi rỗng; `parser.error` ghi lỗi ra stderr rồi thoát trước khi in lời chào. Chạy tương tác:

```bash
make run RUN_ARGS="--name '   '"
printf 'Mã thoát của make: %s\n' "$?"
```

Dấu nháy đơn bên trong giá trị `RUN_ARGS` được shell thực thi công thức dùng để giữ ba dấu cách thành một đối số. Make phải trả khác `0`; không ép kỳ vọng nó trả đúng `2`.

**Bài 4.** Ở máy phát triển, chạy `make format`, `make check`, `make verify`; sửa lỗi thực sự trước khi thử lại. CI chỉ kiểm tra, không chạy `format` để tự sửa. Thêm biến và thay công thức `build` hiện có, không tạo target `build` thứ hai:

```makefile
DIST_DIR ?= dist

build:
	"$(VENV_PYTHON)" -m build --outdir "$(DIST_DIR)"
```

Một script CI cho chính dự án không có phụ thuộc chạy này:

```sh
#!/bin/sh
set -eu

PROJECT_ROOT="$(pwd)"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' 0
trap 'exit 1' HUP INT TERM

make install
make verify DIST_DIR="$WORK_DIR/dist"

WHEEL="$WORK_DIR/dist/project_kit-0.1.0-py3-none-any.whl"
test -f "$WHEEL"
"$PROJECT_ROOT/.venv/bin/python" -m venv "$WORK_DIR/venv"
"$WORK_DIR/venv/bin/python" -m pip install --no-deps "$WHEEL"

cd "$WORK_DIR"
"$WORK_DIR/venv/bin/python" -m project_kit --name Smoke
"$WORK_DIR/venv/bin/project-kit" --name Smoke
```

Chạy script từ gốc dự án. `set -eu` dừng ở lỗi của các lệnh đơn trong script; trap xóa đúng thư mục do `mktemp` vừa tạo, kể cả khi một lệnh thất bại. Không dùng tùy chọn Make chạy song song trong bài này. Hai điểm vào phải in `Xin chào, Smoke!`; lỗi cài hoặc chạy làm script thất bại. Đường dẫn wheel cụ thể nằm trong thư mục mới nên không chọn nhầm wheel `0.0.9` hay sản phẩm sót lại. `--no-deps` chỉ đúng với dữ kiện ứng dụng không có phụ thuộc chạy.

`build` không tự phát hành vì tạo gói và công bố gói có phạm vi tác động, quyền truy cập và điều kiện duyệt khác nhau. File trong `dist/` có thể thuộc lần chạy cũ; cần lần build hiện tại thành công và kiểm tra chính sản phẩm của lần đó. Smoke test này xác nhận cài và chạy điểm vào; nếu cần xác minh tự động cả nội dung đầu ra, bổ sung assertion, không suy ra mọi hành vi đều đúng chỉ từ mã thoát `0`.

</details>

## Câu hỏi tự kiểm tra

1. Theo hợp đồng của bài, `check`, `verify` và `format` khác nhau thế nào về phạm vi và tác động lên mã nguồn?
2. Vì sao `.venv/bin/python -m pytest` đáng tin cậy hơn lệnh `pytest` đứng riêng? Có cần kích hoạt môi trường trước mỗi lần gọi Make không?
3. Điều gì có thể xảy ra nếu có file tên `test` nhưng target `test` không được khai báo trong `.PHONY`?
4. Nếu chạy `make -j verify`, thứ tự `check test build` có bảo đảm build chỉ bắt đầu sau khi mọi kiểm tra đạt không? Vì sao?
5. Hai người dùng cùng `make test` nhưng phụ thuộc được cài từ các khoảng phiên bản ở hai ngày khác nhau. Có thể khẳng định họ có môi trường tái lập không?
6. Môi trường xây dựng cô lập và môi trường sạch để thử wheel giải quyết hai loại rủi ro nào khác nhau?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. `check` gồm lint, kiểm tra định dạng và kiểm tra kiểu, không tự sửa. `verify` thêm kiểm thử và tạo gói, nên còn sinh sản phẩm xây dựng. `format` chủ động sửa bố cục mã; không đưa nó vào cổng CI chỉ đọc vì như vậy có thể che việc commit chưa đạt định dạng.
2. Đường dẫn Python cụ thể xác định môi trường chứa pytest, thay vì để `PATH` chọn một executable khác. Không cần kích hoạt thủ công vì Make đã gọi thẳng trình thông dịch của `.venv`; vẫn phải cài nhóm `dev` trước.
3. Make có thể xem file đó là target đã cập nhật và bỏ qua công thức khi không có điều kiện tiên quyết buộc chạy lại. `.PHONY` xác định đây là hành động, nên tên file không được dùng để quyết định bỏ qua.
4. Không. Các điều kiện tiên quyết của `verify` không tạo quan hệ phụ thuộc tuần tự với nhau; `-j` có thể chạy chúng đồng thời. Nếu build phải chờ cổng kiểm tra, cần mô hình hóa quan hệ đó hoặc dùng các bước CI tuần tự; bài mẫu quy định chạy Make mặc định, không dùng `-j`.
5. Không. Cùng tên lệnh chỉ thống nhất ý định và cấu hình. Các khoảng phiên bản vẫn cho phép lựa chọn phụ thuộc khác nhau; cần chính sách khóa, cách cài theo khóa, phiên bản Python và nền tảng để đưa ra cam kết mạnh hơn.
6. Cô lập build chuẩn bị backend và yêu cầu xây dựng theo `[build-system]`, giảm phụ thuộc ngẫu nhiên vào môi trường phát triển. Thử wheel ở môi trường sạch kiểm tra sản phẩm đóng gói có cài và chạy được mà không dựa vào editable hay nguồn trong kho. Build thành công không thay thế việc thử sản phẩm, và cả hai cũng không chứng minh tính tái lập từng byte.

</details>

## Checklist trước khi xuất bản

- [ ] `make help` liệt kê các tác vụ chính và tài liệu nêu đúng trách nhiệm `check`, `verify`, `format`, `build`.
- [ ] Từ kho chưa có `.venv`, `make install` tạo môi trường với Python đáp ứng `requires-python` và cài đủ nhóm `dev`.
- [ ] Các target chạy công cụ qua Python của dự án; kiểm tra `--version` xác nhận không vô tình dùng Python hệ thống.
- [ ] `run`, `test` và `check` không âm thầm cài hoặc cập nhật phụ thuộc; `format-check` không sửa mã.
- [ ] Tất cả target hành động có `.PHONY`, công thức dùng TAB thật và lệnh được gọi từ đúng thư mục gốc.
- [ ] Một kiểm thử cố ý sai và một lỗi kiểu cố ý đều làm Make trả khác `0`; đã khôi phục mã đúng sau phép thử.
- [ ] CLI từ chối tên trắng, không in lời chào lên stdout khi lỗi và có kiểm thử xác nhận stderr cùng mã thoát trực tiếp.
- [ ] `TEST_ARGS` chọn lọc được kiểm thử; tài liệu chỉ cho phép dùng cơ chế ghép đối số shell với đầu vào tin cậy.
- [ ] CI gọi lại hợp đồng lệnh chung, không tự sửa mã và không dựa vào thứ tự điều kiện tiên quyết khi bật chạy song song.
- [ ] Wheel của lần build hiện tại được cài vào môi trường ngoài kho mã; cả lệnh console và `python -m project_kit` chạy được.
- [ ] Sản phẩm cũ không được chọn nhầm, tài nguyên tạm được dọn khi thất bại và build không tự tải gói lên kho hay triển khai.
- [ ] Tài liệu nêu rõ nền tảng hỗ trợ và mức cam kết phụ thuộc; không gọi các khoảng phiên bản là tệp khóa hay hứa tái lập từng byte.

## Tổng kết

Giao diện lệnh nhất quán là một phần của cấu trúc dự án. Nó biến kiến thức rải rác trong terminal của từng người thành một quy trình có tên, có cấu hình và có kết quả kiểm chứng được. Khi ứng dụng phát triển từ CLI sang API, dịch vụ web hoặc tiến trình nền, nền tảng này giúp nhóm mở rộng quy trình mà không đánh mất tính rõ ràng của các thao tác hằng ngày.

## Tài liệu tham khảo

- [GNU Make Manual](https://www.gnu.org/software/make/manual/make.html): Tra cứu target giả `.PHONY`, cách chạy công thức, truyền biến và ý nghĩa thực thi song song.
- [Python: venv](https://docs.python.org/3/library/venv.html): Tra cứu cách tạo môi trường ảo, vị trí trình thông dịch và vì sao không bắt buộc kích hoạt khi gọi trực tiếp Python trong môi trường.
- [pytest: How to invoke pytest](https://docs.pytest.org/en/stable/how-to/usage.html): Tra cứu cách gọi bằng `python -m pytest`, chọn file và lọc ca bằng `-k`.
- [Ruff documentation](https://docs.astral.sh/ruff/): Tra cứu cấu hình trong `pyproject.toml` và phân biệt kiểm tra lint, định dạng cùng chế độ chỉ kiểm tra.
- [mypy: The mypy command line](https://mypy.readthedocs.io/en/stable/command_line.html): Tra cứu cách chạy kiểm tra kiểu, chỉ định phạm vi file và dùng cấu hình dự án.
- [PyPA build documentation](https://build.pypa.io/en/stable/): Tra cứu cách tạo sdist, wheel, chọn thư mục đầu ra và cơ chế cô lập môi trường xây dựng.
