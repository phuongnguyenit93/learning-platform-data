# Boundary, trường biểu mẫu và từng phần nội dung multipart

Khi trình duyệt gửi một biểu mẫu có tệp đính kèm, phần **body của HTTP request** không còn chỉ là một chuỗi JSON hay một luồng byte của tệp. Nó thường là một tài liệu `multipart/form-data` gồm **nhiều phần nội dung (parts)**: mỗi part có tên trường, có thể có tên tệp, có thể công bố media type riêng và mang dữ liệu riêng. Các part được phân cách bằng một chuỗi đặc biệt gọi là **boundary**.

Nếu server không đọc đúng boundary, tất cả byte trong body có thể bị xem thành một khối không thể phân tích. Nếu nhầm `name` với `filename`, ứng dụng có thể bind sai trường hoặc tin nhầm đường dẫn do người dùng tự khai. Nếu nhầm `Content-Type` của **toàn HTTP request** với `Content-Type` của **một part**, client sẽ nhận các lỗi `400` hoặc `415` khó chẩn đoán.

Bài này thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; các chủ đề cache, redirect, content negotiation và lỗi truyền tải đều liên quan khi multipart đi qua trình duyệt, CDN, reverse proxy và ứng dụng Java.

Sau bài học, bạn có thể:

- Đọc một body `multipart/form-data` từ **request header**, qua từng delimiter, part headers và part content, đến delimiter kết thúc.
- Phân biệt **boundary parameter** với **delimiter**, **form field name** với **filename**, và request headers với part headers.
- Hiểu cách biểu diễn nhiều file, field trùng tên, part JSON, text charset, tên tệp Unicode và field rỗng.
- Gửi request đúng bằng `curl -F`, browser `FormData` và đọc dữ liệu qua Spring Boot `@RequestPart`/`MultipartFile`.
- Chẩn đoán các trường hợp thiếu/mâu thuẫn boundary, media type sai, quá giới hạn và nội dung độc hại.

## 1. Multipart là cấu trúc của **content**, không phải một HTTP method

HTTP định nghĩa method, target URI, request/response fields, content và các status. `multipart/form-data` là **media type của request content**; nó không thay thế `POST`, `PUT` hay các ngữ nghĩa HTTP khác.

Ví dụ API tạo hồ sơ có thể nhận:

```http
POST /v1/profiles HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=FormBoundary42
Accept: application/json

... multipart body ...
```

Khối trên chỉ là **mô phỏng cách bố trí**, không phải request HTTP/1.1 nguyên vẹn: dấu `...` không phải content có cấu trúc và ví dụ cố tình lược `Content-Length` hoặc framing truyền thực tế.

Trong request ấy:

| Thành phần | Thuộc tầng nào? | Vai trò |
|---|---|---|
| `POST` | HTTP method | Yêu cầu server xử lý nội dung theo hợp đồng `/v1/profiles`. |
| `/v1/profiles` | Target URI | Tài nguyên/endpoint nhận request. |
| `Host` | Request header | Authority đích ở HTTP/1.1. |
| `Content-Type: multipart/form-data; boundary=FormBoundary42` | **Request header** | Cách giải mã **toàn bộ request body**. |
| `Accept: application/json` | Request header | Kiểu biểu diễn **response** client mong muốn. |
| `--FormBoundary42` | Trong **body** | Dấu mở một part, dựa trên boundary đã khai báo. |
| `Content-Disposition: form-data; name="avatar"` | **Part header** | Nói part này tương ứng với form field nào. |
| Byte của file | **Part content** | Nội dung được truyền cho một field có tệp. |

Một request raw binary khác biệt:

```http
PUT /v1/files/f-42 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 3

ABC
```

Ở đây body chỉ gồm **3 byte ASCII `ABC`**, không có delimiter, part header hay field `name`. Server muốn nhận raw binary phải đọc byte trực tiếp. Server muốn nhận multipart phải phân tích các part. Hai kiểu **không hoán đổi cho nhau** chỉ bằng việc đổi tên endpoint.

## 2. Sơ đồ giải phẫu một body `multipart/form-data`

Giả sử biểu mẫu có ba field:

- `displayName`: văn bản `An`;
- `avatar`: tệp thử nghiệm `hello.txt` chứa `ABC`;
- `note`: văn bản `Xin chào`.

**Request headers:**

```http
POST /v1/profiles HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=FormBoundary42
Accept: application/json

```

**Body ở dạng hiển thị để học cấu trúc:**

```text
--FormBoundary42
Content-Disposition: form-data; name="displayName"

An
--FormBoundary42
Content-Disposition: form-data; name="avatar"; filename="hello.txt"
Content-Type: text/plain

ABC
--FormBoundary42
Content-Disposition: form-data; name="note"
Content-Type: text/plain; charset=UTF-8

Xin chào
--FormBoundary42--
```

Với multipart trên wire, **ranh giới dòng là CRLF** (`\r\n`), không đơn giản là ký tự xuống dòng LF trong trình soạn thảo. Chuỗi tiếng Việt trong part `note` được mã hóa thành byte theo charset đã khai. Ví dụ trên cố ý không công bố `Content-Length` vì sẽ phải tính trên **tất cả byte của body**, bao gồm CRLF và các dấu phân cách.

```mermaid
flowchart TD
    A["HTTP Content-Type: multipart/form-data; boundary=FormBoundary42"] --> B["--FormBoundary42"]
    B --> C["Part 1 headers: name=displayName"]
    C --> D["Part 1 content: An"]
    D --> E["--FormBoundary42"]
    E --> F["Part 2 headers: name=avatar, filename=hello.txt, Content-Type=text/plain"]
    F --> G["Part 2 content: ABC"]
    G --> H["--FormBoundary42"]
    H --> I["Part 3 headers: name=note, Content-Type=text/plain; charset=UTF-8"]
    I --> J["Part 3 content: Xin chào"]
    J --> K["--FormBoundary42-- : kết thúc multipart"]
```

### 2.1. Có **hai cấp header**

**Request headers** nằm trước dòng trống đầu tiên của thông điệp HTTP. Chúng áp dụng cho toàn request. **Part headers** nằm ngay sau delimiter mở đầu part, trước dòng trống phân cách với content của chính part đó.

Ví dụ:

```text
HTTP request header:
    Content-Type: multipart/form-data; boundary=FormBoundary42

Body, part avatar:
    --FormBoundary42
    Content-Disposition: form-data; name="avatar"; filename="hello.txt"
    Content-Type: text/plain

    ABC
```

**Không** tìm `Content-Disposition: form-data` như thể đó nhất thiết là một HTTP request header ở cấp ngoài. Đó là metadata **bên trong body** của từng part; một multipart parser biết phải đọc nó ở đâu.

### 2.2. Một part không nhất thiết là một tệp

Một part có thể là:

| Loại part | Part headers điển hình | Content |
|---|---|---|
| Text field | `Content-Disposition: form-data; name="title"` | Byte biểu diễn chuỗi tiêu đề. |
| File | `Content-Disposition: form-data; name="file"; filename="report.pdf"` và `Content-Type: application/pdf` | Byte PDF. |
| JSON metadata | `Content-Disposition: form-data; name="metadata"` và `Content-Type: application/json` | Một tài liệu JSON theo hợp đồng. |
| Trường lựa chọn lặp | Nhiều part có cùng `name="tags"` | Mỗi part chứa một giá trị. |
| Tệp rỗng | Part file có 0 byte content | Chỉ khác **field không được gửi** nếu ứng dụng quy định. |

Tên field là một phần của **hợp đồng ứng dụng**. Các chuỗi `avatar`, `metadata` hay `tags` không được HTTP chuẩn hóa thành ý nghĩa nghiệp vụ chung.

## 3. Boundary là gì, và nó khác delimiter thế nào?

### 3.1. Boundary **không** bao gồm hai dấu gạch mở đầu

Khi request khai:

```http
Content-Type: multipart/form-data; boundary=FormBoundary42

```

thì:

| Cấu trúc | Dữ liệu | Vai trò |
|---|---|---|
| Boundary parameter | `FormBoundary42` | Chuỗi xác định các delimiter trong body. |
| Delimiter mở part | `--FormBoundary42` | Mở part đầu tiên hoặc tiếp theo. |
| Delimiter kết thúc | `--FormBoundary42--` | Thông báo không còn part tiếp theo. |
| Dấu phân dòng | CRLF | Phân tách phần header/content của part và các delimiter theo quy tắc MIME. |

Hai dấu `--` trước `FormBoundary42` là thành phần **của delimiter**, không phải chuỗi boundary parameter. Một lỗi phổ biến là client tự đặt header thành `boundary=--FormBoundary42` nhưng body lại dùng `--FormBoundary42`; khi đó parser trông đợi delimiter khác và thất bại.

### 3.2. CRLF không phải chi tiết trang trí

Multipart sử dụng quy tắc MIME multipart. Một delimiter thường xuất hiện ở đầu body hoặc ngay sau cặp CRLF kết thúc content trước đó. Phần part có cấu trúc:

```text
--FormBoundary42<CRLF>
Content-Disposition: form-data; name="field"<CRLF>
Content-Type: text/plain; charset=UTF-8<CRLF>
<CRLF>
giá trị<CRLF>
--FormBoundary42<CRLF>
...
--FormBoundary42--<CRLF>
```

Ký hiệu `<CRLF>` ở trên đại diện cho **hai byte CR và LF**, không phải chuỗi chữ thực được gửi. Ký hiệu `...` biểu diễn các part còn lại. Trong hệ thống thật, **content của part có thể chứa byte CR, LF, NUL hoặc các byte không in được**; không thể chỉ dùng hàm `split("\\n")` trên chuỗi văn bản để parse an toàn.

Một ranh giới delimiter hợp lệ có cấu trúc riêng; **không phải mọi lần chuỗi `FormBoundary42` xuất hiện trong tệp đều đương nhiên tách part**. Nhưng bộ tạo multipart phải chọn một boundary không tạo thành delimiter hợp lệ bên trong phần nội dung được đóng gói.

### 3.3. Boundary phải thống nhất giữa header và body

Ví dụ **sai**:

```text
Content-Type: multipart/form-data; boundary=Boundary-A

--Boundary-B
Content-Disposition: form-data; name="file"; filename="a.txt"

ABC
--Boundary-B--
```

Header khai `Boundary-A`, còn body dùng `Boundary-B`. Một parser tuân theo header sẽ không tìm thấy delimiter mong đợi, có thể trả `400 Bad Request` hoặc báo lỗi parser.

Ví dụ khác **sai**:

```text
Content-Type: multipart/form-data

--FormBoundary42
...
--FormBoundary42--
```

Thiếu tham số `boundary`, server không biết delimiter nào cần dùng. **Không** mặc định server sẽ đoán boundary từ các dòng đầu body.

### 3.4. Boundary được chọn như thế nào?

Một client hoặc thư viện multipart cần:

1. Tạo một chuỗi boundary **hợp lệ về cú pháp** và đủ khó va chạm với part content.
2. Đưa đúng chuỗi đó vào tham số `boundary` của `Content-Type` **toàn request**.
3. Dùng đúng delimiter để mở từng part và delimiter kết thúc body.
4. Dùng CRLF và cú pháp part header hợp lệ.
5. Không ghi thêm byte tùy ý vào giữa delimiter hoặc bỏ dở part khi chưa truyền xong.

Boundary có thể cần đặt trong dấu ngoặc kép ở tham số `Content-Type` nếu chứa ký tự yêu cầu cú pháp quoted parameter; các thư viện HTTP thông dụng xử lý việc này. **Boundary không phải bí mật bảo mật hay token xác thực**. Việc chọn boundary dài/ngẫu nhiên phục vụ phân tách đúng và tránh va chạm, không mang ý nghĩa cấp quyền.

Multipart theo MIME còn cho phép các thành phần như preamble/epilogue trong quy tắc định dạng tổng quát; ứng dụng form-data thông thường không nên dựa vào chúng để chứa dữ liệu nghiệp vụ, và parser vẫn phải giữ ranh giới part đúng.

## 4. `Content-Disposition`, `name` và `filename`

### 4.1. Tên field được công bố ở `name`

RFC 7578 yêu cầu mỗi part của `multipart/form-data` có `Content-Disposition: form-data` và tham số `name`. Ví dụ:

```text
Content-Disposition: form-data; name="profileName"
```

`profileName` là **tên form field**, dùng để map dữ liệu sang parameter hoặc DTO của API. Trong Spring MVC, endpoint dùng `@RequestParam("profileName")` hoặc `@RequestPart("profileName")` sẽ phụ thuộc chính xác vào hợp đồng tên field.

**Không phải mọi part đều là file.** Part `profileName` chỉ mang text vẫn phải có `Content-Disposition` phù hợp.

### 4.2. `filename` chỉ là lời khai của người gửi

Part file thường có:

```text
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf
```

| Giá trị | Nói điều gì? | Không nói điều gì? |
|---|---|---|
| `name="file"` | Field của API mà part này thuộc về. | Không phải tên lưu trữ trên server. |
| `filename="report.pdf"` | Tên tệp do caller hoặc browser công bố. | Không chứng minh file thực sự là PDF, không bảo đảm tên an toàn. |
| `Content-Type: application/pdf` | Media type được công bố cho part. | Không chứng minh nội dung đã được kiểm tra hoặc không độc hại. |

Ví dụ một part có thể khai:

```text
Content-Disposition: form-data; name="file"; filename="../../settings.yml"
```

Ứng dụng **không được** nối `filename` trực tiếp vào đường dẫn đích và ghi byte. Tên tệp có thể chứa đường dẫn, dấu phân cách, ký tự điều khiển, Unicode đặc biệt hoặc tên dành riêng trên hệ điều hành. Nên tạo **storage key từ phía server**, giữ tên do caller khai chỉ làm metadata đã được chuẩn hóa để hiển thị.

### 4.3. `filename` vắng mặt, rỗng hoặc có giá trị không giống nhau

Một số tình huống thực tế:

| Trạng thái của part | Có thể hàm ý | Không được kết luận máy móc |
|---|---|---|
| Không có `filename` | Part có thể là text field hoặc một file part không công bố tên. | Không đảm bảo toàn bộ content đều là văn bản thuần. |
| `filename=""` | Tên tệp rỗng theo client/form. | Không đồng nghĩa request không có part hoặc có file hợp lệ. |
| `filename="a.txt"` nhưng content 0 byte | Tệp/part có thể rỗng. | Không đồng nghĩa client chưa chọn tệp, tùy browser và form. |
| `filename="a.pdf"` nhưng part `Content-Type: image/png` | Metadata mâu thuẫn. | Không chọn tin extension hoặc header mà bỏ kiểm tra byte. |

Việc một file input không có tệp được chọn có thể được browser/framework biểu diễn khác nhau. API nên **quy định và kiểm tra rõ**: field bắt buộc hay không, cho phép file rỗng không, số file tối đa bao nhiêu.

### 4.4. Tên tệp và Unicode

RFC 7578 mô tả cách mã hóa tên tệp và văn bản trong form-data, bao gồm khả năng **percent-encoding** một số byte UTF-8 trong tên tệp. Trên thực tế, browser và thư viện có thể có hành vi khác nhau với ký tự không phải ASCII.

Một điểm chuẩn quan trọng: **không dùng tham số `filename*` kiểu RFC 5987 cho `multipart/form-data` theo RFC 7578**. Đừng xây hợp đồng chỉ chấp nhận `filename*` rồi mặc định mọi browser sẽ gửi như vậy. Khi cần hỗ trợ tên tệp Unicode, ưu tiên parser được kiểm thử và quy tắc lưu/hiển thị rõ ràng, không tự viết decoder dựa vào một ví dụ.

## 5. `Content-Type` ở từng part và ngữ nghĩa của dữ liệu

### 5.1. `Content-Type` toàn request khác `Content-Type` của part

```text
Content-Type: multipart/form-data; boundary=FormBoundary42

--FormBoundary42
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"HTTP Upload","public":false}
--FormBoundary42
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[byte PDF]
--FormBoundary42--
```

Ở đây:

- `multipart/form-data` mô tả **body tổng thể**.
- `application/json` mô tả **part metadata**.
- `application/pdf` mô tả **part file**.
- `Accept: application/json` nếu gửi trong request headers lại mô tả **response** mong muốn; nó không thay thế bất kỳ part `Content-Type` nào.

Đừng đổi `Content-Type` của toàn request thành `application/json` chỉ vì có một part JSON. Khi đó multipart parser sẽ không được chọn đúng cách.

### 5.2. Part không khai media type thì sao?

Theo RFC 7578, **mỗi part có thể có `Content-Type` tùy chọn**. Với text field, media type mặc định theo chuẩn là `text/plain`. Một tệp có media type chưa được biết có thể được gửi dưới `application/octet-stream`.

Ví dụ text field chỉ có:

```text
--FormBoundary42
Content-Disposition: form-data; name="description"

Ghi chú
--FormBoundary42--
```

Đây là part có content văn bản, dù thiếu part `Content-Type`. Backend cần có quy tắc giải mã charset phù hợp; không nên tự suy diễn rằng mọi chuỗi đã chắc chắn được mã hóa UTF-8 chỉ dựa trên việc không có header.

### 5.3. Part JSON có schema riêng

Nếu API nhận:

```text
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"Báo cáo","tags":["finance","2026"]}
```

server phải kiểm tra **JSON parse**, **schema**, và **quyền** của đối tượng metadata. Nếu JSON sai cú pháp, phản hồi có thể là `400`; nếu schema không hợp lệ hoặc quy tắc miền không được đáp ứng, API có thể dùng `400`/`422` theo hợp đồng. **Multipart parse thành công không đảm bảo part JSON đã hợp lệ.**

### 5.4. `Content-Transfer-Encoding` đã lỗi thời trong HTTP form-data

Trong MIME cổ điển, có những cơ chế chuyển mã như `Content-Transfer-Encoding`. Nhưng RFC 7578 coi field này **không còn phù hợp và deprecated** cho `multipart/form-data` khi truyền qua các phương tiện như HTTP vốn hỗ trợ byte nhị phân.

**Không cần mặc định base64 toàn bộ file part.** Body multipart có thể mang byte file trực tiếp. Tự base64 hóa file làm tăng kích thước, CPU và chi phí lưu trữ nếu API không yêu cầu. Nếu một hệ thống cũ có hợp đồng riêng dùng base64 trong một text field, đó là **quy ước ứng dụng**, không phải bản chất của multipart upload.

### 5.5. Không nhét HTTP header tùy ý vào part rồi coi đó là metadata chuẩn

RFC 7578 chuẩn hóa các field chính cho part như `Content-Disposition` và `Content-Type`; `Content-Transfer-Encoding` đã deprecated. Các header fields khác **không thuộc quy tắc multipart/form-data chuẩn** và không nên được coi là cơ chế chia sẻ metadata end-to-end đáng tin.

Nếu cần `checksum`, `category` hay `visibility`, hãy định nghĩa rõ một **form field** hoặc **JSON metadata part** thay vì tự phát minh `X-File-Category` trong part header rồi kỳ vọng mọi multipart parser đều bảo toàn nó.

## 6. Charset, `_charset_` và cách diễn giải text field

Một phần text có thể khai:

```text
--FormBoundary42
Content-Disposition: form-data; name="message"
Content-Type: text/plain; charset=UTF-8

Xin chào
--FormBoundary42--
```

Giá trị `charset=UTF-8` mô tả cách diễn giải **byte văn bản của part**, không phải loại của toàn request. Multipart chứa tệp PDF và text vẫn có thể có charset cho **text part** mà không áp charset đó cho byte PDF.

RFC 7578 cũng mô tả **form field đặc biệt `_charset_`**, có thể dùng để công bố charset mặc định cho những text field không có charset riêng trong một số luồng tạo form:

```text
--FormBoundary42
Content-Disposition: form-data; name="_charset_"

UTF-8
--FormBoundary42
Content-Disposition: form-data; name="message"

Xin chào
--FormBoundary42--
```

**Không được suy luận rằng mọi multipart parser đều diễn giải `_charset_` theo cùng cách khi xử lý một API tùy biến.** Nên quy định rõ encoding của text/JSON parts, kiểm tra byte và tránh việc hai tầng giải mã khác nhau tạo ra dữ liệu không nhất quán.

### 6.1. Field name và giá trị không phải ASCII

RFC 7578 có hướng dẫn cho field name/value chứa non-ASCII, nhưng môi trường HTML form, browser và thư viện client có thể khác nhau. Với API cần tính tương thích cao:

1. Ưu tiên **tên field ASCII ổn định** như `displayName`, `files`, `metadata`.
2. Quy định kiểu/charset nội dung, thường là UTF-8 cho text/JSON theo contract.
3. Giữ nguyên byte file; không “decode file như chuỗi UTF-8” khi file là nhị phân.
4. Kiểm tra cách framework xử lý tên file Unicode và dữ liệu text ở những client thực sự hỗ trợ.

## 7. Nhiều part cùng tên, thứ tự và giá trị rỗng

### 7.1. Một tên field có thể có nhiều giá trị

Ví dụ người dùng chọn nhiều nhãn:

```text
--FormBoundary42
Content-Disposition: form-data; name="tag"

java
--FormBoundary42
Content-Disposition: form-data; name="tag"

http
--FormBoundary42
Content-Disposition: form-data; name="tag"

upload
--FormBoundary42--
```

Đây là **ba part riêng** cùng `name="tag"`. Backend có thể đọc thành mảng `["java", "http", "upload"]` nếu contract cho phép. **Không nên ngầm chỉ lấy giá trị đầu hoặc cuối** mà không tài liệu hóa, vì như vậy có thể làm mất dữ liệu hoặc tạo bất nhất giữa gateway và backend.

### 7.2. Nhiều file cùng một field

Theo RFC 7578, nhiều file gắn với cùng một form field nên được gửi thành **nhiều part cấp cao nhất với cùng `name`**, mỗi part chứa tệp tương ứng:

```text
--FormBoundary42
Content-Disposition: form-data; name="files"; filename="a.txt"
Content-Type: text/plain

AAA
--FormBoundary42
Content-Disposition: form-data; name="files"; filename="b.txt"
Content-Type: text/plain

BBB
--FormBoundary42--
```

Kiểu gói **nested `multipart/mixed`** từng xuất hiện trong cách làm cũ đã **deprecated** cho mục đích này; thư viện/parsers cần xử lý tương thích theo yêu cầu môi trường, nhưng API mới nên dùng nhiều part cùng `name` ở cấp trên. Tên field dạng `files[]` là **quy ước ứng dụng** của một số client/framework, không phải yêu cầu chung của RFC.

### 7.3. Thứ tự và trường trùng tên

Trong biểu mẫu, thứ tự và sự lặp lại field có thể quan trọng. RFC 7578 lưu ý **giữ thứ tự part và không tự gộp field trùng tên**. Nếu API cần thứ tự, hãy đọc dữ liệu bằng một cấu trúc có thứ tự thay vì map một giá trị cho mỗi key.

Tuy nhiên, một số framework chuyển form thành map, multimap hoặc DTO theo quy tắc riêng. Khi thiết kế API:

- Nêu rõ trường nào **được phép lặp** và số phần tử tối đa.
- Kiểm tra **field bắt buộc** xuất hiện bao nhiêu lần.
- Với trường chỉ cho một giá trị như `visibility`, từ chối hoặc quy định cách xử lý **hai part mâu thuẫn**.
- Không dựa vào cùng một tên field để gắn cả **một file và một text field** nếu framework dễ bind nhầm.

### 7.4. Phân biệt vắng mặt, rỗng và giá trị mặc định

| Input thực tế | Điều server nhận thấy | Ý nghĩa cần được quy định |
|---|---|---|
| Không gửi part `description` | Không có field/part tương ứng. | Mặc định, giữ nguyên hay validation fail? |
| Gửi `description` với 0 byte | Field có mặt nhưng rỗng. | Có chấp nhận chuỗi rỗng không? |
| Gửi `description` chứa một dấu cách | Field có một ký tự whitespace. | Có trim không, validation khác rỗng? |
| Không gửi `file` | Không có file part. | Có bắt buộc upload file không? |
| Gửi `file` với `filename=""` | Part có mặt, tên rỗng. | Phải kiểm tra kỹ, không kết luận chắc đã chọn file. |
| Gửi `file` chứa 0 byte, tên `a.txt` | Một part file rỗng. | Có cho phép tệp rỗng không? |

**Multipart parser chỉ cung cấp cấu trúc**; nghiệp vụ quyết định ràng buộc của dữ liệu. Việc thay đổi `name`, thêm part trùng, hoặc gửi trường rỗng không tự làm request có quyền truy cập dữ liệu.

## 8. Hệ quả với Content-Length, giới hạn và streaming

Một file chỉ 3 byte `ABC` nhưng khi gói vào multipart, **body lớn hơn 3 byte** vì chứa delimiter, CRLF, part headers và các field khác:

```text
--FormBoundary42<CRLF>
Content-Disposition: form-data; name="file"; filename="a.txt"<CRLF>
Content-Type: text/plain<CRLF>
<CRLF>
ABC<CRLF>
--FormBoundary42--<CRLF>
```

Nếu request dùng `Content-Length` trong HTTP/1.1, nó phải phản ánh **số byte content đầy đủ**, bao gồm những thành phần cấu trúc này. Không tính `Content-Length` chỉ từ `file.size`, không dùng số ký tự Unicode trong text fields để thay số byte UTF-8.

### 8.1. Các ngưỡng riêng cần áp dụng

| Giới hạn | Ví dụ chính sách giả định | Vì sao cần? |
|---|---|---|
| Tổng request content | 12 MiB | Chặn body quá lớn trước khi parse/lưu. |
| Từng file part | 10 MiB | Một file quá lớn có thể chiếm quota dù tổng part ít. |
| Số file part | 3 | Tránh hàng nghìn file nhỏ. |
| Số text field | 20 | Giảm chi phí parser và tránh field flood. |
| Kích thước text field | 32 KiB | Không cho metadata chiếm bộ nhớ không giới hạn. |
| Kích thước part headers/tên tệp | Giới hạn riêng của parser | Ngăn dữ liệu bất thường trong metadata part. |
| Nội dung sau giải nén/scan | Ngân sách theo kiểu file | Tránh zip bomb và chi phí CPU/RAM quá mức. |
| Tổng concurrent uploads | Quota theo tenant/user | Bảo vệ dung lượng đĩa và tốc độ xử lý. |

Các con số trên chỉ dùng để **minh họa thiết kế**; không phải mặc định của Spring Boot, Tomcat, CDN hoặc HTTP. Trong hệ thống thật, giới hạn hiệu lực phụ thuộc cả client, edge, ingress, servlet container, multipart parser và kho lưu trữ.

### 8.2. HTTP framing khác MIME multipart boundary

Đây là hai lớp khác nhau:

1. **HTTP message framing** giúp receiver biết **request content kết thúc ở đâu**; HTTP/1.1 có `Content-Length` hoặc `Transfer-Encoding: chunked` theo quy tắc thích hợp, HTTP/2/3 dùng DATA frames và stream end.
2. **MIME multipart boundary** giúp **multipart parser chia request content thành các part**.

Không dùng `boundary` để xác định nơi kết thúc một HTTP message trên kết nối dùng lại. Không dùng `Content-Length` để tìm ranh giới từng part. Một body đã nhận đủ byte HTTP vẫn có thể bị lỗi vì thiếu delimiter kết thúc multipart.

```mermaid
flowchart LR
    A["HTTP connection / stream"] --> B["HTTP framing đọc một request content"]
    B --> C["Content-Type xác định multipart/form-data"]
    C --> D["Multipart parser dùng boundary tách parts"]
    D --> E["Ứng dụng bind fields, files, JSON parts"]
    E --> F["Validation, authorization, lưu trữ"]
```

### 8.3. Streaming không có nghĩa an toàn vô hạn

Multipart parser có thể stream file ra đĩa tạm hoặc buffer một số nội dung; cách hoạt động phụ thuộc framework và cấu hình. Server vẫn cần:

- Đếm byte thực nhận, kể cả khi không có `Content-Length`.
- Kiểm tra số part, tổng byte và giới hạn từng file **trong khi** parse.
- Không giữ toàn bộ file lớn trong heap chỉ để tạo một `byte[]`.
- Xóa file tạm khi request bị ngắt hoặc validation fail.
- Chống các kiểu nội dung quá phức tạp và nhiều upload song song.

Không nên tự viết multipart parser bằng `String.split(boundary)` vì nội dung file có thể là nhị phân, delimiter đòi hỏi CRLF và định dạng MIME có quy tắc riêng. Dùng thư viện/parser được bảo trì và kiểm thử.

## 9. `curl`: tạo multipart mà không tự lắp boundary

Những ví dụ dùng các file giả định ở máy học viên như `./avatar.png`, `./report.pdf` và một server test được phép truy cập tại `http://localhost:8080`. Nếu file hoặc API chưa tồn tại, lệnh có thể thất bại; điều cần học là **cấu trúc HTTP request được tạo**.

### 9.1. Một text field và một file

```bash
curl --http1.1 -i -v \
  -F 'displayName=An' \
  -F 'avatar=@./avatar.png;type=image/png' \
  'http://localhost:8080/v1/profiles'
```

`curl -F` tạo request `multipart/form-data`, chọn boundary và gửi part:

- `displayName` có content `An`;
- `avatar` có `filename` theo tệp và media type part `image/png`.

**Không tự thêm** `-H 'Content-Type: multipart/form-data'` nếu không tự tạo đúng boundary. Để curl tạo `Content-Type` tổng request có tham số `boundary` khớp body.

### 9.2. `@` và `<` khác nhau

```bash
# Tệp được gửi như một file part.
curl -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'

# Nội dung tệp được đọc làm giá trị của một form field.
curl -F 'description=<./note.txt' \
  'http://localhost:8080/v1/files'
```

Trong cú pháp curl form:

| Cú pháp | Ý định | Kết quả quan trọng |
|---|---|---|
| `-F 'file=@./report.pdf'` | Upload file part. | Có thông tin kiểu file/tên tệp theo cách curl tạo part. |
| `-F 'description=<./note.txt'` | Dùng nội dung tệp làm giá trị field. | Không đồng nghĩa upload file part có `filename` như với `@`. |
| `-F 'description=hello'` | Form text field. | Content field `hello`. |
| `--data-binary @./report.pdf` | Gửi **raw body**, không tạo multipart. | Không có `Content-Disposition` hoặc boundary trừ khi ứng dụng tự thêm. |

Một endpoint nhận `@RequestPart("file") MultipartFile` thường cần file part tên `file`, không phải raw `--data-binary`.

### 9.3. Hai file cùng tên field

```bash
curl --http1.1 -i \
  -F 'files=@./a.pdf;type=application/pdf' \
  -F 'files=@./b.pdf;type=application/pdf' \
  -F 'category=training' \
  'http://localhost:8080/v1/files/batch'
```

Curl tạo **hai part `name="files"`**. Server muốn nhận chúng cần khai parameter kiểu danh sách/mảng theo framework, không mặc định chỉ đọc một file.

### 9.4. Một JSON part tách biệt khỏi file

```bash
curl --http1.1 -i \
  -F 'metadata={"title":"HTTP Guide","language":"vi"};type=application/json' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files/with-metadata'
```

Đừng đổi `Content-Type` toàn request thành `application/json` chỉ vì `metadata` là JSON. Parser multipart cần nhận toàn body theo `multipart/form-data`, còn JSON converter chỉ xử lý **part metadata**.

### 9.5. Đặt filename do client khai

```bash
curl --http1.1 -i \
  -F 'file=@./report.pdf;filename=public-report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`filename=public-report.pdf` khiến curl công bố tên khác tên tệp thật trên đĩa. Điều này chứng minh `filename` **do client điều khiển**, không phải kết quả đáng tin về file hoặc đường dẫn.

### 9.6. Quan sát trace mà không lộ dữ liệu

`-v` hiển thị request/response headers và một số thông tin truyền tải; để phân tích body/part chi tiết có thể dùng chức năng trace của curl trên môi trường test. **Không ghi ra hoặc chia sẻ trace chứa token, cookie, file thật, thông tin cá nhân**. Khi debug boundary, ưu tiên tệp test `a.txt` với ba byte `ABC`, không dùng tệp bí mật.

## 10. Browser `FormData`: để trình duyệt làm việc của encoder

JavaScript chạy trong browser có thể dùng `FormData` để tạo multipart body:

```javascript
const input = document.querySelector("#avatar");
const file = input.files?.[0];
if (!file) throw new Error("Chưa chọn tệp");

const form = new FormData();
form.append("displayName", "An");
form.append("avatar", file, file.name);

const response = await fetch("/v1/profiles", {
  method: "POST",
  body: form
});

if (!response.ok) {
  throw new Error("Upload không thành công: " + response.status);
}
```

Browser tự chọn boundary phù hợp và tạo `Content-Type: multipart/form-data; boundary=...`. Khi gửi `FormData` bằng `fetch`, **không tự đặt header `Content-Type`** nếu không muốn phải tự chịu trách nhiệm tạo định dạng multipart.

### 10.1. `append` và `set` khác nhau khi trùng tên

```javascript
const form = new FormData();
form.append("tag", "java");
form.append("tag", "http"); // Giữ cả hai giá trị.

form.set("visibility", "private");
form.set("visibility", "public"); // Thay giá trị cùng tên trước đó.
```

`append` thêm một giá trị cho tên field đã có; `set` thay các giá trị hiện có của field đó theo hành vi của `FormData`. Vì vậy một frontend có nhiều checkbox/multi-file cần biết mình muốn gửi **nhiều part trùng tên** hay một giá trị duy nhất.

### 10.2. `Blob` và `File`

`FormData.append(name, blob, filename)` cho phép truyền nội dung từ `Blob`/`File` và chỉ định filename. Với một `Blob` thông thường, browser có thể dùng tên mặc định như `blob` nếu không chỉ định; hành vi cụ thể liên quan tới chuẩn và triển khai. Nếu API cần tên hiển thị ổn định, hãy đặt filename rõ ràng và vẫn **không tin nó ở server**.

### 10.3. CORS và thông tin xác thực không thay đổi bản chất multipart

Nếu frontend ở `https://app.example.test` gọi API `https://api.example.test`, browser áp dụng CORS. Một request cross-origin có thể cần **preflight** tùy method, headers được gửi và media type; header `Authorization` thường khiến request cần preflight.

`multipart/form-data` là một trong các media type có thể đáp ứng điều kiện CORS-safelisted `Content-Type` theo quy tắc Fetch khi dùng đúng cách, nhưng **không có nghĩa mọi multipart request đều tránh preflight**, cũng không có nghĩa request an toàn khỏi CSRF.

Với cookie phiên, server cần bảo vệ CSRF cho các thao tác thay đổi trạng thái, kiểm tra authentication và authorization độc lập. **CORS chỉ điều khiển khả năng JavaScript đọc response cross-origin**, không cấp quyền thao tác cho người dùng.

## 11. Java/Spring Boot: bind text, file và JSON part

Trong Spring Boot 3 / Spring MVC, endpoint nhận multipart thường khai rõ media type ở `consumes` và nhận dữ liệu bằng `@RequestParam`, `@RequestPart` cùng `MultipartFile`.

### 11.1. Một file và một text field

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record UploadResult(String id) {}

@RestController
@RequestMapping("/v1/files")
class FileController {
    private final UploadService service;

    FileController(UploadService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadResult> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam("description") String description)
            throws IOException {

        UploadResult saved = service.store(
                file.getInputStream(),
                file.getOriginalFilename(),
                file.getContentType(),
                description);

        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`UploadService` là thành phần giả định do ứng dụng tự triển khai. Ví dụ này tập trung vào **binding multipart**, không phải dịch vụ upload hoàn chỉnh. Service phải thực thi authentication/authorization, đếm byte, kiểm tra file type thực tế, tạo storage key an toàn, xử lý quota và dọn file tạm khi lỗi.

`file.getOriginalFilename()` là **dữ liệu caller khai**, có thể rỗng/null hoặc chứa path. `file.getContentType()` cũng là **lời khai của part header**. Không dùng hai giá trị đó như chứng cứ file hợp lệ hoặc quyền ghi dữ liệu.

### 11.2. Nhiều file cùng field

```java
@PostMapping(
    path = "/batch",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> uploadBatch(
        @RequestPart("files") java.util.List<MultipartFile> files,
        @RequestParam("category") String category)
        throws IOException {
    service.storeBatch(files, category);
    return ResponseEntity.noContent().build();
}
```

Đoạn là **method minh họa nằm trong cùng controller có `service`**, không phải Java class độc lập. Tên `files` phải khớp với `name="files"` ở các part. Ứng dụng cần giới hạn **số part/file**, tổng dung lượng, thứ tự nếu có ý nghĩa và đảm bảo batch không để trạng thái dở khi một tệp bị lỗi.

### 11.3. JSON metadata part bằng `@RequestPart`

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

record FileMetadata(
        @NotBlank String title,
        String category) {
}

@PostMapping(
    path = "/with-metadata",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<UploadResult> uploadWithMetadata(
        @Valid @RequestPart("metadata") FileMetadata metadata,
        @RequestPart("file") MultipartFile file)
        throws IOException {
    UploadResult result = service.storeWithMetadata(metadata, file);
    return ResponseEntity
            .created(URI.create("/v1/files/" + result.id()))
            .body(result);
}
```

Đây tiếp tục là **minh họa method trong controller**. Part `metadata` nên có `Content-Type: application/json` để message converter phù hợp có thể deserialize thành DTO. `@Valid` chỉ hoạt động khi Bean Validation/provider tương ứng được cấu hình; nó không thay thế kiểm tra quyền và quy tắc nghiệp vụ.

### 11.4. Cấu hình multipart giới hạn dung lượng

Ví dụ Spring Boot 3:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

`max-file-size` là hạn mức cho từng file; `max-request-size` là hạn mức tổng multipart request theo cơ chế xử lý của framework/container. **Nhiều file nhỏ có thể cùng vượt tổng request**, và overhead boundary/part headers cũng tiêu tốn byte.

Cấu hình này **không tự kiểm soát** mọi raw `application/octet-stream`, JSON body, số part, độ sâu JSON, file nén sau giải mã hay giới hạn thấp hơn tại CDN/ingress. Hãy kiểm tra theo đúng phiên bản Spring Boot, servlet container, multipart resolver và hạ tầng được triển khai.

### 11.5. Vì sao controller có thể không được gọi?

Một multipart request lỗi có thể bị từ chối:

1. Tại CDN/WAF vì body hoặc header quá lớn.
2. Tại reverse proxy vì vượt request size/quota.
3. Tại servlet container hoặc multipart parser vì thiếu boundary, part header sai hoặc giới hạn parser.
4. Tại Spring binding vì thiếu `@RequestPart("file")` hoặc không deserialize được JSON metadata.
5. Tại service vì không đủ quyền, file không hợp lệ hoặc quota nghiệp vụ.

Do đó, **không nên đổ mọi lỗi `400`/`413`/`415` cho controller**. Cần đối chiếu log ở đúng chặng và giữ correlation ID khi hệ thống hỗ trợ.

## 12. Lỗi thường gặp và status code phù hợp

| Tình huống | Nhóm vấn đề | Status thường gặp |
|---|---|---|
| `Content-Type` toàn request là `application/json` nhưng endpoint chỉ nhận multipart | Media type không hỗ trợ | **`415 Unsupported Media Type`** |
| `multipart/form-data` không có `boundary` | Multipart framing/parse không hợp lệ | **`400 Bad Request`** thường gặp |
| Boundary header khác delimiter trong body | Parser không tách part | **`400`** hoặc lỗi theo triển khai |
| Thiếu part bắt buộc `file` | Hợp đồng field/binding | **`400`** hoặc **`422`** theo API |
| Part `metadata` khai JSON nhưng JSON sai cú pháp | Lỗi parse part content | **`400`** thường gặp |
| JSON part đúng cú pháp nhưng `title` rỗng | Validation/schema | **`400`** hoặc **`422 Unprocessable Content`** theo contract |
| Tổng multipart vượt giới hạn server | Request content quá lớn | **`413 Content Too Large`** |
| Tên file `../../secret` | Dữ liệu caller nguy hiểm, phải từ chối/chuẩn hóa | **`400`/`422`** theo contract; không ghi file vào path không cho phép |
| Token không hợp lệ | Authentication | **`401 Unauthorized`** kèm challenge phù hợp |
| Không được upload vào thư mục/tenant | Authorization | **`403 Forbidden`** |
| `PUT` với `If-Match` không khớp | HTTP precondition | **`412 Precondition Failed`** |
| File upload thành công, server tạo tài nguyên | Thành công | **`201 Created`** thường phù hợp |
| Server nhận và sẽ xử lý file sau | Bất đồng bộ | **`202 Accepted`**; chưa phải xử lý xong |

**Không có quy tắc “mọi lỗi field multipart phải trả 422”.** Framework có thể dùng `400` cho parse/binding, còn API có thể thiết kế `422` cho nội dung có cú pháp hợp lệ nhưng vi phạm quy tắc. Quan trọng là trạng thái HTTP phản ánh nguyên nhân và response có mã lỗi ổn định để client xử lý.

### 12.1. Phân biệt ba lỗi dễ nhầm

**`400 Bad Request` – parser không hiểu cấu trúc body:**

```text
Content-Type: multipart/form-data; boundary=WrongBoundary

--ActualBoundary
Content-Disposition: form-data; name="file"; filename="a.txt"

ABC
--ActualBoundary--
```

**`415 Unsupported Media Type` – endpoint không hỗ trợ media type của toàn request:**

```text
Content-Type: application/octet-stream
Body: [raw file bytes]
Endpoint: chỉ hỗ trợ multipart/form-data
```

**`413 Content Too Large` – quá hạn mức byte:**

```text
Content-Type: multipart/form-data; boundary=FormBoundary42
Body: [cú pháp đúng nhưng tổng content 30 MiB]
Server limit: 12 MiB
```

Ba ví dụ là **mô tả logic**, không phải các HTTP message hoàn chỉnh. Thay đổi một lỗi không tự loại bỏ những lỗi khác; ví dụ thêm boundary đúng vẫn có thể bị `413` nếu file quá lớn.

### 12.2. Phản hồi lỗi có cấu trúc

Với API hỗ trợ RFC 9457, có thể trả Problem Details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/missing-part",
  "title": "Required multipart field is missing",
  "status": 400,
  "detail": "Expected a form part named file.",
  "code": "MISSING_FILE_PART"
}
```

Đây là **response minh họa lược framing**. `code` là extension do API tự định nghĩa, không phải field bắt buộc của RFC 9457. Không phản chiếu token, cookie, đường dẫn lưu trữ nội bộ hay nội dung tệp của người dùng vào message lỗi.

## 13. Bảo mật multipart: parser đúng vẫn chưa đủ

### 13.1. Trường và file part đều do caller kiểm soát

Không chỉ file content mới cần validation. `name`, `filename`, part `Content-Type`, số part, thứ tự, sự lặp lại field và text metadata đều có thể do caller cố tình thay đổi.

Những kiểm soát quan trọng:

- **Allowlist field names** theo contract, kiểm tra thiếu/thừa/trùng ở các field chỉ có một giá trị.
- **Quyền tài nguyên**: không lấy userId/tenantId từ part rồi coi là đã được phân quyền.
- **Storage key phía server**: không ghi file theo `filename` nguyên gốc.
- **Loại file thực**: kiểm tra byte/format thay vì chỉ dựa vào extension hoặc media type tự khai.
- **Giới hạn**: số field, số part, tổng byte, từng file, độ dài filename, độ sâu JSON, số upload đồng thời.
- **Quarantine/scan** theo mức rủi ro và kiểm soát tệp nén/format có thể chứa dữ liệu độc hại.
- **Không phục vụ tệp upload** ở nơi có thể bị trình duyệt diễn giải như script có cùng origin đặc quyền với ứng dụng.

### 13.2. Tên file là nơi dễ gặp path traversal

Ví dụ **không an toàn** trong Java:

```java
// KHÔNG dùng trực tiếp tên file do caller cung cấp để tạo path.
Path output = uploadDir.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), output);
```

Đoạn trên chỉ minh họa **mẫu nguy hiểm**, không phải khuyến nghị. Caller có thể khai filename chứa `../`, dấu phân cách đường dẫn khác hoặc tên hệ thống đặc biệt. Giải pháp là sinh tên độc lập bằng ID/UUID hoặc storage key an toàn, chỉ lưu filename đã được chuẩn hóa như metadata, và kiểm tra quyền/quota trước khi publish.

### 13.3. Hai tầng parse không nhất quán có thể thành lỗ hổng

Nếu WAF, reverse proxy và backend dùng các multipart parsers khác nhau, chúng có thể không đồng ý về:

- Delimiter nào được coi là hợp lệ.
- Có chấp nhận CRLF sai, header lỗi hoặc part không kết thúc không.
- Cách xử lý trùng `name`/`filename`, số part và field lặp.
- Cách decode charset hoặc ký tự escape trong tên file.
- Cách xử lý file có nhiều media type/extension mâu thuẫn.

Kẻ tấn công có thể lợi dụng khác biệt để đưa dữ liệu qua một lớp kiểm tra nhưng bị lớp sau hiểu khác. Nên dùng parser trưởng thành, cấu hình chặn request mơ hồ, tránh ghi đè field lặp không được phép và kiểm tra dữ liệu **tại chính ứng dụng** trước khi có hiệu ứng nghiệp vụ.

### 13.4. Quản lý tệp tạm và trạng thái giao dịch

Một thiết kế upload ổn định thường:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant T as Temp / Quarantine
    participant S as Permanent storage
    C->>A: POST multipart/form-data
    Note over A: Kiểm tra auth và quyền
    A->>T: Stream các file part dưới giới hạn
    Note over A,T: Parse metadata, validate, kiểm tra file
    alt Hợp lệ
        T->>S: Publish/commit an toàn
        A-->>C: 201 Created hoặc final success
    else Sai / vượt quota / client ngắt
        A->>T: Dọn dữ liệu tạm
        A-->>C: 400/413/415/422 nếu gửi được
    end
```

Đây là **một mô hình kiến trúc tham khảo**. Với `202 Accepted`, hậu xử lý có thể tiếp tục bất đồng bộ; client cần API trạng thái để biết khi nào file thực sự sẵn sàng. Không tạo tài nguyên “hoàn chỉnh” khi chỉ mới nhận một phần multipart body.

## 14. Multipart đi qua proxy, HTTP/2, HTTP/3 và redirect

### 14.1. Boundary giữ ngữ nghĩa ở cấp content

HTTP/1.1 có request-line, `Host` và cơ chế framing HTTP/1.1. HTTP/2 và HTTP/3 biểu diễn method/authority bằng pseudo-headers, truyền content qua DATA frames và kết thúc stream. **Trong cả ba trường hợp**, nếu request `Content-Type` là `multipart/form-data`, nội dung **vẫn dùng boundary để phân chia parts**.

| Tầng | HTTP/1.1 | HTTP/2/3 |
|---|---|---|
| Đọc request target | Request-line + `Host` | `:method`, `:scheme`, `:authority`, `:path` |
| HTTP body framing | Content-Length hoặc transfer coding hợp lệ | DATA frames và stream lifecycle |
| MIME multipart parser | Dùng boundary từ `Content-Type` | **Vẫn dùng cùng quy tắc boundary** |
| Phân quyền/content validation | Tại ứng dụng/gateway theo chính sách | **Không thay đổi vì phiên bản HTTP** |

Không dùng `Transfer-Encoding: chunked` trong HTTP/2/3. Đừng nhầm kích thước một DATA frame với kích thước một file part.

### 14.2. Proxy có thể buffer hoặc từ chối trước backend

CDN, WAF, ingress hay servlet container có thể áp giới hạn **request content** và header fields riêng. Multipart còn có overhead nên file “dưới 10 MiB” vẫn có thể vượt giới hạn tổng request 10 MiB ở gateway. Một số proxy buffer body rồi mới chuyển tiếp, khiến controller Spring không thấy byte nào trước khi proxy đã nhận đủ.

Khi debug, xác định **chặng nào phát response**. `413` từ ingress không chứng minh Spring service đã chạy. Nếu lỗi TLS/DNS hoặc kết nối bị reset trước final response, client thậm chí có thể **không nhận HTTP status**.

### 14.3. Redirect và retry của multipart

Một `POST` upload lớn có thể nhận `307 Temporary Redirect` hoặc `308 Permanent Redirect`. Khi thực hiện redirect theo những status này, method phải được giữ, và client có thể phải **phát lại toàn bộ multipart body**. Nếu nguồn file chỉ đọc được một lần hoặc stream đã bị tiêu thụ, retry có thể thất bại.

**Không tự động gửi tệp/credentials đến một origin khác** sau redirect chưa được tin cậy. Nếu kết nối đứt trước final response, server có thể đã lưu file xong; không tự retry một POST tạo mới nếu thiếu cơ chế chống trùng (ví dụ idempotency key do API hỗ trợ hoặc endpoint tra trạng thái upload).

`Range` thường dùng khi **GET một phần biểu diễn để tải xuống**, không tự tạo cơ chế “partial multipart upload”. Nếu cần resumable upload, hãy thiết kế session/offset/part ID/checksum hoặc dùng một giao thức upload được định nghĩa riêng.

## 15. Bài tập tình huống có đáp án

### Bài 1 — Boundary và delimiter khác gì?

`Content-Type: multipart/form-data; boundary=XYZ123`. Delimiter mở part và delimiter kết thúc là gì?

**Đáp án:** Mở part: `--XYZ123`; kết thúc: `--XYZ123--`, kèm CRLF theo cấu trúc MIME. **Giá trị boundary parameter không chứa `--` mở đầu delimiter.**

### Bài 2 — Thiếu boundary

Browser dùng `FormData`, nhưng lập trình viên tự thêm `Content-Type: multipart/form-data` không có `boundary`. Vì sao server lỗi?

**Đáp án:** Header không mô tả delimiter mà body dùng, nên parser không xác định được ranh giới part. Cần để browser tự sinh header phù hợp khi dùng `FormData`.

### Bài 3 — Hai loại `Content-Type`

Toàn request là `multipart/form-data`, part `metadata` có `Content-Type: application/json`. Có phải request phải đổi thành `application/json` không?

**Đáp án:** Không. Request vẫn là multipart; media type JSON chỉ áp dụng cho **part metadata**. Thay header tổng request sẽ chọn sai parser.

### Bài 4 — `name` khác `filename`

Part có `Content-Disposition: form-data; name="avatar"; filename="a.png"`. Spring controller nên đọc theo field name nào?

**Đáp án:** `avatar`. `a.png` là tên tệp caller khai, không phải tên field hoặc storage key an toàn.

### Bài 5 — Raw khác multipart

Client dùng `curl --data-binary @./a.pdf` tới endpoint chỉ nhận `@RequestPart("file") MultipartFile`. Vì sao không có file part?

**Đáp án:** `--data-binary` gửi **raw bytes**, không tạo `multipart/form-data`, `Content-Disposition` hay boundary. Dùng `curl -F 'file=@./a.pdf'` hoặc đổi contract endpoint.

### Bài 6 — Nhiều tệp cùng `name`

Hai part có `name="files"` với `filename="a.txt"` và `filename="b.txt"`. Có nên mặc định chỉ giữ part cuối?

**Đáp án:** Không. Nhiều file của một field được biểu diễn bằng **nhiều part cùng name**; controller có thể bind thành list/array nếu API hỗ trợ. Không tự làm mất dữ liệu do gộp trùng key.

### Bài 7 — `filename` nguy hiểm

Client khai `filename="../../config.yml"`. Server có thể dùng giá trị đó để lưu file không?

**Đáp án:** Không. Filename là dữ liệu không đáng tin, có thể dẫn đến path traversal hoặc ghi đè. Tạo storage key phía server và chuẩn hóa tên hiển thị nếu cần.

### Bài 8 — Tệp nhỏ nhưng multipart body lớn

Tệp 5 MiB được gói cùng nhiều text fields. Vì sao body vượt 5 MiB dù tệp đúng 5 MiB?

**Đáp án:** Body còn chứa boundary delimiters, CRLF, part headers và nội dung các field khác. Phải phân biệt **per-file limit** với **total request limit**.

### Bài 9 — `filename*`

Một lập trình viên cho rằng RFC 7578 bắt buộc browser gửi `filename*=UTF-8''...` để hỗ trợ Unicode. Đúng không?

**Đáp án:** Sai. RFC 7578 nói **không dùng `filename*`** theo cách RFC 5987 cho `multipart/form-data`; cần xử lý tên tệp theo các quy tắc và thực tiễn encoding tương thích, không tự giả định trường này.

### Bài 10 — Text charset

Part `note` có `Content-Type: text/plain; charset=UTF-8`. Header đó có áp dụng cho byte của part `file` dạng PDF không?

**Đáp án:** Không. Đây là **part header** riêng của `note`; PDF part có content byte riêng và media type riêng.

### Bài 11 — `_charset_` có phải chuẩn bắt buộc parser nào cũng áp dụng giống nhau?

Body có part `name="_charset_"` với giá trị `UTF-8`. Ứng dụng có thể bỏ mọi quy định charset riêng và tin parser nào cũng diễn giải hoàn toàn đồng nhất không?

**Đáp án:** Không. `_charset_` là cơ chế được RFC 7578 mô tả cho text defaults trong một số trường hợp, nhưng cần kiểm tra cách framework/client triển khai và có contract rõ ràng. Không dùng nó để giải mã byte file nhị phân.

### Bài 12 — Metadata JSON sai

Multipart delimiters hợp lệ, file part hợp lệ, nhưng part `metadata` khai JSON và chứa `{"title":}`. Đây là lỗi gì?

**Đáp án:** **Cú pháp JSON của part metadata sai**, dù multipart body được tách thành các part đúng. `400` thường phù hợp; không gọi đó là boundary lỗi chỉ vì parse cuối cùng thất bại.

### Bài 13 — Thiếu part và part rỗng

API bắt buộc part `file`. Client không gửi part này, và client khác gửi một part `file` với 0 byte. Có giống nhau không?

**Đáp án:** Không. Trường hợp đầu **không có part**; trường hợp sau có part nhưng nội dung rỗng. API phải xác định có chấp nhận file rỗng hay không và phân biệt binding/validation phù hợp.

### Bài 14 — HTTP/2 thay boundary?

Client gửi multipart qua HTTP/2. Vì HTTP/2 dùng DATA frames, có thể bỏ `boundary` không?

**Đáp án:** Không. DATA frames giải quyết **HTTP framing**; boundary vẫn cần để parser phân chia **MIME multipart parts** trong request content.

### Bài 15 — Browser CORS và file upload

Frontend cross-origin gửi `FormData` thành công ở mức mạng nhưng JavaScript không đọc được response do thiếu CORS headers. Có nên thêm `Authorization` vào part text để sửa CORS?

**Đáp án:** Không. CORS là chính sách browser đọc response, còn xác thực có cơ chế riêng. Cần cấu hình CORS response và preflight (nếu có) phù hợp, vẫn kiểm tra quyền người dùng. Đừng nhét token vào form fields chỉ để né headers hoặc CORS.

### Bài 16 — Lỗi xuất hiện trước Spring controller

Upload multipart 20 MiB nhận `413` nhưng không có log từ controller. Có thể do đâu?

**Đáp án:** CDN, ingress, proxy, servlet container hoặc multipart parser có thể từ chối content trước khi controller chạy. Kiểm tra giới hạn mỗi chặng và correlation/log, không mặc định ứng dụng đã xử lý file.

## 16. Checklist thiết kế và kiểm thử multipart

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Toàn request có `Content-Type` đúng? | `multipart/form-data; boundary=...` khớp delimiter trong body. |
| Delimiter đóng có mặt? | `--boundary--` kết thúc hợp lệ, CRLF đúng theo MIME. |
| Có phân biệt part header với request header? | `Content-Disposition` và part `Content-Type` được parse đúng vị trí. |
| Mọi part có `name` theo hợp đồng? | Không thiếu field bắt buộc hoặc tên field sai. |
| `filename` có được coi là dữ liệu không đáng tin? | Có storage key server tạo, không có path traversal. |
| JSON metadata được ghi kiểu riêng? | Part `metadata` có `Content-Type: application/json` khi endpoint cần. |
| Text charset được xử lý nhất quán? | Có quy tắc UTF-8/charset rõ; byte file không bị decode như text. |
| Có nhiều part cùng tên không? | API định nghĩa rõ list/array, thứ tự và xử lý duplicate. |
| Có phân biệt vắng mặt, rỗng và null? | Binding và validation có tiêu chí rõ. |
| Có kiểm soát kích thước mọi cấp? | Tổng request, từng file, số part, tên/field, quota và hậu giải nén. |
| Multipart parser có được bảo trì/kiểm thử? | Không tự split body nhị phân theo chuỗi delimiter. |
| Có xác thực, phân quyền và bảo vệ CSRF khi cần? | Có; CORS không bị dùng như cơ chế auth. |
| Tệp có được xử lý an toàn trước khi publish? | Kiểm tra format, quarantine/scan tùy rủi ro, cleanup và storage an toàn. |
| Có kiểm thử qua CDN/ingress? | Có, vì các hop có thể từ chối trước controller. |
| Retry/redirect có bảo toàn data và chống trùng? | Có chính sách phát lại body, idempotency/status upload và destination đáng tin. |
| Có test lỗi có chủ đích? | Thiếu boundary, boundary sai, file rỗng, duplicate, JSON hỏng, vượt limit. |

## Ghi nhớ

**`multipart/form-data` là một body có cấu trúc.** `Content-Type` **toàn request** khai `boundary`; các **delimiter** `--boundary` mở từng part và `--boundary--` kết thúc. Mỗi part có `Content-Disposition: form-data; name="..."`, có thể có `filename` và `Content-Type` riêng. **`name` xác định form field, `filename` là lời khai không đáng tin về tên tệp**, còn byte content của mỗi part có thể là text, JSON hoặc nhị phân.

Đọc multipart đúng đòi hỏi phân biệt **HTTP framing** với **MIME boundaries**, **request fields** với **part headers**, và **parse thành công** với **dữ liệu được phép xử lý**. Hãy để curl, browser hoặc thư viện HTTP tạo boundary; ở backend, giới hạn tài nguyên, kiểm tra quyền và lưu tệp an toàn. Khi gặp lỗi, xác định rõ phần sai là **header tổng request, delimiter, part header, part content, schema hay trạng thái nghiệp vụ**.

**Tài liệu chuẩn tham khảo:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 2046 (*Multipurpose Internet Mail Extensions, Part Two: Media Types*, phần multipart syntax); RFC 9110 (*HTTP Semantics*, methods, content, status); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*). Với browser `FormData` và `fetch`, tham khảo WHATWG HTML/Fetch; với Spring Boot và curl, kiểm tra tài liệu đúng phiên bản và các giới hạn triển khai thực tế.
