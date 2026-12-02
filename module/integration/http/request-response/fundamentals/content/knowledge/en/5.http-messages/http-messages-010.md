# Ngữ nghĩa HTTP dùng chung và cách biểu diễn khác nhau giữa các phiên bản

Khi quan sát cùng một API qua HTTP/1.1, HTTP/2 và HTTP/3, bạn có thể thấy ba hình thức truyền tải rất khác nhau: **các dòng văn bản** trong HTTP/1.1, **frame và stream** trong HTTP/2, hay **stream trên QUIC** trong HTTP/3. Dù vậy, client vẫn gửi một **request** với method và tài nguyên đích; server vẫn trả **response** với status code, HTTP fields và content nếu có. Đó là phần **ngữ nghĩa HTTP dùng chung**.

Ví dụ, `GET /catalog` có nghĩa là yêu cầu lấy biểu diễn tài nguyên; `404 Not Found` báo không tìm thấy biểu diễn hiện tại hoặc server không muốn tiết lộ nó; `ETag` giúp xác thực cache. Những ý nghĩa này không đổi chỉ vì thông điệp đang dùng HTTP/1.1 hay HTTP/3. Cái thay đổi là **cách mã hóa, phân định, truyền và ghép cặp** các thành phần trên mạng.

> **Nguyên tắc cốt lõi:** *HTTP semantics* cho biết các thành phần có **nghĩa gì**; *HTTP wire format / framing* cho biết chúng được **đưa lên đường truyền như thế nào**. Không suy từ việc thấy/không thấy một dòng text HTTP/1.1 rằng chức năng HTTP đã mất ở phiên bản khác.

## 1. Phạm vi ngữ nghĩa dùng chung là những gì?

Theo mô hình HTTP được mô tả trong RFC 9110, một giao dịch có thể nhìn theo các thành phần logic:

| Thành phần ngữ nghĩa | Trong request | Trong response | Ý nghĩa có đổi khi chuyển phiên bản không? |
| --- | --- | --- | --- |
| **Method** | `GET`, `POST`, `PUT`, `DELETE`, `HEAD`... | Không phải thông tin điều khiển của response | **Không**: method định nghĩa ý định thao tác |
| **Target URI** | Scheme, authority, path và query xác định đích | Response gắn với request đã gửi | **Không**: vẫn cần nhận diện tài nguyên đích |
| **Status code** | Không phải thông tin điều khiển của request | `200`, `201`, `301`, `304`, `404`, `500`... | **Không**: cùng cách diễn giải status |
| **HTTP fields** | `Accept`, `Authorization`, `If-None-Match`... | `Content-Type`, `ETag`, `Location`... | **Không**, trừ các field chỉ có ý nghĩa cho kết nối/framing cụ thể |
| **Content** | Payload đầu vào, nếu có | Kết quả/biểu diễn/lỗi, nếu có | **Không**: nghĩa phụ thuộc method/status/media type |
| **Trailer fields** | Trường cuối nếu được hỗ trợ | Trường cuối nếu được hỗ trợ | **Không** về khái niệm, **có** về cách biểu diễn |

HTTP không bắt buộc mỗi request hoặc response phải có content. Ví dụ, response cho `HEAD`, status `1xx`, `204` và `304` không mang response content; những quy tắc này không thay đổi theo phiên bản giao thức. Response `200` có content dài 0 byte lại là một trường hợp khác về ngữ nghĩa.

### Hành trình tư duy: một request, ba cách truyền

```mermaid
flowchart TD
    A["Ý định: GET /catalog?lang=vi"] --> B["Ngữ nghĩa: target URI, method, fields"]
    B --> C{"Phiên bản HTTP được dùng?"}
    C --> D["HTTP/1.1: request line + header lines + byte body"]
    C --> E["HTTP/2: pseudo-header + HEADERS/DATA trên stream"]
    C --> F["HTTP/3: pseudo-header + HEADERS/DATA trên QUIC stream"]
    D --> G["Server hiểu cùng một yêu cầu logic"]
    E --> G
    F --> G
    G --> H["Response: status + fields + content nếu có"]
```

**Phân biệt ba tầng khi đọc log:** (1) ngữ nghĩa request–response; (2) cách biểu diễn HTTP message; (3) transport/kết nối. Lẫn các tầng này thường khiến ta gán nhầm lỗi API, lỗi parse header hoặc lỗi mạng.

## 2. HTTP/1.1: thông điệp được tuần tự hóa thành các dòng văn bản

HTTP/1.1 (RFC 9112) sử dụng **start-line**, **field lines**, dòng trống kết thúc header section và message body nếu có. Ví dụ request:

```http
GET /catalog?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "catalog-vi-v1"

```

Ví dụ response khi server có biểu diễn mới:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept, Accept-Language
ETag: "catalog-vi-v2"
Content-Length: 22

{"id":7,"name":"Book"}
```

Trong hai khối này:

- **Request line** `GET /catalog?lang=vi HTTP/1.1` chứa method, request target và phiên bản.
- `Host` là **HTTP/1.1 request field** góp phần xác định authority của URI đích; scheme còn phụ thuộc ngữ cảnh kết nối và cách hình thành target URI.
- **Status line** `HTTP/1.1 200 OK` chứa phiên bản, status code và reason phrase. Client dựa vào **mã `200`**, không dựa vào chữ `OK` để quyết định ngữ nghĩa.
- `Content-Type`, `Content-Language`, `Cache-Control`, `Vary`, `ETag` là **response fields**, có nghĩa độc lập với việc dùng HTTP/1.1.
- JSON `{"id":7,"name":"Book"}` có **22 byte ASCII**; `Content-Length: 22` trong response này phân định đúng 22 byte body.

### 2.1. Ranh giới dòng và ranh giới message khác nhau

Về byte, mỗi start-line và field line của HTTP/1.1 kết thúc bằng `CRLF` (hai byte `0D 0A`). Một dòng trống `CRLF` kết thúc header section:

```text
GET /catalog?lang=vi HTTP/1.1\r\n
Host: api.example.test\r\n
Accept: application/json\r\n
\r\n
```

Ký hiệu `\r\n` ở đây giúp người đọc hình dung byte thật, không phải bốn ký tự backslash/r/backslash/n được gửi. **Dòng trống không nhất thiết kết thúc toàn bộ HTTP message**: sau nó, bên nhận phải áp dụng đúng quy tắc framing để biết message body có bao nhiêu byte.

| Trường hợp HTTP/1.1 | Cách phân định phần body |
| --- | --- |
| Response cho `HEAD`, status `1xx`/`204`/`304` | Không có response body, dù metadata có thể được gửi |
| Response thành công cho `CONNECT` (`2xx`) | Sau header chuyển sang tunnel, không đọc như body HTTP thông thường |
| `Content-Length: N` hợp lệ, được phép và không bị trường hợp ưu tiên hơn chi phối | Đọc chính xác **N byte** |
| `Transfer-Encoding: chunked` phù hợp | Đọc các chunk, last-chunk, trailer nếu có, rồi kết thúc |
| Request thiếu cả `Content-Length` và `Transfer-Encoding` | Body dài 0 byte |
| Response có thể có body nhưng không được phân định bằng độ dài/chunked | Có thể kết thúc khi **đóng kết nối** |

HTTP/1.1 còn dùng kết nối duy trì (persistent connections) và có cơ chế quản lý kết nối theo từng chặng. Vì vậy, parser không được coi mỗi lần đọc TCP là một message, cũng không được dựa vào một dòng trống trong body để tìm message tiếp theo.

## 3. HTTP/2: ngữ nghĩa cũ, biểu diễn bằng frame và stream

HTTP/2 (RFC 9113) **không truyền request line hoặc status line dạng text HTTP/1.1**. Nó biểu diễn thông tin điều khiển bằng **pseudo-header fields** trong header block, và gửi header/content bằng **HEADERS/DATA frames** trên stream.

### 3.1. Một request logic tương đương

```text
HTTP/2 request (biểu diễn cho người đọc; KHÔNG phải byte trên mạng)
:method: GET
:scheme: https
:authority: api.example.test
:path: /catalog?lang=vi
accept: application/json
accept-language: vi
if-none-match: "catalog-vi-v1"
```

```text
HTTP/2 response (biểu diễn cho người đọc)
:status: 200
content-type: application/json
content-language: vi
cache-control: public, max-age=60
vary: Accept, Accept-Language
etag: "catalog-vi-v2"
content-length: 22
DATA: {"id":7,"name":"Book"}
END_STREAM
```

Trong request thông thường:

- `:method` mang method, tương ứng một phần **request line** của HTTP/1.1.
- `:scheme` mang scheme của URI, chẳng hạn `https`.
- `:authority` nêu authority, tương ứng thông tin host/port của target URI.
- `:path` nêu path và query; ngoại lệ nhất định áp dụng cho các dạng request như `CONNECT`.
- `:status` trong response mang **status code**, không kèm reason phrase dạng chữ.

Đây là **cách trình bày logic để học**, không phải chuỗi ký tự được gửi nguyên qua TCP. Trong HTTP/2, header block có mã hóa binary và nén bằng **HPACK**; các frame có header frame riêng. Tên field thông thường phải được mã hóa **chữ thường**; `Content-Type` và `content-type` vẫn là cùng **tên trường về ngữ nghĩa**.

### 3.2. HEADERS và DATA không quyết định status/method thay cho HTTP semantics

Một response HTTP/2 có thể gồm:

```text
HEADERS (:status=200, content-type=application/json, ...)
DATA (một phần byte content)
DATA (phần byte content còn lại, END_STREAM)
```

Hoặc, nếu không có content:

```text
HEADERS (:status=204, END_STREAM)
```

Response `204` vẫn có nghĩa **không có content**. Cờ `END_STREAM` xác định điểm kết thúc truyền tải của stream; nó **không phải** một status code mới. Tương tự, một response `200` với nội dung dài 0 byte cũng có thể kết thúc stream ngay sau HEADERS, nên không thể suy `204` chỉ từ việc “không thấy DATA”.

**Stream** giúp ghép response với request: mỗi giao dịch thường có một stream của HTTP/2. Nhiều stream có thể hoạt động đồng thời trên cùng một kết nối TCP; các frame từ nhiều stream có thể xen kẽ. Do đó, dùng “request thứ nhất → response đầu tiên theo thứ tự byte” như một cách suy đoán trên HTTP/2 là sai.

### 3.3. Vì sao HTTP/2 không dùng `Transfer-Encoding: chunked`?

HTTP/2 đã có **frame và stream termination** để phân định nội dung, nên không cần chuỗi dòng kích thước chunk và last-chunk của HTTP/1.1. Nó vẫn có thể có `Content-Length` nếu giá trị hợp lệ, và việc dùng field này phải phù hợp với số byte content được truyền theo quy tắc HTTP/2; nhưng **không được gửi `Transfer-Encoding: chunked`** như một HTTP/1.1 field.

Đặc biệt, HTTP/2 cấm các field chỉ phục vụ quản lý kết nối HTTP/1.1 như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` và `Upgrade`. `TE` có ngoại lệ hẹp với giá trị `trailers`. Các proxy chuyển phiên bản phải bỏ hoặc chuyển đổi đúng những field dành riêng cho kết nối.

## 4. HTTP/3: cùng ngữ nghĩa trên QUIC

HTTP/3 (RFC 9114) vẫn có request với method/target/fields/content và response với status/fields/content. Nó cũng dùng **HEADERS** và **DATA** frames, nhưng chúng nằm trên **QUIC streams** chứ không phải các HTTP/2 frames đặt trên một luồng TCP chung. Header fields được nén bằng **QPACK**.

### Ví dụ logic HTTP/3

```text
QUIC bidirectional request stream
  HEADERS:
    :method: GET
    :scheme: https
    :authority: api.example.test
    :path: /catalog?lang=vi
    accept: application/json
    accept-language: vi
    if-none-match: "catalog-vi-v1"

  HEADERS (response):
    :status: 200
    content-type: application/json
    etag: "catalog-vi-v2"
    content-length: 22
  DATA:
    {"id":7,"name":"Book"}
  QUIC FIN (kết thúc chiều response)
```

Khối này mô tả **đối tượng logic và thứ tự của từng chiều stream**; không phải bản dump byte thực sự. Mỗi HTTP/3 request được mang trên một **bidirectional QUIC stream**, với chiều gửi request và chiều gửi response riêng trên cùng stream đó. Kết thúc chiều response được đánh dấu ở tầng QUIC (FIN), không phải `CRLF` hoặc dòng chunk-size `0`.

| Thành phần | HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Transport cơ sở | **TCP** | **QUIC** (thường chạy trên UDP) |
| Framing HTTP | HTTP/2 frames | HTTP/3 frames |
| Header compression | **HPACK** | **QPACK** |
| Ghép request–response | Cùng HTTP/2 stream | Cùng bidirectional QUIC request stream |
| Kết thúc message | Kết thúc stream, thường `END_STREAM` | Kết thúc chiều tương ứng của QUIC stream (FIN) |
| Có start-line text HTTP/1.1? | Không | Không |
| Method/status/cache/redirect | Ngữ nghĩa HTTP dùng chung | Ngữ nghĩa HTTP dùng chung |

QUIC dùng mã hóa dựa trên TLS 1.3. Việc các stream QUIC có khả năng phục hồi mất gói độc lập giúp tránh **head-of-line blocking xuyên stream do TCP** của HTTP/2; điều đó **không** có nghĩa mọi tác vụ ứng dụng hết chờ đợi hay mạng không thể gây trễ. HTTP/3 cũng không mặc nhiên “nhanh hơn” trong mọi môi trường: hiệu năng phụ thuộc RTT, mất gói, server, proxy và triển khai.

## 5. Bảng đối chiếu ba phiên bản theo cùng một giao dịch

| Câu hỏi khi đọc request–response | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| **Method ở đâu?** | Request line: `GET /x HTTP/1.1` | Pseudo-header `:method` | Pseudo-header `:method` |
| **Scheme/authority/path ở đâu?** | Request target + `Host` + ngữ cảnh kết nối | `:scheme`, `:authority`, `:path` (với ngoại lệ method đặc biệt) | Tương tự HTTP/2 |
| **Status ở đâu?** | Status line: `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| **Reason phrase `OK`?** | Có thể có trong status line, không quyết định ngữ nghĩa | Không có reason phrase dạng HTTP/1.1 | Không có |
| **Field names?** | Dòng `Name: value`, tên không phân biệt case | Field block; tên mã hóa chữ thường | Field block; tên mã hóa chữ thường |
| **Header được nén bằng gì?** | Không có cơ chế header compression của HTTP/2/3 | HPACK | QPACK |
| **Content ở đâu?** | Message body sau dòng trống | DATA frame(s) | DATA frame(s) |
| **Trailers ở đâu?** | Trailer section sau last-chunk nếu dùng chunked | Trailing HEADERS cuối stream | Trailing HEADERS cuối stream |
| **Phân định kết thúc?** | Phụ thuộc status/method, Content-Length, chunked hoặc đóng kết nối | Frame/stream termination và semantics | QUIC stream termination và semantics |
| **Nhiều request song song?** | Kết nối duy trì; pipelining có quy tắc thứ tự và giới hạn | Multiplex nhiều streams trên một kết nối | Multiplex nhiều QUIC streams |
| **Transport thường gặp?** | TCP, có thể qua TLS (HTTPS) | TCP, thường qua TLS với ALPN `h2` | QUIC với TLS 1.3 và ALPN `h3` |

Trong HTTP/1.1, request line còn có các dạng request-target khác nhau khi gửi qua proxy hoặc dùng `CONNECT`; trong HTTP/2/3, bộ pseudo-header cần có cũng có ngoại lệ cho `CONNECT`. Bảng mô tả **trường hợp HTTP request thông thường**, không phải lời hứa rằng mọi message phải có cùng bộ trường.

## 6. Method và status vẫn có cùng ý nghĩa

Một lý do quan trọng để HTTP được dùng xuyên các phiên bản là **các thao tác và kết quả thuộc tầng ngữ nghĩa**, không phải công cụ riêng của TCP, QUIC hoặc khối HEADERS.

### 6.1. Các method phổ biến

| Method | Ý nghĩa chính | Đặc điểm cần nhớ khi đổi phiên bản |
| --- | --- | --- |
| `GET` | Lấy biểu diễn hiện tại của tài nguyên đích | Có ngữ nghĩa **safe** và **idempotent**; request content không có ngữ nghĩa chung chuẩn hóa |
| `HEAD` | Lấy metadata tương ứng với `GET`, không trả response content | Response vẫn **không có content** ở mọi phiên bản |
| `POST` | Yêu cầu tài nguyên đích xử lý dữ liệu theo ngữ nghĩa của nó | Không mặc định idempotent; việc retry phải cân nhắc |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên đích bằng biểu diễn client gửi | Có ngữ nghĩa idempotent, nhưng không bảo đảm mọi response giống hệt |
| `PATCH` | Áp dụng tập thay đổi theo định dạng patch document | Không mặc định idempotent; phải xét media type và API |
| `DELETE` | Yêu cầu xóa liên kết/chức năng tài nguyên đích theo ngữ nghĩa DELETE | Idempotent về tác động dự kiến, không có nghĩa response luôn cùng status |

**Ví dụ:** Client thực hiện `PUT /books/7` với JSON trên HTTP/1.1, sau đó hệ thống chuyển sang HTTP/2. Nếu URI, method, fields và content tương đương, ý định **thay thế trạng thái tài nguyên** không tự chuyển thành `POST` hay `PATCH`.

### 6.2. Các nhóm status cũng giữ nguyên

| Status | Ngữ nghĩa | Bất biến qua phiên bản |
| --- | --- | --- |
| `200 OK` | Yêu cầu thành công theo ngữ nghĩa method | Không mặc định luôn mang JSON |
| `201 Created` | Yêu cầu thành công và dẫn đến việc tạo tài nguyên | `Location` có thể nêu URI tài nguyên mới |
| `204 No Content` | Thành công, không có response content | Không gửi body ở HTTP/1.1, HTTP/2 hay HTTP/3 |
| `301/302` | Chuyển hướng với các quy tắc lịch sử của user agent | Client xét `Location` và chính sách chuyển hướng |
| `303 See Other` | Hướng client lấy representation khác, thường bằng `GET` | Không phụ thuộc việc HTTP/1.1 có reason phrase |
| `307/308` | Redirect yêu cầu giữ nguyên method khi tự động theo redirect | Không biến `POST` thành `GET` chỉ vì dùng HTTP/3 |
| `304 Not Modified` | Response có điều kiện để xác thực lại cache | Không có response content, vẫn có metadata |
| `404 Not Found` | Không tìm thấy hoặc không muốn tiết lộ representation hiện tại | Body lỗi, nếu có, không nhất thiết là tài nguyên đích |
| `500` | Server gặp điều kiện bất thường không thể hoàn thành yêu cầu | Vẫn là nhóm lỗi server |

**Một response status không phải một HTTP frame:** `404` có thể được biểu diễn bằng status line ở HTTP/1.1, `:status` ở HTTP/2/3. Cách mã hóa khác đi không đổi ý nghĩa “không tìm thấy”.

## 7. Các HTTP fields quan trọng vẫn mang cùng ngữ nghĩa

### 7.1. Content negotiation

Client có thể gửi:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip

```

Server có thể chọn một biểu diễn với `Content-Type: application/json`, `Content-Language: vi` và `Content-Encoding: gzip`. Trên HTTP/2/3, cùng các field `accept`, `accept-language`, `accept-encoding` vẫn mang **cùng sở thích/khả năng của client**, chỉ thay dạng biểu diễn trong header block.

**Phân biệt:** `Accept` mô tả loại response client muốn nhận; `Content-Type` mô tả kiểu representation data của thông điệp mang field. `Content-Encoding: gzip` là **content coding**, không phải cách mã hóa HEADERS bằng HPACK/QPACK và không phải transfer coding `chunked` của HTTP/1.1.

### 7.2. Cache và conditional request

Client gửi điều kiện:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-vi-v2"

```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-vi-v2"
Cache-Control: max-age=120
Vary: Accept-Language

```

Ở HTTP/2/3, response tương đương dùng `:status: 304` và các field `etag`, `cache-control`, `vary` trong header block. **`304` vẫn không có response content.** Cache có thể dùng representation đã lưu phù hợp sau khi cập nhật metadata theo quy tắc RFC 9111.

Một cache hợp lệ không chỉ nhìn URL. Nó còn xét method, những điều kiện sử dụng lại, freshness, validator và những request fields ảnh hưởng lựa chọn được nêu bởi `Vary`. Chuyển HTTP/1.1 sang HTTP/3 **không tự thay đổi ngữ nghĩa cache**, dù gateway có thể đổi cách tuần tự hóa hoặc framing.

### 7.3. Redirect

```http
HTTP/1.1 307 Temporary Redirect
Location: /new-location
Content-Length: 0

```

HTTP/2/3 sẽ diễn đạt logic bằng `:status: 307` và `location: /new-location`, có thể kết thúc stream mà không gửi DATA. Client vẫn phải hiểu **`307` giữ nguyên method** nếu tự động theo redirect. `Location` vẫn là một **HTTP field** chứa URI reference, không phải pseudo-header điều khiển mới.

Không nhầm `Location` với `Content-Location`: cái đầu tham gia ngữ nghĩa status như redirect/tạo mới; cái sau liên quan tới **representation được gửi**. Hai field vẫn khác nhau ở mọi phiên bản.

## 8. HTTP fields nào không được giữ nguyên khi chuyển phiên bản?

**Cùng ngữ nghĩa** không có nghĩa mọi byte header có thể chép y nguyên giữa các giao thức. Nhiều field thuộc **kết nối hiện tại hoặc HTTP/1.1 framing**, không thuộc ngữ nghĩa tài nguyên end-to-end.

| Field/cấu trúc | HTTP/1.1 | HTTP/2 và HTTP/3 |
| --- | --- | --- |
| `Host` | Request field bắt buộc ở HTTP/1.1 | Thường dùng `:authority` để biểu diễn authority; phải tuân thủ quy tắc nhất quán khi có thêm `host` |
| `Connection` | Đánh dấu các field/tùy chọn dành riêng cho một chặng | **Bị cấm** trong HTTP/2/3 |
| `Keep-Alive`, `Proxy-Connection` | Gắn với quản lý kết nối cũ/từng chặng | **Không được chuyển tiếp nguyên dạng** trong HTTP/2/3 |
| `Transfer-Encoding: chunked` | Transfer coding để phân định body và trailers | **Bị cấm**; frame/stream xác định ranh giới |
| `Upgrade` | Cơ chế chuyển đổi giao thức của HTTP/1.1 theo điều kiện | **Không sử dụng theo kiểu HTTP/1.1** trong HTTP/2/3 |
| `TE` | Có thể thông báo khả năng về transfer coding/trailers, và là hop-by-hop | Ngoại lệ hẹp: chỉ giá trị `trailers` được phép |
| `Content-Length` | Có thể phân định message body khi hợp lệ | Có thể hiện diện theo quy tắc kiểm tra độ dài content; **không thay thế** stream framing |
| Các tên trường thường | Không phân biệt hoa/thường | Vẫn cùng ngữ nghĩa, nhưng phải mã hóa **chữ thường** |

Khi proxy/gateway chuyển đổi HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3, nó phải **tái biểu diễn thông điệp**, chuyển đúng control data, giữ ngữ nghĩa fields, và loại bỏ/chuyển đổi các field chỉ có ý nghĩa ở một chặng. Việc chép nguyên `Connection: keep-alive` hoặc `Transfer-Encoding: chunked` sang HTTP/2 không chỉ “khác phong cách”: đó là vi phạm quy tắc giao thức.

### 8.1. Trailer fields cũng thay vị trí

Trong HTTP/1.1, trailer section (nếu có) nằm sau last-chunk của message body dùng chunked:

```text
4\r\n
Wiki\r\n
0\r\n
Server-Timing: db;dur=12.5\r\n
\r\n
```

Trong HTTP/2/3, trailer chuyển thành **trailing HEADERS** ở cuối stream. Cả hai cách đều mang một field đến **sau content**; nhưng không có các dòng kích thước chunk trong HTTP/2/3. Trailer không thể dùng để bổ sung muộn thông tin mà phía nhận phải biết từ đầu, như framing, định tuyến hay xác thực.

## 9. Kết nối, multiplexing và đường đi qua proxy

### 9.1. HTTP/1.1: TCP byte stream và persistent connection

HTTP/1.1 thường dùng một kết nối TCP cho nhiều giao dịch nối tiếp. Nếu sử dụng **pipelining**, nhiều request có thể được gửi trước khi nhận response, nhưng các final response phải được gửi theo **thứ tự request tương ứng**. Vì TCP chỉ cung cấp luồng byte, ranh giới message phải dựa vào HTTP framing; không dựa vào một lần `send` hay `recv`.

### 9.2. HTTP/2: nhiều streams trên một kết nối TCP

Nhiều HTTP/2 streams được ghép xen kẽ frame trên cùng kết nối. Một stream bị chậm ở tầng ứng dụng không nhất thiết chặn mọi stream khác do quy tắc thứ tự request–response của HTTP/1.1. Tuy vậy, **mất gói TCP** có thể khiến byte của các stream khác cùng chờ vì TCP phải tái lập luồng byte theo thứ tự: đó là *transport-level head-of-line blocking*.

### 9.3. HTTP/3: QUIC streams

QUIC cung cấp nhiều stream đáng tin cậy trong cùng kết nối mà không buộc byte của mọi stream phải chờ theo cùng một thứ tự toàn cục như TCP. Khi một stream bị mất dữ liệu, dữ liệu ở các stream khác có thể tiếp tục được giao lên ứng dụng. Điều đó là lợi ích về cách truyền tải, **không thay đổi** ý nghĩa `GET`, `404`, `ETag` hoặc `Location`.

### 9.4. Phiên bản được dùng theo *từng chặng*, không nhất thiết end-to-end

Ví dụ:

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/3 qua QUIC"| E["CDN / Edge proxy"]
    E -->|"HTTP/2 qua TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 qua TCP"| O["Origin server"]
```

Một client có thể thấy HTTP/3 trong DevTools dù origin chỉ nói HTTP/1.1. CDN/gateway chấm dứt từng kết nối, **biểu diễn lại** request/response rồi chuyển tiếp. Vì vậy:

- Phiên bản hiển thị tại client cho biết **chặng client–edge**, không tự chứng minh mọi chặng phía sau cũng dùng phiên bản đó.
- `Connection`, `Transfer-Encoding`, frame IDs và cách mã hóa field thuộc từng chặng; không nên xem chúng là metadata tài nguyên end-to-end.
- Status, method và URI đích được chuyển tiếp/diễn giải theo ngữ nghĩa HTTP, trừ khi proxy thực hiện hành vi chủ động được cấu hình như cache, redirect, xác thực hoặc thay đổi request.
- Nếu có lỗi, cần phân biệt **lỗi giao thức/framing trên một chặng** với **lỗi ứng dụng** do origin tạo ra.

## 10. Thực hành phân tích cùng API qua nhiều phiên bản

### 10.1. Quan sát với curl

Trên môi trường có `curl` được biên dịch với các tính năng tương ứng, có thể thử:

```bash
# Yêu cầu HTTP/1.1
curl --http1.1 -v -i https://example.org/

# Yêu cầu HTTP/2 qua HTTPS nếu phía client/server hỗ trợ
curl --http2 -v -i https://example.org/

# Yêu cầu HTTP/3 khi bản curl và server hỗ trợ
curl --http3-only -v -i https://example.org/
```

**Lưu ý:** Một số bản `curl` không có hỗ trợ HTTP/2/3; server có thể không hỗ trợ phiên bản được yêu cầu hoặc kết nối có thể bị chặn. `--http3-only` yêu cầu HTTP/3 mà không tự fallback sang HTTP/2/1.1. Với `--http2`, cần xem **phiên bản thực tế đã được đàm phán** trong output trước khi kết luận. Không dùng kết quả khác nhau của server do cache, thời điểm, cookie hoặc định tuyến để kết luận “semantics HTTP đã thay đổi”.

Trong output `curl -v`, các header được trình bày dạng text cho người đọc. Nếu kết nối dùng HTTP/2 hoặc HTTP/3, các dòng này **không phải** start-line và field lines HTTP/1.1 nguyên bản trên wire. HTTPS và QUIC còn mã hóa dữ liệu khi truyền, nên không thể nhìn thấy request/header nguyên dạng nếu chỉ bắt gói mạng mà không giải mã.

### 10.2. Checklist so sánh các bản ghi

Khi có hai trace cùng endpoint nhưng khác phiên bản, hãy so theo đúng thứ tự:

1. **Đích:** So sánh scheme, authority, path, query; chú ý `Host` (HTTP/1.1) so với `:authority` (HTTP/2/3).
2. **Ý định:** Method có cùng là `GET`/`POST`/`PUT` không? Có bị thay khi theo redirect không?
3. **Kết quả:** So status code, không so reason phrase. `HTTP/1.1 200 OK` và `:status: 200` tương đương ở tầng status.
4. **Request fields:** `Accept`, `Accept-Language`, `If-None-Match`, `Authorization` có đồng nhất không? Che token trong log.
5. **Response fields:** `Content-Type`, `Content-Encoding`, `Vary`, `ETag`, `Location` và cache directives có cùng ý nghĩa không?
6. **Content và framing:** Byte dữ liệu ứng dụng có cùng không sau khi loại chunk framing/giải content coding? Có phải response `HEAD`/`204`/`304` không có body?
7. **Ghép cặp:** HTTP/1.1 dùng thứ tự trên kết nối; HTTP/2/3 dùng stream. Đừng ghép nhầm frame response của request khác.
8. **Điều kiện kết nối:** Ghi lại h1/h2/h3 thực tế ở từng chặng; phân biệt lỗi TLS/TCP/QUIC với status lỗi ứng dụng.

| Dấu hiệu khác biệt | Cách giải thích đúng | Cách kết luận sai |
| --- | --- | --- |
| HTTP/2 không có dòng `GET /x HTTP/1.1` | Method/target nằm trong pseudo-header | “HTTP/2 không còn method/URL” |
| HTTP/3 không có `Transfer-Encoding: chunked` | Framing của HTTP/3 không dùng chunked | “HTTP/3 không thể stream content” |
| HTTP/2 trả `:status: 304` | Vẫn là cache validation `304` | “304 là status riêng của HTTP/2” |
| HTTP/1.1 dùng `Host`, HTTP/3 dùng `:authority` | Cùng thành phần URI được mã hóa khác | “Server nhận hai tài nguyên khác nhau” nếu authority thực tế giống nhau |
| HTTP/2 có nhiều streams xen kẽ | Request/response ghép theo stream | “Response bị trả sai thứ tự” chỉ vì frame xen kẽ |
| Client hiển thị HTTP/3, origin log HTTP/1.1 | Proxy đã chuyển phiên bản theo chặng | “Một trong hai log chắc chắn sai” |
| Response JSON bị ngắt ở một phiên bản | Cần xem content-length, stream reset, kết nối và transport | “Ngữ nghĩa JSON tự đổi theo HTTP/3” |

## 11. Tự kiểm tra kiến thức

**Câu 1.** `GET` trên HTTP/1.1 và `:method: GET` trên HTTP/2 có cùng ý nghĩa không?

**Đáp án:** Có. Cả hai yêu cầu lấy biểu diễn tài nguyên đích theo ngữ nghĩa HTTP; chỉ khác cách mã hóa thông tin điều khiển.

**Câu 2.** Trong HTTP/2, muốn tìm response status `201` thì phải đọc `HTTP/2 201 Created` ở đâu?

**Đáp án:** Không có status line text kiểu HTTP/1.1. Response dùng **pseudo-header `:status: 201`** trong header block.

**Câu 3.** HTTP/3 không có `Transfer-Encoding: chunked`. Điều đó có ngăn gửi content theo từng phần không?

**Đáp án:** Không. HTTP/3 dùng **DATA frames** trên QUIC request stream; không cần chunk-size line của HTTP/1.1 để streaming.

**Câu 4.** Vì sao proxy không thể copy nguyên `Connection: keep-alive` từ HTTP/1.1 sang HTTP/2?

**Đáp án:** Đây là field **dành riêng cho kết nối HTTP/1.1** và bị cấm trong HTTP/2. Proxy phải xử lý/tái biểu diễn đúng theo giao thức chặng mới.

**Câu 5.** HTTP/1.1 trả `304 Not Modified`, HTTP/3 trả `:status: 304`. Một cái có body, một cái không?

**Đáp án:** **Cả hai không có response content** theo semantics của `304`. Điểm khác là cách thể hiện status và kết thúc message.

**Câu 6.** `Content-Encoding: gzip` có phải HPACK hay QPACK không?

**Đáp án:** Không. Gzip là **content coding của representation data**; HPACK/QPACK nén **HTTP field/header block** trong HTTP/2 và HTTP/3.

**Câu 7.** Nếu HTTP/2 có hai stream xen kẽ frame DATA, thứ tự frame trên kết nối có xác định response nào thuộc request nào không?

**Đáp án:** Không thể dùng thứ tự frame tổng thể để ghép đơn giản. **Stream ID** xác định frame thuộc giao dịch nào; nội dung và thứ tự bên trong mỗi stream được xử lý theo framing.

**Câu 8.** Client dùng HTTP/3 qua CDN, nhưng origin nhận HTTP/1.1. Đây có phải vi phạm giao thức?

**Đáp án:** Không. Phiên bản có thể **khác ở các chặng kết nối**, vì proxy tái biểu diễn HTTP message nhưng phải duy trì ngữ nghĩa đúng theo vai trò của nó.

**Câu 9.** Đổi HTTP/1.1 sang HTTP/2 có làm `POST` tự trở thành idempotent không?

**Đáp án:** Không. **Idempotency là thuộc tính ngữ nghĩa của method**, không phải thuộc tính của HTTP framing hay TCP/QUIC.

**Câu 10.** Client yêu cầu `Accept-Language: vi` nhưng nhận response tiếng Anh khi chuyển HTTP/2. Có chắc lỗi do HTTP/2 đổi semantics không?

**Đáp án:** Không. Phải kiểm tra khả năng lựa chọn representation của server, field `Vary`, cache, proxy, header thực tế và chính sách ứng dụng. Phiên bản HTTP **không tự thay đổi** ý nghĩa của `Accept-Language`.

## Ghi nhớ

- **RFC 9110 quy định ngữ nghĩa HTTP dùng chung:** method, target URI, status code, HTTP fields, content, điều kiện request, cache và redirect.
- **HTTP/1.1 (RFC 9112)** gửi request/status line dạng text, field lines với CRLF và body có framing theo quy tắc HTTP/1.1.
- **HTTP/2 (RFC 9113)** thay cách biểu diễn bằng pseudo-header, HEADERS/DATA frames, HPACK và nhiều streams trên TCP.
- **HTTP/3 (RFC 9114)** tiếp tục dùng pseudo-header và HEADERS/DATA, chuyển sang QUIC streams và nén field bằng QPACK.
- **Connection-specific fields** và `Transfer-Encoding: chunked` của HTTP/1.1 không được sao chép nguyên sang HTTP/2/3. `Content-Encoding: gzip` không liên quan HPACK/QPACK.
- **Chuyển phiên bản không đổi ngữ nghĩa nghiệp vụ của method/status**, nhưng có thể thay cách quan sát lỗi, phân định content, ghép request–response, multiplex và quản lý kết nối.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): định nghĩa giao thức HTTP ở tầng ngữ nghĩa, method, target, status, fields và content.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache selection, freshness, `Vary` và conditional validation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): start-line, field lines, CRLF và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HEADERS/DATA frames, streams, pseudo-header và HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages trên QUIC streams, framing và QPACK.
