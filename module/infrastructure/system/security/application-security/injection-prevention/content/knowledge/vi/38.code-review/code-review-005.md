# Find unsafe template: cách phát hiện template không an toàn khi code review

## 1. Bài toán cần giải quyết

**Find unsafe template** là hoạt động rà soát đường dữ liệu và cách ứng dụng **chọn, biên dịch, render hoặc chèn template** để xác định liệu dữ liệu không tin cậy có bị diễn giải như **template source, expression, HTML/JavaScript hoặc cú pháp khác** hay không. Đây là chủ đề cốt lõi của chương *Code review* trong module **Injection Prevention**, nơi một lời gọi template nhìn có vẻ vô hại vẫn có thể tạo lỗ hổng nếu ranh giới giữa **mã nguồn template được tin cậy** và **giá trị dữ liệu** bị phá vỡ.

Ví dụ một service gửi email xác nhận:

```python
# Hướng đúng: template source là tài nguyên do ứng dụng quản lý.
html = templates.get_template("confirmation.html").render({
    "customer_name": customer_name,
    "order_id": authorized_order_id,
})
```

Và một đường khác:

```python
# Anti-pattern: input từ người dùng chọn toàn bộ template source.
html = template_engine.from_string(request_json["template"]).render(context)
```

Trong trường hợp thứ hai, parser của template engine có thể coi nội dung được gửi đến là **cú pháp template**. Tùy engine, policy, cấu hình và quyền process, điều này có thể trở thành **server-side template injection (SSTI)**. Đồng thời, một ứng dụng dùng template source đáng tin cậy vẫn có thể gây **cross-site scripting (XSS)** nếu đưa dữ liệu vào HTML/DOM bằng cách bỏ autoescaping hoặc sử dụng sink không đúng ngữ cảnh.

**Mục tiêu của code review:** tìm đúng **source → transform → interpreter → sink**, chứng minh cấu trúc có quyền thuộc code tin cậy, và xác định cơ chế ngăn dữ liệu trở thành cú pháp ở từng sink. Không chỉ tìm chuỗi `render`, `template` hay ký hiệu `{{ }}` rồi kết luận có lỗi.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **SSTI**, **HTML injection/XSS**, **template path manipulation** và **client-side template injection**.
2. Lần theo dữ liệu không tin cậy qua controller, database, message queue, CMS, template loader, filter/helper và browser DOM.
3. Nhận diện các API có rủi ro như **compile-from-string**, raw output, escape bypass, dynamic partial/include, HTML-safe wrappers và sandbox escape assumptions.
4. Review các tình huống điển hình trong **Jinja2/Flask, Django, Twig, Handlebars, Thymeleaf, FreeMarker, Go, React, Vue, Angular và Svelte**.
5. Phân biệt **autoescaping hợp lệ** với trường hợp autoescaping không bảo vệ ngữ cảnh hoặc không chống SSTI.
6. Viết unit/integration/browser tests đo **đầu ra, DOM, tool/file/network side effects và quyền**, không sử dụng payload gây phá hoại.
7. Đưa phát hiện vào review comment, regression test và remediation có thể kiểm chứng.

## 2. Template là interpreter: source khác data

Template engine là một bộ xử lý ngôn ngữ: nó đọc source như `Hello {{ name }}`, parse các delimiters và quyết định giá trị nào cần render. Một số engines có **biểu thức, vòng lặp, filters, function helpers, object property access hoặc include/import**.

```text
Trusted template source          Untrusted value
     │                                  │
     ▼                                  ▼
 Compile / parse once          Bind as model data
     │                                  │
     └────────── render ────────────────┘
                       │
                       ▼
              Escaped output/context
```

**Ranh giới an toàn:** source do ứng dụng quản lý; data được truyền vào biến hoặc context có phạm vi rõ; việc encode/sanitize được thực hiện theo output context cuối.

**Ranh giới không an toàn:** một user-controlled string được nối vào template source trước parse/compile hoặc được đánh dấu “HTML-safe” mà không có nguồn bảo đảm. Khi đó input có thể trở thành **instruction**, thay vì chỉ là value.

### Hai câu hỏi phải trả lời riêng

| Câu hỏi | Nếu sai, nguy cơ |
| --- | --- |
| **Ai quyết định template source?** | SSTI/template expression execution, dynamic template file selection |
| **Dữ liệu được xuất tới parser cuối nào?** | XSS/HTML injection, unsafe URL, CSS/JS context hoặc header injection |

Một template source hoàn toàn tin cậy có thể đưa biến vào `<script>` theo cách nguy hiểm. Ngược lại, một biến có chứa dấu `{{` vẫn là text bình thường nếu được **bind vào template đã compile từ nguồn tin cậy**, không được parse lại.

## 3. Phân biệt SSTI, XSS và những dạng rủi ro liên quan

| Loại | Interpreter/sink | Lỗi điển hình | Cơ chế kiểm soát |
| --- | --- | --- | --- |
| **SSTI** | Server template parser/evaluator | Raw user string được compile thành template | Trusted template source, no arbitrary template compilation, sandbox policy khi thật sự cần |
| **HTML injection/XSS** | Browser HTML/JS parser | Untrusted value được render như markup/script | Autoescaping đúng context, safe DOM APIs, HTML sanitizer cho rich text |
| **Client-side template injection** | Browser-side expression/template compiler | User data được truyền vào template expression source | Precompiled templates, data binding, cấm dynamic expression source |
| **Template path manipulation** | Template loader/filesystem | User quyết định path/name ngoài allowlist | Fixed IDs → mapping trusted template names, loader root restrictions |
| **Unsafe helper/filter** | Template engine extension code | Helper trả raw HTML, chạy command/SQL hoặc tin input làm source | Helper allowlist/typed data, no privileged side effects, reviews |
| **Second-order template injection** | Background renderer đọc stored data | CMS/DB record bị compile thành template về sau | Source provenance xuyên DB/queue, trust boundary tại consumer |
| **Prompt/tool instruction injection** | LLM/tool pipeline | Nội dung của user bị nâng thành tool instruction | Role separation, tool authorization, strict action contracts |

Không phải mọi engine có đủ tính năng để một expression đơn giản tạo server-side code execution. Tác động SSTI phụ thuộc **engine, exposed context, helper capabilities, sandbox và quyền process**. Trong code review, ghi nhận **data-to-template-source flow** dù chưa có bằng chứng thực thi lệnh.

### Một ví dụ phân biệt

```text
Input: "{{ 2 + 3 }}"

A. Template cố định: <p>{{ value }}</p>, value=input
   → Output là chuỗi ký tự "{{ 2 + 3 }}" (được encode theo HTML context).

B. from_string(input).render(...)
   → Engine có thể đánh giá expression trong input.

C. Frontend nhận input rồi innerHTML=input
   → Browser coi input như HTML; đây là HTML injection, không nhất thiết SSTI.
```

## 4. Lập bản đồ trust boundary trước khi search

Trong một hệ thống đa dịch vụ, template data có thể đến từ nhiều nguồn hơn HTTP form:

```mermaid
flowchart TD
    U["HTTP / GraphQL / user input"] --> C["Controller / DTO"]
    Q["Queue / webhook / imported CSV"] --> S["Service / worker"]
    D["Database / CMS stored text"] --> S
    C --> S
    S --> A{"Dữ liệu đi đâu?"}
    A -->|"template source"| P["Compile / parse template engine"]
    A -->|"template ID"| L["Loader chọn trusted template"]
    A -->|"model value"| V["Render variable"]
    L --> V
    P --> O["HTML / email / PDF / page output"]
    V --> O
    O --> B["Browser / email client / downstream parser"]
    P -.-> R["Đánh giá SSTI và quyền process"]
    V -.-> X["Đánh giá escaping theo output context"]
    B -.-> T["DOM / navigation / side effects"]
```

Một input đã đi qua **database** không trở thành tin cậy chỉ vì được lưu. Nếu một email worker đọc cột `message_body` từ DB rồi truyền vào `render_template_string`, đó là **stored/second-order SSTI risk**. Nếu cùng cột được render như plain text thông qua template autoescape, nó có thể an toàn với HTML text context.

### Cần xác định rõ những gì?

1. **Source:** ai có quyền kiểm soát giá trị thực tế, trực tiếp hoặc gián tiếp?
2. **Transform:** concat, format, decode, sanitize, escape, mark-safe, normalize, deserialization?
3. **Authority:** source có được phép định nghĩa template source, route, include name, helper function không?
4. **Interpreter:** một hay nhiều parsers (template engine trước, HTML parser/JS parser sau)?
5. **Sink:** HTML body, email header, PDF renderer, JavaScript bootstrap, DOM, URL, CSS?
6. **Side effects:** template helper có DB/file/network access hoặc gọi privileged service không?
7. **Fallback:** lỗi render có khiến code chạy lại bằng raw template hoặc tắt escaping không?

## 5. Danh mục source: user input không chỉ là `request.body`

| Source | Trông có vẻ tin cậy vì | Cần kiểm chứng |
| --- | --- | --- |
| HTTP form/query/header | Đã qua frontend validation | Server-side DTO/authorization, field meaning |
| CMS rich text | Do editor được đăng nhập lưu | Editor role có quyền định nghĩa HTML hay template source? |
| Database record | Là stored data | Ai viết record và có second-order render không? |
| Webhook/partner response | Có chữ ký hoặc HTTPS | Signature chỉ xác minh nguồn, không cấp quyền định nghĩa template code |
| Queue event | Phát từ internal service | Producer có thể chuyển tiếp text từ user |
| Localized translation | Nằm trong translation service | Translator có quyền chỉnh markup/helper calls không? |
| Email template configuration | Nằm trong admin UI | Quản trị viên có cùng quyền với application process không? |
| AI-generated summary | Output JSON đúng schema | Model output vẫn là data, không phải trusted template source |
| File upload | Có extension .html/.md | File content và path do user kiểm soát |
| Log/error message | Từ server nội bộ | Có thể chứa untrusted input và HTML/terminal controls |

**Trust là thuộc tính của provenance và quyền cấp phép**, không phải của định dạng. Một chuỗi HTML/Markdown/JSON đã parse hợp lệ vẫn có thể không được phép đi vào template source hoặc tool invocation.

### Cẩn thận với các biến đổi “rửa nguồn”

```text
User input
  → được encode JSON
  → lưu database
  → worker giải mã
  → đưa vào from_string(...)
```

JSON serialization không loại bỏ cú pháp template. Dữ liệu vẫn là user-controlled text sau khi parse. Reviewer phải lần theo **nguồn gốc trường**, không chỉ hàm ngay trước sink.

## 6. Danh mục sink đáng rà soát

Một reviewer nên tìm cả **server template sinks** và **browser/UI sinks**, tránh chỉ search một framework:

| Nhóm sink | Ví dụ thường gặp | Cần hỏi |
| --- | --- | --- |
| Runtime compilation | `from_string`, `render_template_string`, `Template(raw)` | `raw` có đến từ untrusted source? |
| Dynamic template names | `render(request.template)`, `get_template(name)` | Name có allowlist, loader root và role policy? |
| Raw HTML output | `|safe`, `mark_safe`, `raw`, `SafeString` | Ai bảo đảm nội dung thật sự safe, cho context nào? |
| Escaping bypass | Tắt autoescape, triple braces, `th:utext` | Vì sao cần bỏ escape? Có sanitizer? |
| String interpolation | Nối user text vào template source | Source có được compile sau concat? |
| Custom helpers | Helper đọc file, gọi shell/DB, fetch URL | Quyền của engine/helper có bị lạm dụng? |
| Client DOM | `innerHTML`, `insertAdjacentHTML` | Data plain text hay HTML đã sanitize? |
| JavaScript bootstrap | JSON nhúng trong `<script>` | Có HTML-script-safe serialization không? |
| CSS/URL | `style`, `href`, `src` | Có scheme, origin và CSS policy riêng? |
| Markdown pipeline | Markdown → HTML → DOM | Sanitizer sau render và không bị mutate sau? |

### Tìm tất cả các alias

Trong monorepo, render có thể nằm sau một wrapper như `EmailComposer.render`, `WidgetRenderer.compile`, `htmlSafe` hoặc `formatTemplate`. Cần tìm **định nghĩa wrapper và call sites**, không dừng ở việc framework API không xuất hiện trực tiếp.

## 7. Quy trình code review từ sink đi ngược về source

Code review theo **sink-first** thường hiệu quả vì bạn có một danh sách interpreter APIs cụ thể cần chứng minh an toàn.

1. Xác định framework/template engine, version, cách cấu hình autoescaping/sandbox/loaders.
2. Tìm **sink có quyền**: compile, render-from-string, raw output, unsafe DOM.
3. Truy ngược arguments: biến nào mang source, template name, context data, helper map?
4. Truy tiếp upstream: HTTP, DB, CMS, queue, admin configuration, translation hoặc third-party?
5. Phân loại **người có quyền kiểm soát** nguồn đó, không mặc định “internal” là trusted.
6. Kiểm tra **transformations**: decode, format, normalize, sanitize, mark safe, custom filter.
7. Xác định output parser cuối và cơ chế contextual encoding.
8. Kiểm tra **quyền process và accessible helpers**, đánh giá tác động có điều kiện.
9. Viết test chứng minh invariant trước/sau sửa; không chỉ dựa vào regex search hit.
10. Tạo comment hoặc issue có **source path, sink path, evidence, recommended fix và test**.

### Kết quả có thể là “an toàn” dù API trông đáng ngại

```python
# Template string là literal nằm trong source code; biến là dữ liệu.
TEMPLATE = "<p>{{ display_name }}</p>"
rendered = env.from_string(TEMPLATE).render(
    display_name=validated_plain_text
)
```

Lời gọi `from_string` không tự là lỗ hổng khi argument được **hardcode/trusted**. Tuy nhiên code vẫn cần **autoescape đúng HTML context** và không để một thay đổi sau này nối user text vào `TEMPLATE`.

## 8. Tìm mã nguồn rủi ro: search patterns chỉ tạo danh sách ứng viên

Trong codebase lớn, tìm nhanh các **API và hành vi nguy cơ** để khoanh vùng. Đây là **review heuristics**, không phải bộ quy tắc đủ kết luận lỗ hổng:

```text
Server/template:
  render_template_string, from_string, Template(
  Environment(, autoescape=False, select_autoescape
  mark_safe, SafeString, |safe, |raw
  render_to_string, get_template, loadTemplate
  th:utext, ?no_esc, ?interpret, ?eval

Client/DOM:
  innerHTML, outerHTML, insertAdjacentHTML
  dangerouslySetInnerHTML, v-html, [innerHTML], bypassSecurityTrustHtml
  {{{, {@html, [@html], $.html(

Supporting:
  templateLoader, partial, include, helper, filter, escape
  eval, Function, new URL, shell, exec, fetch
```

**Đừng coi mọi search hit là lỗi.** Một `mark_safe` có thể bọc HTML literal do code sở hữu; một `from_string` có thể chỉ dùng test fixture; một `innerHTML` có thể nhận HTML đã sanitize đúng policy. Ngược lại, một wrapper tự đặt tên `renderSafeHtml` có thể làm việc không an toàn dù không khớp từ khóa phổ biến.

### Thực hiện review theo bộ lọc

| Bộ lọc | Câu hỏi |
| --- | --- |
| Runtime source compile | Argument source có hoàn toàn do code sở hữu? |
| Escape bypass | Data đã qua sanitizer cho **đúng context** chưa? |
| Dynamic template selection | Caller có thể chọn file/partial/helper ngoài allowlist không? |
| Template environment | Autoescape có bật cho đúng extension/output không? |
| Model/context | Có đưa object quyền cao hoặc function/helper nguy hiểm vào template không? |
| Call chain | Biến đã đi qua DB/queue rồi xuất hiện như source chưa? |
| Client re-render | Data được DOM framework escape lúc đầu nhưng bị đưa vào raw HTML sink sau không? |

### Search cũng có âm tính giả

Codegen, reflection, aliases, macro DSLs, framework wrappers và runtime configuration có thể che sink. Khi codebase có extension modules, route import/plugin boundaries, hãy review **định nghĩa API mở rộng** và code paths xây template source thay vì chỉ tìm literal từ khóa.

## 9. Taint analysis thực dụng: theo dấu từ nguồn đến parser

**Taint** ở đây có nghĩa giá trị có nguồn từ vùng **không đáng tin**. Nó có thể vẫn an toàn nếu được dùng đúng vai trò **data**. Cần hỏi liệu taint chảy đến **template source position**, **template name position** hoặc **raw HTML output position**.

```text
request.body.note ───────────────────┐
                                    ├──► render(template, { note })
trusted template file ──────────────┘    └─ data position; xem autoescape

request.body.note ─► string concat ─► Template(source)
                                       └─ source position; nghi SSTI

database.note (user-authored) ─► mark_safe ─► HTML browser
                                       └─ bypass encoding; nghi XSS
```

### Những biến đổi không xóa taint một cách tổng quát

- `JSON.stringify` và `JSON.parse` chỉ chuyển representation JSON.
- URL decoding có thể thay representation, không cấp quyền template source.
- HTML escaping bảo vệ một **HTML output context**, không biến giá trị thành trusted Jinja/Twig/FreeMarker template source.
- SQL parameterization bảo vệ SQL grammar, không làm string an toàn cho HTML.
- Validation length/type giúp bảo vệ contract, nhưng một `string` hợp lệ vẫn chứa template delimiters.
- HTML sanitizer có thể tạo **SanitizedHtml** cho policy xác định; nó không tự bảo vệ mọi context, như JavaScript code hoặc CSS.

### Pseudocode của reviewer

```text
for each template-related sink:
  argument provenance ← trace callers and storages
  if argument is source to be parsed:
     require trusted authoring boundary / strict sandbox policy
  if argument is template name:
     require enum→trusted path mapping and loader restrictions
  if argument is data:
     require contextual output safety at final parser
  if output is marked safe/raw:
     require sanitizer provenance + context + no post-sanitize mutation
  inspect delegated helpers and privileges
  verify using non-destructive tests
```

## 10. Dynamic template compilation: ưu tiên không cho user viết source

Một trong các tín hiệu dễ thấy nhất của SSTI là **compile từ chuỗi nhận qua request hoặc database**:

```python
# Không an toàn khi template_source do người dùng kiểm soát:
rendered = engine.from_string(template_source).render(data)
```

### Bảo vệ tốt nhất: fixed templates + data bindings

```python
TEMPLATE_BY_CHANNEL = {
    "EMAIL_CONFIRMATION": "emails/confirmation.html",
    "EMAIL_RECEIPT": "emails/receipt.html",
}

def render_notification(env, channel: str, context: dict) -> str:
    if channel not in TEMPLATE_BY_CHANNEL:
        raise ValueError("TEMPLATE_NOT_ALLOWED")
    trusted_name = TEMPLATE_BY_CHANNEL[channel]
    return env.get_template(trusted_name).render(**context)
```

Trong ví dụ này, caller chọn **business key**, không chọn file path hay template expression. `context` vẫn phải là data values/validated DTO; template source có thể tạo XSS nếu output encoding bị bypass.

### Khi sản phẩm thực sự cần user-defined templates

Đây là một **tính năng cho phép viết ngôn ngữ có cú pháp**, không phải trường hợp “không cần bảo vệ vì user đã đồng ý”. Cần:

1. Chọn template language có feature set giới hạn.
2. Parse/validate một grammar/AST được phép; tránh exposing arbitrary objects/callables.
3. Sandboxing thực sự (process/container, filesystem/network isolation, CPU/memory/time budgets) nếu threat model đòi hỏi.
4. Restrict includes/imports, helper set, file loaders và output destinations.
5. Phân quyền rõ ai được author/publish template, cần review/approval với template đặc quyền.
6. Test resource exhaustion, nested loops, recursion và template inheritance.
7. Không dùng web app process có DB admin/cloud credentials để compile source của user.

**Một flag `sandbox=true` không tự tạo security boundary đầy đủ**, nhất là khi templates có quyền gọi helper hoặc truy cập object internals. Sandbox cần được thiết kế và kiểm thử theo engine/version cụ thể.

## 11. Jinja2/Flask: tìm `render_template_string` và sự khác biệt source/data

Trong Flask, `render_template` với một tên file trusted thường là hướng phù hợp cho UI pages. `render_template_string` dùng template source từ chuỗi; **an toàn hay không phụ thuộc nguồn của chuỗi**.

### Dấu hiệu nghiêm trọng

```python
from flask import request, render_template_string

# Anti-pattern: client quyết định template source.
@app.post("/preview")
def preview():
    return render_template_string(request.json["body"])
```

Một reviewer không cần thử file read/command execution để nhận biết **taint → compile sink**. Điều quan trọng là client đang giữ quyền thiết kế template source; đánh giá tác động theo environment objects/helpers và process privileges.

### Đường an toàn hơn

```python
from flask import render_template, request

@app.post("/preview")
def preview():
    body = request.json.get("body")
    if not isinstance(body, str) or len(body) > 1000:
        raise ValueError("INVALID_PREVIEW_TEXT")
    return render_template(
        "preview.html",
        preview_text=body,
    )
```

```jinja2
<!-- templates/preview.html: trusted source -->
<div class="preview">{{ preview_text }}</div>
```

Khi template được render dưới **HTML autoescaping phù hợp**, `preview_text` là text data. Flask/Jinja autoescape behavior phụ thuộc API, extension, environment configuration và template context. **Không suy rằng mọi Jinja2 `Environment` có autoescape bật mặc định**: khi tự khởi tạo, hãy cấu hình tường minh.

### Mẫu cấu hình Jinja2 khi render HTML

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("trusted_templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True,
    ),
)
```

**Lưu ý:** autoescape bảo vệ **output HTML markup context** khi dùng đúng; nó **không ngăn SSTI** nếu chuỗi untrusted bị compile thành source. Việc chọn loader path còn cần giới hạn root/source permissions.

## 12. Jinja2: `|safe`, Markup và custom filters

Jinja2 có cơ chế đánh dấu nội dung trusted HTML, thường liên quan `|safe` hoặc đối tượng `Markup` từ MarkupSafe. Code review cần hỏi **ai tạo HTML ấy, chính sách sanitizer nào đã được áp và dữ liệu nào được lồng vào**.

### Anti-pattern

```jinja2
<!-- user_bio là plain text, không phải HTML đã sanitize. -->
<section>{{ user_bio | safe }}</section>
```

Khi `user_bio` do người dùng nhập, `|safe` có thể bỏ cơ chế escaping cần thiết và đưa text sang HTML parser như markup.

### Cách sửa theo content kind

**Nếu là plain text:**

```jinja2
<section>{{ user_bio }}</section>
```

**Nếu business yêu cầu rich HTML:** tạo quy trình sanitizer có policy tags/attributes/URLs rõ, bảo đảm output không bị mutate sau sanitize, và chỉ sử dụng **safe HTML sink được review**. Không phải mọi rich text đều cần giữ raw HTML; một structured rich-text AST có thể an toàn và dễ quản lý hơn.

### Custom filter trả `Markup`

```python
# Anti-pattern: bọc dữ liệu chưa tin cậy thành trusted HTML.
from markupsafe import Markup

def unsafe_html(value: str):
    return Markup(value)
```

`Markup` là một **type signal** cho engine biết output đã an toàn cho HTML; nó không tự khử độc nội dung. Nếu wrapper nhận raw user text, đó là bypass. Hãy ưu tiên tạo HTML từ **trusted literals + escaped values** bằng API phù hợp, hoặc sanitizer được bảo trì.

### Đừng quên macro và template inheritance

Một macro có thể nhận giá trị rồi render `|safe`; caller ở controller nhìn thấy template chính an toàn nhưng macro/partial lại bỏ escaping. Reviewer phải lần theo **call graph template → macro → filter/helper → output**.

## 13. Django Templates: `mark_safe`, `safe` và `autoescape off`

Django template system thường có **autoescaping cho HTML output**, nhưng code có thể tắt hoặc đánh dấu chuỗi là safe. Những chỗ này cần review trực tiếp.

### Dấu hiệu

```django
{# Anti-pattern nếu bio là plain user text. #}
<div>{{ bio|safe }}</div>

{% autoescape off %}
  <p>{{ description }}</p>
{% endautoescape %}
```

### Python helpers phải phân biệt escaping và formatting

```python
from django.utils.html import format_html

def render_badge(label: str):
    # Trusted HTML source, label được format_html escape theo context.
    return format_html("<span class='badge'>{}</span>", label)
```

`format_html` hữu ích khi tạo **HTML fragments** từ source literal và dữ liệu, nhưng vẫn cần chú ý URL attributes, CSS và JavaScript contexts; không đưa raw HTML/script source vào một biến rồi coi formatted string là safe mọi nơi.

### Anti-pattern với `mark_safe`

```python
from django.utils.safestring import mark_safe

def unsafe_badge(label: str):
    return mark_safe("<span class='badge'>" + label + "</span>")
```

Nếu `label` là untrusted text, mark-safe toàn bộ chuỗi đã nối có thể đưa markup ngoài ý định vào browser. Reviewer nên tìm nơi tạo **SafeString** và mọi caller của helper, kể cả admin list display methods.

### Rà soát Django admin, filters và tags

Custom template tags, inclusion tags, admin display fields, error pages và “rich previews” là nơi hay xuất hiện escape bypass. Kiểm tra xem return values được **escape tự động**, đánh dấu `is_safe` hoặc dùng `mark_safe` theo annotation/config nào.

## 14. PHP/Twig: `|raw`, autoescape và template-from-string

Twig có cơ chế autoescaping và `raw` filter. Khi review code PHP/Twig, cần phân biệt **truyền dữ liệu vào template trusted** với **biên dịch một template source do user lựa chọn**.

### Bỏ escape HTML cho plain text

```twig
{# Không an toàn nếu customer_note là plain text từ người dùng. #}
<div>{{ customer_note|raw }}</div>
```

### Safe output

```twig
<div>{{ customer_note }}</div>
```

Behavior mặc định phải được xác minh theo cấu hình Twig/environment/context. Một template dùng `autoescape false` ở phạm vi block hoặc global có thể thay đổi bảo đảm.

### Dynamic template source

Một extension/loader có thể cho phép tạo template từ string ở runtime. Nếu source lấy từ request/CMS, đây là đường **untrusted text → template compiler**, cần đánh giá SSTI bất kể `autoescape` được bật. Autoescape chỉ xử lý **HTML output**, không ngăn template engine thực thi biểu thức trước đó.

### Tìm helper/extension nguy hiểm

Extensions custom, functions được đăng ký vào Twig, access tới services hoặc object có quyền cao có thể tăng tác động. Rà soát **allowed functions/filters, object exposure, sandbox policies và phiên bản engine**, không chỉ một file `.twig`.

## 15. Handlebars/Mustache: triple braces, `SafeString` và helpers

Những hệ thống dùng Handlebars thường có cú pháp **double braces** cho output escaped và **triple braces** cho raw HTML output:

```handlebars
{{! Với field plain text: }}
<p>{{displayName}}</p>

{{! Cần review nếu displayName chứa dữ liệu chưa tin cậy: }}
<p>{{{displayName}}}</p>
```

Triple braces có thể đưa nội dung thành HTML markup. Nhưng **dấu triple braces không tự là SSTI**: nếu input đi vào value slot, vấn đề chủ yếu là HTML injection/XSS. SSTI hoặc client/server template injection xuất hiện khi người dùng **điều khiển template source được compile**.

### JavaScript compile-from-string

```js
import Handlebars from "handlebars";

// Anti-pattern: request body quyết định template source.
const template = Handlebars.compile(rawUserTemplate);
const html = template(serverContext);
```

Đánh giá tác động dựa trên **engine capabilities và helpers được đăng ký**; không tự giả định Handlebars có thể chạy mọi JavaScript expression. Nếu sản phẩm cần user templates, phải thiết kế grammar/permissions riêng và giới hạn helpers; không dùng helper map chứa filesystem, secrets hoặc network capabilities tùy ý.

### `SafeString` là lời cam kết của lập trình viên

```js
// Anti-pattern khi rawUserHtml chưa được sanitizer đảm bảo.
new Handlebars.SafeString(rawUserHtml);
```

`SafeString` báo cho engine rằng chuỗi sẽ không cần escape theo cơ chế thường; nó không tự phân tích/sanitize HTML. Với helper tạo HTML từ data, dùng trusted tags/literals và escape values đúng cách trước khi tạo output. Reviewer nên tìm **helper registrations** và nơi gọi `SafeString`, không chỉ template files.

### Mustache không phải lúc nào cũng giống Handlebars

Một số Mustache implementations dùng ký hiệu raw/unescaped tương tự, nhưng API, helpers, partials và escaping behavior phụ thuộc ngôn ngữ/framework. Đừng áp một checklist API chính xác của Handlebars cho mọi Mustache implementation; xác minh runtime đang dùng.

## 16. EJS, Pug và server-rendered JavaScript templates

Một Node.js app có thể dùng EJS hoặc Pug. Điểm review quan trọng là **escaped vs unescaped output**, **template compilation source** và **trusted locals**.

### EJS: escaped và unescaped output

```ejs
<!-- Escaped output theo cơ chế EJS: -->
<p><%= customerName %></p>

<!-- Raw/unescaped output: cần review nếu customerName chưa được tin cậy. -->
<p><%- customerName %></p>
```

Trong EJS, `<%=` thường dùng escaped output và `<%-` dùng unescaped output. Nhưng **HTML escaping chưa đủ cho mọi nested context**, ví dụ nếu dữ liệu được đặt trong JavaScript source hoặc URL scheme nguy hiểm.

### Compile source và file include

```js
// Anti-pattern khi rawUserBody là input từ API:
const html = ejs.render(rawUserBody, internalData);
```

Khi raw string bị compile thành EJS template, review nó như **untrusted code/template source**. Với `include`, template names và loader roots cần thuộc allowlist; không để query string quyết định arbitrary path.

### Pug: interpolation/raw HTML khác ngữ cảnh

```pug
p= displayName
//- Kiểm tra kỹ những đoạn render raw HTML:
p!= displayName
```

Pug có các cách escaped/unescaped interpolation. Reviewer không chỉ nhìn marker mà còn xác định **source taint và output context**. Một Pug template file do code sở hữu không tự có SSTI nếu chỉ render untrusted data đúng escaped slot; nhưng một source string được compile từ request là đường nguy hiểm khác.

## 17. Java/Thymeleaf: `th:text` và `th:utext`

Trong ứng dụng Spring MVC/Thymeleaf, cách diễn giải một model value là điểm review trực tiếp:

```html
<!-- Nội dung plain text, Thymeleaf escape cho HTML. -->
<span th:text="${customerName}">Placeholder</span>

<!-- Nội dung unescaped: review nếu customerName do user cung cấp. -->
<span th:utext="${customerName}">Placeholder</span>
```

`th:text` và `th:utext` thể hiện sự khác biệt **escaped text vs unescaped text**. Các expression ở attributes thuộc **template source tin cậy**. Không cho người dùng cấu hình trực tiếp template expression hoặc chọn arbitrary fragments/paths.

### Những câu hỏi cần đặt

1. Model fields lấy từ request hoặc DB có chứa **plain user text** không?
2. Có `th:utext` dùng cho plain text mà không có sanitizer không?
3. Có dynamic template/fragment selection bằng raw string từ client không?
4. Có Thymeleaf inlining/expression preprocessing làm một value được parse lại như expression không?
5. Template resolver có giới hạn prefix/suffix, namespaces, file access và template IDs không?
6. Rendered HTML có đưa URL/JS/CSS từ input vào nested context không?

### Không nhầm template attribute với untrusted data

Một template tin cậy dùng `th:if` hoặc `th:each` không tự là expression injection chỉ vì chúng dùng biểu thức. Lỗi xuất hiện khi **expression/template source bị điều khiển bởi nguồn không tin cậy** hoặc các giá trị được output không đúng context.

## 18. FreeMarker/Velocity: expression evaluation và trusted loaders

FreeMarker và Velocity thường xuất hiện trong Java email templates, CMS hoặc reporting. Cả hai có khả năng expression access/helper integration; mức quyền thực tế phụ thuộc cấu hình.

### FreeMarker: escaping và explicit bypass

Một template FreeMarker có thể được cấu hình HTML output format + autoescaping; trong bối cảnh đó, thao tác như `?no_esc` có thể đưa raw markup đến output:

```ftl
<#-- Dùng khi source/output format phù hợp và value là plain text. -->
${customerName}

<#-- Cần review nếu value chưa được tin cậy/sanitize. -->
${customerName?no_esc}
```

**Không suy rằng mọi `.ftl` mặc định được HTML-escape trong mọi ứng dụng.** Xác minh FreeMarker version, output format và `auto_escaping_policy`. Các tính năng dynamic evaluation, biểu thức hoặc interpret từ dữ liệu chưa tin cậy cần review riêng; output escaping không ngăn source execution.

### Template loaders và object wrappers

Khi engine có quyền đọc class/object methods hoặc gọi custom functions, reviewer cần:

- Xác định object model nào được đưa vào template.
- Giới hạn template source và include/import resolution.
- Không expose arbitrary methods hoặc service clients có quyền cao khi user-authored templates được hỗ trợ.
- Dùng phiên bản engine, object wrapper và sandbox/secure resolver phù hợp; test cả resource exhaustion.
- Không dựa vào một blacklist expression token để đảm bảo isolation.

### Velocity

Khi review Velocity, kiểm tra dynamic `evaluate` từ untrusted content, introspection/property access, các tools trong context và loader cấu hình. Không cần một payload OS/file read để kết luận đáng xem xét: **user-controlled source → evaluator có quyền** là sự kiện security-relevant.

## 19. Go: `html/template` khác `text/template`

Go có hai package cùng kiểu template syntax nhưng mục đích khác nhau:

- `html/template` có **contextual autoescaping** dành cho HTML output, với những hạn chế và rules riêng.
- `text/template` render text theo cú pháp template nhưng **không cung cấp HTML contextual autoescaping**.

### Template HTML source do code sở hữu

```go
package example

import (
    "html/template"
    "io"
)

var profileTemplate = template.Must(
    template.New("profile").Parse("<p>{{.Name}}</p>"),
)

func RenderProfile(w io.Writer, name string) error {
    return profileTemplate.Execute(w, struct{
        Name string
    }{Name: name})
}
```

`html/template` được sử dụng với template **trusted literal**, còn `Name` được truyền như text. Với raw user HTML, cần data contract và sanitizer riêng.

### Dấu hiệu escape bypass

Go `html/template` có những **typed safe-content wrappers** như `template.HTML`, `template.JS`, `template.CSS` và `template.URL`. Đặt giá trị không tin cậy vào các types này có thể bỏ qua hoặc thay đổi cơ chế bảo vệ theo context.

```go
// Anti-pattern nếu htmlFromUser chưa qua policy tin cậy:
content := template.HTML(htmlFromUser)
```

Đừng coi cast sang `template.HTML` là sanitizer. Chỉ dùng typed wrappers khi **source và content policy đã được bảo đảm**; review helpers trả những types này. Với URL attributes, scheme/destination policy vẫn là bước riêng.

### Rủi ro biên dịch template động

```go
// Anti-pattern khi rawUserTemplate là content từ request:
t, err := template.New("user").Parse(rawUserTemplate)
_ = t
_ = err
```

Even if `html/template` autoescapes final HTML, parsing untrusted template source vẫn cấp cho người dùng quyền sử dụng template language. Tác động tùy theo template funcs, data objects và sandbox/process permissions.

## 20. React và Vue: escaped binding không đồng nghĩa mọi sink đều an toàn

Framework frontend thường render biến trong text interpolation theo hướng escaped text. Tuy vậy, nhiều ứng dụng có đường **raw HTML insertion** cho rich text/editor.

### React: text binding và raw HTML

```jsx
function Profile({ displayName }) {
  return <p>{displayName}</p>;
}
```

Ở **text context**, React xử lý input như text. Nhưng:

```jsx
function UnsafeProfile({ displayName }) {
  return <p dangerouslySetInnerHTML={{ __html: displayName }} />;
}
```

`dangerouslySetInnerHTML` cho phép HTML source được đưa vào DOM; nếu `displayName` là plain user text, đây là escape bypass. Với rich HTML được phép, cần sanitizer policy đúng và bảo đảm dữ liệu không bị mutate sau sanitize.

### Vue: interpolation và `v-html`

```vue
<template>
  <p>{{ displayName }}</p>
  <!-- Cần review kỹ nếu displayName là untrusted text. -->
  <p v-html="displayName"></p>
</template>
```

Vue text interpolation khác với `v-html` raw HTML. Đừng dựa vào việc “Vue mặc định escape” để kết luận `v-html` an toàn. Nếu một component nhận prop tên `trustedHtml`, reviewer vẫn phải xác minh **ai cấp prop và sanitization**.

### Nhiều framework có nested sink riêng

Binding text có thể an toàn nhưng `href={userProvidedUrl}` hoặc `:href="userProvidedUrl"` vẫn cần **URL policy**. Không chỉ kiểm tra HTML escaping khi attacker có thể chọn scheme/destination; ở server-side fetch, còn cần SSRF/egress policy.

## 21. Angular và Svelte: sanitizer bypass và raw HTML directives

### Angular

Angular templates có cơ chế escaping/sanitization cho nhiều bindings, nhưng các APIs như `DomSanitizer.bypassSecurityTrustHtml` cần được xem như **chốt chuyển dữ liệu sang trusted context**, không phải sanitizer.

```ts
// Anti-pattern: tin raw user string mà không qua policy an toàn.
this.preview = this.sanitizer.bypassSecurityTrustHtml(userHtml);
```

Khi binding đến `[innerHTML]`, Angular có thể sanitize các HTML values theo framework version/context. Tuy nhiên, reviewer phải kiểm tra:

1. Giá trị có được **bypass trust** trước đó không?
2. Sanitization có phù hợp với rich HTML needs, URL schemes và custom elements không?
3. Có custom renderer hoặc native DOM `innerHTML` bypass framework không?
4. Có dynamic template/expression compilation ngoài data bindings chuẩn không?

**Không coi `bypassSecurityTrustHtml` là một hàm làm sạch HTML.** Tên hàm thể hiện ứng dụng đang **tuyên bố dữ liệu đáng tin** cho HTML context.

### Svelte

Svelte text interpolation thường escape data; raw HTML directive cần review:

```svelte
<p>{displayName}</p>

<!-- Cần sanitizer nếu richHtml có nguồn không tin cậy. -->
<div>{@html richHtml}</div>
```

`{@html}` đưa HTML vào DOM; nếu field là plain text thì không nên dùng. Nếu HTML đã sanitize, kiểm tra **policy và tính toàn vẹn qua các transformations**.

### Client-side template injection

Việc cho user tạo arbitrary component template/expression để compile runtime là vấn đề khác với render text bình thường. Không dùng eval/codegen hay runtime template compiler trên nội dung CMS nếu chưa thiết kế sandbox, capability và content policy rõ.

## 22. Autoescaping có giới hạn: template parser chạy trước HTML output encoder

Một hiểu nhầm phổ biến là **“đã bật autoescape thì không còn SSTI.”** Thực tế:

```text
Template source
   ↓ parser/compile
Template expressions/helpers được đánh giá
   ↓ giá trị kết quả
HTML contextual escaping
   ↓
HTML source đến browser
```

Nếu input đã được dùng làm **template source**, việc đánh giá cú pháp xảy ra **trước** khi HTML output được escape. Autoescape có thể ngăn một số markup xuất hiện trong browser, nhưng **không thu hồi những side effects hoặc expression evaluation đã xảy ra ở server**.

### Ngược lại: không phải mọi template source cần user input là SSTI

```python
env.from_string("<p>{{ name }}</p>").render(name=user_value)
```

Với template source literal do code sở hữu, `user_value` ở data position. Còn:

```python
env.from_string("<p>" + user_value + "</p>").render()
```

User value trở thành một phần source trước parse; ngay cả khi autoescaping bật, ranh giới source/data đã bị phá.

### Checklist riêng cho autoescape

1. Có bật cho đúng **template extension và output format** không?
2. Template có lồng JavaScript, URL, CSS, HTML attributes hoặc raw HTML directives không?
3. Có `safe`/`raw`/`no_esc`/`utext`/`SafeString` bypass không?
4. Custom filters có trả values đã được đánh dấu safe mà không có sanitizer không?
5. Có serialize một value đã escape sẵn từ DB khiến **double encoding** không?
6. Có transformations sau sanitizer gây **mutated XSS (mXSS)** hoặc markup mới không?

## 23. HTML context khác JavaScript, CSS và URL context

Một template có thể escape text đúng cách nhưng sai khi dùng dữ liệu trong **ngữ cảnh khác**.

### HTML text

```jinja2
<p>{{ customer_name }}</p>
```

### HTML attribute

```jinja2
<input value="{{ customer_name }}">
```

Ở đây phải dùng **quoted attribute** và escaping phù hợp. Không đặt untrusted values vào unquoted attribute rồi giả định text-escape là đủ.

### JavaScript source trong `<script>`

```html
<script>
  // Anti-pattern nếu userName được nối raw vào JavaScript source.
  // const userName = '...raw user text...';
</script>
```

Một HTML encoder không tự là JS string encoder, và `JSON.stringify` khi nhúng trực tiếp trong HTML `<script>` vẫn phải xét HTML parser boundary (ví dụ closing script delimiters). **Ưu tiên JSON API, data attributes được dùng làm text, hoặc client-side DOM safe APIs** thay vì source string interpolation.

### URL trong `href`/`src`

```jsx
<a href={profileUrl}>Hồ sơ</a>
```

Dù framework xử lý attribute syntax, user-controlled `profileUrl` vẫn cần **protocol, host/origin, navigation và redirect policy** tùy yêu cầu. HTML escaping không biến scheme nguy hiểm thành destination được phép.

### CSS

Giá trị đưa vào `style` hoặc CSS source có CSS grammar riêng. Với một color/state do user chọn, ưu tiên enum `NORMAL/WARNING/SUCCESS` rồi map tới **trusted CSS literals**, không chấp nhận arbitrary CSS declaration strings.

## 24. Rich HTML: sanitizer phải có nguồn gốc và giới hạn rõ

Một CMS có thể cho user biên tập rich text có các thẻ `<p>`, `<strong>` và links. Vì vậy “escape mọi HTML” có thể làm mất tính năng; nhưng “render raw HTML” mà không kiểm soát lại tạo XSS.

### Phân loại content

| Content kind | Contract | Render |
| --- | --- | --- |
| PlainText | Mọi ký tự là dữ liệu | HTML text escape hoặc DOM `textContent` |
| Markdown | Cú pháp Markdown có kiểm soát | Markdown parser → HTML sanitizer → safe HTML sink |
| SanitizedHtml | HTML fragments theo allowlist/version | Safe HTML sink được review, không mutate sau sanitizer |
| TrustedTemplateSource | Source do code/quản trị có quyền phù hợp | Compile/render trong environment đã cấu hình |
| UntrustedTemplateText | Text chứa template-looking symbols | Render làm **data**; không compile |

### Pipeline cho Markdown

```text
Untrusted Markdown
    → Markdown renderer
    → HTML sanitizer với tag/attribute/URL policy
    → HTML sink
```

Nếu sanitize **raw Markdown text trước khi renderer sinh HTML**, sanitizer chưa thấy markup cuối. Nếu sanitizer chạy đúng nhưng một plugin sau đó tạo raw HTML/links mới, bảo đảm lại có thể bị phá.

### Rủi ro của “safe” là một thuộc tính di động

`SanitizedHtml` chỉ có nghĩa theo **sanitizer policy, output context và thời điểm**. Nó không nên được dùng làm `SafeJs`, `SafeCss` hoặc URL. Một value đã sanitize thành HTML fragment không cấp quyền gọi template engine hoặc tool helper.

## 25. Dynamic includes, extends, partials và template names

Không chỉ raw template source mới cần kiểm tra. Các template engines thường hỗ trợ:

```text
include "header.html"
extends "layout.html"
partial "accountCard"
loadTemplate(templateName)
```

Nếu `templateName` hoặc fragment name đến từ user input, có thể xuất hiện **arbitrary template selection**, path traversal hoặc lựa chọn một template đặc quyền khác. Tác động còn phụ thuộc loader implementation, namespace và permissions.

### Anti-pattern

```python
# Không nên dùng raw query argument như tên template file.
name = request.args["view"]
return env.get_template(name).render(context)
```

### Pattern an toàn: map business key

```python
TEMPLATE_NAMES = {
    "SUMMARY": "reports/summary.html",
    "DETAIL": "reports/detail.html",
}

def render_report(env, requested_key: str, data: dict) -> str:
    template_name = TEMPLATE_NAMES.get(requested_key)
    if template_name is None:
        raise ValueError("TEMPLATE_NOT_ALLOWED")
    return env.get_template(template_name).render(**data)
```

### Reviewer phải xác minh thêm

1. Loader có thể mở paths ngoài trusted template directory không?
2. Symlinks, path canonicalization, relative/absolute paths và Unicode normalization có làm bypass mapping không?
3. Tên template có bị decode một lần trước validation, thêm lần nữa sau đó không?
4. Template nào có thể gọi **helper quyền cao hoặc truy cập context nhạy cảm**?
5. User có thể tạo/ghi file vào loader root hay không?
6. Có dynamic includes được build từ database/imported values không?
7. Có fallback “nếu template name không tồn tại thì compile raw input” không?

**Không coi `get_template` là an toàn tuyệt đối**: nếu caller có thể đặt template mới vào loader root hoặc chọn bất kỳ file path, trust boundary vẫn có thể bị phá. Rà soát cả **quyền ghi template files**.

## 26. Translation strings và localization cũng có thể là template source

Một hệ thống nhiều ngôn ngữ có thể lấy chuỗi từ translation service:

```json
{
  "subject": "Đơn hàng của bạn",
  "body": "Xin chào {name}, đơn hàng đã được xác nhận."
}
```

Nếu dùng một formatter an toàn, translator chỉ chỉnh **message template theo grammar giới hạn**, và variables được truyền như data. Nhưng nếu application chuyển `body` vào một full-featured template engine với helpers/objects có quyền cao, người dịch hoặc bất kỳ ai kiểm soát translation data đã được cấp quyền template source.

### Khi review i18n

- Chuỗi dịch nằm trong repository có code review hay trong database/CMS có nhiều editors?
- Cho phép ICU MessageFormat/placeholder grammar hay **full engine expression language**?
- Có thể chèn raw HTML, links hoặc scripts trong translations không?
- Placeholder values có được **escape theo output context cuối** không?
- Có fallback language path dùng unescaped/raw template không?
- Nếu cùng translation string dùng cho email subject và HTML body, có phân biệt **header encoding và HTML encoding** không?
- Logs/traces có ghi raw strings gây spoofing hoặc leaked values không?

**Trường hợp hợp lệ:** một translator có quyền được thiết kế để sửa text/placeholder trong một formatter giới hạn. **Trường hợp nguy hiểm:** một string có provenance thấp trở thành template code trong process có quyền rộng mà không có policy/sandbox.

## 27. Context objects và helpers: giảm quyền của template environment

Ngay cả khi chỉ một ít templates được phép tùy biến, **objects và helpers đưa vào context** quyết định phạm vi tác động nếu template expressions được evaluate.

### Anti-pattern về context

```python
# Không cần đưa cả service container/ORM/session vào render context.
context = {
    "current_user": current_user,
    "db_session": db_session,
    "filesystem": filesystem_service,
    "admin_client": admin_service_client,
}
```

Nhiều template engines có property/method access. Nếu template source không đáng tin, context chứa đối tượng có quyền cao làm tăng đáng kể rủi ro. Ngay cả với trusted source, việc truyền object rộng cũng làm code review khó xác định dữ liệu nào đang được exposure.

### Context DTO tối thiểu

```python
context = {
    "display_name": authorized_user.display_name,
    "order_total_text": formatted_total,
    "support_url": approved_support_url,
}
```

Trong đó:

- `authorized_user` đã được lookup theo principal/tenant có quyền.
- `display_name` vẫn là plain text và phải escape khi render HTML.
- `formatted_total` là text được formatter có nguồn tin cậy tạo.
- `approved_support_url` đã qua URL scheme/origin policy.

### Helpers cần thực sự “ít quyền”

Một helper format date hoặc money có thể hợp lý. Một helper nhận arbitrary template input rồi query DB, đọc file hoặc fetch URL nên được review theo **operation authorization và network/file privilege**. Sandboxing template source có thể thất bại nếu helper cung cấp capability vượt sandbox.

## 28. Error handling, preview và “fallback to unsafe”

Rất nhiều đường nguy hiểm nằm trong nhánh **lỗi hoặc preview**, không phải trang chính:

```text
Normal render fails
    → fallback renderer
    → disable autoescape / compile raw text
    → user content becomes template source or HTML
```

### Dấu hiệu thường gặp

- “Nếu template lỗi thì gọi `render_template_string(rawMessage)` để hiển thị.”
- Preview mode bỏ sanitizer để giữ layout.
- Fallback email template gọi `|safe` cho user HTML.
- Debug endpoint cho caller chọn template source/method.
- Error page hiển thị raw exception hoặc query text qua `innerHTML`.
- Migration từ engine A sang B có đường tương thích dùng escaping policy yếu hơn.

### Nguyên tắc fail closed

Khi template compile/render hoặc sanitization thất bại, hệ thống nên **trả lỗi an toàn hoặc dùng fallback trusted literal template**, không parse lại user text thành source hay tắt escaping. Nếu có job queue, thất bại không được làm mất authorization/tenant policy khi retry.

### Test không chỉ HTTP status

Một endpoint preview có thể trả `500` nhưng đã **gửi email, đọc file, gọi helper hoặc publish event** trước khi lỗi. Negative test cần kiểm tra **side effects, process permissions và logs**, không chỉ response.

## 29. Phân tích ví dụ: một PR có lỗi ở ba ranh giới

Xét pseudo-application nhận một `displayName` và một key `layout`:

```python
# Anti-pattern: chỉ để phân tích, không triển khai.
def render_profile(request_data, env):
    layout = request_data["layout"]
    name = request_data["displayName"]
    template_name = "profiles/" + layout + ".html"
    template = env.get_template(template_name)
    return template.render(name=Markup(name))
```

### Rủi ro thứ nhất: template path selection

`layout` do caller kiểm soát, được nối vào template name. Dù Jinja loader có giới hạn traversal, user vẫn có thể chọn một **template khác trong loader namespace** mà họ không được phép chọn. Đây là **authorization/template selection policy** chứ không chỉ path traversal.

**Sửa:** dùng `layout` enum rồi map sang danh sách file tin cậy.

### Rủi ro thứ hai: Markup bypass

`Markup(name)` tuyên bố `name` là HTML được tin cậy, mặc dù nó xuất phát từ request. Nếu template đưa `name` vào HTML text, output có thể trở thành markup. Đây chủ yếu là **HTML injection/XSS**.

**Sửa:** truyền plain text `name`; để template autoescape khi render hoặc sử dụng đúng sanitizer policy nếu đây là rich HTML.

### Rủi ro thứ ba: business authorization bị bỏ qua

Ngay cả sau hai sửa đổi, `layout` hoặc user profile vẫn có thể thuộc tenant khác nếu object lookup không gắn principal/tenant. **Template safety không thay object-level authorization**.

### Bản sửa rõ quyền

```python
TEMPLATE_BY_LAYOUT = {
    "COMPACT": "profiles/compact.html",
    "FULL": "profiles/full.html",
}

def render_profile_safe(request_data, env, principal, repository):
    layout = request_data.get("layout")
    if layout not in TEMPLATE_BY_LAYOUT:
        raise ValueError("INVALID_LAYOUT")
    profile = repository.find_profile_for_principal(principal)
    if profile is None:
        raise PermissionError("PROFILE_NOT_ALLOWED")
    template = env.get_template(TEMPLATE_BY_LAYOUT[layout])
    return template.render(name=profile.display_name)
```

Đoạn này là **service-layer pseudocode**: cần triển khai `principal` và repository authorization thực. Giá trị `profile.display_name` vẫn có thể chứa dữ liệu do user nhập, nhưng nó được giữ ở **data position**.

## 30. Review comment tốt: nêu đường dữ liệu và invariant

Một comment chất lượng không chỉ viết “XSS ở dòng này” hay “SSTI nguy hiểm”. Hãy chỉ rõ **điều kiện và tác động được chứng minh**.

### Mẫu review comment cho template-source injection

> `request.body.previewTemplate` được truyền trực tiếp đến `env.from_string(...)`. Đây là đường dữ liệu chưa tin cậy đi vào **template source parser**, không phải data binding. Autoescaping sau render không ngăn engine đánh giá expressions. Hãy thay bằng template ID thuộc allowlist và truyền nội dung người dùng vào biến `preview_text`. Thêm test xác minh chuỗi literal `{{ 2 + 3 }}` không được evaluate, và kiểm tra helper/process privileges.

### Mẫu review comment cho HTML escape bypass

> `customerNote` là plain text từ đơn hàng, nhưng template dùng `|safe`. Điều này có thể tạo **HTML markup ngoài ý định** khi render vào browser/email preview. Hãy bỏ `|safe` đối với plain text, hoặc định nghĩa field `SanitizedHtml` và sanitizer policy rõ nếu cần rich HTML. Thêm E2E test kiểm tra DOM text và không có tag được tạo từ input.

### Mẫu review comment khi chưa đủ chứng cứ

> Có một lời gọi `get_template(name)` với tham số không phải literal. Hiện chưa xác định được `name` đến từ enum tin cậy hay raw request. Cần truy ngược call sites và kiểm tra loader namespace trước khi đánh giá khả năng chọn template ngoài quyền.

**Không nâng mức severity nếu chỉ có search hit.** Dùng bằng chứng source-to-sink, khả năng điều khiển, quyền engine, sản phẩm có hỗ trợ user-authored templates không và các biện pháp kiểm soát đã có.

## 31. Test SSTI bằng biểu thức vô hại: chứng minh data không bị evaluate

Không cần thử đọc file hệ thống hoặc chạy lệnh để kiểm tra ranh giới **data vs template source**. Một chuỗi giống cú pháp template nhưng chỉ tính toán vô hại đã đủ chứng minh output behavior của một data-binding path.

### Python/Jinja2 unit test

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ user_text }}</p>")  # Trusted source.

def render_user_text(text: str) -> str:
    return template.render(user_text=text)

def test_template_looking_text_remains_data():
    value = "{{ 2 + 3 }}"
    html = render_user_text(value)
    assert "<p>{{ 2 + 3 }}</p>" == html
    assert "<p>5</p>" != html

def test_markup_is_escaped():
    value = "A&B <strong>Lan</strong>"
    html = render_user_text(value)
    assert "&amp;" in html
    assert "&lt;strong&gt;" in html
    assert "<strong>" not in html
```

**Điều test chứng minh:** data được bind vào một template source literal, và Jinja2 autoescape HTML text trong fixture này.

**Điều chưa chứng minh:** mọi template được dùng đều an toàn, không có raw HTML ở component khác, service không expose privileged helpers, và browser DOM cuối cùng không bị biến đổi sau render. Cần integration/E2E cho những đường còn lại.

### Đừng chạy “probe expression” trên production

Kiểm thử expression evaluation phải chạy trong **lab/staging có quyền**. Với một engine/loader không rõ, ngay cả biểu thức tưởng vô hại cũng có thể kích hoạt behavior đặc thù. Nên ưu tiên **code review + test trên fixed trusted template path**.

## 32. Test output escaping với Handlebars và DOM

Một test renderer có thể chứng minh double vs triple braces khác nhau, nhưng **DOM cuối** mới quyết định có markup ngoài ý định hay không.

### Test Node.js

```js
import assert from "node:assert/strict";
import test from "node:test";
import Handlebars from "handlebars";

test("double braces giữ input làm escaped HTML text", () => {
  const trustedTemplate = Handlebars.compile("<p>{{name}}</p>");
  const name = 'A&B <strong>Lan</strong>';
  const html = trustedTemplate({ name });

  assert.equal(
    html,
    "<p>A&amp;B &lt;strong&gt;Lan&lt;/strong&gt;</p>"
  );
});

test("triple braces tạo raw markup: cần review", () => {
  const template = Handlebars.compile("<p>{{{name}}}</p>");
  const html = template({ name: "<strong>Lan</strong>" });

  assert.ok(html.includes("<strong>Lan</strong>"));
  // Không coi đây là test bảo mật PASS cho plain text.
});
```

Test thứ hai **phơi bày behavior của bypass**, không nên được diễn giải là một guardrail. Một CI security test thực cần **fail** khi plain-text field đi đến triple-brace source, hoặc cần fixture chứng minh sanitizer policy đã được thỏa.

### Cần kiểm tra custom helpers

Một helper có thể trả `SafeString` hoặc nối HTML fragment rồi được gọi từ template. Thêm test **helper output từ untrusted value**, không chỉ test template file; so sánh HTML source và DOM final render.

## 33. Browser E2E: phát hiện stored XSS sau template render

Một value có thể được lưu trong DB, truyền qua JSON API, render trong server template rồi sau đó được frontend hydrate/re-render. Unit test ở server không nhìn thấy **DOM mutation sau hydration**.

### Playwright test minh họa

```ts
import { test, expect } from "@playwright/test";

test("plain text được giữ là text sau reload", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/profile-test");
  const text = "A&B <strong>Lan</strong>";

  await page.locator("#display-name").fill(text);
  await page.locator("#save").click();
  await expect(page.locator("#save-status")).toHaveText("Đã lưu");

  await page.reload();
  const profile = page.locator("#profile-name");
  await expect(profile).toHaveText(text);
  await expect(profile.locator("strong")).toHaveCount(0);
});
```

Đây là test **minh họa theo fixtures**: URL và element IDs cần tồn tại trong test application. Nếu content chính thức là rich HTML, expected DOM khác: sanitizer phải giữ allowed tags nhưng loại elements/attributes ngoài policy. Không dùng payload có tác dụng lấy token hoặc gửi dữ liệu ra ngoài để chứng minh XSS.

### Những assertion phải bổ sung theo threat model

- Không có new DOM elements/event handlers do plain text tạo.
- Không có network/tool/file side effects ngoài test baseline.
- HTML từ Markdown/rich editor vẫn tuân thủ sanitizer sau rendering.
- Nội dung được render đúng qua SSR và sau client hydration.
- `href`/`src` cuối cùng thuộc URL scheme/origin được duyệt.
- Giá trị trong JSON/DB vẫn là **plain logical data**, không bị lưu HTML-escaped sớm.

## 34. Negative tests: compile sink, unknown template ID và fail closed

Một số test chỉ cần fake engine/repository để chứng minh code **không gọi compile** với untrusted source:

```js
import assert from "node:assert/strict";
import test from "node:test";

const TEMPLATE_MAP = Object.freeze({
  CONFIRMATION: "emails/confirmation.html",
  RECEIPT: "emails/receipt.html",
});

function renderNotification(engine, key, data) {
  if (!Object.hasOwn(TEMPLATE_MAP, key)) {
    throw new Error("TEMPLATE_NOT_ALLOWED");
  }
  return engine.renderTrustedFile(TEMPLATE_MAP[key], data);
}

test("reject key ngoài danh sách, không gọi template engine", () => {
  const calls = [];
  const engine = {
    renderTrustedFile: (...args) => calls.push(args),
  };
  for (const key of [
    "admin-console", "../other.html", "unknown", "",
  ]) {
    assert.throws(
      () => renderNotification(engine, key, { name: "Lan" }),
      /TEMPLATE_NOT_ALLOWED/
    );
  }
  assert.equal(calls.length, 0);
});

test("valid key chỉ chọn file tin cậy", () => {
  const calls = [];
  const engine = {
    renderTrustedFile: (name, data) => calls.push({ name, data }),
  };
  renderNotification(engine, "CONFIRMATION", { name: "Lan" });
  assert.deepEqual(calls, [{
    name: "emails/confirmation.html",
    data: { name: "Lan" },
  }]);
});
```

### Không dừng ở unit spy

Fake engine không chứng minh template loader thật bị giới hạn root hoặc filesystem permissions đúng. Cần integration test **với loader thực trên fixture directory**, và kiểm tra không mở file/template ngoài allowlist/loader root.

### Fail-closed test

```text
Given: template loader báo missing template.
When: renderNotification được gọi.
Then: không compile raw user data làm fallback,
      không tắt escaping để render “tạm”,
      không gửi email hoặc publish event nửa chừng,
      trả error code ổn định và log metadata đã redacted.
```

Kết quả HTTP `500` có thể đúng là failure về availability, nhưng không được có **privileged side effects** do fallback hoặc retry.

## 35. Static analysis và rules tự động: dùng để tìm đường cần review

**SAST/taint analysis** giúp tìm dữ liệu chưa tin cậy đến các compile/raw HTML sinks. Nhưng một grep hoặc một rule đơn giản thường không biết **provenance, permissions và output context**; nó là công cụ tạo danh sách ứng viên để người review xác nhận.

### Những quy tắc có giá trị

| Loại rule | Source | Sink/behavior |
| --- | --- | --- |
| SSTI | HTTP/queue/CMS user-authored text | Runtime template source compile |
| Stored SSTI | DB field có thể do user viết | Worker/notification template compiler |
| Template selection | Raw request/CMS field | get/load template path/name |
| XSS | Untrusted plain text | Raw HTML/DOM sink, escaping bypass |
| Untrusted content marked safe | User/third-party input | `SafeString`/`Markup`/`mark_safe`/`template.HTML` |
| Dangerous helpers | User-authored source | Template environment có file/DB/network helpers |
| Fallback path | Parser/sanitizer error | Lenient render/disable escape/compile raw text |

### Ví dụ một Semgrep-style rule rất hẹp

```yaml
rules:
  - id: flask-request-into-render-template-string-direct
    languages: [python]
    severity: WARNING
    message: "Review template source tainted by request."
    patterns:
      - pattern: render_template_string(request.args[$KEY])
```

Đây chỉ là **rule minh họa cho direct one-hop source**, có thể bỏ sót biến trung gian, aliases, request JSON, database field, wrapper hoặc một call tới `Environment.from_string`. Trước khi dùng trong CI, validate rule theo **Semgrep version và syntax thực**, bổ sung **taint-mode** phù hợp, test fixtures và kiểm soát false positives.

### Tại sao không dùng regex quét tất cả input làm “SQL/template dangerous”?

Một chuỗi chứa `{{` hoặc `<` có thể chỉ là nội dung bài viết. Một sanitizer helper được gọi không tự chứng minh output an toàn; một `from_string` với trusted constant không tự là SSTI. **Phải lần theo cả source trust và sink semantics**.

### Các bước tích hợp SAST hợp lý

1. Xây inventory template engines, versions, wrappers và loader configurations.
2. Tạo high-confidence rules cho **direct taint-to-compile** và raw HTML bypass.
3. Bổ sung các wrappers/indirect flows quan trọng theo codebase.
4. Gắn rule owner, CWE nếu phù hợp, guidance sửa và test.
5. Triager xác nhận **reachability, data provenance và quyền**.
6. Không tự coi “SAST 0 findings” là bằng chứng không có SSTI/XSS.
7. Khi phát hiện một issue mới, bổ sung rule hoặc regression test theo **root cause**.

## 36. Ma trận code review/test để phát hiện unsafe template

Mỗi dòng là một **đường cần đánh giá**, không phải “payload phải làm server crash”. Kỳ vọng phụ thuộc content kind, caller và output sink.

| Đường dữ liệu/hành vi | Dấu hiệu đáng tìm | Expected invariant |
| --- | --- | --- |
| HTTP body → template source | `from_string(rawBody)` | User text không compile thành source |
| Query parameter → template source | `render_template_string(...)` | Fixed template source hoặc policy sandbox được thiết kế |
| CMS text → background renderer | Dynamic compile từ DB | Stored plain text không được nâng thành template code |
| Queue event → template renderer | Internal message chứa template | Producer authority rõ, source không tự trusted |
| Translation string → expression engine | Dùng full template language | Grammar/authoring permissions được giới hạn |
| User input → template name | `get_template(input)` | Enum → trusted filename mapping |
| User input → partial/include | Dynamic partial choice | Chỉ chọn trusted fragments |
| User-writable template directory | Loader có quyền đọc file do user tạo | Loader root và quyền ghi được cách ly |
| Template inheritance | User có thể chọn extends target | Target theo allowlist |
| Jinja2 plain text | `{{ value }}` | Escape đúng context |
| Jinja2 safe filter | `{{ value|safe }}` | Không bypass cho untrusted plain text |
| Jinja2 custom Markup | `Markup(raw)` | Chỉ trusted/sanitized HTML theo policy |
| Django safe filter | `{{ value|safe }}` | Không có raw untrusted markup |
| Django `mark_safe` | Markup từ raw concat | Dùng escaping/sanitizer phù hợp |
| Django autoescape off | Disabled block | Có lý do, data vẫn an toàn ở sink |
| Twig raw | `{{ value|raw }}` | SanitizedHtml provenance nếu raw |
| Twig autoescape disabled | Config/block | Không mở rộng trên untrusted data |
| Handlebars double braces | `{{value}}` | Escape HTML output phù hợp |
| Handlebars triple braces | `{{{value}}}` | Không dùng cho plain text |
| Handlebars SafeString | Helper đánh dấu safe | Không bọc raw user input |
| EJS escaped | `<%= value %>` | Giữ text như data |
| EJS raw | `<%- value %>` | Có rich HTML sanitizer policy |
| Pug raw interpolation | `!= value` | Có lý do và sanitizer |
| Thymeleaf escaped | `th:text` | Plain text được escape |
| Thymeleaf unescaped | `th:utext` | Không nhận plain user HTML |
| FreeMarker output | Output format/autoescape | Config tương thích HTML context |
| FreeMarker no-escape | `?no_esc` | Không bypass text chưa tin cậy |
| Velocity dynamic eval | Evaluate string from data | Untrusted data không thành source |
| Go html/template | `Execute(data)` | Trusted source, contextual escape |
| Go text/template → HTML | Không HTML escaping | Chọn `html/template` hoặc encode đúng |
| Go safe typed wrapper | `template.HTML(raw)` | Không cast raw input thành trusted |
| React JSX text | `{value}` | Không tạo markup |
| React raw HTML | `dangerouslySetInnerHTML` | SanitizedHtml theo policy |
| Vue interpolation | `{{ value }}` | Text interpolation |
| Vue v-html | `v-html` | Không raw plain text |
| Angular bypass | `bypassSecurityTrustHtml` | Không tự coi API này là sanitizer |
| Angular [innerHTML] | Raw rich HTML binding | Kiểm tra framework sanitizer/bypass |
| Svelte text | `{value}` | Text binding đúng |
| Svelte raw HTML | `{@html value}` | Sanitizer policy |
| HTML script context | JSON bootstrapped trong script | HTML-script-safe serializer hoặc JSON API |
| URL attribute | User-supplied `href` | Scheme/origin policy ngoài HTML escaping |
| CSS style | Raw `style` string | Property/value allowlists |
| Markdown → HTML | Sanitizer trước renderer | Sanitize HTML cuối trước sink |
| Rich HTML transform | Plugin thêm markup sau sanitizer | Không mutate ngoài policy |
| Template helper | Helper có DB/file/network access | Capability/operation authorization |
| Error fallback | Compile raw on exception | Fail closed, không nới quyền |
| Template preview | Admin-only helper exposed public | Function-level authorization |
| Cross-tenant render | Tên template và object ID đều hợp lệ | Object/tenant authorization vẫn đúng |
| Debug output | Raw exception/log message trong HTML | Text binding, redaction |
| CSP enabled | Team bỏ escaping vì có CSP | CSP là defense in depth, không thay encode |
| Dependency upgrade | Escape behavior khác version | Regression test với runtime thật |
| URL/path decoding | Tên template normalize sau check | Check canonical target trước use |
| Workflow async | Render event lặp/từ DLQ | Consumer schema/authz và idempotency |

### Ba cách đo khác nhau

**Source/data separation:** template source do code sở hữu, value không bị compile; test bằng canary expression vô hại và call graph.

**Output sink safety:** HTML/DOM không có markup ngoài policy; test browser DOM, sanitizer output và URL destinations thực.

**Authorization/resource scope:** template helper và loader không đọc/ghi tài nguyên ngoài quyền; test object/tenant fixtures và side effects.

**Không dùng một expected status chung.** Một ghi chú chứa `{{ 2 + 3 }}` có thể là văn bản hoàn toàn hợp lệ và phải render nguyên như dữ liệu; một template ID ngoài enum thì cần reject. Bản chất của lỗi là **sai vai trò interpreter**, không phải ký tự tự nó nguy hiểm.

## 37. Tình huống review: từ dấu hiệu đến kết luận có bằng chứng

### Tình huống A — Flask preview compile request string

Một controller nhận `body.template` từ khách hàng rồi gọi `render_template_string` để tạo bản xem trước. HTML autoescape đang bật.

**Phân tích:** Đây là đường **user-controlled template source → server-side evaluator**, dù output được escape. Sửa bằng trusted preview template với biến `preview_text`; nếu user-defined template là tính năng cốt lõi thì cần policy/sandbox riêng. Unit test với canary expression vô hại và kiểm tra helper capabilities.

### Tình huống B — Jinja2 template cố định, value chứa `{{ }}`

`env.from_string("<p>{{ name }}</p>")` nhận source literal do code sở hữu; `name` là string từ API chứa `{{ 2 + 3 }}`.

**Phân tích:** Không tự kết luận SSTI chỉ vì dấu `{{ }}` xuất hiện trong data. Test rằng engine **không evaluate nội dung của `name`**, và HTML escaping theo output context đúng. Trong ví dụ, source template được hardcode.

### Tình huống C — User bio được đánh dấu `|safe`

Ứng dụng Jinja2 đã bật autoescape; một developer thêm `|safe` vì tên người dùng có dấu `&` bị hiển thị sai.

**Phân tích:** Root cause có thể là **encoding sớm/double encoding** hoặc hiểu sai dữ liệu, không phải cần tắt autoescape. Với plain bio, bỏ `|safe`, lưu giá trị logic, escape khi render. Test browser DOM sau reload.

### Tình huống D — Django admin dùng `mark_safe` cho label

Một admin list display helper nối user-supplied name vào HTML rồi gọi `mark_safe`.

**Phân tích:** `mark_safe` là cam kết HTML an toàn, không sanitize chuỗi. Dùng `format_html` với trusted markup literal và giá trị được escape; test admin page bằng data giả chứa markup-looking text.

### Tình huống E — Handlebars dùng triple braces

Template hiển thị `{{{comment}}}` vì UI muốn giữ xuống dòng trong comment.

**Phân tích:** Xuống dòng trong plain text không cần raw HTML. Dùng double braces và CSS `white-space: pre-wrap` hoặc renderer text node phù hợp. Triple braces có thể làm HTML injection; test DOM không thêm element từ comment.

### Tình huống F — Angular gọi bypass để tránh bị sanitizer cắt thẻ

Một component đặt HTML từ CMS vào `bypassSecurityTrustHtml` và đưa vào `[innerHTML]`, nhưng CMS có contributor role không phải người quản trị source.

**Phân tích:** Bypass đã nâng dữ liệu thành trusted HTML. Xác định content owner, sanitizer policy và DOM sinks. Đừng dùng API bypass làm “sửa lỗi sanitizer”.

### Tình huống G — React text binding nhưng link tùy ý

`<p>{displayName}</p>` an toàn theo text context, song component còn dùng `<a href={profileUrl}>` với `profileUrl` do user kiểm soát.

**Phân tích:** Không có SSTI ở text binding, nhưng URL có **scheme/destination semantics** riêng. Dùng URL parser và allowlist policy; HTML escaping không thay URL authorization.

### Tình huống H — Twig `|raw` trong email

Email service render `customer_note|raw`; source event đến từ service nội bộ qua mTLS.

**Phân tích:** mTLS chứng minh peer, không làm end-user text thành trusted HTML. Giữ note là plain text, bỏ raw hoặc dùng sanitizer nếu business yêu cầu rich HTML. Test email HTML preview.

### Tình huống I — Loader chọn template theo `?view=...`

Controller nối raw query parameter vào `reports/{view}.html`, sau đó gọi loader. Không có dấu hiệu compile-from-string.

**Phân tích:** Đây là **template selection/path policy risk**, có thể chọn template ngoài quyền ngay cả khi loader chặn traversal. Dùng enum→trusted mapping; test names ngoài allowlist và loader permissions.

### Tình huống J — Template helper có DB admin client

Một hệ thống cho phép editor viết limited templates nhưng context đưa toàn bộ service container có DB admin và filesystem clients.

**Phân tích:** Template source có khả năng evaluate helpers hoặc object methods và quyền mở rộng quá mức. Đưa **plain DTO**, giảm helper set, sandbox thực, tách worker ít quyền và test không có file/network/DB side effects ngoài policy.

### Tình huống K — Markdown được sanitize trước khi render

CMS dùng regex/sanitizer trên raw Markdown text, rồi Markdown renderer phát sinh HTML được chèn qua `innerHTML`.

**Phân tích:** Sanitizer chưa thấy HTML cuối. Cần **Markdown parse → HTML sanitizer → safe HTML sink** và không mutate markup sau sanitize; test final DOM.

### Tình huống L — Template được tạo bởi AI

LLM sinh HTML/template code để làm email; worker compile output vào một template engine có custom helpers.

**Phân tích:** Model output là data có provenance không đáng tin, dù JSON đúng schema. Không auto-compile unrestricted source; ưu tiên trusted templates + structured content fields. Nếu user-generated templates là yêu cầu, dùng authoring permissions/sandbox và policy.

### Tình huống M — User-supplied string qua database

User ghi `messageBody` vào DB; sau một ngày, worker đọc record và chạy `Template(messageBody)`.

**Phân tích:** Đây là **second-order template injection surface**. Lần nhập ban đầu có thể hợp lệ nhưng downstream nâng content thành source. Sửa tại **worker sink** và data contract; không “sanitize SQL” lúc lưu.

### Tình huống N — Test chỉ kiểm tra không có `alert()`

Một test HTML injection kiểm tra popup không xuất hiện, rồi kết luận an toàn.

**Phân tích:** Script không cần popup để có side effects. Dùng browser DOM/event spies trong fixture, test markup policy, navigation và network calls; tránh payload trích xuất dữ liệu thực.

### Tình huống O — Localized string trở thành template code

Translations được chỉnh trên một bảng điều khiển nội bộ; ứng dụng đưa translation text vào full template evaluator vì muốn hỗ trợ biến `{name}`.

**Phân tích:** Quyền chỉnh translation đã thành quyền viết template code. Dùng message formatter grammar hẹp, placeholders như data và quyền publish/review riêng. Test translator không thể gọi helpers ngoài mục tiêu.

### Tình huống P — Autoescape chỉ bật cho file `.html`

Một service dùng custom extension `.email`, Jinja environment bật autoescaping theo suffix nhưng không bao gồm extension đó; template output là HTML email.

**Phân tích:** Chức năng đã render HTML nhưng autoescape policy có thể không áp dụng. Cấu hình explicit template output format/autoescape và test bằng **template filename thực**, không chỉ unit test một template `.html`.

### Tình huống Q — Fallback compile raw text khi template thiếu

Khi template ID không có trong loader, code thử `from_string(request.body)` để đảm bảo tính năng preview vẫn hoạt động.

**Phân tích:** Một lỗi resource lookup đã mở đường cho untrusted source compilation. Chuyển sang error code hoặc trusted fallback literal; test fail-closed và no side effects khi loader error.

### Tình huống R — Security filter được khai báo là “safe HTML”

Một helper tự tạo HTML bằng string concatenation rồi trả `SafeString`. Unit tests chỉ assert string có `<span>`.

**Phân tích:** Các values được đưa vào markup có thể không được encode. Test raw user text như data, dùng trusted markup + escaped values, và browser DOM integration. `SafeString` không phải sanitizer.

### Tình huống S — Template renderer không có lỗi nhưng đọc sai tenant

Service render PDF bằng trusted template, song data model được lấy theo `orderId` raw client mà không kiểm tra principal/tenant.

**Phân tích:** Đây là **object authorization failure**, không phải SSTI/XSS. Security review phải đánh giá **tác động của data context** trước template render. Test hai tenants với records tồn tại và DB/outbox state.

### Tình huống T — Đổi từ Go `html/template` sang `text/template`

Developer chuyển package để dùng template tiện hơn trong HTML email, nhưng không thay đổi tests.

**Phân tích:** `text/template` không cung cấp contextual HTML autoescaping. Review tất cả data outputs, đổi lại `html/template` cho HTML hoặc dùng encoder phù hợp theo sink. Thêm regression test trên output HTML.

### Tình huống U — Runtime template engine bị nâng version

Sau một engine upgrade, helper resolution/escaping/sandbox defaults thay đổi, nhưng nhóm chỉ chạy unit tests cho business logic.

**Phân tích:** Version change là dịp cần **template security regression**, kiểm tra loader permissions, safe wrappers, output encodings, rich HTML policy và exposed helpers. Không suy an toàn từ việc template vẫn render đúng layout.

### Tình huống V — Reviewer chỉ tìm từ khóa `eval`

Một static analyzer không thấy `eval` nên báo không có template execution. Thực tế có wrapper `mailComposer.compileSource(userText)`.

**Phân tích:** Tìm **sink APIs và wrappers của runtime template engine**, dựng source-to-sink flow. Không coi scanner sạch là bằng chứng không có vấn đề.

## 38. Ưu tiên phát hiện: reachability, quyền và mức tác động

Severity không nên dựa đơn thuần trên một token như `|safe` hoặc `from_string`. Cần phân tích **khả năng input đạt sink** và **điều engine/helper có quyền làm**.

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Ai kiểm soát source? | Public user, contributor, admin hay chỉ code deploy? |
| Source có thực sự được compile? | Có thể chỉ được lưu hiển thị như text |
| Engine có capability nào? | Expression/property/helper access; network/file/DB? |
| Sandbox có thật sự cô lập? | “Sandbox mode” không thay process/container permission policy |
| Output có đến browser của người khác? | Stored XSS khác reflected display trong sandbox |
| Có authentication/authorization nào? | User thường có thể chạm admin template không? |
| Có dữ liệu nhạy cảm trong context? | Secrets/internal service objects không nên expose |
| Có side effects được chứng minh? | File/network/DB effects hay chỉ khả năng lý thuyết |
| Có defense-in-depth nào? | CSP, Trusted Types, least privilege, monitoring và sandbox giảm/không giảm tác động ra sao |

### Một khung ghi nhận phát hiện

```text
Finding ID: TEMPLATE-REVIEW-001
Source: request.body.preview
Transform: trim + DB save + queue read
Sink: EmailWorker.compileTemplateFromString
Trust: end-user-controlled plain text
Output: HTML email + browser preview
Security issue: data controls template source
Actual impact: unverified; engine helper access under review
Recommended change: template ID allowlist + data binding
Test: canary expression as literal data; no helper/DB side effect
Owner: email-rendering team
```

Không khẳng định **remote code execution** chỉ vì có SSTI-looking syntax. Nếu người dùng được phép viết template code có quyền theo hợp đồng, issue có thể liên quan **isolation, delegated permissions hoặc resource limits** chứ không đơn giản “bỏ hết editor”. Phân loại theo quyền thực và threat model.

### Đánh giá confidence

**Confirmed:** đã có đường từ untrusted source đến parser/raw sink và không có guard cần thiết, hoặc test chứng minh unauthorized behavior.

**Suspected:** API nguy cơ có tham số nguồn chưa biết, dynamic template name chưa xác minh hoặc safe HTML wrapper có provenance mơ hồ.

**False positive/accepted by design:** source chỉ là trusted literal đã review, hoặc user-defined templates nằm trong sandbox/approval/capability contract đáp ứng yêu cầu.

Ghi rõ các **assumptions chưa xác minh** để người tiếp theo kiểm tra, không tăng severity bằng suy đoán về framework.

## 39. Checklist code review — Find unsafe template

### A. Source, provenance và template authorship

1. Có biết **template source được tạo bởi ai** và ai có quyền thay đổi nó không?
2. Có xác định mọi nguồn untrusted text: HTTP, queue, webhook, DB, CMS, translation và AI output không?
3. Có trace qua **stored data, jobs và services** để tìm second-order template injection không?
4. Có dynamic `from_string`/`Template(raw)`/`render_template_string` hoặc wrapper tương tự không?
5. Với mọi runtime compile sink, source có thuộc **trusted literal/repository/approved template** không?
6. Nếu user-authored templates là tính năng chính thức, có **threat model, sandbox, resource budgets và author permissions** không?
7. Có ngăn input tự chọn arbitrary parser/expression/helper language không?
8. Có tránh nhầm “dữ liệu đã qua JSON/DB/internal API” với “template source trusted” không?
9. Có xác định việc compile/rerender source xảy ra trước/sau sanitization không?

### B. Template name, loader và file resolution

10. Caller có chọn `get_template`/`render`/`include`/`extends` path bằng raw string không?
11. Có enum → **trusted template name mapping** thay string concat không?
12. Loader root, symlinks, relative paths và quyền ghi thư mục có được kiểm soát không?
13. Có template “đặc quyền” nào nằm cùng loader namespace với template public không?
14. Có kiểm tra **decoded/canonical template name** trước sử dụng không?
15. Các fragment/partials và inheritance target có bị giới hạn theo business operation không?
16. Nếu loader báo thiếu template, có từ chối thay vì compile raw input làm fallback không?

### C. Output escaping, rich text và DOM

17. HTML templates có bật **autoescaping đúng extension/output context** không?
18. Có code tắt autoescape hoặc dùng `|safe`, `|raw`, `?no_esc`, `mark_safe`, `th:utext` không?
19. Với mỗi escape bypass, có bằng chứng **content là SanitizedHtml cho policy/context cụ thể** không?
20. Custom helpers/filters trả `Markup`/`SafeString`/`template.HTML` có được review không?
21. Data plain text có được lưu ở dạng logical value thay vì HTML-encode sớm không?
22. Rich text Markdown có được render → sanitize HTML → dùng HTML sink không?
23. Có transformations/plugin nào tạo HTML **sau sanitizer** không?
24. Browser DOM có `innerHTML`, `outerHTML`, `insertAdjacentHTML` với untrusted text không?
25. React `dangerouslySetInnerHTML`, Vue `v-html`, Svelte `{@html}` và Angular bypass calls có guard hợp lệ không?
26. HTML attribute values có được quote/escape đúng context, không dùng unquoted interpolation không?
27. URL `href`/`src` có scheme/origin/host policy ngoài HTML escaping không?
28. JavaScript trong `<script>` có dùng JSON API hoặc HTML-script-safe serialization thay raw interpolation không?
29. CSS values có typed properties/allowlists, không arbitrary `style` source không?
30. Email body, subject/header, CSV và log output có encoding/quoting policy riêng không?
31. Content Security Policy/Trusted Types có được dùng như **defense in depth**, không thay safe sinks không?

### D. Framework và extension capabilities

32. Jinja2/Flask có review `render_template_string`, `Environment.from_string` và `autoescape` settings không?
33. Django có review `mark_safe`, `safe` filter, custom tags/admin display không?
34. Twig có review `raw`, autoescape config, dynamic loaders/extensions không?
35. Handlebars có review triple braces, `SafeString` và helper registrations không?
36. EJS/Pug có kiểm tra escaped vs unescaped output và runtime source compilation không?
37. Thymeleaf/FreeMarker/Velocity có kiểm tra raw output và expression-source APIs không?
38. Go có dùng `html/template` cho HTML; cast safe typed values có được giới hạn không?
39. Template context có tránh expose ORM sessions, service containers, filesystem và admin clients không?
40. Có chính sách rõ cho custom functions, object property access, recursion/imports và includes không?
41. Nếu engine có sandbox, có test đúng engine/version và process/file/network isolation không?

### E. Authorization và error handling

42. User có được chọn template chỉ trong **những operations được phân quyền** không?
43. Data model được load theo **principal, tenant và object authority** trước render không?
44. Admin/editor/translator có quyền khác nhau đối với template source và rich HTML content không?
45. Render helper có business authorization tại **DB/network/file/tool boundary** không?
46. Error/preview/debug paths có dùng cùng security contract và không tự tắt escaping không?
47. Queue retry, DLQ replay và webhook consumers có validate provenance/version và không compile raw event content không?
48. Template render fail có thể đã phát email, ghi DB hoặc gọi external service trước rollback không?
49. Logs/traces có tránh ghi raw template source/secret context và log viewer có output encoding không?

### F. Testing và phát hành

50. Có unit tests chứng minh `{{ 2 + 3 }}` trong plain text **không bị evaluate** không?
51. Có tests cho unknown template IDs, dynamic partials và loader root/path policy không?
52. Có tests cho escape bypass với untrusted HTML-looking text ở output không?
53. Có browser E2E kiểm tra **DOM sau hydration**, không chỉ HTML source không?
54. Có tests cho custom filters/helpers, especially `SafeString`/`Markup` wrappers không?
55. Có negative tests kiểm tra **no filesystem, DB, network hoặc tool side effects** không?
56. Có test hai tenants để xác minh data model không lộ cross-tenant information không?
57. Có test fallback khi template missing, sanitizer fail hoặc engine exception không?
58. Có test rich HTML/Markdown sau tất cả transformations và với URL policy không?
59. Có chạy lại regression khi nâng template engine, sanitizer, ORM hoặc browser runtime không?
60. SAST/search rules có fixtures, owner và follow-up trace thay vì tự coi zero findings là sạch không?
61. Test harness có dùng sandbox/fixtures giả, không production secrets hoặc destructive payloads không?
62. Có phân biệt **PASS, FAIL, INCONCLUSIVE, SKIPPED** và kiểm tra test discovery không?
63. Issue/report có ghi source, sink, trust, severity confidence, fix và regression test không?
64. Có review lại mọi call site của helper/wrapper sau khi sửa, không chỉ đúng endpoint ban đầu không?

### Self-check trước khi approve PR

```text
[ ] Tôi biết argument nào là template source, name và model data.
[ ] Template source/loader choices có quyền và allowlist rõ.
[ ] Plain text không được compile hoặc đánh dấu raw/safe.
[ ] Autoescape đúng cho HTML context; nested JS/URL/CSS được xử lý riêng.
[ ] Rich HTML có sanitizer policy, không mutate nguy hiểm sau sanitize.
[ ] Helpers/context không cấp quyền vượt nhu cầu.
[ ] Không có fallback tắt escaping khi lỗi.
[ ] Regression tests kiểm tra sink và side effects thật.
[ ] Tôi không kết luận SSTI chỉ từ một từ khóa hay ký hiệu {{ }}.
```

## 40. Quy trình sửa và kiểm chứng một phát hiện unsafe template

### Bước 1 — Chốt hợp đồng dữ liệu và người có quyền

Xác định field là **PlainText, Markdown, SanitizedHtml, template ID hay TrustedTemplateSource**. Phải có lý do nghiệp vụ để một user/contributor được **định nghĩa source**; quyền viết plain text không mặc nhiên là quyền viết template code.

### Bước 2 — Chuyển dynamic compilation thành trusted selection

Nếu ứng dụng chỉ cần vài mẫu email/trang báo cáo, thay `render(rawTemplate)` bằng:

```text
client choice: "RECEIPT"
    → validated enum
    → code map: "emails/receipt.html"
    → trusted loader
    → render variables as plain data
```

Nếu người dùng thực sự cần thiết kế template, dùng **restricted grammar, validator/sandbox, permissions và quotas** thay vì chạy unrestricted template language trong main app process.

### Bước 3 — Bỏ output escape bypass không cần thiết

Thay `|safe`/`mark_safe`/triple braces/raw HTML directives ở **plain text fields** bằng autoescape hoặc text binding. Đừng “sửa double encoding” bằng cách tắt autoescaping globally; truy nguồn vì sao database đang chứa HTML entities sớm.

### Bước 4 — Định nghĩa pipeline riêng cho rich content

```text
Untrusted Markdown/structured rich text
    ↓ renderer/parser theo format
HTML sanitizer theo allowed tags/attributes/URL schemes
    ↓ content được gắn provenance/policy version
Reviewed HTML sink
    ↓ không có unsafe post-sanitizer transform
Final DOM kiểm tra bằng E2E
```

Không xem HTML sanitizer là “đã an toàn cho JavaScript source, CSS, URL, SQL hoặc template compiler”.

### Bước 5 — Thu hẹp engine context/permissions

Truyền các DTO có dữ liệu cần hiển thị, không expose repository/session/service container. Với user-authored templates, ưu tiên renderer process ít quyền, giới hạn network/filesystem/CPU/memory, helper allowlist và output destinations.

### Bước 6 — Bổ sung tests đúng boundary

```text
Unit:
  trusted template ID selection
  plain text canary expression remains literal
  unsafe raw wrappers do not receive user values

Integration:
  real template loader/environment settings
  render with proper output format/autoescape
  no privileged helper/DB/file side effect

Browser E2E:
  DOM after reload/hydration
  no unintended elements/events
  URL destination policy and rich HTML sanitizer

Negative:
  unknown template ID
  template missing / sanitizer failure
  stored user-authored text / queue replay
  cross-tenant resource access
```

### Bước 7 — Phát hành có theo dõi

Trước khi rollout, kiểm tra code paths cũ, batch workers, scheduled notifications, caching và template migration. Theo dõi render failures, rejected template IDs, authorization denies và error volume **không ghi raw template source hoặc secrets** vào logs. Đánh giá UI/format regression cho rich text được phép; không tự tắt guards chỉ vì giao diện bị khác.

### Bước 8 — Đóng phát hiện có bằng chứng

Một issue chỉ nên đóng khi có:

- **Source-to-sink flow mới:** untrusted text chỉ là data; template source và names do trusted contract sở hữu.
- **Output safety:** autoescape/sanitizer đúng context, DOM test pass.
- **Authorization:** user/tenant/resource và helper capabilities đúng phạm vi.
- **Negative regression:** canary, unknown IDs, error fallback, stored data và side effects được đo.
- **Review evidence:** code change, test references, engine/config versions và các assumptions còn lại.

Nếu cần giữ một ngoại lệ raw HTML, ghi rõ **why, owner, policy version, sanitizer boundary và regression test**, không để ngoại lệ biến thành thói quen cho mọi field.

## 41. Tổng kết

**Find unsafe template** trong code review không chỉ là tìm `render_template_string` hoặc `{{{value}}}`. Đây là quá trình bảo đảm **template source, template selection và model data có ranh giới tin cậy rõ**, còn mọi đầu ra đều được diễn giải an toàn bởi **parser cuối cùng**.

Những nguyên tắc quan trọng nhất:

1. **Phân biệt SSTI và XSS:** SSTI là untrusted data được compile/evaluate như template source; XSS/HTML injection thường xuất hiện khi plain text bị đưa thành markup ở browser hoặc email preview.
2. **Autoescape không chống SSTI:** template expressions có thể chạy trước bước HTML output encoding. Bảo vệ source/data boundary tại chỗ compile.
3. **Không cho user chọn arbitrary source/path:** dùng fixed templates, business enums và trusted loader mapping; quản lý quyền ghi templates.
4. **Bỏ “safe” wrappers cho plain text:** `|safe`, `mark_safe`, `SafeString`, `template.HTML`, `v-html`, `{@html}` và những cơ chế tương tự chỉ phù hợp khi có **content provenance và sanitizer policy** rõ.
5. **Mỗi output context có cơ chế riêng:** HTML text/attributes, JavaScript, URLs, CSS, JSON, headers và CSV không dùng chung một encoder.
6. **Rà soát cả stored/async paths:** user data trong DB, CMS, translation service, queue hoặc AI output vẫn có thể tạo SSTI/XSS nếu worker parse như source.
7. **Giới hạn template capabilities:** context objects, helpers, file/network/DB privileges và sandbox cần phù hợp với người được quyền tác giả template.
8. **Đánh giá từ bằng chứng:** source control, sink reachability, quyền thực, output/side effects, lỗi và fallback; không chỉ search một token.
9. **Sửa tại ranh giới và kiểm thử tại sink:** code-owned template IDs, data binding, contextual escaping, sanitizer cho rich HTML, browser E2E và negative tests về quyền.

**Ghi nhớ:** *Một giá trị chứa cú pháp giống template vẫn chỉ là dữ liệu nếu được truyền qua data binding; một giá trị không có ký tự đặc biệt vẫn có thể nguy hiểm nếu nó được cấp quyền chọn template source, helper hoặc tài nguyên ngoài phạm vi.* Reviewer cần lần theo **ai kiểm soát source, parser nào đọc nó và side effect nào có thể xảy ra** để phát hiện và sửa unsafe template bền vững.
