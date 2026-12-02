# Trường trailer và giới hạn hỗ trợ của thư viện hoặc trung gian

## 1. Bài toán: muốn gửi thông tin chỉ biết sau khi body đã được truyền

Một API xuất báo cáo đơn hàng tại `GET /v1/reports/R-42/download` có thể phát dữ liệu liên tục mà chưa biết trước toàn bộ nội dung, tổng thời gian truy vấn hoặc giá trị kiểm tra toàn vẹn. Server muốn gửi **content ngay**, đồng thời công bố một số metadata **sau khi đã gửi hết content**.

Ví dụ ý tưởng:

- Header đầu response nói `Content-Type: application/octet-stream`, status `200 OK` và cách phân định body.
- Trong lúc gửi file, server tính một giá trị digest trên bytes content.
- **Sau phần content**, server gửi trailer field `Content-Digest` chứa digest đã tính.
- Client chỉ xác nhận dữ liệu khi **body kết thúc đúng** và nếu áp dụng, digest trailer được kiểm tra thành công.

Trong HTTP, phần chứa các trường xuất hiện **sau content** thường được gọi là **trailer section**; các tên–giá trị nằm trong đó được gọi là **trailer fields**. Tên giống HTTP header field nhưng **vị trí, thời điểm có mặt và điều kiện được phép sử dụng khác nhau**.

> **Điểm then chốt:** trailer fields không phải các dòng payload cuối của JSON/CSV và không phải cơ chế thay thế status/headers ban đầu. Chúng chỉ có giá trị nếu **giao thức HTTP, người gửi, người nhận và mọi intermediary liên quan đều xử lý được**; nếu metadata cần cho bảo mật hoặc kết quả nghiệp vụ mà có thể bị bỏ qua, phải thiết kế fallback hoặc hợp đồng bắt buộc rõ ràng.

Đây là bài thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu chung của module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa.

### Mục tiêu sau bài

1. Phân biệt **header section**, **content**, **trailer section** và dữ liệu nghiệp vụ.
2. Đọc cú pháp trailer của HTTP/1.1 `chunked`; giải thích vì sao `Content-Length` không thay được chunked nếu muốn dùng trailer H1.
3. Mô tả trailer của HTTP/2 và HTTP/3 thông qua trailing HEADERS, không có chunk-size H1.
4. Phân biệt `Trailer` (field khai báo trước tên dự kiến) và `TE: trailers` (khả năng bên nhận) với chính trailer fields.
5. Biết các nhóm field **không nên hoặc không được** chuyển vào trailer, và hiểu giới hạn của `Content-Digest`, timing metadata, gRPC statuses.
6. Phân tích rủi ro trailer bị drop, gộp sai, reframe/transcode không đúng khi đi qua client library, CDN, reverse proxy, API gateway.
7. Thực hành bằng một server Java loopback, Java `HttpClient`, `curl`, nhận biết khi nào API không có cơ chế đọc trailer chính thức.
8. Thiết kế fallback, giới hạn byte/trailer, kiểm tra stream completion và retry/idempotency an toàn.

## 2. Header fields và trailer fields khác nhau ở đâu?

Một HTTP response có thể có ba vùng logic:

```text
HTTP response
├── Status + header section: 200 OK, Content-Type, ...
├── Content: body bytes của representation
└── Trailer section (nếu có và phiên bản cho phép)
    ├── Content-Digest: ...
    └── Server-Timing: ...
```

**Header section** có trước content, giúp bên nhận quyết định cách xử lý body, status, cache và một số chính sách. **Trailer section** chỉ có thể được xác định sau content khi HTTP framing cho phép.

| Khía cạnh | Header section | Trailer section |
|---|---|---|
| Thời điểm nhận | Trước content | Sau content |
| Mục đích | Metadata sớm; quyết định cách xử lý response | Metadata có thể tính sau khi stream body |
| Có thể quyết định cách parse message đang tới? | Có các field quy định framing | **Không được dùng để đổi framing đã thực hiện** |
| Gửi status HTTP? | Có status line/pseudo-header trước content | Không; trailer không phải response status mới |
| Cache/proxy/client thường hỗ trợ? | Rộng rãi | Không đồng đều; có thể bỏ qua |
| Có bị chuyển/loại khi gateway đổi HTTP version? | Có xử lý hop-by-hop theo chuẩn | Có thể được bảo tồn, chuyển đổi hoặc mất đi tùy đường đi |
| Bắt buộc đọc hết body mới có? | Không | Có |

**Lưu ý thuật ngữ:** `Content-Type` và `Content-Encoding` thường dùng làm metadata của selected representation từ đầu; `Content-Digest` có thể là một field phù hợp cho thông tin digest cuối dòng nếu implementation và specification của field đó cho phép sử dụng trong trailer. Không phải bất kỳ header field nào cũng có thể tùy tiện chuyển ra cuối.

## 3. Khi nào trailer đem lại giá trị thực tế?

### 3.1. Digest chỉ biết sau khi stream nội dung

Server đang chuyển một tập hợp bytes lớn từ database hoặc object storage. Khi gửi dần, server đồng thời cập nhật hash. Chỉ sau byte cuối cùng, server mới biết giá trị digest hoàn chỉnh. Nếu không muốn buffer toàn bộ để tạo một header trước content, trailer có thể phù hợp **khi phía nhận hỗ trợ**.

### 3.2. Thời gian xử lý chỉ hoàn tất lúc response kết thúc

Server có thể báo thời gian thao tác nội bộ ở cuối, ví dụ `Server-Timing` khi implementation và các hop hỗ trợ. Nhưng để đo latency trong production, nên kết hợp server metrics/tracing vì trailer không bảo đảm tới mọi client.

### 3.3. Trạng thái kết thúc của giao thức chạy trên HTTP

Một ví dụ thực tế là **gRPC** trên HTTP/2: các field như `grpc-status` và `grpc-message` có thể xuất hiện trong trailing metadata. HTTP status `200` **không đủ** để biết RPC nghiệp vụ thành công; gRPC client cần diễn giải trạng thái RPC theo protocol của nó.

### 3.4. Không phù hợp khi metadata cần có ngay

Không nên dùng trailer để quyết định:

- HTTP status (ví dụ cố “đổi 200 thành 500 ở cuối”).
- Bên nhận sẽ đọc **bao nhiêu body bytes**.
- Content có media type nào trước khi parse.
- Xác thực/authorization cần quyết định **trước khi đọc content**.
- Cache policy/redirect target cần xử lý trước khi body được tiêu thụ.

Nếu điều kiện xử lý phụ thuộc metadata đó **trước khi dữ liệu được sử dụng**, phải chuyển việc tính toán lên trước, buffer/stage, trả link tới một job resource, hoặc dùng giao thức ứng dụng khác.

## 4. HTTP/1.1: trailer nằm sau last chunk

Trong HTTP/1.1, trailer fields đi cùng **chunked transfer coding**. Một response minh họa có content `hello` và trailer:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked
Trailer: Server-Timing

5
hello
0
Server-Timing: db;dur=12

```

Đoạn hiển thị trên dùng các **dòng nhìn được**, nhưng raw HTTP/1.1 dùng **CRLF** đúng chỗ. Phần transfer-coded body dưới dạng escape là:

```text
5\r\nhello\r\n0\r\nServer-Timing: db;dur=12\r\n\r\n
```

Giải nghĩa từng phần:

1. `5\r\n`: kích thước chunk theo **hệ 16**, bằng 5 byte.
2. `hello\r\n`: đúng 5 byte content `hello` rồi CRLF kết thúc chunk.
3. `0\r\n`: last chunk, kích thước 0.
4. `Server-Timing: db;dur=12\r\n`: một **trailer field line**.
5. `\r\n` cuối: kết thúc trailer section và toàn chunked message.

**Content đưa cho ứng dụng chỉ là 5 byte `hello`.** Các chunk-size lines, CRLF phục vụ framing và trailer field lines **không thuộc content body**.

### Để kiểm tra framing, có hai lớp độ dài

| Thành phần | Số byte trong ví dụ |
|---|---:|
| Content text `hello` | **5** |
| Body chunked không trailer: `5\\r\\nhello\\r\\n0\\r\\n\\r\\n` | **15** |
| Body chunked với trailer Server-Timing | **15 byte + độ dài field line và CRLF thay đổi** |

Trong HTTP/1.1, `Content-Length` không tính các bytes của chunk framing/trailer vì **sender không được tạo message có đồng thời `Transfer-Encoding` và `Content-Length`**. Đừng cộng trailer bytes vào một giá trị Content-Length tự tạo.

## 5. Vai trò của `Trailer` field trong phần header ban đầu

Ví dụ:

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Trailer: Content-Digest, Server-Timing
Content-Type: application/octet-stream

[chunked content và trailer section phía sau]
```

`Trailer` trong **header section** nêu **tên các field dự kiến sẽ có ở trailer**. Nó **không chứa giá trị trailer**, không tự tạo trailer, và không có nghĩa client đã đọc được những giá trị đó.

| Field | Nằm ở đâu? | Diễn giải |
|---|---|---|
| `Trailer: Content-Digest` | Header section | Thông báo dự kiến gửi field mang tên `Content-Digest` ở trailer |
| `Content-Digest: sha-256=:...:` | Trailer section (ví dụ) | Giá trị digest xuất hiện sau content |
| `Server-Timing: db;dur=12` | Trailer section (ví dụ) | Timing metadata cuối response |
| `Transfer-Encoding: chunked` | Header section H1 | Cách phân định message; cần để có H1 trailer |

**Không coi `Trailer` là một cam kết đủ mạnh để ra quyết định bảo mật.** Một response có thể thiếu trailer do lỗi kết nối, thay đổi intermediary, implementation hoặc message không hoàn chỉnh. Ứng dụng cần có quy tắc rõ: nếu digest là **bắt buộc** mà bị thiếu, phải báo thất bại, không âm thầm thành công.

### Có cần khai tên trước không?

Trong HTTP/1.1, người gửi **nên** khai báo tên trailer dự kiến khi biết trước bằng `Trailer`; việc khai báo hỗ trợ bên nhận chuẩn bị xử lý. Không phải mọi implementation/lưu lượng đều đảm bảo có khai báo hoặc giữ nguyên field qua proxy. **Khả năng nhận trailer thực tế phải được kiểm thử end-to-end**.

## 6. `TE: trailers` không phải trailer field

Field `TE` của **request** mang thông tin khả năng bên nhận xử lý các transfer codings hoặc trailer sections trong ngữ cảnh áp dụng.

Trong một HTTP/1.1 request, ví dụ:

```http
GET /v1/reports/R-42/download HTTP/1.1
Host: api.shop.example
TE: trailers
Connection: TE

```

Ở đây:

- `TE: trailers`: client báo mình sẵn sàng nhận trailer.
- `Connection: TE`: đánh dấu `TE` là **hop-by-hop field** trong HTTP/1.1; proxy không được chuyển tiếp nguyên trạng như thông tin end-to-end.
- `TE: trailers` **không chứng minh response chắc chắn sẽ có trailer**.
- `TE: trailers` không đồng nghĩa `Transfer-Encoding: chunked`, càng không đồng nghĩa `Content-Encoding: gzip`.

### Quy tắc đặc biệt trong HTTP/2 và HTTP/3

HTTP/2/3 **cấm** các connection-specific fields nói chung, bao gồm `Connection` và `Transfer-Encoding`. Ngoại lệ đặc biệt liên quan `TE`: giá trị cho phép trong request là **`trailers`**, không phải các transfer codings tùy ý.

Ví dụ header semantics H2:

```text
:method: GET
:scheme: https
:authority: api.shop.example
:path: /v1/reports/R-42/download
te: trailers
```

Đây là **ký hiệu logic**, không phải byte-level HTTP/2 frame dump. **Không** thêm `connection: te` hoặc `transfer-encoding: chunked` vào H2/H3.

## 7. `Trailer`, `TE`, `Transfer-Encoding` và `Content-Encoding`: bốn khái niệm khác nhau

| Field | Thông báo điều gì? | Thường xuất hiện |
|---|---|---|
| `Trailer` | Những **tên field** dự kiến xuất hiện ở trailer section | Header section trước body |
| `TE: trailers` | Khả năng/thiện chí client nhận trailer (quy tắc theo phiên bản) | Request header section |
| `Transfer-Encoding: chunked` | HTTP/1.1 **transfer framing** thực tế | H1 message header section |
| `Content-Encoding: gzip` | **Content coding** đã áp dụng lên representation | Header section, nội dung sau phải decode |
| `Content-Type: application/json` | Media type của representation | Header section |
| `Content-Digest` | Metadata digest theo specification riêng | Header hoặc trailer nếu được phép và được hỗ trợ |

Một response HTTP/1.1 có thể **vừa gzip vừa chunked vừa có trailer**:

```text
JSON/CSV bytes
    → Content-Encoding: gzip
    → Transfer-Encoding: chunked
    → trailer section với metadata tính sau
```

Receiver làm ngược:

```text
HTTP parser dechunk + đọc trailer
    → nhận encoded content bytes
    → giải gzip
    → parse JSON/CSV
    → kiểm tra field trailer theo ngữ nghĩa được định nghĩa
```

**Không lấy giá trị digest từ trailer và giả định nó tính trên decoded text** nếu chưa đọc specification của digest field. Với `Content-Digest`, dữ liệu cần băm là **HTTP content octets** theo định nghĩa field, không phải tùy ý chuỗi JSON mà framework đã parse.

## 8. HTTP/1.1 không thể “thêm trailer vào response Content-Length”

Ví dụ **sai**:

```http
HTTP/1.1 200 OK
Content-Length: 5
Trailer: Server-Timing

hello
Server-Timing: db;dur=12
```

Đây **không phải cách tạo trailer hợp lệ của H1**. Với CL=5, HTTP parser coi đúng năm byte `hello` là hết message body; dòng `Server-Timing: ...` đến sau **không tự biến thành trailer**. Trên connection tái sử dụng, những bytes thừa thậm chí có thể làm lệch ranh giới message kế tiếp.

Để tạo trailer H1, server cần dùng **chunked transfer coding** đúng cú pháp và **không gửi CL**. Nếu muốn dùng CL vì biết chắc toàn bộ body và metadata từ đầu, đặt metadata cần thiết vào header section thay vì cố ép trailer.

### Trailer cũng không tự sửa được Content-Length sai

Nếu sender ghi `Content-Length: 1000` nhưng chỉ phát 600 byte và connection đóng, một trailer khai `Actual-Bytes: 600` **không thể hợp thức hóa** missing 400 bytes. HTTP framing phải đúng trước khi application sử dụng trailer.

## 9. HTTP/2: trailer nằm trong trailing HEADERS

HTTP/2 sử dụng HEADERS và DATA frames cùng stream end. **Không có chunk-size H1**.

```mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS request + END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/octet-stream
    S-->>C: DATA frame 1
    S-->>C: DATA frame 2
    S-->>C: trailing HEADERS (content-digest), END_STREAM
    Note over C: Trailer chỉ có sau content và stream end
```

Trong H2:

- Status được biểu diễn bởi pseudo-header `:status` ở **initial response headers**.
- **Trailing HEADERS** mang trailer fields sau DATA.
- Không được dùng trailing pseudo-headers để cố cập nhật `:status`, `:path` hoặc metadata định tuyến.
- Trailing HEADERS có thể kết thúc response stream bằng cờ `END_STREAM`.
- Nếu stream bị `RST_STREAM`/connection error trước khi trailer đến, bên nhận **không có trailer hợp lệ để xác minh**.

**Quan trọng:** HTTP/2 có thể kết thúc response bằng `END_STREAM` trên DATA frame cuối **không có trailer**. Trailer là **tùy chọn**, không phải phần bắt buộc của mọi HTTP/2 response.

## 10. HTTP/3: trailing HEADERS và kết thúc QUIC request stream

HTTP/3 cũng dùng **HEADERS frames** cho initial headers và trailing fields, còn DATA frames mang content. Thông điệp được truyền trong **QUIC stream** tương ứng; stream phải kết thúc hợp lệ.

```text
HTTP/3 response, biểu diễn logic:

HEADERS:
  :status: 200
  content-type: application/octet-stream
DATA:
  [content bytes phần 1]
DATA:
  [content bytes phần 2]
HEADERS (trailing):
  content-digest: sha-256=:...:
QUIC stream FIN
```

**Đây là sơ đồ**, không phải bản ghi packet QUIC. H3 không dùng `Transfer-Encoding: chunked`; không có last chunk `0\\r\\n\\r\\n` như H1. Các yêu cầu về trường hợp được phép là trailer vẫn tuân theo ngữ nghĩa HTTP và quy tắc HTTP/3.

Nếu QUIC stream bị reset, connection lỗi hoặc trailing HEADERS không đến nơi, client không thể coi `Content-Digest` dự kiến như đã xác nhận. **H3 stream FIN chỉ là kết thúc framing**; một ứng dụng còn có thể cần parser JSON/CSV/gRPC status hay hợp đồng dữ liệu nghiệp vụ.

### Không nhầm header compression với body digest

HTTP/2 dùng **HPACK**, HTTP/3 dùng **QPACK** để mã hóa header blocks. Hai cơ chế này không phải `Content-Encoding: gzip/br`, không thay đổi media type, và không cho phép client truy cập trailer nếu library không expose API phù hợp.

## 11. So sánh trailer của ba phiên bản HTTP

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Cách mang body | Bytes theo H1 framing | DATA frames | DATA frames trên QUIC request stream |
| Cách mang trailer | **Trailer section sau last chunk** | **Trailing HEADERS** | **Trailing HEADERS** |
| Bắt buộc dùng H1 chunked nếu có trailer? | **Có** trong thông điệp H1 có body/trailer | Không áp dụng | Không áp dụng |
| Có `Transfer-Encoding: chunked`? | Có | **Không** | **Không** |
| End marker | Last chunk + trailer section end | `END_STREAM` hợp lệ | Kết thúc QUIC stream hợp lệ |
| Có thể hủy giữa content? | Connection close/reset | `RST_STREAM` | QUIC stream reset |
| Có thể có trailer khi content được nén? | Có, nếu coding/framing đúng | Có | Có |
| Trailer tự bảo đảm client app nhìn thấy? | **Không** | **Không** | **Không** |

**Có trailer trên dây không đồng nghĩa có trailer trong API ứng dụng.** HTTP stack có thể đọc và kiểm tra trailer nhưng chưa chắc cung cấp giá trị cho framework, browser hoặc HTTP client mà lập trình viên đang dùng.

## 12. Các trường nào phù hợp để đưa vào trailer?

Không phải cứ một chuỗi có dạng `Tên: giá trị` thì có thể dùng làm trailer hợp lệ. Cần xem **field definition**: field đó có cho phép xuất hiện trong trailer section, và việc đặt nó ở cuối có làm sai ý nghĩa xử lý message hay không.

### Những nhóm tương đối phù hợp khi được đặc tả cho phép

| Nhóm metadata | Ví dụ | Vì sao có thể cần ở cuối |
|---|---|---|
| Nội dung digest | `Content-Digest` theo định nghĩa hiện hành | Tính sau khi content bytes hoàn tất |
| Thời gian xử lý | Một số giá trị `Server-Timing` | Kết quả đo chỉ đủ khi kết thúc công việc |
| Trạng thái ứng dụng trên HTTP | `grpc-status`, `grpc-message` theo gRPC | RPC cần status sau khi stream kết thúc |
| Metadata tùy biến đã có spec/hợp đồng | Field được định nghĩa chấp nhận trailer | Có giá trị xác định sau khi body được tạo |

**Điều kiện:** phải kiểm tra tài liệu field và khả năng implementation cụ thể. Ví dụ gRPC không đồng nghĩa một HTTP client JSON thông thường sẽ tự hiểu `grpc-status`.

### Những nhóm không được dựa vào trailer để xử lý

- **Framing:** `Content-Length`, `Transfer-Encoding` hoặc bất kỳ field quyết định ranh giới HTTP message.
- **Routing/authority:** `Host`, authority/target thông tin, điều kiện dùng để chọn origin.
- **Status:** status code và các pseudo-headers `:status`, `:method`, `:path`.
- **Media/content processing cần biết từ đầu:** `Content-Type`, `Content-Encoding` khi bên nhận phải chọn decoder/parser trước khi đọc content.
- **Authentication/authorization hoặc policy phải quyết định sớm:** không đặt credential, xác thực truy cập hoặc quyết định bảo mật ở cuối.
- **Cache/policy field phải được xử lý trước content:** tránh phụ thuộc trailer để thay `Cache-Control`, `Location`, cookies hoặc validators cần sớm.

Không phải mọi trường trong danh sách cảnh báo đều bị **cấm bằng cùng một câu quy phạm** ở mọi chuẩn/phiên bản. Điểm thực hành là: trailer **không được làm thay đổi cách xử lý đã xảy ra**, và nhiều intermediary có thể loại bỏ hoặc không sử dụng trailer. Cần kiểm tra yêu cầu chính xác của từng field, thay vì tự thêm bất kỳ header nào vào cuối.

## 13. `Content-Digest`: kiểm tra toàn vẹn cuối luồng

Ví dụ content là ASCII `hello`, dài đúng **5 byte**. Một giá trị SHA-256 hợp lệ cho các content bytes này là:

```text
Content-Digest: sha-256=:LPJNul+wow4m6DsqxbninhsWHlwfp0JecwQzYpOLmCQ=:
```

Giá trị trên dùng cú pháp structured field digest (byte sequence bọc bởi dấu hai chấm) của `Content-Digest`; không nên biến nó thành một string tùy ý hoặc nhầm với một trường `Content-MD5` cũ.

Ví dụ HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked
Trailer: Content-Digest

5
hello
0
Content-Digest: sha-256=:LPJNul+wow4m6DsqxbninhsWHlwfp0JecwQzYpOLmCQ=:

```

Đây là bản **hiển thị dễ đọc**, còn raw wire dùng CRLF. Content để băm vẫn chỉ là bytes `hello`; các chunk-size lines và trailing header lines **không được đưa vào input hash**.

### Quy trình kiểm tra hợp lý

1. Nhận body và trailer theo đúng **HTTP framing**.
2. Tính digest trên **đúng content octets theo specification**.
3. Sau khi đã đọc đến trailer và stream kết thúc hợp lệ, trích giá trị `Content-Digest`.
4. Kiểm tra algorithm, cú pháp và giá trị digest được hỗ trợ.
5. So sánh giá trị đã tính với trailer, theo chính sách ứng dụng.
6. Chỉ công bố dữ liệu như hoàn chỉnh nếu cả **HTTP**, **digest** và **nghiệp vụ** đều đạt.

### Digest không tự là chứng thực nguồn gốc

Nếu một bên có thể sửa cả content và field digest, nó có thể tạo digest mới khớp với content đã sửa. **Digest tự thân kiểm tra tính nhất quán, không phải chữ ký số hoặc bằng chứng người gửi.** HTTPS bảo vệ kênh giữa hai HTTP peers; nếu cần bảo đảm end-to-end qua nhiều bên trung gian hoặc về mặt nghiệp vụ, xem xét cơ chế xác thực/chữ ký và trust model thích hợp.

### Nội dung đã nén cần tính trên đúng bytes

Nếu `Content-Encoding: gzip`, bytes content ở tầng HTTP đã được gzip. Không lấy JSON string sau khi framework giải nén rồi so với `Content-Digest` trên encoded content một cách tùy tiện. `Content-Digest` và `Repr-Digest` có ngữ nghĩa khác nhau; hãy xác minh **field definition** và bytes được băm trước khi kết luận mismatch.

## 14. Digest header so với digest trailer: đánh đổi giữa buffering và xác minh muộn

Hai cách triển khai đều có thể hợp lý tùy traffic:

| Phương án | Quy trình sender | Ưu điểm | Hạn chế |
|---|---|---|---|
| Digest nằm ở initial header | Tạo/biết digest **trước** khi phát body | Client nhìn thấy giá trị sớm, hỗ trợ rộng hơn | Có thể cần precompute, buffer hoặc metadata lưu sẵn |
| Digest nằm ở trailer | Hash **trong lúc** stream body rồi gửi digest cuối | Giảm nhu cầu biết toàn body từ đầu | Cần trailer support end-to-end; xác minh chỉ sau khi đã tải |
| Digest ở metadata endpoint riêng | Client tải metadata/hash đã lưu rồi tải content | Phù hợp file/job có version rõ | Cần đồng bộ version, thêm request |
| Digest/end marker trong format nghiệp vụ | Ví dụ NDJSON footer có count/hash | Dễ dùng với parser line-oriented | Phải định nghĩa/validate format, không phải HTTP trailer |

**Đừng gửi kết quả vào trạng thái `READY` trước khi trailer được xác minh** nếu digest là yêu cầu bắt buộc. Với streaming xử lý từng record có side effect, cần staging/rollback hoặc idempotent design vì digest chỉ được biết **sau cuối body**.

## 15. gRPC: status nghiệp vụ có thể nằm ở HTTP trailers

Trong gRPC trên HTTP/2, HTTP status và RPC status là hai tầng khác nhau. Một response có thể có initial headers và DATA chứa message frames; **trailing metadata** mang trạng thái cuối:

```text
Initial HTTP/2 response headers:
  :status: 200
  content-type: application/grpc

DATA frames:
  [gRPC messages]

Trailing HEADERS:
  grpc-status: 0
  grpc-message: ...
  END_STREAM
```

Đây là ví dụ cấu trúc, không phải nội dung gRPC frame hoàn chỉnh. `grpc-status: 0` thường biểu thị RPC success; giá trị khác 0 là lỗi gRPC được định nghĩa bởi protocol. **HTTP `200` không mặc định bằng gRPC success.**

### Điều gì xảy ra nếu proxy bỏ trailer?

- gRPC client có thể không nhận được `grpc-status` mà nó cần.
- RPC có thể bị đánh dấu lỗi protocol/unknown/incomplete dù các DATA frames trước đó đã được nhận.
- Một gateway không hỗ trợ gRPC trailers hoặc chuyển sang kiểu HTTP không tương thích có thể làm hỏng semantics RPC.
- Các giao thức chuyển đổi như **gRPC-Web** có cách đóng gói và hỗ trợ khác, không được coi là HTTP/2 gRPC native giống hệt nhau.

**Không tự thay gRPC trailer bằng một JSON field trong HTTP body** nếu chưa thay toàn bộ protocol contract. Với gRPC, hãy dùng gRPC-aware client/gateway và kiểm thử status/trailer end-to-end.

## 16. HTTP trailer khác footer hoặc event cuối trong body

Đối với NDJSON:

```text
{"type":"record","id":"O-501"}
{"type":"record","id":"O-502"}
{"type":"end","count":2}
```

`{"type":"end","count":2}` là **một dòng content** theo hợp đồng NDJSON, không phải trailer field của HTTP. Nếu server dùng chunked, cả ba dòng vẫn nằm trong body content.

| Đặc điểm | HTTP trailer | NDJSON footer |
|---|---|---|
| Vị trí | Sau content ở vùng metadata HTTP | Bên trong content, thường cuối file/stream |
| Parser | HTTP client/protocol stack | Parser NDJSON của ứng dụng |
| Có thể bị intermediary bỏ riêng? | Có tùy support/policy | Intermediary giữ nguyên content thì không thể bỏ riêng footer mà không biến đổi body |
| Ghi vào file download nội dung? | **Không** | **Có** nếu lưu nguyên NDJSON stream |
| Có thể dùng cho count/checksum? | Nếu field spec và stack hỗ trợ | Nếu API contract định nghĩa |
| Cách xác minh | Sau trailer/stream end | Sau khi parse end record và body hoàn tất |

**Không dùng “dòng cuối cùng của JSON” như bằng chứng thay cho HTTP framing.** Một server có thể ghi footer rồi connection đứt **trước last chunk**; trailer hoặc footer nội dung đã thấy cũng không sửa được HTTP message incomplete.

## 17. Trailer có thể xuất hiện ở request và response không?

Có, về mặt giao thức cả **request message** và **response message** đều có thể mang trailer trong điều kiện phiên bản và field definition cho phép. Ví dụ upload body lớn có digest tính khi client gửi dần.

```text
Client POST upload (H1):
  Initial headers:
    POST /v1/uploads HTTP/1.1
    Transfer-Encoding: chunked
    Trailer: Content-Digest

  Chunks:
    [encoded content bytes...]
    0
  Trailer section:
    Content-Digest: ...
```

Đây là sơ đồ, không phải raw request đầy đủ. **Vấn đề triển khai:** nhiều HTTP client libraries không có API tạo request trailers; server/gateway có thể buffer upload, reject coding không được hỗ trợ hoặc bỏ trailer. Không tự tạo request bằng string nối “ở cuối” rồi hy vọng thư viện HTTP hiểu.

### Tại sao request trailer cũng không nên mang authorization?

Server có thể cần quyết định quyền và giới hạn trước khi chấp nhận/đọc nhiều MB body. Nếu authorization chỉ xuất hiện sau khi upload hoàn tất, server không thể dùng nó theo mô hình kiểm soát sớm thông thường. Authentication/authorization phải được thực hiện bằng cơ chế phù hợp **trước khi** tiêu thụ nội dung không tin cậy.

## 18. Sender có thể tạo trailer nhưng receiver không nhất thiết thấy

Hãy chia một đường đi nhiều hop:

```mermaid
sequenceDiagram
    participant O as Origin
    participant G as API Gateway
    participant P as CDN / Reverse Proxy
    participant C as Client
    O-->>G: H1 chunked content + Content-Digest trailer
    Note over G: Có hỗ trợ lấy và chuyển trailer không?
    G-->>P: H2 DATA + trailing HEADERS, nếu hỗ trợ
    Note over P: Có chuyển trailer đến egress client không?
    P-->>C: Response bytes
    Note over C: HTTP library có expose trailer API không?
```

Trailer có thể bị mất hoặc không quan sát được tại **ba tầng**:

1. **HTTP sender implementation:** tính metadata nhưng không có API để phát trailer thực.
2. **Intermediary:** nhận được trailer nhưng không forward, không chuyển đúng khi đổi phiên bản, hoặc buffer rồi bỏ.
3. **Client library/API:** HTTP stack đã nhận nhưng chỉ đưa body cho ứng dụng, không có accessor trailer đáng tin cậy.

**Vì thế, chỉ thấy trailer ở origin log không chứng minh client ứng dụng đã thấy nó.** Cần kiểm tra bên nhận cuối qua đúng thư viện, phiên bản, HTTP negotiation và topology thực tế.

## 19. Những gì xảy ra khi proxy chuyển đổi HTTP version

Một API gateway có thể xử lý H1 từ origin, H2 tới CDN, H3 tới browser. Mỗi hop có cách framing riêng, nên **trailer cũng phải được chuyển đổi theo phiên bản**, không thể copy raw bytes.

| Chuyển đổi | Xử lý content | Xử lý trailer đúng về mặt khái niệm |
|---|---|---|
| H1 chunked → H2 | **Dechunk**, gửi bytes trong DATA frames | Đưa các trailer fields được phép vào **trailing HEADERS**, nếu stack hỗ trợ |
| H1 chunked → H3 | Dechunk, gửi DATA trên QUIC stream | Chuyển thành trailing HEADERS của H3 |
| H2 → H1 | DATA stream thành H1 content | Nếu giữ trailer, dùng **H1 chunked** và phát trailer sau last chunk; **không CL** |
| H3 → H2 | Giữ content phù hợp | Đưa trailing metadata sang H2 HEADERS |
| H2 → client chỉ nhận body | Có thể stream content | Trailer có thể bị drop/không expose; ứng dụng phải biết hạn chế |
| Upstream có trailer nhưng gateway buffer toàn body | Gateway biết content + trailer sau khi nhận đủ | Chỉ chuyển thành initial headers nếu **field semantics cho phép**, không mạo nhận mọi trailer là header thường |

### Reframing khác transcoding

**Reframing:** chuyển H1 chunked sang H2 DATA mà **không đổi content bytes**. Hash `Content-Digest` trên content có thể giữ nguyên nếu bytes thực sự không thay đổi và field semantics phù hợp.

**Transcoding:** gateway giải gzip rồi gửi identity, hoặc đổi gzip thành br. Lúc này **content bytes đã thay đổi**, nên Content-Digest cũ có thể **không còn đúng** nếu field đó bao phủ encoded bytes của bản trước. Cần tính lại digest theo definition, cập nhật `Content-Encoding`, `Content-Length` nếu dùng, validators/cache/range metadata.

**Lỗi dễ mắc:** gateway nhận `Trailer: Content-Digest` rồi chỉ forward **tên field** trong initial headers nhưng không forward **giá trị trailer** ở cuối. Client thấy “sẽ có digest” nhưng thực tế không nhận được digest cần để xác minh.

## 20. Bảng kiểm khả năng trailer của HTTP libraries và runtime

Khả năng nhận/gửi trailer **không đồng đều** giữa ngôn ngữ, phiên bản thư viện, adapter và protocol backend. Bảng dưới chỉ là **định hướng triển khai**, không phải lời hứa mọi phiên bản hiện có đều hỗ trợ:

| Môi trường | Điều thường có thể làm | Điều phải kiểm tra trước khi phụ thuộc |
|---|---|---|
| **Java JDK 11 `java.net.http.HttpClient`** | Đọc body và initial response headers | Không dựa vào một `HttpResponse.trailers()` tiêu chuẩn có sẵn trong Java 11; kiểm tra API/JDK version thực |
| **JDK `com.sun.net.httpserver.HttpServer`** | Gửi response length cố định hoặc chunked qua `sendResponseHeaders` | Không suy rằng `getResponseHeaders().set(...)` sau khi gửi body sẽ tạo trailer; cần API được hỗ trợ rõ ràng |
| **Netty / Reactor Netty / servlet container** | Có thể có low-level metadata/trailing header handling | Feature phụ thuộc phiên bản, HTTP/1.1 hoặc H2 backend và adapter |
| **Node.js HTTP/1.x** | Có APIs gửi/nhận trailers ở lớp HTTP cụ thể | Phải dùng đúng response/request APIs và đảm bảo chunked/framing |
| **Go `net/http`** | Có cơ chế trailer fields trên request/response | Thứ tự khai báo, thời điểm đọc body xong, proxy và protocol-specific behavior |
| **Browser `fetch`** | Browser xử lý HTTP framing và trả content | Không thiết kế business correctness dựa trên một API truy cập trailers portable trên mọi browser |
| **Browser `EventSource`** | Parse SSE event-stream | Không biến HTTP trailer thành SSE event hoặc ngược lại |
| **gRPC native HTTP/2 client** | Xử lý gRPC status/trailing metadata theo protocol | Gateway phải hỗ trợ đúng gRPC trailers và version/proxy mode |
| **gRPC-Web client** | Dùng protocol/gateway riêng cho browser | Cách mang trailing status khác native H2; không coi như Fetch generic |
| **CDN/reverse proxy** | Có thể giữ, chuyển đổi, buffer hoặc loại trailer | Kiểm tra cấu hình, version, streaming mode, cache path, edge behavior |
| **curl / HTTP diagnostic tools** | Có thể quan sát wire/trailers trong test | Cách hiển thị phụ thuộc phiên bản, options và mode decode |

**Không có bảng tĩnh nào thay được integration test end-to-end**. Một framework có API “trailers” ở server nhưng client SDK hoặc CDN phía trước không chuyển tiếp thì contract vẫn thất bại.

### Bốn câu hỏi nên hỏi trước khi chọn trailer

1. **Sender**: thư viện có thật sự xuất trailing fields **sau bytes content** không?
2. **HTTP version**: trên H1 có dùng chunked, trên H2/H3 có trailing HEADERS không?
3. **Intermediary**: mỗi hop giữ/đổi đúng, không buffer/drop bất ngờ không?
4. **Consumer**: API ứng dụng có truy cập các giá trị đó **sau body completion** và phân biệt được khi bị thiếu không?

Nếu bất kỳ câu nào chưa có bằng chứng, **không dùng trailer làm nguồn duy nhất cho quyết định bắt buộc**.

## 21. Vì sao HTTP client có thể đọc body mà không có trailer accessor?

Một library có thể làm các bước:

```mermaid
flowchart TD
    A["Nhận H1 chunked / H2-H3 frames"] --> B["HTTP parser kiểm tra framing"]
    B --> C["Trả content bytes cho BodyHandler/ReadableStream"]
    B --> D["Đọc trailer section/trailing HEADERS cuối stream"]
    D --> E{"Public API expose trailer?"}
    E -- "Có" --> F["Ứng dụng có thể đọc giá trị sau body end"]
    E -- "Không" --> G["Trailer bị ẩn/bỏ qua ở tầng application"]
    C --> H["Ứng dụng parse JSON/CSV..."]
```

Có nhiều nguyên nhân:

- **Thiết kế API:** BodyHandler trả String, byte array hoặc stream, còn trailer metadata không có nơi chứa tương ứng.
- **Khả năng phiên bản:** trailer support được bổ sung ở thư viện/runtime mới hơn, nhưng SDK cũ không expose.
- **Tối ưu/đóng stream:** reader ngừng sớm, cancel hoặc không tiêu thụ hết body nên trailer chưa đến.
- **Proxy transformation:** intermediary đã giải framing nhưng không chuyển trailing fields xuống.
- **Bảo mật và semantics:** thư viện có thể cố ý bỏ những field không được phép dùng ở trailer.

### Tại sao initial headers không đủ?

Lời gọi như `response.headers()` thường cho **initial header section**. Không được mặc định rằng một field xuất hiện cuối stream sẽ tự được thêm vào cùng map rồi code có thể đọc ngay. Một số implementation có thể cung cấp accessor riêng sau completion; một số không.

**Phải đọc tài liệu API và kiểm thử bản runtime đang dùng**, đặc biệt nếu code cần digest hoặc trạng thái RPC cuối.

## 22. Đọc chưa hết body thì trailer ở đâu?

Trailer chỉ xuất hiện **sau khi content đã được gửi/nhận đầy đủ** theo framing. Nếu client:

- Gọi `InputStream.read()` một lần rồi đóng stream.
- Đọc nửa response xong `AbortController.abort()`.
- Dừng vì giới hạn bytes hoặc validation error.
- Mất kết nối trước last chunk / trailing HEADERS.

... thì client **không có cơ sở** để coi trailer bắt buộc đã được nhận hoặc đã được kiểm tra.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant S as Sender
    S-->>C: Initial response headers
    S-->>C: Content bytes 1
    Note over C: Xử lý tạm, chưa thấy trailer
    S-->>C: Content bytes 2
    S-->>C: Last chunk / trailing HEADERS
    Note over C: Trailer có thể có, chỉ khi stream complete
    Note over C: Verify digest / gRPC status / contract
```

### Tác động tới streaming side effects

Nếu client đưa từng record vào database ngay khi nhận mà cuối stream mới thấy digest mismatch, **quá muộn để coi mọi record vừa ghi là đáng tin** nếu không có transaction/staging/compensation. Thiết kế an toàn:

1. Parse và validate từng record theo giới hạn.
2. Lưu vào vùng **staging** hoặc trạng thái `PENDING`.
3. Đợi framing complete và trailer bắt buộc đến.
4. Verify digest hoặc trạng thái ứng dụng theo contract.
5. Chỉ sau đó commit/publish kết quả.

Nếu stream quá dài hoặc vô hạn, một trailer cuối stream có thể **không bao giờ xuất hiện trong phiên còn mở**. Với SSE sống lâu, nên dùng event IDs/heartbeats/checkpoints theo hợp đồng thay vì đợi một trailer để xác nhận mỗi event.

## 23. Truncated body và truncated trailer: lỗi nào xảy ra?

HTTP/1.1 chunked message không hoàn chỉnh khi chưa có last chunk hoặc trailer section chưa kết thúc đúng grammar.

| Quan sát | Kết luận ở tầng HTTP | Hệ quả cho ứng dụng |
|---|---|---|
| Đã nhận đủ data bytes của một chunk nhưng chưa có `0` | **Chưa hoàn chỉnh** | Không dùng như complete representation |
| Đã nhận `0\\r\\n` nhưng trailer field bị cắt trước CRLF | **Chưa hoàn chỉnh/malformed** | Không công nhận trailer |
| Đã nhận `0\\r\\n\\r\\n` không có fields | **H1 framing hoàn chỉnh** | Nếu app bắt buộc digest nhưng không có → application failure |
| `Trailer: Content-Digest` có từ đầu nhưng cuối không có digest | Framing **có thể hoàn chỉnh** | App contract thiếu digest; không tự hợp thức hóa |
| H2 trailing HEADERS nhận đủ và `END_STREAM` | Framing complete | Verify field và business semantics tiếp |
| H2 `RST_STREAM` trước trailer | Stream chưa hoàn tất | Không suy gRPC/digest success |
| H3 reset trước trailing HEADERS | Stream chưa hoàn tất | Lỗi transport/stream, không dùng trailer ảo |
| Receiver cố tình cancel sau 1 MiB | Client chưa đọc hết | Intentional cancel, không kết luận sender đã gửi thiếu |

**Quan trọng:** trailer được công bố trước bằng `Trailer` nhưng không xuất hiện ở cuối **không nhất thiết khiến HTTP framing sai** nếu chunked stream vẫn kết thúc hợp lệ. Tuy nhiên, nếu protocol ứng dụng coi field ấy là bắt buộc, đó là **lỗi hợp đồng ứng dụng** cần từ chối dữ liệu.

### Không dùng `Content-Digest` để che CL/TE lỗi

Nếu HTTP/1.1 sender gửi `Content-Length` sai hoặc trộn `Transfer-Encoding` với `Content-Length`, trailer digest “khớp” **không sửa được framing**. HTTP layer phải reject/handle mơ hồ theo quy tắc trước.

## 24. Cache, redirect, content negotiation và trailer

### Caching

Trailer không thay thế `Cache-Control`, `ETag`, `Vary` hoặc headers cần thiết từ đầu cho quyết định cache. Các caches có thể bỏ qua trailer khi lưu representation; không xây chiến lược cache dựa hoàn toàn vào “ETag xuất hiện cuối body” nếu đường truyền không đảm bảo hỗ trợ.

Nếu response bị cắt trước trailer digest, cache không được mạo nhận một stored response thiếu bytes là complete representation. Cache semantics cho partial responses có quy tắc riêng; việc giữ một phần hợp lệ trong một số tình huống **không đồng nghĩa có thể phục vụ nó như bản hoàn chỉnh**.

### Redirect

Một `307` rồi một `200` là **hai responses khác nhau**. Trailer của response 200 **không thuộc** response 307; không dùng trailer để thông báo địa chỉ redirect đã cần xử lý trước khi tải body.

### Content negotiation

`Accept: application/json` và `Accept-Encoding: gzip, br` có thể dẫn tới các selected representations khác nhau. Nếu digest field được tính trên **content bytes**, phải xác định đúng variant/coding và bytes dùng tính digest. Ví dụ:

```text
Variant A: identity JSON bytes → digest A
Variant B: gzip bytes của cùng JSON → digest B (thường khác A)
```

Không suy digest B của gzip bằng digest A của JSON chỉ vì chúng giải nén thành cùng object. Khi gateway chuyển coding, phải xem lại digest, Content-Encoding, validators và `Vary: Accept-Encoding`.

### Byte ranges

`Range: bytes=...` hoạt động trên bytes của **selected representation** theo HTTP semantics. Một partial response `206` có metadata riêng, không được dùng trailer digest trên một dải tùy ý để kết luận toàn resource đã được xác thực nếu digest contract không hỗ trợ điều đó.

## 25. Vì sao không nên đặt status, auth hoặc cache policy ở trailer?

### HTTP status không thể đổi sau khi phát content

Server đã gửi `HTTP/1.1 200 OK` rồi phát body. Cuối stream phát `X-Status: 500` trong trailer **không biến response thành `500 Internal Server Error`**. Nếu có lỗi sau khi gửi headers, ứng dụng cần cơ chế lỗi **trong protocol riêng**, trailer field đã được đặc tả (như gRPC) hoặc hủy stream.

### Auth cần được thực thi trước data

Nếu authorization chỉ nằm ở trailer, server/proxy phải đọc toàn bộ upload rồi mới biết có cho phép xử lý không — không phù hợp kiểm soát sớm và có rủi ro tài nguyên. Auth phải được kiểm tra trước khi cấp quyền dùng tài nguyên hoặc xử lý side effects.

### Cache/route decisions đã xảy ra

Gateway cần biết route/origin và cache policy từ đầu. Một trailer `Cache-Control: no-store` đến **sau khi dữ liệu đã được forward hoặc cache handling đã bắt đầu** có thể bị bỏ qua, và thiết kế phụ thuộc vào nó là thiếu tin cậy.

### Content-Type và Content-Encoding cần cho parser

Nếu parser đã bắt đầu decode bytes dưới giả định JSON identity mà cuối body mới thấy trailer `Content-Encoding: gzip`, toàn quá trình trước đã sai. Gửi đúng media type/coding trong **initial headers** để bên nhận xử lý ngay từ đầu.

## 26. Java localhost: phát trailer H1 với `ServerSocket` để quan sát wire

JDK `com.sun.net.httpserver.HttpServer` đơn giản và hữu ích cho nhiều bài HTTP, nhưng **không nên giả định** việc thêm field vào `HttpExchange.getResponseHeaders()` sau khi response bắt đầu sẽ tạo trailer. Để minh họa chính xác vị trí raw bytes của H1 trailer, ví dụ dưới dùng **Java `ServerSocket` trên loopback** và viết một response đã xác định trước.

### Bốn tình huống trên cùng một server

| Endpoint | Nội dung | HTTP framing | Kỳ vọng |
|---|---|---|---|
| `/with-trailer` | `hello` + Content-Digest hợp lệ | Chunked + trailer hoàn chỉnh | HTTP complete; có thể verify digest nếu client truy cập được |
| `/missing-trailer` | `hello` | Chunked kết thúc hợp lệ nhưng không có Content-Digest | HTTP complete; **contract fail** nếu digest bắt buộc |
| `/broken-trailer` | `hello` + trailer field bị cắt | Không có trailer section end | **HTTP incomplete/malformed** |
| `/wrong-digest` | `hello` + digest tính từ `world` | Chunked/trailer kết thúc hợp lệ | HTTP complete; **integrity verification fail** |
| `/plain` | `hello` | Content-Length: 5 | HTTP complete, không trailer |

### Java code tự chứa cho local demo

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

public class TrailerWireDemoServer {
    private static final int PORT = 8112;

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                PORT, 16, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("http://127.0.0.1:" + PORT);
            while (true) { // Kết thúc thủ công bằng Ctrl+C.
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(4000);
                    handle(socket);
                } catch (IOException error) {
                    System.err.println(
                        "Local demo connection failed: " +
                        error.getClass().getSimpleName());
                }
            }
        }
    }

    private static void handle(Socket socket) throws Exception {
        BufferedReader in = new BufferedReader(
            new InputStreamReader(
                socket.getInputStream(),
                StandardCharsets.US_ASCII));
        String requestLine = in.readLine();
        if (requestLine == null) return;

        // Chỉ minh họa GET, một request/connection.
        int headers = 0;
        String line;
        while ((line = in.readLine()) != null && !line.isEmpty()) {
            if (++headers > 50) {
                throw new IOException("Too many request headers");
            }
        }
        if (line == null) return;

        OutputStream out = socket.getOutputStream();
        if (!requestLine.startsWith("GET ")) {
            ascii(out, "HTTP/1.1 405 Method Not Allowed\r\n" +
                "Allow: GET\r\nContent-Length: 0\r\n" +
                "Connection: close\r\n\r\n");
            return;
        }

        String path = requestLine.split(" ")[1];
        if ("/plain".equals(path)) {
            ascii(out, "HTTP/1.1 200 OK\r\n" +
                "Content-Type: text/plain; charset=utf-8\r\n" +
                "Content-Length: 5\r\nConnection: close\r\n\r\n");
            ascii(out, "hello");
            out.flush();
            return;
        }

        if (!path.equals("/with-trailer") &&
            !path.equals("/missing-trailer") &&
            !path.equals("/broken-trailer") &&
            !path.equals("/wrong-digest")) {
            ascii(out, "HTTP/1.1 404 Not Found\r\n" +
                "Content-Length: 0\r\nConnection: close\r\n\r\n");
            return;
        }

        ascii(out, "HTTP/1.1 200 OK\r\n" +
            "Content-Type: text/plain; charset=utf-8\r\n" +
            "Transfer-Encoding: chunked\r\n" +
            "Trailer: Content-Digest, Server-Timing\r\n" +
            "Connection: close\r\n\r\n");

        // Chunk size 5 hex, 5 bytes content; sau đó last chunk 0.
        ascii(out, "5\r\nhello\r\n0\r\n");

        if (path.equals("/missing-trailer")) {
            ascii(out, "\r\n");
        } else if (path.equals("/broken-trailer")) {
            // Cố tình cắt ở giữa field line, không kết thúc CRLF.
            ascii(out, "Content-Digest: sha-256=:");
        } else {
            String input = path.equals("/wrong-digest")
                ? "world" : "hello";
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(input.getBytes(StandardCharsets.US_ASCII));
            String base64 = Base64.getEncoder().encodeToString(hash);
            ascii(out, "Content-Digest: sha-256=:" +
                base64 + ":\r\n" +
                "Server-Timing: db;dur=12\r\n\r\n");
        }
        out.flush();
        // Socket đóng khi trả về main loop.
    }

    private static void ascii(OutputStream out, String value)
            throws IOException {
        out.write(value.getBytes(StandardCharsets.US_ASCII));
    }
}
```

### Những điều cần hiểu trước khi thử

- Chỉ lắng nghe `127.0.0.1:8112`, không dùng Internet hay endpoint không thuộc quyền kiểm thử.
- `/with-trailer` tạo **digest động bằng SHA-256 trên bytes `hello`**, tránh giả định một giá trị hash không được tính.
- `/wrong-digest` tạo digest trên `world` nhưng body là `hello`; **HTTP framing vẫn hoàn chỉnh**, chỉ phép kiểm integrity **phải thất bại nếu client kiểm tra**.
- `/missing-trailer` có header `Trailer: ...` nhưng không gửi field thực tế. Về **framing**, last chunk/trailer section vẫn kết thúc hợp lệ; ứng dụng yêu cầu digest phải coi là thiếu.
- `/broken-trailer` cố ý kết thúc socket trước khi trailer field line hoàn chỉnh; dùng để quan sát parser failure trong môi trường cô lập.
- Server parser request cố ý **rất giản lược**, không kiểm tra request-line length, smuggling cases, multi-request keep-alive, concurrency, TLS hoặc authentication. **Không được dùng trong production**.
- HTTP/1.1 client không hứa phải hiển thị trailer trong API ứng dụng; để kiểm tra raw bytes dùng công cụ diagnostic và mode phù hợp.

### Cần phân biệt lỗi chương trình demo với lỗi HTTP

Một client có thể báo exception trong `/broken-trailer`, nhưng loại exception/log phụ thuộc HTTP implementation. Với `/wrong-digest`, client **có thể không báo lỗi gì nếu không hề xác minh digest**. Vì thế cần phân biệt “parser HTTP nhận xong” và “ứng dụng đã thực hiện kiểm tra integrity”.

## 27. Java `HttpClient`: đọc body không đồng nghĩa đã đọc được trailer field

Ví dụ Java 11+ sau kết nối tới local demo, dùng `BodyHandlers.ofInputStream()`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.nio.charset.StandardCharsets;

public class TrailerBodyClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "http://127.0.0.1:8112/with-trailer"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        byte[] content;
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected status " + response.statusCode());
            }
            content = body.readAllBytes(); // Demo 5 bytes, không dùng cho body lớn.
        }

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content bytes: " + content.length);
        System.out.println(new String(
            content, StandardCharsets.UTF_8));
        System.out.println("Initial headers: " +
            response.headers().map());

        // Ví dụ này KHÔNG chứng minh Content-Digest trailer
        // đã được expose hoặc xác minh qua API HttpResponse.
        System.out.println(
            "Digest trailer verification: NOT PERFORMED");
    }
}
```

### Bài học từ code

- Khi status `200` xuất hiện, body **có thể vẫn đang được đọc**; với streaming handler, phải đọc hết mới biết HTTP stack hoàn tất.
- Initial headers có thể chứa `Trailer: Content-Digest, Server-Timing`. Đây chỉ là **tên dự kiến**, không phải digest.
- Java `HttpResponse.headers()` trong cách dùng này **không phải bằng chứng** có accessor cho trailing fields.
- Với **Java 11**, không viết `response.trailers()` như thể đây là phương thức chuẩn có sẵn. Muốn ứng dụng dùng trailer thực sự, cần **kiểm tra JDK/runtime/library** và chọn HTTP client có trailing metadata API thích hợp.
- Nếu ứng dụng bắt buộc verify digest trailer mà stack hiện tại không expose, **đừng tuyên bố operation thành công theo chính sách đó**; dùng thư viện khác hoặc đổi hợp đồng dữ liệu.

### Vì sao không tự nối chuỗi vào `HttpRequest`?

Thêm `"0\\r\\nContent-Digest: ..."` vào body publisher của một HTTP client high-level không biến nó thành HTTP trailer. Với API body thường, chuỗi ấy trở thành **content bytes**; HTTP stack tự quản lý framing. Muốn gửi request trailers phải dùng API hỗ trợ thật hoặc một protocol implementation thích hợp.

## 28. `curl`: quan sát trailer và kiểm tra các đường đi

Biên dịch/chạy Java server test trong môi trường học riêng:

```bash
javac TrailerWireDemoServer.java
java TrailerWireDemoServer
```

Ở terminal khác, dùng `curl`:

```bash
# H1 raw mode: xem các chunk-size lines và trailer cuối body.
curl --http1.1 --raw -i \
  -H 'TE: trailers' \
  -H 'Connection: TE' \
  http://127.0.0.1:8112/with-trailer

# Dự kiến có digest nhưng không có trailer field thực.
curl --http1.1 --raw -i \
  http://127.0.0.1:8112/missing-trailer

# Trailer bị cắt trước CRLF cuối.
curl --http1.1 --raw -i \
  http://127.0.0.1:8112/broken-trailer

# Framing đủ nhưng digest không khớp content.
curl --http1.1 --raw -i \
  http://127.0.0.1:8112/wrong-digest

# So sánh một CL response không trailer.
curl --http1.1 -i http://127.0.0.1:8112/plain
```

### Một số lưu ý quan trọng khi quan sát

| Tùy chọn | Vai trò | Không nên suy |
|---|---|---|
| `--http1.1` | Yêu cầu H1 để thấy chunked | Không chứng minh H2/H3 không dùng trailer |
| `--raw` | Tắt việc curl tự decode transfer/content coding | Output raw có thể chứa **chunk metadata**, không phải text content sạch |
| `-i` | In status/headers với output | Không hứa mọi trailer được định dạng riêng như header đầu |
| `-v` | Thông tin request, response, connection | Có thể in headers nhạy cảm; chỉ dùng môi trường an toàn |
| `-D -` | Ghi header information vào stdout | Cách xử lý trailers có thể tùy curl version |
| `-o FILE` | Ghi output vào file | Nếu dùng raw, file có thể bao gồm chunk framing |

Nếu chỉ dùng `curl -i`, curl thường thực hiện HTTP transfer decoding rồi in content `hello`; cách **hiển thị hoặc giữ trailer** còn phụ thuộc phiên bản/option. Với `--raw` H1, mục tiêu là **nhìn rõ byte chunked**, không phải thử chứng minh application nào cũng có trailer accessor.

### Windows PowerShell

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Dùng `curl.exe` để gọi binary curl:

```powershell
curl.exe --http1.1 --raw -i -H "TE: trailers" -H "Connection: TE" http://127.0.0.1:8112/with-trailer
curl.exe --http1.1 --raw -i http://127.0.0.1:8112/broken-trailer
```

**Không chạy các test malformed/truncated này lên hệ thống công khai hoặc của bên thứ ba** nếu chưa có quyền thử nghiệm rõ ràng. Toàn bộ bài tập sử dụng endpoint loopback do bạn sở hữu.

## 29. Browser `fetch`: đọc body được không có nghĩa dùng trailer được

Một browser có thể nhận response HTTP/2 hoặc HTTP/3 chứa trailing HEADERS. JavaScript `fetch()` lại cung cấp một **web API mức cao**; không nên cho rằng nó có một phương thức trailer portable và ổn định như `response.headers.get("Content-Digest")` ở mọi trình duyệt.

Ví dụ:

```javascript
async function readBodyButDoNotAssumeTrailer(url) {
  const response = await fetch(url, {
    headers: { Accept: "application/octet-stream" }
  });
  if (!response.ok) {
    throw new Error("HTTP status " + response.status);
  }

  // Headers này là thông tin mà Fetch expose; không phải
  // một trailer accessor đáng tin cậy cho mọi browser.
  const announced = response.headers.get("Trailer");
  const content = await response.arrayBuffer();
  console.log("Trailer announced:", announced);
  console.log("Body bytes delivered to JS:", content.byteLength);

  // KHÔNG được in "digest verified" nếu ứng dụng
  // chưa truy cập và xác minh digest thật sự.
  return content;
}
```

### Hai hiểu lầm cần tránh

1. **Header `Trailer: Content-Digest` không phải chính giá trị digest.** Việc browser trả về tên đó trong header map (nếu đọc được) không chứng minh trailing field đã tới.
2. **`response.arrayBuffer()` resolve không tự làm Content-Digest verification.** Browser kiểm tra HTTP framing/decoding theo implementation, nhưng business policy bắt buộc digest cần bước xác minh riêng.

Trong **cross-origin requests**, CORS còn giới hạn những response headers mà JavaScript có thể đọc. Trailer support cũng có thể khác theo HTTP version, Service Worker, cache và proxy. **Đừng biến trailer thành dependency bắt buộc trong giao diện browser** nếu chưa kiểm thử chính xác các môi trường được hỗ trợ.

### Nếu phải bảo vệ file download trong browser

Có thể chọn các cách không đòi browser trailer accessor:

- Server công bố digest **trong initial header** nếu đã biết trước.
- Dùng metadata endpoint có digest gắn với **version/ETag** của file.
- Tải file, lấy digest qua kênh/hợp đồng đáng tin và dùng Web Crypto để kiểm tra đúng bytes.
- Dùng signed manifest/metadata thích hợp nếu cần tính xác thực, không chỉ một hash tự khai báo.

Đừng tính hash trên text đã giải nén rồi so với digest trên compressed content. Phải thống nhất **byte representation**, content coding và version.

## 30. Ví dụ API có trailing metadata trong runtime khác: hiểu giới hạn chứ không sao chép mù

Một số runtime **thực sự** hỗ trợ trailer ở HTTP/1.x. Ví dụ conceptual với Node.js `node:http`:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  res.writeHead(200, {
    "Content-Type": "text/plain; charset=utf-8",
    "Trailer": "Server-Timing"
  });
  res.write("hello");
  res.addTrailers({ "Server-Timing": "db;dur=12" });
  res.end();
});

server.listen(8113, "127.0.0.1");
```

Đây là một **mẫu HTTP/1.x runtime-specific**, không phải cách làm cho mọi Java/JavaScript framework. Node phải dùng framing cho phép trailers và không gán `Content-Length` mâu thuẫn. Bên nhận Node HTTP/1.x có thể có API trailing metadata riêng; cần đọc tài liệu phiên bản cụ thể để biết khi nào field sẵn có.

### Một ví dụ Go về đọc trailer đúng thời điểm

Trong Go `net/http`, các trường `Response.Trailer` được thiết kế để có thể truy cập **sau khi đọc hết response body**, với điều kiện transport nhận trailer:

```go
resp, err := http.Get("http://127.0.0.1:8112/with-trailer")
if err != nil {
    return err
}
defer resp.Body.Close()

_, err = io.Copy(io.Discard, resp.Body)
if err != nil {
    return err
}

digest := resp.Trailer.Get("Content-Digest")
if digest == "" {
    return errors.New("required digest trailer missing")
}
// Parse digest field, tính digest trên đúng content bytes,
// so sánh và chỉ chấp nhận nếu match.
```

Đây là **mảnh code minh họa**, giả định đã import `errors`, `io`, `net/http` và đặt trong hàm trả `error`; chưa thực hiện digest verification và **không thể coi là code production hoàn chỉnh**. Hành vi qua proxy/version vẫn phải được thử.

**Mục đích của hai ví dụ:** thấy được support khác nhau giữa các API. Không chuyển ví dụ Node hoặc Go sang Java bằng cách gọi những phương thức cùng tên không tồn tại.

## 31. Thông điệp không có content và các trường hợp đặc biệt

HTTP status/method có quy tắc body riêng:

| Tình huống | Có HTTP response content? | Có nên chờ trailer như thể body luôn tồn tại? |
|---|---|---|
| Response của `HEAD` | **Không** | **Không** |
| `1xx Informational` | **Không** | **Không** |
| `204 No Content` | **Không**; CL/TE không hợp lệ | **Không** |
| `304 Not Modified` | **Không** | **Không** |
| `205 Reset Content` | Không được tạo content | Không thiết kế body/trailer nội dung như một success payload |
| `2xx CONNECT` H1 truyền thống | Chuyển sang tunnel | Không đọc tunnel bytes thành HTTP response trailer |
| `200 OK` với content rỗng nhưng chunked hợp lệ | Có thể body zero bytes với framing thích hợp | Trailer tùy field/protocol; không suy luôn có |

**Không nhầm `HEAD` với GET.** HEAD có thể gửi metadata về Content-Length của GET tương ứng nhưng không mang content. Một client kiểm tra HEAD không được chờ last chunk hoặc trailing digest như bắt buộc của một file GET.

**Không nhầm `304` với redirect.** `304 Not Modified` không có content mới; cache dùng stored representation theo validators/cache semantics. Trailer không phải cách để nhét body mới vào 304.

### HTTP/1.0

HTTP/1.0 không có chunked transfer coding theo cơ chế H1.1; một client/chain cũ chỉ hỗ trợ HTTP/1.0 **không thể được giả định hỗ trợ H1.1 trailer**. Khi cần tương thích rộng, dùng initial headers hoặc hợp đồng khác.

## 32. Trailer và bảo mật: ranh giới tin cậy giữa các hop

Trailer có những rủi ro riêng do **metadata đến sau content**, có thể đi qua nhiều parser hoặc bị lọc:

### 32.1. Field không hợp lệ hoặc mơ hồ

Đừng cho phép trailer sửa framing, authority, routing hoặc chính sách đã áp dụng ở headers. Một HTTP parser cần từ chối message malformed và không kết hợp tùy ý các field bị cấm/không phù hợp.

### 32.2. Header/trailer merge không đúng semantics

Một intermediary có thể có cơ chế **kết hợp** field từ trailer vào header map cho một số trường hợp, nhưng không được coi việc này là phép biến đổi an toàn chung cho mọi field. Ví dụ gộp một field phụ thuộc thứ tự hoặc dùng để quyết định authorization sau khi request đã xử lý có thể gây thay đổi hành vi nghiêm trọng.

### 32.3. Trailer bị loại bỏ trong khi ứng dụng không phát hiện

Nếu digest được xem là **bắt buộc**, việc client không đọc được trailer phải làm operation fail hoặc chuyển sang fallback được xác minh. **Không** dùng “trailer không có thì cho qua” trong quy trình phải kiểm chứng toàn vẹn.

### 32.4. Digest chưa phải chữ ký số

SHA-256 giúp phát hiện nội dung không khớp với digest được khai, nhưng digest có thể bị thay cùng content bởi bên có quyền sửa cả hai. Xác thực thực sự cần kênh đáng tin, chữ ký, key hoặc trust model phù hợp.

### 32.5. Metadata quá lớn

Một trailer section có thể gồm nhiều field lines. Server/client/gateway cần giới hạn **số lượng fields, total header/trailer bytes, line size, thời gian đọc và bộ nhớ**, tránh chấp nhận trailers vô hạn sau một body nhỏ.

### 32.6. Kết thúc message chưa hợp lệ

Nếu H1 trailer line bị cắt trước CRLF cuối, H2 trailing HEADERS bị reset, hoặc H3 stream chưa kết thúc hợp lệ, **không** xác minh digest trên một trailing value nửa vời.

## 33. Khi nào nên bỏ HTTP trailer và dùng mô hình khác?

| Yêu cầu thực tế | Hướng thiết kế đáng cân nhắc | Vì sao |
|---|---|---|
| Browser phải verify download trên mọi trình duyệt được hỗ trợ | Initial digest header hoặc metadata resource/manifest | Trailer API không portable |
| File tĩnh có hash đã biết | Digest/ETag metadata có sẵn trong initial response | Không cần đợi cuối mới tính |
| Báo cáo mất vài phút để sinh | `202 Accepted` + job resource + download sau | Dễ kiểm tra trạng thái/metadata |
| NDJSON streaming cần count cuối | End marker/count/checksum trong **NDJSON contract** | Không phụ thuộc support trailer của HTTP client |
| RPC có trạng thái cuối đặc thù | gRPC-aware client và gateway | Trailer là thành phần protocol được định nghĩa |
| Streaming SSE lâu dài | SSE IDs/events/heartbeat/reconnect | Không chờ trailer cuối stream dài hạn |
| Upload cần tránh tạo object hỏng | Staged upload + complete/commit API + checksum | Kiểm tra trước khi publish |
| CDN có thể chuyển gzip↔br | Versioned metadata + digest đúng selected representation | Không giữ digest cũ sau transcoding |
| Middleware không hỗ trợ trailer | Dùng header/footer/metadata endpoint theo hợp đồng | Không tự viết H1 wire framing trong app |

### Mẫu báo cáo bất đồng bộ

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Report service
    participant J as Report job
    C->>S: POST /v1/reports
    S-->>C: 202 Accepted + Location: /v1/jobs/J-42
    S->>J: Tạo report + tính digest
    C->>S: GET /v1/jobs/J-42
    S-->>C: READY + download URL + digest/version
    C->>S: GET /v1/reports/R-42/download
    S-->>C: 200 + Content-Length + known digest metadata
    Note over C: Verify file và commit sau khi body hoàn tất
```

**Nếu việc tính digest trước là khả thi**, giải pháp job + metadata có thể đáng tin và tương thích hơn so với việc bắt buộc client lấy trailer.

## 34. Ma trận kiểm thử trailer từ một hop đến nhiều hop

Chỉ chạy các tình huống malformed hoặc bị cắt trên **loopback/môi trường test có quyền**. Các trường hợp H2/H3 cần harness/framework hỗ trợ đúng phiên bản; **không** tự chèn chunk-size lines vào HTTP/2 để mô phỏng.

| ID | Test case | Quan sát/kết quả cần xác minh |
|---|---|---|
| T01 | H1 chunked có Content-Digest trailer hợp lệ | Framing complete; digest field tới và match nếu consumer có API |
| T02 | H1 chunked có trailer Server-Timing | Metadata đến **sau** body, không nằm trong content |
| T03 | H1 có `Trailer: Content-Digest` nhưng cuối không có field | HTTP framing vẫn có thể complete; **application fail** nếu digest bắt buộc |
| T04 | H1 trailer field line bị cắt trước CRLF | Incomplete/malformed, không xác minh metadata |
| T05 | H1 chunked thiếu last chunk `0` | Framing incomplete, kể cả đã parse body |
| T06 | H1 chunk size công bố N nhưng nhận dưới N bytes | Incomplete chunk data |
| T07 | H1 CL=5 mà cố gửi trailer sau `hello` | Bytes sau CL **không tự là trailer**; không chấp nhận |
| T08 | H1 sender phát đồng thời CL và TE | Message không hợp lệ/mơ hồ, xử lý an toàn |
| T09 | H1 `TE: trailers` + `Connection: TE` | TE được xử lý hop-by-hop, không bảo đảm response có trailer |
| T10 | H2 trailing HEADERS + END_STREAM hợp lệ | Trình nhận H2-aware có thể lấy trailers nếu API hỗ trợ |
| T11 | H2 response chỉ DATA + END_STREAM | Response hợp lệ dù không có trailer |
| T12 | H2 stream reset trước trailing HEADERS | Lỗi stream/incomplete, không coi digest bắt buộc đã có |
| T13 | H3 trailing HEADERS + QUIC stream FIN | Kết thúc đúng cấu trúc; kiểm tra metadata |
| T14 | H3 reset giữa body/trailer | Không coi response hoàn chỉnh |
| T15 | H2/H3 có `Transfer-Encoding: chunked` | Reject/malformed, không copy H1 framing |
| T16 | Gateway H1 chunked → H2, có trailer | Dechunk body, chuyển trailer thành trailing HEADERS nếu hỗ trợ |
| T17 | Gateway H2 → H1, giữ trailer | Tạo H1 chunked đúng, không gửi CL cùng TE |
| T18 | CDN không chuyển trailer | Consumer xác định trailer thiếu, fallback/fail theo contract |
| T19 | Proxy gzip → identity nhưng giữ Content-Digest cũ | Verify phải phát hiện mismatch hoặc gateway phải tính lại digest đúng |
| T20 | Cache nhận message bị cắt trước trailer | Không phục vụ partial như complete representation |
| T21 | Client đọc nửa body rồi cancel | Không đánh dấu trailer verified, cleanup |
| T22 | `/wrong-digest` trong Java demo | Framing complete nhưng **integrity fail** nếu kiểm tra SHA-256 |
| T23 | gRPC HTTP status 200 nhưng `grpc-status` nonzero | RPC fail theo gRPC semantics |
| T24 | gRPC trailer bị proxy bỏ | Client gRPC phải coi thiếu final status theo protocol, không tự báo thành công |
| T25 | Browser Fetch đọc được `Trailer` announcement | Không suy JavaScript đã lấy Content-Digest cuối |
| T26 | HEAD/204/304 không body | Không chờ trailing content metadata như với GET thông thường |
| T27 | Trailer section có quá nhiều fields | Enforce size/count limits, từ chối an toàn |
| T28 | Trailer chứa field điều khiển framing như CL | Không dùng field cuối để đổi message length |
| T29 | NDJSON end marker trong body nhưng H1 chunked chưa hoàn tất | HTTP incomplete, không công bố report |
| T30 | H1 trailer đúng, nhưng app chỉ dùng `BodyHandlers.ofString()` | Không tự coi digest verified chỉ từ body text |

### Assertions quan trọng

- Cần ghi riêng **HTTP_COMPLETED**, **TRAILER_PRESENT**, **TRAILER_VALIDATED**, **BUSINESS_COMPLETED**. Không gộp thành một boolean từ status 200.
- Kiểm thử cùng request với **proxy path bật và tắt**, rồi đối chiếu bytes/fields ở origin và client.
- Kiểm thử trường hợp **không có field `Trailer` ở đầu** nhưng sau đó có field cuối theo implementation, cũng như case khai báo rồi lại thiếu; policy ứng dụng cần rõ.
- Với digest bắt buộc, case field **không tới hoặc không đọc được** phải fail hoặc chuyển fallback đã được xác minh.
- Với file lớn, dùng streaming/bounded memory; test cancellation và timeout khi body còn đang truyền.
- Với H1 chunked, xác minh **last chunk + trailer section end**; với H2/H3, xác minh stream end hợp lệ.

## 35. Quy trình chẩn đoán khi “server bảo có trailer nhưng client không thấy”

```mermaid
flowchart TD
    A["Client không thấy trailer hoặc digest verify fail"] --> B["Xác định protocol ở client: H1/H2/H3"]
    B --> C{"HTTP body/stream đã hoàn tất?"}
    C -- "Không" --> D["Điều tra CL/chunk/stream reset, timeout, cancel"]
    C -- "Có" --> E["Xem origin có phát trailer trên wire thật?"]
    E -- "Không" --> F["Kiểm tra API sender, framing và flush/end"]
    E -- "Có" --> G["So sánh từng hop gateway/CDN"]
    G --> H{"Trailer tới HTTP client stack?"}
    H -- "Không" --> I["Proxy drop, reframe/transcode, version mismatch"]
    H -- "Có" --> J{"Ứng dụng có trailer accessor?"}
    J -- "Không" --> K["Đổi library/hợp đồng; không giả vờ đã verify"]
    J -- "Có" --> L["Kiểm tra field spec, cú pháp digest và đúng bytes"]
    L --> M{"Verifier match và business contract đạt?"}
    M -- "Không" --> N["Reject/stage/rollback theo chính sách"]
    M -- "Có" --> O["Accept kết quả đã xác minh"]
```

### Bước 1 — Phân biệt initial `Trailer` announcement và field ở cuối

Nếu chỉ nhìn thấy:

```http
Trailer: Content-Digest
```

... thì mới biết **tên dự kiến**, chưa biết digest thực tế. Cần quan sát trailing metadata **sau body**.

### Bước 2 — Xác nhận HTTP framing trước

- H1: có `Transfer-Encoding: chunked`, last chunk và trailer section end hợp lệ không?
- H2: trailing HEADERS có được gửi và stream kết thúc bằng `END_STREAM` hợp lệ không?
- H3: trailing HEADERS và QUIC stream end có đầy đủ không?

Nếu framing incomplete, đừng cố lấy một phần trailer để xác minh.

### Bước 3 — So sánh wire ở origin và egress gateway

Origin có thể thấy trailer, gateway upstream nhận được, nhưng downstream proxy biến đổi response rồi bỏ nó. Phải ghi rõ **HTTP version của từng hop** và vị trí streaming/buffering.

### Bước 4 — Kiểm tra khả năng API ứng dụng

Tra cứu tài liệu cụ thể của HTTP client và phiên bản runtime: lấy trailer khi nào, getter/stream lifecycle thế nào, có cần đọc hết body không, lỗi body có được propagate không?

### Bước 5 — Đối chiếu content coding và digest input

Với `Content-Encoding: gzip/br`, ứng dụng có thể nhìn decoded bytes nhưng digest theo semantics lại áp dụng lên encoded content. Nếu so sai tầng, kết quả không khớp dù không có lỗi mạng.

### Bước 6 — Chốt trạng thái nghiệp vụ

Nếu digest bắt buộc không tới, không khớp hoặc gRPC status thiếu, **không công bố kết quả thành công** theo contract. Ghi mã lỗi/metric riêng để phân biệt trailer loss, digest mismatch, truncated HTTP và application-invalid.

## 36. Những hiểu lầm cần loại bỏ

| Nhận định sai | Vì sao sai | Hiểu đúng |
|---|---|---|
| “Trailer là dòng cuối JSON.” | Trailer ở metadata HTTP, không phải content | Dùng parser HTTP, không split JSON |
| “Có `Trailer: X` ở đầu nghĩa đã nhận giá trị X.” | Chỉ khai báo tên dự kiến | Đợi trailer thật |
| “TE: trailers chính là Transfer-Encoding: chunked.” | TE báo khả năng nhận, TE khác Transfer-Encoding | Kiểm tra từng field |
| “Có thể dùng CL rồi viết trailer sau body H1.” | H1 CL đã xác định end body | Muốn H1 trailer dùng chunked |
| “H2 cũng có chunk-size 0 trước trailer.” | H2 dùng trailing HEADERS/END_STREAM | Không dùng H1 chunked |
| “H3 trailer giống TCP FIN + text line.” | H3 dùng HEADERS frames trong QUIC stream | Trailing HEADERS là frame protocol |
| “Mọi header field đều được dời xuống trailer.” | Có giới hạn field semantics | Chỉ field được phép, không ảnh hưởng xử lý sớm |
| “Trailer có thể đổi status 200 thành 500.” | HTTP status đã gửi ở đầu | Dùng protocol-specific status hoặc stream error |
| “Authentication có thể chờ tới trailer.” | Server cần auth trước xử lý | Đặt auth ở giai đoạn phù hợp |
| “CL tính cả trailer bytes.” | CL và H1 chunked không đồng gửi | Không đếm trailer vào content |
| “Content-Digest trailer luôn tự được client verify.” | HTTP library có thể không expose/verify | App phải thực hiện theo contract |
| “Digest là chữ ký số.” | Bên sửa content có thể sửa digest | Cần trust/signature riêng |
| “Server thấy trailer trong log là client chắc thấy.” | Proxy/SDK có thể drop | End-to-end verification |
| “H2 có END_STREAM nghĩa gRPC thành công.” | RPC còn `grpc-status` | gRPC-aware client phải đọc status |
| “HTTP 200 luôn là gRPC success.” | HTTP và RPC statuses khác nhau | Phân biệt tầng |
| “Browser response.headers luôn chứa trailers.” | Header map không phải universal trailing API | Không phụ thuộc portable Fetch trailer |
| “Thêm CRLF vào request body tạo trailer.” | Body publisher ghi content bytes | Cần API framing hỗ trợ |
| “Có trailer thì không cần end-of-stream.” | Trailer chỉ hợp lệ trong message complete | Verify framing trước |
| “Có thể tin digest sau khi mới đọc nửa body.” | Digest cuối phải kiểm tra full content | Đợi body và trailer hoàn tất |
| “Proxy chuyển gzip sang br vẫn giữ digest cũ được.” | Content bytes thay đổi | Tính lại theo spec |
| “Trailer section rỗng là HTTP luôn lỗi.” | Có thể hợp lệ nếu framing kết thúc | Contract có thể yêu cầu field riêng |
| “Trailer có thể thay Cache-Control sau khi client cache.” | Cache xử lý sớm/không nhất thiết hỗ trợ | Policy ban đầu cần đúng |
| “Không cần giới hạn trailer vì nó luôn nhỏ.” | Attacker có thể gửi fields/size lớn | Đặt header/trailer limits |

## 37. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — Vị trí field

Một response H1 chunked gửi `Content-Digest` **sau** last chunk. Field này là content hay trailer?

**Đáp án:** Trailer field. Nó không phải content bytes và không thuộc JSON/CSV file.

### Bài 2 — Ý nghĩa `Trailer`

`Trailer: Server-Timing` trong initial headers có nghĩa client đã biết timing `db;dur=12` chưa?

**Đáp án:** Chưa. Nó chỉ nêu field dự kiến xuất hiện sau content.

### Bài 3 — H1 last chunk

`5\\r\\nhello\\r\\n0\\r\\nServer-Timing: db;dur=12\\r\\n\\r\\n` có content bao nhiêu byte?

**Đáp án:** **5 byte** `hello`. Chunk framing và Server-Timing trailer không phải content.

### Bài 4 — Trailer với Content-Length

Sender H1 phát `Content-Length: 5`, `hello`, rồi dòng `Content-Digest: ...`. Có tự tạo trailer hợp lệ không?

**Đáp án:** Không. CL đã xác định body length; H1 trailer cần chunked transfer coding.

### Bài 5 — TE vs Trailer

Client gửi `TE: trailers`. Có chắc server phải trả trailer không?

**Đáp án:** Không. TE thể hiện khả năng/thiện chí nhận; sender còn cần support và field được phép.

### Bài 6 — HTTP/1.1 hop-by-hop

Vì sao một H1 request có `TE: trailers` thường đi kèm `Connection: TE`?

**Đáp án:** `TE` là thông tin hop-by-hop; `Connection: TE` đánh dấu field phải được xử lý ở hop hiện tại, không chuyển tiếp nguyên trạng.

### Bài 7 — HTTP/2

Trong H2, trailer nằm sau một HTTP chunk size 0 hay trong trailing HEADERS?

**Đáp án:** **Trailing HEADERS**; H2 không dùng H1 chunked.

### Bài 8 — HTTP/3

HTTP/3 có `Transfer-Encoding: chunked` khi gửi trailing metadata không?

**Đáp án:** Không. Dùng trailing HEADERS của H3 trên QUIC stream.

### Bài 9 — Status cuối

Server đã trả HTTP 200 và body, rồi gửi `X-Status: 500` ở trailer. HTTP status có đổi không?

**Đáp án:** Không. HTTP status vẫn là 200; một field tùy biến ở trailer không sửa status line.

### Bài 10 — gRPC status

gRPC HTTP/2 response có `:status: 200`, `grpc-status: 14` ở trailers. RPC có thành công không?

**Đáp án:** Không theo gRPC semantics; grpc-status 14 biểu thị lỗi gRPC (UNAVAILABLE).

### Bài 11 — Missing trailer

Response H1 có `Trailer: Content-Digest` nhưng kết thúc bằng last chunk và trailer section rỗng. HTTP malformed không?

**Đáp án:** Không nhất thiết. Framing có thể hợp lệ; ứng dụng **phải fail** nếu digest là bắt buộc theo contract.

### Bài 12 — Incomplete trailer

Last chunk `0` đã đến nhưng trailer field chưa có CRLF cuối thì socket đóng. Có hoàn chỉnh không?

**Đáp án:** Không. Trailer section chưa kết thúc hợp lệ, HTTP message incomplete/malformed.

### Bài 13 — Integrity mismatch

Response body `hello` nhưng digest được tính từ `world`. HTTP framing hợp lệ. Nên xử lý thế nào?

**Đáp án:** HTTP layer có thể PASS, nhưng verification digest phải FAIL; không công bố content là đã xác minh.

### Bài 14 — Chữ ký

Một digest SHA-256 tự đi kèm content có chứng minh không ai đã sửa content không?

**Đáp án:** Không nếu bên sửa content cũng sửa được digest. Cần trust/authenticity mechanism phù hợp.

### Bài 15 — Java HttpClient

Java 11 code đã gọi `HttpResponse.headers().firstValue("Trailer")` và thấy `Content-Digest`. Đã verify digest chưa?

**Đáp án:** Chưa. Đây mới là field khai báo tên dự kiến; code còn chưa truy cập giá trị trailer thật.

### Bài 16 — Browser

`fetch().arrayBuffer()` đã đọc thành công toàn body. Có thể kết luận Content-Digest trailer được browser expose và verify tự động?

**Đáp án:** Không. Phải kiểm tra API hỗ trợ/trust contract và tự xác minh nếu bắt buộc.

### Bài 17 — Proxy conversion

Gateway nhận H2 DATA + trailing HEADERS rồi chuyển sang H1, muốn giữ trailer. Nên dùng H1 framing nào?

**Đáp án:** Chunked H1 hợp lệ và trailer section sau last chunk; không giữ CL đồng thời.

### Bài 18 — CDN drop

Origin có trailer, CDN trả body nhưng không forward trailer. Nếu client cần digest bắt buộc, có được coi download success?

**Đáp án:** Không. Cần fail hoặc fallback có xác minh qua kênh/metadata khác.

### Bài 19 — Compression

Gateway giải gzip thành identity, giữ nguyên Content-Digest được tính trên gzip bytes. Có đáng tin không?

**Đáp án:** Không. Bytes content khác; phải tính lại digest đúng theo spec hoặc không đưa metadata sai.

### Bài 20 — Body chưa đọc hết

Client đọc 10 MiB/100 MiB rồi cancel. Có thể yêu cầu trailer đã tới không?

**Đáp án:** Không. Trailer cuối message chỉ được xem xét sau khi nhận đủ stream; cancellation có thể xảy ra trước.

### Bài 21 — Trường bất hợp lý

Có nên đặt `Content-Length` hoặc thông tin authorization quyết định từ đầu trong trailer?

**Đáp án:** Không. Framing/auth decisions phải được xác định ở giai đoạn thích hợp; trailer không thay các header đó.

### Bài 22 — NDJSON footer

`{"type":"end","count":2}` là trailer HTTP hay record trong body?

**Đáp án:** Là record NDJSON trong **body**, trừ khi API định nghĩa một cơ chế khác; không tự là HTTP trailer.

### Bài 23 — Truy vết

Client không thấy trailer. Ba vị trí chính nên điều tra là gì?

**Đáp án:** Sender có phát thật không, intermediary có giữ/chuyển đúng không, và client library có expose cho ứng dụng không.

### Bài 24 — Fallback

Browser cần xác minh file lớn nhưng không có portable trailer accessor. Một giải pháp thay thế phù hợp?

**Đáp án:** Digest precomputed trong initial metadata hoặc endpoint/manifest gắn với đúng version, rồi client hash và so sánh với nguồn đáng tin.

## 38. Checklist thiết kế và triển khai HTTP trailers

1. **Mục tiêu:** vì sao metadata cần xuất hiện **sau** content? Có thật sự không thể tính trước?
2. **Field definition:** field muốn dùng có cho phép xuất hiện trong trailer không?
3. **Processing stage:** trailer có ảnh hưởng framing, routing, status, auth hoặc parser sớm không? Nếu có, không dùng.
4. **HTTP/1.1:** sender có chọn chunked đúng không? Không gửi đồng thời CL và TE?
5. **H1 grammar:** chunk sizes, CRLF, last chunk, trailer section end đều hợp lệ?
6. **`Trailer` announcement:** đã khai tên dự kiến khi biết trước và không coi nó là giá trị thật?
7. **`TE: trailers`:** client H1 có khai khả năng theo policy, và `Connection: TE` hop-by-hop phù hợp?
8. **H2/H3:** không dùng `Transfer-Encoding: chunked` hay `Connection`; dùng trailing HEADERS?
9. **End of stream:** H2 END_STREAM/H3 QUIC stream FIN đúng, không nhầm với reset?
10. **No-body semantics:** HEAD/1xx/204/205/304/CONNECT được xử lý riêng?
11. **Sender API:** thư viện thực sự hỗ trợ **gửi** trailers, không chỉ đặt initial headers?
12. **Receiver API:** application đọc được trailers **sau body completion** bằng API đã được xác minh?
13. **Intermediaries:** từng proxy/CDN/gateway có support và policy chuyển trailer?
14. **Version conversion:** H1→H2/H3 dechunk và chuyển trailers; H2/H3→H1 tạo chunked nếu giữ trailer?
15. **Buffering/transcoding:** khi đổi content coding, digest/validators/metadata có được tính lại?
16. **Field loss:** nếu trailer bắt buộc bị drop/không có, operation có fail hoặc fallback an toàn?
17. **Digest input:** có biết field digest tính trên bytes nào, trước/sau content coding?
18. **Digest verification:** app có thực sự parse/verify field theo algorithm và cú pháp đúng?
19. **Authenticity:** có cần chữ ký/trust model riêng thay vì chỉ hash không?
20. **gRPC semantics:** nếu dùng gRPC, client/gateway có xử lý grpc-status/trailing metadata không?
21. **Body read lifecycle:** có đọc đến end và đóng stream/hủy đúng khi lỗi?
22. **Partial side effects:** có staging/rollback/idempotent commit nếu verify trailer chỉ ở cuối?
23. **Timeout/cancellation:** lỗi giữa body hoặc trailer được phân loại, không đánh dấu success?
24. **Cache:** không dùng trailer thay các initial cache fields cần thiết?
25. **Redirect:** không cộng trailers/bytes của hai HTTP responses riêng?
26. **Limits:** có giới hạn số lượng/kích thước field lines, tổng trailer bytes và thời gian đọc?
27. **Security:** không chuyển auth, token hay thông tin nhạy cảm không cần thiết vào trailer/log?
28. **Observability:** có phân biệt body complete, trailer present, trailer verified, business complete?
29. **Tests:** có kiểm thử local trường hợp trailer hợp lệ, thiếu, bị cắt, digest sai và gateway drop?
30. **Browser support:** có tránh dùng Fetch trailer như dependency bắt buộc khi chưa kiểm chứng?
31. **Production design:** có fallback bằng digest header, metadata resource, manifest hoặc end marker khi cần?
32. **Tính sẵn sàng:** đã thử cả H1, H2/H3 và các hop thật dưới cấu hình production tương đương?

**Điểm cần ghi nhớ:** trailer fields là **HTTP metadata đến sau content**, hữu ích cho các giá trị chỉ biết khi stream kết thúc như digest, timing hoặc trạng thái RPC. HTTP/1.1 đặt trailer sau **last chunk của chunked transfer coding**, còn HTTP/2–3 dùng **trailing HEADERS**. Field `Trailer` ở đầu chỉ thông báo **tên dự kiến**; `TE: trailers` chỉ thể hiện khả năng nhận, không bảo đảm metadata thực sẽ đến. Nhiều thư viện, browser và intermediary không expose/forward trailer ổn định, nên muốn dựa vào trailer để xác minh tính toàn vẹn phải kiểm tra **end-to-end support, framing completeness và digest verification**; nếu không, dùng metadata đã biết trước hoặc hợp đồng ứng dụng có fallback rõ ràng.
