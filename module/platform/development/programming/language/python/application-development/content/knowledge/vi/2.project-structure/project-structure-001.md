# Tổ chức package, module, thư mục kiểm thử và tài liệu

> **Trọng tâm bài học:** Tổ chức mã ứng dụng, kiểm thử và tài liệu thành các khu vực có trách nhiệm rõ ràng để dự án có thể cài đặt, chạy và thay đổi nhất quán. **Nguyên tắc cốt lõi:** Ranh giới package phải đi cùng hướng phụ thuộc và điểm vào rõ ràng; thêm thư mục không tự tạo ra kiến trúc tốt.

## Mục tiêu học tập

- Phân biệt module, regular package, tên bản phân phối và tên dùng trong câu lệnh import.
- Thiết kế cây dự án dùng `src/`, `tests/` và `docs/` theo trách nhiệm thực tế.
- Vẽ hướng phụ thuộc giữa giao diện, dịch vụ nghiệp vụ và bộ đọc dữ liệu mà không tạo vòng import.
- Tạo điểm vào CLI và kiểm chứng cùng một package qua lệnh cài đặt lẫn `python -m`.
- Phân loại kiểm thử, tài nguyên đóng gói và dữ liệu runtime để đặt chúng đúng vị trí.

Một dự án Python không chỉ là tập hợp các tệp `.py`. Khi ứng dụng có thêm giao diện dòng lệnh, HTTP API, cơ sở dữ liệu hoặc tác vụ nền, cách đặt mã nguồn quyết định việc tìm mã, kiểm thử, đóng gói và triển khai có còn dễ hiểu hay không.

Bài học này tập trung vào cấu trúc dự án ứng dụng: phân biệt module và package, chọn nơi đặt mã sản phẩm, tách kiểm thử khỏi mã chạy thật, tổ chức tài liệu và giữ ranh giới phụ thuộc rõ ràng. Mục tiêu không phải tạo thật nhiều thư mục, mà là giúp một người mới nhìn vào dự án có thể trả lời: **mã nằm đâu, chạy bằng gì, kiểm thử thế nào và thay đổi một phần sẽ ảnh hưởng phần nào?**

## 1. Hiểu các đơn vị tổ chức của Python

### Module: đơn vị mã có thể import

Trong trường hợp thông thường, một tệp Python như `services.py` là một module. Module chứa các định nghĩa có liên quan: hàm, lớp, hằng số hoặc kiểu dữ liệu.

```python
# services.py

def count_open_tasks(tasks):
    return sum(not task.done for task in tasks)
```

Đặt tên module theo trách nhiệm cụ thể, chẳng hạn `json_store.py`, `validation.py`, `billing.py`. Một module không cần tương ứng với đúng một lớp. Ngược lại, tệp `utils.py` chứa từ đọc JSON đến gửi email thường là dấu hiệu các trách nhiệm chưa được phân chia rõ.

### Package: không gian tên chứa các module liên quan

Một regular package thường là thư mục có `__init__.py`:

```text
taskboard/
├── __init__.py
├── domain.py
├── services.py
└── storage/
    ├── __init__.py
    └── json_store.py
```

Các tên import tương ứng là `taskboard`, `taskboard.services` và `taskboard.storage.json_store`. `__init__.py` có thể rỗng; không cần gom mọi hàm hoặc import mọi module vào đó.

Python cũng hỗ trợ namespace package không có `__init__.py`, phù hợp với một số hệ thống chia sẻ không gian tên giữa nhiều bản phân phối. Với một ứng dụng thông thường, regular package có `__init__.py` là lựa chọn khởi đầu dễ giải thích hơn. Không nên bỏ tệp này chỉ vì thấy một dự án khác làm như vậy.

### Tên dự án cài đặt không nhất thiết trùng tên import

Phân biệt hai khái niệm:

| Khái niệm | Ví dụ | Được dùng ở đâu? |
|---|---|---|
| Tên bản phân phối, tức dự án được công cụ đóng gói cài đặt | `taskboard-app` | Trường `project.name`, lệnh cài đặt và thông tin gói |
| Tên package import | `taskboard` | `import taskboard`, đường dẫn đối tượng trong mã Python |

Tên bản phân phối có thể chứa dấu gạch nối, nhưng tên package nên là định danh Python hợp lệ, thường viết thường và dùng dấu gạch dưới khi cần. Thư mục `src` không phải tên package: viết `from taskboard.services import ...`, không viết `from src.taskboard.services import ...`.

## 2. Một cấu trúc khởi đầu vừa đủ

Ví dụ xuyên suốt bài là ứng dụng `taskboard-app`: đọc danh sách công việc từ JSON và in số việc chưa hoàn tất. Cấu trúc sau đủ nhỏ để theo dõi nhưng đã có đường phát triển thành ứng dụng lớn hơn:

```text
taskboard-app/
├── pyproject.toml
├── README.md
├── .gitignore
├── src/
│   └── taskboard/
│       ├── __init__.py
│       ├── __main__.py
│       ├── domain.py
│       ├── services.py
│       ├── cli.py
│       └── storage/
│           ├── __init__.py
│           └── json_store.py
├── tests/
│   ├── unit/
│   │   └── test_services.py
│   ├── integration/
│   │   └── test_json_store.py
│   └── fixtures/
│       └── tasks.json
└── docs/
    ├── architecture.md
    ├── configuration.md
    └── development.md
```

### Vai trò của từng khu vực

- **`src/taskboard/`**: mã ứng dụng có thể import và cần có mặt khi cài đặt ứng dụng.
- **`tests/`**: kiểm thử do nhóm phát triển chạy; thông thường không phải mã phục vụ người dùng cuối.
- **`tests/fixtures/`**: dữ liệu mẫu phục vụ kiểm thử, không phải dữ liệu thật của người dùng.
- **`docs/`**: tài liệu dài về kiến trúc, cấu hình và quy trình phát triển.
- **`README.md`**: cửa vào dự án, ưu tiên hướng dẫn cài đặt và lần chạy thành công đầu tiên.
- **`pyproject.toml`**: mô tả dự án, backend đóng gói và cấu hình các công cụ có hỗ trợ tệp này.
- **`.gitignore`**: loại trừ những thứ không nên đưa vào quản lý phiên bản, như môi trường ảo, cache và dữ liệu cục bộ.

Đừng tạo trước thư mục `repositories/`, `adapters/`, `workers/`, `api/` chỉ để cây thư mục trông hoàn chỉnh. Tạo một ranh giới mới khi đã có trách nhiệm thực tế cần được tách, không phải khi mới dự đoán có thể cần nó.

### Vì sao dùng `src` layout?

Trong flat layout, package nằm ngay ở gốc kho mã:

```text
taskboard-app/
├── taskboard/
├── tests/
└── pyproject.toml
```

Cách này vẫn hợp lệ và có thể phù hợp với dự án nhỏ. Tuy nhiên, khi chạy Python từ gốc dự án, thư mục hiện tại có thể tham gia đường tìm import. Mã nguồn có thể được import trực tiếp dù phần cấu hình đóng gói chưa đúng.

Với `src` layout, mã sản phẩm nằm sâu hơn một cấp. Nhóm thường cài dự án vào môi trường phát triển trước khi chạy kiểm thử, nhờ đó giảm việc vô tình dựa vào khả năng import từ gốc kho mã.

`src` layout không tự bảo đảm bản phát hành đúng. Cài editable giúp phát triển thuận tiện nhưng vẫn có thể che khuất lỗi thiếu tệp trong bản đóng gói. Trước phát hành, cần có bước kiểm tra bản build được cài trong môi trường sạch, thay vì chỉ kiểm thử trên checkout đang phát triển.

## 3. Chia module theo trách nhiệm và hướng phụ thuộc

Một cây thư mục tốt phải đi cùng quy tắc phụ thuộc. Trong ví dụ này:

```mermaid
flowchart LR
    Entry["__main__.py hoặc console script"] --> CLI["cli.py: điểm phối hợp"]
    CLI --> Parser["argparse: nhận tham số"]
    CLI --> Store["storage/json_store.py: đọc JSON"]
    CLI --> Service["services.py: quy tắc đếm"]
    Store --> Domain["domain.py: Task"]
    Service --> Domain
```

Mũi tên nghĩa là “import hoặc gọi”. Luồng xử lý là: CLI đọc tham số, bộ đọc JSON tạo đối tượng công việc, dịch vụ tính kết quả, CLI trình bày kết quả. Luồng xử lý không đồng nghĩa với việc mọi module phải import lẫn nhau.

| Module | Chịu trách nhiệm | Không nên chịu trách nhiệm |
|---|---|---|
| `domain.py` | Biểu diễn công việc trong ứng dụng | Đọc biến môi trường, mở kết nối cơ sở dữ liệu |
| `services.py` | Thực hiện quy tắc đếm việc chưa hoàn tất | In ra terminal hoặc trả HTTP response |
| `storage/json_store.py` | Đọc và chuyển dữ liệu JSON thành đối tượng | Quyết định cách hiển thị cho người dùng |
| `cli.py` | Phân tích tham số, phối hợp các bước, báo lỗi | Chứa toàn bộ quy tắc nghiệp vụ |

### Ranh giới này giúp gì khi ứng dụng lớn lên?

Nếu sau này có HTTP API, mã HTTP có thể gọi lại `count_open_tasks` thay vì sao chép quy tắc từ CLI. Nếu thay JSON bằng cơ sở dữ liệu, phần tính toán vẫn nhận các đối tượng `Task` thay vì phải biết về câu SQL.

Không phải mọi thao tác cơ sở dữ liệu đều nên chuyển thành danh sách trong bộ nhớ; ở quy mô lớn, truy vấn tổng hợp tại cơ sở dữ liệu có thể thích hợp hơn. Điểm quan trọng là quy tắc và hợp đồng giữa các phần phải rõ ràng. Khi ứng dụng thực sự cần nhiều cách lưu trữ, có thể đưa vào một giao diện truy cập dữ liệu hoặc đối tượng repository. Không cần xây sẵn tầng trừu tượng chỉ cho một hàm đọc tệp.

### Tránh phụ thuộc vòng

Ví dụ có vấn đề:

```text
services.py → cli.py → services.py
```

Nếu `services.py` import `cli.py` để lấy một hằng số, trong khi `cli.py` import dịch vụ, việc khởi tạo module có thể gặp đối tượng chưa được định nghĩa đầy đủ. Cách sửa thường là chuyển khái niệm dùng chung về nơi có trách nhiệm phù hợp, hoặc truyền giá trị vào hàm, không phải thêm import bên trong hàm ở mọi chỗ để che vòng phụ thuộc.

## 4. Ví dụ hoàn chỉnh: ứng dụng taskboard-app

Những đoạn sau tương ứng với các tệp trong cây thư mục ở trên. Đây là ứng dụng đọc dữ liệu cục bộ; chưa có máy chủ web, xác thực hay cơ sở dữ liệu.

**Kịch bản đầu-cuối:** Nhóm phát triển dùng Python 3.11 trở lên, cần một CLI nhận đường dẫn JSON, đếm việc chưa hoàn tất và trả mã thoát để tích hợp vào script. Đầu vào chuẩn là ba công việc ở `tests/fixtures/tasks.json` trong mục 5: hai việc có `done: false`, một việc có `done: true`. Sản phẩm bàn giao gồm package cài được, hai điểm vào tương đương, kiểm thử và hướng dẫn chạy; đầu ra chuẩn là `Việc chưa hoàn tất: 2`, mã thoát `0`.

### Khai báo dự án và điểm vào

```toml
# pyproject.toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
name = "taskboard-app"
version = "0.1.0"
description = "Count unfinished tasks from a JSON file"
readme = "README.md"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
test = ["pytest"]

[project.scripts]
taskboard = "taskboard.cli:main"

[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

Ví dụ chọn Python 3.11 trở lên làm mức nền, không phải khẳng định đó là phiên bản mới nhất. Dự án thật cần thống nhất phiên bản Python và chính sách tái lập phụ thuộc với môi trường triển khai. Cấu hình trên chỉ nêu phụ thuộc trực tiếp; nó không phải tệp khóa phiên bản và không cố định toàn bộ môi trường.

`project.scripts` tạo lệnh `taskboard` khi cài dự án. Giá trị `taskboard.cli:main` nghĩa là import hàm `main` từ module `taskboard.cli`; không phải đường dẫn tệp trong hệ điều hành.

Hai tệp `src/taskboard/__init__.py` và `src/taskboard/storage/__init__.py` có thể để rỗng.

### Mô hình dữ liệu không gắn với giao diện

```python
# src/taskboard/domain.py
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    title: str
    done: bool = False
```

Đối tượng này không biết nó được tạo từ JSON, API hay cơ sở dữ liệu. `frozen=True` giúp tránh việc vô tình gán lại trường trong ví dụ, nhưng không thay thế quy tắc kiểm tra dữ liệu của ứng dụng.

### Quy tắc tính toán không có I/O

```python
# src/taskboard/services.py
from collections.abc import Iterable

from taskboard.domain import Task


def count_open_tasks(tasks: Iterable[Task]) -> int:
    """Trả về số công việc chưa hoàn tất."""
    return sum(not task.done for task in tasks)
```

Hàm này không đọc tệp và không in kết quả. Vì vậy, kiểm thử nó không cần terminal, cơ sở dữ liệu hay web server.

### Tách việc đọc JSON thành một module riêng

```python
# src/taskboard/storage/json_store.py
import json
from pathlib import Path

from taskboard.domain import Task


def load_tasks(path: Path) -> list[Task]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Nội dung JSON phải là một danh sách")

    tasks = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Phần tử {index} phải là một đối tượng")

        title = item.get("title")
        done = item.get("done", False)
        if not isinstance(title, str) or not isinstance(done, bool):
            raise ValueError(f"Phần tử {index} có title hoặc done không hợp lệ")

        tasks.append(Task(title=title, done=done))

    return tasks
```

Kiểm tra kiểu ở đây nhằm không biến chuỗi `"false"` thành giá trị đúng một cách âm thầm. Ví dụ vẫn đơn giản: chưa áp đặt quy tắc về tiêu đề rỗng, độ dài hay trường dư. Nếu dữ liệu đến từ nguồn bên ngoài, cần quy định hợp đồng dữ liệu đầy đủ hơn thay vì xem vài câu lệnh kiểm tra này là toàn bộ cơ chế xác thực đầu vào.

### CLI chỉ phối hợp các thành phần

```python
# src/taskboard/cli.py
import argparse
from pathlib import Path

from taskboard.services import count_open_tasks
from taskboard.storage.json_store import load_tasks


def main() -> int:
    parser = argparse.ArgumentParser(description="Đếm việc chưa hoàn tất")
    parser.add_argument("file", type=Path, help="Đường dẫn tệp JSON")
    args = parser.parse_args()

    try:
        tasks = load_tasks(args.file)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Không đọc được danh sách: {exc}\n")

    print(f"Việc chưa hoàn tất: {count_open_tasks(tasks)}")
    return 0
```

Đọc tệp thất bại và JSON không hợp lệ được chuyển thành thông báo ở lớp giao diện. `json.JSONDecodeError` thuộc nhóm `ValueError`, nên nhánh bắt lỗi này cũng xử lý cú pháp JSON sai. Không bắt `Exception` để biến mọi lỗi lập trình thành “tệp không hợp lệ”.

Để hỗ trợ `python -m taskboard`, thêm:

```python
# src/taskboard/__main__.py
from taskboard.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

Khối bảo vệ này làm rõ hành vi chạy chương trình. Import `taskboard.cli` không tự động đọc tham số, mở tệp hay in dữ liệu. Nguyên tắc tránh tác dụng phụ khi import cũng quan trọng với dịch vụ WSGI/ASGI: import module ứng dụng không nên tự khởi động một máy chủ hoặc chạy một tác vụ nền vô hạn.

### Cài và chạy trong môi trường phát triển

Từ gốc dự án, với môi trường ảo đang được kích hoạt:

```bash
python -m pip install -e ".[test]"
python -m taskboard tests/fixtures/tasks.json
```

`-e` là cài editable để thay đổi mã nguồn được phản ánh trong quá trình phát triển. Dấu ngoặc kép giữ chuỗi chứa phần extra `test` nguyên vẹn qua shell. Sau khi cài đặt và bảo đảm thư mục lệnh của môi trường nằm trong `PATH`, cũng có thể chạy:

```bash
taskboard tests/fixtures/tasks.json
```

Không chạy `python src/taskboard/cli.py` để thay thế một điểm vào đã được thiết kế. Chạy một tệp trực tiếp và chạy module theo package có thể tạo ngữ cảnh import khác nhau. Nếu gặp lỗi import, kiểm tra môi trường đang dùng và việc cài dự án trước khi thêm `sys.path.append(...)` hoặc cấu hình `PYTHONPATH` riêng cho từng máy.

### Bàn giao và xử lý trường hợp biên

Tạo `README.md` trước khi cài dự án vì `pyproject.toml` tham chiếu tệp này. Nội dung tối thiểu có thể dùng ngay:

```markdown
# taskboard-app

Đếm công việc chưa hoàn tất từ một danh sách JSON. Yêu cầu Python >=3.11.

Trong môi trường ảo đã kích hoạt, từ gốc dự án:

- Cài phát triển: `python -m pip install -e ".[test]"`
- Chạy: `python -m taskboard tests/fixtures/tasks.json`
- Hoặc: `taskboard tests/fixtures/tasks.json`
- Kết quả với fixture: `Việc chưa hoàn tất: 2`, mã thoát 0.
- Kiểm thử: `python -m pytest`

Mỗi phần tử JSON có `title` dạng chuỗi và `done` dạng boolean;
thiếu `done` được xem là false. Đường dẫn đầu vào tương đối được
giải theo thư mục làm việc hiện tại. Lỗi đọc/định dạng dữ liệu có mã thoát 2.

Kiến trúc: `docs/architecture.md`. Thiết lập phát triển: `docs/development.md`.
```

Trong `docs/architecture.md`, ghi bảng trách nhiệm và hướng phụ thuộc ở mục 3; trong `docs/development.md`, ghi yêu cầu Python cùng các lệnh cài/chạy/kiểm thử trên. `docs/configuration.md` ghi ứng dụng hiện nhận đường dẫn qua đối số CLI và chưa dùng biến môi trường. Như vậy các đường dẫn tài liệu trong cây dự án có nội dung thực, không chỉ là tên tệp trống.

Ba quyết định thiết kế cần nghiệm thu:

1. **Dùng package dưới `src/` và điểm vào khai báo:** cả lệnh `taskboard` và `python -m taskboard` gọi một hàm `main`, tránh hai bản logic CLI lệch nhau; cài dự án là một bước bắt buộc trong hướng dẫn phát triển.
2. **Giữ dịch vụ không có I/O:** `count_open_tasks` nhận đối tượng `Task`, nên cùng một quy tắc có thể dùng từ CLI hoặc HTTP mà không cần mở tệp trong kiểm thử unit.
3. **Kiểm tra dữ liệu tại bộ đọc, trình bày lỗi tại CLI:** JSON được chuyển thành đối tượng trước khi tính toán; `ValueError` mô tả lỗi dữ liệu còn CLI quyết định thông báo và mã thoát. Không biến tầng nghiệp vụ thành nơi gọi `parser.exit`.

Các nhánh đầu vào có kết quả xác định:

| Đầu vào | Kết quả mong đợi | Lý do |
|---|---|---|
| Fixture ba việc ở mục 5 | In `Việc chưa hoàn tất: 2`, mã `0` | Hai việc chưa hoàn tất |
| Tệp chứa `[]` | In `Việc chưa hoàn tất: 0`, mã `0` | Danh sách rỗng hợp lệ, không phải lỗi đọc |
| Tệp chứa `[{"title": "A", "done": "false"}]` | Thông báo lỗi ở stderr, mã `2`, không in số đếm | Chuỗi không phải boolean; tránh đếm sai âm thầm |
| Tệp không tồn tại hoặc JSON sai cú pháp | Thông báo bắt đầu `Không đọc được danh sách:`, mã `2` | CLI chuyển lỗi đọc/giải mã thành lỗi có thể xử lý bởi script |

Các kết quả trên là tiêu chí chạy và nghiệm thu cho người học, không phải khẳng định bài học đã được thực thi trong môi trường nào.

## 5. Tổ chức kiểm thử để tìm được lỗi đúng tầng

Phân chia `tests/unit` và `tests/integration` theo loại ranh giới được kiểm tra, không theo độ dài tệp kiểm thử.

| Nhóm | Kiểm tra điều gì? | Ví dụ trong ứng dụng |
|---|---|---|
| Unit | Quy tắc nhỏ, cô lập khỏi I/O | Đếm việc chưa hoàn tất |
| Integration | Cách mã làm việc với một ranh giới thật | Đọc tệp JSON và tạo đúng các đối tượng |
| Kiểm thử giao diện hoặc smoke | Một đường chạy tiêu biểu qua điểm vào | Gọi CLI và kiểm tra mã thoát, nội dung đầu ra |

Tên thư mục không khiến kiểm thử tự trở thành unit hay integration. Một tệp đặt trong `tests/unit/` nhưng kết nối cơ sở dữ liệu thật vẫn có phụ thuộc môi trường của kiểm thử tích hợp.

### Kiểm thử quy tắc nghiệp vụ

```python
# tests/unit/test_services.py
from taskboard.domain import Task
from taskboard.services import count_open_tasks


def test_count_open_tasks_with_mixed_states():
    tasks = [
        Task("Thiết kế API", done=False),
        Task("Viết README", done=True),
        Task("Thêm kiểm thử", done=False),
    ]

    assert count_open_tasks(tasks) == 2


def test_count_open_tasks_with_empty_input():
    assert count_open_tasks([]) == 0
```

Những kiểm thử này khẳng định hành vi quan sát được, không kiểm tra hàm dùng `sum`, vòng lặp hay một cách cài đặt cụ thể nào.

### Dữ liệu fixture và kiểm thử tích hợp

```json
[
  {"title": "Thiết kế API", "done": false},
  {"title": "Viết README", "done": true},
  {"title": "Thêm kiểm thử", "done": false}
]
```

Lưu dữ liệu mẫu trên vào `tests/fixtures/tasks.json`. Với dữ liệu này, ứng dụng phải in `Việc chưa hoàn tất: 2`.

```python
# tests/integration/test_json_store.py
from pathlib import Path

from taskboard.domain import Task
from taskboard.storage.json_store import load_tasks


FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "tasks.json"


def test_load_tasks_from_json_fixture():
    tasks = load_tasks(FIXTURE_PATH)

    assert tasks == [
        Task("Thiết kế API", done=False),
        Task("Viết README", done=True),
        Task("Thêm kiểm thử", done=False),
    ]
```

Đường dẫn fixture được tính từ vị trí tệp kiểm thử, không từ thư mục làm việc hiện tại. Trong dự án lớn, có thể dùng fixture dùng chung để cấp đường dẫn này cho nhiều bài kiểm thử. Nếu cần tạo và sửa tệp, ưu tiên thư mục tạm riêng của từng kiểm thử thay vì ghi đè fixture nằm trong kho mã.

Chạy toàn bộ kiểm thử hoặc chỉ một nhóm:

```bash
python -m pytest
python -m pytest tests/unit
python -m pytest tests/integration
```

Đây là hướng dẫn thực hành cho người học, không phải báo cáo rằng các lệnh đã được thực thi.

### Các quyết định nhỏ giúp bộ kiểm thử bền hơn

- Không cần thêm `__init__.py` vào mọi thư mục kiểm thử khi dùng cách thu thập kiểm thử thông thường của pytest. Chỉ thêm khi có mục đích package/import rõ ràng.
- Dùng tên tệp mô tả hành vi hoặc thành phần, như `test_json_store.py`, thay vì hàng loạt tệp đều tên `test.py`.
- Nếu xuất hiện nhiều tệp kiểm thử trùng tên ở các nhánh, cần thống nhất cách pytest import chúng; không chữa bằng thay đổi đường dẫn import ngẫu nhiên.
- Dùng `conftest.py` khi cần fixture chia sẻ theo phạm vi thư mục. Không biến nó thành nơi chứa logic nghiệp vụ hoặc một mạng import khó lần theo.
- Fixture không chứa khóa API, thông tin khách hàng thật hoặc bản sao cơ sở dữ liệu sản xuất. Dữ liệu tổng hợp thường đủ để chứng minh hành vi.
- Kiểm thử tích hợp dùng dịch vụ ngoài phải có cấu hình riêng và cơ chế dọn dẹp. Không mặc định trỏ vào cơ sở dữ liệu đang phục vụ người dùng.

## 6. Tài liệu cũng cần có ranh giới

README, tài liệu trong `docs/` và docstring phục vụ ba nhu cầu khác nhau.

### README: giúp người mới có lần chạy thành công đầu tiên

Một README ứng dụng nên trả lời ngắn gọn:

1. Ứng dụng làm gì và dành cho ai?
2. Cần phiên bản Python nào?
3. Tạo môi trường và cài dự án như thế nào?
4. Lệnh chạy tối thiểu là gì, cần dữ liệu hoặc biến môi trường nào?
5. Chạy kiểm thử ở đâu và bằng lệnh nào?
6. Đọc phần kiến trúc hoặc triển khai chi tiết ở đâu?

Trong ví dụ, README nên có lệnh cài editable, lệnh đọc fixture và đầu ra mong đợi. Không để người mới phải đọc mã nguồn mới đoán được cách chạy.

### `docs/`: kiến thức dài hạn

| Tệp gợi ý | Nội dung nên có |
|---|---|
| `architecture.md` | Ranh giới module, hướng phụ thuộc, luồng dữ liệu |
| `configuration.md` | Tên cấu hình, mặc định, giá trị bắt buộc, cách cung cấp an toàn |
| `development.md` | Thiết lập môi trường, chạy kiểm thử, quy ước đóng góp |

Khi có quyết định đáng lưu, chẳng hạn “dùng ASGI vì cần giao tiếp bất đồng bộ”, có thể bổ sung bản ghi quyết định kiến trúc: bối cảnh, các lựa chọn, quyết định và hệ quả. Không cần một tài liệu dài cho mọi thao tác đổi tên hàm.

Tài liệu triển khai nên phân biệt rõ chạy phát triển và chạy sản xuất. Cấu trúc package không tự quyết định việc dùng WSGI hay ASGI; lựa chọn đó phụ thuộc ứng dụng và máy chủ. Khi bổ sung web server, hãy ghi rõ đường dẫn đối tượng hoặc application factory, lệnh khởi động và cấu hình bắt buộc thay vì để chúng tồn tại rải rác trong hội thoại.

### Docstring: hợp đồng ngay tại mã

Docstring phù hợp để nêu ý nghĩa tham số, kết quả, lỗi và điều kiện dùng hàm. Bình luận nên giải thích lý do không hiển nhiên, không diễn giải lại từng dòng mã. Tài liệu mô tả một hợp đồng cần thay đổi cùng mã và kiểm thử khi hợp đồng đó thay đổi.

Không sao chép toàn bộ cùng một quy trình thiết lập vào README, ba tệp trong `docs/` và ghi chú riêng. Chọn một nguồn chính rồi dẫn tới nó để tránh hướng dẫn mâu thuẫn.

## 7. Phân biệt mã nguồn, tài nguyên đóng gói và dữ liệu chạy

Ba loại dữ liệu này có vòng đời khác nhau:

| Loại | Ví dụ | Nơi phù hợp |
|---|---|---|
| Mã nguồn | Hàm tính phí, handler API | Package trong `src/` |
| Tài nguyên đi kèm bản phát hành | Template, schema, cấu hình mặc định không bí mật | Trong package, có cấu hình đóng gói |
| Dữ liệu theo môi trường hoặc phát sinh lúc chạy | Cơ sở dữ liệu, tệp tải lên, log, cấu hình bí mật | Vị trí runtime được cấu hình riêng |

Không ghi dữ liệu người dùng vào thư mục package: sau cài đặt, thư mục đó có thể chỉ đọc, bị thay thế khi nâng cấp hoặc được chia sẻ giữa nhiều tiến trình.

Đường dẫn tệp do người dùng truyền vào CLI có thể được giải theo thư mục làm việc hiện tại; đó là một lựa chọn giao diện hợp lý nếu được mô tả. Nhưng tài nguyên nội bộ của package không nên được tìm bằng giả định “luôn chạy từ gốc repo”.

Ví dụ, nếu bổ sung tài nguyên `src/taskboard/resources/defaults.json`, có thể đọc nó bằng:

```python
from importlib.resources import files


text = (
    files("taskboard")
    .joinpath("resources")
    .joinpath("defaults.json")
    .read_text(encoding="utf-8")
)
```

Với backend setuptools trong ví dụ, đồng thời bổ sung khai báo tài nguyên thích hợp:

```toml
[tool.setuptools.package-data]
taskboard = ["resources/*.json"]
```

Đây là phần mở rộng tùy chọn, không phải tệp bắt buộc để chạy ví dụ đếm công việc. Tài nguyên tồn tại trên checkout không có nghĩa nó chắc chắn có trong wheel. Cần kiểm tra sản phẩm đóng gói thay vì suy ra từ cây thư mục đang mở trên máy.

Môi trường ảo `.venv/`, `__pycache__/`, `.pytest_cache/`, `build/` và `dist/` là các ví dụ thường không đưa vào mã nguồn. Với tệp `.env`, chỉ lưu mẫu không có bí mật nếu nhóm cần minh họa tên biến; không đưa giá trị thật vào Git. Việc đưa một tệp vào `.gitignore` không xóa nó khỏi lịch sử nếu trước đó đã commit.

## 8. Khi nào nên đổi cách phân chia?

Cấu trúc theo tầng nhỏ trong bài phù hợp khi số nghiệp vụ còn ít. Khi ứng dụng có nhiều khu vực tương đối độc lập, có thể gom theo tính năng:

```text
src/taskboard/
├── __init__.py
├── cli.py
├── tasks/
│   ├── __init__.py
│   ├── models.py
│   └── services.py
├── accounts/
│   ├── __init__.py
│   ├── models.py
│   └── services.py
└── infrastructure/
    ├── __init__.py
    └── database.py
```

Đây là một phương án phát triển tiếp, không phải cấu trúc thứ hai bắt buộc phải áp dụng đồng thời. Nó giúp thay đổi liên quan đến công việc nằm gần nhau, thay vì phải đi qua nhiều thư mục cấp cao chỉ để sửa một tính năng.

Chọn cách tổ chức dựa trên các thay đổi thật:

- Nếu một tệp thường xuyên được nhiều tính năng import nhưng có ít trách nhiệm rõ ràng, xem lại nó trước khi chuyển vào `common/`.
- Nếu phải mở hàng chục tệp để làm một thay đổi nhỏ, có thể đang chia quá vụn.
- Nếu một module vừa xử lý HTTP, vừa tính nghiệp vụ, vừa commit giao dịch, có thể đang gộp quá nhiều.
- Nếu CLI, API và worker nền cùng chứa một quy tắc, đưa quy tắc đó về dịch vụ dùng chung; mỗi giao diện giữ trách nhiệm nhận và trả dữ liệu của mình.
- Nếu việc import một module đòi hỏi mật khẩu cơ sở dữ liệu, cần xem lại khởi tạo kết nối và điểm phối hợp ứng dụng.

Application factory hoặc hàm tạo dịch vụ là nơi phù hợp để nối cấu hình với hạ tầng. Một worker nền và một tiến trình web có thể dùng chung package nghiệp vụ nhưng không nên tự khởi động lẫn nhau khi import.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Import được trên máy tác giả, thất bại sau cài đặt | Phụ thuộc gốc repo hoặc cấu hình đóng gói sai khiến bản cài thiếu package | Khai báo tìm package trong `src`, cài bằng đúng interpreter và kiểm tra bản build ở môi trường sạch, ngoài checkout |
| Phải chèn đường dẫn tuyệt đối của máy cá nhân | Mã dựa vào bố cục máy thay vì package nên đồng đội hoặc CI không chạy được | Bỏ đường dẫn cá nhân; dùng `from taskboard.services import count_open_tasks`, cài dự án rồi chạy `python -m taskboard` |
| `import json` chạy nhầm mã của dự án | Tệp cục bộ tên `json.py`, `typing.py` che khuất module chuẩn, gây thiếu thuộc tính hoặc import vòng | Đổi thành tên trách nhiệm như `json_store.py`; kiểm tra `json.__file__` để xác nhận module đã được import |
| Kiểm thử chạy riêng được nhưng chạy cùng nhau thất bại | Trạng thái toàn cục hoặc fixture bị sửa làm kết quả phụ thuộc thứ tự chạy | Cấp dữ liệu mới cho từng test; dùng `tmp_path` để ghi tệp thay vì sửa `tests/fixtures/tasks.json` |
| Import package làm gửi email hoặc mở kết nối | Tác dụng phụ ở cấp module khiến thu thập kiểm thử cũng đòi mạng/cấu hình thật | Dời hành động vào hàm khởi tạo được gọi rõ ràng; giữ `main()` sau điểm vào, không gọi nó ngay khi import `cli.py` |
| README và lệnh triển khai dùng tên package khác nhau | Nhầm tên bản phân phối, tên import và tên lệnh khiến người dùng gọi sai điểm vào | Ghi rõ `taskboard-app` là tên cài, `taskboard` là tên import/lệnh; giữ `taskboard = "taskboard.cli:main"` làm cấu hình lệnh chính |
| Nâng cấp ứng dụng làm mất dữ liệu | Dữ liệu runtime nằm trong package, bị thay thế hoặc không thể ghi tại nơi cài đặt | Truyền đường dẫn dữ liệu ngoài package qua CLI/cấu hình; chỉ để tài nguyên phát hành bất biến trong package |
| Thư mục `utils/` chứa từ JSON đến nghiệp vụ | Gom theo tính tiện tay tạo phụ thuộc khó lần và khó kiểm thử cô lập | Tách đọc JSON sang `storage/json_store.py`, quy tắc đếm sang `services.py`; kiểm thử từng ranh giới |

Không đánh giá cấu trúc bằng số thư mục hay độ sâu của cây. Hãy đánh giá bằng việc ranh giới có giúp tìm mã, thay đổi và kiểm thử dễ hơn hay không.

## Bài thực hành

Mỗi bài là một nhiệm vụ độc lập, dùng bản cơ sở ở mục 4–5; không cần kết quả của bài trước để giải bài sau. Các lệnh dưới đây là yêu cầu người học thực hiện, không phải nhật ký thực thi.

1. **Cơ bản: dựng cây và xác nhận hai điểm vào.** Đầu vào là cây dự án ở mục 2, mã ở mục 4–5 và fixture ba việc đã cho. Tạo đủ tệp tối thiểu, hai `__init__.py` rỗng, README và tài liệu; cài editable trong môi trường ảo. Đầu ra: cây thư mục đã phân loại mã/kiểm thử/tài liệu, hai lệnh chạy cho cùng dòng `Việc chưa hoàn tất: 2`, mã thoát `0`, cùng kết quả chạy ba kiểm thử cơ sở ở mục 5.
2. **Cơ bản: dịch vụ trả tiêu đề.** Đầu vào gồm ba bộ đối tượng: `[]`; `[Task("X", True)]`; `[Task("Thiết kế API", False), Task("Viết README", True), Task("Thêm kiểm thử", False)]`. Thêm `open_task_titles(tasks)` vào dịch vụ, trả danh sách tiêu đề chưa hoàn tất theo thứ tự. Đầu ra: hàm không có I/O và ba kiểm thử unit tương ứng trả `[]`, `[]`, `["Thiết kế API", "Thêm kiểm thử"]`. Không gọi CLI hoặc mở JSON trong kiểm thử.
3. **Xử lý biên: kiểm tra ranh giới JSON.** Đầu vào là hai nội dung tệp độc lập: `[{"title": "A", "done": "false"}]` và `[]`. Viết kiểm thử tích hợp với tệp tạm: trường hợp đầu phải gây `ValueError` có thông báo chỉ ra phần tử `0`; trường hợp sau trả danh sách rỗng. Đầu ra: hai test không thay đổi fixture trong repo, giải thích vì sao không chuyển chuỗi sang boolean bằng `bool(value)`.
4. **Tổng hợp mã: mở rộng CLI nhưng giữ ranh giới.** Đầu vào là bản CLI cơ sở và fixture ba việc. Bổ sung tùy chọn `--list-open`; dịch vụ cần cung cấp hàm trả tiêu đề chưa hoàn tất (tự cài hàm này trong bản cơ sở, không phụ thuộc bài 2). Đầu ra: CLI mặc định giữ số đếm `2`, có cờ thì in `Thiết kế API` và `Thêm kiểm thử` trên hai dòng, cả hai mã `0`. Với `[]`, chế độ danh sách không in dòng dữ liệu nào; với đường dẫn thiếu, vẫn báo lỗi và thoát `2`. Nêu cách kiểm chứng bốn tình huống.
5. **Thiết kế và tài liệu: chuẩn bị thêm HTTP API.** Đầu vào là dự án đã có hai chế độ CLI như đặc tả bài 4 và dự định thêm `http.py` để gọi cùng dịch vụ đếm, chưa triển khai web server. README cũ chỉ có dòng `python src/taskboard/cli.py tasks.json`. Đầu ra: bản thay thế ngắn cho README có yêu cầu môi trường, cài đặt, hai chế độ, kết quả fixture và lệnh kiểm thử; sơ đồ phụ thuộc cập nhật có `http.py`, không tạo vòng import; bảng phân công `README.md`, `docs/architecture.md`, `docs/configuration.md` và `docs/development.md`. Ghi rõ API mới chỉ là thiết kế, không đưa lệnh web chưa tồn tại vào hướng dẫn chạy.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 5 bài thực hành</summary>

**Bài 1.** Mã cài được nằm dưới `src/taskboard/`, dữ liệu và kiểm thử dưới `tests/`, kiến thức vận hành dưới `docs/`; `README.md` và `pyproject.toml` nằm ở gốc. Hai package thường có `__init__.py`, và `__main__.py` chỉ chuyển việc cho `cli.main`. Từ môi trường đã kích hoạt, ở gốc dự án:

```bash
python -m pip install -e ".[test]"
python -m taskboard tests/fixtures/tasks.json
taskboard tests/fixtures/tasks.json
python -m pytest
```

Mỗi lệnh ứng dụng phải in `Việc chưa hoàn tất: 2` và thành công; bộ kiểm thử cơ sở có hai test unit, một test integration. Nếu lệnh console không tìm thấy, kiểm tra môi trường/PATH thay vì đổi tên import. Cùng một điểm phối hợp bảo đảm hai cách chạy không có hai bản quy tắc đếm riêng.

**Bài 2.** Thêm hàm sau vào `src/taskboard/services.py` cạnh hàm đếm, dùng các import `Iterable` và `Task` đã có:

```python
def open_task_titles(tasks: Iterable[Task]) -> list[str]:
    return [task.title for task in tasks if not task.done]
```

Một tệp unit độc lập `tests/unit/test_open_task_titles.py`:

```python
import pytest

from taskboard.domain import Task
from taskboard.services import open_task_titles


@pytest.mark.parametrize(
    ("tasks", "expected"),
    [
        ([], []),
        ([Task("X", True)], []),
        (
            [
                Task("Thiết kế API", False),
                Task("Viết README", True),
                Task("Thêm kiểm thử", False),
            ],
            ["Thiết kế API", "Thêm kiểm thử"],
        ),
    ],
)
def test_open_task_titles(tasks, expected):
    assert open_task_titles(tasks) == expected
```

List comprehension giữ thứ tự của iterable; không dùng tập hợp vì tập hợp sẽ làm thay đổi hợp đồng thứ tự và loại bỏ tiêu đề trùng. Không có đọc tệp nên lỗi của storage không thể làm test nghiệp vụ thất bại.

**Bài 3.** Đặt các test mới trong `tests/integration/test_json_store_edges.py`:

```python
import pytest

from taskboard.storage.json_store import load_tasks


def test_reject_string_done(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text('[{"title": "A", "done": "false"}]', encoding="utf-8")

    with pytest.raises(ValueError, match="Phần tử 0"):
        load_tasks(path)


def test_accept_empty_list(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("[]", encoding="utf-8")

    assert load_tasks(path) == []
```

`bool("false")` là `True` vì chuỗi không rỗng, không phải vì Python hiểu nội dung chuỗi. Bộ đọc phải từ chối kiểu sai; danh sách rỗng hợp lệ vẫn được trả về. `tmp_path` cô lập tệp cho mỗi test, tránh làm hỏng fixture và tránh phụ thuộc thứ tự chạy.

**Bài 4.** Hàm dịch vụ là hàm không I/O như đáp án bài 2. Thay nội dung `cli.py` bằng phiên bản sau:

```python
import argparse
from pathlib import Path

from taskboard.services import count_open_tasks, open_task_titles
from taskboard.storage.json_store import load_tasks


def main() -> int:
    parser = argparse.ArgumentParser(description="Đếm việc chưa hoàn tất")
    parser.add_argument("file", type=Path, help="Đường dẫn tệp JSON")
    parser.add_argument("--list-open", action="store_true")
    args = parser.parse_args()

    try:
        tasks = load_tasks(args.file)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Không đọc được danh sách: {exc}\n")

    if args.list_open:
        for title in open_task_titles(tasks):
            print(title)
    else:
        print(f"Việc chưa hoàn tất: {count_open_tasks(tasks)}")
    return 0
```

`__main__.py` và cấu hình console script không đổi. Chạy với fixture không cờ, có cờ, có cờ cùng tệp tạm chứa `[]`, rồi có cờ cùng đường dẫn không tồn tại. Quan sát tương ứng số đếm `2`, hai tiêu đề theo thứ tự, stdout rỗng, cuối cùng lỗi ở stderr và mã `2`; ba lần đầu mã `0`. Có thể tự động hóa bằng `subprocess.run` với `[sys.executable, "-m", "taskboard", str(path)]`, thêm cờ khi cần, và kiểm tra `returncode`, `stdout`, `stderr`. Dùng đường dẫn tuyệt đối cho tệp tạm để tránh nhầm thư mục làm việc.

Quy tắc chọn việc chưa hoàn tất nằm trong dịch vụ; CLI chỉ chọn chế độ hiển thị. Bộ đọc JSON vẫn chỉ chuyển dữ liệu thành `Task`. Nếu muốn kiểm thử quy tắc mà phải gọi CLI hoặc mở tệp, cần xem lại ranh giới.

**Bài 5.** Một README thay thế đủ ngắn:

```markdown
# taskboard-app

Yêu cầu Python >=3.11; tạo và kích hoạt môi trường ảo trước khi cài.
Từ gốc dự án, chạy `python -m pip install -e ".[test]"`.

- Đếm: `python -m taskboard tests/fixtures/tasks.json`
  trả `Việc chưa hoàn tất: 2`.
- Liệt kê: `python -m taskboard tests/fixtures/tasks.json --list-open`
  trả hai dòng `Thiết kế API` và `Thêm kiểm thử`.
- Có thể thay `python -m taskboard` bằng lệnh `taskboard` sau khi cài.
- Kiểm thử: `python -m pytest`.

Đường dẫn tương đối tính từ thư mục đang chạy lệnh; dữ liệu lỗi có mã thoát 2.
HTTP API mới là kế hoạch, chưa có lệnh khởi động web.
Xem `docs/architecture.md`, `docs/configuration.md` và `docs/development.md`.
```

Sơ đồ thiết kế có các cạnh `__main__ → cli`, `cli → services`, `cli → storage.json_store`, `http → services`, `services → domain`, `storage.json_store → domain`. HTTP cần adapter riêng cho dữ liệu yêu cầu, không gọi CLI hay copy quy tắc đếm. Không có cạnh từ `services` trở lại hai giao diện nên không tạo vòng import.

| Tệp | Nội dung được giao |
|---|---|
| `README.md` | Mục đích, điều kiện cài, lần chạy đầu tiên, đầu ra và link tài liệu |
| `docs/architecture.md` | Sơ đồ hiện tại, phần HTTP dự kiến được đánh dấu chưa triển khai, lý do dịch vụ dùng chung |
| `docs/configuration.md` | Đối số đường dẫn, hợp đồng JSON, mã thoát; không bịa biến môi trường hoặc bí mật |
| `docs/development.md` | Thiết lập môi trường và quy trình kiểm thử chi tiết; README dẫn tới đây thay vì sao chép toàn bộ |

Phân công này giữ hướng dẫn đang chạy được tách khỏi kế hoạch tương lai và tránh nhiều bản quy trình dài mâu thuẫn nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `taskboard-app` có thể là tên bản phân phối nhưng không dùng trong `import taskboard-app`?
2. `src` layout giảm rủi ro nào, và vì sao kiểm thử sau cài editable chưa đủ để xác nhận wheel đúng?
3. Khi bỏ `__init__.py`, mọi thư mục có tự động trở thành regular package không? Khi nào namespace package có ý nghĩa?
4. Điều gì xảy ra nếu `services.py` import CLI để lấy hằng số trong khi CLI đã import dịch vụ? Nên chuyển giá trị đó đi đâu?
5. Một test đặt trong `tests/unit/` nhưng mở cơ sở dữ liệu thật có phải unit test cô lập không? Vì sao vị trí chưa đủ để phân loại?
6. Vì sao tài nguyên mặc định và dữ liệu người dùng không nên cùng được ghi vào thư mục package? `importlib.resources` giải quyết phần nào, không giải quyết phần nào?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Tên bản phân phối và tên import là hai không gian tên khác nhau.** Tên cài đặt cho phép dấu gạch nối; câu lệnh import cần định danh Python hợp lệ. Ví dụ cài `taskboard-app` nhưng import `taskboard`, còn `project.scripts` ánh xạ tên lệnh tới hàm cụ thể.
2. **Nó giảm khả năng import trực tiếp mã ở gốc checkout khi chưa cài đúng.** Editable vẫn liên hệ tới cây nguồn, có thể che việc wheel bỏ sót package hoặc tài nguyên. Cần cài sản phẩm build trong môi trường sạch và chạy ngoài checkout để kiểm chứng gói phát hành thực tế.
3. **Không.** Regular package thông thường có `__init__.py`; namespace package có thể không có tệp này và cho phép nhiều phần phân phối đóng góp vào cùng không gian tên. Ứng dụng đơn thường nên chọn regular package có chủ đích thay vì vô tình bỏ tệp khởi tạo.
4. **Có nguy cơ import vòng và dùng module đang khởi tạo dở.** Truyền giá trị vào hàm nếu là cấu hình, hoặc chuyển khái niệm chung về module chịu trách nhiệm phù hợp mà cả hai có thể phụ thuộc một chiều. Không để tầng nghiệp vụ phụ thuộc giao diện chỉ để lấy hằng số.
5. **Không phải kiểm thử unit cô lập chỉ vì tên thư mục.** Kết nối thật là một ranh giới I/O có phụ thuộc cấu hình, trạng thái và vòng đời tài nguyên. Hành vi được kiểm tra quyết định loại test; cần cô lập dữ liệu/dọn dẹp và đặt nhóm integration để thể hiện đúng kỳ vọng.
6. **Tài nguyên phát hành là đầu vào bất biến, dữ liệu người dùng phải tồn tại qua nâng cấp.** Package có thể chỉ đọc hoặc bị thay thế khi cài phiên bản mới. `importlib.resources` giúp đọc tài nguyên theo package thay vì thư mục làm việc, nhưng không tự đưa tài nguyên vào wheel và không cung cấp nơi lưu dữ liệu runtime; vẫn cần cấu hình đóng gói và vị trí lưu riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ `taskboard-app` là tên bản phân phối, `taskboard` là tên import và tên lệnh đã khai báo.
- [ ] Mã sản phẩm dưới `src/taskboard/`; các regular package cần thiết có `__init__.py`, không import qua tên `src`.
- [ ] Cài dự án bằng đúng interpreter và kiểm chứng cả console script lẫn `python -m taskboard` cho cùng đầu ra và mã thoát.
- [ ] Dịch vụ không import CLI, không đọc tệp và không khởi động tài nguyên khi import; sơ đồ không có vòng phụ thuộc.
- [ ] Unit test bao phủ rỗng, toàn bộ hoàn tất và trạng thái trộn; test integration xác nhận dữ liệu hợp lệ và từ chối kiểu sai.
- [ ] Test tạo tệp dùng thư mục tạm riêng; fixture tổng hợp không bị sửa và không có dữ liệu thật hay bí mật.
- [ ] JSON sai, thiếu tệp và `done` sai kiểu được xử lý với mã `2`; danh sách rỗng vẫn là đầu vào hợp lệ với mã `0`.
- [ ] README có yêu cầu Python, lệnh cài, dữ liệu đầu vào, đầu ra mong đợi và lệnh kiểm thử; link trong README trỏ tới tài liệu thực có nội dung.
- [ ] Tài nguyên đi kèm được khai báo đóng gói; log, dữ liệu người dùng, `.venv/` và cấu hình bí mật không bị đưa vào package/kho mã.
- [ ] Bản build được cài thử trong môi trường sạch ngoài checkout để phát hiện package/tài nguyên thiếu mà editable có thể che khuất.

## Tổng kết

Một cấu trúc tốt bắt đầu bằng vài ranh giới có ý nghĩa và được duy trì qua từng thay đổi. `src/` giúp làm rõ mã sản phẩm, `tests/` chứng minh hành vi, `docs/` giữ kiến thức, còn các package và module cần phản ánh trách nhiệm thật của ứng dụng.

## Tài liệu tham khảo

- [Python Tutorial: Modules](https://docs.python.org/3/tutorial/modules.html) — Tra cứu cách Python định nghĩa module, package, đường tìm module và cách chạy module như chương trình.
- [Python Packaging User Guide: src layout vs flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/) — Đối chiếu hai bố cục mã nguồn, tác động tới import và bước cài đặt khi phát triển.
- [pytest Documentation](https://docs.pytest.org/) — Tra cứu các mục Good Integration Practices, fixture và `tmp_path` để tổ chức kiểm thử và cô lập dữ liệu.
- [Setuptools Documentation](https://setuptools.pypa.io/) — Tra cứu package discovery, cấu hình `pyproject.toml` và Data Files Support để kiểm tra mã/tài nguyên có trong bản phát hành.
