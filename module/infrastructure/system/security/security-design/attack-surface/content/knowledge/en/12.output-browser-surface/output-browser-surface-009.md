# Content-Type handling: kiểm soát cách trình duyệt diễn giải nội dung

Khi một ứng dụng trả dữ liệu cho trình duyệt, response thường chứa header `Content-Type` để khai báo loại nội dung, chẳng hạn HTML, JSON, CSS, JavaScript, ảnh hoặc tệp tải xuống. Trình duyệt dùng loại nội dung này cùng với ngữ cảnh request, các header khác và quy tắc của nền tảng để quyết định cách xử lý byte nhận được. Nếu máy chủ khai báo sai loại nội dung, bỏ qua charset, cho phép trình duyệt tự suy đoán hoặc phục vụ tệp do người dùng tải lên dưới cùng origin với ứng dụng, dữ liệu có thể bị diễn giải theo cách ngoài dự kiến.

**Content-Type handling** là việc lựa chọn, phát ra và kiểm tra media type cùng các metadata liên quan cho request/response. Trong browser attack surface, trọng tâm là bảo đảm trình duyệt hiểu nội dung theo đúng mục đích: văn bản phải được hiển thị như văn bản, JSON phải được xử lý như dữ liệu, script/style phải có loại và nguồn hợp lệ, còn tệp không tin cậy cần được phân phối với ranh giới phù hợp. Một header đúng không tự làm sạch nội dung; nó giúp trình duyệt và các lớp trung gian áp dụng đúng cách xử lý.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần kiểm kê các response HTML, JSON, JavaScript, CSS, SVG, tệp tải lên, tệp xuất và nội dung được phân phối qua CDN. Với mỗi đường trả nội dung, xác định nguồn dữ liệu, media type thực tế, header có hiệu lực, cách trình duyệt xử lý và origin phục vụ. Mục tiêu là giảm MIME confusion, content sniffing ngoài dự kiến và việc thực thi nội dung không tin cậy trong ngữ cảnh có quyền.

## 1. Content-Type và media type là gì?

HTTP header `Content-Type` mô tả loại nội dung của message body. Giá trị thường gồm media type và có thể kèm tham số như `charset` hoặc `boundary`.

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff

<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Trang tài khoản</title>
  <body>Xin chào</body>
</html>
```

Một số media type phổ biến:

| Media type | Mục đích thường gặp | Cách trình duyệt/ứng dụng xử lý |
|---|---|---|
| `text/html` | Tài liệu HTML | Phân tích markup và có thể tải/thực thi tài nguyên theo chính sách |
| `text/plain` | Văn bản thuần | Hiển thị nội dung như văn bản theo cách xử lý của trình duyệt |
| `application/json` | Dữ liệu JSON | Client/API parser đọc dữ liệu; không nên phục vụ như HTML |
| `application/javascript` | JavaScript | Có thể được nạp và thực thi trong ngữ cảnh script được phép |
| `text/css` | Stylesheet | Trình duyệt phân tích quy tắc CSS |
| `image/png`, `image/jpeg`, `image/webp` | Ảnh raster | Trình duyệt giải mã và hiển thị ảnh |
| `image/svg+xml` | Ảnh vector SVG | SVG có khả năng chứa cấu trúc và tính năng chủ động; cần kiểm soát nguồn và cách nhúng |
| `application/pdf` | Tài liệu PDF | Trình duyệt hoặc trình xem PDF có thể hiển thị nội dung |
| `application/octet-stream` | Dữ liệu nhị phân không xác định cụ thể | Thường dùng cho tải xuống, kết hợp `Content-Disposition` phù hợp |

Media type phải được chọn theo nội dung thực tế và mục đích phân phối. Không khai báo `text/html` cho JSON chỉ vì client muốn đọc response trong trình duyệt; cũng không khai báo `application/json` cho nội dung HTML để hy vọng trình duyệt không phân tích markup. Hãy dùng serializer và header phù hợp với hợp đồng API.

### 1.1. Content-Type của request và response

`Content-Type` có thể xuất hiện trong request hoặc response nhưng ý nghĩa gắn với body của message tương ứng:

- **Request Content-Type:** cho server biết định dạng body client gửi, ví dụ `application/json` hoặc `multipart/form-data; boundary=...`.
- **Response Content-Type:** cho client/trình duyệt biết định dạng body server trả, ví dụ `text/html; charset=utf-8` hoặc `application/json`.

Hai phía cần được kiểm tra độc lập. Một API có thể nhận JSON nhưng trả HTML, hoặc nhận form và trả JSON. Không suy ra response type từ request type. Header do client gửi cũng không chứng minh body thực sự có định dạng đó; server vẫn phải parse và xác minh.

## 2. Vì sao khai báo sai media type tạo rủi ro?

Trình duyệt không chỉ lưu byte nhận được. Nó phân tích nội dung theo một loại tài liệu hoặc loại tài nguyên. Nếu server khai báo sai, trình duyệt hoặc thành phần trung gian có thể hiểu dữ liệu theo cách khác với ý định của ứng dụng.

Các tình huống thường gặp:

- API trả JSON nhưng khai báo `text/html`; response có thể bị xử lý như tài liệu HTML trong một số luồng điều hướng hoặc nhúng.
- Nội dung người dùng tải lên được phục vụ dưới `text/html` hoặc `image/svg+xml` trên origin chính, khiến trình duyệt xử lý nội dung chủ động trong ngữ cảnh của ứng dụng.
- JavaScript hoặc CSS được phục vụ với media type không phù hợp, gây lỗi tương thích hoặc tạo cơ hội cho cách xử lý MIME ngoài dự kiến.
- Tệp có phần mở rộng `.txt` nhưng nội dung thực là HTML; nếu server dựa vào phần mở rộng hoặc sniffing thay vì policy rõ ràng, hành vi có thể không như mong muốn.
- Trang lỗi hoặc response proxy phản chiếu nội dung nhưng thiếu `Content-Type` hoặc charset nhất quán.
- CDN cache response với header sai hoặc dùng metadata cũ sau khi nội dung đã thay đổi.

MIME confusion có thể kết hợp với reflected/stored XSS, upload không an toàn, cache poisoning hoặc ranh giới tin cậy giữa các ứng dụng. Cần đánh giá nội dung thực tế, cách truy cập và quyền của origin; chỉ nhìn tên file hoặc header riêng lẻ là chưa đủ.

## 3. Content sniffing và MIME confusion

Content sniffing là quá trình trình duyệt hoặc phần mềm trung gian suy đoán loại nội dung dựa trên byte, thay vì chỉ dựa vào `Content-Type`. Việc sniffing có thể hỗ trợ tương thích với server cũ khai báo thiếu hoặc sai loại nội dung. Tuy nhiên, nếu ứng dụng dựa vào sniffing để phân phối nội dung không tin cậy, cùng một byte có thể bị diễn giải khác theo ngữ cảnh hoặc trình duyệt.

Ví dụ, một tệp người dùng tải lên được lưu với tên `notes.txt` nhưng body chứa markup HTML. Phần mở rộng không chứng minh nội dung là văn bản thuần. Nếu response được trả với loại không phù hợp hoặc thiếu header, cách trình duyệt xử lý có thể phụ thuộc vào ngữ cảnh và chính sách sniffing.

### 3.1. X-Content-Type-Options: nosniff

Header:

```http
X-Content-Type-Options: nosniff
```

`nosniff` yêu cầu trình duyệt không tự suy đoán MIME trong các trường hợp được chuẩn và trình duyệt hỗ trợ quy định, đặc biệt là kiểm tra loại tài nguyên khi nạp script và stylesheet. Nếu media type không phù hợp, trình duyệt có thể chặn tài nguyên thay vì thử diễn giải theo loại khác.

Đây là lớp bảo vệ hữu ích, nhưng không nên mô tả `nosniff` như một bộ lọc chặn mọi cách trình duyệt sniff mọi loại response trong mọi ngữ cảnh. Hành vi cụ thể phụ thuộc loại request, destination, chuẩn và triển khai trình duyệt. Vì vậy:

- Khai báo `Content-Type` chính xác cho mọi response có body.
- Bật `X-Content-Type-Options: nosniff` trên các response web phù hợp.
- Không dựa vào `nosniff` để biến nội dung HTML/SVG không tin cậy thành dữ liệu an toàn.
- Kiểm thử hành vi trên các trình duyệt được hỗ trợ và các đường điều hướng, nhúng, tải script/style thực tế.

### 3.2. Không dựa vào phần mở rộng file

Phần mở rộng chỉ là metadata do tên file cung cấp. Nó có thể bị người dùng thay đổi, không khớp với nội dung hoặc bị mất khi dữ liệu đi qua storage/CDN. Không xác định media type chỉ bằng `.jpg`, `.png`, `.txt`, `.html` hoặc `.json`.

Đối với upload, cần kết hợp:

- Allowlist loại tệp mà chức năng thực sự cần.
- Kiểm tra chữ ký định dạng/magic bytes và parse bằng thư viện phù hợp khi có thể.
- Giới hạn kích thước, số lượng và cấu trúc.
- Đổi tên bằng định danh do server tạo, không dùng tên/path do caller kiểm soát làm đường dẫn lưu trực tiếp.
- Lưu tệp không tin cậy trong vùng riêng và phân phối qua domain/origin tách biệt khi phù hợp.
- Đặt response `Content-Type` theo loại đã xác minh và `Content-Disposition` theo mục đích hiển thị hoặc tải xuống.

Magic bytes cũng không phải bằng chứng tuyệt đối: định dạng có thể chứa nhiều cấu trúc, polyglot hoặc phần dữ liệu mở rộng. Với loại tệp phức tạp, dùng parser chuyên dụng, cập nhật và sandbox hóa xử lý.

## 4. Charset và cách giải mã văn bản

Charset xác định cách byte được chuyển thành ký tự. Nếu server và trình duyệt hiểu charset khác nhau, nội dung có thể hiển thị sai hoặc được parser diễn giải khác dự kiến. Ứng dụng web hiện đại nên dùng UTF-8 nhất quán cho HTML, JSON và văn bản trao đổi.

Ví dụ:

```http
Content-Type: text/html; charset=utf-8
```

Với HTML, có thể khai báo thêm trong tài liệu:

```html
<meta charset="utf-8">
```

HTTP header là metadata của response; khai báo trong HTML giúp tài liệu tự mô tả khi được lưu hoặc xử lý trong một số bối cảnh. Hai khai báo nên thống nhất. Đặt khai báo charset sớm trong phần đầu tài liệu và tránh tạo response chứa byte không hợp lệ.

Đối với JSON trao đổi qua mạng, UTF-8 là cách mã hóa cần ưu tiên theo chuẩn hiện hành. Không thêm charset tùy tiện nếu hợp đồng và thư viện client không yêu cầu; quan trọng là byte thực sự phải là UTF-8 và parser phải xử lý đúng.

### 4.1. Chuẩn hóa và giải mã đúng một lần

Không giải mã URL hoặc HTML entity lặp lại nhiều lần ở các lớp khác nhau. Một giá trị có thể được decode ở proxy, framework và ứng dụng; nếu các lớp không thống nhất, cùng một chuỗi có thể được hiểu khác nhau. Ghi rõ bước decode/normalize và áp dụng tại một ranh giới có trách nhiệm.

Không dùng charset sniffing hoặc fallback tùy ý cho dữ liệu nhạy cảm nếu hệ thống có thể quy định encoding rõ ràng. Khi gặp dữ liệu không hợp lệ, từ chối hoặc xử lý theo policy xác định thay vì âm thầm chuyển đổi làm thay đổi nội dung.

## 5. Trả HTML, JSON và văn bản đúng cách

### 5.1. HTML response

Trang web nên trả `Content-Type: text/html; charset=utf-8`. Dữ liệu động vẫn phải được encode theo context; media type đúng không ngăn XSS nếu template đưa chuỗi không tin cậy vào HTML/JavaScript không an toàn.

Không phục vụ nội dung người dùng tải lên như một trang HTML cùng origin với ứng dụng chỉ vì ứng dụng có thể hiển thị nó. Nếu chức năng cần hiển thị HTML do người dùng tạo, phải sanitize bằng thư viện chuyên dụng và cân nhắc origin riêng, CSP sandbox cùng chính sách cookie phù hợp.

### 5.2. JSON response

API trả JSON nên dùng:

```http
Content-Type: application/json
X-Content-Type-Options: nosniff
```

Response phải được tạo bằng JSON serializer chuẩn, không ghép chuỗi thủ công để tạo JSON. Không trả JSON nhạy cảm như `text/html` hoặc `application/javascript`. Client nên parse bằng API JSON và render giá trị bằng sink an toàn như `textContent` hoặc component framework có escaping mặc định.

Một response JSON hợp lệ vẫn có thể chứa dữ liệu nhạy cảm hoặc chuỗi độc hại. `Content-Type` không thay thế kiểm soát quyền, output encoding hoặc xử lý an toàn ở client.

### 5.3. Văn bản thuần

Nếu mục đích là hiển thị văn bản, dùng `text/plain; charset=utf-8`. Với dữ liệu không tin cậy, kết hợp `nosniff` và policy phân phối rõ ràng. Nếu văn bản được tải xuống, cân nhắc `Content-Disposition: attachment` để tránh trình duyệt điều hướng và xử lý inline theo ngữ cảnh không mong muốn.

Không giả định mọi trình duyệt và mọi đường nhúng đều xử lý `text/plain` giống nhau nếu response thiếu header hoặc bị thay đổi bởi proxy. Kiểm tra header cuối cùng mà trình duyệt nhận được.

## 6. Content-Disposition: hiển thị inline hay tải xuống

Header `Content-Disposition` cho biết nội dung nên được hiển thị inline hay được cung cấp như một tệp tải xuống.

Ví dụ tải xuống:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''bao-cao.pdf
X-Content-Type-Options: nosniff
```

Ví dụ inline:

```http
Content-Type: application/pdf
Content-Disposition: inline; filename="report.pdf"
X-Content-Type-Options: nosniff
```

`attachment` yêu cầu trình duyệt tải xuống thay vì hiển thị nội dung inline theo cách thông thường; hành vi cuối cùng vẫn phụ thuộc trình duyệt, cài đặt người dùng và loại tệp. Nó là một lớp giảm rủi ro hữu ích cho tệp không cần xem trực tiếp, không phải sandbox tuyệt đối. Một số trình xem, extension hoặc phần mềm bên ngoài vẫn có thể mở tệp sau khi tải xuống.

Khi tạo filename:

- Không đưa nguyên tên file do người dùng cung cấp vào header mà không kiểm tra.
- Loại bỏ CR/LF và ký tự điều khiển để tránh header injection.
- Không cho phép path separator hoặc đường dẫn thư mục trong filename.
- Dùng cơ chế encoding theo chuẩn, chẳng hạn `filename*` cho tên Unicode.
- Tạo tên lưu trữ phía server độc lập với tên hiển thị.
- Không dùng filename để quyết định quyền hoặc vị trí lưu tệp.

Đối với dữ liệu nhạy cảm, cân nhắc `Cache-Control: private, no-store` hoặc policy cache phù hợp để tránh lưu ở proxy/CDN ngoài dự kiến. Chỉ đặt header cache sau khi đánh giá nhu cầu và kiến trúc phân phối.

## 7. Upload không tin cậy và active content

Các định dạng khác nhau có mức độ chủ động khác nhau khi trình duyệt mở chúng. HTML và SVG có thể chứa markup, liên kết và tính năng tương tác; PDF có thể có hành vi chủ động tùy trình xem; ảnh raster thông thường thường ít tính năng thực thi hơn nhưng vẫn cần xử lý parser và metadata an toàn.

### 7.1. HTML upload

Nếu người dùng có thể tải lên HTML, không nên phục vụ tệp đó trên cùng origin với ứng dụng đã đăng nhập. Một trang HTML cùng origin có thể tương tác với tài nguyên và cookie mà trình duyệt cho phép trong origin đó, tùy chính sách. Chỉ đặt `Content-Type: text/html` hoặc `attachment` không giải quyết toàn bộ rủi ro nếu có đường mở inline, preview hoặc cache khác.

Các lựa chọn:

- Không hỗ trợ HTML nếu không có nhu cầu nghiệp vụ.
- Nếu cần preview, sanitize nội dung bằng thư viện chuyên dụng và hiển thị trong sandbox phù hợp.
- Phục vụ tệp từ domain/origin riêng biệt, không chia sẻ cookie xác thực của ứng dụng chính.
- Áp dụng CSP hạn chế cho trang preview, tránh quyền truy cập vào ứng dụng chính.
- Dùng `Content-Disposition: attachment` cho trường hợp chỉ cần tải về.

### 7.2. SVG

SVG là định dạng vector dựa trên XML và có thể chứa nội dung chủ động như liên kết, tham chiếu tài nguyên hoặc tính năng tương tác tùy ngữ cảnh. Không coi mọi file `.svg` là ảnh raster thụ động. Nếu nhận SVG từ người dùng, cần sanitize bằng thư viện hiểu SVG/XML và cấu hình allowlist chặt; hoặc chuyển đổi sang định dạng raster qua bộ xử lý cô lập nếu nghiệp vụ cho phép.

Khi phân phối SVG không tin cậy, cân nhắc origin riêng, `Content-Disposition: attachment` nếu không cần hiển thị inline và CSP phù hợp. Không dựa vào đổi tên đuôi `.svg` thành `.png` để bảo vệ nội dung.

### 7.3. PDF và định dạng tài liệu

PDF có thể được mở bởi trình xem tích hợp trong trình duyệt hoặc phần mềm bên ngoài. Hãy cập nhật thư viện tạo/đọc PDF, giới hạn kích thước và xử lý tệp trong môi trường cô lập nếu cần chuyển đổi hoặc trích xuất nội dung. Với tệp người dùng tải lên, xác định rõ có cho phép preview inline không và áp dụng origin, cache, quyền truy cập cùng chính sách tải xuống phù hợp.

### 7.4. Polyglot và tệp giả định dạng

Một tệp có thể đồng thời được chấp nhận bởi nhiều parser hoặc chứa dữ liệu có ý nghĩa ở nhiều định dạng. Việc magic bytes khớp một loại không đảm bảo toàn bộ tệp chỉ có loại đó. Với upload nhạy cảm, cần parse bằng thư viện chuyên dụng, giới hạn tính năng, loại bỏ metadata không cần thiết hoặc chuyển đổi sang định dạng đầu ra chuẩn trong sandbox.

## 8. Phân tách origin cho nội dung do người dùng kiểm soát

Origin được xác định bởi scheme, host và port. Hai hostname khác nhau thường tạo origin khác nhau; điều này giúp trình duyệt cô lập DOM và dữ liệu theo same-origin policy. Nếu nội dung không tin cậy được phục vụ từ subdomain riêng nhưng vẫn chia sẻ cookie Domain quá rộng, ranh giới có thể yếu đi.

Ví dụ kiến trúc:

```mermaid
flowchart LR
    User["Người dùng"] --> App["app.example.test\nỨng dụng chính"]
    App --> Storage["Private object storage"]
    Storage --> Delivery["files-user-content.example-cdn.test\nOrigin phân phối riêng"]
    Delivery --> Browser["Trình duyệt mở nội dung"]
    App -. "Không chia sẻ session cookie" .- Delivery
```

Tên miền trong sơ đồ là ví dụ. Domain riêng nên được chọn sao cho không nằm trong phạm vi cookie được chia sẻ rộng với ứng dụng chính. Ưu tiên một registrable domain khác nếu rủi ro yêu cầu ranh giới mạnh hơn; subdomain riêng vẫn có thể hữu ích nhưng cần rà soát cookie, CORS, postMessage, CSP và các tích hợp giữa hai origin.

Các nguyên tắc:

- Không đặt cookie xác thực của ứng dụng chính trên toàn bộ parent domain nếu không cần.
- Không cho nội dung người dùng kiểm soát truy cập credential hoặc API nội bộ bằng CORS quá rộng.
- Không cho preview origin gửi message được tin cậy nếu chưa xác minh `origin` và schema của message.
- Dùng CSP sandbox hoặc iframe `sandbox` với quyền tối thiểu khi nhúng nội dung.
- Không cấp `allow-same-origin` hoặc `allow-scripts` một cách tùy tiện; đánh giá tổ hợp quyền theo nhu cầu.
- Kiểm soát `frame-ancestors` và các header liên quan đến việc nhúng nội dung.

Origin riêng làm giảm khả năng nội dung không tin cậy tương tác với ứng dụng chính, nhưng không thay thế kiểm soát truy cập ở backend hoặc policy phân phối.

## 9. Cache, CDN và Content-Type consistency

CDN, reverse proxy và object storage có thể lưu metadata cùng nội dung. Nếu origin trả `Content-Type` sai, CDN có thể cache và phân phối header đó đến nhiều người dùng. Nếu response thay đổi theo `Accept` hoặc `Accept-Encoding`, cache key cần phản ánh các biến thể được hỗ trợ theo thiết kế.

Khi review:

- So sánh header tại origin và header cuối cùng trình duyệt nhận.
- Kiểm tra CDN có ghi đè hoặc bỏ `Content-Type`, charset, `nosniff` hay `Content-Disposition` không.
- Đảm bảo metadata object storage khớp nội dung sau khi upload hoặc chuyển đổi.
- Xác định cache key và `Vary` cho content negotiation.
- Tránh cache chung response cá nhân hóa hoặc nội dung có quyền truy cập khác nhau.
- Purge/invalidate cache khi sửa metadata hoặc thu hồi nội dung đã phân phối sai.
- Kiểm tra URL cũ, alias và custom domain có còn trỏ đến object cũ không.

Không giả định sửa header ở origin lập tức cập nhật mọi bản cache. Cần xác minh response ở các điểm phân phối và xử lý cache đã tồn tại.

## 10. Content negotiation và Accept header

Client có thể gửi `Accept` để nêu các media type có thể xử lý, ví dụ `application/json` hoặc `text/html`. Server có thể chọn representation phù hợp. Nếu endpoint trả nhiều định dạng, cần xác định rõ loại được hỗ trợ và không để tham số tùy ý làm server phục vụ nội dung nguy hiểm dưới loại khác.

Các nguyên tắc:

- Chỉ hỗ trợ media type đã định nghĩa trong hợp đồng.
- Trả `406 Not Acceptable` hoặc phản hồi phù hợp khi không có representation được chấp nhận, nếu API dùng content negotiation.
- Đặt `Vary: Accept` khi response thực sự thay đổi theo header `Accept` và cache cần phân biệt biến thể.
- Không tin `Accept` để quyết định nội dung có an toàn; đây là gợi ý định dạng từ client.
- Không trả HTML cho API JSON chỉ vì client gửi `Accept: text/html` nếu hợp đồng endpoint không hỗ trợ HTML.
- Kiểm tra middleware, framework và gateway có tự động chuyển đổi hoặc fallback media type không.

Content negotiation cần nhất quán giữa origin, proxy và cache. Nếu các lớp chọn định dạng khác nhau, có thể phát sinh cache confusion hoặc client xử lý sai response.

## 11. Content-Type trong tải script, stylesheet và tài nguyên nhúng

Trình duyệt áp dụng quy tắc riêng cho tài nguyên được nạp bằng `<script>`, `<link rel="stylesheet">`, `<img>`, `<iframe>`, `<object>` và các cơ chế tương tự. Với script và stylesheet, media type không phù hợp có thể khiến trình duyệt chặn khi `nosniff` được bật. Điều này giúp tránh một số trường hợp nội dung bị phân loại sai và thực thi ngoài dự kiến.

Các điểm cần kiểm tra:

- JavaScript được phục vụ với media type JavaScript phù hợp và không bị cache dưới loại nội dung khác.
- CSS được phục vụ với `text/css` và không trả trang HTML lỗi với status/metadata gây hiểu nhầm.
- JSON không được nạp như script hoặc HTML chỉ để tái sử dụng endpoint.
- Nội dung SVG và tài liệu nhúng được phân phối theo chính sách riêng.
- Tài nguyên lỗi 404/500 không trả HTML trong khi client mong đợi JavaScript/CSS/JSON mà không xử lý lỗi rõ ràng.
- `nosniff` được kiểm tra trên response cuối cùng, bao gồm CDN và proxy.

Đối với script, Content-Type đúng không chứng minh script an toàn. Cần kiểm soát nguồn tải bằng CSP, integrity khi dùng tài nguyên bên thứ ba phù hợp và quy trình quản lý dependency.

## 12. Các header và policy bổ trợ

| Header/policy | Mục đích | Giới hạn cần nhớ |
|---|---|---|
| `Content-Type` | Khai báo media type và charset | Phải khớp nội dung thực tế; không làm sạch nội dung |
| `X-Content-Type-Options: nosniff` | Hạn chế MIME sniffing trong các ngữ cảnh được hỗ trợ, đặc biệt script/style | Không phải bộ lọc tổng quát cho mọi loại response |
| `Content-Disposition` | Chọn cách xử lý inline/attachment và tên file | Không phải sandbox tuyệt đối; filename cần validate |
| `Content-Security-Policy` | Hạn chế nguồn tài nguyên và hành vi thực thi | Không thay thế MIME đúng hoặc output encoding |
| `X-Frame-Options` / CSP `frame-ancestors` | Kiểm soát việc nhúng trang vào frame | CSP `frame-ancestors` là lựa chọn linh hoạt hơn; kiểm tra tương thích |
| `Referrer-Policy` | Giới hạn thông tin URL gửi qua `Referer` | Không thay thế việc tránh đặt secret trong URL |
| `Cache-Control` | Kiểm soát lưu cache | Phải phù hợp dữ liệu, proxy và CDN thực tế |

Không sao chép một bộ header cố định cho mọi response. Trang HTML, JSON API, tệp tải xuống, ảnh và nội dung người dùng có yêu cầu khác nhau. Xác định policy theo endpoint và kiểm tra header cuối cùng trên đường phân phối.

## 13. Quy trình review Content-Type handling

Một đợt review có kiểm soát có thể đi theo các bước:

1. **Xác định phạm vi:** hostname, route, API, bucket, CDN, loại upload và môi trường được phép kiểm tra.
2. **Lập danh mục response:** HTML, JSON, text, JavaScript, CSS, ảnh, SVG, PDF, archive và file export.
3. **Thu thập header thực tế:** lấy `Content-Type`, charset, `nosniff`, `Content-Disposition`, CSP, cache và `Vary` từ response cuối cùng.
4. **Đối chiếu nội dung:** xác minh body thực tế khớp media type; không chỉ dựa vào extension hoặc metadata upload.
5. **Kiểm tra upload:** thử file giả định dạng, tên file bất thường và loại active content bằng dữ liệu thử nghiệm vô hại.
6. **Kiểm tra origin:** xác định nội dung do người dùng kiểm soát có được phục vụ cùng origin với ứng dụng xác thực không.
7. **Kiểm tra cache/CDN:** so sánh header ở origin và edge, kiểm tra cache cũ và biến thể content negotiation.
8. **Kiểm tra trình duyệt:** quan sát cách response được mở, nhúng, tải xuống và nạp như script/style trên trình duyệt mục tiêu.
9. **Đánh giá tác động:** xác định người dùng, quyền origin, cookie và dữ liệu có thể bị ảnh hưởng.
10. **Khắc phục và xác minh:** sửa media type, charset, policy phân phối và cache; kiểm tra lại mọi đường truy cập.

Chỉ kiểm tra tài sản do tổ chức sở hữu hoặc có ủy quyền. Dùng tệp thử nghiệm không chứa mã độc, dữ liệu cá nhân hoặc nội dung thực thi; không tải lên payload hoạt động để thử trên hệ thống production.

### 13.1. Bằng chứng cần lưu

- Endpoint/asset ID, môi trường và thời điểm kiểm tra.
- Response headers đã thu thập, gồm cả header tại CDN/edge.
- Loại tệp dự kiến, media type thực tế và kết quả parse/validation.
- Cách trình duyệt xử lý: inline, download, blocked hoặc rendered.
- Cấu hình upload, storage metadata, CDN và origin.
- Tài khoản thử nghiệm, loại dữ liệu giả và kết quả.
- Chủ sở hữu, rủi ro, quyết định xử lý và ngày xác minh lại.

Không lưu tệp nhạy cảm, token, cookie hoặc dữ liệu người dùng thật vào bằng chứng nếu không cần thiết. Dùng file mẫu vô hại và redaction.

## 14. Ví dụ: phân phối ảnh và tài liệu do người dùng tải lên

Một ứng dụng cho phép người dùng tải ảnh đại diện và tài liệu PDF. Ban đầu, ứng dụng lưu tất cả tệp trong bucket dùng chung với website và trả URL dưới `app.example.test/uploads/...`. Metadata `Content-Type` được lấy từ header upload của client.

Review phát hiện client có thể khai báo loại nội dung tùy ý và tệp được phục vụ cùng origin với ứng dụng. Điều này tạo rủi ro MIME confusion và active content nếu người dùng tải lên một định dạng khác với phần mở rộng hiển thị.

Thiết kế cải thiện:

- Chỉ cho phép các loại tệp nghiệp vụ cần thiết.
- Kiểm tra chữ ký định dạng và parse bằng thư viện phù hợp; không tin `Content-Type` của request upload.
- Tạo tên object do server sinh, lưu metadata đã xác minh và giới hạn kích thước.
- Chuyển đổi ảnh sang định dạng raster chuẩn trong worker cô lập nếu phù hợp.
- Phục vụ nội dung người dùng từ origin riêng không chia sẻ cookie đăng nhập.
- Đặt `Content-Type` theo kết quả xác minh, `X-Content-Type-Options: nosniff` và `Content-Disposition` theo mục đích.
- Dùng attachment cho tài liệu không cần preview; nếu preview, áp dụng sandbox và CSP phù hợp.
- Cấu hình CDN cache theo quyền truy cập và purge object khi metadata thay đổi.

Như vậy, ứng dụng kiểm soát cả nội dung, metadata, cách phân phối và ranh giới origin. Việc đổi tên tệp hoặc thêm `nosniff` riêng lẻ sẽ không đủ nếu tệp chủ động vẫn được mở cùng origin.

## 15. Kiểm kê Content-Type surface

Inventory cần nối endpoint với nội dung thực tế và cách trình duyệt xử lý:

| Trường | Nội dung cần ghi |
|---|---|
| Surface ID | Định danh route, API, bucket/object hoặc CDN behavior |
| Application/owner | Ứng dụng và nhóm sở hữu |
| Content source | Nội dung tĩnh, dữ liệu sinh động, upload, export hoặc upstream |
| Endpoint/origin | Hostname, path, bucket, CDN và origin |
| Expected media type | Loại nội dung dự kiến theo hợp đồng |
| Actual Content-Type | Header thực tế cùng charset/parameter |
| Sniffing policy | Trạng thái `nosniff` và hành vi liên quan |
| Disposition | Inline/attachment và quy tắc filename |
| Active content | HTML, SVG, PDF, script hoặc định dạng có tính năng chủ động |
| Origin isolation | Cùng origin hay origin riêng; cookie/CORS/frame policy liên quan |
| Cache behavior | Cache-Control, Vary, CDN metadata và invalidation |
| Validation | Upload allowlist, magic bytes, parser và conversion |
| Evidence | Header, mẫu tệp vô hại, browser result và ngày xác minh |
| Remediation | Owner, hành động, trạng thái và lịch review |

Không lưu secret hoặc dữ liệu người dùng thật vào inventory. Với upload, dùng ID object và loại nội dung đã xác minh thay vì lưu bản sao tệp không cần thiết.

## 16. Xử lý khi phát hiện Content-Type sai hoặc MIME confusion

Khi phát hiện response khai báo sai hoặc nội dung không tin cậy được phục vụ theo cách ngoài dự kiến:

- Xác định endpoint, asset, origin, CDN và nhóm người dùng có thể truy cập.
- Xác minh body thực tế, media type, charset và cách trình duyệt xử lý.
- Sửa `Content-Type` theo nội dung đã xác minh; không đổi header chỉ để che giấu định dạng chủ động.
- Thêm `X-Content-Type-Options: nosniff` ở các response phù hợp và kiểm tra header cuối cùng.
- Dùng `Content-Disposition: attachment` khi không cần hiển thị inline.
- Chuyển nội dung người dùng kiểm soát sang origin riêng và rà soát cookie/CORS/frame policy.
- Sanitize hoặc chuyển đổi định dạng khi nghiệp vụ cần preview; dùng parser và worker được cô lập.
- Cập nhật CDN/storage metadata, purge cache cũ và xác minh các alias/URL còn hoạt động.
- Kiểm tra log truy cập và hành vi bất thường nếu nội dung có thể đã bị mở dưới origin ứng dụng.
- Cập nhật inventory và thêm regression test cho đường upload/phân phối.

Nếu có dấu hiệu nội dung chủ động đã được thực thi dưới origin ứng dụng, xử lý theo quy trình ứng phó XSS hoặc sự cố trình duyệt: đánh giá phiên/tài khoản có thể bị ảnh hưởng, kiểm tra hành động bất thường và thu hồi credential có nguy cơ theo chính sách.

## 17. Sai lầm thường gặp

- **Chỉ dựa vào phần mở rộng:** tên `.jpg` hoặc `.txt` không chứng minh body có đúng định dạng.
- **Tin Content-Type do client upload:** caller có thể khai báo tùy ý; server cần xác minh nội dung.
- **Cho rằng `nosniff` chặn mọi sniffing:** phạm vi hiệu lực phụ thuộc loại tài nguyên và trình duyệt.
- **Dùng `application/octet-stream` như sandbox:** header tải xuống không thay thế cô lập origin hoặc xử lý tệp an toàn.
- **Phục vụ HTML/SVG không tin cậy cùng origin:** có thể đưa active content vào vùng tin cậy của ứng dụng.
- **Chỉ đổi tên file:** đổi extension không thay đổi byte hoặc hành vi parser.
- **Dùng magic bytes làm bằng chứng tuyệt đối:** polyglot và định dạng phức tạp vẫn cần parser phù hợp.
- **Bỏ qua charset:** byte và cách giải mã không nhất quán có thể tạo sai khác giữa các lớp.
- **Chỉ kiểm tra origin:** CDN hoặc proxy có thể ghi đè header và cache metadata cũ.
- **Dùng attachment như biện pháp duy nhất:** người dùng vẫn có thể mở tệp bằng trình xem hoặc phần mềm ngoài.
- **Trả JSON với `text/html`:** tạo MIME confusion và làm client xử lý sai response.
- **Không kiểm tra response lỗi:** trang lỗi HTML có thể được trả về cho endpoint mà client mong đợi JSON/JavaScript.
- **Không kiểm tra `Vary` và cache key:** CDN có thể dùng nhầm representation hoặc metadata giữa các request.

## 18. Tự kiểm tra

1. `Content-Type` của request và response khác nhau như thế nào? Vì sao cần kiểm tra độc lập?
2. Content sniffing có thể gây MIME confusion trong trường hợp upload ra sao?
3. `X-Content-Type-Options: nosniff` giúp bảo vệ điều gì và có giới hạn nào?
4. Vì sao không thể xác định loại tệp chỉ từ phần mở rộng hoặc `Content-Type` do client gửi?
5. Khi nào nên dùng `Content-Disposition: attachment`, và vì sao nó không phải sandbox tuyệt đối?
6. Vì sao HTML/SVG do người dùng tải lên nên được phân phối từ origin riêng khi có thể?
7. CDN có thể khiến header `Content-Type` sai tiếp tục tồn tại sau khi origin đã sửa như thế nào?
8. Inventory Content-Type cần ghi những trường nào để nối nguồn tệp, media type, origin và hành vi trình duyệt?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê các đường trả nội dung cho trình duyệt, xác định media type và charset đúng, giảm MIME sniffing ngoài dự kiến, phân phối tệp không tin cậy với ranh giới phù hợp và kiểm tra tính nhất quán qua CDN/proxy. Content-Type handling hiệu quả cần đi cùng xác minh nội dung, output encoding, kiểm soát upload, origin isolation và giám sát thay đổi để giảm browser attack surface.
