# Template test

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **template source** (cú pháp mẫu do người phát triển kiểm soát) và **template data** (giá trị có thể đến từ form, API, database, queue, đối tác hoặc mô hình AI); giải thích vì sao trộn hai vai trò này tạo nguy cơ **server-side template injection (SSTI)** hoặc client-side template injection.
- Thiết kế **template test** kiểm tra dữ liệu không tin cậy được render như văn bản, không được phân tích lần nữa thành biểu thức, helper, partial hoặc lệnh của template engine.
- Kiểm **autoescaping và contextual output encoding** ở HTML text, quoted HTML attribute, URL-bearing attribute và các ngữ cảnh lồng nhau như JavaScript/CSS; tránh suy rằng escaping ngăn mọi dạng template injection.
- Viết unit/integration tests minh họa với **Python Jinja2/Flask**, **JavaScript Handlebars**, HTML/DOM và template loaders có cấu hình rõ.
- Phát hiện các lỗi từ **dynamic template compilation**, raw/unescaped blocks, include/partial name do client chọn, helper/filter gọi backend API, nested templates và render nhiều lần.
- Kiểm thử biểu thức vô hại, Unicode, markup-looking text, delimiter strings, unknown helper names, dữ liệu dài và các trường hợp không hợp lệ mà **không cần payload khai thác**.
- Xác minh cả **rendered output, DOM structure, side effects và quyền**: việc hiển thị đúng không đủ nếu template helper đã đọc file, truy vấn database hoặc gọi mạng.
- Phân biệt bảo vệ template với parameterized SQL/NoSQL, OS command safe APIs, authorization, CSP và sandbox/resource isolation.
- Xây test matrix, data fixtures, kiểm lỗi và triển khai CI có giới hạn tài nguyên, kèm checklist review.

Bài thuộc chương **Testing** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành câu lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, với các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Phạm vi ở đây là **các đường dữ liệu đi qua template engine và renderer**, tập trung tạo bằng chứng rằng dữ liệu không được nâng thành cú pháp hoặc quyền thực thi. Không có ghi chú bổ sung cho bài.

## 1. “Template test” đang kiểm điều gì?

Một trang chào mừng có template do ứng dụng định nghĩa:

~~~html
<h1>Xin chào, {{ display_name }}</h1>
~~~

Trong hệ thống có engine Jinja2, một giá trị người dùng cung cấp có thể là:

~~~text
Bạn mới! {{ 7 * 7 }}
~~~

Hai cách triển khai có hệ quả khác nhau:

- **An toàn về ranh giới nguồn:** biên dịch template **do code quản lý**, rồi truyền `display_name` như một giá trị. Các ký tự `{{ ... }}` nằm trong giá trị vẫn là văn bản.
- **Rủi ro:** lấy toàn bộ chuỗi do người dùng nhập để gọi **compile/render như template source**. Lúc này engine được yêu cầu phân tích cú pháp có trong input.

Một template test cần chứng minh đường chạy của ứng dụng dùng cách thứ nhất, không chỉ kiểm “hàm render chạy xong và trả HTML”.

## 2. Hai lớp vấn đề: SSTI và XSS

**SSTI** xuất hiện khi một nguồn không tin cậy có thể ảnh hưởng cú pháp do **server-side template engine** diễn giải. Tùy engine, environment, helpers và privileges, hậu quả có thể từ kết xuất sai đến rò dữ liệu hoặc thao tác không mong muốn. Không phải mọi dấu ngoặc template đều nguy hiểm trong mọi engine.

**XSS/HTML injection** có thể xuất hiện ngay cả khi không có SSTI: template nguồn được tin cậy nhưng dữ liệu được chèn vào HTML source **không được escape đúng ngữ cảnh**.

| Dạng lỗi | Ranh giới bị phá | Ví dụ |
| --- | --- | --- |
| SSTI | Dữ liệu → template source | Compile template từ text của người dùng |
| Client template injection | Dữ liệu → biểu thức/template ở trình duyệt | Chèn raw text vào một vùng được client compiler quét lại |
| HTML/XSS | Dữ liệu → HTML/script syntax | Template sử dụng raw/unescaped output |
| Unsafe helper/filter | Data → capability của helper | Helper được phép đọc file/query/HTTP từ tham số thiếu kiểm |
| Authorization failure | User → resource/action ngoài quyền | Template render thông tin tenant khác |
| Second-order injection | Stored data → cú pháp ở lần xử lý sau | Text lưu an toàn nhưng được đưa vào dynamic template sau đó |

**Tất cả có thể tồn tại độc lập.** Bật HTML autoescaping không biến việc biên dịch user text thành template source thành một hành động an toàn.

## 3. Sơ đồ luồng tin cậy

~~~mermaid
flowchart TD
  U["Nguồn không tin cậy: form, DB, queue, AI"] --> P["Parse + validate schema"]
  P --> A["Authorize principal / resource / action"]
  T["Trusted template source + versioned loader"] --> C["Compile template"]
  C --> R["Render: truyền untrusted values như data"]
  A --> R
  R --> X{"Ngữ cảnh output?"}
  X --> H["HTML text: autoescape / text nodes"]
  X --> V["HTML attribute: quote + attribute escape"]
  X --> L["URL: parse + scheme/origin policy"]
  X --> O["Email/PDF/JSON: serializer theo sink"]
  R --> M["Assert output + side effects + logs"]
  U -. "Không được đi thành template source" .-> C
  R -. "Không render lại output như template" .-> C
~~~

Trong pipeline thực có thể nhiều template renderers và output sinks. **Mỗi lần dữ liệu đổi parser**, cần kiểm lại việc phân tách data/syntax; một chuỗi đã được HTML-escape không tự an toàn nếu được đưa vào SQL, shell, LDAP hoặc một template compiler khác.

## 4. Test phải có câu khẳng định, không chỉ có dữ liệu thử

Ví dụ tên bài kiểm thử chưa đủ:

~~~text
should handle template injection
~~~

Hãy xác định bất biến:

> Khi `display_name` chứa chuỗi trông như cú pháp template, renderer phải đưa toàn bộ giá trị vào **text node**. Nó không được trở thành biểu thức được đánh giá, partial được tải hoặc code được thực thi.

Có ba loại assertion bổ trợ:

1. **Output semantics:** văn bản literal được giữ nguyên theo business contract, hoặc được từ chối có chủ đích theo validation policy.
2. **Structure/side effects:** không sinh thêm element/script, không gọi helper/query/HTTP ngoài dự kiến, không truy cập files ngoài phạm vi.
3. **Security boundary:** template source chỉ đến từ registry tin cậy, context có quyền tối thiểu và error output không tiết lộ nội bộ.

Một test chỉ assert “không trả HTTP 500” có thể bỏ lọt lỗi: engine vẫn thực thi một biểu thức rồi render thành công.

## 5. Nhiều cấp kiểm thử và trách nhiệm riêng

| Loại | Thành phần kiểm | Giá trị | Giới hạn |
| --- | --- | --- | --- |
| Unit render test | Template/engine thật, context giả | Escape, literal delimiters, render shape | Chưa qua route/auth |
| Template loader test | Registry/loader thật | Không chọn template tùy ý | Chưa chắc kiểm helper side effects |
| Helper/filter integration | Engine + helpers + fake/real adapters | Quyền và tác dụng phụ | Không chứng minh HTML/browser |
| Service integration | Service + template + DB test | Stored data, multi-tenant và query scope | Có thể thiếu gateway |
| HTTP integration | Route/auth/render/error handler | Body, status, headers, cookies | Có thể thiếu browser interpretation |
| Browser/DOM test | HTML parser, frontend framework | DOM nodes, event handlers, URLs | Không mô phỏng server capabilities |
| CI fuzz/property testing | Dữ liệu/tổ hợp nhiều dạng | Phát hiện edge cases và regressions | Không chứng minh tất cả payload |
| Static review/SAST | Source code và config | Tìm compile-from-input/raw output | Cần xác nhận luồng thực |

Bài học sử dụng kết hợp **unit test nhanh** và **integration test với engine thật**, sau đó mở rộng sang HTTP/browser với đúng component đang dùng.

## 6. Bộ dữ liệu thử ban đầu: vô hại nhưng giàu tín hiệu

Chọn các chuỗi phản ánh syntax của nhiều hệ thống mà **không chứa lệnh khai thác**:

~~~text
Tên bình thường
O'Reilly & Partners
Áo <Classic> "2026"
{{ 7 * 7 }}
{% if true %}hello{% endif %}
${ displayName }
<%= displayName %>
{{unknownHelper}}
{{{displayName}}}
Café và ký tự Unicode tổ hợp
Chuỗi có \, tab hoặc xuống dòng
~~~

Lưu ý:

- Cú pháp có ý nghĩa **khác nhau giữa Jinja2, Handlebars, EJS, Nunjucks, Twig, FreeMarker, Thymeleaf**. Test phải dùng engine thực đang chạy.
- Một vài chuỗi là *dấu mốc để phát hiện việc bị biên dịch lại*, không phải các payload khai thác.
- Nếu contract không cho phép dấu điều khiển hoặc text quá dài, validator có thể từ chối; đó là kết quả đúng khi được thiết kế.
- Nếu text được lưu vào DB, hãy **đọc lại và render lần hai**; dữ liệu lưu trữ không tự trở thành nguồn tin cậy.
- Không thử các payload dùng để đọc files, gọi network hoặc thực thi OS commands trong môi trường không được phép.

## 7. Jinja2: render trusted source với untrusted data

Một test `pytest` dùng Jinja2 với HTML autoescaping rõ ràng:

~~~python
import pytest
from jinja2 import Environment, select_autoescape

@pytest.fixture
def env():
    return Environment(
        autoescape=select_autoescape(
            enabled_extensions=("html", "htm"),
            default_for_string=True,
        )
    )

def test_template_delimiters_remain_literal(env):
    template = env.from_string("<p>{{ name }}</p>")
    value = "Khách {{ 7 * 7 }}"

    result = template.render(name=value)

    assert "Khách {{ 7 * 7 }}" in result
    assert "Khách 49" not in result

def test_html_markup_is_escaped(env):
    template = env.from_string("<p>{{ name }}</p>")
    result = template.render(name="<strong>Ví dụ</strong>")

    assert "&lt;strong&gt;" in result
    assert "<strong>" not in result
~~~

**Điểm tin cậy của ví dụ:** `env.from_string()` nhận **hằng template do test/source code viết**, không nhận `value` từ người dùng. Template có đúng một placeholder `{{ name }}`; giá trị `name` không bị parse lần nữa thành template source.

Các assertions được viết cho đúng cấu hình Jinja2 ở trên, không suy rằng mọi template engine tự bật autoescaping.

## 8. Jinja2: minh họa ranh giới sai bằng ví dụ giới hạn

Để reviewer nhìn thấy sự khác biệt:

~~~python
# ĐÚNG: source do developer quản lý.
source = "<p>{{ user_text }}</p>"
html = env.from_string(source).render(user_text=raw_value)

# KHÔNG AN TOÀN: user text được giao làm template source.
html = env.from_string(raw_value).render()
~~~

Trong bài thực hành, có thể dùng giá trị vô hại `{{ 7 * 7 }}` trong test environment cô lập để nhận diện lỗi phân vai. **Không dùng engine này để biên dịch nội dung tùy ý của người dùng** chỉ vì đã validate độ dài/format.

Để bảo vệ, sửa data flow: chọn template từ **trusted registry**, truyền input vào context như **data**. Chỉ chạy template compilation trên nguồn thật sự có quyền viết template; nếu sản phẩm cho khách hàng viết template, cần mô hình sandbox/isolation/capabilities riêng (xem phần sau).

## 9. Flask: test route thực thay vì chỉ test template object

Giả sử Flask dùng **file template đã được ứng dụng quản lý**:

~~~python
from flask import Flask, render_template, request

app = Flask(__name__)

@app.get("/greeting")
def greeting():
    display_name = request.args.get("name", "")
    if len(display_name) > 120:
        return {"code": "INVALID_NAME"}, 400

    return render_template(
        "greeting.html",
        display_name=display_name,
    )
~~~

Nội dung `greeting.html` (file **được review/trusted**, ở đây là ví dụ văn bản chứ bài không tạo file đó):

~~~html
<h1>Xin chào {{ display_name }}</h1>
~~~

Integration test Flask:

~~~python
def test_http_greeting_keeps_delimiters_as_text():
    client = app.test_client()
    response = client.get(
        "/greeting",
        query_string={"name": "Người dùng {{ 7 * 7 }}"},
    )
    assert response.status_code == 200
    output = response.get_data(as_text=True)
    assert "Người dùng {{ 7 * 7 }}" in output
    assert "Người dùng 49" not in output

def test_http_greeting_escapes_markup():
    client = app.test_client()
    response = client.get(
        "/greeting",
        query_string={"name": "<em>Khách</em>"},
    )
    output = response.get_data(as_text=True)
    assert "&lt;em&gt;" in output
    assert "<em>Khách</em>" not in output
~~~

Cần chạy test với cấu hình template-loader/autoescape thực của ứng dụng; ví dụ giả định `greeting.html` là template `.html` được Flask/Jinja autoescape. Với template string hoặc cấu hình khác, kiểm autoescaping thực tế.

## 10. Vì sao HTML autoescape không đủ cho mọi vị trí

Một template có thể đưa `display_name` vào nhiều sink:

~~~html
<p>{{ display_name }}</p>
<input value="{{ display_name }}">
<a href="{{ return_url }}">Tiếp tục</a>
<script>const name = "{{ display_name }}";</script>
~~~

Các vị trí này **không cùng grammar**:

- HTML text: autoescape/text node phù hợp.
- Quoted HTML attribute: phải quote và escape đúng attribute context.
- `href`: ngoài attribute escape còn cần **URL scheme/origin allowlist**.
- Inline JavaScript: HTML autoescaping thường **không đủ cho JS literal và HTML script parsing**; tránh nhúng user text trực tiếp.
- Inline CSS hoặc event handlers: yêu cầu typed/style/handler APIs; không chèn raw value làm code.

Template test phải kiểm **sink cụ thể**. Một test thành công với `<p>{{ name }}</p>` không chứng minh `href`, `onclick` hoặc `<script>` an toàn.

## 11. Khi chỉ cần text, ưu tiên DOM text node

Frontend có thể dùng dữ liệu trả từ API:

~~~js
const node = document.createElement("p");
node.textContent = profile.displayName;
container.appendChild(node);
~~~

Đừng chuyển sang:

~~~js
// KHÔNG AN TOÀN: biến text thành HTML source.
container.innerHTML = "<p>" + profile.displayName + "</p>";
~~~

Một test bằng DOM environment như `jsdom`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const {JSDOM} = require("jsdom");

test("literal markup không sinh DOM element", () => {
  const dom = new JSDOM("<div id='preview'></div>");
  const root = dom.window.document.getElementById("preview");
  const value = "<span>Ví dụ</span> {{ 7 * 7 }}";

  const p = dom.window.document.createElement("p");
  p.textContent = value;
  root.appendChild(p);

  assert.equal(root.querySelector("span"), null);
  assert.equal(p.textContent, value);
});
~~~

`jsdom` giúp kiểm **DOM shape**, không tái hiện đầy đủ browser CSP, script execution hoặc navigation semantics. Với URL policies, Trusted Types và XSS-specific behaviors, thêm browser E2E test.

## 12. Các assertion HTML nên có cả nội dung lẫn cấu trúc

Một phép so sánh string như:

~~~python
assert "&lt;" in output
~~~

chỉ chứng minh một phần escape. Mạnh hơn, có thể:

- Kiểm output text node là giá trị gốc theo business contract.
- Kiểm số lượng và loại elements đúng template đã review.
- Không có event handler attributes được sinh từ data.
- Không có `script`, `iframe` hoặc unexpected URLs do input tạo.
- Quoted attribute không vỡ thành attribute thứ hai.
- Trong trường hợp HTML rich text, sanitizer chỉ giữ tags/attrs/schemes thuộc allowlist.
- Dùng browser parser thực khi các semantics về HTML parsing ảnh hưởng kết quả.

**Không nên snapshot cả trang HTML rồi coi mọi thay đổi là tấn công.** Snapshot hỗ trợ regression, còn các **security invariants** cần assertions rõ và ổn định.

## 13. Handlebars: test biên dịch trusted template và escaping

Handlebars sử dụng cú pháp `{{value}}` cho dữ liệu đã escape trong HTML output thông thường. Template source phải được developer quản lý:

~~~js
const Handlebars = require("handlebars");

const compiled = Handlebars.compile(
  "<p class='title'>{{title}}</p>"
);

const output = compiled({
  title: "Khách {{helperName}} <strong>Thử</strong>"
});
~~~

Unit test với engine thật:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const Handlebars = require("handlebars");

test("Handlebars không biên dịch lại nội dung trong data", () => {
  const template = Handlebars.compile("<p>{{ title }}</p>");
  const input = "Một {{example}} và <strong>Markup</strong>";

  const output = template({title: input});

  assert.ok(output.includes("{{example}}"));
  assert.ok(output.includes("&lt;strong&gt;"));
  assert.ok(!output.includes("<strong>Markup</strong>"));
});
~~~

**Ý nghĩa:** Một marker như `{{example}}` trong `title` **không biến thành lookup/helper**; nếu nó thành markup/code, cần xem template data có đang được render lại hay không.

Không suy rằng Handlebars và Jinja2 đánh giá cùng một cú pháp theo cùng quy tắc. Cần test trên **phiên bản engine và extension đang chạy**.

## 14. Handlebars raw output và SafeString là ranh giới riêng

Handlebars cho phép output không escape bằng cú pháp như:

~~~html
<div>{{{description}}}</div>
~~~

Đây có thể là lựa chọn hợp lệ với **HTML đã được xác minh đáng tin theo policy**, nhưng không nên dùng cho user text.

So sánh test:

~~~js
const escaped = Handlebars.compile("<div>{{description}}</div>");
const raw = Handlebars.compile("<div>{{{description}}}</div>");
const value = "<em>text</em>";

assert.ok(escaped({description: value}).includes("&lt;em&gt;"));
assert.ok(raw({description: value}).includes("<em>text</em>"));
~~~

Đoạn thứ hai cố tình minh họa sự khác biệt, **không phải khuyến nghị hiển thị raw HTML của người dùng**. Nếu sản phẩm cần rich HTML, dùng HTML sanitizer chuyên dụng, một policy cho tags/attributes/URL schemes và test sau render. `Handlebars.SafeString` hoặc tương đương là tuyên bố trust của ứng dụng; nó **không tự sanitize** dữ liệu truyền vào.

Đừng xem việc một value đã đi qua input validation là điều kiện đủ để đánh dấu `SafeString`.

## 15. Handlebars helpers: nguy cơ đến từ capability, không chỉ cú pháp

Engine có thể cho đăng ký helper theo code:

~~~js
const Handlebars = require("handlebars");

Handlebars.registerHelper("displayCurrency", value => {
  const cents = Number(value);
  if (!Number.isSafeInteger(cents) || cents < 0) {
    return "Không xác định";
  }
  return (cents / 100).toFixed(2);
});
~~~

Một helper chỉ format số có bề mặt khác helper có quyền:

- Truy cập filesystem.
- Đọc environment variables.
- Chạy queries hoặc tìm thông tin user khác.
- Gọi HTTP/webhooks.
- Thực hiện actions thay đổi trạng thái hệ thống.

Template test cần xác nhận **template source không do untrusted input điều khiển việc gọi helper nào**, và mọi helper có side effects được phép chỉ hoạt động sau khi authorization.

Một mẫu test spy/counter:

~~~js
let dangerousHelperCalls = 0;
const engine = Handlebars.create();

engine.registerHelper("internalOperation", () => {
  dangerousHelperCalls++;
  return "disabled-in-test";
});

const render = engine.compile("<p>{{content}}</p>");
const output = render({
  content: "{{internalOperation}}"
});

assert.equal(dangerousHelperCalls, 0);
assert.ok(output.includes("{{internalOperation}}"));
~~~

Đây là test cho **không tái đánh giá template data**. Nó không chứng minh một helper thực thi có quyền cao là an toàn khi được template trusted gọi; cần tests cho permission/capability của helper riêng.

## 16. Nunjucks: autoescape và compile-from-input

Nunjucks có cú pháp template gần Jinja2, nhưng phải cấu hình và test đúng môi trường JavaScript:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const nunjucks = require("nunjucks");

const env = new nunjucks.Environment(null, {
  autoescape: true
});

test("data có dấu template vẫn là text", () => {
  const source = "<p>{{ name }}</p>";
  const value = "Khách {{ 7 * 7 }} <em>Thử</em>";

  const html = env.renderString(source, {name: value});

  assert.ok(html.includes("{{ 7 * 7 }}"));
  assert.ok(html.includes("&lt;em&gt;"));
  assert.ok(!html.includes("<em>Thử</em>"));
});
~~~

`renderString` ở đây nhận **hằng template do code tin cậy cung cấp**. Nếu thay `source` bằng nội dung người dùng rồi gọi `renderString(rawContent, ...)`, test phải nhận diện đường đó là **compile-from-untrusted-source** chứ không coi là tính năng hiển thị text bình thường.

Tham số `autoescape: true` bảo vệ **HTML output context** mà engine hỗ trợ; nó không tự giải quyết URL scheme, SQL trong custom filters hoặc quyền truy cập template loader.

## 17. Template loader: đường dẫn template là cấu trúc cần kiểm soát

Một yêu cầu cho phép client chọn:

~~~json
{
  "templateName": "../../internal/admin-page",
  "displayName": "Người dùng"
}
~~~

Dù template loader hiện tại có quy tắc chặn path traversal, **không nên xem tên template do client cung cấp là quyền được tải mọi mẫu**.

Thiết kế từ registry do server quản lý:

~~~python
APPROVED_TEMPLATES = {
    "WELCOME": "emails/welcome.html",
    "RECEIPT": "emails/receipt.html",
}

def select_template(template_code: str) -> str:
    if template_code not in APPROVED_TEMPLATES:
        raise ValueError("Unsupported template")
    return APPROVED_TEMPLATES[template_code]
~~~

Test:

~~~python
import pytest

@pytest.mark.parametrize("value", [
    "", "../private", "admin/internal",
    "UNKNOWN", None, 123, [], {},
])
def test_rejects_unknown_template_ids(value):
    with pytest.raises((ValueError, TypeError)):
        select_template(value)

def test_approved_template_ids():
    assert select_template("WELCOME") == "emails/welcome.html"
~~~

Cần kiểm cả **authorization theo loại template**: ví dụ mẫu báo cáo lương hoặc email quản trị có thể chỉ dành cho một số roles. Registry không tự giải quyết quyền trên nội dung mà template truy cập.

## 18. Includes, partials, layouts và macro names

Một template trusted có thể chứa include/layout/partial:

~~~html
{% include "partials/card.html" %}
~~~

Nếu code thay tên partial bằng user-provided value, có thể xuất hiện rủi ro chọn nhầm mẫu, vượt quyền đọc nội dung, tải tệp ngoài vùng được phép hoặc thay đổi logic render.

Các test quan trọng:

1. Mọi template/include được chọn từ **allowlisted IDs hoặc server-owned config**.
2. Không có fallback “nếu unknown thì dùng nguyên string làm path”.
3. Nested includes/extends/imports vẫn bị giới hạn bởi loader.
4. Không đọc file ngoài trusted template root.
5. Không cho external URL thành template source nếu use case không định nghĩa rõ.
6. Tùy role/tenant, template type có chính sách truy cập riêng.
7. Không sao chép raw template-loader errors vào HTTP response.
8. Cache compiled templates không dùng key bỏ qua tenant/permission context nếu template visibility phụ thuộc scope.

Không cần chứng minh loader có path traversal bằng thử đọc file bí mật; một unit/integration test kiểm **unknown template ID bị reject trước loader** là tín hiệu bảo mật tốt hơn và an toàn hơn.

## 19. Double rendering: render kết quả lần thứ hai

Một lỗi thiết kế thường gặp:

~~~python
# Lượt 1: template source trusted, data untrusted.
first = env.from_string("<p>{{ comment }}</p>").render(
    comment="{{ 7 * 7 }}"
)

# Lượt 2: diễn giải output thành template source.
second = env.from_string(first).render()
~~~

Tùy engine và autoescape configuration, bước thứ hai có thể đánh giá các delimiter nằm trong rendered content. **Không render lại HTML/text đã chứa user data dưới dạng template source**.

Kiểm thử tập trung vào **data flow qua nhiều tầng**:

~~~python
def test_rendered_output_is_not_recompiled(env):
    original = "{{ 7 * 7 }}"
    first = env.from_string("<p>{{ value }}</p>").render(
        value=original
    )
    assert original in first

    # Pipeline thực chỉ lưu/gửi first như output,
    # không gọi env.from_string(first) lần nữa.
    response_html = first
    assert original in response_html
~~~

Test này là ví dụ bất biến thiết kế, không thể chứng minh **absence of recompile** nếu workflow khác vẫn gọi template compiler. Nên bổ sung spy/wrapper trên entrypoints như `from_string`, `compile`, `renderString` để xác nhận nguồn đưa vào là trusted templates.

## 20. Stored/second-order template injection

Dữ liệu người dùng có thể đi qua:

~~~mermaid
flowchart TD
  A["User input"] --> B["API validation"]
  B --> C["Parameterized INSERT"]
  C --> D["Database"]
  D --> E["Background job / scheduled email"]
  E --> F{"Dùng giá trị như data hay source?"}
  F -->|"Data"| G["Trusted template + values"]
  F -->|"Source"| H["Nguy cơ second-order template injection"]
  G --> I["HTML/email/PDF serializer"]
~~~

Một integration test hữu ích phải:

- Seed một comment gồm dấu ngoặc template, markup-looking text và Unicode.
- Lưu bằng API/query parameterized.
- Đọc lại từ DB bằng job/repository thật.
- Render với **template source do ứng dụng kiểm soát**.
- Assert delimiter còn literal, HTML được escape đúng ngữ cảnh.
- Kiểm không có helper/network/file/DB operation ngoài expected.
- Kiểm kết quả gửi email/export chứa đúng dữ liệu theo contract.
- Xác minh dữ liệu DB vẫn giữ business value ban đầu, không bị double encoding.

**Database không phải nơi “rửa sạch” dữ liệu**. Một chuỗi đã được lưu không tự trở thành trusted template source.

## 21. Templates sinh email, thông báo và PDF

Template output không chỉ là trang HTML. Cùng `displayName` có thể đi vào:

| Sink | Parser/định dạng | Điều kiện test |
| --- | --- | --- |
| HTML email body | HTML parser của email client | Escape nội dung, URLs có policy |
| Plain-text email body | Text + mail transport | Unicode/CRLF theo serialization |
| Email subject/header | MIME/header grammar | Header builder, chống CRLF injection |
| PDF generator từ HTML | HTML/CSS/assets của renderer | Không tải URL/file ngoài policy |
| Markdown email | Markdown → HTML | Sanitization sau render nếu cần |
| JSON notification | JSON serializer | Data an toàn, không tự thành HTML |
| CSV/XLSX attachment | Spreadsheet importer | CSV writer + formula/cell-type policy |
| SMS/push | Text/protocol riêng | Bounded length, không đưa vào HTML sink phụ |

Ví dụ subject header không nên được xây bằng cách nối raw line text, dù HTML body đã escape. Tương tự, PDF renderer có thể tải fonts, images hoặc CSS URLs theo implementation; test network/filesystem access và loader policy nếu dữ liệu có thể tham gia URL/resource selection.

**Template test phải theo output sink thật**, không chỉ theo tên template engine.

## 22. Markdown và rich-text pipeline

Một sản phẩm cho phép người dùng nhập Markdown:

~~~text
**Tên sự kiện**

Xin mời <người tham dự>.
~~~

Workflow có thể là:

~~~text
Untrusted Markdown
      ↓
Parse Markdown bằng library có cấu hình rõ
      ↓
Render HTML
      ↓
Sanitize HTML theo allowlist tags/attributes/URLs
      ↓
Safe HTML sink
~~~

Những điều cần test:

- Markdown parser có cho phép raw HTML không?
- Links/images có URL scheme được kiểm không?
- Sanitizer có thực hiện **sau bước sinh HTML cuối cùng** không?
- Content có bị decode/mutate **sau sanitizer** không?
- Client có dùng raw HTML sink bypass sanitizer không?
- Sanitizer/renderer versions có được pin và regression-test không?
- Untrusted text trông như dấu template có bị **compile lại bởi lớp kế tiếp** không?

Nếu không cần rich markup, tốt hơn là render text và không mở thêm HTML capability.

## 23. URL trong template: escaping khác chính sách URL

Ví dụ:

~~~html
<a href="{{ next_url }}">Tiếp tục</a>
~~~

HTML escaping trong quoted attribute không tự bảo đảm giá trị là URL được phép. Template test phải kiểm **scheme, origin, redirect target và quyền tải tài nguyên**.

Một helper URL policy minh họa bằng JavaScript:

~~~js
function approvedDownloadUrl(raw) {
  const url = new URL(raw, "https://app.example.test");
  const approvedOrigins = new Set([
    "https://downloads.example.test"
  ]);

  if (
    url.protocol !== "https:" ||
    !approvedOrigins.has(url.origin) ||
    url.username || url.password
  ) {
    throw new Error("Unsupported download URL");
  }
  return url.href;
}
~~~

Test không cần các payload nguy hiểm: dùng `http:`, một host lạ, relative path, credentials trong URL, Unicode domains và URLs hợp lệ. `URL()` parsing không tự thay quyền truy cập file; download API vẫn phải kiểm principal/resource.

Ngoài việc validate URL, khi đưa URL vào HTML source vẫn cần **quoted attribute serialization** do framework đảm nhiệm.

## 24. HTML script, CSS và event-handler contexts

Một template nguồn có thể viết:

~~~html
<script>
  const greeting = "{{ greeting }}";
</script>
~~~

Ngay cả khi giá trị `greeting` đã được HTML-escape, đó vẫn là **ngữ cảnh lồng nhau**: HTML parser bao ngoài và JavaScript parser bên trong. Không dùng HTML autoescape như JS-literal serializer tổng quát.

Hướng khuyến nghị:

- Lấy dữ liệu từ JSON endpoint, parse rồi gắn bằng DOM `textContent`/component text expression.
- Nếu cần bootstrap JSON trong HTML, dùng **helper chuyên dụng của framework** hỗ trợ an toàn HTML `<script>` embedding; test delimiter và HTML parser behavior.
- Không ghép input vào inline `on*` handlers, `javascript:` URLs hoặc JS source.
- CSS values dùng style/CSSOM APIs, typed values/allowlists, không raw CSS string.
- CSP/Trusted Types hỗ trợ giảm XSS ở browser, **không ngăn server-side template engine chạy biểu thức khi source không tin cậy**.

Template test cần kiểm riêng **output context**, không dùng một encoder chung cho mọi ngữ pháp.

## 25. Templates truy cập dữ liệu: helpers/filter và authorization

Một template source trusted vẫn có thể chứa helper:

~~~text
renderInvoice(customerId):
    helper loadCustomer(customerId)
    print customer summary
~~~

Nếu caller tự đưa `customerId` của tenant khác, việc source được tin cậy **không chứng minh** có quyền đọc customer đó.

Kiểm:

- Principal/tenant/resource/action được xác định trước khi gọi helper.
- Helper truy vấn dữ liệu dưới **trusted scope**, không từ `tenantId` client tự khai.
- ORM/SQL dùng parameter binding và row predicates.
- Không có arbitrary helper access đến system credentials/file/network.
- Template không nhận nguyên `db`, `request`, `secrets`, `process` hoặc service container nếu không cần.
- Field-level authorization chặn xuất các trường nội bộ dù row hợp lệ.
- Không log/render raw exception từ helper ra cho người gọi.
- Cùng một template dùng bởi admin/user phải có policy tách biệt.

**Injection prevention và authorization độc lập:** một giá trị không thể trở thành biểu thức template vẫn có thể là ID tài nguyên ngoài quyền.

## 26. Template source do người dùng biên soạn: threat model khác hẳn

Một số sản phẩm chủ động cho khách hàng viết mẫu email, báo cáo hoặc trang dashboard. Khi đó họ **thực sự được quyền cung cấp template source**, nên không thể chỉ kiểm “ký hiệu `{{ ... }}` có được đánh giá hay không”; đây là một **ngôn ngữ/khả năng thực thi** cần thiết kế mức quyền riêng.

Các lựa chọn giảm rủi ro theo thứ tự ưu tiên:

1. **Giảm tính biểu đạt:** dùng DSL/structured layout với fields, conditions và helpers được cho phép thay vì một engine mạnh có quyền nhìn toàn bộ objects.
2. **Không expose đối tượng nhạy cảm:** không đưa `request`, `app`, `db`, filesystem handles, secrets, environment hoặc service container vào render context.
3. **Giới hạn helpers/filters:** mỗi helper chỉ nhận data tối thiểu; loại bỏ tác dụng phụ nguy hiểm.
4. **Tách runtime:** nếu phải render source không tin cậy, cân nhắc process/container cô lập theo threat model với quyền file/network hạn chế và thời gian/memory budgets.
5. **Quản lý template ownership/version:** principal chỉ sửa/xem template được cấp quyền.
6. **Quy trình xuất bản/preview:** tách draft, approval, preview, production; theo dõi version và audit.
7. **Output vẫn phải xử lý theo sink:** HTML/URL/email/PDF không tự an toàn vì template language đã hạn chế.

Một sandbox của template engine **không tự chứng minh an toàn để chạy mọi nội dung untrusted**. Cần đánh giá cả engine version, extensions, allowlisted capabilities và môi trường chạy.

## 27. Jinja2 sandbox: thử trong giới hạn, không hứa isolation tuyệt đối

Jinja2 có `SandboxedEnvironment` để hạn chế một số thao tác trong template. Đây có thể là **một lớp phòng vệ** nếu sản phẩm cần author-provided templates, nhưng bản thân sandbox **không thay** cô lập hệ điều hành, resource limits và review objects được cung cấp.

Một cấu hình minh họa cho test:

~~~python
from jinja2 import StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

def make_preview_env():
    return SandboxedEnvironment(
        autoescape=select_autoescape(
            default_for_string=True
        ),
        undefined=StrictUndefined,
    )

def test_preview_does_not_get_sensitive_context():
    env = make_preview_env()
    tpl = env.from_string("<p>{{ greeting }}</p>")

    html = tpl.render(greeting="Chào bạn")

    assert "Chào bạn" in html
~~~

Đoạn test này chỉ xác nhận render với **context nhỏ**, không chứng minh sandbox chống mọi đường escape hoặc DoS. Kiểm thử production cần xác minh:

- Context chỉ gồm JSON-like/immutable data fields đã xét quyền.
- Helpers và attribute access được hạn chế.
- Không có file/network/OS capabilities ngoài chủ đích.
- Loader không có quyền đọc templates khác tenant.
- Render có deadline, output-size limit và worker isolation.
- Tất cả extensions/upgrades được test lại.
- Error từ sandbox không lộ nội bộ.

Đừng cố tạo một sandbox “an toàn” bằng cách chỉ chặn vài ký tự hoặc thay các chuỗi như `import` trong input.

## 28. Resource exhaustion: biểu thức không nguy hiểm vẫn có thể rất tốn kém

Một template engine có thể tạo output rất lớn hoặc chạy lặp lâu dù không gọi OS/file:

- Loop với số bản ghi quá lớn.
- Nesting sâu hoặc includes tuần hoàn.
- Helper nặng gọi database nhiều lần.
- Template output/rendered HTML lớn bất thường.
- Rich text/Markdown parser phải xử lý dữ liệu cực dài.
- Preview được gọi liên tục với nhiều concurrent requests.
- PDF renderer tải nhiều tài nguyên hoặc chờ network.

Template test nên xác minh **budget và behavior**:

| Giới hạn | Assertion |
| --- | --- |
| Max template source size | Vượt giới hạn bị từ chối trước compile |
| Max data fields/length | Không chấp nhận object/arrays không giới hạn |
| Max render duration | Deadline/timeout có xử lý rõ |
| Max output bytes | Output lớn bị chặn và cleanup |
| Max includes/partials | Không recursive vô hạn |
| Max helper calls | Không thể gọi backend tùy ý vô hạn |
| Concurrency quota | Worker pool không cạn vì một tenant |
| Network/file permissions | Không phát sinh truy cập ngoài allowlist |

Không thử các mẫu có chủ đích làm treo hệ thống production. Dùng **test renderer riêng với mức giới hạn nhỏ** và timeouts của test runner để bảo đảm suite không tự làm cạn tài nguyên CI.

## 29. Test helpers không có side effects bất ngờ

Ngay cả khi template source được tin cậy, helper có thể đọc file hoặc gọi network dựa vào tham số. Kiểm thử cần quan sát **hành vi**, không chỉ output string.

Ví dụ một helper đọc catalogue với dependency injection:

~~~js
function makeHelpers(catalog) {
  return {
    async lookupProduct(productId, principal) {
      return catalog.findVisibleById({
        productId,
        tenantId: principal.tenantId,
        userId: principal.userId
      });
    }
  };
}
~~~

Test có thể dùng fake catalog spy để khẳng định:

- Gọi bằng ID của tenant A chỉ trả product trong scope A.
- ID thuộc tenant B bị từ chối/không tìm thấy.
- Không có raw filter/query operator do input tạo.
- Không gọi catalog nếu template source chỉ hiển thị text.
- Số lần gọi nằm trong budget (tránh N+1/DoS).
- Khi dependency lỗi, public output dùng generic error, không lộ SQL/URL/token.

Nếu engine không hỗ trợ asynchronous helpers hoặc return values như ví dụ, hãy dùng **service tạo view model trước** rồi chỉ truyền data đã được phép vào template. Tách data fetching khỏi rendering thường giúp dễ kiểm quyền và kiểm thử hơn.

## 30. Template errors: không leak template source, file paths hoặc stack

Một template engine có thể báo:

~~~text
TemplateNotFound: ../../private/receipt.html
UndefinedError: 'internal_access_token' is undefined
TemplateSyntaxError: unexpected token at line 52
at /srv/app/templates/private/email.html:52
~~~

Đây không phải thông điệp phù hợp để trả cho client. Trong route public, lỗi chưa được phân loại nên trả **mã chung**:

~~~json
{
  "code": "TEMPLATE_RENDER_ERROR",
  "message": "Không thể tạo nội dung vào lúc này.",
  "requestId": "req_5fa2"
}
~~~

`TEMPLATE_RENDER_ERROR` có thể là public code ổn định nếu API contract cho phép; không kèm raw source, file paths, stack, context values hoặc tenant khác.

Nên test lỗi từ:

- Template missing/misconfigured.
- Unknown variable/strict undefined.
- Filter/helper exception.
- Invalid configuration hoặc rendering timeout.
- Loader permission denied.
- Errors ở bước export PDF/email sau render.
- Pipeline sử dụng stream đã gửi headers.

Internal telemetry chỉ ghi **operationId, templateId/version được allowlist, errorCategory, requestId** và metadata cần thiết với quyền phù hợp. Không log full render context mặc định.

## 31. HTML autoescape ≠ SQL/NoSQL query safety trong helpers

Một custom filter có thể gọi database:

~~~python
# KHÔNG NÊN: SQL được dựng bằng chuỗi từ data.
def unsafe_lookup(term, db):
    sql = "SELECT id FROM products WHERE name = '" + term + "'"
    return db.query(sql)
~~~

Dù output tiếp tục được HTML-escape, database query đã nhận input không an toàn. Hướng thay thế:

~~~python
def safe_lookup(term, db, tenant_id):
    return db.execute(
        "SELECT id FROM products "
        "WHERE tenant_id = %s AND name = %s",
        (tenant_id, term),
    )
~~~

Ví dụ giả định DB-API driver có `%s` placeholders; ký hiệu thay đổi theo driver. `tenant_id` phải đến từ trusted principal. Thực tế nên **truy vấn ở service layer**, sau đó truyền kết quả đã được xác thực sang template như dữ liệu đơn giản.

Integration test phải kiểm cả:

- Query được bind, không ghép raw user text.
- Không có row cross-tenant.
- Helper không được gọi bởi **marker template nằm trong data**.
- Error không lộ SQL hoặc parameters.
- Result được xuất bằng encoding đúng HTML/JSON/email context.

**An toàn HTML và an toàn truy vấn là hai bất biến khác nhau.**

## 32. Client-side template compilation và DOM insertion

Một frontend framework có thể compile template ở browser, hoặc ứng dụng dùng `innerHTML` rồi một thư viện khác quét lại DOM để tìm template expressions. Dữ liệu API nếu được đưa vào vùng compiler quét lại có thể tạo **client-side template injection**.

Các test:

1. Tên người dùng chứa ký hiệu cú pháp của client framework vẫn hiện thành text.
2. UI dùng text expressions/DOM text APIs, không lấy user string làm template source.
3. Không gọi `compile`, `eval`, `new Function` trên input.
4. Không render lại HTML fragment do user kiểm soát như một component template.
5. Nếu dùng `v-html`, `dangerouslySetInnerHTML` hoặc tương đương, có sanitizer policy riêng.
6. Client error UI không hiển thị raw `templateError.stack` qua HTML sink.
7. Kiểm browser DOM structure chứ không chỉ snapshot of string.

Với frameworks hiện đại, cú pháp marker khác nhau. Test dựa trên **runtime/framework version thực**, tránh tin rằng mọi dấu `{{ }}` đều sẽ được xử lý như nhau.

## 33. Template-based i18n và bản dịch động

Bản dịch có thể chứa placeholders, plural/select expressions hoặc HTML tùy i18n library. Một translation catalogue được nhập từ hệ thống quản lý nội dung bên ngoài có thể là **template source theo nghĩa rộng**.

Ví dụ:

~~~text
Translation key: order.confirmed
Vietnamese: Đơn hàng {orderId} đã được xác nhận.
English: Order {orderId} confirmed.
~~~

Cần kiểm:

- Translator có được phép thêm HTML, arbitrary helpers hoặc references tới fields nhạy cảm không?
- Translation keys/locale từ client được chọn qua allowlist.
- Placeholder values được serialize theo output context.
- Plural/select syntax được parse bằng **i18n parser tin cậy**, không eval strings từ user.
- Missing translation không làm lộ source path hoặc internal keys nhạy cảm.
- Đổi locale không bỏ authz hoặc thay template root.
- Bản dịch cập nhật được version và review trước publish nếu nó có quyền điều khiển markup.

Nếu nội dung do translator được xem là code-like template source, phải có **quy trình quyền và kiểm duyệt tương xứng**, không coi nó giống text user thông thường.

## 34. Template cache và multi-tenant isolation

Một renderer có compiled-template cache:

~~~text
cache key: welcome-template
cache value: compiled template for tenant A
~~~

Nếu tenant B có template riêng nhưng cache key không chứa tenant/version/permission scope, nó có thể nhận sai template hoặc dữ liệu được giữ trong shared render state.

Test:

- Tenant A và B dùng cùng logical template code nhưng khác template version → không nhầm source.
- Thay đổi template của A không ảnh hưởng compiled template của B.
- Không cache **rendered HTML chứa PII** dưới key dùng chung nhiều principals.
- Sau revoke/unpublish template, cache invalidation theo contract.
- Preview vs published templates không dùng nhầm cache entries.
- Helpers không giữ mutable principal/context qua requests.
- Concurrent rendering không làm trộn state giữa users.

Template safety không chỉ là encoding. **Cache key và lifetime cũng là trust boundaries**.

## 35. Logging của template renderer là một output sink

Renderer và template loader có thể log:

~~~text
rendered context: {"email":"person@example.test", "token":"..."}
template error: value was "{{ 7 * 7 }}" at line 12
~~~

Những rủi ro:

- Log cả context làm lộ passwords, tokens, customer data.
- Error logs hoặc tracing capture full template source nhạy cảm.
- Dynamic helper ghi raw HTTP response hoặc SQL params.
- Logs được xuất CSV mở trong spreadsheet, tạo thêm formula-injection risk.
- Support dashboard có thể render log lines qua raw HTML sink.

Một event nên dùng **định danh do code quản lý**:

~~~json
{
  "event": "template.render.failure",
  "templateId": "WELCOME",
  "templateVersion": 3,
  "errorCategory": "TEMPLATE_RENDER_FAILURE",
  "requestId": "req_5fa2"
}
~~~

Không ghi `context` nguyên bản hoặc raw exception message theo mặc định. Thực hiện access control, masking, retention và kiểm với **canary secrets giả**, không dùng dữ liệu thật.

## 36. Property-based/fuzz tests cho dữ liệu template

Thay vì chỉ mười chuỗi cố định, có thể sinh:

- Text chứa dấu ngoặc, quotes, HTML tags-looking strings.
- Unicode NFC/NFD, combining marks, emoji, RTL/bidi theo policy.
- Empty/very long strings và boundary lengths.
- Numbers/booleans/null/arrays/objects nếu schema cho phép.
- Các delimiter patterns của **engine hiện hành**, được dùng như dữ liệu.
- Quoted attributes, URL components và Markdown links.
- Chuỗi lưu trong DB rồi render sau nhiều bước biến đổi.

Ví dụ property:

~~~text
Given: template nguồn trusted, data hợp lệ theo schema.
When: render bằng engine thật.
Then:
  - data không được biên dịch lại thành template source;
  - output giữ nguyên nghĩa text;
  - DOM không có element/attribute ngoài template cho phép;
  - không phát sinh helper/file/network calls ngoài expected;
  - output size/time nằm trong budget;
  - error response không chứa internal context.
~~~

Khi fuzz test phát hiện failure, **shrink/replay seed** để tái hiện. Giới hạn số cases, output bytes và render duration trong CI. Một fuzz suite chạy xanh không chứng minh mọi cú pháp/extension đã được kiểm.

## 37. Kiểm thử source provenance bằng một registry test double

Để chứng minh compiler chỉ nhận trusted source, có thể đặt adapter giữa application và engine:

~~~js
const TRUSTED_TEMPLATES = Object.freeze({
  WELCOME: "<h1>Xin chào {{name}}</h1>",
  RECEIPT: "<p>Biên nhận: {{receiptId}}</p>"
});

function renderTrusted(engine, key, data) {
  if (!Object.hasOwn(TRUSTED_TEMPLATES, key)) {
    throw new Error("Unknown template code");
  }

  const compile = engine.compile(TRUSTED_TEMPLATES[key]);
  return compile(data);
}
~~~

Test:

~~~js
const Handlebars = require("handlebars");
const assert = require("node:assert/strict");

const testData = "{{internalOperation}}";
const actual = renderTrusted(
  Handlebars, "WELCOME", {name: testData}
);

assert.ok(actual.includes(testData));
assert.throws(() => renderTrusted(
  Handlebars, "../internal/private", {name: "A"}
));
~~~

Đây là **registry boundary** cho ứng dụng nhỏ. Với file-loader/partials hoặc compiler caches trong production, phải kiểm cùng chính sách tại actual loader. Hãy tránh để một code path “preview” hoặc “admin override” nhận raw source ở nơi khác mà không có quyền và isolation riêng.

## 38. Kiểm side effects bằng spy khi data chứa helper-like syntax

Output đúng chưa chắc không có hành động ngầm. Nếu hệ thống hỗ trợ helper mang capability, hãy dùng spy để xác định **giá trị data không kích hoạt helper**.

Ví dụ Jinja2 trong môi trường test:

~~~python
def test_user_data_never_calls_template_function(env):
    calls = []

    def internal_action():
        calls.append("called")
        return "INTERNAL"

    env.globals["internal_action"] = internal_action

    # Chỉ template source do code sở hữu được compile.
    trusted_source = "<p>{{ user_text }}</p>"
    template = env.from_string(trusted_source)

    result = template.render(
        user_text="{{ internal_action() }}"
    )

    assert "{{ internal_action() }}" in result
    assert "INTERNAL" not in result
    assert calls == []
~~~

Nếu template trusted **chủ động** gọi `internal_action()`, spy sẽ ghi nhận lời gọi; đó là một policy riêng và không phải tự động là lỗi injection. Test cần phân biệt **lời gọi đã được developer thiết kế** với **lời gọi đến từ untrusted data**.

Đối với helpers truy cập filesystem/DB/network, tốt hơn là **không đưa chúng vào rendering context** nếu không cần. Khi cần, fake adapters và permissions có thể giúp khẳng định không có side effects trái quyền. Không dùng chính resource production để làm bài test.

## 39. Test matrix theo source, engine và sink

| Source / tình huống | Parser hoặc sink | Bằng chứng cần thu |
| --- | --- | --- |
| Form `display_name` | Jinja2 HTML text | Marker template còn nguyên văn |
| Dữ liệu HTML-looking | Jinja2/Handlebars escaping | Không tạo markup từ data |
| Text trong HTML attribute | HTML parser | Không sinh attribute mới |
| URL trong link | URL parser/browser | Scheme/origin được allowlist |
| Data trong inline script | HTML + JS parsers | Không nhúng trực tiếp bằng HTML-escape |
| Markdown từ user | Markdown → HTML | Sanitizer theo tags/attrs/URLs |
| Stored database comment | Job + template | Không biên dịch lại stored text |
| Email subject | MIME/header serializer | Không thay cấu trúc header |
| HTML email body | HTML sanitizer/escape | Đúng text/markup policy |
| PDF từ HTML | HTML/PDF renderer | Không tải resources ngoài policy |
| Client-side display | DOM/framework renderer | Data không thành template source/element |
| User-chosen template ID | Loader/registry | Unknown IDs bị reject |
| Nested partial/include | Template loader | Không truy cập ngoài trusted root/scope |
| Authorized user template | Restricted renderer | Đúng quyền, có limits |
| Helper có DB access | DB/service | Không query ngoài tenant/ACL |
| Helper có network access | Fake HTTP/egress policy | Không request ngoài allowlist |
| Template syntax error | Public error mapper | Không lộ file path/source/context |
| Compiled template cache | Multi-tenant environment | Không trộn source/context |
| Long template input | Render budget | Timeout/size limits an toàn |
| Template engine upgrade | CI regression | Không đổi escaping/loader semantics ngoài ý định |
| Logging/tracing | Structured telemetry | Không lộ full context/secrets |

Mỗi hàng cần tối thiểu một **test ID, fixture, expected behavior và owner**. Đây là ma trận khởi đầu; thực tế cần điều chỉnh cho engine và loại output ứng dụng dùng.

## 40. Positive, negative và regression assertions

Một bộ test tốt có ba nhóm:

**Positive:** dữ liệu hợp lệ như tên có dấu câu, Unicode, giá tiền, đường link được cho phép vẫn hiển thị/được format đúng. Security control không nên phá dữ liệu hợp pháp.

**Negative:** marker syntax, raw HTML, unknown template IDs, sai tenant, untrusted URLs và input quá dài **không kích hoạt cú pháp hoặc quyền ngoài ý định**. Tùy contract, chúng có thể được hiển thị như text hoặc bị từ chối có chủ đích.

**Regression:** khi code đổi từ `{{ name }}` sang raw output, từ trusted template loader sang dynamic source, hoặc thay rendering engine, tests phải thất bại nếu bất biến bị phá.

Các assertions mẫu:

~~~text
Template source:
  chỉ chọn từ registry có quyền.

Template data:
  dấu `{{ ... }}` không được đánh giá lại.

HTML output:
  text không trở thành element hoặc event handler.

URL:
  scheme/origin đúng policy.

Helper calls:
  không có side effect ngoài approved workflow.

Authorization:
  không lộ record/field của user/tenant khác.

Error:
  không lộ source, stack, file paths, tokens.

Resources:
  time/output/memory nằm trong budget.
~~~

Một test không gặp exception hoặc chỉ assert HTTP `200` không thể thay các bằng chứng trên.

## 41. Những anti-pattern và cách test phát hiện

| Anti-pattern | Test hoặc review nên làm |
| --- | --- |
| Gọi `env.from_string(userText)` | Kiểm nguồn của tất cả `compile` entrypoints |
| Compile HTML đã render lần đầu | Test second render/spy compiler source |
| Dùng `{{{value}}}` trên untrusted data | Assert literal markup được escape |
| Gọi `SafeString` trực tiếp với user HTML | Review sanitizer/allowed HTML provenance |
| Template loader nhận raw path | Unknown/relative/path-like IDs bị reject |
| Partials/includes từ raw input | Verify server-owned registry/loader |
| Bật autoescape rồi tin mọi context | Test URL/JS/CSS/attributes riêng |
| Cho engine truy cập `db`, `process`, `request` | Inspect context/feature capabilities |
| Helper dùng dynamic SQL/OS command | Parameter binding/argv/authorization tests |
| Sandbox không có resource limits | Render budget và isolation tests |
| Cache compiled/rendered HTML không scope | A/B multi-tenant cache tests |
| Lưu HTML entities thay giá trị business | Double-encoding/round-trip tests |
| Chỉ render một lần tại HTTP ingress | Stored/second-order pipeline tests |
| Error trả raw template exception | HTTP/GraphQL error canary tests |
| Log full render context | Canary + telemetry field allowlist |
| Chỉ snapshot output, không kiểm side effect | Spy backend calls và DB state |
| Preview dùng policy khác production | Test cùng renderer/config hoặc xác định khác biệt |
| Test bằng fake engine hoàn toàn | Integration với engine thật và pinned version |
| Parser/frontend framework tự compile user DOM | DOM/client compiler boundary tests |
| Người dùng tạo template nhưng không có quyền publish | Ownership/approval workflow tests |
| Test probes trực tiếp trên production | Dùng environment cô lập, có phép |

**Cần review các đường hiếm dùng** như preview, exports, notification retry, scheduled reports, translations và admin dashboards; chính những đường này dễ tái biên dịch dữ liệu đã lưu.

## 42. CI cho Template test

Một pipeline gợi ý:

~~~mermaid
flowchart TD
  A["Pull request"] --> B["Unit tests: registry, helpers, escaping"]
  B --> C["Install pinned template engine + dependencies"]
  C --> D["Integration render: trusted templates + synthetic data"]
  D --> E["HTTP/browser/error output tests"]
  E --> F["Security invariants: no extra helpers, no leaks"]
  F --> G["Review logs/artifacts + resource budgets"]
  G --> H["Cleanup isolated fixtures"]
~~~

Khuyến nghị:

1. Chạy unit tests nhanh mỗi pull request.
2. Chạy integration render với **đúng engine/version/config** của production.
3. Với HTML/browser-specific behavior, chạy một nhóm browser E2E riêng.
4. Với DB helpers/stored data, provision database test theo migrations, không dùng production.
5. Với author-provided templates, dùng restricted renderer process riêng và strict limits.
6. Pin dependency versions, kiểm regressions khi nâng Jinja2/Handlebars/Nunjucks, parsers hoặc sanitizers.
7. Dùng test values giả và redact logs/artifacts.
8. Thêm test khi xuất hiện raw output helper, custom filter, partial loader hoặc đường data mới.
9. Báo lỗi sớm khi thay đổi security invariant, không tự sửa tests để cập nhật một output nguy hiểm.
10. Kiểm staging cấu hình gần production về autoescape/debug/caching và quyền hệ thống.

Không có một mức pass-rate hay một test suite đủ chứng minh mọi template source đều an toàn; CI là **bằng chứng lặp lại**, cần kết hợp threat modeling và code review.

## 43. Bài tập tình huống

**A — Jinja2 đang render đúng HTML, nhưng developer thay `name` bằng `env.from_string(name)`.**

*Phân tích:* Input được đưa thành template source; unit test marker literal phải phát hiện. Sửa flow dùng trusted template và truyền `name` như data.

**B — Handlebars đổi `{{description}}` sang `{{{description}}}` để giữ thẻ HTML.**

*Phân tích:* XSS risk nếu dữ liệu untrusted. Dùng rich HTML sanitizer nếu thật sự cần markup; test DOM và allowlist.

**C — Email template cho phép client gửi `templateName` tùy ý.**

*Phân tích:* Dùng server registry + authorization trên template ID; test unknown IDs không tới loader.

**D — Template helper tìm invoice theo ID mà không kiểm owner.**

*Phân tích:* Không nhất thiết có SSTI; đây là BOLA/IDOR. Test cross-tenant/owner với DB thật.

**E — Sản phẩm cho user viết template nhưng chỉ dùng sandbox mặc định.**

*Phân tích:* Threat model cần bảo vệ files/network/secrets, resource limits, helper capabilities và quy trình publish; sandbox riêng không phải cam kết đủ.

**F — Một comment có ký hiệu `{{...}}` được lưu trong database rồi đưa vào email job.**

*Phân tích:* Test second-order pipeline: comment phải là data, không được compile lại thành source.

**G — Preview render qua Nunjucks, production qua engine khác.**

*Phân tích:* Không suy security behavior giống nhau. Test cả hai hoặc thống nhất renderer/config, nhất là escaping và includes.

**H — API trả thông báo lỗi có đường dẫn template riêng tư.**

*Phân tích:* Public error mapper phải trả safe code/requestId; internal diagnostics có ACL/redaction.

**I — Link trong email đã HTML-escaped nhưng trỏ đến host attacker-controlled.**

*Phân tích:* Attribute escaping không thay URL scheme/origin policy. Test URL destinations riêng.

**J — Renderer vẫn xuất kết quả đúng nhưng helper gọi API nhiều trăm lần.**

*Phân tích:* Kiểm resource budget, helper-call count, cache behavior và isolation. Output test đơn thuần không đủ.

## 44. Checklist thiết kế và kiểm thử

- [ ] Đã xác định template engine/version/config và các compile/render entrypoints.
- [ ] Trusted template source được tách khỏi data của form/API/DB/queue/AI.
- [ ] Không có đường compile/render user text thành source ngoài use case đã thiết kế.
- [ ] Template IDs/include/partial names được chọn bằng registry/allowlist.
- [ ] Template ownership/permissions được kiểm khi có nhiều tenants hoặc roles.
- [ ] Context chỉ chứa fields tối thiểu, không lộ app/db/secrets/system objects.
- [ ] Helpers/filters được review capability, side effects và quyền theo resource.
- [ ] HTML text và quoted attributes có autoescape/serialization thích hợp.
- [ ] Raw/unescaped output hoặc `SafeString` chỉ nhận nội dung có provenance đủ mạnh.
- [ ] URL-bearing attrs được kiểm scheme/origin, không chỉ HTML escape.
- [ ] Không nhúng user text trực tiếp vào inline JS/CSS/event handlers.
- [ ] Rich Markdown/HTML có sanitizer theo tags/attributes/URLs phù hợp.
- [ ] Dữ liệu lưu được render về sau không bị parse lại thành template source.
- [ ] Email subject/header dùng MIME/header APIs và không nhận raw CRLF như cấu trúc.
- [ ] PDF renderer bị hạn chế file/network/resource access theo policy.
- [ ] Nếu nhận user templates, có isolation, resource budgets và quyền publish riêng.
- [ ] Có giới hạn source size, data size, output bytes, render duration và concurrency.
- [ ] Template errors không lộ source, file path, render context, stack hoặc secrets.
- [ ] Renderer logs/traces chỉ thu metadata allowlisted, không full context.
- [ ] Template cache có scope theo tenant/version/trust level khi cần.
- [ ] Có unit tests cho marker literal, escaping, malformed/unknown inputs.
- [ ] Có integration tests dùng engine thật, không chỉ fake renderer.
- [ ] Có tests helpers không bị gọi bởi template-like data.
- [ ] Có tests authz/DB scope khi helper truy vấn tài nguyên.
- [ ] Có browser/DOM tests cho HTML/URL/attribute behaviors khi áp dụng.
- [ ] Có tests với dữ liệu Unicode, dấu câu, markup-looking text, delimiter sequences.
- [ ] Có negative tests cho unknown template IDs, unauthorized templates và resource budgets.
- [ ] Có test đường HTTP/GraphQL/gateway trả lỗi an toàn.
- [ ] Có regression suite sau nâng engine/extensions/sanitizer/framework.
- [ ] CI dùng dữ liệu giả, môi trường cô lập, cleanup và resource limits.
- [ ] Không dùng việc không thấy lỗi như bằng chứng duy nhất cho “không có SSTI”.

## 45. Ghi nhớ

- **Template test kiểm ranh giới source/data.** Các dấu trông như cú pháp template trong data phải được giữ dưới dạng data, không được render lại thành biểu thức hoặc helper calls.
- **SSTI khác XSS.** Server template compilation và browser HTML/DOM interpretation là các parser khác nhau; autoescaping không sửa việc trao template source cho người dùng.
- **Kiểm cả đường data flow và output sink.** HTML text, URL, JavaScript, CSS, email, PDF và Markdown có quy tắc riêng.
- **Helpers và loader là bề mặt quyền.** Template source trusted vẫn có thể gọi truy vấn/OS/network không được phép nếu context và capabilities quá rộng.
- **Dữ liệu lưu trong DB vẫn có thể gây second-order injection** khi một worker/preview/notification compile lại nó thành source.
- **Sandbox là defense in depth**, không phải giấy phép cho template tùy ý chạy với credentials/DB/filesystem/network của ứng dụng; cần isolation và budgets.
- **Assertions phải đo output, DOM, side effects, permissions và errors**, không chỉ “không crash” hoặc snapshot HTML.
- **Test engine thật với version/config tương đương production**, đồng thời dùng unit tests nhanh, integration/E2E, negative tests và kiểm thử CI lặp lại.
- Thiết kế bền vững giữ **trusted template source + validated data + contextual rendering + limited capabilities + authorization + resource isolation + regression tests**.




