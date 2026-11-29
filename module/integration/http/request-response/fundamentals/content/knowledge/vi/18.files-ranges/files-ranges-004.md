# Trả tệp tải xuống với Content-Type và Content-Disposition

Một API có thể lưu tệp thành công nhưng vẫn làm người dùng khó chịu khi tải xuống: PDF bị hiển thị thành ký tự lạ, CSV có tên không dấu, ảnh mở trực tiếp thay vì được đề xuất lưu, hoặc JavaScript không đọc được tên tệp từ response. Phần lớn vấn đề này nằm ở cách server tạo **HTTP response**, đặc biệt là hai trường:

- **`Content-Type`**: nội dung trả về thuộc **media type** nào, ví dụ `application/pdf` hoặc `image/png`?
- **`Content-Disposition`**: client nên **xử lý nội dung** như một phần hiển thị trực tiếp (`inline`) hay tệp đính kèm (`attachment`), và tên tệp được đề xuất khi lưu là gì?

Hai trường bổ sung cho nhau nhưng không thay thế nhau. Một `Content-Type: application/pdf` không bắt buộc trình duyệt phải tải file xuống, còn `Content-Disposition: attachment` không chứng minh byte thật sự là PDF. Cả hai đều **không cấp quyền truy cập**; authorization, kiểm tra dữ liệu, cache và xử lý kết nối phải được thiết kế riêng.

Bài học nằm trong chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu toàn module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời thực hành cache, redirect, content negotiation và lỗi truyền tải. Bài này dùng **download response** để kết nối những kiến thức đó với cách gửi tệp an toàn và tương thích.

Sau bài học, bạn có thể:

- Đọc một response tải tệp, xác định **status, Content-Type, Content-Disposition, Content-Length** và body.
- Phân biệt `inline`, `attachment`, `filename`, `filename*` theo ngữ nghĩa HTTP.
- Trả tên tệp Unicode có **fallback ASCII** đúng quy tắc của RFC 6266 và RFC 8187.
- Biết lúc nào dùng `application/octet-stream`, media type cụ thể, charset, `Content-Encoding` và `X-Content-Type-Options`.
- Thiết kế download toàn phần, HEAD, conditional GET, byte ranges (`206`/`416`), streaming và cache.
- Tạo response tải tệp trong Java Spring Boot, kiểm tra bằng `curl` và xử lý CORS cho frontend.
- Tránh lộ file theo ID, path traversal, header injection, content sniffing và tải trùng khi redirect/retry.

## 1. Giải phẫu một HTTP response tải xuống

Giả sử người dùng gọi:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Accept: application/pdf

```

Server có thể trả một response thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 102400
Cache-Control: private, max-age=0
X-Content-Type-Options: nosniff

[102400 byte dữ liệu PDF thực tế]
```

Đây là **minh họa logic**: dòng trong ngoặc vuông không phải 102.400 byte thật. HTTP/1.1 trên wire dùng CRLF để phân cách các dòng, và `Content-Length` phải phản ánh chính xác số byte content được gửi nếu trường này xuất hiện.

| Thành phần | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| `200 OK` | Request GET được xử lý thành công, response chứa biểu diễn tài nguyên. | Không tự chứng minh client đã lưu xong trên đĩa. |
| `Content-Type: application/pdf` | Server công bố representation là PDF. | Không chứng minh file sạch hoặc có cấu trúc PDF thật nếu chưa kiểm tra. |
| `Content-Disposition: attachment` | Gợi ý xử lý nội dung như tệp đính kèm. | Không bảo đảm mọi client phải mở hộp thoại lưu. |
| `filename="report.pdf"` | Gợi ý tên tệp. | Không phải path tuyệt đối hay tên bắt buộc trên máy client. |
| `Content-Length: 102400` | Số byte của **response content** theo HTTP khi trường này được dùng. | Không phải số ký tự, và không nhất thiết là kích thước tệp gốc trước content coding. |
| `Cache-Control: private, max-age=0` | Chỉ cache riêng được lưu theo quy tắc và response đã hết độ tươi ngay. | Không đồng nghĩa `no-store` hoặc cấm client lưu tệp. |
| `X-Content-Type-Options: nosniff` | Tín hiệu giảm một số hành vi sniff media type không mong muốn của browser. | Không thay thế validation hay tuyệt đối chặn mọi loại nội dung nguy hiểm. |

### 1.1. Quy trình từ URI đến tệp

```mermaid
flowchart TD
    A["Client: GET /files/f-42/download"] --> B["Router / Controller"]
    B --> C{"Xác thực và có quyền với f-42?"}
    C -- "Không" --> D["401 / 403 / 404 theo chính sách"]
    C -- "Có" --> E["Resolve ID tới storage key server kiểm soát"]
    E --> F{"Tệp tồn tại và được phép phục vụ?"}
    F -- "Không" --> G["404 / 410 hoặc lỗi phù hợp"]
    F -- "Có" --> H["Xác định media type, tên hiển thị, validator, cache policy"]
    H --> I{"Conditional request hoặc Range?"}
    I --> J["200 / 206 / 304 / 416 theo điều kiện"]
    J --> K["Gửi headers nhất quán và stream byte nếu có body"]
```

Thứ tự xử lý có thể khác tùy server, gateway và framework. Sơ đồ chỉ nhấn mạnh rằng **đọc tệp, phân quyền, chọn response và truyền byte** là các trách nhiệm khác nhau. Một request có thể bị CDN/ingress từ chối trước khi controller được gọi.

### 1.2. Download khác response tạo file sau upload

Upload thành công thường có `POST`/`PUT` và final status như `201 Created` hoặc `204 No Content`. Điều đó **không bắt buộc** response của upload phải chứa byte của file hay `Content-Disposition: attachment`.

Một luồng API thường gặp:

```text
POST /v1/files             → 201 Created, Location: /v1/files/f-42
GET  /v1/files/f-42        → 200 OK, JSON metadata
GET  /v1/files/f-42/download → 200 OK, byte tệp + download headers
```

Đây là **thiết kế API giả định**, không phải mẫu URL bắt buộc của HTTP. Đổi tên endpoint không tự thay đổi việc server trả JSON hay byte: phải xem status, `Content-Type` và hợp đồng thực tế.

## 2. `Content-Type`: media type của **representation đang gửi**

`Content-Type` mô tả media type của representation trong response. Một vài ví dụ:

| Nội dung được trả | `Content-Type` có thể dùng | Ghi chú |
|---|---|---|
| PDF đã xác minh | `application/pdf` | Browser có thể hiển thị hoặc tải tùy disposition/policy. |
| Ảnh PNG | `image/png` | Có thể hiển thị trực tiếp nếu client hỗ trợ. |
| Ảnh JPEG | `image/jpeg` | Không suy từ đuôi `.jpg` mà không xác minh nội dung. |
| File ZIP | `application/zip` | ZIP là loại file; không tự đồng nghĩa HTTP `Content-Encoding: gzip`. |
| CSV UTF-8 | `text/csv; charset=utf-8` | Charset áp dụng cho cách mã hóa **nội dung văn bản**. |
| Văn bản thuần UTF-8 | `text/plain; charset=utf-8` | Tránh browser đoán encoding từ byte. |
| Loại chưa xác định hoặc file nhị phân chung | `application/octet-stream` | Thường kết hợp `attachment` khi muốn đề xuất tải. |

**Không có một `Content-Type` duy nhất dành riêng cho thao tác “download”.** Cùng một byte PDF thường nên được mô tả là `application/pdf` dù response có `inline` hay `attachment`. `application/octet-stream` là fallback chung khi không biết hoặc không muốn công bố loại cụ thể theo hợp đồng; nó không làm dữ liệu trở nên an toàn.

### 2.1. Media type khác tên file

Ví dụ file có tên `portrait.png` nhưng byte lại là HTML:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Disposition: attachment; filename="portrait.png"

[byte HTML, không phải ảnh PNG]
```

Đây là **response logic minh họa trường hợp dữ liệu mâu thuẫn**, không phải mẫu nên triển khai. Server không nên lấy extension trong tên file do caller khai rồi tự gắn media type tương ứng mà không kiểm tra. Các nguy cơ có thể gồm tải nhầm loại, content sniffing, xử lý tệp nguy hiểm hoặc hiển thị nội dung không mong muốn.

Nên tách:

1. **Original filename** do client cung cấp khi upload.
2. **Stored content type** đã được xác minh và gắn với object trong storage.
3. **Download display name** do server chuẩn hóa/chọn.
4. **Storage key** chỉ server quản lý.

Tên hiển thị có thể giữ `report.pdf`, trong khi storage key là một ID không liên quan, ví dụ `objects/2026/11/f-42`.

### 2.2. Charset áp dụng cho text, không phải mọi byte file

Nếu trả CSV:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders.csv"

id,total
o-1,150
```

Ví dụ body ngắn chỉ nhằm minh họa, không liệt kê framing. `charset=utf-8` giúp client biết cách giải mã byte văn bản. Với PDF/PNG/ZIP, không tự thêm `charset=utf-8` để “chỉ định tiếng Việt trong tên tệp”; **charset của nội dung và mã hóa tham số filename của header là hai việc khác nhau**.

Nếu dữ liệu CSV được người dùng mở trong ứng dụng bảng tính, cần cân nhắc **CSV formula injection**: giá trị bắt đầu bằng các ký tự như `=`, `+`, `-`, `@` có thể bị diễn giải thành công thức tùy ứng dụng. Đây là vấn đề **nội dung CSV**, không thể sửa chỉ bằng `Content-Disposition`.

### 2.3. `Content-Encoding` không phải `Content-Type`

Hai trường này có vai trò khác:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding

[content được gzip theo hợp đồng HTTP]
```

- `Content-Type` mô tả loại representation **sau khi áp dụng việc giải mã content coding** theo ngữ nghĩa HTTP.
- `Content-Encoding: gzip` thông báo representation được mã hóa bằng gzip như một **content coding**.
- `Content-Length`, nếu có, phải tính theo **byte của content đã mã hóa được truyền**, không phải số byte văn bản sau giải nén.
- Một file `.zip` phục vụ với `Content-Type: application/zip` thường **không cần** thêm `Content-Encoding: gzip` chỉ vì nó là một định dạng tệp nén.

Khi hỗ trợ Range, phải đặc biệt cẩn thận: byte ranges áp dụng cho **selected representation**, có thể là dạng đã qua content coding. Muốn tải tiếp một file theo offset của byte gốc, client/server phải thống nhất representation và validator; việc một bên đếm byte nén, bên kia đếm byte giải nén sẽ gây hỏng dữ liệu.

### 2.4. `nosniff` là phòng vệ bổ sung

Một response có thể thêm:

```http
X-Content-Type-Options: nosniff

```

Trường này hỗ trợ browser hạn chế một số hành vi **đoán loại content** (đặc biệt đối với ngữ cảnh script/style và các xử lý liên quan). Nhưng không nên hiểu nó bảo đảm mọi file nguy hiểm sẽ luôn được tải xuống hoặc mọi browser sẽ cư xử giống nhau. Cần xác minh media type, giới hạn loại upload, cấu hình hostname phục vụ tệp và những biện pháp phòng vệ độc lập.

## 3. `Content-Disposition`: `inline` hay `attachment`?

RFC 6266 mô tả `Content-Disposition` ở HTTP response. Hai disposition types phổ biến nhất:

| Giá trị | Ý định của server | Điều client có thể làm |
|---|---|---|
| `inline` | Xử lý content như biểu diễn có thể hiển thị trong ngữ cảnh hiện tại. | Mở PDF/ảnh/văn bản trực tiếp nếu có khả năng và chính sách cho phép. |
| `attachment` | Gợi ý xử lý content như tệp đính kèm để lưu/tải xuống. | Đề xuất lưu với tên trong `filename` hoặc `filename*` khi có. |

### 3.1. Ví dụ PDF `inline`

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: inline

[byte PDF thực]
```

Browser có viewer PDF có thể mở tài liệu ngay trong tab. Nhưng `inline` không buộc mọi client phải hiển thị; cách xử lý còn tùy user agent, tùy chọn người dùng, chính sách bảo mật và loại content thực.

### 3.2. Ví dụ PDF `attachment`

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="guide.pdf"

[byte PDF thực]
```

Browser thường đề xuất tải tệp, nhưng server **không kiểm soát tuyệt đối đường dẫn và tên file cuối cùng trên máy người dùng**. Người dùng có thể đổi tên, trình tải xuống có thể áp dụng chính sách riêng, hoặc một script có thể chọn đường dẫn khác.

### 3.3. Khi không có `Content-Disposition`

`Content-Disposition` là thông tin bổ sung, không bắt buộc cho mọi response có body. Nếu không có:

- Browser có thể hiển thị ảnh/PDF/text dựa trên `Content-Type` và khả năng hỗ trợ.
- Trình tải xuống có thể chọn tên từ URL, metadata khác hoặc quy tắc riêng.
- API client có thể chỉ đọc bytes, không có khái niệm hộp thoại lưu tệp.

Do đó, **thiếu `Content-Disposition` không đồng nghĩa HTTP response sai**, nhưng endpoint chuyên download nên đặt header có chủ đích để có hành vi dễ dự đoán hơn.

### 3.4. Disposition không thay thế content negotiation

Client có thể gửi `Accept: application/pdf` để mong nhận PDF. Server có thể trả PDF với `inline` hoặc `attachment`. Nếu client chỉ chấp nhận JSON mà server chọn PDF, cần xem cơ chế thương lượng của endpoint; trong một số trường hợp `406 Not Acceptable` có thể phù hợp.

`Accept` liên quan loại **response representation**, còn `Content-Disposition` là cách xử lý representation đó. Chúng không cùng một trục lựa chọn.

## 4. Đặt tên tải xuống: `filename` và `filename*`

### 4.1. `filename`: tên đề xuất thông thường

```http
Content-Disposition: attachment; filename="report-2026.pdf"

```

`filename` là parameter chứa tên file đề xuất. Nếu giá trị có dấu cách hoặc dấu chấm phẩy, cần dùng cú pháp quoted-string/escaping đúng; không tự tách chuỗi ở mọi dấu `;`.

Ví dụ:

```http
Content-Disposition: attachment; filename="quarter;final.pdf"

```

Dấu chấm phẩy **bên trong dấu nháy kép** thuộc tên tệp. Một parser tự dùng `split(";")` sẽ hiểu sai cấu trúc.

### 4.2. Unicode trong response: dùng `filename*` theo chuẩn

RFC 6266 cho phép `filename*` theo cú pháp tham số mở rộng (RFC 5987, được RFC 8187 cập nhật). Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

Ở đây:

- `filename="bao-cao.pdf"` là tên **fallback ASCII**, phù hợp với những client chưa hỗ trợ extended parameter.
- `filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf` biểu diễn tên Unicode **`báo-cáo.pdf`** bằng các byte UTF-8 percent-encoded.
- Với client hiểu cả hai, RFC 6266 khuyến nghị **ưu tiên `filename*`** khi cả hai có mặt.

Trong cấu trúc `UTF-8''...`, charset là `UTF-8`; phần language sau dấu nháy đơn thứ nhất có thể rỗng, rồi đến giá trị đã được mã hóa. Không nhầm đây là cách mã hóa dữ liệu PDF: nó **chỉ mã hóa tham số tên tệp ở header**.

### 4.3. Đặc biệt: quy tắc upload `multipart/form-data` khác download

Trong **multipart request part**, bạn thường thấy:

```text
Content-Disposition: form-data; name="file"; filename="bao-cao.pdf"
```

Theo RFC 7578, `filename*` kiểu RFC 5987 **không được dùng trong `multipart/form-data`**. Nhưng trong **HTTP download response**, `filename*` là một cơ chế chuẩn để đề xuất tên Unicode.

| Ngữ cảnh | `name` | `filename` | `filename*` |
|---|---|---|---|
| Request part `multipart/form-data` | Bắt buộc để xác định form field. | Tên tệp caller cung cấp, nếu có. | **Không dùng** theo RFC 7578. |
| Response `Content-Disposition: attachment` | Không phải tham số form field. | Tên tải xuống đề xuất; nên có fallback an toàn nếu dùng Unicode. | Được hỗ trợ theo RFC 6266/RFC 8187. |
| Response `Content-Disposition: inline` | Không phải form field. | Có thể gợi ý tên khi lưu. | Có thể hỗ trợ tên được mã hóa. |

**Đừng bê nguyên một parser cho multipart upload sang xử lý response download** nếu nó áp dụng nhầm quy tắc `filename*`.

### 4.4. Không percent-decode bừa trong `filename` thường

Giả sử server trả:

```http
Content-Disposition: attachment; filename="sales%20Q4.pdf"

```

Không phải mọi user agent đều giải mã `%20` thành dấu cách trong **`filename` thường**. Hành vi khác nhau giữa client, trong khi `filename*` có quy tắc mã hóa rõ hơn cho response. Đừng tạo hai giá trị mâu thuẫn hoặc tự encode/decode nhiều lần khiến tên tệp trở nên khó dự đoán.

### 4.5. Tránh tham số trùng lặp và header malformed

Ví dụ **không nên tạo**:

```text
Content-Disposition: attachment; filename="one.pdf"; filename="two.pdf"
```

Một field với **nhiều parameter cùng tên** là giá trị không hợp lệ theo RFC 6266. Client có thể thử phục hồi theo cách khác nhau, nhưng server nên phát một header **hợp lệ, nhất quán**, dùng một `filename` và (nếu cần) một `filename*`.

Đặc biệt với tên chứa dấu ngoặc kép, backslash, control characters hoặc Unicode, hãy dùng **HTTP header builder** được bảo trì, không tự ghép chuỗi thủ công.

## 5. Tên tệp hiển thị không phải đường dẫn lưu trữ

Server nhận upload có thể đã ghi metadata `originalFilename="../../secret.txt"`. Nếu sau đó phản chiếu trực tiếp vào `Content-Disposition`, nó vừa làm tăng rủi ro header injection vừa khiến client nhận tên file nguy hiểm.

### 5.1. Tách ba lớp định danh

| Khái niệm | Ví dụ | Ai chịu trách nhiệm? |
|---|---|---|
| `originalFilename` | `báo cáo tháng.pdf` | Caller cung cấp; **không đáng tin**. |
| `storageKey` | `objects/f-42/e78b...` | Server tạo, dùng để tìm dữ liệu và kiểm soát truy cập. |
| `downloadFilename` | `bao-cao-thang.pdf` hoặc tên Unicode đã làm sạch | Server chọn sau khi kiểm tra để gợi ý cho client. |

Một storage object có thể có ID `f-42` dù tên khi tải về là `report.pdf`. **Không lấy tên tệp làm khóa phân quyền**: hai người dùng có thể cùng đặt tên `report.pdf` nhưng được phép xem các object khác nhau.

### 5.2. Chuẩn hóa tên để download an toàn

Khi xây dựng tên được gợi ý:

1. Không tin dấu phân cách đường dẫn `/` và `\` hoặc các thành phần thư mục trong tên caller cung cấp.
2. Loại bỏ ký tự điều khiển, newline `CR/LF` và ký tự không phù hợp với hệ điều hành/client cần hỗ trợ.
3. Giới hạn độ dài và tránh tên hệ thống đặc biệt, dấu chấm/space bất thường ở đầu/cuối nếu có rủi ro.
4. Xem xét chuẩn hóa Unicode và sự nhầm lẫn giữa các ký tự giống nhau khi hiển thị.
5. Dùng phần mở rộng phù hợp với **định dạng đã xác minh**, không chỉ tin tên ban đầu.
6. Để header builder quote/encode tên theo đúng **ngữ cảnh response**.
7. Có fallback ASCII nếu cần tương thích nhiều user agents.

**Không thể bảo vệ bằng cách chỉ xóa chuỗi `../`**: trên các hệ điều hành khác nhau, nhiều cách biểu diễn đường dẫn và encoding có thể tạo ra cùng nguy cơ. Giải pháp cơ bản là **không dùng filename bên ngoài để truy cập filesystem** và không coi filename gợi ý là đường dẫn của client.

### 5.3. Header injection và response splitting

Đừng tạo response như sau bằng phép nối:

```java
// KHÔNG AN TOÀN nếu callerName chưa được xác minh/escape.
response.setHeader(
        "Content-Disposition",
        "attachment; filename=\"" + callerName + "\"");
```

Một tên chứa dấu nháy, backslash hoặc `\r\n` có thể làm hỏng cú pháp; với những stack xử lý kém, có rủi ro header injection/response splitting. Dùng thư viện header builder, giới hạn và làm sạch tên trước khi tạo field. Không in nguyên raw filename nhạy cảm vào log hoặc thông báo lỗi public.

## 6. `Content-Length`, streaming và các phiên bản HTTP

### 6.1. `Content-Length` tính byte, không tính ký tự

Với file text có đúng ba byte ASCII `ABC`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Disposition: attachment; filename="a.txt"
Content-Length: 3

ABC
```

Giá trị `3` là **ba byte content**, không phải vì tên file có ba ký tự. Một chuỗi tiếng Việt có thể dùng nhiều byte UTF-8 hơn số ký tự nhìn thấy.

Nếu response được **gzip content coding**, `Content-Length` (nếu có) phải tính **số byte content đã mã hóa** được gửi. Nếu response được stream mà không biết chiều dài từ đầu, server có thể **không gửi `Content-Length`** và sử dụng framing hợp lệ theo HTTP version.

### 6.2. Streaming giúp giảm áp lực bộ nhớ

Đối với file lớn, server không nên làm:

```java
// Có thể cấp phát rất nhiều RAM với file lớn:
byte[] allBytes = Files.readAllBytes(path);
```

Thay vào đó, có thể dùng Resource/file stream, response streaming hoặc cơ chế gửi file tối ưu của HTTP server. Dù streaming, vẫn cần:

- Authentication và authorization **trước khi** gửi dữ liệu.
- Kiểm tra file tồn tại, đọc được, đúng đối tượng và metadata cần thiết trước khi commit response.
- Bộ đệm hữu hạn và giới hạn số kết nối/download đồng thời.
- Xử lý client ngắt mạng, timeout, disk I/O và cleanup.
- Không tiếp tục cố trả một response lỗi JSON sau khi đã gửi một phần response body: lúc đó headers/status có thể đã được commit.

### 6.3. HTTP/1.1 so với HTTP/2/HTTP/3

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Response status | Status line `HTTP/1.1 200 OK` | Pseudo-header `:status: 200` | Pseudo-header `:status: 200` |
| Response fields | Dòng văn bản với CRLF | Header block mã hóa bằng HPACK | Header block mã hóa bằng QPACK |
| Content | Byte stream được đóng khung theo HTTP/1.1 | DATA frames trên stream | DATA frames trên QUIC stream |
| Khi chưa biết length | Có thể dùng `Transfer-Encoding: chunked` trong trường hợp phù hợp | Không dùng chunked transfer coding của HTTP/1.1 | Không dùng chunked transfer coding của HTTP/1.1 |
| `Content-Type`/`Content-Disposition` | Giữ ngữ nghĩa chung của HTTP | Giữ ngữ nghĩa | Giữ ngữ nghĩa |

**Độ dài một DATA frame không bằng kích thước file**. Một response download có thể đi qua nhiều frames. HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked`; framing và kết thúc stream được giao thức quản lý.

### 6.4. `HEAD` để kiểm tra metadata trước khi tải

Client có thể gửi:

```http
HEAD /v1/files/f-42/download HTTP/1.1
Host: api.example.test

```

Một response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 102400
ETag: "file-v7"

```

Với HEAD, server **không gửi response content**; metadata nên tương ứng với response GET đã chọn theo quy tắc HTTP, trừ những trường được phép lược. Nếu `Content-Length` xuất hiện trong HEAD, giá trị phải tương ứng với số byte content **mà GET cùng lựa chọn representation sẽ gửi**, không phải kích thước body HEAD (vốn không có).

HEAD hữu ích để biết media type, validator, tên gợi ý và chiều dài nếu được công bố, nhưng không đảm bảo client đã được cấp quyền truy cập file trong một lần GET tương lai khi trạng thái/quyền có thể thay đổi.

## 7. Tải từng phần bằng `Range` và `206 Partial Content`

Khi download file lớn hoặc cần tiếp tục một phần, client có thể gửi Range với GET. Cơ chế này **không thay đổi ý nghĩa `Content-Type` hoặc `Content-Disposition`**, nhưng làm thay đổi **status, phần byte response và metadata về phạm vi**.

### 7.1. Một byte range đơn giản

Client yêu cầu 100 byte đầu của một biểu diễn 1.000 byte:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

Server có thể đáp ứng:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="large.bin"
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 byte thực tế của selected representation]
```

Dòng body trong ngoặc là **chú thích**, không phải đúng 100 byte. Trong response thực, content phải chứa đúng phần byte được khai.

| Trường | Vai trò |
|---|---|
| `Range: bytes=0-99` | Client yêu cầu byte offsets từ 0 đến 99, tính cả hai đầu. |
| `206 Partial Content` | Server trả thành công một phần selected representation. |
| `Content-Range: bytes 0-99/1000` | Phạm vi được trả và tổng độ dài representation là 1.000 byte. |
| `Content-Length: 100` | Response content gồm đúng 100 byte trong ví dụ này. |
| `Content-Disposition: attachment; filename="large.bin"` | Vẫn gợi ý cách xử lý và tên file, **không xác định offset**. |

`Range` được định nghĩa cho GET; server có thể **bỏ qua Range** và trả `200 OK` với toàn bộ representation khi không hỗ trợ hoặc quyết định không xử lý range theo HTTP. `Accept-Ranges: bytes` là tín hiệu thông báo hỗ trợ phạm vi byte, nhưng client cần dựa vào **status thực tế**.

### 7.2. Range không thỏa: `416`

Nếu tài nguyên chỉ có 1.000 byte mà client yêu cầu:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=2000-2999

```

Server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`Content-Range: bytes */1000` nêu chiều dài hiện tại của representation trong trường hợp range không thỏa. Lỗi này **không phải vì `filename` sai**. Client cần kiểm tra lại kích thước và validator trước khi tiếp tục download.

### 7.3. Nhiều range: `multipart/byteranges`, không phải `multipart/form-data`

Một request:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-9,50-59

```

nếu được server đáp ứng bằng nhiều range, response có thể có **`Content-Type: multipart/byteranges; boundary=...`**. Mỗi part thường mang `Content-Range` và có thể có `Content-Type` mô tả representation:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 byte đầu]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 50-59/1000

[10 byte tiếp]
--RangeBoundary42--
```

Đây là **mô phỏng cấu trúc**, không phải body byte chính xác. `multipart/byteranges` dùng boundary để đóng gói **nhiều đoạn của một representation được tải xuống**; nó **không** dùng `Content-Disposition: form-data; name="file"` như request upload `multipart/form-data`. Trình tải xuống phải hiểu nội dung nhiều phần nếu chọn yêu cầu nhiều ranges.

### 7.4. `If-Range` và validator

Một file có thể thay đổi giữa hai lần tải. Client nên gắn quá trình resume với một validator phù hợp:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=1000-
If-Range: "file-v7"

```

Nếu validator `If-Range` còn thỏa, server có thể trả phần range; nếu không, server có thể **bỏ qua Range và trả toàn bộ selected representation với `200 OK`**. Với ETag, `If-Range` yêu cầu cách dùng validator phù hợp, không được coi weak ETag là tương đương strong validator.

**Không ghép byte từ hai phiên bản file khác nhau** chỉ vì có tên `report.pdf` giống nhau. Để resume an toàn, cần cùng representation, cách content coding nhất quán và validator chính xác.

## 8. Conditional GET, ETag và `304 Not Modified`

Nếu file không thay đổi, client hoặc cache có thể tránh tải lại body bằng request có điều kiện:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
If-None-Match: "file-v7"

```

Nếu validator thỏa và các điều kiện khác đúng, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "file-v7"
Cache-Control: private, max-age=300

```

`304` **không mang response content**. Cache/client sử dụng representation đã lưu theo quy tắc cache và cập nhật metadata cần thiết. Không gửi một body PDF kèm `304` như thể đó là `200`.

### 8.1. ETag đại diện cho representation đã chọn

Khi trả cùng một tài nguyên ở nhiều cách mã hóa hoặc định dạng, validator và `Vary` phải nhất quán với representation mà client thực nhận. Ví dụ `Accept-Encoding: gzip` có thể chọn một dạng có byte khác với identity representation; không được dùng validator mạnh sai khiến client ghép byte không tương thích.

`Last-Modified` và `If-Modified-Since` là cơ chế ngày giờ bổ sung, nhưng ETag thường hữu ích khi cần so sánh phiên bản chính xác hơn. Nếu cần dùng `If-Match` để ghi đè một file trên server, đó là **precondition cho thao tác cập nhật**, không phải cách chỉ định tên tải xuống.

### 8.2. ETag không xác thực người dùng

Biết ETag không có nghĩa client được phép tải file. Với file private, server phải xác thực/phân quyền cho cả GET/HEAD/Range theo chính sách, không chỉ cho lần GET đầu. Ngoài ra ETag, cache metadata và log cũng có thể làm lộ sự tồn tại hoặc trạng thái tài nguyên nếu API không thiết kế nhất quán.

## 9. `Cache-Control`, `Vary` và dữ liệu riêng tư

`Content-Disposition: attachment` **không ngăn caching**. Một response file có thể được cache nếu các điều kiện HTTP cho phép, bất kể browser thường đề xuất tải xuống.

### 9.1. File công khai

Một asset công khai, có URI phiên bản bất biến, có thể được phân phối qua CDN:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="manual-v3.pdf"
Cache-Control: public, max-age=86400
ETag: "manual-v3"

```

Các giá trị trên chỉ minh họa. Nếu URI này **thật sự công khai và nội dung không nhạy cảm**, cache công khai có thể có lợi. Nên dùng versioned URLs hoặc quy trình invalidation rõ khi thay nội dung.

### 9.2. File riêng tư theo tài khoản

Với hóa đơn hoặc tài liệu cá nhân:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store

```

`no-store` yêu cầu cache không lưu request/response theo quy tắc HTTP, phù hợp khi cần hạn chế lưu trữ. `private` cấm shared cache lưu response nhưng vẫn cho phép private cache theo các quy tắc còn lại. Chọn chính sách dựa trên mức độ nhạy cảm và UX; **không mặc định `attachment` là biện pháp bảo vệ dữ liệu trên CDN**.

Một request dùng `Authorization` có các quy tắc đặc biệt đối với shared cache; đừng tự công khai response chứa file người dùng chỉ bằng `Cache-Control: public` nếu chưa xác minh điều kiện bảo mật.

### 9.3. `Vary` với content negotiation

Nếu endpoint có thể trả PDF hoặc CSV theo `Accept`:

```http
GET /v1/reports/r-42/export HTTP/1.1
Host: api.example.test
Accept: text/csv

```

Response CSV:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="report.csv"
Vary: Accept

```

Nếu server thực sự chọn representation dựa trên `Accept`, `Vary: Accept` giúp cache phân biệt biến thể. Nếu chọn content coding theo `Accept-Encoding`, `Vary: Accept-Encoding` cũng có thể cần thiết. **`Vary` liên quan các request fields đã ảnh hưởng lựa chọn response**, không phải một công cụ xác thực người dùng.

### 9.4. Không đưa bí mật vào filename hoặc URL

Không gắn token, mật khẩu hay dữ liệu riêng tư vào tên file đề xuất nếu không cần thiết: tên đó có thể xuất hiện trong lịch sử tải, thông báo hệ điều hành hoặc log của client. Tương tự, signed download URLs cần giới hạn phạm vi/thời gian và kiểm soát log/referrer, vì URL có thể trở thành một bearer credential theo hợp đồng.

## 10. Bảo mật download: authorization, path và dữ liệu nguy hiểm

### 10.1. Kiểm tra quyền theo object, không theo tên file

Giả sử user A gọi:

```http
GET /v1/files/f-99/download HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED

```

Server phải kiểm tra user A có quyền với **file ID `f-99`** hay không. Việc filename là `public.pdf` hoặc request có `Accept: application/pdf` không trao quyền.

Một tài nguyên không được phép truy cập có thể dẫn đến `403 Forbidden`, hoặc `404 Not Found` nếu API có chính sách che giấu sự tồn tại; thiếu hoặc không hợp lệ credentials thường liên quan `401 Unauthorized` với `WWW-Authenticate` thích hợp.

### 10.2. Tránh path traversal khi resolve ID

**Không** làm:

```java
// KHÔNG AN TOÀN: id do người gọi kiểm soát và được dùng trực tiếp làm path.
Path path = storageRoot.resolve(request.getParameter("filename"));
return new FileSystemResource(path);
```

Caller có thể thử dùng `../`, encoding hoặc dấu phân cách đường dẫn. Thiết kế tốt là:

1. Nhận **resource ID** theo hợp đồng.
2. Xác thực principal và **phân quyền cho resource ID**.
3. Truy vấn metadata/storage key do server kiểm soát.
4. Chỉ mở tệp trong kho lưu trữ được phép, chống traversal/symlink race theo môi trường.
5. Chọn media type và filename download từ metadata đã chuẩn hóa.
6. Chỉ sau đó mới xây dựng response và bắt đầu stream.

Ngay cả khi storage là object store, key và bucket phải nằm trong phạm vi server được phép truy cập; không nhận tùy ý `bucket`/`key` do client gửi rồi bỏ qua authorization.

### 10.3. Phục vụ nội dung active

Một tệp do người dùng upload có thể là HTML, SVG chứa script, hoặc một định dạng có khả năng thực thi trong ứng dụng xem file. Nếu phục vụ trực tiếp dưới **cùng origin có cookie/privilege của ứng dụng**, browser có thể tạo rủi ro XSS hoặc dữ liệu bị diễn giải ngoài dự định.

Các lớp phòng vệ có thể gồm:

- Chặn/kiểm tra loại file không được phép ngay khi upload.
- Xác minh nội dung trước khi publish.
- Trả `Content-Type` đã kiểm tra, dùng `attachment` với những loại không muốn hiển thị trực tiếp.
- Bổ sung `X-Content-Type-Options: nosniff`, và CSP/sandbox khi thích hợp.
- Cân nhắc **download domain/origin riêng**, không chia sẻ cookie đặc quyền.
- Chỉ cấp quyền truy cập file theo chính sách tài khoản/tenant.

**Không có một header đơn lẻ đảm bảo an toàn tuyệt đối**. `attachment` không biến nội dung độc hại thành nội dung đáng tin; nó chỉ thay đổi cách client được gợi ý xử lý.

### 10.4. Signed URLs và redirect tới object storage

Một API có thể trả redirect tới URL có chữ ký ngắn hạn trong object storage. Phương án đó giúp giảm tải truyền byte qua app nhưng cần:

- Kiểm tra authorization **trước khi cấp URL**.
- Giới hạn thời gian sống, phương thức, object và phạm vi của URL.
- Không tự chuyển `Authorization`/cookie của app sang origin khác khi client làm theo redirect.
- Xử lý `Content-Type`/`Content-Disposition` tại **response cuối từ storage**, không giả định headers của response redirect sẽ tự áp dụng.
- Kiểm soát log, referral/leak và chính sách cache cho signed URL.

Khi signed URL trả file, tên file hiển thị có thể được định nghĩa bởi response của object storage hoặc bởi tham số điều chỉnh response theo hợp đồng của nhà cung cấp, **không tự do ghép query tùy ý** nếu chưa kiểm tra tính hợp lệ chữ ký.

## 11. Browser và CORS: JavaScript có đọc được tên file không?

Trình duyệt xử lý một **navigation download** khác với ứng dụng JavaScript gọi `fetch` để tự điều khiển việc tải file.

### 11.1. Navigation trực tiếp

Một link tới `/v1/files/f-42/download` có thể khiến browser mở PDF hoặc đề xuất tải file theo `Content-Type`, `Content-Disposition` và cài đặt người dùng. Browser có thể dùng tên từ response, URL hoặc quy tắc tải xuống; **không bảo đảm luôn dùng chính xác `filename`**.

### 11.2. `fetch` cross-origin và response header bị ẩn

Frontend ở `https://app.example.test` gọi API ở `https://api.example.test`:

```javascript
const response = await fetch(
  "https://api.example.test/v1/files/f-42/download",
  { credentials: "include" }
);

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}

const disposition = response.headers.get("content-disposition");
console.log(disposition);
```

Nếu response header tồn tại nhưng `disposition` vẫn là `null`, có thể do CORS không **expose** `Content-Disposition`. Trường này không thuộc nhóm CORS-safelisted response header names thông thường.

Server có thể trả:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Content-Disposition
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"

```

Đây chỉ là **đoạn response headers minh họa**, không phải body. Nếu dùng credentialed CORS, phải cấu hình origin cụ thể và credentials phù hợp; không ghép wildcard `*` với cơ chế credentials không tương thích. **Expose header không cấp quyền tải file**: server vẫn cần authentication/authorization độc lập.

### 11.3. Không tự parse tên file bằng `split`

Đừng làm:

```javascript
// Dễ sai khi có quoted-string, dấu ;, filename* hoặc escape.
const name = disposition.split("filename=")[1];
```

Phân tích `Content-Disposition` cần hiểu quoted-string, các parameter và `filename*`. Nếu API do bạn quản lý, một lựa chọn đơn giản hơn là trả tên download được server xác minh **trong metadata JSON riêng** hoặc dùng thư viện parser được kiểm thử. Nếu frontend tự tạo `Blob`/object URL để tải, phải quản lý byte, object URL lifetime và policy tên file mà script cung cấp.

### 11.4. CORS không phải cơ chế xác thực

`curl` và nhiều client không phải browser không chịu các hạn chế JavaScript CORS. Bỏ `Access-Control-Expose-Headers` có thể khiến frontend không thấy filename, nhưng **không bảo vệ tài nguyên** khỏi truy cập trái phép. File riêng tư vẫn cần kiểm tra credential, quyền object, TLS và cache policy.

## 12. `curl`: kiểm tra download và response headers

Những ví dụ sau dùng endpoint giả định `http://localhost:8080` do người thực hành kiểm soát. File đầu ra là test data; không dùng token thật trong log hoặc trace được chia sẻ.

### 12.1. In headers, lưu body vào tệp có tên do client chọn

```bash
curl --http1.1 -D - \
  --output ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-D -` in response headers; `--output`/`-o` đặt tên file **do client quyết định**. Điều này giúp tránh phụ thuộc vào việc `curl` diễn giải `filename`. Khi cần báo lỗi, hãy kiểm tra HTTP status thay vì chỉ xem tệp đầu ra có tồn tại.

### 12.2. Chỉ đọc metadata bằng HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/v1/files/f-42/download'
```

`-I` gửi HEAD. Server có thể trả `Content-Type`, `Content-Disposition`, `Content-Length` và `ETag` mà **không gửi body**. Không phải mọi endpoint tùy biến đều cho HEAD như mong đợi; phải kiểm tra route và server.

### 12.3. Tải một khoảng byte

```bash
curl --http1.1 -D - \
  -r 0-99 \
  -o ./first-100-bytes.bin \
  'http://localhost:8080/v1/files/f-42/download'
```

`-r 0-99` gửi request Range. Kiểm tra server có thực sự trả **`206 Partial Content`** với `Content-Range` phù hợp hay không; nếu server bỏ qua Range và trả `200`, file đầu ra có thể là **toàn bộ representation**, không phải chỉ 100 byte.

### 12.4. Tránh tin tuyệt đối tên file do server gợi ý

`curl` có các tùy chọn `-O` (lấy tên từ URL) và `-J`/`--remote-header-name` (dùng tên từ `Content-Disposition` theo khả năng được hỗ trợ). Với một server không đáng tin, tên đề xuất có thể xung đột hoặc gây nguy hiểm cho hệ thống file. Trong tác vụ tự động, **đặt `--output` rõ ràng** thường kiểm soát tốt hơn đường dẫn và ghi đè.

### 12.5. Download qua redirect

```bash
curl --http1.1 -L -D - \
  -o ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-L` cho phép curl theo redirect. Kiểm tra **response cuối** và destination, đặc biệt khi API chuyển sang object storage. Không tự động chuyển credentials hoặc dữ liệu nhạy cảm sang origin khác nếu chưa biết chính sách client và server.

### 12.6. Đừng lưu error JSON thành file PDF mà không kiểm tra status

Nếu server trả:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"title":"Forbidden","status":403}
```

thì đó **không phải file PDF**, dù request URL chứa `/download` hoặc bạn dùng `--output report.pdf`. Client nên kiểm tra status, media type và lỗi trước khi xem nội dung là file tải thành công.

## 13. Spring Boot: tạo response file an toàn

### 13.1. Trách nhiệm của service, không chỉ controller

Một endpoint tải tệp thường cần:

1. Nhận ID của file từ path, **không lấy path vật lý do người gọi tự do chọn**.
2. Xác thực và kiểm tra quyền theo ID/tenant.
3. Resolve sang storage path/key **do server kiểm soát**.
4. Tìm **media type đã xác minh** và **tên download đã chuẩn hóa**.
5. Xác nhận resource có thể đọc và tính kích thước nếu thích hợp.
6. Tạo `Content-Type`, `Content-Disposition`, cache policy và những metadata khác.
7. Truyền byte bằng resource/stream phù hợp với tuổi thọ response.

### 13.2. Ví dụ `ResponseEntity<Resource>` với tệp ổn định trên đĩa

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(
        Path serverControlledPath,
        String safeAsciiFilename,
        MediaType verifiedMediaType) {
}

@RestController
@RequestMapping("/v1/files")
class DownloadController {
    private final DownloadService service;

    DownloadController(DownloadService service) {
        this.service = service;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id)
            throws IOException {

        // Service phải xác thực/phân quyền caller theo id.
        // Không dùng id hoặc client filename trực tiếp làm filesystem path.
        DownloadAsset asset = service.findAuthorizedAsset(id);

        Resource resource =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .contentLength(Files.size(asset.serverControlledPath()))
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("X-Content-Type-Options", "nosniff")
                .cacheControl(CacheControl.noStore())
                .body(resource);
    }
}
```

`DownloadService` là thành phần **giả định do ứng dụng triển khai**; ví dụ tập trung vào cách tạo headers và resource. Service phải bảo đảm quyền truy cập và kiểm tra đường dẫn nằm trong kho hợp lệ. Tệp giả định có trạng thái **ổn định/không thay đổi khi đang truyền**, vì `Files.size(...)` tính trước mà tệp bị sửa giữa chừng có thể tạo `Content-Length` sai với byte thực gửi. Trong sản phẩm thật, cần xử lý file bị xóa, symlink, filesystem permissions, lỗi I/O và trạng thái resource trước khi commit response.

**Không biến `ResponseEntity<Resource>` thành cơ chế bảo mật mặc định**. Nếu service trả nhầm path hoặc media type do client kiểm soát, controller vẫn có thể lộ tệp. Đoạn code cũng chưa triển khai Range, conditional GET hoặc ETag; cần bổ sung/test riêng theo yêu cầu.

### 13.3. Tên Unicode với Spring `ContentDisposition`

Spring Framework có builder hỗ trợ truyền filename với charset trong những phiên bản thích hợp, ví dụ về ý định:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;

ContentDisposition disposition = ContentDisposition
        .attachment()
        .filename("báo-cáo.pdf", StandardCharsets.UTF_8)
        .build();
String headerValue = disposition.toString();
```

Kiểm tra chuỗi header thực sự được **phiên bản Spring đang dùng** tạo ra (kể cả fallback và `filename*`) và thử trên những client cần hỗ trợ. Không tự tin rằng cùng một builder trong mọi phiên bản và mọi ngữ cảnh sẽ tạo **đúng cùng byte header**. Khi cần fallback ASCII tương thích cụ thể, có thể phải xây dựng theo hợp đồng download và RFC 6266/RFC 8187, sau khi kiểm tra/escape tên kỹ lưỡng.

### 13.4. Tệp lớn và `StreamingResponseBody`

Spring MVC có `StreamingResponseBody` cho phép ghi byte ra response output stream. Tuy vậy:

- Nếu response đã bắt đầu gửi, bạn **không thể an toàn đổi sang một JSON error** cho lỗi đọc file giữa chừng.
- Cần giới hạn số stream đồng thời, timeout và cấu hình executor phù hợp.
- Content-Length chỉ nên đặt khi biết chính xác số byte của selected representation.
- Với Range, phải gửi đúng status, `Content-Range` và **đúng đoạn byte**, không đơn giản chỉ bỏ qua N byte trong một luồng bất kỳ khi có content coding.
- Nếu resource được quản lý bởi framework hỗ trợ Range, vẫn phải kiểm thử hành vi thật theo phiên bản và loại `Resource`; không giả định mọi `InputStreamResource` đều replay/seek được.

Đối với file rất lớn, CDN/object storage hoặc cơ chế sendfile/zero-copy của web server (nếu phù hợp) có thể giảm tài nguyên cho ứng dụng. Chọn giải pháp theo thiết kế và giới hạn hạ tầng, không chỉ theo kích thước file.

### 13.5. Vì sao `Resource` thường phù hợp hơn `byte[]`?

`ResponseEntity<byte[]>` có thể tiện cho file nhỏ, vì toàn bộ byte đã nằm trong RAM. Với file lớn hoặc lượng download đồng thời cao, đọc hết file vào `byte[]` dễ gây áp lực heap. `Resource`/streaming là một cách tránh giữ toàn bộ dữ liệu trong bộ nhớ, **nhưng proxy vẫn có thể buffer response** tùy cấu hình; cần đo cả đường đi end-to-end.

## 14. Mã lỗi và quan sát qua nhiều hop

| Tình huống | Status/hiện tượng | Hành động chẩn đoán |
|---|---|---|
| Download thành công, toàn file | `200 OK` | Xem media type, disposition, length/stream và byte. |
| Trả đúng một đoạn byte | `206 Partial Content` | Kiểm tra `Content-Range` và validator. |
| File không thay đổi theo điều kiện GET | `304 Not Modified` | Không có content; sử dụng bản cache hợp lệ. |
| Range không thỏa | `416 Range Not Satisfiable` | Kiểm tra kích thước và `Content-Range: bytes */SIZE`. |
| Chưa đăng nhập hoặc credentials sai | `401 Unauthorized` | Xem `WWW-Authenticate`; không đọc nội dung như file. |
| Không đủ quyền xem object | `403 Forbidden` hoặc `404` theo policy | Kiểm tra object-level authorization. |
| ID/tài nguyên không tồn tại | `404 Not Found` | Kiểm tra ID/routing và tránh lộ file khác. |
| File được biết đã bị gỡ lâu dài | `410 Gone` nếu phù hợp | Xem hợp đồng về vòng đời tài nguyên. |
| Không có representation phù hợp `Accept` | `406 Not Acceptable` có thể xảy ra | Kiểm tra content negotiation và `Vary`. |
| Server lỗi đọc file/storage | `500`/`503` hoặc lỗi truyền tải | Xem thời điểm lỗi so với lúc đã commit headers. |
| CDN chặn request trước backend | Status do CDN/proxy phát | Truy dấu request ID, không mặc định controller đã chạy. |
| Timeout, TLS failure hoặc stream reset | Có thể **không có HTTP status** | Xem transport/TLS/proxy logs, không tự gán `500`. |

### 14.1. Lỗi sau khi đã gửi headers

Một vấn đề khó: server đã gửi `HTTP/1.1 200 OK` và bắt đầu stream file, nhưng ổ đĩa lỗi ở byte thứ 50.000. Không thể giả vờ thay thành `500` với body JSON hợp lệ sau khi status line và một phần file đã tới client.

Phía client có thể quan sát **truncated content**, kết nối đóng sớm, lỗi checksum, stream reset hoặc không đủ số byte `Content-Length` đã công bố. Vì vậy cần checksum/validator hoặc bước xác minh dữ liệu phù hợp với yêu cầu, cùng cách xử lý retry/range an toàn.

### 14.2. Log đủ để biết nguồn phát response

Ví dụ log cấu trúc **do ứng dụng tự thiết kế**:

```text
requestId=req-602
method=GET
target=/v1/files/f-42/download
fileId=f-42
authenticatedPrincipal=user-17
responseStatus=206
verifiedMediaType=application/pdf
disposition=attachment
selectedRange=0-1023
bytesActuallySent=1024
responseSource=origin
```

Các field trên không phải bộ trường HTTP được chuẩn hóa. Chỉ ghi `bytesActuallySent` nếu hệ thống **thực sự đo được byte đã gửi**, không tự suy từ `Content-Length`. Tránh log token, signed URL nhạy cảm, tên tệp riêng tư hoặc nội dung file; phải có quyền truy cập và retention phù hợp.

## 15. Bài tập tình huống có đáp án

### Bài 1 — Hai trường cùng xuất hiện

Server trả `Content-Type: application/pdf` và `Content-Disposition: attachment; filename="a.pdf"`. Hai trường có vai trò giống nhau không?

**Đáp án:** Không. `Content-Type` mô tả **media type PDF**; `Content-Disposition` gợi ý **download như tệp đính kèm** với tên `a.pdf`. Không trường nào tự chứng minh quyền truy cập hoặc độ an toàn của file.

### Bài 2 — `inline` có bắt browser phải hiển thị?

Server trả `Content-Type: image/png` và `Content-Disposition: inline`. Mọi client đều phải mở ảnh trong trang?

**Đáp án:** Không. `inline` là gợi ý; user agent, môi trường và chính sách quyết định cách hiển thị hoặc tải. API client có thể chỉ đọc byte mà không có UI.

### Bài 3 — Không có Content-Disposition

Response `200` có `Content-Type: application/pdf` nhưng không có `Content-Disposition`. Đây có phải HTTP message sai chuẩn?

**Đáp án:** Không. `Content-Disposition` không bắt buộc cho mọi response. Nhưng endpoint download nên công bố disposition/tên tệp khi muốn hành vi dễ dự đoán.

### Bài 4 — Tên Unicode

Response có `Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf`. Client hỗ trợ `filename*` nên ưu tiên tên nào?

**Đáp án:** **`báo-cáo.pdf`** theo RFC 6266; `bao-cao.pdf` là fallback ASCII cho client không hiểu `filename*`.

### Bài 5 — Upload `filename*` có giống download?

Một developer lấy header download `filename*=UTF-8''...` và yêu cầu mọi upload `multipart/form-data` phải có parameter tương tự. Điều này đúng không?

**Đáp án:** Không. `filename*` là cơ chế chuẩn trong **HTTP response Content-Disposition** theo RFC 6266, nhưng RFC 7578 **không cho dùng** parameter `filename*` theo kiểu đó trong `multipart/form-data` request parts.

### Bài 6 — Content-Length với UTF-8

Một file text có bốn ký tự nhưng sáu byte UTF-8. Nếu GET trả đúng file đó không content coding, `Content-Length` nên là 4 hay 6?

**Đáp án:** **6 byte**, nếu server dùng `Content-Length` và response body thực sự có sáu byte. HTTP đếm byte content, không đếm ký tự Unicode.

### Bài 7 — `attachment` ngăn CDN cache?

Một API trả hóa đơn cá nhân với `Content-Disposition: attachment` và `Cache-Control: public, max-age=3600`. Có thể coi an toàn vì browser sẽ tải file không?

**Đáp án:** Không. `attachment` không điều khiển caching và không phân quyền. Với hóa đơn private, cần chính sách cache phù hợp như `private` hoặc `no-store` và kiểm tra access control; công khai response nhạy cảm là rủi ro.

### Bài 8 — Range 0–99

Request gửi `Range: bytes=0-99`, server trả `206` với `Content-Range: bytes 0-99/1000`. Response phải chứa bao nhiêu byte trong trường hợp một range đơn giản?

**Đáp án:** **100 byte**. `Content-Disposition` nếu có chỉ gợi ý tên/cách tải, không thay cho `Content-Range`.

### Bài 9 — Range ngoài độ dài

Representation có 1.000 byte; client yêu cầu `bytes=2000-2999`. Status nào có thể phù hợp?

**Đáp án:** **`416 Range Not Satisfiable`**, thường kèm `Content-Range: bytes */1000`; server cũng có thể xử lý Range theo các quy tắc HTTP tương ứng. Không gọi đó là lỗi tên file.

### Bài 10 — Hai byte ranges

Server trả `Content-Type: multipart/byteranges; boundary=R` cho `206`. Có nên parse từng phần như một form field có `Content-Disposition: form-data; name="file"`?

**Đáp án:** Không. `multipart/byteranges` chứa **các đoạn byte của một representation**, mỗi part có `Content-Range` phù hợp; khác hoàn toàn với `multipart/form-data` upload.

### Bài 11 — Client xem được file cũ

Client GET lại với `If-None-Match: "v7"` và nhận `304 Not Modified`. Có thể đọc trực tiếp body PDF từ `304` không?

**Đáp án:** Không. `304` không có response content; client/cache sử dụng representation đã lưu, theo quy tắc caching và authorization.

### Bài 12 — `Content-Encoding` và Range

Client lưu 1.000 byte từ representation identity, nhưng lần sau tiếp tục bằng một request trả representation gzip. Có thể ghép byte theo cùng offset ngay không?

**Đáp án:** Không nên. Byte ranges áp dụng cho **selected representation**, và gzip tạo byte khác identity. Cần chọn representation/validator nhất quán, hoặc tải lại phù hợp để tránh file hỏng.

### Bài 13 — JS không đọc được header

Response cross-origin có `Content-Disposition`, nhưng `fetch().headers.get("content-disposition")` trả `null`. Điều gì cần kiểm tra?

**Đáp án:** CORS response có **`Access-Control-Expose-Headers: Content-Disposition`** hay không, cùng chính sách origin/credentials. Không phải cứ script không đọc được header là server không gửi nó.

### Bài 14 — Tên file nguy hiểm

Server dùng nguyên `../../secret.pdf` từ `MultipartFile.getOriginalFilename()` để lưu rồi download. Có vấn đề gì?

**Đáp án:** Filename do caller kiểm soát, có thể gây path traversal và tên hiển thị nguy hiểm. Phải dùng **storage key server-side** và tên download đã được chuẩn hóa/encode.

### Bài 15 — PDF thật hay chỉ có đuôi .pdf?

Một object chứa HTML, nhưng API dựa vào tên `report.pdf` để trả `application/pdf`. Cách này có đáng tin không?

**Đáp án:** Không. Media type phải dựa trên loại dữ liệu đã được kiểm tra/chính sách lưu trữ, không chỉ extension caller gửi. Cần phòng vệ cho nội dung active, như download attachment, nosniff và origin riêng khi phù hợp.

### Bài 16 — Lỗi giữa chừng khi streaming

Server đã gửi `200 OK` và 20 KiB đầu của file, sau đó disk I/O lỗi. Có thể đổi status thành `500` và gửi JSON lỗi ở giữa file không?

**Đáp án:** Không thể làm thế một cách hợp lệ khi headers/status đã được commit. Client có thể thấy truncated download/stream error; server phải log lỗi, đóng stream thích hợp và thiết kế retry/integrity phù hợp.

### Bài 17 — HEAD có body không?

Client gửi HEAD và server trả `Content-Length: 102400`. Server có được gửi tiếp 102.400 byte file theo sau không?

**Đáp án:** Không. HEAD response không có content. `Content-Length` nếu xuất hiện mô tả chiều dài content **GET tương ứng sẽ gửi**, không phải một body thực trong HEAD.

### Bài 18 — Download được redirect

API trả `302 Found` sang object storage có signed URL. `Content-Disposition` từ phản hồi `302` có đảm bảo browser lưu đúng tên đó sau khi GET URL cuối không?

**Đáp án:** Không. Phải kiểm tra **response cuối cùng** từ nơi phục vụ byte file và cách client xử lý. Signed URL còn cần thời hạn/phạm vi và không được lộ secrets hoặc chuyển credentials tùy tiện.

## 16. Checklist triển khai download endpoint

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Đã kiểm tra resource ID và quyền trước khi đọc file? | Có object-level authorization, không tin tên file do caller khai. |
| Storage key có tách khỏi tên hiển thị? | Có, không dùng filename trực tiếp làm filesystem path. |
| Media type có đúng representation? | Có `Content-Type` dựa trên định dạng đã xác minh, không chỉ extension. |
| Disposition có chủ đích? | `inline` hoặc `attachment` theo UX và mức độ an toàn. |
| Tên download đã được chuẩn hóa? | Không có path traversal/control chars/CRLF; header được encode/quote hợp lệ. |
| Unicode có tương thích? | `filename` fallback ASCII và `filename*` theo RFC 6266/RFC 8187 khi cần. |
| Có nhầm response filename* với multipart upload không? | Không; RFC 7578 có quy tắc riêng. |
| Có giữ Content-Length chính xác? | Có nếu biết length, theo byte content thực; nếu streaming không biết thì không khai sai. |
| Có giải quyết Content-Encoding và Range nhất quán? | Validator/offset theo selected representation, không ghép byte sai. |
| Có hỗ trợ HEAD và conditional GET đúng? | HEAD không có body; `304` không có body; ETag/Last-Modified nhất quán. |
| Có hỗ trợ Range nếu contract cần? | Trả `206`, `416` và `Content-Range` đúng; biết khi nào trả full `200`. |
| Có phân biệt multipart/byteranges với multipart/form-data? | Có parser và boundary theo đúng media type. |
| Cache policy có phù hợp độ nhạy cảm? | Public/private/no-store được chọn đúng, không dựa vào `attachment` để chặn cache. |
| Content negotiation có `Vary` khi cần? | Có, theo `Accept`/`Accept-Encoding` nếu thực sự chọn biến thể. |
| Browser fetch có đọc được Content-Disposition nếu cần? | Có CORS expose header, không coi CORS là authorization. |
| Tệp active có biện pháp phòng vệ? | Validation, `nosniff`, download origin riêng/CSP khi phù hợp. |
| Có xử lý lỗi sau khi commit headers? | Có log/tracing, integrity/retry, không chèn JSON vào luồng file dở. |
| Đã test end-to-end qua proxy/CDN? | Có đo byte, status, redirect, content coding, Range và tên file thực tế. |

## Ghi nhớ

**`Content-Type` cho biết representation thuộc media type nào; `Content-Disposition` gợi ý client xử lý representation ra sao và tên file đề xuất.** `inline` thường gợi ý hiển thị trực tiếp, `attachment` gợi ý tải như tệp đính kèm. `filename` là tên thông thường; trong **response**, `filename*` cho phép biểu diễn tên Unicode theo RFC 6266/RFC 8187, còn request part `multipart/form-data` có quy tắc khác theo RFC 7578.

Một API download vững chắc không chỉ thêm hai header. Nó còn phải **xác thực và phân quyền theo object**, chọn media type đã kiểm tra, xây dựng filename an toàn, kiểm soát `Content-Length`/streaming, xử lý `HEAD`, `Range`/`206`/`416`, `ETag`/`304`, cache và redirect. Nếu dữ liệu có thể bị coi là active content, áp thêm các lớp phòng vệ browser và tránh phục vụ tệp không đáng tin dưới origin đặc quyền.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: representation, content, methods, range, conditional requests, status); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 6266 (*Use of the Content-Disposition Header Field in HTTP*); RFC 8187 (*Indicating Character Encoding and Language for HTTP Header Field Parameters*); RFC 7578 (*multipart/form-data*); RFC 9457 (*Problem Details for HTTP APIs*). Với Spring Boot `ContentDisposition`/`Resource`, `curl`, browser và object storage/CDN, cần thử nghiệm trên **đúng phiên bản triển khai**.
