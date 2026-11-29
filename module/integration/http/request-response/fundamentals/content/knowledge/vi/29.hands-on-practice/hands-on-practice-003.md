# Đọc một cặp HTTP/1.1 thô và đối chiếu từng trường với dữ liệu

Khi lập trình Java hoặc mở DevTools, chúng ta thường chỉ thấy kết quả đã được thư viện xử lý: `statusCode() = 200`, một vài headers và một chuỗi JSON. Nhưng trên kết nối HTTP/1.1, **client gửi một thông điệp request và server trả một thông điệp response**, mỗi thông điệp có **start-line, header section, dòng trống và content (nếu có)**. Việc đọc chính xác ranh giới giữa các phần giúp giải thích tại sao có response `200` kèm JSON, `304` không có body, hoặc lỗi truyền tải dù server chưa gửi status nào.

Bài thực hành tổng hợp này hướng dẫn **đọc một cặp HTTP/1.1 ở dạng thô** và đối chiếu từng trường với đúng thông tin ứng dụng: URL, method, request target, `Host`, `Accept`, `Content-Type`, `Content-Length`, `ETag`, `Cache-Control`, `Connection` và dữ liệu body. Tiếp theo, bạn sẽ kiểm chứng bằng `curl` hoặc một chương trình Java Socket chạy trên localhost, đọc các trường hợp UTF-8, `Transfer-Encoding: chunked`, conditional request, redirect và lỗi thông điệp.

**Phạm vi:** Chúng ta tập trung vào **HTTP/1.1**. HTTP/2 và HTTP/3 giữ nguyên phần lớn ngữ nghĩa HTTP nhưng dùng frames, pseudo-headers và streams thay vì truyền nguyên các start-line như ví dụ này. Không coi trace được DevTools hiển thị ở h2/h3 là chuỗi byte HTTP/1.1.

## 1. Mục tiêu và sản phẩm thực hành

Sau khi hoàn thành, bạn có thể:

1. Tách chính xác **request-line**, **status-line**, các **header fields**, **header terminator** và **message content** trong một cặp HTTP/1.1.
2. Đối chiếu method/path/query/`Host` với URL; không nhầm query với JSON body hay fragment với request target.
3. Giải thích giá trị của từng field: `Accept`, `Content-Type`, `Content-Length`, `ETag`, `Cache-Control`, `Connection`.
4. **Đếm byte** của body, nhận biết `CRLF` và phân biệt `Content-Length` với độ dài ký tự.
5. Phân biệt framing bằng `Content-Length`, `chunked` và đóng kết nối; biết khi nào không có response content.
6. Chẩn đoán status `200`, `201`, `204`, `301/302`, `304`, `404`, `412` và tình huống **không nhận được HTTP response**.
7. Nộp bảng giải mã trace, một sơ đồ tuần tự, câu trả lời bài tập và một bản ghi kiểm chứng từ localhost.

**Sản phẩm tối thiểu:** Một bảng gồm **từng dòng header với ý nghĩa**, số byte thực của request/response content, một sơ đồ request–response, ít nhất một trace quan sát được và phần tự chấm theo rubric cuối bài.

## 2. Cặp thông điệp mẫu: GET một cuốn sách

Giả sử Java client gọi:

```text
http://127.0.0.1:8087/api/books/42?lang=vi
```

với method `GET` và mong muốn nhận JSON. Một cặp HTTP/1.1 **minh họa**:

**Request do client gửi:**

```http
GET /api/books/42?lang=vi HTTP/1.1
Host: 127.0.0.1:8087
Accept: application/json
Connection: close

```

**Response do server gửi:**

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24
ETag: "book-42-v1"
Cache-Control: private, max-age=60
Connection: close

{"id":42,"title":"HTTP"}
```

**Điều cần nhìn đầu tiên:**

- Request có **method** `GET`, **request target** `/api/books/42?lang=vi` và **protocol version** `HTTP/1.1`.
- `Host` cho biết authority của URL được yêu cầu, gồm địa chỉ loopback và port `8087`.
- `Accept` cho biết client thích response thuộc media type `application/json`.
- Response có status **`200 OK`**; phần JSON nằm **sau dòng trống** phân cách headers và content.
- `Content-Length: 24` mô tả **24 byte của response content**; đó không phải tổng số byte của cả HTTP response.
- `ETag` là validator của selected representation, còn `Cache-Control` là các chỉ dẫn về cách cache được lưu và tái sử dụng response.
- `Connection: close` thông báo kết nối này sẽ không được giữ để tái sử dụng sau exchange.

**Lưu ý cách trình bày:** Các khối `http` ở đây hiển thị xuống dòng cho dễ đọc. Trên HTTP/1.1 wire, dấu kết thúc dòng header/start-line là **hai byte `CRLF`**; body không tự động có newline cuối. Trong bài, các thông điệp mẫu là dữ liệu để phân tích; khi chạy server thật, thứ tự/viết hoa field hay các fields tự động thêm có thể khác.

## 3. Nhận diện ranh giới message: start-line, header, CRLF, body

HTTP/1.1 dùng định dạng tổng quát:

```text
start-line CRLF
field-name: field-value CRLF
field-name: field-value CRLF
...
CRLF
[message content, nếu có]
```

Đối với request, start-line là **request-line**; đối với response là **status-line**. Phần trống sau các fields được kết thúc bằng **CRLFCRLF**.

### 3.1. Viết rõ ký hiệu CRLF

Ví dụ request ở phần 2 khi biểu diễn dấu kết thúc dòng bằng **ký hiệu** `\r\n`:

```text
GET /api/books/42?lang=vi HTTP/1.1\r\n
Host: 127.0.0.1:8087\r\n
Accept: application/json\r\n
Connection: close\r\n
\r\n
```

Response:

```text
HTTP/1.1 200 OK\r\n
Content-Type: application/json; charset=utf-8\r\n
Content-Length: 24\r\n
ETag: "book-42-v1"\r\n
Cache-Control: private, max-age=60\r\n
Connection: close\r\n
\r\n
{"id":42,"title":"HTTP"}
```

Mỗi chuỗi `\r\n` được vẽ bằng bốn ký tự cho **người đọc** nhưng tương ứng **hai byte `0D 0A`** trên wire. Dấu ngăn cách `\r\n\r\n` tương ứng bốn byte `0D 0A 0D 0A`, không thuộc JSON body.

### 3.2. Ranh giới không phụ thuộc việc nhìn thấy dấu xuống dòng trong body

Body là **byte sequence**, có thể chứa ký tự xuống dòng, ảnh, gzip hoặc dữ liệu nhị phân. Parser không được “đọc tới dòng trống tiếp theo” để kết thúc body. Với `Content-Length: 24` trong ví dụ, sau header terminator phải đọc **đúng 24 byte content**.

| Phần thông điệp | Được tính vào `Content-Length` của ví dụ không? |
| --- | --- |
| `HTTP/1.1 200 OK` | **Không** |
| `Content-Type` | **Không** |
| `ETag` và `Cache-Control` | **Không** |
| Dòng trống `CRLF` kết thúc header | **Không** |
| `{"id":42,"title":"HTTP"}` | **Có — 24 byte** |

Nếu server ghi `Content-Length: 24` nhưng chỉ gửi 20 byte trước khi đóng kết nối, đó là **response thiếu content/framing error**. Client không nên coi 20 byte đã nhận như một JSON hoàn chỉnh mà không xử lý lỗi.

## 4. Giải mã request-line từ URL và method

```http
GET /api/books/42?lang=vi HTTP/1.1
```

Request-line gồm ba thành phần tách bằng khoảng trắng thích hợp:

| Thành phần | Giá trị | Nguồn dữ liệu |
| --- | --- | --- |
| **method** | `GET` | Hành động do client chọn, không nằm trong URL |
| **request-target** | `/api/books/42?lang=vi` | Path và query của target URI ở **origin-form** |
| **HTTP-version** | `HTTP/1.1` | Phiên bản cách truyền thông điệp trên kết nối này |

Với URL `http://127.0.0.1:8087/api/books/42?lang=vi#details`, fragment `#details` **không được gửi** trong request-target. Trong origin-form:

- `/api/books/42` là **path**;
- `lang=vi` là **query**, không phải JSON content;
- `http` không nằm trong request-line này;
- `127.0.0.1:8087` xuất hiện trong `Host`.

HTTP/1.1 còn có **absolute-form**, **authority-form** (`CONNECT`) và **asterisk-form** (`OPTIONS *`). Chúng được dùng trong ngữ cảnh khác; **không kết luận tất cả request-line HTTP/1.1 chỉ có path/query**. Phần 17 sẽ quay lại các ngoại lệ này.

### 4.1. Vì sao không có JSON request body?

Request `GET` cụ thể ở phần 2 kết thúc ngay sau dòng trống header. Nó **không mang request content**. JSON `{"id":42,"title":"HTTP"}` nằm **trong response**, không phải request.

Method `GET` có ngữ nghĩa lấy một representation. Dù HTTP framing về mặt kỹ thuật có thể biểu diễn content trong một request, content của `GET` không có ngữ nghĩa chung được định nghĩa và có thể gây vấn đề tương thích; không gửi GET body rồi trông chờ server xử lý như `POST`.

## 5. Giải mã từng request header field

**Request header section:**

```http
Host: 127.0.0.1:8087
Accept: application/json
Connection: close
```

| Field | Giá trị | Ý nghĩa | Không có nghĩa là |
| --- | --- | --- | --- |
| `Host` | `127.0.0.1:8087` | Authority của tài nguyên đích; bắt buộc trong HTTP/1.1 request | Path, JSON body, hoặc hostname đã được DNS phân giải |
| `Accept` | `application/json` | Client cho biết media types chấp nhận/ưu tiên cho response | Server bắt buộc luôn trả JSON bất kể khả năng cung cấp |
| `Connection` | `close` | Chỉ dẫn quản lý kết nối ở **hop hiện tại** | Một header end-to-end hay HTTP status code |

### 5.1. Host giúp chọn đúng virtual host

Hai request có cùng `GET /api/books/42` nhưng khác `Host` có thể được định tuyến đến những ứng dụng khác nhau. Trong HTTP/1.1 client **phải gửi `Host`**, kể cả khi request target đã ở dạng absolute-form theo các quy tắc phù hợp.

Port `8087` là cổng được dùng trong lab. Với HTTPS, việc xác định certificate/authority còn liên quan TLS, nhưng **TLS handshake không phải một HTTP request**.

### 5.2. Accept khác Content-Type

- `Accept` trong **request**: dạng representation mà client mong muốn nhận.
- `Content-Type` trong **response**: media type của response representation thực tế được cung cấp.
- `Content-Type` trong **request có body**: media type của chính request content.

Không dùng `Accept: application/json` để suy rằng GET request đã gửi body JSON. Nếu server không đáp ứng được negotiation, kết quả tùy HTTP semantics và cách server chọn, có thể có `406 Not Acceptable` khi chủ động từ chối.

### 5.3. Connection: close và các request kế tiếp

HTTP/1.1 hỗ trợ kết nối persistent theo mặc định, nếu không có chỉ dẫn hoặc sự kiện ngăn tái sử dụng. Trong lab, `Connection: close` làm ranh giới dễ quan sát: sau response, server đóng kết nối. **Đóng kết nối không tự định nghĩa độ dài 24 byte** khi response đã có `Content-Length: 24`; độ dài đó được biết từ framing.

## 6. Giải mã status-line của response

```http
HTTP/1.1 200 OK
```

| Phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| HTTP-version | `HTTP/1.1` | Phiên bản thông điệp response |
| Status code | `200` | Request được xử lý thành công theo ngữ nghĩa HTTP |
| Reason phrase | `OK` | Phần văn bản mô tả, **không phải khóa để logic ứng dụng quyết định** |

Status thuộc các nhóm:

| Nhóm | Ví dụ | Cách đọc nhanh |
| --- | --- | --- |
| **1xx** | `100 Continue` | Thông tin tạm thời; có thể có response cuối tiếp theo |
| **2xx** | `200 OK`, `201 Created`, `204 No Content` | Thành công, nhưng không phải status nào cũng có body |
| **3xx** | `301 Moved Permanently`, `302 Found`, `304 Not Modified` | Redirect hoặc cache validation theo status cụ thể |
| **4xx** | `400 Bad Request`, `404 Not Found`, `412 Precondition Failed` | Vấn đề phía request/điều kiện trong ngữ cảnh phù hợp |
| **5xx** | `500 Internal Server Error`, `503 Service Unavailable` | Server chưa hoàn thành request như mong đợi |

**Không chỉ nhìn số 200 rồi bỏ qua headers/body.** Cần xác định response có content hay không, loại dữ liệu gì và có chính sách cache/validator nào.

## 7. Giải mã từng response header field

**Response header section của ví dụ:**

```http
Content-Type: application/json; charset=utf-8
Content-Length: 24
ETag: "book-42-v1"
Cache-Control: private, max-age=60
Connection: close
```

| Field | Giá trị | Tác dụng khi đọc response | Điều dễ nhầm |
| --- | --- | --- | --- |
| `Content-Type` | `application/json; charset=utf-8` | Chỉ định media type JSON và mã hóa ký tự cho cách diễn giải | Không quyết định ranh giới message |
| `Content-Length` | `24` | Độ dài response content theo **octets/bytes** | Không cộng header bytes, không là số ký tự Unicode |
| `ETag` | `"book-42-v1"` | Validator của selected representation | Không phải password, không tự tăng được từ v1 sang v2 |
| `Cache-Control` | `private, max-age=60` | Chính sách cache: phạm vi riêng và lifetime tối đa được chỉ định | Không chứng minh response sẽ được cache trong mọi trường hợp |
| `Connection` | `close` | Báo kết nối sẽ đóng sau khi trao đổi xong | Không thay semantics của status `200` |

### 7.1. Content-Type không làm JSON trở thành “header”

JSON vẫn là **body bytes**. `Content-Type` giúp client chọn parser phù hợp. Nếu response có `Content-Type: text/html` nhưng body là JSON, đó là dấu hiệu không nhất quán cần điều tra; không tự thay field và coi trace đã chính xác.

### 7.2. ETag và cache: thêm metadata, không thay body

Trong ví dụ, `ETag: "book-42-v1"` có thể được lưu cùng representation. Lần request sau, client/cache có thể dùng `If-None-Match: "book-42-v1"`; nếu điều kiện tái xác thực khớp, server có thể trả `304 Not Modified` mà **không gửi lại JSON**.

`Cache-Control: private, max-age=60` cho phép cách dùng phù hợp bởi **private cache** và chỉ định freshness lifetime 60 giây theo quy tắc HTTP caching. Freshness thực tế còn phụ thuộc metadata như `Date`, `Age`, thời gian lưu và các quy tắc của RFC 9111. Đừng khẳng định “cache chắc chắn fresh đúng 60 giây kể từ lúc người dùng mở tab” khi chưa tính age.

### 7.3. Những response fields khác thường gặp

| Field | Ví dụ | Điều cần ghi vào bảng trace |
| --- | --- | --- |
| `Date` | `Sun, 29 Nov 2026 10:00:00 GMT` | Thời điểm phát sinh message theo semantics; **không phải** `Last-Modified` |
| `Last-Modified` | `Sun, 29 Nov 2026 09:30:00 GMT` | Mốc origin tin rằng representation được sửa lần cuối |
| `Location` | `/api/books/43` | Tài nguyên được tạo hoặc đích redirect, tùy status |
| `Vary` | `Accept-Language` | Request fields ảnh hưởng việc chọn stored response trong cache |
| `Content-Encoding` | `gzip` | Representation data được mã hóa; cần xét encoded bytes và giải mã |
| `Transfer-Encoding` | `chunked` | **Framing HTTP/1.1** khi dùng chunked, không phải media type |
| `Retry-After` | `5` | Hướng dẫn thời gian chờ có thể liên quan response như `503` |
| `Set-Cookie` | [giá trị được che] | Metadata nhạy cảm; **không công khai giá trị thật** |

Không phải response nào cũng chứa mọi field; **thiếu một field** không tự động làm thông điệp sai. Khi phân tích hãy ghi “không có” thay vì tự bịa giá trị.

## 8. Đọc JSON body và đối chiếu chính xác 24 byte

Body trong ví dụ:

```json
{"id":42,"title":"HTTP"}
```

Đây là chuỗi ASCII, vì vậy **số byte UTF-8 = số ký tự ASCII = 24**.

| Mảnh dữ liệu | Ý nghĩa ứng dụng |
| --- | --- |
| `{` và `}` | Cấu trúc JSON object |
| `"id"` | Tên thuộc tính |
| `42` | Giá trị số của thuộc tính `id` |
| `"title"` | Tên thuộc tính |
| `"HTTP"` | Giá trị string của thuộc tính `title` |

Nội dung trên là **representation data do server cung cấp**, không phải một thuộc tính tự được HTTP chuẩn hóa. HTTP không biết `id` nghĩa là khóa cơ sở dữ liệu hay `title` nghĩa là tên sách; đó là **hợp đồng của ứng dụng**.

### 8.1. UTF-8: đếm byte chứ không đếm ký tự

So sánh:

```json
{"title":"Cà phê"}
```

Chuỗi này có **18 ký tự Java UTF-16 code units** nhưng có **20 byte UTF-8**, do các ký tự `à` và `ê` mã hóa thành nhiều byte. Nếu gửi làm request body:

```http
POST /api/books HTTP/1.1
Host: 127.0.0.1:8087
Content-Type: application/json; charset=utf-8
Content-Length: 20

{"title":"Cà phê"}
```

**`Content-Length: 20`** mới đúng với bytes của JSON minh họa (không có newline cuối). Nếu client gửi `Content-Length: 18` nhưng thực tế truyền 20 byte, sẽ gây lỗi framing hoặc ảnh hưởng request kế tiếp trên kết nối.

Trong Java, nên tính:

```java
import java.nio.charset.StandardCharsets;

String json = "{\"title\":\"Cà phê\"}";
byte[] utf8 = json.getBytes(StandardCharsets.UTF_8);
System.out.println(json.length());   // 18
System.out.println(utf8.length);      // 20
```

**Chú ý:** Với API `HttpClient`, thư viện có thể tự quản lý framing. Không tự thêm `Content-Length` sai cho request đã được library mã hóa body. Mục tiêu bài tập là **hiểu số byte**, không bắt buộc viết header này thủ công ở mọi client.

## 9. Sơ đồ một cặp request–response

```mermaid
sequenceDiagram
    autonumber
    participant C as Client (browser/Java)
    participant S as HTTP/1.1 server
    Note over C,S: Đã có kết nối TCP tới 127.0.0.1:8087
    C->>S: GET /api/books/42?lang=vi HTTP/1.1
    Note right of C: Host, Accept, Connection: close
    S-->>C: HTTP/1.1 200 OK
    Note over S,C: Content-Type JSON; Content-Length 24; ETag
    S-->>C: Body: {"id":42,"title":"HTTP"} (24 byte)
    Note over C,S: Kết nối đóng sau khi hoàn tất response
```

**Cách đọc sơ đồ:** Trong wire format, response status, headers và body là **các phần của cùng một HTTP response**, dù sơ đồ chia thành nhiều dòng ghi chú để dễ phân tích. Không diễn giải hai mũi tên server → client thành hai HTTP responses độc lập.

### 9.1. Nếu dùng HTTPS ngoài Internet

Một request HTTPS trên HTTP/1.1 cần kết nối TCP và TLS phù hợp trước khi truyền dữ liệu HTTP đã mã hóa; có thể phải phân giải DNS nếu dùng hostname. **DNS/TCP/TLS không phải HTTP request**. Kết nối có thể được tái sử dụng; không tự vẽ handshake mới cho mọi lần `GET`.

Trong lab dùng `http://127.0.0.1` nên **không có TLS** và URL đã chứa địa chỉ IP loopback. Không đi tìm TLS certificate hoặc DNS query trong trace local này.

## 10. Thực hành A — đọc trace bằng curl

Bạn có thể dùng một endpoint thử nghiệm được cấp quyền, hoặc máy chủ localhost do bài này tạo ở phần 12.

### 10.1. Gọi GET và xem headers/body

```bash
curl --http1.1 --include --verbose \
  -H 'Accept: application/json' \
  -H 'Connection: close' \
  'http://127.0.0.1:8087/api/books/42?lang=vi'
```

Một số bản `curl` dùng `-i` tương đương `--include`, và `-v` tương đương `--verbose`.

**Cần ghi lại:**

- Dòng bắt đầu bằng dấu `>` trong verbose output phản ánh hướng **client → server**; dấu `<` phản ánh **server → client**.
- Các ký hiệu `>`/`<` là **ký hiệu của công cụ trace**, không phải byte nằm trong HTTP message.
- Ghi request line, `Host`, `Accept`, các fields mà curl tự thêm, status line, response fields và body.
- Nếu được, xác minh JSON body có 24 byte.

**Đừng gọi verbose output là “từng byte thô” một cách tuyệt đối.** Curl thường định dạng lại để con người đọc, có thể cho biết thời gian, connection events, TLS và details không thuộc request/response bytes. Nếu cần xem delimiters rõ hơn, dùng `--trace-ascii` hoặc một công cụ bắt packet trong môi trường được phép, nhưng luôn lưu ý TLS mã hóa nội dung trên wire.

### 10.2. Xem trace chi tiết bằng curl

```bash
curl --http1.1 --trace-ascii - \
  -H 'Accept: application/json' \
  -H 'Connection: close' \
  'http://127.0.0.1:8087/api/books/42?lang=vi'
```

Tùy phiên bản, `--trace-ascii -` ghi thông tin trace ra stdout. Không công khai trace nếu có `Authorization`, cookie hay thông tin cá nhân. Nếu dùng PowerShell, gọi `curl.exe` để tránh nhầm với alias `Invoke-WebRequest`.

### 10.3. Đọc từng trường từ trace

| Câu hỏi | Vị trí cần tìm |
| --- | --- |
| Client dùng method nào? | Request-line |
| Đã gửi URL nào tới server? | Request-target + `Host` (và scheme/kết nối) |
| Server trả status gì? | Status-line |
| Dữ liệu được gắn media type gì? | Response `Content-Type` |
| Body dài bao nhiêu byte? | Response `Content-Length` và bytes nhận được |
| Server có validator không? | `ETag` hoặc `Last-Modified` |
| Có chỉ dẫn cache không? | `Cache-Control`, có thể `Vary` |
| Kết nối có tái sử dụng không? | `Connection` và thông tin connection trong trace |

## 11. Thực hành B — quan sát trong trình duyệt DevTools

Nếu dùng trình duyệt:

1. Mở **Developer Tools → Network** trước khi điều hướng.
2. Tải `http://127.0.0.1:8087/api/books/42?lang=vi` khi server lab đang chạy.
3. Chọn **đúng request mục tiêu**; trình duyệt có thể tự phát sinh request cho favicon hoặc tài nguyên khác.
4. Xem **General**, **Request Headers**, **Response Headers**, **Response/Preview** và **Timing**.
5. Ghi method, URL, status, request fields, response fields, body và version/protocol **nếu công cụ hiển thị**.

| DevTools thường hiển thị | HTTP/1.1 tương ứng | Lưu ý |
| --- | --- | --- |
| Request URL | Target URI ở cấp ứng dụng | UI có thể giữ fragment để hiển thị dù fragment không nằm trong request |
| Request Method | Request-line method | Không phải field `Method: GET` |
| Status Code | Response status-line | Reason phrase không bắt buộc làm khóa logic |
| Request Headers | Field section của request | Tool có thể che/gộp/sắp xếp lại |
| Response Headers | Field section của response | Thứ tự hiển thị không nhất thiết trùng wire |
| Response | Decoded body sau khi client xử lý | Độ dài hiển thị có thể khác encoded bytes |
| Protocol | HTTP/1.1/h2/h3 nếu có | Không suy raw HTTP/1.1 từ UI h2/h3 |

Nếu trình duyệt dùng cache và không gửi request mạng mới, một dòng “from disk cache” hoặc tương tự **không chứng minh origin vừa trả 200**. Hãy phân biệt response đã lưu và response trên mạng. Server lab ở phần sau cố ý đơn giản để bạn có thể quan sát một lần truyền thật.

## 12. Lab Java độc lập: gửi và nhận đúng bytes HTTP/1.1

Mục tiêu của lab là **nhìn thấy CRLF và bytes thực**. Dùng hai chương trình Java 11+ chạy trên loopback: một server Socket trả đúng response ví dụ; một client Socket gửi đúng request và phân tách header/body. Không cần Spring, Maven hay dịch vụ Internet.

### 12.1. Máy chủ RawHttpServer.java

Tạo file `RawHttpServer.java` trong thư mục học tập **của bạn**:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class RawHttpServer {
    private static final int PORT = 8087;
    private static final String BODY =
            "{\"id\":42,\"title\":\"HTTP\"}";

    // Đọc đến CRLF CRLF, chỉ minh họa một request GET không body.
    static byte[] readHeaderSection(InputStream input) throws IOException {
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        int[] end = {13, 10, 13, 10};
        int match = 0;
        while (result.size() < 8192) {
            int next = input.read();
            if (next == -1) {
                throw new EOFException("Connection closed inside headers");
            }
            result.write(next);
            if (next == end[match]) {
                match++;
            } else {
                match = (next == 13) ? 1 : 0;
            }
            if (match == 4) {
                return result.toByteArray();
            }
        }
        throw new IOException("Headers exceeded lab limit");
    }

    public static void main(String[] args) throws IOException {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (ServerSocket server = new ServerSocket(PORT, 10, loopback)) {
            System.out.println("Listening on 127.0.0.1:" + PORT);
            while (true) {
                try (Socket peer = server.accept()) {
                    peer.setSoTimeout(5000);
                    byte[] requestHeaders =
                            readHeaderSection(peer.getInputStream());
                    String request = new String(
                            requestHeaders, StandardCharsets.ISO_8859_1);
                    System.out.println("----- REQUEST HEADERS -----");
                    System.out.println(request.replace("\r", "\\r")
                            .replace("\n", "\\n\n"));

                    // Response có body ASCII/UTF-8 dài 24 byte.
                    byte[] body = BODY.getBytes(StandardCharsets.UTF_8);
                    String headers =
                            "HTTP/1.1 200 OK\r\n"
                            + "Content-Type: application/json; charset=utf-8\r\n"
                            + "Content-Length: " + body.length + "\r\n"
                            + "ETag: \"book-42-v1\"\r\n"
                            + "Cache-Control: private, max-age=60\r\n"
                            + "Connection: close\r\n"
                            + "\r\n";
                    OutputStream output = peer.getOutputStream();
                    output.write(headers.getBytes(StandardCharsets.US_ASCII));
                    output.write(body);
                    output.flush();
                    System.out.println("Sent response body bytes: "
                            + body.length);
                } catch (IOException ex) {
                    System.err.println("One exchange failed: " + ex);
                }
            }
        }
    }
}
```

**Phạm vi của code:** Server được tạo **chỉ để quan sát một request GET không có body**; nó không parse method/URI để phân nhánh, không hỗ trợ POST, HTTP pipelining, TLS, authentication, giới hạn nhiều client đồng thời hoặc framing đầy đủ. **Không triển khai code này ngoài máy lab**. Nó sẽ trả cùng response demo cho bất kỳ request có header section hợp lệ trong giới hạn, nên đừng dùng status 200 của server này để chứng minh mọi path tồn tại.

### 12.2. Java Socket client tự gửi exact request bytes

Tạo file `RawHttpClient.java`:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class RawHttpClient {
    public static void main(String[] args) throws Exception {
        String request =
                "GET /api/books/42?lang=vi HTTP/1.1\r\n"
                + "Host: 127.0.0.1:8087\r\n"
                + "Accept: application/json\r\n"
                + "Connection: close\r\n"
                + "\r\n";

        try (Socket socket = new Socket("127.0.0.1", 8087)) {
            socket.setSoTimeout(5000);
            OutputStream output = socket.getOutputStream();
            output.write(request.getBytes(StandardCharsets.US_ASCII));
            output.flush();

            // Dùng EOF vì server demo chủ động đóng kết nối.
            InputStream input = socket.getInputStream();
            byte[] all = input.readAllBytes();  // Java 11+
            String latin1 = new String(
                    all, StandardCharsets.ISO_8859_1);
            int boundary = latin1.indexOf("\r\n\r\n");
            if (boundary < 0) {
                throw new IllegalStateException("No header terminator");
            }

            // ISO-8859-1 ánh xạ mỗi byte sang đúng 1 char;
            // boundary ở đây vì thế cũng là byte offset.
            byte[] responseBody = Arrays.copyOfRange(
                    all, boundary + 4, all.length);
            String headers = latin1.substring(0, boundary);

            System.out.println("----- RESPONSE HEADERS -----");
            System.out.println(headers);
            System.out.println("----- RESPONSE CONTENT -----");
            System.out.println("Bytes: " + responseBody.length);
            System.out.println(new String(
                    responseBody, StandardCharsets.UTF_8));
        }
    }
}
```

**Kỹ thuật dùng trong demo:** Để minh họa, client đọc đến EOF vì response server đã có `Connection: close`. Một HTTP parser đúng cho **kết nối persistent** phải dựa vào **framing HTTP**, không chờ EOF cho mọi response. Code này chưa xử lý `chunked`, informational responses, malformed messages hoặc nhiều responses trên một kết nối.

### 12.3. Chạy hai terminal

**Terminal 1 (server):**

```bash
javac RawHttpServer.java
java RawHttpServer
```

**Terminal 2 (client):**

```bash
javac RawHttpClient.java
java RawHttpClient
```

Kết quả **dự kiến**:

```text
----- RESPONSE HEADERS -----
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24
ETag: "book-42-v1"
Cache-Control: private, max-age=60
Connection: close
----- RESPONSE CONTENT -----
Bytes: 24
{"id":42,"title":"HTTP"}
```

Nếu cổng `8087` đã được sử dụng, đổi **đồng nhất** trong cả hai chương trình và lệnh `curl`. Dừng server bằng cách ngắt tiến trình trong terminal lab. **Không đổi các file của dự án khác** chỉ để chạy ví dụ.

### 12.4. Đối chiếu từng dòng bằng quan sát thực

| Dữ liệu trong code | Xuất hiện ở đâu | Bằng chứng |
| --- | --- | --- |
| `GET /api/books/42?lang=vi HTTP/1.1` | Request-line | Console server |
| `Host: 127.0.0.1:8087` | Request header | Console server |
| `Accept: application/json` | Request header | Console server |
| `Connection: close` | Request và response | Cả hai console |
| `HTTP/1.1 200 OK` | Response status-line | Console client |
| `Content-Length: 24` | Response header | Console client |
| `ETag: "book-42-v1"` | Response header | Console client |
| JSON 24 byte | Response body | Console client/byte count |

**Nếu kết quả thực tế khác:** kiểm tra server có chạy không, đúng port không, body có newline không, công cụ terminal có hiển thị dòng CRLF khác không và đã có một tiến trình khác nghe cùng port chưa.

## 13. Ví dụ thứ hai: POST có JSON request content

Để thực hành **đọc body của request**, xét một trace giả định từ API thật hoặc bài kiểm thử riêng:

```http
POST /api/books HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 16

{"title":"HTTP"}
```

| Dòng/ phần | Câu hỏi | Đáp án |
| --- | --- | --- |
| `POST` | Ai chọn hành động? | Client; HTTP method là POST |
| `/api/books` | Query ở đâu? | Request-target **không có query** |
| `Content-Type: application/json` | Nói về dữ liệu nào? | Request body ở dưới dòng trống |
| `Accept: application/json` | Nói về dữ liệu nào? | Media type client muốn ở response |
| `Content-Length: 16` | Độ dài nào? | **16 byte** của `{"title":"HTTP"}` |

Origin có thể tạo tài nguyên rồi trả:

```http
HTTP/1.1 201 Created
Location: /api/books/43
Content-Length: 0

```

Đây là response **thành công tạo tài nguyên** với body 0 byte theo ví dụ. `Location` chỉ URI của tài nguyên mới; **không phải request do server tự gửi** và không phải body JSON.

**Không chạy POST lên server Java của phần 12** rồi dùng response `200` cố định của nó để suy rằng server đã tạo sách. Server lab chỉ hỗ trợ mục tiêu quan sát GET; POST ở phần này là **trace học tập giả định**.

## 14. Ví dụ thứ ba: Transfer-Encoding: chunked

Không phải mọi HTTP/1.1 response đều mang `Content-Length`. Với chunked coding, body trên kết nối có **các chunk có kích thước riêng**, kết thúc bằng chunk cỡ 0.

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

**Cách đọc đúng theo bytes** (ký hiệu `\r\n` là CRLF):

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
\r\n
5\r\n
Hello\r\n
6\r\n
 World\r\n
0\r\n
\r\n
```

| Phần chunked | Diễn giải |
| --- | --- |
| `5` | Chunk size **5 ở hệ hexadecimal**, nên đọc 5 byte tiếp theo |
| `Hello` | Nội dung chunk đầu: 5 byte |
| `6` | Chunk size **6 hexadecimal**, nên đọc 6 byte tiếp theo |
| ` World` | Chunk thứ hai: 6 byte, tính cả dấu cách đầu |
| `0` | Chunk kết thúc; sau đó là trailer section (ở đây rỗng) |
| Content sau giải mã transfer coding | `Hello World`, **11 byte** |

**Quan trọng:** Chunk size lines và CRLF là một phần của **framing trên wire**, không phải các ký tự của content cuối sau giải mã chunked. `Transfer-Encoding: chunked` không giống `Content-Encoding: gzip`: chunked dùng để đóng khung message HTTP/1.1, còn gzip mã hóa representation data.

### 14.1. Không gửi Content-Length và chunked cùng một thông điệp

Một bên gửi HTTP/1.1 **không được** gửi `Content-Length` trong message có `Transfer-Encoding`. Nếu nhận cả hai, đó là một dấu hiệu nguy hiểm/không phù hợp, có thể gây các bên trung gian hiểu ranh giới khác nhau. Client/proxy/server phải tuân thủ quy tắc parsing của RFC 9112 và xử lý an toàn; **không chọn tùy ý field mình thích**.

Không tự bỏ qua một `Transfer-Encoding` không được hỗ trợ rồi giả định có thể đọc body bằng `Content-Length`. Việc phân tích framing sai có thể dẫn tới lỗi giao tiếp hoặc vấn đề bảo mật.

### 14.2. Trường hợp không có Content-Length và không chunked

Trong một số response HTTP/1.1, khi không có framing khác và status cho phép content, **đóng kết nối** có thể đánh dấu kết thúc body. Nhưng response close-delimited khó phân biệt “đã nhận đủ body” với “kết nối bị cắt giữa chừng”.

Do đó, trong ứng dụng thực tế, hãy ưu tiên framing rõ ràng, tuân thủ quy tắc status/method, và phân biệt **message đã hoàn tất** với **timeout**.

## 15. Các status không có response content: HEAD, 204 và 304

### 15.1. HEAD trả metadata, không chuyển body

```http
HEAD /api/books/42?lang=vi HTTP/1.1
Host: api.example.test

```

Response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24

```

**Không có JSON body** trong response HEAD, dù `Content-Length: 24` có thể chỉ độ dài content tương ứng **nếu request là GET**. Đừng đọc thêm 24 byte JSON từ response HEAD rồi kết luận server đã gửi thiếu.

### 15.2. 204 No Content

```http
HTTP/1.1 204 No Content
ETag: "book-42-v2"

```

Response `204` **không có response content**. Theo RFC 9110, server **không được gửi `Content-Length` trong response `204`**. ETag, nếu có và phù hợp, là **metadata**, không tự tạo body.

### 15.3. 304 Not Modified

Client gửi:

```http
GET /api/books/42?lang=vi HTTP/1.1
Host: api.example.test
If-None-Match: "book-42-v1"

```

Nếu selected representation hiện tại vẫn khớp theo quy tắc `If-None-Match`, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "book-42-v1"
Cache-Control: private, max-age=60

```

**Không có body trong response `304`**. Client hoặc cache cần dùng **stored representation phù hợp** của response trước đó. Response `304` có thể cập nhật metadata cache, **không phải response 200 mới tự mang JSON**.

**So sánh nhanh:**

| Tình huống | Status | Content thực sự được chuyển trong response? |
| --- | --- | --- |
| GET bản đầy đủ | `200` | Có, nếu response chứa representation |
| HEAD cùng tài nguyên | `200` | **Không** |
| PUT thành công và không trả content | `204` | **Không** |
| Conditional GET chưa đổi | `304` | **Không** |
| GET range hợp lệ | `206` | Có, phần được yêu cầu khi áp dụng |

## 16. Ứng dụng thực tế: redirect và lỗi HTTP

### 16.1. Redirect cần nhìn cả Location và request tiếp theo

```http
GET /old-books HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 302 Found
Location: /api/books/42?lang=vi
Content-Length: 0

```

`302` báo một redirect; `Location` là tham chiếu URI đích. Nếu client quyết định theo redirect cho request GET, nó gửi **một request mới**:

```http
GET /api/books/42?lang=vi HTTP/1.1
Host: api.example.test

```

Server sau đó có thể trả `200` với JSON. **Response 302 và response 200 là hai responses thuộc hai requests khác nhau**, không phải một response chứa hai status lines nối nhau.

### 16.2. 404 vẫn có thể mang body

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Content-Length: 21

{"error":"not_found"}
```

`404` không có nghĩa body luôn trống. Body lỗi mẫu dài **21 byte ASCII**; parser phải đọc status và body riêng để biết đó là **JSON mô tả lỗi**, không phải tài nguyên thành công.

### 16.3. Không nhận HTTP response khác với nhận status lỗi

| Quan sát | Có HTTP status-line thực sự không? | Cách phân loại |
| --- | --- | --- |
| `HTTP/1.1 404 Not Found` | **Có** | HTTP response 4xx |
| `HTTP/1.1 503 Service Unavailable` | **Có** | HTTP response 5xx |
| Server local chưa chạy, connection refused | **Không** | Lỗi kết nối |
| Địa chỉ không phân giải được | **Không** | DNS/lookup error |
| TLS handshake thất bại | **Không nhất thiết** | Lỗi thiết lập bảo mật/kết nối |
| Response khai `Content-Length: 24` nhưng đóng sau 10 byte | Có thể đã nhận status, nhưng content **không hoàn chỉnh** | Lỗi framing/đứt kết nối |

**Không bịa `500` hoặc `503`** khi không có status thực sự trong trace. Cách xử lý timeout/retry còn phụ thuộc method và khả năng server đã xử lý request trước khi kết nối mất.

## 17. Dạng request target đặc biệt và HTTP/2–HTTP/3

Để không áp dụng quá mức ví dụ `GET /...`, cần phân biệt một số dạng request-line:

| Dạng HTTP/1.1 | Request-line mẫu | Mục đích |
| --- | --- | --- |
| **origin-form** | `GET /api/books/42?lang=vi HTTP/1.1` | Phần lớn request tới origin |
| **absolute-form** | `GET http://api.example.test/api/books/42 HTTP/1.1` | Request tới forward proxy HTTP |
| **authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Yêu cầu mở tunnel qua proxy |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | OPTIONS cho server nói chung |

URL có scheme, authority, path, query và đôi khi fragment; **fragment không được gửi trong request target**. Với proxy, **absolute-form có thể gồm scheme và authority**, nên không được nói “scheme không bao giờ xuất hiện trong HTTP/1.1 request-line”.

### 17.1. HTTP/2 và HTTP/3: cùng semantics, khác wire format

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method và target | Request-line + `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers tương tự |
| Header fields | Text lines + CRLF | HEADERS frames, HPACK | HEADERS frames, QPACK |
| Response status | `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| Content framing | `Content-Length`/chunked/connection theo rules | DATA frames trên stream | DATA frames trên QUIC stream |
| Transport | TCP | TCP | QUIC |
| Ngữ nghĩa GET/200/304/ETag | RFC 9110 | **Giữ nguyên** | **Giữ nguyên** |

Một HTTP/2 hoặc HTTP/3 request logic:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /api/books/42?lang=vi
accept: application/json
```

không phải raw HTTP/1.1 request-line. HTTP/2/3 **không sử dụng `Transfer-Encoding: chunked` để đóng khung content**. Nếu một ứng dụng Java hiển thị `HttpClient.Version.HTTP_2`, không lấy các text fields từ thư viện rồi tưởng đó là CRLF bytes gốc trên kết nối.

## 18. Bảng worksheet: giải mã một trace chưa gắn nhãn

Xét cặp HTTP/1.1 thô (**không thêm newline vào body**):

```http
GET /catalog/9?currency=VND HTTP/1.1
Host: shop.example.test
Accept: application/json
If-None-Match: "cat-9-v2"

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cat-9-v3"
Content-Length: 16

{"title":"Java"}
```

Hãy tự điền trước khi xem lời giải:

| Câu hỏi | Ghi kết quả của bạn |
| --- | --- |
| Method và request target? | … |
| Authority/Host? | … |
| URL đầy đủ (giả sử HTTP plaintext tới origin, default port)? | … |
| Client muốn loại dữ liệu nào? | … |
| Client gửi validator nào? | … |
| Status và lý do có thể là 200 thay vì 304? | … |
| Server chọn media type gì? | … |
| ETag mới là gì? | … |
| Content-Length có khớp byte body không? | … |
| Request có body không? | … |

**Đáp án định hướng:**

| Câu hỏi | Đáp án |
| --- | --- |
| Method / target | `GET`, `/catalog/9?currency=VND` |
| Authority | `shop.example.test` |
| URL suy ra theo giả định đã cho | `http://shop.example.test/catalog/9?currency=VND` |
| Accept | Client muốn `application/json` |
| Conditional header | `If-None-Match: "cat-9-v2"` |
| Vì sao 200 | Current ETag trong ví dụ là `"cat-9-v3"`, khác tag cũ; request có thể trả nội dung mới |
| Content-Type | `application/json` |
| ETag mới | `"cat-9-v3"` do origin cung cấp |
| Body byte length | `{"title":"Java"}` là **16 byte ASCII**, đúng `Content-Length: 16` |
| GET request body | **Không có** trong ví dụ |

**Không suy quá mức:** Chỉ từ request-line và `Host`, nếu không được giả định scheme/transport, bạn **không thể luôn kết luận** đó là HTTPS hay HTTP. Bài tập này nói rõ giả định HTTP plaintext.

## 19. Những lỗi thường gặp khi đọc HTTP/1.1 thô

| Nhận định sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| “HTTP request có JSON vì response có JSON” | Nhầm request content với response content | Vẽ và đọc hai chiều độc lập |
| “Content-Length = số ký tự” | UTF-8 có ký tự nhiều byte | Đếm bytes theo encoding thật |
| “CRLF sau header thuộc body” | Sai ranh giới framing | Bỏ `CRLFCRLF` khỏi số byte body |
| “Đọc body cho tới dòng trống” | Body có thể là binary/newline | Dùng framing, không dựa vào cách hiển thị |
| “Transfer-Encoding: chunked có thể có Content-Length cùng lúc” | Vi phạm yêu cầu của sender, nguy cơ parser khác nhau | Tuân thủ RFC 9112; xử lý bất thường an toàn |
| “Accept là loại body request” | Accept là preference của response | Phân biệt với request Content-Type |
| “HTTP/1.1 có Host nằm trong path” | Host là field/authority | Phân tích request-target và Host riêng |
| “ETag là version tôi tự tăng được” | Opaque validator | Dùng giá trị thực từ origin |
| “Private, max-age=60 nghĩa là CDN chắc chắn cache” | Private cache và freshness có quy tắc | Kiểm tra caching semantics |
| “304 chứa bản JSON mới” | 304 không có content | Dùng stored response phù hợp |
| “HEAD có Content-Length nên phải có body” | HEAD không có response content | Đọc theo method/status |
| “204 có Content-Length: 0 cũng luôn hợp lệ” | RFC 9110 không cho phép CL trong 204 | Không gửi Content-Length ở 204 |
| “404 luôn không có body” | Response 4xx có thể mô tả lỗi | Đọc Content-Type/framing |
| “302 và 200 là một response” | Redirect tạo request mới nếu client theo | Vẽ hai cặp |
| “Connection refused là 503” | Không có HTTP response | Phân biệt transport/status |
| “H2 DevTools có raw HTTP/1.1 request-line” | HTTP/2 dùng frames và pseudo-headers | Đọc protocol trước khi kết luận |

## 20. Bài tập tự luyện

### Bài 1 — Chỉ ra bốn phần của response

**Đề:** Với response `200` của phần 2, chỉ rõ status-line, header section, header terminator và body. Nêu body dài bao nhiêu byte.

### Bài 2 — Đối chiếu một URL với request-line

**Đề:** URL là `http://api.example.test:8080/books/9?lang=vi#summary`. Method là GET. Viết request-line HTTP/1.1 origin-form và `Host`. Chỉ ra phần nào không gửi.

### Bài 3 — Phân biệt Accept và Content-Type

**Đề:** Một `POST` chứa JSON request body, đồng thời muốn nhận XML response. Request cần những fields nào để thể hiện hai ý định khác nhau?

### Bài 4 — Body UTF-8

**Đề:** Request body là `{"title":"Cà phê"}` mã hóa UTF-8, không có newline. `Content-Length` phải là 18 hay 20?

### Bài 5 — Phát hiện framing sai

**Đề:** Response có `Content-Length: 24` nhưng client chỉ nhận 14 byte body rồi kết nối đóng. Có thể coi request thành công hoàn chỉnh không?

### Bài 6 — Chunked

**Đề:** Một chunk có size `A` (hex). Nó mang bao nhiêu byte? Nếu sau đó là chunk `0` thì ý nghĩa gì?

### Bài 7 — Content-Length và Transfer-Encoding

**Đề:** Một sender phát `Transfer-Encoding: chunked` đồng thời `Content-Length: 42` trong cùng HTTP/1.1 message. Nhận định đó có phù hợp yêu cầu sender không?

### Bài 8 — HEAD

**Đề:** Response của `HEAD /api/books/42` có `Content-Length: 24`. Client có đọc 24 byte JSON body hay không?

### Bài 9 — 304

**Đề:** Client giữ JSON của `200` cùng `ETag: "book-42-v1"` rồi gửi conditional GET. Origin trả `304`. Body mới dài bao nhiêu byte? Client sử dụng gì để hiển thị nội dung?

### Bài 10 — Redirect

**Đề:** Server trả `302 Found` với `Location: /api/books/42`. Nếu client theo redirect bằng GET, có bao nhiêu cặp request–response tối thiểu để lấy nội dung cuối?

### Bài 11 — Lỗi kết nối khác lỗi HTTP

**Đề:** Java client bị `ConnectException` trước khi nhận status. Có thể ghi vào trace “HTTP/1.1 503” không?

### Bài 12 — 201 Created

**Đề:** Response `201 Created` mang `Location: /api/books/43` và `Content-Length: 0`. Hãy giải thích status, Location và độ dài body.

### Bài 13 — H2/H3

**Đề:** DevTools nói protocol `h2`. Bạn có thể kết luận wire format chứa literal `HTTP/1.1 200 OK\r\n` không? Tại sao?

### Bài 14 — Cache

**Đề:** `Cache-Control: private, max-age=60` có nghĩa mọi CDN shared cache đều được giữ response 60 giây không?

### Bài 15 — Trace tự làm

**Đề:** Chạy phần 12 hoặc curl ở phần 10. Chép request-line, tất cả fields quan sát được, status-line, các response fields và số byte body vào bảng. Gạch chân vị trí phân cách `CRLFCRLF`.

### Bài 16 — Nhận diện selected representation

**Đề:** Hai response cùng URI nhưng một có `Content-Type: application/json`, một có `Content-Type: text/html`. Có được mặc định sử dụng body JSON cho yêu cầu `Accept: text/html` không? `Vary` có vai trò gì?

## 21. Đáp án và giải thích

**Bài 1.** Status-line là `HTTP/1.1 200 OK`. Headers là `Content-Type`, `Content-Length`, `ETag`, `Cache-Control`, `Connection`. Dòng trống `CRLF` sau headers kết thúc header section. Body `{"id":42,"title":"HTTP"}` dài **24 byte**, không gồm headers.

**Bài 2.**

```http
GET /books/9?lang=vi HTTP/1.1
Host: api.example.test:8080

```

Fragment `#summary` **không gửi**. Scheme `http` xác định cơ chế truy cập, không được viết vào origin-form request-line của ví dụ.

**Bài 3.** Request có thể gửi `Content-Type: application/json` để mô tả JSON request content và `Accept: application/xml` để đề xuất XML response. Server còn phải hỗ trợ loại biểu diễn được yêu cầu.

**Bài 4.** **`Content-Length: 20`**, vì UTF-8 cho `à` và `ê` dùng nhiều byte. Không dùng `String.length() = 18` làm framing.

**Bài 5.** **Không.** Nếu `Content-Length: 24` nhưng nhận thiếu 10 byte thì body không hoàn chỉnh; cần xử lý như lỗi truyền tải/framing, không âm thầm parse 14 byte như response thành công đầy đủ.

**Bài 6.** `A` trong chunked là số hexadecimal **10**, nên chunk mang 10 byte. Chunk size `0` đánh dấu chunk cuối; sau đó có trailer section và CRLF kết thúc đúng cấu trúc.

**Bài 7.** **Không phù hợp.** Sender HTTP/1.1 **MUST NOT** gửi `Content-Length` trong message có `Transfer-Encoding`; bên nhận phải xử lý theo RFC 9112, không tự chọn framing tùy ý.

**Bài 8.** **Không.** Response của `HEAD` không có content; `Content-Length` có thể chỉ độ dài dự kiến của response `GET` tương ứng.

**Bài 9.** Response `304` có **0 byte response body**. Client/cache dùng **stored representation phù hợp** của response trước đó và metadata cập nhật theo quy tắc nếu áp dụng.

**Bài 10.** **Hai cặp** nếu client follow redirect: `GET /old → 302` và `GET /api/books/42 → response cuối`. `Location` không tự gửi một HTTP request.

**Bài 11.** **Không.** `ConnectException` là lỗi kết nối trước khi có HTTP status. Không bịa `503` nếu origin không trả response ấy.

**Bài 12.** `201 Created` báo thành công tạo tài nguyên; `Location` cho biết URI của tài nguyên được tạo; `Content-Length: 0` nghĩa body 0 byte trong ví dụ, không phải JSON `null`.

**Bài 13.** **Không.** HTTP/2 dùng `:status: 200` và HEADERS/DATA frames; DevTools có thể hiển thị text dễ đọc, không phải literal HTTP/1.1 status-line.

**Bài 14.** **Không.** `private` giới hạn phạm vi lưu ở private cache theo quy tắc; `max-age` là lifetime chỉ định, còn freshness thực tế tính qua metadata và quy tắc caching. Không tự suy shared CDN được cache mọi response này.

**Bài 15.** Kết quả phụ thuộc trace thực tế. Với lab mẫu: `GET /api/books/42?lang=vi HTTP/1.1`, `Host: 127.0.0.1:8087`, `Accept`, `Connection`, response `HTTP/1.1 200 OK`, `Content-Type`, `Content-Length: 24`, `ETag`, `Cache-Control` và body 24 byte. Dấu `CRLFCRLF` phân cách headers với body.

**Bài 16.** **Không mặc định.** Cache phải chọn đúng stored response theo request target và thông tin negotiation, trong đó `Vary` báo những request fields dùng để chọn response. Hai selected representations có thể khác dữ liệu và validator.

## 22. Rubric chấm bài thực hành (100 điểm)

| Tiêu chí | Điểm | Minh chứng cần có |
| --- | ---: | --- |
| Đọc đúng request-line và URL | 15 | Method, target, `Host`, query và fragment |
| Đọc đúng status-line | 10 | HTTP version, status code, lý do |
| Giải nghĩa request/response fields | 20 | Ít nhất `Accept`, `Content-Type`, `Content-Length`, `ETag`, `Cache-Control` |
| Framing và byte length | 20 | CRLFCRLF, body bytes, Unicode/chunked |
| Phân biệt các response đặc biệt | 10 | `HEAD`, `204`, `304`, `302`, `404` |
| Trace thực tế + sơ đồ | 15 | Curl/Java/DevTools và một sequence diagram |
| Bảo mật, giới hạn và xử lý lỗi | 10 | Không lộ secrets, không bịa status, phân biệt EOF/timeout |
| **Tổng** | **100** | Tự đối chiếu với đáp án và raw evidence |

**Chấm đạt:** Không chỉ có số điểm cao mà phải **không nhầm ranh giới header/body** và không khẳng định `304`/`204` mang JSON body. Đây là hai lỗi nền tảng ảnh hưởng việc đọc mọi HTTP trace.

## 23. Checklist trước khi nộp

- [ ] Có một cặp HTTP/1.1 request–response thật hoặc trace lab được ghi rõ.
- [ ] Đã chỉ ra request-line và status-line, không nhầm chúng với header fields.
- [ ] Đã gắn URL/path/query/`Host` với đúng trường tương ứng.
- [ ] Đã phân biệt `Accept` với `Content-Type`, query với body.
- [ ] Đã xác định **CRLFCRLF** kết thúc header section.
- [ ] `Content-Length` đã tính theo **bytes**, không phải ký tự Unicode.
- [ ] Đã ghi rõ response content có/không và độ dài thực.
- [ ] Đã giải thích `ETag`, `Cache-Control`, `Connection` khi xuất hiện.
- [ ] Đã phân biệt `chunked` với Content-Length và Content-Encoding.
- [ ] Đã nhận diện `HEAD`, `204`, `304` không có response content.
- [ ] Redirect có request tiếp theo nếu client thực sự theo `Location`.
- [ ] Lỗi kết nối/timeout không bị gán một HTTP status không tồn tại.
- [ ] Có ít nhất một sơ đồ thể hiện hướng request/response và metadata/body.
- [ ] Đã đánh dấu những field không quan sát được thay vì bịa dữ liệu.
- [ ] Không đưa `Authorization`, cookie hay token thật vào bài nộp.

## Ghi nhớ

- **HTTP/1.1 request-line** mô tả method, request target và version; **status-line** mô tả version, status code và reason phrase.
- **Header fields nằm trước một dòng trống `CRLFCRLF`**. Response content nằm sau đó, nếu method/status/framing cho phép.
- **`Content-Length` là số byte content**, không bao gồm start-line, header hay CRLFCRLF; Unicode UTF-8 có thể dùng nhiều byte cho một ký tự.
- `Host` là authority, `Accept` là mong muốn media type của response, `Content-Type` mô tả content, `ETag` là validator, `Cache-Control` quản lý caching, `Connection` có hiệu lực tại hop.
- **`Transfer-Encoding: chunked`** là cơ chế framing HTTP/1.1; chunk-size hexadecimal và chunk cuối cỡ 0. Không trộn với `Content-Length` trong message được gửi.
- **`HEAD`, `204` và `304` không mang response content**, dù có thể có metadata liên quan.
- **`404` có thể có body lỗi; `302` có Location nhưng không tự tạo request thứ hai; timeout không phải HTTP status.**
- HTTP/2 và HTTP/3 giữ semantics nhưng dùng **HEADERS/DATA frames và pseudo-headers**, không gửi nguyên raw HTTP/1.1 text.
- Sơ đồ và bảng giải mã chỉ đáng tin khi **khớp bytes/trace thực tế** và phân biệt điều quan sát được với giả định.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, target resources, status codes, fields, representations, conditional requests và content negotiation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, status-line, CRLF, framing, Content-Length, Transfer-Encoding và kết nối persistent.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, ETag revalidation, freshness, Vary và stored responses.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header fields, HEADERS/DATA frames, streams và HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP over QUIC và QPACK.
- [Java SE 11 — Socket API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/Socket.html): TCP Socket cho thí nghiệm raw HTTP.
- [Java SE 11 — ServerSocket API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/ServerSocket.html): nghe trên loopback để quan sát trao đổi.
- [Java SE 11 — StandardCharsets API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): giải mã và đếm bytes UTF-8/ASCII/ISO-8859-1.
