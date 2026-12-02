# Expect: 100-continue, chấp nhận gửi nội dung và phản hồi từ chối sớm

## 1. Bài toán: tại sao không gửi ngay một request body vài gigabyte?

Giả sử client Java muốn tải tệp hóa đơn lên API:

```http
POST /v1/invoices/import HTTP/1.1
Host: api.shop.example
Authorization: Bearer <token>
Content-Type: application/octet-stream
Content-Length: 50000000

[50.000.000 byte nội dung tệp]
```

Nếu token đã hết hạn hoặc server từ chối tệp lớn hơn giới hạn, việc chuyển **50 MB** trước khi biết bị từ chối là lãng phí băng thông, thời gian và tài nguyên. Có trường hợp server chỉ cần xem **request line và initial headers** để từ chối, không phải đọc body.

HTTP hỗ trợ cơ chế **`Expect: 100-continue`**: client có thể **gửi headers trước**, chờ server báo **`100 Continue`** để khuyến khích bắt đầu gửi body, hoặc nhận **final response** từ chối sớm.

Ví dụ thành công:

```text
Client  → Server: request line + headers, Expect: 100-continue
Server  → Client: HTTP/1.1 100 Continue
Client  → Server: request body bytes
Server  → Client: HTTP/1.1 201 Created + final response
```

Ví dụ từ chối sớm:

```text
Client  → Server: request line + headers, Expect: 100-continue
Server  → Client: HTTP/1.1 413 Content Too Large
Client  : không cần tiếp tục upload body (nếu chưa gửi)
```

**Đừng hiểu nhầm:** `100 Continue` **không phải** xác nhận nghiệp vụ thành công, không thay `201 Created`/`200 OK` và không bảo đảm body cuối cùng được chấp nhận. Nó chỉ là một **informational response** liên quan đến việc tiếp tục gửi request content.

Bài này thuộc chương **Truyền nội dung** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module hướng tới hiểu đầy đủ hành trình HTTP request–response qua URL, method, status, headers, body, phiên bản và kết nối; đồng thời phân tích cache, redirect, content negotiation và các lỗi truyền tải để tích hợp client–server đúng ngữ nghĩa.

### Kết quả học tập

Sau bài, người học có thể:

1. Giải thích chính xác `Expect: 100-continue`, `100 Continue` và final responses khác nhau thế nào.
2. Mô tả state machine giữa client–server khi nhận `100`, final `401`/`413`/`417`, timeout hoặc lỗi connection.
3. Xác định các kiểm tra server có thể làm **trước body** và những kiểm tra chỉ làm được **sau body**.
4. Hiểu lý do client không được chờ `100` vô hạn, và vì sao không có bảo đảm tiết kiệm upload trong mọi topology.
5. Áp dụng trong HTTP/1.1, HTTP/2, HTTP/3; phân biệt với TLS handshake, CORS preflight, `103 Early Hints` và `101 Switching Protocols`.
6. Nhận diện ảnh hưởng của Content-Length/chunked, content coding, proxy buffering, keep-alive và connection cancellation.
7. Thử với Java 11+ `HttpClient.expectContinue(true)`, Java `ServerSocket` cục bộ và `curl`.
8. Thiết kế retry/idempotency, timeout, logging và kiểm thử phù hợp cho upload lớn.

## 2. Đặt Expect vào đúng chỗ trong hành trình HTTP

Một HTTP exchange vẫn có request và response như thường lệ. `Expect: 100-continue` chỉ thêm một **giai đoạn phối hợp trước khi gửi request body**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: POST /v1/invoices/import + headers + Expect: 100-continue
    Note over S: Kiểm tra đủ thông tin có sẵn trong headers
    S-->>C: 100 Continue (informational)
    C->>S: Request body, có thể gửi tăng dần
    Note over S: Đọc đủ body, decode, validate, xử lý nghiệp vụ
    S-->>C: 201 Created + final response
    Note over C,S: 100 không thay thế final response
```

**Ba thời điểm cần phân biệt:**

- **Trước khi nhận body:** kiểm tra method, route, headers, authentication và giới hạn khai báo *nếu đủ thông tin*.
- **Sau `100 Continue`:** client có thể bắt đầu truyền body; server vẫn phải đọc đúng framing, giới hạn bytes và xác thực nội dung.
- **Sau khi xử lý body:** final response diễn đạt kết quả thực tế; có thể là thành công hoặc lỗi.

Đôi khi server tạo **final response ngay**, không có `100`. Đôi khi client bắt đầu gửi body sau thời hạn chờ mà **chưa nhận `100`**. Các trạng thái này là một phần của thiết kế, không tự là lỗi giao thức.

## 3. Không dùng Expect: request body bình thường được gửi thế nào?

Không có Expect, client thường gửi headers rồi body liên tiếp trên connection:

```text
POST request headers
<empty line CRLF>
body bytes ............... body end
                         ↑
                    server trả final response
```

Server có thể **phản hồi sớm** ngay cả khi client không gửi Expect, nhưng có khả năng nhiều body bytes đã được đặt vào socket buffer hoặc đang trên đường truyền trước khi client nhìn thấy phản hồi từ chối. Client và server cũng có thể đọc/ghi **đồng thời** tùy HTTP library, proxy và connection.

| Cách làm | Điểm mạnh | Điểm hạn chế |
|---|---|---|
| Gửi headers + body ngay | Ít thêm một lượt chờ, tốt cho body nhỏ | Có thể upload lãng phí nếu từ chối dựa trên headers |
| `Expect: 100-continue` và chờ phản hồi ngắn | Có cơ hội tránh body lớn khi server từ chối sớm | Có thể thêm RTT/latency, cần timeout và hỗ trợ đúng các hop |
| Metadata/preflight API riêng theo hợp đồng | Có thể xác thực policy và tạo upload session sớm | Thêm API state, không thay integrity/security của upload thực |

**Từ khóa quan trọng:** Expect là một **cơ hội tối ưu**, không phải bảo đảm client sẽ không gửi byte body nào trước final response.

## 4. Cú pháp cơ bản trong HTTP/1.1

Client có thể gửi:

```http
POST /v1/invoices/import HTTP/1.1
Host: api.shop.example
Authorization: Bearer demo-token
Content-Type: application/octet-stream
Content-Length: 50000000
Expect: 100-continue

```

Chú ý: dòng trống sau headers chính là dấu kết thúc **header section**, **chưa chứa 50 MB body**. Client có thể tạm chờ.

Server chấp nhận giai đoạn truyền nội dung:

```http
HTTP/1.1 100 Continue

```

Sau đó client gửi đúng các body bytes theo framing đã khai và server tạo **final response**, ví dụ:

```http
HTTP/1.1 201 Created
Location: /v1/invoices/imports/I-42
Content-Type: application/json
Content-Length: 26

{"jobId":"I-42","ok":true}
```

**Các giá trị business trong ví dụ là minh họa.** Body ASCII `{"jobId":"I-42","ok":true}` có đúng **26 byte**; khi triển khai, server phải tính lại CL cho *chính xác bytes* của body thực, không lấy con số 26 làm giá trị mặc định cho mọi response.

### Điều KHÔNG xảy ra

- `100 Continue` **không có response content**, không phải một JSON body trung gian.
- `100` không tạo một resource, không phải `201` và không phải “HTTP success cuối cùng”.
- Client **không gửi một request thứ hai** sau `100`; nó tiếp tục gửi **body của cùng request**.
- Server không được dùng `100` để thay việc kiểm tra size/format/content trong lúc upload.

## 5. `100 Continue` là informational response; final response mới kết thúc exchange

Trong HTTP status code semantics, **`1xx`** là các phản hồi thông tin. Chúng có thể xuất hiện **trước** final response, và không có response body riêng.

| Status | Loại | Mục đích |
|---|---|---|
| `100 Continue` | Informational | Báo client có thể tiếp tục gửi request content |
| `101 Switching Protocols` | Informational với ngữ nghĩa riêng | Chuyển giao thức theo điều kiện tương ứng, **không** là permission gửi upload |
| `102 Processing` | Informational, dùng trong một số ngữ cảnh | Báo request đang được xử lý, **không** thay `100` |
| `103 Early Hints` | Informational | Đưa gợi ý headers sớm (ví dụ preloading), **không** xác nhận body được chấp nhận |
| `200 OK` | Final success | Kết quả HTTP cuối thành công theo method |
| `201 Created` | Final success | Resource mới được tạo theo semantics |
| `401 Unauthorized` | Final client error | Cần/thiếu thông tin xác thực hợp lệ |
| `413 Content Too Large` | Final client error | Server không chấp nhận content vượt giới hạn |
| `417 Expectation Failed` | Final client error | Expectation được khai báo không thể được đáp ứng |

Thông thường khi quan sát bằng HTTP clients mức cao, code chỉ nhận **final status**; `100` đã được xử lý nội bộ. Vì thế **không thấy `100` trong `response.statusCode()` không có nghĩa server chưa từng gửi nó**.

### Một exchange có thể có nhiều 1xx

Một số stack/proxy có thể phát nhiều informational responses trong quá trình giao tiếp. Client phải xử lý chúng theo từng ngữ nghĩa và **tiếp tục đọc tới final response**. Tuy nhiên không được giả định một thứ tự 1xx tùy tiện hay gửi chúng sau final status.

## 6. Từ chối sớm: final `401`, `413`, `417` đến trước body

Giả sử ngay từ headers, server xác định request không được chấp nhận:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: POST headers + Expect: 100-continue + Content-Length: 50000000
    Note over S: Xác thực thất bại hoặc declared size vượt giới hạn
    S-->>C: Final 401 hoặc 413
    Note over C: Nếu chưa gửi body, bỏ qua phần upload không cần thiết
    Note over S: Đóng hoặc xử lý connection an toàn
```

Tại thời điểm nhận final response, client **không cần chờ một `100 Continue` nữa**. Nếu body chưa gửi, client có thể không gửi body; nếu đã gửi một phần, nó cần dừng/hủy upload theo API và version tương ứng.

| Điều server biết từ headers | Final response có thể phù hợp | Chú ý |
|---|---|---|
| Token không có/không hợp lệ | `401 Unauthorized` kèm authentication challenge thích hợp | Không đọc body lớn chỉ để biết token sai |
| Có credentials nhưng không được phép | `403 Forbidden` | Quyết định policy, không đồng nghĩa Expect lỗi |
| Declared CL vượt giới hạn | `413 Content Too Large` | Body cũng phải được giới hạn khi streaming; CL có thể thiếu hoặc giả |
| Media type không hỗ trợ | `415 Unsupported Media Type` | Không nhầm với response `406` |
| Header/request malformed | `400 Bad Request` | Từ chối theo cú pháp/quy tắc |
| Expectation không thể đáp ứng | `417 Expectation Failed` | Không dùng thay 401/413 một cách máy móc |
| Route không tồn tại hoặc method không hỗ trợ | `404` / `405` theo tình huống | Có thể được xác định trước body |

**Không hứa “zero byte upload”**: client có thể chủ động không chờ, body đang trên đường, proxy có thể buffer, hoặc server chưa kịp trả final. Giá trị của Expect là **giảm khả năng gửi lãng phí**, không đảm bảo về vật lý.

## 7. Phân biệt “cho gửi body” với “chấp nhận dữ liệu nghiệp vụ”

Khi server gửi `100 Continue`, nó thường mới biết request headers **chưa bị từ chối ở thời điểm đó**. Nội dung thực tế có thể bị lỗi sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Headers + Expect
    S-->>C: 100 Continue
    C->>S: JSON bytes
    Note over S: Kiểm tra UTF-8 / JSON / schema / business rules
    S-->>C: 422 Unprocessable Content
    Note over C: Request đã gửi, nhưng nghiệp vụ bị từ chối
```

### Vì sao `100` không thể bảo đảm `201`?

Server **chưa biết**:

- JSON có đúng cú pháp và schema hay không.
- Body có đủ bytes theo CL/chunked/H2/H3 framing không.
- Gzip/br nếu dùng có giải nén hợp lệ không.
- File có virus/format cấm hay không nếu ứng dụng kiểm tra.
- Database transaction cuối cùng có commit không.

**Các bước kiểm tra sau body vẫn cần thiết.** Một server vội phát `100` không được coi như đã bảo đảm file hợp lệ hoặc user đã được phép tạo resource bất kể dữ liệu thực tế.

## 8. State machine phía client: chờ có giới hạn rồi quyết định

```mermaid
flowchart TD
    A["Tạo request có content + Expect: 100-continue"] --> B["Gửi initial headers"]
    B --> C{"Điều gì đến trước?"}
    C -- "100 Continue" --> D["Bắt đầu/tiếp tục gửi body"]
    C -- "Final response" --> E["Không cần gửi thêm body nếu chưa gửi; xử lý final"]
    C -- "Hết thời gian chờ ngắn" --> F["Có thể gửi body theo policy/client"]
    C -- "Connection error" --> G["Báo lỗi, phân loại retry/uncertain outcome"]
    F --> D
    D --> H{"Body và final response"}
    H -- "Final success" --> I["Xác minh final body/business state"]
    H -- "Final error" --> J["Dừng/hủy body, giải phóng resources"]
    H -- "Timeout/reset" --> G
```

**Không được chờ vô hạn** để nhận `100`: server cũ, intermediary hoặc một implementation bất thường có thể không phát informational response. Sau một khoảng đợi nhất định, client có thể bắt đầu gửi body theo chính sách hợp lệ, hoặc từ bỏ request theo deadline.

### Hai đồng hồ cần thiết

1. **Khoảng chờ `100`**: thường tương đối ngắn; chỉ là giai đoạn trước body.
2. **Deadline tổng request/upload/response**: giới hạn thời gian toàn operation và các bước IO.

Đừng đặt cả hai thành cùng một giá trị rồi nhầm “chưa thấy `100`” là “server thất bại nghiệp vụ”. Thời hạn chờ `100`, request timeout và network timeout có ý nghĩa khác nhau.

## 9. Server không phản hồi `100` ngay: chuyện gì xảy ra?

Một số servers/intermediaries có thể đọc body ngay hoặc không hỗ trợ hoàn chỉnh cơ chế Expect. Một client hợp lệ **không nên tự khóa vô hạn** chỉ để chờ tín hiệu.

Các kết quả khả dĩ:

- Server gửi final response sớm mà không có `100`.
- Client hết khoảng chờ `100` rồi gửi body; server tiếp tục xử lý bình thường.
- Server/connection đóng hoặc reset khi client đang chờ/gửi.
- Proxy buffer request, làm server origin không thấy trình tự chính xác phía client.

### Tình huống chờ lẫn nhau

Nếu client nhất quyết đợi `100` mãi, còn server chỉ gửi final sau khi đọc hết body, cả hai có thể **đứng chờ**. Cách tránh là **client có timeout riêng cho Expect** và server/gateway xử lý Expect đúng quy tắc của HTTP.

### Việc server “im lặng” có lỗi không?

Không thể kết luận chỉ bằng một log dòng. Cần xem server đã phát final response chưa, proxy có giữ thông điệp không, client có đang chờ với timeout không, và body đã bắt đầu truyền chưa. Đánh giá tính tuân thủ phải theo protocol/version/hop cụ thể.

## 10. Khi nào nên bật Expect và khi nào không?

| Bối cảnh | Có đáng cân nhắc? | Lý do |
|---|---|---|
| Upload tệp lớn qua WAN/mạng di động | **Có** | Có cơ hội tránh gửi MB/GB nếu bị từ chối dựa trên headers |
| API upload yêu cầu token/ACL/declared size rõ ràng | **Có** | Server có thể kiểm tra trước khi đọc body |
| POST JSON 200 byte | **Thường không cần** | Chờ thêm có thể tốn hơn gửi body |
| GET thông thường, không có request body | **Không** | Không có body đáng chờ để gửi |
| Stream body lớn nhưng không biết size trước | **Có thể** | Có thể dùng chunked H1/H2–3 streaming, vẫn cần giới hạn |
| Request payload nằm sát backend rất nhanh | **Cần đo** | RTT chờ có thể lớn hơn bandwidth tiết kiệm |
| Proxy/API gateway không tương thích | **Cần kiểm thử/fallback** | Có thể chặn/không forward đúng 1xx hoặc buffer body |
| Upload vào object storage có signed URL/session | **Tùy API** | Expect không thay signed URL/size validation/commit flow |

**Không có một ngưỡng kích thước toàn cầu** để luôn bật. Hãy đo traffic thực: tỷ lệ request bị từ chối sớm, bytes upload tránh được, RTT, P95/P99 latency và khả năng các HTTP clients sử dụng.

## 11. `417 Expectation Failed`: khi kỳ vọng không thể được đáp ứng

`Expect` là request header field biểu thị **expectations** của client. Kỳ vọng được chuẩn hóa và sử dụng phổ biến là `100-continue`.

Nếu server không thể đáp ứng expectation, `417 Expectation Failed` có thể phù hợp:

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Expect: some-unknown-feature
Content-Length: 100

```

```http
HTTP/1.1 417 Expectation Failed
Content-Length: 0
Connection: close

```

Đây là ví dụ để phân biệt semantics, **không** phải gợi ý phát minh thêm expectation token ngoài chuẩn cho ứng dụng thực tế.

### Không lạm dụng 417

- Token xác thực sai → xem `401` hoặc `403` theo hợp đồng.
- Body vượt giới hạn → xem `413 Content Too Large`.
- Media type request không hỗ trợ → `415 Unsupported Media Type`.
- JSON/schema không hợp lệ sau khi đã nhận body → status theo validation contract, có thể `400` hoặc `422`.
- Server thật sự không xử lý được expectation → `417`.

**Lưu ý:** một client có thể quyết định retry request **không có Expect** sau `417` trong những trường hợp phù hợp. Với method không idempotent, việc retry phải tuân thủ hợp đồng và chính sách an toàn; không tự biến một `POST` thành hai nghiệp vụ.

## 12. `Content-Length` và `Transfer-Encoding: chunked` có vai trò độc lập với Expect

`Expect: 100-continue` **không quyết định body dài bao nhiêu** và **không phải transfer framing**. Với HTTP/1.1:

| Header tình huống | Ý nghĩa |
|---|---|
| `Content-Length: 50000000` | Body dự kiến đúng 50.000.000 **octets**, nếu CL áp dụng hợp lệ |
| `Transfer-Encoding: chunked` | Chia H1 request body thành các chunks và last chunk; không cần biết trước tổng bytes |
| `Expect: 100-continue` | Client muốn cơ hội nhận tín hiệu trước khi gửi body |
| `Content-Encoding: gzip` | Request representation đã gzip; server phải decode khi hỗ trợ |
| `Content-Type: application/json` | Media type của content, không mô tả transfer framing |

**Không gửi đồng thời CL và TE** trong cùng một HTTP/1.1 request do sender tạo. Nếu thấy cả hai, đây là **message framing không hợp lệ và nguy hiểm**, không được chữa bằng cách thêm Expect.

### Với Content-Length

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Content-Type: application/octet-stream
Content-Length: 1200000
Expect: 100-continue

```

Sau `100` (hoặc khi policy client cho phép bắt đầu), client phải gửi **đúng số bytes** nếu hoàn thành request. Nếu gửi mới 500.000/1.200.000 byte rồi kết nối mất, upload **chưa hoàn chỉnh**.

### Với H1 chunked

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Transfer-Encoding: chunked
Content-Type: application/octet-stream
Expect: 100-continue

```

Sau giai đoạn Expect, body có thể truyền thành các chunks. Receiver cần đọc **last chunk và trailer section end** hợp lệ. Một request chunked chưa có last chunk không trở thành hợp lệ chỉ vì server đã gửi `100 Continue`.

### Không dùng Expect khi không có content

Request không có body như GET đọc tài nguyên thông thường **không có lý do** dùng `Expect: 100-continue`. Theo HTTP semantics, client **không được** tạo expectation này trong request không có content. Origin cũng **không được** phát `100 Continue` khi message không có content.

## 13. `Expect` và `Content-Encoding`: kiểm tra trước và sau nén

Giả sử client upload JSON đã gzip:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 45000
Expect: 100-continue

```

Header `Content-Length: 45000` đếm **encoded gzip bytes**, không phải kích thước JSON sau giải nén. Trước body, server có thể đánh giá:

1. User có được phép dùng API import không?
2. `Content-Encoding: gzip` có được endpoint hỗ trợ không?
3. `Content-Type: application/json` có nằm trong loại được phép không?
4. Declared 45 KB gzip có vượt **encoded-body limit** không?

Sau khi cho gửi body, server **vẫn phải**:

1. Xác minh HTTP framing và số bytes thực nhận.
2. Giải nén gzip với giới hạn **decoded bytes, CPU/time và memory**.
3. Decode UTF-8, parse JSON và validate schema.
4. Kiểm tra các điều kiện nghiệp vụ, rồi commit hoặc từ chối.

### Vì sao kiểm tra CL không ngăn decompression bomb?

Một request gzip 45 KB có thể mở rộng thành hàng trăm MB trong một số tình huống. `100 Continue` cho phép bắt đầu truyền, **không phải chứng nhận** body sẽ luôn nằm trong giới hạn sau giải nén.

## 14. Content negotiation khác Expect

HTTP có nhiều header liên quan “mong đợi” hoặc “chấp nhận”, nhưng mỗi field có vai trò riêng:

| Field | Client đang nói điều gì? | Bên nào quyết định? |
|---|---|---|
| `Expect: 100-continue` | Muốn biết có nên bắt đầu gửi request content trước | Server/intermediary xử lý informational/final response |
| `Accept: application/json` | Muốn media type nào ở **response** | Server chọn representation |
| `Accept-Encoding: br, gzip` | Chấp nhận những **response content codings** nào | Server chọn coding được phép |
| `Content-Type: application/json` | Request content được biểu diễn dưới media type nào | Client khai, server kiểm tra |
| `Content-Encoding: gzip` | Request content đã được nén theo coding nào | Client khai, server kiểm tra/giải mã |
| `TE: trailers` | Khả năng xử lý trailing fields theo phiên bản/hop | Không thay Expect |

**Không dùng `Accept-Encoding` để nói “request body đã gzip”** và không dùng `Expect` để nói “response phải là JSON”. Các cơ chế này có thể cùng xuất hiện trong một request nhưng giải quyết vấn đề khác nhau.

## 15. HTTP/2: có thể có `100 Continue` nhưng không có chunked H1

Ngữ nghĩa `Expect: 100-continue` vẫn có ý nghĩa trong HTTP/2. Cách đóng khung request và response đã khác HTTP/1.1:

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS :method=POST, expect=100-continue, content-length=N
    S-->>C: HEADERS :status=100
    C->>S: DATA frames mang request body
    C->>S: END_STREAM phía request
    S-->>C: HEADERS :status=201
    S-->>C: DATA / END_STREAM phía response
```

**Đây là sơ đồ ý nghĩa**, không phải frame dump. Các điểm cần nhớ:

- `100` đi dưới dạng **informational response HEADERS** (pseudo-header `:status: 100`), không phải text status line H1.
- Không có `Transfer-Encoding: chunked` hoặc H1 last chunk `0\\r\\n\\r\\n`.
- DATA frames chứa request body; client và server quản lý end-of-stream theo H2.
- Request stream và response stream trong một exchange có thể phát triển **đan xen**; server có thể gửi final trước khi client gửi xong body.
- Nếu server từ chối sớm, các bên cần xử lý **cancellation/stream reset** và không giả định toàn bộ DATA đã tới.

### Tại sao response `100` không làm kết thúc stream?

`100` chỉ là **interim header block**; final response vẫn phải được gửi sau (trừ khi exchange thất bại vì transport/protocol). Không gửi `END_STREAM` trên response chỉ vì đã phát `100` rồi tuyên bố đã xong.

## 16. HTTP/3: informational HEADERS trên QUIC stream

HTTP/3 sử dụng QUIC và H3 frames, không có HTTP/1.1 chunk framing. Request có thể gửi HEADERS với `expect: 100-continue` và sau đó DATA trên QUIC request stream; server có thể gửi interim HEADERS mang `:status: 100` hoặc final response.

| Tình huống H3 | Diễn giải |
|---|---|
| Client gửi request HEADERS với Expect | Có thể chờ ngắn trước body theo policy |
| Server gửi response HEADERS `:status: 100` | Informational, chưa phải final |
| Server gửi `:status: 413` sớm | Final từ chối; client có thể dừng/hủy phía upload |
| QUIC stream reset | Operation có thể bị cắt, không đồng nghĩa final response hợp lệ |
| Kết thúc QUIC stream hợp lệ | Framing hoàn tất theo version, vẫn cần xác minh business body |
| `Transfer-Encoding: chunked` | **Không sử dụng** trong H3 |

**Sự khác biệt ở tầng transport không làm đổi semantics của `100 Continue`.** H3 không cần TCP FIN để xác định kết thúc của mỗi response, và **không dùng last chunk của H1**.

## 17. Proxy, gateway và CDN: ai thật sự gửi `100 Continue`?

Đường đi có thể là:

```mermaid
flowchart LR
    C["Java client (HTTP/2)"] --> E["Edge / CDN"]
    E --> G["API gateway (HTTP/1.1)"]
    G --> O["Origin service"]
    O --> G
    G --> E
    E --> C
```

Ở mỗi hop, proxy/gateway có thể:

- **Nhận headers trước, kiểm tra policy tại edge** và trả final 401/413 mà **không cần gọi origin**.
- Tạo/forward informational `100` theo quy tắc, rồi chuyển request body.
- **Buffer toàn bộ request body** trước khi forward; origin có thể không nhìn thấy giai đoạn chờ Expect phía client.
- Chuyển HTTP version H2/H3 → H1, quyết định framing mới cho từng hop.
- Từ chối request vì size/authorization/header malformed ở một hop khác với origin.

**Không suy ra server origin đã gửi `100` chỉ vì client nhận một `100`.** Informational response có thể do intermediary phù hợp xử lý/tạo trong chuỗi kết nối. Khi điều tra, cần log **ingress/egress version, hop, time-to-100, source of final status và bytes forwarded**.

### Ví dụ: gateway quyết định từ chối sớm

Client gửi CL 100 MB, policy gateway max 20 MB. Gateway có thể trả `413` trước khi nhận body. Origin sẽ không thấy request. Kết quả này vẫn có thể đúng HTTP semantics và giúp tiết kiệm bandwidth **từ gateway tới origin**, thậm chí tiết kiệm từ client tới gateway nếu client đang chờ.

### Ví dụ: proxy buffering làm mất lợi ích tối ưu

Client gửi body vì không nhận 100 đúng lúc; edge đã nhận đủ 100 MB rồi mới forward tới origin. Dù origin sau đó từ chối theo headers, **đường từ client tới edge vẫn đã truyền dữ liệu**. Nếu sản phẩm cần tối ưu end-to-end, phải kiểm tra **đúng topology sản xuất**, không chỉ thử trực tiếp origin.

## 18. Early final response và HTTP/1.1 keep-alive: không được để lệch message boundary

Giả sử server nhận headers của POST có CL 50 MB, quyết định trả `413` **trước khi đọc body**. Vấn đề tiếp theo là **connection**:

1. Client có thể vẫn gửi một phần body, đặc biệt nếu không chờ `100`.
2. Nếu server trả connection về keep-alive pool như đã sạch, bytes body còn lại có thể bị đọc nhầm thành request kế tiếp.
3. HTTP stack phải xử lý đúng **drain/discard request body** hoặc **đóng connection** tùy protocol và chính sách.

### Hai hướng xử lý ở HTTP/1.1

| Chiến lược | Ưu điểm | Giới hạn |
|---|---|---|
| Từ chối sớm, gửi final và **đóng connection** | Đơn giản, tránh tái dùng connection có unread body | Mất keep-alive, có thể phát sinh reset/broken pipe ở client |
| Tiêu thụ/loại bỏ phần body còn lại rồi mới reuse | Giữ connection nếu hoàn tất framing an toàn | Tốn bandwidth/CPU/timeout; phải giới hạn để tránh DoS |

**Không có quyền tự chọn “đọc lại từ byte bất kỳ” trên cùng H1 connection** nếu framing chưa đồng bộ. Một connection với message framing mâu thuẫn hoặc incomplete không được đưa về pool như thể sạch.

### Với HTTP/2/H3

Các streams được phân định riêng; có thể hủy **request stream** hoặc gửi thông tin dừng nhận body tùy cơ chế phiên bản, không nhất thiết đóng cả connection. Dù vậy, client/server vẫn phải xử lý **stream cancellation và flow control**, không mặc định có thể gửi 413 rồi bỏ mọi state.

## 19. Response từ chối sớm có thể không tới client như một status đẹp

Một origin có thể gửi `413`, nhưng client nhận:

- Final `413` như mong muốn.
- `IOException`/connection reset nếu connection đóng trong lúc client vẫn đang gửi.
- Timeout vì proxy/transport không forward response sớm.
- Một HTTP error do gateway tạo với status khác vì lỗi upstream/connection.

**Từng kết quả không tự chứng minh origin xử lý sai**; phải điều tra cùng request ID và đúng hop. Đừng viết retry logic quy đổi tất cả lỗi socket thành `413` hoặc tất cả timeout thành `504`.

### Tại sao server không bảo đảm giảm băng thông 100%?

Ngay cả khi final response được phát sau request headers, một số body bytes có thể đã được client hoặc intermediary gửi. Ngoài ra, TLS/TCP/QUIC buffers, concurrent send/receive và gateway buffering ảnh hưởng byte count thực trên mỗi chặng.

## 20. Expect không thay authentication, authorization và kiểm soát kích thước

**Kiểm tra trước khi gửi `100`** nên ưu tiên những điều có thể biết từ headers:

- Method, route, phiên bản API, trạng thái bảo trì.
- Authorization headers, token/session validity và quyền truy cập resource.
- `Content-Type`, `Content-Encoding` có hỗ trợ hay không.
- Declared Content-Length nếu có; quota user/project, rate limit và policy upload.
- Các precondition/header constraints theo hợp đồng.

**Kiểm tra sau `100`** vẫn bắt buộc:

- Đọc đủ request body theo framing; thiếu CL byte/chunk terminal/stream end là incomplete.
- Giới hạn **actual encoded bytes**, decoded bytes, line/record size, CPU/time và concurrency.
- Kiểm tra checksum, malware/file signature nếu chính sách yêu cầu.
- Parse JSON/CSV/ZIP theo định dạng đã khai và validate nghiệp vụ.
- Transaction/commit/idempotency và các side effects.

Một attacker hoặc client lỗi có thể khai CL thấp hơn thực tế, body sai format hoặc nén nhỏ nhưng mở rộng cực lớn. **Không có bất kỳ xác minh header sớm nào thay thế việc kiểm tra dữ liệu thực nhận.**

## 21. Đo lợi ích: bytes tránh gửi, RTT thêm và chi phí xử lý

Giả sử file upload **50.000.000 byte** và đường tải lên thực tế **5.000.000 bit/giây**. Nếu server có thể trả `413` chỉ từ headers, lượng thời gian truyền body có khả năng tránh được, trong mô hình mạng lý tưởng, là:

```text
Body bits = 50.000.000 byte × 8 bit/byte = 400.000.000 bit
Transfer time ≈ 400.000.000 / 5.000.000 = 80 giây
```

Nếu cơ chế Expect khiến client đợi khoảng **một RTT** trước khi gửi body, chẳng hạn RTT = 50 ms trong mô hình đơn giản, thì với request sẽ được chấp nhận, nó có thể thêm xấp xỉ 50 ms **trong trường hợp chờ thật sự**.

| Kết quả | Có Expect và server phản hồi kịp | Không chờ Expect |
|---|---|---|
| Upload lớn bị từ chối từ headers | Có thể tránh phần lớn 80 giây truyền trong ví dụ | Có nguy cơ đã truyền nhiều byte trước khi thấy từ chối |
| Upload được chấp nhận | Có thể tốn thêm một lần chờ | Có thể gửi body ngay |
| Upload nhỏ vài trăm byte | Overhead chờ có thể vượt lợi ích | Thường đơn giản hơn |
| Gateway buffer hoặc bỏ 100 | Lợi ích end-to-end giảm | Không chịu đúng loại chờ đó nhưng vẫn có thể bị từ chối muộn |

**Các số là ví dụ tính toán, không phải phép đo hệ thống thật.** RTT, TLS, contention, congestion control, HTTP/2 multiplexing, proxy buffering và client timeout đều có thể làm kết quả khác.

### Metrics cần thu

- `expect_requests_total` và tỷ lệ final **trước body**.
- `expect_wait_ms` từ lúc gửi headers đến `100`, final hoặc hết thời hạn chờ.
- `upload_bytes_attempted`, `upload_bytes_sent`, `upstream_bytes_received`, với **hop và tầng byte** rõ.
- `early_reject_count_by_status` (401/403/413/415/417...).
- P50/P95/P99 tổng upload duration, first response latency, cancellation/reset rate.
- CPU và RAM do buffer/reject ở gateway.

Không dùng “số bytes file trên đĩa” làm số bytes TCP thực sự; content encoding, framing, TLS và retries có thể thay đổi số đo.

## 22. Java 11+ HttpClient: bật `expectContinue(true)` đúng API

Java `java.net.http.HttpRequest.Builder` hỗ trợ `expectContinue(true)`. Ví dụ tối giản gọi server localhost ở phần thực hành phía sau:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ExpectContinueClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        byte[] payload = "hello world!"
            .getBytes(StandardCharsets.UTF_8); // 12 ASCII bytes.

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8114/accept"))
            .timeout(Duration.ofSeconds(12))
            .header("Content-Type", "text/plain; charset=utf-8")
            .expectContinue(true)
            .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final HTTP status: " +
            response.statusCode());
        System.out.println("Final response body: " +
            response.body());
    }
}
```

### Những điều cần biết

1. `expectContinue(true)` thể hiện kỳ vọng ở **request builder**; đừng tự thêm đồng thời header Expect qua nhiều lớp hoặc viết raw text body để tạo informational response.
2. `BodyPublishers.ofByteArray(...)` cho HTTP stack biết content bytes và có thể tạo framing/Content-Length phù hợp.
3. `client.send(...)` với `ofString()` trả về **final HTTP response**. `100` có thể được stack xử lý tự động, không phải object final `HttpResponse` mà code in ra.
4. Nếu request bị từ chối từ headers, implementation có thể không cần subscribe/tiêu thụ publisher body; **đừng lấy đó làm bảo đảm mọi phiên bản/client gửi 0 byte**.
5. `.timeout(...)` là thời hạn request do thư viện quản lý, **không nhất thiết là cấu hình riêng cho khoảng chờ `100`**. Cần đọc tài liệu runtime nếu muốn kiểm soát chính xác giai đoạn này.

### Đổi endpoint để quan sát final sớm

Trong môi trường demo, đổi URL sang `/deny401` hoặc `/deny413` rồi chạy lại. Server sẽ gửi final response sớm. Với Java HttpClient, **kết quả quan sát** có thể là final status hoặc lỗi IO trong một số race do connection đóng; đừng hardcode câu chữ exception như hành vi bất biến của mọi JDK.

## 23. Java BodyPublisher: upload lớn không nên buffer toàn RAM

`BodyPublishers.ofByteArray()` là lựa chọn thuận tiện cho body nhỏ. Với file lớn, dùng publisher streaming hoặc file-based:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;

public class ExpectContinueFileUpload {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("sample-upload.bin"); // Tệp thử do người học tạo.
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/files"))
            .timeout(Duration.ofMinutes(5))
            .expectContinue(true)
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofFile(file))
            .build();
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println("Final HTTP status: " +
            response.statusCode());
    }
}
```

**Đây là mã minh họa API**, không phải lệnh gửi lên một server đang hoạt động: `api.example.test` là hostname giả cho tài liệu, còn `sample-upload.bin` cần được chuẩn bị trong môi trường riêng nếu thực hành. Không cần tạo file này trong repository bài học.

### Lợi ích và giới hạn

- `ofFile` không cần đọc toàn bộ file vào một `byte[]` trước khi tạo request.
- File cần tồn tại, có quyền đọc và không bị thay đổi bất ngờ trong lúc gửi.
- Với body streaming **không biết trước độ dài**, framing có thể khác: H1 dùng chunked khi phù hợp, H2/H3 dùng DATA/stream end.
- Sau `100`, server **vẫn có thể** từ chối trong lúc đọc body hoặc sau khi validate.
- Cần chính sách **retry**: một stream/file publisher có thể không replay an toàn nếu nguồn thay đổi, một POST có side effects cũng có thể đã commit dù response bị mất.
- Đừng biến `Expect` thành cách vượt authentication, quota, size limits hoặc yêu cầu checksum.

## 24. Java ServerSocket trên localhost: mô phỏng các nhánh `100` và từ chối sớm

Để quan sát chính xác thứ tự **initial request headers → optional 100 → body → final**, dùng một server HTTP/1.1 rất nhỏ chỉ phục vụ **môi trường học riêng** trên `127.0.0.1:8114`.

Các endpoint:

| Path | Server quyết định từ headers | Sau body | Kỳ vọng |
|---|---|---|---|
| `/accept` | Gửi `100` nếu có Expect hợp lệ và body dự kiến | Đọc đủ bytes, trả `200` với số bytes | Thấy provisional và final |
| `/deny401` | `401 Unauthorized` ngay | Không đọc body | Client có cơ hội ngừng upload |
| `/deny413` | `413 Content Too Large` ngay | Không đọc body | Từ chối sớm giả lập policy |
| `/reject-after-body` | Gửi `100` nếu phù hợp | Đọc body rồi trả `422` để minh họa validation cuối | `100` không bảo đảm success |
| Unknown Expect token | `417 Expectation Failed` | Không đọc body | Phân biệt expectation lỗi |

### Mã Java tự chứa

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class ExpectContinueDemoServer {
    private static final int PORT = 8114;
    private static final int MAX_HEADERS = 16 * 1024;
    private static final long MAX_BODY = 1024 * 1024;

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                PORT, 16, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening: http://127.0.0.1:" + PORT);
            while (true) { // Ctrl+C để dừng local demo.
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(6000);
                    handle(socket);
                } catch (Exception error) {
                    System.err.println("Demo connection: " +
                        error.getClass().getSimpleName());
                }
            }
        }
    }

    private static void handle(Socket socket) throws Exception {
        InputStream in = socket.getInputStream();
        OutputStream out = socket.getOutputStream();
        String block = new String(readHeaders(in),
            StandardCharsets.ISO_8859_1);
        String[] lines = block.split("\\r\\n");
        String[] start = lines[0].split(" ");
        if (start.length < 3) {
            reply(out, 400, "Bad Request", "");
            return;
        }

        String method = start[0];
        String path = start[1];
        String expect = "";
        String length = null;
        boolean transferEncoding = false;

        for (int i = 1; i < lines.length; i++) {
            int colon = lines[i].indexOf(':');
            if (colon < 1) continue; // Demo: không phải HTTP parser production.
            String name = lines[i].substring(0, colon)
                .toLowerCase(Locale.ROOT);
            String value = lines[i].substring(colon + 1).trim();
            if (name.equals("expect")) expect = value;
            if (name.equals("transfer-encoding")) {
                transferEncoding = true;
            }
            if (name.equals("content-length")) {
                if (length != null) {
                    reply(out, 400, "Bad Request", "");
                    return;
                }
                length = value;
            }
        }

        if (!"POST".equals(method)) {
            reply(out, 405, "Method Not Allowed", "");
            return;
        }
        if (!expect.isEmpty() &&
                !expect.equalsIgnoreCase("100-continue")) {
            reply(out, 417, "Expectation Failed", "");
            return;
        }
        if (path.equals("/deny401")) {
            // Hàm reply bên dưới tự thêm WWW-Authenticate.
            reply(out, 401, "Unauthorized", "");
            return;
        }
        if (path.equals("/deny413")) {
            reply(out, 413, "Content Too Large", "");
            return;
        }
        if (!path.equals("/accept") &&
                !path.equals("/reject-after-body")) {
            reply(out, 404, "Not Found", "");
            return;
        }
        // Demo chỉ hỗ trợ CL để đọc body; production hỗ trợ H1 chunked.
        if (transferEncoding) {
            reply(out, 501, "Not Implemented", "");
            return;
        }
        if (length == null) {
            reply(out, 411, "Length Required", "");
            return;
        }

        long expected;
        try {
            expected = Long.parseLong(length);
        } catch (NumberFormatException error) {
            reply(out, 400, "Bad Request", "");
            return;
        }
        if (expected < 0) {
            reply(out, 400, "Bad Request", "");
            return;
        }
        if (expected > MAX_BODY) {
            reply(out, 413, "Content Too Large", "");
            return;
        }
        if (expected == 0) {
            reply(out, 400, "Bad Request", "");
            return; // Không phát 100 cho request không có content.
        }

        if (expect.equalsIgnoreCase("100-continue")) {
            writeAscii(out, "HTTP/1.1 100 Continue\r\n\r\n");
            out.flush();
        }

        // Đọc đúng số byte được công bố. Chỉ đếm, không lưu file.
        byte[] buffer = new byte[4096];
        long remaining = expected;
        while (remaining > 0) {
            int count = in.read(buffer, 0,
                (int) Math.min(buffer.length, remaining));
            if (count < 0) {
                throw new IOException("Premature EOF in request body");
            }
            remaining -= count;
        }

        if (path.equals("/reject-after-body")) {
            reply(out, 422, "Unprocessable Content", "");
        } else {
            reply(out, 200, "OK",
                "{\"receivedBytes\":" + expected + "}");
        }
    }

    // Đọc headers chính xác tới CRLFCRLF, không đọc trước body.
    private static byte[] readHeaders(InputStream in)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] end = {13, 10, 13, 10};
        int matched = 0;
        while (bytes.size() < MAX_HEADERS) {
            int b = in.read();
            if (b < 0) throw new IOException("EOF in headers");
            bytes.write(b);
            matched = b == end[matched]
                ? matched + 1 : (b == 13 ? 1 : 0);
            if (matched == end.length) return bytes.toByteArray();
        }
        throw new IOException("Headers too large");
    }

    private static void reply(OutputStream out, int code,
            String reason, String text) throws IOException {
        byte[] body = text.getBytes(StandardCharsets.UTF_8);
        String challenge = code == 401
            ? "\r\nWWW-Authenticate: Bearer realm=\"demo\"" : "";
        writeAscii(out, "HTTP/1.1 " + code + " " + reason +
            "\r\nContent-Type: application/json; charset=utf-8" +
            challenge +
            "\r\nContent-Length: " + body.length +
            "\r\nConnection: close\r\n\r\n");
        out.write(body);
        out.flush();
    }

    private static void writeAscii(OutputStream out, String value)
            throws IOException {
        out.write(value.getBytes(StandardCharsets.US_ASCII));
    }
}
```

### Giới hạn không thể bỏ qua của server này

- Chỉ lắng nghe **loopback `127.0.0.1:8114`**, dùng một request/connection, đóng socket sau mỗi lần xử lý.
- **Không phải HTTP parser production**: không xử lý đầy đủ H1 grammar, authentication, duplicate fields phức tạp, request target validation, chunked uploads, concurrency hoặc TLS.
- `/deny401` mô phỏng early rejection và kèm `WWW-Authenticate: Bearer realm="demo"`; đây vẫn **không phải cơ chế auth thật**. Production cần xác thực và challenge phù hợp.
- `/deny413` luôn từ chối để dễ quan sát, không dựa vào kích thước; ở nhánh khác server giới hạn 1 MiB.
- `/reject-after-body` cố trả `422` sau khi đọc đủ body để chỉ ra `100` không bảo đảm thành công; nó **không parse JSON hay thực hiện validation thật**.
- Dùng `Connection: close` để tránh tái sử dụng connection có body chưa đọc sau final sớm.
- Server có thể thấy reset/broken pipe vì client đang gửi body khi bị từ chối; đây là một race cần xử lý trong môi trường thật.

**Không chạy server thô này trên mạng công khai, không dùng với dữ liệu thực/credentials thật.** Sử dụng HTTP server/gateway framework đã được harden cho production.

## 25. `curl`: tự quan sát request headers, `100` và final response

Khi chạy server ở mục 24 bằng JDK trong môi trường test:

```bash
javac ExpectContinueDemoServer.java
java ExpectContinueDemoServer
```

Ở terminal khác, thử một body ASCII **12 byte**:

```bash
# Thành công: thấy 100 Continue rồi final 200.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept

# Early final 401 trước khi đọc body.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/deny401

# Early final 413 trước khi đọc body.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/deny413

# Server phát 100, nhận body, rồi final 422.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/reject-after-body

# Expectation không hỗ trợ → 417.
curl --http1.1 -v \
  -H 'Expect: unknown-demo-expectation' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept
```

**Các lệnh chỉ gọi localhost do bạn kiểm soát**, không cần tạo file test trong project. Body `hello world!` là **12 ASCII bytes**; với `--data-binary`, curl dùng đúng dữ liệu này (không áp dụng form encoding kiểu `-d`).

### Điều cần tìm trong trace của `curl -v`

Các mốc dễ thấy (cách in có thể khác phiên bản):

```text
> POST /accept HTTP/1.1
> Host: 127.0.0.1:8114
> Content-Length: 12
> Expect: 100-continue
>
< HTTP/1.1 100 Continue
<
... request body được gửi ...
< HTTP/1.1 200 OK
< Content-Length: ...
```

Đây là **trace khái niệm đã lược bỏ các dòng khác**, không cam kết chính xác một transcript. `curl -v` có thể in các thông tin tiến độ như upload hoàn tất hoặc stopped upload. Quan sát quan trọng nhất là **thứ tự của interim/final so với việc bắt đầu gửi body**.

### Cấu hình thời gian chờ 100 của curl

curl có cờ:

```bash
curl --http1.1 -v --expect100-timeout 2 \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept
```

`--expect100-timeout 2` đặt thời gian chờ **tối đa khoảng 2 giây** cho cơ chế 100-continue trước khi tiếp tục gửi body theo behavior của curl. Nó **không thay tổng deadline** của toàn transfer; cần kết hợp các timeout khác theo chính sách, chẳng hạn `--max-time`. Giá trị mặc định có thể phụ thuộc phiên bản/cách dùng curl; **không suy một giá trị chung cho mọi hệ thống**.

### Quan sát khi KHÔNG dùng Expect

```bash
curl --http1.1 -v \
  -H 'Expect:' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept
```

Trong curl, `-H 'Expect:'` thường loại header Expect khỏi request, giúp so sánh. Khi không có Expect, body có thể được gửi ngay; server vẫn phải đọc đúng CL rồi mới final.

### PowerShell 5.1

`curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` để gọi curl binary:

```powershell
curl.exe --http1.1 -v -H "Expect: 100-continue" --data-binary "hello world!" http://127.0.0.1:8114/accept
curl.exe --http1.1 -v -H "Expect: 100-continue" --data-binary "hello world!" http://127.0.0.1:8114/deny413
```

**Đừng đưa real Bearer tokens, cookies hoặc dữ liệu riêng tư lên terminal log `-v`.** Các traces này có thể hiển thị headers/metadata nhạy cảm; dùng payload giả ở môi trường được cấp phép.

## 26. Server có thể từ chối sớm bằng `401` nhưng client có thể thấy lỗi connection

Ví dụ `/deny401` gửi final khi chưa đọc body rồi đóng TCP connection. Kết quả phía client không nhất thiết luôn là một đối tượng response gọn gàng:

1. Client gửi headers, đang chờ `100`.
2. Server gửi final `401` và đóng connection.
3. Client có thể nhận `401` trước khi gửi body → tiết kiệm upload.
4. Nhưng nếu client hết timeout chờ rồi đang gửi body, nó có thể gặp **broken pipe/reset**, trong khi server thực sự đã gửi final.

### Xử lý đúng trong client library

- Ưu tiên **final response** nếu HTTP client báo đã nhận hợp lệ.
- Phân loại **socket error** nếu HTTP response không được nhận/không thể đọc.
- Không bịa thêm status code `401`, `413` hoặc `500` khi thực tế không có response hợp lệ.
- Log correlation ID/bytes và kiểm tra server/gateway logs nếu cần biết chính xác status gửi trước khi connection đóng.
- Không tự retry POST có side effect chỉ vì “không thấy status”.

### Cách làm tốt hơn trong production

HTTP server/framework thường quản lý interplay giữa early final response, request body, connection closure và keep-alive. Dùng framework/gateway có xử lý đúng thay vì tự đóng socket với nhiều trạng thái cạnh tranh mà không kiểm tra.

## 27. Browser Fetch không phải công cụ cấu hình `Expect` như Java HttpClient

Browser kiểm soát nhiều request headers. Trong Fetch, **`Expect` là một forbidden request header name đối với JavaScript của trang web**; code không thể dựa vào việc tự đặt header này qua `fetch` để thực hiện 100-continue handshake.

Ví dụ **không dùng trong production**:

```javascript
// KHÔNG dùng: browser Fetch không cho script tự điều khiển
// Expect: 100-continue như một request header bình thường.
fetch("/v1/files", {
  method: "POST",
  headers: { Expect: "100-continue" },
  body: someBytes
});
```

Browser user agent và network stack có thể có các chiến lược riêng, nhưng **JavaScript application không được giả định nó điều khiển chính xác việc chờ/nhận 100**.

### Vậy browser tránh upload vô ích thế nào?

- Validate file size/MIME/name và quyền ở phía client để cải thiện UX, **nhưng server vẫn là nguồn quyết định an ninh**.
- Dùng **metadata endpoint** hoặc tạo **upload session** trước khi chuyển body lớn.
- Server có thể cung cấp signed URL/resumable upload protocol.
- Sử dụng `AbortController` để hủy upload khi người dùng yêu cầu hoặc khi flow phát hiện lỗi.
- Xử lý final response và network error đúng, không suy upload chắc chắn chưa bắt đầu nếu có exception.

Ví dụ metadata phase:

```javascript
async function createAndUpload(file) {
  const begin = await fetch("/v1/uploads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      fileName: file.name,
      size: file.size,
      contentType: file.type
    })
  });
  if (!begin.ok) throw new Error("Create upload failed: " + begin.status);
  const session = await begin.json();

  // session.uploadUrl phải đến từ API tin cậy, có validation
  // và authorization/signed URL policy phù hợp.
  const uploaded = await fetch(session.uploadUrl, {
    method: "PUT",
    body: file
  });
  if (!uploaded.ok) throw new Error("Upload failed: " + uploaded.status);
  return session;
}
```

Đây là **mẫu giao thức ứng dụng**, không phải một API tồn tại sẵn. Server phải validate mọi thông số upload và thực thi giới hạn; bước tạo session không biến upload tiếp theo thành auto-success.

## 28. Đừng nhầm `Expect: 100-continue` với CORS preflight

Hai cơ chế đôi khi đều diễn ra “trước khi gửi request chính”, nhưng hoàn toàn khác:

| Tiêu chí | HTTP Expect / 100 Continue | CORS preflight |
|---|---|---|
| Bên chủ động | HTTP client/stack gửi expectation trong **chính request** có body | Browser gửi **một OPTIONS request riêng** khi CORS cần |
| Mục đích | Cơ hội tránh gửi request content khi server từ chối sớm | Kiểm tra chính sách cross-origin cho request định gửi |
| Request body của exchange chính | Có thể tạm chờ trước body | Request chính chỉ đến sau preflight được chấp thuận |
| Response sớm | `100 Continue` informational hoặc final status | OPTIONS response với CORS policy headers/status |
| Có liên quan đến URL/method/headers? | Có, nhưng để kiểm tra request trước content | Có, nhằm kiểm tra quyền cross-origin của browser |
| Browser JS tự đặt Expect? | Không theo Fetch thông thường | Browser tự quyết định preflight |
| CORS preflight thành công thay authentication? | **Không** | **Không** |

**Không gọi `100 Continue` là một OPTIONS preflight**. Trong H1, `100` là phản hồi trung gian của **chính POST/PUT đang được thực hiện**, không phải một request khác.

## 29. `100 Continue` không phải TLS handshake hoặc TCP ACK

TLS handshake thiết lập kênh mã hóa, TCP ACK xác nhận việc truyền bytes ở tầng transport, còn `100 Continue` là **HTTP response mang semantics ứng dụng/giao thức HTTP**.

```text
DNS / TCP (hoặc QUIC) / TLS
            ↓
HTTP request headers có Expect
            ↓
HTTP 100 Continue hoặc final response
            ↓
HTTP request content (nếu tiếp tục)
            ↓
HTTP final response / body
```

HTTP/2/3 stream framing và TLS/QUIC vận hành bên dưới không biến `100 Continue` thành chứng nhận connection khỏe hay upload đã commit.

### “TCP đã nhận đủ packets” không chứng minh body hợp lệ

Server vẫn phải kiểm tra HTTP Content-Length/chunked/stream end, content coding, file checksum và hợp đồng nghiệp vụ. Transport ACK chỉ là một loại tín hiệu cấp thấp, không phải final HTTP status hoặc xác nhận database.

## 30. 100 Continue và upload bất đồng bộ: không phải cùng một thiết kế

API có thể chọn **upload trực tiếp** hoặc **job/session API** tùy yêu cầu:

### Upload trực tiếp với Expect

```text
POST /v1/files (headers, Expect: 100-continue)
   ↓
100 Continue → gửi body → final 201/4xx/5xx
```

Tốt khi request có thể hoàn tất trong một HTTP exchange và server có kiểm tra headers đủ để từ chối sớm.

### Tạo session, gửi từng phần, rồi commit

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Upload service
    C->>S: POST /v1/uploads (metadata)
    S-->>C: 201 Created + uploadSessionId
    C->>S: PUT chunk 1 theo session
    S-->>C: ACK chunk 1
    C->>S: PUT chunk 2 theo session
    S-->>C: ACK chunk 2
    C->>S: POST /v1/uploads/{id}/complete
    S-->>C: 200/201 với result sau khi verify/commit
```

Mỗi bước cần **API contract riêng**, có thể gồm offset, checksum và expiration. Phù hợp file rất lớn hoặc mạng không ổn định, nhưng **không tự được tạo ra bởi `Expect: 100-continue`**.

### Dùng `202 Accepted` khi server cần xử lý lâu

Server có thể nhận xong upload, trả `202 Accepted` và cung cấp job resource để client kiểm tra tiến độ. `202` là **final HTTP response** của exchange nhận dữ liệu, không đồng nghĩa tác vụ xử lý nền đã hoàn thành. Không nhầm nó với `100 Continue`.

| Cơ chế | Xác nhận gì? |
|---|---|
| `100 Continue` | Cho thấy server/intermediary khuyến khích client tiếp tục **gửi request content** |
| `201 Created` | Final HTTP outcome tạo resource, theo semantics |
| `202 Accepted` | Request được chấp nhận để xử lý, xử lý có thể chưa xong |
| Upload chunk ACK | Chỉ xác nhận chunk theo **giao thức ứng dụng**, không tự bảo đảm file đã commit |
| Complete/commit API | Có thể đánh dấu business result sau khi verify theo contract |

## 31. Retry và idempotency: response lỗi không chứng minh server chưa ghi dữ liệu

Một kịch bản:

1. Client gửi `Expect: 100-continue`.
2. Server gửi `100`, nhận body đủ, commit file/database.
3. Final `201` bị mất do connection reset.
4. Client chỉ thấy `IOException` hoặc timeout.

**Không thể suy “upload không thành công” chỉ vì final response không tới.** Nếu client retry POST tạo mới với ID khác, có thể tạo bản ghi/file trùng.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Storage
    C->>S: POST headers + Expect + Idempotency-Key: K-42
    S-->>C: 100 Continue
    C->>S: Body
    S->>DB: Commit object
    DB-->>S: Commit OK
    S--xC: Final response bị ngắt
    Note over C: Không biết outcome chắc chắn
    C->>S: Lookup result / retry theo contract cùng key
    Note over S: Chống duplicate nếu key được triển khai đúng
```

### Bảng chính sách retry

| Tình huống | Có thể retry? | Điều kiện |
|---|---|---|
| GET/HEAD thất bại trước response | Thường có thể có giới hạn | Deadline, backoff, trạng thái resource |
| PUT có semantics idempotent, server hỗ trợ | Có thể theo hợp đồng | Preconditions, checksum, version |
| POST tạo đơn/file không có idempotency | **Không tự retry mù** | Có thể đã commit |
| POST có idempotency key được server hỗ trợ | Có thể với **cùng key/payload theo contract** | Scope, TTL, concurrency và kết quả đã lưu |
| Upload session/chunks | Có thể resume | Offset/ETag/part ID, dedup |
| Server trả `413` chắc chắn do size | Thường không retry cùng body nguyên trạng | Cần giảm content/đổi hợp đồng |
| Server trả `401` | Sau xác thực lại theo flow | Không lặp vô hạn token sai |
| Server trả `417` | Có thể bỏ Expect nếu policy cho phép | Phải đánh giá side effects trước retry |
| Network reset trước final | Outcome **không chắc chắn** | Lookup/idempotency cần được ưu tiên |

### Idempotency key không tự là một bảo đảm

Tự thêm:

```http
Idempotency-Key: K-42
```

... không có tác dụng nếu server **không nhận diện và quản lý key**. Hợp đồng cần quy định key uniqueness, thời hạn, request equivalence, replay result và xử lý concurrent calls. `Expect: 100-continue` không giải quyết những phần này.

## 32. Server từ chối trong lúc body đang được gửi: trạng thái có thể phức tạp

Server có thể nhận một phần body rồi mới biết phải dừng, ví dụ:

- Số bytes thực vượt quota dù khai CL hợp lệ hoặc dùng streaming/chunked.
- Gzip decompression ratio quá lớn.
- File signature sai dù `Content-Type` khai hợp lệ.
- JSON parser phát hiện lỗi sớm.
- Database/storage đã đầy hoặc service đang bảo trì.

Khi đó server có thể phát **final error response** trước khi client gửi hết body. Tuy nhiên:

1. Một số HTTP clients **không đọc response ngay trong lúc đang upload**, nên final có thể được nhìn thấy muộn.
2. Client có thể đã đẩy bytes vào TLS/socket buffer.
3. Server/gateway cần hủy request body hoặc đọc/loại bỏ an toàn để không phá connection state.
4. Nếu đã tạo partial file/DB state, cần rollback/staging/quarantine.
5. Một HTTP final status **không nói** số bytes body phía client đã gửi, bên nào đã nhận, hay transaction thực sự commit ở thời điểm nào.

### Không gửi final status thứ hai

Nếu server đã gửi final `413` thì không được gửi một final `500` khác cho cùng exchange như thể có hai kết quả HTTP. Nếu xảy ra lỗi socket sau khi phát final, log chúng như sự kiện hậu quả/connection handling, không thay status lịch sử.

## 33. Bài toán kiểm tra headers trước body: có gì thật sự tin được?

Một số thông tin có trong initial headers giúp server ra quyết định sớm, nhưng **header do client khai không phải bằng chứng tuyệt đối**.

| Header/thông tin | Dùng được cho early decision | Phải kiểm tra tiếp |
|---|---|---|
| `Content-Length` | Từ chối nếu declared length vượt quota | Actual bytes, framing, giới hạn thật |
| `Content-Type` | Từ chối loại không được phép | Magic bytes/file signature/schema |
| `Content-Encoding` | Từ chối coding không hỗ trợ | Decoding thành công/decoded limits |
| `Authorization` | Xác thực và authorization sớm | Quyền trên resource và business rules |
| `Host`/authority/route | Chọn vhost và endpoint | Không tin arbitrary routing/Host từ client không chuẩn |
| `If-Match`/ETag | Kiểm tra precondition nếu có dữ liệu hiện tại | Race/concurrency/version handling |
| Declared file metadata | Chọn upload plan, quota | Actual file digest, content consistency |
| `Expect` | Quyết định gửi interim hoặc final | Không bảo đảm mọi body bytes sẽ hợp lệ |

### Cảnh giác Content-Length không có

H1 request có thể dùng `Transfer-Encoding: chunked` khi không biết trước tổng byte length. HTTP/2/3 còn có DATA/stream end. **Không có CL không đồng nghĩa “body size = vô hạn nhưng tin được”.** Server cần giới hạn **actual bytes** trong lúc đọc, kết thúc framing hợp lệ và trả status thích hợp khi vượt chính sách.

### Cảnh giác Content-Length bằng 0

Request không có content không nên gửi `Expect: 100-continue`. Server không được phát `100` cho request không có content; nếu API yêu cầu body mà không có, có thể trả final validation error ngay.

## 34. Log và metric đủ để chẩn đoán Expect trên nhiều hops

Một trace hữu ích cần biết:

```text
request_id
ingress_http_version / egress_http_version
method / route
expect_header_seen
content_length_declared
interim_100_sent_at / received_at
final_status / final_headers_sent_at
upload_body_started_at / body_bytes_received
upstream_body_bytes_forwarded
request_stream_end_reason
origin_transaction_state
client_cancelled / timeout_class
```

### Bảng nguyên nhân từ telemetry

| Quan sát | Cách suy luận có cơ sở |
|---|---|
| Client nhận `413` trước body, upload bytes gần 0 | Early reject đạt mục tiêu |
| Origin thấy 0 bytes nhưng edge nhận toàn body | Edge buffer/forward policy đáng xem |
| Client chờ `100` rồi timeout, origin không thấy Expect | Kiểm tra proxy/header forwarding/config |
| Client thấy `100` và final `422` | Server cho phép gửi content, sau đó từ chối nghiệp vụ |
| Server log `201`, client timeout | Kiểm tra final response path và idempotent retry |
| Client thấy reset khi server gửi 401 sớm | Có thể connection close/race khi body đang gửi |
| H2 stream reset, H1 origin gửi final | Xem translation/cancellation ở gateway |
| Nhiều retry cùng một POST | Kiểm tra idempotency và duplicate effects |

**Không log tokens, cookies, body riêng tư hoặc file raw** chỉ để chứng minh Expect hoạt động. Sử dụng correlation ID, thời điểm, byte count và trạng thái đã tổng hợp. Định nghĩa metric rõ “bytes client đã cố gửi” khác “bytes origin thật sự nhận”.

## 35. Bảo mật: request smuggling, resource exhaustion và Expect

### 35.1. Không nới lỏng HTTP framing vì có Expect

Một HTTP/1.1 message có **CL và TE mâu thuẫn** hoặc duplicated length fields không hợp lệ cần được xử lý an toàn; `Expect: 100-continue` không hợp thức hóa message. Nếu proxy và origin dùng khác quy tắc framing, có rủi ro request desynchronization.

### 35.2. Giới hạn trước và sau body

Thực thi:

- Header size/count và request-line size limits.
- Idle/overall timeouts và connection quotas.
- Encoded/decoded body limits.
- Streaming parser/file size, decompression ratio, record count.
- Rate limits theo user/IP/route khi phù hợp.
- Early reject với 401/403/413/415/417 theo đúng semantics.

### 35.3. Không để chờ `100` thành tài nguyên bị giữ vô hạn

Client chờ vô hạn và server giữ socket/worker chờ body có thể tạo deadlock hoặc resource exhaustion. Dùng timeout ở hai phía, bounded queues, connection limits và cancellation.

### 35.4. Không phụ thuộc body để kiểm tra quyền truy cập nếu có thể kiểm tra sớm

Nếu token/ACL đã rõ từ headers, hãy xác thực trước khi cho phép upload lớn. Tuy vậy, **không** tin các header size/content-type như bằng chứng đủ an toàn cho payload.

### 35.5. Không tin 100 là chứng nhận source

Một 100 informational response có thể được tạo bởi intermediary; authenticity và trust vẫn đến từ cơ chế kết nối, xác thực và hợp đồng nghiệp vụ. **Không dùng 100 để bỏ qua các bước kiểm tra bảo mật hoặc cam kết giao dịch.**

## 36. Khi nào không nên thiết kế upload phụ thuộc hoàn toàn vào Expect?

| Ràng buộc sản phẩm | Hướng kiến trúc phù hợp hơn hoặc bổ sung |
|---|---|
| Browser JS phải kiểm soát pre-upload negotiation | API tạo upload session/metadata endpoint |
| File cực lớn cần resume qua mạng chập chờn | Multipart/chunked application upload có offset/checksum |
| Quá trình xử lý file mất nhiều phút | `202 Accepted` + job resource và trạng thái riêng |
| Cần toàn bộ file trước khi ghi DB | Staging + checksum + commit cuối |
| CDN/proxy không hỗ trợ Expect ổn định | Đổi cấu hình gateway, upload session hoặc direct upload URL |
| Muốn từ chối theo nội dung thực tế thay vì header | Stream bounded, validate sớm, hủy an toàn; Expect chỉ giúp một phần |
| POST không thể retry an toàn | Idempotency contract/status lookup |
| Mobile uplink chậm và tỷ lệ từ chối cao | Thử Expect nếu HTTP client và hạ tầng hỗ trợ, đo bytes tiết kiệm |

**Quyết định thiết kế:** dùng Expect như **một tối ưu hóa của HTTP exchange**, không như thay thế cho API upload workflow, rate limiting, authorization hoặc transaction semantics.

## 37. Quy trình chẩn đoán khi upload bị treo hoặc bị từ chối

Một câu báo lỗi “upload chưa gửi được body” có thể do client đang đợi `100`, server chờ body, proxy buffer, connection reset, authentication fail hoặc thậm chí bug publisher stream.

```mermaid
flowchart TD
    A["Client báo upload chậm, treo, reset hoặc nhận lỗi"] --> B["Xác định HTTP version và hop đang quan sát"]
    B --> C{"Request có content và Expect?"}
    C -- "Không" --> D["Xem flow upload thường: CL/chunked/DATA, network, body source"]
    C -- "Có" --> E["Đã gửi initial headers hợp lệ chưa?"]
    E -- "Chưa" --> F["Kiểm tra DNS/TCP/TLS, request builder, header validation"]
    E -- "Rồi" --> G{"Client nhận phản hồi nào trước?"}
    G -- "100 Continue" --> H["Bắt đầu gửi body, kiểm tra bytes/stream completion"]
    G -- "Final 401/403/413/415/417..." --> I["Dừng hoặc không gửi body; xử lý final và connection"]
    G -- "Hết thời gian chờ Expect" --> J["Client policy có gửi body sau timeout?"]
    G -- "Socket/stream error" --> K["Tách lỗi transport và trạng thái commit chưa rõ"]
    H --> L{"Body đủ và final nhận được?"}
    L -- "Không" --> K
    L -- "Có" --> M["Xác minh final HTTP status và business outcome"]
    J --> N["Kiểm tra server/proxy có nhận bytes, bị buffer hay early reject"]
    N --> L
```

### Bước 1 — Ghi lại initial request và target

Method có body? URL đúng? `Host`/authority, `Content-Length` hoặc H1 chunked phù hợp? Có `Expect: 100-continue` thật trên wire ở **đúng hop** hay chỉ là cấu hình trong application object?

### Bước 2 — Tìm informational/final response

Lỗi thường gặp là chỉ log final HTTP status mà không ghi mốc `100`. Nếu cần nghiên cứu handshake, dùng network tracing/diagnostic HTTP stack phù hợp và dữ liệu giả.

### Bước 3 — Kiểm tra timestamp

Đo lúc headers được gửi, lúc `100`/final tới, lúc body bắt đầu, lúc body end và lúc final completion. Chỉ từ tổng thời gian request **không suy được** đang bị kẹt ở bước Expect hay backend xử lý.

### Bước 4 — Kiểm tra bytes ở từng hop

Nếu client đã gửi 10 MB nhưng origin nhận 0, hãy xem gateway/proxy buffering. Nếu origin trả `413` trước body nhưng client vẫn gửi 50 MB, xem client wait timeout, early final forwarding và network race.

### Bước 5 — Kiểm tra trạng thái nghiệp vụ độc lập

Final response mất không có nghĩa POST chưa commit. Đối với file/đơn hàng, dùng idempotency key hoặc status lookup theo hợp đồng.

### Bước 6 — Chốt remediation

Có thể cần thay timeout, bật early auth tại gateway, sửa forwarding 1xx, cấu hình body buffering, dùng streaming publisher, hoặc đổi sang upload session. **Không sửa bằng cách vô hiệu hóa mọi kiểm tra size/auth.**

## 38. Ma trận kiểm thử của `Expect: 100-continue`

Các tình huống nên thử ở **localhost hoặc môi trường được phép**, có log theo request ID và timeout hữu hạn. Không cần gửi payload malformed vào dịch vụ bên ngoài.

| ID | Tình huống | Kết quả cần khẳng định |
|---|---|---|
| T01 | POST có CL>0, Expect hợp lệ, server gửi 100 | Body bắt đầu/tiếp tục, final response còn phải tới |
| T02 | Server trả 200/201 sau khi nhận đủ body | Final status và business outcome được tách khỏi interim |
| T03 | Server trả 401 trước 100/body | Client có thể tránh upload; final response được xử lý |
| T04 | Server trả 413 dựa CL | Nếu chờ đúng, giảm bytes gửi; không tự retry y nguyên |
| T05 | Server trả 403 dựa quyền user | Không dùng 417 thay cho policy error |
| T06 | Server trả 415 từ Content-Type/Encoding | Body không cần gửi để biết media type/coding không hỗ trợ |
| T07 | Server trả 417 cho expectation không hỗ trợ | Không hiểu thành size/auth failure |
| T08 | Server gửi 100 rồi final 422 | Cho phép gửi ≠ chấp nhận nội dung |
| T09 | Server không gửi 100, không final kịp | Client không chờ vô hạn; policy/timeouts rõ |
| T10 | Client hết expect wait, bắt đầu gửi body | Server vẫn xử lý body đúng framing |
| T11 | Client hủy trong lúc chờ 100 | Cleanup stream/connection, ghi intentional cancellation |
| T12 | Client đã gửi một phần body khi server gửi final | Handle race, không giả định 0 bytes uploaded |
| T13 | H1 early reject rồi keep-alive connection | Phải drain/discard an toàn hoặc close; không parse lệch |
| T14 | H1 request CL lớn hơn bytes thực gửi | Request incomplete, 100 không hợp thức hóa |
| T15 | H1 request chunked có Expect | Nếu support, body kết thúc bằng last chunk đúng |
| T16 | H1 request gửi đồng thời CL và TE | Reject/handle malformed, không để Expect làm bypass |
| T17 | Không có request content nhưng đặt Expect | Client không tạo, server không gửi 100 |
| T18 | H2 request HEADERS có Expect, nhận 100 HEADERS | Không có H1 chunk-size, final response tiếp tục |
| T19 | H2 server trả final sớm rồi request stream bị hủy | Xử lý cancellation/flow control hợp lệ |
| T20 | H3 informational response và final response | H3 HEADERS/QUIC stream, không dùng chunked |
| T21 | Gateway forward/tạo 100, origin chưa thấy request | Ghi đúng hop phát informational |
| T22 | Proxy buffer toàn body trước origin | Đo bytes từng hop, không tuyên bố tiết kiệm end-to-end |
| T23 | Content-Encoding gzip và decoded size vượt giới hạn | Early CL check không thay decoded limit |
| T24 | POST đã commit nhưng final response bị reset | Status lookup/idempotency, không tự tạo duplicate |
| T25 | Browser Fetch cố set Expect | Không trông chờ JavaScript điều khiển forbidden header |
| T26 | CORS preflight OPTIONS xảy ra | Không nhầm CORS với interim 100 cùng POST |
| T27 | Curl có `--expect100-timeout` | Tách thời gian chờ 100 khỏi overall timeout |
| T28 | Body publisher không replay được khi retry | Không replay mù; xác minh source/scope/idempotency |
| T29 | Gateway gửi 504 vì upstream timeout | Chỉ gọi 504 nếu gateway tạo HTTP response đó |
| T30 | Client nhận network error không có status | Không tự gán 400/500/504 nếu chưa có HTTP response |
| T31 | `202 Accepted` sau upload | Job còn chạy; không nhầm với 100 |
| T32 | Request có CL=0 và Expect | Không có body cần tiếp tục; xử lý policy đúng |

### Những assertion vượt ra ngoài `status == 200`

1. Đối với T01, xác minh **interim `100` rồi đến final**, không dừng ở informational status.
2. Đối với T03/T04, so **bytes đã gửi trước final** ở chính hop được đo, không suy từ client library.
3. Đối với T08, final 422 làm operation thất bại dù đã có 100.
4. Đối với T09/T10, có timeout hữu hạn, không deadlock.
5. Đối với T13, connection hỏng/unread body không được reuse như sạch.
6. Đối với T24, không xuất hiện business object trùng sau retry.
7. Đối với T26, chỉ đếm OPTIONS preflight khi browser thật sự gửi, không gọi 100 là OPTIONS.

## 39. Những hiểu lầm thường gặp

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “100 Continue là HTTP success cuối.” | Nó là `1xx` informational | Phải đợi final response |
| “100 nghĩa file hợp lệ.” | Body chưa được nhận/validate đủ | Kiểm tra body và nghiệp vụ sau đó |
| “Client gửi một request thứ hai sau 100.” | Vẫn là cùng HTTP exchange | Chỉ tiếp tục request body |
| “Có Expect thì server bắt buộc gửi 100.” | Có thể gửi final sớm | Ưu tiên final khi đã biết từ chối |
| “Client phải chờ 100 vô hạn.” | Có thể deadlock | Dùng khoảng chờ hữu hạn/deadline |
| “Không nhận 100 là server chắc đã từ chối.” | Client có thể timeout rồi gửi body | Phân biệt 100, final và im lặng |
| “Expect bảo đảm gửi 0 bytes khi bị từ chối.” | Có race, buffering và hop khác nhau | Chỉ là cơ hội giảm bytes |
| “H1 chunked và Expect là một.” | Chunked là framing, Expect là phase phối hợp | Hai cơ chế độc lập |
| “Content-Length có thể bỏ qua sau 100.” | CL tiếp tục xác định body length H1 | Thiếu bytes vẫn incomplete |
| “Gửi đồng thời CL/TE sẽ an toàn nếu có Expect.” | Framing mâu thuẫn vẫn nguy hiểm | Tuân thủ HTTP parser chuẩn |
| “100 nghĩa user đã được authorization.” | 100 không phải chứng nhận auth | Server phải kiểm tra quyền hợp lệ |
| “401/413 phải được gửi sau body.” | Nhiều quyết định dựa headers | Có thể final sớm |
| “Mọi từ chối sớm đều là 417.” | Mỗi status có semantics riêng | Chọn 401/403/413/415/417 theo nguyên nhân |
| “417 nghĩa payload quá lớn.” | 417 là expectation failure | Quá lớn dùng 413 theo tình huống |
| “100 và 103 Early Hints giống nhau.” | 103 chủ yếu hint metadata | Không dùng 103 thay 100 |
| “100 Continue là CORS preflight.” | CORS dùng OPTIONS request riêng | Không lẫn hai cơ chế |
| “TCP ACK xác nhận server nhận body business.” | ACK chỉ xác nhận bytes tầng TCP | HTTP/DB status độc lập |
| “Browser JS đặt `Expect` trực tiếp qua fetch được.” | Expect là forbidden request header | Dùng API session/metadata khi cần |
| “H2/H3 phải gửi H1 chunk-size 0.” | Có DATA/stream framing riêng | Không copy chunked H1 |
| “Proxy chỉ chuyển tiếp 100, không thể ảnh hưởng.” | Intermediary có policy/behavior riêng | Kiểm tra từng hop |
| “Server early reject có thể reuse H1 socket ngay.” | Unread body làm desynchronization | Drain/discard hoặc close an toàn |
| “Nếu response POST mất thì server chưa commit.” | Có thể commit rồi response fail | Idempotency/status lookup |
| “Expect tự hỗ trợ resumable upload.” | Nó không định nghĩa offset/parts | Dùng upload session/Range protocol riêng |
| “Có CL nhỏ tức decoded gzip body an toàn.” | Compression ratio có thể lớn | Giới hạn encoded và decoded bytes |
| “Dùng Expect luôn tăng tốc.” | Có thể thêm một RTT/chờ | Benchmark theo traffic và topology |
| “Có final 201 thì việc xử lý nền chắc xong.” | 201/202/contract khác nhau | Kiểm tra job/business state |

## 40. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — Vai trò cơ bản

Client gửi `Expect: 100-continue`. Điều client mong muốn trước body là gì?

**Đáp án:** Có cơ hội nhận `100 Continue` để bắt đầu gửi body hoặc final response từ chối sớm. Expect không thay framing, auth hoặc final HTTP response.

### Bài 2 — Có `100` rồi đã upload thành công chưa?

Server gửi `HTTP/1.1 100 Continue` rồi client gửi file. Có thể ghi nhận file đã được lưu vĩnh viễn ngay không?

**Đáp án:** Không. Còn cần đọc đủ body, validate content, xử lý nghiệp vụ và final response/commit signal theo hợp đồng.

### Bài 3 — Body 50 MB, token sai

Token xác thực không hợp lệ và server biết điều đó từ headers. Nên trả `401` ngay hay đợi 50 MB?

**Đáp án:** Có thể trả final `401 Unauthorized` sớm với challenge phù hợp, không cần đợi toàn body chỉ để phát hiện token sai.

### Bài 4 — Declared Content-Length lớn

Request `Content-Length: 50000000`, quota chỉ 20 MB. Chỉ từ headers, server có thể trả status nào?

**Đáp án:** `413 Content Too Large` nếu policy từ chối nội dung vượt giới hạn.

### Bài 5 — Server có buộc phát 100 không?

Server đã biết request không được phép và sắp trả `403`. Có cần phát `100` trước?

**Đáp án:** Không. Có thể gửi **final response ngay** nếu đã đủ cơ sở từ chối.

### Bài 6 — Không có response

Client chờ `100` nhưng server không gửi gì. Có được chờ vô hạn?

**Đáp án:** Không. Dùng expect-wait timeout/deadline; client có thể gửi body sau thời gian chờ theo policy hoặc hủy.

### Bài 7 — `417`

Server không hỗ trợ expectation token mà client gửi. Status nào có thể phù hợp?

**Đáp án:** `417 Expectation Failed`. Không dùng nó thay cho lỗi auth hoặc size thông thường.

### Bài 8 — `100` rồi `422`

Server gửi `100`, nhận JSON đủ bytes, nhưng JSON không đáp ứng business rules và trả `422`. Có mâu thuẫn không?

**Đáp án:** Không. `100` chỉ cho biết client có thể gửi body; final `422` mới thể hiện lỗi content theo contract.

### Bài 9 — Phân biệt 100 và 103

`103 Early Hints` có thay `100 Continue` để cho client gửi request body không?

**Đáp án:** Không. `103` dùng ngữ nghĩa hints, còn `100` liên quan việc tiếp tục gửi request content.

### Bài 10 — 100 có body JSON không?

Một `100 Continue` có được coi là response JSON thành công cuối không?

**Đáp án:** Không. 1xx không có response body thông thường và không thay final response.

### Bài 11 — 12 bytes

Payload `hello world!` có bao nhiêu UTF-8 bytes?

**Đáp án:** **12 byte** vì toàn ký tự ASCII. Java/curl demo dùng số này để quan sát CL.

### Bài 12 — Content-Length sau 100

Client khai `Content-Length: 1200000`, server gửi `100`, nhưng client chỉ gửi 500.000 byte rồi đóng. Upload hoàn chỉnh không?

**Đáp án:** Không. Body incomplete theo framing, thiếu **700.000 byte**.

### Bài 13 — Chunked

H1 request có `Transfer-Encoding: chunked` và `Expect: 100-continue`. Sau 100, body kết thúc bằng gì?

**Đáp án:** Last chunk size 0 và trailer section end hợp lệ; không thay bằng connection close tùy ý.

### Bài 14 — H2

HTTP/2 gửi Expect và nhận response `:status: 100`. Có phải lập thêm request mới hoặc gửi H1 chunk-size line không?

**Đáp án:** Không. Gửi request DATA trên stream hiện tại và final response sau; H2 không dùng chunked H1.

### Bài 15 — H3

HTTP/3 có dùng `Transfer-Encoding: chunked` để upload sau 100 không?

**Đáp án:** Không. HTTP/3 dùng DATA frames/QUIC stream framing.

### Bài 16 — Expect và Accept

`Accept-Encoding: gzip` có nghĩa client sẽ gửi request body gzip không?

**Đáp án:** Không. Header này nói về **response coding** client chấp nhận. Request gzip cần content coding thực và `Content-Encoding: gzip`.

### Bài 17 — Gzip bomb

CL request gzip chỉ 50 KB nhưng giải nén thành 500 MB. Kiểm tra CL sớm trước `100` đã đủ bảo vệ không?

**Đáp án:** Không. Cần actual encoded/decoded limits, CPU/memory/time và schema validation khi đọc body.

### Bài 18 — CORS

Browser gửi một OPTIONS preflight trước POST. Có phải cùng cơ chế `100 Continue` không?

**Đáp án:** Không. CORS preflight là một HTTP request riêng do browser tạo, còn `100` là interim response trong exchange POST có body.

### Bài 19 — Browser

JavaScript trang web có thể dùng `fetch(..., {headers:{Expect:"100-continue"}})` để ép HTTP stack chờ 100 theo ý mình không?

**Đáp án:** Không dựa được vào cách đó: `Expect` thuộc forbidden request header names của browser Fetch.

### Bài 20 — Server early reject và keep-alive

Server trả `413` khi chưa đọc request body, rồi ngay lập tức dùng lại H1 socket cho request kế tiếp. Nguy cơ?

**Đáp án:** Unread body bytes có thể bị đọc nhầm thành request mới; phải drain/discard an toàn hoặc đóng connection.

### Bài 21 — Tại sao client vẫn gửi body dù server đã từ chối?

Client đang đợi 100, sau timeout bắt đầu gửi body; cùng lúc final 401 đang tới. Đây có phải lỗi chắc chắn của server?

**Đáp án:** Không thể kết luận ngay. Có race/buffering/timeout, cần xem thứ tự bytes và hành vi từng hop.

### Bài 22 — Lỗi socket sau POST

Server đã commit đơn hàng, nhưng final `201` bị reset. Client thấy IOException. Có nên POST lại với idempotency key mới?

**Đáp án:** Không nên. Cần status lookup hoặc retry với **cùng key theo hợp đồng được server hỗ trợ**, tránh tạo duplicate.

### Bài 23 — Ý nghĩa `202`

API nhận xong file, trả `202 Accepted` cùng job URL. Có phải cùng ý nghĩa với `100`?

**Đáp án:** Không. `202` là final response của operation nhận yêu cầu xử lý, còn job có thể chạy tiếp; `100` chỉ là interim trước body.

### Bài 24 — Proxy buffering

Client thấy 100, upload đủ 100 MB tới CDN nhưng origin chưa nhận gì vì CDN buffer. Có thể nói Expect tiết kiệm 100 MB từ client tới CDN không?

**Đáp án:** Không. Phải đo bytes ở chặng cụ thể; cơ chế có thể giảm bytes chặng khác nhưng không chặng này.

### Bài 25 — Curl timeout

`curl --expect100-timeout 2` có nghĩa toàn HTTP request chỉ được chạy 2 giây?

**Đáp án:** Không. Đây là giới hạn chờ cho giai đoạn Expect; overall transfer deadline cấu hình riêng.

### Bài 26 — No-body

Một request GET không có body có nên tự động gửi `Expect: 100-continue`?

**Đáp án:** Không. Không có content để trì hoãn; client không nên tạo expectation ấy, server không phát 100 khi không có request content.

### Bài 27 — Mixed CL/TE

Request H1 có đồng thời `Content-Length` và `Transfer-Encoding: chunked` nhưng có thêm Expect. Việc có Expect làm request hợp lệ không?

**Đáp án:** Không. Sender không được tạo framing mâu thuẫn; Expect không sửa được ambiguity.

### Bài 28 — Chỉ nhìn final status

Java `HttpClient.send(...ofString())` trả `201`; application không nhìn thấy `100`. Có thể kết luận server chưa gửi informational response không?

**Đáp án:** Không. HTTP client có thể đã xử lý informational response nội bộ.

### Bài 29 — Tối ưu network

Một body 50.000.000 byte ở uplink lý tưởng 5 Mbps mất bao nhiêu giây để gửi **chỉ phần content**, bỏ qua overhead?

**Đáp án:** `50.000.000 × 8 / 5.000.000 = 80` giây. Đây chỉ là mô hình lý tưởng.

### Bài 30 — POST request body có thể bị từ chối sau 100 vì điều gì?

Nêu ít nhất bốn nguyên nhân.

**Đáp án gợi ý:** Body thiếu byte theo framing, JSON/schema sai, file signature không hợp lệ, decoded gzip vượt giới hạn, checksum sai, quota bị đổi, storage/database không commit.

## 41. Checklist thiết kế, triển khai và xử lý `Expect: 100-continue`

1. **Body thực:** request có content đủ lớn để Expect hữu ích không?
2. **Client API:** thư viện có hỗ trợ chính thức `expectContinue(true)` hoặc tương đương, thay vì viết raw headers/body tùy tiện?
3. **Initial headers:** có `Expect: 100-continue` thực trên hop cần kiểm thử không?
4. **Framing H1:** dùng CL hoặc chunked hợp lệ, không gửi đồng thời CL và TE?
5. **Content coding:** `Content-Encoding` có mô tả request bytes thực, và server có hỗ trợ không?
6. **Early auth:** server có xác thực và kiểm tra quyền trước khi đọc body lớn khi có thể?
7. **Early size policy:** khai CL vượt quota có thể bị từ chối 413 từ headers?
8. **Unknown size:** nếu không có CL, server vẫn giới hạn actual bytes khi stream?
9. **`100 Continue`:** interim được gửi trong trường hợp phù hợp, **không** được coi là final success?
10. **Final early:** khi từ chối có lý do, trả 401/403/413/415/417 đúng semantics thay vì phát 100 rồi trì hoãn không cần thiết?
11. **No content:** không tạo/không phản hồi 100-continue cho request không có body?
12. **Client wait:** có timeout hữu hạn riêng cho giai đoạn Expect, tránh deadlock?
13. **Overall deadline:** timeout tổng upload/response có phù hợp network và SLA?
14. **Body publisher:** nguồn dữ liệu có stream được mà không buffer toàn RAM và có cleanup?
15. **Partial upload:** khi client/server cancel giữa body, parser có đánh dấu incomplete đúng không?
16. **After-100 validation:** server còn kiểm tra decoded bytes, file/JSON schema, checksum và business rules?
17. **H1 keep-alive:** early final có drain/discard unread request body hoặc đóng connection an toàn?
18. **H2/H3:** dùng HEADERS/DATA và stream cancellation đúng; không copy H1 chunked sang H2/H3?
19. **Gateway source:** biết 100/final do edge, gateway hay origin tạo ra không?
20. **Proxy buffering:** đã đo thực tế bytes ở client→edge và edge→origin?
21. **Status visibility:** client phân biệt informational 100, final response và network error?
22. **Final error after 100:** có xử lý 422/500/timeout khi body đã gửi không?
23. **Idempotency:** POST/PUT retry theo method và hợp đồng, không tạo duplicate khi final bị mất?
24. **Resume:** nếu upload cần resume, có upload session/offset/checksum riêng, không trông vào Expect?
25. **Browser:** có tránh tự đặt `Expect` qua Fetch và cân nhắc pre-upload metadata API?
26. **CORS:** không nhầm OPTIONS preflight với 100 trong exchange chính?
27. **Security:** kiểm tra header size, connection quota, body size, decompression và timeout dù có Expect?
28. **Metrics:** có đo time-to-100, time-to-final, upload bytes sent/received theo từng hop?
29. **Log hygiene:** không in token, cookie, file private trong curl trace/log?
30. **Tests:** đã thử 100→201, final 401/413 trước body, 100→422, 417, expect timeout, cancel và retry?
31. **Operational fallback:** nếu một intermediary xử lý 1xx không ổn định, client có timeout/fallback an toàn?
32. **Business result:** chỉ công bố upload success sau final outcome và kiểm tra hợp đồng, không chỉ vì 100?

**Điểm cần ghi nhớ:** `Expect: 100-continue` là cơ chế để client **gửi request headers trước**, có cơ hội nhận **`100 Continue`** hoặc **final response từ chối sớm** trước khi phải truyền body lớn. `100` chỉ là informational response; server còn phải đọc đủ body, kiểm tra framing, content coding, giới hạn và nghiệp vụ rồi mới trả final outcome. Client cần **chờ có thời hạn**, xử lý trường hợp server/proxy không phát `100`, không giả định byte upload bằng 0 khi bị từ chối và không retry POST có side effects một cách mù quáng. HTTP/1.1 dùng CL/chunked framing, HTTP/2–3 dùng DATA/stream framing, còn browser Fetch/CORS có những cơ chế riêng. Hãy dùng Expect như **một tối ưu hóa có đo lường**, kết hợp authorization, staging, idempotency, cancellation và fallback thích hợp.
