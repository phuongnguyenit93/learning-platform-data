# Phân biệt lỗi DNS, lỗi kết nối, lỗi TLS và phản hồi lỗi HTTP

Một client gọi `https://api.example.test/orders/42` rồi nhận thông báo “Request failed”. Thông báo đó **không cho biết** lỗi thuộc tầng nào: hostname có thể không phân giải được, kết nối TCP/QUIC có thể không thiết lập được, TLS có thể từ chối chứng chỉ, hoặc server đã nhận request và **thật sự trả một HTTP response** với status `404`, `503` hay `504`. Những hiện tượng này khác nhau về **điểm xảy ra, bằng chứng có sẵn, cách khắc phục và độ an toàn khi retry**.

Bài học thuộc chương **Thời gian và lỗi**, trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Chúng ta sẽ đi qua hành trình HTTP request–response từ URL, method, status code, headers, body, phiên bản giao thức tới kết nối; phân biệt **lỗi DNS**, **lỗi kết nối/transport**, **lỗi TLS** và **HTTP error response**; đồng thời thực hành cách chẩn đoán với Java HttpClient, trình duyệt, `curl` và hệ thống có proxy/gateway.

## 1. Nguyên tắc đầu tiên: có HTTP response thật hay không?

Câu hỏi quan trọng nhất khi bắt đầu debug là:

> **Client đã nhận được HTTP response với status code và headers hợp lệ chưa?**

Nếu câu trả lời **chưa**, ta thường đang ở nhóm **DNS, transport, TLS, timeout cục bộ** hoặc lỗi giao thức xảy ra **trước khi nhận response**. Khi đó **không thể khẳng định server trả `500` hay `504`** chỉ dựa vào exception.

Nếu câu trả lời **có**, client đã nhận được một HTTP response; tiếp theo mới xem status, media type, body và **thành phần nào tạo response đó**: origin server, reverse proxy, CDN hay API gateway.

| Quan sát | Có HTTP status từ response không? | Ví dụ |
|---|---|---|
| Hostname không phân giải được | Thường **không** | DNS `NXDOMAIN`, resolver timeout |
| TCP connect không thành công | **Không** | Connection refused, unreachable, connect timeout |
| TLS handshake/xác thực máy chủ không thành công | Thường **không** từ origin | Certificate mismatch, handshake failure |
| Client chủ động timeout/abort trước response | Có thể **không** | `HttpTimeoutException`, `AbortError` |
| Proxy trả trang lỗi | **Có** | `502 Bad Gateway`, `504 Gateway Timeout` |
| Server từ chối request hợp lệ ở tầng HTTP | **Có** | `401`, `403`, `404`, `429` |
| Server lỗi khi thực thi | **Có**, nếu gửi được response | `500`, `503` |
| Đã nhận `200` rồi body bị cắt | **Đã có status**, nhưng content chưa hoàn chỉnh | EOF sớm, stream reset |

**Có status không đồng nghĩa body đã hoàn chỉnh.** Client có thể nhận `200 OK` rồi kết nối bị reset trước khi tải đủ JSON. Khi đó vẫn phải xử lý **lỗi truyền tải/body completeness**, không gọi kết quả là thành công.

## 2. Hành trình từng tầng của một request HTTPS

Với HTTPS dùng HTTP/1.1 hoặc HTTP/2 trên TCP và **mở kết nối mới**, một hành trình điển hình:

```text
Ứng dụng gọi https://api.example.test/orders/42
    │
    ├── Parse URL, kiểm tra scheme/host/port
    │
    ├── DNS: hostname → một hoặc nhiều địa chỉ IP
    │       └── Nếu lỗi: chưa gửi HTTP request tới origin
    │
    ├── TCP connect tới IP:443
    │       └── Nếu lỗi: chưa có HTTP response từ origin
    │
    ├── TLS handshake và kiểm tra chứng chỉ/hostname
    │       └── Nếu lỗi: thường chưa truyền HTTP request tới origin
    │
    ├── Gửi HTTP request: method, path/query, headers, body
    │
    ├── Server / proxy / gateway xử lý
    │       └── Có thể trả response status 4xx, 5xx...
    │
    ├── Nhận response status + headers
    │
    ├── Nhận đủ body / xử lý Content-Encoding
    │
    └── Parse JSON/HTML/file, kiểm tra hợp đồng ứng dụng
```

Sơ đồ này là **mô hình để phân loại lỗi**, không phải toàn bộ hành vi bắt buộc của mọi HTTP version:

- **Connection reuse:** DNS/TCP/TLS có thể đã hoàn tất từ request trước.
- **HTTP/2:** có nhiều request/response stream song song trên một TCP/TLS connection.
- **HTTP/3:** sử dụng QUIC/UDP và TLS 1.3 tích hợp, không đi qua TCP three-way handshake.
- **Proxy:** có thể có một kết nối **client → proxy** và một kết nối khác **proxy → upstream**; lỗi upstream có thể được proxy biến thành HTTP status ở chiều client.
- **Upload streaming/HTTP/2:** server có thể bắt đầu xử lý trong khi client còn đang gửi body; các pha không luôn nối tiếp hoàn toàn.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["HTTP call thất bại"] --> B{"Có nhận HTTP status/headers?"}
    B -->|Không| C{"Đã phân giải hostname?"}
    C -->|Không| D["Kiểm tra DNS/resolver/cache"]
    C -->|Có| E{"Kết nối transport hoàn tất?"}
    E -->|Không| F["Kiểm tra IP/port/route/firewall/connect"]
    E -->|Có| G{"TLS xác minh thành công?"}
    G -->|Không| H["Kiểm tra certificate/hostname/SNI/trust"]
    G -->|Có| I["Kiểm tra timeout gửi/chờ response, reset và protocol"]
    B -->|Có| J{"Status code là gì?"}
    J -->|4xx| K["Request/auth/rate limit/contract"]
    J -->|5xx| L["Server/gateway/upstream"]
    J -->|2xx hoặc 3xx| M["Kiểm tra redirect, body hoàn chỉnh, parse"]
    K --> N["Đọc Content-Type + body lỗi thực tế"]
    L --> N
```

**Điểm cần giữ:** một request thất bại ở tầng mạng **không tự có mã HTTP**, còn một `504` thật có thể xuất hiện dù kết nối browser → gateway hoạt động bình thường.

## 3. Lỗi DNS: tên chưa được phân giải thành đích kết nối

DNS giúp tìm địa chỉ IP hoặc dữ liệu định tuyến liên quan tới hostname. Ví dụ:

```text
URL host: api.example.test
DNS lookup → địa chỉ IP nếu có
TCP/QUIC connection tới địa chỉ đích
```

`api.example.test` trong bài chỉ là hostname minh họa. Khi DNS lookup thất bại, client thường **chưa có địa chỉ đích phù hợp để gửi request HTTP tới origin**.

### Các loại lỗi DNS phổ biến

| Hiện tượng | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| `NXDOMAIN` | DNS trả lời tên được hỏi không tồn tại trong ngữ cảnh truy vấn | Hostname đánh máy sai, zone/record, split-horizon DNS |
| `SERVFAIL` | DNS server không thực hiện được truy vấn theo cách cần thiết | Resolver/upstream DNS, DNSSEC, sự cố dịch vụ |
| DNS timeout | Resolver không có đáp án kịp hạn | DNS server, mạng tới resolver, timeout và retry của resolver |
| Kết quả DNS cũ | Cache/TTL hoặc rollout địa chỉ chưa nhất quán | Cache nhiều tầng, TTL, thay đổi DNS |
| IPv6 trả lời được nhưng đường mạng IPv6 hỏng | Không hẳn DNS lỗi | Kiểm tra AAAA/A, route và lựa chọn địa chỉ |
| Tên nội bộ chỉ có ở một mạng | Phân giải phụ thuộc VPN/split DNS | VPN, DNS search domain, môi trường deployment |

**`NXDOMAIN` không phải `404 Not Found`.** `NXDOMAIN` là phản hồi DNS; `404` là một **HTTP response** sau khi đã giao tiếp được với một HTTP server.

### DNS trả lời thành công vẫn có thể không kết nối được

Resolver có thể trả địa chỉ IP, nhưng:

- Server không lắng nghe port `443`;
- Firewall ngăn gói tin;
- Route tới địa chỉ đó không hoạt động;
- IPv6 hỏng trong khi IPv4 hoạt động;
- Load balancer nhận kết nối nhưng upstream backend lỗi.

Vì vậy một tên DNS có record hợp lệ **không chứng minh API sẵn sàng**. Sau DNS, cần phân loại tiếp lỗi **transport connect**.

### Cache và connection reuse

DNS thường có cache tại trình duyệt, hệ điều hành, resolver hoặc runtime; connection HTTP có thể đã được tái sử dụng mà không cần lookup mới. Một request **không thấy DNS phase** không có nghĩa DNS bị bỏ qua sai; có thể client đã có kết nối sẵn.

Không tự đặt mọi sự cố sau một deployment là “DNS caching” nếu chưa đối chiếu **IP thực được chọn, TTL, connection reuse, proxy và upstream logs**.

## 4. Lỗi kết nối: TCP/QUIC không tới được endpoint

Sau khi có địa chỉ, client phải thiết lập kết nối tới IP và port (hoặc qua proxy).

Ví dụ HTTPS trên TCP:

```text
Client                         Server:443
   │ -------- SYN ----------> │
   │ <----- SYN/ACK ---------- │
   │ -------- ACK ---------->  │
         TCP established
```

Những lỗi thường gặp:

| Loại lỗi | Mô tả thường gặp | Dấu hiệu phân biệt |
|---|---|---|
| **Connection refused** | Host/thiết bị mạng chủ động từ chối kết nối, ví dụ không có process lắng nghe port | Có thể báo lỗi khá nhanh |
| **Connect timeout** | Không hoàn tất kết nối trước thời hạn | Thường chờ đến connect timeout rồi báo lỗi |
| **Network/host unreachable** | Không có đường đi/host không tới được theo thông tin mạng | Có thể báo từ network stack |
| **Connection reset** | Kết nối đang tồn tại bị reset | Có thể xảy ra cả trước và sau HTTP headers |
| **Broken pipe/write failure** | Không ghi tiếp được byte vào kết nối | Có thể xảy ra khi gửi upload/body |
| **Connection closed/EOF early** | Bên kia đóng trước khi thông điệp hoàn chỉnh | Cần xem request/response framing |
| **Proxy connect failure** | Proxy không tới được origin/upstream | Browser có thể nhận lỗi HTTP do proxy tạo, hoặc lỗi transport tới proxy |

**Refused khác timed out.** “Connection refused” thường gợi ý đã có tín hiệu từ chối; “connect timed out” gợi ý không hoàn tất thiết lập kết nối đúng hạn. Tuy nhiên log và exception cụ thể còn tùy hệ điều hành, firewall, proxy và công cụ.

### HTTP/3/QUIC không dùng TCP connect

HTTP/3 sử dụng QUIC trên UDP và tích hợp TLS 1.3 trong quá trình thiết lập kết nối QUIC. Không nên đọc một **lỗi QUIC handshake** như thể nó chắc chắn là TCP `SYN` bị từ chối. Cần xác định protocol thực tế, khả năng fallback sang HTTP/2, UDP filtering và các metric của client.

### Kết nối thành công không đồng nghĩa response thành công

TCP handshake thành công chỉ tạo kênh vận chuyển; TLS còn có thể thất bại, HTTP server có thể trả `401`, `500`, hoặc body có thể bị cắt. **Đừng gộp “port 443 mở” thành “API healthy”** nếu chưa gửi và xác minh một request phù hợp.

## 5. Lỗi TLS: đã có transport nhưng chưa thiết lập được kênh HTTPS tin cậy

Với HTTPS trên TCP, sau khi kết nối, client và server thỏa thuận TLS. Client cần kiểm tra chứng chỉ và tên máy chủ để xác nhận mình đang kết nối đúng bên.

### Các nguyên nhân quan trọng

| Nguyên nhân | Biểu hiện thường gặp | Cách khắc phục đúng |
|---|---|---|
| Certificate expired/not yet valid | Certificate validity error | Gia hạn chứng chỉ, kiểm tra đồng hồ hệ thống |
| Hostname mismatch | Certificate không hợp với host trên URL | Sửa URL/chứng chỉ/SNI, không bỏ xác minh |
| Missing/untrusted CA chain | Trust path/PKIX failure | Cấu hình trust store và certificate chain hợp lệ |
| TLS protocol/cipher mismatch | Handshake failure/alert | Kiểm tra phiên bản TLS và bộ thuật toán |
| SNI/routing sai | Server chọn certificate hoặc virtual host khác | Kiểm tra SNI và tên host |
| mTLS thiếu client certificate | Server từ chối handshake hoặc yêu cầu xác thực | Cấu hình client certificate/CA được phép |
| TLS handshake timeout | Không hoàn tất thương lượng trước hạn | Điều tra mạng, RTT, packet loss, proxy/server tải cao |
| ALPN/protocol mismatch | Không thống nhất giao thức ứng dụng phù hợp | Kiểm tra HTTP/1.1/2/3 và cấu hình ALPN |
| Proxy/HTTPS interception sai cấu hình | Certificate bị thay, chain/trust không khớp | Kiểm tra proxy hợp lệ và policy tổ chức |

**Lỗi xác minh chứng chỉ không phải timeout.** Tăng connect timeout từ 1 lên 30 giây sẽ không làm certificate hết hạn trở thành hợp lệ.

### TLS thất bại có HTTP status không?

Nếu client đang kết nối **trực tiếp tới HTTPS origin** mà TLS handshake thất bại trước khi gửi HTTP request, thường **không có HTTP response từ origin**.

Nhưng nếu client nói chuyện qua proxy, có thể có **HTTP response từ proxy** (ví dụ khi thiết lập HTTP CONNECT tunnel thất bại) hoặc proxy đã bắt tay TLS với client thành công rồi gặp lỗi TLS **ở hop proxy → origin**. Khi đó client có thể nhận `502` hoặc `504` thật từ proxy. Do đó phải hỏi **TLS bị lỗi ở hop nào**.

### Không tắt TLS verification để “sửa lỗi mạng”

Tùy chọn `curl -k`/`--insecure` bỏ qua kiểm tra chứng chỉ máy chủ trong những điều kiện của công cụ. Nó **không phải giải pháp sản xuất**: client có thể kết nối nhầm máy chủ mà không phát hiện, gây rủi ro lộ token, cookie và dữ liệu riêng tư.

Nếu chứng chỉ sai, nên sửa **hostname, trust chain, thời gian, certificate, SNI, proxy**, thay vì buộc client tin mọi máy chủ.

## 6. HTTP error response: server hoặc gateway **đã trả lời**

Một HTTP response có status lỗi vẫn là **một response hợp lệ về giao thức** nếu status/headers/framing được truyền đúng.

Ví dụ client gửi:

```http
GET /orders/unknown HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Order was not found."
}
```

Ta đã **nhận được HTTP response**. DNS, kết nối và TLS ở đường đi tới điểm trả response đã hoạt động đủ để giao thông điệp này.

### 4xx và 5xx là phạm vi khác nhau

| Nhóm | Ý nghĩa chung | Ví dụ |
|---|---|---|
| **4xx** | Server không thể hoặc sẽ không xử lý request theo những điều kiện thuộc phía request/client | `400`, `401`, `403`, `404`, `408`, `409`, `413`, `415`, `422`, `429` |
| **5xx** | Server/gateway không thực hiện được request do lỗi hoặc trạng thái phía server | `500`, `502`, `503`, `504` |

Phân loại không có nghĩa mọi `4xx` đều là “lỗi lập trình client” và mọi `5xx` đều do source code backend. Một `408` có thể đến từ server khi **chưa nhận request đầy đủ**; một `502` có thể do **proxy không kết nối/nhận thông điệp đúng** từ upstream; `503` có thể do bảo trì hoặc quá tải.

### JSON lỗi là một hợp đồng, không phải điều bắt buộc của HTTP

Ví dụ response lỗi dạng `application/problem+json` (RFC 9457) giúp client xử lý thống nhất, nhưng không phải server nào cũng hỗ trợ:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30

{"type":"about:blank","title":"Service Unavailable","status":503}
```

Một CDN có thể trả HTML `text/html` khi lỗi upstream. **Đừng gọi JSON parser chỉ vì request có `Accept: application/json`**; phải kiểm tra **response status** và **Content-Type thực tế**.

## 7. Các mã status thường bị nhầm với lỗi mạng

| Status | Ý nghĩa chính | Điều không chứng minh |
|---|---|---|
| `400 Bad Request` | Request bị từ chối do cú pháp, cấu trúc hoặc điều kiện request theo server | Không phải DNS error |
| `401 Unauthorized` | Thiếu thông tin xác thực hợp lệ; thường có `WWW-Authenticate` khi áp dụng | Không có nghĩa kết nối TLS hỏng |
| `403 Forbidden` | Server hiểu request nhưng không cho phép | Không phải TCP connection refused |
| `404 Not Found` | Không có/không công bố representation tài nguyên | Không phải DNS NXDOMAIN |
| `408 Request Timeout` | Server không nhận request hoàn chỉnh đúng hạn | Không phải mọi client read timeout |
| `429 Too Many Requests` | Rate limit | Không đồng nghĩa network timeout |
| `500 Internal Server Error` | Lỗi phía server ngoài dự kiến | Không tự chỉ DB, TLS hay DNS |
| `502 Bad Gateway` | Gateway/proxy nhận response không hợp lệ từ upstream trong vai trò gateway | Không phải định nghĩa riêng “DNS không phân giải được” |
| `503 Service Unavailable` | Tạm không sẵn sàng, ví dụ quá tải/bảo trì | Không bắt buộc retry sẽ thành công |
| `504 Gateway Timeout` | Gateway/proxy không nhận phản hồi upstream cần thiết đúng hạn | Không chứng minh upstream chưa commit |

**`502` và `504` không xác định chính xác pha bị lỗi** chỉ từ con số. Khi gateway kết nối upstream thất bại hoặc TLS phía upstream lỗi, mã cụ thể có thể phụ thuộc implementation/policy. Tracing và error log của gateway là nguồn cần xem.

### `408` và local timeout

`408 Request Timeout` liên quan server không nhận request đầy đủ trong khoảng nó sẵn sàng chờ. Khi **Java HttpClient** hết thời gian chờ DNS/connect/response, nó không tự “trả `408`” cho chính mình; thường ném exception.

### `504` và việc đã tạo dữ liệu

Gateway timeout không chứng minh server phía sau chưa xử lý. Một `POST /payments` có thể đã commit nhưng gateway mất response hoặc hết hạn chờ. **Không retry mù các thao tác có tác dụng phụ chỉ vì thấy `504`.**

## 8. Proxy, CDN và load balancer có thể biến lỗi nội bộ thành status bên ngoài

Hãy xét:

```text
Browser ──TLS──> CDN ──TLS──> API Gateway ──TLS──> Orders
       hop A          hop B           hop C
```

Giả sử browser đã thiết lập TLS tới CDN thành công:

- **Orders DNS thất bại tại gateway:** Browser vẫn có thể nhận một `502` hoặc response lỗi khác do gateway/CDN tạo.
- **Gateway không connect được Orders:** Browser có thể nhận `502`, `503` hoặc `504` tùy loại lỗi và cấu hình gateway.
- **TLS giữa gateway và Orders thất bại:** Browser thường **không thấy TLS exception của hop C**; nó có thể nhận HTTP lỗi do gateway.
- **Orders trả `404`:** Gateway có thể chuyển `404` và body từ Orders, hoặc áp một policy biến đổi response.
- **Browser không phân giải được hostname CDN:** Không có HTTP response từ CDN; đây là DNS error phía browser.

**Từ phía browser chỉ thấy một lỗi HTTP ở edge không thể suy ra chính xác lỗi nào ở upstream.** Cần kết hợp request ID, trace, proxy logs và application logs.

### Trang lỗi proxy có thể là HTML

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad Gateway</body></html>
```

`Content-Type` response quyết định cách parse body. Nếu client thực hiện `JSON.parse` trên HTML này và nhận `SyntaxError`, lỗi parser là **triệu chứng phụ** của HTTP error response; không phải nguyên nhân gốc của `502`.

### Status đã gửi, sau đó body hỏng

Một gateway đã gửi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 1200

[200 byte đầu tiên của JSON]
```

rồi mất upstream. Nó không thể đổi status đã gửi thành `504` trong cùng response. Client có thể báo **truncated body, connection reset hoặc JSON parse error**, dù đã quan sát `200`.

Cần xác minh **độ dài/framing và end-of-stream**, nhất là download, streaming và dữ liệu tài chính.

## 9. Lỗi transport trong khi truyền body

Không phải mọi lỗi mạng đều xảy ra **trước** khi gửi request.

### Gửi request chưa xong

Với upload lớn:

```http
POST /files HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 5000000

[byte upload đang được gửi]
```

Kết nối có thể reset sau khi mới gửi một phần body. Client thấy write/connection error và không biết server đã nhận đến đâu. Với endpoint streaming, server cũng có thể tạo response lỗi trước khi đọc hết upload.

### Đã nhận response headers nhưng chưa nhận body

Nếu `Content-Length: 1200` mà mới đọc 200 byte rồi EOF, body **chưa hoàn chỉnh**. Nếu HTTP/1.1 dùng chunked, cần nhận chunk kết thúc hợp lệ. Với HTTP/2/3, end-of-stream và stream reset có semantics tương ứng.

**JSON parser thành công hay không không thay thế việc kiểm tra framing.** Ứng dụng thường nên dựa vào HTTP library để phát hiện incomplete body, rồi xử lý lỗi truyền tải và schema thay vì ghép một response mới vào phần body cũ một cách tùy tiện.

### Timeout không chứng minh server chưa nhận POST

Nếu server tạo đơn thành công rồi kết nối bị mất trước khi client đọc response, client có thể thấy `IOException`. Lúc đó trạng thái nghiệp vụ là **không chắc chắn đối với client** (*ambiguous outcome*), không phải “đã thất bại”. Khi retry POST, cần idempotency key được server thực thi hoặc tra cứu/đối soát trạng thái.

## 10. DNS, connect, TLS và HTTP timeout là các loại deadline khác nhau

Trong một thao tác logic, nhiều timer có thể được cấu hình:

| Giới hạn | Phạm vi điển hình | Không đồng nghĩa |
|---|---|---|
| DNS lookup timeout | Phân giải hostname theo resolver/client | Response timeout |
| Connect timeout | Thiết lập transport connection mới | TLS validation, body read |
| TLS handshake timeout | Hoàn tất bắt tay bảo mật | Certificate mismatch tự hết |
| Request write timeout | Gửi headers/body | Server processing timeout |
| Response/header timeout | Chờ status/headers/first byte theo client | Tải hết response body |
| Read idle timeout | Chờ dữ liệu trên stream trong một khoảng | Thời gian hoàn tất cả file |
| Per-attempt timeout | Một lần gọi HTTP | Toàn chuỗi retry/redirect |
| Overall operation deadline | Từ đầu thao tác tới kết quả dùng được | Một timer duy nhất ở socket |

Ví dụ:

```text
Client total budget:      3000 ms
DNS:                       80 ms
TCP connect:              100 ms
TLS handshake:            130 ms
Upload request:            40 ms
Gateway/server wait:      900 ms
Read complete body:       300 ms
Parse/validate:            50 ms
Total elapsed:           1600 ms
Remaining:               1400 ms
```

Đây là ví dụ tuần tự để hiểu ngân sách. Metric quan sát thực tế có thể **lồng nhau/chồng nhau**; không cộng thời gian server xử lý vào TTFB nếu TTFB đã bao gồm thời gian chờ server.

### Một deadline chung qua các bước

```text
remaining = totalBudget - elapsedFromStart
phaseTimeout = min(localCap, remaining - completionMargin)

if phaseTimeout <= 0:
    không khởi động pha/attempt mới
```

Trong một tiến trình, đo elapsed bằng monotonic clock như Java `System.nanoTime()` hoặc `performance.now()`. Không tự cấp lại 3 giây cho một redirect/retry khi toàn thao tác chỉ có budget 3 giây.

## 11. Quy tắc chọn retry: phân loại lỗi trước, tính an toàn sau

Không phải lỗi nào cũng nên retry, và **retry thành công không tự đồng nghĩa logic nghiệp vụ an toàn**.

| Lỗi/tín hiệu | Có thể retry? | Điều kiện cần xét |
|---|---|---|
| DNS timeout hoặc SERVFAIL tạm thời | Có thể | Resolver/network đã hồi phục? Còn budget? |
| NXDOMAIN do URL sai | Thường không | Sửa hostname/cấu hình |
| Connection refused do service đang khởi động | Có thể, có giới hạn | Health/readiness, backoff |
| Connect timeout tạm thời | Có thể | Retry quota, IP khác, network policy |
| Certificate expired/hostname mismatch | **Không tự retry** | Sửa certificate/trust/host |
| TLS handshake timeout do mạng chập chờn | Có thể sau khi chẩn đoán | Không bỏ kiểm tra chứng chỉ |
| HTTP `400`/`401`/`403`/`404` | Thường không retry body y nguyên | Sửa input/auth/quyền/route |
| HTTP `429` | Theo chính sách | Rate limit, `Retry-After` và deadline |
| HTTP `503` | Có thể | Backoff/jitter, tải server và `Retry-After` |
| HTTP `504` | Có thể với GET/operation idempotent | Backend có thể vẫn xử lý |
| POST đã gửi, response mất | **Không retry mù** | Idempotency, tra cứu trạng thái |

### Retry phải giữ một deadline

Một ví dụ:

```text
Tổng budget: 3000 ms
Attempt 1: DNS thành công, connect timeout sau 1000 ms
Backoff: 200 ms
Còn lại: 1800 ms
Attempt 2: tối đa 1800 ms trước margin, không phải 3000 ms mới
```

Thêm **exponential backoff có jitter**, số lần thử tối đa và tránh nhiều tầng client/gateway/backend retry chồng nhau. Nếu nhận `Retry-After` nhưng thời gian chờ được yêu cầu **vượt phần ngân sách còn lại**, thao tác hiện tại nên kết thúc thay vì đợi vô hạn.

### Nếu lỗi xảy ra sau khi request rời client

Không luôn biết server đã nhận request chưa chỉ từ exception. Kể cả khi client thấy kết nối bị đóng trước response, các byte của request có thể đã tới server hoặc được proxy gửi tiếp. Chỉ retry POST có tác dụng phụ khi API có cơ chế idempotency hoặc cách xác minh trạng thái phù hợp.

## 12. Java HttpClient: lỗi trước response là exception, lỗi HTTP là status

Với Java 11+, `java.net.http.HttpClient` có hai cấu hình quan trọng:

- `HttpClient.Builder.connectTimeout(Duration)`: giới hạn thiết lập **kết nối mới** theo semantics Java HttpClient.
- `HttpRequest.Builder.timeout(Duration)`: timeout **một request** theo semantics thư viện; nó không tự chia sẻ deadline cho nhiều request/retry của ứng dụng.

Java không có một nhóm setter chuẩn trên `HttpClient.Builder` mang đúng tên `dnsTimeout`, `tlsHandshakeTimeout` và `responseHeaderTimeout` cho tất cả pha. Các lỗi cụ thể có thể được báo thông qua **exception class hoặc cause chain**.

### Ví dụ chạy với JDK 17+

Chương trình dưới đây thực hiện một GET minh họa. Thay URL bằng endpoint bạn có quyền gọi khi chạy thật:

```java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLHandshakeException;

public final class HttpFailureClassifier {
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

            // ĐÃ nhận HTTP response. Kể cả 404/503, send()
            // thường trả HttpResponse thay vì ném IOException.
            int status = response.statusCode();
            String type = response.headers()
                .firstValue("Content-Type").orElse("");

            System.out.println("HTTP status: " + status);
            System.out.println("Content-Type: " + type);
            System.out.println(
                "Body byte count: " + response.body().length
            );

            if (status >= 500) {
                System.err.println(
                    "HTTP server/gateway error response"
                );
            } else if (status >= 400) {
                System.err.println("HTTP client error response");
            } else if (status >= 300) {
                System.out.println("HTTP redirect/other 3xx");
            } else {
                System.out.println("Other HTTP response");
            }

        } catch (UnknownHostException e) {
            System.err.println(
                "Name resolution failure: " + e.getMessage()
            );
        } catch (HttpConnectTimeoutException e) {
            System.err.println(
                "Connection establishment timeout"
            );
        } catch (ConnectException e) {
            System.err.println(
                "TCP connection failure: " + e.getMessage()
            );
        } catch (SSLHandshakeException e) {
            System.err.println(
                "TLS handshake/certificate failure"
            );
        } catch (SSLException e) {
            System.err.println(
                "TLS transport/protocol failure"
            );
        } catch (HttpTimeoutException e) {
            System.err.println(
                "HTTP request timeout: " + e.getMessage()
            );
        } catch (IOException e) {
            System.err.println(
                "Other network/I/O failure: " +
                e.getClass().getSimpleName()
            );
        }
    }
}
```

**Đọc đúng kết quả:**

- `statusCode() == 404` là **HTTP response**; không phải `UnknownHostException`.
- `statusCode() == 504` là **HTTP response do một thành phần HTTP trả**; không phải `HttpTimeoutException` được tự gán thành 504.
- `HttpConnectTimeoutException` là subclass của `HttpTimeoutException`, vì vậy đặt `catch` cụ thể **trước** `catch` timeout tổng quát.
- `SSLHandshakeException` là một loại `SSLException`; đặt nhánh cụ thể trước nhánh tổng quát.
- `UnknownHostException`, `ConnectException` và TLS exceptions có thể xuất hiện trực tiếp **hoặc được bọc trong cause chain** tùy implementation, transport và proxy. Code chỉ minh họa việc phân loại exception bề mặt; ứng dụng production cần log cause chain an toàn.
- `BodyHandlers.ofByteArray()` thu đủ body vào RAM. Chỉ dùng cho response có giới hạn kích thước; với file lớn cần handler streaming và kiểm soát deadline/byte.
- Kết nối đã được tái sử dụng có thể không phải chạy connect mới, nên `connectTimeout` không thể được coi là total request deadline.

### Response lỗi cũng có body

Ví dụ khi status `422` và server trả `application/problem+json`, body `byte[]` là nội dung lỗi có thể parse theo media type đó. **Đừng chỉ đọc JSON khi status là 200**; hãy có chính sách phân tích response lỗi theo loại nội dung thực tế.

Đồng thời, không được giả định mọi 5xx đều là JSON. Nếu CDN trả trang HTML, cần xử lý hoặc log metadata phù hợp thay vì gọi JSON parser rồi che mất status gốc.

## 13. Java: phân loại lỗi theo cause chain và ghi log an toàn

Một số HTTP library có thể bọc lỗi gốc trong `IOException` hoặc exception khác. Khi điều tra, nên giữ **type/cause** thay vì chỉ ghi một chuỗi `Request failed`.

Ví dụ hàm tìm cause trong Java:

```java
public static boolean hasCause(
        Throwable error,
        Class<? extends Throwable> expected) {
    Throwable current = error;
    int depth = 0;

    while (current != null && depth < 20) {
        if (expected.isInstance(current)) {
            return true;
        }
        current = current.getCause();
        depth++;
    }

    return false;
}
```

Cách dùng có thể là:

```java
if (hasCause(error, java.net.UnknownHostException.class)) {
    System.out.println("DNS/name resolution problem");
} else if (hasCause(error,
        javax.net.ssl.SSLHandshakeException.class)) {
    System.out.println("TLS handshake problem");
}
```

Tuy nhiên, **loại exception không phải phép phân loại tuyệt đối cho toàn bộ topology**. Ví dụ `UnknownHostException` trong service có thể là lỗi tìm **proxy**, **origin** hoặc **upstream downstream** tùy nơi gọi. Cần kèm ngữ cảnh **hop, hostname an toàn, port, attempt, phase và trace ID**.

### Log nên có gì?

```text
operation=fetchOrder
method=GET
route=/orders/{id}
attempt=1
hop=orders-client-to-gateway
failure_stage=tls_handshake
failure_kind=certificate_validation_failed
elapsed_ms=162
http_status=none
exception_class=SSLHandshakeException
trace_id=...
```

Đây là **schema log tự định nghĩa**, không phải HTTP headers thực. `http_status=none` cho biết chưa nhận response; tuyệt đối không tự thay bằng `500` khi phân loại telemetry.

Tránh log full URL nếu query chứa token, `Authorization`, cookie, request/response body nhạy cảm, password hoặc private key. Để chẩn đoán kết nối, thường chỉ cần hostname được phép ghi, route template, status, exception type và duration.

## 14. JavaScript Fetch: HTTP 404 **không** làm `fetch` tự reject

Một trong những nhầm lẫn phổ biến nhất:

```javascript
try {
  const response = await fetch("/api/orders/unknown");
  console.log(response.status); // Có thể là 404.
} catch (error) {
  // Không tự chạy chỉ vì HTTP status là 404 hoặc 500.
}
```

Trong môi trường browser thông thường, `fetch()` **resolve thành `Response`** khi nhận HTTP response, kể cả HTTP status 4xx/5xx. Nó reject khi có lỗi network, một số lỗi policy/CORS hoặc bị abort. Vì vậy bắt buộc kiểm tra `response.ok` hay `response.status`:

```javascript
async function getOrder(orderId) {
  const signal = AbortSignal.timeout(3000);

  const response = await fetch(
    "/api/orders/" + encodeURIComponent(orderId),
    {
      headers: { Accept: "application/json" },
      signal
    }
  );

  if (!response.ok) {
    const contentType = response.headers
      .get("content-type") ?? "";

    let message = "HTTP " + response.status;

    if (contentType.toLowerCase()
        .startsWith("application/problem+json")) {
      const problem = await response.json();
      message += ": " + (problem.title ?? "API error");
    }

    // Không parse JSON mù với HTML hoặc body 0 byte.
    throw new Error(message);
  }

  if (response.status === 204) {
    return null; // Chính sách của hàm này cho no-content.
  }

  const type = response.headers
    .get("content-type") ?? "";

  if (!type.toLowerCase().startsWith("application/json")) {
    throw new Error("Unexpected Content-Type: " + type);
  }

  return response.json();
}
```

Hàm trên là **một contract mẫu**: endpoint thành công trả `application/json` hoặc `204`, lỗi có thể trả `application/problem+json`. Với API thật, cần hỗ trợ các media type lỗi khác nếu được công bố và có giới hạn byte khi đọc body.

### Timeout/abort là một lỗi khác HTTP status

`AbortSignal.timeout(3000)` tạo signal tự abort theo khả năng runtime. Khi bị abort, `fetch` có thể ném exception như `TimeoutError` hoặc `AbortError` tùy nguồn abort và môi trường, **không tự sinh HTTP `408` hay `504`**.

Cũng không được kết luận request chưa tới server: thao tác POST có thể đã được xử lý trước khi client hủy.

### Browser không luôn phơi lộ nguyên nhân DNS, TCP và TLS

Trong browser, nhiều lỗi network (bao gồm DNS, connect, TLS, CORS policy) có thể được `fetch` biểu hiện dưới dạng **`TypeError: Failed to fetch`** hoặc exception tương tự mà JavaScript **không được biết chi tiết nguyên nhân** vì chính sách bảo mật/cross-origin.

Để chẩn đoán, xem **DevTools → Network**, console, certificate information, proxy logs và server logs. Không tự suy “`TypeError` = DNS” khi chưa có bằng chứng.

## 15. CORS, mixed content và opaque response: ngoại lệ quan trọng ở browser

Một request cross-origin có thể tới server và server có thể trả HTTP response thật, nhưng **trình duyệt từ chối cho JavaScript đọc response** vì chính sách CORS.

Ví dụ:

```http
GET /api/items HTTP/1.1
Host: api.partner.example.test
Origin: https://shop.example.test
Accept: application/json
```

Server có thể trả một response `200 OK`, nhưng nếu thiếu hoặc sai `Access-Control-Allow-Origin` theo yêu cầu, JavaScript có thể nhận **lỗi CORS/network-style** thay vì đọc được `response.status` hoặc body. Một request phức tạp cũng có thể gặp lỗi ở **CORS preflight OPTIONS** trước request chính.

Điều này khác:

- DNS không phân giải được hostname;
- TCP/TLS connect thất bại;
- API trả `403 Forbidden` và client thực sự đọc được status đó.

**CORS không phải HTTP status code.** Trình duyệt có thể chặn quyền truy cập response ở tầng chính sách bảo mật dù server đã gửi một HTTP response.

### `Response.status === 0` có nghĩa gì?

Trong một số trường hợp như **opaque response** của `fetch` với `mode: "no-cors"` hoặc các dạng response filter khác, API trình duyệt có thể hiển thị `status === 0`. Đây **không phải** HTTP status chuẩn `0` do server gửi.

Không dùng `mode: "no-cors"` để “sửa CORS” khi ứng dụng cần đọc JSON. Opaque response khiến JavaScript không đọc được body/status thật theo cách thông thường.

### Mixed content và redirect

Một trang HTTPS cố gọi tài nguyên HTTP không an toàn có thể bị browser chặn theo chính sách mixed content trước khi có HTTP response mà JavaScript đọc được. Một API cũng có thể redirect tới trang login, host khác hoặc từ HTTPS sang HTTP; cần đọc **URL cuối, redirect chain, CORS policy, status và media type** thay vì đổ lỗi cho DNS.

## 16. `curl`: exit code của công cụ khác HTTP status code

`curl` là cách hữu ích để quan sát HTTP response và lỗi ở các tầng mạng. Nhưng **curl exit code và HTTP status là hai loại dữ liệu khác nhau**.

### Những exit code thường gặp

| `curl` exit code | Ý nghĩa thường gặp | Có HTTP response không? |
|---|---|---|
| **6** | Couldn't resolve host | Thường không; lỗi phân giải host |
| **7** | Failed to connect to host | Thường không; kết nối thất bại |
| **18** | Transferred a partial file | Có thể đã nhận response, body thiếu |
| **22** | HTTP page not retrieved do dùng `--fail`/`--fail-with-body` | **Có** HTTP status 4xx/5xx |
| **28** | Operation timeout | Có thể chưa có response hoặc body chưa hoàn tất |
| **35** | SSL/TLS connect error | Thường lỗi thiết lập TLS |
| **47** | Too many redirects | Có các response 3xx nhưng vượt redirect limit |
| **52** | Empty reply from server | Kết nối kết thúc mà không nhận HTTP response hợp lệ |
| **56** | Failure in receiving network data | Có thể lỗi khi đọc response |
| **60** | SSL peer certificate/authentication failure | Chứng chỉ/trust/hostname validation |

Mã có thể khác tùy nguyên nhân và phiên bản `curl/libcurl`, và proxy còn có thể tạo HTTP error response. **Không coi bảng này là thay thế cho thông báo lỗi thực tế**.

### HTTP 404 không tự làm `curl` exit code 22

Mặc định, `curl` thường coi việc nhận HTTP response `404` là **hoàn thành trao đổi ở tầng HTTP**, nên exit code có thể là **0** nếu transfer không gặp lỗi transport.

```bash
curl -i 'https://api.example.test/orders/unknown'
```

Để biến HTTP 4xx/5xx thành lỗi của command-line và **vẫn giữ body lỗi**, có thể dùng phiên bản `curl` hỗ trợ `--fail-with-body`:

```bash
curl --fail-with-body -i \
  'https://api.example.test/orders/unknown'
```

Khi áp dụng cho 4xx/5xx, `curl` có thể trả exit code **22**, trong khi HTTP status thật vẫn là `404`. Tùy chọn `--fail` cũng xử lý HTTP error status nhưng có hành vi khác về body và có ngoại lệ/giới hạn được tài liệu công cụ nêu; không dùng nó để suy luận server không gửi body.

### In HTTP status, thời gian, exit code tách biệt

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'http=%{http_code} curl_exit=%{exitcode} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/orders/42'
```

`api.example.test` chỉ là địa chỉ minh họa. Để thực hành, thay bằng endpoint test có quyền truy cập. `/dev/null` dành cho Bash/POSIX; trên Windows có thể dùng sink tương đương như `NUL`.

Ý nghĩa:

- `http=200`, `curl_exit=0`: transfer nhận response thành công theo command (cần kiểm tra dữ liệu ứng dụng).
- `http=404`, `curl_exit=0`: **có HTTP 404**, nhưng không bật fail-on-status.
- `http=404`, `curl_exit=22`: bật fail-on-status thích hợp; status vẫn là 404.
- `http=000` và `curl_exit=6`: thường chưa nhận HTTP response vì lỗi DNS.
- `http=000` và `curl_exit=60`: thường chưa nhận HTTP response vì chứng chỉ không hợp lệ.
- `http=200` và `curl_exit=18`: có thể đã nhận status 200 nhưng body bị cắt.

**`000` là cách curl hiển thị khi không có HTTP status phù hợp**, không phải mã HTTP “000”.

### Timing của curl không được cộng thẳng

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` thường là **các mốc tích lũy từ đầu transfer**. Với kết nối HTTPS mới trực tiếp, chênh lệch giữa các mốc có thể ước tính DNS, TCP, TLS và thời gian tới first byte. Với proxy, QUIC, redirect, connection reuse, cần diễn giải theo semantics của công cụ.

## 17. Lệnh chẩn đoán DNS và TLS theo từng lớp

Các lệnh sau chỉ nên chạy với hệ thống mà bạn được phép kiểm tra. Host minh họa có thể không tồn tại; **đừng dùng kết quả của nó để chẩn đoán hệ thống thật**.

### Kiểm tra DNS

Trên môi trường có `nslookup`:

```bash
nslookup api.example.test
```

Trên PowerShell/Windows có thể dùng:

```powershell
Resolve-DnsName api.example.test
```

Nếu công cụ báo không phân giải được, kiểm tra hostname, search domain, VPN, resolver và DNS zone. Nhưng **một lệnh truy vấn DNS thành công chưa chứng minh kết nối TCP/TLS hoặc HTTP endpoint hoạt động**.

### Kiểm tra kết nối tới port

Trên PowerShell:

```powershell
Test-NetConnection api.example.test -Port 443
```

Công cụ có thể kiểm tra việc tới được port TCP trong điều kiện phù hợp; nó **không xác thực chứng chỉ TLS và không gửi GET /orders/42**.

Nếu port mở nhưng API vẫn lỗi, tiếp tục điều tra TLS và HTTP semantics.

### Quan sát TLS certificate và handshake

Với môi trường có OpenSSL, một lệnh chẩn đoán TLS có thể là:

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_return_error </dev/null
```

`-servername` giúp gửi SNI phù hợp cho virtual host. Kết quả cần được đọc cùng trust store, certificate chain, hostname verification và cấu hình ứng dụng đang dùng; **chỉ quan sát một certificate không đảm bảo validation tương đương browser/Java**.

Ví dụ `openssl s_client` không nhất thiết thực hiện toàn bộ kiểm tra hostname theo cùng chính sách ứng dụng nếu không cung cấp tùy chọn xác minh tương ứng. Khi dùng OpenSSL có hỗ trợ, có thể bổ sung `-verify_hostname api.example.test` để kiểm tra hostname. Không bỏ xác minh certificate để kết luận endpoint đáng tin.

### So sánh HTTP response

```bash
curl --verbose --include \
  --max-time 5 \
  'https://api.example.test/orders/42'
```

Đọc:

- Đã resolve host chưa?
- Kết nối tới IP/port nào? Có proxy không?
- TLS handshake/certificate có thành công không?
- Có nhận HTTP status line/headers không?
- Response do origin hay gateway tạo? Có redirect không?
- `Content-Type` và body thực tế có đúng hợp đồng không?

`curl --verbose` có thể lộ URL chứa token, header nhạy cảm hoặc thông tin nội bộ. **Không chia sẻ nguyên trace chưa lọc** trong kênh công khai.

## 18. HTTP redirect, cache và content negotiation tạo những nhầm lẫn khác

### Redirect sang trang đăng nhập

Một client gọi `GET /api/me` với `Accept: application/json` nhưng bị chuyển hướng:

```http
HTTP/1.1 302 Found
Location: /login
```

Nếu client tự theo redirect, response cuối có thể là:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Login</body></html>
```

Client gọi `response.json()` và gặp `SyntaxError`. Đây không nhất thiết là DNS/TLS error; nguyên nhân có thể là **redirect + auth/session**. Cần xem toàn chuỗi status `3xx`, `Location`, URL cuối và `Content-Type` cuối.

### `304 Not Modified` không phải lỗi mạng

Client gửi conditional GET:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v5"
```

Server/cache có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "v5"
```

`304` không có response body mới. Client/cache sử dụng representation đã lưu khi các điều kiện HTTP caching phù hợp. **Không parse body trống của `304` như JSON và gọi đó là connection error.**

### `Content-Type` và `Content-Encoding`

Một response lỗi có thể là:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html
Content-Encoding: gzip

[byte gzip của HTML]
```

Nếu HTTP client chưa tự giải `gzip`, đọc byte nén như JSON sẽ tạo lỗi khác, nhưng không phải TLS error. Cần phân biệt **HTTP status**, **media type**, **content coding** và **body decoding**.

### Thay đổi variant theo `Accept`/`Accept-Encoding`

Cache có thể lựa chọn response theo `Vary: Accept` hoặc `Vary: Accept-Encoding`. Nếu cache nhận sai variant, client có thể nhận HTML thay JSON hoặc content coding không hỗ trợ. Đây là lỗi **representation/cache/negotiation**, không mặc định là DNS hoặc kết nối.

## 19. Quan sát từ đầu tới cuối: dùng trace để xác định hop lỗi

Một request qua nhiều hop có thể tạo những thông tin trái ngược nếu mỗi nơi chỉ nhìn thấy một phần.

Ví dụ:

```text
browser:
  request GET /orders/42
  connected to gateway
  HTTP 504 after 2.2s

gateway:
  incoming request id=req-123
  upstream=orders-service
  upstream_connect=40ms
  upstream_tls=60ms
  upstream_header_wait=2000ms
  upstream_status=none
  error=upstream_response_timeout

orders-service:
  request id=req-123
  handler started
  database query still running
```

Ở ví dụ này, browser **nhận HTTP 504 thật**, nhưng DNS/TCP/TLS từ browser tới gateway **không hỏng**. Gateway có thể đã kết nối được Orders rồi timeout **khi chờ response**; DB có thể chưa dừng.

### Các trường telemetry nên giữ

| Field | Mục đích |
|---|---|
| `trace_id`, `request_id` | Ghép log qua nhiều hop |
| `operation`, route template, method | Xác định thao tác mà không lộ URL nhạy cảm |
| `hop`, upstream target theo policy | Xác định vị trí lỗi |
| `failure_stage` | DNS, connect, tls, request_write, response_headers, response_body, parse |
| `failure_kind` | NXDOMAIN, refused, timeout, certificate, reset, HTTP status |
| `http_status` hoặc `none` | Phân biệt response thật với local error |
| `attempt`, `redirect_count` | Biết retry/redirect đã xảy ra |
| `elapsed_ms`, `remaining_ms` | So sánh thời gian với deadline |
| `bytes_sent`, `bytes_received` | Xác định body đã truyền một phần chưa |
| `http_version`, `content_type` | Diễn giải framing/representation |

**Không cộng duration của các span lồng nhau** như client total + gateway handler + DB query để tính latency: chúng có thể nằm trong nhau. Dùng timeline/waterfall để xác định đường găng và giai đoạn bị chậm.

### Khi lỗi chỉ xảy ra trên một số máy

So sánh:

- DNS resolver/VPN/split DNS và IPv4/IPv6.
- Trusted CA store, certificate expiry và đồng hồ hệ thống.
- Proxy cấu hình theo máy, firewall và network policy.
- HTTP version/TLS version/ALPN.
- Connection reuse/cache, load balancer endpoint được chọn.
- Client library version và behavior redirect/cookie/CORS.

Không “sửa” bằng cách tắt TLS verification hoặc mở firewall rộng hơn nếu chưa biết đúng nguyên nhân.

## 20. Các tình huống phân tích theo nguyên nhân gốc

### Tình huống A: “Không tìm thấy đơn hàng” nhưng thực ra không tìm thấy host

**Log client:** `UnknownHostException` hoặc `curl exit 6`. Không có HTTP status.

**Kết luận:** Không phải `404 Not Found` của API. Kiểm tra hostname, resolver, VPN, DNS zone và môi trường. Đừng sửa route `/orders/42` khi hostname chưa phân giải.

### Tình huống B: port bị từ chối sau khi DNS trả lời

**Log:** `ConnectException: Connection refused` hoặc `curl exit 7`.

**Kết luận:** Lỗi kết nối tới IP/port, có thể do service chưa listen, port sai, readiness hoặc firewall. Kiểm tra target và load balancer. Không sửa JSON request chỉ vì client chưa nhận được response.

### Tình huống C: TLS certificate hết hạn

**Log:** `SSLHandshakeException`, `curl exit 60` hoặc thông báo chứng chỉ.

**Kết luận:** Cần sửa certificate/trust chain/hostname/clock. **Không thêm retry vô hạn** hoặc bỏ kiểm tra TLS.

### Tình huống D: Gateway trả `504`

**Log browser:** nhận response status `504` với HTML hoặc problem JSON.

**Log gateway:** upstream header timeout.

**Kết luận:** Browser đã nói HTTP được với gateway. Điều tra **upstream hop** (connect/TLS/queue/backend), không mặc định DNS browser hỏng.

### Tình huống E: `GET` trả `200` nhưng body bị cắt

**Log:** status 200, `Content-Length: 5000`, chỉ nhận 900 byte rồi EOF.

**Kết luận:** Lỗi completeness/transport sau khi nhận response, không phải `200` thành công đầy đủ. Cần kiểm tra proxy streaming, reset, framing và download; retry chỉ theo hợp đồng và giới hạn.

### Tình huống F: Browser nói `TypeError: Failed to fetch`, curl lại thấy `200`

**Khả năng:** CORS policy, preflight, mixed content, redirect credentials, khác môi trường proxy hoặc certificate store.

**Kết luận:** Không đủ bằng chứng để quy kết DNS. Kiểm tra DevTools Network/Console, `Origin`, CORS response headers, URL cuối và chính sách bảo mật browser.

### Tình huống G: HTTP `429` nhưng client tiếp tục gửi quá nhanh

**Log:** status 429, có thể có `Retry-After`.

**Kết luận:** Đây là response HTTP rate limit, không phải kết nối không hoạt động. Giảm tốc độ, tôn trọng rate limit/backoff, không retry tức thì nhiều tầng.

### Tình huống H: `POST` timeout nhưng đơn đã tồn tại

**Log client:** read timeout. **Log server:** transaction committed.

**Kết luận:** Kết quả không chắc chắn ở phía client. Dùng idempotency key được server hỗ trợ hoặc tra cứu order/payment, không tạo bản ghi thứ hai theo phản xạ.

## 21. Bộ test phân biệt các nhóm lỗi

Để học theo cách có thể quan sát được, dùng **môi trường test hoặc mock server** mà bạn kiểm soát. Không cố tình tạo sự cố DNS, ngắt mạng hoặc mở tải lớn lên hệ thống production khi chưa được phép.

| Ca kiểm thử | Kịch bản dựng lên | Bằng chứng cần quan sát |
|---|---|---|
| **DNS NXDOMAIN** | Hostname không tồn tại trong zone test | Resolver error, không có HTTP status từ origin |
| **DNS timeout** | Resolver test bị chậm | Lookup/overall timeout, elapsed rõ |
| **TCP refused** | IP test có port chưa listen | Connect failure, không có HTTP response |
| **TCP dropped** | Network sandbox drop packet | Connect timeout theo cấu hình |
| **TLS certificate mismatch** | Test TLS cert không khớp host | Certificate validation error |
| **TLS handshake stall** | Test endpoint không hoàn tất handshake | Handshake/connection timeout |
| **HTTP 404** | Route hợp lệ không có tài nguyên | Có status 404 và response headers |
| **HTTP 401/403** | Không có/không đủ quyền | Phân biệt auth failure với TLS error |
| **HTTP 429** | Rate limit mock | Status 429, `Retry-After` nếu có |
| **HTTP 502/504 từ gateway** | Proxy nhận upstream lỗi/chậm | HTTP status từ proxy; gateway error log |
| **HTTP 200 body truncated** | Ngắt stream sau headers và một phần body | Status đã có, body incomplete |
| **HTTP 304** | Conditional cache hit | Không có response body mới |
| **Redirect to HTML login** | `302` tới `/login` | JSON parser error do body HTML |
| **CORS preflight denied** | Test cross-origin không cho phép | Fetch không đọc được response dù network có thể trao đổi |
| **POST commit then response lost** | Server commit rồi ngắt response | Ambiguous outcome, idempotency |
| **Connection reuse HTTP/2** | Nhiều request chung connection | Không có DNS/TCP/TLS riêng mỗi request |

### Trình tự làm bài thực hành

1. Ghi **URL, scheme, host, port, method**, môi trường và proxy đang sử dụng.
2. Chạy request bằng `curl` để tách **exit code** khỏi **HTTP status**; lưu output đã loại bí mật.
3. Quan sát **DNS**, **transport connect**, **TLS** rồi mới tới status/headers.
4. Với browser, đối chiếu DevTools, console và CORS policy.
5. Nếu có gateway, ghép log bằng request/trace ID và xác định hop lỗi.
6. Kiểm tra byte body hoàn chỉnh, media type và parser trước khi kết luận kết quả nghiệp vụ.
7. So sánh retry/backoff/deadline, không cho một attempt mới thời gian vô hạn.
8. Ghi kết luận dựa trên **bằng chứng tại đúng tầng**, không chỉ thông báo lỗi chung.

## 22. Những sai lầm cần tránh

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| “DNS không thấy host” = HTTP 404 | DNS và HTTP là hai giao thức/tầng khác nhau | Kiểm tra DNS error/HTTP response riêng |
| “Connect refused” = HTTP 403 | TCP connect không phải HTTP authorization | Kiểm tra port/listener/firewall |
| “TLS error” = chắc chắn timeout | Chứng chỉ/hostname/protocol có thể sai | Đọc TLS exception và chain |
| Dùng `curl exit 22` như HTTP status 22 | Exit code công cụ khác HTTP status | Log `http_code` và `exitcode` riêng |
| Kết luận `curl exit 0` nghĩa API trả `200` | HTTP 404 có thể exit 0 mặc định | Kiểm tra `http_code` |
| Mọi exception đều map thành HTTP 504 | Có thể chưa hề có HTTP response | Giữ stage, exception, status=none |
| Browser TypeError chắc là DNS | Có thể CORS/mixed content/TLS/network | DevTools, CORS và policy |
| Tắt certificate verification để vượt lỗi | Mất TLS authentication | Sửa cert/host/trust |
| Thấy `504` thì chỉ tăng browser timeout | Gateway đã hết hạn upstream | Điều tra gateway/upstream |
| Thấy `200` thì coi JSON đã đủ | Response có thể bị cắt | Kiểm tra body completeness |
| Retry mọi POST sau reset/timeout | Server có thể đã commit | Idempotency/tra cứu trạng thái |
| Parse HTML lỗi gateway như JSON | Media type sai assumption | Đọc Content-Type thực tế |
| Coi `304` không body là network failure | `304` có semantics cache riêng | Dùng representation cache hợp lệ |
| Reset deadline mỗi retry/redirect | Vượt SLO, tăng tải | Dùng một deadline chung |
| Cộng mốc timing tích lũy | Đếm trùng thời gian | Dùng chênh lệch đúng và waterfall |

## 23. Bài tập tự kiểm tra

**Câu 1.** Browser gọi `https://api.example.test/orders` và DNS trả NXDOMAIN. Có thể nói server HTTP trả `404` không?

**Đáp án:** Không. NXDOMAIN là kết quả DNS. Chưa có HTTP response từ origin; `404` chỉ xuất hiện nếu có HTTP server trả status đó.

**Câu 2.** DNS lookup thành công, nhưng port 443 trả “Connection refused”. Lỗi ở tầng nào?

**Đáp án:** Tầng thiết lập kết nối transport, không phải lỗi TLS hay HTTP `403`.

**Câu 3.** TCP connect thành công nhưng certificate hostname mismatch. Có nên tăng timeout từ 3 lên 30 giây?

**Đáp án:** Không. Đây là lỗi xác minh TLS; phải sửa URL/hostname, certificate hoặc cấu hình SNI/trust.

**Câu 4.** Java `HttpClient.send()` nhận HTTP response `503`. Có bắt buộc ném `HttpTimeoutException` không?

**Đáp án:** Không. HTTP `503` là status trong `HttpResponse` nếu response được nhận hợp lệ; không tự là local timeout exception.

**Câu 5.** `curl` trả `exitcode=6` và `http_code=000`. Điều đó có nghĩa API trả HTTP 000 không?

**Đáp án:** Không. Curl không có HTTP status phù hợp do lỗi phân giải host; `000` không phải status code HTTP.

**Câu 6.** `curl` nhận status `404` và exit code 0 khi không bật `--fail`. Có mâu thuẫn không?

**Đáp án:** Không. Curl có thể hoàn thành trao đổi HTTP thành công về vận chuyển nhưng ứng dụng nhận response lỗi `404`.

**Câu 7.** Client nhận `504 Gateway Timeout`. Điều này có chứng minh DNS giữa client và gateway hỏng không?

**Đáp án:** Không. Client đã nhận HTTP response từ gateway. Có thể upstream phía gateway bị timeout.

**Câu 8.** Server trả `200 OK` rồi response body bị reset giữa chừng. Có dùng JSON nửa chừng không?

**Đáp án:** Không. Phải kiểm tra framing và completeness. Dữ liệu body chưa đủ không thể coi là response ứng dụng hoàn chỉnh.

**Câu 9.** Khi browser `fetch()` gặp HTTP `404`, promise có luôn reject không?

**Đáp án:** Không. Fetch thường resolve `Response` với `status=404` và `ok=false`; phải kiểm tra status riêng.

**Câu 10.** Browser báo `TypeError: Failed to fetch`, nhưng cùng URL `curl` nhận `200`. Có đủ bằng chứng để kết luận DNS browser bị lỗi không?

**Đáp án:** Không. Có thể do CORS, preflight, mixed content, browser policy, proxy hoặc certificate; cần DevTools.

**Câu 11.** Lỗi TLS giữa gateway và Orders service có thể khiến browser nhận `502` không?

**Đáp án:** Có thể. Gateway có kết nối HTTP hợp lệ với browser nhưng không lập được TLS tới upstream, nên có thể tự tạo lỗi HTTP theo chính sách.

**Câu 12.** `408` và `504` khác nhau thế nào?

**Đáp án:** `408` thường liên quan server chưa nhận request hoàn chỉnh kịp thời; `504` liên quan gateway/proxy không nhận được upstream response cần thiết đúng hạn.

**Câu 13.** Sau timeout `POST /payments`, có thể chắc chắn server chưa trừ tiền không?

**Đáp án:** Không. Transaction có thể đã commit. Cần idempotency hoặc đối soát trạng thái.

**Câu 14.** `Accept: application/json` có bảo đảm response lỗi từ CDN là JSON không?

**Đáp án:** Không. CDN/proxy có thể trả HTML hoặc body khác; phải đọc `Content-Type` của response thực tế.

**Câu 15.** `304 Not Modified` không có body mới. Đây có tự là lỗi kết nối không?

**Đáp án:** Không. `304` phục vụ conditional request và cache validation; client/cache dùng representation đã lưu theo quy tắc HTTP.

**Câu 16.** Một ứng dụng gặp timeout rồi retry 3 lần, mỗi lần cấp lại full budget 3 giây. Có giữ overall deadline 3 giây không?

**Đáp án:** Không. Mỗi attempt/backoff tiêu hao thời gian, phải chia một deadline chung và chỉ retry khi còn ngân sách.

## Ghi nhớ

- **DNS error**: không tìm/không phân giải được hostname. **Transport error**: không kết nối được hoặc kết nối bị hỏng. **TLS error**: không thiết lập được kênh HTTPS an toàn/xác thực đúng. **HTTP error response**: đã có một thành phần HTTP trả status/headers.
- **HTTP `404` không phải DNS NXDOMAIN; `403` không phải TCP connection refused; `504` không phải local client timeout.** Luôn hỏi **đã nhận HTTP response thật chưa?**
- Một lỗi **upstream** có thể được proxy/CDN biến thành HTTP `502`/`503`/`504` ở chiều client. Cần xác định **hop** bằng trace và log, không chỉ status ngoài.
- **Java HttpClient** phân biệt exception mạng và `HttpResponse.statusCode()`; **browser Fetch** thường resolve cả response 4xx/5xx; **curl exit code** khác `http_code`.
- HTTP status nhận được **không bảo đảm response body hoàn chỉnh**; xử lý framing, content coding, redirect/cache và lỗi parser theo đúng tầng.
- **Đừng tắt TLS verification hoặc retry POST mù quáng.** Cân nhắc idempotency, deadline tổng, backoff/jitter và outcome không chắc chắn.
- Chẩn đoán theo thứ tự: **URL → DNS → transport → TLS → HTTP status/headers → body/parse → nghiệp vụ**, dùng bằng chứng ở từng hop.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: status codes, 408/502/503/504, idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 17 — SSLHandshakeException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
