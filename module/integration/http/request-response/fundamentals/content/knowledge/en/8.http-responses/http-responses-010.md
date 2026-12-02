# Phản hồi do máy chủ gốc tạo và phản hồi do trung gian tạo

Client gửi `GET /v1/products/42` và nhận `HTTP/1.1 200 OK`. Ta thường nói “server trả `200`”, nhưng trong hệ thống thật, **server nào** đã quyết định trả mã đó? Đó có thể là **máy chủ gốc** (*origin server*) xử lý tài nguyên, hoặc một **thành phần trung gian** như reverse proxy, API gateway, CDN, HTTP cache hay lớp bảo vệ WAF.

Phân biệt nguồn tạo phản hồi rất quan trọng khi gặp những tình huống tưởng như mâu thuẫn:

- API origin hoạt động bình thường, nhưng người dùng nhận `502 Bad Gateway` vì reverse proxy không đọc được phản hồi upstream.
- Origin có phiên bản dữ liệu mới, nhưng client vẫn nhìn thấy `200 OK` với bản cũ được cache phục vụ.
- Request bị WAF chặn bằng `403 Forbidden` **trước khi đến origin**, nên log ứng dụng không có request đó.
- Origin tạo `301 Moved Permanently`, nhưng gateway sửa `Location` sai host khiến client đi nhầm địa chỉ.
- Origin đã thực hiện `POST`, nhưng gateway hết thời gian chờ rồi trả `504 Gateway Timeout`; client **không được kết luận** thao tác chắc chắn chưa xảy ra.

Bài học thuộc chương **Phản hồi HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu là đọc chính xác đường đi request–response từ URL, method, status, headers, body, phiên bản giao thức đến kết nối; phân tích cache, redirect, content negotiation và lỗi truyền tải **qua nhiều chặng**, thay vì mặc định tất cả response đều do ứng dụng cuối cùng tạo.

## 1. Các vai trò trong một hành trình HTTP

Hãy hình dung một website hoặc API chạy sau hạ tầng phân phối:

```mermaid
flowchart LR
    C["Client / browser / SDK"] --> E["CDN edge / reverse proxy"]
    E --> W["WAF / API gateway"]
    W --> O["Origin / ứng dụng"]
    O --> D["Database / dịch vụ nghiệp vụ"]
    O --> W
    W --> E
    E --> C
```

Đường đi thực tế có thể có thêm load balancer, service mesh, forward proxy hoặc một số lớp được gộp lại. Không phải request nào cũng đến đủ mọi chặng; cache hit hoặc WAF block có thể khiến luồng **dừng sớm**.

### 1.1. Máy chủ gốc (*origin server*)

**Origin** là thành phần chịu trách nhiệm đưa ra phản hồi có thẩm quyền cho tài nguyên đích theo ngữ nghĩa HTTP, ví dụ ứng dụng triển khai `GET /v1/products/42`. Origin có thể:

- Trả `200 OK` kèm JSON của sản phẩm.
- Trả `201 Created` sau khi tạo đơn hàng.
- Trả `404 Not Found` khi tài nguyên không tồn tại hoặc không được tiết lộ.
- Trả `409 Conflict` khi request xung đột trạng thái.
- Trả `304 Not Modified` cho conditional GET/HEAD khi validator phù hợp.

Origin không đồng nghĩa với cơ sở dữ liệu. Một ứng dụng có thể đóng vai trò origin dù nó gọi thêm nhiều dịch vụ nội bộ để tạo kết quả.

### 1.2. Thành phần trung gian (*intermediary*)

Một số kiểu trung gian phổ biến:

| Thành phần | Vai trò thường gặp | Có thể tạo response trước khi đến origin không? |
|---|---|---|
| **Forward proxy** | Đại diện cho client khi truy cập mạng ngoài | Có: ví dụ chính sách truy cập hoặc yêu cầu proxy authentication |
| **Reverse proxy** | Nhận request bên ngoài rồi chuyển tới origin | Có: `502`, `504`, redirect hoặc trang lỗi cấu hình |
| **API gateway** | Định tuyến, xác thực, hạn mức, quản lý API | Có: `401`/`403`/`429`/`503` tùy chính sách |
| **CDN edge** | Phục vụ nội dung gần client, cache và bảo vệ | Có: cache hit, redirect, chặn truy cập hoặc lỗi edge |
| **HTTP cache** | Lưu và tái sử dụng phản hồi được phép cache | Có thể phục vụ response từ bản lưu hoặc xử lý yêu cầu có điều kiện |
| **WAF** | Lọc request theo chính sách bảo vệ | Có: thường là `403` hoặc phản hồi chặn riêng |
| **Service mesh proxy** | Truyền request giữa dịch vụ, quản lý timeout/retry | Có: response lỗi khi không tới được upstream |

Một sản phẩm có thể thực hiện **nhiều vai trò cùng lúc**: CDN vừa là reverse proxy, cache vừa là thành phần bảo vệ. Không phân loại một response chỉ dựa trên tên nhà cung cấp.

### 1.3. Đừng nhầm forward, generate và serve from cache

Đối với một phản hồi mà client nhìn thấy, hãy đặt ba câu hỏi khác nhau:

1. **Ai tạo status, headers và body ban đầu?** Origin hay một trung gian?
2. **Ai gửi response cho client ở chặng cuối?** Có thể luôn là proxy gần client, dù nội dung do origin tạo.
3. **Có liên hệ tới origin trong request này không?** Cache hit có thể không cần; cache miss hoặc revalidation có thể cần.

Ví dụ: CDN trả cho client body JSON được origin tạo hôm trước. CDN là **bên gửi response hiện tại**, nhưng dữ liệu có **nguồn gốc từ origin** và đang được **phục vụ từ cache**. Gọi mọi cache hit là “origin vừa trả 200” là không chính xác; gọi toàn bộ body là “CDN tự tạo dữ liệu nghiệp vụ” cũng sai.

## 2. Bốn kiểu đường đi phản hồi cốt lõi

| Tình huống | Origin có được hỏi trong request hiện tại? | Ai quyết định response client nhận? | Ví dụ |
|---|---|---|---|
| **Origin trực tiếp** | Có | Origin tạo phản hồi, client nhận trực tiếp | `200 application/json` |
| **Origin được proxy chuyển tiếp** | Có | Origin tạo kết quả, proxy chuyển tiếp và có thể chỉnh một số headers | `201 Created` qua gateway |
| **Cache hit** | Thường không | Cache phục vụ representation đã lưu theo quy tắc cache | `200 OK` kèm `Age`/`Cache-Status` |
| **Trung gian tự sinh response** | Có thể không, hoặc đã thử upstream nhưng thất bại | Gateway/proxy/CDN/WAF tự quyết định status và body | `403` do WAF, `502`/`504` do gateway |

Chính vì vậy, **status code đơn lẻ không chứng minh nguồn tạo response**. Một `404` có thể do origin, gateway định tuyến không ra endpoint, WAF chủ động che giấu tài nguyên hoặc cache đang phục vụ bản `404` được phép lưu.

### 2.1. Cùng status 200 nhưng hành trình khác nhau

Giả sử origin có API:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=120
ETag: "product-42-v3"
Connection: close

{"id":42,"price":125000}
```

Một reverse proxy/cache có thể lưu phản hồi hợp lệ đó. Request tương tự đến sau có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=120
ETag: "product-42-v3"
Age: 35
Cache-Status: EdgeCache; hit; ttl=85
Via: 1.1 edge.example.test
Connection: close

{"id":42,"price":125000}
```

Ở lần sau, origin **có thể không nhận request mới nào**. Body và ETag bắt nguồn từ representation lưu trước; cache gửi response và bổ sung metadata. Hai `200` có cùng dữ liệu và cùng ngữ nghĩa ứng dụng nhưng **khác đường đi vận hành**.

Các trường `Age`, `Cache-Status` và `Via` trong ví dụ chỉ minh họa **khi tầng cache/proxy được cấu hình cung cấp chúng**. Không phải response qua CDN nào cũng có đủ cả ba.

### 2.2. Một lỗi do trung gian sinh ra

Origin có thể đang quá tải hoặc không phản hồi trong thời hạn. Gateway trả:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: edge-req-92f1
Via: 1.1 gateway.example.test
Connection: close

{
  "type": "https://gateway.example.test/problems/upstream-timeout",
  "title": "Upstream did not respond in time",
  "status": 504,
  "requestId": "edge-req-92f1"
}
```

Ở đây gateway là **bên tạo response `504`**. Không thể suy ra origin cũng đã trả `504`, hoặc origin chưa xử lý gì: có thể gateway đã gửi request đi và **chờ quá lâu**. Ngoài ra, không phải gateway nào cũng dùng Problem Details; nhiều sản phẩm trả HTML hoặc body rỗng.

## 3. Phản hồi do origin tạo nhưng đi qua trung gian

Khi proxy chuyển tiếp phản hồi origin, nội dung nhìn thấy không nhất thiết giống **từng byte header** ban đầu:

- Proxy có thể thêm `Via`, thông tin cache, mã correlation hoặc security headers.
- Proxy có thể loại bỏ/điều chỉnh những **hop-by-hop fields** không phù hợp qua chặng tiếp theo.
- Gateway có thể chuyển đổi phiên bản HTTP ở hai bên, ví dụ client nói HTTP/2 nhưng upstream nói HTTP/1.1.
- Một số proxy có thể nén/giải nén hoặc biến đổi representation nếu được phép và cấu hình như vậy.
- Reverse proxy có thể điều chỉnh URI bên ngoài trong `Location` hoặc cookie attributes theo cấu hình.

Tuy nhiên, proxy **không được** tùy tiện thay đổi ngữ nghĩa của response: status, representation metadata, validator và framing phải được xử lý theo quy tắc HTTP. “Chạy qua proxy” không có nghĩa mọi thay đổi đều hợp lệ.

### 3.1. Ví dụ hai chặng HTTP có phiên bản khác nhau

```text
Client --HTTP/2--> Gateway --HTTP/1.1--> Origin

Origin -> Gateway:
  HTTP/1.1 200 OK
  Content-Type: application/json
  ...

Gateway -> Client:
  :status: 200          (HTTP/2 pseudo-header)
  content-type: application/json
  ...                   (HTTP/2 HEADERS/DATA frames)
```

Trong HTTP/1.1 có **status line** và cách xác định content theo framing của phiên bản này. HTTP/2/HTTP/3 có `:status`, truyền các trường qua frames, **không có HTTP/1.1 reason phrase trên wire**. Khác biệt hình thức này **không chứng minh** response do gateway tự sinh; nó có thể chỉ là được chuyển tiếp qua các phiên bản HTTP.

### 3.2. Kết nối mạng không phải nguồn gốc response

Một request đã đi tới gateway có thể không tạo kết nối TCP/TLS mới tới origin vì gateway **tái sử dụng upstream connection**. Ngược lại, gateway cũng có thể mở nhiều kết nối nội bộ. Tương tự, client có thể tái sử dụng một kết nối HTTP/2 với CDN cho nhiều request.

Để chẩn đoán, phân biệt:

- **Client ↔ gateway:** DNS/TLS/HTTP version, timeout, status nhận được.
- **Gateway ↔ origin:** chọn upstream, kết nối, timeout, response từ origin.
- **Origin ↔ backend:** truy vấn database, gọi service, tính toán nghiệp vụ.

Việc client nhận một HTTP status hợp lệ từ gateway chỉ chứng minh rằng **chặng cuối đã đưa ra response**; không bảo đảm chặng origin hoặc backend đã hoàn tất như mong đợi.

## 4. Phản hồi do trung gian tự tạo: những tình huống phổ biến

### 4.1. Không thể kết nối hoặc đọc phản hồi upstream: 502

`502 Bad Gateway` mô tả tình huống một server đóng vai trò gateway/proxy **nhận phản hồi không hợp lệ từ upstream** khi cố xử lý request. Các lỗi kết nối hoặc lỗi giao thức ở chặng upstream cũng thường được gateway ánh xạ thành 502 theo thiết kế triển khai.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /v1/products/42
    G->>O: Forward GET
    O--xG: Kết nối lỗi / phản hồi không hợp lệ
    G-->>C: 502 Bad Gateway + body do gateway tạo
```

Client biết **HTTP response 502 được nhận từ gateway**, nhưng chưa biết chính xác root cause. Cần xem log gateway: DNS upstream, TLS giữa gateway-origin, thời điểm reset stream, phản hồi sai framing hoặc cấu hình route.

Không suy ra ứng dụng origin đã trả `502` chỉ vì client thấy `502`.

### 4.2. Chờ upstream quá lâu: 504

`504 Gateway Timeout` có nghĩa gateway/proxy **không nhận được phản hồi kịp thời** từ upstream cần thiết để hoàn thành request.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /v1/payments
    G->>O: POST /v1/payments
    Note over O: Có thể đã bắt đầu hoặc hoàn tất xử lý
    O--xG: Không có response kịp timeout
    G-->>C: 504 Gateway Timeout
    Note over C: Không biết payment đã được thực hiện hay chưa
```

**Đây là điểm đặc biệt quan trọng với request có tác dụng phụ.** `504` không cam kết rằng origin đã rollback hoặc chưa thực hiện thanh toán/đặt hàng. Khi retry `POST`, cần cơ chế **idempotency key**, tra cứu trạng thái và giới hạn retry theo API contract; không đơn giản “thấy 504 thì gửi lại”.

### 4.3. Dịch vụ tạm không khả dụng: 503

`503 Service Unavailable` có thể được tạo bởi **origin** đang bảo trì/quá tải hoặc **gateway** từ chối nhận thêm request vì upstream pool đang không khả dụng. Có thể gặp:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
Connection: close

Dịch vụ tạm thời không khả dụng.
```

`Retry-After: 30` gợi ý client chờ **30 giây** trước khi thử lại, không đảm bảo request tiếp theo thành công. `503` **không đủ để xác định origin hay gateway tạo**; cần telemetry và cấu hình các chặng.

### 4.4. WAF, xác thực và rate limit ở edge

Một WAF hoặc API gateway có thể chặn request trước origin:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: edge-req-7392
Connection: close

{
  "type": "https://api.example.test/problems/request-blocked",
  "title": "Request denied",
  "status": 403,
  "requestId": "edge-req-7392"
}
```

Một gateway khác có thể trả `401 Unauthorized` với `WWW-Authenticate` khi thiếu xác thực, hoặc `429 Too Many Requests` khi vượt giới hạn. Những mã tương tự **cũng có thể do origin tạo**. Hãy đọc thành phần được cấu hình quản lý xác thực/hạn mức, thay vì đoán từ status.

### 4.5. Proxy yêu cầu xác thực: 407

Trong tình huống client sử dụng **forward proxy**, một phản hồi đặc trưng là:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-proxy"
Content-Length: 0

```

`407` cùng `Proxy-Authenticate` liên quan **xác thực proxy**, khác `401` với `WWW-Authenticate` đối với tài nguyên đích. Header `Proxy-Authorization` nếu được sử dụng thuộc quan hệ với proxy thích hợp, **không phải token để tự chuyển tiếp cho origin**. Trong hệ thống thật cần sử dụng phương pháp xác thực/transport an toàn, không suy ra rằng ví dụ Basic ở đây là khuyến nghị triển khai ngoài môi trường thử nghiệm.

### 4.6. Redirect do edge hoặc gateway

Một CDN có thể tự tạo:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.test/docs
Content-Length: 0

```

Ví dụ chuyển từ domain cũ sang domain mới hoặc chính sách HTTPS. Origin có thể **không nhận request này**. Khi redirect xảy ra ngoài dự kiến, hãy kiểm tra nơi áp dụng quy tắc: CDN page rule, reverse proxy routing, gateway policy hay application handler.

## 5. Những dấu vết trong response headers

Không có một header phổ quát, bắt buộc, được bảo mật bằng mật mã để khẳng định “response này do origin tạo” hay “response này do gateway tạo”. Các header sau chỉ là **dấu hiệu để điều tra**, cần đối chiếu log/tracing và cấu hình:

| Header/dữ liệu | Có thể giúp trả lời | Giới hạn diễn giải |
|---|---|---|
| `Via` | Những proxy trung gian nào đã chuyển tiếp thông điệp? | Có thể bị ẩn/lược bớt ở ranh giới tin cậy; không chứng minh ai tạo body |
| `Age` | Ước lượng tuổi response trong hệ thống cache theo HTTP | Không phải thời gian trễ mạng; thiếu header không chứng minh cache miss |
| `Cache-Status` | Cache báo hit/miss, đường đi và metadata khi được cấu hình | Không phải mọi cache đều hỗ trợ; giá trị do hệ thống gửi |
| `X-Cache`, `CF-Cache-Status` hoặc header vendor | Dấu hiệu cache/edge theo nhà cung cấp | Không phải chuẩn chung; ý nghĩa khác nhau giữa sản phẩm |
| `Server` | Nhãn phần mềm/server được cấu hình công bố | Có thể bị thay đổi hoặc che; không đáng tin để quy trách nhiệm |
| `X-Request-ID`, `Traceparent` | Ghép request ở các tầng quan sát | Cần log/trace nội bộ; ID không phải chứng cứ nguồn tạo |
| `Date` | Thời điểm phát sinh thông điệp theo quy tắc HTTP | Có thể phản ánh thời điểm response gốc; không phải đồng hồ đo trực tiếp end-to-end |
| `Content-Type` | Body thực nhận là JSON, HTML, ảnh... | Không chỉ ra origin hay gateway; lỗi gateway có thể là HTML |
| `Location` | URI liên quan theo status (redirect hoặc tài nguyên tạo mới) | Không chứng minh ai đã quyết định redirect |

### 5.1. Via: dấu vết của chặng chuyển tiếp

Ví dụ:

```http
Via: 1.1 edge.example.test, 1.1 gateway.example.test
```

`Via` được quy định cho các proxy chuyển tiếp HTTP để báo thông tin về các chặng nhận/chuyển thông điệp. Tên trong Via có thể là **pseudonym** thay vì hostname thật, và hệ thống có thể thực hiện cơ chế ẩn danh ở ranh giới tin cậy. Khi thấy Via, có lý do để kiểm tra các chặng đó; **không kết luận** chặng cuối trong Via đã tạo status/body.

Đặc biệt, response do gateway tự sinh có thể không có cùng dấu vết Via như một response được chuyển tiếp qua tất cả upstream. Vì vậy cả **có** và **không có** Via đều không đủ để phân loại nguồn gốc tuyệt đối.

### 5.2. Age: tuổi cache không phải độ trễ

`Age: 35` biểu thị số giây ước lượng kể từ khi response được tạo hoặc được origin xác thực lại, theo cách HTTP cache tính tuổi hiện tại. Nó **không có nghĩa request vừa mất 35 giây**, và không bảo đảm nội dung là bản mới nhất ngoài quy tắc cache.

`Age` có thể tăng khi response được phục vụ từ cache ở nhiều chặng. Các cache directives như `max-age`, `s-maxage`, `no-cache` và `must-revalidate` ảnh hưởng khả năng tái sử dụng, cùng các điều kiện khác như authorization và `Vary`.

### 5.3. Cache-Status: quan sát cache theo RFC 9211

Header `Cache-Status` chuẩn hóa cách cache công bố hoạt động của nó. Ví dụ:

```http
Cache-Status: EdgeCache; hit; ttl=85
```

Trong ngữ cảnh cấu hình minh họa, cache tên `EdgeCache` báo **hit** và TTL còn lại khoảng 85 giây. Nó có thể cho biết thêm thông tin về việc forward/miss theo các tham số chuẩn. Ở nhiều hệ thống, ta sẽ thấy header vendor khác hoặc **không có header cache nào**; không coi chúng là bằng chứng tuyệt đối.

### 5.4. Trace, correlation và vị trí phát sinh lỗi

Mã tương quan do gateway tạo, ví dụ `X-Request-ID: edge-req-92f1`, giúp tìm log tại edge. Origin cũng có thể tạo ID riêng. Nếu muốn điều tra nhiều tầng, cần một cách **truyền hoặc liên kết ngữ cảnh** được thống nhất.

Trong hệ thống phân tán, `traceparent` (W3C Trace Context) có thể mang trace ID, parent span ID và cờ lấy mẫu. Tuy nhiên trace có thể không có đủ spans hoặc không được bật, và dữ liệu trace **không được phép mở công khai** chỉ vì client có ID.

## 6. Caching làm thay đổi đường đi response

Cache là nơi dễ nhầm nhất giữa **nguồn gốc representation** và **bên gửi response hiện tại**.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as CDN Cache
    participant O as Origin
    C->>K: GET /v1/products/42
    K->>O: GET (cache miss)
    O-->>K: 200 + ETag + Cache-Control + JSON
    K-->>C: 200 + JSON
    Note over K: Lưu representation nếu hợp lệ
    C->>K: GET /v1/products/42 (lần sau)
    K-->>C: 200 + JSON + Age / Cache-Status
    Note over O: Có thể không nhận request thứ hai
```

### 6.1. Hit, miss, stale và revalidation

Các khái niệm nên tách biệt:

- **Cache miss:** không có response lưu phù hợp để dùng; cache có thể chuyển request đến upstream.
- **Fresh cache hit:** response lưu vẫn còn tươi và phù hợp cache key/headers; có thể phục vụ mà không gọi origin.
- **Stale response:** bản lưu đã quá hạn tươi; cache chỉ được dùng lại khi các quy tắc HTTP caching và directives cho phép.
- **Revalidation:** cache gửi request có điều kiện dựa trên validator như `ETag`/`Last-Modified`. Origin có thể trả `304 Not Modified`, cho phép cache cập nhật metadata và dùng lại body cũ.

Ví dụ:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v3"

HTTP/1.1 304 Not Modified
ETag: "product-42-v3"
Cache-Control: public, max-age=120

```

`304` **không có response body**. Nếu cache đang có representation phù hợp, nó có thể kết hợp metadata mới với bản lưu theo quy tắc RFC 9111 và phục vụ content cho client khi cần. Một client quan sát phía ngoài cache có thể **không nhìn thấy 304 upstream**, vì cache xử lý xác thực nội bộ. Với conditional request từ chính client, cache cũng có thể thực hiện xử lý điều kiện theo quy tắc HTTP khi có bản lưu phù hợp.

### 6.2. Vary và content negotiation

Cùng URL có thể có nhiều representation:

```http
GET /guide HTTP/1.1
Host: docs.example.test
Accept-Language: vi
Accept-Encoding: gzip

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300
Connection: close

[Các byte HTML đã nén gzip]
```

Phần trong ngoặc vuông là **chú thích** cho content binary. Cache cần xem `Vary` và các request headers liên quan khi chọn đúng biến thể. Nếu cache trả nội dung tiếng Anh/gzip cho client cần tiếng Việt/không hỗ trợ gzip, lỗi có thể nằm ở **cache key, Vary hoặc content negotiation của proxy/origin**, không nhất thiết ở business handler.

### 6.3. Cache và phản hồi lỗi

Một số status như `404 Not Found` **có thể được cache** theo HTTP caching rules. Vì thế:

- Một `404` lâu hơn mong đợi có thể đến từ **negative caching**, dù tài nguyên vừa được tạo.
- Một `200` cũ có thể tồn tại ở edge dù origin đã cập nhật.
- Một lỗi `503` có thể được gửi từ origin hoặc edge; không mặc định mọi `5xx` đều là phản hồi đang cache.
- Một response chứa thông tin cá nhân cần chính sách cache đúng, ví dụ `private` hoặc `no-store` khi phù hợp; không dựa vào `Content-Type: application/json` để bảo vệ dữ liệu.

Khi xử lý, xem status, `Cache-Control`, `Age`, `Vary`, `ETag`, dấu vết cache và quyền truy cập. Không yêu cầu “tắt cache toàn bộ” trước khi xác định vấn đề.

### 6.4. Biến đổi nội dung và validator

Một proxy có thể được cấu hình nén response hoặc tối ưu tài nguyên, nhưng việc biến đổi cần tuân thủ HTTP semantics; directive `Cache-Control: no-transform` là một tín hiệu hạn chế các phép biến đổi không được phép.

Nếu một representation được chuyển từ không nén sang `Content-Encoding: gzip`, **độ dài byte, Content-Length và strong ETag** của biến thể có thể phải được xử lý lại. Không được giữ `Content-Length` của body chưa nén để mô tả byte gzip đã truyền. Trong HTTP/1.1, `Transfer-Encoding: chunked` là framing theo chặng, khác `Content-Encoding: gzip` của representation.

Một response có `Content-Type` hoặc `Content-Encoding` sai có thể do origin tạo sai hoặc proxy chỉnh sai. Cần so sánh hai chặng trước/sau trung gian để xác định lỗi thực tế.

## 7. Redirect và Location trên đường đi qua gateway

`Location` không luôn do ứng dụng origin sinh. CDN/reverse proxy có thể tạo redirect vì thay đổi domain, thêm HTTPS, chuẩn hóa đường dẫn, chuyển phiên bản API hoặc thực thi chính sách.

So sánh:

```http
HTTP/1.1 301 Moved Permanently
Location: https://www.example.test/new-path
Content-Length: 0

```

và:

```http
HTTP/1.1 201 Created
Location: /v1/orders/812
Content-Length: 0

```

Ở `301`, Location là **đích cho request chuyển hướng**. Ở `201`, Location xác định **tài nguyên chính vừa tạo**. Dù origin hay trung gian tạo response, **ngữ nghĩa vẫn phụ thuộc status**; không có quy tắc rằng cứ thấy Location là phải tự follow.

### 7.1. Host và scheme bên ngoài có thể khác upstream

Ví dụ:

```text
Client: https://api.example.test/v1/orders
Gateway -> Origin: http://orders-internal:8080/v1/orders
Origin trả: Location: http://orders-internal:8080/v1/orders/812
Gateway -> Client: ?
```

Nếu origin tạo absolute Location bằng địa chỉ nội bộ không phù hợp, client có thể không truy cập được hoặc bị lộ tên host nội bộ. Hệ thống nên cấu hình ứng dụng biết **public origin URI** hoặc có quy tắc rewrite đáng tin cậy. Các header như `Forwarded` (chuẩn) và `X-Forwarded-Host`/`X-Forwarded-Proto` (phổ biến theo hệ thống) có thể trợ giúp, nhưng **chỉ được tin khi đến từ proxy được kiểm soát**. Tin tùy tiện header do client gửi có thể dẫn đến host-header poisoning, redirect giả và sinh link sai.

### 7.2. Redirect giữ hay đổi method

Redirect do gateway tạo vẫn có những quy tắc HTTP như redirect do origin:

| Status | Ý nghĩa cần nhớ |
|---|---|
| `301`, `302` | Với `POST`, một số user agent có thể đổi request tiếp theo thành `GET` vì tương thích lịch sử |
| `303 See Other` | Thường hướng đến `GET` tài nguyên kết quả, ví dụ mẫu POST/Redirect/GET |
| `307 Temporary Redirect` | Khi follow, không đổi method |
| `308 Permanent Redirect` | Khi follow, không đổi method |

Client phải kiểm tra URL đích, origin mới, token/credential, scheme, số hop và khả năng phát lại body nếu có. Một redirect đến domain khác **không cho phép** tự động gửi `Authorization` hoặc payload nhạy cảm sang domain đó.

## 8. Content-Type, body lỗi và Problem Details từ trung gian

Ứng dụng có thể chuẩn hóa mọi lỗi dưới `application/problem+json` (RFC 9457), nhưng tầng trung gian chưa chắc tuân thủ contract đó.

Ví dụ origin dự kiến:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"https://api.example.test/problems/invalid-input","title":"Invalid input","status":422}
```

Khi origin không truy cập được, gateway có thể trả:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8
Cache-Control: no-store
Connection: close

<html><body>Gateway error</body></html>
```

**Client phải đọc Content-Type thực nhận**, không bắt buộc parse JSON cho mọi status lỗi. Cần có fallback an toàn khi gặp HTML, plain text hoặc body rỗng, kể cả khi service contract thông thường dùng Problem Details.

### 8.1. Trách nhiệm chuẩn hóa lỗi nhiều tầng

Hệ thống có thể:

1. Để gateway trả các lỗi riêng, và SDK có fallback riêng cho lỗi trung gian.
2. Cấu hình gateway tạo Problem Details nhất quán khi nó chủ động tạo `4xx`/`5xx`.
3. Đặt một lớp xử lý lỗi chung, nhưng **phải giữ đúng HTTP status**, headers quan trọng và không che nguyên nhân upstream.

Nếu gateway muốn “đổi hết `502`/`504` thành `200 OK` để frontend dễ parse”, đó thường là một thiết kế sai: HTTP observability, retry logic và thành phần trung gian khác sẽ mất ngữ nghĩa thất bại.

### 8.2. Request ID theo chặng

Giả sử:

```text
Client thấy: X-Request-ID: edge-req-92f1
Gateway log: edge-req-92f1 -> upstreamRequestId=origin-req-8a41
Origin log: origin-req-8a41
```

Nếu support chỉ tra `origin-req-8a41` mà request bị WAF chặn trước origin, họ sẽ không tìm được gì. Cần tra **bên có khả năng tạo response** trước, rồi lần theo correlation IDs, log và trace giữa các chặng. Mã ID không tự xác minh ai tạo response; nó chỉ là khóa tra cứu trong hệ thống được phân quyền.

## 9. Chẩn đoán lỗi mạng và timeout qua nhiều chặng

Từ góc nhìn client, có nhiều kết quả khác nhau:

| Hiện tượng client thấy | Điều có thể đã xảy ra | Việc cần tránh |
|---|---|---|
| HTTP `504` hoàn chỉnh | Gateway đã trả lỗi timeout upstream | Kết luận origin chắc chắn chưa xử lý request |
| HTTP `502` hoàn chỉnh | Gateway gặp lỗi ở chặng upstream | Nói origin trực tiếp trả 502 mà không có log |
| HTTP `503` hoàn chỉnh | Origin/gateway tạm không khả dụng | Mặc định chỉ có một nguyên nhân |
| Không nhận được status do DNS/TLS thất bại | Client chưa kết nối được với chặng được gọi | Tự gán HTTP `500` |
| Đã nhận status `200`, body bị cắt giữa chừng | Stream/connection lỗi hoặc response sai framing | Đánh dấu tác vụ thành công dù body chưa hoàn chỉnh |
| `200` nhưng dữ liệu cũ | Cache/nguồn dữ liệu/replica/ứng dụng có thể chưa cập nhật | Khẳng định cache sai khi chưa xem headers và log |
| `403` cùng request không xuất hiện ở app log | WAF/gateway/cache policy có thể xử lý sớm | Chỉ debug code của endpoint origin |

Một lỗi HTTP đã nhận **không phải** cùng loại với lỗi kết nối chưa có response. Với client dùng SDK, nên phân biệt các nhóm: **HTTP error**, **representation/contract error** và **transport error**.

### 9.1. Timeout phải có ngữ cảnh chặng

Ví dụ:

```text
Client timeout tổng:        12 giây
Gateway chờ upstream tối đa: 8 giây
Origin xử lý thực tế:       11 giây
```

Gateway có thể chủ động trả `504` sau thời gian chờ, trong khi origin tiếp tục xử lý. Nếu client timeout trước khi nhận response, nó có thể không nhìn thấy `504` dù gateway đã gửi. Các cấu hình timeout này là **ví dụ minh họa**, không phải mặc định của HTTP hoặc của sản phẩm cụ thể.

### 9.2. Retry ở tầng trung gian có thể tạo request lặp

Gateway hoặc service mesh có thể được cấu hình tự retry request upstream khi gặp lỗi mạng. Nếu retry một thao tác ghi không an toàn, cùng một request logic có thể **được xử lý hơn một lần**.

Đối với `GET`/`HEAD`, retry thường ít rủi ro về tác dụng phụ hơn nhưng vẫn cần giới hạn tổng số lần thử. Với `POST` thanh toán/tạo đơn, cần contract idempotency rõ ràng, theo dõi request ID và không bật “retry mọi `5xx`” một cách máy móc ở proxy hoặc client.

## 10. Quy trình điều tra: phản hồi xuất hiện ở đâu?

Khi nhận một status lạ, một quy trình khả thi là:

```mermaid
flowchart TD
    A["Client báo status/body bất thường"] --> B["Ghi method, URL, thời điểm, status, headers"]
    B --> C["Xác định đường đi: CDN/gateway/proxy/origin"]
    C --> D{"Có request ID/trace liên kết không?"}
    D -- "Có" --> E["Tra log ở edge rồi lần đến origin"]
    D -- "Không" --> F["Đối chiếu thời điểm, route, client và access log"]
    E --> G{"Origin có nhận request?"}
    F --> G
    G -- "Không" --> H["Kiểm tra cache, WAF, gateway routing/auth/rate limit"]
    G -- "Có" --> I["Đối chiếu origin status/body và gateway upstream result"]
    I --> J["Tìm nơi status/body bị tạo, thay đổi hoặc mất"]
    H --> J
    J --> K["Sửa tại chặng sở hữu vấn đề; xác minh lại end-to-end"]
```

### 10.1. Những gì nên thu thập

Đối với một request có vấn đề:

- **Thời điểm** và múi giờ khi xảy ra lỗi, đủ để tìm log cùng khoảng.
- **Method** và URL đã loại bỏ token/PII trong query.
- **HTTP version**, status, `Content-Type`, `Content-Length` khi có ý nghĩa, và kết quả body hoàn chỉnh hay bị cắt.
- **Via/Age/Cache-Status** hoặc header CDN/gateway tương ứng nếu có.
- **Request ID, trace ID** và path/hop redirect đã kiểm soát.
- **Client gặp tình huống nào:** trình duyệt, cURL, SDK; khác biệt có thể do CORS, cookie, proxy config hoặc cache.

Nếu có log từ origin và gateway, đối chiếu **status upstream** với **status downstream**. Một gateway access log có thể ghi hai trường riêng như `upstream_status` và `status`, nhưng tên trường là cấu hình từng sản phẩm; không mặc định mọi proxy đều có các tên đó.

### 10.2. Dấu hiệu cần kiểm tra ở từng chặng

| Chặng | Tình huống cần quan sát |
|---|---|
| Client ↔ CDN | DNS, TLS, redirect, HTTP status, CORS, cache hit |
| CDN ↔ gateway | WAF/rate limit, route, URL rewrite, cache revalidation |
| Gateway ↔ origin | Service discovery, kết nối upstream, timeout, retry, status received |
| Origin | Route/method, auth, lỗi nghiệp vụ, exception, xử lý async |
| Backend của origin | Database/queue/downstream latency và trạng thái xử lý |

Nếu status do CDN/WAF sinh trước origin, **việc origin access log không có request là điều dự kiến**. Nếu origin có log `200` nhưng client thấy `502`, có thể proxy không chuyển tiếp hoàn chỉnh do vấn đề framing/connection hoặc lỗi sau khi origin ghi log. Hãy tìm **thời điểm thực sự gửi hết body** thay vì chỉ dựa vào log “handler đã kết thúc”.

## 11. Thực hành quan sát với curl

Các URL dưới đây chỉ là ví dụ với hostname `example.test`; hãy thay bằng dịch vụ thử nghiệm bạn kiểm soát. Không giả định các endpoint hoặc host log đã hoạt động.

```bash
# Xem status, response headers và body thực nhận.
curl --http1.1 -i https://api.example.test/v1/products/42

# Xem chi tiết trao đổi; có thể thấy các hop/intermediary headers.
curl --http1.1 -v https://api.example.test/v1/products/42

# Yêu cầu không dùng response cache cũ nếu cache tuân thủ request directive.
curl --http1.1 -i \
  -H 'Cache-Control: no-cache' \
  https://api.example.test/v1/products/42

# Gửi conditional GET, quan sát ETag/304 nếu server hỗ trợ.
curl --http1.1 -i \
  -H 'If-None-Match: "product-42-v3"' \
  https://api.example.test/v1/products/42

# Không tự follow redirect: giữ nguyên status của request đầu.
curl --http1.1 -i https://api.example.test/old-path

# Theo redirect và xem trao đổi của các chặng.
curl --http1.1 -v -L --max-redirs 5 \
  https://api.example.test/old-path

# HEAD chỉ đọc metadata; không có response body.
curl --http1.1 -I https://api.example.test/v1/products/42
```

Lưu ý:

1. `-i` hiển thị headers và body; `-v` cho thấy chi tiết, nhưng có thể chứa `Authorization`, `Cookie` hoặc bí mật.
2. `-L` yêu cầu follow redirect và có thể dẫn tới nhiều request; status cuối **không nhất thiết** là status ban đầu.
3. `Cache-Control: no-cache` trong request thường yêu cầu cache phải xác thực lại trước khi dùng bản lưu theo quy tắc, **không đảm bảo bỏ qua toàn bộ cache hoặc đi thẳng origin**.
4. `If-None-Match` chỉ có thể dẫn đến `304` khi điều kiện phù hợp; không bắt buộc mọi request đều nhận `304`.
5. `-I` gửi **HEAD**, không phải GET rồi cố đọc JSON; không dùng nó để chứng minh origin gửi body gì.
6. Không chạy `curl -v` kèm token thật rồi chia sẻ log chưa làm sạch. Việc xuất header hay đường dẫn có thể chứa thông tin nhạy cảm.

## 12. Java 11+: phân loại HTTP response và ghi metadata chẩn đoán

Ví dụ dùng `java.net.http.HttpClient` để nhận phản hồi **như client thực nhìn thấy**, tắt tự động redirect để tránh bỏ qua response 3xx đầu tiên. Mã tập trung vào status, headers và nguồn gốc **có thể** chứ không tuyên bố xác minh tuyệt đối origin.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectResponseHops {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/products/42"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<byte[]> response = client.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());

            int status = response.statusCode();
            System.out.println("HTTP status: " + status);
            System.out.println("HTTP version: " + response.version());
            System.out.println("Content-Type: " + response.headers()
                    .firstValue("Content-Type").orElse("(không có)"));
            System.out.println("Via: " + response.headers()
                    .allValues("Via"));
            System.out.println("Age: " + response.headers()
                    .firstValue("Age").orElse("(không có)"));
            System.out.println("Cache-Status: " + response.headers()
                    .allValues("Cache-Status"));
            System.out.println("Request ID: " + response.headers()
                    .firstValue("X-Request-ID").orElse("(không có)"));

            if (status == 502 || status == 504) {
                System.out.println("Lỗi thường liên quan gateway/upstream.");
                System.out.println("Cần xem log các chặng; không kết luận "
                        + "origin đã trả cùng status.");
            } else if (status == 503) {
                System.out.println("Dịch vụ tạm không khả dụng; có thể "
                        + "do origin hoặc trung gian.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Đọc redirect/cache semantics theo status.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP thành công; chưa chứng minh origin "
                        + "đã xử lý request hiện tại (có thể là cache hit).");
            } else {
                System.out.println("Xử lý status theo contract; kiểm tra "
                        + "gateway/WAF/origin khi cần.");
            }

            if (status != 204 && status != 304) {
                System.out.println("Byte nhận ở body handler: "
                        + response.body().length);
            }
        } catch (IOException e) {
            System.err.println("Lỗi kết nối/truyền tải; chưa chắc có "
                    + "HTTP status: " + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request bị ngắt.");
        }
    }
}
```

**Giới hạn của ví dụ:** `BodyHandlers.ofByteArray()` gom body vào bộ nhớ và chỉ phù hợp với payload nhỏ. Với tài nguyên lớn hãy dùng streaming/handler ghi file; thêm giới hạn kích thước, timeout và xử lý `Content-Encoding` theo hành vi thư viện. Mã không thể tự xác minh nguồn tạo response chỉ từ headers — cần log và trace ở các thành phần bạn quản lý.

Client Java/SDK cũng có thể nằm sau proxy được cấu hình riêng, nên một response do ứng dụng nhận có thể khác kết quả gọi trực tiếp origin. Không dùng code ví dụ làm công cụ xác thực bảo mật của nguồn response.

## 13. Bảo mật và tính tin cậy của dấu vết

Khi điều tra các response do trung gian tạo, hãy lưu ý:

- **Header không phải chữ ký nguồn gốc.** `Server`, `Via`, `X-Cache` hay `X-Request-ID` có thể thiếu, bị cấu hình khác hoặc chịu tác động của trung gian khác.
- **Không tin `Forwarded`/`X-Forwarded-*` từ mọi client.** Chỉ coi chúng là metadata đáng tin khi được proxy đáng tin kiểm soát và chuẩn hóa.
- **Bảo vệ cache key.** Cache poisoning có thể xảy ra khi host, query hoặc header dùng để chọn representation không được xử lý đúng.
- **Không cache nhầm nội dung cá nhân.** Xem `Cache-Control`, `Vary`, cookie, authorization và chính sách riêng tư; cache miss/hit không được làm lộ dữ liệu giữa người dùng.
- **Không auto-follow Location đến nguồn không tin cậy.** Client/backend cần giới hạn scheme, host, redirect hop và tránh SSRF hoặc gửi token sang origin khác.
- **Không công bố log nội bộ trong body lỗi.** Gateway trả `502`/`504` có thể kèm request ID, nhưng không nên kèm hostname nội bộ, secrets, stack trace hay thông tin upstream nhạy cảm.
- **Giới hạn retry tự động.** Retry ở gateway cộng retry ở client có thể nhân số lần xử lý; đặc biệt nguy hiểm cho request có side effect.

Một gateway có thể ẩn chi tiết upstream để bảo mật, do đó **thiếu chỉ dấu** không đồng nghĩa “không có gateway”. Cách xác định đúng là đối chiếu cấu hình định tuyến với telemetry ở các thành phần được phép truy cập.

## 14. Bài tập tình huống

Đối với mỗi tình huống, hãy trả lời: ai **có khả năng** tạo response, nên xem bằng chứng gì và client phải xử lý thế nào?

### A — 200 có cache headers

```http
HTTP/1.1 200 OK
Content-Type: application/json
Age: 75
Cache-Status: EdgeCache; hit; ttl=45
Connection: close

{"id":42,"price":125000}
```

**Câu hỏi:** Có chắc origin vừa xử lý GET không? `Age` biểu thị thời gian request mất bao lâu?

### B — 504 sau khi gửi POST

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: text/plain; charset=utf-8
Connection: close

Upstream timeout
```

**Câu hỏi:** Có thể kết luận thao tác ghi chưa xảy ra không? Có nên retry ngay với body mới?

### C — Origin log trống nhưng client nhận 403

```http
HTTP/1.1 403 Forbidden
X-Request-ID: edge-req-7392
Content-Length: 0

```

**Câu hỏi:** Cần tìm ở tầng nào trước?

### D — Origin trả 200, client thấy 502

```text
Origin access log: 200 OK, handler hoàn tất.
Gateway access log: 502 Bad Gateway.
Client nhận: 502 và body HTML từ gateway.
```

**Câu hỏi:** Vì sao cả hai log có thể đúng? Cần so sánh thêm điều gì?

### E — Cache revalidation

```text
Client GET -> CDN cache
Cache có ETag "catalog-v5", representation cần revalidate
Cache gửi If-None-Match: "catalog-v5" -> Origin
Origin trả 304 Not Modified
Cache phục vụ body của representation đã lưu
```

**Câu hỏi:** Client bắt buộc phải thấy response 304 không? Có body mới trong 304 không?

### F — Redirect sai host

```http
HTTP/1.1 301 Moved Permanently
Location: http://orders-internal:8080/v1/orders/812
Content-Length: 0

```

**Câu hỏi:** Tại sao địa chỉ này có thể xuất hiện dù người dùng truy cập `https://api.example.test`? Làm sao sửa?

**Đáp án gợi ý:**

1. **A:** Theo header minh họa, EdgeCache báo hit; origin có thể không nhận request hiện tại. `Age: 75` là thông tin tuổi cache tính theo giây, **không phải độ trễ 75 giây**.
2. **B:** Không. Origin có thể đã xử lý xong nhưng gateway không nhận response kịp. Với POST có side effect, dùng idempotency key và cơ chế tra cứu trạng thái theo contract; không retry mù.
3. **C:** Bắt đầu ở edge/WAF/gateway theo `edge-req-7392`, kiểm tra routing/auth/policy và cache trước khi debug origin.
4. **D:** Origin handler có thể kết thúc nhưng proxy không nhận được response hợp lệ/đầy đủ, bị reset hoặc gặp lỗi framing. So sánh upstream response bytes, stream completion, timestamp, gateway connection errors và request ID.
5. **E:** Không. CDN có thể xử lý 304 với origin và phục vụ response 200 có body đã cache cho client. 304 không mang body content.
6. **F:** Origin có thể tạo URL bằng hostname nội bộ vì chưa biết public base URI, hoặc proxy rewrite không đúng. Cấu hình public URL/trusted forwarded metadata và/hoặc rewrite chuẩn tại gateway; kiểm tra không lộ host nội bộ.

## 15. Checklist áp dụng trong hệ thống thực

1. **Đọc status, method và URL trước:** mã giống nhau có thể được tạo ở nhiều chặng.
2. **Phân biệt tạo response với chuyển tiếp response:** proxy gửi dữ liệu cho client không có nghĩa proxy đã tạo representation từ đầu.
3. **Kiểm tra cache:** `Cache-Control`, `Age`, `ETag`, `Vary`, `Cache-Status` nếu có; phân biệt hit, miss và revalidation.
4. **Tìm chặng tạo lỗi:** `502`/`504` hướng chú ý tới gateway–upstream; `503` có thể ở nhiều tầng; `403`/`429` có thể do edge.
5. **Đọc Content-Type thực nhận:** lỗi gateway có thể là HTML dù API origin thường trả JSON/Problem Details.
6. **Không tự gán lỗi mạng thành HTTP status:** DNS/TLS/timeout trước headers không có response HTTP để phân tích.
7. **Không kết luận thao tác ghi thất bại chỉ vì `504`:** cần trạng thái thực và cơ chế chống lặp.
8. **Theo dõi từng request trong redirect chain:** `Location` và method của 301/302/303/307/308 có ngữ nghĩa riêng.
9. **Thu thập telemetry theo chặng:** request ID, trace ID, status downstream/upstream, timeout, completion và số lần retry.
10. **So sánh HTTP version/framing:** chuyển HTTP/2 ↔ HTTP/1.1 không đồng nghĩa đổi semantics, nhưng xử lý body/content headers phải đúng.
11. **Bảo vệ trust boundary:** forwarded headers, cache key, credentials, open redirect, SSRF và thông tin cá nhân.
12. **Xác minh end-to-end sau sửa:** tái hiện một request cụ thể và kiểm tra cả kết quả client nhìn thấy lẫn log ở tầng sở hữu lỗi.

**Nguyên tắc cốt lõi:** một HTTP response có thể **được tạo ở origin**, **được chuyển tiếp qua trung gian**, **được phục vụ từ cache** hoặc **được một trung gian tự sinh ra**. Status code cho biết kết quả HTTP, **không tự chứng minh ai tạo response**. Muốn hiểu đúng một hành trình request–response, hãy kết hợp **method + status + headers + body + dấu vết cache/proxy + telemetry theo từng chặng**, đồng thời phân biệt lỗi HTTP hoàn chỉnh với sự cố kết nối chưa nhận được phản hồi.
