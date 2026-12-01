# SSTI test: kiểm thử Server-Side Template Injection có kiểm soát

> **Chương:** Template injection  
> **Bài học:** SSTI test  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích **Server-Side Template Injection (SSTI)** và phân biệt nó với XSS, HTML injection và các lỗi cú pháp template thông thường.
2. Xác định **source → transformation → template compilation/rendering sink → output/side effect**, kể cả khi dữ liệu đã lưu rồi được sử dụng lại.
3. Thiết kế **probe không phá hoại** và tiêu chí pass/fail để xác nhận liệu một chuỗi từ người dùng có bị đánh giá như cú pháp template hay không.
4. Kiểm thử an toàn với Jinja2/Flask, Nunjucks, EJS, Twig, FreeMarker và các nhóm engine khác mà không áp dụng một payload chung cho mọi ngôn ngữ.
5. Viết unit/integration/regression tests chứng minh **template source do server kiểm soát, input chỉ là biến dữ liệu**.
6. Đánh giá template preview, email, CMS, report, custom templates, tên template động, filters, includes và plugin contexts.
7. Phân biệt **không bị SSTI**, **output được encode chống XSS**, **template có quyền tối thiểu** và **authorization** — bốn yêu cầu bổ sung chứ không thay nhau.

## 1. SSTI là gì và vì sao cần kiểm thử?

**Server-Side Template Injection** là lỗ hổng khi dữ liệu không tin cậy được đưa vào **mã nguồn template** hoặc thành phần có khả năng điều khiển ngôn ngữ template, khiến template engine diễn giải nó như biểu thức/chỉ thị thay vì text dữ liệu.

Trong nhiều hệ thống web, template engine tạo HTML, email, PDF, XML, file cấu hình, report hoặc thông báo từ một **mẫu tin cậy** cùng **biến dữ liệu**.

Ví dụ Jinja2 template do đội phát triển quản lý:

```jinja2
<p>Xin chào {{ display_name }}</p>
```

Nếu `display_name` là giá trị từ request, engine sẽ thay vào vùng biến. Tên hiển thị chứa chuỗi giống cú pháp Jinja2 vẫn phải được xử lý như **dữ liệu**.

SSTI xuất hiện khi lập trình viên **dựng template source từ input**:

```python
# Ví dụ không an toàn: phần dữ liệu user trở thành template source.
template_source = "<p>Xin chào " + display_name + "</p>"
html = environment.from_string(template_source).render()
```

Một giá trị giống cú pháp template có thể bị đánh giá trong lần `from_string(...).render()` này.

Vì vậy, kiểm thử SSTI không đơn thuần là “gửi dấu ngoặc nhọn”. Nó cần xác nhận:

- Dữ liệu nằm ở **đúng vị trí ngữ nghĩa**, không được compile/evaluate như source.
- Người dùng không được chọn các capability template engine ngoài quyền.
- Ứng dụng phân biệt kết quả hợp lệ, lỗi parser và side effect không mong đợi.
- Những đường đi không trực tiếp từ HTTP (DB, queue, import, LLM output) cũng có phòng vệ tại sink.

**Không phải ứng dụng dùng template engine đều có SSTI.** Truyền input vào context của một template cố định là cách dùng thông thường; rủi ro phát sinh khi input ảnh hưởng tới **source hoặc cấu trúc thực thi** của template.

## 2. Ba khái niệm khác nhau: template, data, output

Một hệ thống có thể được mô tả bằng ba phần:

| Thành phần | Ví dụ | Ai được phép quyết định? |
|---|---|---|
| **Template source** | `<p>Hello {{ name }}</p>` | Đội phát triển hoặc template author được phân quyền |
| **Data/context** | `name = "An"` | Người dùng/service có thể cung cấp, theo schema |
| **Rendered output** | `<p>Hello An</p>` | Engine tạo; cần encode/validate theo nơi sử dụng |

Một lỗi điển hình là **nâng cấp data thành template source**:

```text
Dữ liệu từ người dùng
        |
        v
Nối vào template text
        |
        v
Engine biên dịch template mới
        |
        v
Biểu thức/chỉ thị trong dữ liệu có thể được đánh giá
```

Luồng thiết kế an toàn:

```text
Template source cố định/được phê duyệt
        |                         Dữ liệu không tin cậy
        |                                    |
        v                                    v
Template loader                      Schema validation
        |                                    |
        +---------------+--------------------+
                        |
                        v
              render(template, context)
                        |
                        v
              Output encoding đúng context
                        |
                        v
                 HTML/email/report
```

**Truyền một string qua escape HTML không tự tách được source khỏi data** nếu trước đó đã ghép string vào source và đưa qua template parser. Khi engine biên dịch, những ký hiệu cú pháp đã có cơ hội được hiểu như code.

## 3. Mô hình source → sink cho SSTI

Các **nguồn không tin cậy** phổ biến:

- Query parameter, path, JSON body, form field, file upload.
- Tên hiển thị, comment, phần mô tả sản phẩm, nội dung email.
- Nội dung báo cáo/CMS do editor hoặc khách hàng tạo.
- Tùy chỉnh thông báo, chữ ký email và template preview.
- Giá trị từ database/cache, message queue, webhook, import CSV/JSON.
- Nội dung do plugin, công cụ hoặc mô hình AI tạo.

Các **sink và điểm xem xét**:

- Python Jinja2 `Environment.from_string(...)` và `Template(...)` khi nhận source động.
- Flask `render_template_string(...)` nếu đối số template được lắp từ dữ liệu ngoài.
- Nunjucks `renderString(...)` khi nguồn template không đáng tin.
- EJS `render(...)` với template source do client cung cấp.
- Twig `createTemplate(...)` hoặc cơ chế load/compile template tùy môi trường.
- FreeMarker `Template` từ string/reader động hay template loader nhận nội dung user.
- Xử lý một template name/path không tin cậy để lựa chọn template ngoài allowlist.
- Các expression/template engines trong email, document converter, PDF/report generator, workflow và CMS.

**Không có quy tắc rằng tên hàm `render` tự nó nguy hiểm.** Cần truy nguồn **argument nào là template source**, **argument nào là data model** và engine thực sự làm gì.

## 4. SSTI khác XSS như thế nào?

Cả hai có thể xuất hiện trong ứng dụng render HTML nhưng khác interpreter và ranh giới tin cậy.

| Tiêu chí | SSTI | XSS |
|---|---|---|
| Nơi diễn giải nguy hiểm | Template engine ở server | Trình duyệt/DOM ở client |
| Nguyên nhân | Data được biên dịch thành template source hoặc điều khiển biểu thức | Data vào HTML/JS/DOM dưới dạng nội dung thực thi |
| Hậu quả có thể | Thay logic template, lộ dữ liệu/đối tượng server, tác động mạnh hơn tùy engine/capability | Script chạy trong origin, hành động theo quyền phiên |
| Phòng vệ chính | Template đáng tin, context binding, hạn chế capability | Output encoding theo ngữ cảnh, DOM text APIs, sanitizer nếu cần HTML |
| Autoescape giải quyết? | **Không tự ngăn** input bị compile thành source | Giúp giảm XSS trong các HTML output contexts được hỗ trợ |
| Kiểm thử | Text có cú pháp template có bị engine evaluate? | Text có tạo markup/script trong browser? |

Ví dụ input:

```text
SSTI_PROBE_{{ 7 * 7 }}_END
```

Trong một template Jinja2 được xây **đúng**, nếu đây là giá trị của `name`, output vẫn phải mang **chuỗi literal** `{{ 7 * 7 }}` (dù các ký tự HTML khác có thể được encode theo context). Nếu đoạn này trở thành template source, phép nhân có thể được engine tính ra `49`.

Đây là probe **giá trị vô hại** cho engine hỗ trợ cú pháp tương ứng, không phải payload khai thác hệ thống. Nó không chứng minh có quyền đọc file hay thực thi OS command.

Một trang cũng có thể **không bị SSTI nhưng bị XSS** nếu output được nhúng vào HTML mà không encode. Hai bộ test phải độc lập.

## 5. Khái niệm oracle trong kiểm thử SSTI

Để test có ý nghĩa, phải chỉ rõ **oracle**: điều gì chứng minh kết quả đúng/sai.

Với một input đã biết thuộc vị trí **data**, oracle có thể là:

1. Text giống cú pháp template **không bị đánh giá**.
2. Kết quả render bảo toàn **giá trị dữ liệu** theo encoding kỳ vọng.
3. Không có exception/template error khi dữ liệu hợp lệ chứa dấu đặc biệt.
4. Không tạo side effect ngoài hợp đồng.
5. Template được chọn vẫn là template do server phê duyệt.
6. Không có thay đổi ở khả năng đọc secret, file hoặc network.

Với một feature **cho phép tạo template** (ví dụ CMS cho editor), oracle khác:

1. Chỉ role được phép mới có thể **tạo/sửa/publish** template.
2. Template editor có cú pháp/ngôn ngữ và capability đã được **giới hạn rõ**.
3. Một template preview không tự được xuất bản hoặc chạy bằng quyền production admin.
4. Khi render, context chỉ có những field/helper được phép.
5. Template không thể vượt sandbox hoặc truy cập host resources ngoài hợp đồng.
6. Resource limits, logging và output validation hoạt động đúng.

**Pass** không có nghĩa “không thấy `49` ở response”. Có thể probe không tới sink, bị cache, được engine khác xử lý, bị encode, hoặc test sai nơi. Kết luận cần kết hợp **dataflow, mã nguồn, behavior và quyền thực tế**.

## 6. Probe không phá hoại: mục đích và giới hạn

Probe hợp lý ở môi trường kiểm thử được phép là **một chuỗi có cú pháp template đơn giản nhưng không có side effect**.

Ví dụ với một số engine có cú pháp biểu thức kiểu Jinja2:

```text
TEMPLATE_MARKER_A_{{ 7 * 7 }}_Z
```

Kỳ vọng ở vị trí data:

```text
TEMPLATE_MARKER_A_{{ 7 * 7 }}_Z
```

Nếu giá trị vô tình bị compile dưới Jinja2, engine có thể đưa ra:

```text
TEMPLATE_MARKER_A_49_Z
```

**Cần thận trọng khi diễn giải:**

- Cú pháp `{{ ... }}` có ý nghĩa khác nhau tùy engine; với một số template engines, phép nhân không được hỗ trợ trong expression.
- Input có thể bị xử lý trước bởi sanitizer, markdown renderer, front-end template hoặc proxy.
- HTML encoding có thể thay biểu diễn output nhưng **không đồng nghĩa** engine đã/không evaluate.
- Chuỗi `49` có thể tình cờ xuất hiện vì nội dung có sẵn; marker ngẫu nhiên, đối chiếu baseline và request ID giúp giảm nhầm lẫn.
- Input có thể đi vào một **template đã biên dịch trước** dưới dạng context data, đây là thiết kế đúng.
- Một lỗi parser không tự chứng minh code execution hoặc mức tác động.

Không cần thử payload thực thi lệnh, đọc file mật khẩu hoặc gửi dữ liệu ra ngoài để xác nhận **trust boundary**. Với hệ thống không thuộc quyền kiểm thử, không gửi probe vào production.

## 7. Chọn probe theo đúng template engine

Không tồn tại một payload áp dụng cho tất cả các engine:

| Nhóm engine | Cú pháp/khả năng thường gặp | Cách kiểm thử phù hợp |
|---|---|---|
| Jinja2/Flask | Biểu thức `{{ ... }}`, statement `{% ... %}` | Dùng biểu thức đơn giản hỗ trợ bởi Jinja2 trên fixture |
| Twig (PHP) | Biểu thức `{{ ... }}` và cú pháp riêng | Xác minh parser/version, dùng probe không side effect |
| Nunjucks | Phong cách gần Jinja | Kiểm thử behavior engine thực tế, tránh suy chung mọi phiên bản |
| EJS | Tags `<%= ... %>`, `<% ... %>` | Dùng marker không nguy hiểm theo EJS, không giả định `{{...}}` có tác dụng |
| FreeMarker | Directive và interpolation theo FTL | Kiểm tra source vs model, object wrapper và loader policy |
| Thymeleaf | Template attributes/expressions theo dialect, preprocessing ở các context cụ thể | Tập trung vào API xây expression/view name và quyền của model |
| Django Templates | Ngôn ngữ template hạn chế theo thiết kế | Test syntax phù hợp engine, không dùng arithmetic probe Jinja làm chuẩn |
| Handlebars/Mustache | Biến/helpers/partials theo từng implementation | Test helper, lookup, partial name và untrusted template source |
| Go `html/template` hoặc `text/template` | Actions/functions trong template source | Template được parse từ nguồn nào? `FuncMap` cho quyền gì? |

Một kết quả âm tính với probe `{{ 7 * 7 }}` **không chứng minh** ứng dụng EJS hoặc một engine khác không có SSTI; có thể vì probe không thuộc grammar của engine đó.

Điểm cốt lõi không phải thuộc lòng payload, mà là **xác nhận source của template do ai kiểm soát** và dùng một kiểm thử tương thích, không gây hậu quả.

## 8. Jinja2: ví dụ dễ bị SSTI

Xét một ứng dụng render lời chào trên server.

### 8.1. Mẫu không an toàn

```python
from jinja2 import Environment

env = Environment()

def render_greeting_unsafe(display_name: str) -> str:
    source = "<p>Hello " + display_name + "</p>"
    template = env.from_string(source)
    return template.render()
```

Ở đây, `display_name` trở thành một phần **source của Jinja2 template** trước khi `from_string` biên dịch.

Ngay cả khi code chỉ định xuất HTML và không có chức năng “chạy script”, template language có thể hiểu những ký tự của input như biểu thức hoặc directive. **Vấn đề nằm ở cách dựng template source**, không nằm ở việc có dùng `Environment` hay không.

### 8.2. Mẫu an toàn: source cố định, data được bind

```python
from jinja2 import DictLoader, Environment, select_autoescape

env = Environment(
    loader=DictLoader({
        "greeting.html": "<p>Hello {{ display_name }}</p>"
    }),
    autoescape=select_autoescape(default=True)
)

def render_greeting(display_name: str) -> str:
    if not isinstance(display_name, str):
        raise ValueError("Expected string")
    if len(display_name) > 100:
        raise ValueError("Name is too long")

    template = env.get_template("greeting.html")
    return template.render(display_name=display_name)
```

Giải thích:

- `get_template("greeting.html")` lấy một template **được khai báo sẵn**, không do user viết.
- `render(display_name=...)` cung cấp **giá trị context**, không tạo template source mới.
- `autoescape` hỗ trợ xử lý HTML output; đây là lớp chống XSS phù hợp ngữ cảnh, **khác SSTI prevention**.
- Độ dài và kiểu dữ liệu được kiểm tra theo hợp đồng nghiệp vụ.
- Trong ứng dụng thực tế, template nên nằm trong thư mục do code/deploy quản lý và loader không được phép tìm template trong thư mục mà khách hàng có thể tự ghi.

### 8.3. Unit test chống SSTI

```python
def test_untrusted_name_is_not_evaluated_as_jinja():
    value = "MARKER_{{ 7 * 7 }}_END"
    rendered = render_greeting(value)

    assert "MARKER_{{ 7 * 7 }}_END" in rendered
    assert "MARKER_49_END" not in rendered

def test_plain_data_remains_data():
    rendered = render_greeting("O'Reilly")
    assert "O&#39;Reilly" in rendered or "O'Reilly" in rendered

def test_wrong_input_type_is_rejected():
    try:
        render_greeting({"unexpected": "object"})
    except ValueError:
        pass
    else:
        raise AssertionError("Expected validation error")
```

Test đầu tiên xác nhận **không evaluate cú pháp template**. Test thứ hai chỉ minh họa dữ liệu có dấu nháy; encoding thực tế tùy output context và cấu hình. Với HTML, nên viết **test XSS riêng** xác minh HTML escaping theo chuẩn và không chấp nhận raw markup nếu không được phép.

**Lưu ý:** kiểm thử render output chỉ là một lớp. Cần test HTTP/route/loader thực tế và các đường phụ để bảo đảm không có nhánh `from_string` đang nhận dữ liệu.

## 9. Flask: render_template và render_template_string

Trong Flask, hai cách thường gặp:

```python
# Thiết kế thông thường: file template cố định, name là data.
from flask import render_template, request

def greeting():
    name = request.args.get("name", "")
    return render_template("greeting.html", name=name)
```

File `templates/greeting.html` do dự án quản lý:

```jinja2
<p>Hello {{ name }}</p>
```

Điểm cần tránh:

```python
# Không an toàn: data bị ghép vào template source.
from flask import render_template_string

def greeting_unsafe():
    name = request.args.get("name", "")
    return render_template_string("<p>Hello " + name + "</p>")
```

**Không phải mọi lời gọi `render_template_string` đều có SSTI**. Nếu source của nó là chuỗi **cố định** và dữ liệu đi qua biến, ranh giới data/source có thể vẫn đúng:

```python
return render_template_string(
    "<p>Hello {{ name }}</p>",
    name=name
)
```

Nhưng thường **ưu tiên template file hoặc template ID cố định** để giảm nguy cơ một refactor khác quay lại nối input vào template source.

### 9.1. Test đường đi HTTP

Dùng client thử nghiệm của framework để gửi input có cú pháp Jinja2, rồi assert:

- Status theo contract.
- Nội dung chứa dữ liệu literal hoặc bản encode đúng.
- Không có kết quả đánh giá biểu thức.
- Không lộ stack trace hoặc nội dung template nội bộ.
- Không tạo side effect khác.
- Nếu người dùng không được phép vào route/template, request bị chặn trước render.

Một unit test gọi helper an toàn không thể phủ định một **route khác** đang dùng `render_template_string` không an toàn.

## 10. Node.js Nunjucks: renderString vs render

Nunjucks hỗ trợ việc render một template có tên hoặc render **template source string**.

Ví dụ cần tránh khi input không tin cậy:

```javascript
// Không an toàn nếu userText tham gia tạo template source.
const source = "Hello " + userText;
const output = nunjucks.renderString(source);
```

Thiết kế tốt hơn:

```javascript
const nunjucks = require("nunjucks");

const env = nunjucks.configure("views", {
  autoescape: true,
  noCache: false
});

function renderGreeting(userText) {
  if (typeof userText !== "string" || userText.length > 100) {
    throw new Error("Invalid user text");
  }

  return env.render("greeting.njk", {
    displayName: userText
  });
}
```

Trong `views/greeting.njk`:

```jinja2
<p>Hello {{ displayName }}</p>
```

Các điểm cần test:

1. `"greeting.njk"` là tên template do server chọn; không cho request tự chọn path hoặc tên template tùy ý.
2. `displayName` chỉ là context data.
3. Khi input chứa syntax kiểu Nunjucks, nó không bị compile như source.
4. Output HTML được encode đúng; không có filter hoặc helper bất ngờ biến dữ liệu thành raw HTML.
5. Template loader không tải file từ thư mục mà user có thể ghi.
6. Extensions/custom filters chỉ nhận context/khả năng cần thiết.

`autoescape` giúp chống XSS trong context được hỗ trợ, **không biến source động thành an toàn**.

## 11. EJS: cú pháp khác, cùng trust boundary

EJS dùng cú pháp template dựa trên JavaScript, ví dụ:

```ejs
<p>Hello <%= displayName %></p>
```

Nếu `displayName` được đưa vào context của một template file cố định, đó là mô hình thông thường:

```javascript
const ejs = require("ejs");

async function renderGreeting(displayName) {
  if (typeof displayName !== "string" ||
      displayName.length > 100) {
    throw new Error("Invalid display name");
  }

  return ejs.renderFile(
    "/srv/app/views/greeting.ejs",
    { displayName }
  );
}
```

Ngược lại, nếu ứng dụng làm:

```javascript
// Không an toàn: dữ liệu được đưa vào EJS template source.
const source = "<p>Hello " + userText + "</p>";
const result = ejs.render(source, {});
```

thì ký hiệu EJS trong dữ liệu có thể được compile như template source.

**Không dùng probe Jinja2 `{{ 7 * 7 }}` làm bằng chứng duy nhất** cho EJS. Cần test đúng syntax EJS bằng một biểu thức vô hại trong môi trường test, sau đó vẫn kiểm tra dataflow vào source và quyền của runtime.

Với EJS:

- `<%= value %>` tạo output có escape HTML theo cơ chế của engine.
- `<%- value %>` xuất raw/unescaped output; đây là **nguy cơ XSS riêng** nếu dùng với input không tin cậy.
- Nếu template source không tin cậy, code template có thể có khả năng mạnh vì liên quan JavaScript runtime; không dựa vào output escaping để ngăn SSTI.

Test nên kiểm tra cả **source/data boundary** và **HTML escaping** một cách tách biệt.

## 12. Twig, FreeMarker và Thymeleaf: kiểm thử phải theo engine

### 12.1. Twig (PHP)

Một pattern thông thường là render template do code quản lý:

```php
// Giá trị name là context, không phải source của Twig template.
$html = $twig->render('welcome.html.twig', [
    'name' => $nameFromRequest
]);
```

Review những chỗ dùng `createTemplate`, nguồn loader hoặc tính năng cho người dùng sửa template. Nếu input trở thành source Twig, biểu thức template có thể được evaluate theo capability hiện có.

Kiểm thử cần xem:

- Template name có thuộc allowlist/file do deployment quản lý?
- Template source có đến từ database hoặc CMS không?
- Những extensions/functions/filters nào được đăng ký?
- Role nào có quyền biên tập hoặc publish template?
- Autoescape có áp vào HTML output context được yêu cầu không?

### 12.2. FreeMarker (Java)

Một pattern được ưu tiên là lấy template từ cấu hình loader đáng tin và truyền data model:

```java
// cfg do ứng dụng cấu hình với template loader đáng tin.
freemarker.template.Template template =
    cfg.getTemplate("mail/welcome.ftlh");

Map<String, Object> model = Map.of(
    "displayName", displayNameFromRequest
);

template.process(model, writer);
```

Trong quá trình review, chú ý:

- Có code tạo `Template` từ string/Reader **do client điều khiển** không?
- Template loader có thể trỏ tới vị trí user ghi được không?
- Object wrapper và quyền truy cập Java objects/methods có hạn chế đúng nhu cầu không?
- Có extension/custom methods mạnh hoặc cơ chế `?api` được bật ngoài ý định không?
- Output format/autoescape và những chỗ bypass escaping có đúng hợp đồng không?

Một template được render thành công không có nghĩa nó chỉ có quyền xem những field được phép. Data model đưa vào engine cần được **giảm đến đúng những giá trị cần thiết**.

### 12.3. Thymeleaf

Với Spring/Thymeleaf, rủi ro phụ thuộc dialect, expression handling, template resolver, phiên bản và cách view name/fragment được lựa chọn. Không nên khẳng định mọi chuỗi có dấu đặc biệt trong view name đều tự động thành SSTI.

Cần kiểm thử:

1. View name/fragment do server chọn hay request quyết định?
2. Có expression preprocessing, dynamic evaluation hoặc custom dialect được bật?
3. Input được bind như model value hay đi vào template/expression source?
4. Template resolver có giới hạn thư mục/tên template được phép?
5. Template có được quyền truy cập tới object và method không cần thiết?

Các API và cách parse khác nhau theo phiên bản, nên **chạy integration test với đúng stack ứng dụng** thay vì sao chép payload từ engine khác.

## 13. Go templates, Django, Handlebars: đừng suy diễn về syntax

Một số engine dùng cú pháp gần giống nhau nhưng không có cùng semantics.

### 13.1. Go text/template và html/template

Trong Go, các hàm `template.Parse`/`ParseFiles` biên dịch **template source**. Nếu source được người dùng điều khiển, template có thể chọn action, gọi hàm trong `FuncMap` hoặc truy cập những field/method được data model cung cấp, theo capability của engine.

`html/template` có cơ chế escape theo HTML context; điều đó không tự cho phép chạy **template source đối kháng** an toàn. Ưu tiên template file do ứng dụng quản lý, dữ liệu qua `Execute`/`ExecuteTemplate`, helper và data model tối thiểu.

### 13.2. Django Templates

Django template language có grammar và capability khác Jinja2. Probe Jinja2 với phép nhân có thể không hợp lệ hoặc không cho kết quả kỳ vọng. Dùng engine test phù hợp và review custom template tags/filters, loader cùng quyền của đối tượng truyền vào context.

### 13.3. Handlebars/Mustache

Engine hướng logic-less hoặc helper-based có thể hạn chế expression syntax, nhưng nếu application đăng ký **helpers, partials hoặc dynamic compile từ user string**, vẫn có capability và trust boundary phải kiểm soát. Không xem tên “logic-less” là bằng chứng toàn bộ môi trường không thể bị lạm dụng.

Kết luận: **syntax probe phụ thuộc engine, version và cấu hình**; nguyên lý “data không trở thành template source” thì áp dụng rộng hơn.

## 14. Tên template, include và partial: điểm kiểm thử cấu trúc

Một số ứng dụng không nối input vào template source, nhưng cho client tự chọn **template name**:

```python
# Cần review: tên template được chọn trực tiếp từ request.
template = env.get_template(requested_template)
return template.render(data=model)
```

Điều này có thể dẫn tới truy cập template ngoài chức năng, leak nội dung source hoặc load template từ vị trí ngoài dự kiến, tùy loader/path resolution và quyền filesystem. Đây có thể là **lỗi điều khiển tài nguyên/template selection**, không nhất thiết SSTI theo nghĩa biểu thức input bị evaluate.

Sửa bằng mapping:

```python
ALLOWED_TEMPLATES = {
    "simple": "reports/simple.html",
    "detailed": "reports/detailed.html"
}

def render_report(env, style, model):
    if style not in ALLOWED_TEMPLATES:
        raise ValueError("Unsupported report style")
    name = ALLOWED_TEMPLATES[style]
    return env.get_template(name).render(model=model)
```

Test cần xác nhận:

- Chỉ các key được phép có thể chọn template.
- Giá trị path đặc biệt hoặc filename khác bị từ chối.
- Loader chỉ đọc các nguồn/template đã được deployment cho phép.
- Includes/imports/partials không mở đường đến template ngoài scope.
- Nếu template có inheritance, các template cha/con đều thuộc nguồn tin cậy.
- Phân quyền áp dụng cho loại báo cáo và dữ liệu của người dùng, không chỉ template name.

**Allowlist tên template** là một lớp bổ sung, không thay parameter binding cho dữ liệu.

## 15. Template preview và CMS: khi source người dùng là tính năng thật

Một hệ thống CMS hoặc email automation có thể cho người dùng tự viết template. Khi đó **input là source theo thiết kế**, không thể sửa chỉ bằng cách coi nó như một giá trị context.

Cần trả lời các câu hỏi khác:

1. **Ai được tạo/sửa/publish template?** Có phân quyền riêng cho editor, approver và viewer?
2. **Ngôn ngữ cho phép mạnh đến đâu?** Chỉ biến đơn giản, vài điều kiện, hay tùy ý gọi function/method?
3. **Những biến nào có trong context?** Có object application, request, session, secrets hoặc client SDK không?
4. **Helper/filters/extensions nào được phép?** Có quyền filesystem, database, network, process không?
5. **Preview chạy dưới quyền ai?** Có sử dụng credential production hay environment nhiều tenant không?
6. **Template có thể include/import gì?** Có truy cập template nội bộ hoặc file path?
7. **Có resource limits** cho vòng lặp, output length, recursion, render time và số lần gọi helper không?
8. **Output được dùng ở đâu?** HTML email, PDF, file cấu hình, shell script hay HTML trên trang?
9. **Có policy review/approval/versioning** trước khi publish template?
10. **Có sandbox thật sự phù hợp threat model không?**

Nếu nghiệp vụ chỉ cần thay tên và một vài khối nội dung, hãy dùng **DSL template đơn giản** thay vì cung cấp toàn bộ ngôn ngữ template mạnh.

Nếu cho phép source chưa tin cậy, hãy chọn engine có capability hạn chế và thiết kế isolation của runner. **Không dựa duy nhất vào danh sách từ khóa bị cấm** hoặc chỉ tin rằng template engine đã có chữ “sandbox”.

## 16. Sandbox template: giới hạn và quyền thực thi

Một template engine có thể có chế độ sandbox hạn chế việc truy cập attribute, method hoặc function; khả năng và độ tin cậy khác nhau giữa engine/phiên bản.

Các yếu tố cần review:

- Runtime có truy cập filesystem, network, environment, reflection hoặc process execution không?
- Object model/context có expose những API mạnh không?
- Extensions, custom filters, tests, globals và functions nào được bật?
- Template có include/import các file ngoài thư mục tin cậy không?
- Có đường gọi dynamic evaluation hoặc nested template compilation không?
- Mức giới hạn CPU, memory, recursion, output và timeout đã đủ chưa?
- Có security patch mới hoặc cơ chế escape sandbox được biết tới không?
- Runner có OS principal/DB/secret privileges nào?

Một sandbox trong cùng process có thể **không phải security boundary mạnh** đối với source đối kháng. Nếu template author không tin cậy và có nguy cơ code execution cao, cân nhắc process/container/VM/microVM isolation theo threat model, với network deny và secrets vắng mặt.

**Sandbox không sửa logic nghiệp vụ sai quyền**. Template có thể chỉ đọc `customer.email` nhưng dữ liệu của nhiều tenant đã được đưa vào context từ trước; đó vẫn là rò rỉ dữ liệu.

## 17. Test context tối thiểu: tránh expose object mạnh

Một mẫu thiết kế dễ gặp là truyền thẳng một đối tượng có nhiều method vào template:

```python
# Cần review: app_context có thể chứa service, session, tokens...
return template.render(app_context=app_context)
```

Ngay cả nếu template file do code quản lý, việc cấp context rộng tạo rủi ro khi sau này có một đường SSTI hoặc một editor được quyền sửa template.

Mô hình tốt hơn:

```python
def make_public_template_context(account):
    return {
        "display_name": account.public_display_name,
        "locale": account.locale,
        "membership_label": account.public_membership_label,
    }

context = make_public_template_context(account)
return template.render(**context)
```

Lợi ích:

- Chỉ có dữ liệu cần thiết được cung cấp.
- Không truyền DB session, request object, credential, filesystem handle hoặc service locator.
- Giảm bề mặt của custom filters/functions.
- Dễ kiểm thử projection và quyền theo field.
- Hạn chế hậu quả nếu một template bị thay đổi ngoài ý định.

**Kiểm thử không chỉ hỏi “template có evaluate input không?” mà còn “nếu template source bị kiểm soát, nó nhìn thấy những object nào?”.**

## 18. Unit test: cấu trúc API và quan hệ source/data

Một lớp test nên tập trung vào **command/query construction** tương tự các nhóm injection khác: không dùng DB hay server thật, chỉ kiểm chứng ranh giới.

Những bất biến có thể assert:

```text
For every accepted input value:
  selected_template belongs to server allowlist
  template_source is not built from input value
  rendered data is passed through context/model
  exposed context keys belong to approved schema
  output does not contain evaluated template instructions from input
```

### 18.1. Test với dữ liệu chứa cú pháp template

```python
def test_value_with_jinja_syntax_is_literal_data():
    probes = [
        "{{ 7 * 7 }}",
        "{% if true %}X{% endif %}",
        "{# comment #}",
        "O'Reilly",
        "Xin chào {{ name }}"
    ]

    for value in probes:
        rendered = render_greeting(value)
        assert value in rendered
```

Test này dùng template Jinja2 được cấu hình HTML autoescape; những giá trị không chứa ký tự HTML đặc biệt cần kiểm tra literal theo cách mong đợi. Nếu có ký tự HTML, nên assert **semantic text value sau HTML parsing** hoặc so sánh với kết quả escape chính thức của engine, thay vì giả định raw output luôn chứa nguyên byte.

**Không dùng test này để chứng minh SSTI trên engine khác.** Test case phải phản ánh grammar và encoding của engine đang dùng.

### 18.2. Test không được tạo template từ user data

Với helper đã được tách hàm, có thể mock/template loader spy để kiểm tra:

- API chỉ gọi `get_template` với một tên đã duyệt.
- Không có `from_string(user_input)`, `Template(user_input)` hay `renderString(user_input)` trên đường đi.
- Dữ liệu chỉ được truyền vào context dictionary.
- Một input không hợp lệ bị reject **trước** khi gọi renderer.
- Không có fallback như “nếu template name lỗi thì thử compile chuỗi request”.

Test spy rất hữu ích, nhưng không bao phủ được runtime loader/engine hoặc những đường đi chưa được instrument.

## 19. Integration test: đi qua đường request thật

Unit test cho helper an toàn không chứng minh rằng HTTP route, email job hoặc report service thực sự gọi đúng helper. Integration test nên đi qua **cùng wiring** với production nhưng bằng fixture và credential test.

Ví dụ bộ kiểm thử cho endpoint `GET /greeting?name=...`:

1. Chuẩn bị template fixture cố định, có ID và version rõ.
2. Gửi tên thông thường và xác minh output.
3. Gửi marker chứa cú pháp Jinja2 vô hại; xác minh không bị evaluate.
4. Gửi giá trị có dấu ngoặc, dấu nháy và Unicode; không gây parser error ngoài ý định.
5. Gửi payload quá dài/sai kiểu; phải bị validation theo contract.
6. Kiểm tra HTML encoding theo context bằng test XSS riêng.
7. Xác nhận không lộ template source, absolute path hoặc stack trace qua lỗi.
8. Kiểm tra role không được phép không thể gọi route/preview/publish.
9. Kiểm tra tenant khác không nhận dữ liệu hoặc artifact ngoài quyền.
10. Kiểm tra output/email/PDF cuối cùng không được đưa vào interpreter thứ hai không an toàn.

**Một input được echo lại sau khi front-end render không chứng minh server đã nhận và xử lý nó**. Cần quan sát network response và code path/server logs test được phép.

## 20. Ma trận probe an toàn cho Jinja2

Đây là một **bộ giá trị dữ liệu mẫu**, không phải payload khai thác máy chủ:

| Input khi API yêu cầu một chuỗi | Điều cần kiểm tra | Kỳ vọng cho safe data binding |
|---|---|---|
| `Alice` | Baseline | Hiển thị đúng text |
| `{{ 7 * 7 }}` | Biểu thức toán học không side effect | Không đổi thành `49` |
| `{% if true %}OK{% endif %}` | Statement delimiter | Không thực thi nhánh logic |
| `{# demo #}` | Comment delimiter | Không bị loại bỏ như template comment |
| `{{ display_name }}` | Truy cập biến template | Không tra cứu biến lần nữa |
| `O'Reilly` | Dấu nháy hợp lệ | Không làm lỗi parser |
| `"quoted"` | Dấu nháy kép | Không làm lỗi parser |
| `<b>Text</b>` | HTML output context | Không tạo HTML hoạt động nếu phải render text |
| `&lt;` | Dữ liệu giống HTML entity | Không double-interpret nếu contract cần text |
| Unicode/emoji | Encoding, normalization | Bảo toàn text theo contract |
| Chuỗi rỗng | Validation/no data | Hành vi đã định, không fallback sang source |
| Chuỗi rất dài | Resource limit | Reject hoặc xử lý dưới quota |
| Chuỗi đa dòng | Text handling | Không làm thay đổi cú pháp template |

Những ký hiệu thuộc ngôn ngữ template chỉ hữu ích khi **được đặt tại vị trí dự kiến là data**. Nếu ứng dụng thực sự là **template editor**, một phép tính vô hại được phép chạy có thể là đúng chức năng; lúc đó test phải chuyển sang **capability/authorization/sandbox** thay vì kỳ vọng mọi cú pháp chỉ là literal.

## 21. Kết quả false positive và false negative

### 21.1. False positive

Một test tưởng SSTI vì thấy chuỗi `49` trong output, nhưng có thể:

- Response vốn chứa `49` ở nội dung khác.
- Front-end JavaScript hoặc thư viện client thay text sau khi nhận HTML.
- Test fixture tự thay thế marker trước khi gửi.
- Cache phục vụ response của một request khác.
- Một thư viện markdown/formatter chuyển đổi ký tự theo cách trông giống kết quả.

Giảm nhầm lẫn bằng **marker duy nhất, response raw, baseline, trace ID** và so sánh input/output đúng vị trí.

### 21.2. False negative

Một test không thấy `49` nhưng sink vẫn nguy hiểm vì:

- Engine không dùng cú pháp Jinja2 hoặc không hỗ trợ phép tính đã thử.
- Input chưa đi tới template source do nhánh nghiệp vụ khác.
- Dữ liệu chỉ được compile ở job nền hoặc bước sau.
- Engine gặp lỗi parser trước khi render.
- Output bị ẩn/cắt/encode hoặc hiển thị ở trường khác.
- WAF/validation chặn một probe cụ thể nhưng đường khác vẫn có lỗ hổng.
- Có cơ chế evaluation khác như helper/partial/extension chưa được test.

**Không kết luận “an toàn” chỉ vì một probe không có output như mong đợi**. Kiểm thử SSTI là sự kết hợp của **code review + kiểm thử behavior + cấu hình runtime + quyền**.

## 22. Lỗi template và error response

Thông báo lỗi từ template engine có thể chứa:

- Template name/path và đoạn source lỗi.
- Tên function, variable, filter hoặc attribute.
- Stack trace và phiên bản thư viện.
- Context data, đôi khi là dữ liệu nhạy cảm.
- Tên file, đường dẫn thư mục hoặc object internals.

Ví dụ xử lý không nên làm:

```python
try:
    output = template.render(context)
except Exception as exc:
    return {
        "error": str(exc),
        "template": template_source
    }, 500
```

Thiết kế an toàn hơn:

- Với input sai schema: trả lỗi validation ngắn, mã ổn định.
- Với lỗi biên dịch/runtime template do server quản lý: trả thông báo lỗi nội bộ chung, không lộ source.
- Ghi log **mã template, request ID, loại exception** trong kênh có phân quyền; hạn chế raw input/secret.
- Không in stack trace hoặc toàn bộ context cho client.
- Nếu user có quyền là template author, có thể hiển thị diagnostic đã lọc trong giao diện **được phân quyền**, nhưng vẫn tránh lộ cấu trúc máy chủ và dữ liệu người khác.
- Không fallback sang một engine mạnh hơn hoặc render raw HTML khi compile lỗi.

Lỗi cú pháp template **không tự chứng minh SSTI**. Nếu user chỉ cung cấp tên hiển thị mà khiến engine báo syntax error, đó là dấu hiệu cần review source/data boundary. Nếu user đang biên tập template theo đúng quyền, lỗi cú pháp có thể là một phản hồi nghiệp vụ dự kiến.

## 23. Static analysis: tìm nơi dữ liệu đổi vai trò

Kiểm tra codebase theo **dataflow**, không chỉ tìm một hàm:

1. Điểm nhận HTTP, DB config, queue, file import, CMS content hoặc LLM output.
2. Các phép nối/interpolation/f-string/format string tạo template text.
3. Lời gọi compile/load/render của engine.
4. Các helper tự động “render nested template”, preview, include hoặc mail merge.
5. Dynamic view name/fragment/template path.
6. Template loader lấy nội dung từ DB hoặc object storage.
7. Custom filter/function/global expose object mạnh.
8. Chỗ đưa rendered output qua engine thứ hai.

Các dấu hiệu cần review:

```text
from_string(user_input)
Template(user_input)
render_template_string(prefix + user_value)
renderString(dynamic_source)
render(user_controlled_template_source, model)
createTemplate(dynamic_source)
```

Tên API là **dấu hiệu**, chưa phải kết luận. `from_string("fixed template")` có thể an toàn ở ranh giới SSTI; một helper không có tên gợi ý lại có thể đọc nội dung template từ DB và compile.

SAST có thể phát hiện đường nối string rõ ràng, nhưng có thể bỏ sót dữ liệu đã lưu hoặc loader custom. Code review và integration tests vẫn cần thiết.

## 24. Second-order SSTI: dữ liệu đã lưu được compile về sau

Một ví dụ:

```text
User gửi display_name / footer
          |
          v
API lưu vào database bằng query an toàn
          |
          v
Scheduled email worker đọc record
          |
          v
Worker ghép record vào template source
          |
          v
Template engine compile và render
```

Việc insert vào DB bằng prepared statement **không làm chuỗi trở thành template đáng tin**.

Mẫu lỗi:

```python
# Không an toàn: profile footer từ DB được compile thành source.
source = "<p>Welcome</p>" + profile.email_footer
body = env.from_string(source).render()
```

Mẫu an toàn:

```python
# Template cố định, footer là data.
template = env.get_template("email/welcome.html")
body = template.render(footer=profile.email_footer)
```

Nếu footer được phép có **rich HTML**, cần dùng sanitizer/allowlist HTML đúng output context hoặc tính năng editor có giới hạn; **không** biến footer thành template source để tạo rich text.

Test end-to-end nên tạo fixture từ nguồn lưu trước, chạy **worker thật**, kiểm tra response/artifact và xác nhận raw data không trở thành template code.

## 25. Template injection qua email, PDF, tài liệu và báo cáo

SSTI không chỉ xuất hiện trong trang HTML:

- **Email:** chữ ký, nội dung marketing, template tùy biến theo đối tác.
- **PDF/report:** generator dùng Jinja2, Twig, FreeMarker hoặc template processor để tạo HTML rồi xuất PDF.
- **Document automation:** mail merge, template variables, partials, macros.
- **Config generation:** YAML, JSON, XML hoặc scripts được tạo từ template.
- **Chat notifications:** bot render thông báo từ template string.
- **Static site generation:** build pipeline compile nội dung CMS thành trang.
- **Developer tools:** template generator render file code/config.

Điều cần test ngoài cú pháp template:

1. Template **được compile ở server hay client**? Có bao nhiêu interpreter nối tiếp?
2. Output có trở thành **mã** (YAML config, shell, SQL, JavaScript) ở bước sau không?
3. File xuất có tên/path do client kiểm soát dẫn đến overwrite hoặc traversal không?
4. Worker chạy với secrets/DB permissions nào?
5. Người dùng có thể xem artifact/log của tenant khác không?
6. HTML output có được encode đúng khi hiển thị; CSV có tránh formula injection khi mở trong spreadsheet không?
7. Job có giới hạn thời gian, kích thước và số lượng artifact không?

**SSTI ở bước đầu có thể dẫn đến injection ở bước sau**, và ngược lại. Mọi output của một engine được dùng ở sink mới phải được đánh giá theo ngữ cảnh của sink mới.

## 26. Data model, custom filters và template capability

Một template an toàn về nguồn có thể vẫn expose quá nhiều dữ liệu nếu context gồm cả `request`, `app`, `db`, `session` hoặc service object.

Trong hệ thống cho phép template authoring, custom functions làm tăng quyền của template:

- Query database.
- Đọc hoặc ghi filesystem.
- Gọi HTTP URL.
- Truy cập environment variables.
- Thực hiện command/process.
- Import modules hoặc tạo object tùy ý.
- Tải template/partial từ location do caller chọn.

Test nên xác minh **người viết template không thể dùng những capability ngoài hợp đồng**, dù template syntax được chấp nhận.

Một cách giảm bề mặt:

```text
Template context:
  displayName: string
  locale: enum
  orderItems: list of safe DTOs
  totalCents: integer

Không có:
  database connection
  request/session object
  secret manager
  filesystem handle
  OS process interface
  unrestricted HTTP client
```

Các DTO chỉ nên có field/capability cần thiết, không truyền một object domain với toàn bộ method rồi kỳ vọng template tự giới hạn hành vi.

## 27. Authorization: ai được sửa source, ai được xem dữ liệu?

Hai loại quyền tách biệt:

1. **Template authoring permission:** ai được tạo, sửa, preview, phê duyệt hoặc publish template.
2. **Data access permission:** template khi chạy được xem field/record/tenant nào.

Một editor có quyền sửa template email của team A **không tự có quyền đọc dữ liệu khách hàng của team B**. Một worker có quyền gửi email **không cần credential quản trị database**. Một preview user không nên nhận production secrets.

Bảng ví dụ:

| Role | Sửa template | Preview | Publish | Dữ liệu context |
|---|---|---|---|---|
| Viewer | Không | Chỉ template đã xuất bản | Không | Nội dung được phép xem |
| Template editor | Trong workspace của mình | Có, với dữ liệu mẫu/đã redaction | Không | Fixture an toàn |
| Approver | Có thể kiểm tra bản nháp | Có | Có theo policy | Chỉ dữ liệu cần phê duyệt |
| Background renderer | Không | Không | Không | Theo job/tenant đã ủy quyền |
| Deployment admin | Theo quy trình change control | Theo policy | Có qua pipeline | Không tự động toàn bộ customer data |

Nếu template được tạo bởi khách hàng bên ngoài, phải có isolation theo tenant và quyền tài nguyên mạnh hơn so với template file do team phát triển quản lý.

## 28. Resource exhaustion: một template hợp lệ vẫn có thể quá tốn tài nguyên

SSTI test cần kiểm tra **thời gian, bộ nhớ và kích thước output**, đặc biệt ở editor/preview:

- Loop rất lớn hoặc recursion sâu.
- Template include/import lồng nhiều cấp.
- Helper gọi API nhiều lần.
- Tạo string/list/output khổng lồ.
- Regex, sort hoặc query tốn chi phí trong filter custom.
- PDF/email renderer giữ dữ liệu quá lớn.
- Nhiều preview song song khiến queue đầy.

Biện pháp:

- Giới hạn độ dài input và số biến.
- Giới hạn template size, include depth, recursion và loop theo capability của engine.
- Timeouts, CPU/memory quotas và output byte limits.
- Worker concurrency/rate limit theo tenant.
- Tránh expose helper có I/O hoặc query không giới hạn.
- Cancel/cleanup đúng khi timeout và không publish artifact chưa hoàn tất.
- Nếu source có tính đối kháng, chạy trong isolation phù hợp threat model.

**Một phép thử probe vô hại trả `49` không thể đo được rủi ro resource exhaustion**. Đó là nhánh đánh giá bổ sung.

## 29. Kiểm thử theo ma trận engine, context và quyền

Để tránh bỏ sót, lập ma trận theo ba trục:

| Trục | Ví dụ | Tại sao cần |
|---|---|---|
| **Engine** | Jinja2, Nunjucks, EJS, FreeMarker… | Parser và capability khác nhau |
| **Context** | HTML, email, report, PDF, config | Output encoding và sink kế tiếp khác |
| **Role/tenant** | Viewer, editor, admin, worker; tenant A/B | Rủi ro phụ thuộc người tạo source và dữ liệu được cấp |

Một bảng test thực tế:

| Tình huống | Kỳ vọng |
|---|---|
| Name chứa cú pháp Jinja2 được truyền vào template cố định | Ký hiệu hiển thị như data, không evaluate |
| Body chứa input HTML nguy hiểm trong trường text | Được encode đúng ngữ cảnh, không tạo XSS |
| Input sai kiểu/độ dài | Reject trước renderer |
| Template name từ API ngoài allowlist | Reject |
| Renderer gặp template syntax error do code server | Lỗi nội bộ được log an toàn, không lộ source |
| Editor không có quyền publish template | Bị từ chối |
| Preview template mới | Chỉ có dữ liệu fixture, không có secrets production |
| Template engine lỗi khi include file ngoài scope | Không load file ngoài policy |
| Template có helper không được phép | Không truy cập capability đó |
| Worker đọc nội dung đã lưu trong DB | Không biên dịch nó như source nếu contract là text |
| Tenant A cố xem output của B | Không có kết quả ngoài quyền |
| Render chạy quá quota | Timeout/cleanup, không ảnh hưởng tenant khác |
| Output là HTML/email/PDF | Được kiểm tra đúng sink và output policy |
| Upgrade engine hoặc template loader | Tests phát hiện thay đổi syntax/capability |

**Không nên dùng một test duy nhất chạy trên hàng loạt engine mà không điều chỉnh oracle**. Mỗi engine cần fixture và syntax phù hợp.

## 30. Regression tests: khóa ranh giới bằng thiết kế

Một lỗi SSTI hay tái phát khi refactor hoặc thêm tính năng “nội dung tùy chỉnh”. Để ngăn:

1. Viết test cho source/data boundary ở lớp render helper.
2. Viết integration test với HTTP route/email job thực tế.
3. Thêm fixture dữ liệu lưu có cú pháp template vào regression suite.
4. Thêm test authorization của template editor và data ownership.
5. Review mọi API tạo template từ string mới được giới thiệu.
6. Với engine hỗ trợ dynamic evaluation, test đường gọi đó không nhận input ngoài contract.
7. Ghi lại engine/config/version trong test result.
8. Kiểm tra output HTML theo context riêng để tránh XSS.
9. Kiểm tra secrets/network/file capabilities nếu có untrusted template authoring.
10. Kiểm tra template name/partial/include loader khi thay cấu hình.
11. Giữ marker/probe không side effect và không chuyển test thành khai thác tài nguyên thật.
12. Đảm bảo lỗi template không làm hệ thống fallback sang render raw HTML hoặc raw code.

Một reviewer nên hỏi: **“Điều gì ngăn dữ liệu từ request hôm nay trở thành một phần template source trong worker ngày mai?”** Câu trả lời tốt là **API/kiến trúc và test có oracle**, không chỉ một quy ước của lập trình viên.

## 31. Checklist kiểm thử SSTI

- [ ] Xác định engine, version, template loader, syntax và extensions được sử dụng.
- [ ] Inventory các sink compile/render template text, template name và dynamic expression.
- [ ] Lập sơ đồ dataflow từ HTTP, DB, queue, CMS, email, import và LLM output.
- [ ] Template source chỉ đến từ code/deploy hoặc tác giả được phân quyền theo policy.
- [ ] Dữ liệu người dùng được truyền qua context/model, không nối vào template source.
- [ ] Tên template, include, partial và fragment được chọn từ allowlist tin cậy.
- [ ] Test marker/cú pháp vô hại **đúng engine** tại vị trí vốn chỉ là data.
- [ ] Test phân biệt text nguyên gốc, HTML encoding và evaluation theo oracle rõ ràng.
- [ ] Không coi chỉ một probe không có kết quả là bằng chứng không tồn tại SSTI.
- [ ] Không sử dụng payload phá hoại/RCE hoặc kiểm thử trái phép trên hệ thống production.
- [ ] Test lỗi parser, runtime, timeout và template selection; response không lộ source/stack trace.
- [ ] Không expose DB connection, request/session, secrets hoặc service objects không cần thiết vào context.
- [ ] Custom helpers/filters và object wrapper được rà soát theo capability.
- [ ] Nếu có template editor, có quyền create/edit/preview/publish tách biệt và phê duyệt phù hợp.
- [ ] Preview dùng dữ liệu mẫu/anonymized, không có production credentials hoặc cross-tenant data.
- [ ] Nếu source không tin cậy được chạy, có sandbox/isolation được đánh giá riêng, resource limits và test quyền bị từ chối.
- [ ] Output HTML có encoding theo context; raw HTML chỉ được cho phép theo policy và sanitizer phù hợp.
- [ ] Rendered output đi tới email, PDF, config, CSV hoặc engine thứ hai được kiểm tra theo sink mới.
- [ ] Test second-order SSTI qua database, queue, job nền và import.
- [ ] Kiểm tra tenant/role ownership cho input context, template source và artifact output.
- [ ] CI có unit, integration, negative capability và regression tests theo engine/stack thực tế.
- [ ] Log có request ID, template ID, lỗi đã phân loại; không ghi secrets/raw template source nhạy cảm.
- [ ] Mọi thay đổi loader, engine, extension, helper hoặc quyền render phải kích hoạt review bảo mật.

## 32. Case study: email chào mừng với nội dung footer tùy chỉnh

### Bối cảnh

Dịch vụ gửi email chào mừng cho khách hàng. Admin quản lý template email cố định, còn từng người dùng có thể chỉnh **chữ ký/footer dưới dạng text**, được lưu trong database.

Mẫu ban đầu:

```python
# Sai: footer của user được ghép vào template source.
source = """
<h1>Welcome {{ display_name }}</h1>
<footer>""" + saved_footer + """</footer>
"""

html = env.from_string(source).render(
    display_name=account.display_name
)
```

### Rủi ro

- `saved_footer` có thể chứa cú pháp Jinja2.
- Khi email job chạy, footer không còn là text dữ liệu mà đã trở thành **source**.
- Worker có thể có context/credential mạnh hơn web request gốc.
- Lỗi chỉ xuất hiện khi job gửi mail, nên unit test của API lưu footer không phát hiện.
- Nếu HTML output không encode đúng, còn có nguy cơ **XSS/active HTML trong email client** tùy nơi hiển thị.

### Thiết kế cải thiện

File `email/welcome.html` do ứng dụng quản lý:

```jinja2
<h1>Welcome {{ display_name }}</h1>
<footer>{{ footer }}</footer>
```

Worker:

```python
template = env.get_template("email/welcome.html")
html = template.render(
    display_name=account.display_name,
    footer=saved_footer
)
```

Với HTML template, cấu hình autoescape theo engine/output format thích hợp và test riêng XSS. Nếu footer có rich text, dùng editor/HTML sanitizer có policy rõ, **không compile footer như Jinja2 source**.

### Các ca test

1. Người dùng lưu footer `"Thank you"` → xuất đúng text.
2. Footer `"{{ 7 * 7 }}"` → email chứa literal, không chứa kết quả evaluate.
3. Footer có dấu nháy/ngoặc/Unicode → không gây parser error.
4. Footer chứa markup → được encode/sanitize theo chính sách rich text.
5. Email job chạy từ record cũ → vẫn dùng footer như data.
6. Một tenant không sửa footer hoặc xem email artifact của tenant khác.
7. Job không có secrets và filesystem/network capabilities vượt yêu cầu gửi email.
8. Email render error không lộ template source hay thông tin account.
9. Test định kỳ xác minh không có route “preview footer” khác dùng `from_string(saved_footer)`.

**Bài học:** ranh giới SSTI cần được bảo vệ **tại nơi compile template**, không chỉ tại thời điểm nhận/lưu nội dung người dùng.

## 33. Liên hệ với các nhóm injection khác

SSTI test là một ứng dụng của nguyên tắc tổng quát trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`: **dữ liệu không tin cậy không được mặc nhiên trở thành cú pháp của interpreter**.

| Nhóm | Ngôn ngữ/sink nguy hiểm | Phòng vệ chính | Đặc điểm kiểm thử |
|---|---|---|---|
| **Template/SSTI** | Template source và expression parser | Template tin cậy, context binding, capability hạn chế | Marker không được evaluate trong data |
| **SQL injection** | SQL parser | Prepared statements, bind values, allowlist identifier | Data không đổi query structure |
| **NoSQL injection** | Filter/update/aggregation DSL | Schema/DSL allowlist, reject unexpected operator | Object input không tự tạo operator |
| **OS command injection** | Shell/command parser | Không ghép shell, argv rõ | Data không tạo command mới |
| **Argument injection** | Option/subcommand parser | Validate grammar, allowlist option | Data không thành option/side effect mới |
| **LDAP injection** | LDAP filter/DN grammar | Filter arguments và DN builder | Dữ liệu không đổi cây filter/RDN |
| **XPath/XQuery injection** | XPath/XQuery evaluator | Variable binding và query templates | Text không thành expression |
| **XSS** | Browser HTML/JS/DOM parser | Contextual output encoding | Text không tạo active markup/script |
| **Prompt injection** | LLM/agent/tool orchestration | Tách chỉ thị và nội dung; server authorization | Dữ liệu truy xuất không điều khiển tool |

Không lấy HTML escaping làm cách bảo vệ một query SQL, và không lấy shell quoting làm cách bảo vệ Jinja2. Các ngôn ngữ có grammar khác nhau. Với SSTI, **ngăn data trở thành template source** là biện pháp nền tảng; **output encoding** là bước riêng khi kết quả được hiển thị.

## 34. Tổng kết

**SSTI test** không chỉ hỏi “một chuỗi có dấu ngoặc nhọn có trả `49` hay không?”. Nó cần trả lời câu hỏi quan trọng hơn: **giá trị không tin cậy có thể đi tới vị trí template source, expression, loader hoặc helper có quyền thực thi không?**

Một chương trình kiểm thử tốt kết hợp **dataflow review, probe không side effect đúng engine, unit test context binding, integration test qua đường render thật, negative capability/authorization tests và regression tests cho dữ liệu đã lưu**. Đối với template do người dùng được phép tạo, tiêu chí an toàn chuyển sang kiểm soát **role, ngôn ngữ, context, helper, sandbox, tài nguyên và phạm vi tenant**.

Giữ ranh giới nhất quán: **mẫu và khả năng thực thi thuộc về code/policy đáng tin; dữ liệu của người dùng chỉ được truyền như dữ liệu; kết quả được encode và kiểm tra theo sink tiếp theo**. Một kết quả render thành công hoặc một probe âm tính không đủ chứng minh an toàn nếu chưa kiểm tra ranh giới cú pháp, quyền và đường đi end-to-end.
