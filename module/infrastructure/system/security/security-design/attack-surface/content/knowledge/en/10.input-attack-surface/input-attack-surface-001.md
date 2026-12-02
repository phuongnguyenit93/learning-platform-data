# Form input

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các điểm nhận dữ liệu từ form và những ranh giới tin cậy trong luồng xử lý.
- Phân biệt validation cú pháp, validation ngữ nghĩa, authorization và output encoding.
- Thiết kế kiểm tra input ở phía server theo allowlist, schema, kiểu dữ liệu và quy tắc nghiệp vụ.
- Nhận diện rủi ro injection, XSS, CSRF, parameter tampering, mass assignment, SSRF và cạn kiệt tài nguyên.
- Chuẩn hóa dữ liệu đúng thời điểm mà không làm mất ý nghĩa hoặc tạo khác biệt giữa các lớp xử lý.
- Bảo vệ truy vấn database, template, lệnh hệ điều hành và các tích hợp nhận dữ liệu từ form.
- Thiết kế lỗi, logging, rate limit và kiểm thử form input trong phạm vi được phê duyệt.

## 1. Form input trong input attack surface

**Form input** là dữ liệu được gửi từ người dùng hoặc hệ thống khác tới ứng dụng thông qua biểu mẫu và các giao diện nhận dữ liệu. Dữ liệu có thể được nhập trong trường văn bản, ô tìm kiếm, lựa chọn, checkbox, trường số, ngày giờ, địa chỉ, bộ lọc, cấu hình hoặc nội dung nhiều dòng.

Form không chỉ tồn tại trên trang HTML. Một ứng dụng có thể nhận cùng dữ liệu qua API, ứng dụng di động, webhook, import, request tự tạo hoặc tích hợp bên thứ ba. Vì vậy, mọi giá trị đến từ client đều phải được xem là không đáng tin cậy cho tới khi server xác minh theo ngữ cảnh.

Một luồng form thường gồm:

1. Trình duyệt hoặc client thu thập dữ liệu.
2. Request đi qua mạng, CDN, reverse proxy hoặc API gateway.
3. Backend phân tích content type và deserialize dữ liệu.
4. Validation kiểm tra cấu trúc, kiểu và quy tắc nghiệp vụ.
5. Authorization xác định người gửi có quyền thực hiện thao tác trên đối tượng nào.
6. Dữ liệu được truy vấn, lưu trữ hoặc chuyển tới dịch vụ khác.
7. Kết quả được render thành HTML, JSON, email, báo cáo hoặc lệnh xử lý.

Mỗi bước có thể tạo ra rủi ro nếu dữ liệu bị hiểu khác nhau, được sử dụng trong sai ngữ cảnh hoặc vượt quá giới hạn dự kiến. Một form đăng ký đơn giản cũng có thể là điểm vào cho SQL injection, stored XSS, account enumeration, mass assignment hoặc lạm dụng nghiệp vụ.

### 1.1. Phạm vi của form input

Bề mặt tấn công bao gồm:

- Trường nhập liệu và lựa chọn trên giao diện.
- Hidden field, query parameter, path parameter và header liên quan.
- JSON body, URL-encoded form, multipart form và nested object.
- Các giá trị được client tự tạo hoặc sửa bằng công cụ bên ngoài.
- Trường tự động điền, giá trị mặc định và dữ liệu từ browser storage.
- API nhận dữ liệu từ mobile app, webhook hoặc hệ thống tích hợp.
- Bộ parser, validator, ORM, template engine và các thư viện xử lý.
- Các dịch vụ nhận dữ liệu sau validation như database, queue, email, search hoặc external API.

Việc một trường bị ẩn hoặc bị khóa trên giao diện không làm nó trở thành dữ liệu đáng tin. Người dùng có thể sửa request trước khi gửi.

### 1.2. Ví dụ về một form

Một form tạo đơn hàng có thể nhận:

| Trường | Dữ liệu | Kiểm soát cần có |
|---|---|---|
| Product ID | Định danh sản phẩm | Sản phẩm tồn tại và được phép bán |
| Quantity | Số lượng | Số nguyên trong giới hạn nghiệp vụ |
| Delivery address | Địa chỉ giao hàng | Kiểu, độ dài và quyền sử dụng địa chỉ |
| Discount code | Mã giảm giá | Trạng thái, thời hạn, số lần sử dụng |
| Total price | Tổng tiền | Tính lại ở server từ dữ liệu có thẩm quyền |
| User ID | Chủ thể tạo đơn | Lấy từ danh tính đã xác thực, không tin giá trị client |

Nếu client gửi giá sản phẩm hoặc tổng tiền, server không được dùng trực tiếp làm giá trị quyết định thanh toán. Server cần lấy giá từ nguồn có thẩm quyền và tính lại tổng tiền.

## 2. Threat model và ranh giới tin cậy

Trước khi chọn quy tắc validation, hãy xác định nguồn dữ liệu, tài sản bị tác động và những thành phần sẽ sử dụng input.

### 2.1. Actor và nguồn input

| Nguồn | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Người dùng đã đăng nhập | Hồ sơ, đơn hàng, bình luận | Sửa trường ngoài quyền, injection, lạm dụng nghiệp vụ |
| Người dùng ẩn danh | Tìm kiếm, liên hệ, đăng ký | Spam, brute force, enumeration và resource exhaustion |
| Nhân viên | Form quản trị, import dữ liệu | Tài khoản bị chiếm, thao tác nhầm, quyền quá rộng |
| Ứng dụng di động | JSON request hoặc form data | Client version cũ, dữ liệu bị sửa, validation không đồng nhất |
| Hệ thống đối tác | Webhook hoặc API tích hợp | Credential bị lộ, schema sai, retry hoặc payload giả |
| Job nội bộ | Dữ liệu từ queue hoặc batch | Dữ liệu đầu vào đã bị biến đổi hoặc không còn đúng trạng thái |

Dữ liệu từ một hệ thống nội bộ vẫn có thể không đáng tin nếu nó bắt nguồn từ user input, được ghi vào queue trước khi kiểm tra hoặc có thể bị thay đổi bởi workload khác.

### 2.2. Tài sản cần bảo vệ

- Tài khoản, danh tính và thông tin xác thực.
- Dữ liệu cá nhân, hồ sơ, đơn hàng, thanh toán và dữ liệu nghiệp vụ.
- Quyền sở hữu object, tenant và quan hệ giữa các bản ghi.
- Database, search index, queue, cache và object storage.
- Tính toàn vẹn của quy tắc nghiệp vụ và trạng thái giao dịch.
- Availability của ứng dụng, parser và các dịch vụ phụ thuộc.
- Secret, cấu hình và tài nguyên hạ tầng mà input có thể tác động gián tiếp.
- Log, audit trail và dữ liệu dùng cho điều tra.

### 2.3. Ranh giới tin cậy

Ranh giới thường xuất hiện khi:

- Dữ liệu đi từ browser hoặc mobile client vào backend.
- Request đi qua gateway tới service.
- Dữ liệu được deserialize thành object hoặc model.
- Input được ghép vào query, template hoặc command.
- Backend gửi URL hoặc payload tới hệ thống bên ngoài.
- Dữ liệu được lưu rồi hiển thị cho người dùng khác.
- Một service chuyển dữ liệu sang queue hoặc worker.

Tại mỗi ranh giới, ghi rõ thành phần nào xác thực dữ liệu, thành phần nào kiểm tra quyền và thành phần nào chịu trách nhiệm encode khi sử dụng dữ liệu. Không mặc định rằng validation ở frontend hoặc gateway đã bảo vệ mọi service phía sau.

## 3. Validation: cú pháp, ngữ nghĩa và nghiệp vụ

Validation là quá trình kiểm tra dữ liệu có phù hợp với hợp đồng của trường và hành động đang thực hiện hay không. Validation nên được thực hiện ở server, ngay tại ranh giới nhận dữ liệu và trước khi input được sử dụng.

### 3.1. Syntactic validation

Validation cú pháp kiểm tra hình dạng và kiểu của dữ liệu:

- Trường số có đúng định dạng số không.
- Ngày có đúng định dạng được hỗ trợ không.
- Email hoặc hostname có cú pháp phù hợp không.
- Chuỗi có độ dài và encoding cho phép không.
- JSON có đúng schema, kiểu và cấu trúc không.
- Enum có nằm trong tập giá trị được hỗ trợ không.

Ví dụ, quantity phải là số nguyên dương; một giá trị như 2.5 hoặc chuỗi chứa ký tự ngoài định dạng không nên được ép kiểu âm thầm.

### 3.2. Semantic validation

Validation ngữ nghĩa kiểm tra giá trị có hợp lý trong ngữ cảnh:

- Ngày kết thúc không sớm hơn ngày bắt đầu.
- Số lượng không vượt số lượng tồn kho.
- Mã quốc gia tồn tại trong danh mục được hỗ trợ.
- Tệp hoặc loại nội dung phù hợp với chức năng.
- Khoảng thời gian không vượt giới hạn nghiệp vụ.
- Địa chỉ giao hàng thuộc vùng phục vụ.

Một giá trị đúng cú pháp vẫn có thể sai ngữ nghĩa. Ví dụ, ngày 31/02 có thể được parse theo cách không mong muốn; số lượng 1.000.000 là số nguyên nhưng không hợp lệ với một đơn hàng.

### 3.3. Business-rule validation

Validation nghiệp vụ kiểm tra hành động có được phép theo trạng thái và chính sách:

- Người dùng có thể thay đổi trạng thái đơn hàng này không?
- Mã giảm giá còn hiệu lực và có đủ điều kiện không?
- Người dùng đã sử dụng hết hạn mức chưa?
- Tài khoản có được phép thêm người dùng vào nhóm này không?
- Giao dịch đã hoàn tất hay đã bị hủy?
- Một trường có được sửa sau khi bản ghi đã được phê duyệt không?

Business validation cần được thực hiện ở server và trong transaction phù hợp để tránh race condition. Kiểm tra số lần sử dụng mã giảm giá rồi cập nhật sau đó mà không có kiểm soát đồng thời có thể cho phép nhiều request cùng vượt qua điều kiện.

### 3.4. Validation không thay thế authorization

Validation xác định dữ liệu có hợp lệ theo schema và nghiệp vụ. Authorization xác định principal có quyền thực hiện hành động trên tài nguyên cụ thể.

Một user ID có thể đúng định dạng và tồn tại nhưng người gửi vẫn không được quyền sửa user đó. Không dùng “ID hợp lệ” làm bằng chứng quyền truy cập.

### 3.5. Allowlist thay vì blacklist

Ưu tiên xác định tập giá trị hoặc cấu trúc được phép:

- Enum có danh sách giá trị rõ.
- Kiểu số có min/max và precision.
- Chuỗi có giới hạn độ dài và tập ký tự theo use case.
- Sort field lấy từ danh sách cột cho phép.
- URL chỉ tới host hoặc scheme được phê duyệt khi chức năng cần truy cập URL.
- JSON chỉ chứa các thuộc tính mà endpoint hỗ trợ.

Blacklist các chuỗi như dấu nháy, dấu chấm phẩy hoặc từ khóa SQL không thể thay thế validation và parameterization. Kẻ gửi có thể mã hóa, biến đổi hoặc khai thác cú pháp khác.

## 4. Canonicalization, encoding và Unicode

Dữ liệu có thể có nhiều cách biểu diễn cùng một giá trị. Nếu gateway, validator, database và service chuẩn hóa khác nhau, attacker có thể khai thác sự không nhất quán.

### 4.1. Chuẩn hóa đúng thời điểm

Xác định dạng canonical cho từng loại dữ liệu và áp dụng trước khi so sánh hoặc kiểm tra chính sách. Ví dụ:

- Trim khoảng trắng ở trường mà nghiệp vụ không phân biệt khoảng trắng đầu/cuối.
- Chuẩn hóa định dạng ngày và múi giờ.
- Chuyển hostname về dạng chuẩn theo quy tắc DNS/IDNA.
- Chuẩn hóa Unicode theo chính sách của trường.
- Chuẩn hóa dấu phân cách và decimal separator theo locale được hỗ trợ.

Không tự ý biến đổi nội dung mà người dùng mong muốn giữ nguyên, chẳng hạn mật khẩu hoặc văn bản có ý nghĩa về khoảng trắng. Cần định nghĩa rõ trường nào được normalize và trường nào giữ nguyên byte/character sequence.

### 4.2. Unicode và ký tự nhìn giống nhau

Unicode có thể biểu diễn ký tự bằng nhiều chuỗi code point tương đương hoặc ký tự nhìn giống nhau nhưng khác mã. Điều này có thể ảnh hưởng so sánh username, domain, file name hoặc tên tổ chức.

Với identifier, dùng quy tắc chuẩn hóa và policy ký tự rõ ràng. Nếu hỗ trợ IDN, xử lý theo chuẩn phù hợp và lưu dạng chuẩn cùng dạng hiển thị khi cần. Không dựa hoàn toàn vào mắt người để xác định hai tên có giống nhau.

### 4.3. Decode đúng số lần

Không decode dữ liệu nhiều lần tùy tiện. Ví dụ, chuỗi URL-encoded có thể bị giải mã ở proxy rồi tiếp tục giải mã ở ứng dụng, tạo ra giá trị khác với giá trị đã validation.

Xác định lớp nào chịu trách nhiệm parse/decode và bảo đảm validator cùng thành phần sử dụng dữ liệu nhìn thấy cùng một biểu diễn. Không dùng các bộ decode lặp để “làm sạch” input.

### 4.4. Validation không phải output encoding

Validation kiểm tra input có được chấp nhận hay không. Output encoding bảo vệ khi dữ liệu được đưa vào một ngữ cảnh như HTML, JavaScript, URL, CSS hoặc attribute. Một chuỗi hợp lệ theo nghiệp vụ vẫn có thể chứa ký tự cần encode khi render.

Không cố loại bỏ mọi ký tự đặc biệt để ngăn XSS. Hãy encode theo đúng ngữ cảnh đầu ra và dùng template engine có auto-escaping phù hợp.

## 5. Các định dạng form và parser

Backend có thể nhận dữ liệu qua nhiều content type. Mỗi loại có cách parse và giới hạn riêng.

| Content type | Ví dụ | Kiểm soát |
|---|---|---|
| application/x-www-form-urlencoded | Form HTML thông thường | Giới hạn kích thước, số trường, duplicate parameter |
| multipart/form-data | Form có tệp đính kèm | Giới hạn boundary, số part, kích thước và thời gian |
| application/json | API hoặc SPA | Schema, độ sâu object, số phần tử, kiểu dữ liệu |
| text/plain | Nội dung văn bản | Encoding, độ dài và use case rõ |
| application/xml | Tích hợp XML | Parser an toàn, tắt external entity nếu không cần |
| Custom content type | Payload đặc thù | Hợp đồng, parser và giới hạn được xác định |

### 5.1. Duplicate parameter và parameter pollution

Một request có thể gửi cùng tên trường nhiều lần, ví dụ hai giá trị cho role hoặc amount. Các framework có thể chọn giá trị đầu, giá trị cuối, ghép thành mảng hoặc xử lý khác nhau.

Định nghĩa rõ hành vi cho từng trường. Với trường đơn trị, từ chối duplicate nếu framework hoặc kiến trúc có thể diễn giải mơ hồ. Đặc biệt cẩn trọng khi proxy, gateway và backend parse duplicate parameter khác nhau.

### 5.2. Nested object và độ sâu

JSON hoặc form có thể chứa object lồng nhau, array và map. Giới hạn:

- Tổng kích thước body.
- Số trường và số phần tử array.
- Độ sâu nested object.
- Độ dài key và value.
- Kiểu dữ liệu và thuộc tính được phép.
- Số lượng duplicate key nếu parser hỗ trợ.

Độ sâu quá lớn hoặc cấu trúc phức tạp có thể gây cạn stack, memory hoặc CPU. Không deserialize payload không giới hạn thành object lớn trước khi kiểm tra kích thước.

### 5.3. Content type và parser consistency

Không chỉ tin Content-Type do client khai báo. Server cần chọn parser theo endpoint contract và từ chối loại nội dung không được hỗ trợ. Tránh để gateway parse một kiểu nhưng backend parse một kiểu khác.

Nếu endpoint nhận JSON, không âm thầm chấp nhận XML hoặc form encoding chỉ vì framework tự động deserialize. Mỗi endpoint nên có content type và schema rõ.

## 6. Injection: dữ liệu không được trở thành cú pháp

Injection xảy ra khi input bị diễn giải như một phần của ngôn ngữ hoặc lệnh thay vì dữ liệu. Rủi ro phụ thuộc vào nơi input được sử dụng.

### 6.1. SQL injection

Không ghép chuỗi input trực tiếp vào SQL. Dùng parameterized query hoặc prepared statement để tách dữ liệu khỏi câu lệnh.

Ví dụ an toàn về nguyên tắc:

~~~sql
SELECT id, display_name
FROM customers
WHERE email = ?
~~~

Giá trị email được truyền qua parameter binding của driver. Không xây query bằng cách nối chuỗi với dữ liệu do client gửi.

Tên cột, sort direction hoặc tên bảng thường không thể parameterize như giá trị. Với các trường đó, dùng allowlist ánh xạ từ lựa chọn client sang identifier cố định do server kiểm soát.

ORM không tự động bảo vệ mọi trường hợp nếu ứng dụng dùng raw query hoặc API nối chuỗi. Review cả query builder, stored procedure và dynamic filter.

### 6.2. Cross-Site Scripting (XSS)

Input được lưu và hiển thị sau đó có thể gây stored XSS. Input phản hồi ngay trong trang có thể gây reflected XSS; dữ liệu trong browser có thể gây DOM-based XSS nếu được đưa vào sink nguy hiểm.

Kiểm soát:

- Encode output theo ngữ cảnh HTML, attribute, URL hoặc JavaScript.
- Dùng template engine có auto-escaping và tránh API render HTML thô.
- Không đưa input vào DOM bằng cơ chế diễn giải HTML nếu không cần.
- Nếu cần rich text, dùng sanitizer được duy trì với allowlist tag/attribute.
- Áp dụng Content Security Policy như lớp phòng vệ bổ sung.
- Kiểm tra các luồng dữ liệu stored, search result, email preview và admin console.

Validation chuỗi không thay thế output encoding. Một tên hiển thị hợp lệ vẫn phải được encode khi render.

### 6.3. Command injection

Nếu form input được dùng trong lệnh hệ điều hành, không ghép nó vào shell command. Ưu tiên API hoặc thư viện chuyên dụng thay cho shell. Nếu buộc phải gọi process, truyền executable và từng argument qua API tách biệt, dùng allowlist, không bật shell interpolation và giới hạn quyền của process.

Không cho người dùng cung cấp tùy ý đường dẫn executable, option hoặc fragment lệnh. Chạy process trong môi trường có quyền tối thiểu, giới hạn tài nguyên và kiểm soát filesystem/network.

### 6.4. Template, LDAP và các ngôn ngữ khác

Input có thể đi vào template engine, LDAP filter, XPath, expression language, search query hoặc hệ thống báo cáo. Mỗi ngữ cảnh cần cách parameterize hoặc encode riêng.

Không dùng một hàm “sanitize” chung cho mọi sink. Một chuỗi được encode cho HTML không nhất thiết an toàn trong SQL, shell, LDAP hoặc JavaScript.

## 7. Mass assignment và parameter tampering

### 7.1. Mass assignment

Mass assignment xảy ra khi backend tự động gán mọi thuộc tính từ request vào model hoặc object. Nếu model có trường nội bộ như role, owner ID, account status, price hoặc approval state, client có thể gửi thêm trường mà giao diện không hiển thị.

Biện pháp:

- Dùng request DTO hoặc schema riêng cho từng endpoint.
- Chỉ bind các trường được phép.
- Không deserialize trực tiếp vào domain model chứa thuộc tính nhạy cảm.
- Gán owner, tenant, role và trạng thái từ context server-side.
- Tách API cập nhật thông tin thông thường khỏi thao tác quản trị.
- Kiểm tra quyền riêng cho các trường nhạy cảm.

Ví dụ, endpoint cập nhật hồ sơ có thể cho phép display name và phone; không được nhận role, is_admin hoặc account_status từ cùng payload.

### 7.2. Parameter tampering

Client có thể sửa hidden field, ID, giá, discount, quantity, role hoặc trạng thái. Hidden input chỉ là cách hiển thị giao diện, không phải kiểm soát bảo mật.

Server cần tính lại hoặc truy vấn lại giá trị có thẩm quyền. Ví dụ, khi đặt hàng, server lấy giá hiện tại từ catalog, kiểm tra tồn kho và tính tổng tiền; không dùng total do client gửi.

### 7.3. Overposting và field allowlist

Mỗi endpoint cần schema input riêng. Với update một phần, xác định trường nào có thể thay đổi và cách xử lý trường bị bỏ qua. Không cho phép client sửa trường quản trị chỉ vì framework hỗ trợ cập nhật model động.

### 7.4. Race condition và quy tắc trạng thái

Một form có thể gửi request lặp hoặc nhiều request đồng thời. Các thao tác như đổi email, sử dụng coupon, chuyển trạng thái, rút tiền hoặc phê duyệt cần kiểm tra trạng thái hiện tại và cập nhật nguyên tử.

Dùng transaction, optimistic concurrency, idempotency key hoặc cơ chế khóa phù hợp. Không dựa vào trạng thái hiển thị trên browser làm nguồn sự thật.

## 8. CSRF và xác thực request form

Cross-Site Request Forgery (CSRF) có thể xảy ra khi browser tự gửi credential như session cookie cùng request được kích hoạt từ một trang khác.

Nếu form dùng cookie authentication, áp dụng biện pháp chống CSRF phù hợp:

- CSRF token được ràng buộc với session hoặc transaction.
- Cookie SameSite phù hợp với luồng điều hướng.
- Kiểm tra Origin hoặc Referer theo policy khi có thể.
- Dùng method và semantics HTTP phù hợp; không thay đổi dữ liệu bằng GET.
- Không dựa vào CORS như biện pháp CSRF duy nhất.
- Với API dùng Bearer token không tự động gửi bởi browser, đánh giá riêng cách token được lưu và các đường XSS.

CSRF protection không thay thế authentication hoặc authorization. Một request có CSRF token hợp lệ vẫn phải được kiểm tra quyền trên object.

### 8.1. Form thay đổi trạng thái

Các hành động nhạy cảm như đổi email, thêm người nhận thanh toán, thay mật khẩu, cấp quyền hoặc xóa dữ liệu có thể cần xác thực lại, MFA hoặc confirmation theo rủi ro. Không dùng một xác nhận giao diện đơn giản làm bằng chứng danh tính.

## 9. URL và input dùng để gọi dịch vụ khác

Một số form cho phép nhập URL, hostname, webhook destination, avatar URL hoặc địa chỉ callback. Khi backend dùng giá trị đó để tạo request, input có thể trở thành SSRF vector.

Nếu chức năng cần truy cập URL:

- Ưu tiên allowlist host hoặc provider.
- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Phân tích URL bằng thư viện chuẩn, không tự tách chuỗi.
- Kiểm tra DNS và địa chỉ IP sau phân giải.
- Chặn loopback, link-local, private network và metadata endpoint theo kiến trúc.
- Xử lý redirect an toàn và kiểm tra lại đích ở từng bước.
- Giới hạn timeout, response size và số redirect.
- Dùng egress proxy hoặc network policy.
- Không chuyển credential nội bộ, cookie hoặc header nhạy cảm tới host bên ngoài.

Nếu form chỉ cần lưu URL để hiển thị, không nhất thiết phải để server truy cập URL đó. Tách chức năng lưu dữ liệu khỏi chức năng fetch nội dung.

## 10. Giới hạn tài nguyên và chống lạm dụng

Input hợp lệ về cú pháp vẫn có thể gây quá tải nếu quá lớn, quá phức tạp hoặc được gửi với tần suất cao.

### 10.1. Giới hạn kích thước

Áp dụng giới hạn cho:

- Tổng request body.
- Độ dài từng trường.
- Số trường.
- Số phần tử array.
- Độ sâu object.
- Kích thước chuỗi sau decode.
- Số lượng file hoặc part nếu form hỗ trợ upload.
- Số lượng kết quả tìm kiếm hoặc filter.

Giới hạn cần nhất quán giữa CDN, gateway, framework và service. Tránh tình trạng lớp ngoài chấp nhận body lớn nhưng backend giữ toàn bộ trong memory.

### 10.2. ReDoS và parser complexity

Regular expression phức tạp có thể gây thời gian xử lý tăng mạnh với chuỗi được tạo có chủ đích. Dùng regex đơn giản, giới hạn độ dài trước khi match và chọn thư viện có hành vi thời gian dự đoán được.

Parser XML/JSON, markdown, rich text và archive cũng cần giới hạn độ sâu, số node, thời gian và memory. Không parse dữ liệu tùy ý bằng cấu hình cho phép external entity hoặc tải tài nguyên ngoài nếu không cần.

### 10.3. Rate limit và abuse control

Áp dụng giới hạn theo user, tenant, IP, client hoặc hành động. Các form đăng nhập, tìm kiếm, gửi OTP, đăng ký, bình luận và tạo tài nguyên có thể cần policy khác nhau.

Theo dõi burst, retry, duplicate submit và automation. Rate limit nên kết hợp quota nghiệp vụ, bot mitigation và idempotency khi cần. Không chỉ dựa vào IP vì nhiều người dùng hợp lệ có thể chia sẻ một địa chỉ mạng.

### 10.4. Chi phí downstream

Một form tìm kiếm có thể kích hoạt truy vấn đắt; một bộ lọc có thể tạo query phức tạp; một webhook URL có thể làm server tải dữ liệu lớn. Giới hạn số filter, sort, page size, timeout database, số lần gọi dịch vụ và ngân sách xử lý.

## 11. Error handling và phản hồi validation

Lỗi cần giúp người dùng sửa dữ liệu nhưng không tiết lộ thông tin nội bộ hoặc dữ liệu của người khác.

### 11.1. Thông báo lỗi an toàn

- Nêu trường hoặc quy tắc không đạt theo mức cần thiết.
- Không trả stack trace, SQL, đường dẫn filesystem, secret hoặc cấu hình nội bộ.
- Không tiết lộ account có tồn tại hay không nếu điều đó hỗ trợ enumeration.
- Không phản chiếu input nguy hiểm vào HTML mà không encode.
- Không trả dữ liệu nhạy cảm từ object không thuộc quyền người gửi.

### 11.2. Mã lỗi và cấu trúc

API có thể trả lỗi validation có cấu trúc, ví dụ mã lỗi, field path và thông báo chung. Không đưa nội dung request đầy đủ vào response. Giữ format nhất quán để client hiển thị lỗi đúng trường.

### 11.3. Không làm lộ quy tắc bảo mật quá mức

Một số lỗi nghiệp vụ có thể tiết lộ giới hạn nội bộ, trạng thái tài khoản hoặc điều kiện fraud. Xác định mức chi tiết phù hợp cho người dùng và lưu chi tiết kỹ thuật ở log có kiểm soát.

## 12. Logging, monitoring và dữ liệu cá nhân

### 12.1. Sự kiện nên ghi

- Endpoint, method và request/correlation ID.
- Actor, client và tenant đã xác minh.
- Kết quả validation theo field hoặc rule ID.
- Quyết định authorization.
- Kết quả nghiệp vụ như accepted, rejected hoặc duplicate.
- Loại lỗi parser hoặc downstream service.
- Số byte, số trường hoặc số phần tử ở mức cần thiết.
- Dấu hiệu rate limit, automation hoặc input bất thường.

Không mặc định ghi toàn bộ request body. Form có thể chứa password, OTP, token, dữ liệu cá nhân, thông tin thanh toán hoặc tài liệu nhạy cảm.

### 12.2. Redaction và retention

- Che hoặc loại bỏ password, token, secret và mã xác thực.
- Giảm dữ liệu cá nhân trong log.
- Giới hạn quyền truy cập log.
- Đặt retention theo mục đích và chính sách.
- Bảo vệ log khỏi sửa hoặc xóa trái phép.
- Dùng identifier/correlation ID thay vì sao chép payload nhạy cảm.

### 12.3. Dấu hiệu cần cảnh báo

- Tăng đột biến validation failure hoặc parser error.
- Nhiều request có duplicate parameter hoặc schema bất thường.
- Một principal liên tục sửa field ngoài allowlist.
- Giá trị amount, quantity hoặc discount vượt ngưỡng.
- Nhiều lần thử enumeration hoặc brute force.
- Request tạo query/processing time bất thường.
- Form URL import cố truy cập destination không được phép.
- Một tenant tạo lượng lớn tài nguyên hoặc request đắt.

## 13. Kiểm thử form input có phạm vi

Kiểm thử cần xác định rõ ứng dụng, endpoint, môi trường, tài khoản thử nghiệm, trường dữ liệu, giới hạn và dữ liệu được phép sử dụng. Không thử payload trên hệ thống hoặc dữ liệu ngoài phạm vi phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Type validation | Gửi chuỗi vào trường số hoặc kiểu sai | Bị từ chối có kiểm soát |
| Boundary | Giá trị min/max, rỗng, quá dài, số âm | Đúng quy tắc đã định |
| Unicode | Ký tự kết hợp, IDN, ký tự nhìn giống nhau | Chuẩn hóa và so sánh nhất quán |
| Duplicate parameters | Gửi một trường đơn trị nhiều lần | Bị từ chối hoặc xử lý theo hợp đồng rõ |
| Nested input | Object quá sâu hoặc quá nhiều phần tử | Bị giới hạn an toàn |
| Mass assignment | Gửi thêm role, owner ID hoặc trạng thái | Trường không được phép bị bỏ qua/từ chối |
| Parameter tampering | Sửa giá, tổng tiền hoặc tenant ID | Server tính lại và kiểm tra quyền |
| SQL injection | Input đi vào filter/search | Query parameterized, không đổi cấu trúc ngoài ý muốn |
| XSS | Nội dung được lưu và render | Output được encode/sanitize theo ngữ cảnh |
| CSRF | Request cookie-auth từ origin khác | Không thay đổi trạng thái trái phép |
| SSRF | URL tới host/địa chỉ không được phép | Server không truy cập destination bị chặn |
| ReDoS/resource | Chuỗi dài hoặc cấu trúc phức tạp | Timeout và resource limit hoạt động |
| Business logic | Coupon, quantity, trạng thái hoặc retry | Quy tắc được thực thi nguyên tử |
| Error handling | Parser hoặc downstream lỗi | Không lộ stack trace, secret hoặc dữ liệu khác |
| Logging | Input chứa token hoặc PII | Dữ liệu nhạy cảm được redacted |

### 13.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm trường hoặc thay schema.
- Thay parser, framework hoặc thư viện validation.
- Thay đổi query, template hoặc hệ thống downstream.
- Thêm filter, sort, URL import hoặc webhook destination.
- Thay đổi quyền object, tenant hoặc role mapping.
- Thay đổi giới hạn body, field length hoặc rate limit.
- Thay đổi cách log, redaction hoặc error response.

Mỗi phát hiện cần liên kết endpoint, field, actor, rule, bằng chứng, owner và kết quả xác minh lại.

## 14. Ví dụ: form cập nhật thông tin khách hàng

Giả sử một ứng dụng cho phép người dùng cập nhật tên hiển thị, số điện thoại và địa chỉ liên hệ. Client gửi JSON tới API hồ sơ.

### 14.1. Hợp đồng input

Các trường được phép:

- display_name: chuỗi có giới hạn độ dài.
- phone: chuỗi theo định dạng được hỗ trợ.
- contact_address: object có schema rõ.
- locale: một giá trị trong danh sách hỗ trợ.

Các trường không được client sửa qua endpoint này:

- user_id.
- tenant_id.
- role.
- account_status.
- email_verified.
- created_at.
- internal_risk_score.

Server lấy user và tenant từ identity context đã xác thực, kiểm tra quyền cập nhật hồ sơ và chỉ bind các trường cho phép.

### 14.2. Luồng xử lý

1. Xác thực token/session.
2. Xác định subject và tenant từ context server-side.
3. Parse JSON với giới hạn kích thước, độ sâu và content type.
4. Kiểm tra schema và từ chối thuộc tính không được hỗ trợ theo hợp đồng.
5. Chuẩn hóa trường được phép.
6. Kiểm tra quy tắc nghiệp vụ và authorization trên hồ sơ.
7. Cập nhật trong transaction phù hợp.
8. Ghi audit event với actor, field thay đổi và correlation ID.
9. Render dữ liệu đã lưu bằng output encoding phù hợp.

### 14.3. Các tình huống cần ngăn chặn

- Client gửi tenant ID của tổ chức khác.
- Client thêm role hoặc account_status vào JSON.
- display_name chứa nội dung có thể gây XSS khi render.
- phone có định dạng không được hỗ trợ.
- Hai request cập nhật đồng thời ghi đè dữ liệu.
- Request lặp tạo nhiều audit event hoặc kích hoạt workflow lặp.
- Error response trả chi tiết database hoặc dữ liệu nội bộ.

### 14.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Edge/API | TLS, content type, body size và rate limit |
| Parser | Schema, depth, duplicate key và type |
| Identity | Subject/tenant từ context đã xác minh |
| Authorization | Object-level permission |
| Domain logic | Allowlisted fields, business rules, transaction |
| Data access | Parameterized query và least privilege |
| Output | Contextual encoding |
| Operations | Audit, redaction, alert và incident response |

## 15. Sai lầm thường gặp

- **Chỉ validate ở frontend:** request có thể được tạo hoặc sửa ngoài giao diện.
- **Tin hidden field:** client có thể thay user ID, price, role hoặc trạng thái.
- **Dùng blacklist ký tự:** không thể bao phủ mọi cách mã hóa và ngữ cảnh injection.
- **Coi validation là output encoding:** dữ liệu hợp lệ vẫn có thể gây XSS khi render.
- **Bind trực tiếp request vào domain model:** dễ tạo mass assignment.
- **Không kiểm tra object authorization:** ID đúng định dạng vẫn có thể thuộc người khác.
- **Parse request không giới hạn:** nested object, body lớn hoặc regex phức tạp gây DoS.
- **Decode nhiều lần:** gateway và backend có thể nhìn thấy giá trị khác nhau.
- **Ghép input vào SQL hoặc shell:** biến dữ liệu thành cú pháp thực thi.
- **Tin Content-Type hoặc schema client khai báo:** metadata không chứng minh nội dung.
- **Không xử lý duplicate parameter:** proxy và backend có thể diễn giải khác nhau.
- **Dùng CORS thay cho CSRF protection:** hai cơ chế giải quyết vấn đề khác nhau.
- **Trả lỗi quá chi tiết:** làm lộ account, cấu hình, query hoặc dữ liệu.
- **Log toàn bộ request:** có thể lưu password, OTP, token và PII.
- **Không kiểm tra race condition:** các request đồng thời có thể vượt quy tắc nghiệp vụ.

## 16. Checklist rà soát Form input

- [ ] Mỗi form và endpoint có owner, mục đích và schema rõ.
- [ ] Tất cả input từ client được xem là không đáng tin.
- [ ] Validation server-side kiểm tra kiểu, cú pháp, ngữ nghĩa và quy tắc nghiệp vụ.
- [ ] Allowlist được dùng cho enum, field, sort, filter và destination.
- [ ] Authorization được kiểm tra riêng theo principal, tenant và object.
- [ ] Hidden field và giá trị client không được dùng làm nguồn sự thật cho quyền hoặc giá.
- [ ] Request DTO/schema giới hạn thuộc tính; không bind trực tiếp vào model nhạy cảm.
- [ ] Canonicalization, Unicode và URL decoding nhất quán giữa các lớp.
- [ ] Duplicate parameter, duplicate key và nested object có policy rõ.
- [ ] SQL query dùng parameter binding; identifier động dùng allowlist.
- [ ] Output được encode theo ngữ cảnh; rich text được sanitize theo allowlist.
- [ ] Lệnh hệ điều hành không được tạo bằng nối chuỗi từ input.
- [ ] URL do người dùng nhập có SSRF controls nếu server truy cập URL đó.
- [ ] CSRF được xử lý cho form dựa trên cookie authentication.
- [ ] Body size, field length, depth, array count, timeout và rate được giới hạn.
- [ ] Business state và thao tác đồng thời được bảo vệ bằng transaction/idempotency phù hợp.
- [ ] Error response không lộ stack trace, secret hoặc dữ liệu ngoài quyền.
- [ ] Log redacts password, token, OTP và dữ liệu cá nhân không cần thiết.
- [ ] Có cảnh báo cho validation abuse, enumeration, injection signal và resource exhaustion.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Form input là điểm tiếp nhận dữ liệu không đáng tin và có thể ảnh hưởng tới database, template, dịch vụ tích hợp, quyền truy cập và quy tắc nghiệp vụ. Bảo vệ form cần validation server-side, canonicalization nhất quán, authorization theo object, parameterization, output encoding, giới hạn tài nguyên và kiểm soát hành vi nghiệp vụ. Dữ liệu cần được xử lý theo đúng ngữ cảnh sử dụng và không được biến thành cú pháp thực thi ngoài ý muốn. Khi schema, trust boundary, logging và kiểm thử được duy trì theo từng endpoint, tổ chức có thể giảm injection, XSS, CSRF, parameter tampering và các hình thức lạm dụng input khác.

