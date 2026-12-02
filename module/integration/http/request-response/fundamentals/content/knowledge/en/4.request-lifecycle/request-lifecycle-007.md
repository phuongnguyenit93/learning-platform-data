# Tạo phản hồi, truyền nội dung và hoàn tất việc đọc

Trong hành trình HTTP request–response, một request đã tới đúng handler và được xử lý **chưa phải là kết thúc cuộc trao đổi**. Máy chủ cần chuyển kết quả nghiệp vụ thành **HTTP response**: chọn status code, tạo response headers, quyết định có body hay không, mã hóa representation, truyền byte qua kết nối đúng cách. Ở phía client, công việc chỉ thực sự hoàn tất khi đã **nhận đúng response cuối, đọc hết nội dung theo framing và xử lý dữ liệu hoặc lỗi** theo hợp đồng API.

Bài này thuộc chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, liên hệ đầy đủ URL, method, status code, header, body, HTTP/1.1–HTTP/3 và kết nối. Trọng tâm của bài là chặng **tạo phản hồi → truyền nội dung → client hoàn tất việc đọc**; từ đó có thể phân tích cache, redirect, content negotiation, streaming và lỗi truyền tải mà không nhầm một mã `200` với việc tải dữ liệu đã thành công.

Sau khi học, bạn cần:

- Phân biệt **response status**, **headers**, **representation**, **message body/content** và việc **kết thúc message/stream**.
- Giải thích cách server chuyển kết quả thành `200`, `201`, `204`, `206`, `304`, `4xx` hoặc `5xx` theo đúng ý nghĩa.
- Nhận biết phản hồi có/không có body và cách đóng khung trong **HTTP/1.1, HTTP/2, HTTP/3**.
- Đọc response dạng streaming, body nén, body một phần, trailers và cách xác định việc **đã đọc đủ**.
- Phân biệt timeout, response bị cắt, lỗi parse nội dung và HTTP status lỗi; sử dụng `curl` và Java HTTP Client để kiểm tra.

## 1. Một response hoàn chỉnh gồm những gì?

Với HTTP, phía nhận phản hồi không chỉ cần một con số status code. Ở mức logic, response gồm:

1. **Status code**: kết quả HTTP mà server/intermediary công bố, ví dụ `200 OK`, `201 Created`, `404 Not Found`.
2. **Response header fields**: metadata về content, cache, redirect, cookie, chính sách retry, kích thước và các thông tin khác.
3. **Content tùy chọn**: byte của representation (JSON, HTML, text, hình ảnh, file...) hoặc nội dung khác được xác định bởi ngữ nghĩa response.
4. **Tín hiệu kết thúc message** theo HTTP version, cho phép client biết phần content đã được nhận đầy đủ.

Ví dụ HTTP/1.1 được trình bày dễ đọc:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 25

{"id":42,"state":"ready"}
```

Đây là ví dụ với `Content-Length: 25` vì body ASCII thực tế dài đúng 25 byte; để tránh lệch framing, server/framework phải tính độ dài từ byte đã serialize. Dòng ngắt thực tế của HTTP/1.1 là **CRLF**. Trong HTTP/2 và HTTP/3, thông tin tương đương đi bằng **HEADERS và DATA frames**, không có status-line văn bản gửi trên dây.

Một phản hồi có thể do **origin server, reverse proxy, API gateway hoặc cache** tạo. Chỉ nhìn `503`, `304` hoặc `200` không đủ biết tầng nào đã xử lý request.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Gateway / edge
    participant A as Application server
    C->>E: HTTP request
    E->>A: Forward request nếu cần
    A->>A: Xử lý nghiệp vụ và chọn status/representation
    A-->>E: Response headers và content
    E-->>C: Final response headers
    E-->>C: Body chunks/frames nếu có
    Note left of C: Theo framing để biết đã nhận hết
    Note over C,E: Kết thúc response không nhất thiết đóng connection
```

**Phân biệt ba mốc quan trọng:**

- **Server đã tạo response:** ứng dụng đã quyết định status và dữ liệu; có thể chưa truyền gì ra mạng.
- **Client đã nhận status/headers:** có thể bắt đầu kiểm tra media type hoặc xử lý streaming, nhưng body vẫn có thể đang tải.
- **Client đã đọc hoàn tất:** đã thấy dấu kết thúc đúng quy tắc, có đủ byte và đã xử lý/đóng tài nguyên cần thiết. Nếu body bị cắt, kết quả có thể thất bại dù status trước đó là `200`.

## 2. Server chọn status code như thế nào?

Status phản ánh **ngữ nghĩa trao đổi HTTP**, không chỉ một biến `success` của nghiệp vụ. Cùng endpoint có thể tạo status khác nhau theo kết quả, method và điều kiện trong request.

| Tình huống | Status thường gặp | Ý nghĩa đối với client |
| --- | --- | --- |
| Trả representation | `200 OK` | Đọc body nếu method/status cho phép; diễn giải theo headers |
| Tạo tài nguyên thành công | `201 Created` | Có thể kèm `Location` tới tài nguyên vừa tạo |
| Chấp nhận xử lý bất đồng bộ | `202 Accepted` | Không được suy nghiệp vụ nền đã hoàn tất |
| Thành công nhưng không gửi response content | `204 No Content` | Không cố parse một JSON body |
| Trả một phần representation theo Range | `206 Partial Content` | Đọc `Content-Range` và ghép/tiếp tục tải đúng quy tắc |
| Tài nguyên cached vẫn hợp lệ | `304 Not Modified` | Dùng cached representation theo quy tắc validation |
| Request sai cú pháp hoặc metadata | `400 Bad Request` | Sửa request |
| Thiếu hoặc không hợp lệ xác thực | `401 Unauthorized` | Có thể cần xử lý challenge/token |
| Không có quyền | `403 Forbidden` | Không tự coi là lỗi mạng |
| Tài nguyên không tìm thấy | `404 Not Found` | Không nhất thiết origin đã từng có dữ liệu đó |
| Method không được phép | `405 Method Not Allowed` | Đọc `Allow` |
| Trạng thái hoặc tiền điều kiện xung đột | `409 Conflict` / `412 Precondition Failed` | Xem version/ETag và trạng thái nghiệp vụ |
| Vượt giới hạn tốc độ | `429 Too Many Requests` | Đọc `Retry-After` nếu có và áp backoff |
| Lỗi nội bộ phía phục vụ | `500 Internal Server Error` | Có HTTP response lỗi, không phải TLS handshake error |
| Upstream lỗi hoặc không sẵn sàng | `502` / `503` / `504` | Có thể do gateway tạo, cần xem từng hop |

**Không nên luôn trả `200` và nhét `errorCode` vào body** cho mọi lỗi. Điều đó khiến client, cache, proxy và giám sát khó áp đúng ngữ nghĩa chuẩn.

### 2.1. Informational response không kết thúc trao đổi

Trước response cuối, server có thể gửi một hoặc nhiều **1xx informational responses**:

- `100 Continue`: cho phép client tiếp tục gửi request content khi dùng `Expect: 100-continue`.
- `103 Early Hints`: gợi ý sớm về tài nguyên liên quan, không phải kết quả xử lý cuối.
- `101 Switching Protocols`: cơ chế đổi giao thức nhất định trong HTTP/1.1, ví dụ WebSocket handshake theo quy tắc thích hợp.

Khi nhận `100` hoặc `103`, client **chưa hoàn tất** request–response mà vẫn cần chờ final response. Với `101`, cách xử lý tiếp thuộc giao thức được nâng cấp, không nên tự coi đó là body HTTP thông thường.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /page
    S-->>C: 103 Early Hints (Link: preload)
    Note left of C: Gợi ý, chưa có response cuối
    S-->>C: 200 OK + Content-Type: text/html
    S-->>C: HTML body theo nhiều phần
    S-->>C: Tín hiệu kết thúc body/stream
    Note left of C: Chỉ lúc này response body mới hoàn chỉnh
```

### 2.2. Những response không được mang message content

Không phải response nào cũng có body, dù server có dữ liệu có thể biểu diễn tài nguyên:

| Trường hợp | Cách hiểu |
| --- | --- |
| **`HEAD` response** | Chỉ truyền metadata giống như GET tương ứng, **không truyền response content**. `Content-Length` nếu có thể mô tả độ dài content của GET tương ứng. |
| **`1xx` informational** | Không có message content của response cuối. |
| **`204 No Content`** | Kết thúc ở phần headers; không có response content; không được dùng `Content-Length` cho `204`. |
| **`205 Reset Content`** | Không được sinh content; thường chỉ dẫn client reset giao diện/biểu mẫu theo ngữ nghĩa. |
| **`304 Not Modified`** | Không có content; metadata phục vụ cập nhật cached response. Một `Content-Length` chỉ được gửi trong điều kiện cụ thể theo chuẩn. |
| **`2xx` cho CONNECT thông thường** | Thành công của CONNECT thiết lập tunnel; sau headers, byte thuộc tunnel, không phải body HTTP của response đó. |

Với `HEAD`, `204`, `304`, client **không được chờ JSON body** chỉ vì `Content-Type: application/json` hoặc một metadata khác đã xuất hiện. Với `HEAD`/`304`, `Content-Length` nếu được gửi có ý nghĩa theo quy tắc riêng; không lấy nó để đọc số byte content thực trên response.

**`200 OK` có thể có body rỗng** nếu representation thật sự rỗng. Phân biệt response **không được mang content do ngữ nghĩa** với response **có content độ dài bằng 0**.

## 3. Chọn headers trước khi truyền content

Response headers giúp client biết phải xử lý nội dung ra sao, khi nào cache, khi nào chuyển URL hoặc thử lại.

| Header | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Content-Type` | `application/json; charset=utf-8` | Loại representation và charset khi áp dụng |
| `Content-Encoding` | `gzip` | Representation đã được nén theo content coding; client cần giải mã nếu muốn sử dụng dữ liệu gốc |
| `Content-Length` | `1024` | Độ dài body theo byte khi có và hợp lệ; không phải thời lượng truyền |
| `Cache-Control` | `private, max-age=60` | Quy tắc lưu, phạm vi và thời gian sử dụng cache |
| `ETag` | `"orders-v42"` | Validator cho conditional request/cache |
| `Last-Modified` | `Sun, 29 Nov 2026 02:00:00 GMT` | Metadata thời điểm biến đổi được HTTP sử dụng theo định dạng ngày GMT |
| `Vary` | `Accept-Encoding, Accept-Language` | Chỉ các request headers có ảnh hưởng tới representation đã chọn |
| `Location` | `/v1/orders/42` | URI liên quan tạo tài nguyên/redirect, diễn giải theo status |
| `Retry-After` | `120` | Gợi ý khoảng trì hoãn trước khi retry theo status/ngữ nghĩa liên quan |
| `Set-Cookie` | `session=...; HttpOnly; Secure` | Thông tin cookie theo chính sách trình duyệt |
| `Content-Disposition` | `attachment; filename="report.csv"` | Gợi ý xử lý hiển thị/tải file |
| `Content-Range` | `bytes 0-99/1000` | Phạm vi representation trong `206` hoặc phản hồi range phù hợp |

**`Content-Type` khác `Content-Encoding`:** JSON có thể được nén gzip nhưng sau giải mã vẫn là JSON. **`Accept` và `Accept-Encoding` là các request headers** mà server đọc để quyết định phản hồi; client không được suy response content theo riêng giá trị request nếu server đã trả header khác.

### 3.1. Content negotiation và biến thể cache

Giả sử client gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Server có thể chọn JSON bằng tiếng Việt, mã hóa content bằng gzip, rồi trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60

...byte gzip đã nén...
```

Ví dụ lược bỏ các chi tiết framing để nhấn vào content negotiation. `Vary` hướng cache phân biệt các representation theo request headers liên quan. **HTTP/2/3 dùng HPACK/QPACK để nén header block** là cơ chế khác hẳn `Content-Encoding: gzip` nén representation.

Nếu client yêu cầu một media type không có representation phù hợp, server có thể trả `406 Not Acceptable`. Nếu **request body** có media type server không hỗ trợ, thường là `415 Unsupported Media Type`. Đừng nhầm hai trạng thái.

### 3.2. Chứng chỉ TLS và HTTP headers không thay nhau

TLS đã bảo vệ kênh giao tiếp trước khi server gửi response của HTTPS; HTTP headers không tự tạo một TLS session. Ngược lại, có TLS thành công không đảm bảo response có media type hợp lệ, cache policy đúng hoặc body đủ byte. Với HTTP/3, TLS 1.3 được tích hợp trong QUIC; với HTTP/1.1/2 trên HTTPS/TCP, TLS đặt trên TCP.

## 4. Serialize và content coding

Sau khi xác định representation, server chuyển đối tượng/dữ liệu thành **byte** phù hợp:

```text
Business result
   → DTO / representation
   → serialize JSON hoặc HTML/file bytes
   → áp content coding nếu có (gzip/br)
   → body bytes
   → HTTP framing theo h1/h2/h3
   → TLS/TCP hoặc QUIC/UDP
```

Có ba loại kích thước khác nhau cần phân biệt:

- **Số ký tự** trong nội dung logic, ví dụ chuỗi tiếng Việt có Unicode.
- **Số byte sau serialize/charset** (ví dụ UTF-8 của JSON).
- **Số byte sau content coding** (ví dụ nén gzip), đây mới là dữ liệu content được vận chuyển và liên quan đến `Content-Length` khi được khai báo.

`Content-Length` biểu diễn **độ dài content được truyền theo byte** của message khi hợp lệ, không đếm số ký tự và không đếm overhead TCP/TLS hoặc QUIC. Khi sử dụng gzip, nếu biết trước kích thước body đã nén thì cần dùng kích thước **đã nén**, không phải số byte JSON trước nén.

Ví dụ:

```text
JSON UTF-8 trước nén: 12.000 byte
Content-Encoding: gzip
Dữ liệu sau nén:       2.100 byte
Content-Length:        2100
```

Các giá trị chỉ minh họa. Trong thực tế thư viện/framework thường quản lý mã hóa và framing; tự đặt Content-Length sai là nguyên nhân phổ biến của response bị cắt hoặc đọc lẫn message.

### 4.1. Serialize streaming và giới hạn tài nguyên

Server không phải lúc nào cũng tạo cả body trước khi gửi: nó có thể đọc file theo phần, đẩy rows từ nguồn dữ liệu, sinh các event hoặc serialize JSON streaming. Việc này giảm nhu cầu giữ toàn bộ response trong RAM nhưng phải tôn trọng **backpressure** khi client/network đọc chậm.

Trong Java hoặc framework, không nên ghi hàng GB vào buffer vô hạn nếu socket/stream không kịp tiêu thụ. Cần thiết kế giới hạn body, timeout, phản ứng khi client disconnect và cơ chế hủy đọc từ nguồn khi không còn cần gửi.

### 4.2. Khi nén làm phát sinh những vấn đề khác

- **CPU/memory:** gzip/br có thể tốn tài nguyên; chọn chính sách nén theo size, media type và tình trạng server.
- **Content-Length:** tính theo byte sau nén, không phải byte trước nén.
- **Cache:** biến thể nén và không nén có thể khác, cần xét `Vary: Accept-Encoding`.
- **Giải nén phía client:** body sau giải nén có thể lớn hơn rất nhiều body nén; đặt giới hạn để tránh decompression bomb.
- **Tính toàn vẹn nội dung:** TLS bảo vệ dữ liệu trên đường truyền của kết nối; checksum/digest ở tầng nội dung có thể cần cho file hoặc quá trình lưu lâu dài theo yêu cầu riêng.
## 5. Đóng khung và truyền response theo HTTP version

**HTTP message framing** giúp phía nhận biết phần nội dung kết thúc ở đâu. Một lần ghi dữ liệu của ứng dụng không đồng nghĩa một TCP segment hay một HTTP frame. Cách kết thúc message khác nhau giữa các phiên bản giao thức.

### 5.1. HTTP/1.1: Content-Length, chunked hoặc đóng kết nối

Khi server biết trước byte length, HTTP/1.1 có thể gửi:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

hello world
```

Client cần đọc **chính xác 11 byte content**; sau đó message đã hoàn tất dù TCP connection vẫn mở để dùng tiếp. Nếu server đóng connection trước byte thứ 11, response bị thiếu, không thể coi là download thành công.

Khi server gửi nội dung dần mà **không biết trước độ dài**, HTTP/1.1 có thể sử dụng `Transfer-Encoding: chunked`:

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

Mỗi chunk được tạo thành từ kích thước theo **hexadecimal**, CRLF, dữ liệu byte và CRLF. Chunk `0` kết thúc chuỗi chunks; theo sau có thể là trailer fields, cuối cùng là dòng trống. Toàn bộ body minh họa có **11 byte** sau khi bỏ framing chunked. Ví dụ hiển thị xuống dòng theo cách đọc; raw HTTP/1.1 cần **CRLF** đúng cú pháp.

Có ba điểm quan trọng:

1. **Chunked transfer coding không phải content compression.** Nó chỉ đóng khung message. `Content-Encoding: gzip` mới mô tả content đã nén.
2. Server không được tạo framing mâu thuẫn giữa `Transfer-Encoding` và `Content-Length`. Các proxy/server phải chống cách diễn giải khác nhau giữa các hop, nhất là nguy cơ request/response desynchronization.
3. Với một số response HTTP/1.1 mà không có độ dài xác định hay chunked, **đóng connection** có thể là ranh giới kết thúc content theo quy tắc áp dụng. Nhưng kiểu **close-delimited** khó phân biệt “đã xong” với “mạng đứt giữa chừng”; không nên chọn nó cho response quan trọng khi có cách framing rõ hơn.

**Connection reuse:** HTTP/1.1 persistent mặc định khi phù hợp; không phải mỗi response cần `Connection: close`. Nếu một response đã được đọc đúng framing, connection có thể được tái sử dụng cho request khác. HTTP keep-alive ở đây là **giữ connection để tái sử dụng**, không phải TCP keepalive probes.

### 5.2. HTTP/2: HEADERS, DATA và END_STREAM

HTTP/2 truyền response bằng frames trên **HTTP/2 stream** thuộc một TCP/TLS connection (đối với `h2`). Thông tin logic:

```text
Stream 3:
  HEADERS: :status = 200
           content-type = application/json
  DATA:    {"id":42,
  DATA:     "state":"ready"}
  END_STREAM
```

Trong trường hợp đơn giản, response kết thúc khi phía server đánh dấu **`END_STREAM`** trên frame phù hợp. Một response không có content có thể kết thúc ngay ở HEADERS với `END_STREAM`. Nếu có trailers, một HEADERS block cuối có thể mang trailers và đồng thời kết thúc stream.

HTTP/2 **không dùng `Transfer-Encoding: chunked` của HTTP/1.1**. Nó cũng không dùng `HTTP/1.1 200 OK` status-line trên wire; status là pseudo-header `:status`. `Content-Length` có thể có khi hợp lệ để mô tả tổng content byte, nhưng **không phải cơ chế để chia ranh giới frames**: stream end vẫn quyết định việc kết thúc ở tầng HTTP/2.

Nhờ multiplexing, một HTTP/2 connection có thể có hai response đang gửi xen kẽ trên các stream khác nhau. **Response A đã kết thúc không đồng nghĩa connection TCP phải đóng**, và response B có thể vẫn đang tải. TCP packet loss vẫn có thể tạo head-of-line blocking ở tầng TCP cho những stream cùng connection.

### 5.3. HTTP/3: HEADERS, DATA và QUIC stream FIN

HTTP/3 dùng **QUIC streams qua UDP**, với TLS 1.3 được tích hợp vào QUIC. Một response ở mức logic có thể là:

```text
QUIC bidirectional request stream:
  HEADERS: :status = 200, content-type = application/json
  DATA:    {"id":42,"state":"ready"}
  FIN:     phía server kết thúc gửi dữ liệu trên stream
```

HTTP/3 không có TCP three-way handshake cho connection này, không gửi HTTP/1.1 chunked encoding và dùng **QPACK** thay vì HPACK để nén headers. Dấu kết thúc ở tầng transport cho phía response là **QUIC stream FIN** sau toàn bộ HTTP/3 frames cần thiết; một số response có thêm trailing HEADERS trước khi kết thúc.

Mỗi QUIC stream có thứ tự byte riêng, giảm vấn đề mất một TCP segment khiến các stream khác phải chờ theo thứ tự chung. Dù vậy, các stream cùng connection vẫn chia sẻ congestion control, băng thông, connection flow control và tài nguyên server.

| Câu hỏi | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Status trên wire | Status-line như `HTTP/1.1 200 OK` | Pseudo-header `:status` | Pseudo-header `:status` |
| Header representation | Header fields dạng text | Binary HEADERS với HPACK | HEADERS với QPACK |
| Truyền content | Byte stream, `Content-Length`/chunked hoặc framing hợp lệ khác | DATA frames trên stream | DATA frames trên QUIC stream |
| Kết thúc response content | Đủ byte, chunk cuối hoặc EOF theo quy tắc | `END_STREAM` | QUIC stream FIN |
| Chở nhiều response đồng thời một connection | Thường tuần tự; pipelining hiếm dùng | Nhiều streams đồng thời | Nhiều streams đồng thời |
| Transport | TCP (TLS khi HTTPS) | TCP (TLS khi HTTPS) | QUIC/UDP + TLS 1.3 |
| Có được giữ connection sau một response? | Có, nếu framing/lifecycle cho phép | Có; stream khác vẫn có thể chạy | Có; QUIC connection còn phục vụ stream khác |

**Đừng suy “HTTP/2/3 có `Content-Length` nên client kết thúc đọc ngay sau đúng số byte mà bỏ qua stream termination”**. Một HTTP/2/3 response hợp lệ phải thỏa cả quy tắc độ dài (nếu khai báo) lẫn cấu trúc frames/stream end phù hợp.

## 6. Response streaming, flow control và backpressure

Một response không nhất thiết được server gửi bằng một lần ghi. Ví dụ máy chủ cần tải báo cáo lớn từ nguồn dữ liệu rồi gửi ra:

```mermaid
sequenceDiagram
    participant S as Server
    participant N as Transport / network
    participant C as Client
    S->>N: Response headers 200 OK
    N-->>C: Headers → client biết status, media type
    S->>N: Body chunk/frame A
    N-->>C: A
    Note left of C: Bắt đầu xử lý hoặc ghi file
    S->>N: Body chunk/frame B
    N-->>C: B
    Note over S,C: Flow/congestion control có thể làm bên gửi chờ
    S->>N: Body chunk/frame cuối + end marker
    N-->>C: Dữ liệu cuối + end marker
    Note left of C: Xác nhận response body hoàn chỉnh
```

**Backpressure** nghĩa là tốc độ tạo hoặc truyền nội dung phải điều chỉnh khi phía nhận/network không tiêu thụ đủ nhanh. Tùy giao thức:

- **HTTP/1.1/TCP:** TCP receive window, send buffer và congestion control có thể khiến thao tác ghi chờ; chunked framing không bảo đảm từng chunk được mạng chuyển nguyên vẹn.
- **HTTP/2:** còn có flow control riêng cho HTTP/2 stream và connection; xử lý chậm ở client có thể khiến server phải chờ window update.
- **HTTP/3:** QUIC stream/connection flow control và congestion control đảm nhiệm việc điều tiết; response A có thể tiến triển độc lập với response B ở một số khía cạnh.

**Chunk của API/framework không phải packet hoặc message boundary:** một lần `write()` ở server có thể trở thành nhiều DATA frames hoặc nhiều TCP/QUIC packets; phía client có thể nhận dữ liệu theo phần có kích thước khác.

### 6.1. Khi response thực sự là một luồng dài hạn

Các endpoint streaming như **Server-Sent Events (SSE)** có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

...nhiều event được gửi theo thời gian...
```

Ví dụ chỉ để hiểu cách hoạt động; chunked framing phải được tạo đúng cú pháp trên wire. Với SSE, ứng dụng có thể **xử lý từng event khi nhận**, trong khi response stream vẫn mở lâu và chưa có “body hoàn tất” như một GET tải file. Nếu stream bị cắt giữa chừng, client SSE có thể reconnect theo giao thức/ứng dụng, nhưng không được suy một kết nối đã bị cắt là response thành công trọn vẹn.

Các định dạng như **NDJSON** cũng có thể cho phép xử lý từng record trong khi tải. Trong trường hợp này, phải tách **ranh giới record của định dạng ứng dụng** (chẳng hạn newline) khỏi ranh giới TCP segment, HTTP/1.1 chunk hoặc HTTP/2/3 DATA frame.

### 6.2. Đóng gói trailer fields

Một số giao thức cho phép **trailing header fields** sau content, ví dụ metadata được xác định sau khi gửi xong body:

- Trong HTTP/1.1, trailers có thể xuất hiện sau zero-size chunk khi dùng chunked framing.
- Trong HTTP/2, trailers được gửi ở trailing HEADERS block trên stream.
- Trong HTTP/3, trailers được gửi bằng HEADERS frame sau content, trước khi stream kết thúc.

Trailer **không thay thế** việc client kiểm tra body đầy đủ. Không phải mọi HTTP library hoặc intermediary đều giữ nguyên trailers; chỉ phụ thuộc vào trailers cho tính năng quan trọng khi cả pipeline và API contract hỗ trợ. Các trường framing/routing nhạy cảm không được tùy tiện chuyển vào trailers.

## 7. Range requests và tải nội dung theo phần

Khi tải file, client đôi khi chỉ cần một đoạn hoặc cần tiếp tục download. Với **GET Range request**:

```http
GET /files/report.bin HTTP/1.1
Host: files.example.com
Range: bytes=0-99

```

Nếu server hỗ trợ byte ranges và range hợp lệ, response có thể là:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-99/1000
Content-Length: 100

...100 byte đầu tiên của representation...
```

Đoạn `0-99` gồm **100 byte** (hai đầu bao gồm). Với `Content-Range: bytes 0-99/1000`, `1000` là tổng kích thước representation có thể áp dụng range. `Content-Length: 100` là độ dài content của response một phần theo byte nếu không áp thêm content coding làm thay đổi cách đếm.

**Những điều phải kiểm tra:**

- `206` khác `200`: không ghi đè file đầy đủ bằng 100 byte đầu nếu logic của ứng dụng đang cần cả file.
- Nếu client gửi range nhiều đoạn, response có thể dùng `multipart/byteranges` với từng part và `Content-Range` riêng; không áp một `Content-Range` duy nhất cho toàn bộ multipart.
- Nếu range không thỏa mãn, server có thể trả **`416 Range Not Satisfiable`** và `Content-Range: bytes */1000` theo điều kiện phù hợp.
- `Accept-Ranges: bytes` có thể quảng bá khả năng hỗ trợ range, nhưng hành vi thực tế vẫn cần đọc response.
- Dùng `If-Range` với validator phù hợp, thường **strong ETag**, khi cần bảo đảm các đoạn nối vào cùng phiên bản file. Nếu representation thay đổi, server có thể gửi full response `200` thay vì đoạn `206`.

Khi lưu file tải tiếp, client phải kiểm tra validator, kích thước và ranh giới. Không chỉ lấy `206` rồi append byte tùy ý vào dữ liệu cũ vì dễ tạo file bị ghép từ **hai phiên bản khác nhau**.

## 8. Conditional response và cache validation

Nếu client/cache đã lưu representation, nó có thể gửi conditional GET:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v7"

```

Server đánh giá điều kiện. Nếu representation chưa thay đổi, có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: public, max-age=120

```

**`304` không có body**. Cache dùng representation đã lưu và áp metadata response mới theo quy tắc. `ETag` là validator; `Last-Modified` cũng có thể hỗ trợ revalidation khi phù hợp.

| Request condition | Phản ứng thường thấy | Điều cần nhớ |
| --- | --- | --- |
| `If-None-Match` với ETag còn khớp cho GET/HEAD | `304 Not Modified` | Revalidation, không gửi representation lại |
| `If-Modified-Since` và tài nguyên chưa thay đổi | `304` nếu điều kiện áp dụng | `If-None-Match` được ưu tiên khi cả hai tồn tại theo quy tắc |
| `If-Match` thất bại khi cập nhật | `412 Precondition Failed` | Ngăn ghi đè khi phiên bản đã thay đổi |
| `If-Range` không còn hợp lệ | Có thể trả full `200` | Không nối range vào representation cũ |

**Cache hit tại proxy/CDN có thể trả response mà origin không phải xử lý request lần đó.** Khi cần debug “máy chủ không thấy request nhưng client đã nhận response”, hãy kiểm tra các cache/intermediaries, request headers và `Cache-Control`/`Vary` chứ không vội cho rằng logging hỏng.
## 9. Client hoàn tất việc đọc response như thế nào?

Một client phải phân biệt **nhận headers** với **hoàn tất đọc content**. Tùy HTTP library, lời gọi có thể trả về khi đã nhận response headers (streaming mode) hoặc khi đã tải hết body (buffering mode).

```mermaid
flowchart TD
    A["Client nhận informational response nếu có"] --> B["Nhận final status và headers"]
    B --> C{"Method/status có cho phép content?"}
    C -- "Không" --> D["Hoàn tất HTTP response theo quy tắc"]
    C -- "Có" --> E["Xác định framing/stream end"]
    E --> F["Đọc content từng phần"]
    F --> G{"Đã đến ranh giới kết thúc hợp lệ?"}
    G -- "Chưa" --> H{"Timeout, reset hoặc EOF bất thường?"}
    H -- "Có" --> X["Báo lỗi: body chưa hoàn chỉnh"]
    H -- "Không" --> F
    G -- "Rồi" --> I["Đối chiếu độ dài nếu có, giải mã"]
    I --> J{"Parse/validate thành công?"}
    J -- "Có" --> K["Trả kết quả ứng dụng"]
    J -- "Không" --> L["Báo lỗi representation / hợp đồng API"]
    D --> K
```

Có hai hình thức đọc phổ biến:

1. **Buffer hết body:** HTTP client đọc toàn bộ content vào bộ nhớ, chuỗi hoặc byte array rồi mới trả response object; dễ sử dụng với JSON nhỏ nhưng không tốt cho file lớn.
2. **Stream body:** API trả status/headers và một `InputStream`/publisher/subscriber để caller đọc dần. Nếu caller bỏ dở hoặc không đóng stream đúng cách, connection/stream có thể bị giữ hoặc phải reset, ảnh hưởng connection pool.

### 9.1. “Đã nhận đủ” phụ thuộc message framing

| Phản hồi | Client xác định đã đọc đủ khi |
| --- | --- |
| HTTP/1.1 với `Content-Length: N` | Nhận **đúng N byte content** theo quy tắc áp dụng; nếu EOF trước N là chưa hoàn chỉnh |
| HTTP/1.1 với `Transfer-Encoding: chunked` | Nhận zero-size chunk, trailers nếu có và kết thúc framing hợp lệ |
| HTTP/1.1 close-delimited | Đóng kết nối xác định EOF theo quy tắc, dù khó phân biệt EOF mong đợi với đứt mạng |
| HTTP/2 | Stream kết thúc bằng `END_STREAM` hợp lệ, không có lỗi stream; kiểm tra Content-Length nếu khai báo |
| HTTP/3 | Phía nhận stream tới QUIC FIN hợp lệ; kiểm tra Content-Length nếu khai báo |
| HEAD, 1xx, `204`, `304` | Theo ngữ nghĩa **không có content** để chờ đọc |

Client cũng phải quan tâm lỗi kết nối, lỗi decompression, độ dài không nhất quán, parser và giới hạn kích thước. **Một frame cuối/EOF hợp lệ không đảm bảo JSON có schema đúng**, cũng như JSON parse được không tự chứng minh signature/checksum nghiệp vụ là hợp lệ.

### 9.2. Các bước xử lý sau khi tải content

Giả sử server trả `200 OK` với `Content-Type: application/json` và `Content-Encoding: gzip`:

1. Client nhận status và headers.
2. Client đọc đủ byte content được đóng khung theo protocol.
3. Client giải **gzip** khi HTTP library hoặc ứng dụng có khả năng/đã được cấu hình, không cố parse byte gzip trực tiếp thành JSON.
4. Client decode text theo charset hoặc quy tắc định dạng JSON, rồi parse JSON.
5. Client validate schema, các trường bắt buộc và những ràng buộc ứng dụng.
6. Client trả kết quả cho caller và giải phóng tài nguyên đọc/connection thích hợp.

Nếu server trả `204 No Content` hoặc `304 Not Modified`, **không parse JSON**, dù code phía trên thường dùng cùng endpoint/DTO. Nếu server trả `404` với `application/problem+json`, parse error representation theo schema lỗi, không nhầm với DTO của response thành công.

### 9.3. Đọc không hết body ảnh hưởng connection pool

Với HTTP/1.1, nếu client không đọc hết body và không có cơ chế hủy/đóng đúng cách, nó có thể **không tái sử dụng an toàn connection** vì byte còn lại thuộc response cũ. Thư viện có thể cố drain phần dư, đóng socket hoặc xử lý cách khác theo chính sách.

Với HTTP/2 và HTTP/3, client có thể **hủy một stream** (reset/cancel) mà không cần đóng toàn bộ connection, nếu transport/library hỗ trợ. Nhưng những buffer, stream handles, flow-control windows và deadline vẫn cần được quản lý; không phải bỏ object response là mọi tài nguyên lập tức được giải phóng.

Server cũng cần xử lý trường hợp client đọc chậm hoặc đóng stream: ngừng tạo dữ liệu không còn cần, tránh rò rỉ file handle, database cursor hoặc tài nguyên downstream.

## 10. Response bị ngắt giữa chừng và tình trạng không chắc chắn

Lỗi có thể xảy ra **trước headers**, **sau headers nhưng trước khi hết body**, hoặc **sau khi client đọc đủ body nhưng trước khi ứng dụng xử lý**.

| Triệu chứng | Tầng/giai đoạn | Kết luận hợp lý |
| --- | --- | --- |
| TLS certificate error | Trước HTTP response | Chưa có HTTPS response hợp lệ được client chấp nhận |
| TCP/QUIC timeout | Transport/handshake hoặc truyền tải | Không tự tạo một HTTP status code |
| `200 OK` rồi EOF ở byte 500/1000 | Body chưa hoàn chỉnh | Phải báo truncated response |
| HTTP/1.1 chunked mất zero-size chunk | Framing không hoàn tất | Không đánh dấu response thành công |
| HTTP/2 `RST_STREAM` khi đang tải | Stream bị reset | Body có thể chưa hoàn tất, có lỗi stream |
| QUIC stream reset trước FIN | Transport stream | Phân biệt reset với kết thúc response hợp lệ |
| Body đủ byte nhưng JSON hỏng | Representation/parser | Có HTTP response nhưng nội dung không đúng hợp đồng |
| `503` với body hợp lệ | HTTP response lỗi | Phân tích retry policy; không gọi đó là lỗi TCP |
| `304` không có body | HTTP cache validation | Hợp lệ khi request có điều kiện và điều kiện đáp ứng |

### 10.1. Đã nhận `200` chưa chắc tải file thành công

Ví dụ:

```text
HTTP/1.1 200 OK
Content-Length: 1000

Client nhận:
- headers đầy đủ
- byte 0...499 của file
- TCP connection reset
```

Dù đã thấy `200`, client chỉ nhận **500/1000 byte**. Không được đánh dấu file hoàn chỉnh hoặc giải nén/parse như dữ liệu đủ. Nếu muốn tiếp tục tải, client cần HTTP Range được server hỗ trợ và validator để tránh ghép dữ liệu từ hai phiên bản khác nhau; hoặc tải lại toàn bộ.

### 10.2. Có thể retry khi body phản hồi bị cắt không?

Với GET/HEAD đọc dữ liệu, việc retry **có thể** hợp lý theo deadline, cache policy, range/validator và giới hạn retries. Tuy nhiên, nếu đây là response cho **POST tạo đơn**, client đã gửi request và server có thể **đã commit**; tải response lỗi không chứng minh thao tác server chưa được thực hiện. Cần idempotency key được API thực sự hỗ trợ hoặc truy vấn trạng thái giao dịch trước khi gửi lại.

Không áp retry vô hạn với `429` hoặc `503`; cân nhắc `Retry-After`, exponential backoff/jitter và tổng thời hạn của caller.

### 10.3. Proxy cũng có thể làm response bị cắt

Một reverse proxy có thể nhận `200` từ upstream và bắt đầu forward headers/body, sau đó upstream đứt kết nối. Nếu response headers đã được gửi đến client, proxy **không phải lúc nào cũng có thể đổi status thành `502`/`504`** một cách hợp lệ; nó có thể phải đóng hoặc reset stream. Vì vậy:

- Lỗi tải body có thể xảy ra **sau một HTTP `200`**.
- Log proxy và log origin có thể ghi nhận status khác nhau tùy vị trí và cách tính.
- Cần dùng request ID/trace ID để biết hop nào đã gửi headers, bao nhiêu byte đã truyền và nơi bị reset.

## 11. Mốc thời gian phản hồi: TTFB khác thời gian hoàn tất

Khi phân tích performance, hãy chia một request thành các pha quan sát được:

```text
start
  ├─ DNS / tìm connection trong pool
  ├─ mở TCP/QUIC và TLS nếu cần
  ├─ gửi request headers/body
  ├─ server/proxy xử lý và chuẩn bị response
  ├─ NHẬN BYTE ĐẦU / response headers  ← gần mốc TTFB theo tool
  ├─ stream body từng phần
  ├─ nhận hết body/stream end
  └─ giải mã/parse và trả kết quả ứng dụng
```

**Time to first byte (TTFB)** thường cho biết khoảng thời gian đến byte đầu tiên của response theo định nghĩa công cụ, có thể gồm nhiều pha trước đó. TTFB **không phản ánh thời gian tải toàn bộ body**. Với HTTP/2/3, công cụ có thể dùng mốc nhận response headers ở abstraction layer; cần xem tài liệu trước khi so sánh.

Một response `200` có TTFB 50 ms nhưng body 2 GB mất 60 giây là hoàn toàn có thể. Với streaming vô hạn như SSE, không có mốc “nhận hết body” trong lúc stream vẫn chạy; đo tốc độ/event delay và kết nối còn khỏe theo yêu cầu nghiệp vụ.

### 11.1. Việc gửi HEADERS sớm không luôn cải thiện toàn bộ latency

Một server có thể flush headers nhanh để client thấy status sớm nhưng **chưa gửi xong body** vì database stream chậm hoặc client bị flow control. Trong trường hợp nội dung phải có tính toàn vẹn, server cần cân nhắc xử lý và xác thực trước khi commit status/headers; sau khi bắt đầu gửi response, không phải lúc nào cũng đổi status được nếu lỗi xảy ra muộn.

### 11.2. Response hoàn chỉnh không đồng nghĩa cần đóng kết nối

Với HTTP/1.1 persistent, server/client có thể giữ TCP/TLS connection để dùng cho request tiếp theo khi response đã được framing đúng. HTTP/2/3 có thể tiếp tục phục vụ các stream mới; kết thúc một stream **không phải** kết thúc connection. Khi server cần graceful shutdown, HTTP/2 có `GOAWAY`; QUIC/HTTP/3 cũng có cơ chế đóng connection/GOAWAY ở các tầng tương ứng. Không đồng nhất đóng response stream với ngắt toàn bộ session.
## 12. Thực hành curl: phân biệt headers, body và thời gian đọc

Các ví dụ `example.com` sử dụng domain dành cho tài liệu. Kết quả có thể thay đổi theo mạng, proxy, HTTP version và thời điểm. Khi thử một hệ thống thật, chỉ sử dụng endpoint được phép và không tiết lộ token/cookie trong log.

**Linux/macOS:**

```bash
# GET: xem headers và body
curl -i https://example.com/

# HEAD: yêu cầu metadata, không tải GET body
curl -I https://example.com/

# Đề nghị content compression và tự giải nén khi curl hỗ trợ
curl -i --compressed https://example.com/

# Yêu cầu một phần 100 byte (server có thể bỏ qua Range)
curl -i -r 0-99 https://example.com/

# Các mốc thời gian tích lũy và số byte curl báo đã tải
curl -sS -o /dev/null \
  -w 'status=%{http_code} version=%{http_version} first_byte=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i https://example.com/
curl.exe -I https://example.com/
curl.exe -i --compressed https://example.com/
curl.exe -i -r 0-99 https://example.com/
curl.exe -sS -o NUL -w 'status=%{http_code} version=%{http_version} first_byte=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' https://example.com/
```

**Cách diễn giải:**

1. `-i` hiển thị response headers lẫn body; `-I` gửi **HEAD request**, không phải GET rồi chỉ bỏ phần body ở màn hình.
2. Nếu dùng `-r 0-99`, chỉ coi content là đoạn range khi thấy `206 Partial Content` và `Content-Range` phù hợp. Server có thể trả `200` cùng toàn bộ file nếu không hỗ trợ Range.
3. Với `--compressed`, curl đề nghị các coding hỗ trợ và thường giải nén body để trả dữ liệu dễ dùng; `Content-Length` trên wire (nếu có) không nhất thiết bằng kích thước text sau giải nén.
4. `time_starttransfer` và `time_total` là các mốc **tích lũy** từ đầu transfer; không cộng chúng. Khoảng giữa first byte và total có thể liên quan truyền body, nhưng không đủ để quy mọi độ trễ cho server.
5. `http_code` là response status mà curl ghi nhận; một transfer có thể trả status `200` nhưng vẫn lỗi khi đọc body, khi đó cần kiểm tra **exit code và stderr**, không chỉ status.
6. Trên một số bản PowerShell, `curl` là alias; dùng `curl.exe` để gọi đúng tiện ích.

### 12.1. Thử response streaming

Khi có một **server SSE do bạn được phép kiểm thử**, có thể sử dụng:

```bash
curl -N -i http://localhost:8080/events
```

`-N` giảm buffering phía curl để dễ thấy dữ liệu từng event. Endpoint `/events` chỉ là ví dụ và **không được tạo bởi server Java ở phần sau**. Với SSE, một response được giữ mở lâu dài là hành vi thiết kế bình thường; cần đánh giá từng event và kết nối thay vì đợi body kết thúc như khi tải file.

## 13. Ví dụ Java: máy chủ tạo response và client đọc tới EOF

Có thể dùng **JDK 11+** và hai API tích hợp sẵn: `com.sun.net.httpserver.HttpServer` (module `jdk.httpserver`) cùng `java.net.http.HttpClient`. Ví dụ dùng HTTP/1.1 local, chưa có TLS, nén, auth hay tính năng production; nó nhằm minh họa status, byte length và điểm kết thúc body.

### 13.1. HTTP server local trả JSON có UTF-8

File `ResponseServerDemo.java`:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class ResponseServerDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/hello", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.getResponseHeaders().set("Allow", "GET");
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }

                byte[] body = "{\"message\":\"xin chào\"}"
                        .getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                        "Content-Type", "application/json; charset=utf-8");
                exchange.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                exchange.sendResponseHeaders(200, body.length);

                try (OutputStream output = exchange.getResponseBody()) {
                    output.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        System.out.println("GET http://127.0.0.1:8080/hello");
    }
}
```

**Giải thích:** Server bind vào `127.0.0.1`, không phơi API ra Internet. Với GET, nó biến chuỗi JSON thành byte UTF-8 rồi dùng **`body.length`** để xác định response length, sau đó ghi bytes và đóng response output stream. Với method khác, nó trả `405`, `Allow: GET` và **không gửi response body** do dùng `sendResponseHeaders(405, -1)`.

`HttpServer.sendResponseHeaders` có semantics riêng cho đối số độ dài: ở ví dụ này body không rỗng, nên `body.length` phù hợp; không mặc định truyền `0` có nghĩa “body zero byte” vì API dùng `0` cho một chế độ response body có độ dài không biết trước.

Chạy tại một thư mục thực hành của bạn:

```bash
javac ResponseServerDemo.java
java ResponseServerDemo
```

Kiểm tra trong terminal khác:

```bash
curl -i http://127.0.0.1:8080/hello
curl -i -X POST http://127.0.0.1:8080/hello
```

Dự kiến GET trả `200` cùng JSON và `Content-Type`; POST trả `405` và `Allow`. Nếu port 8080 đã có tiến trình khác sử dụng, cần chọn port rảnh và sửa các URL thử tương ứng.

### 13.2. Java HttpClient nhận headers trước, đọc body dần

File `ResponseClientDemo.java`, chạy khi server local đang hoạt động:

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ResponseClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8080/hello"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Version: " + response.version());
        System.out.println("Content-Type: " +
                response.headers()
                        .firstValue("Content-Type").orElse("(none)"));

        long bytesRead = 0;
        try (InputStream body = response.body()) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = body.read(buffer)) != -1) {
                bytesRead += n;
            }
        }
        System.out.println("Body bytes read: " + bytesRead);
    }
}
```

Trong ví dụ này, `BodyHandlers.ofInputStream()` cho phép gọi `send(...)` trả về khi body stream sẵn để đọc, **không đồng nghĩa đã nhận hết body**. Vòng `read(...)` đọc tới `-1`; `try-with-resources` đóng stream khi hoàn tất hoặc có lỗi. Nếu body bị cắt hoặc framing không hợp lệ, thao tác đọc có thể ném ngoại lệ và ứng dụng không được tự báo tải thành công.

Với body nhỏ, `BodyHandlers.ofString()` và `ofByteArray()` có thể tiện hơn; với file lớn nên cân nhắc `ofFile(...)` hoặc subscriber/streaming để tránh giữ toàn bộ dữ liệu trong RAM. Khi nhận `Content-Encoding: gzip`, hãy xác nhận khả năng giải nén của thư viện trước khi parse JSON, đừng giả định mọi client tự giải nén.

### 13.3. Status lỗi có thể vẫn là một response hợp lệ

Trong Java `HttpClient`, `404` hoặc `503` thường được trả qua `HttpResponse.statusCode()` vì đó vẫn là **HTTP response**. Lỗi DNS, connect, TLS hoặc đọc stream có thể ném exception, không nhất thiết trả một response hoàn chỉnh. Khi code xử lý lỗi, phải phân nhánh **HTTP status** và **network/parse/stream exception**.

## 14. Tình huống tự kiểm tra

### Tình huống 1: Nhận `200` nhưng body thiếu byte

Response ghi `Content-Length: 1000`, client chỉ nhận 500 byte rồi bị reset.

**Đáp án:** Response chưa hoàn chỉnh, dù status đã là `200`. Phải báo truncated body; có thể dùng Range + validator hoặc tải lại nếu nghiệp vụ phù hợp.

### Tình huống 2: Nhận `204` rồi parser báo JSON rỗng

Client gọi DELETE, nhận `204 No Content` và luôn gọi JSON parser cho body.

**Đáp án:** `204` không có content theo ngữ nghĩa; không parse JSON. Xử lý thành công không kèm response representation.

### Tình huống 3: `304` có ETag nhưng không có body

Client có cached catalog và gửi `If-None-Match`; server trả `304 Not Modified`.

**Đáp án:** Đây là HTTP cache validation. Dùng representation đã lưu và cập nhật metadata theo quy tắc; không coi `304` là lỗi mất body.

### Tình huống 4: Server nén gzip nhưng Content-Length dùng độ dài JSON trước nén

Client đọc theo Content-Length và phát hiện độ dài không khớp.

**Đáp án:** Content-Length phải phù hợp với **content bytes sau content coding** được gửi. Không dùng kích thước text/JSON trước gzip cho byte length đã nén.

### Tình huống 5: GET Range trả `200` thay vì `206`

Client đã yêu cầu `Range: bytes=0-99` nhưng server trả `200 OK` và body đầy đủ.

**Đáp án:** Server có thể bỏ qua Range. Không tự lấy 100 byte đầu rồi lưu như một response `206`; kiểm tra status, Content-Range và mục tiêu download.

### Tình huống 6: HTTP/2 có hai response, một stream đã kết thúc

Một stream nhận `END_STREAM`, stream thứ hai vẫn đang tải file.

**Đáp án:** Stream đầu đã hoàn chỉnh, **không có nghĩa connection TCP hoặc stream thứ hai đã kết thúc**. Multiplexing cho phép nhiều response cùng connection.

### Tình huống 7: `curl` báo status `200` nhưng exit code khác 0

Headers đã đến, nhưng curl báo lỗi khi nhận nội dung.

**Đáp án:** Dựa vào status không đủ; xem stderr/exit code, độ dài và framing. Content có thể bị cắt hoặc kết nối lỗi giữa chừng.

### Tình huống 8: Client POST tạo thanh toán rồi mất kết nối khi đang tải response

Client muốn gửi lại POST để lấy status.

**Đáp án:** POST có thể đã được xử lý. Cần idempotency key **được server hỗ trợ** hoặc tra trạng thái nghiệp vụ; không retry mù quáng chỉ vì response body bị cắt.

## 15. Những điểm cần nhớ

1. **Tạo response** gồm chọn đúng HTTP status, headers và representation; body chỉ được gửi khi ngữ nghĩa method/status cho phép.
2. **Headers đã tới chưa đồng nghĩa response body hoàn chỉnh**. Client cần đọc đến điểm kết thúc hợp lệ và kiểm tra độ dài, lỗi stream, decompression và parser.
3. **HTTP/1.1** xác định framing bằng `Content-Length`, chunked hoặc quy tắc close-delimited thích hợp; **HTTP/2** dùng `END_STREAM`; **HTTP/3** dùng QUIC stream FIN.
4. **Chunk/frames là ranh giới vận chuyển**, không nhất thiết trùng các record của dữ liệu ứng dụng. Streaming cần backpressure và xử lý cancellation.
5. **`HEAD`, `1xx`, `204`, `205`, `304`** có quy tắc không mang response content; `206` là content một phần có metadata Range.
6. **Content negotiation và content coding** ảnh hưởng `Content-Type`, `Content-Encoding`, `Vary` và byte length; HPACK/QPACK không phải gzip/br.
7. **Cache revalidation, redirect và retry** vẫn tuân ngữ nghĩa HTTP trên h1/h2/h3; timeout hoặc response bị cắt không chứng minh server chưa xử lý POST.
8. **Connection có thể sống lâu hơn một response**; cần đọc/đóng/cancel body stream đúng cách để bảo toàn connection reuse và tài nguyên.

Theo dõi chính xác **server tạo status/headers/body → truyền content theo framing của protocol → client nhận response cuối và đọc đủ → giải mã, kiểm tra, áp chính sách** giúp phân biệt một phản hồi HTTP thực sự hoàn chỉnh với trường hợp mới nhận được status hoặc một phần dữ liệu.
