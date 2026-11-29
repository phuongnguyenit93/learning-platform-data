# Giới hạn thời gian khác nhau tại client, proxy và máy chủ

Một người dùng bấm **Xem đơn hàng**. Trình duyệt sẵn sàng chờ tối đa **3 giây**, API gateway cho phép chờ upstream **5 giây**, còn ứng dụng Orders chờ cơ sở dữ liệu **20 giây**. Sau 3 giây, trình duyệt hủy request và hiển thị lỗi. Nhưng server có thể vẫn đang chờ DB, còn gateway có thể tiếp tục giữ kết nối cho tới khi nhận thấy client đã rời đi. Nếu chỉ nhìn vào một cấu hình `timeout=5000` hoặc một dòng log `504`, ta không thể hiểu đầy đủ chuyện gì đã xảy ra.

Bài **“Giới hạn thời gian khác nhau tại client, proxy và máy chủ”** thuộc chương **Thời gian và lỗi** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Để hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, cần biết **mỗi tầng tự đo thời gian theo mốc nào, có thể hủy công việc nào, và nhìn thấy lỗi nào**. Bài học sẽ đi từ trình duyệt/HTTP client tới CDN/load balancer/reverse proxy/API gateway, application server và downstream service/DB; thực hành với cấu hình minh họa, Java, JavaScript, `curl` và tracing.

## 1. Một request nhưng có nhiều đồng hồ

Hệ thống phân tán có thể gồm:

```text
Người dùng
    │
    ▼
Browser / Mobile App / Java HttpClient
    │ HTTPS, timeout phía client
    ▼
CDN / Load Balancer
    │ thời gian thiết lập/duy trì kết nối, idle/request timeout
    ▼
Reverse Proxy / API Gateway
    │ connect/send/read timeout tới upstream
    ▼
Orders Application Server
    │ header/body/handler/async timeout
    ▼
Database / Inventory / Payment Service
    │ query timeout, transaction timeout, RPC deadline
    ▼
Kết quả được gửi ngược theo cùng chuỗi hop
```

**Không có một “timeout HTTP” duy nhất áp dụng tự động cho toàn chuỗi.** Mỗi thành phần có thể sở hữu một timer, dùng mốc bắt đầu và tiêu chí hoàn tất khác nhau.

| Tầng | Có thể giới hạn gì? | Ai quan sát lỗi đầu tiên? |
|---|---|---|
| Browser/client | DNS/connect/TLS tùy client, response timeout, body read, deadline thao tác | Người dùng hoặc thư viện client |
| CDN/load balancer | Client idle, thời gian chờ origin/upstream, tổng request tùy sản phẩm | Edge và các client phía ngoài |
| Reverse proxy/gateway | Upstream connect, upstream send/read idle, downstream write idle, buffering | Gateway, rồi có thể chuyển thành HTTP response |
| HTTP application server | Thời gian đọc headers/body, timeout async/handler, kết nối nhàn rỗi | Server, đôi khi client |
| Downstream HTTP/RPC | Per-attempt timeout, deadline, retry/backoff | Dịch vụ gọi downstream |
| Database/queue | Statement execution, lock wait, transaction hoặc job timeout | Application hoặc worker |

Trong thực tế còn có firewall, service mesh, NAT, proxy forward và các lớp transport. Không nên tin rằng “client đặt 3 giây” sẽ khiến **mọi hop đều tự hủy trong 3 giây**.

### Ba câu hỏi để đọc bất kỳ setting timeout nào

1. **Chủ sở hữu timer là ai?** Browser, gateway, backend hay DB?
2. **Nó tính từ mốc nào đến mốc nào?** Kết nối, giữa hai lần đọc byte, chờ headers hay toàn operation?
3. **Khi hết hạn, thành phần đó làm gì?** Ném exception, hủy một stream, đóng connection, trả `408`/`504`, retry, hay chỉ ghi log?

Trả lời ba câu hỏi này trước khi thay đổi một con số timeout.

## 2. Sơ đồ dòng thời gian: lỗi có thể xuất hiện ở các nơi khác nhau

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Orders server
    participant D as Database
    C->>G: GET /orders/42
    G->>S: GET /orders/42
    S->>D: Query order
    Note over C: Deadline client: 3 s
    Note over G: Upstream timeout: 5 s
    Note over S: DB timeout: 20 s
    Note over C,D: Thời gian tiếp tục trôi qua
    C--xG: Hủy chờ sau 3 s
    D-->>S: Có thể vẫn xử lý hoặc hoàn tất muộn
    S-->>G: Response muộn (nếu còn kết nối)
    Note over G: Kết quả có thể không còn client nhận
```

Các mũi tên trong sơ đồ là **minh họa logic**, không bảo đảm mọi implementation đều tiếp tục xử lý sau khi client disconnect. Một số gateway/server có thể truyền tín hiệu hủy sớm; số khác để công việc tiếp tục. **Cancellation là best effort, không phải transaction rollback.**

### Tình huống A: client hết hạn trước gateway

```text
Client deadline:             3.0 s
Gateway upstream wait:       5.0 s
Backend handler deadline:   10.0 s
Database query timeout:     20.0 s
```

Nếu DB xử lý 6 giây:

- Khoảng **3,0 giây**, client có thể ném local timeout/abort và người dùng thấy lỗi.
- Gateway **không mặc nhiên** gửi `504` cho client vào thời điểm ấy; gateway có thể chưa hết timeout của mình.
- Backend/DB có thể tiếp tục xử lý, rồi phát hiện không còn nơi nhận response.
- Một số log gateway dùng nhãn kiểu *client disconnected*; không có nghĩa backend chắc chắn thất bại.

### Tình huống B: gateway hết hạn trước client

```text
Client deadline:             8.0 s
Gateway upstream wait:       2.0 s
Backend handler deadline:   10.0 s
Database query timeout:     20.0 s
```

Nếu gateway đợi upstream đủ lâu và chưa gửi response headers cho client, nó có thể trả **`504 Gateway Timeout`** vào khoảng 2 giây. Client **nhận được một HTTP response thật** với status `504`, khác với trường hợp timeout cục bộ không có response.

### Tình huống C: server tự timeout sớm

```text
Client deadline:             8.0 s
Gateway upstream wait:       5.0 s
Backend handler deadline:    1.5 s
DB statement timeout:        1.2 s
```

Nếu DB timeout và backend bắt lỗi rồi trả **response có kiểm soát** trong hạn gateway, client có thể nhận `503`, `500`, `422` hoặc một mã khác theo nguyên nhân/hợp đồng. **Không có quy tắc HTTP rằng mọi DB timeout phải biến thành `504`.** `504` có ý nghĩa riêng khi một server hoạt động như gateway/proxy không nhận phản hồi upstream kịp thời.

## 3. Phân biệt loại timeout trước khi so sánh số giây

Một cấu hình “5 giây” có thể chỉ khoảng im lặng, hoặc giới hạn toàn request. Không nên so sánh số `5s` ở hai tầng mà chưa biết semantics.

| Loại | Mốc/đối tượng được giới hạn | Ví dụ khi kích hoạt |
|---|---|---|
| **Connection acquisition** | Chờ connection/slot từ pool | Pool hết connection |
| **DNS/connect/TLS** | Chuỗi chuẩn bị kết nối (theo khả năng từng thư viện) | Không tìm thấy host, TCP/TLS không xong |
| **Request header timeout** | Thời gian bên nhận chờ đọc headers | Client gửi headers quá chậm |
| **Request body read timeout** | Khoảng chờ byte request khi upload | Upload dừng một lúc |
| **Upstream connect timeout** | Proxy kết nối tới backend | Backend không nhận TCP/QUIC |
| **Upstream send timeout** | Proxy gửi request tới backend không tiến triển | Backend đọc request quá chậm |
| **Upstream read timeout** | Proxy chờ đọc response từ backend | Backend im lặng quá lâu |
| **Downstream send timeout** | Proxy/server không gửi được dữ liệu tới client | Client đọc response quá chậm |
| **Keep-alive idle** | Kết nối không có request active giữa các exchange | Connection nhàn rỗi bị đóng |
| **Handler/async timeout** | Công việc xử lý ở application server | Handler chậm hoặc async result chưa hoàn tất |
| **Per-attempt request timeout** | Một HTTP attempt theo semantics client | Attempt chưa xong đúng hạn |
| **Overall operation deadline** | Toàn thao tác logic, kể cả retry/redirect/parse | Quá SLA end-to-end |

Tên gọi trong sản phẩm có thể khác nhau. **Read idle timeout** thường đo khoảng giữa hai lần tiến triển; nếu upstream cứ gửi một byte đều đặn trước hạn, response có thể kéo dài rất lâu mà chưa chạm idle timeout.

### Idle không giống deadline

```text
Proxy upstream read idle:  2 s
Backend gửi 1 byte mỗi:    1.5 s
Response còn 10 MiB
```

Nếu implementation reset read-idle timer khi có byte, proxy có thể chờ hàng giờ. Một **hạn hoàn tất tổng** hoặc **minimum throughput policy** là cơ chế khác để ngăn response hữu hạn kéo dài vô hạn.

## 4. Điểm bắt đầu và kết thúc của thời gian client

Một thao tác phía client có thể trải qua:

```text
start application operation
  ├─ chờ request slot/pool
  ├─ DNS lookup (nếu cần)
  ├─ TCP hoặc QUIC establishment
  ├─ TLS handshake / security establishment
  ├─ gửi request headers/body
  ├─ chờ response status/headers
  ├─ nhận toàn bộ response body
  ├─ giải Content-Encoding, parse/validate
  └─ kết quả dùng được tại ứng dụng
end application operation
```

Một thư viện có `connectTimeout` không nhất thiết giới hạn việc tải JSON. Một `responseTimeout` không nhất thiết bao gồm cả parse. Một `requestTimeout` có thể là của **một HTTP request**, không phải cả workflow nhiều request.

**Client deadline** cần được định nghĩa rõ tới điểm kết thúc nào. Nếu màn hình phải có JSON hoàn chỉnh để render, việc nhận headers `200 OK` chưa phải thành công cuối cùng.

### `fetch()` có thể trả trước khi body được đọc hết

Trong JavaScript:

```javascript
const response = await fetch("/api/orders/42");
// Đã có Response, nhưng body có thể chưa được đọc hết.

const order = await response.json();
// Lúc này mới cần tải/giải mã/parse body JSON.
```

Nếu chỉ timeout/lấy metric tới lúc `fetch()` resolve, có thể bỏ sót thời gian `response.json()`. Với file lớn, việc đọc toàn body có thể là phần tốn thời gian nhất.

### Một local timeout không tự tạo HTTP status

Khi browser/ngôn ngữ runtime hủy vì hết deadline trước khi nhận response, nó thường báo exception/abort cục bộ. **Không có một status HTTP bắt buộc** tương ứng với mọi local client timeout. Client nên ghi loại lỗi như `client_deadline_exceeded` thay vì giả lập một status `504` dù chưa nhận response từ gateway.

## 5. Lớp CDN/load balancer: kết nối tới edge và tới origin là hai hop

Khi có CDN hoặc load balancer:

```text
Browser
  │ HTTPS tới edge
  ▼
CDN / Public Load Balancer
  │ HTTPS/HTTP tới origin hoặc gateway
  ▼
Application Gateway
  │ HTTP nội bộ tới service
  ▼
Backend
```

Có hai kết nối/luồng có thể được theo dõi độc lập:

- **Client-to-edge:** thời gian từ browser tới CDN/LB.
- **Edge-to-origin:** thời gian CDN/LB kết nối và chờ origin.

Browser có thể kết nối TLS tới edge chỉ trong 100 ms nhưng CDN phải chờ origin 8 giây. Ngược lại, backend có thể hoạt động tốt nhưng client-to-edge gặp mạng yếu và tải body chậm.

Các sản phẩm CDN/LB có thể cung cấp giới hạn **connect, idle, first byte, origin response, total request** khác nhau. Một số dịch vụ có *hard cap*, một số có hạn mức cấu hình; mặc định và cách triển khai thay đổi theo nhà cung cấp. **Không suy luận giá trị mặc định của CDN/LB nếu chưa kiểm tra tài liệu và cấu hình thực tế.**

### Edge timeout có thể tạo trang lỗi không phải JSON

Giả sử API thường trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"status":"READY"}
```

Nhưng CDN hết hạn chờ origin và tạo response lỗi:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: text/html

<html><body>Gateway Timeout</body></html>
```

Client đã gửi `Accept: application/json`, nhưng **không được mặc định** lỗi tạo bởi hạ tầng trung gian luôn là JSON. Cần kiểm tra status, `Content-Type`, response body thực tế và các header/request ID hữu ích được hạ tầng cung cấp.

## 6. Reverse proxy/API gateway: timeout ở chiều upstream và downstream

Một reverse proxy có ít nhất hai chiều công việc:

```text
Client                  Reverse Proxy                 Backend
   │ ── request ──────────> │ ── upstream request ─────> │
   │                        │                            │
   │ <─ downstream response │ <─ upstream response ───── │
```

Những timeout quan trọng không nằm ở cùng một luồng:

1. **Proxy nhận request từ client:** giới hạn đọc headers/body, byte và thời gian idle.
2. **Proxy kết nối backend:** upstream connect timeout.
3. **Proxy gửi request cho backend:** upstream send timeout.
4. **Proxy chờ response backend:** upstream read timeout hoặc response/header timeout tùy proxy.
5. **Proxy gửi response cho client:** downstream write/send timeout.
6. **Proxy giữ connection nhàn rỗi:** keep-alive idle timeout.

Một `upstream read timeout` **không** giới hạn tốc độ browser đọc dữ liệu từ proxy. Một `downstream send timeout` **không** phải timeout DB ở backend.

### Ví dụ timeline với proxy

```text
t = 0 ms     client gửi POST /upload tới proxy
t = 300 ms   proxy nhận đủ body (nếu buffering)
t = 350 ms   proxy kết nối backend
t = 450 ms   proxy gửi request cho backend
t = 2500 ms  backend bắt đầu gửi response
t = 2800 ms  proxy gửi hết response cho client
```

Nếu proxy có `upstream read idle 1s` và backend **không gửi gì từ t=450 đến t=2500**, proxy có thể timeout **trước khi** backend bắt đầu trả response. Đổi client read timeout từ 3s lên 10s không làm proxy chờ backend lâu hơn.

Ngược lại, nếu backend gửi heartbeat hoặc body chunk mỗi 500ms, một read-idle timer 1s có thể **không kích hoạt** dù tổng thời gian vượt 3s. Cần kiểm soát total deadline riêng khi nghiệp vụ yêu cầu.

## 7. Ví dụ NGINX: mỗi directive có một phạm vi

Đoạn cấu hình sau là **minh họa cho HTTP reverse proxy NGINX**, không phải cấu hình copy nguyên vào production. Giá trị cần điều chỉnh theo nghiệp vụ và phiên bản NGINX:

```nginx
http {
    upstream orders_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 80;

        client_header_timeout 10s;
        client_body_timeout   15s;
        keepalive_timeout     30s;
        client_max_body_size  1m;

        location /api/ {
            proxy_pass http://orders_backend;

            proxy_connect_timeout 1s;
            proxy_send_timeout    5s;
            proxy_read_timeout    5s;

            send_timeout 10s;
        }
    }
}
```

Ý nghĩa tổng quát của các directive ở ví dụ:

| Directive | Phạm vi |
|---|---|
| `client_header_timeout` | Thời gian cho việc nhận request header từ client theo semantics NGINX |
| `client_body_timeout` | Thời gian **giữa các thao tác đọc** request body từ client; không phải tổng upload |
| `keepalive_timeout` | Thời gian connection nhàn rỗi chờ request tiếp theo |
| `client_max_body_size` | Giới hạn **kích thước body**, không phải giới hạn thời gian |
| `proxy_connect_timeout` | Thiết lập kết nối tới upstream |
| `proxy_send_timeout` | Thời gian **giữa các thao tác ghi** request tới upstream |
| `proxy_read_timeout` | Thời gian **giữa các thao tác đọc** response từ upstream |
| `send_timeout` | Thời gian **giữa các thao tác ghi** response về client |

**`proxy_read_timeout 5s` không có nghĩa “mọi request sẽ hoàn tất trong 5 giây”.** Nếu upstream đều đặn truyền dữ liệu trước mỗi khoảng 5 giây, response có thể kéo dài hơn rất nhiều.

### Buffering ảnh hưởng thời điểm proxy đọc/gửi body

NGINX có các tùy chọn như `proxy_request_buffering` và `proxy_buffering`. Khi request buffering được bật, proxy có thể **nhận/buffer body của client trước khi gửi lên upstream**; khi buffering tắt, dữ liệu có thể được stream tới backend trong lúc client vẫn upload.

Hệ quả:

- Nếu upstream chưa thấy request ngay, chưa chắc backend chậm; proxy có thể còn chờ upload.
- Nếu upstream gửi response nhanh nhưng client tải chậm, proxy có thể buffer một phần và tiêu thụ bộ nhớ/đĩa.
- Thời gian gateway nhận body, thời gian backend xử lý và thời gian client tải response có thể **chồng hoặc lệch nhau**.

Không tự suy đoán ngữ nghĩa buffer chỉ từ `Content-Length`. Cần xem **cấu hình proxy hiện tại**, giao thức và trace từng hop.

### Timeout từ NGINX có thể trông như thế nào?

Nếu upstream không trả đủ dữ liệu trước `proxy_read_timeout` và proxy **chưa gửi headers** cho client, proxy có thể tạo `504 Gateway Timeout` theo đường xử lý lỗi của nó. Nếu proxy đã gửi `200 OK` và một phần response, nó **không thể tự ý thay status đã gửi** thành `504` trong cùng response. Kết quả có thể là stream bị cắt hoặc reset.

Một số log NGINX sử dụng `499` khi client đóng kết nối trước khi server hoàn tất response. **`499` là mã log phi chuẩn của NGINX, không phải HTTP status code được định nghĩa bởi RFC 9110**.

## 8. Application server: giới hạn nhận request khác giới hạn xử lý

Backend thường có ít nhất ba nhóm timeout:

- **Nhận HTTP request:** thời gian đọc request line/headers/body, kết nối client tới server, keep-alive.
- **Xử lý request:** HTTP handler, async servlet, framework processing hoặc per-request execution.
- **Phụ thuộc bên dưới:** HTTP/RPC call, database query, lock wait, transaction, external API.

Ví dụ một endpoint chờ DB quá lâu:

```text
Gateway gửi request tới Orders ở t=0.4s
Orders handler bắt đầu t=0.5s
DB query bắt đầu t=0.6s
DB statement timeout sau 10s
Gateway proxy_read_timeout 3s (upstream im lặng)
Browser deadline 5s
```

Nếu Orders **không gửi gì** cho gateway trước 3 giây, gateway có thể trả `504` ở khoảng t=3,4s, dù DB còn đang làm việc. Tăng timeout request phía browser lên 30 giây **không giải quyết** hạn gateway.

### Timeout framework không nhất thiết chặn tác vụ đang chạy

Nhiều cơ chế timeout ứng dụng chỉ:

- Hoàn tất một promise/future bằng exception;
- Hủy subscription hoặc đánh dấu kết quả là quá hạn;
- Phát tín hiệu ngắt/hủy tới task;
- Gửi một HTTP error nếu còn có thể.

Nếu thread đang chạy tác vụ **không hỗ trợ cancellation** hoặc DB đã commit, một handler timeout có thể không thu hồi tác dụng phụ. Ví dụ Java `CompletableFuture.orTimeout(...)` làm future hoàn tất với `TimeoutException` khi hết hạn theo API; điều đó **không bảo đảm** tự hủy công việc blocking underlying đang chạy.

Chỉ có phép thử thực tế và tài liệu framework/driver mới xác nhận được những gì bị hủy, tài nguyên nào được giải phóng và transaction nào đã commit.

## 9. Database và downstream service cũng có đồng hồ riêng

Nếu Orders gọi Inventory và Payment:

```text
Gateway → Orders handler
              ├─ Inventory HTTP call
              ├─ Payment HTTP call
              └─ Database transaction
```

Có thể đặt:

- **Inventory request timeout:** 700 ms mỗi attempt.
- **Payment request timeout:** 1.000 ms mỗi attempt.
- **DB statement timeout:** 1.500 ms.
- **Orders handler deadline:** 2.000 ms.
- **Gateway upstream timeout:** 2.500 ms.
- **Client operation deadline:** 3.000 ms.

Các giá trị này chỉ là **ví dụ một hệ thống tương đối đồng bộ ngân sách**, không phải quy tắc chuẩn bắt buộc. Cần lưu ý cả phần **truyền mạng, queue, retry và parse**; các giá trị không được “cộng từng timeout như những đoạn nối tiếp bắt buộc”.

### Query timeout không phải transaction timeout

Một DB driver có thể giới hạn **một câu SQL**; transaction có thể gồm nhiều câu SQL, lock waits và thao tác ngoài DB. Một số cơ chế statement cancellation không bảo đảm transaction tự rollback nếu đã có công việc khác commit. Khi deadline toàn request hết, phải xử lý **trạng thái transaction và idempotency** theo thiết kế dữ liệu.

Không nên chuyển mọi lỗi database thành `504`. HTTP application server có thể trả `500`, `503`, `409` hoặc một lỗi nghiệp vụ khác tùy nguồn lỗi và contract; `504` có ý nghĩa cụ thể khi gateway/proxy không nhận phản hồi upstream đúng hạn.

## 10. Ngân sách tổng và thời gian còn lại ở từng tầng

Giải pháp không phải “đặt cùng `timeout: 5s` ở tất cả tầng”. Một **ngân sách tổng** được xác định tại điểm bắt đầu thao tác logic, sau đó mỗi hop **dùng phần còn lại**.

Công thức ở một tiến trình:

```text
operationStart = monotonicNow()
operationBudget = 3000 ms

remaining = operationBudget - (monotonicNow() - operationStart)
effectiveLimit = min(localPhaseCap, remaining - safetyMargin)

if effectiveLimit <= 0:
    đừng bắt đầu công việc mới
```

Ví dụ:

| Mốc | Đã dùng từ đầu | Còn trong budget 3.000 ms |
|---|---:|---:|
| Client bắt đầu | 0 ms | 3.000 ms |
| Kết nối/đến gateway | 250 ms | 2.750 ms |
| Gateway xác thực/route | 400 ms | 2.600 ms |
| Đến Orders | 550 ms | 2.450 ms |
| Orders validate và queue | 800 ms | 2.200 ms |
| Orders sắp gọi DB | 1.000 ms | 2.000 ms |
| Cần để lại margin trả response/parse | 200 ms dự phòng | **Tối đa ~1.800 ms** cho DB theo chính sách minh họa |

Một DB query timeout 10s là quá lớn **so với phần ngân sách hữu ích còn lại**; backend có thể cấp giới hạn nhỏ hơn cho query hoặc dừng thao tác trước khi gọi DB.

### Monotonic clock không phải UTC timestamp

Để đo elapsed **trong một tiến trình**, dùng đồng hồ monotonic như `System.nanoTime()` (Java) hoặc `performance.now()` (JavaScript). Không gửi trực tiếp giá trị `System.nanoTime()` từ máy A sang máy B: các clock monotonic của hai tiến trình/máy **không có cùng gốc thời gian**.

Truyền budget giữa các hop cần **hợp đồng riêng** hoặc cơ chế RPC có hỗ trợ; không có một HTTP header phổ quát khiến mọi proxy/backend tự áp deadline end-to-end.

## 11. Truyền deadline qua nhiều service mà không cấp lại thời gian

Một thao tác thường đi qua nhiều HTTP call nội bộ. Nếu caller ban đầu cho phép **3.000 ms**, mỗi service không nên tự khởi động timeout **3.000 ms mới** sau khi đã tốn thời gian nhận request và xử lý.

### Header thời gian còn lại: một hợp đồng nội bộ minh họa

```http
GET /orders/42 HTTP/1.1
Host: orders.internal.example
X-Request-Timeout-Ms: 2100
Accept: application/json
```

`X-Request-Timeout-Ms` trong ví dụ là **header do hệ thống tự định nghĩa**, không phải header HTTP tiêu chuẩn bắt buộc mọi server hiểu. Gateway có thể gửi số **mili giây còn lại**, và Orders chỉ chấp nhận nó nếu đến từ hop đáng tin.

Quy tắc ở bên nhận:

```text
trustedRemainingMs = deadline do gateway đáng tin chuyển đến
localMaxMs          = giới hạn của Orders cho route này
effectiveBudgetMs   = min(trustedRemainingMs, localMaxMs)

remainingAfterWorkMs =
    effectiveBudgetMs - elapsedHereMs - completionMarginMs

if remainingAfterWorkMs <= 0:
    dừng lập kế hoạch downstream mới
else:
    downstreamTimeoutMs = min(perCallCapMs, remainingAfterWorkMs)
```

Cần tính thời gian **đã tiêu thụ ở mỗi service**. Một header remaining-duration cũng có điểm yếu: thời gian message **đi trên mạng và nằm trong queue** trước khi bên nhận bắt đầu tính có thể làm giá trị trở nên cũ. Cần quy tắc cập nhật khi gửi, safety margin hoặc chuyển sang mốc deadline tuyệt đối nếu kiến trúc hỗ trợ.

### Deadline tuyệt đối và đồng hồ lệch

Có thể gửi một timestamp kết thúc như `2026-11-29T12:00:03Z` theo hợp đồng nội bộ. Cách này giúp các hop cùng biết mốc thời gian, nhưng dựa vào **đồng bộ đồng hồ tường** giữa máy. Nếu máy A lệch 500 ms so với máy B, thời gian còn lại có thể bị ước tính sai.

Lời khuyên:

- **Trong một tiến trình:** dùng monotonic clock đo elapsed.
- **Giữa nhiều tiến trình:** quy định rõ format/đơn vị của deadline và chấp nhận hoặc xử lý clock skew.
- **Tại mỗi hop:** áp một `localMax`, không tin mọi giá trị client Internet đưa vào.
- **Khi hết budget:** dừng khởi động công việc downstream mới; hủy những công việc còn có thể hủy một cách an toàn.

### Đừng để caller tự điều khiển tài nguyên vô hạn

Nếu gateway đọc header `X-Request-Timeout-Ms: 86400000` từ client công cộng rồi tin ngay, một người gọi có thể yêu cầu server giữ tài nguyên tới một ngày. Hãy **strip/overwrite** header nội bộ ở ranh giới tin cậy, validate cú pháp/số và clamp vào giới hạn cứng theo endpoint.

Một deadline là **gợi ý giới hạn công việc**, không phải bằng chứng người gọi được phép truy cập tài nguyên. Authentication, authorization và quota vẫn cần thực hiện độc lập.

## 12. Những mã lỗi HTTP nhìn thấy từ bên ngoài

Mỗi tầng có thể tạo response riêng, hoặc **không gửi được response** nếu kết nối đã bị đóng.

| Tình huống | Tín hiệu có thể quan sát | Điều **không** được kết luận |
|---|---|---|
| Browser hết thời gian và hủy | `AbortError`/`TimeoutError` hoặc exception local tùy runtime | Không chứng minh có HTTP `408`/`504` |
| DNS/connect/TLS lỗi trước request HTTP | Network/SSL exception, có thể không có status | Không phải `500` do API chủ động trả |
| HTTP server chờ request chưa hoàn chỉnh quá lâu | Có thể trả `408 Request Timeout` | Không phải mọi timeout của client |
| Gateway chờ upstream quá hạn | Có thể trả `504 Gateway Timeout` | Không chứng minh upstream chưa commit |
| Gateway nhận response upstream không hợp lệ | Có thể trả `502 Bad Gateway` | Không mặc định chỉ là read timeout |
| Server/gateway không sẵn sàng tạm thời | Có thể trả `503 Service Unavailable` | Không phải luôn do timeout |
| Rate limit | Có thể trả `429 Too Many Requests` | Không nhất thiết xảy ra khi kết nối chậm |
| NGINX log khi client đóng kết nối | Có thể ghi `499` | `499` **không phải HTTP status chuẩn** |
| Status `200` đã gửi, sau đó upstream/body bị ngắt | Client thấy body read/framing/parse error | Không có body hoàn chỉnh chỉ vì đã thấy `200` |

### `408 Request Timeout`

Theo ngữ nghĩa HTTP, `408` thường được server sử dụng khi không nhận được request đầy đủ trong khoảng thời gian nó sẵn sàng chờ. Ví dụ bên gửi mới truyền một phần headers rồi đứng im:

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0
Connection: close
```

**`408` không phải status do trình duyệt “tự gửi”** khi ngừng chờ response. Một network timeout của client có thể chỉ là exception, không có message HTTP nào.

### `504 Gateway Timeout`

Một gateway đang chờ một response cần thiết từ upstream và quá hạn có thể tạo:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream did not respond in time."
}
```

Đây chỉ là ví dụ lỗi JSON theo Problem Details. **CDN, load balancer hay reverse proxy khác có thể trả HTML hoặc body trống**. Client luôn phải xem `Content-Type` của response thực tế.

`504` cho biết **gateway không nhận được phản hồi upstream cần thiết đúng hạn**, nhưng không nói chính xác timeout là **connect, TLS, response headers hay body read**; cần log/trace của gateway để phân biệt.

### `499` trong log NGINX

Ví dụ log:

```text
status=499 upstream_status="-"
request_time=3.001
method=GET path=/api/orders/42
```

Đây là **cách ghi log minh họa**. `499` là một mã phi chuẩn được NGINX dùng trong một số tình huống client đóng kết nối khi server chưa hoàn thành response. Không được tạo contract API yêu cầu client parse `HTTP/1.1 499` như status HTTP chuẩn.

**Vắng `504` không chứng minh không xảy ra timeout.** Lỗi có thể ở client, proxy có thể đóng stream thay vì trả lỗi, hoặc server có thể đã gửi headers trước khi xảy ra lỗi.

## 13. Khi headers đã gửi: không thể đổi `200` thành `504`

Giả sử backend bắt đầu stream JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

10
{"items":[{"id":
```

Ví dụ này cố ý chỉ minh họa **một phần thông điệp chưa hoàn chỉnh**, không phải một response HTTP hợp lệ đã kết thúc. Đoạn JSON và framing chưa có phần cuối.

Nếu reverse proxy đã chuyển status `200 OK` và các headers đó tới client, rồi upstream ngừng truyền quá `proxy_read_timeout`:

1. Proxy có thể cắt upstream connection hoặc HTTP stream.
2. Proxy **không thể thay status `200` đã gửi thành `504`** trong cùng response.
3. Client có thể thấy stream bị reset, HTTP framing incomplete, hoặc JSON parser ném lỗi.
4. Log gateway có thể ghi timeout upstream dù access log/downstream đã ghi status ban đầu.

Vì vậy:

**Status code mô tả response ở một thời điểm, không tự chứng minh toàn bộ body đã được nhận và giải mã thành công.**

### Kiểm tra completeness theo phiên bản HTTP

- **HTTP/1.1 có `Content-Length`:** nếu nhận ít byte hơn số đã công bố mà kết nối kết thúc, body bị thiếu.
- **HTTP/1.1 chunked:** phải nhận đúng framing/chunk kết thúc; thiếu chunk kết thúc là lỗi completeness.
- **HTTP/2:** end-of-stream/stream reset và semantics của các frame quyết định body hoàn chỉnh.
- **HTTP/3:** xử lý các stream QUIC và tín hiệu kết thúc theo HTTP/3, không suy diễn từ chunked transfer coding HTTP/1.1.
- **`204`, `304` và response `HEAD`:** theo ngữ nghĩa không có response body để chờ, dù có các header mô tả representation.

Đặc biệt với stream và file download, phải có chiến lược xử lý body bị cắt, checksum/ETag hoặc resume nếu hợp đồng hỗ trợ.

## 14. HTTP/1.1, HTTP/2, HTTP/3 và vòng đời connection

Những cơ chế timeout ở cấp connection và cấp stream không giống nhau giữa các protocol.

### HTTP/1.1

HTTP/1.1 có persistent connection, có thể tái sử dụng kết nối cho nhiều request. Một **keep-alive idle timeout** thường giới hạn thời gian kết nối nhàn rỗi sau khi một exchange kết thúc. Nó **không nhất thiết** là thời gian tối đa của một response đang được truyền.

Với `Transfer-Encoding: chunked`, một response streaming có thể gửi từng chunk trong thời gian dài, cần các giới hạn **read idle** và **overall/application deadline** riêng.

### HTTP/2

HTTP/2 multiplex nhiều stream request/response trên một connection. Một stream chậm **không nhất thiết** khiến cả connection bị coi là idle theo nghĩa transport; những stream khác có thể vẫn hoạt động. Một HTTP client/proxy nên phân biệt:

- Connection-level liveness;
- Stream-level response progress;
- Request/operation deadline;
- Flow control và backpressure.

Một stream reset hoặc `GOAWAY` không mang nghĩa chung “HTTP `504`”; phải xem nguyên nhân và trạng thái response theo tầng.

### HTTP/3

HTTP/3 chạy trên QUIC. QUIC có các giới hạn **connection idle timeout** và cơ chế stream riêng. Không sử dụng `Transfer-Encoding: chunked` theo cách HTTP/1.1, và không có TCP connect/keep-alive giống hệt.

**Không sao chép nguyên một cấu hình socket timeout của HTTP/1.1 sang HTTP/3** nếu sản phẩm định nghĩa khác. Luôn xác định protocol thực tế, connection reuse và cách HTTP client/gateway ánh xạ timeout.

### Flow control/backpressure

Nếu browser tiêu thụ response chậm, gateway có thể bị chặn khi ghi xuống client mặc dù upstream đã tạo đủ dữ liệu. Một **downstream send timeout** có thể kích hoạt; tăng `proxy_read_timeout` tới upstream **không sửa được** băng thông phía browser.

Ngược lại, nếu backend chưa tạo byte response, **upstream read timeout** là nơi cần điều tra. Phân biệt chiều đọc/ghi trong tracing và log.

## 15. Streaming, SSE và long polling cần mô hình thời gian riêng

Không phải endpoint nào cũng phải “trả hết body trong 3 giây”.

### Server-Sent Events

Một endpoint SSE thường giữ kết nối lâu:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: keep-alive

event: status
data: {"orderId":"O-42","state":"PROCESSING"}

: keep-alive

```

Dòng bắt đầu bằng `:` là comment SSE; hệ thống có thể dùng nó làm heartbeat. Tuy nhiên, **heartbeat của transport không đồng nghĩa ứng dụng đã có tiến triển nghiệp vụ**.

Chính sách thường cần tách:

| Giới hạn | Mục tiêu |
|---|---|
| Connection/response establishment deadline | Stream phải bắt đầu đúng hạn |
| Read idle / heartbeat timeout | Nhận biết stream mất liên lạc |
| Application progress deadline | Có event hữu ích hoặc hoàn thành nhiệm vụ đúng hạn |
| Stream lifetime / renewal | Giới hạn vòng đời connection dài hạn |
| Resource/concurrency limits | Không giữ quá nhiều stream đồng thời |

### Proxy buffering và heartbeat

Nếu upstream gửi heartbeat SSE mỗi 10 giây nhưng reverse proxy **buffer** chúng thay vì chuyển ngay tới browser, phía browser có thể gặp read idle timeout dù backend vẫn ghi heartbeat. Cấu hình streaming cần bảo đảm **flush và buffering policy phù hợp**, cùng các quy tắc keepalive của từng hop.

Đừng giải quyết bằng cách đặt mọi timeout vô hạn. Cần **heartbeat có ý nghĩa, resource limit, định kỳ reconnect**, và theo dõi số stream/cancellation.

### Long polling

Một long-poll request có thể giữ kết nối 20–30 giây theo hợp đồng rồi trả response kể cả khi không có sự kiện. Gateway upstream timeout phải đủ để chấp nhận kiểu endpoint này, hoặc thiết kế endpoint dùng vòng polling ngắn hơn. Nhưng client deadline của **toàn chuỗi polling nhiều lần** lại là một mục tiêu riêng.

### Upload/download lớn

Với upload hoặc download file lớn, một hạn 3 giây có thể không phù hợp. Thường kết hợp **size limit, idle timeout, minimum throughput, thời gian tổng hợp lý và resumable protocol** nếu cần. API JSON nhỏ có thể dùng deadline ngắn hơn. Hạn mức nên tùy **route/workload**, không phải một số duy nhất cho cả hệ thống.

## 16. Retry ở nhiều tầng có thể nhân số request

Một rủi ro khi nhiều thành phần có timeout riêng là **cả proxy lẫn ứng dụng lẫn client cùng retry**.

Ví dụ:

```text
Browser: tối đa 3 attempt
Gateway: tối đa 2 attempt cho mỗi request tới upstream
Orders: tối đa 3 attempt cho Inventory mỗi lần
```

Trong tình huống xấu và bỏ qua những điều kiện khác, số Inventory call có thể tới:

```text
3 browser attempts × 2 gateway attempts × 3 inventory attempts
= 18 Inventory calls
```

Một thao tác logic ban đầu có thể biến thành nhiều request đến downstream. Nếu service đang quá tải, **retry storm** khiến latency và timeout càng xấu.

**Không giả định mọi gateway tự retry mặc định.** Cần xem retry policy thực tế, status/exception được phép retry, max attempts, backoff và khả năng replay request body.

### Nguyên tắc retry có kiểm soát

1. Xác định **tầng sở hữu retry**; ưu tiên tránh nhiều tầng retry chồng lên nhau khi không có lý do.
2. Không retry mù một `POST` có tác dụng phụ.
3. Dùng **exponential backoff có jitter** và retry quota/concurrency limit.
4. Mọi attempt và backoff phải nằm trong **overall operation deadline**.
5. Khi server gửi `Retry-After` trong hoàn cảnh phù hợp, đọc giá trị và chỉ chờ nếu còn ngân sách; nếu không, kết thúc thao tác hiện tại.
6. Giám sát `attempt_count` và `retry_reason` theo trace; không chỉ log request cuối thành công.

### Timeout xảy ra ở tầng nào trước?

Nếu client hết hạn 2 giây trong khi proxy retry upstream sau 1,8 giây và mất thêm 2 giây, có thể proxy đang thực hiện retry **cho một caller đã bỏ đi**. Cần phối hợp cancellation hoặc deadline propagation, nhưng không dựa vào hủy như bảo đảm rollback.

## 17. Cancellation, idempotency và tác dụng phụ đã commit

Tình huống thanh toán:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999,"currency":"USD"}
```

Timeline có thể là:

```text
t=0.0s  Client bắt đầu POST
t=0.4s  Gateway chuyển đến Payment service
t=1.2s  Payment service commit giao dịch
t=2.0s  Client hết deadline, hủy kết nối
t=2.4s  Payment service trả 201 nhưng caller không còn nhận
```

Client thấy timeout, nhưng **payment đã được tạo**. Nếu client gửi lại cùng POST mà không có idempotency semantics, có thể tạo hai giao dịch.

Các lựa chọn phù hợp hợp đồng:

- **Idempotency key** được server hiểu và thực thi, kết hợp kiểm tra request fingerprint và trạng thái giao dịch.
- **Query trạng thái** bằng identifier đã biết trước khi retry.
- **PUT tới resource URI xác định trước** nếu semantics của API cho phép.
- **Đối soát bất đồng bộ** với trạng thái `PENDING`/`CONFIRMED` khi downstream không chắc chắn.

Không được tin rằng thêm một header tên `Idempotency-Key` sẽ tự chống lặp nếu server chưa có logic tương ứng. Cũng không tự coi timeout như một kết quả `FAILED` chắc chắn.

### Hủy ở mỗi tầng

Client abort có thể làm:

- Browser hủy `fetch` và luồng đọc response.
- Gateway nhận tín hiệu connection/stream đóng.
- Backend/framework phát hiện cancellation và hủy downstream call nếu có hỗ trợ.
- DB driver thử cancel statement nếu được cấu hình.

Nhưng **không bảo đảm** tất cả việc đã khởi động đều dừng ngay. Một transaction đã commit không bị đảo ngược chỉ vì browser hủy. Bảo vệ bằng timeout phải song hành với **thiết kế tính nhất quán dữ liệu**.

## 18. Java 11+ HttpClient: timeout của client và HTTP status

Java `java.net.http.HttpClient` có `connectTimeout` ở client và `timeout` ở từng `HttpRequest`. Chúng **không cấu hình timeout của proxy, backend hay DB**.

Ví dụ Java 17:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class LayeredHttpTimeouts {
    public static void main(String[] args) throws Exception {
        long started = System.nanoTime();
        long operationLimit = Duration.ofSeconds(3).toNanos();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(700))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        long remaining = operationLimit -
            (System.nanoTime() - started);

        if (remaining <= 0) {
            throw new HttpTimeoutException("Operation deadline");
        }

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofNanos(remaining))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            System.out.println("HTTP " + response.statusCode());
            if (response.statusCode() == 504) {
                System.out.println(
                    "A gateway/proxy returned HTTP 504"
                );
            } else if (response.statusCode() == 200) {
                System.out.println(
                    "Received " + response.body().length + " bytes"
                );
            }

            if (System.nanoTime() - started > operationLimit) {
                throw new HttpTimeoutException(
                    "Operation finished after deadline"
                );
            }
        } catch (HttpConnectTimeoutException e) {
            System.err.println("Local connect timeout");
        } catch (HttpTimeoutException e) {
            System.err.println("Local client/request timeout");
        } catch (SSLHandshakeException e) {
            System.err.println("TLS handshake failed");
        } catch (IOException e) {
            System.err.println(
                "Network/I/O error: " + e.getClass().getSimpleName()
            );
        }
    }
}
```

Điểm cần nhớ:

- Bắt `HttpConnectTimeoutException` **trước** `HttpTimeoutException` vì nó là subclass.
- Nếu nhận được `HttpResponse` với `statusCode() == 504`, đó là **HTTP response thực tế** từ server/gateway trên đường đi, không phải exception `HttpTimeoutException` của Java.
- Với lỗi DNS/connect/TLS trước HTTP response, có thể không có `statusCode()` để đọc.
- `BodyHandlers.ofByteArray()` chỉ phù hợp body nhỏ; production cần byte limit/streaming phù hợp.
- `HttpRequest.timeout` quản lý một request theo Java API, **không tự bao trùm** mọi bước parse/validation sau `send()` hoặc workflow nhiều retry do ứng dụng thực hiện.
- Với `BodyHandlers.ofInputStream()`, `send()` có thể trả về khi body stream còn đang đọc; phải áp dụng deadline/cancellation phù hợp cho phần đọc sau đó.
- Code minh họa **một attempt GET** và cố ý không tự retry, vì retry là chính sách nghiệp vụ riêng.

### Server có thể hết hạn trước Java client

Với `request.timeout(3s)` và gateway upstream wait 1s, Java có thể nhận `504` ở khoảng 1 giây — không cần đợi đủ 3 giây để có exception. Ngược lại, gateway chờ 10 giây nhưng Java request timeout 3 giây thì Java có thể hủy trước, không có `504` trả về cho Java.

`api.example.test` là URL minh họa, không phải endpoint thực để chạy ngay. Không lấy ví dụ làm cam kết timing của một mạng thật.

## 19. JavaScript browser: một signal cho cả fetch và đọc body

Ở browser, có thể đặt deadline thao tác bằng `AbortSignal.timeout()` trong những môi trường hỗ trợ:

```javascript
async function loadOrder() {
  const signal = AbortSignal.timeout(3000);

  const response = await fetch("/api/orders/42", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal
  });

  if (!response.ok) {
    // Nếu gateway trả 504, ta đang có HTTP response thật.
    throw new Error("HTTP " + response.status);
  }

  const type = response.headers.get("content-type") ?? "";
  if (!type.toLowerCase().includes("application/json")) {
    throw new Error("Unexpected Content-Type: " + type);
  }

  // Đọc body trong cùng request/signal.
  return await response.json();
}
```

**Không tạo signal 3 giây mới cho `response.json()`** như thể phần tải body không tính trong operation. Trong Fetch, việc hủy signal có thể ảnh hưởng cả quá trình đọc body của response. Tuy nhiên timer JavaScript/AbortController không phải scheduler real-time và **không ngắt được CPU task đồng bộ** đang chạy quá lâu sau khi JSON đã parse.

### Phân biệt abort local với `504`

```javascript
try {
  const order = await loadOrder();
  console.log(order);
} catch (error) {
  console.error(error);
  // Hãy ghi rõ network/abort/error status trong telemetry.
}
```

Nếu `fetch` bị abort trước khi có response, thông thường **không có HTTP status**. Nếu gateway thực sự trả `504` trước deadline, `fetch` thường resolve `Response` với `status=504`, và code phải xử lý response lỗi.

Để biết nguyên nhân timeout ở đâu, cần **trace ID** và telemetry từ gateway/backend, không chỉ nội dung exception phía browser.

### Đừng biến mọi lỗi thành `504` giả

Sai:

```javascript
try {
  await loadOrder();
} catch (error) {
  throw new Error("HTTP 504"); // Sai: có thể là DNS, TLS, abort, parse...
}
```

Đúng hướng: phân loại **response HTTP thực**, lỗi kết nối, lỗi hủy, body parse và validation thành các nhãn khác nhau. Điều này giúp so sánh metric giữa client và server.

## 20. Đo bằng `curl`, DevTools và log gateway

Một lệnh `curl` giúp quan sát request từ phía client:

```bash
curl --silent --show-error \
  --connect-timeout 0.8 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  'https://api.example.test/orders/42'
```

Ý nghĩa:

- `--connect-timeout` giới hạn **pha thiết lập kết nối** theo semantics curl.
- `--max-time` giới hạn **một transfer** của curl; khi dùng `--retry` phải tính thêm nhiều attempt/backoff theo chính sách riêng.
- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **mốc tích lũy từ đầu transfer**, không phải từng duration độc lập để cộng thẳng.
- Khi curl timeout, exit code thường là **28** — đây **không phải HTTP status 28**.
- `-o /dev/null` phù hợp POSIX/Bash; trên Windows cần đường dẫn sink phù hợp như `NUL`.

### Theo dõi redirect và response cuối

```bash
curl --silent --show-error --location \
  --max-redirs 3 \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'redirects=%{num_redirects} total=%{time_total}s http=%{http_code}\n' \
  'https://api.example.test/reports/42'
```

Redirect sang host khác có thể phát sinh DNS/TLS mới. **Toàn chuỗi** cần chia deadline, không tự reset timeout cho mỗi URL nếu mục tiêu là end-to-end 3 giây.

Khi debug qua browser, mở **Developer Tools → Network**, xem Queueing/Stalled, DNS, Initial connection, SSL, Waiting (TTFB), Content Download. Tên mục và độ chính xác thay đổi theo trình duyệt; với connection reuse hoặc cache, một số giai đoạn có thể gần như 0.

### So sánh client timing với gateway timing

Giả sử:

```text
Client total duration:               2.900 s
Gateway request duration:            2.500 s
Gateway upstream header wait:        2.000 s
Orders application processing time:  1.700 s
Database query span:                 1.300 s
```

**Không cộng** các số trên như những giai đoạn độc lập: DB span có thể nằm bên trong Orders span, Orders nằm trong upstream wait, upstream wait nằm trong gateway request, và gateway request nằm trong client total.

Dùng **waterfall tracing/critical path** và xem mốc bắt đầu/kết thúc của mỗi span, cùng queueing và network overhead, để xác định tầng nào khiến deadline bị mất.

## 21. Kiểm thử timeout tại ranh giới từng tầng

Để xác định đúng một timeout trong hệ thống, dùng **mock upstream** hoặc môi trường thử nghiệm bạn được phép kiểm soát. Không cố ý giữ kết nối/chạy tải lớn trên production.

| Kịch bản kiểm thử | Hành vi dựng lên | Kỳ vọng cần xác minh |
|---|---|---|
| **A. Client ngắn hơn proxy** | Client 1s; proxy/upstream 5s | Client abort trước, gateway log client-disconnect; backend có thể tiếp tục |
| **B. Proxy ngắn hơn client** | Client 5s; proxy upstream read 1s; backend im lặng 2s | Nếu chưa gửi headers, proxy có thể trả `504` |
| **C. Backend timeout sớm** | Backend query 0.5s timeout; gateway 3s | Backend trả lỗi có kiểm soát nếu có handler; không mặc định `504` |
| **D. Upstream nhỏ giọt** | 1 byte/0.5s; read idle 1s; total deadline 3s | Read idle có thể không kích hoạt; total deadline phải kết thúc |
| **E. Client đọc chậm** | Proxy không ghi được downstream | Thử downstream send timeout, không chỉ upstream read |
| **F. Gateway đã gửi headers** | Upstream dừng giữa body | Client có thể nhận `200` nhưng body/stream bị cắt |
| **G. Slow request body** | Client ngừng gửi body > body idle | App/proxy có thể trả `408` hoặc đóng kết nối |
| **H. Redirect sang host mới** | `302 Location` khác origin | DNS/TLS và deadline chung được tính lại đúng |
| **I. Retry hai tầng** | Gateway và client đều retry | Đếm request downstream, không tạo retry storm |
| **J. POST đã commit rồi timeout** | Payment commit trước khi response bị hủy | Idempotency/đối soát tránh nhân đôi |
| **K. SSE có heartbeat** | Comment mỗi 10s, không có event nghiệp vụ | Kênh còn sống, nhưng business progress timeout độc lập |
| **L. Response `304`** | Conditional GET cache validation | Không chờ body JSON; cache dùng representation đã có |
| **M. Connection reuse HTTP/2** | Nhiều stream chung connection | Phân biệt stream timeout với connection idle |

### Quy trình thực hành 6 bước

1. Đặt **một deadline phía client** và ghi lại thời điểm bắt đầu bằng monotonic clock.
2. Đặt các timeout **có chủ đích** ở gateway và backend, ghi rõ semantics của từng setting.
3. Tạo mock endpoint có thể trì hoãn **headers**, **body**, **kết nối**, hoặc chủ động ngắt stream theo testcase.
4. Gửi request bằng `curl`/Java/browser, ghi **status thực hoặc exception**, elapsed và byte đã nhận.
5. Đối chiếu **gateway access/error log**, handler spans và DB events theo cùng request/trace ID.
6. Thay đổi **một tham số timeout một lần**, chạy lại và xác minh kết quả kỳ vọng.

Đừng tăng mọi timeout cùng lúc vì sẽ che mất dấu vết nguyên nhân.

## 22. Thiết kế chính sách timeout theo route và môi trường

Một chính sách triển khai rõ ràng nên tách:

| Loại endpoint | Cách đặt giới hạn |
|---|---|
| GET JSON nhỏ | Client total deadline ngắn, gateway upstream read đủ, backend per-call nhỏ hơn remaining |
| POST tạo đơn/thanh toán | Deadline và idempotency/đối soát; xử lý outcome không chắc chắn |
| Upload lớn | Giới hạn body size, upload idle, throughput và tổng thời gian hợp lý |
| Download file lớn | Streaming/range, byte/throughput/idle limits, total budget theo file |
| SSE/long polling | Establishment timeout, heartbeat, stream lifetime, progress deadline riêng |
| Job nặng nhiều phút | Cân nhắc `202 Accepted` và endpoint kiểm tra trạng thái thay vì một response đồng bộ rất dài |

### Checklist khi thay đổi production

- [ ] Xác định đường đi request: client → CDN/LB → gateway → backend → downstream.
- [ ] Liệt kê timeout **đã cấu hình ở từng hop**, đơn vị và semantics, không chỉ default được đoán.
- [ ] Phân biệt connect, header wait, idle read/write, handler, DB và total deadline.
- [ ] Có **operation budget** chung; downstream nhận remaining time trong ranh giới tin cậy.
- [ ] Có margin đủ cho network, response serialization, transfer và parse.
- [ ] Retry được giới hạn và không chồng tầng không kiểm soát; có backoff/jitter.
- [ ] POST có tác dụng phụ có idempotency hoặc cách đối soát outcome.
- [ ] Có log/trace ID, attempt, stage, status, elapsed và timeouts riêng.
- [ ] Body streaming, redirect, cache và HTTP version được kiểm thử.
- [ ] Test trường hợp `200` nhưng body không hoàn chỉnh.
- [ ] Mọi thay đổi có đo p50/p95/p99 và tỉ lệ lỗi, không chỉ “timeout ít hơn”.

**Cấu hình timeout không phải một cuộc đua tăng giá trị lớn nhất.** Đặt ngắn quá gây lỗi giả; đặt dài quá giữ kết nối/thread/DB tài nguyên và có thể tạo cascade failure. Mục tiêu là giới hạn đúng phạm vi dựa trên SLO, tính chất endpoint, mức độ ổn định của mạng và khả năng phục hồi hệ thống.

## 23. Bài tập tự kiểm tra

**Câu 1.** Browser timeout sau 2 giây, gateway cho phép upstream 5 giây. Có chắc browser sẽ nhận `504` ở giây thứ hai không?

**Đáp án:** Không. Browser có thể hủy cục bộ mà không có HTTP response. Gateway không bắt buộc tạo `504` chỉ vì client đã ngừng chờ.

**Câu 2.** Gateway hết `proxy_read_timeout` khi upstream không gửi byte. HTTP status nào thường có thể xuất hiện nếu gateway chưa gửi headers cho client?

**Đáp án:** `504 Gateway Timeout` có thể được gateway tạo ra, tùy cấu hình và tình huống lỗi. Nếu headers đã gửi thì không thể đổi status đã gửi thành `504`.

**Câu 3.** `proxy_read_timeout 5s` có đảm bảo mọi response hoàn tất trong 5 giây không?

**Đáp án:** Không. Với NGINX, nó giới hạn khoảng giữa các lần đọc upstream, không phải tổng toàn response.

**Câu 4.** `keepalive_timeout 30s` có bắt response body đang truyền dừng sau 30 giây không?

**Đáp án:** Không nên hiểu vậy. Keep-alive idle thường quản lý connection nhàn rỗi **giữa** các request, không phải hard deadline của một active response.

**Câu 5.** Backend query timeout 1 giây rồi trả `503`, gateway upstream timeout 3 giây. Client có nhất thiết thấy `504` không?

**Đáp án:** Không. Nếu backend trả `503` hợp lệ đúng hạn, gateway thường có thể chuyển response đó tới client. `504` là một loại timeout ở gateway, không phải mọi lỗi DB.

**Câu 6.** NGINX log `499` có phải status chuẩn HTTP để client kiểm tra bằng `response.status === 499` không?

**Đáp án:** Không. `499` là mã log phi chuẩn của NGINX; khi client đã đóng kết nối thường không còn response status đó để đọc.

**Câu 7.** Client nhận `200 OK` rồi body bị ngắt giữa JSON. Dữ liệu có được xem là thành công đầy đủ không?

**Đáp án:** Không. Status đã đến nhưng body thiếu; phải xử lý lỗi framing/stream/parse, không dùng dữ liệu nửa chừng.

**Câu 8.** Một service nhận header remaining timeout là 10.000 ms, nhưng local max chỉ 2.000 ms. Nên cấp bao nhiêu cho công việc?

**Đáp án:** Tối đa 2.000 ms trước khi trừ elapsed/margin, nếu header đến từ nguồn đáng tin. Không cho caller phá local resource limit.

**Câu 9.** Client 3 attempts, gateway 2 attempts, backend 3 Inventory attempts. Có thể xảy ra tối đa bao nhiêu downstream calls nếu mọi attempt đều chạy?

**Đáp án:** Về mặt nhân số lần thử minh họa, `3 × 2 × 3 = 18`. Điều này cho thấy retry ở nhiều tầng có thể khuếch đại tải.

**Câu 10.** Vì sao retry `POST /payments` sau client timeout có thể nguy hiểm?

**Đáp án:** Backend có thể đã commit payment nhưng response không tới client. Cần idempotency/tra cứu trạng thái hoặc đối soát.

**Câu 11.** Nếu CDN trả `504` dưới dạng HTML, client đã gửi `Accept: application/json` có được gọi `response.json()` ngay không?

**Đáp án:** Không. Cần xem status và `Content-Type` response thực tế; hạ tầng có thể trả trang lỗi HTML.

**Câu 12.** `HttpClient.connectTimeout(700ms)` của Java có tự đổi proxy upstream timeout hay DB statement timeout không?

**Đáp án:** Không. Nó là cấu hình ở HTTP client cho việc thiết lập kết nối mới theo API, không điều khiển hạ tầng từ xa.

**Câu 13.** SSE có heartbeat 10 giây một lần nhưng 5 phút không có event nghiệp vụ. Điều đó có phải “không timeout” hoàn toàn không?

**Đáp án:** Không. Kênh có thể còn sống theo idle timeout, nhưng business progress deadline có thể đã hết.

**Câu 14.** Vì sao không được cộng thời gian client total, gateway request, handler và DB query để tìm tổng latency?

**Đáp án:** Các khoảng thường **lồng nhau**; cộng sẽ đếm hai lần. Dùng timeline/waterfall và critical path.

**Câu 15.** Một client HTTP/2 tái sử dụng connection đã mở. Connect timeout được áp lại nguyên vẹn cho mỗi stream mới chứ?

**Đáp án:** Không. Stream trên connection sẵn có không cần thiết lập transport mới; phải dùng request/stream deadline và giới hạn phù hợp.

## Ghi nhớ

- **Mỗi tầng có đồng hồ riêng:** client, CDN/LB, reverse proxy, application server, downstream và DB. Timeout của tầng này **không tự điều khiển** tầng khác.
- **Connect, đọc request, upstream read idle, downstream send, handler và DB timeout không tương đương.** Tên setting và mốc đo phải được xác minh theo sản phẩm thực tế.
- **`408`** liên quan server chưa nhận request đủ hạn; **`504`** thường do gateway chờ upstream quá hạn; **`499`** là mã log phi chuẩn của NGINX. Local timeout có thể **không có status HTTP**.
- **Status `200` tới sớm không chứng minh body hoàn chỉnh.** Khi stream bị ngắt sau headers, proxy có thể không đổi được status đã gửi; client phải kiểm tra framing và parse.
- **Một deadline chung** qua retry, redirect và nhiều hop giúp tránh cấp lại full timeout. Truyền remaining time trong ranh giới tin cậy và áp local max.
- **Cancellation không bảo đảm rollback**. Đặc biệt với POST/payment, phải thiết kế idempotency hoặc đối soát trạng thái.
- Chẩn đoán bằng **tracing nhiều hop, status thực, exception type, stage duration và độ dài body**. Điều chỉnh từng timeout dựa trên SLO và thử nghiệm có kiểm soát.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: 408, 502, 503, 504, Retry-After, idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching và conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: multiplexing, streams, flow control](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [NGINX — ngx_http_proxy_module: proxy_connect_timeout / proxy_send_timeout / proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — ngx_http_core_module: client_body_timeout, client_header_timeout, send_timeout, keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — manpage: --connect-timeout, --max-time, --write-out](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
