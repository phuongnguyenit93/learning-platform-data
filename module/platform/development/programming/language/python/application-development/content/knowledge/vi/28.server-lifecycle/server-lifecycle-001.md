# Khởi tạo tài nguyên dùng chung trước khi tiếp nhận lưu lượng

> **Trọng tâm bài học:** Tách việc lắp ráp ứng dụng khỏi khởi tạo tài nguyên dùng chung và chỉ công bố sẵn sàng sau khi các điều kiện bắt buộc đã đạt. **Nguyên tắc cốt lõi:** Thành phần tạo tài nguyên phải xác định đúng phạm vi sử dụng và bảo đảm thu hồi cả khi khởi tạo thất bại giữa chừng.

## Mục tiêu học tập

- Phân biệt phạm vi tài nguyên theo request, worker và event loop để tránh chia sẻ sai đối tượng.
- Thiết kế trình tự kiểm tra, cấp phát và công bố bộ tài nguyên hoàn chỉnh trước khi nhận lưu lượng.
- Phân tích đường lỗi và timeout để xác định trách nhiệm thu hồi từng tài nguyên.
- Kiểm chứng thứ tự startup/shutdown bằng trace và kiểm thử dùng fixture ngoại tuyến.
- Tính trần tài nguyên khi nhiều worker cùng tồn tại trong thời gian phát hành chồng lấn.

Một dịch vụ Python có thể import thành công, tạo được đối tượng ứng dụng và vẫn chưa đủ điều kiện trả lời yêu cầu. Pool kết nối chưa mở, bộ dữ liệu tham chiếu chưa nạp hoặc cấu hình bắt buộc chưa hợp lệ đều có thể khiến những yêu cầu đầu tiên thất bại. Đẩy các việc này vào lần gọi đầu tiên chỉ chuyển lỗi khởi động sang người sử dụng.

Trong phát triển và phát hành ứng dụng Python, cần tách rõ **lắp ráp ứng dụng**, **khởi tạo tài nguyên** và **cho phép xử lý lưu lượng**. Bài này tập trung vào ranh giới đó đối với dịch vụ web WSGI/ASGI. Cách xác định chủ sở hữu và thu hồi tài nguyên cũng áp dụng được cho một công cụ dòng lệnh hoặc tiến trình xử lý tác vụ nền, dù chúng không có cùng giao thức máy chủ.

## 1. “Dùng chung” là dùng chung trong phạm vi nào?

Tài nguyên dùng chung là đối tượng được tái sử dụng qua nhiều yêu cầu trong một phạm vi đã xác định. Không nên hiểu cụm này là một đối tượng duy nhất cho mọi tiến trình, mọi máy và mọi bản sao của dịch vụ.

| Đối tượng | Phạm vi thường phù hợp | Điều không nên suy diễn |
| --- | --- | --- |
| Cấu hình đã kiểm tra, bảng hằng số | Một phiên bản ứng dụng; ưu tiên bất biến | Không đồng nghĩa được phép ghi lại cấu hình từ request |
| Pool kết nối cơ sở dữ liệu | Vòng đời worker, theo ràng buộc của driver | Một connection hoặc transaction không phải pool để chia sẻ tùy ý |
| HTTP client có tái sử dụng kết nối | Vòng đời worker hoặc event loop phù hợp | Không đặt thông tin riêng của từng người dùng vào header mặc định dùng chung |
| Mô hình suy luận, bộ quy tắc hoặc dữ liệu tra cứu | Một worker nếu thư viện cho phép tái sử dụng | Nhiều worker có thể nhân số bản sao và mức dùng bộ nhớ |
| Session cơ sở dữ liệu, transaction | Một đơn vị công việc hoặc một request | Không giữ một session chung cho tất cả request |
| Dữ liệu người dùng hiện tại, mã theo dõi request | Request hoặc ngữ cảnh tác vụ tương ứng | Không ghi vào biến toàn cục dùng chung |

Ba câu hỏi cần trả lời cho từng tài nguyên:

1. **Ai tạo và ai đóng?** Nếu startup tạo pool thì thành phần quản lý vòng đời phải chịu trách nhiệm đóng pool.
2. **Ai được dùng?** Ví dụ, các request trên cùng event loop có thể được cấp tham chiếu đến pool nếu driver cho phép; tiến trình khác phải có tài nguyên riêng.
3. **Ai được sửa?** Một bảng tra cứu chỉ đọc dễ chia sẻ hơn một dictionary mà mọi request đều được phép cập nhật.

Theo [đặc tả ASGI Lifespan](https://asgi.readthedocs.io/en/latest/specs/lifespan.html), vòng đời cần chạy trong event loop xử lý request; môi trường nhiều tiến trình có sự kiện vòng đời ở từng tiến trình. Vì vậy, tránh tạo một async client trong event loop tạm thời rồi đưa nó sang event loop của máy chủ.

**Tạo một lần** trong bài này có nghĩa là một lần cho mỗi lượt vòng đời hợp lệ của một ứng dụng trong worker, không phải một lần duy nhất cho toàn hệ thống. Reload khi phát triển, thay worker và triển khai phiên bản mới đều có thể tạo lượt vòng đời mới.

## 2. Hợp đồng trước khi mở cổng xử lý

Có thể mô hình hóa ứng dụng bằng các trạng thái sau:

```mermaid
flowchart TD
    A["CREATED: lắp ráp ứng dụng"] --> B["STARTING: cấp phát và kiểm tra"]
    B -->|Đủ điều kiện bắt buộc| C["READY: công bố bộ tài nguyên"]
    C --> D["STOPPING: phối hợp ngừng nhận việc"]
    D --> E["Thu hồi ngược thứ tự phụ thuộc"]
    E --> F["CLOSED: kết thúc vòng đời"]
    B -->|Lỗi hoặc timeout| G["FAILED: không công bố sẵn sàng"]
    G --> H["Thu hồi phần đã tạo và báo lỗi"]
```

- `CREATED`: đã có định nghĩa route và cấu hình đầu vào, chưa có tài nguyên hoạt động.
- `STARTING`: đang kiểm tra, cấp phát, xác thực điều kiện và làm nóng tối thiểu.
- `READY`: tất cả điều kiện bắt buộc đã đạt, bộ tài nguyên hoàn chỉnh đã được công bố cho handler.
- `FAILED`: không được chuyển thành `READY` bằng cách bỏ qua lỗi bắt buộc.
- `STOPPING`: ngừng coi worker là nơi nhận công việc mới; việc tháo dỡ tài nguyên phải phối hợp với máy chủ.

Các bất biến quan trọng:

- Trước `READY`, handler nghiệp vụ không được dựa vào một bộ tài nguyên đang lắp dở.
- Một pool đã tạo phải có đường thu hồi ngay cả khi bước tiếp theo thất bại.
- Thứ tự thu hồi ngược thứ tự phụ thuộc: cache dùng pool thì thu hồi cache trước pool.
- Chỉ công bố bộ tài nguyên sau khi kiểm tra xong, thay vì gắn từng thuộc tính chưa hoàn chỉnh lên đối tượng ứng dụng.
- Lỗi startup bắt buộc phải đi tới cơ chế báo thất bại của framework/máy chủ, không được biến thành khởi động thành công.

Cổng TCP có thể đã được tiến trình quản lý mở hoặc socket đã được chia sẻ cho nhiều worker. Điều cần bảo đảm là **worker chưa xử lý request nghiệp vụ khi chưa khởi tạo xong**, không phải khẳng định mọi socket luôn đóng trong giai đoạn này.

ASGI định nghĩa thông điệp hoàn thành startup mà máy chủ phải chờ trước khi xử lý kết nối. Nếu tự viết ASGI mức thấp, cần phân biệt báo `lifespan.startup.failed` với việc đơn thuần không hỗ trợ lifespan; hai tình huống không có cùng ý nghĩa. Khi dùng framework, hãy dùng cơ chế lifespan của framework và cấu hình máy chủ không bỏ qua vòng đời cần thiết. Xem [quy định startup của ASGI](https://asgi.readthedocs.io/en/latest/specs/lifespan.html#startup-complete-send-event).

## 3. Thiết kế trình tự khởi tạo

### 3.1. Liệt kê điều kiện và quan hệ phụ thuộc

Ví dụ một API danh mục minh họa cần:

```text
Cấu hình hợp lệ
      |
      v
Pool có thể sử dụng
      |
      v
Đọc hai bản ghi mẫu và tạo cache chỉ đọc
      |
      v
Công bố Resources -> READY
```

Mỗi bước cần có điều kiện thành công cụ thể. “Đã tạo đối tượng client” có thể chỉ là tạo một lớp Python, chưa chứng minh thư viện đã thiết lập kết nối. Đối với thư viện có khởi tạo lười, cần một thao tác kiểm tra có giới hạn phù hợp với hợp đồng của thư viện. Trong bài, toàn bộ thao tác này được thay bằng fixture trong bộ nhớ.

| Bước | Điều cần xác nhận | Chính sách nếu thất bại |
| --- | --- | --- |
| Đọc cấu hình | Giá trị bắt buộc có mặt, kiểu và giới hạn hợp lệ | Dừng trước khi cấp phát tài nguyên |
| Tạo pool/client | Đúng phạm vi, có giới hạn, có hàm đóng | Thu hồi phần đã tạo và báo lỗi |
| Kiểm tra bắt buộc | Đúng điều kiện tối thiểu để phục vụ nghiệp vụ | Không sẵn sàng nếu không đạt |
| Làm nóng | Chỉ nạp phần dữ liệu cần thiết, số lượng hữu hạn | Dừng hoặc giảm chức năng theo chính sách đã công bố |
| Công bố tài nguyên | Bộ tài nguyên đầy đủ, không có giá trị nửa chừng | Chỉ sau bước này mới cho phép `READY` |

Phân loại **bắt buộc** và **tùy chọn** theo hợp đồng nghiệp vụ. Nếu API buộc phải đọc dữ liệu chính xác từ cơ sở dữ liệu, không được tự thay bằng dữ liệu rỗng rồi báo sẵn sàng. Nếu tính năng gợi ý là tùy chọn, có thể vô hiệu hóa rõ tính năng đó khi không khởi tạo được, với metric và trạng thái phù hợp. Không để cùng một lỗi lúc bị bỏ qua, lúc gây dừng chỉ vì thứ tự import thay đổi.

### 3.2. Tách app factory khỏi thao tác có tác dụng phụ

App factory nên lắp ráp route, nhận cấu hình và đăng ký vòng đời. Import module hoặc gọi factory không nên tự mở kết nối, tải tệp lớn hay tạo tác vụ nền ngoài kiểm soát.

Mẫu cần tránh:

```python
# Minh họa phản mẫu, không phải mã để thực thi.
# pool = create_pool(settings)  # Chạy ngay khi import.
# application = build_application(pool)
```

Tác dụng phụ ở thời điểm import làm khó kiểm thử, có thể chạy ở tiến trình không xử lý request và khiến công cụ chỉ muốn đọc metadata cũng phải có hạ tầng. Chỉ đặt ở mức module những định nghĩa và giá trị thuần không có tài nguyên sống. Tài nguyên có socket, thread, khóa hoặc gắn với event loop cần được tạo trong ngữ cảnh vận hành đúng của chúng.

### 3.3. Tuần tự trước, song song khi thật sự độc lập

Khởi tạo tuần tự giúp nhìn rõ thứ tự thu hồi và nguyên nhân thất bại. Chỉ chạy song song các bước không phụ thuộc nhau và có cơ chế đợi tất cả, hủy phần còn lại khi cần, rồi thu hồi phần đã tạo. Không dùng tác vụ “bắn đi rồi quên” để làm nóng tài nguyên bắt buộc rồi lập tức đánh dấu sẵn sàng.

Một thao tác CPU nặng hoặc hàm I/O đồng bộ chạy trực tiếp trong `async def` vẫn có thể chặn event loop. Viết từ khóa `async` không tự biến thư viện đồng bộ thành bất đồng bộ. Việc chuyển sang thread hoặc tiến trình cũng phải xét tính an toàn của thư viện và cách dừng công việc, không chỉ bọc một hàm là xong.

## 4. Sản phẩm mẫu: Ví dụ ASGI hoàn toàn ngoại tuyến

Ví dụ sử dụng Python 3.11 trở lên vì có `asyncio.timeout()`, cùng Starlette và các phụ thuộc kiểm thử đã được khóa phiên bản tương thích trong môi trường học tập. Các lớp `FakePool` và cache bên dưới chỉ xử lý **hai bản ghi cố định trong bộ nhớ**. Không có URL đích, tài khoản, khóa truy cập, cơ sở dữ liệu thật, listener hay tác vụ nền. Các tên tệp trong đoạn mã chỉ mô tả cách tổ chức ví dụ, không đòi hỏi chạy máy chủ để hiểu bài.

Chọn giao diện `lifespan` để thấy rõ phần trước khi phục vụ và phần thu hồi. Starlette không bắt đầu phục vụ request cho đến khi phần khởi tạo lifespan hoàn tất. Cơ chế này được mô tả trong [tài liệu lifespan chính thức của Starlette](https://starlette.dev/lifespan/).

**Kịch bản đầu-cuối:** Với `Settings()` mặc định, factory chưa mở tài nguyên; khi vào lifespan, pool giả được kiểm tra rồi nạp cache từ `BOOK-01: Sổ tay` và `PEN-01: Bút chì`. Hai lần gọi `/items` trong tiến trình phải cùng trả HTTP 200 với hai mặt hàng theo thứ tự SKU và dùng lại cùng một `Resources`; `/ready` trả HTTP 200 với `{"ready": true}`. Khi thoát lifespan, trace kỳ vọng là `pool.open → cache.open → ready → not-ready → cache.close → pool.close`, tài nguyên công bố trở về `None`. Nhánh `fault="cache"` phải báo `StartupError`, không có `ready`, vẫn dọn cache và đóng pool; mã kiểm thử ở mục 6 đặc tả cả hai đường này mà không mở máy chủ thật.

### 4.1. Ứng dụng minh họa `app_demo.py`

```python
import asyncio
from collections import deque
from collections.abc import AsyncIterator, Mapping
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


Fault = Literal["none", "pool", "cache", "slow-cache"]
Trace = deque[str]


class StartupError(RuntimeError):
    """Lỗi có chủ đích của fixture, không chứa thông tin bí mật."""


@dataclass(frozen=True)
class Settings:
    startup_budget_s: float = 1.0
    fault: Fault = "none"

    def validate(self) -> None:
        if not 0.001 <= self.startup_budget_s <= 5.0:
            raise ValueError("startup_budget_s must be in [0.001, 5.0]")
        if self.fault not in {"none", "pool", "cache", "slow-cache"}:
            raise ValueError("unknown fixture fault")


class FakePool:
    """Mô phỏng một handle có vòng đời, không phải pool kết nối thật."""

    def __init__(self, trace: Trace) -> None:
        self.closed = False
        self.trace = trace
        self.trace.append("pool.open")

    async def check(self) -> None:
        await asyncio.sleep(0)
        if self.closed:
            raise RuntimeError("fixture pool is closed")

    async def read_seed(self) -> dict[str, str]:
        await self.check()
        return {"BOOK-01": "Sổ tay", "PEN-01": "Bút chì"}

    async def aclose(self) -> None:
        if not self.closed:
            self.closed = True
            self.trace.append("pool.close")


@asynccontextmanager
async def open_pool(
    settings: Settings, trace: Trace
) -> AsyncIterator[FakePool]:
    pool = FakePool(trace)
    try:
        await pool.check()
        if settings.fault == "pool":
            raise StartupError("mock-pool-check-failed")
        yield pool
    finally:
        await pool.aclose()


@asynccontextmanager
async def open_catalog(
    pool: FakePool, settings: Settings, trace: Trace
) -> AsyncIterator[Mapping[str, str]]:
    values: dict[str, str] = {}
    trace.append("cache.open")
    try:
        if settings.fault == "slow-cache":
            await asyncio.sleep(0.05)
        values.update(await pool.read_seed())
        if settings.fault == "cache":
            raise StartupError("mock-cache-validation-failed")
        yield MappingProxyType(values)
    finally:
        values.clear()
        trace.append("cache.close")


@dataclass(frozen=True)
class Resources:
    pool: FakePool
    catalog: Mapping[str, str]


def require_resources(request: Request) -> Resources:
    resources = request.app.state.resources
    if not request.app.state.ready or resources is None:
        raise HTTPException(status_code=503, detail="not ready")
    return resources


async def readiness(request: Request) -> JSONResponse:
    ready = (
        request.app.state.ready
        and request.app.state.resources is not None
    )
    return JSONResponse({"ready": ready}, status_code=200 if ready else 503)


async def list_items(request: Request) -> JSONResponse:
    resources = require_resources(request)
    items = [
        {"sku": sku, "name": name}
        for sku, name in sorted(resources.catalog.items())
    ]
    return JSONResponse({"items": items})


def create_app(settings: Settings | None = None) -> Starlette:
    settings = settings if settings is not None else Settings()
    settings.validate()
    trace: Trace = deque(maxlen=32)

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        app.state.ready = False
        app.state.resources = None
        async with AsyncExitStack() as stack:
            # Ngân sách này chỉ bao phần khởi tạo, không bao thời gian phục vụ.
            async with asyncio.timeout(settings.startup_budget_s):
                pool = await stack.enter_async_context(
                    open_pool(settings, trace)
                )
                catalog = await stack.enter_async_context(
                    open_catalog(pool, settings, trace)
                )
                resources = Resources(pool=pool, catalog=catalog)

            # Không có await giữa công bố bộ hoàn chỉnh và cờ ready.
            app.state.resources = resources
            app.state.ready = True
            trace.append("ready")
            try:
                yield
            finally:
                app.state.ready = False
                app.state.resources = None
                trace.append("not-ready")
        # Stack thu hồi cache trước, pool sau.

    app = Starlette(
        debug=False,
        routes=[
            Route("/ready", readiness, methods=["GET"]),
            Route("/items", list_items, methods=["GET"]),
        ],
        lifespan=lifespan,
    )
    app.state.ready = False
    app.state.resources = None
    app.state.trace = trace
    return app
```

### 4.2. Những quyết định cần đọc ra từ mã

**Factory chưa khởi tạo tài nguyên.** `create_app()` xác thực cấu hình thuần, tạo danh sách route và đăng ký hàm lifespan. Chỉ khi vòng đời thực sự bắt đầu mới có sự kiện `pool.open`.

**Mỗi ứng dụng có vùng trạng thái riêng.** Không có `pool` toàn cục để hai ứng dụng trong cùng tiến trình vô tình dùng chung. Handler lấy tham chiếu từ `request.app.state`. Đây là cơ chế lưu trạng thái trên ứng dụng được [Starlette hỗ trợ](https://starlette.dev/applications/#storing-state-on-the-app-instance). `app.state` không tự làm đối tượng bên trong an toàn cho nhiều thread hoặc nhiều tác vụ; đó vẫn là hợp đồng của từng tài nguyên.

**Chỉ công bố một bộ hoàn chỉnh.** Khi cache chưa sẵn sàng, tài nguyên mới vẫn nằm trong biến cục bộ của lifespan. `Resources` là lớp dữ liệu cố định tham chiếu; cache được bọc chỉ đọc. `frozen=True` không làm cho mọi đối tượng lồng bên trong đều bất biến, nên không được suy ra rằng `FakePool` mất khả năng thay đổi trạng thái.

**Tài nguyên đang mở dở tự thu hồi chính nó.** Nếu `open_catalog()` lỗi trước `yield`, nó chưa được đăng ký như một context manager đã vào thành công trong stack. Vì vậy, `finally` bên trong `open_catalog()` phải xóa phần cache đã tạo. Tương tự, pool tự đóng nếu kiểm tra pool thất bại. Stack chịu trách nhiệm cho các tài nguyên đã vào thành công trước đó.

**Thứ tự thoát có chủ ý.** `AsyncExitStack` nằm ngoài khối timeout để phần thu hồi không bị buộc phải chạy trong ngân sách startup đã hết. Khi cache lỗi, cache tự dọn trước rồi stack đóng pool. Khi chạy bình thường, thoát lifespan đặt trạng thái không sẵn sàng, sau đó stack đóng cache rồi pool. Cơ chế context manager bất đồng bộ và stack thu hồi được mô tả trong [Python `contextlib`](https://docs.python.org/3.11/library/contextlib.html#contextlib.AsyncExitStack).

**Fixture được giới hạn.** Dữ liệu có hai bản ghi; trace chỉ giữ tối đa 32 sự kiện; tình huống chậm chỉ chờ 0,05 giây nếu không bị hủy sớm. Không có vòng lặp retry, tăng kích thước pool hay tải toàn bộ dữ liệu từ bên ngoài. `FakePool` chỉ giúp quan sát vòng đời, không mô phỏng đầy đủ cơ chế mượn/trả kết nối hoặc tranh chấp của một pool thật.

## 5. Timeout, hủy và lỗi khởi tạo từng phần

Một timeout không nên chỉ tồn tại trong tài liệu triển khai. Cần có giới hạn cho thao tác kết nối, đọc, chờ tài nguyên và tổng ngân sách khởi tạo. Các giới hạn đó phải phù hợp với thời gian máy chủ và nền tảng triển khai cho phép worker bắt đầu.

`asyncio.timeout()` có từ Python 3.11. Nó sử dụng cơ chế hủy tác vụ và biểu diễn việc hết hạn bằng `TimeoutError` ở ngoài khối context. Nó không thể cưỡng bức ngắt một hàm đồng bộ đang chặn event loop. Không bắt rồi nuốt `CancelledError` để tiếp tục startup. Xem [tài liệu timeout và hủy của Python 3.11](https://docs.python.org/3.11/library/asyncio-task.html#timeouts).

Trong ví dụ, `startup_budget_s` giới hạn phần khởi tạo có chờ bất đồng bộ. Nó **không phải cam kết cứng rằng toàn bộ tiến trình sẽ kết thúc trong đúng số giây đó**: tác vụ phải hợp tác với việc hủy, và phần thu hồi còn cần thời gian. Các hàm thu hồi giả lập hoàn tất ngay, nhưng client thật phải có chiến lược đóng hữu hạn phù hợp với thư viện và thời gian chờ dừng của máy chủ. Không thể bảo đảm `finally` chạy nếu tiến trình bị kết thúc cưỡng bức hoặc máy chủ bị mất điện.

| Tình huống trong fixture | Những gì đã tạo | Kết quả bắt buộc |
| --- | --- | --- |
| Cấu hình ngân sách không hợp lệ | Chưa có pool, chưa có cache | Factory báo lỗi; không có tài nguyên để đóng |
| Kiểm tra pool thất bại | Handle pool | Pool tự đóng; không mở cache; không có `ready` |
| Kiểm tra cache thất bại | Pool và cache một phần | Cache tự dọn, pool đóng; lỗi gốc được đưa ra ngoài |
| Cache chờ lâu hơn ngân sách | Pool, cache đang mở | Hủy bước chờ, dọn cache, đóng pool, không công bố tài nguyên |
| Startup thành công | Pool và cache hoàn chỉnh | Chỉ lúc này mới có sự kiện `ready` |

Nếu cần retry cho lỗi tạm thời trong một ứng dụng thật:

- Xác định loại lỗi được retry, số lần tối đa và tổng thời gian tối đa.
- Không retry lỗi cấu hình sai, dữ liệu đầu vào không hợp lệ hoặc thiếu quyền bằng cách chờ vô hạn.
- Mỗi lần thử thất bại phải thu hồi phần tài nguyên của lần đó.
- Tránh để mọi worker cùng thử lại theo một nhịp cố định khi hạ tầng vừa gặp sự cố.
- Không để retry nội bộ kéo dài vượt giới hạn startup mà nền tảng đã chấp thuận.

Ví dụ không cài retry để đường lỗi rõ ràng. Dừng sớm khi không thể đáp ứng điều kiện bắt buộc thường dễ vận hành hơn một worker sống mãi ở trạng thái chưa hoàn tất khởi tạo.

## 6. Kiểm chứng bằng fixture, không cần máy chủ thật

Kiểm thử vòng đời khác với kiểm thử một hàm handler. Chỉ khẳng định `/items` trả về dữ liệu chưa chứng minh được pool mở đúng một lần, startup lỗi có rollback hay tài nguyên đã đóng sau khi ứng dụng dừng.

Các kiểm thử sau mô tả `test_app_demo.py`, giả định môi trường đã có bộ phụ thuộc kiểm thử tương thích. Test client gọi ứng dụng trong tiến trình, không yêu cầu mở cổng hoặc kết nối ra một dịch vụ thật. Dùng `with TestClient(app, backend="asyncio")` để chạy lifespan, không chỉ khởi tạo đối tượng client. Đây là yêu cầu được nêu trong [tài liệu TestClient của Starlette](https://starlette.dev/testclient/).

Ví dụ dùng backend `asyncio`, phù hợp với `asyncio.timeout()` trong ứng dụng. Không tự chuyển sang backend Trio rồi kỳ vọng các primitive riêng của asyncio vẫn hoạt động như cũ.

```python
import pytest
from starlette.testclient import TestClient

from app_demo import Settings, StartupError, create_app


def test_factory_has_no_live_resource() -> None:
    app = create_app()
    assert list(app.state.trace) == []
    assert app.state.resources is None
    assert app.state.ready is False


def test_success_reuses_resources_and_closes_in_reverse_order() -> None:
    app = create_app()
    with TestClient(app, backend="asyncio") as client:
        resources = app.state.resources
        assert resources is not None
        pool = resources.pool
        assert list(app.state.trace) == [
            "pool.open", "cache.open", "ready"
        ]
        assert client.get("/ready").status_code == 200
        first = client.get("/items")
        second = client.get("/items")
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json() == {
            "items": [
                {"sku": "BOOK-01", "name": "Sổ tay"},
                {"sku": "PEN-01", "name": "Bút chì"},
            ]
        }
        assert app.state.resources is resources
        assert list(app.state.trace).count("pool.open") == 1
        assert pool.closed is False

    assert pool.closed is True
    assert app.state.ready is False
    assert app.state.resources is None
    assert list(app.state.trace) == [
        "pool.open", "cache.open", "ready", "not-ready",
        "cache.close", "pool.close",
    ]


def test_pool_failure_never_reaches_ready() -> None:
    app = create_app(Settings(fault="pool"))
    with pytest.raises(StartupError, match="mock-pool-check-failed"):
        with TestClient(app, backend="asyncio"):
            pytest.fail("startup phải thất bại trước thân with")
    assert app.state.ready is False
    assert app.state.resources is None
    assert list(app.state.trace) == ["pool.open", "pool.close"]


def test_partial_cache_failure_rolls_back_pool() -> None:
    app = create_app(Settings(fault="cache"))
    with pytest.raises(StartupError, match="mock-cache-validation-failed"):
        with TestClient(app, backend="asyncio"):
            pytest.fail("không được phục vụ với cache hỏng")
    assert app.state.ready is False
    assert app.state.resources is None
    assert list(app.state.trace) == [
        "pool.open", "cache.open", "cache.close", "pool.close"
    ]


def test_timeout_rolls_back_without_publishing_resources() -> None:
    app = create_app(Settings(
        startup_budget_s=0.005,
        fault="slow-cache",
    ))
    with pytest.raises(TimeoutError):
        with TestClient(app, backend="asyncio"):
            pytest.fail("startup quá hạn không được báo sẵn sàng")
    assert app.state.ready is False
    assert app.state.resources is None
    trace = list(app.state.trace)
    assert "ready" not in trace
    assert trace[0] == "pool.open"
    assert trace[-1] == "pool.close"
    if "cache.open" in trace:
        assert trace.index("cache.open") < trace.index("cache.close")
        assert trace.index("cache.close") < trace.index("pool.close")


def test_invalid_config_acquires_nothing() -> None:
    with pytest.raises(ValueError, match="startup_budget_s"):
        create_app(Settings(startup_budget_s=0.0))
```

Ca timeout không ép so khớp toàn bộ trace: trên máy bận, ngân sách có thể hết trước khi cache được mở. Bất biến cần kiểm tra vẫn là không có `ready`, pool đã tạo phải đóng, và cache nếu đã bắt đầu mở phải được dọn trước pool. Không dùng một mốc thời gian sát để chứng minh độ chính xác thời gian thực của máy chủ.

Đầu ra ở đây là **kết quả kỳ vọng để người học đối chiếu**, không phải biên bản khẳng định đã chạy kiểm thử. Khi áp dụng cho driver thật, cần thêm kiểm thử tích hợp trong hạ tầng cô lập, đặc biệt đối với hành vi hủy, kết nối lười và giới hạn pool. Fixture không chứng minh được tính an toàn của một thư viện ngoài.

## 7. Readiness không thay thế vòng đời

`/ready` trong ví dụ phản ánh việc khởi tạo và công bố tài nguyên của worker đã hoàn tất. Nó không kiểm tra cơ sở dữ liệu thật, không xác nhận cache luôn còn mới, cũng không chứng minh mọi worker khác đều sẵn sàng.

Phân biệt ba ý nghĩa thường bị trộn lẫn:

| Tín hiệu | Câu hỏi cần trả lời | Lưu ý |
| --- | --- | --- |
| Startup | Worker có hoàn tất bước khởi tạo ban đầu không? | Cần đủ thời gian cho khởi tạo hợp lệ nhưng vẫn có giới hạn |
| Readiness | Worker có nên nhận công việc mới lúc này không? | Có thể thay đổi sau startup theo chính sách phục vụ |
| Liveness | Tiến trình còn hoạt động theo tiêu chí đã định không? | Không nên biến mọi sự cố phụ thuộc thành lý do khởi động lại hàng loạt |

Trong cùng một máy chủ ASGI chặn request đến khi startup xong, `/ready` của chính worker đó có thể chưa trả lời được lúc đang khởi tạo. Không cần phá rào startup chỉ để endpoint trả `false`; hệ thống kiểm tra phải hiểu giai đoạn chưa có phản hồi. Một tiến trình quản lý hoặc proxy có thể có endpoint riêng, nhưng không được dùng kết quả của nó để suy ra tài nguyên trong từng worker đã sẵn sàng.

Cờ `ready` không phải khóa đồng bộ tổng quát. Trong ví dụ, công bố tham chiếu và bật cờ không có `await` ở giữa, các request nằm trong mô hình event loop của ứng dụng. Nếu có nhiều thread truy cập hoặc sửa trạng thái, cần thiết kế đồng bộ thích hợp. Nếu có thay thế tài nguyên khi đang chạy, đó là một bài toán khác với công bố một lần ở startup.

Tương tự, đặt `ready=False` trong phần thoát lifespan không tự điều khiển load balancer và không tự rút request đang xử lý. Việc ngừng nhận lưu lượng, đợi công việc đang chạy và sau đó đóng tài nguyên phải phối hợp với máy chủ. Ở đây phần thoát được giữ để thể hiện quyền sở hữu và không bỏ quên tài nguyên đã tạo ở startup.

## 8. Nhiều worker, WSGI và ngân sách triển khai

### 8.1. Startup của mỗi worker không phải tác vụ duy nhất toàn cụm

Các việc như xây cache cục bộ, tạo client và mở pool thuộc startup của worker. Migration lược đồ, gieo dữ liệu dùng chung, tạo tài khoản quản trị hoặc công việc cần thực hiện duy nhất toàn hệ thống không nên được đặt tùy tiện ở đây. Khi nhiều worker cùng khởi động, chúng có thể thực hiện lặp lại hoặc tranh chấp. Đưa những việc có thay đổi dữ liệu dùng chung sang bước triển khai riêng có kiểm soát và quyền hạn phù hợp.

Đừng dùng một biến `initialized=True` để chống lặp toàn cụm. Biến đó chỉ tồn tại trong bộ nhớ của một tiến trình. Một khóa chỉ có trong Python cũng không điều phối các máy khác.

### 8.2. Pool nhỏ trong một worker có thể lớn khi nhân bản

Giả sử một bài toán lập kế hoạch có các số liệu giả định, không mở bất kỳ kết nối thật nào:

- Giới hạn dành cho nhóm ứng dụng là 32 kết nối.
- Dành 4 kết nối cho công cụ quản trị và công việc phụ trợ.
- Bình thường có 3 replica, mỗi replica có 2 worker.
- Mỗi worker được cấu hình tối đa 4 kết nối.
- Khi phát hành, có thể tồn tại thêm 1 replica tạm thời.

Khi bình thường, trần cấu hình là `3 × 2 × 4 + 4 = 28`, còn trong thời gian chồng lấn là `4 × 2 × 4 + 4 = 36`. Thiết kế vừa đủ cho trạng thái ổn định vẫn có thể vượt ngân sách lúc triển khai. Nếu giữ các điều kiện khác và hạ trần mỗi pool xuống 3 thì trường hợp chồng lấn là `4 × 2 × 3 + 4 = 28`.

Đây là tính trần theo giả định, không phải dự đoán số kết nối đang mở ở mọi thời điểm. Pool có thể mở lười; các ứng dụng khác, worker nền và kết nối đang thoát cũng phải được kiểm kê. Giảm pool cần đi kèm đánh giá lượng công việc đồng thời và thời gian chờ mượn kết nối, không chỉ làm phép chia để “hết lỗi”. Bộ nhớ cho mô hình và cache cũng phải tính theo số bản sao thực tế.

### 8.3. Không chép nguyên cơ chế ASGI sang WSGI

WSGI quy định giao diện gọi ứng dụng cho request, không cung cấp cùng giao thức lifespan startup/shutdown như ASGI. Cách nạp và triển khai ứng dụng phụ thuộc máy chủ, như nêu trong [PEP 3333](https://peps.python.org/pep-3333/#specification-overview).

Với ứng dụng WSGI đồng bộ:

- Chọn điểm khởi tạo do framework hoặc máy chủ thực sự hỗ trợ trước khi worker phục vụ, và xác minh thứ tự gọi.
- Dùng context manager đồng bộ hoặc `ExitStack` cho tài nguyên đồng bộ; không tự tạo event loop tạm chỉ để giữ một async client lâu dài.
- Nếu máy chủ nạp ứng dụng ở tiến trình quản lý rồi mới tạo worker, không mặc định tài nguyên sống được tạo ở factory sẽ an toàn sau khi fork. Kiểm tra hướng dẫn của máy chủ và driver, ưu tiên tạo tài nguyên đúng trong worker theo cơ chế được hỗ trợ.
- Nếu một worker xử lý nhiều thread, chỉ chia sẻ đối tượng được thư viện công bố là an toàn cho mô hình đó. Vẫn cấp session/transaction theo đơn vị công việc.
- Không dùng hook “request đầu tiên” làm bằng chứng cho khởi tạo trước lưu lượng: lúc đó đã có một request chạm tới ứng dụng.

Trong FastAPI, giao diện `FastAPI(lifespan=lifespan)` cũng hỗ trợ context manager kiểu này. Không đăng ký trùng vòng đời cũ và mới rồi giả định chúng đều được gọi; hãy đối chiếu [tài liệu lifespan FastAPI](https://fastapi.tiangolo.com/advanced/lifespan/#use-a-lifespan-context-manager) với phiên bản đã khóa của dự án. Bài không cần phụ thuộc vào một API khởi tạo mới hơn để giải thích nguyên tắc sở hữu tài nguyên.

## 9. Làm nóng vừa đủ và quan sát được thất bại

Khởi tạo trước lưu lượng không có nghĩa là dồn mọi công việc vào startup. Nếu cache chứa dữ liệu rất lớn, nạp toàn bộ có thể kéo dài rollout, nhân bộ nhớ giữa các worker và tạo đợt truy cập đồng loạt vào hạ tầng. Nên xác định phần bắt buộc tối thiểu, số lượng tối đa, giới hạn dung lượng và chính sách làm mới.

Trong ứng dụng thật, ghi các sự kiện có cấu trúc như tên bước, thời lượng, định danh worker, kết quả và loại lỗi đã lược bỏ thông tin nhạy cảm. Có thể đo số lần startup thành công/thất bại và thời gian từng bước. Tránh dùng dữ liệu đầu vào không giới hạn làm nhãn metric; không ghi mật khẩu, chuỗi kết nối chứa bí mật, token hoặc dữ liệu người dùng vào log startup. Endpoint readiness chỉ nên trả thông tin cần cho quyết định điều phối, không công khai cấu hình nội bộ.

Trace trong ví dụ là công cụ minh họa thứ tự, không phải hệ thống log dùng khi vận hành. Nó giúp trả lời câu hỏi quan trọng hơn “server đã in thông báo bắt đầu chưa”: **tài nguyên nào đã được cấp, tài nguyên nào đã được kiểm tra, và ai sẽ thu hồi nó nếu bước kế tiếp lỗi?**

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Chỉ request đầu tiên chậm hoặc lỗi | Tài nguyên còn khởi tạo lười trong handler | Đưa phần bắt buộc vào vòng đời, kiểm tra thật điều kiện cần thiết |
| Test handler đạt nhưng worker không mở được | Test bỏ qua lifespan hoặc dùng cấu hình khác | Chạy vòng đời trong test, tiêm cấu hình và fixture tường minh |
| Số kết nối tăng theo số worker | Mỗi worker có pool riêng | Tính tổng cả lúc rollout và kiểm tra giới hạn pool |
| Startup treo không có thông tin | Thiếu timeout hoặc chặn event loop | Đo từng bước, dùng giới hạn theo driver, không retry vô hạn |
| Lỗi “khác event loop” hoặc handle đóng | Tạo client ở import/loop tạm hoặc tái sử dụng sau vòng đời | Tạo và dùng trong đúng phạm vi, không giữ tham chiếu cũ |
| Cache lỗi nhưng readiness vẫn thành công | Nuốt ngoại lệ hoặc bật cờ quá sớm | Chỉ bật sau khi bộ tài nguyên hoàn chỉnh được công bố |
| Sau một startup lỗi vẫn còn tài nguyên | Chỉ dọn ở đường shutdown bình thường | Bổ sung `try/finally` ngay trong acquire/check trước `yield`; giữ stack để đóng các tài nguyên đã vào thành công |

## Bài thực hành

Dùng nguyên dữ kiện fixture của bài: pool giả, hai bản ghi cố định, cache bắt buộc; mỗi ứng dụng có vòng đời riêng. Không thêm dịch vụ, tài khoản hay yêu cầu mạng.

1. Với ngân sách 32 kết nối, dành riêng 4, có tối đa 4 replica kể cả chồng lấn và mỗi replica có 2 worker, tính trần pool nguyên lớn nhất cho mỗi worker không vượt ngân sách. Nêu tổng trần đã dùng, khoảng trống còn lại và lựa chọn nếu cần giữ thêm khoảng trống. Đây chỉ là phép tính, không mở kết nối.
2. Với `fault="cache"`, liệt kê thứ tự sự kiện từ khi vào lifespan đến khi ngoại lệ đi ra, trạng thái cuối của `ready` và `resources`. Giải thích vì sao không có sự kiện `not-ready` dù trạng thái cuối vẫn không sẵn sàng.
3. Một lập trình viên bỏ `finally` trong `open_catalog()` vì đã dùng `AsyncExitStack`. Giải thích tài nguyên nào không được stack thu hồi khi lỗi xảy ra trước `yield` và sửa trách nhiệm ở đâu.
4. Nếu chuyển `app.state.ready = True` lên trước khi mở cache, điều gì sai về hợp đồng dù máy chủ ASGI vẫn chặn request trong startup? Nếu sau đó ai đó viết `except Exception: pass` quanh phần mở cache thì lỗi thiết kế bộc lộ thế nào? Đưa ra thứ tự công bố đúng và chính sách đối với lỗi cache bắt buộc.
5. Nếu hai ứng dụng được tạo bằng hai lần `create_app()`, chúng có nên dùng chung pool không? Thiết kế kiểm thử ngoại tuyến có hai lifespan hoạt động chồng lấn: nêu các phép so sánh tham chiếu và trạng thái cần kiểm tra sau khi chỉ đóng ứng dụng thứ nhất để phát hiện chia sẻ ngoài ý muốn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Phần dành cho pool là `32 - 4 = 28`; có `4 × 2 = 8` pool, nên số nguyên lớn nhất là `floor(28 / 8) = 3`. Chọn 3 tạo trần tổng `8 × 3 + 4 = 28` gồm phần dành riêng, còn 4 kết nối khoảng trống theo đúng mô hình này. Nếu cần khoảng trống lớn hơn hoặc còn nguồn tiêu thụ chưa tính, phải giảm tiếp hoặc điều chỉnh số worker/replica sau khi đánh giá năng lực.
2. Trace là `pool.open`, `cache.open`, `cache.close`, `pool.close`. Lỗi phát sinh trước khi bộ tài nguyên được công bố và trước khi đi vào khối `try: yield` của lifespan. Cờ vẫn `False` và resources vẫn `None` như đã gán lúc bắt đầu; không cần đi qua trạng thái sẵn sàng rồi mới hạ cờ.
3. `open_catalog()` chưa vào thành công nên stack chưa đăng ký hàm thoát cho nó. Những gì nó cấp phát trước khi thất bại phải được dọn trong chính quá trình acquire/check của nó. Pool đã vào thành công vẫn do stack thu hồi. Cần khôi phục `try/finally` bên trong `open_catalog()` hoặc một cơ chế tương đương bảo vệ khởi tạo từng phần.
4. Cờ đã nói điều chưa đúng về trạng thái ứng dụng, làm sai ý nghĩa kiểm tra và khó mở rộng. Nếu nuốt lỗi bắt buộc, startup có thể hoàn tất với cache thiếu; handler không có bộ tài nguyên hợp lệ dù readiness có thể đã báo thành công. Rào của máy chủ không chữa được lỗi khai báo thành công sai. Thứ tự đúng là kiểm tra pool, hoàn tất cache, tạo `Resources`, công bố tham chiếu rồi mới bật `ready`; lỗi cache phải được thu hồi và truyền ra để startup thất bại.
5. Mỗi app có một lượt vòng đời riêng nên không nên chia sẻ pool trong thiết kế này. Khi cả hai lifespan đang hoạt động, giữ `r1`, `r2` và hai pool; kiểm tra `r1 is not r2`, `r1.pool is not r2.pool`, cả hai pool chưa đóng. Sau khi đóng app thứ nhất, pool thứ nhất phải đóng, pool thứ hai còn mở, app thứ hai vẫn sẵn sàng và `/items` vẫn trả hai bản ghi. Không chỉ so nội dung cache, vì hai cache độc lập vẫn có thể có dữ liệu giống hệt nhau. Cuối cùng thoát lifespan thứ hai để thu hồi nốt tài nguyên của nó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có thể dùng chung pool trong một worker nhưng không nên dùng chung một session/transaction cho mọi request?
2. Vì sao app factory thành công chưa chứng minh ứng dụng đã sẵn sàng phục vụ?
3. Startup, readiness và liveness trả lời ba câu hỏi khác nhau nào? Vì sao `/ready` có thể chưa phản hồi trong startup ASGI?
4. Một hàm đồng bộ chặn event loop được gọi bên trong `asyncio.timeout()` có chắc dừng đúng hạn không? Vì sao không được nuốt `CancelledError` để tiếp tục startup?
5. Vì sao migration hoặc công việc cần chạy duy nhất toàn hệ thống không nên được đặt trong startup từng worker, kể cả khi có biến `initialized=True`?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Pool được thiết kế để cấp tài nguyên cho nhiều đơn vị công việc theo hợp đồng driver; session/transaction giữ trạng thái của một đơn vị công việc. Chia sẻ session có thể trộn giao dịch và dữ liệu giữa các request, nên cấp nó theo request hoặc tác vụ.
2. Factory chỉ kiểm tra cấu hình thuần và lắp ráp ứng dụng; trong mẫu này chưa có `pool.open`. Chỉ sau khi lifespan cấp phát, kiểm tra và công bố đầy đủ tài nguyên mới được báo sẵn sàng.
3. Startup hỏi khởi tạo ban đầu đã hoàn tất chưa; readiness hỏi hiện tại có nên nhận công việc mới không; liveness hỏi tiến trình còn hoạt động theo tiêu chí đã định không. Máy chủ ASGI chờ startup hoàn tất trước khi phục vụ nên endpoint của chính worker có thể chưa truy cập được, không phải đã trả `false`.
4. Không chắc: timeout cần event loop có cơ hội xử lý việc hủy, không cưỡng bức ngắt hàm đồng bộ đang chặn. Nuốt `CancelledError` phá cơ chế hủy và có thể cho startup tiếp tục sau ngân sách thay vì dọn phần đã tạo rồi báo thất bại.
5. Mỗi worker có startup và bộ nhớ riêng, nên công việc có thể lặp lại hoặc tranh chấp khi nhiều worker chạy. Biến Python chỉ ngăn lặp trong phạm vi của nó, không điều phối toàn cụm; công việc duy nhất cần bước triển khai riêng có kiểm soát.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê chủ sở hữu, phạm vi request/worker/event loop và cách đóng cho từng tài nguyên.
- [ ] Xác nhận import và app factory không mở tài nguyên sống; trace sau factory còn rỗng.
- [ ] Kiểm tra cấu hình sai bị từ chối trước khi tạo pool hoặc cache.
- [ ] Chỉ công bố `Resources` đầy đủ và bật `ready` sau tất cả kiểm tra bắt buộc.
- [ ] Đối chiếu đường lỗi pool, lỗi cache và timeout: không có `ready`, mọi phần đã tạo được thu hồi.
- [ ] Xác nhận cache đóng trước pool và trạng thái công bố được xóa khi thoát vòng đời bình thường.
- [ ] Thiết kế kiểm thử chạy lifespan bằng context manager, kiểm tra tái sử dụng trong một app và cách ly giữa hai app.
- [ ] Tính trần pool và bộ nhớ theo toàn bộ worker/replica, kể cả thời gian phát hành chồng lấn.
- [ ] Giữ fixture ở hai bản ghi, trace tối đa 32 sự kiện, không có mạng, listener hoặc thông tin truy cập thật; log không lộ bí mật.

## Kết luận

Khởi tạo tài nguyên trước lưu lượng là một hợp đồng về thứ tự và quyền sở hữu: **kiểm tra cấu hình, cấp phát trong đúng phạm vi, xác nhận điều kiện bắt buộc, công bố bộ tài nguyên hoàn chỉnh, rồi mới sẵn sàng**. Đường thất bại phải được thiết kế ngay cùng đường thành công, với thời gian chờ hữu hạn và thu hồi cả phần đã khởi tạo dở.

Đối với ứng dụng Python từ CLI đến web và worker nền, nguyên tắc có thể giữ nguyên dù điểm gắn vòng đời khác nhau: không giấu tài nguyên sống ở import, không dùng “singleton” để thay cho phân tích phạm vi, và không giao những lỗi khởi tạo có thể phát hiện sớm cho yêu cầu đầu tiên của người dùng.

## Tài liệu tham khảo

- [ASGI Lifespan Specification](https://asgi.readthedocs.io/en/latest/specs/lifespan.html): Tra cứu phạm vi event loop, thông điệp startup thành công/thất bại và trách nhiệm chờ của máy chủ.
- [Starlette Lifespan](https://starlette.dev/lifespan/): Tra cứu context manager vòng đời, công bố trạng thái và cách dùng test client để chạy lifespan.
- [Python 3.11: `contextlib.AsyncExitStack`](https://docs.python.org/3.11/library/contextlib.html#contextlib.AsyncExitStack): Tra cứu đăng ký context manager bất đồng bộ và thứ tự thu hồi ngược.
- [Python 3.11: asyncio timeouts](https://docs.python.org/3.11/library/asyncio-task.html#timeouts): Tra cứu timeout dựa trên hủy tác vụ và vị trí xử lý `TimeoutError`.
- [PEP 3333: WSGI Specification Overview](https://peps.python.org/pep-3333/#specification-overview): Đối chiếu giao diện request WSGI với cơ chế lifespan ASGI để không áp dụng nhầm hook khởi tạo.
