# Framework template config: cấu hình template engine và framework an toàn trước injection

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

1. Xác định **ranh giới template source và template data** trong ứng dụng web, API, email, báo cáo và hệ thống render server-side.
2. Giải thích vì sao cấu hình **template loader, autoescaping, helper/filter registry, sandbox, error handling, debug và filesystem access** ảnh hưởng trực tiếp tới nguy cơ Server-Side Template Injection (SSTI) và XSS.
3. Phân biệt **template injection** với **HTML/JavaScript injection**, **SQL injection** và **prompt injection**, cùng các nguyên tắc phòng vệ tương ứng.
4. Thiết lập và đánh giá các cấu hình an toàn trong **Jinja2/Flask, Django Templates, Twig, Handlebars, EJS, Thymeleaf**, đồng thời nhận biết các API raw output của Blade/React.
5. Kiểm tra template filename/selector có đến từ **allowlist do server định nghĩa**, thay vì raw path, URL hoặc template body của client.
6. Hiểu giới hạn của **autoescaping**, đặc biệt với HTML attribute, URL, JavaScript, CSS, HTML rich content và các loại output không phải HTML.
7. Kiểm soát **template helpers, filters, macros, includes, partials, reflection, dynamic expression evaluation** và capability mà template có thể truy cập.
8. Thiết kế sự khác biệt giữa **development** và **production** mà không làm mất các lớp bảo vệ injection khi build/release.
9. Viết **unit/integration tests** chứng minh untrusted values chỉ được xem như dữ liệu, template source/loader không bị thay và output đúng context.
10. Xây dựng checklist code review, monitoring, release gate và incident response cho template configuration ở hệ thống đa tenant.

## 1. Framework template config là gì?

**Framework template config** là tập các thiết lập và quy ước quyết định:

- Framework lấy **template source** từ đâu.
- Engine biên dịch và đánh giá **template expressions** như thế nào.
- Data được đưa vào template dưới dạng gì.
- Output được **escape hoặc render raw** ở những context nào.
- Template có quyền truy cập những **helpers, functions, object properties, filters và includes** nào.
- Có cache template/bytecode hay không, invalidation thế nào.
- Logs, exception, debug traceback và rendered output được công bố tới ai.
- Các file, network, secret, environment và database nào mà render process có thể chạm tới.

Ví dụ trang profile:

```text
Trusted source file: templates/profile.html
Application data:   displayName = "<img src=x onerror=...>"
Output destination: browser HTML
```

Một cấu hình an toàn hướng tới việc render tên người dùng **như text**, không biến value thành HTML markup hoặc mã template được thực thi.

Cùng lúc, nếu client được tự gửi **template source** để engine chạy, nguy cơ đã chuyển từ output encoding sang **SSTI / template-as-code execution**. Autoescaping không giải quyết toàn bộ quyền của template source.

## 2. Liên hệ với Injection Prevention

Điểm chung của họ lỗ hổng injection là **dữ liệu chưa tin cậy bị diễn giải như cú pháp**:

```text
Untrusted input
  -> string interpolation / render API
  -> parser / template engine
  -> template expressions, functions, includes
  -> HTML/text/email/document output
```

Tùy nơi dữ liệu chảy vào, rủi ro khác nhau:

| Vị trí input đi vào | Loại rủi ro điển hình |
| --- | --- |
| **Template source** | SSTI: biểu thức template có thể được đánh giá |
| **Template filename/path** | Dynamic template selection, traversal, lộ template ngoài quyền |
| **Expression/helper identifier** | Gọi capability không được phép |
| **HTML text/attribute output** | XSS nếu bỏ contextual encoding |
| **URL output** | `javascript:`/untrusted redirects/URL misuse nếu không có scheme policy |
| **JavaScript/CSS output** | Script/style context injection nếu chèn sai |
| **Email/CSV/Markdown output** | Context-specific content injection khi export/render |
| **Logs/errors** | Rò template source, biến môi trường, session hoặc dữ liệu tenant |

**Không có một cấu hình autoescape duy nhất giải quyết mọi sink.** Ví dụ Jinja2 autoescape cho HTML giảm rủi ro XSS trong HTML text, nhưng không chặn việc code biên dịch template string của người dùng bằng một engine có capability mạnh.

## 3. Template source là code; template values là data

Một view hợp lý:

```python
# Flask/Jinja2: template file được ứng dụng sở hữu.
return render_template(
    "profile.html",
    display_name=profile.display_name
)
```

Nội dung template cố định:

```jinja2
<h1>{{ display_name }}</h1>
```

Ở đây `display_name` đến từ dữ liệu nhưng chỉ được dùng như **value**. Ngược lại:

```python
# KHÔNG AN TOÀN nếu raw_template đến từ client.
template = request.form["template"]
return render_template_string(template, user=user)
```

`render_template_string` không có gì sai khi template literal được developer sở hữu; lỗi là **template source đến từ trust boundary không phù hợp**.

**Quy tắc review:** đánh dấu một điểm render bằng hai nhãn độc lập:

- **Ai có quyền xác định template source?**
- **Ai có quyền xác định values và capabilities trong render context?**

Nếu nguồn template do tenant admin kiểm soát, đó không phải “chỉ là data input”. Phải thiết kế **một tính năng authoring code/DSL có quyền riêng** hoặc thay bằng safe document template language với tập semantics hẹp.

## 4. Biểu diễn trust boundaries

```mermaid
flowchart TD
    A["HTTP, DB, queue, uploaded data"] --> B["Type validation + authorization"]
    B --> C["Context DTO: approved fields only"]
    D["Reviewed template files in app package"] --> E["Trusted loader / template ID registry"]
    F["Admin/tenant-supplied template source"] --> G["Reject or restricted template capability"]
    E --> H["Configured template engine"]
    C --> H
    G --> H
    H --> I{"Output context"}
    I --> J["HTML text / attribute: contextual encoding"]
    I --> K["URL / JS / CSS: specialized policy"]
    I --> L["Email / PDF / CSV: destination controls"]
    H --> M["Safe errors + restricted telemetry"]
```

Đường **tenant-supplied template source** không nên nối thẳng vào cùng engine có quyền truy cập toàn bộ application objects/secrets. Nếu business bắt buộc hỗ trợ template tùy chỉnh, hãy dùng **ngôn ngữ hạn chế**, chỉ cấp typed dữ liệu cho phép và cô lập execution.

## 5. Phân loại ba kiểu template trong sản phẩm

| Nhóm | Ví dụ | Chính sách thường phù hợp |
| --- | --- | --- |
| **Trusted application template** | `templates/orders/detail.html` trong deployment | File/asset từ build đã review; render data |
| **Admin-configured selection** | Admin chọn “invoice-default” hoặc “invoice-compact” | Enum/template ID allowlist + authorization |
| **User-authored template** | Tenant nhập markup/logic cho email hoặc report | Capability riêng; tránh general-purpose engine, hạn chế DSL và cô lập |

Việc user được phép chỉnh một email template **không đồng nghĩa** được chạy mọi function/filter của engine hoặc đọc mọi application object.

**Trong đa tenant**, một template có thể thuộc tenant A, nhưng render context không được tự động chứa dữ liệu của tenant B chỉ vì service account có thể truy cập.

## 6. Những cấu hình framework có ảnh hưởng an ninh

Checklist các nhóm thiết lập:

1. **Template directory/loader:** root, search order, filesystem, package loader, follow symlinks, remote lookup.
2. **Extension/output format:** HTML, XML, plain text, Markdown, JSON, email.
3. **Autoescape default:** có bật đúng cho output format?
4. **Raw output helpers:** `safe`, `raw`, triple braces, unescaped variants.
5. **Expression capabilities:** object access, methods, reflection, constructors, custom functions.
6. **Sandbox policy:** có hỗ trợ, allowed attributes/calls, resource limits và giới hạn bảo đảm?
7. **Include/extends/partial:** có thể chọn arbitrary template path/name không?
8. **Undefined variable behavior:** silent empty, warning hay strict failure?
9. **Error/debug:** traces, source excerpts, locals/context, developer tooling.
10. **Caching/reload:** template compilation, stale cache và tenant boundaries.
11. **Runtime privileges:** filesystem, network, environment, secrets, process identity.
12. **Telemetry:** có log raw template/data/credentials không?

**Phân biệt “cấu hình tồn tại” với “cấu hình có tác dụng”.** Một setting autoescape trên engine A không nhất thiết áp cho engine B đang được framework sử dụng ở một tuyến route khác.

## 7. Autoescaping: nó bảo vệ điều gì?

Trong HTML rendering, **autoescaping** biến những ký tự có ý nghĩa markup thành biểu diễn phù hợp khi xuất data vào HTML text/attribute context.

Ví dụ data:

```text
Value: <em>untrusted</em>
```

Trong HTML text context, output nên xuất như chữ, ví dụ:

```html
&lt;em&gt;untrusted&lt;/em&gt;
```

Thay vì biến thành element `<em>` trong DOM.

**Tuy nhiên:**

- HTML escaping không đủ để xác thực URL scheme.
- HTML escaping không có nghĩa an toàn nếu chèn data vào raw `<script>` JavaScript code hoặc CSS.
- Autoescape có thể bị bỏ qua bởi `safe`/`raw` helpers.
- Một thư viện rich-text sanitizer có policy khác HTML escaping.
- Một template engine có thể autoescape một số extension nhưng không extension khác.
- Autoescaping không ngăn SSTI khi **template source** do attacker chọn.

**Mục tiêu:** dùng **output encoding đúng parser/context** cộng với **template-source trust boundary**.

## 8. Ví dụ không an toàn: tắt autoescape để “giữ format”

Một developer thấy HTML trong dữ liệu bị hiển thị như text và sửa bằng cách bỏ escape:

```jinja2
{# KHÔNG AN TOÀN nếu bio_html chưa qua sanitizer tin cậy. #}
<div class="bio">{{ bio_html | safe }}</div>
```

Ở Jinja2, bộ lọc `safe` có nghĩa là đánh dấu nội dung là **được tin** trong HTML output, không tự kiểm tra markup đó an toàn.

Nếu business chỉ cần text, đúng hơn:

```jinja2
<div class="bio">{{ bio_text }}</div>
```

Nếu business cho phép rich-text HTML do người dùng nhập, cần **HTML sanitizer với allowlist tags/attributes/schemes** phù hợp, rồi đánh dấu phần sanitized output như HTML an toàn ở đúng context. Không dùng regex tự viết để “xóa script tag” làm sanitizer.

**Không giả định `safe` từ tên gọi là một hàm khử độc.** Nó thường là **trust marker** vô hiệu hóa escaping trong context tương ứng.

## 9. Jinja2: cấu hình Environment theo output format

Ví dụ Python/Jinja2 cho template files **do ứng dụng quản lý**:

```python
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)

HTML_TEMPLATE_ROOT = "/opt/app/templates"

html_env = Environment(
    loader=FileSystemLoader(
        HTML_TEMPLATE_ROOT,
        followlinks=False,
    ),
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True,
        default=False,
    ),
    undefined=StrictUndefined,
    auto_reload=False,  # Phù hợp khi files cố định trong immutable deployment.
)

def render_profile(data: dict) -> str:
    template = html_env.get_template("profiles/detail.html")
    return template.render(display_name=data["display_name"])
```

**Vì sao cấu hình như vậy?**

- `FileSystemLoader` giới hạn nguồn templates theo root đã cấp.
- `followlinks=False` làm loader không theo symlinks trong quá trình tìm template theo cấu hình hỗ trợ, nhưng không thay filesystem permissions/authorization.
- `select_autoescape` bật escape với các extension HTML/XML được liệt kê; `default_for_string=True` áp cho string templates nếu tình huống đó được sử dụng.
- `StrictUndefined` khiến việc tham chiếu biến không tồn tại báo lỗi thay vì lặng lẽ làm mất dữ liệu, hữu ích cho contract correctness.
- `auto_reload=False` phù hợp immutable deployment và cần có quy trình rollout/invalidation; môi trường development có thể bật reload riêng.
- File templates vẫn cần **code review và quyền ghi chặt**, vì template source là code.

**Cảnh báo:** `StrictUndefined` không là cơ chế chống SSTI. Nó chỉ đổi behavior với biến không tồn tại. `autoescape` cũng không thay việc ngăn untrusted template source.

## 10. Jinja2: tách HTML và plain-text render policies

Một email có thể có cả HTML body và plain-text body. Không nên giả định chúng dùng cùng escaping behavior:

```python
from jinja2 import Environment, FileSystemLoader

text_env = Environment(
    loader=FileSystemLoader("/opt/app/text-templates"),
    autoescape=False,
)

html_env = Environment(
    loader=FileSystemLoader("/opt/app/html-templates"),
    autoescape=True,
)
```

Ví dụ này chỉ minh họa **hai output contexts do ứng dụng sở hữu**:

- Plain-text engine không dùng HTML escaping vì nó xuất plain text, nhưng vẫn cần chống **header injection**, log injection hoặc command/Markdown parser injection nếu kết quả đi sang sink khác.
- HTML engine có autoescape, song giá trị trong JS/CSS/URL/attribute contexts vẫn cần giải pháp chuyên biệt.
- Không chọn environment dựa trên raw user parameter `type=html|text` nếu đó là một cách vượt validation/template whitelist.
- Khi gửi email multipart, từ MIME header, filename tới HTML body là **những grammar khác nhau**.

**Plain text không có nghĩa input trở thành trusted.** Nó chỉ không được diễn giải là HTML ở chặng hiện tại.

## 11. Flask: `render_template` và `render_template_string`

Trong Flask dùng Jinja2, điểm cần review:

```python
from flask import render_template, render_template_string, request

def safe_profile():
    display_name = request.args.get("name", "")
    return render_template(
        "profile.html",
        display_name=display_name,
    )

def unsafe_dynamic_template():
    # KHÔNG AN TOÀN nếu client điều khiển template source:
    source = request.args["template"]
    return render_template_string(source)
```

Vấn đề chính không phải tên API **luôn** an toàn/nguy hiểm; `render_template_string` có thể render một **literal template trusted**. Nhưng nó là một đường ngắn khiến source chưa tin cậy được compile/evaluate.

Review thêm:

- Flask extensions/custom filters có đăng ký helpers quyền rộng?
- Error handlers và debug mode có thể lộ traceback/template source/context?
- Template loader root và search order có an toàn?
- Static pages, email templates, background jobs có dùng engine khác?
- Caller có thể quyết định dynamic template filename không?
- Có chỗ nào dùng `Markup(user_data)`, `|safe` hoặc nối HTML raw?
- Cấu hình autoescape có bị override không?

**Bài học:** ưu tiên templates cố định, truyền data qua context. Đừng làm tính năng “template preview” bằng cách đưa raw client string vào trusted application Jinja environment.

## 12. Django Templates: autoescape không thay permissions

Ví dụ một view Django dùng template source trong application:

```python
from django.shortcuts import render
from django.http import HttpResponseBadRequest

def profile_view(request):
    name = request.GET.get("name", "")
    if len(name) > 120:
        return HttpResponseBadRequest("Invalid name")
    return render(request, "profiles/detail.html", {
        "display_name": name,
    })
```

Template:

```django
<h2>{{ display_name }}</h2>
```

Django Templates có cơ chế **autoescape HTML theo mặc định** trong các template contexts thông thường. Nhưng cần review:

- `{% autoescape off %}`.
- `|safe` và `mark_safe`.
- Custom template filters có trả output marked safe không?
- `format_html`/contextual output handling có được dùng đúng contract không?
- Template loaders có trỏ tới directories writable hoặc ngoài quyền?
- `DEBUG=True` có xuất internals trên deployment không?
- Người dùng có thể chọn arbitrary `template_name` hoặc include path không?

**Không giả định mọi Django deployment chỉ dùng Django Template Language.** Một project có thể cấu hình **Jinja2 backend** hoặc custom renderer, khi đó safety semantics/settings phải kiểm riêng.

## 13. Twig (PHP): tự động escaping và `raw`

Ví dụ Twig với template files do application sở hữu:

```php
<?php
use Twig\Environment;
use Twig\Loader\FilesystemLoader;

$loader = new FilesystemLoader(__DIR__ . "/templates");
$twig = new Environment($loader, [
    "autoescape" => "html",
    "debug" => false,
    "strict_variables" => true,
    "cache" => "/var/cache/app/twig",
]);

echo $twig->render("profiles/detail.html", [
    "displayName" => $profileDisplayName,
]);
?>
```

Template:

```twig
<h2>{{ displayName }}</h2>
```

Các review points:

- Autoescape strategy có đúng HTML/XML/JS use case không?
- Có dùng `|raw` để bỏ escaping trên data chưa tin cậy không?
- Custom Twig functions/filters có đọc filesystem, network, app services hoặc secrets?
- Loader/cache directories có bị untrusted principal ghi hoặc thay contents không?
- Template names có lấy trực tiếp từ request không?
- Twig sandbox nếu bật có thực sự hạn chế allowed tags/filters/functions/methods và có được update khi framework đổi version?
- Cache path và environment isolation có tách tenant/trusted template source không?

**“Autoescape=true” không đảm bảo safe template source.** Một template do client cung cấp vẫn có thể gọi functions/filter mà environment cho phép, không chỉ tạo HTML output.

## 14. Handlebars: escaped interpolation và raw output

Trong Handlebars, **double braces** là escaped interpolation trong HTML contexts thông thường:

```handlebars
<h2>{{displayName}}</h2>
```

Trong khi **triple braces** có ý nghĩa xuất unescaped markup:

```handlebars
{{{htmlBody}}}
```

Review:

1. Templates có được compile từ trusted source hay có chỗ compile raw input?
2. Có dùng triple braces để render user data không?
3. Custom helpers có trả `Handlebars.SafeString` từ untrusted input không?
4. Custom helpers có gọi filesystem/network/process hoặc render thêm templates không?
5. Partial names/registered partials có được client điều khiển không?
6. Prototype/object property access có bị ảnh hưởng bởi version/config hoặc data object không?
7. Có sử dụng helper/templating library khác với Handlebars runtime vốn có không?
8. Có giới hạn template/data length, depth và result size không?

**Không đánh đồng escaped HTML interpolation với sandbox an toàn cho arbitrary user-authored templates.** Expression language, helpers và data objects vẫn phải được kiểm theo quyền.

## 15. EJS (Node.js): templates có khả năng thực thi biểu thức/code

EJS (Embedded JavaScript Templates) cho phép nhúng JavaScript vào template source. Ví dụ application-owned EJS template:

```ejs
<h2><%= displayName %></h2>
```

Theo EJS convention thông thường:

- `<%= value %>` xuất giá trị theo escape function (thường HTML escaping).
- `<%- value %>` xuất không escape.
- `<% ... %>` chạy các đoạn JavaScript trong template.

Ví dụ unsafe nếu data đến từ người dùng:

```ejs
<!-- KHÔNG AN TOÀN với raw user-controlled markup. -->
<div><%- biographyHtml %></div>
```

Và nguy hiểm hơn về **source trust**:

```javascript
import ejs from "ejs";

// KHÔNG AN TOÀN nếu rawTemplate đến từ client/tenant.
const output = ejs.render(rawTemplate, context);
```

**EJS template source là code có capability JavaScript**, không phải một safe mini-language cho untrusted authors. Dù dùng escaped output, việc biên dịch template source không tin cậy trong process ứng dụng có thể tạo hậu quả ngoài XSS.

Review: `ejs.render`, `ejs.compile`, `renderFile`, custom escape functions, includes, template path controls, context objects, caching và error logs. Nếu sản phẩm cần editable email templates, **đừng cấp EJS render engine có quyền đầy đủ cho tenant text**; thiết kế limited DSL/markup/merge fields thay thế.

## 16. Laravel Blade: escaped versus raw HTML

Trong Blade, interpolation thường dùng:

```blade
<h2>{{ $displayName }}</h2>
```

Còn dạng unescaped:

```blade
{{-- KHÔNG AN TOÀN nếu $bioHtml chưa là trusted sanitized HTML. --}}
<div>{!! $bioHtml !!}</div>
```

Các điểm review:

- Dùng `{{ ... }}` cho text thay vì raw HTML.
- Chỗ nào có `{!! ... !!}`, direct echo hoặc HTML string concatenation?
- Custom components/directives có đánh dấu output raw?
- View names/paths có được client tự chọn?
- Có tính năng compile/render Blade source từ database hoặc request?
- Blade template source có thể chứa expression/PHP logic; người dùng không nên được sửa nó như “dữ liệu”.
- Template caches/compiled views nằm ở thư mục nào, ai có quyền ghi?
- Production debug/errors có thể lộ view internals không?

**HTML escaping bảo vệ HTML output** nhưng không tự cho phép mọi script/URL/CSS context. Một value được escaped rồi đưa vào JavaScript source vẫn cần kiểm tra riêng context và serialization.

## 17. React/Next.js và SSR: template không chỉ là file HTML

Trong React, child text được render bằng JSX thường được escaped:

```jsx
export function Profile({ displayName }) {
  return <h2>{displayName}</h2>;
}
```

Bề mặt nguy hiểm thường liên quan:

```jsx
// KHÔNG AN TOÀN với raw user HTML.
export function Bio({ html }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: html }} />
  );
}
```

Review:

- `dangerouslySetInnerHTML` và raw DOM APIs.
- Server-side rendering và hydration: có serialize data vào inline scripts không?
- Link URL values có scheme/origin policy, không chỉ escaping.
- Custom Markdown/rich text renderers dùng raw HTML mode.
- Third-party components có gọi `innerHTML` hoặc dynamic template compilation.
- Có chuyển string thành JS code, JSX source hoặc evaluation bằng bundler/runtime không?
- Server Components/SSR routes có đưa secrets/server-only values vào props/client bundles không?
- Dynamic route/template selection có authorization trước data fetch/render không?

**React escaping trong text nodes không phải sanitizer** và không giải quyết SSTI ở các server-side engines khác. Cũng không có nghĩa user-supplied JavaScript/JSX source có thể được compile như data.

## 18. Thymeleaf/Spring: `th:text` và `th:utext`

Trong Thymeleaf, cách render text an toàn hơn:

```html
<h2 th:text="${displayName}">Placeholder</h2>
```

Dạng unescaped có rủi ro nếu giá trị chưa được làm sạch:

```html
<!-- KHÔNG AN TOÀN cho raw markup không đáng tin -->
<div th:utext="${biographyHtml}"></div>
```

**Cần hiểu hai lớp**:

1. **Trusted template source** có các biểu thức của Thymeleaf/Spring.
2. **Untrusted values** được cung cấp qua model/context.

Một code path cho user tự điều khiển template name, expression source hoặc resolver path có thể gây template injection/traversal, không chỉ XSS.

Review:

- Template resolver prefixes/suffixes, allowed resource locations.
- Text vs unescaped output processors.
- Spring Expression Language (SpEL) và những dynamic expressions do user input ảnh hưởng.
- Custom dialects, expression objects và helpers có quyền rộng.
- Template cache, template mode (HTML/TEXT/JAVASCRIPT/CSS), error rendering.
- Template engine/Thymeleaf/Spring versions và các cấu hình expression restrictions thực tế.

**Không dùng value escaping để bảo vệ expression source.** Nếu user được thay đổi chính expression, phải chuyển sang typed DSL/allowlist và authorization.

## 19. FreeMarker và các template engines có object access mạnh

FreeMarker thường được dùng trong Java web apps, email và report generation. Template có expressions, directives và khả năng truy cập dữ liệu qua object wrapper.

Trong một output format HTML được cấu hình phù hợp, có thể bật autoescaping:

```ftl
<#ftl output_format="HTML" auto_esc=true>
<h2>${displayName}</h2>
```

Bài học chính cho review:

- Đảm bảo output format thực tế đúng HTML khi dùng HTML escaping.
- Không để user-provided template source chạy trong environment tin cậy.
- Hạn chế object wrapper, exposed methods, custom directives và utility objects.
- Chỉ cung cấp DTO với approved fields, không toàn bộ services/HTTP requests/ORM entities.
- Không cho dynamic include/import vượt loader policy.
- Cẩn thận với các cơ chế object construction/method exposure và config có thể đổi behavior theo version.
- Tách xử lý plain text/HTML/XML/JSON tương ứng output format.
- Không tắt template error handling trong production để lặng lẽ xuất nội dung sai, nhưng cũng không lộ stack/context ra public.

**Không có một tên setting chung áp dụng cho mọi FreeMarker version.** Cần xác nhận object wrapper, configuration version và output format trên runtime cụ thể trước khi kết luận sandbox an toàn.

## 20. Bảng so sánh các điểm cấu hình quan trọng

| Engine/framework | Mặc định hoặc đường an toàn cần kiểm | Điểm cần audit |
| --- | --- | --- |
| **Jinja2/Flask** | Template file tin cậy; autoescape theo extension/output | `from_string`/`render_template_string` trên raw input, `safe`, loaders |
| **Django Templates** | Autoescape HTML mặc định trong trường hợp thông thường | `mark_safe`, `autoescape off`, custom filters, loaders |
| **Twig** | HTML autoescape strategy được cấu hình rõ | `raw`, custom functions/filters, sandbox policy |
| **Handlebars** | `{{value}}` escaped output | Triple braces, `SafeString`, helpers/partials, raw compile |
| **EJS** | `<%= value %>` escaped output | `<%- ... %>`, template-as-JavaScript, includes, `ejs.render` source |
| **Blade** | `{{ value }}` escaped | `{!! value !!}`, source compiler, custom directives |
| **Thymeleaf** | `th:text` cho text output | `th:utext`, expression evaluation, resolvers |
| **FreeMarker** | Output format autoescape + DTO | Object wrapper, exposed methods, dynamic templates |
| **React SSR** | JSX child text escaping | `dangerouslySetInnerHTML`, SSR inline script, URL props |

**Các dòng là định hướng review, không phải lời đảm bảo từ vendor.** Bản framework, adapter, plugin và application-specific helpers có thể thay đổi thực tế. Khi audit, hãy kiểm behavior bằng test trong project.

## 21. Template selector từ request: dùng ID registry, không raw filename

Một use case hợp lệ là cho client chọn kiểu invoice:

```json
{
  "invoiceTemplate": "compact"
}
```

Không nên:

```python
# KHÔNG AN TOÀN: đường dẫn/template name do client quyết định.
template = env.get_template(request.json["template"])
return template.render(invoice=data)
```

Thay vào đó:

```python
TEMPLATE_IDS = {
    "standard": "invoices/standard.html",
    "compact": "invoices/compact.html",
}

def select_invoice_template(template_id: str):
    if not isinstance(template_id, str):
        raise ValueError("Invalid template ID")
    filename = TEMPLATE_IDS.get(template_id)
    if filename is None:
        raise ValueError("Unknown template ID")
    return html_env.get_template(filename)
```

Cần kiểm thêm:

- User có quyền dùng template ID đã chọn?
- Template có thuộc **tenant**, product tier hoặc transaction type được phép?
- Mỗi file path là **hằng số do server kiểm soát**.
- Không fallback sang raw template name khi không khớp map.
- Không ghép client path segments dù đã normalize.
- Nếu template selection được lưu trong DB/queue, worker vẫn kiểm policy trước render.

**Allowlist ID làm giảm quyền điều khiển source**, nhưng template files vẫn phải được quản lý như trusted code assets.

## 22. Template loader và đường dẫn: tránh traversal/include ngoài ý muốn

Loader thường lấy template từ directory, package, classpath hoặc database. Rủi ro khi cho input ảnh hưởng:

- Root directory hoặc absolute filename.
- `../` traversal hoặc path separator.
- Symlink tới file khác.
- Remote include hoặc network lookup.
- Dynamic partial name/`extends`/`include` target.
- Tenant-specific loader có fallback vào global template root.
- Search order khiến một file upload **shadow** template ứng dụng.
- URL/path normalized khác nhau theo Windows, POSIX hoặc Unicode.

Chính sách vận hành:

1. Root template directory là path server-owned.
2. Filesystem permissions cho phép runtime **đọc**, không cho user upload vào cùng root.
3. Template IDs map tới approved files, không parse raw client path.
4. Không dùng directory có thể được tenant ghi như source cho general-purpose engine.
5. Kiểm symlink behavior và path race tùy loader/runtime.
6. Network loaders nếu có thì yêu cầu destination allowlist, auth và resource limits.
7. Cache key phải gồm template identity và tenant/version context khi phù hợp.
8. Không công khai danh sách filenames, root directories hoặc stack traces trong lỗi.

**`path.resolve` hoặc `normalize` không tự là authorization**. Một path nằm dưới root string cũng có thể khác về actual filesystem object nếu symlinks/hardlinks/races hiện diện.

## 23. Template include/extends và partials có thể nới rộng quyền

Ví dụ template tin cậy:

```jinja2
{% extends "layout.html" %}
{% include "components/header.html" %}
```

Nếu include target được lấy từ user và engine cho phép, rủi ro có thể là:

- Render một template khác mà user không được chọn.
- Lộ source/data qua debug output hoặc include side effects.
- Đụng tới template context có nhiều fields hơn dự kiến.
- Truy cập tenant template khác qua loader.
- Dùng một internal helper không intended for public render.

Hướng đúng:

- Chọn layout/partial bằng **enum registry** do server định nghĩa.
- Không cho raw paths/URLs.
- Tách template loader scopes cho các nhóm quyền.
- Test negative tenant access.
- Bảo đảm data của included template được filter/DTO-minimize.
- Rà custom include functions có thể đọc arbitrary resources.

**Include path không phải biến dữ liệu bình thường.** Nó là một phần của **code/resource selection policy**.

## 24. Rendering context: đừng truyền toàn bộ application objects

Một anti-pattern:

```python
# KHÔNG NÊN cấp rộng khi template không cần:
return render_template("mail.html",
    request=request,
    config=app.config,
    db=db,
    service=admin_service,
    user=user_orm_object,
)
```

Nếu template source bị điều khiển hoặc có helper quá mạnh, những object này có thể lộ method/secret/capability. Dù template source trusted, cách cấp context rộng gây khó code review và tăng nguy cơ lộ thông tin trong errors.

Tốt hơn:

```python
mail_context = {
    "recipient_name": recipient.public_name,
    "action_title": approved_title,
    "action_url": safe_action_url,
    "expires_at_label": formatted_expiry,
}

template = html_env.get_template("mail/action.html")
html_body = template.render(**mail_context)
```

**Chỉ cung cấp field cần thiết**; không truyền request/session/config/secret store/database handle nếu template không cần.

Trong hệ thống đa tenant, DTO construction phải tự kiểm **field-level authorization** và source ownership. Một template được escape đúng vẫn có thể tiết lộ dữ liệu nếu DTO đưa sai tenant vào.

## 25. Helper/filter registry là bề mặt thực thi

Template helpers có thể đơn giản như format currency, nhưng cũng có thể đọc file, thực hiện HTTP requests hoặc truy cập dịch vụ ứng dụng.

Một registry hẹp:

```python
def format_amount_cents(value: int) -> str:
    if not isinstance(value, int):
        raise TypeError("Expected cents as integer")
    return f"{value / 100:.2f}"

html_env.filters["format_amount"] = format_amount_cents
```

Nhưng cần tránh các helpers có capability quá rộng, chẳng hạn:

```text
dangerous helper examples:
  run_shell(command)
  read_file(path)
  fetch_url(url)
  query_database(sql)
  get_secret(name)
  render_arbitrary_template(source)
  evaluate_expression(code)
```

Một developer có thể vô tình **expose helper** trong global context; nếu template source không trusted, việc gọi helper có thể là một execution/sensitive data boundary.

Checklist:

- Đăng ký helpers tối thiểu theo template family.
- Helpers không nhận arbitrary executable, SQL/LDAP filters, URL hoặc path khi không cần.
- Không tự động expose mọi method trên service objects.
- Validate arguments, authorize action/object, có resource limits.
- Không cho client thay helper name/operator bằng raw strings.
- Đánh giá helpers là **capabilities**, không chỉ tiện ích format.
- Test những helpers được gọi gián tiếp từ include/partial.

## 26. Custom filters trả “safe HTML” phải có policy riêng

Một filter có thể đánh dấu output là trusted HTML:

```python
# Cẩn trọng: đánh dấu raw value là safe KHÔNG sanitization.
from markupsafe import Markup

def unsafe_mark_html(value: str):
    return Markup(value)
```

Nếu muốn hỗ trợ rich text, thiết kế đúng là:

1. Chọn một **HTML sanitizer** được duy trì có allowlist tags/attributes.
2. Kiểm URL schemes, `src`/`href`, event handlers, embedded content và CSS.
3. Xác định canonicalization/encoding trước sanitizer.
4. Tránh double-decode hoặc downstream transforms làm phá tính an toàn.
5. Chỉ sau sanitizer đạt policy mới tạo trusted HTML value/marker.
6. Khi output đến context khác HTML body, phải encode/validate lại đúng context.
7. Có tests trên input chứa markup/control characters và DOM semantics.
8. Sanitizer library/policy version có owner và regression tests.

**Không dùng regex tự viết để “xóa HTML nguy hiểm”**. HTML parser, DOM, URL và CSS grammar có nhiều trường hợp biên mà blacklist dễ bỏ sót.

## 27. HTML text khác HTML attribute và URL

Một template có thể chèn data ở nhiều vị trí:

```html
<div class="profile">{{ displayName }}</div>
<a href="{{ profileUrl }}">View profile</a>
<div data-label="{{ label }}">...</div>
```

Ngay cả nếu engine autoescape HTML, reviewer phải kiểm thêm:

- Attribute có luôn được **quote** không?
- `href`/`src` có scheme allowlist (`https:` hoặc scheme được product cho phép) và origin policy nếu cần?
- `data-*` được browser/JavaScript code đọc rồi chuyển thành HTML/URL/JS sink khác không?
- Giá trị có quá dài hoặc chứa control characters không?
- URL có thể trỏ internal endpoint hoặc upload content không đáng tin không?
- Target blank links có policy `rel` phù hợp không?
- Có custom attribute builder tự nối strings ngoài template engine không?

**HTML escaping ngăn một số cách phá cấu trúc HTML**, nhưng không cấm một URL có scheme nguy hiểm hoặc một business redirect sai quyền. URL validation và destination policy là một bước riêng.

## 28. JavaScript và JSON trong HTML: không ghép raw data vào script source

Ví dụ anti-pattern:

```html
<script>
  // KHÔNG AN TOÀN nếu userName được đưa raw vào JS literal.
  const userName = "{{ userName }}";
</script>
```

Không nên tin rằng HTML escaping tự tạo JavaScript string literal an toàn. Các parser HTML và JavaScript có context/escaping rules khác nhau.

Hướng đi tốt hơn:

- Truyền values qua JSON serializer an toàn cho **HTML script embedding** do framework cung cấp.
- Hoặc render text/data attributes đã escape đúng context rồi đọc bằng DOM API.
- Không dùng raw string concatenation để tạo JavaScript source.
- Dùng `textContent` và safe DOM APIs ở browser, không `innerHTML` với user data.
- Nếu nhúng JSON vào `<script>`, phải xử lý HTML end-tag sequences và serialization policy phù hợp, không chỉ gọi `JSON.stringify` rồi chèn raw tùy ý.
- Không sử dụng `eval`, `new Function` hoặc dynamic script compilation từ template output.
- CSP hỗ trợ defense in depth, nhưng không thay contextual encoding.

**Mỗi framework có helper serialization riêng**; xác minh behavior trong deployment thực, không copy một filter HTML escape sang script context rồi coi là an toàn.

## 29. CSS/style context và URL schemes

Template đôi khi tạo CSS:

```html
<div style="color: {{ userColor }}">...</div>
```

Dù HTML-escape `userColor`, vẫn cần business policy cho CSS property value. Nếu không cần cho user chỉnh CSS, dùng **enum-to-class**:

```python
COLOR_CLASS = {
    "blue": "theme-blue",
    "green": "theme-green",
    "gray": "theme-gray",
}

def choose_color_class(color: str) -> str:
    return COLOR_CLASS.get(color, "theme-gray")
```

Trong template:

```html
<div class="{{ colorClass }}">...</div>
```

Các lưu ý:

- Class name phải là server-owned allowed token.
- Không cho user truyền arbitrary CSS source.
- CSS URL values có thể dẫn tới network requests và content exposure; cần URL/style policy.
- CSS sanitizer khác HTML sanitizer; không dùng `Markup` để hợp thức hóa CSS.
- CSP `style-src` giúp giảm một số rủi ro nhưng không giải quyết semantic injection hoàn toàn.

**Output encoding theo context** quyết định tính an toàn; “đã autoescape HTML” không đủ nếu data trở thành style source.

## 30. Template sandbox: một cơ chế hạn chế, không phải bảo đảm tuyệt đối

Một số engines có sandbox mode, ví dụ Jinja2 sandboxed environment hoặc Twig sandbox policy. Sandbox có thể giảm những gì template source được phép làm:

- Allowed tags, filters, functions.
- Attribute/property access restrictions.
- Invocation restrictions.
- Template loader boundaries.
- Object visibility.
- Resource/time/size limits nếu có cách thực thi tương ứng.

Nhưng:

1. Sandbox thường là **cơ chế theo semantics của engine** và có thể có bypass bugs từng phiên bản.
2. Sandbox **không tự tạo OS process isolation**, CPU/timeouts, memory caps hoặc network egress.
3. Custom helpers hoặc object wrappers có thể tự mở capability vượt mong đợi.
4. Một user-authored template có thể tạo output cực lớn hoặc render rất chậm dù không đọc được secrets.
5. Không silently fallback từ sandbox sang full-feature engine khi gặp syntax không hỗ trợ.
6. Phải pin/version update dependency và regression test policy.

**Nếu business không cần nhận user-authored template source, lựa chọn an toàn nhất là không biên dịch nó.** Nếu cần, dùng restricted DSL/render service tách quyền, không coi sandbox là ranh giới duy nhất.

## 31. Jinja2 sandbox: cấu hình giới hạn capability có kiểm thử

Một ví dụ minh họa về sandbox trong Jinja2 cho tập template **đã được quản lý**, không cấp arbitrary Python/application objects:

```python
from jinja2 import DictLoader, StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

approved_templates = {
    "notice.html": "<p>{{ message }}</p>",
    "title.html": "<h1>{{ title }}</h1>",
}

sandbox_env = SandboxedEnvironment(
    loader=DictLoader(approved_templates),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_approved_notice(template_id: str, data: dict) -> str:
    if template_id not in approved_templates:
        raise ValueError("Unsupported template ID")
    return sandbox_env.get_template(template_id).render(
        message=str(data.get("message", "")),
        title=str(data.get("title", "")),
    )
```

Chú ý:

- `DictLoader` chỉ chứa source do application cung cấp, nên **sự an toàn chủ yếu đến từ source allowlist**, không phải giả định sandbox là tuyệt đối.
- Tham số context chỉ là text giản đơn, không phải application service objects.
- Sandbox không cấp deadline/CPU quota hoặc ngăn process khác đọc tài nguyên.
- `sandbox_env.is_safe_attribute` và callable policy tùy ứng dụng, nhưng override không đúng có thể mở lại những attributes/functions nguy hiểm.
- Template resource costs (loops, output size) cần kiểm nếu cho phép templates phức tạp.
- Nếu tenant được sửa source, đây là **một thiết kế khác với trust model này** và cần kiểm isolation/capability riêng.

**Không dùng sandbox như cách hợp thức hóa việc truyền `db`, `request`, `config` hoặc secret store vào template data.**

## 32. Dev/prod: không để cấu hình debug trở thành lỗ hổng

Các môi trường thường khác nhau:

| Thiết lập | Development | Production |
| --- | --- | --- |
| Template auto-reload | Có thể bật để thay đổi nhanh | Cân nhắc tắt khi artifact immutable |
| Debug traceback | Hiện trong development có quyền | Không xuất chi tiết ra client |
| Template caching | Có thể thấp/tắt | Bật theo versioning & invalidation |
| Error display | Chi tiết cho developer được phép | Public code, correlation ID |
| Template source | Local files đã kiểm soát | Trusted build/package artifact |
| Secrets trong context | Vẫn nên tối thiểu | Bắt buộc tối thiểu |
| Sandbox/escaping | **Không được nới lỏng tùy tiện** | Enforce và test |
| Telemetry | Synthetic fixtures | Structured, redacted, scoped |

**Bật autoescape chỉ ở production là sai hướng.** Cấu hình an ninh phải được test cả khi developer chạy local/CI. Nếu dev/CI tắt escaping, bộ kiểm thử có thể cho sai kết quả hoặc developer vô tình quen dùng raw output.

Các biến như `DEBUG`, `ENV`, template loader directories hoặc secret/feature flags là **configuration input**. Nên dùng explicit typed settings, production assertions và fail-fast khi deploy ở trạng thái nguy hiểm.

## 33. Compile cache, template cache và source invalidation

Caching có hai chiều ảnh hưởng:

**Lợi ích vận hành:**

- Giảm compile cost của trusted templates.
- Ổn định latency của render path.
- Hạn chế việc build lại AST cho mỗi request.
- Dễ cố định template versions theo release.

**Rủi ro nếu cấu hình sai:**

- Cache keys không tách template ID/tenant/version.
- Source template từ tenant A được dùng lại khi render tenant B.
- Template đã bị thu hồi quyền vẫn tồn tại trong cache.
- Một deployment thay source nhưng runtime giữ bytecode cũ.
- Cache directory writable bởi untrusted principals.
- Dynamic user source tạo vô hạn cache keys, làm đầy RAM/disk.
- Admin preview và production renderer dùng chung cache namespace dù trust policy khác.

Kiểm soát:

1. Cache theo **trusted template identity**, version, tenant/scope và engine configuration khi cần.
2. Không dùng raw user-provided template text làm cache key vô hạn.
3. Chỉ trusted deployment có quyền thay cache files/source packages.
4. Có invalidation khi permissions, template policy hoặc versions đổi.
5. Không chia sẻ cache giữa sandboxed và privileged environments thiếu phân tách.
6. Đặt size/retention/resource budgets và quan sát cache misses.
7. Test xóa/thu hồi template không còn có thể render qua stale cache.

**Caching không biến code source không tin cậy thành trusted.** Nếu cached template từng được compile với quyền sai, mỗi hit có thể lặp lại vấn đề.

## 34. Production startup assertions và fail-closed configuration

Một service render HTML có thể kiểm cấu hình ngay khi startup:

```python
def verify_html_environment(env):
    # Pseudocode-level policy assertions; kiểm đúng API/version
    # của engine thực tế ở application.
    if env.autoescape is False:
        raise RuntimeError("HTML autoescaping must not be disabled")

    if not env.loader:
        raise RuntimeError("Trusted template loader is required")
```

Tuy nhiên, trong Jinja2, `env.autoescape` có thể là **callable** từ `select_autoescape`, nên check `env.autoescape is False` **không chứng minh** rằng các file HTML được escape đúng.

Cần bổ sung **behavior test**:

```python
from jinja2 import DictLoader, Environment, select_autoescape

def assert_html_escaping_behavior():
    env = Environment(
        loader=DictLoader({
            "probe.html": "<p>{{ value }}</p>",
        }),
        autoescape=select_autoescape(
            enabled_extensions=("html",),
        ),
    )
    rendered = env.get_template("probe.html").render(
        value="<em>untrusted</em>",
    )
    assert "<em>untrusted</em>" not in rendered
    assert "&lt;em&gt;untrusted&lt;/em&gt;" in rendered
```

Với production, phải test **environment mà app thực sự sử dụng**, không tạo một environment thử độc lập rồi kết luận application config đã đúng. Có thể dùng dependency injection hoặc application fixture để lấy engine instance thực.

**Fail-closed** nghĩa là config không hợp security contract phải khiến startup/deploy bị từ chối hoặc tính năng bị disable, không silently chuyển sang unescaped renderer.

## 35. Error handling: không lộ template source/context trong exception

Template render có thể fail vì:

- File/template không tồn tại.
- Undefined variable.
- Include/extends target sai.
- Syntax error trong trusted template.
- Custom helper ném exception.
- Cache/loader permission errors.
- Render timeout hoặc output quá lớn.
- Data encoding/serialization lỗi.

Một anti-pattern:

```python
try:
    html = template.render(**context)
except Exception as error:
    # KHÔNG AN TOÀN: có thể chứa source/context/internal path.
    return {"error": str(error), "template": source}
```

Hướng phù hợp:

```python
try:
    html = template.render(**context)
except Exception:
    # Public API không nhận raw traceback/source/locals.
    raise PublicRenderError("TEMPLATE_RENDER_FAILED") from None
```

`PublicRenderError` là application-defined exception trong ví dụ.

Cần kiểm thêm:

- Global exception middleware có log `error.__dict__`/`stack`/`locals` không?
- APM tự capture full request body/template context không?
- Dev exception pages có vô tình bật ở production không?
- Error messages có lộ đường dẫn loader, template filenames nội bộ, secrets?
- Job status/preview API có truyền raw engine diagnostics đến user khác không?
- Log retention/access có phù hợp dữ liệu tenant không?

**Không thể giữ confidentiality chỉ bằng cách sửa HTTP response**, nếu hệ thống logs/APM/artifacts đã lưu raw context.

## 36. Resource limits cho template rendering

Ngay cả khi không có SSTI hoặc XSS, một template hợp lệ vẫn có thể tạo **resource exhaustion**:

- Nested loops trên collections rất lớn.
- Đệ quy qua macros/partials/included templates.
- Filter/helper gọi external API hoặc database nhiều lần.
- Render repeated items, output HTML/email hàng chục MB.
- Compile quá nhiều dynamic templates trong một request.
- Cache key explosion.
- Regex/backtracking trong template filters.
- Số lượng jobs render tăng đột biến.

Biện pháp:

1. Validate input size và collection length trước render.
2. Context DTO có giới hạn records, depth và fields.
3. Pagination/batch limits.
4. Không cho template tùy chọn arbitrary loops/helpers nếu không cần.
5. Worker thread/subprocess cô lập khi cần render không đáng tin, có CPU/RAM/time limits thực.
6. Max output bytes và stream backpressure.
7. Per-tenant request/job concurrency quotas.
8. Deadline và cancellation từ API tới background worker.
9. Cache/pipeline budgets và metrics latency/output size.
10. Test các trường hợp lớn nhất được phép, không chạy payload làm treo production.

**Timeout HTTP không chắc dừng synchronous template render**, tương tự regex hoặc JavaScript code block trong cùng process. Với arbitrary template source có quyền mạnh, cần **ngăn source trước** và cô lập execution; không chỉ tăng timeout.

## 37. Template compilation và code-generation sinks

Một số engines compile source thành bytecode/JavaScript/PHP/Java-like execution artifacts. Các hành vi cần review:

- `compile(templateSource)` trên raw input.
- Template from database được xem như source.
- Dynamic expression parser hoặc runtime evaluation.
- Plugin cho phép thêm function/filter/directive theo config.
- Macro/include import paths từ input.
- Compile cache writable bởi user.
- Build tool kết hợp template source từ uploads.
- Template preview endpoint chạy bằng process có secrets.

Ví dụ dataflow xấu:

```text
Client POST /preview { template: "..."}
  -> server templateEngine.compile(request.template)
  -> app service objects exposed to template
  -> template eval / helper invocation
  -> output or side effects
```

**Nếu user được chọn source, xem đó là tính năng thực thi ngôn ngữ**, không gọi nó là “HTML preview” rồi áp một HTML escape filter. Một số engines chỉ có subset nhỏ, nhưng vẫn phải kiểm capability theo implementation cụ thể.

## 38. User-authored email/report templates: lựa chọn thiết kế an toàn hơn

Một sản phẩm muốn tenant thay subject/body email. Thay vì cấp general Jinja2/EJS/Blade source, có thể định nghĩa **placeholder DSL**:

```text
Hello {{recipient_name}},
Your invoice {{invoice_number}} is ready.

Allowed fields:
  recipient_name
  invoice_number
  expiry_date
```

Cơ chế render nên:

1. Dùng parser riêng cho **placeholder identifiers**.
2. Chỉ cho tên fields từ allowlist.
3. Không cho arbitrary expressions, loops, filters hoặc object methods.
4. Render placeholders bằng text escaping phù hợp destination.
5. Có length/depth/output size caps.
6. Kiểm tenant authorization trước lấy dữ liệu.
7. Không cho recipient/subject/header text mở rộng ngoài policy.
8. HTML email body dùng HTML encoder/sanitizer theo channel.
9. Plain-text email xử lý line breaks và header injection riêng.
10. Lưu version, ownership, approval/review và audit cho template changes.

**Một DSL được giới hạn đúng sẽ dễ audit hơn một sandbox trên general-purpose template engine**. Nhưng DSL cũng cần test parser, output contexts và resource budgets; không có nghĩa mọi custom DSL tự an toàn.

## 39. Email HTML, subject và headers là ba grammar khác nhau

Một notification có thể bao gồm:

- Email subject và RFC-style header values.
- HTML body.
- Plain-text body.
- Attachments/filenames.
- Tracked URLs và unsubscribe links.
- Template variables từ customer/tenant data.

Đừng dùng cùng một `safeHtml` flag cho tất cả.

Ví dụ chính sách:

| Sink | Phòng vệ |
| --- | --- |
| Subject | Email header API, validate CR/LF/control chars, limits |
| Recipient addresses | Address parser/allowlist/authorization |
| HTML body text | Autoescape HTML + safe template source |
| Rich HTML body | Sanitizer có policy, trusted HTML value đúng context |
| Plain text body | Typed text output; kiểm downstream mail parser |
| Links | URL builder, scheme/origin/redirect policy |
| Attachment name | Filename sanitization/encoding theo mail library |
| Logs | Không ghi full body/PII/secret tokens |

**Injection prevention liên quan parser kế tiếp**, không chỉ renderer. Một HTML body đã escaped đúng không bảo vệ subject/header field bị chèn CRLF.

## 40. Tài liệu PDF, Markdown, CSV và JSON render outputs

Framework template operations không phải lúc nào cũng xuất HTML.

**PDF/report generators:** một HTML-to-PDF renderer có thể xử lý remote URLs, CSS, files và scripts tùy công cụ. Cần sandbox/network/file policy, URL allowlist, resource limits và output artifact authorization.

**Markdown:** nếu pipeline cho phép raw HTML hoặc link schemes nguy hiểm, cần Markdown parser/sanitizer policy. Một template xuất Markdown text không đồng nghĩa đã bảo vệ HTML khi sau đó Markdown được chuyển thành HTML.

**CSV/spreadsheets:** output escaping kiểu CSV không ngăn **formula injection** trong spreadsheet cells; cần spreadsheet-specific cell policy. Cũng không được dùng HTML escape một cách máy móc cho CSV.

**JSON:** dùng JSON serializer và typed schema; không xây JSON bằng string concatenation trong template. JSON embedding vào HTML `<script>` lại là context riêng.

**XML:** XML escaping/serialization khác HTML; nếu XML parser tiếp theo có external entities, cần kiểm XXE riêng.

**SQL/OS command:** không dùng template engine để tạo query/command chứa raw input; sử dụng parameterized SQL hoặc safe argv APIs.

## 41. Data minimization và authorization trong render context

Trong các ứng dụng nhiều tenant, chỉ bật autoescaping vẫn có thể leak data. Ví dụ:

```text
Template: invoices/detail.html
Caller: tenant A
Context:
  customer_name = tenant B customer name
  total = tenant B amount
```

Renderer có escape hoàn hảo nhưng vẫn **tiết lộ dữ liệu sai quyền**.

Cần kiểm:

- Data source query có tenant/owner/action filters?
- Template context builder có trường không cần thiết/nhạy cảm?
- Object/field-level authorization trước render?
- Chỉ render approved invoice/report/job ID?
- Cache, CDN và template result có cache key theo tenant/user?
- Một helper gọi database có bypass application authorization không?
- Template preview có dữ liệu test/synthetic hay production real data?
- Event/log/error context có lộ tenant information?

**SSTI, XSS và BOLA/IDOR là những vấn đề khác nhau**. Một hệ thống an toàn cần cả source protection, contextual output handling và object authorization.

## 42. Multi-tenant template namespace và ownership

Nếu mỗi tenant có theme, layout hoặc email template variant:

```text
Tenant A:
  templateId = invoice-compact
  version = 12

Tenant B:
  templateId = invoice-standard
  version = 7
```

Template selector phải kiểm:

1. Caller được quản lý/xem template nào?
2. Template source do app sở hữu hay tenant tự chỉnh?
3. Template ID/version có thuộc tenant đã authorize?
4. Resource loader/cache có lấy đúng namespace?
5. Included partials có thể vượt tenant namespace không?
6. Render context có data/secret của tenant khác không?
7. Template permission revocation có invalidate cache/job không?
8. Jobs đang chờ có revalidate template version/ownership?
9. Preview và production render có quyền khác nhau không?
10. Output email/report/artifact có được lưu đúng tenant storage?

**Không coi một template ID khó đoán là permission check.** Tenant isolation phải được enforce ở database, loader, cache, job và artifact layer.

## 43. Template configuration từ database, queue hoặc feature flags

Một setting như `template_source` có thể được nhập ở admin UI, lưu vào database rồi chuyển tới render worker. Đó là **second-order template injection candidate**:

```text
Tenant admin / API / webhook
  -> save template source or selector
  -> database / feature flag / queue
  -> scheduled worker reads stored value
  -> render engine compiles template
  -> email/PDF/API output or side effects
```

**Lưu ở DB không khiến input thành trusted.** Cần giữ provenance:

- Field là **approved template ID** hay raw template source?
- Ai được tạo, sửa, publish, revoke?
- Render worker có reauthorize ở thời điểm thực thi?
- Một config migration có đổi trusted ID thành raw source không?
- Template source cũ có thể còn trong cache hoặc job queue?
- User có quyền xem kết quả/render data được truyền vào template không?
- Có versioning, approval flow, rollback và audit cho templates đã publish?
- Có giới hạn số bản, kích thước source, output, rendering time?

Đừng để một flag như `enableCustomTemplates=true` tự bỏ qua policy loader/sandbox/helper restrictions. Flags có thể thay thế **quyền thực thi**, nên cần deployment gating và test.

## 44. Unit test Jinja2: dữ liệu giống template expression không được đánh giá

Một test mạnh xác nhận **value không trở thành source expression**:

```python
from jinja2 import Environment, DictLoader, select_autoescape

def make_test_env():
    return Environment(
        loader=DictLoader({
            "profile.html": "<h1>{{ display_name }}</h1>",
        }),
        autoescape=select_autoescape(
            enabled_extensions=("html",),
        ),
    )

def test_data_is_not_a_template_expression():
    env = make_test_env()
    user_value = "{{ 7 * 7 }}"

    rendered = env.get_template("profile.html").render(
        display_name=user_value,
    )

    assert "{{ 7 * 7 }}" in rendered
    assert "<h1>49</h1>" not in rendered

def test_html_markup_is_escaped():
    env = make_test_env()
    user_value = "<img src=x onerror=alert(1)>"

    rendered = env.get_template("profile.html").render(
        display_name=user_value,
    )

    assert "<img " not in rendered
    assert "&lt;img" in rendered

def test_template_name_is_application_owned():
    allowed = {"profile": "profile.html"}
    assert "profile" in allowed
    assert "../admin/secret.html" not in allowed
```

Test thứ ba mới chỉ kiểm **allowlist mapping**, chưa kiểm route thực tế có đi qua mapping. Integration test phải assert rằng source raw từ request không được gọi `get_template` hoặc `from_string` trên environment quyền cao.

**Test expression-as-data không cố thực thi hành động nguy hiểm**. Nó chỉ dùng chuỗi toán học vô hại để chứng minh dataflow.

## 45. Unit test Handlebars: escaped vs raw output

Ví dụ Node.js với `handlebars`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import Handlebars from "handlebars";

test("double braces escape untrusted HTML", () => {
  const template = Handlebars.compile(
    "<p>{{displayName}}</p>"
  );
  const output = template({
    displayName: "<em>Hello</em>",
  });

  assert.equal(
    output,
    "<p>&lt;em&gt;Hello&lt;/em&gt;</p>"
  );
});

test("template expression inside value is data", () => {
  const template = Handlebars.compile(
    "<p>{{displayName}}</p>"
  );
  const output = template({
    displayName: "{{someHelper}}",
  });

  assert.ok(output.includes("{{someHelper}}"));
});
```

**Giới hạn:** test này kiểm behavior của một **trusted template**. Nó không chứng minh custom helpers và compile API an toàn với untrusted template source. Tạo test riêng fail nếu raw input được chuyển tới `Handlebars.compile` trong live request path.

Đối với rich HTML output, có test sanitizer/DOM riêng; không thay `{{...}}` bằng triple braces chỉ vì UI mong muốn markup.

## 46. Test template selector và quyền theo tenant

Giả sử API có endpoint:

```http
POST /api/invoices/preview
Content-Type: application/json

{
  "invoiceId": "inv-123",
  "templateId": "compact"
}
```

Tập assertions:

1. `templateId` là string enum đã được validate.
2. Unknown template ID bị reject **trước render**.
3. Raw path `../internal/secrets.html` không được chọn.
4. Client không được truyền arbitrary template source.
5. Preview phải authorize `invoiceId` đối với principal/tenant hiện tại.
6. Template ID phải thuộc allowlist của operation và tenant.
7. Cache key không trộn template của tenant A/B.
8. Revoked template version không render lại qua queue/cache.
9. HTML result escaped/typed đúng context.
10. API không trả raw template source hoặc diagnostics.

Một **negative authorization test** nên tạo invoice tenant B rồi yêu cầu bằng principal A. **Không có dữ liệu B trong output**, dù template source cố định và autoescape hoạt động hoàn hảo.

## 47. Integration test: kiểm environment thực sự được framework dùng

Một bài test tạo Jinja2 Environment mới có thể PASS trong khi Flask app đang chạy với một engine config khác.

Integration test nên:

```text
Test client / job runner
  -> actual route/service
  -> actual template engine instance
  -> actual loader/configured template
  -> actual output serializer
  -> assert response HTML, errors, logs
```

Cần quan sát:

- App có dùng đúng engine backend/loader không?
- Autoescape thực sự hoạt động cho `.html` templates?
- `safe`/`raw` có bị dùng ở chỗ không được phép?
- Error handler có gửi raw source, template path hoặc context ra HTTP?
- Custom helper có leak full ORM entity/config object?
- Template IDs được mapped trước render?
- Tenant A/B không share cache/loader scope sai?
- Worker render email/PDF có dùng cấu hình khác web route?
- Development/staging/production feature flags không thay security contract?

**Security assertion phải chạy trên đường code thực**, không dựa vào một file config mà framework không load.

## 48. Ma trận kiểm thử Framework template config

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Trusted HTML template + plain text | Render text đúng |
| T02 | User input giống template expression | Không được evaluate |
| T03 | HTML-looking input | Escaped text, không thành DOM markup |
| T04 | Quotes/angle brackets | HTML text/attribute context đúng |
| T05 | Raw `safe`/`raw`/triple braces | Không dùng trên user value chưa trusted |
| T06 | Rich HTML feature | Sanitizer policy và output hợp lệ |
| T07 | Unknown template ID | Reject trước render |
| T08 | Template path traversal | Không đọc file ngoài loader scope |
| T09 | Symlink/loader fallback | Filesystem policy vẫn hiệu lực |
| T10 | User supplies raw source | Reject hoặc restricted capability đã authorize |
| T11 | Template source từ DB/queue | Revalidate source policy tại worker |
| T12 | Trusted include/extends | Chỉ approved targets |
| T13 | Dynamic include name | Allowlist/tenant scope |
| T14 | Custom helper `read_file` | Không expose tới untrusted templates |
| T15 | Dynamic object/method access | Restricted theo engine policy |
| T16 | Context chứa secret store | Không được cấp |
| T17 | Context chứa ORM entity B | Field/tenant authorization chặn |
| T18 | HTML link `href` | Scheme/origin/destination policy |
| T19 | Inline JS value | Safe serialization, không ghép raw source |
| T20 | Inline CSS value | Enum/sanitizer/context policy |
| T21 | Email subject CR/LF | Header API và validation |
| T22 | Email HTML body | Autoescape/sanitizer |
| T23 | Plain-text email | Text semantics, không HTML-only assumptions |
| T24 | Markdown → HTML renderer | Raw HTML/link policy |
| T25 | JSON output | Typed serializer, không ghép JSON strings |
| T26 | PDF converter network access | Sandbox/egress/file permissions |
| T27 | Custom template large loops | Time/CPU/output cap |
| T28 | Recursive partial/include | Controlled depth/cost |
| T29 | Oversized render context | Reject/limit before render |
| T30 | Missing variable | Controlled error, not raw traceback |
| T31 | Production DEBUG setting | Disabled/restricted |
| T32 | Autoescape config drift | Startup/integration test fails |
| T33 | HTML template extension mismatch | Correct output-format policy |
| T34 | Tenant A/B template selection | No cross-tenant source mixing |
| T35 | Cache key collision | Tenant/version isolation |
| T36 | Revoked template cached | Invalidation enforced |
| T37 | Cache directory writable by user | Permissions prevent tampering |
| T38 | Preview mode vs production | Same security invariants |
| T39 | Error middleware | No raw source, context, stack |
| T40 | APM/logging | No secrets/PII/raw templates by default |
| T41 | Dependency update | Regression on renderer semantics |
| T42 | New helper/plugin | Least capability/authorization review |
| T43 | Unsupported sandbox expression | Reject, no unsafe fallback |
| T44 | Template engine unavailable | Fail safe, no raw HTML bypass |
| T45 | New translation/localization string | Value vs template-source distinction |
| T46 | Async render job after permission revoke | Worker reauthorization |
| T47 | User-selected URL/theme | Typed enums/destination control |
| T48 | Security header policy | CSP and content type aligned |
| T49 | Output size/timeout | Worker/resource limits operate |
| T50 | Client data in cache/CDN | Privacy/tenant cache policy |

**Không có một assert “HTML escaped” nào chứng minh SSTI đã hết.** Cần test cùng lúc template-source provenance, available helpers, loader scope, output context, resource limits và quyền.

## 49. Static analysis và code review search patterns

Một reviewer có thể tìm những API và dấu hiệu trong repository đang được cấp phép:

```text
Jinja2/Flask:
  from_string
  render_template_string
  Environment
  autoescape=False
  |safe
  Markup(

Django:
  mark_safe
  autoescape off
  safe filter
  template loaders
  DEBUG

Twig:
  raw filter
  addFunction/addFilter
  autoescape option
  sandbox configuration

Handlebars:
  compile
  triple braces
  SafeString
  registerHelper/registerPartial

EJS:
  render/compile
  unescaped output tag
  include paths

Blade:
  unescaped echo syntax
  dynamic Blade compile/render
  custom directives

React SSR:
  dangerouslySetInnerHTML
  innerHTML
  direct script interpolation

Thymeleaf/FreeMarker:
  unescaped text processors
  dynamic expression/template sources
  object exposure and resolvers
```

**Search results chỉ là candidates.** `render_template_string` với literal trusted source khác với raw user template. Một text có `|safe` trong docs/test không chứng minh production XSS.

Để giảm false negatives:

- Trace aliases/wrappers, custom render services và background workers.
- Dùng AST/taint analysis nếu có.
- Kiểm framework backend thực tế, không chỉ package name.
- Rà config files, deployment environment, feature flags và CI substitutions.
- Đọc custom helper/filter implementations.
- Inventory third-party email/Markdown/PDF/preview renderers.
- Dùng integration tests và app startup inspection để xác nhận cấu hình.
- Ghi khoảng trống khi source/behavior của dependency chưa thể kiểm.

## 50. CI/CD và deployment guardrails

Một pipeline gợi ý:

```text
Pull request
  -> static scan: raw render / safe markers / dynamic loaders
  -> unit tests: data vs template source
  -> integration: real engine autoescaping
  -> tenant authz + template selector tests
  -> sanitizer/URL/CSS/JS context tests
  -> dependency/config review
  -> build immutable template assets
  -> deploy gate: debug/cache/loader permissions
  -> monitor render errors, output budgets and anomalies
```

Quy tắc vận hành:

1. Template files được review cùng source code, không lặng lẽ bị thay từ upload directory.
2. CI có quyền tối thiểu; không dùng production secrets trong untrusted PR jobs.
3. Security tests chạy trên configuration giống production ở những phần bảo mật quan trọng.
4. Build artifacts có provenance/integrity và writable directories được hạn chế.
5. Templates mới có metadata owner, output format, fields, permissions và test cases.
6. Khi đổi dependency/framework version, rerun output semantics và sandbox regressions.
7. Không bật production debug console chỉ để điều tra lỗi.
8. Cache/invalidation policy được versioned cùng deployment.
9. Có rollback khi feature flag mở custom templates khiến policy sai.
10. Fail-closed nếu environment bị cấu hình thiếu autoescape/loader authorization.

**Không copy paste config mẫu vào production mà bỏ kiểm thực tế engine/version**. Một security setting bị framework override có thể tạo ra false confidence.

## 51. Monitoring: quan sát hành vi mà không log source nhạy cảm

Một event an toàn theo operation:

```json
{
  "event": "template.render.completed",
  "operationId": "invoice.preview",
  "templateId": "invoice-compact",
  "templateVersion": 7,
  "outputFormat": "HTML",
  "renderDurationMs": 12,
  "outputBytes": 2384,
  "result": "success",
  "requestId": "req-6a3"
}
```

Tránh logs như:

```json
{
  "templateSource": "raw customer-admin template",
  "renderContext": "entire user/customer object",
  "sessionSecret": "DO_NOT_LOG",
  "htmlOutput": "contains user data",
  "stack": "internal traceback"
}
```

Signals có ích:

- Template IDs/versions ngoài registry.
- Render attempts bị từ chối do source/tenant policy.
- Missing template hoặc loader errors tăng đột ngột.
- Raw output mode được thêm/sử dụng khác baseline.
- Large output bytes, rendering latency và worker timeout.
- Helper/plugin invocations ngoài allowlist.
- Cache churn cao theo tenant/template.
- Errors sau release/framework upgrade.
- Data exposure incident indicators từ support/audit.

**Không dùng raw template source hoặc customer IDs làm metric labels**, vì privacy và cardinality cao. Monitoring giúp triage, nhưng security policy phải **chặn trước khi evaluate template không được phép**.

## 52. Case study: SaaS cho tenant tùy chỉnh email thông báo

Một nền tảng SaaS cho phép tenant quản lý email nhắc thanh toán. Ban đầu, hệ thống cho admin nhập một chuỗi HTML và đưa trực tiếp vào EJS để render.

### 52.1. Thiết kế có rủi ro

```javascript
import ejs from "ejs";

async function previewEmail(rawTemplate, context) {
  // KHÔNG AN TOÀN nếu rawTemplate do tenant sửa
  // và context chứa object/service quyền rộng.
  return ejs.render(rawTemplate, context);
}
```

Những vấn đề cần tách:

1. **Template-source injection:** tenant input trở thành EJS source được thực thi.
2. **Capability exposure:** context có thể chứa object/method không dự định cho tenant.
3. **XSS/HTML injection:** preview HTML có thể render raw markup.
4. **Cross-tenant data exposure:** context builder có thể lấy customer records ngoài quyền.
5. **SSRF/external fetch:** helpers hoặc PDF/email renderer có thể truy cập URL tùy ý.
6. **Resource exhaustion:** loops/output lớn hoặc compile quá nhiều templates.
7. **Error leakage:** stack/source/context bị lưu vào preview status/logs.
8. **Lifecycle:** template changes không có approval/version/revocation.

### 52.2. Contract mới

Thay source tự do bằng template ID và merge fields:

```json
{
  "templateId": "payment-reminder-standard",
  "subject": "Your invoice is ready",
  "body": "Hello {{recipient_name}}, invoice {{invoice_number}} is due."
}
```

Nếu `body` là user-editable, hệ thống **không đưa nó vào EJS/Jinja full-language compiler**. Một limited placeholder renderer chỉ thay các merge fields approved, không cho arbitrary expressions, includes hoặc helpers.

```text
Tenant admin -> authorize editTemplate
  -> validate template ID, length, allowed tokens
  -> store versioned template with tenant owner
  -> preview using synthetic/authorized recipient DTO
  -> restricted placeholder renderer + output-context encoding
  -> output size/time limits
  -> approval/publish
  -> worker reauthorizes before actual send
  -> email subject/body/URL-specific policies
```

**Không cấp quyền xem mọi customer chỉ vì user được chỉnh một thông báo**. Template editing và data/recipient authorization là hai capability riêng.

### 52.3. Cách kiểm thử

- Chuỗi `{{ 7 * 7 }}` trong editable body không được trở thành code expression.
- Unknown placeholder bị reject hoặc render theo documented policy, không dynamic eval.
- `recipient_name` có HTML-looking text được encode đúng HTML body.
- Subject có CR/LF bị xử lý theo email header contract.
- User A không preview/send bằng recipient/invoice tenant B.
- HTML rich text nếu được phép đi qua sanitizer; không raw `safe` marker tùy ý.
- Template ID/version đã revoke không được dùng lại từ queue/cache.
- Output bytes/time và per-tenant send quota có hiệu lực.
- Logs/APM không giữ raw body/source hoặc PII.
- EJS dependency upgrade không đổi renderer sang path compile raw source.

### 52.4. Thế nào là hoàn thành?

Chỉ coi fix đạt yêu cầu khi:

1. Raw tenant template không còn được compile bằng EJS/Jinja trusted engine.
2. Rendering layer có allowlist tokens, typed context và giới hạn tài nguyên.
3. Output contexts có encoding/validation phù hợp.
4. Tenant/field/resource authorization được kiểm chứng.
5. Exception/log/cache/job paths không bypass policy.
6. CI có regression tests và deploy guardrail.

**Việc đổi `<%- ... %>` sang `<%= ... %>` chỉ giảm một bề mặt HTML injection**, không sửa **template-source execution capability** nếu người dùng vẫn được gửi EJS source.

## 53. Quy trình điều tra khi phát hiện template injection

Khi có cảnh báo hoặc bug report liên quan template rendering:

**Bước 1 — Khoanh vùng operation.** Xác định web route, email job, report/PDF preview, background worker hay administrative tool nào đang render.

**Bước 2 — Xác minh framework.** Runtime sử dụng Jinja2, Django Templates, Twig, EJS, Handlebars, Blade, Thymeleaf, FreeMarker, React SSR hay custom renderer? Phiên bản, plugins và configuration là gì?

**Bước 3 — Phân biệt vấn đề.** Dữ liệu có trở thành template **source/expression** hay chỉ xuất thành raw HTML? Đây có thể là SSTI, XSS, path traversal, data exposure hoặc DoS.

**Bước 4 — Trace provenance.** Template source/name đến từ source code, approved registry, database, queue, user, tenant admin hay feature flag? Có biến đổi nào trước lúc engine parse?

**Bước 5 — Kiểm loader/context.** Search roots, include/extends, cache, globals, helpers và context có chứa database/service/secrets hoặc dữ liệu tenant khác không?

**Bước 6 — Xem output context.** HTML text/attribute, URL, JS, CSS, plain text, email header, PDF, JSON/CSV? Chỗ nào dùng raw marker hoặc tắt autoescape?

**Bước 7 — Đánh giá hậu quả.** Có quyền đọc file/network/secret, data exposure hoặc cross-tenant artifact? Cần dựa trên logs/audit và response evidence được phép, không suy đoán từ một chuỗi giống template expression.

**Bước 8 — Giảm thiểu.** Disable unsafe preview/custom template path, áp allowlist, giảm quyền context, tách worker, chặn untrusted source và invalidation cache nếu có.

**Bước 9 — Sửa root cause.** Chuyển client input thành data, dùng trusted template IDs, limited DSL, context-specific escaping/sanitizer và authorization.

**Bước 10 — Kiểm thử hồi quy.** Unit test expression-as-data, real-engine integration, tenant A/B negative cases, error privacy, cache/queue invalidation và resource caps.

**Bước 11 — Kiểm deployment.** Debug disabled, trusted loader, immutable template assets, helper registry và cache permissions phù hợp.

**Bước 12 — Ghi nhận evidence.** Chỉ giữ operation/template IDs, source category, request IDs, result types, owners và corrective actions; tránh đưa raw template có dữ liệu khách hàng vào ticket.

Nếu đã xác nhận có dữ liệu nhạy cảm hoặc credentials bị lộ, thực hiện incident response và revocation/rotation theo policy. **Không khai thác thử trên production chỉ để kiểm tra khả năng đọc secret**.

## 54. Những ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai? |
| --- | --- |
| “Autoescape bật nên không có SSTI” | Autoescape giải quyết output encoding, không bảo vệ việc compile raw template source |
| “Template source từ DB là trusted” | Tenant/user có thể đã ghi nó trước đó |
| “Chỉ cần xóa `{{` và `}}` khỏi input” | Template grammars khác nhau; blacklist có thể bypass và gây sai business |
| “`safe`/`raw` là HTML sanitizer” | Chúng thường là marker bỏ escaping |
| “Render một chuỗi bằng EJS giống render text” | EJS source chứa JavaScript/template code |
| “Dùng template sandbox là hoàn toàn an toàn” | Helper exposures, engine bugs, CPU/RAM/file/network còn ảnh hưởng |
| “Chỉ HTML mới có template injection” | Email, PDF, Markdown, XML, reports và config generation đều có thể render |
| “Escape HTML đủ cho inline JavaScript” | JavaScript và HTML có parser contexts khác |
| “Escape HTML đủ cho URL” | Scheme/origin/destination policy vẫn cần |
| “HTML raw được sanitize bằng regex đơn giản” | HTML/DOM/CSS/URL grammars phức tạp |
| “Trusted template name thì mọi context data an toàn” | DTO có thể chứa dữ liệu sai quyền |
| “Template ID là UUID không đoán được nên đủ authz” | Object-level authorization vẫn cần |
| “Loader root string nằm đúng prefix là không traversal” | Symlink/race/permission và loader behavior còn rủi ro |
| “Cache giúp an toàn vì không cần compile nữa” | Cache có thể giữ source/permissions sai |
| “Tắt debug production giải quyết hết” | Không sửa source injection/escaping/helper capabilities |
| “`StrictUndefined` chống SSTI” | Nó chỉ thay undefined-variable behavior |
| “Compile templates ở build time nghĩa không cần review runtime data” | Render context/selection/output sinks vẫn có thể sai |
| “Editor tenant admin được phép tự chạy full template code” | Cần capability model rõ; admin không mặc định có OS/app service permissions |
| “Plain text không bao giờ cần xử lý injection” | Dữ liệu có thể đi tiếp sang email headers, logs, Markdown hoặc shell |
| “CSP thay được escaping” | CSP là defense in depth, không phải encoding/sanitizer |
| “Đổi sang React là mọi HTML đều an toàn” | `dangerouslySetInnerHTML` và third-party components có thể bỏ escape |
| “Lỗi template chỉ là lỗi UI” | SSTI có thể vượt xa UI, truy cập dữ liệu/hệ thống |
| “Unit test Jinja2 toy environment chứng minh Flask app an toàn” | Engine instance/config của app thực tế có thể khác |
| “Không có exception nghĩa không có injection” | Template expression có thể evaluate thành công hoặc xuất dữ liệu sai |
| “Một WAF rule đủ bảo vệ template engine” | Không thay source allowlist, helper minimization hay authorization |
| “Không log template source nghĩa không có rò dữ liệu” | Output, cache, APM và artifacts vẫn có thể bị công bố |
| “Autoescaping mọi output type đều giống nhau” | HTML, XML, JSON, CSS và email header cần policy khác |
| “Dependency upgrade không ảnh hưởng safety” | Escaping, sandbox, helper behavior có thể đổi |
| “Chỉ kiểm web routes là đủ” | Queue workers, scheduled reports và email preview vẫn là render sinks |
| “Bật custom templates bằng feature flag là rủi ro nhỏ” | Flag có thể cấp quyền thực thi một ngôn ngữ |

## 55. Checklist code review cho Framework template config

1. Đã inventory mọi template engine, backend và version thực sự chạy chưa?
2. Mỗi render path có owner, template ID và output format rõ không?
3. Template source có phải trusted application asset không?
4. Có code path nhận raw template source từ HTTP, DB, queue hoặc tenant config không?
5. Template file/selector có map từ approved enum/registry không?
6. Có dùng arbitrary path, URL, include/partial name từ client không?
7. Template loader roots, search order, symlink/file permissions có bị kiểm soát không?
8. Có file upload hoặc tenant-writable folder nằm trong trusted source root không?
9. HTML templates có autoescaping phù hợp và behavior test không?
10. Có khác biệt không mong muốn giữa `.html`/`.txt`/`.xml` hoặc render-from-string không?
11. Có điểm nào dùng `safe`, `raw`, triple braces, `mark_safe`, `Markup`, `th:utext`, `<%-` hoặc `dangerouslySetInnerHTML` không?
12. Nếu xuất rich HTML, có sanitizer theo allowed tags/attributes/schemes không?
13. HTML URL attributes có scheme/origin/destination policy không?
14. Inline JavaScript/JSON embedding có serializer phù hợp không?
15. CSS/style/class values có enum hoặc specialized policy không?
16. Email subject/headers/attachments có xử lý theo mail grammar không?
17. Markdown/PDF/CSV/XML outputs có review parser tiếp theo không?
18. Context DTO có chỉ bao gồm approved fields không?
19. Có expose `request`, `config`, database handle, service object hoặc secret store không cần thiết không?
20. Helpers/filters/functions có capability allowlist theo template family không?
21. Có custom helper đọc file/network/process/SQL hoặc compile template tùy ý không?
22. Sandbox policy có được hiểu đúng giới hạn và version không?
23. Có fallback từ restricted template mode sang privileged engine không?
24. Custom templates có bị hạn chế source, syntax, size, loops, output và runtime không?
25. Tenant template editing/view/render có authorization riêng không?
26. Một job render có reauthorize khi quyền/ownership bị thay không?
27. Template loader và cache có tách tenant/template version và trust mode không?
28. Cache directory có immutable/writable permissions đúng không?
29. Revoked template version có bị invalidated trong cache và queued jobs không?
30. Auto-reload/debug/strict behavior ở dev/prod có contract rõ không?
31. Production có tắt debug trace/public exception pages không?
32. Error middleware/APM có tránh raw source/context/locals/PII không?
33. Render operation có time/CPU/memory/output size limits hợp lý không?
34. Một request có thể trigger unbounded loops, nested includes hoặc external helper calls không?
35. Có rate/concurrency limits theo tenant và resource không?
36. Runtime renderer có least privilege, network/file/secrets tối thiểu không?
37. HTML escaping/security settings có behavior integration test trên app thật không?
38. Có unit test expression-looking input xuất như data không?
39. Có negative test unknown template ID/path traversal/cross-tenant source không?
40. Có regression tests cho markup, quotes, Unicode, URLs và serialized JSON không?
41. Có test cache invalidation, background jobs và feature-flag transitions không?
42. Có inventory static analyzers và unresolved render sinks không?
43. Dependency/plugin upgrade có kích hoạt security regression suite không?
44. CI build template assets có provenance/integrity và không đọc prod secrets không?
45. Có monitoring template IDs, render errors, timeouts và output size không?
46. Logs/metrics có tránh raw template, raw PII và unbounded labels không?
47. Có runbook cô lập unsafe preview/custom template mode khi phát hiện issue không?
48. Có test tránh side effects/secret access khi template-source capability bị từ chối không?
49. Có ghi rõ **SSTI, XSS, authorization, resource exhaustion** là các property độc lập không?
50. Có owner phê duyệt security policy của mỗi template environment không?

**Một checklist PASS chỉ có nghĩa là những assertions đã được thực thi trong phạm vi được kiểm chứng**, không phải một lời đảm bảo tuyệt đối rằng toàn bộ template execution runtime miễn nhiễm với lỗi tương lai.

## 56. Bài thực hành tự đánh giá

Một Flask application cho người dùng gửi email notification template qua API:

```python
from flask import request, render_template_string

def preview_notification():
    text = request.json["template"]
    account = get_current_account()
    return render_template_string(
        text,
        account=account,
        settings=app.config,
        admin_service=admin_service,
    )
```

### Câu hỏi

1. Đâu là **source** không tin cậy và đâu là **template execution sink**?
2. Vì sao autoescape HTML không đủ để cho phép raw template source?
3. Những object nào không nên được expose trong template context?
4. Đâu là cách biến nhu cầu chỉnh email thành một **restricted feature**?
5. Cần authorization nào trước khi lấy recipient/account data?
6. Vì sao không nên dùng arbitrary `templateId` làm file path?
7. Có thể xảy ra second-order injection khi source được lưu trong DB không?
8. Nên test chuỗi `{{ 7 * 7 }}` trong body như thế nào để chứng minh nó là data?
9. HTML body và subject/email header cần policy khác nhau ở đâu?
10. Debug, cache, error middleware và logs cần bảo vệ gì?
11. Một tenant có thể tác động tenant khác qua cache/context/job như thế nào?
12. Sau khi refactor, cần tối thiểu những regression tests nào?

### Gợi ý giải quyết

- `text` đến từ request và đi thẳng vào **template source** của `render_template_string`.
- `account`, `settings`, `admin_service` là context/capability rộng; nên thay bằng DTO hẹp đã authorize.
- Không dùng general-purpose Jinja source cho tenant templates; dùng approved template IDs hoặc limited placeholder DSL.
- Email HTML body cần escaping/sanitizer, subject cần header API/CRLF validation, links cần URL scheme/origin policy.
- Khi user nhập `{{ 7 * 7 }}` như **text message body**, nó phải được render như literal data, không evaluate thành `49`.
- Worker phải revalidate template version/tenant authorization trước actual send.
- Cache/result/artifact lưu đúng tenant, không dùng chung key dựa trên raw template name.
- Tests kiểm data-as-data, autoescape behavior, restricted helper registry, unknown template rejection, no context secrets, negative A/B authz, output budgets và safe errors.

**Không cần chạy thử expression có khả năng truy cập file/command/secrets trên production** để biết rằng raw client-controlled template source là một trust boundary nguy hiểm.

## 57. Phân biệt các kết luận khi hoàn tất review

Một code review rõ ràng nên có các kết luận **riêng**, tránh “template safe” chung chung:

| Thuộc tính | Bằng chứng cần có |
| --- | --- |
| **Source separation** | Template ID/source từ trusted registry, data không bị compile |
| **Output encoding** | HTML/JS/CSS/URL/email/CSV contexts được xử lý đúng |
| **Capability restriction** | Helpers/objects/sandbox/privileges ở mức tối thiểu |
| **Tenant authorization** | Data/context/template version/result đúng scope |
| **Availability** | Input/output/time/concurrency/cache quotas, cancellation |
| **Operational safety** | Debug/errors/logs/APM/cache/deployment integrity |
| **Regression coverage** | Unit, integration, negative cases và version checks |

Ví dụ một change có thể:

- **PASS** XSS HTML text escaping.
- **FAIL** source separation vì vẫn compile tenant source.
- **PASS** loader allowlist.
- **FAIL** tenant authorization do dùng shared object context.
- **UNKNOWN** helper sandbox bypass risk vì thiếu integration tests.

**Đừng gom các mục này thành một điểm số mơ hồ**. Finding nên nói rõ source, sink, affected operation, evidence, quyền và plan sửa.

## 58. Ghi nhớ

**Framework template config** là một phần của bề mặt thực thi ứng dụng, không chỉ là thiết lập giao diện. Renderer có thể parse **template source**, gọi **helpers/functions**, chọn **file/resource**, encode dữ liệu sang HTML hoặc những context khác, và chạy dưới quyền của server.

Một kiến trúc an toàn hướng tới:

```text
Trusted code/templates + versioned loader registry
  -> authenticated/authorized operation
  -> tenant/object/field-scoped data DTO
  -> approved template ID, output format and helper policy
  -> configured engine with contextual autoescaping
  -> no raw untrusted template-source compilation
  -> bounded render time/output/caching/concurrency
  -> safe HTML/URL/JS/CSS/email/document handling
  -> minimal runtime privileges and error telemetry
  -> tested CI/release/deployment invariants
```

**Bốn phân biệt then chốt:**

1. **SSTI** xảy ra khi input không tin cậy thành **template source/expression**; autoescape không giải quyết quyền đánh giá biểu thức.
2. **XSS/output injection** xảy ra khi output data bị diễn giải như HTML/JS/CSS/URL hoặc grammar khác; phải xử lý đúng context tại sink.
3. **Authorization/data exposure** xảy ra nếu template hoặc context chứa dữ liệu ngoài quyền, dù escaping đúng tuyệt đối.
4. **Resource exhaustion** có thể xảy ra từ loops/includes, helpers, compile/cache hoặc outputs lớn, dù không có payload injection.

Ưu tiên **template files do ứng dụng quản lý**, **template ID allowlists**, **DTO tối thiểu đã authorize**, **autoescape theo format**, **helper registry hẹp**, **sandbox chỉ là phòng vệ bổ sung**, và **runtime/test/deployment controls**.

Nếu business cần user-authored templates, hãy coi đó là một **capability cần thiết kế riêng**, không ngầm trao toàn bộ quyền của Jinja2/EJS/Twig/FreeMarker hoặc framework container cho người dùng. Một hệ thống render đáng tin phải đảm bảo **dữ liệu không trở thành mã template**, output không trở thành cú pháp nguy hiểm ở parser tiếp theo và quyền của renderer không vượt nhu cầu nghiệp vụ.









