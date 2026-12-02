# Server-side template surface

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của server-side template engine và xác định nơi template được biên dịch, nạp và render.
- Phân biệt server-side template injection (SSTI) với cross-site scripting (XSS) và các lỗi injection khác.
- Nhận diện nguồn template, dữ liệu đầu vào, trust boundary, loader, helper và plugin làm tăng attack surface.
- Phân tích nguyên nhân khiến dữ liệu không tin cậy bị diễn giải như cú pháp template hoặc expression.
- Thiết kế cách render an toàn bằng template cố định, dữ liệu tách biệt, auto-escaping và quyền tối thiểu.
- Hạn chế rủi ro từ sandbox escape, template loader, include, helper có side effect và cấu hình engine quá rộng.
- Kiểm soát tài nguyên, cache, lỗi và log trong vòng đời template.
- Kiểm thử server-side template surface trong phạm vi được phê duyệt và theo dõi thay đổi.

## 1. Server-side template surface là gì?

**Server-side template engine** là thành phần dùng mẫu (template) để tạo nội dung ở phía máy chủ. Ứng dụng thường kết hợp template với dữ liệu để tạo HTML, email, tài liệu, báo cáo, nội dung thông báo hoặc cấu hình.

Ví dụ, một ứng dụng có template email cố định với các biến như tên người nhận, mã đơn hàng và đường dẫn hỗ trợ. Khi gửi email, backend cung cấp dữ liệu vào template rồi render thành nội dung cuối cùng.

**Server-side template surface** là tập hợp các điểm mà qua đó template, dữ liệu, biểu thức, helper, plugin hoặc cấu hình template có thể được tạo, thay đổi, nạp và thực thi. Bề mặt này bao gồm cả endpoint quản trị template, tính năng tùy biến nội dung, file loader, thư mục template, cache, pipeline biên dịch và các thành phần gọi hàm trong lúc render.

Rủi ro nổi bật là **Server-Side Template Injection (SSTI)**: dữ liệu do người dùng hoặc nguồn không tin cậy kiểm soát bị đưa vào vị trí được template engine diễn giải như cú pháp template. Tùy engine, cấu hình và quyền của process, SSTI có thể làm lộ dữ liệu, truy cập đối tượng ngoài dự kiến, đọc tệp, gọi dịch vụ hoặc dẫn tới thực thi mã.

Không phải mọi trường hợp dùng dữ liệu trong template đều là SSTI. Khi template là tài nguyên cố định và dữ liệu được truyền vào như giá trị, engine có thể xử lý chúng theo ngữ cảnh dữ liệu. Rủi ro xuất hiện khi dữ liệu được biến thành template source, expression, tên template hoặc chỉ thị điều khiển mà không có ranh giới tin cậy phù hợp.

### 1.1. Vì sao template engine có thể nhạy cảm?

Template engine có thể hỗ trợ nhiều khả năng để phục vụ nhu cầu trình bày:

- Thay thế biến và truy cập thuộc tính.
- Điều kiện, vòng lặp và phép toán.
- Include, import, kế thừa template và macro.
- Filter, helper, function hoặc extension.
- Truy cập một phần context hoặc object do ứng dụng truyền vào.
- Nạp template từ filesystem, database, package hoặc dịch vụ từ xa.
- Biên dịch và cache template để tăng hiệu năng.

Một số engine chỉ cung cấp biểu thức giới hạn; một số cho phép gọi method, truy cập object hoặc mở rộng bằng code. Nếu template không đáng tin có thể sử dụng các khả năng mạnh này, hậu quả có thể vượt khỏi việc hiển thị sai nội dung.

### 1.2. Những nơi thường có template

- Trang web render ở server.
- Email giao dịch và email marketing.
- Báo cáo PDF, hóa đơn, nhãn hoặc tài liệu.
- Trang quản trị cho phép chỉnh sửa mẫu.
- Hệ thống CMS, portal và nền tảng low-code.
- Template thông báo, webhook hoặc message.
- Tệp cấu hình được sinh động.
- Template do khách hàng, đối tác hoặc tenant cung cấp.
- Plugin, extension và hệ thống theme.

Không chỉ HTML template mới cần bảo vệ. Template email, PDF hoặc báo cáo cũng có thể truy cập dữ liệu nhạy cảm hoặc gọi helper có quyền cao.

## 2. Các thành phần và ranh giới tin cậy

Một luồng render thường đi qua nhiều thành phần:

~~~text
Request / Admin / Content source
              |
              v
       Template selection
              |
              v
        Template loader
              |
              v
       Template source
              |
              v
        Compile / cache
              |
              v
       Render + context data
              |
              v
       Helpers / filters
              |
              v
       Output encoding
              |
              v
       HTML / email / document
~~~

Các ranh giới cần xác định:

1. Người dùng hoặc tenant gửi nội dung vào ứng dụng.
2. Backend chọn template hoặc template version.
3. Loader đọc template từ filesystem, database, object storage hoặc package.
4. Engine biên dịch template thành cấu trúc thực thi.
5. Engine render với context chứa dữ liệu và object.
6. Helper hoặc plugin thực hiện thao tác phụ.
7. Output được gửi tới browser, email provider, document renderer hoặc dịch vụ khác.

Ở mỗi ranh giới, xác định ai có quyền ghi template, ai có quyền chọn template, dữ liệu nào được đưa vào context và helper nào có thể được gọi. Một template được lưu trong database không tự động đáng tin nếu user hoặc tenant có quyền chỉnh sửa nó.

### 2.1. Actor và nguồn template

| Actor / nguồn | Ví dụ | Điều cần xác minh |
|---|---|---|
| Developer / release pipeline | Template đi cùng mã nguồn | Review, code ownership và quy trình phát hành |
| Administrator | Chỉnh sửa email hoặc trang nội dung | Role, phê duyệt, audit và rollback |
| Tenant / customer | Tùy biến branding hoặc thông báo | Cô lập tenant, khả năng template và giới hạn helper |
| Content editor | CMS hoặc công cụ marketing | Quyền chỉnh sửa và phân quyền xuất bản |
| External integration | Template hoặc theme do đối tác gửi | Nguồn, chữ ký, phiên bản và sandbox |
| Runtime data | Tên, mô tả, comment hoặc field do user nhập | Luôn được coi là dữ liệu, không phải template source |

### 2.2. Tài sản cần bảo vệ

- Template source và phiên bản đã biên dịch.
- Dữ liệu trong render context.
- Secret, credential và thông tin cấu hình của ứng dụng.
- Filesystem, database, object storage và network mà process có thể truy cập.
- Helper, plugin, extension và thư viện template.
- Nội dung đầu ra và danh tính người nhận.
- Quyền quản trị template và quyền xuất bản.
- Cache, log, audit trail và bằng chứng thay đổi.

## 3. Phân biệt SSTI với XSS

SSTI và XSS có thể cùng xuất hiện trong một luồng render nhưng xảy ra ở những giai đoạn khác nhau.

| Khái niệm | Xảy ra ở đâu? | Vấn đề chính | Tác động có thể có |
|---|---|---|---|
| SSTI | Phía server, khi template source hoặc expression bị điều khiển bởi input không tin cậy | Input bị template engine diễn giải như chỉ thị | Lộ dữ liệu server, truy cập object, gọi helper hoặc RCE tùy engine |
| XSS | Trình duyệt, khi output được diễn giải thành script hoặc nội dung chủ động | Output không được encode/sanitize đúng ngữ cảnh | Script chạy trong origin của ứng dụng |
| HTML injection | Output HTML bị thay đổi ngoài ý muốn | Nội dung được diễn giải thành markup | Thay đổi giao diện, phishing hoặc hỗ trợ XSS |
| Command injection | Phía server, tại shell hoặc command interpreter | Input trở thành cú pháp lệnh | Thực thi lệnh với quyền process |

Một ứng dụng có thể không mắc SSTI nhưng vẫn mắc XSS nếu dữ liệu được render không encode đúng. Ngược lại, template engine có thể xử lý template source không an toàn trước khi tạo HTML, ngay cả khi output cuối cùng được encode.

Auto-escaping thường giúp giảm XSS trong các context được hỗ trợ. Nó không ngăn SSTI nếu input đã bị đưa vào template source và được đánh giá như biểu thức.

## 4. Nguyên nhân thường dẫn tới SSTI

### 4.1. Nối input vào template source

Một lỗi thiết kế phổ biến là tạo template mới bằng cách nối chuỗi do người dùng gửi rồi yêu cầu engine biên dịch hoặc render chuỗi đó. Khi đó input không còn là dữ liệu thông thường; nó có thể được phân tích như cú pháp template.

Mẫu an toàn là dùng template cố định và truyền dữ liệu qua context. Không biên dịch lại nội dung người dùng như template trừ khi sản phẩm thực sự cần chức năng đó và có một mô hình sandbox riêng được thiết kế, đánh giá và vận hành.

### 4.2. Cho phép expression do người dùng cung cấp

Một số tính năng cho phép người dùng viết biểu thức, công thức hoặc điều kiện hiển thị. Nếu biểu thức được đưa trực tiếp vào expression evaluator có quyền truy cập object hoặc method của ứng dụng, người dùng có thể vượt khỏi mục đích tính toán ban đầu.

Nếu cần biểu thức tùy biến, dùng ngôn ngữ biểu thức có grammar nhỏ, parser riêng, allowlist toán tử và hàm thuần. Không dùng template engine đầy đủ hoặc ngôn ngữ lập trình tổng quát chỉ để tính một vài điều kiện.

### 4.3. Chọn template bằng tên do client kiểm soát

Một request có thể gửi template name, theme hoặc locale. Nếu backend ghép tên đó vào đường dẫn loader hoặc cho phép chọn template bất kỳ, có thể phát sinh truy cập template ngoài phạm vi, path traversal hoặc sử dụng template quản trị.

Dùng ID template được server ánh xạ qua danh sách cho phép. Kiểm tra quyền truy cập theo tenant và chức năng; không lấy đường dẫn filesystem trực tiếp từ request.

### 4.4. Helper và object có quyền quá rộng

Template có thể truy cập object được đưa vào context hoặc gọi helper. Nếu context chứa service container, request object, filesystem, database session, process environment hoặc object quản trị, template có thể tiếp cận quyền không cần thiết.

Chỉ truyền dữ liệu đã chọn lọc và helper thuần phục vụ trình bày. Không truyền object có quyền rộng hoặc chứa secret vào context template.

### 4.5. Template được chỉnh sửa bởi nhiều vai trò

Một trang quản trị cho phép biên tập email có thể được dùng bởi nhân viên marketing, support hoặc tenant admin. Nếu mọi vai trò đều có thể chỉnh sửa template có cùng khả năng thực thi, quyền biên tập nội dung có thể trở thành quyền tác động tới server.

Tách quyền chỉnh sửa nội dung khỏi quyền xuất bản template có logic động. Với nội dung tùy biến, ưu tiên các trường văn bản, theme và component được định nghĩa sẵn.

## 5. Template engine và mức độ khả năng

Các engine khác nhau về cú pháp, sandbox, loader, cách truy cập object và helper. Không được suy luận cấu hình an toàn chỉ từ tên engine.

| Engine / hệ sinh thái | Use case thường gặp | Điểm cần rà soát |
|---|---|---|
| Jinja2 | Python web, email và báo cáo | Autoescape, sandbox, globals, filters, loader và object trong context |
| Twig | PHP web application | Sandbox policy, functions, filters, extensions và template loader |
| FreeMarker | Java application | Object wrapper, exposed methods, template configuration và trusted template source |
| Velocity | Java application | Context objects, tools, directives và resource loader |
| Thymeleaf | Java/Spring web | Expression evaluation, dialect, preprocessing và object context |
| Handlebars | JavaScript server rendering | Helpers, partials, context lookup và HTML escaping |
| Liquid | CMS, commerce và theme | Filter, tag, custom extension và giới hạn sandbox theo triển khai |

Bảng này là định hướng rà soát. Phiên bản, extension và cấu hình thực tế quyết định khả năng và rủi ro. Cần đọc tài liệu bảo mật của engine đang dùng và kiểm tra cấu hình trong ứng dụng.

### 5.1. Kiểm kê khả năng engine

Ghi nhận:

- Engine và phiên bản.
- Cấu hình autoescape và escaping strategy.
- Loader được bật và các thư mục/nguồn có thể đọc.
- Globals, filters, functions, helpers, extensions và custom tags.
- Quyền truy cập object và method.
- Chế độ sandbox hoặc restricted execution.
- Cách compile và cache.
- Quyền filesystem, network và environment của process render.

## 6. Thiết kế template cố định và tách dữ liệu

Biện pháp ưu tiên là giữ template source trong nguồn được kiểm soát và truyền input dưới dạng data.

### 6.1. Mẫu an toàn

Ví dụ giả mã:

~~~python
# Template được đóng gói và review cùng ứng dụng.
template = environment.get_template("account-notice.html")

# Giá trị người dùng được truyền như dữ liệu.
output = template.render(
    display_name=validated_display_name,
    account_reference=account_reference
)
~~~

Template được chọn từ nguồn cố định; dữ liệu được truyền qua context. Engine có thể encode giá trị theo context đầu ra nếu cấu hình autoescape đúng.

### 6.2. Mẫu cần tránh

~~~python
# Không dùng nội dung người dùng làm template source.
output = environment.from_string(user_supplied_content).render()
~~~

Ví dụ này minh họa ranh giới không an toàn: dữ liệu do user kiểm soát bị biên dịch như template. Nếu chức năng cần cho phép người dùng tạo mẫu, phải dùng thiết kế riêng với khả năng biểu đạt hạn chế và cách ly mạnh, không dùng mặc định quyền của ứng dụng.

### 6.3. Data transfer object cho template

Tạo view model hoặc DTO chỉ chứa các trường trình bày:

- Tên hiển thị đã kiểm tra.
- Mã tham chiếu không nhạy cảm.
- Ngày tháng đã định dạng.
- Trạng thái đã ánh xạ sang enum hiển thị.
- URL nội bộ đã được server tạo và kiểm tra.

Không truyền domain entity đầy đủ, request object, database session, service locator, filesystem handle, secret hoặc object có method tạo side effect.

### 6.4. Tách dữ liệu khỏi logic

Nếu người dùng cần tùy biến nội dung, cho phép thay đổi phần văn bản hoặc chọn component có sẵn. Giữ điều kiện, quyền, truy vấn và thao tác hệ thống trong code server đã review.

Một template có thể được tùy biến về màu sắc, logo, tiêu đề hoặc đoạn văn bản mà không cần quyền gọi hàm hoặc truy cập object. Thiết kế sản phẩm nên giới hạn nhu cầu thay đổi template source tùy ý.

## 7. Output encoding và auto-escaping

Template engine thường hỗ trợ auto-escaping, nhưng cơ chế này phụ thuộc loại template và context.

### 7.1. HTML text và attribute

Khi hiển thị dữ liệu trong HTML text hoặc attribute, cần dùng escaping phù hợp. Không tắt autoescape toàn cục chỉ để hiển thị một trường đặc biệt. Nếu cần rich text, sanitize bằng thư viện chuyên dụng với allowlist tag và attribute.

### 7.2. JavaScript và CSS context

HTML escaping không bảo vệ mọi ngữ cảnh. Dữ liệu chèn vào JavaScript, CSS hoặc URL cần cách xử lý tương ứng. Tốt nhất tránh nhúng dữ liệu động vào inline script hoặc style; dùng JSON serialization an toàn và thuộc tính DOM phù hợp.

### 7.3. URL context

Nếu template tạo link, URL cần được kiểm tra scheme, host và mục đích. Encode URL không ngăn một scheme nguy hiểm hoặc redirect tới host ngoài dự kiến. Dùng URL do server tạo hoặc allowlist destination.

### 7.4. Email và tài liệu

Email HTML cũng có thể chứa HTML injection hoặc nội dung giả mạo. PDF renderer hoặc document engine có thể hỗ trợ link, ảnh hoặc tải tài nguyên ngoài. Cần kiểm soát URL, remote resource và quyền của renderer.

### 7.5. Autoescape không chống SSTI

Autoescape thường tác động tới cách dữ liệu được ghi vào output. Nếu input đã trở thành template source, engine có thể đánh giá biểu thức trước khi output encoding diễn ra. Vì vậy, cần ngăn việc biên dịch input không tin cậy và cấu hình engine an toàn ngay từ đầu.

## 8. Sandbox và giới hạn khả năng thực thi

Một số engine có chế độ sandbox hoặc restricted environment để cho phép template không tin cậy thực hiện một tập thao tác hạn chế.

Sandbox có thể giới hạn object, attribute, method, filter hoặc function. Tuy nhiên, sandbox không phải ranh giới bảo mật tuyệt đối.

### 8.1. Giới hạn của sandbox

- Sandbox có thể có lỗi hoặc bypass trong một phiên bản cụ thể.
- Custom helper hoặc extension có thể vô tình mở quyền.
- Object được truyền vào có thể cung cấp đường truy cập gián tiếp.
- Parser hoặc compiler có thể có lỗ hổng riêng.
- Tài nguyên không giới hạn vẫn có thể bị lạm dụng để DoS.
- Sandbox có thể không kiểm soát mọi hành vi của process hoặc thư viện bên ngoài.

### 8.2. Nguyên tắc sandbox an toàn

Nếu bắt buộc phải render template do người dùng kiểm soát:

- Dùng chế độ sandbox được nhà cung cấp hỗ trợ và duy trì.
- Tạo allowlist rõ cho biến, filter, helper và phép toán.
- Không cung cấp object có method hoặc quyền hệ thống.
- Chạy render trong process/container riêng với quyền tối thiểu.
- Giới hạn CPU, memory, thời gian, số vòng lặp và output size.
- Chặn egress network và truy cập filesystem không cần thiết.
- Không dùng secret hoặc credential của ứng dụng trong môi trường render.
- Giữ template theo tenant và ngăn truy cập chéo.
- Review thay đổi sandbox policy và kiểm thử sau mỗi lần nâng cấp.

### 8.3. Khi sandbox không phù hợp

Nếu tính năng chỉ cần placeholder, conditional đơn giản hoặc định dạng văn bản, hãy dùng format dữ liệu hạn chế thay vì template engine đầy đủ. Ví dụ, định nghĩa các token placeholder cố định và thay thế bằng dữ liệu đã kiểm tra; nếu cần điều kiện, dùng grammar nhỏ và parser có giới hạn.

## 9. Template loader, include và path handling

Template loader quyết định engine lấy template từ đâu. Loader có thể đọc package, filesystem, database, object storage hoặc nguồn tùy chỉnh.

### 9.1. Loader từ filesystem

Nếu template name được tạo từ input, có thể phát sinh path traversal hoặc đọc template ngoài thư mục dự kiến. Không nối chuỗi request vào filesystem path.

- Ánh xạ template ID qua registry do server quản lý.
- Dùng root directory cố định và kiểm tra canonical path.
- Từ chối path tuyệt đối, separator hoặc thành phần traversal.
- Không cho tenant đọc template của tenant khác.
- Giới hạn thư mục loader chỉ chứa template đã được review.
- Process render chỉ có quyền đọc các file cần thiết.

### 9.2. Include, import và inheritance

Template có thể include hoặc kế thừa template khác. Nếu tên template con có thể bị điều khiển, người dùng có thể làm engine nạp tài nguyên ngoài dự kiến hoặc vượt qua phân vùng tenant.

Dùng danh sách template được phép, kiểm tra quyền theo namespace và giới hạn độ sâu include. Không cho phép include URL tùy ý hoặc template từ thư mục có nội dung do user upload.

### 9.3. Loader từ database hoặc object storage

Một template nằm trong database vẫn cần quyền ghi và quy trình review. Xác định ai có thể sửa bản ghi, cách publish version và cách rollback. Với object storage, dùng bucket riêng, ACL chặt, versioning và audit.

Không cho phép mọi user ghi vào bucket mà runtime loader tin cậy. Tách vùng draft do user chỉnh sửa khỏi vùng published mà renderer được phép đọc.

### 9.4. Template name và tenant isolation

Template ID nên được xác định trong phạm vi tenant. Khi truy xuất, server kiểm tra tenant context và owner. Không chỉ dựa vào ID khó đoán. Không dùng một loader global có thể tìm template theo tên mà không kiểm tra tenant.

## 10. Helper, filter, function và plugin

Helper giúp template định dạng ngày, tiền tệ, URL hoặc nội dung. Nhưng mỗi helper mở thêm khả năng mà template có thể sử dụng.

### 10.1. Ưu tiên helper thuần

Helper an toàn nên nhận dữ liệu và trả kết quả, không thực hiện side effect. Ví dụ định dạng ngày hoặc đổi số thành chuỗi theo locale.

Tránh đưa vào template helper có thể:

- Đọc hoặc ghi file.
- Gọi database tùy ý.
- Gửi HTTP request.
- Đọc environment hoặc secret.
- Thực thi command hoặc script.
- Thay đổi quyền hoặc trạng thái nghiệp vụ.
- Truy cập service container hoặc object quản trị.

### 10.2. Allowlist và review

- Chỉ đăng ký helper cần thiết cho từng template group.
- Kiểm tra kiểu và giới hạn đối số.
- Tách helper dành cho template tin cậy và template do user tùy biến.
- Review extension/plugin như code ứng dụng.
- Ghi nhận phiên bản và owner.
- Không cho template tự tải plugin hoặc package từ Internet.
- Kiểm tra side effect và quyền của helper khi thay đổi.

### 10.3. Context object

Không đưa toàn bộ application context vào template. Tạo view model chỉ có dữ liệu cần thiết. Nếu template engine cho phép truy cập thuộc tính hoặc method của object, kiểm tra chính xác những gì có thể truy cập và tránh object chứa quyền rộng.

## 11. Compile, cache và vòng đời template

Nhiều engine biên dịch template thành dạng trung gian hoặc lưu cache để giảm chi phí render. Cache và compile pipeline cũng là một phần của attack surface.

### 11.1. Template compilation

Compile template từ nguồn đã được xác minh và review. Nếu template có thể chỉnh sửa, dùng quy trình draft → review → publish. Không compile ngay nội dung tùy ý từ request trong process production có quyền rộng.

### 11.2. Cache isolation

Cache key cần phân biệt template ID, tenant, version và engine configuration khi phù hợp. Không dùng cache chung khiến template của tenant này được render trong context của tenant khác.

Nếu cache chứa compiled template hoặc serialized object, kiểm soát quyền ghi và nguồn dữ liệu. Cache không tự động là trusted store.

### 11.3. Invalidation và rollback

Khi template được cập nhật hoặc thu hồi, cần invalidate cache theo phiên bản. Có khả năng quay lại bản đã được review. Lưu audit gồm editor, reviewer, version, thời gian và lý do thay đổi.

### 11.4. Dependency và engine upgrade

Nâng cấp engine, extension hoặc parser có thể thay đổi cú pháp, escaping, sandbox và cách xử lý object. Kiểm thử template regression, policy và giới hạn sau khi nâng cấp. Theo dõi advisory của nhà cung cấp và dependency.

## 12. Giới hạn tài nguyên và chống template DoS

Template có thể tạo output lớn hoặc tiêu tốn CPU thông qua vòng lặp, recursion, include lồng nhau, expression phức tạp hoặc helper tốn thời gian.

Áp dụng giới hạn:

- Thời gian render tối đa.
- CPU và memory cho mỗi job.
- Kích thước output.
- Độ sâu include và inheritance.
- Số vòng lặp hoặc số phần tử được xử lý.
- Số lần gọi helper và tổng thời gian helper.
- Kích thước context và số object.
- Số lần render đồng thời theo tenant.
- Timeout cho remote resource nếu có tính năng tải nội dung.

Không cho template tự tạo vòng lặp không giới hạn hoặc recursion sâu. Nếu engine không hỗ trợ giới hạn thực thi, cân nhắc chạy render trong worker riêng có timeout cứng và giới hạn tài nguyên của hệ điều hành/container.

### 12.1. Queue và worker

Render PDF, email hàng loạt hoặc báo cáo lớn nên được thực hiện bất đồng bộ. Worker cần concurrency, retry và deadline rõ ràng. Một template gây lỗi không được tạo vòng lặp retry vô hạn hoặc chặn queue của tenant khác.

### 12.2. Remote resource

Một số renderer có thể tải ảnh, CSS, font hoặc URL được tham chiếu trong template. Điều này có thể tạo SSRF hoặc làm rò rỉ thông tin qua request ra ngoài.

Nếu không cần, tắt truy cập mạng từ renderer. Nếu cần, dùng proxy/allowlist host, chặn địa chỉ nội bộ và giới hạn response size, redirect và timeout.

## 13. Quản trị template do người dùng tùy biến

Một sản phẩm có thể cho phép tenant tùy biến email, theme hoặc nội dung trang. Cần phân biệt rõ khả năng tùy biến trình bày với khả năng thực thi logic.

### 13.1. Mức tùy biến an toàn hơn

- Chỉnh văn bản và nhãn.
- Chọn logo, màu và bố cục từ danh sách.
- Thay placeholder đã định nghĩa.
- Chọn component có sẵn.
- Sắp xếp block theo schema được hỗ trợ.

Các thao tác này có thể được biểu diễn bằng JSON schema hoặc cấu trúc nội dung giới hạn, sau đó renderer dùng template cố định để tạo output.

### 13.2. Nếu cần template source tùy ý

Nếu sản phẩm thực sự yêu cầu người dùng viết template:

- Xác định use case và mức quyền cần thiết.
- Dùng engine/sandbox dành riêng cho nội dung không tin cậy.
- Chỉ cung cấp biến và helper đã allowlist.
- Không chia sẻ process, secret hoặc filesystem với ứng dụng chính.
- Cô lập tenant và version.
- Giới hạn thời gian, memory, output và concurrency.
- Có review, preview, publish, rollback và audit.
- Có quy trình disable template khi phát hiện hành vi bất thường.

Không cho phép một tenant sửa template được dùng chung bởi tenant khác hoặc template hệ thống.

### 13.3. Review và phê duyệt

Template có thể ảnh hưởng đến email gửi khách hàng, thông báo bảo mật hoặc tài liệu pháp lý. Cần kiểm soát nội dung, recipient, link, dữ liệu hiển thị và quyền publish. Người có quyền sửa nội dung không nhất thiết có quyền xuất bản ngay lập tức.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện cần ghi

- Template ID, tenant, version và engine.
- Nguồn template và loader.
- Actor tạo, sửa, review hoặc publish.
- Thời điểm compile và render.
- Context schema hoặc danh sách trường được phép ở mức phù hợp.
- Helper/extension được gọi theo policy.
- Kết quả render, lỗi và correlation ID.
- Thời gian, CPU, memory và output size.
- Thay đổi sandbox, loader, autoescape hoặc engine config.

Không ghi toàn bộ template context nếu có thể chứa password, token, PII hoặc secret. Không ghi rendered email/document chứa dữ liệu khách hàng vào log vận hành nếu không có lý do và quyền phù hợp.

### 14.2. Dấu hiệu cần cảnh báo

- Template source mới hoặc thay đổi ngoài quy trình publish.
- Tenant cố truy cập template ID thuộc tenant khác.
- Tăng đột biến compile error hoặc render failure.
- Render time, memory hoặc output size vượt baseline.
- Helper bị gọi ngoài allowlist.
- Loader truy cập đường dẫn hoặc namespace không dự kiến.
- Renderer cố tạo kết nối mạng ngoài policy.
- Sandbox policy, autoescape hoặc extension thay đổi.
- Template gửi nội dung hoặc URL tới recipient ngoài dự kiến.

### 14.3. Ứng phó sự cố

1. Xác định template ID, version, tenant, actor và thời điểm.
2. Giữ audit log, source version, engine version và cấu hình render.
3. Disable hoặc rollback template nghi vấn.
4. Dừng job render liên quan và cách ly worker nếu có dấu hiệu compromise.
5. Xác định helper, file, network hoặc secret mà process có thể truy cập.
6. Rà soát output đã gửi, người nhận và dữ liệu có thể bị lộ.
7. Thu hồi credential nếu renderer có thể đã truy cập secret.
8. Vá engine, extension, loader hoặc context; triển khai sandbox và giới hạn cần thiết.
9. Kiểm thử lại bằng template thử nghiệm vô hại và xác minh bản cũ không còn được dùng.

Nếu có dấu hiệu thực thi mã hoặc truy cập hệ thống, xử lý như sự cố xâm nhập workload, bao gồm đánh giá credential, filesystem, network và các dịch vụ liên quan.

## 15. Kiểm thử server-side template surface có phạm vi

Kiểm thử phải xác định rõ ứng dụng, endpoint, template group, engine, tenant, role và môi trường. Chỉ dùng template thử nghiệm vô hại, dữ liệu giả và helper không có side effect. Không thử sandbox escape hoặc thực thi lệnh trên hệ thống ngoài phạm vi.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Source separation | Input người dùng được truyền vào template như data hay source? | Input không được biên dịch thành template |
| Template selection | Client yêu cầu template ID không thuộc tenant | Bị từ chối |
| Expression | Template user-controlled có thể truy cập object/method ngoài allowlist? | Bị giới hạn theo policy |
| Autoescape | Dữ liệu được render trong HTML context | Được encode đúng ngữ cảnh |
| URL handling | Template tạo link hoặc tham chiếu tài nguyên | Scheme/host theo allowlist |
| Loader | Template name có thể truy cập file hoặc namespace ngoài? | Chỉ nạp template được phép |
| Include/import | Template có thể include tài nguyên ngoài phạm vi? | Bị giới hạn |
| Helpers | Template gọi helper có side effect hoặc quyền rộng? | Không có helper ngoài allowlist |
| Sandbox | Restricted environment có đúng policy? | Không truy cập object hoặc capability bị cấm |
| Tenant isolation | Tenant này đọc hoặc render template của tenant khác? | Bị từ chối |
| Cache | Compiled template có bị dùng chéo tenant/version? | Cache key và invalidation đúng |
| Resource limits | Template tạo output lớn hoặc render lâu | Bị giới hạn, worker vẫn phục hồi |
| Remote resource | Renderer truy cập URL không được phép | Bị chặn theo egress policy |
| Error handling | Template lỗi hoặc không hợp lệ | Không lộ stack trace, path hoặc secret |
| Logging | Template/context chứa PII hoặc secret | Không ghi raw data nhạy cảm |
| Change control | Template publish hoặc engine config thay đổi | Có owner, review và audit |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm template engine, loader hoặc extension.
- Cho phép tenant hoặc người dùng chỉnh sửa template.
- Thêm helper, filter, function hoặc object vào context.
- Thay đổi autoescape, sandbox hoặc expression policy.
- Thay đổi filesystem, storage hoặc template namespace.
- Thay đổi cache, compile pipeline hoặc engine version.
- Thêm tính năng preview, PDF, email hoặc remote resource.
- Thay đổi quyền editor, reviewer hoặc publisher.

Mỗi phát hiện cần liên kết template, engine/version, tenant, nguồn, helper/loader, bằng chứng, owner và kết quả xác minh lại.

## 16. Ví dụ: email template cho nhiều tenant

Giả sử một nền tảng SaaS cho phép mỗi tenant tùy chỉnh email thông báo đơn hàng. Nền tảng có các biến như tên người nhận, mã đơn hàng và trạng thái giao hàng.

### 16.1. Thiết kế

- Template nền được đóng gói cùng ứng dụng và review trong quy trình release.
- Tenant chỉ thay văn bản, logo, màu và thứ tự các block được hỗ trợ.
- Dữ liệu đơn hàng được đưa vào view model chỉ có các trường cần hiển thị.
- Không truyền database session, request object, secret hoặc service container vào template.
- URL hỗ trợ và link theo dõi do server tạo.
- HTML output được escape theo context.
- Template draft được lưu riêng; chỉ bản đã review mới được publish.

### 16.2. Luồng render

1. Backend xác định tenant từ danh tính và object context đã xác minh.
2. Lấy template version đã publish của tenant.
3. Xác minh template thuộc namespace tenant đó.
4. Tạo view model từ dữ liệu nghiệp vụ có thẩm quyền.
5. Render bằng engine và helper allowlist.
6. Giới hạn thời gian và kích thước output.
7. Kiểm tra nội dung và recipient theo policy.
8. Gửi email qua provider.
9. Ghi audit event với template version và correlation ID.

### 16.3. Rủi ro cần ngăn

- Tenant sửa template source để truy cập object hoặc helper nội bộ.
- Tenant chọn template ID của tenant khác.
- Template tạo link tới host giả mạo.
- Template output chứa nội dung HTML không được escape.
- Renderer tải remote image từ địa chỉ nội bộ.
- Cache dùng nhầm compiled template giữa hai tenant.
- Template lỗi làm worker retry liên tục hoặc tạo output quá lớn.

### 16.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Template authoring | Component/schema giới hạn, draft/review/publish |
| Tenant boundary | Template ID và cache namespace theo tenant |
| Context | View model tối thiểu, không có object quyền cao |
| Engine | Phiên bản được duy trì, autoescape và helper allowlist |
| Loader | Chỉ đọc template đã publish trong namespace được phép |
| Runtime | Timeout, memory, output limit và egress restriction |
| Delivery | Recipient và URL được kiểm tra |
| Operations | Audit, alert, rollback và incident response |

## 17. Sai lầm thường gặp

- **Nối input vào template source:** biến dữ liệu thành cú pháp được engine đánh giá.
- **Cho rằng autoescape ngăn SSTI:** autoescape xử lý output, không ngăn source injection.
- **Tin template trong database:** quyền ghi database có thể cho phép thay template được runtime tin cậy.
- **Đưa toàn bộ application object vào context:** mở quyền truy cập tới service, file, database hoặc secret.
- **Tin sandbox tuyệt đối:** sandbox có thể có lỗi, helper quá rộng hoặc giới hạn tài nguyên không đầy đủ.
- **Cho client chọn đường dẫn template:** tạo nguy cơ path traversal và truy cập template ngoài phạm vi.
- **Không kiểm soát include/import:** template có thể nạp nội dung không được phép.
- **Đăng ký helper có side effect:** template có thể kích hoạt hành động ngoài mục đích trình bày.
- **Dùng cache chung không phân tenant/version:** gây rò rỉ hoặc sử dụng nhầm template.
- **Không giới hạn render:** template có thể làm cạn CPU, memory hoặc queue.
- **Cho renderer truy cập Internet tùy ý:** tạo SSRF hoặc rò rỉ dữ liệu qua remote resource.
- **Chỉ kiểm thử HTML:** bỏ quên email, PDF, báo cáo và nội dung do tenant tùy biến.
- **Không audit publish:** khó xác định ai đã thay đổi template và nội dung nào đã được gửi.

## 18. Checklist rà soát Server-side template surface

- [ ] Engine, phiên bản, owner và use case được kiểm kê.
- [ ] Template source được tách khỏi dữ liệu do người dùng cung cấp.
- [ ] Input không tin cậy không được biên dịch thành template source mặc định.
- [ ] Template ID và namespace được kiểm tra theo tenant và quyền.
- [ ] Loader chỉ đọc nguồn template được phê duyệt.
- [ ] Include/import và template inheritance bị giới hạn theo policy.
- [ ] Context chỉ chứa view model tối thiểu, không có secret hoặc object quyền cao.
- [ ] Helper, filter, function và extension được allowlist và review.
- [ ] Autoescape được bật và cấu hình theo output context.
- [ ] Rich text được sanitize theo allowlist nếu có hỗ trợ.
- [ ] URL và remote resource được kiểm tra; egress bị giới hạn.
- [ ] Sandbox được cấu hình và kiểm thử nếu xử lý template không tin cậy.
- [ ] Render chạy với quyền tối thiểu và không truy cập secret không cần thiết.
- [ ] Có giới hạn thời gian, CPU, memory, output, include depth và concurrency.
- [ ] Cache tách theo tenant/template version và có invalidation/rollback.
- [ ] Template có draft, review, publish và audit.
- [ ] Lỗi render không lộ stack trace, path hoặc secret.
- [ ] Log không chứa raw context hoặc dữ liệu cá nhân không cần thiết.
- [ ] Có cảnh báo cho template drift, helper bất thường, render spike và egress ngoài policy.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Server-side template surface bao gồm nguồn template, dữ liệu render, loader, helper, plugin, cache và quyền của process thực thi. SSTI xuất hiện khi dữ liệu không tin cậy bị diễn giải như template source hoặc expression; hậu quả phụ thuộc engine, cấu hình và quyền runtime. Thiết kế an toàn ưu tiên template cố định, data binding tách biệt, context tối thiểu, output encoding đúng ngữ cảnh, loader và helper allowlist, sandbox có giới hạn cùng resource isolation. Khi template được quản lý theo tenant, version, owner và quy trình publish, tổ chức có thể giảm nguy cơ lộ dữ liệu, truy cập ngoài phạm vi và thực thi hành vi không mong muốn từ template.

