# Vì sao không áp dụng nguyên xi trường theo kết nối HTTP/1.1 cho HTTP/2 hoặc HTTP/3

Một reverse proxy nhận request HTTP/1.1:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Internal-Hop
Keep-Alive: timeout=30
X-Internal-Hop: edge-01
Accept: application/json

```

Proxy chuyển tiếp request này đến upstream dùng HTTP/2. Nếu nó **sao chép nguyên các trường** `Connection`, `Keep-Alive` và `X-Internal-Hop` sang HTTP/2 HEADERS, request không còn là một bản chuyển đổi hợp lệ: HTTP/2 cấm các **connection-specific fields** theo kiểu HTTP/1.1, và `X-Internal-Hop` đã được `Connection` đánh dấu rõ là **chỉ dành cho hop hiện tại**.

Cách chuyển hợp lý về mặt ngữ nghĩa là:

```text
HTTP/2 request field section (biểu diễn đã giải mã):
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/products/42
  accept     application/json

Không mang:
  connection
  keep-alive
  x-internal-hop
```

Đây không phải việc “HTTP/2 không có kết nối”; nó có kết nối TCP/TLS và **nhiều streams**. Vấn đề là **cách biểu diễn/quản lý kết nối đã khác**: thay vì gửi option `Connection` trên từng HTTP/1.x message, HTTP/2 và HTTP/3 dùng cơ chế connection/stream/framing/control riêng. Trường có ý nghĩa **chỉ trên một chặng HTTP/1.1** không thể được hiểu là metadata xuyên suốt từ client tới origin.

Bài thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**: theo dõi hành trình request–response qua URL, method, status code, headers, body, cache, redirect, content negotiation và lỗi truyền tải để chuyển đổi giữa H1.1/H2/H3 **đúng semantics, không lộ dữ liệu hop nội bộ và không mở lỗ hổng parsing**.

## 1. Kết quả học tập

Học xong bài này, bạn có thể:

1. Phân biệt **hop-by-hop** với **end-to-end semantics** và giải thích vì sao L7 proxy cần tạo HTTP message mới ở mỗi chặng.
2. Đọc chính xác ý nghĩa **`Connection` field** của HTTP/1.1, bao gồm **tên các field được liệt kê trong nó**, không chỉ giá trị `keep-alive`/`close`.
3. Nhận diện các trường HTTP/1.x không được giữ nguyên trong HTTP/2/3: **`Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`** và mọi field đã được `Connection` nominate.
4. Hiểu **ngoại lệ duy nhất quan trọng trong nhóm này: `TE: trailers` trong request** của HTTP/2/3 theo quy tắc; phân biệt với `Transfer-Encoding`, `Trailer` và trailing field sections.
5. Chuyển **HTTP/1.1 request line, `Host`, status line, chunked body** thành HTTP/2/3 pseudo-headers, DATA và signal kết thúc message.
6. Phân biệt **HTTP/2 `END_STREAM`** với **HTTP/3 QUIC stream FIN** và TCP connection close.
7. Hiểu các fields **được giữ ở mức semantics** như `Accept`, `Content-Type`, `Content-Encoding`, `Cache-Control`, `ETag`, `If-None-Match`, `Vary`, `Location` khi phù hợp và hợp lệ.
8. Phân biệt `Upgrade: h2c`/`Upgrade: websocket` của HTTP/1.x với **TLS ALPN** và HTTP/2/3 **extended CONNECT** khi hỗ trợ.
9. Phân biệt HTTP/2 **HPACK**, HTTP/3 **QPACK** với `gzip`/`br` nén representation và HTTP cache.
10. Nhận diện rủi ro **request smuggling/message framing ambiguity** khi chuyển H1↔H2/H3.
11. Thực hành bằng `curl`, Java 17 `HttpClient`, gateway/ingress logs và kiểm thử negative cases.
12. Phân loại đúng **HTTP status** với HTTP/2 stream reset/connection error và QUIC transport failure; bảo vệ retry/idempotency.

## 2. Sơ đồ ba kiểu giao tiếp: cùng HTTP semantics, cách truyền khác nhau

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/1.1 over TLS/TCP"| E["Edge Proxy"]
    E -->|"HTTP/2 over TLS/TCP"| G["Gateway"]
    G -->|"HTTP/3 over QUIC/UDP"| O["HTTP/3 Origin hoặc upstream"]
```

Sơ đồ minh họa một chuỗi có chủ ý; thực tế HTTP/3 thường nằm ở frontend của CDN, nhưng **bất cứ hop nào** có hai endpoints hỗ trợ H3 đều có thể dùng QUIC/H3 theo kiến trúc.

Các phiên bản cùng chia sẻ HTTP semantics cơ bản:

```text
GET https://api.example.test/v1/products/42
Accept: application/json

Response:
  status = 200
  Content-Type = application/json
  Cache-Control = public, max-age=60
  body = {"id":42}
```

Nhưng cách serialize khác nhau:

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Transport HTTPS phổ biến | TLS/TCP | TLS/TCP | QUIC/UDP + TLS 1.3 tích hợp |
| Request metadata | Text request line + headers | Pseudo-headers + lowercase field section (HPACK) | Pseudo-headers + lowercase field section (QPACK) |
| Response status | `HTTP/1.1 200 OK` | `:status=200` | `:status=200` |
| Body | Message body theo framing HTTP/1.x | DATA frames trên stream | DATA frames trên QUIC request stream |
| Kết thúc message | Framing: length/chunked/no-body/close | `END_STREAM` | QUIC stream FIN |
| Kết nối nhiều requests | Persistent, thường reuse tuần tự (không pipeline) | Multiplexed streams | Multiplexed QUIC streams |
| Kết thúc/drain connection | `Connection: close`, TCP close theo semantics | H2 `GOAWAY`, TLS/TCP close | H3 `GOAWAY`, QUIC close |
| Metadata theo kết nối | HTTP/1.x connection options + TCP/TLS | H2 SETTINGS/PING/GOAWAY + TCP/TLS | QUIC transport parameters, H3 SETTINGS, QUIC PING/close |
| `Connection`/`Keep-Alive` headers | Có ý nghĩa theo quy tắc HTTP/1.x | **Cấm dưới dạng connection-specific fields** | **Cấm dưới dạng connection-specific fields** |

**Ý nghĩa HTTP không đổi** là: `GET` vẫn safe/idempotent theo đúng hợp đồng, `304` vẫn liên quan cache validation, và `401` vẫn liên quan authorization. **Cách wire/framing/connection-state đổi** là lý do không copy nguyên các fields H1.1 sang H2/H3.

## 3. Hop-by-hop khác end-to-end như thế nào?

Một **hop** là chặng giao tiếp giữa hai HTTP participants liền kề, ví dụ browser → CDN edge. **End-to-end semantics** là ý nghĩa request/response đối với target resource và recipient cuối cùng, dù có proxy/caches ở giữa.

```mermaid
flowchart LR
    B["Browser"] -->|"Hop A: H1.1\nConnection A"| E["CDN Edge"]
    E -->|"Hop B: H2\nConnection B"| G["API Gateway"]
    G -->|"Hop C: H1.1\nConnection C"| O["Java Origin"]
```

Trong topology này:

- Browser có thể yêu cầu **đóng connection A** bằng `Connection: close`.
- CDN có thể vẫn giữ **connection B** tới gateway.
- Gateway có thể giữ **connection C** tới Java origin theo pool policy.
- Một request path/URL được proxy chuyển đúng ngữ nghĩa có thể đi qua cả ba.
- Header `Accept: application/json` thường có thể được chuyển tiếp vì nó mô tả representation client chấp nhận.
- Header `Connection: close` **không phải** chỉ thị cho origin phải đóng connection C.

### 3.1. Bảng phân loại thực dụng

| Field hay gặp | Phạm vi thông thường | Ghi chú |
| --- | --- | --- |
| `Connection` | **Connection-specific H1.x** | Chỉ chặng hiện tại, cấm trong H2/H3 |
| `Keep-Alive` | **Connection-specific H1.x extension** | Gợi ý HTTP/1.x, không forward nguyên sang H2/H3 |
| `Proxy-Connection` | **Non-standard connection-specific** | Phải loại bỏ khi chuyển H2/H3 |
| `Transfer-Encoding` | **H1.x transfer/message framing** | Không mang nguyên `chunked` vào H2/H3 |
| `Upgrade` | **H1.x protocol switching** | Không dùng nguyên trong H2/H3 |
| `TE` | **Transfer-coding negotiation H1** | H2/H3 chỉ có ngoại lệ request `te: trailers` |
| `Content-Type` | Representation metadata | Có thể giữ nếu representation không đổi |
| `Content-Encoding` | Representation coding | Có thể giữ nếu body được giữ tương ứng |
| `Content-Length` | Representation/message length metadata | Có thể hợp lệ trên H2/H3 nếu nhất quán với content thực |
| `Cache-Control`, `ETag`, `Vary` | HTTP caching semantics | Không bị cấm chỉ vì chuyển version |
| `Accept`, `Accept-Language` | Content negotiation | Hướng dẫn chọn representation |
| `Authorization` | Origin authentication | Chỉ forward đúng trust/credential scope |
| `Proxy-Authorization` | Proxy authentication | Gắn với proxy nhận yêu cầu, **không forward bừa tới origin** |
| `Forwarded` / `Via` | Intermediary metadata | Có quy tắc/tin cậy riêng; không phải Connection options |

Bảng này không có nghĩa mọi end-to-end field phải được sao chép **byte-for-byte**: proxy vẫn có thể transform representation hoặc field theo vai trò, miễn đúng HTTP semantics, security policy và cache rules.

### 3.2. Vì sao proxy không thể chỉ “chuyển nguyên header bytes”?

HTTP/1.1 text field lines, HTTP/2 HPACK field sections và HTTP/3 QPACK field sections **không cùng định dạng wire**. Proxy L7 phải **parse/validate** message rồi **serialize lại** cho downstream/upstream protocol.

Dù chỉ đổi capitalization hay header compression, proxy không thể giữ nguyên những giá trị chỉ có ý nghĩa với connection A để bắt connection B hiểu giống như A.

## 4. Trường `Connection` trong HTTP/1.1: không chỉ có `keep-alive`

Ở HTTP/1.1, `Connection` có thể chứa **danh sách connection-options**, phân tách bằng dấu phẩy. Một token có thể:

1. Là option đặc biệt như `close`.
2. Là tên một HTTP field được xem là **connection-specific đối với hop hiện tại**.

Ví dụ:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Edge-Trace
X-Edge-Trace: hop-a-only
Accept: application/json

```

Giải thích:

- `Connection: keep-alive` không bắt buộc để có persistence trong HTTP/1.1 thông thường.
- `Connection: X-Edge-Trace` đánh dấu `X-Edge-Trace` là thông tin **chỉ liên quan connection hiện tại**.
- Một proxy forward sang hop khác **phải loại bỏ trường đã được nominate**, không chỉ xóa riêng `Connection`.
- Không phải cứ tên bắt đầu bằng `X-` là phải bỏ; **quy tắc ở đây dựa trên danh sách trong `Connection`**, cộng danh sách connection-specific field names bị cấm.
- Ngược lại, một field có tên tùy ý mà **không** được nominate cũng không đương nhiên an toàn; vẫn cần validation/security policy.

### 4.1. Quy tắc xử lý tại HTTP intermediary

Khi proxy nhận HTTP/1.1 message, một quy trình đúng về mặt ý tưởng:

1. Parse và validate cú pháp `Connection` (có thể có nhiều field lines/values, các token cách nhau bằng dấu phẩy, tên field case-insensitive).
2. Xác định **tập field names** mà `Connection` nominate.
3. **Loại bỏ hoặc consume** từng nominated field khỏi message chuyển tiếp.
4. **Loại bỏ `Connection` field** của inbound message.
5. Không forward các connection-specific fields cố hữu (`Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`...) không phù hợp target protocol.
6. Chỉ tạo **các field hợp lệ cho outbound protocol**; nếu outbound là H1, tạo connection-control fields **cho hop mới** khi thực sự cần.
7. Validate pseudo-headers, message framing, content length, body/trailers, authority và security policy của outbound.

### 4.2. Một ví dụ dễ mắc lỗi

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Connection: X-Debug-Hop
X-Debug-Hop: account=internal-only
Authorization: Bearer <token-mau>

```

Không được giữ `x-debug-hop` chỉ vì H2 cho phép các tên lowercase tùy ý. Field này đã bị inbound `Connection` gắn nhãn hop-specific.

**Không dùng giá trị Authorization mẫu trong logs/test production**. Field này có credential scope riêng và không được coi là “hop-by-hop” chỉ vì nó trông nhạy cảm.

### 4.3. Trường Connection có thể liệt kê nhiều lần/mixed case

```http
Connection: keep-alive, X-Hop-A
Connection: x-hop-b
X-Hop-A: value-a
x-hop-b: value-b
```

Header field names trong HTTP được so sánh **không phân biệt hoa/thường** ở mức semantics. Proxy phải parse các giá trị `Connection` đúng cú pháp và bỏ cả hai nominated fields; không được chỉ tìm literal string `"Connection: X-Hop-A"` bằng case-sensitive substring.

**Đây là một yêu cầu bảo mật, không chỉ là vấn đề thẩm mỹ.**

## 5. Danh sách trường connection-specific thường phải loại bỏ

Khi encode HTTP/2 hoặc HTTP/3 message, các field sau **không được xuất hiện** như HTTP fields theo kiểu H1.x:

| Field | Tại sao có trong H1.x? | Vì sao không giữ nguyên trong H2/H3? |
| --- | --- | --- |
| `Connection` | Khai báo connection options và tên fields chỉ dành cho hop | H2/H3 có cơ chế quản lý connection/streams riêng; field bị cấm |
| `Keep-Alive` | Extension thông tin idle/giới hạn H1 keep-alive | Không phải cách điều khiển H2/H3 connection lifetime |
| `Proxy-Connection` | Header không chuẩn được một số clients/proxies dùng lịch sử | Không thuộc cơ chế field của H2/H3; cấm |
| `Transfer-Encoding` | H1.x transfer coding/framing, đặc biệt `chunked` | H2/H3 frame DATA và stream ending; không dùng chunked wire |
| `Upgrade` | HTTP/1.1 protocol switching | H2/H3 dùng protocol negotiation/extended CONNECT thích hợp |
| **Nominated fields** | Tên fields trong `Connection` của message inbound | Chỉ có nghĩa trên inbound connection, không forward |
| `TE` khác `trailers` | Negotiation H1 transfer codings | H2/H3 chỉ ngoại lệ request `te: trailers` |

**Đừng xóa bừa `Content-Encoding` hoặc `Content-Type`** vì nhầm với `Transfer-Encoding`; đó là những lớp khác nhau.

### 5.1. Những field không bị cấm chỉ vì tên nghe “kết nối”

Ví dụ `Cache-Control` điều khiển cache, `Alt-Svc` quảng bá alternative service, `Forwarded` mang metadata qua proxy theo quy tắc, `Traceparent`/`traceparent` phục vụ distributed tracing khi được hỗ trợ. Chúng **không tự là connection-specific header** như `Connection`. Tuy vậy phải tôn trọng scope, privacy, cache và trust policy; không tự coi mọi field này là “cần forward nguyên”.

## 6. Vì sao `Connection: keep-alive` không dùng để bật persistence của H2/H3?

HTTP/1.1 thông thường đã **persistent by default** khi framing hợp lệ và không có yêu cầu close. `Connection: keep-alive` mang tính lịch sử/connection-specific, không phải một khả năng “nâng cấp toàn bộ HTTP versions”.

### 6.1. HTTP/1.1: reuse theo thời gian

```mermaid
sequenceDiagram
    participant C as H1 Client
    participant S as H1 Server

    C->>S: GET /products/42 (connection A)
    S-->>C: HTTP/1.1 200 + body hoàn chỉnh
    Note over C,S: A có thể được giữ idle để reuse
    C->>S: GET /products/43 (connection A)
    S-->>C: HTTP/1.1 200 + body hoàn chỉnh
```

### 6.2. HTTP/2: một connection, nhiều streams đồng thời

```mermaid
sequenceDiagram
    participant C as H2 Client
    participant S as H2 Server

    Note over C,S: Một TLS/TCP connection, ALPN h2
    C->>S: Stream 1 HEADERS GET /products/42
    C->>S: Stream 3 HEADERS GET /products/43
    S-->>C: Stream 3 HEADERS :status=200 + DATA + END_STREAM
    S-->>C: Stream 1 HEADERS :status=200 + DATA + END_STREAM
```

HTTP/2 có:

- Stream IDs và stream states.
- `SETTINGS_MAX_CONCURRENT_STREAMS` giới hạn số concurrent streams.
- `WINDOW_UPDATE` cho DATA flow control.
- `PING`/`GOAWAY` ở cấp connection.
- TLS/TCP keepalive/idle policy **tách khỏi** HTTP/1.x `Keep-Alive` field.

Không có nghĩa H2 connection sống vô hạn, cũng không phải mỗi H2 stream cần một header `Connection: keep-alive`.

### 6.3. HTTP/3: QUIC connection, nhiều request streams

HTTP/3 chạy **QUIC/UDP với TLS 1.3 tích hợp**. QUIC có:

- Client-initiated bidirectional request streams.
- `MAX_STREAMS` credits, `MAX_DATA`/`MAX_STREAM_DATA` flow control.
- QUIC idle timeout, QUIC `PING` và `CONNECTION_CLOSE`.
- HTTP/3 `GOAWAY`/`SETTINGS` phù hợp.

```mermaid
flowchart TB
    Q["Một QUIC connection\nALPN h3"] --> A["Bidi request stream 0\nGET /products/42"]
    Q --> B["Bidi request stream 4\nGET /products/43"]
    Q --> C["H3 control/QPACK uni streams"]
```

**TCP `SO_KEEPALIVE` không áp dụng cho QUIC/H3**; cũng không dùng HTTP/1.1 `Keep-Alive` field để thay QUIC idle timeout.

## 7. `Transfer-Encoding: chunked`: H1 message delimiting, không phải content compression

HTTP/1.1 có thể xác định message body length bằng **`Content-Length`**, **chunked transfer coding**, các trường hợp không body hoặc đóng connection theo quy tắc. Cơ chế `chunked` thuộc **message framing trên H1.x byte stream**.

### 7.1. Response HTTP/1.1 chunked

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Minh họa trên giản lược biểu diễn xuống dòng; trên wire, cú pháp chunked cần **CRLF** đúng đặc tả, chunk size hexadecimal và terminating chunk `0`. Body logic là chuỗi `hello world`.

### 7.2. Cùng response qua HTTP/2

```text
HTTP/2 stream 1:

HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

DATA (END_STREAM):
   world
```

HTTP/2 dùng **DATA frames**, không đặt `Transfer-Encoding: chunked` trong HEADERS. `END_STREAM` xác nhận kết thúc message trên stream đó; **TCP connection vẫn có thể mở** để phục vụ streams khác.

### 7.3. Cùng response qua HTTP/3

```text
HTTP/3 QUIC request stream:

HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

DATA:
   world

QUIC stream FIN:
  response message kết thúc
```

HTTP/3 cũng **không dùng chunked transfer coding**. Kết thúc HTTP message được liên kết với **QUIC stream FIN**, không phải đóng toàn QUIC connection.

### 7.4. Cẩn thận: chunk boundaries không phải application records

Ứng dụng không được suy mỗi H1 chunk, H2 DATA frame hoặc H3 DATA frame tương ứng **một JSON object**, **một lần socket read** hoặc **một business transaction**. Framing có thể chia/gộp data tùy stack/network.

Nếu muốn stream nhiều JSON records, dùng format ứng dụng đúng contract (NDJSON, JSON-seq, SSE, gRPC messages...) và parser tương ứng.

## 8. `Content-Encoding` không bị cấm vì `Transfer-Encoding` bị cấm

Hai field có tên gần giống nhưng semantics khác:

| Field | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Transfer-Encoding` | `chunked` | H1.x message transport coding/framing |
| `Content-Encoding` | `gzip`, `br` | Representation được nén/biến đổi theo coding |
| `Content-Type` | `application/json` | Media type của representation |
| `Content-Length` | `42` | Độ dài content octets theo HTTP semantics khi được sử dụng |
| HPACK | H2 | Nén HTTP header fields, không nén body |
| QPACK | H3 | Nén HTTP header fields, không nén body |

Ví dụ H1:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

<chunked bytes của gzip-compressed representation>
```

Nếu proxy chuyển sang H2 **mà không giải nén/biến đổi representation**, nó có thể giữ `content-encoding: gzip` và gửi **gzip-compressed bytes** qua H2 DATA frames; đồng thời phải **loại bỏ `transfer-encoding: chunked`**, giải mã chunked framing ở inbound hop và serialize message đúng H2.

Nếu proxy **giải nén hoặc sửa body**, cần điều chỉnh/loại bỏ `Content-Encoding`, `Content-Length`, `ETag`, `Content-Digest`, `Vary`... **theo semantics cụ thể**, không sao chép metadata cũ gây mismatch.

## 9. `Content-Length` trong H2/H3: vẫn có thể có, nhưng phải nhất quán

Một ngộ nhận: “H2/H3 không dùng chunked, vậy `Content-Length` cũng bị cấm.”

**Không đúng.** `Content-Length` vẫn có thể xuất hiện ở H2/H3 (khi hợp lệ), nhưng HTTP/2/3 framing không phụ thuộc riêng vào nó để xác định ranh giới stream. Giá trị nếu gửi phải **phù hợp số content octets thực** theo quy tắc của protocol; mismatch có thể làm message bị coi là malformed.

### 9.1. H1 nhận Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

Độ dài body trong ví dụ là 9 bytes khi dùng ASCII.

### 9.2. H2/H3 tương đương

```text
H2 HEADERS:
  :status         200
  content-type    application/json
  content-length  9

H2 DATA (END_STREAM):
  {"id":42}

H3 HEADERS:
  :status         200
  content-type    application/json
  content-length  9

H3 DATA:
  {"id":42}
QUIC stream FIN
```

`content-length` hợp lệ nếu phù hợp với body thực. Với `HEAD` response và các status không có response content (`1xx`, `204`, `304`), còn các quy tắc Content-Length riêng cần được tôn trọng.

### 9.3. H1 `Transfer-Encoding` và `Content-Length` cùng xuất hiện là dấu hiệu nguy hiểm

Một message H1 mang đồng thời `Transfer-Encoding` và `Content-Length` có thể gây ambiguity/differential parsing giữa frontend/backend nếu xử lý sai. **Đừng tự chọn một field và âm thầm forward cả hai**.

Hệ thống nên áp dụng validation/framing precedence theo chuẩn và **từ chối hoặc chuẩn hóa an toàn** các cấu trúc đáng ngờ trước khi forward, đặc biệt ở ranh giới H1↔H2/H3 để tránh request smuggling.

## 10. `Upgrade` của HTTP/1.1 không được chuyển nguyên vào H2/H3

`Upgrade` là cơ chế HTTP/1.1 để đề xuất chuyển protocol theo quy tắc, với `Connection: Upgrade` ở message H1.

### 10.1. Một request nâng cấp WebSocket truyền thống

```http
GET /chat HTTP/1.1
Host: ws.example.test
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: <giá-trị-base64-hợp-lệ>

```

Đây là **minh họa cấu trúc**, không phải handshake đầy đủ để gửi ngay với placeholder. Khi được chấp nhận, WebSocket truyền thống dùng `101 Switching Protocols` ở HTTP/1.1.

### 10.2. HTTP/2/3 có mô hình phù hợp riêng

HTTP/2 và HTTP/3 không được dùng `Connection: Upgrade`/`Upgrade: websocket` như H1.1. WebSocket qua HTTP/2/3 khi được hỗ trợ có thể dựa trên **extended CONNECT** và protocol-specific negotiation (`:protocol=websocket` theo cơ chế hỗ trợ), không phải copy nguyên HTTP/1.1 GET/101 headers.

Để triển khai WebSocket đúng trên H2/H3, cần endpoint/client/proxy hỗ trợ protocol/tunnel mapping tương ứng. **Không tự thay `GET` thành `CONNECT` bằng string replace**; extended CONNECT có yêu cầu về pseudo-header, SETTINGS/capability và lifecycle.

### 10.3. HTTP/2 cleartext h2c qua H1 Upgrade

Một request H1 cleartext có thể chứa:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: Upgrade, HTTP2-Settings
Upgrade: h2c
HTTP2-Settings: <giá-trị-encoded-hợp-lệ>

```

Đó là cơ chế nâng cấp **từ H1 cleartext** khi cả hai bên hỗ trợ, không phải cách đưa `Upgrade: h2c` vào HTTP/2 HEADERS sau khi đã chuyển sang H2.

**HTTPS/TLS HTTP/2 bình thường thương lượng bằng ALPN `h2`; HTTP/3 dùng QUIC/TLS 1.3 ALPN `h3`**, không dùng HTTP/1.1 `Upgrade` header để biến TCP thành QUIC.

## 11. `Proxy-Connection` không phải field thay thế Connection ở HTTP/2

Một số HTTP/1.x client/proxy lịch sử từng dùng:

```http
Proxy-Connection: keep-alive
```

Đây **không phải field connection-control chuẩn của HTTP/2/3** và không phải shortcut “keep gateway alive”. Khi chuyển H1→H2/H3 cần loại bỏ thay vì đổi chữ hoa thường rồi forward:

```text
Sai trong HTTP/2:
  proxy-connection: keep-alive

Đúng:
  Không mang proxy-connection trong H2 HEADERS.
  Quản lý H2 connection/pool theo H2 stack/proxy config.
```

Với outbound H1, proxy có thể có **connection-policy riêng** cho hop ấy; cũng không nên copy `Proxy-Connection` từ client nếu nguồn không đáng tin.

## 12. `TE: trailers` là ngoại lệ phải hiểu chính xác

**`TE` và `Transfer-Encoding` là hai fields khác nhau.** H1.1 có `TE` để nói về transfer codings/trailers client sẵn sàng nhận. H2/H3 **không cho phép `TE` tùy ý**; ngoại lệ quan trọng: **request field `te: trailers`** có thể được gửi với giá trị **chỉ `trailers`**.

### 12.1. Ví dụ hợp lệ theo ngoại lệ

```text
HTTP/2 request field section:
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/reports/42
  te         trailers
```

```text
HTTP/3 request field section:
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/reports/42
  te         trailers
```

Điểm cần nhớ:

- Đây là **ngoại lệ cho request**, không phải giấy phép đưa các `Connection`/`Keep-Alive` fields trở lại.
- Giá trị phải đúng **`trailers`**, không trộn `gzip` hoặc các transfer coding khác.
- `te: trailers` **không tự tạo** trailing fields. Nó chỉ liên quan thông báo khả năng xử lý trailers theo semantics.
- Một proxy chuyển H1→H2/H3 có thể **phát sinh request `te: trailers` hợp lệ khi thích hợp**, nhưng không được copy vô điều kiện toàn bộ inbound `TE`/`Connection: TE`.

### 12.2. Ví dụ không hợp lệ khi đưa sang H2/H3

```text
Sai:
  te: gzip

Sai:
  te: trailers, gzip

Sai:
  transfer-encoding: chunked

Sai:
  connection: TE
```

### 12.3. Trường `Trailer` và actual trailing fields

`Trailer` (tên field) thông báo các field dự kiến xuất hiện ở trailer section trong một số thông điệp/cách dùng, nhưng **không đồng nghĩa `TE`** và cũng không phải HTTP/2 `END_STREAM`.

Trong HTTP/2, trailers được gửi qua **trailing HEADERS frame** (kết thúc stream theo quy tắc); trong HTTP/3, trailers là **trailing HEADERS frame trong request stream** trước QUIC stream FIN. Không gửi trailer bằng cách chèn một chunk `0` của H1 vào DATA frame.

### 12.4. Một ví dụ trailer chuyển đổi

HTTP/1.1 response (mô tả giản lược CRLF):

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Trailer: X-Checksum
Content-Type: text/plain

5
hello
0
X-Checksum: abc123

```

H2 response tương đương:

```text
HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

Trailing HEADERS (END_STREAM):
  x-checksum   abc123
```

H3 response tương đương:

```text
HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

Trailing HEADERS:
  x-checksum   abc123

QUIC stream FIN
```

**Không kết luận H2/H3 cấm trailers chỉ vì cấm `Transfer-Encoding: chunked`**. Chúng **cho phép trailers nhưng dùng framing riêng**.


## 13. Pseudo-headers và cú pháp tên field: không phải sao chép Host rồi thêm dấu hai chấm

HTTP/1.1 sử dụng **start line**:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

HTTP/2 và HTTP/3 sử dụng **pseudo-header fields** trong request field section:

```text
:method     GET
:scheme     https
:authority  api.example.test
:path       /v1/products/42?locale=vi
accept      application/json
```

Các pseudo-headers như `:method`, `:scheme`, `:authority`, `:path`, `:status` có **ngữ nghĩa và vị trí đặc biệt** trong H2/H3. Chúng không phải regular HTTP/1.1 headers có tên bắt đầu bằng dấu `:` để bạn tự thêm vào text message.

### 13.1. Pseudo-header xuất hiện ở đâu?

- Request H2/H3 thông thường: `:method`, `:scheme`, `:authority`, `:path` theo các yêu cầu tương ứng.
- Response H2/H3: `:status`.
- CONNECT có các quy tắc/pseudo-headers riêng; **không lấy quy tắc GET áp máy móc** cho CONNECT.
- Trailers **không được chứa pseudo-header fields**.
- Pseudo-headers phải đứng trước regular fields trong field section và không được có pseudo-header không được định nghĩa/đặt sai vị trí.
- Một HTTP/1.1 start line không được chuyển thành regular field `http-version: HTTP/1.1`.

### 13.2. `Host` so với `:authority`

Ở HTTP/1.1, `Host` truyền target authority theo quy tắc. Trong H2/H3, `:authority` là cơ chế chính cho authority của request.

```text
Request target:
  https://api.example.test:8443/v1/products/42

HTTP/1.1:
  GET /v1/products/42 HTTP/1.1
  Host: api.example.test:8443

H2/H3:
  :method     GET
  :scheme     https
  :authority  api.example.test:8443
  :path       /v1/products/42
```

Một proxy nên xác định **effective target URI/authority** bằng parser và protocol rules; nếu nhận cả `Host` và `:authority`, cần xử lý theo quy định và từ chối sự mâu thuẫn/không nhất quán thay vì chọn tùy tiện. Tránh tạo hai nguồn định tuyến khác nhau, ví dụ edge dựa vào `:authority` nhưng origin lại dựa vào `Host` do proxy forward sai.

### 13.3. Lowercase field names trong H2/H3

HTTP/1.1 field names **không phân biệt hoa/thường** ở mức semantics:

```http
Accept: application/json
aCcEpT-Language: vi
CONTENT-TYPE: application/json
```

Ở H2/H3, **regular field names phải được encode lowercase**:

```text
accept: application/json
accept-language: vi
content-type: application/json
```

Các tên chứa chữ hoa trong field section của H2/H3 có thể khiến message bị coi là **malformed**. Không đơn giản copy `Content-Type` đúng chữ hoa từ H1 thành H2 header-block.

**Chỉ chuẩn hóa tên field, không tự lower-case toàn bộ giá trị**. Ví dụ `Authorization: Bearer ABCxyz`, `ETag: "AbC-7"`, `Location` và identifiers trong values có các quy tắc riêng, có thể case-sensitive.

### 13.4. Giá trị nhiều dòng/duplicate fields

Một gateway phải biết những field nào có thể kết hợp bằng dấu phẩy và **những field không được kết hợp như vậy**. Ví dụ `Set-Cookie` không được gộp vô điều kiện thành một dòng phân tách dấu phẩy theo kiểu xử lý danh sách chung.

HTTP/2 cho phép biểu diễn `Cookie` qua nhiều cookie field lines nhằm hỗ trợ nén; khi chuyển sang H1, chúng có thể cần được ghép đúng bằng `"; "` theo quy tắc. Đây là **normalization có nghĩa**, không phải byte-copy.

## 14. Response status và reason phrase khác nhau

HTTP/1.1 response:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Vary: Accept-Language

```

HTTP/2 hoặc HTTP/3 field section:

```text
:status 304
etag "p42-v7"
vary Accept-Language
```

HTTP/2 và HTTP/3 **không có HTTP/1.x status line/reason phrase** ở wire format. Proxy có thể dựng status line khi forward H2/H3→H1, nhưng không forward một regular field tên `Reason-Phrase` để “giữ nguyên status line”.

Các semantics như **`304` không có content**, **`204` không có content**, **HEAD response không có body**, `206` partial content và `3xx Location` vẫn cần tuân thủ.

### 14.1. HTTP status không phải protocol-level connection event

- `200 OK`: response status, không bảo đảm connection H1 sẽ được reuse.
- `408 Request Timeout`: HTTP response nếu server tạo; không có nghĩa mỗi TCP idle close đều là `408`.
- `421 Misdirected Request`: HTTP response về target authority trên connection không phù hợp.
- `502 Bad Gateway` / `504 Gateway Timeout`: proxy có thể tạo response khi upstream gặp lỗi.
- HTTP/2 `GOAWAY` / `RST_STREAM`: **protocol frames**, không phải `5xx` status.
- QUIC `CONNECTION_CLOSE`: **transport event**, không phải HTTP status.

## 15. So sánh một HTTP response qua ba versions

Giả sử cùng tài nguyên:

```text
URL: https://api.example.test/v1/products/42
Method: GET
Client Accept: application/json
Representation: {"id":42}
ETag: "p42-v7"
```

### 15.1. HTTP/1.1 response dùng Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9
ETag: "p42-v7"
Cache-Control: public, max-age=60

{"id":42}
```

### 15.2. HTTP/2 response trên stream

```text
Stream 1 HEADERS:
  :status         200
  content-type    application/json
  content-length  9
  etag            "p42-v7"
  cache-control   public, max-age=60

Stream 1 DATA (END_STREAM):
  {"id":42}
```

### 15.3. HTTP/3 response trên QUIC request stream

```text
Request stream HEADERS:
  :status         200
  content-type    application/json
  content-length  9
  etag            "p42-v7"
  cache-control   public, max-age=60

Request stream DATA:
  {"id":42}

Request stream FIN
```

Ở cả ba, ứng dụng vẫn đọc `200`, content type JSON, ETag và cache directives giống nhau. **Điều khác** là H2/H3 framing và rules cho connection-specific fields. Nếu response H1 ban đầu có `Connection: close`, proxy H2/H3 **không forward field đó**; nó hoàn tất response trên stream, còn outbound connection có lifecycle riêng.

## 16. HTTP/1.1 request body khi qua proxy: không chỉ lọc header

Một request POST có body:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Transfer-Encoding: chunked

1A
{"productId":42,"count":1}
0

```

**Cảnh báo:** kích thước chunk hex trong ví dụ phải khớp chính xác bytes nếu dùng trên wire. Ở đây phần trình bày là minh họa trực quan; khi gửi thực tế, dùng HTTP stack tạo framing thay vì copy text thủ công. Mục tiêu là phân biệt body content với H1 framing.

Khi proxy chuyển H1→H2:

```text
H2 request stream:

HEADERS:
  :method       POST
  :scheme       https
  :authority    api.example.test
  :path         /v1/orders
  content-type  application/json

DATA (END_STREAM):
  {"productId":42,"count":1}
```

Proxy phải **decode đúng H1 message framing** rồi gửi content bytes qua H2 DATA, không gửi các chunk-size lines như một phần JSON body.

### 16.1. Nếu H1 content-length được dùng

Nếu H1 có `Content-Length` hợp lệ và proxy không biến đổi representation, nó có thể giữ độ dài phù hợp trong H2/H3. Nếu transform hoặc stream lại body mà length không được biết từ đầu, H2/H3 **có thể bỏ Content-Length** và kết thúc stream đúng protocol; không gửi `Transfer-Encoding: chunked` để thay thế.

### 16.2. H2/H3→H1: đôi khi phải tạo framing mới

Khi upstream là H2/H3 và downstream là H1:

- Xác định content length nếu biết chắc và được phép.
- Hoặc dùng `Transfer-Encoding: chunked` theo đúng HTTP/1.1 rules nếu cần streaming response body.
- Hoặc xử lý các trường hợp không body/close-delimited đúng chuẩn.
- Không copy thẳng H2/H3 `END_STREAM`/QUIC FIN như HTTP/1.1 header text.

Ví dụ gateway có thể nhận H2 response với DATA streaming và phát sinh H1 response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

Lúc này **`Transfer-Encoding` được gateway tự sinh cho outbound H1 hop**, không phải field “kế thừa nguyên xi” từ inbound H2.

### 16.3. Nội dung body có thể được biến đổi đúng ý định

Proxy có thể nén/giải nén/chuyển đổi body theo policy nếu đúng HTTP semantics. Khi làm vậy:

- `Content-Encoding` phải phản ánh representation thật.
- `Content-Length` phải đúng hoặc được bỏ theo quy tắc.
- Validators như `ETag` và digest metadata có thể phải cập nhật.
- `Vary` phải phản ánh content negotiation ảnh hưởng representation.
- `Content-Type` phải khớp media type.
- Không trộn lẫn H1 chunked framing với gzip body encoding.

## 17. Thuật toán khái niệm cho gateway H1→H2/H3

**Chuyển protocol là một công việc parse–validate–transform–serialize**, không phải một danh sách thay thế chuỗi đơn giản.

```mermaid
flowchart TD
    A["Nhận H1 request bytes"] --> B["Parse request line, fields, body framing"]
    B --> C{"H1 message hợp lệ, ranh giới rõ?"}
    C -->|"Không"| R["Reject/close theo policy; không forward mập mờ"]
    C -->|"Có"| D["Parse tất cả Connection options"]
    D --> E["Bỏ Connection và mọi nominated fields"]
    E --> F["Bỏ các field connection-specific khác"]
    F --> G["Xử lý TE; chỉ te: trailers nếu hợp lệ/cần"]
    G --> H["Xác định method/scheme/authority/path an toàn"]
    H --> I["Chuẩn hóa lowercase regular field names"]
    I --> J["Validate CL, body, trailers, authority và header limits"]
    J --> K["Tạo H2/H3 pseudo-headers + DATA + stream ending"]
    K --> L["Nhận response và chuyển về protocol của frontend"]
```

### 17.1. Một bảng hành động cụ thể

| H1 inbound | H2/H3 outbound | Vì sao |
| --- | --- | --- |
| `GET /p HTTP/1.1` | `:method GET`, `:path /p` | Method và target path trong pseudo-headers |
| `Host: api.example.test` | `:authority api.example.test` theo target URI | Không tạo authority mâu thuẫn |
| `Connection: keep-alive` | **Bỏ** | Cấm connection-specific |
| `Connection: X-Edge-Hop` | **Bỏ** `connection` và `x-edge-hop` | Nominated field chỉ dành cho inbound hop |
| `Keep-Alive: timeout=5` | **Bỏ** | H1 connection lifecycle |
| `Proxy-Connection: keep-alive` | **Bỏ** | Non-standard connection-specific |
| `Transfer-Encoding: chunked` | **Bỏ**; decode chunks→DATA | H2/H3 framing khác |
| `TE: gzip` | **Không forward vào H2/H3** | H2/H3 không cho phép value này |
| `TE: trailers` | Có thể sinh `te: trailers` **trong request** theo rule | Ngoại lệ chính xác |
| `Upgrade: h2c` | **Bỏ** | H1-specific protocol switch |
| `Accept: application/json` | `accept: application/json` | Preserve semantic value |
| `Content-Encoding: gzip` | `content-encoding: gzip` nếu body vẫn gzip | Representation coding vẫn có ý nghĩa |
| `Cache-Control: no-store` | `cache-control: no-store` | HTTP caching semantics không đổi |
| `If-None-Match: "p42-v7"` | `if-none-match: "p42-v7"` | Conditional GET semantics không đổi |
| `Cookie` / `Authorization` | Theo target origin/trust/credential policy | Bảo mật, không tự bỏ/copy mù quáng |

### 17.2. Mã giả minh họa nguyên tắc (không phải HTTP parser hoàn chỉnh)

```text
function convertHttp1ToHttp2(parsedMessage):
    assert validHttp1Framing(parsedMessage)
    assert unambiguousTargetAuthority(parsedMessage)

    hopNames = caseInsensitiveSet()
    for fieldValue in allValues(parsedMessage, "Connection"):
        hopNames += parseConnectionOptions(fieldValue)
    hopNames += {
        "connection",
        "keep-alive",
        "proxy-connection",
        "transfer-encoding",
        "upgrade"
    }

    outbound = emptyFieldSection()
    outbound.pseudo = derivePseudoHeadersFromValidatedTarget(parsedMessage)

    for field in parsedMessage.regularFields:
        if lowercase(field.name) in hopNames:
            continue

        if lowercase(field.name) == "te":
            # Chỉ sinh TE: trailers ở H2/H3 request nếu thật sự hợp lệ.
            continue

        outbound.add(lowercase(field.name), field.value)

    if requestSupportsAndNeedsTrailers(parsedMessage):
        outbound.add("te", "trailers")

    verifyContentLengthAndBodyConsistency(outbound, parsedMessage.body)
    verifyPseudoHeadersAndSecurityPolicy(outbound)
    sendH2HeadersDataTrailersAndEndStream(outbound, parsedMessage.body)
```

Đây **không phải code production**: không thể tự implement một HTTP parser/proxy an toàn từ mã giả này. Nhiều edge cases gồm duplicate fields, invalid characters, CONNECT, informational responses, trailers, flow control, backpressure, partial content, content transformations, cancellation và TLS/authority validation.

**Trong hệ thống thật, ưu tiên HTTP stack/proxy chuẩn đã được kiểm thử và cập nhật bảo mật**; sử dụng mã giả chỉ để hiểu thứ tự trách nhiệm.

## 18. Security: `Connection` nomination có thể bị lợi dụng thế nào?

Một client không đáng tin có thể gửi:

```http
GET /admin HTTP/1.1
Host: api.example.test
Connection: Authorization
Authorization: Bearer <token-mau>

```

Theo connection-options semantics, `Authorization` được **nominate hop-by-hop**, nên proxy tuân thủ có thể loại bỏ field này khi forward. Nếu một lớp phân quyền ở edge và một lớp ở origin hiểu khác nhau, có nguy cơ authorization context **không đồng nhất**.

Không suy rằng nominated `Authorization` là một “cách an toàn để bỏ auth”: request kiểu này cần **strict validation và policy của gateway**, nhất là ở ranh giới trust. Nếu không cho phép client tự định nghĩa hop-specific fields đối với những fields nhạy cảm, gateway có thể **từ chối** request đáng ngờ thay vì lặng lẽ gửi message đổi ngữ nghĩa.

### 18.1. Header stripping không đơn giản là “xóa Connection và xong”

Ví dụ:

```http
Connection: X-Gateway-Mode, Keep-Alive
X-Gateway-Mode: admin
Keep-Alive: timeout=10
```

Nếu proxy chỉ xóa hai fields literal `Connection` và `Keep-Alive` nhưng giữ `X-Gateway-Mode`, nó đã **làm lộ/đưa metadata chỉ-hop vào chặng sau**. Nếu backend nhầm `X-Gateway-Mode` là trusted routing/auth input, có nguy cơ bypass logic.

Quy tắc đúng: parse nominated names và loại các field tương ứng; đồng thời **strip/overwrite các trusted internal headers** ở ranh giới phía ngoài theo chính sách.

### 18.2. Request smuggling ở giao điểm H1↔H2/H3

Request smuggling thường dựa trên việc **hai parsers bất đồng về ranh giới message**. Ví dụ H1 request có `Content-Length` và `Transfer-Encoding` không được xử lý đồng nhất; frontend và backend có thể disagree nơi request body kết thúc.

Với H2→H1 conversion, nếu proxy **vừa tạo H1 `Transfer-Encoding: chunked` vừa giữ `Content-Length` mâu thuẫn**, hoặc chèn/giữ HTTP/1.1 connection-specific fields sai, request có thể bị phân tích khác nhau ở upstream.

**Biện pháp phòng vệ:**

1. Parse H1 framing đúng RFC; từ chối messages malformed/ambiguous.
2. Không forward conflicting length/transfer metadata.
3. Không cho phép H2/H3 connection-specific fields.
4. Validate pseudo-headers và effective authority; tránh `Host`/`:authority` mismatch.
5. Không biến untrusted newline/control characters thành HTTP/1.x header injection khi downgrade.
6. Giới hạn header size/count, body size, streams, trailers, request deadlines.
7. Không tự nối field lines theo cách phá rules của `Set-Cookie`/`Cookie`.
8. Tách trusted proxy metadata khỏi client-supplied values.
9. Kiểm thử **cả hai chiều chuyển đổi**, đặc biệt khi có CDN, gateway và application server khác vendor.
10. Cập nhật HTTP parser/proxy/library; tránh tự chế parser bằng split/string replacement.

Phần này là **kiến thức phòng thủ**. Không cần và không nên thử đưa payload mập mờ vào dịch vụ bên ngoài khi chưa có quyền kiểm thử.

### 18.3. `Host` / `:authority` mismatch: rủi ro định tuyến

Nếu edge route theo `:authority=api.example.test` nhưng origin H1 nhận `Host: admin.internal.example.test` vì proxy chuyển sai, cùng request có thể đi vào virtual host khác hoặc tạo cache poisoning/access-control issues.

Giải pháp: xác định target URI/authority hợp lệ ngay ở boundary, không tin hai giá trị mâu thuẫn và không forward những authority khác nhau cho mỗi hop một cách tình cờ.

### 18.4. Hop-by-hop field không phải cơ chế bảo mật dữ liệu

Sự hiện diện của `Connection` không thay TLS, auth hay encryption. Một proxy có thể log sensitive header trước khi strip; một application có thể tự thêm internal metadata vào outbound hop. Cần kiểm soát logging, RBAC và trust boundaries ngoài việc chuẩn hóa protocol.

## 19. Gateway lỗi vì sao khi nhận field bị cấm ở H2/H3?

Một HTTP/2/3 peer nhận request chứa connection-specific field có thể coi message **malformed** và áp dụng protocol error/stream handling theo quy tắc và implementation.

### 19.1. Không luôn có một HTTP status code

Có thể xảy ra:

- Thư viện client **từ chối tạo request** trước khi gửi.
- Gateway/parser **reject malformed request** và tạo HTTP `400` nếu có thể trả response.
- HTTP/2 stream bị reset bằng `RST_STREAM` (ví dụ protocol error tùy case/stack).
- HTTP/3 request stream bị reset hoặc connection bị đóng theo protocol error.
- Proxy phát sinh `502` khi upstream gửi malformed response hoặc protocol negotiation lỗi.
- Log `PROTOCOL_ERROR` / `HTTP_MESSAGE_ERROR` nhưng không có HTTP status đến application.

Không kết luận “header `Connection` trong HTTP/2 luôn tạo đúng status 400” hoặc “always HTTP 500”. Cần phân biệt **HTTP response** với **transport/protocol-level signal**.

### 19.2. Case-sensitive HTTP field parser là một dấu hiệu lỗi

HTTP/1.x field names case-insensitive, nhưng H2/H3 field names phải lowercase. Một custom bridge xử lý chỉ literal `Connection` mà bỏ `connection`/`CONNECTION` là không đúng. Một H2 client gửi uppercase field name cũng có thể làm message malformed.

### 19.3. Thông điệp malformed có thể không tới business controller

Nếu H2 parser reject field set trước khi routing, Spring controller có thể **không có log request**. Hãy tìm lỗi ở gateway/h2 connection logs thay vì sửa method handler `@GetMapping`.

## 20. Chiến lược kiểm thử gateway/chuyển phiên bản

Một bộ kiểm thử trong **môi trường do bạn sở hữu** nên có những nhánh sau:

| Trường hợp | H1 input | H2/H3 kỳ vọng |
| --- | --- | --- |
| Persistence bình thường | Không có `Connection` | Message chuyển hợp lệ; reuse theo outbound stack |
| Close option | `Connection: close` | Không xuất hiện `connection`; chỉ ảnh hưởng inbound hop |
| Keep-Alive extension | `Keep-Alive: timeout=5` | Không xuất hiện `keep-alive` |
| Legacy proxy | `Proxy-Connection: keep-alive` | Không xuất hiện `proxy-connection` |
| Nominated field | `Connection: X-Hop` và `X-Hop: v` | Cả hai không xuất hiện |
| Mixed case nomination | `Connection: x-HOP` và `X-Hop: v` | Loại bỏ case-insensitive |
| Chunked framing | `Transfer-Encoding: chunked` | Decode đúng body → DATA, không `transfer-encoding` |
| Content compression | `Content-Encoding: gzip` | Giữ nếu vẫn gzip; không nhầm thành Transfer-Encoding |
| TE exception | `TE: trailers` | Có thể sinh `te: trailers` trong request hợp lệ |
| TE invalid | `TE: gzip` | Không xuất hiện `te: gzip` |
| H1 Upgrade | `Upgrade: h2c` | Không copy nguyên Upgrade/HTTP2-Settings vào H2 |
| Redirect | `Location` trên `3xx` response | Giữ Location semantics; không gắn connection option |
| Caching | `ETag`/`Cache-Control`/`Vary` | Giữ đúng HTTP cache semantics |
| Authority | `Host` hợp lệ | `:authority` nhất quán với target |
| Malformed authority | Host/:authority contradiction | Reject/normalize theo strict protocol/security rules |
| Body length mismatch | CL/framing mâu thuẫn | Reject, không tạo smuggling-friendly outbound message |
| Trailers | H1 trailing fields | H2/H3 trailing HEADERS + stream ending |
| H2 response header forbidden | `connection: close` xuất hiện ở upstream | Malformed response xử lý theo protocol, không forward xuống |

### 20.1. Chỉ dùng protocol parser/trace của lab để quan sát

Một tool HTTP thông thường có thể **không cho phép** bạn cố tình gửi prohibited headers trên H2/H3; đó là tính năng phòng vệ hợp lý của client. Nếu kiểm thử negative cases, dùng harness/parser test được phép trong môi trường cô lập, không làm với dịch vụ của bên thứ ba.

### 20.2. So sánh nội dung, không chỉ HTTP status

Một gateway có thể trả status `200` nhưng **mất field cache hoặc cắt body** trong quá trình chuyển đổi. Kiểm tra:

- Request method/target URI đúng.
- Auth/credential scope không bị đổi.
- Chỉ các fields end-to-end phù hợp được giữ.
- Body bytes/content encoding đúng.
- Message hoàn chỉnh, trailers đúng.
- `Content-Length` và frame lengths nhất quán nếu được khai báo.
- Cache `ETag`/`Vary` và redirects đúng.
- Không có forbidden connection-specific fields ở H2/H3 hops.
- HTTP/1.1 hop tự tạo connection/framing fields hợp lệ khi cần.

## 21. HTTP/2/3 header compression không nén chung giữa các hops

HTTP/2 dùng **HPACK**, HTTP/3 dùng **QPACK** để nén field sections. Một proxy terminates H2 rồi mở H3 **không thể copy raw HPACK bytes vào H3**.

```mermaid
flowchart LR
    H1["H1 text fields"] --> PARSE["Parse/validate HTTP semantics"]
    H2["H2 HPACK field block"] --> DEC["HPACK decode"]
    H3["H3 QPACK field block"] --> DEQ["QPACK decode"]
    DEC --> PARSE
    DEQ --> PARSE
    PARSE --> SAFE["Canonical semantic field model\n+ hop filtering"]
    SAFE --> E2["Encode H2 via HPACK"]
    SAFE --> E3["Encode H3 via QPACK"]
    SAFE --> E1["Serialize H1 text fields/framing"]
```

- HPACK/QPACK dynamic tables là **per-connection compression state**; không phải HTTP response cache.
- Header field size limits/compression blocking có thể dẫn đến protocol errors; không sửa bằng `Connection: keep-alive`.
- `Content-Encoding: gzip`/`br` là body representation coding, không phải HPACK/QPACK.
- Khi H1→H2/H3, tên field phải lowercase theo protocol, và prohibited fields phải bị loại **trước khi encode**.

### 21.1. QPACK blocked field section khác connection keep-alive

HTTP/3 có thể phải đợi QPACK dynamic entries để decode một field section. Đây là vấn đề **header compression dependency/limits**, không phải một yêu cầu gửi lại `Keep-Alive` field. Chẩn đoán đúng tầng trước khi chỉnh timeout/flow control.

## 22. Lưu ý đặc biệt: CONNECT, tunnels và extended CONNECT

### 22.1. HTTP CONNECT cổ điển

HTTP `CONNECT` yêu cầu thiết lập một tunnel tới target authority theo semantics và protocol-specific rules. Một H1 CONNECT thành công có thể đổi ý nghĩa bytes sau response vì connection đã vào **tunnel mode**.

Khi chuyển sang H2/H3, CONNECT dùng pseudo-headers/stream tunneling theo quy tắc, không chỉ copy:

```http
CONNECT example.test:443 HTTP/1.1
Host: example.test:443

```

thành regular fields:

```text
Sai:
  method: CONNECT
  host: example.test:443
  connection: keep-alive
```

H2/H3 `CONNECT` và extended CONNECT có requirements khác request `GET` thông thường; `:authority` là quan trọng và `:scheme`/`:path` có điều kiện riêng theo loại CONNECT. **Dùng HTTP stack có hỗ trợ chuẩn**, không tự reconstruct tunnel bằng parser GET.

### 22.2. WebSocket over H2/H3

Nếu cả hai endpoints hỗ trợ WebSocket qua H2/H3 theo extension, việc thiết lập sử dụng **extended CONNECT** chứ không phải gửi `Upgrade: websocket` verbatim. Proxy cần map handshake semantics, lifecycle và frame tunneling tương ứng. Một implementation chỉ có WebSocket over H1 không tự động hỗ trợ H2/H3 bằng cách thay header names.

### 22.3. Khi nào nên pass-through TCP/TLS?

Nếu một L4 proxy **không terminate HTTP** mà chỉ forward encrypted TCP bytes, nó không có quyền/cách thức đơn giản sửa H1 headers bên trong TLS. Quy tắc hop-by-hop filtering của bài áp dụng khi **L7 intermediary parse và chuyển tiếp HTTP messages**. Phân biệt L4 pass-through với L7 gateway để biết ai chịu trách nhiệm sanitize fields.

## 23. Body streaming, backpressure và stream completion

Việc bỏ `Transfer-Encoding: chunked` khi chuyển H1→H2/H3 **không có nghĩa phải gom toàn bộ body vào RAM**. Gateway tốt có thể stream decoded content sang H2/H3 DATA frames với **bounded buffering/backpressure**.

### 23.1. Khi downstream chậm

```mermaid
sequenceDiagram
    participant C as Client H1
    participant G as Gateway H1-to-H2
    participant O as Origin H2

    C->>G: POST /upload chunked body
    G->>O: H2 HEADERS + DATA streaming
    Note over O: Flow-control window nhỏ / xử lý chậm
    O-->>G: WINDOW_UPDATE khi consume data
    Note over G: Dừng/giảm đọc H1 khi buffer đầy theo policy
    G->>O: Tiếp DATA khi có credit
    O-->>G: H2 :status=201 + END_STREAM
    G-->>C: H1 201 + response framing
```

Lưu ý: sơ đồ không biểu diễn đầy đủ duplex interleaving, response trước khi request body hoàn tất hay abort handling. Điều quan trọng là **framing translation và backpressure là các trách nhiệm khác nhau**; cả hai đều cần đúng.

### 23.2. Kết thúc stream khác kết thúc TCP/QUIC connection

- H1 response chunked có chunk kết thúc `0`; socket vẫn có thể giữ để reuse.
- H2 response gửi DATA/HEADERS với `END_STREAM`; H2 connection vẫn có thể phục vụ streams khác.
- H3 response hoàn tất ở QUIC request stream FIN; QUIC connection vẫn có thể mở.
- `Content-Length` (nếu có) phải tương ứng với body thực theo quy tắc.
- Việc nhận `:status=200` trước khi body FIN/END_STREAM **không tự bảo đảm transfer thành công**.

## 24. HTTP cache, Vary và 304 vẫn mang ý nghĩa như cũ

Khi gateway chuyển H1→H2/H3, `Cache-Control`, `ETag`, `Vary`, `If-None-Match` là **HTTP caching semantics**, không phải H1 connection-specific fields.

### 24.1. Conditional GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"
Accept-Language: vi

```

Gateway H2/H3 có thể chuyển thành:

```text
:method          GET
:scheme          https
:authority       api.example.test
:path            /v1/products/42
if-none-match    "p42-v7"
accept-language  vi
```

Nếu chưa thay đổi, origin trả:

```text
:status 304
etag "p42-v7"
vary Accept-Language
```

`304 Not Modified` không mang response body; cache có representation lưu phù hợp có thể tái sử dụng. **Không loại bỏ `ETag` chỉ vì H2 không có `Connection`.**

### 24.2. Cache HIT có thể không tạo upstream HTTP request

```mermaid
sequenceDiagram
    participant B as Browser H3
    participant E as CDN Cache
    participant O as Java Origin H1

    B->>E: H3 GET /products/42
    Note over E: Fresh cache HIT
    E-->>B: H3 :status=200 + DATA
    Note over O: Không có origin request lượt này
```

Không có hop edge→origin trong lượt HIT này để gán connection-related fields. DevTools Protocol vẫn có thể thấy h3 frontend nếu request đi tới CDN; browser memory cache HIT còn có thể **không gửi network request mới**.

### 24.3. Content negotiation và Vary

Nếu server trả PDF khi `Accept: application/pdf` và JSON khi `Accept: application/json`, cache phải phân biệt variants theo `Vary` phù hợp.

`Vary: Accept` là semantics của representation; H1/H2/H3 không làm biến mất content negotiation. Field này vẫn được encode hợp lệ ở H2/H3 nếu cần. `Content-Encoding: gzip`/`br` cũng cần phù hợp body và `Vary: Accept-Encoding` khi nội dung thay đổi theo coding.

## 25. Redirect và credentials không liên quan Connection header

Một HTTP redirect:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://files.example.test/download/42
Content-Length: 0

```

có thể được chuyển thành H2/H3 response field section:

```text
:status        308
location       https://files.example.test/download/42
content-length 0
```

Client theo redirect sẽ tạo **HTTP request mới** tới `Location`. Với `307`/`308`, method/body được giữ khi client tự theo theo semantics; `303` thường đổi sang GET trừ HEAD. Khi đổi origin, client cần áp dụng credential/cookie/Authorization forwarding policy.

**Không dùng `Connection: Upgrade` hoặc `Keep-Alive: timeout` để biểu diễn redirect.** `Alt-Svc` quảng bá alternative service cho cùng origin theo quy tắc, **không phải HTTP `3xx` redirect**.


## 26. Java 17 HttpClient: chọn H2, quan sát version, không tự đưa Connection header vào

`java.net.http.HttpClient` trong JDK 17 hỗ trợ HTTP/1.1 và HTTP/2. API chuẩn của JDK 17 **không có HTTP/3**; muốn H3 cần implementation/library/edge hỗ trợ QUIC riêng.

### 26.1. Ví dụ hoàn chỉnh: request hợp lệ, so sánh version và semantics

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpVersionAndFieldsDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Preferred = HTTP_2");
        System.out.println("Actual version = " + response.version());
        System.out.println("HTTP status = " + response.statusCode());
        System.out.println("Content-Type = " +
            response.headers().firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("ETag = " +
            response.headers().firstValue("ETag")
                .orElse("(absent)"));
        System.out.println("Alt-Svc = " +
            response.headers().firstValue("Alt-Svc")
                .orElse("(not advertised)"));
    }
}
```

Đoạn code:

- Dùng API công khai Java 17.
- Không cố thêm `Connection: keep-alive`, `Transfer-Encoding: chunked` hoặc `Upgrade` vào request builder.
- `Version.HTTP_2` là **preference**, không bảo đảm actual version luôn là H2; `response.version()` mới thể hiện version của transfer Java client.
- Không tự suy body JSON/caching/status từ preferred version.
- `Redirect.NEVER` giúp giữ nguyên một response `3xx` để tự phân tích `Location` nếu có.
- `BodyHandlers.ofString()` phù hợp JSON nhỏ; body lớn dùng streaming/file handler và release resources đúng cách.
- Hostname `api.example.test` là **giá trị minh họa**, không bảo đảm có server; thay bằng endpoint thực được phép kiểm thử.

### 26.2. Tránh tự thêm những field bị cấm

Ý tưởng sai:

```java
// Không phải cách bật H2 persistence; thư viện có thể chặn field bị hạn chế.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .header("Connection", "keep-alive")
    .GET();
```

Nhiều HTTP client implementations chủ động ngăn ứng dụng đặt những field bị hạn chế hoặc tự quản lý chúng khi chọn protocol. **Đừng tìm cách vượt rào bằng internal properties/reflection** để ép forbidden connection-specific fields vào H2/H3.

**HTTP client có trách nhiệm serialize request đúng protocol; lập trình viên điều khiển HTTP semantics, not raw connection header hacks.**

### 26.3. Đừng nhầm “không gửi Connection header” với “không có connection”

`HttpClient.sendAsync` có thể multiplex H2 requests trên một TCP/TLS connection; Java connection pool vẫn có lifecycle/idle policy. Việc không có regular field `Connection` không chứng minh TCP/TLS connections chưa được giữ/reuse.

## 27. Java minh họa: loại nominated fields ở mức dữ liệu đã parse

Đoạn sau chỉ dùng để **hiểu quy tắc về names**. Đầu vào được giả định là **các field names/values đã qua một HTTP/1.1 parser đáng tin và validated**; nó **không** xử lý raw HTTP bytes, folded lines, duplicate length, invalid tokens, request smuggling hay pseudo-headers. **Không dùng đoạn này làm reverse proxy production.**

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class HopByHopFieldPolicyDemo {
    record Field(String name, String value) {}

    private static String key(String name) {
        return name.toLowerCase(Locale.ROOT);
    }

    static List<Field> stripHopFields(
            List<Field> alreadyParsedAndValidatedFields) {

        Set<String> remove = new HashSet<>(Set.of(
            "connection",
            "keep-alive",
            "proxy-connection",
            "transfer-encoding",
            "upgrade",
            "te"
        ));

        // Mô phỏng khai báo Connection options trên inbound H1.
        for (Field f : alreadyParsedAndValidatedFields) {
            if (key(f.name()).equals("connection")) {
                for (String token : f.value().split(",")) {
                    remove.add(key(token.trim()));
                }
            }
        }

        List<Field> outbound = new ArrayList<>();
        for (Field f : alreadyParsedAndValidatedFields) {
            String name = key(f.name());
            if (!remove.contains(name)) {
                outbound.add(new Field(name, f.value()));
            }
        }

        // TE: trailers (nếu muốn và hợp lệ) phải sinh riêng
        // theo quy tắc của target H2/H3 request.
        return outbound;
    }

    public static void main(String[] args) {
        List<Field> inbound = List.of(
            new Field("Connection", "keep-alive, X-Edge-Hop"),
            new Field("Keep-Alive", "timeout=5"),
            new Field("X-Edge-Hop", "only-this-hop"),
            new Field("Accept", "application/json"),
            new Field("ETag", "\"p42-v7\"")
        );

        for (Field f : stripHopFields(inbound)) {
            System.out.println(f.name() + ": " + f.value());
        }
    }
}
```

Trong ví dụ, output còn `accept` và `etag` (giá trị giữ nguyên), không còn `connection`/`keep-alive`/`x-edge-hop`.

**Giới hạn rất quan trọng:**

1. `String.split(",")` chỉ nhằm minh họa `Connection` option list sau khi đã parse/validate; một proxy thật phải tuân thủ HTTP field parsing và field combination rules đầy đủ.
2. Code không xác minh token grammar, CRLF, Content-Length, Transfer-Encoding conflicts, Host/:authority hay framing.
3. Code cố tình xóa `te` để tránh tạo ra H2/H3 value sai; **ngoại lệ `te: trailers` phải được quyết định và sinh riêng** khi hợp lệ.
4. Code không xây dựng H2/H3 pseudo-headers, không truyền DATA/stream và không xử lý CONNECT/trailers.
5. Một H1 inbound field bị `Connection` nominate có thể là field nhạy cảm; trong production có thể cần **reject** chứ không chỉ strip theo một policy đơn giản.
6. `ETag` trong request demo chỉ là một field minh họa tên/value, không có nghĩa GET bình thường cần tự gửi `ETag`; validator thông dụng của conditional GET là `If-None-Match`.

### 27.1. Sửa quy trình ý tưởng cho production

Một proxy thực cần:

1. Dùng HTTP parser/framework đã được cập nhật.
2. Validate request target, Host và authority, có allowlist routes/origins.
3. Áp strict field-name/token validation, duplicate field semantics.
4. Xử lý H1 framing chính xác, rejecting ambiguous requests.
5. Strip hop-specific fields, bao gồm Connection-nominated names.
6. Tạo pseudo-headers, lower-case field names và encode H2/H3 bằng library.
7. Xử lý `TE: trailers` exception đúng phía request.
8. Streaming body và trailers có bounded buffering/backpressure.
9. Áp auth, privacy, cache, redirect, retry rules.
10. Quan sát protocol/logs per-hop và log rejected messages có redaction.

## 28. Ví dụ proxy Java phía origin: getProtocol không tiết lộ protocol của browser

Một Spring MVC controller nằm sau reverse proxy có thể thấy HTTP/1.1 dù browser dùng HTTP/3.

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OriginHttpProtocolDiagnostics {
    @GetMapping("/internal/diag/http")
    Map<String, String> diagnostic(HttpServletRequest request) {
        return Map.of(
            "inboundProtocol", request.getProtocol(),
            "schemeHere", request.getScheme()
        );
    }
}
```

**Chỉ bật endpoint chẩn đoán có kiểm soát truy cập**, vì có thể tiết lộ topology. Chú ý:

- `request.getProtocol()` là version **inbound tại Servlet container**, không phải browser→CDN version.
- `request.getScheme()` phản ánh connector hoặc trusted forwarded metadata nếu có cấu hình; không chứng minh ALPN browser `h3`.
- Một proxy H3→H2→H1 không chuyển `Connection` header H1 qua H3; nó reserialize từng hop.
- `Forwarded`/`X-Forwarded-Proto` có thể bị client giả mạo nếu gateway không strip/overwrite đúng trust policy.

## 29. curl: so sánh H1.1, H2, H3 và header thực

### 29.1. Kiểm tra binary

```bash
curl --version
```

Đảm bảo build có **HTTP2** và, nếu muốn thử h3, **HTTP3/QUIC**. Một lỗi `--http3-only unsupported` của binary không chứng minh server thiếu H3.

### 29.2. Quan sát một request qua từng phiên bản

```bash
# api.example.test là hostname minh họa; thay bằng lab endpoint thật.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ khi curl có HTTP3/QUIC:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

Đọc **version thực tế**, không chỉ flag:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

`%{http_version}` nói về **transfer curl→network endpoint**, không phải toàn chuỗi CDN→gateway→origin.

### 29.3. Kiểm thử `Connection: close` chỉ trên H1 lab

```bash
curl --verbose --http1.1 \
  -H 'Connection: close' \
  'http://127.0.0.1:8080/health'
```

Đây là HTTP/1.x connection option. Nó **không phải** TCP `SO_KEEPALIVE` và **không** là cách yêu cầu H2/H3 GOAWAY.

### 29.4. Đừng cố gửi malformed H2/H3 requests vào production

Ví dụ:

```bash
# Không nên dùng làm test vào server không thuộc quyền kiểm soát:
curl --http2 -H 'Connection: keep-alive' \
  'https://api.example.test/v1/products/42'
```

Một số curl/TLS/HTTP stacks sẽ từ chối, loại bỏ hoặc xử lý khác các prohibited fields; không suy trường thực đi trên H2 wire chỉ từ flag `-H`. Nếu cần negative testing, dùng **lab có quyền**, ghi logs của decoder và xác nhận đúng protocol. **Không khuyến khích bypass header validation**.

### 29.5. Kiểm tra request/response headers bằng DevTools

Trong browser DevTools Network:

1. Bật cột Protocol/Version để biết `http/1.1`/`h2`/`h3`.
2. Xem response status, headers, body, timing và cache source.
3. Nhìn `Alt-Svc` như advertised alternative, **không phải actual version**.
4. Xem Location khi redirect, ETag/Cache-Control khi revalidation.
5. Đối chiếu CDN/gateway logs để biết upstream protocol và header normalization.
6. Nếu response từ cache local/Service Worker, có thể không có network request mới.

DevTools có thể trình bày headers theo dạng dễ đọc, **không phải raw HPACK/QPACK bytes**. Đừng lấy formatting của UI làm bằng chứng field line thực được gửi có chữ hoa hay không.

### 29.6. H2/H3 tools có thể cấm tự đặt header connection-specific

Đây là hành vi đúng của client stack. Nó bảo vệ ứng dụng khỏi tạo malformed requests. Nếu business code cần điều chỉnh connection reuse/lifetime, hãy dùng **client/server connection manager, HTTP/2 SETTINGS/GOAWAY, QUIC transport options và timeout policy**, thay vì ép regular headers.

## 30. Quan sát ở gateway: per-hop, per-protocol, per-request

Một cấu trúc log khái niệm:

```text
trace_id: 1a2b... (rút gọn)

edge:
  inbound_http_version: HTTP/3
  inbound_alpn: h3
  inbound_transport: QUIC/UDP
  cache_status: MISS
  upstream_http_version: HTTP/2
  forwarded_connection_fields: none

gateway:
  inbound_http_version: HTTP/2
  inbound_alpn: h2
  outbound_http_version: HTTP/1.1
  outbound_connection_option: keep-alive (nếu được dùng)
  outbound_framing: Content-Length

origin:
  inbound_http_version: HTTP/1.1
  route: GET /v1/products/42
  response_status: 200
```

Những tên field là **đề xuất thiết kế logs**, không phải biến cấu hình chuẩn của Nginx/Envoy/Apache/Spring.

### 30.1. Khi log báo HTTP/2 nhưng thấy chữ “Connection”

Có ít nhất bốn khả năng:

1. “connection” là **log metric/event name**, không phải HTTP field.
2. Proxy log đang ghi **inbound H1 header** trong khi downstream H2 đã được normalize.
3. Middleware “pretty-print” tái tạo header list từ model nội bộ, không phải raw H2 field section.
4. Client/proxy thực sự phát sinh **malformed H2 field** — cần kiểm tra H2 decoder/trace để xác nhận.

Không kết luận vi phạm H2 chỉ từ một chuỗi `connection` xuất hiện đâu đó trong log.

### 30.2. Khi không có origin request

- CDN cache HIT có thể chặn upstream hoàn toàn.
- H2/H3 parser có thể reject malformed headers trước business routing.
- Pool acquire/connect failure có thể khiến request chưa tới origin.
- Redirect có thể chuyển sang origin khác.
- Gateway WAF/auth có thể chặn và tự tạo status.

Nếu origin không log request, hãy tìm ở **frontend edge/gateway** và xem có HTTP status nào thực sự được gửi không.

### 30.3. Metrics hữu ích

| Nhóm | Cần đo |
| --- | --- |
| HTTP version | Inbound/outbound per hop, ALPN negotiated |
| Protocol errors | H2 malformed fields, RST_STREAM, GOAWAY; H3 stream/connection errors |
| Header sanitation | Số field bị strip, Connection-nominated token counts, rejects |
| Security | Host/:authority mismatch, CL/TE ambiguity, invalid field names |
| Framing | Body bytes expected/received, truncated transfers, trailer counts |
| Performance | Header parsing, HPACK/QPACK overhead, flow stalls, p95/p99 |
| Cache/redirect | HIT/MISS, ETag/304, Location chains |
| Reliability | Gateway 400/421/502/504, retries, idempotency-key outcomes |
| Capacity | Active connections/streams, stream credits, queue wait |
| Privacy | Redaction of Authorization/Cookie/query/tracing |

**Không log raw Authorization/cookies hoặc request bodies chứa PII** để kiểm tra một lỗi protocol thông thường.

## 31. Sai lầm thường gặp khi học hoặc viết gateway

- **“HTTP/2 không có connection.”** Sai. Nó có connection TCP/TLS, chỉ không dùng `Connection` field theo H1.
- **“HTTP/3 không có kết nối vì chạy UDP.”** Sai. QUIC là connection-oriented transport trên UDP.
- **“HTTP/1.1 cần `Connection: keep-alive` để reuse.”** Sai, H1.1 persistent mặc định khi phù hợp.
- **“H2 chỉ cần lowercase `Connection` thành `connection`.”** Sai, field bị cấm.
- **“Chỉ cần xóa `Connection` rồi giữ mọi field khác.”** Sai, phải xóa **nominated fields** và các connection-specific fields khác.
- **“`Connection: X-Hop` không liên quan field `X-Hop`.”** Sai, nó đánh dấu `X-Hop` chỉ dành cho hop.
- **“Tên field H1 phân biệt hoa/thường.”** Sai, field names case-insensitive.
- **“H2/H3 cho phép uppercase header field name như H1.”** Sai.
- **“Giá trị Authorization/ETag nên lowercase theo field names.”** Sai.
- **“`Keep-Alive: timeout=30` bắt H3 QUIC giữ connection 30 giây.”** Sai.
- **“`Proxy-Connection` là chuẩn thay thế `Connection` trong H2.”** Sai.
- **“H2 có `Transfer-Encoding: chunked` vì cũng có DATA.”** Sai.
- **“Chunk boundaries tương đương JSON records.”** Sai.
- **“`Content-Encoding: gzip` bị cấm như `Transfer-Encoding`.”** Sai.
- **“`Content-Length` luôn bị cấm trong H2/H3.”** Sai.
- **“`Content-Length` và DATA bytes mismatch không quan trọng vì đã có stream end.”** Sai, message có thể malformed.
- **“H2 stream kết thúc khi TCP connection đóng.”** Sai, `END_STREAM` là signal stream.
- **“H3 request kết thúc bằng H1 chunk `0`.”** Sai, QUIC stream FIN.
- **“H2/H3 cấm trailers vì cấm chunked.”** Sai, trailing HEADERS vẫn tồn tại.
- **“`TE: gzip` hợp lệ trong H2 vì HTTP/1.1 cho phép TE.”** Sai.
- **“Ngoại lệ `te: trailers` cho phép mọi `TE` values.”** Sai.
- **“`te: trailers` tự gửi trailing headers.”** Sai, chỉ là thông báo hỗ trợ.
- **“`Trailer`, `TE` và `Transfer-Encoding` cùng một field.”** Sai.
- **“HTTP/2 gửi nguyên GET line/Host rồi thêm pseudo-headers.”** Sai.
- **“Host và :authority khác nhau có thể chọn tùy ý theo proxy.”** Sai, cần strict consistency.
- **“`:status=200` là H1 response status line.”** Sai.
- **“`Upgrade: h2c` trong H2 HEADERS bật h2.”** Sai.
- **“`Upgrade: websocket` nguyên xi là WebSocket over H3.”** Sai.
- **“Chỉ đổi GET→CONNECT là đủ cho extended CONNECT.”** Sai.
- **“H2/H3 dùng TCP keepalive header.”** Sai, HTTP/3 không TCP; H2 quản lý connection riêng.
- **“`GOAWAY` là HTTP `503`.”** Sai, protocol control signal.
- **“HPACK và QPACK nén response JSON body.”** Sai, nén header fields.
- **“Raw HPACK bytes có thể copy sang QPACK.”** Sai, khác codec/state.
- **“Alt-Svc là Connection header.”** Sai, nó quảng bá alternative service.
- **“`Cache-Control: max-age` là keepalive timeout.”** Sai.
- **“`304` có body cần chunked framing.”** Sai, 304 không có response content.
- **“Gặp malformed H2 luôn nhận HTTP 400.”** Không bắt buộc, có thể là stream/connection error.
- **“Một proxy hợp lệ chỉ cần thay thế header strings.”** Sai, phải parse/framing/validate/encode.
- **“Origin không log request chứng minh controller bug.”** Sai, request có thể bị chặn trước origin.
- **“Có HTTP 200 headers nghĩa là body complete.”** Sai.
- **“Sau lỗi chuyển H2→H1 cứ retry POST là an toàn.”** Sai, có thể side effect đã commit.

## 32. Playbook chẩn đoán 15 bước

1. **Xác định protocol thực** của hop lỗi: H1, H2 hay H3; đừng chỉ dựa trên URL `https`.
2. **Vẽ topology**: browser→CDN→gateway→origin, L4 pass-through hay L7 terminate.
3. **Thu request/response status** và kiểm tra có HTTP response thật không.
4. **Xem H1 inbound raw/framing (có quyền)**: `Connection`, nominated names, `Keep-Alive`, `Transfer-Encoding`, `TE`, `Upgrade`.
5. **Xác nhận outbound H2/H3 field set** từ decoder/traces: không có forbidden fields, lowercase names và pseudo-headers đúng.
6. **Kiểm tra exception**: nếu có `te`, giá trị chỉ `trailers` và thuộc request hợp lệ.
7. **Kiểm tra body framing**: CL, chunked decoding, DATA frames, END_STREAM/FIN.
8. **Kiểm tra trailers**: trailing HEADERS, pseudo-header prohibition, end-of-message.
9. **Kiểm tra authority**: Host/:authority/target URL nhất quán; không có routing ambiguity.
10. **Kiểm tra header normalization**: duplicate fields, Cookie/Set-Cookie rules và giá trị case-sensitive.
11. **Kiểm tra CONNECT/Upgrade**: có đang dùng protocol transition/tunnel được hỗ trợ thực không?
12. **Kiểm tra cache/redirect/content negotiation**: ETag/304/Vary/Location/Accept có được giữ đúng không?
13. **Phân biệt protocol errors với HTTP errors**: RST_STREAM/QUIC close khác `400`/`502`.
14. **Xác minh request đã được gửi tới origin chưa**, đặc biệt trước khi retry POST/PUT/PATCH.
15. **Kiểm thử lại trên lab có kiểm soát**, đo status, body integrity, per-hop protocol và rejected malformed cases; không sửa bằng cách forward thêm Connection header.

### 32.1. Decision tree

```mermaid
flowchart TD
    A["Request H1↔H2/H3 lỗi hoặc header mất"] --> B{"Có L7 protocol translation không?"}
    B -->|"Không, L4 pass-through"| L["Kiểm tra endpoint TLS/ALPN và HTTP parser trực tiếp"]
    B -->|"Có"| C{"Outbound H2/H3 có Connection-specific fields?"}
    C -->|"Có"| D["Malformed field: sửa strip/normalization"]
    C -->|"Không"| E{"Pseudo-headers, authority và casing hợp lệ?"}
    E -->|"Không"| F["Sửa target/field mapping"]
    E -->|"Có"| G{"Body framing, length, trailers khớp?"}
    G -->|"Không"| H["Sửa H1 chunked/CL↔DATA/END_STREAM/FIN"]
    G -->|"Có"| I["Điều tra stream reset, TLS/QUIC, cache/redirect, auth, origin"]
    D --> J["Kiểm thử lại có log per-hop"]
    F --> J
    H --> J
    I --> J
```

## 33. Bài tập tự kiểm tra

**Tình huống A.** HTTP/1.1 client không gửi `Connection: keep-alive` nhưng response body được framing đúng. Có thể tái sử dụng connection không?

**Tình huống B.** Proxy nhận `Connection: keep-alive, X-Hop` và `X-Hop: test`. Khi forward H2, cần bỏ những field nào?

**Tình huống C.** Proxy xóa `Connection` nhưng giữ `X-Hop` do client đã nominate. Lỗi ở đâu?

**Tình huống D.** HTTP/1.1 request có `Connection: close`. Gateway H2→origin có bắt buộc đóng H2 connection upstream không?

**Tình huống E.** Gateway đưa `connection: close` (lowercase) vào H2 HEADERS. Đó có hợp lệ không?

**Tình huống F.** H2 request chứa `Keep-Alive: timeout=20`. Có phải chỉ cần viết lowercase `keep-alive` là đúng?

**Tình huống G.** H2 request chứa `proxy-connection: keep-alive`. Xử lý thế nào?

**Tình huống H.** HTTP/1.1 response dùng `Transfer-Encoding: chunked`. Proxy H1→H2 cần làm gì với body/chunk delimiters?

**Tình huống I.** Proxy forward `transfer-encoding: chunked` vào H3 response. Tại sao không hợp lệ?

**Tình huống J.** H1 response dùng cả `Content-Encoding: gzip` và `Transfer-Encoding: chunked`. Khi chuyển sang H2 không transform representation, giữ field nào?

**Tình huống K.** Một H2 response có `content-length: 9` và DATA body `{"id":42}`. Có thể hợp lệ không?

**Tình huống L.** H2 response khai báo `content-length: 9` nhưng thực gửi 7 bytes. Có thể coi không sao vì END_STREAM đã đóng?

**Tình huống M.** H2 response truyền DATA cuối với END_STREAM. Có cần đóng TCP connection để kết thúc HTTP response không?

**Tình huống N.** H3 response truyền DATA rồi QUIC stream FIN. Có cần gửi chunk cuối `0` của H1 không?

**Tình huống O.** H2 request `te: trailers` có thể hợp lệ không? Còn `te: gzip`?

**Tình huống P.** H2 response có regular field `te: trailers`. Có được áp ngoại lệ giống request không?

**Tình huống Q.** `TE: trailers` có tự bảo đảm server sẽ gửi trailing headers không?

**Tình huống R.** H1 response có trailer `X-Checksum`; H2 response nên biểu diễn trailing field như thế nào?

**Tình huống S.** HTTP/1.1 `GET /p HTTP/1.1` + Host chuyển H2. Những pseudo-header fields cần gì cho request GET HTTPS thông thường?

**Tình huống T.** H2 HEADERS có field name `Content-Type` viết hoa. Có phù hợp protocol không?

**Tình huống U.** Khi lowercase field names, có nên lowercase luôn `ETag: "AbC"` value?

**Tình huống V.** Edge H2 route theo `:authority=api.example.test` nhưng upstream H1 nhận Host khác. Rủi ro gì?

**Tình huống W.** H2 response có `:status 304`. Có HTTP/1.1 reason phrase và response body không?

**Tình huống X.** H1 server trả `Connection: close` sau `200`. Khi proxy chuyển response H2 downstream, có cần gửi `connection: close`?

**Tình huống Y.** H1 request `Upgrade: h2c` được proxy forward nguyên vào một H2 request. Có đúng không?

**Tình huống Z.** WebSocket truyền thống H1 gửi `Upgrade: websocket`. HTTP/2/3 có thể dùng y hệt request này không?

**Tình huống AA.** Java 17 HttpClient được cấu hình Version.HTTP_2; response.version() là HTTP_1_1. Version thực là gì?

**Tình huống AB.** Java client library không cho tự đặt `Connection` field. Đó có nhất thiết là bug không?

**Tình huống AC.** Một H2 request malformed bị RST_STREAM trước khi có status. Có HTTP status `400` bắt buộc không?

**Tình huống AD.** Một H1 request có cả `Transfer-Encoding` và `Content-Length` đáng ngờ. Proxy nên tránh kiểu xử lý nào?

**Tình huống AE.** `Connection: Authorization` đến từ client không đáng tin. Vì sao cần policy nghiêm ngặt thay vì chỉ copy/strip lỏng lẻo?

**Tình huống AF.** Một field `Proxy-Authorization` từ client tới proxy có thể forward nguyên đến origin không?

**Tình huống AG.** HTTP/2 HPACK field block có thể copy raw sang HTTP/3 QPACK stream không?

**Tình huống AH.** `Content-Encoding: br` dùng để nén dữ liệu gì? Có bị cấm cùng `Transfer-Encoding` không?

**Tình huống AI.** CDN cache HIT trả response H3. Origin H1 có nhận request lượt đó không?

**Tình huống AJ.** HTTP conditional GET có `If-None-Match` và response `304`. Khi proxy H1→H2 có cần xóa ETag/Vary vì “header H1” không?

**Tình huống AK.** HTTP redirect `308 Location` có phải cách giữ HTTP/2 connection sống không?

**Tình huống AL.** `Alt-Svc: h3=":443"` có nghĩa request hiện tại đã dùng H3 không?

**Tình huống AM.** Browser báo H3, gateway H2, Java origin H1. Có thể cùng đúng không?

**Tình huống AN.** Proxy nhận HTTP `200` headers nhưng upstream reset giữa body. Có nên đánh dấu response đã hoàn tất không?

**Tình huống AO.** POST tạo đơn đã tới origin và commit, nhưng response mất do protocol error. Có nên retry ngay không idempotency không?

**Tình huống AP.** HTTP/1.1 proxy nhận `Connection: X-Trace-Hop`. H2 outbound có được giữ `x-trace-hop` nếu field này trông không nguy hiểm?

### Gợi ý đáp án

1. **A:** Có thể. H1.1 persistent mặc định khi framing/policy cho phép.
2. **B:** Bỏ `Connection`, `Keep-Alive` nếu có, và `X-Hop` được nominate; không sinh các field ấy trong H2.
3. **C:** Không loại bỏ named hop-by-hop field, có thể rò metadata và vi phạm H1 intermediary semantics.
4. **D:** Không. `close` chỉ điều khiển inbound H1 hop; H2 upstream lifecycle độc lập.
5. **E:** Không. Lowercase không làm field `Connection` hợp lệ trên H2.
6. **F:** Không. `Keep-Alive` connection-specific bị cấm trong H2.
7. **G:** Không được forward; `Proxy-Connection` non-standard/connection-specific.
8. **H:** Parse chunked framing, gửi content bytes qua H2 DATA và kết thúc stream đúng.
9. **I:** H3 không dùng H1 chunked; message dùng DATA + QUIC stream FIN.
10. **J:** Có thể giữ `content-encoding: gzip` nếu compressed body không đổi; bỏ `transfer-encoding: chunked`.
11. **K:** Có. Body `{"id":42}` dài 9 bytes khi ASCII và khớp length.
12. **L:** Không. Content-length mismatch có thể khiến message malformed/transfer failure.
13. **M:** Không. END_STREAM kết thúc stream, connection vẫn có thể multiplex streams khác.
14. **N:** Không. QUIC stream FIN thay mechanism kết thúc H1 chunked ở H3.
15. **O:** `te: trailers` có thể hợp lệ **trong request**; `te: gzip` không hợp lệ.
16. **P:** Không dùng ngoại lệ request cho response.
17. **Q:** Không. Nó thể hiện khả năng nhận trailers, không buộc peer gửi.
18. **R:** Dùng trailing HEADERS frame với `x-checksum` trước END_STREAM.
19. **S:** `:method GET`, `:scheme https`, `:authority` và `:path` hợp lệ.
20. **T:** Không. H2/H3 yêu cầu lowercase regular field names.
21. **U:** Không. Values có semantics/case rules riêng; phải giữ ETag phù hợp.
22. **V:** Host/:authority routing mismatch, cache poisoning hoặc auth/virtual-host issues.
23. **W:** H2 có `:status 304`, không có H1 reason phrase, 304 không có response content.
24. **X:** Không. Bỏ field này; H2 downstream connection riêng.
25. **Y:** Không. H1 h2c Upgrade là cơ chế khác, không forward vào H2 field section.
26. **Z:** Không. H2/H3 cần extended CONNECT/capability mapping khi hỗ trợ.
27. **AA:** HTTP/1.1 thực ở Java client transfer.
28. **AB:** Không. HTTP stack có thể bảo vệ protocol correctness bằng restricted headers.
29. **AC:** Không bắt buộc. Có thể là protocol-level reset, không HTTP response status.
30. **AD:** Không forward CL/TE ambiguity hoặc dựa vào string split đơn giản; parse/reject theo chuẩn.
31. **AE:** Nó có thể làm auth context không nhất quán giữa hops; validate/reject theo security policy.
32. **AF:** Không tự forward tới origin; đó là proxy authentication scope.
33. **AG:** Không. HPACK và QPACK là khác codec/compression state, phải decode/encode.
34. **AH:** Representation/body coding; không bị cấm chỉ vì H2/H3 cấm Transfer-Encoding.
35. **AI:** Không nhất thiết. Cache HIT có thể không có upstream origin request.
36. **AJ:** Không. ETag/Vary/If-None-Match là HTTP cache semantics hợp lệ.
37. **AK:** Không. 308 là HTTP redirect với Location, không phải connection control.
38. **AL:** Không. Alt-Svc chỉ quảng bá alternative, actual cần đo.
39. **AM:** Có. Protocol là thuộc tính từng hop qua L7 proxies.
40. **AN:** Không. Body chưa hoàn chỉnh, cần kiểm tra stream termination/integrity.
41. **AO:** Không. POST có thể không idempotent; cần idempotency key/đối soát.
42. **AP:** Không. Nominated field phải bị loại, dù tên field nhìn vô hại.

## 34. Tài liệu quy chuẩn để đối chiếu

| Chuẩn | Phạm vi liên quan |
| --- | --- |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | HTTP fields, connection options, methods/status, content, target URI và intermediaries |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | H1 message framing, chunked, persistent connections, `Connection` |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | Connection-specific field prohibition, pseudo-headers, framing, `TE: trailers`, HPACK |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | Request stream, header field restrictions, QPACK/QUIC framing, trailers |
| [RFC 7838 — Alt-Svc](https://www.rfc-editor.org/rfc/rfc7838) | Alternative services discovery, không phải Connection option |
| [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) | QUIC streams, FIN, idle timeout, transport control |
| [RFC 8441 — WebSocket over HTTP/2](https://www.rfc-editor.org/rfc/rfc8441) | Extended CONNECT thay cho WebSocket H1 Upgrade khi được hỗ trợ |
| [RFC 9220 — WebSocket over HTTP/3](https://www.rfc-editor.org/rfc/rfc9220) | Extended CONNECT WebSocket ở H3 khi được hỗ trợ |

Các URL trên là điểm tham chiếu chuẩn; cấu hình cụ thể của proxy, client, server và sự hỗ trợ HTTP/2/3 phải kiểm tra theo **version triển khai**. Một danh sách “header fields cần strip” trong tài liệu vendor không thay thế việc parse/validate HTTP semantics đúng chuẩn.

---

**Ghi nhớ:** **HTTP/1.1 dùng `Connection` và các trường liên quan để kiểm soát hop hiện tại**, trong khi HTTP/2 và HTTP/3 quản lý connections/streams bằng **framing và control protocol riêng**. Vì vậy **không chuyển nguyên** `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade` hay **bất cứ field nào được inbound `Connection` nominate** sang H2/H3. Ngoại lệ cần biết là **request `te: trailers` có giá trị đúng `trailers`**; còn trailers thật được truyền bằng trailing HEADERS, không dùng chunked `0`. Chuyển giao thức đòi hỏi **parse/validate/framing transformation**: request line/Host → pseudo-headers, lowercase field names, H1 chunked body → H2/H3 DATA và END_STREAM/QUIC FIN; giữ đúng semantics của `Accept`, `Content-Encoding`, `Content-Type`, `ETag`, `Cache-Control`, `Vary`, `Location` cùng authority/authentication. Hãy phân biệt **HTTP status với protocol-level errors**, log actual HTTP version **theo từng hop**, loại bỏ ambiguity CL/TE và không retry `POST` mù quáng khi body/response có thể đã được xử lý một phần.
