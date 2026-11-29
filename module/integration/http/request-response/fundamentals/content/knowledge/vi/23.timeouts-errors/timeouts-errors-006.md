# Phân biệt timeout phía gọi với mã trạng thái 408 hoặc 504

Một HTTP client gọi `GET https://api.example.test/orders/42` và đặt **thời hạn 3 giây**. Khi quá hạn, client có thể nhận `HttpTimeoutException` (Java) hoặc lỗi hủy từ `fetch` (JavaScript), **dù chưa từng nhận một HTTP response**. Trong tình huống khác, client lại nhận được **một response thật** có status `408 Request Timeout` hoặc `504 Gateway Timeout`. Ba tín hiệu đều nói đến thời gian, nhưng **không cùng người phát hiện, không cùng giai đoạn và không chứng minh cùng một kết quả nghiệp vụ**.

Bài thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản giao thức và kết nối, chúng ta sẽ trả lời: **ai là bên hết thời gian chờ, bên đó đang chờ điều gì, đã có HTTP response chưa, và retry thế nào cho an toàn?** Bài có timeline, ví dụ raw HTTP, Java HttpClient, JavaScript Fetch, `curl` và các bài tập chẩn đoán.

## 1. Ba tình huống dùng cùng chữ “timeout” nhưng khác bản chất

| Hiện tượng | Ai phát hiện giới hạn? | Đang chờ gì? | Client có status HTTP không? |
|---|---|---|---|
| **Timeout phía gọi (caller/client timeout)** | HTTP client, browser hoặc ứng dụng gọi | Kết nối, response, body hoặc hoàn thành toàn thao tác theo deadline cục bộ | **Không nhất thiết**; có thể chưa nhận response, hoặc đã có headers nhưng body chưa hoàn chỉnh |
| **`408 Request Timeout`** | HTTP server nhận request | **Request message chưa được nhận hoàn chỉnh** trong thời gian server sẵn sàng chờ | **Có, nếu response `408` thực sự tới client** |
| **`504 Gateway Timeout`** | Server đang đóng vai trò **gateway/proxy** | **Response cần thiết từ upstream** chưa đến đúng hạn | **Có, nếu gateway gửi được response `504` tới client** |

Điểm phân biệt quan trọng:

- **Local timeout** là sự kiện trong quá trình thực thi ở phía gọi; nó **không tự có số status HTTP**.
- **408** và **504** là **mã trạng thái của HTTP response** được gửi trên mạng, dù không phải lúc nào client cũng nhận được.
- **408** nói về việc **bên nhận đang chờ request từ bên gửi**; **504** nói về việc **gateway đang chờ upstream trả lời**.
- Cả ba **không chứng minh** request có hoặc không tạo tác dụng phụ trong ứng dụng, nhất là với `POST`.

### Câu hỏi đầu tiên khi đọc log

```text
Tôi có nhận HTTP response với status + headers hay không?
    ├─ Có 408: server trả response vì chưa nhận request đủ hạn.
    ├─ Có 504: gateway/proxy trả response vì upstream chậm.
    ├─ Có status khác: đọc theo status thực tế.
    └─ Không có response:
         tra lỗi DNS/connect/TLS/read/overall timeout cục bộ,
         stream reset và trạng thái kết nối.
```

**Lưu ý:** nếu response headers `200` đã đến rồi body bị timeout, client *đã thấy một status*, nhưng body vẫn có thể không hoàn chỉnh. “Đã có HTTP status” khác “đã có kết quả dùng được”.

## 2. Vị trí từng loại timeout trên đường đi request–response

Một luồng thường gặp:

```text
Client / Browser
   │
   │   (1) Gửi HTTP request
   ▼
Reverse proxy / API gateway
   │
   │   (2) Chuyển request
   ▼
Application server
   │
   ▼
Database hoặc dịch vụ khác
```

Có ít nhất ba chiếc đồng hồ độc lập:

1. **Client deadline:** phía gọi chờ hoàn tất thao tác tới mốc do client đặt.
2. **Server request-receive timeout:** bên nhận chờ client gửi đủ request line/headers/body.
3. **Gateway upstream timeout:** gateway chờ dịch vụ phía sau đáp ứng một khoảng thời gian theo cấu hình của gateway.

Nếu client đặt 3 giây, gateway đặt 5 giây, backend đặt 10 giây, **các đồng hồ không tự đồng bộ**. Một bên có thể đã dừng chờ trong khi các bên khác tiếp tục làm việc.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Request chậm hoặc lỗi"] --> B{"Client đã nhận HTTP status/headers?"}
    B -->|Không| C["Phân loại lỗi phía gọi: DNS / connect / TLS / deadline / reset"]
    B -->|Có| D{"Status HTTP nhận được?"}
    D -->|408| E["Server chưa nhận request hoàn chỉnh đúng hạn"]
    D -->|504| F["Gateway/proxy không nhận upstream response kịp"]
    D -->|2xx, 3xx, 4xx, 5xx khác| G["Xử lý theo status và Content-Type thực tế"]
    E --> H["Kiểm tra upload, request headers/body, framing, server receive logs"]
    F --> I["Kiểm tra gateway upstream connect / TLS / headers / body / queue"]
    C --> J["Kiểm tra client timing, exception và trace"]
    G --> K["Kiểm tra body hoàn chỉnh, redirect, cache và nghiệp vụ"]
```

Sơ đồ là mô hình phân loại, không phải mô tả wire format. Với HTTP/2 và HTTP/3, nhiều stream chia sẻ connection và có framing riêng; nguyên tắc phân biệt **caller-local error** với **HTTP response status** vẫn giữ nguyên.

## 3. Timeout phía gọi: kết thúc chờ tại client

**Caller timeout** xảy ra khi **thành phần khởi tạo lời gọi** quyết định thời gian chờ đã hết theo một cấu hình/giới hạn cụ thể.

Ví dụ:

```text
t=0.000s   Client bắt đầu GET /orders/42
t=0.120s   DNS, TCP và TLS hoàn tất
t=0.180s   Request được gửi
t=3.000s   Client deadline hết, dừng chờ
t=3.700s   Backend có thể mới tạo được response
```

Ở `t=3s`, nếu chưa có response headers, client thường báo **timeout exception/abort**. Không có lý do để tự ghi `HTTP 408` hay `HTTP 504` trừ khi thực sự nhận response tương ứng.

### Những timeout có thể xảy ra trong client

| Loại | Ví dụ giai đoạn | Quan hệ với HTTP status |
|---|---|---|
| DNS lookup | Phân giải hostname quá lâu | Thường chưa có HTTP response |
| Connect | TCP/QUIC connection không được thiết lập kịp | Thường chưa có HTTP response |
| TLS handshake | Chưa thiết lập được kênh bảo mật đúng hạn | Thường chưa có HTTP response từ origin |
| Request write | Upload bị kẹt khi gửi request body | Có thể chưa có response, outcome chưa chắc |
| Response/header timeout | Chờ status/headers quá lâu | Có thể chưa nhận status |
| Read/idle timeout | Response body bị ngắt quãng hoặc đứng im | Có thể **đã nhận status `200`** |
| Overall operation deadline | Tổng thời gian qua nhiều bước/retry bị vượt | Có thể có hoặc không có status; phụ thuộc giai đoạn |

**Không phải mọi client đều có từng setting riêng.** Tên `request timeout`, `read timeout` và `socket timeout` có phạm vi khác nhau theo thư viện/framework. Không suy từ một giá trị `timeout=3000` rằng nó chắc chắn áp dụng cho cả DNS, connect, TLS, đọc body, parse JSON và retry.

### Timeout là kết quả quan sát, không phải rollback

Khi client đã gửi request tới server rồi hết hạn chờ, backend có thể:

- Chưa nhận đầy đủ request;
- Đang xử lý hoặc bị xếp hàng;
- Đã xử lý xong nhưng response chưa đến;
- Đã **commit** vào cơ sở dữ liệu;
- Đã tạo response nhưng connection bị đóng.

Vì vậy caller timeout chỉ chứng minh **caller không hoàn thành lời gọi đúng hạn**; không chứng minh server đã thất bại.

## 4. HTTP `408 Request Timeout`: server chờ **request gửi tới mình**

Theo HTTP Semantics (RFC 9110), `408 Request Timeout` biểu thị server **không nhận được một request message hoàn chỉnh** trong khoảng thời gian nó sẵn sàng chờ.

Một tình huống HTTP/1.1:

```text
Client                              Server
  │ ───── POST /upload ───────────> │
  │       Headers đến một phần      │
  │       hoặc body gửi quá chậm    │
  │                                 │
  │                   [server receive deadline hết]
  │ <──── 408 Request Timeout ───── │
```

Ví dụ HTTP response minh họa:

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0
Connection: close

```

`Connection: close` trong ví dụ gắn với HTTP/1.1. Theo RFC 9110, server **nên** gửi tùy chọn đóng kết nối tương ứng khi trả 408 do quyết định không tiếp tục chờ request trên connection ấy. HTTP/2 và HTTP/3 không dùng hop-by-hop `Connection: close` theo cách HTTP/1.1.

### Vì sao request có thể chưa hoàn chỉnh?

- Client mở kết nối nhưng gửi request line/headers quá chậm.
- Upload body bị dừng hoặc đứt giữa chừng.
- Server có hạn mức đọc request headers/body và client không gửi đủ kịp.
- Transport/network/gateway làm chậm việc chuyển request tới server.

Không phải mọi request gửi chậm đều tạo `408`. Server có thể **đóng connection/stream mà không gửi được response**; ứng dụng/framework/proxy có thể áp chính sách khác hoặc báo lỗi riêng.

### `408` khác `404` và `400`

| Status | Điểm phân biệt |
|---|---|
| `400 Bad Request` | Request được coi là có vấn đề về cú pháp/điều kiện xử lý; không nhất thiết do chờ quá lâu |
| `404 Not Found` | Server không tìm thấy hoặc không muốn tiết lộ tài nguyên được yêu cầu |
| `408 Request Timeout` | Server chưa nhận đủ request message trong thời gian sẵn sàng chờ |

Với request HTTP chưa hoàn chỉnh, server **có thể chưa đọc đủ URL/headers/body** để xác định nghiệp vụ. Vì vậy `408` không thể hiểu là “server xử lý xong rồi thấy client phản hồi chậm”.

### Một ngoại lệ thú vị: connection nhàn rỗi trước request kế tiếp

Một số server HTTP/1.1 có thể phát `408` trên persistent connection đã mở nhưng **không nhận được request mới hoàn chỉnh** trong thời gian cho phép. Điều này vẫn liên quan **việc nhận request**, không phải kết quả truy vấn DB quá chậm.

## 5. HTTP `504 Gateway Timeout`: gateway chờ **upstream**

Theo RFC 9110, `504 Gateway Timeout` biểu thị server **đang đóng vai trò gateway hoặc proxy** không nhận được một **response kịp thời** từ upstream mà nó cần để hoàn thành request.

Ví dụ:

```text
Client                     Gateway                    Orders
  │ GET /orders/42 ───────> │                           │
  │                         │ GET /orders/42 ──────────> │
  │                         │            [backend chậm] │
  │                         │                           │
  │                [gateway upstream wait hết]           │
  │ <──── HTTP 504 ──────── │                           │
```

Một response giả định từ gateway:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream service did not respond in time."
}
```

Đây là ví dụ Problem Details (RFC 9457), **không phải định dạng body bắt buộc** của `504`. Một CDN hoặc proxy có thể gửi HTML, plain text hoặc body trống. Client phải đọc `Content-Type` response thật trước khi parse.

### `504` có thể xuất phát từ đâu?

Một gateway có thể đang chờ:

- DNS/thiết lập kết nối tới upstream;
- Bắt tay TLS với upstream;
- Chuyển request tới upstream;
- Response headers hoặc byte đầu;
- Phần tiếp theo của response body nếu chưa chuyển kết quả cho client;
- Một upstream proxy khác hoặc dịch vụ phụ thuộc.

**Status 504 không tự xác định pha cụ thể.** Cần xem gateway error logs và metrics như `upstream_connect_time`, `upstream_header_time`, `upstream_response_time` tùy sản phẩm/cấu hình.

### Tại sao người dùng nhận `504` dù server xử lý xong sau đó?

Gateway có hạn thời gian riêng. Nếu backend trả response **sau** khi gateway hết hạn, gateway có thể đã đóng upstream connection hoặc ngừng chờ. Backend có thể vẫn hoàn tất công việc; điều đó **không xóa** response 504 mà client đã nhận.

### `504` không phải thông báo phía client bị mất mạng

Để client nhận `504`, nó đã giao tiếp được qua HTTP với một thành phần trả response (thường là gateway/proxy). **Lỗi có thể ở hop phía sau**, không phải DNS hay TLS giữa client và gateway.

## 6. Hai timeline để phân biệt local timeout và `504`

### Kịch bản A — Client hết hạn **trước** gateway

```text
Client deadline:          3s
Gateway upstream timeout: 5s
Backend work:             6s

t=0s  Client gửi GET qua gateway
t=3s  Client hết hạn → exception/abort local
t=5s  Gateway cũng có thể ngừng chờ upstream
t=6s  Backend hoàn tất (nếu chưa được hủy)
```

Ở t=3s, client **chưa chắc đã thấy HTTP status nào**. Việc gateway định trả 504 tại t=5s không có nghĩa client nhận được 504 sau khi nó đã hủy.

Khi gateway nhận tín hiệu client disconnect, nó có thể hủy upstream sớm; tùy kiến trúc, backend có thể dừng hoặc tiếp tục. Một số proxy ghi log client close bằng mã **499 phi chuẩn**; 499 không phải status do RFC 9110 định nghĩa.

### Kịch bản B — Gateway hết hạn **trước** client

```text
Client deadline:          8s
Gateway upstream timeout: 2s
Backend work:             6s

t=0s  Client gửi GET qua gateway
t=2s  Gateway không nhận upstream response kịp
      → gửi HTTP/1.1 504 Gateway Timeout
t≈2s  Client nhận status 504 + body lỗi (nếu truyền đủ)
t=6s  Backend có thể hoàn tất hoặc bị hủy
```

Đây là **HTTP error response**, không phải Java `HttpTimeoutException` tự sinh ra. Phía gọi phải phân biệt **nhận status 504** với **hết thời hạn cục bộ**.

### Kịch bản C — Hai timeout gần như đồng thời

Nếu client deadline và gateway timeout cùng 3 giây, kết quả là một **race** phụ thuộc network, scheduling, thứ tự xử lý và proxy:

- Client có thể nhận `504` trước khi local timer được thực thi;
- Local timeout có thể hủy trước khi response `504` tới;
- Client có thể đã nhận headers `504` nhưng chưa đọc hết body;
- Logs giữa các tầng có thể ghi các sự kiện khác nhau.

Không được gán một quy tắc “3s của client = luôn 504” khi chưa có bằng chứng truyền tải.

## 7. Timeout và status từ phía server khác gì nhau?

Một application server có thể chờ database quá lâu và **tự quyết định** trả lỗi, nhưng lỗi đó không tự động là `504`.

Ví dụ:

```text
Client → Gateway → Orders → Database
                       │
                       └─ query timeout
```

Nếu Orders bắt `SQLTimeoutException` rồi trả một HTTP response theo contract, status có thể là `500` hoặc `503` tùy ngữ cảnh/chính sách. Nếu gateway vẫn nhận response đó **đúng hạn**, nó có thể chuyển nguyên status sang client.

`504` dành cho thành phần thực hiện vai trò gateway/proxy **chờ upstream**. Một API backend trả `504` từ business code một cách tùy tiện có thể khiến việc chẩn đoán sai tầng, trừ khi bản thân backend đang đóng vai trò gateway với một upstream cụ thể.

### So sánh nhóm mã thường gặp

| Status | Nơi/điều kiện điển hình | Không nên hiểu nhầm |
|---|---|---|
| `408 Request Timeout` | Server chưa nhận đủ request kịp hạn | Client chờ response quá lâu |
| `429 Too Many Requests` | Từ chối theo rate limit | DNS/connect timeout |
| `500 Internal Server Error` | Lỗi server ngoài dự kiến | Tự bằng `504` |
| `502 Bad Gateway` | Gateway nhận response không hợp lệ từ upstream | Mọi request chậm |
| `503 Service Unavailable` | Server tạm không sẵn sàng, ví dụ quá tải/bảo trì | Luôn là upstream timeout |
| `504 Gateway Timeout` | Gateway không nhận upstream response đúng hạn | Local client timeout |
| **Local exception** | Không phải HTTP status | `408` hoặc `504` tự có |

`Retry-After` có thể xuất hiện trong một số response như `503`, `429` theo semantics thích hợp. **Không tự cho rằng mọi `408`/`504` đều có `Retry-After`**, hoặc cùng một thời gian retry là an toàn với mọi method.

## 8. Gửi request chậm và nhận response chậm là hai chiều ngược nhau

HTTP trao đổi thông điệp theo hai chiều. Cùng chữ “timeout” nhưng ranh giới đợi khác nhau:

```text
        CLIENT                         GATEWAY/SERVER
           │── request headers/body ────────────>│
           │                                     │
           │<──────── response status/body ──────│
```

- **Server chờ client gửi đủ request** → có thể `408`.
- **Client chờ server/gateway gửi response** → có thể local timeout.
- **Gateway chờ upstream server gửi response** → có thể `504`.

Ví dụ upload:

```http
POST /upload HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[body upload bị gửi dở]
```

Nếu server chỉ nhận một phần body rồi chờ quá hạn, **408** là một response có thể phù hợp. Nhưng nếu toàn bộ upload đã nhận đủ và backend mất 20 giây để xử lý file, `408` không phải mã chuẩn biểu thị “server xử lý request quá lâu”.

### Proxy buffering làm giai đoạn bị chờ thay đổi

Một reverse proxy có thể buffer toàn request body trước khi gửi lên backend:

```text
Client ─── upload chậm ──> Proxy ─── chưa gửi ──> Backend
```

Nếu proxy hết thời gian chờ đọc client body, **proxy** có thể trả lỗi hoặc cắt kết nối; backend chưa chắc đã nhận request. Với buffering tắt, backend có thể đang nhận dữ liệu streaming.

Muốn xác định **ai** không nhận đủ request, phải đọc cấu hình và log tại đúng hop.

## 9. Điều gì xảy ra khi response headers đã tới nhưng body còn thiếu?

Đây là trường hợp gây nhầm lẫn nhất khi chỉ log HTTP status:

```text
t=0.0s  Client bắt đầu GET
t=0.2s  Nhận HTTP/1.1 200 OK + response headers
t=0.4s  Nhận một phần JSON body
t=3.0s  Client read/overall timeout, body chưa hoàn tất
```

Client đã **nhận HTTP 200**. Tuy nhiên API chưa cung cấp một JSON document đầy đủ, nên ứng dụng không thể tuyên bố thành công.

### Phân biệt status với sự hoàn chỉnh của thông điệp

- HTTP/1.1 `Content-Length`: cần nhận đủ số byte được khai báo (khi áp dụng).
- HTTP/1.1 `Transfer-Encoding: chunked`: cần nhận framing và chunk kết thúc hợp lệ.
- HTTP/2/HTTP/3: stream phải kết thúc đúng cách theo giao thức; stream reset có thể báo body không hoàn chỉnh.
- `204 No Content`, `304 Not Modified` và response `HEAD`: theo ngữ nghĩa **không có body** để chờ parse.

Khi proxy **đã gửi status 200 và headers cho client**, nó **không thể thay status đó thành 504 trong cùng response** nếu upstream timeout sau đó. Kết quả quan sát có thể là stream error, connection reset, EOF thiếu hoặc JSON parse error.

### Có thể thấy `504` rồi body cũng bị cắt

Việc nhận status 504 **không đảm bảo body lỗi hoàn chỉnh**: nếu mạng đứt sau headers 504, client có thể nhận status 504 cộng lỗi đọc stream. Phân loại nên giữ cả **status đã biết** và **body completion outcome**.

## 10. Deadline toàn thao tác khác timeout từng giai đoạn

Một HTTP client thường có nhiều hạn mức:

| Timeout/deadline | Phạm vi thường gặp |
|---|---|
| DNS timeout | Tra cứu hostname |
| Connect timeout | Thiết lập connection mới |
| TLS handshake timeout | Thiết lập kết nối bảo mật |
| Write timeout | Gửi request body |
| Response/header timeout | Chờ status/headers |
| Read idle timeout | Chờ byte/tiến triển trên stream |
| Per-attempt timeout | Một request attempt theo thư viện |
| **Overall operation deadline** | Toàn thao tác logic, kể cả retry, redirect, body và parse |

Trong một tiến trình, nên đo thời gian bằng **monotonic clock**, chẳng hạn Java `System.nanoTime()` hay JavaScript `performance.now()`:

```text
remaining = totalBudget - (monotonicNow - operationStart)
nextTimeout = min(phaseCap, remaining - safetyMargin)

if remaining <= 0 or nextTimeout <= 0:
    không khởi động thêm công việc mới
```

Ví dụ một thao tác có **3.000 ms** nhưng attempt đầu đã dùng 2.000 ms và backoff 300 ms, attempt thứ hai chỉ còn **700 ms trước margin**. Không cấp lại 3.000 ms cho attempt mới.

### Deadline không tự lan qua proxy/backend

HTTP không có một header deadline phổ quát mà tất cả service/gateway bắt buộc thực thi. Hệ thống có thể thỏa thuận truyền remaining budget hoặc absolute deadline, nhưng phải giới hạn giá trị tin cậy và giảm ngân sách theo thời gian đã trôi qua.

Một browser abort ở t=3s **không tự thiết lập** timeout 3s cho DB query đang chạy ở backend. Cancellation lan truyền được hay không phụ thuộc framework, connection state và công việc cụ thể.

## 11. Lỗi phát sinh trước response: DNS, connect và TLS không phải `408`/`504`

Khi client không thể bắt đầu giao tiếp HTTP, các lỗi có thể là:

| Giai đoạn | Biểu hiện | Điều không nên ghi |
|---|---|---|
| DNS | `UnknownHostException`, NXDOMAIN, resolver timeout | “HTTP 404” hoặc “HTTP 408” nếu chưa có response |
| TCP/QUIC connect | Connection refused, unreachable, connect timeout | “HTTP 504” nếu gateway không hề trả |
| TLS | Certificate expired, hostname mismatch, handshake timeout | “HTTP 408” hoặc “HTTP 503” |
| Upload/write | Broken pipe, reset, write timeout | Tự kết luận backend chưa nhận gì |
| Chờ response | Request/read deadline exceeded | Tự dựng status 504 |
| Đọc body | Truncated response, EOF/reset/idle timeout | Coi status 200 đã nhận là dữ liệu đầy đủ |

Một **TLS certificate error** không tự hết bằng cách tăng thời gian chờ, và không được dùng `--insecure` như cách sửa trong production. Một **DNS NXDOMAIN** không có nghĩa HTTP server trả `404`.

Lỗi ở **hop proxy → upstream** có thể được proxy biến thành response 5xx để gửi về client. Khi đó browser nhận HTTP 502/504 thật, dù lỗi gốc ở DNS/connect/TLS của upstream. Vì vậy phải xác định **hop và vai trò của thành phần tạo response**.

## 12. Java 11+: `HttpTimeoutException` khác `HttpResponse.statusCode()`

Java `java.net.http.HttpClient` làm rõ ranh giới giữa **local exception** và **HTTP response**:

- `HttpClient.Builder.connectTimeout(Duration)` giới hạn việc thiết lập connection mới theo API.
- `HttpRequest.Builder.timeout(Duration)` đặt timeout cho request theo semantics của Java HTTP Client.
- `HttpConnectTimeoutException` là subclass của `HttpTimeoutException`, dùng để phân biệt lỗi kết nối với timeout request chung.
- Khi nhận được một HTTP response hợp lệ `408` hoặc `504`, `send()` thông thường trả `HttpResponse`; **không tự ném `HttpTimeoutException` chỉ vì status nằm trong nhóm 4xx/5xx**.

Ví dụ Java 17, dùng Java HttpClient và một endpoint minh họa:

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

public class CallerTimeoutVersusHttpStatus {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            // Có HTTP response: đọc status thật.
            int status = response.statusCode();
            System.out.println("HTTP status=" + status);

            if (status == 408) {
                System.out.println(
                    "Server did not receive complete request in time"
                );
            } else if (status == 504) {
                System.out.println(
                    "Gateway did not receive timely upstream response"
                );
            } else if (status >= 400) {
                System.out.println("Another HTTP error response");
            } else if (status == 200) {
                System.out.println(
                    "Received " + response.body().length +
                    " response bytes"
                );
            }

        } catch (HttpConnectTimeoutException ex) {
            System.err.println(
                "LOCAL connect timeout; no HTTP status inferred"
            );
        } catch (HttpTimeoutException ex) {
            System.err.println(
                "LOCAL request timeout; no HTTP status inferred"
            );
        } catch (SSLHandshakeException ex) {
            System.err.println(
                "TLS handshake/certificate failed"
            );
        } catch (IOException ex) {
            System.err.println(
                "Other I/O error: " +
                ex.getClass().getSimpleName()
            );
        }
    }
}
```

Host `api.example.test` không phải endpoint thật để chạy trong ví dụ; thay bằng server thử nghiệm phù hợp.

### Vì sao phải tách exception khỏi status?

| Java quan sát | Diễn giải an toàn |
|---|---|
| `HttpConnectTimeoutException` | Kết nối mới không hoàn tất kịp theo API; chưa có bằng chứng origin trả HTTP status |
| `HttpTimeoutException` | HTTP client không hoàn thành request đúng timeout đã đặt; không tự gắn `408`/`504` |
| `response.statusCode()==408` | Đã nhận một response HTTP `408` |
| `response.statusCode()==504` | Đã nhận một response HTTP `504` |
| `IOException` sau khi đã nhận headers trong mô hình streaming | Có thể là lỗi body/transport; phải giữ thông tin status đã biết và mức độ hoàn chỉnh body |
| `SSLHandshakeException` | Lỗi tầng TLS; không phải mã HTTP |

**Cần thận trọng với handler:** `BodyHandlers.ofByteArray()` thu body vào RAM và chỉ phù hợp với response nhỏ được giới hạn. Khi dùng `BodyHandlers.ofInputStream()`, `send()` có thể trả khi stream vẫn đang được đọc; phần đọc tiếp tục cần deadline và cơ chế cancellation phù hợp. Không tự khẳng định request timeout sẽ bảo đảm cả JSON parse/validation sau khi `send()` trả về.

### HTTP status là dữ liệu, không phải Java exception mặc định

Ở một số thư viện khác, HTTP status 4xx/5xx có thể được chuyển thành exception theo chính sách (ví dụ helper `throwIfNot2xx`). Khi đó phải phân biệt:

- **Exception chứa một response status thật**;
- **Exception transport/timeout không có HTTP response**.

Không được nhìn chữ “Exception” rồi kết luận mọi lần exception đều không có status.

## 13. JavaScript Fetch: status `408`/`504` vẫn là `Response`

`fetch()` trong trình duyệt thường **resolve thành `Response` cho status 4xx/5xx**, nên client phải chủ động kiểm tra `response.ok` và `response.status`.

```javascript
async function loadOrder() {
  const signal = AbortSignal.timeout(3000);

  try {
    const response = await fetch("/api/orders/42", {
      method: "GET",
      headers: { Accept: "application/json" },
      signal
    });

    if (response.status === 408) {
      throw new Error(
        "HTTP 408: server did not receive request in time"
      );
    }

    if (response.status === 504) {
      throw new Error(
        "HTTP 504: gateway timed out waiting for upstream"
      );
    }

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    // Nếu API có 204 thì phải xử lý riêng, không gọi json().
    if (response.status === 204) {
      return null;
    }

    const type = response.headers.get("content-type") ?? "";
    if (!type.toLowerCase().startsWith("application/json")) {
      throw new Error(
        "Unexpected response Content-Type: " + type
      );
    }

    return await response.json();
  } catch (error) {
    if (signal.aborted) {
      console.error("LOCAL timeout/abort", signal.reason);
    } else {
      console.error("HTTP or transport/parse error", error);
    }
    throw error;
  }
}
```

### Phân biệt các nhánh lỗi

- Nếu server/gateway trả `408`/`504` trước khi signal hết hạn, `fetch()` nhận `Response` với status đó; code chủ động ném `Error` mang mô tả HTTP.
- Nếu signal hết hạn **trước khi nhận response** hoặc trong lúc đọc body, `fetch`/`response.json()` có thể reject với lỗi hủy/timeouts. **Không có một status `408`/`504` mới được tạo ra bởi `AbortSignal`.**
- Nếu browser gặp DNS/TCP/TLS failure hoặc bị chặn bởi CORS, JavaScript có thể chỉ thấy lỗi dạng `TypeError`/network error, thiếu chi tiết tầng dưới. Cần dùng DevTools Network và log gateway.
- Nếu status `200` đã nhận nhưng body bị hủy lúc đọc JSON, **local timeout vẫn có thể xảy ra sau khi đã có status**. Telemetry tốt nên ghi cả hai sự kiện.

`AbortSignal.timeout` có hỗ trợ tùy runtime/browser và cơ chế thời gian của nó không phải bộ đếm real-time tuyệt đối trong mọi tình huống (tab bị tạm dừng hoặc main thread bận). Nó cũng không thể tự hủy một transaction phía server đã commit.

### Không biến HTTP 504 thành “mất kết nối”

Một response `504` có status line, headers và có thể có body Problem Details. Đọc `Content-Type` response thực tế. Một gateway có thể trả HTML:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: text/html

<html><body>Gateway Timeout</body></html>
```

Gọi `response.json()` ngay sẽ tạo lỗi parse và che mất thông tin `504`. Hãy ưu tiên **status + media type** trước body decoder.

## 14. `curl`: exit code 28 khác HTTP status `408`/`504`

`curl` có **exit code của công cụ** và **HTTP response status** tách biệt.

Ví dụ dùng Bash/POSIX:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'curl_exit=%{exitcode} http=%{http_code} total=%{time_total}s first_byte=%{time_starttransfer}s\n' \
  'https://api.example.test/orders/42'
```

`api.example.test` là địa chỉ minh họa, cần thay bằng endpoint thử nghiệm. `/dev/null` phù hợp Unix; trên Windows có thể dùng `NUL`. Biến `%{exitcode}` cần phiên bản curl hỗ trợ tùy chọn tương ứng.

| Kết quả mẫu | Ý nghĩa |
|---|---|
| `curl_exit=28 http=000` | Curl timeout trước khi có HTTP status phù hợp; `000` **không phải** status HTTP |
| `curl_exit=0 http=408` | Có response HTTP `408`, transfer hoàn thành theo curl, nếu không bật fail-on-status |
| `curl_exit=0 http=504` | Có response HTTP `504`, transfer hoàn thành theo curl, nếu không bật fail-on-status |
| `curl_exit=22 http=504` | Có HTTP `504`; curl được yêu cầu fail on HTTP error qua tùy chọn tương ứng |
| `curl_exit=28 http=200` | Có thể đã nhận status `200` rồi timeout khi truyền body; cần log số byte/framing |

`curl` mặc định **không coi HTTP 4xx/5xx là exit code 22** chỉ vì status không thành công. Muốn lệnh trả nonzero khi nhận HTTP 4xx/5xx và vẫn giữ body lỗi, với phiên bản hỗ trợ dùng:

```bash
curl --fail-with-body \
  --include \
  'https://api.example.test/orders/42'
```

`--fail-with-body` biến nhiều HTTP 4xx/5xx thành exit code `22` theo semantics curl. **Điều đó không thay đổi HTTP status thực tế**, ví dụ 504 vẫn là 504. Nếu kết nối timeout trước response, việc bật tùy chọn này **không tự sinh response 504**.

### Connect timeout, total transfer timeout và upstream timeout

```bash
curl --connect-timeout 0.8 --max-time 3 \
  'https://api.example.test/orders/42'
```

- `--connect-timeout` giới hạn giai đoạn **thiết lập kết nối** theo ngữ nghĩa curl, có thể bao gồm DNS/TCP/TLS phù hợp với kết nối được dùng.
- `--max-time` giới hạn **một transfer**; nó không đổi cấu hình timeout của gateway/server.
- Nếu gateway có upstream timeout **2 giây**, client có thể nhận HTTP `504` trước khi chạm `--max-time 3`.
- Nếu gateway chờ **10 giây** nhưng curl `--max-time 3`, curl có thể trả **exit 28** trước khi gateway kịp gửi `504`.

### Các mốc `time_*` không được cộng trực tiếp

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là những **mốc tích lũy từ đầu transfer** theo semantics curl, không phải các khoảng độc lập. Khi phân tích DNS/TCP/TLS/TTFB, lấy chênh lệch giữa mốc phù hợp và xét connection reuse, proxy, redirect và HTTP version.

## 15. Cách dựng môi trường test để nhìn thấy sự khác biệt

Mục tiêu là quan sát **local timeout** và **HTTP status thực** trên một hệ thống mà bạn kiểm soát; không cố tình tạo tải lên dịch vụ production.

### A. Server Java cố ý trả lời chậm: test local caller timeout

Java JDK cung cấp một HTTP server nhỏ trong module `jdk.httpserver`. Ví dụ Java 17 dưới đây trả response sau **2,5 giây** để caller có thể thử timeout 1 giây.

Lưu đoạn code thành `SlowDemo.java` ở môi trường học tập của bạn:

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class SlowDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8085), 0
        );

        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(2500);
                byte[] body = "{\"ok\":true}"
                    .getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                    "Content-Type", "application/json"
                );
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (java.io.IOException e) {
                // Client có thể đã ngắt khi server trả chậm.
                System.err.println(
                    "Response write failed: " + e.getMessage()
                );
            }
        });

        server.start();
        System.out.println("Listening on http://127.0.0.1:8085");
    }
}
```

Chạy trong môi trường phát triển có JDK 17+:

```bash
java --add-modules jdk.httpserver SlowDemo.java
```

Tại terminal khác:

```bash
curl --max-time 1 \
  --write-out 'curl_exit=%{exitcode} http=%{http_code}\n' \
  'http://127.0.0.1:8085/slow'
```

Kỳ vọng trong điều kiện đơn giản: curl timeout cục bộ trước khi server gửi response headers, thường **exit 28** và không có HTTP status. Nếu đổi thành `--max-time 5`, server có thể trả `200` cùng JSON, vì 5 giây dài hơn thời gian xử lý dự kiến.

**Điểm cần quan sát:** server không hề gửi HTTP 408 hoặc 504. Việc curl bỏ chờ sau 1 giây là **timeout phía gọi**.

Mã server minh họa chưa có cơ chế shutdown điều khiển hoặc giới hạn concurrency production; chỉ sử dụng để học trên loopback và kết thúc tiến trình sau khi kiểm thử.

### B. Mock server trả status 408/504: chỉ test nhánh xử lý HTTP response

Để thử một client **phân biệt status**, có thể viết mock/test HTTP server được cấu hình **cố ý trả `408` hoặc `504`** ngay khi nhận request.

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0

```

và:

```http
HTTP/1.1 504 Gateway Timeout
Content-Length: 0

```

Client sẽ thấy **status 408/504 thật** và `curl` có thể exit 0 nếu không bật fail-on-status. Nhưng **đây là response do mock tạo để thử nhánh xử lý**, không tái hiện nguyên nhân chuẩn của 408 (server nhận request chưa đầy đủ) hay 504 (gateway chờ upstream).

### C. Tái hiện 504 đúng vai trò gateway

Một phép thử thực tế hơn cần:

1. Dựng **upstream test** cố tình trễ trước khi gửi response.
2. Dựng **reverse proxy/gateway** trỏ vào upstream với upstream timeout ngắn.
3. Đặt **client timeout dài hơn** upstream timeout của gateway.
4. Gọi qua proxy và quan sát response `504` nếu đó là chính sách proxy.
5. Đọc gateway error log để chứng minh chính gateway hết hạn chờ upstream.

Tùy sản phẩm, upstream failure có thể cho response `502`/`503`/`504` khác nhau, và có thể cắt connection thay vì gửi body lỗi; không mặc định mọi proxy sinh `504` trong mọi failure.

### D. Tái hiện 408 đúng tình huống nhận request chậm

Cần server HTTP/test proxy thực thi timeout **nhận request headers/body**, rồi gửi **request chưa hoàn chỉnh** trong môi trường kiểm soát. Không dùng một route đã nhận đủ request và cố ý ngủ 3 giây để suy ra 408; trường hợp ấy là **server xử lý chậm**, không phải server chờ request chưa được nhận đủ.

**Không chạy các thử nghiệm slow-request/slowloris hay cố tình giữ connection trên hệ thống không được phép.**

## 16. NGINX/gateway: phân biệt timeout nhận client với đọc upstream

Một reverse proxy có thể có các hạn mức khác nhau ở hai chiều:

| NGINX directive ví dụ | Phạm vi chính |
|---|---|
| `client_header_timeout` | Chờ client gửi request headers |
| `client_body_timeout` | Chờ tiến triển đọc request body từ client |
| `proxy_connect_timeout` | Kết nối tới upstream |
| `proxy_send_timeout` | Gửi request tới upstream |
| `proxy_read_timeout` | Đọc response từ upstream; thường đo **khoảng giữa hai lần đọc** |
| `send_timeout` | Gửi response từ proxy tới downstream client |
| `keepalive_timeout` | Connection nhàn rỗi giữa các request |

Một cấu hình minh họa (không phải cấu hình khuyến nghị copy vào production):

```nginx
server {
    listen 80;

    client_header_timeout 10s;
    client_body_timeout   15s;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_connect_timeout 1s;
        proxy_send_timeout    5s;
        proxy_read_timeout    2s;
        send_timeout          10s;
    }
}
```

Nếu upstream không gửi response trong khoảng mà `proxy_read_timeout` cho phép, proxy có thể tạo **`504` nếu chưa gửi headers cho client**. Tuy nhiên **`proxy_read_timeout 2s` không phải deadline tổng 2 giây**: nếu upstream gửi byte đều đặn trước mỗi khoảng 2 giây, response có thể kéo dài hơn nhiều.

Nếu phía client gửi request headers/body quá chậm, nhóm **client header/body timeout** mới liên quan; không phải `proxy_read_timeout`. Tùy hoàn cảnh, proxy có thể trả `408` hoặc đóng kết nối; không được suy từ tên setting mà chắc chắn client sẽ nhận 408.

### Khi client đã đóng kết nối

Một số cấu hình và tình huống NGINX ghi mã **499** trong access log khi client đóng kết nối trước khi response hoàn tất. `499` **không phải một status HTTP chuẩn** mà client bắt buộc có thể đọc. Nó có thể đi cùng client-side timeout, nhưng cần kiểm tra log nguyên nhân và request lifecycle thay vì mặc định mọi 499 đều do deadline.

## 17. Retry sau local timeout, 408 hoặc 504: không có quy tắc “cứ retry”

Cả ba tình huống có thể là tạm thời, nhưng **retry còn phụ thuộc method, idempotency, dữ liệu đã được xử lý và ngân sách thời gian**.

| Tín hiệu | Có thể retry không? | Rủi ro/điều kiện |
|---|---|---|
| Local connect timeout trước khi gửi HTTP | Có thể, theo chính sách | Network/service tạm lỗi, còn budget |
| Local response timeout sau `POST` | **Không retry mù** | Server có thể đã nhận và commit |
| HTTP `408` | Có thể khi phù hợp RFC và request replay được | Connection mới, method/body/idempotency và giới hạn attempt |
| HTTP `504` với `GET` | Có thể theo chính sách | Upstream có thể vẫn làm việc; retry/backoff/quota |
| HTTP `504` với `POST /payments` | **Không retry mù** | Ambiguous outcome, nguy cơ trả tiền hai lần |
| HTTP `400` vì JSON malformed | Thường không | Không sửa được bằng gửi lại cùng body |
| HTTP `429`/`503` | Theo rate-limit/policy | `Retry-After` nếu có, budget và server load |

### `408` và replay request

RFC 9110 cho phép client có request đang chờ trong đường truyền xem xét **lặp lại request trên connection mới** khi nhận 408 theo điều kiện thích hợp. Nhưng đây **không phải mệnh lệnh retry vô điều kiện mọi method**.

Cần kiểm tra:

- Request body có thể phát lại (*replayable*) không?
- Method có semantics **safe/idempotent** không?
- Bên nhận có thể đã thực thi tác dụng phụ nào chưa?
- Có hợp đồng idempotency key hoặc cơ chế xác minh trạng thái không?
- Còn overall deadline và retry quota không?

Với GET thường dễ retry hơn POST tạo resource. Với POST thanh toán, **idempotency key phải được server thực thi** hoặc cần đối soát kết quả trước khi phát lại.

### `504` không chứng minh upstream chưa commit

Ví dụ:

```text
Client ─ POST /payments ─> Gateway ─> Payment
                                   │
                                   ├─ Payment đã commit
                                   └─ Response trả về chậm/mất

Gateway hết upstream wait → HTTP 504
```

Client nhận 504 nhưng payment có thể đã xảy ra. Nếu lập tức POST lại mà không đối soát, sẽ có nguy cơ giao dịch trùng.

### Retry và backoff cũng tốn ngân sách

```text
Total budget: 3000 ms
Attempt 1:   1700 ms (504 hoặc timeout)
Backoff:      200 ms
Remaining:   1100 ms trước margin
Attempt 2: không được tự cấp lại 3000 ms
```

Đặt giới hạn số lần thử, **exponential backoff có jitter**, rate/concurrency limits và theo dõi retry across client/gateway/backend để tránh retry storm.

## 18. HTTP/1.1, HTTP/2 và HTTP/3 không thay đổi ý nghĩa 408/504

Phần framing và cách hủy luồng thay đổi theo HTTP version, nhưng ý nghĩa các status vẫn theo HTTP Semantics.

### HTTP/1.1

- HTTP request có request line, headers, body theo framing.
- Connection persistent có thể tồn tại qua nhiều request.
- Response 408 của server có thể kèm `Connection: close`.
- Response body có thể dùng `Content-Length` hoặc `Transfer-Encoding: chunked`; client phải kiểm tra hoàn chỉnh.

### HTTP/2

- Nhiều stream được multiplex trên cùng connection.
- Một stream bị reset **không tự là HTTP 504**.
- Response 408/504 vẫn có thể được biểu diễn bằng status pseudo-header `:status` tương ứng nếu server thật sự trả response.
- Không sử dụng HTTP/1.1 `Transfer-Encoding: chunked`.

### HTTP/3

- Chạy trên QUIC/UDP và TLS 1.3 tích hợp.
- Stream/connection errors của QUIC không tự chuyển thành `408` hoặc `504` ở phía caller.
- Status 408/504 vẫn có nghĩa HTTP, nhưng việc hoàn tất body tuân theo stream semantics HTTP/3.

**Không gán mã status HTTP** cho mọi TCP reset, HTTP/2 `RST_STREAM` hay QUIC stream reset. Đó là tín hiệu giao thức/transport khác và có thể xảy ra trước hoặc sau khi headers đã đến.

## 19. Quan sát và tracing: tìm đúng bên sở hữu timeout

Khi client báo lỗi, hãy thu thập **bằng chứng tại từng hop**:

```text
operation=loadOrder
method=GET
route=/orders/{id}
client_deadline_ms=3000
client_elapsed_ms=3005
client_result=local_timeout
http_status=none
trace_id=abc123
```

Ví dụ khác khi gateway trả 504:

```text
client_result=http_response
http_status=504
client_elapsed_ms=2100
gateway_upstream_wait_ms=2000
gateway_failure_stage=upstream_response_headers
gateway_error=upstream_timeout
trace_id=xyz456
```

Đây là schema log minh họa, không phải header HTTP. Một `http_status=none` nghĩa là **telemetry ở tầng đó chưa có response**; không phải status HTTP thực sự tên “none”.

### Những field hữu ích

| Field | Giúp trả lời |
|---|---|
| `trace_id` / `request_id` | Gắn kết client, gateway, backend |
| `caller_deadline_ms` / `remaining_ms` | Caller hết hạn lúc nào? |
| `http_status` + `response_received` | Có HTTP response thật không? |
| `failure_owner` | Client, gateway, backend hay DB? |
| `failure_stage` | DNS, connect, TLS, request_body_read, upstream_wait, response_body |
| `exception_class` / cause chain | Timeout cục bộ hay lỗi kết nối khác? |
| `upstream_status` / gateway error log | Gateway có nhận response upstream không? |
| `bytes_sent`, `bytes_received` | Request/response đã truyền bao nhiêu? |
| `body_complete` | Nhận đủ body hay bị cắt? |
| `attempt`, `retry_reason` | Có retry chồng tầng không? |
| `http_version` | HTTP/1.1, HTTP/2 hay HTTP/3? |

**Không cộng các span lồng nhau** để tính tổng latency. Từ client tới gateway, gateway tới backend rồi DB query có thể nằm trong một timeline chung; cần waterfall/critical path, không tính trùng thời gian.

### Tương quan thời gian giữa các máy

Dùng `System.nanoTime()` để đo elapsed **trong cùng tiến trình**; không so sánh trực tiếp giá trị monotonic của hai máy. Khi dùng absolute deadline giữa hop, phải xét đồng hồ lệch và local max. Header deadline nội bộ chỉ có hiệu lực nếu ứng dụng thực sự **truyền và áp dụng** nó.

## 20. Chẩn đoán nhanh: nhìn tín hiệu nào, hỏi ai?

| Người dùng báo | Bước đầu nên kiểm tra | Bên cần điều tra sâu |
|---|---|---|
| “Java ném `HttpTimeoutException`” | Đã có response chưa? Connect/request/body timeout nào? | Client timing, proxy và backend trace |
| “Browser hủy sau 3 giây” | `AbortSignal`, Fetch/Network, status có nhận chưa? | Browser + gateway |
| “Nhận HTTP `408`” | Server/proxy có nhận đủ request headers/body không? | Phía nhận request |
| “Nhận HTTP `504`” | Gateway timeout hop upstream nào? | Gateway + upstream |
| “Nhận 502” | Upstream response/transport/protocol lỗi gì? | Gateway error log |
| “GET nhận 200 nhưng JSON thiếu” | Framing/body đọc đủ chưa? | Client body, gateway streaming |
| “POST timeout, server có record” | Tác dụng phụ đã commit? Retry trùng? | Backend nghiệp vụ/idempotency |
| “Curl exit 28, http=000” | Có HTTP response hay chưa? | Curl timing + DNS/connect/TLS/response wait |
| “Curl exit 0, http=504” | Gateway đã trả response 504 | Gateway/upstream logs |
| “Proxy log 499” | Client đóng lúc nào, vì sao? | Proxy + client deadline |

### Quy trình 8 bước

1. **Xác định method và URL:** `GET`, `POST`, upload hay stream; URL đã redirect chưa?
2. **Có HTTP response thật không?** Status/headers đã tới chưa?
3. **Nếu không có:** xem DNS/connect/TLS/write/read/overall timeout và exception/cause.
4. **Nếu có `408`:** tập trung thời gian nhận request ở server/proxy, upload và framing.
5. **Nếu có `504`:** tập trung gateway/proxy và upstream response timing, queue, connect, TLS.
6. **Kiểm tra body completeness:** status thành công hoặc lỗi đều có thể bị cắt giữa chừng.
7. **Xác định outcome nghiệp vụ:** đặc biệt với POST/PUT/DELETE, kiểm tra idempotency/commit.
8. **Chỉnh đúng timeout theo pha và deadline chung**, không tăng tất cả giới hạn cùng lúc.

## 21. Những sai lầm thiết kế cần tránh

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Timeout phía gọi = HTTP 408 | 408 do server chưa nhận request hoàn chỉnh | Giữ local exception khác HTTP status |
| Java `HttpTimeoutException` = HTTP 504 | 504 là response của gateway/proxy | Chỉ ghi 504 khi thật sự nhận response |
| HTTP 504 nghĩa DNS của browser lỗi | Browser đã nhận response từ gateway | Điều tra upstream hop |
| HTTP 408 nghĩa server xử lý DB quá lâu | 408 liên quan nhận request | Xem timeout nhận headers/body |
| HTTP 504 bảo đảm POST chưa commit | Backend có thể đã commit nhưng trả muộn | Idempotency/đối soát |
| Thấy `200` rồi coi response thành công | Body có thể bị cắt sau headers | Xác minh framing và parse |
| Đặt mọi timer cùng 3 giây | Dễ race và thiếu margin, không chia sẻ deadline | Propagate remaining budget theo chính sách |
| Reset deadline mỗi retry/redirect | Tổng thao tác vượt SLO | Dùng một deadline chung |
| Curl exit code 28 thành HTTP 28 | Hai hệ thống mã khác nhau | Log exit code và http_code riêng |
| Curl exit code 0 chắc là HTTP 200 | HTTP 408/504 có thể exit 0 mặc định | Kiểm tra status thực tế |
| Parse body lỗi gateway như JSON mặc định | Proxy có thể trả HTML | Dựa vào `Content-Type` response |
| Retry mọi 408/504 tức thì | Có thể tăng tải hoặc trùng thao tác | Backoff/jitter, idempotency, quota |
| Coi abort là rollback | Backend có thể tiếp tục hoặc đã commit | Cancellation best effort + integrity |
| Ghi 499 như status HTTP chuẩn | 499 thường là mã log NGINX phi chuẩn | Ghi rõ source của log |
| Chỉ nhìn log client | Không thấy gateway/backend timeout origin | Trace nhiều hop và kiểm tra phase |

## 22. Bài tập tự kiểm tra

**Câu 1.** Java HttpClient đặt timeout 2 giây rồi ném `HttpTimeoutException` trước khi có response. Có được ghi `HTTP 408` không?

**Đáp án:** Không. Đây là timeout phía gọi; không có bằng chứng server thực sự gửi response `408`.

**Câu 2.** Server chờ một client gửi đủ request headers nhưng client cứ gửi dở trong 15 giây. Status nào có thể phù hợp?

**Đáp án:** `408 Request Timeout`, vì server chưa nhận request hoàn chỉnh trong thời gian sẵn sàng chờ. Server cũng có thể đóng kết nối mà không gửi response.

**Câu 3.** Gateway gửi request tới upstream rồi chờ 2 giây không thấy response, trong khi client cho phép chờ 10 giây. Client có thể nhận gì?

**Đáp án:** `504 Gateway Timeout` nếu gateway thực sự tạo và gửi response `504` khi upstream timeout. Client không cần hết local deadline.

**Câu 4.** Gateway timeout 8 giây nhưng client chỉ chờ 2 giây. Có chắc client nhận `504` không?

**Đáp án:** Không. Client có thể hủy sau 2 giây, trước khi gateway chạm timeout 8 giây.

**Câu 5.** Một client nhận status `200` sau 100 ms nhưng body bị ngắt ở 2 giây do read timeout. Kết quả là HTTP 408 hay 504?

**Đáp án:** Không tự là một trong hai. Đã có status `200` nhưng body không hoàn chỉnh và có lỗi đọc/timeout cục bộ.

**Câu 6.** `curl --max-time 1` dừng request chậm với exit code 28 và http_code 000. `000` có phải status code HTTP do server trả không?

**Đáp án:** Không. `000` là cách curl biểu diễn không có HTTP status phù hợp; exit 28 là lỗi timeout của công cụ.

**Câu 7.** `curl` nhận HTTP 504 nhưng không bật `--fail`. Exit code có thể là 0 không?

**Đáp án:** Có. Curl có thể hoàn tất transfer HTTP và báo exit 0 dù status là 504; phải đọc `http_code` riêng.

**Câu 8.** `fetch` nhận response `408`. Promise có tự reject chỉ vì status này không?

**Đáp án:** Thường không. Fetch resolve `Response` với `status=408`; ứng dụng kiểm tra `response.ok`/`status` và quyết định xử lý.

**Câu 9.** `AbortSignal.timeout(3000)` có làm server tự gửi `408` sau 3 giây không?

**Đáp án:** Không. Signal là timeout/hủy ở phía gọi; không buộc server gửi status 408.

**Câu 10.** Có nên retry `POST /payments` ngay khi nhận `504` không?

**Đáp án:** Không tự động. Backend có thể đã commit. Cần idempotency key được server thực thi hoặc cách tra cứu/đối soát kết quả.

**Câu 11.** HTTP `408` khác HTTP `504` ở điểm gì?

**Đáp án:** `408`: bên nhận chưa nhận request hoàn chỉnh kịp hạn. `504`: gateway/proxy chưa nhận response cần thiết từ upstream kịp hạn.

**Câu 12.** Browser nhận HTTP 504 từ CDN. Có thể kết luận DNS giữa browser và CDN bị lỗi không?

**Đáp án:** Không. Browser đã nhận HTTP response. Lỗi có thể ở hop CDN/gateway → origin/upstream.

**Câu 13.** NGINX log `499` có phải status HTTP chuẩn trả về cho browser không?

**Đáp án:** Không. 499 là mã log phi chuẩn thường liên quan việc client đóng kết nối, không phải HTTP status chuẩn.

**Câu 14.** HTTP/2 stream bị reset trước khi nhận headers. Có tự chuyển thành HTTP 504 không?

**Đáp án:** Không. Stream reset là tín hiệu HTTP/2; chỉ có `504` khi một thành phần thực sự gửi response HTTP 504.

**Câu 15.** Gateway có `proxy_read_timeout 2s` nhưng upstream cứ gửi 1 byte mỗi 1,5s. Có chắc tổng response xong trong 2s không?

**Đáp án:** Không. Read idle có thể reset mỗi khi nhận byte; cần tổng deadline hoặc progress/throughput policy với response hữu hạn.

**Câu 16.** Vì sao `504` không cho biết chắc timeout ở DNS, connect, TLS hay response headers của gateway?

**Đáp án:** Vì status chỉ mô tả gateway chưa có upstream response đúng hạn. Nguyên nhân cụ thể cần gateway error log/trace và cấu hình timeout.

**Câu 17.** Client có deadline tổng 3 giây, đã tốn 2,4 giây trước retry. Có thể cấp 3 giây mới cho attempt sau không?

**Đáp án:** Không. Chỉ còn khoảng 0,6 giây trước margin; backoff và attempt tiếp phải nằm trong deadline chung.

**Câu 18.** Nếu server trả `304 Not Modified` không có body JSON, có nên chờ tới read timeout rồi báo lỗi không?

**Đáp án:** Không. `304` không mang body mới theo HTTP semantics; cache/client sử dụng representation đã lưu nếu điều kiện cache hợp lệ.

## Ghi nhớ

- **Timeout phía gọi là lỗi/cancellation cục bộ**, không tự có HTTP status. Nó có thể xảy ra trước khi nhận headers hoặc trong lúc đọc body.
- **`408 Request Timeout`**: server chưa nhận đủ **request** trong thời gian chờ. **`504 Gateway Timeout`**: gateway/proxy chưa nhận được **upstream response** kịp thời.
- **Có response `408`/`504` thật** nghĩa là client đã nhận một HTTP status; đừng đánh đồng với `HttpTimeoutException`, `AbortSignal` hay `curl exit 28`.
- **Không nhận kết quả không đồng nghĩa server chưa xử lý**, đặc biệt với `POST`. Trước retry, kiểm tra idempotency, khả năng replay body và trạng thái nghiệp vụ.
- Deadline toàn thao tác phải bao gồm connect, TLS, upload, chờ response, body, retry/redirect và phần parse cần thiết. Timeout ở các hop **không tự đồng bộ**.
- Dựa trên **status, exception, stage, trace, body completeness và cấu hình gateway** để chẩn đoán; chỉ thay đổi timeout sau khi biết ai đang chờ điều gì.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: 408 Request Timeout, 504 Gateway Timeout và idempotency](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing và connection management](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 stream framing và error handling](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 17 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html)
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [curl — exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage: --max-time, --connect-timeout, --fail-with-body, --write-out](https://curl.se/docs/manpage.html)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [NGINX — core module: client_header_timeout / client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
