# Dòng bắt đầu, các dòng trường và dòng trống phân cách nội dung trong HTTP/1.1

Khi đọc một HTTP/1.1 request hoặc response ở dạng văn bản, ta thường gặp ba mốc rất dễ nhận thấy: **dòng bắt đầu (start-line)**, **các dòng trường (field lines)** và **dòng trống kết thúc phần header**. Chính thứ tự và ký tự phân cách này giúp bên nhận biết *yêu cầu gì/đã xảy ra điều gì*, *các metadata đi kèm là gì*, và *phần dữ liệu bắt đầu ở đâu*. Tuy nhiên, **dòng trống chỉ đánh dấu nơi bắt đầu phần thân, không tự cho biết phần thân kết thúc ở đâu**.

Trong hành trình HTTP request–response, hiểu ba mốc này là nền tảng để đọc URL, method, status code, header, body, kiểm tra content negotiation, cache, redirect và chẩn đoán lỗi truyền tải. Bài học tập trung vào **cú pháp HTTP/1.1 trên luồng byte**; HTTP/2 và HTTP/3 giữ ngữ nghĩa HTTP nhưng không gửi các dòng văn bản theo cú pháp này.

## 1. Sơ đồ cấu trúc: một thông điệp HTTP/1.1 được phân đoạn thế nào?

```text
START-LINE<CRLF>
Field-Name: field value<CRLF>
Another-Field: another value<CRLF>
...<CRLF>
<CRLF>
[Các byte message body, nếu có]
```

Trong sơ đồ, `<CRLF>`, `...` và phần trong dấu ngoặc vuông **là ký hiệu giải thích**, không phải ký tự HTTP thực sự. Một message có thể có nhiều hoặc ít field line; riêng request HTTP/1.1 hợp lệ cần có trường `Host` theo quy tắc của giao thức.

| Thành phần | Vị trí | Cách nhận diện | Mục đích |
| --- | --- | --- | --- |
| **Start-line** | Dòng đầu tiên | Kết thúc bằng `CRLF` | Mã hóa thông tin điều khiển request hoặc response |
| **Field lines** | Sau start-line | Mỗi dòng dạng `Name: value` và kết thúc bằng `CRLF` | Mang HTTP fields như `Host`, `Accept`, `Content-Type` |
| **Dòng trống** | Sau field line cuối | Chỉ một `CRLF`, không có tên trường hay giá trị | Kết thúc header section; đánh dấu điểm bắt đầu vùng body |
| **Message body** | Sau dòng trống, nếu có | Dãy **byte**, không nhất thiết là văn bản | Mang dữ liệu hoặc representation theo ngữ nghĩa thông điệp |

Ngữ pháp rút gọn (để định vị các phần; cú pháp chi tiết theo RFC 9112):

```abnf
HTTP-message = start-line CRLF
               *( field-line CRLF )
               CRLF
               [ message-body ]

start-line   = request-line / status-line
request-line = method SP request-target SP HTTP-version
status-line  = HTTP-version SP status-code SP [ reason-phrase ]
field-line   = field-name ":" OWS field-value OWS
```

`SP` là byte dấu cách `0x20`; `OWS` là khoảng trắng tùy chọn ở các vị trí được phép; `CRLF` là hai byte kết thúc dòng. Các dấu ngoặc trong ABNF mô tả phần tùy chọn, còn dấu `*` mô tả sự lặp lại; chúng không phải byte được truyền trên mạng.

```mermaid
flowchart TD
    A["Bắt đầu HTTP/1.1 message"] --> B["Đọc start-line đến CRLF"]
    B --> C["Đọc field line đến CRLF"]
    C --> D{"Dòng kế tiếp rỗng?"}
    D -->|"Không"| C
    D -->|"Có"| E["Tiêu thụ CRLF kết thúc header"]
    E --> F["Áp dụng quy tắc framing để biết có body và độ dài"]
    F --> G["Đọc đúng byte body nếu có"]
    G --> H["Thông điệp hoàn tất"]
```

**Điểm mấu chốt:** Kết thúc **header section** và kết thúc **toàn bộ HTTP message** là hai sự kiện khác nhau. Chúng trùng nhau khi thông điệp không có body; khi có body, phải đọc thêm theo quy tắc framing.

## 2. Start-line: dòng đầu tiên có hai dạng khác nhau

Start-line luôn là dòng đầu trước các field, nhưng **request line** và **status line** truyền tải thông tin khác nhau.

### 2.1. Request line: method, request target và HTTP version

```http
GET /products/7?lang=vi HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Trong ví dụ, dòng bắt đầu là:

```text
GET SP /products/7?lang=vi SP HTTP/1.1 CRLF
```

| Đoạn | Chức năng | Ý nghĩa |
| --- | --- | --- |
| `GET` | **Method** | Đề nghị server trả biểu diễn của tài nguyên |
| `/products/7?lang=vi` | **Request target** | Đích yêu cầu ở dạng *origin-form*: path và query |
| `HTTP/1.1` | **Protocol version** | Phiên bản HTTP được khai báo trong request line |
| Hai dấu `SP` | **Dấu phân tách** | Tách ba thành phần của request line |
| `CRLF` | **Dấu hết dòng** | Đánh dấu request line đã kết thúc |

Với origin-form, request line **không nhất thiết chứa URL đầy đủ**: scheme và authority còn được xác định từ bối cảnh kết nối và trường `Host`. Trong các tình huống proxy/`CONNECT`/`OPTIONS *`, request target có thể lần lượt là *absolute-form*, *authority-form*, hoặc *asterisk-form*:

```http
GET http://example.test/docs HTTP/1.1
```

```http
CONNECT example.test:443 HTTP/1.1
```

```http
OPTIONS * HTTP/1.1
```

Các dòng trên chỉ minh họa **request line** của những loại yêu cầu khác nhau, chưa phải những request HTTP/1.1 hoàn chỉnh. Request thực tế còn cần header section thích hợp và dòng trống kết thúc header.

**Không nhầm method với field:** `GET` nằm trong request line; viết thêm `Method: POST` ở header không đổi được method của request.

### 2.2. Status line: phiên bản, mã trạng thái và reason phrase

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Dòng đầu là:

```text
HTTP/1.1 SP 201 SP Created CRLF
```

- `HTTP/1.1`: phiên bản được khai báo trong response.
- `201`: **status code** ba chữ số, ở đây có nghĩa tài nguyên đã được tạo theo ngữ nghĩa HTTP.
- `Created`: **reason phrase** tùy chọn, có ích cho người đọc nhưng không quyết định ngữ nghĩa status.
- `CRLF`: dấu kết thúc status line, sau đó mới đến các field như `Location`.

Status line của response **không lặp lại method hoặc request target**. Client ghép response với request theo ngữ cảnh trao đổi. Trong trường hợp có response tạm thời `1xx`, client còn có thể nhận thêm một final response cho cùng request.

> Dòng bắt đầu là phần **control data** của HTTP message; `Host`, `Location` và `Content-Type` là **header fields**. Không dùng một header field tùy ý để thay thế status code hay method.

## 3. Field lines: từ dòng thứ hai đến trước dòng trống

Mỗi HTTP field line trong HTTP/1.1 có tên, dấu hai chấm và giá trị:

```text
Host: api.example.test<CRLF>
Accept: application/json<CRLF>
Content-Type: application/json; charset=utf-8<CRLF>
```

Một số quy tắc cần nhớ khi đọc hoặc tạo thông điệp:

1. **Tên field ngay sát dấu `:`.** `Content-Type: text/plain` là cú pháp hợp lệ; `Content-Type : text/plain` chứa dấu cách trước `:` là sai và phía nhận phải từ chối request kiểu đó.
2. **Tên field không phân biệt hoa/thường.** `Content-Type` và `content-type` có cùng tên về ngữ nghĩa. Ngược lại, ý nghĩa và quy tắc xử lý **giá trị** do từng field định nghĩa.
3. **Mỗi field line được chấm dứt bởi `CRLF`.** Dòng mới bắt đầu một field khác hoặc dòng trống kết thúc header.
4. **Khoảng trắng quanh giá trị không đổi cấu trúc.** HTTP định nghĩa `OWS` (optional whitespace) ở vị trí được phép; điều đó không cho phép đặt whitespace tùy tiện trong *tên trường* hay trước dấu hai chấm.
5. **Không dùng kiểu gấp dòng header cũ (*obs-fold*)** bằng cách xuống dòng rồi thêm khoảng trắng đầu dòng. Cách gửi này lỗi thời và có thể làm nhiều thành phần mạng diễn giải khác nhau.
6. **Không gộp bừa các field lặp tên.** Việc kết hợp phụ thuộc cú pháp field cụ thể; `Set-Cookie` là ví dụ cần xử lý theo quy tắc riêng.

### 3.1. Ví dụ đọc field theo vai trò

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"B7","qty":2}
```

| Dòng | Thuộc phần nào? | Cách hiểu |
| --- | --- | --- |
| `POST /orders HTTP/1.1` | Start-line | Yêu cầu xử lý dữ liệu tại `/orders` |
| `Host: api.example.test` | Field line | Xác định host của request HTTP/1.1 |
| `Accept: application/json` | Field line | Client mong nhận response dạng JSON |
| `Content-Type: application/json` | Field line | Media type của dữ liệu gửi trong request |
| `Content-Length: 20` | Field line | Độ dài được khai báo của body là **20 byte** |
| Dòng trống sau `Content-Length` | Separator | Kết thúc header section |
| `{"sku":"B7","qty":2}` | Body | 20 byte ASCII dữ liệu JSON của request |

Server có thể dựa vào `Accept` để lựa chọn dạng biểu diễn trả về (*content negotiation*). Với response được chọn, `Content-Type` cho biết media type thực tế; hai field này có **vai trò khác nhau**, dù đều xuất hiện dưới dạng `Name: value`.

### 3.2. Field trong request và response không nhất thiết giống nhau

| Tình huống | Request field | Response field/status |
| --- | --- | --- |
| Cache có điều kiện | `If-None-Match: "v3"` | Có thể `304 Not Modified` kèm `ETag: "v3"` |
| Redirect | Request target cho đích hiện tại | Status `3xx` và thường có `Location` chỉ đích mới |
| Content negotiation | `Accept`, `Accept-Language` | `Content-Type`, `Content-Language`, có thể `Vary` |
| Xác thực | `Authorization` | Có thể `401 Unauthorized` kèm `WWW-Authenticate` |
| Framing HTTP/1.1 | `Content-Length` hoặc `Transfer-Encoding` phù hợp | Quy tắc framing tương ứng, phụ thuộc cả method và status |

Field line chỉ bổ sung ý nghĩa cho message, không tự biến message thành request hay response; loại message được xác định từ **start-line và chiều giao tiếp**.

## 4. CRLF và dòng trống: chính xác bên nhận nhìn thấy byte nào?

**CRLF** viết tắt của:

- `CR` (*carriage return*) = byte `0x0D`, ký hiệu escape `\r`.
- `LF` (*line feed*) = byte `0x0A`, ký hiệu escape `\n`.

Một dòng HTTP/1.1 chuẩn kết thúc bằng **hai byte** `0D 0A` theo đúng thứ tự. Nhiều trình soạn thảo và Markdown hiển thị xuống dòng bằng hình thức trực quan giống nhau bất kể file dùng LF hay CRLF; do đó **không thể dựa vào hình ảnh của code block để xác nhận byte truyền thật**.

Ví dụ một request không có body, được hiển thị ở hai cách tương đương:

**Cách đọc dễ nhìn:**

```http
GET /status HTTP/1.1
Host: api.example.test
Accept: text/plain

```

**Cách viết ký hiệu byte:**

```text
GET /status HTTP/1.1\r\n
Host: api.example.test\r\n
Accept: text/plain\r\n
\r\n
```

**Lưu ý:** Trong ví dụ thứ hai, ký hiệu `\r\n` biểu diễn hai byte kết thúc dòng; dấu gạch chéo ngược và chữ `r`, `n` chỉ là cách **viết ra cho người đọc**, không phải chuỗi bốn ký tự phải gửi nguyên.

Sau field cuối `Accept: text/plain`, một `CRLF` kết thúc **field line** và một `CRLF` nữa tạo **dòng trống**. Vì vậy:

```text
...Accept: text/plain\r\n\r\n
```

Chuỗi `\r\n\r\n` tại ranh giới này thường được gọi là **header terminator**: nó kết thúc phần header. Nhưng ở vị trí **ngay sau start-line khi không có field nào**, dòng trống kết thúc header chỉ cần một `CRLF` sau `CRLF` đã kết thúc start-line. Nói cách khác, tìm mốc này phải dựa trên **trạng thái parser đang đọc dòng gì**, không chỉ trên việc dò một chuỗi byte ở bất kỳ chỗ nào.

### 4.1. Dòng trống khác field có giá trị rỗng

So sánh hai trường hợp:

```text
X-Trace: \r\n
Host: api.example.test\r\n
\r\n
```

Ở đây `X-Trace: ` là một **field line có giá trị rỗng**; nó vẫn có tên và dấu hai chấm. Chỉ `\r\n` cuối cùng, không đứng sau tên field nào, mới là **dòng trống kết thúc header**. Dù một field rỗng có hợp lệ về **ngữ nghĩa** hay không còn phụ thuộc định nghĩa của field đó.

### 4.2. Nếu nhận sai dấu kết thúc dòng thì sao?

Một bên gửi HTTP/1.1 đúng chuẩn phải dùng `CRLF` để kết thúc dòng. Một số bên nhận có thể chấp nhận một `LF` đơn lẻ theo khả năng tương thích được RFC 9112 cho phép; nhưng khả năng chịu lỗi đó **không phải lý do để bên gửi dùng LF thay CRLF**.

Nếu proxy và server phía sau xử lý `CR`, `LF`, khoảng trắng hoặc header bị gấp dòng theo **các quy tắc khác nhau**, chúng có thể nhận diện ranh giới message khác nhau. Khi xây dựng client, proxy hoặc gateway, phải tuân thủ cú pháp chuẩn và tránh tự nghĩ ra cách “sửa” request sai format.

## 5. Dòng trống cho biết body bắt đầu, không cho biết body dài bao nhiêu

Đây là nhầm lẫn phổ biến nhất khi đọc thông điệp text:

```http
POST /notes HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Content-Length: 5

Hello
```

Sau dòng trống, bên nhận đọc đúng **5 byte** `Hello` làm message body. Nếu trong luồng có thêm byte kế tiếp, byte đó **không thuộc body này** theo `Content-Length: 5`.

Với dữ liệu nhị phân, JSON hoặc văn bản nhiều dòng, body có thể chứa:

- Các byte `CR` và `LF` nằm ngay trong dữ liệu.
- Các dòng trống, kể cả chuỗi byte `\r\n\r\n`.
- Dấu hai chấm, ký tự `{`, `}` hoặc chuỗi trông giống field như `Content-Type:`.

Không có dấu hiệu nào trong các byte đó biến body trở lại thành header của **cùng thông điệp**. Ranh giới body phải theo quy tắc **message framing**.

### 5.1. Ví dụ body thật sự có một dòng trống

Với body chứa `hello`, một dòng rỗng rồi `world`, cách viết ký hiệu byte của toàn bộ message là:

```text
POST /notes HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 14\r\n
\r\n
hello\r\n
\r\n
world
```

Phần body bắt đầu ở `hello` và gồm:

| Đoạn byte trong body | Số byte |
| --- | ---: |
| `hello` | 5 |
| `\r\n` sau `hello` | 2 |
| `\r\n` tạo dòng rỗng | 2 |
| `world` | 5 |
| **Tổng** | **14** |

Vì vậy `Content-Length: 14` phù hợp. Một parser tìm “dòng trống kế tiếp để kết thúc body” sẽ đọc thiếu và để lại `world` sai vị trí.

### 5.2. Unicode: đếm byte chứ không đếm chữ

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 9

Xin chào
```

Chuỗi `Xin chào` có 8 ký tự hiển thị nhưng có **9 byte UTF-8**: `Xin ch` (6 byte), `à` (2 byte), `o` (1 byte). Không lấy độ dài chuỗi theo số ký tự của ngôn ngữ lập trình để điền `Content-Length` nếu không chắc nó bằng số **byte đã mã hóa**.

Trong hai ví dụ, code block chỉ minh họa **các byte body** đã nêu; xuống dòng do cách dựng Markdown sau nội dung cuối cùng **không được tính là byte body**.

## 6. Sau dòng trống phải xét framing: khi nào thật sự hết message?

Một máy chủ có thể xử lý nhiều request liên tiếp trên cùng kết nối HTTP/1.1. Nếu đọc sai điểm kết thúc body của request đầu, nó sẽ hiểu sai byte bắt đầu request tiếp theo. Đây vừa là lỗi chức năng vừa có thể dẫn đến vấn đề bảo mật.

Các quy tắc phổ biến cần nhận diện khi nhìn header:

| Điều kiện | Điều xảy ra sau dòng trống |
| --- | --- |
| Request không có `Transfer-Encoding` và không có `Content-Length` | Request body có độ dài **0 byte** |
| `Content-Length: N` hợp lệ và được dùng để framing | Đọc chính xác **N byte** |
| `Transfer-Encoding` có final coding là `chunked` | Đọc kích thước và dữ liệu từng chunk, chunk `0`, trailer nếu có, rồi kết thúc |
| Response thuộc `1xx`, `204`, `304` hoặc response cho `HEAD` | **Không có message body**, dù một số metadata vẫn có thể có |
| Response `2xx` cho `CONNECT` thành công | Sau header chuyển sang tunnel, không còn đọc HTTP response body thông thường |
| Response được phép có body nhưng không có cả `Content-Length` và `Transfer-Encoding` | Body **close-delimited**: kết thúc khi kết nối đóng, dễ khó phân biệt với kết nối bị ngắt do lỗi |

Bảng trên tóm tắt trường hợp thường gặp, không thay cho **thứ tự ưu tiên các quy tắc framing** và cách xử lý thông điệp không hợp lệ trong RFC 9112. Đặc biệt:

- **Không gửi `Content-Length` cùng `Transfer-Encoding` trong một HTTP/1.1 message.** Một số thành phần trung gian xử lý hai tín hiệu khác nhau sẽ tạo nguy cơ phân định không nhất quán.
- Không phải `Content-Length` xuất hiện là response chắc chắn có body. Ví dụ response của request `HEAD` **không có body**; giá trị độ dài nếu được gửi và hợp lệ có thể nói về response `GET` tương ứng.
- Các response `204 No Content` và `304 Not Modified` **không mang body**. Nếu parser vẫn cố đọc JSON ngay sau dòng trống sẽ sai.
- Việc nhận đủ byte body là trách nhiệm của tầng HTTP/framing; chỉ sau đó mới giải mã nội dung theo `Content-Encoding` và diễn giải theo `Content-Type`.

### 6.1. Chunked: dòng trống vẫn chỉ phân cách header và body

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Sau header, byte body HTTP/1.1 được mã hóa theo transfer coding `chunked`. `4` và `5` là số byte của từng chunk (viết theo hệ thập lục phân); `0` là last-chunk, rồi có thể là trailer và một dòng rỗng cuối. Khi **bỏ framing chunked**, nội dung ứng dụng nhận được là `Wikipedia` (9 byte ASCII). Dòng trống kết thúc header **không đủ** để biết nơi kết thúc chunked message.

### 6.2. Tình huống hai response cho cùng một request

Client gửi request có body và cơ chế `Expect: 100-continue` có thể nhận một response tạm thời rồi response cuối cùng:

```http
HTTP/1.1 100 Continue

```

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

```

Hai khối là **hai response HTTP riêng biệt**. Với `100 Continue`, dòng trống kết thúc header cũng kết thúc luôn response tạm thời vì `1xx` không có body. Sau đó server có thể tiếp tục gửi final response. Đừng dùng số dòng trống để kết luận có bao nhiêu giao dịch thành công.

## 7. Quy trình đọc thông điệp và khoanh vùng lỗi

Hãy đọc theo **trình tự byte** sau, không bỏ qua bước nào:

1. **Chọn đúng phiên bản:** dữ liệu đang xét có thật sự là HTTP/1.1 text hay chỉ là bản hiển thị DevTools của HTTP/2/3? HTTP/2/3 dùng frame và pseudo-header; không tìm các dòng `GET ... HTTP/1.1` trong luồng HTTP/2/3.
2. **Đọc dòng bắt đầu:** với request lấy method, request target, HTTP version; với response lấy version, status code và reason phrase nếu có.
3. **Đọc các field line:** lần lượt tới dòng rỗng; kiểm tra tên, dấu `:`, cách kết thúc dòng, `Host`, metadata representation và framing.
4. **Tiêu thụ đúng dòng trống:** `CRLF` sau field cuối cùng, hoặc `CRLF` ngay sau start-line nếu không có field (đối với những message mà điều này hợp lệ).
5. **Áp dụng framing:** xác định có body không, nếu có thì chính xác bao nhiêu byte hoặc chunk, xét cả method/status đặc biệt.
6. **Giải lớp biểu diễn:** sau framing mới xử lý `Content-Encoding` và parse JSON, văn bản hoặc dạng dữ liệu được mô tả trong `Content-Type`.
7. **Ghép response với request:** xem status, redirect `Location`, cache `ETag`/`If-None-Match` và các field thương lượng nội dung đúng theo ngữ cảnh của giao dịch.

| Triệu chứng khi quan sát | Phần cần kiểm tra | Lỗi điển hình |
| --- | --- | --- |
| API gọi nhầm route | Request line, `Host` | Method, path, query hoặc authority không đúng |
| Server trả `400` trước xử lý ứng dụng | Start-line, cú pháp field và dòng trống | Field malformed, thiếu/không hợp lệ `Host`, header bị gấp dòng |
| Client nghĩ không có body | Header terminator và framing | Nhầm dòng trống với kết thúc toàn bộ message |
| Đọc dở body rồi chờ mãi | `Content-Length` hoặc chunked framing | Khai báo độ dài không khớp byte thật hoặc thiếu chunk cuối |
| Client đọc nhầm message tiếp theo | Byte count và ranh giới body | Đọc quá `Content-Length`, không giải chunked đúng |
| Cache không cập nhật | `If-None-Match`, `ETag`, `Cache-Control`, status `304` | Nhầm metadata với body; `304` vốn không có content |
| Client theo nhầm redirect | Status `3xx` và `Location` | Hiểu `Location` là request line thay vì metadata response |
| Parse JSON thất bại | `Content-Type`, dữ liệu sau framing | Định dạng thực tế khác metadata, body thiếu hoặc bị cắt |

### Quan sát với `curl`

```bash
curl --http1.1 -v -i https://example.org/
```

`--http1.1` yêu cầu giao tiếp bằng HTTP/1.1; `-v` hiển thị thông tin request/response và kết nối; `-i` kèm response header vào đầu ra. Trên một số PowerShell dùng `curl.exe` để gọi đúng chương trình curl. Với HTTPS, text này là **thông tin sau khi công cụ giải mã TLS**, không phải những byte HTTP có thể nhìn thấy trực tiếp trên đường truyền đã mã hóa.

Để xem một bản trace ở cấp công cụ, có thể dùng:

```bash
curl --http1.1 --trace-ascii - https://example.org/
```

Trace có thể chứa cookie, token hoặc thông tin riêng tư; chỉ chia sẻ sau khi đã lược bỏ dữ liệu nhạy cảm. Khi đối chiếu chuỗi `\r\n`, hãy nhớ trace/DevTools thường **diễn giải** thông điệp; cần phân biệt trình bày văn bản với byte thực trên wire.

## 8. Tự kiểm tra

**Câu 1.** Trong ví dụ dưới đây, dòng nào kết thúc header section?

```text
GET /a HTTP/1.1\r\n
Host: example.test\r\n
Accept: text/plain\r\n
\r\n
```

**Đáp án:** `\r\n` cuối cùng, tức **dòng rỗng sau field `Accept`**, kết thúc header. `CRLF` ở các dòng trước chỉ kết thúc từng dòng đó.

**Câu 2.** `HTTP/1.1 404 Not Found` là một field hay start-line?

**Đáp án:** Là **status line**, dạng start-line của HTTP response. `404` là status code; reason phrase `Not Found` không phải field.

**Câu 3.** Hai dòng `X-Flag: ` và dòng rỗng có giống nhau không?

**Đáp án:** Không. `X-Flag: ` có tên và dấu `:` nên vẫn là field line (giá trị rỗng). Dòng rỗng chỉ gồm `CRLF`, dùng để kết thúc header section.

**Câu 4.** Body có chuỗi `\r\n\r\n` ở giữa. Có thể coi đó là dấu kết thúc message không?

**Đáp án:** Không. Đó có thể là **byte dữ liệu của body**. Phải dùng framing (độ dài byte, chunked hoặc quy tắc thích hợp) để biết khi nào body kết thúc.

**Câu 5.** Một POST khai báo `Content-Length: 14`, body là `hello\r\n\r\nworld` (viết ký hiệu CRLF). Có đúng độ dài không?

**Đáp án:** Có: `hello` (5) + hai cặp `CRLF` (4) + `world` (5) = **14 byte**.

**Câu 6.** Response của `HEAD /file` có `Content-Length: 4096`. Sau dòng trống có cần đọc 4.096 byte content không?

**Đáp án:** Không. Response cho `HEAD` **không có body**, dù `Content-Length` hợp lệ có thể mô tả kích thước của response `GET` tương ứng.

**Câu 7.** Trong HTTP/2, request có dòng đầu `GET /x HTTP/1.1` kết thúc `CRLF` không?

**Đáp án:** Không. HTTP/2 mã hóa thông tin method/target bằng pseudo-header như `:method` và `:path` trong HEADERS frame. Dạng dòng văn bản là cú pháp của HTTP/1.1.

## Ghi nhớ

Khi đọc HTTP/1.1, hãy xác định **một start-line**, sau đó **các field line kết thúc bằng CRLF**, rồi **một dòng trống** để kết thúc header section. Sau dòng trống có thể có body dưới dạng byte; việc có body và đọc tới đâu phụ thuộc **framing và ngữ nghĩa method/status**. Nếu nhầm dòng trống phân cách header với điểm kết thúc toàn bộ message, việc phân tích cache, redirect, content negotiation hoặc lỗi truyền tải đều có thể sai.

### Tài liệu chuẩn

- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp request/status line, field line, CRLF, message body và framing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, status, HTTP fields, content, cache và redirect.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): cách chuyển cùng ngữ nghĩa HTTP sang frame/stream thay vì dòng văn bản HTTP/1.1.
