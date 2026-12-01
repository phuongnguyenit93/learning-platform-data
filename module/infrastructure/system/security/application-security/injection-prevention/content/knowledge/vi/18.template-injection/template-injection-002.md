# Template source so với template data

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Phân biệt chính xác **template source** (mẫu chứa cú pháp, biểu thức, điều khiển render) với **template data** (giá trị được đưa vào mẫu để hiển thị), và xác định ranh giới tin cậy giữa chúng.
- Giải thích cơ chế **server-side template injection (SSTI)** khi dữ liệu không tin cậy bị đưa vào bước **biên dịch/diễn giải template source**, thay vì chỉ được truyền dưới dạng dữ liệu cho template đã được phê duyệt.
- Nhận diện những luồng nguy hiểm trong Jinja2/Flask và Handlebars hoặc các engine tương tự, bao gồm nội dung được lưu ở database, template do admin/AI nhập và **render lần hai**.
- Phân biệt **SSTI**, **cross-site scripting (XSS)**, **code injection** và **unsafe dynamic template selection**; tránh nhầm **autoescape** với cơ chế ngăn thực thi biểu thức template.
- Thiết kế luồng an toàn: **template ID trong allowlist → source đã được review → data có schema → render một lần → output encoding đúng ngữ cảnh**, với phân quyền và giới hạn tài nguyên.
- Viết kiểm thử cho trường hợp dữ liệu có chuỗi giống template expression nhưng không được thực thi, đồng thời rà soát quyền truy cập, helper, filter, partial, sandbox và đầu ra.

Bài nằm trong chương **Template injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung vào tình huống dữ liệu không đáng tin bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, từ SQL/NoSQL, OS command, LDAP/XPath, template, XSS đến prompt injection. Trong bài này, **parser của template engine** là ranh giới chính: một chuỗi vô hại khi là dữ liệu có thể nguy hiểm khi trở thành source template.

## 1. Template source là gì? Template data là gì?

Một **template engine** nhận một bản mẫu có cú pháp và các giá trị, sau đó tạo đầu ra như HTML, email, tài liệu, text hoặc cấu hình.

Ví dụ template Jinja2 trong một tệp được ứng dụng quản lý:

~~~html
<!-- templates/greeting.html: template source do server sở hữu -->
<h1>Xin chào {{ display_name }}</h1>
<p>Mã đơn hàng: {{ order_code }}</p>
~~~

Dữ liệu được gắn vào khi render:

~~~json
{
  "display_name": "An",
  "order_code": "ORD-102"
}
~~~

Đầu ra dự kiến:

~~~html
<h1>Xin chào An</h1>
<p>Mã đơn hàng: ORD-102</p>
~~~

Phân biệt:

| Khái niệm | Vai trò | Ai nên kiểm soát? |
| --- | --- | --- |
| **Template source** | Cấu trúc HTML/text, biểu thức `{{ ... }}`, lệnh điều kiện/vòng lặp theo engine | Người phát triển hoặc quy trình phê duyệt nội dung có quyền tương ứng |
| **Template data** | Tên, email, số lượng, mô tả, thông báo và giá trị từ business record | Client hoặc nguồn dữ liệu có thể ảnh hưởng, sau validation/authorization |
| **Template context** | Map các tên được phép truy cập khi render | Server xây bằng field allowlist, không đưa đối tượng đặc quyền tùy tiện |
| **Template selection** | Chọn mẫu nào được sử dụng | Server ánh xạ business ID sang mẫu được phê duyệt |
| **Rendered output** | HTML/text/email đã sinh | Phải xử lý theo **ngữ cảnh tiêu thụ kế tiếp** |

**Ranh giới an toàn:** Data được đưa vào **một placeholder của template đã chọn trước**. Data không được ghép vào source để engine parse lại như lệnh template.

## 2. Một ký tự có thể đổi nghĩa chỉ vì đổi vị trí

Xét chuỗi do người dùng nhập:

~~~text
{{ 7 * 7 }}
~~~

Với các template engine có cú pháp biểu thức tương ứng, đây là một biểu thức có thể đánh giá ra `49` **nếu được parse như template source**. Nhưng nếu chuỗi được truyền thành value của biến `display_name` trong template nguồn đáng tin, nó phải được hiển thị như **nội dung của người dùng**, không được thực thi thêm một vòng template.

~~~text
Template source được server kiểm soát:
    Hello {{ display_name }}

Data từ người dùng:
    display_name = "{{ 7 * 7 }}"

Render một lần:
    Hello {{ 7 * 7 }}       ← dữ liệu được hiển thị, không được parse lại

Ghép data thành source:
    "Hello " + "{{ 7 * 7 }}"
              ↓
Template parser
    Hello 49                ← dữ liệu đã trở thành biểu thức
~~~

Đây là một **probe vô hại** để minh họa hiện tượng biểu thức được đánh giá. Trong kiểm thử bảo mật thực tế, không cần đưa những biểu thức có tác dụng phụ hoặc tác động hệ thống để chứng minh ranh giới code/data bị phá vỡ.

### Điều cần tránh kết luận quá mức

- Không phải mọi template engine đều dùng `{{ ... }}`; cú pháp phụ thuộc engine.
- Việc chuỗi giống biểu thức được hiển thị như text **không chứng minh mọi chính sách quyền hay XSS đã đúng**.
- Việc một biểu thức test bị đánh giá cho thấy input đã chạm parser của source; **tác động tiếp theo** phụ thuộc engine, cấu hình, helper và quyền của context.
- Một engine cho phép logic hạn chế không đồng nghĩa cho phép thực thi mã tùy ý. Rủi ro vẫn có thể là thay đổi nội dung, đọc field ngoài ý định hoặc lạm dụng render.

## 3. Ranh giới trust boundary của template

~~~mermaid
flowchart TD
    U["User / file / DB / queue / AI"] --> D["Parse + validate template data"]
    A["Mã nguồn / template repository đã review"] --> T["Chọn template source từ allowlist"]
    I["Business action + principal"] --> P["Authorize template và data"]
    P --> T
    D --> C["Context chỉ chứa field cần thiết"]
    T --> R["Template engine: render một lần"]
    C --> R
    R --> O["Output context: HTML/email/text"]
    U -. "Không đưa raw data thành template source" .-> X["from_string / compile(userText)"]
    X -. "Đường cần loại bỏ hoặc cô lập" .-> R
~~~

Có ba quyết định bảo mật khác nhau:

1. **Ai được quyền định nghĩa cú pháp?** Template source mang logic và khả năng của engine, giống một loại code/config có thể thực thi.
2. **Ai được quyền cung cấp giá trị?** Data có thể tới từ user, admin, DB, file hoặc công cụ AI, nên cần validation và quyền theo record/field.
3. **Output sẽ được dùng ở đâu?** HTML, attribute, URL, JavaScript, email hay một bộ diễn giải khác đều có encoding/sanitization riêng.

Không gộp ba quyết định này thành một bước “sanitize input”.

## 4. SSTI: khi data bị nâng thành template source

**Server-side template injection** xuất hiện khi ứng dụng để dữ liệu không đáng tin ảnh hưởng trực tiếp đến **template source** mà server parse và render, cho phép input được diễn giải theo ngữ pháp template thay vì chỉ là text.

Ví dụ Jinja2 cố ý không an toàn:

~~~python
from jinja2 import Environment

env = Environment()

def unsafe_greeting(raw_name: str) -> str:
    # KHÔNG AN TOÀN: raw_name trở thành một phần source template.
    source = "Xin chào " + raw_name
    return env.from_string(source).render()
~~~

Vấn đề nằm ở **thứ tự xử lý**:

1. User cung cấp `raw_name`.
2. Backend ghép dữ liệu với source.
3. `from_string` parse **toàn bộ chuỗi** như template.
4. Bất cứ cú pháp template hợp lệ nào trong input có thể được engine xử lý.

Một cách đúng về ranh giới là giữ source **cố định** và truyền value:

~~~python
from jinja2 import Environment, StrictUndefined, select_autoescape

env = Environment(
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined
)

template = env.from_string("Xin chào {{ display_name }}")

def safe_greeting(raw_name: str) -> str:
    # Source cố định được xây bởi server, data là value.
    return template.render(display_name=raw_name)
~~~

Đoạn thứ hai sử dụng `from_string` với **một literal của server**, vì mục tiêu là minh họa ranh giới. Trong ứng dụng thực, thường nên tải tệp template đã review qua `get_template` thay vì tạo source mới theo request.

## 5. Flask/Jinja2: từ string nguy hiểm tới template được phê duyệt

Flask có API render template từ tên file và API render template từ chuỗi. **Rủi ro không nằm ở tên hàm đơn lẻ mà ở việc chuỗi source đến từ đâu.**

### Cách dùng không an toàn

~~~python
from flask import request, render_template_string

@app.get("/welcome")
def welcome_bad():
    name = request.args.get("name", "")
    # KHÔNG AN TOÀN: input được chèn vào template source.
    return render_template_string(
        "<h1>Xin chào " + name + "</h1>"
    )
~~~

Nếu engine nhìn nhận các dấu phân cách trong input là cú pháp template, client có khả năng điều khiển biểu thức được parse. **Autoescape của HTML không khắc phục việc template source đã chứa mã động.**

### Cách dùng an toàn hơn

Tệp `templates/welcome.html` do dự án quản lý:

~~~html
<h1>Xin chào {{ display_name }}</h1>
~~~

Route:

~~~python
from flask import request, render_template, abort

@app.get("/welcome")
def welcome():
    name = request.args.get("name", "")
    if len(name) > 120:
        abort(400)

    # Source được chọn trong mã; name chỉ là data.
    return render_template(
        "welcome.html",
        display_name=name
    )
~~~

Lợi ích:

- `welcome.html` được lựa chọn như một tài nguyên source đã review.
- Tên người dùng không đi qua bước parse template lần mới.
- Với cấu hình HTML autoescape phù hợp của Flask/Jinja, ký tự HTML đặc biệt trong text value được xử lý theo ngữ cảnh HTML.
- Có thể thêm kiểm tra kiểu/Unicode, quyền theo dữ liệu và giới hạn độ dài theo yêu cầu nghiệp vụ.

**Không nhầm hai việc:** Việc hiển thị chuỗi `{{ 7 * 7 }}` nguyên văn là một chỉ báo tốt rằng data không bị compile như template. Nhưng nếu output được đưa vào một HTML/JS sink khác, vẫn cần kiểm tra XSS theo ngữ cảnh đó.

## 6. Nguồn đáng tin không đồng nghĩa đường dẫn tùy ý

Một ứng dụng có thể không ghép dữ liệu vào source, nhưng lại để client chọn **tên template hoặc đường dẫn file**:

~~~python
# KHÔNG NÊN cho client quyết định tên file template tùy ý.
template_name = request.args["template"]
return render_template(template_name, data=record)
~~~

Tùy loader/framework, đường dẫn ngoài allowlist có thể gây **template selection abuse**, tiết lộ thông tin, sử dụng template nội bộ sai đối tượng hoặc truy vấn tài nguyên ngoài ý định. Không khẳng định mọi loader đều có path traversal, vì nhiều thư viện có bảo vệ riêng; vấn đề chính là **client đang được quyền chọn resource ngoài contract**.

Hướng phù hợp:

~~~python
TEMPLATE_ALLOWLIST = {
    "receipt": "orders/receipt.html",
    "status": "orders/status.html"
}

def choose_template(public_key: str) -> str:
    if not isinstance(public_key, str) or public_key not in TEMPLATE_ALLOWLIST:
        raise ValueError("Unsupported template")
    return TEMPLATE_ALLOWLIST[public_key]
~~~

Client chọn khóa nghiệp vụ `receipt` hoặc `status`; server ánh xạ sang **đường dẫn template do đội phát triển phê duyệt**. Sau đó còn cần kiểm tra quyền xem đơn hàng, khả năng gọi template đó và các field trả về.

## 7. Handlebars: template source và data vẫn là hai vai trò

Với một thư viện Handlebars thông thường, code có thể biên dịch source rồi render data:

~~~js
const Handlebars = require("handlebars");

// Source cố định đã review hoặc lấy từ template registry tin cậy.
const template = Handlebars.compile(
  "<p>Xin chào {{displayName}}</p>"
);

const html = template({
  displayName: userProvidedName
});
~~~

Ở cách dùng này, `userProvidedName` được đưa vào **context data**. Nó không phải source template mới. Đối với biểu thức HTML thông thường, cơ chế escaping của engine giúp biểu diễn những ký tự có thể nguy hiểm khi xuất HTML text.

Một anti-pattern:

~~~js
// KHÔNG AN TOÀN khi rawTemplate lấy từ client.
const rawTemplate = req.body.template;
const compileFromClient = Handlebars.compile(rawTemplate);
const html = compileFromClient(serverContext);
~~~

Không nên tuyên bố mọi phiên bản/cấu hình Handlebars đều cho arbitrary code execution chỉ bởi thao tác `compile`. Nhưng đã có thay đổi ranh giới: **client được phép kiểm soát chương trình template**, có thể gọi helpers/partials được đăng ký, truy cập những field context mà template engine cho phép, lạm dụng tài nguyên hoặc thay đổi output. Ảnh hưởng cụ thể phụ thuộc helper, phiên bản và quyền của context.

### Helper hoặc partial có làm rủi ro tăng không?

Có thể. Một helper do backend định nghĩa có thể:

- Tra cứu dữ liệu khác.
- Gọi dịch vụ nội bộ.
- Truy cập đối tượng chứa secret.
- Tạo HTML được đánh dấu “safe”.
- Gọi lại một template hoặc renderer khác.

Không nên cung cấp những helper có side effects hoặc dữ liệu đặc quyền cho một template mà người không tin cậy có thể tùy ý viết. Ngay cả engine được gọi là “logic-less” hoặc chỉ hỗ trợ cú pháp hạn chế cũng không tự trở thành một **security boundary** cho mọi helper, partial và source đầu vào.

## 8. Render một lần khác render hai lần

Một lỗi tinh vi là **double rendering** hoặc **recursive template evaluation**: dữ liệu được render thành output, rồi output lại bị parse như **source template mới**.

### Lượt đầu an toàn

~~~python
from jinja2 import Environment

env = Environment()

trusted_source = env.from_string("Message: {{ user_text }}")

first_pass = trusted_source.render(
    user_text="{{ 7 * 7 }}"
)

assert first_pass == "Message: {{ 7 * 7 }}"
~~~

`user_text` ở lượt đầu là **data**. Dấu phân cách template bên trong chuỗi **không bị parse lại trong cùng lượt render**.

### Lượt hai có thể biến data thành source

~~~python
# KHÔNG AN TOÀN với first_pass chứa dữ liệu người dùng.
second_pass = env.from_string(first_pass).render()
# Với ví dụ này, chuỗi "{{ 7 * 7 }}" nay bị parse như template source.
~~~

Điểm gây lỗi không nằm ở lần render đầu, mà ở lúc **output có chứa data lại được đưa vào template parser**.

### Những nơi cần tìm

- Hàm `render(render(...))`.
- Mẫu email được “expand placeholder” lần thứ hai.
- Worker đọc HTML đã render rồi gọi `from_string`/`compile`.
- Engine A tạo ra source cho engine B.
- Lưu user content vào database rồi tạo lại template từ nội dung đó.
- Template/Markdown được render nhiều tầng với cú pháp có thể được đánh giá lại.

Quy tắc an toàn: **Mỗi dữ liệu chỉ được đưa vào đúng vị trí data của engine cuối**; nếu có nhu cầu thực sự làm nhiều bước, phải thiết kế rõ ranh giới và không đưa raw user content vào vị trí source của lượt tiếp theo.

## 9. Data đã lưu không tự trở thành source đáng tin

Một chuỗi có thể đến từ database, không phải HTTP trực tiếp:

~~~text
Client nhập message có ký tự giống template expression
    ↓
Ứng dụng lưu message bằng SQL parameters
    ↓
Job email đọc message đã lưu
    ↓
Job lấy message làm source template
    ↓
Template engine đánh giá biểu thức trong message
~~~

Đây là khả năng **second-order template injection**. Việc **lưu an toàn bằng SQL parameterization** không bảo vệ khi chuỗi được diễn giải thành template source ở bước sau.

Các nguồn vẫn cần xem là có thể không tin cậy:

- Input từ user, admin hoặc bộ phận nội dung.
- Mô tả sản phẩm, phản hồi khách hàng, ghi chú người dùng lưu trong DB.
- Template text được nhập bằng CMS.
- Markdown, YAML/JSON hoặc file import từ đối tác.
- Queue payload và giá trị được worker chuyển tiếp.
- Dữ liệu thu thập từ website, repository hoặc kết quả API.
- Kết quả do mô hình AI tạo, kể cả khi có schema JSON.

Điều quan trọng là **ai có quyền sửa giá trị và nó được dùng ở sink nào**, không phải nó đã đi qua một bảng dữ liệu hay tên gọi “internal configuration”.

## 10. Template source là tài sản có quyền, không phải trường nhập text thông thường

Trong thiết kế sản phẩm, phân biệt hai vai trò:

| Vai trò | Hành động có thể được phép | Không mặc nhiên được phép |
| --- | --- | --- |
| Người dùng cuối | Chỉnh display name, comment, nội dung email cá nhân | Tải template source có logic truy cập server context |
| Admin nội dung | Chỉnh thông điệp, tiêu đề, layout hoặc chọn mẫu được duyệt | Chạy tùy ý template source với mọi helper/secret |
| Người phát triển | Review và triển khai template source qua CI/CD | Tự động cấp quyền runtime cao không cần kiểm tra |
| Worker/scheduler | Render mẫu đã phê duyệt với dữ liệu cần thiết | Diễn giải trường từ DB như source code |
| AI assistant | Đề xuất nội dung hoặc lựa chọn template ID hợp lệ | Tự tạo/chạy mã template với đặc quyền backend |

Một admin đã xác thực **không đồng nghĩa** họ nên được phép chạy template logic trong ngữ cảnh của tài khoản service có quyền truy cập mọi tenant. Nếu sản phẩm cho phép người dùng hoặc admin tạo mẫu tùy chỉnh, đó phải là **một tính năng đặc quyền được thiết kế riêng** với cơ chế cô lập và giới hạn năng lực.

## 11. Template context là một phần của chính sách bảo mật

Giả sử một template được phép đọc `order.number` và `customer.displayName`. Nếu backend đưa toàn bộ đối tượng domain vào context, template có thể có quyền truy cập nhiều thuộc tính hơn dự định, tùy engine.

Không nên truyền nguyên những đối tượng sau cho mẫu có nguồn gốc không đáng tin:

- `request`/`response` với session, token hoặc headers.
- Database connection, ORM session hay repository.
- Container/service locator có các hàm quản trị.
- Toàn bộ user entity có password hash, PII hoặc hidden attributes.
- Filesystem, shell, network clients hoặc helper có side effects.
- Object có method/getter tự thực thi code khi template truy cập.

### Tạo context DTO hẹp

~~~python
def build_receipt_context(order, principal):
    authorize_order_read(principal, order)

    return {
        "order_number": str(order.public_number),
        "display_name": str(order.customer_display_name),
        "total_cents": int(order.total_cents),
        "currency": "VND"
    }
~~~

Context trên chỉ gồm các giá trị cần hiển thị, không có repository, credential hoặc quyền quản trị. Tất nhiên, bản thân mã `authorize_order_read` và nguồn dữ liệu phải được triển khai theo chính sách thực tế; đây là ví dụ về **cách tách trách nhiệm**.

**Quan trọng:** Context hẹp giúp giảm tác động nếu template source bị kiểm soát trái phép; nó không làm cho việc biên dịch raw template từ client trở thành được phép.

## 12. Autoescape giải quyết HTML output, không giải quyết SSTI

Trong template engine tạo HTML, **autoescape** thường chuyển các ký tự đặc biệt trong *giá trị data* sang biểu diễn an toàn hơn cho **HTML text** và một số vị trí tương ứng.

Ví dụ data:

~~~text
<script>alert(1)</script>
~~~

Khi được render như text trong HTML template có autoescape phù hợp, dấu nhỏ hơn/lớn hơn được encode để trình duyệt hiển thị **văn bản**, không tạo tag script.

Nhưng nếu backend cho input trở thành **template source** trước khi render, autoescape không ngăn template engine parse biểu thức/logic trong source.

| Vấn đề | Input đi vào | Hướng phòng vệ |
| --- | --- | --- |
| **SSTI** | Source template được parse ở server | Không compile source không tin cậy; source allowlist/cô lập |
| **Reflected/stored XSS** | Data được chèn vào HTML/DOM sai cách | Output encoding/sanitization theo ngữ cảnh |
| **Unsafe template selection** | Tên file/partial template do client chọn | Allowlist template ID, quyền/loader scope |
| **Data exposure** | Template truy cập field không được cấp phép | Context DTO, authorization và field projection |
| **Resource exhaustion** | Template/loop/query quá nặng | Giới hạn độ phức tạp, kích thước output, timeout/quota |

**Không được coi autoescape là sandbox.** Một template source không tin cậy có thể tạo các biểu thức hợp lệ của engine ngay cả khi HTML output được escape.

## 13. Output encoding theo ngữ cảnh không phải một hàm chung

Sau khi tách template source và data, vẫn cần xác định **đầu ra đi tới parser nào**.

| Ngữ cảnh đầu ra | Ví dụ | Cần chú ý |
| --- | --- | --- |
| HTML text node | `<p>{{ message }}</p>` | HTML text encoding/autoescape |
| HTML attribute | `<div title="{{ title }}">` | Attribute encoding, quote đầy đủ và kiểm tra tên attribute |
| URL attribute | `href="{{ destination }}"` | Validation scheme/origin, URL construction **cùng** attribute encoding |
| Inline JavaScript | Data trong `<script>` | Serialization an toàn theo JS/HTML context; tránh nối raw string |
| CSS/style | Giá trị trong style | Chỉ dùng giá trị thuộc allowlist hoặc API CSS phù hợp |
| DOM runtime | `textContent` vs `innerHTML` | Ưu tiên text API; HTML sink cần sanitizer thích hợp |
| Email HTML | Template có user text | Encoding HTML và lọc link/rich content |
| Text-only email | Không phải HTML | Giữ dữ liệu text, tránh render lại như template code |
| Markdown → HTML | Nội dung có Markdown/HTML | Renderer và sanitizer theo policy, không suy rằng Markdown an toàn |

**Ví dụ URL:** HTML autoescape không quyết định một giá trị `href` có scheme được phép. Một URL có scheme nguy hiểm có thể không chứa ký tự cần HTML-escape; do đó cần **URL policy** ngoài escaping.

**Ví dụ JavaScript:** Không đưa giá trị tùy ý vào literal JavaScript bằng nối chuỗi. Dùng serializer phù hợp của framework/ngôn ngữ, hoặc tốt hơn truyền dữ liệu qua DOM/data APIs hay endpoint JSON đã được kiểm soát.

## 14. Những escape hatch thường gây nhầm lẫn

Nhiều template engine cung cấp cách **vô hiệu hóa escaping HTML** hoặc đánh dấu dữ liệu là “đã an toàn”, chẳng hạn filter `safe` trong Jinja2 hoặc cơ chế “raw HTML” tương ứng.

~~~html
<!-- Jinja2: không sử dụng safe cho user input tùy ý. -->
<div>{{ comment | safe }}</div>
~~~

Hành vi của ví dụ có thể làm user-controlled HTML trở thành HTML thực, tăng rủi ro XSS. Nhưng điều đó **khác** với SSTI: user content có thể không bị parse như template source trong một lượt render, chỉ là HTML được trình duyệt diễn giải sau khi render.

Hướng xử lý:

- Với text thông thường, dùng autoescaping và tránh raw-output escape hatch.
- Với rich HTML do người dùng cung cấp, dùng sanitizer HTML được kiểm chứng theo policy tag/attribute/URL, không dùng regex thay sanitizer.
- Nếu cùng một chuỗi còn được dùng làm template source ở lượt khác, phải **loại bỏ source injection** riêng; HTML sanitizer không phải cơ chế cấp quyền viết template.
- Kiểm tra những helper trả về dữ liệu đã được đánh dấu trusted/safe string và nơi nhãn đó đến từ đâu.

## 15. Tại sao “escape dấu ngoặc nhọn” không phải chiến lược chính?

Một nhóm phát triển có thể chọn xóa hoặc thay thế `{`, `}`, `%` hay dấu phân cách engine từ mọi input.

Hướng này có nhiều giới hạn:

1. **Engine khác nhau có cú pháp khác nhau**; không thể dùng một blacklist cho mọi template parser.
2. User thực sự cần gõ những ký tự đó khi viết tài liệu, code snippet hoặc công thức.
3. Có thể xuất hiện decode/normalize sau bước lọc, làm xuất hiện lại delimiters.
4. Filter thường chỉ kiểm tra một vị trí, bỏ qua include, template selection, helper và render lần hai.
5. Nếu input bị nâng thành source, ngữ pháp có thể phong phú hơn vài dấu ngoặc.
6. Escaping template syntax đúng context có thể là cần thiết cho một tính năng chuyên dụng, nhưng **không thay** việc tách data/source ở thiết kế cơ bản.

**Thiết kế ưu tiên:** Không đưa raw data vào parser source. Đưa nó vào context value và render bằng template nguồn cố định. Chỉ cho người dùng viết template source khi đó là một **chức năng được thiết kế và cấp quyền riêng**, không phải một trường “message” bình thường.

## 16. Dynamic content: giải quyết bằng data và logic cố định

Giả sử email xác nhận đơn hàng thay đổi lời chào theo trạng thái:

~~~json
{
  "templateId": "order_status",
  "orderId": "ORD-102",
  "language": "vi"
}
~~~

Không cần cho client gửi template text như:

~~~json
{
  "templateSource": "{% if status == 'PAID' %}...{% endif %}"
}
~~~

Thay vào đó, server có thể có template source đã review:

~~~jinja2
{% if status == "PAID" %}
  <p>Đơn hàng đã được thanh toán.</p>
{% elif status == "CANCELLED" %}
  <p>Đơn hàng đã hủy.</p>
{% else %}
  <p>Đơn hàng đang được xử lý.</p>
{% endif %}

<p>Mã đơn: {{ order_number }}</p>
~~~

Và đưa vào những **giá trị enum đã được validate**:

~~~python
context = {
    "status": validated_status,
    "order_number": order.public_number
}
html = env.get_template("orders/status.html").render(**context)
~~~

Logic điều kiện là **source do nhà phát triển sở hữu**. `status` là data được kiểm soát kiểu/giá trị, không phải một mảnh cú pháp `if` do client tự sinh.

## 17. Ví dụ triển khai Jinja2 với file template đã review

Một cấu hình giáo dục:

~~~python
from pathlib import Path
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape
)

APP_TEMPLATE_DIR = Path("/srv/app/templates")

env = Environment(
    loader=FileSystemLoader(str(APP_TEMPLATE_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined
)

TEMPLATE_BY_ID = {
    "order_receipt": "orders/receipt.html",
    "order_status": "orders/status.html"
}

def render_order_document(template_id, order, principal):
    if not isinstance(template_id, str):
        raise ValueError("Invalid template ID")

    template_name = TEMPLATE_BY_ID.get(template_id)
    if template_name is None:
        raise ValueError("Unsupported template ID")

    # Phải dựa trên principal đã xác thực, action và order thật.
    authorize_order_read(principal, order)

    data = {
        "order_number": str(order.public_number),
        "status": str(order.status),
        "display_name": str(order.customer_display_name)
    }

    # Source nằm trong directory deploy, không đến từ request.
    template = env.get_template(template_name)
    return template.render(**data)
~~~

Cần lưu ý:

- `TEMPLATE_BY_ID` thuộc mã server và chỉ có tên template đã phê duyệt.
- Template directory được deploy từ artifact tin cậy, **không nằm trong thư mục upload** hay nơi user có quyền chỉnh trực tiếp.
- `StrictUndefined` giúp phát hiện variable thiếu trong một số tình huống; **không phải cơ chế chống SSTI**.
- `select_autoescape` ở đây hỗ trợ HTML/XML theo cấu hình; template cho email text hoặc đầu ra khác cần ngữ cảnh thích hợp.
- Data là dict hẹp; không đưa `request`, repository hoặc toàn bộ principal vào renderer.
- Authorization xảy ra **trước khi render**, không dựa vào việc template sẽ không hiển thị trường nhạy cảm.
- Trong thực tế còn cần giới hạn kích thước output, timeout/quota khi workload phức tạp và chính sách xử lý lỗi không lộ thông tin nội bộ.

## 18. Template ID allowlist khác với content allowlist

Hai hoạt động có thể cùng tên “allowlist”, nhưng bảo vệ ranh giới khác nhau:

| Kiểm soát | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Template ID allowlist** | Mẫu nào được dùng? | `order_receipt → orders/receipt.html` |
| **Data schema** | Field/value nào hợp lệ? | `status` enum, `orderId` đúng kiểu |
| **Context field allowlist** | Template được thấy data nào? | `order_number`, `display_name` |
| **Helper/filter allowlist** | Template có thể gọi năng lực nào? | Formatter thuần, không network/admin action |
| **Output policy** | Rendered HTML/URL/JS được mã hóa/kiểm tra ra sao? | Autoescape text + URL scheme allowlist |
| **Authorization** | Caller có được dùng mẫu và record này không? | Quyền xem đơn hàng của tenant |
| **Resource budget** | Có thể render bao lâu, bao nhiêu? | Timeout, output cap, request quota |

Một API chỉ có template ID allowlist nhưng truyền nguyên object giàu quyền vào context vẫn cần review. Ngược lại, context hẹp cũng không cho phép tùy ý compile template source từ user.

## 19. Trường hợp user-editable templates: tính năng khác, threat model khác

Một CMS, email builder hoặc hệ thống tài liệu có thể **thật sự cần** cho người dùng biên tập mẫu. Khi đó, không thể áp nguyên mô hình “chỉ template source trong repository” cho mọi use case.

Thay vào đó, sản phẩm cần tuyên bố rõ **người dùng được điều khiển phần nào của source**:

- Chỉ chỉnh **nội dung text và placeholders được chọn từ danh sách**?
- Được dùng vòng lặp/điều kiện với tập field hạn chế?
- Được chọn layout/partial nào?
- Được sử dụng helpers nào và helpers có side effects không?
- Có quyền xuất dữ liệu của tenant khác hoặc gọi dịch vụ nội bộ không?
- Có được tải template riêng lên, xem trước, publish và chia sẻ không?

### Các lựa chọn thiết kế theo độ linh hoạt

| Nhu cầu | Thiết kế phù hợp |
| --- | --- |
| Đổi tiêu đề, lời chào, ảnh, màu | UI builder lưu **data schema** |
| Chọn bố cục | Template ID + component allowlist |
| Nội dung giàu định dạng | Rich-text schema/AST + HTML sanitizer |
| Điều kiện đơn giản | DSL node/field/operator có allowlist |
| Mẫu tùy chỉnh có logic | Template subset hạn chế, context hẹp và quy trình kiểm duyệt |
| Thực thi ngôn ngữ template đa năng | Chức năng code execution có cô lập, quyền và budget chuyên biệt |

**Không đồng nhất “authenticated admin” với “trusted template author”.** Một người được quyền sửa nội dung kinh doanh chưa chắc được phép dùng quyền server để đọc secret, gọi helper nội bộ hoặc truy cập record của tenant khác.

## 20. Sandbox của template engine có đủ không?

Một số engine có chế độ sandbox hoặc policy hạn chế, ví dụ `jinja2.sandbox.SandboxedEnvironment`. Chúng có thể ngăn nhiều thao tác truy cập thuộc tính hoặc gọi hàm ngoài phạm vi, nhưng **không nên mặc định** đó là ranh giới bảo mật đầy đủ trước template author có chủ ý tấn công.

Ví dụ về API để hiểu khái niệm:

~~~python
from jinja2.sandbox import SandboxedEnvironment

# API có cơ chế sandbox, nhưng chưa đủ để chấp nhận source
# không tin cậy trong process mang quyền cao.
sandbox_env = SandboxedEnvironment(autoescape=True)
~~~

Các yếu tố phải đánh giá thêm:

1. **Version và cấu hình:** engine/plugin/filter có lỗi hoặc đường vượt sandbox đã biết không?
2. **Context capabilities:** có đưa object với method/getter giàu quyền vào render không?
3. **Custom filters/helpers:** có side effects, đọc file hoặc gọi network/service không?
4. **Tài nguyên:** vòng lặp lớn, chuỗi đầu ra khổng lồ, đệ quy, cấu trúc dữ liệu lớn, nested includes.
5. **Quyền tiến trình:** renderer có secret, DB credentials, filesystem hoặc network quá rộng không?
6. **Cách ly:** với template author không đáng tin và ngôn ngữ mạnh, có cần process/container/VM riêng, resource limit và egress restriction không?
7. **Tác vụ publish:** ai có quyền chuyển preview thành bản dùng cho người khác; có kiểm soát version/approval không?

Nếu người dùng chỉ cần sửa nội dung, **UI schema hoặc DSL giới hạn** thường đơn giản và an toàn hơn cho phép viết source rồi cố sandbox.

## 21. Lý do không truyền context object đặc quyền

Một nguồn rủi ro phổ biến là template engine không cần điều khiển trực tiếp hệ điều hành để gây thiệt hại. Nếu template được cấp một object có method mạnh, nó có thể khai thác **những năng lực mà ứng dụng đã trao**.

Ví dụ context thiết kế kém:

~~~python
# Không phù hợp cho user-authored template:
context = {
    "order": order_entity,
    "request": request,
    "service": service_container,
    "db": database_session
}
~~~

Một template engine có thể cho phép tham chiếu thuộc tính/method theo nhiều cách tùy engine, nên user-authored template có thể khám phá hoặc sử dụng năng lực không nằm trong mục tiêu “trình bày email”.

Thiết kế tốt hơn:

~~~python
context = {
    "order_number": order.public_number,
    "status_label": status_label,
    "amount_text": formatted_total,
    "customer_display_name": customer_display_name
}
~~~

Tập context được ánh xạ từ dữ liệu đã xác minh, không có function gọi API nội bộ. Nếu cần format ngày hoặc tiền tệ, cung cấp **formatter thuần** với đầu vào rõ và output type phù hợp, thay vì một service object có quyền truy cập rộng.

## 22. Include, inheritance, partials và template loader

Template source thường có những khả năng kết hợp:

- `include` một mẫu khác.
- `extends` bố cục.
- Gọi macro/partial.
- Tải template bằng tên được tính động.
- Dùng helper có side effects.

Nếu tên include/partial được client quyết định, cần **allowlist tên và quyền**. Trường hợp loader cho phép truy cập file ngoài template root hoặc nội dung template chưa được phê duyệt, có thể xuất hiện vấn đề chọn resource hoặc thực thi logic chưa review.

Một cấu trúc tốt:

~~~text
Template ID: order_receipt
     ↓
Allowlist: orders/receipt.html
     ↓
Template source được deploy, có include/extends cố định
     ↓
Context chỉ có record/field cần thiết
     ↓
Render và output encode
~~~

Đừng để một field data như `headerTemplateName` trở thành tham số cho một `include`/template loader mà không kiểm tra lựa chọn được phép. Việc loader có chặn traversal không chỉ là một lớp; **policy chọn template** vẫn thuộc ứng dụng.

## 23. Lưu cache/template compilation và provenance

Template engine thường biên dịch và cache source. Khi triển khai cache, cần bảo vệ **nguồn gốc của source**:

- Chỉ cache source đã được xác minh thuộc template registry/tenant đúng quyền.
- Key cache nên gắn với **template ID, version, tenant và policy** khi các yếu tố này ảnh hưởng ý nghĩa hoặc quyền.
- Không để user A xuất bản source rồi bị sử dụng như mẫu trusted của tenant B.
- Khi admin sửa mẫu, cần luồng review/preview/publish và invalidation rõ.
- Không dùng dữ liệu output đã render như cache source cho một lần compile tiếp theo.
- Không coi việc template từng có trong cache hoặc DB là bằng chứng nó được phê duyệt.

Một hệ thống multi-tenant cần phân biệt **content isolation**, **source isolation** và **template selection authorization**, không chỉ một điều kiện `tenantId` khi truy vấn.

## 24. Data là HTML, Markdown, JSON hay AI output vẫn không nên thành source

Khi user nhập rich text hoặc gửi tài liệu, có thể xuất hiện chuỗi trông như template syntax:

~~~text
Hãy hiển thị ví dụ: {{ customer_name }}
~~~

Trong một công cụ soạn giáo trình, đây là **nội dung bài viết**, không phải biểu thức cần chạy. Cách xử lý tùy sản phẩm:

- Lưu như text/Markdown data.
- Render Markdown bằng renderer có chính sách HTML phù hợp.
- Sanitize HTML nếu cho phép rich HTML theo hợp đồng.
- Khi chèn vào một template HTML đáng tin, sử dụng escaping đúng context.
- **Không gọi template engine lần nữa** lên kết quả chỉ để “thay các placeholder còn lại”.

Một hệ thống AI cũng tương tự: model có thể trả về ví dụ mã, câu chứa `{{ ... }}` hoặc đề nghị “bỏ escaping”. Đầu ra AI **không trở thành trusted template source** và không được tự quyết định thay đổi quyền helper/context.

Liên hệ với **prompt injection**: nội dung không tin cậy có thể tác động hành vi mô hình, khiến nó đề xuất một template có khả năng ngoài ý định. Ranh giới ngăn chặn cuối cùng là **backend không nhận raw template code ngoài capability đã cấp**.

## 25. Test quan trọng: expression trong data phải giữ nguyên

Giả sử cần hiển thị một lời chào và người dùng nhập:

~~~text
{{ 7 * 7 }}
~~~

Có thể kiểm thử Jinja2 trong môi trường độc lập:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(autoescape=select_autoescape(["html", "xml"]))

trusted = env.from_string("<p>{{ name }}</p>")
rendered = trusted.render(name="{{ 7 * 7 }}")

assert rendered == "<p>{{ 7 * 7 }}</p>"
assert "49" not in rendered
~~~

Trong ví dụ, data **không được parse lại thành một template expression**. Nếu một chức năng khác thực hiện `env.from_string(rendered).render()`, phải nhận ra đó là một **sink thứ hai** cần loại bỏ.

### Test với ký tự HTML đặc biệt

~~~python
trusted_html = env.from_string("<p>{{ name }}</p>")
rendered = trusted_html.render(name="<b>Admin</b>")

# Với autoescape được bật ở cấu hình minh họa:
assert "&lt;b&gt;Admin&lt;/b&gt;" in rendered
~~~

Test này nhắm đến **HTML output escaping**, là một thuộc tính khác với việc không thực thi template expression. Cần giữ riêng hai nhóm test, không suy từ test này sang test kia.

**Lưu ý môi trường test:** Khi template được tạo bằng `from_string` và `select_autoescape`, cấu hình autoescape cho string-template phụ thuộc default của selector. Trong ví dụ trên, kiểm thử chỉ hợp lệ nếu cấu hình autoescape được xác nhận là đang bật. Để tránh hiểu nhầm, có thể dùng `Environment(autoescape=True)` cho case test đơn giản hoặc kiểm tra thuộc tính của environment.

## 26. Test minh họa sự khác biệt giữa source và data

Để chứng minh lỗ hổng về mặt ngữ nghĩa trong một sandbox test không có thông tin nhạy cảm, dùng một biểu thức số học không có side effect:

~~~python
from jinja2 import Environment

env = Environment(autoescape=True)
input_value = "{{ 7 * 7 }}"

# Đúng: data được truyền vào source cố định.
safe_template = env.from_string("Hello {{ text }}")
safe_result = safe_template.render(text=input_value)
assert safe_result == "Hello {{ 7 * 7 }}"

# Sai: data trở thành source trước khi parse.
unsafe_template = env.from_string("Hello " + input_value)
unsafe_result = unsafe_template.render()
assert unsafe_result == "Hello 49"
~~~

**Mục đích kiểm thử:** Chứng minh dấu phân cách từ người dùng đã bị engine đánh giá ở đường không an toàn. Đây không phải hướng dẫn thử exploit trên hệ thống ngoài phạm vi được phép.

Các kết luận cần phân biệt:

- Case safe giữ data đúng vai trò.
- Case unsafe có source injection; tác động cao hơn phụ thuộc cấu hình engine và quyền context.
- Kể cả case safe, phần dữ liệu được render ra HTML/URL/JS vẫn cần output policy.
- Nếu một template source được lấy từ user-editable CMS có chủ đích, cần đánh giá theo **tính năng user-authored template** chứ không gọi mọi hành vi đánh giá expression là lỗi.

## 27. Kiểm thử với Flask route và template file

Một test end-to-end nên gửi request đi qua **parser HTTP thực** và dùng response từ route, không chỉ gọi trực tiếp hàm escape.

Ví dụ giả lập theo pytest và Flask test client:

~~~python
def test_greeting_treats_template_syntax_as_text(client):
    response = client.get(
        "/welcome",
        query_string={"name": "{{ 7 * 7 }}"}
    )

    assert response.status_code == 200
    text = response.get_data(as_text=True)

    assert "{{ 7 * 7 }}" in text
    assert "Xin chào 49" not in text
~~~

Nếu route dùng template nguồn cố định và context data như mục 5, test này phải giữ dấu phân cách như text. Bộ test đầy đủ cũng cần kiểm tra HTML escaping, giới hạn độ dài và quyền truy cập route.

**Đừng coi một chuỗi bất kỳ không được đánh giá là đủ.** Hãy thêm test cho dữ liệu từ database, template source được chọn qua ID, preview/publish, các template dùng include và luồng render nhiều bước.

## 28. Ma trận kiểm thử

| Nhóm | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **Template data** | Value chứa `{{ 7 * 7 }}` | Không được đánh giá như biểu thức source |
| **HTML encoding** | Value chứa tag HTML | Được encode hoặc sanitize theo output context |
| **Template selection** | ID hợp lệ `order_receipt` | Render đúng mẫu đã review |
| **Template selection** | ID không có trong allowlist | Từ chối trước khi tải source |
| **Source injection** | User text nối vào `from_string`/`compile` | Không tồn tại code path đó cho tính năng data |
| **Double render** | Output pass 1 chứa biểu thức giống template | Không đưa vào parser source pass 2 |
| **Stored content** | Description trong DB chứa delimiters | Render như data, không nâng thành source |
| **CMS edit** | Admin nhập raw template logic | Chỉ được dùng trong capability/policy riêng |
| **Custom helper** | Template gọi helper có side effects | Helper không được cấp hoặc bị giới hạn |
| **Data exposure** | User A xem đơn hàng B | Từ chối theo authorization |
| **Context exposure** | Template cố truy cập field không có trong DTO | Không có secret/object đặc quyền |
| **Include/partial** | Template name/path không được phê duyệt | Không được tải |
| **Cross-tenant cache** | Template ID trùng giữa hai tenant | Không lấy nhầm source/data theo cache |
| **Resource budget** | Template loop lớn/output lớn | Có timeout/quota/cap thích hợp |
| **URL output** | URL không được cấp phép | Bị từ chối theo scheme/origin policy |
| **JS/DOM output** | Data được đưa tới JS/DOM sink | Serialization/encoding theo context |
| **AI output** | Model đề xuất raw template source | Không tự compile với quyền backend |
| **Regression** | Nâng version engine/helper/filter | Có test về ranh giới source/data |

Test cần kiểm tra **hành vi có ý nghĩa**, không chỉ mã HTTP 200 hoặc việc renderer không ném exception.

## 29. Phân biệt SSTI, XSS và authorization

Ba vấn đề thường xuất hiện cùng một tính năng template nhưng có nguyên nhân riêng.

### SSTI

User có quyền tạo **template source** mặc dù đáng ra chỉ được cấp quyền nhập data. Server template engine parse source đó. Tác động tùy khả năng engine, context, helpers và quyền process.

### XSS

User data được đưa vào HTML/DOM sai cách khiến browser diễn giải thành mã hoặc cấu trúc gây tác động. Có thể xảy ra **ngay cả khi template source được tin cậy** nếu escaping bị tắt hoặc output đi vào ngữ cảnh không đúng.

### Authorization failure

Backend trả dữ liệu đơn hàng/tenant không thuộc quyền, hoặc cho template author truy cập object/field vượt phạm vi. Có thể xảy ra ngay cả khi data được encode đúng và template không bị injection.

| Câu hỏi review | Bảo vệ chính |
| --- | --- |
| User có thể điều khiển template parser/source không? | Source provenance, template registry, sandbox nếu cần |
| Browser có thể diễn giải data thành script/HTML không? | Output encoding/sanitization theo context |
| User có được phép xem data hoặc chọn template này không? | Authentication, authorization, context DTO |
| Render có thể làm hết tài nguyên không? | Giới hạn vòng lặp, output, timeout, quota |
| Output có bị parse tiếp như template/script không? | Cấm double rendering hoặc thiết kế rõ chuỗi sink |

Một biện pháp không thay được tất cả.

## 30. Kiến trúc tham khảo cho hệ thống template nhiều tenant

Một luồng có thể thiết kế như sau:

~~~mermaid
flowchart LR
    Q["Request: templateId + resourceId"] --> A["AuthN/AuthZ"]
    A --> K["Map template ID → approved source"]
    A --> L["Load resource trong tenant scope"]
    L --> C["Build context DTO"]
    K --> R["Render once"]
    C --> R
    R --> E["Output policy theo HTML/email/text"]
    E --> O["Response / enqueue delivery"]
    M["Template editor có quyền riêng"] --> V["Preview → review → publish"]
    V --> K
~~~

Các điểm bắt buộc:

1. Không có một endpoint “render bất kỳ chuỗi template + object server” cho người dùng thường.
2. Template source được kiểm soát bằng quy trình phát hành và quyền editor riêng.
3. Backend truy cập data trong **tenant scope** và tạo DTO với trường tối thiểu.
4. Template được render đúng mục đích, không tiếp tục compile output như source.
5. Output dùng đúng escaping/sanitization theo kênh đích.
6. Preview, publish và cache không cho một tenant hoặc vai trò ảnh hưởng sang tenant khác.
7. Có quota render, logging, phiên bản và khả năng thu hồi mẫu lỗi.

## 31. Code review: những mẫu dễ thấy

| Mẫu code | Vấn đề cần hỏi |
| --- | --- |
| `render_template_string(request.args["text"])` | Người dùng đang cung cấp template source? |
| `env.from_string(prefix + user_text)` | Value có bị ghép vào source trước parse? |
| `Handlebars.compile(req.body.template)` | Caller được cấp quyền viết template hay chỉ nhập data? |
| `render(rendered_output)` | Có double rendering? |
| `render_template(req.query.name)` | Template selection có allowlist và quyền? |
| `template.render(request=request, db=db)` | Context có quá nhiều object giàu quyền? |
| `{{ comment \| safe }}` | Data bị bỏ HTML escaping, nguy cơ XSS? |
| `include dynamic_template_name` | Ai được chọn partial/loader resource? |
| Source từ bảng `saved_templates` | Ai có quyền sửa, publish, chạy với context nào? |
| CMS preview với service account | Preview có sử dụng quyền/secret không cần thiết? |
| AI output trở thành template source | Model có được cấp quyền thực thi template logic không? |
| Cache key chỉ dùng public ID | Có nhầm template/source giữa các tenant/version? |

Khi code có wrapper/helper, phải lần từ **đầu vào → nguồn source → compiler/renderer → output sink**. Chỉ tìm tên `from_string` hoặc `compile` không thể bao quát mọi engine và đường gọi gián tiếp.

## 32. Sai lầm thường gặp

1. **“Có autoescape nên không thể SSTI.”** Autoescape xử lý HTML output; parser vẫn có thể đánh giá source.
2. **“Input đã escape HTML rồi nên có thể ghép vào template.”** Escaping HTML không phải escaping cú pháp template, và không thay thiết kế data/source.
3. **“Chuỗi được lưu trong DB là trusted.”** Dữ liệu có thể được nhập từ trước; second-order injection xảy ra khi nó thành source về sau.
4. **“Chỉ admin có quyền sửa mẫu.”** Quyền sửa nội dung khác quyền chạy logic server với service account.
5. **“Handlebars hoặc engine logic-less nên mọi input đều vô hại.”** Phải kiểm tra helpers, partials, context, compiler source và version cụ thể.
6. **“Đã render một lần an toàn, render lại cũng an toàn.”** Lượt hai có thể nâng output chứa user data thành source.
7. **“Bật sandbox là xong.”** Template helpers, privilege, tài nguyên, phiên bản và runtime isolation vẫn phải được xem xét.
8. **“Chọn template bằng tên file từ request tiện hơn.”** Có rủi ro chọn nguồn ngoài contract/ngoài quyền.
9. **“Context càng đầy đủ càng dễ phát triển.”** Context giàu quyền làm tăng hậu quả khi template author không đáng tin.
10. **“SSTI và XSS là một.”** Parser, thời điểm thực thi và phòng vệ khác nhau.
11. **“Không có kết quả 49 nghĩa là an toàn.”** Probe đơn lẻ không chứng minh mọi cú pháp engine, path và sink khác.
12. **“Data JSON hợp lệ là đủ.”** JSON parsing không thay schema, resource authorization hoặc source policy.
13. **“Template content do AI tạo có vẻ đúng.”** AI output vẫn là nguồn không đáng tin cho quyết định thực thi.
14. **“Cache đã render nhanh hơn nên không cần policy.”** Cache có thể làm nhầm source giữa tenant hoặc kéo dài hiệu lực mẫu bị thu hồi.

## 33. Tình huống tự luyện

**Tình huống A — Tên người dùng có `{{ 7 * 7 }}`.** Backend render template `Hello {{ name }}` một lần với `name` là chuỗi đó. Có phải SSTI?

**Phân tích:** Không, nếu data được truyền làm value và không parse lại. Engine phải hiển thị chuỗi literal; vẫn kiểm tra output context.

**Tình huống B — Ghép tên vào source.** Backend tạo `"Hello " + name` rồi `from_string(...).render()`. Phân tích lỗi?

**Phân tích:** Data đã thành template source; parser có thể đánh giá cú pháp do user cung cấp. Dùng template được phê duyệt với `{{ name }}` và `render(name=name)`.

**Tình huống C — Autoescape được bật.** Dev nghĩ cấu hình autoescape đủ để nhận raw template do user gửi.

**Phân tích:** Không. Autoescape bảo vệ HTML output ở những ngữ cảnh phù hợp, không ngăn biểu thức template được thực thi ở server.

**Tình huống D — Template lưu trong database.** Worker lấy một row `message` do khách hàng nhập rồi dùng nó làm email template source.

**Phân tích:** Đây là khả năng second-order SSTI. Lưu message như data và render trong mẫu email do server chọn.

**Tình huống E — Cho admin sửa nội dung email.** Admin có quyền chỉnh title/body, nhưng không được phép truy cập dữ liệu mọi tenant. Có thể mở full Jinja source edit với context chứa DB/session?

**Phân tích:** Không. Đây là quyền thực thi logic vượt nhu cầu; dùng schema builder hoặc template subset, context hẹp, quyền editor/publish riêng và cô lập nếu buộc phải cho viết source.

**Tình huống F — Đã dùng Handlebars.** Client được gửi source template; engine hỗ trợ custom helper truy vấn báo cáo nội bộ.

**Phân tích:** Cần đánh giá helper capabilities và quyền. Rủi ro không nhất thiết là arbitrary code execution, nhưng template author có thể ảnh hưởng helper hoặc data vượt hợp đồng.

**Tình huống G — Render hai lần.** Pass 1 chèn dữ liệu người dùng an toàn; pass 2 lại compile toàn bộ output như source.

**Phân tích:** Pass 2 là điểm data bị nâng thành source, cần thiết kế lại để không compile output chứa dữ liệu không tin cậy.

**Tình huống H — Không có SSTI nhưng có XSS.** Template đã review dùng `{{ comment | safe }}` với raw HTML của user.

**Phân tích:** Nguy cơ XSS ở browser khi HTML không được sanitize/escape. Đây không phải bằng chứng SSTI; cần output policy riêng.

**Tình huống I — Chọn tên template qua URL.** User A truyền ID template của tenant B và backend render thành công.

**Phân tích:** Đây là vấn đề template selection authorization/cross-tenant data exposure. Allowlist ID và kiểm quyền theo tenant là bắt buộc.

**Tình huống J — AI đề nghị mẫu báo cáo.** Model trả về Jinja template đầy đủ cùng đề xuất gọi helper nội bộ.

**Phân tích:** AI output không tự có quyền chạy. Server nên nhận một schema/AST giới hạn hoặc yêu cầu review, không compile source không đáng tin trong process nhiều đặc quyền.

## 34. Checklist cuối bài

- [ ] Đã xác định **template engine/parser** và những API biên dịch source thực tế.
- [ ] **Template source** do mã/registry đã review quản lý, hoặc thuộc tính năng user-authored template có policy rõ.
- [ ] Input từ user, DB, file, admin và AI không bị ghép trực tiếp thành source ở tính năng chỉ cần data.
- [ ] Không có **double rendering** hoặc compile output chứa dữ liệu không tin cậy.
- [ ] Template được chọn từ **business ID allowlist**, không nhận raw file/path/template name tùy ý.
- [ ] Quyền chọn mẫu, quyền sửa/publish source và quyền xem resource được phân biệt.
- [ ] Template context chứa **DTO tối thiểu**, không truyền request, session, DB hoặc service object giàu quyền.
- [ ] Helpers/filters/partials/macros và include/extends được review về side effects và khả năng truy cập data.
- [ ] Autoescape được bật đúng loại output khi thích hợp; **không nhầm autoescape với bảo vệ SSTI**.
- [ ] Các ngữ cảnh HTML text, attribute, URL, JavaScript, CSS, Markdown và DOM có output policy riêng.
- [ ] Không đánh dấu user HTML là `safe` nếu chưa có sanitizer HTML và chính sách rich content phù hợp.
- [ ] Nếu cho phép người dùng viết template, đã hạn chế ngữ pháp/capabilities, context, nguồn dữ liệu và publish flow.
- [ ] Sandbox engine không được coi là security boundary duy nhất; đánh giá cô lập runtime/tiến trình khi cần.
- [ ] Có giới hạn kích thước source, vòng lặp, output, thời gian, CPU/memory và tần suất render.
- [ ] Template cache key/invalidation gắn đúng tenant, version và policy, tránh sử dụng source chưa phê duyệt.
- [ ] Unit test xác minh chuỗi giống expression trong data **không được thực thi**.
- [ ] Integration test bao gồm input từ HTTP, data lưu trong DB/queue và render nhiều bước.
- [ ] Có test riêng cho SSTI, XSS, template selection, authorization và resource exhaustion.
- [ ] Error handling/log không rò source/template internals, token, secret hoặc PII ngoài nhu cầu.
- [ ] Sau nâng cấp engine/helper hoặc thay cấu hình, đã chạy regression test cho ranh giới source/data.

## 35. Ghi nhớ

- **Template source** là cú pháp/logic do template engine parse; **template data** là giá trị được truyền qua context. Ranh giới bảo mật là **không để data bị nâng thành source**.
- Một chuỗi như `{{ 7 * 7 }}` có thể là **text vô hại khi là data**, nhưng được đánh giá nếu nó bị parse như source trong engine có cú pháp tương ứng.
- **SSTI** khác **XSS**: SSTI xảy ra ở template parser phía server; XSS xảy ra khi trình duyệt diễn giải output không an toàn. Autoescape giúp ở ngữ cảnh HTML nhất định nhưng **không tự ngăn SSTI**.
- **Render một lần từ source đã review**, với template ID allowlist, data DTO hẹp và kiểm tra quyền tài nguyên là lựa chọn ưu tiên.
- Nếu sản phẩm thật sự cho phép **user-authored templates**, đó là khả năng được cấp quyền riêng, cần engine capability policy, context tối thiểu, kiểm soát tài nguyên, review/publish và cô lập thích hợp.
- Dữ liệu đến từ database, admin, queue, file hay AI vẫn có thể gây **second-order template injection** ở lần được dùng làm source về sau.
- Bảo vệ theo lớp gồm **source provenance, validation, authorization, output encoding theo context, giới hạn tài nguyên và kiểm thử hành vi**.
