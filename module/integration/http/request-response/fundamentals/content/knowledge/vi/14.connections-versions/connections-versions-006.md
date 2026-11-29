# Trường giả (pseudo-header) và biểu diễn thông tin yêu cầu trong HTTP/2

Khi chuyển một ứng dụng từ HTTP/1.1 sang HTTP/2, các endpoint như `GET /v1/products/42` hay `POST /v1/orders` **không đổi ý nghĩa nghiệp vụ**. Nhưng nếu dùng packet capture hoặc công cụ phân tích frame, bạn sẽ không thấy nguyên dòng văn bản `GET /v1/products/42 HTTP/1.1` hay `HTTP/1.1 200 OK` như trong HTTP/1.1. HTTP/2 dùng **khung nhị phân (binary frames)** và các **trường giả (*pseudo-header fields*)** để biểu diễn những thông tin vốn nằm trong request line và status line.

Một HTTP/2 request thông thường sẽ có các trường như `:method`, `:scheme`, `:authority`, `:path`; một HTTP/2 response sẽ có `:status`. Dấu hai chấm ở đầu tên trường **không phải trang trí**: nó đánh dấu một loại field được giao thức HTTP/2 dành riêng, có vị trí và quy tắc sử dụng chặt chẽ hơn các field thông thường như `accept` hay `content-type`.

Bài học thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**. Ta sẽ đi từ URL, method, status, header, body tới cách dựng HTTP/2 message, phân tích request qua proxy, HTTP cache, redirect, content negotiation, lỗi framing/transport và ví dụ thực hành Java/`curl`. Trọng tâm là **đọc đúng thông tin đích và ngữ nghĩa của request, dù cách biểu diễn trên đường truyền đã thay đổi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao HTTP/2 **không dùng request line/status line của HTTP/1.1** và pseudo-header thay thế phần nào của chúng.
2. Đọc đúng `:method`, `:scheme`, `:authority`, `:path`, `:status` và trường đặc biệt `:protocol` trong trường hợp mở rộng phù hợp.
3. Tách **URI đầy đủ** thành scheme, authority, path và query để tạo HTTP/2 request hợp lệ.
4. Phân biệt `:authority` với `Host`, hostname dùng trong DNS, hostname TLS SNI và địa chỉ IP/socket.
5. Nhận biết quy tắc thứ tự, chữ thường, tính bắt buộc, trùng lặp, ngữ cảnh request/response/trailer và các field không hợp lệ.
6. Hiểu **CONNECT thường** khác **extended CONNECT** và không áp quy tắc GET cho mọi request.
7. Giải thích pseudo-header nằm trong **HEADERS/CONTINUATION frames**, được mã hóa bằng **HPACK**, nhưng không phải JSON body.
8. Dùng Java `HttpClient`, `curl` và log/tracing để kiểm tra request mà **không tự đặt pseudo-header như custom header**.
9. Phân biệt HTTP status `400`/`421`/`404` với **HTTP/2 stream/connection errors** và lỗi truyền tải chưa có response.
10. Phân tích đúng cache, redirect, content negotiation, proxy mapping và ranh giới tin cậy.

## 2. Hai lớp cần tách: ngữ nghĩa và biểu diễn

HTTP/2 vẫn dùng HTTP semantics cho **tài nguyên, method, status code, header fields và representation body**. Thay đổi lớn là cách tạo thông điệp trên wire.

| Khía cạnh | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Request target và method | Dòng `GET /path?x=1 HTTP/1.1`, `Host` | `:method`, `:scheme`, `:authority`, `:path` |
| Response status | Dòng `HTTP/1.1 200 OK` | `:status = 200` |
| Header thông thường | Dòng `Accept: application/json` | Field `accept = application/json` trong header block |
| Cách chuyên chở header | Văn bản với CRLF | HPACK header block trong HEADERS/CONTINUATION frames |
| Body | Bytes theo framing `Content-Length`, chunked hoặc quy tắc khác | Bytes trong DATA frames, kết thúc theo stream framing |
| Kết nối | TCP, có thể persistent; pipelining vẫn phải giữ response order | Nhiều streams trên một TCP connection, có thể xen kẽ frames |
| Tên trường trên wire | Field names không phân biệt hoa/thường theo semantics | Tên field **bắt buộc chữ thường** |
| Header `Connection`/`Transfer-Encoding: chunked` | Có ý nghĩa riêng trong HTTP/1.1 | Không được mang nguyên dưới dạng HTTP/2 request/response fields |

Ví dụ cùng một thao tác truy xuất:

```mermaid
flowchart TB
    U["URI + HTTP semantics\nGET https://api.example.test/v1/products/42?lang=vi"] --> V{"Biểu diễn ở chặng nào?"}
    V --> H1["HTTP/1.1\nGET /v1/products/42?lang=vi HTTP/1.1\nHost: api.example.test"]
    V --> H2["HTTP/2\n:method = GET\n:scheme = https\n:authority = api.example.test\n:path = /v1/products/42?lang=vi"]
    H1 --> M["Server xử lý cùng tài nguyên/ngữ nghĩa API"]
    H2 --> M
```

Sơ đồ cho thấy **một ý nghĩa HTTP có nhiều dạng truyền**. Nó không khẳng định HTTP/1.1 và HTTP/2 cùng dùng một TCP connection, hoặc rằng proxy không rewrite URL.

## 3. Nhìn một HTTP/1.1 request đầy đủ trước khi chuyển đổi

Giả sử client muốn đọc sản phẩm trong ứng dụng bán hàng:

```text
URL đầy đủ:
https://api.example.test:8443/v1/products/42?locale=vi&include=stock

Scheme:    https
Authority: api.example.test:8443
Path:      /v1/products/42
Query:     locale=vi&include=stock
Fragment:  (không có)
```

Trong dạng HTTP/1.1 **origin-form** thường gặp:

```http
GET /v1/products/42?locale=vi&include=stock HTTP/1.1
Host: api.example.test:8443
Accept: application/json
Accept-Language: vi
User-Agent: LearningHttpClient/1.0

```

Một server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product42-v3"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

**Cấu trúc cần quan sát:**

- **Method `GET`:** client muốn lấy một representation; `GET` là safe và idempotent theo HTTP semantics.
- **Request target `/v1/products/42?...`:** path và query xác định tài nguyên/biến thể được yêu cầu.
- **`Host`:** authority HTTP/1.1 cho virtual hosting và định tuyến.
- **`Accept`/`Accept-Language`:** các header fields thông thường để thương lượng response.
- **Response status `200`:** thông điệp đã thành công về ngữ nghĩa HTTP.
- **`Content-Type`, `ETag`, `Vary`:** metadata của representation.
- **Body JSON:** vẫn là representation của tài nguyên; không phải request line hay frame.

Nếu chuyển sang HTTP/2, những nội dung có ý nghĩa này vẫn cần được biểu diễn nhất quán, nhưng **không thể copy nguyên textual start line vào HEADERS frame**.

## 4. HTTP/2 pseudo-header là gì?

**Pseudo-header field** là field có tên bắt đầu bằng ký tự `:` và được HTTP/2 định nghĩa để mang thông tin điều khiển **của HTTP message** mà HTTP/1.x truyền qua request line hoặc status line, cùng một số cơ chế đặc biệt khác.

### 4.1. Bảng các pseudo-header cơ bản

| Tên field | Xuất hiện ở | Giá trị ví dụ | Vai trò |
| --- | --- | --- | --- |
| `:method` | Request | `GET`, `POST`, `HEAD`, `CONNECT` | HTTP method |
| `:scheme` | Request thông thường | `https` | Scheme của target URI |
| `:authority` | Request thông thường; đặc biệt quan trọng với CONNECT | `api.example.test:8443` | Authority của target URI |
| `:path` | Request thông thường | `/v1/products/42?locale=vi` | Path và query của target URI |
| `:status` | Response | `200`, `404`, `304` | HTTP status code |
| `:protocol` | **Extended CONNECT** khi được hỗ trợ/cho phép | `websocket` | Chỉ định giao thức tạo tunnel mở rộng |

Không tự nghĩ ra `:userId`, `:token`, `:version` hoặc `:content-type` như pseudo-header của API. **Dấu `:` là không gian tên đặc biệt của giao thức**, không phải cách đặt tên custom metadata.

### 4.2. Ví dụ header block request HTTP/2

```text
Request trên stream 1 (biểu diễn logic, không phải wire bytes):

:method         GET
:scheme         https
:authority      api.example.test:8443
:path           /v1/products/42?locale=vi&include=stock
accept          application/json
accept-language vi
user-agent      LearningHttpClient/1.0
```

Và response:

```text
Response trên cùng stream 1:

:status        200
content-type   application/json; charset=utf-8
cache-control  public, max-age=60
etag           "product42-v3"
vary           accept-language

DATA body:
{"id":42,"name":"Bình giữ nhiệt"}
```

Cách viết trên là **dạng dễ đọc được giải mã**, không phải các dòng văn bản HTTP/2 gửi nguyên xi qua socket. Thực tế field section được nén **HPACK** rồi đặt vào HEADERS/CONTINUATION frames; JSON body được đặt trong DATA frames.

### 4.3. Một request HTTP/2 vẫn có headers thông thường

Những trường như `accept`, `content-type`, `authorization`, `cookie`, `if-none-match`, `cache-control` và `origin` vẫn tồn tại. Chúng **không phải** pseudo-header.

Sự khác nhau:

- `:method` được HTTP/2 dành riêng để biểu diễn method.
- `accept` thể hiện kiểu response mà client chấp nhận theo HTTP semantics.
- `authorization` mang thông tin xác thực theo cơ chế API, nhưng **không cho phép thư viện tự bỏ qua phân quyền**.
- `cookie` có thể hỗ trợ session; session không đồng nhất với TCP connection hay HTTP/2 stream.
- `content-type` mô tả media type của body.
- `content-length` có thể xuất hiện khi hợp lệ, nhưng **không thay** `END_STREAM` trong framing của HTTP/2.

## 5. Bốn pseudo-header request thông thường: :method, :scheme, :authority, :path

### 5.1. :method — tên thao tác HTTP

`:method` mang method như `GET`, `POST`, `PUT`, `DELETE`, `HEAD`, `OPTIONS` hoặc `CONNECT`.

```text
:method = GET
:path   = /v1/products/42
```

Vẫn cùng ngữ nghĩa:

- `GET` yêu cầu representation, safe và idempotent theo đặc tả.
- `HEAD` tương tự GET nhưng response **không có body**.
- `POST` thường có thể tạo hoặc xử lý dữ liệu; **không mặc định idempotent**.
- `PUT` và `DELETE` idempotent theo intended effect, nhưng implementation vẫn phải đúng.
- `OPTIONS` có thể dùng để hỏi khả năng; browser CORS preflight là một trường hợp ứng dụng.

**Không dùng `:method=GET` để truyền dữ liệu như “user = GET”**. Một gateway có thể route theo method, nhưng ý nghĩa của method vẫn do HTTP semantics điều chỉnh.

### 5.2. :scheme — scheme của target URI

`:scheme` thường là `https` hoặc `http`:

```text
:scheme = https
```

Nó phản ánh **scheme của target URI**, không phải tên giao thức `h2`, port TCP hay phiên bản HTTP. Các giá trị:

- `https`: target URI dùng HTTPS.
- `http`: target URI dùng HTTP.

**Quan trọng:** `:scheme=https` không tự chứng minh **mọi chặng** về origin đều mã hóa. Một client có thể dùng HTTPS/H2 tới reverse proxy, rồi proxy gọi origin qua HTTP/1.1 trên chặng nội bộ. Proxy phải diễn giải và chuyển tiếp scheme/forwarded metadata theo ranh giới tin cậy.

`:scheme` cũng không thay `Content-Encoding`, TLS certificate validation hay authorization.

### 5.3. :authority — host và port theo URI authority

Ví dụ:

```text
:authority = api.example.test
:authority = api.example.test:8443
:authority = [2001:db8::1]:8443
```

**Authority** của URI có thể chứa host và port tùy cấu trúc URL. Ví dụ IPv6 literal sử dụng dấu ngoặc vuông. Khi một URL có userinfo, HTTP/2 `:authority` **không được chứa userinfo**. Không nhét `username:password@` vào `:authority`.

Các khái niệm cần tách:

| Khái niệm | Ví dụ | Mục đích |
| --- | --- | --- |
| URI authority | `api.example.test:8443` | Nhận diện authority của target resource |
| `:authority` | `api.example.test:8443` | Truyền URI authority trong HTTP/2 request |
| HTTP/1.1 `Host` | `Host: api.example.test:8443` | Trường về authority trong HTTP/1.1 |
| DNS hostname | `api.example.test` | Tra địa chỉ mạng; không bao gồm path |
| TLS SNI hostname | Thường `api.example.test` | Lựa chọn virtual host/certificate ở TLS handshake |
| Địa chỉ TCP peer | Ví dụ một IP và port thực | Endpoint của connection ở **chặng hiện tại** |
| Header `X-Forwarded-Host` | Tùy proxy | Metadata được proxy đáng tin thiết lập/chuẩn hóa nếu hệ thống dùng |

**Không tự đồng nhất** tất cả các hàng. DNS có thể trỏ client tới CDN; TLS SNI dùng để chọn chứng chỉ trên một chặng; còn `:authority` giúp HTTP server/gateway xác định target authority của request.

### 5.4. :path — path và query, không chứa fragment

`:path` trong request thông thường chứa **path** và **query nếu có**:

```text
URL:
https://api.example.test/v1/products/42?locale=vi&include=stock#section

:scheme    = https
:authority = api.example.test
:path      = /v1/products/42?locale=vi&include=stock
```

Phần **fragment** `#section` thuộc định vị phía client và **không gửi lên HTTP request target**. Không đưa `#section` vào `:path` như một phần request được gửi.

Các quy tắc thực tế:

- Với URI có path rỗng, request thông thường phải dùng path thích hợp, thường **`/`**.
- Query là thành phần của request target sau ký tự `?`, ví dụ `/search?q=http2`.
- `:path` **không phải URL đầy đủ**; không gắn `https://api.example.test` vào trước nó trong request thông thường.
- Path và query **nhạy cảm với encoding**; ký tự `%2F` và `/` có thể được ứng dụng/router diễn giải khác nhau theo chính sách.
- Không tự decode/normalize/re-encode bừa bãi khi proxy chuyển request, vì có thể đổi tài nguyên hoặc tạo bất đồng giữa security filter và router.
- Trường `:path` phải tuân theo cú pháp hợp lệ; khi không thích hợp, server/gateway phải xử lý request malformed theo giao thức.

### 5.5. Trường hợp OPTIONS *

Với request `OPTIONS` áp dụng cho toàn server, dạng HTTP/1.1 có thể dùng request target `*`:

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

Trong HTTP/2, trường hợp ấy dùng:

```text
:method    = OPTIONS
:scheme    = https
:authority = api.example.test
:path      = *
```

Đây là **ngoại lệ được định nghĩa**, không phải gợi ý sử dụng `:path=*` cho mọi URL. Không đồng nhất `OPTIONS *` với browser CORS preflight thông thường tới một endpoint cụ thể.

## 6. Dựng target URI từ pseudo-headers

Một client HTTP/2 thông thường có thể xuất phát từ URL:

```text
https://api.example.test:8443/v1/orders/123?include=items
```

Chia thành:

```text
:scheme    https
:authority api.example.test:8443
:path      /v1/orders/123?include=items
:method    GET
```

Khi diễn giải target URI, server/gateway dựa trên pseudo-headers và quy tắc protocol, không lấy method hoặc tài nguyên từ TCP port một cách tự phát.

### 6.1. Cách đọc một URI ở mức logic

```mermaid
flowchart TD
    A["URL: https://api.example.test:8443/v1/orders/123?include=items"] --> S[":scheme = https"]
    A --> U[":authority = api.example.test:8443"]
    A --> P[":path = /v1/orders/123?include=items"]
    M[":method = GET"] --> H["HTTP/2 HEADERS field section"]
    S --> H
    U --> H
    P --> H
    H --> R["Gateway/Origin route + HTTP semantics"]
```

`:method` **không phải thành phần của URI** nhưng là một trong các field cần thiết để tạo request đúng ngữ nghĩa.

### 6.2. URI với default port, nondefault port và IPv6

| URL ban đầu | `:scheme` | `:authority` | `:path` |
| --- | --- | --- | --- |
| `https://api.example.test/` | `https` | `api.example.test` | `/` |
| `https://api.example.test:443/v1/p` | `https` | `api.example.test:443` khi URL biểu diễn explicit port | `/v1/p` |
| `https://api.example.test:8443/v1/p?q=1` | `https` | `api.example.test:8443` | `/v1/p?q=1` |
| `http://api.example.test/search?q=h2` | `http` | `api.example.test` | `/search?q=h2` |
| `https://[2001:db8::1]:8443/health` | `https` | `[2001:db8::1]:8443` | `/health` |

Về mặt URI equivalence, một stack có thể chuẩn hóa/default-port handling theo quy tắc, nhưng **không nên suy rằng mọi proxy giữ nguyên cách viết authority y hệt client**. Khi debugging, cần phân biệt authority **logic**, authority trên **từng chặng**, và địa chỉ **kết nối thật**.

### 6.3. Một URI có query rỗng hay dấu #?

Ví dụ:

```text
Client URL: https://api.example.test/search?q=a%2Fb#top

HTTP/2 request fields:
:method    = GET
:scheme    = https
:authority = api.example.test
:path      = /search?q=a%2Fb

Không gửi fragment #top.
Không tự biến a%2Fb thành a/b nếu API/router coi chúng khác nhau.
```

Việc encode đúng URL là trách nhiệm phối hợp giữa ứng dụng và URI/HTTP library. Nếu nhập user input vào query, hãy dùng API encode tham số phù hợp, **không nối chuỗi tùy tiện** khiến ký tự `&`, `?`, `#` làm đổi cấu trúc.

## 7. :status trong response HTTP/2

HTTP/1.1 response status line:

```http
HTTP/1.1 201 Created
Location: /v1/orders/123
Content-Type: application/json

{"id":123}
```

HTTP/2 mô tả tương ứng:

```text
Response HEADERS trên cùng request stream:
  :status        = 201
  location       = /v1/orders/123
  content-type   = application/json

Response DATA:
  {"id":123}

Kết thúc response: END_STREAM theo framing.
```

**`:status` chứa mã trạng thái HTTP ba chữ số**, ví dụ `200`, `201`, `304`, `401`, `404`, `429`, `502`, `504`. Không có reason phrase `OK`/`Created`/`Not Found` như phần văn bản của status line HTTP/1.1.

**Không dùng pseudo-header `:status` trong request**, và **không dùng `:method` trong response**. Một HTTP/2 message dùng pseudo-headers phù hợp với **loại message** đang mang.

### 7.1. Response 1xx và final response

Một request có thể nhận informational response như `100 Continue` hoặc `103 Early Hints` trước final response.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    C->>S: Stream 1 HEADERS: POST /upload, Expect: 100-continue
    S-->>C: Stream 1 HEADERS: :status=100
    C->>S: Stream 1 DATA: request body + END_STREAM
    S-->>C: Stream 1 HEADERS: :status=201
    S-->>C: Stream 1 DATA: JSON + END_STREAM
```

Đây là trình tự minh họa một trường hợp server chấp nhận gửi body. `100` là **informational response**, không phải final response; `201` mới là kết quả cuối cho request đó.

HTTP/2 **không sử dụng `101 Switching Protocols`** theo cách nâng cấp kết nối của HTTP/1.1. Nếu cần một cơ chế tunnel đặc biệt, hãy dùng CONNECT/extended CONNECT theo các quy tắc phù hợp, không mô phỏng bằng cách tự chèn status `101`.

### 7.2. Response không có body và HEAD

- Response cho request `HEAD` không mang response body, dù có thể có metadata mô tả representation của GET tương ứng.
- `204 No Content` và `304 Not Modified` không mang response body.
- Status `1xx` là informational, không phải final response có JSON body.
- Với response không mang body, HTTP/2 vẫn cần kết thúc stream đúng framing; không gửi JSON rỗng như một yêu cầu bắt buộc.

**`:status=304` không khiến cache tự có body mới**. Cache cần bản representation đã lưu phù hợp để tái sử dụng sau revalidation.

## 8. Thứ tự và tính hợp lệ của pseudo-header fields

Pseudo-header không chỉ là “header bắt đầu bằng dấu hai chấm”. Chúng có những quy tắc chặt chẽ để message có nghĩa thống nhất.

### 8.1. Pseudo-headers phải xuất hiện trước fields thông thường

Đúng về ý tưởng:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/products/42
accept     application/json
user-agent ExampleClient
```

Sai:

```text
accept     application/json
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/products/42
```

HTTP/2 yêu cầu **pseudo-header fields đứng trước các regular header fields** trong cùng field section. Message có pseudo-header sau regular field được xem là **malformed** theo protocol.

Thứ tự tương đối giữa các pseudo-header được phép có thể khác nhau theo cách encoder xây field section, miễn thỏa quy tắc và các yêu cầu bắt buộc; không nên gắn logic ứng dụng với một thứ tự duy nhất như `:method` luôn byte đầu.

### 8.2. Phải dùng đúng bộ field cho từng loại message

| Loại message | Các pseudo-header dự kiến | Không hợp lệ nếu |
| --- | --- | --- |
| GET/POST/PUT/DELETE thông thường | `:method`, `:scheme`, `:path` và authority phù hợp | Thiếu trường bắt buộc, lặp field, dùng `:status` |
| Response thông thường | `:status` | Có `:method`/`:path` hoặc thiếu `:status` |
| Header trailers | **Không có pseudo-headers** | Trailer chứa `:status`, `:path`... |
| CONNECT thường | `:method = CONNECT` và `:authority` dạng host:port | Tự thêm `:scheme`/`:path` như GET |
| Extended CONNECT hợp lệ | `:method=CONNECT`, `:protocol` và các pseudo-headers được yêu cầu | Chưa thương lượng hỗ trợ, thiếu trường hoặc sai ngữ cảnh |

**Bắt buộc trong request thường** có các ngoại lệ được định nghĩa (CONNECT là điển hình). Đừng áp bảng GET cho mọi request. Trường `:authority` trong request thông thường nên được dùng để biểu diễn target authority khi có authority, còn các yêu cầu tính hợp lệ cụ thể phụ thuộc loại target URI; không nên coi một request thiếu thông tin authority cần thiết là hợp lệ chỉ nhờ có một header tên tùy ý.

### 8.3. Không được lặp cùng pseudo-header

Ví dụ sai:

```text
:method    GET
:method    POST
:scheme    https
:authority api.example.test
:path      /v1/orders
```

Hai giá trị `:method` gây mâu thuẫn về HTTP method. Đây không phải “hai request trên cùng stream”; nó là **một header block malformed**.

### 8.4. Tên field phải chữ thường

HTTP/2 yêu cầu field names dạng lowercase, gồm cả regular fields. Ví dụ:

```text
Hợp lệ về cách đặt tên:
  content-type
  accept-language
  :method
  :authority

Không hợp lệ trên wire HTTP/2:
  Content-Type
  ACCEPT-LANGUAGE
  :Method
```

Trong source code Java, bạn có thể viết `.header("Accept", "application/json")`; HTTP library sẽ biểu diễn theo version thích hợp. Không có nghĩa trên wire HTTP/2 có field name viết hoa.

**Giá trị** của header fields không đồng loạt bị ép chữ thường: token method `GET` giữ cách viết tương ứng, và value của `authorization`, ETag hay media parameter phải được diễn giải theo semantics riêng.

### 8.5. Một pseudo-header sai ngữ cảnh không tự tạo HTTP status

Một header block malformed có thể dẫn tới **HTTP/2 stream error** theo quy tắc, chứ không nhất thiết server trả một response `400 Bad Request` có body JSON. Sự khác nhau giữa **application rejection** và **protocol error** rất quan trọng; phần chẩn đoán bên dưới sẽ phân tích.

## 9. Header field section, HEADERS frame, HPACK và stream

Pseudo-header fields **không tồn tại dưới dạng text lines tự do** trên TCP. Chúng được mã hóa cùng regular header fields thành **header block** sử dụng HPACK, rồi truyền trong các HTTP/2 frames.

### 9.1. Một request GET không có body

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: Một TCP/TLS connection, stream 1
    C->>S: HEADERS stream 1: pseudo-headers + accept
    Note over C,S: END_HEADERS, END_STREAM cho request GET không body
    S-->>C: HEADERS stream 1: :status=200 + content-type
    S-->>C: DATA stream 1: JSON body + END_STREAM
```

Một HEADERS frame có thể mang `END_HEADERS` (header block đủ) và `END_STREAM` (chiều request kết thúc) cùng lúc.

### 9.2. Một request POST có JSON body

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    C->>S: HEADERS stream 3: :method=POST, :path=/v1/orders
    Note over C,S: END_HEADERS, chưa END_STREAM
    C->>S: DATA stream 3: JSON body
    C->>S: DATA stream 3: END_STREAM
    S-->>C: HEADERS stream 3: :status=201, location=...
    S-->>C: DATA stream 3: JSON + END_STREAM
```

Các bước DATA có thể được gộp thành một frame cuối; sơ đồ tách riêng để minh họa ý nghĩa. **`END_HEADERS` chỉ báo header block hoàn chỉnh; `END_STREAM` mới báo chiều stream đã kết thúc.**

### 9.3. CONTINUATION và header block lớn

Nếu một header block không chứa hết trong một HEADERS frame, nó có thể được tiếp tục bằng **CONTINUATION frames**:

```text
Stream 1:
  HEADERS      (fragment header block, chưa END_HEADERS)
  CONTINUATION (fragment tiếp theo)
  CONTINUATION (fragment cuối, END_HEADERS)

Sau đó mới các frames thích hợp khác.
```

Không được tùy tiện chen DATA của stream khác vào **giữa chuỗi HEADERS/CONTINUATION còn dang dở** theo quy tắc framing. HTTP/2 cho phép nhiều streams xen kẽ, nhưng **header block contiguity** vẫn là giới hạn phải tôn trọng.

### 9.4. HPACK nén metadata, không nén JSON

**HPACK** là cơ chế mã hóa/nén header fields của HTTP/2, có thể dùng bảng tĩnh/bảng động và kỹ thuật mã hóa chuỗi. Nó giảm overhead khi nhiều request lặp `:authority`, `accept` hoặc các regular fields.

```text
Thông tin ứng dụng:
  GET /v1/products/42
  Accept: application/json

HTTP/2 field section:
  :method=GET, :scheme=https, :authority=..., :path=...
  accept=application/json

HPACK:
  Header block được mã hóa/nén

HTTP/2 framing:
  HEADERS, CONTINUATION (nếu cần)

Body:
  DATA frames chứa JSON/HTML/PDF/... (không tự gzip vì HPACK)
```

Cần phân biệt:

| Cơ chế | Áp dụng | Không thay thế |
| --- | --- | --- |
| **HPACK** | Header fields của HTTP/2 | HTTP cache, content coding body |
| **`Content-Encoding: gzip`/`br`** | Representation/body | HPACK, TLS |
| **TLS** | Bảo mật bytes trên chặng kết nối | Authorization tài nguyên |
| **HTTP cache** | Lưu và dùng lại representation | Dynamic table của HPACK |
| **Stream ID** | Ghép frames của một HTTP/2 request–response | Request ID xuyên hệ thống, session ID |

**Không log thô bearer token/cookie chỉ để xem HPACK**. Việc nén header chứa secret cần được cấu hình/triển khai có cân nhắc bảo mật; có HPACK không đồng nghĩa thông tin được an toàn nếu đưa vào log.

### 9.5. Multiplexing không làm mất pseudo-headers

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: Một TCP/TLS connection
    C->>S: Stream 1 HEADERS: :method=GET, :path=/slow
    C->>S: Stream 3 HEADERS: :method=GET, :path=/fast
    S-->>C: Stream 3 HEADERS: :status=200
    S-->>C: Stream 3 DATA: body + END_STREAM
    S-->>C: Stream 1 HEADERS: :status=200
    S-->>C: Stream 1 DATA: body + END_STREAM
```

Mỗi stream có **header field sections của riêng request/response đó**. Không có một `:method` hay `:authority` chung áp dụng cho toàn bộ TCP connection, dù HPACK dynamic table có thể được tái sử dụng ở ngữ cảnh connection.

## 10. CONNECT thường: bộ pseudo-header khác request GET

`CONNECT` là một trường hợp đặc biệt quan trọng vì nó dùng HTTP để yêu cầu tạo **tunnel** tới authority đích.

### 10.1. HTTP/1.1 CONNECT dùng authority-form target

Ví dụ:

```http
CONNECT db.example.test:443 HTTP/1.1
Host: db.example.test:443

```

`CONNECT` yêu cầu proxy tạo kết nối tới đích; sau response thành công, dữ liệu trao đổi qua tunnel tuân theo cách dùng của tunnel, không còn là request–response HTTP/1.1 thường ở bên trong nếu proxy không giải mã.

### 10.2. HTTP/2 CONNECT thông thường

Một request CONNECT chuẩn trong HTTP/2 dùng:

```text
:method    = CONNECT
:authority = db.example.test:443

Không gửi:
  :scheme
  :path
```

Đây là điểm khác hẳn GET/POST thông thường: **CONNECT không đưa `:scheme` và `:path` như một HTTP URI request bình thường**.

Server/proxy có thể trả:

```text
:status = 200

Sau khi tunnel được thiết lập:
  DATA frames trên stream CONNECT mang bytes của tunnel
  Các quy tắc stream/flow control tiếp tục áp dụng
```

**Tunnel của HTTP/2 CONNECT nằm trên một stream**, không biến toàn bộ HTTP/2 connection thành một tunnel duy nhất. Các HTTP/2 streams khác có thể tiếp tục tồn tại theo quy tắc và chính sách.

### 10.3. CONNECT không tự cấp quyền truy cập mọi host/port

Một forward proxy phải có policy cho phép đích, port, identity, quota và bảo vệ chống truy cập hệ thống nội bộ trái phép. `:authority` trong CONNECT không phải “đường tắt” để bỏ qua kiểm soát truy cập.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant P as Forward Proxy
    participant T as Tunnel target

    C->>P: Stream 1 HEADERS: :method=CONNECT, :authority=target:443
    Note over P: Xác thực/quyền, kiểm tra destination policy
    P->>T: Thiết lập kết nối nếu được phép
    T-->>P: Connection established
    P-->>C: Stream 1 HEADERS: :status=200
    C->>P: Stream 1 DATA: tunnel bytes
    P->>T: Chuyển tunnel bytes
    T-->>P: Tunnel bytes phản hồi
    P-->>C: Stream 1 DATA: tunnel bytes
```

Sơ đồ chỉ minh họa **một trường hợp proxy được phép tạo tunnel**; không khẳng định mọi HTTP/2 server đều hỗ trợ CONNECT.

## 11. Extended CONNECT và :protocol

HTTP/2 còn có **extended CONNECT**, được định nghĩa cho những trường hợp cần chỉ rõ giao thức được mở tunnel, ví dụ WebSocket qua HTTP/2.

### 11.1. Ví dụ mô hình WebSocket over HTTP/2

```text
:method    = CONNECT
:protocol  = websocket
:scheme    = https
:authority = chat.example.test
:path      = /chat
sec-websocket-protocol = chat.v1
```

Trong trường hợp này, khác CONNECT thường, extended CONNECT **sử dụng thêm `:protocol` cùng các pseudo-header tương ứng**. Chúng chỉ hợp lệ khi các điều kiện thương lượng/hỗ trợ của cơ chế mở rộng được đáp ứng.

### 11.2. SETTINGS_ENABLE_CONNECT_PROTOCOL

Extended CONNECT không phải thứ client được gửi tùy ý tới mọi HTTP/2 server. Cơ chế này dựa trên quảng bá hỗ trợ bằng **`SETTINGS_ENABLE_CONNECT_PROTOCOL`** theo quy tắc. Client chỉ dùng `:protocol` của extended CONNECT sau khi peer đã thông báo hỗ trợ phù hợp.

Nếu server không hỗ trợ hoặc request sai cấu trúc, client phải xử lý theo protocol/error contract, không “thử giả thành GET” hay tự nhét `Upgrade: websocket` của HTTP/1.1 vào thông điệp HTTP/2.

### 11.3. Phân biệt CONNECT thường với extended CONNECT

| Đặc điểm | CONNECT thông thường | Extended CONNECT |
| --- | --- | --- |
| `:method` | `CONNECT` | `CONNECT` |
| `:authority` | Đích host:port | Authority của target URI |
| `:scheme` | **Không có** | **Có** theo quy tắc mở rộng |
| `:path` | **Không có** | **Có** theo quy tắc mở rộng |
| `:protocol` | **Không có** | **Có**, ví dụ `websocket` |
| Điều kiện đặc biệt | CONNECT tunnel theo policy | Server đã quảng bá hỗ trợ qua SETTINGS |
| Dữ liệu sau khi chấp nhận | DATA bytes của tunnel | DATA bytes theo protocol đã mở rộng |

**Không áp dụng máy móc bộ bốn `:method`/`:scheme`/`:authority`/`:path` cho CONNECT thường**. Đây là một trong những lỗi đọc pseudo-header phổ biến nhất.

## 12. :authority và Host: gần nghĩa nhưng phải xử lý đúng ranh giới

HTTP/1.1 dùng `Host` trong request. HTTP/2 dùng `:authority` để biểu diễn authority của target URI, nhưng **regular field `host` vẫn có thể xuất hiện** trong những tình huống phù hợp; không nên tuyên bố `host` hoàn toàn bị cấm trong HTTP/2.

### 12.1. Mapping trong request bình thường

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Sang HTTP/2:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/products/42
accept     application/json
```

Ở ví dụ này authority của request HTTP/2 được biểu diễn bằng `:authority`; proxy/HTTP stack phải chuyển đổi nhất quán sang `Host` khi gửi chặng HTTP/1.1.

### 12.2. Khi cả :authority và host xuất hiện

Giả sử header block như sau:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/orders/123
host       other.example.test
```

Đây là tình huống **mâu thuẫn** có thể gây sai lệch route và rủi ro bảo mật nếu gateway xét `:authority` nhưng origin lại xét `host`.

Hướng xử lý đúng:

1. **Không chọn tùy tiện mỗi nơi một giá trị.**
2. Ở HTTP/2 request, thành phần nhận phải tuân thủ quy tắc xác định target URI từ pseudo-headers; không dùng regular `host` để thay thế `:authority` một cách mù quáng.
3. Proxy khi chuyển sang HTTP/1.1 phải **tạo Host phù hợp với target authority mà nó định chuyển tiếp**, xử lý/kiểm tra mâu thuẫn theo policy và tiêu chuẩn.
4. Khi thấy mismatch bất thường, nên xem đó là tín hiệu cần validate/reject hoặc áp chính sách rõ, không tiếp tục chuyển tiếp một request mơ hồ qua nhiều parser.
5. Trong reverse proxy có virtual hosts/multi-tenancy, cần xác minh authority này được phép phục vụ trên endpoint hiện tại.

**Đừng suy rằng `Host` trong HTTP/1.1 và `:authority` trong HTTP/2 giống hệt mọi byte hoặc có thể hoán đổi tự do qua mọi chặng**; chúng phục vụ thông tin target tương ứng nhưng tuân thủ quy tắc framing/validation riêng.

### 12.3. TLS SNI có thể khác HTTP authority

TLS SNI được gửi khi thiết lập TLS ở chặng bảo mật, còn `:authority` nằm trong HTTP request. Với HTTP/2 có **connection coalescing** khi client được phép dùng một connection đã thiết lập cho nhiều origins theo điều kiện bảo mật/chứng chỉ và policy, các request trên cùng connection có thể có `:authority` khác nhau.

Ví dụ minh họa:

```text
TCP/TLS connection tới edge X
  Stream 1: :authority = images.example.test
  Stream 3: :authority = api.example.test

Chỉ hợp lệ khi client/server/connection đáp ứng điều kiện
coalescing và endpoint có thẩm quyền phục vụ cả hai origins.
```

**Không mặc định** mọi connection có thể chở requests của hai hostname khác nhau. Nếu một server nhận request cho origin mà nó không sẵn sàng/không có thẩm quyền phục vụ trên connection đó, `421 Misdirected Request` có thể là HTTP response thích hợp.

### 12.4. Không dùng IP/socket để phân quyền nghiệp vụ

- IP của TCP peer có thể là CDN/gateway, không phải IP thật của người dùng.
- `:authority` cho biết HTTP target authority, không phải user identity.
- Một HTTP/2 connection có thể chở **nhiều HTTP requests**, và proxy connection pool có thể chuyển request của nhiều tenants.
- Quyền truy cập `/v1/orders/123` phải dựa vào **credential/identity và quyền tài nguyên**, không chỉ dựa vào `:authority` hoặc TCP connection ID.

## 13. Proxy chuyển HTTP/1.1 ↔ HTTP/2 như thế nào?

HTTP proxy hoặc API gateway có thể nhận một request bằng HTTP/2 rồi chuyển tiếp bằng HTTP/1.1. Nó phải **dịch cấu trúc giao thức**, không chỉ copy bytes.

### 13.1. Một hành trình nhiều phiên bản

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN edge
    participant G as API Gateway
    participant O as Origin Java API

    Note over C,E: HTTP/2 (TLS/TCP)
    C->>E: Stream 1 HEADERS: :method=GET, :authority=api.example.test, :path=/v1/products/42
    Note over E,G: HTTP/2 hoặc HTTP/1.1 theo cấu hình
    E->>G: Forward request tương đương
    Note over G,O: HTTP/1.1 (TCP hoặc TLS/TCP)
    G->>O: GET /v1/products/42 HTTP/1.1 + Host
    O-->>G: HTTP/1.1 200 OK + JSON
    G-->>E: HTTP response tương ứng
    E-->>C: Stream 1 HEADERS :status=200 + DATA JSON
```

Ở phía client, request nằm trên HTTP/2 stream. Ở origin, nó có thể được nhận dưới dạng HTTP/1.1. **Một request logic có nhiều cách biểu diễn trên các chặng**.

### 13.2. Bảng chuyển đổi

| Thông tin | HTTP/2 → HTTP/1.1 | HTTP/1.1 → HTTP/2 |
| --- | --- | --- |
| Method | `:method` → method trong request line | Request method → `:method` |
| Path/query | `:path` → request target phù hợp | Request target + URI context → `:path` |
| Scheme | `:scheme`, ngữ cảnh proxy → target URI context | Scheme đích → `:scheme` |
| Authority | `:authority` → `Host` phù hợp | Target authority/Host → `:authority` |
| Response status | `:status` → HTTP/1.1 status line | Status code → `:status` |
| Regular fields | Chuyển theo quy tắc HTTP field semantics | Chuyển thành lowercase names và HPACK fields |
| Body | DATA frames → Content-Length/chunked/close-delimited framing hợp lệ | HTTP/1.x body → DATA frames + END_STREAM |
| Connection-specific fields | **Không tạo bừa HTTP/2 fields** | **Loại/chuẩn hóa hop-by-hop** trước khi gửi h2 |
| Stream/connection error | Proxy quyết định xử lý theo chặng/contract | Không có mapping 1:1 cho mọi lỗi |

**Không được gửi `Connection: keep-alive` hoặc `Transfer-Encoding: chunked` như regular fields HTTP/2**. Chúng là cơ chế dành cho HTTP/1.x hop/framing, không phải metadata end-to-end.

### 13.3. Rewrite nội bộ khác HTTP redirect

Gateway có thể **rewrite**:

```text
Client request:
  :authority = api.example.test
  :path      = /public/products/42

Gateway forward tới origin:
  GET /internal/catalog/42 HTTP/1.1
  Host: catalog.internal.example.test
```

Đây là **internal forwarding/rewrite**, client có thể chỉ nhận một final response.

Ngược lại, gateway trả redirect:

```text
HTTP/2 response:
  :status  = 308
  location = https://api.example.test/v2/products/42
```

thì **client quyết định theo `Location` và phát một HTTP request mới**, có thể là một stream mới. Không nhầm hai mô hình.

### 13.4. Trusted forwarded metadata

Trong hệ thống nhiều proxy, origin có thể cần biết scheme/host gốc để sinh absolute URL/redirect. Những field như `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host` được dùng theo cấu hình, nhưng **client internet có thể tự giả mạo field cùng tên**.

Vì vậy:

- Chỉ tin proxy thuộc **trusted network/chain** và đã chuẩn hóa/ghi đè forwarded metadata.
- Không dựa trực tiếp vào forwarded host chưa kiểm soát để tạo redirect, email link hoặc quyền truy cập.
- Phân biệt **authority public** với **upstream Host** do gateway đặt.
- Log đủ request ID, route và target origin nhưng **không log secret/credentials thô**.

## 14. Header fields trong HTTP/2: những điểm khác HTTP/1.1

Ngoài pseudo-headers, HTTP/2 còn có quy tắc liên quan regular fields.

### 14.1. Tên field lowercase

```text
Mô tả thường thấy ở API:
  Content-Type: application/json
  Accept: application/json
  Authorization: Bearer <redacted>

HTTP/2 field names trên wire:
  content-type
  accept
  authorization
```

Tên field lowercase trên wire **không có nghĩa** giá trị cũng phải lowercase. HTTP library sẽ mã hóa/chuyển đổi; lập trình viên ứng dụng chỉ nên dùng API header chuẩn của thư viện.

### 14.2. Không dùng Connection, Keep-Alive, Upgrade như HTTP/1.1

```text
Không đưa các connection-specific fields HTTP/1.x vào h2:
  connection
  keep-alive
  proxy-connection
  transfer-encoding
  upgrade

Lưu ý ngoại lệ hẹp:
  te: trailers
```

`TE: trailers` có quy tắc cho phép tương ứng, **không cho phép transfer coding chunked** trong HTTP/2.

### 14.3. Cookie có quy tắc biểu diễn riêng

HTTP/2 có thể **tách một Cookie header thành nhiều cookie fields** khi mã hóa để hỗ trợ header compression; trước khi đưa về môi trường HTTP/1.1/ứng dụng cần khôi phục semantics `Cookie` tương ứng theo quy tắc.

Ví dụ minh họa:

```text
HTTP/2 fields có thể gồm:
  cookie = theme=dark
  cookie = locale=vi

Giá trị Cookie HTTP/1.1 tương đương về ý tưởng:
  Cookie: theme=dark; locale=vi
```

**Không tự nối tất cả header fields bằng dấu phẩy**: `Cookie` có quy tắc riêng, cũng như một số field khác. Hãy dùng HTTP stack phù hợp để tránh thay đổi ngữ nghĩa.

### 14.4. Trailer fields không chứa pseudo-header

Ứng dụng streaming có thể dùng trailers trong một số trường hợp. HTTP/2 biểu diễn chúng bằng HEADERS frame ở cuối stream theo quy tắc, nhưng **trailer section không được chứa pseudo-headers** như `:status` hay `:path`.

```text
Response ban đầu:
  HEADERS: :status=200, content-type=application/octet-stream
  DATA: chunks...

Trailers (nếu giao thức/ứng dụng dùng):
  HEADERS: checksum=... [END_STREAM]
  Không có :status trong trailers.
```

HTTP/2 trailer không tạo “response thứ hai”. Nó là một phần bổ sung cho message đang kết thúc.

## 15. Cache, ETag, Vary và conditional request vẫn dùng semantics cũ

Một API sản phẩm có thể trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Content-Type: application/json
ETag: "product42-v5"
Vary: Accept-Language

{"id":42}
```

Dù client ↔ CDN là HTTP/2, cache vẫn áp dụng **HTTP caching semantics**. Response HTTP/2 có `:status=200` và regular fields `cache-control`, `etag`, `vary` tương ứng.

### 15.1. Revalidation bằng If-None-Match

```text
Request HTTP/2 từ cache:
  :method       GET
  :scheme       https
  :authority    api.example.test
  :path         /v1/products/42
  if-none-match "product42-v5"

Response nếu biểu diễn chưa đổi:
  :status       304
  etag          "product42-v5"
  (không có response body)
```

Một CDN có bản lưu hợp lệ có thể nhận `304` từ origin rồi trả `200` kèm body đã lưu cho client không tự gửi conditional request. Status trên chặng CDN → origin có thể khác status browser thấy.

```mermaid
sequenceDiagram
    participant C as Browser HTTP/2
    participant E as CDN cache
    participant O as Origin

    C->>E: Stream 1 GET /v1/products/42
    Note over E: Có bản lưu stale + ETag
    E->>O: GET + If-None-Match
    O-->>E: 304 Not Modified (không body)
    E-->>C: Stream 1 :status=200 + DATA từ bản lưu
```

Không coi HPACK dynamic table là HTTP cache. **HPACK nén metadata**, CDN cache lưu representation theo `Cache-Control`/validator.

### 15.2. Vary và representation theo ngôn ngữ

Nếu client A gửi `accept-language=vi` và B gửi `en` trên hai streams cùng TCP connection, server có thể chọn **hai representation khác nhau**. HTTP cache phải phân biệt đúng các request fields ảnh hưởng variant, ví dụ `Vary: Accept-Language`.

Pseudo-header `:authority` xác định origin/tài nguyên ở mức URI, còn `accept-language` là regular field phục vụ **content negotiation**. Một connection không có một ngôn ngữ mặc định cho tất cả streams.

### 15.3. Cache và dữ liệu riêng tư

Dữ liệu đơn hàng cá nhân, `/v1/me` và session-specific response không nên được shared cache phát lại cho người khác. Cần chính sách `private`/`no-store`/authorization phù hợp. **HTTP/2 multiplexing không tự làm cache biết dữ liệu nào nhạy cảm**.

## 16. Redirect, content negotiation và status code

### 16.1. Redirect dùng :status, không phải frame type riêng

Ví dụ response:

```text
Stream 1:
  HEADERS:
    :status  = 308
    location = /v2/products/42
  END_STREAM
```

Client có thể tiếp tục:

```text
Stream 3 (request HTTP mới):
  :method    = GET
  :scheme    = https
  :authority = api.example.test
  :path      = /v2/products/42
```

Redirect **không biến stream 1 thành stream 3**; đây là request mới sau response `3xx`. Tùy đích và policy, request mới có thể dùng cùng HTTP/2 connection hoặc connection khác.

Nhắc lại quy tắc:

- `307`/`308`: client tự theo redirect phải giữ method/body.
- `303`: thường chuyển tới GET ngoại trừ HEAD.
- `301`/`302`: có lịch sử tương thích về POST ở một số client.
- Redirect sang hostname mới: phải kiểm tra **authorization/cookie scope**, TLS và nguy cơ chuyển secret sang đích không tin cậy.

### 16.2. Content negotiation

Một request:

```text
:method         GET
:scheme         https
:authority      api.example.test
:path           /v1/reports/7
accept          application/pdf
accept-language vi
accept-encoding gzip, br
```

Response có thể chọn PDF tiếng Việt:

```text
:status          200
content-type     application/pdf
content-language vi
vary             accept, accept-language
```

Ở đây:

- `:method`, `:scheme`, `:authority`, `:path` xác định **request target và thao tác**.
- `accept`, `accept-language` chọn **representation mong muốn**.
- `content-type`, `content-language` mô tả **representation thực tế**.
- `accept-encoding`/`content-encoding` liên quan content coding, **không liên quan HPACK**.
- Nếu client chỉ chấp nhận media type không được server cung cấp, `406 Not Acceptable` có thể phù hợp.
- Nếu client gửi request body với media type không hỗ trợ, `415 Unsupported Media Type` có thể phù hợp.

**Không tự tạo `:accept` hoặc `:content-type`**. Chúng là regular fields.

### 16.3. Các status vẫn giữ ý nghĩa

| Status | Tình huống ví dụ | Liên quan pseudo-header |
| --- | --- | --- |
| `200 OK` | GET thành công | Response `:status=200` |
| `201 Created` | Tạo đơn, có `Location` | Response `:status=201` |
| `204 No Content` | Thành công, không body | `:status=204` và stream kết thúc hợp lệ |
| `304 Not Modified` | Conditional GET xác thực cache | `:status=304`, không body |
| `400 Bad Request` | Request sai theo logic HTTP có thể trả 400 | `:status=400` nếu server thực sự gửi response |
| `401 Unauthorized` | Thiếu credential hợp lệ | `:status=401` và challenge phù hợp |
| `403 Forbidden` | Không đủ quyền | `:status=403` |
| `404 Not Found` | Không có route/resource | `:status=404` |
| `405 Method Not Allowed` | Method không được hỗ trợ ở resource | `:status=405`, field `allow` theo quy tắc |
| `421 Misdirected Request` | Endpoint không được cấu hình để phục vụ authority/scheme request này | `:status=421` |
| `429 Too Many Requests` | Vượt quota/rate limit | `:status=429` |
| `502 Bad Gateway` | Gateway gặp upstream response không hợp lệ | `:status=502` khi có HTTP response |
| `504 Gateway Timeout` | Gateway chờ upstream quá lâu | `:status=504` khi có HTTP response |

**Pseudo-header `:status` truyền status code, không tự quyết định status đó do gateway hay origin tạo**. Cần trace/log theo từng chặng.

## 17. Malformed request, protocol error và response error: phân biệt rõ

Không phải mọi HTTP/2 request lỗi đều tới controller rồi nhận `400` JSON.

### 17.1. Ví dụ request không hợp lệ ở tầng HTTP/2

Các ví dụ sai:

```text
(1) Thiếu pseudo-header bắt buộc cho GET:
  :method=GET, :authority=api.example.test, :path=/x
  (thiếu :scheme)

(2) Pseudo-header đặt sau regular field:
  accept=application/json
  :method=GET
  :scheme=https
  :authority=api.example.test
  :path=/x

(3) Trùng pseudo-header:
  :method=GET
  :method=POST
  :scheme=https
  :authority=api.example.test
  :path=/x

(4) Request có pseudo-header response:
  :method=GET
  :status=200
  ...

(5) Field name viết hoa:
  Accept=application/json

(6) CONNECT thường lại có :scheme và :path như GET:
  :method=CONNECT
  :authority=target.example.test:443
  :scheme=https
  :path=/
```

Các cấu trúc này có thể bị coi là **malformed** theo HTTP/2. Hệ thống cần kiểm tra cú pháp và field constraints ở tầng HTTP runtime/proxy.

### 17.2. HTTP/2 stream error không phải :status=400

Nếu request sai quy tắc framing/message, peer có thể phát hiện **stream error** và gửi `RST_STREAM` với error code phù hợp (ví dụ `PROTOCOL_ERROR`), thay vì trả một final HTTP response. Một số trường hợp lỗi nghiêm trọng còn có thể dẫn tới **connection error**.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant G as HTTP/2 Gateway

    C->>G: Stream 1 HEADERS malformed (ví dụ pseudo-header sai vị trí)
    G-->>C: Stream 1 RST_STREAM(PROTOCOL_ERROR) theo quy tắc
    Note over C: Có thể không có :status và không có JSON body
```

**Không khẳng định mọi malformed request luôn được trả `400`.** Hành vi cụ thể phụ thuộc lỗi và chuẩn giao thức; lỗi protocol và HTTP response status là hai kênh tín hiệu khác nhau.

### 17.3. Một HTTP response thật vẫn có thể là 400

Nếu message framing **hợp lệ** nhưng JSON body sai cú pháp, controller/framework có thể trả:

```text
Response trên stream 3:
  :status      400
  content-type application/problem+json
  DATA         {"title":"Invalid JSON"}
  END_STREAM
```

Đây là **HTTP response**. Ngược lại, một `RST_STREAM` do pseudo-header malformed **không tự có `:status=400`**.

### 17.4. Lỗi kết nối còn ở tầng thấp hơn

DNS failure, TCP connection refused, TLS certificate error hoặc TCP reset trước khi HTTP response tới client có thể khiến **không có status HTTP**. Không dùng “HTTP status 0” như mã chuẩn để thay lỗi truyền tải; giá trị 0 trong một SDK thường là quy ước nội bộ.

### 17.5. 421 Misdirected Request

HTTP/2 cho phép một số trường hợp **connection coalescing**. Nếu client gửi request cho `:authority=api.example.test` qua connection mà server thực sự không thể phục vụ authority đó (dù connection TLS có thể đã thiết lập cho hostname khác), `421 Misdirected Request` có thể giúp client nhận biết cần định tuyến lại đúng endpoint.

Đừng dùng `421` như cách bỏ qua kiểm tra authority. Nó là **một HTTP response status**, còn việc client có thể retry qua connection khác phải theo chính sách phù hợp, tránh tạo duplicate với các thao tác có side effect.

## 18. Bảo mật: authority, path và ranh giới tin cậy

Pseudo-headers là thông tin quan trọng cho routing, virtual hosting và security policy. Nếu hai lớp diễn giải khác nhau, có thể phát sinh lỗ hổng.

### 18.1. Mismatch authority/host

Ví dụ gateway nhận `:authority=public.example.test` nhưng origin phía sau thấy `Host: internal-admin.example.test`. Nếu gateway kiểm tra quyền dựa trên public authority còn origin route theo internal Host, request có thể được xử lý ở nơi không dự kiến.

Biện pháp:

- Chính sách **một target authority nhất quán** trên mỗi hop.
- Kiểm tra/normalize Host, pseudo-headers và route trước khi forward.
- Reject những request mơ hồ hoặc malformed, không tự “đoán field nào đúng”.
- Không cho client tự chọn arbitrary upstream host/port từ request.
- Cấu hình virtual hosts, mTLS/TLS và quyền truy cập nội bộ phù hợp.

### 18.2. Path normalization và URL encoding

Dùng `:path=/files/a%2Fb` khác với `:path=/files/a/b` trong những API có route/authorization phụ thuộc vào dấu phân tách. Các tầng proxy, WAF, routing framework cần có quy tắc thống nhất về percent-encoding, duplicate slash, dot segments và Unicode normalization.

Không sửa path bằng phép nối chuỗi không kiểm soát hoặc decode hai lần. Khi xây URL trong Java, dùng URI builder/encoding thích hợp; khi đánh giá security, xác minh **giá trị request target ở cả gateway lẫn origin**.

### 18.3. Không đưa secrets vào pseudo-headers hoặc URL

- Không nhét bearer token, password hoặc session ID vào `:path` query hay `:authority`.
- Không thêm custom pseudo-header kiểu `:jwt`.
- Dùng `authorization`/cookie theo hợp đồng API và vận chuyển qua TLS phù hợp.
- Không log nguyên token, cookie, payment data trong HTTP/2 frame dump.
- Với distributed tracing, request/trace ID là dữ liệu correlation, **không phải credential**.

### 18.4. Header compression không thay input validation

HPACK có thể nén field section, nhưng **các field sau giải mã vẫn cần được validate**. Giới hạn header sizes, số lượng fields và bộ nhớ cũng quan trọng, tránh request có rất nhiều metadata làm cạn tài nguyên.

Không đánh đồng “HPACK decoder chấp nhận bytes” với “request target hợp lệ và user có quyền”.

## 19. Thực hành Java 17: để HttpClient tạo pseudo-headers

`java.net.http.HttpClient` của JDK 17 hỗ trợ HTTP/1.1 và HTTP/2 theo cấu hình/capabilities. Ở code ứng dụng, bạn tạo **URI**, chọn **method** và regular headers; thư viện chịu trách nhiệm **HTTP/2 pseudo-headers**, HPACK, stream IDs và frames.

### 19.1. GET bằng HttpClient HTTP_2

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class Http2PseudoHeaderDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI uri = URI.create(
            "https://api.example.test:8443/v1/products/42?locale=vi");

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());

        System.out.println("Target URI: " + request.uri());
        System.out.println("Method: " + request.method());
        System.out.println("Negotiated version: " + response.version());
        System.out.println("Status code: " + response.statusCode());

        String type = response.headers()
            .firstValue("Content-Type")
            .orElse("")
            .toLowerCase(Locale.ROOT);

        if (response.statusCode() == 200 &&
                type.startsWith("application/json")) {
            // Demo nhận chuỗi; production cần JSON parser/validation.
            System.out.println(response.body());
        }
    }
}
```

**Diễn giải:**

1. `URI` cung cấp scheme, authority, path và query; thư viện dùng chúng để tạo request target phù hợp.
2. `.GET()` chọn method; trên HTTP/2 nó được biểu diễn bằng `:method=GET`.
3. `.header("Accept", ...)` là regular header; thư viện chuyển sang field name lowercase trên h2.
4. `Version.HTTP_2` biểu thị version mong muốn/ưu tiên theo JDK; **server có thể dùng HTTP/1.1 nếu giao thức thương lượng/config không hỗ trợ h2**.
5. `response.version()` cho biết version Java client quan sát được; nó **không chứng minh** proxy → origin cũng là HTTP/2.
6. `response.statusCode()` vẫn là HTTP status semantics; không cần tự lấy `:status` từ bytes.
7. Host `api.example.test` là địa chỉ minh họa, **không đảm bảo có server thực tế**; thay bằng endpoint cho phép thử.
8. JDK không tự parse JSON schema thành domain object trong `BodyHandlers.ofString()`.

### 19.2. Vì sao không tự gọi .header(":method", "POST")?

Đây **không** phải cách hợp lệ để chọn HTTP method:

```java
// Sai về ý tưởng: pseudo-header là chi tiết giao thức.
// Không cố đặt nó như một custom header thông thường.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/orders"))
    .header(":method", "POST");
```

Dùng API chuẩn:

```java
String json = "{\"productId\":42,\"quantity\":1}";

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/orders"))
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(json))
    .build();
```

HTTP library tự xử lý pseudo-headers dựa trên `.POST(...)`, URI và regular fields. Không dùng custom `:status` hay `:authority` để điều khiển route trái với API của HTTP stack.

### 19.3. Đọc URI trước khi gửi

Trong bài học, kiểm tra các thành phần của URL bằng Java:

```java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.test:8443/search?q=a%2Fb#top");

        System.out.println("scheme = " + uri.getScheme());
        System.out.println("rawAuthority = " + uri.getRawAuthority());
        System.out.println("rawPath = " + uri.getRawPath());
        System.out.println("rawQuery = " + uri.getRawQuery());
        System.out.println("rawFragment = " + uri.getRawFragment());

        // rawFragment chỉ thuộc URI phía client, không là phần
        // request target gửi qua HTTP/2.
    }
}
```

Phân biệt `getRawPath()` với `getPath()`: API decoded/escaped values có thể khác nhau. Khi kiểm tra cách `:path` được tạo, cần giữ ý nghĩa percent-encoding và **không tự thay chuỗi sau khi encode**.

### 19.4. Server Spring MVC không cần tự xử lý pseudo-header

Ở Spring Boot 3, Java 17, Spring Web, một controller vẫn thường được map bằng method/path:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {

    @GetMapping("/v1/products/{id}")
    Map<String, Object> getProduct(@PathVariable long id) {
        return Map.of(
            "id", id,
            "name", "Product " + id
        );
    }
}
```

**HTTP runtime** xử lý HEADERS frames, HPACK, pseudo-header validation và stream; **Spring MVC** map target/method tới controller; **application service** kiểm tra nghiệp vụ/quyền và tạo representation. Không có annotation `@PseudoHeader` trong ví dụ; controller không cần tự parse `:method` từ socket.

Việc bật HTTP/2 tại server/gateway là vấn đề cấu hình runtime/TLS/ALPN/hạ tầng, **không tự bật chỉ vì controller tồn tại**.

## 20. Thực hành bằng curl và công cụ quan sát

### 20.1. Xác minh build curl hỗ trợ HTTP/2

```bash
curl --version
```

Kiểm tra danh sách Features có `HTTP2` và thông tin TLS backend. Nếu binary không hỗ trợ, `--http2` có thể báo lỗi từ công cụ; **không kết luận server không hỗ trợ h2**.

### 20.2. So sánh HTTP/1.1 và HTTP/2 trên cùng URL

```bash
# Host ví dụ: thay bằng endpoint HTTPS thật, được phép kiểm thử.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42?locale=vi'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42?locale=vi'

# In kết quả theo chặng client quan sát, nếu curl hỗ trợ biến format.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 'https://api.example.test/v1/products/42?locale=vi'
```

Ở HTTPS, `--http2` thường làm curl cố thương lượng `h2` qua TLS ALPN, nhưng version thực tế có thể là HTTP/1.1 tùy peer, proxy/config. Dùng output `%{http_version}` hoặc verbose để **xác minh version thực tế**.

### 20.3. Quan sát pseudo-headers trong công cụ

Một số phiên bản `curl --verbose --http2` hoặc công cụ HTTP/2 chuyên dụng có thể hiển thị các pseudo-headers đã được giải mã:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products/42?locale=vi
accept: application/json
```

Đây là **dạng log để đọc**, không phải các dòng trên TCP được gửi nguyên xi. Không phải mọi bản curl đều in pseudo-headers theo cùng kiểu; có thể phải dùng trace/HTTP2 debug ở môi trường được phép.

**Không dùng `-H ':method: GET'` để “ép pseudo-header” tùy ý**. `curl` và HTTP library có cách riêng để lập request hợp lệ.

### 20.4. HTTP/2 cleartext trong lab

HTTP/2 có khả năng dùng cleartext `h2c` trong môi trường phù hợp. Curl có tùy chọn liên quan `--http2-prior-knowledge` tùy bản build. Chỉ sử dụng khi endpoint lab được cấu hình hỗ trợ; **không ép h2c vào mọi HTTP/1.1 origin** rồi coi lỗi giao thức là server hỏng.

### 20.5. Browser DevTools và nhiều chặng proxy

Trong Network tab, cột Protocol có thể hiện `h2`. Đây thường là chặng **browser ↔ CDN/edge**, không chứng minh **CDN ↔ gateway ↔ origin** đều dùng HTTP/2.

Nếu browser cache hoặc Service Worker đáp ứng một request, không suy rằng origin vừa nhận một stream. Muốn xem upstream, cần **gateway/origin logs hoặc tracing**.

### 20.6. Giữ an toàn dữ liệu khi debug

`curl --verbose`/trace có thể lộ Authorization, cookies, token hoặc PII nếu request thật có gửi. Không chia sẻ raw logs chứa secret; nên che body/header nhạy cảm, dùng request ID/trace ID đã chuẩn hóa và chỉ ghi thông tin cần chẩn đoán.

## 21. Checklist phân tích pseudo-header trong production

| Câu hỏi | Kiểm tra ở đâu? | Lưu ý |
| --- | --- | --- |
| Request có thực sự dùng h2 không? | Client negotiated version/ALPN, edge logs | Đừng suy từ `HTTP_2` cấu hình |
| Method là gì? | `:method` đã decode / app method | Không nhầm với custom header |
| Target scheme/authority/path là gì? | `:scheme`, `:authority`, `:path` | Kiểm tra port, query, percent-encoding |
| Có Host/authority mismatch không? | Gateway/parser logs, proxy config | Không chọn tùy tiện một field |
| Có pseudo-header sai vị trí/trùng không? | HTTP/2 decoder/runtime | Có thể stream error thay vì 400 |
| Có dùng CONNECT thường/extended đúng không? | `:method`/`:protocol`, SETTINGS | Không áp quy tắc GET cho CONNECT |
| Regular fields có lowercase đúng không? | Frame decode | Tránh malformed message |
| Có copy `Connection`/`Transfer-Encoding` sai không? | Version translation tại proxy | Hop-by-hop fields cần xử lý |
| Response có `:status` thật không? | Stream response HEADERS | Không suy từ RST_STREAM |
| Request có kết thúc đúng không? | END_STREAM, DATA/trailers | END_HEADERS không bằng END_STREAM |
| Proxy có rewrite/redirect không? | Gateway route rules và Location | Redirect tạo request mới |
| Có cache HIT không? | CDN cache log, Age, policy | Origin có thể không nhận request |
| Có content negotiation không? | Accept/Content-Type/Vary | Regular fields, không pseudo |
| Có lỗi transport/TLS không? | TCP/TLS/HTTP2 logs | Có thể chưa có HTTP status |
| POST đã commit chưa? | Business logs, idempotency store | Không retry vô điều kiện |
| Có lộ credentials trong log không? | Observability policy | Che sensitive fields |

### 21.1. Một tình huống debug tổng hợp

Client gọi:

```text
:method       GET
:scheme       https
:authority    api.example.test
:path         /v1/orders/123
authorization Bearer <redacted>
accept        application/json
```

Gateway forward tới upstream bằng HTTP/1.1:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.internal.example.test
Accept: application/json
Authorization: Bearer <redacted>

```

Khi thấy `Host` khác `:authority`, **đừng tự kết luận ngay là lỗi**: gateway có thể có rewrite/route hợp lệ từ public host sang internal service. Cần biết **quy tắc mapping và trust boundary**. Nhưng nếu sự khác biệt do client giả mạo, proxy forward nhầm hoặc hai parser bất đồng, đó là nguy cơ cần xử lý.

Để xác định status:

- Nếu gateway trả `401` ngay, origin có thể **không nhận** request.
- Nếu origin trả `404`, gateway có thể chuyển `404` về client trên stream tương ứng.
- Nếu gateway chờ origin quá hạn, nó có thể tạo `504` trên chặng HTTP/2 dù origin không hề tạo `504`.
- Nếu stream bị reset do malformed header, client có thể **không nhận `:status` nào cả**.

**Không quy mọi `4xx`/`5xx` về pseudo-header.** Chúng có thể đến từ application, gateway, cache hoặc dependency.

## 22. Các nhầm lẫn phổ biến

- **“HTTP/2 gửi nguyên `GET /path HTTP/2.0` trên TCP.”** Không. HTTP/2 dùng pseudo-headers và frames.
- **“Pseudo-header là regular header có dấu hai chấm để trang trí.”** Không. Nó có quy tắc protocol chặt chẽ.
- **“`:method` có thể do app đặt qua `.header(":method", ...)`.”** Không. Sử dụng HTTP client API để chọn method.
- **“`:scheme=https` chứng minh mọi upstream đều HTTPS.”** Không. Proxy có thể terminate TLS và dùng chặng khác.
- **“`:authority` là IP đang kết nối.”** Không. Nó là authority của target URI.
- **“`:authority` luôn giống TLS SNI.”** Không tuyệt đối; coalescing/proxy và target origins có thể khác theo điều kiện.
- **“`:path` phải là URL đầy đủ `https://...`.”** Không. Request thường dùng path+query.
- **“`:path` chứa fragment `#section`.”** Không. Fragment không được gửi trong HTTP request target.
- **“HTTP/2 cấm mọi regular field `host` trong mọi trường hợp.”** Không. Nó có thể xuất hiện, nhưng phải xử lý nhất quán với target authority.
- **“Pseudo-headers xuất hiện ở bất kỳ vị trí nào trong header section.”** Không. Chúng phải đứng trước regular fields.
- **“Có thể gửi hai `:method` để tạo hai requests.”** Không. Đó là message malformed.
- **“Trailers có thể gửi `:status` mới để sửa status.”** Không. Pseudo-header không được dùng trong trailers.
- **“CONNECT chuẩn cần đủ `:scheme` và `:path` như GET.”** Không. CONNECT thường có bộ pseudo-header đặc biệt.
- **“Extended CONNECT với `:protocol` hoạt động trên mọi server HTTP/2.”** Không. Cần quảng bá hỗ trợ theo SETTINGS và đúng semantics.
- **“`:protocol=websocket` giống `Upgrade: websocket` HTTP/1.1.”** Không thể copy nguyên quy trình Upgrade/Connection vào HTTP/2.
- **“`END_HEADERS` nghĩa là không còn body.”** Không. `END_STREAM` điều khiển kết thúc chiều stream.
- **“HPACK nén JSON.”** Không. HPACK nén header field section; `Content-Encoding` là cơ chế riêng.
- **“HTTP/2 có multiplexing nên mọi stream độc lập ở transport.”** Không. TCP packet loss vẫn có thể tạo transport HOL.
- **“`RST_STREAM` có nghĩa server trả HTTP 500.”** Không. Nó là tín hiệu lỗi/hủy stream, có thể không có HTTP response.
- **“`:status=200` chứng minh body đã truyền đủ.”** Không. Stream có thể bị reset giữa DATA.
- **“`421` luôn có nghĩa DNS sai.”** Không. Có thể là misdirected request/authority không được phục vụ trên connection tương ứng.
- **“CORS thay thế authorization của API.”** Không. Browser CORS policy không thay phân quyền tài nguyên.
- **“Cache biết đúng user chỉ vì `:authority` khác nhau.”** Không. Dữ liệu riêng tư cần cache policy và quyền phù hợp.
- **“Chỉ cần đổi HTTP/1.1 sang h2 là POST retry an toàn.”** Không. Idempotency phụ thuộc hợp đồng API.
- **“Client DevTools thấy h2 nghĩa là origin cũng thấy h2.”** Không. Version được chọn theo từng chặng.

## 23. Tình huống tự kiểm tra

**Tình huống A.** Client gọi `https://api.example.test:8443/v1/products/42?locale=vi#top` bằng GET qua HTTP/2. Hãy liệt kê `:method`, `:scheme`, `:authority`, `:path`. Fragment có được gửi không?

**Tình huống B.** Một HTTP/2 field section ghi `accept=application/json` trước `:method=GET`. Điều gì sai?

**Tình huống C.** Request chứa `:method=GET` và `:method=POST` trong cùng header block. Có phải client gửi hai requests trên một stream không?

**Tình huống D.** Response có `:status=201` và `location=/v1/orders/123`. Trong HTTP/1.1 tương đương phần nào?

**Tình huống E.** Vì sao ứng dụng Java nên gọi `.POST(BodyPublishers.ofString(...))` thay vì `.header(":method", "POST")`?

**Tình huống F.** HTTP/2 GET có HEADERS với `END_HEADERS` nhưng không có `END_STREAM`. Có thể kết luận request đã gửi đủ body/đã kết thúc chiều request chưa?

**Tình huống G.** Một request `OPTIONS *` gửi qua HTTP/2. `:path` có thể là giá trị nào, và vì sao nó không phải GET path thông thường?

**Tình huống H.** Một client tạo CONNECT thường tới `target.example.test:443`. Cần những pseudo-header nào, và có nên thêm `:scheme`/`:path` không?

**Tình huống I.** Một client muốn tạo WebSocket qua extended CONNECT. `:protocol` có thể là gì? Cần điều kiện giao thức nào trước khi dùng?

**Tình huống J.** Gateway nhận `:authority=api.example.test` nhưng regular `host=admin.internal.example.test`. Vì sao đây là nguy cơ nếu hai tầng route theo hai giá trị khác nhau?

**Tình huống K.** Browser dùng h2 tới CDN, CDN dùng HTTP/1.1 tới origin. `:authority` và `:path` sẽ chuyển thành những thông tin tương đương nào ở request upstream?

**Tình huống L.** HTTP/2 request có field `Content-Type` viết hoa trong decoded field list. Theo quy tắc HTTP/2 trên wire, điều gì cần kiểm tra?

**Tình huống M.** Origin trả `304 Not Modified`. Trong HTTP/2, status được biểu diễn thế nào, và có body JSON không?

**Tình huống N.** Gateway trả `421 Misdirected Request` cho một stream dù TLS handshake đã thành công. Vì sao TLS thành công vẫn chưa đảm bảo HTTP authority được phục vụ?

**Tình huống O.** Một request chứa pseudo-header `:status=200` dù là request của client. Đó là HTTP 200 hay cấu trúc sai?

**Tình huống P.** Stream bị `RST_STREAM(PROTOCOL_ERROR)` do pseudo-header sai thứ tự. Client có nhất thiết nhận `:status=400` không?

**Tình huống Q.** Client nhận `:status=200` và một phần DATA rồi bị reset trước `END_STREAM`. Có thể coi response hoàn chỉnh không?

**Tình huống R.** Một proxy copy `Connection: keep-alive` và `Transfer-Encoding: chunked` từ HTTP/1.1 upstream vào HTTP/2 HEADERS. Vì sao sai?

**Tình huống S.** Hai GET có `accept-language=vi` và `en` trên hai streams cùng HTTP/2 connection. Server có thể trả hai ngôn ngữ khác nhau không? Shared cache cần field gì?

**Tình huống T.** Một HTTP/2 server muốn gửi thêm checksum trong trailer cuối response. Trailer có được chứa `:status` mới không?

**Tình huống U.** Java `response.version()` trả HTTP_2. Có kết luận origin Java sau gateway cũng đang chạy HTTP/2 không?

**Tình huống V.** API POST tạo đơn thành công ở origin nhưng HTTP/2 stream bị reset trước khi response về client. Có được retry POST mà không cần kiểm tra gì không?

### Gợi ý đáp án

1. **A:** `:method=GET`, `:scheme=https`, `:authority=api.example.test:8443`, `:path=/v1/products/42?locale=vi`. Fragment `#top` không gửi.
2. **B:** Pseudo-headers phải đứng trước regular header fields trong cùng field section; message có cấu trúc malformed.
3. **C:** Không. Trùng pseudo-header trong một header block là malformed, không phải cách gửi hai requests.
4. **D:** Tương đương status line `HTTP/1.1 201 Created` và regular `Location: /v1/orders/123`.
5. **E:** HTTP stack phải xây pseudo-headers/framing đúng; app dùng API chọn method/URI/body, không chèn custom pseudo-header.
6. **F:** Không. `END_HEADERS` chỉ kết thúc header block; `END_STREAM` kết thúc chiều stream theo framing phù hợp.
7. **G:** `:path=*` trong trường hợp `OPTIONS` áp cho toàn server; đây là ngoại lệ được định nghĩa.
8. **H:** CONNECT thường dùng `:method=CONNECT` và `:authority=target.example.test:443`; không gửi `:scheme`/`:path` như GET.
9. **I:** Có thể `:protocol=websocket`, nhưng phải có hỗ trợ extended CONNECT được peer quảng bá qua `SETTINGS_ENABLE_CONNECT_PROTOCOL` và tuân thủ quy tắc.
10. **J:** Gateway và origin có thể hiểu target khác nhau, gây sai route/bypass policy. Cần validate/mapping authority nhất quán.
11. **K:** `:method` thành request method, `:path` thành request target/path-query, `:authority` thành Host upstream thích hợp theo route/policy.
12. **L:** HTTP/2 field names trên wire phải lowercase; tool log có thể hiển thị kiểu thân thiện nhưng decoder/parser phải đảm bảo tính hợp lệ của field thực.
13. **M:** Response HEADERS có `:status=304`; `304` không có body, cache có thể dùng representation đã lưu.
14. **N:** TLS xác thực endpoint chặng bảo mật; server chưa chắc được cấu hình phục vụ HTTP target authority/scheme trên connection ấy.
15. **O:** Sai cấu trúc request. `:status` thuộc response, không phải request từ client.
16. **P:** Không. Peer có thể báo stream error/RST_STREAM mà không gửi HTTP response status nào.
17. **Q:** Không. Có status không đảm bảo body/stream hoàn chỉnh; phải xử lý reset/truncated transfer.
18. **R:** Đây là connection-specific/HTTP/1.1 transfer framing, không hợp lệ để chuyển nguyên sang HTTP/2.
19. **S:** Có. Mỗi stream có header field riêng; shared cache cần `Vary: Accept-Language` khi ngôn ngữ ảnh hưởng representation.
20. **T:** Không. Pseudo-header không được dùng trong trailer section.
21. **U:** Không. Version chỉ phản ánh chặng Java client quan sát; proxy có thể chuyển sang HTTP/1.1.
22. **V:** Không. POST không idempotent mặc định; phải kiểm tra idempotency key/transaction/đối soát theo hợp đồng API.

---

**Ghi nhớ:** **Pseudo-header fields của HTTP/2** mang thông tin từng nằm trong **request line/status line của HTTP/1.1**: `:method` xác định thao tác, `:scheme`/`:authority`/`:path` xác định target URI của request thông thường, và `:status` mang response status. Chúng được **HPACK mã hóa trong HEADERS/CONTINUATION frames**, phải tuân thủ vị trí, tên chữ thường, tính hợp lệ và ngữ cảnh; chúng **không phải custom headers**. `CONNECT` thông thường có bộ pseudo-header đặc biệt, còn **extended CONNECT** có `:protocol` khi được peer hỗ trợ. Khi qua proxy, phải map đúng authority/path/method/status và xử lý hop-by-hop fields; khi chẩn đoán lỗi, phân biệt **HTTP status, HTTP/2 protocol/stream error, lỗi transport và kết quả nghiệp vụ**. HTTP/2 đổi **cơ chế truyền**, không đổi ngữ nghĩa URL, cache, redirect, content negotiation hoặc yêu cầu idempotency của API.
