# So sánh cấu trúc `src` với cấu trúc package đặt trực tiếp ở thư mục gốc

> **Trọng tâm bài học:** So sánh flat layout và src layout qua cách Python tìm package, không chỉ qua hình dáng cây thư mục. **Nguyên tắc cốt lõi:** Giữ tên import ổn định, cấu hình đóng gói khớp vị trí mã nguồn và kiểm chứng wheel đã cài trong môi trường sạch, ngoài checkout.

## Mục tiêu học tập

- Phân biệt thư mục repository, tên bản phân phối và tên package import trong cùng một dự án.
- Giải thích vì sao import từ checkout có thể che lỗi đóng gói và xác định package thực sự được nạp.
- Cấu hình setuptools cho flat layout và src layout mà không đổi API import hoặc entry point.
- Thực hiện quy trình cài editable để phát triển và kiểm tra wheel trong môi trường sạch để phát hành.
- Lựa chọn layout phù hợp với vòng đời ứng dụng, đồng thời sửa các lỗi đường dẫn khi chuyển cấu trúc.

Một ứng dụng Python có thể chạy ổn khi mở terminal trong repository nhưng lại báo `ModuleNotFoundError` sau khi cài đặt trên máy khác. Nguyên nhân đôi khi không nằm ở câu lệnh `import`, mà ở chỗ môi trường phát triển đang cho Python nhìn thấy những tệp không thuộc bản phân phối ứng dụng.

Bài học này so sánh hai cách đặt mã nguồn phổ biến: **flat layout**, với package nằm ngay ở thư mục gốc dự án, và **src layout**, với package nằm dưới thư mục `src/`. Mục tiêu là chọn một cấu trúc phù hợp và hiểu cách kiểm chứng ứng dụng đã được cài đặt đúng, không chỉ chạy được từ checkout.

Các ví dụ dùng package thông thường có `__init__.py`, Python từ 3.10 và backend đóng gói setuptools. Nguyên tắc về ranh giới mã nguồn vẫn hữu ích khi xây dựng công cụ dòng lệnh, dịch vụ web WSGI/ASGI hoặc tiến trình chạy tác vụ nền; cú pháp cấu hình cụ thể có thể khác với backend khác.

## 1. Phân biệt ba tên trước khi nhìn cây thư mục

Một dự án có thể đồng thời mang ba tên:

- **Thư mục repository:** ví dụ `taskdesk-project/`, là nơi chứa mã nguồn, kiểm thử và cấu hình phát triển.
- **Tên bản phân phối:** ví dụ `taskdesk-demo`, xuất hiện trong metadata đóng gói và lệnh `pip install`.
- **Tên package import:** ví dụ `taskdesk`, xuất hiện trong `import taskdesk`.

Ba tên này không bắt buộc giống nhau. Dấu gạch ngang trong `taskdesk-demo` hợp lệ với tên bản phân phối nhưng không dùng làm tên package trong câu lệnh `import` thông thường.

Trong bài, `taskdesk` là ứng dụng quản lý công việc nhỏ. Bản phân phối `taskdesk-demo` cung cấp package `taskdesk` và lệnh CLI tên `taskdesk`. Thư mục `src` chỉ là nơi chứa mã nguồn, không phải tên ứng dụng và không phải tiền tố cần thêm vào câu lệnh import.

## 2. Hai cấu trúc đặt cạnh nhau

### Package nằm trực tiếp ở thư mục gốc: flat layout

```text
taskdesk-project/
├── pyproject.toml
├── README.md
├── taskdesk/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   └── services.py
└── tests/
    └── test_services.py
```

`taskdesk/` nằm cùng cấp với `pyproject.toml` và `tests/`. Đây vẫn là một package Python đầy đủ, không phải một tập script thiếu tổ chức.

### Package nằm dưới `src/`: src layout

```text
taskdesk-project/
├── pyproject.toml
├── README.md
├── src/
│   └── taskdesk/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       └── services.py
└── tests/
    └── test_services.py
```

Package import vẫn là `taskdesk`. Thay đổi chính là thư mục gốc repository không còn trực tiếp chứa package đó.

Trong ví dụ này:

- Giữ `__init__.py` trong `taskdesk/` để biểu thị package thông thường.
- Không thêm `src/__init__.py` chỉ để “làm cho import chạy”.
- Không đổi `import taskdesk` thành `import src.taskdesk`.
- Không đặt toàn bộ repository thành một package bằng cách tùy tiện thêm `__init__.py` ở thư mục gốc.

Python còn hỗ trợ namespace package, nhưng đó là một lựa chọn đóng gói khác. Không nên dùng việc thiếu `__init__.py` như một mẹo sửa lỗi layout nếu dự án chưa chủ động thiết kế namespace package.

## 3. Khác biệt cốt lõi nằm ở đường dẫn import

Khi gặp `import taskdesk`, Python không tìm toàn bộ ổ đĩa. Bộ máy import sử dụng các vị trí tìm kiếm của môi trường, trong đó có `sys.path`, để xác định module hoặc package cần nạp.

Trong cách chạy thông thường, không bật các tùy chọn thay đổi cơ chế đường dẫn:

- Với `python -c '...'`, phiên tương tác hoặc `python -m ...`, thư mục làm việc hiện tại có thể tham gia đường dẫn tìm kiếm ban đầu.
- Với `python path/to/script.py`, vị trí thư mục chứa script là điểm quan trọng; không nên suy ra rằng thư mục làm việc hiện tại luôn là vị trí đầu tiên.
- Các package đã cài trong môi trường, cấu hình `PYTHONPATH`, tệp `.pth` hoặc cơ chế import của editable install cũng có thể ảnh hưởng kết quả.

Vì vậy, câu “Python luôn tìm từ thư mục gốc dự án” là không chính xác. Python không tự biết đâu là gốc repository.

### Tại sao flat layout dễ chạy ngay từ checkout?

Đứng ở `taskdesk-project/` với flat layout, lệnh sau thường tìm được package ngay cả khi chưa cài dự án:

```bash
python -c "import taskdesk; print(taskdesk.__file__)"
```

Thư mục hiện tại chứa `taskdesk/`, nên package có thể được tìm thấy qua đường dẫn import của tiến trình.

Điều này tiện cho thử nghiệm, nhưng cũng có thể che lỗi: cấu hình đóng gói không đưa `taskdesk` vào wheel mà kiểm thử vẫn xanh, bởi kiểm thử đang dùng mã nguồn trong checkout.

### Tại sao src layout thường cần cài dự án trước?

Ở gốc repository dùng src layout, `taskdesk/` không nằm ngay dưới thư mục hiện tại. Nếu chưa cài dự án và không có cấu hình đường dẫn bổ sung, lệnh import trên thường thất bại.

```text
Thư mục hiện tại: taskdesk-project/
Package thực tế: taskdesk-project/src/taskdesk/
```

Python không tự động thêm `src/` vào `sys.path`. Người phát triển thường cài dự án theo chế độ editable:

```bash
python -m pip install -e .
```

Backend đóng gói cung cấp cơ chế để môi trường import được package từ checkout. Cơ chế đó không nhất thiết chỉ là thêm một thư mục vào `sys.path`; không nên viết mã phụ thuộc vào chi tiết triển khai của editable install.

**Lợi ích chính của src layout là tách mã nguồn dùng để phân phối khỏi gốc repository và thúc đẩy việc kiểm thử thông qua môi trường đã cài đặt.** Nó không thay đổi ngôn ngữ Python, không làm import tương đối trở thành import tuyệt đối, và không tự sửa cấu hình build sai.

Sơ đồ sau mô tả hai ranh giới cần kiểm tra. Nhánh chạy từ checkout thuận tiện cho phát triển, nhưng chỉ nhánh cài wheel ngoài checkout kiểm tra trực tiếp sản phẩm phân phối:

```mermaid
flowchart TD
    A["Checkout chứa pyproject.toml"] --> B{"Vị trí package?"}
    B -->|Flat layout| C["taskdesk ở gốc repository"]
    B -->|Src layout| D["taskdesk dưới src"]
    C --> E["Có thể import từ checkout khi chưa cài"]
    C --> F["Cài editable vào môi trường phát triển"]
    D --> F
    F --> G["Chạy kiểm thử mã nguồn"]
    E --> H["Build wheel với discovery đúng"]
    G --> H
    H --> I["Cài wheel vào môi trường sạch"]
    I --> J["Rời checkout, thử import và CLI"]
```

## 4. Sản phẩm mẫu: cùng một CLI, hai cách bố trí

**Bối cảnh và đầu vào:** Nhóm phát triển CLI nội bộ `taskdesk`, bản phân phối `taskdesk-demo` phiên bản `0.1.0`, trên Python từ 3.10. Dữ liệu cố định của ca minh họa là ba trạng thái `pending`, `done`, `pending`; đầu ra yêu cầu của cả lệnh `taskdesk` và `python -m taskdesk` là `Số công việc đang chờ: 2`, với mã thoát `0`.

**Sản phẩm cần bàn giao:** Một repository theo một trong hai cây ở mục 2, chứa toàn bộ các tệp mã dưới đây, `pyproject.toml` ở mục 5 và wheel đã qua quy trình mục 7. Để hoàn thiện tệp được khai báo trong metadata, tạo `README.md` ở gốc với nội dung sau:

```markdown
# Taskdesk Demo

CLI minh họa đếm công việc có trạng thái pending.
Yêu cầu Python từ 3.10. Sau khi cài đặt, chạy `taskdesk` hoặc `python -m taskdesk`.
```

Đặt các tệp dưới `taskdesk/` đối với flat layout hoặc dưới `src/taskdesk/` đối với src layout. Nội dung mã không cần thay đổi chỉ vì đổi layout.

### `services.py`: logic có thể kiểm thử độc lập

```python
from collections.abc import Iterable


def count_pending(statuses: Iterable[str]) -> int:
    """Đếm công việc có trạng thái pending."""
    return sum(status == "pending" for status in statuses)
```

### `cli.py`: điểm vào của công cụ dòng lệnh

```python
from .services import count_pending


def main() -> int:
    statuses = ["pending", "done", "pending"]
    print(f"Số công việc đang chờ: {count_pending(statuses)}")
    return 0
```

### `__main__.py`: hỗ trợ chạy bằng `python -m`

```python
from .cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

`__init__.py` có thể để rỗng ở ví dụ này. Không cần đưa thao tác kết nối cơ sở dữ liệu hoặc khởi chạy máy chủ vào `__init__.py` chỉ để package “hoạt động”.

### `tests/test_services.py`

```python
from taskdesk.services import count_pending


def test_count_pending() -> None:
    assert count_pending(["pending", "done", "pending"]) == 2


def test_empty_input() -> None:
    assert count_pending([]) == 0
```

Kiểm thử dùng `from taskdesk.services import ...`, không dùng `from src.taskdesk.services import ...`. Cách import này giữ nguyên khi phát triển, khi cài wheel và khi đổi layout.

Sau khi cài đặt đúng, cả hai cấu trúc đều hỗ trợ:

```bash
python -m taskdesk
```

Với cấu hình entry point ở phần tiếp theo, cả hai đều có thể cung cấp lệnh:

```bash
taskdesk
```

Không lấy `python src/taskdesk/cli.py` làm cách khởi chạy chuẩn. Chạy một tệp trực tiếp không tương đương với chạy package, và import tương đối như `from .services import ...` cần ngữ cảnh package phù hợp. Đổi sang flat layout rồi chạy `python taskdesk/cli.py` cũng không giải quyết bản chất vấn đề này.

### Phân tích thiết kế và trường hợp biên của sản phẩm mẫu

1. **Tách logic khỏi CLI:** `count_pending` nhận một iterable thay vì tự đọc terminal hay in kết quả, nên kiểm thử nghiệp vụ không cần khởi chạy tiến trình con. CLI chỉ chuẩn bị dữ liệu và trình bày kết quả.
2. **Giữ một hàm điểm vào:** Cả `__main__.py` và entry point đều gọi `cli.main`; hai cách chạy không phát triển thành hai phiên bản nghiệp vụ khác nhau. Hàm trả `int` giúp chuyển kết quả thành mã thoát rõ ràng.
3. **Giữ tên package độc lập với layout:** `taskdesk.services` vẫn là đích import khi di chuyển thư mục. Thư mục chứa nguồn thuộc cấu hình build, không trở thành một phần API của ứng dụng.
4. **Kiểm tra cả mã lẫn sản phẩm build:** Hai unit test xác nhận quy tắc đếm, còn smoke test wheel ở mục 7 phát hiện thiếu package hoặc entry point. Một loại kiểm tra không thay thế loại còn lại.

**Nhánh biên:** Với iterable rỗng, `sum` trả `0` và test `test_empty_input` xác nhận kết quả này; không cần truy cập phần tử đầu tiên. Chuỗi không bằng chính xác `"pending"`, kể cả `"Pending"` hoặc `"unknown"`, không được đếm theo hợp đồng của ví dụ. Nếu ứng dụng thật phải từ chối trạng thái lạ hoặc chuẩn hóa chữ hoa/thường, hãy bổ sung quy tắc kiểm tra dữ liệu và test tương ứng, không âm thầm thay đổi hợp đồng đếm.

## 5. Cấu hình đóng gói cần khớp với nơi đặt package

`pyproject.toml` mô tả cách build và metadata của dự án. Một cây thư mục đúng không đủ nếu backend tìm package sai chỗ.

### Cấu hình hoàn chỉnh cho ví dụ src layout

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "taskdesk-demo"
version = "0.1.0"
description = "Ung dung CLI minh hoa cau truc du an Python"
readme = "README.md"
requires-python = ">=3.10"
dependencies = []

[project.optional-dependencies]
dev = ["pytest", "build"]

[project.scripts]
taskdesk = "taskdesk.cli:main"

[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
include = ["taskdesk", "taskdesk.*"]
namespaces = false
```

Ý nghĩa các phần liên quan trực tiếp đến layout:

- `package-dir` ánh xạ vị trí package về thư mục nguồn `src`.
- `where = ["src"]` yêu cầu tìm package dưới `src/`.
- `include` giới hạn vào `taskdesk` và các subpackage của nó.
- `namespaces = false` phù hợp với ví dụ dùng package thông thường có `__init__.py`.
- Entry point trỏ vào `taskdesk.cli:main`, không có tiền tố `src`.

`dev` là một nhóm phụ thuộc tùy chọn phục vụ ví dụ. Nó không phải thư mục bắt buộc, không tự được cài khi chỉ chạy `pip install .`, và không thay thế việc quản lý phiên bản phụ thuộc phù hợp trong dự án thực tế.

### Chuyển cấu hình trên sang flat layout

Giữ nguyên các phần `[build-system]`, `[project]`, nhóm phụ thuộc và entry point. **Thay toàn bộ hai bảng cấu hình setuptools ở cuối** bằng:

```toml
[tool.setuptools.packages.find]
where = ["."]
include = ["taskdesk", "taskdesk.*"]
namespaces = false
```

Không giữ lại `package-dir = {"" = "src"}` khi package đã chuyển ra gốc. Cũng không chép thêm một bảng cùng tên vào cuối tệp vì TOML không cho khai báo trùng bảng như vậy.

Cấu hình discovery tường minh giúp tránh phụ thuộc hoàn toàn vào suy đoán tự động của backend, nhất là khi repository có nhiều thư mục cấp cao. Trong ví dụ, `tests/` không được chọn làm package phân phối vì không khớp `include`.

Giới hạn package discovery không có nghĩa mọi tệp trong bản phân phối đã được quyết định. Dữ liệu package, tệp đi kèm và nội dung source distribution còn chịu các quy tắc đóng gói tương ứng. Chẳng hạn, nếu ứng dụng có template HTML hoặc tệp SQL trong package, vẫn phải cấu hình và kiểm tra chúng có mặt trong sản phẩm build.

> Src layout và flat layout không thuộc riêng setuptools. Khi đổi sang backend khác, giữ nguyên quyết định về cấu trúc, nhưng phải dùng quy tắc discovery và cấu hình của backend đó.

## 6. Quy trình phát triển giống nhau nhiều hơn khác nhau

Các lệnh dưới đây minh họa shell POSIX. Thực hiện từ thư mục chứa `pyproject.toml`, trong một môi trường Python phù hợp:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest
python -m taskdesk
```

Với cả hai layout, nên cài dự án vào môi trường phát triển thay vì trông chờ import tình cờ từ thư mục hiện tại. Dùng `python -m pip` giúp lệnh cài đặt đi cùng interpreter đang chạy các lệnh Python tiếp theo.

### Editable install cung cấp điều gì?

Editable install cho phép sửa mã nguồn trong checkout và thường thấy thay đổi ở lần chạy tiếp theo mà không phải tạo wheel rồi cài lại sau mỗi sửa đổi mã Python.

Nhưng nó không hứa mọi thay đổi đều có hiệu lực tức thì:

- Khi đổi entry point hoặc metadata, nên cài lại.
- Khi thay đổi cấu hình discovery hoặc cấu trúc package, nên cài lại và kiểm tra.
- Extension biên dịch hoặc tệp cần bước build riêng có thể đòi hỏi thao tác bổ sung.
- Ứng dụng đang chạy lâu dài vẫn có thể cần khởi động lại để nạp mã mới.

Quan trọng hơn, editable install không phải bằng chứng rằng wheel sẽ chứa đúng các tệp. Môi trường phát triển có thể nhìn thấy những thứ không tồn tại trong sản phẩm phát hành.

### Không sửa đường dẫn import để né cài đặt

Những cách sau có thể làm import chạy tạm thời nhưng dễ tạo khác biệt giữa các môi trường:

```python
# Không dùng như giải pháp mặc định trong mã ứng dụng hoặc tests.
import sys

sys.path.insert(0, "src")
```

Đường dẫn tương đối `"src"` còn phụ thuộc thư mục làm việc của tiến trình. Một entry point CLI được gọi từ thư mục khác có thể không tìm đúng vị trí.

Tương tự, cấu hình IDE tự thêm `src/` vào đường dẫn import có thể thuận tiện cho phân tích mã, nhưng không nên là điều kiện duy nhất để ứng dụng hoạt động. Nếu chỉ máy của một thành viên chạy được nhờ IDE, quy trình cài đặt của dự án vẫn chưa đủ rõ.

`PYTHONPATH=src` là một công cụ chẩn đoán hữu ích trong tình huống có chủ đích, không phải lựa chọn mặc định thay cho cấu hình đóng gói đúng.

## 7. Kiểm thử đang kiểm tra bản nào?

Đây là câu hỏi quan trọng hơn việc cây thư mục trông “chuẩn” hay không.

### Kiểm thử từ checkout

Sau `pip install -e ".[dev]"`, chạy `python -m pytest` chủ yếu kiểm tra mã nguồn đang phát triển. Điều này thích hợp cho vòng lặp sửa mã nhanh.

Với flat layout, nếu bỏ qua bước cài đặt, `python -m pytest` từ gốc repository vẫn có thể import package ở gốc. Khi đó:

1. Hàm được kiểm thử chạy đúng.
2. Kiểm thử báo thành công.
3. Cấu hình build vẫn có thể sai hoặc không bao gồm package.

Src layout giảm loại thành công giả này khi không có cấu hình bổ sung đưa `src` vào đường dẫn. Tuy nhiên, nó không loại bỏ mọi khả năng: IDE, `PYTHONPATH`, tệp cấu hình kiểm thử hoặc một bản cài cũ đều có thể làm kết quả khác với dự đoán.

Cách pytest nạp module kiểm thử cũng ảnh hưởng đường dẫn import. `pytest` và `python -m pytest` không nhất thiết tạo cùng ngữ cảnh đường dẫn; chế độ import của pytest cũng cần được hiểu khi dự án có cấu trúc phức tạp. Không dùng việc đổi câu lệnh gọi pytest như một cách che lỗi thiếu bước cài đặt.

Có thể chẩn đoán nhanh package đang được lấy từ đâu:

```bash
python -c "import sys, taskdesk; print(sys.executable); print(taskdesk.__file__)"
```

Với package thông thường trong ví dụ, `__file__` cho thấy tệp được nạp. Kết quả trỏ vào checkout sau editable install là bình thường. Kết quả trỏ vào một môi trường hoặc checkout không mong muốn là dấu hiệu cần kiểm tra interpreter, virtual environment và đường dẫn import.

### Kiểm tra wheel trong môi trường sạch

Một bước phát hành nên kiểm tra sản phẩm thực sự sẽ được cài đặt. Trình tự tối thiểu:

1. Build wheel.
2. Tạo virtual environment mới.
3. Cài wheel đó, không cài dự án ở chế độ editable.
4. Chạy từ một thư mục không phải checkout.
5. Thử import và entry point của ứng dụng.

Ví dụ tiếp nối môi trường phát triển đã cài nhóm `dev`:

```bash
# Chạy tại gốc repository.
python -m build

PROJECT_ROOT="$PWD"
CHECK_DIR="$(mktemp -d)"
python -m venv "$CHECK_DIR/venv"

# Tên này ứng với metadata và wheel pure-Python của ví dụ.
"$CHECK_DIR/venv/bin/python" -m pip install \
  "$PROJECT_ROOT/dist/taskdesk_demo-0.1.0-py3-none-any.whl"

# Rời checkout để tránh import nhầm mã nguồn ở gốc repository.
cd "$CHECK_DIR"
"$CHECK_DIR/venv/bin/python" -c \
  "import taskdesk; print(taskdesk.__file__)"
"$CHECK_DIR/venv/bin/python" -m taskdesk
"$CHECK_DIR/venv/bin/taskdesk"
```

Với dự án thật, dùng đúng tên wheel vừa build, không sao chép nguyên tên tệp của ví dụ. Việc thư mục `dist/` còn wheel cũ cũng có thể gây nhầm, nên quy trình CI cần chọn đúng sản phẩm của lần build hiện tại.

Hai lệnh chạy ứng dụng cuối cùng dự kiến in:

```text
Số công việc đang chờ: 2
```

Đây là smoke test, chưa thay thế toàn bộ bộ kiểm thử. Khi cần chạy bộ kiểm thử với wheel, cài thêm công cụ kiểm thử vào môi trường sạch, vẫn không cài editable, và bảo đảm trình chạy kiểm thử không vô tình đưa checkout của package lên trước bản đã cài.

Kiểm tra wheel đặc biệt quan trọng với dịch vụ web có template, ứng dụng có migration cơ sở dữ liệu hoặc tác vụ nền cần tệp cấu hình mẫu. Một lệnh import thành công chưa chứng minh các tài nguyên đó đã được đóng gói đủ.

### Nghiệm thu đầu-cuối sản phẩm mẫu

Tạo đủ tệp ở mục 4 và cấu hình tương ứng ở mục 5, chạy chuỗi lệnh phát triển mục 6, sau đó chuỗi build và cài wheel mục 7. Unit test phải cho hai test đạt; trong môi trường mới, `taskdesk.__file__` phải trỏ vào package đã cài dưới môi trường đó, không phải checkout. Cả hai lệnh CLI phải in kết quả `2` như trên và thoát thành công. Nếu unit test đạt nhưng import wheel thất bại, quay lại kiểm tra discovery và nội dung wheel, không thêm checkout vào đường dẫn môi trường nghiệm thu.

## 8. So sánh theo quyết định kỹ thuật

| Tiêu chí | Flat layout | Src layout |
|---|---|---|
| Import khi đứng ở gốc checkout | Thường có thể chạy ngay mà chưa cài | Thường cần cài hoặc cấu hình đường dẫn riêng |
| Ranh giới giữa mã ứng dụng và tệp phát triển | Cần kỷ luật tổ chức vì cùng ở gốc | Thể hiện rõ qua thư mục `src/` |
| Nguy cơ kiểm thử vô tình dùng checkout thay vì bản cài | Dễ gặp hơn khi chạy từ gốc | Giảm với quy trình cài đặt chuẩn |
| Công việc khởi tạo | Ít tầng thư mục, trực quan | Thêm một tầng và cần giải thích bước cài đặt |
| Cấu hình đóng gói | Tìm đúng package tại gốc | Tìm đúng package dưới `src/` |
| Khả năng tạo CLI, wheel, dịch vụ web | Hỗ trợ đầy đủ | Hỗ trợ đầy đủ |
| Kiểm tra sản phẩm phát hành | Vẫn cần | Vẫn cần |
| Hiệu năng logic ứng dụng | Không có lợi thế mặc định do layout | Không có lợi thế mặc định do layout |

Src layout không phải một biện pháp bảo mật và không cách ly tiến trình. Nếu đặt `json.py` ở gốc repository rồi chạy Python tại đó, tệp ấy vẫn có thể che module chuẩn cùng tên tùy ngữ cảnh import. Việc package ứng dụng nằm dưới `src/` không làm mọi tệp ở gốc biến mất khỏi đường dẫn tìm kiếm của tiến trình.

Cả hai layout cũng không quyết định cách chia lớp nghiệp vụ, chọn framework, sử dụng cơ sở dữ liệu hay quản lý bí mật. Chúng trả lời câu hỏi **package được đặt ở đâu và được tìm thấy bằng cách nào**, không trả lời mọi câu hỏi kiến trúc ứng dụng.

## 9. Nên chọn cấu trúc nào cho ứng dụng Python?

### Ưu tiên src layout khi vòng đời cài đặt là một phần quan trọng

Đây là lựa chọn hợp lý khi:

- Phát hành CLI để người dùng gọi từ bất kỳ thư mục nào.
- Xây wheel để triển khai web service hoặc worker nền.
- Dự án có nhiều công cụ, tài liệu và kiểm thử ở gốc repository.
- Nhóm muốn phát hiện sớm lỗi cấu hình package và tránh thói quen sửa `sys.path`.
- CI có thể cài dự án trước khi chạy kiểm thử.

Ví dụ một dịch vụ được khởi chạy qua ASGI sẽ vẫn dùng đích import như `taskdesk.web:app`, dù tệp nằm tại `taskdesk/web.py` hay `src/taskdesk/web.py`. Trong cấu hình triển khai đúng, package đã được cài vào môi trường; không cần đổi đích thành `src.taskdesk.web:app`.

Tương tự, một worker nền nên import logic từ `taskdesk.services`, không phụ thuộc việc tiến trình được khởi chạy ở đúng thư mục repository. Layout không thay thế quản lý phụ thuộc, cấu hình kết nối hoặc quy trình khởi động các dịch vụ này.

### Flat layout vẫn hợp lý trong phạm vi phù hợp

Có thể chọn flat layout khi:

- Ứng dụng nhỏ, một package, ít tệp hỗ trợ ở gốc.
- Dự án hiện có đã tổ chức rõ và quy trình build, cài đặt, kiểm thử wheel đáng tin cậy.
- Muốn giảm mức độ gián tiếp cho một ví dụ học tập ngắn, đồng thời nói rõ giới hạn của việc chạy từ checkout.
- Chi phí chuyển cấu trúc lớn hơn lợi ích hiện tại.

Flat layout không đồng nghĩa với “không đóng gói được”. Với discovery đúng, entry point đúng và kiểm thử bản cài, nó có thể phục vụ ứng dụng thực tế tốt.

Đối với một dự án mới sẽ được cài đặt hoặc phát hành thường xuyên, **src layout thường là điểm bắt đầu tốt**. Lý do là ranh giới rõ và quy trình phát triển gần với cách người dùng nhận ứng dụng hơn, không phải vì package chạy nhanh hơn.

### Còn một script duy nhất thì sao?

Một tệp như `report.py` chưa nhất thiết cần thư mục package hoặc `src/`. Không nên thêm tầng cấu trúc chỉ để có hình thức giống một dự án lớn. Khi script phát triển thành nhiều module, có kiểm thử, phụ thuộc và cách phát hành rõ ràng, hãy xem xét đóng gói rồi chọn layout.

Bài so sánh này tập trung vào **package**. Đóng gói một module đơn lẻ là trường hợp khác với discovery package trong các cấu hình minh họa.

## 10. Chuyển từ flat sang src mà không đổi API import

Giả sử `taskdesk/` đang nằm ở gốc repository. Một lần chuyển cấu trúc nên bao gồm:

1. Di chuyển toàn bộ package sang `src/taskdesk/`, giữ nguyên tên package và cấu trúc bên trong.
2. Cập nhật cấu hình backend để package discovery dùng `src/`.
3. Giữ nguyên các câu lệnh import như `from taskdesk.services import ...`.
4. Giữ entry point `taskdesk.cli:main`, không thêm tiền tố `src`.
5. Cập nhật đường dẫn nguồn trong công cụ định dạng, phân tích tĩnh, coverage và cấu hình IDE nếu chúng chỉ rõ vị trí thư mục.
6. Cập nhật quy trình phát triển và CI để cài dự án trước khi kiểm thử.
7. Cài lại vào môi trường phát triển, hoặc tạo môi trường mới để tránh ảnh hưởng từ cấu hình cũ.
8. Build và kiểm tra wheel trong môi trường sạch, ở ngoài checkout.

Chỉ di chuyển thư mục mà không sửa cấu hình đóng gói là một thay đổi chưa hoàn tất. Ngược lại, nếu phải sửa hàng loạt import thành `src.taskdesk`, rất có thể dự án đang biến tên thư mục chứa nguồn thành một phần API ngoài ý muốn.

### Đường dẫn dữ liệu là một điểm dễ hỏng khi chuyển

Mã sau phụ thuộc vào thư mục làm việc hiện tại, không phải vị trí package:

```python
from pathlib import Path

schema = Path("taskdesk/data/schema.sql").read_text(encoding="utf-8")
```

Nó có thể chạy ở gốc checkout theo flat layout rồi hỏng sau khi chuyển sang `src`, cài wheel hoặc chạy CLI từ nơi khác.

Nếu `schema.sql` là tài nguyên đi kèm package, nên truy cập theo package:

```python
from importlib.resources import files

schema = (
    files("taskdesk")
    .joinpath("data").joinpath("schema.sql")
    .read_text(encoding="utf-8")
)
```

Đoạn này vẫn yêu cầu tài nguyên đã được đưa vào bản phân phối. `importlib.resources` giúp tìm tài nguyên theo package, không tự thêm tệp bị thiếu vào wheel.

Không áp dụng cách trên cho mọi dữ liệu: cơ sở dữ liệu đang thay đổi, log và tệp người dùng tải lên nên ở vị trí lưu trữ runtime có chủ đích, không mặc nhiên ghi vào thư mục package đã cài.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `ModuleNotFoundError: No module named 'taskdesk'` sau chuyển sang `src/` | Chưa cài vào đúng interpreter hoặc discovery còn tìm ở gốc; Python không tự tìm xuống `src/`. | In `sys.executable`, cập nhật `package-dir` và `where` như mục 5, rồi dùng chính interpreter đó chạy `python -m pip install -e ".[dev]"`. Giữ import `taskdesk`, không đổi thành `src.taskdesk`. |
| Chạy được ở IDE, hỏng ở terminal | IDE thêm đường dẫn nguồn hoặc dùng virtual environment khác; kết quả thành công không chứng minh dự án đã cài đúng. | So sánh `sys.executable` và `taskdesk.__file__` ở hai nơi, chọn cùng môi trường đã cài dự án rồi chạy lại từ terminal không dựa vào đường dẫn riêng của IDE. |
| Chạy được ở gốc repository, hỏng ở thư mục khác | Import dựa vào checkout hoặc mã dùng `Path("taskdesk/data/schema.sql")`; vị trí chạy quyết định tệp được tìm thấy. | Cài package, chạy bằng entry point hoặc `python -m taskdesk`; với dữ liệu đi kèm package, dùng `importlib.resources` và kiểm tra dữ liệu có trong wheel. Giữ log và dữ liệu runtime ở nơi lưu trữ riêng. |
| Test xanh nhưng cài wheel không import được | Test lấy package từ checkout nên che discovery sai hoặc thiếu package trong wheel. | Build đúng sản phẩm hiện tại, cài wheel vào môi trường mới và chạy ngoài checkout như mục 7; kiểm tra nguồn import trước khi kết luận đạt. Không sửa bằng `sys.path.insert`. |
| CLI vẫn dùng hành vi cũ | Shell gọi CLI thuộc môi trường khác, hoặc entry point/metadata thay đổi nhưng chưa cài lại. | Kích hoạt đúng môi trường, cài lại dự án sau thay đổi metadata và gọi CLI bằng đường dẫn đầy đủ trong môi trường đó để kiểm chứng; không chỉ sửa mã rồi giả định wrapper tự đổi. |
| Import tương đối lỗi khi chạy trực tiếp `cli.py` | Chạy tệp như script làm thiếu ngữ cảnh package cho `from .services import count_pending`. | Sai: `python src/taskdesk/cli.py`. Đúng: sau cài đặt, chạy `python -m taskdesk` hoặc `taskdesk`; không đổi layout chỉ để né ngữ cảnh import. |
| Template hoặc tệp SQL mất sau phát hành | Mã nguồn có tài nguyên nhưng quy tắc package data chưa đưa nó vào wheel; import package vẫn có thể thành công. | Với ví dụ SQL, thêm `[tool.setuptools.package-data]` và `taskdesk = ["data/*.sql"]`, build lại rồi đọc tài nguyên từ bản cài sạch qua `importlib.resources`. |
| Thêm thư mục mới làm build báo nhiều package cấp cao | Discovery tự động ở flat layout thấy nhiều ứng viên, không biết thư mục nào thuộc bản phân phối. | Khai báo discovery tường minh với `where` đúng layout và `include = ["taskdesk", "taskdesk.*"]`; không phân phối cả `tests/` hoặc công cụ nội bộ chỉ để build hết lỗi. |

Không nên phản ứng với mọi lỗi import bằng cách thêm `src` vào tên package, đổi hết sang import tương đối hoặc nối đường dẫn trong `conftest.py`. Trước hết hãy xác định môi trường đang dùng, package nào được nạp và sản phẩm nào đang được kiểm thử.

## Bài thực hành

### Bài 1. Chuyển thư mục nhưng giữ đúng tên import

**Đầu vào:** Một thành viên chuyển `taskdesk/` vào `src/`, sau đó đổi import thành `from src.taskdesk.services import count_pending` để chạy trên máy mình. Wheel dự định chỉ phân phối package `taskdesk`; cấu hình cũ còn `where = ["."]` và chưa có ánh xạ `package-dir`.

**Đầu ra:** Viết câu import đúng, hai bảng cấu hình setuptools cho src layout và hai lệnh để cài dự án cùng phụ thuộc phát triển rồi khởi chạy package. Không thêm `src/__init__.py` hoặc sửa `sys.path`.

### Bài 2. Kiểm thử thành công nhưng phát hành thất bại

**Đầu vào:** Dự án flat layout có `taskdesk/` ở gốc. CI chỉ chạy `python -m pytest` tại gốc repository, không cài dự án; cấu hình build vô tình bỏ qua package `taskdesk`. Sau bước build, có wheel của lần build hiện tại tại đường dẫn tuyệt đối do CI cung cấp trong biến `WHEEL_PATH`.

**Đầu ra:** Giải thích vì sao test vẫn xanh, trả lời việc đổi layout có tự sửa lỗi hay không và viết chuỗi lệnh POSIX tạo môi trường sạch, cài đúng wheel, rời checkout rồi thử import và CLI. Nêu kết quả nào làm bước nghiệm thu thất bại.

### Bài 3. Bảo toàn tài nguyên khi chuyển layout

**Đầu vào:** Dự án src layout đã có discovery đúng, package thông thường `taskdesk`, tài nguyên `src/taskdesk/data/schema.sql` chứa `CREATE TABLE tasks (id INTEGER PRIMARY KEY);`. Chưa có cấu hình package data; ứng dụng đang đọc bằng `Path("taskdesk/data/schema.sql")` và cần chạy được từ một thư mục tạm sau cài wheel.

**Đầu ra:** Viết phần TOML bổ sung để đóng gói tệp SQL, đoạn đọc nội dung không phụ thuộc thư mục làm việc và một phép kiểm tra với nội dung SQL dự kiến trong môi trường cài wheel sạch. Giải thích vì sao chỉ đổi đường dẫn đọc vẫn chưa đủ.

### Bài 4. Chọn cho hai dự án độc lập

**Đầu vào:** Dự án thứ nhất là CLI nội bộ mới, phát hành wheel hằng tuần, nhiều tài liệu và script hỗ trợ ở gốc. Dự án thứ hai là ứng dụng nhỏ đang dùng flat layout, đã có CI kiểm thử wheel trong môi trường sạch và không có lỗi do discovery.

**Đầu ra:** Lập bảng hai dòng gồm layout đề xuất, ít nhất hai lý do cho mỗi dự án và một điều kiện nghiệm thu phát hành dùng chung. Với dự án cần chuyển layout, liệt kê các nhóm cấu hình phải rà soát bên cạnh mã nguồn. Không giả định hai dự án phải đồng nhất hình thức.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Giữ `from taskdesk.services import count_pending` vì `src` là thư mục chứa nguồn, không phải package phân phối. Hai bảng cấu hình cần khớp vị trí mới:

```toml
[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
include = ["taskdesk", "taskdesk.*"]
namespaces = false
```

Trong virtual environment phù hợp, từ gốc dự án chạy:

```bash
python -m pip install -e ".[dev]"
python -m taskdesk
```

Cài đặt giúp interpreter tìm được package theo cấu hình backend; thêm tiền tố `src` chỉ tạo sự phụ thuộc sai vào checkout.

### Bài 2

Thư mục gốc tham gia đường dẫn import khi gọi `python -m pytest`, nên test có thể dùng `taskdesk/` từ checkout dù wheel thiếu package. Src layout có thể làm lộ việc thiếu cài đặt, nhưng không sửa hộ discovery. Sau build, giữ đường dẫn wheel tuyệt đối trong `WHEEL_PATH` và kiểm tra như sau:

```bash
CHECK_DIR="$(mktemp -d)"
python -m venv "$CHECK_DIR/venv"
"$CHECK_DIR/venv/bin/python" -m pip install "$WHEEL_PATH"
cd "$CHECK_DIR"
"$CHECK_DIR/venv/bin/python" -c \
  "import taskdesk; print(taskdesk.__file__)"
"$CHECK_DIR/venv/bin/python" -m taskdesk
"$CHECK_DIR/venv/bin/taskdesk"
```

Với dữ kiện wheel thiếu package, import phải thất bại; đó là lỗi nghiệm thu cần sửa ở discovery rồi build lại. Với wheel đã sửa, thiếu CLI, mã thoát khác `0`, kết quả không đúng `2` hoặc nguồn import trỏ vào checkout đều không đạt. Không đưa `PYTHONPATH` của repository vào môi trường kiểm tra, vì như vậy lại che lỗi đang cần phát hiện.

### Bài 3

Thêm bảng mới sau các bảng discovery, không đặt khóa dữ liệu vào nhầm bảng:

```toml
[tool.setuptools.package-data]
taskdesk = ["data/*.sql"]
```

Đọc bằng API tài nguyên của package, đồng thời kiểm tra nội dung trong một test hoặc lệnh chạy từ thư mục tạm của môi trường đã cài wheel:

```python
from importlib.resources import files

schema = files("taskdesk").joinpath("data").joinpath("schema.sql").read_text(
    encoding="utf-8"
)
assert schema.strip() == "CREATE TABLE tasks (id INTEGER PRIMARY KEY);"
```

Build lại wheel sau thay đổi cấu hình và cài wheel mới vào môi trường sạch như bài 2 trước khi chạy đoạn trên. Quy tắc package data quyết định tệp có được phân phối hay không; `importlib.resources` chỉ tìm tệp đã có, không khôi phục tài nguyên bị bỏ sót.

### Bài 4

| Dự án | Layout đề xuất | Hai lý do | Điều kiện nghiệm thu chung |
|---|---|---|---|
| CLI nội bộ mới | Src layout | Phát hành thường xuyên nên cần ranh giới bản cài rõ; nhiều tệp hỗ trợ ở gốc dễ gây discovery/import ngoài ý muốn. | Cài đúng wheel vào môi trường mới, chạy ngoài checkout và thử import cùng entry point. |
| Ứng dụng nhỏ hiện có | Giữ flat layout | Quy trình kiểm tra bản cài đã tin cậy; chưa có lỗi discovery nên chuyển ngay chỉ tạo chi phí và rủi ro đường dẫn mới. | Cùng phép kiểm tra wheel sạch, không dựa vào việc test xanh tại gốc repository. |

Nếu chuyển sang src layout, rà soát discovery, entry point, CI, đường dẫn của formatter/linter/coverage, IDE và truy cập dữ liệu. Giữ API import và tên CLI ổn định; một lần chuyển chỉ đạt khi người dùng bản cài vẫn khởi chạy ứng dụng như trước.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên bản phân phối `taskdesk-demo` không buộc câu lệnh import phải là `import taskdesk_demo`?
2. `src/` có tự động xuất hiện trong `sys.path` khi Python thấy `pyproject.toml` không? Vì sao?
3. Khi sửa `[project.scripts]`, vì sao chỉ lưu tệp thường chưa đủ dù đang dùng editable install?
4. Vì sao `python -m pytest` và `pytest` có thể cho kết quả import khác nhau trong cùng checkout?
5. Src layout có ngăn một tệp `json.py` ở gốc repository che module chuẩn khi chạy Python tại đó không?
6. Với một tệp `report.py` độc lập chưa cần phát hành thành package, có bắt buộc tạo `src/` không? Tiêu chí nào khiến nên cân nhắc đóng gói?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tên phân phối dùng cho metadata và trình cài đặt, còn tên import do các module/package bên trong bản phân phối quyết định. Vì vậy `taskdesk-demo` có thể cung cấp package `taskdesk`; dấu gạch ngang của tên phân phối không dùng trong cú pháp import thông thường.
2. Không. Python không tự nhận diện gốc repository hay đọc `pyproject.toml` để thêm `src/`; cần cài dự án hoặc một cấu hình đường dẫn có chủ đích. Cấu hình backend chỉ phát huy qua quy trình đóng gói/cài đặt tương ứng.
3. Entry point tạo lệnh thực thi lúc cài đặt. Sửa metadata không bảo đảm wrapper đã cài được tái tạo; cài lại dự án và xác nhận đang gọi CLI từ đúng môi trường là bước kiểm tra cần thiết.
4. `python -m pytest` bổ sung thư mục làm việc hiện tại theo cơ chế chạy module của Python, trong khi lệnh `pytest` là một entry point và pytest còn có chế độ import riêng. Vì vậy vị trí tìm package có thể khác; phải cài dự án và kiểm tra nguồn import thay vì chọn câu lệnh chỉ vì nó làm lỗi biến mất.
5. Không. Src layout tách package ứng dụng khỏi gốc, không loại gốc khỏi mọi đường dẫn import và không tạo cách ly bảo mật. Đổi tên tệp xung đột và kiểm tra nguồn module được nạp mới xử lý đúng nguyên nhân.
6. Không bắt buộc. Chỉ thêm cấu trúc khi có lợi ích cụ thể; nhiều module phối hợp, kiểm thử, phụ thuộc và nhu cầu phân phối/cài đặt ổn định là các dấu hiệu nên chuyển thành dự án đóng gói, rồi mới chọn layout phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Tên repository, tên phân phối và tên import được ghi rõ, không nhầm dấu gạch ngang với tên package.
- [ ] Chỉ có một vị trí nguồn chính của `taskdesk`, không để bản cũ ở gốc sau khi chuyển vào `src/`.
- [ ] `package-dir`, `where` và `include` khớp cây thư mục; không khai báo trùng bảng TOML.
- [ ] Package thông thường trong ví dụ có `__init__.py`; không thêm `src/__init__.py` để né lỗi import.
- [ ] Import và entry point dùng `taskdesk`, không dùng tiền tố `src` hoặc nối `sys.path` trong mã.
- [ ] Môi trường phát triển cài dự án bằng đúng interpreter và chạy được cả hai unit test, gồm trường hợp rỗng.
- [ ] Sau thay đổi metadata/entry point, dự án được cài lại và CLI được xác nhận thuộc đúng môi trường.
- [ ] Wheel được chọn đúng lần build hiện tại, cài không editable vào virtual environment mới và thử từ ngoài checkout.
- [ ] Nguồn import của bản cài không trỏ vào checkout; cả `python -m taskdesk` và CLI in kết quả mong đợi, mã thoát `0`.
- [ ] Tài nguyên cần thiết có trong wheel và đọc được theo package, không dựa vào đường dẫn tương đối của repository hay ghi dữ liệu runtime vào package.

## Kết luận

Flat layout đặt package ngay dưới gốc repository; src layout đặt package dưới `src/`. Khác biệt này tác động mạnh đến việc Python có thể import mã nguồn từ checkout mà chưa cài đặt hay không.

Dù chọn cấu trúc nào, tên import của ứng dụng vẫn nên ổn định, cấu hình discovery phải khớp vị trí package và quy trình phát hành phải kiểm tra bản đã cài. Src layout tạo một ranh giới hữu ích, nhưng **wheel được cài vào môi trường sạch và chạy ngoài checkout** mới là phép kiểm tra trực tiếp rằng ứng dụng có thể đến tay người dùng đúng như dự định.

## Tài liệu tham khảo

- [Python Packaging User Guide: src layout vs flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/) — Tra cứu khác biệt về đường dẫn import, ranh giới mã nguồn và ảnh hưởng đến editable install.
- [Setuptools: Package Discovery and Namespace Packages](https://setuptools.pypa.io/en/latest/userguide/package_discovery.html) — Tra cứu `package-dir`, cấu hình tìm package và sự khác nhau giữa flat layout với src layout khi discovery.
- [Python: The initialization of the sys.path module search path](https://docs.python.org/3/library/sys_path_init.html) — Tra cứu cách khởi tạo đường dẫn tìm module khi chạy script, `-m`, `-c` và trong môi trường ảo.
- [pip: Local project installs](https://pip.pypa.io/en/stable/topics/local-project-installs/) — Tra cứu cài đặt dự án thông thường, editable install và những thay đổi cần cài lại.
- [Python: importlib.resources](https://docs.python.org/3/library/importlib.resources.html) — Tra cứu cách đọc tài nguyên theo package thay vì phụ thuộc thư mục làm việc sau khi đổi layout hoặc cài wheel.
