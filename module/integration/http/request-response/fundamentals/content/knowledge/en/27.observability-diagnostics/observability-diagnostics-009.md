# Quan sát mã hóa, nén và phiên bản thực tế khi chẩn đoán

Một API trả `200 OK` với `Content-Type: application/json`, nhưng ứng dụng Java không đọc được JSON; cURL in ra các ký tự kỳ lạ, trong khi trình duyệt hiển thị nội dung bình thường. Có thể server trả **gzip** nhưng một client cố giải mã bytes nén như UTF-8. Cũng có thể proxy gắn sai `Content-Encoding`, response bị cắt trước khi kết thúc, dữ liệu là UTF-16 thay vì UTF-8, hoặc đường đi qua HTTP/2 tới CDN nhưng HTTP/1.1 tới origin. **Chỉ nhìn status 200 hay chỉ bật HTTP/2 không đủ để biết lỗi nằm ở đâu.**

Ví dụ một response HTTP/1.1 *mang representation đã nén*:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, max-age=30

<GZIP_COMPRESSED_OCTETS_NOT_READABLE_AS_TEXT>
```

Chú thích: phần giữa dấu ngoặc nhọn là **ký hiệu thay thế cho chuỗi bytes nén**, không phải body gzip hợp lệ. Khi ứng dụng nhìn bytes này như text thông thường, kết quả có thể là “rác”. Phải **giải nén theo Content-Encoding rồi mới giải mã bytes thành ký tự và parse JSON**.

Một trường hợp khác:

```text
Client A: HTTP/2 qua TLS tới CDN.
CDN: HTTP/1.1 tới upstream service.
Client B: HTTP/1.1 qua proxy khác tới CDN.

Hai client gọi cùng URL, nhận cùng 200 và JSON.
Kết luận "toàn hệ thống dùng HTTP/2" là sai.
```

Để chẩn đoán chính xác, cần đặt câu hỏi **dữ liệu đã được biến đổi như thế nào** và **phiên bản giao thức thực sự được thương lượng ở từng kết nối**.

Bài **“Quan sát mã hóa, nén và phiên bản thực tế khi chẩn đoán”** thuộc chương **Quan sát và chẩn đoán**, trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu của module là hiểu hành trình HTTP request–response qua **URL, method, status, headers, body, phiên bản giao thức và kết nối**, đồng thời thực hành **cache, redirect, content negotiation và lỗi truyền tải**. Bài này tập trung vào cách thu thập bằng chứng để phân biệt lỗi mã hóa, nén, framing, TLS và protocol negotiation.

Tất cả hostname `example.test`, request ID, token và logs trong ví dụ đều là dữ liệu giả định. Khi chẩn đoán hệ thống thật, không chia sẻ credential, cookie, signed URL hoặc body chứa dữ liệu cá nhân.

> **Nguyên tắc:** Ghi lại **HTTP version thực nhận, Content-Type/charset, Content-Encoding, Content-Length, kích thước bytes nhận được, trạng thái hoàn tất stream, redirect/cache hops và vị trí TLS termination**. Chỉ sau đó mới quyết định giải mã, giải nén hay điều chỉnh cấu hình. Một HTTP status thành công không chứng minh body đã được nhận và giải mã thành công.

## 1. Các tầng thường bị gọi nhầm là “mã hóa”

Trong HTTP, từ *encoding* có thể chỉ nhiều việc không tương đương. Thậm chí “mã hóa” tiếng Việt có thể được dùng để chỉ cả **encoding** lẫn **encryption**, nên khi phân tích cần gọi tên chính xác.

| Tầng/khái niệm | Câu hỏi cần trả lời | Ví dụ | Dấu hiệu quan sát |
|---|---|---|---|
| **Character encoding** | Những bytes biểu diễn ký tự nào? | UTF-8, UTF-16 | `Content-Type`/charset, decoder error, Unicode replacement character |
| **Content coding** | Representation đã được nén/biến đổi thế nào? | `gzip`, `br`, `zstd`, `identity` | `Content-Encoding`, `Accept-Encoding`, kích thước compressed vs decoded |
| **Transfer framing** | Biên giới HTTP messages/bodies và streams được xác định bằng gì? | HTTP/1.1 `Content-Length` hoặc chunked; HTTP/2 DATA frames | Framing error, premature EOF, stream reset, content-length mismatch |
| **Transport encryption** | Kết nối mạng được bảo vệ thế nào? | TLS cho HTTPS, QUIC/TLS 1.3 cho HTTP/3 | Certificate chain, SNI, ALPN, TLS handshake status |
| **Header compression** | Header field sections được biểu diễn tiết kiệm thế nào trên wire? | HPACK (HTTP/2), QPACK (HTTP/3) | Protocol version, decoder/connection errors, header-size limits |
| **URL encoding** | Ký tự URI được biểu diễn theo percent-encoding thế nào? | `%20`, `%C3%A0` | Raw vs decoded path/query, routing/signature mismatch |
| **Serialization** | Dữ liệu cấu trúc được biểu diễn theo format nào? | JSON, XML, CBOR, protobuf | `Content-Type`, schema/parser errors |

**Đừng đánh đồng:**

- UTF-8 **không nén** JSON.
- Gzip **không mã hóa bảo mật** dữ liệu; ai nhận được bytes và biết cách giải nén đều có thể đọc.
- TLS **không đặt Content-Encoding** và không thay việc chọn charset.
- HPACK/QPACK **không nén JSON response body**.
- Base64 chỉ **mã hóa biểu diễn binary thành text**, không làm dữ liệu bí mật.
- `Transfer-Encoding: chunked` không phải `Content-Encoding: gzip`.
- URL percent-encoding không phải escaping đủ an toàn cho mọi ngữ cảnh, cũng không phải encryption.

### 1.1. Một sơ đồ từ dữ liệu đến wire

```mermaid
flowchart TD
    A["Object / chuỗi Unicode trong ứng dụng"] --> B["Serialize JSON/XML/..."]
    B --> C["Encode ký tự thành bytes, ví dụ UTF-8"]
    C --> D{"Có content coding?"}
    D -->|gzip/br/zstd| E["Nén bytes representation"]
    D -->|identity| F["Giữ nguyên bytes"]
    E --> G["HTTP body/content + framing"]
    F --> G
    G --> H["HTTP/1.1 bytes hoặc H2/H3 frames + header encoding"]
    H --> I["TLS hoặc QUIC/TLS trên chặng phù hợp"]
    I --> J["Kết nối mạng"]
    J --> K["Client: vận hành ngược các bước phù hợp"]
```

Đây là mô hình khái niệm. HTTP semantics mô tả **representation data** và **message content**; một intermediary có thể thay đổi content coding hoặc response format nếu contract cho phép. Một browser hoặc SDK có thể **tự giải nén** trước khi ứng dụng nhận body, nên “bytes trong code client” không nhất thiết là bytes nén từng đi trên wire.

### 1.2. Đặt tên đúng giúp chọn công cụ đúng

```text
Ký tự tiếng Việt thành dấu �:
    kiểm tra charset/decoder/bytes có bị cắt.

Body bắt đầu bằng 1F 8B nhưng JSON parser lỗi:
    kiểm tra gzip Content-Encoding/decompression.

HTTP/2 RST_STREAM:
    kiểm tra stream/protocol, không tự đổi charset.

TLS certificate error:
    kiểm tra TLS trust/hostname, không đổi Accept-Encoding.

Content-Length mismatch:
    kiểm tra framing/stream completion, không chỉ JSON schema.

HTTP/1.1 dù client "yêu cầu h2":
    kiểm tra ALPN/proxy/connection; không suy từ code config.
```

### 1.3. Hai loại “kích thước body” cần được tách

Một JSON gốc có thể dài 150 KB khi encode UTF-8, nén gzip còn 25 KB. Khi nhận response:

- **Transferred/encoded bytes:** representation nén được truyền trên chặng.
- **Decoded/decompressed bytes:** dữ liệu sau giải nén; ứng dụng dùng để parse JSON.
- **Character count:** số code points/UTF-16 units tùy runtime, **không bằng** số bytes UTF-8.
- **Protocol overhead:** HTTP headers/frames/TLS không nhất thiết được tính trong body size.

`Content-Length`, khi được dùng để xác định length, biểu thị **số octets của message content trên chặng HTTP đó**, thường là dạng **đã content-code** chứ không phải số ký tự hoặc số bytes JSON sau khi giải nén. Bản ghi `size_download` của client có định nghĩa phụ thuộc công cụ; nên ghi rõ đang đo compressed hay decoded.

## 2. Trình tự giải mã một response: làm đúng thứ tự

Với JSON đã gzip:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<COMPRESSED_OCTETS>
```

Quy trình logic:

1. **Nhận HTTP response thành công ở cấp framing:** status, headers, body stream/frames hoàn chỉnh theo protocol.
2. **Đọc Content-Encoding:** xác định representation có `gzip`, `br`, `zstd` hay không.
3. **Giải content coding:** tuân thủ thứ tự áp dụng/đảo ngược các codings.
4. **Đọc Content-Type:** xác định representation media type, ví dụ `application/json`.
5. **Chọn character encoding** theo media type/contract, ví dụ JSON interoperable dùng UTF-8.
6. **Decode bytes thành chuỗi/JSON parser input**, phát hiện malformed bytes theo policy.
7. **Parse JSON/schema**, rồi mới diễn giải business payload.

Đừng parse raw gzip bytes như UTF-8, đừng lấy `Content-Length` làm số ký tự và đừng giả định `200` có nghĩa bước 3–7 đã thành công.

### 2.1. Bảng “header nói gì”

| Field/status | Thông tin mô tả | Không nói được |
|---|---|---|
| `Content-Type: application/json` | Media type của representation | Body có chắc JSON hợp lệ hoặc nhận đủ không |
| `Content-Type: text/plain; charset=utf-8` | Text subtype và charset declared | Chắc chắn server encode đúng UTF-8 |
| `Content-Encoding: gzip` | Representation được content-code bằng gzip | TLS có bật không; JSON schema đúng không |
| `Accept-Encoding: gzip, br` | Client chấp nhận các codings được liệt kê | Server đã chọn coding nào |
| `Content-Length: 2048` | Độ dài content trên chặng theo HTTP semantics | JSON sau giải nén dài 2048 bytes hay không |
| `Vary: Accept-Encoding` | Response selection có phụ thuộc request header này | Cache đang cô lập đúng user/tenant chưa |
| `Transfer-Encoding: chunked` | HTTP/1.1 hop-by-hop framing | Response có nén gzip hay không |
| `HTTP/1.1 200 OK` | Final HTTP status ở hop được quan sát | HTTP/2 không xuất hiện ở chặng khác |
| `:status: 200` | HTTP/2 hoặc HTTP/3 status pseudo-header | Lỗi parse body không xảy ra |
| `Alt-Svc: h3=":443"` | Server quảng bá alternative service | Client thực sự đã dùng HTTP/3 |

### 2.2. Vị trí giải nén có thể ở nhiều tầng

```text
Origin:
  Content-Encoding: gzip
  response bytes compressed

CDN:
  có thể giữ nguyên gzip
  hoặc transform/encode cho client khác theo policy

Browser:
  có thể tự giải nén trước khi JavaScript đọc response.text()/json()

Java SDK:
  tùy thư viện và configuration, có thể tự decompress hoặc không
```

Đừng khẳng định client nhận raw gzip bytes chỉ từ header. Cần biết **HTTP stack đã xử lý auto-decompression ở đâu**; nếu tự giải nén một lần nữa có thể gặp lỗi “not in gzip format”.

### 2.3. “Body trống” chưa chắc là lỗi

`HEAD`, `204 No Content` và `304 Not Modified` có quy tắc **không mang response content**. Chẩn đoán một response body rỗng phải xem **method/status trước**, không mặc định server nén mất dữ liệu:

```http
HEAD /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 8192

```

`Content-Length` trong response HEAD có thể mô tả kích thước representation của GET tương ứng khi thỏa điều kiện HTTP semantics, nhưng **HEAD không truyền 8192 body bytes**.

## 3. Character encoding: UTF-8, charset và lỗi chữ tiếng Việt

### 3.1. Ký tự không đồng nghĩa octet

UTF-8 mã hóa Unicode scalar values theo chuỗi bytes có độ dài biến thiên. Ví dụ:

| Chuỗi | Số ký tự nhìn thấy (mô tả gần đúng) | Số bytes UTF-8 |
|---|---:|---:|
| `ABC` | 3 | 3 |
| `Xin chào` | 8 | 9 |
| `à` (precomposed U+00E0) | 1 | 2 |
| `🙂` (U+1F642) | 1 | 4 |

*Lưu ý:* Unicode normalization có thể biểu diễn cùng hình thức hiển thị bằng nhiều code points. “Độ dài chuỗi” trong Java `String.length()` đo UTF-16 code units, nên một emoji dùng surrogate pair có thể cho kết quả **2**, không phải 1; khác `getBytes(UTF_8).length`.

### 3.2. Vì sao số ký tự và Content-Length khác

Ví dụ payload:

```text
Xin chào
```

Chuỗi có 8 ký tự hiển thị thông thường nhưng **9 bytes khi encode UTF-8**, vì `à` dùng 2 bytes.

Java:

```java
import java.nio.charset.StandardCharsets;

String message = "Xin chào";
byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
System.out.println(message.length()); // 8 UTF-16 code units
System.out.println(bytes.length);      // 9 bytes UTF-8
```

Nếu server tự ghi `Content-Length: 8` rồi gửi 9 bytes, message framing có thể sai. HTTP frameworks thường tự tính độ dài; không tự lấy `String.length()` để dựng Content-Length.

### 3.3. Content-Type và charset

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Xin chào
```

`charset=utf-8` chỉ rõ cách decode representation text. Nhưng header có thể **khai sai** so với bytes thực, hoặc client cố decode bằng charset khác do bug.

Với `application/json`, chuẩn JSON hiện đại (RFC 8259) yêu cầu UTF-8 cho JSON trao đổi ngoài các hệ sinh thái đóng. Một số server gửi `application/json; charset=utf-8` cho rõ, nhưng client không nên dựa vào một charset tùy ý để xử lý JSON sai UTF-8 trên Internet.

### 3.4. Dấu hiệu mojibake

Một chuỗi tiếng Việt bị xem thành:

```text
Mong đợi:  Xin chào
Nhìn thấy: Xin chÃ o
```

Đó có thể là **UTF-8 bytes bị giải mã như Windows-1252/Latin-1**, không phải lỗi JSON business logic. Cần:

1. Xác minh bytes được gửi ở chặng nào (nếu được phép quan sát).
2. Đọc `Content-Type` và charset thực.
3. Xác định SDK/browser tự decode ra sao.
4. Kiểm tra việc encode lại/serialize nhiều lần ở proxy, service hoặc DB.
5. Phân biệt dữ liệu lưu trong DB đã mojibake với dữ liệu chỉ hỏng khi hiển thị.

Không “sửa” bằng cách encode/decode lại nhiều lần khi chưa tìm chỗ biến đổi sai đầu tiên.

### 3.5. Replacement character và dữ liệu bị cắt

UTF-8 decoder có thể phát hiện chuỗi bytes không hợp lệ và:

- **Throw/reject** theo strict mode.
- **Thay bằng U+FFFD (�)** theo lenient mode.

Nguyên nhân có thể là encoding sai hoặc body bị cắt **giữa một multibyte sequence**. Thu thập **byte count, stream completion, decoder policy, Content-Length/Content-Encoding**, không kết luận chỉ từ ký tự �.

### 3.6. BOM và JSON

UTF-8 BOM là chuỗi bytes `EF BB BF`. JSON generator trao đổi giữa các hệ thống **không nên thêm BOM**; JSON parser có thể chọn bỏ qua BOM để tương thích (RFC 8259). Không tự thay charset sang UTF-16 vì nhìn thấy BOM ở nguồn không đáng tin.

Nếu hệ thống cũ gửi UTF-16/UTF-32 JSON khi bên nhận mong chuẩn JSON interoperable UTF-8, đó là **contract mismatch**. Chẩn đoán bằng Content-Type, actual bytes và parser errors, không dùng `Content-Encoding` để che vấn đề.

### 3.7. Newline, normalization và signatures

Các hình thức `\n`, CRLF, NFC/NFD, escaping JSON hoặc XML có thể thay **chuỗi bytes** dù text hiển thị tương tự. Với HTTP message signatures/HMAC hoặc signed URLs, bytes phải tuân theo canonicalization/serialization contract; lỗi chữ ký không nhất thiết do credential sai.

Điều tra cần phân biệt:

```text
Logical value: "café"
Encoding: NFC vs decomposed NFD
Serialized JSON: whitespace/key order/escape differences
UTF-8 bytes: potentially different
Signature input: depends on canonicalization contract
```

Không log raw secret/HMAC key hoặc signed URL để kiểm tra; dùng test vectors và digest/fingerprint có chính sách phù hợp trong sandbox.

## 4. URL percent-encoding không phải charset hay content coding

Một URI có thể chứa percent-encoded octets. Ví dụ:

```text
https://api.example.test/v1/search?q=Xin%20ch%C3%A0o
```

`%20` biểu diễn space, `%C3%A0` là các octets UTF-8 của `à`. Một HTTP component nhận request target, percent-decode và diễn giải path/query theo quy tắc URI/framework. Nếu mỗi tầng áp dụng decoding khác nhau, request có thể đến route hoặc cache key sai.

### 4.1. Ba biểu diễn cần theo dõi

| Biểu diễn | Ví dụ | Bằng chứng |
|---|---|---|
| Giá trị logic người dùng nhập | `Xin chào` | Giá trị đã được normalize theo contract, không chứa secrets |
| Request-target đã percent-encode | `?q=Xin%20ch%C3%A0o` | Raw URI shape, tên parameter, encoding mẫu trong sandbox |
| Giá trị sau query decoding | `q = "Xin chào"` | Framework parser config, charset/quy tắc form |

**Không** tùy ý decode nhiều lần `%252F` thành `/` khi router, WAF và origin xử lý khác nhau. Sự bất nhất có thể tạo routing bypass, cache poisoning hoặc sai chữ ký.

### 4.2. Form URL encoding và dấu cộng

`application/x-www-form-urlencoded` có quy tắc riêng: dấu cách thường được biểu diễn bằng `+`; dấu cộng thật cần escape phù hợp, ví dụ `%2B`. Trong generic URI percent-encoding, `+` không mặc nhiên có nghĩa dấu cách.

Ví dụ form body:

```http
POST /v1/search HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

q=Xin+ch%C3%A0o
```

Request body này được parse theo form media type, **không** phải JSON hay gzip. Nếu endpoint yêu cầu `application/json` mà nhận form, có thể trả `415 Unsupported Media Type` theo contract.

### 4.3. URL fragment không nằm trong HTTP request-target

```text
https://app.example.test/callback#state=example
```

Fragment thường do user agent xử lý và **không được gửi trong request-target tới server**. Tuy nhiên JavaScript/browser history có thể đọc fragment, nên không coi nó là nơi lưu bí mật an toàn. Đừng nhầm `#fragment` với `?query` trong access logs.

### 4.4. Quan sát URL có thể làm lộ credential

Tránh chép nguyên:

```text
https://api.example.test/files?signature=<SECRET>
https://app.example.test/callback?code=<AUTH_CODE>&state=<STATE>
https://api.example.test/orders?access_token=<TOKEN>
```

Khi tạo incident record, chỉ giữ **scheme/host/port, route template, query parameter names cần thiết và request ID**. Một URI bị mã hóa percent-encoding vẫn có thể chứa credential; `%xx` không phải redaction.

## 5. Content negotiation: Accept-Encoding và Content-Encoding

### 5.1. Ai đề nghị, ai quyết định?

Client thường gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip, br

```

`Accept-Encoding` là tín hiệu client chấp nhận các **content codings**. Server có thể chọn một coding thích hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<GZIP_COMPRESSED_OCTETS>
```

**Chỉ response Content-Encoding và hành vi thực tế của server/SDK mới cho biết coding đã được chọn.** Không suy từ `Accept-Encoding: br` rằng body nhất định là Brotli.

### 5.2. Những coding thường gặp

| Coding | Ý nghĩa | Công cụ/triệu chứng |
|---|---|---|
| `identity` | Không có content transformation theo coding | Body là representation bytes thông thường |
| `gzip` | Gzip format với header/trailer/checksum | gzip decoder, `1F 8B` là magic prefix thường thấy |
| `br` | Brotli | Brotli decoder; không giả định có magic prefix chung |
| `deflate` | HTTP `deflate` coding theo RFC | Decoder format phải phù hợp; hệ thống cũ có thể không tương thích |
| `zstd` | Zstandard content coding khi client/server hỗ trợ | Kiểm tra support của SDK/proxy/CDN, decoder version |

Các coding khác có thể tồn tại; không xem bảng là danh sách duy nhất. Cần dựa vào registered token và khả năng được hỗ trợ **ở cả hai phía**.

### 5.3. Quality values (q)

```http
Accept-Encoding: gzip;q=1.0, br;q=0.8, identity;q=0.2
```

Giá trị `q` từ 0 đến 1 biểu diễn **mức độ ưu tiên/khả năng chấp nhận**, không phải tỷ lệ nén. `q=0` nghĩa coding bị coi là không chấp nhận theo quy tắc negotiation. Một header có `*` (wildcard) và `identity` cũng có semantics riêng; phải tuân theo RFC 9110, không dùng so khớp chuỗi đơn giản.

Lưu ý:

- Thiếu `Accept-Encoding` không có nghĩa chắc chắn chỉ chấp nhận gzip.
- Server không bắt buộc nén mọi response nếu không có lý do.
- Để kiểm tra response `identity`, yêu cầu `Accept-Encoding: identity` trong sandbox có thể giúp nhưng server có thể xử lý negotiation theo chính sách riêng.
- Nếu không coding nào phù hợp và `identity` bị từ chối theo semantics, server có thể dùng `406 Not Acceptable`.
- Client thực tế có thể **tự đặt** `Accept-Encoding` trong HTTP library/browser dù application code không khai báo.

### 5.4. Accept và Accept-Encoding là hai trục khác nhau

```http
Accept: application/json
Accept-Encoding: gzip
```

`Accept` chọn **media type của representation** (JSON, XML...). `Accept-Encoding` chọn **content coding** (gzip, br...). Vì vậy một response có thể là:

```http
Content-Type: application/json
Content-Encoding: gzip
```

Tức là **JSON sau khi được gzip**, không phải “file có media type gzip”. Với một resource có media type `application/gzip` chứa một tệp gzip như dữ liệu nghiệp vụ, `Content-Type` nói về tệp đó; không tự coi nó là HTTP Content-Encoding.

### 5.5. Content-Encoding cũng có thể xuất hiện trên request

Một client có thể gửi request body đã gzip:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip

<COMPRESSED_JSON_REQUEST_BODY>
```

Server cần giải mã content coding request nếu contract hỗ trợ, rồi mới parse JSON. Nếu endpoint không hỗ trợ coding ấy, có thể từ chối bằng `415 Unsupported Media Type` theo HTTP semantics.

**Không** mặc định server tự giải gzip chỉ vì `Content-Type` là JSON; `Content-Type` không mô tả coding.

### 5.6. Coding nhiều lớp

```http
Content-Encoding: gzip, br
```

Nghĩa representation đã được content-code **theo thứ tự được liệt kê** (gzip trước, rồi br), khi decoding cần đảo ngược: **giải br trước, giải gzip sau**. Đây là ví dụ grammar hợp lệ nhưng **không khuyến khích nén chồng** cho response thông thường vì phức tạp và có thể gây lỗi/overhead.

Một middleware/SDK không hỗ trợ một coding trong chuỗi phải báo lỗi rõ, không thử decode raw bytes như JSON.

### 5.7. Gzip không mang tính bảo mật

```text
Original JSON: {"user":"alice","balance":...}
Content-Encoding: gzip
Transport: HTTP plaintext
```

Gzip làm body nhỏ đi, **không bảo vệ khỏi bên thứ ba đọc dữ liệu trên network**. Dùng HTTPS/TLS với certificate/hostname verification đúng; song ngay cả TLS cũng không bảo vệ secret khỏi logs ở nơi terminate TLS.

### 5.8. Nén, secret và side channel

Nếu dữ liệu bí mật và dữ liệu do attacker kiểm soát cùng được đưa vào một compressed response trong bối cảnh thích hợp, sự thay đổi độ dài response có thể tạo **compression side channel** (ví dụ nhóm rủi ro kiểu BREACH). Không phải mọi JSON gzip đều dễ khai thác, nhưng cần threat model nếu response chứa CSRF token/secret và phản chiếu input attacker.

Biện pháp có thể gồm **không nén response có secret**, tránh trộn attacker-controlled reflection với secret, tách token, dùng protections phù hợp với ứng dụng; không tắt TLS để “đo cho chính xác”.

### 5.9. Response rất nhỏ không nhất thiết được nén

Một response 150 bytes có thể không đáng nén vì header/coding overhead và CPU. Server/CDN có thể có threshold, content-type allowlist, compression configuration hoặc bỏ nén khi đã là binary format hiệu quả. Ghi:

```text
request.Accept-Encoding: gzip, br
response.Content-Encoding: absent
response.Content-Type: application/json
```

Điều này **không tự là bug**. Chỉ là không thấy content coding trong response ấy; muốn so sánh cần đo cùng resource/status và các hop liên quan.

## 6. Kiểm tra lỗi gzip, Brotli và nội dung sau giải nén

### 6.1. Bảng triệu chứng nén → giả thuyết → bằng chứng

| Triệu chứng | Lớp nghi vấn | Bằng chứng phân biệt |
|---|---|---|
| Body bắt đầu `1F 8B` và JSON parser lỗi | Raw gzip được đưa trực tiếp tới parser | `Content-Encoding`, bytes prefix đã kiểm soát, SDK decompression config |
| `Content-Encoding: gzip` nhưng decoder báo invalid header | Header không khớp bytes, double-decode hoặc corrupt body | Raw encoded size, first bytes/magic trong sandbox, proxy transformations |
| gzip checksum/CRC lỗi | Representation corrupt/truncated, upstream encode sai | Stream completion, compressed bytes, gzip trailer/checksum và upstream logs |
| Browser đọc được JSON, Java client không | Auto-decompression khác nhau hoặc Accept-Encoding khác | Actual request/response headers và SDK behavior |
| Chỉ coding `br` thất bại | Brotli support/gateway transform/cache variant | Accept-Encoding br, Content-Encoding br, CDN variant, decoder support |
| `zstd` trả về client không hỗ trợ | Negotiation/server configuration mismatch | Accept-Encoding actual, SDK decoder capabilities, response headers |
| Nén gzip mà size lớn hơn identity | Payload nhỏ/không phù hợp nén, implementation threshold | Encoded bytes, decoded bytes, compression config |
| 200 headers rồi EOF trong gzip body | Transport/stream truncation | Bytes received, Content-Length, reset/close, upstream flush |
| Đã nén sẵn rồi server nén lần hai | Double compression | Content-Encoding chain, actual bytes layers, intermediary pipeline |
| Cùng URL, cache trả coding không phù hợp client | Cache selection/Vary | Cache key, Vary, request Accept-Encoding, hit/miss, response coding |

### 6.2. Gzip có metadata, nhưng không dựa chỉ vào magic bytes

Gzip thường có magic prefix `1F 8B`; một decoder cũng kiểm tra định dạng, dữ liệu nén và trailer/integrity. Tuy nhiên chỉ đọc hai bytes đầu **không chứng minh** toàn bộ stream hợp lệ, cũng không cho biết phải giải nén theo HTTP semantics nếu header/contract không xác nhận.

Một body JSON bình thường cũng có thể bắt đầu bằng bytes hiếm; detector dựa trên magic là công cụ **hỗ trợ giả thuyết**, không phải thay thế `Content-Encoding` và decoder thật.

### 6.3. Double compression và double decompression

Tình huống:

```text
Origin: gzip(JSON), Content-Encoding: gzip
Gateway: gzip thêm lần nữa nhưng không cập nhật Content-Encoding
Client: giải gzip một lớp, còn lại gzip bytes -> JSON parser fail
```

Hoặc:

```text
HTTP library: tự decompress gzip
App code: lại gọi GZIPInputStream trên JSON bytes
=> "Not in GZIP format"
```

**Bằng chứng:** raw network representation nếu được phép, application-visible body size/prefix, Content-Encoding tại từng hop, gateway compression configuration và SDK auto-decompression behavior. Không thay đổi bừa thứ tự decoder mà không biết bytes đang thuộc lớp nào.

### 6.4. Decompression bomb và size limits

Một compressed body rất nhỏ có thể giải nén thành dữ liệu cực lớn. Server nhận request nén và client đọc response nén nên:

- Giới hạn **compressed bytes** và **decoded bytes** theo policy.
- Đặt time/resource/CPU/memory budgets.
- Giới hạn nesting/expansion ratio khi cần, tránh phụ thuộc duy nhất vào ratio.
- Giới hạn JSON depth/field count phù hợp.
- Xử lý stream abort/cleanup khi vượt limit.
- Không dump body khi decoder lỗi.

`Content-Length` nhỏ **không chứng minh** decoded body nhỏ. Với streaming/chunked, có thể không có Content-Length; phải đếm bytes thực tế ở từng giai đoạn.

### 6.5. Partial response không phải gzip error thuần túy

```text
Status 200
Content-Encoding gzip
Encoded bytes expected 30 KiB
Client receives 9 KiB then HTTP/2 RST_STREAM
Decoder reports premature end of stream
```

Lỗi decoder là **triệu chứng phía client**; root cause có thể nằm ở HTTP/2 stream reset/gateway timeout/origin body publisher, không phải việc chọn gzip. Luôn gắn **decoder exception với response completion state**.

### 6.6. MIME và extension không đủ kết luận

Một tệp `.json.gz` được download có thể:

- Có `Content-Type: application/gzip` và **không** `Content-Encoding`: bytes gzip là chính nội dung file.
- Hoặc có `Content-Type: application/json`, `Content-Encoding: gzip`: response representation JSON đã được content-code; HTTP stack có thể tự giải nén.

Nếu muốn lưu tệp đúng bytes từ wire hoặc lưu JSON đã decode, cần định nghĩa rõ mục tiêu; đừng tự động đặt tên `.gz` dựa vào một header đơn lẻ rồi ngạc nhiên khi file không mở đúng.

## 7. Content-Length, Transfer-Encoding và body framing: nén không quyết định biên thông điệp

### 7.1. Content-Length đếm bytes, không đếm ký tự

Ví dụ HTTP/1.1 với body ASCII dài 13 bytes:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 13

Hello, world!
```

Nếu body `Xin chào` được encode UTF-8, độ dài bytes **9**, không phải `String.length() = 8`. Khi server thay body bằng gzip bytes, `Content-Length` (nếu được gửi và dùng hợp lệ) phải phù hợp với **độ dài content đã gzip trên chặng HTTP đó**.

Tùy HTTP version và framing, `Content-Length` có thể không xuất hiện; absence alone không chứng minh response lỗi.

### 7.2. Content coding, framing và transport là ba lớp riêng

```text
JSON object
    -> UTF-8 representation bytes
    -> gzip content coding (nếu chọn)
    -> HTTP/1.1 message body framed by length/chunked/close
       hoặc HTTP/2 DATA frames + stream completion
       hoặc HTTP/3 DATA frames + QUIC stream completion
    -> TLS/QUIC protection theo từng kết nối
```

Khi một đoạn giữa đường thay representation data (ví dụ proxy decompress rồi re-encode), nó phải bảo đảm **fields/content metadata phù hợp**; không giữ Content-Length cũ nếu số bytes thực đã thay.

### 7.3. HTTP/1.1: Content-Length, chunked, close-delimiting

Một response có thể dùng:

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

Ví dụ trên là **hình minh họa dạng văn bản**; wire thật yêu cầu CRLF chính xác trong chunk grammar. Chunk size `5` là số bytes hex của phần `hello`, `0` kết thúc chunked body. **`chunked` là HTTP/1.1 transfer coding**, không phải phương thức nén HTTP response.

Một response còn có thể được close-delimited trong các tình huống theo HTTP semantics; khi connection đột ngột đóng, client khó phân biệt “body đã hoàn tất” với “bị cắt” nếu framing chỉ dựa vào close. Dùng Content-Length/chunked đúng giúp xác định điểm kết thúc rõ.

### 7.4. Framing mâu thuẫn là sự cố nghiêm trọng

Ví dụ **không hợp lệ/không nên tạo**:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Length: 14
Transfer-Encoding: chunked

<AMBIGUOUS_BODY>
```

HTTP parser và proxy phải tuân thủ rules về message framing. Các khác biệt trong cách frontend/backend diễn giải `Content-Length` và `Transfer-Encoding` có thể dẫn đến **HTTP request smuggling**. Không sửa lỗi bằng cách buộc client gửi cả hai.

Khi logs báo “malformed framing”:

- Thu thập parser rejection code, field names và bounded field lengths.
- Xem đúng HTTP version và translation giữa ingress/upstream.
- Kiểm tra có proxy re-framing hoặc HTTP/2 → HTTP/1.1 conversion.
- Không chia sẻ raw request chứa credentials.

### 7.5. HTTP/2 và HTTP/3 không dùng chunked framing

HTTP/2 có frames/streams; HTTP/3 chạy trên QUIC và có HTTP/3 frames. Trong hai phiên bản này, **`Transfer-Encoding: chunked` không có vai trò framing như HTTP/1.1**; các connection-specific headers không được chuyển nguyên như khi dùng HTTP/1.1.

Một HTTP/2 stream có thể kết thúc qua `END_STREAM`; HTTP/3 dùng stream completion. Nếu `Content-Length` được khai, **giá trị đó vẫn phải nhất quán với lượng message content thực nhận** theo semantics/protocol rules. Một stream reset có thể khiến client thiếu bytes dù đã nhận `:status: 200`.

### 7.6. “Status 200 rồi JSON thiếu dấu }” chưa đủ kết luận serializer lỗi

```text
Client receives:
  HTTP status=200
  Content-Type=application/json
  Content-Length=40000
  received_encoded_bytes=10500
  stream_reset=true

JSON parse:
  unexpected end of input
```

Ở đây parser lỗi là **hậu quả của body chưa đến đủ**, không đủ cơ sở nói ứng dụng đã serialize JSON thiếu dấu `}`. Bằng chứng cần thêm: origin response flush, gateway byte counters, reset timing, content coding và chặng nào đóng stream.

### 7.7. 206 Partial Content và byte ranges

```http
GET /v1/files/manual.pdf HTTP/1.1
Host: files.example.test
Range: bytes=0-999
Accept-Encoding: identity

```

Response ví dụ:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 0-999/5000
Content-Length: 1000

<FIRST_1000_OCTETS_OF_THE_SELECTED_REPRESENTATION>
```

Body thực phải là **đúng 1000 bytes**; ký hiệu thay thế không phải payload thật. Ranges được định nghĩa đối với **selected representation data**. Nếu representation có content coding, bytes ranges tương tác với **encoded representation**, không phải đơn giản các bytes sau giải nén. Để chẩn đoán resume/download byte ranges ổn định, ứng dụng có thể chủ động dùng `identity` theo contract.

### 7.8. 416 Range Not Satisfiable không liên quan JWT

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */5000
Content-Length: 0

```

Ví dụ này cho biết request range không thỏa với current representation length. Bằng chứng: `Range`/`If-Range`, ETag, total length, content coding, cache variant. Refresh Bearer token không làm một byte range ngoài giới hạn trở thành hợp lệ.

### 7.9. 204, 304 và HEAD vẫn có metadata

| Tình huống | Có response content không? | Điều cần quan sát |
|---|---|---|
| HEAD | Không | Metadata về representation, bao gồm Content-Type/Length nếu hợp lệ |
| 204 No Content | Không | Status, headers cho resource/action, không đọc JSON body |
| 304 Not Modified | Không | Validators, cache metadata và stored representation tương ứng |

Response không có content **không đồng nghĩa không có headers**. Cũng không phải mọi response 200 đều có JSON; Content-Length có thể là 0, hoặc response có content theo type khác.

### 7.10. Lưu ý về checksum và integrity

Gzip checksum chỉ giúp phát hiện một số sai lệch của dữ liệu trong gzip format, **không phải bằng chứng cryptographic integrity hay authentication**. TLS bảo vệ từng chặng transport phù hợp; nếu intermediary terminate TLS rồi thay body, client chỉ được bảo vệ trên chặng tới intermediary. Nếu nghiệp vụ yêu cầu chứng minh nội dung end-to-end, cần cơ chế signatures/digests theo contract riêng.

## 8. Quan sát phiên bản HTTP thật: không tin nhãn cấu hình client

### 8.1. Một URL có thể đi qua nhiều versions

```mermaid
flowchart LR
    A["Browser"] -- "HTTP/3 trên QUIC" --> B["CDN edge"]
    B -- "HTTP/2 qua TLS" --> C["Gateway"]
    C -- "HTTP/1.1 qua TLS" --> D["Origin"]
    E["Java 11 client"] -- "HTTP/2 qua TLS hoặc HTTP/1.1 fallback" --> B
```

Đây là **topology giả định** để nhấn mạnh: mỗi connection/hop thương lượng version riêng. `HTTP/3` ở browser **không chứng minh** origin hỗ trợ HTTP/3. Tương tự một origin log `HTTP/1.1` không bác bỏ việc CDN phục vụ client bằng HTTP/2 hoặc HTTP/3.

### 8.2. Bảng sự khác biệt quan sát

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Transport thông thường cho HTTPS | TCP + TLS | TCP + TLS | QUIC + TLS 1.3 |
| Dạng start line | `GET /path HTTP/1.1`, `HTTP/1.1 200 OK` | Không có start line dạng text | Không có start line dạng text |
| Request target | Path/Host và các request-target forms | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers tương tự |
| Status | Status line + reason phrase tùy message | `:status: 200` | `:status: 200` |
| Headers | Textual field lines | HPACK-compressed field section | QPACK-compressed field section |
| Message body | HTTP/1.1 framing | DATA frames/streams | HTTP/3 DATA frames/QUIC streams |
| Connection concurrency | Thường quản lý nhiều connections; pipelining hạn chế | Multiplexed streams | Multiplexed QUIC streams |
| Reset/close | TCP close/reset | `RST_STREAM`/`GOAWAY` | HTTP/3 stream/QUIC errors |
| Content-Encoding | gzip/br/... theo HTTP semantics | Cùng semantics | Cùng semantics |
| Character encoding | Theo representation/media type | Không đổi | Không đổi |

**HTTP/2 hay HTTP/3 không làm JSON tự chuyển charset, không tự bật Brotli và không thay mã status.** Chúng thay đổi **wire representation, framing, multiplexing, negotiation và đặc điểm kết nối**.

### 8.3. HTTPS HTTP/1.1 và HTTP/2 qua ALPN

Trong TLS handshake, ALPN (*Application-Layer Protocol Negotiation*) có thể thương lượng:

```text
Client offers: h2, http/1.1
Server selects: h2
Result on that TLS connection: HTTP/2
```

Hoặc:

```text
Client offers: h2, http/1.1
Server selects: http/1.1
Result: HTTP/1.1
```

Vì vậy `HttpClient.Version.HTTP_2` trong Java là cấu hình/ý định ưu tiên, **không phải bằng chứng chắc chắn request đã dùng HTTP/2**. Kiểm tra `HttpResponse.version()` hoặc protocol telemetry từ HTTP stack thực nhận.

### 8.4. HTTP/3 khác ALPN của TLS trên TCP

HTTP/3 dùng **QUIC**, tích hợp TLS 1.3 handshake và sử dụng ALPN identifier như `h3`. Nguồn khám phá HTTP/3 có thể gồm `Alt-Svc`, HTTPS DNS resource records hoặc cấu hình client. **Chỉ thấy advertisement không có nghĩa connection hiện tại đã chuyển sang HTTP/3.**

Ví dụ:

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Content-Type: text/plain

Hello
```

Response này **vẫn là HTTP/1.1** trên chặng quan sát; nó quảng bá alternative service. Client có thể chọn thử HTTP/3 ở request sau nếu hạ tầng và policy cho phép. Cần đo **actual protocol per request**, không chỉ `Alt-Svc`.

### 8.5. HTTP/1.1 Upgrade và h2c

Một số triển khai hỗ trợ HTTP/2 cleartext (`h2c`) trong môi trường đặc biệt; HTTP/2 còn có connection preface và các thủ tục tương ứng. Với public HTTPS, HTTP/2 thường được chọn bằng TLS ALPN.

**Đừng suy rằng thiếu `101 Switching Protocols` là lỗi HTTP/2 trên HTTPS**: TLS ALPN HTTP/2 không cần quy trình Upgrade 101 như WebSocket. `101` có thể xuất hiện cho các protocol upgrades khác với semantics riêng.

### 8.6. Reason phrase không còn ở HTTP/2/3 trên wire

HTTP/1.1:

```http
HTTP/1.1 404 Not Found
Content-Length: 0

```

HTTP/2 hoặc HTTP/3 (biểu diễn logic, không phải raw bytes):

```text
:status: 404
```

Do đó logs/SDK có thể hiển thị “Not Found” được **tự bổ sung để con người đọc**; reason phrase không phải dữ liệu trên HTTP/2/3 wire. **Status code** mới là căn cứ.

### 8.7. Header names và pseudo-headers

HTTP/2/3 quy định header field names ở dạng lowercase, có các pseudo-headers riêng. Một dump logic:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/812
accept: application/json
accept-encoding: gzip, br
```

Trên wire, HTTP/2 dùng HPACK, HTTP/3 dùng QPACK. Không tìm textual `GET /v1/orders/812 HTTP/2` trong packet capture rồi kết luận thiếu method. Một HTTP parser/frame decoder có thể dựng lại cấu trúc logic từ bytes sau khi giải mã/tách framing theo protocol.

### 8.8. HPACK và QPACK không giống gzip body

| Thuật ngữ | Áp dụng cho | Liên hệ tới chẩn đoán |
|---|---|---|
| HPACK | HTTP/2 header field sections | Header compression/decoder state, field size và stream errors |
| QPACK | HTTP/3 header field sections | Header encoding với QUIC streams, blocked streams/error semantics |
| gzip/br/zstd | Representation data/body | Content-Encoding, Accept-Encoding, bytes nén/giải nén |
| TLS 1.3/QUIC protection | Transport | Certificate/handshake/connection security |

`Content-Encoding: gzip` không bật HPACK/QPACK; HTTP/2 dùng HPACK cho headers ngay cả khi body `identity`. Một `HPACK decoding error` không được sửa bằng cách tắt gzip JSON.

### 8.9. Phiên bản tại proxy có thể khác upstream

```text
Browser -> HTTPS h2 -> CDN
CDN     -> HTTPS h1 -> gateway
Gateway -> HTTP h2  -> internal service (trusted private network)
```

Nếu origin báo HTTP/1.1, điều đó có thể **đúng ở hop của origin**, không mâu thuẫn với DevTools ghi h2. Để giải thích chênh lệch, cần:

- Client negotiated protocol/ALPN.
- CDN listener protocol.
- CDN-to-upstream protocol setting và thực tế.
- Gateway-to-origin protocol.
- Nơi TLS termination, SNI và Host/authority được kiểm soát.
- Request ID/trace correlation qua những hop có version khác.

Không dùng `X-Forwarded-Proto` để suy HTTP version: header này thường mô tả **URI scheme http/https**, không mô tả HTTP/1.1 vs HTTP/2/3.

### 8.10. Rủi ro downgrade và fallback

Một client muốn HTTP/2 nhưng nhận HTTP/1.1 có thể do server, proxy hoặc ALPN fallback hợp lệ; **không mặc nhiên là tấn công**. Nhưng nếu hệ thống dựa vào tính năng h2 như multiplexing hoặc gRPC behavior, fallback có thể làm hỏng contract.

Bằng chứng: ALPN selection, proxy path, actual `response.version()`, server/gateway configuration, last deploy, observed exceptions. Không tắt TLS hoặc bypass proxy policy để “ép h2”.

### 8.11. HTTP/2 stream reset không phải 500

```text
Protocol: h2
Response headers: :status 200
DATA received: 1200 bytes
RST_STREAM received before END_STREAM
JSON parser: unexpected end
```

Đây là **stream completion failure sau status 200**. Một request khác có thể reset trước khi có final headers và **không có HTTP status**. Cần record cả “headers_received” và “body_completed”; nếu chỉ log 200 sẽ bỏ qua thất bại sau headers.

### 8.12. HTTP/3 QUIC transport failure không phải 503

```text
QUIC handshake failed
No HTTP/3 :status observed
```

Không tự báo `503 Service Unavailable` ở incident record khi không có HTTP response. Nếu có `:status: 503`, đó là **HTTP response đúng nghĩa** trên một kết nối HTTP/3. Các tầng protocol và HTTP status phải được mô tả riêng.

## 9. TLS, proxy và CDN: phiên bản được quan sát tại đâu?

### 9.1. “Có HTTPS” chưa mô tả toàn bộ đường truyền

```text
Browser -- TLS (ALPN h2) --> CDN
CDN     -- TLS (ALPN http/1.1) --> Gateway
Gateway -- mTLS (ALPN h2) --> Backend
Backend -- TCP/TLS/DB protocol --> Database
```

Một observation tại browser chỉ biết chặng **browser–CDN**. Nếu CDN terminate TLS, nội dung HTTP có thể được giải mã, kiểm tra/nén lại tại CDN trước khi truyền sang gateway bằng một **kết nối TLS khác**, với HTTP version khác.

Không gọi toàn bộ request path là “HTTP/2 end-to-end” khi mới thấy ALPN `h2` tại browser. Muốn biết chặng nào dùng h1/h2/h3, phải có telemetry/config ở các endpoints của **mỗi hop**.

### 9.2. Tách SNI, Host/:authority và certificate

| Giá trị | Thuộc lớp | Cần so sánh |
|---|---|---|
| URI host | Request origin mục tiêu | `https://api.example.test` |
| TLS SNI | TLS handshake | Virtual host/certificate server chọn |
| Certificate SAN và chain | TLS identity | Hostname validation/trust |
| HTTP/1.1 `Host` | HTTP request routing | Virtual host ở endpoint |
| HTTP/2/3 `:authority` | HTTP request routing | Authority trong header block |
| ALPN selected | Application protocol trên kết nối | `h2`, `http/1.1`, `h3` tùy transport |

Một gateway có thể chọn certificate đúng nhưng route sai vì Host/:authority không nhất quán; hoặc route đúng nhưng certificate mismatch trước HTTP. **Đừng suy “TLS đã tốt thì origin routing chắc chắn đúng”.**

### 9.3. Forward proxy CONNECT là một HTTP exchange riêng

Client đi qua forward proxy có thể gửi:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Proxy đáp:

```http
HTTP/1.1 200 Connection Established

```

Sau đó client mới tạo TLS session tới origin qua tunnel nếu không có TLS interception. **HTTP/1.1 của CONNECT không nói origin GET đã dùng HTTP/1.1**: bên trong TLS có thể thương lượng h2 với origin.

Nếu proxy trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

thì đó là authentication của **proxy**, không phải Bearer challenge của origin. Không đưa token origin vào Proxy-Authorization hoặc dump proxy password ra log.

### 9.4. Proxy có thể biến đổi Accept-Encoding

Một intermediary được cấu hình làm reverse proxy/CDN có thể:

- Pass-through `Accept-Encoding` và `Content-Encoding`.
- Tự nén cho response cuối.
- Decompress upstream và re-compress cho client khác.
- Thay `Content-Length` và `ETag`/cache metadata phù hợp nếu representation thay đổi.
- Chọn HTTP/1.1 phía upstream dù HTTP/2 phía client.

Vì vậy khi xảy ra lỗi gzip chỉ ở một vùng edge, thu thập **request/response content coding và encoded size trên từng chặng được phép quan sát**. Không chỉ hỏi origin “có gửi gzip không?”.

### 9.5. Alt-Svc và cache của protocol discovery

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=3600
Content-Type: text/plain

OK
```

Một browser có thể ghi nhớ alternative service được quảng bá và thử QUIC ở request sau. Các client/versions khác có thể không hỗ trợ HTTP/3, gặp firewall chặn UDP hoặc fallback về TCP/TLS.

**Bằng chứng:** actual request protocol trên client, QUIC errors/fallback count, advertised alternative service, edge listener support, network path. Chỉ thấy `Alt-Svc` không chứng minh request vừa rồi dùng HTTP/3.

### 9.6. Header field compression lỗi trên một hop

Nếu gateway log:

```text
peer_protocol=h2
error=COMPRESSION_ERROR
response_headers_received=false
```

thì ưu tiên kiểm tra HTTP/2 HPACK/header decoder hoặc phía peer/proxy. **Đừng thay gzip middleware của response body** khi lỗi xảy ra trước response headers.

Một số clients có giới hạn header list size; việc truyền JWT/cookie quá lớn có thể dẫn tới 431 hoặc HTTP/2/3 stream errors tùy stack. Thu **tổng kích thước headers đã phân loại** chứ không lưu raw credential.

### 9.7. Observability ở nhiều hop cần timestamp và request ID

Ví dụ:

```text
req-82e1
  Client: HTTP/3, status 200, received body 12 KiB decoded
  Edge:   incoming h3, outgoing h2, upstream body 3 KiB gzip
  Gateway incoming h2, outgoing h1, upstream identity 12 KiB
  Origin: HTTP/1.1, uncompressed JSON 12 KiB
```

Đây là **một tình huống lý thuyết nhất quán**: origin trả JSON identity 12 KiB, gateway/edge có thể nén xuống 3 KiB rồi client decompress thành 12 KiB. Con số là ví dụ, không phải benchmark.

Muốn chứng minh chain này, cần **correlated logs/traces** từ từng endpoint thực sự ghi received/sent coding/size/version; đừng chỉ dựa vào một response header cuối.

## 10. Bảng chẩn đoán: triệu chứng → lớp nghi vấn → bằng chứng tối thiểu

Các bảng sau phải được đọc như **bản đồ giả thuyết**, không phải công thức kết luận root cause. Khi có hai lỗi giống nhau, thu một mẫu lỗi và một mẫu thành công đối chứng cùng route/payload type để tìm sự khác biệt.

### 10.1. Mã hóa ký tự và serializer

| Triệu chứng | Giả thuyết | Bằng chứng cần thu |
|---|---|---|
| Chữ `Xin chÃ o` thay vì `Xin chào` | UTF-8 decode như charset khác | Content-Type/charset, byte sample sandbox, decoder config |
| Chữ `�` ở cuối body | UTF-8 stream bị cắt giữa sequence hoặc malformed bytes | Received byte count, stream completion, decoder error offset |
| JSON parser “invalid UTF-8” | Server không encode UTF-8/bytes hỏng | Actual payload bytes (sandbox), JSON charset contract, transforms |
| BOM khiến parser từ chối | BOM ở đầu payload, parser strict | First bytes, JSON parser profile, source serializer |
| Content-Length nhỏ hơn body UTF-8 thực | Tính length từ ký tự thay bytes | Declared vs actual byte length, serializer calculation |
| Text hiển thị đúng ở browser nhưng hỏng ở Java | Auto-decoding/charset assumptions khác | Actual Content-Type, decoder policy, raw/decoded bytes boundaries |
| HMAC chữ ký không khớp dù nhìn thấy text giống nhau | Unicode normalization, JSON whitespace/order hoặc URL canonicalization khác | Canonical input policy, UTF-8 bytes/test vectors, digest an toàn |
| Query `+` biến thành space ngoài dự kiến | Form URL-encoded vs generic query decoding | Raw request-target sample, framework parser, Content-Type |
| Route bị decode hai lần | Double percent-decoding ở proxy/origin | Raw/decoded path shape trong sandbox, gateway normalization config |

### 10.2. Compression và negotiation

| Triệu chứng | Giả thuyết | Bằng chứng cần thu |
|---|---|---|
| `Content-Encoding: gzip`, response body trông như bytes lạ | Chưa decompress, công cụ đang xem raw | Actual coding header, SDK auto-decompression policy |
| gzip decoder “invalid header” | Header gắn sai, double decompress, corrupt bytes | Payload prefix **sandbox**, compressed size, intermediary transform |
| gzip checksum/trailer mismatch | Truncated/corrupted gzip stream | Stream completion, Content-Length, actual bytes, upstream logs |
| Java lỗi nhưng browser đọc được | Browser auto-decompress, Java client chưa xử lý coding | Request Accept-Encoding và response Content-Encoding ở cả hai clients |
| Chỉ `br` thất bại | Brotli decoder support/config | Actual response coding, SDK version, edge compression |
| Server gửi `zstd` client không hỗ trợ | Negotiation sai hoặc unsupported coding | Request header thực, client capability, response Content-Encoding |
| Response không nén dù Accept-Encoding gzip | Threshold, media type, policy, `identity` | Origin/CDN config, actual response headers, payload size |
| Body decompress ra 200 MB từ transfer 1 MB | High expansion ratio/decompression bomb | Encoded/decoded byte counters, limits, CPU/memory |
| CDN phục vụ gzip cho client chỉ nhận br/identity | Vary/cache variant mismatch | Cache key, Vary, Accept-Encoding, Content-Encoding, edge cache status |
| Content-Encoding chain nhiều lớp | Double compression | Coding order, raw/decoded bytes, gateway pipeline |
| Header list error nhưng body gzip bình thường | HPACK/QPACK/size limit, không phải gzip | HTTP version, header-list size, protocol error code |

### 10.3. HTTP framing và protocol

| Triệu chứng | Giả thuyết | Bằng chứng cần thu |
|---|---|---|
| 200 headers nhưng JSON thiếu dữ liệu | Truncated stream/Content-Length mismatch | Bytes expected/received, stream reset, encoding, upstream flush |
| HEAD có Content-Length nhưng không body | Đúng HTTP semantics | Method HEAD và status, không đợi body |
| 204/304 body rỗng | Đúng HTTP semantics | Status và conditional request/cache contract |
| HTTP/1.1 chunk decode lỗi | Sai chunk size/terminator/trailer | Parser error, stream bytes trong sandbox, proxy framing |
| 400/502 khi ingress chuyển h2→h1 | Protocol translation/framing header mismatch | Gateway protocol logs, header validation, upstream mode |
| h2 RST_STREAM trước `:status` | Stream/protocol/peer close trước response | RST code, headers_received=false, GOAWAY, gateway trace |
| h2 RST_STREAM sau `:status: 200` | Partial response content | DATA bytes, stream completion, origin state |
| h3 QUIC handshake fail | Transport/TLS/UDP path | QUIC error, ALPN, network zone, fallback |
| 421 Misdirected Request | Wrong authority/SNI/connection coalescing | :authority, SNI, certificate, connection reuse |
| `Alt-Svc: h3` nhưng client dùng h2 | Advertisement không bảo đảm adoption | Actual request protocol/ALPN, QUIC support, UDP policy |
| Client configured h2, response.version h1 | ALPN fallback/proxy/server config | Negotiated protocol, proxy selection, per-hop version |
| Proxy CONNECT 200 nhưng API 401 | Hai HTTP exchanges khác nhau | CONNECT status, origin challenge, TLS inner protocol |

### 10.4. Cache, redirect và business

| Triệu chứng | Giả thuyết | Bằng chứng cần thu |
|---|---|---|
| gzip variant có ETag giống identity với different bytes | Strong-validator/representation metadata policy sai | ETag variants, Content-Encoding, cache config |
| Response cũ dù origin đã đổi | CDN/browser cache, replica lag, SW cache | Age/Cache-Control/Vary/ETag, origin version, cache hit |
| Một client nhận HTML sau redirect | Login flow, wrong route/Accept | Hop-by-hop status/Location, final Content-Type |
| Redirect sang origin khác làm mất auth | Client policy strip Authorization cross-origin | Redirect chain sanitized, final status/challenge, origin |
| 202 accepted nhưng job vẫn PENDING | Async business state, không phải charset | Job status/queue/worker evidence |
| 409 Order conflict nhưng body JSON tốt | Business state | Safe problem code, resource state/version |
| 415 Unsupported Media Type | Wrong Content-Type hoặc unsupported request Content-Encoding | Request declared types/codings, API contract |
| 406 Not Acceptable | Không có representation phù hợp negotiation | Accept/Accept-Encoding, server variants |
| Browser fetch reject, cURL works | CORS/preflight/TLS/browser policy | DevTools OPTIONS, Origin, actual GET, network phase |

### 10.5. Không coi bảng là “máy suy root cause”

Một `Content-Encoding: gzip` và `200` cùng tồn tại với stream reset **không tự chứng minh gzip encoder lỗi**. Cần xác định **bytes encoded có đủ đến client không**. Một `:status: 502` trên HTTP/2 không tự chứng minh **origin** phát 502; gateway có thể tạo response. Bằng chứng phải được nối qua **request IDs, timestamps và các hop quan sát được**.

## 11. cURL: đo Content-Encoding và HTTP version thực nhận

cURL rất hữu ích để quan sát HTTP behavior, nhưng **phiên bản và các tùy chọn của cURL binary đang dùng** quyết định hỗ trợ HTTP/2/3, brotli/zstd và danh sách write-out variables. Các ví dụ dưới dùng shell Unix, URL giả định và **không chứa secret thật**. Không chạy trên production endpoint có side effect hoặc ngoài phạm vi được phép.

### 11.1. Quan sát status, version, content type và kích thước

```bash
curl --http1.1 --max-time 15 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} version=%{http_version} type=%{content_type} downloaded=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

Output giả định:

```text
HTTP=200 version=1.1 type=application/json downloaded=1321
```

Đây là **phép đo từ client**, không cho biết origin behind CDN dùng version nào. `size_download` theo định nghĩa write-out của cURL, cần xem liệu response được libcurl decode và cách công cụ tính size; không tự đồng nhất với decoded JSON bytes.

Nếu output `HTTP=000` và cURL có nonzero exit code, có thể không có HTTP response. **000 không phải status server gửi**.

### 11.2. Phân rã thời gian DNS, connect, TLS, TTFB

```bash
curl --http1.1 --max-time 20 \
  --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/v1/orders/812'
```

Ví dụ:

```text
dns=0.012 tcp=0.045 tls=0.133 first_byte=0.320 total=0.390
```

Các giá trị thường là **mốc tích lũy tính từ đầu transfer** theo cURL, không phải từng duration độc lập. Nếu connection reuse/proxy/redirect được dùng, ý nghĩa chi tiết còn phụ thuộc flow. Một `time_appconnect=0` không tự chứng minh request không dùng TLS — nó có thể tái sử dụng connection, hoặc có cấu hình/hop khác.

### 11.3. Yêu cầu và tự giải nén bằng --compressed

```bash
curl --compressed --max-time 10 \
  --silent --show-error \
  'https://api.example.test/v1/health'
```

Tùy build, `--compressed` quảng bá những content codings mà cURL hỗ trợ và **tự giải nén response** khi server dùng coding đó. Nếu server trả gzip, body in ra terminal (nếu là text) thường đã được decode ở cấp content coding.

**Không dùng lệnh này với dữ liệu riêng hoặc payload lớn trên terminal chung**: response có thể chứa PII hoặc JSON token. Trong môi trường chẩn đoán, ưu tiên `--output /dev/null` với write-out metadata thay vì in body.

### 11.4. Gửi Accept-Encoding thủ công khác --compressed

```bash
curl --http1.1 --max-time 10 \
  --header 'Accept-Encoding: gzip' \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} size=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

Lệnh trên yêu cầu gzip qua header, nhưng **không giống** cơ chế tự giải nén của `--compressed`. Tùy libcurl options, body khi tải có thể vẫn là gzip bytes; không đẩy binary body ra terminal để “xem JSON”.

Muốn so sánh dạng `identity` và gzip một cách có kiểm soát:

```bash
curl --http1.1 --max-time 10 \
  --header 'Accept-Encoding: identity' \
  --silent --show-error --output /dev/null \
  --write-out 'identity_status=%{http_code} size=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'

curl --http1.1 --compressed --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'compressed_status=%{http_code} size=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

**Không kết luận compression ratio bằng cách trừ hai `size_download` mà không hiểu decoder/cURL measurement.** Hai requests có thể khác representation version, cache hit, cookies, headers, status hoặc cURL automatic decoding. Đo encoded/decoded bytes ở các vị trí xác định và giữ payload constant trong sandbox.

### 11.5. Đọc response headers một cách an toàn

```bash
curl --http1.1 --max-time 10 --head \
  'https://api.example.test/v1/orders/812'
```

`--head` gửi HEAD, **không phải GET rồi giấu body**. Với endpoint khác nhau, HEAD có thể có headers hoặc status khác do contract/middleware. Nếu cần khảo sát đúng GET headers, có thể dùng `--dump-header` với output tách riêng trong sandbox, nhưng **phải redact** trước khi lưu/chia sẻ.

Headers có thể chứa `Set-Cookie`, auth challenge details hoặc `Location` với signed URL. **Không paste nguyên `-i`/`-v`/`--trace` output vào ticket** khi có credential thật.

### 11.6. Yêu cầu HTTP/1.1 và kiểm tra actual version

```bash
curl --http1.1 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'requested=h1 actual=%{http_version} status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

Với HTTP/1.1, `http_version` thường thể hiện `1.1` khi request hoàn tất đúng version. Điều này chỉ xác nhận **client–server endpoint hiện được kết nối**, có thể là CDN hoặc proxy, không phải toàn bộ upstream.

### 11.7. Yêu cầu HTTP/2

```bash
curl --http2 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'requested=h2 actual=%{http_version} status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

`--http2` yêu cầu build có HTTP/2 support và sẽ thương lượng protocol theo TLS/ALPN khi HTTPS. **Kiểm tra output actual**; flag không chứng minh server đã chọn h2.

Nếu `--http2` không được build hỗ trợ, cURL có thể báo lỗi trước request; đó là **client tooling capability**, không phải origin 500.

### 11.8. Yêu cầu HTTP/3 khi build có hỗ trợ

```bash
curl --http3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'requested=h3 actual=%{http_version} status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

Tùy version, `--http3` có thể thử QUIC và fallback sang HTTP/2/1.1; `--http3-only` nếu được build hỗ trợ có semantics nghiêm ngặt hơn. Luôn xem **actual version** và cURL exit code. Không kết luận HTTP/3 hỏng nếu binary chưa hỗ trợ QUIC hoặc network chặn UDP.

### 11.9. Kiểm tra phiên bản trên từng redirect

```text
Attempt 1: https://old.example.test -> 301
Attempt 2: https://api.example.test -> 200

Potential client observations:
  first hop: h2
  second hop: h3 (or h1/h2)
```

Nếu dùng cURL `--location`, output `%{http_version}` có thể mô tả phiên bản của transfer được báo cáo, **không tự cung cấp mọi hop**. Muốn chẩn đoán, đo từng URL/hop có kiểm soát, ghi status/method/sanitized Location và protocol. Không in full redirect URI nếu nó mang token/code.

### 11.10. Kiểm tra proxy CONNECT riêng

Một số phiên bản cURL cung cấp `%{http_connect}`:

```bash
curl --http1.1 --max-time 12 \
  --proxy 'http://proxy.example.test:3128' \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{http_connect} response=%{http_code} version=%{http_version}\n' \
  'https://api.example.test/v1/orders/812'
```

Nếu `CONNECT=407`, origin có thể chưa nhận GET; nếu CONNECT 200 và origin trả 401, đó là hai authentication boundaries khác nhau. Không đặt proxy password vào URL khi chia sẻ lệnh.

### 11.11. Quan sát byte sizes nhưng không in raw payload

Trong cURL, các biến như `%{size_download}`, `%{size_header}`, `%{time_total}` giúp thấy đường truyền; nhưng **metric semantics và auto decoding** có thể thay đổi tùy version/tùy chọn. Với browser DevTools có thể có **Transferred** và **Resource** size, phản ánh compressed/decoded và cache theo cách riêng.

Một báo cáo nên ghi:

```text
Tool: curl <version/build capabilities>
HTTP version: 2
Request Accept-Encoding: [summary]
Response Content-Encoding: gzip
Encoded bytes: [observed at edge if available]
Decoded bytes: [observed after decode if available]
Response completed: yes/no
Content-Type: application/json
Status: 200
```

Không tự điền `encoded bytes` từ số `String.length()` hoặc mặc định `size_download` luôn là decoded size.

### 11.12. cURL exit code không phải HTTP status

```text
curl exit 6  -> DNS resolution problem (typical)
curl exit 7  -> connect failure (typical)
curl exit 28 -> timeout (phase needs investigation)
curl exit 35 -> SSL connection error
curl exit 60 -> certificate verification problem
```

Một cURL request có thể kết thúc process exit code 0 dù nhận HTTP 404, trừ khi dùng options như `--fail`/`--fail-with-body`. Không trộn **CLI exit code**, **HTTP status code**, **gateway vendor status** và **application business code**.

### 11.13. Các điều không nên làm chỉ để lấy bằng chứng

- Không dùng `curl --insecure` hoặc `-k` để bỏ TLS validation vì “hết lỗi handshake”.
- Không đặt access token/API key trong query/URL.
- Không bật `--trace` trên production credentials nếu chưa có đường redaction được phê duyệt.
- Không lưu HAR/cURL headers có `Authorization`/`Set-Cookie` vào ticket mở rộng.
- Không gửi request nén cực lớn/zip bomb để thử limit trên production.
- Không tự động retry POST/PATCH có side effect chỉ để so sánh compression/protocol.
- Không ép HTTP/3 nếu công cụ/network không hỗ trợ và rồi quy lỗi cho server.

## 12. Java 11 HttpClient: ghi actual version, headers an toàn và body completion

Trong Java 11, `java.net.http.HttpClient` cung cấp response status, HTTP version và headers. Tuy nhiên **thông tin decompression và bytes ứng dụng nhìn thấy phụ thuộc HTTP stack/decoder**. Ví dụ dưới:

- Chỉ gọi endpoint GET giả định.
- Yêu cầu `Accept-Encoding: identity` để thử response không nén.
- Dùng `BodyHandlers.ofInputStream()` và đọc tối đa **64 KiB** trong sandbox.
- Ghi actual `response.version()`.
- Ghi **Content-Type/Content-Encoding có hay không** và size, không in credential/body.
- Phân biệt **nhận headers** và **đọc stream hoàn chỉnh**.
- Kiểm tra UTF-8 nghiêm ngặt **chỉ nếu coding identity/không có** và content type phù hợp; **không parse JSON**.

### 12.1. Mã ví dụ Java 11+

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import java.util.UUID;

public final class EncodingVersionDiagnostics {
    private static final int MAX_SAMPLE_BYTES = 64 * 1024;
    private static final String ROUTE =
            "GET /v1/orders/{orderId}";

    static boolean isStrictUtf8(byte[] bytes) {
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes));
            return true;
        } catch (CharacterCodingException ex) {
            return false;
        }
    }

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest.Builder requestBuilder = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .GET();

        // Token sandbox tùy chọn. Không log token/header map.
        String token = System.getenv("ACCESS_TOKEN");
        if (token != null && !token.isBlank()) {
            requestBuilder.header("Authorization", "Bearer " + token);
        }

        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();
        boolean headersReceived = false;

        try {
            HttpResponse<InputStream> response = client.send(
                    requestBuilder.build(),
                    HttpResponse.BodyHandlers.ofInputStream());
            headersReceived = true;

            int status = response.statusCode();
            String actualHttpVersion =
                    response.version().toString();
            String type = response.headers()
                    .firstValue("Content-Type").orElse("");
            String encoding = response.headers()
                    .firstValue("Content-Encoding").orElse("");
            String declaredLength = response.headers()
                    .firstValue("Content-Length").orElse("absent");

            // Chỉ log metadata đã chuẩn hóa, không log raw headers.
            boolean jsonType = type.toLowerCase(Locale.ROOT)
                    .startsWith("application/json");
            boolean contentCodingAbsentOrIdentity =
                    encoding.isEmpty()
                    || encoding.equalsIgnoreCase("identity");

            System.out.println("requestId=" + requestId
                    + " route=" + ROUTE
                    + " status=" + status
                    + " actualVersion=" + actualHttpVersion
                    + " jsonMediaType=" + jsonType
                    + " encodingPresent=" + !encoding.isEmpty()
                    + " contentLengthPresent="
                    + !"absent".equals(declaredLength));

            ByteArrayOutputStream collected =
                    new ByteArrayOutputStream();
            boolean exceededLimit = false;

            try (InputStream body = response.body()) {
                byte[] block = new byte[4096];
                int read;
                while ((read = body.read(block)) != -1) {
                    if (collected.size() + read > MAX_SAMPLE_BYTES) {
                        exceededLimit = true;
                        break;
                    }
                    collected.write(block, 0, read);
                }
            }

            if (exceededLimit) {
                System.out.println("requestId=" + requestId
                        + " sample_limit_exceeded=true");
                // Chủ động dừng đọc: KHÔNG coi body đã hoàn tất.
            } else {
                byte[] bodyBytes = collected.toByteArray();
                System.out.println("requestId=" + requestId
                        + " observedBodyBytes=" + bodyBytes.length
                        + " endOfStreamReached=true");

                if (jsonType && contentCodingAbsentOrIdentity
                        && status != 204 && status != 304) {
                    System.out.println("requestId=" + requestId
                            + " strictUtf8Valid="
                            + isStrictUtf8(bodyBytes));
                }
            }
        } catch (IOException ex) {
            System.err.println("requestId=" + requestId
                    + " route=" + ROUTE
                    + " headersReceived=" + headersReceived
                    + " ioErrorType="
                    + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.err.println("requestId=" + requestId
                    + " interrupted=true");
        } finally {
            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - started).toMillis();
            System.out.println("requestId=" + requestId
                    + " elapsedMs=" + elapsedMs);
        }
    }
}
```

### 12.2. Cách đọc kết quả

Output giả định:

```text
requestId=... route=GET /v1/orders/{orderId} status=200 actualVersion=HTTP_2 jsonMediaType=true encodingPresent=false contentLengthPresent=true
requestId=... observedBodyBytes=780 endOfStreamReached=true
requestId=... strictUtf8Valid=true
requestId=... elapsedMs=132
```

Ý nghĩa:

- HTTP/2 **thực nhận** từ `response.version()` trên kết nối của Java HTTP client.
- Response báo JSON và **không có Content-Encoding**; request có gửi `identity` nhưng vẫn phải quan sát response thực.
- 780 là bytes mà **InputStream đã cung cấp tới ứng dụng**, không khẳng định luôn bằng network wire bytes khi các lớp có transforms.
- UTF-8 decoder chấp nhận bytes **không đồng nghĩa JSON syntax/schema hợp lệ**.
- Mẫu chỉ cho biết hết stream khi quá trình đọc đã trả EOF; HTTP library có thể ném lỗi framing trước EOF.

### 12.3. Vì sao không parse JSON ngay trong ví dụ này?

Java 11 standard library không cung cấp một JSON parser ứng dụng đầy đủ như một thư viện chuyên dụng. Chúng ta cố ý dừng ở **decoding/HTTP diagnostics** để tránh đồng nhất:

```text
UTF-8 well-formed  != valid JSON
Valid JSON         != schema valid
Schema valid       != business success
HTTP status 200    != body complete in all failure paths
```

Production nên dùng JSON library đáng tin, parser limits và kiểm soát stream lifecycle; nếu cần phát hiện malformed JSON thì thu **exception category/offset** thay vì dump raw body.

### 12.4. Giới hạn của mẫu

1. `Accept-Encoding: identity` là yêu cầu negotiation, **không bảo đảm** mọi server/intermediary đáp đúng. Vì vậy code vẫn kiểm tra Content-Encoding.
2. Mẫu **không thực hiện gzip/br/zstd decoding**. Nếu header có coding khác identity, không được coi bytes đó là UTF-8 JSON.
3. Mẫu không tính full encoded-vs-decoded size khi SDK/proxy tự biến đổi; muốn đo cần telemetry ở chặng trước và sau decoder.
4. Nếu limit 64 KiB bị vượt, code **cố ý đóng stream**; đó là sample bị dừng, không phải bằng chứng server truncated.
5. Java 11 HttpClient chuẩn hỗ trợ HTTP/1.1 và HTTP/2, **không có HTTP/3** trong API chuẩn này.
6. `HttpClient.Version.HTTP_2` là preference, response có thể là HTTP/1.1 do fallback.
7. Ví dụ chỉ dùng GET; không nhân bản request POST/payment để kiểm tra compression hay retry.
8. Output request ID được sinh ngẫu nhiên trong process, không lấy raw token làm correlation.
9. Content-Length “present” không đủ để kiểm tra declared bytes; muốn kiểm chứng cần parse value hợp lệ và hiểu content coding/stack behavior.

### 12.5. Java: giải gzip đúng cách ở một test vector đã biết

Trong sandbox, nếu **chắc chắn** input là gzip bytes và HTTP stack **chưa** tự giải nén, có thể dùng `GZIPInputStream`:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

static byte[] decodeGzipLimited(byte[] encoded, int maxDecoded)
        throws IOException {
    try (GZIPInputStream gzip = new GZIPInputStream(
            new ByteArrayInputStream(encoded));
         ByteArrayOutputStream out = new ByteArrayOutputStream()) {
        byte[] block = new byte[4096];
        int n;
        while ((n = gzip.read(block)) != -1) {
            if (out.size() + n > maxDecoded) {
                throw new IOException("Decoded size limit exceeded");
            }
            out.write(block, 0, n);
        }
        return out.toByteArray();
    }
}
```

Đây là **phương thức minh họa đặt bên trong một class**, không phải file Java độc lập thứ hai. Nó thực hiện giới hạn decoded bytes, nhưng production còn cần **compressed input limits, CPU/deadline, stream timeout, decompression ratio policy và exception handling**. Không gọi phương thức này trên body đã auto-decompressed.

### 12.6. Ghi trace header thông minh

Một event:

```json
{
  "event": "http_response_received",
  "route": "GET /v1/orders/{orderId}",
  "status": 200,
  "httpVersion": "HTTP_2",
  "contentType": "application/json",
  "contentEncoding": "gzip",
  "encodedBytes": 3072,
  "decodedBytes": 12288,
  "bodyCompleted": true,
  "requestId": "req-82e1"
}
```

Chỉ ghi hai kích thước nếu **đã đo ở đúng ranh giới decoder**; không bịa từ Content-Length hoặc `String.length()`. Số liệu trong JSON trên là giả định để giải thích schema. Cần làm sạch các header values và không log `Authorization`, `Cookie`, `Set-Cookie`, raw path/query hoặc response body.

## 13. Browser DevTools và JavaScript: decoded body khác transfer size

### 13.1. Browser có thể giải nén cho ứng dụng

Một browser gửi:

```http
GET /v1/orders/812 HTTP/2
Accept: application/json
Accept-Encoding: gzip, deflate, br

```

**Lưu ý:** đoạn trên chỉ là **hình biểu diễn logic**, không phải HTTP/2 wire request line. Một browser thật sẽ dùng pseudo-headers ở HTTP/2; header `Accept-Encoding` được browser quản lý theo khả năng hỗ trợ.

Server/CDN chọn:

```text
:status: 200
content-type: application/json
content-encoding: br
```

Browser thường tự giải mã Brotli trước khi `fetch().json()` parse JSON. Vì thế:

```javascript
const response = await fetch("/v1/orders/812");
const data = await response.json();
```

có thể hoạt động dù raw body trên wire là Brotli bytes. **Không gọi browser network body hiển thị trong DevTools là raw QUIC/H2 payload** khi công cụ đã decode.

### 13.2. Browser DevTools: những cột cần xem

Tùy Chromium/Firefox/Safari và phiên bản, Network panel có thể có:

- **Protocol:** h2/h3/http/1.1 cho request ở phía browser, khi được cung cấp.
- **Status:** HTTP status nhận được hoặc dấu hiệu bị chặn/huỷ.
- **Type:** fetch, document, preflight, image, v.v.
- **Transferred/Size:** bytes truyền qua mạng và kích thước resource có thể khác nhau do nén/cache.
- **Timing:** queueing, DNS, connect, SSL, waiting/TTFB, download.
- **Response Headers:** Content-Type, Content-Encoding, Content-Length, Vary, cache status, Alt-Svc.
- **Initiator:** source của request trong script/document.

Mục tiêu không phải chép tất cả giá trị vào ticket mà là **giữ phiên bản, fields và numbers cần để phân biệt giả thuyết**. HAR export có thể chứa URL, cookies, credentials và body nên cần redaction/ủy quyền trước khi chia sẻ.

### 13.3. DevTools thấy h3 nhưng origin báo h1

Đó có thể là topology hoàn toàn hợp lệ:

```text
DevTools Protocol: h3
CDN edge: incoming h3, outgoing h2
Gateway: incoming h2, outgoing h1
Origin log: HTTP/1.1
```

Để khẳng định, cần trace/request ID và logs từ từng hop. Browser **chỉ biết chặng của browser tới endpoint mà nó kết nối**, không thể suy upstream protocol chính xác chỉ từ cột Protocol.

### 13.4. JavaScript không tự chọn Accept-Encoding trong browser

`Accept-Encoding` là **forbidden request header name** do browser/network stack kiểm soát trong Fetch; frontend script thông thường không thể tự tùy ý đặt:

```javascript
// CỐ Ý SAI/không nên dựa vào:
fetch("/api", {
  headers: { "Accept-Encoding": "gzip" }
});
```

Muốn test identity vs gzip/br một cách chính xác, dùng cURL/HTTP client được kiểm soát và so sánh request headers thực. Không suy từ việc source JavaScript không có `Accept-Encoding` rằng browser đã gửi header rỗng.

### 13.5. Fetch: tách lỗi HTTP với lỗi parse sau response

Ví dụ JavaScript phân loại được lỗi:

```javascript
async function diagnoseOrder() {
  let response;
  try {
    response = await fetch("/v1/orders/812", {
      headers: { "Accept": "application/json" },
      redirect: "error"
    });
  } catch (error) {
    // Có thể DNS/TLS/network/CORS/redirect block.
    // Không có Response object để đọc HTTP status.
    return { kind: "fetch_rejected" };
  }

  const status = response.status;
  const contentType =
    (response.headers.get("Content-Type") || "")
      .split(";", 1)[0].trim().toLowerCase();

  if (status === 204 || status === 304) {
    return { kind: "no_response_content", status };
  }
  if (!response.ok) {
    return { kind: "http_error", status };
  }
  if (contentType !== "application/json") {
    return { kind: "wrong_media_type", status, contentType };
  }

  try {
    const data = await response.json();
    return { kind: "ok", status, data };
  } catch (error) {
    // Fetch đã có Response; lỗi xảy ra lúc đọc/parse body.
    return { kind: "body_read_or_json_parse_error", status };
  }
}
```

Phần `catch` thứ hai có thể do body stream fail, decoder fail hoặc JSON malformed; muốn tách tiếp phải có **browser Network/Console, stream error, status/headers và content completion evidence**. Không dump response body nếu chứa dữ liệu riêng.

### 13.6. Response.text() và charset trong browser

Fetch `Response.text()` dùng UTF-8 decoding theo Fetch body methods; nó không phải một thư viện tùy ý chuyển sang mọi charset được khai báo. Với legacy text encoding khác UTF-8, người dùng có thể cần đọc `arrayBuffer()` và dùng `TextDecoder` được cấu hình theo contract.

Ví dụ cho **bytes đã được HTTP stack xử lý content coding**:

```javascript
const response = await fetch("/v1/legacy-text");
const bytes = new Uint8Array(await response.arrayBuffer());
const text = new TextDecoder("utf-8", {
  fatal: true
}).decode(bytes);
```

Nếu server thật dùng legacy charset, thay tên charset trong `TextDecoder` **chỉ sau khi xác minh contract và raw bytes**, không tự thử đoán để dữ liệu “có vẻ đúng”. Code trên không nên áp dụng trực tiếp cho API chứa bí mật trên một site không tin cậy; không console.log body.

### 13.7. CORS có thể che response metadata với JavaScript

Trong cross-origin request, ngay cả khi gateway thực sự trả 401/403 hoặc `Content-Encoding`, browser có thể không cho JavaScript đọc một số headers nếu không được expose theo CORS policy:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Encoding, X-Request-ID
Vary: Origin
```

`Access-Control-Expose-Headers` cho phép JS đọc những headers được phép theo policy, **không cấp quyền truy cập tài nguyên**. CORS preflight xảy ra khi cần; chỉ nhờ `response.headers.get("Content-Encoding")` trả null **không chứng minh** server không gửi header nếu response là cross-origin và header không được expose.

### 13.8. OPTIONS preflight khác GET thật

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Nếu OPTIONS nhận `401` và GET không được gửi, vấn đề trước tiên là **preflight/CORS policy**, không phải gzip JSON của GET. Cần tách request attempts ở Network panel; OPTIONS không có body JSON của GET để decode.

### 13.9. Service Worker và cache thay đổi nguồn response

Response có thể do Service Worker/cache trả mà **không chạm origin**:

```text
DevTools: from ServiceWorker
Application: received cached JSON
Origin: no matching request ID
```

Không quy “origin không có log” thành lỗi origin bị mất request. Kiểm tra Service Worker scope/version, cache key, freshness/authorization isolation và response metadata.

### 13.10. Không phụ thuộc một browser làm chuẩn

Browser versions, platform codec support, network path, proxy, policy, extensions và DevTools instrumentation khác nhau. Khi “Chrome được, Java không”:

1. So sánh **request Accept-Encoding thực tế**, không source code chỉ định.
2. So sánh response Content-Encoding/Type.
3. So sánh actual protocol h1/h2/h3 ở chặng client.
4. So sánh auto-decompression.
5. So sánh đường đi proxy/CDN/cache.
6. So sánh redirect/auth/session/CORS policy.
7. So sánh bytes sau decode và stream completion nếu có.

Đừng thay serializer của server khi chưa biết hai clients có thật đang nhận **cùng representation variant và cùng hop** hay không.

## 14. Cache và Content-Encoding: Vary, ETag, 304 và biến thể đã nén

### 14.1. Cùng URI có thể có các representation variants

Hai requests:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept-Encoding: gzip

```

và:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept-Encoding: identity

```

có thể nhận cùng nội dung logic nhưng **representation data bytes khác nhau**. Cache cần chọn đúng variant theo rules. Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "catalog-v7-gzip"
Cache-Control: public, max-age=60

<COMPRESSED_OCTETS>
```

Một identity variant có thể dùng validator khác:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "catalog-v7-identity"
Cache-Control: public, max-age=60

{"version":7}
```

**Ví dụ chỉ là minh họa validators; ETag values là opaque strings theo server contract.**

### 14.2. Strong ETag và content-coded representations

Gzip và identity variants có **representation bytes khác nhau**. Không tái sử dụng một **strong validator** để khẳng định byte-for-byte equivalence cho hai content-coded variants không giống bytes, vì có thể phá range/revalidation semantics. Một server có thể dùng distinct strong ETags hoặc weak validators khi thích hợp theo HTTP caching rules.

**Không suy từ ETag string giống nhau rằng bytes chắc chắn giống nhau.** Kiểm tra định nghĩa validator, Content-Encoding, response selection và origin/CDN transformation.

### 14.3. Vary: Accept-Encoding để chọn đúng cache variant

`Vary: Accept-Encoding` thông báo cache rằng header này ảnh hưởng đến representation selection. Nếu intermediary bỏ Vary, cache key không phân biệt variants hoặc thay Content-Encoding mà không cập nhật metadata, một client không hỗ trợ br có thể nhận br bytes rồi parse fail.

**Bằng chứng cần thu:**

- Actual request `Accept-Encoding`.
- Response `Content-Encoding`.
- `Vary` và cache key configuration.
- Cache hit/miss/Age/status per edge.
- ETag/Last-Modified và body lengths.
- Origin response vs cached response cho cùng safe test vector.

### 14.4. Cache hit không giải thích toàn bộ network time

Một cache hit có thể tiết kiệm upstream latency nhưng client vẫn mất thời gian ở TLS/QUIC, network transfer, decompression hoặc JSON parsing. Khi so p95 của compressed vs identity, tách:

```text
TTFB
encoded bytes transferred
download duration
decompression CPU duration
JSON parsing duration
app render duration
```

Một gzip response có encoded bytes nhỏ hơn nhưng CPU decode tốn hơn; không kết luận gzip luôn nhanh hơn trong mọi workload.

### 14.5. 304 Not Modified không mang content

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v7-gzip"
Accept-Encoding: gzip

```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7-gzip"
Vary: Accept-Encoding
Cache-Control: public, max-age=60

```

**Không có response body để decompress.** Cache/client sử dụng **stored representation** hợp lệ theo revalidation rules. Một client tự chạy gzip decoder trên `304` và báo EOF là lỗi sử dụng HTTP semantics.

### 14.6. Authenticated/private resources không được share sai người

Một response private:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: private, no-store

<PRIVATE_COMPRESSED_JSON>
```

Có thể có `Vary: Accept-Encoding` khi cần, nhưng **Vary theo compression không thay authorization isolation**. Cache phục vụ JSON của Alice cho Bob là rò dữ liệu nghiêm trọng dù Content-Encoding đúng.

Với requests có `Authorization`, shared caching chịu restrictions theo RFC 9111; với Cookie/custom API keys, cache policy cần đánh giá rõ. `ETag`/`304` không được bỏ qua quyền của user bị revoke.

### 14.7. Cache transformation làm thay validator và length

Nếu CDN lấy JSON identity từ origin rồi gzip cho client:

```text
Origin:
  Content-Type: application/json
  Content-Encoding: absent
  body: 12 KiB UTF-8

CDN to client:
  Content-Type: application/json
  Content-Encoding: gzip
  body: 3 KiB encoded
```

CDN phải làm metadata/framing/caching phù hợp, bao gồm **Content-Length nếu có, Content-Encoding, Vary và validators**. Khi debug mismatch chỉ ở edge, so request ID, coding và byte counts **của cả hai chặng**.

### 14.8. 206, ranges và cache

Byte-range requests hoạt động trên selected representation data. Nếu một client lưu identity bytes nhưng lấy tiếp range của gzip representation, file sẽ hỏng. Với downloads cần resume, bảo đảm **validator/Content-Encoding/Range/If-Range** nhất quán giữa attempts. Khi cần, dùng identity representation cho range theo API contract.

## 15. Redirect, content negotiation, lỗi HTTP và các trường hợp dễ đánh lạc hướng

### 15.1. Một redirect có thể đổi cả protocol, host và response coding

```text
Attempt 1:
  GET https://old.example.test/v1/catalog
  Protocol: HTTP/2
  Response: 301 Location: https://api.example.test/v1/catalog

Attempt 2:
  GET https://api.example.test/v1/catalog
  Protocol: HTTP/3
  Response: 200 Content-Encoding: br
```

Nếu công cụ chỉ hiển thị **final response**, người điều tra có thể thấy h3/br mà tưởng request ban đầu đã dùng h3/br. Cần ghi **từng hop**: method, status, sanitized Location origin/path, actual HTTP version, request Accept-Encoding, response Content-Encoding.

### 15.2. Redirect đổi method và body

`301/302` có những hành vi legacy trong clients; `303 See Other` thường hướng user agent dùng GET sau một POST, còn `307/308` giữ method/body theo semantics. Nếu upload body đã gzip bị redirect:

- Client có phát lại body encoded bytes được không?
- Content-Encoding/Content-Length có còn đúng?
- Có gửi Authorization hoặc Cookie sang origin khác không?
- Token audience có phù hợp?
- Request đầu đã gây side effect trước khi redirect chưa?

Không tự auto-follow redirect với POST chứa payment/password/refresh token khi chưa có policy và idempotency/reconciliation.

### 15.3. SSO login HTML có thể thành “JSON decode error”

```text
GET /api/orders -> 302 Location: /login
Client follows -> 200 text/html
Client calls JSON parser -> unexpected token '<'
```

Không sửa UTF-8/gzip nếu Content-Type cuối là `text/html` do login flow. Kiểm tra **status từng hop, Content-Type, session state, redirect policy** và đảm bảo client nhận đúng API response contract.

### 15.4. 406 Not Acceptable và 415 Unsupported Media Type

`406` có thể liên quan **response content negotiation** khi server không có representation phù hợp với những điều client chấp nhận. Ví dụ client chỉ nhận XML nhưng API chỉ có JSON.

`415` liên quan **request representation** không được hỗ trợ (media type hoặc content coding theo context), ví dụ:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: br

<COMPRESSED_JSON>
```

Nếu server chỉ hỗ trợ request identity/gzip, nó có thể từ chối br. Điều tra **Content-Type và Content-Encoding** như hai trục khác nhau. Không refresh Bearer token để sửa một codec mismatch.

### 15.5. 400 do framing khác 422 do business data

Một HTTP parser có thể trả 400 do malformed request syntax/headers. API business service có thể trả 422 vì amount âm dù request JSON parse đúng. Cùng một client có thể gặp cả hai:

```text
Malformed framing           -> 400, chặn trước controller
Valid body, wrong media     -> 415, route/parser contract
Valid JSON, amount -1000    -> 422 theo API contract
Valid JSON, order SHIPPED   -> 409 theo API contract
Valid object, missing scope -> 403/404 theo policy
No valid credential         -> 401 + challenge
```

Chẩn đoán theo **status/reason code/response emitter** trước khi kết luận “nén hỏng” vì request thất bại.

### 15.6. 502/504 và body bị cắt

Một CDN có thể trả 502 khi không thể parse upstream HTTP response; nó có thể trả 504 khi upstream không đáp trong deadline. Nếu origin đã gửi headers nhưng stream content hỏng, client có thể thấy:

- 502 do gateway tạo thay cho upstream.
- 200 headers rồi reset stream/EOF khi body chưa đủ.
- 504 khi gateway timeout trước upstream response.
- Exception không có HTTP response khi network đóng trước final headers.

**Bằng chứng:** gateway upstream status/error phase, origin response bytes, Content-Length/Encoding, stream completion, timers và request ID. Không gán mọi lỗi gzip thành 502 hoặc mọi 502 thành gzip error.

### 15.7. 429/503 và Retry-After không liên quan content coding

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

Đây là **rate limit**. Một response 429 có body rỗng không phải gzip decoder fail. `503` cũng có thể kèm `Retry-After`. Khi retriable, dùng deadline/budget/backoff và method safety; không retry POST chứa side effects chỉ vì codec test thất bại.

### 15.8. API trả 200 nhưng business still PENDING

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobState":"PENDING"}
```

JSON có thể decode đúng và HTTP status là 200, nhưng nghiệp vụ chưa hoàn tất. `202 Accepted` cũng có thể chỉ có nghĩa job được nhận để xử lý sau. **Không lẫn codec success, transport success và business completion.**

### 15.9. Content-Encoding và Content-Range có thể ảnh hưởng download managers

Nếu download manager mong resume từ byte offset 1,000 của uncompressed file nhưng CDN trả range theo gzip-coded representation, nội dung nối lại không khớp. Điều tra cần biết:

- Requested Range/If-Range.
- Chosen Content-Encoding.
- ETag/Last-Modified của selected representation.
- Response 206/200/416 và Content-Range.
- Encoded bytes đã được lưu.

Không lấy offset của **decoded bytes** áp thẳng lên một **encoded representation**.

### 15.10. Đọc Content-Encoding khi request HEAD

Một HEAD response có thể mô tả metadata của GET representation cùng điều kiện, ví dụ Content-Type/Content-Encoding, nhưng **không có content body**. Nó hữu ích để kiểm tra server chọn variant, song một số endpoints/gateways có behavior khác và HEAD không thay GET sample khi cần đo compressed bytes thực.

## 16. Observability: log, metrics, trace để nhìn thấy version và coding theo hop

### 16.1. Tạo event an toàn thay vì dump headers

Ví dụ structured event tại gateway:

```json
{
  "timestamp": "2026-11-29T10:01:00Z",
  "event": "http_exchange_complete",
  "service": "edge-gateway",
  "route": "GET /v1/orders/{orderId}",
  "status": 200,
  "incomingHttpVersion": "HTTP/3",
  "upstreamHttpVersion": "HTTP/2",
  "requestAcceptEncoding": "gzip, br",
  "responseContentEncoding": "br",
  "responseContentType": "application/json",
  "upstreamEncodedBytes": 12288,
  "downstreamEncodedBytes": 3012,
  "responseBodyCompleted": true,
  "requestId": "req-82e1",
  "durationMs": 44
}
```

Đây là **schema minh họa**; chỉ có ý nghĩa nếu instrument thực sự đo `upstreamEncodedBytes` và `downstreamEncodedBytes` ở ranh giới chính xác. Mọi số liệu là ví dụ, không phải benchmark. Tên fields không phải OpenTelemetry semantic conventions bắt buộc.

**Không** ghi toàn bộ request/response header maps, raw URI query, Cookie/Set-Cookie, Authorization hay body token. Chuẩn hóa Content-Type/Encoding values theo allowlist và giới hạn length/charset nếu lấy từ peer không tin cậy.

### 16.2. Bằng chứng tối thiểu cho một incident codec

```yaml
incident: "INC-ENC-009"
timestamp_utc: "2026-11-29T10:01:00Z"
route: "GET /v1/orders/{orderId}"
method: "GET"
client_type: "Java11-HttpClient"
request_id: "req-82e1"
response_status: 200
http_version_observed: "HTTP_2"
request_accept_encoding: "identity"
response_content_encoding: "gzip"
response_media_type: "application/json"
charset_assumption: "UTF-8 by JSON contract"
content_length_declared: "unknown"
body_completed: false
body_error: "gzip decoder premature EOF"
encoded_bytes_observed: "unknown"
decoded_bytes_observed: "unknown"
next_evidence:
  - "upstream response completion"
  - "gateway compressed byte counter"
  - "TLS/HTTP hop protocol"
raw_credentials: "[NOT COLLECTED]"
```

Không điền `encoded_bytes_observed` bằng kích thước của Java String và không điền “gzip codec bug confirmed” trước khi thấy stream completion/coding evidence. Ghi rõ giá trị **unknown** khi công cụ không thể quan sát.

### 16.3. Các metrics có ích

| Metric | Labels có kiểm soát | Câu hỏi trả lời |
|---|---|---|
| HTTP requests total | route, method, status class, HTTP version | Lỗi tập trung ở h2/h3 hay route nào? |
| Request duration histogram | route, status, version, zone | p95/p99 có khác theo protocol? |
| Encoded response bytes histogram | route, coding, status | Dung lượng transfer thay đổi thế nào? |
| Decoded response bytes histogram | route, coding | Expansion ratio/limit có nguy hiểm? |
| Decompression errors total | coding, error category, client type | Lỗi codec tập trung ở client nào? |
| Header decoder errors total | version, error code | HPACK/QPACK failure? |
| HTTP stream reset total | version, direction, reset category | Có lỗi body completion? |
| TLS/QUIC handshake failures | protocol, reason class, zone | Không có HTTP response ở đâu? |
| Compression CPU time | coding, service, route | Nén có gây quá tải không? |
| Cache hit/miss | route, variant/coding, zone | Cache có sai variant? |
| Redirect count | route, outcome | Nhiều hops có làm đổi protocol/coding? |

Không dùng full URL, user ID, order ID, session ID hoặc token làm **metric labels** vì rò thông tin và cardinality explosion. Một body length rất lớn nên đưa vào histogram buckets, không phải một label string duy nhất mỗi request.

### 16.4. Distributed tracing với ranh giới coder rõ

```text
Trace OP-812
  Browser request [h3, Accept-Encoding br,gzip]      190 ms
    CDN edge [downstream h3, upstream h2]           105 ms
      Gateway [upstream h1, identity response]       80 ms
        Orders API [serialize JSON UTF-8]            50 ms
      Gateway response serialization                10 ms
    CDN compression br                              12 ms
  Browser transfer + decompression + parse          75 ms
```

Đây là ví dụ khái niệm: browser side span không tự có mặt trong server trace nếu instrumentation/propagation không được thiết lập. **Không cộng bừa nested span durations** vì parent đã chứa child, và timestamps cross-host có thể lệch clock.

Các span attributes nên mô tả **coding, version, bytes, time, status và error type**, không ghi raw JSON hoặc security credentials.

### 16.5. W3C trace context không chứng minh identity

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

`traceparent` giúp nối spans theo W3C Trace Context, nhưng là input có thể do client tự gửi; gateway phải validate theo trust policy. **Trace ID không phải bearer token, user ID hay bằng chứng phân quyền**. Nó không nên được dùng làm metric label có cardinality cao.

### 16.6. Sampling và clock skew

Nếu origin không có span, có thể do tracing **sampling**, instrumentation thiếu hoặc propagation không thành công. Không tự kết luận origin không được gọi. Với timings, dùng monotonic elapsed time trong cùng process, timestamp UTC có timezone để correlation; kiểm tra NTP/clock skew trước khi trừ timestamps giữa edge và origin.

### 16.7. Không xem compression ratio là thành công toàn diện

Giả sử:

```text
Identity encoded bytes: 100 KiB
Brotli encoded bytes:    15 KiB
Browser decode CPU:       8 ms
Edge encode CPU:         30 ms
TTFB after compression:  +25 ms
```

Compression ratio tốt **không bảo đảm latency tốt** nếu CPU tăng hoặc queue tắc. Đánh giá throughput, TTFB, full transfer duration, CPU/GC, tail latency, error rate và user-perceived completion theo workload. Một coding có thể phù hợp tài liệu tĩnh lớn nhưng kém hiệu quả cho response động rất nhỏ.

### 16.8. Client final status và body completion phải có hai biến

Một event nên phân biệt:

```text
http_status_received = 200
response_headers_received = true
response_body_completed = false
body_failure_category = h2_stream_reset
decoded_json_valid = unknown
```

Nếu dashboard chỉ nhìn status 200, nó có thể tính nhầm request **thành công hoàn toàn** dù client mất nửa body. Ngược lại, một API có HTTP 200 và JSON `{"state":"PENDING"}` có thể transport thành công nhưng business workflow chưa kết thúc; business metrics cần track riêng.

## 17. Mười hai ca điều tra mẫu: từ triệu chứng đến bằng chứng

Mỗi ca là một kịch bản giả định. **“Kết luận” chỉ đúng trong phạm vi bằng chứng nêu trong ca**; ở production cần đối chiếu nguồn quan sát thật.

### Ca 1 — Browser đọc JSON được, Java báo “invalid character”

**Quan sát:**

```text
Browser:
  GET /v1/orders/812
  Response 200, Content-Encoding: br
  response.json(): OK

Java HTTP client:
  GET same URL
  Response 200, Content-Encoding: br
  Parser sees binary-looking bytes
```

**Giả thuyết ưu tiên:** browser auto-decompress Brotli, Java client/parser path chưa decode br. **Giả thuyết cạnh tranh:** hai clients nhận variants khác nhau do CDN; Java bytes bị corrupt; client charset không đúng.

**Bằng chứng:** actual `Accept-Encoding` ở từng client, `Content-Encoding`, SDK auto-decompression, encoded/decoded byte counts, CDN edge/cache status và stream completion.

**Kết luận có điều kiện:** nếu xác minh Java parser được cấp **raw br bytes** và decoder không chạy, sửa decoding pipeline/capability, không đổi HTTP status hoặc schema JSON.

### Ca 2 — Response gzip bị double-decompress

**Quan sát:**

```text
HTTP library auto-decompresses gzip.
Application always constructs GZIPInputStream(responseBytes).
Error: Not in GZIP format.
```

**Bằng chứng:** library config, application-visible byte prefix, decoded length, Content-Encoding ở HTTP layer, call chain decode.

**Kết luận:** hai lớp cùng giải nén. **Chỉ giải content coding ở một điểm** và giữ metadata phản ánh bytes mà tầng tiếp theo nhận; không tắt mọi compression khi chưa cần.

### Ca 3 — JSON tiếng Việt thành “Xin chÃ o”

**Quan sát:**

```text
Server serialized UTF-8.
Response Content-Type: text/plain; charset=utf-8
Legacy client decodes response as Windows-1252.
Display: Xin chÃ o
```

**Bằng chứng:** actual UTF-8 test vector bytes, decoder configuration và response header. **Kết luận:** lỗi character decoder ở client; gzip và HTTP version không liên quan trực tiếp.

### Ca 4 — UTF-8 lỗi ở cuối response 200

**Quan sát:**

```text
Response 200
Content-Type: application/json
Content-Length: 10000
Actual bytes before close: 9977
Client UTF-8 replacement character appears near tail
```

**Giả thuyết:** body bị cắt giữa multibyte sequence; cũng có thể upstream gửi invalid UTF-8 từ đầu. **Bằng chứng:** stream premature EOF, encoded byte count, Content-Encoding, origin/gateway flush logs, decoder error offset.

**Kết luận:** không chỉ nhìn dấu `�` để kết luận charset sai; kiểm tra **body completion** trước.

### Ca 5 — cURL --http2 nhưng actual version 1.1

**Quan sát:**

```text
curl --http2 ...
write-out: http_version=1.1
Proxy env configured for request.
```

**Giả thuyết:** server/proxy ALPN fallback, proxy path cấu hình khác dự kiến, hoặc endpoint không hỗ trợ h2. **Bằng chứng:** actual connection ALPN, proxy selection, server listener version và cURL build support.

**Kết luận:** `--http2` là requested preference; **actual 1.1 có thể hợp lệ**. Không cho rằng tool không dùng TLS; ALPN có thể chọn `http/1.1`.

### Ca 6 — DevTools h3, origin access log h1

**Quan sát:**

```text
Browser request Protocol=h3
CDN incoming=h3, upstream=h2
Gateway incoming=h2, upstream=h1
Origin log HTTP/1.1
```

**Bằng chứng:** request ID mapping/timestamps, per-hop logs và TLS termination topology.

**Kết luận:** không có mâu thuẫn. Mỗi hop dùng version khác nhau; một ingress h3 không chứng minh origin h3.

### Ca 7 — HTTP/2 reset sau 200 làm gzip decoder báo EOF

**Quan sát:**

```text
HTTP/2 :status=200
Content-Encoding=gzip
Client received 50 KiB encoded out of expected 90 KiB
RST_STREAM before END_STREAM
GZIPInputStream reports EOF
```

**Giả thuyết:** stream bị reset do origin/gateway/connection issue, không nhất thiết gzip compressor sai. **Bằng chứng:** reset code, DATA byte counts, gateway/origin response completion, timeouts và connection state.

**Kết luận:** nếu thiếu bytes do reset đã được xác nhận, sửa transport/stream issue; một 200 header không bảo đảm body hợp lệ.

### Ca 8 — CDN trả gzip cho client chỉ chấp nhận identity

**Quan sát:**

```text
Client request: Accept-Encoding: identity
CDN response: Content-Encoding: gzip
CDN cache hit=true
Origin supports identity representation
```

**Giả thuyết:** cache variant selection/`Vary: Accept-Encoding` bị sai, hoặc CDN transform config bỏ qua client acceptability.

**Bằng chứng:** cache key/Vary, cached metadata, origin vs edge response coding, actual Accept-Encoding trên ingress. **Kết luận:** cần sửa content negotiation/cache partition; không buộc client decode gzip trái contract nếu nó không hỗ trợ.

### Ca 9 — 304 đi vào gzip decoder và báo “empty stream”

**Quan sát:**

```text
GET If-None-Match: "catalog-v7-gzip"
Response: 304 Not Modified
Client calls gzip decoder on empty HTTP response body
Decoder raises EOF
```

**Bằng chứng:** HTTP status, client cache entry, validator, code nhánh 304. **Kết luận:** client hiểu sai 304; 304 không có response body. Cache phải tái sử dụng stored representation hợp lệ, không đọc gzip bytes từ 304.

### Ca 10 — Tải PDF theo Range bị hỏng khi CDN chọn gzip

**Quan sát:**

```text
Attempt 1: Range 0-999, identity, ETag "file-v1"
Attempt 2: Range 1000-1999, gzip, different encoded bytes
Download manager concatenates byte ranges
Result: corrupt PDF
```

**Bằng chứng:** Content-Range, representation Content-Encoding, ETag, bytes được lưu, retry headers. **Kết luận:** hai ranges không cùng selected representation; đảm bảo coding/validator nhất quán hoặc dùng identity theo download contract.

### Ca 11 — `Alt-Svc: h3` xuất hiện nhưng browser vẫn dùng h2

**Quan sát:**

```text
Response advertises Alt-Svc: h3=":443"
DevTools Protocol shows h2 for next request
Corporate network blocks UDP/443
```

**Giả thuyết:** client không thiết lập QUIC được/fallback, hoặc chưa thử/chưa tin Alt-Svc. **Bằng chứng:** QUIC attempt/failure, browser protocol, UDP path, alt-svc cache, client support.

**Kết luận:** có quảng bá HTTP/3 **không bắt buộc client dùng HTTP/3**; chẩn đoán transport/fallback thay vì tự coi response h2 là lỗi.

### Ca 12 — POST body nén khiến 415 trước business handler

**Quan sát:**

```text
POST /v1/import
Content-Type: application/json
Content-Encoding: br
Gateway supports identity/gzip request coding only
Response 415 Unsupported Media Type
Business service has no matching handler log
```

**Bằng chứng:** request media type và content coding, ingress decoder capabilities, gateway rejection reason, route/handler metrics. **Kết luận:** request content coding không được hỗ trợ ở ingress, không phải body JSON sai schema hoặc token hết hạn.

### 17.1. Một mẫu báo cáo ngắn cho cả 12 ca

```text
Observed symptom:
  actual HTTP status (or no response)
  actual protocol per observed hop
  Content-Type + Content-Encoding
  encoded bytes / decoded bytes / body-complete (known or unknown)

Hypotheses:
  H1 and H2 with evidence that can distinguish them

Cross-hop evidence:
  request ID, timestamps, gateway/origin/decoder logs

Conclusion:
  confirmed / probable / unknown
  exact hop and transform boundary

Safe next action:
  config fix, controlled test, rollback or investigation

Verification:
  error rate, body completion, codecs, actual HTTP versions,
  latency and business outcome after change
```

Không ghi “root cause confirmed” nếu chỉ có một screenshot `200` và nội dung rác. Một kết luận đúng có thể chỉ là **“Gzip decoding error confirmed at Java client; upstream truncation versus double-decompression not yet distinguished.”**

## 18. Runbook điều tra mã hóa, nén và phiên bản

### 18.1. Bước 0 — Xác định phạm vi và rủi ro

Ghi:

- Route/method và tác vụ user muốn thực hiện.
- Client/SDK/browser/JDK/cURL version.
- Environment/zone/edge/pop/tenant scope.
- Thời điểm UTC và request/trace IDs.
- HTTP status thực nhận hoặc exception category khi chưa có response.
- Có nguy cơ rò token/PII hoặc duplicate POST side effects không?
- Có đang dùng endpoint production được phép thử không?

Không chạy test bằng token thật rồi xuất raw HAR/trace lên ticket. Dùng **sandbox test vector** cho bytes nén/mã hóa khi có thể.

### 18.2. Bước 1 — Thu một mẫu lỗi và một mẫu thành công

```text
Failure:
  Java11 GET /v1/catalog
  HTTP/2, br response, decoder error
  req-82e1, 10:01Z

Control:
  Browser GET /v1/catalog
  HTTP/3, br response, parse OK
  req-82e2, 10:02Z
```

So sánh:

- Actual Accept-Encoding mỗi client.
- Content-Encoding và Content-Type.
- Body encoded/decoded sizes ở từng boundary.
- Cache hit/miss và ETag.
- Protocol/hop path.
- Body completion/stream reset.
- Decoder implementation/config.

Không kết luận khác client = khác charset khi có thể **khác cache, proxy hoặc content coding**.

### 18.3. Bước 2 — Xác minh có HTTP response thật chưa

Nếu exception DNS/TCP/TLS/QUIC xảy ra **trước response**, không debug JSON/gzip ngay. Thu connection/TLS/ALPN/QUIC phase. Nếu có status:

- 1xx: informational, chờ final response semantics.
- 2xx: kiểm tra media/coding/body completion.
- 3xx: lấy redirect chain và protocol per hop.
- 4xx: authentication, authorization, request representation, negotiation hoặc policy.
- 5xx: xác định response emitter và upstream evidence.

Đừng nhầm cURL exit code với HTTP status.

### 18.4. Bước 3 — Lập bảng header theo hai phía

| Cần đối chiếu | Request | Response |
|---|---|---|
| URI/route | Scheme, host, port, route template | Redirect Location đã làm sạch |
| Media | `Accept`, `Content-Type` nếu request có body | `Content-Type`/charset |
| Content coding | `Accept-Encoding`, `Content-Encoding` nếu request body được nén | `Content-Encoding` |
| Size/framing | Content-Length/transfer mode nếu có | Content-Length, bytes thực, completion |
| Cache | If-None-Match, Cache-Control | ETag, Vary, Age, Cache-Control |
| Protocol | Actual request version, ALPN | Actual response version |
| Tracing | Request ID/trace context đã validate | Correlation fields an toàn |

Khi server log không có `Accept-Encoding` mà client bảo đã gửi, kiểm tra **proxy stripping/translation**; đừng chỉ sửa app client dựa trên source.

### 18.5. Bước 4 — Xác định ranh giới có biến đổi

```text
Origin JSON UTF-8 identity
       |
       v
Gateway (may compress)
       |
       v
CDN (may transcode/serve cache variant)
       |
       v
Browser/SDK (may auto-decompress)
       |
       v
App decoder/parser
```

Thu telemetry ở ranh giới **trước và sau** biến đổi nếu công cụ/hạ tầng hỗ trợ, gồm:

- Coding vào/ra.
- Bytes vào/ra.
- CPU decode/encode time và errors.
- Content-Length/ETag/Vary đã cập nhật.
- HTTP version mỗi connection.
- Stream completion.

Nếu thiếu ranh giới, ghi **evidence gap** và thiết kế một sandbox reproduction; không lấy số liệu giả để lấp chỗ trống.

### 18.6. Bước 5 — Ưu tiên thay đổi có thể đảo ngược

| Bằng chứng xác nhận | Thay đổi có thể cân nhắc | Tránh |
|---|---|---|
| Java không giải Brotli | Chọn coding được hỗ trợ hoặc bổ sung decoder được kiểm soát | Parse raw br như UTF-8 |
| Double-decompression | Chỉ decode một lần, chỉnh interceptor/SDK | Tắt TLS hay đổi JSON schema |
| Charset sai | Sửa encoder/decoder/media-type contract | Decode lại nhiều lần theo cảm tính |
| CDN cache variant sai | Sửa Vary/cache key/transforms | Dùng một strong ETag cho variants khác bytes |
| Content-Length sai | Để HTTP stack tính bytes/framing đúng | Dùng String.length() |
| h2 → h1 fallback khác kỳ vọng | Kiểm tra ALPN/proxy/server support | Kết luận MITM mà chưa có chứng cứ |
| HTTP/2 RST_STREAM | Sửa hop phát reset, stream limits/lifecycle | Chỉ tăng JSON parser timeout |
| h3 QUIC unavailable | Kiểm tra UDP path/Alt-Svc/fallback policy | Tắt certificate checks |
| Decompression bomb | Giới hạn encoded/decoded bytes và budgets | Tin Content-Length nhỏ là an toàn |
| HEAD/304 parse EOF | Sửa branch bodyless response handling | Yêu cầu origin nhét JSON vào 304 |

Chỉ thay production config theo quyền và quy trình đã phê duyệt; ghi khả năng rollback và ảnh hưởng đến cache variants/clients cũ.

### 18.7. Bước 6 — Kiểm chứng bằng một ma trận có đối chứng

| Test | Yêu cầu | Expected evidence |
|---|---|---|
| identity JSON | Accept-Encoding identity | No content coding, UTF-8/schema parse OK |
| gzip JSON | Accept-Encoding gzip | Gzip/decoded bytes, checksum/stream completion |
| br JSON | Client hỗ trợ br | Parse OK, transfer size/latency |
| Unsupported coding | Client không hỗ trợ coding đó | Server chọn coding hợp lệ hoặc lỗi negotiation có ngữ nghĩa |
| HEAD/204/304 | Không response content | Client không parse JSON |
| h1/h2 | Client và edge hỗ trợ | Actual version ghi đúng |
| h3 | Client/UDP/edge hỗ trợ | Actual h3 hoặc fallback được xác minh |
| Redirect 1–2 hops | Hops được phép | Method, origin, protocol, auth forwarding đúng |
| CDN hit/miss | Cùng payload & variant | Vary/ETag/key đúng, không leak data |
| Truncated body sandbox | Simulated stream reset | Body-completed=false, không lưu JSON một phần |

Mỗi test nên có **status, actual version, request/response coding, encoded/decoded length khi có thể, completion, latency và request ID**, cùng lỗi kỳ vọng. Không lấy một request thành công làm bằng chứng mọi khu vực/clients đã sửa.

### 18.8. Bước 7 — Báo cáo mức tin cậy

Một báo cáo có thể viết:

```text
Confirmed:
  Edge serves Brotli variant to a client that requested identity.

Evidence:
  Client request Accept-Encoding=identity,
  Edge response Content-Encoding=br,
  CDN cache hit, matching request ID and variant key mismatch.

Likely root cause:
  CDN cache key does not distinguish Accept-Encoding.

Unknown:
  Whether origin also emits incorrect Vary.

Mitigation:
  Correct cache selection, invalidate affected entries under policy.

Verification:
  Identity/gzip/br test matrix, cache-hit paths, HTTP/2/3,
  cross-tenant isolation, error rate and full-body completion.
```

Ghi rõ **confirmed / probable / unknown** thay vì gắn nhãn “root cause” chỉ dựa vào một trường header.

## 19. Bài tập tình huống: mã hóa, nén hay phiên bản?

Với mỗi tình huống, hãy nêu **tầng gây lỗi có khả năng nhất**, **hai bằng chứng cần kiểm tra** và **một hành động không nên làm**. Đáp án ở cuối là hướng điều tra mẫu; trong hệ thống thật vẫn cần số liệu để xác nhận.

### A — UTF-8 và byte length

```text
Server sends: Xin chào
Charset: UTF-8
Developer uses Java String.length() as Content-Length.
```

**Hỏi:** Content-Length phải là bao nhiêu bytes và vì sao?

### B — Emoji trong Java String

```java
String x = "🙂";
System.out.println(x.length());
System.out.println(x.getBytes(StandardCharsets.UTF_8).length);
```

**Hỏi:** Hai kết quả tương ứng là gì, và chúng đo gì?

### C — Mojibake

```text
Original: Xin chào
Displayed: Xin chÃ o
HTTP 200, Content-Type: text/plain; charset=utf-8
```

**Hỏi:** Khả năng cao lỗi ở tầng nào?

### D — Ký tự replacement

```text
Response Content-Length: 9000
Client receives 8999 bytes then stream reset
Text ends with �
```

**Hỏi:** Vì sao không kết luận ngay “sai charset”?

### E — JSON với UTF-16 trên public API

```text
Content-Type: application/json
Body bytes encoded as UTF-16LE, no proper agreement.
```

**Hỏi:** Hệ thống giao tiếp JSON interoperable nên xem xét chuẩn nào?

### F — Gzip header nhưng body identity

```text
HTTP 200
Content-Encoding: gzip
Body begins with ASCII '{'
Gzip decoder: invalid header
```

**Hỏi:** Bằng chứng nào phân biệt header sai với double-decompression?

### G — Header vắng mặt, body gzip

```text
HTTP 200
Content-Encoding absent
Body first bytes 1F 8B
JSON parser fails
```

**Hỏi:** Lỗi nằm ở đâu nếu xác nhận đúng là gzip bytes?

### H — Gzip checksum fail

```text
Response gzip, header valid
Decoder fails CRC/trailer
Network stream was reset
```

**Hỏi:** Vì sao nghi stream truncation trước?

### I — Double compression

```text
Origin gzip JSON.
Proxy gzip again without updating Content-Encoding.
Client decompresses once -> still gzip bytes.
```

**Hỏi:** Phải sửa chuỗi biến đổi ra sao?

### J — Brotli chỉ lỗi ở Java

```text
Browser response.json(): OK
Java library: unsupported Content-Encoding br
```

**Hỏi:** Cần so sánh những headers và codec capabilities nào?

### K — Zstandard negotiation

```text
Client advertises gzip only.
Gateway responds Content-Encoding: zstd.
```

**Hỏi:** Đây có thể là lỗi gì?

### L — Accept-Encoding nhưng không nén

```http
Accept-Encoding: gzip, br

HTTP/1.1 200 OK
Content-Type: application/json

{"ok":true}
```

**Hỏi:** Vì sao không nhất thiết là bug?

### M — q=0

```http
Accept-Encoding: gzip;q=0, br;q=1
```

**Hỏi:** `gzip;q=0` nói điều gì?

### N — Hai codings

```http
Content-Encoding: gzip, br
```

**Hỏi:** Khi decode theo đúng coding order cần làm gì trước?

### O — Compressed bytes vs decoded bytes

```text
Encoded body: 8 KiB gzip
Decoded JSON UTF-8: 46 KiB
Content-Length: 8192
```

**Hỏi:** Content-Length có mô tả 46 KiB không?

### P — Decompression bomb

```text
Encoded request body: 400 KiB
Decoded bytes before abort: >3 GiB
```

**Hỏi:** Vì sao chỉ kiểm tra Content-Length không đủ?

### Q — HTTP/1.1 chunked

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

```

**Hỏi:** `chunked` có phải gzip không? Vì sao response có thể không có Content-Length?

### R — Framing mâu thuẫn

```http
POST /import HTTP/1.1
Content-Length: 14
Transfer-Encoding: chunked

<BODY>
```

**Hỏi:** Vì sao đây là một vấn đề an toàn giao thức?

### S — HTTP/2 DATA reset

```text
Response :status=200
DATA received=1200 bytes
RST_STREAM before END_STREAM
```

**Hỏi:** Có thể ghi “body completed=true” chỉ vì status 200 không?

### T — HEAD với Content-Length

```http
HEAD /catalog HTTP/1.1

HTTP/1.1 200 OK
Content-Length: 5000
```

**Hỏi:** Có cần nhận 5000 bytes body không?

### U — 304 và gzip

```text
GET If-None-Match: "catalog-gzip-v2"
HTTP 304
Client tries to decompress empty response body
```

**Hỏi:** Client phải làm gì thay vì giải nén body 304?

### V — 206 và coded representation

```text
Attempt 1 Range bytes 0-999 identity
Attempt 2 Range bytes 1000-1999 gzip
Client concatenates them
```

**Hỏi:** Vì sao file có thể hỏng?

### W — HTTP/2 preference

```text
Java HttpClient configured Version.HTTP_2
HttpResponse.version() -> HTTP_1_1
```

**Hỏi:** Điều gì là quan sát thực tế và điều gì chỉ là yêu cầu?

### X — ALPN

```text
Client offers h2,http/1.1
Server selects http/1.1
```

**Hỏi:** HTTP version của TLS connection này là gì?

### Y — Alt-Svc

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"
```

**Hỏi:** Response ấy đã dùng HTTP/3 chưa?

### Z — DevTools h3, origin h1

```text
Browser Protocol=h3
Origin access log: HTTP/1.1
```

**Hỏi:** Phải thu thêm bằng chứng ở những hop nào?

### AA — HPACK

```text
HTTP/2 decoder reports COMPRESSION_ERROR
Content-Encoding: gzip is absent.
```

**Hỏi:** Có nên bật gzip response body để sửa không?

### AB — QPACK

```text
HTTP/3 stream fails while decoding field section.
JSON body was not delivered.
```

**Hỏi:** Tầng nghi vấn nào? Có thể gọi lỗi UTF-8 JSON không?

### AC — QUIC handshake fail

```text
QUIC handshake failure.
No :status field received.
```

**Hỏi:** Có HTTP 503 được origin trả chưa?

### AD — CONNECT HTTP/1.1, GET HTTP/2

```text
Forward proxy CONNECT responds HTTP/1.1 200.
Inner TLS negotiates ALPN h2.
GET receives HTTP/2 200.
```

**Hỏi:** Ba thông tin này có mâu thuẫn không?

### AE — Vary thiếu

```text
Cache serves Brotli bytes for Accept-Encoding: identity.
Response lacks Vary: Accept-Encoding.
```

**Hỏi:** Cần kiểm tra điều gì ở cache?

### AF — ETag strong dùng chung cho gzip và identity

```text
Identity and gzip representations use identical strong ETag.
Bytes are different.
```

**Hỏi:** Vì sao có thể làm hỏng byte range/revalidation semantics?

### AG — 415 khi import body nén

```http
POST /import HTTP/1.1
Content-Type: application/json
Content-Encoding: br

<COMPRESSED_JSON>
```

**Hỏi:** Nếu server không hỗ trợ br request coding thì có thể trả status nào?

### AH — 406 do media type

```http
GET /orders/812 HTTP/1.1
Accept: application/xml
```

**Hỏi:** Khi API chỉ có JSON, có thể dùng status gì? Vấn đề thuộc compression không?

### AI — Redirect và gzip

```text
GET old.example.test -> 302 new.example.test
Final 200 br over HTTP/3
Initial connection used HTTP/2
```

**Hỏi:** Có thể nói initial request đã dùng h3 không?

### AJ — CORS preflight

```text
OPTIONS preflight -> 401
GET not sent by browser.
App reports "network error".
```

**Hỏi:** Có cần điều tra gzip decoder của GET không?

### AK — Browser vs Java bytes

```text
Browser response.arrayBuffer() size: 12000
CDN wire bytes compressed: 3000
```

**Hỏi:** Vì sao hai giá trị có thể cùng đúng?

### AL — TLS encryption

```text
Content-Encoding: gzip
URL scheme: http
No TLS configured.
```

**Hỏi:** Người nghe lén có đọc được JSON không?

### AM — Compression side channel

```text
Response mixes secret token and reflected attacker input.
Length changes with gzip compression.
```

**Hỏi:** Vì sao có thể là rủi ro bảo mật?

### AN — HTTP 200, business PENDING

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentState":"PENDING"}
```

**Hỏi:** JSON parse thành công có chứng minh payment đã hoàn tất không?

### AO — Token trong URL chẩn đoán

```text
Support requests: "send curl -v with your real access_token in URL".
```

**Hỏi:** Vì sao không nên làm vậy và nên thu bằng chứng nào thay thế?

### AP — Metric label theo full URL

```text
http_request_duration{url="/orders/812?token=<SECRET>"}
```

**Hỏi:** Có những vấn đề gì với log/metric này?

### AQ — Trace thiếu span

```text
Client observes h2.
Trace UI has no CDN upstream span.
Sampling is 1%.
```

**Hỏi:** Có thể kết luận CDN không gọi origin chưa?

### AR — Time to first byte tăng

```text
Response gzip encoded 4 KiB vs identity 30 KiB.
TTFB gzip increased 250 ms.
Download time decreased 40 ms.
```

**Hỏi:** Tỷ lệ nén tốt có tự làm tổng latency thấp hơn không?

### AS — HTTP/3 chỉ lỗi ở văn phòng

```text
Home internet: h3 success.
Corporate network: fallback to h2; UDP/443 blocked.
```

**Hỏi:** Bằng chứng nào xác nhận fallback do network policy?

### AT — Client tự decode hai lần qua CDN

```text
CDN serves response with gzip.
HTTP SDK auto-decompresses.
Application decompresses again.
```

**Hỏi:** Sửa ở boundary nào, và vì sao không thể suy chỉ từ Content-Encoding?

### Đáp án và diễn giải

1. **A:** `Xin chào` có 8 UTF-16 code units trong Java và **9 UTF-8 bytes**. Content-Length mô tả bytes, không `String.length()`; server phải tính length sau encode/content coding phù hợp.
2. **B:** `x.length() = 2` (surrogate pair UTF-16), UTF-8 length **4 bytes**. Số code units, code points và bytes có thể khác.
3. **C:** Có thể UTF-8 bytes bị decode như Windows-1252/Latin-1. Thu actual bytes/charset/decoder; 200 không chứng minh decoder đúng.
4. **D:** Body nhận thiếu 1 byte và reset; có thể cắt giữa một UTF-8 multibyte sequence. Phải kiểm tra declared/received bytes, stream completion và decoder offset.
5. **E:** RFC 8259 yêu cầu UTF-8 cho JSON trao đổi ngoài hệ sinh thái đóng. Sửa serializer/content agreement thay vì tự đoán UTF-16.
6. **F:** So raw/decoded bytes ở ranh giới SDK và response headers tại từng hop. Nếu body đã auto-decompressed mà app lại decode thì double-decompression; nếu header sai ngay khi chưa decode thì metadata mismatch.
7. **G:** Nếu gzip bytes thật nhưng thiếu Content-Encoding, một origin/proxy/intermediary đã không mô tả coding đúng hoặc app truyền bytes không theo contract. Kiểm tra nơi transform và metadata.
8. **H:** Stream reset có thể làm gzip thiếu trailer/checksum. Thu reset code, expected/received bytes và upstream completion trước khi quy compressor lỗi.
9. **I:** Không nén chồng không kiểm soát; gateway phải bỏ nén lại hoặc cập nhật Content-Encoding chain và metadata phù hợp. Xác định exact transform boundary.
10. **J:** So Accept-Encoding và Content-Encoding của cả hai clients, Brotli capability của Java library, auto-decompression, variants/cache; không bắt Java parse raw br như UTF-8.
11. **K:** Response coding không tương thích client acceptability; kiểm tra gateway selection, client supported codings và transforms. Không khẳng định JSON schema sai.
12. **L:** `Accept-Encoding` mô tả acceptability chứ không yêu cầu server bắt buộc nén; server có thể chọn identity theo HTTP negotiation/config/threshold.
13. **M:** `gzip;q=0` cho biết gzip **không chấp nhận được**; `br;q=1` được ưu tiên theo header. Không hiểu q là compression ratio.
14. **N:** Giải **br trước**, rồi **gzip**, vì codings được liệt kê theo thứ tự áp dụng gzip rồi br.
15. **O:** Không. Khi response được gzip và Content-Length hợp lệ, 8192 là số bytes của encoded content được truyền trên chặng; 46 KiB là dữ liệu đã decompress.
16. **P:** Compressed length rất nhỏ có thể mở rộng cực lớn. Giới hạn decoded bytes, CPU/time và expansion ratio, không chỉ Content-Length.
17. **Q:** Chunked là **HTTP/1.1 transfer framing**, không phải gzip. Chunk sizes/terminator xác định body length, nên không nhất thiết có Content-Length.
18. **R:** Ambiguous Content-Length và Transfer-Encoding gây khác biệt parsing giữa intermediary/origin, nguy cơ request smuggling. Không tự sinh request mâu thuẫn.
19. **S:** Không. 200 headers đã tới, nhưng body chưa hoàn tất vì RST_STREAM. Ghi headersReceived=true, bodyCompleted=false và reset code.
20. **T:** Không. HEAD không gửi response content; Content-Length có thể là metadata của GET tương ứng.
21. **U:** `304` không có body. Client/cache dùng **stored representation** hợp lệ sau revalidation, không giải nén empty 304 body.
22. **V:** Hai ranges có thể thuộc **different selected representations** (encoded/identity), nên concatenation hỏng. Giữ Content-Encoding/validator/range semantics nhất quán.
23. **W:** HTTP_2 là preference, còn `response.version() = HTTP_1_1` là actual protocol của HTTP response trên connection được quan sát. Kiểm tra ALPN/proxy.
24. **X:** Server chọn `http/1.1`, nên connection này dùng HTTP/1.1 nếu handshake hoàn tất tương ứng.
25. **Y:** Chưa. Response status line HTTP/1.1 chứng minh chặng đó dùng h1; Alt-Svc chỉ quảng bá khả năng alternative service cho requests tiếp theo.
26. **Z:** Thu CDN edge listener version, CDN-to-gateway version, gateway-to-origin version và request ID/timestamp per hop. Hai kết quả có thể hoàn toàn nhất quán.
27. **AA:** Không. HPACK giải mã **HTTP/2 header blocks**, không phải body gzip. Thu protocol error, header-list size, peer/server logs.
28. **AB:** QPACK/header section thuộc HTTP/3 headers; chưa có JSON body. Không kết luận UTF-8 JSON lỗi khi decoder header đã fail trước.
29. **AC:** Chưa. Handshake failure trước `:status` là transport/protocol error, không có HTTP 503 được quan sát.
30. **AD:** Không. CONNECT 200 là status của proxy HTTP/1.1 exchange, rồi TLS trong tunnel thương lượng h2 cho GET.
31. **AE:** Kiểm tra Vary/cache key/coding selection, edge transform, origin response; không phục vụ br cho client yêu cầu identity nếu contract không cho phép.
32. **AF:** Bytes của các content-coded representations khác nhau nên một strong validator giống nhau có thể biểu thị equivalence sai ở byte-level, ảnh hưởng range/conditional logic.
33. **AG:** Có thể `415 Unsupported Media Type` khi request content coding không hỗ trợ, theo HTTP semantics/contract. Không tự refresh access token.
34. **AH:** Có thể 406 nếu không có representation phù hợp `Accept: application/xml` theo API negotiation; đây là media type, không phải gzip coding.
35. **AI:** Không. Chặng đầu h2, chặng cuối h3. Ghi từng hop actual version và sanitized Location.
36. **AJ:** GET chưa được gửi; điều tra CORS preflight/OPTIONS 401 và headers trước, không gzip decoder của GET.
37. **AK:** Browser HTTP stack có thể tự decompress 3 KiB encoded thành 12 KiB decoded trước arrayBuffer(), nên cả hai measurements đúng ở hai boundary khác.
38. **AL:** Gzip không encryption. Trên HTTP plaintext, bên có quyền quan sát bytes có thể giải nén đọc JSON. Cần HTTPS/TLS phù hợp.
39. **AM:** Compression length có thể tiết lộ tương quan giữa attacker input và secret trong những điều kiện phù hợp. Xem threat model/compression side channels, tránh trộn/ phản chiếu dữ liệu bí mật.
40. **AN:** Không. JSON parse/HTTP 200 chỉ cho biết request đọc trạng thái thành công; nghiệp vụ còn PENDING.
41. **AO:** Raw token trong URL/verbose output có thể lộ qua history/process/log/ticket. Thu request ID, status, safe challenge code, route, actual version/coding/size, token verifier metadata được phép.
42. **AP:** Rò token và high-cardinality metric label. Dùng route template, status/version/coding bucket và request ID chỉ trong logs/traces được kiểm soát.
43. **AQ:** Chưa. Sampling 1%, propagation/instrumentation gaps có thể làm mất span; đối chiếu gateway/origin logs và metrics.
44. **AR:** Không. Encode CPU/queue khiến TTFB tăng 250 ms dù transfer giảm 40 ms; phải xem **end-to-end latency** và load.
45. **AS:** Thu QUIC handshake/fallback logs, UDP/443 network policy, actual protocol h3/h2, browser/edge telemetry; không coi fallback h2 tự là lỗi origin.
46. **AT:** Xác định SDK đã decode content coding; bỏ một lớp decompress ở application hoặc thay pipeline rõ ràng. Content-Encoding header mô tả representation qua hop, **không nói bytes ứng dụng đang nhận đã được SDK biến đổi hay chưa**.

## 20. Checklist áp dụng khi quan sát mã hóa, nén và phiên bản

### 20.1. Biết rõ “mã hóa” đang nói về lớp nào

1. **Tách character encoding, content coding, transfer framing, URL encoding, header compression và TLS encryption.**
2. **Không coi UTF-8 là gzip hoặc Base64 là encryption bảo mật.**
3. **Không coi HPACK/QPACK là Content-Encoding của response body.**
4. **Không coi Content-Type là Content-Encoding.**
5. **Không coi HTTP version cấu hình trên client là actual version.**
6. **Không dùng String.length() làm Content-Length cho UTF-8 text.**
7. **Phân biệt byte count, code points, UTF-16 code units và visible glyphs.**
8. **Có UTF-8 test vectors chứa tiếng Việt/emoji/combining marks** cho charset debugging.
9. **Không decode/encode dữ liệu nhiều lần theo cảm tính khi gặp mojibake.**
10. **Giữ error type/offset của decoder, không chỉ generic “JSON error”.**

### 20.2. Content negotiation và decoding

11. **Ghi Accept, Content-Type, Accept-Encoding và Content-Encoding thực nhận.**
12. **Không suy server đã nén vì client chấp nhận gzip/br.**
13. **Đọc q-values/wildcards/identity theo HTTP grammar**, không parse tùy tiện.
14. **Xác định rõ codec được hỗ trợ bởi mỗi client/proxy/gateway.**
15. **Đảm bảo request Content-Encoding được server hỗ trợ trước khi parse body.**
16. **Giải Content-Encoding đúng thứ tự ngược khi có nhiều lớp.**
17. **Biết SDK/browser có auto-decompress hay không trước khi tự giải nén.**
18. **Không parse gzip/br/zstd raw bytes trực tiếp như JSON UTF-8.**
19. **Không chạy gzip decoder trên body đã auto-decompressed.**
20. **Đo riêng encoded bytes và decoded bytes khi thực sự có instrumentation.**
21. **Giới hạn compressed bytes, decoded bytes, CPU/time và JSON complexity.**
22. **Không coi Content-Length nhỏ chứng minh decoded payload nhỏ.**
23. **Giải thích checksum gzip là kiểm tra integrity hạn chế, không phải authentication.**
24. **Đánh giá compression side channels nếu response trộn secret với attacker input.**

### 20.3. Framing và hoàn tất response

25. **Đếm bytes theo content trên từng hop; không trộn với frame/TLS overhead.**
26. **Kiểm tra Content-Length so với bytes thực**, khi field hiện diện/hợp lệ.
27. **Không coi thiếu Content-Length là lỗi khi framing khác hợp lệ.**
28. **Phân biệt Content-Encoding gzip với HTTP/1.1 Transfer-Encoding chunked.**
29. **Không sinh request có framing mâu thuẫn Content-Length/Transfer-Encoding.**
30. **Kiểm tra HTTP/2 DATA/END_STREAM và HTTP/3 stream completion.**
31. **Ghi headersReceived và bodyCompleted riêng** khi cần phân tích 200 rồi reset.
32. **Không parse body từ HEAD, 204 hoặc 304.**
33. **Không gán JSON EOF do truncated stream thành schema error ngay lập tức.**
34. **Giữ Content-Encoding/validator/Range nhất quán khi resume downloads.**
35. **Không dùng encoded byte offsets như decoded byte offsets.**

### 20.4. HTTP version thực tế và per-hop topology

36. **Ghi actual HTTP version của từng request, không chỉ version client yêu cầu.**
37. **Với HTTPS HTTP/2, quan sát TLS ALPN h2/http/1.1 thực sự được chọn.**
38. **Với HTTP/3, phân biệt Alt-Svc/HTTPS RR advertisement với QUIC connection thực.**
39. **Không yêu cầu 101 Upgrade cho HTTP/2 qua TLS ALPN.**
40. **Không mong reason phrase trên HTTP/2/3 wire.**
41. **Đọc pseudo-headers :method/:scheme/:authority/:path/:status đúng ngữ nghĩa.**
42. **Phân biệt HPACK HTTP/2 và QPACK HTTP/3.**
43. **Không sửa gzip body khi header-compression decoder báo lỗi.**
44. **Không gán HTTP/2 RST_STREAM trước :status thành HTTP 500.**
45. **Không gán QUIC handshake failure thành HTTP 503 nếu chưa có response.**
46. **Phân biệt client↔CDN, CDN↔gateway, gateway↔origin versions.**
47. **Ghi nơi TLS termination và SNI/Host/:authority trust boundaries.**
48. **Không dùng X-Forwarded-Proto như bằng chứng HTTP version.**
49. **Không coi HTTP/1.1 fallback tự chứng minh sự cố/tấn công.**
50. **Không cho rằng Java 11 HttpClient API chuẩn hỗ trợ HTTP/3.**

### 20.5. Cache, redirect và browser

51. **Cấu hình Vary: Accept-Encoding phù hợp khi representation variants cần phân biệt.**
52. **Giữ Content-Encoding/Content-Length/ETag nhất quán khi CDN recompress.**
53. **Không dùng cùng strong ETag cho hai variants có bytes khác nhau khi gây sai byte equivalence.**
54. **Không coi 304 là body gzip rỗng cần decode.**
55. **Cache private/auth data phải cô lập theo principal/tenant/policy.**
56. **Theo dõi Age/Cache-Control/ETag/Vary/cache key khi thấy body sai hoặc cũ.**
57. **Ghi từng redirect hop: status, sanitized Location, actual version, coding.**
58. **Kiểm tra method/body/Authorization forwarding khi 307/308 redirect.**
59. **Đừng coi final 200 HTML login là API JSON thành công.**
60. **Trong browser, đọc Protocol, Transferred/Resource size và Timing theo DevTools.**
61. **Không tự set Accept-Encoding trong browser fetch như header application thường.**
62. **Phân biệt fetch rejection với lỗi parse sau khi đã nhận Response.**
63. **Kiểm tra preflight OPTIONS tách actual GET/POST khi gặp CORS.**
64. **Không dùng browser-decoded arrayBuffer() như bằng chứng raw network bytes.**

### 20.6. Quan sát và ứng cứu an toàn

65. **Thu route template, method, status, actual version và coding**, không full URL chứa secrets.
66. **Không log Authorization, Cookie, Set-Cookie, Proxy-Authorization hoặc signed URLs.**
67. **Không in raw binary body/response text vào ticket để “xem gzip”.**
68. **Ghi encoded/decoded sizes chỉ khi đo đúng ranh giới decoder.**
69. **Metrics labels dùng bounded version/coding/route/status/zone**, không user/order IDs.
70. **Đối chiếu logs–metrics–traces theo request IDs/timestamps**, có xét sampling/clock skew.
71. **Không coi một trace span bị thiếu chứng minh hop không được gọi.**
72. **Đo p95/p99, TTFB, transfer, decode/encode CPU, body completion, error rate.**
73. **Không kết luận compression ratio tốt là user latency tốt** nếu CPU/TTFB tăng.
74. **Không dùng curl --insecure** để “xác minh” lỗi codec.
75. **Không bật trace/verbose production với credentials mà không có redaction policy.**
76. **Giới hạn retry và có idempotency/reconciliation** với POST/PATCH side effects.
77. **So sánh sample lỗi và sample thành công** cùng payload/version/cache controls.
78. **Nêu ít nhất hai giả thuyết và bằng chứng phân biệt** trước khi chọn root cause.
79. **Kiểm chứng lại per-client/per-hop/per-codec/per-version sau khi sửa.**
80. **Báo cáo proven/probable/unknown**, không bịa dữ liệu còn thiếu.

### 20.7. Bảng nhớ nhanh

```text
Chữ tiếng Việt thành ký tự lạ:
  -> Content-Type/charset/UTF-8 bytes/decoder.

Body gzip trông như binary:
  -> Content-Encoding/Accept-Encoding/auto-decompression.

Gzip EOF sau status 200:
  -> Content-Length/received bytes/stream reset/completion.

Header compression error ở h2/h3:
  -> HPACK/QPACK và protocol fields, không phải gzip JSON.

Configured h2, actual h1:
  -> ALPN/endpoint/proxy fallback; response.version() / curl version.

DevTools h3, origin h1:
  -> Có thể đổi protocol giữa CDN/gateway/origin.

Alt-Svc h3 nhưng vẫn h2:
  -> Advertisement khác actual QUIC connection.

304 không có body:
  -> Cache revalidation, không phải gzip thiếu bytes.

Cache trả sai gzip/identity variant:
  -> Vary/ETag/cache key/Content-Encoding transforms.

POST timeout sau khi gửi:
  -> Không chắc business đã commit chưa; idempotency/reconcile.
```

**Kết luận:** Muốn chẩn đoán chính xác, phải biết **dữ liệu được encode thành bytes bằng charset nào**, **content coding nào được chọn**, **body được framed và truyền đủ hay chưa**, **HTTP version thực sự được thương lượng ở từng connection**, và **TLS/proxy/cache/CDN đã biến đổi message ra sao**. `Content-Type` mô tả media type, `Content-Encoding` mô tả representation coding, `Content-Length` đếm bytes theo HTTP semantics, còn HPACK/QPACK và TLS thuộc các tầng khác. Một browser có thể tự giải nén body Brotli, một Java client có thể chưa làm vậy; cùng URI có thể dùng HTTP/3 tới CDN nhưng HTTP/1.1 tới origin; response `200` vẫn có thể có body bị cắt. Hãy thu **actual version, headers đã chuẩn hóa, encoded/decoded size khi đo được, stream completion, cache/redirect chain và log–metric–trace** trước khi kết luận root cause. Chỉ thay đổi cấu hình sau khi có bằng chứng, bảo vệ credentials trong mọi phép đo và xác minh lại trên cả **identity/gzip/br, HTTP/1.1–3, client variants và từng hop**.
