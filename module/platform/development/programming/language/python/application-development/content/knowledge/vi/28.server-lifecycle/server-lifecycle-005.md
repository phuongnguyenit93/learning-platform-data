# Cấu hình timeout, keep-alive và giới hạn kích thước request

> **Trọng tâm bài học:** Gắn timeout, keep-alive và giới hạn byte với đúng tầng, đúng giai đoạn của request Python. **Nguyên tắc cốt lõi:** Giới hạn thời gian chờ, thời gian giữ kết nối rảnh và lượng dữ liệu là ba chính sách độc lập; phải phối hợp chúng với deadline nghiệp vụ và xử lý lỗi có kiểm soát.

## Mục tiêu học tập

- Phân biệt timeout theo giai đoạn, timeout không hoạt động, deadline toàn tác vụ và thời gian chờ dừng máy chủ.
- Phân bổ ngân sách thời gian từ HTTP handler xuống database và API phụ thuộc.
- Cấu hình keep-alive đúng cặp kết nối, không nhầm với thời gian thực thi request.
- Đặt giới hạn body ở proxy và ứng dụng, đồng thời tách giới hạn header, form và dữ liệu đã giải mã.
- Giải thích đúng các tùy chọn liên quan của Nginx, Uvicorn, Gunicorn và Flask.
- Thiết kế kiểm tra ranh giới bằng fixture hữu hạn, đọc log để xác định tầng nào đã từ chối request.

Một API Python cần biết không chỉ **xử lý gì**, mà còn **chấp nhận xử lý trong bao lâu, trên kết nối nào và với bao nhiêu dữ liệu**. Ba quyết định này ảnh hưởng trực tiếp đến độ ổn định của worker, bộ nhớ, connection pool, giao dịch cơ sở dữ liệu và quá trình dừng máy chủ.

Ví dụ, API tạo phiếu công việc chỉ cần một JSON nhỏ. Chức năng nhập tài liệu lại cần chính sách upload riêng, còn việc tạo báo cáo dài nên chuyển sang hàng đợi tác vụ. Đặt cùng một timeout và cùng một giới hạn body cho cả ba sẽ làm hợp đồng API khó hiểu và khó vận hành.

Bài học tập trung vào cấu hình phòng vệ cho ứng dụng Python WSGI hoặc ASGI. Các giá trị số là **giả định minh họa cho API nội bộ nhận body nhỏ**, không phải cấu hình tối ưu cho mọi hệ thống. Ví dụ kiểm tra chỉ dùng dữ liệu rất nhỏ trong tiến trình; không cần tạo tải, gửi request chậm, mở nhiều kết nối hay thử trên dịch vụ thật.

Bạn nên biết cấu trúc HTTP request/response, khác biệt WSGI với ASGI, cách khởi chạy máy chủ ứng dụng và ý nghĩa cơ bản của `async`/`await`. Ví dụ deadline dùng Python 3.11 trở lên; ví dụ cấu hình Flask dùng các khóa có trong Flask 3.1.

## 1. Bắt đầu bằng sơ đồ đường đi của request

Một bố trí thường gặp:

```mermaid
flowchart TD
    C["HTTP client"] -->|"Kết nối A"| P["Reverse proxy hoặc ingress"]
    P -->|"Kết nối B tái sử dụng độc lập"| S["Uvicorn (ASGI) hoặc Gunicorn (WSGI, tùy worker)"]
    S --> A["Ứng dụng Python"]
    A -->|"Pool database"| D["Database"]
    A -->|"Pool HTTP"| E["API phụ thuộc"]
    A --> Q["Hàng đợi bền vững"]
    Q --> W["Worker tác vụ nền"]
```

Mỗi mũi tên có chủ sở hữu, đồng hồ và giới hạn riêng. Một timeout trên HTTP client không tự cấu hình timeout cho database. Một proxy đóng kết nối không bảo đảm giao dịch Python đang làm đã dừng. Một worker bị thay thế cũng không đồng nghĩa với việc mọi tác dụng phụ bên ngoài đã được hoàn tác.

Hãy lập bản đồ trước khi chọn con số:

| Câu hỏi | Vì sao phải trả lời |
|---|---|
| Ai nhận kết nối từ client? | Đây thường là nơi phù hợp để kiểm soát việc đọc HTTP và kích thước sớm. |
| Proxy có đọc hết body trước khi chuyển tiếp không? | Quyết định nơi giữ bộ đệm, file tạm và thời điểm ứng dụng bắt đầu nhận body. |
| Worker chạy đồng bộ, theo thread hay event loop? | Quyết định khả năng xử lý hủy tác vụ và ý nghĩa một số timeout. |
| Request gọi những phụ thuộc nào? | Mỗi lần chờ pool, kết nối, truy vấn hoặc đọc phản hồi đều cần ngân sách. |
| Đâu là lúc đã commit dữ liệu? | Cần phân biệt lỗi trước commit với trường hợp client chưa nhận được kết quả sau commit. |
| Đường nào truy cập được backend trực tiếp? | Một giới hạn chỉ có ở proxy không bao phủ đường không đi qua proxy. |

Trong ASGI, một HTTP scope gắn với một request, kể cả khi socket bên dưới còn được dùng tiếp. Với HTTP/2, nhiều request có thể thuộc các stream khác nhau trên cùng kết nối. Vì vậy, đừng dùng “một kết nối” như từ đồng nghĩa với “một request”. [Đặc tả HTTP của ASGI](https://asgi.readthedocs.io/en/stable/specs/www.html#http)

## 2. Timeout là một họ chính sách, không phải một nút chỉnh duy nhất

### 2.1. Bốn kiểu đồng hồ cần tách biệt

1. **Timeout theo giai đoạn:** giới hạn một bước cụ thể, chẳng hạn lấy kết nối từ pool hoặc thiết lập kết nối tới upstream.
2. **Idle timeout:** giới hạn khoảng chờ khi không có tiến triển dữ liệu theo định nghĩa của thành phần. Đồng hồ có thể được tính lại khi có thao tác đọc/ghi tiếp theo.
3. **Deadline toàn thao tác:** giới hạn ngân sách tổng từ một mốc đã chọn, không được cấp lại từ đầu sau mỗi bước.
4. **Timeout vòng đời:** giới hạn thời gian dành cho khởi động, kiểm tra worker hoặc dừng mềm. Nó không phải hạn mức thông thường cho một HTTP handler.

Một tên có chữ `timeout` chưa đủ để biết nó thuộc kiểu nào. Khi đọc tài liệu hoặc cấu hình, ghi đủ sáu thuộc tính:

```text
Tên → thành phần thực thi → mốc bắt đầu → điều kiện tính lại
    → phạm vi áp dụng → hành động khi hết hạn
```

Ví dụ, cần biết hết hạn sẽ chỉ làm một coroutine nhận hủy, đóng một kết nối, trả lỗi qua gateway hay thay cả worker. Các hành động đó có phạm vi ảnh hưởng rất khác nhau.

### 2.2. Bảng phân loại trong một dịch vụ Python

| Loại giới hạn | Phạm vi điển hình | Không nên suy diễn thành |
|---|---|---|
| Đọc request header | Phần đầu vào trước handler | Thời gian xử lý nghiệp vụ |
| Đọc request body | Giai đoạn nhận body | Deadline cho toàn bộ database/API call |
| Connect timeout | Thiết lập kết nối đến một đích | Thời gian nhận toàn bộ response |
| Pool timeout | Chờ một tài nguyên trong pool | Thời gian thực thi truy vấn sau khi đã có kết nối |
| Read/write timeout | Chờ tiến triển I/O theo thư viện | Deadline tổng của nhiều lần đọc/ghi |
| Deadline ứng dụng | Khối công việc được bọc bởi deadline | Cơ chế ngắt cưỡng bức mọi mã Python |
| Keep-alive timeout | Kết nối rảnh chờ tái sử dụng | Thời gian cho request đang chạy |
| Worker watchdog | Sức sống của worker | Deadline chính xác của từng request |
| Graceful shutdown timeout | Hoàn thành công việc khi dừng/restart | Giá trị cần tăng để chữa truy vấn chậm |

Không xếp tất cả các dòng này thành một bất đẳng thức duy nhất. Các đồng hồ chỉ so sánh trực tiếp được khi chúng đo cùng khoảng công việc và có mốc bắt đầu tương thích.

## 3. Phân bổ ngân sách thời gian từ hợp đồng API

### 3.1. Chọn ngân sách trước, chọn cờ máy chủ sau

Giả sử API đồng bộ nhận JSON nhỏ có hợp đồng sau:

| Thành phần | Chính sách minh họa |
|---|---|
| Client do nhóm quản lý | Deadline tổng 6 giây cho thao tác HTTP thông thường |
| Khối xử lý nghiệp vụ async | Deadline 2 giây, bắt đầu khi vào khối |
| Truy vấn database | Giới hạn thực thi 600 ms ở database/driver phù hợp |
| Chờ pool database | Ngân sách riêng, phải nằm trong phần còn lại của 2 giây |
| HTTP gọi ra ngoài | Connect 300 ms, read 700 ms, write 300 ms, pool 100 ms |
| Proxy đọc phản hồi backend | Idle timeout 4 giây |
| Dọn dẹp và tạo phản hồi lỗi | Có phần dự phòng trong thiết kế, không tiêu hết ngân sách cho nghiệp vụ |

Các con số minh họa một **ý định**, chưa chứng minh rằng toàn đường đi luôn kết thúc trong 6 giây. Upload, thời gian chờ trước handler, đọc body tại proxy và truyền response còn phụ thuộc kiến trúc. Đặc biệt, idle timeout 4 giây không tự tạo deadline tổng 4 giây.

Với các bước chạy nối tiếp, dùng mô hình:

```text
ngân sách còn lại = deadline tuyệt đối - thời gian đơn điệu hiện tại
ngân sách bước kế = min(giới hạn riêng của bước, phần còn lại sau dự phòng)
```

Khi còn quá ít thời gian để làm bước kế tiếp hữu ích, trả lỗi có kiểm soát thay vì tiếp tục tạo công việc chắc chắn không kịp. Nếu các bước chạy song song, vẫn cần deadline chung và dọn dẹp các nhánh còn lại.

Đừng cấp lại 2 giây cho mỗi lần thử lại. Một lần thử lại phải dùng phần còn lại của thao tác ban đầu. Chỉ thử lại loại thao tác đã xác định an toàn, với số lần hữu hạn; lệnh ghi dữ liệu cần cơ chế chống trùng phù hợp.

### 3.2. Timeout của HTTP client gọi ra ngoài

HTTPX phân biệt `connect`, `read`, `write` và `pool`; read/write gắn với việc chờ một phần dữ liệu, không phải toàn bộ chuỗi công việc. Ví dụ cấu hình, không thực hiện lời gọi mạng:

```python
import httpx

OUTBOUND_TIMEOUT = httpx.Timeout(
    connect=0.3,
    read=0.7,
    write=0.3,
    pool=0.1,
)
```

Truyền cấu hình này cho client dùng chung có vòng đời được quản lý bởi ứng dụng. Không tạo một pool mới cho từng request. Vẫn cần ngân sách tổng bên ngoài nếu thao tác gồm nhiều lời gọi hoặc nhiều lần đọc. [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/)

Database cũng cần tách chờ pool, thiết lập kết nối, chờ khóa và thực thi câu lệnh. Tên và khả năng hủy của từng cơ chế phụ thuộc driver, database và phiên bản. Khi phát hành, ghi lại chính xác cơ chế nào được dùng; không coi timeout của HTTP gateway là timeout cho truy vấn SQL.

### 3.3. Deadline hợp tác trong Python async

`asyncio.timeout()` có từ Python 3.11. Nó dùng cơ chế hủy task và chuyển trường hợp hết hạn của context thành `TimeoutError` khi thoát context. Ví dụ sau chỉ là helper; `operation` là hàm async do ứng dụng truyền vào, chưa có lệnh gọi dịch vụ nào:

```python
import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class OperationDeadlineExceeded(Exception):
    pass


async def within_budget(
    operation: Callable[[], Awaitable[T]],
    budget_seconds: float,
) -> T:
    if budget_seconds <= 0:
        raise ValueError("budget_seconds must be positive")

    deadline = asyncio.timeout(budget_seconds)
    try:
        async with deadline:
            return await operation()
    except TimeoutError as exc:
        # Không đổi một TimeoutError khác của operation thành lỗi deadline này.
        if not deadline.expired():
            raise
        raise OperationDeadlineExceeded from exc
```

Bắt lỗi bên ngoài context, giữ việc giải phóng tài nguyên trong `finally` hoặc context manager. Không nuốt `CancelledError`. Deadline kiểu này không ngắt cưỡng bức đoạn mã đồng bộ đang chặn event loop và không bảo đảm dừng công việc đã đưa sang thread. [Python 3.11: Timeouts và task cancellation](https://docs.python.org/3.11/library/asyncio-task.html#timeouts)

Ở biên HTTP, ánh xạ `OperationDeadlineExceeded` sang lỗi theo hợp đồng dịch vụ, chẳng hạn `503` cho dịch vụ tạm thời không hoàn thành được. Nếu ứng dụng đang đóng vai trò gateway và timeout đến từ upstream, `504` có thể phù hợp hơn. `408` dành cho vấn đề nhận request, không phải nhãn chung cho mọi tác vụ nghiệp vụ hết giờ.

Chỉ tạo response lỗi mới khi chưa bắt đầu response. Với response dạng stream đã gửi header, không thể quay lại đổi status thành một JSON lỗi mới. Cần dừng stream theo giao thức của endpoint, dọn dẹp và ghi nhận kết quả chưa hoàn tất.

### 3.4. Hết giờ không đồng nghĩa với hoàn tác

Giả sử thao tác ghi database đã commit nhưng đường phản hồi không hoàn thành. Client thấy lỗi không đủ để kết luận dữ liệu chưa được ghi. Vì thế, ngoài timeout cần có:

- Ranh giới giao dịch rõ ràng và rollback cho giao dịch chưa commit.
- Khóa chống trùng hoặc mã thao tác để client truy vấn lại kết quả khi cần.
- Dọn tài nguyên tạm và trả kết nối về pool ở cả nhánh thành công lẫn lỗi.
- Tác vụ nền bền vững cho công việc dài; chỉ trả `202 Accepted` sau khi đã tiếp nhận công việc theo thiết kế của hệ thống.

Không dùng task “thả nổi” trong worker web để giả vờ request đã hết nhưng công việc vẫn được bảo đảm. Khi triển khai lại hoặc worker dừng, task đó có thể mất. Công việc cần sống độc lập với request nên có hàng đợi, trạng thái và chính sách thực thi riêng.

## 4. Keep-alive: quản lý kết nối rảnh, không gia hạn nghiệp vụ

### 4.1. Lợi ích và chi phí

Keep-alive cho phép dùng lại kết nối cho các request tiếp theo, giảm công thiết lập kết nối và TLS. Đổi lại, kết nối rảnh vẫn chiếm tài nguyên ở một hoặc nhiều tầng. Chọn giá trị quá ngắn có thể tăng việc tạo kết nối mới; chọn quá dài có thể giữ nhiều kết nối không còn hữu ích.

Cần tách ba khái niệm:

- **HTTP keep-alive:** tái sử dụng kết nối HTTP.
- **TCP keepalive:** cơ chế ở transport để kiểm tra tình trạng kết nối theo cấu hình hệ điều hành/socket.
- **Deadline request:** ngân sách của công việc đang xử lý.

Bật TCP keepalive không thay thế deadline và không tự quy định thời gian rảnh cho HTTP pool.

### 4.2. Cấu hình theo từng cặp

```text
Client ── A ── Nginx ── B ── Uvicorn
               │                │
     A rảnh: 15 s      B phía server: 10 s
     B trong cache của Nginx: 4 s
```

Đây là ba chính sách độc lập. Client không dùng socket B; backend không biết timeout rảnh của socket A.

Trong ví dụ, phía pool Nginx chủ động bỏ kết nối B rảnh trước khi Uvicorn hết thời gian giữ nó. Cách phối hợp này giảm khả năng lấy lại một kết nối đã bị phía server đóng, nhưng không loại bỏ mọi cuộc đua khi mạng ngắt hoặc máy chủ restart. Không tự động thử lại lệnh ghi chỉ vì gặp lỗi kết nối tái sử dụng.

Ở Nginx, `keepalive` trong `upstream` là số kết nối **rảnh được lưu trong cache của mỗi worker**, không phải trần tổng số kết nối upstream. `keepalive_timeout` trong `upstream` điều khiển thời gian giữ kết nối rảnh đó. Chúng khác với `keepalive_timeout` ở phía phục vụ client. [Nginx: Upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)

Khi đổi số replica, restart backend hoặc triển khai phiên bản mới, cần xem thêm chính sách drain kết nối và shutdown. Một pool giữ kết nối không thể thay cho việc ngừng nhận công việc mới và chờ công việc cũ kết thúc có giới hạn.

### 4.3. Không suy từ HTTP/1.1 sang mọi giao thức

Ví dụ cấu hình bên dưới chủ ý dùng HTTP/1.1 giữa proxy và backend. Không sao chép các header dành cho kết nối HTTP/1.x sang cấu hình HTTP/2 hoặc HTTP/3. Với WebSocket, cần chính sách message size, heartbeat và đóng phiên riêng; giới hạn HTTP request body không phải giới hạn WebSocket message.

Streaming response hoặc sự kiện thời gian dài cũng là một lớp endpoint riêng. Cần công bố thời lượng, chính sách ngắt kết nối và dọn tài nguyên của nó, thay vì tăng timeout chung cho toàn bộ API.

## 5. Giới hạn kích thước: phải nói rõ đang đếm gì

### 5.1. Tách các chiều của request

“Kích thước request” có thể chỉ những đại lượng khác nhau:

| Đại lượng | Ví dụ chính sách |
|---|---|
| Request target, gồm đường dẫn/query | Hạn chế truy vấn quá dài; xem giới hạn request-line hoặc giao thức tương ứng |
| Header | Giới hạn số trường, từng trường và tổng kích thước theo server/proxy |
| Body dạng byte | API nhỏ nhận tối đa 65.536 byte |
| Cấu trúc sau parse | Giới hạn số phần tử, độ dài chuỗi, độ sâu cấu trúc theo schema/parser |
| Multipart | Giới hạn tổng body, số part, field văn bản và file theo nghiệp vụ |
| Nội dung đã giải nén/giải mã | Có trần riêng sau biến đổi, không chỉ nhìn kích thước đầu vào |

Đơn vị cần ghi cụ thể. Trong bài, `64 KiB = 64 × 1024 = 65.536 byte`. Độ dài chuỗi Unicode theo ký tự không nhất thiết bằng độ dài UTF-8 theo byte. Với multipart, kích thước file nghiệp vụ còn phải cộng phần đóng gói để ra tổng body.

Giới hạn header và request-line vẫn cần được xem xét dù body bằng không. Ngược lại, tăng bộ đệm header không tăng giới hạn body. Không dùng query string làm đường thay thế để chuyển dữ liệu đáng lẽ thuộc body.

### 5.2. Kiểm soát ở nhiều tầng

Một thiết kế có thể đặt:

- Proxy: chặn tổng body lớn trước khi công việc đi sâu vào backend.
- Framework hoặc bộ đọc body: áp trần byte khi đọc để bảo vệ cả đường nội bộ được phép truy cập ứng dụng.
- Parser/schema: chỉ nhận loại dữ liệu và cấu trúc cần thiết.
- Nghiệp vụ: áp trần số bản ghi, độ dài trường và kích thước file phù hợp chức năng.
- Lưu trữ tạm: có dung lượng, vòng đời và cơ chế xóa rõ ràng cho upload.

Giới hạn thực tế trên một đường đi thường bị quyết định bởi trần nhỏ nhất đang áp dụng, **nếu các tầng đếm cùng loại byte**. Nếu proxy cho 64 KiB nhưng ứng dụng chỉ cho 32 KiB, client có thể được proxy nhận rồi bị ứng dụng từ chối. Đó có thể là chủ ý theo route, nhưng phải được tài liệu hóa.

Không chỉ kiểm tra `Content-Length` rồi đọc body không giới hạn. Header có thể không có trên một request hợp lệ. Phía ứng dụng nên dựa vào luồng body đã được server phân tích, đếm byte thực sự nhận và dừng theo chính sách. Không tự viết lại bộ phân tích framing HTTP.

Giới hạn 64 KiB cũng không phải bảo đảm request chỉ dùng đúng 64 KiB RAM. Bộ đệm mạng, bản sao byte, chuỗi sau decode và object sau parse đều có chi phí. Với các request hợp lệ xử lý đồng thời, cần dự trù tổng bộ nhớ, pool và dung lượng file tạm; không suy ra số worker chỉ từ một giới hạn body.

## 6. Ví dụ cấu hình proxy và máy chủ Python

### 6.1. Nginx trước backend ASGI

Mẫu này đặt trong khối `http` của một cấu hình Nginx có sẵn. Nó chỉ minh họa kết nối loopback và chính sách API nhỏ, chưa phải cấu hình public đầy đủ về TLS, xác thực hoặc logging. Không có yêu cầu khởi chạy mẫu trong bài.

```nginx
upstream python_api {
    server 127.0.0.1:8000;
    keepalive 16;
    keepalive_timeout 4s;
}

server {
    listen 127.0.0.1:8080;
    server_name localhost;

    client_header_timeout 5s;
    client_body_timeout 5s;
    client_max_body_size 64k;
    keepalive_timeout 15s;
    send_timeout 5s;

    location / {
        proxy_pass http://python_api;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_connect_timeout 1s;
        proxy_send_timeout 4s;
        proxy_read_timeout 4s;
        proxy_request_buffering on;
    }
}
```

Ý nghĩa các kiểm soát đầu vào: `client_header_timeout` giới hạn việc nhận hết header; `client_body_timeout` đo khoảng giữa các lần đọc body; `client_max_body_size` giới hạn body; `keepalive_timeout` giữ kết nối client rảnh; `send_timeout` đo khoảng giữa các lần ghi tới client. Giá trị `0` của giới hạn body tắt kiểm tra, nên không dùng như một giá trị “nhỏ nhất”. [Nginx: HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html)

Ở nhánh upstream, `proxy_connect_timeout` dành cho thiết lập kết nối; `proxy_send_timeout` và `proxy_read_timeout` đo khoảng giữa các thao tác ghi/đọc tương ứng. `proxy_request_buffering on` đọc toàn bộ body trước khi chuyển tiếp. Chúng không tạo deadline tổng cho handler. [Nginx: HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

Buffering chuyển một phần trách nhiệm giữ dữ liệu sang proxy, không xóa chi phí của dữ liệu đó. Trong hồ sơ triển khai, cần ghi nơi đặt file tạm, quyền truy cập và cách theo dõi dung lượng. Nếu có route upload lớn hoặc stream, thiết kế route đó riêng thay vì sửa mẫu chung thành không giới hạn.

Các scope cấu hình cũng quan trọng: một giá trị trong `location` có thể làm chính sách route khác với giá trị được kỳ vọng ở `server`. Hãy đọc cấu hình hiệu lực sau khi gộp các file include, không chỉ đọc một đoạn cấu hình trong repository.

### 6.2. Uvicorn cho ASGI

Dòng khởi động minh họa sau chỉ biểu diễn cấu hình; `api:app` là tên module và ASGI callable của dự án:

```text
uvicorn api:app --host 127.0.0.1 --port 8000 \
  --timeout-keep-alive 10 \
  --timeout-graceful-shutdown 15
```

`--timeout-keep-alive` là thời gian chờ tái sử dụng kết nối; `--timeout-graceful-shutdown` dành cho dừng mềm. Đừng dùng hai cờ này làm deadline nghiệp vụ. `--h11-max-incomplete-event-size` giới hạn phần sự kiện chưa hoàn chỉnh được đệm của backend h11, không phải trần tổng HTTP body. `--ws-max-size` dành cho WebSocket. [Uvicorn: Settings](https://uvicorn.dev/settings/)

Uvicorn có flow control để điều phối đọc/ghi; đó không phải hợp đồng tối đa số byte mà endpoint được phép nhận. Bài này vẫn đặt giới hạn body tại proxy và bộ đọc của ứng dụng. Sau khi ứng dụng đã gửi response xong, việc nhận tiếp body không hoạt động như trước; không viết một vòng đọc bỏ vô hạn trong handler để “dọn” request. [Uvicorn: Server Behavior](https://uvicorn.dev/server-behavior/)

Khi đóng gói dịch vụ, lưu phiên bản server và các tham số cùng manifest triển khai. Tên cờ có thể khác ở phiên bản khác; cấu hình của worker adapter cũng không nhất thiết nhận toàn bộ tùy chọn CLI của Uvicorn trực tiếp.

### 6.3. Gunicorn cho WSGI

Một đoạn cấu hình Python minh họa cho ứng dụng WSGI dùng `gthread`:

```python
# Trích đoạn gunicorn.conf.py
bind = "127.0.0.1:8000"
worker_class = "gthread"
workers = 2
threads = 2

timeout = 20
graceful_timeout = 15
keepalive = 10
```

Số worker/thread ở đây chỉ để nêu rõ loại worker, không phải khuyến nghị sizing. Không khởi chạy cấu hình WSGI này cho ASGI callable.

Trong Gunicorn, `timeout` phát hiện worker im lặng và thay worker; với worker không đồng bộ, nó không gắn trực tiếp với độ dài một request. `graceful_timeout` áp dụng khi restart mềm. `keepalive` chờ request kế tiếp trên kết nối rảnh; worker `sync` bỏ qua tùy chọn này. Các `limit_request_line`, `limit_request_fields`, `limit_request_field_size` liên quan request-line/header, không thay trần body. [Gunicorn: Settings](https://gunicorn.org/reference/settings/)

Vì vậy, chuyển từ `sync` sang `gthread` có thể thay đổi hành vi timeout/keep-alive ngay cả khi giữ nguyên giá trị cấu hình. Cần xem worker như một phần của cấu hình phát hành, không chỉ một chi tiết tăng hiệu năng. Các thư viện đồng bộ bên trong thread vẫn cần timeout I/O phù hợp; không có bảo đảm một deadline async bên ngoài sẽ ngắt thread đó.

## 7. Sản phẩm mẫu: endpoint preview WSGI với Flask 3.1

Nhóm xây dựng một endpoint nội bộ `POST /v1/preview` để báo số byte đã nhận trước khi thiết kế bước nhập dữ liệu thật. Hợp đồng là body thô tối đa 64 KiB; không ghi database, không gọi mạng và không parse multipart tại route này. Đầu vào mẫu là ba byte `b"abc"` với kiểu nội dung `application/octet-stream`.

Sản phẩm dưới đây là module ứng dụng Flask hoàn chỉnh cho endpoint đó, không phải lệnh khởi chạy máy chủ:

```python
from flask import Flask, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=64 * 1024,
    MAX_FORM_MEMORY_SIZE=8 * 1024,
    MAX_FORM_PARTS=16,
)


@app.errorhandler(RequestEntityTooLarge)
def body_too_large(error):
    return jsonify(error={"code": "request_too_large"}), 413


@app.post("/v1/preview")
def preview():
    # Dùng luồng request được framework quản lý và áp giới hạn đã cấu hình.
    body = request.get_data(cache=False)
    return jsonify(accepted_bytes=len(body))
```

Đường đi đầu-cuối của ca hợp lệ: Flask nhận request, `request.get_data(cache=False)` đọc qua cơ chế giới hạn của framework, handler đếm byte rồi trả status `200` cùng JSON `{"accepted_bytes": 3}`. Không có tác dụng phụ cần hoàn tác trong sản phẩm mẫu.

Ba quyết định thiết kế cần giữ khi tích hợp:

1. **Giới hạn trước nghiệp vụ:** `MAX_CONTENT_LENGTH` bảo vệ đường đọc body thực tế; không chỉ tin vào độ dài client công bố rồi đọc tùy ý. Tầng proxy vẫn giữ trần riêng để từ chối sớm.
2. **Hợp đồng byte, không phải ký tự:** route nhận byte thô nên kết quả là `len(body)`, không phải số ký tự sau decode. `cache=False` tránh giữ thêm bản cache của body trong request, nhưng không loại bỏ mọi bộ đệm khác.
3. **Lỗi có hình dạng ổn định:** error handler trả JSON và `413` khi framework phát `RequestEntityTooLarge`, giúp phía gọi phân biệt lỗi kích thước với lỗi nghiệp vụ. Nếu proxy từ chối trước, định dạng lỗi của proxy cần được công bố riêng.

Nhánh biên được mô tả bằng fixture cục bộ nhỏ: trong cấu hình kiểm tra riêng, hạ `MAX_CONTENT_LENGTH` xuống `8` và truyền body vô hại `b"abcdefghi"` qua test client trong tiến trình, không mở socket. Kết quả kỳ vọng là `413` cùng JSON `{"error": {"code": "request_too_large"}}`; với `b"abcdefgh"` là `200` và `accepted_bytes=8`. Đây là đặc tả kiểm tra, không yêu cầu chạy mẫu; không cần sinh body lớn để kiểm tra ranh giới. Body rỗng hợp lệ theo hợp đồng preview và trả `accepted_bytes=0`; nếu nghiệp vụ sau này bắt buộc dữ liệu, thêm kiểm tra riêng sau bước giới hạn.

`MAX_CONTENT_LENGTH` là trần byte đọc trong request. Hai khóa form bổ sung giới hạn field không phải file và số part cho multipart; chúng không phải kích thước tối đa của từng file upload. Endpoint trên đọc byte thô, không parse form. Hai khóa form có ý nghĩa khi route khác thực sự dùng parser multipart. [Flask: Configuration Handling](https://flask.palletsprojects.com/en/stable/config/#MAX_CONTENT_LENGTH)

Giới hạn của framework cần nằm trên đường đọc dữ liệu thực tế. Đọc trực tiếp stream thô bên ngoài cơ chế framework hoặc để middleware khác thu toàn bộ body trước có thể làm sai giả định bảo vệ. Werkzeug áp dụng giới hạn đọc qua request stream và các phương thức dựa trên nó; giới hạn form là bổ sung, không thay giới hạn tổng body. [Werkzeug: Request objects](https://werkzeug.palletsprojects.com/en/stable/wrappers/#werkzeug.wrappers.Request.max_content_length)

Nếu bổ sung JSON, hãy giới hạn byte trước khi parse rồi kiểm tra schema. Nếu bổ sung file, cần kiểm tra tổng body, từng file theo nghiệp vụ, loại nội dung được phép và quản lý file tạm. Một cấu hình không biến mọi route thành cùng một loại đầu vào an toàn.

## 8. Bộ đọc body ASGI có giới hạn

Một endpoint ASGI cấp thấp có thể dùng helper sau. Đây là bộ đọc dành cho endpoint sở hữu body, **không phải middleware trong suốt có thể bọc mọi framework**:

```python
from collections.abc import Awaitable, Callable
from typing import Any

Receive = Callable[[], Awaitable[dict[str, Any]]]


class BodyTooLarge(Exception):
    pass


class ClientDisconnected(Exception):
    pass


async def read_limited_body(receive: Receive, limit: int) -> bytes:
    if limit < 0:
        raise ValueError("limit must be non-negative")

    collected = bytearray()
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            raise ClientDisconnected
        if message["type"] != "http.request":
            raise RuntimeError("expected an HTTP request body event")

        chunk = message.get("body", b"")
        if len(chunk) > limit - len(collected):
            raise BodyTooLarge
        collected.extend(chunk)

        if not message.get("more_body", False):
            return bytes(collected)
```

Theo ASGI, server đã xử lý transfer coding; ứng dụng nhận `body` dạng byte và dùng `more_body` để biết còn phần tiếp theo hay không. Helper đếm tổng byte qua nhiều event, kể cả khi không có `Content-Length`. [ASGI: Request receive event](https://asgi.readthedocs.io/en/stable/specs/www.html#request-receive-event)

Điểm tích hợp phải tuân theo các điều kiện:

- Gọi helper trước khi parser hay middleware khác thu body không giới hạn.
- Chỉ xử lý nghiệp vụ sau khi helper nhận xong và trả thành công.
- Ánh xạ `BodyTooLarge` thành `413` nếu chưa bắt đầu response; không gửi lại status mới sau khi response đã bắt đầu.
- Với `ClientDisconnected`, dọn tài nguyên và dừng; không tiếp tục tác dụng phụ chỉ để tạo một response không còn người nhận.
- Không cho một thành phần khác đọc lại cùng `receive` như thể body vẫn còn nguyên. Nếu cần middleware, dùng giải pháp tương thích framework và kiểm chứng cơ chế truyền/replay body.

Helper không giải nén body và không kiểm tra schema. Nó không bảo đảm bộ nhớ toàn request bằng `limit`: event hiện tại đã được server cấp phát và việc đổi `bytearray` sang `bytes` tạo bản sao. Với body nhỏ, việc thu có giới hạn trước khi parse giúp hợp đồng rõ ràng; với upload lớn, cần thiết kế streaming tới nơi lưu trữ có hạn mức riêng.

Helper cũng không có timeout nhận body. Trong triển khai cần kết hợp kiểm soát đầu vào của proxy/server và deadline ứng dụng phù hợp. Không thêm vòng đọc vô hạn sau khi vượt trần. Việc kết thúc hoặc tái sử dụng kết nối sau từ chối là trách nhiệm phối hợp của giao thức server, framework và proxy.

## 9. Kiểm chứng bằng dữ liệu nhỏ, hữu hạn

### 9.1. Fixture trong tiến trình cho giới hạn byte

Đặt đoạn sau cùng module kiểm tra với `read_limited_body`. Nó chỉ định nghĩa kiểm tra, không mở socket, không tạo tác vụ nền, không đợi đồng hồ và không cần dữ liệu lớn. Mỗi body tối đa chín byte:

```python
from collections import deque


def receive_from(chunks: list[bytes]):
    events = deque(
        {
            "type": "http.request",
            "body": chunk,
            "more_body": index < len(chunks) - 1,
        }
        for index, chunk in enumerate(chunks)
    )
    if not events:
        events.append({"type": "http.request", "body": b""})

    async def receive():
        if not events:
            raise AssertionError("fixture exhausted")
        return events.popleft()

    return receive


async def check_small_bodies():
    assert await read_limited_body(receive_from([]), 8) == b""
    assert await read_limited_body(receive_from([b"ab", b"c"]), 8) == b"abc"
    assert await read_limited_body(receive_from([b"abcd", b"efgh"]), 8) == b"abcdefgh"

    try:
        await read_limited_body(receive_from([b"abcd", b"efghi"]), 8)
    except BodyTooLarge:
        pass
    else:
        raise AssertionError("expected BodyTooLarge")

    async def disconnected():
        return {"type": "http.disconnect"}

    try:
        await read_limited_body(disconnected, 8)
    except ClientDisconnected:
        pass
    else:
        raise AssertionError("expected ClientDisconnected")
```

Các điều kiện được mô tả ở đây chứng minh ranh giới của helper khi được đưa vào bộ kiểm tra, không chứng minh hành vi mạng của Nginx hay server. Chia một body nhỏ thành nhiều event chỉ kiểm tra phép cộng byte, không mô phỏng tấn công hoặc tốc độ truyền.

### 9.2. Ma trận kiểm tra cần ghi trong dự án

| Hạng mục | Kiểm tra hữu hạn, không tạo tải | Kết quả cần xác định |
|---|---|---|
| Body | Dữ liệu rỗng, dưới trần, bằng trần, hơn trần một byte với trần thử rất nhỏ | Bao hàm ranh giới và lỗi vượt trần đúng |
| Phân mảnh body | Cùng dữ liệu nhỏ chia một hoặc vài event | Tổng byte không phụ thuộc số event |
| Disconnect | Event giả báo đóng kết nối | Nhánh xử lý dừng, cleanup được gọi |
| Deadline | Dùng dependency giả trả kết quả hoặc phát lỗi hết hạn có kiểu rõ ràng | Adapter HTTP ánh xạ lỗi đúng, không nuốt hủy |
| Cleanup | Tài nguyên giả ghi nhận acquire/release | Không bỏ sót giải phóng ở nhánh lỗi |
| Side effect | Repository giả có bộ đếm lời gọi | Không gọi nghiệp vụ sau khi đọc body thất bại |
| Cấu hình | Đối chiếu manifest và cấu hình hiệu lực theo phiên bản | Đúng đơn vị, đúng scope, đúng loại worker |
| Logging | Event lỗi giả với mã request tổng hợp | Nhận diện tầng từ chối, không ghi body nhạy cảm |

Một dependency giả phát lỗi không chứng minh đồng hồ thật đã hủy được task. Kiểm tra sự hủy thực sự và hành vi socket là lớp kiểm chứng khác, cần môi trường được phép và thiết kế riêng. Bài này không yêu cầu thực thi bài học hay thử hành vi chậm trên dịch vụ.

### 9.3. Điều mà unit test không thay thế được

Kiểm tra trong tiến trình không bao phủ TLS, timeout của load balancer, bộ đệm Nginx, quyền thư mục tạm, loại HTTP parser hay behavior của worker adapter. Trước phát hành, hồ sơ nghiệm thu phải nêu bằng chứng tương ứng với từng tầng. Không lấy một test helper thành công làm bằng chứng rằng toàn bộ hệ thống đã giới hạn body và deadline đúng.

Không cần tăng kích thước fixture lên hàng megabyte để kiểm tra phép so sánh giới hạn. Hãy giảm trần thử xuống vài byte, giữ cùng quan hệ dưới/bằng/trên trần. Với mã ánh xạ timeout, dùng lỗi giả thay vì đặt một request chờ lâu chỉ để quan sát gateway đóng nó.

## 10. Vận hành và vòng đời máy chủ

### 10.1. Ghi nhận đủ để biết ai đã từ chối

Một bản ghi kết quả nên có: request/trace ID, route mẫu, tầng phát sinh lỗi, lý do hữu hạn, status nếu đã gửi, thời gian đã dùng, giới hạn đang áp dụng và số byte đã quan sát nếu có. Dùng route mẫu như `/items/{id}` để tránh nhãn metric tăng vô hạn theo từng ID.

Không ghi toàn bộ body, token, cookie hoặc nội dung file. Với request bị chặn ở proxy, ứng dụng có thể không hề thấy nó, nên log ứng dụng trống không chứng minh không có lỗi. Hãy liên kết log proxy và log ứng dụng bằng mã định danh theo chính sách tin cậy của hệ thống.

Các tín hiệu hữu ích:

- Số lần từ chối theo lý do: vượt body, lỗi parse, cạn ngân sách phụ thuộc, hết deadline ứng dụng.
- Phân bố thời gian theo giai đoạn, thời gian chờ pool và số request chưa hoàn tất khi dừng.
- Kết nối rảnh so với kết nối đang dùng, tỷ lệ tái sử dụng và lỗi khi lấy kết nối từ pool.
- Bộ nhớ tiến trình và dung lượng file tạm trong phạm vi vận hành bình thường.

Đừng tự động tăng timeout hoặc trần body chỉ vì một biểu đồ lỗi tăng. Trước hết xác định yêu cầu hợp lệ có thay đổi không, route nào bị ảnh hưởng và giới hạn phát sinh ở đâu.

### 10.2. Gắn các chính sách với vòng đời máy chủ

Khi dừng dịch vụ:

1. Ngừng đưa công việc mới vào instance theo cơ chế điều phối đang dùng.
2. Để request đang chạy hoàn tất trong ngân sách dừng mềm có giới hạn.
3. Đảm bảo các nhánh bị hủy giải phóng giao dịch, file và pool.
4. Cho tiến trình thời gian hoàn tất cleanup trước giới hạn cưỡng bức bên ngoài.

Nếu bộ điều phối kết thúc tiến trình trước khi server dùng xong thời gian dừng mềm, việc tăng `graceful_timeout` bên trong không giúp ích. Cần phối hợp ngân sách dừng của cả chuỗi. Công việc dài đã được đưa sang worker nền cần quy trình dừng và tiếp nhận lại riêng, không dựa vào keep-alive của web server.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `413` nhưng không có log handler, rồi chỉ tăng RAM worker | Proxy hoặc middleware đã từ chối trước handler; thêm RAM không đổi trần body | Đối chiếu log proxy với request ID, tìm giới hạn hiệu lực và giữ hoặc sửa trần theo hợp đồng route. |
| Ứng dụng từ chối body nhỏ hơn tài liệu, chỉ sửa trần proxy | Trần theo route, multipart hoặc cấu hình kế thừa khác nhau; client vẫn bị ứng dụng từ chối | Ghi rõ tầng đếm tổng byte hay field/part; đồng bộ đúng cấu hình và kiểm tra bằng fixture 8/9 byte với trần thử 8. |
| Proxy báo upstream timeout và coi handler chắc chắn đã hủy | Connect/read/send có semantics khác nhau; công việc hoặc giao dịch bên trong có thể còn tiếp tục | Xác định giai đoạn trong log, đặt deadline ứng dụng và timeout pool/driver; bổ sung rollback, cleanup và tra cứu kết quả ghi. |
| Worker restart khi xử lý dài và coi đó là response timeout bình thường | Watchdog phát hiện worker im lặng hoặc mã đồng bộ chặn tiến triển; restart ảnh hưởng cả worker | Ghi loại worker trong manifest, tách công việc dài sang hàng đợi và đặt timeout I/O; không dùng watchdog thay deadline từng handler. |
| Lỗi kết nối sau khi rảnh rồi thử lại vô điều kiện mọi lệnh ghi | Pool có thể giữ socket lâu hơn backend hoặc gặp restart/drain; lần trước có thể đã commit | Phối hợp idle timeout hai đầu, kiểm tra chính sách drain và lỗi mạng; lệnh ghi phải có mã chống trùng hoặc truy vấn trạng thái trước khi thử lại. |
| Stream kết thúc dở rồi cố đổi status thành JSON lỗi | Header đã gửi nên không thể tạo response lỗi mới; tài nguyên còn có thể chưa được dọn | Áp dụng quy tắc kết thúc stream của endpoint, cleanup trong nhánh hủy/lỗi và ghi nhận kết quả chưa hoàn tất. |
| Tăng mọi timeout nhưng độ trễ không giảm | Chờ khóa, pool hoặc chuỗi truy vấn vẫn chậm; tăng thời gian chờ chỉ kéo dài giữ tài nguyên | Phân rã thời gian theo giai đoạn, sửa bước nghẽn được xác định và giữ ngân sách tổng hữu hạn; không tiếp tục kéo dài mọi đồng hồ. |

Status không phải bằng chứng duy nhất về nguyên nhân. Một timeout ở các tầng khác nhau có thể tạo status hoặc việc đóng kết nối khác nhau; khi header đã gửi, client còn có thể chỉ thấy response chưa hoàn tất.

## Bài thực hành

Chỉ viết phân tích hoặc đặc tả kiểm tra từ dữ kiện đã cho; không khởi chạy dịch vụ, tạo tải hay thực hiện request chờ lâu.

### Bài 1: Nhận diện đồng hồ

Một nhóm đặt Uvicorn keep-alive là 10 giây và cho rằng mọi HTTP handler tự kết thúc sau 10 giây. Một nhóm khác đặt `proxy_read_timeout` là 4 giây và cho rằng toàn bộ response luôn hoàn tất trước mốc đó.

**Yêu cầu:** Chỉ ra điều sai trong hai kết luận và xác định cơ chế còn thiếu cho một thao tác nghiệp vụ cần ngân sách tổng.

### Bài 2: Đồng bộ giới hạn byte

API công bố body tối đa 64 KiB. Proxy cho 64 KiB, helper endpoint cho 32 KiB. Body thử vô hại có 40 KiB, nhưng bài tập chỉ yêu cầu suy luận, không cần tạo hoặc gửi nó.

**Yêu cầu:** Kết quả kỳ vọng là gì? Cần đổi cấu hình hay đổi hợp đồng? Vì sao không thể kết luận dựa vào proxy đơn lẻ?

### Bài 3: Kết nối và tác dụng phụ

Proxy giữ kết nối upstream rảnh 12 giây, backend giữ 10 giây. Cùng lúc, endpoint tạo phiếu công việc có mã thao tác `op-17` đôi khi có lỗi phản hồi dù giao dịch có thể đã commit.

**Yêu cầu:** Đề xuất hai việc độc lập: một việc cho vòng đời kết nối với giá trị giữ rảnh hữu hạn được nêu rõ và một việc cho tính đúng đắn của lần thử lại `op-17`. Nêu một tình huống mà điều chỉnh keep-alive vẫn chưa đủ.

### Bài 4: Upload và tác vụ nền

Một yêu cầu mới muốn nhập một file CSV tối đa 2 MiB với đúng một file, tối đa hai field văn bản, mỗi field không quá 1 KiB, rồi xử lý nhiều bước sau upload. Kho tạm và hàng đợi bền vững là hai thành phần độc lập; thao tác enqueue có thể thất bại. Đây chỉ là dữ kiện thiết kế, không tạo file hay gửi upload.

**Yêu cầu:** Lập bảng ngắn gồm trần tổng body hữu hạn có dự phòng multipart, giới hạn từng file/field/part, loại dữ liệu được phép, thời gian tiếp nhận hữu hạn và xử lý kho tạm. Chỉ rõ điều kiện được trả `202`, kết quả khi enqueue thất bại và tài nguyên cần được dọn. Không thay trần của API JSON nhỏ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Keep-alive áp dụng lúc kết nối rảnh. Proxy read timeout là kiểm soát chờ đọc upstream theo semantics của proxy. Cả hai không tự đặt deadline tổng cho handler; cần ngân sách ứng dụng và các giới hạn dependency phù hợp.
2. Với cùng loại byte và đường đi đã nêu, ứng dụng từ chối ở trần 32 KiB. Nếu hợp đồng 64 KiB vẫn đúng, sửa trần ứng dụng nhất quán; nếu 32 KiB là chủ ý, cập nhật hợp đồng và cân nhắc chặn sớm ở proxy. Cần kiểm tra từng route, không chỉ cấu hình mặc định.
3. Ví dụ đổi thời gian giữ rảnh ở pool proxy từ 12 xuống 4 giây, nhỏ hơn 10 giây của backend; vẫn cần drain/restart vì backend có thể đóng sớm vì lý do khác. Riêng thao tác ghi dùng `op-17` làm khóa chống trùng hoặc để truy vấn trạng thái trước khi thử lại. Thay đổi keep-alive không giải quyết việc chưa biết commit đã xảy ra hay chưa, nên không cho phép thử lại lệnh ghi tùy ý.
4. Một phương án thiết kế: route upload riêng có tổng body 3 MiB, file tối đa 2 MiB, tối đa ba part gồm một file và hai field tối đa 1 KiB/field; kiểm tra chỉ nhận CSV theo parser/schema dự kiến, không chỉ tin đuôi file. Phần chênh giữa 3 MiB và 2 MiB dành cho field và multipart, không nâng trần file. Đặt ngân sách tiếp nhận tổng 30 giây trong hợp đồng endpoint cùng idle timeout đọc hữu hạn ở tầng đầu vào; không coi idle timeout là tổng 30 giây. Kho tạm có quota, mã công việc và thời hạn xóa. Chỉ trả `202` khi file đã được lưu tham chiếu bền vững và công việc đã enqueue theo cam kết; enqueue thất bại thì chưa báo đã nhận thành công, trả lỗi tạm thời theo hợp đồng và xóa/đánh dấu thu hồi file tạm bằng quy trình tin cậy. Worker nền có hạn mức và trạng thái riêng, không kéo dài vô hạn timeout web.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể xếp mọi giá trị timeout từ client đến database thành một bất đẳng thức duy nhất?
2. `Content-Length` và trần tổng byte thực nhận khác nhau thế nào khi thiết kế bộ đọc ASGI?
3. Nếu tăng `keepalive` trong khối `upstream` Nginx, có đặt được trần tổng số kết nối tới backend không? Vì sao?
4. Điều gì xảy ra nếu một coroutine chặn event loop bằng mã đồng bộ trong khối `asyncio.timeout()`?
5. Vì sao giới hạn body 64 KiB không có nghĩa là mỗi request chỉ dùng 64 KiB bộ nhớ?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Các đồng hồ có mốc bắt đầu, phạm vi, điều kiện tính lại và hành động hết hạn khác nhau. Chỉ so sánh trực tiếp khi chúng đo khoảng công việc tương thích, nếu không một idle timeout có thể bị hiểu sai thành deadline tổng.
2. Header là thông tin độ dài có thể không xuất hiện trên request hợp lệ; bộ đọc ứng dụng cần đếm byte trong các event đã được server phân tích. Cộng dồn thực nhận mới giữ được trần qua nhiều event, không cần tự phân tích framing HTTP.
3. Không. `keepalive` trong `upstream` giới hạn số kết nối rảnh trong cache của mỗi worker, không bao gồm mọi kết nối đang hoạt động; cần chính sách tài nguyên riêng cho toàn hệ thống.
4. Hủy task là cơ chế hợp tác; khi event loop đang bị chặn, timeout không cưỡng bức ngắt đoạn mã đồng bộ ngay. Cần tránh chặn loop và có timeout ở thao tác I/O thực tế, không dựa riêng vào wrapper async.
5. Còn bộ đệm ở các tầng, bản sao byte, dữ liệu sau decode và object sau parse. Vì vậy cần dự trù bộ nhớ với số request hợp lệ đồng thời và loại parser, không chỉ nhân một con số body với số worker.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi timeout đã ghi rõ tầng, đơn vị, mốc bắt đầu và hành động hết hạn.
- [ ] Có deadline tổng tại phần công việc cần kiểm soát, không chỉ idle timeout.
- [ ] Pool, driver và lời gọi API đều có chính sách chờ hữu hạn phù hợp.
- [ ] Phần xử lý hủy, rollback và cleanup được thiết kế; không coi đóng socket là hoàn tác.
- [ ] Keep-alive được xét theo từng cặp, đúng loại worker và giao thức.
- [ ] Body được giới hạn ở đầu vào và ở đường đọc ứng dụng phù hợp; header và schema có chính sách riêng.
- [ ] Upload, streaming và WebSocket không dùng nhầm hợp đồng của API nhỏ.
- [ ] Các fixture ranh giới dùng dữ liệu nhỏ; phạm vi bằng chứng của từng kiểm tra được ghi rõ.
- [ ] Log cho biết tầng từ chối nhưng không chứa nội dung nhạy cảm.
- [ ] Cấu hình, phiên bản, chính sách dừng và cách hoàn nguyên thay đổi được lưu cùng bản phát hành.

## Kết luận

Timeout giới hạn việc chờ; keep-alive quyết định giữ kết nối rảnh để tái sử dụng; giới hạn kích thước quyết định lượng dữ liệu được chấp nhận. Thiết kế đúng cần gắn từng cơ chế với một tầng và một phạm vi rõ ràng, sau đó phối hợp chúng theo hợp đồng của endpoint.

Với ứng dụng Python, không nên giao toàn bộ trách nhiệm cho một cờ của máy chủ. Proxy kiểm soát biên HTTP, server quản lý kết nối và worker, ứng dụng quản lý ngân sách nghiệp vụ và dữ liệu, còn driver/database phải kiểm soát công việc thực tế phía sau request.

## Tài liệu tham khảo

- [Nginx: HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — Tra cứu `client_header_timeout`, `client_body_timeout`, `client_max_body_size`, `keepalive_timeout` và phạm vi cấu hình.
- [Nginx: HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — Tra cứu connect/read/send timeout và buffering trên đường proxy tới backend.
- [Nginx: Upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive) — Phân biệt cache kết nối rảnh theo worker với trần tổng kết nối và xem timeout giữ rảnh của pool.
- [Uvicorn: Settings](https://uvicorn.dev/settings/) — Đối chiếu cờ keep-alive, dừng mềm, h11 và WebSocket theo phiên bản server sử dụng.
- [Python 3.11: asyncio timeouts](https://docs.python.org/3.11/library/asyncio-task.html#timeouts) — Tra cứu deadline hợp tác, chuyển đổi lỗi hết hạn và quan hệ với hủy task.
- [Flask: Configuration Handling](https://flask.palletsprojects.com/en/stable/config/#MAX_CONTENT_LENGTH) — Tra cứu giới hạn tổng body và các khóa giới hạn multipart của sản phẩm WSGI.
