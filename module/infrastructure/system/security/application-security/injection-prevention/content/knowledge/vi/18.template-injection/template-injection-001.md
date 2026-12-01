# Server-side template injection: khi dữ liệu trở thành mã mẫu ở phía máy chủ

## 1. Server-side template injection là gì?

**Server-side template injection (SSTI)** là lỗ hổng xảy ra khi ứng dụng đưa dữ liệu không tin cậy vào **nguồn mẫu (template source)** hoặc một biểu thức mẫu được engine phía máy chủ phân tích và thực thi. Thay vì được hiển thị như một giá trị thông thường, một phần nội dung do người gửi kiểm soát có thể bị template engine diễn giải như **cú pháp**, ví dụ biểu thức, lời gọi filter, tham chiếu thuộc tính hoặc chỉ dẫn dựng nội dung.

Template engine được sử dụng để sinh HTML, email, thông báo, PDF, báo cáo hoặc tài liệu. Các engine có thể hỗ trợ biến, biểu thức điều kiện, vòng lặp, filter, kế thừa mẫu và khả năng gọi một số object/function do ứng dụng cung cấp. Chính sức mạnh ấy tạo rủi ro nếu **người không đáng tin được viết nội dung mà engine sẽ compile/evaluate**.

Ví dụ một ứng dụng Python dùng Jinja2 để dựng lời chào:

~~~python
from jinja2 import Environment

env = Environment()

# Anti-pattern: tên do client gửi được ghép vào TEMPLATE SOURCE.
def render_greeting_unsafe(user_name: str) -> str:
    template_source = "Hello " + user_name
    return env.from_string(template_source).render()
~~~

Giả sử client cung cấp chuỗi ký tự:

~~~text
{{ 7 * 7 }}
~~~

Trong Jinja2, `{{ ... }}` là biểu thức template. Khi chuỗi này được đưa trực tiếp vào **source** rồi engine parse, kết quả có thể chứa `49` thay vì nguyên văn `{{ 7 * 7 }}`. Đây là một dấu hiệu giáo dục đơn giản của ranh giới dữ liệu/cú pháp bị phá vỡ; **không phải lời khẳng định mọi template engine đều có cùng cú pháp**.

Cách an toàn hơn là dùng **mẫu cố định do server kiểm soát** và truyền `user_name` làm **biến dữ liệu**:

~~~python
from jinja2 import DictLoader, Environment, select_autoescape

env = Environment(
    loader=DictLoader({
        "greeting.html": "<p>Hello {{ user_name }}</p>"
    }),
    autoescape=select_autoescape(enabled_extensions=("html", "xml")),
)

def render_greeting(user_name: str) -> str:
    return env.get_template("greeting.html").render(user_name=user_name)
~~~

Khi truyền `user_name="{{ 7 * 7 }}"` vào hàm an toàn, chuỗi này chỉ được hiển thị như dữ liệu; engine không parse lại giá trị của biến như một template mới. Đối với HTML, autoescaping còn xử lý một lớp rủi ro khác là **HTML injection/XSS**, nhưng không được xem là cơ chế chính ngăn SSTI nếu input đã lọt vào template source.

Bài này thuộc chương **Template injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Mục tiêu xuyên suốt module là giữ dữ liệu ngoài không trở thành lệnh, truy vấn hay cú pháp thực thi ở SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. **Ở SSTI, sink quan trọng là bước compile/render template phía server**.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt *template source*, *template context* và *rendered output*.
2. Nhận diện các kiểu đưa dữ liệu ngoài vào cú pháp template.
3. Phân biệt SSTI với XSS và client-side template injection.
4. Dùng mẫu tin cậy với context variables và output encoding phù hợp.
5. Xử lý bài toán mẫu có lựa chọn động, email, PDF, CMS và preview an toàn.
6. Hiểu giới hạn của autoescaping, sandbox, allowlist và quyền tài khoản render.
7. Thiết kế test có tính xác minh nhưng **không cần payload phá hoại**.

## 2. Template engine hoạt động ra sao?

Một template thường gồm **cú pháp do người phát triển xác định** và **giá trị dữ liệu được điền vào**. Ví dụ template HTML Jinja:

~~~html
<h1>Xin chào {{ display_name }}</h1>
{% if is_member %}
  <p>Cảm ơn bạn đã trở thành thành viên.</p>
{% endif %}
~~~

Trong mẫu trên:

- `{{ display_name }}` là biểu thức template do lập trình viên viết.
- `{% if is_member %}` là cấu trúc điều khiển do lập trình viên viết.
- Giá trị của `display_name`, `is_member` được truyền riêng qua **render context**.
- Kết quả HTML cuối cùng được trả về trình duyệt/email renderer/PDF converter.

~~~mermaid
flowchart TD
    A["Template source tin cậy<br/>do developer/quy trình duyệt quản lý"] --> B["Template engine compile/parse"]
    C["Dữ liệu ngoài<br/>form, DB, webhook, file"] --> D["Schema validation + authorization"]
    D --> E["Context variables"]
    B --> F["Render"]
    E --> F
    F --> G["HTML/email/tài liệu được tạo"]
    H["Dữ liệu ngoài bị nối vào source"] --> I["Template parser đánh giá<br/>cú pháp do bên ngoài kiểm soát"]
    I -. "SSTI" .-> F
~~~

**Ranh giới đáng giữ:** một chuỗi có ký tự đặc biệt hay ký hiệu trông giống cú pháp template vẫn phải là **một value**, trừ khi người dùng đang dùng tính năng *tạo template* được thiết kế và cô lập riêng.

### 2.1. Ba trạng thái cần phân biệt

| Thành phần | Ai nên kiểm soát? | Nguy cơ nếu nhận raw input |
| --- | --- | --- |
| **Template source** | Developer hoặc người biên tập đã được phân quyền và duyệt | SSTI: input trở thành biểu thức/mã mẫu |
| **Render context** | Dữ liệu theo schema, được kiểm tra nguồn và quyền | Lộ dữ liệu nếu cấp context quá rộng; XSS nếu hiển thị sai context |
| **Rendered output** | Engine tạo từ template + context | XSS, HTML injection, unsafe PDF/Markdown consumption, injection ở sink tiếp theo |

Trong các ứng dụng thực, một phần context có thể chứa danh sách đơn hàng, thuộc tính tài khoản, group/role hoặc URL. Những dữ liệu này có thể nhạy cảm. Nếu một template không tin cậy được quyền truy cập toàn bộ context hoặc các object mạnh, hậu quả có thể tăng đáng kể.

## 3. Điểm bắt đầu của lỗ hổng: đưa dữ liệu vào nguồn template

### 3.1. Nối chuỗi trước khi parse

~~~python
from flask import request, render_template_string

# ANTI-PATTERN: không dùng với input từ bên ngoài.
@app.get("/welcome-unsafe")
def welcome_unsafe():
    name = request.args.get("name", "")
    return render_template_string("<h1>Hello " + name + "</h1>")
~~~

Ở đây, giá trị `name` được nối vào source rồi mới gửi cho template engine. Dù chuỗi được dùng trong một đoạn HTML trông đơn giản, bước **render_template_string** vẫn phân tích cú pháp template. Autoescape HTML không đảm bảo chuỗi đã ghép vào source sẽ được xem là dữ liệu.

### 3.2. Truyền biến vào mẫu cố định

~~~python
from flask import request, render_template

@app.get("/welcome")
def welcome():
    name = request.args.get("name", "")
    if len(name) > 100:
        return {"error": "name too long"}, 400
    return render_template("welcome.html", display_name=name)
~~~

Nội dung file `templates/welcome.html` do ứng dụng sở hữu:

~~~html
<h1>Hello {{ display_name }}</h1>
~~~

Flask/Jinja render biến context trong mẫu được chọn từ server, không compile nội dung `name` thành đoạn template mới. Lưu ý vẫn phải chọn encoding HTML đúng vị trí và không sử dụng `|safe` bừa bãi.

### 3.3. Tại sao escape trước khi ghép không phải phương án chính?

Có ba ngữ cảnh khác nhau:

- **Template grammar**: dấu phân cách biểu thức, block và filter của engine.
- **Output HTML**: text node, attribute, URL, JavaScript, CSS hoặc HTML fragment.
- **Ứng dụng/nghiệp vụ**: dữ liệu đó có đúng kiểu, quyền, độ dài và ý định không.

HTML escaping xử lý HTML output context, **không phải một giải pháp tổng quát để biến source template do người dùng kiểm soát thành an toàn**. Ngược lại, nếu chỉ lọc dấu `{` hoặc `}`, bạn có thể phá hỏng dữ liệu hợp lệ mà vẫn không bao phủ mọi delimiter, tính năng và encoding của các template engine khác nhau.

**Nguyên tắc:** giữ nguyên dữ liệu ở vai trò **render variable**; không đưa data vào template source để rồi hy vọng escaping/denylist sẽ bù đắp.

## 4. Những môi trường thường gặp SSTI

SSTI không chỉ xuất hiện trong trang HTML công khai. Những luồng sau cũng đáng rà soát:

| Chức năng | Bước nhạy cảm | Ví dụ dữ liệu ngoài |
| --- | --- | --- |
| Trang chào người dùng | Build template source bằng chuỗi | Display name từ query string |
| Email thông báo | Dựng email template từ giá trị khách hàng | Tên, ghi chú, số đơn, webhook |
| CMS / trang đích | Cho người dùng sửa nội dung được render bằng server engine | Post body, custom snippet |
| Trình dựng báo cáo | Compile mẫu/biểu thức do khách hàng gửi | Tiêu đề, footnote, điều kiện động |
| PDF từ HTML | Dùng engine template trước khi tạo PDF | Nội dung biểu mẫu, phần mô tả |
| Hệ thống hỗ trợ | Tạo preview câu trả lời mẫu | Nội dung ticket hoặc macro |
| Tài liệu đa ngôn ngữ | Lấy bản dịch rồi render lại như template | Chuỗi localization từ nguồn ngoài |
| Tính năng tạo template thật | Người dùng được phép viết cú pháp template | Template source và quyền truy cập context |
| AI-generated output | Mô hình sinh HTML/template “theo yêu cầu” | Nội dung do LLM tạo |
| Background job | Đọc nội dung từ DB, queue, CSV rồi render | Second-order input |

Một trường dữ liệu có thể **được lưu an toàn trong SQL** nhưng sau đó bị đọc ra và compile thành template source. Đây là đường dẫn điển hình của **second-order SSTI**: lỗi không phát sinh ở lúc lưu mà ở lần sử dụng sau.

## 5. Tác động có thể có của SSTI

Mức tác động phụ thuộc vào **engine, phiên bản, các object/function được đưa vào context, sandbox và quyền của process**. Không phải mọi SSTI đều tự động dẫn đến remote code execution, nhưng việc để input điều khiển template grammar thường là một vấn đề nghiêm trọng.

### 5.1. Các lớp tác động

1. **Sai nội dung được render.** Ký tự của người dùng biến thành expression, làm biến đổi dữ liệu hiển thị.
2. **Lộ dữ liệu qua context.** Template có thể được cấp thông tin người dùng, đơn hàng, cấu hình hoặc đối tượng khác không dành cho tác nhân biên tập.
3. **Thao tác ngoài ý định qua template capabilities.** Một số engine hoặc extension cho phép gọi filter, helper, method hoặc truy cập property có tác dụng phụ.
4. **Đọc file/khai thác quyền process trong những cấu hình yếu.** Tùy engine và đối tượng được expose, có thể tạo khả năng truy cập tài nguyên phía server.
5. **Thực thi mã trong các trường hợp có khả năng vượt ranh giới template.** Điều này phụ thuộc engine/runtime và không nên mặc định chỉ vì thấy expression được tính.
6. **Denial of service.** Loop, recursive include, thao tác nặng hoặc output quá lớn có thể tiêu thụ CPU/RAM.
7. **Tác động nhiều tenant.** Nếu worker render có quyền rộng và context chứa dữ liệu nhiều tenant, tác động có thể vượt tài khoản gửi yêu cầu.

### 5.2. Đánh giá mức độ dựa trên thực tế

| Điều quan sát được | Giải thích hợp lý | Chưa thể kết luận |
| --- | --- | --- |
| Chuỗi `{{ 7 * 7 }}` thành `49` trong một engine hỗ trợ cú pháp đó | Có dấu hiệu expression từ input đã được đánh giá | Đã có RCE hoặc đọc file |
| Template trả về thuộc tính context không nên thấy | Có nguy cơ lộ dữ liệu | Mọi dữ liệu server đều truy cập được |
| Template gặp lỗi parse với chuỗi đặc biệt | Có thể có source injection hoặc format mismatch | Chắc chắn đã thay đổi quyền/truy xuất |
| Preview xử lý chậm với mẫu phức tạp | Có thể có khả năng làm quá tải | Dữ liệu đã bị lấy ra ngoài |
| Giá trị chứa `{{...}}` hiển thị nguyên văn | Dữ liệu có thể đã đi qua context variables đúng cách | Toàn bộ hệ thống không có SSTI |

Đánh giá cần kết hợp **code path, engine thực sự dùng, kết quả test và cấu hình triển khai** thay vì dựa trên một payload duy nhất.

## 6. SSTI khác XSS và client-side template injection như thế nào?

Một nội dung nhập từ form có thể tạo các lỗi khác nhau tùy **bộ diễn giải (interpreter)** mà nó đi vào.

| Lỗ hổng | Nơi diễn giải | Ví dụ thiết kế sai | Biện pháp trọng tâm |
| --- | --- | --- | --- |
| **SSTI** | Template engine trên server | Ghép input vào template source rồi render | Trusted template source, data variables, cô lập template không tin cậy |
| **XSS** | HTML/JavaScript trong trình duyệt | Render input vào HTML/DOM không đúng context | Contextual output encoding, safe DOM APIs, sanitizer phù hợp |
| **Client-side template injection** | Template compiler trên browser | User input trở thành client template expression | Không compile input thành template; framework-safe binding |
| **SQL injection** | SQL parser/database | Nối input vào query | Parameter binding, server-controlled SQL structure |
| **Prompt injection** | LLM/agent quyết định hành động theo text ngoài | RAG/tool output được coi như chỉ dẫn có thẩm quyền | Tool ACL, policy enforcement, provenance và kiểm tra quyền |

SSTI có thể xảy ra **trước khi HTML đến browser**. Một chuỗi có thể không gây XSS nhưng vẫn nguy hiểm nếu nó trở thành template expression trên server. Ngược lại, render biến dữ liệu trong mẫu an toàn với SSTI nhưng sử dụng `|safe` sai chỗ hoặc đưa dữ liệu vào JavaScript context không đúng cách vẫn có thể gây XSS.

### 6.1. Autoescaping giải quyết lớp nào?

Autoescaping giúp encode ký tự dữ liệu khi đi vào một số output context, đặc biệt HTML text/attribute trong những điều kiện mà engine hỗ trợ. Nó **không biến việc compile arbitrary template source thành an toàn**.

Ví dụ trong Jinja/Flask, nếu template do server quản lý chứa `{{ comment }}`, autoescaping có thể khiến HTML trong `comment` hiện ra như text. Nhưng nếu developer làm `render_template_string(user_template)`, autoescaping không đảm bảo các biểu thức template trong `user_template` không bị thực thi.

### 6.2. Không dùng `safe`/raw output bừa bãi

Một số engine có filter hoặc helper đánh dấu dữ liệu là “an toàn” để bỏ escaping, như `safe` trong Jinja hoặc các API tương tự ở engine khác. Chỉ dùng chúng cho **nội dung đã có provenance đáng tin và encoding/sanitization phù hợp**, không phải để sửa một lỗi hiển thị bằng cách cấp ngoại lệ cho toàn bộ text từ user.

**Một chỗ sửa SSTI không đồng nghĩa đã sửa XSS**; phải kiểm tra output HTML riêng.

## 7. Cách phòng vệ quan trọng nhất: template bất biến, data biến thiên

Một kiến trúc dễ đánh giá bảo mật có:

1. **Danh sách template được server quản lý**, nằm trong source repository hoặc một kho đã được kiểm soát quyền.
2. **Tên template được chọn từ allowlist/enum**, không nhận đường dẫn arbitrary.
3. **Render context với dữ liệu đơn giản**, không vô tình expose toàn bộ application/session/config/DB connection.
4. **Input validation** theo schema, độ dài, enum, quan hệ dữ liệu và quyền.
5. **Output encoding** theo ngữ cảnh: HTML, attribute, URL, JSON, plaintext email, PDF, v.v.
6. **Không có bước compile/render lại kết quả đã chứa dữ liệu user**.
7. **Quyền thực thi tối thiểu** và monitoring/limits.

~~~mermaid
flowchart LR
    A["Template ID từ client<br/>tập lựa chọn hạn chế"] --> B["Allowlist mapping"]
    B --> C["Template đã kiểm soát nguồn"]
    D["Dữ liệu user"] --> E["Validate + authorize"]
    E --> F["Context object tối thiểu"]
    C --> G["Template engine"]
    F --> G
    G --> H["Output với encoding phù hợp"]
    H --> I["Browser / email / PDF"]
~~~

### 7.1. Dùng allowlist khi client chọn template

Sai:

~~~python
# Không an toàn nếu client chọn arbitrary template path/source.
template = env.get_template(request_data["template_path"])
~~~

An toàn hơn:

~~~python
TEMPLATE_CHOICES = {
    "welcome": "messages/welcome.html",
    "receipt": "messages/receipt.html",
    "reminder": "messages/reminder.html",
}

def select_template(template_key: str):
    if type(template_key) is not str:
        raise ValueError("Invalid template key")

    template_name = TEMPLATE_CHOICES.get(template_key)
    if template_name is None:
        raise ValueError("Unsupported template")
    return env.get_template(template_name)
~~~

Cách này giả định **template directory/loader có nguồn tin cậy**, không cho user sửa template files. Allowlist ngăn client chỉ định template khác ngoài những mẫu cho phép; nó không tự đảm bảo mọi template trong kho đều an toàn.

### 7.2. Đừng dùng logic “cấm dấu ngoặc nhọn”

Nếu input của một người dùng là một đoạn tài liệu hướng dẫn có `{{ name }}`, ứng dụng có thể cần hiển thị nguyên văn các ký tự ấy. Chặn dấu `{` hoặc `}` sẽ làm hỏng dữ liệu hợp lệ và dễ không bao quát được các cú pháp khác. **Đặt dữ liệu vào context variable** giải quyết nguyên nhân gốc tốt hơn.

## 8. Ví dụ hoàn chỉnh Python/Jinja2 với nguồn tin cậy

Giả định ứng dụng gửi email HTML giới thiệu một sản phẩm. Template do developer quản lý; `customer_name` và `product_title` do hệ thống xác minh, có thể chứa ký tự đặc biệt.

~~~python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape

TEMPLATES = {
    "welcome.html": """
        <h1>Xin chào {{ customer_name }}</h1>
        <p>Sản phẩm bạn quan tâm: {{ product_title }}</p>
    """,
}

env = Environment(
    loader=DictLoader(TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_welcome(customer_name: str, product_title: str) -> str:
    if type(customer_name) is not str or not 1 <= len(customer_name) <= 120:
        raise ValueError("Invalid customer name")
    if type(product_title) is not str or not 1 <= len(product_title) <= 240:
        raise ValueError("Invalid product title")

    template = env.get_template("welcome.html")
    return template.render(
        customer_name=customer_name,
        product_title=product_title,
    )
~~~

Các điểm cần hiểu:

- **Template source** chỉ gồm literal do code kiểm soát (`TEMPLATES`).
- Dữ liệu chỉ đi qua `template.render(...)` như variables.
- Autoescape được bật cho HTML, giúp giảm nguy cơ đưa markup từ data vào HTML output.
- `StrictUndefined` giúp phát hiện biến template bị thiếu, **không phải sandbox hay cơ chế chống SSTI**.
- Kiểm tra độ dài và kiểu là *business input validation*, bổ sung cho thiết kế an toàn.
- Nếu render thành **plaintext** hoặc output không phải HTML, chọn escaping/format phù hợp từng trường hợp.

### 8.1. Kiểm thử data không bị parse lại

~~~python
def test_user_input_stays_literal():
    value = "{{ 7 * 7 }}"
    output = render_welcome(value, "Notebook")

    # Chuỗi user xuất hiện như dữ liệu, không bị tính thành 49.
    assert "{{ 7 * 7 }}" in output
    assert "Xin chào 49" not in output

def test_html_is_escaped_in_html_output():
    value = "<b>Khách hàng</b>"
    output = render_welcome(value, "Notebook")

    assert "&lt;b&gt;" in output
    assert "<b>Khách hàng</b>" not in output
~~~

Hai test kiểm tra **hai ranh giới khác nhau**: không biên dịch dữ liệu thành template expression và không coi HTML của người dùng là markup. Chúng chưa bao phủ các template khác, output context khác hoặc đường xử lý report/queue.

### 8.2. Không render hai lần

Một anti-pattern ít rõ ràng là:

~~~python
# Không an toàn khi result chứa text user: render lại như template source.
first_output = env.get_template("welcome.html").render(customer_name=user_name)
second_output = env.from_string(first_output).render()
~~~

Dù lần render thứ nhất dùng context variable, lần render thứ hai **nâng output đã chứa dữ liệu ngoài thành source**. Chuỗi `{{ ... }}` trong user input có thể được đánh giá ở lần hai. Cần loại bỏ bước compile lại, hoặc thay pipeline bằng những phần template được thiết kế rõ ràng từ đầu.

## 9. Flask: so sánh render_template và render_template_string

Trong Flask, `render_template("name.html", **context)` thường tải mẫu từ template loader. `render_template_string(source, **context)` compile **chuỗi source** được truyền vào. **Bản thân API render_template_string không sai** nếu source do developer kiểm soát; nguy hiểm nằm ở việc tạo source từ dữ liệu ngoài.

| Mẫu code | Đánh giá |
| --- | --- |
| `render_template("hello.html", name=user_name)` | Hướng thiết kế tốt nếu file template tin cậy |
| `render_template_string("<p>{{ name }}</p>", name=user_name)` | Nguồn mẫu cố định: về nguyên tắc vẫn giữ data là variable |
| `render_template_string("<p>" + user_name + "</p>")` | Sai: dữ liệu vào template source |
| `render_template_string(request.form["template"])` | Sai nếu endpoint không phải hệ thống authoring template được cô lập |
| `render_template(request.args["page"], ...)` | Cần allowlist và kiểm tra nguồn template; có thể tạo chọn mẫu ngoài ý định |

### 9.1. Dữ liệu trích từ file/DB vẫn không đáng tin

Nếu một email note được lưu bằng SQL parameterized query, việc lưu vào DB có thể an toàn trước SQL injection. Nhưng khi lấy note ra và đưa cho `render_template_string(note)`, nó đã trở thành **template source**. Cơ chế chống SQL injection trước đó **không bảo vệ** sink Jinja.

Cần phân loại dữ liệu theo **nguồn và vai trò hiện tại** chứ không đánh dấu “trusted” chỉ vì nó từng đi qua database.

## 10. Các engine khác và nguyên tắc chung

Template engines khác nhau về cú pháp, giới hạn expression và cách đặt quyền. Không nên lấy một biểu thức của Jinja để kết luận sẽ có cùng hiệu ứng ở Twig, FreeMarker, Thymeleaf, Django templates hoặc Go templates.

| Engine / hệ sinh thái | Tình huống cần review | Hướng sử dụng an toàn |
| --- | --- | --- |
| **Jinja2/Flask** | `from_string` hoặc `render_template_string` nhận user input | Template source cố định; context variables; autoescape HTML |
| **Twig/PHP** | Source/dynamic template từ request hoặc CMS không kiểm soát | Templates đã duyệt; variables; sandbox chỉ trong threat model phù hợp |
| **FreeMarker/Java** | Chuỗi template do user điều khiển được compile | Template từ kho tin cậy, model tối thiểu; hạn chế object exposure |
| **Thymeleaf/Java** | Dynamic fragments, expression/selection trong template source | Template location/expressions do server kiểm soát, không chèn raw expression |
| **Django Template Language** | Render một template string do user điều khiển | Không coi cú pháp template bị giới hạn là sandbox tổng quát |
| **Go html/template** | Parse text user thành template bằng `Parse` | Parse template tin cậy; truyền data qua `Execute` |
| **Handlebars/Mustache** | User-controlled template source hoặc helper có năng lực mạnh | Mẫu cố định, helpers được hạn chế, output escaping theo context |
| **EJS/Nunjucks** | Compile/render source từ chuỗi user | Không cho raw user text làm source; kiểm soát helper và template loader |

**Mức độ rủi ro phụ thuộc engine và extension thực tế.** Có engine hạn chế biểu thức hơn engine khác; điều đó giúp giảm khả năng truy cập một số object nhưng không tự biến việc cho user compile template tùy ý thành an toàn.

### 10.1. Ví dụ Go html/template

~~~go
package example

import (
    "html/template"
    "io"
)

var greeting = template.Must(
    template.New("greeting").Parse("<p>Hello {{.Name}}</p>"),
)

func RenderGreeting(w io.Writer, name string) error {
    data := struct{ Name string }{Name: name}
    return greeting.Execute(w, data)
}
~~~

Đoạn này parse một **literal template do server kiểm soát**, rồi truyền tên như dữ liệu. `html/template` có cơ chế contextual escaping cho HTML trong những ngữ cảnh được hỗ trợ, nhưng không nên đánh dấu các chuỗi người dùng như `template.HTML` để bỏ escaping. Ngoài ra, nếu làm `template.New("x").Parse(userProvidedTemplate)` thì dữ liệu ngoài lại thành **template source**, phải đánh giá theo threat model của tính năng authoring.

### 10.2. Ví dụ Java FreeMarker ở mức thiết kế

~~~java
// Pseudocode về ý tưởng: tên template là allowlist, data model tối thiểu.
String templateName = allowedTemplates.get(requestedTemplateKey);
if (templateName == null) {
    throw new IllegalArgumentException("Unsupported template");
}

Template template = freemarkerConfig.getTemplate(templateName);
Map<String, Object> model = Map.of(
    "customerName", validatedCustomerName,
    "orderNumber", authorizedOrderNumber
);

template.process(model, writer);
~~~

Đây là mô hình sử dụng API; các class/import/config cụ thể phụ thuộc **phiên bản FreeMarker**, template loader, object wrapper, cách escaping output và Java framework. Không cấp toàn bộ request/session/DB connection làm data model nếu template không cần.

## 11. Sandbox template: khi nào cần và tại sao chưa đủ?

Có những sản phẩm mà **khách hàng thực sự được viết template**, ví dụ hệ thống email marketing hoặc công cụ tạo tài liệu. Khi đó, việc “không nhận template từ user” không còn đáp ứng toàn bộ yêu cầu. Cần coi đây là **tính năng chạy chương trình hạn chế**, không phải một chuỗi văn bản thông thường.

Một số engine cung cấp **sandbox mode** hoặc các cơ chế hạn chế truy cập thuộc tính, method, filter, tag và helper. Sandbox có thể giảm năng lực của template không tin cậy nhưng cần thận trọng:

- Một sandbox có thể có **giới hạn/bypass** phụ thuộc phiên bản hoặc extension.
- Context chứa object có method hoặc property nhạy cảm vẫn tạo bề mặt rủi ro.
- Template có thể gây **CPU/memory exhaustion** ngay cả khi không truy cập tài nguyên đặc quyền.
- Những custom filters/helpers có side effects vẫn có thể phá ranh giới.
- Include/import template từ loader không kiểm soát có thể mở rộng quyền.
- Escape HTML và sandbox giải quyết **hai vấn đề khác nhau**.

### 11.1. Kiến trúc đề xuất cho template do user viết

1. **Tách hệ thống authoring** khỏi đường render nội bộ tin cậy.
2. **Dùng DSL/tập tag/biến có giới hạn** khi nhu cầu chỉ là thay thế placeholder và vòng lặp đơn giản.
3. **Chỉ expose dữ liệu cần dùng** cho template; không đưa object framework, request, config hay secret.
4. **Giới hạn nguồn template/include** bằng loader được kiểm soát.
5. **Dùng engine và sandbox được duy trì**, cập nhật bản vá, không tự cho phép attribute/method tùy ý.
6. **Chạy worker cô lập**, có quyền file/network tối thiểu, timeout, CPU/RAM/output limits và concurrency cap.
7. **Áp kiểm tra quyền** trước khi cung cấp dữ liệu tenant cho worker render.
8. **Kiểm tra rendered output** đúng context và giới hạn kích thước.
9. **Audit và quy trình xuất bản** cho template có tác động lớn (email hàng loạt, PDF nhạy cảm, trang public).

Nếu không thể bảo đảm cô lập đủ tốt, cân nhắc **không cung cấp template programming** mà dùng các trường cấu hình, widget/blocks được chọn từ tập đã kiểm soát.

## 12. Không đưa object đặc quyền vào render context

Một template có source không đáng tin trở nên rủi ro hơn nếu context chứa những đối tượng có khả năng thực hiện thao tác:

~~~python
# Anti-pattern: template không đáng tin được cung cấp data model quá rộng.
context = {
    "request": request,
    "app": app,
    "db": database_session,
    "config": settings,
    "user": authenticated_user,
}
~~~

Ngay cả khi engine chỉ cho phép một tập biểu thức, việc expose object giàu hành vi tạo cơ hội tiếp cận những thuộc tính/method ngoài nhu cầu. Hướng tốt hơn là **DTO/dict primitives có schema giới hạn**:

~~~python
# Chỉ dữ liệu cần hiển thị, đã xác minh quyền.
context = {
    "customer": {
        "display_name": validated_display_name,
    },
    "order": {
        "reference": authorized_order_reference,
        "total_minor": authorized_total_minor,
    },
}
~~~

**Context minimization** hữu ích ngay cả đối với template tin cậy: giảm khả năng vô tình in secret qua lỗi trong file mẫu hoặc custom helper. Nhưng với template do user viết, nó **chưa phải toàn bộ sandbox**; vẫn cần giới hạn thực thi và loader.

### 12.1. Dữ liệu nhiều tenant

Một worker render tài liệu cho tenant A không nên nhận danh sách bản ghi của tenant B “cho tiện xử lý”. Bất kể template source có được trust hay không, phải xác thực tài nguyên trước khi tạo context.

Ví dụ: render phiếu thu cho một đơn hàng cần tra cứu bằng `tenant_id` lấy từ phiên đã xác thực và `order_id` đã kiểm tra quyền. Parameter binding ngăn SQL injection ở bước query, còn **authorization** bảo đảm không đưa dữ liệu tenant khác vào context; cuối cùng, template source tin cậy ngăn SSTI.

## 13. Mẫu chọn động, include và template loader

Một thiết kế thường gặp là cho người dùng chọn `template_name`. Đây là lựa chọn **cấu trúc render**, không phải giá trị hiển thị. Phải phân biệt:

- Client chọn **template ID có sẵn** nằm trong allowlist.
- Client chọn **tên file/đường dẫn mẫu** được loader đọc trực tiếp.
- Client gửi **toàn bộ source template** để engine compile.

Ba trường hợp có mức độ tin cậy khác nhau.

### 13.1. Phòng vệ selection và include

- Ánh xạ ID người dùng sang template path cố định.
- Không cho user chọn template của admin, email nội bộ hoặc file nhạy cảm ngoài quyền.
- Loader chỉ đọc thư mục/bundle tin cậy; bảo vệ symlink, quyền ghi và đường dẫn.
- Nếu template cho phép `include`/`extends`, hạn chế các mẫu được import theo chức năng.
- Nếu có thư viện component/template partial, tránh nhận raw path hoặc URL từ client.
- Chặn việc template render lấy nguồn từ remote server nếu nhu cầu không bắt buộc; nếu bắt buộc, đánh giá SSRF và provenance.

**Không dùng escaping HTML để bảo vệ template name**, vì đó là một **đường dẫn hoặc định danh**, không phải HTML text.

## 14. Hai lần render và second-order SSTI

Một hệ thống có thể tạo SSTI dù ở lần đầu dữ liệu chỉ được truyền qua context variable.

~~~python
# Anti-pattern: render lại output đã có data ngoài.
html = env.get_template("wrapper.html").render(note=user_note)
return env.from_string(html).render()
~~~

Nếu `wrapper.html` chứa `{{ note }}` và user note có cú pháp template, lần render đầu có thể đưa chuỗi đó vào output; lần render thứ hai có thể **diễn giải output ấy như source**.

Các tình huống tương tự:

- Email pipeline: một service tạo nội dung, service khác render lại bằng engine.
- CMS lưu body rồi background job compile thành template.
- Hệ thống localization đưa nội dung bản dịch bên ngoài qua engine lần nữa.
- Dịch vụ tạo PDF render HTML một lần rồi dùng một engine template khác.
- Đầu ra AI được lưu thành “template” để chạy lại.

### 14.1. Quy tắc thiết kế

**Khi đã render một nội dung chứa dữ liệu không tin cậy, không tiếp tục biên dịch nó như template source.** Nếu cần nhiều giai đoạn, hãy thiết kế từng giai đoạn với **template tin cậy và dữ liệu tách riêng**, hoặc dùng cấu trúc dữ liệu trung gian (JSON/AST hạn chế) thay vì render text rồi parse lại.

### 14.2. Dữ liệu lưu trong DB không tự đáng tin

Việc sử dụng SQL parameterized query giúp lưu string an toàn trước SQL injection, nhưng khi lấy string đó ra làm template source, ranh giới mới xuất hiện. **Nguồn tin cậy không được nâng cấp chỉ vì dữ liệu đã qua database, queue hay cache.**

## 15. Autoescape, contextual encoding và output sau render

Một ứng dụng phòng được SSTI vẫn có thể gặp **XSS** nếu dữ liệu được hiển thị trong HTML không đúng cách. Vì thế, ngoài việc không compile user input thành template source, cần xét **output context**.

| Output context | Điều cần làm |
| --- | --- |
| HTML text node | Bật HTML autoescape, không dùng raw HTML tùy tiện |
| HTML attribute | Encode attribute đúng context, đặt trong dấu nháy, kiểm soát attribute name |
| URL trong HTML | Kiểm tra scheme/đích; URL policy và attribute encoding |
| JavaScript data | Dùng JSON serialization chuyên dụng, tránh nối text vào JS code |
| CSS | Tránh đưa raw CSS/selector từ input nếu không có sanitizer/allowlist |
| Plaintext email | Không cần HTML encoding như HTML; vẫn cần header safety nếu giá trị vào metadata |
| Markdown | Phải biết Markdown renderer có cho raw HTML hay không |
| PDF/HTML conversion | Render data đúng context, kiểm soát resource loading và external URLs |

### 15.1. Khi render HTML từ dữ liệu đã cho phép rich text

Nếu nghiệp vụ cho phép user soạn rich text, **đừng biến rich text thành server-side template source**. Dùng sanitizer có chính sách tag/attribute/URL rõ ràng tại điểm hiển thị HTML, hoặc lưu một AST rich-text hạn chế rồi render bằng component tin cậy. Sanitizer HTML không thay thế sandbox template và sandbox template cũng không thay thế sanitizer HTML.

### 15.2. Không sửa SSTI bằng CSP

Content Security Policy (CSP) có thể giúp giảm một số đường XSS trên trình duyệt khi cấu hình đúng, nhưng **SSTI diễn ra trên server trước khi CSP có tác dụng**. CSP không phải hàng rào ngăn engine Jinja/FreeMarker/Thymeleaf đánh giá source do user kiểm soát.

## 16. Input validation có vai trò gì?

Validation không thay ranh giới source/data, nhưng vẫn quan trọng:

- Đúng kiểu: field name phải là string, flag phải là boolean, list có giới hạn.
- Giới hạn độ dài để tránh output lớn hoặc CPU/RAM không cần thiết.
- Cho phép một tập template ID, locale, preset và format rõ ràng.
- Từ chối những biến không thuộc schema của tính năng.
- Kiểm tra authorization trước khi đưa dữ liệu nhạy cảm vào context.
- Khi có user-created templates, giới hạn cú pháp/ngôn ngữ, depth, vòng lặp và size của AST theo thiết kế.

**Không nên** biến validate thành một denylist các ký hiệu như `{{`, `{%` hoặc từ khóa có ý nghĩa trong engine. Điều đó vừa dễ sai với phiên bản engine, vừa làm hỏng văn bản hợp lệ có cú pháp mẫu cần được hiển thị nguyên văn.

### 16.1. Khi nào allowlist thực sự hiệu quả?

- **Template selection**: `welcome`, `receipt`, `reminder`.
- **Format**: `html`, `plain` hoặc `pdf` nếu hệ thống hỗ trợ.
- **Locale**: mã ngôn ngữ được ứng dụng công bố.
- **Placeholder keys**: `customer_name`, `order_number`, `total` cho công cụ “điền mẫu” hạn chế.
- **Operation**: tạo preview, gửi bản nháp hoặc xuất PDF với quyền khác nhau.

Allowlist là một quyết định **cấu trúc**. Các giá trị text tự do như họ tên/ghi chú vẫn đi qua context variables, không cần xóa dấu ngoặc để chống SSTI.

## 17. Kiểm thử SSTI một cách an toàn

Không cần payload thực thi lệnh, đọc file hay truy cập secret để chứng minh một input bị parse thành template expression. Hãy dùng **môi trường cô lập**, dữ liệu giả và biểu thức vô hại được engine hỗ trợ.

### 17.1. Ma trận kiểm thử

| Tình huống | Input / điều kiện | Bất biến cần kiểm tra |
| --- | --- | --- |
| Chuỗi giống expression Jinja | `{{ 7 * 7 }}` | Trong data variable: hiển thị nguyên văn, không thành 49 |
| Chuỗi giống block | Text chứa `{% if ... %}` | Không tạo nhánh điều khiển mới từ user text |
| Văn bản có dấu ngoặc | `{{ customer_name }}` trong ghi chú | Không bị compile lại |
| HTML từ user | `<b>hello</b>` | Được encode/sanitize theo output HTML contract |
| Unicode | Tên tiếng Việt, emoji, ký tự kết hợp | Giữ dữ liệu đúng encoding |
| Input quá dài | Chuỗi vượt giới hạn | Bị từ chối trước render |
| Template name ngoài enum | `unknown` hoặc đường dẫn tùy ý | Bị từ chối |
| Content từ DB | Ghi chú đã lưu rồi được dùng trong email | Chỉ là data, không bị render lần hai |
| Context thiếu | Template cần biến không có | Có lỗi rõ ràng, không lộ stack trace |
| Context chứa dữ liệu tenant B | Actor tenant A render tài liệu | Không nhận/trả dữ liệu ngoài quyền |
| User-authored template | Source người dùng soạn | Chạy trong tính năng/sandbox hạn chế, không có object đặc quyền |
| Template loop quá lớn | Dữ liệu array lớn hoặc template phức tạp | Áp resource/time/output limits |
| Log/exception | Lỗi parse hoặc render | Không lộ template source nhạy cảm, token hoặc secret |

### 17.2. Kiểm thử render context bằng Jinja

~~~python
from jinja2 import DictLoader, Environment, select_autoescape

env = Environment(
    loader=DictLoader({
        "message.html": "<p>Ghi chú: {{ note }}</p>"
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
    ),
)

def render_note(note: str) -> str:
    return env.get_template("message.html").render(note=note)

def test_template_like_text_is_data():
    payload = "{{ 7 * 7 }}"
    output = render_note(payload)

    assert "{{ 7 * 7 }}" in output
    assert "Ghi chú: 49" not in output

def test_html_like_text_is_escaped():
    output = render_note("<b>Hello</b>")

    assert "&lt;b&gt;" in output
    assert "<b>Hello</b>" not in output
~~~

Test này chứng minh **đúng đường `render_note`** với Jinja được cấu hình như trên. Không dùng nó để kết luận các endpoint khác hay một engine khác chắc chắn an toàn. Khi sản phẩm dùng template loader, custom filters hoặc autoescape settings riêng, phải kiểm tra đúng cấu hình đó.

### 17.3. Kiểm tra code path thay vì chỉ so sánh output

Một test black-box có thể không quan sát được tất cả đường xử lý. Code review cần tìm:

- `from_string`, `render_template_string`, `Template(source)`, `Parse(source)` hoặc phương thức compile tương tự.
- Phép nối chuỗi, format/interpolation **trước** khi compiler nhận source.
- Render lần hai từ output hoặc từ văn bản đã chứa dữ liệu user.
- Đường chọn template/partial/include động.
- Những custom helpers nhận object mạnh hoặc path tùy ý.
- CMS/email/report jobs chạy với nguồn template có thể sửa bởi người không được phép.

Thay vì chặn theo tên API một cách máy móc, phải biết **argument truyền cho compiler có nguồn từ đâu**. `from_string` với literal cố định có thể hợp lệ; `get_template` với loader do client ghi được vẫn nguy hiểm.

## 18. Tình huống thực tế: preview email nhiều tenant

Giả sử một hệ thống cho phép nhân viên hỗ trợ tạo preview email trước khi gửi. Client gửi:

~~~json
{
  "template_id": "receipt",
  "order_id": "ord_123",
  "note": "Cảm ơn bạn đã đặt hàng"
}
~~~

### 18.1. Thiết kế sai

Backend lấy `note` và nối vào template source trước khi render:

~~~python
# KHÔNG AN TOÀN: note trở thành một phần source template.
source = "<h1>Biên nhận</h1><p>" + request_data["note"] + "</p>"
html = jinja_env.from_string(source).render(order=order_object)
~~~

Nếu note chứa cú pháp biểu thức template, engine có thể đánh giá nó trong context đang chứa `order_object`. Điều này tạo lỗ hổng ngay cả khi note đã được validate là string và được lưu trong DB trước đó.

### 18.2. Thiết kế tốt hơn

Server ánh xạ `template_id` sang một **mẫu đã duyệt**, lấy đơn hàng theo quyền actor và truyền note như một value:

~~~python
TEMPLATE_MAP = {
    "receipt": "emails/receipt.html",
    "reminder": "emails/reminder.html",
}

def preview_email(actor, request_data, order_repo, env):
    template_id = request_data.get("template_id")
    template_name = TEMPLATE_MAP.get(template_id)
    if template_name is None:
        raise ValueError("Unsupported template")

    note = request_data.get("note", "")
    if type(note) is not str or len(note) > 500:
        raise ValueError("Invalid note")

    # Implementation phải xác thực tenant/owner và trả DTO đã giới hạn.
    order = order_repo.find_authorized_order(
        actor, request_data["order_id"]
    )

    template = env.get_template(template_name)
    return template.render(
        order_reference=order.reference,
        order_total_minor=order.total_minor,
        note=note,
    )
~~~

Template `emails/receipt.html` do developer quản lý:

~~~html
<h1>Biên nhận {{ order_reference }}</h1>
<p>Tổng tiền: {{ order_total_minor }}</p>
<p>Ghi chú: {{ note }}</p>
~~~

Cần bật autoescape HTML trong cấu hình engine. `order_repo.find_authorized_order` là API nghiệp vụ minh họa, không phải thư viện có sẵn; implementation phải ràng buộc tenant, owner/role và trạng thái đơn. Nếu `note` cần rich text, dùng sanitizer/AST rich-text có chính sách riêng, không compile thành template.

### 18.3. Những điều cần test

1. `note="{{ 7 * 7 }}"` vẫn là text, không thành `49`.
2. `note` có HTML được xử lý theo output contract.
3. `template_id` ngoài enum bị từ chối.
4. Actor của tenant A không preview đơn hàng tenant B.
5. Dữ liệu order trong context chỉ gồm trường cần cho mẫu.
6. Preview không gửi email, không tạo side effect thanh toán hoặc thay trạng thái.
7. Không render HTML output qua một template engine lần thứ hai.
8. Không log toàn bộ note hoặc data model chứa thông tin khách hàng khi lỗi.

## 19. Kiến trúc cho công cụ “người dùng tự viết template”

Nếu yêu cầu sản phẩm là cho khách hàng **định nghĩa câu chữ và placeholder**, có thể giảm nguy cơ bằng cách **không cho họ viết ngôn ngữ template đầy đủ**.

Ví dụ một template DSL giới hạn:

~~~json
{
  "title": "Đơn hàng của bạn",
  "body_blocks": [
    {"type": "text", "value": "Xin chào"},
    {"type": "field", "name": "customer_name"},
    {"type": "field", "name": "order_reference"}
  ]
}
~~~

Server:

- Validate schema của từng block.
- Chỉ cho `field.name` thuộc enum được cấp phép.
- Kiểm tra quyền truy xuất dữ liệu tương ứng.
- Tạo output bằng renderer riêng, không parse lại raw text thành Jinja/FreeMarker source.
- Áp contextual output encoding.
- Giới hạn số block, độ sâu, output size và thời gian xử lý.

Cách làm này có thể đáp ứng nhiều tính năng cá nhân hóa nội dung mà **không trao một ngôn ngữ lập trình template** cho người biên tập. Nếu vẫn phải cho phép vòng lặp, điều kiện và helper mạnh, yêu cầu isolation và kiểm toán phải tăng tương ứng.

## 20. Phòng thủ theo chiều sâu

| Lớp | Biện pháp | Vai trò |
| --- | --- | --- |
| **Template source** | Chỉ dùng source tin cậy hoặc DSL hạn chế | Ngăn input trở thành template grammar |
| **Input schema** | Type, length, enum, null/empty semantics | Ngăn dữ liệu sai, giảm tải render |
| **Template selection** | Mapping allowlist, loader tin cậy | Ngăn chọn mẫu/đường dẫn ngoài ý định |
| **Render context** | DTO tối thiểu, không expose object mạnh | Giảm dữ liệu/năng lực có thể bị lạm dụng |
| **Authorization** | Tenant/resource/role checks trước context | Tránh đọc nội dung ngoài quyền |
| **Output encoding** | Autoescape và contextual encoding | Giảm XSS khi hiển thị kết quả |
| **Sandbox** | Giới hạn engine, helper, file, network | Giảm tác động nếu cho viết template |
| **Resource limits** | CPU, memory, timeout, output size, concurrency | Chống DoS từ template phức tạp |
| **Dependency hygiene** | Cập nhật engine, extension, loader | Giảm rủi ro lỗ hổng implementation |
| **Observability** | Trace ID, template ID, duration, error category | Điều tra mà không lộ secrets |

**CSP, WAF và denylist ký tự không thay thế những lớp chính này.** WAF có thể hỗ trợ phát hiện một số mẫu tấn công, nhưng không thể bảo đảm rằng dữ liệu không tin cậy sẽ không đi vào template compiler ở tầng server.

### 20.1. Giới hạn quyền process

Nếu một engine có khả năng gọi helpers hoặc truy cập file, quyền của process render sẽ ảnh hưởng mức độ nghiêm trọng. Với user-authored template, cần tính đến filesystem isolation, network restrictions, secrets exposure, CPU/RAM limits và số lượng render đồng thời. Không render arbitrary templates trong cùng process mang toàn bộ quyền và secrets của ứng dụng chính chỉ vì đã bật một cờ sandbox.

## 21. Những ngộ nhận thường gặp

**“Template engine tự escape HTML nên không thể có SSTI.”** Không. HTML escaping xử lý đầu ra HTML; SSTI xảy ra khi dữ liệu bị compile như **template source**.

**“SSTI và XSS là một.”** Không. SSTI chạy trong engine ở server; XSS chạy trong ngữ cảnh trình duyệt. Một luồng có thể gặp cả hai.

**“Chặn `{{` và `{%` là đủ.”** Không. Cú pháp khác nhau giữa engines, có encoding/normalization và chuỗi hợp lệ cần hiển thị nguyên văn. Cách chính là không compile data.

**“`render_template_string` luôn nguy hiểm.”** Không. Truyền literal template source tin cậy và user data qua context có thể hợp lệ; lỗi nằm ở **nguồn nội dung compiler nhận**.

**“`get_template` luôn an toàn.”** Không nếu người dùng được chọn arbitrary template path hoặc loader đọc nội dung do người kém tin cậy có quyền sửa.

**“Có sandbox thì user template không gây hại.”** Không. Sandbox có giới hạn/điểm yếu theo version, và template phức tạp vẫn có thể làm tốn tài nguyên. Cần cô lập, giới hạn context và runtime.

**“Chỉ cần strict input validation.”** Validation theo độ dài/kiểu không tự ngăn `{{...}}` trở thành template expression nếu tiếp tục ghép input vào source.

**“Đã lưu chuỗi bằng prepared SQL nên có thể render lại tùy ý.”** Không. Dữ liệu đi qua SQL an toàn nhưng trở thành SSTI nếu được dùng làm source của template engine.

**“Engine đánh giá một biểu thức số học nghĩa là chắc chắn RCE.”** Không thể kết luận vậy. Nó chứng minh có expression evaluation trong một ngữ cảnh cụ thể; tác động mạnh hơn cần được xác minh qua khả năng engine/runtime và quyền thực tế.

**“Tắt JavaScript trên browser sẽ ngăn SSTI.”** Không. Template được diễn giải ở server trước khi gửi kết quả.

## 22. Checklist code review

1. **Nguồn template source:** có dữ liệu nào từ HTTP, webhook, DB, queue, file, CMS hoặc AI được compile/render thành template source không?
2. **Compiler sinks:** có dùng `from_string`, `render_template_string`, `Template(...)`, `Parse(...)`, eval expression hoặc API tương đương không?
3. **Đường vào:** input được truyền như context variable hay bị nối/interpolate trước khi gọi engine?
4. **Render hai lần:** output đã chứa data user có bị compile thành template mới không?
5. **Template selection:** tên/path/partial/include có allowlist và loader tin cậy không?
6. **Data model:** có expose request, config, DB connection, session, helper đặc quyền hoặc secrets không?
7. **Authorization:** tenant/resource được xác minh trước khi nạp data vào context không?
8. **Output:** autoescape đúng HTML context; URL/JS/HTML attribute và rich text xử lý theo contract chưa?
9. **User-authored template:** có DSL hạn chế hoặc sandbox/worker cô lập, quyền tối thiểu và limits không?
10. **Limits:** độ dài source, AST depth, loops, render duration, output size và concurrency có giới hạn không?
11. **Errors/logs:** có lộ template source, stack trace, data model hoặc secrets khi parse/render lỗi không?
12. **Version:** template engine, sandbox và custom extensions có được quản lý/cập nhật không?
13. **Regression:** có test biểu thức vô hại hiển thị nguyên văn trong data, test HTML escaping và nhiều tenant không?
14. **Sink kế tiếp:** output có được đưa vào SQL, shell, HTML, PDF hoặc LLM/agent mà không kiểm tra context mới không?

## 23. Bài tập vận dụng

### Bài 1 — Tìm đúng trust boundary

~~~python
source = "<h2>Chào " + request.args["name"] + "</h2>"
html = env.from_string(source).render()
~~~

**Yêu cầu:** chỉ ra thời điểm dữ liệu chuyển thành template source. Viết lại bằng template tin cậy và context variable; nêu vai trò riêng của autoescape HTML.

### Bài 2 — Kiểm thử không cần payload nguy hiểm

Ứng dụng dùng Jinja2 để tạo thông báo. Hãy viết test dùng chuỗi `{{ 7 * 7 }}` làm dữ liệu tên người dùng. Kết quả đúng cần giữ nguyên chuỗi hay thành `49`? Tại sao test này không tự chứng minh không có SSTI ở mọi endpoint?

### Bài 3 — Render hai lần

Một service dùng `template.render(note=user_note)` rồi service khác dùng `from_string(rendered_text).render()`.

**Yêu cầu:** giải thích vì sao lần render thứ nhất có thể an toàn nhưng lần thứ hai nguy hiểm. Thiết kế lại pipeline dùng template tin cậy ở mỗi giai đoạn hoặc object dữ liệu trung gian.

### Bài 4 — User-authored template

Một nền tảng cho khách hàng soạn email có điều kiện và vòng lặp. Khách hàng không được xem data của tenant khác.

**Yêu cầu:** đề xuất DSL/allowlist hoặc sandbox, context DTO tối thiểu, quota CPU/RAM/output, quyền filesystem/network và test phân tách tenant.

### Bài 5 — SSTI và XSS

Một ô ghi chú chứa HTML và các ký tự trông giống expression template. Ứng dụng đã sửa lỗi bằng cách đưa ghi chú thành context variable, nhưng template còn có `{{ note | safe }}`.

**Yêu cầu:** phân biệt rủi ro SSTI đã được giảm ra sao, rủi ro XSS còn lại là gì và cách dùng output encoding/sanitization cho HTML phù hợp.

## 24. Tổng kết

**Server-side template injection** xuất hiện khi ứng dụng **nâng dữ liệu không tin cậy thành template source** để engine ở máy chủ diễn giải như biểu thức hoặc chỉ dẫn. Ranh giới bảo vệ quan trọng nhất là: **template structure do code/nguồn tin cậy kiểm soát, còn input ngoài chỉ đi qua render context như dữ liệu**.

Đừng lấy HTML escaping, denylist ký tự hoặc một cờ sandbox làm giải pháp thay thế. Hãy dùng **template cố định/loader tin cậy, mapping allowlist khi chọn mẫu, context tối thiểu, authorization theo tenant/resource, output encoding theo context và kiểm thử không render hai lần**. Nếu sản phẩm thực sự cho người dùng viết template, cần coi đó là tính năng thực thi ngôn ngữ hạn chế, thiết kế DSL hoặc worker cô lập có quyền thấp và giới hạn tài nguyên.

Đây cũng là nguyên tắc xuyên suốt phòng chống injection: dữ liệu an toàn trong SQL không tự an toàn khi đưa vào template; kết quả template không tự an toàn khi đưa vào HTML, shell hoặc agent. **Mỗi lần dữ liệu đi đến một interpreter/sink mới, ứng dụng phải giữ đúng ranh giới dữ liệu–cú pháp và kiểm tra quyền theo ngữ cảnh đó.**
