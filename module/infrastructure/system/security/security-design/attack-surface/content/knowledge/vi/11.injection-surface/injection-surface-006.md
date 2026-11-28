# Template injection surface: kiểm kê và bảo vệ bề mặt template injection

**Template injection** xảy ra khi dữ liệu không đáng tin cậy bị đưa vào vị trí mà bộ máy template diễn giải như mã hoặc biểu thức của template. Thay vì chỉ hiển thị nội dung người dùng gửi, ứng dụng có thể phân tích cú pháp và đánh giá nội dung đó trong một ngữ cảnh có quyền truy cập đến dữ liệu, đối tượng hoặc chức năng của ứng dụng. Tùy engine, cấu hình và quyền của tiến trình, hậu quả có thể gồm lộ dữ liệu, đọc nội dung ngoài dự kiến, thay đổi đầu ra, truy cập đối tượng nội bộ hoặc thực thi hành động nguy hiểm.

Trong quản lý bề mặt tấn công, **template injection surface** là tập hợp các điểm nhận, lưu trữ, lựa chọn, biên dịch hoặc render template cùng dữ liệu được đưa vào quá trình đó. Bề mặt này không chỉ nằm trong trang web. Nó có thể xuất hiện ở email, báo cáo PDF, hóa đơn, thông báo, CMS, trang preview, hệ thống hỗ trợ khách hàng, theme, công cụ tự động hóa hoặc ứng dụng phía trình duyệt.

Kiểm kê cần trả lời: template đến từ đâu, ai có thể sửa nội dung, engine nào xử lý, dữ liệu nào được truyền vào context, helper/filter nào được bật, đầu ra đi đến đâu và tiến trình render có thể truy cập tài nguyên gì. Phân biệt rõ dữ liệu được render như một giá trị với nội dung được dùng làm template source; đây là ranh giới quan trọng nhất khi đánh giá rủi ro.

## 1. Template injection là gì?

Template engine giúp tách cấu trúc trình bày khỏi dữ liệu. Một template cố định có thể chứa chỗ đặt biến, điều kiện, vòng lặp hoặc thành phần dùng lại. Khi render, engine thay biến bằng dữ liệu và tạo ra HTML, văn bản, email, tài liệu hoặc định dạng khác.

Ví dụ một template email có sẵn:

```text
Xin chào {{ customer_name }},
Đơn hàng {{ order_number }} đã được tiếp nhận.
```

Ứng dụng dự kiến truyền `customer_name` và `order_number` dưới dạng dữ liệu. Nếu người dùng kiểm soát giá trị của `customer_name`, giá trị đó phải được xử lý như nội dung dữ liệu. Rủi ro xuất hiện khi ứng dụng ghép dữ liệu người dùng vào chuỗi template rồi yêu cầu engine biên dịch chuỗi mới, khiến nội dung đó được diễn giải như cú pháp template.

### 1.1. Server-side template injection (SSTI)

**SSTI** xảy ra khi dữ liệu không đáng tin cậy ảnh hưởng đến nội dung template source được xử lý ở phía máy chủ. Engine có thể đánh giá biểu thức trong tiến trình ứng dụng. Mức độ tác động phụ thuộc vào engine, sandbox, quyền truy cập của context, helper được đăng ký và quyền hệ điều hành của tiến trình render.

SSTI có thể dẫn đến:

- Tiết lộ dữ liệu được đưa vào template context hoặc đối tượng có thể truy cập.
- Truy cập thông tin cấu hình, dữ liệu nội bộ hoặc nội dung không dành cho người dùng.
- Gọi helper hoặc chức năng ngoài dự kiến.
- Tạo đầu ra sai lệch, giả mạo nội dung email hoặc báo cáo.
- Trong cấu hình nguy hiểm, thực thi thao tác với quyền của tiến trình render.

Không phải mọi SSTI đều dẫn đến thực thi lệnh hệ điều hành. Cần đánh giá khả năng thực tế dựa trên engine và quyền của nó, không suy luận mức độ nghiêm trọng chỉ từ việc một biểu thức được đánh giá.

### 1.2. Client-side template injection

**Client-side template injection** xảy ra khi dữ liệu không đáng tin cậy được đưa vào template source và biên dịch trong trình duyệt hoặc môi trường client. Một số framework hoặc thư viện template cũ có thể đánh giá biểu thức trong chuỗi template. Tùy công nghệ và ngữ cảnh, lỗi có thể dẫn đến đọc dữ liệu trên trang, thao tác DOM hoặc thực thi script.

Đây là rủi ro khác với việc hiển thị một chuỗi có ký tự đặc biệt trong giao diện. Nếu dữ liệu được gán như text node bằng API DOM an toàn, nó thường được xử lý như văn bản. Nếu dữ liệu được đưa vào hàm compile/template parser hoặc API diễn giải HTML, nó có thể trở thành cú pháp thực thi.

### 1.3. Phân biệt template injection với XSS và HTML injection

Ba khái niệm có liên quan nhưng không đồng nghĩa:

| Loại | Ranh giới bị vi phạm | Ví dụ tác động |
|---|---|---|
| Template injection | Dữ liệu không tin cậy bị diễn giải thành cú pháp template | Engine đánh giá biểu thức hoặc truy cập context ngoài dự kiến |
| Cross-site scripting (XSS) | Nội dung không tin cậy được trình duyệt diễn giải thành script | Script chạy trong origin của ứng dụng |
| HTML injection | Nội dung không tin cậy làm thay đổi cấu trúc HTML | Chèn phần tử hoặc nội dung giao diện ngoài dự kiến |

Template injection có thể tạo điều kiện dẫn đến XSS ở client hoặc lộ dữ liệu/thực thi ở server, nhưng không phải mọi trường hợp đều có cùng chuỗi tác động. Autoescape HTML giúp giảm một số nguy cơ XSS khi render giá trị, nhưng không sửa được lỗi SSTI nếu dữ liệu đã trở thành template source.

## 2. Vì sao cần kiểm kê bề mặt template?

Template thường được tạo và chỉnh sửa bởi nhiều nhóm. Developer quản lý template trong repository; marketing chỉnh sửa nội dung email; quản trị viên tùy biến trang; tenant có thể tự tạo mẫu thông báo; hệ thống hỗ trợ cho phép nhân viên thêm đoạn văn bản. Những khả năng này mở rộng số nguồn có thể ảnh hưởng đến template.

Kiểm kê giúp tổ chức:

- Tìm nơi template được tạo, lưu, chọn, biên dịch và render.
- Phân biệt template do developer quản lý với template người dùng hoặc tenant có thể chỉnh sửa.
- Xác định dữ liệu và đối tượng được đưa vào context.
- Phát hiện engine, plugin, helper hoặc extension có quyền vượt nhu cầu.
- Kiểm tra autoescape, contextual encoding và cơ chế sandbox.
- Liên kết đầu ra template với người nhận, trình duyệt, hệ thống email hoặc downstream processor.
- Ưu tiên xử lý template có thể truy cập dữ liệu nhạy cảm hoặc tạo nội dung gửi đến nhiều người.
- Theo dõi thay đổi engine, cấu hình, quyền chỉnh sửa và template source.

Một template chỉ được nhân viên nội bộ chỉnh sửa vẫn cần kiểm soát. Tài khoản biên tập có thể bị chiếm, quyền có thể được cấp quá rộng hoặc nội dung có thể được đồng bộ từ hệ thống bên ngoài. Phân loại theo nguồn và quyền thực tế thay vì chỉ dựa vào nhãn “internal”.

## 3. Các điểm vào thường gặp

Template injection surface có thể nằm trong chức năng sản phẩm, công cụ vận hành hoặc pipeline nội dung.

| Điểm vào | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Trang preview | Xem trước email, hóa đơn hoặc nội dung CMS | Dữ liệu preview có bị ghép vào template source không? |
| Custom template | Người dùng tạo mẫu email, báo cáo hoặc thông báo | Ai được chỉnh sửa và engine cho phép cú pháp nào? |
| CMS và theme | Theme, layout, snippet hoặc widget | Quyền xuất bản, include và quyền truy cập tài nguyên |
| Email notification | Tên người dùng, ghi chú, nội dung đơn hàng | Template source cố định hay được xây dựng từ dữ liệu? |
| PDF/report generator | Báo cáo, hóa đơn, phiếu giao hàng | Engine HTML/PDF và các helper được bật |
| Helpdesk/support | Mẫu trả lời, macro, nội dung ticket | Nhân viên có thể chèn biểu thức hay nội dung động không? |
| Localization | File ngôn ngữ có placeholder hoặc markup | Ai có quyền sửa và placeholder được xử lý ra sao? |
| Automation/workflow | Mẫu thông báo hoặc script-like expression | Biến context và quyền của worker |
| Client-side framework | Template compile động trong trình duyệt | Dữ liệu có được dùng làm template source không? |
| File-based template | Template lấy từ object storage hoặc thư mục dùng chung | Đường dẫn, quyền ghi, symlink và kiểm soát thay đổi |
| Tenant customization | Mỗi tenant có mẫu riêng | Tách biệt tenant, quyền và context giữa các tenant |

Không phải mọi nội dung tùy biến đều là template injection. Một trường chỉ lưu văn bản và được render như text có thể không đi qua template parser. Cần theo dõi luồng dữ liệu đến điểm compile/render để xác định ranh giới thật.

## 4. Kiểm kê engine, phiên bản và cấu hình

Mỗi hệ thống render cần có bản ghi về engine và cấu hình đang chạy. Cùng một template source có thể có hành vi khác nhau giữa các engine hoặc phiên bản.

Các công nghệ thường gặp gồm:

- **Server-side:** Jinja/Jinja2, Django Templates, Twig, FreeMarker, Velocity, Thymeleaf, Pebble, Handlebars phía server, EJS, Pug và các engine riêng của nền tảng.
- **Client-side:** Handlebars, Mustache, AngularJS template compiler, Vue/React rendering patterns và các thư viện template phía trình duyệt.
- **Tài liệu/email:** engine của CMS, nền tảng marketing, hệ thống báo cáo, PDF renderer và công cụ tự động hóa.

Danh sách trên chỉ là ví dụ; không nên suy ra engine chỉ từ phần mở rộng file hoặc cú pháp nhìn thấy trong template. Một số nền tảng bọc engine hoặc dùng cú pháp tương tự nhưng có cơ chế thực thi khác.

### 4.1. Trường cần ghi nhận

| Nhóm | Trường inventory | Câu hỏi cần trả lời |
|---|---|---|
| Engine | Tên, phiên bản, package, runtime | Engine nào thực sự render template? |
| Cấu hình | Autoescape, loader, sandbox, extension, strict mode | Engine được cấu hình ra sao? |
| Nguồn template | Repository, database, CMS, object storage, người dùng | Ai có thể thay đổi source? |
| Điểm render | Service, route, job, worker, client code | Template được xử lý ở đâu? |
| Context | Object, biến, helper, filter, global | Template có thể truy cập dữ liệu nào? |
| Quyền | Process identity, filesystem, network, secrets | Render worker có thể làm gì? |
| Đầu ra | HTML, email, PDF, text, JSON, client DOM | Ai hoặc hệ thống nào tiêu thụ đầu ra? |
| Kiểm soát | Encoding, sandbox, allowlist, isolation, limits | Cách giảm tác động khi template không tin cậy? |
| Ownership | Owner team, editor, approver, operator | Ai chịu trách nhiệm? |
| Vòng đời | Trạng thái, lịch rà soát, phiên bản | Template còn được dùng không? |

### 4.2. Cấu hình cần chú ý

Rà soát các thiết lập cho phép template truy cập đối tượng, gọi helper, include file, import module, truy cập biến toàn cục hoặc mở rộng cú pháp. Kiểm tra autoescape có được bật theo loại đầu ra không; một số engine không bật mặc định hoặc chỉ bật trong một số loader.

Ghi nhận extension/plugin tùy chỉnh, global function, filter, test và helper. Một helper có thể truy cập database, filesystem, HTTP client hoặc dịch vụ nội bộ; nếu template không tin cậy có thể gọi helper này, phạm vi tác động tăng đáng kể.

Không coi sandbox của engine là ranh giới bảo mật duy nhất. Sandbox có thể có giới hạn hoặc khác biệt giữa phiên bản; cần kết hợp process isolation, quyền tối thiểu, giới hạn tài nguyên và context tối thiểu.

## 5. Truy vết nguồn template và luồng dữ liệu

Để đánh giá chính xác, hãy lập luồng từ nguồn đầu vào đến template source, context, engine và nơi tiêu thụ kết quả.

Một luồng cơ bản:

```mermaid
flowchart LR
    USER[Người dùng / CMS editor] --> INPUT[Form hoặc API]
    INPUT --> STORE[Template source hoặc dữ liệu]
    STORE --> ENGINE[Template engine]
    CONTEXT[Render context] --> ENGINE
    CONFIG[Engine config / helpers] --> ENGINE
    ENGINE --> OUTPUT[HTML / Email / PDF / Text]
    OUTPUT --> CONSUMER[Browser / Mailbox / Downstream]
    ENGINE --> LOG[Log và telemetry]
```

Sơ đồ cần phân biệt hai luồng:

1. **Template source:** cú pháp được engine phân tích và đánh giá.
2. **Template data/context:** giá trị được truyền vào các placeholder hoặc biến đã định nghĩa.

Rủi ro SSTI thường xuất hiện khi dữ liệu không tin cậy đi vào luồng thứ nhất. Dữ liệu ở luồng thứ hai vẫn cần encoding theo ngữ cảnh đầu ra để tránh XSS, HTML injection hoặc lỗi định dạng, nhưng không nên được biên dịch lại thành template source.

### 5.1. Nguồn dữ liệu có thể kiểm soát

Xác định liệu template source hoặc lựa chọn template có thể bị ảnh hưởng bởi:

- Query parameter, request body, header hoặc cookie.
- Tên người dùng, mô tả, ghi chú, bình luận hoặc nội dung ticket.
- Trường custom field, tên tenant hoặc cấu hình do khách hàng nhập.
- Nội dung CMS, bản dịch, theme, macro hoặc mẫu email.
- Tệp được tải lên, đồng bộ từ object storage hoặc lấy từ repository bên ngoài.
- Sự kiện webhook, message queue hoặc dữ liệu từ hệ thống đối tác.

Một nguồn có thể được xem là tin cậy ở bước đầu nhưng bị thay đổi qua quy trình khác. Ví dụ, dữ liệu được nhân viên duyệt vẫn có thể chứa nội dung do khách hàng gửi. Ghi nhận nguồn gốc và ai có quyền sửa trước khi render.

### 5.2. Template selection và đường dẫn

Ngay cả khi template source không do người dùng nhập trực tiếp, một tham số có thể quyết định template nào được tải. Nếu tên template hoặc đường dẫn được ghép từ input, cần giới hạn bằng định danh allowlist thay vì dùng path tùy ý. Xem xét directory traversal, template include, loader precedence và khả năng một tenant chọn template của tenant khác.

Không cho phép client truyền tên file tuyệt đối hoặc đường dẫn filesystem làm template identifier. Dùng ID template được server ánh xạ sang nguồn đã đăng ký, kiểm tra quyền trên từng template và tenant.

## 6. Template context và phạm vi quyền

Template context là tập dữ liệu và đối tượng engine cung cấp trong lúc render. Context càng rộng thì hậu quả khi template source bị kiểm soát càng lớn.

Ví dụ context quá rộng có thể bao gồm:

- Toàn bộ request hoặc session object.
- Đối tượng user có phương thức hoặc quan hệ dữ liệu mở rộng.
- Database client, ORM session hoặc repository.
- Configuration object, environment variables hoặc secret store.
- File handle, filesystem helper hoặc HTTP client.
- Service container, dependency injection container hoặc application object.
- Đối tượng có thể gọi chức năng quản trị hoặc thực hiện thay đổi trạng thái.

Nên tạo một view model nhỏ, chỉ chứa trường cần thiết cho template. Ví dụ email thông báo đơn hàng chỉ cần tên hiển thị, mã đơn và trạng thái đã được xác nhận; không cần đưa toàn bộ đối tượng khách hàng, session hoặc database connection vào context.

### 6.1. Nguyên tắc tối thiểu

- Chỉ truyền giá trị dữ liệu cần render, không truyền service hoặc object có quyền.
- Ưu tiên kiểu dữ liệu đơn giản và bất biến.
- Không đưa secret, token, cookie, password hoặc private key vào context.
- Không cung cấp helper có thể đọc file, gọi mạng, truy vấn tùy ý hoặc thay đổi dữ liệu nếu không cần.
- Giới hạn biến toàn cục, include và khả năng truy cập thuộc tính.
- Tách context giữa tenant và giữa các loại template.
- Tách worker render khỏi tiến trình ứng dụng chính khi template không đáng tin cậy.

Việc đặt tên biến khó đoán hoặc ẩn thuộc tính không phải biện pháp bảo vệ. Cần kiểm soát khả năng truy cập thực tế và quyền của đối tượng được truyền.

## 7. Biện pháp phòng chống SSTI

Biện pháp cốt lõi là giữ template source cố định hoặc chỉ cho phép người có thẩm quyền quản lý source đã được rà soát; dữ liệu người dùng phải được truyền như biến và không được biên dịch lại.

### 7.1. Không ghép input vào template source

Mẫu nguy hiểm về mặt thiết kế:

```python
# Không an toàn: dữ liệu đầu vào được ghép vào template source.
template_source = "Xin chào " + user_supplied_name
template = environment.from_string(template_source)
output = template.render()
```

Mẫu an toàn hơn dùng template cố định và truyền input như dữ liệu:

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

environment = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "htm", "xml"]),
)

template = environment.get_template("welcome.html")
output = template.render(display_name=user_supplied_name)
```

Template `welcome.html` là tài sản do ứng dụng quản lý; `display_name` là dữ liệu. Autoescape giúp mã hóa giá trị khi render vào ngữ cảnh HTML theo khả năng của engine. Nó không thay thế encoding theo ngữ cảnh JavaScript, CSS, URL hoặc thuộc tính đặc biệt, và không sửa được trường hợp input đã bị dùng làm template source.

### 7.2. Không biên dịch lại đầu ra hoặc dữ liệu người dùng

Tránh các chuỗi xử lý trong đó đầu ra đã render được đưa trở lại engine như template mới. Không dùng nội dung người dùng làm tên template, cú pháp include, expression, tên helper hoặc đoạn code của engine. Nếu sản phẩm có tính năng tạo template động, hãy xem đó là một chức năng thực thi ngôn ngữ có rủi ro riêng và áp dụng kiến trúc cô lập.

### 7.3. Kiểm soát template loader

Loader nên đọc từ vị trí được quản lý và có quyền chỉ đọc đối với tiến trình render. Giới hạn đường dẫn theo một tập template đã đăng ký; không cho phép input điều khiển đường dẫn file, URL include hoặc nguồn template tùy ý. Với template lưu trong database, cần phân quyền chỉnh sửa, lịch sử phiên bản, phê duyệt và audit.

### 7.4. Cấu hình autoescape và output encoding

Bật autoescape theo loại đầu ra HTML/XML khi engine hỗ trợ. Kiểm tra các filter hoặc helper có thể tắt escape như `safe`, `raw`, `noescape` hoặc chức năng tương đương. Chỉ đánh dấu nội dung là HTML an toàn khi đã được tạo bởi nguồn tin cậy hoặc qua sanitizer phù hợp với chính sách.

Autoescape thường không bảo vệ mọi ngữ cảnh. Ví dụ, chèn dữ liệu vào JavaScript inline, CSS, URL hoặc thuộc tính HTML có quy tắc riêng. Ưu tiên không nhúng dữ liệu động vào các ngữ cảnh khó mã hóa; dùng JSON serializer và API DOM an toàn khi cần chuyển dữ liệu sang client.

### 7.5. Giảm quyền và cô lập render worker

Nếu template do khách hàng hoặc người dùng chỉnh sửa là tính năng bắt buộc:

- Chọn engine được thiết kế cho template không tin cậy và giới hạn ngôn ngữ biểu thức.
- Bật sandbox/strict mode phù hợp, nhưng không coi sandbox là biện pháp duy nhất.
- Chỉ truyền view model tối thiểu; không đưa service, secret hoặc object có quyền vào context.
- Chạy render trong worker hoặc container riêng với user không đặc quyền.
- Giới hạn CPU, bộ nhớ, thời gian, kích thước đầu ra và số lần render đồng thời.
- Hạn chế hoặc vô hiệu hóa network egress và truy cập filesystem không cần thiết.
- Dùng filesystem read-only và thư mục tạm riêng có thời hạn.
- Tách tenant và không chia sẻ context hoặc cache giữa khách hàng.
- Theo dõi timeout, lỗi, truy cập helper và mức sử dụng tài nguyên.
- Có quy trình kiểm duyệt, versioning, rollback và vô hiệu hóa template.

## 8. Bảo vệ client-side template

Ở phía trình duyệt, tránh biên dịch template từ chuỗi có chứa dữ liệu không tin cậy. Ưu tiên template được đóng gói trong mã ứng dụng và truyền dữ liệu qua binding hoặc text node theo cơ chế framework.

Các biện pháp cần xem xét:

- Không dùng hàm compile/evaluate template với chuỗi do người dùng kiểm soát.
- Tránh API chèn HTML thô như `innerHTML` nếu chỉ cần hiển thị văn bản.
- Dùng `textContent`, framework binding an toàn hoặc DOM API phù hợp.
- Không dùng filter/helper tắt escaping cho nội dung chưa được tin cậy.
- Rà soát plugin, directive và custom component có thể diễn giải biểu thức.
- Loại bỏ cơ chế template compiler động không cần thiết trong production.
- Dùng CSP như một lớp giảm thiểu bổ sung, không thay thế việc loại bỏ template compilation không an toàn.
- Cập nhật framework và thư viện template, đồng thời rà soát cấu hình legacy.

Nếu người dùng được phép viết nội dung rich text, dùng sanitizer được duy trì với allowlist phần tử/thuộc tính phù hợp. Sanitization HTML và phòng chống template injection là hai nhiệm vụ riêng; sanitizer không nên được dùng để biến một template source tùy ý thành an toàn.

## 9. Template bên thứ ba, CMS và quy trình biên tập

Template có thể được lưu trong CMS, nền tảng marketing hoặc dịch vụ SaaS. Khi đó, bề mặt tấn công bao gồm tài khoản biên tập, API quản lý template, quyền publish, connector đồng bộ và cơ chế preview.

Cần xác minh:

- Ai có quyền tạo, sửa, preview, publish và rollback template.
- Có phân tách người viết và người phê duyệt cho template nhạy cảm không.
- Template có thể truy cập biến nào và helper nào.
- Nền tảng có sandbox hoặc giới hạn ngôn ngữ không.
- Có audit lịch sử chỉnh sửa và danh tính người publish không.
- Nội dung template có được đồng bộ qua API hoặc webhook không.
- Tenant có thể truy cập template hoặc dữ liệu của tenant khác không.
- Khi ngừng tích hợp, quyền API và token quản lý template có được thu hồi không.

Template email hoặc thông báo có thể gửi đến số lượng lớn người nhận. Một thay đổi sai có thể làm lộ dữ liệu cá nhân, giả mạo nội dung hoặc tạo liên kết không mong muốn. Nên có preview với dữ liệu giả lập, kiểm tra recipient scope và phê duyệt trước khi publish các mẫu quan trọng.

## 10. Phát hiện và kiểm tra template injection có phạm vi

Việc discovery nên bắt đầu bằng rà soát mã nguồn, cấu hình và quyền thay đổi template. Kiểm tra runtime chỉ được thực hiện trên ứng dụng, tenant và môi trường được phê duyệt.

### 10.1. Rà soát tĩnh

Tìm các điểm tạo hoặc biên dịch template động, ví dụ:

- Hàm `from_string`, `compile`, `render_template_string` hoặc API tương đương.
- Hàm compile/evaluate phía client.
- Nơi nối chuỗi request, CMS field hoặc database content vào template source.
- Dynamic template name, include, import hoặc loader path.
- Filter tắt escape, helper tùy chỉnh và object được thêm vào context.
- Đường dẫn upload hoặc database record được dùng làm template.

Tên hàm khác nhau giữa các engine. Rà soát cần theo luồng dữ liệu và điểm diễn giải thực tế, không chỉ dựa trên một danh sách từ khóa.

### 10.2. Rà soát cấu hình và quyền

Kiểm tra engine version, autoescape, sandbox, extension, loader, process identity, filesystem, network egress, secret access và quyền chỉnh sửa template. Đối chiếu cấu hình triển khai với cấu hình được tài liệu hóa; môi trường staging và production có thể khác nhau.

### 10.3. Kiểm tra runtime an toàn

Trong môi trường thử nghiệm được phê duyệt, có thể dùng một marker biểu thức vô hại, chẳng hạn phép tính số học đơn giản, để xác minh dữ liệu có bị engine đánh giá hay chỉ được hiển thị như văn bản. Marker phải không truy cập đối tượng, file, mạng hoặc chức năng hệ thống. Không dùng payload nhằm đọc secret, truy cập filesystem hoặc thực thi lệnh để kiểm tra production.

Một quy trình kiểm tra có phạm vi:

1. Xác nhận ứng dụng, endpoint, tenant, engine và môi trường.
2. Xác định nguồn input, template source và context theo code/config.
3. Kiểm tra quyền sửa template và quy trình publish.
4. Xác minh autoescape, loader, helper, sandbox và process permissions.
5. Nếu cần runtime test, dùng marker vô hại trong staging và dữ liệu giả lập.
6. So sánh đầu ra để xác định dữ liệu được render hay được diễn giải thành cú pháp.
7. Kiểm tra log, lỗi và output có làm lộ context hoặc cấu hình không.
8. Ghi bằng chứng đã làm sạch, giới hạn kiểm tra và owner xử lý.

Không thử nghiệm trên template gửi đến khách hàng thật, không đưa nội dung kiểm tra vào email hàng loạt và không chạy thử biểu thức có thể truy cập hệ thống. Nếu phát hiện dấu hiệu SSTI trong production, dừng kiểm tra chủ động và chuyển phát hiện qua quy trình ứng phó.

## 11. Ưu tiên rủi ro và hướng xử lý

Mức độ rủi ro phụ thuộc vào khả năng kiểm soát template source, engine capabilities, context, process privileges, người nhận đầu ra và phạm vi triển khai.

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Request input được ghép vào template source | SSTI hoặc client-side template injection | Dùng template cố định và truyền input như biến dữ liệu |
| Người dùng có thể chọn đường dẫn template tùy ý | Nạp template ngoài phạm vi hoặc truy cập template khác | Dùng template ID allowlist và kiểm tra quyền |
| Context chứa service, config hoặc secret | Template có thể truy cập dữ liệu/quyền không cần thiết | Dùng view model tối thiểu và loại bỏ object có quyền |
| Sandbox tắt hoặc cấu hình rộng | Template không tin cậy có thể truy cập chức năng ngoài dự kiến | Giới hạn engine và cô lập worker theo nhiều lớp |
| Autoescape tắt hoặc bị vô hiệu hóa tùy tiện | Đầu ra HTML có thể tạo XSS | Bật escaping phù hợp và rà soát filter raw/safe |
| Template tenant dùng chung context/cache | Có thể rò rỉ dữ liệu chéo tenant | Tách context, cache key, storage và quyền theo tenant |
| Template editor có quyền publish không kiểm soát | Nội dung độc hại có thể được gửi đến nhiều người | Phân tách quyền, approval, audit và rollback |
| Render worker có quyền filesystem/network rộng | Sự cố template có thể lan sang tài nguyên khác | Least privilege, network restriction và process isolation |
| Engine/plugin lỗi thời | Lỗi đã biết hoặc hành vi không còn được hỗ trợ | Cập nhật, kiểm tra tương thích và quản lý dependency |
| Log/preview chứa dữ liệu context nhạy cảm | Rò rỉ thông tin cá nhân hoặc bí mật | Redact, giảm dữ liệu và giới hạn quyền truy cập |

Ưu tiên cao khi người ngoài có thể kiểm soát template source, engine có khả năng truy cập đối tượng nhạy cảm hoặc worker chạy với quyền rộng. Template do người dùng chỉnh sửa nhưng chỉ có ngôn ngữ biểu thức giới hạn, context tối thiểu và worker cô lập có thể có mức rủi ro thấp hơn; cần xác minh bằng cấu hình và kiểm thử.

## 12. Ví dụ bản ghi template injection surface

Ví dụ dưới đây mô tả template email dùng Jinja2. Các giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
template_surface:
  id: TPL-EMAIL-001
  name: Order confirmation email
  service: notification-service
  environment: production
  engine:
    name: Jinja2
    version: managed-dependency-version
    output_type: html
    autoescape: enabled-for-html
    sandbox: not-used-for-trusted-static-template
  source:
    type: application-repository
    editable_by: approved-developers
    dynamic_source_from_request: false
    template_id: order-confirmation.html
  render:
    entrypoint: notification-worker
    context_fields:
      - display_name
      - order_reference
      - order_status
    privileged_objects: prohibited
    custom_helpers: none
  output:
    consumer: email-recipient
    sensitive_fields: minimized
    preview_uses_test_data: true
  controls:
    template_path_allowlist: enabled
    output_encoding: html-autoescape
    process_identity: restricted-worker
    network_access: limited-to-required-services
    logging_redaction: enabled
  ownership:
    owner_team: customer-notifications
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: repository-config-and-render-flow-review
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra template source thực sự được tải từ repository đã quản lý, request input chỉ được truyền vào biến, context không chứa đối tượng có quyền và worker chỉ truy cập dịch vụ cần thiết. Trường `autoescape: enabled-for-html` không chứng minh mọi vị trí đầu ra đều an toàn; cần xem xét ngữ cảnh cụ thể và filter được dùng.

## 13. Kiểm soát vòng đời và theo dõi thay đổi

Template source, engine và quyền biên tập thay đổi theo quá trình phát triển và vận hành. Cần gắn kiểm kê vào quy trình tạo, chỉnh sửa, preview, publish và ngừng template.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định mục đích, owner, engine, nguồn template và đầu ra.
2. **Thiết kế:** xác định context, helper, quyền, encoding và mức tin cậy của người chỉnh sửa.
3. **Rà soát:** kiểm tra source, loader, autoescape, sandbox và phụ thuộc.
4. **Phê duyệt:** xác nhận thay đổi template quan trọng và phạm vi người nhận.
5. **Phát hành:** lưu phiên bản, checksum hoặc revision, triển khai theo quy trình.
6. **Vận hành:** theo dõi lỗi render, timeout, thay đổi quyền và đầu ra bất thường.
7. **Rà soát định kỳ:** xác nhận template còn cần thiết, owner và quyền editor.
8. **Ngừng sử dụng:** vô hiệu hóa template, thu hồi quyền, xóa nguồn theo chính sách và cập nhật phụ thuộc.

Các thay đổi cần theo dõi gồm engine hoặc plugin mới, thay đổi phiên bản, tắt autoescape, thêm helper, mở rộng context, thay loader, cho phép template source từ database, thêm editor, thay đổi quyền worker hoặc mở network egress.

Chỉ số theo dõi có thể gồm:

- Tỷ lệ template có owner và nguồn source được xác nhận.
- Số điểm render nhận template source có thể bị người dùng kiểm soát.
- Tỷ lệ engine có phiên bản và cấu hình được quản lý.
- Số template có context chứa object hoặc helper đặc quyền.
- Tỷ lệ HTML template bật autoescape và được kiểm tra theo ngữ cảnh.
- Số template do tenant chỉnh sửa có sandbox/isolation cùng giới hạn tài nguyên.
- Số thay đổi template production có approval và audit.
- Thời gian xử lý template hoặc engine mới phát hiện ngoài inventory.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Nếu danh mục chưa bao phủ email, PDF, CMS và client-side renderer, tỷ lệ template đã rà soát không đại diện cho toàn bộ hệ thống.

## 14. Checklist kiểm kê template injection surface

- [ ] Đã tìm template ở web, email, PDF, CMS, report, workflow và client-side.
- [ ] Mỗi template có engine, phiên bản, nguồn, owner và điểm render.
- [ ] Đã phân biệt template source với dữ liệu truyền vào context.
- [ ] Request input hoặc nội dung tenant không được ghép trực tiếp vào template source.
- [ ] Template selection và loader path được giới hạn bằng ID/allowlist.
- [ ] Context chỉ chứa dữ liệu cần thiết, không có secret hoặc object có quyền.
- [ ] Helper, filter, extension, global và include được rà soát.
- [ ] Autoescape và output encoding phù hợp với HTML/XML hoặc ngữ cảnh đầu ra.
- [ ] Filter tắt escape và nội dung HTML tùy biến có kiểm soát riêng.
- [ ] Template không tin cậy được cô lập bằng sandbox và process-level controls.
- [ ] Render worker chạy với quyền tối thiểu, giới hạn tài nguyên và network phù hợp.
- [ ] Template tenant được tách storage, context, cache và quyền.
- [ ] Quyền editor, preview, publish và rollback được phân tách, có audit.
- [ ] Engine, plugin và dependency được cập nhật, theo dõi phiên bản.
- [ ] Kiểm thử runtime chỉ dùng marker vô hại trong môi trường được phê duyệt.
- [ ] Log, preview và output không làm lộ secret hoặc dữ liệu context ngoài nhu cầu.
- [ ] Thay đổi engine, context, helper, loader và quyền được rà soát định kỳ.

## Kết luận

Template injection surface bao gồm mọi nơi template được tạo, lưu, chọn, biên dịch và render, cùng dữ liệu và quyền mà engine có thể truy cập. Ranh giới quan trọng là phân biệt template source với dữ liệu đầu vào: giữ source cố định, truyền dữ liệu qua biến và mã hóa đầu ra theo ngữ cảnh giúp ngăn dữ liệu bị diễn giải thành cú pháp. Với template do người dùng hoặc tenant chỉnh sửa, cần giới hạn ngôn ngữ, context và helper, đồng thời cô lập worker bằng quyền tối thiểu và giới hạn tài nguyên. Khi inventory ghi rõ engine, nguồn, điểm render, context, đầu ra và owner, tổ chức có thể ưu tiên xử lý các đường template có khả năng ảnh hưởng đến dữ liệu hoặc hệ thống quan trọng.
