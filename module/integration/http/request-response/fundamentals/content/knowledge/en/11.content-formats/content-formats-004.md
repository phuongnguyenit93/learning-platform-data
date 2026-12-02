# Dữ liệu nhị phân và lựa chọn application/octet-stream

Trong giao tiếp HTTP, **mọi body đều được truyền dưới dạng byte**, kể cả JSON, HTML và văn bản thuần. Tuy vậy, khi nói “dữ liệu nhị phân”, lập trình viên thường muốn nhấn mạnh rằng những byte đó **không được diễn giải trực tiếp như chuỗi văn bản** mà thuộc một tệp hoặc định dạng có cấu trúc ở mức byte: ảnh, âm thanh, video, tài liệu PDF, tệp nén, hoặc một định dạng riêng của ứng dụng.

Bài này thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nội dung tập trung vào cách nhận diện, gửi, nhận và lưu dữ liệu nhị phân qua hành trình HTTP request–response; khi nào chọn media type cụ thể, khi nào chọn `application/octet-stream`; và cách những header như `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Content-Length`, `Range`, `Accept` ảnh hưởng đến xử lý client–server.

## 1. “Nhị phân” trong HTTP thực sự nghĩa là gì?

Ví dụ một request gửi JSON:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"quantity":2}
```

Body JSON khi gửi trên mạng cũng là byte, chẳng hạn ký tự `{` có giá trị byte ASCII/UTF-8 `7B` (hex). Khác biệt nằm ở **ngữ nghĩa**: `application/json` nói với bên nhận rằng phải giải mã văn bản theo quy tắc JSON rồi dùng JSON parser.

Với tệp ảnh PNG, dãy byte có thể bắt đầu bằng:

```text
89 50 4E 47 0D 0A 1A 0A ...
```

Đó là **cách trình bày bằng số hex của các byte**, không phải chuỗi ký tự `"89 50 4E ..."` nằm trong tệp. Nếu cố giải mã ảnh PNG bằng UTF-8 rồi xử lý như văn bản, dữ liệu có thể bị lỗi hoặc mất byte. Cần giữ nguyên dãy byte và đưa cho bộ giải mã ảnh phù hợp.

Trong HTTP, media type cho biết cách hiểu representation:

| Header `Content-Type` | Cách hiểu body |
|---|---|
| `text/plain; charset=utf-8` | Giải mã byte thành văn bản thuần |
| `application/json` | Đọc JSON theo quy tắc encoding và cú pháp JSON |
| `image/png` | Đọc như ảnh PNG |
| `application/pdf` | Đọc như tài liệu PDF |
| `application/zip` | Đọc như tệp ZIP |
| `application/octet-stream` | Dãy byte tổng quát, **không cung cấp định dạng chuyên biệt** |

Không có một “cờ binary” riêng trong cú pháp HTTP để thay thế `Content-Type`. Media type và hợp đồng ứng dụng mới cho biết cách diễn giải các byte.

## 2. `application/octet-stream` có nghĩa gì?

`application/octet-stream` là một media type trong nhóm `application`. Từ **octet** chỉ một nhóm tám bit — trong ngữ cảnh này là một **byte**. Media type đó biểu thị **dữ liệu byte tùy ý** thay vì khẳng định một cấu trúc chuyên biệt như PNG, JSON hoặc PDF.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream

...các byte tùy ý...
```

Dòng `...các byte tùy ý...` chỉ là chú thích minh họa, **không phải body thực tế**. Body có thể chứa byte `00`, `FF`, các byte không in được hay bất cứ chuỗi byte nào.

Cần hiểu chính xác:

- `application/octet-stream` **không có nghĩa là dữ liệu đã được mã hóa, nén hay bảo vệ**.
- Nó **không tự tiết lộ** body là ảnh, PDF, ZIP, executable hay định dạng nội bộ.
- Nó **không đảm bảo** trình duyệt sẽ bắt buộc tải xuống thay vì hiển thị; cách xử lý còn tùy ngữ cảnh, `Content-Disposition` và chính sách của client.
- Nó có thể được dùng khi định dạng **không biết**, chưa đăng ký media type cụ thể hoặc hệ thống cố ý trao đổi các byte như dữ liệu opaque.
- Bên nhận muốn hiểu nội dung bên trong vẫn cần hợp đồng khác, metadata bổ sung hoặc quy tắc nhận diện được kiểm chứng.

Có thể xem `application/octet-stream` là cách nói: **“Đây là một chuỗi byte; đừng mặc định parse nó như JSON, HTML hay một định dạng văn bản.”**

## 3. Chọn media type cụ thể hay `application/octet-stream`?

Lựa chọn trước hết phải phản ánh **định dạng thực** của representation. Khi biết và có media type phù hợp, nên dùng type cụ thể.

| Trường hợp | Media type nên cân nhắc | Vì sao? |
|---|---|---|
| Tệp PNG | `image/png` | Client biết dùng trình giải mã PNG |
| Tệp JPEG | `image/jpeg` | Dùng định dạng ảnh JPEG |
| Tài liệu PDF | `application/pdf` | Hỗ trợ trình xem và xử lý PDF |
| Tệp ZIP | `application/zip` | Xác định định dạng lưu trữ ZIP |
| Tệp MP4 | `video/mp4` | Client biết đây là media video MP4 |
| Văn bản thuần UTF-8 | `text/plain; charset=utf-8` | Có thể giải mã chính xác thành ký tự |
| Dữ liệu JSON | `application/json` | Có thể parse thành các giá trị JSON |
| Tệp byte độc quyền chưa có media type được thỏa thuận | `application/octet-stream` | Không giả định một parser tiêu chuẩn |
| Tệp không xác định loại sau khi kiểm tra metadata | `application/octet-stream` | Giữ dữ liệu ở dạng byte tổng quát |

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Chuẩn bị gửi body HTTP"] --> B{"Biết định dạng thực của byte?"}
    B -->|Có| C{"Có media type phù hợp?"}
    C -->|Có| D["Dùng media type cụ thể: image/png, application/pdf, ..."]
    C -->|Chưa| E["Dùng application/octet-stream và tài liệu hóa hợp đồng"]
    B -->|Không| F["Dùng application/octet-stream nếu cần gửi byte opaque"]
    D --> G["Gửi đúng Content-Type và byte thực tế"]
    E --> G
    F --> G
```

Nếu API cố ý thiết kế một endpoint nhận **blob không quan tâm định dạng bên trong**, `application/octet-stream` là lựa chọn hợp lý dù người gọi có thể biết đó là tệp gì. Tuy nhiên, nếu hệ thống cần preview, validation hoặc chọn parser theo tệp, cần có **metadata đáng tin cậy** về định dạng hoặc media type chuyên biệt ở nơi thích hợp.

**Không nên dùng `application/octet-stream` chỉ vì body “có vẻ phức tạp”.** XML, JSON, PDF, ZIP đều có định dạng và media type riêng. Một request JSON sai header có thể khiến server trả `415 Unsupported Media Type` dù body có cú pháp JSON hợp lệ.

## 4. `Content-Type` mô tả body, không phải phần mở rộng tệp

Xét URL:

```http
GET /downloads/report.pdf HTTP/1.1
Host: files.example.test
Accept: application/pdf
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf

...các byte PDF...
```

Client không nên dựa **duy nhất** vào phần đuôi `.pdf`. Những trường hợp dễ gặp:

- URL `/files/1234` có thể trả `application/pdf` hoàn toàn bình thường.
- URL kết thúc `.pdf` có thể bị redirect sang trang đăng nhập HTML.
- Reverse proxy có thể trả body lỗi `text/html` khi tệp không tồn tại.
- Một file có tên `photo.png` nhưng chứa byte không phải PNG — tên tệp không chứng minh định dạng.

Tên tệp, đường dẫn và media type là ba nguồn thông tin khác nhau. **Header không thay thế việc kiểm tra byte thực tế**, và chữ ký byte (“magic bytes”) cũng chỉ là một tín hiệu nhận diện, chưa tự đảm bảo tệp an toàn hay hợp lệ.

### Dùng `application/octet-stream` cho một tệp PDF có sai không?

Đây là một cách khai báo tổng quát, có thể phù hợp nếu server cố tình trả một blob opaque để client tải về mà không quan tâm định dạng. Nhưng nếu mục tiêu là cho client nhận diện và mở PDF, `application/pdf` **truyền đạt chính xác hơn**. Đổi media type không làm thay đổi byte của tệp, mà thay đổi thông tin để bên nhận quyết định cách xử lý.

## 5. Tải tệp: `Content-Type` và `Content-Disposition`

Một response tải tệp có thể dùng:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 1024

...1024 byte của tệp PDF...
```

Các thành phần có vai trò riêng:

| Thành phần | Ý nghĩa |
|---|---|
| `Content-Type: application/pdf` | Byte mang định dạng PDF |
| `Content-Disposition: attachment` | Gợi ý client xử lý dưới dạng tệp đính kèm/tải xuống |
| `filename="report.pdf"` | Tên tệp được đề xuất |
| `Content-Length: 1024` | Độ dài phần nội dung được thông báo là 1024 byte (trong trường hợp này) |

`Content-Disposition` còn có dạng `inline`, gợi ý nội dung có thể hiển thị trong ngữ cảnh hiện tại nếu client hỗ trợ. Việc browser có hiển thị PDF ngay trên trang hay tải xuống còn phụ thuộc cài đặt trình duyệt, chính sách bảo mật và ngữ cảnh truy cập.

Với blob opaque, response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="backup.bin"

...các byte của bản sao lưu...
```

Khi tên tệp chứa ký tự ngoài ASCII, `Content-Disposition` có thể sử dụng cú pháp tham số mở rộng `filename*` theo RFC 6266/RFC 5987, ví dụ:

```http
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
```

Ở đây `filename*` biểu diễn tên `báo-cáo.pdf` bằng UTF-8 percent-encoding; `filename` là phương án dự phòng ASCII. `filename*` không phải charset của body.

**Lưu ý an toàn:** tên tệp từ response là dữ liệu không tin cậy. Ứng dụng lưu xuống ổ đĩa cần kiểm tra/sanitize tên, tránh path traversal, tên đặc biệt và ghi đè ngoài thư mục dự kiến. Client không nên cho phép giá trị `filename` tự quyết định đường dẫn tuyệt đối để ghi tệp.

## 6. Gửi byte nhị phân trong request

Có thể gửi trực tiếp một chuỗi byte làm body của request, ví dụ API hỗ trợ tải lên theo URL định danh tài nguyên:

```http
PUT /files/abc123 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 4

[body có byte hex: 00 FF 10 7F]
```

Đây là bản diễn giải **dành cho người đọc**, không phải raw HTTP gửi y nguyên: phần trong dấu ngoặc vuông là mô tả bốn byte, không phải văn bản gửi trên mạng. `Content-Length: 4` đếm đúng số **byte** trong body.

Server có thể đáp:

```http
HTTP/1.1 201 Created
Location: /files/abc123
Content-Length: 0
```

Ví dụ này minh họa một hợp đồng API giả định: client gửi bốn byte không có cấu trúc mà server cần biết; server tạo một tài nguyên lưu trữ. `PUT` diễn đạt ngữ nghĩa đặt trạng thái tài nguyên tại URI, còn `application/octet-stream` diễn đạt dạng body — **hai lớp ý nghĩa khác nhau**. Ứng dụng có thể chọn `POST` hoặc cách thiết kế khác tùy hợp đồng.

### Gửi file bằng `curl`

Giả sử đã có tệp `payload.bin` trên máy:

```bash
curl -i -X PUT 'https://api.example.test/files/abc123' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload.bin
```

- `--data-binary @payload.bin` đọc và gửi **byte gốc** của tệp.
- `Content-Type` thông báo server rằng body là chuỗi byte tổng quát.
- `-X PUT` chọn method PUT cho endpoint minh họa.
- `-i` giúp xem response header và status.

Không dùng `--data-urlencode` hoặc biến nội dung tệp nhị phân thành chuỗi ký tự rồi ghép vào URL; các bước như vậy có thể làm thay đổi byte và không tương thích với hợp đồng gửi raw binary.

### Tải byte về file bằng `curl`

```bash
curl -L \
  -D response-headers.txt \
  -o downloaded.bin \
  'https://api.example.test/files/abc123'
```

`-o` ghi body ra tệp, tránh in các byte nhị phân lên terminal. `-D` ghi response headers để kiểm tra; `-L` theo redirect khi server có trả chuyển hướng. Khi dùng với URL thực, cần xem status/headers cuối cùng để tránh lưu nhầm trang lỗi HTML thành `downloaded.bin`. `curl` có những tùy chọn bổ sung để coi status lỗi HTTP là thất bại, nhưng bản thân việc lưu file chưa chứng minh dữ liệu đúng định dạng.

Các host `example.test` trong bài là tên giả định, không phải dịch vụ thật để gọi.

## 7. Raw binary khác gì `multipart/form-data`?

Nếu API nhận **một body gồm byte của đúng một tệp**, có thể chọn `application/octet-stream` hoặc media type cụ thể cho toàn body. Nếu client gửi một form có nhiều trường hoặc nhiều file trong cùng request, thường dùng `multipart/form-data`.

Ví dụ rút gọn:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=demo123

--demo123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=utf-8

Bản sao lưu
--demo123
Content-Disposition: form-data; name="file"; filename="backup.bin"
Content-Type: application/octet-stream

[byte của tệp backup.bin]
--demo123--
```

Phần `[byte của tệp backup.bin]` vẫn chỉ là **placeholder**, không phải văn bản cần gửi. Thông điệp multipart thật dùng ranh giới và xuống dòng CRLF theo định dạng MIME.

Cần phân biệt:

- `Content-Type: multipart/form-data; boundary=demo123` ở **toàn request** chỉ cách chia body thành các part.
- `Content-Type: application/octet-stream` nằm **trong part file** mô tả dữ liệu của part đó.
- `Content-Disposition: form-data; name="file"; filename="backup.bin"` cung cấp tên trường và tên tệp theo cú pháp multipart; không phải `Content-Disposition: attachment` ở cấp toàn response.
- Nếu biết part chứa PNG, có thể khai báo `Content-Type: image/png` **trong part đó**, thay cho `application/octet-stream`.
- Khi dùng `FormData` của trình duyệt hoặc thư viện HTTP, thường nên để thư viện tự tạo `boundary`; tự đặt header sai `boundary` sẽ làm server parse thất bại.

`multipart/form-data` là **một cấu trúc bao chứa nhiều phần**, còn `application/octet-stream` là **một media type cho dãy byte tổng quát**. Hai khái niệm có thể xuất hiện đồng thời ở hai cấp độ khác nhau.

## 8. Byte gốc, charset và `Content-Encoding`

Không nên gắn `charset=utf-8` cho dữ liệu nhị phân tùy ý rồi cố ép byte thành string. `charset` chỉ có ý nghĩa với những media type/định dạng hỗ trợ cách giải mã ký tự. `application/octet-stream` không định nghĩa cách biến byte thành ký tự Unicode.

Xét response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Encoding: gzip

...các byte gzip-encoded PDF...
```

`Content-Type: application/pdf` cho biết **representation sau giải content coding** là PDF. `Content-Encoding: gzip` nói byte của representation đã được nén bằng gzip khi gửi. Client cần giải gzip phù hợp trước khi xử lý byte PDF.

Ngược lại:

```http
Content-Type: application/gzip
```

mô tả **một tệp ở định dạng gzip** mà ứng dụng có thể muốn lưu nguyên dạng. Hai header này có ngữ nghĩa khác nhau: `application/gzip` là media type; `gzip` trong `Content-Encoding` là content coding.

| Khái niệm | Header/ví dụ | Điều nó cho biết |
|---|---|---|
| Định dạng | `Content-Type: application/octet-stream` | Byte không có subtype chuyên biệt |
| Nén representation | `Content-Encoding: gzip` | Cần giải content coding để lấy byte nội dung gốc |
| Bộ mã ký tự | `charset=utf-8` trên media type phù hợp | Cách giải mã byte thành ký tự, không dùng để parse mọi binary |
| Ngôn ngữ nội dung | `Content-Language: vi` | Ngôn ngữ tự nhiên, không phải encoding |
| Độ dài body | `Content-Length` | Độ dài tính bằng byte theo ngữ nghĩa HTTP, không phải số ký tự |
| Framing HTTP/1.1 | `Transfer-Encoding: chunked` | Cơ chế phân định truyền tải, không phải định dạng tệp |

**Điểm thực hành:** `Content-Length` khi có phải phù hợp với byte thực tế được truyền trong phạm vi thông điệp; nếu `Content-Encoding` nén nội dung thì kích thước có thể khác kích thước file sau giải nén. Với HTTP/2 và HTTP/3, frame được xử lý khác HTTP/1.1, nhưng byte body và media type vẫn giữ nguyên ý nghĩa.

## 9. Khi `Content-Length` không có hoặc byte đến theo dòng

Một file lớn không nhất thiết được ứng dụng nạp hết vào RAM trước khi gửi. Server có thể **stream dữ liệu** từng phần. Khi đó:

- `Content-Length` có thể được biết trước và gửi, hoặc có thể không có tùy giao thức/cách truyền.
- HTTP/1.1 có thể dùng `Transfer-Encoding: chunked` khi phù hợp; HTTP/2 và HTTP/3 dùng cơ chế framing riêng, không dùng chunked transfer coding như HTTP/1.1.
- Những “chunk” của transport **không phải** phân đoạn logic của file hoặc object nghiệp vụ; parser/decoder không được tự hiểu mỗi chunk là một record hoàn chỉnh.
- Phía nhận phải nhận và ghép đúng luồng byte, xử lý lỗi giữa chừng; không đọc file nhị phân bằng API dành riêng cho các dòng text nếu hợp đồng chỉ nói đó là bytes.

Tải file 2 GB bằng cách nhận toàn bộ thành một `byte[]` có thể dùng nhiều bộ nhớ và gây lỗi. Streaming bằng `InputStream` hoặc viết trực tiếp đến file phù hợp hơn, nhất là khi không cần truy cập tất cả byte cùng lúc.

Lựa chọn stream còn giúp tách **lỗi network** khỏi **lỗi parse nội dung**: request có thể nhận được status `200` rồi kết nối đứt giữa chừng; việc đã đọc header thành công chưa đảm bảo file được tải đủ.

## 10. Byte-range request: chỉ tải một phần dữ liệu

HTTP hỗ trợ **range request** để client xin một đoạn byte của representation, thường hữu ích với download tiếp tục, trình phát media hoặc truy cập file lớn.

Giả sử một representation gồm tám byte:

```text
Vị trí byte:  0  1  2  3  4  5  6  7
Giá trị hex:  00 FF 10 7F 20 21 22 23
```

Client xin bốn byte đầu:

```http
GET /files/sample.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-3
Accept: application/octet-stream
```

Server **nếu hỗ trợ và chấp nhận range** có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-3/8
Content-Length: 4

[body: byte 00 FF 10 7F]
```

Đoạn body trong ngoặc vuông chỉ là mô tả bốn byte thực tế, không phải chuỗi văn bản. Cách đọc:

- `Range: bytes=0-3` xin byte vị trí 0 đến 3, **bao gồm cả hai đầu**.
- `206 Partial Content` cho biết response chỉ chứa phần được chọn.
- `Content-Range: bytes 0-3/8` cho biết đoạn trả về và tổng kích thước 8 byte của representation.
- `Content-Length: 4` cho biết độ dài phần body trong ví dụ.

Server có thể bỏ qua `Range` và trả **`200 OK` với toàn bộ representation**. Nếu range không thỏa mãn, server có thể trả `416 Range Not Satisfiable`, kèm thông tin `Content-Range: bytes */8` trong trường hợp thích hợp.

Khi tải tiếp hoặc ghép nhiều đoạn, phải kiểm tra status, `Content-Range`, thứ tự byte và **cùng phiên bản tài nguyên**. `ETag` hoặc `If-Range` có thể giúp xác định tài nguyên có thay đổi giữa các lần đọc. Không được cứ thấy `206` rồi lưu đoạn vào vị trí 0 như một tệp hoàn chỉnh.

Nếu representation có `Content-Encoding`, các byte range được áp dụng trên representation **đã được content-encode** theo ngữ nghĩa HTTP; không được tùy tiện dùng offset trên file đã giải nén để suy ra byte range truyền tải.

### Cache và tải lại

File nhị phân cũng có thể được cache bằng `Cache-Control`, `ETag` và các quy tắc HTTP caching. Một request có điều kiện như `If-None-Match` có thể nhận `304 Not Modified`; response này **không có body** và cho phép tái sử dụng representation đã cache khi các điều kiện hợp lệ.

Đừng nhầm `ETag` với checksum bảo mật: ETag là **validator** do server chọn, không được mặc định là SHA-256 hay bằng chứng file không bị sửa đổi độc hại.

## 11. Các status code khi gửi hoặc nhận dữ liệu nhị phân

| Status | Ngữ cảnh có thể gặp | Việc client cần làm |
|---|---|---|
| `200 OK` | Tải representation đầy đủ | Kiểm tra `Content-Type`, body và quy tắc lưu |
| `201 Created` | Tạo file mới qua upload | Đọc `Location`/metadata nếu có, theo hợp đồng |
| `204 No Content` | Cập nhật thành công và không trả body | Không cố ghi file hay parse JSON từ body rỗng |
| `206 Partial Content` | Trả một đoạn byte theo Range | Xác minh `Content-Range` trước khi ghép file |
| `302 Found`, `307 Temporary Redirect`, `308 Permanent Redirect` | Chuyển tới URL khác | Kiểm tra redirect, method và chính sách gửi lại body |
| `304 Not Modified` | Validator cache xác nhận bản đang giữ | Không mong có body file mới |
| `400 Bad Request` | Request upload sai cấu trúc hoặc điều kiện khác | Đọc định dạng body lỗi thực tế |
| `406 Not Acceptable` | Server không cung cấp được representation phù hợp `Accept` và chọn trả 406 | Xem media type mà server hỗ trợ |
| `413 Content Too Large` | Payload request vượt giới hạn chấp nhận của server | Giảm kích thước hoặc dùng cơ chế upload phù hợp |
| `415 Unsupported Media Type` | Server không hỗ trợ media type/content coding của request | Kiểm tra `Content-Type` và body upload |
| `416 Range Not Satisfiable` | Byte range không thỏa mãn | Xem kích thước và phạm vi hợp lệ |
| `5xx` | Server/proxy lỗi | Kiểm tra status và body lỗi, có thể là HTML/JSON thay vì binary |

Một response lỗi có thể trả body theo **media type khác** file mà ứng dụng mong nhận. Chẳng hạn server trả `502 Bad Gateway` cùng `text/html`. Nếu client chỉ lưu body vào `download.pdf` và bỏ qua status, người dùng sẽ nhận một “file PDF” thực tế chứa trang HTML lỗi.

Redirect khi upload cần xử lý thận trọng: một số mã redirect có quy tắc thay đổi method ở client; `307` và `308` được định nghĩa để bảo toàn method khi tự động redirect. Việc upload lại body lớn cũng cần nguồn dữ liệu có thể đọc lại và chính sách xác thực phù hợp.

## 12. Dùng Java HTTP Client để nhận file nhị phân

Ví dụ Java 11+ tải một blob xuống file. Bài này cố ý dùng `BodyHandlers.ofInputStream()` để giữ dữ liệu ở dạng byte và có thể kiểm tra status trước khi ghi file:

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Locale;

public class BinaryDownload {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/files/abc123"))
            .header("Accept", "application/octet-stream")
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream()
        );

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                    "Unexpected HTTP status: " + response.statusCode()
                );
            }

            String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .toLowerCase(Locale.ROOT);

            if (!contentType.split(";", 2)[0].trim()
                    .equals("application/octet-stream")) {
                throw new IllegalStateException(
                    "Unexpected Content-Type: " + contentType
                );
            }

            Path destination = Path.of("downloaded.bin");
            long bytesWritten = Files.copy(
                body,
                destination,
                StandardCopyOption.REPLACE_EXISTING
            );

            System.out.println("Downloaded bytes: " + bytesWritten);
        }
    }
}
```

Ví dụ kiểm tra status bằng `200` vì chương trình mong **tệp đầy đủ**. Response `206` đòi hỏi logic xử lý byte range riêng; response `204` không có dữ liệu để tải. Địa chỉ `api.example.test` chỉ minh họa; cần thay bằng endpoint thật và điều chỉnh media type theo hợp đồng.

Đây là cách xử lý byte an toàn hơn kiểu sau:

```java
// KHÔNG nên làm với dữ liệu nhị phân tùy ý:
String text = new String(binaryBytes, java.nio.charset.StandardCharsets.UTF_8);
byte[] changed = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

Các byte vốn không phải văn bản UTF-8 hợp lệ có thể bị thay bằng ký tự Unicode thay thế rồi encode lại, khiến byte khác ban đầu. Đối với file nhị phân, giữ `byte[]`, `InputStream`, `OutputStream` hoặc API file tương ứng thay vì ép thành string.

### Gửi tệp bằng Java

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

public class BinaryUpload {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/files/abc123"))
            .header("Content-Type", "application/octet-stream")
            .PUT(HttpRequest.BodyPublishers.ofFile(Path.of("payload.bin")))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Upload HTTP status: " + response.statusCode());
    }
}
```

`BodyPublishers.ofFile` gửi byte gốc từ file; `Content-Type` phải khai báo tường minh theo endpoint. `BodyHandlers.discarding()` bỏ qua body response, phù hợp ví dụ chỉ cần status; ứng dụng thật cần xử lý lỗi và metadata trả về theo hợp đồng.

### Khi nào dùng `ofByteArray`?

`BodyHandlers.ofByteArray()` đơn giản khi file nhỏ và cần xử lý toàn bộ byte trong bộ nhớ. Với file lớn, `ofInputStream()` hoặc `ofFile(...)` giúp giảm nhu cầu giữ toàn bộ dữ liệu trong RAM. Cần tính đến kích thước tối đa cho phép, giới hạn lưu trữ, thời gian truyền và chính sách retry của hệ thống.

## 13. Kiểm tra định dạng và an toàn của file

**Không tin tuyệt đối vào `Content-Type` mà client upload khai báo.** Người gửi có thể cố ý hoặc vô tình đặt:

```http
Content-Type: image/png
```

nhưng gửi byte không phải PNG. Tên file `image.png` cũng không chứng minh nội dung là PNG. Để nhận file an toàn:

1. **Giới hạn kích thước** request và file, số part multipart, thời gian truyền và dung lượng lưu trữ.
2. **Cho phép danh sách loại file** phù hợp nghiệp vụ; kiểm tra media type khai báo, dấu hiệu định dạng và phân tích thật bằng parser/thư viện an toàn nếu cần.
3. **Không dựa riêng vào “magic bytes”.** Một tiền tố đúng chưa chứng minh toàn bộ file hợp lệ, và file có thể được thiết kế để có nhiều cách diễn giải.
4. **Lưu file vào thư mục có kiểm soát** và tạo tên file do server quản lý; không ghép trực tiếp `filename` do người dùng cung cấp thành đường dẫn lưu.
5. **Không tự động thực thi** nội dung vừa tải lên hoặc tải xuống. Với loại file có khả năng chạy code hay chứa nội dung chủ động, áp dụng chính sách an toàn của hệ thống.
6. **Kiểm tra tính toàn vẹn** khi ứng dụng có yêu cầu, chẳng hạn so sánh SHA-256 với giá trị mong đợi từ nguồn đáng tin cậy; đừng coi Content-Length hoặc ETag là checksum mật mã.
7. **Cấu hình response phù hợp** khi phục vụ nội dung do người dùng tải lên: media type chính xác, `Content-Disposition` khi muốn tải xuống và `X-Content-Type-Options: nosniff` trong ngữ cảnh trình duyệt để hạn chế suy đoán loại nội dung.

`application/octet-stream` có thể giúp client tránh diễn giải ngay dữ liệu như một định dạng văn bản đã biết, nhưng **không tự vô hiệu hóa nguy cơ từ nội dung** và không thay thế kiểm soát upload/download.

## 14. Các tình huống cần chẩn đoán

### Tình huống A: download thành tệp hỏng

Client gọi `GET /reports/42`, lưu thành `report.pdf` nhưng trình xem PDF báo lỗi. Response thực tế là:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"authentication required"}
```

**Cách xử lý:** kiểm tra status và `Content-Type` trước khi ghi tệp. Server đã trả thông tin lỗi JSON; việc đặt tên file đuôi `.pdf` không làm nội dung thành PDF.

### Tình huống B: server từ chối upload

```http
PUT /images/17 HTTP/1.1
Content-Type: application/octet-stream

...byte PNG...
```

Endpoint chỉ chấp nhận `image/png` và trả `415 Unsupported Media Type`. Phương án sửa là **khai báo đúng media type nếu byte thật là PNG và hợp đồng yêu cầu PNG**. Không được đổi header sang `image/png` nếu dữ liệu thực tế không phải PNG.

### Tình huống C: file lưu được nhưng dung lượng sai

Server thông báo body có 500.000 byte; client dùng một API đọc file như text UTF-8 rồi ghi lại. File mới có số byte khác và không mở được.

**Nguyên nhân có thể:** dữ liệu nhị phân bị giải mã ký tự và encode lại, làm thay đổi các byte không hợp lệ theo UTF-8. Sửa bằng luồng byte, sau đó kiểm tra kích thước và checksum nếu có giá trị tin cậy.

### Tình huống D: tải tiếp nhưng mất phần đầu

Client gửi `Range: bytes=1000-` và nhận `206 Partial Content`, sau đó ghi đè file cũ bằng body mới thay vì nối đúng vị trí.

**Cách xử lý:** kiểm tra `Content-Range` và validator, ghi đúng offset, kiểm tra phần nào đã có và chỉ ghép các đoạn thuộc cùng phiên bản representation.

### Tình huống E: trình duyệt không tải tệp như kỳ vọng

Server trả `Content-Type: application/octet-stream` nhưng trình duyệt hoặc ứng dụng vẫn hiển thị/nội suy theo cách riêng.

**Cách xử lý:** kiểm tra cách sử dụng tài nguyên, `Content-Disposition: attachment`, chính sách trình duyệt và yêu cầu bảo mật. Chỉ đặt `octet-stream` không phải cam kết tuyệt đối về hành vi tải xuống.

## 15. Bài tập tự kiểm tra

**Câu 1.** Endpoint trả byte tệp PNG và có thể khai báo `image/png`. Có nên mặc định dùng `application/octet-stream` vì PNG là nhị phân?

**Đáp án:** Không cần. `image/png` truyền đạt định dạng chính xác hơn nếu đó thật sự là PNG và client cần nhận diện nó. `application/octet-stream` dành cho byte tổng quát hoặc hợp đồng cố ý coi dữ liệu là opaque.

**Câu 2.** `Content-Type: application/octet-stream; charset=utf-8` có khiến body bất kỳ trở thành văn bản UTF-8 không?

**Đáp án:** Không. `octet-stream` không có ngữ nghĩa charset để giải mã byte tùy ý; thêm tham số không thể chuyển đổi nội dung.

**Câu 3.** Response có `Content-Type: application/pdf`, `Content-Encoding: gzip`. Bên nhận nên làm gì trước khi đưa dữ liệu vào PDF viewer?

**Đáp án:** Giải content coding gzip (nếu lớp HTTP chưa tự giải) để có byte PDF, rồi xử lý theo media type PDF.

**Câu 4.** Request `multipart/form-data` có một part file `Content-Type: application/octet-stream`. Media type của **toàn request** là gì?

**Đáp án:** `multipart/form-data` với tham số `boundary`. `application/octet-stream` chỉ mô tả nội dung của part file.

**Câu 5.** Response cho `Range: bytes=0-3` có status `206` và `Content-Range: bytes 0-3/8`. Có thể coi body là file hoàn chỉnh không?

**Đáp án:** Không. Body chỉ có bốn byte của representation tám byte; phải tiếp tục lấy các đoạn còn thiếu nếu muốn file đầy đủ.

**Câu 6.** Server gửi `Content-Disposition: attachment; filename="report.pdf"` nhưng `Content-Type: text/html` và body là trang lỗi. Nên lưu thành PDF?

**Đáp án:** Không. Trước hết kiểm tra status, media type và body thực tế. Tên file được đề xuất không chứng minh body là PDF.

## Ghi nhớ

- **Tất cả body HTTP đều là byte**; “nhị phân” nhấn mạnh cần bảo toàn byte và xử lý bằng bộ phân tích phù hợp, không ép mọi body thành chuỗi văn bản.
- **`application/octet-stream`** mô tả byte tổng quát, phù hợp khi không biết hoặc không muốn cam kết định dạng chuyên biệt. Nếu biết rõ PNG, PDF, ZIP, JSON…, hãy ưu tiên media type đúng khi hợp đồng cần thông tin đó.
- **`Content-Type`** mô tả loại nội dung; **`Content-Disposition`** gợi ý cách hiển thị/tải và tên file; **`Content-Encoding`** mô tả content coding; **`Content-Length`** đo byte chứ không đo số ký tự.
- Khi tải lên hoặc tải xuống, kiểm tra **status code, header và byte thực tế**; phân biệt file đầy đủ `200` với file từng phần `206`, và không nhầm `204`/`304` với response có body.
- Dùng **byte stream** với dữ liệu nhị phân lớn, kiểm tra kích thước, tính toàn vẹn và an toàn file theo hợp đồng ứng dụng.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Range, Content-Range và status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: validators và caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 2046 — Multipurpose Internet Mail Extensions (MIME) Part Two: Media Types, `4.5.1 application/octet-stream](https://www.rfc-editor.org/rfc/rfc2046.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 6266 — Use of the Content-Disposition Header Field in HTTP](https://www.rfc-editor.org/rfc/rfc6266.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml)
