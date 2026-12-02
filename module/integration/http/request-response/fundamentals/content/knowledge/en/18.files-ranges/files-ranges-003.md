# Content-Disposition, tên trường và tên tệp được cung cấp

Khi một trình duyệt upload tệp, server có thể nhìn thấy dòng `Content-Disposition: form-data; name="avatar"; filename="portrait.png"`. Khi server cho tải một báo cáo, client lại có thể thấy `Content-Disposition: attachment; filename="report.pdf"` trong **response**. Hai trường hợp cùng tên **Content-Disposition**, nhưng nằm ở **hai vị trí khác nhau**, phục vụ những mục đích khác nhau và có những quy tắc không được đánh đồng.

Trong request `multipart/form-data`, `name` giúp ứng dụng biết part thuộc **trường biểu mẫu** nào, còn `filename` là **tên tệp do bên gửi khai báo**. Trong response HTTP, `Content-Disposition` thường gợi ý trình duyệt nên hiển thị nội dung trực tiếp hay xem đó là tệp đính kèm, đồng thời cung cấp tên tệp đề xuất khi lưu. **Không có trường hợp nào mà chỉ đọc `filename` là đủ để tin định dạng, nguồn gốc, quyền truy cập hoặc đường dẫn tệp.**

Bài thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module hướng tới hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, bao gồm cache, redirect, content negotiation và lỗi truyền tải. Bài này tập trung vào **ngữ nghĩa, cú pháp, cách mã hóa và ranh giới tin cậy** của `Content-Disposition` trong hai chiều trao đổi tệp.

Sau bài học, bạn có thể:

- Nhận diện `Content-Disposition` ở **part header bên trong multipart body** và ở **HTTP response header**.
- Giải thích `form-data`, `attachment`, `inline` cùng các tham số `name`, `filename` và `filename*` đúng ngữ cảnh.
- Phân biệt **tên trường** với **tên tệp**, **media type** với **cách trình bày**, và **tên do caller khai** với **storage key** phía server.
- Gửi upload với tên tệp được công bố tùy chỉnh bằng `curl` hoặc browser `FormData`; tạo download response an toàn trong Spring Boot.
- Xử lý tên tệp Unicode, tham số quoted-string, field trùng tên và rủi ro path traversal, header injection, content sniffing.
- Chẩn đoán các lỗi parser, media type, quyền và header hiển thị khi tải xuống.

## 1. Hai ngữ cảnh của cùng một tên trường

`Content-Disposition` có mặt trong tài liệu MIME và trong HTTP. Khi đọc một request–response trace, phải xác định **trường nằm ở đâu** trước khi giải thích.

| Vị trí | Dạng thường gặp | Ý nghĩa chính |
|---|---|---|
| **Part header trong request `multipart/form-data`** | `Content-Disposition: form-data; name="avatar"; filename="a.png"` | Part này thuộc field `avatar`; tên tệp được caller khai là `a.png`. |
| **HTTP response header** | `Content-Disposition: attachment; filename="a.png"` | Server đề xuất client xử lý response như một tệp đính kèm và gợi ý tên lưu. |
| **HTTP response header** | `Content-Disposition: inline` | Server gợi ý biểu diễn được xử lý trực tiếp, nếu client và chính sách cho phép. |

Ví dụ request upload:

```http
POST /v1/avatars HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=FormBoundary42

```

Body của request này có một part:

```text
--FormBoundary42
Content-Disposition: form-data; name="avatar"; filename="a.txt"
Content-Type: text/plain

ABC
--FormBoundary42--
```

Ví dụ response download:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Disposition: attachment; filename="a.txt"
Content-Length: 3

ABC
```

Trong response, `Content-Disposition` là một **HTTP header của response**, không nằm trong một multipart part. Còn trong request, dòng `Content-Disposition: form-data` xuất hiện **sau boundary** bên trong body; nó **không phải** request header cấp ngoài.

**Ghi nhớ:** dùng cùng chuỗi `filename="a.txt"` không làm hai thông điệp giống nhau. Request multipart xác định **dữ liệu form gửi lên**; response attachment xác định **gợi ý xử lý nội dung nhận về**.

### 1.1. Content-Type và Content-Disposition trả lời hai câu hỏi khác nhau

`Content-Type` mô tả **loại biểu diễn/content**, còn `Content-Disposition` mô tả **cách trình bày hoặc gắn dữ liệu với field** theo ngữ cảnh.

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"

```

Đây là đoạn **chỉ có response headers**, không hiển thị framing và body đầy đủ. `application/pdf` nói về media type; `attachment` gợi ý tải như tệp, không buộc client phải mở PDF trong tab. Nếu thay `attachment` thành `inline` thì **media type vẫn là PDF**.

Ở request multipart:

```text
Content-Type: multipart/form-data; boundary=FormBoundary42

--FormBoundary42
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[byte PDF thực]
--FormBoundary42--
```

`Content-Type: multipart/form-data` mô tả **toàn request body**. `Content-Type: application/pdf` của part mô tả **part file**. `Content-Disposition: form-data` mô tả **field và tên tệp do người gửi khai**. Không tráo các tầng đó cho nhau.

## 2. Đọc chính xác một `Content-Disposition` trong multipart

### 2.1. `form-data` là disposition type của part

RFC 7578 yêu cầu mỗi part của `multipart/form-data` có dạng `Content-Disposition: form-data` và tham số `name` phù hợp:

```text
Content-Disposition: form-data; name="displayName"
```

Ở đây part biểu diễn field `displayName`. Nó **có thể chỉ chứa text**, không nhất thiết là một tệp. Nếu có tệp, part thường bổ sung `filename`:

```text
Content-Disposition: form-data; name="avatar"; filename="photo.png"
```

`form-data` **không** có nghĩa “file luôn lưu vào đĩa” và `filename` không phải một lệnh tạo file. Multipart parser dùng header này để gán dữ liệu cho trường ứng dụng.

### 2.2. Tên field `name` là một phần của hợp đồng API

Giả sử controller Spring Boot khai:

```java
@PostMapping(
    path = "/v1/avatars",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> upload(
        @RequestPart("avatar") MultipartFile file) {
    // Xử lý sau khi xác thực và kiểm tra file.
    return ResponseEntity.noContent().build();
}
```

Đây là **method minh họa**, giả định các import và controller được khai ở nơi thích hợp. `@RequestPart("avatar")` tìm part có `name="avatar"`, không tìm theo `filename="avatar.png"`. Nếu client gửi:

```text
Content-Disposition: form-data; name="file"; filename="avatar.png"
```

thì **tên field không khớp** hợp đồng `avatar`, dù tên tệp trông hợp lý. Framework có thể báo thiếu part bắt buộc, thường là lỗi request/binding.

| Giá trị trong part | Ai xác định? | Dùng vào đâu? |
|---|---|---|
| `name="avatar"` | Hợp đồng frontend/API, caller gửi | Bind tới field hoặc parameter của endpoint. |
| `filename="avatar.png"` | Caller hoặc browser gửi | Metadata tên file gốc được đề xuất, **không phải khóa lưu trữ đáng tin**. |
| `Content-Type: image/png` | Caller khai cho part | Gợi ý parser/validation media type, **không phải chứng minh nội dung**. |
| Byte của part | Caller gửi | Dữ liệu thật phải giới hạn, kiểm tra và lưu an toàn. |

### 2.3. Quoted-string và dấu chấm phẩy trong filename

Các tham số `name` và `filename` có cú pháp HTTP/MIME riêng; khi giá trị chứa ký tự phân cách, cần quoting phù hợp.

Ví dụ:

```text
Content-Disposition: form-data; name="file"; filename="quarter;final.txt"
```

Dấu `;` **bên trong dấu ngoặc kép** thuộc giá trị filename, không phải tham số mới. Tự parse bằng `header.split(";")` rồi lấy phần thứ ba sẽ sai trong những tình huống này.

Trong quoted-string, dấu ngoặc kép và backslash cũng cần được xử lý theo quy tắc escape thích hợp. Hãy để thư viện MIME/multipart đang được bảo trì parse `Content-Disposition`; không dùng regex đơn giản để tự tách những giá trị do Internet gửi.

### 2.4. Chữ hoa/chữ thường và tên field

Tên HTTP field `Content-Disposition` được xử lý không phân biệt chữ hoa/thường theo quy tắc HTTP, nhưng **giá trị tham số `name` là dữ liệu của biểu mẫu**. API nên coi `avatar` và `Avatar` là hai tên field khác nhau trừ khi hợp đồng rõ ràng quy định cách chuẩn hóa.

Đừng áp quy tắc “HTTP header không phân biệt hoa/thường” cho **tên form field trong part**. Tên form field thuộc payload, không phải tên của một HTTP field.

## 3. Tên tệp `filename` là dữ liệu được cung cấp, không phải sự thật đã xác minh

Một browser hoặc ứng dụng có thể đưa tên tệp vào `filename`. Nhưng tệp thật không nhất thiết có đường dẫn, đuôi mở rộng hoặc loại dữ liệu đúng như chuỗi đó.

### 3.1. Client có thể tùy chỉnh filename

Ví dụ `curl`:

```bash
curl --http1.1 -i \
  -F 'avatar=@./photo-source.png;filename=profile.png;type=image/png' \
  'http://localhost:8080/v1/avatars'
```

`photo-source.png` là đường dẫn tệp **trên máy client**. `profile.png` là tên **được công bố trong part**. Hai giá trị có thể khác nhau, và server không nên mong biết đường dẫn thật trên máy client.

Trong browser, `FormData.append` cũng cho phép thay tên tệp đề xuất:

```javascript
const fileInput = document.querySelector("#avatar");
const file = fileInput.files?.[0];
if (!file) throw new Error("Chưa chọn tệp");

const form = new FormData();
form.append("avatar", file, "profile.png");

const response = await fetch("/v1/avatars", {
  method: "POST",
  body: form
});
```

Browser xây dựng `multipart/form-data`, tạo boundary và gửi part `name="avatar"` với tên file được cung cấp `profile.png`. Không nên tự gắn `Content-Type: multipart/form-data` khi gửi `FormData` vì browser cần tự bổ sung boundary.

### 3.2. `filename` không chứng minh file là gì

Một caller có thể gửi:

```text
Content-Disposition: form-data; name="avatar"; filename="profile.png"
Content-Type: image/png

[byte thực tế không phải PNG]
```

Cả `filename` và part `Content-Type` là metadata do caller kiểm soát. Server cần kiểm tra:

- Byte và cấu trúc định dạng, không chỉ extension.
- File size, các giới hạn sau giải nén và số part.
- Quyền upload tới tài nguyên/tenant tương ứng.
- Malware scan/quarantine nếu chính sách yêu cầu.
- Storage key và vị trí phục vụ file an toàn.

**Không bao giờ quyết định quyền hoặc loại nội dung đáng tin chỉ từ `filename`**. Nhiều định dạng có thể có nội dung thực tế khác tên/đuôi mở rộng.

### 3.3. `filename` có thể thiếu hoặc rỗng

| Dạng part | Điều có thể biết | Điều chưa thể kết luận |
|---|---|---|
| `name="description"`, không có `filename` | Một part không khai tên tệp. | Không chứng minh part chắc chắn chỉ có text. |
| `name="file"; filename=""` | Caller gửi một tên tệp rỗng. | Không kết luận có tệp hợp lệ được chọn. |
| `name="file"; filename="empty.txt"` với 0 byte | Một part có filename và content rỗng. | Không đồng nghĩa thiếu part. |
| Không có part `name="file"` | Field file vắng mặt. | Khác với part có mặt nhưng rỗng. |
| `name="file"; filename="../../x"` | Caller khai một tên/path bất thường. | Không được dùng làm đường dẫn lưu trữ. |

API phải quy định rõ field có bắt buộc không, có nhận tệp rỗng không, tên file không có hoặc rỗng được xử lý thế nào. `MultipartFile.isEmpty()` cần được đọc cùng quy tắc nghiệp vụ, không thay thế kiểm tra part vắng mặt ở mọi tình huống.

### 3.4. Vì sao một tên file có thể chứa dấu phân cách đường dẫn?

Client ngoài trình duyệt có thể tạo multipart body theo ý mình. Nó có thể khai:

```text
Content-Disposition: form-data; name="file"; filename="../../private/config.yml"
```

Một số browser có thể chỉ gửi basename cho file do người dùng chọn, nhưng server **không được dựa vào giả định đó** để bảo vệ mình: client HTTP khác có thể gửi bất kỳ chuỗi nào mà parser chấp nhận.

Server không được thực hiện:

```java
// KHÔNG AN TOÀN: filename là dữ liệu do caller kiểm soát.
Path target = uploadDir.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

Nó có thể dẫn đến path traversal, ghi đè tệp, tên dành riêng của hệ điều hành hoặc vấn đề encoding. Chiến lược an toàn là **tạo ID/storage key phía server**, giới hạn/chuẩn hóa tên hiển thị, kiểm tra quyền và giới hạn vùng lưu trữ.

## 4. Nhiều part cùng `name`: khác với nhiều tên file

Trong `multipart/form-data`, **nhiều part có thể dùng cùng tên field**. Ví dụ hai tệp cùng được gửi cho field `files`:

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

Đây là **hai part khác nhau**: cùng `name="files"` nhưng hai giá trị `filename` và hai nội dung riêng. Server có thể bind thành `List<MultipartFile>` hoặc mảng nếu contract và framework hỗ trợ. Việc chỉ đọc part đầu hoặc cuối có thể làm mất dữ liệu.

### 4.1. Field trùng tên nhưng không phải tệp

```text
--FormBoundary42
Content-Disposition: form-data; name="tag"

java
--FormBoundary42
Content-Disposition: form-data; name="tag"

http
--FormBoundary42--
```

Hai part `tag` có thể được hiểu là một danh sách hai giá trị. Tên field và thứ tự các part có thể quan trọng với ứng dụng; không tự hợp nhất thành một map một giá trị cho mỗi key nếu hợp đồng cần dữ liệu lặp.

Ngược lại, với field chỉ cho **một giá trị** như `visibility`, một request chứa cả `visibility=private` và `visibility=public` cần có chính sách rõ: từ chối trùng, hay một quy tắc được công bố. Việc proxy, WAF và backend xử lý duplicate khác nhau có thể thành lỗi bảo mật.

### 4.2. `files[]` là quy ước, không phải bắt buộc của RFC

Một số framework/web form dùng tên `files[]` để gợi ý danh sách. Nhưng RFC 7578 không yêu cầu hậu tố `[]`. Với API nhận `name="files"`, client phải dùng đúng field name đã công bố, hoặc backend cần hỗ trợ hai biến thể một cách tường minh.

Không nhầm `filename="a.txt"` và `filename="b.txt"` với việc tạo **hai form field names**; field name vẫn là `files`.

## 5. Unicode và mã hóa tên tệp: upload và download **không giống nhau**

Đây là phần dễ bị nhầm khi đọc tài liệu HTTP. Có **hai bộ quy tắc cần phân biệt**:

1. **`multipart/form-data` request parts** được RFC 7578 quy định.
2. **HTTP response `Content-Disposition`** cho download/inline được RFC 6266 quy định.

### 5.1. Trong multipart/form-data: không dùng `filename*` theo RFC 7578

RFC 7578 mô tả tên tệp có thể xuất hiện dưới `filename`, bao gồm một số phương thức biểu diễn tên chứa ký tự không phải ASCII, chẳng hạn **percent-encoding các byte UTF-8** trong trường hợp thích hợp.

Ví dụ một client có thể gặp cách thể hiện:

```text
Content-Disposition: form-data; name="file"; filename="b%C3%A1o-c%C3%A1o.pdf"
```

Đây chỉ là **một cách thể hiện minh họa**. Không phải mọi browser/framework đều gửi, nhận hoặc giải mã tên tệp Unicode theo cùng cách; ứng dụng cần kiểm thử client thực tế và đặt chính sách rõ.

**Quan trọng:** RFC 7578 nói tham số **`filename*` được quy định ở RFC 5987 không được sử dụng trong `multipart/form-data`**. Vì vậy không viết parser upload với giả định `filename*=UTF-8''...` là cách bắt buộc hoặc chuẩn cho mọi part. Cách diễn giải Unicode cần dựa trên parser/contract tương thích, không phải tự lấy một cú pháp download gắn vào upload.

### 5.2. Trong HTTP response: `filename*` là cơ chế được hỗ trợ

Đối với **response Content-Disposition**, RFC 6266 cho phép `filename` và `filename*`. `filename*` dùng cách mã hóa mở rộng cho các ký tự không phải ASCII (theo cơ chế RFC 5987, được cập nhật bởi RFC 8187).

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

Đây chỉ là **response header section**, không hiển thị body/framing. `filename="bao-cao.pdf"` là tên fallback chỉ ASCII; `filename*` đề xuất tên UTF-8 **`báo-cáo.pdf`**. Với client hỗ trợ `filename*` theo chuẩn, khi có cả hai tham số, client **nên ưu tiên `filename*`** theo quy tắc của RFC 6266.

Trong `filename*=UTF-8''...`:

- `UTF-8` là charset.
- Hai dấu nháy đơn sau charset phân tách phần language có thể để rỗng với phần giá trị mã hóa.
- `%C3%A1` là hai byte UTF-8 được percent-encode cho chữ `á`.
- Cú pháp này thuộc **extended parameter của response**, không phải raw Unicode đặt nguyên xi tùy tiện vào một header.

### 5.3. Đừng percent-decode tất cả `filename` một cách mù quáng

Một response chứa:

```http
Content-Disposition: attachment; filename="sales%20Q4.pdf"
```

không tự bảo đảm mọi client sẽ diễn giải `%20` như dấu cách. RFC 6266 lưu ý khả năng không tương thích giữa các user agents đối với dấu `%` trong `filename`. Muốn đề xuất tên Unicode/space một cách tương thích, server nên dùng cơ chế response header có mã hóa đúng và fallback hợp lý, không tự tạo các biến thể mơ hồ.

**Ở phía server nhận upload**, không tự decode nhiều lần một filename do client gửi: double decoding có thể biến chuỗi tưởng vô hại thành dấu phân cách path hoặc ký tự đặc biệt. Chuẩn hóa cho mục đích hiển thị khác với việc dùng chuỗi làm đường dẫn.

### 5.4. Bảng quy tắc phân biệt

| Tình huống | `name` | `filename` | `filename*` |
|---|---|---|---|
| Part request `multipart/form-data` | **Bắt buộc** theo RFC 7578 để định danh field. | Thường có ở file part, do caller khai. | **Không được dùng** theo RFC 7578. |
| HTTP response `Content-Disposition: attachment` | Không phải tham số dùng để nhận diện form field. | Có thể dùng làm tên tệp fallback. | **Được hỗ trợ** để đề xuất tên dùng charset/language encoding. |
| HTTP response `Content-Disposition: inline` | Không phải form field. | Có thể được dùng theo ngữ nghĩa response và client. | Có thể dùng khi muốn gợi ý tên nếu client lưu file. |

**Không đánh đồng chuẩn MIME multipart upload với chuẩn HTTP download** chỉ vì cả hai có field `Content-Disposition`.

## 6. Response `Content-Disposition: inline` và `attachment`

### 6.1. `attachment`: đề xuất tải xuống

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report-2026.pdf"
Cache-Control: private, max-age=0

```

Server đề xuất client xử lý response như một **tệp đính kèm** và gợi ý tên `report-2026.pdf`. Browser có thể hiển thị hộp thoại tải hoặc lưu theo hành vi/sở thích của người dùng.

`Content-Disposition` không chứng thực tên tệp là an toàn và cũng không thay thế `Content-Type`. Một response có `attachment` vẫn phải tuân theo xác thực/phân quyền và chính sách cache của dữ liệu đang phục vụ.

### 6.2. `inline`: đề xuất hiển thị trong ngữ cảnh hiện tại

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: inline

```

Với client có khả năng hiển thị PDF, `inline` có thể khiến tài liệu được mở ngay trong tab hoặc viewer. Nhưng **đây là gợi ý theo ngữ nghĩa disposition**, không bảo đảm mọi client sẽ hiển thị, nhất là nếu client không hỗ trợ media type, có chính sách tải tệp, hoặc người dùng có cấu hình riêng.

`inline` khác `attachment` ở mục đích trình bày, không thay method `GET` hoặc biến PDF thành HTML.

### 6.3. Nếu không có `Content-Disposition`?

Browser và user agent có thể chọn cách xử lý dựa trên `Content-Type`, định dạng nội dung, URL, cấu hình và chính sách bảo mật. Ví dụ `image/png` có thể được hiển thị trực tiếp. **Không có `Content-Disposition` không đồng nghĩa response là lỗi**.

Đừng dùng `Content-Disposition` làm cơ chế cấp quyền: quyền truy cập phải được kiểm tra **trước khi gửi** file nhạy cảm.

### 6.4. Tên tệp có thể đến từ URL, response và môi trường client

Tên mà browser thực sự dùng khi lưu có thể chịu ảnh hưởng từ `Content-Disposition`, URL, download attribute của link, user agent và lựa chọn người dùng. Vì thế không hứa rằng `filename` sẽ **bắt buộc** là tên tệp cuối trên máy người dùng.

Nếu ứng dụng cần tên tệp ổn định cho quy trình máy–máy, hãy trả **metadata/API contract** rõ ràng, không chỉ trông vào hành vi UI download.

## 7. Thiết kế tên tệp upload an toàn ở backend

### 7.1. Ba định danh khác nhau cần tách biệt

Giả sử người dùng upload một file có tên `báo cáo cuối.pdf`. Server nên phân biệt:

| Định danh | Ví dụ | Nguồn và vai trò |
|---|---|---|
| **Tên caller cung cấp** | `báo cáo cuối.pdf` | Metadata không đáng tin từ part `filename`. |
| **Storage key** | `uploads/2026/11/ab12cd34...` | Được tạo/kiểm soát bởi server, không trùng trực tiếp tên gốc. |
| **Tên download đề xuất** | `bao-cao-cuoi.pdf` hoặc tên Unicode đã kiểm tra | Metadata do server chọn khi tạo response `Content-Disposition`. |

Nếu hai người dùng cùng upload `report.pdf`, server có thể vẫn lưu dưới **hai storage IDs khác nhau** và giữ display name giống nhau. Storage key cần bảo vệ khỏi ghi đè và traversal, còn filename hiển thị cần được làm sạch cho UI.

### 7.2. Quy tắc tiếp nhận filename từ request

Một pipeline hữu ích:

1. Nhận filename từ multipart parser đã tin cậy, **không tự tách chuỗi header bằng regex**.
2. Giới hạn độ dài (theo byte/ký tự tùy chính sách), loại bỏ ký tự điều khiển và những ký tự không phù hợp môi trường.
3. Xử lý dấu phân cách đường dẫn `/` và `\`, không tin các thành phần thư mục trong tên caller gửi.
4. Chuẩn hóa Unicode khi cần và tránh nhiều chuỗi trông giống nhau gây nhầm tên.
5. Xác định extension cho phép **sau khi** xác minh định dạng/loại nội dung thực tế.
6. Tạo storage key server-side (ví dụ UUID/ULID hoặc ID do hệ thống quản lý).
7. Dùng tên đã kiểm tra làm **display metadata**, không cho phép điều khiển path/ACL.
8. Lưu file vào nơi không tự thực thi, có quota, cleanup và kiểm soát quyền.

Đừng coi “xóa `../`” là đủ: đường dẫn có thể sử dụng nhiều dấu phân cách, encoding, Unicode và quy tắc tên dành riêng của Windows/Unix. Cách căn bản là **không sử dụng đường dẫn do caller gửi để chọn vị trí lưu file**.

### 7.3. Tên có extension sai và content sniffing

Một file tên `invoice.pdf` với `Content-Type: application/pdf` nhưng byte bên trong là HTML/script hoặc định dạng khác có thể bị trình duyệt diễn giải nguy hiểm nếu được phục vụ thiếu kiểm soát.

Biện pháp phụ thuộc loại tệp/ứng dụng:

- Xác minh magic bytes và cấu trúc nội dung; không chỉ nhìn extension.
- Dùng allowlist loại file và quy trình scan phù hợp rủi ro.
- Chọn `Content-Type` khi download dựa trên loại đã xác minh.
- Dùng `Content-Disposition: attachment` cho file không muốn trình duyệt thực thi/hiển thị trực tiếp.
- Cân nhắc `X-Content-Type-Options: nosniff` khi phù hợp.
- Phục vụ nội dung upload trên host hoặc origin tách biệt nếu mức rủi ro yêu cầu; áp quyền truy cập, CSP/sandbox và cookie policy phù hợp.

**`attachment` và `nosniff` là các lớp phòng vệ bổ sung**, không thay thế kiểm tra upload hoặc đảm bảo tuyệt đối rằng dữ liệu nguy hiểm không thể gây tác động ở mọi client.

### 7.4. Header injection và response splitting

Nếu server tạo:

```text
Content-Disposition: attachment; filename="<giá trị do người dùng gửi>"
```

bằng cách nối chuỗi mà không escape và kiểm tra, các dấu nháy, CR/LF hoặc control characters có thể gây sai cú pháp, header injection hoặc phản hồi khác dự tính.

**Không tự ghép header từ dữ liệu caller chưa kiểm tra.** Dùng HTTP header builder/parser được hỗ trợ, đặt giới hạn tên tệp và bảo đảm việc quote/encode đúng theo ngữ cảnh **response**. Với filename Unicode, sử dụng API tạo `filename*` phù hợp và có fallback an toàn nếu cần.

## 8. Spring Boot: từ `MultipartFile` đến metadata an toàn

### 8.1. Nhận đúng part theo `name`

Ví dụ Spring MVC:

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record FileView(String id, String displayName) {}

@RestController
@RequestMapping("/v1/files")
class FileUploadController {
    private final FileStorage service;

    FileUploadController(FileStorage service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileView> upload(
            @RequestPart("file") MultipartFile file)
            throws IOException {

        String clientFilename = file.getOriginalFilename();
        FileView saved = service.save(
                file.getInputStream(),
                file.getSize(),
                file.getContentType(),
                clientFilename);

        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`FileStorage` là **service giả định** do ứng dụng định nghĩa. `save` phải thực hiện:

- Authentication/authorization và kiểm soát tài nguyên đích.
- Byte limit, quota và chống lưu tệp không hoàn chỉnh.
- Kiểm tra media type theo byte/file parser thay vì tin `getContentType()`.
- Storage key server-side và display name đã chuẩn hóa.
- Transaction/quarantine/scan/cleanup theo chính sách.

`MultipartFile.getOriginalFilename()` có thể trả `null` hoặc chuỗi nguy hiểm; không dùng trực tiếp trong `Paths.get(...)` hoặc `Path.resolve(...)`. `getSize()` mô tả phần file theo parser; tổng request multipart còn có boundary/part headers và các field khác.

### 8.2. Server không nên dùng `name` làm user ID

Đặt tên part là `userId`, `role` hoặc `tenantId` không làm giá trị bên trong thành thông tin xác thực. Ví dụ:

```text
Content-Disposition: form-data; name="tenantId"

tenant-admin
```

Đó vẫn là dữ liệu caller cung cấp. Ứng dụng phải nhận diện principal từ authentication và kiểm tra quyền với tenant/tài nguyên trước khi lưu file. `Content-Disposition` của part chỉ mô tả cấu trúc form, **không cấp quyền**.

### 8.3. Nhiều file cùng field name

Trong cùng một controller có service phù hợp, một endpoint batch có thể dùng:

```java
@PostMapping(
    path = "/batch",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> uploadBatch(
        @RequestPart("files") java.util.List<MultipartFile> files)
        throws IOException {
    service.saveBatch(files);
    return ResponseEntity.noContent().build();
}
```

Các part sẽ có cùng `name="files"` nhưng `filename` khác nhau. Service cần giới hạn **số tệp**, từng file và tổng request; nếu yêu cầu atomic batch thì phải xử lý lỗi giữa các file theo chính sách rõ ràng.

## 9. Spring Boot: tạo download response có `Content-Disposition`

### 9.1. Trả attachment với tên ASCII đơn giản

Ví dụ với `org.springframework.http.ContentDisposition`:

```java
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FileDownloadController {
    private final FileStorage service;

    FileDownloadController(FileStorage service) {
        this.service = service;
    }

    @GetMapping("/v1/files/{id}/download")
    ResponseEntity<Resource> download(
            @PathVariable String id) {
        // service.openReadableFile phải kiểm tra quyền của caller.
        DownloadedFile stored = service.openReadableFile(id);

        ContentDisposition disposition =
                ContentDisposition.attachment()
                        .filename("report-2026.pdf")
                        .build();

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .body(stored.resource());
    }
}
```

`FileStorage` và `DownloadedFile` là các kiểu giả định của ứng dụng. `stored.resource()` phải có nguồn dữ liệu hợp lệ và vòng đời tài nguyên được quản lý đúng. Không hardcode `APPLICATION_PDF` cho mọi file trong sản phẩm thật; chỉ dùng media type đã được xác minh hoặc một loại an toàn theo contract. Xác thực/phân quyền phải được thực hiện trước khi phát dữ liệu.

Trong ví dụ, `ContentDisposition.attachment().filename(...)` **xây dựng giá trị header an toàn hơn nối chuỗi thủ công**. Với tên Unicode, Spring cung cấp overload xử lý charset ở những phiên bản hỗ trợ, nhưng **cách sinh `filename`/`filename*` cụ thể cần kiểm tra theo phiên bản Spring** và browser mục tiêu, đặc biệt nếu dùng cùng mã ở ngữ cảnh multipart upload.

### 9.2. Response Unicode có fallback

Một response được xây dựng theo ngữ nghĩa RFC 6266 có thể sử dụng:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

`filename*` ở đây là **response parameter hợp lệ**, cho phép đề xuất `báo-cáo.pdf`; nó **không** đồng nghĩa server phải dùng `filename*` khi nhận `multipart/form-data`. Cần bảo đảm tên fallback ASCII có ý nghĩa và không gây lỗi khi client không hỗ trợ extended parameter.

### 9.3. Dùng tên client gửi ở download có được không?

Có thể dùng **một phiên bản tên đã được chuẩn hóa và kiểm tra** làm tên download đề xuất, nhưng không nên phản chiếu nguyên xi:

```text
Upload filename: ../../bad"name\r\nX-Fake: yes
Download header: [được tạo trực tiếp từ chuỗi trên]
```

Ví dụ là chuỗi gây rủi ro, **không phải header hợp lệ để copy gửi đi**. Cần loại control characters, xử lý quoting/encoding theo RFC, giới hạn chiều dài và đảm bảo không lộ đường dẫn nội bộ. Nên tách **stored displayName** (đã xác minh) khỏi **raw clientFilename**.

## 10. `curl`: thực hành upload và download theo đúng ngữ cảnh

Các lệnh dùng tệp và endpoint **giả định do bạn kiểm soát** tại `http://localhost:8080`. Không upload dữ liệu riêng tư hoặc dùng credentials thật trong trace chia sẻ.

### 10.1. Upload tệp với filename tùy chỉnh

```bash
curl --http1.1 -i -v \
  -F 'file=@./report-source.pdf;filename=public-report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`curl -F` tạo `multipart/form-data` và boundary, part mang `name="file"` cùng `filename="public-report.pdf"`. Không tự đặt `Content-Type` tổng request mà bỏ boundary.

### 10.2. Gửi file part và text part khác nhau

```bash
curl --http1.1 -i \
  -F 'displayName=Báo cáo tháng' \
  -F 'file=@./report-source.pdf;filename=report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`displayName` là **form field text**. `file` là **file part**. Server không được coi `displayName` là filename của file chỉ vì nó chứa chữ “Báo cáo”; cả hai có vai trò khác nhau.

### 10.3. Tránh để nội dung bắt đầu bằng `@` bị curl hiểu là file

Với dữ liệu literal người dùng nhập, `curl --form-string` có thể hữu ích:

```bash
curl --http1.1 -i \
  --form-string 'note=@literal-text-not-a-file' \
  -F 'file=@./a.txt;type=text/plain' \
  'http://localhost:8080/v1/files'
```

`--form-string` dành cho **literal value**, tránh những trường hợp cú pháp `@`/`<` ở `-F` bị diễn giải là tham chiếu file. Nó vẫn là một form field trong multipart, không tự biến thành raw request body.

### 10.4. Xem response download mà không tự chọn filename

```bash
curl --http1.1 -D - \
  -o ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-D -` in response headers, `-o` chỉ định **đường dẫn đích rõ ràng** trên máy test. Điều này tránh phụ thuộc vào cách client diễn giải `Content-Disposition`. Nếu API trả file riêng tư, cần dùng authentication đúng cơ chế; ví dụ cố ý không nhúng token.

### 10.5. `curl -OJ` và tên tệp được đề xuất

`curl` có các tùy chọn `-O` (dùng tên từ URL) và `-J`/`--remote-header-name` (dùng filename từ response `Content-Disposition` khi kết hợp phù hợp). Nhưng **đừng tự động lưu một tệp từ server không đáng tin dưới tên server đề xuất**. Kiểm tra tên, thư mục đích và khả năng ghi đè/tệp tồn tại; trong quy trình tự động, `--output` với đường dẫn do ứng dụng kiểm soát thường dễ quản lý hơn.

Khả năng xử lý `filename*` có thể khác theo phiên bản curl; không suy luận mọi client sẽ dùng tên Unicode giống browser. Hãy kiểm thử trình tải xuống mà hệ thống thực sự hỗ trợ.

## 11. Browser: tải file và truy cập response header

Trình duyệt có thể tải hoặc hiển thị response dựa vào `Content-Type` và `Content-Disposition`. Khi JavaScript dùng `fetch` để đọc response, cần phân biệt **trình duyệt xử lý download trực tiếp** với **script tự đọc headers rồi tự tạo download**.

### 11.1. Điều hướng tới URL download

Một đường dẫn:

```text
GET /v1/files/f-42/download
Response:
  Content-Type: application/pdf
  Content-Disposition: attachment; filename="report.pdf"
```

có thể khiến browser đề xuất lưu file. Hành vi UI phụ thuộc user agent và cấu hình người dùng. Không phải cứ thấy `attachment` là mọi client bắt buộc lưu dưới đúng tên đó.

### 11.2. JavaScript đọc `Content-Disposition` qua CORS

Với same-origin `fetch`, script có thể đọc response headers theo API. Với **cross-origin fetch**, một số response headers không được JavaScript tự động nhìn thấy nếu server chưa expose chúng qua CORS.

`Content-Disposition` **không thuộc nhóm CORS-safelisted response header names** theo mặc định. Server có thể cần:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Disposition
Content-Disposition: attachment; filename="report.pdf"

```

Đây là **đoạn response headers minh họa**. Với credentialed CORS cần xử lý `Access-Control-Allow-Credentials` và origin cụ thể theo quy tắc; không tự ghép wildcard với credentials. **Việc expose header không cấp quyền truy cập file**, server vẫn phải xác thực/phân quyền trước khi trả nội dung.

Script có thể gọi:

```javascript
const response = await fetch("https://api.example.test/v1/files/f-42/download", {
  credentials: "include"
});

if (!response.ok) throw new Error("HTTP " + response.status);

const disposition = response.headers.get("content-disposition");
console.log(disposition); // Có thể null nếu CORS không expose header.
```

Đây là **mẫu quan sát**, không phải đoạn code phân tích header đầy đủ hoặc tự tạo download. Không tự tách tên file bằng `split("filename=")`; các giá trị có thể có quoted-string, `filename*`, dấu chấm phẩy và escape.

### 11.3. Không nhầm CORS với phân quyền

Một API download nhạy cảm không trở nên an toàn chỉ vì không expose `Content-Disposition` cho JavaScript. CORS chủ yếu kiểm soát khả năng script đọc response cross-origin; client không phải browser vẫn có thể gọi API. Tệp nhạy cảm cần authentication, authorization, cache policy và bảo vệ liên kết truy cập theo thiết kế.

## 12. Response status, Range, cache và redirect

`Content-Disposition` không thay thế status code. Đọc nó cùng những HTTP fields khác.

### 12.1. Response thành công và lỗi

| Trường hợp | Status thường gặp | Vai trò của `Content-Disposition` |
|---|---|---|
| Download toàn bộ file | **`200 OK`** | Có thể gợi ý `attachment` hoặc `inline`, tên download. |
| Download một phần representation bằng Range | **`206 Partial Content`** | Có thể vẫn gợi ý tên file; `Content-Range` mô tả phần byte trả về. |
| File không thay đổi theo conditional GET | **`304 Not Modified`** | Không mang body; cache sử dụng metadata theo quy tắc HTTP. |
| Không tìm thấy tài nguyên | **`404 Not Found`** | Không biến lỗi thành một download thành công. |
| Không có quyền | **`401`/`403`** | Không cho phép chỉ vì filename trông hợp lệ. |
| Tài nguyên byte range không thỏa | **`416 Range Not Satisfiable`** | Kiểm tra `Content-Range` phù hợp; không coi đó là lỗi filename. |
| File được tạo sau upload | **`201 Created`** | Response tạo mới không bắt buộc dùng `attachment`. |

### 12.2. `Range` và `Content-Range` khác `Content-Disposition`

Ví dụ client muốn tải một phần tệp:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

Server hỗ trợ range có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="large.bin"
Content-Range: bytes 0-99/1000
Content-Length: 100

[đúng 100 byte của biểu diễn, không hiển thị]
```

Ví dụ minh họa 100 byte nên dòng ghi chú **không phải body thực dài 100 byte**. `Content-Range` trả lời **đang nhận đoạn nào của representation**, còn `Content-Disposition` gợi ý **cách xử lý/tên file**. `Range` trong GET không tự định nghĩa upload tiếp tục từ byte offset.

### 12.3. Cache không dựa vào filename để xác định identity

HTTP cache xem method, target URI, response cache directives và các request fields được `Vary` chỉ định theo quy tắc caching. `filename` trong `Content-Disposition` **không phải định danh tài nguyên bất biến** và không nên làm cache key thay cho URI.

Nếu file gắn với user/tenant hoặc credentials, cần `Cache-Control: private` hoặc `no-store` theo yêu cầu và kiểm tra đúng quy tắc shared cache. Không dựa vào `attachment` để ngăn CDN lưu dữ liệu riêng tư.

### 12.4. Redirect có thể đổi nơi nhận và ngữ cảnh filename

Endpoint download có thể trả `302`/`303`/`307`/`308` tới URL khác. Client cần kiểm tra **đích cuối** và response cuối để biết file nào được tải; không mặc định `Content-Disposition` từ response redirect trở thành tên file của response sau redirect.

Khi upload, redirect `307`/`308` yêu cầu giữ method và có thể phải phát lại multipart body. Không gửi tệp hoặc credentials tới origin khác mà chưa xác minh chính sách.

## 13. Ma trận lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân nên xem | Hướng xử lý |
|---|---|---|
| Controller báo thiếu part `avatar` dù đã gửi file | Client đặt `name="file"` thay vì `avatar`. | Dùng tên field đúng theo `@RequestPart`. |
| File tải lên có tên lạ/khác tên trên đĩa client | `filename` được caller thay đổi hoặc browser có chính sách khác. | Coi là metadata, giữ storage key riêng. |
| Multipart không parse được | `Content-Type` thiếu boundary, delimiter sai hoặc CRLF không đúng. | Để encoder chuẩn tạo body/header. |
| Server nhận file nhưng media type sai | `Content-Type` của part do caller khai không khớp byte. | Kiểm tra định dạng thực tế, không chỉ extension. |
| Upload `400` | Missing part, malformed multipart hoặc JSON part sai. | Đọc problem code/log tầng parser. |
| Upload `415` | Endpoint chỉ nhận raw mà caller gửi multipart, hoặc ngược lại. | Xác nhận request `Content-Type` toàn body. |
| Upload `413` | Body hoặc file vượt limit ở CDN/container/app. | Phân biệt per-file và total multipart size. |
| Tên file chứa `../` | Client cung cấp path nguy hiểm. | Tạo server storage key; không dùng tên raw làm path. |
| Download không dùng tên Unicode mong muốn | `filename*` sai syntax, fallback hoặc client không hỗ trợ. | Kiểm tra RFC 6266 và user agent thật. |
| JavaScript `fetch` đọc `content-disposition` ra `null` | CORS không expose header hoặc response không có field. | Xem `Access-Control-Expose-Headers` và CORS policy. |
| Browser hiển thị PDF thay vì tải xuống | `inline` hoặc không có `attachment`, cấu hình browser. | Nếu cần đề xuất download, trả `attachment` phù hợp. |
| File tải về bị ghi đè hoặc tên nguy hiểm | Client tin filename server đề xuất. | Client vẫn cần sanitize, xác nhận path và xử lý xung đột. |
| Không thấy log controller dù nhận `413` | Proxy/ingress/container chặn trước. | Truy vết theo request ID qua từng hop. |
| Client không nhận được HTTP status | TLS/timeout/reset kết nối. | Không suy ra đó là lỗi filename hay một `500` chắc chắn. |

### 13.1. Quy trình kiểm tra một lỗi filename

1. Xác định **hướng truyền**: upload request hay download response.
2. Nếu upload, xem `Content-Type` toàn request, boundary và **part header** tương ứng.
3. Kiểm tra `name` đúng contract và số part/trùng tên.
4. Xem `filename` và `Content-Type` part như **caller claims**, không phải dữ liệu đã xác minh.
5. Kiểm tra storage key có được tạo độc lập và đường dẫn đích có được cố định trong vùng cho phép.
6. Nếu download, kiểm tra `attachment`/`inline`, `filename`/`filename*` và media type response.
7. Nếu browser JavaScript không đọc được field, kiểm tra CORS expose headers.
8. Xem final status, nguồn response, cache/redirect và log đa hop; che token/cookie/tên nhạy cảm khi chia sẻ.

## 14. Bài tập tình huống và đáp án

### Bài 1 — Trường `Content-Disposition` nằm ở đâu?

Request có `Content-Type: multipart/form-data; boundary=X`, sau delimiter `--X` là `Content-Disposition: form-data; name="file"; filename="a.txt"`. Dòng đó là HTTP request header cấp ngoài hay part header?

**Đáp án:** Đó là **part header bên trong body**. Nó xác định field và filename của part đó, không thay thế `Content-Type` của toàn request.

### Bài 2 — `name` và `filename`

`Content-Disposition: form-data; name="avatar"; filename="portrait.png"`. Spring `@RequestPart("avatar")` dựa vào giá trị nào?

**Đáp án:** Dựa vào **`name="avatar"`**. `filename="portrait.png"` là tên file caller công bố; không phải tên field.

### Bài 3 — Client gửi đúng file nhưng sai name

Controller đòi `@RequestPart("file")`; client gửi `name="document"; filename="file.pdf"`. Endpoint có bắt buộc nhận được file không?

**Đáp án:** Không. **Tên field là `document`**, nên không khớp part `file`. Filename chứa chữ `file` không cứu được binding.

### Bài 4 — Tên file được chọn từ máy client hay từ tham số?

`curl -F 'file=@./source.pdf;filename=public.pdf'` được gửi lên. Server thấy tên tệp nào trong part?

**Đáp án:** Part thường khai `filename="public.pdf"`. `source.pdf` là đường dẫn nguồn trên máy client, không phải tên server buộc phải lưu.

### Bài 5 — Upload và download dùng `filename*` giống nhau?

Một người nói “RFC 7578 bắt buộc multipart gửi `filename*` giống download response”. Đúng không?

**Đáp án:** Sai. **RFC 7578 không cho dùng `filename*` trong `multipart/form-data`**. HTTP download response theo **RFC 6266** có thể dùng `filename*` để mã hóa tên Unicode.

### Bài 6 — Đọc tên Unicode từ response

`Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf`. Tên nào được đề xuất cho client hỗ trợ `filename*`?

**Đáp án:** **`báo-cáo.pdf`**. `bao-cao.pdf` là fallback ASCII. User agent vẫn có quyền xử lý theo chính sách/thiết lập của nó.

### Bài 7 — Quoted filename có dấu chấm phẩy

`Content-Disposition: form-data; name="file"; filename="Q1;final.pdf"`. Có thể parse bằng cách cắt ở mọi dấu chấm phẩy không?

**Đáp án:** Không. Dấu `;` bên trong quoted-string thuộc **giá trị filename**. Dùng parser hiểu quoted-string và escape.

### Bài 8 — Tệp rỗng khác thiếu field

Một request không có part `file`; request khác có part `file` với `filename="empty.txt"` và 0 byte. Có giống nhau không?

**Đáp án:** Không. Trường hợp đầu **vắng part**, trường hợp sau **có part nhưng content rỗng**. Contract quyết định có chấp nhận file rỗng và cách validation.

### Bài 9 — Trùng form field name

Hai part cùng `name="files"` có `filename="a.txt"` và `filename="b.txt"`. Server có thể nhận danh sách hai file không?

**Đáp án:** Có, nếu API/controller hỗ trợ danh sách part trùng name. Không tự chỉ giữ part cuối khi contract cần nhiều file.

### Bài 10 — Đường dẫn bất thường trong filename

Upload part khai `filename="../../secret.txt"`. Có nên lưu tệp bằng `uploadDir.resolve(filename)` không?

**Đáp án:** Không. Filename không đáng tin và có thể dẫn đến path traversal/ghi đè. Tạo storage key phía server, dùng tên đã làm sạch để hiển thị.

### Bài 11 — `Content-Disposition` có xác minh loại file?

Tệp có `filename="avatar.png"` nhưng byte không phải PNG. Chỉ nhờ filename, server có thể cho qua kiểm tra không?

**Đáp án:** Không. Filename và `Content-Type` do caller công bố; server phải kiểm tra nội dung thực tế và chính sách cho phép.

### Bài 12 — Browser JS không đọc được filename

Response cross-origin chứa `Content-Disposition` nhưng `response.headers.get("content-disposition")` trả `null`. Có phải server không gửi header?

**Đáp án:** Chưa chắc. Header có thể tồn tại nhưng **không được CORS expose cho JavaScript**. Kiểm tra `Access-Control-Expose-Headers: Content-Disposition` và quy tắc credentials/origin.

### Bài 13 — `inline` và `attachment`

Server trả PDF với `Content-Disposition: inline`. Có phải browser bắt buộc tải thành tệp `report.pdf`?

**Đáp án:** Không. `inline` gợi ý xử lý trực tiếp. Nếu server muốn gợi ý tải xuống có thể dùng `attachment` và filename, nhưng hành vi cuối còn do user agent và người dùng.

### Bài 14 — `Content-Disposition` và `Range`

Response có `206 Partial Content`, `Content-Range: bytes 0-99/1000` và `Content-Disposition: attachment; filename="large.bin"`. Header nào định nghĩa đoạn byte?

**Đáp án:** **`Content-Range`** định nghĩa vị trí đoạn 0–99 trong biểu diễn 1.000 byte; `Content-Disposition` gợi ý tên/cách xử lý file, không xác định phạm vi byte.

### Bài 15 — Filename và quyền truy cập

Client gửi multipart part `name="tenant"; filename="admin.csv"`, và backend cấp quyền admin vì thấy chữ “admin”. Sai ở đâu?

**Đáp án:** Cả `name` lẫn `filename` do caller có thể tự khai; **không phải chứng cứ authentication/authorization**. Quyền phải dựa trên principal đã xác thực và chính sách tài nguyên.

### Bài 16 — Tên file trên response có phải đường dẫn tuyệt đối?

Server gửi `Content-Disposition: attachment; filename="../../internal/report.pdf"`. Browser có nên lưu theo nguyên path đó?

**Đáp án:** Không. Client phải coi tên được đề xuất là dữ liệu không đáng tin, loại các thành phần path không an toàn và áp chính sách lưu file riêng. Server cũng phải sanitize trước khi gửi.

## 15. Checklist thiết kế với `Content-Disposition`

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Đã xác định ngữ cảnh request-part hay response header? | Không dùng nhầm quy tắc `form-data` với `attachment`/`inline`. |
| Request multipart có boundary hợp lệ? | `Content-Type` toàn request khớp delimiters trong body. |
| Part có tên field đúng contract? | `name` khớp `@RequestPart`/`@RequestParam`, không nhầm với filename. |
| Có xử lý field cùng tên nhiều lần? | Có quy tắc list/duplicate/validation và giới hạn số part. |
| Có phân biệt filename vắng mặt/rỗng? | Có; không đồng nhất file rỗng với thiếu part. |
| Có parse quoted parameters an toàn? | Có MIME/HTTP parser, không split thủ công bằng dấu `;`. |
| Có xử lý Unicode đúng ngữ cảnh? | Request theo RFC 7578; response `filename*` theo RFC 6266/RFC 8187. |
| Filename caller có bị dùng làm path không? | Không; storage key server tạo và display name được chuẩn hóa. |
| Loại file đã được xác minh? | Không chỉ tin `filename`/`Content-Type` do client khai. |
| Response download có media type phù hợp? | `Content-Type` dựa trên dữ liệu đã kiểm tra; disposition chỉ là cách xử lý. |
| Tên download có escape/encoding đúng? | Header builder phù hợp, ASCII fallback khi cần, không header injection. |
| Dữ liệu private có chính sách auth/cache không? | Có quyền tài nguyên, `Cache-Control` thích hợp, không coi attachment là bảo mật. |
| Cross-origin fetch có đọc được header khi cần? | CORS expose `Content-Disposition` phù hợp, không bỏ authentication. |
| Upload/download có kiểm soát size và retry? | Giới hạn multipart/byte, xử lý 413, Range/206, redirect và kết nối lỗi. |
| Đã kiểm thử với client thực tế? | Browser, curl, Spring và proxy được kiểm tra về tên tệp/Unicode/headers. |

## Ghi nhớ

**Trong request `multipart/form-data`**, `Content-Disposition: form-data; name="..."` cho biết **tên form field** và `filename` (nếu có) là **tên tệp do caller khai**, không phải đường dẫn lưu trữ được phép. **Trong HTTP response**, `Content-Disposition: attachment` hoặc `inline` gợi ý cách client xử lý nội dung, còn `filename`/`filename*` đề xuất tên khi lưu tệp. **Quy tắc `filename*` cho response không được áp nguyên vào multipart upload**.

Hãy phân biệt **request header**, **part header**, **part content** và **response header**; dùng parser/builder chuẩn cho quoting và Unicode; tách **original filename**, **display name** và **storage key**; kiểm tra quyền và định dạng tệp thay vì tin vào tên do client gửi. Khi debug, đọc đồng thời method, URI, `Content-Type`, status, cache/CORS, redirect, byte range và kết nối để xác định đúng nguyên nhân.

**Tài liệu chuẩn tham khảo:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 6266 (*Use of the Content-Disposition Header Field in the Hypertext Transfer Protocol*); RFC 8187 (*Indicating Character Encoding and Language for HTTP Header Field Parameters*); RFC 2046 (*MIME multipart syntax*); RFC 9110 (*HTTP Semantics*: content, range, conditional requests và status); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*). Với `curl`, browser `FormData`/Fetch và Spring Boot, cần kiểm tra tài liệu cùng hành vi của **đúng phiên bản triển khai**.
