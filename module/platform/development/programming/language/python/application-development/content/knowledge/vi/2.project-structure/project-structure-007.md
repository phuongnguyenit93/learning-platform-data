# Quy ước đặt tên và ranh giới giữa package công khai với mã nội bộ

> **Trọng tâm bài học:** Thiết kế tên và điểm import để CLI, web, tác vụ nền và người tích hợp phân biệt được giao diện được hỗ trợ với chi tiết triển khai. **Nguyên tắc cốt lõi:** Khả năng import không đồng nghĩa với cam kết ổn định; dấu `_` và `__all__` chỉ có ý nghĩa khi đi cùng hợp đồng, hướng phụ thuộc và kiểm thử phù hợp.

## Mục tiêu học tập

- Phân biệt tên distribution, import package và lệnh CLI trong một dự án cụ thể.
- Áp dụng quy ước đặt tên cho module, hàm, lớp, hằng số và thành phần nội bộ.
- Thiết kế facade công khai nhỏ với danh sách re-export và kiểu dữ liệu được hỗ trợ rõ ràng.
- Giải thích tác dụng và giới hạn của `_`, `__all__` và name mangling bằng ví dụ import.
- Kiểm chứng đường import công khai, đầu vào rỗng và iterator một lần bằng kiểm thử hợp đồng.
- Lập danh sách điểm tích hợp cần rà soát khi đổi tên module hoặc di chuyển lớp công khai.

Một dự án Python có thể chạy đúng nhưng vẫn khó phát triển nếu người dùng phải đoán nên import từ đâu, còn lập trình viên không biết phần nào được phép đổi. Cấu trúc thư mục chỉ giải quyết một nửa vấn đề. Nửa còn lại là quy ước đặt tên và một lời cam kết rõ ràng về giao diện được hỗ trợ.

Trong ứng dụng Python, “người dùng” của một package không nhất thiết là người cài thư viện từ bên ngoài. Đó có thể là lệnh CLI, lớp xử lý HTTP, tác vụ nền, plugin hoặc nhóm khác trong cùng tổ chức. Khi những thành phần này phụ thuộc vào một tên import, chữ ký hàm hay kiểu dữ liệu trả về, dự án đã hình thành một giao diện cần quản lý.

## 1. Ba lớp tên thường bị nhầm lẫn

### Tên dự án cài đặt, tên import và tên lệnh

Một ứng dụng có thể có ba tên khác nhau:

| Vai trò | Ví dụ | Nơi xuất hiện |
| --- | --- | --- |
| Distribution, tức gói được công cụ đóng gói/cài đặt quản lý | `taskledger-demo` | Trường `project.name` trong `pyproject.toml`, metadata cài đặt |
| Import package | `taskledger` | `import taskledger`, thư mục `src/taskledger/` |
| Lệnh CLI | `taskledger-report` | Terminal, cấu hình entry point |

Distribution có thể dùng dấu gạch nối. Tên dùng trong câu lệnh import thông thường phải là định danh Python hợp lệ; không viết `import taskledger-demo`. Không suy ra tên import chỉ từ tên gói trên hệ thống phân phối.

Khi dự án nhỏ, giữ các tên gần nhau giúp giảm nhầm lẫn, nhưng không cần ép chúng giống hệt nhau. Hãy ghi rõ cả lệnh cài đặt, tên import và tên CLI trong tài liệu sử dụng.

### Module và package

- **Module** thường là một file Python, chẳng hạn `models.py`.
- **Regular package** thường là một thư mục có `__init__.py`, chẳng hạn `taskledger/`.
- **Namespace package** là cơ chế khác, có thể không có `__init__.py`; không nên xóa file này chỉ để “làm thư mục sạch hơn” nếu dự án không chủ động dùng cơ chế đó.

Tên đầy đủ như `taskledger._storage.sqlite` mô tả một đường dẫn import. Nó không phải đường dẫn ổ đĩa và không phải một chính sách bảo mật.

## 2. Quy ước đặt tên nhất quán

Các quy ước sau phù hợp cho đa số ứng dụng Python. Tính nhất quán của dự án quan trọng hơn việc tạo ra những ngoại lệ đẹp riêng lẻ.

| Thành phần | Quy ước | Ví dụ phù hợp |
| --- | --- | --- |
| Package | Ngắn, chữ thường; tránh dấu phân cách không cần thiết | `taskledger`, `billing` |
| Module | Chữ thường, có thể dùng `_` để dễ đọc | `task_summary.py`, `http_client.py` |
| Hàm, phương thức, biến | `snake_case` | `summarize_tasks`, `request_timeout` |
| Lớp, kiểu ngoại lệ | `CapWords` | `TaskSummary`, `ReportError` |
| Hằng số theo quy ước | `UPPER_SNAKE_CASE` | `DEFAULT_TIMEOUT_SECONDS` |
| Tên không dành cho người dùng package | Bắt đầu bằng một `_` | `_engine`, `_load_settings` |
| Tên đặc biệt của Python | Giữ nguyên cách viết được định nghĩa | `__init__`, `__main__`, `__iter__` |

Một vài nguyên tắc thực dụng:

- Đặt tên theo ý nghĩa nghiệp vụ: `invoices.py` rõ hơn `data.py`; `parse_invoice` rõ hơn `process`.
- Ghi đơn vị khi có khả năng nhầm: `timeout_seconds`, `amount_vnd`, `size_bytes`. Đổi tên không thay thế cho việc kiểm tra đơn vị khi nhận dữ liệu.
- Không đặt cùng một chữ viết tắt theo nhiều cách: chọn `http_client`, không trộn `HTTPClient.py`, `httpclient.py` và `httpClient.py`.
- Tránh module top-level như `json.py`, `logging.py`, `typing.py` hoặc tên trùng dependency bạn đang dùng. File trong thư mục làm việc có thể che khuất module thực, gây lỗi import khó hiểu.
- Tránh dùng `list`, `dict`, `str` làm tên biến khi còn cần gọi các built-in đó trong cùng phạm vi. Dùng `tasks`, `settings`, `title` thường rõ hơn.
- Không tạo tên `__something__` mới để biểu đạt “riêng tư hơn”. Vùng tên có hai dấu gạch dưới ở hai đầu dành cho các giao thức hoặc tên đặc biệt đã được xác định.

Tên `utils.py` hay `helpers.py` không tự động sai. Vấn đề xuất hiện khi chúng trở thành nơi chứa mọi hàm không biết đặt đâu. Nếu file đã có xử lý ngày, SQL, HTTP và định dạng báo cáo, hãy phân chia theo trách nhiệm thay vì thêm một tiền tố mới.

## 3. Công khai là một cam kết, không chỉ là khả năng import

Python cho phép truy cập nhiều tên mà tác giả không định dùng làm giao diện. Vì vậy cần tách hai câu hỏi:

1. **Có truy cập được không?** Đây là đặc tính của hệ thống import và đối tượng Python.
2. **Có được hỗ trợ ổn định không?** Đây là chính sách thiết kế và bảo trì của dự án.

Ví dụ:

```python
from taskledger import Task, summarize_tasks     # Giao diện được hỗ trợ.
from taskledger._engine import count_tasks       # Truy cập được, nhưng nội bộ.
```

Dòng thứ hai không bị chặn chỉ vì `_engine` có dấu gạch dưới. Tuy nhiên, nếu `_engine` đổi tên hoặc bị xóa trong một lần tái cấu trúc, người sử dụng nó đã phụ thuộc vào chi tiết không được cam kết.

### Quyết định mức công khai bằng người sử dụng

| Thành phần | Thường nên là giao diện công khai khi… | Thường nên là nội bộ khi… |
| --- | --- | --- |
| Hàm dịch vụ | CLI, web, worker hoặc bên tích hợp cần gọi trực tiếp | Chỉ hỗ trợ một thuật toán bên trong |
| Kiểu dữ liệu | Được nhận vào hoặc trả ra qua giao diện được hỗ trợ | Chỉ mô tả bản ghi riêng của backend |
| Ngoại lệ | Người gọi cần bắt và xử lý có chủ đích | Chỉ phục vụ điều khiển luồng bên trong |
| Adapter cơ sở dữ liệu | Người dùng được phép thay thế, cấu hình hoặc viết adapter | Lựa chọn lưu trữ là chi tiết có thể thay đổi |
| Điểm mở rộng | Có tài liệu cho plugin bên ngoài triển khai | Chỉ tồn tại để ghép các lớp nội bộ |

Không cần biến mọi service, repository hay model thành public “để sau này tiện”. Mỗi tên công khai làm tăng chi phí đổi thiết kế. Ngược lại, nếu nhiều nhóm thật sự cần một chức năng, đẩy họ vào `_internal` không tạo ra ranh giới tốt; hãy thiết kế một giao diện nhỏ đáp ứng đúng nhu cầu đó.

### Ranh giới tồn tại ở nhiều cấp

Một hàm không bắt đầu bằng `_` nhưng nằm trong `taskledger._engine` vẫn thuộc vùng nội bộ của package. Hàm có thể là điểm dùng chung giữa các module triển khai, nhưng không vì thế trở thành API dành cho bên ngoài.

Tương tự, `taskledger.web.create_app` có thể là điểm tích hợp được hỗ trợ cho máy chủ web, trong khi `taskledger.web._routing` là nội bộ. Đừng đánh đồng “module bên trong được phép import” với “mọi người sử dụng ứng dụng được khuyến khích import”.

## 4. Sản phẩm mẫu: TaskLedger có ranh giới rõ ràng

Ví dụ xuyên suốt là một ứng dụng quản lý danh sách công việc, dùng package `taskledger`. Các đoạn mã hoàn chỉnh trong phần này dùng Python 3.10 trở lên.

Bối cảnh: một nhóm cần dùng cùng phép thống kê cho CLI và dịch vụ web, nhưng muốn được thay thuật toán đếm mà không sửa mã người gọi. Đầu vào cụ thể là hai công việc `Tạo cấu trúc dự án` (đã hoàn tất) và `Viết kiểm thử` (chưa hoàn tất); đầu ra phải là `TaskSummary(total=2, completed=1)`. Đầu vào rỗng phải trả hai số 0, còn iterator chỉ được duyệt một lần. Ví dụ không cần cơ sở dữ liệu hoặc framework web.

```text
project/
├── pyproject.toml
├── src/
│   └── taskledger/
│       ├── __init__.py
│       ├── __main__.py
│       ├── api.py
│       ├── models.py
│       ├── _engine.py
│       ├── _cli.py
│       └── _storage/
│           ├── __init__.py
│           └── sqlite.py
└── tests/
    ├── test_public_api.py
    └── test_engine.py
```

Chính sách của ví dụ:

- Người dùng import `Task`, `TaskSummary` và `summarize_tasks` từ `taskledger`.
- `taskledger.models.Task` và `taskledger.models.TaskSummary` cũng là đường dẫn kiểu dữ liệu được hỗ trợ. Điều này phù hợp với nơi các lớp thực sự được định nghĩa.
- `api.py` là nơi thực thi giao diện dịch vụ. Đường dẫn `taskledger.api.summarize_tasks` cũng được hỗ trợ, nhưng tài liệu chọn package gốc làm điểm import chuẩn để người dùng không phải nhớ cách chia module.
- `_engine`, `_storage` và `_cli` là triển khai nội bộ. Người dùng CLI chỉ cần lệnh được công bố, không cần gọi trực tiếp hàm trong `_cli`.
- `_storage/sqlite.py` minh họa vị trí adapter lưu trữ, không phải phần bắt buộc để chạy ví dụ tính thống kê ở đây.

Dấu `_` trên `_storage` đã thể hiện ranh giới của cả nhánh. Không nhất thiết phải đặt thêm `_` trước mọi file, lớp và hàm bên trong. Chỉ dùng thêm tiền tố khi cần phân biệt một cấp nội bộ khác có ý nghĩa.

### Cấu hình cài đặt cho đường chạy mẫu

File `pyproject.toml` tối thiểu, đầy đủ cho phần API trong mục này:

```toml
[build-system]
requires = ["setuptools>=64"]
build-backend = "setuptools.build_meta"

[project]
name = "taskledger-demo"
version = "0.1.0"
requires-python = ">=3.10"

[project.optional-dependencies]
test = ["pytest>=7"]

[tool.setuptools.packages.find]
where = ["src"]
include = ["taskledger*"]
namespaces = false
```

Đường chạy API chỉ cần bốn file `models.py`, `_engine.py`, `api.py`, `__init__.py` dưới đây và cấu hình này. Cây thư mục còn thể hiện CLI được bổ sung ở mục 7, kiểm thử ở mục 9 và nhánh lưu trữ dành cho mở rộng; chúng không phải dependency của phép thống kê. Trong môi trường ảo dùng cho bài, đứng tại thư mục chứa `pyproject.toml` và cài dự án bằng `python -m pip install -e ".[test]"`. Đây là cài dự án hiện tại, không phải tải một distribution tình cờ trùng tên từ kho gói.

### Kiểu dữ liệu công khai

File `src/taskledger/models.py`:

```python
from dataclasses import dataclass

__all__ = ["Task", "TaskSummary"]


@dataclass(frozen=True)
class Task:
    title: str
    completed: bool = False


@dataclass(frozen=True)
class TaskSummary:
    total: int
    completed: int
```

Hai lớp này là dữ liệu trả về và đầu vào của API, vì vậy tên trường và cách khởi tạo của chúng là một phần hợp đồng. `frozen=True` hạn chế việc gán lại thuộc tính theo cách thông thường; ở đây các trường là kiểu bất biến đơn giản. Nó không phải cơ chế bảo mật, và cũng không làm mọi cấu trúc lồng bên trong một dataclass bất kỳ trở nên bất biến.

Type hint giúp người đọc và công cụ kiểm tra kiểu; Python không tự xác thực mọi giá trị lúc chạy chỉ vì trường được chú thích `str` hay `bool`. Ví dụ này giả định đầu vào đã được lớp gọi kiểm tra phù hợp.

### Thuật toán nội bộ

File `src/taskledger/_engine.py`:

```python
from collections.abc import Iterable

from .models import Task


def count_tasks(tasks: Iterable[Task]) -> tuple[int, int]:
    total = 0
    completed = 0

    for task in tasks:
        total += 1
        if task.completed:
            completed += 1

    return total, completed
```

`count_tasks` không có dấu `_` đầu tên vì bản thân nó là điểm gọi hữu ích trong module nội bộ. Đường dẫn `_engine` đã cho biết rằng bên ngoài package không được dựa vào thuật toán hay kiểu tuple trung gian này.

### Giao diện dịch vụ

File `src/taskledger/api.py`:

```python
from collections.abc import Iterable

from ._engine import count_tasks
from .models import Task, TaskSummary

__all__ = ["summarize_tasks"]


def summarize_tasks(tasks: Iterable[Task]) -> TaskSummary:
    """Tóm tắt công việc bằng một lần duyệt iterable đầu vào."""
    total, completed = count_tasks(tasks)
    return TaskSummary(total=total, completed=completed)
```

`Iterable` cho phép nhận list, tuple hoặc iterator. Hàm chỉ duyệt một lần, nên hoạt động cả với generator. Nếu đầu vào là iterator, iterator đó được tiêu thụ. Đây là hành vi cần nói rõ cho người gọi, không chỉ là chi tiết type hint.

Giao diện trả về `TaskSummary`, không trả tuple của `_engine`. Nhờ đó, có thể thay thuật toán nội bộ mà không buộc người gọi ghi nhớ thứ tự hai phần tử.

### Điểm import chuẩn ở package gốc

File `src/taskledger/__init__.py`:

```python
"""Giao diện được hỗ trợ của TaskLedger."""

from .api import summarize_tasks
from .models import Task, TaskSummary

__all__ = ["Task", "TaskSummary", "summarize_tasks"]
```

Mã sử dụng:

```python
from taskledger import Task, summarize_tasks

summary = summarize_tasks(
    [
        Task(title="Tạo cấu trúc dự án", completed=True),
        Task(title="Viết kiểm thử"),
    ]
)

print(summary.total)      # 2
print(summary.completed)  # 1
```

Đây là một **facade**: lớp cửa vào nhỏ, gom các tên người gọi thực sự cần. Nó không phải nơi chứa nghiệp vụ, khởi tạo kết nối hay đọc cấu hình triển khai.

Không đưa mọi thứ vào package gốc. Nếu ứng dụng có nhiều miền độc lập, các điểm import như `taskledger.reports` và `taskledger.integrations` có thể rõ hơn một `__init__.py` chứa hàng trăm tên.

### Nghiệm thu từ đầu vào đến đầu ra

Sau khi cài package, chạy đoạn kiểm chứng này trong chính môi trường đã cài:

```python
from taskledger import Task, TaskSummary, summarize_tasks

tasks = [Task("Tạo cấu trúc dự án", True), Task("Viết kiểm thử")]
summary = summarize_tasks(tasks)
assert summary == TaskSummary(total=2, completed=1)
print(summary)

assert summarize_tasks([]) == TaskSummary(total=0, completed=0)
single_pass = (task for task in tasks)
assert summarize_tasks(single_pass) == summary
assert list(single_pass) == []
```

Dòng in kết quả là `TaskSummary(total=2, completed=1)`. Hai nhánh biên xác nhận rằng danh sách rỗng không gây lỗi và generator bị tiêu thụ đúng một lần. Muốn dùng lại dữ liệu, người gọi phải tạo iterator mới hoặc chủ động lưu thành danh sách; không sửa API thành duyệt hai vòng. Dữ liệu sai kiểu, chẳng hạn một phần tử `None`, không nằm trong hợp đồng đầu vào hợp lệ của ví dụ này; lớp nhận JSON/CLI phải kiểm tra và chuyển thành `Task` trước khi gọi, không giả định type hint tự xác thực dữ liệu.

Ba quyết định thiết kế quan trọng:

1. **Facade nhỏ:** người gọi lấy ba tên từ `taskledger`, nên việc tách `_engine` không làm thay điểm import chuẩn; nội bộ vẫn import thẳng từ nơi định nghĩa để tránh vòng phụ thuộc.
2. **Kiểu nghiệp vụ ổn định:** `TaskSummary` đặt tên cho từng số và không để tuple trung gian hoặc kiểu của backend thoát ra ngoài. Vì lớp được định nghĩa tại `models.py`, đường dẫn đó cũng được quản lý tương thích.
3. **Không khởi tạo hạ tầng khi import:** thuật toán chỉ nhận iterable, không cần cơ sở dữ liệu hoặc biến môi trường triển khai. CLI và web có thể dùng chung API, còn kiểm thử gọi được ngay cả khi không có dịch vụ ngoài.

## 5. Dấu gạch dưới và `__all__`: hiểu đúng để không tạo cảm giác an toàn giả

### Một dấu gạch dưới đầu tên

Các tên `_cache`, `_engine` hoặc `_normalize_title` có nghĩa quy ước: không dành cho người dùng bên ngoài phần mã sở hữu chúng. Chúng vẫn có thể được truy cập và import tường minh.

Quy ước này giúp tài liệu, công cụ phát triển và người đọc nhận biết ý định. Nó không ngăn người dùng cố tình truy cập, không mã hóa dữ liệu và không thay thế phân quyền.

### Hai dấu gạch dưới đầu thuộc tính trong lớp

```python
class Counter:
    def __init__(self) -> None:
        self.__value = 0
```

Trong trường hợp này, Python thực hiện **name mangling**, biến tên thuộc tính thành dạng gắn với tên lớp, chẳng hạn `_Counter__value`. Mục đích chính là giảm va chạm tên với lớp con. Đó không phải thuộc tính bí mật không ai đọc được.

Name mangling không phải quy tắc để tạo private module hoặc private package. Đặt tên file `__engine.py` không tạo ra một cấp bảo vệ mạnh hơn `_engine.py`.

### `__all__` điều khiển wildcard import, không khóa namespace

Với `__all__` trong ví dụ:

```python
from taskledger import *
```

các tên được đưa vào namespace của người gọi là những tên trong `taskledger.__all__`. Dự án vẫn nên tránh wildcard import trong mã ứng dụng, vì chúng làm nguồn gốc tên khó theo dõi và dễ gây ghi đè tên.

Cần nhớ:

- Trong một module không định nghĩa `__all__`, wildcard import thường lấy các tên không bắt đầu bằng `_`.
- Với package, wildcard import không tự quét và import mọi file con trên ổ đĩa. Kết quả còn phụ thuộc các tên đã có trong namespace package.
- `__all__` phải liệt kê những tên có thể được giải quyết đúng; với facade đơn giản, import tường minh rồi mới liệt kê là cách dễ hiểu.
- `__all__` không cấm `from taskledger._engine import count_tasks`.
- `__all__` ở package gốc không tự động xác lập chính sách cho mọi module con.
- Một module đã được import có thể xuất hiện như thuộc tính trên package cha. Việc nhìn thấy nó qua `dir(taskledger)` không có nghĩa dự án cam kết hỗ trợ nó.

Vì vậy, dùng cả ba thứ: tên có ý nghĩa, xuất tên có chủ đích và tài liệu về đường dẫn được hỗ trợ. Chỉ thêm `__all__` rồi coi toàn bộ phần còn lại đã “private” là chưa đủ.

## 6. Hướng phụ thuộc bảo vệ ranh giới

Với cấu trúc trên, mũi tên sau biểu diễn hướng phụ thuộc/import, không phải luồng dữ liệu lúc chạy:

```mermaid
flowchart TD
    Client["Người gọi Python bên ngoài"] --> Facade["taskledger: facade công khai"]
    Facade --> API["api.py: dịch vụ được hỗ trợ"]
    CLI["_cli.py: triển khai lệnh CLI"] --> API
    Web["Lớp HTTP hoặc tác vụ nền"] --> API
    API --> Engine["_engine.py: thuật toán nội bộ"]
    API --> Models["models.py: Task và TaskSummary"]
    Engine --> Models
    Facade --> Models
```

Sơ đồ có bảy thành phần với các nhánh dùng chung API và kiểu dữ liệu. `models.py` không import ngược CLI, HTTP hay `_engine`; facade chỉ gom tên, không trở thành điểm đi vòng cho import nội bộ.

Các module bên trong nên import trực tiếp từ nơi định nghĩa cần thiết:

```python
# Trong taskledger/api.py
from .models import TaskSummary
from ._engine import count_tasks
```

Không nên đi vòng qua facade của chính package:

```python
# Tránh trong taskledger/_engine.py
from taskledger import Task
```

Khi `taskledger.__init__` đang import `api`, `api` lại import `_engine`, và `_engine` quay lại lấy tên từ `taskledger`, package gốc có thể chưa khởi tạo xong. Kết quả là circular import hoặc lỗi liên quan đến module khởi tạo một phần.

Không phải mọi vòng import đều lập tức lỗi, nhưng chúng làm thứ tự nạp module trở thành một điều kiện ngầm. Giải pháp chính là chỉnh hướng phụ thuộc hoặc chuyển kiểu dữ liệu chung xuống một module ít phụ thuộc, không phải rải import trì hoãn khắp nơi để che thiết kế vòng.

### Không làm việc nặng khi import

Một package có thể được import để chạy kiểm thử, đọc type hint, khởi tạo CLI hoặc nạp ứng dụng bằng máy chủ WSGI/ASGI. Vì thế, tránh các thao tác sau ở mức top-level của `__init__.py`:

- Mở kết nối cơ sở dữ liệu hoặc yêu cầu cơ sở dữ liệu đang sẵn sàng.
- Gửi HTTP request, chạy migration hoặc tạo bảng.
- Bắt đầu worker, scheduler hoặc server.
- Đọc bắt buộc một biến môi trường chỉ có ở môi trường triển khai.
- Cấu hình logging toàn cục theo cách ghi đè cấu hình của ứng dụng gọi.

Đưa việc khởi tạo vào hàm rõ ràng hoặc vòng đời ứng dụng phù hợp. Nếu backend cần dependency tùy chọn, cũng không nên import backend đó từ facade khiến mọi người dùng API cơ bản phải cài dependency ấy.

Ranh giới tốt không chỉ giúp đổi tên: nó còn làm import nhẹ, kiểm thử độc lập và triển khai ở nhiều tiến trình dễ dự đoán hơn.

## 7. CLI và web cũng có giao diện công khai riêng

Một module nội bộ vẫn có thể là đích của entry point do chính dự án quản lý. Ví dụ, `_cli.py` chứa cách triển khai lệnh nhưng hợp đồng với người dùng là tên lệnh, tham số, mã thoát và đầu ra.

File `src/taskledger/_cli.py` cho ví dụ tối giản:

```python
from .api import summarize_tasks
from .models import Task


def main() -> int:
    summary = summarize_tasks([Task("Thiết lập dự án", completed=True)])
    print(f"{summary.completed}/{summary.total}")
    return 0
```

File `src/taskledger/__main__.py`:

```python
from ._cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Sau khi package được cài vào môi trường đang dùng, có thể chạy:

```bash
python -m taskledger
```

Nếu muốn có lệnh `taskledger-report`, phần cấu hình liên quan trong `pyproject.toml` là:

```toml
[project.scripts]
taskledger-report = "taskledger._cli:main"
```

Thêm bảng này vào `pyproject.toml` đầy đủ ở mục 4 sau khi đã tạo hai file CLI trên. Đây chỉ là phần cấu hình entry point, không phải toàn bộ file đóng gói. Cài lại bằng `python -m pip install -e ".[test]"`, rồi chạy `taskledger-report`; cả lệnh này và `python -m taskledger` phải in `1/1` và kết thúc với mã 0.

Đường dẫn `_cli:main` là mối nối nội bộ mà dự án sở hữu. Khi đổi nó, phải đổi cả cấu hình entry point và cài/build lại phù hợp; tiền tố `_` không làm thao tác đổi tên tự động an toàn. Người viết công cụ bên ngoài được hướng dẫn gọi CLI, không import `_cli.main`.

Tương tự với dịch vụ web:

- Endpoint HTTP là hợp đồng mạng, khác với API import Python.
- `taskledger.web:create_app` chỉ là hợp đồng công khai nếu dự án chủ động công bố nó làm điểm tích hợp.
- Nếu máy chủ đang cấu hình một import path cụ thể, đổi tên module cần cập nhật cấu hình triển khai cùng lúc.
- Không tự ý xuất đối tượng server, session cơ sở dữ liệu hoặc request framework từ facade chung nếu người dùng package không cần chúng.

Tên tệp không thể thay thế việc lập danh sách các điểm tích hợp thực sự đang được sử dụng.

## 8. Đừng để chi tiết nội bộ rò qua giao diện

Một API có tên rất đẹp vẫn có thể buộc người dùng phụ thuộc vào triển khai bên trong.

Ví dụ thiết kế có rủi ro:

```python
from sqlite3 import Connection, Row


# Minh họa API bị ràng buộc với SQLite; giả định bảng tasks đã tồn tại.
def list_tasks(connection: Connection) -> list[Row]:
    connection.row_factory = Row
    return connection.execute("SELECT title, completed FROM tasks").fetchall()
```

Nếu công bố `sqlite3.Row` như kiểu trả về cùng yêu cầu truyền `Connection`, người gọi sẽ sớm phụ thuộc vào tên cột, cách truy cập hàng và kiểu dữ liệu từ thư viện lưu trữ. Đổi SQLite sang dịch vụ ngoài lúc đó không còn là một thay đổi nội bộ.

Thiết kế nên trả về kiểu dữ liệu nghiệp vụ như `Task`, đồng thời chuyển đổi dữ liệu tại ranh giới adapter. Với hệ thống lớn hơn, interface hoặc protocol công khai có thể mô tả điểm mở rộng mà không công bố lớp backend cụ thể.

Các dạng rò rỉ thường gặp:

- Trả về object nội bộ dù annotation dùng một kiểu tổng quát hơn, rồi tài liệu lại hướng dẫn gọi phương thức riêng của object đó.
- Để ngoại lệ của driver thoát thẳng ra và yêu cầu người dùng bắt ngoại lệ đó.
- Cho người gọi truyền một session cơ sở dữ liệu nội bộ chỉ để thực hiện một thao tác nghiệp vụ đơn giản.
- Tài liệu hóa đường dẫn `_storage` như cách sử dụng chính.
- Công bố callback nhận một kiểu private mà người dùng không thể hiểu nếu không đọc triển khai.

Không cần bọc mọi ngoại lệ một cách máy móc. Hãy xác định lỗi nào người gọi cần xử lý có chủ đích và thiết kế hợp đồng tương ứng. Nếu công bố `ReportError`, vị trí định nghĩa và khả năng import kiểu ngoại lệ đó cũng cần được quản lý như các kiểu công khai khác.

## 9. Kiểm thử đúng ranh giới

Kiểm thử công khai nên sử dụng chính đường dẫn mà người dùng được hướng dẫn sử dụng. Như vậy, việc vô tình bỏ một re-export sẽ được phát hiện ngay cả khi thuật toán vẫn chạy đúng.

File `tests/test_public_api.py`, dùng `pytest`:

```python
import taskledger
from taskledger import Task, TaskSummary, summarize_tasks


def test_public_names_are_declared():
    assert set(taskledger.__all__) == {
        "Task",
        "TaskSummary",
        "summarize_tasks",
    }


def test_summarize_tasks_through_supported_import():
    tasks = [
        Task("Viết API", completed=True),
        Task("Viết hướng dẫn"),
    ]

    assert summarize_tasks(tasks) == TaskSummary(total=2, completed=1)


def test_empty_input():
    assert summarize_tasks([]) == TaskSummary(total=0, completed=0)


def test_single_pass_iterator():
    tasks = iter([Task("Đóng gói", completed=True)])
    assert summarize_tasks(tasks) == TaskSummary(total=1, completed=1)
```

Sau khi lưu file và cài extra `test` như mục 4, chạy `python -m pytest tests/test_public_api.py`. Bốn test phải đạt mà không cần cơ sở dữ liệu; đây là đường kiểm thử hợp đồng bổ sung cho đoạn nghiệm thu trong sản phẩm mẫu.

Kiểm thử `__all__` là một hàng rào nhỏ cho danh sách tên đã chọn. Nó không kiểm chứng toàn bộ tính tương thích và không chứng minh các tên khác không thể truy cập. Khi thêm một API có chủ đích, cập nhật danh sách kỳ vọng cùng tài liệu là việc bình thường.

Có thể kiểm thử `_engine` trực tiếp để bao phủ thuật toán chi tiết. Điều đó không biến `_engine` thành public. Tuy nhiên, không nên để mọi kiểm thử chỉ import nội bộ rồi bỏ qua facade; khi tái cấu trúc, một phần kiểm thử triển khai sẽ cần thay đổi, còn kiểm thử hợp đồng nên tiếp tục đi qua giao diện được hỗ trợ.

Trong dự án `src` layout, hãy chạy kiểm thử với package đã được cài vào môi trường kiểm thử, chẳng hạn bằng cài đặt editable trong phát triển. Không sửa `sys.path` tùy tiện trong từng file test để che một lỗi cấu hình đóng gói. Kiểm thử phát hành cũng nên kiểm tra gói đã build có chứa đúng module và entry point cần thiết.

## 10. Đổi tên và tái cấu trúc mà không phá hợp đồng

### Khi thay đổi thật sự là nội bộ

Giả sử `_engine.py` được tách thành `_counting.py` và `_validation.py`. Nếu người dùng vẫn import cùng các tên, nhận cùng kiểu dữ liệu, hành vi và ngoại lệ đã công bố không đổi, đây có thể là tái cấu trúc nội bộ.

Dù vậy vẫn phải kiểm tra:

- Import trong mã nguồn và kiểm thử triển khai.
- Entry point CLI, đường dẫn nạp ứng dụng web, cấu hình worker.
- Tài liệu, ví dụ và plugin do dự án hỗ trợ.
- Cấu hình đóng gói hoặc tài nguyên được truy cập theo tên package.

Một tên có `_` không chứng minh nó không được nơi nào sử dụng. Nó chỉ cho biết chính sách hỗ trợ mong muốn.

### Khi một tên công khai cần đổi

Không nên xóa ngay một tên đang được người dùng sử dụng chỉ vì tên mới đẹp hơn. Một lộ trình thường dùng:

1. Thêm tên mới và giữ tên cũ trong giai đoạn chuyển tiếp.
2. Đánh dấu tên cũ không còn được khuyến nghị, nêu tên thay thế và phiên bản hoặc mốc dự kiến loại bỏ.
3. Phát cảnh báo phù hợp nếu dự án có cơ chế deprecation.
4. Cập nhật ví dụ và giữ kiểm thử cho đường chuyển tiếp.
5. Chỉ loại bỏ theo chính sách phát hành đã công bố.

Ví dụ hàm bọc tương thích:

```python
import warnings


def summarize(tasks):
    warnings.warn(
        "summarize() không còn được khuyến nghị; dùng summarize_tasks().",
        DeprecationWarning,
        stacklevel=2,
    )
    return summarize_tasks(tasks)
```

Đoạn này giả định `summarize_tasks` đã được định nghĩa hoặc import trong module đó. Đây là minh họa chuyển đổi từ một tên công khai cũ `summarize`, không phải một hàm cần thêm vào API mới của ví dụ. `DeprecationWarning` thường bị ẩn với người dùng cuối trong nhiều ngữ cảnh mặc định; cảnh báo không thay thế ghi chú phát hành và tài liệu chuyển đổi.

Alias trực tiếp có thể đủ khi chỉ cần giữ tên cũ, còn hàm bọc giúp phát cảnh báo và xử lý chuyển đổi tham số. Cần cân nhắc chữ ký, introspection và công cụ kiểu khi chọn giải pháp.

### Chú ý vị trí định nghĩa lớp

Re-export một lớp không tự đổi `__module__` của nó. Nếu lớp được định nghĩa trong `taskledger.models`, việc import lại từ `taskledger` không làm đường dẫn định nghĩa biến thành package gốc.

Điều này quan trọng với pickle và một số cơ chế lưu đường dẫn import. Chỉ giữ tên trên facade có thể chưa đủ để đọc dữ liệu đã lưu nếu module định nghĩa cũ biến mất. Nếu dự án có lưu đối tượng bằng những cơ chế này, cần kế hoạch tương thích hoặc chuyển đổi dữ liệu; không coi việc đổi module của lớp là tái cấu trúc vô hại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| `__init__.py` import toàn bộ mọi module, kể cả backend tùy chọn | Facade phụ thuộc vào toàn bộ hạ tầng, làm import nặng hoặc lỗi khi chưa cài driver | Chỉ re-export `Task`, `TaskSummary`, `summarize_tasks`; nạp backend tại bước khởi tạo sử dụng nó |
| Mọi tên đều có `_` nhưng tài liệu bắt người dùng import `_engine` | Chính sách hỗ trợ mâu thuẫn với nhu cầu thật, người gọi bị đẩy vào mã dễ đổi | Đưa chức năng cần dùng ra `api.py`, công bố đường import chuẩn và đổi ví dụ sang đường đó |
| Cho rằng `__all__` chặn import `_storage` hoặc bảo vệ dữ liệu nhạy cảm | Nhầm wildcard import với kiểm soát truy cập, có thể tạo cảm giác bảo mật giả | Dùng `__all__` để khai báo xuất tên; dùng quyền truy cập và quản lý bí mật thực sự cho dữ liệu, không đặt bí mật trong package rồi dựa vào `_` |
| Trả `sqlite3.Row` hoặc object driver qua API nghiệp vụ | Kiểu backend rò ra hợp đồng khiến người gọi phải đổi khi thay nơi lưu trữ | Chuyển hàng dữ liệu thành `Task` tại adapter; kiểm thử kiểu trả về qua API công khai |
| `_engine.py` dùng `from taskledger import Task` | Facade đang nạp `api` rồi `_engine` lại quay về facade chưa khởi tạo xong, có thể gây circular import | Sai: import qua facade; đúng: `from .models import Task`, giữ module kiểu không phụ thuộc lớp gọi |
| Đổi `_cli.py` thành `_commands.py` nhưng giữ `taskledger._cli:main` | Entry point lưu đường dẫn cũ nên lệnh đã cài không nạp được hàm | Cập nhật entry point thành `taskledger._commands:main` và import trong `__main__.py` thành `from ._commands import main`, cài/build lại rồi thử cả hai lối chạy CLI |
| Test chỉ gọi `_engine.count_tasks` | Test bỏ qua facade nên vẫn xanh khi `summarize_tasks` mất re-export | Thêm `from taskledger import summarize_tasks` vào test hợp đồng và xác nhận đầu ra, không chỉ test tuple nội bộ |
| Di chuyển lớp công khai rồi chỉ chạy unit test mới | Dữ liệu serialized và plugin có thể lưu đường dẫn định nghĩa cũ, không thấy trong test mới | Rà soát đường dẫn cũ, giữ module/alias tương thích hoặc chuyển đổi dữ liệu; thêm fixture cũ nếu dự án có dùng serialization |

## Bài thực hành

Bốn bài độc lập dưới đây đi từ chuẩn hóa tên đến thiết kế hợp đồng. Mỗi bài có thể giải riêng trên bản dự án thực hành, không cần kết quả của bài trước.

### Bài 1. Chuẩn hóa tên mà không nhầm vai trò

Đầu vào là đề xuất: distribution `taskledger-demo`, import package `taskledger`, module `TaskSummary.py`, lớp `task_summary`, hàm `SummarizeTasks`, biến danh sách `list` và hằng thời gian chờ `timeout = 3` (đơn vị giây). Dự án chưa phát hành nên chưa có người dùng phụ thuộc các tên này.

Đầu ra: một bảng tên cũ → tên mới cho cả bảy thành phần, một dòng import hợp lệ lấy lớp từ module đã sửa, và một câu giải thích vì sao không đổi tên distribution thành cú pháp import có dấu `-`.

### Bài 2. Phân biệt xuất tên với khả năng truy cập

Cho file `sample_api.py` độc lập:

```python
__all__ = ["parse_title"]


def parse_title(text: str) -> str:
    return text.strip()


def _normalize(text: str) -> str:
    return text.casefold()


def debug_title(text: str) -> str:
    return repr(text)
```

Hợp đồng chỉ hỗ trợ `parse_title`. Xét hai phiên tương tác mới: phiên A dùng `from sample_api import *`; phiên B dùng `from sample_api import _normalize, debug_title`.

Đầu ra: liệt kê tên nhận được ở phiên A, cho biết phiên B thành công hay thất bại và giải thích; viết hai khẳng định kiểm thử chứng minh hành vi mà không dùng `dir()` làm danh sách API được hỗ trợ. Nêu rõ tên nào không được cam kết dù import được.

### Bài 3. Sửa hướng import và kiểm chứng biên

Đầu vào là ba cạnh import của dự án: `taskledger.__init__` → `api`, `api` → `_engine` và `_engine` → `taskledger` để lấy `Task`; lớp `Task` thực ra được định nghĩa trong `models.py`, module này không import các module khác của dự án. Thuật toán thống kê có hợp đồng nhận `Iterable[Task]` và chỉ duyệt một lần.

Đầu ra: thay đúng một dòng import để bỏ cạnh quay về facade; viết hai test qua điểm import công khai của package: danh sách rỗng trả `TaskSummary(0, 0)` và iterator chứa một công việc hoàn tất trả `TaskSummary(1, 1)`. Test iterator phải xác nhận sau lời gọi không còn phần tử. Giải thích vì sao không chữa bằng cách chuyển mọi import vào thân hàm.

### Bài 4. Thiết kế mở rộng CSV không làm lộ writer

Bạn đang mở rộng `taskledger` với chức năng xuất báo cáo CSV. Nhóm thống nhất các yêu cầu sau:

- Tích hợp bên ngoài cần gọi một hàm `export_tasks_csv(tasks)` và nhận chuỗi CSV.
- Người gọi vẫn dùng `Task` đã công bố.
- Việc dùng hàm hay lớp ghi từng hàng và cách chuẩn bị bộ đệm là chi tiết có thể thay đổi; định dạng CSV quan sát được phải được xác định trong hợp đồng.
- Lệnh CLI xuất file bằng cách gọi giao diện dịch vụ, không gọi thẳng lớp ghi hàng.
- Không có yêu cầu hỗ trợ plugin ghi CSV trong giai đoạn này.

Hãy thực hiện trên bản dự án thực hành của bạn:

1. Đề xuất vị trí đặt hàm công khai và module triển khai nội bộ.
2. Chọn điểm import chuẩn, rồi liệt kê chính xác những tên cần re-export.
3. Nêu ít nhất ba hành vi đầu ra cần xác định trước khi gọi API là ổn định.
4. Viết hai ý tưởng kiểm thử qua điểm import công khai.
5. Giải thích vì sao đổi `_csv_writer.py` thành `_csv_backend.py` có thể không ảnh hưởng người gọi, nhưng đổi giá trị trả về từ `str` thành đường dẫn file lại có thể phá hợp đồng.

Không cần mở rộng bài thành một hệ thống plugin hoặc một lớp trừu tượng lớn khi yêu cầu hiện tại chỉ cần một chức năng xuất CSV.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

#### Bài 1

| Tên cũ | Tên đề xuất |
| --- | --- |
| Distribution `taskledger-demo` | Giữ `taskledger-demo` |
| Import package `taskledger` | Giữ `taskledger` |
| Module `TaskSummary.py` | `task_summary.py` |
| Lớp `task_summary` | `TaskSummary` |
| Hàm `SummarizeTasks` | `summarize_tasks` |
| Biến `list` | `tasks` |
| Hằng `timeout` | `DEFAULT_TIMEOUT_SECONDS` |

Import hợp lệ: `from taskledger.task_summary import TaskSummary`. Tên distribution thuộc hệ thống cài đặt, còn `taskledger` phải dùng được như định danh trong câu lệnh import. Tên biến mới tránh che built-in `list`; hằng số ghi đơn vị để giá trị `3` không bị hiểu nhầm là mili giây. Vì chưa phát hành, chưa cần giữ alias tên cũ; với tên đã công bố phải xét tương thích trước khi sửa.

#### Bài 2

Phiên A chỉ nhận `parse_title` do `__all__` liệt kê đúng một tên. Phiên B vẫn thành công vì import tường minh không bị `__all__` chặn; `_normalize` và `debug_title` đều không được hỗ trợ theo hợp đồng đã cho, dù một tên không có dấu `_`.

```python
namespace = {}
exec("from sample_api import *", namespace)
assert {name for name in namespace if name != "__builtins__"} == {
    "parse_title"
}

from sample_api import _normalize, debug_title

assert (_normalize("Ab"), debug_title("Ab")) == ("ab", "'Ab'")
```

`exec` ở đây chỉ là phép thử kiểm soát bằng chuỗi cố định để tách namespace của wildcard import, không phải cách tổ chức import trong ứng dụng và không chạy dữ liệu nhập từ người dùng. Kiểm thử thứ hai minh họa cơ chế truy cập, không biến hai hàm đó thành API công khai.

#### Bài 3

Sửa trong `_engine.py`: `from .models import Task`. Không import qua `taskledger` vì facade đang nạp chuỗi dependency có chính `_engine`.

```python
from taskledger import Task, TaskSummary, summarize_tasks


def test_empty_public_contract():
    assert summarize_tasks([]) == TaskSummary(0, 0)


def test_iterator_public_contract():
    tasks = iter([Task("Kiểm tra hợp đồng", completed=True)])
    assert summarize_tasks(tasks) == TaskSummary(1, 1)
    assert list(tasks) == []
```

Hai test đi qua facade nên phát hiện cả lỗi xuất tên lẫn hành vi thống kê sai ở biên. Import trì hoãn có chỗ dùng riêng, nhưng rải nó khắp nơi chỉ che phụ thuộc vòng và đẩy lỗi sang thời điểm gọi; lấy kiểu từ module nền mới xử lý nguyên nhân.

#### Bài 4

Một phương án hợp lý là đặt `export_tasks_csv` trong `api.py`, re-export từ `taskledger.__init__`, còn xử lý chi tiết trong `_csv_writer.py`. Người dùng viết:

```python
from taskledger import Task, export_tasks_csv
```

Các tên công khai của package gốc lúc này là `Task`, `TaskSummary`, `summarize_tasks` và `export_tasks_csv`. Không cần re-export lớp hoặc hàm ghi hàng nội bộ.

Hợp đồng CSV cần nói rõ thứ tự cột, tên cột, dấu phân cách, biểu diễn trạng thái hoàn tất, cách xử lý tiêu đề chứa dấu phẩy hoặc xuống dòng, đầu vào rỗng và quy ước xuống dòng. Vì kết quả là `str`, mã hóa byte khi ghi file thuộc bước khác; nếu API chuyển sang trả `bytes`, encoding sẽ trở thành một phần của hợp đồng đó.

Hai kiểm thử tối thiểu có thể là xuất một danh sách có cả công việc hoàn tất/chưa hoàn tất và xuất tiêu đề chứa dấu phẩy. Kiểm thử nên xác nhận giá trị CSV đúng theo quy ước đã chọn, không chỉ kiểm tra chuỗi không rỗng. Có thể thêm trường hợp iterable một lần nếu API công bố hỗ trợ nó.

Chẳng hạn chọn cột `title,completed`, dấu phẩy, trạng thái `true`/`false` viết thường và kết thúc dòng bằng `\n`. Với `Task("Viết, sửa", True)`, kết quả phải là `title,completed\n"Viết, sửa",true\n`; với đầu vào rỗng, kết quả là `title,completed\n`. Dùng quy tắc quoting của module `csv` thay vì nối chuỗi thủ công, vì tiêu đề có thể chứa dấu phẩy hoặc xuống dòng. Đây là một lựa chọn hợp đồng cụ thể để viết test, không phải mọi API CSV đều bắt buộc cùng quy ước.

Đổi tên writer là thay đổi nội bộ nếu API và mọi điểm tích hợp vẫn hoạt động. Trả đường dẫn thay vì chuỗi CSV làm người gọi phải đổi cả cách sử dụng lẫn trách nhiệm quản lý file, vì vậy không thể coi đó là thay đổi triển khai đơn thuần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cài distribution `taskledger-demo` không dẫn tới câu lệnh `import taskledger-demo`?
2. Nếu thêm `_engine` vào `taskledger.__all__`, module đó có tự trở thành API ổn định hoặc được bảo vệ khỏi truy cập không?
3. `_value`, `__value` trong thân lớp và `__iter__` khác nhau thế nào về mục đích đặt tên?
4. Vì sao re-export `Task` tại package gốc chưa đủ bảo đảm dữ liệu pickle cũ đọc được sau khi xóa `models.py`?
5. `_cli.main` là triển khai nội bộ thì có thể đổi tên file mà không sửa cấu hình entry point không? Hợp đồng mà người dùng CLI quan sát là gì?
6. Điều gì xảy ra nếu `__init__.py` bắt buộc kết nối cơ sở dữ liệu ngay khi import? Vì sao chuyển nó vào vòng đời ứng dụng tốt hơn?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Distribution là tên dùng để cài và quản lý metadata; import package là tên mã nguồn cung cấp và phải dùng được trong cú pháp import. Hai tên không có quan hệ một-một bắt buộc, nên phải tra đường import dự án công bố, ở đây là `taskledger`.
2. Không. Nếu tên `_engine` được giải quyết hợp lệ, `__all__` chỉ làm nó được đưa vào namespace qua wildcard import. Chính sách hỗ trợ vẫn phải được công bố riêng; import tường minh và quyền truy cập dữ liệu không được kiểm soát bằng danh sách này.
3. `_value` là quy ước nội bộ. `__value` trong lớp kích hoạt name mangling để giảm va chạm với lớp con, không bảo mật thuộc tính. `__iter__` là tên giao thức đặc biệt đã được Python định nghĩa, không phải cách tự tạo tên private mạnh hơn.
4. Re-export không đổi `Task.__module__`; dữ liệu có thể lưu đường dẫn `taskledger.models.Task`. Khi xóa module định nghĩa, bộ đọc không tìm được lớp theo đường cũ dù `from taskledger import Task` vẫn chạy. Cần giữ đường tương thích hoặc kế hoạch chuyển đổi dữ liệu.
5. Không, cấu hình vẫn trỏ vào đường import cũ nên lệnh đã cài có thể lỗi. Nội bộ được phép thay nhưng dự án phải cập nhật entry point và cài/build lại; tên lệnh, tùy chọn, đầu ra và mã thoát là phần hợp đồng CLI người dùng dựa vào.
6. Import để chạy test hoặc nạp CLI cũng sẽ đòi cơ sở dữ liệu sẵn sàng, có thể lỗi trước khi dùng chức năng cần lưu trữ. Khởi tạo ở hàm/vòng đời rõ ràng cho phép truyền cấu hình, quản lý đóng kết nối và chạy phần API thuần mà không phụ thuộc hạ tầng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi riêng tên distribution, import package và CLI trong hướng dẫn, với lệnh cài và import không lẫn vai trò.
- [ ] Đối chiếu tên mới với trách nhiệm, quy ước và đơn vị dữ liệu; không còn biến che built-in hoặc module top-level trùng dependency đang dùng.
- [ ] Lập danh sách người dùng thực sự của mỗi tên mới để quyết định public hay internal, không công khai mọi helper để dự phòng.
- [ ] Công bố điểm import chuẩn cùng đầu vào, đầu ra, kiểu dữ liệu, ngoại lệ và hành vi iterator của API.
- [ ] Đối chiếu `__all__`, re-export và ví dụ sử dụng với danh sách hỗ trợ; không hướng dẫn người dùng gọi private path ngoài chính sách.
- [ ] Rà kiểu trả về, ngoại lệ và callback để không lộ driver/backend khi hợp đồng chỉ yêu cầu kiểu nghiệp vụ.
- [ ] Kiểm tra hướng import nội bộ không quay về facade và module kiểu dữ liệu không phụ thuộc CLI, HTTP hay backend.
- [ ] Xác nhận import package không mở kết nối, gọi HTTP, khởi chạy server hoặc bắt buộc biến môi trường triển khai ngoài dự kiến.
- [ ] Có test qua import công khai cho đầu vào thông thường, đầu vào rỗng và iterator một lần, với giá trị đầu ra được đối chiếu cụ thể.
- [ ] Khi đổi tên, rà và kiểm chứng lại entry point CLI, đường nạp web/worker, ví dụ và plugin được hỗ trợ sau khi cài/build lại.
- [ ] Khi di chuyển lớp công khai hoặc bỏ tên cũ, kiểm tra đường dẫn serialized nếu có và kế hoạch tương thích/deprecation trước khi xóa.

## Ghi nhớ

Một cấu trúc tốt không phải cấu trúc có nhiều thư mục nhất. Đó là cấu trúc giúp người sử dụng biết nên bắt đầu ở đâu, đồng thời cho phép nhóm phát triển thay phần triển khai mà không làm thay đổi những điều đã cam kết.

## Tài liệu tham khảo

- [PEP 8: Naming Conventions và Public and Internal Interfaces](https://peps.python.org/pep-0008/)
  Tra quy ước đặt tên, dấu gạch dưới và cách xác định giao diện công khai, nội bộ trong mã Python.
- [Python Tutorial: Modules](https://docs.python.org/3/tutorial/modules.html)
  Tra import, package, đường tìm module và tác dụng của `__all__` trong wildcard import.
- [Python Tutorial: Private Variables](https://docs.python.org/3/tutorial/classes.html#private-variables)
  Tra cơ chế name mangling trong lớp và giới hạn của khái niệm thuộc tính private trong Python.
- [Python Packaging User Guide: Distribution package vs. import package](https://packaging.python.org/en/latest/discussions/distribution-package-vs-import-package/)
  Tra sự khác biệt giữa tên gói cài đặt và tên package dùng trong câu lệnh import.
- [Setuptools: Package Discovery and Namespace Packages](https://setuptools.pypa.io/en/latest/userguide/package_discovery.html)
  Tra cách tìm package trong `src` layout và cấu hình phân biệt regular package với namespace package.
