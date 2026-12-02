# Chèn dòng CRLF và nguy cơ làm sai cấu trúc trường HTTP

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích hai ký tự điều khiển **CR** (`\r`, byte `0x0D`) và **LF** (`\n`, byte `0x0A`), cũng như vai trò của cặp **CRLF** trong cú pháp HTTP/1.1.
2. Đọc cấu trúc **start-line → header fields → dòng trống → content** và chỉ ra vì sao chèn sai CRLF có thể thay đổi ranh giới một HTTP message.
3. Phân biệt **HTTP header injection**, **response splitting**, **request header injection**, **log injection** và **request smuggling/desynchronization**.
4. Nhận diện nguồn dữ liệu không tin cậy có thể đi vào `Location`, `Set-Cookie`, `Content-Disposition`, header tùy biến, tên file và các giá trị do proxy chuyển tiếp.
5. Hiểu hiện tượng `%0D%0A` được giải mã từ URL, cơ chế double decoding và nguy cơ khi ghép dữ liệu đã giải mã vào header thô.
6. Phân tích các trường hợp cú pháp như tên trường sai, whitespace quanh dấu hai chấm, **obs-fold**, duplicate header, ký tự điều khiển và thông điệp có framing mơ hồ.
7. Hiểu vì sao HTTP/2 và HTTP/3 không dùng dòng CRLF làm framing giống HTTP/1.1, nhưng **chuyển đổi protocol sai** vẫn có thể tạo lỗ hổng.
8. Thiết kế validation theo **ngữ cảnh đầu ra**, dùng API HTTP có kiểm tra và tránh tạo message bằng nối chuỗi.
9. Viết Java `HttpClient`/`HttpServer` minh họa từ chối giá trị header nguy hiểm, dùng redirect allowlist, log an toàn và test unit.
10. Xây bộ kiểm thử bao gồm CR, LF, CRLF, URL encoding, proxy normalization, cookie, cache, redirect, tracing và error response.

Bài nằm trong chương **Bảo mật HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu của module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải đúng ngữ nghĩa. Trong chủ đề này, điểm cần nắm không chỉ là “lọc hai ký tự xuống dòng” mà là **duy trì ranh giới thông điệp nhất quán tại mọi hop**.

> **Nguyên tắc trung tâm:** Dữ liệu nghiệp vụ có thể chứa dấu xuống dòng hợp lệ, nhưng **không được để dữ liệu không tin cậy trở thành dấu phân cách cấu trúc của HTTP message**. Hãy dùng parser/serializer của thư viện đã được duy trì, kiểm soát trường đầu ra bằng allowlist và từ chối ký tự điều khiển trong những ngữ cảnh header không cho phép.

---

## 1. CR và LF là gì?

**CR** là viết tắt của *Carriage Return*:

- Ký hiệu escape quen thuộc: `\r`.
- Giá trị byte ASCII: `0x0D`.
- Giá trị thập phân: `13`.

**LF** là viết tắt của *Line Feed*:

- Ký hiệu escape: `\n`.
- Byte ASCII: `0x0A`.
- Giá trị thập phân: `10`.

**CRLF** là hai byte liên tiếp:

```text
0D 0A
CR LF
\r \n
```

Trong HTTP/1.1, **CRLF** là dấu kết thúc dòng chuẩn trên dây. Một chuỗi được trình bày trong mã Java dưới dạng:

```java
String line = "Host: api.example.test\r\n";
```

khi encode theo một charset tương thích ASCII sẽ chứa hai byte điều khiển cuối dòng.

### Phân biệt cách hiển thị

Trong bài học:

- `\r\n` trong **mã Java** là escape sequence, biểu diễn CR/LF thực trong giá trị chuỗi khi chạy.
- `%0D%0A` trong URL là các ký tự phần trăm và chữ số **ở dạng percent-encoded**, chưa phải raw CRLF trước khi decode.
- Một ví dụ HTTP trong code fence dùng các dòng hiển thị riêng biệt cho dễ đọc; **bản mã hóa HTTP/1.1 thực** yêu cầu dấu kết thúc dòng theo quy tắc protocol.

## 2. Cấu trúc một HTTP/1.1 request

Sơ đồ khái niệm:

```text
request-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
optional message content
```

Ví dụ:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-123

```

Ở dạng các nhóm byte:

```text
GET /lessons/42 HTTP/1.1\r\n
Host: api.example.test\r\n
Accept: application/json\r\n
X-Request-ID: req-123\r\n
\r\n
```

Dòng trống `\r\n` sau các header fields đánh dấu **kết thúc header section**.

### Mục tiêu của parser

Một HTTP/1.1 parser phải xác định chính xác:

1. Start-line kết thúc tại đâu.
2. Mỗi header field bắt đầu/kết thúc ở đâu.
3. Header section kết thúc tại đâu.
4. Message body có hay không, và dài bao nhiêu theo framing rules.
5. Request kế tiếp trên persistent connection bắt đầu ở byte nào.

Dấu phân cách ở lớp protocol **không được do một tham số không tin cậy tự ý tạo ra**.

## 3. Cấu trúc một HTTP/1.1 response

Một response điển hình:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: req-123

{"title":"Bài học"}
```

Về mặt cấu trúc:

```text
status-line CRLF
header-field CRLF
header-field CRLF
CRLF
content bytes theo framing
```

Các byte CRLF trước phần content có **ý nghĩa điều khiển giao thức**. Do vậy nếu application có thể ghi CRLF mới bằng cách nối giá trị người dùng vào response headers thô, cấu trúc response có thể khác hẳn ý định lập trình viên.

### Vai trò của `Content-Length`

`Content-Length`, transfer coding và các quy tắc HTTP/1.1 khác giúp xác định body length. CRLF injection ở header và lỗi framing chiều dài là **hai nhóm vấn đề liên quan nhưng không giống hệt nhau**.

## 4. HTTP header injection là gì?

**HTTP header injection** xảy ra khi dữ liệu không tin cậy ảnh hưởng đến **cấu trúc hoặc ý nghĩa của các header fields** theo cách không được phép.

Một ví dụ mô hình:

```text
Ứng dụng muốn tạo:
  X-Display-Name: <userInput>

userInput được đưa trực tiếp vào chuỗi HTTP thô:
  "An\r\nUnexpected-Field: new-value"
```

Nếu output serializer **cho phép** các byte xuống dòng đi qua như delimiter HTTP/1.1, một giá trị bị xem như nhiều field lines.

### Tác dụng phụ có thể có

- Tạo hoặc sửa header ngoài ý muốn.
- Thay đổi redirect destination.
- Chỉnh hành vi cache hoặc cookie nếu có header bị chèn.
- Gây khác biệt cách parse giữa proxy và browser.
- Làm log hoặc telemetry hiểu sai dữ liệu.
- Trong tình huống nghiêm trọng, khiến ranh giới giữa header và body bị hiểu sai.

Điều kiện quan trọng là **một thành phần đã xử lý dữ liệu như cú pháp HTTP**, không chỉ đơn thuần nhìn thấy chuỗi ký tự `\r\n` trong một giá trị ứng dụng.

## 5. Những loại đầu vào không nên được tin

Nguồn dữ liệu có thể đến từ:

- Query parameter `?name=...`.
- Path parameter `/users/{name}`.
- Request body JSON, form hoặc multipart.
- `User-Agent`, `Referer` và custom headers.
- `Host`, `Forwarded`, `X-Forwarded-Host`.
- Giá trị cookie do client gửi.
- Tên tệp upload.
- Dữ liệu từ database đã được nhập trước đó.
- Phản hồi từ third-party service.
- Tenant display name hoặc cấu hình do admin nhập.
- Request/trace ID do caller cung cấp.
- Nội dung metadata trong message queue.

### Stored input vẫn là untrusted

Một username đã lưu trong database **không tự trở thành chuỗi hợp lệ để dùng làm HTTP header**. Nếu ứng dụng lấy nó để đưa vào `Content-Disposition` hoặc header tùy biến, phải áp validation theo ngữ cảnh header tại thời điểm xuất.

### Không chỉ kiểm request vừa đến

Một giá trị được lưu hôm qua có thể được phản chiếu vào response hôm nay. Đây là lý do cần **output-context validation** chứ không chỉ chặn ở form nhập liệu.

## 6. Ranh giới tin cậy: dữ liệu đi từ đâu tới đâu?

```mermaid
flowchart LR
    U[User input] --> A[Application]
    A --> B[Header builder / serializer]
    B --> E[Reverse proxy / CDN]
    E --> C[HTTP client / browser]
    A --> L[Logging / tracing]
    U --> D[Database]
    D --> A
```

Bộ bảo vệ cần hiện diện tại các điểm:

1. **Ingress parser:** không cho request malformed đi vào application dưới một cách hiểu khác.
2. **Application validator:** kiểm tra dữ liệu theo domain và theo đích sử dụng.
3. **HTTP serializer:** chỉ tạo field names/values hợp lệ, không viết raw header lines.
4. **Proxy/gateway:** không biến các header không hợp lệ thành raw message mơ hồ khi forward.
5. **Logs:** encode hoặc allowlist để dữ liệu không tạo các log entries giả.
6. **Test:** xác minh hành vi trên đường truyền thực qua các protocol hops.

Nếu chỉ thêm regex ở frontend, một API client ngoài browser vẫn có thể gửi input trực tiếp.

## 7. Raw CRLF và chuỗi hiển thị `\r\n` khác nhau

Ba dữ liệu sau không mặc nhiên tương đương:

```text
A. Hai ký tự in ra: \ r \ n
B. Một carriage return rồi một line feed thực
C. Sáu ký tự: % 0 D % 0 A
```

### Khi nào chúng trở thành nguy hiểm?

- Dạng **B** có thể là dấu phân cách thực nếu bị nối vào HTTP/1.1 raw header output.
- Dạng **C** chỉ trở thành CR/LF thực sau bước percent decoding phù hợp; nếu được dùng như **data** trong một URI được encode đúng, nó không tự chia header.
- Dạng **A** có thể là text bình thường, trừ khi một tầng sau chủ động diễn giải escape sequence thành điều khiển.

### Bài học quan trọng

**Không kiểm tra mỗi lần xuất hiện của chuỗi literal `"%0D%0A"` ở một điểm rồi tuyên bố đã chống CRLF injection.** Cần hiểu toàn bộ các bước decode/parse và chặn ký tự điều khiển **sau bước chuẩn hóa được phép, trước khi đưa vào header**.

## 8. Percent encoding trong URL và CRLF

Một URL có thể chứa:

```text
https://app.example.test/search?q=hello%0D%0Aworld
```

Ở dạng HTTP request target trên dây, request thông thường chứa các ký tự percent-encoded:

```http
GET /search?q=hello%0D%0Aworld HTTP/1.1
Host: app.example.test

```

### Hai lớp tách biệt

1. HTTP parser đọc request target đúng cú pháp mà không biến `%0D%0A` thành delimiters của header section.
2. Framework hoặc application có thể decode query thành một chuỗi có **CR và LF thực**.

Vấn đề chỉ nảy sinh nếu bước tiếp theo:

```text
decodedQueryValue
    -> ghép trực tiếp vào một response header line
    -> serializer không chặn CR/LF
```

### Vì sao chặn ở edge chưa chắc đủ?

Một edge chỉ lọc **raw URI** có thể không nhận ra dữ liệu biến đổi ở application. Ngược lại, application decode nhiều lần có thể nhìn thấy nội dung khác với gateway.

**Cần chính sách canonicalization và output validation nhất quán.**

## 9. Double decoding và không thống nhất giữa các tầng

Một chuỗi có thể bị percent-encode lặp:

```text
%250D%250A
```

Khi decode một lần, một phần representation có thể vẫn chứa phần trăm; nếu một tầng khác decode thêm, kết quả có thể thay đổi.

### Vấn đề thiết kế

```text
Gateway:
    decode một lần
    validate theo giá trị A

Application:
    decode thêm một lần
    tạo header từ giá trị B
```

Nếu A và B khác nhau về ký tự điều khiển hoặc dấu phân cách path, khả năng bypass xuất hiện.

### Phòng vệ

- Xác định thành phần chịu trách nhiệm decode.
- Không tự thực hiện nhiều lần decode không cần thiết.
- Validate theo **giá trị cuối sẽ dùng** và ngữ cảnh đích.
- Hạn chế những input mơ hồ theo contract.
- Dùng parser URI chuẩn, không viết decoding tùy ý.
- Test đồng thời đường qua edge và đường gọi origin trực tiếp nếu origin có thể tiếp cận.
- Không cho các bên route/authorize/cache dựa trên những biểu diễn khác nhau.

## 10. Tên field và giá trị field là hai bề mặt riêng

Một HTTP/1.1 field line có dạng khái niệm:

```text
field-name ":" OWS field-value OWS
```

**Field name** phải theo cú pháp `token` hợp lệ. **Field value** có quy tắc riêng và phụ thuộc ngữ nghĩa của từng header.

### Anti-pattern: header name do user nhập

```java
// Không tạo header name tùy ý từ query parameter.
String headerName = untrustedQueryValue;
```

Ngay cả khi giá trị header đã an toàn, việc để user quyết định tên header có thể tạo những trường mang ý nghĩa bảo mật mà API không dự kiến.

### Thực hành tốt

- Dùng **tên header cố định** đã review.
- Nếu thực sự cần lựa chọn, ánh xạ một enum/allowlist sang header names cố định.
- Validate giá trị theo schema của field cụ thể.
- Không tạo field line bằng string concatenation và `\r\n`.

**Validation cho tên field không giống validation cho value.**

## 11. Vì sao “chỉ chặn CRLF” đôi khi chưa đủ?

Ngoài CR và LF, một số control bytes hoặc ký tự có thể gây vấn đề trong môi trường cụ thể:

- NUL (`0x00`) trong parser không đúng.
- DEL (`0x7F`).
- Ký tự C0 controls khác.
- Horizontal tab trong các ngữ cảnh không mong đợi.
- Line separators Unicode khi ghi log hoặc chuyển đổi encoding.
- Dấu hai chấm, whitespace bất hợp lệ trong field name.
- Bytes bị decode sai charset.

### Phân biệt chuẩn giao thức và chính sách ứng dụng

Một số ký tự (ví dụ HTAB) có vị trí hợp lệ trong HTTP field-value theo quy tắc syntax. Nhưng một **application-specific header** như `X-Client-Label` chỉ cần `[A-Za-z0-9._-]` có thể chọn chính sách hẹp hơn.

**Không nên tự viết một bộ lọc “mọi header HTTP hợp lệ” bằng vài regex.** Việc của HTTP stack là thực thi grammar; việc của ứng dụng là **giới hạn dữ liệu được phép đặt trong một trường cụ thể**.

## 12. Whitespace trước dấu hai chấm

Trong HTTP/1.1, whitespace giữa field name và dấu hai chấm là vấn đề cú pháp đáng chú ý.

Ví dụ sai:

```text
Host : app.example.test
Content-Length : 123
```

### Vì sao nguy hiểm?

Parser A có thể cố trim whitespace, parser B từ chối; nếu các bên hiểu khác một field quan trọng, routing hoặc message framing có thể bị lệch.

### Quy tắc bảo vệ

- Sender không phát các header lines không hợp lệ.
- HTTP server/proxy cần tuân quy tắc parser hiện hành và **từ chối cú pháp không hợp lệ ở security boundary**.
- Không sửa lỗi cú pháp nguy hiểm bằng cách trim tùy ý rồi forward nguyên trạng.
- Không cho ứng dụng tự ghép header name/value có khoảng trắng quanh `:`.

Sự khác biệt parser ở đây có thể quan trọng hơn chính giá trị field.

## 13. `obs-fold`: gấp dòng header kiểu cũ

Một dạng header lịch sử có thể có dòng tiếp theo bắt đầu bằng SP hoặc HTAB:

```text
X-Description: first line
 second line
```

Đây là **obsolete line folding**, thường gọi `obs-fold` trong HTTP/1.1.

### Không nên dùng

Các sender hiện đại không được tạo obs-fold cho field lines thông thường. Recipient có những nghĩa vụ xử lý cụ thể theo HTTP parsing rules, như từ chối hoặc chuẩn hóa thành SP trong một số trường hợp, tùy vai trò.

**Chính sách phòng thủ tốt tại ranh giới không tin cậy là từ chối request có obs-fold**, tránh một hop cho phép còn hop khác xử lý khác.

### Điểm phân biệt

Một **folded line** không phải là “cho phép user đặt CRLF trong arbitrary header value”. Đừng dùng tương thích với cú pháp cũ làm lý do chấp nhận xuống dòng từ dữ liệu không tin cậy.

## 14. Header injection khác response splitting thế nào?

**Header injection** là thuật ngữ rộng: attacker khiến trường HTTP bị tạo/thay đổi ngoài dự kiến.

**HTTP response splitting** là một trường hợp nghiêm trọng hơn, khi cấu trúc response bị chia tách/misparsed thành những phần khiến recipient hiểu sai:

- Header section kết thúc ở vị trí không mong muốn.
- Body bắt đầu sớm hơn.
- Hoặc ranh giới giữa các responses có thể bị sai ở một hệ thống xử lý raw messages yếu.

### Minh họa an toàn

```text
Application muốn một header:
  X-Note: value

Dữ liệu không tin cậy lại chứa CRLF.
Nếu serializer dùng raw text, một recipient có thể
thấy một field khác hoặc điểm kết thúc headers.
```

Không phải mọi trường hợp CRLF trong một biến dữ liệu đều trở thành response splitting. Nó đòi hỏi **đường đi từ dữ liệu đó tới serialization/parsing HTTP không an toàn**.

### Tránh nhầm với HTTP status

Một response `200 OK` đã nhận qua HTTPS vẫn có thể bị tạo sai header tại ứng dụng. Ngược lại, một server library hiện đại có thể **từ chối giá trị header chứa CRLF trước khi gửi**, nên thử nghiệm không tạo ra response splitting.

## 15. Request header injection khác request smuggling

**Request header injection:** dữ liệu không tin cậy làm thay đổi các HTTP request fields, ví dụ do client tự tạo raw message sai.

**HTTP request smuggling/desynchronization:** nhiều thành phần xác định **ranh giới request** khác nhau; có thể liên quan `Content-Length`, `Transfer-Encoding`, cú pháp header hoặc protocol translation.

### Mối liên hệ

CRLF là dấu phân cách của HTTP/1.1, nên parser leniency hoặc CRLF được chèn vào raw message có thể góp phần tạo trạng thái ambiguous.

Nhưng:

- Không phải mọi `%0D%0A` đều là request smuggling.
- Không phải mọi lỗi `Content-Length` đều xuất phát từ CRLF injection.
- Một header value không hợp lệ chưa chắc tạo request thứ hai.
- Dùng `HttpClient` chuẩn không tương đương viết raw HTTP bytes.

### Phòng vệ chung

**Một HTTP message chỉ được diễn giải một cách nhất quán ở mọi hop**, có giới hạn, và không forward những bytes mà parser không thể xác định ranh giới an toàn.

## 16. Response header `Location`: điểm chèn dữ liệu phổ biến

Một endpoint muốn điều hướng sau đăng nhập:

```http
HTTP/1.1 303 See Other
Location: /dashboard
```

Nếu code dùng một tham số `next` chưa kiểm tra:

```java
// Anti-pattern khái niệm, KHÔNG sử dụng:
String location = requestParameterNext;
responseHeaderRaw = "Location: " + location + "\r\n";
```

bạn phải đối mặt đồng thời với:

1. **Open redirect:** `next` có thể dẫn tới host khác.
2. **Header injection:** nếu một serializer thô chấp nhận control characters.
3. **Credential leakage:** redirect sang host khác có thể làm lộ dữ liệu hoặc bị lạm dụng trong workflow xác thực.

### Thiết kế đúng

Không cho client truyền một dòng `Location` tự do. Chọn một route hợp lệ từ allowlist:

```text
next = "dashboard" -> Location: /dashboard
next = "lessons"   -> Location: /lessons
next = otherwise   -> reject
```

### Không chỉ thay CRLF bằng chuỗi rỗng

Nếu bạn “lọc CRLF” nhưng chấp nhận một URL `https://attacker.test` không mong muốn, nguy cơ open redirect vẫn còn. **Validation phải theo ngữ nghĩa của Location**, không chỉ theo syntax.

## 17. `Set-Cookie`: trường có ngữ nghĩa bảo mật riêng

Một response:

```http
Set-Cookie: __Host-session=<opaque>; Secure; HttpOnly; Path=/; SameSite=Lax
```

Nếu cookie value/name được ghép từ dữ liệu không tin cậy vào raw header, có nguy cơ:

- Tạo cookie/value không hợp lệ.
- Cấu hình `Domain`/`Path` ngoài ý muốn.
- Mất `Secure` hoặc `HttpOnly` theo logic sai.
- Header injection trong serializer yếu.
- Lộ credential khi log raw `Set-Cookie`.

### Dùng cookie API

- Tên cookie là hằng số hoặc được kiểm soát chặt.
- Session ID được tạo bằng nguồn ngẫu nhiên phù hợp, không lấy trực tiếp từ query.
- Thuộc tính `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` do server policy quyết định.
- Không xây `Set-Cookie` từ một raw string do user cung cấp.
- Không log session ID.

### Cookie flags không “chữa” CRLF injection

`HttpOnly` làm giảm việc đọc cookie qua JavaScript; `Secure` giới hạn transport; `SameSite` kiểm soát bối cảnh site. Các thuộc tính ấy **không thay thế validation của header serialization**.

## 18. `Content-Disposition` và tên file tải xuống

Một endpoint trả tệp:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="lesson.pdf"
```

Tên file có thể đến từ:

- Tên tệp upload.
- Database.
- Query parameter.
- Metadata của external storage.

### Anti-pattern

```java
// Không dùng trực tiếp dữ liệu người dùng trong header raw:
String header = "attachment; filename=\"" + userFilename + "\"";
```

Tên file có thể chứa:

- Dấu nháy.
- Backslash.
- Control characters.
- Path separators.
- Unicode/các chuỗi không phù hợp encoding header.
- Nội dung quá dài.

### Thiết kế an toàn hơn

- Sinh tên file server-side từ ID đã kiểm tra.
- Nếu phải giữ tên file gốc, dùng **Content-Disposition builder** được duy trì, hỗ trợ chuẩn mã hóa tên file.
- Áp giới hạn ký tự/độ dài cho tên.
- Tránh đưa đường dẫn filesystem vào header.
- Đặt `Content-Type` và cache policy đúng.
- Không cho user thay đổi toàn bộ syntax của `Content-Disposition`.

**Chặn CRLF là điều kiện cần, nhưng chưa xử lý hết việc escape/quote tên file.**

## 19. Header tùy biến và dữ liệu hiển thị

Ví dụ ứng dụng muốn phản hồi:

```http
X-Display-Label: lesson-42
```

Một cách đơn giản:

- Trường cố định: `X-Display-Label`.
- Value theo alphabet được kiểm soát: chữ cái, chữ số, dấu chấm, gạch dưới và gạch ngang.
- Độ dài tối đa rõ.
- Reject mọi giá trị ngoài quy tắc; không tự trim để “sửa” input nguy hiểm.

Ví dụ policy:

```text
Allowed: [A-Za-z0-9._-]{1,64}
Rejected: CR, LF, NUL, HTAB, Unicode không thuộc alphabet,
          khoảng trắng, giá trị rỗng, quá 64 ký tự
```

Đây là một **policy ứng dụng hẹp**, không phải grammar tổng quát của tất cả HTTP header values.

## 20. CORS headers là output cần kiểm soát

Một API có thể trả:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

Nếu server tự ghép giá trị từ `Origin` của request vào response mà không kiểm tra, có hai vấn đề:

1. **CORS policy quá rộng:** một origin không được phép có thể được chấp nhận.
2. **Header syntax/output injection:** khi code dùng raw header serializer không an toàn.

### Cách làm phù hợp

- Parse và so origin với allowlist được quản trị.
- Chỉ trả `Access-Control-Allow-Origin` cho origin được phép theo contract.
- Không coi `Origin` do caller gửi là bằng chứng caller đáng tin.
- Không phản chiếu raw string vào field line tự tạo.
- Đặt `Vary: Origin` khi response thực sự thay đổi theo Origin và caching cần phân biệt.

**CORS không phải authorization server-side**, và kiểm soát CRLF không thay thế việc chỉ cho phép những origin đúng.

## 21. Cache headers và response splitting

Những field quan trọng như:

```http
Cache-Control: private, no-store
Vary: Accept-Language
ETag: "lesson-42-v3"
```

có ngữ nghĩa với browser/proxy cache.

Nếu dữ liệu không tin cậy điều khiển raw response headers, một cache có thể nhìn thấy chỉ thị khác với ý định application, tạo nguy cơ:

- Cache nội dung cá nhân hóa sai.
- Cache poisoning nếu giá trị được dùng trong cache key/response metadata không đúng.
- Phục vụ representation của user/tenant này cho người khác khi cache isolation sai.

### Không suy rằng mọi CRLF sẽ dẫn đến cache poisoning

Để có lỗi cache thực sự còn phụ thuộc:

- Hệ thống có shared cache không.
- Cache key và policy thế nào.
- Header được serializer/recipient chấp nhận hay từ chối.
- Có dữ liệu cá nhân hóa và quyền truy cập không.

Vì vậy phải test **đường đi thực tế qua CDN/gateway/cache**, không chỉ kiểm một đơn vị string.

## 22. `Host` và `:authority` không phải giá trị để tin tùy ý

Client có thể gửi HTTP/1.1:

```http
GET / HTTP/1.1
Host: app.example.test
```

Trong HTTP/2/HTTP/3, `:authority` đóng vai trò liên quan tới request target/authority.

### Các rủi ro cần phân biệt

- **Host header injection:** một giá trị host không đáng tin được dùng để tạo redirect, email link, canonical URL hoặc route không đúng.
- **CRLF injection:** dấu phân cách được đưa vào header text không an toàn.
- **Routing mismatch:** CDN/gateway và origin hiểu host khác nhau.

### Thiết kế

- Validate host/authority tại entry point.
- Dùng canonical hostname hoặc allowlist cho URL generation.
- Không tin `X-Forwarded-Host` ngoài trusted proxy boundary.
- Không tự build header lines từ `Host`.
- Kiểm tra SNI, TLS certificate name và HTTP authority phù hợp theo kiến trúc.

**Một host string không chứa CRLF vẫn có thể không được phép.** Bảo mật cần syntax **và** authorization/routing policy.

## 23. `Forwarded` và `X-Forwarded-*` trong nhiều tầng proxy

Ví dụ proxy có thể thêm:

```http
Forwarded: for=192.0.2.20;proto=https;host=app.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
```

### Hai nguồn rủi ro

1. Client Internet có thể tự gửi các header này nếu entry proxy không strip/overwrite.
2. Một proxy tự ghép giá trị từ input không tin cậy vào header text có thể tạo field values sai cú pháp.

### Nguyên tắc

- Xác định **trusted proxy list/hop count**.
- Loại bỏ header forwarded do nguồn không tin cậy khai.
- Proxy được tin cậy tạo lại giá trị theo schema hợp lệ.
- Application không suy scheme/canonical URL chỉ từ một raw string.
- Bảo vệ IP và thông tin người dùng trong log.
- Không để parser của proxy và origin bất đồng về ranh giới header.

## 24. `X-Request-ID` và trace metadata

Một request ID hữu ích:

```http
X-Request-ID: 79b2182a-6bdc-4de0-8890-4b1685309a9f
```

Nhưng nếu dùng giá trị ID do client tự gửi làm raw log prefix hoặc echo vào response header, attacker có thể thử ký tự điều khiển.

### Thiết kế an toàn

- Tạo correlation ID ở ranh giới tin cậy, hoặc validate input theo grammar cố định.
- Giới hạn độ dài.
- Không chấp nhận CR/LF/control chars.
- Không dùng ID làm bằng chứng authentication.
- Không đặt email, token hoặc PII trong ID.
- Dùng structured logging encoding.

### Tracing baggage

Baggage/trace attributes có thể đi qua nhiều service. Đừng cho untrusted input chứa newline hoặc token tự động trở thành giá trị header/log ở mọi hop.

## 25. Log injection không giống HTTP header injection

Một attacker có thể cung cấp `User-Agent` hoặc một query chứa xuống dòng. Nếu ứng dụng ghi:

```java
// Anti-pattern ghi log bằng nối chuỗi không escape:
logLine = "client=" + userAgent + " status=200";
```

thì CR/LF trong user-controlled text có thể tạo dòng log giả trong hệ thống text logging.

### Khác biệt

| Loại | Ranh giới bị sai | Đối tượng chịu ảnh hưởng |
| --- | --- | --- |
| Header injection | HTTP field line | Client, proxy, gateway |
| Response splitting | HTTP response boundary | HTTP recipient/cache |
| Request smuggling | HTTP request boundary giữa các parsers | Proxy/origin |
| Log injection/forging | Log record boundary | Analyst, SIEM, audit |
| HTML injection/XSS | HTML/DOM parser | Browser script/security |

### Phòng vệ log

- Ghi JSON/structured logs.
- Dùng encoder của logging library.
- Dùng route template, không raw URL.
- Không ghi `Authorization`, `Cookie` hoặc raw request.
- Giới hạn length của untrusted attributes.
- Có thể thay control characters bằng biểu diễn escape **tại log sink**, không dùng bản log đã escape làm dữ liệu HTTP header.

## 26. CRLF hợp lệ trong body có cần bị cấm?

**Không.** Nội dung người dùng có thể chứa xuống dòng hoàn toàn hợp lệ.

Ví dụ JSON:

```json
{
  "message": "Dòng một\nDòng hai"
}
```

Sau khi parser JSON giải mã escape sequence, giá trị `message` chứa newline. Điều này phù hợp nếu schema cho phép ghi chú nhiều dòng.

### Nguyên tắc *context-sensitive validation*

- **Trong body:** CRLF có thể là dữ liệu hợp lệ.
- **Trong plain text file:** xuống dòng là nội dung bình thường.
- **Trong header value hẹp:** từ chối CR/LF khi không thuộc grammar được phép.
- **Trong URL query:** percent-encode theo ngữ cảnh URI; không chuyển thẳng decoded value vào raw header.
- **Trong log:** encode đúng để không tạo record giả.
- **Trong HTML:** escape/encode theo HTML context, không dùng “lọc CRLF” để chống XSS.

Một bộ lọc xóa mọi newline trên toàn ứng dụng vừa làm hỏng dữ liệu vừa **không giải quyết đầy đủ** các rủi ro parser khác.

## 27. Không dùng `replace("\r", "").replace("\n", "")` như giải pháp duy nhất

Một workaround thường gặp:

```java
// Không khuyến nghị làm biện pháp duy nhất:
String cleaned = value.replace("\r", "").replace("\n", "");
```

### Vì sao chưa đủ?

- Có thể vô tình biến hai phần input thành một giá trị khác, có ý nghĩa nghiệp vụ mới.
- Không kiểm tra ký tự điều khiển khác.
- Không kiểm tra độ dài hoặc type.
- Không kiểm tra semantic của Location/Origin/filename.
- Có thể bỏ qua các bước decode sau đó.
- Không bảo đảm HTTP serializer đã bảo vệ mọi trường hợp.
- Có thể làm khó điều tra vì input bị “chữa” thay vì bị từ chối rõ ràng.

### Khi nào chuẩn hóa là hợp lệ?

Nếu field là **văn bản hiển thị nhiều dòng**, bạn có thể chuẩn hóa line endings ở **tầng dữ liệu** theo contract. Nhưng khi đưa vào header đích, phải chuyển sang một representation được phép bởi field đó, chứ không tự ý ghép raw text.

### Chính sách an toàn cho custom header

Dùng allowlist ký tự/độ dài và **reject** mọi giá trị không đạt. Với các field có cú pháp phức tạp, dùng builder/serializer được duy trì.

## 28. HTTP/2: header không được phân cách bằng CRLF như HTTP/1.1

HTTP/2 dùng:

- Binary framing.
- HEADERS frames.
- Pseudo-headers (`:method`, `:scheme`, `:authority`, `:path`).
- HPACK header compression.
- DATA frames cho content.

Không có HTTP/1.1-style start-line và các field lines CRLF được gửi nguyên như trong text examples.

### Nhưng vẫn có field validity rules

- Header field names phải lowercase theo HTTP/2.
- Pseudo-headers có vị trí/số lượng/quy tắc riêng.
- Các header connection-specific của HTTP/1.1 không được xuất tùy ý.
- Giá trị có CR, LF hoặc NUL trái quy tắc là vấn đề message malformed.
- Header size/count và decode budget vẫn cần kiểm soát.

### Nguy cơ khi chuyển đổi

```text
Browser -- HTTP/2 --> Gateway -- HTTP/1.1 --> Origin
```

Gateway phải tạo **HTTP/1.1 message hợp lệ** từ representation HTTP/2 đã được kiểm tra, không biến một giá trị field sai thành raw CRLF delimiters.

## 29. HTTP/3: QUIC không loại bỏ nhu cầu kiểm tra fields

HTTP/3 dùng QUIC và cơ chế QPACK cho field sections. Nó không truyền HTTP/1.1 CRLF-delimited field lines như một byte stream nguyên trạng.

Dù vậy:

- Giá trị field vẫn phải tuân semantics/syntax HTTP.
- Pseudo-header và các connection-specific fields có ràng buộc.
- Header section sau QPACK decoding có thể lớn dù encoded bytes nhỏ.
- Proxy chuyển HTTP/3 → HTTP/1.1 phải serialize theo chuẩn và reject invalid fields.
- Ứng dụng có thể vẫn dùng dữ liệu client trong response `Location`/`Set-Cookie` không an toàn nếu không validate.
- TLS bảo vệ transport không làm dữ liệu user trở thành cú pháp hợp lệ.

### Điều cần tránh

Sai:

```text
HTTP/3 là binary + encrypted => không thể có header injection.
```

Đúng:

```text
HTTP/3 không dùng CRLF để phân cách fields trên dây,
nhưng HTTP field values và HTTP/1.1 translation vẫn cần
được kiểm tra, và app output vẫn có thể sai.
```

## 30. HTTP/2/3 → HTTP/1.1 translation và parser differential

Một hệ thống nhiều tầng có thể:

```mermaid
flowchart LR
    C[Browser H2/H3] --> E[CDN edge]
    E --> G[Gateway H1.1]
    G --> A[Application H1.1]
```

Các điểm cần kiểm soát:

1. Không chuyển pseudo-headers thành raw text không hợp lệ.
2. Validate `:authority`/`Host` và routing.
3. Loại bỏ prohibited connection-specific fields.
4. Không tạo duplicate framing fields gây mơ hồ.
5. Reject giá trị chứa CR/LF/NUL trái protocol.
6. Re-serialize `Content-Length` và transfer coding đúng quy tắc.
7. Đặt giới hạn header count/decoded header bytes.
8. Xử lý trailers theo protocol.
9. Không forward một request parser đã xác định là malformed.
10. Test trên chính chuỗi proxy/gateway/origin thật của hệ thống.

**CRLF injection là một ví dụ của rủi ro lớn hơn: khác biệt cách các tầng phân tích thông điệp.**

## 31. `Content-Length`, `Transfer-Encoding` và message framing

HTTP/1.1 có các cơ chế framing liên quan:

```http
Content-Length: 123
```

và:

```http
Transfer-Encoding: chunked
```

Nếu một request có **chỉ thị độ dài mâu thuẫn**, hoặc proxy và origin hiểu chúng khác nhau, có thể tạo request desynchronization.

### Vai trò của CRLF

CRLF xác định ranh giới **field lines và header section**, còn `Content-Length`/`Transfer-Encoding` xác định cách đọc **content bytes**. Một lỗi có thể kéo theo lỗi khác khi parser xử lý cấu trúc mơ hồ.

### Chính sách phòng thủ

- Không chấp nhận header names/values malformed.
- Reject conflicting length fields.
- Đặt chính sách chặt cho trường hợp `Transfer-Encoding` và `Content-Length` cùng hiện diện.
- Không tự sửa framing bằng text splitting.
- Không reuse connection khi parser đã mất đồng bộ.
- Cập nhật HTTP server/proxy và kiểm thử integration.

Đây là phần **phòng vệ khái niệm**, không cần tự tạo raw payload request smuggling.

## 32. Vì sao HTTPS không chống CRLF injection?

Kết nối HTTPS bảo vệ request/response **trên chặng TLS**:

```text
Client --TLS--> Gateway --TLS/HTTP--> Application
```

Nhưng nếu application hợp lệ tự tạo một header sai bằng dữ liệu không tin cậy, TLS sẽ **mã hóa và truyền đúng những bytes sai ấy** trên chặng sau.

### Phân biệt hai loại kiểm soát

| Câu hỏi | Cơ chế chủ yếu |
| --- | --- |
| Bytes có bị sửa trên đường truyền không? | TLS integrity |
| Endpoint có đúng host không? | TLS certificate/hostname verification |
| Dữ liệu vào header có hợp lệ không? | Parser/serializer và validation |
| Caller có quyền truy cập không? | Authentication/authorization |
| Response có cache an toàn không? | Cache-Control/cache key |
| Log có bị giả record không? | Structured logging/output encoding |

**Transport security không thay validation của application output.**

## 33. HSTS, cookie flags và CSP cũng không thay header validation

- **HSTS:** Giúp user agent đã biết host dùng HTTPS, không phân tích value của `Location` hay `X-Note`.
- **`Secure` cookie:** Quy định cookie được gửi qua secure transport, không bảo đảm một `Set-Cookie` raw string được tạo đúng.
- **`HttpOnly`:** Giảm JavaScript đọc cookie, không chặn raw response header splitting.
- **`SameSite`:** Liên quan bối cảnh gửi cookie, không phải syntax filter.
- **CSP:** Giới hạn nguồn nội dung/trình duyệt theo policy, không thay HTTP serializer.
- **CORS:** Browser cross-origin access policy, không phải bộ lọc ký tự điều khiển.

Một hệ thống có đầy đủ các headers bảo mật vẫn cần **không cho dữ liệu người dùng phá cấu trúc header**.

## 34. Java: helper kiểm tra custom header value

Nếu `X-Client-Label` theo hợp đồng chỉ chấp nhận chữ ASCII và vài dấu, có thể dùng helper:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class SafeHeaderLabel {
    private static final Pattern LABEL =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private SafeHeaderLabel() {}

    public static String requireValid(String candidate) {
        Objects.requireNonNull(candidate, "candidate");

        if (!LABEL.matcher(candidate).matches()) {
            throw new IllegalArgumentException(
                "Invalid X-Client-Label value");
        }
        return candidate;
    }

    public static void main(String[] args) {
        System.out.println(requireValid("lesson-42"));

        // Các ví dụ dưới đây phải bị từ chối:
        // requireValid("line1\r\nline2");
        // requireValid("line1\nline2");
        // requireValid("label\twith-tab");
        // requireValid("label with spaces");
    }
}
```

### Điểm an toàn

- Có **tên field cố định** và grammar value cụ thể.
- Reject CR/LF/control characters vì không thuộc allowlist.
- Không in trực tiếp input lỗi vào exception message.
- Giới hạn độ dài.
- Không tự động bỏ ký tự và tiếp tục.

### Giới hạn

Nếu header cần biểu diễn giá trị Unicode hoặc syntax phức tạp (ví dụ tên file), helper này **không phù hợp**. Khi đó dùng định dạng/encoding/builder chuẩn cho đúng header thay vì mở rộng regex tùy tiện.

## 35. Java `HttpClient`: không tự ghi raw HTTP header lines

Ví dụ Java 11+:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;

public class ValidatedHeaderClient {
    static HttpRequest buildRequest(
            URI target, String clientLabel) {

        if (!"https".equalsIgnoreCase(target.getScheme())) {
            throw new IllegalArgumentException(
                "HTTPS required");
        }
        if (!Set.of("api.example.test")
                .contains(target.getHost())) {
            throw new IllegalArgumentException(
                "Unapproved destination");
        }
        if (target.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Credentials in URI are forbidden");
        }

        String safeLabel =
            SafeHeaderLabel.requireValid(clientLabel);

        return HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("X-Client-Label", safeLabel)
            .GET()
            .build();
    }

    public static void main(String[] args) {
        HttpRequest request = buildRequest(
            URI.create(
                "https://api.example.test/lessons/42"),
            "lesson-42"
        );

        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        // Ví dụ chỉ dựng HttpRequest; không thực sự gửi.
        System.out.println("Method: " + request.method());

        // Dùng client.send(...) khi có server test thật,
        // đồng thời kiểm tra TLS/redirect/auth policy.
    }
}
```

### Vì sao dùng API cấp cao?

`HttpRequest.Builder.header` giúp thư viện chịu trách nhiệm serialization và validation các thành phần header phù hợp. Không có đoạn nào tự nối:

```java
// Anti-pattern:
"X-Client-Label: " + untrustedText + "\r\n"
```

### Cần nhớ

- API thư viện không thay **allowlist semantic** của ứng dụng.
- `HttpClient` có thể ném `IllegalArgumentException` cho field name/value không hợp lệ.
- Header `Authorization` vẫn cần chống lộ log và kiểm tra target/redirect.
- Không tắt TLS peer verification để gửi request “cho thành công”.
- `example.test` là hostname minh họa, không ngụ ý có API thực.

## 36. Java `HttpServer`: header do server kiểm soát

Mẫu Java SE dành cho **localhost test**:

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class SafeResponseHeaderDemo {
    private static final Map<String, String> ROUTES =
        Map.of(
            "dashboard", "/dashboard",
            "lessons", "/lessons"
        );

    static void handle(HttpExchange exchange)
            throws IOException {

        String key = exchange.getRequestURI().getRawQuery();
        // Ví dụ chỉ chấp nhận raw query là một token cố định.
        // Không gộp parser query không kiểm soát vào đây.
        String destination = ROUTES.get(key);

        if (destination == null) {
            sendProblem(exchange, 400, "Invalid redirect choice");
            return;
        }

        Headers response = exchange.getResponseHeaders();
        response.set("Location", destination);
        response.set("Cache-Control", "no-store");
        response.set("X-Request-ID", UUID.randomUUID().toString());

        // 303: điều hướng client sang resource tương ứng.
        exchange.sendResponseHeaders(303, -1);
        exchange.close();
    }

    static void sendProblem(
            HttpExchange exchange, int status, String title)
            throws IOException {

        byte[] body = (
            "{\"title\":\"" + title + "\",\"status\":" +
            status + "}"
        ).getBytes(StandardCharsets.UTF_8);

        // title ở demo là hằng số do server chọn.
        // Không ghép input user vào JSON hoặc header.
        exchange.getResponseHeaders().set(
            "Content-Type",
            "application/problem+json; charset=utf-8");
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store");

        exchange.sendResponseHeaders(status, body.length);
        try (var out = exchange.getResponseBody()) {
            out.write(body);
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext(
            "/choose", SafeResponseHeaderDemo::handle);
        server.start();

        System.out.println(
            "Demo only: http://127.0.0.1:8080/choose?dashboard");
    }
}
```

### Cách đọc ví dụ

- `ROUTES` là allowlist hằng số.
- `Location` luôn là route tương đối do server chọn.
- Không có raw header concatenation.
- `X-Request-ID` được server tạo.
- Error title là hằng số; không phản chiếu raw query.
- Java `HttpServer` phụ thuộc HTTP parser implementation bên dưới; không chứng minh mọi malformed message sẽ vào handler.
- Server chỉ ở **loopback HTTP demo**, không có auth/TLS; không đưa công khai lên Internet hoặc gửi credential thật.
- Parser query ở ví dụ rất đơn giản để làm rõ allowlist, không phải mẫu xử lý URL query tổng quát.
- Trong production cần framework/gateway có giới hạn header bytes/count/timeouts và serializer chuẩn.

## 37. Java test: từ chối CR, LF, CRLF và ký tự điều khiển

Có thể viết unit test thuần Java, **không cần gửi raw traffic tới một website**.

```java
public final class HeaderLabelTests {
    private static void accept(String value) {
        SafeHeaderLabel.requireValid(value);
    }

    private static void reject(String value) {
        try {
            SafeHeaderLabel.requireValid(value);
            throw new AssertionError(
                "Expected rejection");
        } catch (IllegalArgumentException expected) {
            // PASS: input không hợp lệ bị từ chối.
        }
    }

    public static void main(String[] args) {
        accept("lesson-42");
        accept("request_123");

        reject("");
        reject("a\r\nb");
        reject("a\rb");
        reject("a\nb");
        reject("a\tb");
        reject("a\u0000b");
        reject("a b");
        reject("a".repeat(65));

        System.out.println("Header label validation passed.");
    }
}
```

### Kỳ vọng

- Giá trị hợp lệ đi qua helper.
- Giá trị không đạt bị từ chối.
- Không có request gửi lên mạng.
- Test không cần chứa exploit payload thật hoặc credential.

### Test thêm ở integration layer

Thư viện HTTP/server có thể từ chối giá trị invalid **trước khi code handler chạy**. Do đó unit test và integration test đo những tầng khác nhau.

## 38. Test percent-decoded values trước khi đưa vào header

Ví dụ xử lý một query value:

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public final class QueryToHeaderPolicy {
    static String validatedLabel(String encodedValue) {
        // URLDecoder áp quy tắc application/x-www-form-urlencoded.
        // Chỉ dùng khi input đúng ngữ cảnh form/query mà API này xử lý.
        String decoded = URLDecoder.decode(
            encodedValue,
            StandardCharsets.UTF_8
        );

        return SafeHeaderLabel.requireValid(decoded);
    }

    public static void main(String[] args) {
        System.out.println(validatedLabel("lesson-42"));

        try {
            validatedLabel("hello%0D%0Aworld");
            throw new AssertionError("Must reject");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                "Decoded control characters rejected");
        }
    }
}
```

### Những lưu ý quan trọng

- `URLDecoder` được thiết kế theo quy tắc form encoding: `+` có nghĩa space; không dùng thay universal URI path decoder.
- Trong framework thật, query parameter thường **đã được decode**. Không decode lần hai.
- Validate **giá trị sẽ được dùng** trước khi đưa vào header.
- Không log raw URL/query đã chứa dữ liệu bí mật.
- Percent-encoded CRLF trong URL không tự làm hỏng HTTP framing; vấn đề là bước application dùng sai **giá trị sau decode**.

## 39. Framework và header API: xác minh, không mặc định tin

Một vài hướng thiết kế khi dùng Java web frameworks:

- `ResponseEntity` / `HttpHeaders` của Spring.
- Jakarta Servlet `HttpServletResponse.setHeader`.
- JAX-RS `Response.ResponseBuilder`.
- Netty/Vert.x hoặc các HTTP frameworks khác.
- Java `HttpClient`.
- Reverse proxy/gateway đã được duy trì.

### Các câu hỏi cần xác minh

1. Header names/values có bị kiểm tra CR/LF/NUL không?
2. Request parser có reject malformed headers không?
3. `Location` builder có kiểm soát scheme/host không?
4. Cookie builder xử lý escaping và flags thế nào?
5. Có route nào tự ghi raw HTTP bytes vào socket không?
6. Framework có normalization âm thầm ở các phiên bản cũ không?
7. Proxy có biến đổi/rewrite headers không?
8. HTTP/2 → HTTP/1.1 translation có reject invalid fields không?
9. Có log raw user input khi validation fail không?
10. Có test sau mỗi lần nâng cấp runtime/framework/proxy không?

### Không nên nói “framework tự an toàn nên khỏi validate”

Ngay cả nếu framework chặn CRLF ở header serialization, code vẫn có thể tạo **open redirect, CORS policy sai, cookie scope sai hoặc cache poisoning** do giá trị hợp lệ về cú pháp nhưng sai ngữ nghĩa.

## 40. Reverse proxy/CDN: “một parser đúng” chưa đủ

Kiến trúc ví dụ:

```mermaid
flowchart LR
    C[Client] -- "HTTP/2 hoặc HTTP/3" --> E[CDN]
    E -- "HTTP/1.1" --> G[Gateway]
    G -- "HTTP/1.1" --> A[App]
    E --> EL[(Edge log)]
    G --> GL[(Gateway log)]
```

### Những chính sách tối thiểu

- Duy trì phiên bản proxy/server có bản vá security.
- Từ chối malformed header names/values.
- Đặt giới hạn total header bytes/count.
- Không cho input không tin cậy được biến thành raw `Location`/`Set-Cookie`.
- Chuẩn hóa `Host`/`Forwarded` theo trusted proxy policy.
- Không forward framing ambiguous.
- Kiểm tra cùng đường đi HTTP/1.1, HTTP/2 và HTTP/3.
- Không log raw malformed request chứa token/PII.
- Giám sát parser errors và upstream invalid responses.

### NGINX/Envoy/HAProxy không có một syntax chung

Không sao chép một directive tùy tiện giữa các proxy. Phải xem **phiên bản, module, mode HTTP, các cơ chế rewrite/header manipulation** và test response thực tế.

Một reverse proxy có thể bảo vệ nhiều lỗi nhập đầu vào, nhưng **không thể tự xác nhận semantics của một header value do application tạo** nếu thiếu chính sách tương ứng.

## 41. Status code và lỗi phù hợp

CRLF injection không có một status code chuyên biệt. Tùy thời điểm phát hiện, các kết quả có thể khác nhau.

| Trường hợp | Kết quả có thể phù hợp |
| --- | --- |
| Request header field không hợp lệ cú pháp | `400 Bad Request` |
| Request header fields quá lớn | `431 Request Header Fields Too Large` |
| Request target quá dài | `414 URI Too Long` |
| Input application không đạt schema của field | `400` hoặc `422` theo API contract |
| Caller cố điều hướng tới target không cho phép | `400`/`403` theo policy |
| Server application cố tạo response header không hợp lệ | Lỗi server/exception cần xử lý; không phản chiếu raw value |
| Reverse proxy nhận upstream response malformed | Có thể trả `502 Bad Gateway` theo implementation |
| Parser không thể phục hồi trạng thái framing | Có thể đóng connection/reset stream, không luôn có HTTP response |

### Phân biệt `400` và `500`

Nếu client gửi một request malformed, `400` phù hợp hơn. Nếu server nhận một request hợp lệ rồi **tự sinh response không hợp lệ** vì bug, đó thường là lỗi **phía server** cần sửa; không nên đổ hoàn toàn trách nhiệm lên client.

### Phản hồi lỗi an toàn

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Invalid header-related input","status":400}
```

Không echo raw CRLF/query/token vào error response hoặc logs.

## 42. Hành vi khi gặp malformed headers

Khi parser gặp request headers sai cú pháp, nguyên tắc là **không xử lý theo một cách hiểu mơ hồ**.

### Server và proxy cần cân nhắc

- Reject sớm theo HTTP protocol.
- Không cho thông điệp malformed tới business handler.
- Không forward raw bytes sang upstream khác sau khi “sửa một phần”.
- Không cố giữ reusable connection nếu framing đã không còn tin cậy.
- Giới hạn bytes/time nhận headers.
- Trả status lỗi gọn nếu còn có thể tạo response hợp lệ.
- Log thông tin lỗi đã sanitize.
- Test các parser behaviors được framework cam kết.

### Không bỏ qua mọi ký tự không hợp lệ

Một parser quá “khoan dung” có thể giúp tương thích client cũ nhưng tạo chênh lệch với tầng phía trước/sau. **Tính nhất quán giữa các recipients quan trọng hơn việc cố xử lý mọi malformed request.**

## 43. Dữ liệu bị biến đổi qua nhiều lớp encoding

Một string có thể trải qua:

```text
Input của người dùng
  -> JSON escaping
  -> HTTP body
  -> JSON parsing
  -> URL percent decoding
  -> header construction
  -> HTTP serialization
  -> gateway forwarding
```

### Mỗi lớp có grammar khác nhau

- JSON string escape: `\r`/`\n` có thể là nội dung.
- URI query: `%0D%0A` là percent encoding.
- HTTP/1.1 headers: CRLF có vai trò cấu trúc.
- HTML: `<`/`>` cần HTML-context escaping.
- Log: newline có thể kết thúc record.
- SQL: dùng parameterization, không “lọc CRLF”.

### Kết luận

**Escape theo đúng ngữ cảnh đầu ra và validate theo hợp đồng của field.** Một chuỗi đã được JSON-escaped không mặc nhiên an toàn để đưa vào HTTP header, và một chuỗi đã URL-encoded không mặc nhiên an toàn cho HTML.

## 44. Mô hình kiểm soát an toàn theo thứ tự

```mermaid
flowchart TD
    A[Untrusted input] --> B[Parse bằng thư viện chuẩn]
    B --> C[Decode/normalize đúng một chính sách]
    C --> D{Schema và độ dài đạt?}
    D -- Không --> X[400/422 sanitized error]
    D -- Có --> E{Header đích có cần input này?}
    E -- Không --> F[Giữ trong body/data context]
    E -- Có --> G[Validate theo field-specific grammar]
    G -- Không --> X
    G -- Có --> H[HTTP header builder/serializer]
    H --> I[Proxy/gateway kiểm tra field validity]
    I --> J[Client nhận message hợp lệ]
```

### Thứ tự quan trọng

1. Parse request bằng HTTP stack.
2. Decode/normalize theo contract (không lặp tùy tiện).
3. Validate type, độ dài, ký tự và business semantics.
4. Nếu xuất header, dùng field-specific grammar/allowlist.
5. Dùng API HTTP builder; không raw concatenation.
6. Validate protocol translation ở proxy.
7. Test serialization end-to-end.
8. Log mã lỗi/route template, không raw input.

## 45. Threat model cho website học tập

Một hệ thống giả định có:

- Trang đăng nhập và chuyển hướng tới `/dashboard`.
- API trả file bài giảng với `Content-Disposition`.
- Trang hồ sơ hiển thị tên học viên trong header tùy biến phục vụ debug.
- Gateway gắn `X-Request-ID`.
- CDN cache một số lesson responses.
- Hệ thống log/tracing tập trung.

### Tài sản

- Session cookie.
- Access tokens.
- URL liên kết riêng.
- Tài liệu bài học chưa công bố.
- Quyền truy cập tài khoản/tenant.
- Tính toàn vẹn của HTTP response và audit logs.

### Những điểm cần đánh giá

| Nơi | Giá trị không tin cậy | Hậu quả tiềm ẩn | Phòng vệ |
| --- | --- | --- | --- |
| Login redirect | `next` | Open redirect/header injection | Target allowlist và builder |
| Download response | Filename từ DB | Header syntax sai | Content-Disposition builder |
| Cookie issuance | Session metadata | Cookie scope sai | Cookie API và policy cố định |
| CORS | Origin do client gửi | Origin reflection rộng | Allowlist và CORS middleware |
| Gateway | Forwarded headers | Routing/scheme spoof | Trusted proxy filter |
| Proxy translation | H2/H3 fields | H1 malformed output | Validate và reserialize |
| Access log | User-Agent, raw URL | Log forging | Structured logs/allowlist |
| Cache | User-controlled response fields | Cache policy/key sai | Fixed Cache-Control và partitioning |

### Giới hạn của TLS

Ngay cả khi client và CDN dùng TLS đúng, một response do application tạo sai headers vẫn có thể gây lỗi ở **bên nhận sau khi TLS kết thúc**. Bảo vệ giao thức cần được thực hiện bên trong ứng dụng/proxy.

## 46. Ma trận 50 tình huống kiểm thử

| Ca | Input/tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | Custom header value chỉ có ký tự allowlist | Được chấp nhận |
| T2 | Value có CR rồi LF | Bị từ chối |
| T3 | Value chỉ có CR | Bị từ chối |
| T4 | Value chỉ có LF | Bị từ chối |
| T5 | Value có NUL | Bị từ chối |
| T6 | Value có HTAB nhưng schema hẹp không cho phép | Bị từ chối |
| T7 | Header value rỗng trong field bắt buộc | Bị từ chối |
| T8 | Value vượt max length | Bị từ chối |
| T9 | Field name không theo token grammar | HTTP API/parser từ chối |
| T10 | Whitespace giữa field name và colon | HTTP/1.1 parser từ chối theo rule |
| T11 | Header line dùng obs-fold | Không forward mơ hồ; reject theo policy |
| T12 | Query chứa `%0D%0A` được decode | Validation cuối từ chối CRLF |
| T13 | Query đã decode sẵn bị decode lại | Không cho double decoding bypass |
| T14 | Literal text `\r\n` không chứa raw CRLF | Phân biệt representation |
| T15 | JSON body chứa newline hợp lệ | Không cấm vô lý nội dung body |
| T16 | Dữ liệu DB có CRLF đưa vào custom header | Validate tại output boundary |
| T17 | `Location` theo allowlist route | Chỉ redirect đúng target |
| T18 | `Location` chứa external host không cho phép | Từ chối open redirect |
| T19 | `Location` nhận giá trị chứa control chars | Reject, không phản chiếu |
| T20 | `Set-Cookie` value từ raw user text | Không ghép raw; cookie builder |
| T21 | Cookie name không hợp lệ | Reject |
| T22 | Filename có CRLF | Không phát raw Content-Disposition |
| T23 | Filename có quote/path separators | Escaping/sanitize theo file policy |
| T24 | `Access-Control-Allow-Origin` phản chiếu input | Chỉ các origin allowlisted |
| T25 | Cache-Control do user input kiểm soát | Không cho sửa cache policy |
| T26 | `Host`/`X-Forwarded-Host` giả | Trusted host/proxy validation |
| T27 | Client gửi `X-Request-ID` chứa xuống dòng | Generate/validate ID riêng |
| T28 | Log raw `User-Agent` chứa newline | JSON encoding, không giả log record |
| T29 | Error response có raw query độc hại | Sanitized problem response |
| T30 | Java `HttpRequest.Builder.header` nhận invalid value | Reject, không xuất raw CRLF |
| T31 | Java client sử dụng HTTPS host allowlist | Không gửi secret sai đích |
| T32 | HTTP/1.1 start-line malformed | Parser reject trước handler |
| T33 | HTTP/1.1 header section vượt limit | `431`/parser reject phù hợp |
| T34 | HTTP/1.1 request target quá dài | `414`/parser reject phù hợp |
| T35 | HTTP/1.1 framing mâu thuẫn | Reject, không desync |
| T36 | HTTP/2 field name uppercase | Malformed message xử lý đúng |
| T37 | HTTP/2 value có CR/LF/NUL | Reject malformed field |
| T38 | HTTP/2 pseudo-header sai thứ tự/số lượng | Reject |
| T39 | HTTP/3 QPACK decoded header lớn | Có budget, reject theo policy |
| T40 | H2/H3 → H1 translation | Không tạo raw invalid field lines |
| T41 | CDN và origin dùng parser khác | End-to-end tests không có differential |
| T42 | Invalid upstream response headers | Proxy từ chối/không gửi response sai |
| T43 | HTTP 400 error | Không lộ raw header/token |
| T44 | HSTS/TLS được bật | Không coi là thay header validation |
| T45 | `Authorization`/`Cookie` trong malformed request | Không log raw secrets |
| T46 | Response có `Content-Disposition` | Download filename an toàn |
| T47 | Unicode/newline trong tên hiển thị | Giữ dữ liệu ở body; header chỉ dùng representation được phép |
| T48 | Dữ liệu bị double decoding giữa edge/app | Không vượt validation/canonicalization |
| T49 | Proxy normalize obs-fold và origin khác cách hiểu | Reject/normalize nhất quán theo protocol |
| T50 | Framework/proxy được nâng cấp | Regression tests vẫn đạt |

### Bộ assertion gợi ý

```text
rejectsCrLfInApplicationHeaderValue()
rejectsStandaloneCrAndLf()
rejectsControlCharactersForCustomHeader()
rejectsUntrustedHeaderNames()
doesNotDoubleDecodeQueryBeforeHeader()
doesNotReflectRawNextInLocation()
doesNotExposeRawFilenameInContentDisposition()
doesNotEchoRequestIdWithoutValidation()
doesNotLogForgedNewlineRecords()
rejectsMalformedH2HeadersBeforeH1Translation()
doesNotForwardAmbiguousH1Framing()
usesSanitizedErrorsForMalformedRequests()
```

Những dòng trên là **ý tưởng kiểm thử**, không phải tên hàm có sẵn của thư viện.

## 47. Thực hành kiểm thử an toàn trên môi trường sở hữu

Bạn có thể học CRLF injection mà **không cần gửi malformed traffic tới một dịch vụ ngoài phạm vi được phép**.

### Bài thực hành 1: unit test Java

1. Xây `SafeHeaderLabel.requireValid` ở mục 34.
2. Cho giá trị `lesson-42` đi qua.
3. Cho các giá trị chứa `\r`, `\n`, `\r\n`, `\t` và NUL.
4. Xác minh chỉ giá trị hợp lệ được chấp nhận.
5. Xác minh message lỗi không chứa lại input raw.

### Bài thực hành 2: response header builder

1. Dùng `SafeResponseHeaderDemo` trên localhost.
2. Truy cập route allowlisted.
3. Xem `Location` được tạo từ bảng route cố định.
4. Gửi một lựa chọn ngoài allowlist.
5. Xác minh `400` và không xuất thêm header không mong muốn.
6. Không dùng credential thật trong demo.

### Bài thực hành 3: query decoding

1. Chạy `QueryToHeaderPolicy` ở mục 38.
2. Xác minh `hello%0D%0Aworld` bị từ chối **sau decode**.
3. Kiểm tra input có `+` để hiểu form-decoding semantics.
4. Không tự decode query đã được framework decode.
5. Không copy dữ liệu decoded vào raw header string.

### Bài thực hành 4: integration trên proxy test

1. Dùng test harness có quyền trên môi trường staging.
2. Kiểm tra parser limits và malformed header rejection theo protocol.
3. Thử đường HTTP/1.1 và HTTP/2/3 nếu hỗ trợ.
4. Xác minh edge không forward message ambiguous tới backend.
5. Xác minh error logs không chứa token và raw input.
6. Không dùng public production endpoint để thử payload gây desynchronization.

## 48. Checklist dành cho lập trình viên Java

### Khi nhận request

- [ ] HTTP parser/container được cập nhật và cấu hình chặt.
- [ ] Giới hạn request target, header count/bytes và timeout.
- [ ] Từ chối field names/values malformed.
- [ ] Không chấp nhận obs-fold mơ hồ giữa proxy/origin.
- [ ] Có một chính sách URI decoding/normalization rõ.
- [ ] Không decode query/path nhiều lần tùy tiện.
- [ ] Không tin `Host`/`Forwarded` từ nguồn không được phép.
- [ ] Không in raw malformed request vào logs.

### Khi tạo response

- [ ] Tên header là hằng số/enum có kiểm soát.
- [ ] Giá trị header được kiểm tra theo **field-specific grammar**.
- [ ] Không raw concatenate `"Header: " + value + "\r\n"`.
- [ ] `Location` được sinh từ route/host allowlist.
- [ ] `Set-Cookie` dùng cookie builder và flags đúng.
- [ ] `Content-Disposition` dùng file name builder/encoding phù hợp.
- [ ] CORS origin được allowlist, không phản chiếu tùy tiện.
- [ ] Cache policy do server kiểm soát.
- [ ] Error response không echo header/query/credential raw.

### Khi deploy qua nhiều hop

- [ ] HTTP/2/3 → HTTP/1.1 translation được kiểm thử.
- [ ] Proxy reject malformed fields và conflicting framing.
- [ ] TLS termination points được nhận diện.
- [ ] Host/authority/SNI routing nhất quán.
- [ ] Không reuse connection khi framing đã bất định.
- [ ] CDN/gateway/app dùng giới hạn header phù hợp.
- [ ] Có test sau nâng cấp proxy/runtime/library.
- [ ] Có telemetry cho parser errors mà không lộ secret.

## 49. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “CRLF chỉ là xuống dòng để trình bày.” | Trong HTTP/1.1 nó là dấu phân cách cấu trúc |
| “Có `%0D%0A` trong URL là đã có header injection.” | Chỉ là encoded text cho tới khi decode và dùng sai ngữ cảnh |
| “Tất cả dấu xuống dòng trong ứng dụng đều nguy hiểm.” | Body/text có thể chứa newline hợp lệ |
| “Xóa CR và LF khỏi mọi input là đủ.” | Cần field-specific validation, parser/serializer chuẩn |
| “Java HTTP library tự sửa mọi lỗi nghiệp vụ.” | Nó giúp syntax; redirect/cookie/CORS semantics vẫn phải review |
| “Tên header do user chọn cũng an toàn nếu value sạch.” | Header name cũng cần kiểm soát |
| “Field name có khoảng trắng trước colon vẫn ổn.” | Không hợp lệ theo HTTP/1.1 syntax |
| “obs-fold là cách chính thức để gửi multiline header hiện đại.” | Obsolete, sender không nên dùng |
| “Một CRLF trong body JSON luôn phá headers.” | Body framing tách biệt; injection cần output/parser sai |
| “Response splitting và XSS giống nhau.” | Ranh giới giao thức và HTML parser khác nhau |
| “Request smuggling chỉ là chèn CRLF.” | Có nhiều parser differential/framing causes |
| “Location chỉ cần chặn CRLF.” | Còn open redirect, scheme/host và credential forwarding |
| “Cookie có Secure thì raw Set-Cookie tùy ý vẫn an toàn.” | Cookie flags không thay serialization |
| “Content-Disposition filename là dữ liệu đáng tin.” | Tên file client/DB cần validate/encode |
| “CORS origin hợp lệ cú pháp nghĩa được phép.” | Cần allowlist theo policy |
| “Proxy tin mọi X-Forwarded-Host.” | Chỉ tin trusted proxy |
| “Trace ID có thể phản chiếu mọi giá trị client gửi.” | Cần grammar/length hoặc tạo ID nội bộ |
| “Log injection chính là header injection.” | Bị phá các ranh giới khác nhau |
| “HTTP/2 không có CRLF framing nên không cần field validation.” | Vẫn có field validity và H1 translation |
| “HTTP/3 có TLS nên không thể có header injection.” | TLS không validate application output |
| “Chỉ cần WAF ở edge, origin có thể parse khác.” | Parser consistency là bắt buộc |
| “Gateway có thể forward malformed headers rồi backend tự sửa.” | Tăng nguy cơ differential/desync |
| “Header quá dài luôn là lỗi 413.” | `431` mới chuyên cho header fields lớn |
| “Malformed upstream response là lỗi client 400.” | Có thể là upstream/server lỗi, proxy trả `502` |
| “Cứ log raw request lúc có parser error.” | Có thể lộ token và tạo log forging |
| “Bật HSTS và CSP là xong.” | Chúng giải quyết lớp bảo mật khác |
| “Dữ liệu lấy từ database là đã tin cậy.” | Cần validate tại output boundary |
| “Một integration test HTTP/1.1 là đủ cho H2/H3.” | Translation/field rules có khác biệt |
| “Sanitize bằng replace bảo đảm an toàn tuyệt đối.” | Có thể làm đổi semantics và bỏ sót điều kiện khác |
| “Thấy HTTP 200 nghĩa không có parser ambiguity.” | Phải kiểm tra toàn bộ hop và framing |

## 50. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** CR và LF có giá trị byte ASCII nào?

**Câu 2.** Trong HTTP/1.1, CRLF phân tách những thành phần nào?

**Câu 3.** Dòng trống CRLF sau các fields có ý nghĩa gì?

**Câu 4.** Vì sao dữ liệu người dùng không nên được ghép trực tiếp vào raw header line?

**Câu 5.** `%0D%0A` trong request target có tự là raw CRLF trong header section không?

**Câu 6.** Double decoding có thể tạo bất đồng thế nào giữa gateway và application?

**Câu 7.** Tại sao cần validation **sau decode** và ngay trước header output?

**Câu 8.** Field name và field value cần kiểm tra khác nhau ở đâu?

**Câu 9.** `obs-fold` là gì và nên xử lý ra sao ở security boundary?

**Câu 10.** Vì sao whitespace trước dấu `:` trong HTTP/1.1 field name nguy hiểm?

**Câu 11.** Response splitting khác header injection rộng như thế nào?

**Câu 12.** Request smuggling khác với chỉ có một custom header value không hợp lệ ở đâu?

**Câu 13.** `Location` có thể chứa rủi ro gì ngay cả khi không có CRLF?

**Câu 14.** Tại sao không tự ghép raw cookie value vào `Set-Cookie`?

**Câu 15.** Tên file trong `Content-Disposition` nên được xử lý thế nào?

**Câu 16.** `Access-Control-Allow-Origin` có nên phản chiếu mọi `Origin` không?

**Câu 17.** Một `X-Request-ID` có newline từ client nên được xử lý thế nào?

**Câu 18.** Log injection có gây ra HTTP header injection không? Phân biệt tác dụng chính.

**Câu 19.** Có cần cấm tất cả newline trong JSON body không?

**Câu 20.** Vì sao `replace("\\r","").replace("\\n","")` không đủ để đảm bảo an toàn?

**Câu 21.** HTTP/2/3 có dùng raw CRLF line delimiters như HTTP/1.1 không?

**Câu 22.** H2/H3 → H1 translation cần kiểm tra những gì?

**Câu 23.** HTTPS/TLS có tự chặn ứng dụng tạo header sai không?

**Câu 24.** Kể ba header có ngữ nghĩa bảo mật cần field-specific validation.

**Câu 25.** Vì sao Java `HttpRequest.Builder.header` hữu ích hơn raw socket concatenation?

**Câu 26.** Một request có field sai cú pháp thường nên nhận status nào nếu server trả được response?

**Câu 27.** Lỗi raw response header do server tạo có chắc là lỗi `400` của client không?

**Câu 28.** Vì sao không nên ghi raw malformed request vào log?

**Câu 29.** Khi server parser mất khả năng xác định message boundary, có nên reuse connection không?

**Câu 30.** Nêu ít nhất sáu kiểm soát để ngăn CRLF injection trên một API Java sau CDN/gateway.

### Gợi ý trả lời

1. CR là `0x0D`; LF là `0x0A`.
2. Kết thúc start-line và các header field lines theo HTTP/1.1.
3. Kết thúc header section; content bắt đầu theo message framing áp dụng.
4. CRLF không tin cậy có thể thành delimiter nếu serializer thô không kiểm tra.
5. Không; đó là percent-encoded data cho tới khi một tầng decode.
6. Hai tầng có thể dùng các biểu diễn khác, khiến validation/routing/output không nhất quán.
7. Vì ký tự điều khiển có thể chỉ xuất hiện sau khi decode; field đích có grammar riêng.
8. Field name cần token grammar và tên được phép; value cần format/length theo field.
9. Gấp dòng header kiểu cũ; sender không dùng, security boundary nên reject để tránh differential.
10. Parser khác nhau có thể trim/từ chối, gây hiểu field khác.
11. Header injection có thể tạo field sai; response splitting là sai ranh giới response/header/body nghiêm trọng hơn.
12. Smuggling cần chênh lệch cách các thành phần hiểu request boundary, không phải mọi invalid header.
13. Open redirect, đổi host/scheme, làm lộ credential, redirect loop.
14. Có thể làm sai syntax/cookie attributes và lộ session hoặc tạo header ngoài ý muốn.
15. Dùng builder/encoder phù hợp, kiểm ký tự/độ dài, ưu tiên tên file do server tạo.
16. Không; chỉ các origin nằm trong policy allowlist.
17. Reject hoặc tạo correlation ID riêng, không echo/log raw value.
18. Không tự đồng nghĩa. Log injection phá ranh giới log records; header injection phá HTTP fields.
19. Không; JSON/text có thể chứa newline hợp lệ, chỉ cấm khi chuyển sang header không phù hợp.
20. Bỏ sót controls/decoding/semantic; còn có thể thay đổi ý nghĩa dữ liệu.
21. Không; chúng dùng binary/framed representations và field validity rules riêng.
22. Pseudo-header, names/values, prohibited fields, Host/authority, framing, header limits, serialization.
23. Không; TLS bảo vệ bytes trên đường truyền, không kiểm tra business/header semantics.
24. Ví dụ `Location`, `Set-Cookie`, `Content-Disposition`, `Access-Control-Allow-Origin`.
25. Thư viện kiểm soát serialization/syntax; code còn cần semantic allowlist.
26. `400 Bad Request` khi HTTP parser còn có thể trả response.
27. Không; server sinh output sai là lỗi phía server/upstream, cần xử lý như server failure.
28. Có thể chứa credentials/control bytes/PII và tạo log forging.
29. Không nếu framing không còn tin cậy; cần đóng/reset theo protocol.
30. Ví dụ: HTTP parser chuẩn, URI normalization nhất quán, validate header name/value, Location allowlist, cookie builder, Content-Disposition builder, H2/H3 translation an toàn, proxy reject malformed fields, structured logging, regression tests.

## Ghi nhớ

- **CR = `0x0D`, LF = `0x0A`; CRLF phân cách các dòng và kết thúc header section trong HTTP/1.1.** Byte điều khiển này là cấu trúc giao thức, không phải văn bản vô hại khi nằm ở raw message boundary.
- **CRLF injection xảy ra khi dữ liệu không tin cậy được diễn giải như cú pháp HTTP**, thường do ghép chuỗi header thủ công hoặc parser/serializer yếu.
- **`%0D%0A` trong URL không tự tạo HTTP header mới.** Nguy cơ xuất hiện nếu một tầng decode thành CR/LF rồi đưa vào header không có validation.
- **Header injection, response splitting, request smuggling và log injection khác nhau** về ranh giới bị phá, dù có thể cùng liên quan ký tự điều khiển.
- **Tên header phải hợp lệ, giá trị phải theo field-specific grammar**; reject input không đạt, không chỉ xóa CR/LF rồi tiếp tục.
- **`Location`, `Set-Cookie`, `Content-Disposition`, CORS và caching headers** cần kiểm tra cả syntax và ngữ nghĩa, nhất là redirect host, cookie scope và cache policy.
- **Java nên dùng HTTP header/cookie/redirect builders** thay raw socket strings, giữ route/host allowlist và validate data tại output boundary.
- **HTTP/2 và HTTP/3 không dùng CRLF như HTTP/1.1 framing**, nhưng field validity và H2/H3 → H1 translation vẫn là ranh giới bảo mật.
- **HTTPS, HSTS, CSP, cookie flags và WAF không thay thế header validation**; chúng bảo vệ các lớp khác nhau.
- **Không log raw request bị lỗi**, vì token/PII và ký tự xuống dòng có thể làm lộ dữ liệu hoặc giả log records.
- **Giữ cách hiểu nhất quán trên mọi hop** từ CDN đến gateway và ứng dụng; không forward malformed messages hoặc reuse connection đã mất đồng bộ.

Khi gặp đầu vào dự kiến xuất hiện trong một HTTP header, hãy hỏi: **“Giá trị này đã được parse/decode đúng một lần chưa? Nó thuộc grammar của field nào? Có CR/LF/control characters hoặc đích redirect/cookie/cache ngoài policy không? Serializer nào chịu trách nhiệm tạo field? Proxy và origin có hiểu cùng một thông điệp không?”**. Trả lời đủ các câu hỏi đó giúp giữ vững ranh giới HTTP request–response và ngăn CRLF injection trở thành lỗi bảo mật thực tế.
