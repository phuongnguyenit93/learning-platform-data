# MIME sniffing và nosniff

## Mục tiêu

Trình duyệt không phải lúc nào cũng chỉ dựa vào phần mở rộng của file hoặc tên tài nguyên để quyết định cách xử lý response. Khi nhận nội dung HTTP, browser xem xét Content-Type và có thể áp dụng các quy tắc MIME sniffing theo loại request, nội dung byte nhận được và ngữ cảnh sử dụng. Cơ chế này được hình thành để tương thích với các website cũ vốn khai báo Content-Type không chính xác, nhưng sự khác biệt giữa kiểu nội dung server khai báo và kiểu browser suy đoán có thể tạo ra lỗ hổng.

Ví dụ, ứng dụng định phục vụ một file upload như văn bản thuần nhưng browser diễn giải nội dung thành HTML; hoặc một endpoint định trả dữ liệu text nhưng lại được dùng trong vị trí script. Nếu dữ liệu do người dùng kiểm soát bị browser xử lý như HTML, JavaScript hoặc một loại nội dung active khác, hậu quả có thể là XSS, đánh cắp dữ liệu trong origin, thực hiện hành động bằng phiên người dùng hoặc làm sai cách xử lý file.

Header X-Content-Type-Options: nosniff giúp yêu cầu browser không tự suy đoán MIME type trong một số ngữ cảnh quan trọng, đặc biệt là tải script và stylesheet. Tuy nhiên, nosniff không phải bộ lọc nội dung, không tự sửa Content-Type sai và không tắt mọi quy tắc sniffing cho mọi loại navigation hoặc tài nguyên. Cần kết hợp MIME type chính xác, phân loại file, kiểm tra nội dung, Content-Disposition, origin isolation, CSP và kiểm thử trên browser thực tế.

Sau bài học, người học có thể:

1. Giải thích MIME type, Content-Type và MIME sniffing trong quá trình browser xử lý response.
2. Nhận diện rủi ro khi MIME type server khai báo không khớp nội dung thực tế.
3. Hiểu phạm vi và giới hạn của X-Content-Type-Options: nosniff.
4. Chọn Content-Type phù hợp cho HTML, JavaScript, CSS, JSON, ảnh, PDF và file nhị phân.
5. Phục vụ file upload theo mức độ tin cậy, bao gồm attachment và origin riêng.
6. Xử lý SVG, XML, HTML và polyglot file theo policy riêng.
7. Kết hợp nosniff với CSP, Content-Disposition và kiểm soát storage.
8. Kiểm thử MIME mismatch, script/style blocking, download và hành vi browser theo từng context.

## 1. MIME type và cách browser diễn giải response

### 1.1. MIME type mô tả loại nội dung

MIME type, còn được gọi là media type, mô tả định dạng và cách diễn giải nội dung. Một media type thường gồm type và subtype, có thể kèm parameters.

Ví dụ:

~~~text
text/html; charset=utf-8
application/json
image/png
text/css
text/javascript
application/pdf
application/octet-stream
~~~

Trong HTTP response, Content-Type cho biết representation được gửi thuộc loại nội dung nào. Browser và các thành phần trung gian có thể dựa vào header này để chọn parser, renderer, decoder hoặc cách xử lý phù hợp.

Các thành phần quan trọng:

- Type: nhóm tổng quát như text, image, audio, video hoặc application.
- Subtype: định dạng cụ thể như html, css, json, png hoặc pdf.
- Parameters: thông tin bổ sung như charset.

Ví dụ, text/html; charset=utf-8 chỉ ra nội dung HTML được mã hóa bằng UTF-8. Với dữ liệu nhị phân như PNG, không tự thêm charset vì nó không phải văn bản theo charset đó.

### 1.2. Phần mở rộng file không phải MIME type

Tên file report.pdf, avatar.png hoặc page.html không tự chứng minh nội dung bên trong có định dạng tương ứng. Extension là một tín hiệu hữu ích cho giao diện hoặc quy trình upload, nhưng có thể do client đặt tùy ý.

Tương tự, Content-Type trong multipart upload thường do client gửi và không phải bằng chứng đáng tin cậy. Một request có thể khai báo image/png trong khi bytes thực tế không phải PNG.

Server cần xác định loại nội dung dựa trên mục đích, file signature và parser phù hợp. Với file phức tạp, chỉ kiểm tra magic bytes chưa đủ; cần decode hoặc parse bằng thư viện được duy trì, có giới hạn tài nguyên và policy xử lý tương ứng.

### 1.3. Browser dùng Content-Type trong ngữ cảnh cụ thể

Cùng một byte sequence có thể được xử lý khác nhau tùy nơi nó được sử dụng:

- Response được tải vào phần tử script.
- Response được tải làm stylesheet.
- URL được mở trực tiếp trong tab.
- Response được tải vào img, video hoặc audio.
- File được tải xuống qua liên kết.
- Nội dung được nhúng trong iframe hoặc object.
- Response được JavaScript đọc qua Fetch.

Browser có các quy tắc và chế độ kiểm tra khác nhau cho từng destination. Vì vậy, không thể kết luận một response an toàn chỉ vì nó được mở bằng img hoặc vì Content-Type có vẻ hợp lý. Phải xét cả destination, browser behavior và khả năng nội dung được mở trực tiếp.

## 2. MIME sniffing là gì?

### 2.1. Cơ chế suy đoán loại nội dung

MIME sniffing là quá trình browser phân tích một phần hoặc toàn bộ dữ liệu response cùng metadata để suy đoán loại nội dung khi cần. Browser có thể xem xét:

- Content-Type do server khai báo.
- Byte signature hoặc pattern đầu nội dung.
- Loại request và destination.
- Các quy tắc MIME sniffing được chuẩn hóa.
- Một số đặc điểm của response và context browser.

Cơ chế này giúp tương thích với server cũ khai báo sai hoặc thiếu MIME type. Nhưng nếu ứng dụng dự định một response chỉ là dữ liệu, trong khi browser diễn giải nó như nội dung active, ranh giới giữa dữ liệu và mã thực thi có thể bị phá vỡ.

### 2.2. MIME mismatch tạo ra rủi ro

Giả sử ứng dụng lưu một file do người dùng upload và dự định hiển thị nó như text/plain. Nếu response khai báo sai hoặc thiếu Content-Type, browser có thể áp dụng sniffing tùy context. Nếu nội dung được diễn giải thành HTML và được mở trong origin có cookie hoặc quyền ứng dụng, dữ liệu không tin cậy có thể trở thành nội dung thực thi.

Các tình huống nguy hiểm thường gồm:

- File upload được phục vụ cùng origin với ứng dụng có phiên đăng nhập.
- Endpoint trả nội dung do người dùng kiểm soát nhưng khai báo Content-Type chung chung hoặc sai.
- JSON hoặc text được đưa vào vị trí script do cấu hình sai.
- File HTML/SVG/XML được mở inline mà không có isolation.
- Proxy hoặc CDN thay đổi Content-Type so với ứng dụng.
- Response lỗi trả HTML nhưng endpoint được client mong đợi là JSON.

MIME mismatch không tự động đồng nghĩa XSS trong mọi trường hợp. Tác động phụ thuộc browser, destination, origin, nội dung và các lớp bảo vệ khác. Nhưng ứng dụng không nên dựa vào việc browser sẽ đoán đúng hoặc vô tình chặn nội dung.

### 2.3. Nội dung polyglot

Một polyglot file được tạo sao cho cùng một tập byte có thể được diễn giải theo nhiều định dạng hoặc parser context. Ví dụ, một file có cấu trúc giống ảnh nhưng cũng chứa dữ liệu có ý nghĩa với parser khác.

Không nên giả định magic bytes đầu file là đủ để xác minh toàn bộ nội dung. Với upload:

- Chọn format đầu ra do ứng dụng hỗ trợ.
- Decode bằng parser phù hợp.
- Re-encode sang representation mới khi có thể.
- Từ chối cấu trúc không hợp lệ hoặc không cần thiết.
- Phục vụ theo MIME type đã xác minh.
- Cô lập origin và hạn chế inline rendering đối với nội dung active.

Re-encode raster image có thể giảm dữ liệu nối thêm và cấu trúc không cần thiết, nhưng không thay thế cập nhật thư viện decoder, giới hạn tài nguyên hoặc kiểm thử.

## 3. X-Content-Type-Options: nosniff

### 3.1. Header có ý nghĩa gì?

Server có thể gửi:

~~~http
X-Content-Type-Options: nosniff
~~~

Header này yêu cầu browser tuân theo MIME type đã khai báo trong các ngữ cảnh mà nosniff được định nghĩa. Một ứng dụng phổ biến và quan trọng là script và stylesheet: nếu response không có MIME type phù hợp với destination, browser có thể chặn việc tải hoặc áp dụng tài nguyên thay vì cố đoán kiểu nội dung.

Ví dụ, một URL script trả Content-Type: text/plain không nên được browser coi là JavaScript chỉ vì byte nội dung trông giống script khi nosniff được áp dụng cho script request.

Tương tự, stylesheet cần media type CSS phù hợp. Nếu server trả CSS dưới text/plain hoặc một loại không hợp lệ cho stylesheet, browser có thể từ chối áp dụng stylesheet.

### 3.2. Phạm vi của nosniff có giới hạn

Không diễn giải nosniff như một lệnh tắt toàn bộ MIME sniffing trên mọi browser context. Hành vi được chuẩn hóa và hỗ trợ phổ biến nhất là chặn MIME mismatch cho script và stylesheet destinations. Các kiểu navigation, download, image hoặc document có quy tắc riêng và có thể vẫn chịu các thuật toán MIME handling khác.

Do đó:

- Vẫn phải trả Content-Type đúng.
- Vẫn phải xử lý file upload không tin cậy riêng.
- Vẫn cần Content-Disposition phù hợp.
- Vẫn cần origin isolation cho nội dung có thể active.
- Vẫn cần CSP và các kiểm soát browser khác.
- Vẫn phải kiểm thử browser và phiên bản được hỗ trợ.

nosniff là defense in depth, không phải sanitizer, antivirus, file validator hoặc cơ chế authorization.

### 3.3. Header phải được gửi trên response cần bảo vệ

Đặt nosniff ở các response phục vụ nội dung web, static assets, API và file download theo policy của ứng dụng. Xác minh header thực sự được gửi qua reverse proxy, CDN và object storage; cấu hình ở application nhưng bị gateway loại bỏ thì không tạo ra bảo vệ ở browser.

Có thể đặt header toàn cục ở web server hoặc middleware, nhưng cần kiểm tra response của các route đặc biệt, redirect, error page và file streaming. Không cho endpoint do người dùng kiểm soát tự quyết định bỏ header.

### 3.4. Ví dụ response

JavaScript:

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: public, max-age=31536000, immutable

export function start() {
  return true;
}
~~~

CSS:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
X-Content-Type-Options: nosniff

body { margin: 0; }
~~~

JSON API:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store

{"status":"ok"}
~~~

JSON serializer phải tạo response hợp lệ. nosniff không sửa JSON sai cú pháp và không thay thế output encoding khi dữ liệu được render trong HTML.

## 4. Chọn Content-Type chính xác theo nội dung

### 4.1. HTML

Chỉ trả Content-Type: text/html cho document HTML mà ứng dụng chủ động tạo và có policy render phù hợp. Nội dung HTML phải được tạo từ template hoặc sanitizer phù hợp với context; không phục vụ raw user input như HTML chỉ vì extension là .html.

Ví dụ:

~~~http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
~~~

nosniff không làm HTML an toàn. Nếu HTML chứa user content, cần HTML sanitization theo allowlist và output encoding đúng context. Nếu là file HTML upload, mặc định tải xuống hoặc phục vụ từ origin riêng với cookie và quyền tối thiểu; không đặt trong origin ứng dụng có session đặc quyền.

### 4.2. JavaScript

Dùng media type JavaScript được browser hỗ trợ và phù hợp với chuẩn hiện hành, thường là text/javascript. Tránh trả JavaScript dưới text/plain, text/html hoặc application/octet-stream rồi trông chờ browser sniff ra đúng.

Đối với script resource:

- Dùng URL asset cố định hoặc build artifact do ứng dụng kiểm soát.
- Không dùng endpoint phản chiếu input làm script.
- Trả Content-Type JavaScript chính xác.
- Gửi X-Content-Type-Options: nosniff.
- Kết hợp CSP script-src và integrity controls phù hợp.
- Không đưa dữ liệu JSON hoặc user input vào script source bằng nối chuỗi.

Nếu script tải từ CDN, xác minh CDN giữ đúng Content-Type và header bảo mật.

### 4.3. CSS

Stylesheet nên được phục vụ với Content-Type: text/css. Với nosniff, browser có thể chặn stylesheet có MIME type không phù hợp.

Không trả user content như CSS trực tiếp. CSS có thể chứa URL tài nguyên và các tính năng ảnh hưởng hiển thị hoặc request mạng. Nếu sản phẩm cho phép người dùng tùy chỉnh theme, dùng schema hoặc CSS sanitizer chuyên dụng với policy rõ; không cho raw stylesheet tùy ý chạy trên origin đặc quyền.

### 4.4. JSON

JSON API nên trả Content-Type: application/json; charset=utf-8 nếu framework và contract dùng charset parameter. Không trả JSON dưới text/html. Không dùng JSONP hoặc callback script nếu sản phẩm không có nhu cầu và threat model rõ.

Dùng JSON serializer thay vì nối chuỗi. Khi dữ liệu JSON được đưa vào HTML, script hoặc attribute, phải encode theo context đích; application/json chỉ mô tả response representation, không biến chuỗi JSON thành HTML an toàn.

Đối với JSON endpoint có dữ liệu nhạy cảm, đặt cache policy phù hợp và authentication/authorization. nosniff giúp browser xử lý đúng media type trong các context được hỗ trợ, nhưng không bảo vệ khỏi rò rỉ qua CORS hoặc cache.

### 4.5. Ảnh raster

Với PNG, JPEG, WebP hoặc GIF đã xác minh, Content-Type phải phản ánh đúng format thực tế, ví dụ image/png hoặc image/jpeg. Không lấy MIME type do client upload gửi lại.

Image được phục vụ inline nên là representation đã được xác minh và xử lý theo upload policy. Với ảnh không tin cậy, giới hạn kích thước/pixel, decode/re-encode, loại bỏ metadata không cần và lưu ở storage không thực thi.

Không coi mọi image/* là an toàn như nhau. SVG là vector document dựa trên XML và cần policy riêng.

### 4.6. SVG

SVG thường được phục vụ với image/svg+xml, nhưng SVG có cấu trúc document và khả năng phức tạp hơn raster image. Cách browser xử lý có thể khác khi SVG được dùng trong img, mở trực tiếp, nhúng trong iframe hoặc object.

Nếu không cần SVG upload, từ chối hoặc rasterize. Nếu cần:

- Dùng SVG-aware sanitizer được duy trì.
- Allowlist element, attribute và reference cần thiết.
- Loại bỏ script, event handler, foreignObject và nội dung active không cần.
- Kiểm soát external resource và CSS.
- Không nhúng raw SVG inline vào trang đặc quyền.
- Cân nhắc origin riêng và Content-Disposition attachment khi không cần inline.
- Kiểm thử cả image context và top-level navigation.

nosniff không loại bỏ script hoặc event handler trong SVG.

### 4.7. XML

XML nên có media type theo contract, thường là application/xml hoặc text/xml tùy mục đích và tương thích. MIME type đúng không giải quyết các rủi ro parser XML như external entity, entity expansion hoặc resource exhaustion.

Nếu ứng dụng parse XML, cấu hình parser an toàn: tắt external entity và DTD nếu không cần, giới hạn kích thước/độ sâu và thời gian. Nếu chỉ phục vụ file XML cho tải xuống, cân nhắc attachment và origin phù hợp.

### 4.8. PDF và tài liệu

PDF thường dùng application/pdf. Browser có thể mở bằng viewer tích hợp khi response được phục vụ inline. Với tài liệu do người dùng upload, quyết định rõ có cho preview hay chỉ tải xuống.

- Kiểm tra file theo parser hoặc scanner phù hợp.
- Giới hạn dung lượng và thời gian xử lý.
- Không tin extension hoặc MIME type client.
- Dùng Content-Disposition: attachment nếu không cần preview.
- Nếu preview, dùng viewer được quản lý và cân nhắc origin riêng.
- Không để PDF viewer có quyền truy cập cookie hoặc API đặc quyền ngoài nhu cầu.

Đối với Office document hoặc định dạng phức tạp, ưu tiên tải xuống hoặc chuyển đổi qua worker cách ly nếu sản phẩm cần preview.

### 4.9. File nhị phân không xác định

Nếu không xác định được loại file hoặc sản phẩm không cần browser render, dùng application/octet-stream và Content-Disposition: attachment. Không khai báo text/html hoặc một media type active chỉ để ép browser hiển thị.

Tuy vậy, application/octet-stream không tự bảo đảm file không thể gây hại khi người dùng tải xuống và mở bằng ứng dụng khác. Vẫn cần upload validation, malware scanning khi phù hợp, storage isolation, tên file an toàn và cảnh báo theo loại file.

## 5. Content-Disposition: inline và attachment

### 5.1. Inline

Content-Disposition: inline gợi ý browser hiển thị nội dung trong browser nếu hỗ trợ loại đó. Chỉ dùng inline khi ứng dụng đã xác minh loại nội dung và chấp nhận cách browser xử lý nó.

Ví dụ với ảnh raster đã re-encode:

~~~http
Content-Type: image/png
Content-Disposition: inline
X-Content-Type-Options: nosniff
~~~

Inline không có nghĩa nội dung an toàn. SVG, HTML, PDF hoặc định dạng có parser phức tạp cần đánh giá riêng.

### 5.2. Attachment

Content-Disposition: attachment gợi ý browser tải nội dung xuống thay vì hiển thị inline:

~~~http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
~~~

Tên file trong header phải được tạo an toàn. Nếu cần hỗ trợ Unicode, dùng cơ chế filename* theo HTTP standards và thư viện serializer header phù hợp. Không nối raw filename từ client vào header vì có thể tạo header injection hoặc tên file gây nhầm lẫn.

Attachment giảm nguy cơ browser render trực tiếp trong trang hiện tại, nhưng không bảo vệ người dùng khi họ mở file bằng ứng dụng khác. Cần cân nhắc loại file, scanner, cảnh báo và policy tải xuống.

### 5.3. Không dùng Content-Disposition thay MIME validation

Một file khai Content-Disposition: attachment vẫn có thể được tải xuống với nội dung độc hại. Ngược lại, file inline vẫn cần Content-Type chính xác và các lớp bảo vệ tương ứng.

Content-Type mô tả representation; Content-Disposition gợi ý cách trình bày hoặc tải xuống. Hai header có vai trò bổ sung, không thay thế nhau.

## 6. Bảo vệ file upload và static content

### 6.1. Xác minh nội dung ở server

Một pipeline upload an toàn thường gồm:

1. Xác thực người dùng và quyền upload vào resource/tenant.
2. Giới hạn request size và file size tại ingress.
3. Tạo object key do server sinh.
4. Kiểm tra extension như tín hiệu phụ, không coi là bằng chứng.
5. Kiểm tra file signature.
6. Parse hoặc decode bằng thư viện phù hợp trong worker có giới hạn.
7. Kiểm tra kích thước, số pixel/frame, cấu trúc và giới hạn tài nguyên.
8. Re-encode các định dạng có thể chuẩn hóa.
9. Quét malware hoặc chuyển quarantine theo threat model.
10. Gắn MIME type do server xác định.
11. Chỉ publish khi asset đạt policy.

Không đưa file upload trực tiếp vào webroot có khả năng thực thi hoặc cùng origin đặc quyền nếu không cần.

### 6.2. Storage riêng và origin riêng

Lưu nội dung người dùng trong object storage hoặc vùng không thực thi. Với HTML, SVG hoặc file có thể được browser diễn giải như document, cân nhắc phục vụ từ origin riêng không chia sẻ cookie xác thực với ứng dụng chính.

Cần xem xét:

- Cookie Domain không mở rộng sang origin chứa upload.
- CORS chỉ bật khi có nhu cầu và allowlist rõ.
- CSP của origin file được cấu hình phù hợp.
- Private asset yêu cầu authorization hoặc signed URL ngắn hạn.
- Public asset có cache policy và lifecycle rõ.
- File bị thu hồi không tiếp tục truy cập qua URL cũ.
- CDN không ghi đè Content-Type hoặc security headers.

Subdomain riêng không tự động cô lập nếu cookie Domain được đặt quá rộng hoặc có trust relationship khác. Đánh giá cả cookie, CORS, storage và quyền mạng.

### 6.3. Không dùng MIME type client làm metadata cuối cùng

Multipart Content-Type hoặc file extension từ client có thể được lưu như metadata tham khảo, nhưng response Content-Type phải do server quyết định dựa trên kết quả xác minh và output pipeline.

Nếu file được chuyển đổi sang WebP, response phải dùng image/webp. Nếu parser không xác định được format, không đoán theo extension; từ chối hoặc xử lý như file tải xuống không xác định theo policy.

### 6.4. Không phục vụ user HTML cùng origin đặc quyền

Nếu người dùng có thể upload HTML, browser có thể chạy script khi file được mở trong origin phù hợp. X-Content-Type-Options: nosniff không phải giải pháp đầy đủ cho top-level HTML navigation.

Các lựa chọn:

- Không cho upload HTML nếu không có nhu cầu.
- Chuyển sang text/plain hoặc application/octet-stream và attachment nếu mục tiêu là tải xuống văn bản/file.
- Phục vụ preview trên origin riêng không có cookie phiên của ứng dụng.
- Dùng sandboxed viewer hoặc chuyển đổi sang định dạng an toàn theo policy.
- Không chèn nội dung raw vào trang chính.

Không trả file HTML do người dùng gửi dưới text/html trong origin ứng dụng có quyền truy cập dữ liệu người dùng.

## 7. Kết hợp nosniff với CSP và các header khác

### 7.1. CSP

Content Security Policy giới hạn nguồn script, style, frame, object và các tài nguyên khác mà document được phép tải hoặc thực thi. CSP có thể giảm tác động của nội dung không tin cậy, nhưng không thay MIME type chính xác hoặc nosniff.

Ví dụ policy nền:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
~~~

Policy thực tế phải phù hợp với tài nguyên ứng dụng. Nếu trang cần iframe hoặc script từ CDN, allowlist chính xác các origin cần thiết. Không dùng unsafe-inline hoặc unsafe-eval chỉ để sửa lỗi tạm thời mà chưa đánh giá.

### 7.2. Content-Security-Policy sandbox

CSP sandbox có thể áp dụng hạn chế giống sandbox cho document. Nó hữu ích cho một số trang preview hoặc nội dung không tin cậy, nhưng cần cấu hình theo use case và browser support. Không giả định nó thay thế origin riêng hoặc mọi biện pháp upload validation.

### 7.3. X-Frame-Options và frame-ancestors

X-Frame-Options hoặc CSP frame-ancestors kiểm soát website khác có được nhúng trang hiện tại hay không. Chúng không quyết định browser có sniff MIME type cho script hoặc file download. Đây là lớp bảo vệ riêng để giảm clickjacking.

### 7.4. Referrer-Policy và Permissions Policy

Referrer-Policy giới hạn thông tin URL được gửi trong Referer. Permissions-Policy giới hạn một số capability của document và iframe. Chúng có thể cần cho trang preview hoặc nội dung nhúng, nhưng không thay Content-Type, nosniff hoặc file validation.

### 7.5. Header tổng hợp theo loại response

| Response | Content-Type | Header bổ sung thường cần |
|---|---|---|
| HTML do ứng dụng tạo | text/html; charset=utf-8 | nosniff, CSP |
| JavaScript | text/javascript; charset=utf-8 | nosniff, CSP ở document gọi |
| CSS | text/css; charset=utf-8 | nosniff |
| JSON API | application/json; charset=utf-8 | nosniff, cache policy phù hợp |
| Raster image đã xác minh | image/png, image/jpeg, image/webp | nosniff, cache policy |
| SVG không tin cậy | image/svg+xml nếu thật sự phục vụ | origin isolation, CSP/attachment theo use case |
| PDF preview | application/pdf | attachment hoặc viewer riêng theo policy |
| File không xác định | application/octet-stream | attachment, tên file an toàn, nosniff |

Các header bổ sung trong bảng là gợi ý theo use case, không phải một cấu hình duy nhất cho mọi route. Xác minh browser behavior và framework thực tế.

## 8. API response và MIME confusion

### 8.1. JSON API phải trả JSON

Endpoint API trả JSON cần Content-Type: application/json. Không để error middleware trả HTML page cho API route mà client hoặc proxy vẫn xử lý như JSON.

Nếu lỗi xảy ra trước khi ứng dụng tạo response, reverse proxy có thể trả HTML mặc định. Client cần xử lý media type thực tế và server cần cấu hình error response nhất quán.

Không đặt dữ liệu JSON trong text/html chỉ để browser hiển thị dễ hơn. Nếu cần debug, dùng công cụ API hoặc viewer phù hợp.

### 8.2. Không dùng MIME type để thay authorization

Content-Type chỉ mô tả loại representation. Nó không chứng minh caller có quyền đọc dữ liệu. Một response application/json vẫn có thể rò rỉ dữ liệu nếu authorization sai. Một response image/png vẫn có thể là asset riêng tư.

Kiểm tra authorization theo user, tenant, resource và action trước khi phục vụ. Cache private response phải được cấu hình phù hợp.

### 8.3. JSON hijacking và cách hiểu hiện đại

Một số vấn đề lịch sử liên quan tới việc browser xử lý response JSON như script đã dẫn đến các biện pháp như prefix hoặc endpoint design đặc thù. Không sao chép các workaround cũ mà không hiểu browser hiện tại và API contract.

Dùng Content-Type application/json, nosniff, authentication/authorization, CORS policy đúng và JSON serializer. Không trả JSONP hoặc JavaScript wrapper cho dữ liệu nhạy cảm nếu không có lý do rõ ràng.

### 8.4. Không trả dữ liệu nhạy cảm trong error page HTML

API có thể bị reverse proxy hoặc framework thay response bằng error document. Đảm bảo error page không chứa request body, header, cookie, token hoặc stack trace. Nếu client yêu cầu JSON, error handler nên trả schema lỗi JSON với Content-Type chính xác khi request đã đến lớp đó.

## 9. Cache, CDN và reverse proxy

### 9.1. Header ở origin có thể bị thay đổi

Ứng dụng có thể gửi Content-Type và nosniff đúng nhưng CDN hoặc reverse proxy có thể:

- Ghi đè Content-Type theo extension.
- Loại bỏ X-Content-Type-Options.
- Dùng metadata object storage không cập nhật.
- Trả cached response cũ sau khi file được chuyển đổi.
- Phục vụ cùng object qua nhiều route có policy khác nhau.

Kiểm thử response ở public edge, không chỉ kiểm tra response từ localhost hoặc application server.

### 9.2. Cache key và representation

Nếu cùng URL trả các representation khác nhau theo Accept hoặc content negotiation, cần Vary phù hợp và cache key đúng. Không để cache dùng một Content-Type cho body của representation khác.

Khi thay file hoặc thay MIME metadata, invalidate cache và version URL theo policy. Không để CDN tiếp tục phục vụ byte mới với header cũ hoặc ngược lại.

### 9.3. Cache dữ liệu riêng tư

Với file cá nhân, token hoặc response theo session, đặt Cache-Control phù hợp. Vary không thay authorization và không đảm bảo shared cache không lưu dữ liệu. Có thể cần private hoặc no-store tùy dữ liệu và kiến trúc.

Signed URL phải giới hạn object, method, thời gian và quyền. Không để URL download có quyền rộng hoặc thời hạn dài ngoài nhu cầu.

## 10. Kiểm thử browser và response thực tế

### 10.1. Kiểm thử Content-Type

Với từng endpoint, xác nhận:

- Status code và response body.
- Content-Type đúng format thực tế.
- Charset đúng với nội dung văn bản.
- X-Content-Type-Options: nosniff hiện diện.
- Content-Disposition đúng inline/attachment.
- CSP và các header bổ sung phù hợp.
- Header không bị proxy/CDN ghi đè.
- Không có duplicate hoặc conflicting Content-Type.

Đọc response headers từ môi trường production-like qua đúng public route.

### 10.2. Kiểm thử script và stylesheet mismatch

Tạo test resource trong môi trường kiểm thử:

- Script URL trả text/plain.
- Script URL trả text/html.
- Stylesheet trả text/plain.
- Stylesheet trả text/css.
- Response không có Content-Type.
- Response có Content-Type không khớp nội dung.
- nosniff bật và tắt trong test riêng.

Xác nhận browser chặn resource có MIME type không phù hợp khi nosniff áp dụng. Không chỉ kiểm tra server trả header; cần quan sát console/network và hành vi trang.

### 10.3. Kiểm thử upload và navigation

- File ảnh đúng format và file giả extension.
- SVG được mở trong img, top-level navigation và iframe.
- HTML upload được tải xuống hoặc phục vụ trên origin riêng.
- PDF inline và attachment theo policy.
- File polyglot hoặc file signature mâu thuẫn.
- Content-Type client giả mạo.
- Redirect tới file hoặc origin khác.
- File download có filename chứa CR/LF hoặc ký tự đặc biệt.
- Cache/CDN sau khi MIME metadata thay đổi.

Không sử dụng file độc hại thực trong môi trường production. Dùng fixture an toàn mô phỏng MIME mismatch và payload không thực thi.

### 10.4. Ma trận kiểm thử

| Loại tài nguyên | Content-Type | nosniff | Kết quả cần xác nhận |
|---|---|---|---|
| JavaScript hợp lệ | text/javascript | Có | Browser tải script theo MIME policy |
| JavaScript trả text/plain | text/plain | Có | Browser chặn script do MIME mismatch |
| CSS hợp lệ | text/css | Có | Browser áp dụng stylesheet |
| CSS trả text/html | text/html | Có | Browser chặn stylesheet |
| JSON API | application/json | Có | Client parse JSON; browser không được dựa vào sniffing để đổi context |
| PNG đã xác minh | image/png | Có | Browser hiển thị ảnh đúng context |
| SVG upload | image/svg+xml | Có | Kiểm tra policy SVG riêng; nosniff không sanitize SVG |
| HTML upload | text/html | Có | Không phục vụ trong origin đặc quyền; dùng attachment hoặc origin cô lập |
| Unknown binary | application/octet-stream | Có | Download theo policy, không ép inline |
| Response qua CDN | Đúng như origin | Có | Header được giữ nguyên và cache không dùng metadata cũ |

### 10.5. Tiêu chí chấp nhận

Có thể phát hành khi:

- Mỗi endpoint và asset type có Content-Type được xác định rõ.
- MIME type response dựa trên nội dung đã xác minh hoặc representation do server tạo.
- X-Content-Type-Options: nosniff được gửi cho các response cần bảo vệ.
- Script và stylesheet dùng media type phù hợp và được browser kiểm thử.
- File không tin cậy không được phục vụ như HTML trong origin đặc quyền.
- Content-Disposition được chọn theo nhu cầu inline/download và filename được tạo an toàn.
- SVG/XML/HTML/PDF có policy riêng.
- Upload validation, parser limits và storage isolation được áp dụng.
- CSP và origin isolation bổ sung cho nosniff.
- Reverse proxy/CDN không ghi đè hoặc loại bỏ security headers.
- Có browser integration test cho MIME mismatch và từng destination quan trọng.

## 11. Sai lầm thường gặp

- **Chỉ dựa vào phần mở rộng file:** extension không chứng minh nội dung.
- **Tin Content-Type từ client upload:** client có thể khai báo MIME type giả.
- **Dùng application/octet-stream cho mọi response:** không phải cách thay thế việc xác định MIME type chính xác.
- **Nghĩ nosniff tắt mọi sniffing:** phạm vi của header phụ thuộc destination và browser behavior.
- **Nghĩ nosniff tự sửa Content-Type:** header chỉ hạn chế một số cách browser xử lý MIME mismatch.
- **Coi nosniff là sanitizer:** nó không loại script, event handler hoặc nội dung active.
- **Phục vụ HTML upload cùng origin ứng dụng:** có thể tạo XSS hoặc nội dung active trong security context đặc quyền.
- **Coi SVG như PNG:** SVG có document structure và khả năng riêng.
- **Dùng attachment như antivirus:** file tải xuống vẫn có thể nguy hiểm khi mở.
- **Không đặt charset cho text:** có thể gây diễn giải ký tự không nhất quán.
- **Trả JSON dưới text/html:** gây MIME confusion và làm sai client behavior.
- **Không kiểm tra error response:** proxy có thể trả HTML cho API endpoint.
- **Chỉ test header tại application:** CDN hoặc proxy có thể thay đổi response.
- **Cho phép inline mọi file:** browser có thể dùng renderer hoặc parser phức tạp.
- **Dùng CSP thay Content-Type:** CSP và MIME policy giải quyết các vấn đề khác nhau.
- **Bỏ qua cache invalidation:** body và MIME metadata có thể lệch nhau.
- **Không test browser thật:** unit test không chứng minh browser enforcement.

## 12. Checklist review

Trước khi phục vụ response hoặc file upload cho browser, hãy xác nhận:

- [ ] Content-Type phản ánh chính xác representation thực tế.
- [ ] Không dùng extension hoặc MIME type do client gửi làm nguồn quyết định duy nhất.
- [ ] File upload được kiểm tra signature và parse/decode bằng thư viện phù hợp.
- [ ] File có cấu trúc phức tạp được giới hạn tài nguyên và xử lý trong worker phù hợp.
- [ ] X-Content-Type-Options: nosniff được gửi trên response cần bảo vệ.
- [ ] Hiểu rằng nosniff không phải bộ lọc file và không tắt mọi MIME sniffing.
- [ ] JavaScript dùng media type JavaScript phù hợp.
- [ ] CSS dùng text/css.
- [ ] JSON API dùng application/json và JSON serializer.
- [ ] HTML chỉ được phục vụ inline khi nội dung đã được tạo/sanitize theo policy.
- [ ] SVG có policy riêng; không coi là raster image.
- [ ] XML parser được cấu hình an toàn nếu ứng dụng parse XML.
- [ ] PDF và định dạng phức tạp có policy preview/download.
- [ ] File không xác định dùng application/octet-stream và attachment theo policy.
- [ ] Content-Disposition filename được tạo an toàn, không nối raw client value.
- [ ] Nội dung người dùng không tin cậy được lưu ngoài webroot thực thi.
- [ ] HTML/SVG upload được cô lập origin hoặc tải xuống thay vì mở trong origin đặc quyền.
- [ ] CSP, cookie scope và CORS được đánh giá theo origin chứa file.
- [ ] CDN, reverse proxy và object storage giữ nguyên Content-Type cùng security headers.
- [ ] Cache policy và invalidation phù hợp với asset version và quyền truy cập.
- [ ] Có browser integration test cho script/style MIME mismatch, upload, navigation và download.

MIME sniffing là cơ chế tương thích của browser nhưng có thể làm dữ liệu được diễn giải khác với ý định của server. Hãy khai báo Content-Type chính xác theo representation, gửi X-Content-Type-Options: nosniff để chặn các trường hợp MIME mismatch quan trọng như script và stylesheet, và không xem header này là biện pháp thay thế validation hoặc isolation. Với file người dùng, xác minh nội dung, giới hạn parser, chọn inline hay attachment theo policy, dùng origin riêng cho nội dung active và kiểm thử qua browser cùng CDN thực tế.
