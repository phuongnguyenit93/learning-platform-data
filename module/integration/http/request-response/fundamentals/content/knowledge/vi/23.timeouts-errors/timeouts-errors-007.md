# Kết nối bị đặt lại, dữ liệu bị cắt và phản hồi không hoàn chỉnh

Một ứng dụng gửi `GET /reports/42`, nhận `HTTP/1.1 200 OK` và bắt đầu tải file PDF. Sau 300 KB, kết nối bị đặt lại. Giao diện đã nhìn thấy **status 200**, nhưng file chưa đủ byte để mở được. Trong tình huống khác, server gửi JSON đến giữa trường `"items"` rồi đột ngột đóng stream; client nhận lỗi parse. Nguyên nhân sâu xa có thể là **reset ở tầng transport**, **stream bị hủy**, **timeout tại gateway**, **body framing chưa kết thúc**, hoặc **dữ liệu nén bị cắt**. Không phải hiện tượng nào cũng tạo ra status `500`/`502`/`504` mới.

Bài này thuộc chương **Thời gian và lỗi** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Để hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, ta sẽ phân biệt **TCP FIN và RST**, **đứt TLS**, **HTTP/1.1 body thiếu theo `Content-Length`/`chunked`**, **HTTP/2 và HTTP/3 stream reset**, cùng các vấn đề ở client, reverse proxy và backend. Phần thực hành có Java HttpClient, JavaScript Fetch, `curl`, tải tiếp bằng Range, retry an toàn và quan sát nhiều hop.

## 1. Status HTTP và tính hoàn chỉnh của response là hai trục khác nhau

Một response có thể **bắt đầu đúng** nhưng **kết thúc sai**.

| Hiện tượng | Đã nhận HTTP status? | Đã có body hoàn chỉnh? | Kết luận |
|---|---|---|---|
| DNS/connect/TLS thất bại trước response | Không | Không | Lỗi trước HTTP response |
| Nhận `200 OK` và đọc đủ body | Có | Có, theo HTTP framing | Có thể tiếp tục parse/validate |
| Nhận `200 OK`, sau đó stream reset | Có | Thường không | Lỗi truyền tải sau headers |
| Nhận `200 OK` với `Content-Length: 1000` nhưng chỉ 400 byte | Có | Không | Response bị cắt |
| Nhận `504 Gateway Timeout` với body lỗi đầy đủ | Có | Có, nhưng là **body lỗi** | HTTP error response thực |
| Nhận `504` rồi body lỗi cũng bị cắt | Có | Không | Có status lỗi **và** lỗi truyền tải |
| Nhận `204 No Content` | Có | Không có body theo ngữ nghĩa | Response hoàn chỉnh **không cần body** |
| Nhận `304 Not Modified` | Có | Không có body mới | Client/cache xử lý representation đã lưu |

**Nguyên tắc:** mã `2xx` không đảm bảo toàn bộ representation đã tới; một lỗi mạng sau headers không cho phép gateway/client **đổi ngược** status đã nhận. Ứng dụng cần phân biệt **`statusReceived`**, **`bodyComplete`**, **`payloadValid`** và **`businessSucceeded`** thay vì chỉ ghi `success=true` vì status là 200.

### Dòng thời gian của một response bị cắt

```text
t=0 ms     Client bắt đầu GET /reports/42
t=120 ms   Nhận HTTP/1.1 200 OK
           Content-Type: application/pdf
           Content-Length: 1000000
t=160 ms   Nhận 100000 byte đầu
t=300 ms   Nhận thêm 200000 byte
t=350 ms   TCP reset / HTTP stream error
           → Chỉ nhận 300000/1000000 byte
           → Không được công bố file đã tải hoàn chỉnh
```

Trong ví dụ này, **HTTP status đã có**, nhưng **700.000 byte còn thiếu**. Một lớp gọi chỉ kiểm tra `response.statusCode() == 200` sẽ bỏ lỡ lỗi nếu không đọc đầy đủ body và kiểm tra completion.

## 2. Phân tầng: lỗi xảy ra ở kết nối hay thông điệp?

Một luồng response có các lớp:

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Transport: TCP hoặc QUIC"]
    B --> C["TLS / HTTPS khi áp dụng"]
    C --> D["HTTP message hoặc stream framing"]
    D --> E["Content coding: gzip/br nếu có"]
    E --> F["Media type: JSON, PDF, HTML..."]
    F --> G["Ứng dụng validate dữ liệu và dùng kết quả"]
    B -.-> H["RST / mất mạng / đóng kết nối"]
    C -.-> I["TLS alert / lỗi phiên bảo mật"]
    D -.-> J["Content-Length thiếu / chunked thiếu / stream reset"]
    E -.-> K["Compressed stream thiếu hoặc checksum sai"]
    F -.-> L["JSON parse error / file không hợp lệ"]
```

**Một lỗi ở tầng dưới có thể xuất hiện thành triệu chứng ở tầng trên.** Ví dụ reset connection làm JSON nhận thiếu, rồi parser báo `Unexpected end of JSON input`. Chỉ sửa JSON parser không giải quyết được reset.

Hãy hỏi theo thứ tự:

1. Đã có **response status và headers** chưa?
2. Connection/stream kết thúc **bình thường hay bị reset**?
3. HTTP framing có xác nhận **đủ message body** không?
4. Nếu có `Content-Encoding`, dữ liệu nén có **giải đầy đủ và hợp lệ** không?
5. Representation có đúng **`Content-Type`, schema và integrity** mà ứng dụng cần không?

Không phải ứng dụng nào cũng có quyền quan sát raw TCP packet hay HTTP/2 frame; khi đó cần dùng **thư viện HTTP, proxy logs, network trace hoặc test server** để phân loại.

## 3. TCP FIN và TCP RST khác nhau thế nào?

Với HTTP/1.1 và HTTP/2 trên TCP, hai kiểu kết thúc kết nối thường được nhắc đến là **FIN** và **RST**:

| Tín hiệu TCP | Ý nghĩa ở tầng TCP | Có chứng minh HTTP response đã hoàn chỉnh? |
|---|---|---|
| **FIN** | Một bên báo không còn gửi dữ liệu trên chiều kết nối đó theo thứ tự TCP | **Không**; phải kiểm tra HTTP framing |
| **RST** | Kết nối bị reset/abort ở tầng TCP | **Không**; rất có thể có dữ liệu/app state dở dang |
| **Timeout vì không có dữ liệu** | Client/proxy quá hạn chờ theo chính sách | **Không**, và không nhất thiết có gói RST |
| **Lỗi mạng giữa đường** | Route, firewall/NAT, packet loss, thiết bị trung gian | **Không**; biểu hiện có thể là reset hoặc timeout |

**FIN không tự là lỗi.** Với HTTP/1.1 body được phân định bằng việc đóng kết nối, một EOF bình thường có thể đánh dấu kết thúc message. Nhưng nếu `Content-Length` yêu cầu thêm byte, hoặc `chunked` chưa có chunk kết thúc, việc đóng kết nối vẫn dẫn tới **response không hoàn chỉnh**.

**RST không đồng nghĩa server chủ động “trả HTTP 500”.** Nó có thể đến từ endpoint, hệ điều hành hoặc thiết bị trung gian; ý nghĩa trực tiếp là **connection bị abort**, không phải status HTTP. Một số API biểu hiện bằng `ECONNRESET`, `Connection reset by peer`, `SocketException` hoặc `IOException` tùy nền tảng.

### Reset có thể xảy ra trước hoặc sau khi gửi request

```text
Client                   Reverse Proxy                    Origin
  │                            │                            │
  │── GET /orders/42 ────────> │ ── GET /orders/42 ────────> │
  │                            │                            │
  │<── 200 + phần đầu body ─── │ <── 200 + phần body ─────── │
  │                            │                   [stream lỗi]
  │<── kết nối/stream bị ngắt ─ │                            │
```

Client có thể không biết reset xuất phát ở hop **proxy → origin** hay **proxy → client**. Phải ghép log theo trace/request ID, không suy từ `Connection reset` ở browser rằng origin server là bên trực tiếp gửi RST.

### Broken pipe là dấu hiệu gì?

`Broken pipe` thường xuất hiện **khi ghi** lên kết nối mà bên nhận đã đóng/không còn nhận theo trạng thái transport. Ví dụ server đang gửi response thì client đã hủy do timeout, khiến server ghi tiếp thất bại. Đây có thể là **hậu quả** của việc client rời đi, không nhất thiết nguyên nhân gốc của timeout.

## 4. Connection close không luôn là message completion

HTTP/1.1 có các cách xác định độ dài body, tùy method/status và message framing. Ba tình huống tiêu biểu:

1. **Độ dài tường minh:** `Content-Length` cho biết độ dài nội dung HTTP.
2. **Transfer-Encoding: chunked:** body được đóng khung theo chuỗi chunk, kết thúc bằng chunk cuối kích thước 0.
3. **Close-delimited response:** trong một số trường hợp HTTP/1.1 response không có framing khác, body kết thúc khi connection đóng.

Cơ chế thứ ba có **giới hạn phát hiện lỗi**: nếu server gửi được một nửa dữ liệu rồi đóng connection bình thường, client có thể **không biết** body lẽ ra còn bao nhiêu byte chỉ dựa vào framing. RFC 9112 lưu ý close-delimited message có thể không phân biệt rõ thành công và ngắt giữa chừng. Do đó khi có thể, nên dùng framing đủ rõ, định dạng có kiểm tra integrity, checksum/validator hoặc độ dài được hợp đồng công bố.

### Vì sao không nên tự đọc “tới EOF” cho mọi response?

Giả sử:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 11

hello world
```

`hello world` là **11 byte ASCII**. Trình đọc HTTP cần nhận đủ 11 byte, không đợi server đóng keep-alive connection mới coi body hoàn chỉnh. Nếu đợi EOF vô điều kiện, client có thể **treo trên kết nối persistent**.

Ngược lại, nếu nhận 6 byte rồi connection đóng, body thiếu dù đã thấy `200 OK`.

## 5. HTTP/1.1 `Content-Length`: số byte nhận được phải đủ

Khi `Content-Length` hợp lệ và được áp dụng để phân định message body, nó biểu thị **số octet** của content theo framing HTTP, **không phải số ký tự Java String**.

Response đầy đủ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

hello world
```

Response bị cắt:

```text
Headers:
  HTTP/1.1 200 OK
  Content-Length: 11

Body thực nhận trước khi kết nối đóng:
  hello

Đã nhận: 5 byte
Cần nhận: 11 byte
Còn thiếu: 6 byte
```

Trong trường hợp thiếu 6 byte, client phải đánh dấu **incomplete response**. Một HTTP library tốt thường báo lỗi I/O/framing thay vì lặng lẽ coi `hello` là body hợp lệ.

### `Content-Length` không phải lúc nào cũng có

- `HEAD` có thể có metadata liên quan độ dài representation của response GET tương ứng, **nhưng không có body trong response HEAD**.
- Các status như `204 No Content` và `304 Not Modified` có quy tắc riêng, **không yêu cầu đọc body**.
- Nếu body được content-code bằng gzip, `Content-Length` của message mô tả **độ dài byte nội dung đã content-encode** trong trường hợp áp dụng; số byte sau giải nén có thể khác.
- Với HTTP/1.1 `Transfer-Encoding: chunked`, **transfer coding** quyết định cách đóng khung; không tự lấy `Content-Length` để đếm raw chunked bytes. Giao thức có quy tắc ưu tiên và xử lý message chứa metadata framing mâu thuẫn, không nên tự dựng parser chấp nhận tùy tiện cả hai.

**Không tự sửa header `Content-Length` bằng cách đếm ký tự khi dùng UTF-8.** Trong HTTP client thông thường, để thư viện tính chính xác từ byte body; nếu tự tạo raw request, đếm byte sau khi encode.

## 6. HTTP/1.1 `chunked`: phải có chunk kết thúc

Một response `chunked` có thể được biểu diễn dễ đọc:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Trên wire thật, các dòng framing chunk dùng **CRLF**. Hai chunk dữ liệu có kích thước 5 và 6 byte; chunk `0` báo kết thúc phần dữ liệu, sau đó có trailer-section rỗng hoặc trailer fields đúng cú pháp và CRLF kết thúc.

Nếu server mới gửi:

```text
5\r\nhello\r\n
6\r\n wo
[connection reset]
```

thì message **chưa có đủ 6 byte của chunk thứ hai và chưa có chunk kết thúc**. Không được coi nội dung `hello wo` là body hoàn chỉnh vì đã nhận một số chunk có vẻ hợp lệ.

### Chunk boundary không phải application record

Một JSON document có thể bị cắt giữa string hoặc token. Một lần `read()` cũng có thể trả byte nằm giữa hai chunk; ranh giới network, chunk, frame và lần đọc **không mặc nhiên là ranh giới JSON record**.

Khi ứng dụng cần stream JSON Lines, SSE hoặc multipart, còn phải parse **framing của định dạng ứng dụng** sau khi HTTP library đã xử lý chunked.

### HTTP/1.1 0-length chunk không phải HTTP 204

Chunk `0` ở cuối body chunked đánh dấu hết message body. `204 No Content` là **HTTP status** có nghĩa riêng. Cả hai cùng xuất hiện số 0 nhưng thuộc tầng khác nhau.

## 7. HTTP/2: `RST_STREAM` và `GOAWAY` khác status HTTP

HTTP/2 có nhiều stream cùng chạy trên một connection. Một stream có thể bị **reset** mà connection vẫn còn khả năng phục vụ những stream khác.

| Tín hiệu HTTP/2 | Vai trò | Có phải HTTP status? |
|---|---|---|
| `END_STREAM` trên frame cuối phù hợp | Đánh dấu kết thúc message body/stream theo semantics giao thức | Không |
| `RST_STREAM` | Hủy/kết thúc bất thường một stream | Không |
| `GOAWAY` | Thông báo connection sẽ ngừng nhận stream mới theo quy tắc liên quan | Không |
| `:status: 200` | HTTP response status trên stream | **Có** |
| `:status: 504` | HTTP response status do endpoint/gateway gửi | **Có** |

Ví dụ một stream đã gửi response headers:

```text
Stream 11:
  HEADERS (:status=200, content-type=application/json)
  DATA    (một phần JSON)
  RST_STREAM (bị hủy / lỗi stream)

Connection:
  Stream 13 có thể tiếp tục hoạt động tùy nguyên nhân.
```

Client đã nhận status 200 nhưng stream 11 **không hoàn tất bình thường**. Không được chuyển `RST_STREAM` thành `HTTP 504` trong telemetry nếu không có response status 504 thật.

### `GOAWAY` và retry

Khi nhận `GOAWAY`, client cần xét stream ID, việc request có được xử lý hay không và quy tắc HTTP/2/HTTP semantics. Có tình huống có thể thử lại request chưa được xử lý, nhưng không được retry mù `POST` có tác dụng phụ chỉ vì nhìn thấy GOAWAY. Thư viện HTTP có thể thực hiện retry an toàn khi có thông tin phù hợp; cần quan sát policy thực tế.

### `Content-Length` trong HTTP/2

HTTP/2 không dùng chunked transfer coding. Header `Content-Length` (nếu có) vẫn phải nhất quán với độ dài content theo HTTP/2; message không nhất quán có thể bị coi là malformed. Không dựa vào “đã nhận một DATA frame” để kết luận body đã đủ.

## 8. HTTP/3 và QUIC: reset stream, không phải TCP RST

HTTP/3 dùng QUIC trên UDP, nên không có TCP FIN/RST theo cách HTTP/1.1/HTTP/2 trên TCP.

- QUIC stream có thể **kết thúc bình thường** bằng tín hiệu end-of-stream tương ứng.
- Một bên có thể gửi **RESET_STREAM** để chấm dứt việc gửi trên một stream, hoặc **STOP_SENDING** để yêu cầu bên kia ngừng gửi.
- QUIC connection cũng có thể đóng hoặc hết idle timeout; một số stream có thể bị ảnh hưởng.
- HTTP status vẫn nằm ở HTTP layer, không phải tên của QUIC frame/transport error.

Nếu client thấy một lỗi kiểu `QUIC stream reset`, đó **không tự chứng minh gateway trả `504`**. Phải xem response headers HTTP/3 có `:status` hay không và body đã hoàn chỉnh chưa.

**HTTP/3 không dùng `Transfer-Encoding: chunked`**. Không mang bộ kiểm tra chunked của HTTP/1.1 sang parser frame HTTP/3.

## 9. TLS đóng không đúng trình tự và dữ liệu bị cắt

HTTPS trên TCP có thêm tầng TLS. TLS cung cấp bảo vệ bí mật/toàn vẹn cho dữ liệu **đã truyền**, nhưng không tự đảm bảo ứng dụng đã nhận **toàn bộ response định gửi** khi kết nối đứt.

Các tình huống:

- **Đóng TLS bình thường:** có tín hiệu đóng theo giao thức và HTTP body framing cho biết message đã hoàn chỉnh hay chưa.
- **TCP reset hoặc EOF bất ngờ khi vẫn đọc TLS:** thư viện có thể báo lỗi close/EOF/SSLException; điều này có thể dẫn tới response body thiếu.
- **TLS alert lỗi:** có thể là sự cố protocol/certificate/record, không phải HTTP response status.
- **TCP kết thúc trong lúc đang giải mã record TLS:** thư viện có thể không giải ra được toàn bộ nội dung cuối.

**Không xem `TLS handshake thành công` là bằng chứng response hoàn chỉnh.** Nó chỉ chứng minh kênh được thiết lập theo những thuộc tính bảo mật đã thỏa thuận. Cần tiếp tục kiểm tra HTTP framing, content coding và payload integrity.

### Truncation attack và application framing

Việc ngắt kết nối trước khi gửi đủ nội dung có thể tạo rủi ro **truncation** nếu ứng dụng coi EOF là hoàn tất ngay cả khi dữ liệu lẽ ra còn tiếp. TLS và HTTP framing có cơ chế phát hiện ở những hoàn cảnh nhất định, nhưng application vẫn cần **độ dài mong đợi, checksum/validator, record terminator hoặc transactional format** khi tính đầy đủ mang ý nghĩa bảo mật/nghiệp vụ.

Đối với một file tải về, chỉ “đọc được vài record TLS hợp lệ” không chứng minh file đã đến hết. Nếu không biết độ dài cuối cùng, cần kiểm tra theo **hợp đồng dữ liệu**.

## 10. Content coding: gzip bị cắt có thể lỗi muộn

Ví dụ server gửi JSON nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 512

[512 byte gzip của JSON]
```

Nếu chỉ nhận 300/512 byte, HTTP message **thiếu byte**. Thêm nữa, gzip có cấu trúc riêng: header, dữ liệu nén, trailer chứa CRC32 và ISIZE của dữ liệu giải nén (modulo 2^32). Dữ liệu gzip bị cắt/trailer thiếu có thể khiến bộ giải nén báo lỗi ngay cả khi một số JSON text đã được giải ra.

Phải phân biệt:

| Tầng | Ví dụ lỗi | Kiểm tra |
|---|---|---|
| HTTP framing | Nhận 300/512 byte theo `Content-Length` | Phải coi response thiếu |
| gzip/content coding | Luồng gzip hỏng hoặc thiếu trailer | Giải nén báo lỗi/checksum sai |
| UTF-8/JSON parsing | Dữ liệu JSON giải ra thiếu dấu ngoặc cuối | Parse error |
| Schema/business | Có JSON hợp cú pháp nhưng thiếu trường quan trọng | Validation error |
| File integrity | Byte đã lưu không khớp checksum đáng tin cậy | Reject file |

**Một JSON parser có thể báo EOF trước khi báo lỗi gzip ở một số pipeline**, tùy thứ tự giải mã và cách thư viện phát hiện lỗi. Giữ lại nguyên nhân gốc nếu có; không kết luận luôn “JSON sai cú pháp do server” khi upstream đã reset kết nối.

### `Content-Length` đo byte dạng nào?

Khi `Content-Encoding: gzip` và `Content-Length` áp dụng trên message, con số đo **byte của content đã nén**. JavaScript Fetch thường cung cấp body **đã được giải content coding** theo browser; số byte từ `response.body` có thể **không khớp** `Content-Length` vốn phản ánh dạng nén. Đừng tự so sánh hai số này rồi gán là truncated response mà không hiểu pipeline decoding.

Tương tự, body text có ký tự UTF-8 nhiều byte: `String.length` không phải số byte trên wire.

## 11. “Không hoàn chỉnh” khác “không hợp lệ” và “không có body”

Ba khái niệm thường bị đánh đồng:

1. **Incomplete message:** chưa nhận đủ HTTP body theo framing hoặc stream kết thúc bất thường.
2. **Complete HTTP body but invalid representation:** đã nhận đủ byte HTTP, nhưng JSON sai cú pháp, gzip hỏng, file không khớp checksum hoặc schema không phù hợp.
3. **Body absent by design:** response như `204`, `304` hoặc HEAD không cần body.

Ví dụ complete HTTP body nhưng JSON sai:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 5

hello
```

`hello` đúng 5 byte ASCII và hoàn chỉnh về **HTTP framing**, nhưng **không phải JSON hợp lệ**. Đó là lỗi representation/parser, không nhất thiết là lỗi transport.

Ví dụ body không có theo HTTP semantics:

```http
HTTP/1.1 204 No Content

```

Một client gọi `response.json()` trên `204` và nhận lỗi vì body trống không nên kết luận “connection reset”. Cần xử lý **status/method** trước khi quyết định có body để parse.

### Cache `304 Not Modified`

`304` không gửi body representation mới. Nếu cache đang giữ response hợp lệ, client/cache tái sử dụng representation đã lưu theo quy tắc HTTP caching. Không cố chờ một JSON body cho `304` đến khi read timeout.

### Trường hợp có `206 Partial Content`

`206` có thể **hoàn chỉnh đối với range được yêu cầu**, dù chỉ chứa một phần tài nguyên toàn bộ. `Incomplete` ở đây nghĩa là chưa nhận đủ **range/body đã được hứa**, không phải chưa tải toàn bộ file gốc nếu chỉ yêu cầu một phần.

## 12. Proxy/gateway có thể che lỗi upstream thành lỗi downstream

Xét:

```text
Browser ── HTTPS ──> Gateway ── HTTPS ──> Origin
         hop A                    hop B
```

Origin có thể:

- Reset connection với gateway trước response;
- Trả `200` rồi ngắt body giữa chừng;
- Chậm hơn `proxy_read_timeout` của gateway;
- Gửi chunk framing không hợp lệ;
- Đóng sau khi body đã hoàn chỉnh (bình thường).

Gateway có thể phản ứng khác nhau:

| Tình huống tại gateway | Phía browser có thể thấy |
|---|---|
| Upstream thất bại **trước khi gateway gửi response headers** | Gateway có thể tạo `502`, `503` hoặc `504` tùy loại lỗi và policy |
| Upstream trả response `500` hợp lệ | Gateway có thể chuyển `500` nguyên trạng |
| Gateway đã gửi `200` và một phần body rồi upstream reset | Browser có thể thấy `200` **kèm stream/body error**, không đổi thành `502`/`504` |
| Browser hủy trước khi gateway trả xong | Gateway có thể log client disconnect/phi chuẩn `499`, downstream ghi thất bại |
| Proxy buffered trọn response trước khi gửi | Có cơ hội phát hiện upstream body thiếu **trước khi** gửi response tới browser, tùy cấu hình |

`504 Gateway Timeout` mô tả gateway **không nhận upstream response đúng hạn**; `502 Bad Gateway` mô tả gateway nhận response không hợp lệ từ upstream. Hệ thống thực tế có thể ánh xạ lỗi transport thành các status khác nhau, nên **không thể suy chính xác nguyên nhân từ status một mình**.

### Buffering và streaming làm khác kết quả

- **Response buffering bật:** proxy có thể nhận/giữ nhiều byte upstream trước khi gửi xuống client. Nếu phát hiện lỗi sớm, proxy có thể trả response lỗi thay vì chuyển partial content.
- **Response streaming không buffer:** proxy có thể chuyển status `200` và byte sớm xuống client. Sau đó upstream đứt thì không thể quay lại thay status; downstream nhận stream bị cắt.
- **Client đọc chậm/backpressure:** proxy có thể gặp lỗi ghi xuống browser dù upstream đã gửi hoàn chỉnh; đó là lỗi ở **chiều downstream**, không nhất thiết origin hỏng.

**Không gán mọi reset của client cho backend.** Log phải có hop, chiều gửi/nhận, byte đã truyền và thời gian cụ thể.

## 13. Java HttpClient: đọc hết body và phân biệt status với lỗi I/O

Với Java 11+, `java.net.http.HttpClient` dùng `HttpResponse.BodyHandler` để quyết định cách nhận body. Cần phân biệt:

- `HttpResponse.statusCode()` là **status nhận từ HTTP response**, nếu đã có response.
- `BodyHandlers.ofByteArray()` thu body vào bộ nhớ; thích hợp cho representation **nhỏ, hữu hạn và có giới hạn kích thước**.
- `BodyHandlers.ofInputStream()` có thể trả `HttpResponse<InputStream>` khi body vẫn cần được tiêu thụ. Việc caller đã nhận `HttpResponse` **không có nghĩa body đã đọc đủ**.
- `IOException`/`HttpTimeoutException` có thể xảy ra do kết nối, reset, truncated message hoặc read timeout theo semantics thư viện; phải đọc cause/stage.
- `HttpRequest.timeout(Duration)` giới hạn một request theo API, **không tự tạo deadline chung cho việc retry, parse hay thao tác ngoài HTTP**.

Ví dụ đơn giản với Java 17:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public final class ReadCompleteResponse {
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
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            int status = response.statusCode();
            if (status != 200) {
                throw new IllegalStateException(
                    "Unexpected HTTP status: " + status
                );
            }

            byte[] body = response.body();
            if (body.length > 1_048_576) {
                throw new IOException("Response too large");
            }

            // Chỉ giải thành UTF-8 sau khi HTTP client đã nhận body.
            String json = new String(
                body, java.nio.charset.StandardCharsets.UTF_8
            );
            System.out.println(json);

            // Production: parse JSON đúng thư viện và validate schema.
        } catch (HttpTimeoutException e) {
            System.err.println(
                "Timed out; outcome may be uncertain: " +
                e.getClass().getSimpleName()
            );
        } catch (IOException e) {
            System.err.println(
                "I/O or incomplete response: " +
                e.getClass().getSimpleName()
            );
        }
    }
}
```

**Giới hạn của ví dụ:** `ofByteArray()` có thể **đã nạp toàn bộ body vào RAM trước khi kiểm tra `body.length`**. Vì vậy kiểm tra sau đó **không phải bảo vệ bộ nhớ trước một response rất lớn**. Với dữ liệu không tin cậy, dùng body subscriber/stream có giới hạn byte ngay trong lúc đọc, giới hạn server/proxy và deadline phù hợp.

`api.example.test` là host minh họa; cần thay bằng endpoint do bạn kiểm soát. Tùy thư viện và transport, một response bị cắt có thể khiến `send()` ném lỗi trước khi trả `HttpResponse`; không giả định ứng dụng **luôn** nhận được status khi body lỗi.

### Nhận stream chưa hoàn tất

```java
HttpResponse<java.io.InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream stream = response.body()) {
    byte[] chunk = new byte[8192];
    long received = 0;
    int count;

    while ((count = stream.read(chunk)) != -1) {
        received += count;
        if (received > 1_048_576) {
            throw new IOException("Response body is too large");
        }
        // Process bytes incrementally, do not parse partial JSON as final.
    }

    // Chỉ tới đây mới nên xem vòng đọc đã thấy EOF.
    // HTTP library còn chịu trách nhiệm xác minh framing.
}
```

Việc `read()` trả `-1` chỉ kết thúc **InputStream** theo contract của thư viện; mức đảm bảo phát hiện body thiếu phụ thuộc HTTP framing và implementation. Với response close-delimited không có độ dài/validator, **EOF tự nó không luôn chứng minh dữ liệu đầy đủ**.

Cần quản lý **idle timeout, overall deadline và hủy stream** ngoài phần code nếu yêu cầu giới hạn thời gian tới khi toàn body được xử lý. Nếu caller bỏ đọc sớm, luôn đóng stream để giải phóng tài nguyên theo semantics library.

## 14. Tạo response bị cắt trong môi trường thử nghiệm Java

Để hiểu `Content-Length` mismatch mà không phải tác động vào production, có thể dựng một **HTTP/1.1 TCP server local** chỉ chạy trên loopback, cố tình công bố **100 byte** nhưng thực tế gửi **5 byte** rồi đóng socket.

Lưu mã dưới đây thành `TruncatedResponseDemo.java` và chạy với JDK 17+ trên máy thử nghiệm:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class TruncatedResponseDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback =
            InetAddress.getByName("127.0.0.1");

        try (ServerSocket server = new ServerSocket(
                8097, 1, loopback)) {
            System.out.println(
                "Listening at http://127.0.0.1:8097/demo"
            );

            try (Socket socket = server.accept()) {
                socket.setSoTimeout(3000);
                InputStream input = socket.getInputStream();

                // Đọc tới CRLF CRLF, giới hạn 8192 byte headers.
                int[] last = new int[4];
                int readCount = 0;
                int ch;

                while ((ch = input.read()) != -1) {
                    last[readCount % 4] = ch;
                    readCount++;

                    if (readCount > 8192) {
                        throw new IllegalArgumentException(
                            "Request headers too long"
                        );
                    }

                    if (readCount >= 4
                            && last[(readCount - 4) % 4] == '\r'
                            && last[(readCount - 3) % 4] == '\n'
                            && last[(readCount - 2) % 4] == '\r'
                            && last[(readCount - 1) % 4] == '\n') {
                        break;
                    }
                }

                String head = "HTTP/1.1 200 OK\r\n"
                    + "Content-Type: text/plain\r\n"
                    + "Content-Length: 100\r\n"
                    + "Connection: close\r\n"
                    + "\r\n";

                OutputStream output = socket.getOutputStream();
                output.write(
                    head.getBytes(StandardCharsets.US_ASCII)
                );
                output.write(
                    "hello".getBytes(StandardCharsets.US_ASCII)
                );
                output.flush();

                // Đóng socket bình thường (FIN), không gửi đủ
                // 100 byte đã công bố. Body thiếu 95 byte.
            }
        }
    }
}
```

**Đây là chương trình tạo response lỗi có chủ đích**, không phải ví dụ cách triển khai HTTP server production. Nó chỉ nhận một kết nối test, không parse đầy đủ request HTTP và không cho phép dùng trên mạng công cộng.

Chạy:

```bash
java TruncatedResponseDemo.java
```

Ở terminal khác:

```bash
curl --include \
  --output /dev/null \
  --write-out 'status=%{http_code} exit=%{exitcode} received=%{size_download}\n' \
  'http://127.0.0.1:8097/demo'
```

Kỳ vọng điển hình:

- HTTP status đã gửi là **200**.
- Body gửi thực tế chỉ **5 byte** (`hello`), thiếu **95 byte** so với `Content-Length: 100`.
- Nhiều phiên bản curl báo **exit code 18** (*partial file/transfer*) khi nhận EOF trước byte count đã công bố.
- Chương trình Java HTTP client có thể báo **IOException** hoặc lỗi dạng incomplete response thay vì trả body 5 byte như kết quả hoàn chỉnh.

**Quan trọng:** chương trình đóng TCP bằng cách thông thường; không cần tạo một gói TCP RST để chứng minh **message vẫn incomplete dù connection đóng “bình thường”**. Nếu muốn kiểm thử một RST thực sự, phải dùng môi trường network-test với công cụ/OS phù hợp và quan sát packet trace, vì cách đóng socket không bảo đảm loại packet giống nhau trên mọi hệ điều hành.

## 15. JavaScript Fetch: nhận `Response` rồi mới lỗi khi đọc body

Trong trình duyệt, `fetch()` thường resolve `Response` sau khi response headers có thể được xử lý; body có thể vẫn đang tải. Nếu body thiếu hoặc stream bị reset, `response.arrayBuffer()`, `response.text()`, `response.json()` hoặc `ReadableStreamDefaultReader.read()` có thể reject.

```javascript
async function loadDocument(url) {
  const signal = AbortSignal.timeout(5000);

  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/octet-stream"
      },
      signal
    });
  } catch (error) {
    // Chưa nhận Response để đọc; có thể là network/abort/CORS.
    throw new Error("Request failed before usable response", {
      cause: error
    });
  }

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  // Quan trọng: promise đọc body có thể fail sau status 200.
  try {
    const body = await response.arrayBuffer();
    return body;
  } catch (error) {
    throw new Error(
      "HTTP " + response.status +
      " headers arrived, but body reading failed",
      { cause: error }
    );
  }
}
```

**Không nên coi `response.ok === true` là đủ để cập nhật UI thành “Tải xong”.** Chỉ sau khi body read hoàn tất **và** qua kiểm tra integrity/schema cần thiết mới nên công bố file/dữ liệu cho người dùng.

### Streaming có giới hạn byte

Nếu body lớn hoặc không tin cậy, đừng gọi `arrayBuffer()` không giới hạn. Dùng `response.body.getReader()` và kiểm soát từng chunk:

```javascript
async function readSmallBinary(url, expectedSha256Hex) {
  const signal = AbortSignal.timeout(5000);
  const response = await fetch(url, { signal });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  if (!response.body) {
    throw new Error("Missing body stream");
  }

  const maxBytes = 1_048_576;
  const chunks = [];
  let total = 0;
  const reader = response.body.getReader();

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel("Response exceeded byte limit");
        throw new Error("Response too large");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const result = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.byteLength;
  }

  // SHA-256 cần nguồn expected hash đáng tin cậy độc lập.
  const digest = await crypto.subtle.digest("SHA-256", result);
  const actualHex = [...new Uint8Array(digest)]
    .map(b => b.toString(16).padStart(2, "0"))
    .join("");

  if (actualHex !== expectedSha256Hex.toLowerCase()) {
    throw new Error("Downloaded content failed integrity check");
  }
  return result;
}
```

Ví dụ giới hạn tối đa **1 MiB** ở phần **data stream đọc bởi Fetch**, rồi kiểm tra SHA-256 với hash **đã biết từ một nguồn đáng tin cậy**. Nó cần môi trường hỗ trợ Web Crypto và `ReadableStream`.

**Cảnh báo về giải nén:** Browser Fetch thường cung cấp byte body đã giải content coding. Header `Content-Length` có thể mô tả byte representation **đã nén** trên mạng. Vì vậy **không lấy `response.headers.get("Content-Length")` so trực tiếp với `total`** nếu chưa làm rõ dạng byte của cả hai. So sánh hash cũng phải dùng **cùng representation** đã định nghĩa trong manifest.

Ví dụ trên đợi hết body trước `crypto.subtle.digest`; việc tính hash **không được tự hủy chỉ vì timeout của Fetch hết hạn sau khi body đã đọc xong**. Nếu deadline nghiệp vụ bao gồm cả hash/validation, cần kiểm soát elapsed/cancellation ở tầng ứng dụng.

## 16. `curl`: tách HTTP status, exit code và số byte

`curl` có thể hoàn thành phần response headers và biết status `200`, nhưng **vẫn thất bại khi tải body**.

Lệnh minh họa trên Bash/POSIX:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 5 \
  --output report.part \
  --write-out 'http=%{http_code} exit=%{exitcode} bytes=%{size_download} total=%{time_total}s\n' \
  'https://files.example.test/reports/42'
```

URL `files.example.test` chỉ là địa chỉ minh họa; thay bằng endpoint do bạn kiểm soát.

| Tín hiệu `curl` | Ý nghĩa thường gặp |
|---|---|
| `http=200 exit=0` | Transfer hoàn tất theo curl; vẫn cần validate file/hash theo hợp đồng |
| `http=200 exit=18` | Có thể **partial file/transfer**, ví dụ body ngắn hơn `Content-Length` |
| `http=200 exit=56` | Có thể lỗi khi nhận dữ liệu network |
| `http=000 exit=7` | Kết nối thất bại trước khi có status HTTP phù hợp |
| `http=000 exit=28` | Timeout trước khi có status phù hợp |
| `http=200 exit=28` | Có thể đã nhận headers 200, sau đó timeout body |
| `http=504 exit=0` | HTTP response 504 đã nhận, curl không tự coi 5xx là command failure mặc định |
| `http=504 exit=22` | Có HTTP 504 và dùng tùy chọn fail-on-HTTP-status tương ứng |

Curl **exit code không phải HTTP status**. Mã `000` là cách curl hiển thị khi không có mã HTTP phù hợp, không phải `HTTP 000`.

### Lưu body vào file không tự có nghĩa đã hoàn chỉnh

Nếu lệnh bị lỗi giữa chừng, `report.part` có thể vẫn tồn tại với byte tải dở. Đừng đổi tên nó thành `report.pdf` hoặc đánh dấu tác vụ tải thành công chỉ vì file hiện diện trên đĩa.

Một luồng an toàn hơn:

1. Lưu vào file có đuôi tạm `.part`.
2. Kiểm tra **exit code của công cụ** và **HTTP status mong đợi**.
3. Kiểm tra **Content-Type**, độ dài/range/validator nếu hợp đồng yêu cầu.
4. Xác minh **checksum/hash lấy từ nguồn tin cậy** khi cần integrity.
5. Chỉ sau tất cả bước kiểm tra mới **đưa file vào đường dẫn chính thức**.

Dùng `--fail-with-body` khi muốn curl báo exit code nonzero cho HTTP 4xx/5xx mà vẫn giữ body lỗi. Nhưng tùy chọn này **không phát hiện mọi dạng incomplete response**: hãy kết hợp lỗi truyền tải và kiểm tra integrity ứng dụng.

### Đo giai đoạn

```bash
curl -sS -o /dev/null \
  -w 'ttfb=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download} code=%{http_code}\n' \
  'https://files.example.test/reports/42'
```

`time_starttransfer` và `time_total` là mốc tích lũy từ đầu transfer. Nếu TTFB nhanh nhưng total kéo dài hoặc có lỗi sau headers, ưu tiên điều tra **body download/streaming/connection**; không chỉ tăng timeout xử lý DB ở server.

## 17. Tải tiếp file bằng `Range`: phải kiểm tra validator

Khi một file tải được 400 byte trong tổng 1.000 byte rồi ngắt, client có thể muốn tải tiếp thay vì tải lại từ đầu. Với **GET** tới tài nguyên hỗ trợ byte range, HTTP có `Range` và `206 Partial Content`. Tuy nhiên, **không ghép hai lần tải nếu không xác nhận chúng thuộc cùng phiên bản representation**.

Giả sử manifest/server cho biết tài nguyên ban đầu có **strong ETag** `"v7"` và kích thước 1.000 byte. Client đã lưu 400 byte đầu của đúng representation đó, có thể gửi:

```http
GET /reports/42 HTTP/1.1
Host: files.example.test
Range: bytes=400-
If-Range: "v7"
Accept-Encoding: identity
```

Nếu representation vẫn phù hợp validator, server có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "v7"

[600 byte còn lại của cùng representation]
```

Trước khi ghép, client cần kiểm tra:

- Status thật là **`206`**, không phải `200`.
- `Content-Range` bắt đầu tại byte **400**, kết thúc **999** và tổng là **1000** theo hợp đồng.
- Đã nhận đủ **600 byte** của range mới.
- Representation không đổi: dùng **strong ETag** hoặc validator được hợp đồng cho phép; `If-Range` thường yêu cầu strong validator phù hợp.
- Encoding/byte representation giống nhau giữa phần cũ và mới.
- Có hash tổng từ nguồn tin cậy thì kiểm tra sau khi ghép.

### Nếu server trả `200 OK` thì sao?

Server có thể **không hỗ trợ Range**, bỏ qua Range, hoặc `If-Range` không còn khớp nên gửi **toàn bộ representation mới** với `200 OK`. Khi đó client **không được append body `200` vào file cũ**; phải bắt đầu lại/tạo file mới để tránh trộn hai phiên bản.

### Nếu server trả `416 Range Not Satisfiable`?

`416` có thể xuất hiện nếu range không hợp lệ hoặc ngoài độ dài representation hiện tại. Cần kiểm tra `Content-Range` và metadata hiện tại, không tự diễn giải rằng file cũ đã tải hoàn chỉnh.

### Content coding ảnh hưởng Range

Byte ranges áp dụng cho **selected representation**, gồm content coding nếu có. Với response gzip và body tự động giải nén, số byte “đã nhận” của ứng dụng có thể không khớp offset của representation đã encode. Để resume an toàn, phải thống nhất **byte representation và coding**. Trong ví dụ tải file thường chọn `Accept-Encoding: identity` và giữ hợp đồng nhất quán, nhưng server vẫn có thể thay đổi representation hoặc bỏ qua preference; luôn kiểm tra response thực tế.

### `curl -C -` có đủ an toàn không?

Curl có hỗ trợ tiếp tục tải bằng `-C -` khi server hỗ trợ. Nhưng **lệnh resume tự động không thay thế bước xác minh validator/Content-Range và file integrity**. Đừng append vô điều kiện khi file trên server có thể đã thay đổi.

## 18. File integrity: đủ byte chưa chắc đúng dữ liệu

Có ít nhất ba mức xác minh:

| Mức | Kiểm tra | Giới hạn |
|---|---|---|
| **HTTP message completeness** | Framing, `Content-Length`/chunked/end-of-stream hợp lệ | Không chứng minh representation đúng nội dung mong đợi |
| **Representation validity** | PDF parser, JSON parser/schema, gzip trailer/checksum | Có thể hợp cú pháp nhưng sai phiên bản/nội dung |
| **Content integrity/authenticity theo hợp đồng** | Hash/chữ ký số/ETag + nguồn tin cậy phù hợp | Hash chỉ đáng tin khi chính giá trị kỳ vọng được xác thực |

Nếu máy chủ gửi đủ 1.000 byte **nhưng đó là file phiên bản khác**, HTTP framing vẫn hoàn chỉnh. Cần validator/manifest/hash để phát hiện sai nội dung theo nghiệp vụ.

### Hash phải đến từ nguồn đáng tin cậy

Nếu ứng dụng tải file và **cùng một kênh không đáng tin** cung cấp cả file lẫn hash giả, so khớp hash không chứng minh dữ liệu chính xác theo nguồn dự định. Hash chống biến đổi ngẫu nhiên và kiểm tra nhất quán khi **giá trị hash được bảo vệ bởi hợp đồng/nguồn tin cậy**; yêu cầu xác thực nguồn mạnh hơn có thể cần chữ ký số/hệ thống cấp phát manifest an toàn.

### Không công bố file nửa chừng

Tốt nhất lưu vào file tạm:

```text
report.pdf.part  ← đang tải, có thể không hoàn chỉnh
       │
       ├─ HTTP status đúng?
       ├─ Framing/end-of-stream đúng?
       ├─ Content-Type và size hợp lệ?
       ├─ Hash/validator đúng?
       └─ YES → rename/commit thành report.pdf
```

Với hệ thống lưu trữ và database, có thể cần **atomic move/transactional state** để tránh người đọc thấy file dở. Đừng cập nhật trạng thái `COMPLETED` trước khi xác minh nội dung.

## 19. Retry, redirect và kết quả POST không chắc chắn

Một response bị cắt có thể là lỗi tạm thời, nhưng retry không phải lúc nào cũng an toàn.

### Với GET và HEAD

GET/HEAD có ngữ nghĩa **safe/idempotent**, nên retry có thể hợp lý khi lỗi transport tạm thời và còn ngân sách. Tuy nhiên:

- Giới hạn số attempt, backoff/jitter và rate limit để tránh retry storm.
- Xác minh file/representation khi tải lại hoặc resume.
- Tính cả **redirect, DNS/TLS mới, body transfer** vào overall deadline.
- Không trộn byte từ các response khác phiên bản.
- Cache/conditional requests như `304` và `If-None-Match` cần xử lý đúng semantics.

### Với POST, PATCH và các thao tác có tác dụng phụ

Một client gửi:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999}
```

Server có thể đã ghi nhận thanh toán, rồi response `201 Created` bị reset trong lúc truyền. Client thấy lỗi I/O nhưng **không thể chắc chắn thanh toán thất bại**.

Không tự retry POST để “sửa connection reset”. Cần:

- Idempotency key **được server triển khai thật**;
- Tra cứu giao dịch theo identifier;
- Đối soát kết quả sau timeout;
- Mô hình trạng thái rõ ràng `PENDING/CONFIRMED/FAILED` và quy tắc phát lại.

**Cancellation không phải rollback.** Việc đóng connection/stream từ browser không thể đảo ngược giao dịch đã commit.

### Retry sau `502`/`504` cũng cần thận trọng

Một proxy có thể tạo `502`/`504` sau khi upstream đã xử lý tác dụng phụ, chỉ vì không nhận response đúng cách. Do đó các status này **không chứng minh request chưa tới backend**.

### Deadline chung

```text
Operation budget: 3000 ms
Attempt 1:        1800 ms rồi reset
Backoff:           200 ms
Remaining:        1000 ms trước safety margin
Attempt 2:        <= phần còn lại, không cấp lại 3000 ms
```

Nếu không đủ thời gian để hoàn tất request/response, đừng thử thêm chỉ để tạo thêm tải. Trong cùng tiến trình, đo elapsed bằng `System.nanoTime()` (Java) hoặc `performance.now()` (JavaScript), không dựa hoàn toàn vào đồng hồ tường để tính khoảng thời gian.

## 20. Timeout, reset, `408`, `502` và `504`: phân biệt tín hiệu

| Tín hiệu | Bản chất | Chỉ ra điều gì? |
|---|---|---|
| Local `HttpTimeoutException` / Abort | Exception/hủy phía gọi | Caller không hoàn thành đúng deadline |
| TCP `ECONNRESET`/`SocketException` | Lỗi transport | Connection bị reset, không tự có HTTP status |
| HTTP/2 `RST_STREAM` | Stream-level signal | Một stream bị hủy/reset, không phải HTTP status |
| QUIC `RESET_STREAM` | Transport stream signal | Stream QUIC bị reset, không tự là status |
| HTTP `408 Request Timeout` | HTTP response | Server không nhận request message hoàn chỉnh đúng hạn |
| HTTP `502 Bad Gateway` | HTTP response | Gateway nhận phản hồi không hợp lệ từ upstream theo HTTP semantics |
| HTTP `504 Gateway Timeout` | HTTP response | Gateway không nhận upstream response cần thiết đúng hạn |
| HTTP `200` + incomplete body | Status đã nhận + lỗi body | Không đủ dữ liệu để tuyên bố response hoàn chỉnh |
| `curl exit 18` | Công cụ báo partial transfer | Thường không nhận đủ nội dung theo framing/metadata |

**Không tự gán HTTP 504 cho mọi connection reset**. Nếu client bị reset trước khi nhận response, không có một HTTP status để đọc. Nếu đã nhận `200` trước reset, status đã nhận vẫn là `200` nhưng body lỗi. Nếu gateway tạo response `502`/`504` trước khi gửi headers, đó mới là HTTP error response thực.

## 21. Tracing và log: tìm đúng bên đóng kết nối

Sơ đồ nhiều hop:

```text
Browser --HTTPS--> CDN --HTTPS--> Gateway --HTTPS--> Orders
           A               B                C
```

Nếu browser thấy `Connection reset`, không biết ngay reset xảy ra trên A, B hay C. Có thể:

- Browser mất mạng;
- CDN cắt connection vì idle/size limit;
- Gateway upstream timeout rồi cắt downstream stream;
- Orders crash/restart hoặc hủy stream;
- Browser đã abort trước vì deadline; gateway/server ghi lỗi write.

Cần ghép theo **trace ID/request ID**, timestamp và trạng thái từng hop.

### Một log có ích

```text
operation=downloadReport
method=GET
route=/reports/{id}
hop=gateway-to-orders
http_version=HTTP_2
response_headers_received=true
upstream_status=200
body_complete=false
bytes_expected=1000000
bytes_received=300000
failure_stage=response_body_read
failure_kind=upstream_stream_reset
elapsed_ms=350
trace_id=...
```

Đây là **schema log minh họa**, không phải HTTP headers. Một số thông tin như `bytes_expected` chỉ có khi hợp đồng/framing công bố độ dài; nếu không biết, nên ghi `unknown` thay vì tự đoán.

### Những metric đáng theo dõi

| Metric | Giúp chẩn đoán |
|---|---|
| `response_headers_received` / `http_status` | Có response HTTP thật chưa? |
| `body_complete` | Stream/framing đã kết thúc đúng chưa? |
| `bytes_sent` / `bytes_received` | Dữ liệu mất ở chiều nào, đã nhận bao nhiêu |
| `content_length` / `content_encoding` | Representation có byte length rõ không; có nén không |
| `tcp_reset` / `stream_reset` / `tls_error` | Lỗi ở transport/stream/security |
| `client_abort` / `upstream_timeout` | Bên nào ngừng chờ |
| `connection_reuse` / `protocol` | HTTP/1.1, HTTP/2, HTTP/3, connection mới hay cũ |
| `time_to_first_byte` / `total_duration` | Lỗi trước headers hay trong body |
| `retry_attempt` / `redirect_count` | Có vòng lặp/phát lại request không |
| `backend_commit_state` | Tác dụng phụ đã xảy ra chưa |

**Không cộng thẳng thời gian của các span lồng nhau** (client total, gateway, handler, DB). Sử dụng waterfall/critical path để thấy sự kiện nào đến trước reset. Log an toàn: tránh lưu token, cookie, Authorization, full URL có secret hoặc raw body nhạy cảm.

### Tìm lỗi ở chiều nào?

| Gateway log | Gợi ý cần kiểm tra |
|---|---|
| `upstream prematurely closed connection` | Origin/transport trước khi response hoàn chỉnh |
| `client prematurely closed connection` | Client abort, mạng downstream hoặc deadline |
| `upstream timed out while reading response` | Upstream read idle/response wait theo proxy |
| `send() failed: broken pipe` | Bên nhận ngừng nhận hoặc connection lỗi khi gửi |
| `status=499` (NGINX-specific) | Mã log phi chuẩn thường liên quan client đóng trước hoàn tất |

Các chuỗi log trên là **ví dụ thường gặp**, không phải từ khóa chuẩn toàn ngành. Kiểm tra đúng product/version/cấu hình để xác nhận ý nghĩa.

## 22. Kiểm thử lỗi truyền tải có kiểm soát

Không thử nghiệm reset, slow stream hoặc làm rơi packet trên hệ thống production của bên khác. Dùng môi trường dev/staging, loopback hoặc proxy test được phép.

| Ca thử | Cách dựng tình huống | Điều cần xác minh |
|---|---|---|
| **A. Content-Length thiếu** | Raw server công bố 100 byte rồi gửi 5 byte | Client báo incomplete dù status 200 |
| **B. Chunked thiếu kết thúc** | Server dừng trước chunk `0` | HTTP parser không chấp nhận message hoàn chỉnh |
| **C. Close-delimited body bị đóng** | Server đóng sớm khi không có độ dài công bố | Có thể không phát hiện qua framing; cần checksum/contract |
| **D. TCP RST** | Network test tool cho reset connection | Exception transport, không tự status 500 |
| **E. HTTP/2 RST_STREAM** | Test proxy reset một stream | Stream hỏng, connection khác có thể tiếp tục |
| **F. HTTP/3 QUIC reset** | Test QUIC stream abort | Không tự biến thành HTTP 504 |
| **G. gzip thiếu trailer** | Body gzip bị cắt | Decompress/integrity error |
| **H. Truncated JSON** | Kết nối đóng giữa JSON token | Lỗi stream và/hoặc parser |
| **I. Proxy đã chuyển status 200** | Upstream ngắt sau headers | Không thể đổi status đã gửi thành 502 |
| **J. Proxy phát hiện lỗi trước headers** | Upstream reset trước response | Có thể trả 502/504 theo policy |
| **K. Client hủy tải chậm** | Caller deadline ngắn | Server có thể log broken pipe/abort |
| **L. Resume bằng Range** | File đổi ETag sau lần tải đầu | Server trả 200 hoặc validator mismatch; không append sai |
| **M. GET retry** | Lỗi tạm, remaining deadline còn | Bounded retry/backoff, không duplicate file |
| **N. POST commit rồi reset** | Server ghi giao dịch rồi ngắt response | Không retry mù, tra cứu/idempotency |
| **O. HTTP 204/304/HEAD** | Response đúng ngữ nghĩa không có body | Không nhầm “body rỗng” thành incomplete |

### Quy trình kiểm chứng 7 bước

1. Xác định **URL, method, protocol, proxy** và điểm kết thúc nghiệp vụ.
2. Ghi **HTTP status thực** nếu có, tách khỏi exception/exit code.
3. Kiểm tra **HTTP framing và stream completion** trước JSON parser.
4. Đo byte thực nhận và so với **độ dài được công bố hợp lệ**, lưu ý content coding.
5. Đối chiếu **client/gateway/origin logs** để tìm hop và chiều reset.
6. Với file/response cần tính toàn vẹn, xác minh **validator/hash và cùng phiên bản representation**.
7. Chỉ retry khi **idempotency, remaining deadline và retry quota** cho phép; giữ trạng thái incomplete rõ ràng.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Coi `200 OK` là file tải xong | File partial được lưu như complete | Kiểm tra body completion và integrity |
| Coi TCP FIN luôn là HTTP thành công | Có thể thiếu byte theo `Content-Length` | Đọc đúng framing |
| Coi mọi TCP RST là HTTP `500` | Không có status HTTP thật | Phân biệt transport và response |
| Coi HTTP/2 `RST_STREAM` là HTTP 504 | Mất nguyên nhân stream-level | Log riêng stream reset/status |
| Coi chunk đầu tiên là full response | Thiếu chunk cuối/terminator | Đọc tới framing hoàn chỉnh |
| Đọc gzip partial rồi parse JSON ngay | Lỗi parse che nguyên nhân I/O | Kiểm tra content decoding |
| So `Content-Length` nén với JS byte giải nén | Báo mismatch giả | Xác định representation mỗi số đo |
| Ghi file chính ngay khi bắt đầu tải | Người dùng thấy file hỏng | Ghi `.part` rồi verify/commit |
| Resume `206` mà bỏ qua ETag/Content-Range | Ghép các phiên bản khác nhau | Strong validator và range validation |
| Append body `200` sau request Range | File nhân đôi/nhầm phiên bản | Restart tải từ đầu nếu server trả 200 |
| Retry POST sau reset | Tạo thanh toán/đơn trùng | Idempotency/đối soát |
| Chỉ tăng timeout khi thấy reset | Không sửa framing/network/stream | Tracing và root-cause |
| Không kiểm tra byte limit | Response lớn gây cạn RAM | Streaming/size/resource limits |
| Cho rằng HTTP 204 body rỗng là lỗi | Xử lý sai status | Xem status/method trước parse |
| Gộp mọi lỗi thành “JSON malformed” | Che mất upstream reset | Giữ cause chain và stage |
| Suy lỗi origin chỉ từ browser error | Có thể lỗi CDN/gateway/client | Trace nhiều hop |

## 24. Bài tập tự kiểm tra

**Câu 1.** Client nhận HTTP `200 OK` và `Content-Length: 1000`, nhưng stream chỉ gửi 400 byte rồi EOF. Đây có phải response hoàn chỉnh không?

**Đáp án:** Không. Thiếu 600 byte so với framing. Phải coi body không hoàn chỉnh dù status là 200.

**Câu 2.** TCP FIN có luôn mang nghĩa HTTP response thành công không?

**Đáp án:** Không. FIN chỉ báo kết thúc chiều gửi TCP. HTTP body vẫn có thể thiếu theo `Content-Length` hoặc thiếu chunk kết thúc.

**Câu 3.** TCP RST có phải HTTP status `500` không?

**Đáp án:** Không. TCP RST là tín hiệu transport, không phải HTTP response status.

**Câu 4.** HTTP/2 `RST_STREAM` có luôn đóng toàn bộ TCP/TLS connection không?

**Đáp án:** Không. Nó có thể hủy một stream trong khi các stream khác trên connection tiếp tục, tùy nguyên nhân.

**Câu 5.** Trong HTTP/3, lỗi `RESET_STREAM` có đồng nghĩa HTTP `504 Gateway Timeout` không?

**Đáp án:** Không. QUIC stream reset thuộc tầng transport/stream; 504 chỉ tồn tại nếu có HTTP response 504 thực sự.

**Câu 6.** Response chunked đã nhận một chunk dữ liệu nhưng chưa nhận chunk cuối `0`. Có thể tuyên bố body hoàn chỉnh không?

**Đáp án:** Không. Cần framing chunked đúng, kể cả chunk kết thúc và phần trailer hợp lệ.

**Câu 7.** HTTP/1.1 close-delimited response kết thúc bằng connection close. Có luôn phát hiện được server cắt body sớm không?

**Đáp án:** Không. Nếu không có độ dài/framing/validator độc lập, việc đóng connection có thể không phân biệt được hoàn tất và bị cắt.

**Câu 8.** Response `204 No Content` không có body. Đây có phải lỗi incomplete body không?

**Đáp án:** Không. `204` theo ngữ nghĩa không có response body.

**Câu 9.** Browser đã nhận `Response` với `status=200`, rồi `response.arrayBuffer()` reject. Có được hiển thị “Tải xong” không?

**Đáp án:** Không. Nhận headers/status chưa đủ; body có thể bị lỗi khi tải.

**Câu 10.** `curl` báo `http=200 exit=18`. Tín hiệu nào cho thấy lỗi?

**Đáp án:** HTTP status 200 đã tới, nhưng curl exit 18 thường báo partial transfer. Phải coi file chưa được xác minh hoàn chỉnh.

**Câu 11.** Một gateway đã chuyển `200 OK` và 100 byte body xuống browser rồi upstream reset. Nó có thể thay status ấy thành `502` trong cùng response không?

**Đáp án:** Không. Status đã gửi không thể đổi hồi tố; browser có thể nhận stream reset/body truncated.

**Câu 12.** Server trả `Content-Encoding: gzip`, `Content-Length: 300`. JavaScript Fetch cung cấp 1200 byte đã giải nén. Có thể kết luận server khai sai `Content-Length` không?

**Đáp án:** Không. `Content-Length` có thể mô tả byte nén, còn Fetch cung cấp byte đã giải nén. Không so trực tiếp hai số ở hai representation khác nhau.

**Câu 13.** Khi resume file bằng Range từ byte 400, server trả `200 OK` với toàn file. Có được append `200` body vào file đã có 400 byte không?

**Đáp án:** Không. Cần bắt đầu lại/ghi đè vào file mới, không ghép full body vào partial cũ.

**Câu 14.** Response `206` trả `Content-Range: bytes 400-999/1000`. Phần body hợp lệ phải có bao nhiêu byte?

**Đáp án:** 600 byte, vì dãy từ 400 đến 999 bao gồm 600 vị trí.

**Câu 15.** File tải đủ byte theo HTTP framing nhưng SHA-256 không khớp hash đáng tin. Có được công bố file hợp lệ không?

**Đáp án:** Không. Framing hoàn chỉnh không chứng minh content integrity theo hợp đồng.

**Câu 16.** Sau `POST /payments`, response `201` bị reset và client không biết kết quả. Có thể POST lại ngay không?

**Đáp án:** Không tự động. Server có thể đã commit. Cần idempotency key được hỗ trợ hoặc tra cứu/đối soát.

**Câu 17.** Server log `Broken pipe` khi gửi body sau 3 giây. Có chắc server là nơi đầu tiên gây lỗi không?

**Đáp án:** Không. Client có thể đã timeout/hủy trước đó, khiến server ghi tiếp thất bại. Cần timeline nhiều hop.

**Câu 18.** Lỗi transport trước response có tự tạo HTTP `504` phía client không?

**Đáp án:** Không. 504 phải là status thực sự được gửi bởi thành phần HTTP đang đóng vai trò gateway/proxy.

**Câu 19.** `304 Not Modified` không có JSON body mới. Có phải server cắt body giữa chừng không?

**Đáp án:** Không. `304` được thiết kế cho conditional request/cache và không mang representation body mới.

**Câu 20.** Vì sao lưu file vào `.part` trước khi đổi tên chính thức là hữu ích?

**Đáp án:** Nó tránh hiển thị file chưa hoàn chỉnh như kết quả thành công; chỉ commit/rename sau khi HTTP transfer và integrity/schema checks đạt.

## Ghi nhớ

- **HTTP status không đồng nghĩa body hoàn chỉnh.** `200` có thể đã đến trước khi stream reset, EOF sớm hoặc timeout khi đọc.
- **TCP FIN/RST**, **HTTP/2 `RST_STREAM`**, **QUIC `RESET_STREAM`** và **HTTP status 502/504** là những tín hiệu khác tầng, không thay thế nhau.
- HTTP/1.1 cần kiểm tra **`Content-Length` hoặc chunked terminator**; close-delimited response có giới hạn phát hiện việc bị cắt. HTTP/2/3 dùng stream/end-of-stream semantics riêng.
- **Gzip/JSON/PDF** có tính hợp lệ và kiểm tra integrity **bổ sung** ngoài transport framing; với gzip, phân biệt byte nén và byte sau giải nén.
- **Không công bố file tải dở.** Dùng file tạm, xác minh byte/range/validator/hash và chỉ commit khi hoàn chỉnh.
- **Resume chỉ an toàn khi cùng representation.** Kiểm tra `206`, `Content-Range`, strong `ETag`/`If-Range` và xử lý `200` như tải lại từ đầu.
- **Reset hoặc timeout không chứng minh server chưa commit.** Retry có giới hạn và xét idempotency, đặc biệt với POST tạo đơn/thanh toán.
- Khi debug, giữ **status đã nhận, body completeness, lỗi I/O, byte counts, hop và trace ID** để tìm đúng nơi sự cố.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: representation, Content-Length, range requests, status và idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1: message framing, incomplete messages và chunked](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: streams, RST_STREAM và GOAWAY](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC transport: streams và reset](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9111 — HTTP Caching, conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 1952 — GZIP file format](https://www.rfc-editor.org/rfc/rfc1952.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — ReadableStream](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream)
- [MDN — Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests)
- [curl — Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage: --continue-at / --fail-with-body / --max-time](https://curl.se/docs/manpage.html)
- [NGINX — ngx_http_proxy_module (buffering và timeouts)](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
