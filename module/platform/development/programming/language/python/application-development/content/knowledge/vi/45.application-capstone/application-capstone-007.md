# Tích hợp thư viện miền có kiểu với CLI và API của nhánh Flask, Django hoặc FastAPI đã chọn

> **Trọng tâm bài học:** Tích hợp cùng một thư viện miền có kiểu qua CLI và một adapter FastAPI, giữ nguyên ý nghĩa kế hoạch và mã lỗi khi đổi giao diện. **Nguyên tắc cốt lõi:** Quy tắc nghiệp vụ chỉ nằm trong lõi dùng chung; mỗi adapter chỉ chuyển đổi đầu vào, gọi ca sử dụng và dịch đầu ra hoặc ngoại lệ theo giao thức của mình.

## Mục tiêu học tập

- Thiết kế thư viện miền có kiểu độc lập với framework, cách nhập liệu và cách xuất JSON.
- Tích hợp một ca sử dụng từ CLI và adapter FastAPI mà không sao chép quy tắc.
- Phân biệt lỗi hình dạng đầu vào, lỗi nghiệp vụ và lỗi lập trình qua mã lỗi và vị trí phát sinh.
- Lắp ráp `TaskSource` từ bên ngoài ca sử dụng, không để thư viện miền tự tìm dịch vụ.
- Đối chiếu kết quả hai giao diện bằng fixture tĩnh, phép tính phút và hợp đồng dự kiến.

## 1. Bối cảnh và lựa chọn nhánh

Trong đồ án ứng dụng Python tổng hợp, có hai giao diện không có nghĩa là có hai bộ nghiệp vụ. CLI nhận chuỗi đối số, API nhận dữ liệu theo hợp đồng HTTP, nhưng cả hai cần gọi cùng một ca sử dụng, tuân thủ cùng quy tắc và diễn giải cùng kết quả.

Bài này chọn **FastAPI** làm nhánh web duy nhất. Không xây thêm adapter Flask hoặc Django. Tình huống là ứng dụng hư cấu **Sổ Việc Mộc**, do nhóm đồ án tự thiết kế, có chức năng xem trước một kế hoạch làm việc từ danh sách công việc mẫu. Chức năng chỉ tính toán, không sửa công việc, không gửi thông báo và không lưu kế hoạch.

**Phạm vi minh họa:** cú pháp Python 3.12, FastAPI tương thích Pydantic 2. Các đường dẫn mã và đoạn Python bên dưới là bản thiết kế trong tài liệu, không phải các tệp ứng dụng đã được tạo hay mã đã được thực thi. Không cần khởi động máy chủ, cài gói, gửi dữ liệu đến dịch vụ hoặc chạy bộ kiểm thử để học bài này. Mọi kết quả đều được suy ra từ dữ liệu tĩnh đã cho, không phải báo cáo chạy thành công.

## 2. Chốt một lát cắt nghiệp vụ trước khi nối giao diện

### 2.1. Đề bài của Sổ Việc Mộc

Người dùng chọn từ một đến năm mã công việc và cho biết quỹ thời gian tính bằng phút. Hệ thống trả về danh sách mã theo đúng thứ tự đã chọn, tổng phút dự kiến và số phút còn lại.

Quy tắc của ca sử dụng `preview_plan`:

1. Mã có đúng dạng `T-` và ba chữ số ASCII, ví dụ `T-101`. Không tự sửa chữ thường, bỏ khoảng trắng hay bổ sung tiền tố.
2. Chọn từ 1 đến 5 công việc, không lặp mã.
3. Mọi mã phải có trong nguồn công việc mẫu.
4. Mọi công việc được chọn phải đang mở, tức `open`; công việc `done` không được đưa vào kế hoạch.
5. Quỹ thời gian là số nguyên từ 1 đến 480 phút, không nhận giá trị Boolean.
6. Tổng thời lượng không vượt quỹ thời gian. Bằng quỹ là hợp lệ, còn lại bằng 0.
7. Kết quả không làm đổi trạng thái, thời lượng hay thứ tự của dữ liệu nguồn.

Đây là phép xem trước, **không phải** thuật toán tự chọn công việc vừa quỹ. Nếu danh sách vượt quỹ, hệ thống từ chối thay vì tự bỏ công việc cuối hoặc tự sắp xếp lại.

### 2.2. Bộ dữ liệu mẫu duy nhất

| Mã | Tiêu đề hư cấu | Thời lượng, phút | Trạng thái |
|---|---|---:|---|
| T-101 | Soạn mô tả buổi học | 30 | open |
| T-102 | Rà soát slide | 45 | open |
| T-103 | Sắp xếp tài liệu | 15 | done |
| T-104 | Viết ghi chú tổng kết | 20 | open |

Không có ngày hiện tại, người dùng thật, dữ liệu ngoài hay trạng thái nền cần tra cứu. Với `T-101`, `T-102` và quỹ 90 phút:

```text
used_minutes      = 30 + 45 = 75
remaining_minutes = 90 - 75 = 15
```

Danh sách đảo thành `T-102`, `T-101` vẫn có tổng 75 phút nhưng đầu ra phải giữ thứ tự đảo đó. Thứ tự là một phần hợp đồng, không phải chi tiết triển khai tùy ý.

## 3. Kiến trúc: hai cổng vào, một ca sử dụng

```mermaid
flowchart LR
    Argv["Đối số CLI"] --> CLI["Adapter CLI: argparse và TaskId"]
    Body["Body JSON"] --> API["Adapter FastAPI: DTO và TaskId"]
    CLI --> Service["PreviewService.preview"]
    API --> Service
    Service --> Source["TaskSource: tìm Task hoặc None"]
    Memory["MemoryTasks: fixture chỉ đọc"] -. "hiện thực cổng" .-> Source
    Service --> Rules["build_plan: kiểm tra quy tắc"]
    Rules --> Plan["Plan: kết quả miền"]
    Plan --> Payload["plan_payload: dữ liệu công khai"]
    Payload --> Output["CLI stdout hoặc API PlanOut"]
```

`PreviewService` tìm công việc theo mã rồi gọi hàm miền `build_plan`. `TaskSource` mô tả điều mà dịch vụ cần, không mô tả toàn bộ cơ sở dữ liệu. `MemoryTasks` là nguồn đọc từ fixture trong bộ nhớ.

Cấu trúc khái niệm của một package:

```text
src/moc_tasks/
    __init__.py
    domain.py          # Kiểu miền, lỗi miền, quy tắc lập kế hoạch
    application.py     # Ca sử dụng và cổng TaskSource
    fixtures.py        # Dữ liệu hư cấu và adapter nguồn đọc
    presentation.py    # Chuyển Plan thành dữ liệu JSON có kiểu
    cli.py             # argparse, stdout, stderr, exit code
    api.py             # DTO Pydantic, Depends, ánh xạ HTTP
```

Đây là sơ đồ tổ chức, không phải yêu cầu tạo cây thư mục trong lượt học. Hướng import cần đi từ ngoài vào trong:

| Thành phần | Được phụ thuộc | Không được phụ thuộc |
|---|---|---|
| `domain.py` | Thư viện chuẩn | FastAPI, Pydantic, argparse, phiên DB |
| `application.py` | Miền, `Protocol` | CLI, route HTTP, fixture cụ thể |
| `fixtures.py` | Kiểu miền | CLI hoặc API |
| `presentation.py` | Kết quả miền, `TypedDict` | Framework web |
| CLI và API | Ca sử dụng, bộ lắp ráp, trình bày | Nội bộ riêng của adapter còn lại |

Không có mũi tên CLI gọi HTTP API. Nếu CLI chỉ gọi API qua mạng thì nó không minh họa việc hai adapter cùng tích hợp một thư viện miền trong tiến trình của mình.

## 4. Thiết kế thư viện miền có kiểu

### 4.1. Kiểu là hợp đồng lập trình, không phải phép kiểm tra tự động

Chú thích kiểu giúp mô tả tham số và kết quả. Python không tự cưỡng chế mọi chú thích đó khi chạy, nên các điều kiện nghiệp vụ vẫn cần mã kiểm tra rõ ràng. `Protocol` mô tả khả năng theo cấu trúc cho bộ kiểm tra kiểu, không biến một đối tượng bất kỳ thành nguồn dữ liệu hợp lệ. Xem [tài liệu chính thức về typing](https://docs.python.org/3.12/library/typing.html).

Trong ví dụ này, `TaskId` là một đối tượng giá trị nhỏ thay vì chuỗi không phân biệt. `TaskStatus` giới hạn các trạng thái có nghĩa. `Task` và `Plan` là dataclass đóng băng. `frozen=True` ngăn phép gán trường thông thường, không phải cơ chế bất biến sâu cho mọi đối tượng lồng bên trong; ví dụ dùng chuỗi, số và tuple để tránh danh sách có thể bị sửa. Xem [dataclasses và frozen instances](https://docs.python.org/3.12/library/dataclasses.html#frozen-instances).

### 4.2. Mã miền minh họa

Đoạn này tương ứng về mặt thiết kế với `domain.py`:

```python
from dataclasses import dataclass
from enum import Enum
import re
from typing import ClassVar


class PlanningError(ValueError):
    code: ClassVar[str] = "planning_error"


class InvalidPlan(PlanningError):
    code: ClassVar[str] = "invalid_plan"


class TaskMissing(PlanningError):
    code: ClassVar[str] = "task_not_found"


class TaskClosed(PlanningError):
    code: ClassVar[str] = "task_closed"


class CapacityExceeded(PlanningError):
    code: ClassVar[str] = "capacity_exceeded"


@dataclass(frozen=True)
class TaskId:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise InvalidPlan("Mã công việc phải là chuỗi.")
        if re.fullmatch(r"T-[0-9]{3}", self.value) is None:
            raise InvalidPlan("Mã công việc phải có dạng T-123.")


class TaskStatus(str, Enum):
    OPEN = "open"
    DONE = "done"


@dataclass(frozen=True)
class Task:
    task_id: TaskId
    title: str
    estimate_minutes: int
    status: TaskStatus

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, TaskId):
            raise InvalidPlan("Công việc cần một TaskId hợp lệ.")
        if not isinstance(self.title, str) or not self.title.strip():
            raise InvalidPlan("Tiêu đề công việc không được rỗng.")
        if type(self.estimate_minutes) is not int:
            raise InvalidPlan("Thời lượng công việc phải là số nguyên.")
        if not 1 <= self.estimate_minutes <= 480:
            raise InvalidPlan("Thời lượng công việc phải từ 1 đến 480 phút.")
        if not isinstance(self.status, TaskStatus):
            raise InvalidPlan("Trạng thái công việc không hợp lệ.")


@dataclass(frozen=True)
class Plan:
    task_ids: tuple[TaskId, ...]
    capacity_minutes: int
    used_minutes: int

    @property
    def remaining_minutes(self) -> int:
        return self.capacity_minutes - self.used_minutes


def build_plan(tasks: tuple[Task, ...], capacity_minutes: int) -> Plan:
    if type(capacity_minutes) is not int or not 1 <= capacity_minutes <= 480:
        raise InvalidPlan("Quỹ phút phải là số nguyên từ 1 đến 480.")
    if not 1 <= len(tasks) <= 5:
        raise InvalidPlan("Chọn từ 1 đến 5 công việc.")

    task_ids = tuple(task.task_id for task in tasks)
    if len(set(task_ids)) != len(task_ids):
        raise InvalidPlan("Danh sách không được lặp mã công việc.")
    if any(task.status is not TaskStatus.OPEN for task in tasks):
        raise TaskClosed("Kế hoạch chỉ nhận công việc đang mở.")

    used_minutes = sum(task.estimate_minutes for task in tasks)
    if used_minutes > capacity_minutes:
        raise CapacityExceeded("Tổng phút vượt quỹ thời gian.")

    return Plan(
        task_ids=task_ids,
        capacity_minutes=capacity_minutes,
        used_minutes=used_minutes,
    )
```

Các quyết định đáng chú ý:

- `TaskId("T-101")` và `TaskId("T-101")` so sánh bằng nhau theo giá trị, nên tập hợp phát hiện được mã lặp. Không dùng địa chỉ đối tượng để so sánh.
- Kiểm tra `type(... ) is int` là lựa chọn có chủ ý của hợp đồng để không nhận `True` như một phút.
- `remaining_minutes` được tính từ hai giá trị gốc, không lưu thêm một trường có thể mâu thuẫn với chúng.
- `build_plan` không đọc đồng hồ, biến môi trường, tệp hoặc mạng. Cùng đầu vào cho cùng kết quả.
- `Plan` là kiểu đầu ra do hàm miền tạo. Không dùng việc dựng trực tiếp `Plan` như một cách xác thực đầu vào từ giao diện.
- Lỗi mang ý nghĩa nghiệp vụ và mã ổn định. Không có `HTTPException`, exit code hay thao tác `print` trong miền.

Không cần đưa mọi thứ vào class dịch vụ. Hàm thuần giữ phần tính toán dễ đọc; đối tượng dịch vụ chỉ cần khi phải nhận một phụ thuộc như nguồn công việc.

## 5. Ca sử dụng và cổng dữ liệu

### 5.1. Cổng nhỏ vừa đủ

Đoạn thiết kế cho `application.py`:

```python
from typing import Protocol

from .domain import Plan, Task, TaskId, TaskMissing, build_plan


class TaskSource(Protocol):
    def find(self, task_id: TaskId) -> Task | None:
        ...


class PreviewService:
    def __init__(self, source: TaskSource) -> None:
        self._source = source

    def preview(
        self,
        task_ids: tuple[TaskId, ...],
        capacity_minutes: int,
    ) -> Plan:
        selected: list[Task] = []
        for task_id in task_ids:
            task = self._source.find(task_id)
            if task is None:
                raise TaskMissing(
                    "Không tìm thấy công việc trong bộ dữ liệu mẫu."
                )
            selected.append(task)
        return build_plan(tuple(selected), capacity_minutes)
```

Không để `find` trả về `dict`, `Any` hoặc đối tượng ORM có thể cần phiên DB còn mở. Cổng này trả về `Task | None`: đã tìm thấy một giá trị miền hoàn chỉnh hoặc không tìm thấy.

Nếu sau này đổi nguồn dữ liệu, adapter mới phải chuyển dữ liệu lưu trữ thành `Task` trước khi trả qua cổng. Không sửa ca sử dụng để hiểu row SQL, tên cột hay DTO HTTP. Bài hiện tại chưa xây adapter cơ sở dữ liệu, tác vụ nền hoặc quy trình phát hành; chúng không cần thiết cho lát cắt tích hợp này.

**Thứ tự lỗi trong bản thiết kế:** adapter kiểm tra hình dạng và dựng các `TaskId`; dịch vụ tìm từng mã theo thứ tự; sau khi tìm đủ, `build_plan` kiểm tra quỹ phút, số lượng, mã lặp, trạng thái rồi tổng thời lượng. Nếu dữ liệu đồng thời sai nhiều điều kiện, thứ tự này quyết định lỗi đầu tiên. Các ca đối chiếu bên dưới chỉ cố ý làm sai một điều kiện để không nhập nhằng nguyên nhân.

### 5.2. Nguồn đọc dùng fixture tĩnh

Đoạn thiết kế cho `fixtures.py`:

```python
from .domain import Task, TaskId, TaskStatus


FIXTURE_TASKS: tuple[Task, ...] = (
    Task(TaskId("T-101"), "Soạn mô tả buổi học", 30, TaskStatus.OPEN),
    Task(TaskId("T-102"), "Rà soát slide", 45, TaskStatus.OPEN),
    Task(TaskId("T-103"), "Sắp xếp tài liệu", 15, TaskStatus.DONE),
    Task(TaskId("T-104"), "Viết ghi chú tổng kết", 20, TaskStatus.OPEN),
)


class MemoryTasks:
    def __init__(self, rows: tuple[Task, ...] = FIXTURE_TASKS) -> None:
        self._rows = rows

    def find(self, task_id: TaskId) -> Task | None:
        return next(
            (task for task in self._rows if task.task_id == task_id),
            None,
        )
```

`MemoryTasks` không cần kế thừa `TaskSource`: chữ ký `find` phù hợp là đủ cho hợp đồng cấu trúc. Dữ liệu mẫu có mã duy nhất; tính duy nhất của nguồn là tiền điều kiện của adapter, không được âm thầm suy ra từ một tập dữ liệu bất kỳ.

Mỗi lần lắp ráp có thể tạo một `MemoryTasks` mới vì dữ liệu ít và chỉ đọc. CLI và API không chia sẻ tiến trình hay bộ nhớ. Chúng có cùng kết quả vì nhận cùng fixture và cùng quy tắc, không phải vì có một biến toàn cục đồng bộ hai bên.

## 6. Hợp đồng đầu ra dùng chung, không rò kiểu framework

Một adapter cần chuyển đối tượng miền thành kiểu có thể xuất JSON. Làm tường minh giúp tránh phụ thuộc vô tình vào tên trường nội bộ hoặc cơ chế serialize của một framework.

Đoạn thiết kế cho `presentation.py`:

```python
from typing import TypedDict

from .domain import Plan


class PlanPayload(TypedDict):
    task_ids: list[str]
    capacity_minutes: int
    used_minutes: int
    remaining_minutes: int


def plan_payload(plan: Plan) -> PlanPayload:
    return {
        "task_ids": [task_id.value for task_id in plan.task_ids],
        "capacity_minutes": plan.capacity_minutes,
        "used_minutes": plan.used_minutes,
        "remaining_minutes": plan.remaining_minutes,
    }
```

`TypedDict` hỗ trợ mô tả cấu trúc cho công cụ phân tích kiểu, không tự xác thực dữ liệu khi chạy. Đây là phép chuyển từ `Plan` đáng tin cậy ra ngoài, không phải một parser cho dữ liệu ngoài đi vào. [Tài liệu typing](https://docs.python.org/3.12/library/typing.html#typing.TypedDict) phân biệt rõ vai trò chú thích kiểu này.

Hợp đồng thành công dự kiến của ca mẫu:

```json
{
  "task_ids": ["T-101", "T-102"],
  "capacity_minutes": 90,
  "used_minutes": 75,
  "remaining_minutes": 15
}
```

Thứ tự các khóa JSON không có ý nghĩa nghiệp vụ. Thứ tự phần tử của `task_ids` có ý nghĩa. Không so sánh hai tài liệu JSON chỉ bằng thứ tự khóa hoặc khoảng trắng.

## 7. Adapter CLI: chuyển đổi ở rìa, gọi dịch vụ ở giữa

CLI có bốn trách nhiệm: phân tích đối số, dựng kiểu miền, gọi ca sử dụng và trình bày kết quả hoặc lỗi. Nó không tự cộng phút hay đọc trực tiếp trạng thái của từng công việc.

Đoạn thiết kế cho `cli.py`:

```python
import argparse
from collections.abc import Sequence
import json
import sys

from .application import PreviewService
from .domain import PlanningError, TaskId
from .fixtures import MemoryTasks
from .presentation import plan_payload


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="moc-tasks", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", allow_abbrev=False)
    plan.add_argument("task_ids", nargs="*")
    plan.add_argument("--capacity", type=int, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    # Namespace là ranh giới động; cấu hình parser quyết định hai trường này.
    raw_ids: list[str] = args.task_ids
    capacity: int = args.capacity
    service = PreviewService(MemoryTasks())

    try:
        task_ids = tuple(TaskId(raw_id) for raw_id in raw_ids)
        result = service.preview(task_ids, capacity)
    except PlanningError as exc:
        error = {"code": exc.code, "message": str(exc)}
        print(json.dumps(error, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(plan_payload(result), ensure_ascii=False, sort_keys=True))
    return 0
```

Đây chỉ là mã để đọc. Không có thao tác chạy CLI trong bài. Nếu được triển khai ở giai đoạn khác, entry point đóng vai trò lấy số nguyên do `main` trả về làm exit code; không đặt `parse_args` ở cấp module gây phân tích đối số ngay lúc import.

### Hợp đồng CLI dự kiến

Đầu vào tĩnh được biểu diễn bằng mảng `argv`, không phải lệnh yêu cầu thực thi:

```json
["plan", "T-101", "T-102", "--capacity", "90"]
```

- Thành công: exit code `0`, một đối tượng JSON trên `stdout`, `stderr` rỗng.
- Lỗi nghiệp vụ: exit code `1`, `stdout` rỗng, một đối tượng `code`/`message` trên `stderr`.
- Sai cú pháp CLI, như thiếu `--capacity` hoặc không chuyển được thành số nguyên: `argparse` kết thúc với code `2`, thông báo sử dụng trên `stderr`. Không hứa thông báo đó là JSON.
- Trợ giúp do `argparse` quản lý là trường hợp riêng, không phải lỗi nghiệp vụ.

`argparse` phụ trách đọc đối số và báo lỗi cú pháp; tài liệu chính thức mô tả [hành vi thoát với code 2](https://docs.python.org/3.12/library/argparse.html#argparse.ArgumentParser.error). Quy ước code `1` và payload lỗi JSON ở đây là quyết định riêng của ứng dụng.

`nargs="*"` cho phép danh sách trống đi tới miền để nhận đúng `invalid_plan`; nó không có nghĩa là kế hoạch trống được phép. Chuyển chuỗi `"90"` thành số nguyên là trách nhiệm giao diện; giới hạn `1..480` là quy tắc miền nên không sao chép vào parser.

Không bắt `Exception` chung rồi báo mọi lỗi thành `invalid_plan`. Lỗi lập trình hoặc sai fixture không được giả thành lỗi do người dùng lựa chọn công việc.

## 8. Adapter FastAPI: DTO khác với mô hình miền

### 8.1. Hợp đồng đầu vào

Ca sử dụng được biểu diễn bằng thao tác khái niệm `POST /plans/preview`. Chọn POST để mang một đối tượng đầu vào có cấu trúc; thao tác này **không tạo tài nguyên kế hoạch**, nên kết quả thành công là `200`, không phải `201`. Bài chỉ mô tả đường dẫn và dữ liệu, không có địa chỉ máy chủ hay thao tác gửi HTTP.

DTO đầu vào có hai trường bắt buộc:

| Trường | Kiểu JSON | Sau biên API |
|---|---|---|
| `task_ids` | Mảng chuỗi | Tuple các `TaskId` |
| `capacity_minutes` | Số nguyên | `int` theo quỹ phút miền |

DTO không cho phép trường thừa. `StrictInt` tránh ép chuỗi số hoặc Boolean thành số nguyên; `StrictStr` giữ mỗi mã là chuỗi. Đây là lựa chọn hợp đồng đầu vào, không phải quy tắc tính kế hoạch. Tham khảo [strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/) và [cấu hình extra của Pydantic](https://docs.pydantic.dev/latest/api/config/#pydantic.config.ConfigDict.extra).

### 8.2. Mã adapter minh họa

Đoạn thiết kế cho `api.py`:

```python
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

from .application import PreviewService
from .domain import (
    CapacityExceeded,
    PlanningError,
    TaskClosed,
    TaskId,
    TaskMissing,
)
from .fixtures import MemoryTasks
from .presentation import plan_payload


class PreviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_ids: list[StrictStr]
    capacity_minutes: StrictInt


class PlanOut(BaseModel):
    task_ids: list[str]
    capacity_minutes: int
    used_minutes: int
    remaining_minutes: int


def provide_service() -> PreviewService:
    return PreviewService(MemoryTasks())


def http_status(error: PlanningError) -> int:
    if isinstance(error, TaskMissing):
        return 404
    if isinstance(error, (TaskClosed, CapacityExceeded)):
        return 409
    return 422


def create_app() -> FastAPI:
    app = FastAPI(title="Sổ Việc Mộc - bản thiết kế")

    @app.post("/plans/preview", response_model=PlanOut, status_code=200)
    def preview_plan(
        body: PreviewBody,
        service: Annotated[PreviewService, Depends(provide_service)],
    ) -> PlanOut:
        try:
            task_ids = tuple(TaskId(raw_id) for raw_id in body.task_ids)
            plan = service.preview(task_ids, body.capacity_minutes)
        except PlanningError as exc:
            raise HTTPException(
                status_code=http_status(exc),
                detail={"code": exc.code, "message": str(exc)},
            ) from exc
        return PlanOut(**plan_payload(plan))

    return app
```

Các điểm nối cần hiểu:

1. `PreviewBody` thuộc adapter. Miền không import lớp này. FastAPI dùng mô hình Pydantic để nhận và xác thực phần body theo [Request Body](https://fastapi.tiangolo.com/tutorial/body/).
2. `TaskId(raw_id)` vẫn thực thi kiểm tra định dạng miền; một chuỗi có kiểu đúng chưa chắc là mã đúng.
3. `Depends(provide_service)` nhận hàm cung cấp, không gọi hàm sẵn thành `Depends(provide_service())`. `Annotated` giữ kiểu `PreviewService` rõ ràng cho người đọc. Đây là cách khai báo trong [Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/).
4. `http_status` là phép dịch lỗi của adapter. Mã `409` cho trạng thái không phù hợp hoặc vượt quỹ là quyết định thiết kế của Sổ Việc Mộc, không phải FastAPI tự suy ra nghiệp vụ.
5. `HTTPException` kết thúc nhánh xử lý lỗi và tạo phản hồi lỗi; không trả một đối tượng lỗi trong luồng thành công `200`. Xem [Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/).
6. `PlanOut` là DTO đầu ra, tách khỏi `Plan`. `response_model` mô tả, kiểm tra và giới hạn hình dạng dữ liệu đầu ra theo [Response Model](https://fastapi.tiangolo.com/tutorial/response-model/). Nó không thay thế quy tắc tổng phút của miền.

Hàm route dùng `def` vì lát cắt này chỉ đọc tuple và tính toán ngắn, không có I/O bất đồng bộ. Không thêm `async` chỉ để tên hàm trông giống ứng dụng web. Nếu một giai đoạn khác thay cổng bằng I/O bất đồng bộ, cần thiết kế lại nhất quán chữ ký cổng và ca sử dụng; không đặt một lời gọi I/O đồng bộ chặn lâu vào giữa hàm bất đồng bộ rồi coi là đã giải quyết.

`provide_service` ở đây tạo nguồn fixture mới cho mỗi lần phụ thuộc được giải quyết. Không có phiên DB, kết nối mạng hay tài nguyên cần đóng. Không đưa vào mẫu một dependency `yield` rỗng chỉ cho đủ khuôn. Khi thực sự có tài nguyên, vòng đời của nó là trách nhiệm của điểm lắp ráp bên ngoài thư viện miền.

## 9. Giữ nghĩa lỗi giống nhau nhưng tôn trọng từng giao diện

Hai giao diện không cần có cùng byte đầu ra. Chúng cần có cùng kết quả nghiệp vụ sau khi đã chuyển đổi đầu vào hợp lệ về cùng kiểu.

| Tình huống | Mã miền | CLI | API dự kiến |
|---|---|---|---|
| Kế hoạch hợp lệ | Không có lỗi | Code 0, JSON ở stdout | 200, `PlanOut` |
| Mã đúng dạng nhưng không có | `task_not_found` | Code 1, JSON lỗi ở stderr | 404 |
| Chọn công việc đã xong | `task_closed` | Code 1, JSON lỗi ở stderr | 409 |
| Tổng thời lượng vượt quỹ | `capacity_exceeded` | Code 1, JSON lỗi ở stderr | 409 |
| Quỹ ngoài phạm vi, mã sai dạng, danh sách rỗng hoặc lặp | `invalid_plan` | Code 1, JSON lỗi ở stderr | 422 |
| Cú pháp đối số CLI sai | Không vào miền | Code 2, thông báo argparse | Không áp dụng |
| Body API sai kiểu hoặc thiếu trường | Không vào miền | Không áp dụng | 422, lỗi xác thực của framework |

Ví dụ lỗi miền được adapter API bọc trong `detail`:

```json
{
  "detail": {
    "code": "capacity_exceeded",
    "message": "Tổng phút vượt quỹ thời gian."
  }
}
```

Cũng lỗi đó qua CLI có đối tượng ở `stderr`:

```json
{
  "code": "capacity_exceeded",
  "message": "Tổng phút vượt quỹ thời gian."
}
```

Lỗi xác thực body mặc định của FastAPI không được adapter trên chuẩn hóa thành cấu trúc này. Không ghi tài liệu rằng “mọi lỗi 422 đều có `detail.code`”. Với lỗi hình dạng body, chỉ chốt status và vị trí trường sai cho bài đối chiếu, không đóng đinh toàn bộ câu chữ thông báo phụ thuộc phiên bản framework.

Một khác biệt có chủ ý: CLI luôn nhận chữ `"90"` rồi parser chuyển thành số 90; API yêu cầu JSON số `90`, từ chối JSON chuỗi `"90"`. Tính tương đương phải được xét sau bước chuyển đổi ở rìa, không phải đòi dữ liệu truyền tải khác nhau có cùng kiểu thô.

## 10. Sản phẩm mẫu: xem trước kế hoạch qua hai giao diện

### 10.1. Kịch bản đầu-cuối và sản phẩm bàn giao

Người học giả định cần chuẩn bị buổi học với `T-101` rồi `T-102`, có quỹ 90 phút. Sản phẩm mẫu là bộ thiết kế mã ở mục 4–8: miền, ca sử dụng, nguồn fixture, phép trình bày, `main` CLI và factory FastAPI `create_app`. Cả hai đường vào dùng đúng bốn công việc ở mục 2, không cần thêm adapter web khác hay dữ liệu ngoài.

Đầu vào CLI là mảng `argv` tĩnh:

```json
["plan", "T-101", "T-102", "--capacity", "90"]
```

Đầu vào tương đương cho thao tác khái niệm `POST /plans/preview` là body JSON ở mục 10.2. Sau chuyển đổi, cả hai đường vào đều đưa `(TaskId("T-101"), TaskId("T-102"))` và số nguyên `90` đến `PreviewService.preview`. Dịch vụ tìm đủ hai `Task`, hàm miền tính `30 + 45 = 75`, và phép trình bày tạo đầu ra hoàn chỉnh dự kiến:

```json
{
  "task_ids": ["T-101", "T-102"],
  "capacity_minutes": 90,
  "used_minutes": 75,
  "remaining_minutes": 15
}
```

CLI ghi đối tượng này lên `stdout`, trả code `0`, không ghi lỗi; API trả HTTP `200` với body trên qua `PlanOut`. Không kế hoạch nào được lưu, không trạng thái công việc nào bị sửa. Đây là sản phẩm thiết kế để đọc và đối chiếu, không phải bằng chứng đã thực thi ứng dụng.

Ba quyết định thiết kế tạo nên tính nhất quán:

1. **Một nơi giữ luật:** tổng phút và điều kiện `open` thuộc `build_plan`, nên thay đổi giao diện không tạo một phiên bản luật thứ hai.
2. **Một hợp đồng đọc nguồn:** `TaskSource.find` trả `Task | None`, nên ca sử dụng chỉ biết dữ liệu miền, không phải row DB hay DTO web. Fixture tĩnh giúp tự suy luận lại từng kết quả.
3. **Một phép trình bày thành công:** `plan_payload` chọn rõ trường công khai và giữ thứ tự mã. `PlanOut` bổ sung hợp đồng HTTP mà không buộc CLI import Pydantic.

Nhánh biên: đổi lựa chọn thành `T-101`, `T-104` với quỹ `50` vẫn thành công, tổng `50`, còn `0`; không dùng điều kiện từ chối `>=`. Nhánh ngoại lệ: giữ `T-101`, `T-102` nhưng giảm quỹ còn `60` dẫn đến `CapacityExceeded`, không trả kế hoạch bị cắt bớt. CLI có code `1`, JSON lỗi ở `stderr`; API có `409` với `detail.code = "capacity_exceeded"`. Hai hình thức lỗi đầy đủ đã có ở mục 9.

### 10.2. Ma trận kỳ vọng và vết đọc mã

Đây là **bảng kỳ vọng**, không phải log thực thi, kết quả kiểm thử hay lời khẳng định máy chủ đang hoạt động. Mỗi ca độc lập, bắt đầu từ cùng bốn công việc ở mục 2. Không cộng dồn kết quả giữa các ca.

| Ca | Mã được chọn | Quỹ phút | Kỳ vọng nghiệp vụ | CLI dự kiến | API dự kiến |
|---|---|---:|---|---:|---:|
| A | T-101, T-102 | 90 | Tổng 75, còn 15, giữ thứ tự | 0 | 200 |
| B | T-102, T-101 | 90 | Tổng 75, còn 15, thứ tự đảo | 0 | 200 |
| C | T-101, T-104 | 50 | Tổng 50, còn 0 | 0 | 200 |
| D | T-101, T-102 | 60 | `capacity_exceeded` | 1 | 409 |
| E | T-103 | 90 | `task_closed` | 1 | 409 |
| F | T-999 | 90 | `task_not_found` | 1 | 404 |
| G | T-101, T-101 | 90 | `invalid_plan`, không đếm hai lần | 1 | 422 |
| H | Danh sách rỗng | 90 | `invalid_plan` | 1 | 422 |
| I | T-101 | 0 | `invalid_plan` | 1 | 422 |
| J | Chuỗi mã `101` | 90 | `invalid_plan` từ TaskId | 1 | 422 |

Dữ liệu vào tĩnh của API cho ca A:

```json
{
  "task_ids": ["T-101", "T-102"],
  "capacity_minutes": 90
}
```

Vết đọc mã cho ca A:

```text
CLI: argv -> parser -> TaskId -> PreviewService.preview
API: body -> PreviewBody -> TaskId -> PreviewService.preview

PreviewService.preview:
  T-101 -> Task(30 phút, open)
  T-102 -> Task(45 phút, open)
  build_plan -> quỹ hợp lệ -> số lượng hợp lệ -> không trùng
             -> đều open -> 75 <= 90 -> Plan

Cả hai: Plan -> plan_payload
CLI: JSON stdout
API: PlanOut -> JSON theo hợp đồng
```

Đối chiếu thêm ở rìa, không trộn với bảng nghiệp vụ:

- `argv` không có `--capacity`: lỗi cú pháp CLI code 2, chưa có kết quả miền.
- API có `capacity_minutes` là chuỗi `"90"`: DTO từ chối, 422, không gọi `preview`.
- API có `capacity_minutes` là `true`: DTO từ chối, 422, không diễn giải thành một phút.
- API thiếu `task_ids`: DTO từ chối, 422; khác với `task_ids: []` có hình dạng đúng nhưng vi phạm nghiệp vụ.

Không cần thử trên bất kỳ dịch vụ nào để xác định các kỳ vọng này. Người học đọc từng nhánh điều kiện và phép chuyển đổi dữ liệu trong bản thiết kế.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chép phép cộng và điều kiện vượt quỹ vào CLI hoặc route | Hai bản luật độc lập sớm lệch nhau, nhất là khi thêm điều kiện trạng thái | Sai: adapter tự cộng phút → Đúng: cả hai gọi `PreviewService.preview`; chỉ `build_plan` quyết định kế hoạch hợp lệ |
| Dùng DTO Pydantic làm đối tượng miền duy nhất | Cấu hình HTTP đi vào lõi; CLI phải phụ thuộc web chỉ để tính tổng phút | Tách `PreviewBody`, `TaskId`, `Task`; chuyển body sang kiểu miền tại adapter FastAPI |
| Gán `TaskMissing.status_code = 404` trong miền | Miền bị gắn với HTTP, không còn biểu đạt lỗi trung lập cho CLI | Giữ `code` nghiệp vụ trong lớp lỗi; `http_status` dịch sang HTTP, CLI dịch sang exit code |
| Xóa `None` khỏi chữ ký bằng ép kiểu hoặc bỏ qua mã không tìm thấy | Kế hoạch có thể thành công nhưng thiếu công việc người dùng yêu cầu | Giữ `Task` hoặc `None` trong hợp đồng cổng; dịch vụ phát `TaskMissing` khi gặp `None`, không trả kế hoạch một phần |
| Chỉ dựa vào type hint, nhận `"101"` như mã đúng hoặc nhận quỹ 0 | Kiểu `str` và `int` không mô tả hết điều kiện nghiệp vụ, dữ liệu sai lọt vào tính toán | DTO kiểm tra hình dạng, `TaskId` kiểm tra mã, `build_plan` kiểm tra quỹ `1..480`; không sao chép cùng luật sang ba nơi |
| Serialize mọi `__dict__` hoặc bắt mọi ngoại lệ rồi trả `200` kèm lỗi | Rò cấu trúc nội bộ và che lỗi lập trình dưới một phản hồi thành công giả | Dùng `plan_payload` và `PlanOut` cho thành công; chỉ dịch `PlanningError` đã dự kiến, giữ bản chất lỗi khác cho chính sách vận hành |
| Coi fixture bộ nhớ là cơ chế lưu trữ thật | Không có giao dịch, phục hồi sau khởi động lại hay đồng bộ giữa worker; dễ tuyên bố sẵn sàng phát hành sai | Ghi rõ chỉ đọc, không lưu kế hoạch, không cập nhật song song; factory FastAPI không phải bằng chứng đã đáp ứng yêu cầu vận hành |

## Bài thực hành

Chỉ dùng fixture hư cấu ở mục 2 và đọc mã. Mỗi bài độc lập, không thực thi Python, không tạo ứng dụng, cài gói, khởi động dịch vụ hay gọi API.

1. **Cơ bản, lập payload:** Chọn `T-104`, `T-101` theo thứ tự đó, quỹ 70 phút. Viết đầy đủ bốn trường JSON thành công, exit code và luồng xuất của CLI, status API. Nêu phép tính tổng và số phút còn lại.
2. **Ngoại lệ và biên:** Xét độc lập hai đầu vào: A chọn `T-103`, quỹ 480; B chọn `T-101`, `T-104`, quỹ 50. Với mỗi ca, ghi thành công hay lỗi, giá trị phút nếu thành công hoặc mã miền nếu lỗi, rồi ánh xạ sang CLI và API. Giải thích vì sao nhiều quỹ không cứu được A, còn B không bị từ chối.
3. **Rà soát phân lớp:** Một bản sửa đề xuất để CLI tự cộng phút và từ chối vượt quỹ, API vẫn gọi dịch vụ. Đầu vào kiểm chứng trên giấy là `T-103`, quỹ 480. Viết nhận xét tối đa ba ý: bản sửa có bảo đảm cùng quy tắc không, những kiểm tra nào không được dời ra khỏi miền, và hai adapter nên gọi gì sau khi bỏ bản sao quy tắc. Không viết thêm mã thực thi.
4. **Thiết kế cổng thay thế:** Giả định có nguồn đọc khác, với `T-104` trả đúng `Task` từ fixture, `T-999` không có. Thiết kế chữ ký `find`, nêu kiểu kết quả cho hai mã và hai điểm lắp ráp CLI/API cần đổi. Cuối cùng suy ra kết quả hai yêu cầu độc lập `(T-104, 25)` và `(T-999, 25)`. Đầu ra là một hợp đồng bằng văn bản và bảng hai dòng, không xây adapter dữ liệu thật, không đưa ORM vào ca sử dụng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Payload hoàn chỉnh:

   ```json
   {
     "task_ids": ["T-104", "T-101"],
     "capacity_minutes": 70,
     "used_minutes": 50,
     "remaining_minutes": 20
   }
   ```

   `20 + 30 = 50`, `70 - 50 = 20`; cả hai công việc mở và không trùng. CLI code `0`, JSON trên `stdout`, `stderr` rỗng; API `200`. Không sắp xếp lại mã vì thứ tự thuộc hợp đồng.
2. A: `task_closed`, CLI code `1` với JSON lỗi trên `stderr` và `stdout` rỗng, API `409`; `T-103` là `done`, tăng quỹ không đổi trạng thái. B: thành công với `task_ids = ["T-101", "T-104"]`, `capacity_minutes = 50`, `used_minutes = 50`, `remaining_minutes = 0`; CLI code `0` với JSON trên `stdout`, API `200`. Điều kiện từ chối là tổng **lớn hơn** quỹ, không phải bằng quỹ.
3. Không bảo đảm: sao chép phép cộng dễ khiến CLI dùng một bộ luật thiếu điều kiện `open`. Ca `T-103` có 15 phút nên riêng kiểm tra tổng không phát hiện được lỗi trạng thái. Số lượng, mã lặp, trạng thái và vượt quỹ vẫn thuộc `build_plan`; `TaskId` giữ kiểm tra định dạng, dịch vụ giữ xử lý không tìm thấy. Cả hai adapter dựng kiểu miền rồi gọi `PreviewService.preview`, sau đó chỉ dịch kết quả hoặc ngoại lệ của nó.
4. Chữ ký là `find(self, task_id: TaskId) -> Task | None`: `T-104` trả `Task` đủ trường miền; `T-999` trả `None`, không row DB, không DTO. CLI đổi đối tượng truyền vào `PreviewService` trong `main`; API đổi đối tượng đó tại `provide_service`, không sửa `build_plan`. Bảng suy luận:

   | Đầu vào độc lập | Kết quả dự kiến |
   |---|---|
   | T-104, quỹ 25 | Mã giữ nguyên, tổng 20, còn 5, quỹ 25; CLI 0 và API 200 |
   | T-999, quỹ 25 | `task_not_found`; CLI 1 ở stderr và API 404 |

   Kết quả giữ nguyên vì nguồn thay thế đáp ứng cùng hợp đồng và cùng dữ liệu miền cho các mã đã nêu; chi tiết lấy dữ liệu nằm sau cổng.

</details>

## Câu hỏi tự kiểm tra

1. Nếu thêm `task_count` vào đầu ra công khai mà không đổi luật chọn công việc, những thành phần nào cần đổi? Vì sao không thêm phép đếm riêng vào từng adapter?
2. API từ chối quỹ JSON `"70"` trong khi CLI nhận đối số `"70"`. Điều đó có mâu thuẫn với việc dùng chung ca sử dụng không?
3. `TaskSource` là `Protocol` có buộc `MemoryTasks` phải kế thừa nó không? Type hint có tự xác thực nguồn dữ liệu khi chạy không?
4. Tại sao `frozen=True` chưa đủ nếu một dataclass chứa danh sách? Kiểu nào trong `Plan` giúp tránh vấn đề đó?
5. Vì sao không gọi `provide_service()` ngay bên trong `Depends`? Nếu tài nguyên hiện tại chỉ là tuple chỉ đọc, có cần thêm dependency `yield` rỗng không?
6. Một phản hồi `422` có luôn chứa `detail.code` không? Nêu khác biệt giữa body thiếu trường và mã công việc sai định dạng trong body đúng kiểu.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Bổ sung kiểu trường ở `PlanPayload`, phép suy ra trong `plan_payload` và DTO `PlanOut`, rồi cập nhật hợp đồng kỳ vọng. Một phép trình bày chung tránh hai bản đếm; vì đây chỉ là trường đầu ra suy ra từ danh sách đã có, không cần đổi luật miền.
2. Không. Parser CLI chuyển chuỗi đối số thành số nguyên; API đã chốt JSON số nguyên nghiêm ngặt bằng `StrictInt`. Sau chuyển đổi ở rìa, ca sử dụng chỉ nhận kiểu miền và số nguyên, nên khác biệt truyền tải không làm khác luật.
3. Không cần kế thừa: chữ ký `find` tương thích đáp ứng hợp đồng cấu trúc cho phân tích kiểu. Type hint không cưỡng chế dữ liệu khi chạy; adapter nguồn vẫn phải tạo `Task` hợp lệ và xử lý dữ liệu lưu trữ đúng hợp đồng.
4. Đóng băng chặn gán lại trường theo cách thông thường, nhưng không ngăn sửa nội dung một danh sách bên trong. `Plan.task_ids` dùng tuple các `TaskId` đóng băng với giá trị chuỗi, nên không giữ danh sách mã có thể bị sửa tại chỗ.
5. `Depends` cần nhận hàm cung cấp để FastAPI gọi lúc giải quyết phụ thuộc; thêm dấu gọi sẽ truyền kết quả thay vì hàm. Fixture tuple không có tài nguyên cần giải phóng, nên dependency `yield` rỗng không thêm giá trị; khi có tài nguyên thật mới thiết kế vòng đời phù hợp.
6. Không. Body thiếu trường bị xác thực trước route, trả cấu trúc lỗi framework, không có cam kết `detail.code`. Chuỗi mã `"101"` đúng kiểu chuỗi nhưng bị `TaskId` từ chối; `PlanningError` được adapter bọc thành `detail` có `code = "invalid_plan"`. Cùng status không có nghĩa là cùng nguồn lỗi hoặc hình dạng body.

</details>

## Checklist nghiệm thu

- [ ] Lần được cả CLI và API tới cùng `PreviewService.preview`, không có bản sao quy tắc tính phút ở adapter.
- [ ] Xác định được `TaskId` kiểm tra định dạng, `build_plan` kiểm tra nghiệp vụ, DTO/parser chỉ xử lý hình dạng giao diện.
- [ ] `TaskSource` được cung cấp từ bên ngoài; cổng trả `Task` hoặc `None`, không trả ORM, DTO hay dữ liệu chưa chuyển sang miền.
- [ ] Không có FastAPI, Pydantic hoặc argparse import ngược vào `domain.py` và `application.py`.
- [ ] Đối chiếu ca A được đúng bốn trường công khai, đơn vị phút, tổng 75 và còn 15; ca đảo mã giữ đúng thứ tự đảo.
- [ ] Ca bằng quỹ trả còn 0; ca vượt quỹ, đã đóng, không có mã, rỗng và lặp mã đều có kết quả khớp bảng hợp đồng tĩnh.
- [ ] Phân biệt code CLI 0/1/2, stdout/stderr, status HTTP và hai dạng lỗi 422; không đồng nhất lỗi lập trình với lỗi người dùng.
- [ ] Body quỹ chuỗi hoặc Boolean bị DTO từ chối; `TaskId` không tự sửa chữ thường, khoảng trắng hoặc tiền tố thiếu.
- [ ] Mỗi kỳ vọng fixture được giải thích bằng phép tính hoặc nhánh điều kiện; không có tuyên bố đã chạy ứng dụng hay kiểm thử khi chưa chạy.
- [ ] Ghi rõ chỉ đọc, không lưu kế hoạch, không dịch vụ thật, không bảo đảm giao dịch DB hay chia sẻ bộ nhớ giữa worker.

## Tổng kết

Lát cắt này nối hai hình thức sử dụng của ứng dụng Python mà không nhân đôi nghiệp vụ. Khi chuyển sang bước đóng gói hoặc triển khai ở một bài khác, lõi typed domain và ca sử dụng vẫn là phần tái sử dụng; CLI và FastAPI chỉ là hai adapter ở ngoài cùng.

## Tài liệu tham khảo

1. [Python 3.12 — typing](https://docs.python.org/3.12/library/typing.html): Tra cứu `Protocol`, `TypedDict`, chú thích kiểu và giới hạn cưỡng chế lúc chạy để phân biệt hợp đồng tĩnh với xác thực dữ liệu.
2. [Python 3.12 — dataclasses, frozen instances](https://docs.python.org/3.12/library/dataclasses.html#frozen-instances): Tra cứu hành vi đóng băng đối tượng và vì sao cần chọn kiểu trường phù hợp cho giá trị miền.
3. [Python 3.12 — argparse](https://docs.python.org/3.12/library/argparse.html): Tra cứu subparser, `nargs`, chuyển đổi kiểu và hành vi báo lỗi cú pháp CLI qua stderr/code 2.
4. [Pydantic — Strict Mode](https://docs.pydantic.dev/latest/concepts/strict_mode/): Tra cứu kiểm tra nghiêm ngặt và các kiểu `StrictInt`, `StrictStr` ở ranh giới body API.
5. [FastAPI — Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/): Tra cứu cách truyền hàm cung cấp vào `Depends` và nhận dịch vụ qua `Annotated`.
6. [FastAPI — Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/): Tra cứu `HTTPException`, trường `detail` và phân biệt ngoại lệ HTTP với lỗi xác thực request mặc định.
