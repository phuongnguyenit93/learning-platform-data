# Tạo console entry point và chạy ứng dụng bằng `python -m`

> **Trọng tâm bài học:** Tạo một CLI có cả lệnh console sau khi cài đặt và đường chạy `python -m`, cùng đi qua một hàm `main` có thể kiểm thử. **Nguyên tắc cốt lõi:** Tách điểm khởi chạy khỏi nghiệp vụ, chọn đúng môi trường Python và kiểm chứng đầu ra cùng mã thoát trên bản đóng gói, không chỉ trên cây nguồn.

## Mục tiêu học tập

- Phân biệt tên distribution, tên import package và tên lệnh console trong một dự án.
- Khai báo `[project.scripts]` và tạo `__main__.py` để hai cách khởi chạy dùng chung một callable.
- Thiết kế `main(argv=None)` với quy ước `stdout`, `stderr` và mã thoát nhất quán.
- Chẩn đoán lỗi `PATH`, interpreter, import tương đối và metadata entry point chưa được cài lại.
- Kiểm chứng cả hai đường chạy bằng kiểm thử hàm, tiến trình con và wheel trong môi trường sạch.

Một ứng dụng dòng lệnh Python nên có cách khởi chạy ổn định sau khi cài đặt, không buộc người dùng tìm đến một tệp trong thư mục mã nguồn. Hai cách phổ biến là tạo một lệnh như `loichao` bằng **console entry point**, và cho phép gọi package bằng `python -m loichao_cli`.

Bài học này xây dựng một CLI nhỏ, dùng chung một hàm xử lý cho cả hai cách chạy. Cách tổ chức đó cũng phù hợp với công cụ quản trị, lệnh nhập dữ liệu hoặc tác vụ bảo trì đi kèm một dịch vụ web Python: phần khởi chạy mỏng, logic ứng dụng có thể nhập và kiểm thử riêng.

## 1. Phân biệt tên dự án, tên package và tên lệnh

Ba tên sau có thể khác nhau và phục vụ ba cơ chế khác nhau:

| Thành phần | Tên trong ví dụ | Nơi sử dụng |
| --- | --- | --- |
| Distribution, tức dự án được đóng gói để cài đặt | `loichao-cli` | Trường `project.name`, thao tác cài đặt và metadata gói |
| Import package | `loichao_cli` | `import loichao_cli`, `python -m loichao_cli` |
| Lệnh được cài vào môi trường | `loichao` | Gõ `loichao --name Linh` trong terminal |

Tên lệnh không tự xuất hiện chỉ vì đã tạo một package cùng tên. Nó được khai báo trong cấu hình đóng gói và được công cụ cài đặt tạo ra khi cài distribution.

Hai đường khởi chạy sẽ hội tụ tại cùng một hàm:

```mermaid
flowchart TD
    A["loichao --name Linh"] --> B["Trình khởi chạy console do bộ cài tạo"]
    C["python -m loichao_cli --name Linh"] --> D["loichao_cli.__main__"]
    B --> E["cli.main nhận argv hoặc đọc đối số tiến trình"]
    D --> E
    E --> F{"Tham số hợp lệ?"}
    F -->|Có| G["Ghi lời chào ra stdout và trả về 0"]
    F -->|Không| H["argparse ghi lỗi ra stderr và phát SystemExit với mã 2"]
    G --> I["Điểm khởi chạy kết thúc tiến trình qua SystemExit"]
    H --> I
```

Điều cần giữ nhất quán là cách đọc tham số, kết quả và mã thoát. Không cần sao chép toàn bộ chương trình sang hai tệp khởi chạy.

## 2. Ví dụ hoàn chỉnh: xây dựng CLI loichao

**Bối cảnh:** Nhóm vận hành cần một công cụ chào tên người tham dự, dùng được tương tác qua lệnh `loichao` và trong script qua interpreter đã chọn. Dữ kiện nghiệm thu là tên `"Nguyễn An"`, số lần in `2`, đầu ra đúng hai dòng lời chào và mã thoát `0`; tên chỉ chứa khoảng trắng hoặc số lần in bằng `0` phải bị từ chối, không in lời chào.

Sản phẩm gồm bốn tệp đầy đủ dưới đây, sử dụng Python 3.10 trở lên, thư viện chuẩn `argparse` và bố cục `src`:

```text
loichao-project/
├── pyproject.toml
└── src/
    └── loichao_cli/
        ├── __init__.py
        ├── cli.py
        └── __main__.py
```

Vai trò từng tệp:

- `pyproject.toml` mô tả dự án, công cụ build và lệnh cần tạo khi cài đặt.
- `__init__.py` xác định package thông thường; giữ tệp này nhẹ và không chạy CLI khi import.
- `cli.py` chứa hàm `main` có thể gọi trực tiếp từ kiểm thử.
- `__main__.py` là điểm vào khi chạy `python -m loichao_cli`.

Bố cục `src` giúp việc chạy và kiểm thử dựa trên package đã cài thay vì vô tình import trực tiếp từ thư mục gốc dự án. Đổi lại, cần cài package vào môi trường trước khi chạy. Chỉ đứng tại thư mục chứa `pyproject.toml` chưa làm cho Python tự tìm package trong `src/`.

### 2.1. Khai báo dự án và console entry point

Nội dung `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "loichao-cli"
version = "0.1.0"
description = "Cong cu chao hoi tren dong lenh"
requires-python = ">=3.10"
dependencies = []

[project.scripts]
loichao = "loichao_cli.cli:main"

[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
```

Dòng quan trọng nhất đối với lệnh là:

```toml
loichao = "loichao_cli.cli:main"
```

Đọc khai báo này như sau:

1. Tạo một lệnh tên `loichao` trong môi trường được cài đặt.
2. Khi chạy lệnh, import module `loichao_cli.cli`.
3. Lấy callable tên `main` trong module đó.
4. Gọi callable và dùng kết quả để kết thúc tiến trình.

Phần bên phải là **đường dẫn import và tên callable**, không phải đường dẫn tệp hay câu lệnh shell. Không viết `src/loichao_cli/cli.py`, `python cli.py` hoặc `main()` ở vị trí này.

`setuptools` là phụ thuộc phục vụ build trong ví dụ, còn `dependencies` là các phụ thuộc runtime của ứng dụng. `argparse` thuộc thư viện chuẩn nên không thêm vào danh sách phụ thuộc runtime.

### 2.2. Giữ import package không gây tác dụng phụ

Nội dung `src/loichao_cli/__init__.py` có thể chỉ là:

```python
"""Ứng dụng chào hỏi dùng trên dòng lệnh."""
```

Không đặt `parse_args()`, `print()` hoặc lời gọi tác vụ thật trong tệp này. Một hệ thống khác có thể cần `import loichao_cli` để dùng thư viện mà không muốn ứng dụng đọc tham số của tiến trình đang chạy.

### 2.3. Viết hàm `main` dùng chung

Nội dung `src/loichao_cli/cli.py`:

```python
import argparse
from collections.abc import Sequence


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("phải là số nguyên") from exc

    if number < 1:
        raise argparse.ArgumentTypeError("phải lớn hơn hoặc bằng 1")

    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loichao",
        description="In lời chào từ dòng lệnh.",
    )
    parser.add_argument("--name", required=True, help="Tên người nhận lời chào")
    parser.add_argument(
        "--repeat",
        type=positive_int,
        default=1,
        help="Số lần in lời chào, mặc định: 1",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    name = args.name.strip()
    if not name:
        parser.error("--name không được rỗng")

    for _ in range(args.repeat):
        print(f"Xin chào, {name}!")

    return 0
```

Hàm này có hai chế độ gọi:

- `main()` nhận `argv=None`, để `argparse` đọc các đối số thực từ `sys.argv[1:]`.
- `main(["--name", "Linh"])` đọc danh sách được truyền vào. Cách này hữu ích khi kiểm thử mà không sửa biến toàn cục `sys.argv`.

Danh sách truyền trực tiếp không chứa tên chương trình. Ví dụ đúng là `main(["--name", "Linh"])`, không phải `main(["loichao", "--name", "Linh"])`.

Tham số `argv` cần có giá trị mặc định. Trình khởi chạy console gọi `main()` mà không tự truyền một danh sách đối số vào hàm. Việc đọc đối số là trách nhiệm của `main` và bộ phân tích tham số.

`prog="loichao"` cố ý giữ một tên hiển thị ổn định trong thông báo trợ giúp, kể cả khi người dùng chọn chạy bằng `python -m`. Nó không tạo lệnh hệ thống; phần `[project.scripts]` mới đảm nhiệm việc đó.

### 2.4. Thêm điểm vào cho package

Nội dung `src/loichao_cli/__main__.py`:

```python
from .cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

`__main__.py` chỉ chuyển quyền điều khiển cho `main`. Không phân tích đối số hoặc lặp lại nghiệp vụ ở đây.

Khối bảo vệ `if __name__ == "__main__"` cho phép Python chạy chương trình khi module là điểm vào, nhưng không chạy CLI nếu một đoạn mã khác import `loichao_cli.__main__`. `raise SystemExit(main())` chuyển kết quả trả về của hàm thành mã thoát của tiến trình.

### 2.5. Chạy đầu-cuối và đối chiếu sản phẩm

Sau khi lưu đủ bốn tệp, tại thư mục `loichao-project` chạy trên shell POSIX:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
loichao --name "Nguyễn An" --repeat 2
echo $?
python -m loichao_cli --name "Nguyễn An" --repeat 2
echo $?
```

Cả hai lần gọi đều tạo ra đúng phần đầu ra sau; dòng cuối là mã thoát do `echo` hiển thị, không phải dữ liệu CLI:

```text
Xin chào, Nguyễn An!
Xin chào, Nguyễn An!
0
```

Nhánh ngoại lệ được nghiệm thu bằng `loichao --name "   "` và `python -m loichao_cli --name Linh --repeat 0`. Cả hai phải có `stdout` rỗng, thông báo lỗi trên `stderr` và mã thoát `2`. Tên chỉ chứa khoảng trắng đi qua bước `strip()` rồi bị `parser.error()` từ chối; `0` bị `positive_int` từ chối trước vòng lặp. Kiểm tra mã thoát ngay sau từng lệnh, không sau lệnh chẩn đoán khác.

### 2.6. Phân tích các quyết định thiết kế

1. **Một callable dùng chung:** Console entry point và `__main__.py` chỉ chuyển quyền điều khiển. Thêm tên lệnh không làm xuất hiện một bản sao nghiệp vụ dễ lệch cách xử lý lỗi.
2. **Đối số có thể truyền vào:** `main(argv=None)` đáp ứng cách bộ cài gọi hàm không đối số, đồng thời cho phép kiểm thử danh sách đầu vào xác định mà không sửa `sys.argv` toàn cục.
3. **Kiểm tra dữ liệu trước khi in:** Bộ chuyển kiểu và bước chuẩn hóa tên chặn đầu vào sai trước mọi đầu ra nghiệp vụ. Pipeline không nhận một phần lời chào rồi mới phát hiện lỗi.
4. **Import nhẹ và bố cục `src`:** Package có thể được nhập từ kiểm thử mà không chạy CLI; việc cài đặt trở thành một phần có chủ ý của quy trình xác nhận import và metadata. Kiểm tra wheel ở mục 8 bổ sung bằng chứng cho bản phát hành, thay vì chỉ dựa vào editable install.

## 3. Cài vào môi trường rồi chạy theo cả hai cách

Các lệnh dưới đây thực hiện tại thư mục `loichao-project`. Phần kích hoạt môi trường minh họa cho shell POSIX:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

Từ đây, giả định `python` là interpreter của môi trường vừa kích hoạt. Có thể kiểm tra interpreter thực tế bằng:

```bash
python -c "import sys; print(sys.executable)"
python -m pip --version
```

Lệnh `python -m pip` chọn `pip` thuộc đúng interpreter đang dùng. Điều này tránh tình huống `pip` cài vào một Python nhưng lệnh `python` lại khởi chạy một Python khác.

`pip install -e .` là cài đặt editable dành cho phát triển. Package trở nên import được và lệnh console được tạo trong môi trường, trong khi việc sửa mã Python thường được phản ánh trực tiếp từ cây nguồn. Việc cài đặt cần các công cụ build phù hợp; nếu chúng chưa có sẵn thì công cụ cài đặt có thể cần tải xuống.

### Chạy bằng lệnh đã cài

```bash
loichao --name Linh
loichao --name "Nguyễn An" --repeat 2
loichao --help
```

Kết quả mong đợi của lệnh thứ hai:

```text
Xin chào, Nguyễn An!
Xin chào, Nguyễn An!
```

Dấu nháy giữ tên chứa khoảng trắng thành một đối số. Shell xử lý dấu nháy trước khi Python nhận danh sách đối số.

### Chạy package bằng interpreter được chọn

```bash
python -m loichao_cli --name Linh
python -m loichao_cli --name "Nguyễn An" --repeat 2
python -m loichao_cli --help
```

Hai nhóm lệnh đi qua cùng một `main`, nên có cùng quy tắc tham số và cùng kết quả nghiệp vụ. Dùng tên import `loichao_cli` sau `-m`, không dùng tên distribution `loichao-cli` của dự án này và không thêm đuôi `.py`.

Không cần chạy `python src/loichao_cli/__main__.py`. Cách đó thực thi tệp theo đường dẫn, làm mất ngữ cảnh package cần cho import tương đối `from .cli import main`.

## 4. Hiểu đúng cơ chế của console entry point

Khi cài distribution, công cụ cài đặt đọc metadata entry point và tạo trình khởi chạy theo cơ chế phù hợp với nền tảng. Về ý nghĩa, trình khởi chạy tương đương:

```python
from loichao_cli.cli import main

raise SystemExit(main())
```

Đây là mã minh họa cơ chế, không phải một tệp cần tự tạo. Chi tiết trình khởi chạy thực tế có thể khác, nhưng ứng dụng nên dựa vào hợp đồng gọi callable thay vì phụ thuộc vào hình thức tệp được sinh ra.

### Lệnh nằm trong môi trường cài đặt

Trong một virtual environment, trình khởi chạy được đặt ở thư mục chứa các lệnh của môi trường đó. Khi kích hoạt môi trường, thư mục này được đưa vào `PATH` để shell tìm thấy `loichao`.

Do đó, hai điều kiện sau là riêng biệt:

1. Python đang dùng có import được package không?
2. Shell có tìm thấy đúng lệnh `loichao` trên `PATH` không?

Một package có thể đã được cài vào một môi trường nhưng shell không tìm được lệnh vì môi trường chưa được kích hoạt. Ngược lại, shell có thể tìm thấy một lệnh trùng tên thuộc môi trường cũ.

Không cần tự đặt quyền thực thi cho `cli.py` hoặc thêm shebang vào từng module để dùng `[project.scripts]`. Phần cài đặt chịu trách nhiệm tạo lệnh phù hợp.

### Khi nào phải cài lại?

Với cài đặt editable:

- Sửa phần thân hàm `main` thường không cần cài lại.
- Đổi tên lệnh, đổi đích entry point, thêm một lệnh mới hoặc đổi metadata dự án thì cần chạy lại `python -m pip install -e .`.
- Với cài đặt thông thường từ wheel, sửa cây nguồn không cập nhật bản đã cài. Cần build và cài bản mới.

Ví dụ, sau khi đổi khai báo thành `loichao-moi = "loichao_cli.cli:main"`, chỉ lưu `pyproject.toml` không bảo đảm shell đã có lệnh mới. Metadata và trình khởi chạy được cập nhật qua quá trình cài đặt.

## 5. Hiểu đúng cơ chế của `python -m`

Tùy chọn `-m` yêu cầu interpreter tìm và thực thi module theo hệ thống import của Python. Nó không có nghĩa là tìm một tệp cùng tên trong thư mục `scripts` và cũng không tự cài package.

Có hai trường hợp chính:

| Đích sau `-m` | Python thực thi |
| --- | --- |
| Một module, chẳng hạn `package.task` | Mã của module được tìm theo tên đó |
| Một package, chẳng hạn `loichao_cli` | Module `loichao_cli.__main__` của package |

Khi chạy `python -m loichao_cli`, Python khởi tạo package rồi chạy `__main__.py` với vai trò module chính, tức `__name__ == "__main__"`. Module vẫn có ngữ cảnh package, vì vậy import tương đối trong `__main__.py` hoạt động.

`-m` không tự dò và gọi một hàm tên `main`. Trong ví dụ, chính `__main__.py` thực hiện lời gọi đó. Vì `cli.py` chỉ định nghĩa hàm mà không gọi nó ở cấp module, chạy `python -m loichao_cli.cli` sẽ không thực hiện lời chào. Giao diện được hỗ trợ của ứng dụng là `python -m loichao_cli`.

### Vì sao `python -m` hữu ích?

- Chỉ rõ interpreter và môi trường thực thi thay vì phụ thuộc vào một tên lệnh trên `PATH`.
- Chạy tốt trong script tự động hoặc CI khi đường dẫn interpreter đã được xác định.
- Giữ ngữ cảnh package cho các import tương đối.
- Là một đường khởi chạy dự phòng khi cần chẩn đoán vấn đề với trình khởi chạy console.

Tuy vậy, `python -m` vẫn cần package nằm trên đường tìm kiếm import của interpreter đó. Với bố cục `src` trong bài, hãy cài package trước; không thêm thủ công `src` vào `sys.path` để che một lỗi cài đặt.

### Thư mục hiện tại vẫn có ảnh hưởng

Cài đặt package giúp import không phụ thuộc vào việc đứng đúng thư mục mã nguồn. Nhưng thư mục làm việc hiện tại vẫn có thể ảnh hưởng đến:

- Các đường dẫn tương đối mà ứng dụng dùng để đọc hoặc ghi dữ liệu.
- Khả năng một tệp hoặc package cùng tên trong thư mục hiện tại che khuất package đã cài khi chạy Python theo cách thông thường.

Ví dụ, không đặt một tệp `argparse.py` trong thư mục làm việc rồi ngạc nhiên khi import `argparse` không lấy thư viện chuẩn. Cũng không nên thiết kế CLI chỉ đọc được cấu hình khi chạy từ thư mục gốc repository.

## 6. Mã thoát, trợ giúp và thông báo lỗi

Entry point tốt phải trả kết quả đúng cho cả người dùng terminal và chương trình gọi nó từ shell, CI hoặc tác vụ nền.

Quy ước trong ví dụ:

| Tình huống | Kênh đầu ra | Mã thoát |
| --- | --- | --- |
| In lời chào thành công | `stdout` | `0` |
| Yêu cầu `--help` | `stdout` | `0` |
| Thiếu `--name`, `--repeat` sai hoặc tên rỗng | `stderr` | `2` |

`argparse` đã xử lý trợ giúp và lỗi cú pháp bằng `SystemExit`. Hàm `main` không nhất thiết chạy đến `return 0` trong những trường hợp này. `parser.error()` cũng in lỗi và kết thúc bằng mã `2`.

Thử các đầu vào sau để quan sát hành vi:

```bash
loichao --help
loichao
loichao --name Linh --repeat 0
loichao --name "   "
```

Trong shell POSIX, có thể xem mã thoát ngay sau lệnh:

```bash
python -m loichao_cli --name Linh --repeat 0
echo $?
```

Kết quả mong đợi là `2`. Cần kiểm tra ngay sau lệnh cần đo, vì một lệnh khác sẽ thay giá trị đó.

### Vì sao nên trả về số nguyên?

Đối với giao diện entry point này:

- `return 0` biểu thị thành công.
- `return 1` có thể dùng cho một lỗi ứng dụng đã được xử lý và báo rõ.
- `return None` cũng dẫn đến kết thúc thành công khi đi qua `SystemExit`, nhưng `return 0` thể hiện chủ ý rõ hơn.
- Không trả về chuỗi dữ liệu, chẳng hạn `return "Đã hoàn tất"`, để thay cho việc in kết quả. Khi chuyển chuỗi đó cho `SystemExit`, Python coi đó là thông báo lỗi, ghi ra `stderr` và kết thúc với mã lỗi `1`.

Nếu công cụ thực tế gọi cơ sở dữ liệu hoặc API, hãy bắt những lỗi dự kiến ở ranh giới CLI, viết thông báo ngắn lên `stderr`, rồi trả một mã khác `0` đã được quy ước. Không bọc toàn bộ chương trình bằng một khối bắt lỗi quá rộng rồi trả `0`, vì tác vụ tự động sẽ hiểu sai rằng công việc thành công.

Đối với dữ liệu dùng trong pipeline, giữ dữ liệu chính trên `stdout`; thông báo tiến độ hoặc chẩn đoán nên đi qua `stderr`. Việc chọn entry point không tự giải quyết sự phân tách hai luồng này.

## 7. Kiểm thử phần xử lý và đường khởi chạy

Có thể kiểm tra `main` mà không khởi động shell. Ví dụ sau minh họa một tệp kiểm thử `tests/test_cli.py` trong dự án ứng dụng:

```python
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from loichao_cli.cli import main


class CliTests(unittest.TestCase):
    def test_main_prints_two_greetings(self):
        output = StringIO()

        with redirect_stdout(output):
            code = main(["--name", "Linh", "--repeat", "2"])

        self.assertEqual(code, 0)
        self.assertEqual(
            output.getvalue(),
            "Xin chào, Linh!\nXin chào, Linh!\n",
        )

    def test_main_rejects_non_positive_repeat(self):
        errors = StringIO()

        with redirect_stderr(errors):
            with self.assertRaises(SystemExit) as caught:
                main(["--name", "Linh", "--repeat", "0"])

        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--repeat", errors.getvalue())

    def test_package_module_entry_point(self):
        result = subprocess.run(
            [sys.executable, "-m", "loichao_cli", "--name", "Linh"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=None,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Xin chào, Linh!\n")
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
```

Với đầu ra tiếng Việt ở tiến trình con, cần thống nhất mã hóa khi kiểm thử. Có thể đặt UTF-8 cho Python bằng biến môi trường lúc chạy bộ kiểm thử trên shell POSIX:

```bash
PYTHONIOENCODING=utf-8 python -m unittest discover -s tests -v
```

`sys.executable` bảo đảm kiểm thử tiến trình con dùng cùng interpreter với bộ kiểm thử. `env=None` để tiến trình con kế thừa môi trường, bao gồm cấu hình UTF-8 của lệnh trên. `check=False` cho phép bài kiểm thử tự kiểm tra mã thoát và hiển thị lỗi mong muốn.

Ba bài kiểm thử kiểm tra ba khía cạnh khác nhau:

1. Gọi hàm trực tiếp xác nhận xử lý tham số và đầu ra.
2. Đầu vào sai xác nhận quy ước mã thoát của `argparse`.
3. Khởi động tiến trình con xác nhận `__main__.py` thực sự nối được đến `main`.

Các kiểm thử đó chưa chứng minh trình khởi chạy `loichao` đã được tạo đúng trong bản phân phối. Cần thêm kiểm tra cài đặt thật ở bước đóng gói.

## 8. Kiểm tra bản đóng gói trong một môi trường sạch

Một entry point hoạt động trong editable install chưa đủ bảo đảm wheel phát hành đã chứa đúng package và metadata. Trước khi phát hành, nên build wheel rồi cài vào một môi trường mới.

Minh họa tại thư mục gốc dự án trên shell POSIX:

```bash
python -m pip install build
python -m build --wheel

python -m venv .venv-smoke
.venv-smoke/bin/python -m pip install dist/loichao_cli-0.1.0-py3-none-any.whl

.venv-smoke/bin/loichao --name Linh
.venv-smoke/bin/python -m loichao_cli --name Linh
```

Tên wheel trên tương ứng với dự án Python thuần trong ví dụ. Nếu đã đổi tên, phiên bản hoặc cấu hình build, hãy dùng tên tệp wheel thực tế được tạo ra. `build` là công cụ phục vụ quy trình phát hành, không phải phụ thuộc runtime cần thêm vào `project.dependencies`.

Trong bước kiểm tra sạch:

- Gọi trực tiếp interpreter và lệnh bên trong `.venv-smoke` để không vô tình dùng môi trường phát triển.
- Thử cả lệnh console và `python -m` với cùng đối số.
- Thử `--help` và một đầu vào sai để kiểm tra cả đường thành công lẫn lỗi.
- Thử từ một thư mục làm việc không chứa mã nguồn, dùng đường dẫn tuyệt đối tới interpreter hoặc lệnh trong môi trường sạch.
- Không dựa vào `PYTHONPATH=src` hoặc editable install của môi trường cũ để làm cho bản phân phối chạy được.

Không cần tự chép tệp `cli.py` hay trình khởi chạy sinh ra sang máy khác. Phân phối wheel hoặc distribution qua quy trình cài đặt để công cụ cài đặt tạo đúng lệnh cho môi trường đích.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý có mục tiêu |
| --- | --- | --- |
| Shell báo không tìm thấy `loichao` | Chưa cài distribution hoặc thư mục lệnh của môi trường không ở `PATH` | Kiểm tra môi trường, chạy `python -m pip install -e .`, rồi thử `python -m loichao_cli` |
| `No module named loichao_cli` | Interpreter hiện tại chưa cài package; đang dựa vào bố cục `src` mà chưa cài | Xem `sys.executable`, dùng chính interpreter đó chạy `-m pip install -e .` |
| Báo package không có `__main__` | Thiếu `__main__.py` hoặc bản đã cài chưa chứa tệp này | Thêm đúng tệp trong package, build/cài lại nếu không dùng editable install |
| `attempted relative import with no known parent package` | Đang chạy trực tiếp đường dẫn `__main__.py` | Chuyển sang `python -m loichao_cli` sau khi cài |
| Lệnh báo không import được module/callable | Đích trong `[project.scripts]` viết sai hoặc hàm đã đổi tên | Đối chiếu `loichao_cli.cli:main`, bảo đảm hàm tồn tại và cài lại metadata |
| `main()` thiếu đối số khi chạy lệnh | Hàm entry point yêu cầu một đối số bắt buộc | Dùng chữ ký `main(argv=None)` rồi để bộ phân tích đọc đối số |
| Đổi tên lệnh trong cấu hình nhưng lệnh mới không có | Chưa cập nhật cài đặt | Chạy lại bước cài đặt, kiểm tra xem có đang gọi nhầm môi trường không |
| `python -m` chạy nhưng lệnh console dùng mã cũ | Shell tìm một trình khởi chạy thuộc môi trường khác | Kiểm tra vị trí lệnh trên `PATH`, kích hoạt đúng môi trường hoặc gọi bằng đường dẫn đầy đủ |
| Import package làm chương trình đòi tham số | CLI được gọi ngay ở cấp module khi import | Chuyển thực thi vào `main` và dùng điểm vào được bảo vệ |

Để kiểm tra bản cài của ví dụ, có thể dùng:

```bash
python -m pip show loichao-cli
python -c "import loichao_cli; print(loichao_cli.__file__)"
```

Lệnh thứ nhất dùng tên distribution; lệnh thứ hai dùng tên import package. Đường dẫn in ra giúp phát hiện đang dùng bản cài hoặc cây nguồn không mong muốn.

## Bài thực hành

### Bài 1 — Thêm một lệnh, không nhân đôi nghiệp vụ

**Dữ kiện:** Distribution `loichao-cli` đã cài editable, có lệnh `loichao` trỏ đến `loichao_cli.cli:main` và có `__main__.py` như sản phẩm mẫu. Cần thêm lệnh `chao-ban`, không đổi hàm xử lý và không xóa lệnh cũ.

**Đầu ra cần nộp:** Khối `[project.scripts]` mới, lệnh cập nhật cài đặt và kết quả mong đợi khi gọi `loichao`, `chao-ban`, `python -m loichao_cli` với `--name Linh --repeat 2`. Không sao chép `cli.py`. Giải thích vì sao không cần sửa `__main__.py` và vì sao trợ giúp của `chao-ban` vẫn có thể hiển thị tên `loichao`.

### Bài 2 — Kiểm chứng trường hợp biên tại hàm main

**Dữ kiện:** Dùng nguyên hợp đồng `main(argv=None)` của sản phẩm mẫu: tên được `strip()`, `--repeat` là số nguyên dương, lỗi tham số do `argparse` xử lý. Có năm danh sách đối số độc lập:

| Ca | Danh sách truyền vào `main` |
| --- | --- |
| A | `["--name", "  An  ", "--repeat", "2"]` |
| B | `["--name", "   "]` |
| C | `["--name", "An", "--repeat", "0"]` |
| D | `["--name", "An", "--repeat", "abc"]` |
| E | `["--help"]` |

**Đầu ra cần nộp:** Bảng nêu `stdout`, `stderr` và kết quả gọi hàm cho từng ca; phân biệt giá trị trả về với `SystemExit`. Viết ít nhất hai kiểm thử `unittest` hoàn chỉnh cho ca A và C, có kiểm tra đầu ra và mã tương ứng. Không sửa `sys.argv` toàn cục.

### Bài 3 — Thiết kế ranh giới lỗi ứng dụng

**Dữ kiện:** Dự án `status-check` đã có cấu hình build và tìm package trong `src`; package `status_check` có `__init__.py` rỗng. Cần lệnh `status-check` và đường `python -m status_check` theo hợp đồng sau:

- Không có đối số: in `OK` một dòng lên `stdout`, `stderr` rỗng, mã thoát `0`.
- Có `--fail`: `stdout` rỗng, in `Kiểm tra thất bại` một dòng lên `stderr`, mã thoát `7`.
- `--help` theo quy ước `argparse`; import `status_check.cli` hoặc `status_check.__main__` không đọc đối số, không in gì.

**Đầu ra cần nộp:** Khối `[project.scripts]`, toàn bộ `cli.py` và `__main__.py`. Hàm dùng chung phải chấp nhận `argv=None`; không dùng chuỗi thông báo làm giá trị trả về. Nêu cách xác nhận mã `7` từ cả hai đường chạy.

### Bài 4 — Nghiệm thu wheel không dựa vào môi trường phát triển

**Dữ kiện:** Đứng tại gốc dự án `loichao-cli`, đã có wheel `dist/loichao_cli-0.1.0-py3-none-any.whl` đúng sản phẩm mẫu, không có phụ thuộc runtime. Shell POSIX có Python và `venv`; `PATH` có thể đang chứa một lệnh `loichao` cũ và `PYTHONPATH` có thể trỏ tới cây nguồn.

**Đầu ra cần nộp:** Một script smoke test tạo môi trường tạm, cài chính wheel này, chuyển sang thư mục không chứa mã nguồn và kiểm tra **cả hai đường chạy**. Mỗi đường phải kiểm tra: lời chào `Linh` lặp hai lần có đầu ra chính xác và mã `0`; `--help` thành công; `--repeat 0` và tên chỉ chứa khoảng trắng đều có `stdout` rỗng, `stderr` không rỗng, mã `2`. Script chỉ báo PASS sau khi mọi kiểm tra đạt, không gọi lệnh console tìm ngẫu nhiên qua `PATH`.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

```toml
[project.scripts]
loichao = "loichao_cli.cli:main"
chao-ban = "loichao_cli.cli:main"
```

Cập nhật metadata và các trình khởi chạy bằng `python -m pip install -e .` trong đúng môi trường. Gọi ba lệnh sau, kiểm tra `echo $?` ngay sau từng lệnh:

```bash
loichao --name Linh --repeat 2
echo $?
chao-ban --name Linh --repeat 2
echo $?
python -m loichao_cli --name Linh --repeat 2
echo $?
```

Mỗi lần gọi in hai dòng `Xin chào, Linh!`, không ghi `stderr` và có mã `0`. Hai tên lệnh là hai trình khởi chạy cùng gọi một callable. `__main__.py` không phụ thuộc tên lệnh đã đăng ký nên không cần sửa. Trợ giúp vẫn hiển thị `loichao` vì `prog="loichao"` được cố định trong bộ phân tích; đó là lựa chọn hiển thị, không phải lỗi đăng ký lệnh.

### Bài 2

| Ca | `stdout` | `stderr` | Kết quả gọi hàm và lý do |
| --- | --- | --- | --- |
| A | Hai dòng `Xin chào, An!` | Rỗng | Trả `0`; khoảng trắng ngoài tên được bỏ trước khi in |
| B | Rỗng | Có thông báo tên không được rỗng | Phát `SystemExit(2)` vì `strip()` tạo chuỗi rỗng |
| C | Rỗng | Có lỗi `--repeat` | Phát `SystemExit(2)` vì số lần phải từ `1` trở lên |
| D | Rỗng | Có lỗi `--repeat` | Phát `SystemExit(2)` vì không chuyển được `abc` thành số nguyên |
| E | Nội dung trợ giúp | Rỗng | Phát `SystemExit(0)`; không đi đến `return 0` cuối hàm |

Một tệp kiểm thử dùng được cho hai ca bắt buộc:

```python
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from loichao_cli.cli import main


class BoundaryTests(unittest.TestCase):
    def test_trimmed_name_and_repeat(self):
        output, errors = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = main(["--name", "  An  ", "--repeat", "2"])

        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue(), "Xin chào, An!\nXin chào, An!\n")
        self.assertEqual(errors.getvalue(), "")

    def test_zero_repeat_is_rejected(self):
        output, errors = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            with self.assertRaises(SystemExit) as caught:
                main(["--name", "An", "--repeat", "0"])

        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("--repeat", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
```

Bắt `SystemExit` trong kiểm thử là cần thiết vì lỗi tham số cố ý kết thúc đường CLI. Không bắt nó rồi biến thành mã thành công trong chương trình thật.

### Bài 3

Thêm vào cấu hình dự án đã có:

```toml
[project.scripts]
status-check = "status_check.cli:main"
```

Tệp `src/status_check/cli.py`:

```python
import argparse
import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="status-check")
    parser.add_argument("--fail", action="store_true")
    args = parser.parse_args(argv)

    if args.fail:
        print("Kiểm tra thất bại", file=sys.stderr)
        return 7

    print("OK")
    return 0
```

Tệp `src/status_check/__main__.py`:

```python
from .cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

Sau khi cài lại, gọi `status-check --fail` và `python -m status_check --fail`, mỗi lần theo ngay bằng `echo $?`: đều nhận `7`. Không gọi `main` ở cấp module nên import không thực thi nghiệp vụ. `return 7` bảo toàn hợp đồng lỗi ứng dụng; trả chuỗi `"Kiểm tra thất bại"` rồi đưa vào `SystemExit` sẽ cho mã `1`, không phải `7` đã yêu cầu.

### Bài 4

Script dưới đây dành cho shell POSIX; `python` là interpreter dùng để tạo môi trường tạm. Nó không build lại wheel và không cần tải phụ thuộc vì dữ kiện đã xác định đây là gói không có phụ thuộc runtime.

```bash
#!/bin/sh
set -eu

wheel="$(pwd)/dist/loichao_cli-0.1.0-py3-none-any.whl"
test -f "$wheel"
work="$(mktemp -d)"
trap 'rm -rf "$work"' 0
unset PYTHONPATH PYTHONHOME
export PYTHONIOENCODING=utf-8

python -m venv "$work/env"
"$work/env/bin/python" -m pip install --no-index --no-deps "$wheel"
cd "$work"
printf 'Xin chào, Linh!\nXin chào, Linh!\n' > expected

run_cli() {
    if [ "$mode" = console ]; then
        "$work/env/bin/loichao" "$@"
    else
        "$work/env/bin/python" -m loichao_cli "$@"
    fi
}

for mode in console module; do
    run_cli --name Linh --repeat 2 > out 2> err
    cmp expected out
    test ! -s err

    run_cli --help > out 2> err
    test -s out
    grep -q -- '--name' out
    test ! -s err

    if run_cli --name Linh --repeat 0 > out 2> err; then
        code=0
    else
        code=$?
    fi
    test "$code" -eq 2
    test ! -s out
    test -s err

    if run_cli --name '   ' > out 2> err; then
        code=0
    else
        code=$?
    fi
    test "$code" -eq 2
    test ! -s out
    test -s err
done

printf 'PASS: console và python -m\n'
```

`set -e` làm script dừng nếu một lệnh vốn phải thành công trả mã khác `0` hoặc một phép so sánh thất bại; hai lỗi dự kiến được đặt trong `if` để thu mã `2` mà không làm script dừng sớm. Đường dẫn tuyệt đối chọn đúng môi trường thay vì lệnh cũ trên `PATH`; xóa biến đường dẫn import và đổi thư mục loại bỏ việc dựa vào cây nguồn. `cmp` kiểm tra cả ký tự xuống dòng cuối. UTF-8 thống nhất cách mã hóa đầu ra của Python với dữ liệu mong đợi trong script lưu UTF-8.

</details>

## Câu hỏi tự kiểm tra

1. Với distribution tên `loichao-cli`, vì sao không suy ra rằng `python -m loichao-cli` là cách chạy đúng?
2. Khai báo `loichao = "loichao_cli.cli:main()"` sai ở đâu? Có nên thay bằng đường dẫn `src/loichao_cli/cli.py` không?
3. Vì sao một entry point dùng chữ ký `main(argv)` không có mặc định có thể chạy trong kiểm thử nhưng lỗi khi người dùng gõ lệnh console?
4. Nếu chỉ định nghĩa `main` trong `cli.py`, không gọi nó ở cấp module, thì `python -m loichao_cli.cli` làm gì? `-m` có tự tìm hàm tên `main` không?
5. Vì sao `main` trả `"Đã hoàn tất"` không tương đương với in dòng đó rồi trả `0` khi đi qua `SystemExit`?
6. Vì sao `python -m loichao_cli` có thể chạy đúng trong khi `loichao` dùng mã cũ? Cần kiểm tra hai điều kiện độc lập nào?
7. Kiểm thử hàm `main` đã đạt và editable install hoạt động có đủ bằng chứng để phát hành wheel không? Vì sao phải thử từ thư mục ngoài cây nguồn?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. Tên distribution dành cho cài đặt và metadata, không xác định trực tiếp tên import. Trong dự án này package là `loichao_cli`, nên lệnh được hỗ trợ là `python -m loichao_cli`; hãy tra cấu trúc package thay vì đoán bằng tên dự án.
2. Đích entry point cần tham chiếu đối tượng `module:callable`, không phải biểu thức gọi hoặc đường dẫn tệp. Viết `loichao_cli.cli:main`; bộ cài tạo trình khởi chạy sẽ import và gọi hàm đó.
3. Kiểm thử có thể đã truyền danh sách vào `main(["--name", "Linh"])`, còn trình khởi chạy gọi `main()` không đối số. Dùng `main(argv=None)` để cả hai hợp lệ và để `argparse` đọc đối số tiến trình khi không có danh sách riêng.
4. Python thực thi mã cấp module của `cli.py`, tức tạo các định nghĩa hàm rồi kết thúc; lời chào không chạy. `-m` không tự gọi `main`; chính `__main__.py` của package phải gọi nó trong giao diện được hỗ trợ.
5. `SystemExit` nhận chuỗi sẽ ghi chuỗi lên `stderr` và kết thúc với mã `1`. In dữ liệu lên `stdout` rồi trả `0` mới biểu thị thành công đúng cho người dùng và pipeline.
6. Interpreter của lệnh `python` có thể thấy đúng package, trong khi shell tìm thấy launcher từ môi trường khác. Kiểm tra interpreter/import package và kiểm tra vị trí lệnh trên `PATH` riêng biệt; dùng đường dẫn đầy đủ tới launcher trong môi trường đúng để xác nhận.
7. Chưa đủ: kiểm thử hàm không kiểm tra launcher, còn editable install có thể che lỗi đóng gói tệp hoặc metadata. Cài wheel vào môi trường sạch và chạy ngoài cây nguồn giúp phát hiện các phụ thuộc vô tình vào repository hoặc `PYTHONPATH`.

</details>

## Checklist trước khi xuất bản

- [ ] Tên distribution, tên import package và tên lệnh được ghi rõ; lệnh sau `-m` dùng đúng tên import.
- [ ] `[project.scripts]` trỏ tới callable tồn tại bằng cú pháp `module:callable`, không chứa dấu gọi hàm hay đường dẫn tệp.
- [ ] Entry point có thể được gọi không đối số; kiểm thử vẫn truyền được danh sách `argv` không chứa tên chương trình.
- [ ] `__main__.py` gọi cùng `main` qua `SystemExit`; import package và các module điểm vào không in hay đọc tham số.
- [ ] Hai cách chạy cùng tạo đầu ra mong đợi và mã `0` với tên chứa khoảng trắng được đặt trong dấu nháy.
- [ ] `--help` ở cả hai đường có mã `0`, có nội dung trên `stdout` và không ghi lỗi lên `stderr`.
- [ ] Thiếu tên, tên trắng, số lần lặp bằng `0` và giá trị không phải số đều bị chặn trước khi in lời chào; mã thoát là `2`.
- [ ] Dữ liệu nghiệp vụ chỉ đi qua `stdout`; lỗi đi qua `stderr`; không trả chuỗi làm thông báo thành công.
- [ ] Sau khi đổi tên lệnh hoặc đích entry point, đã cài lại metadata và xác nhận không gọi nhầm launcher cũ trên `PATH`.
- [ ] Wheel được cài trong môi trường mới, thử console lẫn `python -m` ngoài cây nguồn và không dựa vào `PYTHONPATH`.
- [ ] Kiểm thử đầu ra tiếng Việt thống nhất UTF-8; kiểm tra cả nội dung, luồng đầu ra và mã thoát của tiến trình con.

## Ghi nhớ

Đặt giao diện tham số và mã thoát trong một hàm `main` có thể kiểm thử; để `[project.scripts]` cung cấp lệnh tiện dùng và `__main__.py` cung cấp đường chạy bằng interpreter. Cả hai phải được kiểm tra sau khi cài đặt, đặc biệt trên bản đóng gói dùng để phát hành.

## Tài liệu tham khảo

- [PyPA — Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/): Tra cơ chế entry point, nhóm `console_scripts` và hợp đồng callable mà trình khởi chạy gọi.
- [PyPA — Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): Tra cách khai báo metadata dự án, phụ thuộc và `[project.scripts]`.
- [Python — `__main__`: Top-level code environment](https://docs.python.org/3/library/__main__.html): Tra vai trò của `__main__.py`, khối bảo vệ tên module và cách tổ chức điểm vào package.
- [Python — Command line and environment](https://docs.python.org/3/using/cmdline.html): Tra tùy chọn `-m`, cơ chế chọn module và ảnh hưởng của môi trường, đường tìm kiếm import.
- [Python — `argparse`](https://docs.python.org/3/library/argparse.html): Tra `parse_args`, chuyển kiểu tham số, trợ giúp và cách bộ phân tích kết thúc khi gặp lỗi.
