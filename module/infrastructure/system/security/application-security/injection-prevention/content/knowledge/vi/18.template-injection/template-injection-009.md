# Auto-escaping không chống SSTI: phân biệt an toàn đầu ra và an toàn khi biên dịch template

## 1. Luận điểm chính: escape HTML không ngăn template engine thực thi biểu thức

**Server-Side Template Injection (SSTI)** xảy ra khi dữ liệu không tin cậy được đưa vào **mã nguồn template** để template engine phân tích như biểu thức, chỉ thị hoặc lệnh. Template engine có thể cung cấp phép toán, truy cập thuộc tính, gọi hàm, include, macro và những năng lực khác tùy ngôn ngữ/template environment. Nếu đầu vào người dùng quyết định cấu trúc template, dữ liệu có thể vượt ranh giới tin cậy thành **cú pháp thực thi phía server**.

**Auto-escaping** là tính năng khác: nó tự động mã hóa **kết quả khi hiển thị** theo ngữ cảnh, thường là HTML, để những ký tự như `<`, `>` và `&` không bị trình duyệt hiểu thành markup ngoài ý định. Nó chủ yếu nhằm giảm nguy cơ **Cross-Site Scripting (XSS)** khi dữ liệu được đưa vào trang HTML.

Vì thế, hai câu sau hoàn toàn không mâu thuẫn:

- *Auto-escaping được bật*: kết quả chuỗi HTML không tin cậy có thể được chuyển thành các entity an toàn hơn khi xuất ra HTML.
- *SSTI vẫn tồn tại*: trước bước xuất HTML, template engine đã có thể phân tích và thực thi biểu thức được chèn vào **template source**.

Ví dụ tối giản trong Jinja2, giả sử template được biên dịch từ chuỗi do người dùng tạo:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

# KHÔNG AN TOÀN nếu template_source đến từ người dùng chưa tin cậy.
template_source = "Xin chào " + "{{ 7 * 7 }}"
result = env.from_string(template_source).render()
print(result)  # Xin chào 49
```

**Auto-escaping không làm biểu thức `{{ 7 * 7 }}` trở thành văn bản thuần**. Engine phân tích và tính toán nó, sau đó mới xử lý escaping đối với giá trị đầu ra phù hợp. Ví dụ `49` chỉ là phép toán vô hại để minh họa ranh giới: **người dùng đã có thể khiến server tính một biểu thức**, cho dù trình duyệt không nhận mã JavaScript.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **SSTI** và **XSS**, cùng vị trí auto-escaping thực sự hoạt động.
2. Nhận diện đường dữ liệu đi từ request/DB/queue tới `from_string`, `render_template_string` hoặc template source động.
3. Chuyển cách render không an toàn thành **template cố định + dữ liệu truyền qua context**.
4. Phân biệt giải pháp escape HTML, output encoding theo ngữ cảnh, sandbox, kiểm soát helper và quyền runtime.
5. Kiểm thử rằng ký hiệu template trong input chỉ được hiển thị như dữ liệu, không bị engine thực thi.
6. Đánh giá nhu cầu **template do người dùng tự viết** như một tính năng thực thi code không tin cậy, thay vì chỉ bật autoescape.

## 2. Hai trust boundary khác nhau trong cùng một trang web

Giả sử endpoint tạo một lời chào:

```text
GET /hello?name=Alice
```

Có ít nhất hai ranh giới cần tách:

1. **Template compilation/evaluation**: engine nhận **template source** từ đâu? Source có chứa dữ liệu user được ghép vào trước khi parse không? Engine có thể dùng expression, filter hoặc helper nào?
2. **HTML rendering/browser interpretation**: chuỗi kết quả có được mã hóa đúng ngữ cảnh khi gửi vào HTML text, attribute, URL, JavaScript hoặc CSS không?

```mermaid
flowchart TD
    A["User input chưa tin cậy"] --> B{"Đưa input vào đâu?"}
    B -->|"Ghép vào template source"| C["Template parser thấy input như cú pháp"]
    C --> D["Engine đánh giá expression / directive"]
    D --> E["Autoescape kết quả đầu ra"]
    B -->|"Truyền như context value"| F["Template source cố định"]
    F --> G["Engine tra biến, input vẫn là dữ liệu"]
    G --> E
    E --> H["HTML response"]
    H --> I["Browser parse HTML và các context liên quan"]
```

**Điểm quan trọng:** Nếu engine đã thực hiện hành động ở bước `D`, mã hóa chuỗi kết quả tại `E` không thể đảo ngược tác dụng đó. Ví dụ một expression có khả năng truy cập dữ liệu hoặc thực hiện side effect có thể đã chạy **trên server** trước khi trang được hiển thị. Mức độ tác động thật sự phụ thuộc engine, objects/helpers được expose, cấu hình sandbox và quyền process.

Đây chính là bài học chung của *Injection Prevention*: phải giữ dữ liệu không tin cậy **ngoài cú pháp của interpreter**, không chỉ xử lý sản phẩm đầu ra sau khi interpreter đã chạy.

## 3. Phân biệt SSTI, XSS và HTML escaping bằng một ví dụ

Trong Jinja2, cú pháp `{{ expression }}` biểu diễn một expression được đánh giá để hiển thị; dấu `{% ... %}` thường dành cho statement/control structure. Một đoạn dữ liệu chứa những dấu này **không tự gây SSTI** khi nó được truyền như giá trị context.

| Tình huống | Dữ liệu được engine xử lý thế nào? | Rủi ro chính |
| --- | --- | --- |
| Source cố định: `<p>{{ name }}</p>`, `name` là dữ liệu | Engine chỉ đánh giá biến `name`; chuỗi bên trong nó không được parse tiếp thành template | Cần auto-escaping/output encoding phù hợp để ngăn XSS |
| Ghép `name` vào source trước `from_string` | Engine nhận toàn bộ chuỗi mới như template source, có thể parse cú pháp trong `name` | **SSTI** |
| Source cố định nhưng dùng `{{ name\|safe }}` với input HTML | Engine không parse input thành template expression, nhưng bỏ HTML escaping | **XSS** có thể phát sinh |
| Source từ người dùng và autoescape bật | Engine vẫn có thể phân tích expression/statement; kết quả sau đó được HTML-escape | **SSTI vẫn có thể tồn tại** |
| Context chứa text `{{ 7 * 7 }}` | Nếu không render lần hai, nó là một chuỗi data | Không tự thành SSTI; vẫn cần encode khi đưa vào HTML |

Ví dụ an toàn hơn (đối với việc **không cho input thành template source**):

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>Xin chào {{ name }}</p>")

untrusted_name = "{{ 7 * 7 }}"
html = template.render(name=untrusted_name)

assert html == "<p>Xin chào {{ 7 * 7 }}</p>"
```

Template được tạo từ **source cố định do lập trình viên kiểm soát**. Giá trị `name` không được parse thêm một lần thành expression. Việc bật autoescape vẫn hữu ích cho HTML: nếu `name` có ký tự HTML đặc biệt, engine mã hóa chuỗi khi render theo cấu hình. Tuy nhiên việc giữ `name` là giá trị mới là điều ngăn input trở thành **template syntax**.

So sánh cùng giá trị khi **ghép vào source**:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
untrusted_name = "{{ 7 * 7 }}"

# KHÔNG AN TOÀN: source template mới phụ thuộc untrusted_name.
template = env.from_string("<p>Xin chào " + untrusted_name + "</p>")
assert template.render() == "<p>Xin chào 49</p>"
```

Cả hai ví dụ đều bật `autoescape=True`. Chỉ ví dụ thứ hai biến dữ liệu thành cú pháp template, nên khả năng engine tính expression không phụ thuộc vào việc bật autoescape.

## 4. Một số lối vào SSTI thường gặp trong ứng dụng

Các điểm cần kiểm tra không chỉ là view HTML chính. SSTI có thể xuất hiện ở nhiều nơi ứng dụng tạo nội dung theo template:

| Điểm vào | Anti-pattern | Thiết kế thay thế |
| --- | --- | --- |
| Flask/Jinja2 | `render_template_string("Hello " + input)` | `render_template("hello.html", name=input)` hoặc source cố định với context |
| Jinja2 trực tiếp | `Environment().from_string(userText)` | Compile template do code quản lý, truyền `userText` làm context |
| Email templates | Nối subject/body user vào **template source** rồi render | Template đã được review; subject/body là dữ liệu |
| PDF/HTML report | Dùng mô tả do user tạo làm đoạn template mới | Template layout cố định; mô tả là một field dữ liệu |
| CMS/theme | Cho editor chỉnh raw template có quyền cao | Trust boundary riêng, giới hạn editor và sandbox/cô lập khi cần |
| I18n và message formatting | Xem chuỗi dịch từ nguồn chưa duyệt như template expression | Quản lý translation catalogue tin cậy, placeholder giá trị rõ ràng |
| Worker từ queue | Nhận field `template` từ message rồi compile | Queue chứa template ID/enum đã được phép, không raw source |
| Template lấy từ DB | Tin `template_text` vì nằm trong DB | Truy vết quyền ghi và nguồn gốc; không compile raw user input |
| LLM workflow | AI tạo “template code” rồi backend render | AI chỉ đề xuất dữ liệu/format enum; code/template phải được duyệt |

Một dữ liệu được lưu bằng prepared statement **không tự được nâng mức tin cậy**. Khi worker đọc lại trường `template_text` từ DB rồi đưa vào `from_string`, đó có thể là **second-order SSTI**: injection xảy ra ở bước sử dụng về sau, không phải bước lưu.

## 5. Jinja2/Flask: source động và context value là hai đường khác nhau

Một ví dụ Flask dễ mắc lỗi:

```python
from flask import Flask, request, render_template_string

app = Flask(__name__)

@app.get("/hello-unsafe")
def hello_unsafe():
    name = request.args.get("name", "")
    # KHÔNG AN TOÀN: name tham gia tạo nguồn template.
    return render_template_string("<p>Xin chào " + name + "</p>")
```

Flask thường tự bật autoescape cho các template được render qua `render_template_string`, nhưng điều đó **không thay đổi thứ tự**: chuỗi source đã được xây từ `name`, rồi engine mới phân tích nó. Nói “Flask đã autoescape nên an toàn” là nhầm chức năng HTML escaping với SSTI prevention.

Thiết kế đúng hơn:

```python
from flask import Flask, request, render_template_string

app = Flask(__name__)

@app.get("/hello-safe")
def hello_safe():
    name = request.args.get("name", "")
    if len(name) > 120:
        return {"error": "INVALID_INPUT"}, 400

    # Template source cố định; name đi vào context.
    return render_template_string("<p>Xin chào {{ name }}</p>", name=name)
```

Trong ứng dụng thật, nên dùng file template được quản lý qua template loader như `render_template("hello.html", name=name)`. Đây là cách dễ tổ chức review, kiểm tra context và hạn chế việc một chuỗi không rõ nguồn gốc bị dùng làm template source.

**Lưu ý:** Ví dụ `hello_safe` giúp ngăn **SSTI do giá trị `name`**. Nó không tự xác minh user có quyền xem dữ liệu khác, và không thể bảo vệ mọi ngữ cảnh HTML/JavaScript nếu sau này developer dùng `|safe` hoặc đặt dữ liệu vào một context không phù hợp. Phòng vệ phải đi cùng **mục đích sử dụng của đầu ra**.

## 6. Auto-escaping diễn ra ở bước nào trong vòng đời template?

Xem một quy trình render đơn giản:

1. Ứng dụng chọn **template source** và cấu hình engine.
2. Engine **parse/compile** cú pháp source thành cấu trúc có thể đánh giá.
3. Engine **evaluate** biểu thức, helper, filter, điều kiện, vòng lặp hoặc lời gọi được cho phép.
4. Đối với các giá trị được chèn vào vị trí đầu ra, **auto-escaping** có thể mã hóa chúng theo HTML.
5. Kết quả cuối cùng được gửi cho browser, email client, PDF renderer hoặc một consumer khác.

Auto-escaping tác động chủ yếu ở bước **4**, không phải bộ lọc quyền hạn ở bước **2–3**. Nếu một helper thực hiện truy vấn, đọc biến môi trường hoặc thay đổi trạng thái trong lúc evaluate, chuyển dấu `<` thành `&lt;` trong output **không thu hồi side effect đó**.

```mermaid
flowchart LR
    A["Nguồn template"] --> B["Parse / compile"]
    B --> C["Evaluate logic / helpers"]
    C --> D["Escape giá trị khi render"]
    D --> E["HTML / email / output"]
    U["Dữ liệu user bị ghép vào source"] -.-> B
    V["Dữ liệu user là context value"] -.-> C
    D -.-> X["Bảo vệ chủ yếu ở output context"]
```

Thứ tự vận hành của các engine có thể được tối ưu hoặc triển khai khác nhau; sơ đồ là mô hình khái niệm để **xác định đúng trust boundary**, không phải khẳng định mọi engine có pipeline nội bộ giống hệt.

### Phép toán không phải HTML

Ví dụ `{{ 7 * 7 }}` không tạo ký tự HTML cần escape. Nếu engine nhận nó trong source, kết quả `49` xuất hiện không liên quan đến việc HTML escaping có bật hay không. Vì vậy **thử một payload chỉ dựa trên thẻ `<script>` không đủ để đánh giá SSTI**: đó chủ yếu là bài kiểm tra HTML/XSS.

### Ký tự template trong value không tự được parse lại

Khi source chứa `{{ message }}` và `message` là chuỗi `"{{ 7 * 7 }}"`, Jinja2 thông thường xuất chính chuỗi đó như dữ liệu; engine **không parse đệ quy** mọi giá trị string thành source template. Nhưng nếu developer tạo một **vòng render thứ hai** bằng cách gọi `from_string` trên output từ vòng trước, dữ liệu có thể lại trở thành source. Đây là một thiết kế nguy hiểm:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

user_value = "{{ 7 * 7 }}"
first = env.from_string("{{ value }}").render(value=user_value)
assert first == "{{ 7 * 7 }}"

# KHÔNG AN TOÀN: biến output vốn chứa dữ liệu user thành template source.
second = env.from_string(first).render()
assert second == "49"
```

Một template đã render thường nên được xem là **nội dung đầu ra**, không phải một nguồn template mới. Nếu sản phẩm cần nhiều bước render, cần xác định **mỗi bước nhận source từ đâu** và không đưa nội dung chưa tin cậy vào bước compile.

## 7. Bật autoescape vẫn cần làm đúng để giảm XSS

Mục tiêu trực tiếp của bài là **auto-escaping không chống SSTI**, nhưng không nên đi đến kết luận ngược rằng autoescape vô ích. Nó là một biện pháp có giá trị ở tầng **output encoding**, khi được cấu hình đúng và dùng đúng ngữ cảnh.

Ví dụ:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ note }}</p>")

html = template.render(note="<strong>Xin chào</strong>")
assert html == "<p>&lt;strong&gt;Xin chào&lt;/strong&gt;</p>"
```

Engine mã hóa chuỗi input theo ngữ cảnh HTML để browser không coi thẻ `<strong>` như markup do developer chủ động viết. Tính năng này cần được giữ bật khi output là HTML, trừ khi ứng dụng có cơ chế xử lý an toàn khác.

### Các điều autoescape không tự bảo đảm

| Đầu ra hoặc thao tác | Tại sao HTML autoescape không đủ? | Bảo vệ tương ứng |
| --- | --- | --- |
| Template source chứa dữ liệu user | Engine parse expression trước output | Không compile template source từ input |
| JavaScript string hoặc mã script nhúng | Context khác HTML text; quy tắc encode khác | Serialize dữ liệu theo JSON/JS context an toàn, tránh ghép source script |
| URL trong `href` hoặc `src` | Escape ký tự HTML không kiểm tra scheme/host | Validate protocol/host/redirect, URL policy, output encoding phù hợp |
| HTML attribute không đặt dấu nháy | Browser parsing có thể thay đổi ý nghĩa | Luôn quote attribute và dùng escaping phù hợp |
| CSS/style context | CSS có cú pháp riêng | Hạn chế giá trị theo allowlist, tránh chèn raw CSS |
| Nội dung đi vào shell, SQL, LDAP, XPath | Các interpreter đó không dùng HTML escaping | Parameterization/escaping đúng ngữ cảnh, API có cấu trúc |
| Chuỗi đi vào LLM prompt/tool | HTML escaping không xác định thứ bậc chỉ thị | Giới hạn tool, kiểm tra quyền ở backend, tách dữ liệu khỏi instruction |

### `safe`, Markup và chế độ tắt escaping

Trong Jinja2, filter `safe` hoặc các đối tượng markup đã đánh dấu là an toàn có thể **bỏ qua HTML escaping** đối với dữ liệu. Ví dụ:

```jinja2
{# KHÔNG AN TOÀN nếu note là HTML chưa được sanitization đáng tin. #}
<p>{{ note | safe }}</p>

{# Với note thông thường: để autoescape xử lý. #}
<p>{{ note }}</p>
```

Nếu ứng dụng cần nhận rich-text HTML, phải sử dụng **HTML sanitizer được cấu hình theo chính sách thẻ/thuộc tính/URL được phép** trước khi đánh dấu kết quả là HTML tin cậy. Sanitizer phải phù hợp với việc hiển thị HTML, không phải một cách “làm sạch template syntax” để biên dịch dữ liệu như template source.

**Quan trọng:** `safe`, `Markup` và tắt autoescape chủ yếu liên quan đến **XSS**. Việc bỏ `safe` không sửa một điểm SSTI mà ứng dụng đang gọi `from_string(userInput)`. Ngược lại, sửa SSTI bằng cách truyền context value nhưng sau đó thêm `|safe` có thể khiến trang vẫn bị XSS.

## 8. Phòng ngừa ở điểm sink: template cố định + context value

Một quy tắc review dễ thực thi:

> Những chuỗi đi vào **template loader, source compiler hoặc expression parser** phải đến từ tập nguồn đáng tin; dữ liệu chưa tin cậy chỉ được cung cấp dưới dạng **giá trị đã kiểm tra** trong context.

Ví dụ dùng template file với Flask:

```python
from flask import Flask, render_template, request

app = Flask(__name__)

@app.get("/report")
def report():
    title = request.args.get("title", "")
    if len(title) > 120:
        return {"error": "INVALID_TITLE"}, 400

    # report.html là file template do ứng dụng quản lý/deploy.
    return render_template("report.html", title=title)
```

Nội dung file `report.html` do developer quản lý (minh họa, không yêu cầu tạo file trong bài):

```jinja2
<!doctype html>
<html lang="vi">
  <body>
    <h1>{{ title }}</h1>
  </body>
</html>
```

Ở thiết kế này, request chỉ ảnh hưởng đến **`title`**, không quyết định toàn bộ template source, tên filter, expression, lệnh include hoặc nơi tải template. Tập file template cần được kiểm soát trong quá trình build/deploy.

### Nếu client muốn chọn giao diện

Cho client chọn một **business key** thuộc enum như `"compact"` hoặc `"detailed"`, rồi map sang **tên template literal**:

```python
from flask import render_template

ALLOWED_LAYOUTS = {
    "compact": "reports/compact.html",
    "detailed": "reports/detailed.html",
}

def render_report(layout_key: str, report_data: dict):
    template_name = ALLOWED_LAYOUTS.get(layout_key)
    if template_name is None:
        raise ValueError("UNSUPPORTED_LAYOUT")

    # report_data là dữ liệu đã được xác thực và phân quyền.
    return render_template(template_name, report=report_data)
```

Không viết `render_template(request.args["template"])` mà không giới hạn tên file, vì nó có thể mở ra vấn đề **chọn template ngoài contract**, lộ thông tin hoặc truy cập template không dành cho caller. Loader có thể có biện pháp xử lý path riêng, nhưng **quyền chọn template nghiệp vụ** vẫn phải được áp dụng tại ứng dụng.

### Giới hạn dữ liệu context

Đừng truyền nguyên object chứa credential, kết nối DB, request internals hoặc service có quyền quản trị vào template chỉ vì “đây là context”. Nếu source template sau này bị kiểm soát, tập object có sẵn sẽ quyết định phạm vi hậu quả. Nên tạo **view model/DTO chỉ chứa trường cần render** như title, bảng số liệu và định dạng đã được phê duyệt.

## 9. Một yêu cầu đặc biệt: người dùng thực sự được viết template

Một số sản phẩm có tính năng **custom email template, theme, report designer hoặc CMS** cho phép editor quản lý source template. Khi đó không thể đơn giản nói “đừng bao giờ render template do user viết”, vì **render custom template là mục tiêu tính năng**.

Đây cần được coi là **khả năng thực thi một ngôn ngữ do người dùng kiểm soát**, không phải chỉ là đầu vào văn bản thông thường. Phải xác định:

1. Ai có quyền **tạo/sửa/phê duyệt** source template?
2. Engine hỗ trợ những expression, filter, function, include và helper nào?
3. Template có thể truy cập object graph, filesystem, network, metadata, environment hoặc secret không?
4. Template chạy dưới identity/credential nào và có thể tạo side effect gì?
5. Có thể giới hạn CPU, memory, recursion, output size và thời gian không?
6. Template có được phân tách **theo tenant**, lưu version và kiểm duyệt trước khi phát hành không?
7. Khi engine hoặc sandbox được cập nhật, có bài test nào để phát hiện hành vi mới không?

### Chọn mức năng lực phù hợp

| Nhu cầu nghiệp vụ | Cách thiết kế nên cân nhắc |
| --- | --- |
| Chỉ thay tên, tiêu đề, màu, logo | Form/JSON schema và template cố định |
| Chọn bố cục từ vài mẫu | Template ID từ allowlist |
| Thêm vùng văn bản định dạng cơ bản | Markdown/HTML sanitizer với tập cú pháp hạn chế |
| Viết template expression có giới hạn | Engine/DSL tối giản, data model hẹp, test và quota |
| Render source template chưa tin cậy | Cần phân tích sandbox/isolation nghiêm ngặt hoặc từ chối nếu không kiểm soát được |
| Chạy code/script thực sự | Mô hình thực thi code không tin cậy trong môi trường cô lập chuyên biệt |

Đừng biến một form cho “đổi lời chào” thành khả năng tùy ý viết source template đầy đủ. Khả năng được cấp nên **ít nhất đủ cho nhu cầu**, không mở rộng chỉ vì engine có thể.

## 10. SandboxedEnvironment có vai trò gì, và giới hạn ở đâu?

Jinja2 có `SandboxedEnvironment` cung cấp các kiểm soát nhằm hạn chế những thao tác/thuộc tính không được phép khi đánh giá template. Điều này có ích nếu sản phẩm cần xử lý template với mức độ tin cậy thấp hơn. Nhưng:

- **Sandbox không phải phép biến input thành văn bản thuần.** Template vẫn được parse và đánh giá trong phạm vi ngôn ngữ nó được phép dùng.
- **Không bảo đảm cô lập OS/process**. Template có thể tiêu thụ tài nguyên hoặc có tác động qua các helper/globals được cung cấp nếu thiết kế sai.
- **Không phải cam kết mọi phiên bản không có cách vượt sandbox**. Phải theo dõi bản vá bảo mật của engine, dependencies và cấu hình.
- **Không thay thế data minimization**. Nếu bạn expose object nhạy cảm hoặc function có side effect vào context, phải xác minh sandbox có thật sự giới hạn việc gọi/truy cập chúng.
- **Không thay thế timeout/quota**. Template có thể tạo đầu ra lớn hoặc thực hiện công việc tốn tài nguyên trong cú pháp hợp lệ.

Ví dụ minh họa cách cấu hình môi trường giới hạn, **không nên coi là sandbox hoàn chỉnh dành cho mã đối kháng**:

```python
from jinja2.sandbox import SandboxedEnvironment

env = SandboxedEnvironment(autoescape=True)

# Chỉ truyền dữ liệu đơn giản; không expose DB connection, request,
# filesystem handles, service objects hoặc helper có side effect.
source = "Xin chào {{ nickname }}"
html = env.from_string(source).render(nickname="Lan")
assert html == "Xin chào Lan"
```

Nếu `source` thật sự đến từ người dùng không tin cậy, ví dụ trên **vẫn thực hiện template code** do user đưa vào, dù engine bị hạn chế. Cần đánh giá mức độ cho phép biểu thức, quotas và isolation trước khi triển khai. Với những template có thể do người dùng đối kháng cung cấp, **cô lập bằng process/container/VM và quyền tối thiểu** thường cần được cân nhắc; không chạy cùng secret hoặc credential production nhạy cảm.

### Không cấp helper mạnh qua globals/filters

Nếu engine được cấu hình một helper như `sendEmail()`, `queryDatabase()` hoặc `readFile()` mà template được tự do gọi, sandbox có thể không ngăn được **hành động đã được ứng dụng chủ động expose**. Giải pháp là chỉ expose helper thuần, read-only, có kiểm tra quyền hoặc không đưa helper vào môi trường template của user. Việc cho phép template gọi “đúng helper” vẫn cần contract, quota và object authorization.

## 11. Cần phân biệt các template engine: một payload không chứng minh mọi hệ thống đều giống nhau

SSTI không có một cú pháp hay mức độ nguy hiểm giống nhau trong mọi engine. Những ký hiệu như `{{ ... }}`, `{% ... %}`, `\${...}` hoặc `<% ... %>` có thể mang ý nghĩa khác nhau tùy engine và nơi nội dung được dùng. Có engine hỗ trợ biểu thức phức tạp và object introspection; có engine hướng đến cú pháp hạn chế; cũng có engine cho phép đăng ký helper mạnh từ ứng dụng.

| Hệ sinh thái | Đặc điểm cần lưu ý khi review | Điểm không nên giả định |
| --- | --- | --- |
| **Jinja2 / Flask** | Cú pháp expression và statement; `Environment.from_string`, `render_template_string`, filters/globals | Autoescape không chặn biểu thức trong source |
| **Django Templates** | Có ngôn ngữ template riêng, tags/filters/context và loader | Không coi mọi cú pháp Jinja2 là hợp lệ; không coi template do user viết mặc nhiên an toàn |
| **Twig (PHP)** | Expression, tags, filters, functions; cấu hình escaping và sandbox | Escaping HTML không tự hạn chế hành vi của template source |
| **FreeMarker / Velocity (Java)** | Template expressions và khả năng tương tác object/model theo cấu hình | Không giả định cùng ngữ nghĩa hoặc khả năng truy cập object như Jinja2 |
| **Thymeleaf (Java)** | Template attributes/expressions theo dialect và cấu hình | Autoescape không thay thế policy kiểm soát source và expressions |
| **Handlebars / Mustache** | Template placeholders/helpers; mức độ logic và quyền phụ thuộc implementation | “Logic-less” hoặc escape mặc định không có nghĩa mọi helper/custom extension vô hại |
| **Liquid và các DSL template hạn chế** | Ngôn ngữ được giới hạn hơn, thường dùng cho customization | Không đồng nghĩa có isolation CPU/memory, không có side effect hay đã bảo đảm authorization |

Nếu một hệ thống sử dụng Django Templates, ví dụ `{{ 7 * 7 }}` của Jinja2 **không phải phép thử có thể chuyển nguyên vẹn** để kết luận SSTI. Cần biết chính xác engine, phiên bản, cú pháp, filter/helper và cách cấu hình. Một payload có giá trị ở công cụ này có thể chỉ là văn bản thuần ở công cụ khác.

**Không đồng nhất SSTI với RCE.** Khi một biểu thức có thể được đánh giá, mức độ ảnh hưởng có thể chỉ là biến đổi nội dung, lộ dữ liệu trong context hoặc tạo tác dụng phụ tùy năng lực của engine. Những trường hợp nguy hiểm hơn cần phân tích riêng về object exposure, sandbox, extension và quyền runtime; không suy ngay rằng engine có thể chạy shell.

### Một câu hỏi quan trọng hơn tên engine

Cho dù công nghệ nào, hãy hỏi: **Ai quyết định template source, và engine được phép làm gì khi evaluate source ấy?** Nếu answer là “request từ người dùng” và “engine có quyền truy cập objects/helpers nhạy cảm”, ranh giới cần được thiết kế lại. Nếu source do ứng dụng quản lý và input chỉ là context data, SSTI do input đó thường được ngăn tại gốc, còn HTML output vẫn cần encode.

## 12. Phân loại biện pháp phòng vệ theo đúng rủi ro

Một số giải pháp thường được nhắc đến cùng nhau nhưng tác động vào các tầng khác nhau:

| Biện pháp | Bảo vệ tốt nhất ở đâu? | Điều không tự giải quyết |
| --- | --- | --- |
| **Template cố định + context value** | Ngăn dữ liệu user trở thành cú pháp template | XSS nếu output không encode đúng; authorization |
| **Auto-escaping HTML** | Giảm XSS khi hiển thị text/HTML phù hợp | SSTI do source động; JavaScript/URL context không đúng |
| **HTML sanitizer** | Giữ một tập thẻ/thuộc tính HTML được phép | SSTI khi đầu vào được compile như template source |
| **Business-key allowlist cho template** | Ngăn client chọn file/template ngoài contract | Lỗi trong template được phép hoặc data exposure |
| **View model/DTO tối thiểu** | Giới hạn dữ liệu và helper mà template thấy | Không sửa một sink compile source chưa tin cậy |
| **Sandbox engine** | Hạn chế một số expression/attribute/function | Không bảo đảm isolation OS và chống DoS tuyệt đối |
| **Isolated process + least privilege** | Giảm thiệt hại khi template không tin cậy thực thi | Không biến source thành data; không tự kiểm tra quyền |
| **Timeout/output quotas** | Hạn chế template ngốn CPU/memory/output | Không ngăn mọi rò rỉ dữ liệu/side effect |
| **CSP** | Giảm một số hình thức XSS ở browser | SSTI phía server |
| **WAF hoặc blacklist ký hiệu** | Có thể phát hiện/chặn một số mẫu tấn công | Không bảo đảm template không parse input, dễ sai ngữ cảnh |

Khi code review, tránh đánh dấu “SSTI đã fix” chỉ vì có `autoescape=True`, filter `escape` hoặc CSP. Cách phòng vệ trực tiếp là **không compile input chưa tin cậy thành source**. Autoescape nên tiếp tục được dùng như **lớp bảo vệ đầu ra**, chứ không thay thế quyết định về nguồn template.

### Input validation vẫn cần, nhưng có vai trò rõ ràng

Validation giúp đảm bảo chuỗi không vượt độ dài, có định dạng email/ID hợp lệ, không chứa những loại dữ liệu ngoài contract. Nhưng những ký tự như `{`, `}`, `%` hoặc `<` có thể xuất hiện hoàn toàn hợp lệ trong văn bản hoặc code sample của người dùng.

Nếu xử lý input bằng cách xóa tất cả ký tự giống cú pháp Jinja2 rồi tiếp tục nối vào source template, hệ thống vẫn giữ **thiết kế sai ranh giới** và có thể bỏ sót biến thể khác. Người dùng nhập một bài viết về template injection hoàn toàn có thể cần hiển thị nguyên văn `{{ 7 * 7 }}`; ứng dụng phải làm được điều đó mà không thực thi nội dung.

## 13. Thiết kế template email, báo cáo và CMS nhiều tenant

### Tình huống: email nhắc thanh toán

Một job gửi email nhận `customerName` và `invoiceAmount`. Developer định ghép chúng vào một mẫu rồi render:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

def email_body_unsafe(customer_name: str, amount: str) -> str:
    # KHÔNG AN TOÀN: customer_name đã trở thành template source.
    source = (
        "<p>Xin chào " + customer_name + "</p>" +
        "<p>Số tiền: " + amount + "</p>"
    )
    return env.from_string(source).render()
```

Thay bằng template do ứng dụng sở hữu và context:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

INVOICE_EMAIL_TEMPLATE = (
    "<p>Xin chào {{ customer_name }}</p>"
    "<p>Số tiền: {{ formatted_amount }}</p>"
)

def email_body_safe(customer_name: str, amount: str) -> str:
    template = env.from_string(INVOICE_EMAIL_TEMPLATE)
    return template.render(
        customer_name=customer_name,
        formatted_amount=amount,
    )
```

Ví dụ dùng HTML email, vì vậy escaping HTML có giá trị để ngăn tên khách hàng thành markup. Với email dạng **plain text**, việc HTML escape có thể không đúng ngữ cảnh về hiển thị, nhưng vẫn tuyệt đối không có lý do đưa tên khách vào source template. Template source cố định là lớp phòng SSTI, còn encoding cần chọn theo **đích tiêu thụ**.

### Tình huống: báo cáo tùy biến theo tenant

Nếu mỗi tenant chỉ được chọn từ một bộ layout đã có, hãy lưu `layout_key` như `"monthly_simple"` hoặc `"monthly_detailed"`, kiểm tra quyền sử dụng layout và map tới template artifact được duyệt. Không để tenant tự gửi raw path/template source rồi render bằng backend có quyền dữ liệu của tất cả tenant.

Nếu tenant có quyền **thiết kế template riêng**, cần mô hình tin cậy và cô lập: source template phải được lưu gắn owner/tenant, được giới hạn ngôn ngữ, không expose object của tenant khác, áp quota khi preview và khi chạy batch, và không dùng cùng quyền truy cập dữ liệu toàn hệ thống. Việc template engine có autoescape chỉ giải quyết một phần XSS trong HTML output của **template được phép chạy**, không xác định quyền được gọi helper hoặc truy cập thông tin.

### Tình huống: nội dung AI/LLM đề xuất

Nếu hệ thống dùng LLM để soạn email, mô tả sản phẩm hoặc nội dung báo cáo, văn bản model sinh có thể bị tác động bởi prompt injection từ dữ liệu nguồn. Không đưa văn bản đó qua `from_string` như source template chỉ vì nó “trông giống một mẫu”. AI nên trả **dữ liệu đã định kiểu hoặc chọn một layout key**; backend kiểm tra schema, tenant và permissions rồi render bằng template cố định.

## 14. Second-order SSTI và những lần render không dễ nhìn thấy

Một ứng dụng có thể lưu chuỗi do user nhập rất an toàn bằng parameterized SQL nhưng tạo lỗ hổng khi một worker đọc lại chuỗi đó:

```mermaid
flowchart TD
    A["User lưu nội dung vào DB bằng prepared statement"] --> B[("DB chứa chuỗi chưa tin cậy")]
    B --> C["Batch job / report worker"]
    C --> D{"Worker dùng chuỗi ở đâu?"}
    D -->|"Context value"| E["Template cố định render dữ liệu"]
    D -->|"Template source"| F["Compile và đánh giá nội dung user"]
    F --> G["Second-order SSTI"]
```

Những trường thường bị bỏ sót gồm `email_layout`, `customFooter`, `reportTitle`, `translationString`, `notificationTemplate` và `printLabel`. Người ghi dữ liệu ban đầu có thể không phải người gọi worker; message queue, webhook và automation có thể khuếch đại ảnh hưởng. Truy vết data flow **từ nguồn tạo dữ liệu tới sink compile template**, không chỉ kiểm tra controller render trực tiếp.

### Template ID khác với template source

Một DB column chứa `template_id = "invoice_v2"` không nhất thiết nguy hiểm nếu backend map nó sang artifact đã review, có kiểm tra quyền. Ngược lại, `template_id` được nối trực tiếp vào đường dẫn loader hoặc được coi như source có thể làm phát sinh vấn đề **template selection**, truy cập tài liệu ngoài phạm vi hoặc SSTI tùy implementation.

Không bỏ qua data-flow chỉ vì tên biến có chữ `templateId`; cần xem **giá trị đó được sử dụng để làm gì**.

## 15. Error handling và observability: đừng làm lộ cấu trúc engine

SSTI có thể gây lỗi cú pháp, undefined variable, lỗi truy cập attribute, lỗi sandbox hoặc exception từ một helper. Khi gặp lỗi, hệ thống không nên phản hồi nguyên stack trace hoặc source template, vì chúng có thể chứa:

- Tên class, method, đường dẫn file template, package hoặc framework version.
- Tên attribute và cấu trúc object/model nội bộ.
- Nội dung context như email, token, định danh tenant hoặc dữ liệu nghiệp vụ.
- Tên helper/filters/globals được expose cho template.
- Đường dẫn filesystem, cấu hình template loader và thông tin triển khai.

Tùy framework, một lỗi template có thể được thể hiện bởi loại exception khác nhau. Với Jinja2, ví dụ thường gặp là `TemplateSyntaxError`, `UndefinedError` hoặc lỗi phát sinh trong lúc gọi helper. Với sandbox, có thể có lỗi do truy cập không hợp lệ. **Không biến mọi lỗi thành một fallback compile raw input** để “cố render bằng được”.

### Phân loại phản hồi

| Sự kiện | Hành vi nên áp dụng |
| --- | --- |
| Input sai kiểu/độ dài hoặc layout key lạ | Reject trước render với lỗi validation ổn định |
| Người gọi không có quyền dùng layout hoặc dữ liệu | Reject authorization trước khi truy cập nội dung |
| Template artifact được deploy có lỗi syntax | Lỗi nội bộ, cảnh báo cho developer; không thử ghép user input vào source khác |
| Template user viết không đạt policy | Từ chối hoặc báo lỗi editor đã được phân quyền, không trả cấu trúc server |
| Render timeout/quá quota | Dừng tác vụ theo deadline và chính sách cô lập |
| Helper bị lỗi hoặc truy cập tài nguyên không được phép | Không nâng quyền và không chuyển sang helper có quyền cao hơn |
| Output chứa dữ liệu chưa được escape trong HTML | Sửa output context/escape/sanitizer; không coi là đã fix SSTI |

Một handler nên phân biệt **invalid input**, **forbidden**, **configuration error** và **render failure**. Việc mọi exception đều được trả `200 OK` kèm trang fallback không có nghĩa kết quả an toàn; cần kiểm tra liệu phần render lỗi đã chạy side effect trước đó hay chưa.

### Logging an toàn

Ghi lại những trường như:

```json
{
  "event": "template.render.failure",
  "correlationId": "req-7c91",
  "templateKey": "invoice_v2",
  "sourceTrust": "application_owned",
  "failureClass": "TEMPLATE_RENDER_ERROR",
  "durationMs": 48,
  "sideEffectsExpected": false
}
```

Tránh log nguyên **template source chưa tin cậy**, raw context, secret hoặc toàn bộ HTML response; cả source và context có thể chứa PII hoặc chuỗi điều khiển log. `templateKey` nên là một ID đã chuẩn hóa và được phép, không phải raw path hay một chuỗi vô hạn do user gửi. Nếu cần log dữ liệu bổ sung để điều tra, giới hạn quyền xem, thời hạn lưu và kích thước.

Metric quan trọng có thể gồm số lần **template key bị từ chối**, số lần compile source động trong hệ thống, tỷ lệ lỗi parser, số lượt render timeout và các sự kiện sandbox policy denied. Số lần render source động tăng bất thường sau một thay đổi code có thể là tín hiệu cần review; metric không thay thế kiểm soát ở sink.

## 16. Ma trận kiểm thử: chứng minh input không trở thành template source

Bộ test nên kiểm tra đồng thời **kết quả render**, **nguồn template**, **việc gọi helper** và **tác dụng phụ**. Không chỉ dựa vào HTTP status hoặc kiểm tra browser có chạy script hay không.

| Test case | Dữ liệu / bối cảnh | Kết quả kỳ vọng |
| --- | --- | --- |
| Văn bản bình thường | `name = "Lan"` | Render đúng text, không có expression ngoài source cố định |
| Dữ liệu chứa dấu template | `name = "{{ 7 * 7 }}"` | Hiển thị literal, không biến thành `49` |
| Dữ liệu chứa block syntax | `name = "{% if true %}..."` | Giữ như dữ liệu, không trở thành control-flow template |
| Dữ liệu chứa markup HTML | `name = "<b>Lan</b>"` | Encode markup trong HTML text khi contract là plain text |
| Dữ liệu có dấu quote/ampersand | `name = "A&B 'test'"` | Encode đúng output context, không hỏng markup |
| Input có dấu `\${...}`, `<% ... %>` | Chuỗi mô phỏng engine khác | Không tự chuyển thành cú pháp của engine khác |
| Input quá dài | Vượt giới hạn được định nghĩa | Reject trước render |
| Template key không thuộc enum | `layout = "../private"` | Không chọn template nội bộ ngoài allowlist |
| Template key thuộc tenant khác | Layout hợp lệ nhưng không được phép | Reject authorization |
| Double-render | Output có `{{ 7 * 7 }}` bị đưa vào `from_string` lần hai | Test phát hiện và chặn nguồn template ở render thứ hai |
| Template engine autoescape bật | Source động chứa expression vô hại | Unit/integration test chứng minh autoescape không phải phòng vệ SSTI |
| `|safe` dùng với text chưa tin cậy | Giá trị chứa HTML | Không render thành HTML trực tiếp nếu chưa sanitize đúng chính sách |
| Helper gọi sai quyền | User template thử gọi helper ngoài policy | Không gọi helper nhạy cảm; không tạo side effect |
| User template chạy quá quota | Vòng lặp/output lớn theo khả năng engine | Deadline/quota/cô lập hoạt động, không gây quá tải dịch vụ |
| Đổi tenant trong context | User A yêu cầu dữ liệu tenant B | Không cấp data B cho view model hoặc helper |
| Template lỗi syntax | Input/template được compile có cú pháp sai | Lỗi được phân loại, không lộ stack trace/secret |
| Template từ DB/queue | Giá trị đã được lưu trước đó chứa syntax | Không compile raw input tại bước sử dụng về sau |
| Dữ liệu từ LLM | AI output chứa fragment template | Chỉ dùng như context data hoặc layout enum được duyệt |

### Unit test tối giản với Jinja2

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ message }}</p>")

# Đúng: marker template nằm trong dữ liệu và không được evaluate.
input_value = "{{ 7 * 7 }}"
assert template.render(message=input_value) == "<p>{{ 7 * 7 }}</p>"

# Đúng: markup nằm trong dữ liệu bị escape theo HTML text context.
assert (
    template.render(message="<script>demo</script>")
    == "<p>&lt;script&gt;demo&lt;/script&gt;</p>"
)

# Chứng minh autoescape không ngăn engine đánh giá SOURCE expression.
unsafe_source = "<p>" + input_value + "</p>"
assert env.from_string(unsafe_source).render() == "<p>49</p>"
```

Unit test trên có hai mục đích rõ ràng:

1. **Xác minh thiết kế an toàn**: input có cú pháp Jinja2 vẫn là context value và được render đúng như văn bản.
2. **Minh họa sai lầm cần tránh**: nếu ứng dụng tạo template source từ chính input, autoescape không ngăn việc evaluate expression.

Ví dụ dùng biểu thức toán học vô hại; không cần thực thi payload truy cập filesystem, environment hoặc mạng để chứng minh sự khác biệt về ranh giới.

### Integration test cho ứng dụng thật

Với Flask/Jinja2 hoặc một engine khác:

1. Tạo template artifact cố định trong môi trường test và cấu hình loader giống production.
2. Gửi request có dấu template, HTML, ký tự đặc biệt, chuỗi rỗng và đầu vào quá dài.
3. Xác nhận handler chọn **đúng template key** và truyền dữ liệu vào context, không dùng `from_string`/`render_template_string` với source từ user.
4. Xác minh HTML response đã được escape đúng ngữ cảnh; nếu có JavaScript/URL/attribute, test riêng cho context đó.
5. Kiểm tra người gọi không thể chọn template hoặc document của tenant khác.
6. Theo dõi fake/spy helpers, DB, filesystem và queue để chứng minh request bị reject **không thực hiện hành động**.
7. Nếu có template editor hợp lệ, test sandbox, object context, quota, timeout, isolation và hành vi khi engine phát sinh lỗi.

Test chỉ thấy chuỗi `{{ 7 * 7 }}` trong response không đủ nếu ở một đường khác (ví dụ email worker) dữ liệu vẫn được compile. Cần theo **từng sink** và mọi bước render, kể cả batch jobs và output được lưu lại.

## 17. Những quan niệm sai về SSTI và auto-escaping

| Quan niệm sai | Cách hiểu đúng |
| --- | --- |
| “Autoescape bật nên không có SSTI.” | Autoescape xử lý output; SSTI xảy ra khi input được parse như template source |
| “Không thấy XSS nghĩa là template an toàn.” | Browser không chạy script không chứng minh server không evaluate expression |
| “Chặn `<script>` là chặn template injection.” | SSTI có thể dùng cú pháp expression không chứa HTML |
| “Dữ liệu đã HTML-escape thì có thể ghép vào template.” | HTML encoding không phải ranh giới cho parser template |
| “Chỉ cần loại bỏ `{{` và `}}`.” | Cú pháp engine có nhiều dạng, biến thể và extension; blacklist không sửa thiết kế |
| “`{{ message }}` sẽ tự render lần nữa nếu message chứa `{{ ... }}`.” | Thông thường context string không bị parse đệ quy; chỉ nguy hiểm khi app đưa nó vào một lần compile mới |
| “Tắt autoescape để tránh SSTI.” | Không sửa SSTI và còn tăng nguy cơ XSS |
| “`|safe` làm nội dung template trở nên an toàn.” | Nó bỏ qua HTML escaping, không kiểm soát biểu thức template |
| “Sandbox bảo đảm không thể gây hại.” | Sandbox giới hạn một số thao tác, không thay thế isolation, quota, data minimization |
| “Template trong DB là nội bộ.” | Quyền ghi DB/source từ request quyết định độ tin cậy; có thể là second-order SSTI |
| “Mọi template engine đều có payload giống Jinja2.” | Cú pháp, khả năng và tác động phụ thuộc engine/configuration |
| “SSTI luôn đồng nghĩa server RCE.” | Hậu quả phụ thuộc quyền engine/context và năng lực thực tế, có thể nhẹ hoặc nghiêm trọng |

### Tại sao “lọc các ký tự nguy hiểm” vẫn chưa đủ?

Một API có thể cần hiển thị tài liệu hướng dẫn lập trình, trong đó có ví dụ `{{ user.name }}` hoặc `{% for x in xs %}`. Nếu cứ cấm dấu ngoặc nhọn, dấu phần trăm và các ký tự khác, chức năng sẽ mất giá trị, đồng thời vẫn không chứng minh đã chặn mọi dạng cú pháp của template engine.

Thay đổi đúng là **cho chuỗi này giữ nguyên vai trò dữ liệu** trong context. Khi muốn tạo một ngôn ngữ template cho người dùng, hãy cung cấp một **DSL/engine bị giới hạn một cách có chủ đích**, với policy và runtime isolation tương ứng, không dựa vào blacklist.

## 18. Checklist code review và bài tập tự đánh giá

### Checklist

1. Có nơi nào lấy nội dung HTTP, queue, DB, file hoặc output AI làm **template source** trực tiếp không?
2. Có ghép chuỗi chưa tin cậy trước `from_string`, `render_template_string` hoặc API compile tương đương không?
3. Các template source được tải từ artifact/deployment/registry đã được duyệt hay từ key/path do client tự chọn?
4. Nếu client được chọn layout, có ánh xạ từ **enum/business key** sang file/template cố định và kiểm tra quyền không?
5. Có render lại output của lần render trước như template source không?
6. Autoescape có bật ở ngữ cảnh HTML phù hợp; có tránh `|safe`/markup trusted với giá trị chưa được sanitize không?
7. Có output nào nằm trong JavaScript, HTML attribute, URL hoặc CSS cần xử lý riêng thay vì chỉ HTML text escape không?
8. Context chỉ chứa view model cần thiết, không expose DB connection, service object, credential hoặc helper mạnh?
9. Nếu template do người dùng viết được cho phép, có policy ngôn ngữ, sandbox/isolation, quota và quyền riêng theo tenant không?
10. Có xem class/module/helper/plugin được expose như **capability** có quyền riêng, không phải dữ liệu hiển thị đơn thuần không?
11. Có kiểm tra version và security updates của template engine, sanitizer, framework và dependencies không?
12. Có test đầu vào chứa cú pháp template, HTML và các trường hợp double-render/second-order không?
13. Khi bị từ chối, có bảo đảm template chưa được compile và helper chưa tạo side effect không?
14. Error response/log có tránh lộ source template, object graph, file paths, stack trace và dữ liệu context không?
15. Dữ liệu sau render đi tiếp vào email, PDF, shell, SQL, LLM hoặc trình duyệt có được xử lý theo **ngữ cảnh interpreter kế tiếp** không?

### Tình huống A — Autoescape bật nhưng vẫn tính biểu thức

Backend dùng `Environment(autoescape=True).from_string("Welcome " + userInput)`. Người dùng nhập `{{ 7 * 7 }}`; response chứa `49`.

**Phân tích:** Đây là bằng chứng đơn giản rằng input đã được parse thành template source. Việc autoescape bật không liên quan đến khả năng đánh giá expression. Sửa bằng source cố định và context, không phải thêm filter `escape` vào chuỗi đầu ra.

### Tình huống B — Không có SSTI nhưng vẫn có XSS

Backend dùng template cố định `<div>{{ comment | safe }}</div>`, còn `comment` từ người dùng.

**Phân tích:** Comment không bị biên dịch thành template source, nên ví dụ không chứng minh SSTI; nhưng `|safe` bỏ HTML escaping và có thể tạo XSS. Bỏ `|safe` khi muốn hiển thị text hoặc sanitize HTML khi sản phẩm cho phép rich text.

### Tình huống C — Template được chọn bằng request

API nhận `templateName` rồi tải một file template bất kỳ theo tên đó. Các file template đều do ứng dụng sở hữu.

**Phân tích:** Dữ liệu chưa chắc trở thành source template tùy ý, nhưng caller có thể chọn file không thuộc phạm vi nghiệp vụ hoặc làm lộ nội dung. Dùng mapping từ key hợp lệ sang file được phép, kiểm tra quyền và giới hạn loader. Không dùng tên file từ client như một quyền truy cập tự động.

### Tình huống D — CMS có custom templates

Sản phẩm cho editor của một tenant viết source template nhưng backend render trong process có quyền truy cập dữ liệu của mọi tenant.

**Phân tích:** Đây là một tính năng thực thi template code chưa đủ tin cậy trong môi trường quyền quá rộng. Autoescape chỉ xử lý một số output HTML; cần giới hạn ngôn ngữ/context, phân quyền dữ liệu, sandbox và isolation, resource quota và kiểm tra nguồn helper.

### Tình huống E — Render lần hai trong worker

API lưu `footer` bằng SQL parameter, trang đầu render `{{ footer }}` như một chuỗi. Worker tạo PDF bằng cách gọi `from_string` trên HTML đầu ra.

**Phân tích:** Việc lưu và render đầu có thể an toàn, nhưng render thứ hai đưa văn bản chứa dấu template trở lại **source**. Đây là một đường second-order SSTI. Cần dùng một template PDF cố định và truyền `footer` như dữ liệu, không compile lại HTML có nguồn user.

## 19. Kết luận cần nhớ

**Auto-escaping không chống SSTI vì nó xử lý giá trị đầu ra, không xác định nguồn nào được phép trở thành template source.** Một biểu thức do người dùng chèn vào source có thể đã được engine đánh giá trước khi bất kỳ chuỗi HTML nào được escape.

Để phòng vệ:

- **Không ghép dữ liệu chưa tin cậy vào template source**; chỉ truyền nó qua context values của template cố định.
- **Giữ auto-escaping đúng ngữ cảnh** để giảm XSS, đồng thời xử lý riêng HTML attribute, URL, JavaScript và các output context khác.
- **Không cho client chọn template/helper tùy ý**; dùng business-key allowlist và view model tối thiểu.
- Nếu phải hỗ trợ **template do user viết**, xem đó là chức năng có năng lực thực thi; giới hạn ngôn ngữ, helpers, dữ liệu và quyền runtime, kết hợp isolation/quota/test.
- **Kiểm thử mọi lần compile và render**, kể cả dữ liệu từ database, queue, email hoặc AI, không chỉ trang HTML trực tiếp.

**Ghi nhớ:** *Autoescape giảm nguy cơ XSS ở nơi hiển thị; phòng chống SSTI phải bắt đầu trước bước parse/compile template.* Chỉ khi dữ liệu chưa tin cậy không thể trở thành cú pháp hoặc một capability vượt quyền thì ranh giới phòng chống injection mới được giữ đúng.
