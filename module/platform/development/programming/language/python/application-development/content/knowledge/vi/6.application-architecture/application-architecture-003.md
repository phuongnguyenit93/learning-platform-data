# Áp dụng dependency injection qua hàm, constructor và cơ chế của framework

> **Trọng tâm bài học:** Đưa repository, đồng hồ và bộ sinh mã vào nghiệp vụ bằng tham số hàm, constructor hoặc provider của framework để cùng một use case chạy được từ CLI và API. **Nguyên tắc cốt lõi:** Lắp ráp dependency ở biên ứng dụng, giữ hợp đồng tường minh và để bên sở hữu tài nguyên quản lý đúng vòng đời cùng ranh giới transaction.

## Mục tiêu học tập

- Phân biệt DI, dependency inversion và inversion of control bằng chiều phụ thuộc trong một ứng dụng Python.
- Áp dụng tham số hàm hoặc constructor để thay repository, đồng hồ và bộ sinh mã mà không sửa quy tắc nghiệp vụ.
- Thiết kế composition root cho CLI và đồ thị provider FastAPI dùng cùng một hợp đồng repository.
- Kiểm chứng phạm vi tài nguyên, commit/rollback và việc dọn connection trong cả đường thành công lẫn đường lỗi.
- Viết kiểm thử với dependency cố định và override provider mà không chạm database thật hoặc để rò cấu hình giữa các test.

Một ứng dụng Python thường cần nhiều thành phần bên ngoài phần xử lý nghiệp vụ: kho dữ liệu, đồng hồ hệ thống, bộ sinh mã, HTTP client hoặc hàng đợi tác vụ. Nếu mỗi hàm tự tạo các thành phần ấy, việc đổi môi trường chạy, kiểm thử hoặc thay cách lưu dữ liệu sẽ kéo theo sửa logic nghiệp vụ.

**Dependency injection, viết tắt là DI, là cách đưa những thành phần một đơn vị cần từ bên ngoài vào đơn vị đó, thay vì để nó tự tìm hoặc tự khởi tạo chúng.** Trong một ứng dụng Python, DI có thể đơn giản chỉ là truyền một hàm làm tham số. Không cần bắt đầu bằng một thư viện container.

Bài này dùng tình huống tạo công việc để nối ba cách làm: truyền dependency qua hàm, qua constructor và qua cơ chế phân giải dependency của framework web. Cùng một nghiệp vụ có thể được gọi từ CLI, API hoặc tiến trình chạy tác vụ nền. Các đoạn mã dùng cú pháp Python 3.10 trở lên; phần web sử dụng FastAPI.

## Nhìn ra dependency trước khi chọn cách tiêm

Xét một hàm đang kiêm cả nghiệp vụ lẫn lắp ráp hạ tầng:

```python
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4


def create_task(title: str) -> str:
    title = title.strip()
    if not title:
        raise ValueError("Tiêu đề không được rỗng")

    task_id = str(uuid4())
    created_at = datetime.now(timezone.utc)
    connection = sqlite3.connect("tasks.db")
    try:
        with connection:
            connection.execute(
                "INSERT INTO tasks (id, title, created_at) VALUES (?, ?, ?)",
                (task_id, title, created_at.isoformat()),
            )
    finally:
        connection.close()
    return task_id
```

Ví dụ giả định bảng `tasks` đã được tạo. Vấn đề không nằm ở việc dùng SQLite hay thư viện chuẩn, mà ở các quyết định bị gắn chặt vào hàm:

- Hàm quyết định đường dẫn cơ sở dữ liệu và thời điểm mở, đóng kết nối.
- Thời gian và mã công việc do môi trường quyết định, khó kiểm tra bằng kết quả cố định.
- Muốn kiểm tra quy tắc tiêu đề, người kiểm thử vẫn phải lo bảng dữ liệu và kết nối.
- Muốn dùng kho dữ liệu khác cho dịch vụ web, phải sửa chính hàm xử lý nghiệp vụ.

Dependency có thể là đối tượng, hàm hoặc một giá trị cấu hình. Tuy nhiên, **không phải mọi giá trị đầu vào đều cần trở thành một dependency được quản lý**. `title` là dữ liệu của từng lời gọi. Repository là năng lực lưu công việc mà lời gọi sử dụng. Sự phân biệt này giúp tránh thiết kế một container chỉ để truyền các chuỗi và số thông thường.

Có ba khái niệm liên quan nhưng không đồng nhất:

| Khái niệm | Điều nó giải quyết | Biểu hiện trong ví dụ |
| --- | --- | --- |
| Dependency injection | Ai cung cấp thành phần phụ thuộc | Bên ngoài đưa repository vào nghiệp vụ |
| Dependency inversion | Chiều phụ thuộc giữa chính sách nghiệp vụ và chi tiết hạ tầng | Nghiệp vụ dựa vào hợp đồng repository; adapter SQLite đáp ứng hợp đồng đó |
| Inversion of control | Ai điều khiển việc gọi hoặc vòng đời của mã | Framework nhận request rồi gọi các provider và endpoint |

Một hàm nhận trực tiếp `sqlite3.Connection` vẫn có DI, nhưng còn phụ thuộc vào API của SQLite. DI không tự động tạo ra ranh giới kiến trúc tốt; hợp đồng và cách tổ chức mã mới quyết định điều đó.

## Định nghĩa một hợp đồng nhỏ, có ý nghĩa nghiệp vụ

Để nghiệp vụ không phải biết câu SQL, ta mô tả những thao tác nó thật sự cần. Tệp `tasks.py` sau đây chứa mô hình dữ liệu, hợp đồng và một cách triển khai trong bộ nhớ:

```python
# tasks.py
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


Clock = Callable[[], datetime]
IdFactory = Callable[[], str]


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    created_at: datetime


class TaskRepository(Protocol):
    def add(self, task: Task) -> None:
        """Lưu công việc mới, không ghi đè mã đã tồn tại."""

    def get(self, task_id: str) -> Task | None:
        """Trả về công việc hoặc None khi không tìm thấy."""


class InMemoryTaskRepository:
    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}

    def add(self, task: Task) -> None:
        if task.id in self._tasks:
            raise ValueError("Mã công việc đã tồn tại")
        self._tasks[task.id] = task

    def get(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)
```

`Protocol` cho phép kiểm tra kiểu theo cấu trúc: một đối tượng có các phương thức với kiểu tương thích có thể được dùng như `TaskRepository`, không bắt buộc kế thừa lớp này. Nó hữu ích cho công cụ kiểm tra kiểu; chỉ có annotation không làm Python tự kiểm tra mọi đối tượng lúc chạy.

Hợp đồng cần bao gồm cả ý nghĩa, không chỉ chữ ký:

- `add` lưu một công việc mới; không được âm thầm ghi đè công việc trùng mã.
- `get` trả về `None` khi không tìm thấy.
- Đồng hồ được tiêm vào phải trả về thời gian có múi giờ; bài này dùng UTC.
- Bộ sinh mã phải tạo mã phù hợp với yêu cầu duy nhất của hệ thống. Mã cố định chỉ thích hợp cho các ca kiểm thử được kiểm soát.
- Ai xác nhận transaction phải được quy định riêng. Trong adapter SQLite bên dưới, repository không tự `commit`; tầng gọi sở hữu transaction.

Ở dự án thật, lỗi trùng mã nên có kiểu lỗi ứng dụng hoặc hạ tầng được chuyển đổi nhất quán giữa các adapter. Ví dụ trong bộ nhớ dùng `ValueError` để giữ mã ngắn, còn SQLite có thể phát sinh `sqlite3.IntegrityError`. Không nên mặc định hai lỗi ấy đã có cùng hợp đồng xử lý lỗi.

Repository ở đây không có `save_everything`, truy vấn SQL tùy ý hay toàn bộ API của cơ sở dữ liệu. Một giao diện nhỏ giúp fake dễ viết và giảm nguy cơ kéo chi tiết hạ tầng ngược vào nghiệp vụ.

## Tiêm qua tham số hàm

Với một thao tác không cần giữ trạng thái, truyền dependency qua hàm thường là lựa chọn rõ nhất. Bổ sung vào `tasks.py`:

```python
def create_task(
    title: str,
    *,
    repository: TaskRepository,
    clock: Clock,
    new_id: IdFactory,
) -> Task:
    normalized_title = title.strip()
    if not normalized_title:
        raise ValueError("Tiêu đề không được rỗng")

    task = Task(
        id=new_id(),
        title=normalized_title,
        created_at=clock(),
    )
    repository.add(task)
    return task
```

Các dấu `*` làm ba dependency trở thành tham số chỉ truyền bằng tên. Lời gọi thể hiện rõ thành phần nào đang được cung cấp:

```python
from datetime import datetime, timezone
from uuid import uuid4

from tasks import InMemoryTaskRepository, create_task


repository = InMemoryTaskRepository()

task = create_task(
    "  Viết hướng dẫn cài đặt  ",
    repository=repository,
    clock=lambda: datetime.now(timezone.utc),
    new_id=lambda: str(uuid4()),
)

assert task.title == "Viết hướng dẫn cài đặt"
assert repository.get(task.id) == task
```

Hàm không cần biết repository đến từ bộ nhớ, SQLite hay một dịch vụ ngoài. Nó cũng không tự đọc biến môi trường, tìm dependency trong một registry hoặc mở kết nối khi được import.

### Truyền callable, không truyền kết quả gọi nhầm thời điểm

Hai biểu thức sau có ý nghĩa khác nhau:

```python
clock = lambda: datetime.now(timezone.utc)  # Gọi để lấy thời gian mới.
created_at = datetime.now(timezone.utc)    # Một giá trị tại thời điểm hiện tại.
```

Nếu dependency cần lấy thời gian lúc tạo công việc, truyền `clock`. Không lấy thời gian một lần ở lúc khởi động rồi dùng lại mãi. Cũng tránh mặc định như `created_at=datetime.now(timezone.utc)` trong định nghĩa hàm: biểu thức mặc định được đánh giá khi Python định nghĩa hàm, không phải ở mỗi lời gọi.

Nếu nhiều nơi phải gọi cùng một hàm với một nhóm dependency cố định, có thể dùng `functools.partial` hoặc closure tại nơi lắp ráp:

```python
from functools import partial


create_for_cli = partial(
    create_task,
    repository=repository,
    clock=lambda: datetime.now(timezone.utc),
    new_id=lambda: str(uuid4()),
)

task = create_for_cli("Chuẩn bị bản phát hành")
```

Closure này giữ tham chiếu tới repository. Nó không tự kéo dài vòng đời an toàn của một kết nối bên trong repository. Đừng trả closure ra ngoài phạm vi mà kết nối đã bị đóng.

## Tiêm qua constructor

Khi nhiều phương thức dùng cùng một bộ dependency, đưa chúng vào constructor giúp tránh lặp tham số. Bổ sung tiếp vào `tasks.py`:

```python
class TaskService:
    def __init__(
        self,
        repository: TaskRepository,
        *,
        clock: Clock,
        new_id: IdFactory,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._new_id = new_id

    def create(self, title: str) -> Task:
        return create_task(
            title,
            repository=self._repository,
            clock=self._clock,
            new_id=self._new_id,
        )

    def find(self, task_id: str) -> Task | None:
        return self._repository.get(task_id)
```

Ví dụ dùng lại hàm `create_task` để chỉ có một nơi chứa quy tắc tạo công việc. Đây là cách minh họa hai kiểu tiêm, không phải yêu cầu mọi hàm đều cần một lớp bọc. Nếu ứng dụng chỉ có một thao tác, giữ hàm có thể đơn giản hơn.

Constructor tốt thường chỉ ghi nhận dependency và kiểm tra điều kiện khởi tạo cần thiết. Tránh thực hiện truy vấn, gửi email hoặc mở một vòng lặp nền trong constructor. Việc tạo đối tượng nên không vô tình kích hoạt hành động nghiệp vụ.

Cách gọi:

```python
service = TaskService(
    repository,
    clock=lambda: datetime.now(timezone.utc),
    new_id=lambda: str(uuid4()),
)

first = service.create("Viết kiểm thử cho API")
assert service.find(first.id) == first
```

Từ phía người dùng `TaskService`, constructor là nơi thấy toàn bộ năng lực mà service cần. Đây là ưu điểm so với các setter như `set_repository()` được gọi rời rạc sau khi khởi tạo: service không tồn tại trong một trạng thái thiếu repository mà vẫn có thể bị sử dụng nhầm.

Không nên giữ dữ liệu từng request như tiêu đề, người đang đăng nhập hoặc mã theo dõi vào một service dùng chung toàn ứng dụng. Những dữ liệu ấy nên là tham số của phương thức hoặc thuộc một đối tượng có phạm vi request rõ ràng.

### Chọn giữa hàm và constructor

| Tình huống | Cách bắt đầu hợp lý | Điều cần tránh |
| --- | --- | --- |
| Một bước xử lý nhỏ, ít dependency | Tham số hàm, có thể là keyword-only | Tạo nhiều lớp chỉ để chuyển tiếp một lời gọi |
| Nhiều thao tác cùng dùng repository và clock | Constructor của service | Nhồi trạng thái từng request vào đối tượng dùng chung |
| Cần một dependency khác riêng cho một thao tác | Tham số của phương thức đó | Thêm dependency vào constructor dù hầu hết phương thức không dùng |
| Framework cần mở và dọn tài nguyên theo request | Provider hoặc factory của framework | Để nghiệp vụ gọi framework để tự lấy dependency |

Nếu constructor cần quá nhiều thành phần không liên quan, hãy xem lại trách nhiệm của lớp. Đưa toàn bộ chúng vào một `dependencies` dictionary không làm thiết kế đơn giản hơn; nó chỉ che mất danh sách phụ thuộc.

## Sản phẩm mẫu: lắp ráp CLI với SQLite từ đầu đến cuối

**Bối cảnh và đầu vào:** Một công cụ quản lý công việc cần lưu tiêu đề `  Chuẩn bị bản phát hành  ` vào tệp SQLite `tasks.db`, sinh UUID mới và ghi thời gian UTC. Dữ liệu phải còn sau khi CLI kết thúc; tiêu đề chỉ có khoảng trắng phải bị từ chối mà không tạo bản ghi.

**Bộ tệp hoàn chỉnh:** Ghép lần lượt khối mô hình/hợp đồng/repository trong bộ nhớ, hàm `create_task` và lớp `TaskService` ở các mục trên vào một tệp `tasks.py`. Hai tệp `persistence.py` và `cli.py` dưới đây nằm cùng thư mục với nó. Phần CLI chỉ cần thư viện chuẩn Python, không cần FastAPI; phần web phía sau là entry point bổ sung, không phải điều kiện để chạy sản phẩm CLI.

**Composition root** là nơi chọn các triển khai cụ thể và nối chúng lại với nhau. Với CLI, đó thường là hàm `main`; với web, đó thường là app factory, phần cấu hình khởi động và các provider. Đây là nơi hợp lý để đọc cấu hình, tạo client, truyền clock thật và chọn repository thật.

Sơ đồ phụ thuộc của ví dụ:

```mermaid
flowchart TD
    root["Composition root: main hoặc provider web"] --> service["TaskService"]
    root --> adapter["SqliteTaskRepository"]
    root --> clock["Clock trả về thời gian UTC"]
    root --> ids["IdFactory tạo mã mới"]
    root --> connection["sqlite3.Connection"]
    service --> contract["TaskRepository: hợp đồng add và get"]
    service --> clock
    service --> ids
    adapter -.-> contract
    adapter --> connection
```

Mũi tên từ adapter lên hợp đồng thể hiện adapter đáp ứng hợp đồng, không có nghĩa nghiệp vụ import adapter SQLite.

Tạo adapter trong `persistence.py`:

```python
# persistence.py
import sqlite3
from datetime import datetime

from tasks import Task


def initialize_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )


class SqliteTaskRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, task: Task) -> None:
        self._connection.execute(
            "INSERT INTO tasks (id, title, created_at) VALUES (?, ?, ?)",
            (task.id, task.title, task.created_at.isoformat()),
        )

    def get(self, task_id: str) -> Task | None:
        row = self._connection.execute(
            "SELECT id, title, created_at FROM tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if row is None:
            return None
        return Task(
            id=row[0],
            title=row[1],
            created_at=datetime.fromisoformat(row[2]),
        )
```

Adapter dùng placeholder cho giá trị SQL, không nối `title` vào chuỗi truy vấn. Nó không tự đóng connection vì không phải thành phần tạo và sở hữu connection đó.

Một entry point CLI có thể là:

```python
# cli.py
import argparse
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

from persistence import SqliteTaskRepository, initialize_schema
from tasks import TaskService


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="tasks.db")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db")
    create_parser = commands.add_parser("create")
    create_parser.add_argument("title")
    args = parser.parse_args()

    with closing(sqlite3.connect(args.db)) as connection:
        if args.command == "init-db":
            with connection:
                initialize_schema(connection)
            print("Đã khởi tạo bảng tasks")
            return

        service = TaskService(
            SqliteTaskRepository(connection),
            clock=lambda: datetime.now(timezone.utc),
            new_id=lambda: str(uuid4()),
        )
        with connection:
            task = service.create(args.title)
        print(task.id)


if __name__ == "__main__":
    main()
```

Ví dụ sử dụng khi đã lưu các tệp cùng thư mục:

```bash
python cli.py --db tasks.db init-db
python cli.py --db tasks.db create "  Chuẩn bị bản phát hành  "
```

**Đầu ra và tiêu chí nghiệm thu:** Lệnh đầu in `Đã khởi tạo bảng tasks`. Lệnh thứ hai in một UUID mới; bản ghi tương ứng có `title` bằng `Chuẩn bị bản phát hành` và `created_at` chứa offset UTC. Giá trị UUID và thời gian cụ thể thay đổi theo lần chạy, không phải hằng số cần sao chép. Có thể đọc lại bản ghi đã commit bằng lệnh sau:

```bash
python -c 'import sqlite3; c = sqlite3.connect("tasks.db"); print(c.execute("SELECT id, title, created_at FROM tasks").fetchall()); c.close()'
```

**Nhánh biên:** Chạy `python cli.py --db tasks.db create "   "` làm `create_task` phát sinh `ValueError` trước khi sinh mã hoặc gọi repository; không có công việc rỗng được ghi. `with connection:` rời nhánh lỗi bằng rollback nếu có transaction đang mở, còn `closing` vẫn đóng connection. Bản CLI học tập hiện hiển thị traceback cho lỗi này; bài thực hành bổ sung giao diện lỗi thân thiện, không coi traceback là đầu ra sản phẩm triển khai thật.

Trong ví dụ, `with connection:` quản lý commit hoặc rollback transaction theo hành vi của `sqlite3` mặc định được sử dụng ở đây. Nó **không đóng connection**. Vì vậy còn có `closing(...)` ở ngoài để bảo đảm đóng tài nguyên khi rời phạm vi.

CLI đang dùng cùng `TaskService` và cùng hợp đồng mà API sẽ dùng. Đổi đường dẫn cơ sở dữ liệu hoặc chọn adapter không phải là trách nhiệm của `TaskService`.

Lệnh khởi tạo bảng chỉ để ví dụ tự chứa. Ứng dụng triển khai thật nên có quy trình migration phù hợp thay vì chạy DDL trong từng request. Cũng cần chuyển lỗi nghiệp vụ thành thông báo CLI và mã thoát phù hợp thay vì để traceback trở thành giao diện sử dụng chính.

Ba quyết định thiết kế có thể kiểm tra trực tiếp trong sản phẩm:

1. **Tách lựa chọn hạ tầng khỏi quy tắc:** `main` chọn đường dẫn và `SqliteTaskRepository`; `TaskService` chỉ dùng hợp đồng. Vì vậy cùng phép chuẩn hóa tiêu đề được kiểm thử với fake và tái sử dụng từ API mà không thêm nhánh theo môi trường vào nghiệp vụ.
2. **Tách thời điểm lấy giá trị khỏi cấu hình:** `clock` và `new_id` là callable, được gọi sau khi tiêu đề hợp lệ. Mỗi công việc nhận thời gian/mã riêng, còn kiểm thử có thể thay bằng giá trị xác định.
3. **Giao quyền sở hữu rõ ràng:** `main` mở/đóng connection và quyết định transaction; repository chỉ thi hành SQL với placeholder. Điều này vừa tránh đóng tài nguyên quá sớm vừa cho phép tầng gọi gộp nhiều thao tác vào cùng một transaction khi cần.

## Vòng đời, quyền sở hữu và transaction

Tiêm đúng đối tượng nhưng chọn sai vòng đời vẫn có thể gây rò rỉ tài nguyên hoặc lỗi dữ liệu.

| Phạm vi | Ví dụ thường gặp | Ràng buộc quan trọng |
| --- | --- | --- |
| Mỗi lần gọi | Một đối tượng tính toán không giữ tài nguyên | Chi phí tạo phải chấp nhận được |
| Mỗi request hoặc đơn vị công việc | Connection, session, repository bám vào session | Đóng sau khi công việc kết thúc; không dùng tiếp ở tác vụ nền |
| Mỗi tiến trình ứng dụng | Pool kết nối, cấu hình bất biến, client có hỗ trợ chia sẻ | Phải phù hợp với mô hình thread, async và quá trình shutdown |

Không phải mọi connection hay client đều thích hợp dùng chung. Pool kết nối có thể sống lâu trong khi connection mượn từ pool chỉ sống trong một request. ORM session thường là trạng thái của một đơn vị công việc, không phải đối tượng để chia sẻ tùy ý giữa nhiều request.

Các nguyên tắc cần giữ:

1. **Bên tạo tài nguyên chịu trách nhiệm đóng nó**, trừ khi có chuyển giao quyền sở hữu rõ ràng.
2. **Đối tượng giữ dependency không được sống lâu hơn dependency đó.** Một service cấp ứng dụng không nên giữ session cấp request.
3. **DI không tự quyết định transaction.** Muốn hai thay đổi dữ liệu cùng thành công hoặc cùng thất bại, chúng phải nằm trong một ranh giới transaction được thiết kế rõ.
4. **Không tiêm tài nguyên đã hết hạn sang tác vụ nền.** Gửi mã công việc hoặc dữ liệu cần thiết; tiến trình thực thi mở session của riêng nó.
5. **Singleton không có nghĩa duy nhất trên toàn hệ thống.** Khi chạy nhiều worker WSGI hoặc ASGI, mỗi tiến trình có bộ nhớ riêng. Kho trong bộ nhớ không trở thành kho dữ liệu dùng chung nhờ được tiêm.

Nếu một use case lớn cần kết hợp nhiều repository, có thể dùng Unit of Work để cung cấp các repository cùng transaction và thao tác commit/rollback. Chỉ thêm abstraction này khi cần ranh giới giao dịch ấy; DI không bắt buộc mọi ứng dụng phải có Unit of Work.

Transaction cơ sở dữ liệu cũng không rollback được email đã gửi hay HTTP request đã đến một dịch vụ khác. Với tác vụ có nhiều hiệu ứng bên ngoài, cần chiến lược điều phối như outbox, tính lũy đẳng hoặc bù trừ. Thay implementation qua DI không tự giải quyết tính nhất quán phân tán.

## Dùng cơ chế dependency của FastAPI

Framework có thể tạo và cung cấp dependency theo đồ thị. Điểm quan trọng là giữ cơ chế này ở biên: `TaskService` không import `Depends`, `Request` hoặc đối tượng ứng dụng web.

Ví dụ `web.py` dùng lại `tasks.py` và `persistence.py`:

```python
# web.py
import sqlite3
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from persistence import SqliteTaskRepository
from tasks import TaskService


app = FastAPI()


def get_connection() -> Iterator[sqlite3.Connection]:
    # Mỗi request dùng connection riêng, không chia sẻ giữa các request.
    connection = sqlite3.connect("tasks.db", check_same_thread=False)
    try:
        yield connection
    finally:
        connection.close()


def get_repository(
    connection: Annotated[sqlite3.Connection, Depends(get_connection)],
) -> SqliteTaskRepository:
    return SqliteTaskRepository(connection)


def get_task_service(
    repository: Annotated[SqliteTaskRepository, Depends(get_repository)],
) -> TaskService:
    return TaskService(
        repository,
        clock=lambda: datetime.now(timezone.utc),
        new_id=lambda: str(uuid4()),
    )


class CreateTaskBody(BaseModel):
    title: str


@app.post("/tasks", status_code=201)
def post_task(
    body: CreateTaskBody,
    connection: Annotated[sqlite3.Connection, Depends(get_connection)],
    service: Annotated[TaskService, Depends(get_task_service)],
) -> dict[str, str]:
    if not body.title.strip():
        raise HTTPException(
            status_code=422,
            detail="Tiêu đề không được rỗng",
        )

    with connection:
        task = service.create(body.title)

    return {
        "id": task.id,
        "title": task.title,
        "created_at": task.created_at.isoformat(),
    }
```

API cần bảng dữ liệu đã được khởi tạo trước khi nhận request, chẳng hạn bằng lệnh CLI ở trên trong môi trường học tập. Phần triển khai này cần FastAPI, Pydantic và một máy chủ ASGI phù hợp; chúng không phải dependency của module nghiệp vụ `tasks.py`.

Đồ thị mà FastAPI phân giải:

```mermaid
flowchart TD
    endpoint["post_task"] --> provider["get_connection dùng cache trong request"]
    endpoint --> service["get_task_service"]
    service --> repository["get_repository"]
    repository --> provider
    provider --> connection["Một connection của request"]
    connection --> database["SQLite tasks.db"]
```

Theo cơ chế mặc định, kết quả của cùng dependency được tái sử dụng trong một request. Vì hai nhánh đều dùng cùng callable `get_connection` và không tắt cache, endpoint và repository dùng cùng một connection. Cache dependency này không phải bộ nhớ đệm dữ liệu nghiệp vụ và không biến connection thành singleton giữa các request.

Các chi tiết thiết kế cần chú ý:

- `Depends(get_task_service)` truyền **hàm provider**, không gọi `get_task_service()` ngay khi khai báo route.
- `yield` cung cấp tài nguyên trong quá trình xử lý; `finally` dọn tài nguyên khi vòng đời dependency kết thúc. Không dựa vào thời điểm dọn sau `yield` để thực hiện một commit mà HTTP response phải phản ánh.
- `with connection:` nằm trong endpoint nên thao tác ghi được commit trước khi hàm trả kết quả. Nếu commit thất bại, route không trả thông báo thành công từ nhánh này.
- Việc kiểm tra tiêu đề ở biên HTTP cho thông báo phù hợp với giao thức. Quy tắc vẫn nằm trong nghiệp vụ để CLI và các caller khác không thể bỏ qua nó. Không bắt mọi `ValueError` rồi coi đó là lỗi nhập liệu, vì lỗi khác có thể xuất phát từ adapter.
- Các dependency và endpoint đồng bộ có thể được framework thực thi trên các thread khác nhau. Ví dụ SQLite dùng `check_same_thread=False` để không buộc connection vào đúng thread đã tạo nó. Cờ này **không** làm connection trở nên an toàn để nhiều thao tác sử dụng đồng thời; vẫn phải giữ connection riêng cho từng request và không chia sẻ nó với công việc chạy song song.
- SQLite có giới hạn cạnh tranh ghi. Ví dụ này minh họa DI, không phải cấu hình sẵn sàng cho mọi tải dịch vụ web.

Nếu chuyển sang ORM, `get_connection` có thể trở thành provider của session và repository nhận session tương ứng. Tuy nhiên, cần thay cả ranh giới transaction cho đúng API của ORM, không chỉ đổi tên kiểu.

### Đừng nhầm async với một vòng đời an toàn hơn

Đổi `def` thành `async def` không biến lời gọi SQLite đồng bộ thành I/O bất đồng bộ. Với ứng dụng ASGI, cần chọn driver và client tương thích, hoặc cơ chế chạy tác vụ đồng bộ thích hợp. Một async session cũng không nên bị chia sẻ giữa nhiều tác vụ đồng thời chỉ vì nó được framework tiêm vào.

Các tài nguyên gắn với event loop phải được tạo và đóng trong vòng đời thích hợp của ứng dụng. Không khởi tạo chúng một cách tùy tiện ở import rồi kỳ vọng mọi worker hoặc event loop dùng chung được.

### Khi framework không có cơ chế giống `Depends`

Không cần đổi nghiệp vụ để có DI:

- Với Flask, app factory có thể lắp ráp cấu hình và client dài hạn. Hook của request cùng cơ chế teardown có thể quản lý tài nguyên ngắn hạn. View lấy thành phần ở biên và gọi service.
- Với Django, view hoặc lớp adapter ở biên có thể dựng service từ cấu hình và các repository phù hợp. Nếu dùng ORM của Django, transaction phải tuân theo ranh giới giao dịch của ORM.
- Với một worker hàng đợi, hàm xử lý thông điệp đóng vai trò entry point: mở đơn vị công việc, lắp ráp service, gọi nghiệp vụ, rồi đóng tài nguyên.

Đây là những cách tổ chức, không phải cùng một API chuẩn mà mọi framework đều cung cấp. Dù có container hay không, nguyên tắc vẫn là lắp ráp ở biên và truyền dependency cụ thể vào trong.

## Kiểm thử bằng cách thay dependency ở đúng ranh giới

### Kiểm thử đơn vị không cần database

Nhờ constructor injection, có thể kiểm tra chính sách tạo công việc bằng repository trong bộ nhớ, đồng hồ cố định và mã cố định:

```python
# test_tasks.py
from datetime import datetime, timezone

import pytest

from tasks import InMemoryTaskRepository, TaskService


def test_create_normalizes_title_and_uses_supplied_dependencies() -> None:
    repository = InMemoryTaskRepository()
    fixed_time = datetime(2025, 1, 15, 8, 30, tzinfo=timezone.utc)
    service = TaskService(
        repository,
        clock=lambda: fixed_time,
        new_id=lambda: "task-001",
    )

    task = service.create("  Viết tài liệu  ")

    assert task.id == "task-001"
    assert task.title == "Viết tài liệu"
    assert task.created_at == fixed_time
    assert repository.get("task-001") == task


def test_empty_title_does_not_write_a_task() -> None:
    repository = InMemoryTaskRepository()
    service = TaskService(
        repository,
        clock=lambda: datetime(2025, 1, 15, tzinfo=timezone.utc),
        new_id=lambda: "task-invalid",
    )

    with pytest.raises(ValueError, match="Tiêu đề không được rỗng"):
        service.create("   ")

    assert repository.get("task-invalid") is None
```

Mỗi test tạo repository riêng, tránh thứ tự chạy làm thay đổi kết quả. Test không cần sửa biến toàn cục, chặn mạng hoặc monkeypatch `datetime` bên trong nghiệp vụ.

`InMemoryTaskRepository` là một **fake**: nó có cách lưu đơn giản nhưng vẫn thực thi được hợp đồng. Mock phù hợp khi cần kiểm tra tương tác cụ thể, chẳng hạn một thông báo được gọi đúng một lần; không cần biến mọi collaborator thành mock nếu kết quả có thể quan sát được trực tiếp.

Fake không chứng minh adapter thật đúng. Cần kiểm thử tích hợp riêng cho câu SQL, ánh xạ thời gian, ràng buộc duy nhất và commit/rollback. Cũng không nên dùng fake không có transaction để kết luận một use case nhiều bước đã rollback đúng trên cơ sở dữ liệu thật.

### Thay provider khi kiểm thử FastAPI

Cơ chế override cho phép thay nguồn tạo dependency mà không sửa route. Với ví dụ web, endpoint phụ thuộc trực tiếp vào connection để điều khiển transaction, nên ta thay `get_connection` bằng một database SQLite trong bộ nhớ:

```python
# test_web.py
import sqlite3
from collections.abc import Iterator

from fastapi.testclient import TestClient

from persistence import initialize_schema
from web import app, get_connection


def get_test_connection() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    try:
        with connection:
            initialize_schema(connection)
        yield connection
    finally:
        connection.close()


def test_create_task_http() -> None:
    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_connection] = get_test_connection
    try:
        with TestClient(app) as client:
            response = client.post(
                "/tasks",
                json={"title": "  Kiểm thử endpoint  "},
            )
            assert response.status_code == 201
            payload = response.json()
            assert payload["title"] == "Kiểm thử endpoint"
            assert payload["id"]
            assert payload["created_at"]

            invalid = client.post("/tasks", json={"title": "   "})
            assert invalid.status_code == 422
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
```

Đây là kiểm thử tích hợp HTTP với SQLite trong bộ nhớ, không phải kiểm thử đơn vị thuần túy. Test đi qua provider, repository và ranh giới transaction của route nhưng không chạm `tasks.db` thật.

Mỗi request của provider kiểm thử mở một database `:memory:` mới. Cách này đủ cho test tạo một công việc; nó không giữ dữ liệu giữa request tạo và một request đọc tiếp theo. Nếu muốn kiểm tra nhiều request trên cùng tập dữ liệu, cần fixture giữ database phù hợp với vòng đời test, chẳng hạn một tệp SQLite tạm, và dọn nó đúng cách.

Khóa override phải là chính callable mà route đã đăng ký. Tạo một hàm trùng tên ở nơi khác không thay được dependency cũ. Cũng cần khôi phục override sau test để không rò cấu hình sang test khác. Các test sửa cùng một đối tượng `app` không nên chạy đồng thời trong cùng tiến trình; app factory riêng cho từng test là một cách tránh trạng thái chung.

Chỉ override `get_task_service` không loại bỏ nhánh `get_connection` mà endpoint phụ thuộc trực tiếp. Muốn thay hạ tầng, phải đọc toàn bộ đồ thị thay vì nghĩ rằng thay một lớp ở giữa sẽ tự xóa mọi dependency còn lại.

## Lỗi thường gặp và cách sửa

### Service locator che giấu phụ thuộc

```python
class TaskService:
    def find(self, task_id: str) -> Task | None:
        repository = global_container.resolve("task_repository")
        return repository.get(task_id)
```

Lớp này vẫn tự đi tìm dependency. Người đọc không thấy repository trong constructor và chỉ phát hiện cấu hình thiếu khi chạy tới nhánh tương ứng. Nếu dùng container, hãy để composition root hoặc integration của framework phân giải rồi truyền thành phần cụ thể vào service, không truyền container vào mọi lớp.

### Tạo tài nguyên trong giá trị mặc định

```python
# Không nên: mở kết nối ngay lúc định nghĩa hàm.
def build_service(connection=sqlite3.connect("tasks.db")):
    return TaskService(
        SqliteTaskRepository(connection),
        clock=lambda: datetime.now(timezone.utc),
        new_id=lambda: str(uuid4()),
    )
```

Nhiều lời gọi có thể dùng chung một connection mà không thể hiện điều đó. Nó còn làm việc import module có hiệu ứng phụ và khiến quyền sở hữu việc đóng connection không rõ ràng. Tạo tài nguyên trong factory có vòng đời rõ, không trong biểu thức mặc định.

### Dùng singleton cho mọi thứ

Một cache hoặc client có thể phù hợp với phạm vi tiến trình nhưng request, transaction và danh tính người dùng thì không. Service dùng chung giữ một dependency ngắn hạn là lỗi vòng đời, kể cả container không báo lỗi cấu hình.

Biểu hiện điển hình là service toàn cục dùng connection đã đóng hoặc lẫn danh tính giữa hai request. Sửa bằng cách giữ pool/cấu hình an toàn ở phạm vi ứng dụng, nhưng tạo service và connection/session cho từng đơn vị công việc; chỉ chuyển mã công việc sang worker nền.

### Cho rằng type hint tự xây đối tượng

Chữ ký `def handle(service: TaskService)` chỉ nói loại giá trị cần truyền. Python không tự biết nên tạo repository nào. Framework chỉ phân giải khi có cấu hình và khi hàm được gọi qua cơ chế của nó. Gọi một hàm provider hay endpoint như hàm thông thường vẫn phải cung cấp đối số thông thường.

Biểu hiện là lời gọi thiếu đối số báo `TypeError`, hoặc tham số mặc định vẫn là đối tượng `Depends` thay vì service. Sửa bằng `handle(service=service)` khi gọi Python trực tiếp; khi xử lý HTTP, khai báo provider ở route và để FastAPI phân giải trong request.

### Chia interface theo tên lớp thay vì nhu cầu

Không cần tạo một interface cho mọi lớp và mỗi interface chỉ để sao lại hàng chục phương thức có sẵn. Đặt abstraction ở những ranh giới có nhu cầu thay thế, kiểm thử hoặc tách hạ tầng. Một callable thường đủ cho đồng hồ hoặc bộ sinh mã; không cần dựng cả cây kế thừa cho chúng.

Nếu fake phải cài hàng chục phương thức không dùng đến, hợp đồng đang bám theo adapter thay vì use case. Thu hẹp nó về `add`/`get` như `TaskRepository` để thay adapter không buộc sửa cả nghiệp vụ và toàn bộ fake.

### Giấu cấu hình trong nghiệp vụ

Nếu `TaskService` tự đọc `DATABASE_URL` mỗi lần chạy, nó vẫn phụ thuộc vào môi trường dù đã nhận repository. Đọc và kiểm tra cấu hình ở entry point; chỉ truyền những giá trị hoặc năng lực thực sự cần. Không ghi token, mật khẩu hoặc chuỗi kết nối có bí mật vào log khi chẩn đoán đồ thị dependency.

Biểu hiện là test chỉ chạy được khi đặt biến môi trường hoặc vô tình chọn database ngoài dự kiến. Đưa việc chọn database ra entry point giúp test truyền fake một cách tường minh, không cần thay cấu hình toàn tiến trình để chạy quy tắc nghiệp vụ.

## Bài thực hành

Năm bài dưới đây dùng hợp đồng của `tasks.py` nhưng có dữ kiện và kết quả nghiệm thu riêng. Không đưa import của FastAPI hoặc SQLite vào module nghiệp vụ.

1. **Tiêm trực tiếp qua hàm.** Đầu vào là title `  Viết tài liệu  `, repository trong bộ nhớ mới, mã cố định `task-101` và thời gian `2025-01-15 08:30:00+00:00`. Viết một test gọi thẳng `create_task`, không qua `TaskService`. Đầu ra phải chứng minh title đã bỏ khoảng trắng, mã/thời gian đúng dữ kiện và repository lưu đúng đối tượng trả về.
2. **Nhiều lời gọi, không ghi đè.** Dùng repository trong bộ nhớ mới, đồng hồ UTC cố định và một callable lần lượt trả `task-201`, `task-202`. Tạo hai công việc với tiêu đề `Kiểm tra API`, `Đóng gói`. Đầu ra là test xác nhận hai mã khác nhau và tra cứu được từng tiêu đề; không sửa quy tắc sinh mã trong `TaskService`.
3. **Bổ sung CLI và xử lý trường hợp biên.** Dùng `tasks.db` đã có một công việc, lấy mã thật từ lệnh `create` làm đầu vào cho `find`. Thêm subcommand `find task_id`: tìm thấy thì in `id: title`, thoát mã 0; mã `missing-301` không tồn tại thì ghi `Không tìm thấy công việc` vào stderr, thoát mã 1. Đồng thời xử lý đầu vào create chỉ có khoảng trắng bằng thông báo `Tiêu đề không được rỗng` và mã thoát 2, không traceback, không thêm bản ghi. Giữ khả năng dùng `--db` để chọn tệp.
4. **Rollback thật trên SQLite.** Mở database SQLite `:memory:` mới, tạo schema và kết thúc bước khởi tạo trước transaction thử nghiệm. Trong `with connection:`, lưu công việc `task-401` rồi chủ động phát sinh `RuntimeError("Dừng đơn vị công việc")`. Viết integration test chứng minh ngoại lệ truyền ra ngoài phạm vi transaction, công việc không còn trong database và connection vẫn được đóng sau test. Không dùng fake để kết luận rollback.
5. **Thiết kế worker nền độc lập với request.** Thông điệp có dữ liệu `{"task_id": "task-501"}`; request gửi thông điệp đã kết thúc và đóng connection. Worker được cấu hình đường dẫn database riêng ở entry point, database có thể chứa hoặc không chứa mã này. Mô tả trình tự mở connection, dựng service, tìm công việc, trả kết quả và đóng tài nguyên. Đầu ra là sơ đồ hoặc danh sách bước, nêu rõ nhánh không tìm thấy và nhánh truy vấn thất bại; không truyền service/connection từ HTTP sang worker.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Test có thể viết như sau; giá trị cố định làm kết quả kiểm chứng được mà không cần sửa đồng hồ hệ thống:

```python
from datetime import datetime, timezone

from tasks import InMemoryTaskRepository, create_task


def test_function_injection() -> None:
    repository = InMemoryTaskRepository()
    fixed_time = datetime(2025, 1, 15, 8, 30, tzinfo=timezone.utc)
    task = create_task(
        "  Viết tài liệu  ",
        repository=repository,
        clock=lambda: fixed_time,
        new_id=lambda: "task-101",
    )
    assert task.title == "Viết tài liệu"
    assert task.id == "task-101"
    assert task.created_at == fixed_time
    assert repository.get("task-101") == task
```

**Bài 2.** Dùng `ids = iter(("task-201", "task-202"))`, tiêm `new_id=lambda: next(ids)` và đồng hồ cố định vào một service nhận repository mới. Sau hai lời gọi `service.create("Kiểm tra API")` và `service.create("Đóng gói")`, kiểm tra `first.id == "task-201"`, `second.id == "task-202"`, `repository.get(first.id) == first`, `repository.get(second.id) == second` và hai title tương ứng. Callable được gọi cho từng công việc nên hai bản ghi không tranh cùng khóa. Iterator này chỉ là dữ kiện test, không phải bộ sinh mã triển khai thật vì nó cạn sau hai lần.

**Bài 3.** Import thêm `sys`; đăng ký `find_parser = commands.add_parser("find")` rồi `find_parser.add_argument("task_id")` trước `parse_args()`. Sau khi dựng service, nhưng trước nhánh gọi `create`, thêm:

```python
if args.command == "find":
    task = service.find(args.task_id)
    if task is None:
        print("Không tìm thấy công việc", file=sys.stderr)
        raise SystemExit(1)
    print(f"{task.id}: {task.title}")
    return

if not args.title.strip():
    print("Tiêu đề không được rỗng", file=sys.stderr)
    raise SystemExit(2)

with connection:
    task = service.create(args.title)
print(task.id)
```

Đoạn này thay khối `with connection:`/`print(task.id)` cuối `main`, không thêm một lần tạo thứ hai. `return` khi tìm thấy cho tiến trình kết thúc bình thường với mã 0; `SystemExit` ở nhánh lỗi vẫn đi qua `closing` nên connection được đóng. Kiểm tra khoảng trắng tại biên CLI cho thông báo thân thiện; quy tắc kiểm tra trong `create_task` vẫn giữ nguyên để bảo vệ caller khác. Không bắt mọi `ValueError` của adapter rồi gán nhầm thành lỗi tiêu đề. Gọi `python cli.py --db tasks.db find missing-301` phải vào nhánh mã 1 nếu mã ấy thực sự không có trong database thử nghiệm.

**Bài 4.** Một integration test đầy đủ cho ranh giới giao dịch:

```python
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import pytest

from persistence import SqliteTaskRepository, initialize_schema
from tasks import Task


def test_failed_unit_of_work_rolls_back() -> None:
    with closing(sqlite3.connect(":memory:")) as connection:
        with connection:
            initialize_schema(connection)
        repository = SqliteTaskRepository(connection)
        task = Task(
            id="task-401",
            title="Kiểm tra rollback",
            created_at=datetime(2025, 1, 15, tzinfo=timezone.utc),
        )
        with pytest.raises(RuntimeError, match="Dừng đơn vị công việc"):
            with connection:
                repository.add(task)
                raise RuntimeError("Dừng đơn vị công việc")
        assert repository.get("task-401") is None

    with pytest.raises(sqlite3.ProgrammingError):
        connection.execute("SELECT 1")
```

Ngoại lệ phải thoát khỏi `with connection:` trước khi được `pytest.raises` bắt thì context manager mới rollback. Khối `closing` chịu trách nhiệm đóng; phép kiểm tra sau đó xác nhận connection không còn dùng được. Schema được chuẩn bị tách biệt nên test không nhầm việc khởi tạo với thay đổi nghiệp vụ cần rollback.

**Bài 5.** Trình tự đúng là: nhận và kiểm tra `task_id` → lấy cấu hình database ở worker → mở connection mới trong `closing` → dựng `SqliteTaskRepository` và `TaskService` với clock/ID factory của worker → gọi `find` → trả kết quả hoặc trạng thái không tìm thấy → đóng connection khi rời phạm vi. Nhánh `None` cần ghi nhận không tìm thấy, không coi là lỗi kết nối và không tự tạo một công việc khác. Nhánh truy vấn thất bại phải đóng connection rồi báo thất bại cho cơ chế xử lý thông điệp; chính sách retry cần phân loại lỗi và bảo đảm tính lũy đẳng nếu sau này thêm thao tác ghi. Chỉ thông điệp dữ liệu đi qua hàng đợi, vì service giữ connection của request cũ sẽ dùng tài nguyên đã hết vòng đời.

</details>

## Câu hỏi tự kiểm tra

1. Truyền `sqlite3.Connection` trực tiếp vào một hàm đã là DI chưa? Vì sao điều đó chưa chắc đạt dependency inversion?
2. Một lớp không kế thừa `TaskRepository` có thể đáp ứng `Protocol` không? Annotation có bảo đảm kiểm tra hợp đồng lúc chạy không?
3. Tại sao endpoint và repository trong ví dụ FastAPI dùng cùng connection? Điều gì có thể hỏng nếu một nhánh tắt cache và tạo connection khác?
4. Gọi trực tiếp hàm Python có tham số `Depends(get_task_service)` có làm FastAPI tự cung cấp service không? Vì sao?
5. Vì sao không đưa service của request sang tác vụ nền, kể cả khi service chỉ có phương thức đọc?
6. Vì sao test với `InMemoryTaskRepository` không đủ để khẳng định transaction SQLite rollback đúng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đã có DI**, vì caller cung cấp connection thay vì hàm tự tạo nó. Nhưng hàm vẫn biết API SQLite nên chính sách nghiệp vụ còn gắn vào chi tiết hạ tầng; nhận hợp đồng repository có ý nghĩa nghiệp vụ mới giúp đảo chiều phụ thuộc tại ranh giới này.
2. **Có**, nếu chữ ký và kiểu phương thức tương thích theo kiểm tra cấu trúc. Annotation phục vụ công cụ kiểm tra kiểu, không tự xác thực toàn bộ hợp đồng hoặc ngữ nghĩa lúc chạy; vẫn cần kiểm thử các quy tắc như từ chối mã trùng và trả `None` khi không thấy.
3. Hai nhánh đăng ký cùng callable `get_connection` và dùng cache dependency mặc định trong cùng request, nên dùng lại kết quả phân giải. Nếu nhánh repository tạo connection thứ hai, `with connection:` của endpoint có thể commit/rollback connection khác với nơi đã ghi; dữ liệu và kết quả HTTP có thể không nhất quán. Cache này không kéo dài sang request tiếp theo.
4. **Không.** `Depends` là khai báo cho bộ phân giải của framework trong luồng xử lý request, không phải phép gọi tự động của Python. Khi gọi hàm trực tiếp phải truyền service cụ thể hoặc tự lắp ráp ở entry point; type hint không thay thế bước đó.
5. Service giữ tham chiếu đến repository và connection; connection có thể đã đóng khi request kết thúc. Đọc cũng cần tài nguyên còn hiệu lực và phạm vi thread phù hợp, nên worker nhận mã/dữ liệu rồi mở và đóng tài nguyên riêng.
6. Fake trong bài dùng dictionary và không cài đặt transaction SQLite. Nó chứng minh quy tắc nghiệp vụ với hợp đồng giả lập, còn rollback, SQL và ràng buộc dữ liệu phải được kiểm thử với adapter cùng database thật của loại đang dùng, chẳng hạn SQLite trong bộ nhớ cho test tích hợp.

</details>

## Checklist trước khi xuất bản

- [ ] `tasks.py` không import FastAPI, SQLite hoặc container; dependency được thể hiện trong chữ ký hàm/constructor.
- [ ] Hợp đồng repository quy định rõ thêm mới, mã trùng và kết quả khi không tìm thấy; adapter không âm thầm ghi đè.
- [ ] `clock` và `new_id` được truyền dưới dạng callable; test xác nhận kết quả cố định và thời gian có múi giờ.
- [ ] Composition root đọc cấu hình và chọn adapter; không mở connection trong giá trị mặc định hoặc lúc import nghiệp vụ.
- [ ] Mỗi connection/session có bên mở và bên đóng xác định, kể cả khi validation hoặc truy vấn thất bại.
- [ ] Service không giữ dependency ngắn hạn hơn vòng đời của chính nó; tác vụ nền không dùng lại connection của request.
- [ ] Transaction bao quanh đúng connection mà repository sử dụng; test tích hợp chứng minh rollback sau lỗi.
- [ ] Đồ thị FastAPI truyền provider thay vì gọi sớm; các nhánh cần chung transaction không vô tình tạo hai connection.
- [ ] Test nghiệp vụ dùng repository riêng; test HTTP khôi phục mọi `dependency_overrides` và không chạm `tasks.db` thật.
- [ ] CLI/API phản hồi rõ cho tiêu đề rỗng; entry point có tra cứu xử lý kết quả không tìm thấy, log không chứa bí mật và SQL dùng placeholder.

## Tổng kết

Tự đối chiếu thiết kế: nghiệp vụ có chạy được khi không khởi tạo app web không? Test nghiệp vụ có cần tệp database thật không? Có xác định được nơi tạo, nơi sử dụng và nơi đóng mỗi tài nguyên không? Nếu chưa trả lời rõ, vấn đề thường là một dependency bị giấu hoặc một vòng đời chưa được thiết kế, không phải thiếu một thư viện DI mạnh hơn.

Điểm cốt lõi là **truyền sự phụ thuộc một cách tường minh, lắp ráp ở biên và giữ đúng vòng đời**. Hàm, constructor và framework chỉ là ba cơ chế khác nhau để thực hiện cùng nguyên tắc ấy.

## Tài liệu tham khảo

- [Python: `typing.Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol): Tra cứu hợp đồng kiểu theo cấu trúc và giới hạn của annotation đối với kiểm tra lúc chạy.
- [Python: `sqlite3`](https://docs.python.org/3/library/sqlite3.html): Tra cứu placeholder SQL, transaction, context manager của connection và trách nhiệm đóng tài nguyên.
- [FastAPI: Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/): Tra cứu khai báo provider, truyền dependency vào path operation và vai trò của bộ phân giải framework.
- [FastAPI: Sub-dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/sub-dependencies/): Tra cứu đồ thị dependency, cơ chế tái sử dụng kết quả trong request và tùy chọn `use_cache`.
- [FastAPI: Dependencies with `yield`](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/): Tra cứu quản lý tài nguyên và xử lý phần dọn dẹp trong dependency có `yield`.
- [FastAPI: Testing dependencies with overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/): Tra cứu khóa callable trong `app.dependency_overrides` và cách thay provider khi kiểm thử.
