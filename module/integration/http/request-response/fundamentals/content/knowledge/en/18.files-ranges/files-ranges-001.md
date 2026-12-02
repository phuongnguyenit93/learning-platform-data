# Tải lên tệp bằng nội dung nhị phân và bằng multipart/form-data

Khi một ứng dụng gửi tệp lên server, có hai cách tổ chức HTTP request rất phổ biến: **đặt trực tiếp các byte của tệp vào request content (raw binary)**, hoặc **gói tệp cùng các trường khác thành các phần của một body `multipart/form-data`**. Hai cách đều truyền dữ liệu qua HTTP, nhưng khác đáng kể ở cấu trúc body, cách định danh dữ liệu, cách client/server parse, giới hạn dung lượng và hợp đồng API.

Ví dụ, một ứng dụng đồng bộ ảnh có thể dùng `PUT /v1/files/f-42` với toàn bộ nội dung ảnh là body. Trong khi đó, form tạo hồ sơ thường gửi đồng thời `avatar`, `displayName` và `description` bằng `multipart/form-data`. Nếu chọn sai cách, client có thể gặp `400 Bad Request` vì thiếu boundary, `415 Unsupported Media Type` vì sai media type, hoặc server đọc cả gói multipart như thể đó là byte của tệp.

Bài thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, hiểu hai cách upload giúp thiết kế đúng request, xử lý phản hồi, cache/redirect, content negotiation và lỗi truyền tải, đồng thời chuẩn bị nền tảng để học tải từng phạm vi byte (*Range*) và truyền tệp lớn.

Sau bài học, bạn có thể:

- Phân biệt **body nhị phân trực tiếp** với **body multipart chứa nhiều part**.
- Đọc đúng `Content-Type`, `Content-Length`, `Content-Disposition`, `boundary`, part headers và dấu kết thúc multipart.
- Biết dùng `curl --data-binary`/`--upload-file` hoặc `curl -F`, cũng như `fetch` với `FormData`.
- Thiết kế API Java/Spring Boot nhận file qua input stream hoặc `MultipartFile` mà không lưu tùy tiện tên tệp do client cung cấp.
- Áp dụng giới hạn dung lượng, xác thực, phân quyền, kiểm tra nội dung, xử lý lỗi và retry an toàn.

## 1. Cùng là upload nhưng body có thể mang hai cấu trúc

HTTP có **method**, **target URI**, **request fields** và **content**. `Content-Type` mô tả media type của content. Nó không thay thế method hay URL; server phải xác định endpoint xử lý loại content nào dựa trên hợp đồng.

| Tiêu chí | Raw binary body | `multipart/form-data` |
|---|---|---|
| Cấu trúc tổng thể | Body thường chính là byte của một tệp/biểu diễn. | Body gồm **nhiều part** phân tách bằng boundary. |
| `Content-Type` toàn request | Thường `application/octet-stream` hoặc loại cụ thể như `image/png`. | `multipart/form-data; boundary=...`. |
| Tên tệp và metadata | Thường ở path, query hoặc header/API metadata riêng. | Có thể nằm trong `filename` của `Content-Disposition` ở part tệp. |
| Trường mô tả khác | Phải định nghĩa riêng: query/header/tài nguyên metadata hoặc request khác. | Có thể gửi thêm các part kiểu text, JSON, tệp khác. |
| Parser phía server | Đọc content byte stream. | Multipart parser tách part rồi cung cấp file/field. |
| Kích thước | Content là byte tệp (nếu không biến đổi representation). | Tổng content gồm byte tệp **và overhead của các part**. |
| Trường hợp dùng | Thay thế nội dung file tại URI rõ ràng, stream nhị phân, upload trực tiếp. | HTML form, upload avatar kèm trường mô tả, nhiều tệp một request. |

```mermaid
flowchart TD
    A[Client muốn upload] --> B{Body cần mang gì?}
    B -->|Một luồng byte của tệp| C[Raw binary content]
    B -->|Tệp cộng trường form hoặc nhiều tệp| D[multipart/form-data]
    C --> E[Endpoint đọc InputStream / raw body]
    D --> F[Multipart parser tách các part]
    E --> G[Xác thực, kiểm tra quyền, kích thước, nội dung]
    F --> G
    G --> H[Lưu an toàn rồi trả final HTTP response]
```

**Điểm phân biệt quyết định:** server không thể dùng `@RequestBody byte[]` để tự hiểu rằng trong đó có các field `file`, `description` và `tags` của multipart. Ngược lại, nếu client gửi byte PDF thô đến endpoint chỉ nhận multipart, parser sẽ không tìm được part có tên `file`.

## 2. Upload raw binary: body chính là byte của tệp

### 2.1. Một request tối giản có 3 byte

Giả sử file `hello.txt` chứa đúng ba byte ASCII `ABC`. Client có thể thay thế nội dung tài nguyên tại URI `/v1/files/f-42` bằng:

```http
PUT /v1/files/f-42 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 3

ABC
```

Trong ví dụ này:

- `PUT` yêu cầu tạo hoặc thay thế trạng thái tài nguyên đích theo ngữ nghĩa của endpoint.
- `/v1/files/f-42` xác định tài nguyên, **không** dựa vào tên file trong body.
- `Content-Type: application/octet-stream` thông báo content là byte dữ liệu tổng quát; server có thể yêu cầu một loại cụ thể khác.
- `Content-Length: 3` là **3 byte**, không phải 3 “ký tự Unicode” nói chung.
- Body sau dòng trống là **`ABC`**, không có boundary hay part header.

Nếu tài nguyên được tạo mới thành công bằng PUT, server có thể trả **`201 Created`**; nếu nội dung tài nguyên hiện có được thay thế thành công, server có thể trả **`200 OK`** hoặc **`204 No Content`** tùy response. Một ví dụ thay thế thành công:

```http
HTTP/1.1 204 No Content

```

`204` là final response **không chứa response content**. Nếu triển khai có cơ chế ETag, client có thể sử dụng validator để điều kiện hóa các lần thay đổi tiếp theo, nhưng server không được phát validator cho một PUT thành công theo cách mâu thuẫn với các điều kiện của HTTP về biến đổi biểu diễn.

> Khi xem khối HTTP ở dạng văn bản, hãy nhớ HTTP/1.1 trên wire sử dụng CRLF giữa các dòng. Ví dụ ba byte ở trên là minh họa đầy đủ về số byte content; công cụ HTTP sẽ đóng khung request đúng quy tắc thực tế.

### 2.2. Vì sao `application/octet-stream` không phải tên của mọi file?

`application/octet-stream` là media type nhị phân chung khi không biết hoặc không công bố loại cụ thể. Nhưng nếu contract API hỗ trợ loại được xác định rõ, client có thể gửi:

```http
PUT /v1/images/i-7 HTTP/1.1
Host: api.example.test
Content-Type: image/png

[các byte PNG thực tế, không hiển thị ở đây]
```

Đây là **đoạn logic lược framing**, không phải byte stream hoàn chỉnh. `Content-Type: image/png` chỉ là **lời khai của người gửi**. Server vẫn cần kiểm tra kiểu nội dung thực tế, độ an toàn và chính sách endpoint; đổi tên `virus.exe` thành `image.png` hoặc gửi header `image/png` không làm dữ liệu tự biến thành ảnh PNG.

Nếu client gửi media type không được endpoint hỗ trợ, server có thể trả **`415 Unsupported Media Type`**. Nếu media type phù hợp nhưng tệp bị hỏng hoặc vi phạm quy tắc nghiệp vụ, status thích hợp có thể là `400` hoặc `422` theo contract, không nhất thiết là `415`.

### 2.3. Định danh, filename, metadata nằm ở đâu?

Một raw body **không có trường metadata bên trong**. API phải quy định nơi chứa các thông tin khác:

```http
PUT /v1/users/u-42/avatar HTTP/1.1
Host: api.example.test
Content-Type: image/jpeg
If-Match: "avatar-v6"

[byte của ảnh JPEG]
```

Ví dụ trên là **đoạn logic** chưa hiển thị `Content-Length`/framing. Tài nguyên là avatar của user `u-42`, media type do header mô tả, và `If-Match` là HTTP precondition để ngăn ghi đè nhầm phiên bản.

Nếu ứng dụng cần tên gốc hoặc mô tả, có thể:

- Dùng một endpoint/tài nguyên metadata riêng.
- Định nghĩa một số field/query ứng dụng cho dữ liệu ngắn, không nhạy cảm.
- Dùng multipart thay vì raw nếu cần gửi nhiều trường đồng thời.
- Sử dụng một hợp đồng tạo tài nguyên qua POST trước, rồi PUT byte vào URL được trả về.

Không đưa JSON mô tả vào đầu raw byte stream rồi tự đoán vị trí kết thúc JSON trừ khi đó là **một định dạng payload riêng được tài liệu hóa rõ**. Hệ thống thông dụng sẽ không tự hiểu cách ghép ấy.

### 2.4. `PUT` khác `POST` khi gửi raw binary

**Cả PUT và POST đều có thể mang content nhị phân.** Sự khác biệt chính là **ngữ nghĩa method**, không phải “PUT là raw, POST là multipart”.

| Thiết kế | Ý định | Lưu ý |
|---|---|---|
| `PUT /v1/files/f-42` + raw bytes | Client biết URI và muốn tạo/thay thế tài nguyên đích. | PUT là idempotent về **hiệu ứng dự định**; cần kiểm tra quyền và precondition. |
| `POST /v1/files` + raw bytes | Server tạo ID mới hoặc xử lý byte theo contract. | POST không mặc định idempotent; nên có cơ chế chống tạo trùng khi cần retry. |
| `POST /v1/files` + multipart | Server nhận file và form metadata, tạo tài nguyên mới. | Phổ biến cho HTML forms, nhưng không bắt buộc với POST. |
| `PUT /v1/files/f-42` + multipart | API thay thế/cập nhật bằng một body nhiều part theo contract. | Có thể thiết kế, nhưng phải tài liệu hóa semantics rõ. |

Lưu ý rằng một request `PUT` có thể bị `412 Precondition Failed` khi `If-Match` không khớp, bất kể body raw hay multipart. **Media type không quyết định tính idempotent**.

## 3. `multipart/form-data`: body gồm các part

### 3.1. Vì sao cần multipart?

Một form tạo hồ sơ có thể gồm các trường:

- `displayName`: tên hiển thị dạng text;
- `avatar`: byte của ảnh JPEG;
- `note`: lời giới thiệu;
- `attachments`: một hoặc nhiều tệp.

Thay vì yêu cầu client phát minh định dạng ghép các phần, `multipart/form-data` dùng định dạng MIME multipart với một **boundary** đã công bố trong request `Content-Type`. Mỗi part có **header riêng** (ít nhất là `Content-Disposition` theo cách dùng form-data) và nội dung riêng.

### 3.2. Đọc một body multipart từng dòng

Ví dụ sau chỉ minh họa **cấu trúc MIME trong body**. Khi truyền HTTP/1.1 hoàn chỉnh, client còn phải đóng khung bằng `Content-Length` thích hợp hoặc cơ chế framing hợp lệ; các dấu xuống dòng trong multipart trên wire dùng CRLF.

**Request header khai báo boundary:**

```http
POST /v1/profiles HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=DemoBoundary42

```

**Body tương ứng:**

```text
--DemoBoundary42
Content-Disposition: form-data; name="displayName"

An
--DemoBoundary42
Content-Disposition: form-data; name="avatar"; filename="photo.txt"
Content-Type: text/plain

ABC
--DemoBoundary42
Content-Disposition: form-data; name="note"

Ảnh đại diện thử nghiệm
--DemoBoundary42--
```

Đây là ví dụ **text và tệp text để có thể quan sát dễ dàng**. Với ảnh JPEG thật, phần content của part chứa byte nhị phân, không phải chuỗi chữ `ABC`.

| Dòng/thành phần | Vai trò |
|---|---|
| `Content-Type: multipart/form-data; boundary=DemoBoundary42` | Thông báo cách tách part cho **toàn request**. |
| `--DemoBoundary42` | Delimiter mở đầu một part: tiền tố `--` + boundary. |
| `Content-Disposition: form-data; name="displayName"` | Phần form có tên `displayName`. |
| Dòng trống | Phân cách **header của part** và **content của part**. |
| `name="avatar"; filename="photo.txt"` | Part là field `avatar` và có tên file do client khai. |
| `Content-Type: text/plain` bên trong part | Media type **của riêng part**, không phải loại của toàn request. |
| `--DemoBoundary42--` | Delimiter **đóng** thông báo hết multipart body. |

Điều quan trọng là phân biệt:

1. **`Content-Type` của toàn request**: `multipart/form-data; boundary=...`.
2. **`Content-Type` của part**: ví dụ `image/png` hoặc `text/plain`.
3. **`Content-Disposition` trong part**: `form-data`, `name` và tùy trường hợp `filename`.

`boundary` phải phù hợp với delimiter thực tế. Một chuỗi tùy ý trong header mà không xuất hiện đúng trong body sẽ làm multipart parser không tách được các phần.

### 3.3. Cú pháp boundary và kết thúc

Với `boundary=DemoBoundary42`, delimiter mở part là `--DemoBoundary42`, còn delimiter cuối là `--DemoBoundary42--`. **Dấu `--` đầu dòng delimiter không nằm trong giá trị parameter `boundary`**.

Boundary phải được chọn để **không vô tình xuất hiện như một delimiter hợp lệ trong content**. Client HTTP/form library thường tạo boundary đủ phù hợp và quản lý việc escape/đóng gói. Tự nối chuỗi bằng tay dễ sai CRLF, dấu gạch ngang hoặc giá trị boundary.

Nếu boundary có các ký tự cần quote theo cú pháp parameter, client phải dùng cú pháp `Content-Type` hợp lệ. Không nên đoán cách đặt boundary bằng việc cắt chuỗi theo dấu bằng mà bỏ qua quoted values.

### 3.4. `Content-Disposition`: field name và filename

Trong `multipart/form-data`, từng part phải có `Content-Disposition: form-data` với parameter `name`. Part chứa file thường có `filename`, ví dụ:

```text
Content-Disposition: form-data; name="files"; filename="report.pdf"
Content-Type: application/pdf
```

Ý nghĩa:

- `name="files"`: tên field trong **hợp đồng form/API**.
- `filename="report.pdf"`: tên file do **client cung cấp**, thường chỉ để hiển thị hoặc lưu metadata.
- `Content-Type: application/pdf`: kiểu media type **được khai cho part**.

Không được tin `filename` để tạo đường dẫn trực tiếp trên server. Một client độc hại có thể khai `filename="../../config.yml"` hoặc dùng ký tự Unicode, dấu phân cách đường dẫn, tên đặc biệt hay chuỗi rất dài. Server nên tạo **storage key riêng**, chuẩn hóa tên hiển thị, giới hạn độ dài và loại bỏ thành phần đường dẫn.

RFC 7578 lưu ý về mã hóa tên tệp, gồm khả năng percent-encoding và những thực tế không đồng nhất giữa các client. Riêng tham số `filename*` theo cách mở rộng của RFC 5987 **không được sử dụng trong `multipart/form-data` theo RFC 7578**; đừng xây một parser mới dựa vào giả định mọi browser sẽ gửi nó.

### 3.5. Part text, part JSON và nhiều tệp

Body multipart có thể mang dữ liệu text thông thường hoặc các part khác như JSON:

```text
--DemoBoundary42
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"Báo cáo","category":"quarterly"}
--DemoBoundary42
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[byte PDF thực tế]
--DemoBoundary42--
```

Đây tiếp tục là **minh họa body**, không phải luồng byte đầy đủ. Khi một part JSON có `Content-Type: application/json`, ứng dụng cần có parser và hợp đồng cho part đó; không phải framework nào cũng tự bind text part hoặc file part như nhau.

**Nhiều file trong một field** thường được biểu diễn bằng **nhiều part cùng `name`**, ví dụ hai part đều có `name="files"` nhưng `filename` khác. RFC 7578 cho phép các part trùng tên; thứ tự part có thể có ý nghĩa với ứng dụng, và không nên tự động gộp làm mất phần tử. Cách đặt `files[]` là **quy ước của một số framework/client**, không phải yêu cầu bắt buộc của MIME hay HTTP.

### 3.6. Text charset và một vài giới hạn của chuẩn

Với text part, `Content-Type: text/plain; charset=UTF-8` có thể giúp server diễn giải byte. RFC 7578 còn mô tả cơ chế `_charset_` cho một số tình huống đặt charset mặc định của các text parts.

Không nên suy ra “mọi part text đều chắc chắn UTF-8” nếu client và server chưa có contract, cũng không dùng `Content-Transfer-Encoding: base64` như một yêu cầu mặc định cho upload qua HTTP. Theo RFC 7578, `Content-Transfer-Encoding` được xem là **không còn phù hợp/deprecated** trong bối cảnh HTTP hỗ trợ truyền byte 8-bit/binary.

## 4. So sánh byte thực tế và kích thước request

Với raw upload 3 byte:

```text
Content-Type: application/octet-stream
Body = ABC
=> request content = 3 byte
```

Với multipart chứa một part file `ABC`, **request content không còn chỉ 3 byte**. Nó bao gồm:

```text
--DemoBoundary42
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

ABC
--DemoBoundary42--
```

Các delimiter, `Content-Disposition`, part `Content-Type`, CRLF và byte tệp đều tính vào **kích thước toàn body**. Vì vậy:

- Giới hạn **mỗi file tối đa 5 MiB** khác giới hạn **toàn request tối đa 6 MiB**.
- Hai file 4 MiB vượt tổng 6 MiB dù từng file đều dưới 5 MiB.
- Nếu một tệp 5 MiB chạm đúng ngưỡng per-file, multipart body thường **lớn hơn 5 MiB** vì overhead.
- Nếu server kiểm tra `Content-Length`, phải tính **tổng content bytes theo framing**, không chỉ kích thước file mà Java `MultipartFile.getSize()` trả về.

`Content-Length` của HTTP, nếu có, là **độ dài request content theo byte** của phần body đã được mã hóa/truyền; không phải số ký tự và không phải số phần tử. Nếu client gửi HTTP/1.1 bằng `Transfer-Encoding: chunked`, tổng content có thể được biết dần khi đọc. Với HTTP/2/HTTP/3, content được chở bởi DATA frames thay vì dùng chunked transfer coding của HTTP/1.1.

**Server phải giới hạn byte thực nhận khi streaming**, không chỉ tin giá trị `Content-Length` do caller khai. Nội dung nén có thể mở rộng thành dữ liệu rất lớn sau giải nén, nên cần giới hạn cả dữ liệu **trước/sau giải mã**, độ sâu, số part và số phần tử nội bộ.

## 5. `curl`: gửi đúng raw binary và multipart

Các lệnh bên dưới minh họa với file `./report.pdf` hoặc `./avatar.png` đã có sẵn tại máy thực hành và server thử nghiệm `http://localhost:8080`. Nếu chưa có tệp/endpoint thì lệnh có thể lỗi; mục tiêu là hiểu **request tạo ra**, không khẳng định API giả định đã được triển khai. Chỉ sử dụng token thử nghiệm và che credentials nếu chia sẻ trace.

### 5.1. Raw binary bằng `--data-binary`

```bash
curl --http1.1 -i -v \
  -X PUT \
  -H 'Content-Type: application/pdf' \
  --data-binary @./report.pdf \
  'http://localhost:8080/v1/files/f-42'
```

`--data-binary @./report.pdf` yêu cầu curl đọc **byte gốc của tệp** và gửi trực tiếp làm content. `-X PUT` đặt method PUT; nếu chỉ dùng `--data-binary` mà không chỉ định method, curl thường chọn POST.

Request body là byte PDF, **không có** boundary hoặc `Content-Disposition`. Phía server phải thiết kế endpoint nhận `application/pdf` hoặc raw bytes tương ứng. Nếu endpoint chỉ nhận `multipart/form-data`, cùng body này có thể bị `415`.

**Đừng dùng `-d "$(cat file)"` hoặc phương thức chuyển byte qua chuỗi shell** để upload dữ liệu nhị phân. Các byte `NUL`, newline, encoding hoặc giới hạn shell có thể làm dữ liệu thay đổi.

### 5.2. Raw binary bằng `--upload-file`

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/pdf' \
  --upload-file ./report.pdf \
  'http://localhost:8080/v1/files/f-42'
```

Với HTTP URL, `--upload-file` (hay `-T`) thường dùng **PUT** để gửi nội dung tệp. Khác biệt với `--data-binary` nằm ở cách curl cấu hình upload và streaming, không phải ở một media type “upload” mới trong HTTP.

Kiểm tra trace để xác định method, `Content-Type`, `Content-Length` hoặc framing, và final response. Không giả định mọi endpoint POST tạo file đều chấp nhận PUT.

### 5.3. Multipart bằng `-F`/`--form`

```bash
curl --http1.1 -i -v \
  -F 'description=Quarterly report' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`-F` yêu cầu curl xây dựng một request **`multipart/form-data`**. Nó tự tạo boundary, từng part và `Content-Disposition`. `file=@./report.pdf` mang nghĩa **đọc file từ đĩa thành file part**; `type=application/pdf` gắn media type cho **part file**. `description=...` là part dạng form text.

Không tự gắn:

```text
Content-Type: multipart/form-data
```

mà bỏ mất `boundary`. Nếu tự đặt `Content-Type` tổng request không khớp boundary curl thực gửi, server có thể không parse được. Thường để `curl -F` tạo header phù hợp.

### 5.4. Nhiều file trong cùng field

```bash
curl --http1.1 -i \
  -F 'files=@./report-a.pdf;type=application/pdf' \
  -F 'files=@./report-b.pdf;type=application/pdf' \
  -F 'category=finance' \
  'http://localhost:8080/v1/files/batch'
```

Hai `-F 'files=...'` tạo hai part có cùng `name="files"`. Nếu backend khai nhận một mảng/list `files` thì có thể xử lý cả hai, tùy framework. Nó không phải raw body gồm hai file nối liền nhau không có delimiter.

### 5.5. JSON metadata trong multipart

```bash
curl --http1.1 -i \
  -F 'metadata={"title":"Report","category":"finance"};type=application/json' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files/with-metadata'
```

`metadata` ở đây là một **part JSON** với `Content-Type: application/json`. Một controller có thể bind riêng part đó thành DTO. Điều này khác với:

```http
POST /v1/files/with-metadata HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"metadata":{},"file":"..."}
```

Request JSON ở dưới là **một media type khác** và chỉ được hỗ trợ nếu API định nghĩa cách mã hóa file trong JSON (ví dụ base64 hoặc URI tham chiếu). Base64 làm tăng kích thước và chi phí parse; không tự xuất hiện chỉ vì có trường tên `file`.

### 5.6. Trường hợp thường gây hiểu nhầm: `--form` khác `--data-binary`

| Cách gọi | Body curl tạo ra | Endpoint cần hỗ trợ |
|---|---|---|
| `--data-binary @./report.pdf` | Raw byte PDF. | `application/pdf` hoặc raw byte contract. |
| `-F 'file=@./report.pdf'` | Multipart body chứa file part `file`. | `multipart/form-data`. |
| `-F 'file=<./report.pdf'` | File được đọc làm **giá trị field**, không phải file upload part với `filename` theo cùng cách `@`. | Form field semantics của API; không mặc định là file part. |
| `-F 'description=Hello'` | Text form part. | Tên field `description`. |

Muốn biết server thật sự nhận gì, hãy đối chiếu `Content-Type` **toàn request**, part headers (nếu có) và cấu hình handler ở endpoint. Không chỉ nhìn tên file trên máy client.

## 6. Trình duyệt: `FormData` và `fetch`

Trên web, trình duyệt cung cấp `FormData` để tạo multipart body. Ví dụ JavaScript:

```javascript
const fileInput = document.querySelector("#avatar");
const file = fileInput.files?.[0];
if (!file) {
  throw new Error("Chưa chọn tệp");
}

const form = new FormData();
form.append("displayName", "An");
form.append("avatar", file, file.name);

const response = await fetch("/v1/profiles", {
  method: "POST",
  body: form
});

if (!response.ok) {
  throw new Error("Upload thất bại: " + response.status);
}
```

**Không tự đặt `Content-Type: multipart/form-data` khi gửi `FormData` bằng `fetch`.** Browser cần tạo boundary và gắn nó vào header tương ứng; tự ghi header tổng quát mà thiếu boundary sẽ làm request và body không khớp.

Muốn gửi raw bytes từ browser khi API hỗ trợ:

```javascript
const fileInput = document.querySelector("#avatar");
const file = fileInput.files?.[0];
if (!file) throw new Error("Chưa chọn tệp");

const response = await fetch("/v1/users/u-42/avatar", {
  method: "PUT",
  headers: { "Content-Type": file.type || "application/octet-stream" },
  body: file
});

if (!response.ok) throw new Error("Upload thất bại: " + response.status);
```

Ở đây body là đối tượng `File`, được browser chuyển thành byte content; không có part `name="avatar"`. `file.type` là thuộc tính từ môi trường client, **không phải bằng chứng an toàn cho loại tệp**.

### 6.1. CORS và credentials

Khi website ở `https://app.example.test` gửi upload tới `https://api.example.test`, đây là một request **cross-origin**. Trình duyệt có thể thực hiện CORS preflight tùy method và các headers thực tế, ví dụ `PUT`, `Authorization` hoặc media type không thuộc nhóm CORS-safelisted.

`multipart/form-data` không tự chứng minh request được phép đọc response cross-origin hoặc được miễn CSRF. Với cookie phiên, backend cần kiểm tra quyền và áp dụng cơ chế phòng vệ CSRF phù hợp, không dựa riêng vào CORS. `curl` có thể gửi cùng request nhưng **không thực thi CORS policy của browser**.

Nếu ứng dụng dùng bearer token trong `Authorization`, hãy truyền qua HTTPS và cấu hình CORS/preflight đúng; không đưa token vào tên file, URL query hoặc metadata công khai.

## 7. Java/Spring Boot: nhận raw body

Với raw upload, một endpoint Spring MVC có thể nhận request content dưới dạng luồng thay vì bắt buộc đưa cả file vào `byte[]`. Đối với tệp lớn, **streaming** thường giúp tránh giữ trọn content trong heap.

Ví dụ minh họa việc đọc tối đa **10 MiB** theo số byte nhận thực tế:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/v1/files")
class RawFileController {
    private static final long MAX_BYTES = 10L * 1024 * 1024;
    private final FileStorage storage;

    RawFileController(FileStorage storage) {
        this.storage = storage;
    }

    @PutMapping(path = "/{fileId}",
                consumes = "application/octet-stream")
    ResponseEntity<Void> replace(
            @PathVariable String fileId,
            HttpServletRequest request) throws IOException {

        // Giả định đã xác thực/phân quyền trước khi gọi storage.
        try (InputStream in = request.getInputStream()) {
            storage.replaceFromStream(fileId, in, MAX_BYTES);
        } catch (FileLimitExceededException ex) {
            throw new ResponseStatusException(
                    HttpStatus.PAYLOAD_TOO_LARGE,
                    "File exceeds the allowed size");
        }
        return ResponseEntity.noContent().build();
    }
}
```

`FileStorage` và `FileLimitExceededException` là **thành phần ứng dụng cần tự triển khai**, không phải class của Spring. `replaceFromStream` phải **đếm byte khi đọc**, kiểm tra loại tệp và ghi vào vùng tạm an toàn, sau đó chỉ thay thế tài nguyên đích khi upload đầy đủ và hợp lệ. Nếu vượt ngưỡng hoặc bị ngắt giữa chừng, cần hủy phiên và dọn dữ liệu tạm; không để tệp nửa chừng thành tài nguyên hoàn chỉnh.

Logic đọc có giới hạn ở storage layer có thể dùng mẫu:

```java
long total = 0;
byte[] buffer = new byte[8192];
int n;
while ((n = input.read(buffer)) != -1) {
    if (n > maxBytes - total) {
        throw new FileLimitExceededException();
    }
    total += n;
    // Ghi đúng n byte vào đối tượng/tệp tạm, không gom hết vào RAM.
}
// Chỉ publish đối tượng sau khi đã kiểm tra xong.
```

Đây là **pseudocode Java của phần xử lý luồng**, trong đó `input`, `maxBytes`, đầu ra và exception do storage layer cung cấp. Khi triển khai thật phải kết hợp transaction/atomic move, checksum, quyền truy cập, cleanup và chống race condition.

### 7.1. `@RequestBody byte[]` có dùng được không?

Có. Spring có thể bind một raw body thành `byte[]` khi endpoint và converter hỗ trợ. Nhưng nếu body có thể lên tới hàng chục hoặc hàng trăm MiB, cách đó dễ cấp phát lượng RAM lớn; streaming hoặc direct-to-storage có giới hạn là thiết kế phù hợp hơn.

**Không phải mọi request qua `HttpServletRequest.getInputStream()` đều bypass buffering ở proxy/container.** Một CDN hoặc ingress có thể đã nhận/ghi tạm toàn body; bộ đếm ở service vẫn cần thiết nhưng không thay thế hạn mức ở chặng trước.

## 8. Java/Spring Boot: nhận multipart với `MultipartFile`

Spring MVC hỗ trợ binding multipart khi multipart resolver/container được cấu hình thích hợp. Ví dụ:

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record UploadResult(String id, String originalName) {}

@RestController
@RequestMapping("/v1/files")
class MultipartFileController {
    private final FileStorage storage;

    MultipartFileController(FileStorage storage) {
        this.storage = storage;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadResult> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam("description") String description)
            throws IOException {

        // Tên gốc là dữ liệu không đáng tin, chỉ nên lưu metadata
        // sau khi đã chuẩn hóa cho hiển thị.
        String clientFilename = file.getOriginalFilename();
        UploadResult saved = storage.saveMultipart(
                file.getInputStream(),
                file.getSize(),
                file.getContentType(),
                clientFilename,
                description);
        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`FileStorage` và `UploadResult` trong ví dụ là phần hợp đồng ứng dụng. `getOriginalFilename()` có thể trả `null` hoặc giá trị chứa path/ký tự bất thường; response `originalName` chỉ nên phản ánh tên đã được chuẩn hóa an toàn. `getContentType()` phản ánh **media type do request khai**, không phải kết quả xác minh byte file.

**Cần bổ sung trong ứng dụng thật:** authentication/authorization, kiểm tra quota, loại file thực, malware scan, chính sách extension, metadata, lưu trữ tạm và xử lý lỗi. Đừng ghi `file.getOriginalFilename()` trực tiếp thành đường dẫn trong thư mục upload.

### 8.1. Phần JSON riêng với `@RequestPart`

Nếu client gửi một part `metadata` kiểu JSON cùng part file, controller có thể có dạng:

```java
record FileMetadata(String title, String category) {}

@PostMapping(
    path = "/with-metadata",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<UploadResult> uploadWithMetadata(
        @RequestPart("metadata") FileMetadata metadata,
        @RequestPart("file") MultipartFile file)
        throws IOException {
    // Sử dụng validation phù hợp cho metadata và file.
    // Trả response sau khi lưu tệp theo quy tắc ứng dụng.
    return storage.saveWithMetadata(metadata, file);
}
```

Đoạn trên là **minh họa method trong controller có `storage`**, không phải class biên dịch độc lập. Client phải gửi part `metadata` đúng `Content-Type` (thường `application/json`) để converter có thể deserialize; một text field thông thường không tự động tương đương JSON part có media type chính xác.

### 8.2. Cấu hình giới hạn multipart

Ví dụ Spring Boot 3:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

Hai giới hạn này **khác nhau**: tệp có thể dưới 10 MB nhưng tổng các parts cộng overhead vượt 12 MB. Chúng **không tự đặt giới hạn tổng quát cho raw `application/octet-stream` hoặc JSON body**. Các giá trị `MB` do cấu hình DataSize diễn giải theo quy tắc của Spring; khi công bố API cần ghi rõ đơn vị và đo bằng byte ở test.

`MaxUploadSizeExceededException` có thể xuất hiện khi xử lý multipart quá giới hạn; một handler có thể ánh xạ thành **`413 Content Too Large`**. Tuy nhiên, proxy, gateway hoặc servlet container có thể từ chối body trước khi Spring controller/advice xử lý, nên không bảo đảm mọi trường hợp đều đi qua một exception handler.

### 8.3. Bộ nhớ và lưu trữ tạm

`MultipartFile` không bảo đảm toàn bộ file luôn nằm trong RAM hay luôn trên đĩa; hành vi phụ thuộc multipart resolver, container và cấu hình ngưỡng/tệp tạm. Dù framework đã tách part:

- Tránh gọi `file.getBytes()` cho mọi file lớn nếu không cần giữ trọn byte.
- Dùng `getInputStream()` hoặc cơ chế `transferTo` phù hợp, kết hợp kiểm soát giới hạn và quyền.
- File có thể chỉ tồn tại trong vòng đời request; cần lưu sang kho đích trước khi request kết thúc.
- Tệp tạm bị lỗi cần được dọn đúng cách; không được publish tệp chưa kiểm tra.

## 9. Status code: upload lỗi vì điều gì?

| Status | Trường hợp phù hợp | Client nên làm |
|---|---|---|
| **`201 Created`** | Server tạo tài nguyên file mới thành công. | Đọc `Location`/ID, tiếp tục sử dụng URI mới. |
| **`200 OK`** | Upload thành công và trả representation/metadata. | Đọc response theo contract. |
| **`204 No Content`** | Thay thế/cập nhật thành công không trả content. | Không cố parse JSON body của `204`. |
| **`202 Accepted`** | Server đã chấp nhận request để xử lý bất đồng bộ. | Theo dõi trạng thái, **chưa coi tệp đã xử lý xong**. |
| **`400 Bad Request`** | Multipart boundary sai, body không parse được, request malformed. | Kiểm tra framing, boundary, name và cú pháp part. |
| **`401 Unauthorized`** | Thiếu credentials hợp lệ. | Xử lý challenge/đăng nhập; không tiếp tục gửi token sai vô hạn. |
| **`403 Forbidden`** | Không có quyền upload vào tài nguyên/thư mục. | Kiểm tra quyền; không thay header giả để vượt quyền. |
| **`404 Not Found`** | Đường dẫn/tài nguyên đích không tồn tại hoặc bị ẩn. | Xác nhận URI. |
| **`409 Conflict`** | Xung đột trạng thái hoặc tài nguyên đã tồn tại theo contract. | Lấy lại trạng thái, đổi tên/ID hoặc giải quyết xung đột. |
| **`412 Precondition Failed`** | `If-Match`/điều kiện HTTP không khớp. | Đọc lại ETag và cập nhật có điều kiện. |
| **`413 Content Too Large`** | Content vượt hạn mức của một chặng hoặc ứng dụng. | Giảm kích thước, chia upload theo contract. |
| **`415 Unsupported Media Type`** | Request `Content-Type` không được hỗ trợ. | Đổi sang raw/multipart đúng contract, không chỉ sửa filename. |
| **`422 Unprocessable Content`** | Content hiểu được nhưng không xử lý được chỉ dẫn, ví dụ file không đáp ứng quy tắc nghiệp vụ. | Sửa dữ liệu và đọc mã lỗi cụ thể. |
| **`429 Too Many Requests`** | Vượt rate limit/quota tần suất. | Tôn trọng `Retry-After` khi có. |
| **`503 Service Unavailable`** | Dịch vụ tạm thời không phục vụ được. | Retry có backoff, xét idempotency và kết quả đã thực hiện. |

Không nên đánh đồng `413` với `415`. Một request 100 MiB đúng media type có thể là **413**, trong khi file 1 KiB gửi raw PDF đến endpoint chỉ nhận multipart có thể là **415**. Tương tự, `202 Accepted` **không khẳng định virus scan hoặc xử lý hậu kỳ đã hoàn tất**.

### 9.1. `Expect: 100-continue` cho upload lớn

Với HTTP/1.1, client có thể gửi headers với `Expect: 100-continue`, chờ một phản hồi tạm `100 Continue` trước khi gửi body. Server/gateway có thể trả final `413` hoặc `401` sớm nếu đã biết request không thể được chấp nhận:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=DemoBoundary42
Content-Length: 104857600
Expect: 100-continue

```

Đoạn trên chỉ là **request headers trước body**. `100 Continue` **không phải final success**; server vẫn có thể từ chối sau khi parse multipart hoặc kiểm tra tệp. Client không được chờ `100` mãi mãi, còn server vẫn phải đếm byte thực nhận ngay cả khi `Content-Length` đã được khai.

### 9.2. Problem Details để client hiểu lỗi

API có thể trả `application/problem+json` theo RFC 9457:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/file-too-large",
  "title": "File exceeds upload limit",
  "status": 413,
  "detail": "Maximum file size for this endpoint is 10 MiB.",
  "code": "FILE_TOO_LARGE"
}
```

Đây là **response logic** lược thông tin framing. `code` là **extension do API tự định nghĩa**, không phải field bắt buộc của RFC 9457. Không phản chiếu tên đường dẫn nội bộ, token, cookie hay toàn bộ dữ liệu tệp vào lỗi trả cho client.

## 10. An toàn khi nhận file: không chỉ là parse multipart

Tệp được upload là **dữ liệu không đáng tin**, ngay cả khi người dùng đã đăng nhập và request đúng `Content-Type`.

### 10.1. Tên file và đường dẫn

Không viết:

```java
// KHÔNG an toàn: originalFilename do client kiểm soát.
Path target = uploadDirectory.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

Thay vào đó, cần:

1. Tạo **ID/storage key** phía server, không dựa trực tiếp vào `filename`.
2. Lưu `originalFilename` như metadata **sau khi chuẩn hóa cho hiển thị**, không dùng để điều khiển path.
3. Áp dụng quota và quyền truy cập theo tài khoản/tenant.
4. Lưu trong vùng không thực thi, không tự phục vụ nội dung upload dưới hostname có đặc quyền của ứng dụng.
5. Nếu phải xử lý archive, chống **path traversal/Zip Slip**, file giải nén khổng lồ và số phần tử quá nhiều.

Không cần giữ tên gốc trong `Location` public nếu API đã có ID ổn định.

### 10.2. Kiểm tra loại nội dung thật và giới hạn xử lý

`Content-Type: image/png` hoặc part `Content-Type: application/pdf` chỉ là lời khai. Kiểm tra thực tế có thể bao gồm:

- Danh sách media type và extension cho phép **phù hợp nhu cầu**.
- Chữ ký file/magic bytes, cấu trúc định dạng và khả năng parser đọc tệp.
- Malware scan/quarantine khi loại dữ liệu và mức rủi ro yêu cầu.
- Giới hạn **raw bytes**, **decoded bytes**, độ sâu tệp nén, số file/part, kích thước tên/metadata.
- Quota lưu trữ theo user/tenant và tránh làm nghẽn đĩa tạm.
- Tự động xóa các upload tạm, lỗi hoặc quá hạn.

**Không chỉ dựa vào magic bytes**: file đa định dạng, metadata độc hại hoặc nội dung hợp lệ nhưng nguy hiểm vẫn có thể tồn tại. Nếu phục vụ lại file cho người dùng, đặt `Content-Type` phù hợp, `Content-Disposition` an toàn và chính sách `X-Content-Type-Options: nosniff` khi áp dụng để hạn chế diễn giải sai loại content.

### 10.3. Xác thực, phân quyền, CSRF, CORS

Một API upload cần xác thực nếu tài nguyên không công khai và kiểm tra quyền **trên đích cụ thể**: user A không được thay avatar của user B chỉ vì biết URI. API cần kiểm tra tenant và quyền sau khi xác thực token/cookie; `X-User-Id` tự khai không đủ.

Với ứng dụng web dùng cookie phiên, upload có thể là thao tác **thay đổi trạng thái** và cần chống CSRF theo mô hình phù hợp. CORS là quy tắc để browser chia sẻ response cross-origin, **không phải cơ chế xác thực**. Cross-origin upload dùng Bearer token hoặc custom headers có thể cần preflight; server phải xử lý preflight và actual request nhất quán mà không bỏ qua phân quyền.

### 10.4. Ghi nội dung atomically và không tạo file dở

Một luồng xử lý bền vững:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant T as Kho tạm / Quarantine
    participant S as Kho chính thức
    C->>A: Upload raw hoặc multipart
    Note over A: Xác thực, kiểm tra quyền và quota
    A->>T: Stream byte với giới hạn
    Note over T: Kiểm tra hash/format/scan theo chính sách
    alt Nội dung hợp lệ và đủ điều kiện
        T->>S: Publish/commit đối tượng
        A-->>C: 201 Created hoặc 200/204
    else Nội dung không hợp lệ hoặc vượt limit
        A->>T: Dọn tệp tạm
        A-->>C: 400/413/415/422...
    end
```

Sơ đồ thể hiện **một thiết kế tham khảo**, không bắt buộc mọi API phải dùng malware scanner hay cùng status. Nếu dùng `202 Accepted` để xử lý bất đồng bộ, client cần theo dõi **trạng thái xử lý** thay vì giả định đã publish ngay.

### 10.5. Hash/checksum và chống sửa dữ liệu trên đường truyền

HTTPS bảo vệ dữ liệu **trên các chặng TLS** khỏi kẻ thứ ba không được phép, nhưng không thay thế việc xác nhận nội dung tệp là đúng byte mà ứng dụng cần lưu. Có thể tính SHA-256 ở client và server, hoặc sử dụng các HTTP integrity fields như **`Content-Digest`** theo RFC 9530 nếu các thành phần hỗ trợ và hợp đồng đã quy định.

Client **không được tự đặt một chuỗi hash rồi xem là đã xác minh**. Backend phải tính lại digest trên byte thực nhận/được định nghĩa rõ qua content coding, so sánh và chỉ hoàn tất tài nguyên sau khi kiểm tra. Digest giúp phát hiện byte sai khác, **không thay thế authentication hoặc digital signature** khi cần chứng thực nguồn gốc.

## 11. Upload file lớn: streaming, timeout và retry

### 11.1. Đừng nạp toàn bộ dữ liệu vào RAM

Khi file có thể lớn, `byte[]` hoặc đọc toàn bộ request vào chuỗi dễ gây áp lực heap và GC. Streaming giúp đọc từng chunk với bộ đệm hữu hạn, nhưng vẫn phải:

- Đặt hạn mức **tổng byte nhận** ở proxy/connector và trong storage.
- Giới hạn **byte sau giải nén** nếu có `Content-Encoding`.
- Xử lý timeout, client ngắt mạng, disk full và cleanup.
- Không publish đối tượng cho tới khi kiểm tra hoàn tất.
- Kiểm soát số upload đồng thời, rate limit và quota.

Trong HTTP/1.1, `Transfer-Encoding: chunked` là cách **framing request content**, không phải giao thức upload có thể tiếp tục ở byte offset. HTTP/2 và HTTP/3 dùng DATA frames trên streams, cũng không tự có cơ chế **resumable upload**.

### 11.2. Nếu mạng rớt giữa upload?

Client gửi POST multipart, nhận lỗi kết nối trước final response. Server có thể:

- Chưa nhận đủ body và đã xóa dữ liệu tạm.
- Đã lưu file xong nhưng final response chưa tới client.
- Đã lưu byte vào kho tạm và đang xử lý bất đồng bộ.

Vì thế **không tự retry vô hạn** một POST tạo file nếu chưa có cơ chế chống tạo trùng. Một thiết kế có thể sử dụng **idempotency key** do API định nghĩa, client-generated resource ID với PUT, endpoint truy vấn trạng thái upload, hoặc phiên upload có offset/part number và checksum.

`Range: bytes=...` chủ yếu dùng để yêu cầu **một phần biểu diễn khi tải xuống bằng GET**. Nó **không tự định nghĩa** giao thức gửi từng phần của một upload. Tương tự, việc tự gắn `Content-Range` vào PUT thường không tạo ra “partial PUT” tương thích chung; nếu cần upload từng đoạn phải dùng một giao thức/endpoint có hợp đồng riêng.

### 11.3. Redirect và content upload có thể phát lại

Với `307 Temporary Redirect` hoặc `308 Permanent Redirect`, HTTP yêu cầu **giữ method** khi thực hiện redirect; việc gửi lại body lớn đòi hỏi client có nguồn dữ liệu có thể replay. Với `303 See Other` sau một POST tạo tài nguyên, client thường thực hiện GET tại URI mới để xem kết quả.

Đừng tự động chuyển bearer token, cookie hoặc tệp riêng tư tới một **origin khác** khi redirect mà chưa kiểm tra destination và chính sách. Với stream chỉ đọc được một lần, client có thể không phát lại body được; cần thiết kế API và client xử lý redirect có chủ đích.

## 12. Thực hành kiểm chứng ở client và server

Một bài kiểm thử tốt phải chạy qua cả **đường đi thật** nếu có CDN/ingress, không chỉ gọi localhost. Những kịch bản nên kiểm tra:

| Test case | Raw binary | Multipart | Kết quả cần xác minh |
|---|---|---|---|
| Tệp hợp lệ nhỏ | PUT/POST đúng endpoint | File part đúng tên | Final 200/201/204, byte lưu chính xác. |
| Body rỗng | 0 byte | File part rỗng hoặc thiếu part | Hợp đồng xử lý rõ: cho phép hay từ chối. |
| Sai `Content-Type` toàn request | Gửi JSON tới raw endpoint | Gửi raw tới multipart endpoint | Thường `415` nếu media type không hỗ trợ. |
| Boundary sai hoặc thiếu | Không áp dụng | Gửi body multipart nhưng header không khớp | Thường `400`/lỗi parser; không tạo file dở. |
| File lớn hơn quota | Byte stream vượt limit | File part hoặc tổng body vượt limit | Thường `413` và dọn dữ liệu tạm. |
| Nhiều file cùng field | Cần contract riêng | Nhiều part `name="files"` | Số part, thứ tự và metadata được xử lý đúng. |
| Filename độc hại | Metadata tùy API | `filename="../../x"` | Không thể ghi ngoài vùng upload. |
| Media type giả | `Content-Type: image/png` nhưng byte khác | Part `Content-Type` không khớp byte | Validation độc lập với lời khai của client. |
| Token không hợp lệ | Raw request | Multipart request | `401`/`403` theo lý do và không publish file. |
| Ngắt kết nối giữa chừng | Stream dang dở | Multipart không kết thúc | Dữ liệu tạm được dọn; trạng thái rõ ràng. |
| Cùng request lặp lại | PUT theo contract/idempotency | POST có nguy cơ tạo trùng | Retry không phá dữ liệu hoặc tạo nhiều bản ngoài ý muốn. |

### 12.1. Công thức phân tích một request thất bại

1. **Xác định method/URI:** endpoint đòi `PUT` raw hay `POST` multipart?
2. **Đọc `Content-Type` toàn request:** loại nhị phân hay `multipart/form-data; boundary=...`?
3. **Nếu multipart, kiểm tra part:** `name` đúng với `@RequestPart`, `filename` có/không, media type part và delimiter đóng có đúng?
4. **Xem byte và framing:** `Content-Length`, stream, tổng multipart, giới hạn từng file, limit CDN/ingress và backend.
5. **Kiểm tra bảo mật:** credentials, quyền resource, file signature, quota và chính sách nội dung.
6. **Đọc final status và response body:** `400`/`413`/`415`/`422`/`409`/`412` nói về nguyên nhân khác nhau.
7. **Tìm nguồn phát lỗi:** CDN/proxy có thể trả lỗi trước khi Spring controller nhìn thấy request.
8. **Nếu không có status:** xét DNS, TLS, timeout, reset stream/kết nối và kiểm tra trạng thái upload trước khi retry.

### 12.2. Log cần phản ánh những gì?

Ví dụ log cấu trúc **do ứng dụng tự định nghĩa**:

```text
requestId=req-501
method=POST
target=/v1/files
requestContentType=multipart/form-data
partCount=2
receivedContentBytes=1049110
verifiedMediaType=application/pdf
storageObjectId=f-42
responseStatus=201
```

Các giá trị trên chỉ minh họa. Không ghi toàn file, token, cookie hoặc filename riêng tư không cần thiết. Nếu ứng dụng chỉ thấy file sau khi proxy parse/buffer request, cần **log từ đúng chặng** để biết giới hạn nào đã bị chạm. `verifiedMediaType` chỉ nên xuất hiện khi ứng dụng thật sự đã xác minh định dạng.

## 13. Bài tập áp dụng và đáp án

### Bài 1 — Body là file hay multipart?

Request:

```http
PUT /v1/files/f-42 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 3

ABC
```

Đây có phải multipart một part không?

**Đáp án:** **Không.** Body chứa trực tiếp 3 byte `ABC`, không có `boundary`, `Content-Disposition` hoặc cấu trúc nhiều part.

### Bài 2 — Tên part và tên file

Trong `Content-Disposition: form-data; name="avatar"; filename="photo.png"`, `avatar` và `photo.png` mang vai trò gì?

**Đáp án:** `avatar` là **tên form field** mà API bind; `photo.png` là **tên file do client khai**, không phải đường dẫn server được phép ghi trực tiếp.

### Bài 3 — Vì sao browser không nên tự đặt multipart Content-Type?

Client sử dụng `FormData` nhưng tự đặt `Content-Type: multipart/form-data` không có boundary. Điều gì có thể xảy ra?

**Đáp án:** Body có delimiter được browser tạo, còn header không công bố đúng boundary, khiến server **không parse được các part**. Để browser tự thiết lập `Content-Type` khi dùng `FormData`.

### Bài 4 — Cùng một file, vì sao khác kích thước?

Một file PDF 5 MiB được upload qua multipart. Vì sao `Content-Length` của toàn request có thể lớn hơn 5 MiB?

**Đáp án:** Body multipart gồm byte file cộng **delimiter, CRLF, part headers** và các form parts khác. Giới hạn per-file khác với giới hạn total multipart request.

### Bài 5 — `--data-binary` và `-F`

Điểm khác giữa `curl --data-binary @./report.pdf` và `curl -F 'file=@./report.pdf'` là gì?

**Đáp án:** `--data-binary` gửi **raw byte** của file làm request content; `-F` tạo **multipart body** với file part tên `file`, `Content-Disposition` và boundary.

### Bài 6 — Nhiều file

Client gửi hai `-F 'files=@...'` cùng tên `files`. Server có thể nhận hai file không?

**Đáp án:** **Có**, nếu endpoint/framework được định nghĩa để nhận danh sách part cùng tên. RFC 7578 cho phép nhiều part cùng `name`; không buộc phải nối byte file thành một part duy nhất.

### Bài 7 — Body JSON chứa base64 có là multipart không?

Client gửi `Content-Type: application/json` và `{"file":"SGVsbG8="}`. Đây có là multipart upload không?

**Đáp án:** **Không.** Đây là JSON với một giá trị string; nếu muốn hiểu string là base64 thì API phải quy định. Nó không có `multipart/form-data`, `boundary` hay file part. Base64 còn làm tăng kích thước và chi phí xử lý.

### Bài 8 — File JPEG giả

Client đặt `filename="avatar.jpg"`, part `Content-Type: image/jpeg` nhưng nội dung là định dạng khác. Server có nên tin đó là JPEG?

**Đáp án:** **Không.** Cả filename và media type là dữ liệu do caller khai. Server cần kiểm tra byte/định dạng và chính sách nội dung trước khi lưu hoặc phục vụ lại.

### Bài 9 — `401` khi request đúng định dạng

Một request multipart đúng boundary và hợp lệ về schema nhưng bearer token hết hạn. Có nên trả `415` không?

**Đáp án:** **Không phải chỉ vì token sai.** Tình huống thuộc authentication, thường là `401 Unauthorized` với challenge phù hợp; `415` liên quan media type/content coding của request không được hỗ trợ.

### Bài 10 — Tệp quá lớn

File 8 MiB, API giới hạn 5 MiB/tệp. `Content-Type` hợp lệ, nhưng server trả `413`. Có mâu thuẫn không?

**Đáp án:** **Không.** `Content-Type` đúng không bảo đảm nội dung nằm trong quota. `413 Content Too Large` phù hợp khi request content vượt mức server cho phép; file limit và tổng body limit cần phân biệt.

### Bài 11 — Upload ngắt giữa chừng

Client gửi POST tạo file rồi kết nối đứt trước final response. Có thể gửi lại POST ngay mà chắc chắn không tạo trùng không?

**Đáp án:** Không. Server có thể đã lưu xong dù client chưa thấy final status. Cần quy tắc **idempotency key**, kiểm tra trạng thái upload hoặc dùng một URI và PUT có contract phù hợp trước khi retry.

### Bài 12 — `Range` có thay thế resumable upload?

Client gửi `Range: bytes=0-999` trong một POST multipart và kỳ vọng server tự lưu “phần đầu” của file. Có phải HTTP quy định sẵn cách này không?

**Đáp án:** Không. `Range` thông thường dùng để yêu cầu **một phần representation khi GET**, không tự định nghĩa upload từng phần. Cần hợp đồng upload session, offset, part ID hoặc cơ chế resumable riêng.

### Bài 13 — Hai endpoint Spring

Endpoint A dùng `@PutMapping(consumes="application/octet-stream")` và đọc `HttpServletRequest.getInputStream()`. Endpoint B dùng `@PostMapping(consumes="multipart/form-data")` và `@RequestPart("file") MultipartFile`. Client muốn upload avatar cùng `displayName` trong một request; nên chọn kiểu nào?

**Đáp án:** **B** thường thuận tiện hơn vì client có thể gửi cả file và trường text/JSON thành các part. A chỉ phù hợp nếu ứng dụng thiết kế metadata ở vị trí khác hoặc dùng request riêng.

### Bài 14 — Có nên dựa vào `getOriginalFilename()`?

Một controller viết file lên đĩa bằng `uploadDir.resolve(file.getOriginalFilename())`. Vấn đề gì?

**Đáp án:** Filename do caller kiểm soát, có thể chứa dấu phân cách đường dẫn và tên đặc biệt, dẫn đến **path traversal/ghi đè ngoài ý muốn**. Tạo tên lưu trữ từ ID phía server, giữ filename đã chuẩn hóa như metadata.

## 14. Checklist thiết kế endpoint upload

| Câu hỏi | Kỳ vọng rõ ràng |
|---|---|
| Endpoint nhận raw hay multipart? | Contract ghi rõ `Content-Type` và cấu trúc request. |
| Method/URI có đúng ngữ nghĩa? | POST tạo mới, PUT thay thế/tạo ở URI xác định theo contract; retry/precondition được thiết kế. |
| Multipart có mô tả các part? | Tên field, part media type, nhiều file, metadata, giới hạn đều rõ. |
| Client có để thư viện tạo boundary? | Có, không tự đặt `Content-Type` không có boundary. |
| Content length/framing được xử lý chuẩn? | Đo byte thực nhận, không tự ghép header và body bằng chuỗi tùy tiện. |
| File size và request size có giới hạn riêng? | Có giới hạn từng file, tổng multipart, số part, raw/decoded bytes. |
| Có xác thực và phân quyền trên đối tượng đích? | Có; không tin ID người dùng/tên file do caller tự khai. |
| Tên file và loại nội dung có được kiểm tra? | Storage key server tạo, validation format, metadata an toàn. |
| Upload dang dở được dọn? | Có vùng tạm/quarantine, commit sau validation và cleanup khi lỗi. |
| Có cần xử lý virus/tệp nén độc hại? | Có chính sách phù hợp mức rủi ro, chống zip bomb/path traversal. |
| Browser có CSRF/CORS policy đúng? | Có phân biệt browser restriction với authorization. |
| File lớn có chiến lược streaming/resume? | Có hạn mức byte, timeout, trạng thái upload và retry an toàn. |
| Client phân biệt các final status? | `201`/`202`/`204` khác `400`/`413`/`415`/`422`. |
| Có test qua CDN/proxy như production? | Có, vì request có thể bị từ chối trước controller. |

## Ghi nhớ

**Raw binary upload** đặt byte file trực tiếp vào HTTP request content; **`multipart/form-data`** là một media type có cấu trúc, gồm nhiều part được phân cách bằng **boundary**, mỗi part có **`Content-Disposition`** và có thể có **`Content-Type` riêng**. `Content-Type` của cả request và `Content-Type` của một part là **hai phạm vi khác nhau**.

Để upload đáng tin cậy, không chỉ chọn `--data-binary` hay `-F` đúng chỗ. Client và server phải thống nhất **method, URI, media type, tên part, giới hạn byte, status và retry**, trong khi backend cần kiểm tra quyền, loại nội dung thật, tên tệp, quota và lưu trữ atomically. **`Range`, chunked framing và multipart upload không tự động tạo cơ chế resume**; nếu cần tải từng phần hoặc tiếp tục sau ngắt kết nối, phải có giao thức ứng dụng riêng.

**Tài liệu chuẩn tham khảo:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 9110 (*HTTP Semantics*: method, content, status code, `Range`, conditional requests); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 9530 (*Digest Fields*). Khi triển khai Spring Boot, browser `fetch`/`FormData`, `curl` và CDN/ingress, cần kiểm tra hành vi của **đúng phiên bản phần mềm** và contract API thực tế.
