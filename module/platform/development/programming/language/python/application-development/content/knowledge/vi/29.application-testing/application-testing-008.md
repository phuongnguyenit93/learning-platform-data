# Kiểm chứng lifespan ASGI, timeout, cancellation và việc đóng client, connection cùng task khi thành công hoặc thất bại

> **Trọng tâm bài học:** Kiểm chứng vòng đời ASGI bằng bằng chứng về giao thức, trạng thái tài nguyên và kết quả task, không chỉ bằng mã HTTP. **Nguyên tắc cốt lõi:** Mỗi tài nguyên có một chủ sở hữu, phải được thu hồi đúng phạm vi và chỉ được báo cleanup thành công sau khi thao tác đóng hoặc chờ task đã hoàn tất.

## Mục tiêu học tập

- Phân biệt lifespan ứng dụng, phạm vi request và phạm vi client của bộ kiểm thử bằng đối tượng được sở hữu ở từng lớp.
- Thiết kế assertion chứng minh startup dở dang vẫn thu hồi phần tài nguyên đã mở.
- Kiểm chứng khác biệt giữa cancellation từ caller và deadline của `asyncio.timeout()` qua exception cùng trạng thái task.
- Xác minh thứ tự dừng worker, trả connection và đóng pool/client mà không dựa vào khoảng ngủ phỏng đoán.
- Thiết kế ca lỗi cleanup có ghi nhận phần chưa hoàn tất và thu nhận mọi task do test tạo.

Một API trả về `200` chưa đủ chứng minh ứng dụng đã quản lý đúng tài nguyên. Client gọi dịch vụ phụ có thể chưa đóng, connection của request lỗi có thể chưa được trả lại pool, hoặc task nền vẫn còn chờ sau khi ứng dụng kết thúc. Những lỗi này thường nằm ngoài assertion về nội dung response.

Bài này thuộc phần **Kiểm thử ứng dụng** của mô-đun xây dựng và phát hành ứng dụng Python. Trọng tâm là kiểm chứng hợp đồng vòng đời của một ứng dụng ASGI do nhóm phát triển sở hữu: khởi tạo đúng, dùng tài nguyên trong đúng phạm vi, rồi thu hồi tài nguyên khi hoàn tất, phát sinh lỗi, hết thời hạn hoặc bị hủy. Các mẫu chỉ dùng đối tượng trong bộ nhớ và transport gọi trực tiếp ứng dụng, không kết nối dịch vụ thật, không mở máy chủ và không tạo bài kiểm thử tải.

## 1. Điều cần chứng minh trước khi nhìn vào mã

Sau bài học, người học cần phân biệt được:

- Lifespan của ứng dụng với vòng đời một request.
- Client dùng chung của ứng dụng với client do bộ kiểm thử tạo ra.
- Đóng pool với trả một connection đã mượn về pool.
- Yêu cầu hủy task với việc task thực sự đã kết thúc.
- Timeout của thao tác, timeout của công cụ điều khiển lifespan và thời hạn bảo vệ toàn bộ bài kiểm thử.
- Cleanup được gọi với cleanup hoàn tất thành công.

Kiến thức nền cần có là `async`/`await`, context manager bất đồng bộ, `try/finally`, exception và kiểm thử bằng pytest. Mẫu sử dụng Python **3.11 trở lên**, vì `asyncio.timeout()` và `asyncio.TaskGroup` được bổ sung trong Python 3.11. Phần mã sử dụng backend `asyncio`, không phải một ví dụ có thể đổi nguyên trạng sang Trio. [Tài liệu Python 3.11](https://docs.python.org/3.11/library/asyncio-task.html)

Thư viện minh họa gồm Starlette, HTTPX, asgi-lifespan và pytest-asyncio. Trong dự án thực, ghi phiên bản vào lockfile, dùng cùng bộ phụ thuộc ở máy phát triển và CI, rồi đối chiếu tài liệu tương ứng khi nâng cấp. Các đoạn mã dưới đây là vật liệu để đọc, triển khai và kiểm tra trong dự án học tập; không phải một biên bản xác nhận rằng chúng đã được thực thi trong môi trường của người đọc.

### 1.1. Bốn nhóm bằng chứng

| Nhóm | Câu hỏi | Bằng chứng phù hợp |
|---|---|---|
| Giao thức | Ứng dụng báo startup/shutdown thành công hay thất bại? | Loại sự kiện lifespan và thứ tự của chúng |
| Trạng thái | Tài nguyên đã đóng hoặc được trả lại chưa? | Trạng thái fake, số lần đóng, bộ đếm lease nếu dùng pool |
| Quyền sở hữu | Đúng đối tượng có bị đóng đúng lúc không? | Client dùng chung còn mở sau request; client của test đóng khi hết phạm vi test |
| Task | Tác vụ đã dừng, lỗi đã được nhận chưa? | `task.done()`, kết quả/exception được await hoặc được task group thu nhận |

Không dùng một log “shutdown started” để thay thế cả bốn nhóm. Log đó chỉ chứng minh đã đi vào một nhánh mã.

## 2. Mô hình vòng đời và quyền sở hữu

### 2.1. Lifespan là một cuộc hội thoại ASGI riêng

ASGI có scope `lifespan`, tách khỏi scope `http`. Ứng dụng nhận yêu cầu startup, chuẩn bị tài nguyên rồi phản hồi thành công hoặc thất bại. Khi kết thúc, nó nhận yêu cầu shutdown và phản hồi sau phần thu dọn. Lifespan và các request sử dụng tài nguyên bất đồng bộ phải thuộc cùng event loop thích hợp; không đem pool từ loop của một test sang loop của test khác. Một chương trình nhiều worker có các vòng đời riêng, không phải một pool dùng chung cho tất cả tiến trình. [Đặc tả ASGI lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html)

```mermaid
flowchart TD
    A["Nhận lifespan.startup"] --> B["Mở client, pool và worker"]
    B -->|Thành công| C["Gửi lifespan.startup.complete"]
    C --> D["Phục vụ request, trả connection khi thoát"]
    D --> E["Nhận lifespan.shutdown"]
    E --> F["Dừng và chờ worker"]
    F --> G["Đóng pool rồi client"]
    G -->|Hoàn tất| H["Gửi lifespan.shutdown.complete"]
    B -->|Lỗi| I["Thu hồi phần đã mở, báo startup.failed"]
    G -->|Lỗi cleanup| J["Ghi nhận phần chưa đóng, báo shutdown.failed"]
```

Các nhánh lỗi cần phân biệt:

```text
lỗi lúc khởi tạo   -> lifespan.startup.failed
lỗi lúc thu dọn    -> lifespan.shutdown.failed
```

Không coi việc một ứng dụng ASGI thô ném exception ngay khi nhận scope lifespan là tín hiệu startup thất bại tương đương trong mọi server. Đặc tả có cơ chế tương thích cho ứng dụng không hỗ trợ lifespan; nếu cần báo lỗi khởi động theo giao thức thì phải có `lifespan.startup.failed`. Framework thường phụ trách chuyển lỗi trong lifespan handler thành sự kiện đó. [Quy định về lỗi startup](https://asgi.readthedocs.io/en/stable/specs/lifespan.html#scope)

### 2.2. Mỗi tài nguyên phải có một chủ sở hữu

Một thiết kế thường gặp:

| Đối tượng | Được tạo ở đâu? | Ai đóng hoặc trả lại? | Không được làm gì? |
|---|---|---|---|
| HTTP client gọi dịch vụ phụ | Lifespan | Lifespan | Đóng nó sau từng request khi request chỉ mượn |
| Database pool | Lifespan | Lifespan | Chia sẻ pool đã đóng hoặc pool thuộc loop khác |
| Connection/session của request | Phạm vi request | Context manager của request | Chờ đến shutdown mới trả lại |
| Task định kỳ của ứng dụng | Lifespan | Chủ sở hữu trong lifespan | Bỏ quên handle hoặc chỉ gọi `cancel()` rồi bỏ đi |
| HTTPX client của test | Test/fixture | Test/fixture | Nhầm nó với outbound client của ứng dụng |

Với pool thật, thoát phạm vi mượn connection thường là **release** về pool, không nhất thiết đóng socket vật lý. Đóng pool là một thao tác khác. Tên assertion phải phản ánh đúng hợp đồng driver đang dùng, không áp đặt tên `closed` của fake lên mọi thư viện cơ sở dữ liệu.

### 2.3. Thứ tự đóng phải tôn trọng phụ thuộc

Nếu task nền sử dụng pool và client, cần dừng và chờ task trước, sau đó mới đóng các tài nguyên nó dùng:

```text
mở:    outbound_client -> pool -> worker
đóng:  worker -> pool -> outbound_client
```

`AsyncExitStack` giúp đăng ký các context manager theo thứ tự mở và tháo chúng theo thứ tự ngược lại. Nếu mở pool thất bại sau khi client đã mở, stack vẫn thu dọn client đã đăng ký. Tuy nhiên, một context manager lỗi **trước khi vào thành công** phải tự xử lý phần khởi tạo dở bên trong nó; stack bên ngoài chưa sở hữu một tài nguyên chưa được trao ra. [Tài liệu contextlib](https://docs.python.org/3.11/library/contextlib.html#contextlib.AsyncExitStack)

Không dựa vào garbage collector, `__del__` hoặc lúc event loop đóng để thay thế ownership rõ ràng.

## 3. Timeout và cancellation không phải cùng một tín hiệu

### 3.1. Các lớp thời hạn

| Lớp | Mục đích | Điều không thể suy ra từ nó |
|---|---|---|
| Timeout kết nối/đọc/ghi/pool của HTTP client | Giới hạn các giai đoạn I/O tương ứng | Mọi coroutine ứng dụng đều tự dừng sau đúng một số giây |
| Deadline của thao tác ứng dụng | Giới hạn một công việc do ứng dụng quản lý | Server khác đã rollback hay tác dụng phụ từ xa đã bị hoàn tác |
| Timeout startup/shutdown của lifespan manager | Không chờ tín hiệu giao thức vô hạn | Mọi tài nguyên đã chắc chắn được thu hồi |
| Timeout bảo vệ của test | Làm test lỗi nếu bị kẹt | Đây là thời hạn nghiệp vụ đúng của hệ thống |

HTTPX phân biệt connect, read, write và pool timeout. Một ngân sách cho toàn bộ công việc cần được mô hình hóa riêng. [HTTPX timeouts](https://www.python-httpx.org/advanced/timeouts/)

Ở transport gọi trực tiếp ASGI, không suy luận rằng `AsyncClient(timeout=...)` là đồng hồ ngắt endpoint. Ví dụ, implementation HTTPX 0.28.1 await trực tiếp ASGI callable, không đặt deadline quanh callable đó. Vì vậy, các test dưới đây dùng timeout của `asyncio` để kiểm chứng ngữ nghĩa hủy trong bộ nhớ, không giả lập timeout socket. Đây là nhận định từ mã nguồn của phiên bản được chỉ rõ, không phải lời hứa cho mọi custom transport. [HTTPX 0.28.1 ASGITransport](https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/asgi.py)

### 3.2. Hủy là một yêu cầu hợp tác

Với asyncio, `task.cancel()` yêu cầu đưa `CancelledError` vào coroutine tại một cơ hội xử lý. Nó không phải bằng chứng task đã xong. Phải chờ task và quan sát kết quả. `CancelledError` kế thừa trực tiếp `BaseException`; dùng `finally` cho cleanup và, nếu bắt riêng lỗi hủy, thông thường phải ném lại. [Python: task cancellation](https://docs.python.org/3.11/library/asyncio-task.html#task-cancellation)

```python
async def operation(owned_connection):
    try:
        return await do_work(owned_connection)
    finally:
        await owned_connection.aclose()
```

Đây là phác thảo ownership, không phải hàm hoàn chỉnh vì `do_work` phụ thuộc ứng dụng. Nó không đảm bảo đóng thành công nếu `aclose()` cũng lỗi hoặc bị hủy tiếp. Phải kiểm thử riêng các điều kiện đó theo chính sách cleanup.

Không bắt `BaseException` rồi trả về thành công. Việc đó có thể biến một request đã bị hủy thành một kết quả có vẻ hợp lệ.

### 3.3. Hai điểm khác nhau dễ bỏ sót

- `asyncio.timeout()` hủy task hiện tại khi hết hạn và chuyển tín hiệu hủy do chính timeout đó tạo ra thành `TimeoutError` ở bên ngoài context manager. Hủy từ nơi khác không mặc nhiên trở thành `TimeoutError`.
- `asyncio.wait_for()` có thể mất thêm thời gian để chờ quá trình hủy hoàn tất. Không khẳng định thời gian chạy tổng cộng luôn nhỏ hơn hoặc bằng tham số timeout. [Python: timeouts và wait_for](https://docs.python.org/3.11/library/asyncio-task.html#timeouts)

Đối với mã đang chặn event loop bằng thao tác đồng bộ kéo dài, timer trong cùng loop không thể tự biến nó thành công việc có thể ngắt tức thời. Bài này chỉ dùng các điểm chờ hợp tác trong bộ nhớ.

## 4. Chọn bộ điều khiển kiểm thử đúng phạm vi

HTTPX `ASGITransport` gọi ứng dụng trong tiến trình nhưng **không tự phát các sự kiện lifespan**. Cần một lifespan manager hoặc công cụ của framework phụ trách phần đó. Nếu bỏ qua bước này, test có thể chỉ chứng minh endpoint chạy với state được gán thủ công. [HTTPX: ASGI startup và shutdown](https://www.python-httpx.org/advanced/transports/#asgi-startup-and-shutdown)

Cách lồng phạm vi ở đây:

```text
LifespanManager
    AsyncClient của test
        gửi request
        xác minh tài nguyên theo request
    xác minh client của test đã đóng
ra khỏi LifespanManager
    xác minh tài nguyên ứng dụng và task đã kết thúc
```

Dùng `manager.app` để đi qua lớp quản lý state do asgi-lifespan cung cấp. Không đổi lại thành raw app trong lúc gửi request. Chú ý một chi tiết công cụ: tài liệu asgi-lifespan 2.x nêu rằng exception thoát ra từ thân `async with` không đi qua shutdown thông thường. Vì thế, test dưới đây bắt **exception dự kiến của request ở bên trong** lifespan context, rồi mới thoát bình thường để kiểm chứng shutdown. [asgi-lifespan: usage và API](https://github.com/florimondmanca/asgi-lifespan#api-reference)

Nếu dùng test đồng bộ, Starlette yêu cầu dùng `TestClient` như context manager để chạy lifespan. Không tạo tài nguyên async trong loop của test rồi đưa sang loop khác của test client. Bài này chọn một đường kiểm thử async nhất quán thay vì trộn cả hai cách. [Starlette TestClient](https://starlette.dev/testclient/)

`pytest.mark.asyncio` đánh dấu các coroutine kiểm thử cho pytest-asyncio. Tạo Trace và ứng dụng mới trong từng test để tránh state cũ, event cũ hoặc task cũ bị chia sẻ giữa các lần chạy. [pytest-asyncio markers](https://pytest-asyncio.readthedocs.io/en/stable/reference/markers/)

## 5. Sản phẩm mẫu: ứng dụng có thể quan sát vòng đời

Mẫu gồm client và pool giả dùng chung, connection giả theo request và một worker chỉ chờ một event trong bộ nhớ. Không có socket, database thật hoặc dịch vụ phụ. Fake được chọn để làm rõ ai phải đóng cái gì; nó không kiểm chứng giao thức của driver thật.

Có thể tổ chức phần này thành `lifecycle_app.py` trong một dự án học tập. Tên đó chỉ là tên tệp minh họa cho các import ở phần kiểm thử.

**Kịch bản đầu-cuối:** Nhóm sở hữu một API có ba đường dẫn `/ok`, `/fail`, `/wait`. Mỗi ca bắt đầu bằng `Trace()` mới; `/ok` trả `{"ok": true}`, `/fail` ném `WorkFailure`, còn `/wait` chỉ chờ event trong bộ nhớ để test điều khiển hủy hoặc hết deadline. Sản phẩm gồm toàn bộ ứng dụng dưới đây và tệp `test_lifecycle.py` ở các mục 6–9, dùng các helper chung tại mục 6. Các ca dùng Python 3.11+ và các thư viện đã nêu; hành vi phụ thuộc phiên bản được chỉ rõ tại nguồn tương ứng, không coi đây là kết quả chạy thử.

**Đầu ra cần nghiệm thu:** Ở đường thành công, connection request đóng đúng một lần, client/pool vẫn mở trong lifespan, sau đó worker dừng trước pool và client; giao thức có startup complete rồi shutdown complete. Nhánh biên `Trace(fail_open="pool")` phải đóng client đã mở, không tạo worker, và chỉ ghi startup failed. Các assertion đầy đủ nằm trong phần kiểm thử đi kèm, không cần truy cập một API đang chạy.

Ba quyết định thiết kế xuyên suốt sản phẩm:

1. **Đo đúng ranh giới:** `Trace` ghi sự kiện và giữ handle để kiểm tra cả trước lẫn sau shutdown; chỉ nhìn response sẽ bỏ sót việc đóng sớm hoặc rò rỉ.
2. **Thu hồi ngược phụ thuộc:** `AsyncExitStack` sở hữu client, pool rồi worker; tháo ngược giúp worker không còn dùng pool khi pool bị đóng và vẫn thử cleanup tài nguyên trước đó nếu mở tài nguyên sau thất bại.
3. **Điều khiển bất đồng bộ bằng event:** Test chỉ gây hủy sau tín hiệu đã vào vùng chờ, rồi await task; vì vậy bằng chứng không phụ thuộc một khoảng `sleep` đoán tốc độ CI.

```python
from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


class OpenFailure(RuntimeError):
    pass


class CloseFailure(RuntimeError):
    pass


class WorkFailure(RuntimeError):
    pass


@dataclass
class Trace:
    fail_open: str | None = None
    fail_close: str | None = None
    events: list[str] = field(default_factory=list)
    protocol: list[str] = field(default_factory=list)
    resources: dict[str, MemoryResource] = field(default_factory=dict)
    worker_task: asyncio.Task[None] | None = None
    worker_started: asyncio.Event = field(default_factory=asyncio.Event)
    request_started: asyncio.Event = field(default_factory=asyncio.Event)
    request_release: asyncio.Event = field(default_factory=asyncio.Event)


@dataclass
class MemoryResource:
    name: str
    trace: Trace
    closed: bool = False
    close_calls: int = 0

    def require_open(self) -> None:
        if self.closed:
            raise RuntimeError(f"use after close: {self.name}")

    async def aclose(self) -> None:
        self.close_calls += 1
        self.trace.events.append(f"{self.name}:close.begin")
        # Có một điểm nhường quyền thật, nhưng không có I/O ngoài.
        await asyncio.sleep(0)
        if self.trace.fail_close == self.name:
            self.trace.events.append(f"{self.name}:close.failed")
            raise CloseFailure(self.name)
        self.closed = True
        self.trace.events.append(f"{self.name}:closed")


@asynccontextmanager
async def opened(name: str, trace: Trace):
    trace.events.append(f"{name}:open.attempt")
    if trace.fail_open == name:
        # Lỗi trước khi tạo đối tượng; không có tài nguyên dở để đóng.
        raise OpenFailure(name)
    resource = MemoryResource(name, trace)
    trace.resources[name] = resource
    trace.events.append(f"{name}:opened")
    try:
        yield resource
    finally:
        await resource.aclose()


@asynccontextmanager
async def owned_worker(trace: Trace):
    stop = asyncio.Event()

    async def idle_worker() -> None:
        try:
            trace.events.append("worker:started")
            trace.worker_started.set()
            await stop.wait()
        finally:
            trace.events.append("worker:stopped")

    task = asyncio.create_task(idle_worker(), name="owned-idle-worker")
    trace.worker_task = task
    try:
        await trace.worker_started.wait()
        yield task
    finally:
        # Worker này hỗ trợ dừng hợp tác; không cần nuốt CancelledError.
        stop.set()
        await task


class RecordLifespan:
    def __init__(self, app, trace: Trace):
        self.app = app
        self.trace = trace

    async def __call__(self, scope, receive, send):
        async def record_send(message):
            if scope["type"] == "lifespan":
                self.trace.protocol.append(message["type"])
            await send(message)

        await self.app(scope, receive, record_send)


def make_app(
    trace: Trace,
    *,
    before_pool: Callable[[], Awaitable[None]] | None = None,
):
    @asynccontextmanager
    async def lifespan(app):
        trace.events.append("startup:begin")
        async with AsyncExitStack() as stack:
            outbound = await stack.enter_async_context(
                opened("outbound_client", trace)
            )
            if before_pool is not None:
                await before_pool()
            pool = await stack.enter_async_context(opened("pool", trace))
            await stack.enter_async_context(owned_worker(trace))
            trace.events.append("startup:ready")
            try:
                yield {"outbound": outbound, "pool": pool}
            finally:
                trace.events.append("shutdown:begin")
        trace.events.append("shutdown:ok")

    async def endpoint(request):
        request.state.outbound.require_open()
        request.state.pool.require_open()
        async with opened("request_connection", trace):
            trace.events.append("request:entered")
            try:
                if request.url.path == "/fail":
                    raise WorkFailure("request failed")
                if request.url.path == "/wait":
                    trace.request_started.set()
                    await trace.request_release.wait()
                return JSONResponse({"ok": True})
            finally:
                trace.events.append("request:left")

    app = Starlette(
        routes=[Route(path, endpoint) for path in ("/ok", "/fail", "/wait")],
        lifespan=lifespan,
    )
    return RecordLifespan(app, trace)
```

### 5.1. Những giới hạn cố ý của fake

- `request_connection` được tạo mới cho một request trong mỗi test. Dictionary theo tên này không phải registry phù hợp cho nhiều request đồng thời.
- Đóng connection giả chỉ đặt cờ; với pool thật cần kiểm tra việc trả lease, rollback giao dịch và tài nguyên driver theo hợp đồng riêng.
- Worker mẫu không xử lý công việc, chỉ cho phép kiểm chứng startup và stop/join.
- Lỗi đóng được mô phỏng **trước** khi đặt `closed = True`. Vì thế một test lỗi đóng không được khẳng định tài nguyên đó đã đóng.
- Nếu đối tượng được caller bên ngoài truyền vào dưới dạng mượn, ownership khác với mẫu này. Cần test chứng minh ứng dụng không tự đóng đối tượng mượn.

Starlette hỗ trợ lifespan bằng async context manager và chuyển state được yield sang xử lý request. Cơ chế chính xác khi phát sự kiện lỗi phụ thuộc implementation framework; ví dụ mã nguồn Starlette 0.41.3 gửi `startup.failed` hoặc `shutdown.failed` rồi ném lại exception. Các assertion về loại exception bên dưới dùng kiểu hành vi đó, không khẳng định ASGI tự quy định lớp exception Python. [Starlette lifespan](https://starlette.dev/lifespan/), [Starlette 0.41.3 routing](https://github.com/encode/starlette/blob/0.41.3/starlette/routing.py)

## 6. Chứng minh thành công, request lỗi và startup dở dang

Các đoạn kiểm thử tiếp theo có thể cùng nằm trong `test_lifecycle.py`. Chúng dùng phần import và helper chung sau:

```python
import asyncio

import httpx
import pytest
from asgi_lifespan import LifespanManager

from lifecycle_app import (
    CloseFailure,
    OpenFailure,
    Trace,
    WorkFailure,
    make_app,
)

pytestmark = pytest.mark.asyncio


def caller_for(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://owned-test.invalid",
    )


def assert_shared_open(trace):
    assert not trace.resources["outbound_client"].closed
    assert not trace.resources["pool"].closed
    assert trace.worker_task is not None
    assert not trace.worker_task.done()


def assert_normal_shutdown(trace):
    for name in ("pool", "outbound_client"):
        assert trace.resources[name].closed
        assert trace.resources[name].close_calls == 1
    assert trace.worker_task is not None
    assert trace.worker_task.done()
    assert not trace.worker_task.cancelled()
    assert trace.worker_task.exception() is None
    assert trace.protocol == [
        "lifespan.startup.complete",
        "lifespan.shutdown.complete",
    ]
    events = trace.events
    assert events.index("worker:stopped") < events.index("pool:closed")
    assert events.index("pool:closed") < events.index("outbound_client:closed")


async def drain_owned_task(task):
    if not task.done():
        task.cancel()
    # Chỉ để thu hồi task của test nếu assertion phía trước bị lỗi.
    # Kết quả nghiệp vụ vẫn phải được assert riêng trong thân test.
    await asyncio.gather(task, return_exceptions=True)
```

`owned-test.invalid` không phải một đích để truy cập. Với transport đã gắn ở đây, request đi thẳng vào callable của ứng dụng trong bộ nhớ. Không thay transport bằng HTTP transport trỏ tới một hệ thống khác.

### 6.1. Đường thành công

```python
async def test_success_closes_request_then_application():
    trace = Trace()
    async with LifespanManager(
        make_app(trace), startup_timeout=2, shutdown_timeout=2
    ) as manager:
        assert trace.protocol == ["lifespan.startup.complete"]
        assert "startup:ready" in trace.events
        async with caller_for(manager.app) as caller:
            response = await caller.get("/ok")
            assert response.status_code == 200
            assert response.json() == {"ok": True}
            connection = trace.resources["request_connection"]
            assert connection.closed
            assert connection.close_calls == 1
            assert_shared_open(trace)
        assert caller.is_closed
        assert_shared_open(trace)

    assert_normal_shutdown(trace)
```

Có hai thời điểm assertion khác nhau:

1. **Trong lifespan:** connection của request đã đóng nhưng các tài nguyên dùng chung còn sống.
2. **Sau lifespan:** task đã xong và pool/client đã đóng theo thứ tự phụ thuộc.

Đưa tất cả assertion về cuối test sẽ bỏ lỡ lỗi “đóng tài nguyên dùng chung quá sớm”. Chỉ kiểm tra bên trong lại bỏ lỡ rò rỉ lúc shutdown.

### 6.2. Request phát sinh exception

```python
async def test_request_failure_still_releases_connection():
    trace = Trace()
    async with LifespanManager(make_app(trace)) as manager:
        async with caller_for(manager.app) as caller:
            with pytest.raises(WorkFailure, match="request failed"):
                await caller.get("/fail")
            connection = trace.resources["request_connection"]
            assert connection.closed
            assert connection.close_calls == 1
            assert_shared_open(trace)
        assert caller.is_closed

    assert_normal_shutdown(trace)
```

Mặc định `ASGITransport` đưa exception của ứng dụng ra caller. Nếu mục tiêu là kiểm tra response `500`, dùng một test riêng với `raise_app_exceptions=False`, rồi assert status/body cùng cleanup. Không đánh đồng response `500` với việc tài nguyên đã được giải phóng. [HTTPX ASGI configuration](https://www.python-httpx.org/advanced/transports/#configuration_1)

### 6.3. Startup thất bại sau khi đã có một tài nguyên

```python
async def test_partial_startup_closes_previously_opened_client():
    trace = Trace(fail_open="pool")
    with pytest.raises(OpenFailure, match="pool"):
        async with LifespanManager(make_app(trace)):
            pytest.fail("Không được phục vụ khi startup chưa hoàn tất")

    outbound = trace.resources["outbound_client"]
    assert outbound.closed
    assert outbound.close_calls == 1
    assert "pool" not in trace.resources
    assert trace.worker_task is None
    assert "startup:ready" not in trace.events
    assert trace.protocol == ["lifespan.startup.failed"]
```

Test này chứng minh rollback của phần khởi tạo **đã thành công trước đó**. Nó không chứng minh cleanup nội bộ của một driver bị lỗi giữa chừng lúc mở connection. Với driver thật, cần thêm fault injection tại adapter sở hữu bước mở đó.

Không đòi `lifespan.shutdown.complete` cho trường hợp chưa startup thành công. Thu dọn phần khởi tạo dở và một chu kỳ shutdown bình thường không phải cùng một sự kiện giao thức.

## 7. Kiểm thử request bị hủy và request hết deadline

### 7.1. Đồng bộ bằng event, không đoán bằng sleep

Một test dễ chập chờn thường làm như sau:

```text
tạo task request
sleep một khoảng ngắn, hy vọng request đã mở connection
hủy task
```

Nếu máy CI chậm, task có thể chưa đến vùng cần kiểm chứng. Test đậu hoặc trượt tùy lịch chạy. Thay vào đó, endpoint mẫu đặt `request_started` **sau khi** mở connection và **trước khi** chờ `request_release`. Test biết chính xác lúc nào được phép gây hủy.

### 7.2. Hủy từ caller

```python
async def test_external_cancellation_is_not_swallowed():
    trace = Trace()
    async with LifespanManager(make_app(trace)) as manager:
        async with caller_for(manager.app) as caller:
            task = asyncio.create_task(caller.get("/wait"))
            try:
                async with asyncio.timeout(2):
                    await trace.request_started.wait()
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert task.done()
                assert task.cancelled()
                connection = trace.resources["request_connection"]
                assert connection.closed
                assert connection.close_calls == 1
                assert_shared_open(trace)
            finally:
                await drain_owned_task(task)

    assert_normal_shutdown(trace)
```

Thời hạn hai giây bảo vệ bước chờ event của **test**, không phải ngưỡng xử lý request của ứng dụng. Assertion quan trọng là tín hiệu hủy còn nguyên và connection vẫn đóng, không phải task chạy đúng bao nhiêu mili giây.

Ở đây task request của test đang await trực tiếp ứng dụng qua in-process transport. Kết quả này không chứng minh rằng đóng một kết nối HTTP thật sẽ luôn hủy cùng một coroutine theo cùng cách. `http.disconnect`, đóng socket và chính sách hủy request của server là những hợp đồng khác, ngoài mô hình trong bộ nhớ này.

### 7.3. Deadline hết hạn sau khi request chắc chắn đã vào vùng chờ

Để không phải chọn một thời gian rất ngắn rồi hy vọng request đủ nhanh, tạo timeout chưa có deadline. Sau khi event xác nhận request đã vào vùng chờ, đặt deadline về thời điểm đã tới.

```python
async def test_expired_request_budget_cleans_up():
    trace = Trace()
    async with LifespanManager(make_app(trace)) as manager:
        async with caller_for(manager.app) as caller:
            budget = asyncio.timeout(None)

            async def call_with_budget():
                async with budget:
                    return await caller.get("/wait")

            task = asyncio.create_task(call_with_budget())
            try:
                async with asyncio.timeout(2):
                    await trace.request_started.wait()
                budget.reschedule(asyncio.get_running_loop().time() - 1)
                with pytest.raises(TimeoutError):
                    await task
                assert budget.expired()
                assert task.done()
                assert not task.cancelled()
                connection = trace.resources["request_connection"]
                assert connection.closed
                assert connection.close_calls == 1
                assert_shared_open(trace)
            finally:
                await drain_owned_task(task)

    assert_normal_shutdown(trace)
```

`task.cancelled()` là `False` trong test này vì coroutine bọc request kết thúc bằng **TimeoutError**, không kết thúc bằng một `CancelledError` lan ra ngoài. Trong test trước, hủy bên ngoài lan ra nên `task.cancelled()` là `True`. Chỉ kiểm tra `done()` sẽ không phân biệt hai hợp đồng này.

Deadline của test trên bao quanh lời gọi trong bộ kiểm thử. Nếu hệ thống có deadline bên trong service hoặc endpoint và ánh xạ thành response riêng, cần một test riêng cho lớp ánh xạ đó. Đừng gán mặc định một status HTTP cho mọi loại timeout hoặc cancellation.

## 8. Timeout trong startup, shutdown và giới hạn của cleanup

### 8.1. Startup có deadline và phần đã mở phải được thu hồi

Ví dụ tiếp theo dùng hook `before_pool` đã khai báo ở ứng dụng mẫu. Hook chỉ chờ event trong bộ nhớ. Khi deadline của bước chuẩn bị hết hạn, client đã mở phải được đóng và ứng dụng không được báo sẵn sàng.

```python
async def test_startup_step_timeout_rolls_back_client():
    trace = Trace()
    entered = asyncio.Event()
    release = asyncio.Event()
    budget = asyncio.timeout(None)

    async def prepare_before_pool():
        async with budget:
            entered.set()
            await release.wait()

    async def start_application():
        async with LifespanManager(
            make_app(trace, before_pool=prepare_before_pool),
            startup_timeout=2,
            shutdown_timeout=2,
        ):
            pytest.fail("Bước chuẩn bị không được hoàn tất trong ca này")

    task = asyncio.create_task(start_application())
    try:
        async with asyncio.timeout(2):
            await entered.wait()
        budget.reschedule(asyncio.get_running_loop().time() - 1)
        with pytest.raises(TimeoutError):
            await task
        assert budget.expired()
        assert trace.resources["outbound_client"].closed
        assert trace.resources["outbound_client"].close_calls == 1
        assert "pool" not in trace.resources
        assert trace.worker_task is None
        assert trace.protocol == ["lifespan.startup.failed"]
    finally:
        await drain_owned_task(task)
```

Đây là timeout của **bước startup thuộc ứng dụng**, còn `startup_timeout=2` của manager là lớp bảo vệ khác. Khi kiểm thử riêng timeout của manager, cho fake startup chờ event, đặt timeout manager phù hợp với môi trường test và kiểm tra lỗi manager cùng trạng thái sau khi nó đã thu hồi task lifespan. Không xem exception timeout của manager là bằng chứng mặc định về cleanup của adapter.

### 8.2. Shutdown không thành công phải lộ ra ngoài

```python
async def test_shutdown_failure_does_not_skip_other_cleanup():
    trace = Trace(fail_close="pool")
    with pytest.raises(CloseFailure, match="pool"):
        async with LifespanManager(make_app(trace)):
            pass

    pool = trace.resources["pool"]
    outbound = trace.resources["outbound_client"]
    assert pool.close_calls == 1
    assert not pool.closed
    assert outbound.closed
    assert outbound.close_calls == 1
    assert trace.worker_task is not None
    assert trace.worker_task.done()
    assert trace.worker_task.exception() is None
    assert "shutdown:ok" not in trace.events
    assert trace.protocol == [
        "lifespan.startup.complete",
        "lifespan.shutdown.failed",
    ]
```

Điều được chứng minh là:

- Worker đã kết thúc trước khi đóng pool.
- Lỗi ở bước đóng pool không ngăn stack thử đóng outbound client.
- Pool vẫn chưa đóng trong mô hình fake, nên không được báo cleanup toàn bộ thành công.
- Lỗi được đưa tới test, không chỉ ghi log rồi bỏ qua.

Không khẳng định `AsyncExitStack` tự gom mọi lỗi thành `ExceptionGroup`. Khi nhiều bước cleanup cùng lỗi, phải chọn chính sách giữ lỗi chính, exception chaining hoặc gom lỗi rõ ràng, rồi kiểm tra chính sách đó. Không để lỗi cleanup làm mất thông tin lỗi thao tác ban đầu mà không có dấu vết.

### 8.3. Nếu thao tác đóng cũng chờ lâu

Một test shutdown timeout có ích phải chỉ rõ đối tượng nào được phép chưa đóng:

1. Dùng một fake `aclose()` báo event “bắt đầu đóng”, sau đó chờ một event khác.
2. Cho ngân sách cleanup của ứng dụng hết hạn sau event đầu tiên.
3. Assert timeout hoặc trạng thái “cleanup chưa hoàn tất” theo thiết kế.
4. Assert các tài nguyên độc lập còn lại vẫn được thử cleanup.
5. Thu hồi và await mọi task cleanup do test tạo; không bỏ một task bị shield chạy sau khi test đã kết thúc.

Không dùng việc tăng timeout để che một task không có đường dừng. Cũng không đặt `shutdown.complete` chỉ vì đã gửi yêu cầu đóng. Chính sách của ứng dụng phải quyết định rõ khi hết ngân sách: báo shutdown thất bại, ghi nhận phần chưa thu hồi và để chủ sở hữu cấp trên xử lý theo hợp đồng triển khai.

### 8.4. `finally` và shield giải quyết hai vấn đề khác nhau

`finally` đảm bảo luồng điều khiển đi qua khối cleanup khi thoát phạm vi theo cách thông thường, lỗi hoặc hủy. Nó không làm mọi `await` bên trong trở thành không thể bị hủy. Một lần hủy tiếp theo có thể cắt cleanup; process bị kết thúc cưỡng bức cũng không có bảo đảm chạy mã Python thu dọn.

`asyncio.shield()` bảo vệ awaitable bên trong khỏi sự hủy truyền qua chỗ await đó, nhưng caller vẫn có thể nhận `CancelledError`. Nếu cần shield, giữ handle task cleanup, có ngân sách riêng và có chủ sở hữu tiếp tục chờ/thu nhận kết quả. Chỉ bọc `await shield(close())` rồi quên task không phải một giải pháp hoàn chỉnh. [Python: shielding](https://docs.python.org/3.11/library/asyncio-task.html#shielding-from-cancellation)

Trong mã dùng AnyIO cancel scope, cancellation có thể được áp lại ở các điểm chờ khi còn trong scope đã hủy. Vì thế cleanup có `await` thường cần shielded cancel scope, chẳng hạn phạm vi `move_on_after(..., shield=True)` có thời hạn. Điều này khác mô hình asyncio thuần của ví dụ; không sao chép nguyên logic chống hủy giữa hai backend. Khi ngân sách shielded cleanup hết, ghi nhận chưa hoàn tất thay vì coi việc thoát context là đóng thành công. [AnyIO cancellation và finalization](https://anyio.readthedocs.io/en/stable/cancellation.html)

## 9. Chứng minh task con lỗi không để lại task mồ côi

Worker dài hạn cần cả đường dừng lẫn đường thu nhận lỗi. Mẫu chính giữ handle và await worker khi shutdown. Với một nhóm tác vụ có cùng phạm vi công việc, structured concurrency giúp gom ownership vào một khối.

`asyncio.TaskGroup` chờ các task khi ra khỏi context. Một lỗi khác cancellation ở task con dẫn tới hủy những task còn lại và thu nhận lỗi theo cơ chế exception group. Nhưng **thoát bình thường không tự hủy một worker chạy vô hạn**. Vẫn phải có stop event hoặc đường dừng phù hợp. [Python TaskGroup](https://docs.python.org/3.11/library/asyncio-task.html#task-groups)

Test nhỏ sau chỉ có hai task trong bộ nhớ. Có thể thêm vào cùng tệp kiểm thử để học ngữ nghĩa task group, độc lập với lifespan của ứng dụng mẫu.

```python
async def test_task_group_joins_sibling_after_failure():
    started = asyncio.Event()
    stopped = asyncio.Event()

    async def waiting_sibling():
        try:
            started.set()
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(0)
            stopped.set()

    async def failing_sibling():
        await started.wait()
        raise WorkFailure("child failed")

    with pytest.raises(ExceptionGroup) as captured:
        async with asyncio.TaskGroup() as group:
            waiting = group.create_task(waiting_sibling())
            failing = group.create_task(failing_sibling())

    assert waiting.done()
    assert waiting.cancelled()
    assert failing.done()
    assert stopped.is_set()
    errors = captured.value.exceptions
    assert len(errors) == 1
    assert isinstance(errors[0], WorkFailure)
```

Các assertion về đúng một lỗi phù hợp với test cụ thể có đúng một task ném `WorkFailure`; không áp dụng nguyên xi cho một nhóm lớn có nhiều lỗi đồng thời hoặc group lồng nhau.

Nếu task nền là thành phần thiết yếu của ứng dụng, còn phải xác định phản ứng khi task lỗi **trong lúc ứng dụng đang phục vụ**, không chỉ khi shutdown: đánh dấu thành phần không sẵn sàng, truyền lỗi tới supervisor, hay kết thúc vòng đời theo thiết kế. Test phải kiểm tra phản ứng đã chọn. Một callback chỉ gọi `task.exception()` giúp lấy lỗi ra nhưng tự nó không thực hiện chính sách khôi phục.

Không dùng `asyncio.all_tasks()` rồi hủy tất cả làm teardown. Danh sách đó còn chứa task của runner, thư viện và ứng dụng khác trong cùng loop. Chỉ quản lý những handle thuộc phạm vi mình sở hữu. Có thể dùng registry task của ứng dụng để chẩn đoán, nhưng registry phải được đối chiếu với trạng thái `done` và kết quả đã thu nhận, không chỉ với tên task.

## 10. Ma trận kiểm chứng và cách đọc một test thất bại

### 10.1. Ma trận tối thiểu theo hợp đồng

| Tình huống | Điều quan sát ngay lúc đó | Điều quan sát khi hết phạm vi |
|---|---|---|
| Startup thành công | Có startup complete; tài nguyên dùng chung mở | Shutdown complete; task xong; pool/client đóng |
| Request thành công | Connection được giải phóng; tài nguyên dùng chung vẫn mở | Shutdown ứng dụng bình thường |
| Request ném exception | Lỗi đúng lớp còn quan sát được; connection được giải phóng | Không bỏ qua shutdown bình thường của test |
| Request bị hủy | `CancelledError` không bị nuốt; task request đã xong | Không giữ connection hoặc task request |
| Deadline request hết | `TimeoutError` đúng phạm vi; không báo kết quả thành công | Cleanup request xong, app vẫn còn dùng được theo thiết kế |
| Startup dở dang | Không có startup complete | Các tài nguyên đã sở hữu trước lỗi được thu hồi |
| Startup timeout | Không báo ready | Phần khởi tạo trước đó được thu hồi; không còn task startup do test bỏ quên |
| Đóng tài nguyên lỗi | Không giả vờ thành công | Bước cleanup độc lập khác vẫn được thử; lỗi còn quan sát được |
| Cleanup timeout | Ghi nhận phần chưa hoàn tất | Không để task cleanup chạy không chủ sở hữu |
| Task con lỗi | Supervisor nhận được lỗi theo chính sách | Task anh em đã được dừng/chờ; không có lỗi chưa thu nhận |
| Chạy vòng đời mới | Đối tượng mới, không dùng state của vòng trước | Không tích lũy handle hoặc dùng tài nguyên đã đóng |

Một fake kiểm chứng ownership không thay thế test tích hợp adapter. Khi chuyển sang client hoặc database driver thật trong môi trường cô lập do nhóm sở hữu, giữ nguyên các bất biến nhưng thay bằng bằng chứng đúng của thư viện: lease được trả, transaction rollback, session kết thúc, pool được dispose theo API của nó. Không suy luận về hệ thống đang chạy ngoài phạm vi kiểm thử.

### 10.2. Những dấu hiệu và hướng điều tra

| Dấu hiệu | Cần kiểm tra trước |
|---|---|
| State của request thiếu pool | Có chạy lifespan và dùng `manager.app` không? |
| Test dừng ở cuối `async with` | Worker có nhận stop và có đường thoát không? |
| Timeout không kết thúc endpoint | Đây là timeout I/O hay deadline coroutine? Event loop có bị chặn không? |
| Test hủy nhưng nhận kết quả bình thường | Có nhánh bắt lỗi quá rộng hoặc nuốt `CancelledError` không? |
| Connection được đóng nhưng request sau lỗi | Có đóng nhầm pool/client dùng chung trong phạm vi request không? |
| Có `Task exception was never retrieved` | Task nào được tạo mà không có owner chờ kết quả? |
| Có warning tài nguyên chưa đóng | Context manager của caller, ứng dụng và adapter có đủ exit path không? |
| Chỉ trượt khi chạy cùng suite | Có state cấp module, fixture khác loop hoặc task từ test trước không? |

Không dùng việc “không thấy warning” làm bằng chứng duy nhất. Warning có thể xuất hiện muộn hoặc không được bật. Kiểm tra trực tiếp đối tượng mình sở hữu, đồng thời cấu hình test để không bỏ qua warning quan trọng của dự án.

### 10.3. Assertion nên tránh

```text
assert thời_gian_chạy == 0.1
assert không_còn_bất_kỳ_task_nào_trong_event_loop
assert pool_đóng_vì_aclose_được_gọi
assert shutdown_thành_công_vì_đã_in_log_bắt_đầu
```

Thay bằng thứ tự sự kiện có ý nghĩa, số lần đóng đúng đối tượng, trạng thái giải phóng thật của fake/driver và kết quả đã await. Số lần gọi là một phần bằng chứng, không phải bằng chứng đầy đủ.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ gọi `ASGITransport` rồi kết luận startup đúng | Transport không tự phát lifespan; test có thể bỏ qua toàn bộ khởi tạo | Bọc `LifespanManager`, truyền `manager.app` và assert startup complete trước request |
| Đóng pool/client dùng chung trong cleanup request | Nhầm tài nguyên mượn với tài nguyên sở hữu; request sau nhận đối tượng đã đóng | Chỉ trả connection/lease của request; assert pool/client vẫn mở trong lifespan và đóng sau lifespan |
| Gọi `cancel()` hoặc `stop.set()` rồi bỏ handle | Yêu cầu dừng chưa chứng minh task kết thúc; task có thể dùng pool sau khi pool đóng | Await task, thu nhận lỗi và assert worker dừng trước thao tác đóng phụ thuộc |
| Bắt `BaseException` rồi trả kết quả thành công | Nuốt `CancelledError` làm sai hợp đồng hủy và có thể che lỗi cleanup | Dùng `finally`; nếu bắt cancellation để ghi nhận thì ném lại, assert exception cùng trạng thái task |
| Assert `closed=True` chỉ vì đã gọi `aclose()` | Thao tác đóng có thể lỗi hoặc hết ngân sách trước khi hoàn tất | Kiểm tra cả số lần gọi lẫn trạng thái đóng; assert lỗi còn quan sát được và các cleanup độc lập vẫn được thử |

## Bài thực hành

Chỉ viết mã hoặc bảng assertion cho ứng dụng sở hữu và fixture trong bộ nhớ; không yêu cầu thực thi bài học hay truy cập hệ thống ngoài. Mỗi bài dùng Trace/app mới, không phụ thuộc kết quả bài khác.

1. **Ranh giới sở hữu.** Đầu vào: một vòng đời bình thường và đúng một request `/ok`; một bản triển khai sai cố đóng pool ngay khi request kết thúc. Lập bảng assertion tại ba mốc: sau request nhưng trong caller, sau caller nhưng trong lifespan, sau lifespan. Đầu ra phải phân biệt connection request, client của test, pool/client ứng dụng và worker để phát hiện lỗi đóng sớm.
2. **Lỗi ngay tài nguyên đầu tiên.** Đầu vào: `Trace(fail_open="outbound_client")`, không gửi request. Viết hợp đồng test gồm exception mong đợi, dictionary tài nguyên, handle worker và toàn bộ chuỗi sự kiện lifespan. Nêu vì sao không được assert cờ đóng cho pool chưa tạo.
3. **Cleanup request lỗi.** Đầu vào: `Trace(fail_close="request_connection")`, gửi đúng một request `/ok` qua transport mặc định. Viết bảng kết quả tại lúc bắt lỗi request và sau khi thoát lifespan bình thường. Chỉ rõ nơi đặt `pytest.raises`, trạng thái connection, số lần đóng và tình trạng tài nguyên dùng chung; không đổi lỗi đóng thành thành công giả.
4. **Hai vòng đời độc lập.** Đầu vào: vòng A dùng `Trace(fail_close="pool")`, vòng B dùng Trace mới không có fault; mỗi vòng startup rồi shutdown, không tạo request. Thiết kế kiểm thử tuần tự bắt lỗi A rồi vẫn kiểm chứng được B. Đầu ra gồm hai chuỗi giao thức, trạng thái pool/client/worker từng vòng và assertion định danh chứng minh không tái sử dụng tài nguyên hoặc task của A.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Sau request: connection `closed=True`, `close_calls=1`; caller còn mở, pool/client ứng dụng mở, worker chưa xong. Sau caller: caller đóng, còn pool/client ứng dụng và worker vẫn sống. Sau lifespan: pool/client đóng đúng một lần, worker done không lỗi, thứ tự worker → pool → client và giao thức complete bình thường. Kiểm tra mốc đầu bắt được việc đóng pool sớm mà chỉ assert cuối test sẽ bỏ sót.
2. Mong đợi `OpenFailure("outbound_client")`, `resources == {}`, `worker_task is None`, protocol chỉ có `lifespan.startup.failed`; không có ready. Fault xảy ra trước khi tạo client, do đó cả client, pool và worker đều chưa được sở hữu; assert `.closed` cho chúng là bịa trạng thái không tồn tại.
3. Bắt `CloseFailure("request_connection")` ngay quanh `caller.get("/ok")` **bên trong** lifespan để context thoát bình thường sau lỗi dự kiến. Connection có `close_calls=1` nhưng `closed=False`; pool/client ứng dụng vẫn mở và worker đang sống. Sau khi caller đóng và lifespan kết thúc, dùng các assertion shutdown bình thường cho pool/client/worker; connection vẫn ghi nhận đóng thất bại. Request dự định thành công không có nghĩa cleanup cũng thành công hoặc nhận được response 200.
4. A ném `CloseFailure("pool")`: protocol là startup complete rồi shutdown failed, pool chưa đóng nhưng đã thử một lần, outbound client đóng một lần, worker đã done và kết quả được thu nhận. B có startup complete rồi shutdown complete, pool/client đóng một lần và worker done không lỗi. Assert pool/client/worker của B `is not` đối tượng tương ứng của A và Trace khác nhau; lỗi cleanup A không cho phép dùng lại pool chưa thu hồi ở B. Không hủy mọi task trong loop để làm sạch hai vòng đời.

</details>

## Câu hỏi tự kiểm tra

Chỉ sửa và đọc mô hình trong bộ nhớ của bài. Không cần dịch vụ bên ngoài hoặc nhiều request để giải các bài tập.

### Đề bài

1. Nếu bỏ `await task` trong `owned_worker` nhưng vẫn gọi `stop.set()`, vì sao assertion pool đã đóng chưa đủ chứng minh an toàn?
2. Sửa thiết kế test để phân biệt một outbound client được ứng dụng tạo với một client do caller truyền vào dưới dạng mượn. Hai bên phải có số lần đóng như thế nào?
3. Với nhánh `fail_open="pool"`, hãy liệt kê những tài nguyên cần đóng, những tài nguyên không được giả định là đã tồn tại và sự kiện lifespan mong đợi.
4. Tạo thiết kế fake cho connection của pool có hai cờ riêng `released` và `physically_closed`. Khi request thành công hoặc lỗi, assertion chính phải là gì?
5. Thiết kế một ca cleanup timeout bằng hai event như mục 8.3. Nêu rõ bằng chứng nào cho thấy cleanup chưa xong và ai thu nhận task sau đó.
6. Nếu `do_work` ném `WorkFailure` và cleanup cũng ném `CloseFailure`, dự án chọn giữ cả hai lỗi bằng exception group. Hãy viết hợp đồng assertion, bao gồm việc cancellation không bị biến thành kết quả thành công.
7. Trong test deadline request, vì sao `task.done()` đúng nhưng `task.cancelled()` sai? Điều gì thay đổi nếu chính test gọi `task.cancel()` trước khi ngân sách hết hạn?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Phát tín hiệu dừng không có nghĩa worker đã quan sát nó. Nếu đóng pool ngay, worker có thể vẫn đang sử dụng pool. Phải join task trước khi đóng phụ thuộc.
2. Client do ứng dụng tạo được đóng đúng một lần ở cuối lifespan. Client mượn không bị ứng dụng đóng; chủ sở hữu bên ngoài đóng sau khi hết phạm vi sử dụng. Test cả việc client còn dùng được trong thời gian được mượn.
3. Outbound client đã mở nên phải đóng. Pool thất bại trước khi tạo đối tượng, worker chưa được tạo; không được bịa trạng thái đóng cho hai đối tượng đó. Mong đợi startup failed, không có startup complete hay một shutdown complete bình thường.
4. Request phải trả lease và kết thúc giao dịch theo hợp đồng, nên kiểm tra `released` cùng trạng thái transaction. Socket còn sống để tái sử dụng trong pool không nhất thiết là lỗi.
5. Event đầu tiên chứng minh đã vào thao tác đóng; thiếu event hoàn tất hoặc `closed=False` chứng minh chưa xong. Chủ sở hữu phải giữ handle và chờ/thu hồi kết quả trong teardown có giới hạn, không để task chạy sang test khác.
6. Kiểm tra nhóm lỗi chứa cả hai loại, không phụ thuộc một traceback duy nhất. Xác định riêng chính sách khi lỗi ban đầu là cancellation, bao gồm bảo toàn tín hiệu hủy và ghi nhận lỗi cleanup; không dùng `except BaseException: return`.
7. Timeout context chuyển tín hiệu hủy do nó tạo thành `TimeoutError`. Hủy từ test là cancellation bên ngoài; nếu chưa bị timeout của chính context biến đổi, caller quan sát `CancelledError` và task có thể kết thúc ở trạng thái cancelled.

</details>

## Checklist trước khi xuất bản

- [ ] Lifespan được kích hoạt thật, request dùng `manager.app` và startup complete được xác minh.
- [ ] Trace, app và tài nguyên async được tạo mới cho từng test trong loop phù hợp.
- [ ] Connection/lease được giải phóng sau request thành công, lỗi, timeout và cancellation theo đúng hợp đồng.
- [ ] Client của test được đóng khi hết phạm vi caller; pool/client dùng chung còn mở tới cuối lifespan.
- [ ] Startup dở dang thu hồi phần đã sở hữu, không báo ready hoặc giả định tài nguyên chưa tạo đã tồn tại.
- [ ] Worker có đường dừng, được await và thu nhận kết quả trước khi đóng tài nguyên phụ thuộc.
- [ ] Lỗi/timeout cleanup ghi nhận phần chưa hoàn tất; mọi task do test sở hữu, kể cả task shield, đều được chờ/thu hồi.
- [ ] Assertion dùng event/trạng thái thay vì sleep phỏng đoán; toàn bộ ví dụ vẫn trong bộ nhớ, không mở máy chủ hay tạo tải.

## 11. Kết luận

Một bộ kiểm thử vòng đời tốt không chỉ hỏi ứng dụng trả lời gì, mà hỏi tài nguyên nào còn được phép sống tại từng ranh giới. Lifespan phải được kích hoạt thật trong harness; startup dở dang phải thu hồi phần đã sở hữu; request lỗi, timeout và cancellation phải đi qua cleanup đúng phạm vi; worker phải được dừng và chờ trước khi đóng tài nguyên nó dùng. Nếu cleanup lỗi hoặc hết ngân sách, kết quả cần nói rõ phần chưa hoàn tất thay vì báo thành công giả.

Các nguồn chính thức được liên kết ngay tại những hành vi phụ thuộc đặc tả hoặc phiên bản. Khi áp dụng vào dự án, đối chiếu lại ASGI server, framework, backend async và driver theo lockfile của dự án; test trong bộ nhớ này không thay thế hợp đồng shutdown của tiến trình hoặc bằng chứng giải phóng tài nguyên của adapter thật.

## Tài liệu tham khảo

- [ASGI: Lifespan Protocol](https://asgi.readthedocs.io/en/stable/specs/lifespan.html): Tra cứu scope, thứ tự startup/shutdown và các sự kiện complete/failed.
- [Python 3.11: Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html): Tra cứu cancellation, timeout, shield và TaskGroup để đối chiếu hợp đồng task cùng cleanup.
- [HTTPX: Transports](https://www.python-httpx.org/advanced/transports/): Tra cứu ASGI transport, cấu hình exception và giới hạn không tự phát lifespan; dùng cùng lifespan manager đã dẫn tại mục 4.
