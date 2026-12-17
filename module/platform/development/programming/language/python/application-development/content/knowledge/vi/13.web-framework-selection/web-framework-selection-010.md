# Quản lý dependency, lifespan, endpoint đồng bộ hoặc bất đồng bộ, middleware và lỗi trả về trong FastAPI

> **Trọng tâm bài học:** Phân định tài nguyên dùng chung theo lifespan, tài nguyên theo yêu cầu qua dependency và trách nhiệm của endpoint, middleware, exception handler trong một API FastAPI hoàn chỉnh. **Nguyên tắc cốt lõi:** Chọn mô hình đồng bộ hoặc bất đồng bộ theo lời gọi thực tế, giữ tài nguyên sống đủ lâu cho bên sử dụng và chỉ trả thành công khi nghiệp vụ đã được xác nhận.

## Mục tiêu học tập

- Phân loại đúng ít nhất năm trách nhiệm giữa lifespan, dependency, endpoint, middleware và exception handler.
- Thiết kế dependency có `yield`, xác định phạm vi thu hồi và phân biệt cache trong request với tài nguyên dùng chung của ứng dụng.
- Chọn `def` hoặc `async def` từ đặc tính I/O, đồng thời chỉ ra thao tác có thể chặn event loop.
- Xây dựng API lấy sản phẩm có timeout, kiểm tra dữ liệu upstream và hợp đồng lỗi không lộ chi tiết nhạy cảm.
- Kiểm chứng nhánh thành công, validation, lỗi upstream và việc đóng tài nguyên bằng dependency override, MockTransport và TestClient.

FastAPI giúp khai báo API ngắn gọn, nhưng độ tin cậy của dịch vụ phụ thuộc nhiều vào những gì xảy ra xung quanh endpoint: tài nguyên được mở lúc nào, mã nào có thể chặn event loop, kiểm tra dùng chung nằm ở đâu và lỗi được chuyển thành phản hồi như thế nào.

Trong chương **Lựa chọn framework web** của mô-đun `PYTHON_APPLICATION_DEVELOPMENT`, bài này tập trung vào các quyết định đó khi xây dựng và phát hành ứng dụng Python. Chúng liên quan trực tiếp đến phụ thuộc thư viện, kết nối cơ sở dữ liệu, API bên ngoài, tác vụ nền, kiểm thử và vận hành qua máy chủ ASGI.

Người học cần biết hàm Python, type hint, ngoại lệ, context manager và HTTP cơ bản. Các ví dụ dùng Python 3.10 trở lên, cú pháp Pydantic 2 và FastAPI có hỗ trợ các API được minh họa. Riêng `Depends(get_buffer, scope="function")` cần FastAPI từ 0.121.0. Dự án thực tế nên khóa bộ phiên bản FastAPI, Starlette, Pydantic, HTTPX và công cụ kiểm thử tương thích trong tệp quản lý phụ thuộc, thay vì nâng từng thư viện riêng lẻ không qua kiểm thử. Mốc hỗ trợ `scope="function"` được mô tả trong [hướng dẫn dependency nâng cao của FastAPI](https://fastapi.tiangolo.com/advanced/advanced-dependencies/).

## 1. Phân chia trách nhiệm trước khi viết endpoint

Trong bài, **dependency** chủ yếu là thành phần được FastAPI cung cấp qua `Depends`, khác với dependency là gói cài bằng trình quản lý phụ thuộc.

| Cơ chế | Câu hỏi cần trả lời | Ví dụ phù hợp |
|---|---|---|
| Lifespan | Cần chuẩn bị và thu hồi gì trong một vòng đời ứng dụng? | HTTP client dùng connection pool, database engine |
| Dependency | Endpoint cần dữ liệu hay dịch vụ nào, có cần dọn dẹp không? | Tham số phân trang, người dùng đã xác thực, session CSDL |
| Endpoint | Yêu cầu này thực hiện nghiệp vụ gì? | Đọc sản phẩm và tạo mô hình phản hồi |
| Middleware | Chính sách HTTP nào đi xuyên qua nhiều route? | Request ID, CORS, ghi nhận thời gian |
| Exception handler | Ngoại lệ này tương ứng với trạng thái và cấu trúc phản hồi nào? | Đổi lỗi nghiệp vụ thành 404 hoặc 409 |

Một cách tổ chức hữu ích là giữ endpoint mỏng: nhận dữ liệu đã được kiểm tra, gọi dịch vụ, trả dữ liệu đầu ra. Logic nghiệp vụ không nhất thiết phải biết `Request` hoặc `HTTPException`; lớp giao tiếp web có thể ánh xạ ngoại lệ nghiệp vụ sang HTTP.

Không dùng middleware thay thế mọi dependency. Ví dụ, phân quyền cho một thao tác cụ thể thường rõ ràng hơn khi biểu diễn bằng dependency của route hoặc router. Ngược lại, gắn request ID không cần lặp lại trong chữ ký tất cả endpoint.

## 2. Dependency injection: cung cấp giá trị và thể hiện quan hệ phụ thuộc

### 2.1. Truyền hàm cung cấp, không gọi hàm ngay

`Depends(get_page)` khai báo cách lấy giá trị khi xử lý yêu cầu. `Depends(get_page())` lại gọi hàm trong lúc tạo ứng dụng, thường không đúng ý định.

```python
from typing import Annotated

from fastapi import Depends, FastAPI, Query
from pydantic import BaseModel

app = FastAPI()


class Page(BaseModel):
    offset: int
    limit: int


async def get_page(
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page:
    return Page(offset=offset, limit=limit)


PageDep = Annotated[Page, Depends(get_page)]


@app.get("/products")
async def list_products(page: PageDep):
    return {"offset": page.offset, "limit": page.limit, "items": []}
```

Đây là ví dụ độc lập. FastAPI lấy query parameter, kiểm tra ràng buộc, gọi `get_page` và truyền kết quả vào endpoint. Type hint giúp công cụ phát triển hiểu kiểu; `Depends` mới là phần khai báo cơ chế cung cấp. Những tham số HTTP của dependency cũng góp phần vào mô tả OpenAPI. Xem [dependency injection trong FastAPI](https://fastapi.tiangolo.com/tutorial/dependencies/).

### 2.2. Dependency có thể phụ thuộc dependency khác

Một endpoint có thể cần `OrderService`; dịch vụ cần repository; repository cần session CSDL. Nên biểu diễn quan hệ này thành các hàm cung cấp nhỏ thay vì mở kết nối trong từng endpoint.

```mermaid
flowchart TD
    A["Endpoint read_order"] --> B["get_order_service"]
    B --> C["get_order_repository"]
    C --> D["get_session"]
    B --> E["get_current_user"]
```

Mũi tên thể hiện quan hệ cần được cung cấp, không cam kết thứ tự thực thi giữa các nhánh độc lập. Việc tách session, repository và danh tính giúp thay đúng phụ thuộc khi kiểm thử mà không sửa endpoint.

Mặc định, khi cùng một dependency được dùng lặp trong cùng yêu cầu với cùng ngữ cảnh giải dependency, FastAPI tái sử dụng kết quả đã lấy. Đây là cache trong yêu cầu, không phải cache toàn dịch vụ hay singleton giữa các yêu cầu. `use_cache=False` yêu cầu gọi lại ở vị trí khai báo đó; chỉ dùng khi thực sự cần giá trị mới. Xem [sub-dependencies và cơ chế cache](https://fastapi.tiangolo.com/tutorial/dependencies/sub-dependencies/).

Nếu chỉ cần kiểm tra mà không dùng giá trị trả về, có thể khai báo `dependencies=[Depends(check_access)]` trên route, router hoặc ứng dụng. Phạm vi càng rộng thì càng nhiều route chịu kiểm tra, kể cả route vận hành nếu chúng nằm trong phạm vi đó. Cần tách kiểm tra xác thực, quyền thao tác và kiểm tra tài nguyên thuộc người dùng; có danh tính hợp lệ chưa đồng nghĩa được phép đọc mọi bản ghi.

### 2.3. `yield` dành cho tài nguyên cần thu hồi

Dependency trả một giá trị bằng `return` phù hợp cho phân trang hoặc một tham chiếu dịch vụ. Dependency dùng `yield` phù hợp khi cần mở rồi đóng tài nguyên:

```python
from collections.abc import Iterator
from io import BytesIO


def get_buffer() -> Iterator[BytesIO]:
    buffer = BytesIO()
    try:
        yield buffer
    finally:
        buffer.close()
```

Đối tượng được `yield` sẽ được cấp cho bên sử dụng. Phần thu hồi cần đặt trong `finally` hoặc context manager để chạy cả khi có ngoại lệ. Nếu bắt lỗi chỉ để ghi log hay rollback, phải `raise` lại, trừ khi đang chủ động thay bằng một ngoại lệ phù hợp khác. Nuốt lỗi có thể làm luồng xử lý không còn phản ánh thất bại thật. Cách FastAPI quản lý phần vào và ra được giải thích trong [dependency có `yield`](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/).

Với CSDL, phân biệt **pool/engine dùng chung** và **session của từng đơn vị công việc**. Không chia sẻ một session có trạng thái giao dịch cho mọi request hoặc cho nhiều coroutine chạy đồng thời. Việc thu hồi session không phải vị trí mặc định để quyết định nghiệp vụ đã thành công. Xem [AsyncSession và tác vụ đồng thời trong SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#using-asyncsession-with-concurrent-tasks).

Ví dụ sau là mảnh ghép riêng cho ứng dụng đã cấu hình SQLAlchemy bất đồng bộ và đã đặt một `async_sessionmaker` tại `app.state.session_factory`:

```python
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.session_factory
    async with factory() as session:
        yield session
```

Đoạn này quản lý việc đóng session, không tự commit. Nghiệp vụ ghi dữ liệu nên hoàn tất giao dịch trước khi trả thành công, chẳng hạn dùng `async with session.begin():` trong lớp dịch vụ. Nếu commit thất bại sau khi đã gửi 200, ứng dụng không còn đổi được phản hồi để báo thao tác thất bại. Các ví dụ CSDL đầy đủ phải xác định thêm driver, engine, ranh giới giao dịch và chiến lược xử lý xung đột.

### 2.4. Chọn thời điểm thu hồi theo nhu cầu sử dụng

Với dependency có `yield` trên các phiên bản hỗ trợ `scope`:

- `scope="request"` là mặc định: giữ tài nguyên qua quá trình gửi phản hồi rồi thu hồi.
- `scope="function"`: thu hồi sau khi hàm endpoint kết thúc, trước khi gửi phản hồi.

```python
# Chỉ dùng khi không còn cần buffer sau khi endpoint trả về.
BufferDep = Annotated[BytesIO, Depends(get_buffer, scope="function")]
```

Chỉ dẫn `scope` không làm tài nguyên tự an toàn với mọi cách dùng. Nếu `StreamingResponse` đọc từ tài nguyên đó trong lúc phát từng phần dữ liệu, đóng sớm sẽ làm stream lỗi. Nếu tài nguyên chỉ phục vụ kiểm tra quyền rồi không còn dùng nữa, giữ nó suốt một stream dài lại gây lãng phí. Không để dependency có thời gian sống dài dựa vào tài nguyên đã bị thu hồi sớm hơn. Chi tiết thời điểm đã thay đổi qua các phiên bản, vì vậy cần đối chiếu phiên bản khóa của dự án với [hướng dẫn về scope và streaming](https://fastapi.tiangolo.com/advanced/advanced-dependencies/).

## 3. Lifespan: quản lý tài nguyên dùng chung của ứng dụng

Một HTTP client dùng connection pool nên được tái sử dụng trong vòng đời thích hợp, thay vì tạo lại ở mỗi lượt gọi API. Với HTTPX bất đồng bộ, dùng `AsyncClient` và đóng bằng context manager hoặc `aclose()`. Không khởi tạo client trong một vòng lặp xử lý nóng chỉ để gọi một request rồi bỏ. Xem [hướng dẫn HTTPX bất đồng bộ](https://www.python-httpx.org/async/) và [lợi ích của client có connection pool](https://www.python-httpx.org/advanced/clients/).

Bài này dùng giao diện context manager `FastAPI(lifespan=lifespan)` để thể hiện rõ cặp khởi tạo và thu hồi:

```python
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=3.0) as client:
        app.state.http_client = client
        try:
            yield
        finally:
            del app.state.http_client


app = FastAPI(lifespan=lifespan)


async def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client
```

Phần trước `yield` chuẩn bị tài nguyên; phần sau là thu hồi khi vòng đời kết thúc bình thường hoặc được shutdown có kiểm soát. Không trông chờ cleanup khi tiến trình bị buộc dừng tức thời. Các bản FastAPI mới còn có lifespan dependency trực tiếp; giao diện context manager vẫn được hỗ trợ. Nếu truyền `lifespan`, không thiết kế dựa vào việc các handler `@app.on_event("startup")`/`shutdown` cũ cũng chạy. Xem [tài liệu lifespan của FastAPI](https://fastapi.tiangolo.com/advanced/lifespan/).

Cần phân biệt ba loại trạng thái:

| Nơi giữ | Ý nghĩa trong thiết kế này | Không nên đặt |
|---|---|---|
| `app.state` | Tài nguyên dùng chung trong một instance ứng dụng | Người dùng hiện tại, session giao dịch chung |
| `request.state` | Ngữ cảnh gắn với yêu cầu hiện tại | Dữ liệu cần bền vững sau restart |
| Dependency theo request | Giá trị phục vụ một luồng xử lý, có thể cần cleanup | Tài nguyên phải là singleton toàn cụm |

Khi chạy nhiều worker process, không coi `app.state` là bộ nhớ chung giữa chúng. Mỗi worker có vòng đời và tài nguyên riêng theo [giao thức ASGI lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html). Nếu mỗi worker tạo pool tối đa 10 kết nối và triển khai 4 worker, riêng nhóm này có thể cần tới 40 kết nối; phải cộng thêm replica và các dịch vụ khác khi tính ngân sách CSDL. Migration schema hoặc một tác vụ chỉ được chạy một lần toàn hệ thống cần cơ chế triển khai riêng hoặc khóa phối hợp, không mặc nhiên đặt trong startup của từng worker.

Khởi tạo đối tượng client chưa chứng minh upstream đang hoạt động. Nếu muốn kiểm tra sẵn sàng lúc startup, phải thực hiện kiểm tra có timeout và có chính sách rõ ràng: chặn khởi động khi tài nguyên bắt buộc hỏng, hoặc khởi động ở trạng thái chưa sẵn sàng nếu hệ thống cho phép phục hồi sau đó.

## 4. Endpoint `def` hay `async def`: chọn theo lời gọi bên trong

FastAPI chạy endpoint và dependency viết bằng `def` qua thread pool. Với `async def`, thân hàm chạy trong luồng thực thi bất đồng bộ và chỉ nhường quyền phù hợp tại các thao tác có thể chờ. Một hàm tiện ích đồng bộ được gọi trực tiếp bên trong `async def` không tự được chuyển sang thread pool. Đây là khác biệt quan trọng trong [mô hình thực thi của FastAPI](https://fastapi.tiangolo.com/async/).

| Công việc thực tế | Cách tiếp cận ban đầu | Điểm cần kiểm soát |
|---|---|---|
| HTTP client/driver có API bất đồng bộ | `async def` và `await` | Timeout, số kết nối, hủy tác vụ |
| Thư viện I/O chỉ có API đồng bộ | Endpoint `def`, hoặc offload có chủ đích | Giới hạn thread, an toàn luồng của thư viện |
| Tính toán Python nặng CPU | Chuyển sang process/worker phù hợp | Ngân sách CPU, hàng đợi, thời hạn công việc |
| Tạo phản hồi nhỏ, không I/O chặn | `async def` là lựa chọn đơn giản | Không thêm công việc nặng vào đường xử lý |

Đoạn dưới mô phỏng hai kiểu chờ trong một ứng dụng độc lập; thời gian ngủ chỉ để minh họa, không phải phép đo hiệu năng:

```python
import asyncio
import time

from fastapi import FastAPI

app = FastAPI()


@app.get("/async-wait")
async def async_wait():
    await asyncio.sleep(0.05)
    return {"mode": "async"}


@app.get("/blocking-wait")
def blocking_wait():
    time.sleep(0.05)
    return {"mode": "thread-pool"}
```

Đổi `blocking_wait` thành `async def` nhưng vẫn giữ `time.sleep` sẽ chặn event loop trong khoảng chờ. Tương tự, `requests.get()` hoặc một driver CSDL đồng bộ không trở thành bất đồng bộ chỉ vì được đặt trong hàm async.

Thread pool cũng là tài nguyên hữu hạn và được nhiều phần của stack chia sẻ. Khi thư viện chặn quá lâu, request mới có thể phải đợi đến lượt dùng thread. Không tăng thread một cách mù quáng để che mất truy vấn chậm hoặc thiếu timeout. Giới hạn và các trường hợp dùng pool được nêu trong [tài liệu thread pool của Starlette](https://starlette.dev/threadpool/).

Nếu cần giữ endpoint async nhưng có một thao tác I/O đồng bộ nhỏ, có thể offload riêng bằng cơ chế thread của AnyIO/Starlette. Đừng offload rời rạc các bước truy cập cùng một tài nguyên có ràng buộc luồng mà chưa kiểm tra thư viện. Một phương án thường dễ suy luận hơn là giữ trọn đơn vị công việc đồng bộ trong một hàm có ranh giới rõ ràng.

`async` cho phép tận dụng lúc chờ I/O, không bảo đảm tăng tốc tính toán CPU và không loại bỏ giới hạn của CSDL hay upstream. Tăng số yêu cầu đồng thời mà không có giới hạn tài nguyên có thể làm dịch vụ phụ thuộc quá tải nhanh hơn.

## 5. Middleware: quan sát và áp dụng chính sách HTTP

Middleware bao quanh lời gọi vào tầng bên trong. Phần trước `await call_next(request)` chạy theo chiều yêu cầu đi vào; phần sau chạy theo chiều phản hồi đi ra. Khi thêm middleware bằng các lần đăng ký liên tiếp, middleware thêm sau nằm ngoài middleware thêm trước. Xem [thứ tự middleware trong FastAPI](https://fastapi.tiangolo.com/tutorial/middleware/).

```text
Yêu cầu  → middleware ngoài → middleware trong → router/endpoint
Phản hồi ← middleware ngoài ← middleware trong ← router/endpoint
```

Ứng dụng ở phần tiếp theo dùng middleware để sinh request ID và gắn header thời gian. Các lựa chọn thiết kế cần nhận diện:

- `request.state.request_id` cho handler phía trong truy cập ngữ cảnh của yêu cầu, không dùng biến toàn cục có thể bị request khác ghi đè.
- `perf_counter()` đo khoảng thời gian tương đối, phù hợp hơn đồng hồ lịch cho một khoảng xử lý; `X-Process-Time` trong ví dụ biểu diễn số giây.
- Khoảng thời gian quanh `call_next` không đồng nghĩa thời gian gửi hết một stream hoặc thời gian client nhận đủ dữ liệu.
- Nếu `call_next` ném ngoại lệ chưa được xử lý, phần gắn header phía sau không chạy. Muốn log luôn có thể dùng `finally`, nhưng không thể sửa một response chưa được tạo hoặc đã gửi xong.

Trong middleware, nếu chủ động từ chối yêu cầu, hãy trả về `Response` thích hợp. Đừng mặc định rằng `raise HTTPException` từ middleware sẽ đi qua cùng handler như khi được raise trong endpoint. Stack Starlette phân biệt middleware xử lý lỗi máy chủ và tầng xử lý ngoại lệ dự kiến; xem [cơ chế xử lý ngoại lệ của Starlette](https://starlette.dev/exceptions/).

Với yêu cầu nâng cao như đo toàn bộ stream hoặc truyền `ContextVar` qua nhiều tầng, nên xem pure ASGI middleware. `BaseHTTPMiddleware` có giới hạn về truyền ngữ cảnh. Nếu cần CORS header cả cho phản hồi 500 do ngoại lệ chưa xử lý, phải xem vị trí bọc CORS trong toàn stack; thêm CORS ở một tầng bên trong không bảo đảm phủ mọi lỗi. Xem [middleware và CORS global enforcement của Starlette](https://starlette.dev/middleware/).

Không đọc rồi ghi log toàn bộ body một cách mặc định: có thể làm lộ bí mật, tăng bộ nhớ và phá ý đồ xử lý stream. CORS cũng không thay thế xác thực hoặc phân quyền.

## 6. Lỗi trả về là hợp đồng của API

### 6.1. Phân loại trước khi ánh xạ

| Tình huống | Trạng thái thường dùng | Lưu ý |
|---|---|---|
| Dữ liệu đầu vào không qua validation của FastAPI | 422 mặc định | Client cần sửa dữ liệu |
| Thiếu hoặc sai thông tin xác thực | 401 | Giữ header xác thực cần thiết, chẳng hạn `WWW-Authenticate` |
| Đã có danh tính nhưng không đủ quyền | 403 | Không tiết lộ thêm tài nguyên nhạy cảm |
| Không có tài nguyên được yêu cầu | 404 | Có thể dùng để tránh tiết lộ sự tồn tại nếu chính sách yêu cầu |
| Xung đột trạng thái nghiệp vụ | 409 | Ví dụ chuyển trạng thái không hợp lệ |
| Phụ thuộc trả phản hồi hỏng trong vai trò gateway | 502 | Không trả nguyên dữ liệu lỗi nội bộ của upstream |
| Phụ thuộc tạm thời không truy cập được | 503 | Client chỉ retry theo chính sách an toàn |
| Chờ upstream quá hạn trong vai trò gateway | 504 | Không tự động lặp lại thao tác ghi |
| Lỗi lập trình hoặc response không đúng hợp đồng | 500 | Sửa phía máy chủ, không đổ thành lỗi đầu vào |

Đây là lựa chọn hợp đồng cho ví dụ dựa trên [ngữ nghĩa mã trạng thái trong RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#name-status-codes), không phải mọi ngoại lệ thư viện đều có một mã HTTP cố định. Chẳng hạn, upstream trả 401 có thể là cấu hình xác thực giữa hai dịch vụ bị sai, không có nghĩa người dùng cuối cần đăng nhập lại.

Dùng `raise HTTPException(status_code=404, detail="Not found")`, không `return HTTPException(status_code=404, detail="Not found")`. Mặc định FastAPI trả chi tiết của ngoại lệ HTTP dưới khóa `detail`; muốn cấu trúc chung cần đăng ký handler. Handler có thể nhận lớp `StarletteHTTPException` để bao phủ cả ngoại lệ HTTP do Starlette phát sinh. Xem [xử lý lỗi trong FastAPI](https://fastapi.tiangolo.com/tutorial/handling-errors/).

`response_model` là hợp đồng đầu ra: ngoài mô tả tài liệu, FastAPI còn kiểm tra và lọc dữ liệu phản hồi. Nếu mã máy chủ tạo đầu ra sai kiểu bắt buộc, đó là lỗi máy chủ, không phải một lỗi 422 của người gọi. Khi trả trực tiếp một đối tượng `Response`, ứng dụng tự chịu trách nhiệm dữ liệu đã được mã hóa đúng; không mặc định nó sẽ qua cùng bước kiểm tra model. Xem [response model của FastAPI](https://fastapi.tiangolo.com/tutorial/response-model/).

## 7. Sản phẩm mẫu: API lấy thông tin sản phẩm từ upstream

**Bối cảnh và dữ kiện đầu vào:** Một cửa hàng cần API trung gian đọc danh mục, không chuyển nguyên lỗi nội bộ của catalog cho người gọi. Người dùng gửi `GET /products/1`; catalog trả `{"id": 1, "name": "Bàn phím"}` trong giới hạn chờ đã cấu hình. Các ID `2`, `3`, `4`, `5` dưới đây chỉ là dữ kiện giả lập phục vụ các nhánh lỗi, không phải quy ước nghiệp vụ cho ID thật.

**Đầu ra cần nghiệm thu:** Khi catalog trả dữ liệu hợp lệ, API trả 200 cùng JSON sản phẩm và hai header `X-Request-ID`, `X-Process-Time`. Khi ID đầu vào không hợp lệ, trả 422 mà không cần gọi catalog; khi payload hỏng, sai ID hoặc timeout, trả lỗi đã chuẩn hóa theo bảng dưới. Mã `app.py` và bộ `test_app.py` ở mục 8 tạo thành sản phẩm mẫu để kiểm chứng vòng đời từ startup, tiếp nhận yêu cầu, gọi upstream đến shutdown.

| Dữ kiện của một yêu cầu độc lập | Kết quả API mong đợi | Lý do |
|---|---|---|
| `/products/1`, upstream trả 200 và sản phẩm ID 1 hợp lệ | 200, `{"id": 1, "name": "Bàn phím"}` | Đúng hợp đồng và đúng tài nguyên |
| `/products/0` hoặc `/products/no-number` | 422, `error.code = "INVALID_REQUEST"` | Vi phạm ràng buộc path |
| `/products/99`, upstream trả 404 | 404, `error.code = "HTTP_404"` | Không tìm thấy sản phẩm |
| `/products/2`, upstream trả 200 với `id="wrong"` | 502, `error.code = "HTTP_502"` | JSON không đạt model sản phẩm |
| `/products/3`, transport ném `ReadTimeout` | 504, `error.code = "HTTP_504"` | Chờ upstream quá hạn |
| `/products/4`, upstream trả 200 với `id=7`, tên hợp lệ | 502, `error.code = "HTTP_502"` | Payload đúng kiểu nhưng sai tài nguyên |
| `/products/5`, transport ném `ConnectError` | 503, `error.code = "HTTP_503"` | Không kết nối được tới phụ thuộc |

Bộ test cơ sở ở mục 8 bao phủ năm dòng đầu; Bài thực hành 2–3 bổ sung hai dòng biên cuối. Không dùng các ID này để phân nhánh trong mã nghiệp vụ của endpoint.

Đây là một ứng dụng hoàn chỉnh, lưu riêng thành `app.py` khi thực hành. Nó không dùng CSDL và không thực hiện tác vụ nền. Mặc định upstream ở `http://127.0.0.1:9001`; có thể cấu hình bằng `CATALOG_BASE_URL`. Upstream cần cung cấp `GET /products/{id}` với JSON gồm `id` nguyên dương và `name` không rỗng. Nếu chưa có upstream, phần kiểm thử sau dùng transport giả lập, không cần mạng.

```python
import os
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, HTTPException, Path, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException


class Product(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    base_url = os.getenv("CATALOG_BASE_URL", "http://127.0.0.1:9001")
    async with httpx.AsyncClient(base_url=base_url, timeout=3.0) as client:
        app.state.catalog_client = client
        try:
            yield
        finally:
            del app.state.catalog_client


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def add_request_context(request: Request, call_next):
    request.state.request_id = uuid4().hex
    started = perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Process-Time"] = f"{perf_counter() - started:.6f}"
    return response


def error_body(request: Request, code: str, details):
    return {
        "error": {
            "code": code,
            "details": details,
            "request_id": getattr(request.state, "request_id", None),
        }
    }


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content=jsonable_encoder(
            error_body(request, f"HTTP_{exc.status_code}", exc.detail)
        ),
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    fields = [
        {"location": list(error["loc"]), "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=error_body(request, "INVALID_REQUEST", fields),
    )


async def get_catalog_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.catalog_client


CatalogClient = Annotated[httpx.AsyncClient, Depends(get_catalog_client)]


@app.get("/products/{product_id}", response_model=Product)
async def read_product(
    product_id: Annotated[int, Path(gt=0)],
    client: CatalogClient,
):
    try:
        response = await client.get(f"/products/{product_id}")
    except httpx.TimeoutException as exc:
        raise HTTPException(504, detail="Catalog timed out") from exc
    except httpx.RequestError as exc:
        raise HTTPException(503, detail="Catalog unavailable") from exc

    if response.status_code == 404:
        raise HTTPException(404, detail="Product not found")
    if response.status_code != 200:
        raise HTTPException(502, detail="Unexpected catalog response")

    try:
        product = Product.model_validate(response.json())
    except (ValidationError, ValueError) as exc:
        raise HTTPException(502, detail="Invalid catalog payload") from exc
    if product.id != product_id:
        raise HTTPException(502, detail="Catalog returned another product")
    return product
```

**Phân tích lựa chọn thiết kế:**

1. **Lifespan sở hữu client, dependency cấp tham chiếu:** Pool được tái sử dụng trong một instance và có chỗ đóng rõ ràng; override được phần cấp client mà không buộc endpoint biết transport thật hay giả.
2. **Endpoint async đi cùng HTTPX async có timeout:** `await client.get` nhường quyền khi chờ I/O; timeout tránh giữ yêu cầu vô hạn, nhưng không được hiểu nhầm là hạn chót tổng của cả nghiệp vụ.
3. **Kiểm tra cả schema lẫn danh tính sản phẩm:** `Product.model_validate` chặn payload sai cấu trúc; kiểm tra `product.id != product_id` chặn trường hợp upstream trả một sản phẩm hợp lệ nhưng không phải sản phẩm được hỏi.
4. **Tách lỗi dự kiến khỏi lỗi lập trình:** Handler giữ hợp đồng `error` và request ID cho các nhánh đã kiểm soát, trong khi lỗi ngoài dự kiến vẫn là lỗi máy chủ. Không biến mọi thất bại thành 200 hoặc phản chiếu stack trace cho người gọi.

**Nhánh ngoại lệ đầu-cuối:** Với `/products/3`, transport ném `ReadTimeout`; endpoint đổi thành `HTTPException(504)`, handler tạo `error.code = "HTTP_504"` và middleware thêm header request ID khớp với body. Không có `Product` được trả ra, client dùng chung không bị đóng sau riêng yêu cầu lỗi này và vẫn được lifespan đóng khi ứng dụng shutdown. Với `/products/4`, kiểm tra ID sau validation phải từ chối payload ID 7 dù upstream trả 200.

Luồng chính của ví dụ:

1. Lifespan tạo client; dependency chỉ lấy tham chiếu đến client đó.
2. Middleware tạo ngữ cảnh trước khi endpoint chạy.
3. Path parameter được kiểm tra; giá trị âm hoặc không phải số nguyên bị từ chối.
4. Endpoint `await` HTTP client có timeout; không chặn event loop bằng client đồng bộ.
5. Lỗi mạng, timeout, không tìm thấy và payload upstream hỏng được phân biệt.
6. Handler chuẩn hóa lỗi HTTP/validation; middleware thêm header cho các phản hồi này.
7. Khi ứng dụng shutdown có kiểm soát, context manager đóng client.

Các chuỗi lỗi gửi về được chọn sẵn, không chứa URL có bí mật, token hay stack trace. Handler validation chỉ trả vị trí và loại lỗi, không phản chiếu nguyên dữ liệu đầu vào. `headers=exc.headers` giữ lại những header có ý nghĩa giao thức khi một dependency khác raise lỗi HTTP.

Ứng dụng cố ý **không bắt mọi `Exception` để đổi thành 400 hoặc 200**. Lỗi ngoài dự kiến vẫn cần phản hồi 500 an toàn và log phía máy chủ. Nếu thêm handler cho lỗi 500 để chuẩn hóa JSON, phải kiểm tra riêng tương tác với middleware ngoài, debug mode và phản hồi đã bắt đầu gửi; ví dụ này không hứa gắn request ID header cho mọi lỗi chưa xử lý.

Đối với OpenAPI, đăng ký exception handler không tự mô tả đầy đủ hợp đồng lỗi tùy chỉnh của từng route. Khi phát hành API, cần bổ sung `responses`/model lỗi vào khai báo route và kiểm thử tài liệu phản ánh đúng cấu trúc `error`.

## 8. Kiểm thử ranh giới thay vì chỉ đường thành công

Dùng `TestClient` làm context manager để kích hoạt startup và shutdown. Tạo client mà không vào khối `with` không phải cách bảo đảm lifespan đã chạy. Xem [kiểm thử lifespan](https://fastapi.tiangolo.com/advanced/testing-lifespan/).

`app.dependency_overrides` ánh xạ **hàm gốc** sang **hàm thay thế**, không ánh xạ theo tên chuỗi. Phải hoàn trả override sau test để không làm test sau dùng nhầm phụ thuộc giả. Xem [kiểm thử bằng dependency override](https://fastapi.tiangolo.com/advanced/testing-dependencies/).

Ví dụ `test_app.py` dưới đây kiểm tra ứng dụng tích hợp ở phần trước. Mỗi client HTTPX giả lập được quản lý bằng dependency có `yield`. [MockTransport của HTTPX](https://www.python-httpx.org/advanced/transports/#mock-transports) trả dữ liệu ngay trong tiến trình; không gửi yêu cầu đến catalog thật.

```python
import httpx
import pytest
from fastapi.testclient import TestClient

from app import app, get_catalog_client


@pytest.fixture
def api_client():
    async def override_catalog_client():
        def respond(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/products/1":
                return httpx.Response(200, json={"id": 1, "name": "Bàn phím"})
            if request.url.path == "/products/2":
                return httpx.Response(200, json={"id": "wrong", "name": "X"})
            if request.url.path == "/products/3":
                raise httpx.ReadTimeout("simulated timeout", request=request)
            return httpx.Response(404, json={"detail": "not found"})

        transport = httpx.MockTransport(respond)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://catalog.test"
        ) as client:
            yield client

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_catalog_client] = override_catalog_client
    try:
        with TestClient(app) as client:
            assert not app.state.catalog_client.is_closed
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_success(api_client):
    response = api_client.get("/products/1")
    assert response.status_code == 200
    assert response.json() == {"id": 1, "name": "Bàn phím"}
    assert response.headers["x-request-id"]
    assert float(response.headers["x-process-time"]) >= 0


@pytest.mark.parametrize(
    ("path", "expected_status", "expected_code"),
    [
        ("/products/99", 404, "HTTP_404"),
        ("/products/no-number", 422, "INVALID_REQUEST"),
        ("/products/0", 422, "INVALID_REQUEST"),
        ("/products/2", 502, "HTTP_502"),
        ("/products/3", 504, "HTTP_504"),
    ],
)
def test_expected_errors(api_client, path, expected_status, expected_code):
    response = api_client.get(path)
    assert response.status_code == expected_status
    error = response.json()["error"]
    assert error["code"] == expected_code
    assert error["request_id"] == response.headers["x-request-id"]


def test_lifespan_closes_shared_client():
    with TestClient(app):
        shared_client = app.state.catalog_client
        assert not shared_client.is_closed
    assert shared_client.is_closed
```

Trong môi trường thực hành có đủ FastAPI, Pydantic 2, HTTPX, pytest và máy chủ ASGI tương thích, có thể chạy `pytest -q`; chạy ứng dụng phát triển bằng `uvicorn app:app --reload`. `--reload` phục vụ phát triển, không phải cấu hình triển khai production. Ví dụ cần thêm dependency `uvicorn` nếu môi trường chưa có.

Lưu ý override trên thay dependency lấy client, **không bỏ qua lifespan gốc**. Trong ví dụ này, lifespan chỉ tạo và đóng client nên test vẫn không gọi mạng. Nếu startup thực tế còn kết nối CSDL hoặc tải dữ liệu từ xa, hãy dùng application factory/cấu hình kiểm thử để thay cả tài nguyên khởi động; override endpoint dependency không tự chặn những tác động đó.

TestClient mặc định có thể raise lại lỗi ứng dụng ngoài dự kiến để test thất bại rõ ràng. Khi cần kiểm tra chính phản hồi 500, dùng `TestClient(app, raise_server_exceptions=False)` trong test riêng, rồi xác nhận nội dung không lộ chi tiết nội bộ. Không tắt cơ chế raise toàn bộ suite chỉ để các lỗi lập trình không làm test đỏ. Tùy chọn này được mô tả trong [TestClient của Starlette](https://starlette.dev/testclient/).

## 9. Những ranh giới cần giữ khi mở rộng ứng dụng

### Tác vụ nền không mượn tài nguyên đã hết vòng đời

`BackgroundTasks` thích hợp cho công việc nhỏ chạy trong tiến trình sau phản hồi. Nó không phải hàng đợi bền vững hay bảo đảm công việc sẽ sống qua restart. Với công việc nặng, cần retry đáng tin cậy hoặc chạy độc lập, cân nhắc worker/hàng đợi riêng. Xem [background tasks trong FastAPI](https://fastapi.tiangolo.com/tutorial/background-tasks/).

Truyền ID hoặc dữ liệu cần thiết vào tác vụ, rồi để tác vụ tự mở đơn vị công việc của nó. Đừng truyền session request hoặc đối tượng ORM còn phụ thuộc lazy loading vào một tác vụ có thể chạy sau khi tài nguyên đã bị đóng. Lỗi xảy ra sau khi phản hồi đã gửi không thể biến 200 trước đó thành một lỗi khác; cần log, trạng thái công việc và cơ chế theo dõi riêng.

### Phân biệt thu hồi tài nguyên với xác nhận nghiệp vụ

Cleanup đóng tài nguyên; commit xác nhận dữ liệu; handler chọn phản hồi; middleware quan sát luồng HTTP. Gộp cả bốn vào một `finally` làm người đọc khó biết thao tác đã được xác nhận hay chưa. Đặt ranh giới giao dịch ở nơi có thể xử lý thất bại trước khi phản hồi thành công.

### Giữ giới hạn rõ ràng khi phát hành

Với dịch vụ thật, cần cấu hình timeout theo từng phụ thuộc, giới hạn pool, số worker và shutdown có kiểm soát. Timeout của client không nhất thiết là hạn chót tổng cho toàn bộ nghiệp vụ. Retry phải xét tính lặp an toàn: một timeout khi ghi dữ liệu không chứng minh upstream chưa ghi thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Viết `Depends(get_page())`, hàm chạy ngay khi import | Đã truyền kết quả thay vì callable; request không còn kích hoạt đúng cơ chế cấp giá trị | Dùng `Depends(get_page)` và truyền tham số HTTP qua chữ ký dependency |
| Đổi endpoint thành `async def` nhưng vẫn gọi `requests.get()` hoặc `time.sleep()` | Thao tác đồng bộ chạy ngay trên event loop, làm các yêu cầu khác phải chờ | Dùng client async cùng `await`; nếu chỉ có I/O đồng bộ, giữ đơn vị công việc trong endpoint `def` hoặc offload có kiểm soát |
| Cất một session giao dịch vào `app.state` để mọi request cùng dùng | Nhầm tài nguyên dùng chung với trạng thái của từng đơn vị công việc; request có thể ảnh hưởng giao dịch của nhau | Chỉ chia sẻ engine/session factory; cấp session riêng bằng dependency có `yield` |
| Dùng `scope="function"` cho tài nguyên mà `StreamingResponse` còn đọc | Cleanup chạy trước khi gửi stream; việc đọc tài nguyên đã đóng có thể lỗi giữa chừng | Giữ scope request cho tài nguyên cần trong stream, hoặc tách tài nguyên kiểm tra sớm khỏi tài nguyên phát stream |
| Commit CSDL trong cleanup request-scoped rồi mới xử lý lỗi | Phản hồi thành công có thể đã được gửi khi commit thất bại | Hoàn tất giao dịch trong lớp dịch vụ trước khi endpoint trả thành công; dùng cleanup để đóng/thu hồi |
| `return HTTPException(status_code=404, detail="Not found")` thay vì raise | Đối tượng ngoại lệ bị coi như giá trị trả về; có thể thành phản hồi thành công hoặc lỗi kiểm tra đầu ra | Dùng `raise HTTPException(status_code=404, detail="Not found")` để đi qua handler HTTP |
| Bắt mọi ngoại lệ thành 400, hoặc chuyển `exc.errors()` nguyên vẹn cho client | Che lỗi máy chủ và có thể phản chiếu dữ liệu đầu vào nhạy cảm | Chỉ ánh xạ lỗi đã hiểu; giữ lỗi lập trình là 500, lọc thông tin validation như mẫu và ghi log an toàn phía máy chủ |
| Test dùng client ngoài khối `with`, hoặc không hoàn trả `dependency_overrides` | Lifespan có thể chưa chạy; test sau dùng nhầm tài nguyên giả và cho kết quả phụ thuộc thứ tự | Dùng `with TestClient(app)`; lưu override cũ và khôi phục trong `finally`, đồng thời kiểm tra tài nguyên đã đóng |

## Bài thực hành

Bốn bài sau độc lập. Bài 1–3 có thể dùng `app.py`, fixture `api_client` và `respond` của sản phẩm mẫu; mỗi bài bắt đầu từ bộ test cơ sở, không cần hoàn thành bài trước. Bài 4 dùng ứng dụng nhỏ riêng để cô lập vòng đời dependency, không cần catalog thật.

1. **Cơ bản, kiểm tra ranh giới router:** Không khai báo route `/missing`. Gửi `GET /missing` qua fixture và xác nhận 404, cấu trúc `error`, request ID trong body/header. Nêu vì sao phải đăng ký handler cho `StarletteHTTPException` thay vì chỉ nghĩ đến ngoại lệ do endpoint tự raise.
2. **Kiểm tra biên đúng schema nhưng sai tài nguyên:** Thêm nhánh `respond` cho `/products/4`, trả 200 với `{"id": 7, "name": "Chuột"}`. Viết test gọi `/products/4`; đầu ra phải xác nhận status, `error.code` và `error.request_id` khớp header. Giải thích vì sao validation model riêng nó chưa đủ.
3. **Phân biệt hai lỗi I/O:** Cho `/products/5` ném `httpx.ConnectError("simulated connection failure", request=request)`; giữ `/products/3` ném `ReadTimeout` như mẫu. Viết một test tham số hóa hai URL, kiểm tra status/mã lỗi khác nhau và không phản chiếu chuỗi lỗi giả lập trong body.
4. **Tổng hợp vòng đời dependency:** Tạo ứng dụng riêng có `GET /probe` với query `fail: bool = False`. Dependency async có `yield` ghi `open` trước yield và `close` trong `finally`; endpoint ghi `endpoint`, trả `{"ok": True}` nếu `fail=False`, raise `HTTPException(409, detail="Conflict")` nếu `fail=True`. Viết test cho cả hai đầu vào, mỗi lần dùng danh sách sự kiện mới. Đầu ra cần kiểm tra status 200/409 tương ứng và thứ tự cuối cùng `["open", "endpoint", "close"]` ở cả hai nhánh.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho Bài 1–4</summary>

**Bài 1.** Router tạo lỗi không tìm thấy trước khi có endpoint sản phẩm nào được gọi:

```python
def test_missing_route(api_client):
    response = api_client.get("/missing")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "HTTP_404"
    assert error["request_id"]
    assert error["request_id"] == response.headers["x-request-id"]
```

Handler đăng ký với lớp `StarletteHTTPException` xử lý được lỗi HTTP từ router và lớp ngoại lệ HTTP của FastAPI. Nếu chỉ giữ định dạng cho các lỗi do chính endpoint tạo, người gọi có thể nhận hai cấu trúc 404 khác nhau cho cùng một API.

**Bài 2.** Thêm nhánh này trong `respond`, trước nhánh trả 404 mặc định:

```python
if request.url.path == "/products/4":
    return httpx.Response(200, json={"id": 7, "name": "Chuột"})
```

Sau đó thêm test:

```python
def test_wrong_product_id(api_client):
    response = api_client.get("/products/4")
    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "HTTP_502"
    assert error["request_id"] == response.headers["x-request-id"]
```

Model chỉ xác nhận ID nguyên dương và tên không rỗng; ID 7 vẫn đạt. So sánh với `product_id=4` mới phát hiện upstream trả sai tài nguyên, do đó cần nhánh 502 riêng.

**Bài 3.** Thêm nhánh transport sau vào `respond` trước trả 404 mặc định:

```python
if request.url.path == "/products/5":
    raise httpx.ConnectError("simulated connection failure", request=request)
```

Test tham số hóa:

```python
@pytest.mark.parametrize(
    ("path", "status", "code"),
    [
        ("/products/3", 504, "HTTP_504"),
        ("/products/5", 503, "HTTP_503"),
    ],
)
def test_io_error_contract(api_client, path, status, code):
    response = api_client.get(path)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert "simulated" not in response.text
```

Timeout là một nhánh con trong nhóm lỗi request của HTTPX nên cần bắt `TimeoutException` trước `RequestError`. Theo hợp đồng của mẫu, quá hạn chờ là 504 còn lỗi kết nối là 503; chuỗi nội bộ không đi vào `detail` trả về.

**Bài 4.** Một test độc lập có thể đặt cạnh các test khác trong môi trường đã cài cùng bộ thư viện:

```python
from collections.abc import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException


@pytest.mark.parametrize("fail", [False, True])
def test_probe_cleanup(fail):
    events = []
    probe_app = FastAPI()

    async def probe_resource() -> AsyncIterator[None]:
        events.append("open")
        try:
            yield
        finally:
            events.append("close")

    @probe_app.get("/probe", dependencies=[Depends(probe_resource)])
    async def probe_endpoint(fail: bool = False):
        events.append("endpoint")
        if fail:
            raise HTTPException(409, detail="Conflict")
        return {"ok": True}

    with TestClient(probe_app) as client:
        response = client.get("/probe", params={"fail": str(fail).lower()})
        assert response.status_code == (409 if fail else 200)
        if not fail:
            assert response.json() == {"ok": True}
        assert events == ["open", "endpoint", "close"]
```

Đoạn này dùng `pytest` và `TestClient` đã import ở đầu `test_app.py`. `finally` bảo đảm thu hồi ở cả đường thành công lẫn ngoại lệ; không có `except` nuốt lỗi 409. Với TestClient, lời gọi request đã hoàn tất trước khi kiểm tra danh sách, nên test này kiểm chứng cleanup, không đo thời điểm gửi từng phần của một stream. Nếu đổi sang `scope="function"` trên phiên bản hỗ trợ, phải kiểm tra thêm một kịch bản streaming riêng trước khi kết luận scope nào phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. Cache mặc định của `Depends` có làm một session được dùng chung cho mọi request hoặc mọi worker không? Vì sao?
2. Khi nào nên chọn `app.state`, khi nào chọn `request.state`? Nếu triển khai bốn worker thì tài nguyên trong `app.state` có phải một bản chung không?
3. Tại sao đổi client HTTPX async sang lời gọi I/O đồng bộ bên trong cùng endpoint `async def` có thể làm giảm khả năng phục vụ đồng thời?
4. Với dependency có `yield`, vì sao `scope="function"` phù hợp với một bước kiểm tra sớm nhưng có thể sai với `StreamingResponse`?
5. Vì sao middleware không nên mặc định `raise HTTPException` để từ chối request? Header thời gian quanh `call_next` có đo chắc chắn thời gian client nhận đủ stream không?
6. Điều gì xảy ra nếu chuyển commit CSDL sang cleanup request-scoped rồi cleanup thất bại sau khi đã gửi phản hồi?
7. `response_model` phát hiện dữ liệu đầu ra do mã máy chủ tạo bị sai thì đó có phải lỗi 422 của người gọi không? Khi nào mẫu lại chủ động dùng 502?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án cho Câu 1–7</summary>

1. **Không.** Cache tái sử dụng kết quả của dependency trong cùng yêu cầu và cùng ngữ cảnh giải dependency. Nó không tạo singleton giữa request hay process; session vẫn phải được tạo với phạm vi đơn vị công việc phù hợp.
2. **`app.state` dành cho tài nguyên dùng chung trong một instance; `request.state` dành cho ngữ cảnh của một yêu cầu.** Bốn worker có tài nguyên riêng theo vòng đời của từng worker, vì vậy phải cộng ngân sách kết nối; dữ liệu cần chia sẻ bền vững phải đặt ở hệ thống lưu trữ/phối hợp thích hợp.
3. **Hàm async không tự chuyển lời gọi đồng bộ sang thread pool.** I/O chặn giữ event loop đến khi xong, trong khi HTTPX async cùng `await` có thể nhường quyền lúc chờ. Endpoint `def` hoặc offload có chủ đích là lựa chọn khi thư viện I/O không có API async; thread pool cũng có giới hạn.
4. **Scope function thu hồi trước khi gửi phản hồi; scope request giữ qua quá trình gửi.** Tài nguyên chỉ dùng để kiểm tra quyền có thể được trả sớm; tài nguyên đang được stream đọc phải còn sống. Cần xét nhu cầu của bên sử dụng chứ không chọn scope chỉ theo mong muốn đóng sớm.
5. **Middleware nằm ở vị trí khác trong stack xử lý ngoại lệ so với endpoint.** Khi chủ động từ chối, trả `Response` phù hợp thay vì trông chờ handler HTTP bên trong bắt lỗi. Thời gian quanh `call_next` không bảo đảm bao gồm việc phát hết stream hay thời gian truyền tới client.
6. **Client có thể đã nhận thành công nhưng giao dịch chưa được xác nhận.** Sau khi gửi response, ứng dụng không đổi được kết quả đó; commit phải hoàn tất trong ranh giới nghiệp vụ trước phản hồi thành công. Cleanup chỉ lo thu hồi tài nguyên và thất bại muộn phải được ghi nhận, không được che bằng 200.
7. **Không, đó là lỗi phía máy chủ, thường là 500.** Người gọi không tạo ra dữ liệu đầu ra sai của ứng dụng. Mẫu chủ động kiểm tra payload nhận từ catalog và trả 502 khi upstream cung cấp dữ liệu hỏng hoặc sai sản phẩm, vì API đang đóng vai trò gateway; không đổi mọi lỗi model thành 422.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận bộ phiên bản đã khóa hỗ trợ API đang dùng; riêng `scope="function"` đáp ứng mốc hỗ trợ nêu trong bài.
- [ ] Mỗi tài nguyên có chủ sở hữu rõ: lifespan cho client/pool, dependency cho session theo đơn vị công việc, request state cho request ID.
- [ ] Không có session giao dịch hoặc danh tính người dùng dùng chung giữa request; ngân sách pool đã tính theo worker và replica.
- [ ] Mọi endpoint `async def` đã được rà lời gọi I/O chặn; thao tác đồng bộ có ranh giới thread hoặc endpoint `def` phù hợp.
- [ ] Các lời gọi catalog có timeout và nhánh xử lý timeout, lỗi kết nối, status bất thường, payload sai và ID không khớp.
- [ ] Dependency có `yield` thu hồi bằng context manager hoặc `finally`; tài nguyên phục vụ stream không bị đóng trước khi stream dùng xong.
- [ ] Giao dịch ghi dữ liệu được xác nhận trước khi trả thành công; tác vụ nền không mượn session request đã hết vòng đời.
- [ ] Hợp đồng lỗi phân biệt 422/404/502/503/504; không trả token, nguyên body nhạy cảm hoặc stack trace, và giữ header giao thức cần thiết.
- [ ] Middleware không ghi log toàn bộ body mặc định; request ID trong body/header khớp ở các nhánh lỗi đã kiểm soát, không hứa phủ mọi 500 chưa kiểm thử.
- [ ] Bộ test dùng context manager kích hoạt lifespan, kiểm tra đóng client và hoàn trả override; có các ca validation, lỗi catalog và URL không có route.
- [ ] Khai báo OpenAPI mô tả hợp đồng lỗi tùy chỉnh khi phát hành; kiểm tra riêng phản hồi 500 và CORS nếu API yêu cầu header trên mọi lỗi.
- [ ] Cấu hình triển khai không dùng `--reload`; giới hạn pool, worker, timeout và shutdown phù hợp với tài nguyên thực tế.

## Tổng kết

Một thiết kế FastAPI dễ vận hành không nhất thiết có nhiều lớp. Nó cần các ranh giới có thể giải thích được: lifespan sở hữu tài nguyên dùng chung, dependency cấp tài nguyên đúng phạm vi, endpoint chọn đúng mô hình I/O, middleware xử lý mối quan tâm xuyên suốt và lỗi trả về giữ đúng hợp đồng với người gọi.

## Tài liệu tham khảo

- [FastAPI — Dependencies with yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/): Tra cách cấp và thu hồi tài nguyên, xử lý ngoại lệ ở dependency và những lưu ý về vòng đời.
- [FastAPI — Advanced Dependencies](https://fastapi.tiangolo.com/advanced/advanced-dependencies/): Đối chiếu phiên bản, scope và trường hợp tài nguyên còn được dùng trong streaming.
- [FastAPI — Lifespan Events](https://fastapi.tiangolo.com/advanced/lifespan/): Tra giao diện lifespan context manager và quan hệ với các event handler cũ.
- [FastAPI — Concurrency and async/await](https://fastapi.tiangolo.com/async/): Đối chiếu cách thực thi `def`, `async def` và việc gọi hàm tiện ích trực tiếp.
- [Starlette — Exceptions](https://starlette.dev/exceptions/): Tra vị trí middleware xử lý lỗi, ngoại lệ HTTP dự kiến và giới hạn khi response đã gửi.
- [HTTPX — Transports](https://www.python-httpx.org/advanced/transports/#mock-transports): Tra `MockTransport` để kiểm thử API phụ thuộc HTTP mà không gọi mạng thật.
