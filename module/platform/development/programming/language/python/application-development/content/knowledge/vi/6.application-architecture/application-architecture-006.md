# Quản lý tài nguyên bằng context manager và vòng đời ứng dụng

> **Trọng tâm bài học:** Dùng context manager để gắn việc giải phóng tài nguyên với phạm vi xử lý, rồi ghép các phạm vi đó vào startup/shutdown của ứng dụng. **Nguyên tắc cốt lõi:** Mỗi tài nguyên có một chủ sở hữu rõ ràng; phải dừng bên sử dụng trước khi đóng tài nguyên, kể cả khi khởi tạo hoặc xử lý thất bại.

## Mục tiêu học tập

- Phân biệt quyền sở hữu với quyền mượn tài nguyên ở phạm vi khối lệnh, request/job và tiến trình.
- Viết context manager đồng bộ hoặc bất đồng bộ có cleanup và không vô tình triệt tiêu ngoại lệ.
- Áp dụng `ExitStack` và `AsyncExitStack` để thu hồi phần đã cấp phát khi startup thất bại giữa chừng.
- Thiết kế thứ tự startup/shutdown theo phụ thuộc, tách vòng đời kết nối khỏi ranh giới giao dịch.
- Kiểm chứng cleanup, thứ tự đóng và sự truyền lỗi trên đường chạy bình thường, đường lỗi và khi công việc dừng sớm.

Một ứng dụng Python không chỉ cần tạo đúng đối tượng. Nó còn phải biết **ai chịu trách nhiệm đóng đối tượng đó, đóng vào lúc nào và điều gì xảy ra nếu công việc thất bại giữa chừng**. Tệp chưa đóng có thể giữ bộ đệm chưa ghi; kết nối cơ sở dữ liệu bị giữ lại làm cạn pool; một tác vụ nền không được chờ có thể mất dữ liệu khi tiến trình dừng.

Context manager biểu diễn một phạm vi sở hữu tài nguyên trong mã. Vòng đời ứng dụng mở rộng ý tưởng đó ra toàn bộ tiến trình: khởi tạo tài nguyên trước khi nhận việc, cung cấp chúng cho phần xử lý và giải phóng theo thứ tự an toàn khi dừng. Hai cơ chế này cần đi cùng nhau khi phát triển công cụ dòng lệnh, dịch vụ web WSGI/ASGI và worker xử lý tác vụ nền.

## 1. Xác định phạm vi và chủ sở hữu trước khi chọn cú pháp

Tài nguyên là thứ có chi phí hoặc nghĩa vụ giải phóng ngoài việc bỏ tham chiếu Python: file descriptor, socket, kết nối, giao dịch, khóa, thư mục tạm, subprocess hoặc tác vụ đang chạy. Bộ nhớ của một `dict` thông thường thường không cần context manager; một `dict` chứa các kết nối đang mở thì lại liên quan đến nghĩa vụ đóng từng kết nối.

Một tài nguyên nên có một chủ sở hữu rõ ràng. Các đối tượng khác có thể mượn nó, nhưng không tự ý đóng nó.

| Phạm vi | Ví dụ | Bắt đầu | Kết thúc |
| --- | --- | --- | --- |
| Một khối xử lý | Tệp đầu vào, khóa bảo vệ thao tác | Trước thao tác | Khi rời khối, kể cả khi có lỗi |
| Một đơn vị công việc | Giao dịch cập nhật đơn hàng | Khi bắt đầu thay đổi dữ liệu | Commit hoặc rollback |
| Một request/job | Session cơ sở dữ liệu, tài nguyên tạm | Khi nhận request/job | Sau khi xử lý và hoàn tất phần phụ thuộc vào chúng |
| Một vòng đời ứng dụng | HTTP client có pool, pool kết nối | Lúc startup | Sau khi ngừng nhận việc và xử lý việc đang chạy |
| Một tiến trình worker | Tài nguyên gắn với worker cụ thể | Khi worker khởi động | Khi worker đó dừng |

Không đồng nhất đối tượng truy cập dữ liệu với kết nối vật lý. Với thư viện dùng pool, đóng một session hoặc thoát khỏi phạm vi mượn kết nối thường là trả kết nối về pool, không phải đóng toàn bộ pool. Cần đọc hợp đồng của thư viện khi tích hợp thực tế.

Nguyên tắc kiến trúc hữu ích:

- Thành phần **tạo hoặc nhận quyền sở hữu** có trách nhiệm giải phóng.
- Thành phần **được truyền tài nguyên để dùng** mặc định chỉ mượn nó.
- Nếu chuyển quyền sở hữu, giao diện phải nói rõ thay vì để hai bên cùng đoán.
- Tài nguyên phải sống đủ lâu cho tất cả bên đang sử dụng, nhưng không lâu hơn mức cần thiết.

Ví dụ, repository được truyền một kết nối để ghi đơn hàng không nên tự đóng pool của ứng dụng. Ngược lại, một hàm tự mở tệp chỉ để đọc cấu hình nên đóng tệp trước khi trả về dữ liệu cấu hình đã phân tích.

## 2. `with` là cơ chế bảo đảm rời phạm vi

### 2.1. Từ `try/finally` đến context manager

Có thể quản lý tệp bằng `try/finally`:

```python
file = open("input.txt", encoding="utf-8")
try:
    content = file.read()
finally:
    file.close()
```

Cách viết thông dụng hơn:

```python
with open("input.txt", encoding="utf-8") as file:
    content = file.read()

# Tệp đã được đóng; content là dữ liệu độc lập với tệp.
```

Khối `with` vẫn thực hiện bước thoát khi thân khối có `return`, `break`, `continue` hoặc phát sinh ngoại lệ. Điều này không có nghĩa là chương trình luôn có cơ hội dọn dẹp: mất điện, crash ở mã native hoặc tiến trình bị kết thúc cưỡng bức có thể ngăn mã Python chạy tiếp.

### 2.2. Giao thức đồng bộ

Một context manager đồng bộ cung cấp:

```python
__enter__(self)
__exit__(self, exc_type, exc_value, traceback)
```

Trình tự quan trọng:

1. Đánh giá biểu thức sau `with` để lấy context manager.
2. Gọi `__enter__()`.
3. Gán giá trị trả về của `__enter__()` cho tên sau `as`, nếu có.
4. Thực hiện thân khối.
5. Gọi `__exit__()` với thông tin ngoại lệ, hoặc ba giá trị `None` nếu thân khối kết thúc bình thường.

Đối tượng sau `as` không bắt buộc là chính context manager. Ví dụ, một manager có thể sở hữu một kết nối nhưng trả về một giao diện hạn chế cho người dùng.

**Nếu `__enter__()` thất bại, `__exit__()` của chính manager đó không được gọi.** Vì vậy, logic khởi tạo gồm nhiều bước phải tự thu hồi phần đã cấp phát nếu một bước sau thất bại.

### 2.3. Không vô tình nuốt ngoại lệ

Nếu `__exit__()` trả về giá trị truthy, ngoại lệ từ thân khối được coi là đã xử lý. Trả về `False` hoặc `None` để ngoại lệ tiếp tục truyền ra ngoài.

Ví dụ sau chỉ minh họa giao thức; với tệp thực tế, nên dùng trực tiếp `with open(...)`:

```python
class TextInput:
    def __init__(self, path):
        self.path = path
        self._file = None

    def __enter__(self):
        if self._file is not None:
            raise RuntimeError("Context đang được sử dụng")
        self._file = open(self.path, encoding="utf-8")
        return self._file

    def __exit__(self, exc_type, exc_value, traceback):
        file = self._file
        self._file = None
        if file is not None:
            file.close()
        return False
```

Không dùng `return True` như một cách “giúp ứng dụng không bị lỗi”. Điều đó có thể che lỗi xử lý dữ liệu. Nếu có chủ đích bỏ qua một lỗi cụ thể, phải giới hạn đúng loại ngoại lệ và bảo đảm trạng thái sau đó vẫn hợp lệ.

Ngoài ra, bản thân cleanup cũng có thể lỗi. Nếu `close()` phát sinh ngoại lệ trong lúc đang xử lý một lỗi khác, lỗi cleanup trở thành ngoại lệ được truyền ra, còn lỗi trước đó thường nằm trong chuỗi ngữ cảnh ngoại lệ. Chính sách ghi log và báo lỗi không nên làm mất chuỗi này.

## 3. Viết context manager bằng `contextlib`

### 3.1. `@contextmanager`: tách phần trước và sau `yield`

`contextlib.contextmanager` phù hợp khi logic tự nhiên có dạng “chuẩn bị, cho mượn, thu hồi”:

```python
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, TextIO


@contextmanager
def open_report(path: Path) -> Iterator[TextIO]:
    file = path.open("w", encoding="utf-8")
    try:
        yield file
    finally:
        file.close()
```

Cách dùng:

```python
with open_report(Path("report.txt")) as report:
    report.write("Báo cáo đã được tạo\n")
```

Trong dạng này:

- Phần trước `yield` tương ứng bước vào phạm vi.
- Giá trị `yield` được gán cho biến sau `as`.
- Khi thân `with` lỗi, ngoại lệ được đưa trở lại vị trí `yield`.
- `finally` thực hiện cleanup khi rời phạm vi.
- Generator phải `yield` đúng một lần trên đường đi bình thường.

Đặt cleanup trong `finally`, không chỉ viết `file.close()` ngay sau `yield`. Nếu thân `with` phát sinh ngoại lệ, đoạn sau `yield` có thể bị bỏ qua trong khi `finally` vẫn chạy.

Nếu bắt lỗi để ghi log, thông thường phải `raise` lại:

```python
@contextmanager
def traced_operation(logger):
    try:
        yield
    except Exception:
        logger.exception("Thao tác thất bại")
        raise
```

Nếu bắt rồi kết thúc generator bình thường, context manager có thể vô tình triệt tiêu ngoại lệ. Không dùng `except BaseException` cho xử lý nghiệp vụ thông thường. Các trường hợp như `KeyboardInterrupt`, `SystemExit` hoặc hủy tác vụ không nên bị biến thành “thành công”. Cleanup thường chỉ cần `finally`.

Manager tạo bằng `@contextmanager` thường dùng một lần cho mỗi đối tượng manager. Hãy gọi lại hàm factory cho mỗi lần sử dụng:

```python
with open_report(Path("first.txt")) as report:
    report.write("Lần thứ nhất\n")

with open_report(Path("second.txt")) as report:
    report.write("Lần thứ hai\n")
```

### 3.2. Các công cụ có sẵn đáng dùng

| Công cụ | Khi thích hợp | Điều cần lưu ý |
| --- | --- | --- |
| `closing(obj)` | Đối tượng có `.close()` nhưng không có giao thức context manager | Chỉ gọi `.close()`, không tự quyết định commit/rollback |
| `aclosing(obj)` | Đối tượng có `.aclose()`, đặc biệt async generator | Dùng với `async with` |
| `nullcontext(value)` | Nhánh đã có đối tượng được bên gọi sở hữu | Không tự đóng đối tượng đó |
| `suppress(SomeError)` | Cố ý bỏ qua đúng một loại lỗi đã hiểu | Không bao trùm cả luồng nghiệp vụ bằng loại lỗi quá rộng |
| `ExitStack` | Số tài nguyên đồng bộ thay đổi hoặc setup nhiều bước | Giải phóng theo thứ tự ngược |
| `AsyncExitStack` | Tổ hợp tài nguyên bất đồng bộ và đồng bộ | Phải thoát bằng `async with` hoặc chờ `.aclose()` |

Một ví dụ về mượn hoặc sở hữu tệp:

```python
from contextlib import nullcontext
from pathlib import Path


def count_nonempty_lines(source):
    if isinstance(source, (str, Path)):
        manager = open(source, encoding="utf-8")
    else:
        # Bên gọi truyền một text stream đang mở và vẫn sở hữu nó.
        manager = nullcontext(source)

    with manager as stream:
        return sum(1 for line in stream if line.strip())
```

Hợp đồng của hàm nên nêu rõ: truyền đường dẫn thì hàm mở và đóng; truyền stream thì hàm chỉ đọc, không đóng. Khi xây dựng API lớn, có thể tách thành hai hàm nếu hai kiểu đầu vào khiến trách nhiệm khó hiểu.

## 4. `ExitStack`: thu hồi đúng khi setup thất bại một phần

Với số lượng tài nguyên cố định, lồng các khối `with` là đủ:

```python
with open("a.txt", encoding="utf-8") as first:
    with open("b.txt", encoding="utf-8") as second:
        compare(first, second)
```

Nếu mở `b.txt` thất bại, `a.txt` vẫn được đóng. `compare` ở đây là hàm xử lý của ứng dụng.

Khi danh sách tệp được quyết định lúc chạy, dùng `ExitStack`:

```python
from contextlib import ExitStack


def count_total_lines(paths):
    with ExitStack() as stack:
        streams = [
            stack.enter_context(open(path, encoding="utf-8"))
            for path in paths
        ]
        return sum(sum(1 for _ in stream) for stream in streams)
```

Nếu mở tệp thứ ba lỗi, hai tệp đã mở trước đó được đóng. Khi hoàn thành, tài nguyên được giải phóng theo thứ tự vào sau, ra trước, tương tự các khối `with` lồng nhau.

`stack.callback(resource.close)` hữu ích với tài nguyên không hỗ trợ context manager. Đăng ký cleanup ngay sau khi cấp phát thành công, trước khi thực hiện bước tiếp theo có thể thất bại:

```python
with ExitStack() as stack:
    resource = create_resource()
    stack.callback(resource.close)
    configure_resource(resource)
    use_resource(resource)
```

Ba hàm trên biểu diễn các bước tích hợp của ứng dụng, không phải API của thư viện chuẩn. Nếu `create_resource()` tự cấp phát nhiều phần rồi lỗi trước khi trả về, chính hàm đó vẫn phải thu hồi phần đã tạo. `ExitStack` không thể đóng tài nguyên mà nó chưa nhận được.

Các callback đăng ký bằng `callback()` không nhận thông tin ngoại lệ và không thể dùng giá trị trả về để triệt tiêu ngoại lệ. Không nên hoán đổi tùy tiện `callback()` với `enter_context()`, vì chúng biểu diễn hai hợp đồng khác nhau.

## 5. Giao dịch và tuổi thọ kết nối là hai vấn đề riêng

Có hai câu hỏi khác nhau khi làm việc với cơ sở dữ liệu:

1. Khi nào thay đổi được commit hoặc rollback?
2. Khi nào kết nối được đóng hoặc trả về pool?

Không thể trả lời cả hai chỉ bằng cách nhìn thấy một từ khóa `with`. Ví dụ, context manager của `sqlite3.Connection` quản lý commit/rollback nhưng **không tự đóng kết nối**.

Ví dụ dưới đây dùng Python 3.12 trở lên và cấu hình rõ chế độ giao dịch bằng `autocommit=False`:

```python
import sqlite3
from contextlib import closing
from pathlib import Path


def add_note(database: Path, content: str) -> int:
    with closing(sqlite3.connect(database, autocommit=False)) as connection:
        with connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS notes "
                "(id INTEGER PRIMARY KEY, content TEXT NOT NULL)"
            )
            cursor = connection.execute(
                "INSERT INTO notes(content) VALUES (?)",
                (content,),
            )
            note_id = cursor.lastrowid

        # Đã rời phạm vi giao dịch thành công nhưng kết nối vẫn mở.
        assert note_id is not None
        return note_id
    # closing() thực hiện close() cả khi có return hoặc ngoại lệ.
```

Trong ví dụ:

- `with connection` commit khi khối hoàn tất bình thường; nếu khối lỗi thì rollback.
- `closing(...)` phụ trách đóng kết nối sau cùng.
- Dùng tham số truy vấn thay vì nối nội dung người dùng vào SQL.
- Tạo bảng trong hàm chỉ để ví dụ tự chứa. Ứng dụng triển khai thực tế thường tách thay đổi schema thành quy trình migration.
- `autocommit=False` thuộc API Python 3.12+. Không chép nguyên tham số đó sang Python cũ hơn hoặc sang driver khác.

Nếu thêm gửi email sau câu lệnh `INSERT`, rollback SQL không thể thu hồi email đã gửi. Context manager không tạo ra một giao dịch phân tán cho cơ sở dữ liệu, mạng và filesystem. Với tác dụng phụ cần nhất quán, phải thiết kế riêng, chẳng hạn ghi sự kiện vào bảng outbox trong cùng giao dịch rồi để worker gửi sau.

Với web application, một cách chia phạm vi thường gặp là:

```text
Vòng đời ứng dụng: tạo pool
    Request A: mượn kết nối -> mở giao dịch -> commit/rollback -> trả kết nối
    Request B: mượn kết nối -> mở giao dịch -> commit/rollback -> trả kết nối
Khi dừng ứng dụng: đóng pool
```

Đây là mô hình sở hữu, không phải cú pháp áp dụng được cho mọi ORM. Một session có thể giữ identity map, theo dõi thay đổi và trạng thái giao dịch; không nên chia sẻ cùng session mutable giữa các request đồng thời chỉ vì pool là tài nguyên dùng chung.

## 6. `async with` cho tài nguyên bất đồng bộ

Context manager bất đồng bộ cung cấp `__aenter__()` và `__aexit__()`. Hai bước vào/ra có thể cần `await`, ví dụ thiết lập kết nối hoặc chờ gửi xong dữ liệu trước khi đóng.

```python
async with async_resource_factory() as resource:
    await resource.perform_operation()
```

Đây là dạng sử dụng giao thức; `async_resource_factory` phải do thư viện hoặc ứng dụng cung cấp.

Khác biệt cần giữ rõ:

- `with` không tự biến thao tác I/O đồng bộ thành bất đồng bộ.
- `async with` không mặc nhiên làm đối tượng an toàn khi chia sẻ giữa nhiều task.
- Một coroutine trả về tài nguyên không tự động là async context manager. Phải dùng đúng giao thức mà API cung cấp.
- Nhiều tài nguyên async gắn với event loop đã tạo chúng; không nên tạo ở loop này rồi dùng hoặc đóng ở loop khác nếu thư viện không cho phép.

### 6.1. `@asynccontextmanager` và cleanup có `await`

Ví dụ mô phỏng dưới đây chỉ dùng thư viện chuẩn, không thực hiện kết nối mạng thật:

```python
import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator


class DemoClient:
    def __init__(self):
        self.connected = False
        self.closed = False

    async def connect(self):
        await asyncio.sleep(0)
        self.connected = True

    async def fetch(self, key: str) -> str:
        if not self.connected or self.closed:
            raise RuntimeError("Client chưa sẵn sàng hoặc đã đóng")
        await asyncio.sleep(0)
        return f"value:{key}"

    async def aclose(self):
        await asyncio.sleep(0)
        self.closed = True
        self.connected = False


@asynccontextmanager
async def open_client() -> AsyncIterator[DemoClient]:
    client = DemoClient()
    try:
        await client.connect()
        yield client
    finally:
        await client.aclose()
```

`try` bao quanh cả `connect()` để vẫn gọi cleanup nếu quá trình kết nối mới thành công một phần rồi thất bại. Với client thật, chỉ làm điều này khi hợp đồng của `aclose()` cho phép đóng đối tượng chưa khởi tạo đầy đủ; nếu không, factory phải theo dõi từng phần cấp phát và giải phóng tương ứng.

### 6.2. Async generator cũng có vòng đời

Một async generator có thể giữ tài nguyên trong `try/finally`. Nếu vòng lặp dừng sớm, dùng `aclosing` để việc hoàn tất generator diễn ra ngay trong phạm vi hiện tại:

```python
from contextlib import aclosing


async def first_match(events, predicate):
    async with aclosing(events):
        async for event in events:
            if predicate(event):
                return event
    return None
```

Hàm này nhận quyền đóng `events`, vì vậy bên gọi cần biết nó sẽ gọi `events.aclose()`. Không dùng mẫu này cho một đối tượng chỉ được mượn mà phần khác còn cần tiếp tục đọc.

## 7. Biến vòng đời ứng dụng thành nơi ghép nối tài nguyên

Ở tầng kiến trúc, nên có một điểm ghép nối chịu trách nhiệm:

1. Nhận cấu hình đã xác thực.
2. Tạo tài nguyên dùng chung.
3. Kiểm tra các phụ thuộc cần thiết để ứng dụng có thể nhận việc.
4. Truyền tài nguyên hoặc dịch vụ vào phần xử lý.
5. Thu hồi theo thứ tự ngược khi ứng dụng dừng hoặc startup lỗi.

Không nên mở kết nối mạng ngay khi import module:

```python
# Tránh đặt tác dụng phụ này ở cấp module:
# client = connect_to_external_service()
```

Import có thể diễn ra trong test runner, công cụ kiểm tra cấu hình, trình nạp ứng dụng hoặc nhiều worker. Tác dụng phụ lúc import làm việc kiểm thử, khởi động lại và xác định quyền sở hữu khó hơn.

### 7.1. Vòng đời async độc lập với framework

Đoạn sau tiếp tục dùng `DemoClient` và `open_client()` ở trên:

```python
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator


@dataclass(frozen=True)
class Runtime:
    client: DemoClient


@asynccontextmanager
async def application_lifespan() -> AsyncIterator[Runtime]:
    async with AsyncExitStack() as stack:
        client = await stack.enter_async_context(open_client())

        # Kiểm tra tối thiểu trước khi công bố ứng dụng sẵn sàng.
        await client.fetch("startup-check")

        yield Runtime(client=client)


async def handle_request(runtime: Runtime, key: str) -> str:
    # Chỉ mượn client; không tự đóng ở cuối request.
    return await runtime.client.fetch(key)


async def main():
    async with application_lifespan() as runtime:
        result = await handle_request(runtime, "item-42")
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
```

Nếu kiểm tra startup lỗi, `AsyncExitStack` đóng client đã mở và lỗi được truyền ra ngoài. Nếu thân ứng dụng lỗi, client cũng được đóng. Khi có thêm tài nguyên, đăng ký chúng với stack ngay sau khi cấp phát thành công.

`frozen=True` chỉ ngăn gán lại trường của `Runtime`; nó không làm `DemoClient` trở thành đối tượng immutable hoặc tự động an toàn về concurrency. Khi thay bằng HTTP client hoặc pool thật, phải kiểm tra phạm vi chia sẻ mà thư viện hỗ trợ.

Có thể xem đồ thị phụ thuộc như sau:

```mermaid
flowchart TD
    Config["Xác thực cấu hình"] --> Pool["Mở pool và đăng ký cleanup"]
    Pool --> Client["Mở HTTP client và đăng ký cleanup"]
    Client --> Check["Kiểm tra startup"]
    Check -->|Thành công| Worker["Chạy worker mượn pool và client"]
    Check -->|Thất bại| CloseClient["Đóng HTTP client"]
    Worker --> Stop["Ngừng nhận job mới"]
    Stop --> Drain["Chờ hoặc hủy và chờ các job đang chạy"]
    Drain --> CloseClient
    CloseClient --> ClosePool["Đóng pool"]
    ClosePool --> End["Kết thúc hoặc truyền lỗi ra ngoài"]
```

Nếu worker phụ thuộc vào pool và client, phải khởi động chúng trước worker và dừng worker trước khi đóng chúng. Đăng ký vào stack theo thứ tự phụ thuộc giúp thứ tự thoát ngược phản ánh đúng yêu cầu đó.

Sơ đồ thể hiện đường startup thành công và lỗi tại bước kiểm tra sau khi đã mở đủ hai tài nguyên. Nếu mở client thất bại trước khi đăng ký nó vào stack, stack vẫn đóng pool; riêng phần client mới cấp phát phải do factory của client thu hồi, như quy tắc setup thất bại một phần ở mục 4.

### 7.2. Gắn với CLI, WSGI và ASGI

| Loại ứng dụng | Điểm đặt vòng đời | Lưu ý |
| --- | --- | --- |
| CLI đồng bộ | Hàm `main()` hoặc hàm điều phối một lần chạy | Mở tài nguyên sau khi phân tích tham số; đóng trước khi tiến trình kết thúc |
| CLI bất đồng bộ | Coroutine chính bên trong `asyncio.run()` | Tạo và đóng tài nguyên async trong cùng vòng đời event loop |
| WSGI | Cơ chế startup/shutdown của server hoặc worker đang dùng | WSGI không định nghĩa giao thức lifespan tương đương ASGI; không giả định mọi server có cùng hook |
| ASGI | Cơ chế lifespan của framework/server | Chỉ đánh dấu sẵn sàng sau startup; tài nguyên tồn tại trong vòng đời tương ứng |
| Worker hàng đợi | Hàm chạy worker và phạm vi xử lý từng job | Pool có thể sống suốt worker, nhưng giao dịch/session cần được tách theo job |

Nếu ví dụ lifecycle của framework chỉ là một hàm factory, phải xác nhận server thực sự gọi nó. Định nghĩa `application_lifespan()` không có nghĩa một server bất kỳ sẽ tự tìm và thực thi nó.

Với nhiều process worker, mỗi process thường cần tạo tài nguyên runtime của riêng mình. Pool gồm 10 kết nối trên mỗi process với 4 process có thể tạo tổng cộng đến 40 kết nối, chưa tính công cụ khác. Không chia sẻ tùy tiện socket hoặc kết nối được tạo trước khi fork; phải theo hướng dẫn triển khai của driver và server.

## 8. Dừng mềm: không đóng tài nguyên khi công việc còn dùng

Một trình tự shutdown điển hình:

```text
Ngừng nhận việc mới
    -> chờ request/job đang chạy trong thời hạn cho phép
    -> yêu cầu các tác vụ nền dừng
    -> chờ chúng hoàn tất hoặc hủy theo chính sách
    -> rollback/giải phóng phạm vi công việc còn lại
    -> đóng pool và client dùng chung
    -> kết thúc tiến trình
```

Thứ tự cụ thể phụ thuộc ứng dụng, nhưng nguyên tắc không đổi: **dừng bên sử dụng trước khi thu hồi tài nguyên mà bên đó đang dùng**.

Một tác vụ tạo bằng `asyncio.create_task()` không tự trở thành một phần được quản lý của vòng đời ứng dụng. Cần giữ tham chiếu, quan sát lỗi, yêu cầu dừng và `await` kết quả khi shutdown. Với nhóm tác vụ có cùng chủ sở hữu, có thể dùng cơ chế structured concurrency như `asyncio.TaskGroup` trong Python 3.11+ để ràng buộc việc chờ và truyền lỗi. Tuy nhiên, thoát `TaskGroup` bình thường sẽ chờ các task; nó không tự biết khi nào một vòng lặp vô hạn phải dừng. Vẫn cần tín hiệu dừng hoặc chính sách hủy rõ ràng.

Các yêu cầu vận hành nên được quyết định trước:

- Thời gian tối đa dành cho xử lý dở và cleanup là bao lâu?
- Job chưa hoàn tất có được retry không, và thao tác có idempotent không?
- Lỗi của tác vụ nền có làm ứng dụng không còn sẵn sàng nhận việc không?
- Nếu đóng một tài nguyên lỗi, có tiếp tục cố đóng các tài nguyên độc lập khác không?

`ExitStack` và `AsyncExitStack` tiếp tục xử lý các bước thoát đã đăng ký khi một bước thoát phát sinh ngoại lệ. Chúng không tự đặt timeout, không tự chọn mức độ nghiêm trọng của lỗi và không thay thế giám sát vận hành.

### Hủy tác vụ không phải lỗi nghiệp vụ thông thường

`asyncio.CancelledError` kế thừa trực tiếp từ `BaseException`. Đặt cleanup trong `finally` và để tín hiệu hủy tiếp tục truyền đi. Nếu phải bắt để ghi nhận trạng thái, thường phải `raise` lại sau đó.

Cleanup async có thể cần `await`, nên không thể coi nó là bất khả gián đoạn. Một lần hủy tiếp theo, timeout bên ngoài hoặc tiến trình bị kill vẫn có thể ngăn cleanup hoàn tất. Các cơ chế bảo vệ cleanup khỏi cancellation phải được thiết kế cùng giới hạn thời gian và chính sách của runtime; không bọc toàn bộ ứng dụng bằng bảo vệ hủy vô thời hạn.

Không dựa vào `__del__()` hoặc garbage collector để đóng tài nguyên quan trọng. Thời điểm chạy không phải ranh giới nghiệp vụ đáng tin cậy. `atexit` cũng không thay thế vòng đời rõ ràng, không xử lý mọi kiểu kết thúc tiến trình và không phải nơi phù hợp để mới bắt đầu điều phối cleanup async.

## 9. Kiểm thử hợp đồng sở hữu và đường lỗi

Kiểm thử không chỉ hỏi “kết quả trả về có đúng không?” mà còn hỏi “sau kết quả đó, còn tài nguyên nào sống sai phạm vi không?”.

Với `application_lifespan()` đã định nghĩa, có thể viết kiểm tra cơ bản bằng `assert`:

```python
async def check_normal_exit():
    async with application_lifespan() as runtime:
        client = runtime.client
        assert client.connected
        assert not client.closed
        assert await handle_request(runtime, "x") == "value:x"
    assert client.closed


async def check_exception_exit():
    class ExpectedFailure(Exception):
        pass

    try:
        async with application_lifespan() as runtime:
            client = runtime.client
            raise ExpectedFailure("Mô phỏng lỗi xử lý")
    except ExpectedFailure:
        pass
    else:
        raise AssertionError("Ngoại lệ đã bị nuốt")

    assert client.closed
```

Đây là các coroutine kiểm tra minh họa; có thể `await` chúng từ một coroutine kiểm thử hoặc chạy riêng bằng `asyncio.run()`. Trong bộ test thực tế, dùng assertion và fixture của test runner đang chọn, nhưng giữ nguyên những điều kiện cần kiểm chứng.

Bổ sung các tình huống sau khi thay mô phỏng bằng tài nguyên thật:

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Startup thành công | Chỉ công bố runtime sau khi tài nguyên thiết yếu sẵn sàng |
| Tài nguyên thứ hai khởi tạo lỗi | Tài nguyên thứ nhất được thu hồi |
| Thân xử lý lỗi | Cleanup chạy và ngoại lệ không bị nuốt ngoài chủ đích |
| Request kết thúc | Trả kết nối/session của request nhưng không đóng pool toàn ứng dụng |
| Worker dừng | Mọi task do ứng dụng sở hữu đã được chờ hoặc xử lý theo chính sách |
| Cleanup có lỗi | Các cleanup còn lại vẫn được thử; lỗi và chuỗi nguyên nhân quan sát được |
| Có nhiều lần chạy độc lập | Không dùng lại client đã đóng hoặc tài nguyên gắn với event loop cũ |

Có thể dùng một danh sách sự kiện để xác minh thứ tự `open A`, `open B`, `close B`, `close A` mà không cần mở kết nối thật. Integration test riêng sẽ kiểm tra hành vi cụ thể của pool, driver, server và cancellation.

## Sản phẩm mẫu: CLI tổng hợp tệp và công bố báo cáo

**Bối cảnh và dữ kiện:** Một CLI nhận nhiều tệp UTF-8, đếm các dòng không rỗng rồi tạo báo cáo JSON. `first.txt` chứa `alpha`, một dòng trống và `beta`; `second.txt` chứa `gamma`. Lệnh cần tạo báo cáo tổng cộng 3 dòng không rỗng. Nếu một đầu vào không đọc được, phải đóng các tệp đã mở và không thay báo cáo cũ.

Lưu chương trình độc lập sau thành `resource_report.py`. Chương trình dùng Python 3.9 trở lên và thư viện chuẩn, không cần dịch vụ mạng hoặc cơ sở dữ liệu:

```python
import argparse
import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory


def build_report(sources: list[Path], destination: Path) -> dict:
    if any(source.resolve() == destination.resolve() for source in sources):
        raise ValueError("Tệp báo cáo không được trùng tệp đầu vào")

    with ExitStack() as stack:
        inputs = []
        for source in sources:
            stream = stack.enter_context(source.open("r", encoding="utf-8"))
            inputs.append((source, stream))

        entries = [
            {
                "path": str(source),
                "nonempty_lines": sum(1 for line in stream if line.strip()),
            }
            for source, stream in inputs
        ]
        report = {
            "files": entries,
            "total_nonempty_lines": sum(row["nonempty_lines"] for row in entries),
        }

        temporary = Path(
            stack.enter_context(
                TemporaryDirectory(prefix="report-", dir=destination.parent)
            )
        )
        staged = temporary / "report.json"
        with staged.open("w", encoding="utf-8") as output:
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.write("\n")

        # Chỉ công bố sau khi bản tạm đã ghi và đóng thành công.
        os.replace(staged, destination)

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Đếm dòng không rỗng của các tệp")
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = build_report(args.sources, args.output)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Không tạo được báo cáo: {exc}", file=sys.stderr)
        return 1
    print(f"Đã ghi {args.output}: {report['total_nonempty_lines']} dòng không rỗng")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Tạo đầu vào và gọi CLI trong một thư mục làm việc có quyền ghi; các lệnh dưới đây dành cho shell POSIX:

```sh
printf 'alpha\n\nbeta\n' > first.txt
printf 'gamma\n' > second.txt
python resource_report.py first.txt second.txt --output report.json
```

Đầu ra chuẩn là `Đã ghi report.json: 3 dòng không rỗng`, mã thoát `0`, và dữ liệu JSON trong `report.json` là (cách xuống dòng được rút gọn ở đây):

```json
{
  "files": [
    {"path": "first.txt", "nonempty_lines": 2},
    {"path": "second.txt", "nonempty_lines": 1}
  ],
  "total_nonempty_lines": 3
}
```

**Phân tích thiết kế:**

1. CLI sở hữu các tệp mà nó tự mở; mỗi tệp được đăng ký ngay vào `ExitStack`. Nếu mở đầu vào tiếp theo lỗi, các đầu vào trước đó được đóng mà không cần tự quản lý danh sách cleanup trong `except`.
2. `build_report()` trả về dữ liệu JSON độc lập với stream, không trả tài nguyên đã đóng. Phạm vi sử dụng các stream nằm hoàn toàn trong phạm vi stack.
3. Bản tạm được đặt trong thư mục cha của đích để cùng filesystem với đích. `os.replace()` là điểm công bố; lỗi đọc hoặc ghi bản tạm trước điểm đó không thay báo cáo đang có. Đây không phải cam kết dữ liệu bền vững qua mất điện, cũng không phải giao dịch cho mọi tác dụng phụ.
4. Thoát `with staged.open(...)` trước khi thay tên bảo đảm bộ đệm đã được xử lý và handle ghi đã đóng. `TemporaryDirectory` được cleanup trước các stream đầu vào do thứ tự LIFO; ở đây nó không còn phụ thuộc vào các stream đó.

**Nhánh ngoại lệ và trường hợp biên:**

- Chạy với `first.txt missing.txt` khi tệp thứ hai không tồn tại: CLI báo lỗi trên stderr, mã thoát `1`; stream của `first.txt` được đóng, báo cáo cũ không đổi vì chưa đến bước công bố.
- Đầu vào có byte không hợp lệ theo UTF-8: lỗi có thể xuất hiện trong lúc duyệt stream, nhưng stack vẫn thu hồi toàn bộ các tệp đã mở và không công bố báo cáo thiếu dữ liệu.
- Tệp rỗng cho kết quả `0`, không phải lỗi. Đích trùng đường dẫn đầu vào sau khi phân giải bị từ chối để tránh ghi đè đầu vào; ví dụ giả định không có tiến trình khác thay đường dẫn đồng thời và không dùng hard link để tạo bí danh đầu vào/đích.
- Thư mục cha của đích phải tồn tại và có quyền ghi. Nếu tạo/ghi bản tạm hoặc `os.replace()` lỗi trước khi thay thế thành công, lỗi được báo và tài nguyên tạm được thu hồi; nếu lỗi cleanup xảy ra sau khi thay thế thành công thì không được suy luận rằng báo cáo đã bị hoàn tác.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Thấy `with connection:` rồi cho rằng kết nối SQLite đã đóng. | Manager có thể chỉ commit/rollback, giữ khóa hoặc ghi dấu vết; hiểu sai hợp đồng làm kết nối sống quá phạm vi. | Tách nghĩa vụ giao dịch và đóng: dùng `with closing(connection):` bao ngoài `with connection:` như mục 5, hoặc API đóng đúng của driver đang dùng. |
| Mỗi request tự tạo mọi HTTP client dù thư viện hỗ trợ pool dùng chung. | Phạm vi ngắn có thể đơn giản nhưng mất tái sử dụng pool, tăng số lần bắt tay và chi phí kết nối; không tự bảo đảm an toàn hơn. | Tạo client trong lifespan nếu hợp đồng concurrency cho phép, truyền vào request để mượn và chỉ đóng khi shutdown; vẫn tách session/giao dịch riêng theo request. |
| Mở kết nối thành biến global ngay khi import module. | Quyền sở hữu bị che giấu, test phụ thuộc thứ tự, công cụ import hoặc worker mới có thể mở tài nguyên ngoài ý muốn. | Đưa việc tạo vào hàm lifespan hoặc `main()`, truyền `Runtime`/dependency vào handler và kiểm tra import không tạo tài nguyên. |
| Bọc HTTP hoặc email và SQL trong một `with` rồi coi mọi thứ được rollback chung. | Context manager quản lý phạm vi, không tự rollback tác dụng phụ ở hệ thống khác hoặc tệp đã công bố; retry có thể gửi trùng. | Dùng giao dịch SQL cho dữ liệu SQL; với tác dụng phụ ngoài SQL, thiết kế outbox/idempotency và kiểm thử lỗi sau khi tác dụng phụ đã xảy ra. |
| Bắt mọi lỗi cleanup rồi bỏ qua để luôn báo thành công. | Dữ liệu chưa flush hoặc tài nguyên chưa thu hồi có thể bị che; lỗi gốc cũng dễ mất khi cleanup lỗi tiếp. | Chọn rõ lỗi nào chỉ ghi nhận và lỗi nào làm lệnh thất bại; giữ chuỗi nguyên nhân khi log, để stack tiếp tục thử các cleanup còn lại và không trả thành công giả. |
| Request đóng client dùng chung rồi lifespan lại đóng lần nữa. | Hai chủ sở hữu cạnh tranh; không có bảo đảm mọi thư viện chịu được đóng lặp, request sau có thể dùng đối tượng đã đóng. | Quy định lifespan là chủ sở hữu duy nhất, request chỉ mượn; chỉ làm cleanup gọi lại an toàn khi thiết kế/thư viện cho phép, không dựa vào sự khoan dung khi đóng hai lần. |

## Bài thực hành

### Bài 1 — Tệp được mượn không được đóng

Đầu vào là text stream `StringIO("a\n\nb\n")` do bên gọi sở hữu, hoặc đường dẫn tới tệp UTF-8 có cùng nội dung. Viết `count_lines(source)` trả về `2`, đóng tệp nếu hàm tự mở nhưng giữ stream được mượn ở trạng thái mở. Đầu ra cần có hàm và hai phép kiểm tra về giá trị trả về và quyền sở hữu, không chỉ kiểm tra số dòng.

### Bài 2 — Setup lỗi sau khi đã mở một tài nguyên

Một factory `acquire(name, events)` thêm `open:<name>` vào danh sách sự kiện khi thành công, trả đối tượng có `close()` thêm `close:<name>`. Với tên `B`, factory phát sinh `RuntimeError` trước khi cấp phát; với `A`, nó thành công. Dùng `ExitStack` để thử mở `A` rồi `B`. Đầu ra cần là đoạn mã giữ nguyên ngoại lệ và xác nhận danh sách cuối cùng đúng `['open:A', 'close:A']`, không có bước đóng tài nguyên `B` chưa được tạo.

### Bài 3 — Async generator dừng sớm

Đầu vào là async generator phát `1`, `2`, `3` và thêm `closed` vào danh sách sự kiện trong `finally`. Viết coroutine lấy phần tử đầu tiên lớn hơn `1` bằng `aclosing`. Đầu ra cần trả về `2` và xác nhận `closed` đã xuất hiện ngay khi coroutine trả về, không đợi garbage collector; ghi rõ coroutine có nhận quyền đóng generator hay không.

### Bài 4 — Thiết kế vòng đời dịch vụ xử lý tài liệu

Một dịch vụ xử lý tài liệu có ba loại tài nguyên:

- Một HTTP client dùng để tải dữ liệu, hỗ trợ dùng chung giữa các task trong cùng event loop.
- Một pool cơ sở dữ liệu thuộc vòng đời mỗi process worker.
- Với mỗi job: một kết nối mượn từ pool, một giao dịch và một thư mục tạm.

Dịch vụ còn có một tác vụ nền đọc hàng đợi. Không có yêu cầu chia sẻ tài nguyên giữa các process.

Hãy thực hiện:

1. Vẽ phạm vi sở hữu cho từng tài nguyên và chỉ ra bên có quyền đóng.
2. Viết khung `application_lifespan()` dùng `AsyncExitStack`. Ghi rõ đâu là API giả định của thư viện, không giả làm hàm thư viện chuẩn.
3. Sắp thứ tự startup và shutdown để tác vụ nền không dùng pool đã đóng.
4. Chọn ranh giới commit/rollback cho từng job. Nêu cách xử lý nếu gửi HTTP thành công nhưng ghi cơ sở dữ liệu thất bại.
5. Đề xuất ít nhất một kiểm thử startup lỗi một phần và một kiểm thử thân job phát sinh ngoại lệ.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

```python
from contextlib import nullcontext
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory


def count_lines(source):
    manager = (
        open(source, encoding="utf-8")
        if isinstance(source, (str, Path))
        else nullcontext(source)
    )
    with manager as stream:
        return sum(1 for line in stream if line.strip())


borrowed = StringIO("a\n\nb\n")
assert count_lines(borrowed) == 2
assert not borrowed.closed
borrowed.close()  # Chính bên gọi thu hồi stream được mượn.

with TemporaryDirectory() as directory:
    path = Path(directory) / "lines.txt"
    path.write_text("a\n\nb\n", encoding="utf-8")
    assert count_lines(path) == 2
    # Theo dõi riêng stream do hàm tự mở để kiểm chứng nó đã đóng.
    from unittest.mock import patch

    owned = path.open(encoding="utf-8")
    with patch("builtins.open", return_value=owned):
        assert count_lines(path) == 2
    assert owned.closed
```

`nullcontext` không đóng đối tượng được mượn; `open()` trả manager đóng tệp khi rời khối. Phép kiểm tra `owned.closed` quan sát trực tiếp nghĩa vụ cleanup, không suy diễn từ việc hàm trả đúng số dòng.

### Bài 2

```python
from contextlib import ExitStack


class Resource:
    def __init__(self, name, events):
        self.name = name
        self.events = events

    def close(self):
        self.events.append(f"close:{self.name}")


def acquire(name, events):
    if name == "B":
        raise RuntimeError("Không mở được B")
    events.append(f"open:{name}")
    return Resource(name, events)


events = []
try:
    with ExitStack() as stack:
        first = acquire("A", events)
        stack.callback(first.close)
        second = acquire("B", events)
        stack.callback(second.close)
except RuntimeError as exc:
    assert str(exc) == "Không mở được B"
else:
    raise AssertionError("Lỗi setup đã bị triệt tiêu")
assert events == ["open:A", "close:A"]
```

Callback của `A` được đăng ký trước bước có thể lỗi. `B` không được trả về nên không có callback cho nó; nếu factory đã cấp phát một phần trước khi lỗi thì chính factory phải cleanup phần đó.

### Bài 3

```python
import asyncio
from contextlib import aclosing


async def numbers(events):
    try:
        for value in (1, 2, 3):
            yield value
    finally:
        events.append("closed")


async def first_over_one(generator):
    # Hợp đồng: nhận quyền đóng generator, kể cả khi return sớm.
    async with aclosing(generator):
        async for value in generator:
            if value > 1:
                return value
    return None


async def check():
    events = []
    assert await first_over_one(numbers(events)) == 2
    assert events == ["closed"]


if __name__ == "__main__":
    asyncio.run(check())
```

`return` rời khỏi `async with`, nên `aclosing` chờ `aclose()` và `finally` của generator trước khi người gọi nhận kết quả. Không áp dụng hợp đồng này khi generator chỉ được mượn để đọc một phần rồi giao lại.

### Bài 4

Pool và HTTP client do lifecycle của process tạo và đóng. Tác vụ nền chỉ mượn chúng, nhưng chính lifecycle phải sở hữu và chờ tác vụ đó. Từng job sở hữu phạm vi mượn kết nối, giao dịch và thư mục tạm của mình; hoàn tất job không được đóng pool chung.

Sơ đồ sở hữu dùng mũi tên liền cho quyền sở hữu/phạm vi quản lý và mũi tên nét đứt cho quan hệ mượn:

```mermaid
flowchart TD
    Life["Lifespan của process"] --> Pool["Pool"]
    Life --> Client["HTTP client"]
    Life --> Consumer["Task consumer"]
    Consumer --> Job["Phạm vi job"]
    Job --> Connection["Kết nối mượn cần trả lại"]
    Job --> Transaction["Giao dịch cần commit hoặc rollback"]
    Job --> Temp["Thư mục tạm cần xóa"]
    Consumer -.-> Pool
    Consumer -.-> Client
```

Tạo pool/client trước khi chạy consumer; dừng consumer và xử lý các job đang chạy trước khi đóng pool/client. Nếu một bước startup sau khi mở pool thất bại, pool vẫn phải được thu hồi. Nếu cần nhất quán giữa tác dụng phụ HTTP và SQL, chỉ thêm `with` là chưa đủ: cần xét idempotency, retry hoặc một cơ chế phối hợp phù hợp.

Khung dưới đây là **hợp đồng tích hợp giả định**, không phải API thư viện chuẩn: `open_pool`, `open_http_client` và `run_consumer` do ứng dụng/adapter cung cấp. Hai factory phải trả async context manager tự xử lý lỗi cấp phát một phần; consumer phải ngừng nhận job khi `stop` được đặt và hoàn tất job đang chạy. Nhờ vậy `await task` thực sự kết thúc trước khi đóng pool/client.

```python
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager


@asynccontextmanager
async def application_lifespan(open_pool, open_http_client, run_consumer):
    async with AsyncExitStack() as stack:
        pool = await stack.enter_async_context(open_pool())
        client = await stack.enter_async_context(open_http_client())
        stop = asyncio.Event()
        task = asyncio.create_task(run_consumer(pool, client, stop))
        try:
            yield {"pool": pool, "client": client}
        finally:
            stop.set()
            await task
```

Đây là khung shutdown hợp tác, chưa có timeout/hủy cưỡng bức; consumer không tuân thủ tín hiệu dừng có thể làm shutdown chờ mãi. Khi tích hợp thật, bổ sung giới hạn thời gian, hủy và chờ task theo chính sách runtime. Muốn phát hiện consumer lỗi ngay trong lúc đang phục vụ thay vì chỉ tại shutdown, cần thêm giám sát hoặc structured concurrency phù hợp.

Ranh giới SQL là một job: mượn kết nối, mở giao dịch, ghi các thay đổi của job rồi commit khi hoàn tất; lỗi trước commit phải rollback và trả kết nối, đồng thời xóa thư mục tạm. Nếu HTTP đã thành công mà SQL lỗi thì rollback SQL không thu hồi HTTP. Với yêu cầu gửi dữ liệu ra ngoài, có thể ghi ý định vào outbox cùng giao dịch; khi retry một thao tác HTTP đã xảy ra, cần khóa idempotency hoặc đối soát thay vì gửi lại mù quáng.

Hai kiểm thử tối thiểu: (1) cho factory client lỗi sau khi pool đã mở, xác nhận pool đóng và consumer chưa chạy; (2) làm job lỗi trước commit, xác nhận rollback, trả kết nối, xóa thư mục tạm, còn pool/client vẫn mở cho các job khác. Thêm kiểm tra thứ tự shutdown: consumer kết thúc trước `close client` rồi `close pool`, vì hai tài nguyên này vẫn được consumer mượn.

</details>

## Câu hỏi tự kiểm tra

1. Giá trị gán sau `as` có nhất thiết là đối tượng context manager không? Điều đó ảnh hưởng gì đến quyền đóng?
2. Nếu `__enter__()` cấp phát tài nguyên A rồi lỗi khi tạo B, ai phải giải phóng A?
3. Vì sao `with connection:` của SQLite không đủ để kết luận kết nối đã đóng?
4. `stack.callback(resource.close)` khác `stack.enter_context(manager)` thế nào về thông tin ngoại lệ và khả năng triệt tiêu lỗi?
5. Vì sao đóng pool trước khi chờ task nền dừng là sai, dù mỗi job có `finally`?
6. Thoát `TaskGroup` bình thường có tự dừng vòng lặp consumer vô hạn không? Nếu task bị hủy, cleanup nên xử lý `CancelledError` thế nào?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Không. `__enter__()` có thể trả về một giao diện hoặc tài nguyên con; manager vẫn chịu trách nhiệm cleanup theo hợp đồng. Không được suy ra rằng đối tượng được mượn sau `as` có quyền đóng tài nguyên dùng chung.
2. Chính logic khởi tạo của manager/factory phải giải phóng A, vì `__exit__()` của manager chưa vào thành công không được gọi. Có thể dùng stack nội bộ để đăng ký ngay phần đã cấp phát và thu hồi nếu bước sau lỗi.
3. Manager của kết nối SQLite xử lý commit/rollback chứ không đóng kết nối. Cần thêm `closing()` hoặc gọi `close()` đúng phạm vi để kết thúc tuổi thọ kết nối, độc lập với ranh giới giao dịch.
4. `callback()` chỉ gọi hàm với đối số đã đăng ký, không truyền bộ ba thông tin ngoại lệ và không dùng giá trị trả về để triệt tiêu lỗi. `enter_context()` thực thi giao thức manager; `__exit__()` nhận thông tin lỗi và có thể triệt tiêu lỗi nếu trả truthy.
5. Task có thể tiếp tục cần pool để hoàn tất hoặc rollback. Đóng pool sớm phá hợp đồng mượn tài nguyên; phải ngừng nhận việc, chờ hoặc hủy và chờ task trước khi thu hồi pool.
6. Không; thoát bình thường chờ task nên consumer vô hạn vẫn cần tín hiệu dừng/chính sách hủy. `CancelledError` thuộc `BaseException`; cleanup thường đặt trong `finally`, nếu bắt riêng thì thường phải truyền lại sau cleanup để không biến tín hiệu hủy thành thành công. Cleanup có `await` vẫn có thể bị gián đoạn bởi lần hủy tiếp theo hoặc giới hạn bên ngoài.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi tệp, kết nối, client, pool và task có đúng một chủ sở hữu được chỉ rõ trong giao diện hoặc lifecycle.
- [ ] Hàm nhận tài nguyên được mượn không đóng nó; tài nguyên tự mở được thu hồi trước khi hàm kết thúc phạm vi.
- [ ] Context manager đã vào thành công cleanup cả khi có `return` và ngoại lệ; lỗi nghiệp vụ không bị triệt tiêu ngoài chủ đích.
- [ ] Setup nhiều bước đã được thử với lỗi ở bước sau và xác nhận thu hồi mọi phần cấp phát trước đó.
- [ ] Ranh giới commit/rollback được xác định riêng với việc đóng/trả kết nối; không chia sẻ session mutable giữa các request/job đồng thời.
- [ ] Tài nguyên async được tạo, dùng và đóng trong event loop/phạm vi mà thư viện hỗ trợ.
- [ ] Import module không mở kết nối; server/worker thực sự chạy hook startup/shutdown đã chọn.
- [ ] Shutdown ngừng nhận việc và chờ các task do ứng dụng sở hữu trước khi đóng pool/client; có thời hạn và chính sách hủy rõ ràng.
- [ ] Kiểm thử quan sát được lỗi cleanup và xác nhận các cleanup độc lập còn lại vẫn được thử, không báo thành công giả.
- [ ] Số pool/kết nối đã tính theo tổng process worker và không tái sử dụng kết nối trước fork trái hợp đồng driver.
- [ ] Tác dụng phụ HTTP/email/tệp đã công bố không bị coi là tự rollback theo SQL; đường retry có chính sách idempotency hoặc đối soát.

## Kết luận

Context manager biến trách nhiệm giải phóng thành một phần dễ thấy của luồng chương trình. Vòng đời ứng dụng đặt các phạm vi đó vào đúng tầng kiến trúc: tài nguyên dùng chung thuộc startup/shutdown, tài nguyên riêng thuộc request/job và giao dịch thuộc đơn vị công việc.

Khi thiết kế một thành phần mới, hãy trả lời ba câu trước khi viết mã xử lý: **ai sở hữu tài nguyên, phạm vi sống của nó là gì, và đường lỗi nào phải thu hồi phần đã tạo?** Khi ba câu này rõ ràng, `with`, `async with`, `ExitStack` và `AsyncExitStack` trở thành công cụ thực thi hợp đồng, thay vì chỉ là cú pháp đóng tệp.

## Tài liệu tham khảo

- [Python Language Reference — The `with` statement](https://docs.python.org/3/reference/compound_stmts.html#the-with-statement): Tra trình tự gọi `__enter__`, `__exit__` và cách ngoại lệ được truyền hoặc triệt tiêu khi thoát phạm vi.
- [Python Standard Library — `contextlib`](https://docs.python.org/3/library/contextlib.html): Tra `contextmanager`, `asynccontextmanager`, `ExitStack`, `AsyncExitStack`, `nullcontext` và `aclosing` khi ghép các phạm vi sở hữu.
- [Python Standard Library — Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra `TaskGroup`, việc chờ/hủy task và các lưu ý về cancellation khi thiết kế shutdown async.
- [Python Standard Library — `sqlite3`](https://docs.python.org/3/library/sqlite3.html): Tra hợp đồng context manager của kết nối, điều khiển giao dịch và tham số `autocommit` theo phiên bản Python.
- [ASGI Specification — Lifespan Protocol](https://asgi.readthedocs.io/en/latest/specs/lifespan.html): Tra thông điệp startup/shutdown và phạm vi event loop cho tài nguyên thuộc vòng đời ứng dụng ASGI.
