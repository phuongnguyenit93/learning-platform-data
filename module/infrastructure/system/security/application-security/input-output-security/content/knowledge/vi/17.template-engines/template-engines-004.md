# Server-side template injection và expression evaluation

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Template engine**. Nội dung giải thích cách server-side template engine biên dịch template, đánh giá expression và tạo nội dung đầu ra; từ đó nhận diện server-side template injection (SSTI), phân biệt template source với dữ liệu được truyền vào template, và thiết kế ranh giới tin cậy an toàn. Các kiểm soát chính gồm giữ template source tĩnh, truyền dữ liệu qua model có giới hạn, hạn chế quyền của expression engine và cách ly việc render template do người dùng định nghĩa.

Template engine là một bộ thông dịch theo ngôn ngữ riêng. Nếu dữ liệu không tin cậy được đưa vào vị trí template source, engine có thể diễn giải nó như chỉ thị, expression, lời gọi helper hoặc cấu trúc điều khiển. Đây là rủi ro ở phía server, có thể dẫn tới đọc dữ liệu, truy cập đối tượng nội bộ, lộ secret, truy cập file/mạng hoặc thực thi hành động ngoài ý muốn. Output auto-escaping giúp giảm XSS trong một số ngữ cảnh; nó không ngăn SSTI nếu chính template source đã bị kiểm soát.

## 1. Template engine làm gì?

Ứng dụng thường dùng template để kết hợp cấu trúc trình bày với dữ liệu động. Một template có thể chứa:

- Văn bản tĩnh và markup.
- Placeholder để hiển thị biến.
- Expression để tính toán hoặc truy cập thuộc tính.
- Filter/helper để định dạng dữ liệu.
- Câu lệnh điều kiện và vòng lặp.
- Include, import, macro hoặc component để tái sử dụng.
- Quy tắc escape và định dạng đầu ra.

Ví dụ template Jinja-like:

~~~html
<h1>Xin chào, {{ display_name }}</h1>
<p>Đơn hàng: {{ order_number }}</p>
~~~

Template source chứa expression; khi render, engine lấy giá trị từ data model rồi tạo kết quả. Trong thiết kế bình thường, lập trình viên kiểm soát template source còn dữ liệu người dùng chỉ đi vào các biến.

SSTI xảy ra khi attacker có thể làm thay đổi template source hoặc một phần cấu trúc được engine diễn giải. Ví dụ, ứng dụng nối input vào chuỗi template rồi biên dịch/render chuỗi đó. Engine không còn coi input là dữ liệu thuần; nó xử lý input theo ngữ pháp template.

## 2. Phân biệt template source với template data

Đây là ranh giới quan trọng nhất khi phòng chống SSTI.

| Thành phần | Ý nghĩa | Mức tin cậy cần có |
|---|---|---|
| Template source | Nội dung chứa markup, placeholder, expression, directive và cấu trúc điều khiển. | Chỉ nên đến từ mã nguồn hoặc kho template được quản trị, review và kiểm soát quyền ghi. |
| Template data/model | Giá trị như tên, mô tả, số đơn hàng, ngày tháng và nội dung người dùng. | Mặc định không tin cậy; validate theo schema và truyền như dữ liệu. |
| Template name/path | Tên template hoặc đường dẫn mà engine dùng để tải source. | Phải chọn từ allowlist hoặc namespace được kiểm soát. |
| Helper/filter/function | Mã mà expression có thể gọi trong lúc render. | Chỉ cung cấp hàm tối thiểu, có tác dụng phụ được kiểm soát. |
| Render configuration | Autoescape, loader, sandbox, resolver và quyền truy cập. | Cấu hình do ứng dụng quản trị; không để request thay đổi tùy ý. |

Ví dụ sai: nối tên người dùng vào source trước khi render.

~~~python
from flask import request, render_template_string

name = request.args.get("name", "")
page = render_template_string("<h1>Hello " + name + "</h1>")
~~~

Nếu tên chứa cú pháp của template engine, nó có thể được đánh giá như expression. Validation độ dài hoặc loại bỏ vài ký tự đặc biệt không phải biện pháp đáng tin cậy để biến chuỗi source thành an toàn.

Cách đúng là giữ template tĩnh và truyền dữ liệu riêng:

~~~python
from flask import request, render_template

name = request.args.get("name", "")
return render_template("hello.html", display_name=name)
~~~

File template do ứng dụng quản lý:

~~~html
<h1>Hello {{ display_name }}</h1>
~~~

Giá trị `display_name` được truyền vào context như dữ liệu. Engine xử lý nó tại placeholder theo cơ chế escape được cấu hình. Nếu nội dung chứa ký tự có ý nghĩa trong HTML, nó được hiển thị như dữ liệu thay vì được biên dịch lại thành một template mới.

## 3. SSTI khác gì XSS và output encoding?

SSTI và XSS có thể liên quan nhưng xảy ra ở các giai đoạn khác nhau:

| Vấn đề | Vị trí diễn giải | Hậu quả điển hình |
|---|---|---|
| SSTI | Template engine phía server diễn giải template source hoặc expression. | Đọc dữ liệu server, truy cập object/helper, lộ secret, truy cập file/mạng hoặc hành động server-side ngoài ý muốn. |
| XSS | Browser diễn giải output thành HTML, JavaScript, URL hoặc markup có hành vi. | Mã chạy trong origin của ứng dụng và thao tác trong phiên người dùng. |
| Injection vào expression | Bộ đánh giá expression diễn giải input như một biểu thức thay vì giá trị. | Thay đổi phép tính, truy cập property hoặc gọi chức năng ngoài dự kiến. |
| Output encoding sai | Dữ liệu được xuất vào ngữ cảnh không được encode đúng. | Phá vỡ ranh giới cú pháp và có thể tạo XSS hoặc injection khác. |

Một ứng dụng có thể vừa mắc SSTI vừa mắc XSS. Ví dụ, template source bị kiểm soát có thể khiến server đọc dữ liệu nhạy cảm rồi đưa dữ liệu đó vào HTML; nếu output cũng không được encode, browser có thể diễn giải markup ngoài ý muốn.

Autoescape không phải là sandbox. Autoescape chủ yếu xử lý cách giá trị được xuất ra một số ngữ cảnh, thường là HTML. Nó không ngăn expression trong template source được đánh giá, không giới hạn quyền của object được expose và không chặn helper có tác dụng phụ.

## 4. Các đường đưa dữ liệu không tin cậy vào template source

Không chỉ form input mới có thể gây SSTI. Hãy rà soát mọi nơi ứng dụng có thể nhận hoặc lưu nội dung rồi dùng nó làm template:

- Query string, path parameter, header, cookie và request body.
- Tên hiển thị, mô tả, bình luận hoặc nội dung CMS lưu trong database.
- Template email, thông báo, báo cáo hoặc trang tùy chỉnh do người dùng tạo.
- Nội dung lấy từ API bên ngoài, webhook, message queue hoặc file import.
- Tên template, đường dẫn template hoặc tên include được tạo từ input.
- Cấu hình tenant cho phép chỉnh sửa giao diện hoặc biểu thức.
- Dữ liệu được cache rồi sau đó đưa vào một hàm compile/render khác.

Dữ liệu có thể đã qua validation, lưu trữ hoặc encode trước đó mà vẫn không an toàn khi đưa vào template source. Kiểm soát phải được đặt tại sink thực sự biên dịch source. Hãy lần theo luồng từ source đến API compile/render, thay vì chỉ kiểm tra điểm nhận request.

Một lỗi thiết kế thường gặp là tính năng "custom greeting" hoặc "custom email" cho phép người dùng nhập văn bản rồi gọi hàm render template trên toàn bộ chuỗi đó. Nếu yêu cầu chỉ là thay placeholder, dùng một hệ thống thay thế biến có ngữ pháp giới hạn hoặc truyền data model vào template tĩnh.

## 5. Expression evaluation và bề mặt quyền truy cập

Expression engine có thể hỗ trợ nhiều hơn việc đọc một biến đơn giản. Tùy engine và cấu hình, expression có thể:

- Truy cập thuộc tính lồng nhau của object.
- Gọi method hoặc function được expose.
- Dùng filter, test, formatter hoặc helper.
- Duyệt collection và gọi thao tác trên phần tử.
- Tham chiếu biến toàn cục, context, request hoặc environment.
- Bao gồm template khác hoặc tải macro/library.
- Truy cập class, reflection, module hoặc API runtime nếu engine cho phép.
- Kích hoạt getter có tác dụng phụ trong một số framework/object model.

Do đó, data model là một phần của bề mặt tấn công. Truyền nguyên request object, ORM entity, service container, session, application context hoặc object có method phong phú vào template sẽ mở rộng khả năng mà expression có thể sử dụng.

Nên tạo view model nhỏ chỉ chứa dữ liệu cần hiển thị:

~~~python
view_model = {
    "display_name": user.display_name,
    "order_number": order.public_number,
    "total_label": format_currency(order.total, locale),
}
return render_template("receipt.html", **view_model)
~~~

Template chỉ nhận các giá trị đã chọn. Không truyền user object nếu template chỉ cần tên; không truyền request, database session, filesystem service, cloud client hoặc cấu hình ứng dụng nếu không có nhu cầu rõ ràng.

Nếu cần helper, cung cấp các hàm thuần, ít quyền và có input/output giới hạn. Ví dụ formatter ngày hoặc tiền tệ nên chỉ biến đổi giá trị đã được kiểm tra và không truy cập mạng, file, database hay environment. Tránh expose helper tổng quát có thể thực hiện command, truy vấn tùy ý hoặc resolve object theo tên.

## 6. Autoescape cần thiết nhưng không ngăn SSTI

Autoescape tự động encode một số ký tự khi giá trị được xuất vào HTML. Đây là lớp phòng vệ quan trọng cho XSS, nhưng chỉ có hiệu lực nếu:

- Template engine được cấu hình autoescape cho đúng loại template.
- Giá trị được xuất qua placeholder thông thường.
- Template không dùng filter hoặc directive đánh dấu nội dung là safe/raw.
- Không đưa giá trị vào JavaScript, CSS, URL hoặc attribute đặc biệt mà không có encoder phù hợp.
- Template source vẫn được tin cậy.

Ví dụ Jinja2 cấu hình autoescape cho HTML:

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "htm", "xml"]),
)
~~~

Autoescape trong ví dụ giúp encode giá trị xuất ra các template có phần mở rộng được chọn. Hãy xác minh cấu hình cho mọi loại template thực tế, đặc biệt template email, text, XML và định dạng tùy chỉnh. Không giả định mọi engine tự bật autoescape hoặc cùng áp dụng cho mọi extension.

Không dùng filter safe, raw output hoặc cơ chế tương đương cho dữ liệu không tin cậy nếu chưa sanitize theo đúng HTML policy. Tuy nhiên, kể cả khi mọi output đều autoescape, một expression độc hại nằm trong template source vẫn có thể được đánh giá trước khi output được tạo.

## 7. Những pattern triển khai dễ tạo SSTI

| Pattern | Vì sao nguy hiểm | Thiết kế thay thế |
|---|---|---|
| Nối input vào chuỗi rồi compile/render. | Input trở thành template syntax. | Template tĩnh và data model riêng. |
| Lấy template source từ database mà người dùng có thể sửa. | Nội dung lưu trữ trở thành mã được thực thi khi render. | Quyền ghi template chỉ dành cho quản trị được kiểm soát; review/versioning. |
| Dùng input làm tên template hoặc include path. | Có thể chọn template ngoài namespace được phép hoặc dò đường dẫn. | Map khóa nghiệp vụ sang tên template cố định. |
| Cho phép người dùng nhập expression tùy ý. | Expression có thể truy cập object/function ngoài dự kiến. | DSL giới hạn hoặc tập biểu thức allowlist. |
| Expose object runtime phong phú. | Template có thể đi qua thuộc tính/method để tới dữ liệu hoặc capability khác. | View model tối thiểu và helper thuần. |
| Dùng autoescape như biện pháp chống SSTI. | Autoescape không ngăn biên dịch expression. | Giữ source đáng tin và giới hạn expression evaluation. |
| Bắt lỗi render rồi trả stack trace. | Lộ tên class, path, biến, phiên bản và cấu trúc nội bộ. | Thông báo tổng quát; log nội bộ có redaction và access control. |

Không thể sửa SSTI chỉ bằng cách blacklist một vài dấu như ngoặc nhọn, dấu chấm hoặc tên hàm. Cú pháp và khả năng của từng engine khác nhau; encoding, whitespace, filter hoặc cú pháp thay thế có thể làm bộ lọc thất bại. Cách kiểm soát đáng tin là không đưa input không tin cậy vào template source.

## 8. Chọn template bằng allowlist

Template name và include path cũng là dữ liệu điều khiển. Nếu ứng dụng cho phép client chọn template bằng một giá trị tùy ý, người dùng có thể cố chọn template quản trị, template nội bộ hoặc đường dẫn ngoài vùng dự kiến.

Dùng khóa nghiệp vụ ánh xạ sang tên template tĩnh:

~~~python
TEMPLATES = {
    "receipt": "mail/receipt.html",
    "welcome": "mail/welcome.html",
    "password_notice": "mail/password_notice.html",
}

def render_notification(kind, model):
    template_name = TEMPLATES.get(kind)
    if template_name is None:
        raise ValueError("Unsupported template")
    return render_template(template_name, **model)
~~~

Không nối chuỗi path từ input và không dựa vào việc xóa ../ để ngăn traversal. Loader cần giới hạn trong thư mục template được quản trị. Nếu hỗ trợ template theo tenant, hãy ánh xạ tenant ID đã xác thực tới namespace cố định; tenant không được tùy ý chọn file của tenant khác.

Với include/import động, tên tài nguyên phải đến từ cấu hình được kiểm soát hoặc allowlist. Kiểm tra quyền sở hữu và quyền sử dụng template ở server trước khi render.

## 9. Khi sản phẩm cần template do người dùng định nghĩa

Một số sản phẩm thực sự cần cho phép khách hàng viết template email, báo cáo hoặc nội dung tùy chỉnh. Đây là một chức năng chạy mã theo ngôn ngữ template, nên phải thiết kế như một ranh giới thực thi riêng.

Ưu tiên các lựa chọn có mức khả năng giảm dần:

1. Dùng placeholder thay thế đơn giản, ví dụ các trường tên và mã đơn hàng được định nghĩa trước.
2. Dùng DSL có grammar nhỏ, chỉ hỗ trợ biến allowlist, điều kiện đơn giản và phép định dạng thuần.
3. Nếu cần template engine đầy đủ, dùng engine có sandbox phù hợp, data model tối thiểu và worker cách ly riêng.
4. Không chạy template không tin cậy trong cùng tiến trình có secret, quyền filesystem hoặc network của ứng dụng chính.

Một sandbox trong thư viện có thể hạn chế truy cập thuộc tính hoặc callable, nhưng không nên được xem là ranh giới cách ly hoàn chỉnh. Lỗi trong engine, filter, object được expose hoặc giới hạn tài nguyên có thể làm suy yếu sandbox. Đặt một lớp cô lập ở hệ điều hành/container hoặc dịch vụ riêng để giới hạn tác động nếu template vượt qua các kiểm soát bên trong engine.

### Nguyên tắc cho môi trường render template không tin cậy

- Không mount source code, secret, credential hoặc thư mục dữ liệu nội bộ vào worker.
- Tắt network egress nếu template không cần truy cập mạng.
- Chạy bằng user ít quyền, filesystem read-only và thư mục tạm riêng có quota.
- Không expose shell, process execution, reflection, class loading hoặc module import tùy ý.
- Chỉ truyền JSON hoặc view model đã lọc; không truyền object runtime.
- Giới hạn CPU, RAM, wall-clock, output bytes, recursion, vòng lặp và số lần gọi helper.
- Giới hạn số job đồng thời và độ dài hàng đợi.
- Hủy worker khi timeout; dọn file tạm và tài nguyên sau mỗi job.
- Tách tenant và kiểm tra quyền truy cập template theo tenant.
- Ghi nhận template ID/version và kết quả render, tránh log nội dung nhạy cảm.

## 10. Giới hạn expression và tài nguyên render

Ngay cả expression được giới hạn về quyền vẫn có thể gây cạn kiệt tài nguyên nếu cho phép vòng lặp lớn, recursion, phép tính tốn CPU hoặc tạo output rất dài.

Cần giới hạn:

| Tài nguyên | Kiểm soát |
|---|---|
| Thời gian render | Timeout wall-clock và khả năng hủy job thực sự. |
| CPU | CPU quota hoặc giới hạn thời gian CPU cho worker. |
| Bộ nhớ | Memory limit của process/container; giới hạn kích thước context. |
| Độ sâu | Giới hạn recursion, include depth và expression nesting. |
| Vòng lặp | Giới hạn số iteration hoặc số phần tử được duyệt. |
| Output | Giới hạn byte/ký tự kết quả trước khi lưu hoặc gửi. |
| Helper calls | Giới hạn số lần gọi và chi phí mỗi helper. |
| Concurrency | Giới hạn worker đang render và số job chờ. |

Đừng chỉ dùng timeout ở thread nếu engine hoặc lời gọi bên dưới không thể bị hủy an toàn. Khi cần bảo đảm dừng thực thi, chạy render trong process/worker có thể terminate hoặc container có quota. Không giữ worker bị kẹt trong pool dùng chung vì nó có thể làm cạn tài nguyên toàn dịch vụ.

Kích thước output cũng cần được kiểm tra trong khi sinh nếu engine hỗ trợ streaming. Nếu chỉ kiểm tra sau khi tạo toàn bộ chuỗi, bộ nhớ có thể đã bị tiêu thụ. Với nội dung email hoặc báo cáo lớn, cân nhắc output stream có giới hạn và dừng ngay khi vượt ngân sách.

## 11. Expression evaluation không phải eval tổng quát

Một số ứng dụng cần tính toán expression do người dùng cung cấp, ví dụ điều kiện hiển thị hoặc công thức báo cáo. Không chuyển chuỗi input trực tiếp vào eval, exec, JavaScript Function, script engine hoặc template engine đầy đủ nếu nghiệp vụ chỉ cần vài phép toán.

Hãy xây dựng một DSL giới hạn:

- Lexer/parser chỉ chấp nhận token cần thiết.
- Grammar chỉ hỗ trợ toán tử, literal, biến và hàm đã định nghĩa.
- AST chỉ gồm node được allowlist.
- Không có property access tùy ý, reflection, import, file, network hoặc process execution.
- Hàm được expose là hàm thuần, kiểm tra kiểu và giới hạn số đối số.
- Giới hạn độ sâu AST, số node và chi phí đánh giá.
- Từ chối cú pháp ngoài grammar; không fallback sang interpreter mạnh hơn.

Ví dụ một biểu thức nghiệp vụ được phép:

~~~text
total >= minimum AND country == "VN"
~~~

Nếu chỉ cần điều kiện như vậy, hãy parse nó thành AST có các node so sánh, biến được cho phép và toán tử logic. Không dùng một ngôn ngữ template tổng quát chỉ để thực hiện phép so sánh.

Một danh sách từ khóa bị cấm không đủ bảo vệ expression engine. Hãy xác định khả năng được phép (allowlist capabilities) và từ chối mọi cấu trúc khác.

## 12. Phân biệt các engine và cấu hình của chúng

Các template engine có cú pháp, model truy cập và cơ chế sandbox khác nhau. Không chuyển một cấu hình an toàn của engine này sang engine khác mà không kiểm tra tài liệu và runtime.

| Engine/nhóm | Điểm cần rà soát |
|---|---|
| Jinja2/Flask | Không compile source từ request; kiểm tra loader, autoescape, globals, filters, tests và sandbox policy. |
| Django Templates | Dùng template file do ứng dụng quản lý; tránh tạo template source từ input; kiểm soát custom tag/filter và context. |
| Twig | Kiểm tra loader, autoescape, sandbox extension, functions/filters và quyền include. |
| FreeMarker | Kiểm soát template loader, object wrapper, exposed methods, shared variables và class resolution. |
| Thymeleaf/Spring EL | Kiểm soát expression context, bean exposure, utility objects và khả năng truy cập method/bean. |
| Handlebars/Mustache | Kiểm soát helper, partial, dynamic lookup và cơ chế raw/unescaped output. |

Một số engine được thiết kế chủ yếu cho template do developer viết; chúng không phải sandbox an toàn cho source do người dùng cung cấp. Một số engine có sandbox hoặc restricted mode nhưng vẫn cần giới hạn object model, helper và tài nguyên. Hãy kiểm thử trên đúng phiên bản được triển khai, không chỉ dựa vào tên tính năng.

## 13. Xử lý lỗi và bảo vệ thông tin nội bộ

Lỗi parse hoặc render có thể chứa template path, expression, tên class, stack trace, biến context hoặc thông tin runtime. Trả nguyên lỗi cho người dùng có thể giúp dò cấu trúc ứng dụng và các capability được expose.

Thiết kế lỗi theo hai lớp:

- **Response bên ngoài:** mã lỗi ổn định và thông báo tổng quát, ví dụ template không hợp lệ hoặc không thể tạo nội dung.
- **Log nội bộ:** request ID, template ID/version, engine/version, mã lỗi, thời gian render và giới hạn bị vượt; redaction dữ liệu cá nhân và secret.

Không log toàn bộ context hoặc nội dung template do người dùng gửi theo mặc định. Nếu cần lưu template để điều tra, dùng kho lưu có kiểm soát truy cập, retention và audit. Không đưa stack trace vào email, báo cáo hoặc trang lỗi.

Đối với template do người dùng chỉnh sửa, validate và compile trong quy trình lưu riêng nếu phù hợp; trả lỗi cú pháp theo cách không tiết lộ internals. Tuy nhiên, compile thành công không có nghĩa template an toàn để chạy. Kiểm tra quyền và sandbox vẫn cần thiết tại thời điểm render.

## 14. Kiểm thử SSTI và expression evaluation

Kiểm thử cần xác minh cả ranh giới source/data, quyền của expression và giới hạn tài nguyên. Dùng probe không gây tác động, trong môi trường kiểm thử được phép; không cần thực hiện lệnh hệ thống, đọc file thật hoặc truy cập endpoint nội bộ để xác nhận SSTI.

### Test phân biệt source với data

- Gửi chuỗi văn bản thông thường có dấu ngoặc và ký tự đặc biệt; xác minh nó được hiển thị như dữ liệu.
- Truyền một biểu thức số học vô hại như `{{ 7 * 7 }}` trong trường dữ liệu; xác minh kết quả hiển thị là nguyên văn theo chính sách, không bị đánh giá lần thứ hai.
- Đặt cùng biểu thức trong template tĩnh do ứng dụng sở hữu; xác minh engine đánh giá theo đúng cú pháp và context dự kiến.
- Kiểm tra dữ liệu từ query, database, CMS, queue và file import đều đi vào model chứ không trở thành source.
- Xác minh không có đường code nào gọi compile/render-string trên input không tin cậy.

### Test quyền expression

- Template chỉ truy cập được các field đã đưa vào view model.
- Không truy cập được request, session, config, environment, service container hoặc ORM session nếu không được cho phép.
- Không gọi được method/helper ngoài allowlist.
- Không thể include template ngoài namespace được phép.
- Không thể truy cập file, network, process hoặc module runtime từ worker template.
- Template của tenant này không thể đọc hoặc include template của tenant khác.

### Test output và resource limits

- Autoescape được bật đúng cho template HTML/XML; raw output bị kiểm soát.
- URL, JavaScript, CSS và HTML attribute có encoder/chính sách riêng.
- Template lặp lớn, recursion sâu hoặc tạo output dài bị dừng theo ngưỡng.
- Timeout thực sự kết thúc worker hoặc job; tài nguyên được giải phóng.
- Queue/concurrency limit hoạt động khi có nhiều render đồng thời.
- Lỗi không trả stack trace, đường dẫn nội bộ, secret hoặc toàn bộ context.

Một test xác nhận không có SSTI cần kiểm tra hành vi ở sink thực tế. Chỉ tìm chuỗi render_template_string hoặc eval có thể bỏ sót wrapper tùy chỉnh; ngược lại, sự hiện diện của một API compile không tự chứng minh lỗ hổng nếu source là hằng số tin cậy. Review cả source, data flow, template loader và quyền object model.

## 15. Quy trình xử lý khi phát hiện template source không tin cậy

Nếu phát hiện một luồng đưa dữ liệu không tin cậy vào template source:

1. Xác định endpoint, tenant, template và nguồn dữ liệu có thể điều khiển source.
2. Ngừng compile/render source đó; thay bằng template tĩnh và data model.
3. Nếu chức năng cần custom template, chuyển sang DSL giới hạn hoặc worker cách ly.
4. Kiểm tra quyền ghi template, template loader, include path và helper đã expose.
5. Rà soát log, cache và nội dung đã lưu để xác định có template bị thay đổi hay không.
6. Rotate secret nếu có bằng chứng template đã chạy với quyền truy cập dữ liệu nhạy cảm.
7. Thêm regression test cho source/data boundary và resource limits.
8. Theo dõi lỗi render, timeout và các lần bị từ chối sau khi triển khai sửa chữa.

Không chỉ xóa template đáng ngờ rồi coi sự cố đã được xử lý. Cần kiểm tra persistence, quyền ghi, các bản sao trong cache và mọi nơi cùng sử dụng template hoặc data model đó.

## 16. Checklist triển khai

- [ ] Template source đến từ mã nguồn hoặc kho template có quyền ghi được kiểm soát.
- [ ] Input không tin cậy chỉ đi vào template data/model, không được nối vào source.
- [ ] Không compile/render chuỗi template do request, CMS hoặc tenant kiểm soát trong luồng thông thường.
- [ ] Template name, include và loader path được chọn qua allowlist.
- [ ] Data model là view model tối thiểu; không expose request, session, service container, ORM hoặc runtime object không cần thiết.
- [ ] Helper/filter được giới hạn, ưu tiên hàm thuần và không có tác dụng phụ.
- [ ] Autoescape được bật theo loại template và không bị bypass bởi raw/safe output tùy tiện.
- [ ] Không coi autoescape là biện pháp chống SSTI hoặc sandbox.
- [ ] Custom template dùng DSL giới hạn hoặc worker cách ly với quyền hệ điều hành tối thiểu.
- [ ] Sandbox được kết hợp với network/file/process restrictions và resource quotas.
- [ ] Có giới hạn CPU, RAM, timeout, recursion, iteration, output size, helper calls và concurrency.
- [ ] Lỗi render không lộ stack trace, template path, context hoặc secret.
- [ ] Có test benign expression trong data và template source để xác minh ranh giới.
- [ ] Có test object access, helper allowlist, include isolation, tenant isolation và resource exhaustion.
- [ ] Có audit template changes, versioning, dependency updates và regression tests.

## 17. Kết luận

SSTI xảy ra khi nội dung không tin cậy đi vào template source hoặc expression được đánh giá như mã. Giữ template tĩnh, truyền input qua data model có giới hạn và chọn template bằng allowlist là các kiểm soát cốt lõi. Autoescape bảo vệ một số ngữ cảnh output nhưng không ngăn expression evaluation. Nếu cần template do người dùng định nghĩa, dùng DSL nhỏ hoặc worker cách ly, giảm capability được expose và đặt giới hạn CPU, bộ nhớ, thời gian, recursion, output và concurrency. Kiểm thử phải xác minh ranh giới source/data, quyền expression và hành vi khi vượt ngưỡng trên đúng engine/runtime đang triển khai.
