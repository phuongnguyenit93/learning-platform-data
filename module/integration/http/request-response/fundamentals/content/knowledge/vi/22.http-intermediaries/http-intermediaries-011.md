# Chuyển đổi phiên bản HTTP giữa các chặng

Browser gọi `https://api.example/v1/orders/42` qua **HTTP/3**, CDN liên hệ API gateway bằng **HTTP/2**, còn gateway kết nối backend qua **HTTP/1.1**. Response đi ngược lại: backend phát H1 response, gateway đóng gói thành H2 response, CDN gửi cho browser bằng H3. Đối với ứng dụng, method `GET`, status `200` và JSON có thể vẫn giữ đúng ý nghĩa, nhưng **byte format, đường ranh giới message, header rules, stream lifecycle và transport hoàn toàn khác**.

Chuyển đổi phiên bản HTTP tại intermediary (thường gọi *protocol translation*, *downgrade* hoặc *upgrade* theo hướng version) không phải đổi một chuỗi `HTTP/1.1` thành `HTTP/2`. Nó cần **đọc thông điệp inbound bằng đúng parser**, chuẩn hóa nội dung theo ngữ nghĩa HTTP, loại bỏ metadata chỉ hợp lệ trên một kết nối, rồi **tạo thông điệp outbound theo quy tắc phiên bản mới**. Một bước làm sai có thể biến thành `400`, `421`, `502`, request smuggling, nội dung response hỏng, cache nhầm tenant hoặc streaming bị dồn cục.

Đây là bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mô-đun giúp hiểu đầy đủ hành trình request–response qua URL, method, status, headers, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Trong bài này, trọng tâm là **chuyển đổi trên từng hop nhưng không phá hợp đồng HTTP đầu–cuối**.

Sau bài học, bạn có thể:

1. Vẽ hành trình H1↔H2↔H3 và phân biệt **phiên bản inbound/outbound** của từng intermediary.
2. Chuyển ngữ nghĩa **request-target / Host** của H1 sang `:method`, `:scheme`, `:authority`, `:path` của H2/H3 và ngược lại, có xác thực authority.
3. Hiểu vì sao H1 `Transfer-Encoding: chunked` **không được copy** sang H2/H3, trong khi `Content-Encoding` có ý nghĩa khác.
4. Xử lý `Content-Length`, trailers, end-of-message, HEAD/204/304, 1xx interim responses và `CONNECT` đúng ngữ nghĩa.
5. Phân biệt HTTP/1.1 persistent connections với H2/H3 multiplexing, flow control, stream reset, deadline và backpressure.
6. Giải thích TLS/ALPN, H3/QUIC discovery, `Alt-Svc`, `Via` và `Forwarded` mà không suy vượt quá dữ liệu.
7. Nhận diện các vấn đề security như CL/TE ambiguity, header injection, `Host`/`:authority` mismatch, hop-by-hop metadata và trust boundary.
8. Chẩn đoán lỗi 421/502/503/504/stream reset qua từng hop, kể cả cache, redirect, SSE, gRPC và WebSocket.
9. Thực hành Java 11 mô phỏng translation ở **mức mô hình dữ liệu**, không kết nối mạng hoặc đóng giả một H2/H3 parser thực sự.

## 1. Phiên bản HTTP là thuộc tính của từng hop, không phải của toàn hành trình

~~~mermaid
flowchart LR
    C["Browser"] -->|"H3 / QUIC + TLS"| E["CDN edge"]
    E -->|"H2 / TLS"| G["API gateway"]
    G -->|"H1 / TCP + TLS"| O["Origin"]
    O --> G
    G --> E
    E --> C
~~~

Giả định trên là **một kiến trúc minh họa**. Mỗi kết nối có thể thương lượng protocol và TLS khác nhau:

| Chặng | Bên gửi | Bên nhận | Protocol **trên kết nối đó** |
|---|---|---|---|
| Browser→CDN | Browser | CDN | HTTP/3 |
| CDN→gateway | CDN | Gateway | HTTP/2 |
| Gateway→origin | Gateway | Origin | HTTP/1.1 |
| Origin→gateway | Origin | Gateway | HTTP/1.1 |
| Gateway→CDN | Gateway | CDN | HTTP/2 |
| CDN→browser | CDN | Browser | HTTP/3 |

Gateway là **server** đối với request nó nhận từ CDN, đồng thời là **client** đối với request nó phát tới origin. Khi trả response, hướng trao đổi đảo lại nhưng protocol của mỗi kết nối đang tồn tại vẫn áp dụng cho hop tương ứng.

### 1.1. “HTTPS” không đồng nghĩa “HTTP/2”

URL:

~~~text
https://api.example/v1/orders/42
~~~

cho biết scheme HTTPS, **không** nêu Browser phải dùng H1/H2/H3. HTTP/1.1 và HTTP/2 có thể chạy trên TLS/TCP; HTTP/3 chạy trên QUIC với TLS tích hợp. Endpoint/người dùng có thể chọn hoặc thương lượng theo khả năng/cấu hình.

### 1.2. “Upgrade” có ít nhất hai nghĩa dễ nhầm

- **Chuyển giữa các hop:** CDN nhận H3 rồi phát H2 upstream; đây là *protocol translation*, không có nghĩa browser đã “hạ cấp” kết nối của chính nó.
- **HTTP/1.1 Upgrade mechanism:** một kết nối H1 dùng `Connection: Upgrade` và `Upgrade: ...` để đổi protocol trên kết nối hiện tại (ví dụ WebSocket H1). Nó **không** đồng nghĩa mọi gateway H1→H2 phải dùng H1 `Upgrade`.

H2 thường được chọn qua TLS ALPN trong triển khai HTTPS, còn H3 có cơ chế discovery riêng; đừng dùng từ “upgrade” để thay thế cả ba cơ chế.

### 1.3. Chuyển đổi thành công nghĩa là bảo toàn **semantics**

~~~text
Request:
  method = GET
  public target = https://api.example/v1/orders/42
  Accept = application/json

Response:
  status = 200
  content type = application/json
  body = {"id":42}
~~~

Mô hình dữ liệu ở trên có thể được biểu diễn trên H1/H2/H3 khác nhau. **Bảo toàn ngữ nghĩa** không có nghĩa phải giữ nguyên tất cả bytes:

- H1 start-line được chuyển thành H2/H3 pseudo-headers.
- H1 chunk framing được bỏ khi tạo DATA.
- Hop-by-hop H1 fields bị loại.
- Content bytes có thể được stream theo những ranh giới khác.
- Reverse proxy có thể rewrite target nội bộ theo hợp đồng routing.
- Metadata như `Content-Length`, validators hoặc compression phải được cập nhật **nếu body thực sự biến đổi**.

Đừng nhầm “không copy nguyên bytes” với “được tự sửa method, cache semantics hoặc user authentication”.

## 2. Ba họ wire format: H1 text, H2 binary frames, H3 QUIC streams

### 2.1. HTTP/1.1: start-line, field lines và body framing

Request H1:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

Response H1:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

Đoạn response trên có **9 byte ASCII** cho content `{"id":42}`. Bản in Markdown dùng xuống dòng dễ nhìn; trên H1 wire phải tuân thủ CRLF và rules về message framing. Header/body boundary là dòng trống theo format H1.

### 2.2. HTTP/2: pseudo-headers, HEADERS/DATA, stream

Thông điệp tương đương ở **mức field block đã giải mã** có thể biểu diễn:

~~~text
Request (logic; KHÔNG phải bytes H2 trên wire):
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  accept: application/json

Response (logic; KHÔNG phải bytes H2 trên wire):
  :status: 200
  content-type: application/json
  content-length: 9
  DATA: {"id":42}
  END_STREAM
~~~

H2 không dùng `GET /... HTTP/2` như một text request-line trên wire. H2 dùng **binary frames, HTTP field blocks** được mã hóa bằng HPACK và streams được ghép kênh trên một kết nối.

### 2.3. HTTP/3: ngữ nghĩa field tương tự, transport khác

~~~text
Request (logic; KHÔNG phải bytes H3 trên wire):
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  accept: application/json

Response (logic; KHÔNG phải bytes H3 trên wire):
  :status: 200
  content-type: application/json
  content-length: 9
  DATA: {"id":42}
  stream kết thúc theo quy tắc H3/QUIC
~~~

H3 dùng HTTP framing trên **QUIC streams**, field sections nén bằng QPACK, không dùng TCP/H2 frame format. H2 và H3 cùng chia sẻ HTTP semantics và nhiều pseudo-header conventions, nhưng **không có nghĩa một H2 frame được copy nguyên vào QUIC stream**.

### 2.4. So sánh trực quan

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Transport phổ biến | TCP, có thể TLS | TCP, thường TLS | QUIC với TLS tích hợp |
| Message start | Text start-line | Pseudo-headers + binary frames | Pseudo-headers + H3 frames trên QUIC |
| Header compression | Không có cơ chế H1 tương đương HPACK | HPACK | QPACK |
| Content framing | `Content-Length`, chunked, rules đặc thù | DATA frames/END_STREAM | DATA frames và QUIC stream end |
| H1 `Transfer-Encoding: chunked` | Hợp lệ theo quy tắc H1 | Không dùng, bị cấm | Không dùng, bị cấm |
| Multiplexing | Không như H2/H3 | Nhiều streams | Nhiều streams |
| Flow control | TCP và tầng ứng dụng | TCP + HTTP/2 DATA flow control | QUIC stream/connection flow control |
| Abort một stream | Không có H2 stream reset độc lập | `RST_STREAM` | QUIC/H3 stream error/reset |
| Connection-level close | TCP close | GOAWAY/TCP close | H3 GOAWAY/QUIC connection close |

**Đọc bảng theo protocol version, không theo URL scheme.** Cùng `https://...` có thể được chở bằng cả ba phiên bản tùy hop.

## 3. Đường đi của request target: Host H1 và pseudo-headers H2/H3

Đây là một trong những bước dễ gây routing và security bugs nhất khi translation.

### 3.1. H1 origin-form với Host

~~~http
GET /v1/orders/42?include=items HTTP/1.1
Host: api.example
Accept: application/json

~~~

Trong **origin-form**, request-target chứa path và query; authority nằm trong `Host`. Nếu inbound hop dùng TLS, gateway có thể biết connection scheme là HTTPS từ listener/transport đã xác minh, không phải từ một header `X-Forwarded-Proto` client tự khai.

Đối với request H2/H3 thông thường, gateway sẽ có một field block logic:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42?include=items
accept: application/json
~~~

Các pseudo-headers mang semantics của method, scheme, authority và path. **Không tạo một chuỗi `GET /... HTTP/2` trên wire**.

### 3.2. H1 absolute-form khi client gọi forward proxy

~~~http
GET http://catalog.example:8080/items?q=java HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

Forward proxy H1 có thể nhận **absolute-form** target. Khi chuyển sang H2/H3, proxy phải xác định target URI từ request-target đúng quy tắc, không đơn thuần copy raw `Host` mà bỏ qua authority của absolute URI. Ngược lại khi phát H1 lên origin, proxy thường sử dụng origin-form và `Host` phù hợp:

~~~http
GET /items?q=java HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

### 3.3. H1 authority-form với CONNECT

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

`CONNECT` yêu cầu xử lý đặc biệt: request target là **authority-form** và sau khi tunnel thành công, data bên trong tunnel **không trở thành một HTTP response body thông thường** để tự thêm fields. Với H2/H3, `CONNECT` có pseudo-header conventions riêng; sẽ xem kỹ ở phần tunnel.

### 3.4. H1 asterisk-form cho server-wide OPTIONS

~~~http
OPTIONS * HTTP/1.1
Host: api.example

~~~

Trong trường hợp phù hợp, representation H2/H3 có `:method: OPTIONS` và `:path: *`. Đừng tự biến `*` thành `/`, vì request-target semantics đã khác.

### 3.5. Quy tắc không được tùy tiện trộn authority

Một request sai/mâu thuẫn:

~~~text
H1 absolute URI authority: billing.example
H1 Host: admin.example
Client-provided X-Forwarded-Host: internal.example
~~~

Không được tùy tiện chọn “header cuối”, “header đầu” hoặc “giá trị có vẻ nội bộ” làm target. H1 absolute-form, `Host` và H2/H3 `:authority` có quy tắc validation/consistency; proxy còn phải kiểm tra trusted forwarding metadata. Nếu chọn khác nhau giữa CDN và backend, có thể xảy ra **host confusion, cache poisoning, tenant crossover hoặc SSRF**.

### 3.6. Route rewrite phải là một bước có chủ đích

~~~text
Public request:
  https://api.example/v1/orders/42

Gateway upstream target:
  https://orders.internal:8443/orders/42
~~~

Gateway có thể đổi authority/path outbound theo route mapping đã cấu hình. Điều này **khác** việc tự ý đổi public request semantics hoặc tin `X-Forwarded-Host` giả. Nếu backend cần public host/scheme để tạo redirect/cookie, truyền qua một hợp đồng proxy **được xác thực**, không suy từ upstream `Host: orders.internal` rằng người dùng truy cập hostname nội bộ.

## 4. Response status và message semantics không thay theo version

H1:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

H2/H3 logic:

~~~text
:status: 201
location: /v1/orders/42
content-type: application/json
content-length: 9
DATA: {"id":42}
end of message
~~~

Status và representation vẫn là `201 Created` với relative `Location`. Reason phrase `Created` của H1 không có một trường tương ứng bắt buộc trên H2/H3. **Đừng nhầm việc không có reason phrase thành mất status semantics**.

### 4.1. Đừng tự chuyển status vì đổi H1→H2

| Inbound | Outbound nếu response hợp lệ và không có policy rewrite | Lưu ý |
|---|---|---|
| H1 `200 OK` | H2/H3 `:status: 200` | Không nhất thiết có body ngay |
| H1 `201 Created` | H2/H3 `:status: 201` | Giữ `Location` hợp lệ |
| H1 `301/307/308` | H2/H3 status tương ứng | Redirect là **request mới** khi client follow |
| H1 `304 Not Modified` | H2/H3 `:status: 304` | Không gửi response content thông thường |
| H1 `401 Unauthorized` | H2/H3 `:status: 401` | Bảo toàn `WWW-Authenticate` hợp lệ |
| H1 `429 Too Many Requests` | H2/H3 `:status: 429` | `Retry-After` không tự cho phép replay |
| H1 `502/503/504` | H2/H3 status tương ứng khi forward | Không tự chứng minh ai tạo lỗi |

Một intermediary **có thể** tạo status mới khi chính nó gặp lỗi, bị WAF chặn hoặc dùng cache đúng policy, nhưng đó là **quyết định xử lý request** — không phải điều tự động phải làm chỉ vì đổi version.

### 4.2. HEAD, 204, 304 và các trường hợp không có response body

- `HEAD` có response semantics tương ứng GET về metadata, nhưng **không gửi response content**.
- Response status `204 No Content` và `304 Not Modified` **không mang response content** như một 200 thông thường.
- Các response 1xx (interim), bao gồm `100 Continue`, cũng **không mang response content của final response**.

Một gateway không được tự lấy `Content-Length` metadata của một HEAD rồi đợi chừng đó body bytes; cũng không được thêm DATA content vào 204/304 để “khớp length”. H1 message framing và H2/H3 end-stream cần phản ánh **quy tắc semantics của method/status**.

### 4.3. Content negotiation và representation

~~~http
Accept: application/json
Accept-Encoding: gzip
Accept-Language: vi
~~~

Các field này giữ ý nghĩa khi đi H1→H2/H3. Nếu upstream chọn gzip/vi representation:

~~~http
Content-Type: application/json
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
~~~

thì gateway không được tự bỏ `Content-Encoding` hoặc `Vary` vì nó thấy H1 chunked. Chỉ khi thực sự transform representation mới xem xét cập nhật metadata tương ứng.

## 5. H1 hop-by-hop fields: không được copy vào H2/H3

Một request H1 có thể chứa:

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: keep-alive, X-Hop-Debug
Keep-Alive: timeout=5
X-Hop-Debug: internal-test
TE: trailers
Accept: application/json
Via: 1.1 edge-a

~~~

Các fields do `Connection` liệt kê có ý nghĩa **chỉ trên kết nối hiện tại**. Khi forward, intermediary phải xử lý và loại bỏ `Connection` cùng các connection-specific fields không được mang sang hop mới. HTTP/2/HTTP/3 **cấm** những field connection-specific kiểu H1 như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Upgrade` và `Transfer-Encoding`.

### 5.1. Xử lý token trong Connection

Ở ví dụ:

~~~http
Connection: keep-alive, X-Hop-Debug
~~~

`X-Hop-Debug` là một field **được nêu đích danh để không forward qua kết nối khác**, dù tên của nó không nằm trong danh sách nổi tiếng. Intermediary H1 cần parse các option tokens case-insensitively, xóa field được nêu và xóa chính `Connection` trước khi tạo message trên hop outbound.

Không chỉ xóa cố định `Keep-Alive` rồi giữ `X-Hop-Debug`. Cũng không được coi một giá trị `Connection: Authorization` do client gắn vào là mánh để hủy end-to-end authentication trong một boundary tin cậy; cấu hình ingress phải reject/sanitize những trường hợp đáng ngờ và bảo vệ auth semantics.

### 5.2. `TE: trailers` không phải `Transfer-Encoding: chunked`

HTTP/2 cho phép trường `TE` trong **request** với giá trị giới hạn `trailers` theo quy tắc protocol; H3 cũng có quy tắc tương ứng về TE/trailers. Điều này **không có nghĩa** H2/H3 cho phép:

~~~http
Transfer-Encoding: chunked
~~~

H1 chunked được giải mã ở chặng H1 và chuyển thành DATA/end-of-stream ở H2/H3. Khi đơn giản hóa proxy và không cần truyền tín hiệu TE, có thể lược bỏ `TE` phù hợp chính sách/hợp đồng; không giữ các hop-by-hop giá trị khác.

### 5.3. `Content-Encoding` không phải connection-specific field

~~~http
Content-Encoding: gzip
~~~

`gzip` mô tả cách representation được mã hóa, không phải H1 message framing. Một proxy đổi H1→H2 vẫn có thể giữ `Content-Encoding: gzip` và body gzip **nguyên byte**, đồng thời bỏ `Transfer-Encoding: chunked` vì nó thuộc H1 hop. Nếu proxy thật sự giải nén/đổi representation, phải cập nhật `Content-Encoding`, `Content-Length`, validators/cache metadata nếu liên quan.

### 5.4. `Via` và `Forwarded` không giống Connection

`Via` cho biết forwarding intermediaries/received protocols, `Forwarded` khai một số thông tin trước proxy như `for`/`proto`/`host`. Chúng có ý nghĩa nhiều chặng theo quy tắc và chính sách, **không bị loại tự động như `Connection`** chỉ vì đổi version. Nhưng các giá trị đã có trong request vẫn có thể **do client giả mạo**; chúng không tự là chứng cứ xác thực client/proxy identity.

### 5.5. Yêu cầu lowercase ở H2/H3

H1 names không phân biệt hoa–thường:

~~~http
Content-Type: application/json
X-Request-ID: req-42
~~~

Outbound H2/H3 field names phải lowercase:

~~~text
content-type: application/json
x-request-id: req-42
~~~

Đổi tên field sang lowercase **không đồng nghĩa đổi ngữ nghĩa giá trị**. Không tự lowercase token case-sensitive trong credentials hoặc content metadata; ví dụ Bearer token là dữ liệu nhạy cảm cần giữ và xác thực đúng.

## 6. Framing H1: Content-Length, chunked và connection close

Một intermediary phải xác định **đâu là phần content thực** và **đâu là bytes chỉ dùng để đóng khung message trên một hop** trước khi chuyển sang H2/H3.

### 6.1. H1 với Content-Length

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

`Content-Length: 5` mô tả độ dài content hợp lệ trong ví dụ này. Gateway có thể nhận content theo nhiều lần đọc từ socket; **biết trước tổng độ dài không bắt buộc nó buffer hết 5 byte trước khi chuyển**. Khi outbound H2/H3, nó có thể giữ `content-length: 5` nếu số byte DATA content thực sự là 5 và các điều kiện semantics thỏa mãn.

### 6.2. H1 với Transfer-Encoding: chunked

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

2
he
3
llo
0

~~~

Transcript ở trên hiển thị các dòng bằng Markdown; **wire H1 thực tế cần CRLF đúng cú pháp**. Các chunk sizes `2`, `3` và `0` là **transfer coding/framing**, không thuộc content. Sau khi dechunk, body content đúng là 5 byte:

~~~text
hello
~~~

### 6.3. Chuyển H1 chunked sang H2

~~~mermaid
flowchart LR
    H1["H1 inbound: 2 CRLF he; 3 CRLF llo; 0"] --> D["Dechunk + validate"]
    D --> C["Content bytes: hello"]
    C --> H2["H2 outbound: HEADERS + DATA hello + END_STREAM"]
~~~

H2 outbound representation logic:

~~~text
:status: 200
content-type: text/plain

DATA frame(s): hello
END_STREAM
~~~

**Không đưa các bytes `2\r\n`, `3\r\n` hay `0\r\n` vào H2 DATA.** Nếu gateway gửi nguyên H1 chunk text làm H2 content, client sẽ nhận dữ liệu sai. Ngược lại, gateway không cần giữ nguyên ranh giới chunk khi phát DATA frames.

### 6.4. Chuyển H2/H3 về H1: phải tạo framing mới

Giả sử gateway nhận H2 response với content được gửi thành nhiều DATA frames nhưng **không có Content-Length đã biết trước**. Khi phát H1 response cho một connection HTTP/1.1 còn duy trì, gateway có thể dùng chunked framing hợp lệ khi được phép:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Nếu tổng độ dài đã biết và hợp lệ, có thể sử dụng `Content-Length`. Trong những tình huống phù hợp H1 có thể dùng **connection-close delimitation** cho response, nhưng không nên chọn bừa nếu cần giữ persistent connection hoặc có status/method special cases. H2/H3 stream end **không tự trở thành** `Connection: close` trên H1.

### 6.5. Content-Length khi có H2/H3 DATA

H2/H3 vẫn có thể mang trường `content-length`. Nếu có, nó phải nhất quán với content được truyền theo quy tắc protocol. Receiver kiểm tra length khi message hoàn tất; thiếu bytes hoặc thừa bytes có thể là malformed response/request và bị coi là lỗi.

**DATA frame count ≠ Content-Length.** Một content 1 MiB có thể được chia thành nhiều frames. Một DATA frame còn có framing overhead không thuộc content.

### 6.6. Quy tắc tránh CL/TE desynchronization

~~~http
POST /import HTTP/1.1
Host: api.example
Content-Length: 100
Transfer-Encoding: chunked

~~~

Sender H1 không được tạo request vừa khai `Content-Length` vừa khai `Transfer-Encoding`. Nếu CDN chọn Content-Length còn gateway chọn chunked, chúng có thể bất đồng nơi kết thúc request, mở đường cho **HTTP request smuggling**.

Một intermediary phải dùng **HTTP-compliant parser**, xử lý các message mơ hồ theo quy tắc và policy bảo mật, không tạo một H2 request được diễn giải khác với H1 request mà client thực sự gửi. Không coi việc xóa một field rồi forward **những bytes chưa được kiểm tra** là đủ.

### 6.7. Content-Encoding và Content-Length khi transform

Nếu proxy chỉ **dechunk**, `Content-Encoding: gzip` và compressed content bytes có thể giữ nguyên. Nếu nó **decompress gzip**, content bytes đổi, nên cần cập nhật `Content-Encoding`, độ dài (nếu có), validators, byte ranges và cache metadata khi phù hợp. **Transfer decoding khác representation decoding.**

## 7. Trailers và kết thúc message qua H1/H2/H3

**Trailers** là HTTP fields xuất hiện **sau content** trong các điều kiện protocol cho phép. Chúng không phải request headers thông thường xuất hiện trước body.

### 7.1. Trailers trong H1 chunked

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Digest

5
hello
0
Digest: sha-256=EXAMPLE_VALUE

~~~

Đây là minh họa syntax; `EXAMPLE_VALUE` **không phải một checksum được tính thực cho hello**. Tên trường `Digest` trong ví dụ thuộc loại metadata hỗ trợ thông điệp; trong triển khai hiện đại, cần tuân thủ các định nghĩa field và chuẩn integrity tương ứng, không dùng chuỗi ví dụ như chứng cứ xác minh.

Với H1 chunked, final zero-size chunk có thể đi kèm trailer section. Header `Trailer` có vai trò báo trước một số tên field trong những điều kiện cho phép, nhưng việc một trailer hợp lệ có được recipient xử lý hay không còn tùy protocol/client implementation và hợp đồng ứng dụng.

### 7.2. H2/H3 trailing field sections

Trong H2/H3, trailers được truyền bằng một **trailing field block/section** theo framing của protocol sau content, không phải bytes H1 `0\r\n...`. Mô tả logic:

~~~text
H2 response:
  :status: 200
  content-type: text/plain
  DATA: hello
  trailing field block:
    digest: sha-256=EXAMPLE_VALUE
  END_STREAM
~~~

Gateway phải bảo toàn **ngữ nghĩa trailers cần thiết** hoặc có policy/contract rõ nếu không hỗ trợ, vì một ứng dụng có thể cần thông tin trạng thái cuối hoặc integrity marker sau streaming content.

### 7.3. gRPC cần trailers đúng

gRPC qua H2 thường dùng trailing metadata như `grpc-status`:

~~~text
H2 response (logic):
  :status: 200
  content-type: application/grpc
  DATA: framed gRPC message
  trailing fields:
    grpc-status: 0
~~~

Một gateway chuyển H2 gRPC sang H1 **không thể chỉ xóa trailers rồi cho là đã chuyển protocol thành công**. Nếu sản phẩm không hỗ trợ một chế độ gRPC-over-H1 tương thích, phải cấu hình routing/transport phù hợp hoặc dùng một gateway application-level có contract dịch giao thức. Không coi HTTP `200` là RPC success nếu mất `grpc-status`.

### 7.4. Không đưa pseudo-headers vào trailing fields

Pseudo-headers như `:status`, `:method`, `:authority` có vai trò trong initial headers; không được tự xuất hiện trong trailing fields. Một H1→H2 gateway cần phân biệt **initial field section** và **trailing section**, không ghép tất cả thành một dictionary rồi phát lại bất kỳ lúc nào.

### 7.5. Giới hạn kích thước trailers

Trailers cũng tiêu thụ bytes, parser state và có thể bị bỏ qua bởi một số intermediaries/clients. Không dùng trailers để vượt hạn mức header fields hoặc tuồn credential không được validation. Thiết kế phải cân nhắc max field section size và response integrity khi mất phần cuối.

### 7.6. End-of-stream không đồng nghĩa connection close

~~~text
H2 stream 1: HEADERS → DATA → END_STREAM
H2 stream 3: HEADERS → DATA → vẫn còn hoạt động
H2 connection: vẫn tồn tại
~~~

Kết thúc một H2/H3 stream **không bắt buộc đóng connection**, cũng không đồng nghĩa socket H1 downstream phải đóng. Ngược lại, H1 connection close có thể có vai trò đóng khung một response nhất định. Một gateway cần biết **đối tượng nào kết thúc: message, stream hay transport connection**.

## 8. Phản hồi tạm thời 1xx: 100 Continue, 103 Early Hints và 101

### 8.1. Một exchange có thể có interim response trước final response

Ví dụ H1 upload:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Length: 52428800
Expect: 100-continue

~~~

Server hoặc intermediary phù hợp có thể gửi:

~~~http
HTTP/1.1 100 Continue

~~~

Sau đó, khi nhận/xử lý body, một **final response** khác có thể đến:

~~~http
HTTP/1.1 201 Created
Location: /uploads/file-42
Content-Length: 0

~~~

`100 Continue` **không phải** “upload đã thành công”; nó là thông tin tạm trong HTTP. Gateway không được nhầm nó với final `201` hoặc biến body upload thành response body.

### 8.2. H2/H3 cũng có cách biểu diễn 1xx

Interim status (khi được phép) được biểu diễn bằng field section mang `:status` tương ứng, không phải text `HTTP/2 100 Continue` trên wire. Khi translation, phải phân biệt **initial interim headers**, final headers, content và trailers đúng thứ tự/semantics.

### 8.3. 103 Early Hints không thay final response

Một origin có thể gửi `103 Early Hints` với `Link` giúp client khởi động một số hoạt động trước khi final status đến:

~~~http
HTTP/1.1 103 Early Hints
Link: </styles/app.css>; rel=preload; as=style

~~~

Sau đó vẫn có final response. Nếu một intermediary không hỗ trợ forward 103, cách nó xử lý phải theo quy tắc/capability của implementation; không tự đổi 103 thành 200 hoặc tự kết luận response đã hoàn tất.

### 8.4. 101 Switching Protocols là cơ chế đặc biệt của H1

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket

~~~

`101` liên quan việc **đổi protocol trên kết nối H1** theo quy tắc Upgrade. H2/H3 không sử dụng `Connection: Upgrade` và không đơn thuần gửi `:status: 101` để tái tạo H1 WebSocket handshake. Việc chuyển WebSocket H1 sang H2/H3 cần cơ chế **extended CONNECT** khi hỗ trợ (xem phần 9).

### 8.5. 1xx không giải quyết body policy

Proxy có thể chọn buffering request hoặc quét body đầy đủ trước khi forward. `Expect: 100-continue` có thể giúp tránh gửi không cần thiết trong một số trường hợp, nhưng client cũng có thể gửi body theo thời gian chờ/implementation. Gateway vẫn cần body limits, timeout, parser validation và backpressure; không coi 100 là bảo đảm bảo mật.

## 9. CONNECT, tunnel, WebSocket và những thứ không thể “dechunk rồi dịch”

### 9.1. H1 CONNECT tạo tunnel

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Forward proxy có thể cho phép tunnel và gửi successful CONNECT response theo protocol, sau đó chuyển tiếp bytes theo tunnel. TLS/HTTP messages bên trong tunnel **không tự được proxy xem là HTTP message để thêm Via hay chuyển H1→H2/H3** nếu nó không giải mã/kết thúc lớp bên trong theo quyền hợp lệ.

Một `200` báo CONNECT thành công **không phải** `200 OK` của API `GET /orders` sau đó.

### 9.2. CONNECT trong H2/H3

H2/H3 sử dụng semantics CONNECT với pseudo-header requirements đặc biệt:

~~~text
Standard CONNECT request (logic, H2/H3):
  :method: CONNECT
  :authority: api.example:443
~~~

Đối với standard CONNECT, các pseudo-headers `:scheme` và `:path` **không được tự thêm như một GET thông thường**. Sau khi thiết lập tunnel, dữ liệu tunnel chảy trong stream phù hợp. Một gateway phải hỗ trợ **stream/tunnel lifecycle** thay vì cố parse từng byte tunnel như một HTTP request mới của hop hiện tại.

### 9.3. WebSocket H1 Upgrade

~~~http
GET /chat HTTP/1.1
Host: chat.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Khi được chấp nhận, H1 response có thể là:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

Sau `101`, WebSocket messages/frames là một protocol khác, không phải response H1 body mang Content-Length hoặc chunked như thông thường.

### 9.4. WebSocket trên H2/H3 dùng extended CONNECT khi hỗ trợ

HTTP/2 theo RFC 8441 và HTTP/3 theo RFC 9220 có cơ chế extended CONNECT với pseudo-header `:protocol: websocket` theo quy tắc tương ứng. Một request conceptually có thể gồm:

~~~text
:method: CONNECT
:protocol: websocket
:scheme: https
:authority: chat.example
:path: /chat
~~~

Khả năng sử dụng phụ thuộc **feature negotiation/settings và implementation**. Không copy H1 `Connection: Upgrade` hay H1 `101 Switching Protocols` thẳng sang H2/H3 như thể chỉ cần lowercase field names.

### 9.5. WebSocket successful response trong extended CONNECT

H2/H3 extended CONNECT WebSocket thiết lập tunnel/stream bằng **successful response phù hợp cơ chế**, không dùng H1 `101` làm final status như trên. Gateway H1↔H2/H3 phải thực hiện một **protocol-aware mapping** giữa H1 upgrade handshake và extended CONNECT behavior, kể cả authentication, path, subprotocol negotiation, stream errors và connection termination.

### 9.6. TLS passthrough khác HTTP translation

~~~text
Browser == TLS-encrypted HTTP ==> L4 load balancer ==> TLS endpoint
~~~

Một L4 passthrough device không đọc HTTP fields bên trong TLS, nên không tự đổi H3/H2/H1 message format. Muốn translation, cần HTTP-aware intermediary có khả năng **kết thúc/đọc protocol inbound** và tạo connection outbound theo policy, không đơn thuần chuyển bytes mã hóa.

## 10. Multiplexing, flow control, backpressure và buffer theo từng phiên bản

### 10.1. HTTP/1.1 không có H2-style multiplexing

H1 persistent connection có thể dùng lại cho nhiều request/response theo thời gian. H1 có **pipelining** với quy tắc trả response theo thứ tự, nhưng không có các independent bidirectional streams được multiplex như H2/H3; pipelining không phải lựa chọn concurrency chủ đạo của phần lớn HTTP clients hiện đại.

### 10.2. H2 nhiều streams trên một TCP connection

~~~text
H2 connection gateway → origin
    ├─ stream 1: GET /orders
    ├─ stream 3: POST /items
    ├─ stream 5: GET /events (SSE, còn mở)
    └─ stream 7: gRPC unary
~~~

Một connection có thể chở nhiều streams, nhưng:

- Có `SETTINGS_MAX_CONCURRENT_STREAMS` và HTTP/2 flow-control windows.
- Application vẫn có concurrency/worker/DB pool limits riêng.
- Stream reset không nhất thiết đóng toàn connection.
- Một TCP connection failure có thể ảnh hưởng nhiều H2 streams cùng lúc.

### 10.3. H3 dùng QUIC streams

H3 dùng QUIC streams/flow control. So với HTTP/2 chạy trên TCP, QUIC cho phép nhiều streams có cơ chế khôi phục mất gói độc lập ở transport, tránh một số dạng **TCP head-of-line blocking** giữa streams. Điều này **không hứa latency bằng 0**, không loại bỏ queue/congestion và không biến một stream bị application buffer thành realtime.

### 10.4. H2→H1 gateway phải điều tiết concurrency

Giả sử gateway nhận **100 H2 streams đồng thời** nhưng có **10 H1 upstream connections** với model một in-flight request phổ biến trên mỗi connection:

~~~text
Inbound: 100 H2 streams
           ↓
Gateway: bounded queue + scheduler
           ↓
Outbound: 10 H1 connections
           ↓
Origin: limited workers
~~~

Không thể “nhét 100 streams” vào một H1 connection như thể nó là H2. Gateway có thể dùng nhiều H1 connections, queue/backpressure hoặc reject theo policy. Nếu queue không giới hạn, memory và deadline failures tăng.

### 10.5. H1→H2 gateway phải điều tiết outbound stream slots

Một gateway có hàng trăm H1 client connections nhưng chỉ một vài H2 upstream connections. Cần xét maximum concurrent streams, connection pool, stream admission, resets, GOAWAY và queue wait. **Connection count ≠ stream count ≠ requests/s**.

### 10.6. Streaming vẫn có buffer

~~~mermaid
sequenceDiagram
    participant O as Origin H1
    participant G as Gateway H2
    participant E as Edge H3
    participant C as Client
    O-->>G: Body chunk A
    G-->>E: DATA A
    E-->>C: DATA A
    O-->>G: Body chunk B
    G-->>E: DATA B
    E-->>C: DATA B
~~~

Đây là **streaming end-to-end** ở mức ý tưởng. Thực tế mỗi hop có buffer để điều tiết tốc độ. Nếu gateway nhận nhanh hơn edge/client đọc, phải áp **backpressure**, không tích lũy vô hạn RAM/disk. Nếu gateway đệm toàn response trước khi gửi H2, client thấy event bị dồn một lần dù inbound H1 dùng chunked đúng.

### 10.7. SSE, gRPC và các timeout khác nhau

- SSE `text/event-stream` cần response events/heartbeats được flush qua các hop, không bị buffer toàn body.
- gRPC streaming cần H2 framing, DATA và trailing metadata `grpc-status`; không phải mọi H1 reverse proxy đều hỗ trợ gRPC translation tương thích.
- WebSocket cần tunnel/upgrade semantics như phần 9.
- Idle timeout có thể bị heartbeat reset nếu heartbeat **thật sự đến hop theo policy**; absolute deadline vẫn có thể hết dù stream đang hoạt động.

### 10.8. Message boundary không phải frame boundary

Một HTTP message body có thể được chia thành H1 chunks, H2 DATA frames hoặc H3 DATA frames với kích thước khác nhau. **Không dùng số lượng chunk/frame để đo số messages nghiệp vụ**. Application protocols như SSE/gRPC còn có framing riêng của chúng trong content stream.

## 11. TLS, ALPN, HTTP/3 discovery và connection coalescing

### 11.1. TLS/ALPN cho H1 và H2

Một HTTPS server trên TCP/TLS có thể hỗ trợ ALPN identifiers như `http/1.1` và `h2`. Client và server thương lượng **trên chính kết nối đó** khi dùng TLS/ALPN. Ví dụ:

~~~text
Client → CDN (TLS over TCP)
  Client ALPN offers: h2, http/1.1
  CDN ALPN selects: h2

CDN → Gateway (TLS over TCP)
  CDN ALPN offers: h2, http/1.1
  Gateway ALPN selects: http/1.1
~~~

Đó là hai kết nối độc lập; kết quả thương lượng ở chặng thứ nhất **không ép** chặng sau dùng cùng phiên bản. HTTP/2 cũng có cơ chế h2c cho cleartext trong bối cảnh phù hợp, nhưng không mặc định mọi dịch vụ đều cho phép H2 không TLS.

### 11.2. HTTP/3 dùng QUIC

HTTP/3 không phải H2 được gửi vào TCP port khác. Nó vận hành trên QUIC với TLS tích hợp và HTTP/3 framing/field encoding riêng. Việc client biết một origin hỗ trợ H3 có thể thông qua những cơ chế discovery như:

- `Alt-Svc` do server quảng bá alternative service.
- DNS HTTPS records/service binding khi client và hệ thống hỗ trợ.
- Thông tin đã có từ những lần kết nối/khám phá trước theo policy.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Content-Length: 5

hello
~~~

`Alt-Svc` **không tự chuyển response H1 hiện tại thành H3**; nó quảng bá alternative service cho các request/kết nối phù hợp sau đó, tùy client support và xác thực endpoint. Ví dụ `ma` là giá trị quảng bá tối đa thời gian sử dụng alternative service theo cơ chế tương ứng, không phải idle timeout của HTTP request.

### 11.3. Downgrade/fallback không có nghĩa bỏ bảo mật

Client không thiết lập được H3 có thể fallback sang H2/H1 qua HTTPS theo policy. Nhưng “fallback” không phải lý do tắt TLS certificate validation hay đổi `https` thành `http` không có hợp đồng rõ. Với backend internal, gateway dùng H1 over TLS hoặc cleartext phải là **quyết định kiến trúc và security policy** — không suy an toàn chỉ vì client-facing hop là HTTPS.

### 11.4. SNI, Host và :authority

Một HTTP connection có thể phục vụ nhiều origins khi đáp ứng điều kiện protocol, certificate và server authority. Cần phân biệt:

| Dữ liệu | Nó mô tả gì? |
|---|---|
| TLS SNI | Tên server mà client đưa vào TLS handshake trong trường hợp có SNI |
| Certificate SAN | Những tên/identity được certificate bao phủ, cần validate |
| H1 `Host` | Target authority được nêu trong HTTP request trên hop H1 |
| H2/H3 `:authority` | Target authority trong request trên hop H2/H3 |
| `Forwarded: host=...` | Prior/public host do intermediary khai báo, cần trusted boundary |
| `Alt-Svc` | Khả năng alternative service được quảng bá theo cơ chế riêng |

Các giá trị có thể liên quan nhưng **không tương đương**. Một host mismatch có thể dẫn tới `400`/`421`/routing error theo bối cảnh, không phải chỉ “phiên bản HTTP không tương thích”.

### 11.5. Connection coalescing và 421

HTTP/2 connection coalescing có thể cho phép dùng một connection cho nhiều origins **khi thỏa điều kiện**, nhưng server vẫn có thể từ chối target origin không thể phục vụ trên connection đó, ví dụ bằng `421 Misdirected Request`. Một gateway chuyển `:authority` sai hoặc chọn SNI/connection pool sai có thể làm lỗi chỉ xuất hiện với một số hosts.

### 11.6. 0-RTT và side effects không phải chuyện “đổi H3 là được”

QUIC/TLS có thể hỗ trợ early data (0-RTT) trong điều kiện phù hợp. Early data có rủi ro replay riêng; không tự cho phép thực thi mọi POST có side effects chỉ vì H3 nhanh hơn. HTTP có status `425 Too Early` hỗ trợ những tình huống từ chối early data. Gateway cần hiểu handshake/early-data policy, idempotency và authentication trên đúng hop.

## 12. Via, Forwarded và dấu vết version chuyển tiếp

### 12.1. Via nêu **received protocol**, không phải outbound protocol

~~~text
Client --H3--> Edge --H2--> Gateway --H1--> Origin
~~~

Request tại origin có thể mang:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Via: 3 edge-a, 2 gateway-b

~~~

Trong mô hình trên:

- `3 edge-a`: edge khai **đã nhận HTTP/3**.
- `2 gateway-b`: gateway khai **đã nhận HTTP/2**.
- Origin nhận request qua H1, được biết từ **kết nối gateway→origin** — không phải từ phần tử `2 gateway-b`.

**Không đọc entry cuối Via như protocol outbound mà gateway gửi.** Khi response đi chiều ngược, mỗi intermediary append entry theo response protocol inbound, nên `Via` của response có thể khác thứ tự và giá trị với request Via.

### 12.2. Received-by và pseudonym

~~~http
Via: 3 cdn-edge, 2 api-gw
~~~

`cdn-edge` và `api-gw` có thể là pseudonym giảm lộ topology nội bộ. **Pseudonym không phải authenticated peer identity**: một client cũng có thể tự gửi field `Via`. Muốn điều tra chính xác version từng hop, đối chiếu ALPN/QUIC/connection logs của proxy đã xác thực.

### 12.3. Forwarded proto khác HTTP version

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

`proto=https` mô tả scheme theo lời khai proxy, **không có nghĩa HTTP/2 hoặc HTTP/3**. HTTPS có thể đi cùng H1/H2/H3. `Forwarded` cũng không chứng minh client IP đã được xác thực nếu ingress không strip/normalize input từ client không tin cậy.

### 12.4. Trace context khác Via

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Request-ID: req-demo-42
~~~

`traceparent` giúp liên kết distributed trace spans; `X-Request-ID` có thể giúp correlation theo convention hệ thống. Chúng không nêu received HTTP version như Via, cũng không phải credentials. Khi debug translation, log thêm:

~~~text
hop=api-gateway
inbound_http_version=2
outbound_http_version=1.1
inbound_authority=api.example
upstream_authority=orders.internal:8443
route=orders-v1
request_id=req-demo-42
~~~

Các trường log ở trên **chỉ là minh họa**, không phải định dạng bắt buộc của một proxy. Không ghi token/PII vào logs chỉ để có dấu vết chuyển đổi.

### 12.5. Không đồng nhất số lượng Via entries với số connections

Một L4 passthrough/tunnel có thể chuyển bytes mà không đọc inner HTTP để append Via. Một intermediary có thể mở thêm/retry upstream connections, trong khi Via chỉ ghi một forwarding application theo cách nó hoạt động. **Một request không có Via không chứng minh không có proxy**; có Via không chứng minh mọi hop đều đáng tin.

## 13. Cache, redirect, authentication và representation khi đổi protocol

### 13.1. Cache semantics không phụ thuộc H1/H2/H3

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip

~~~

Khi CDN nhận/gửi request/response ở các versions khác nhau, HTTP caching rules vẫn dựa trên **cache key, target URI, method, freshness, Vary, validators, authorization và sharing restrictions**. Đừng dùng “H2 response” và “H3 response” như hai cache buckets tách biệt bất kể semantics, trừ khi hệ thống có policy đúng lý do.

### 13.2. Cache hit làm một số hops không xuất hiện

~~~text
Client --H3--> CDN: fresh cache hit → Client nhận 200

Client --H3--> CDN: cache miss
     CDN --H2--> Gateway --H1--> Origin
~~~

Ở cache hit, gateway/origin **không nhận request hiện tại**. Vì thế một client nhận 200 không chứng minh H3→H2→H1 translation đã diễn ra cho lần gọi đó. Khi test conversion, phải phân biệt cache hit/miss hoặc dùng endpoint/test policy làm đường upstream thực sự hoạt động.

### 13.3. 304 và ETag khi validation

~~~http
GET /docs HTTP/1.1
Host: docs.example
If-None-Match: "v42"

~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "v42"

~~~

`304` không mang response content như 200. Intermediary có thể dùng metadata của 304 để cập nhật cached response theo quy tắc; không tự biến 304 thành một H2/H3 DATA body rỗng với nội dung “Not Modified” rồi thay semantics. Validators/ETags phải được giữ hoặc cập nhật nếu representation thực thay đổi.

### 13.4. Redirect là request mới

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders/42
Content-Length: 0

~~~

Khi client follow `Location`, nó tạo **request mới**; URL, DNS, TLS, ALPN, protocol version và route có thể khác request trước. Với `307`/`308`, client phải giữ method theo semantics khi thực hiện redirect; upload body còn phải replayable theo policy, và credentials không được tự gửi sang origin khác mà không xem xét security boundary.

### 13.5. Authorization không được mất do hop-by-hop cleanup

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

`Authorization` và `Cookie` không trở thành connection-specific chỉ vì outbound H2 lowercase field names. Nhưng việc **có forward credentials tới origin nào** còn phụ thuộc architecture/auth model và trust boundaries; gateway có thể kết thúc authentication rồi chuyển một principal assertion **được bảo vệ** theo hợp đồng, thay vì copy raw bearer token đến mọi service.

### 13.6. Proxy-Authorization khác Authorization

`Proxy-Authorization` có vai trò credentials để xác thực với proxy được chỉ định theo HTTP semantics; không được tự copy qua mỗi hop tới origin như thể là resource server credentials. Một proxy thực hiện `CONNECT`/forward proxy phải có quy tắc xử lý `407 Proxy Authentication Required` và `Proxy-Authenticate`, khác `401`/`WWW-Authenticate` của origin.

### 13.7. Cookies và HTTPS phía public

Backend kết nối H1 cleartext trong private network không tự có nghĩa browser đang gọi URL `http://...`. Nếu gateway tạo redirects/cookies theo **public scheme**, nó phải lấy public context từ trusted ingress contract. Một `Forwarded: proto=https` do client tự cung cấp không phải chứng cứ TLS; tạo `Secure` cookies và absolute `Location` cần hiểu đúng public origin, không chỉ nhìn scheme trên kết nối cuối.

### 13.8. Content transformations phải sửa metadata tương ứng

Proxy có thể giải nén, nén lại, rewrite HTML/JSON hoặc chuyển charset theo chính sách. Nếu byte representation đổi:

- `Content-Length` phải được tính lại hoặc bỏ khi không biết trước (tùy protocol/framing).
- `Content-Encoding` và `Content-Type` phải phản ánh content mới.
- Strong ETag/digest và byte-range semantics có thể không còn hợp lệ.
- `Vary` và cache freshness/revalidation phải còn đúng.
- Phải tránh rò rỉ response cá nhân khi dùng shared cache.

Nếu chỉ chuyển H1 chunked→H2 DATA **không làm đổi content**, thì không nên tự xóa ETag/`Vary` hoặc tính lại gzip representation chỉ vì framing đổi.

## 14. Security: những lỗi translation có thể biến thành tấn công

### 14.1. Request smuggling do mâu thuẫn message boundaries

Hai parser giải thích H1 `Content-Length` và `Transfer-Encoding` không thống nhất có thể cho phép một chuỗi bytes được hiểu là **một request ở proxy nhưng thành nhiều requests ở backend**. Khi H1→H2 hoặc H2→H1, nguy cơ không tự mất:

~~~text
Attacker → Edge H1 parser → Gateway H2 mapper → Origin H1 parser
                |                 |                 |
         boundary A          content DATA       boundary B?
~~~

Phòng vệ là **parse/validate theo RFC, loại message mơ hồ, xác định message length nhất quán, không nối raw bytes trái protocol**. Chỉ thêm `Content-Length`, tăng header limit hoặc bật buffer không phải bản vá tổng quát.

### 14.2. H2/H3 pseudo-header injection và Host confusion

Một H2/H3 request có `:authority` xác định target. Nếu gateway chuyển sang H1 bằng cách **copy thêm một Host field mâu thuẫn**, backend có thể chọn target khác:

~~~text
H2 :authority = api.example
Regular host = admin.internal
H1 generated Host = ?
~~~

Cần kiểm tra duplicate/conflicting authority theo protocol và policy, chọn target đã được xác minh và tạo **một HTTP/1.1 Host hợp lệ**, không chấp nhận arbitrary first/last field để né tenant routing.

### 14.3. Không copy H1 connection options

~~~http
Connection: keep-alive, X-Internal-Auth
X-Internal-Auth: trusted
~~~

`Connection` chỉ định fields có ý nghĩa trên hop hiện tại; nếu gateway copy `X-Internal-Auth` sang H2 hoặc origin khác như một credential, có thể làm sai security boundary. Ngược lại, attacker có thể dùng `Connection: Authorization` để tìm cách buộc proxy xóa auth trong một điểm kiểm soát; ingress cần validation và hợp đồng rõ cho auth propagation.

### 14.4. Trailer confusion và header injection

Một hệ thống có thể bảo vệ request auth từ initial headers nhưng không kiểm tra trailers, hoặc ngược lại. Không cho attacker đặt `Authorization`/routing fields không hợp lệ ở trailer rồi chờ backend ưu tiên giá trị ấy. Mọi trailer name/value phải theo semantics/phạm vi hợp lệ và parser giới hạn size.

### 14.5. HTTP header compression resource attacks

HPACK/QPACK giảm wire bytes nhưng có thể yêu cầu giải mã field sections lớn. Receiver cần max decoded header list/field section limits, field count/size và bounded memory. **Header compression không giống gzip `Content-Encoding`**; cả hai đều cần giới hạn khác nhau khi parsing hoặc decoding.

### 14.6. Decompression bombs qua representation

Một encoded body 4 KiB có thể bung thành lượng content rất lớn khi được giải nén. Gateway cần phân biệt **encoded byte limit, decoded byte limit, expansion ratio, parser depth, CPU và memory budgets**. H1↔H2 framing translation không tự kiểm soát được rủi ro này.

### 14.7. Không tự tạo “trusted protocol version” từ header

Client có thể gửi:

~~~http
X-Forwarded-Proto: https
X-Http-Version: 3
Via: 3 trusted-cdn
~~~

Không dùng chúng như bằng chứng request đã qua H3/QUIC, TLS hoặc CDN. Received HTTP version phải đến từ **HTTP parser và connection metadata** của hop thực sự; trusted proxy assertions cần peer authentication và strip/normalize policy.

### 14.8. HTTP errors và việc tiết lộ thông tin

Gateway khi translation thất bại có thể trả `400`/`421`/`502`/`503`/`504` tùy loại lỗi và policy. Response công khai nên có stable error schema và correlation ID an toàn, **không lộ internal hostname/port, mTLS secrets, stack trace hoặc token**. Status 5xx không phải lý do bỏ ngữ nghĩa cache/auth hoặc biến mọi lỗi thành `200 OK`.

## 15. Chẩn đoán translation: phải quan sát cả hai đầu của một gateway

### 15.1. Bốn câu hỏi trước khi sửa configuration

1. **Inbound protocol thật là gì?** H1/H2/H3 từ parser và connection metadata; TLS/ALPN nếu có.
2. **Outbound protocol thật là gì?** Không suy từ inbound hoặc từ `Via` cuối.
3. **Translation có thay target/content framing/metadata nào?** Kiểm tra method, authority, path, `Host`/pseudo-headers, content bytes và trailers.
4. **Lỗi ở pha nào?** Parser inbound, chọn route, connect/TLS upstream, stream admission, gửi request, nhận response headers/body, reset/timeout hay khi phát downstream?

Một status `502` không tự cho biết một H2 protocol error hay TLS certificate mismatch ở hop nào; một `421` có thể liên quan authority/coalescing, không phải ứng dụng backend chưa sẵn sàng.

### 15.2. Log được gắn với từng hop

~~~text
request_id=req-demo-42
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
hop=api-gateway
inbound_http_version=2
inbound_target_scheme=https
inbound_authority=api.example
inbound_path=/v1/orders/42
outbound_http_version=1.1
outbound_authority=orders.internal:8443
upstream_tls_verified=true
route=orders-v1
request_body_bytes_received=0
request_body_bytes_sent=0
upstream_status=200
downstream_status=200
response_source=origin
translation_error=none
~~~

Tất cả giá trị là **minh họa**. Các tên không đại diện một proxy cụ thể. Trong production, không dùng một field `upstream_tls_verified=true` từ HTTP header do client gửi; nó phải xuất phát từ telemetry xác thực của TLS connection trên hop.

### 15.3. Ma trận nhận diện lỗi

| Dấu hiệu | Vị trí cần kiểm tra | Không nên sửa vội |
|---|---|---|
| H1 request bị reject trước gateway | H1 parser, request-target, Host, CL/TE | H2 max streams |
| H2 field name có uppercase | Gateway H2 inbound validation | Body timeout |
| H2 `Connection: keep-alive` | Hop-by-hop cleanup, outbound generator | Ứng dụng JSON parser |
| H2 :authority sai | Route, Host conversion, TLS SNI | Tăng Content-Length |
| H2 421 | Connection coalescing/authority support | Mặc định backend quá tải |
| H1 chunk markers xuất hiện trong H2 DATA | Dechunk/encoding step | Client charset |
| Body length mismatch | Content-Length, framing, stream end | Chỉ retry GET |
| Response 200 rồi reset | Response streaming, upstream reset | “Đổi status thành 502” |
| H2 RST_STREAM trước response headers | Stream error hoặc gateway-local mapping | Mặc định HTTP 502 từ origin |
| H3 QUIC close | Transport/connection lifecycle | Gán HTTP 504 khi chưa có status |
| gRPC HTTP 200 nhưng RPC error | `grpc-status` trailers/stream | Chỉ xem HTTP status |
| SSE đến cùng một đợt | Buffer/flush/compression từng hop | `Cache-Control: no-cache` như công tắc streaming |
| H3 fallback H2 | Alt-Svc/QUIC reachability/capability | Tắt TLS verification |
| Upstream TLS mismatch | SNI, certificate SAN/trust, identity | Thay `Forwarded: proto=https` |

### 15.4. Test request và response riêng

~~~text
Browser H3 → CDN H2 → Gateway H1 → Origin
    request:                         ← kiểm tra method/path/body tại origin
    response:                        → kiểm tra status/headers/body tại client
~~~

Một test request conversion thành công không bảo đảm response conversion thành công. Một gateway có thể gửi POST đúng tới origin nhưng parse chunked response sai, bỏ gRPC trailers, hoặc cache header bị biến đổi khi trả xuống H3. Vì vậy test **hai chiều**, cả success/error responses và body/no-body cases.

### 15.5. Dùng curl cho quan sát, không cho kết luận toàn hệ thống

Các lệnh chỉ là **ví dụ tham khảo, không được thực thi trong bài**:

~~~bash
# Quan sát phiên bản được chọn trên client → public endpoint.
curl --http1.1 -v https://api.example/health
curl --http2 -v https://api.example/health

# Chỉ khi curl build và hạ tầng hỗ trợ H3/QUIC.
curl --http3 -v https://api.example/health

# Quan sát TLS/ALPN của một kết nối TCP/TLS (không trực tiếp kiểm tra H3).
openssl s_client -connect api.example:443 \
  -servername api.example -alpn h2,http/1.1

# Test response-stream behavior phía client; -N chỉ tắt curl stdout buffering.
curl -N https://api.example/events
~~~

`curl --http2` là yêu cầu từ client khi được hỗ trợ, **không kiểm soát protocol gateway→origin**. `curl -N` không tắt buffering ở CDN. `openssl s_client` qua TCP/TLS không cho biết H3 QUIC. Muốn chứng minh translation, cần telemetry **hai connection** từ phía intermediary.

### 15.6. Status lỗi và tính an toàn của retry

| Tín hiệu | Câu hỏi trọng yếu |
|---|---|
| `400 Bad Request` | Parser/target/field syntax inbound có hợp lệ? |
| `413 Content Too Large` | Byte limit theo encoded/decoded content ở hop nào? |
| `421 Misdirected Request` | Authority và connection coalescing/SNI có phù hợp? |
| `429 Too Many Requests` | Quota/rate limit key có đáng tin? |
| `431 Request Header Fields Too Large` | Header list/field section sau decoding quá lớn ở đâu? |
| `502 Bad Gateway` | Upstream HTTP response invalid hay sản phẩm map lỗi khác? |
| `503 Service Unavailable` | No healthy endpoints, overload hay origin chủ động 503? |
| `504 Gateway Timeout` | Gateway nào chờ upstream ở pha nào, response đã commit chưa? |
| Không có HTTP status | Client/transport error trước response hay stream reset? |

**Đừng tự retry POST** khi gateway trả 502/504 chỉ vì protocol translation thất bại; origin có thể đã thực thi request. Cần idempotency contract/transaction lookup và bounded retry budget.

## 16. Java 11: mô phỏng H1 request được chuẩn hóa thành H2 field block, không kết nối mạng

Ví dụ dưới đây **không parse raw HTTP/1.1 bytes** và **không tạo HTTP/2 frames**. Nó nhận một request H1 **đã parse bởi một thành phần đáng tin** dưới dạng method, target, scheme, header list và content bytes **đã dechunk**, rồi xuất một danh sách pseudo-headers/regular fields ở mức **logic**. Đây là mô hình để luyện quy tắc chuyển đổi, **không phải production reverse proxy**.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class HttpVersionTranslationDemo {
    static final class Field {
        final String name;
        final String value;

        Field(String name, String value) {
            this.name = name;
            this.value = value;
        }

        @Override
        public String toString() {
            return name + ": " + value;
        }
    }

    static final class ParsedH1Request {
        final String method;
        final String pathAndQuery;
        final String trustedInboundScheme;
        final List<Field> fields;
        final byte[] decodedContent;

        ParsedH1Request(String method, String pathAndQuery,
                        String trustedInboundScheme,
                        List<Field> fields, byte[] decodedContent) {
            this.method = method;
            this.pathAndQuery = pathAndQuery;
            this.trustedInboundScheme = trustedInboundScheme;
            this.fields = fields;
            this.decodedContent = decodedContent;
        }
    }

    static final class LogicalH2Request {
        final List<Field> fieldBlock;
        final byte[] content;

        LogicalH2Request(List<Field> fieldBlock, byte[] content) {
            this.fieldBlock = fieldBlock;
            this.content = content;
        }
    }

    static LogicalH2Request translateParsedH1ToH2(ParsedH1Request r) {
        // Demo chỉ hỗ trợ origin-form GET/POST, không CONNECT/OPTIONS *.
        if (!r.method.equals("GET") && !r.method.equals("POST")) {
            throw new IllegalArgumentException("Demo method unsupported");
        }
        if (!r.pathAndQuery.startsWith("/")) {
            throw new IllegalArgumentException("Not origin-form path");
        }
        if (!r.trustedInboundScheme.equals("https")
            && !r.trustedInboundScheme.equals("http")) {
            throw new IllegalArgumentException("Unknown inbound scheme");
        }

        String host = null;
        String transferCoding = null;
        String contentLength = null;
        Set<String> connectionOptions = new HashSet<>();

        for (Field f : r.fields) {
            String name = f.name.toLowerCase(Locale.ROOT);
            if (name.equals("host")) {
                if (host != null) {
                    throw new IllegalArgumentException("Duplicate Host");
                }
                host = f.value;
            } else if (name.equals("connection")) {
                for (String item : f.value.split(",")) {
                    connectionOptions.add(
                        item.trim().toLowerCase(Locale.ROOT));
                }
            } else if (name.equals("transfer-encoding")) {
                if (transferCoding != null) {
                    throw new IllegalArgumentException(
                        "Duplicate Transfer-Encoding (demo)");
                }
                transferCoding = f.value.trim();
            } else if (name.equals("content-length")) {
                if (contentLength != null) {
                    throw new IllegalArgumentException(
                        "Duplicate Content-Length (demo)");
                }
                contentLength = f.value.trim();
            }
        }

        if (host == null || !host.matches("[A-Za-z0-9.-]+(:[0-9]+)?")) {
            throw new IllegalArgumentException("Invalid demo Host");
        }
        if (transferCoding != null && contentLength != null) {
            throw new IllegalArgumentException("Ambiguous CL/TE framing");
        }
        if (transferCoding != null
            && !transferCoding.equalsIgnoreCase("chunked")) {
            throw new IllegalArgumentException(
                "Unsupported demo transfer coding");
        }
        if (contentLength != null) {
            long declared;
            try {
                declared = Long.parseLong(contentLength);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                    "Invalid demo Content-Length", e);
            }
            if (declared != r.decodedContent.length) {
                throw new IllegalArgumentException(
                    "Content-Length does not match content");
            }
        }

        // Demo reject Connection options that target key semantic fields.
        if (connectionOptions.contains("host")
            || connectionOptions.contains("authorization")
            || connectionOptions.contains("content-length")) {
            throw new IllegalArgumentException(
                "Unsafe Connection-nominated field (demo)");
        }

        List<Field> out = new ArrayList<>();
        out.add(new Field(":method", r.method));
        out.add(new Field(":scheme", r.trustedInboundScheme));
        out.add(new Field(":authority", host));
        out.add(new Field(":path", r.pathAndQuery));

        Set<String> forbiddenOnH2 = new HashSet<>(Arrays.asList(
            "host", "connection", "keep-alive", "proxy-connection",
            "upgrade", "transfer-encoding", "te", "trailer"
        ));

        for (Field f : r.fields) {
            String lower = f.name.toLowerCase(Locale.ROOT);
            if (forbiddenOnH2.contains(lower)
                || connectionOptions.contains(lower)) {
                continue;
            }
            // Content-Length chỉ được giữ nếu đã validate ở trên.
            out.add(new Field(lower, f.value));
        }

        // Raw H1 chunk markers không thuộc decodedContent!
        return new LogicalH2Request(
            out, Arrays.copyOf(r.decodedContent, r.decodedContent.length));
    }

    public static void main(String[] args) {
        byte[] content = "hello".getBytes(StandardCharsets.US_ASCII);

        List<Field> inboundFields = Arrays.asList(
            new Field("Host", "api.example"),
            new Field("Connection", "keep-alive, X-Hop-Debug"),
            new Field("Keep-Alive", "timeout=5"),
            new Field("X-Hop-Debug", "must-not-forward"),
            new Field("Transfer-Encoding", "chunked"),
            new Field("Content-Type", "text/plain"),
            new Field("Accept", "text/plain"),
            new Field("Via", "1.1 edge-a")
        );

        ParsedH1Request inbound = new ParsedH1Request(
            "POST", "/echo", "https", inboundFields, content);

        LogicalH2Request h2 = translateParsedH1ToH2(inbound);
        for (Field f : h2.fieldBlock) {
            System.out.println(f);
        }
        System.out.println("DATA bytes=" + h2.content.length);
        System.out.println(
            new String(h2.content, StandardCharsets.US_ASCII));

        // Dự kiến:
        // :method: POST
        // :scheme: https
        // :authority: api.example
        // :path: /echo
        // content-type: text/plain
        // accept: text/plain
        // via: 1.1 edge-a
        // DATA bytes=5
        // hello
    }
}
~~~

### 16.1. Code minh họa điều gì?

- **`:scheme` lấy từ trusted connection context**, không lấy `X-Forwarded-Proto` bất kỳ.
- **`:authority` lấy từ `Host` đã được validate** trong subset H1 origin-form của demo.
- `Connection` và `X-Hop-Debug` do nó nêu cùng `Keep-Alive`/`Transfer-Encoding` không xuất hiện ở H2 field block.
- H2 regular field names lowercase, nhưng `text/plain` và `Via` values không bị sửa tùy tiện.
- Content thực là `hello` (5 byte). H1 chunk sizes/CRLF đã được parser trước đó loại bỏ theo **giả định đầu vào**.
- Nếu request có cả CL và TE, code **reject**, không tự đoán framing.

### 16.2. Tại sao đây không phải một HTTP/2 implementation?

Chương trình không hỗ trợ:

1. Parsing raw H1 bytes, request-line grammar, folded invalid fields, duplicate-field nuances, transfer coding chains hoặc real chunk decoding.
2. Absolute-form/authority-form/asterisk-form, CONNECT, extended CONNECT, WebSocket, 1xx, trailers hoặc response conversion.
3. HPACK/QPACK, H2/H3 binary frames, pseudo-header validation đầy đủ, flow-control, cancellation, GOAWAY/QUIC.
4. HTTP client/networking, TLS/ALPN, peer identity, routing, caches, retries hoặc load balancing.
5. Full RFC-conformant hostname/IPv6 authority parsing; regex `Host` chỉ là **subset demo**.
6. Correct handling of arbitrary `Connection` options or all security/HTTP semantics in production; các tên nhạy cảm được reject để minh họa policy.
7. Body streaming: `byte[]` được nạp trước; production phải dùng bounded buffers và backpressure.

Không đưa code này vào public ingress thay cho mature HTTP library/proxy. **Điểm học** là tách *parser inbound*, *semantic representation* và *serializer outbound*.

### 16.3. H2→H1 và H3→H2 còn cần gì?

H2→H1 phải **tạo H1 start-line và Host**, chọn valid H1 framing (Content-Length, chunked, hoặc delimitation đúng), quản lý connection reuse và trailers. H3→H2 phải chuyển giữa **H3/QUIC stream framing + QPACK** và **H2/TCP frames + HPACK**, giữ pseudo-header semantics và message content. Cả hai cần xử lý H2/H3 stream reset, resource limits và errors, không chỉ field map.

### 16.4. Kiểm thử chương trình theo nội dung

| Input thay đổi | Kết quả mong đợi |
|---|---|
| H1 `Host: api.example` hợp lệ | H2 `:authority: api.example` |
| `Connection: X-Hop-Debug` | `x-hop-debug` bị loại |
| `Transfer-Encoding: chunked` | Không có `transfer-encoding` trong H2 block |
| `decodedContent = hello` | DATA content 5 byte `hello` |
| CL cùng TE | Bị reject trước conversion |
| CL không khớp bytes | Bị reject |
| Duplicate Host | Bị reject |
| Connection nêu `Authorization` | Bị reject theo policy demo |
| Inbound `Via` | Có thể giữ regular field `via`, không tự xác thực |

Mục đích là **kiểm chứng bất biến**, không đòi người học dựng một HTTP proxy từ đầu.

## 17. Bốn kịch bản end-to-end khi chuyển H1/H2/H3

### 17.1. Kịch bản A: H3 browser → H2 gateway → H1 backend

~~~text
Browser:
  GET https://api.example/v1/orders/42
  negotiated H3 with CDN

CDN:
  received H3
  outbound to gateway: H2
  :method GET
  :scheme https
  :authority api.example
  :path /v1/orders/42

Gateway:
  received H2
  route to orders.internal:8443
  outbound to origin: H1 over TLS
  GET /orders/42 HTTP/1.1
  Host: orders.internal:8443

Origin:
  received H1
  returns 200 JSON

Gateway:
  emits H2 :status 200 + DATA

CDN:
  emits H3 :status 200 + DATA
~~~

Ở đây:

- Public target và internal route khác nhau có chủ đích.
- H3 ở client không khiến backend cần hỗ trợ QUIC.
- H2 `:authority: api.example` inbound không có nghĩa H1 `Host` outbound luôn phải là `api.example`; gateway đã rewrite upstream target theo route.
- Response có thể giữ status/content semantics, dù H1 start-line và H2/H3 framing khác.

### 17.2. Kịch bản B: H1 chunked upload → H2 upstream

~~~http
POST /echo HTTP/1.1
Host: api.example
Content-Type: text/plain
Transfer-Encoding: chunked

2
he
3
llo
0

~~~

Gateway nhận và dechunk nội dung thành 5 byte ASCII `hello`. Trên outbound H2 (mức logic):

~~~text
:method: POST
:scheme: https
:authority: api.example
:path: /echo
content-type: text/plain

DATA: hello
END_STREAM
~~~

Nếu phía origin thấy chuỗi `2\r\nhe\r\n3\r\nllo...` như content, translation đã sai. Ngược lại, nếu gateway nhận raw H1 stream malformed, không được “cứ phát H2 DATA theo những bytes đọc được” rồi để origin quyết định ranh giới message khác.

### 17.3. Kịch bản C: H2 gRPC stream, một gateway upstream chỉ hỗ trợ H1

Một client gửi gRPC server-streaming qua H2 và mong nhiều gRPC messages, cùng `grpc-status` ở trailers. Gateway được cấu hình upstream H1 nhưng **không có cơ chế gRPC-compatible translation**.

**Điểm sai** là lựa chọn protocol/path không hỗ trợ gRPC contract, không đơn thuần là thiếu `Content-Length`. Phương án đúng có thể gồm:

1. Giữ H2 trên hop bắt buộc của gRPC.
2. Dùng gateway gRPC-aware được thiết kế để chuyển sang một API application-level khác (chẳng hạn gRPC-JSON transcoding có schema và semantics rõ).
3. Nếu dùng một protocol streaming khác, thiết kế contract message framing/trailers/status mapping rõ, không cố đưa raw gRPC H2 bytes thành H1 JSON.

Một 5xx do gateway hoặc một RPC error do client nhận có thể là **triệu chứng**; muốn khắc phục phải kiểm tra khả năng hỗ trợ protocol của toàn đường đi.

### 17.4. Kịch bản D: Edge H3 trả cache hit

Client gửi:

~~~text
GET https://docs.example/guide
HTTP/3 tới CDN
~~~

CDN có representation cacheable còn fresh, nên trả response ngay trên H3 mà **không mở H2 connection tới gateway**. Nếu thử “backend H2/H1 hỗ trợ không?” chỉ bằng cache hit này, kết quả không có giá trị kiểm chứng translation.

Một test thực nên dùng một route/điều kiện đảm bảo đi upstream theo policy, đồng thời không vi phạm HTTP caching semantics hoặc dữ liệu riêng tư. Cache bypass cần hiểu sản phẩm và authorization, không lạm dụng random headers gây sai cache key.

### 17.5. Kịch bản E: H2 downstream đã commit 200 rồi origin H1 đóng sớm

Origin H1 trả:

~~~http
HTTP/1.1 200 OK
Content-Length: 100

hello
~~~

Giả sử origin đóng connection sau 5 byte content. Nếu gateway **chưa phát response headers downstream**, nó có cơ hội tạo local error phù hợp (thường một gateway có thể dùng 502). Nhưng nếu gateway đã gửi H2 `:status: 200` và một DATA frame tới client, **không được gửi final `:status: 502` mới trên cùng stream như cách “thay” status**. Nó phải báo incomplete/reset theo H2/implementation, và client cần phát hiện body không đầy đủ.

### 17.6. Kịch bản F: Gateway nhận H1 request nhưng public URL bị spoof

Client gửi:

~~~http
GET /admin HTTP/1.1
Host: api.example
X-Forwarded-Host: admin.internal
X-Forwarded-Proto: https
Via: 3 trusted-edge

~~~

Nếu gateway tạo H2 `:authority: admin.internal` từ **X-Forwarded-Host do client tự cung cấp**, nó có thể định tuyến sai. Authority phải đến từ parsed target/Host và trusted route context; chỉ sử dụng forwarded metadata khi **proxy peer đã xác thực** và boundary policy cho phép. `Via` giả cũng không chứng minh request đã đi qua edge.

## 18. Ma trận kiểm thử chuyển phiên bản và debug

### 18.1. Test matrix

| Trường hợp | Điều cần bảo toàn | Lỗi cần phát hiện |
|---|---|---|
| H1 GET origin-form → H2 | Method, path/query, authority | Mất query hoặc Host sai |
| H1 absolute-form → H2 | URI scheme/authority từ absolute target đúng quy tắc | Tin Host mâu thuẫn |
| H1 OPTIONS * → H2 | `:path: *` | Tự đổi thành `/` |
| H1 CONNECT → H2 | Special CONNECT pseudo-headers, tunnel lifecycle | Thêm `:scheme`/`:path` kiểu GET |
| H1 WebSocket 101 → H2 | Extended CONNECT khi support | Copy H1 `101`/`Connection: Upgrade` |
| H1 chunked → H2 DATA | Content bytes nguyên vẹn | Chunk size markers lẫn vào content |
| H2 DATA → H1 chunked | Tạo H1 framing hợp lệ | Copy H2 frames như H1 bytes |
| H1 CL 5 / body `hello` → H2 | Content length nhất quán | Đổi thành 4 hoặc 6 byte |
| H1 CL/TE mâu thuẫn | Reject/normalize theo HTTP security rules | Request smuggling |
| H1 `Connection: X-Hop` | Loại field được nêu và Connection | Giữ field nội bộ sang H2 |
| H1 `Content-Encoding: gzip` | Representation coding/bytes khi không transform | Bỏ gzip vì tưởng chunked |
| H1 mixed-case headers → H2 | Lowercase names, giữ values | Lowercase bearer token |
| H1 chunked trailers → H2 | Trailing fields/semantics khi được hỗ trợ | Ghép trailer thành body |
| H2 gRPC → H1 | Contract RPC/streaming/trailers nếu translation được thiết kế | Mất `grpc-status` |
| H1 100 Continue → H2 | Interim vs final response semantics | Gọi 100 là success cuối |
| H1 103 Early Hints → H2 | Interim metadata theo policy support | Tự biến 103 thành 200 |
| H1 HEAD/204/304 → H2 | Không có response body | Tạo DATA sai để “khớp length” |
| H2 :authority khác regular Host | Validate authority/route | Tenant confusion |
| H2/H3 field block quá lớn | Header list/field section limits | Chỉ xem compressed bytes |
| H2 RST_STREAM | Stream error vs HTTP status | Gán RST_STREAM là 502 |
| H3 QUIC connection close | Transport vs HTTP error | Gán 504 không có status |
| H3 client → H2 CDN upstream | Version riêng từng hop | Suy origin đã nhận H3 |
| H2 upstream connection full | Bounded queues, stream concurrency | Queue unbounded |
| SSE H1 → H2/H3 | Events đến từng phần, stream completion | Full response buffering |
| CDN cache hit | HTTP caching đúng | Dùng cache hit chứng minh upstream translation |
| Origin 503 forwarded | Response producer origin | Quy lỗi cho CDN |
| Retry POST timeout | Idempotency/business outcome | Replay thanh toán không kiểm soát |
| `Via: 3 edge, 2 gw` | Received version semantics | Đọc `2 gw` thành outbound H2 |

### 18.2. Hai chiều kiểm chứng không thể bỏ

**Request path:** từ client method/target/headers/body đến origin request thực tế.

**Response path:** từ origin status/interim headers/body/trailers đến client response cuối, kể cả stream reset hoặc cache. Một H1→H2 request chuẩn vẫn có thể trả một H2 response lỗi khi H1 origin chunked body malformed.

### 18.3. Khi một field không có ở backend

Hỏi:

- Nó có phải H1 hop-by-hop field bị loại hợp lệ không?
- Nó là pseudo-header đã được chuyển thành H1 start-line/Host?
- Nó là trailer bị policy không hỗ trợ?
- Nó là authorization field bị gateway xử lý theo hợp đồng?
- Nó bị một transform/content negotiation/cache policy đổi?

**Không tự coi “missing header = bug”** khi field vốn chỉ thuộc một hop; nhưng cũng không tự coi “Authorization mất = bình thường vì H2” nếu hệ thống dựa trên nó để xác thực.

### 18.4. Khi response 502/504 chỉ xuất hiện với H2 hoặc H3

Điều tra theo thứ tự:

1. Có actual HTTP status không, hay TLS/QUIC/stream reset?
2. Client-facing ALPN/QUIC connection có thực dùng version yêu cầu không?
3. CDN/gateway inbound có parse field/pseudo-headers đúng không?
4. Outbound protocol/route, SNI và peer certificate có phù hợp?
5. Content framing/trailers có thay đổi đúng không?
6. Connection pool, max streams, GOAWAY/cancellation và response-header/body timeouts có bị ảnh hưởng?
7. Origin có thật sự nhận request và tạo valid response không?
8. Cache hit/redirect có làm request đi đường khác không?

Thay từng giả thuyết bằng **bằng chứng hop/phase**, không tăng mọi timeout hoặc tắt TLS validation để che lỗi.

### 18.5. Quy trình kiểm chứng tối thiểu với công cụ chuyên dụng

Trong môi trường kiểm thử được phép:

- **Client:** ghi protocol negotiated, HTTP status (nếu có), response headers, time-to-first-body và stream errors.
- **Edge:** ghi received/outbound version, cache hit, route, upstream attempts và error phase.
- **Gateway:** ghi field conversion outcome, valid authority, request/response byte counts, trailers, ALPN/SNI và response source.
- **Origin:** ghi inbound HTTP version, target, method, request received, bytes, response status, trailers và commit state.
- **Application:** kiểm chứng nghiệp vụ, đặc biệt idempotency, authentication, cache isolation và streaming latency.

Các metrics phải dùng IDs đã sanitize, không log raw bearer tokens/passwords/cookies hoặc payload cá nhân.

## 19. Bài tập tình huống có lời giải

### Bài A — HTTP version nằm ở chặng nào?

~~~text
Browser --H3--> CDN --H2--> Gateway --H1--> Origin
~~~

**Hỏi:** Browser dùng H3 có bắt buộc origin hỗ trợ QUIC/H3 không?

**Lời giải:** Không. CDN và gateway kết thúc từng hop và phát request outbound qua version khác. Browser–CDN dùng H3; CDN–gateway dùng H2; gateway–origin dùng H1. Origin chỉ phải xử lý đúng HTTP/1.1 trên connection mà nó thực nhận.

### Bài B — HTTPS có phải H2?

Client gọi `https://api.example/orders`.

**Hỏi:** Chỉ từ URL, có thể kết luận protocol trên public connection là H2 không?

**Lời giải:** Không. `https` nêu scheme HTTPS. H1/H2 có thể dùng TLS/TCP; H3 dùng QUIC/TLS. Cần ALPN/QUIC connection observation hoặc client telemetry để biết version.

### Bài C — H1 origin-form sang H2

~~~http
GET /orders/42?include=items HTTP/1.1
Host: api.example
Accept: application/json

~~~

**Hỏi:** Viết H2 request ở mức field semantics.

**Lời giải:** Nếu inbound scheme đã xác minh là `https`, field block logic:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /orders/42?include=items
accept: application/json
~~~

Đây là decoded field representation, **không phải H2 wire text**. Path phải giữ query; host không được lấy từ một spoofable custom header.

### Bài D — H1 absolute-form tới forward proxy

~~~http
GET http://catalog.example:8080/items?q=java HTTP/1.1
Host: catalog.example:8080

~~~

**Hỏi:** Khi proxy forward H1 tới origin, request-target thường là gì?

**Lời giải:** Origin-form `/items?q=java` với `Host: catalog.example:8080` tương ứng, nếu route không rewrite. Proxy phải xử lý authority của **absolute URI** đúng quy tắc, không tùy tiện chọn Host mâu thuẫn.

### Bài E — OPTIONS asterisk-form

~~~http
OPTIONS * HTTP/1.1
Host: api.example

~~~

**Hỏi:** Có được tự đổi H2 `:path` thành `/` không?

**Lời giải:** Không. Với semantics của server-wide OPTIONS, `:path: *` là biểu diễn đúng trong tình huống tương ứng. `*` khác `/`.

### Bài F — H1 chunked sang H2 DATA

Origin H1 gửi:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

2
he
3
llo
0

~~~

**Hỏi:** Body content thực khi gateway phát H2 là gì?

**Lời giải:** Chỉ 5 byte `hello`. Các chunk-size lines `2`, `3`, `0` và CRLF thuộc transfer framing H1, không được đưa thành content trong H2 DATA. Gateway có thể chia `hello` thành một hoặc nhiều DATA frames.

### Bài G — Content-Length không đồng nghĩa full buffering

Response H1 có `Content-Length: 1000000`.

**Hỏi:** Gateway có bắt buộc chờ đủ một triệu byte rồi mới chuyển bất kỳ DATA nào sang H2 không?

**Lời giải:** Không. Nếu implementation/policy cho phép, có thể stream content từng phần với tổng byte cuối đúng độ dài. `Content-Length` mô tả content length, không tự yêu cầu full buffering.

### Bài H — CL/TE conflict

~~~http
POST /upload HTTP/1.1
Host: api.example
Content-Length: 100
Transfer-Encoding: chunked

~~~

**Hỏi:** Gateway có nên giữ CL=100 rồi bỏ TE và forward H2 theo suy đoán không?

**Lời giải:** Không. Sender H1 không được phát cả hai indications; một gateway phải thực hiện strict HTTP parsing/validation và security policy. Chọn tùy tiện có thể làm frontend/backend xác định message boundaries khác nhau, dẫn tới request smuggling.

### Bài I — Connection option không nổi tiếng

~~~http
GET / HTTP/1.1
Host: api.example
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: only-this-connection
Accept: application/json

~~~

**Hỏi:** Những field nào không được forward vào H2 block?

**Lời giải:** `Connection` và `X-Hop-Debug` vì được nêu trong Connection options; các hop-by-hop fields khác như `Keep-Alive` nếu có cũng không được forward. `Accept` còn ngữ nghĩa request nên có thể giữ. Không chỉ loại những tên trong danh sách hardcoded rồi bỏ sót option tùy biến.

### Bài J — Content-Encoding gzip

Response H1:

~~~http
Content-Encoding: gzip
Transfer-Encoding: chunked
Vary: Accept-Encoding
~~~

**Hỏi:** Khi dechunk và chuyển sang H2, có phải giải nén gzip rồi xóa `Vary`?

**Lời giải:** Không. `Transfer-Encoding: chunked` là H1 transfer coding; `Content-Encoding: gzip` là representation coding. Nếu chỉ dechunk, có thể giữ compressed content và `Content-Encoding`/`Vary` đúng nghĩa. Nếu thật sự decompress/transform thì phải cập nhật metadata, validators/ranges/cache conditions khi liên quan.

### Bài K — H2 field names và token

Inbound H1:

~~~http
Authorization: Bearer AbCdEf123
Content-Type: application/json

~~~

**Hỏi:** Outbound H2 phải lower-case cả bearer token thành `abcdef123` không?

**Lời giải:** Không. Field names lowercase (`authorization`, `content-type`); **values phải giữ ngữ nghĩa và bytes hợp lệ**, bao gồm case của credentials. Tự lower-case token có thể phá authentication.

### Bài L — Response 201 sang H3

Origin H1 trả:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

~~~

**Hỏi:** CDN H3 cần có reason phrase `Created` không?

**Lời giải:** Không. H3 dùng `:status: 201`. `Location` vẫn mang ý nghĩa redirect/location theo response semantics và body rỗng trong ví dụ; reason phrase của H1 không cần được tái tạo trên H3.

### Bài M — HEAD và 304

Origin trả metadata của tài nguyên khi client dùng `HEAD`; một request khác dùng `If-None-Match` và nhận `304 Not Modified`.

**Hỏi:** Gateway có thể tạo response content từ Content-Length metadata vì H2 cần DATA frame không?

**Lời giải:** Không. HEAD không mang response content; 304 cũng không mang content thông thường. H2/H3 có thể kết thúc message/stream theo protocol mà không tạo DATA content giả.

### Bài N — Trailers và gRPC

gRPC H2 response có `:status: 200`, DATA messages và trailing `grpc-status: 7`.

**Hỏi:** Một gateway bỏ trailers, chỉ chuyển HTTP 200 sang H1, có bảo toàn RPC semantics không?

**Lời giải:** Không. HTTP status 200 không tự biểu thị gRPC application status; `grpc-status: 7` có ý nghĩa lỗi RPC. Cần gRPC-aware translation hoặc giữ protocol hỗ trợ trailers tương thích, không tự coi RPC thành công.

### Bài O — 100 Continue

H1 client gửi `Expect: 100-continue` và nhận `100 Continue`.

**Hỏi:** Gateway có thể coi `100` là final 2xx và kết thúc H2 response không?

**Lời giải:** Không. `100` là interim informational response. Sau đó request body và final response như `201` hoặc `413` vẫn có thể diễn ra; translation phải giữ đúng thứ tự/semantics.

### Bài P — WebSocket H1 sang H2

Client dùng H1 `Upgrade: websocket` và nhận `101 Switching Protocols` khi server chấp nhận.

**Hỏi:** Có được copy `Connection: Upgrade` và đổi H2 thành `:status: 101`?

**Lời giải:** Không. H2 cấm H1 connection-specific fields; WebSocket trên H2 dùng extended CONNECT theo RFC 8441 khi được hỗ trợ. Gateway phải thực hiện mapping protocol-aware, bao gồm handshake và stream/tunnel lifecycle.

### Bài Q — Standard CONNECT và pseudo-headers

H1 forward proxy nhận `CONNECT api.example:443 HTTP/1.1`.

**Hỏi:** H2 standard CONNECT có cần thêm `:path: /` và `:scheme: https` như GET không?

**Lời giải:** Không. Standard CONNECT có pseudo-header rules đặc biệt, với `:method: CONNECT` và `:authority: api.example:443`; không tự thêm `:scheme`/`:path` như một GET thông thường. Sau successful tunnel, inner bytes không tự là HTTP message để proxy đổi version.

### Bài R — ALPN và Alt-Svc

H1 response có:

~~~http
Alt-Svc: h3=":443"; ma=86400
~~~

**Hỏi:** Response H1 hiện tại có biến thành HTTP/3 ngay không?

**Lời giải:** Không. `Alt-Svc` quảng bá alternative service để client có thể dùng sau đó theo capability/policy, không đổi wire format của response đang truyền. H3 cần QUIC connection, không phải một H1 header tên “HTTP3=true”.

### Bài S — Via nhận H3, gateway gửi H1

~~~text
Client --H3--> Edge --H2--> Gateway --H1--> Origin
Via: 3 edge-a, 2 gateway-b
~~~

**Hỏi:** `2 gateway-b` có chứng minh gateway gửi HTTP/2 tới origin không?

**Lời giải:** Không. `Via` entry mô tả received protocol của gateway (H2). Gateway→origin đang dùng H1 theo mô hình. Cần outbound connection telemetry để xác minh.

### Bài T — `Forwarded: proto=https`

Backend nhận H1 cleartext từ gateway và request có:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

**Hỏi:** Có thể từ đó kết luận browser dùng H2 không?

**Lời giải:** Không. `proto=https` chỉ public/prior scheme do proxy khai. Browser có thể dùng H1/H2/H3 trên HTTPS. Field còn cần trusted boundary nếu dùng cho redirect/security.

### Bài U — H2 421 và authority

H2 request có `:authority: billing.example` nhưng gateway dùng một connection upstream chỉ phục vụ origin khác.

**Hỏi:** Có thể nhận `421` không, và nên sửa gì?

**Lời giải:** `421 Misdirected Request` có thể phù hợp khi server không thể phục vụ target origin trên connection. Kiểm tra pool key, certificate/SNI, coalescing và `:authority`, không tự tăng body timeout hoặc thay request method.

### Bài V — H3 response stream reset sau 200

Client đã nhận H3 final `:status: 200` và một phần content; upstream gateway bị reset.

**Hỏi:** CDN có thể gửi một final `:status: 502` khác trên cùng HTTP response để sửa trạng thái không?

**Lời giải:** Không. Final response đã commit. CDN phải xử lý theo stream/connection error semantics; client cần coi body incomplete khi không nhận đầy đủ. Status 502 mới không thể thay status đã gửi.

### Bài W — Stream concurrency và 503

Gateway nhận 100 H2 streams nhưng chỉ có 10 H1 upstream connections và queue đã đầy.

**Hỏi:** Vì inbound là H2, có phải backend H1 tự nhiên xử lý 100 requests đồng thời trên một connection?

**Lời giải:** Không. Gateway phải điều tiết nhiều H2 streams qua pool H1, áp bounded queue/backpressure/admission control. Queue/pool saturation có thể dẫn tới local 503 theo policy; không có nghĩa H2 binary frames sai.

### Bài X — Tổng hợp request, response, cache và bảo mật

Kiến trúc:

~~~text
Browser --H3--> CDN --H2--> Gateway --H1--> Origin
~~~

Client gửi:

~~~text
GET https://api.example/orders/42
Accept: application/json
X-Forwarded-Host: admin.internal     (client tự khai)
~~~

Origin H1 trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Content-Length: 9

{"id":42}
~~~

**Hỏi:** Hãy mô tả các bất biến và quyết định đúng ở các intermediary.

**Lời giải:**

1. CDN nhận H3 nhưng **không bắt buộc gateway/origin dùng H3**; nó phát H2 upstream theo model.
2. Gateway nhận H2 và có thể phát H1 origin-form với `Host` được chọn từ **target đã validate và route hợp lệ**, không tin `X-Forwarded-Host: admin.internal` do client tự khai.
3. H1 response body có 9 byte `{"id":42}`, nên khi H1→H2→H3 phải đưa đúng content bytes vào DATA/stream end, không copy H1 start-line/framing.
4. Status `200` và `Content-Type: application/json` giữ semantics; `Content-Length: 9` có thể giữ nếu outbound bytes vẫn là 9.
5. `Cache-Control: private, no-store` phải được tôn trọng theo HTTP caching, không tự biến thành public cache entry chỉ vì CDN có H3.
6. Nếu gateway hoặc CDN transform representation, phải cập nhật lengths/validators/encoding/cache metadata phù hợp.
7. Nếu response stream bị cắt sau khi `200` đã commit, client có thể thấy incomplete/stream reset chứ không được “đổi status thành 502” trên cùng response.

**Bài học chung:** Việc đổi HTTP version thay **cách biểu diễn và điều phối message trên mỗi hop**, không cấp quyền bỏ qua target authority, security boundary, representation integrity hoặc cache semantics.

## 20. Checklist triển khai, cách tư duy và nguồn quy phạm

### 20.1. Checklist cho client

1. Ghi rõ **scheme của URL**, protocol negotiated trên **connection client→edge** và HTTP status/stream error thực nhận.
2. Không suy origin dùng H3 chỉ vì client dùng H3 tới CDN.
3. Xử lý `Alt-Svc`/H3 fallback theo capabilities và security policy, không bỏ TLS verification.
4. Với upload, biết request body có replayable không; xử lý `100 Continue` nhưng không coi nó là final success.
5. Với response, xử lý body đến khi kết thúc hợp lệ; kiểm tra length, trailers và stream reset nếu protocol/app yêu cầu.
6. Với SSE, dùng streaming reader, không đợi nguyên response body; kiểm tra thời gian nhận event đầu và interval.
7. Với gRPC, kiểm tra gRPC status/trailers, deadline/cancellation, không chỉ HTTP `:status: 200`.
8. Retry theo method/idempotency và remaining deadline; `502`/`504` sau POST có thể là outcome unknown.

### 20.2. Checklist cho CDN và public edge

1. Ghi nhận **received HTTP version** và **outbound upstream HTTP version** riêng.
2. Xác thực public target authority, TLS/ALPN/QUIC/Alt-Svc discovery và connection routing.
3. Hỗ trợ H1/H2/H3 parsing và body framing bằng **protocol library phù hợp**, không tự nối raw frames.
4. Loại connection-specific fields khi chuyển H1 sang H2/H3; xử lý `Connection` options đúng.
5. Giới hạn request-target/header fields (sau HPACK/QPACK decoding), body bytes và decoded payload.
6. Cấu hình response buffering phù hợp SSE/gRPC/WebSocket; hỗ trợ backpressure/flow control, không queue vô hạn.
7. Phân biệt cache hit với request được forward thật; tuân thủ `Cache-Control`, `Vary`, `Authorization` và private data isolation.
8. Thống nhất timeout, retry, error mapping, correlation ID và log response producer/translation phase.
9. Bảo vệ `Forwarded`/`X-Forwarded-*`, không tin input tự khai để bypass route/auth/WAF.

### 20.3. Checklist cho API gateway và service mesh

1. Xử lý inbound H1 origin/absolute/authority/asterisk request-target theo đúng method và mục đích proxy.
2. Tạo `:method`/`:scheme`/`:authority`/`:path` của H2/H3 đúng ngữ nghĩa; khi phát H1 phải tạo request-line và `Host` tương ứng.
3. Revalidate authority/Host/SNI, routing policy và connection coalescing để tránh `421`, host confusion và cross-tenant access.
4. Tách H1 chunk framing khỏi content; nếu phát H1 phải tạo framing mới, không copy H2/H3 DATA framing bytes.
5. Kiểm tra `Content-Length`/`Transfer-Encoding` mâu thuẫn và body length nhất quán; phòng request smuggling.
6. Xử lý interim 1xx, no-body statuses/HEAD, trailers, end-of-stream và response commit state.
7. Tách standard CONNECT, H1 WebSocket Upgrade và extended CONNECT H2/H3; chỉ bật khi implementation hỗ trợ.
8. Khi dùng gRPC, kiểm tra hợp đồng H2, framing, trailers và `grpc-status`; không downgrade tùy tiện sang H1.
9. Tách connection pools khỏi stream limits, active requests, bounded queues, deadlines và backpressure.
10. Ghi **upstream protocol**, **downstream protocol**, route, attempts, response source và error phase; không log secrets.
11. Không tự retry POST có side effects khi upstream đã nhận request; dùng idempotency contract.
12. Khi response đã commit, xử lý stream reset/close, không tạo final status thứ hai.

### 20.4. Checklist cho origin/backend

1. Hiểu phiên bản **backend thực nhận**, không suy từ public URL hoặc `Via`.
2. Với H1, phát status-line, header fields, `Content-Length`/chunked/body đúng framing.
3. Với H2/H3, tuân thủ pseudo-header validation, field names lowercase, end-stream/trailers và không phát H1 hop-by-hop fields.
4. Không tin `Forwarded`/`X-Forwarded-Proto` như chứng cứ TLS/identity khi proxy peer chưa được xác thực.
5. Nếu tạo redirects hoặc cookies, dùng public scheme/host từ hợp đồng trusted ingress thay vì hardcode internal authority.
6. Giữ đúng cache metadata/ETag/`Vary` khi response được nén/chuyển representation ở một intermediary.
7. Hỗ trợ cancellation, stream deadlines, bounded body processing và kiểm soát tài nguyên với client đọc chậm.
8. Ghi request received, body bytes, response status, stream completion và transaction commit riêng để đối chiếu khi gateway lỗi.

### 20.5. Một quy trình phân tích kết nối điển hình

~~~mermaid
flowchart TD
    A["Request public URL"] --> B["Xác định client-edge protocol H1/H2/H3"]
    B --> C["Edge: parser + authority validation"]
    C --> D["Edge outbound protocol + target route"]
    D --> E["Gateway: inbound semantic message"]
    E --> F["Gateway outbound H1/H2/H3 + peer TLS"]
    F --> G["Origin request: method, Host, body bytes"]
    G --> H["Origin response: status, content, trailers"]
    H --> I["Gateway response translation, errors, buffers"]
    I --> J["Edge cache/policy + H3/H2/H1 response"]
    J --> K["Client status, body completion, stream errors"]
~~~

Ở mỗi ô, hãy hỏi **“đã parse thông điệp hợp lệ chưa?”**, **“phiên bản inbound và outbound nào?”**, **“target authority nào thực sự được dùng?”** và **“content bytes có bị biến đổi hay chỉ framing đổi?”**. Nếu lỗi xảy ra, ghi thêm **response producer**, **error phase**, **upstream attempts** và **response đã commit chưa**.

### 20.6. Mười điểm cần nhớ lâu

1. **HTTP version thuộc từng hop**, không thuộc duy nhất URL.
2. **H1 start-line + Host** khác **H2/H3 pseudo-headers**.
3. **H1 chunked framing** không nằm trong H2/H3 DATA content.
4. **Content-Encoding** là representation coding, không phải H1 `Transfer-Encoding`.
5. **Connection/Keep-Alive/Upgrade** của H1 không được copy như regular H2/H3 fields.
6. **Trailers/1xx/HEAD/204/304/CONNECT** có special semantics và cần translation đúng.
7. **H2/H3 multiplexing** khác H1 persistent connection; gateway cần flow control/backpressure và bounded queue.
8. **ALPN/Alt-Svc/Via/Forwarded** trả lời những câu hỏi khác nhau, không thay được connection telemetry.
9. **Đổi protocol không cấp phép sửa auth/cache/redirect/target tùy tiện**, và không làm request smuggling tự biến mất.
10. **Chẩn đoán theo hai chiều, từng hop và từng phase**, không suy từ status cuối rằng origin đã nhận, xử lý hay trả lỗi.

**Kết luận:** Chuyển đổi HTTP/1.1, HTTP/2 và HTTP/3 giữa các trung gian là việc **diễn giải đúng thông điệp inbound và tái mã hóa đúng thông điệp outbound**, giữ HTTP semantics nhưng thay đổi framing, pseudo-headers, connection state và stream lifecycle theo protocol đích. Để hệ thống an toàn và dễ debug, phải tách rõ **public request target, trusted connection context, intermediary route, representation bytes, cache/auth policy và response completion**. Một gateway tốt không chỉ “nói được H1/H2/H3” mà còn chứng minh được **message nào đã tới hop nào, đúng authority nào và đã hoàn tất hay thất bại ở pha nào**.

### 20.7. Nguồn quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request methods, target URIs, intermediaries, HTTP fields, `Via`, status semantics, `CONNECT`, content negotiation, caching-related fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): start-line, request-target forms, `Host`, message body length, `Transfer-Encoding: chunked`, connection management và request smuggling concerns.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, HPACK, streams/DATA, flow control, connection-specific field restrictions, trailers, resets/GOAWAY.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP fields/frames trên QUIC, request/response streams, H3 connection management và protocol requirements.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connection/stream flow control, resets, transport errors.
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204.html): nén field sections cho H3.
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541.html): nén field blocks của H2.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache correctness, `Vary`, validators, freshness, shared/private responses.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html): `Alt-Svc` và quảng bá alternative services.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): extended CONNECT cho WebSocket trong H2 khi được hỗ trợ.
- [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSocket trên H3 với extended CONNECT.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket H1 handshake, `101` và frames.
- [RFC 8297 — An HTTP Status Code for Indicating Hints](https://www.rfc-editor.org/rfc/rfc8297.html): `103 Early Hints`.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470.html): `425 Too Early` và kiểm soát early data/replay risk.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded`, prior scheme/host/node qua proxy và trust implications.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake, peer identity và security per hop.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`/`tracestate` giúp correlation, không phải authentication.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): message framing, trailers/`grpc-status` và gRPC semantics.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): ví dụ HTTP client/version choice; bài mô phỏng Java ở trên **không gọi mạng** và không thay HTTP parser thật.






