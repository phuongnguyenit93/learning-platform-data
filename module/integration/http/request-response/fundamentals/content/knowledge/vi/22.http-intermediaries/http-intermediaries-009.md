# Giới hạn kích thước, thời gian chờ và số kết nối ở nhiều tầng

Client gọi `POST https://api.example/uploads` để tải một tệp lên. Ứng dụng backend được cấu hình nhận tối đa 100 MiB, nhưng request 30 MiB vẫn nhận `413 Content Too Large`. Một request khác chỉ vài trăm byte lại nhận `431 Request Header Fields Too Large`; lúc tải cao, client thấy `503 Service Unavailable` mặc dù CPU backend còn rảnh; một API streaming có dữ liệu đều đặn vẫn bị đóng sau đúng một phút. **Giới hạn của cả hành trình HTTP không chỉ là giới hạn của ứng dụng cuối.** CDN, load balancer, reverse proxy, WAF, API gateway, service mesh, HTTP client và origin mỗi nơi có bộ giới hạn riêng, nhiều loại trong số đó không thể suy ra từ một status code duy nhất.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu mô-đun là hiểu đầy đủ hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Trong bài này, ta tập trung vào **các ngân sách tài nguyên và thời gian được áp dụng độc lập trên từng hop**, cách các giới hạn tương tác và phương pháp chẩn đoán nơi request thực sự bị chặn.

Sau khi học, bạn có thể:

1. Phân biệt giới hạn **request-target/URI, header section, request content, response content, connection, stream, concurrency, hàng đợi và request rate**.
2. Giải thích vì sao `413`, `414`, `431`, `408`, `429`, `502`, `503`, `504` không thể dùng thay nhau.
3. Vẽ được timeline DNS → connect → TLS → request headers/body → upstream response headers/body → hoàn tất, rồi gán timeout cho đúng giai đoạn.
4. Phân biệt **idle timeout**, **per-operation timeout**, **absolute deadline**, **keep-alive idle timeout** và **connection lifetime**.
5. Hiểu H1 persistent connections khác H2/H3 multiplexed streams, flow control và stream concurrency; biết “một connection” không đồng nghĩa “một request”.
6. Lý giải tác động của request/response buffering, compression, streaming SSE/gRPC/WebSocket và retry đến tài nguyên từng hop.
7. Thiết kế budget theo route, fail-closed khi cần, bảo vệ chống slow clients/header abuse/compression bombs mà không vô tình làm hỏng streaming.
8. Mô phỏng việc áp kích thước, concurrency và timeout bằng Java 11 **không mở socket hoặc gửi request mạng**.

## 1. Mỗi intermediary có thể là một nơi từ chối request

Một hành trình giả định:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS / H3"| E["CDN + WAF"]
    E -->|"HTTPS / H2"| G["API gateway"]
    G -->|"HTTP/1.1 hoặc H2"| M["Service mesh"]
    M --> O["Origin application"]
    O --> M
    M --> G
    G --> E
    E --> C
~~~

Mỗi mũi tên là **một hop** với phiên bản HTTP, kết nối, TLS và chính sách tài nguyên có thể khác. Ví dụ:

| Điểm kiểm soát | Giới hạn có thể tồn tại | Tác động quan sát |
|---|---|---|
| Browser/HTTP client | Max response bytes, upload source, pool/timeout | Client tự từ chối hoặc hủy request |
| CDN/WAF | Max URL/header/body, inspection window, quota, idle timeout | Request có thể chưa đến gateway |
| Gateway | Route quota, queue, body buffer, upstream connection pool | Gateway có thể phát `413`/`429`/`503` |
| Service mesh | Streams, peer connection, circuit breaker, per-try timeout | Có thể reset stream hoặc trả lỗi proxy |
| Origin | HTTP parser, body size, worker concurrency, deadline | Ứng dụng có thể phát `400`/`413`/`503` |
| Response path | Header/body limits, buffering, compression, client read speed | Origin thành công nhưng client nhận lỗi/response dở |

**Không có một “giới hạn HTTP chung” áp cho mọi hệ thống.** RFC đặt ra cú pháp, ngữ nghĩa và một số nghĩa vụ; còn nhiều giá trị ngưỡng (byte, giây, connections) là quyết định của product/implementation/configuration. Không lấy các số minh họa trong bài làm mặc định của Nginx, Envoy, HAProxy, Java hay CDN nào.

### 1.1. Giới hạn inbound và outbound độc lập

Edge có thể cho phép client gửi body tối đa 50 MiB nhưng chỉ được gateway forward sau khi WAF quét. Gateway có thể gọi một backend chỉ hỗ trợ 10 MiB. Ngược lại, origin có thể sinh response 200 MiB nhưng client library đặt giới hạn tải tối đa 20 MiB. **Cùng một trao đổi có nhiều giới hạn trên hai chiều**, và chiều response không có cùng policy với chiều request.

### 1.2. Đầu tiên phải hỏi: ai đã phát lỗi?

~~~text
Client --- A ---> CDN --- B ---> Gateway --- C ---> Origin
       request     request        request

Origin --- D ---> Gateway --- E ---> CDN --- F ---> Client
        response      response      response
~~~

Khi client thấy `413`, nó có thể do CDN, gateway hoặc origin tạo. Một `504` có thể do CDN chờ gateway hoặc gateway chờ origin quá lâu. Một status code **không gắn sẵn địa chỉ proxy đã phát sinh nó**: cần log tương quan, connection information và response-source metrics ở từng hop.

### 1.3. “Nhỏ nhất thắng” chỉ là mô hình sơ bộ

Nếu body được chuyển nguyên vẹn qua ba chặng và mỗi nơi áp ngưỡng tối đa tương đương, giới hạn hiệu dụng thường không vượt **ngưỡng nhỏ nhất**. Nhưng với request rewriting, compression/decompression, streaming, buffering hoặc limit tính trên các đại lượng khác nhau, **không thể chỉ lấy phép min trên ba con số tùy tiện**. Phải biết từng tầng đếm **bytes nào**, **khi nào** và **trước hay sau biến đổi**.

## 2. Phân loại giới hạn trước khi điều chỉnh cấu hình

| Loại | Đơn vị thường gặp | Câu hỏi chính |
|---|---|---|
| Request-target/URL | Byte/ký tự theo parser | Path/query có được nhận và định tuyến không? |
| Header section | Byte, số field lines, kích thước mỗi value | HTTP parser có chấp nhận metadata không? |
| Request body | Byte encoded, decoded hoặc cả hai | Upload/payload có vượt ngưỡng? |
| Response headers/body | Byte hoặc kích thước representation | Proxy/client có chứa/chuyển hết response? |
| Request/response buffer | Byte RAM, bytes trên disk | Cần giữ bao nhiêu dữ liệu tạm? |
| Concurrent connections | Số TCP/QUIC connections | Có đủ sockets/FD/ports/pool capacity? |
| Concurrent requests/streams | Số in-flight tasks hoặc H2/H3 streams | Bao nhiêu công việc có thể chạy cùng lúc? |
| Queue depth | Số tasks/bytes đang chờ | Có backpressure hay reject khi quá tải? |
| Request rate/quota | Request/giây/phút, token/tenant | Caller có vượt mức sử dụng cho phép? |
| Timeout/deadline | Millisecond/second | Chờ giai đoạn nào quá lâu? |
| Retry budget | Số lần và thời gian dành cho thử lại | Có làm tăng tải hoặc lặp side effects không? |

### 2.1. Giới hạn kích thước không đồng nghĩa quota theo thời gian

Một request body 4 KiB có thể hợp lệ với max body 2 MiB nhưng caller gửi 1.000 requests/s có thể vẫn bị `429 Too Many Requests`. Ngược lại, một client gửi **một** upload 3 GiB có thể bị `413` dù rate limit cho phép. **Byte limit** và **request rate** giải quyết hai rủi ro khác nhau.

### 2.2. Concurrent streams không đồng nghĩa concurrent TCP connections

Trong HTTP/1.1, connection reuse có thể phục vụ nhiều request **theo thời gian**; H1 không có cơ chế multiplexed streams như H2/H3. Với HTTP/2/3, **một connection** có thể chở nhiều streams đồng thời. Một giới hạn `max_connections=100` không tự có nghĩa `max_inflight_requests=100` khi backend/gateway hỗ trợ multiplexing.

### 2.3. Đơn vị phải được ghi rõ

**KiB = 1.024 byte, MiB = 1.048.576 byte**; KB/MB đôi khi được dùng theo hệ thập phân trong tài liệu sản phẩm. Đừng so `10 MB` của frontend với `10 MiB` ở backend mà không xác minh đơn vị. Với HTTP fields, kích thước byte đã mã hóa trên wire còn có thể khác kích thước field sau giải nén header block hoặc xử lý Unicode.

## 3. Giới hạn request-target và URI: lỗi 414

Một HTTP request có thể đẩy dữ liệu vào path/query:

~~~http
GET /search?q=java&filter=recent HTTP/1.1
Host: api.example
Accept: application/json

~~~

Nếu request-target dài hơn mức server sẵn sàng diễn giải, `414 URI Too Long` có thể phù hợp theo ngữ nghĩa HTTP.

### 3.1. Đừng nhầm 414 với 413

~~~http
GET /search?ids=1,2,3,... HTTP/1.1
Host: api.example

~~~

Vấn đề là **request-target/URI**, không phải body. `413 Content Too Large` liên quan **content của request**, còn `431 Request Header Fields Too Large` liên quan **request header fields**. Một parser có thể có những ngưỡng và cách phản hồi cụ thể, nhưng khi chẩn đoán phải chỉ rõ **thành phần nào** quá lớn.

### 3.2. Vì sao URL phình dài?

- Bộ lọc/tìm kiếm nhét hàng nghìn giá trị vào query.
- Ứng dụng đưa JSON hoặc token dài vào URL.
- Redirect URL chứa nested return URL/encoded state lồng nhiều lớp.
- Query được nối đi nối lại khi retry/redirect.
- Encoding tăng byte length; ký tự Unicode không luôn là một byte UTF-8.

**Không chuyển dữ liệu nhạy cảm sang query chỉ để tránh body limit**: URL thường xuất hiện trong history, access logs, telemetry và Referer theo chính sách browser. Nếu payload lớn, thiết kế một API request body phù hợp và giới hạn riêng thay vì lách hạn mức URI.

### 3.3. Host và authority vẫn cần hợp lệ

HTTP/1.1 yêu cầu `Host` đúng quy tắc; H2/H3 dùng `:authority` cùng `:scheme`, `:path`. Nếu forward proxy nhận absolute-form request-target, authority của URI tuyệt đối quyết định target theo quy tắc H1. Không làm đường “giải quyết 414” bằng cách tự cắt bớt path/query hoặc bỏ qua host validation: điều đó có thể đổi tài nguyên hoặc gây sai authentication/tenant routing.

### 3.4. Proxy rewrite có thể làm URI đổi độ dài

~~~text
Public:
  https://api.example/v1/items?filter=...

Upstream:
  http://catalog.internal:8080/internal/catalog/items?filter=...
~~~

Một gateway thêm prefix hoặc query nội bộ có thể khiến request-target **dài hơn** ở hop upstream. Vì vậy frontend còn trong ngưỡng nhưng backend vẫn trả `414` là một giả thuyết hợp lý. Không tự suy backend đã thấy URL y hệt URL client gửi.

## 4. Giới hạn header section: `431` và giới hạn parser

HTTP fields mang thông tin như `Host`, `Authorization`, `Cookie`, `Accept`, `Content-Type` và các forwarded/tracing metadata. Một proxy có thể giới hạn:

- Tổng bytes của header section (hoặc field block sau giải mã).
- Kích thước của một field name/value.
- Số field lines.
- Kích thước request line hoặc request target (H1).
- Độ sâu/số lượng tham số với cú pháp phức tạp.

### 4.1. Ví dụ cookie và tracing header quá lớn

~~~http
GET /account HTTP/1.1
Host: api.example
Cookie: sid=REDACTED; preferences=...; sessionData=...
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

~~~

Trong request thực, chuỗi `...` phải được thay bằng dữ liệu hợp lệ. Khi cookie quá lớn hoặc nhiều tầng append `Forwarded`/`Via`/baggage, intermediary có thể trả:

~~~http
HTTP/1.1 431 Request Header Fields Too Large
Content-Length: 0

~~~

`431` liên quan header fields, không phải kích thước body upload. Một server cũng có thể từ chối request malformed bằng `400`, hoặc có behavior cụ thể khi vượt giới hạn. **Không dựa một status duy nhất để suy parser nào đã reject**, hãy đọc log tại hop phát lỗi.

### 4.2. HTTP field names không phân biệt hoa–thường

~~~http
X-Trace-ID: a
x-trace-id: b
~~~

Trong H1, tên field không phân biệt case. Nếu ứng dụng có chính sách một giá trị duy nhất cho field, không được cho attacker né giới hạn bằng cách dùng hai kiểu hoa–thường rồi để các tầng chọn first/last khác nhau. H2/H3 yêu cầu truyền field names lowercase.

### 4.3. Header compression khác content compression

HTTP/2 sử dụng **HPACK**, HTTP/3 dùng **QPACK** để biểu diễn field sections hiệu quả. Header block **nhỏ trên wire** không đồng nghĩa header section sau giải mã cũng nhỏ. Receiver phải bảo vệ tài nguyên parser và các giới hạn phù hợp sau decoding; đừng chỉ đặt ngưỡng trên byte compressed mà bỏ qua decoded fields.

HTTP/2 có setting `SETTINGS_MAX_HEADER_LIST_SIZE` để biểu thị ngưỡng header list mà endpoint sẵn sàng nhận theo định nghĩa giao thức. HTTP/3 có `SETTINGS_MAX_FIELD_SECTION_SIZE` cho kích thước field section. **Những protocol settings không tự là ứng dụng/WAF policy đầy đủ**, và cách reject hoặc xử lý vượt ngưỡng còn phụ thuộc phiên bản/implementation.

### 4.4. Giới hạn tùy theo hop và response

Một service có thể gửi `Set-Cookie` quá lớn trong response, hoặc gateway thêm security/correlation fields. Giới hạn **response header section** của client/proxy cũng có thể bị vượt, dù request headers hoàn toàn nhỏ. Nếu client báo lỗi đọc response, kiểm tra **header bytes ở chiều trả về**, không tự quy cho upload body.

### 4.5. Đừng sửa bằng cách tăng header limit vô hạn

Headers quá lớn có thể là lỗi thiết kế cookie/session, tracing baggage không giới hạn, forged Forwarded chain hoặc tấn công tiêu hao RAM/CPU parser. Giải pháp gồm giảm dữ liệu client gửi, token nhỏ hơn, số hops có kiểm soát, max bytes/fields, log sanitization và proxy trust policy.

## 5. Giới hạn request content: `413`, framing và encoding

HTTP/1.1 request:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Type: application/octet-stream
Content-Length: 10485760

~~~

`Content-Length: 10485760` biểu thị 10 MiB nếu các byte content thực phù hợp. Nhưng nó **không khẳng định nội dung đã được nhận hết**, và policy vẫn có thể từ chối trước hoặc trong khi đọc body.

### 5.1. `413 Content Too Large`

Một intermediary có thể trả `413` khi request content vượt mức nó muốn hoặc có khả năng xử lý:

~~~http
HTTP/1.1 413 Content Too Large
Content-Length: 0

~~~

Nếu server biết request chắc chắn quá lớn từ metadata hợp lệ, có thể trả lỗi sớm; nếu tổng kích thước chưa biết, nó phải **đếm byte trong lúc nhận**. Response có thể kèm `Retry-After` khi phù hợp với trường hợp giới hạn tạm thời, nhưng `Retry-After` **không biến mọi upload quá lớn thành lỗi chắc chắn sẽ thành công nếu thử lại**.

### 5.2. Chunked H1 không vượt qua body limit

~~~http
POST /uploads HTTP/1.1
Host: api.example
Transfer-Encoding: chunked

5
hello
0

~~~

Đây là transcript minh họa; wire H1 cần CRLF đúng chuẩn. Chunked chỉ là **transfer coding/framing** H1, không có nghĩa request được phép không giới hạn byte. Proxy phải tính tổng content và áp quota, không chỉ tin vào sự hiện diện của `Content-Length`.

### 5.3. Content-Encoding và decompression bomb

~~~http
POST /import HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 4096

~~~

Ví dụ giả định content gzip 4 KiB có thể giải nén thành hàng trăm MiB trong trường hợp dữ liệu nén rất tốt. Một WAF đo **compressed bytes** có thể thấy request nhỏ, trong khi backend tiêu thụ lượng bộ nhớ lớn sau giải nén. Cần policy về:

1. Compressed/encoded request size.
2. Decoded size và expansion ratio khi phù hợp.
3. Depth/nesting và parser complexity của JSON/XML.
4. CPU, memory, disk quotas và thời gian giải nén.
5. Cách xử lý unsupported/invalid content coding.

**Không đồng nhất HTTP header compression HPACK/QPACK với `Content-Encoding: gzip`.** Chúng là hai cơ chế khác nhau và phải giới hạn ở những tầng tương ứng.

### 5.4. Buffering toàn request và streaming

Edge có thể chọn nhận toàn body vào RAM/disk trước khi forward để quét WAF; gateway khác có thể forward từng chunk. Nếu edge max body là 20 MiB và origin max body là 100 MiB, client vẫn có thể bị chặn ở edge. Nhưng nếu edge giải nén để kiểm tra, số byte tính limit có thể không bằng số byte origin đếm sau biến đổi. **Cần tài liệu hóa đơn vị và vị trí đo ở từng hop.**

### 5.5. `Expect: 100-continue` là cơ chế hữu ích, không bảo đảm

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Length: 104857600
Expect: 100-continue

~~~

Một recipient có thể từ chối dựa trên headers hoặc gửi interim `100 Continue` khi phù hợp. `100` **không bảo đảm** upload cuối cùng được chấp nhận; request body vẫn có thể sai hoặc quá lớn. Một client cũng có thể bắt đầu gửi body sau khoảng chờ theo behavior của nó. Proxy vẫn phải áp timeout/size limits, không xây security model dựa vào việc client luôn chờ 100.

## 6. Giới hạn response: headers, body, download và truyền theo dòng

Giới hạn body không chỉ tồn tại ở **chiều request**. Một origin có thể tạo response lớn hơn mức mà gateway, client library hoặc công cụ phân tích có thể đọc vào memory. Khi đó client có thể chỉ nhận một phần body, stream bị reset hoặc bị lỗi cục bộ dù origin đã thành công.

### 6.1. Không dùng 413 làm tên lỗi tổng quát cho response quá lớn

`413 Content Too Large` có ngữ nghĩa **request content** quá lớn. Nếu client ứng dụng chỉ cho phép tối đa 5 MiB response rồi dừng đọc ở byte thứ 5.242.881, đó là **quyết định của client**; không có nghĩa origin bắt buộc phát `413`. Nếu gateway không thể xử lý upstream response, nó có thể gặp một lỗi gateway phù hợp tình huống (đôi khi thể hiện bằng `502`), hoặc đóng/reset stream. Phải xem **nguồn phát lỗi và giai đoạn**.

### 6.2. Full response buffering và nguy cơ memory

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant O as Origin
    C->>P: GET /download
    P->>O: GET /download
    O-->>P: Headers + body chunk A
    O-->>P: Chunk B
    O-->>P: Chunk N (end)
    Note over P: Giữ response trong RAM/disk
    P-->>C: Gửi response đã gom
~~~

Nếu proxy phải gom tất cả để biến đổi body hoặc kiểm tra DLP, nó cần hạn mức buffer/disk và policy khi vượt ngưỡng. Với download 2 GiB, thay đổi từ stream sang full buffering có thể làm tăng đáng kể TTFB, disk I/O và thời gian giữ tài nguyên. Ngược lại, truyền theo dòng giúp phát bytes sớm nhưng phải xử lý **backpressure của client đọc chậm**.

### 6.3. `Content-Length` và body streaming

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576

~~~

Giá trị dài 1 MiB không chứng minh sender đã nạp hết body vào RAM; nó có thể stream đủ 1.048.576 byte. Nếu phần body bị cắt hoặc độ dài không khớp framing, recipient phải xử lý incomplete/invalid message theo protocol. **Không coi `200` đã nhận là hoàn tất download** khi còn phải nhận body.

### 6.4. Range requests, `206` và nội dung tải lại

Client có thể yêu cầu một phần representation:

~~~http
GET /files/report.bin HTTP/1.1
Host: files.example
Range: bytes=0-1023

~~~

Một response `206 Partial Content` hợp lệ có thể cung cấp range được yêu cầu cùng `Content-Range` phù hợp, giúp download/resume theo hợp đồng HTTP. Nó **không tự nới max response size hoặc loại bỏ giới hạn concurrency**. Nếu response được nén/chuyển đổi representation, xử lý byte ranges và validators cần đúng semantics; không cắt tùy ý 1.024 byte compressed data rồi gắn metadata của uncompressed representation.

### 6.5. Header và status đã phát thì không được sửa ngược

Nếu gateway đã gửi `HTTP/1.1 200 OK` và một phần body tới client, sau đó upstream mất kết nối, gateway thường **không thể đổi thành `502` trên cùng response**. Nó có thể close/reset stream hoặc phát tín hiệu lỗi ở tầng ứng dụng nếu hợp đồng hỗ trợ. Đó là khác biệt căn bản giữa **response bị buffer trước khi commit** và **streaming đã gửi byte ra ngoài**.

## 7. Một timeline gồm nhiều timeout khác nhau

Các timeout thường là **chính sách implementation**, không phải mọi giá trị đều được RFC 9110 quy định sẵn.

~~~text
Client → Edge:
    [DNS] [TCP/QUIC connect] [TLS] [send headers] [send request body]

Edge → Gateway:
                             [queue] [connect] [TLS] [send request]

Gateway → Origin:
                                        [connect] [request] [wait headers]

Origin → Gateway → Edge → Client:
                                                    [response chunks ... end]
~~~

Một ngưỡng “timeout=30s” không đủ thông tin để biết nó áp ở đâu. Khi cấu hình nên đặt tên và phạm vi rõ:

| Timeout / deadline | Pha áp dụng | Nếu vượt |
|---|---|---|
| DNS resolution | Chọn/resolve upstream address | Lỗi phía client/gateway theo implementation |
| TCP connect / QUIC handshake | Thiết lập transport hop | Connection failure hoặc gateway error |
| TLS handshake | Thương lượng phiên TLS/peer identity | Có thể lỗi trước HTTP |
| Request header read | Chờ đủ start-line/headers trên inbound hop | Có thể `408`/đóng kết nối theo policy |
| Request body read/idle | Đọc byte body trong lúc upload | Slow client bị cắt hoặc bị từ chối |
| Queue wait | Chờ slot xử lý/connection/stream | Có thể bị reject trước upstream |
| Upstream response-header wait | Chờ status/headers sau khi gửi request | Có thể dẫn tới `504` ở gateway |
| Response body idle | Chờ chunk tiếp theo | SSE/gRPC có thể bị reset |
| Entire request deadline | Tổng thời gian end-to-end một lần xử lý | Thất bại dù stream vẫn có hoạt động |
| Connection keep-alive idle | Chờ request mới trên connection rảnh | Kết nối có thể đóng để giải phóng tài nguyên |
| Graceful drain/shutdown | Chờ tác vụ/stream in-flight hoàn tất | Sau hạn có thể reset/close |

### 7.1. Idle timeout không phải absolute deadline

- **Idle timeout 30 giây:** reset bộ đếm khi xuất hiện loại activity mà implementation định nghĩa. Stream phát dữ liệu hợp lệ sau mỗi 10 giây có thể sống lâu hơn nhiều phút.
- **Absolute deadline 30 giây:** tính từ một thời điểm bắt đầu cụ thể và hết sau 30 giây **kể cả vẫn có bytes đang chảy**.
- **Connect timeout 3 giây:** chỉ bảo vệ việc thiết lập kết nối, không nói API có tối đa 3 giây để tạo response.

Một heartbeat có thể giữ kết nối qua **idle timeout**, nhưng không tự vượt một absolute deadline hoặc tổng session lifetime.

### 7.2. Per-hop budgets không tự cộng như phép tính đơn giản

Đường đi có thể chồng lấp và stream hai chiều; edge giữ deadline toàn request, gateway có response-header timeout, backend có DB deadline. Nếu đặt tất cả là 30 giây độc lập, caller có thể đã hết budget **trước khi** backend bắt đầu thực thi, hoặc gateway retry làm tổng thời gian cao hơn kỳ vọng.

Một mô hình tốt dùng **end-to-end deadline** do caller xác định theo hợp đồng, rồi chia một phần còn lại cho connect, queue, per-try timeout và response processing. Với streaming lâu dài, thiết kế deadlines/idle policy riêng thay vì áp deadline của unary request.

### 7.3. Phân biệt timer reset theo byte và theo request

Một số body read timeout được thực hiện như **thời gian chờ giữa các lần nhận byte**; client gửi một byte rất chậm nhưng đều đặn có thể giữ kết nối lâu. Chính sách bảo vệ slow clients cần kết hợp **minimum data rate, absolute header/body deadline, total size và concurrency caps**, tùy khả năng sản phẩm.

### 7.4. Clock và tracing

Khi so timestamp từ nhiều server, cần xét clock synchronization và vị trí đồng hồ bắt đầu đo. Đối với timeout nội bộ, một implementation nên dùng clock phù hợp cho đo **elapsed durations** thay vì dựa vào system wall clock có thể được điều chỉnh. Tracing spans giúp phân đoạn thời gian, nhưng raw trace ID không là bằng chứng user identity.

## 8. Ingress timeout: header chậm, upload chậm và mã 408

### 8.1. Slow headers / Slowloris

Một client có thể mở nhiều kết nối rồi gửi headers rất chậm:

~~~text
connection A: "GET / HTTP/1.1\r\nHost: api."
  ... chờ lâu ...
connection B: "GET / HTTP/1.1\r\nHost: api."
  ... chờ lâu ...
~~~

Đây là mô tả tình huống rủi ro, **không phải request hợp lệ hoàn chỉnh**. Nếu server giữ vô hạn connection state cho các header chưa xong, tài nguyên có thể cạn. Biện pháp:

1. Header read deadline/minimum read rate.
2. Max header bytes/field count.
3. Limits trên incomplete connections.
4. Resource quotas trước authentication.
5. Network/load-balancer controls và observability.

### 8.2. `408 Request Timeout`

`408 Request Timeout` được dùng khi server không nhận được một request message hoàn chỉnh trong thời gian nó sẵn sàng chờ theo ngữ nghĩa HTTP. Ví dụ minh họa một response:

~~~http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

~~~

Một server cũng có thể đóng connection mà client không nhận được HTTP response, tùy trạng thái và implementation. **Đừng gán mọi timeout mà client thấy là `408`**; TLS handshake thất bại trước HTTP hoặc network idle timeout có thể không có status nào.

### 8.3. Slow upload cần vừa body idle vừa tổng giới hạn

Client tải tệp lớn 100 MiB rất chậm, nhưng mỗi vài giây vẫn gửi dữ liệu. Nếu chỉ có idle timeout, kết nối có thể tồn tại lâu. Nếu chỉ có absolute timeout quá ngắn, người dùng mạng chậm hợp lệ bị ngắt. Thiết kế nên xét:

- Max body bytes theo route.
- Min body rate khi hợp lý.
- Request body timeout/deadline theo kích thước mong đợi.
- Concurrency quota và buffer budget tại edge.
- Resumable upload session cho nội dung rất lớn.
- Cancellation/cleanup khi client ngắt.

### 8.4. Request buffering làm thay đổi điểm chịu tải

Một edge **buffer toàn request** có thể giữ slow client ở edge, giúp origin không phải giữ upstream connection. Nhưng edge cần disk/RAM và có thể trả `413` hoặc từ chối do quota. **Chuyển áp lực từ backend sang edge không có nghĩa xóa bỏ nhu cầu giới hạn tài nguyên.**

### 8.5. Một kết nối rảnh sau response khác một request chưa hoàn tất

Khi H1 keep-alive connection không có request đang xử lý, server có thể đóng sau thời gian idle. Đó là **connection keep-alive idle timeout**, không phải `408` do request body đọc dở, dù logs có thể dùng các tên gần giống. Cần phân biệt trạng thái connection để không “sửa” bằng một con số timeout chung.

## 9. Upstream timeout: connect, response headers và lỗi gateway

Gateway có thể chấp nhận request client hợp lệ nhưng không kết nối được origin, hoặc origin không trả response đủ sớm.

### 9.1. Gateway timeout không đồng nghĩa ứng dụng không chạy

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /payments
    G->>O: Request hợp lệ
    O->>O: Có thể commit giao dịch
    Note over G: Deadline chờ upstream hết
    G-->>C: 504 Gateway Timeout
    O-->>G: Response đến muộn / bị bỏ
~~~

`504 Gateway Timeout` thể hiện gateway/proxy không nhận phản hồi đúng thời hạn khi cần để hoàn thành request theo ngữ nghĩa HTTP. **Nó không chứng minh origin chưa nhận request hoặc chưa ghi database**.

### 9.2. Phân biệt `502`, `503`, `504`

| Status | Ý nghĩa khái quát | Một tình huống ví dụ |
|---|---|---|
| `502 Bad Gateway` | Gateway/proxy nhận một response không hợp lệ từ inbound server khi đang thực hiện vai trò gateway/proxy | Upstream protocol/framing không hợp lệ; một số gateway dùng cho lỗi kết nối cụ thể |
| `503 Service Unavailable` | Server hiện không sẵn sàng xử lý vì overload/bảo trì hoặc tình huống không khả dụng tạm thời | Không còn slot/healthy backend |
| `504 Gateway Timeout` | Gateway/proxy không nhận phản hồi upstream kịp hạn | Origin mất quá lâu để trả headers |

Trong thực tế, **mapping lỗi kết nối/TLS/timeout tới status cụ thể phụ thuộc sản phẩm và giai đoạn**. Không coi `502` luôn nghĩa “response body quá lớn”, hoặc `504` luôn nghĩa “backend CPU chậm”.

### 9.3. Connect timeout so với response timeout

~~~text
Gateway → DNS → TCP connect → TLS handshake → send request → wait headers → read body
              ^             ^                   ^               ^
       connect timer   TLS timer           response-header  response-idle
~~~

Nếu DNS không trả lời, đừng tăng backend handler timeout; nếu TLS certificate upstream không hợp lệ, đừng tắt hostname verification chỉ để tránh `502`. Nếu origin đã trả headers nhưng stream body lâu, hãy xem **response body idle timeout** thay vì chỉ tăng timeout đợi headers.

### 9.4. Queue wait có thể ăn hết budget

Một request vào gateway lúc `t=0`, chờ pool slot 8 giây rồi mới kết nối backend; caller deadline 10 giây. Backend dù xử lý trong 3 giây vẫn không thể đáp ứng trước deadline. Nên tính **queue wait** trong end-to-end budget, đo queue depth và có chính sách reject sớm để tránh giữ request vô ích.

### 9.5. Fail-fast, circuit breaker và partial outage

Khi nhiều upstream instances thất bại, mở vô hạn connections hoặc retries chỉ làm tăng tải. Gateway có thể:

- Giới hạn concurrent upstream requests.
- Dùng bounded queue và fail-fast khi không còn capacity.
- Circuit breaker theo health/error policy.
- Per-try timeout cùng total deadline.
- Retry có chọn lọc cho request an toàn và idempotency được đảm bảo.

**Circuit breaker không phải HTTP status code**; nó là một cơ chế policy có thể khiến gateway tạo response khi không gửi request tới origin.

## 10. Streaming và timeouts: SSE, gRPC, WebSocket, long polling

### 10.1. SSE có thể bị cắt dù có heartbeat

Một SSE response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

~~~

được hiển thị ở dạng H1 minh họa; body có thể phát event và comment heartbeat theo thời gian. Một gateway có **idle timeout 30 giây** có thể giữ stream nếu heartbeat thực sự được truyền kịp. Nhưng **absolute deadline 60 giây** vẫn cắt stream khi đủ 60 giây dù có event mỗi giây.

**`Cache-Control: no-cache` không phải lệnh tắt response buffering**. Nếu proxy giữ heartbeat trong buffer, upstream/downstream idle timers có thể vẫn hết hạn.

### 10.2. gRPC streaming và deadlines

gRPC chạy trên HTTP/2 trong mô hình chuẩn và có unary/server/client/bidirectional streaming. Nó cần:

- H2 stream concurrency và flow control.
- Trailing metadata như `grpc-status`.
- Application deadline được truyền theo hợp đồng RPC (ví dụ metadata `grpc-timeout` khi phù hợp).
- Đọc/ghi streaming hai chiều, không gom toàn request/response khi yêu cầu bidi.
- Xử lý cancellation và stream reset.

Một HTTP status `200` không tự chứng minh RPC thành công; kết quả gRPC còn thể hiện ở gRPC status. Nếu gateway có timeout chờ **toàn response** cho một stream dự kiến kéo dài hàng giờ, đó có thể là sai policy chứ không phải lỗi backend.

### 10.3. WebSocket giữ connection lâu

WebSocket HTTP/1.1 thường dùng `101 Switching Protocols` để upgrade, sau đó trao đổi WebSocket frames. Trong H2/H3 có cơ chế extended CONNECT khi được hỗ trợ. Một gateway cần phân biệt:

- Handshake timeout.
- Idle timeout trong phiên sau handshake.
- Absolute connection lifetime/graceful drain.
- Max concurrent upgraded connections.
- Max frame/message bytes và backpressure.

Không dùng “HTTP response body timeout 5 giây” của một API JSON ngắn cho một WebSocket chat có thể sống nhiều phút.

### 10.4. Long polling khác stream vô hạn

Long polling chờ một event hoặc timeout rồi hoàn tất response, client thường gọi lại. SSE/gRPC streaming có thể phát nhiều messages trên **một response/stream**. Mỗi loại có cấu trúc deadline, read timeout và reconnection riêng; không suy “HTTP GET” nghĩa luôn phải hoàn tất trong cùng một thời gian.

### 10.5. Client disconnect không đồng nghĩa rollback

Client đóng H2 stream hoặc WebSocket connection, gateway có thể propagate cancellation và origin có thể dừng việc còn lại. Nhưng một thao tác POST đã commit không tự rollback chỉ vì caller bị timeout. Cần thiết kế **transaction/idempotency và trạng thái tác vụ** độc lập với connection lifetime.

## 11. HTTP/1.1: persistent connection, pool và keep-alive

Trong HTTP/1.1, một TCP connection thường có thể được **tái sử dụng** cho nhiều request/response theo thời gian. Đó là persistent connection. Nhưng **tái sử dụng không có nghĩa multiplex nhiều streams độc lập giống H2/H3**.

### 11.1. HTTP/1.1 connection reuse

~~~text
Client --TCP/TLS connection A--> Origin
    GET /a → response A hoàn tất
    GET /b → response B hoàn tất
    GET /c → response C hoàn tất
~~~

Một server/gateway có thể đóng connection khi idle, khi hết số request theo policy hoặc lúc drain. `Connection: close` có ngữ nghĩa **cho hop HTTP/1.1 hiện tại**; proxy không nên copy nguyên field connection-specific qua các hop.

### 11.2. HTTP/1.1 pipelining là trường hợp cần biết

H1 có khái niệm **pipelining**, cho phép gửi nhiều requests trước khi nhận response trước đó, với yêu cầu responses được trả **theo đúng thứ tự requests**. Tuy nhiên, nó không tạo multiplexed response streams độc lập và ít được dùng trong thực tế hiện đại so với H2/H3. Vì vậy **không nói tuyệt đối “H1 chỉ có thể có một request outstanding”**, nhưng cũng không dùng pipelining làm mô hình concurrency mặc định cho mọi HTTP client.

### 11.3. Client connection pool và gateway upstream pool

Một ứng dụng có thể có hai pool:

~~~text
Client → Gateway:
    nhiều keep-alive connections từ client

Gateway → Backend:
    một pool TCP/TLS riêng do gateway quản lý
~~~

`max_connections_to_backend=20` (số minh họa) chỉ áp cho pool gateway→backend đó. Nó không tự giới hạn tổng số client connected ở gateway. Khi tất cả upstream connections bận, requests mới có thể phải chờ slot, bị queue hoặc fail theo chính sách.

### 11.4. Keep-alive idle timeout và race trên reused connection

Server có thể đóng keep-alive connection sau một khoảng idle. Client có thể cố tái sử dụng connection ngay lúc server đóng, dẫn tới lỗi kết nối/EOF. HTTP client thường có pool management và khả năng retry thích hợp, nhưng **retry còn tùy method/idempotency và mức độ request đã được gửi**.

Không tăng keep-alive idle timeout vô hạn để xóa hoàn toàn race; cần:

- Pool eviction/idle checks ở client.
- Reuse và connection lifetime có giới hạn.
- Retry an toàn theo semantics.
- Graceful drain khi deploy/scale xuống.
- Logs phân biệt reused connection close với backend response timeout.

### 11.5. Số connection tạo chi phí riêng

Mỗi TCP/TLS connection tiêu tốn socket/file descriptor, buffer, TLS state và CPU handshake. Các thiết lập cực đoan như **mỗi request mở connection mới** có thể gây nhiều handshake và socket churn. Ngược lại, giữ quá nhiều idle connections tiêu tốn tài nguyên. Bài toán là tìm cân bằng theo concurrency thực và khả năng upstream, không đặt một số thật lớn chỉ vì muốn “giảm timeout”.

## 12. HTTP/2 và HTTP/3: connections, streams và flow control

### 12.1. Nhiều streams trên một connection

~~~text
HTTP/2 connection X
   ├── stream 1: GET /a
   ├── stream 3: GET /b
   ├── stream 5: POST /orders
   └── stream 7: GET /events (streaming)
~~~

Một connection H2 có thể mang nhiều streams đồng thời. `SETTINGS_MAX_CONCURRENT_STREAMS` cho biết ngưỡng concurrent streams mà endpoint cho phép peer tạo **trên connection đó** theo quy tắc H2. Nhưng:

- Một H2 connection có nhiều streams không đồng nghĩa server có vô hạn request worker/CPU.
- Application có thể đặt max in-flight tasks nhỏ hơn khả năng protocol.
- Streams có flow-control windows; một consumer chậm có thể chặn/giảm tốc DATA.
- Một stream kéo dài (SSE/gRPC) có thể chiếm một slot stream lâu.

### 12.2. Các giới hạn khác của H2

| Cơ chế | Mục đích |
|---|---|
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Giới hạn stream concurrency trên connection |
| `SETTINGS_MAX_FRAME_SIZE` | Giới hạn kích thước một frame H2 theo protocol setting |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | Biểu thị giới hạn header list mà receiver sẵn sàng nhận |
| Stream/connection flow control windows | Điều tiết DATA để tránh sender vượt khả năng receiver |
| `GOAWAY` | Thông báo connection sẽ không nhận thêm streams mới theo quy tắc |
| Stream reset | Kết thúc một stream mà không nhất thiết đóng toàn connection |

**Frame size không phải request body limit.** Một response 200 MiB có thể được gửi bằng nhiều H2 DATA frames, mỗi frame hợp lệ nhưng tổng response vẫn vượt giới hạn client. Tương tự, giới hạn header list không thay quota nghiệp vụ hoặc WAF.

### 12.3. HTTP/3 và QUIC

H3 chạy trên QUIC, có nhiều bidirectional/unidirectional streams theo cấu trúc H3. **QUIC MAX_STREAMS** và flow-control mechanisms giới hạn streams/dữ liệu ở transport; H3 còn có `SETTINGS_MAX_FIELD_SECTION_SIZE` cho field sections. Chúng khác các cài đặt H2 ở wire/protocol, dù cùng giải bài toán quản lý tài nguyên.

Không dùng một con số H2 `SETTINGS_MAX_CONCURRENT_STREAMS` như thể nó là H3 setting cùng tên hoặc chỉ cần copy sang QUIC. Với H3 phải xem **QUIC stream limits, H3 control settings, application concurrency và gateway policy** riêng.

### 12.4. Ví dụ số minh họa, không phải bảo đảm throughput

Giả sử gateway cho phép 4 connections tới upstream, mỗi H2 connection cho phép tối đa 50 concurrent streams theo cấu hình. **Trần protocol đơn giản** có thể lên tới 200 streams, nhưng throughput thực tế có thể thấp hơn vì:

- Application chỉ cho 40 requests đang xử lý.
- Worker thread/CPU/DB connections nhỏ hơn.
- Flow-control windows hoặc network bandwidth làm chậm streams.
- SSE requests giữ streams rất lâu.
- Gateway áp một total upstream active-request cap thấp hơn.

**Không tính throughput bằng cách nhân hai giới hạn rồi coi đó là số request/giây**. Concurrency (in-flight) và rate (requests/s) là hai đại lượng khác nhau.

### 12.5. Connection-level failure và stream-level failure

Một H2 stream bị reset không nhất thiết đóng các streams khác trên connection. Một transport connection bị mất có thể ảnh hưởng nhiều streams cùng lúc. Với QUIC/H3 cũng cần phân biệt **stream reset** và **connection close**. Khi thấy nhiều requests cùng thất bại, hãy kiểm tra shared connection failure thay vì mặc định nhiều lỗi nghiệp vụ độc lập.

### 12.6. Connection coalescing và authority

HTTP/2 có thể dùng một connection cho những origins phù hợp trong điều kiện TLS/certificate/server authority cho phép. `:authority` vẫn phải được kiểm tra **trên mỗi request**; `421 Misdirected Request` có thể phù hợp khi server không được phép xử lý target origin trên connection đó. Một connection còn slot stream **không đủ** để kết luận request được phục vụ đúng virtual host.

## 13. Concurrency limits, queues và backpressure xuyên nhiều hop

### 13.1. Khi số request đến vượt khả năng xử lý

~~~mermaid
flowchart LR
    A["Ingress requests"] --> Q["Bounded queue"]
    Q --> P["Worker / upstream pool"]
    P --> B["Backend"]
    Q -. "Queue full" .-> R["Reject / shed load"]
~~~

Hàng đợi không tăng vô hạn; nó cần giới hạn số tasks, byte content và thời gian chờ. Nếu tất cả requests được đưa vào unbounded queue, thời gian chờ tăng và client deadline hết **trước khi request được xử lý**, dù backend không quá tải CPU.

### 13.2. Little's Law như một công cụ tư duy

Trong điều kiện ổn định phù hợp, **số công việc trung bình đang có trong hệ thống ≈ tốc độ đến trung bình × thời gian ở trong hệ thống**:

\[
L = \lambda W
\]

Ví dụ minh họa: nếu 100 requests/s và mỗi request ở trong hệ thống trung bình 0,2 giây, số in-flight trung bình xấp xỉ 20. Nếu thời gian trung bình tăng thành 2 giây với cùng rate, số in-flight trung bình xấp xỉ 200. Đây là **mối quan hệ thống kê dưới giả định phù hợp**, không phải công thức đảm bảo thiết lập `max_connections` hay `max_workers` cho mọi workload.

### 13.3. Queue chỉ chuyển chỗ quá tải

Nếu backend chỉ xử lý ổn định 100 requests/s mà edge nhận liên tục 500 requests/s, queue chỉ trì hoãn khi nào lỗi bộc lộ. Về lâu dài, backlog tăng cho tới khi cap hoặc deadline làm request thất bại. Một thiết kế tốt dùng:

- Bounded concurrency.
- Admission control trước khi cấp tài nguyên đắt tiền.
- Queues có thời gian chờ tối đa.
- Load shedding khi vượt khả năng.
- Backpressure cho producers/clients khi protocol hỗ trợ.
- Rate limit theo principal/tenant/route.

### 13.4. Slow clients và slow upstream gây nghẽn khác nhau

| Nguồn chậm | Tác động thường thấy | Hướng kiểm tra |
|---|---|---|
| Client upload body rất chậm | Edge giữ inbound request/connection lâu | Body idle/rate timeout, buffer quota |
| Backend đọc request body chậm | Upstream send bị backpressure | H2/H3 flow control, request buffer |
| Backend xử lý CPU/DB chậm | Gateway chờ headers | Response-header timeout, queue, DB metrics |
| Client download chậm | Edge giữ response buffer/connection | Downstream write queue, response buffer |
| SSE stream sống lâu | Concurrent stream slots bị giữ | Stream concurrency, quotas, idle policy |

Chỉ tăng max connections có thể khiến nhiều requests cùng chờ lâu hơn thay vì giảm tải.

### 13.5. Bộ nhớ buffer nhân với concurrency

Giả sử mỗi request giữ tối đa 1 MiB trong RAM và có 5.000 requests đồng thời đạt ngưỡng. Riêng vùng body buffers cần khoảng 5.000 MiB (xấp xỉ 4,88 GiB), **chưa tính TLS, H2 streams, Java heap/object overhead, DB pools và kernel buffers**. Nếu bật full response buffering, còn phải tính dữ liệu chiều về.

Giới hạn per-request dù nhỏ cũng cần đi kèm tổng **memory/concurrency budget**, disk spill policy và cleanup khi timeout/disconnect.

## 14. Overload, rate limits, quotas và các status cần phân biệt

### 14.1. `429 Too Many Requests`

Một gateway có thể áp quota 100 requests/phút cho mỗi API key. Khi vượt, response có thể là:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

`Retry-After: 30` là gợi ý chờ 30 giây theo cú pháp delta-seconds. Nó **không bảo đảm** request sau đó sẽ thành công, không thay phép kiểm tra rate limit và cũng không cấp quyền truy cập tài nguyên.

Rate limiting còn có thể áp dụng theo account/tenant/route/observed peer IP. Không dùng `X-Forwarded-For` chưa được trusted edge xác minh làm nguồn key, vì attacker có thể giả giá trị để né quota.

### 14.2. `503 Service Unavailable`

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Length: 0

~~~

`503` có thể biểu thị service tạm không sẵn sàng do overload hoặc bảo trì. Một gateway cũng có thể phát `503` khi không có healthy backend theo policy; nhưng không có quy tắc nói mọi ứng dụng phải chọn đúng `503` cho mọi pool saturation.

### 14.3. `429` khác `503` ở góc nhìn policy

| Tình huống | Status thường cân nhắc |
|---|---|
| Caller vượt quota/rate limit | `429` |
| Service tạm overload/chưa sẵn sàng cho nhiều callers | `503` |
| Payload upload vượt max body | `413` |
| Header section quá lớn | `431` |
| Target URI dài quá | `414` |
| Gateway chờ upstream quá hạn | `504` |
| Gateway có upstream response không hợp lệ | `502` |
| Server chờ nhận request hoàn chỉnh quá lâu | `408` |

**Status là tín hiệu ngữ nghĩa**, không phải bản chẩn đoán đầy đủ về resource. Cần biết thành phần phát, retry policy và log.

### 14.4. Token bucket và fairness theo tenant

Một quota chỉ dựa trên IP có thể làm tất cả nhân viên sau corporate NAT cùng bị `429`. Một quota chỉ dựa trên client-supplied `X-User-ID` có thể bị giả. Với API đã xác thực, dùng authenticated principal/API key/tenant là lựa chọn thường ổn định hơn; kết hợp abuse protection theo observed external peer IP khi cần.

**Token bucket** cho phép một lượng burst có kiểm soát và tốc độ bổ sung token, nhưng vẫn cần hard caps về concurrency/bytes để một vài requests rất nặng không chiếm hết memory hoặc worker slots.

### 14.5. Admission control và load shedding

Gateway nên quyết định **trước** khi đọc/giữ một body khổng lồ nếu đã biết chắc không còn capacity, khi policy cho phép. Nhưng phải xem request đã gửi bao nhiêu bytes và trách nhiệm xử lý kết nối; fail-fast không tự có nghĩa client đã ngừng upload. Các response `429`/`503` và connection draining phải theo protocol/implementation.

## 15. Retry, redirects và ngân sách thời gian xuyên nhiều tầng

### 15.1. Một lần gọi của người dùng có thể tạo nhiều upstream attempts

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN
    participant G as Gateway
    participant O as Origin
    C->>E: GET /catalog
    E->>G: Attempt A
    G->>O: Attempt A1
    Note over O: Chậm / không phản hồi
    G->>O: Attempt A2 nếu policy cho phép
    Note over E: Edge cũng có thể retry gateway
    E->>G: Attempt B
    G-->>E: Response hoặc lỗi
    E-->>C: Final response
~~~

Nếu client, CDN và gateway mỗi nơi tự retry nhiều lần, số attempts đến origin có thể lớn hơn nhiều so với số request do user tạo. **Retry storm** làm trầm trọng overload, đặc biệt khi các attempts thất bại vì backend đã hết concurrency/DB connections.

### 15.2. Có body để replay không có nghĩa được phép replay

Một proxy buffer toàn request body có thể **về mặt kỹ thuật** gửi lại các byte ấy. Nhưng đối với:

~~~http
POST /payments HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 17

{"amountCents":1}
~~~

Backend có thể đã tạo giao dịch trước khi response bị mất hoặc gateway timeout. `POST` không mặc nhiên idempotent. Cần **idempotency key**, logic deduplication/giao dịch và hợp đồng retry cụ thể trước khi tự động replay.

Đoạn JSON ví dụ có **17 byte ASCII**, nên `Content-Length` chỉ đúng khi body trên wire đúng chuỗi đó và không bị biến đổi. Không lấy độ dài ký tự Unicode làm byte length nếu payload có UTF-8 đa byte.

### 15.3. Per-try timeout nằm trong total deadline

Ví dụ minh họa một caller có ngân sách 8 giây:

~~~text
Caller total deadline: 8,0 giây
  t=0,0  gửi request tới edge
  t=0,5  gateway nhận xong headers
  t=1,5  queue wait kết thúc
  t=2,0  upstream connect/TLS xong
  t=5,0  attempt 1 timeout
  t=5,5  backoff kết thúc
  t=7,8  attempt 2 trả response
  t=8,0  hạn caller kết thúc
~~~

Với một deadline tổng 8 giây, không thể đặt mỗi try là 8 giây cộng thêm backoff rồi vẫn hứa response trước hạn. Per-try timeout cần bị giới hạn theo **remaining budget**, có thể không retry nếu phần thời gian còn lại quá nhỏ.

### 15.4. Idempotent method và điều kiện retry

Các method như `GET`, `HEAD`, `PUT`, `DELETE` được định nghĩa có ngữ nghĩa idempotent theo HTTP, nhưng vẫn có thể gặp side effects phụ như logging hoặc xử lý không tuân thủ contract. Ngược lại `POST` không mặc nhiên idempotent, dù một API có thể **chủ động thiết kế idempotency**.

Không suy “server trả `503` thì retry mọi POST”, “gateway trả `504` thì backend chưa làm gì”, hoặc “client disconnect thì có thể chạy lại”. Khi retry, xét:

1. Method semantics và API contract.
2. Request body có thể replay chính xác không.
3. Đã gửi tới upstream/chạm ứng dụng chưa.
4. Có idempotency key hoặc deduplication không.
5. Retry budget, backoff/jitter và tổng deadline.
6. Retry-After khi được cung cấp và policy cho phép.

### 15.5. Redirect tạo request mới, cũng chịu limits riêng

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

Một client follow redirect có thể tạo **request mới** tới origin khác, cần kiểm tra credentials, body replayability, timeout, DNS/TLS và giới hạn từng hop mới. Với `307`/`308`, ngữ nghĩa yêu cầu giữ method khi follow; đừng âm thầm biến một upload thành GET. Cần giới hạn **redirect count** để tránh loops và kiểm tra đích để phòng SSRF khi client/server fetch URLs.

### 15.6. Cache có thể làm đường đi ngắn hơn

~~~text
Client → CDN cache (hit) → Client

Client → CDN cache (miss) → Gateway → Origin → CDN → Client
~~~

Một request cache hit hợp lệ không tiêu tốn upstream connection/worker ở origin. Vì thế origin metrics không nhất thiết tăng theo client request rate. Cache correctness vẫn phải tuân thủ target URI, `Cache-Control`, `Vary`, `Authorization` và chính sách response cá nhân; **cache hit không phải lý do bỏ qua auth/tenant isolation**.

## 16. Giới hạn như một cơ chế bảo vệ: an toàn và tính đúng đắn

### 16.1. Slowloris, slow read và resource exhaustion

Attacker có thể:

- Gửi request headers cực chậm để giữ parser/connection state.
- Gửi body không biết độ dài và rất chậm.
- Tạo nhiều connections rồi không đọc response, khiến send buffers/streams bị chặn.
- Gửi header section lớn hoặc các giá trị phức tạp làm parser tốn CPU.
- Gửi payload nén nhỏ nhưng bung rất lớn.
- Mở rất nhiều SSE/WebSocket/gRPC streams sống lâu.

Biện pháp phù hợp là **nhiều giới hạn phối hợp**: header/body byte caps, rate/min-progress/timeouts, concurrent connections/streams, queue bounds, memory/disk budgets, decompression limits và policy ở public ingress.

### 16.2. Request smuggling và phân tích framing không nhất quán

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Sender H1 không được tạo message với cả `Transfer-Encoding` và `Content-Length`. Nếu CDN và origin xác định ranh giới request khác nhau, attacker có thể lợi dụng **request smuggling/desynchronization**. Tăng header/body limits hoặc bật buffering không thay thế parser tuân thủ RFC và quy tắc rejection/normalization nghiêm ngặt.

### 16.3. Giới hạn header phải áp sau khi có ngữ nghĩa field

HTTP/1.1 field names không phân biệt hoa–thường; H2/H3 chuyển field names lowercase. Một policy chống trùng/mâu thuẫn `Host` hoặc `Content-Length` không nên bị vượt chỉ bằng case variation. Với HPACK/QPACK, phải tính tài nguyên **sau giải mã** chứ không chỉ bytes header block compressed.

### 16.4. Trust boundary và quota key

Một request không tin cậy có thể tự khai:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Tenant-ID: premium

~~~

Không dùng các header ấy như chứng cứ có thể bỏ rate limit, tăng max body hoặc cấp quota premium. Edge phải strip/normalize metadata proxy, backend xác thực peer gateway, còn tenant/quota phải liên kết với **principal hoặc API key đã xác minh**.

### 16.5. Buffer spill và dữ liệu nhạy cảm

Khi gateway lưu body tạm xuống disk, dữ liệu có thể chứa PII/credentials. Cần:

- Thư mục lưu tạm được phân quyền, quota và cleanup.
- Mã hóa at-rest khi policy yêu cầu.
- Không đưa payload vào logs/traces.
- Giới hạn thời gian lưu và xử lý file orphan sau crash.
- Không tự bỏ `Cache-Control: no-store` chỉ vì response buffering là transient; đồng thời cũng không nhầm cache storage directives với khả năng proxy dùng RAM/disk khi xử lý.

### 16.6. Failure policy khi vượt ngưỡng

Giới hạn cần có chính sách **có kiểm soát**:

| Vượt giới hạn | Hành vi nên định nghĩa |
|---|---|
| Header syntax/size | Reject sớm, không parse mơ hồ |
| Request target | Reject không cắt đuôi query tự ý |
| Body bytes | Reject, drain/close theo quy tắc connection |
| Decoded payload | Dừng giải nén/parse theo policy |
| Queue/concurrency | Shed load hoặc trả lỗi rõ, không queue vô hạn |
| Timeout | Cancel/cleanup và thông báo khi có thể |
| Client disconnect | Giải phóng resource; nghiệp vụ đã commit xử lý riêng |
| Upstream partial response | Reset/close thay vì tự sửa status đã commit |

Một lỗi sớm có thể tiết kiệm băng thông, nhưng không được phá HTTP message boundaries hoặc để connection tái sử dụng ở trạng thái không xác định.

### 16.7. Không đặt “một timeout cực lớn” để che nghẽn

Một gateway tăng upstream timeout từ 30 giây lên 30 phút có thể làm `504` ít xuất hiện trong ngắn hạn, nhưng lượng in-flight requests và memory tăng nếu backend vẫn chậm. Cần đo **queue wait, service time, retries, throughput và saturation**, rồi giải quyết nguyên nhân. Với long-lived streams, dùng timeout chính sách riêng thay vì áp cùng giá trị với unary JSON APIs.

## 17. Observability: tìm chính xác giới hạn nào đã kích hoạt

### 17.1. Bốn loại bằng chứng nên thu thập

1. **Message evidence:** target URI, method, status, byte counts request/response, Content-Length/encoding/framing đã validate.
2. **Connection evidence:** peer, TLS/ALPN, H1/H2/H3, connection reuse, stream ID/close/reset reason khi có.
3. **Resource evidence:** active connections/streams, queue depth/wait, workers, memory/disk buffers, CPU/DB pool.
4. **Timing evidence:** DNS/connect/TLS, ingress header/body read, upstream wait, first response header/body, idle gaps, total elapsed và retry attempts.

Không cần thu nguyên body hoặc secrets để có các chỉ số này. Đối với `Authorization`, `Cookie` và dữ liệu cá nhân, logs phải che/redact theo policy.

### 17.2. Ví dụ log có phân biệt hop

~~~text
request_id=req-demo-42
hop=gateway
public_target=https://api.example/uploads
method=POST
downstream_http=2
upstream_http=1.1
request_header_bytes=1536
request_body_bytes_received=10485760
request_body_bytes_forwarded=10485760
queue_wait_ms=250
upstream_connect_ms=32
upstream_response_header_wait_ms=3000
response_status=504
error_phase=upstream_response_timeout
~~~

Log trên chỉ là **ví dụ minh họa**, không phải số liệu từ hệ thống thật. Nếu `request_body_bytes_forwarded` bằng số đã nhận, request đã được forward về upstream theo log của gateway, nhưng **không chứng minh ứng dụng đã commit hoặc nhận đủ dữ liệu** nếu connection bị lỗi sau đó. Cần đối chiếu origin logs/trace.

### 17.3. Cách khoanh vùng qua status code

| Client thấy | Câu hỏi ưu tiên |
|---|---|
| `414` | Request-target public hay upstream đã bị rewrite quá dài? |
| `431` | Field nào/số byte nào vượt; H1/H2/H3 decoded headers? |
| `413` | Proxy nào đo body; compressed hay decoded bytes? |
| `408` | Header/body inbound chưa hoàn tất, hay connection timeout trước HTTP? |
| `429` | Rate limit key thuộc user/API key/tenant hay spoofed IP? |
| `503` | Ai từ chối: edge, gateway, origin; queue/pool/health? |
| `502` | Connect/TLS/protocol response/framing ở hop nào? |
| `504` | Gateway nào chờ upstream ở giai đoạn nào; có request đã commit? |
| Không có HTTP status | TLS/transport reset hoặc client local timeout trước response? |

### 17.4. Dùng timestamps để phân biệt upload buffering

~~~text
t=0,0  Client bắt đầu upload
t=1,0  CDN nhận xong 10 MiB
t=1,1  Gateway chưa thấy request
t=1,5  CDN xong quét body và mới forward
t=1,6  Gateway bắt đầu nhận request
t=2,0  Origin bắt đầu xử lý
~~~

Trong ví dụ, origin chưa thấy request lúc `t=1,1` không chứng minh packet loss; có thể CDN buffer/quét toàn body. Đừng suy giới hạn response timeout chỉ từ thanh tiến trình upload của client.

### 17.5. Giám sát pool saturation và kết nối

Theo dõi các chỉ số:

~~~text
active_downstream_connections
active_upstream_connections
idle_pool_connections
active_h2_streams
active_h3_streams
inflight_requests
pending_queue_requests
queue_wait_duration
request_body_bytes
decoded_body_bytes
upstream_connect_errors
timeout_by_phase
retry_attempts
response_stream_resets
~~~

Các tên là **đề xuất đo đạc**, không là metric mặc định của proxy. Nếu `pending_queue_requests` tăng nhưng `active_upstream_connections` vẫn dưới limit, có thể nghẽn worker/app/DB, chứ không phải cần tăng max TCP connections.

### 17.6. Lệnh kiểm thử chỉ để tham khảo

~~~bash
# Quan sát response headers và phase timing của một public endpoint.
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example/health

# Đặt timeout kết nối và tổng thời gian phía curl (các giá trị minh họa).
curl --connect-timeout 3 --max-time 10 https://api.example/health

# Quan sát response stream mà không buffer stdout phía curl.
curl -N https://api.example/events

# Kiểm tra HTTP/2 khi curl build hỗ trợ.
curl --http2 -v https://api.example/health
~~~

Các lệnh **không được thực thi trong bài** và chỉ đo đường client→public endpoint. `--max-time`/`--connect-timeout` là timeout của **client curl**, không tự đổi timeout của gateway hoặc origin. `curl -N` không ép reverse proxy tắt response buffering.

## 18. Java 11+: mô phỏng nhiều tầng giới hạn, không gửi HTTP thật

Ví dụ này cho thấy cách **một request hợp lệ ở tầng trước vẫn có thể bị từ chối ở tầng sau**. Chương trình không tạo HTTP server, không đọc body trên network, không chạy TCP/TLS, không tạo HTTP/2/3 streams và không dùng `HttpClient.send`. Các số liệu byte, số request đang hoạt động và thời gian đợi là **dữ liệu giả lập đã đo được**, không phải header do caller tự khai.

~~~java
public final class LayeredHttpLimitsDemo {
    private static final long MiB = 1024L * 1024L;

    static final class Policy {
        final String hop;
        final long maxTargetBytes;
        final long maxHeaderBytes;
        final long maxRequestBodyBytes;
        final int maxInFlight;

        Policy(String hop, long target, long headers,
               long body, int concurrent) {
            this.hop = hop;
            this.maxTargetBytes = target;
            this.maxHeaderBytes = headers;
            this.maxRequestBodyBytes = body;
            this.maxInFlight = concurrent;
        }
    }

    static final class ObservedRequest {
        final long targetBytes;
        final long headerBytes;
        final long actualBodyBytes;

        ObservedRequest(long target, long headers, long body) {
            this.targetBytes = target;
            this.headerBytes = headers;
            this.actualBodyBytes = body;
        }
    }

    static final class Decision {
        final String hop;
        final int illustrativeHttpStatus; // 0 nghĩa là admit, không phải 200
        final String reason;

        Decision(String hop, int status, String reason) {
            this.hop = hop;
            this.illustrativeHttpStatus = status;
            this.reason = reason;
        }

        @Override
        public String toString() {
            return hop + " => "
                + (illustrativeHttpStatus == 0
                    ? "ADMIT"
                    : illustrativeHttpStatus)
                + " (" + reason + ")";
        }
    }

    // Ở đây actualBodyBytes được giả định là số byte đã ĐO ĐƯỢC.
    // Production cần enforce dần khi đọc stream, không chỉ cuối request.
    static Decision check(Policy p, ObservedRequest r, int inFlight) {
        if (r.targetBytes < 0 || r.headerBytes < 0
            || r.actualBodyBytes < 0 || inFlight < 0) {
            return new Decision(p.hop, 400, "invalid demo measurements");
        }
        if (r.targetBytes > p.maxTargetBytes) {
            return new Decision(p.hop, 414, "request target too long");
        }
        if (r.headerBytes > p.maxHeaderBytes) {
            return new Decision(p.hop, 431, "request fields too large");
        }
        if (r.actualBodyBytes > p.maxRequestBodyBytes) {
            return new Decision(p.hop, 413, "request content too large");
        }
        if (inFlight >= p.maxInFlight) {
            return new Decision(p.hop, 503, "demo concurrency saturated");
        }
        return new Decision(p.hop, 0, "within demo admission policy");
    }

    // Bounded streaming quota: tránh cộng tràn số nguyên khi nhận chunk.
    static boolean fitsNextChunk(long received, long next, long max) {
        return received >= 0 && next >= 0
            && received <= max && next <= max - received;
    }

    // Chỉ mô phỏng gateway ĐÃ CHỜ upstream lâu hơn remaining budget.
    // Không phải mọi client timeout đều là HTTP 504.
    static Decision upstreamWait(long remainingMs, long actualWaitMs) {
        if (remainingMs < 0 || actualWaitMs < 0) {
            return new Decision("gateway", 400, "bad demo timer input");
        }
        if (actualWaitMs > remainingMs) {
            return new Decision("gateway", 504, "upstream wait expired");
        }
        return new Decision("gateway", 0, "upstream replied in time");
    }

    public static void main(String[] args) {
        Policy edge = new Policy(
            "edge", 2048, 16384, 8 * MiB, 100);
        Policy gateway = new Policy(
            "gateway", 4096, 8192, 32 * MiB, 20);
        Policy origin = new Policy(
            "origin", 4096, 32768, 64 * MiB, 40);

        // Case 1: 10 MiB không vượt origin 64 MiB
        // nhưng vượt edge 8 MiB => bị chặn trước gateway.
        ObservedRequest upload = new ObservedRequest(
            400, 1000, 10 * MiB);
        System.out.println(check(edge, upload, 10));
        // edge => 413 (request content too large)

        // Case 2: 12 KiB headers qua edge 16 KiB,
        // nhưng vượt gateway 8 KiB.
        ObservedRequest largeHeaders = new ObservedRequest(
            400, 12 * 1024, 1024);
        System.out.println(check(edge, largeHeaders, 10));
        // edge => ADMIT
        System.out.println(check(gateway, largeHeaders, 10));
        // gateway => 431 (request fields too large)

        // Case 3: message nhỏ, nhưng gateway đã đủ 20 in-flight.
        ObservedRequest small = new ObservedRequest(400, 1000, 512);
        System.out.println(check(gateway, small, 20));
        // gateway => 503 (demo concurrency saturated)
        System.out.println(check(origin, small, 5));
        // origin => ADMIT; nhưng request đã bị gateway chặn

        // Case 4: kiểm tra ngưỡng khi nhận chunk kế tiếp.
        System.out.println(fitsNextChunk(7 * MiB, 2 * MiB, 8 * MiB));
        // false, vì 9 MiB > 8 MiB

        // Case 5: tổng budget còn 3 giây, upstream chờ 5 giây.
        System.out.println(upstreamWait(3000, 5000));
        // gateway => 504 (upstream wait expired)
    }
}
~~~

### 18.1. Điều quan trọng nhất của ví dụ

1. Edge có body limit 8 MiB và origin 64 MiB: **upload 10 MiB bị edge chặn**. Không sửa bằng cách tăng body limit origin.
2. Header 12 KiB hợp lệ với giả định edge 16 KiB nhưng vượt gateway 8 KiB: request bị chặn ở **hop thứ hai**.
3. Gateway đủ 20 in-flight slots có thể reject một request nhỏ dù origin vẫn còn capacity.
4. `fitsNextChunk` mô phỏng **đếm byte trong lúc đọc**, không chỉ kiểm tra `Content-Length` trước khi upload.
5. `upstreamWait` chỉ giả lập trường hợp **gateway chờ upstream quá hạn**; nó không tuyên bố một timeout tại client cũng là 504.

### 18.2. Cần thay gì để triển khai hệ thống thật?

- Lấy target/header/body bytes từ **HTTP parser hợp lệ** và đo byte đúng quy tắc, không tin số đo do request header tùy ý khai.
- Cấu hình riêng H1 request-line/header, H2/H3 field sections, framing và decoded data limits.
- Thiết kế admission control **atomic** theo concurrency, không dùng một số `inFlight` tự truyền không đồng bộ.
- Giới hạn tài nguyên trên streaming request theo từng chunk/byte; tính compressed/decoded bytes nếu ứng dụng giải nén.
- Dùng timeout theo từng pha và clock đo elapsed phù hợp; propagate deadline/cancellation có kiểm soát.
- Thực thi socket pool/H2-H3 streams/QUIC flow control, queue backpressure, retries và graceful draining.
- Xác thực caller và trusted proxy metadata trước khi tạo rate-limit/tenant quotas.
- Ghi metrics, logs, tracing để xác định chính xác hop/phase và cleanup.

### 18.3. Những giới hạn của bài demo

- Không có networking, không mở connection, không xử lý `100 Continue`, `Chunked` hay SSE/gRPC.
- Không biên dịch hoặc chạy formal test suite; chương trình là mô hình đọc hiểu và có thể được tự chạy riêng trong môi trường Java 11.
- Trật tự kiểm tra của `check` chỉ là **policy minh họa**. Một proxy thật có thể reject syntax, overload hoặc body theo thời điểm khác nên status quan sát có thể khác.
- `ADMIT` không phải HTTP `200 OK`: nó chỉ cho biết **chưa bị chính sách minh họa này chặn**, không có nghĩa request đã hoàn tất nghiệp vụ.
- Các số 8/16/32/64 MiB và concurrency 20/40/100 đều là số giả định để dạy cách phân tích, không phải thông số mặc định của proxy cụ thể.

## 19. Bài tập tình huống có lời giải

### Bài A — Body limit không nằm ở backend

Edge cho tối đa 8 MiB request body, gateway cho 32 MiB, origin cho 64 MiB. Client gửi 10 MiB không nén.

**Hỏi:** Nếu mọi tầng áp limit đúng như mô hình, request đi đến tầng nào?

**Lời giải:** Edge có thể từ chối bằng `413 Content Too Large` trước khi forward. Tăng origin limit từ 64 lên 128 MiB **không thay đổi** giới hạn edge. Cần xác định tầng sở hữu limit rồi thống nhất hợp đồng upload.

### Bài B — Header lớn nhưng body nhỏ

Request chỉ có body 100 byte nhưng `Cookie` và `Forwarded` nhiều phần tử khiến header section vượt ngưỡng gateway.

**Hỏi:** `413` có phải status phù hợp nhất vì “request quá lớn” không?

**Lời giải:** Không nên đánh đồng. `431 Request Header Fields Too Large` được dùng cho header section quá lớn; `413` dành cho content của request. Kiểm tra header bytes, số fields, cookie và việc append metadata.

### Bài C — URI quá dài

~~~http
GET /search?ids=1,2,3,... HTTP/1.1
Host: api.example

~~~

**Hỏi:** Khi request-target vượt ngưỡng, status nào có ngữ nghĩa tương ứng?

**Lời giải:** `414 URI Too Long`. Không tự cắt query để “cứu” request vì có thể đổi tài nguyên hoặc điều kiện truy vấn; cần thiết kế request representation phù hợp.

### Bài D — Bytes và ký tự Unicode

Một chuỗi query có 100 ký tự Unicode; server tính giới hạn theo byte khi mã hóa URI.

**Lời giải:** Không được coi đó chắc chắn là 100 byte. UTF-8 và percent-encoding có thể làm độ dài byte tăng; cần đo theo **định nghĩa request-target mà parser/proxy áp dụng**, không chỉ `String.length()`.

### Bài E — Header compression giúp né 431?

HTTP/2 gửi header block nén HPACK chỉ 1 KiB nhưng danh sách fields sau decoding lớn hơn limit receiver.

**Lời giải:** Không được suy nén nhỏ nghĩa hợp lệ. Receiver phải áp quy tắc header list và giới hạn tài nguyên giải mã; `SETTINGS_MAX_HEADER_LIST_SIZE` là một cơ chế thông báo giới hạn phù hợp H2, không thay parser/security policy.

### Bài F — H2 frame size và body max

Origin hỗ trợ H2 DATA frame tối đa theo setting; client gửi một body 20 MiB qua nhiều frames.

**Hỏi:** Một frame hợp lệ có bảo đảm toàn body hợp lệ theo quota không?

**Lời giải:** Không. Giới hạn **frame size** chỉ áp từng frame; max request content cần xét **tổng content**. Streams/flow control cũng là giới hạn khác.

### Bài G — Chưa có Content-Length

Client gửi request streaming mà không biết trước tổng body bytes.

**Hỏi:** Proxy chỉ cần kiểm tra field `Content-Length` là đủ để giới hạn upload?

**Lời giải:** Không. Nó phải đếm bytes thực nhận và áp max body trong lúc streaming, kể cả với H1 chunked hay H2/H3 data streams.

### Bài H — Request compressed nhỏ nhưng decoded lớn

Một body gzip 4 KiB giải nén thành 200 MiB; backend chỉ được phép xử lý tối đa 20 MiB decoded JSON.

**Lời giải:** Giới hạn chỉ trên encoded bytes không đủ chống decompression bomb. Cần decoded-size/CPU/depth limits theo vị trí giải nén và policy; Content-Encoding gzip không giống HPACK/QPACK.

### Bài I — `Expect: 100-continue`

Client nhận `HTTP/1.1 100 Continue` rồi tải file lên; sau đó nhận `413`.

**Lời giải:** `100` là response tạm thời, không bảo đảm final acceptance. Sau khi body đến, server vẫn có thể phát hiện vượt kích thước hoặc từ chối validation.

### Bài J — Chờ headers quá lâu

Client mở nhiều connections và gửi một vài byte header mỗi phút.

**Hỏi:** Chỉ giới hạn body size có ngăn tài nguyên bị chiếm lâu không?

**Lời giải:** Không. Cần header read deadline/minimum read rate, max incomplete connections và header limits. `408` có thể phù hợp khi server không nhận complete request kịp hạn, nhưng không phải mọi ngắt kết nối đều có HTTP status.

### Bài K — Idle timeout hay absolute deadline?

SSE phát comment heartbeat mỗi 5 giây; gateway có idle timeout 20 giây và absolute deadline 60 giây.

**Hỏi:** Stream có sống vô hạn không nếu heartbeat được forward?

**Lời giải:** Không. Heartbeat có thể ngăn idle timeout nếu được tính là activity, nhưng absolute deadline 60 giây vẫn có hiệu lực. Cần policy riêng cho streaming nếu muốn phiên lâu hơn.

### Bài L — 504 sau POST

Gateway đã forward `POST /payments` và đợi response quá lâu, rồi trả `504`.

**Hỏi:** Có thể khẳng định backend chưa ghi giao dịch và retry ngay không?

**Lời giải:** Không. Backend có thể đã commit nhưng response bị muộn/mất. Cần idempotency key, trạng thái transaction và retry contract.

### Bài M — Connect timeout khác handler timeout

Gateway mất thời gian trong TLS handshake với backend do certificate invalid.

**Hỏi:** Tăng timeout của SQL query ở origin có giải quyết không?

**Lời giải:** Không. Vấn đề ở upstream TLS/peer identity trước HTTP handler; kiểm tra certificate SAN/trust/hostname verification, TLS handshake logs và đúng hop. Không tắt TLS verification để né lỗi.

### Bài N — Queue chờ quá lâu

Caller deadline 5 giây; request chờ gateway queue 4,5 giây, origin cần 1 giây.

**Lời giải:** Dù origin xử lý trong 1 giây, tổng thời gian 5,5 giây đã vượt caller budget. Cần admission control, queue wait cap, giảm nghẽn hoặc điều chỉnh hợp đồng deadline; không chỉ tăng origin timeout.

### Bài O — HTTP/1.1 keep-alive

Một TCP connection H1 được tái sử dụng cho ba GET liên tiếp.

**Hỏi:** `max_connections=1` có luôn nghĩa chỉ xử lý được đúng một request trong suốt đời connection?

**Lời giải:** Không. Persistent connection có thể phục vụ nhiều request theo thời gian; H1 pipelining cũng tồn tại với response ordering, nhưng H1 không multiplexed streams như H2. Cần phân biệt pool size, active requests và lifetime.

### Bài P — HTTP/2 multiplex

Một H2 connection có 20 streams đồng thời, nhưng ứng dụng chỉ có 5 slots xử lý backend.

**Lời giải:** Còn 15 streams có thể chờ, bị backpressure hoặc reject theo policy. **Stream concurrency của protocol không bảo đảm capacity ứng dụng**.

### Bài Q — HTTP/3 không dùng nguyên setting H2

Một kỹ sư muốn copy `SETTINGS_MAX_CONCURRENT_STREAMS` từ H2 sang H3 rồi coi đã giới hạn mọi streams.

**Lời giải:** Không thể đồng nhất setting. H3 sử dụng QUIC MAX_STREAMS/flow control và H3 settings tương ứng cho field sections; cần xét transport và application limits riêng.

### Bài R — Mỗi client có nhiều requests đồng thời

Gateway giới hạn tối đa 100 connections, mỗi H2 connection có thể chở nhiều request streams.

**Hỏi:** Có thể suy gateway chỉ có 100 in-flight requests?

**Lời giải:** Không. Connection count khác stream count và active application requests. Phải có concurrency quota riêng, đồng thời đo pool/queue/flow control.

### Bài S — Rate limit và 429

API key cho tối đa 100 requests/phút. Caller gửi 200 requests nhỏ trong một phút, không có vấn đề size hoặc timeout.

**Lời giải:** `429 Too Many Requests` có thể phù hợp. Body/header limits không giải quyết vượt quota; khóa quota cần dựa vào API key/principal đã xác thực chứ không tin `X-Forwarded-For` giả.

### Bài T — Service overloaded và 503

Gateway còn rất ít memory và không có backend healthy, nhưng caller chưa vượt quota cá nhân.

**Lời giải:** `503 Service Unavailable` có thể phù hợp khi service không sẵn sàng/overload; không nhất thiết trả `429` vì caller chưa vượt rate limit. Kiểm tra health, pool và admission control.

### Bài U — Request quá nhiều bytes nhưng không có 413

Client library đặt max **response** body là 5 MiB; origin gửi download 10 MiB thành công.

**Hỏi:** Phải hiểu đây là lỗi `413` từ origin không?

**Lời giải:** Không. `413` liên quan request content; client có thể tự hủy khi response vượt limit. Cần quan sát byte counts, stream reset và nguồn tạo lỗi.

### Bài V — Connection close trong lúc streaming

Origin đang stream dữ liệu gRPC; gateway nhận tín hiệu client cancel và đóng stream.

**Hỏi:** Việc client cancel có chứng minh tác vụ backend đã rollback không?

**Lời giải:** Không. Cancellation propagation có thể dừng xử lý đang tiếp diễn nhưng không tự undo side effects đã commit. Cần transaction/idempotency application policy.

### Bài W — Cùng request nhưng gateway và origin báo khác nhau

Edge log ghi đã nhận 10 MiB body; gateway log ghi mới nhận 8 MiB rồi upstream bị reset; client thấy `502`.

**Lời giải:** Không thể kết luận origin đã nhận đủ 10 MiB. Client→edge và gateway→origin là các hops khác nhau. Đối chiếu bytes **được nhận/gửi trên từng hop**, reset reason và nơi phát `502`.

### Bài X — Phân tích tổng hợp

Kiến trúc giả định:

~~~text
Client → CDN (max body 20 MiB, header 12 KiB)
       → Gateway (max body 40 MiB, header 8 KiB,
                  max active requests 50, upstream wait 3 s)
       → Origin (max body 100 MiB, handler 2 s)
~~~

Các request riêng biệt:

1. Body 30 MiB, header 1 KiB.
2. Body 1 KiB, header 10 KiB.
3. Body 1 KiB, header 1 KiB, gateway đã có đủ 50 in-flight requests.
4. Body 1 KiB, header 1 KiB, gateway còn slot nhưng chờ origin 5 giây.

**Lời giải:**

1. CDN có thể chặn bằng `413` vì 30 MiB lớn hơn 20 MiB dù origin cho 100 MiB.
2. CDN có thể chấp nhận 10 KiB headers, gateway có thể chặn bằng `431` do giới hạn 8 KiB.
3. Gateway có thể từ chối do concurrency/overload (chẳng hạn `503` theo policy), mặc dù request nhỏ.
4. Nếu gateway thật sự phải chờ upstream lâu hơn giới hạn 3 giây và chưa có response hợp lệ, `504` có thể phù hợp. Số “handler 2 giây” không đủ để loại trừ connect/queue/delay, và status chính xác tùy phase/implementation.

**Bài học:** Không thể suy response chỉ từ kích thước body hoặc timeout origin. Cần xem **giới hạn nào, tính trên đại lượng nào, ở hop nào, và trạng thái của các request/streams đang diễn ra**.

## 20. Checklist thiết kế, vận hành và tài liệu quy phạm

### 20.1. Ma trận định hướng theo endpoint

| Loại endpoint | Kích thước | Timeout/deadline | Connections/streams |
|---|---|---|---|
| `GET /health` | Target/headers nhỏ, body ngắn | Deadline ngắn, fail-fast | Không chiếm worker lâu; tránh health probes gây tải |
| `GET /catalog` | Response có thể cache và nén | Có thể giới hạn total latency | H2/H3 concurrency, cache hit giảm upstream load |
| `POST /orders` JSON | Body/decoded JSON caps, parser depth | Deadline unary rõ | In-flight cap, idempotency của nghiệp vụ |
| `POST /uploads` lớn | Body limit, disk quota, encoded/decoded policy | Body read rate và total upload policy | Bounded streaming/buffering, concurrency quota |
| `GET /download` lớn | Response size/Range, bytes streamed | Body idle timeout; không đặt unary deadline quá ngắn | Downstream backpressure và buffer limits |
| `GET /events` SSE | Event size, header limits | Idle timeout/heartbeat, stream lifetime riêng | Long-lived stream slot quota |
| gRPC unary | Message size và trailers | RPC deadline | H2 concurrency/flow control |
| gRPC bidirectional | Limits từng message/stream | Streaming deadline/cancellation | Streams và flow control hai chiều |
| WebSocket chat | Frame/message size | Handshake, idle, lifetime riêng | Max active upgraded connections |
| `POST /payments` | Body nhỏ có validation | Deadline + transaction idempotency | Không replay tự động khi outcome không rõ |

Các giá trị và cơ chế phải đến từ **hợp đồng API, traffic profiles và sản phẩm đang chạy**, không phải copy nguyên một bảng mặc định cho mọi endpoint.

### 20.2. Checklist cấu hình tại public edge / CDN

1. Xác thực public host/URI, TLS policy và giới hạn request-target/header section phù hợp.
2. Quy định max request body theo route, tính rõ **bytes encoded/decoded** và cách xử lý chunked/streams.
3. Có header read timeout, body idle/min-rate policy, max incomplete connections.
4. Không cấp RAM/disk vô hạn cho request buffering hoặc WAF inspection; giới hạn file tạm và cleanup.
5. Rate-limit theo key đã xác thực hoặc observed peer do trusted ingress xác minh; không tin XFF client tự khai.
6. Kiểm tra response-header limit, caching/`Vary`, streaming flush và downstream slow-client pressure.
7. Thiết lập connection/stream limits, overload shedding, drain và telemetry theo hop.
8. Không để CDN cache hit che mất visibility của traffic: lưu cache metrics/traces phù hợp.

### 20.3. Checklist tại gateway / service mesh

1. Tách **max downstream connections**, **upstream connection pool**, **active requests** và **H2/H3 stream concurrency**.
2. Dùng bounded queues, chặn request quá hạn trước khi chiếm slot upstream; đo queue wait.
3. Phân biệt connect, TLS, response-header, body idle và total deadline.
4. Propagate cancellation/deadlines có kiểm soát, không tự retry mọi POST hoặc streaming RPC.
5. Với H1↔H2/H3 conversion, kiểm tra Host/:authority, framing, Content-Length, trailers và connection-specific fields.
6. Bảo vệ body transforms/decompression khỏi expansion và CPU/disk spikes.
7. Hỗ trợ SSE/gRPC/WebSocket theo **đúng protocol** và timeout riêng.
8. Xác thực upstream peer/certificate; đừng tắt hostname verification để tránh gateway errors.
9. Quan sát upstream bytes, status source, queue, resets, retries và per-hop connection counts.

### 20.4. Checklist tại origin

1. Chỉ định max request body, decoded payload, parser nesting và authentication trước khi xử lý đắt tiền.
2. Có worker/DB pool/concurrency caps phù hợp, không chỉ tăng HTTP connections.
3. Trả lỗi rõ ràng khi có thể; không giả định body đã được client hoặc gateway truyền đầy đủ.
4. Với response streaming, flush và backpressure đúng, không buffer vô hạn.
5. Với `POST` có tác dụng phụ, xử lý idempotency và kết quả khi caller đã timeout.
6. Ghi trace/request ID đã sanitize, status/phase và metrics nhưng không log credentials/payload bí mật.
7. Test origin thông qua **đường đi nhiều hop thực tế**, không chỉ gọi thẳng `localhost`.

### 20.5. Checklist cho HTTP client

1. Đặt connect timeout, total deadline và khả năng hủy request theo nhu cầu ứng dụng.
2. Dùng body publisher streaming khi cần; không tự đưa file lớn vào RAM nếu client library có lựa chọn khác.
3. Đọc response stream theo từng phần; `bodyAsString`/`readAllBytes` có thể chờ hết và tiêu tốn memory.
4. Kiểm tra status trước khi parse body, nhưng vẫn phải đọc/kiểm tra framing và RPC trailers khi cần.
5. Chỉ retry trong giới hạn policy/idempotency; tôn trọng `Retry-After` phù hợp và tránh retry storm.
6. Giới hạn redirects, kiểm tra destination host/scheme/port và credentials cho mỗi request mới.
7. Xử lý partial response, cancellation, timeout và stream reset không làm nhân đôi nghiệp vụ.

### 20.6. Quy trình debug ngắn gọn

~~~mermaid
flowchart TD
    A["Client thấy lỗi hoặc độ trễ"] --> B{"Có HTTP status không?"}
    B -->|"Không"| T["Xem DNS/TCP/TLS/QUIC/client timeout"]
    B -->|"Có"| C["Xác định hop thực sự tạo response"]
    C --> D{"Đang vượt loại giới hạn nào?"}
    D -->|"414/431/413"| S["Đo URI/header/body bytes tại hop"]
    D -->|"429/503"| Q["Đo quota, queue, active requests, pools"]
    D -->|"408/504"| W["Đo phase timeout và remaining deadline"]
    D -->|"502/reset"| P["Xem TLS, framing, upstream error/connection"]
    S --> V["So hợp đồng và policy từng tầng"]
    Q --> V
    W --> V
    P --> V
~~~

Nếu request được đệm/chuyển đổi, hãy đo số byte **nhận và phát** trên từng hop; nếu H2/H3 multiplex, đo cả **connections lẫn streams**; nếu bị timeout, ghi cụ thể **giai đoạn chờ** thay vì một dòng “timeout” chung.

### 20.7. Mười điểm nhớ lâu

1. **Mỗi hop có limits độc lập**: cấu hình backend lớn hơn không thể vượt ngưỡng của CDN.
2. **414 / 431 / 413** lần lượt liên quan request-target, header fields và request content.
3. **408 / 504** khác nhau về nơi và vai trò chờ; không phải mọi timeout đều có HTTP status.
4. **429 / 503** thường phản ánh quota caller và service availability khác nhau.
5. **502** đòi kiểm tra upstream/protocol ở đúng gateway, không tự quy về CPU backend.
6. **Connection ≠ stream ≠ request đang xử lý ≠ requests/giây**.
7. **Idle timeout ≠ absolute deadline**; streaming cần chính sách riêng.
8. **Header/body nén nhỏ** không loại trừ kích thước decoded lớn hoặc parser overload.
9. **Timeout sau POST không chứng minh chưa commit**; retries cần idempotency.
10. **Đo theo hop và phase** mới biết nên sửa giới hạn nào.

**Kết luận:** Hành trình HTTP request–response là chuỗi các quyết định về **kích thước thông điệp, thời gian được phép chờ và số công việc/kết nối đang hoạt động**. Chúng được áp dụng tại nhiều intermediary, trên cả hai chiều request/response và qua nhiều phiên bản HTTP. Một hệ thống bền vững không chỉ đặt các ngưỡng lớn hơn, mà cần **budget rõ theo endpoint, giới hạn tài nguyên có kiểm soát, cancellation/retry đúng ngữ nghĩa và telemetry đủ để xác định hop tạo lỗi**.

### 20.8. Tài liệu quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request content, semantics `408`/`413`/`414`/`502`/`503`/`504`, intermediaries, `Expect: 100-continue`, idempotency và `Retry-After`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request line, header section framing, `Content-Length`, `Transfer-Encoding: chunked`, persistent connections và message parsing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `SETTINGS_MAX_CONCURRENT_STREAMS`, `SETTINGS_MAX_FRAME_SIZE`, `SETTINGS_MAX_HEADER_LIST_SIZE`, flow control, stream resets và `GOAWAY`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): H3 request/response streams, field sections và `SETTINGS_MAX_FIELD_SECTION_SIZE`.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): connection/stream flow control, MAX_STREAMS, resets, transport errors và idle timeout.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake và chứng thực bảo vệ từng hop.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, freshness, authenticated responses và shared cache restrictions.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): trusted `Forwarded` metadata để hiểu client-side peers qua nhiều proxy.
- [RFC 8441 — WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html) và [RFC 9220 — WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): extended CONNECT khi hỗ trợ WebSocket trên H2/H3.
- [RFC 6455 — WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket handshake, frames và connection lifecycle.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): event-stream format, SSE và xử lý kết nối lâu dài.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary/bidirectional streaming, cancellation và deadlines.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): gRPC framing, trailers và status trong HTTP/2.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client, timeouts, HTTP version selection và asynchronous calls.






