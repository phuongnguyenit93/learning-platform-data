# Đóng connection pool, client và worker khi ứng dụng dừng

> **Trọng tâm bài học:** Thiết kế đường dừng để worker kết thúc trước khi client và connection pool mà nó đang dùng bị đóng. **Nguyên tắc cốt lõi:** Dừng nhận việc, phân loại công việc còn lại và chờ xác nhận worker đã dừng là các bước riêng; một lời gọi `close()` hoặc `cancel()` không thay thế được toàn bộ quy trình.

## Mục tiêu học tập

- Phân biệt dừng nhận việc, drain, xác nhận worker kết thúc và giải phóng tài nguyên.
- Lập bảng chủ sở hữu và xác định thứ tự đóng từ quan hệ phụ thuộc giữa worker, client và pool.
- Áp dụng `AsyncExitStack` và `TaskGroup` để dọn dẹp cả khi khởi động dở dang hoặc worker lỗi.
- Phân loại công việc thành công, thất bại, bị hủy và còn chờ khi hết hạn drain.
- Kiểm chứng các bất biến shutdown bằng tài nguyên giả và một ngân sách thời gian hữu hạn.

Một ứng dụng Python chưa thực sự dừng an toàn chỉ vì hàm phục vụ yêu cầu đã trả về. Worker có thể vẫn đang dùng kết nối cơ sở dữ liệu, một tác vụ còn giữ response dạng stream, hoặc một thread vẫn chờ công việc. Nếu đóng tài nguyên quá sớm, công việc đang chạy thất bại giữa chừng. Nếu không đóng, quá trình triển khai có thể bị treo, kết nối còn bị giữ và lỗi chỉ xuất hiện ở lần khởi động tiếp theo.

Trong phát triển ứng dụng Python, từ công cụ dòng lệnh đến dịch vụ web WSGI hoặc ASGI, cần thiết kế đường dừng cùng với đường khởi động. Bài này tập trung vào ba nhóm tài nguyên thường sống lâu hơn một yêu cầu: connection pool, client dùng chung và worker nền. Mục tiêu là xác định ai sở hữu chúng, dừng theo đúng quan hệ phụ thuộc, chờ công việc có giới hạn và biết điều gì còn chưa hoàn tất.

Các ví dụ học tập dưới đây chỉ mô phỏng trong bộ nhớ. Không có địa chỉ dịch vụ, thông tin đăng nhập, kết nối cơ sở dữ liệu, máy chủ nghe cổng hay tiến trình con. Ví dụ bất đồng bộ dùng các API có từ Python 3.11, gồm `asyncio.TaskGroup` và `asyncio.timeout`; phần đối chiếu thư viện nêu riêng API SQLAlchemy 2.0 và HTTPX. Không coi đoạn minh họa là cấu hình triển khai cho mọi máy chủ.

## 1. Phân biệt dừng nhận việc, hoàn tất công việc và đóng tài nguyên

Ba việc này liên quan nhưng không thay thế nhau:

- **Dừng nhận việc mới:** không đưa thêm request hoặc job vào phạm vi đang được đóng.
- **Drain:** chờ các công việc đã nhận đi đến điểm kết thúc theo chính sách đã chọn.
- **Giải phóng tài nguyên:** trả connection đang mượn, đóng client, đóng pool và kết thúc worker thuộc ứng dụng.

Ví dụ, một worker nhận công việc từ hàng đợi, gọi dịch vụ khác qua HTTP client, rồi lưu kết quả qua connection pool. Nếu gọi `client.close()` trước khi worker kết thúc, worker vẫn có thể cố dùng client đã đóng. Nếu chỉ dừng worker nhưng không trả connection mượn, pool chưa được giải phóng đúng cách. Nếu chỉ đặt cờ `stopping=True` nhưng producer vẫn thêm việc, drain có thể không bao giờ xong.

Một đường dừng có thể biểu diễn như sau:

```mermaid
flowchart TD
    A["RUNNING: đang phục vụ"] -->|Yêu cầu dừng một lần| B["QUIESCING: dừng nguồn phát sinh và khóa nhận việc"]
    B --> C["DRAINING: chờ công việc đã nhận"]
    C -->|Đã kết toán| E["JOINING: xác nhận worker kết thúc"]
    C -->|Hết hạn| D["CANCELLING: yêu cầu hủy và ghi việc chưa hoàn tất"]
    D --> E
    E -->|Không còn worker dùng tài nguyên| F["CLOSING: đóng client và pool theo phụ thuộc"]
    F --> G["STOPPED: báo kết quả sạch hoặc có lỗi"]
```

Đây là mô hình thiết kế, không phải thứ tự hook cố định của một framework. Một máy chủ có thể tự drain request trước khi gọi hook shutdown của ứng dụng. Một consumer độc lập lại phải tự dừng nhận job. Khi tích hợp, phải làm rõ phần nào do máy chủ quản lý và phần nào do ứng dụng quản lý để không dừng lặp hoặc bỏ sót.

### Những điều phải đúng sau khi dừng

Một lời báo “đã dừng” cần dựa trên các điều kiện quan sát được:

1. Không còn đường nhận việc nào có thể chạm đến tài nguyên đang đóng.
2. Mỗi công việc đã nhận có kết quả: hoàn tất, thất bại, bị hủy hoặc chờ xử lý lại.
3. Không còn worker do ứng dụng sở hữu đang dùng client hay connection.
4. Các tài nguyên được mở thành công đều đã được thử đóng.
5. Lỗi trong quá trình dừng được ghi nhận, không bị biến thành thông báo thành công.

Điều kiện 2 không nhất thiết có nghĩa mọi công việc đều thành công. Một lần dừng có kiểm soát vẫn có thể còn công việc cần xử lý lại. Điều quan trọng là không đánh đồng “không còn chạy” với “đã thực hiện xong nghiệp vụ”.

## 2. Lập bảng sở hữu và đồ thị phụ thuộc

Trước khi viết `finally`, hãy trả lời hai câu hỏi cho từng tài nguyên: **ai tạo nó** và **ai có quyền đóng nó**. Một đối tượng được truyền vào hàm để sử dụng không mặc nhiên trở thành tài sản của hàm đó.

| Tài nguyên | Phạm vi thường phù hợp | Chủ sở hữu đóng | Thời điểm phải còn sống |
|---|---|---|---|
| Engine hoặc connection pool | Vòng đời ứng dụng trong một process, với ràng buộc event loop nếu có | Thành phần khởi tạo ứng dụng | Khi còn request hoặc worker cần mượn connection |
| Connection, transaction, session làm việc | Một đơn vị công việc | Context của request hoặc job đã mở nó | Đến khi commit/rollback và trả tài nguyên xong |
| HTTP client dùng chung | Vòng đời ứng dụng hoặc một phạm vi tác vụ rõ ràng | Thành phần tạo client | Khi còn request ra ngoài hoặc response chưa đóng |
| Nhóm task nền | Vòng đời ứng dụng hoặc nhóm công việc | Supervisor hoặc context tạo task | Đến khi task đã kết thúc và lỗi đã được thu nhận |
| Worker thread hoặc executor riêng | Phạm vi ứng dụng hoặc phép tính hữu hạn | Thành phần tạo thread/executor | Đến khi đã báo dừng và xác nhận công việc kết thúc |
| Process worker của máy chủ web | Do máy chủ quản lý | Máy chủ hoặc bộ giám sát của nó | Theo giao thức dừng của máy chủ |

Không dùng bảng này để ép mọi thư viện có cùng hợp đồng. Ví dụ, một client có thể sở hữu transport hoặc chỉ mượn transport bên ngoài. Phải đọc cách đóng của đúng thư viện và phiên bản đang dùng.

### Đóng ngược quan hệ sử dụng

Giả sử có các cạnh phụ thuộc:

```text
request handler ──> HTTP client
       └──────────> connection pool
job worker ───────> HTTP client
       └──────────> connection pool
scheduler ────────> job worker / hàng đợi
```

Cạnh `A -> B` có nghĩa A cần B còn hoạt động. Đường dừng phải làm A ngừng dùng B trước khi đóng B:

1. Ngừng scheduler và các producer.
2. Ngừng nhận request/job mới trong phạm vi đang dừng.
3. Drain request và job đang chạy.
4. Yêu cầu dừng, rồi chờ các worker còn lại kết thúc.
5. Đóng các handle ngắn hạn còn thuộc công việc, sau đó client và pool dùng chung.
6. Hoàn tất ghi nhận kết quả dừng.

Nếu HTTP client và pool độc lập, không có quy tắc bắt buộc “HTTP luôn đóng trước database”. Thứ tự giữa chúng có thể tùy ý khi không còn người dùng. Nếu thao tác đóng client cần ghi trạng thái vào database, đó lại là một cạnh phụ thuộc và database phải còn mở đến sau thao tác đó.

Không nhất thiết mọi ứng dụng đều khởi tạo theo một danh sách tuyến tính. Tuy nhiên, nếu khởi tạo theo thứ tự phụ thuộc thì đóng ngược thứ tự thường cho một cấu trúc dễ kiểm tra. Các tài nguyên độc lập có thể đóng song song khi việc đó không làm mất thông tin lỗi và vẫn giữ được ngân sách thời gian.

### Khởi động thất bại cũng cần đường dọn dẹp

Giả sử pool đã mở, client đã mở nhưng khởi tạo worker thất bại. Ứng dụng chưa bao giờ sẵn sàng nhận request, song vẫn phải đóng client và pool. Chỉ đăng ký cleanup sau khi toàn bộ startup thành công sẽ bỏ sót tình huống này.

Với tài nguyên bất đồng bộ, `AsyncExitStack` cho phép đăng ký cleanup từng phần và thoát theo thứ tự ngược. `enter_async_context()` quản lý các async context manager; `push_async_callback()` đăng ký hàm cleanup cần `await`. Không dùng `stack.close()` thay cho cơ chế đóng bất đồng bộ. [Tài liệu Python về AsyncExitStack](https://docs.python.org/3.11/library/contextlib.html#contextlib.AsyncExitStack).

Nguyên tắc áp dụng là: ngay sau khi một tài nguyên được tạo thành công, thiết lập trách nhiệm đóng nó trước khi tiếp tục khởi tạo tài nguyên tiếp theo. Nếu chính hàm tạo thất bại giữa chừng, hàm tạo phải tự giải phóng phần nó đã lấy trước khi báo lỗi.

## 3. Đóng connection pool mà không bỏ quên connection đang mượn

Pool quản lý một tập connection để tái sử dụng. Công việc thường chỉ **mượn** connection trong thời gian ngắn. Do đó cần tách hai tầng cleanup:

```text
Kết thúc một request/job:
    kết thúc transaction -> đóng session/connection handle -> trả về pool

Kết thúc ứng dụng:
    mọi người mượn đã kết thúc -> đóng/dispose pool do ứng dụng sở hữu
```

“Đóng connection” có thể chỉ là trả handle về pool, không phải đóng ngay kết nối vật lý. Cũng không nên cho rằng “đóng pool” có nghĩa thư viện sẽ chủ động kết thúc mọi thao tác đang chạy trên những connection đã được mượn.

### Đối chiếu SQLAlchemy 2.0

Trong SQLAlchemy 2.0, `Engine.dispose()` thay pool của engine bằng một pool rỗng mới. Connection đang checked-out không bị phương thức này đóng thay cho người mượn. Tài liệu khuyến nghị dispose sau khi các connection đã được trả hoặc tách khỏi pool. Vì engine còn có thể được sử dụng tiếp để tạo pool mới, dispose không phải hàng rào ngăn nhận việc. [Tài liệu chính thức về Engine Disposal](https://docs.sqlalchemy.org/en/20/core/connections.html#engine-disposal).

Với `AsyncEngine`, thao tác tương ứng là `await engine.dispose()`. Cần thực hiện khi event loop vẫn còn hoạt động, thay vì trông chờ việc thu gom đối tượng sẽ thực hiện cleanup có `await`. [Hướng dẫn asyncio của SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#synopsis-core).

Ví dụ ánh xạ trách nhiệm, không tạo kết nối:

```python
# Các đối tượng được truyền vào đã thuộc quyền sở hữu của ứng dụng.
# Đây chỉ là đăng ký cleanup, không phải mã mở cơ sở dữ liệu.
async def register_owned_resources(stack, async_engine, async_client):
    stack.push_async_callback(async_engine.dispose)
    stack.push_async_callback(async_client.aclose)
    # Callback đăng ký sau chạy trước: client rồi engine.
    # Nhóm worker phải được đưa vào stack sau các tài nguyên này.
```

Chỉ đăng ký như vậy nếu chính lớp ứng dụng có trách nhiệm sở hữu engine và client. Không đăng ký đóng đối tượng dùng chung của ứng dụng khác hay đối tượng do test bên ngoài cho mượn, trừ khi hợp đồng nói rõ quyền sở hữu được chuyển giao.

### Transaction không phải rác để gom vào cuối process

Request hoặc job phải kết thúc transaction trong chính phạm vi công việc. Đường shutdown toàn cục không nên quét tất cả transaction rồi commit nhằm “cứu dữ liệu”, vì không biết nghiệp vụ nào đã thành công. Những dữ liệu chưa đủ điều kiện commit phải theo đường rollback của đơn vị công việc.

Khi bị hủy tại thời điểm gần commit, phía ứng dụng có thể không biết chắc kết quả cuối cùng của thao tác. Việc retry cần dựa vào khóa idempotency, trạng thái bền vững hoặc cơ chế đối chiếu thích hợp, không chỉ dựa vào việc task ném exception. Đóng pool không thể tự biến chuỗi thao tác database và tác dụng phụ bên ngoài thành một giao dịch nguyên tử.

Để tránh một công việc giữ toàn bộ đường dừng vô hạn, thiết kế cả giới hạn thời gian mượn connection lẫn thời gian thao tác I/O. Giới hạn chờ lấy connection từ pool khác với giới hạn thời gian thực hiện câu lệnh. Tên tham số và khả năng hủy câu lệnh phụ thuộc driver; không sao chép một tham số timeout sang mọi tầng rồi coi là tương đương.

## 4. Đóng client và các response còn mở

Client sống dài thường chứa pool kết nối, bộ điều phối I/O và trạng thái liên quan đến transport. Tạo client cho từng vòng lặp có thể khiến ứng dụng mất lợi ích tái sử dụng; tạo một client dùng chung nhưng không ai đóng cũng là lỗi vòng đời.

Đối với HTTPX bất đồng bộ:

- Dùng `async with httpx.AsyncClient()` cho phạm vi có ranh giới rõ.
- Nếu ứng dụng giữ client qua nhiều request, chủ sở hữu gọi `await client.aclose()` khi hết vòng đời.
- Response dạng stream cũng có vòng đời riêng. Context do `client.stream` tạo ra đóng stream khi thoát; chế độ streaming thủ công đòi hỏi bảo đảm `Response.aclose()` được gọi.

Đây là hợp đồng của HTTPX, không phải tên hàm chung cho mọi client. [Tài liệu HTTPX về async client và streaming](https://www.python-httpx.org/async/).

Một trình tự đóng client hợp lý là:

1. Không cho công việc mới lấy client.
2. Chờ hoặc hủy có kiểm soát các lời gọi và stream đang dùng client.
3. Kết thúc các context response, giải phóng handle ngắn hạn.
4. Đóng client một lần tại chủ sở hữu.

Nếu request trả một streaming response cho người dùng, hàm handler trả về chưa chắc đã kết thúc việc truyền dữ liệu. Bộ đếm “request đã xong” phải khớp với vòng đời stream thực tế, hoặc dựa vào khả năng quản lý request của máy chủ/framework đã được xác nhận. Không đóng client ngay khi handler trả đối tượng response nếu stream còn cần nó.

Client cache, broker và các SDK khác cũng cần một bảng trách nhiệm tương tự. Một phương thức có tên `close()` có thể đồng bộ, bất đồng bộ, hoặc chỉ phát lệnh đóng và còn một bước chờ riêng. Xem tài liệu đúng adapter để biết liệu đóng client có đóng transport dùng chung hay không và có cần flush/báo ngừng nhận message trước đó không.

## 5. Dừng worker: phân biệt thông báo dừng với xác nhận đã dừng

Từ “worker” có thể chỉ những đối tượng khác nhau. Không áp dụng `task.cancel()` cho thread hoặc xem việc trả về từ hàm báo dừng là bằng chứng mọi worker đã kết thúc.

### Worker là asyncio task

Một task đang chờ việc có thể nhận tín hiệu kết thúc qua sentinel, cờ kết hợp đánh thức, hoặc bị hủy theo chính sách. Cách nào cũng cần giữ tham chiếu và chờ task kết thúc. Nếu dùng sentinel với nhiều consumer, phải bảo đảm đủ tín hiệu cho các consumer và không để producer tiếp tục thêm việc phía sau tín hiệu kết thúc.

`Task.cancel()` yêu cầu hủy chứ không đồng nghĩa task đã dừng. Coroutine nên dùng `try/finally` để cleanup và thường phải truyền tiếp `CancelledError` sau cleanup. `TaskGroup` chờ các task con lúc thoát và giúp thu nhận lỗi của nhóm. `wait_for()` có thể mất lâu hơn timeout vì còn chờ quá trình hủy hoàn tất. Không coi timeout asyncio là cơ chế cưỡng chế ngắt mã không hợp tác. [Tài liệu Python về task, cancellation và timeout](https://docs.python.org/3.13/library/asyncio-task.html).

Không bắt `BaseException` rồi bỏ qua để “giữ worker sống”. Hành vi đó có thể nuốt cả tín hiệu hủy. Nếu công việc có cleanup cần thời gian, hãy xác định ngân sách riêng và cách báo khi nó không kết thúc, thay vì bảo vệ vô hạn toàn bộ worker khỏi việc dừng.

### Hàng đợi rỗng chưa đủ

`qsize() == 0` có thể chỉ có nghĩa tất cả mục đã được lấy ra; consumer vẫn đang xử lý. Với `asyncio.Queue`, `join()` dựa vào đếm unfinished items và các lần `task_done()`. Mỗi mục lấy được cần đúng một lần `task_done()`, kể cả khi công việc thất bại và đã được phân loại. Đây là kế toán của hàng đợi, không phải xác nhận thành công nghiệp vụ. Python 3.13 bổ sung `Queue.shutdown()`; tùy chọn `immediate=True` có thể làm `join()` được giải phóng mà công việc chưa được xử lý hết. Ví dụ bài này không cần API mới đó. [Tài liệu asyncio.Queue](https://docs.python.org/3.13/library/asyncio-queue.html).

Đối với hàng đợi trong bộ nhớ, các mục chưa xử lý sẽ mất khi process kết thúc. Với hàng đợi bền vững, việc hoàn trả hoặc xác nhận message phải theo hợp đồng của broker và chính sách retry. Không xác nhận thành công chỉ vì đang shutdown. Cũng không hứa “exactly once” chỉ bằng cách drain và đóng pool.

### Worker là thread hoặc executor

Thread cần cơ chế dừng hợp tác, chẳng hạn một `threading.Event` và các thao tác chờ có giới hạn để thread có dịp kiểm tra tín hiệu. Sau khi báo dừng phải `join()` rồi kiểm tra kết quả, không chỉ đặt cờ. Thread daemon có thể bị dừng đột ngột khi chương trình thoát, nên không dùng daemon làm bảo đảm đóng transaction hoặc file. [Tài liệu threading](https://docs.python.org/3.13/library/threading.html#thread-objects).

Với executor, `shutdown(wait=True, cancel_futures=True)` có thể hủy các future chưa bắt đầu, nhưng không hủy công việc đã chạy. `wait=False` không đồng nghĩa toàn bộ Python process sẽ thoát ngay. Vì vậy mã đang chạy vẫn cần timeout I/O và điểm dừng hợp tác. [Tài liệu concurrent.futures](https://docs.python.org/3.13/library/concurrent.futures.html#concurrent.futures.Executor.shutdown).

Một lời gọi blocking được đưa sang thread vẫn có thể tiếp tục sau khi coroutine chờ nó đã bị hủy. Đừng đóng tài nguyên mà thread đó còn dùng chỉ vì phần bất đồng bộ đã hết chờ. Trong event loop, cũng tránh gọi trực tiếp một `join()` blocking lâu làm các coroutine cleanup khác không có cơ hội chạy.

Nếu worker là process con do ứng dụng tự tạo, cần giao thức yêu cầu dừng và chờ kết thúc riêng. Nếu là process do máy chủ WSGI/ASGI quản lý, ứng dụng chỉ đóng tài nguyên thuộc process của mình; không tự dừng các process ngang hàng. Cơ chế cưỡng chế kết thúc do tầng giám sát quản lý và không được tính là cleanup thành công.

## 6. Ví dụ hoàn chỉnh: nhóm worker với tài nguyên giả trong bộ nhớ

Ví dụ sau thể hiện một đường dừng bình thường và nhánh hết thời gian drain. Nó có hai worker, hàng đợi tối đa bốn mục và hai tài nguyên giả tên `pool` và `client`. Không lớp nào mở socket hoặc sử dụng database. `use()` chỉ đếm người dùng để phát hiện thứ tự đóng sai.

Các giả định của ví dụ:

- Python 3.11 trở lên, mọi thao tác ở cùng một event loop.
- Chỉ có bốn công việc hữu hạn; mỗi công việc mô phỏng bằng `asyncio.sleep(0.01)`.
- `submit()` không có `await`, kiểm tra cổng nhận việc và đưa vào queue liền nhau. Queue đầy sẽ báo `QueueFull`, không chờ vô hạn.
- Mã minh họa không tạo tác vụ từ bên ngoài nhóm, không dùng thread và không cố tình nuốt cancellation.
- Hàng đợi không bền vững. Nếu hết thời gian drain, công việc bị hủy hoặc chưa lấy ra không được coi là thành công và không có cam kết lưu lại.

```python
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass


class MockResource:
    """Bộ đếm người dùng, không phải pool hoặc client mạng thật."""

    def __init__(self, name: str, events: list[str]):
        self.name = name
        self.events = events
        self.closed = False
        self.in_use = 0
        events.append(f"{name}:open")

    @asynccontextmanager
    async def use(self):
        if self.closed:
            raise RuntimeError(f"{self.name} already closed")
        self.in_use += 1
        try:
            yield self
        finally:
            self.in_use -= 1

    async def aclose(self):
        if self.closed:
            return  # Idempotent trong mô hình đơn luồng này.
        if self.in_use:
            raise RuntimeError(f"{self.name} still in use")
        self.closed = True
        self.events.append(f"{self.name}:close")


@dataclass
class Inbox:
    queue: asyncio.Queue[int]
    accepting: bool = True

    def submit(self, item: int) -> None:
        if not self.accepting:
            raise RuntimeError("application is stopping")
        self.queue.put_nowait(item)


async def worker(inbox, pool, client, events):
    while True:
        item = await inbox.queue.get()
        try:
            async with pool.use(), client.use():
                await asyncio.sleep(0.01)  # Chỉ mô phỏng, không có I/O.
            events.append(f"job:{item}:done")
        except asyncio.CancelledError:
            events.append(f"job:{item}:cancelled")
            raise
        except Exception:
            events.append(f"job:{item}:failed")
            raise
        finally:
            inbox.queue.task_done()


@asynccontextmanager
async def worker_scope(pool, client, events):
    inbox = Inbox(asyncio.Queue(maxsize=4))
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(
                worker(inbox, pool, client, events), name=f"mock-worker-{i}"
            )
            for i in range(2)
        ]
        try:
            yield inbox
        finally:
            inbox.accepting = False
            events.append("inbox:closed")
            try:
                async with asyncio.timeout(0.5):
                    await inbox.queue.join()
                events.append("workers:drained")
            except TimeoutError:
                events.append("workers:drain-timeout")
            finally:
                # Cả worker đang chờ queue rỗng cũng cần được đánh thức.
                for task in tasks:
                    task.cancel()
    # Chỉ đến đây khi TaskGroup đã chờ task con kết thúc bình thường.
    events.append("workers:stopped")
    events.append(f"queue:remaining:{inbox.queue.qsize()}")


async def demo() -> list[str]:
    events: list[str] = []
    async with AsyncExitStack() as stack:
        pool = MockResource("pool", events)
        stack.push_async_callback(pool.aclose)

        client = MockResource("client", events)
        stack.push_async_callback(client.aclose)

        inbox = await stack.enter_async_context(
            worker_scope(pool, client, events)
        )
        for item in range(4):
            inbox.submit(item)
        # Thoát stack chính là bắt đầu đường dừng của mô hình.

    return events
```

Đoạn mã chỉ định nghĩa mô hình và hàm `demo()`, không kèm lệnh chạy. Không cần cài HTTPX, SQLAlchemy hay mở dịch vụ bên ngoài để hiểu thứ tự của nó.

### Ba lựa chọn thiết kế cần giữ khi tích hợp

1. **Đăng ký cleanup ngay sau khi tạo tài nguyên:** pool, client rồi phạm vi worker được đưa vào `AsyncExitStack`. Thứ tự LIFO cho worker thoát trước các phụ thuộc, đồng thời giữ đường dọn dẹp nếu startup chỉ thành công một phần.
2. **Tách quyền nhận việc khỏi kế toán hoàn tất:** `accepting` kiểm soát admission, còn `join()` kết hợp `task_done()` theo dõi các mục đã nhận. Không dùng độ dài queue để kết luận công việc đã xong; `put_nowait()` cũng tránh producer bị treo sau khi vượt qua kiểm tra cổng.
3. **Tách yêu cầu hủy khỏi xác nhận kết thúc:** `cancel()` đánh thức worker đang đợi, còn `TaskGroup` chờ chúng thật sự thoát. Nhờ vậy `aclose()` không phải cố đóng tài nguyên trong khi vẫn còn người dùng; giới hạn drain vẫn không bị hiểu nhầm thành giới hạn tổng shutdown.

### Đọc đường đi bình thường

Khi đi đến cuối thân `AsyncExitStack`, cleanup chạy theo thứ tự:

1. `worker_scope` đóng cổng `Inbox`.
2. Queue chờ bốn mục được kết toán qua `task_done()`.
3. Hai worker đang chờ `queue.get()` được yêu cầu hủy.
4. `TaskGroup` chờ chúng kết thúc.
5. Client giả đóng, sau đó pool giả đóng.

Một chuỗi sự kiện dự kiến của nhánh bình thường có dạng sau. Đây là diễn giải kỳ vọng, không phải kết quả thực thi; thứ tự hoàn tất giữa các worker không phải điều kiện kiểm tra quan trọng.

```text
pool:open
client:open
inbox:closed
job:<mỗi mã 0, 1, 2, 3>:done
workers:drained
workers:stopped
queue:remaining:0
client:close
pool:close
```

Các bất biến hữu ích hơn việc so khớp toàn bộ thứ tự log:

- Có đúng bốn sự kiện job thành công ở nhánh bình thường.
- `workers:stopped` xuất hiện trước cả hai sự kiện đóng tài nguyên.
- `in_use` của từng tài nguyên bằng không trước khi đóng.
- Sau khi đóng `Inbox`, việc gửi thêm job bị từ chối.
- Mỗi tài nguyên chỉ ghi nhận một lần đóng dù `aclose()` được gọi lại tuần tự.

### Đọc nhánh lỗi và hết thời gian

Nếu hết 0,5 giây chờ queue, mô hình ghi nhận `workers:drain-timeout` rồi yêu cầu hủy worker. Context `use()` vẫn trả bộ đếm trong `finally`; `TaskGroup` chờ task con kết thúc trước khi stack đóng client và pool. Mục đã lấy có thể ghi nhận `cancelled`; mục chưa lấy còn nằm trong queue. Đây là dừng có mất công việc theo chính sách minh họa, không phải một drain thành công.

Nếu một worker phát sinh lỗi thông thường, lỗi được đưa lên `TaskGroup`. Nhóm có thể hủy các task còn lại và truyền lỗi của nhóm ra ngoài; không bảo đảm sẽ có sự kiện `workers:stopped` ở nhánh lỗi. Việc thu dọn context vẫn đi qua đường thoát stack. Một hệ thống quan sát cần phân biệt “đã chờ các task kết thúc nhưng có lỗi” với thông báo thành công của nhánh bình thường.

Giới hạn 0,5 giây chỉ áp dụng cho bước chờ drain. Nó không phải ngân sách tổng của process. Mẫu này giả định worker và cleanup hợp tác với cancellation; không giải quyết trường hợp mã native bị kẹt hoặc mã đồng bộ chiếm event loop. Nếu thêm adapter thật, phải kiểm tra lại timeout I/O, hành vi hủy và thời gian đóng của adapter đó.

`aclose()` giả là idempotent cho lời gọi tuần tự, nhưng chưa phải cơ chế đồng bộ hóa nhiều lời gọi shutdown đồng thời. Trong ứng dụng thật, nên có một chủ sở hữu đường dừng. Các yêu cầu dừng đến sau cùng chờ một kết quả chung, thay vì cùng chạy lại toàn bộ danh sách cleanup.

## 7. Đưa đường dừng vào vòng đời CLI, WSGI và ASGI

### Công cụ dòng lệnh

Một CLI xử lý hữu hạn có thể đặt toàn bộ tác vụ bên trong context sở hữu tài nguyên. Khi công việc xong hoặc lỗi, đường thoát context trả tài nguyên. CLI có worker nền cần làm thêm bước dừng nhận việc, yêu cầu dừng và chờ worker; không chỉ để hàm `main` kết thúc.

Đường xử lý Ctrl+C hoặc yêu cầu dừng nên dẫn về cùng một bộ điều phối shutdown. Tránh có một danh sách cleanup trong nhánh kết thúc bình thường và một danh sách khác trong nhánh lỗi vì hai danh sách dễ lệch nhau.

### Ứng dụng ASGI

ASGI lifespan được thiết kế cho startup/shutdown trong một event loop đang chạy. Đặc tả yêu cầu vòng đời tương ứng với event loop xử lý request; trong mô hình nhiều process, mỗi process có vòng đời riêng. Điều này giúp tránh dùng pool bất đồng bộ sai event loop. [Đặc tả chính thức ASGI Lifespan](https://asgi.readthedocs.io/en/latest/specs/lifespan.html).

Khi framework cung cấp lifespan dạng context manager, đặt phần tạo tài nguyên trước điểm nhường quyền phục vụ và phần dọn dẹp ở đường thoát. Nhóm worker do ứng dụng tạo phải nằm trong cùng phạm vi quản lý đó, hoặc có một supervisor với hợp đồng đóng rõ ràng. Không cho rằng task tự tạo sẽ được framework chờ chỉ vì nó nằm trong cùng process.

Cần xác nhận với đúng máy chủ/framework:

- Hook shutdown chạy sau hay trước khi request hiện có được drain?
- Tác vụ nền gắn với response và task tự tạo có được quản lý giống nhau không?
- WebSocket hoặc streaming response ảnh hưởng thời gian dừng thế nào?
- Thời gian máy chủ chờ hook là bao lâu và khi nào bị cưỡng chế kết thúc?

Bài học không giả định một giá trị timeout hoặc thứ tự hook cụ thể cho tất cả máy chủ ASGI.

### Ứng dụng WSGI và nhiều worker process

Với WSGI, nơi đăng ký cleanup và thời điểm dừng worker phụ thuộc máy chủ triển khai. Dùng hợp đồng vòng đời được máy chủ hỗ trợ, không giả định mô hình lifespan ASGI tự có trong WSGI. Mỗi process chỉ đóng pool, client và worker do process đó sở hữu.

Không tạo kết nối sống rồi mặc nhiên dùng chung qua ranh giới process. Với mô hình preload hoặc fork, cần đọc hướng dẫn an toàn của cả máy chủ lẫn thư viện pool. Cấu hình đúng cho một process không đủ để suy ra cấu hình đúng cho nhiều process.

Trong ứng dụng do máy chủ quản lý, không tùy tiện thay signal handler của máy chủ. Signal hoặc yêu cầu dừng chỉ nên được chuyển thành yêu cầu cho bộ điều phối vòng đời theo API được hỗ trợ. Những công việc có thể block lâu, như chờ worker hoặc đóng tài nguyên, thuộc đường shutdown được kiểm soát thay vì một đoạn handler tự phát.

## 8. Ngân sách thời gian, lỗi cleanup và khả năng quan sát

### Dùng một hạn chót chung

Nếu từng bước được chờ thêm một timeout đầy đủ, tổng thời gian dừng có thể vượt xa thời gian tầng giám sát cho phép. Một thiết kế có kiểm soát dùng hạn chót chung và tính ngân sách còn lại trước mỗi bước.

Ví dụ thiết kế giả định, không phải mặc định của máy chủ nào:

| Phần việc | Ngân sách dự kiến |
|---|---:|
| Dừng nguồn phát sinh và đường nhận việc | 1 giây |
| Drain công việc đã nhận | 5 giây |
| Yêu cầu hủy và chờ worker kết thúc | 2 giây |
| Đóng client và pool | 2 giây |
| Ghi kết quả dừng, dự phòng | 2 giây |
| Tổng ngân sách ứng dụng | 12 giây |

Nếu tầng giám sát giả định cho 15 giây, phần chênh 3 giây là dự phòng ngoài ứng dụng. Đây chỉ là ví dụ để thấy các ngân sách phải cộng lại. Hạn chót nên dựa trên đồng hồ đơn điệu, không dựa vào giờ lịch có thể bị điều chỉnh. Khi một bước dùng ít hơn dự kiến, cách phân bổ lại phần còn lại phải được xác định rõ.

Nếu hết thời gian nhưng worker chưa thực sự dừng, ứng dụng không thể đồng thời khẳng định “đã đóng tài nguyên an toàn” và “worker vẫn có thể dùng tài nguyên đó”. Cần báo rõ trạng thái không sạch cho tầng giám sát, cùng danh sách công việc chưa xác định kết quả. Nếu hệ thống cuối cùng bị cưỡng chế kết thúc, không ghi nhận đó là một lần graceful shutdown thành công.

### Một cleanup lỗi không được che mất các cleanup khác

Hai lỗi phổ biến là để lỗi đóng client bỏ qua luôn bước đóng pool, hoặc bắt mọi exception rồi báo thành công. Đường cleanup phải cố giải phóng các tài nguyên độc lập còn lại, đồng thời giữ thông tin lỗi ban đầu và lỗi lúc đóng. Những cleanup phụ thuộc nhau vẫn phải giữ thứ tự an toàn.

Không retry đóng vô hạn. Chỉ retry khi thao tác và trạng thái đối tượng cho phép, trong ngân sách còn lại. Sau lỗi, một đối tượng không nhất thiết còn dùng lại được dù lần đóng chưa báo thành công.

`try/finally` và context manager là cấu trúc chính cho cleanup có dự kiến. Chúng không bảo đảm sẽ chạy khi process bị kết thúc cưỡng bức, hệ điều hành gặp sự cố hoặc mất nguồn. Vì vậy tính bền vững của job và khả năng xử lý lại phải được thiết kế trong luồng nghiệp vụ, không dồn hết cho hook shutdown.

### Ghi thông tin đủ để kiểm tra

Nên ghi các sự kiện theo từng giai đoạn, với một mã lần dừng và định danh process phù hợp:

```text
shutdown_started      reason, deadline_budget
admission_stopped     active_requests, queued_jobs
worker_drain_finished completed, failed, cancelled, pending
workers_joined        remaining_workers
resource_closed       resource_name, duration, outcome
shutdown_finished     total_duration, clean, unresolved_jobs
```

Các trường này là gợi ý thiết kế, không phải schema bắt buộc. Bộ đếm cần có định nghĩa rõ: `pending` là còn trong queue hay bao gồm job đang chạy, `completed` có nghĩa nghiệp vụ thành công hay chỉ đã kết toán queue. Tránh log toàn bộ connection string, token, header hoặc payload riêng tư khi báo lỗi đóng tài nguyên.

## 9. Tự đối chiếu thiết kế trước khi phát hành

Không cần một dịch vụ thật để phát hiện nhiều lỗi thứ tự vòng đời. Dùng tài nguyên giả và điều khiển các điểm chờ để quan sát các bất biến. Các ca dưới đây là kế hoạch kiểm tra cho mô hình hoặc bộ kiểm thử của ứng dụng, không phải yêu cầu thực thi trong bài học.

| Tình huống | Điều cần xác nhận |
|---|---|
| Dừng khi không có công việc | Worker chờ được đánh thức; không treo ở `get()` |
| Dừng khi đang có công việc | Client và pool còn mở đến khi người dùng cuối cùng kết thúc |
| Gửi việc sau khi bắt đầu dừng | Bị từ chối rõ ràng, không âm thầm nhận rồi bỏ |
| Khởi tạo client lỗi sau khi pool đã mở | Pool vẫn được thử đóng dù ứng dụng chưa sẵn sàng |
| Worker lỗi giữa một mục | Lỗi được thu nhận; mục có trạng thái thất bại; queue không thiếu `task_done()` cho mục đã lấy |
| Hết hạn drain | Có phân biệt job bị hủy, job còn chờ và job thành công |
| Đóng client phát sinh lỗi | Pool độc lập vẫn được thử đóng; kết quả cuối không báo sạch |
| Nhận hai yêu cầu dừng | Một đường cleanup sở hữu tài nguyên; yêu cầu sau chờ cùng kết quả |
| Request stream còn mở | Không coi handler trả về là bằng chứng stream đã kết thúc |
| Worker dùng thread chưa kết thúc | Không lấy việc coroutine bị hủy làm bằng chứng thread đã dừng |

Một thiết kế có thể được xem là sẵn sàng cho bước tích hợp khi người phát triển giải thích được ai đóng từng tài nguyên, điều gì đánh thức worker, nơi chờ xác nhận chúng đã dừng, và cách biểu diễn công việc chưa hoàn tất. Chỉ có một lời gọi `close()` trong hook shutdown chưa đáp ứng được các yêu cầu đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi `client.aclose()` rồi mới dừng worker | Worker còn dùng client, có thể lỗi giữa job hoặc đóng khi stream còn mở | Khóa nguồn nhận việc, drain, hủy theo chính sách và chờ worker; chỉ sau đó đóng client |
| Coi `engine.dispose()` là đã đóng mọi connection đang mượn | Dispose pool không trả thay handle của request/job; connection và transaction có thể còn sống | Đặt transaction/session trong context của từng job, bảo đảm trả handle trước khi chủ sở hữu dispose engine |
| Dùng `qsize() == 0` làm điều kiện hoàn tất hoặc bỏ `task_done()` khi job lỗi | Mục đã được lấy không còn trong queue nhưng chưa kết toán; có thể đóng sớm hoặc `join()` chờ mãi | Gọi đúng một `task_done()` trong `finally` cho mỗi lần `get()` thành công và ghi trạng thái nghiệp vụ riêng |
| Gọi `task.cancel()` hoặc hủy coroutine chờ thread rồi đóng pool ngay | Hủy là yêu cầu hợp tác; task hoặc thread thực tế vẫn có thể đang chạy | Chờ task kết thúc; với thread, phát tín hiệu dừng, join và xác nhận đã kết thúc trước khi đóng tài nguyên nó dùng |
| Mỗi bước nhận lại toàn bộ timeout; lỗi đóng client bị bỏ qua | Tổng thời gian vượt ngân sách, hoặc pool không được thử đóng mà báo cáo vẫn ghi thành công | Dùng hạn chót chung; giữ thứ tự phụ thuộc, thử các cleanup độc lập còn lại và thu nhận cả lỗi ban đầu lẫn lỗi đóng |

## Bài thực hành

Các bài độc lập dưới đây chỉ yêu cầu phân tích và viết phương án trên giấy hoặc văn bản. Không chạy mã, mở dịch vụ hoặc kết nối tài nguyên thật.

1. **Thứ tự LIFO:** Một stack đã đăng ký `pool.aclose`, vào `worker_scope`, rồi mới đăng ký `client.aclose`. Worker trong phạm vi đó dùng cả pool và client. Hãy viết thứ tự thoát hiện tại, chỉ ra cạnh phụ thuộc bị vi phạm và đưa ra thứ tự đăng ký đúng.
2. **Queue rỗng nhưng chưa xong:** Một worker lấy một mục duy nhất, xử lý lỗi rồi thoát mà không gọi `task_done()`. Producer đã bị khóa và không còn worker khác. Hãy ghi giá trị `qsize`, số mục chưa kết toán, kết quả của `join()` khi chưa đặt timeout và vị trí sửa để cả thành công, lỗi, hủy đều được kết toán.
3. **Producer chờ chỗ trống:** Trong Python 3.11, queue tối đa một mục đang đầy. Producer đã kiểm tra `accepting=True` rồi chờ `await queue.put(2)`; shutdown đặt `accepting=False` trước khi consumer lấy mục cũ. Hãy mô tả vì sao mục 2 vẫn có thể được nhận muộn và viết giả mã `submit()` không chờ, nêu rõ phản hồi khi queue đầy hoặc ứng dụng đang dừng.
4. **Thiết kế nhánh hết hạn:** Xét hai worker giả, bốn job, mỗi job chờ mô phỏng 0,30 giây; tất cả bắt đầu drain tại mốc 0 và không job nào hoàn tất trước mốc 0,05 giây. Cổng đã khóa; hai job đang chạy, hai job còn trong queue. Hạn drain là 0,05 giây, worker hợp tác với hủy và cleanup giả không lỗi. Hãy lập bảng kết quả bốn job, thứ tự kết thúc worker/đóng tài nguyên và các trường báo cáo để không nhầm lần dừng này với hoàn tất thành công.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Stack thoát theo `client.aclose` → `worker_scope` → `pool.aclose`, nên cạnh worker → client bị vi phạm. Đăng ký pool, client, rồi vào phạm vi worker; LIFO sẽ kết thúc worker trước client và pool. Cả hai tài nguyên phải được tạo thành công trước khi worker bắt đầu dùng chúng.
2. `qsize=0`, số mục chưa kết toán bằng 1; `join()` tiếp tục chờ dù không còn mục trong queue. Đặt `try/finally` ngay sau lần `get()` thành công và gọi `task_done()` đúng một lần ở `finally`. Bị hủy trong lúc chờ `get()` chưa lấy được mục thì không được trừ bộ đếm; kết toán không biến job lỗi thành thành công.
3. Producer đã vượt qua kiểm tra trước điểm chờ; khi consumer lấy mục cũ, `put()` có thể tiếp tục mà không kiểm tra lại cổng. Với mô hình cùng một event loop của bài, thay bằng hàm đồng bộ:

   ```python
   def submit(self, item):
       if not self.accepting:
           raise RuntimeError("application is stopping")
       self.queue.put_nowait(item)
   ```

   Nếu queue đầy thì `QueueFull` được trả ngay, không có producer treo để thêm việc muộn. Nếu đã dừng thì `RuntimeError` từ chối việc; caller phải phân loại việc bị từ chối, không coi là đã nhận. Lập luận không có điểm nhường quyền này chỉ áp dụng trong cùng event loop, không phải bảo đảm cho nhiều thread.
4. Kết quả tại đường dừng có thể biểu diễn như sau:

   | Nhóm job | Số lượng | Kết quả |
   |---|---:|---|
   | Đang xử lý tại hạn drain | 2 | Bị hủy, `finally` trả bộ đếm sử dụng và kết toán hai mục đã lấy |
   | Chưa được lấy khỏi queue | 2 | Còn chờ; không gọi `task_done()` thay và không ghi thành công |
   | Thành công | 0 | Không có job hoàn tất trước hạn theo dữ kiện |

   Ghi `drain-timeout`, yêu cầu hủy, chờ `TaskGroup` kết thúc rồi mới đóng client và pool. Báo `completed=0`, `cancelled=2`, `pending=2` với định nghĩa pending là còn trong queue; ghi riêng việc tài nguyên đã đóng và bốn job chưa hoàn tất nghiệp vụ. Không gọi đây là drain thành công; mô hình queue trong bộ nhớ không lưu lại hai mục chờ khi process thoát. Việc `join()` chưa hoàn tất không ngăn đường cleanup sau timeout trong mô hình này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một connection handle được đóng trong job vẫn có thể để kết nối vật lý mở cho đến khi ứng dụng dừng?
2. Khi nào một hàm nhận client qua tham số được phép đóng client đó?
3. Vì sao timeout của bước drain không bảo đảm toàn bộ shutdown kết thúc đúng hạn đó?
4. Handler đã trả streaming response có đủ để đóng HTTP client dùng chung ngay không? Vì sao?
5. Nếu startup lỗi sau khi pool đã mở nhưng trước khi ứng dụng sẵn sàng, trách nhiệm cleanup khác gì so với shutdown bình thường?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Đóng handle thường trả connection về pool để tái sử dụng, không nhất thiết đóng kết nối vật lý. Vì vậy job chịu trách nhiệm kết thúc transaction/trả handle, còn chủ sở hữu ứng dụng chịu trách nhiệm dispose pool sau khi không còn người mượn.
2. Chỉ khi hợp đồng xác định hàm hoặc phạm vi đó sở hữu client, hoặc quyền sở hữu đã được chuyển giao rõ ràng. Được phép sử dụng không đồng nghĩa được phép đóng; đóng client mượn có thể làm hỏng những công việc dùng chung khác.
3. Sau drain còn thời gian hủy, chờ worker và đóng tài nguyên; cancellation cũng cần mã hợp tác. Cần hạn chót chung và ngân sách từng bước, không diễn giải timeout asyncio thành cơ chế cưỡng chế kết thúc process.
4. Không. Stream có thể vẫn cần client sau khi handler trả về; phải theo vòng đời stream thực tế hoặc hợp đồng drain đã xác nhận của máy chủ/framework, rồi mới đóng client.
5. Vẫn phải giải phóng tất cả tài nguyên đã tạo thành công, dù chưa từng nhận request. Đăng ký cleanup ngay sau từng bước tạo giúp rollback startup dở dang; không chờ toàn bộ startup thành công mới lập danh sách đóng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi pool, client và worker có đúng một chủ sở hữu đóng; tài nguyên đi mượn không bị đóng ngoài hợp đồng.
- [ ] Cổng nhận việc và mọi nguồn phát sinh đều bị khóa trước drain; producer đang chờ cũng có chính sách kết thúc.
- [ ] Mỗi lần lấy mục thành công có đúng một lần kết toán, tách biệt với kết quả nghiệp vụ.
- [ ] Worker đã được chờ kết thúc trước khi đóng client, pool hoặc transport mà nó còn sử dụng.
- [ ] Connection, transaction và response stream được kết thúc trong đúng phạm vi, không trông chờ dispose toàn cục làm thay.
- [ ] Hạn drain, thời gian chờ hủy và cleanup nằm trong ngân sách tổng; trạng thái hết hạn không được báo là drain thành công.
- [ ] Startup dở dang và lỗi cleanup vẫn thử giải phóng các tài nguyên độc lập đã mở, đồng thời giữ thông tin lỗi.
- [ ] Kế hoạch kiểm tra giả bao phủ không có job, đang có job, worker lỗi, stream mở và hai yêu cầu dừng; log không chứa dữ liệu bí mật và phân loại rõ job còn chờ/bị hủy.

## Tài liệu tham khảo

- [Python 3.11: contextlib và AsyncExitStack](https://docs.python.org/3.11/library/contextlib.html#contextlib.AsyncExitStack) — Tra cách đăng ký cleanup bất đồng bộ và thứ tự thoát context khi khởi tạo dở dang.
- [Python 3.13: asyncio tasks, cancellation và timeout](https://docs.python.org/3.13/library/asyncio-task.html) — Tra hợp đồng `TaskGroup`, yêu cầu hủy task và giới hạn của timeout.
- [Python 3.13: asyncio.Queue](https://docs.python.org/3.13/library/asyncio-queue.html) — Tra `get`, `task_done`, `join` và khác biệt của `Queue.shutdown()` từ Python 3.13.
- [Python 3.13: threading](https://docs.python.org/3.13/library/threading.html#thread-objects) và [concurrent.futures](https://docs.python.org/3.13/library/concurrent.futures.html#concurrent.futures.Executor.shutdown) — Tra chờ thread kết thúc, daemon và các giới hạn của `Executor.shutdown()`.
- [SQLAlchemy 2.0: Engine Disposal](https://docs.sqlalchemy.org/en/20/core/connections.html#engine-disposal) và [asyncio integration](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html) — Tra dispose engine, connection đang được mượn và cleanup `AsyncEngine` trước khi event loop đóng.
- [HTTPX: Async Support](https://www.python-httpx.org/async/) — Tra vòng đời `AsyncClient`, context stream và trách nhiệm đóng response ở chế độ thủ công.
- [ASGI: Lifespan Protocol](https://asgi.readthedocs.io/en/latest/specs/lifespan.html) — Tra quan hệ startup/shutdown với event loop và các thông điệp báo kết quả vòng đời.
