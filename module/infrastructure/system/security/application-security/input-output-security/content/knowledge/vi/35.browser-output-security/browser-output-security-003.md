# Download file phải có Content-Disposition phù hợp

Khi trả file qua HTTP, server cần quyết định browser nên hiển thị nội dung ngay trong trang hay xử lý response như một file tải xuống. Header `Content-Disposition` truyền chỉ dẫn này và có thể cung cấp tên file gợi ý cho thao tác lưu. Cấu hình sai có thể khiến nội dung đáng lẽ phải tải xuống bị browser render, làm tăng rủi ro khi file chứa HTML, SVG hoặc nội dung chủ động khác; tên file không an toàn còn có thể gây lỗi header, hiển thị gây nhầm lẫn hoặc tạo đường dẫn nguy hiểm ở phía client.

Với file do người dùng tải lên hoặc nội dung không được tin cậy, lựa chọn mặc định thường là `Content-Disposition: attachment`, kèm tên file do server tạo hoặc đã được kiểm tra chặt chẽ. Chỉ dùng `inline` khi sản phẩm thực sự cần browser hiển thị loại nội dung đó và đã có kiểm soát MIME, nguồn phục vụ, quyền truy cập và nội dung. Giá trị `filename` là gợi ý cho browser, không phải đường dẫn lưu file và không phải bằng chứng file an toàn.

Không đưa raw filename, path, CR/LF hoặc metadata client khai báo trực tiếp vào response header. Hãy lưu file bằng storage key do server tạo, xác thực quyền truy cập theo file ID, lấy metadata đã kiểm tra từ kho dữ liệu và dùng API/header builder của framework để serialize đúng cú pháp. Với tên Unicode, cung cấp fallback ASCII trong `filename` và tên UTF-8 đã encode trong `filename*` theo chuẩn hỗ trợ.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `Content-Disposition` trong response tải file.
- Chọn `attachment` hoặc `inline` theo loại nội dung và threat model.
- Tạo `filename` và `filename*` an toàn, kể cả tên Unicode.
- Ngăn CR/LF injection, path traversal và filename spoofing.
- Tách tên hiển thị khỏi storage path và file identifier.
- Kết hợp `Content-Type`, `X-Content-Type-Options: nosniff` và policy phục vụ nội dung.
- Bảo vệ download endpoint bằng authorization, cache policy và giới hạn tài nguyên.
- Kiểm thử hành vi browser, proxy, range request và tên file trên các nền tảng được hỗ trợ.

## 1. Content-Disposition làm gì?

`Content-Disposition` là response header mô tả cách user agent nên xử lý nội dung. Với response tải file, hai disposition type thường gặp là:

| Giá trị | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| `attachment` | Đề nghị browser tải/lưu nội dung như file | Tài liệu xuất, file upload, archive, dữ liệu cần lưu về máy |
| `inline` | Cho phép browser xử lý/render nội dung trong ngữ cảnh hiển thị nếu hỗ trợ | Nội dung được phép xem trực tiếp, như ảnh hoặc PDF đã có policy phù hợp |

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report-2026.pdf"
X-Content-Type-Options: nosniff
~~~

Với `attachment`, browser thường hiển thị hộp thoại tải xuống hoặc dùng hành vi download đã cấu hình. Browser có thể vẫn hiển thị file trong download UI, mở bằng ứng dụng ngoài hoặc áp dụng thiết lập người dùng. Header là chỉ dẫn cho user agent, không bảo đảm mọi browser và mọi thiết lập sẽ có UI giống nhau.

Ví dụ inline:

~~~http
Content-Type: image/png
Content-Disposition: inline
X-Content-Type-Options: nosniff
~~~

Chỉ dùng inline khi loại nội dung và nguồn đã được đánh giá. Đặc biệt, HTML, SVG, XML và một số định dạng có thể chứa script, liên kết hoặc nội dung chủ động. Không cho file không tin cậy được render cùng origin với ứng dụng nhạy cảm chỉ vì muốn có preview tiện lợi.

### Content-Disposition không phải kiểm soát quyền

Header này không xác thực người dùng, không kiểm tra quyền đọc file và không ngăn client gọi URL trực tiếp. Download endpoint vẫn phải:

- Xác thực actor.
- Kiểm tra actor có quyền đọc file cụ thể.
- Kiểm tra tenant/owner và trạng thái file.
- Áp dụng chính sách file đã bị quarantine, xóa hoặc thu hồi.
- Không để file ID có thể đoán được trở thành cơ chế authorization.

## 2. Chọn attachment hay inline

Quyết định dựa trên loại nội dung, nguồn file, khả năng thực thi nội dung và nhu cầu sản phẩm.

### Dùng attachment làm mặc định cho file không tin cậy

Các trường hợp thường nên dùng attachment:

- File do người dùng upload và được tải lại.
- HTML, SVG, XML hoặc nội dung có thể chứa script/active content.
- Archive, tài liệu văn phòng, file cấu hình hoặc file không được browser render an toàn.
- File export có dữ liệu cá nhân hoặc dữ liệu nghiệp vụ.
- File có MIME không chắc chắn hoặc không khớp extension.
- Nội dung được tạo từ template hoặc dữ liệu bên ngoài chưa được kiểm tra.

Ví dụ:

~~~http
Content-Disposition: attachment; filename="user-upload.bin"
~~~

Tên file ở đây là ví dụ cố định. Trong hệ thống thật, chọn extension và tên gợi ý từ metadata đã kiểm tra, không dùng raw filename do request gửi lên.

### Chỉ dùng inline theo allowlist nội dung

Nếu tính năng cần preview, định nghĩa allowlist MIME type và cách phục vụ cho từng loại. Ví dụ, có thể cho ảnh raster đã được decode và re-encode bởi pipeline tin cậy hiển thị inline. PDF có thể cần inline preview nếu sản phẩm có yêu cầu và browser support được kiểm thử.

Không suy ra an toàn chỉ từ extension `.png`, `.pdf` hoặc `.txt`. Kẻ gửi có thể đổi tên file hoặc khai báo Content-Type tùy ý. Phân loại dựa trên nội dung thực tế bằng quy trình kiểm tra phù hợp, và nếu có thể, chuyển đổi sang định dạng đã được kiểm soát.

Với HTML/SVG không tin cậy, ưu tiên attachment hoặc phục vụ từ origin riêng không có quyền truy cập cookie của ứng dụng chính. Nếu phải preview, dùng sandbox và policy cô lập phù hợp; không dựa duy nhất vào `Content-Disposition: inline` hoặc một CSP chung.

### Đừng dùng inline để “tiết kiệm bước tải”

Inline có thể mở file trong browser và khiến nội dung chạy trong một origin có quyền. Nếu file đến từ người dùng, nội dung có thể chứa script, link lừa đảo, form hoặc payload khai thác parser. Cân nhắc trải nghiệm preview với rủi ro origin, cookie, CORS, CSP và download. Có thể tạo preview an toàn bằng cách render file ở service cô lập rồi trả ảnh raster thay vì phục vụ nội dung gốc.

## 3. filename và filename*

Header có thể chứa tham số tên file:

~~~http
Content-Disposition: attachment; filename="annual-report.pdf"
~~~

`filename` là tham số tương thích rộng, thường dùng giá trị ASCII fallback. Tên Unicode nên được truyền qua `filename*` với extended parameter encoding theo RFC 8187:

~~~http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

Trong ví dụ, browser hỗ trợ `filename*` có thể chọn tên UTF-8; `filename` cung cấp fallback cho user agent cũ. Thứ tự tham số và cách parser chọn tên cần theo chuẩn và kiểm thử thực tế. Không tự nối raw Unicode vào header như một chuỗi tùy ý.

### Tạo fallback ASCII

Fallback nên dễ đọc, ổn định và không chứa ký tự điều khiển:

- Chuyển hoặc thay ký tự ngoài ASCII theo quy tắc sản phẩm.
- Giữ extension được server cho phép.
- Thay ký tự không hợp lệ bằng dấu gạch dưới hoặc dấu gạch ngang.
- Giới hạn độ dài.
- Tránh tên rỗng, `.`, `..` hoặc tên chỉ gồm dấu chấm/khoảng trắng.
- Không để fallback làm mất phần extension an toàn đã chọn từ server.

Không dùng fallback như một cách xác thực file. Nó chỉ là tên hiển thị gợi ý.

### Encode filename* theo RFC 8187

`filename*` dùng cú pháp extended parameter, ví dụ `UTF-8''...`. Phần sau dấu nháy đơn thứ hai là percent-encoded UTF-8 theo attr-char rules của chuẩn. Dùng thư viện/framework hỗ trợ RFC 8187 thay vì tự viết một hàm encode chung chung; `encodeURIComponent` không tự động bảo đảm mọi chi tiết serialization của header parameter đều đúng.

Không double-encode tên file. Encode một lần từ chuỗi Unicode đã được chuẩn hóa theo policy; sau đó để header builder tạo giá trị. Không decode giá trị header nhiều lần ở downstream.

## 4. Tên file hiển thị không phải storage path

Tách biệt ba khái niệm:

1. **File ID:** định danh opaque do server tạo, dùng để tìm bản ghi và kiểm tra quyền.
2. **Storage key/path:** vị trí nội bộ do server tạo, không lấy từ tên file client.
3. **Download filename:** tên gợi ý cho browser, đã được kiểm tra và serialize.

Không dùng filename do client gửi làm path trên filesystem hoặc object storage. Không ghép nó vào thư mục download, câu lệnh shell hoặc URL mà không có thiết kế riêng.

Ví dụ model:

~~~json
{
  "fileId": "file_8f31c2",
  "storageKey": "objects/2026/12/7a/7a0d9c...",
  "displayName": "Báo cáo tháng 12.pdf",
  "mediaType": "application/pdf",
  "scanStatus": "clean"
}
~~~

Đây là dữ liệu metadata nội bộ minh họa. Client chỉ nhận file ID và tên hiển thị cần thiết; storageKey không cần lộ ra ngoài. Download handler tra file ID, kiểm tra actor, kiểm tra scanStatus và đọc object theo storageKey đã lưu.

### Không tin path segment trong filename

Các chuỗi có dot segment (`..`) cùng slash, backslash, drive prefix hoặc UNC path không được phép điều khiển vị trí lưu file. Ngay cả khi browser thường bỏ path component khi lưu, không dựa vào browser để bảo vệ server. Hãy tách basename theo quy tắc platform-independent, từ chối control character và không dùng kết quả làm storage path.

## 5. Ngăn header injection và filename spoofing

Filename đến từ client là input không tin cậy. Nếu đưa raw value vào header, ký tự CR/LF có thể gây response header injection ở tầng không kiểm tra đúng. Framework hiện đại thường từ chối header value có newline, nhưng không nên phụ thuộc duy nhất vào behavior đó.

Kiểm soát:

- Từ chối CR, LF, NUL và control character khác theo policy.
- Từ chối hoặc thay path separator và path component.
- Giới hạn độ dài theo byte/character và giới hạn tổng header.
- Không cho filename chứa dấu quote hoặc backslash làm phá cú pháp; dùng serializer chuẩn để escape.
- Không nhận raw header value từ client.
- Tạo header qua API framework, không nối chuỗi thủ công.
- Trả lỗi validation rõ ràng khi tên không hợp lệ; không âm thầm dùng giá trị có thể bị hiểu khác.

Ví dụ pseudocode:

~~~javascript
function validateDisplayName(value) {
  if (typeof value !== "string" || value.length === 0) {
    throw new Error("Invalid filename");
  }

  if (/[\u0000-\u001F\u007F]/u.test(value)) {
    throw new Error("Control character in filename");
  }

  if (/[\/\\]/u.test(value)) {
    throw new Error("Path separator in filename");
  }

  if (value === "." || value === ".." || value.length > 180) {
    throw new Error("Invalid filename");
  }

  return value.normalize("NFC");
}
~~~

Ví dụ chỉ là bước validation display name; cần xử lý thêm bidi controls, reserved names và quy tắc filesystem/browser nếu sản phẩm lưu tên ở đâu đó. Với download header, dùng library serialize `Content-Disposition`; không tự ghép chuỗi từ kết quả này.

### Unicode và ký tự điều khiển hiển thị

Tên Unicode hợp lệ có thể chứa ký tự nhìn giống nhau, ký tự kết hợp hoặc bidi control làm đảo hướng hiển thị. Tùy sản phẩm, có thể từ chối hoặc loại các ký tự format/control không cần thiết, đặc biệt bidi override/isolate nếu gây nhầm lẫn trong giao diện. Không xóa Unicode một cách tùy tiện khiến hai file khác nhau thành cùng tên. Hãy lưu display name theo policy, tạo tên fallback an toàn và hiển thị file ID hoặc loại file bên cạnh khi cần phân biệt.

## 6. Extension và Content-Type phải do server quyết định

Không tin extension hoặc Content-Type do client upload khai báo. Kẻ gửi có thể đặt tên `invoice.pdf` cho nội dung HTML hoặc khai báo `image/png` cho file khác.

Pipeline nhận file nên:

1. Giới hạn kích thước upload và số lượng file.
2. Kiểm tra media type khai báo như tín hiệu phụ, không coi là sự thật.
3. Phân tích magic bytes/container và decode bằng thư viện phù hợp.
4. Kiểm tra format, cấu trúc và giới hạn parser.
5. Quét malware hoặc áp dụng pipeline xử lý theo yêu cầu sản phẩm.
6. Nếu phù hợp, re-encode sang định dạng an toàn.
7. Lưu metadata media type và extension đã xác định bởi server.
8. Chỉ cho download khi trạng thái scan/processing đạt policy.

Khi tạo response, lấy Content-Type từ metadata server đã xác minh hoặc từ mapping allowlist. Không echo request Content-Type hoặc extension raw.

### Content-Type và nosniff

Ví dụ:

~~~http
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
~~~

`X-Content-Type-Options: nosniff` yêu cầu browser không tự suy đoán MIME theo một số ngữ cảnh tải tài nguyên. Nó là lớp bổ sung; không thay thế việc đặt Content-Type chính xác, chọn disposition phù hợp hoặc cô lập nội dung không tin cậy.

Nếu không xác định được loại file, cân nhắc `application/octet-stream` cùng attachment. Không tự gán một MIME type active như `text/html` chỉ vì filename có đuôi .html.

## 7. Phục vụ nội dung không tin cậy từ origin riêng

Nếu sản phẩm cho phép preview file người dùng upload, hãy cân nhắc phục vụ chúng từ một origin riêng không chia sẻ cookie với ứng dụng chính. Origin riêng cần:

- Không có session cookie của ứng dụng chính.
- Không có credential tự động hoặc quyền truy cập API nội bộ.
- CORS không mở rộng tùy tiện.
- CSP và sandbox phù hợp nếu có render.
- Không dùng host có thể bị tenant khác kiểm soát nếu cookie/domain policy bao phủ.
- Kiểm tra quyền truy cập file trên mỗi request.

Một subdomain riêng nhưng vẫn nhận cookie Domain=.example.com có thể không cô lập như mong muốn. Dùng domain/site tách biệt khi threat model yêu cầu isolation mạnh hơn, và không cấp cookie dùng chung.

### Inline preview cần sandbox

Nếu preview HTML/SVG hoặc định dạng có thể chạy script, không render trực tiếp trong DOM của ứng dụng. Dùng sandboxed iframe với policy hạn chế, origin cô lập và CSP phù hợp. Không bật allow-same-origin hoặc allow-scripts nếu không cần; đánh giá kết hợp token và sandbox flags. Nếu không thể bảo đảm isolation, trả attachment.

## 8. Endpoint download phải kiểm tra authorization

Một endpoint như `/files/{id}/download` không được cho phép ai biết ID cũng tải được. ID ngẫu nhiên giảm khả năng đoán nhưng không thay authorization.

Quy trình:

1. Parse file ID theo schema.
2. Lấy metadata từ storage/database bằng ID.
3. Xác thực actor.
4. Kiểm tra actor có quyền đọc file trong tenant/resource context.
5. Kiểm tra trạng thái file: clean, not deleted, not quarantined, not expired.
6. Chọn Content-Type và disposition theo policy.
7. Tạo tên file display đã kiểm tra.
8. Stream file từ storage theo key nội bộ.
9. Ghi audit event tối thiểu, không ghi URL token hoặc nội dung file.

Không nhận storage path, bucket, tenant ID, filename hay MIME type làm tham số tự do để đọc file. Các giá trị này phải đến từ metadata đã kiểm soát sau khi authorization thành công.

### Signed URL

Nếu dùng signed URL, token phải có scope, thời hạn ngắn, quyền cụ thể và khả năng thu hồi theo thiết kế. Không log URL đầy đủ vì query có thể chứa signature. Không dùng tên file hoặc response disposition do caller tự chọn nếu điều đó làm thay đổi policy; server có thể cung cấp response override nhưng phải allowlist các giá trị và gắn với quyền của file.

## 9. Cache, privacy và download nhạy cảm

File tải xuống có thể chứa dữ liệu cá nhân hoặc bí mật nghiệp vụ. Chọn cache policy theo nội dung và use case:

~~~http
Cache-Control: private, no-store
Content-Disposition: attachment; filename="statement.pdf"
~~~

Với dữ liệu nhạy cảm, `no-store` giúp yêu cầu browser và shared cache không lưu response theo quy tắc HTTP. Kiểm tra proxy/CDN có tuân thủ policy và không cache bất chấp header. Không cho shared cache phục vụ file theo cookie của user A cho user B.

Nếu file công khai và cacheable, dùng URL/content version rõ ràng, cache key phù hợp và metadata không phụ thuộc session. Không áp dụng một cache policy cho mọi file.

### Không đưa secret vào URL

Tránh đặt access token hoặc session secret trong query string của download URL. URL có thể xuất hiện trong access log, browser history, Referer và analytics. Nếu cần link tải tạm thời, dùng signed URL với thời hạn và scope, redaction log, referrer policy và quy trình revoke phù hợp.

## 10. Range request, streaming và HEAD

File lớn thường hỗ trợ `Range` để browser tải từng phần hoặc tiếp tục download. Khi hỗ trợ range:

- Kiểm tra Range syntax và giới hạn số range theo implementation.
- Trả `206 Partial Content` và `Content-Range` chính xác.
- Giữ Content-Type và Content-Disposition nhất quán trên response partial.
- Đảm bảo authorization được kiểm tra trước khi stream mọi range.
- Không cho range vượt kích thước file hoặc tạo chi phí xử lý bất thường.
- Hỗ trợ HEAD theo policy, trả metadata tương ứng nhưng không stream body.
- Đóng stream và giải phóng tài nguyên khi client ngắt kết nối.

Không để code range/stream bỏ qua authorization hoặc trạng thái quarantine. Nếu dùng CDN, xác minh response 206 và header disposition không bị loại bỏ hoặc thay đổi.

### Tên file không nên thay đổi giữa các phần

Một download tiếp tục qua range request nên có metadata nhất quán. Nếu filename hoặc Content-Type thay đổi giữa các response do state hoặc query parameter, browser có thể hiển thị hành vi khó đoán. Dùng metadata server đã lưu và cùng policy cho full response, partial response và HEAD.

## 11. Framework và header builder

Không tự nối header:

~~~javascript
// Không an toàn: raw filename có thể phá cú pháp hoặc chứa CR/LF
response.setHeader(
  "Content-Disposition",
  "attachment; filename=\"" + uploadedFilename + "\""
);
~~~

Dùng API của framework hoặc thư viện chuyên biệt đã được cập nhật, có hỗ trợ quoting và RFC 8187:

~~~javascript
const safeName = buildSafeDownloadName(fileMetadata);
const disposition = contentDisposition(safeName, {
  type: "attachment",
  fallback: buildAsciiFallback(safeName)
});

response.setHeader("Content-Disposition", disposition);
~~~

Tên hàm là ví dụ minh họa cho một thư viện header builder; kiểm tra API, phiên bản và behavior thực tế của package được chọn. Đảm bảo thư viện xử lý filename Unicode, quote, backslash, control character và fallback. Dù dùng library, vẫn validate business policy và không truyền raw storage path.

### Kiểm tra header trước khi gửi

Header cần được đặt trước khi body stream bắt đầu. Với framework streaming, thiết lập status và toàn bộ headers trước khi pipe. Nếu lỗi xảy ra sau khi headers đã gửi, không cố thay disposition hoặc trả một response JSON mới trên cùng connection; đóng stream và log error code an toàn.

## 12. Kiểm thử browser và platform behavior

Browser có thể khác nhau về cách chọn filename, xử lý filename*, ký tự Unicode, ký tự reserved, extension và download prompt. Hệ điều hành cũng có quy tắc riêng về tên file. Kiểm thử trên các browser/OS mà sản phẩm hỗ trợ.

### Ma trận filename

| Input/display name | Kết quả mong đợi |
|---|---|
| ASCII bình thường | Fallback và tên gợi ý đúng |
| Unicode tiếng Việt | filename* UTF-8 hiển thị đúng ở browser hỗ trợ |
| Dấu quote/backslash | Header được serialize an toàn, không phá cú pháp |
| CR/LF/NUL | Bị từ chối trước khi tạo header |
| ../ hoặc ..\\ | Không ảnh hưởng storage path; reject/normalize display name theo policy |
| Tên rất dài | Bị giới hạn; extension an toàn vẫn được giữ |
| Tên chỉ có dấu chấm/khoảng trắng | Bị từ chối hoặc thay bằng tên server tạo |
| Bidi/control format | Xử lý theo policy, không tạo tên gây nhầm lẫn |
| Hai file cùng display name | File ID và authorization phân biệt; không ghi đè storage |

### Ma trận response

- attachment và inline theo MIME allowlist.
- Content-Type chính xác và `nosniff`.
- File clean, pending scan, quarantined và deleted.
- User được phép và user không được phép.
- Cache hit/miss qua proxy/CDN.
- Full GET, HEAD và Range/206.
- Response 4xx/5xx không lộ storage path hoặc signed URL.
- Download trên browser và OS được hỗ trợ.
- Unicode filename với filename và filename* fallback.
- File HTML/SVG không tin cậy không được render cùng origin nhạy cảm.

### Kiểm tra header injection

Dùng test fixture chứa CR, LF, NUL, quote, backslash, delimiter và chuỗi rất dài. Xác minh:

- Framework từ chối hoặc serializer encode đúng.
- Không có header mới bị chèn.
- Không có response splitting.
- Header cuối cùng chỉ có một Content-Disposition hợp lệ.
- Log không ghi raw filename có control character.

Không gửi test injection vào production. Dùng môi trường kiểm thử và file giả.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Không đặt Content-Disposition cho file upload | Browser có thể xử lý nội dung theo MIME/context không mong muốn | Dùng attachment mặc định cho nội dung không tin cậy |
| Dùng inline cho mọi file | HTML/SVG hoặc nội dung active có thể chạy trong browser | Inline chỉ theo MIME allowlist và isolation |
| Nối raw filename vào header | Có thể gây CR/LF injection hoặc header malformed | Validate và dùng header builder chuẩn |
| Dùng filename làm filesystem path | Path traversal và ghi/đọc sai vị trí | Storage key do server tạo |
| Chỉ kiểm tra extension | Extension có thể bị giả mạo | Phân tích nội dung, scan và server-side MIME mapping |
| Tin Content-Type upload | Client có thể khai báo sai MIME | Xác định type bằng pipeline server |
| Chỉ đặt filename, bỏ filename* | Tên Unicode có thể hiển thị sai | ASCII fallback + RFC 8187 UTF-8 parameter |
| Tự encode bằng encodeURIComponent | Có thể không đúng grammar extended parameter | Dùng thư viện RFC 8187 đã kiểm thử |
| Cho caller chọn disposition tự do | Có thể đổi attachment thành inline | Policy do server quyết định |
| Không kiểm tra quyền theo file ID | IDOR hoặc tải file tenant khác | Authorization theo actor/resource |
| Cache file cá nhân ở shared cache | Rò dữ liệu giữa người dùng | private/no-store và test CDN |
| Range handler bỏ qua authorization | Có thể đọc một phần file trái phép | Kiểm tra quyền trước mọi stream/range |
| Log full signed URL | Lộ signature và quyền tải tạm thời | Redact query; log route/file reference |
| Cho preview file không tin cậy cùng origin | Nội dung có thể truy cập cookie/API cùng origin | Attachment hoặc origin riêng và sandbox |

## 14. Checklist thiết kế và code review

- [ ] Mỗi download response có Content-Disposition theo policy rõ.
- [ ] Attachment là mặc định cho file không tin cậy; inline chỉ dùng khi có use case và MIME allowlist.
- [ ] filename là tên hiển thị đã validate, không phải path hoặc storage key.
- [ ] filename* dùng UTF-8 extended parameter theo RFC 8187; filename có ASCII fallback.
- [ ] Framework/header builder serialize quote, backslash, Unicode và parameter đúng chuẩn.
- [ ] CR, LF, NUL và control character bị từ chối trước khi tạo header.
- [ ] Path separator, dot segment, reserved name và filename quá dài được xử lý theo policy.
- [ ] Extension và Content-Type do server xác định từ file đã kiểm tra, không tin client.
- [ ] X-Content-Type-Options: nosniff được đặt khi phù hợp.
- [ ] HTML/SVG hoặc nội dung active không tin cậy không được render cùng origin nhạy cảm.
- [ ] Storage key do server tạo; download dùng file ID và authorization theo actor/tenant.
- [ ] File quarantined, pending scan, deleted hoặc expired không thể tải.
- [ ] Cache-Control phù hợp với độ nhạy cảm; CDN/proxy không cache chéo người dùng.
- [ ] Signed URL có scope, expiry và log redaction; không đưa token vào log.
- [ ] Range, HEAD và streaming giữ đúng header và kiểm tra quyền.
- [ ] Browser/OS test filename Unicode, fallback, attachment/inline và file type.
- [ ] Có test header injection, response splitting, MIME mismatch và authorization.

## Kết luận

Download response cần có `Content-Disposition` phù hợp với loại nội dung và mức độ tin cậy của file. Dùng attachment làm mặc định cho file không tin cậy; chỉ dùng inline theo allowlist và isolation. Tên file là metadata hiển thị do server kiểm soát, tách biệt khỏi storage path; serialize `filename` và `filename*` bằng thư viện hỗ trợ chuẩn, từ chối control character và không để client chọn tùy ý disposition. Kết hợp MIME validation, `nosniff`, authorization, cache policy và browser testing để tránh file bị render sai ngữ cảnh hoặc tải nhầm giữa người dùng.
