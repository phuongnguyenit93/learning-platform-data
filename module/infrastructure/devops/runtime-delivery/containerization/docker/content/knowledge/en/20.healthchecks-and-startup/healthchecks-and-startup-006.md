# Chờ phụ thuộc và thử lại kết nối ở phía ứng dụng

## 1. Khởi động đúng thứ tự chưa chắc hệ thống đã sẵn sàng

Trong Docker, một ứng dụng web có thể phụ thuộc vào cơ sở dữ liệu, hàng đợi, bộ nhớ đệm hoặc API khác. Khi khởi động nhiều container cùng lúc, các tiến trình **không nhất thiết sẵn sàng phục vụ ngay sau khi container chuyển sang trạng thái running**.

Ví dụ:

1. Docker khởi động container PostgreSQL.
2. PostgreSQL cần thời gian mở dữ liệu, replay log, khôi phục sau sự cố hoặc nhận cấu hình.
3. Docker khởi động container API.
4. API thử kết nối database một lần, nhận `connection refused` rồi thoát.
5. Một lúc sau database đã sẵn sàng, nhưng API đã thất bại dù toàn bộ hạ tầng vẫn hoạt động.

Thay đổi thứ tự chạy container **không loại bỏ hoàn toàn** sự cố này. Ngay cả khi API đã chạy được nhiều giờ, database vẫn có thể tái khởi động, bị chuyển leader, tạm mất mạng hoặc giới hạn kết nối. Ứng dụng cần **khả năng phục hồi kết nối tại runtime**, không chỉ một mẹo chờ lúc startup.

```mermaid
sequenceDiagram
    participant D as Dependency
    participant A as Application
    participant O as Docker/Compose
    O->>D: Start container
    O->>A: Start container
    A->>D: Kết nối / kiểm tra readiness
    D-->>A: Chưa sẵn sàng (refused / 503)
    A->>A: Giữ trạng thái chưa ready, backoff + jitter
    A->>D: Thử lại với timeout
    D-->>A: Chưa sẵn sàng
    A->>A: Chờ có giới hạn
    D->>D: Khởi tạo hoàn tất
    A->>D: Thử lại
    D-->>A: Thành công
    A->>A: Khởi tạo tài nguyên và trở thành ready
```

**Mục tiêu:** phân biệt container start, liveness, readiness và dependency readiness; thiết kế retry phía ứng dụng có thời hạn, phân loại lỗi và độ trễ phù hợp; hiểu vai trò `depends_on`/`HEALTHCHECK`; thực hành một dependency sẵn sàng chậm; đồng thời tránh các lỗi retry vô hạn, retry storm và ghi dữ liệu lặp.

## 2. Bốn trạng thái cần phân biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ | Điều không bảo đảm |
|---|---|---|---|
| **Container running** | Process chính đã chạy chưa? | `docker ps` báo `Up` | HTTP server hoặc database đã nhận request |
| **Liveness** | Tiến trình có còn sống/đang tiến triển đủ để tiếp tục chạy không? | Endpoint `/live` trả 200 | Mọi dependency đã sẵn sàng |
| **Readiness** | Instance này đã có thể phục vụ **loại request dự định** chưa? | `/ready` kiểm tra điều kiện nhận traffic | Sẽ luôn ready trong tương lai |
| **Dependency readiness** | Service phụ thuộc đã đạt điều kiện cần cho use case chưa? | DB kết nối được, schema phù hợp, truy vấn tối thiểu thành công | Mọi thao tác nghiệp vụ tương lai đều thành công |

Docker Engine có trạng thái container như `created`, `running`, `exited`; nếu được cấu hình healthcheck, Engine còn quan sát trạng thái sức khỏe như `starting`, `healthy`, `unhealthy`. **Container có thể đang running nhưng unhealthy**.

Trong ứng dụng phân tán, readiness có thể **thay đổi theo thời gian**: lúc đầu chưa sẵn sàng, sau đó sẵn sàng, rồi tạm mất readiness khi phụ thuộc quan trọng bị gián đoạn. Thiết kế cần xác định điều kiện nào làm instance không nhận traffic, điều kiện nào thực sự cần khởi động lại process.

### 2.1. TCP mở chưa chắc nghiệp vụ đã sẵn sàng

Giả sử database đã mở TCP port 5432. Một lệnh kiểm tra TCP có thể thành công, nhưng ứng dụng vẫn lỗi vì:

- DB đang khôi phục, chưa cho phép ghi hoặc chưa hoàn tất quá trình chọn primary.
- Tài khoản chưa được cấp quyền truy cập database/schema cần thiết.
- Migration/schema mà phiên bản API mới yêu cầu chưa hoàn tất.
- Connection pool khởi tạo được nhưng truy vấn đầu tiên thất bại.
- Một endpoint phụ thuộc API khác vẫn trả `503 Service Unavailable`.

Do đó probe phải phù hợp **mức readiness của dependency**. Không nên coi việc `nc -z db 5432` thành công là bằng chứng đầy đủ rằng nghiệp vụ có thể xử lý.

### 2.2. Liveness không nên luôn phụ thuộc readiness của mọi dịch vụ khác

Nếu `/live` gọi database và chuyển sang thất bại mỗi khi database chậm, một hệ thống tự khởi động lại container theo liveness có thể tạo vòng lặp restart, gây thêm tải đúng lúc database đang gặp sự cố.

Thông thường:

- **Liveness:** đánh giá tiến trình có kẹt/hỏng cần khởi động lại không, nên tránh probe sâu và phụ thuộc mạng nếu không thực sự cần.
- **Readiness:** đánh giá có thể phục vụ traffic của instance này không; có thể tính tới dependency **bắt buộc**.
- **Startup check:** có thể chấp nhận thời gian khởi tạo ban đầu dài hơn, nhưng phải có ngưỡng thất bại và hành vi rõ ràng.

Không có một định nghĩa readiness đúng cho mọi ứng dụng: API chỉ đọc có thể còn phục vụ dù queue ngừng; chức năng thanh toán có thể phải ngừng nhận yêu cầu nếu DB không khả dụng.

## 3. Ba cách “chờ phụ thuộc” và vai trò của từng cách

### 3.1. Trì hoãn bằng thời gian cố định

```bash
# Ví dụ chống chỉ định khi dùng làm cơ chế chính.
sh -c 'sleep 10; exec ./app'
```

`sleep 10` không biết dependency đã ready chưa. Trên máy nhanh có thể lãng phí 10 giây; trên máy chậm, database có thể cần 30 giây và ứng dụng vẫn lỗi. Đây không phải kiểm tra trạng thái.

### 3.2. Chờ từ entrypoint/script

Một script kiểu `wait-for-it` hoặc vòng lặp kiểm tra TCP trước khi chạy process có thể giúp một số workflow đơn giản. Nhưng:

- TCP connect không chứng minh schema, quyền hoặc nghiệp vụ đã sẵn sàng.
- Nếu chỉ chạy **một lần trước khi start**, lỗi mất kết nối sau này vẫn chưa được xử lý.
- Script chờ vô hạn có thể che lỗi cấu hình vĩnh viễn.
- Script không dùng `exec` có thể ảnh hưởng signal forwarding, shutdown và việc container exit.

Có thể dùng script chờ như biện pháp **bổ trợ**, không thay thế logic chịu lỗi tại ứng dụng.

### 3.3. Retry và quản lý readiness ở chính ứng dụng

Cách bền vững hơn là để ứng dụng biết **dependency nào bắt buộc**, phép kiểm tra nào đủ ý nghĩa, timeout nào phù hợp, lỗi nào có thể thử lại và khi nào nên báo readiness false hoặc kết thúc startup với mã lỗi rõ ràng.

Ví dụ một API có thể:

1. Đọc cấu hình và kiểm tra tính hợp lệ, **fail fast** nếu thiếu secret/URL hoặc sai cú pháp.
2. Bắt đầu khởi tạo connection pool.
3. Thử kết nối DB có **timeout cho mỗi lần thử**.
4. Nếu lỗi tạm thời, thử lại với **exponential backoff + jitter** và một **deadline tổng**.
5. Khi kết nối và kiểm tra điều kiện sẵn sàng thành công, bật readiness.
6. Nếu đến deadline vẫn không sẵn sàng, ghi lý do và kết thúc với mã lỗi khác 0 hoặc tiếp tục ở trạng thái không ready theo kiến trúc đã chọn.
7. Trong runtime, xử lý mất kết nối bằng cơ chế reconnect, pool validation và retry phù hợp cho từng loại operation.

Hai hành vi ở bước 6 đều có thể hợp lý: một batch job không thể làm việc nếu thiếu DB có thể exit; một API có thể vẫn nghe `/live`, báo `/ready = 503` và chờ phụ thuộc quay lại. Quyết định phụ thuộc SLO, orchestration, traffic và giới hạn thời gian khởi động.

## 4. Docker `HEALTHCHECK` và Compose `depends_on` giải quyết phần nào?

Dockerfile cho phép khai báo healthcheck; Docker Compose cũng cho phép khai báo trong service:

```dockerfile
# Chỉ là cú pháp minh họa; image phải có công cụ check thật sự.
HEALTHCHECK --interval=5s --timeout=2s --start-period=15s --retries=3 \
  CMD /app/check-ready || exit 1
```

Engine chạy probe theo lịch và cập nhật trạng thái `starting`/`healthy`/`unhealthy` theo kết quả. `start-period` cung cấp khoảng dung thứ cho những thất bại khởi động sớm theo ngữ nghĩa healthcheck; **không phải lệnh buộc Docker trì hoãn chạy process**.

Compose có thể chờ dependency healthy khi **tạo/khởi động các service được phụ thuộc**:

```yaml
services:
  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy

  db:
    image: example/db:1
    healthcheck:
      test: ["CMD", "/app/check-db-ready"]
      interval: 5s
      timeout: 2s
      retries: 8
      start_period: 15s
```

Đây là **ví dụ cấu trúc**, không thể chạy nguyên văn vì các image và đường dẫn `/app/check-db-ready` chỉ là placeholder.

### 4.1. `service_started` và `service_healthy`

| Cơ chế | Khi nào dependency được coi là đạt điều kiện? | Giới hạn quan trọng |
|---|---|---|
| `depends_on` dạng ngắn | Service phụ thuộc đã được start theo thứ tự Compose | Không bảo đảm đã đáp ứng readiness của ứng dụng |
| `condition: service_started` | Container dependency đã được start | Không chứng minh port/truy vấn đã ready |
| `condition: service_healthy` | Dependency có healthcheck và được đánh dấu healthy | Chỉ là điều kiện tại thời điểm chờ; có thể mất healthy về sau |
| Retry phía ứng dụng | Theo kết quả kiểm tra/kết nối thực và policy ứng dụng | Phải tự thiết kế timeout, backoff, error handling |

`depends_on` không phải hệ thống phục hồi kết nối trong runtime. Sau khi API đã khởi động, database có thể tái khởi động hoặc chuyển leader; API vẫn phải biết phát hiện kết nối hỏng và tái kết nối.

### 4.2. `unhealthy` không đồng nghĩa Docker Engine tự restart

Đối với container Docker thông thường, healthcheck báo `unhealthy` **không tự động khiến Docker Engine khởi động lại container**. Các restart policy như `on-failure`, `always`, `unless-stopped` chủ yếu phản ứng theo **vòng đời process/container**, không phải chuyển trạng thái healthcheck một cách tổng quát.

Một orchestrator có thể có hành vi khác, nhưng phải kiểm tra cơ chế thật của nền tảng. Không xây thiết kế dựa trên giả định “healthcheck thất bại thì Docker sẽ tự chữa bằng restart”.

### 4.3. Vấn đề ngay cả khi `service_healthy` hoạt động

Giả sử Compose đợi DB healthy rồi mới start API. Ngay sau đó DB bị restart, mạng gián đoạn hoặc credential bị rotate. Tại thời điểm API mở kết nối, DB lại không dùng được. Đây là một **race condition không tránh hết bằng thứ tự khởi động**.

Do vậy **Compose gate và application retry có thể phối hợp, nhưng không thay thế nhau**:

- Gate giúp giảm lỗi ban đầu và làm pipeline dễ đọc.
- Retry giúp chịu các sự cố tạm thời cả ở startup lẫn runtime.
- Readiness giúp hệ thống phân phối traffic biết instance có thể phục vụ hay không.

## 5. Phân loại lỗi: khi nào nên thử lại?

Một chính sách retry tốt không bắt mọi exception rồi ngủ vô hạn. Phân loại đúng giúp tránh tăng tải vô ích hoặc che lỗi cấu hình.

| Hiện tượng | Đánh giá ban đầu | Hành vi khuyến nghị |
|---|---|---|
| `Connection refused` khi dependency đang boot | Có thể tạm thời | Retry có backoff và giới hạn tổng |
| Timeout kết nối/đọc | Có thể tạm thời, cần điều tra tải | Retry giới hạn; xem timeout và concurrency |
| DNS chưa có bản ghi lúc service mới start | Có thể tạm thời trong môi trường discovery | Retry có deadline; kiểm tra hostname/network |
| HTTP `503`/`502`/`504` | Thường là lỗi phụ thuộc tạm thời | Retry có giới hạn; tôn trọng `Retry-After` nếu được cung cấp |
| HTTP `429 Too Many Requests` | Bị rate limit | Backoff và `Retry-After`, giảm tốc độ request |
| HTTP `500` | Có thể tạm thời nhưng cũng có thể là bug | Retry có kiểm soát; xem contract/idempotency và log |
| HTTP `400`/`404` do sai endpoint | Thường là lỗi client hoặc cấu hình | Fail fast hoặc sửa cấu hình, không retry mù quáng |
| HTTP `401`/`403` | Authentication/authorization | Làm mới credential theo cơ chế được hỗ trợ hoặc báo lỗi; không lặp vô hạn |
| TLS certificate invalid | Sai trust/hostname hoặc hết hạn chứng chỉ | Fail fast và sửa trust/cert; không tắt xác minh TLS |
| Database schema version không tương thích | Lỗi triển khai/migration | Không lặp kết nối như thể network sẽ tự sửa schema |
| Hết connection pool, lỗi quá tải | Có thể tạm thời nhưng retry tăng tải | Hạn chế concurrency, backoff, circuit breaker |
| Dữ liệu không tồn tại thật sự | Lỗi nghiệp vụ/đầu vào | Không retry trừ khi contract quy định eventual consistency |

**Lưu ý:** bảng trên là hướng dẫn khởi đầu. Ví dụ DNS `NXDOMAIN` do gõ sai tên service sẽ **không tự biến mất nhờ retry**; HTTP 404 có thể là trạng thái tạm trong một API eventual consistency đặc thù. Phải dựa vào contract của dependency.

### 5.1. Truy vấn kiểm tra readiness khác request nghiệp vụ

Phép thử `SELECT 1` có thể xác nhận DB trả lời truy vấn tối thiểu; nó chưa chắc bảo đảm database ở đúng role, schema migration hoàn tất hoặc giao dịch nghiệp vụ thành công. Readiness nên phản ánh điều kiện cần thiết **và đủ thực dụng** cho kiểu traffic sẽ nhận, tránh một probe quá nặng làm DB chịu thêm tải.

Một số operation trong runtime không an toàn nếu tự động retry:

- **GET/read-only** thường dễ retry hơn, nhưng vẫn phải quan tâm stale data, rate limit và timeout.
- **POST chuyển tiền hoặc tạo đơn hàng** có thể đã được server thực thi dù client bị timeout. Gửi lại mù quáng sẽ tạo giao dịch trùng.
- **Transaction database** có thể yêu cầu rollback và tạo transaction mới theo contract.

Với request có tác dụng phụ, cần **idempotency key**, unique constraint, transactional outbox hoặc cơ chế deduplication phù hợp trước khi tự động retry. Retry một **kết nối lúc startup** và retry một **giao dịch đã phát đi** là hai vấn đề an toàn dữ liệu khác nhau.

## 6. Thiết kế retry có giới hạn: timeout, backoff và jitter

### 6.1. Timeout cho từng attempt

Nếu một lần kết nối có thể treo hàng phút, việc thiết kế backoff bên ngoài không giúp ứng dụng khởi động đúng hạn. Mỗi attempt cần giới hạn thích hợp:

- **Connect timeout:** thời gian chờ thiết lập kết nối.
- **Read/response timeout:** thời gian chờ dependency trả lời.
- **Operation timeout:** giới hạn thời gian xử lý toàn bộ một operation nếu client/library hỗ trợ.

Các timeout cần tính đến DNS lookup, TLS handshake, connection pool và toàn bộ request lifecycle. API client/library khác nhau có semantics timeout khác nhau; không nên mặc định một thông số `timeout=2` bao phủ mọi bước.

### 6.2. Exponential backoff

Thay vì thử mỗi vài mili-giây và làm dependency đang phục hồi càng quá tải, tăng khoảng chờ:

\[
d_n=\min(d_{\max},\,d_0\cdot 2^{n-1})
\]

Với `d0 = 0,5 s` và `dmax = 4 s`:

| Lần thất bại | Thời gian chờ cơ sở có trần |
|---|---:|
| 1 | 0,5 s |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 trở đi | 4 s |

Tăng dần và có trần sẽ giảm mật độ request khi dependency chưa sẵn sàng. Tuy nhiên, nếu hàng trăm container **khởi động đồng thời và chờ đúng cùng các mốc 0,5/1/2/4 giây**, chúng có thể tạo **retry storm**.

### 6.3. Jitter để tránh đồng bộ retry

Một cách phổ biến là **full jitter**: lấy thời gian chờ ngẫu nhiên trong khoảng từ 0 đến giá trị backoff cơ sở:

\[
\text{sleep}_n \sim U(0,\,d_n)
\]

Nhờ đó các instance không cùng thử lại đúng một thời điểm. Đối với hệ thống thật, có thể dùng bounded jitter với mức chờ tối thiểu để tránh một chuỗi retry quá dày, và cân nhắc `Retry-After`/rate limit của server.

### 6.4. Deadline tổng và retry budget

Không nên chỉ viết `while true` rồi đợi vô hạn. Hãy đặt một **deadline tổng** cho startup (ví dụ 40 giây trong lab), ngoài timeout của từng attempt.

Hết deadline thì ứng dụng phải có hành vi xác định:

- Log rõ dependency, lỗi cuối và thời gian đã dùng.
- Kết thúc với mã lỗi khác 0 để quy trình điều phối nhận diện thất bại; **hoặc**
- Duy trì process với readiness false và tiếp tục nền theo chính sách đã định.

Khi tải lớn, còn cần retry budget để ngăn hàng chục tầng microservices cùng nhân số request. Một request từ người dùng không nên bị retry ở quá nhiều tầng khác nhau cho cùng một lỗi.

### 6.5. Dùng đồng hồ monotonic

Đo deadline bằng thời gian **monotonic** thay vì thời gian lịch có thể được đồng bộ lại bởi NTP. Một lần đồng hồ hệ thống nhảy không nên làm retry chạy vô hạn hoặc kết thúc quá sớm.

## 7. Thực hành: dependency mở cổng trước, trở thành ready sau

Lab tạo hai service Python bằng thư viện chuẩn, không cần database thật, không cần Internet ở runtime và không cần thư viện `requests`. Một HTTP server **khởi động ngay nhưng trả 503 cho `/ready` trong 12 giây đầu**, còn client liên tục thử lại với timeout, exponential backoff và jitter.

Mục đích:

1. Chứng minh **process running chưa đồng nghĩa readiness**.
2. Quan sát Compose `depends_on: service_started` không chờ readiness.
3. Xác minh application-side retry vượt qua giai đoạn dependency chưa sẵn sàng.
4. So sánh kết quả với `condition: service_healthy`.
5. Đọc trạng thái healthcheck và log để phân biệt lỗi mạng với HTTP 503.

Cần Docker Engine, plugin `docker compose` và quyền pull image Python nếu chưa có. Các bước chỉ sử dụng tài nguyên lab. Trước khi chạy, kiểm tra thư mục project và tên project Compose để không ảnh hưởng ứng dụng khác.

### 7.1. Cấu trúc thư mục

```text
retry-lab/
├── Dockerfile
├── dependency.py
├── client.py
└── compose.yaml
```

Không cần khai báo `ports:`: cả hai service giao tiếp bằng tên `dependency` trên network mặc định của Compose. Container client chỉ là **bài kiểm tra startup một lần**, không phải một HTTP server production.

### 7.2. Dockerfile dùng chung

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY dependency.py client.py /app/
RUN addgroup -S app && adduser -S -G app app
USER app
```

Image dùng Python để phục vụ HTTP và gọi HTTP; service command được chọn trong Compose. User không phải root có thể mở port 8080. Tag base image dùng trong lab để dễ thực hành; production nên pin digest đã xác minh và có quy trình cập nhật image.

### 7.3. Dependency: liveness có ngay, readiness đến trễ

Nội dung `dependency.py`:

```python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

started_at = time.monotonic()
ready_after = float(os.environ.get("READY_AFTER_SECONDS", "12"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status, payload = 200, b"ALIVE\n"
        elif self.path == "/ready":
            if time.monotonic() - started_at >= ready_after:
                status, payload = 200, b"READY\n"
            else:
                status, payload = 503, b"NOT_READY\n"
        else:
            status, payload = 404, b"NOT_FOUND\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


print(
    f"Listening on 0.0.0.0:8080; ready in {ready_after}s",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Server luôn mở TCP port 8080 từ sớm và có endpoint `/live` trả HTTP 200. Nhưng `/ready` trả HTTP 503 cho tới khi đã trôi qua ít nhất `READY_AFTER_SECONDS` giây theo đồng hồ monotonic. Như vậy thí nghiệm cố ý tạo tình huống **“TCP kết nối thành công nhưng dependency chưa ready”**.

### 7.4. Client: retry có deadline, exponential backoff và jitter

Nội dung `client.py`:

```python
import os
import random
import sys
import time
import urllib.error
import urllib.request

url = os.environ.get(
    "DEPENDENCY_URL", "http://dependency:8080/ready"
)
budget = float(os.environ.get("STARTUP_TIMEOUT_SECONDS", "40"))

if budget <= 0:
    print("Invalid STARTUP_TIMEOUT_SECONDS", flush=True)
    sys.exit(2)

deadline = time.monotonic() + budget
attempt = 0

while True:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        print("Startup deadline exceeded", flush=True)
        sys.exit(1)

    attempt += 1
    try:
        with urllib.request.urlopen(
            url, timeout=min(2.0, remaining)
        ) as response:
            payload = response.read(32).decode().strip()
            if response.status == 200 and payload == "READY":
                print(
                    f"Dependency ready after attempt {attempt}",
                    flush=True,
                )
                sys.exit(0)
            print(
                f"Unexpected response: {response.status} {payload}",
                flush=True,
            )
            sys.exit(2)

    except urllib.error.HTTPError as exc:
        if exc.code not in (429, 500, 502, 503, 504):
            print(f"Permanent HTTP error: {exc.code}", flush=True)
            sys.exit(2)
        reason = f"HTTP {exc.code}"

    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Lab: giới hạn tổng bằng deadline.
        # Production: phân loại thêm DNS/TLS/config để fail fast.
        reason = f"{type(exc).__name__}: {exc}"

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        print(f"Deadline exceeded; last error: {reason}", flush=True)
        sys.exit(1)

    ceiling = min(4.0, 0.5 * (2 ** min(attempt - 1, 5)))
    pause = min(remaining, max(0.1, random.uniform(0, ceiling)))
    print(
        f"Attempt {attempt}: {reason}; retry in {pause:.2f}s",
        flush=True,
    )
    time.sleep(pause)
```

Giải thích các chi tiết quan trọng:

- `urlopen(..., timeout=min(2.0, remaining))` giới hạn thời gian chờ cho từng HTTP request trong ví dụ; với production cần xem semantics timeout thực của HTTP/DB client.
- HTTP 503 được coi là lỗi tạm thời. HTTP 401/403/404 không bị retry vô hạn; chúng đi đến nhánh thất bại rõ ràng.
- `time.monotonic()` xác định **deadline tổng**; không có vòng chờ vô hạn.
- `ceiling` tăng theo exponential backoff nhưng không vượt 4 giây.
- `random.uniform` thêm jitter; `max(0.1, ...)` tạo mức chờ tối thiểu để tránh spin quá sát.
- Mã thoát **0** nghĩa là client xác nhận dependency ready; **1** nghĩa là hết thời hạn; **2** nghĩa là lỗi không được xem là tạm thời.

Đây là **client minh họa startup**, không phải HTTP client production hoàn chỉnh. Với hệ thống thật còn cần xử lý `Retry-After`, TLS/certificate, phân loại DNS, logging/metrics, retry budget, cancellation/shutdown và connection pooling.

### 7.5. Compose: cố ý chỉ chờ container được start

File `compose.yaml`:

```yaml
services:
  dependency:
    build: .
    command: ["python", "-u", "/app/dependency.py"]
    environment:
      READY_AFTER_SECONDS: "12"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 2s
      timeout: 2s
      retries: 10
      start_period: 2s

  client:
    build: .
    command: ["python", "-u", "/app/client.py"]
    environment:
      DEPENDENCY_URL: "http://dependency:8080/ready"
      STARTUP_TIMEOUT_SECONDS: "40"
    depends_on:
      dependency:
        condition: service_started
```

Ở đây:

1. Compose tạo network chung cho project; client tìm dependency bằng DNS name `dependency` và port nội bộ `8080`.
2. `service_started` đảm bảo điều kiện start container, **không đợi `/ready` trả 200**.
3. Probe healthcheck gọi `/ready` **bên trong container dependency**. Khi HTTP 503, Python ném `HTTPError` nên lệnh trả exit code khác 0; khi HTTP 200, probe thành công.
4. `start_period` giúp xử lý các thất bại ban đầu theo chính sách healthcheck; nó không cấm client chạy trong thời gian đó.
5. Client tự retry các lỗi `connection refused` nếu server chưa mở cổng và `HTTP 503` nếu server mở cổng nhưng chưa ready.
6. Không dùng `ports:` vì kết nối chỉ cần diễn ra giữa các service trong network Compose.

### 7.6. Chạy và quan sát

Tại thư mục `retry-lab`:

```bash
docker compose config
docker compose up --build -d
docker compose ps -a
docker compose logs client dependency
```

Kỳ vọng:

- Ngay sau khi chạy, dependency container có thể ở `starting`; `/ready` chưa chấp nhận request.
- Client có các dòng `Attempt N: HTTP 503` hoặc lỗi kết nối tạm thời, với thời gian retry khác nhau do jitter.
- Sau khoảng 12 giây từ khi dependency process chạy, `/ready` bắt đầu trả 200 và client in `Dependency ready after attempt N`.
- Client **kết thúc exit code 0** vì đây là chương trình kiểm tra startup một lần; dependency server vẫn chạy. Container client không tự trở thành một service web duy trì lâu dài.

Kiểm tra health và exit code bằng:

```bash
docker compose ps -a

# Lấy container ID dependency trong project Compose này.
docker compose ps -q dependency

# Với POSIX shell:
docker inspect "$(docker compose ps -q dependency)" \
  --format 'Health={{.State.Health.Status}}'

docker compose logs --tail=50 client dependency
```

Nếu client chạy quá sớm so với việc tạo DNS hoặc dependency server mở port, nó có thể ghi lỗi kết nối trong vài lần đầu; đó là hành vi mà retry được thiết kế để xử lý. Nếu client bị timeout hoặc thất bại vĩnh viễn, đọc log và kiểm tra network, endpoint, listener và trạng thái dependency.

**Dọn tài nguyên lab:**

```bash
docker compose down
```

Chỉ chạy trong đúng thư mục/project lab. Lệnh này dừng/xóa container và network thuộc project Compose; nó không cần xóa image Python/BuildKit cache hoặc dùng `docker system prune`.

## 8. Thay `service_started` bằng `service_healthy` có cần retry nữa không?

Để so sánh, thay phần `depends_on` của service `client` thành:

```yaml
    depends_on:
      dependency:
        condition: service_healthy
```

Sau đó tạo lại các container lab bằng Compose theo quy trình quản lý project, chẳng hạn dừng lab, kiểm tra cấu hình rồi chạy lại:

```bash
docker compose config
docker compose up --build -d
docker compose ps -a
docker compose logs client dependency
```

Với `service_healthy`, Compose đợi dependency đạt trạng thái healthy từ healthcheck trước khi khởi động client. Trong thí nghiệm, client **có thể thành công ngay lần thử đầu tiên**, vì `/ready` đã trả 200.

Tuy nhiên ứng dụng vẫn nên giữ retry vì:

- Dependency có thể mất kết nối ngay sau khi Compose kiểm tra healthy.
- Mạng Docker, DNS, connection pool hoặc backend thực có thể gián đoạn sau startup.
- Trong production, một dịch vụ có thể chạy ngoài cùng project Compose hoặc qua registry/service discovery.
- Một dependency có thể báo healthy nhưng thao tác nghiệp vụ cụ thể vẫn lỗi.
- Instance có thể được scale/recreate ở thời điểm khác với lần start đầu tiên.

**Không bỏ retry chỉ vì `depends_on: service_healthy` đã hoạt động trong lab.** Gate hỗ trợ startup, còn retry xử lý trạng thái động.

## 9. Tránh nhầm healthcheck với chính sách restart

| Tình huống | Kết quả thường gặp trên Docker Engine thông thường | Thiết kế cần có |
|---|---|---|
| Process đang running, healthcheck thất bại | Trạng thái container có thể là `unhealthy` nhưng process vẫn chạy | Quan sát/alert và điều phối traffic theo nền tảng |
| Process thoát mã lỗi khác 0, có `--restart=on-failure` | Docker có thể khởi động lại theo policy | Sửa nguyên nhân gốc, tránh crash loop |
| Process không lỗi nhưng phụ thuộc mất kết nối | Không có bảo đảm Docker tự restart | Retry/reconnect ở ứng dụng, readiness false khi cần |
| `depends_on: service_healthy` đã được thỏa mãn, sau đó DB down | Điều kiện start trước đó không tự xử lý mọi lỗi runtime | Application resilience và cơ chế phục hồi riêng |

Một restart policy không phải chiến lược thay thế toàn bộ retry. Restart liên tục có thể:

- Làm tăng tải kết nối tới dependency đang phục hồi.
- Mất trạng thái trong memory hoặc công việc đang xử lý.
- Tạo **crash loop** và làm debug khó hơn.
- Gây thêm latency, mất request nếu không có routing/readiness thích hợp.

Nếu process không thể chạy có ý nghĩa khi thiếu dependency, fail fast **sau deadline có giới hạn** có thể hợp lý. Nếu có thể phục hồi mà không khởi động lại, trạng thái not-ready và retry nền thường hữu ích hơn. Quyết định này phải phù hợp với kiến trúc và hành vi scheduler/traffic controller thực.

## 10. Startup và runtime: hai vòng đời retry khác nhau

### 10.1. Startup

Khi khởi động:

- Kiểm tra cấu hình, secret và endpoint trước.
- Khởi tạo pool/client với giới hạn thời gian.
- Xác nhận dependency **bắt buộc** sẵn sàng ở mức ứng dụng cần.
- Chỉ báo readiness true khi instance đủ điều kiện nhận traffic.

Không cần giữ mọi dependency tùy chọn làm **nút chặn startup**. Ví dụ analytics không bắt buộc có thể hoạt động theo chế độ degraded; nhưng DB để ghi đơn hàng có thể là dependency cốt lõi.

### 10.2. Runtime

Khi ứng dụng đã chạy:

- Kết nối TCP có thể bị đóng khi backend restart hoặc cân bằng tải chuyển endpoint.
- DNS/service discovery có thể trả IP mới; client không được giữ một kết nối đã hỏng vô hạn.
- Connection pool cần phân loại lỗi stale connection, tạo kết nối mới và áp dụng timeout.
- Nếu dependency quan trọng không khả dụng, ứng dụng có thể chuyển readiness false hoặc từ chối một số request.
- Các request có side effect phải dùng idempotency/deduplication khi retry.

Đừng giả định “kết nối được một lần là cả đời container sẽ dùng được”. Đây là nguyên nhân khiến ứng dụng vẫn lỗi sau rolling restart dù Compose startup hoàn toàn đúng.

### 10.3. Shutdown và cancellation

Khi Docker gửi `SIGTERM` để dừng container, ứng dụng nên:

1. Ngừng nhận công việc mới hoặc chuyển readiness false.
2. Hủy vòng retry đang chờ, không để sleep chặn shutdown.
3. Đóng pool/kết nối, hoàn tất hoặc rollback tác vụ theo chính sách.
4. Thoát trong `stop_grace_period`/thời gian dừng đã cấu hình.

Trong Python hoặc các ngôn ngữ khác, các vòng retry dài hạn ở production cần xử lý cancellation token/signal rõ ràng; ví dụ client.py là một bài kiểm thử kết thúc sau khi success hoặc deadline, chưa triển khai đầy đủ graceful shutdown.

## 11. Tránh retry storm và lỗi dây chuyền

Khi database hoặc API quan trọng phục hồi, hàng trăm container có thể cùng retry. Nếu mọi service đều dùng vòng `sleep 1` không jitter, dependency dễ bị “dội” ngay lúc vừa đứng dậy.

Các lớp bảo vệ:

| Cơ chế | Vấn đề được xử lý | Lưu ý |
|---|---|---|
| **Exponential backoff** | Giảm tần suất thử lại khi lỗi kéo dài | Có trần và deadline |
| **Jitter** | Phân tán thời điểm retry của nhiều instance | Không bảo đảm tự xử lý overload |
| **Connect/read timeout** | Không để mỗi attempt treo quá lâu | Cần tính cả DNS/TLS/pool |
| **Retry budget** | Giới hạn số request phụ do retry | Kiểm soát ở đúng tầng |
| **Circuit breaker** | Tạm ngừng request tới dependency đang lỗi liên tục | Cần probe/half-open và tránh chặn phục hồi |
| **Bulkhead/concurrency limit** | Không cho dependency lỗi kéo kiệt thread/connection pool | Cân bằng throughput và timeout |
| **Rate limit / Retry-After** | Tôn trọng khả năng phục vụ của backend | Không retry 429 liên tục |
| **Metrics + alerts** | Biết hệ thống đang tự phục hồi hay mắc kẹt | Tránh alert vì một lần retry bình thường |

Một hệ thống có thể có retry ở client HTTP, service API, service trung gian và database driver. Nếu mỗi tầng đều thử lại ba lần không kiểm soát, số lần gọi xuống backend có thể tăng theo cấp số nhân. Chọn **nơi chịu trách nhiệm retry** và giới hạn mức retry xuyên tầng.

### 11.1. Dấu hiệu cần giảm tải thay vì chỉ tăng retry

- Error `too many connections` hoặc pool exhaustion tăng cùng số client.
- Dependency đang CPU-throttled hoặc hết memory.
- Queue tăng nhanh dù retry vẫn tiếp tục.
- Số lượng request lỗi 429/503 tăng sau khi từng nhóm container được restart.

Giải pháp có thể là giảm concurrency, điều chỉnh pool, mở rộng backend, phân tán startup, xử lý bottleneck hoặc bật circuit breaker; **tăng số lần retry** không mặc nhiên giải quyết sự cố.

## 12. Readiness và dependency trong hệ thống có nhiều dịch vụ

Giả sử API có ba dependency:

| Dependency | Có bắt buộc để phục vụ mọi request? | Hành vi startup gợi ý |
|---|---|---|
| Database đặt hàng | Có với thao tác ghi/đọc đơn hàng | Chờ kết nối/truy vấn tối thiểu và migration đã được quản lý |
| Redis cache | Có thể không, nếu API có fallback | Không nhất thiết chặn toàn bộ startup; có degraded mode có kiểm soát |
| Analytics API | Có thể không | Retry nền/queue bất đồng bộ; không làm mọi request chính bị treo |

Không nên viết `/ready` theo kiểu tất cả dịch vụ bên ngoài phải luôn trả 200 mới coi API sống, vì một hệ thống có thể có những chức năng vẫn vận hành an toàn khi một dependency phụ bị lỗi.

### 12.1. Migration và leader election không phải chỉ là kết nối TCP

Trong rollout nhiều replica, nếu **mỗi replica API tự chạy migration schema** ngay khi DB kết nối được, có thể xảy ra tranh chấp, lock hoặc lỗi migration lặp. Thay vào đó:

- Tách migration thành job/bước triển khai được kiểm soát.
- Dùng công cụ migration bảo đảm khóa/versioning phù hợp.
- App kiểm tra schema/version cần thiết khi readiness.
- Chỉ bật traffic sau khi phiên bản ứng dụng tương thích với dữ liệu hiện tại.

Nếu dependency là database với read/write roles, probe phải nhận biết instance có khả năng thực hiện operation cần thiết — một replica read-only có thể healthy cho đọc nhưng **không đủ readiness cho ghi**.

### 12.2. Có nên tự động retry auth/TLS?

Lỗi xác thực hoặc trust thường là lỗi cấu hình, quyền hoặc chuỗi chứng chỉ. Không cố “chữa” bằng cách tắt certificate verification hoặc retry liên tục với mật khẩu sai. Nếu hệ thống có refresh token/rotation chính thức, thực hiện theo contract và giới hạn số lần; nếu không, báo lỗi có ngữ cảnh và không log secret.

## 13. Quan sát hệ thống khi dependency chưa ready

### 13.1. Đọc container health và log

```bash
docker compose ps -a
docker compose logs --tail=100 dependency client
docker compose ps -q dependency

# Thực hiện khi container dependency còn tồn tại:
docker inspect "$(docker compose ps -q dependency)" \
  --format '{{json .State.Health}}'
```

`State.Health.Log` (khi có) chứa thông tin kết quả các lần probe, exit code và output giới hạn. Tránh để probe in credential, URL có token hoặc dữ liệu người dùng. Docker health status không thay thế application metrics, nhưng hữu ích để tìm giai đoạn startup bị kẹt.

### 13.2. Metric và log tối thiểu nên có

| Nhóm dữ liệu | Ví dụ | Mục đích |
|---|---|---|
| Startup latency | `dependency_ready_duration_seconds` | Đo thời gian từ start đến readiness |
| Retry count | `dependency_connect_retry_total` | Biết tần suất dependency chưa sẵn sàng |
| Retry classification | `error_type`, HTTP status, DNS/timeout | Phân biệt lỗi tạm với lỗi cấu hình |
| Client timeout | p95 connect/read latency | Phát hiện nghẽn hoặc backend quá tải |
| Readiness state | ready/unready transitions | Theo dõi instance có nên nhận traffic |
| Circuit breaker / pool | open/half-open, active connections | Đánh giá khả năng chịu tải và phục hồi |
| Business errors | tỷ lệ 5xx/timeout ở endpoint quan trọng | Đo tác động người dùng, không chỉ tình trạng process |

Tránh log toàn bộ URL có chứa secret, chuỗi kết nối với password, response body nhạy cảm hoặc token auth. Với nhiều replica, log retry có thể rất lớn; dùng structured logs có giới hạn, sampling khi phù hợp và alert theo mức ảnh hưởng thực tế.

## 14. Quy trình chẩn đoán khi ứng dụng vẫn không kết nối được

```mermaid
flowchart TD
    A["Ứng dụng báo dependency chưa sẵn sàng"] --> B{"Cấu hình host/port/auth hợp lệ?"}
    B -->|"Không"| C["Fail fast; sửa config/secret/endpoint"]
    B -->|"Có"| D{"DNS giải được tên service?"}
    D -->|"Không"| E["Kiểm tra Compose network, service name, DNS"]
    D -->|"Có"| F{"TCP connect được?"}
    F -->|"Không"| G["Listener, port, startup, firewall, backoff"]
    F -->|"Có"| H{"Readiness/operation thành công?"}
    H -->|"Không"| I["DB recovery/schema/role, 503/429, auth"]
    H -->|"Có"| J["Bật readiness, tiếp tục xử lý"]
```

### 14.1. Các lệnh quan sát

```bash
# Xem Engine và trạng thái service.
docker context show
docker compose ps -a
docker compose logs --tail=100

# Xem mạng container của project.
docker network ls
docker compose ps -q dependency

# Probe trực tiếp trong service dependency khi container đang chạy:
docker compose exec dependency \
  python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/live', timeout=2).read().decode())"
```

Đối với healthcheck `/ready` lúc chưa sẵn sàng, Python `urlopen` sẽ báo `HTTPError 503`; đây có thể là hành vi mong đợi trong thời gian khởi tạo. Không kết luận lỗi mạng chỉ vì exit code khác 0 của probe.

Khi kiểm tra kết nối **từ container client**, dùng hostname `dependency` và port nội bộ `8080`; `127.0.0.1` trong client là loopback của client, không phải dependency.

### 14.2. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `connection refused` ngay sau startup | Process DB/API chưa mở listener | Retry giới hạn; kiểm tra logs và port |
| TCP đã kết nối nhưng HTTP `503` | Service mở cổng trước khi sẵn sàng | Dùng readiness probe và retry 503 có backoff |
| Compose `depends_on` mà API vẫn lỗi | Chỉ chờ `service_started` hoặc race sau healthcheck | Dùng gate phù hợp và retry trong app |
| Container `healthy` nhưng query thật thất bại | Probe quá nông, schema/role/backend chưa sẵn | Thiết kế probe theo điều kiện nghiệp vụ |
| Container `unhealthy` nhưng vẫn running | Docker Engine không tự restart khi chỉ unhealthy | Xác minh health và chính sách vận hành |
| Lúc startup ổn, vài giờ sau lỗi | Dependency reconnect/failover/DNS đổi | Runtime reconnect, pool validation, readiness |
| Chờ bằng `sleep 30` vẫn lỗi ở CI | Thời gian boot thay đổi | Chờ theo điều kiện có deadline |
| Client retry vô hạn với HTTP `401` | Sai credential/permission | Fail fast hoặc refresh auth có kiểm soát |
| TLS lỗi nhưng code retry liên tục | Sai trust/hostname hoặc chứng chỉ hết hạn | Sửa certificate/CA; không bỏ TLS verification |
| DNS không tìm thấy `db` | Sai tên service, khác Docker network | `docker compose ps`, network inspect và config |
| Thay tag image DB nhưng app vẫn fail | Thay image không sửa schema/compatibility tự động | Kiểm tra migration/version và rollback |
| Nhiều pod/container retry gây quá tải | Thiếu jitter/rate limit, quá nhiều tầng retry | Backoff + jitter + retry budget + concurrency limit |
| App exit ngay khi dependency down | Retry deadline quá ngắn hoặc không phân loại lỗi | Điều chỉnh policy theo RPO/RTO/SLO, xem log |
| App treo không báo lỗi | Kết nối không có timeout hoặc vòng retry vô hạn | Per-attempt timeout + global deadline |
| Client timeout rồi tạo đơn hàng trùng | Retry operation có tác dụng phụ không idempotent | Idempotency key, dedupe và transaction semantics |
| Healthcheck liên tục gọi DB làm DB chậm | Probe quá nặng/tần suất quá cao | Giảm chi phí probe, cân đối interval và timeout |
| API readiness liên tục dao động | Dependency chập chờn, probe không có hysteresis | Xác định ngưỡng/chính sách và theo dõi tác động |

## 15. Mẫu checklist triển khai

Trước khi phát hành dịch vụ Docker có dependency:

1. Liệt kê dependency **bắt buộc** và **tùy chọn**; định nghĩa readiness theo từng chức năng.
2. Xác định thứ tự khởi động chỉ là một phần của bài toán, không coi `depends_on` là cơ chế phục hồi kết nối.
3. Thiết lập connect/read timeout và **startup deadline tổng** rõ ràng.
4. Phân loại lỗi **tạm thời** và **vĩnh viễn**; không retry auth/config/schema sai vô hạn.
5. Dùng exponential backoff có **jitter và trần thời gian chờ**; cân nhắc `Retry-After`.
6. Đặt giới hạn retry, rate limit/concurrency và cảnh báo chống retry storm.
7. Xác định việc hết deadline làm process exit hay để readiness false; cấu hình restart policy theo quyết định đó.
8. Healthcheck và readiness phải có ý nghĩa, không quá nặng, không log secret.
9. Phân biệt restart service với mất kết nối sau khi app đã ready; hỗ trợ reconnect và connection pool.
10. Với thao tác ghi, xác minh retry có idempotency/transaction semantics.
11. Kiểm thử tình huống dependency khởi động chậm, mất mạng, restart, failover và DNS đổi.
12. Kiểm tra graceful shutdown để vòng retry không làm chậm quá trình dừng container.
13. Xác minh `docker compose config` và quan sát health/log/metrics trên môi trường gần production.
14. Có runbook điều tra và rollback khi thay đổi timeout, pool, retry policy hoặc migration.

## 16. Câu hỏi tự kiểm tra

1. Vì sao container database báo `running` chưa đủ để API có thể truy vấn thành công?
2. Liveness và readiness khác nhau thế nào? Khi nào dependency mất kết nối chỉ nên ảnh hưởng readiness?
3. `depends_on: service_started` và `condition: service_healthy` khác nhau ở thời điểm cho service phụ thuộc start ra sao?
4. Vì sao ngay cả khi dùng `service_healthy`, ứng dụng vẫn phải có retry/reconnect riêng?
5. Docker Engine có mặc nhiên restart container chỉ vì healthcheck chuyển sang `unhealthy` không?
6. `sleep 10` có vấn đề gì khi boot time thay đổi giữa laptop và CI?
7. Một TCP port mở nhưng DB schema chưa migration xong: kiểm tra TCP có đủ làm readiness không?
8. Vì sao HTTP 503 thường có thể retry, trong khi 401/403 cần cách xử lý khác?
9. Timeout cho từng attempt khác deadline tổng thế nào?
10. Tính bốn khoảng backoff đầu với `d0=0,5s`, `dmax=4s` và công thức nhân đôi.
11. Jitter giải quyết rủi ro nào khi 100 container cùng khởi động?
12. Client thấy HTTP 503 rồi thử lại thành công sau 12 giây: điều đó chứng minh gì về startup order và application retry?
13. Vì sao không nên retry mù quáng một request thanh toán đã timeout?
14. Nếu dependency đang mất kết nối nhưng API vẫn có chức năng read-only khả dụng, readiness nên được thiết kế thế nào?
15. Nếu có 3 tầng service đều retry 3 lần, vì sao có nguy cơ tăng đột biến request xuống backend?
16. Khi app có connection pool, điều gì cần làm sau khi DB failover hoặc network gián đoạn?
17. Vì sao một startup loop cần tôn trọng SIGTERM và cancellation?
18. Khi healthcheck đã healthy nhưng thao tác nghiệp vụ vẫn lỗi, nên kiểm tra những tầng nào?

### Gợi ý đối chiếu

- **Câu 1–4:** Process running không đồng nghĩa ready. Compose gate giúp startup nhưng không bảo vệ các kết nối/runtime thay đổi về sau; application retry vẫn cần thiết.
- **Câu 5–7:** Docker Engine không tự restart vì unhealthy theo mặc định; sleep cố định không kiểm tra trạng thái, TCP mở chưa chứng minh schema/role hoặc nghiệp vụ.
- **Câu 8–11:** Retry theo lỗi tạm, timeout từng lần + deadline tổng; backoff 0,5/1/2/4 giây và jitter tránh hàng loạt client thử lại cùng lúc.
- **Câu 12–13:** Dependency có thể mở port trước readiness và client phục hồi nếu có retry. Request ghi cần idempotency để tránh thực hiện trùng.
- **Câu 14–16:** Readiness phản ánh chức năng cốt lõi, không chặn vô ích; retry nhiều tầng có thể khuếch đại tải; connection pool phải xử lý stale connections.
- **Câu 17–18:** Retry cần được hủy khi shutdown; health probe chỉ đánh giá điều kiện được đo, không bảo đảm mọi operation thực tế.

**Kết luận:** Chờ dependency không nên dừng ở việc xếp thứ tự container hoặc ngủ một khoảng cố định. Docker `HEALTHCHECK` và Compose `depends_on` giúp **quan sát và điều phối khởi động**, còn ứng dụng phải tự **phân loại lỗi, thử lại có timeout/backoff/jitter, quản lý readiness và tái kết nối khi runtime thay đổi**. Phối hợp đúng các cơ chế này giúp giảm lỗi khởi động do race condition, tránh quá tải khi dependency phục hồi và xây dựng dịch vụ Docker có thể triển khai, kiểm thử và vận hành ổn định hơn.
