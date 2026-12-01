# Framework escaping mode: chế độ escape trong framework và ranh giới chống injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **framework escaping mode** là cách framework/template engine quyết định tự động chuyển dữ liệu thành biểu diễn an toàn cho **một ngữ cảnh đầu ra cụ thể**, thường là HTML text, và khi nào cơ chế này bị tắt hoặc bypass.
2. Phân biệt **autoescaping**, **output encoding theo ngữ cảnh**, **sanitization**, **input validation**, **parameter binding** và **authorization**; không dùng một biện pháp thay cho tất cả.
3. Nhận diện các đường render **mặc định có escape** và **raw/unsafe output** của những framework phổ biến: Django/Jinja2, Twig, Laravel Blade, Spring Thymeleaf, Handlebars/Mustache/EJS, React, Vue, Angular và Svelte.
4. Hiểu vì sao **HTML text**, quoted/unquoted attributes, URL destination, CSS declaration, JavaScript source, JSON trong HTML `<script>` và HTML fragment có grammar khác nhau.
5. Đọc một code path thực để xác định ai tạo template, mode được cấu hình ở đâu, trường nào bị đánh dấu trusted, output được đưa vào sink nào và liệu có bước decode/parse lại không.
6. Giải thích nguy cơ của các cơ chế như `safe`, `raw`, triple mustache, `dangerouslySetInnerHTML`, `v-html`, `{@html ...}`, `th:utext`, `bypassSecurityTrustHtml` hoặc tắt autoescape trên diện rộng.
7. Thiết kế **trusted rich HTML pipeline** có sanitizer theo policy rõ, còn plain text giữ nguyên nghĩa trong database và dùng text bindings ở sink.
8. Kiểm thử escaping bằng **unit, render, DOM và end-to-end tests**, bao gồm dữ liệu có dấu ngoặc/quotes/Unicode, URL scheme, double encoding, SSR hydration, template extension và lỗi sau migration.
9. Thiết lập quy trình vận hành: inventory view engines, baseline configuration, linter/review gates, regression corpus, telemetry, change control và quyền truy cập vào sanitizer/trusted wrappers.
10. Phân tích tình huống nhiều output (web, email, PDF/CSV, admin UI) và chọn cơ chế escaping đúng ở **consumer**, không “escape một lần ở đầu vào”.

Bài **Framework escaping mode** nằm trong chương **Framework operations** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **cơ chế escaping của framework ở biên render** và những tình huống mà một mode mặc định tưởng như an toàn không còn bảo vệ được ứng dụng.

## 1. Framework escaping mode là gì?

Khi template render một chuỗi như `<b>Xin chào</b>`, hệ thống có ít nhất hai lựa chọn:

- **Render như text:** trình duyệt hiển thị nguyên văn ký tự `<b>...`; không tạo element `b`.
- **Render như HTML fragment:** trình duyệt diễn giải `<b>` thành thẻ HTML.

**Escaping mode** quyết định cách dữ liệu được chuyển thành output và/hoặc có cho phép HTML parser diễn giải nó như markup. Với template engine sinh **HTML source**, autoescaping thường biến một số ký tự đặc biệt thành HTML character references:

~~~text
Input data:       <b>Xin chào & cảm ơn</b>
HTML text source: &lt;b&gt;Xin chào &amp; cảm ơn&lt;/b&gt;
Browser text:     <b>Xin chào & cảm ơn</b>
~~~

Ba dòng không phải cùng một representation; output HTML source có entities nhưng văn bản hiển thị sau browser parse vẫn mang nghĩa gốc. Ngược lại, một DOM API như `textContent` nhận **chuỗi gốc** và tự tạo text node, không cần người lập trình HTML-escape trước.

### Không đồng nhất tên mode giữa frameworks

`autoescape`, `escape`, `raw`, `safe` và `sanitize` **không có semantics đồng nhất xuyên mọi template engines**. Một helper tên `safe` có thể đơn thuần **bỏ escaping**, hoàn toàn **không kiểm tra HTML**. Một framework có automatic HTML escaping nhưng **không tự thực thi URL destination policy**. Kiểm đúng behavior theo **version, engine và output context đang dùng**.

## 2. Vì sao autoescaping là phòng vệ quan trọng?

Không tin cậy input là một thực tế phổ biến: HTTP form, query parameters, file metadata, webhook, JSON từ đối tác, bản ghi database, queue, comment, Markdown, log fields và đầu ra AI đều có thể chứa markup-like text.

Nếu application ghép dữ liệu thô vào HTML source:

~~~javascript
// SAI: userName được trình duyệt parse như HTML source.
const html = "<h2>" + userName + "</h2>";
container.innerHTML = html;
~~~

thì chuỗi dữ liệu có thể thay đổi **cấu trúc DOM**. Với template autoescaping:

~~~html
<h2>{{ userName }}</h2>
~~~

trong một engine có **HTML autoescaping enabled**, giá trị `userName` được xử lý như text tại vị trí đó. Nhưng dấu `{{ }}` chỉ là cú pháp minh họa; không suy mọi template engine dùng `{{ }}` và có escaping giống nhau.

### Tác dụng thực

- Giảm lỗi quên escape ở từng view.
- Tạo một **safe default** cho plain text rendering.
- Đặt encoding tại **đầu ra** thay vì biến đổi dữ liệu lúc lưu.
- Khi kết hợp typed components, làm data path có thể review được.

**Giới hạn:** autoescape không thay SQL parameterization, NoSQL schema, command argv, LDAP escaping, URL allowlist, sanitizer cho rich HTML hoặc authorization.

## 3. Luồng dữ liệu: từ source đến parser

~~~mermaid
flowchart TD
    A["Input: HTTP/DB/queue/AI"] --> B["Type/domain validation"]
    B --> C["Canonical data in storage"]
    C --> D{"Output consumer"}
    D --> E["HTML template: autoescaping"]
    D --> F["DOM: textContent/text binding"]
    D --> G["URL: builder + scheme/host policy"]
    D --> H["Rich HTML: sanitizer + trusted sink"]
    D --> I["SQL/CLI/etc.: parameterized APIs"]
    E --> J["Browser HTML parser"]
    F --> K["Text node"]
    G --> L["Navigation/resource"]
    H --> J
~~~

Sai lầm thường gặp là đánh dấu dữ liệu `isSafe=true` ngay khi vào database rồi **dùng chung cờ đó cho mọi sink**. Một chuỗi HTML-text-escaped an toàn ở `<p>...` không tự an toàn khi đưa vào `href`, CSS, JavaScript source hoặc SQL query.

## 4. Các khái niệm dễ bị nhầm

| Khái niệm | Bảo vệ gì? | Không bảo vệ gì? |
|---|---|---|
| **Autoescaping** | Tự encode ở vị trí output theo engine/mode | Không tự kiểm URL scheme, quyền hay lệnh SQL |
| **Contextual output encoding** | Encode dữ liệu cho grammar tại sink | Không quyết định user có quyền xem dữ liệu |
| **HTML sanitization** | Parse và giới hạn markup/attributes/URLs theo policy | Không biến một string thành SQL parameter |
| **Input validation** | Kiểm kiểu/format/length/business rules | Không thay encoding tại browser |
| **Canonicalization** | Đưa một biểu diễn về dạng thống nhất theo hợp đồng | Không làm text “safe for HTML” |
| **Parameter binding** | Giữ data tách khỏi SQL/LDAP/XPath statement syntax | Không bảo vệ DOM rendering sau query |
| **Authorization** | Kiểm principal/tenant/resource/operation | Không trung hòa parser injection |
| **CSP/Trusted Types** | Hạn chế một số browser execution/DOM sinks | Không là sanitizer/encoder phổ quát |

Một thiết kế tốt thường cần **nhiều lớp**, nhưng mỗi lớp chịu trách nhiệm cụ thể.

## 5. “Mode mặc định” phụ thuộc vào những gì?

Một framework có thể quyết định escaping qua:

1. **Template engine và phiên bản:** Jinja2 khác Django Templates, EJS khác Handlebars.
2. **Template filename/extension:** `.html` có thể được tự escape trong khi templates không rõ tên hoặc string-templates có cấu hình khác.
3. **Global environment config:** bật/tắt autoescape hoặc chọn callback theo tên template.
4. **Block-level override:** một đoạn template tắt autoescape cục bộ.
5. **Expression modifier:** `safe`, `raw`, helper trả trusted wrapper.
6. **Component API:** text interpolation khác API nhận raw HTML.
7. **Output mode:** HTML template, plain text email, XML, JSON, Markdown và JavaScript khác nhau.
8. **Compiler/runtime boundary:** SSR, hydration, browser DOM và các transformations hậu render.
9. **Third-party plugin:** helpers/filters có thể trả đối tượng bypass escaping.
10. **Security policy:** sanitizer, URL policy, CSP, Trusted Types, feature flags.

**Không đủ để nói “Framework X mặc định an toàn”.** Cần hỏi: template nào, môi trường render nào, mode đang hiệu lực ở expression này, output đi vào parser nào?

## 6. Context quyết định tính an toàn

~~~html
<p>TEXT_HERE</p>
<a href="URL_HERE" title="ATTR_TEXT_HERE">Link</a>
<div style="color: CSS_VALUE_HERE">...</div>
<script>const initial = JS_OR_JSON_HERE;</script>
~~~

| Vị trí | Parser/cú pháp | Biện pháp chính |
|---|---|---|
| `<p>TEXT_HERE</p>` | HTML text | Autoescaping/text node |
| Quoted attribute text | HTML attribute | Template attribute escaping/DOM property phù hợp |
| `href` destination | URL + HTML attribute | URL parsing + scheme/host policy + safe binding |
| CSS property value | CSS grammar | Property-specific allowlist/typed style binding |
| Inline script source | HTML raw-text + JavaScript | Tránh chèn raw; dùng JSON-safe embedding/data transport |
| Rich HTML fragment | HTML parser | Sanitizer HTML-aware + narrow trusted sink |
| HTTP header | HTTP header grammar | Header serializer, reject controls |
| SQL statement | SQL grammar | Prepared statement/parameters |

**HTML text escaping có thể không đủ trong ngữ cảnh lồng nhau.** Ví dụ trong `href`, ký tự nguy hiểm không nhất thiết chứa `<` hoặc quotes; một URL không mong muốn có thể dùng scheme mà policy không cho phép.

## 7. Quoted và unquoted HTML attributes

Tạo HTML bằng nối chuỗi:

~~~javascript
// SAI: value nằm trong unquoted attribute.
const html = "<div title=" + label + ">...</div>";
~~~

Whitespace, dấu `=`, dấu `>`, quotes và những ký tự khác có thể ảnh hưởng parser state của **unquoted attribute**. Trường hợp có quote nhưng không escape tương ứng cũng nguy hiểm:

~~~javascript
// SAI: label raw có thể phá quoted attribute.
const html = '<div title="' + label + '">...</div>';
~~~

Ưu tiên DOM:

~~~javascript
const div = document.createElement("div");
div.title = label;  // label được gán như dữ liệu thuộc tính text.
div.textContent = "Nội dung";
~~~

**Không suy `setAttribute`/DOM property luôn an toàn với mọi tên thuộc tính.** `onclick`, URL-related properties, dynamic `style` hoặc `srcdoc` có semantics đặc biệt; cần allowlist **attribute name** và policy của value. Tương tự, một template engine escape tốt cho quoted attributes không biến raw event-handler JavaScript thành an toàn.

## 8. Không escape khi lưu database

Một anti-pattern:

~~~text
POST comment "<i>Ghi chú</i>"
 -> HTML-escape thành "&lt;i&gt;Ghi chú&lt;/i&gt;"
 -> lưu DB
 -> React text binding / template autoescape lần nữa
 -> UI hiện "&lt;i&gt;..." (double encoding)
~~~

Cách đúng:

~~~text
POST plain text
 -> type/length validation
 -> lưu canonical plain text
 -> web HTML template autoescape
 -> React/Vue DOM text binding
 -> email HTML template escape theo vị trí
 -> CSV serializer và spreadsheet-safe policy riêng
~~~

Chỉ chuẩn hóa/biến đổi đầu vào khi **nghiệp vụ yêu cầu và hợp đồng dữ liệu rõ**. Không lưu một chuỗi đã HTML-escaped rồi đặt tên `safeForEverything`.

## 9. Escaping khác sanitization của rich HTML

Một tính năng ghi chú plain text và một trình soạn rich text là **hai loại dữ liệu**:

- **Plain text**: giữ nguyên ký tự `<`, `>`, `&`; render như text.
- **Rich HTML**: một tập markup có chủ đích (`p`, `strong`, `em`, links...) cần **parse, sanitizer allowlist và policy** trước khi đưa vào HTML fragment sink.

Không thể dùng HTML-escape toàn bộ rich HTML nếu muốn giữ formatting; cũng không thể bỏ escaping toàn bộ chỉ vì người dùng cần chữ đậm.

~~~text
Untrusted rich source
 -> HTML-aware sanitizer / approved render policy
 -> approved HTML fragment (context-bound)
 -> reviewed fragment sink
~~~

Một chuỗi đã qua sanitizer **không tự an toàn trong JavaScript, CSS, SQL hay HTTP header**. Nếu sanitizer policy, library hoặc browser behavior thay đổi, cần hồi quy trên corpus của rich content và re-evaluate cached/legacy data khi phù hợp.

## 10. Đặt câu hỏi theo sink, không theo helper name

Khi review một dòng render, sử dụng bảng:

| Câu hỏi | Ví dụ |
|---|---|
| Dữ liệu đến từ đâu? | Query, DB, webhook, file hoặc AI output |
| Kiểu ngữ nghĩa là gì? | PlainText, ApprovedRichHtml, URL, CSS token |
| Template engine nào chạy? | Django/Jinja2, Twig, Blade, Thymeleaf, React... |
| Autoescape có bật ở vị trí này không? | Global/template/block/expression |
| Có bypass mode không? | `safe`, `raw`, `v-html`, `innerHTML` |
| Context output thật là gì? | Text, attribute, URL, JS, CSS, HTML fragment |
| Có transformation sau escaping không? | Decode entities, stringify, innerHTML, DOM mutation |
| Ai có quyền đưa dữ liệu đến sink? | Principal/role/tenant/resource authorization |
| Test nào chứng minh behavior? | Snapshot + DOM/integration/property tests |

**Một review đạt yêu cầu phải trả lời đủ chuỗi source → transform → mode → sink → parser → observed behavior.**

## 11. Django Templates: autoescape mặc định và `safe`

Trong **Django Template Language (DTL)**, HTML autoescaping thường được bật theo mặc định:

~~~django
<h1>{{ profile.display_name }}</h1>
<p>{{ profile.biography }}</p>
~~~

Nếu `profile.display_name` là `<b>Lan</b>`, output HTML text được escape để trình duyệt hiển thị các dấu góc như văn bản.

Các cơ chế cần audit:

~~~django
{# TẮT autoescape cục bộ: chỉ khi context đã được review #}
{% autoescape off %}
  <div>{{ profile.biography }}</div>
{% endautoescape %}

{# safe đánh dấu data được tin là HTML, không sanitize #}
<div>{{ profile.biography|safe }}</div>
~~~

**`safe` không phải bộ lọc HTML sanitizer.** Nó đánh dấu rằng value được phép đi qua HTML escaping trong ngữ cảnh đó. Nếu `biography` là plain text hay rich HTML chưa được sanitizer, đây là bypass cần sửa.

### Django `format_html` và `mark_safe`

~~~python
from django.utils.html import format_html
from django.utils.safestring import mark_safe

def render_label(display_name):
    # format_html escape format arguments trong HTML text context.
    return format_html("<strong>{}</strong>", display_name)

def unsafe_label(display_name):
    # SAI: mark_safe không tự kiểm user content.
    return mark_safe("<strong>" + display_name + "</strong>")
~~~

`format_html` phù hợp khi **format string/markup cố định thuộc code**, còn arguments là dữ liệu cần escape; không biến toàn bộ dynamic HTML/URL/JS thành an toàn. `mark_safe` chỉ nên xuất hiện trong các helper đã có contract chặt, nơi markup **được tạo và kiểm soát bởi ứng dụng**, hoặc đã qua rich HTML sanitizer theo policy.

### Bài test tối thiểu

1. View bình thường render tên chứa `<` và `&` như văn bản.
2. Không có `safe`/`autoescape off` ở điểm nhận plain text.
3. Helper tạo HTML có test output DOM, không chỉ snapshot entities.
4. Dữ liệu từ database được coi là untrusted tại lần render tiếp theo.

## 12. Jinja2: `select_autoescape` và template environment

Jinja2 cho phép cấu hình autoescape ở `Environment`. Với file templates, nên cấu hình rõ dựa trên tên:

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True,
        default=True,
    ),
)

template = env.get_template("profile.html")
html = template.render(display_name="<b>Lan</b>")
~~~

Đây là cấu hình minh họa của Jinja2, không có nghĩa **mọi nơi dùng Jinja2 đều bật autoescaping mặc định**. `Environment` không cấu hình hoặc application dùng `Template(...)`/`from_string(...)` có thể có mode khác. Trong Flask, cách cấu hình view/template selection do Flask quản lý có thể khác một Jinja2 environment tự tạo.

### Bypass mode

~~~jinja2
<h2>{{ display_name }}</h2>

{# Chỉ dùng cho HTML đã được phê duyệt #}
<div>{{ rich_html | safe }}</div>

{% autoescape false %}
  <p>{{ display_name }}</p>
{% endautoescape %}
~~~

`|safe` và `autoescape false` **không tự validate**. Bật/tắt mode ở block có thể tác động nhiều variables và includes; kiểm scope thay vì chỉ search dòng expression.

### Template từ string là một boundary riêng

~~~python
# SAI nếu raw_user_text được phép quyết định template source.
template = env.from_string(raw_user_text)
rendered = template.render(private_data=context)
~~~

Đây có thể trở thành **server-side template injection** nếu ứng dụng compile untrusted text thành cú pháp Jinja2. Autoescaping chỉ ảnh hưởng **output representation**, không phải quyền mà template expressions có thể truy cập trong quá trình evaluation.

Hướng đúng cho plain text là compile **template cố định do ứng dụng sở hữu**, rồi truyền `raw_user_text` như một data value:

~~~python
template = env.from_string("<p>{{ message }}</p>")
rendered = template.render(message=raw_user_text)
~~~

Với sản phẩm thực sự cho người dùng viết templates, cần separate sandbox/grammar/capabilities, resource limits và authorization; không coi autoescape là sandbox.

## 13. MarkupSafe và kiểu “đã được tin cậy”

Jinja2 thường làm việc với khái niệm **Markup-safe strings** qua thư viện MarkupSafe:

~~~python
from markupsafe import Markup, escape

raw = "<b>A&B</b>"
escaped = escape(raw)       # HTML representation an toàn cho text.
trusted = Markup(raw)       # Tin dữ liệu là markup; KHÔNG sanitize.
~~~

### Sai lầm thường gặp

~~~python
from markupsafe import Markup

def unsafe_card(user_note):
    return Markup("<div>" + user_note + "</div>")
~~~

Tạo `Markup` từ kết quả ghép raw input có thể bypass autoescaping. Với markup cố định, hãy **escape dynamic arguments** trước khi ghép hoặc sử dụng template autoescaping; với rich HTML, dùng approved sanitizer.

### Trusted type là hợp đồng về provenance

Một wrapper chỉ có giá trị khi **ai được phép tạo wrapper** và **biến đổi nào được cho phép sau đó** được kiểm soát. Nếu caller có thể tự viết `Markup(user_input)`, compiler/runtime không còn biết dữ liệu từ nguồn nào. Type hints trong Python hoặc TypeScript cũng không thể tự chứng minh runtime input từ HTTP là trusted.

## 14. Flask/Jinja2: xác minh engine và template path thật

Flask thường cung cấp Jinja2 autoescaping cho HTML templates theo cấu hình framework. Nhưng một codebase có thể:

- Tạo `jinja2.Environment` thứ hai với config khác.
- Render một template từ string hoặc extension ít gặp.
- Tắt escaping ở block/filter.
- Trả raw HTML được xây bằng string concatenation ngoài template engine.
- Gửi data ra frontend rồi dùng `innerHTML` sau khi JSON parse.

Ví dụ handler ưu tiên template:

~~~python
from flask import render_template, request

@app.get("/profile")
def profile_page():
    display_name = request.args.get("name", "")
    return render_template(
        "profile.html",
        display_name=display_name,
    )
~~~

~~~jinja2
<!-- templates/profile.html -->
<h2>{{ display_name }}</h2>
~~~

**Cần kiểm giới hạn kiểu/length và authorization theo nghiệp vụ**, không chỉ dựa vào template escaping. Khi chuyển từ file-based template sang `render_template_string` hoặc thay file extension, hãy viết regression test cho mode **thực sự đang chạy**, không suy từ tên hàm.

## 15. Twig (PHP): `autoescape`, `raw` và template provenance

Với Twig ở chế độ HTML escaping:

~~~twig
<h2>{{ customer.name }}</h2>
<p>{{ customer.comment }}</p>
~~~

Những điểm cần review:

~~~twig
{# Raw output: chỉ dùng cho HTML đã approved #}
<div>{{ customer.richHtml|raw }}</div>

{% autoescape false %}
  <div>{{ customer.comment }}</div>
{% endautoescape %}
~~~

`|raw` **không sanitize**. Twig có cấu hình autoescape theo environment/strategy; kiểm `html`, `js`, `css`, `url` hay chiến lược đang được sử dụng đúng nơi thay vì giả định mọi expression có cùng security behavior. Nếu template dùng dynamic includes hoặc custom filters trả safe markup, review cả **source/return type** của helper.

### Một vấn đề về escaping strategy

Một giá trị được escape theo **HTML text** không tự phù hợp cho JavaScript literal hoặc URL destination. Twig escaping strategy là một công cụ; vẫn cần thiết kế **không ghép dữ liệu vào executable source** và có URL/attribute policies phù hợp.

## 16. Laravel Blade: `{{ }}` so với `{!! !!}`

Blade thường HTML-escape output của escaped echo:

~~~blade
<h2>{{ $customer->name }}</h2>
<p>{{ $customer->comment }}</p>
~~~

Ngược lại:

~~~blade
{{-- SAI cho untrusted plain text: raw echo bypass escaping --}}
<div>{!! $customer->comment !!}</div>
~~~

`{!! !!}` có nghĩa raw/unescaped output, không phải sanitizer. Blade còn có những phương thức xuất dữ liệu cho JSON/JavaScript trong trang; cần dùng helper chính thức của version đang chạy, không tự thay bằng một `htmlspecialchars` hoặc `json_encode` chung cho mọi script context.

### Review checklist riêng

- Có Blade files với raw echo dành cho plain text không?
- Có custom components/helpers render HTML fragments không?
- Dữ liệu DB đã pre-escaped rồi Blade escape lần nữa không?
- Email template, notification preview và web template có cùng policy text/rich HTML không?
- JSON nhúng script có dùng **framework-supported safe serialization** và test đóng thẻ script không?

## 17. Spring Thymeleaf: `th:text` so với `th:utext`

Trong một HTML template:

~~~html
<h2 th:text="${customer.name}">Tên mặc định</h2>
<p th:text="${customer.note}">Ghi chú</p>
~~~

`th:text` render text theo escaping của template mode. Trường hợp:

~~~html
<!-- Raw/unescaped text: chỉ dùng cho markup approved. -->
<div th:utext="${customer.richHtml}"></div>
~~~

`th:utext` không sanitize HTML. Một expression ${...} là *model value expression*; điều đó **không có nghĩa** mọi chỗ dùng expression đều tự escape, vì `th:utext` hay inlining modes có thể thay cách xuất kết quả.

### Các điểm đặc thù

- Template mode như HTML, XML, TEXT và JAVASCRIPT có semantics khác nhau; không dùng một snapshot HTML cho mọi mode.
- Attributes như `th:href` cần URL destination policy nếu phần URL do user tác động.
- JavaScript inlining/serialization có chức năng riêng, nhưng vẫn cần test **HTML parser boundary** khi script nằm trong HTML response.
- Nếu Spring application dùng `ModelAndView` cho nhiều template engines, audit cấu hình của **từng engine**, không suy từ sự hiện diện của Thymeleaf.

## 18. Handlebars, Mustache và EJS: “hai dấu ngoặc” khác “raw output”

Ví dụ Handlebars:

~~~handlebars
<p>{{comment}}</p>
<div>{{{approvedRichHtml}}}</div>
~~~

`{{comment}}` thông thường HTML-escape value; `{{{approvedRichHtml}}}` xuất unescaped string. Handlebars helpers có thể trả `SafeString`; đây là **trust bypass** nếu tạo từ raw user content.

Mustache cũng phân biệt escaped interpolation `{{name}}` và unescaped interpolation `{{{name}}}` hoặc dạng unescaped tương đương theo implementation.

EJS sử dụng cú pháp khác:

~~~ejs
<p><%= comment %></p>
<div><%- approvedRichHtml %></div>
~~~

Trong EJS, `<%= ... %>` thường cho escaped output và `<%- ... %>` cho unescaped output. Nhưng render code/type có thể bị custom engine behavior ảnh hưởng; kiểm version/config đang dùng.

### Cùng quy tắc

Đừng đặt helper `safeHtml` quanh dữ liệu thô chỉ để bypass escaping và giữ chữ đậm. Nếu cần rich HTML, đặt một sanitizer policy được review **trước** raw sink, rồi kiểm DOM output; nếu chỉ cần text, giữ escaped interpolation. Trong Handlebars, user có thể nhập một chuỗi chứa `{{...}}` như **data** mà không tự trở thành template source; chỉ khi ứng dụng **compile raw user string thành template** thì mới xuất hiện một trust boundary khác.

## 19. React: JSX text binding và `dangerouslySetInnerHTML`

React hỗ trợ render text qua JSX:

~~~jsx
function Comment({ comment }) {
  return <p>{comment}</p>;
}
~~~

Với `comment = "<img src=x>"`, React không diễn giải chuỗi ấy thành một element `img` ở vị trí text binding. Đây là hướng phù hợp cho plain text.

Đường bypass:

~~~jsx
function UnsafeComment({ comment }) {
  return <div dangerouslySetInnerHTML={{ __html: comment }} />;
}
~~~

`dangerouslySetInnerHTML` đặt HTML fragment vào parser và **không tự sanitize**. Nếu chỉ cần hiển thị dấu ngoặc, không dùng API này. Nếu cần rich HTML, áp dụng sanitizer theo policy riêng trước sink, review output và tests trên browser.

### URL không phải ordinary text

~~~jsx
function ProfileLink({ label, userUrl }) {
  return <a href={approvedExternalUrl(userUrl)}>{label}</a>;
}
~~~

`approvedExternalUrl` là **hàm policy do ứng dụng triển khai**: parse URL, giới hạn scheme/host, credentials, relative/absolute theo nghiệp vụ. React text escaping không xác định đích URL có được cho phép hay không; các phiên bản React có thể có xử lý mặc định đối với URL nguy hiểm, nhưng không dùng hành vi đó thay security policy của sản phẩm.

### `style` và dynamic props

React `style={{ color: value }}` là API nhận giá trị có cấu trúc, nhưng giá trị vẫn phải được validate theo **CSS property policy**. Không truyền một object từ JSON user để điều khiển tùy ý event handlers, component types hoặc privileged actions. JSX component selection/prop spreading cần review khi dữ liệu có thể ảnh hưởng **loại sink hoặc tên prop**.

## 20. Vue: interpolation, `v-text` và `v-html`

Vue template:

~~~vue
<template>
  <h2>{{ displayName }}</h2>
  <p v-text="comment"></p>
</template>
~~~

Các interpolation/text directives này render chuỗi như text, không yêu cầu caller tự HTML-escape.

Đường bypass:

~~~vue
<template>
  <!-- Chỉ dành cho nội dung HTML được tin cậy theo policy -->
  <article v-html="approvedRichHtml"></article>
</template>
~~~

`v-html` đưa giá trị vào raw HTML rendering; **không tự sanitize**. Đây là điểm cần review toàn bộ provenance của `approvedRichHtml`.

### Dynamic URL/attribute

~~~vue
<template>
  <a :href="validatedWebsiteUrl">{{ label }}</a>
</template>
~~~

Escaping cho label không chứng minh `validatedWebsiteUrl` có scheme/host hợp lệ. Tương tự, dynamic directive/attribute names hoặc binding vào style cần allowlist; đừng đưa dữ liệu người dùng vào **template source được compile** tại runtime.

## 21. Angular: interpolation và HTML sanitization theo security context

Angular template có text interpolation:

~~~html
<h2>{{ displayName }}</h2>
<p [textContent]="comment"></p>
~~~

Angular cũng có cơ chế **sanitization theo security context** cho một số property bindings, ví dụ HTML được đưa vào `[innerHTML]`:

~~~html
<div [innerHTML]="richHtmlCandidate"></div>
~~~

Trong những trường hợp được Angular hỗ trợ, framework sanitize HTML content thay vì chỉ HTML-escape như text interpolation. **Không hiểu nhầm “sanitize” với bảo đảm mọi URL/CSS/JS/DOM đều an toàn**; behavior phụ thuộc phiên bản, policy và loại binding.

### Bypass sanitization có quyền lực lớn

~~~typescript
import { DomSanitizer } from "@angular/platform-browser";

// CHỈ ĐỂ NHẬN DIỆN ANTI-PATTERN:
const trusted = sanitizer.bypassSecurityTrustHtml(userHtml);
~~~

`bypassSecurityTrustHtml` là quyết định **tin** content cho HTML security context; nó không phải sanitizer. Các API bypass trust tương ứng cho URL/resource URL/script có rủi ro riêng. Không bọc raw user HTML trong bypass helper để “giải quyết warning”; sửa data contract hoặc đưa qua sanitizer/policy thật.

**Đừng ghép template Angular từ untrusted strings.** AOT/template compilation và các boundary của framework không nên bị biến thành một dynamic template interpreter cho nội dung do user kiểm soát.

## 22. Svelte: text interpolation và `{@html}`

Svelte render values qua thông thường text interpolation:

~~~svelte
<h2>{displayName}</h2>
<p>{comment}</p>
~~~

Khi dùng:

~~~svelte
<article>{@html approvedRichHtml}</article>
~~~

`{@html}` render raw HTML, không sanitize untrusted content. Cần tách plain text và rich HTML ngay từ data type, không ép mọi note thành HTML để giữ line breaks.

### Xử lý xuống dòng mà không cần raw HTML

Với plain text có newlines, có thể dùng CSS như `white-space: pre-wrap` trên text element hoặc split thành text nodes, thay vì gọi `innerHTML` với `replace("\n", "<br>")` trên dữ liệu raw.

## 23. Ma trận tóm tắt đường an toàn và đường bypass

| Engine/framework | Đường text/html escaped thường gặp | Đường raw/bypass cần review |
|---|---|---|
| Django Templates | `{{ value }}` với autoescape on | `|safe`, `mark_safe`, `autoescape off` |
| Jinja2 | `{{ value }}` khi HTML autoescape enabled | `|safe`, `Markup`, `autoescape false` |
| Flask/Jinja2 | HTML template autoescaping khi config phù hợp | Raw strings, custom environment, `safe` |
| Twig | `{{ value }}` với escaping strategy phù hợp | `|raw`, `autoescape false` |
| Blade | `{{ $value }}` | `{!! $value !!}` |
| Thymeleaf HTML | `th:text` | `th:utext` |
| Handlebars | `{{value}}` | `{{{value}}}`, `SafeString` |
| Mustache | `{{value}}` | `{{{value}}}` / unescaped interpolation |
| EJS | `<%= value %>` | `<%- value %>` |
| React | `{value}` là text content | `dangerouslySetInnerHTML` |
| Vue | `{{ value }}`, `v-text` | `v-html` |
| Angular | Interpolation / text binding; contextual sanitization | `bypassSecurityTrust*` và unsafe direct DOM |
| Svelte | `{value}` | `{@html value}` |

**Bảng không thay tra cứu config/version.** Ví dụ Jinja2 autoescape có thể tắt ở một environment; Angular `[innerHTML]` có sanitization còn Vue `v-html` không; nhiều helper trả “safe string” phụ thuộc runtime. Khi thay framework, phải kiểm behavior **ở template/sink đang deploy**.

## 24. Tại sao escape HTML text không đủ cho URL?

Một template:

~~~html
<a href="{{ userProvidedUrl }}">Tài liệu</a>
~~~

Giả sử engine HTML-escape dấu `"` và `<`, việc đó giúp giữ quoted attribute syntax, nhưng không tự xác định **đích được phép**. Dù output không phá HTML, một URL với scheme ngoài policy hoặc host giả mạo vẫn gây nguy cơ khác.

### URL policy hẹp

~~~javascript
function approvedExternalUrl(raw) {
  if (typeof raw !== "string" || raw.length < 1 ||
      raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  const url = new URL(raw); // Require absolute URL.
  if (url.protocol !== "https:" ||
      url.username !== "" || url.password !== "") {
    throw new TypeError("Disallowed URL");
  }
  return url.href;
}
~~~

Đây là **policy ví dụ cho external HTTPS links**, không phải SSRF protection đầy đủ. Một ứng dụng cần trusted hosts có thể kiểm hostname bằng parsed URL, với **exact allowlist/subdomain rules rõ**; một ứng dụng server-side fetch còn cần DNS/IP/redirect/egress controls. HTML escaping vẫn phải đúng ở bước serialize attribute nếu dùng HTML source template.

## 25. DOM APIs: text node so với HTML parser

Thử trên browser test:

~~~javascript
const raw = '<b title="x">Chào</b>';

const textHost = document.createElement("div");
textHost.textContent = raw;
console.assert(textHost.querySelector("b") === null);
console.assert(textHost.textContent === raw);

// Chỉ quan sát sự khác biệt của parser trong fixture cô lập.
const htmlHost = document.createElement("div");
htmlHost.innerHTML = raw;
console.assert(htmlHost.querySelector("b") !== null);
~~~

`textContent` là text sink với element thông thường; `innerHTML` là HTML fragment parser. Không suy `textContent` luôn an toàn để đặt dữ liệu tùy ý vào **`script` hoặc `style`**: text nội bộ của các element đó mang semantics JavaScript/CSS khi browser xử lý.

### Dùng text builder thay cho string HTML

~~~javascript
function renderCard(host, customer) {
  const title = document.createElement("h3");
  title.textContent = customer.displayName;

  const note = document.createElement("p");
  note.textContent = customer.note;

  host.replaceChildren(title, note);
}
~~~

Không cần escape `customer.note` trước. Nếu data đã bị HTML entity-encode trong DB, người dùng có thể nhìn thấy literal `&lt;` và các lớp sau có xu hướng decode bừa để chữa UI — tạo bypass mới.

## 26. JavaScript source là parser riêng, không phải HTML text

Ví dụ nguy hiểm:

~~~html
<script>
  // SAI nếu NAME được ghép raw thành JavaScript source.
  const displayName = "NAME_FROM_USER";
</script>
~~~

HTML escaping không đủ để biến một string thành **JavaScript literal** đúng. Hơn nữa, HTML parser xử lý `</script>` khi đọc HTML response trước khi JavaScript parser thấy nội dung.

### Hướng ưu tiên

- Đặt dữ liệu trong **JSON HTTP response** với MIME đúng rồi dùng Fetch.
- Dùng framework-supported **HTML-safe JSON serialization** để nhúng initial state vào HTML.
- Không dùng inline event handlers, `eval`, `new Function` hoặc template source compilation từ user input.
- Với SSR, kiểm cả HTML parser lẫn JSON round-trip và client hydration.

**JSON.stringify một mình chưa đủ** nếu JSON được chèn vào một `<script>` trong HTML source; cần bảo vệ boundary HTML raw text.

## 27. JSON trong `<script>`: hai lớp parse

Ví dụ một serializer minh họa:

~~~javascript
function serializeForHtmlScript(value) {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Top-level value is not JSON serializable");
  }
  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Trong ví dụ, literal `<` được biểu diễn như `\u003c` trong JSON source, giúp không xuất hiện `</script>` nguyên văn tại HTML tokenizer boundary; `JSON.parse` khôi phục lại giá trị. Thư viện/template helper production nên được sử dụng theo framework/version và cần kiểm dữ liệu thực, không mặc định tự xây một serializer dùng chung mọi script context.

### Test round-trip

~~~javascript
const fixture = {
  name: "</script><b>text</b>",
  other: "A&B",
  unicode: "\u2028\u2029"
};
const encoded = serializeForHtmlScript(fixture);
console.assert(encoded.includes("<") === false);
console.assert(JSON.parse(encoded).name === fixture.name);
~~~

`<script type="application/json">` là nơi chứa JSON text, nhưng HTML parser **vẫn** nhận ra closing script tag nếu raw input chèn vào. Dùng browser integration test để xác nhận markup không bị phá vỡ, không chỉ unit test về escaping.

## 28. CSS và dynamic styling: property value là một grammar

Cho phép client chọn color:

~~~javascript
const COLOR_RE = /^#[0-9A-Fa-f]{6}$/;

function approvedColor(raw) {
  if (typeof raw !== "string" || !COLOR_RE.test(raw)) {
    throw new TypeError("Invalid color");
  }
  return raw;
}

function renderLabel(label, color) {
  label.style.color = approvedColor(color);
}
~~~

Không đưa raw user data vào `style.cssText` hoặc CSS source theo string concatenation. Nếu chỉ cần theme, nên dùng **enum → server-owned class name**. `CSS.escape` được thiết kế cho **CSS identifier**, không thay một CSS property-value validator hoặc URL policy.

### Test negative

- Đúng 6 ký tự hex và `#` → accept.
- 5/7 digits, ký tự non-hex, declaration separator, URL-like string → reject.
- Null, object, array, overlong string → reject.
- Không có thay đổi CSS property ngoài `color`; không tạo network request ngoài policy.

## 29. Mode phải được định nghĩa theo output type

Một ứng dụng có thể có các template:

~~~text
profile.html
invoice-email.html
receipt.txt
report.xml
initial-state.js
receipt.csv
~~~

Chế độ dành cho HTML text **không phải** chế độ chung cho tất cả các file trên. Ví dụ:

| Output | Kiểu dữ liệu nên truyền | Cơ chế phù hợp |
|---|---|---|
| HTML page | Plain text + cấu trúc do template sở hữu | HTML escaping theo context |
| HTML email | Plain text + approved links | HTML escaping + URL policy |
| Plain text email | Plain text | Text formatter, xử lý header riêng |
| XML | Typed values | XML-aware serializer |
| JSON API | JSON-compatible values | JSON serializer + response MIME |
| Inline JSON state | JSON-compatible values | HTML-safe JSON script embedding |
| CSV | Cell values | CSV serializer + formula-safe policy nếu cần |
| HTTP header | Bounded field values | Header builder/serializer |

Nếu một utility tên `escapeHtml` được gọi từ CSV/email-header/SQL path, cần xác minh vì có thể là **encoding sai ngữ cảnh**. Đừng chọn escaping strategy bằng cách nhìn một chuỗi dữ liệu “có dấu góc hay không”; chọn theo **parser sẽ nhận dữ liệu**.

## 30. Template source compilation là trust boundary khác output escaping

Trong Jinja2, Twig hoặc những engines có ngôn ngữ biểu thức, việc **compile untrusted template source** khác việc **render một dữ liệu dưới template đã được duyệt**.

~~~text
Đường an toàn cho plain text:
  server-owned template source
    + untrusted data value
    -> escaped output

Đường rủi ro SSTI:
  untrusted data
    -> template source compiler
    -> evaluator / object access / helpers
    -> output
~~~

Ngay cả khi autoescape bật, engine vẫn có thể **evaluate expressions trước rồi mới escape kết quả**. Do đó autoescaping không chặn **server-side template injection** nếu người dùng được đưa text vào vị trí template source.

### Test oracle

- User notes có `{{ ... }}` hoặc ${...}` vẫn là text khi nghiệp vụ quy định plain text.
- Không có lời gọi `compile`/`from_string` từ untrusted data path.
- Nếu product thực sự hỗ trợ user-defined templates, có **sandbox/capability model, scoped data, restricted functions, quotas và human approval** tương ứng; không đánh đồng đó với ordinary comments.
- Các helper có side effects (file/network/process/database) không thể được gọi chỉ qua template text ngoài policy.

## 31. Framework helper có thể âm thầm chuyển mode

Một custom filter/helper thường là nơi bypass xảy ra:

~~~python
def dangerous_rich_text_filter(value):
    # SAI: filter tự tuyên bố text là HTML trusted.
    return Markup("<section>" + value + "</section>")
~~~

Trong Handlebars:

~~~javascript
// SAI khi value chưa được HTML-escape/sanitize.
Handlebars.registerHelper("highlight", function (value) {
  return new Handlebars.SafeString("<mark>" + value + "</mark>");
});
~~~

Hàm `SafeString` hoặc `Markup` không biến input thành trusted bằng phép màu. Một helper nhận plaintext có thể tạo HTML **có markup cố định** và escape dynamic arguments đúng context, nhưng phải kiểm mọi đường dữ liệu, đặc biệt **nối/format/replace sau escaping**.

### Hướng review

1. Helper nhận **plain text, already-approved HTML hay URL**?
2. Có đoạn nào gọi constructor `SafeString`/`Markup`/`mark_safe`?
3. Có build raw HTML với string interpolation không?
4. Cấu hình filter có thể được thay bởi plugin/user-controlled helper không?
5. Có unit test với `<`, `&`, quotes, existing entities và Unicode không?
6. Output có bị đưa vào một **parser khác sau helper** không?

## 32. Rich HTML sanitizer là điểm cấp quyền cho markup

Thiết kế API hẹp:

~~~text
renderPlainText(value: PlainText)
  -> DOM text / escaped template expression

renderRichContent(value: RichHtmlSource)
  -> HTML-aware sanitizer with approved policy
  -> reviewed HTML fragment sink
~~~

Sanitizer HTML-aware thường cần policy về:

- Elements được phép: ví dụ `p`, `strong`, `em`, `ul`, `li`.
- Attributes được phép, loại bỏ event handlers.
- URL schemes/destinations cho `href` và `src`; cân nhắc `srcset` có grammar riêng.
- SVG/MathML, embedded media, iframe và custom elements nếu sản phẩm hỗ trợ.
- Styles và CSS property values.
- Chế độ parse/serialize và browser compatibility.
- Maximum input size/depth/node count.

Đây là **policy đề xuất để review**, không phải danh sách chung bảo đảm an toàn. Hãy dùng sanitizer được bảo trì và thử với browser/HTML parser của sản phẩm, thay vì tự xóa `<script>` bằng regex.

### Không coi `<script>` là trường hợp duy nhất

XSS có thể phát sinh ở nhiều HTML/CSS/URL/event contexts; một regex thay `<script>` là chưa đủ và có thể phá dữ liệu hợp lệ. Sanitizer phải parse HTML, kiểm element/attribute/URI policies và serialize output theo semantics của thư viện.

## 33. Trusted Types: hạn chế cấp nhầm quyền ở DOM sinks

Trên browser hỗ trợ **Trusted Types**, CSP có thể yêu cầu một số DOM sinks nhận trusted values:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types approved-html
~~~

Đây là **ví dụ policy directive**, phải xác minh browser support và integration với framework; không dùng một header làm bằng chứng mọi DOM sink được kiểm.

Một policy cho HTML content có thể gọi sanitizer được duyệt:

~~~javascript
// Pseudocode: sanitizeHtml phải là HTML-aware sanitizer thật.
const policy = window.trustedTypes?.createPolicy("approved-html", {
  createHTML(source) {
    return sanitizeHtml(source);
  },
});
~~~

`sanitizeHtml` là **placeholder cho API sanitizer đã review**, không phải browser API mặc định. Nếu policy chỉ trả `source`, thì Trusted Types đã bị biến thành **trust-all wrapper** và không cải thiện bản chất dữ liệu.

### Không nhầm Trusted Types với bảo vệ ngoài browser

Trusted Types không bind SQL/LDAP, không bảo vệ OS command, không kiểm tenant authorization và không tự sửa một URL destination sai. Nó còn phụ thuộc cách framework hoạt động với DOM sinks và những adapters đã được review.

## 34. CSP là defense-in-depth, không thay mode của template

Ví dụ một CSP hướng hạn chế nguồn script:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REQUEST_NONCE'; object-src 'none'; base-uri 'self'
~~~

`REQUEST_NONCE` chỉ là placeholder; hệ thống thực cần nonce mới, đủ ngẫu nhiên, gắn đúng response và scripts được phép. Không copy một nonce cố định vào cấu hình production.

CSP có thể giúp hạn chế một số hành vi khi xảy ra injection, nhưng:

- Một user link sang domain trái policy sản phẩm vẫn có thể gây phishing.
- Nội dung plain text được raw-render vẫn có thể làm thay đổi DOM/UX.
- CSS/HTML injection không phải lúc nào cũng cần JavaScript execution để gây tác hại.
- Một CSP report không tự chứng minh exploit đã xảy ra.
- Browser khác nhau có mức hỗ trợ khác nhau.

**Không tắt template autoescaping vì đã bật CSP.**

## 35. SSR + hydration: hai lần diễn giải cùng dữ liệu

Trong server-side rendering:

~~~text
Database text
 -> server template/component renderer
 -> HTML source
 -> browser HTML parser
 -> client hydration
 -> component update / third-party widget
~~~

Ngay cả khi SSR output ban đầu escaped đúng, client có thể:

1. Đọc giá trị từ JSON initial state.
2. Decode HTML entities.
3. Ghép giá trị vào raw HTML string.
4. Gọi `innerHTML` hoặc một third-party widget có HTML parsing sink.

Khi đó dữ liệu lại **vượt trust boundary mới**; “đã autoescape trên server” không làm client render an toàn vĩnh viễn.

### Các tests quan trọng

- Xem HTML source **trước hydration**.
- Xem DOM structure **sau hydration**.
- Update component với stored text chứa HTML-looking chars.
- Kiểm SSR initial JSON và closing script tag.
- Kiểm third-party tooltips, chart labels, editor previews và error banners.
- Kiểm các paths chỉ chạy khi client-side navigation hoặc hot reload.

Một mismatch SSR/hydration không mặc định là security bug; cần xác định parser state, sink và dataflow có thật sự tạo markup/side effects ngoài ý định không.

## 36. Template inheritance, partials, includes và macros

Escaping mode có thể khác khi template:

- `include`/`extends` một file có extension hoặc configuration khác.
- Dùng block-level `autoescape off` hoặc macros tạo trusted markup.
- Import helpers trả `SafeString`/`Markup`/`safe`.
- Nối hai fragments mà caller không biết fragment là text hay HTML.
- Dùng email template được generate từ một shared component.

### Tình huống

~~~text
Page template: autoescape ON
  -> include "legacy-card.txt"
     -> helper returns raw HTML
        -> parent inserts fragment into attribute/JS context
~~~

Không thể chỉ nhìn file `page.html` để khẳng định toàn bộ render graph an toàn. Cần kiểm **render tree** và **return contract** của macros/partials. Một helper trả approved HTML fragment không nên được sử dụng như quoted attribute, URL value hay JavaScript literal.

## 37. Translation/i18n: bản dịch không tự là template đáng tin

Một ứng dụng đa ngôn ngữ có thể dùng translation strings:

~~~text
Xin chào, {name}!
Welcome, {name}!
~~~

Nếu translator được phép gửi HTML markup hoặc placeholder vị trí **code/attribute**, i18n trở thành một boundary mới:

- Bản dịch có thể do người ngoài đội kỹ thuật biên tập qua SaaS.
- Một placeholder có thể được dùng trong text ở ngôn ngữ A nhưng attribute/URL ở ngôn ngữ B.
- Một helper “translate-html” có thể bỏ escaping để giữ định dạng.
- Translation bundle có thể được cập nhật ngoài quy trình build/app review.

### Thiết kế tốt hơn

1. Dùng **typed placeholders** và text binding cho các giá trị người dùng.
2. Nếu cần định dạng chữ đậm/link, ưu tiên **component interpolation** hoặc markup fragments được framework kiểm soát thay raw HTML string từ translator.
3. Xác định quyền biên tập translation strings và quy trình review/publish.
4. Kiểm mọi locales, không chỉ locale mặc định.
5. Test values chứa `<`, quotes, emoji và HTML entity-looking text xuyên locales.

Không coi “chuỗi đến từ file dịch” là trusted HTML tuyệt đối; provenance và output context mới quyết định quyền được parse.

## 38. Markdown, BBCode, WYSIWYG và HTML rich text

Một ứng dụng có thể nhận Markdown:

~~~markdown
**Chào** [tài liệu](https://example.test/)
~~~

Markdown renderer chuyển source sang HTML. Đây là bước **text-to-HTML transformation**, không giống plain-text autoescaping:

~~~text
Untrusted Markdown
 -> Markdown parser
 -> HTML fragment
 -> HTML sanitization + URL policy
 -> approved HTML sink
~~~

Một số engines cho phép raw HTML trong Markdown, link protocols tùy ý, hoặc custom plugins. Trước khi bật rich text:

- Quy định có cho **raw HTML** hay không.
- Kiểm URL schemes/hosts và image/media embedding.
- Giới hạn document size/depth, node count và output size.
- Dùng sanitizer sau Markdown→HTML khi policy yêu cầu, tránh tin rằng Markdown syntax tự an toàn.
- Kiểm renderer/plugin version và output trên browser thật.

**HTML-escape Markdown trước khi parse** không phải giải pháp tổng quát: có thể phá semantics và thúc đẩy code decode/bypass khác. Chọn pipeline rõ theo product contract.

## 39. Third-party widgets: escaping nằm sâu trong dependencies

Một component chart/table/tooltip có thể có API:

~~~javascript
chart.setTooltipContent(userDescription);
table.setCellLabel(userName);
editor.loadPreview(userMarkdown);
~~~

Tên phương thức không cho biết implementation có dùng `textContent` hay `innerHTML`. Trước khi truyền text chưa tin:

1. Đọc tài liệu/API contract của library và phiên bản đang dùng.
2. Kiểm callback cho phép trả DOM node/text thay vì raw HTML.
3. Xác định helper nào có tên `html`/`unsafe`/`raw`.
4. Kiểm plugins có bỏ sanitizer hoặc thay allowlist không.
5. Nếu chỉ có HTML string API, dùng approved sanitizer/wrapper hẹp và E2E DOM tests.
6. Regression test sau mỗi dependency upgrade.

### Hướng thay thế

~~~javascript
function makeTooltipTextNode(description) {
  const node = document.createElement("span");
  node.textContent = description;
  return node;
}
~~~

Đây là ví dụ một **DOM node builder**; chỉ dùng được nếu widget thực sự hỗ trợ nhận node. Không tự chuyển text thành HTML vì library có method mang tên “content”.

## 40. Email, logs và admin dashboard: dữ liệu đi qua nhiều renderer

Một record được nhập hôm nay có thể xuất hiện ngày mai:

~~~text
Feedback form
 -> database (plain text)
 -> HTML email template
 -> support agent inbox preview
 -> admin dashboard
 -> CSV export
 -> data warehouse dashboard
~~~

Mỗi consumer cần serialization riêng:

- **HTML email:** HTML text escaping, safe links, email-specific templating.
- **Plain text email:** giữ raw text, nhưng email headers cần serializer riêng.
- **Admin dashboard:** JSX/text binding hoặc escaped server template; không tin dữ liệu vì nó nằm trong DB.
- **CSV:** CSV serialization và formula-safe policy theo spreadsheet clients.
- **Logs/SIEM:** structured logging, không render raw HTML/Markdown từ input.
- **PDF/doc generation:** dùng API tạo text/layout theo công cụ, không coi HTML-escaped text là định dạng phổ quát.

Nếu application lưu `&lt;b&gt;...` trong database để “an toàn”, các downstream exports sẽ hiển thị entities hoặc developers sẽ gọi một decoder tùy tiện, dẫn đến **second-order injection** khi dữ liệu được parse lại.

## 41. Double encoding và thứ tự escape/decode

Một HTML text encoder không idempotent:

~~~javascript
function escapeHtmlText(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected text");
  }
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const raw = "<b>Lan</b>";
const once = escapeHtmlText(raw);
const twice = escapeHtmlText(once);
console.assert(once === "&lt;b&gt;Lan&lt;/b&gt;");
console.assert(twice !== once);
~~~

Không dùng đoạn này để thay browser text APIs; nó chỉ minh họa representation của HTML **source** khi cần xây trong ngữ cảnh text.

### Lỗi điển hình

1. Controller escape comment trước khi lưu.
2. Template autoescape comment đã escape một lần nữa.
3. UI hiển thị literal `&lt;`.
4. Dev viết helper `decodeEntities(comment)` rồi gán `innerHTML`.
5. Stored text có cơ hội trở thành markup ở lần render kế tiếp.

**Sửa dataflow, không vá bằng “smart decode”.** Giữ canonical text trong storage; render tại sink đúng mode; migrate dữ liệu đã pre-escaped bằng quy trình có thể phân biệt encoded data với literal entities.

## 42. Migration và thay engine/template extension

Các sự kiện vận hành có thể âm thầm đổi escaping behavior:

- Đổi `.html` thành `.txt` hoặc template name extension không được autoescape callback nhận diện.
- Chuyển Jinja2 template file sang `from_string`.
- Đổi EJS sang Handlebars nhưng giữ helper raw output.
- Thay React text node bằng widget yêu cầu HTML strings.
- Chuyển Blade escaped echo thành raw echo để giữ formatting.
- Thêm translation helper hoặc Markdown preview plugin.
- Đổi version sanitizer hoặc policy cho allowed tags/links.
- Chuyển SSR renderer sang client hydration code có DOM mutation.

### Checklist thay đổi

1. Ghi hiện trạng escaping modes theo engine và template type.
2. Đặt negative fixtures từ dữ liệu có `<`, `&`, quotes, Unicode và URLs.
3. Chụp HTML source và DOM structure trước migration.
4. Review mọi raw/bypass helpers và đường shared component.
5. Chạy regression tests cho web/email/admin/export.
6. Nếu cần thay sanitizer policy, kiểm backward compatibility dữ liệu rich content đã lưu.
7. Bật canary/monitor browser errors và reported security events theo policy.
8. Có rollback plan; tránh toggle global autoescape để chữa một view riêng lẻ.

## 43. Vận hành config: “bật autoescape mặc định” chưa đủ

Một policy vận hành có thể yêu cầu:

| Thành phần | Policy | Kiểm chứng |
|---|---|---|
| HTML templates | Autoescape on / explicit mode | Startup/test config assertion |
| Templates từ string | Disabled for untrusted template source; nếu cần fixed source phải rõ autoescape | Source review + unit test |
| Raw HTML bypass | Chỉ trong approved wrapper/module | Static search + codeowner review |
| Rich HTML sanitizer | Version/policy có owner | Unit corpus + browser E2E |
| URLs | Scheme/destination policy | Invalid schemes/hosts tests |
| JSON embedding | Framework-supported HTML-safe serializer | Browser parse + JSON round-trip |
| DOM sinks | Prefer text APIs, limit raw HTML | Linter/static analysis + integration |
| CSP/Trusted Types | Defense-in-depth phù hợp browser | Policy tests/report-only rollout |
| Email templates | HTML/text output tách biệt | Snapshot + sanitization test |
| Logger/admin viewer | Structured, redacted, safe text | Privacy/security tests |

### Không sửa config dựa vào giả định

Một framework được nâng phiên bản có thể thay mode hoặc plugin behavior. **Đọc release notes/API docs trong công việc triển khai thực tế** và chạy tests; bài học này không coi một bảng tổng quan là cam kết vĩnh viễn của mọi version.

## 44. Code ownership, exception registry và audit raw output

Để tránh mode an toàn bị bypass vì một yêu cầu UI nhỏ, đội có thể tổ chức:

1. **Owner cho view engine configuration** (backend platform).
2. **Owner cho sanitizer và trusted HTML wrappers** (AppSec + frontend).
3. **Review gate** cho `safe/raw/innerHTML/v-html/th:utext`.
4. **Exception registry**: mục đích, owner, input provenance, sanitizer version, test ID và ngày review.
5. **Linter/static rule** tìm các unsafe sink constructs, nhưng phải review context để tránh false positives.
6. **Regression corpus** có negative valid text và malicious-looking syntax fixtures thuộc quyền kiểm thử.
7. **CI tests** chứng minh escaping mode trên các engine thực tế.
8. **Upgrade playbook** chạy lại tests khi framework/template engine đổi version.
9. **Incident feedback** chuyển findings thành test và sửa ngay nơi trust boundary bị vượt.

Không nên tạo một global helper `renderAsSafeHtml(raw, true)` mà bất kỳ caller nào cũng dùng được; như vậy policy bị rút thành một boolean và không còn provenance.

## 45. Test template engine thật: không chỉ kiểm helper encoder

Một unit test `escapeHtmlText("<") === "&lt;"` chỉ chứng minh encoder riêng. Nó không bảo đảm **view đang bật mode đó** hoặc dữ liệu không bị decode/reparse sau khi render.

### Jinja2 render test

~~~python
import unittest
from jinja2 import Environment, DictLoader, select_autoescape


class JinjaEscapingModeTests(unittest.TestCase):
    def setUp(self):
        self.env = Environment(
            loader=DictLoader({
                "profile.html": "<p>{{ name }}</p>",
            }),
            autoescape=select_autoescape(
                enabled_extensions=("html",),
                default_for_string=True,
                default=True,
            ),
        )

    def test_html_template_escapes_plain_text(self):
        template = self.env.get_template("profile.html")
        raw = '<img src="invalid">'
        rendered = template.render(name=raw)

        self.assertIn("&lt;img", rendered)
        self.assertNotIn("<img", rendered)
        self.assertIn("<p>", rendered)  # Markup thuộc template.

    def test_html_template_preserves_display_value(self):
        raw = "Công ty <QA> & phát triển"
        html = self.env.get_template("profile.html").render(name=raw)
        self.assertIn("&lt;QA&gt;", html)
        self.assertIn("&amp;", html)


if __name__ == "__main__":
    unittest.main()
~~~

Test này có thể chạy với Jinja2 được khai báo trong dependencies dự án. Nó kiểm **source HTML**, chưa kiểm browser parsing/hydration; cần E2E nếu nội dung được chuyển tới client scripts hoặc third-party widgets.

### Django template engine test

~~~python
from django.template import Context, Engine

engine = Engine(autoescape=True)
template = engine.from_string("<p>{{ note }}</p>")
html = template.render(
    Context({"note": "<b>đây là text</b>"})
)

assert "<b>đây là text</b>" not in html
assert "&lt;b&gt;" in html
~~~

Đây là ví dụ cho **Django Templates** và cần Django environment/dependencies thích hợp. Một test production phải dùng **render path của ứng dụng thật**, vì view có thể sử dụng template backend hoặc settings khác.

## 46. Static checks: phát hiện đường bypass dễ bỏ sót

Có thể tìm (bằng linter/static analysis hoặc code review, không nhất thiết grep đơn giản) những constructs:

~~~text
safe | raw | mark_safe | Markup | SafeString
autoescape off | autoescape false
dangerouslySetInnerHTML | v-html | {@html}
th:utext | bypassSecurityTrustHtml
innerHTML | outerHTML | insertAdjacentHTML
document.write | eval | new Function
compile(templateFromUser) | from_string(untrusted)
raw HTML echo in Blade/EJS/Handlebars
~~~

### Không gắn nhãn mọi occurrence là exploit

Một `dangerouslySetInnerHTML` có thể dùng content đã được sanitize theo policy; `mark_safe` có thể dùng markup cố định do code tạo. Static signal cần **review provenance và output sink**, không tuyên bố lỗ hổng chỉ vì tên API.

### Quy tắc dễ tự động hóa hơn

1. Bắt mọi call tới raw HTML sinks đi qua **approved module**.
2. Bắt trust wrapper constructors không nằm trong allowlisted paths.
3. Bắt việc tạo template source từ request/DB fields mà không có restricted-template policy.
4. Bắt việc tắt global autoescaping trong HTML render environment.
5. Bắt unescaped output ở view templates chứa user content theo test fixtures.
6. Kiểm dependency version/sanitizer policy thay đổi cần review của owner.

## 47. Playwright: kiểm DOM không phát sinh markup ngoài ý định

Ví dụ fixture độc lập chạy với `@playwright/test`:

~~~javascript
import { test, expect } from "@playwright/test";

test("plain text remains text and not a DOM image", async ({ page }) => {
  await page.setContent('<div id="comment"></div>');
  const raw = '<img src="invalid" onerror="alert(1)">';

  await page.locator("#comment").evaluate((element, text) => {
    element.textContent = text;
  }, raw);

  await expect(page.locator("#comment")).toHaveText(raw);
  await expect(page.locator("#comment img")).toHaveCount(0);
  await expect(page.locator("#comment script")).toHaveCount(0);
});

test("text with ampersand is not pre-escaped", async ({ page }) => {
  await page.setContent('<p id="note"></p>');
  const raw = "A&B <QA>";

  await page.locator("#note").evaluate((element, text) => {
    element.textContent = text;
  }, raw);

  await expect(page.locator("#note")).toHaveText(raw);
  await expect(page.locator("#note")).not.toHaveText("&amp;");
});
~~~

Các test này chứng minh sự khác biệt **DOM text vs HTML parser** trong fixture; chưa chứng minh route/backend của sản phẩm thật dùng `textContent`. Cần có **E2E đi từ API/stored record tới component đang deploy**, kiểm mọi render mode và client hydration.

## 48. React server render test: escaped output đúng ở JSX text

Ví dụ có thể chạy trong môi trường Node đã cài React và `react-dom`:

~~~javascript
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const raw = '<img src="invalid" onerror="alert(1)">';
const element = React.createElement("p", null, raw);
const html = renderToStaticMarkup(element);

assert.equal(html.includes("<img"), false);
assert.equal(html.includes("&lt;img"), true);
~~~

Mục tiêu là xác minh **JSX text binding của framework**. Không tự suy cách một custom component render content từ việc test React built-in `p`: custom component vẫn có thể gọi `dangerouslySetInnerHTML` hoặc dùng third-party chart tooltip.

### Test raw sink policy riêng

Nếu ứng dụng có `RichHtmlViewer`, test phải kiểm:

1. Input được đi qua **approved sanitizer**.
2. Elements/attributes ngoài allowlist bị loại bỏ.
3. URLs được lọc theo policy.
4. DOM sau render đúng allowed markup.
5. `RichHtmlViewer` không nhận raw plain text chỉ vì caller truyền `isTrusted=true`.

## 49. Kiểm URL policy và HTML-safe script serialization

Với các helper ở mục 24 và 27:

~~~javascript
import assert from "node:assert/strict";

const accepted = approvedExternalUrl(
  "https://example.test/docs?q=a%26b"
);
assert.equal(new URL(accepted).protocol, "https:");

for (const input of [
  "javascript:alert(1)",
  "data:text/html,fixture",
  "http://example.test/",
  "file:///etc/hosts",
  "/relative/path",
  "https://user:pass@example.test/",
]) {
  assert.throws(() => approvedExternalUrl(input));
}

const inputState = {
  text: "</script><b>example</b>",
  ampersand: "A&B",
};
const serialized = serializeForHtmlScript(inputState);
assert.equal(serialized.includes("<"), false);
assert.deepEqual(JSON.parse(serialized), inputState);
~~~

**Giới hạn:** test URL policy này chỉ yêu cầu HTTPS absolute URL và cấm credentials; **không kiểm hostname trust** hoặc SSRF protections. Với link navigation, app cần quyết định có cho external hosts tùy ý không. Với server fetch, bắt buộc thêm egress/DNS/IP/redirect checks.

## 50. Test SSR và hydration theo một record thật

Một test tích hợp quan trọng:

~~~text
User tạo note có markup-looking text
 -> DB lưu canonical plain text
 -> SSR render HTML source
 -> Browser parse DOM
 -> Client hydration
 -> User mở modal/edit/tooltip
 -> Browser cập nhật DOM
~~~

Assertions:

1. DB giữ đúng text, không lưu HTML entities thay dữ liệu gốc.
2. SSR HTML source encoded đúng ở text/attribute contexts.
3. Browser DOM hiển thị text đúng, không có extra elements/handlers.
4. JSON initial state được embed/parse an toàn.
5. Client component update không chuyển sang raw HTML sink.
6. Modal/tooltip/table/export dùng đúng policy dù là đường render khác.
7. Tenant khác không đọc được record từ API dù UI render an toàn.
8. Khi đổi locale/theme, output không mất hoặc double-escape ký tự.

Không kiểm riêng snapshot HTML rồi kết luận toàn bộ frontend an toàn; **browser DOM và event behavior** mới giúp xác nhận parser đã làm gì.

## 51. Ma trận kiểm thử framework escaping mode

Các ca dưới đây dùng **synthetic fixtures**. Mỗi hàng phải được áp dụng vào framework/version/template/output cụ thể. `PASS` không nhất thiết có nghĩa dữ liệu được chấp nhận: nếu một field sai schema, **reject trước sink** cũng là kết quả đúng. Nếu data là plain text hợp lệ, hệ thống cần **hiển thị chính xác như text và không cho parser diễn giải thành code/markup ngoài ý định**.

| ID | Ngữ cảnh/điều kiện | Kỳ vọng |
|---|---|---|
| FM-001 | Django template text interpolation | Escaped HTML text mặc định khi mode on |
| FM-002 | Django `|safe` với raw user text | Code review/test đánh dấu unsafe bypass |
| FM-003 | Django `{% autoescape off %}` trên user text | Không được xuất hiện trong plain text path |
| FM-004 | Django `format_html` với static markup + dynamic arg | Arg được escape đúng context |
| FM-005 | Django `mark_safe` trên string concatenation | Không vượt review gate |
| FM-006 | Jinja2 `.html` có `select_autoescape` | Plain text được escaped |
| FM-007 | Jinja2 template extension không nằm trong config | Mode phải có contract/test rõ, không suy đoán |
| FM-008 | Jinja2 `from_string` trong environment riêng | Escaping mode được xác minh |
| FM-009 | Jinja2 `|safe` trên raw input | Bị cấm hoặc có sanitizer policy trước |
| FM-010 | Jinja2 block-level `autoescape false` | Chỉ tồn tại ở approved case, có tests |
| FM-011 | Jinja2 `Markup(userInput)` | Không cấp trust cho raw input |
| FM-012 | Jinja2 template source từ user note | Không compile trong plain text flow |
| FM-013 | Flask file-based HTML render | Autoescape được kiểm theo route/config |
| FM-014 | Flask custom Jinja environment | Không mặc định kế thừa policy của Flask |
| FM-015 | Twig escaped expression trong HTML text | Render như text |
| FM-016 | Twig `|raw` với comment chưa sanitizer | Không đưa raw vào HTML |
| FM-017 | Twig autoescape strategy không phải HTML | Test đúng output context thực |
| FM-018 | Blade `{{ $value }}` | HTML escaping cho plain text |
| FM-019 | Blade `{!! $value !!}` từ user input | Bị chặn hoặc approved rich HTML only |
| FM-020 | Blade JSON nhúng HTML script | Dùng helper an toàn theo framework/version |
| FM-021 | Thymeleaf `th:text` | Escaped text trong HTML mode |
| FM-022 | Thymeleaf `th:utext` từ plain text | Không sử dụng |
| FM-023 | Thymeleaf text vs HTML template mode | Tests theo đúng parser output |
| FM-024 | Handlebars `{{value}}` | Plain text escaped |
| FM-025 | Handlebars `{{{value}}}` | Raw bypass được review riêng |
| FM-026 | Handlebars helper `SafeString` từ raw input | Fail security review |
| FM-027 | Mustache escaped interpolation | Không thành HTML markup |
| FM-028 | Mustache unescaped interpolation | Chỉ approved HTML |
| FM-029 | EJS `<%= value %>` | Escaped output |
| FM-030 | EJS `<%- value %>` với user comment | Không render raw |
| FM-031 | React JSX string child | Text không tạo DOM node mới |
| FM-032 | React `dangerouslySetInnerHTML` plain text | Không được dùng |
| FM-033 | React HTML fragment đã sanitize | Browser DOM thuộc allowlist |
| FM-034 | React dynamic `href` | URL policy được áp dụng |
| FM-035 | React dynamic props/style từ JSON user | Không cho phép raw privileged prop names |
| FM-036 | Vue `{{value}}` text interpolation | Text vẫn nguyên nghĩa |
| FM-037 | Vue `v-text` | Không tạo markup |
| FM-038 | Vue `v-html` raw content | Cần approved sanitizer/trust |
| FM-039 | Vue dynamic `:href` | Scheme/destination policy |
| FM-040 | Angular interpolation | Plain text không HTML-evaluate |
| FM-041 | Angular `[innerHTML]` | Sanitization theo context/version được kiểm |
| FM-042 | Angular `bypassSecurityTrustHtml` từ raw input | Bị cấm |
| FM-043 | Angular bypass resource URL/script trust | Review capability context riêng |
| FM-044 | Svelte `{value}` | Text escaped |
| FM-045 | Svelte `{@html value}` | Raw HTML bypass được kiểm |
| FM-046 | Source text có `<b>` | Hiển thị literal trong plain text |
| FM-047 | Text chứa `&` | Không làm sai giá trị hiển thị |
| FM-048 | Text chứa quotes đơn/kép | Không thoát HTML attribute |
| FM-049 | Text có existing `&lt;` | Không tự decode thành HTML |
| FM-050 | Text chứa emoji/Unicode | Round-trip đúng, không hỏng encoding |
| FM-051 | Empty/null/missing field | Theo schema; không coercion thành raw HTML |
| FM-052 | Database record đã lưu HTML entities | Test phát hiện double encoding/data migration |
| FM-053 | Template output bị decode rồi gán `innerHTML` | Không cho secondary parsing từ plain text |
| FM-054 | HTML quoted attribute text | Không chèn thêm attributes |
| FM-055 | HTML unquoted attribute từ raw input | Không sử dụng |
| FM-056 | Dynamic attribute name do user chọn | Server/component allowlist |
| FM-057 | Event-handler attribute từ raw input | Không tạo script execution sink |
| FM-058 | URL `javascript:` trong `href` | Reject theo URL policy |
| FM-059 | URL `data:` ngoài policy | Reject |
| FM-060 | URL HTTPS được cho phép | Link đúng destination |
| FM-061 | URL host lookalike khi allowlist yêu cầu | Exact host policy reject |
| FM-062 | URL có credentials | Reject nếu policy cấm |
| FM-063 | CSS color 6-digit hex | Accept theo policy |
| FM-064 | CSS color với raw declaration bổ sung | Reject |
| FM-065 | `style.cssText` từ raw input | Không dùng |
| FM-066 | CSS selector identifier | `CSS.escape`/DOM API phù hợp, không nhầm value |
| FM-067 | HTML page nhúng JSON chứa `</script>` | Không đóng thẻ script sớm |
| FM-068 | HTML-safe JSON serialization | `JSON.parse` round-trip đúng |
| FM-069 | Raw `JSON.stringify` nối HTML script | Regression test phát hiện risk |
| FM-070 | Plain JSON HTTP response | JSON serializer/MIME đúng, client safe render |
| FM-071 | Markdown chứa raw HTML | Renderer policy + sanitizer |
| FM-072 | Markdown link không thuộc URL policy | Destination được reject/neutralize |
| FM-073 | Rich HTML có `strong` hợp lệ | Allowed markup hiển thị |
| FM-074 | Rich HTML có event handler | Sanitizer loại bỏ |
| FM-075 | Sanitized HTML sau đó bị nối raw HTML | Không bypass sau sanitizer |
| FM-076 | Trusted wrapper tạo từ raw input | Không bypass trust policy |
| FM-077 | Trusted Types policy trả raw source | Fail review, không trust-all |
| FM-078 | CSP blocked inline script report | Điều tra context, không kết luận tự động exploit |
| FM-079 | SSR text trước hydration | HTML source escaping đúng |
| FM-080 | SSR dữ liệu sau hydration | DOM text vẫn đúng, không thêm markup |
| FM-081 | Third-party tooltip nhận text | Kiểm API thực dùng text vs HTML |
| FM-082 | Translation locale mới chứa markup | Component text/format policy không bị bypass |
| FM-083 | Email HTML dùng stored text | HTML template escape tại sink |
| FM-084 | Email plain text dùng stored text | Không hiển thị entities do pre-escape |
| FM-085 | CSV export dùng stored text | CSV + formula safety, không HTML encoding |
| FM-086 | Log viewer nhận markup-looking text | Structured logging, safe text rendering |
| FM-087 | Template filename đổi `.html` → `.txt` | Mode regression được phát hiện |
| FM-088 | Framework version/sanitizer upgrade | Re-run escape/sanitization corpus |
| FM-089 | User khác tenant có ID hợp lệ | Authz deny dù output escaping đúng |
| FM-090 | Sanitizer lỗi/timeout | Fail closed, không fallback raw HTML |

### Assertions quan trọng

- **Text fidelity:** trình duyệt hiển thị nguyên nội dung plain text, không mất dấu `<`/`&` hoặc sinh literal entities do double encoding.
- **DOM structure:** không có tags/attributes/handlers mới từ plain text.
- **URL/CSS policy:** value được kiểm theo đích/grammar, không chỉ HTML escaped.
- **Rich HTML:** chỉ markup thuộc sanitizer allowlist.
- **Mode integrity:** mỗi render path dùng đúng engine/template mode đã được duyệt.
- **Authority:** escaping không thay quyền đọc/ghi của principal/tenant.
- **No unsafe fallback:** mọi lỗi validator/sanitizer không chuyển sang raw output.

## 52. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế | Hướng xử lý |
|---|---|---|
| “Framework tự escape nên không thể XSS” | Bypass/raw sinks và contexts khác vẫn tồn tại | Inventory paths/modes |
| “Mọi `{{value}}` đều escape” | Mỗi template engine/config có semantics riêng | Test renderer thật |
| “Autoescape luôn mặc định bật” | Phụ thuộc environment/template name/type | Explicit config + CI assertion |
| “`|safe` nghĩa là đã sanitize” | Thường là đánh dấu bỏ escaping | Approved sanitizer trước |
| “`Markup` tự làm sạch HTML” | Constructor có thể chỉ cấp trust | Hạn chế quyền tạo wrapper |
| “`format_html` biến mọi URL thành an toàn” | HTML escaping arguments không đủ cho URL policy | Parse/allowlist destination |
| “Twig `|raw` chỉ làm đậm chữ” | Có thể mở HTML parser cho raw data | Rich HTML renderer có policy |
| “Blade `{!! !!}` là cách sửa escaped text” | Bypass escaping có thể gây XSS | Sửa dataflow/canonical storage |
| “Thymeleaf `th:utext` escape tốt hơn” | Đây là unescaped text output | Dùng `th:text` với plain text |
| “Handlebars SafeString bảo vệ khỏi injection” | Wrapper có thể bỏ escaping | Kiểm nguồn và construction |
| “React `dangerouslySetInnerHTML` an toàn vì React” | Đây là raw HTML sink | Chỉ approved rich HTML |
| “Vue `v-html` tự sanitize” | Raw HTML rendering không phải sanitizer | Sanitizer + URL policy |
| “Angular `bypassSecurityTrustHtml` sanitize” | API bypass contextual sanitization | Không dùng cho raw user HTML |
| “Svelte `{@html}` giống `{value}`” | Một bên parse HTML, một bên text | Tách mode |
| “Escaped HTML text an toàn trong `href`” | Scheme/host có rủi ro độc lập | URL policy |
| “Quoted attribute chỉ cần escape `<`” | Quote và parser state cũng quan trọng | Framework/DOM attribute API |
| “`setAttribute` an toàn với mọi attribute” | Event handlers/URL/style có semantics riêng | Allowlist attribute name |
| “`textContent` luôn text-only ở mọi tag” | `script`/`style` có semantics code/CSS | Chỉ ordinary text elements |
| “`JSON.stringify` đủ để nhúng JSON vào HTML script” | HTML parser xử lý closing script delimiter | HTML-safe JSON serialization |
| “Đã escape trên server thì client không cần” | Hydration/widget có thể parse lại data | Browser DOM tests |
| “Dữ liệu lấy từ DB là trusted HTML” | Lưu trữ không thay nguồn điều khiển | Encode tại consumer |
| “Chỉ cần thay `<script>` bằng chuỗi rỗng” | HTML parser có nhiều cách biểu diễn/contexts | HTML-aware sanitizer |
| “CSS.escape có thể sanitize `style.cssText`” | CSS.escape dùng cho identifier | Property allowlist/typed API |
| “CSP thay được template escaping” | CSP là defense-in-depth | Giữ safe sinks |
| “Trusted Types tự làm sạch dữ liệu” | Nó giới hạn/sàng lọc kiểu ở một số sinks | Policy gọi sanitizer thật |
| “Template có autoescape thì không thể SSTI” | Template compiler có thể evaluate source từ user | Cấm compile untrusted template source |
| “HTML sanitizer cũng an toàn cho SQL/OS” | Grammar hoàn toàn khác | Parameterized/structured APIs |
| “Một sanitizer dùng được vĩnh viễn” | Policy/library/browser thay đổi | Versioned regression |
| “Đã render một lần thì dữ liệu safe mãi” | Đổi sink hoặc decode phá provenance | Revalidate theo sink mới |
| “Test snapshot là đủ” | Browser DOM/hydration có thể khác source | E2E DOM assertions |
| “Escape càng sớm càng tốt” | Dễ double encode và mất context | Lưu canonical, escape tại sink |
| “Bật raw chỉ ở một component là ít rủi ro” | Shared component được dùng ở nhiều flows | Render tree/dataflow review |
| “Không có báo cáo CSP thì không có XSS” | Telemetry phụ thuộc browser/policy/coverage | Prevention tests và monitoring |
| “Text đã escape tức là user được quyền xem” | Escaping không giải quyết authz | Resource/tenant permissions |

## 53. Checklist code review và vận hành escaping mode

### A. Inventory, config và phiên bản

1. Đã liệt kê tất cả template engines/framework render HTML chưa?
2. Đã xác định version và code path đang deploy của từng engine chưa?
3. Đã ghi cấu hình autoescape của từng environment chưa?
4. File-based templates, from-string templates, macros và includes có mode rõ không?
5. Extension `.html`, `.txt`, `.xml`, `.js` có strategy phù hợp không?
6. Template mode HTML/XML/TEXT/JavaScript có được phân biệt không?
7. Có test nhận ra global autoescape bị tắt ngoài ý định không?
8. Có owner cho config escaping/sanitizer không?
9. Có change control khi đổi template extension/version không?
10. Có regression fixtures chứa ký tự markup-like và Unicode không?

### B. Data model và provenance

11. Plain text có được lưu canonical, không HTML-encode khi ghi DB không?
12. Có phân biệt PlainText, RichHtmlSource, ApprovedRichHtml, URL, CSS token không?
13. Có biết nguồn dữ liệu từ HTTP/DB/queue/partner/AI output không?
14. Có coi stored/legacy content là untrusted tại consumer mới không?
15. Có xác định ai được phép tạo trusted wrapper không?
16. Có helpers cấp trust tùy tiện từ raw string không?
17. Có bước decode/normalize sau guard làm đổi semantics không?
18. Có cờ `isSafe` generic dùng xuyên mọi contexts không?
19. Có kiểm unknown third-party data trước khi render không?
20. Authorization có độc lập với escaping không?

### C. Output sinks và mode

21. Plain text trong HTML page có dùng text binding/HTML autoescape không?
22. HTML attributes có được quote/serialize theo context không?
23. Dynamic tag/attribute names có exact allowlist không?
24. Dynamic URL values có scheme/destination policy không?
25. `srcset`, `srcdoc`, iframe và embedded content có policy riêng không?
26. Dynamic CSS có property/enum allowlist, không raw `cssText` không?
27. Inline JavaScript có tránh chèn raw data thành source không?
28. JSON initial state có HTML-safe script serializer không?
29. Rich HTML có approved sanitizer và allowlisted markup không?
30. CSV, email, XML, HTTP headers có serializer riêng không?
31. User data sau JSON.parse có render bằng safe DOM API không?
32. `textContent` có chỉ dùng ở ordinary text elements không?
33. Có third-party widget nội bộ dùng `innerHTML` mà caller không biết không?
34. Có test DOM sau hydration/client updates không?

### D. Framework bypass controls

35. Django `|safe`, `mark_safe`, `autoescape off` có được review không?
36. Jinja2 `|safe`, `Markup`, `autoescape false` có approved provenance không?
37. Jinja2 from-string compilation có lấy template source từ trusted code không?
38. Twig `|raw` và escaping strategies có được test đúng context không?
39. Blade `{!! !!}` chỉ dùng cho approved HTML không?
40. Thymeleaf `th:utext` có bị giới hạn ở rich HTML flows không?
41. Handlebars triple mustache/`SafeString` có review guard không?
42. EJS unescaped output có bị chặn khỏi plain text fields không?
43. React `dangerouslySetInnerHTML` có sanitizer policy không?
44. Vue `v-html` có approved rich HTML contract không?
45. Angular bypass-trust APIs có review quyền và context không?
46. Svelte `{@html}` có approved provenance không?
47. Framework helper/macro trả safe HTML có bị gọi ở sai context không?
48. Linter/static analysis có tìm các unsafe constructs trên không?
49. Raw bypass exceptions có owner, lý do, tests và ngày review không?

### E. Verification và vận hành

50. Unit tests có kiểm HTML text vs raw output không?
51. Tests có dùng engine/template config thực thay vì mock quá đơn giản không?
52. Có browser DOM tests xác minh không sinh tags/handlers từ text không?
53. Có tests cho quotes/ampersand/Unicode/double encoding không?
54. URL tests có unsafe scheme, credentials và host policy không?
55. HTML-safe JSON tests có closing script delimiter/round-trip không?
56. Rich HTML sanitizer tests có allowed và disallowed cases không?
57. SSR + hydration + third-party component tests có được chạy không?
58. Email/admin/CSV có cùng canonical data nhưng policy output riêng không?
59. Có cross-tenant/field-level authorization tests không?
60. Có tests cho template extension/mode migration không?
61. Sanitizer error có fail closed thay vì raw fallback không?
62. CSP/Trusted Types có test trên browsers hỗ trợ và không thay prevention không?
63. CI có owner/reviewer cho bypass code changes không?
64. Regression corpus có cả dữ liệu hợp lệ kỳ lạ để tránh overblocking không?
65. Logs/SIEM/notifications có tránh raw secrets và content XSS thứ cấp không?
66. Có thể tái hiện một finding bằng test ID/build/version/corpus không?
67. Dependency upgrade có chạy lại tests trên renderer thực không?
68. Có rollback khi mode migration gây mất data fidelity hoặc mở XSS không?
69. Code review có theo source → transform → mode → sink → parser không?
70. Có ghi rõ giới hạn của bằng chứng test và những sinks chưa được bao phủ không?

**Checklist không nên chỉ được đánh dấu bằng cảm giác.** Với mỗi câu “có”, hãy trỏ tới file config/code path, test case và hành vi thực được quan sát. Không dùng output escaping để thay lời giải của một lỗi authorization hoặc template source compilation.

## 54. Tình huống tổng hợp: cổng hỗ trợ SaaS qua nhiều framework/render modes

Một cổng hỗ trợ khách hàng có các chức năng:

- API backend nhận ticket với `title`, `noteText`, `websiteUrl` và tùy chọn `richDescriptionSource`.
- Backend dùng **Django Templates** để gửi HTML email.
- Frontend dùng **React** để hiển thị ticket và chỉnh sửa ghi chú.
- Admin dashboard được chuyển từ server-rendered HTML sang React client-side navigation.
- Một Markdown preview plugin hiển thị bài hướng dẫn.
- Worker xuất CSV/report; mỗi tenant chỉ được xem ticket của mình.

### Dữ liệu thử

~~~json
{
  "title": "Lỗi <thanh toán> & phụ phí",
  "noteText": "Nhờ kiểm tra <b>trước 16:00</b>",
  "websiteUrl": "https://docs.example.test/help?q=fees%26tax",
  "richDescriptionSource": "**Ghi chú quan trọng**"
}
~~~

Các ký tự `<b>` trong `noteText` có **nghĩa văn bản**, không phải thẻ HTML. Nếu product muốn rich content, dùng field riêng và policy riêng thay vì đoán từ việc string có `<`.

### Thiết kế cũ có vấn đề

~~~python
def unsafe_create_ticket(payload, repo):
    # SAI: HTML escaping ở data layer.
    note = payload["noteText"].replace("<", "&lt;")
    return repo.insert({
        "title": payload["title"],
        "noteText": note,
        "websiteUrl": payload["websiteUrl"],
        "richDescriptionSource": payload["richDescriptionSource"],
    })
~~~

~~~jsx
// SAI: note plain text bị đưa vào raw HTML parser.
function LegacyTicket({ ticket }) {
  return (
    <div>
      <h2>{ticket.title}</h2>
      <section dangerouslySetInnerHTML={{
        __html: ticket.noteText
      }} />
      <a href={ticket.websiteUrl}>Hướng dẫn</a>
    </div>
  );
}
~~~

Các vấn đề:

1. Chỉ replace `<` là HTML escaping không đầy đủ và còn làm hỏng data model.
2. `noteText` sau lưu không còn đúng giá trị nguồn; React text binding có thể double-encode.
3. `dangerouslySetInnerHTML` **bỏ escaping** ở một consumer; nếu data có nguồn khác hoặc bị decode sau lưu, ranh giới bị vượt.
4. `websiteUrl` được gán mà không có URL destination policy sản phẩm.
5. `richDescriptionSource` chưa có policy về Markdown/raw HTML/link schemes.
6. Repo không có bằng chứng tenant/resource authorization trước data release.
7. Email/CSV/admin có thể dùng lại cùng HTML-escaped fields sai context.

### Contract thay thế

~~~text
Ticket.title: PlainText, required, <= 120 Unicode code points
Ticket.noteText: PlainText, required, <= 4000 code points
Ticket.websiteUrl: ApprovedExternalHttpsUrl
Ticket.richDescriptionSource: RichTextSource (optional)
Ticket.tenantId: server-owned from authenticated principal
Ticket.id: opaque, generated server-side
~~~

Các giới hạn **120/4000** chỉ minh họa và phải lấy từ product requirements. Không chuyển `tenantId` từ request body thành authority chỉ vì nó đúng kiểu.

### Backend tạo ticket bằng canonical data

~~~python
def parse_ticket_input(body):
    if not isinstance(body, dict):
        raise TypeError("Expected object")
    allowed = {
        "title", "noteText",
        "websiteUrl", "richDescriptionSource",
    }
    if not set(body).issubset(allowed):
        raise ValueError("Unsupported field")

    title = body.get("title")
    note = body.get("noteText")
    if not isinstance(title, str) or not 1 <= len(title) <= 120:
        raise ValueError("Invalid title")
    if not isinstance(note, str) or not 1 <= len(note) <= 4000:
        raise ValueError("Invalid note")

    rich = body.get("richDescriptionSource")
    if rich is not None and (
        not isinstance(rich, str) or len(rich) > 8000
    ):
        raise ValueError("Invalid rich source")

    return {
        "title": title,
        "noteText": note,
        "websiteUrl": body.get("websiteUrl"),
        "richDescriptionSource": rich,
    }
~~~

Hàm trên là **parse DTO minh họa**, chưa là production-ready: cần kiểm `websiteUrl` bằng parser URL/policy thực, HTTP body size, Unicode rules, unknown/missing fields của nghiệp vụ, và resource authorization. Điểm cốt lõi là **không HTML-escape title/note khi lưu**.

### React card có ranh giới rõ

~~~jsx
function TicketCard({ ticket }) {
  return (
    <article>
      <h2>{ticket.title}</h2>
      <p className="ticket-note">{ticket.noteText}</p>
      <a
        href={approvedExternalUrl(ticket.websiteUrl)}
        rel="noopener noreferrer"
      >
        Tài liệu
      </a>
    </article>
  );
}
~~~

`approvedExternalUrl` là helper policy đã minh họa ở mục 24; trong production có thể cần trusted host allowlist. Để giữ line breaks của plain text, dùng CSS `white-space: pre-wrap` trên `ticket-note`, không chuyển `\n` thành HTML source tự ghép.

### HTML email qua Django Templates

~~~django
<!-- ticket_email.html -->
<h1>{{ ticket.title }}</h1>
<p>{{ ticket.noteText }}</p>
<a href="{{ ticket.websiteUrl }}">Hướng dẫn</a>
~~~

Đây là template HTML có **escaping text/attribute**, nhưng `ticket.websiteUrl` vẫn phải được validate thành approved URL ở service trước render. Nếu cùng field đi sang plain text email, dùng formatter cho text chứ không gửi nội dung đã HTML-escaped.

### Rich description có đường riêng

~~~text
richDescriptionSource
 -> Markdown parser với raw HTML policy rõ
 -> HTML-aware sanitizer (allowed tags/attrs/URLs)
 -> ApprovedRichHtml value
 -> reviewed RichContent component/sink
~~~

Không lén dùng `dangerouslySetInnerHTML` cho `noteText`. Với `RichContent`, chỉ module có owner rõ được phép tạo trusted HTML và gọi raw sink. Cần có test browser DOM, trusted links, sanitizer failure và policy version. Nếu sanitizer bị lỗi, **không fallback sang raw rich source**.

### Worker, CSV và tenant

~~~text
Ticket event -> queue ticket ID
 -> worker re-check principal/tenant authorization
 -> DB query with bound parameters
 -> HTML email text template / CSV serializer
 -> authorized recipient/download
~~~

Worker không được coi nội dung ticket đã “trusted” do có `status=approved` hay vì đã từng render ở web. `approved` có thể là **business state**, không phải chứng chỉ rằng HTML/URL/SQL grammar đã an toàn.

### Bộ integration/E2E tests cho tình huống

1. Backend lưu `title`/`noteText` **nguyên văn** trong fixture DB.
2. Django HTML email escape text đúng, không sinh thẻ từ plain text.
3. React ticket card hiển thị `<b>` như text và không tạo element `b`.
4. Tên có dấu `&`/Unicode được hiển thị đúng, không double encode.
5. URL `javascript:`/`data:` bị policy reject.
6. HTTPS URL hợp lệ được parse/serialize đúng; host rules theo product.
7. Markdown có allowed formatting được hiển thị theo sanitizer policy.
8. Markdown/raw HTML chứa disallowed attrs bị loại bỏ.
9. Khi sanitizer fail, rich preview hiển thị controlled error hoặc text fallback an toàn, **không raw HTML**.
10. SSR initial ticket JSON không làm đóng sớm HTML script element.
11. Client hydration/tooltip/modal không chuyển plain text thành raw HTML.
12. CSV exporter không dùng HTML entities làm dữ liệu ô và có spreadsheet-safe policy.
13. Ticket ID thuộc tenant B bị từ chối ở API cho principal tenant A.
14. Worker chạy trễ vẫn recheck quyền/trạng thái theo policy.
15. Migration từ Django SSR sang React không bỏ sót escaping ở admin UI.
16. Chuyển extension/engine/template helper được CI test mode.
17. Raw/trusted HTML sink mới yêu cầu owner review.
18. Không có raw PII/user HTML trong SIEM notification.

### Kết quả mong đợi

Một triển khai đạt yêu cầu khi **mỗi consumer có output policy phù hợp**, dữ liệu canonical giữ đúng nghĩa trong storage, URLs được kiểm destination, rich content có sanitizer và permissions không phụ thuộc escaping. Một screenshot không có hộp thoại `alert` chưa chứng minh XSS không thể xảy ra; cần kiểm **parser state, DOM structure, event handlers và side effects** ở những luồng render thực tế.

## 55. Câu hỏi tự kiểm tra

1. Framework escaping mode khác HTML sanitization ở điểm nào?
2. Vì sao không thể nói tất cả template engines đều tự escape giống nhau?
3. Autoescaping thường bảo vệ ngữ cảnh nào và không bảo vệ những ngữ cảnh nào?
4. Vì sao cần biết output parser/sink thực sự chứ không chỉ framework name?
5. Input validation có thay thế output encoding không? Vì sao?
6. Parameter binding ở SQL/LDAP có thay HTML escaping ở UI không?
7. Vì sao plain text nên được lưu canonical thay vì HTML entities?
8. Double encoding xuất hiện như thế nào khi controller và template cùng escape?
9. Tại sao giải pháp “decode entities rồi gán innerHTML” có thể nguy hiểm?
10. Django `{{ note }}` và `{{ note|safe }}` khác nhau ở đâu?
11. Django `mark_safe` có kiểm HTML input không?
12. Khi nào `format_html` giúp xây một fragment với dynamic text an toàn hơn string concat?
13. Jinja2 `select_autoescape` giúp quản lý các template file extensions thế nào?
14. Tại sao Jinja2 `Environment` tự tạo có thể khác behavior của Flask templates?
15. Jinja2 `autoescape false` và `|safe` ảnh hưởng phạm vi escaping khác nhau thế nào?
16. `Markup(user_input)` có đảm bảo user input đã được sanitize không?
17. Vì sao compile untrusted text thành Jinja2 template source là lỗi khác output escaping?
18. Twig `|raw` có phải sanitization không?
19. Twig escaping strategy cho HTML có thích hợp cho JavaScript source/URL không?
20. Blade `{{ $value }}` và `{!! $value !!}` có contract khác nhau thế nào?
21. Thymeleaf `th:text` và `th:utext` khác nhau ở bước nào?
22. Thymeleaf HTML và TEXT template modes cần test giống hay khác nhau?
23. Handlebars `{{value}}` khác `{{{value}}}` ra sao?
24. Handlebars `SafeString` có thể trở thành bypass thế nào?
25. Mustache unescaped interpolation khác escaped interpolation ở điểm nào?
26. EJS `<%= value %>` và `<%- value %>` khác nhau thế nào?
27. React JSX text interpolation có render raw HTML element từ string không?
28. Vì sao `dangerouslySetInnerHTML` phải có reviewed rich HTML policy?
29. React `href` cần destination policy riêng dù label đã escape không?
30. Vue `v-text` khác `v-html` ở đâu?
31. Angular `[innerHTML]` có sanitization context như thế nào và giới hạn gì?
32. Vì sao Angular `bypassSecurityTrustHtml` không phải sanitizer?
33. Svelte `{@html value}` khác `{value}` như thế nào?
34. Tại sao text binding không thay policy cho dynamic CSS/URL attributes?
35. Vì sao HTML quoted attribute escaping không đủ để kiểm URL scheme?
36. Một dynamic attribute name `onclick` có nguy cơ gì dù value đã HTML-escape?
37. `textContent` có luôn là safe plain text sink trong `script`/`style` không?
38. Tại sao `JSON.stringify` chưa đủ cho JSON nhúng trong HTML `<script>`?
39. HTML tokenizer có thể nhận `</script>` trong JSON text ở giai đoạn nào?
40. HTML-safe JSON serialization cần giữ invariants nào ngoài việc không có raw `<`?
41. `CSS.escape` có thay thế kiểm CSS property values không?
42. Rich HTML sanitizer cần kiểm những nhóm element/attribute/URL nào?
43. Vì sao xóa `<script>` bằng regex không phải sanitization đáng tin?
44. Trusted Types bảo vệ những boundary nào, và không tự làm gì?
45. Tại sao Trusted Types policy trả raw source chỉ tạo một trust-all wrapper?
46. CSP có thể hỗ trợ những gì và vì sao không được tắt autoescaping khi có CSP?
47. SSR output escaped đúng có tự bảo vệ client hydration và widget updates không?
48. Một template macro trả safe HTML fragment có thể bị dùng sai ở ngữ cảnh nào?
49. Bản dịch đa ngôn ngữ hoặc i18n helper có thể ảnh hưởng escaping mode ra sao?
50. Markdown renderer chuyển untrusted source thành HTML tạo trust boundary nào?
51. Vì sao một third-party tooltip API nhận `content` cần được review implementation?
52. HTML email và plain text email dùng cùng dữ liệu có cần escape giống nhau không?
53. CSV formula protection có phải HTML escaping không?
54. Dữ liệu từ database có tự trở thành safe HTML không?
55. Đổi template `.html` thành `.txt` có thể gây regression mode thế nào?
56. Một unit test helper `escapeHtmlText` có thay browser DOM E2E test không?
57. Static analysis nhìn thấy `v-html`/`safe` có đủ để khẳng định exploit không?
58. Browser DOM test cần kiểm gì ngoài source string có `&lt;`?
59. Tại sao authorized tenant scope phải được kiểm dù rendering đã escape đúng?
60. Bằng chứng nào giúp kết luận escaping mode của ứng dụng đang vận hành phù hợp với **từng sink** và giới hạn của kết luận đó là gì?

## Kết luận

**Framework escaping mode** là lớp phòng vệ quan trọng giúp giữ **dữ liệu** ở vị trí dữ liệu khi framework/template engine sinh HTML hoặc cập nhật DOM. Tuy nhiên, mức bảo vệ không được xác định bởi **tên framework** một cách chung chung: nó phụ thuộc **template environment, file extension, output type, block scope, modifiers, helpers, component APIs và parser cuối cùng**. Django, Jinja2, Twig, Blade, Thymeleaf, Handlebars, React, Vue, Angular và Svelte đều có cách xử lý data binding và raw/trusted HTML riêng; một modifier như `safe`, `raw`, `v-html` hay `dangerouslySetInnerHTML` không tự xác minh input an toàn.

Thiết kế đúng là **lưu canonical plain text, validate theo business schema, kiểm quyền độc lập, rồi escape/render tại đúng sink**. HTML text/attribute, URL destination, CSS values, JavaScript/JSON trong HTML script, rich HTML, email, CSV, logs và SQL/LDAP/OS đều có **grammar khác nhau**. Khi cần rich HTML, dùng HTML-aware sanitizer có policy/version/owner rõ; khi chỉ cần text, dùng framework text interpolation hoặc DOM `textContent` ở ordinary elements. Đừng dùng escaping text để thay sanitizer, URL policy, parameterization hoặc tool authorization; đừng compile raw user input thành template source chỉ vì autoescaping đã bật.

Vận hành an toàn cần **inventory rendering modes**, quản lý constructors tạo trusted HTML, hạn chế bypass, review thư viện/plugins, kiểm SSR/hydration, translation, Markdown và các consumers thứ cấp. Chứng cứ phải đến từ **renderer thật, browser DOM tests, URL/JSON/script tests, negative valid-data corpus, versioned regression và kiểm quyền tài nguyên**; source snapshot hoặc một unit test encoder đơn lẻ là chưa đủ. Khi thay framework/version/template extension hay sanitizer policy, chạy lại tests theo từng context và duy trì rollback.

Một hệ thống bảo vệ tốt không chỉ “có autoescape”: nó chứng minh được **dữ liệu không tự trở thành cú pháp ngoài ý định ở bất cứ consumer nào**, vẫn hiển thị chính xác, chỉ đến người có quyền, và mọi đường raw/trusted output đều có lý do, owner, sanitizer/policy và kiểm thử rõ ràng.
