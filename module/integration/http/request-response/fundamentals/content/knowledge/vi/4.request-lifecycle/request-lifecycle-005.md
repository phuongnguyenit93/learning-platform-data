# Tạo thông điệp, gửi dữ liệu và chờ phản hồi

Trong **hành trình yêu cầu** (request lifecycle), việc phân giải DNS, mở TCP hoặc QUIC và hoàn tất TLS mới chỉ chuẩn bị **đường giao tiếp**. Client còn phải tạo **HTTP request hợp lệ** từ URL, method, headers và body; gửi dữ liệu theo đúng HTTP version; sau đó chờ, nhận và xử lý HTTP response.

Bài này nằm trong chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trọng tâm là quá trình **tạo thông điệp → gửi dữ liệu → chờ phản hồi** trên giao tiếp client–server, kết nối các khái niệm URL, method, status code, headers, body, giao thức, cache, redirect, content negotiation và lỗi truyền tải.

Sau bài học, bạn sẽ có thể:

- Tạo request đúng từ URL và nhu cầu nghiệp vụ, phân biệt `Host`, `:authority`, `Accept`, `Content-Type` và request body.
- Giải thích khác biệt giữa **HTTP/1.1 text framing** và **HTTP/2/3 HEADERS/DATA frames**.
- Phân biệt “client đã ghi dữ liệu”, “server đã nhận”, “đã có status/headers” và “đã đọc hết response body”.
- Chẩn đoán **timeout, buffering, backpressure, informational response, redirect, cache và retry/idempotency** theo từng giai đoạn.
- Thực hành đọc dấu vết bằng `curl` và `java.net.http.HttpClient`.

## 1. Bức tranh chung của hành trình

Giả sử ứng dụng cần tạo đơn hàng:

```text
POST https://api.example.com/v1/orders?source=web
Body: {"sku":"A-17","quantity":2}
```

Client không gửi nguyên chuỗi trên theo một định dạng giống nhau ở mọi HTTP version. Nó tạo các thành phần logic rồi chuyển cho giao thức phù hợp.

```mermaid
flowchart TD
    A["Ứng dụng: URL, method, dữ liệu"] --> B["Chuẩn hóa URL, headers, body"]
    B --> C{"Có cached response hợp lệ không?"}
    C -- "Có" --> X["Trả kết quả từ cache theo chính sách"]
    C -- "Không" --> D["Lấy connection hiện có hoặc mở mới"]
    D --> E["Encode request theo HTTP/1.1, HTTP/2 hoặc HTTP/3"]
    E --> F["Gửi headers và body qua transport"]
    F --> G{"Lỗi gửi hoặc hết thời gian chờ?"}
    G -- "Có" --> Y["Báo lỗi, đánh giá nguy cơ request đã được xử lý"]
    G -- "Không" --> H["Nhận 1xx nếu có và response cuối"]
    H --> I["Đọc response body đến điểm kết thúc"]
    I --> J["Diễn giải status, headers, body và chính sách ứng dụng"]
```

Sơ đồ là mô hình phổ biến, **không phải trình tự cứng nhắc**. Server có thể xử lý request và gửi response **khi client chưa upload xong**; HTTP/2/3 multiplex nhiều stream trên một connection; browser cũng có thể trả tài nguyên từ cache hoặc service worker mà không phát sinh request mạng.

**Client gọi `send()` thành công không đồng nghĩa server đã đọc hoặc xử lý request.** Ngược lại, client timeout khi chờ response **không chứng minh** server chưa thực hiện thao tác. Hai điều này đặc biệt quan trọng với POST tạo đơn hàng hoặc thanh toán.

## 2. Phân tích URL thành request target

Ví dụ:

```text
https://api.example.com:8443/v1/orders?source=web#summary
scheme  hostname         port path        query      fragment
```

| Thành phần | Vai trò |
| --- | --- |
| `https` | Yêu cầu đường giao tiếp bảo vệ bằng TLS, trên TCP hoặc QUIC khi phù hợp. |
| `api.example.com` | Tên origin logic, tham gia xác thực chứng chỉ và authority HTTP. |
| `8443` | Cổng được chỉ rõ của origin, khác cổng mặc định HTTPS 443. |
| `/v1/orders` | Path tài nguyên ở HTTP. |
| `source=web` | Query string của request target. |
| `summary` | Fragment thuộc client; **không được gửi trong HTTP request**. |

Với một kết nối HTTP/1.1 trực tiếp đến origin, request-line dùng **origin-form**:

```http
POST /v1/orders?source=web HTTP/1.1
Host: api.example.com:8443
```

Với HTTP/2 và HTTP/3, client dùng **pseudo-headers**, không có request-line trên wire:

```text
:method: POST
:scheme: https
:authority: api.example.com:8443
:path: /v1/orders?source=web
```

Khi client nói chuyện với forward proxy HTTP/1.1, request-target có thể là **absolute-form** (chứa cả URI), còn `CONNECT` dùng hình thức đích phù hợp của tunnel. Vì vậy đừng giả định request-line HTTP/1.1 luôn có duy nhất path.

### 2.1. Encode path/query đúng cách

Giá trị query động phải được **percent-encode theo ngữ cảnh**. Ví dụ chuỗi tìm kiếm `áo xanh & trắng` có thể thành:

```text
?q=%C3%A1o%20xanh%20%26%20tr%E1%BA%AFng
```

Không tự nối các giá trị chưa encode chứa `&`, `#` hoặc `?` vào URL, vì chúng có thể thay đổi cấu trúc target. Với dữ liệu `application/x-www-form-urlencoded`, dấu cách có thể dùng `+` theo quy tắc riêng. Nên dùng URI builder/encoder đúng phần cần mã hóa, **không percent-encode toàn bộ URL như một giá trị đơn lẻ**.

## 3. Chọn method theo ngữ nghĩa HTTP

| Method | Ý định thông thường | Đặc tính cần lưu ý khi gửi/retry |
| --- | --- | --- |
| `GET` | Lấy representation. | Safe, idempotent; thường không gửi request body. |
| `HEAD` | Lấy metadata như GET nhưng không nhận message body. | Safe và idempotent. |
| `POST` | Đưa dữ liệu để server xử lý theo tài nguyên. | Có thể thay đổi trạng thái; **không mặc định idempotent**. |
| `PUT` | Tạo/thay thế trạng thái tại tài nguyên đích. | Idempotent về hiệu ứng dự định. |
| `PATCH` | Áp dụng cập nhật một phần. | Không mặc định idempotent. |
| `DELETE` | Xóa liên kết/tài nguyên theo ngữ nghĩa. | Idempotent về hiệu ứng dự định; các response có thể khác nhau. |
| `OPTIONS` | Hỏi tùy chọn giao tiếp. | Thường xuất hiện trong CORS preflight. |

“Safe” nghĩa là client không yêu cầu thay đổi trạng thái có ý nghĩa của tài nguyên; server vẫn có thể ghi log/metrics. “Idempotent” nghĩa là lặp cùng request có **hiệu ứng dự định** giống một lần, **không có nghĩa response/status lần nào cũng giống nhau**. Với POST, nếu API hỗ trợ **idempotency key**, client có thể dùng cơ chế đó để retry an toàn hơn; bản thân một header tùy ý không làm server trở nên idempotent.

## 4. Tạo HTTP headers

Headers mô tả representation, danh tính origin, xác thực và các điều kiện trao đổi. Chúng phải khớp body thực tế.

| Header/trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Host` / `:authority` | `api.example.com` | Định danh HTTP authority; `Host` cho HTTP/1.1, `:authority` cho h2/h3. |
| `Accept` | `application/json` | Media type response mà client muốn nhận. |
| `Accept-Language` | `vi` | Ngôn ngữ ưu tiên của response. |
| `Accept-Encoding` | `gzip, br` | Content coding mà client chấp nhận giải mã. |
| `Content-Type` | `application/json` | Kiểu dữ liệu **request body** đang gửi. |
| `Content-Encoding` | `gzip` | Request representation được mã hóa/nén bằng content coding nào. |
| `Authorization` | `Bearer …` | Thông tin xác thực; không ghi ra log công khai. |
| `Cookie` | `session=…` | Trạng thái phiên theo chính sách cookie. |
| `If-None-Match` | `"v42"` | Điều kiện validate cache. |
| `If-Match` | `"v42"` | Tiền điều kiện thường dùng để cập nhật có kiểm soát. |
| `Idempotency-Key` | `order-req-001` | Quy ước hỗ trợ retry khi **API/server có triển khai cơ chế này**. |

**`Accept` khác `Content-Type`:** `Accept` nói về **response mong muốn**, `Content-Type` nói về **request content**. Server có thể trả `406 Not Acceptable` khi không chọn được response representation chấp nhận được, hoặc `415 Unsupported Media Type` khi không hỗ trợ media type/content coding của request.

**Quy tắc theo giao thức:**

- HTTP/1.1 dùng request-line, header fields dạng văn bản và quy tắc framing; `Host` phải đúng theo đích.
- HTTP/2/3 dùng pseudo-headers và binary framing. Tên field trên wire được dùng dạng lowercase; một HTTP/1.1 request không thể chép nguyên byte sang h2/h3.
- Các header **hop-by-hop** như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` không được gửi nguyên kiểu HTTP/1.1 trên HTTP/2/3; có quy tắc đặc biệt và ngoại lệ hạn chế như `TE: trailers` trong HTTP/2.
- `Content-Length` là **độ dài body tính theo byte** nếu được khai báo; các thư viện HTTP thường quản lý nó và những trường transport khác.

`Authorization`, `Cookie`, API key, thông tin khách hàng trong URL/query hoặc body đều có thể nhạy cảm. Khi chia sẻ log request, cần loại bỏ thông tin này.

## 5. Chuẩn bị body, encoding và message framing

Request body có thể là JSON, form, file, multipart hoặc dữ liệu streaming. Một GET thông thường không có body; POST/PUT/PATCH thường mang dữ liệu theo hợp đồng API.

Giả sử body JSON:

```json
{"sku":"A-17","quantity":2}
```

Khi mã hóa UTF-8, JSON ASCII này dài **27 byte**. Với chuỗi có tiếng Việt, số ký tự và số byte UTF-8 có thể khác nhau: **`Content-Length` tính bằng byte sau khi encode, không phải `String.length()` của Java**. Hãy để HTTP client quản lý framing hoặc tính độ dài từ byte thật.

| Trường/cơ chế | Vai trò |
| --- | --- |
| `Content-Type: application/json` | Body là JSON representation. |
| `Content-Type: text/plain; charset=utf-8` | Body là text với charset phù hợp. |
| `Content-Encoding: gzip` | Representation đã được nén bằng gzip (content coding). |
| `Transfer-Encoding: chunked` | **HTTP/1.1 framing** cho message body chưa biết trước độ dài; không phải nén. |
| `Content-Length: 27` | Số byte content body khi được xác định hợp lệ. |

**`Content-Encoding` khác `Transfer-Encoding`:** cái đầu biến đổi representation, cái sau là cách đóng khung message trong HTTP/1.1. HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked` như HTTP/1.1 dù vẫn có thể có content được nén bằng gzip/br.

### 5.1. HTTP/1.1: body có độ dài xác định

Một HTTP/1.1 request mẫu qua kết nối trực tiếp:

```http
POST /v1/orders?source=web HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 27

{"sku":"A-17","quantity":2}
```

Trong thông điệp thực, header lines kết thúc bởi **CRLF**, có một dòng trống giữa headers và body. `Content-Length: 27` chỉ **27 byte JSON**, không bao gồm các byte phân cách headers. TCP là luồng byte, nên không được suy một lần `send()` là một HTTP message hoặc một TCP segment.

Khi body chưa biết độ dài từ đầu, client HTTP/1.1 có thể dùng **chunked framing** nếu phù hợp:

```http
POST /upload HTTP/1.1
Host: api.example.com
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
6
 world
0

```

Ví dụ hiển thị các dòng theo cách dễ đọc; chunked framing thực tế yêu cầu CRLF đúng cú pháp. `5` và `6` là độ dài chunk **theo hexadecimal**, tính bằng byte; `0` kết thúc chuỗi chunks. Nếu có trailers, chúng xuất hiện sau zero-size chunk theo cấu trúc giao thức.

**Không tạo `Content-Length` và `Transfer-Encoding` mâu thuẫn.** Một message thiếu ranh giới nhất quán có thể gây lỗi đọc, giữ nhầm byte cho request kế tiếp hoặc lỗi bảo mật như request smuggling qua proxy.

### 5.2. HTTP/2 và HTTP/3: HEADERS/DATA frames

Request POST tương đương về mặt logic:

```text
:method: POST
:scheme: https
:authority: api.example.com
:path: /v1/orders?source=web
content-type: application/json
accept: application/json

DATA: {"sku":"A-17","quantity":2}
END_OF_REQUEST_STREAM
```

Đây **không phải raw bytes** gửi trên wire. HTTP/2 dùng **HPACK** để nén headers, `HEADERS`/`DATA` frames trên stream, kết thúc bằng `END_STREAM` khi phù hợp. HTTP/3 dùng **QPACK** và các HTTP/3 frames trên QUIC request stream; kết thúc phần request bằng **QUIC stream FIN**. Body vẫn là byte JSON logic tương ứng, nhưng framing, bảo mật và transport khác nhau.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Request start | Request-line và header text | Pseudo-headers trong binary frames | Pseudo-headers trong HTTP/3 frames |
| Header compression | Không có cơ chế nén header HTTP/1.1 mặc định | HPACK | QPACK |
| Body framing | `Content-Length`, chunked hoặc cách framing hợp lệ khác | `DATA` frames + `END_STREAM` | `DATA` frames + QUIC FIN |
| Đồng thời trên một connection | Thông thường tuần tự, pipelining ít dùng | Multiplex nhiều HTTP/2 streams | Multiplex nhiều QUIC streams |
| Transport của kết nối | TCP | TCP | QUIC/UDP |
| Method và status semantics | Giống nhau | Giống nhau | Giống nhau |

Body của `GET` không có ngữ nghĩa chung được chuẩn HTTP định nghĩa. Đừng gắn body vào GET chỉ vì thư viện cho phép: nhiều server/proxy bỏ qua hoặc từ chối. Với `DELETE` cũng không có ngữ nghĩa chung cho request content; chỉ dùng khi hợp đồng API và các thành phần trung gian đã được thiết kế để hỗ trợ.

## 6. “Gửi dữ liệu” là một quá trình, không phải một sự kiện duy nhất

Hãy phân biệt ba mốc:

1. **Ứng dụng tạo/ghi request:** dữ liệu có thể chỉ được giao cho buffer của HTTP client.
2. **Transport gửi dữ liệu:** byte có thể bị tách thành TCP segments/TLS records, hoặc QUIC packets trên UDP; có thể phải chờ cơ chế flow/congestion control.
3. **Server nhận và xử lý:** proxy, gateway, server socket và application handler có thể buffer/đọc các phần vào những thời điểm khác nhau.

Một lần gọi hàm ghi thành công chỉ nói rằng client chấp nhận dữ liệu theo API của nó, **không bảo đảm server đã xử lý request**. Ngược lại, khi response không đến đúng hạn, server có thể đã hoàn tất thao tác và chỉ bị mất response trên đường về.

### 6.1. Buffering, streaming, flow control và backpressure

Client có thể buffer toàn bộ body trong RAM rồi gửi, hoặc **stream** từ file/producer từng phần. Streaming thường hữu ích cho file lớn, nhưng cần tôn trọng tốc độ truyền:

- **TCP:** send buffer, receiver window và congestion control có thể làm phía gửi chờ.
- **HTTP/2:** flow control ở mức stream và connection; còn chịu hành vi của TCP phía dưới.
- **HTTP/3:** QUIC stream/connection flow control, congestion control và tình trạng đường UDP.
- **Proxy/server:** có thể buffer request, kiểm tra trước khi chuyển tiếp, giới hạn body hoặc từ chối sớm bằng `413 Content Too Large`.

**Backpressure** nghĩa là bên tạo dữ liệu cần giảm tốc hoặc chờ khi bên truyền/nhận không theo kịp. Không đọc file vài GB và dồn vào hàng đợi vô hạn khi network/receiver đang chậm. Một request upload có thể gửi body đồng thời với việc server chuẩn bị response; không luôn có ranh giới “upload xong thì server mới bắt đầu xử lý”.

### 6.2. Server có thể trả response sớm

Server có thể thấy headers và quyết định từ chối trước khi nhận toàn bộ body, chẳng hạn:

- `401 Unauthorized` vì thiếu/không hợp lệ thông tin xác thực.
- `413 Content Too Large` khi kích thước body vượt giới hạn.
- `417 Expectation Failed` với một kỳ vọng request không được đáp ứng.

Client cần xử lý khả năng **response xuất hiện khi body còn đang gửi**. Hủy một request stream không nhất thiết đóng toàn bộ HTTP/2/3 connection. Không tiếp tục upload vô hạn chỉ vì producer bên ứng dụng vẫn tạo dữ liệu.

### 6.3. `Expect: 100-continue` (HTTP/1.1)

Để tránh gửi ngay body lớn, HTTP/1.1 client có thể gửi headers:

```http
POST /upload HTTP/1.1
Host: api.example.com
Content-Type: application/octet-stream
Content-Length: 10485760
Expect: 100-continue

```

Sau đó server có thể gửi `100 Continue` để client tiếp tục upload, hoặc một response cuối để từ chối sớm:

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as HTTP/1.1 server
    C->>S: Headers + Expect: 100-continue
    alt Server cho phép tiếp tục
        S-->>C: HTTP/1.1 100 Continue
        C->>S: Upload body
        S-->>C: HTTP/1.1 201 Created
    else Server từ chối sớm
        S-->>C: HTTP/1.1 401 / 413 (final response)
        Note left of C: Có thể không gửi hết body
    end
```

**`100 Continue` là informational (1xx), không phải kết quả cuối.** Client có thể có thời hạn chờ riêng rồi quyết định gửi body nếu chưa nhận `100` theo chính sách/giao thức phù hợp. HTTP/2/3 cũng có khái niệm response 1xx, nhưng dùng frames/streams riêng; không ghép nguyên raw text của HTTP/1.1 vào HTTP/2/3.

## 7. “Chờ phản hồi” là chờ giai đoạn nào?

Một lời gọi có nhiều mốc:

```text
start
  [DNS nếu cần] [chờ connection pool]
    [connect TCP/QUIC] [TLS/ALPN]
      [gửi request headers/body]
        [server/proxy nhận và xử lý]
          [nhận 1xx nếu có]
          [nhận status + response headers]
            [đọc response body hoàn tất]
              [decode/parse trả kết quả ứng dụng]
```

Những đoạn có thể **chồng lấp**, ví dụ upload request và nhận response headers. Các công cụ có thể đo mốc **tích lũy** theo định nghĩa riêng; không được cộng tất cả mốc tích lũy để tính total latency.

| Loại timeout/giới hạn | Giai đoạn |
| --- | --- |
| DNS timeout | Chờ resolver trả kết quả nếu cần phân giải. |
| Pool acquisition timeout | Chờ một connection hoặc slot phù hợp trong pool. |
| Connect timeout | Mở TCP hoặc QUIC connection tới endpoint. |
| TLS/handshake timeout | Thiết lập/xác thực bảo mật và giao thức ứng dụng. |
| Write/upload timeout | Chờ gửi request headers/body. |
| Response/first-byte timeout | Chờ response đầu tiên theo định nghĩa công cụ. |
| Read/idle timeout | Chờ thêm dữ liệu trong khi đọc body. |
| Overall/request deadline | Giới hạn tổng thời gian lời gọi. |

Tên và cách tính các loại timeout **phụ thuộc HTTP client**. Một read/idle timeout không phải luôn là total timeout: server gửi từng chunk nhỏ đều đặn vẫn có thể giữ kết nối rất lâu mà không vượt idle timeout.

**TTFB** thường là thời gian tới byte response đầu tiên từ mốc đo của công cụ, có thể bao gồm DNS, handshake, upload và xử lý server. **TTFB khác thời gian tải xong response body.** Trong HTTP/2/3, API có thể báo mốc nhận response headers thay cho byte raw trên wire; cần xem định nghĩa trước khi so sánh.

### 7.1. Response 1xx và response cuối

Server có thể gửi thông tin trước response cuối:

- `100 Continue`: tiếp tục gửi request body trong cơ chế `Expect`.
- `103 Early Hints`: gợi ý sớm tài nguyên liên quan; **không** phải response cuối.
- `101 Switching Protocols`: dùng trong một số cơ chế HTTP/1.1 Upgrade.

Client phải tiếp tục chờ **final response** hợp lệ (thường status 2xx/3xx/4xx/5xx). Đã nhận status cuối như `200` vẫn chưa chứng minh body hoàn tất; mất kết nối khi tải file có thể khiến body thiếu dữ liệu.

### 7.2. Kết thúc response body theo đúng protocol

| Tình huống | Điểm hoàn tất thông điệp |
| --- | --- |
| HTTP/1.1 với `Content-Length` | Đọc đủ số byte content được chỉ định hợp lệ. |
| HTTP/1.1 với chunked framing | Nhận zero-size chunk và trailers nếu có đúng cú pháp. |
| HTTP/1.1 response framing bằng connection close | Kết nối kết thúc theo quy tắc áp dụng. |
| HTTP/2 | Nhận `END_STREAM` trên stream tương ứng. |
| HTTP/3 | Nhận FIN kết thúc phía nhận của QUIC request stream. |
| `HEAD`, `1xx`, `204`, `304` | Theo quy tắc HTTP **không có message body**. |

Một số response không có body như HEAD/304 vẫn có thể chứa metadata liên quan `Content-Length` theo điều kiện cụ thể; **không dùng giá trị đó để cố đọc số byte body không tồn tại**. `206 Partial Content` có body là phần representation theo `Range`/`Content-Range`, không phải mặc nhiên là download lỗi.

Với response lớn, cần dùng streaming reader hoặc file handler thay vì nạp toàn bộ vào RAM; đóng/cancel luồng khi không dùng tiếp để giải phóng tài nguyên connection pool.

## 8. Diễn giải response: status, headers và body

Sau khi nhận **response cuối** và đủ dữ liệu cần thiết, client lần lượt:

1. **Đọc status:** `2xx` biểu thị thành công theo từng ngữ nghĩa, `3xx` liên quan redirect/cache, `4xx` liên quan yêu cầu/client, `5xx` liên quan lỗi dịch vụ/gateway.
2. **Đọc headers:** `Content-Type` cho biết media type, `Content-Encoding` cho biết content coding, `Cache-Control`/`ETag` hướng dẫn cache, `Location` liên quan redirect/tài nguyên mới, `Retry-After` có thể hướng dẫn retry.
3. **Đọc và giải mã body:** đợi hết body theo framing, giải content coding nếu cần và parse theo media type/hợp đồng API.
4. **Áp chính sách ứng dụng:** kiểm tra lỗi nghiệp vụ, ghi trace, cache, redirect hoặc retry an toàn.

Ví dụ minh họa một response tạo đơn hàng:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/42
Cache-Control: no-store

{"id":42,"status":"created"}
```

Ví dụ lược bỏ một số trường **framing** để tập trung vào ngữ nghĩa: raw HTTP/1.1 cần xác định điểm kết thúc body hợp lệ qua `Content-Length`, chunked encoding hoặc quy tắc kết thúc connection tương ứng.

### 8.1. Content negotiation tác động tới response

`Accept: application/json` nói client muốn JSON; `Accept-Language: vi` thể hiện ngôn ngữ ưu tiên; `Accept-Encoding: gzip` báo client chấp nhận content coding gzip. Khi server thay đổi representation theo các header đó, response có thể cần `Vary` để cache phân biệt biến thể.

Server có thể trả `406 Not Acceptable` nếu không cung cấp được một response representation phù hợp, hoặc `415 Unsupported Media Type` nếu request content không được hỗ trợ. **HPACK/QPACK nén headers HTTP/2/3 khác gzip/br nén representation.**

### 8.2. Conditional request và cache

Nếu có cached response còn fresh, client/browser/proxy có thể không gửi request tới origin. Khi cần revalidation, client có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v7"

```

Nếu representation chưa thay đổi và điều kiện phù hợp, server trả **`304 Not Modified`** mà không có response body. Client/cache kết hợp metadata response với representation đã lưu theo quy tắc cache. **`304` không phải lỗi mạng và cũng không mang JSON body mới.**

### 8.3. Redirect có thể tạo thêm request

Khi nhận `301`, `302`, `303`, `307` hoặc `308` kèm `Location`, HTTP client có thể theo URL mới nếu được cấu hình:

- Redirect sang **origin khác** có thể cần DNS, TCP/QUIC, TLS và kiểm tra chứng chỉ mới.
- `307`/`308` giữ method và body theo ngữ nghĩa redirect; `303` thường khiến client dùng GET.
- `301`/`302` có lịch sử xử lý POST thành GET trong một số client; không quy tất cả redirect có cùng chính sách.
- Khi đổi origin, không chuyển tiếp `Authorization`, cookie hay dữ liệu nhạy cảm vô điều kiện.

Redirect là **trao đổi HTTP khác theo URL đích**, không phải kết nối đang dùng tự thay đổi hostname.

## 9. Lỗi gửi/chờ phản hồi và quyết định retry

Phân biệt **response lỗi** với **không nhận được HTTP response**:

| Quan sát | Kết luận có thể xác nhận | Điều chưa biết |
| --- | --- | --- |
| DNS không tìm được host | Chưa có địa chỉ đích thích hợp | Server đã trả `404` |
| TCP/QUIC connect timeout | Chưa hoàn tất kết nối transport đúng hạn | App server đã xử lý |
| TLS certificate error | Không hoàn tất HTTPS có xác thực hợp lệ | Origin đã trả HTTP status |
| Write/upload lỗi | Client không hoàn tất việc gửi theo quan sát | Server chắc chắn chưa thấy byte nào |
| Read timeout sau POST | Client chưa nhận response đúng hạn | Server chắc chắn chưa xử lý |
| Nhận `HTTP 503` | Một thành phần HTTP đã gửi response lỗi | Toàn bộ đường mạng đều hỏng |
| Nhận `200` nhưng body bị cắt | Headers/status đã đến, body chưa hoàn tất | File đã tải đầy đủ |

### 9.1. Timeout không đồng nghĩa rollback

Client gửi `POST /payments`, server xử lý thành công nhưng response bị mất. Client timeout và gửi POST lần nữa có thể tạo **giao dịch trùng**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment API
    C->>S: POST /payments (Idempotency-Key: abc123)
    S->>S: Tạo hoặc tra cứu kết quả theo hợp đồng API
    Note over C,S: Response đầu tiên có thể bị mất
    C--xS: Client read timeout
    Note left of C: Chưa biết chắc giao dịch đã thành công hay chưa
    C->>S: Retry cùng dữ liệu và key theo API
    S-->>C: Trả kết quả đã ghi nhận
```

Sơ đồ giả định **server thực hiện idempotency key đúng hợp đồng**; tự thêm một header bất kỳ không đảm bảo an toàn retry. Nếu API không có cơ chế chống trùng, cần truy vấn trạng thái hoặc định danh giao dịch theo cách được thiết kế.

### 9.2. Nguyên tắc retry

- `GET`/`HEAD` thường có thể retry khi có lỗi transport tạm thời, nhưng phải tôn trọng thời hạn, rate limits và hợp đồng dữ liệu.
- `PUT`/`DELETE` idempotent về hiệu ứng dự định, dù response có thể khác; cần chú ý concurrency và điều kiện như `If-Match`.
- `POST`/`PATCH` thường cần cơ chế retry an toàn được API công bố: idempotency key, transaction ID hoặc semantics rõ ràng.
- `429`/`503` có thể kèm `Retry-After`; áp dụng backoff, jitter, giới hạn số lần và tổng deadline.
- Hủy request hoặc đóng socket theo khả năng client **không đảm bảo backend rollback** tác vụ đã xử lý.

## 10. Thực hành quan sát request–response bằng curl

Dùng `example.com` để quan sát GET. Đây là tên miền dành cho tài liệu; HTTP version, TLS và response có thể thay đổi theo client, mạng và thời điểm.

**Windows PowerShell:**

```powershell
# Xem kết nối/TLS, request và response headers
curl.exe -v -H "Accept: text/html" https://example.com/

# Đo các mốc tích lũy, xem status và HTTP version
curl.exe -sS -o NUL -w 'status=%{http_code} version=%{http_version} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' https://example.com/
```

**Linux/macOS:**

```bash
curl -v -H 'Accept: text/html' https://example.com/

curl -sS -o /dev/null \
  -w 'status=%{http_code} version=%{http_version} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://example.com/
```

Đọc log theo thứ tự:

1. `Trying …`/`Connected …` cho biết đích kết nối; nếu có proxy, có thể là địa chỉ proxy thay vì origin.
2. TLS/ALPN và HTTP version cho biết giao thức được chọn. Log verbose hiển thị header dạng dễ đọc; với HTTP/2/3, đây **không phải raw binary frames trên wire**.
3. `time_connect`, `time_starttransfer`, `time_total` là các mốc **tích lũy**, không cộng chúng để tính tổng.
4. Khi chia sẻ log, loại bỏ bearer token, cookie, API key và thông tin cá nhân trong URL, headers hoặc body.

### 10.1. POST JSON tới server local giả định

Ví dụ này cần server local xử lý `POST /v1/orders` trên port 8080.

**Windows PowerShell:**

```powershell
curl.exe -v "http://localhost:8080/v1/orders" -H "Content-Type: application/json" -H "Accept: application/json" --data-binary '{"sku":"A-17","quantity":2}'
```

**Linux/macOS:**

```bash
curl -v http://localhost:8080/v1/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"A-17","quantity":2}'
```

`--data-binary` thường khiến curl gửi POST nếu không chỉ định method khác. Với **Windows PowerShell 5.1**, việc truyền dấu nháy kép trong JSON tới native executable có thể phụ thuộc escaping; nếu body bị sai, ghi JSON UTF-8 vào file rồi dùng `--data-binary @order.json`. Dùng `curl.exe` để tránh alias `curl` trong một số bản PowerShell.

Nếu server local chưa chạy, lỗi kết nối là điều bình thường, **không có HTTP status**. Khi có server, đối chiếu method, body thực nhận, byte length, Content-Type và status/header/body trả về.

### 10.2. Quan sát upload lớn

Với endpoint lab **được phép thử**, có thể upload file:

```bash
curl -v -T ./sample.bin https://upload.example.invalid/files/sample.bin
```

`upload.example.invalid` là hostname cố ý không hoạt động để làm ví dụ; thay bằng endpoint kiểm thử thật trước khi chạy. `-T` thường sử dụng PUT. Thanh tiến trình upload đạt 100% **không bảo đảm backend xử lý nghiệp vụ thành công**; còn cần final response.

## 11. Thực hành Java HTTP Client

Từ **Java 11**, `java.net.http.HttpClient` quản lý kết nối, TLS và framing. Ví dụ GET sau đọc status, HTTP version thực tế và body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class RequestLifecycleDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .version(HttpClient.Version.HTTP_2)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "text/html")
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
                response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body characters: " + response.body().length());
    }
}
```

**Diễn giải:**

- `HttpRequest` mô tả method/target/headers/body; thư viện HTTP chịu trách nhiệm encode thành framing hợp lệ.
- `HttpClient.Version.HTTP_2` là **phiên bản ưu tiên**; nếu server không hỗ trợ, kết nối có thể dùng HTTP/1.1. Xem `response.version()` để biết giao thức thực tế.
- `client.send(...)` chặn luồng gọi đến khi nhận hết body theo `BodyHandler` đã chọn hoặc gặp lỗi. Nếu connect/TLS/transport lỗi trước response, không có HTTP status.
- `BodyHandlers.ofString()` phù hợp với body nhỏ; file lớn nên cân nhắc `ofFile()` hoặc streaming handler.
- `connectTimeout` và `request.timeout` có phạm vi khác nhau; connection được tái sử dụng không phải connect lại.

Tạo POST JSON cho server local giả định:

```java
String json = "{\"sku\":\"A-17\",\"quantity\":2}";

HttpRequest post = HttpRequest.newBuilder()
        .uri(URI.create("http://localhost:8080/v1/orders"))
        .timeout(Duration.ofSeconds(10))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();

HttpResponse<String> result =
        client.send(post, HttpResponse.BodyHandlers.ofString());
```

Ở đây `client` là biến `HttpClient` đã tạo. `BodyPublishers.ofString` tạo nội dung cần gửi, thư viện quản lý framing. Trong môi trường production, thêm authorization, tracing, idempotency key theo **hợp đồng API**, không giả định server hiểu mọi header tùy ý.

API bất đồng bộ:

```java
client.sendAsync(post, HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::statusCode)
        .thenAccept(status -> System.out.println("Status: " + status))
        .exceptionally(error -> {
            System.err.println("Request failed: " + error);
            return null;
        });
```

`sendAsync` trả về `CompletableFuture`, tránh chặn luồng gọi trong khi chờ. Ứng dụng vẫn phải quản lý vòng đời future, deadline, lỗi và thời điểm kết thúc chương trình. **Hủy future không đồng nghĩa server rollback** request đã được nhận và xử lý.

## 12. Bài tập phân tích

### Tình huống 1: `Content-Length` và Unicode

Client đặt `Content-Length` bằng `String.length()` cho JSON UTF-8 chứa tiếng Việt. Server báo đọc thiếu byte hoặc message framing error.

**Đáp án:** `Content-Length` là độ dài **byte đã encode**, khác số ký tự hoặc Java UTF-16 code units. Để thư viện HTTP tự quản lý độ dài hoặc tính từ byte array thực sự sẽ gửi.

### Tình huống 2: POST bị read timeout

Client POST tạo đơn hàng, không nhận response kịp thời nên POST lại; hệ thống tạo hai đơn.

**Đáp án:** Timeout chỉ cho biết client không nhận response đúng hạn, **không chứng minh server chưa xử lý**. Cần idempotency key được server hỗ trợ hoặc API tra cứu trạng thái giao dịch trước khi retry.

### Tình huống 3: HTTP/2 gửi hai GET đồng thời

Hai request dùng stream 1 và stream 3 trên cùng HTTP/2 connection.

**Đáp án:** HTTP/2 multiplex; không có nghĩa mỗi stream cần một TCP/TLS handshake riêng. Hai response có thể hoàn thành khác thứ tự.

### Tình huống 4: `100 Continue` bị hiểu nhầm là thành công

Client gửi `Expect: 100-continue`, nhận `100 Continue` rồi coi upload thành công.

**Đáp án:** `100` là **informational response**, không phải kết quả cuối. Client còn cần gửi body theo chính sách và nhận final response như `201` hoặc `4xx`.

### Tình huống 5: Conditional GET trả `304`

Client có cached representation, gửi `If-None-Match` và nhận `304 Not Modified` với body rỗng.

**Đáp án:** Đây là cache validation hợp lệ. Client/cache dùng representation đã lưu theo quy tắc, không cố parse body `304` thành JSON mới.

### Tình huống 6: Response `200` nhưng body bị cắt

Client nhận `200 OK` và `Content-Length`, nhưng kết nối đứt trước khi nhận đủ byte.

**Đáp án:** HTTP headers đã đến, song representation **chưa hoàn tất**. Client phải phát hiện truncated download, không đánh dấu file thành công chỉ nhờ status `200`.

### Tình huống 7: HTTP/3 POST gặp lỗi transport và retry bằng HTTP/2

Sau khi gửi POST trên QUIC, client không biết server đã nhận hay chưa. Client muốn retry bằng HTTP/2.

**Đáp án:** Đổi transport không xóa **rủi ro lặp thao tác thay đổi trạng thái**. Quyết định retry cần dựa vào method, idempotency, transaction identifier và hợp đồng API.

### Tình huống 8: Request không thấy trong server log nhưng client thấy `503`

Một hệ thống có CDN/reverse proxy phía trước. Client nhận HTTP `503`, nhưng ứng dụng origin không ghi log request tương ứng.

**Đáp án:** Gateway/proxy có thể tự tạo HTTP response trước khi chuyển tiếp request tới origin. Cần kiểm tra log/tracing tại từng hop, không quy mọi HTTP status cho ứng dụng phía sau.

## 13. Checklist khi đọc một trace request–response

1. **Ứng dụng định gọi gì?** URL, method, query, body, content type và các header quan trọng?
2. **Request đi qua đường nào?** Origin hay proxy; HTTP/1.1, h2, h3; connection mới hay tái sử dụng?
3. **Framing đã đúng chưa?** Host/authority, byte length, content encoding, kết thúc body/stream?
4. **Đã gửi đến đâu?** Request mới nằm trong buffer client, đã gửi headers, đang upload hay server đang xử lý?
5. **Đang chờ mốc nào?** Pool/connect/TLS/write/first byte/headers/đọc hết body hay parse?
6. **Đã có HTTP response chưa?** 1xx hay final status, body đầy đủ, có intermediary tạo response không?
7. **Bước tiếp theo là gì?** Cache validation, redirect, retry an toàn, xử lý lỗi nghiệp vụ hay trả kết quả?
8. **Có đủ bằng chứng không?** Timeline, HTTP version, request ID, log proxy/server và redaction secrets?

## 14. Những điểm cần nhớ

- **HTTP request gồm method, request target, headers và body tùy chọn.** Fragment của URL không được gửi; `Accept` diễn tả response mong muốn, `Content-Type` mô tả request body.
- **Framing phụ thuộc giao thức:** HTTP/1.1 sử dụng request-line, headers và độ dài/chunked; HTTP/2/3 dùng pseudo-headers và HEADERS/DATA frames trên stream.
- **`Content-Length` đếm byte**, khác số ký tự Unicode; `Content-Encoding` khác `Transfer-Encoding`.
- **Gửi request chịu buffering, flow control và backpressure.** Client ghi dữ liệu thành công chưa chứng minh server xử lý xong.
- **Chờ response có nhiều mốc:** connect, TLS, upload, first byte, headers và hết body; timeout cần được hiểu theo giai đoạn.
- **HTTP status khác lỗi transport:** `304`, `413`, `429`, `503` là HTTP responses; connect/TLS/read timeout có thể không có status.
- **Retry và redirect cần theo đúng ngữ nghĩa method và hợp đồng API**; một timeout không chứng minh thao tác server chưa diễn ra.
- **HTTP/1.1, HTTP/2 và HTTP/3 thay đổi cách truyền**, nhưng không đổi ý nghĩa HTTP của method, status code, headers, body, cache và redirect.

Khi theo dõi được tiến trình **tạo thông điệp → gửi qua kết nối phù hợp → nhận status/headers → đọc đủ response body → xử lý theo ngữ nghĩa HTTP**, bạn có thể phân biệt lỗi request framing, nghẽn truyền tải, timeout, cache/redirect và phản hồi nghiệp vụ trong giao tiếp client–server.
