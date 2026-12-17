# Quản lý context, connection và session giữa các tác vụ

> **Trọng tâm bài học:** Xác định quyền sở hữu context, connection và session khi nhiều tác vụ chạy xen kẽ. **Nguyên tắc cốt lõi:** Chỉ chia sẻ dữ liệu bất biến hoặc factory/pool được thư viện hỗ trợ; giữ session và giao dịch trong phạm vi chủ sở hữu, dọn dẹp cả khi lỗi hoặc hủy.

## Mục tiêu học tập

- Phân biệt context thực thi, connection, ORM session và pool theo trạng thái cùng vòng đời.
- Dự đoán giá trị `ContextVar` khi tạo tác vụ và khôi phục giá trị bằng token trong `finally`.
- Thiết kế phạm vi session riêng cho các tác vụ độc lập và một giao dịch cho các bước cần tính nguyên tử.
- Phân tích đường dọn dẹp khi lỗi, timeout hoặc hủy mà không nhầm hủy coroutine với dừng thread.
- Rà soát công việc nền, shutdown và giới hạn đồng thời để tránh tài nguyên đóng sớm hoặc bế tắc.

Một ứng dụng Python có thể xử lý nhiều yêu cầu, truy vấn và công việc nền cùng lúc. Bài toán không chỉ là khởi chạy thêm tác vụ, mà còn là xác định **tác vụ nào sở hữu trạng thái nào, được giữ tài nguyên đến khi nào và ai phải thu hồi tài nguyên khi có lỗi**. Nếu các ranh giới này không rõ, chương trình có thể trả kết quả đúng trong thử nghiệm tuần tự nhưng lẫn thông tin người dùng, dùng chung giao dịch hoặc hết kết nối khi chạy đồng thời.

Trong phạm vi xây dựng ứng dụng Python từ dòng lệnh đến dịch vụ web, bài này tập trung vào context của luồng thực thi, kết nối cơ sở dữ liệu và session làm việc. Các ví dụ dùng định danh giả, dữ liệu nhỏ và tài nguyên cục bộ. Ví dụ bất đồng bộ dùng Python 3.11 trở lên để có `asyncio.TaskGroup` và `asyncio.timeout`; không cần dịch vụ mạng thật để hiểu các nguyên tắc.

## Ba loại trạng thái cần phân biệt

### Context của một công việc

Context là thông tin giúp diễn giải công việc hiện tại, chẳng hạn mã yêu cầu `req-demo-17`, mã tác vụ `job-demo-03`, ngôn ngữ hiển thị hoặc thời hạn xử lý. Phần lớn những thông tin này nên nhỏ, bất biến và có thể ghi log an toàn.

Có hai cách truyền context thường gặp:

- **Truyền tường minh:** đưa `request_id`, thông tin xác thực đã kiểm tra hoặc cấu hình vào tham số hàm. Cách này làm phụ thuộc rõ ràng và phù hợp với dữ liệu ảnh hưởng trực tiếp đến kết quả nghiệp vụ.
- **Truyền theo context thực thi:** dùng `contextvars.ContextVar` cho thông tin xuyên suốt nhiều tầng gọi, điển hình là mã tương quan trong log. Cách này tránh phải thêm một tham số chỉ phục vụ log vào mọi hàm.

Context không đồng nghĩa với tài nguyên. Một mã yêu cầu có thể được sao chép sang tác vụ con; một giao dịch đang mở thì không thể an toàn chỉ bằng việc sao chép tham chiếu.

### Connection là kênh giao tiếp có trạng thái

Connection là kết nối tới cơ sở dữ liệu hoặc hệ thống khác. Nó có thể mang trạng thái giao dịch, con trỏ, cấu hình phiên ở phía máy chủ, bộ đệm và hoạt động I/O chưa hoàn tất. Hai coroutine cùng dùng một đối tượng connection không có nghĩa driver sẽ tự biến chúng thành hai giao dịch độc lập.

Connection pool quản lý một tập kết nối để mượn và trả. Pool có thể được thiết kế để nhiều tác vụ sử dụng, nhưng điều đó **không suy ra rằng một connection đang được mượn cũng được sử dụng đồng thời**. Quy tắc phải được xác định ở từng lớp.

### Session là một đơn vị làm việc, không phải lúc nào cũng là kết nối

Từ “session” có nhiều nghĩa trong ứng dụng:

| Đối tượng | Chứa gì | Ranh giới sử dụng thường phù hợp |
| --- | --- | --- |
| ORM session | Đối tượng đã nạp, thay đổi đang theo dõi, trạng thái giao dịch | Một đơn vị công việc; không dùng đồng thời giữa các tác vụ |
| Session đăng nhập | Danh tính hoặc tham chiếu tới trạng thái xác thực | Theo cơ chế bảo mật của ứng dụng, không phải theo vòng đời connection |
| HTTP client/session | Pool kết nối HTTP, cookie, cấu hình yêu cầu | Có thể dùng ở cấp ứng dụng nếu thư viện hỗ trợ; trạng thái từng yêu cầu phải tách riêng |
| Context thực thi | Mã yêu cầu, mã tác vụ, thông tin log | Theo một luồng công việc logic |

Một ORM session có thể chỉ lấy connection từ pool khi truy vấn đầu tiên xảy ra. Đóng ORM session không nhất thiết là đóng socket vật lý; thư viện có thể trả connection về pool. Ngược lại, đóng toàn bộ pool là thao tác cấp ứng dụng và không được thực hiện sau từng yêu cầu.

Trong SQLAlchemy, cần phân biệt `Engine`/`AsyncEngine`, `Connection`/`AsyncConnection` và `Session`/`AsyncSession`. Những tên gần giống không có cùng quy tắc chia sẻ. Một `AsyncSession` là đối tượng có trạng thái và không được dùng đồng thời cho nhiều tác vụ độc lập.

## Thiết kế quyền sở hữu trước khi viết mã đồng thời

Một cách sắp xếp phổ biến trong dịch vụ ASGI là:

```mermaid
flowchart TD
    App["Tiến trình ứng dụng / vòng lặp sự kiện"] --> Pool["Engine hoặc client, kèm pool được hỗ trợ"]
    App --> A["Công việc A"]
    App --> B["Công việc B"]
    A --> SA["Session A và transaction A"]
    B --> SB["Session B và transaction B"]
    Pool --> CA["Connection đang cho A mượn"]
    Pool --> CB["Connection đang cho B mượn"]
    SA --> CA
    SB --> CB
```

Đây là mô hình quyền sở hữu, không phải cam kết rằng mỗi session luôn chiếm một connection. Việc lấy và trả connection phụ thuộc vào thư viện và thời điểm thực hiện thao tác.

### Các bất biến cần giữ

1. **Một tài nguyên phải có chủ sở hữu vòng đời rõ ràng.** Chủ sở hữu biết khi nào tạo, khi nào trả về pool hoặc đóng, và đường lỗi nào phải dọn dẹp.
2. **Không để tác vụ sống lâu hơn tài nguyên mà nó đang dùng.** Không trả session về trước rồi mong một tác vụ nền tiếp tục truy vấn trên session đó.
3. **Chỉ chia sẻ đối tượng được thiết kế để chia sẻ.** Dùng chung factory hoặc pool thường khác với dùng chung session, cursor hay transaction.
4. **Dữ liệu trả khỏi phạm vi tài nguyên phải tự chứa.** Trả chuỗi, số, bản ghi đã chuyển đổi hoặc đối tượng dữ liệu đã nạp đủ, thay vì cursor hay ORM object còn cần tải lười.
5. **Mọi đường thoát đều phải có đường dọn dẹp.** Thành công, ngoại lệ, timeout và hủy tác vụ đều thuộc vòng đời thông thường của ứng dụng.

Một bảng quyết định giúp tránh nhầm phạm vi:

| Thành phần | Ai thường tạo | Ai thường kết thúc | Có truyền sang tác vụ con không? |
| --- | --- | --- | --- |
| Cấu hình bất biến | Khởi động ứng dụng | Kết thúc ứng dụng | Có, dưới dạng dữ liệu |
| Pool hoặc session factory | Khởi động từng tiến trình phù hợp | Shutdown của tiến trình đó | Có, nếu thư viện hỗ trợ phạm vi luồng/vòng lặp tương ứng |
| ORM session hoặc connection đang mượn | Đơn vị công việc | Chính đơn vị công việc | Không dùng đồng thời; truyền factory để mỗi tác vụ tự mở |
| Transaction | Khối nghiệp vụ cần tính nguyên tử | Commit hoặc rollback của khối đó | Không tách thành nhiều tác vụ cùng sử dụng |
| Mã yêu cầu | Điểm vào yêu cầu | Reset khi rời phạm vi | Có thể sao chép làm thông tin tương quan |
| Response stream hoặc cursor | Một thao tác cụ thể | Đọc xong hoặc đóng trong cùng phạm vi | Chỉ chuyển quyền sở hữu khi hợp đồng API quy định rõ |

“Dùng theo từng request” là điểm bắt đầu, không phải quy tắc tuyệt đối. Một request có thể tạo nhiều nhánh đồng thời, mỗi nhánh cần session riêng. Một tác vụ nền không phải request HTTP nhưng vẫn có đơn vị công việc và session riêng. Một request dài có thể thực hiện nhiều giao dịch ngắn, thay vì giữ một giao dịch suốt thời gian chờ người dùng hoặc dịch vụ khác.

## ContextVar: tách context logic, không nhân bản tài nguyên

Biến toàn cục thông thường dùng chung giữa các request trong cùng tiến trình. `threading.local()` tách theo thread, nhưng nhiều coroutine có thể chạy trên cùng một thread nên nó không đủ để tách request trong ứng dụng `asyncio`.

`ContextVar` lưu giá trị theo context thực thi. Khi tạo một `asyncio.Task` theo cách thông thường, tác vụ nhận một bản sao context hiện tại ở **thời điểm tạo tác vụ**. Thay đổi giá trị biến context ở tác vụ cha sau đó không tự cập nhật giá trị trong tác vụ con đã tạo.

### Ví dụ: hai tác vụ nhận hai mã tương quan khác nhau

```python
import asyncio
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="outside")


async def show_context(label: str) -> None:
    await asyncio.sleep(0)
    print(label, request_id.get())


async def main() -> None:
    token = request_id.set("req-demo-17")
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(show_context("A"))
            request_id.set("req-demo-18")
            group.create_task(show_context("B"))
    finally:
        request_id.reset(token)

    print("parent", request_id.get())


if __name__ == "__main__":
    asyncio.run(main())
```

Các dòng của A và B có thể xuất hiện theo thứ tự khác nhau. Giá trị cần quan sát là A nhận `req-demo-17`, B nhận `req-demo-18`, còn sau khi reset, cha trở lại `outside`. Thay đổi ở cha nằm trong phạm vi được bao bởi `try/finally`; token khôi phục giá trị trước khi vào phạm vi đó.

Trong một ứng dụng thực tế, mỗi điểm vào thường có mẫu sau:

```python
async def handle_request(incoming_id: str) -> str:
    # incoming_id là mã giả định đã được kiểm tra định dạng và giới hạn độ dài.
    token = request_id.set(incoming_id)
    try:
        return await build_response()
    finally:
        request_id.reset(token)
```

`build_response()` ở đây là hàm nghiệp vụ của ứng dụng, không phải API của thư viện. Việc reset cần đặt trong `finally` để context ngoài không bị giữ lại khi có ngoại lệ. Không dùng mã yêu cầu do bên ngoài cung cấp làm bằng chứng xác thực hay quyết định quyền truy cập.

### Bản sao context không phải bản sao sâu của giá trị

Giả sử context chứa một dictionary hoặc một session:

```python
# Phản ví dụ: các tác vụ có thể vẫn giữ tham chiếu tới cùng một dictionary.
state = ContextVar("state")
state.set({"tags": []})
```

Mặc dù các tác vụ có context riêng, danh sách trong dictionary có thể vẫn là cùng một đối tượng. Một tác vụ gọi `state.get()["tags"].append("checked")` có thể làm tác vụ khác nhìn thấy thay đổi. Sao chép ánh xạ context không tự sao chép đệ quy mọi đối tượng bên trong.

Vì vậy:

- Ưu tiên chuỗi, số, tuple bất biến hoặc đối tượng dữ liệu bất biến trong `ContextVar`.
- Nếu cần thay đổi một giá trị, tạo giá trị mới và `set()` trong phạm vi cục bộ thay vì sửa đối tượng dùng chung tại chỗ.
- Không đặt connection, session, cursor hoặc đối tượng request có vòng đời ngắn vào context để “dễ lấy ở mọi nơi”. Việc làm này giấu phụ thuộc và không giải quyết quyền sở hữu.
- Không lưu toàn bộ token truy cập, cookie hoặc dữ liệu cá nhân vào context log.

### Khi đi qua ranh giới thread hoặc process

`asyncio.to_thread()` truyền context hiện tại sang công việc ở thread. Đây vẫn không phải giấy phép dùng connection gắn với thread của tác vụ gọi. Hàm chạy trong thread nên tạo và đóng tài nguyên phù hợp với thread đó. Các lần `set()` ở thread không tự hợp nhất ngược vào context của tác vụ gọi.

Không mặc định rằng mọi lời gọi `run_in_executor()` đều tự truyền context giống `to_thread()`. Khi thật sự cần truyền context tường minh sang thread, có thể dùng `copy_context()` cho **từng lần nộp việc**, rồi dùng phương thức `ctx.run` để gọi hàm với các đối số của công việc. Không dùng cùng một đối tượng `Context` để đi vào đồng thời ở nhiều thread.

Qua process hoặc hàng đợi công việc, truyền dữ liệu có thể tuần tự hóa như `job_id`, `correlation_id` và tham số nghiệp vụ. Không gửi session, connection hay toàn bộ context thực thi. Worker đích tự tạo context và tài nguyên của chính nó; thông tin danh tính vẫn phải được kiểm tra theo ranh giới tin cậy của hệ thống.

## Ví dụ hoàn chỉnh: mỗi tác vụ có session riêng

Một công cụ dòng lệnh cần đọc ba mã `ITEM-A`, `ITEM-B`, `ITEM-C` từ catalog giả lần lượt có tên `Bút mẫu`, `Sổ mẫu`, `Kẹp mẫu`, rồi in ba bản ghi kết quả. Mỗi công việc gắn mã log riêng; chỉ tối đa hai công việc được vào vùng tài nguyên. Đoạn chương trình đầy đủ dưới đây mô phỏng vòng đời một session, không thực hiện truy vấn mạng hay thay thế driver cơ sở dữ liệu. Semaphore chỉ giới hạn số đơn vị công việc được vào vùng tài nguyên; nó **không phải connection pool thật**. Session giả kiểm tra tác vụ sở hữu để làm lộ lỗi chuyển nhầm tài nguyên sang tác vụ khác.

```python
import asyncio
from contextlib import asynccontextmanager
from contextvars import ContextVar

job_id: ContextVar[str] = ContextVar("job_id", default="outside")
CATALOG = {"ITEM-A": "Bút mẫu", "ITEM-B": "Sổ mẫu", "ITEM-C": "Kẹp mẫu"}


class DemoSession:
    def __init__(self) -> None:
        self.owner = asyncio.current_task()
        self.closed = False

    async def read_name(self, item_code: str) -> str:
        if self.closed or asyncio.current_task() is not self.owner:
            raise RuntimeError("Session đã đóng hoặc sai tác vụ sở hữu")
        await asyncio.sleep(0)  # Nhường lượt, không giả lập một phép đo hiệu năng.
        return CATALOG[item_code]

    async def close(self) -> None:
        self.closed = True


@asynccontextmanager
async def open_session():
    session = DemoSession()
    try:
        yield session
    finally:
        await session.close()


async def read_item(item_code: str, capacity: asyncio.Semaphore) -> dict[str, str]:
    token = job_id.set(f"job-demo-{item_code}")
    try:
        async with capacity:
            async with open_session() as session:
                name = await session.read_name(item_code)
                return {"job_id": job_id.get(), "code": item_code, "name": name}
    finally:
        job_id.reset(token)


async def main() -> None:
    capacity = asyncio.Semaphore(2)
    async with asyncio.timeout(2):
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(read_item(code, capacity))
                for code in ("ITEM-A", "ITEM-B", "ITEM-C")
            ]

    for task in tasks:
        print(task.result())


if __name__ == "__main__":
    asyncio.run(main())
```

Đầu ra dự kiến khi cả ba công việc hoàn tất bình thường, theo thứ tự danh sách `tasks`:

```text
{'job_id': 'job-demo-ITEM-A', 'code': 'ITEM-A', 'name': 'Bút mẫu'}
{'job_id': 'job-demo-ITEM-B', 'code': 'ITEM-B', 'name': 'Sổ mẫu'}
{'job_id': 'job-demo-ITEM-C', 'code': 'ITEM-C', 'name': 'Kẹp mẫu'}
```

Ba quyết định thiết kế:

1. **Tách thông tin và tài nguyên:** ba công việc chỉ dùng chung catalog không bị sửa trong chương trình và semaphore; mỗi công việc tự đặt context và mở session. Nhờ vậy mã log có thể khác nhau mà session không bị dùng chéo tác vụ.
2. **Đặt giới hạn bên ngoài phạm vi session:** chỉ tối đa hai công việc vào vùng tài nguyên, tác vụ đang chờ semaphore chưa mở session. Semaphore điều tiết tải, còn `open_session()` chịu trách nhiệm đóng tài nguyên.
3. **Thu kết quả sau khi kết thúc nhóm:** mỗi công việc tạo dictionary tự chứa, đóng session rồi reset context; `TaskGroup` chờ các tác vụ con kết thúc trước khi chương trình lấy kết quả. Thứ tự in không phụ thuộc thứ tự hoàn thành.

**Nhánh ngoại lệ:** nếu thay một mã đầu vào bằng `ITEM-X`, `CATALOG[item_code]` phát sinh `KeyError`. Khối session vẫn đi qua `finally` để đóng, rồi khối ngoài reset context. `TaskGroup` yêu cầu hủy các tác vụ anh em còn chạy và chờ chúng kết thúc; lỗi này được đưa ra trong nhóm ngoại lệ thay vì đi tiếp tới vòng in kết quả như thể toàn bộ lô thành công. Tác vụ đã hoàn tất có thể vẫn có kết quả, nhưng chương trình không công bố một báo cáo thành công toàn lô. Đây là mô phỏng đọc dữ liệu; việc hủy không chứng minh một thao tác ghi ở hệ thống khác đã được hoàn tác.

Thử phân tích thay đổi sau, không cần chạy mã:

```python
# Sai với hợp đồng sở hữu của DemoSession:
async with open_session() as session:
    async with asyncio.TaskGroup() as group:
        group.create_task(session.read_name("ITEM-A"))
        group.create_task(session.read_name("ITEM-B"))
```

Session được tạo trong tác vụ cha, nhưng hai tác vụ con cùng dùng nó. Dù khối `TaskGroup` nằm trong khối session và tránh được lỗi đóng sớm, nó vẫn không làm đối tượng trở thành an toàn để chia sẻ. Trong ORM thật, hậu quả có thể là lỗi thao tác chồng chéo hoặc trộn trạng thái giao dịch, thay vì thông báo kiểm tra rõ ràng như session giả.

Hai cách sửa có ý nghĩa khác nhau:

- Nếu hai thao tác là hai đơn vị công việc độc lập, mỗi tác vụ con tự mở session bằng factory.
- Nếu hai thao tác thuộc một giao dịch nguyên tử, giữ một session trong một tác vụ và thực hiện các thao tác tuần tự bên trong giao dịch đó.

## Giao dịch phải theo ranh giới nghiệp vụ, không theo số tác vụ

### Cần tính nguyên tử thì không chia một giao dịch thành nhiều chủ sở hữu

Giả sử cập nhật số lượng của `ITEM-A` và tạo bản ghi điều chỉnh của chính mặt hàng đó phải cùng thành công hoặc cùng thất bại. Mẫu dễ kiểm soát là:

```text
Một tác vụ
└── Một session
    └── Một transaction
        ├── Cập nhật số lượng
        ├── Ghi bản ghi điều chỉnh
        └── Commit nếu cả hai bước thành công
```

Không khởi chạy hai tác vụ, mỗi tác vụ commit một nửa, rồi coi `TaskGroup` là giao dịch bao ngoài. Nhóm tác vụ quản lý vòng đời và lỗi của coroutine; nó không tạo ra tính nguyên tử trong cơ sở dữ liệu. Khi một tác vụ đã commit, việc hủy tác vụ còn lại không hoàn tác được commit đó.

Nếu muốn tính toán song song, có thể làm các phép tính độc lập trước, sau đó dùng một giao dịch ngắn để xác minh điều kiện và ghi kết quả. Điều kiện có thể đã đổi trong lúc tính toán nên bước xác minh cuối vẫn quan trọng.

### Mẫu ORM bất đồng bộ

Đoạn sau minh họa cấu trúc với SQLAlchemy bất đồng bộ. `session_factory` là một `async_sessionmaker` đã được ứng dụng cấu hình khi khởi động. Đây là hàm minh họa nhận phụ thuộc, không phải chương trình độc lập hay hướng dẫn kết nối tới máy chủ thật.

```python
from sqlalchemy import text


async def fetch_marker(session_factory, marker: str) -> dict[str, str]:
    async with session_factory() as session:
        async with session.begin():
            result = await session.execute(
                text("SELECT :marker AS marker"),
                {"marker": marker},
            )
            value = result.scalar_one()
            # Đọc kết quả khi session vẫn thuộc phạm vi đang mở.
            output = {"marker": str(value)}
        # Khối transaction đã hoàn tất thành công trước khi trả output.
        return output
```

Mỗi tác vụ gọi `fetch_marker()` sẽ mở session riêng. Ở cấu trúc này, `session.begin()` quản lý commit khi khối kết thúc bình thường và rollback khi có lỗi; khối session quản lý đóng session. Nếu commit thất bại, lời gọi không được báo thành công chỉ vì đã tạo xong `output`.

Một số điểm dễ nhầm khi áp dụng vào mô hình dữ liệu thật:

- Không mở truy vấn trước rồi tùy tiện gọi `begin()` như thể session chưa có giao dịch; ORM có thể đã tự bắt đầu giao dịch.
- Không đưa ORM object còn thuộc identity map sang tác vụ khác rồi cùng sửa nó.
- Sau commit, cơ chế hết hạn dữ liệu hoặc tải lười có thể yêu cầu I/O bổ sung. Việc chuyển thành dữ liệu tự chứa phải nạp đủ những trường cần dùng trong phạm vi hợp lệ.
- Đóng session và trả connection không thay thế quyết định commit/rollback. Không dựa vào garbage collector để hoàn tất nghiệp vụ.
- Savepoint giải quyết một số tình huống rollback lồng bên trong giao dịch, không biến một connection thành nhiều kênh giao dịch độc lập cho các tác vụ chạy song song.

### Session riêng vẫn có thể tranh chấp dữ liệu

Tách session giải quyết quyền sở hữu ở phía chương trình, không tự giải quyết mọi xung đột trong cơ sở dữ liệu. Hai session có thể đọc cùng một giá trị rồi ghi đè lẫn nhau, hoặc cùng cố tạo một bản ghi đáng lẽ chỉ tồn tại một lần.

Tùy yêu cầu nghiệp vụ, còn cần ràng buộc duy nhất, kiểm tra phiên bản, câu lệnh cập nhật có điều kiện, khóa hoặc mức cô lập phù hợp. Không giữ transaction đang khóa dữ liệu trong khi chờ một cuộc gọi mạng không liên quan. Khi retry, tạo lại đơn vị công việc với trạng thái đã được làm sạch; không dùng tiếp một session còn lỗi giao dịch.

Đặc biệt, lỗi kết nối trong lúc commit có thể khiến ứng dụng không biết commit đã xảy ra hay chưa. Không tự động lặp một thao tác ghi không có tính lặp an toàn. Cần mã thao tác duy nhất hoặc cơ chế đối chiếu phù hợp với nghiệp vụ, thay vì coi mọi timeout là “chưa ghi gì”.

## Kết nối theo từng thread: ví dụ SQLite ngoại tuyến

Với công việc đồng bộ trong thread pool, giữ nguyên nguyên tắc: nhận dữ liệu đầu vào, tạo connection ở đúng nơi dùng, hoàn tất giao dịch, đóng connection và trả dữ liệu tự chứa. Ví dụ sau tạo một cơ sở dữ liệu tạm có hai dòng giả; mỗi thread cập nhật một dòng qua connection của riêng nó.

```python
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


def increment_item(db_path: Path, item_code: str) -> tuple[str, int]:
    # Connection được tạo trong chính thread thực hiện công việc.
    with closing(sqlite3.connect(str(db_path), timeout=2.0)) as connection:
        with connection:
            cursor = connection.execute(
                "UPDATE items SET quantity = quantity + 1 WHERE code = ?",
                (item_code,),
            )
            try:
                if cursor.rowcount != 1:
                    raise ValueError("Không tìm thấy mã mặt hàng giả lập")
            finally:
                cursor.close()

            cursor = connection.execute(
                "SELECT quantity FROM items WHERE code = ?",
                (item_code,),
            )
            try:
                row = cursor.fetchone()
                if row is None:
                    raise ValueError("Mặt hàng giả lập không còn tồn tại")
                quantity = int(row[0])
            finally:
                cursor.close()
        # Khối with connection đã commit; closing sẽ đóng trước khi trả về.
        return item_code, quantity


def main() -> None:
    with TemporaryDirectory(prefix="python-context-demo-") as directory:
        db_path = Path(directory) / "items.sqlite3"
        with closing(sqlite3.connect(str(db_path))) as connection:
            with connection:
                connection.execute(
                    "CREATE TABLE items (code TEXT PRIMARY KEY, quantity INTEGER NOT NULL)"
                ).close()
                connection.executemany(
                    "INSERT INTO items(code, quantity) VALUES (?, ?)",
                    [("ITEM-A", 3), ("ITEM-B", 8)],
                ).close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(increment_item, db_path, code)
                for code in ("ITEM-A", "ITEM-B")
            ]
            for future in futures:
                print(future.result())


if __name__ == "__main__":
    main()
```

Trong điều kiện hoàn tất bình thường, hai kết quả là `('ITEM-A', 4)` và `('ITEM-B', 9)`. Vòng lặp lấy kết quả theo thứ tự danh sách future, không phải thứ tự công việc hoàn thành. Không coi đây là phép đo hiệu năng: SQLite vẫn giới hạn khả năng ghi đồng thời và có thể khiến một giao dịch phải chờ giao dịch khác.

Những chi tiết quan trọng hơn phép tăng số lượng:

- `with connection:` xử lý commit/rollback của giao dịch theo chế độ giao dịch đang dùng, **không tự đóng connection**. `closing` mới đảm nhận việc đóng trong ví dụ này.
- Không tạo connection ở thread chính rồi truyền vào hai worker. Không dùng `check_same_thread=False` như một cách tự động bảo đảm an toàn đồng thời; tắt kiểm tra thread không cung cấp quy tắc điều phối giao dịch.
- Chỉ truyền đường dẫn và mã mặt hàng cho worker, không truyền cursor hoặc giao dịch đang mở.
- Thread pool kết thúc và connection đã đóng trước khi thư mục tạm được xóa.
- `timeout=2.0` giới hạn thời gian chờ khóa theo cơ chế SQLite, không phải hạn chót tổng thể cho mọi bước của công việc.

Nếu đưa một hàm kiểu này vào `asyncio.to_thread()`, connection vẫn phải được tạo bên trong hàm đồng bộ. Hủy coroutine đang chờ `to_thread()` không bảo đảm dừng ngay hàm đang chạy trong thread. Do đó, không được xóa tài nguyên hoặc kết luận rollback đã hoàn tất chỉ vì tác vụ chờ ở phía `asyncio` đã bị hủy.

## Timeout, cancellation và dọn dẹp theo thứ tự ngược

### Dọn dẹp không chỉ có ở nhánh thành công

Giữ phạm vi tài nguyên ngắn và dùng context manager để biểu diễn cấu trúc:

```text
Mượn connection
  → bắt đầu transaction
    → thực hiện thao tác
    → commit hoặc rollback
  → trả connection về pool
```

Nếu chương trình xử lý từng bước bằng những lệnh rời rạc và chỉ gọi `close()` sau truy vấn, một ngoại lệ giữa chừng sẽ bỏ qua lệnh đó. `try/finally`, `with` và `async with` giúp buộc các đường thoát đi qua phần dọn dẹp.

Tuy nhiên, context manager không tạo ra bảo đảm tuyệt đối trước mọi sự cố. Tiến trình bị buộc dừng hoặc mất điện có thể không chạy `finally`. Chính driver, pool và cơ sở dữ liệu còn phải có cơ chế phát hiện kết nối hỏng, thu hồi và phục hồi thích hợp.

### Không nuốt hủy tác vụ

Trong `asyncio`, hủy tác vụ thường xuất hiện dưới dạng `asyncio.CancelledError` tại điểm có thể tạm dừng. Không bắt lỗi này rồi trả về một kết quả “thành công” giả. Khi cần ghi nhận hoặc dọn dẹp bổ sung, hãy ném lại ngoại lệ sau đó.

`CancelledError` không thuộc nhóm `Exception` thông thường trong các phiên bản Python được dùng ở bài này. Mã chỉ có `except Exception:` không phải cơ chế bao phủ mọi trường hợp cần rollback. Ưu tiên context manager giao dịch của thư viện và `finally` cho tài nguyên; không viết lại quản lý giao dịch một cách tùy tiện.

`asyncio.timeout()` có thể hủy phần việc bên trong để áp đặt thời hạn. Hạn chót của coroutine không đồng nghĩa truy vấn đã dừng ở máy chủ, thread đã dừng hoặc giao dịch chắc chắn chưa commit. Cần phân biệt:

- Timeout khi chờ lấy connection từ pool.
- Timeout của thao tác truy vấn do driver hoặc cơ sở dữ liệu thực hiện.
- Timeout tổng thể của request hoặc tác vụ.
- Thời gian cần để hủy thao tác và dọn dẹp connection sau lỗi.

Không trả connection về pool khi nó còn ở trạng thái không xác định. Dùng cơ chế rollback, invalidate hoặc loại bỏ connection do driver/pool cung cấp. Một connection không thể phục hồi an toàn không nên được cho yêu cầu kế tiếp mượn.

### Đừng dùng shield để che một vòng đời thiếu thiết kế

`asyncio.shield()` có thể bảo vệ một awaitable khỏi việc bị hủy theo tác vụ đang chờ nó, nhưng không tự làm cho kết quả có tính nguyên tử, không bảo đảm tài nguyên sống đủ lâu và không xử lý mọi nguồn hủy. Đặt shield quanh toàn bộ công việc dễ tạo ra tác vụ tiếp tục dùng session sau khi request đã trả về.

Nếu thư viện yêu cầu một giai đoạn dọn dẹp được bảo vệ, phải quản lý tác vụ dọn dẹp đó rõ ràng, giữ tài nguyên đến khi nó hoàn tất và đặt chính sách thời gian phù hợp. Mẫu mặc định vẫn là structured concurrency cùng context manager được thư viện hỗ trợ, không phải thêm shield ở mọi nơi.

### Nhiều tài nguyên tùy điều kiện

Khi phải mở một số tài nguyên dựa trên cấu hình, `contextlib.AsyncExitStack` có thể gom trách nhiệm đóng chúng. Mẫu khái niệm:

```python
from contextlib import AsyncExitStack


async def use_resources(open_first, open_second):
    async with AsyncExitStack() as stack:
        first = await stack.enter_async_context(open_first())
        second = await stack.enter_async_context(open_second())
        return await combine_as_data(first, second)
```

`open_first`, `open_second` và `combine_as_data` là các phụ thuộc do ứng dụng cung cấp. Tài nguyên được thoát theo thứ tự ngược với thứ tự mở. Nếu mở tài nguyên thứ hai thất bại, stack vẫn thoát tài nguyên thứ nhất. Kết quả trả về phải là dữ liệu tự chứa, không phải iterator cần đọc tiếp từ một tài nguyên vừa bị đóng.

Exit stack giải quyết thứ tự dọn dẹp. Nó không tự tạo ra một giao dịch phân tán cho hai cơ sở dữ liệu, cũng không làm các tài nguyên trở nên an toàn khi dùng chung giữa nhiều tác vụ.

## Tác vụ con, công việc nền và vòng đời ứng dụng web

### Tác vụ con thuộc cùng yêu cầu

Nếu kết quả của các tác vụ con cần để tạo response, giữ chúng trong cấu trúc như `TaskGroup`. Khi một tác vụ con lỗi theo cơ chế của nhóm, các tác vụ còn lại được yêu cầu hủy và nhóm chờ chúng kết thúc trước khi thoát. Các lỗi có thể được đưa ra dưới dạng nhóm ngoại lệ; không nên chỉ xử lý như một kết quả tùy chọn bị thiếu.

Cần đặt scope tài nguyên đúng phía của nhóm:

- Truyền factory cho tác vụ con; tác vụ con tự mở và đóng session của nó.
- Nếu một tài nguyên thật sự có hợp đồng cho phép chia sẻ, phạm vi sở hữu phải bao trùm toàn bộ nhóm tác vụ dùng nó.
- Không dựa vào việc các coroutine “chạy trên một thread” để khẳng định không có xen kẽ. Mỗi điểm `await` có thể cho tác vụ khác chạy.

### Công việc nền sống lâu hơn yêu cầu

Mẫu nguy hiểm trong một handler là dùng `asyncio.create_task()` để tạo tác vụ nền, truyền session của request cho nó rồi trả response. Framework có thể đóng session trong khi tác vụ nền chưa bắt đầu truy vấn. `create_task()` cũng có thể sao chép context của request, khiến thông tin tưởng đã kết thúc vẫn tồn tại trong tác vụ nền.

Một thông điệp công việc nên có dạng dữ liệu tối thiểu:

```python
job = {
    "job_id": "job-demo-03",
    "correlation_id": "req-demo-17",
    "item_code": "ITEM-A",
}
```

Worker nhận thông điệp, kiểm tra dữ liệu, thiết lập context mới cho công việc, mở session riêng, xử lý rồi đóng và reset. `correlation_id` chỉ liên kết log với yêu cầu gốc; nó không trao quyền truy cập. Quyền thực thi công việc phải được thiết kế và kiểm tra riêng, không chỉ sao chép danh tính từ một context cũ.

Một tác vụ `create_task()` trong bộ nhớ không phải hàng đợi bền vững. Nếu công việc phải sống qua lần khởi động lại hoặc cần retry có kiểm soát, ứng dụng cần cơ chế công việc nền phù hợp. Trong cả hai trường hợp, chủ sở hữu phải biết công việc nào còn chạy, ghi nhận lỗi và xử lý shutdown; không để task trôi nổi mà không ai thu kết quả.

### Khởi động và shutdown

Trong dịch vụ web, thường tạo engine, pool hoặc HTTP client tại lifecycle của từng worker ứng dụng. Sau đó inject factory hoặc client vào điểm xử lý. Không tạo một pool mới cho mọi truy vấn và cũng không mang một connection đang mở từ tiến trình cha sang các worker sau khi fork.

Với tài nguyên bất đồng bộ, giữ đúng phạm vi vòng lặp sự kiện mà thư viện yêu cầu. Không mặc định một async pool có thể dùng qua nhiều lần `asyncio.run()` hoặc qua các event loop khác nhau. Với WSGI dùng nhiều thread, chọn pool/driver phù hợp và giữ session gắn với đơn vị công việc; không dùng một session toàn cục cho mọi request.

Shutdown có kiểm soát thường theo thứ tự:

1. Ngừng nhận thêm công việc mới.
2. Chờ các công việc đang chạy trong khoảng cho phép, hoặc yêu cầu hủy có kiểm soát.
3. Chờ chúng hoàn tất việc dọn dẹp và ghi nhận công việc còn dang dở.
4. Đóng pool/client cấp ứng dụng sau khi không còn công việc sử dụng.

Đóng pool trước rồi mới chờ các task là đảo ngược quan hệ sở hữu.

## Chọn mức đồng thời theo khả năng của tài nguyên

Mỗi tác vụ có session riêng không có nghĩa tạo bao nhiêu tác vụ cũng được. Nếu pool có 4 connection nhưng khởi chạy đồng loạt 200 tác vụ giữ connection lâu, phần lớn tác vụ chỉ đang xếp hàng. Tăng số task có thể tăng bộ nhớ và timeout mà không tăng thông lượng.

Cần tính ít nhất ba ranh giới:

- **Số công việc đang được nhận:** có thể cần hàng đợi có giới hạn hoặc từ chối tải thừa.
- **Số công việc được vào vùng dùng tài nguyên:** điều tiết bằng worker count, semaphore hoặc cơ chế tương ứng.
- **Số connection vật lý:** giới hạn pool và giới hạn tại máy chủ cơ sở dữ liệu.

Ví dụ một triển khai giả có 3 tiến trình worker, mỗi tiến trình tối đa 4 connection, thì riêng phần pool này có thể mở tới `3 × 4 = 12` connection, chưa tính overflow, tiến trình nền, công cụ quản trị hay một bản triển khai khác đang chạy đồng thời. Cấu hình pool thường có phạm vi từng tiến trình, không phải giới hạn tự động trên toàn hệ thống.

Không giữ connection trong khi chỉ tính toán CPU hoặc chờ một thao tác không cần cơ sở dữ liệu. Tách bước chuẩn bị dữ liệu ra khỏi phạm vi mượn nếu nghiệp vụ cho phép, nhưng không tách một kiểm tra và một cập nhật vốn phải được bảo vệ trong cùng giao dịch.

Một kiểu bế tắc ứng dụng đáng chú ý:

```text
Pool chỉ còn một connection
Tác vụ cha giữ connection đó
  → chờ tác vụ con
Tác vụ con
  → chờ mượn một connection từ chính pool
```

Connection sẽ không được trả vì cha đang chờ con, trong khi con không thể tiến. Giải pháp là sửa phạm vi sở hữu hoặc thực hiện tuần tự trong giao dịch hiện tại nếu nghiệp vụ cần; chỉ tăng pool có thể che lỗi chứ không loại bỏ mô hình phụ thuộc nguy hiểm.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Ranh giới có thể bị vi phạm | Hướng kiểm tra và sửa |
| --- | --- | --- |
| Log của công việc này mang mã công việc khác | Biến toàn cục, thread-local dùng cho coroutine, hoặc context không được reset | Dùng `ContextVar` đúng scope; reset bằng token; chỉ lưu giá trị nhỏ |
| Lỗi thao tác đang diễn ra trên connection/session | Nhiều tác vụ cùng dùng một tài nguyên trạng thái | Truyền factory, tạo session mỗi tác vụ hoặc thực hiện tuần tự |
| Session đã đóng khi công việc nền truy vấn | Task sống lâu hơn request sở hữu session | Truyền dữ liệu công việc và mở session ở worker |
| Pool timeout khi tải tăng | Giữ connection quá lâu, rò rỉ, số task không giới hạn hoặc DB chậm | Đo thời gian chờ mượn và thời gian giữ; dùng context manager để trả connection và giới hạn số công việc vào vùng tài nguyên |
| Lỗi giao dịch xuất hiện ở yêu cầu kế tiếp | Connection được trả khi chưa rollback hoặc còn trạng thái không sạch | Dùng API quản lý transaction/pool; loại connection hỏng theo cơ chế thư viện |
| Truy cập thuộc tính sau response gây lỗi I/O/session | Kết quả còn phụ thuộc vào lazy loading hoặc tài nguyên đã đóng | Nạp đủ và chuyển thành dữ liệu tự chứa trước khi thoát scope |
| Hủy request nhưng CPU hoặc thao tác ghi vẫn tiếp tục | Hiểu nhầm hủy coroutine là dừng thread/driver ngay | Kiểm tra cơ chế hủy thật; theo dõi phần việc còn sống và kết quả giao dịch |
| Chỉ lỗi khi có nhiều worker | Chia sẻ tài nguyên qua fork, cấu hình pool nhân theo tiến trình, dùng sai loop | Khởi tạo tài nguyên trong lifecycle đúng worker; tính tổng giới hạn |

Khi quan sát vận hành, nên ghi mã công việc và mã tương quan riêng, thời gian chờ lấy connection, thời gian giữ connection, thời gian transaction, số timeout và số lần rollback. Không ghi câu truy vấn kèm dữ liệu nhạy cảm hoặc thông tin xác thực chỉ để tìm lỗi scope. Tránh dùng request ID làm nhãn metric có vô số giá trị; giữ định danh chi tiết trong log hoặc trace phù hợp.

## Bài thực hành

Các bài dưới đây là ca ngoại tuyến độc lập; hãy phân tích hoặc viết mã trên giấy, không cần chạy chương trình hay kết nối dịch vụ.

### Bài 1: sao chép context

Cha đặt `request_id` thành `req-demo-41`, tạo tác vụ X, rồi đổi thành `req-demo-42` và tạo tác vụ Y. Cả hai task được tạo bằng `asyncio.create_task()` theo cách thông thường. Không truyền đối tượng context tường minh.

- X và Y thấy giá trị nào?
- Nếu context còn chứa cùng một dictionary có danh sách `tags`, tác vụ X sửa danh sách tại chỗ có chắc được tách khỏi Y không?

**Đầu ra cần nộp:** bảng hai dòng X/Y và giá trị mã tương quan tương ứng; một câu giải thích về tham chiếu mutable và một cách tránh thay đổi dùng chung.

### Bài 2: lỗi trong phạm vi session

Xét riêng một lần gọi `read_item("ITEM-X", capacity)` của ví dụ hoàn chỉnh: `capacity` có hai suất rảnh, `job_id` của tác vụ đang là `outside`, catalog không có `ITEM-X`, không có lần hủy bổ sung trong lúc dọn dẹp. `DemoSession.close()` hoạt động bình thường.

**Đầu ra cần nộp:** vết thực thi từ lúc đặt context đến lúc lỗi thoát khỏi hàm, nêu trạng thái session, semaphore, context ở cuối; xác định có dictionary thành công hay không. Phân biệt lỗi nhận trực tiếp khi chờ riêng lời gọi này với lỗi khi đặt nó trong `TaskGroup`.

### Bài 3: một request có hai nhánh

Một handler có một ORM session. Nó mở hai tác vụ con, một nhánh đọc danh mục và một nhánh đọc tồn kho, rồi chờ cả hai để tạo response. Hai nhánh không cần cùng snapshot và không cập nhật dữ liệu.

- Nên truyền session hay session factory cho các tác vụ con?
- Kết quả trả về nên là ORM object chưa nạp đủ hay dữ liệu tự chứa?
- Nếu yêu cầu đổi thành hai thao tác ghi phải cùng commit, cấu trúc nào cần đổi?

**Đầu ra cần nộp:** hai bản phác thảo phạm vi sở hữu, một bản cho hai nhánh đọc độc lập và một bản cho hai bước ghi nguyên tử; kèm kiểu dữ liệu trả ra sau khi đóng session.

### Bài 4: giữ connection khi chờ con

Pool có hai connection. Hai request cùng lúc, mỗi request giữ một connection rồi chờ một tác vụ con của chính nó. Mỗi tác vụ con cần mượn thêm một connection từ cùng pool.

- Vì sao không tác vụ nào tiến được dù mỗi tác vụ có session riêng?
- Có thể sửa phạm vi tài nguyên thế nào mà không bắt đầu bằng việc tăng pool?

**Đầu ra cần nộp:** chuỗi phụ thuộc gây chờ vòng và hai phương án sửa, phân biệt trường hợp nhánh con độc lập với trường hợp công việc phải ở cùng giao dịch. Nêu vì sao tăng pool không phải là cách sửa ranh giới sở hữu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. X nhận `req-demo-41`, Y nhận `req-demo-42`. Giá trị mutable vẫn có thể dùng chung tham chiếu, nên sửa danh sách tại chỗ không được tách tự động.
   Có thể thay `tags` bằng tuple bất biến và đặt giá trị mới trong từng tác vụ, thay vì sửa danh sách dùng chung. Context được sao chép lúc tạo task, không sao chép sâu đối tượng.
2. Đặt `job_id` thành `job-demo-ITEM-X` → lấy một suất semaphore → tạo session thuộc tác vụ hiện tại → nhường lượt ở `sleep(0)` → tra catalog và phát sinh `KeyError` → đóng session ở `finally` của `open_session()` → trả suất semaphore → reset `job_id` về `outside` → truyền lỗi ra ngoài. Không có dictionary thành công vì biểu thức lấy tên chưa hoàn tất. Nếu chờ riêng lời gọi, bên gọi nhận `KeyError`; nếu chạy trong `TaskGroup`, lỗi con được nhóm thu thập và đưa ra trong `ExceptionGroup` sau khi các tác vụ còn lại kết thúc hoặc được hủy và dọn dẹp.
3. Hai nhánh độc lập: request → `TaskGroup` → mỗi tác vụ nhận factory, tự mở session → nạp dữ liệu → đóng session → trả dictionary, tuple hoặc bản ghi dữ liệu đã nạp đủ. Khi hai thao tác ghi cần tính nguyên tử: một tác vụ → một session → một transaction → bước ghi thứ nhất → bước ghi thứ hai → commit; lỗi dẫn tới rollback theo context manager. Hai commit độc lập không bảo đảm cùng thành công, nên không thể giữ nguyên cấu trúc hai nhánh ghi.
4. Hai request đã giữ hết connection và chờ các tác vụ con; mỗi tác vụ con lại chờ connection mà cha chỉ trả sau khi con xong. Với nhánh độc lập, lấy dữ liệu cần thiết rồi kết thúc phạm vi mượn ở cha trước khi khởi chạy/chờ con; con tự mượn và trả tài nguyên. Với cùng giao dịch, gom các bước vào một tác vụ và thực hiện tuần tự trên tài nguyên đang sở hữu. Phải tránh vòng phụ thuộc “giữ tài nguyên rồi chờ một việc cũng cần tài nguyên đó”; tăng pool chỉ có thể trì hoãn lỗi khi tải cao hơn, không loại vòng phụ thuộc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `with connection:` của SQLite chưa đủ để bảo đảm connection được đóng?
2. Vì sao một mã tương quan trong `ContextVar` không được dùng làm bằng chứng xác thực?
3. `TaskGroup` quản lý lỗi và vòng đời tác vụ có thay thế giao dịch cơ sở dữ liệu không? Vì sao?
4. Hủy coroutine đang chờ `asyncio.to_thread()` có chứng minh phần ghi trong thread đã dừng và rollback không?
5. Khi shutdown, tại sao phải chờ công việc dọn dẹp trước khi đóng pool/client cấp ứng dụng?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Context manager của connection xử lý commit/rollback theo chế độ giao dịch, không chịu trách nhiệm đóng connection. Dùng `closing` hoặc `try/finally` với `close()` cho vòng đời kết nối, tránh rò tài nguyên sau mỗi công việc.
2. Mã tương quan chỉ liên kết log, có thể đến từ đầu vào bên ngoài và bị sao chép sang task khác. Nó không chứng minh danh tính hay quyền; kiểm tra xác thực và phân quyền ở ranh giới tin cậy bằng cơ chế riêng.
3. Không. Nhóm chờ và hủy các tác vụ theo quy tắc của `asyncio`, nhưng không hoàn tác commit mà một tác vụ đã thực hiện. Các bước phải nguyên tử cần nằm trong giao dịch cơ sở dữ liệu phù hợp.
4. Không. Hủy tác vụ chờ không bảo đảm dừng hàm đang chạy ở thread; phần ghi có thể vẫn tiếp tục. Phải theo dõi kết thúc công việc và xác định kết quả giao dịch trước khi kết luận hoặc thử lại thao tác ghi.
5. Công việc còn chạy có thể cần pool để hoàn tất truy vấn, rollback hoặc trả connection. Ngừng nhận việc mới, chờ/hủy có kiểm soát và đợi dọn dẹp rồi mới đóng pool sẽ giữ tài nguyên sống đủ lâu cho chủ thể đang dùng nó.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định chủ sở hữu tạo và đóng cho từng pool/client, session, connection và transaction.
- [ ] Mỗi tác vụ độc lập tự mở session; không truyền session hoặc cursor đang mở cho nhánh đồng thời.
- [ ] Các bước cần nguyên tử nằm trong một giao dịch; không coi hủy task là hoàn tác commit.
- [ ] Mỗi lần đặt context tại điểm vào có token và reset trong `finally`; không sửa giá trị mutable dùng chung.
- [ ] Mọi nhánh thành công, lỗi và hủy đều có đường đóng/trả tài nguyên; connection hỏng không được tái sử dụng tùy tiện.
- [ ] Dữ liệu trả khỏi scope đã nạp đủ, không cần lazy loading hoặc cursor đã đóng để đọc tiếp.
- [ ] Giới hạn công việc vào vùng tài nguyên phù hợp pool; không giữ connection rồi chờ nhánh cần mượn từ chính pool đã cạn.
- [ ] Công việc nền nhận dữ liệu tối thiểu, tự lập context/session và có chủ sở hữu theo dõi lỗi đến khi kết thúc.
- [ ] Shutdown chờ dọn dẹp xong mới đóng pool; không kết luận thread đã dừng chỉ vì coroutine chờ bị hủy.
- [ ] Log chỉ giữ mã tương quan và thông tin vận hành cần thiết, không chứa token truy cập, cookie hoặc dữ liệu nhạy cảm.

## Kết luận

Context giúp gắn thông tin với công việc; connection là tài nguyên giao tiếp; session quản lý một đơn vị làm việc có trạng thái. Ba thứ này có thể liên quan nhưng không có cùng vòng đời hay khả năng chia sẻ.

Thiết kế dễ kiểm soát nhất là chia sẻ dữ liệu bất biến và các factory/pool được hỗ trợ, để mỗi tác vụ sở hữu session cùng giao dịch của nó, trả dữ liệu tự chứa và kết thúc mọi tác vụ trước khi đóng tài nguyên mà chúng cần. Tách session ngăn nhầm trạng thái ở phía Python; ràng buộc và giao dịch trong cơ sở dữ liệu vẫn quyết định tính đúng đắn khi nhiều công việc cùng tác động vào dữ liệu.

## Tài liệu tham khảo

- [Python: contextvars](https://docs.python.org/3/library/contextvars.html)  
  Tra cứu `ContextVar`, token, `copy_context()` và giới hạn khi đi vào một `Context` từ các thread.
- [Python: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html)  
  Tra cứu việc sao chép context khi tạo task, `TaskGroup`, cancellation, timeout và `to_thread()`.
- [Python: contextlib](https://docs.python.org/3/library/contextlib.html)  
  Tra cứu `closing`, `asynccontextmanager` và `AsyncExitStack` để biểu diễn quyền sở hữu và thứ tự dọn dẹp.
- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html)  
  Tra cứu context manager của connection, điều khiển giao dịch, `timeout` và `check_same_thread` trong ví dụ ngoại tuyến.
- [SQLAlchemy: Asynchronous I/O](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)  
  Tra cứu sử dụng `AsyncSession` với các tác vụ đồng thời, session factory và tránh I/O ngầm khi truy cập dữ liệu ORM.
