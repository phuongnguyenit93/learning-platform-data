# Template variable binding: Truyền dữ liệu an toàn vào template cố định

## 1. Template variable binding giải quyết vấn đề gì?

**Template variable binding** là cách truyền giá trị động vào **biến của một mẫu (template) đã được ứng dụng kiểm soát**, thay vì ghép dữ liệu không tin cậy vào **mã nguồn template** rồi yêu cầu template engine phân tích và thực thi toàn bộ. Đây là một nguyên tắc nền tảng trong nhóm **Safe API** để phòng tránh **server-side template injection (SSTI)**.

Ví dụ, một ứng dụng cần hiển thị lời chào theo tên người dùng:

```text
Mẫu do ứng dụng quản lý:  <p>Xin chào {{ name }}</p>
Dữ liệu người dùng:        name = "An"
Kết quả HTML:              <p>Xin chào An</p>
```

Ở đây, `{{ name }}` là **cú pháp đã tồn tại trong template**, còn `"An"` được truyền vào dưới dạng một **giá trị**. Tác giả template quyết định vị trí hiển thị; người dùng chỉ quyết định nội dung tên.

Ngược lại, nếu ứng dụng xây nguồn template bằng phép nối:

```python
from flask import render_template_string

# Không an toàn: dữ liệu được ghép vào template source.
html_source = "<p>Xin chào " + name + "</p>"
return render_template_string(html_source)
```

giá trị `name` có thể chứa ký pháp của engine và được phân tích như **cú pháp template**. Với Jinja, chuỗi thử nghiệm `{{ 7 * 7 }}` khi lọt vào nguồn template có thể bị đánh giá thành `49`, thay vì hiển thị nguyên văn. Ví dụ này minh họa việc dữ liệu đổi vai trò thành biểu thức; tùy engine và cấu hình, khả năng thực thi không mong muốn có thể nghiêm trọng hơn.

Bài này thuộc chương **Safe API** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu các trường hợp dữ liệu không đáng tin cậy bị diễn giải như truy vấn hoặc lệnh trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm của bài là **sự phân tách giữa template source và template variables**, đồng thời giải thích ranh giới của kỹ thuật này khi dữ liệu được chuyển sang HTML, JavaScript, URL hoặc một bộ thông dịch khác.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **template source**, **template context**, **variable binding**, **rendered output** và **output encoding**.
2. Nhận diện nguồn không tin cậy được đưa vào API biên dịch/render template như thế nào để gây SSTI.
3. Sử dụng template cố định và truyền biến theo API của framework, tránh biên dịch input thành nguồn template.
4. Hiểu vì sao binding giúp phòng SSTI nhưng không tự động chặn mọi XSS, URL injection hay rủi ro khi kết quả được parse lần nữa.
5. Thiết kế allowlist cho lựa chọn template, ràng buộc kiểu dữ liệu, phân quyền và kiểm thử hành vi thực tế của engine.

## 2. Phân biệt năm thành phần trong một lần render

| Thành phần | Ý nghĩa | Ai nên kiểm soát? |
| --- | --- | --- |
| **Template source** | Tệp/mã chứa thẻ, biểu thức, điều kiện, vòng lặp của engine | Ứng dụng hoặc tác giả template đã được cấp quyền |
| **Template engine** | Bộ phân tích cú pháp và thực thi quy tắc của template | Framework và cấu hình triển khai |
| **Template context / variables** | Các cặp tên–giá trị dùng để điền vào vị trí đã định nghĩa | Ứng dụng kiểm soát tên/kiểu; dữ liệu có thể đến từ nguồn không tin cậy |
| **Rendered output** | Chuỗi HTML, văn bản hoặc định dạng khác sau render | Kết quả của template + dữ liệu; có thể được parser khác xử lý tiếp |
| **Output context** | Vị trí mà nội dung được sử dụng: HTML text, thuộc tính, JavaScript, URL, CSS... | Quyết định cách escaping, validation hoặc serialization |

Ví dụ Jinja:

```html
<!-- templates/greeting.html: template source -->
<h1>Xin chào {{ display_name }}</h1>
```

```python
from flask import render_template

# Template do ứng dụng sở hữu; biến lấy từ input của người dùng.
return render_template("greeting.html", display_name=untrusted_name)
```

Engine parse cú pháp `{{ display_name }}` từ tệp `greeting.html`, tìm giá trị của biến trong context, rồi tạo đầu ra. **Nội dung của `untrusted_name` không được gửi ngược vào parser như một nguồn template mới** chỉ vì nó chứa các ký tự `{`, `}` hoặc một biểu thức nhìn giống Jinja.

Điểm này khác với **escaping**: binding xác định **dữ liệu đến từ đâu và được đặt vào cấu trúc nào**; escaping kiểm soát **cách ký tự được biểu diễn khi xuất sang ngôn ngữ đích**. Cả hai thường cần dùng cùng nhau.

## 3. Data biến thành syntax tại đâu?

SSTI xảy ra khi nội dung ít tin cậy được chuyển đến chỗ **template engine coi là mã nguồn biểu thức/điều khiển**. Đó có thể là dữ liệu query parameter, form, JSON, nội dung email, một bản ghi database cũ hoặc đầu ra dịch vụ bên thứ ba.

```mermaid
flowchart TD
    A["Dữ liệu không tin cậy"] --> B{"Ứng dụng xử lý dữ liệu thế nào?"}
    B -->|"Nối vào template source"| C["Chuỗi source chứa dữ liệu do client kiểm soát"]
    C --> D["Engine parse cả chuỗi như template"]
    D --> E["SSTI: dữ liệu có thể trở thành biểu thức/chỉ thị"]
    B -->|"Truyền như biến context"| F["Template source được giữ cố định"]
    F --> G["Engine render giá trị vào vị trí đã định"]
    G --> H["Output encoding theo ngữ cảnh đích"]
```

Hai mẫu code sau có khác biệt bảo mật rất lớn:

```python
# NGUY HIỂM: người dùng góp phần viết lại nguồn template.
source = "<p>" + user_text + "</p>"
return render_template_string(source)

# AN TOÀN HƠN: nguồn template cố định, người dùng chỉ cung cấp giá trị.
return render_template_string(
    "<p>{{ user_text }}</p>",
    user_text=user_text,
)
```

`render_template_string` **không tự động nguy hiểm trong mọi trường hợp**. Rủi ro xuất hiện khi đối số chứa **template source do người dùng kiểm soát**, bao gồm nguồn do phép nối/nội suy tạo ra. Mẫu thứ hai giữ nguồn template là một hằng số, nhưng vẫn cần xem xét cấu hình autoescaping, đích đầu ra và các bước xử lý tiếp theo. Với ứng dụng thực tế, template file được quản lý trong repository thường dễ review và kiểm soát hơn template string xây rải rác trong mã.

### 3.1. Thử nghiệm minh họa bằng biểu thức vô hại

Giả sử người dùng nhập:

```text
{{ 7 * 7 }}
```

Với cách ghép dữ liệu vào source, Jinja nhận biểu thức này trong template và có thể tạo ra `49`. Với cách binding, đầu ra văn bản hiển thị ký tự `{{ 7 * 7 }}` theo đúng dữ liệu người dùng nhập; **Jinja không tự chạy thêm một vòng parse trên nội dung biến**.

Đây là phép thử chứng minh ranh giới **source/data**, không phải cách để kết luận mọi rủi ro đã hết. Nếu đầu ra lại được chuyển làm **nguồn template cho lần render thứ hai**, ranh giới sẽ bị phá ở bước sau.

### 3.2. Second-order template injection

Một đoạn giới thiệu có thể được nhận từ form, lưu vào database an toàn, rồi sau này bị nối vào template source:

```python
# Bước 1: chuỗi user_bio được lưu như dữ liệu (ví dụ sử dụng SQL binding).
# Bước 2: lỗi xuất hiện khi dùng lại chuỗi làm nguồn template.
source = "<section class='bio'>" + user_bio_from_db + "</section>"
return render_template_string(source)
```

Việc dữ liệu đã đi qua database **không biến nó thành mã template đáng tin cậy**. Cách làm phù hợp là truyền `user_bio_from_db` vào một template cố định như `<section>{{ bio }}</section>`, đồng thời bảo đảm output encoding đúng ngữ cảnh.

## 4. Ví dụ Flask/Jinja: binding biến đúng cách

Giả sử API lấy `name` từ query parameter và hiển thị lời chào. Một triển khai đơn giản nhưng có hợp đồng đầu vào rõ ràng:

```python
from flask import Flask, abort, render_template, request

app = Flask(__name__)


@app.get("/greeting")
def greeting():
    values = request.args.getlist("name")
    if len(values) != 1:
        abort(400, description="name must appear exactly once")

    display_name = values[0]
    if not (1 <= len(display_name) <= 80):
        abort(400, description="name length is invalid")

    return render_template(
        "greeting.html",
        display_name=display_name,
    )
```

Tệp `templates/greeting.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Lời chào</title></head>
<body>
  <h1>Xin chào {{ display_name }}</h1>
</body>
</html>
```

Ở đây:

- `request.args` nhận dữ liệu từ client, nên phải được coi là **không tin cậy**.
- `getlist` và kiểm tra số lượng tránh trường hợp một lớp xử lý tham số trùng tên khác với lớp còn lại.
- Validation kiểm soát độ dài cho mục đích nghiệp vụ và tài nguyên; **không phải biện pháp chống SSTI chính**.
- `render_template("greeting.html", display_name=...)` dùng template do ứng dụng chọn và truyền nội dung vào **biến context**.
- Với Flask/Jinja và tệp có đuôi `.html` theo cấu hình mặc định, autoescaping HTML được bật; ký tự đặc biệt trong giá trị sẽ được encode phù hợp khi xuất vào HTML text.

**Kiểm tra kỳ vọng:** nếu `display_name` là `<b>An</b>`, trang nên hiển thị đúng chuỗi ký tự đó ở vị trí tên, không thêm một thẻ `<b>` từ input. Nếu `display_name` là `{{ 7 * 7 }}`, trang phải hiển thị chuỗi biểu thức đó, không được tính toán thành `49`.

Kết quả HTML trên wire có thể chứa entity như `&lt;b&gt;An&lt;/b&gt;`; trình duyệt hiển thị nội dung văn bản tương ứng. Không nhất thiết phải giữ nguyên byte ban đầu của HTML sau khi escape, miễn là **ngữ nghĩa hiển thị là văn bản**, không phát sinh phần tử/thao tác ngoài ý muốn.

## 5. Autoescaping và variable binding là hai lớp khác nhau

### 5.1. Binding bảo vệ ranh giới template source

Khi template đã được biên dịch theo source do ứng dụng kiểm soát, biến là dữ liệu đầu vào cho bước render. Điều này ngăn người dùng chủ động thêm một biểu thức Jinja vào **cây cú pháp của template** chỉ bằng cách gửi chuỗi chứa biểu thức.

Tuy nhiên, kết quả của biến có thể được đưa vào **HTML parser của trình duyệt**. Nếu engine không escape HTML, hoặc lập trình viên tắt escaping, dữ liệu vẫn có thể thành cú pháp HTML/JavaScript và dẫn tới **XSS**.

### 5.2. Autoescaping bảo vệ ngữ cảnh HTML phù hợp

Xem template:

```html
<!-- Đúng hướng cho dữ liệu văn bản với HTML autoescaping được bật. -->
<p>{{ comment }}</p>

<!-- Nguy hiểm nếu comment hoàn toàn do người dùng kiểm soát. -->
<p>{{ comment | safe }}</p>
```

Trong Jinja, filter `safe` đánh dấu nội dung là markup đã đáng tin cậy và có thể **bỏ qua HTML escaping**. Khi `comment` đến từ nguồn không tin cậy, `|safe` có thể biến nội dung thành thẻ/thuộc tính HTML có hiệu lực. Đây có thể là **XSS**, dù SSTI đã được phòng ngừa bằng variable binding.

Chỉ dùng cơ chế “safe HTML” khi dữ liệu đã được xử lý bởi **HTML sanitizer phù hợp với chính sách ứng dụng**, và hiểu rõ nguồn được tin cậy tới đâu. Với tên, tiêu đề và lời chú thích chỉ cần hiển thị chữ, tốt nhất giữ nguyên cơ chế autoescaping mặc định.

### 5.3. Không mặc định mọi engine đều escape HTML

Hành vi mặc định khác nhau theo **template engine, framework, phần mở rộng tệp và cấu hình**. Có engine yêu cầu bật HTML escaping thủ công hoặc sử dụng cú pháp interpolation khác để escape. Ví dụ ở Handlebars, `{{name}}` thường HTML-escape theo cơ chế mặc định, còn `{{{name}}}` chèn nội dung không escape.

Khi review công nghệ mới, cần xác minh:

1. Engine có tách template source và data context không?
2. API nào nhận **tệp/tên template**, API nào nhận **nguồn template tùy ý**?
3. Tính năng autoescape có bật với loại đầu ra đang render không?
4. Có filter, triple-mustache, object markup, helper hoặc tính năng nào **vô hiệu hóa escaping** không?
5. Output đang được đặt vào HTML text, thuộc tính, URL, CSS, JavaScript hay được một engine khác parse lại?

Không nên suy ra “có `{{ variable }}` thì chắc chắn an toàn” mà bỏ qua các câu hỏi này.

## 6. Escaping phải khớp với ngữ cảnh đầu ra

HTML autoescaping hữu ích cho **văn bản HTML** và nhiều giá trị **thuộc tính được đặt trong dấu nháy đúng cách**. Nó **không phải cơ chế tổng quát** để đưa chuỗi không tin cậy vào mọi vị trí trong HTML, CSS hoặc JavaScript.

| Đích xuất | Cách xử lý ưu tiên | Sai lầm thường gặp |
| --- | --- | --- |
| **HTML text** | `{{ display_name }}` với HTML autoescape, hoặc DOM `textContent` | Dùng filter `safe` cho chuỗi người dùng |
| **Thuộc tính HTML thông thường** | Tên thuộc tính cố định, giá trị trong dấu nháy, HTML attribute escaping | Cho client quyết định tên thuộc tính hoặc chèn giá trị không quote |
| **`href`/`src`** | Kiểm tra scheme/đích được phép, xây URL có cấu trúc và HTML-escape khi render | Tưởng HTML escaping đã chặn `javascript:` hoặc URL độc hại |
| **Inline JavaScript** | Dùng JSON serialization an toàn cho ngữ cảnh HTML script, hoặc chuyển dữ liệu qua JSON endpoint | Nội suy chuỗi vào literal JavaScript bằng escaping HTML |
| **CSS / `style`** | Chọn class/token/style từ allowlist hoặc dùng API CSS phù hợp | Nối CSS tùy ý do người dùng gửi |
| **HTML phong phú được phép** | HTML sanitizer có allowlist thẻ/thuộc tính/giao thức, kết hợp bảo vệ ở bước render | Coi replace/regex tự viết là sanitizer đầy đủ |
| **Tên thẻ, tên thuộc tính, biểu thức template** | Chỉ cho phép lựa chọn do ứng dụng định nghĩa | Cho dữ liệu viết trực tiếp cấu trúc HTML/template |

### 6.1. Giá trị thuộc tính và tên thuộc tính là hai vấn đề khác nhau

Ví dụ trong template HTML:

```html
<!-- Tên thuộc tính do ứng dụng quyết định, giá trị được escape. -->
<input type="text" value="{{ display_name }}">

<!-- Không nên cho input quyết định tên thuộc tính hoặc mã event handler. -->
<button {{ user_attribute }}="{{ user_value }}">Thực hiện</button>
<button onclick="{{ user_action }}">Thực hiện</button>
```

Ngay cả khi `user_value` được escape, việc cho client chọn tên thuộc tính hoặc nội dung event handler có thể khiến dữ liệu được diễn giải như mã JavaScript. Giải pháp là **thiết kế giao diện cho lựa chọn nghiệp vụ hữu hạn**, ánh xạ chúng sang những thuộc tính/class/hành vi cố định.

### 6.2. Giá trị URL cần kiểm tra ý nghĩa ngoài HTML encoding

```html
<!-- Việc escape ký tự HTML không tự xác nhận scheme của URL. -->
<a href="{{ destination_url }}">Mở tài liệu</a>
```

Nếu `destination_url` do client điều khiển, ứng dụng phải quyết định **scheme, host, đường dẫn, kiểu liên kết** nào hợp lệ. Chẳng hạn, một trang nội bộ chỉ cho chuyển đến `/help` hoặc `/profile` có thể dùng mapping:

```python
DESTINATIONS = {
    "help": "/help",
    "profile": "/profile",
}

destination_key = request.args.get("destination", "help")
destination_url = DESTINATIONS.get(destination_key)
if destination_url is None:
    abort(400, description="Unsupported destination")

return render_template("menu.html", destination_url=destination_url)
```

Trong cách này, URL cuối cùng lấy từ **hằng số do ứng dụng quản lý**. Với liên kết ngoài, cần kiểm tra thêm scheme như HTTPS, hostname và các giới hạn nghiệp vụ; HTML escape chỉ là lớp biểu diễn khi đưa URL vào thuộc tính.

### 6.3. Dữ liệu cho JavaScript: dùng serializer phù hợp

Mẫu nguy hiểm:

```html
<!-- Không dùng interpolation HTML thông thường để tự tạo JavaScript string. -->
<script>
  const displayName = "{{ display_name }}";
</script>
```

Đoạn này dùng một dữ liệu HTML-escaped ở vị trí **JavaScript string literal**, vốn có quy tắc thoát ký tự khác. Với Flask/Jinja, nếu ứng dụng có nhu cầu cụ thể về dữ liệu trong phần `<script>`, có thể dùng filter `tojson`:

```html
<script>
  const profile = {{ profile_data | tojson }};
  // profile_data là object dữ liệu, được serialize thành JSON literal.
</script>
```

`tojson` của Jinja được thiết kế để tạo JSON an toàn cho những ngữ cảnh HTML script được hỗ trợ. Không tự áp dụng kết quả vào **thuộc tính HTML trong dấu nháy kép**: những vị trí này có quy tắc riêng. Nên ưu tiên **JavaScript ngoài tệp HTML** cùng API JSON hoặc một cơ chế truyền dữ liệu được framework hỗ trợ, giúp giảm việc trộn dữ liệu vào mã script và dễ áp dụng Content Security Policy (CSP).

## 7. Tránh dynamic template source và dynamic template selection

### 7.1. Không lấy template source từ request

Mẫu cần loại bỏ:

```python
# NGUY HIỂM: source template do client cung cấp.
source = request.args.get("template", "")
return render_template_string(source)
```

Thay vì cho người dùng gửi cú pháp Jinja, hãy cung cấp các thao tác có ý nghĩa: “chọn mẫu email chào mừng”, “chọn giao diện báo cáo tóm tắt” hoặc “chọn locale”.

### 7.2. Template name cũng cần kiểm soát

Ngay cả khi không cho người dùng gửi **source**, mã chọn template file trực tiếp từ input vẫn có thể mở ra hành vi ngoài ý định:

```python
# Không nên để giá trị tùy ý từ client làm tên/path template.
return render_template(request.args["view"], data=report_data)
```

Tùy engine, cấu hình loader và quyền tệp, tên template tùy ý có thể dẫn đến truy cập nhầm template, tiết lộ dữ liệu hoặc chọn template thực thi logic khác dự kiến. Nên dùng **allowlist tên mẫu do ứng dụng quản lý**:

```python
REPORT_TEMPLATES = {
    "summary": "reports/summary.html",
    "detail": "reports/detail.html",
}

view_key = request.args.get("view", "summary")
template_name = REPORT_TEMPLATES.get(view_key)
if template_name is None:
    abort(400, description="Unsupported view")

return render_template(template_name, report=report_data)
```

Khi đó, người dùng chỉ chọn **một mã nghiệp vụ**, còn server quyết định template thực tế. Việc chọn template không thay thế **authorization**: nếu mẫu `detail` hiển thị dữ liệu cần quyền cao hơn, ứng dụng phải kiểm tra quyền đối với dữ liệu trước khi render.

### 7.3. Include, extends, macros và filters

Engine như Jinja cung cấp `include`, `extends`, macro và filter để tái sử dụng template. Các cơ chế này rất hữu ích khi **đường dẫn và logic template nằm trong source do ứng dụng kiểm soát**. Cần tránh cho input quyết định expression/câu lệnh trong những cấu trúc đó hoặc chọn tùy ý các helper có quyền cao.

Ví dụ: `{% include template_name %}` là cú pháp hợp lệ, nhưng nếu `template_name` đến từ input tùy ý, chính sách chọn tài nguyên template đã trở thành một bề mặt cần validation. Dùng allowlist hoặc tách template thành các nhánh cố định theo quyền.

## 8. Không đưa dữ liệu đã render trở lại thành template source

**Tái phân tích cú pháp (reparsing)** có thể làm mất tác dụng của binding. Ví dụ sau thoạt nhìn dùng biến đúng cách ở bước đầu, nhưng lại coi **kết quả render** là nguồn template mới:

```python
from flask import render_template_string

first_pass = render_template_string(
    "<p>{{ user_text }}</p>",
    user_text=user_text,
)

# LỖI: render lại văn bản đã có nội dung user.
return render_template_string(first_pass)
```

Nếu `user_text` có cú pháp template, lượt đầu có thể hiển thị nó như dữ liệu, nhưng lượt sau có thể parse biểu thức đó. Không dùng kiểu “render hai lượt để điền biến còn thiếu” khi dữ liệu không tin cậy đã được đưa vào kết quả trung gian.

Một lỗi tương tự xảy ra khi biến đã escape ở HTML được đưa sang engine khác mà không áp dụng bảo vệ đúng ngữ cảnh. Ví dụ:

- Chèn một chuỗi đã render vào `innerHTML` của trình duyệt thay vì dùng `textContent` khi muốn hiển thị văn bản.
- Dùng template HTML để sinh một câu SQL rồi gửi nguyên câu SQL đó cho database.
- Render template để tạo lệnh shell, LDAP filter hoặc biểu thức XPath, khiến nội dung trở thành cú pháp của **bộ diễn giải tiếp theo**.
- Dùng một đoạn tài liệu chứa chỉ thị do nguồn ít tin cậy cung cấp làm system instruction cho tác vụ LLM.

**Ranh giới đúng phụ thuộc bộ diễn giải đích.** Template variable binding chỉ đảm bảo dữ liệu không được parse thành **source của cùng template engine** trong vòng render đó. Nó không miễn trừ trách nhiệm bảo vệ sink ở những bước sau.

## 9. So sánh template variable binding với prepared statement

Kỹ thuật này tương tự một nguyên lý của **parameterized SQL**: tách **cấu trúc do ứng dụng định nghĩa** khỏi **giá trị do người dùng gửi**. Tuy nhiên, cơ chế an toàn ở từng công nghệ khác nhau và không nên đồng nhất hoàn toàn.

| Đích | Cấu trúc do ứng dụng quyết định | Truyền giá trị bằng | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Jinja/Flask template** | Tệp hoặc source template cố định | Context arguments như `name=...` | Cần escaping đúng output context; không render lại nguồn |
| **SQL** | SQL cố định, placeholder thích hợp | Driver binding, prepared statement | Placeholder áp dụng cho **giá trị**, không thay identifier/keyword |
| **NoSQL** | Filter/pipeline do server xây từ schema được phép | Trường dữ liệu có kiểu, không cho object tùy ý thành operator | Phải xác minh kiểu, toán tử, cấu trúc và độ sâu |
| **OS command** | Executable và thao tác được server chọn | Mảng đối số, không qua shell | Chặn option injection và giới hạn quyền/tài nguyên |
| **LDAP/XPath** | Biểu thức/filter đã định nghĩa | Escape hoặc binding đúng ngữ pháp đích | Không dùng HTML escaping thay escaping cho filter/truy vấn |
| **LLM/agent** | Nhiệm vụ và quyền công cụ do ứng dụng quyết định | Nội dung từ nguồn ngoài trong vùng dữ liệu, giới hạn quyền | Không có cơ chế đảm bảo cú pháp cứng tương đương prepared statement |

**Phản ví dụ:** tạo SQL bằng template vẫn có thể gây SQL injection:

```python
# Không an toàn: template chỉ tạo ra SQL text, database vẫn parse kết quả.
sql_text = render_template_string(
    "SELECT id FROM users WHERE email = '{{ email }}'",
    email=user_email,
)
rows = conn.execute(sql_text).fetchall()
```

Ngay cả khi `email` đã được HTML-escape, **HTML escaping không phải SQL escaping**, và cách thiết kế này không bảo đảm tách dữ liệu khỏi cú pháp SQL. Phương án đúng:

```python
rows = conn.execute(
    "SELECT id FROM users WHERE email = ?",
    (user_email,),
).fetchall()
```

Nếu phải tạo báo cáo HTML dựa trên kết quả truy vấn, thực hiện SQL bằng binding trước, sau đó truyền **kết quả** cho template HTML dưới dạng context data. Mỗi sink được bảo vệ bằng cơ chế riêng.

## 10. Dữ liệu đưa vào template có thể là object, nhưng không tự đáng tin

Context không nhất thiết chỉ gồm string:

```python
return render_template(
    "profile.html",
    profile={
        "display_name": untrusted_display_name,
        "city": untrusted_city,
    },
)
```

```html
<h2>{{ profile.display_name }}</h2>
<p>{{ profile.city }}</p>
```

Ở đây, việc truyền object giúp tổ chức dữ liệu. Tuy nhiên:

- Không truyền nguyên một object đến từ request và kỳ vọng engine tự kiểm tra schema, quyền và các field nhạy cảm.
- Không đưa secret, token, session nội bộ hoặc object có quyền cao vào context nếu template không cần dùng đến.
- Không cho người dùng điều khiển **tên biến**, **helper**, **filter**, **template path** hoặc **callable** thực thi logic đặc quyền.
- Nếu engine cho phép truy cập thuộc tính hoặc gọi hàm trên object, template **do ai viết** và **object chứa gì** trở thành quyết định bảo mật. Với template không đáng tin cậy, cần cách ly nghiêm ngặt hơn.

Binding giá trị vào template **do ứng dụng sở hữu** phù hợp với use case hiển thị dữ liệu. Nếu sản phẩm cho phép bên ngoài **tự viết template**, bài toán thay đổi: người viết có thể chủ động tạo cú pháp template. Khi ấy, cần thiết kế hệ thống biên tập giới hạn tính năng, không trao đối tượng/quyền nhạy cảm, sandbox/cách ly tiến trình và ngân sách thời gian/bộ nhớ. Sandbox của engine, nếu có, không nên được coi là ranh giới bảo mật duy nhất.

## 11. Quy trình xây dựng một API render an toàn

### Bước 1: Xác định nguồn và mục đích dữ liệu

Nguồn có thể là query parameter, form, JSON body, webhook, record database, tài liệu truy xuất hoặc phản hồi công cụ. Dù đã lưu trữ hoặc đã đi qua một dịch vụ khác, dữ liệu vẫn cần được xem xét theo **mức độ tin cậy thực tế**.

Ví dụ API chỉ cần `display_name` cho lời chào. Đây là giá trị văn bản, không phải biểu thức Jinja hay quyền chọn file template.

### Bước 2: Kiểm tra hợp đồng đầu vào

Xác định kiểu, độ dài, số lượng, định dạng và ý nghĩa nghiệp vụ. Với `display_name` có thể cho phép dấu nháy, dấu ngoặc nhọn và ký tự Unicode hợp lệ. Không nên cấm mọi ký hiệu giống cú pháp template để chữa cháy SSTI; cần sửa **cách dữ liệu đi vào engine**.

### Bước 3: Chọn template cố định hoặc từ allowlist

Ứng dụng dùng `greeting.html`, `profile.html` hay một template được ánh xạ từ enum như `view=summary`. Người dùng không được đưa nguyên nguồn template vào API biên dịch.

### Bước 4: Tạo context data tối thiểu

Chỉ truyền các biến mà mẫu cần, lấy dữ liệu bí mật ra khỏi context khi không cần thiết. Nếu template hiển thị thông tin tenant/user, ứng dụng phải xác thực và kiểm tra quyền trước khi truy xuất và render.

### Bước 5: Bật cơ chế escaping đúng output context

Trong HTML text, bật HTML autoescape. Với URL, kiểm tra scheme và đích. Với JavaScript, sử dụng serializer như `tojson` trong ngữ cảnh được hỗ trợ. Với rich HTML, chỉ chèn markup đã qua sanitizer phù hợp; hạn chế các đường đánh dấu `safe`.

### Bước 6: Không render hoặc đánh giá lại giá trị kết quả

Sau khi render, gửi output tới đích được thiết kế. Nếu còn một bộ parser khác, áp dụng biện pháp bảo vệ tương ứng ở sink đó. Tránh render lại HTML/template đã chứa dữ liệu người dùng.

### Bước 7: Đặt giới hạn tài nguyên và quan sát lỗi

Giới hạn kích thước chuỗi, số lượng phần tử trong danh sách, độ sâu dữ liệu và thời gian xử lý theo nghiệp vụ. Không để lỗi engine hiển thị stack trace, source code hoặc biến nhạy cảm ra response. Log loại template, request ID và dạng lỗi ở mức cần thiết, hạn chế ghi thẳng dữ liệu cá nhân hoặc bí mật.

## 12. Các lỗi phổ biến và cách sửa

| Mẫu lỗi | Vì sao có rủi ro? | Cách khắc phục |
| --- | --- | --- |
| `render_template_string(prefix + user_text)` | Input trở thành một phần nguồn template | Giữ source cố định; truyền `user_text` qua biến |
| `env.from_string(user_template)` | Client được quyền đưa cú pháp cho engine | Chỉ cho chọn template trong allowlist; thiết kế riêng nếu phải hỗ trợ template do người dùng viết |
| `render_template(request.args["view"])` | Tên/path template chịu ảnh hưởng trực tiếp từ client | Ánh xạ enum sang tên tệp cố định |
| Biến `comment` không tin cậy được đánh dấu `safe` | Bỏ HTML escaping, có thể gây XSS | Dùng autoescape; sanitize HTML nếu thực sự cần |
| `<a href="{{ url }}">` với URL tùy ý | HTML escape không chặn scheme/đích không được phép | Validation scheme/host/đường dẫn hoặc mapping |
| `<script>const x = "{{ value }}";</script>` | Trộn HTML escaping với ngữ pháp JavaScript | JSON serializer an toàn cho script hoặc JSON endpoint |
| Render hai lần trên kết quả đã có user input | Lần sau có thể parse input như template source | Chỉ render một lần theo cấu trúc đã định |
| Template tạo câu SQL rồi `execute` | Template binding không phải SQL parameterization | Prepared statement và binding ở driver |
| Tắt escaping trên toàn ứng dụng để hiển thị markup | Mọi điểm render thành bề mặt XSS | Khôi phục escaping; xử lý rich text có sanitizer |

### Một tình huống cần phân biệt rõ

`render_template("hello.html", name=name)` với `name` chứa `{{ 7 * 7 }}` là **an toàn hơn trước SSTI** nếu template source không bị thay đổi. Nhưng nếu template sử dụng `{{ name | safe }}`, người dùng vẫn có thể kiểm soát HTML phát sinh. Đây là **hai lớp rủi ro ở hai parser khác nhau**:

1. **Template parser phía server:** dữ liệu có trở thành cú pháp Jinja không?
2. **HTML/JavaScript parser phía client:** dữ liệu sau render có trở thành markup hoặc mã thực thi không?

Phòng vệ phải trả lời cả hai câu hỏi.

## 13. Kiểm thử template variable binding

Kiểm thử nên đo **hành vi tại API render và output thật**, không chỉ kiểm tra rằng một hàm được gọi.

### 13.1. Ma trận ca thử

| Input và tình huống | Kỳ vọng |
| --- | --- |
| `name=An` | HTML hiển thị lời chào đúng |
| `name={{ 7 * 7 }}` | Hiển thị biểu thức dưới dạng văn bản, không tính thành `49` |
| `name=<b>An</b>` | Hiển thị ký tự thẻ, không phát sinh thẻ HTML từ input |
| `name=O'Connor` | Tên chứa dấu nháy được hiển thị đúng, không lỗi template |
| `name` bị thiếu hoặc lặp lại | API xử lý theo hợp đồng, ví dụ trả 400 |
| `name` dài quá giới hạn | Request bị từ chối, không ảnh hưởng quá mức tới tài nguyên |
| `view=unknown` | Không truy cập template ngoài allowlist |
| `destination_url` dùng scheme không được hỗ trợ | Không render thành liên kết có hành vi không mong muốn |
| Rich text chứa thẻ/thuộc tính không được phép | Sanitizer loại bỏ hoặc vô hiệu hóa phần nguy hiểm |
| Kết quả render được đưa tới template lần thứ hai | Test kiến trúc phát hiện và loại bỏ luồng reparsing |
| Template nguồn chứa filter `safe` trên trường không tin cậy | Code review/test phát hiện đường bỏ escaping |
| Đầu ra được chèn vào JavaScript | Dùng serializer phù hợp, không nối chuỗi làm JS literal |

### 13.2. Ví dụ kiểm thử với Flask test client

Giả sử route `/greeting` và template `greeting.html` ở mục 4 đã được cấu hình trong cùng ứng dụng Flask:

```python
from urllib.parse import urlencode


def test_template_expression_is_data(client):
    query = urlencode({"name": "{{ 7 * 7 }}"})
    response = client.get("/greeting?" + query)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "{{ 7 * 7 }}" in html


def test_html_is_escaped(client):
    query = urlencode({"name": "<b>An</b>"})
    response = client.get("/greeting?" + query)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "&lt;b&gt;An&lt;/b&gt;" in html
    assert "<b>An</b>" not in html


def test_duplicate_name_is_rejected(client):
    response = client.get("/greeting?name=An&name=Binh")
    assert response.status_code == 400


def test_name_length_limit(client):
    response = client.get("/greeting?" + urlencode({"name": "A" * 81}))
    assert response.status_code == 400
```

Trong ví dụ, `client` là fixture tạo từ `app.test_client()`. Chi tiết ký tự entity có thể phụ thuộc engine/version, nên test ngoài thực tế có thể kiểm tra thêm DOM đã parse và quy tắc hiển thị thay vì chỉ đối chiếu chuỗi HTML. Test phản hồi 400 và các giới hạn tài nguyên phải bám theo hợp đồng API đã công bố.

### 13.3. Kiểm thử những lớp xử lý tiếp theo

Nếu nội dung template có `href`, `script`, HTML phong phú hoặc dữ liệu được dùng cho API khác, cần bổ sung:

1. Kiểm tra URL scheme/host/route theo chính sách trước khi render.
2. Kiểm tra nội dung ở HTML text hay attribute không tạo thêm node/thuộc tính sự kiện ngoài ý định.
3. Với JSON trong script, kiểm tra serializer không để dữ liệu đóng sớm phần tử `<script>` hoặc thay đổi cấu trúc JavaScript.
4. Với rich text, dùng bộ test theo chính sách sanitizer thay vì chỉ thử một mẫu markup.
5. Nếu đầu ra sang SQL/command/LDAP/XPath, xác minh sink dùng binding/API có cấu trúc tương ứng.
6. Kiểm thử việc không cho client chọn template file, helper hoặc biến nhạy cảm ngoài phạm vi.

Không cần thực hiện thao tác phá hoại hay kiểm thử trên dữ liệu thật để chứng minh sự tách biệt data/source. Các biểu thức số học vô hại và markup văn bản đủ giúp kiểm tra phần lớn nguyên tắc của bài.

## 14. Bài tập vận dụng: trang báo cáo có mẫu giao diện tùy chọn

Một trang báo cáo có API:

```text
GET /reports/preview?view=summary&title=Doanh%20thu&destination=help
```

Ứng dụng cần hiển thị tiêu đề, số liệu đã được kiểm tra quyền và một liên kết điều hướng. Người dùng được phép chọn một trong hai dạng hiển thị `summary` và `detail`, nhưng không được gửi source template hoặc tên tệp tùy ý.

**Một thiết kế phù hợp:**

```python
from flask import abort, render_template, request

VIEWS = {
    "summary": "reports/summary.html",
    "detail": "reports/detail.html",
}

DESTINATIONS = {
    "help": "/help",
    "profile": "/profile",
}


def render_report_preview(current_user, report_service):
    view_key = request.args.get("view", "summary")
    destination_key = request.args.get("destination", "help")
    title = request.args.get("title", "Báo cáo")

    if view_key not in VIEWS or destination_key not in DESTINATIONS:
        abort(400, description="Unsupported option")
    if not (1 <= len(title) <= 100):
        abort(400, description="Invalid title")

    # Dịch vụ tra cứu phải áp dụng quyền của current_user.
    report_data = report_service.load_authorized_summary(current_user)

    return render_template(
        VIEWS[view_key],
        title=title,
        report=report_data,
        destination_url=DESTINATIONS[destination_key],
    )
```

Trong mẫu `reports/summary.html`:

```html
<h1>{{ title }}</h1>
<p>Số bản ghi: {{ report.item_count }}</p>
<a href="{{ destination_url }}">Đi tới trang liên quan</a>
```

Những việc vẫn phải được thiết kế thêm ở ứng dụng thật:

- Khai báo route và dependency phù hợp với framework; kiểm tra tham số trùng tên và định dạng theo hợp đồng API.
- `load_authorized_summary` phải lấy dữ liệu đúng quyền, không vì người dùng chọn `detail` mà tự mở thêm trường nhạy cảm.
- `report.item_count` đến từ đối tượng đã kiểm tra kiểu/nguồn; template nhận **dữ liệu**, không nhận object đặc quyền tùy ý.
- Template `detail` phải được review để bảo đảm escaping và quyền hiển thị của các trường bổ sung.
- Không đưa kết quả HTML vừa render qua một vòng parse template khác; nếu có JavaScript phía client, tiếp tục dùng DOM API và JSON serialization an toàn.

### Câu hỏi tự đánh giá

1. Nếu `title` là `{{ 7 * 7 }}`, engine có nên tính thành `49` không? Vì sao?
2. Vì sao `render_template(VIEWS[view_key], ...)` khác về ranh giới tin cậy với `render_template(request.args["view"], ...)`?
3. Nếu template dùng `{{ title | safe }}`, rủi ro nào vẫn tồn tại dù SSTI đã bị chặn?
4. Nếu chương trình dùng template tạo câu SQL rồi gửi cho database, cơ chế nào phải thay thế việc ghép chuỗi?
5. Nếu người dùng thật cần soạn và lưu **template tùy chỉnh**, điều kiện cách ly và quyền thực thi phải thay đổi ra sao?

## 15. Ghi nhớ

**Template variable binding giúp giữ dữ liệu không tin cậy ở vai trò giá trị**, bằng cách cố định template source và đưa nội dung qua template context. Đây là một biện pháp quan trọng để phòng tránh **SSTI**. Lỗi điển hình cần loại bỏ là nối dữ liệu từ request, database hoặc công cụ ngoài vào nguồn template rồi biên dịch hoặc render nguồn đó.

**Ranh giới template và ranh giới HTML là hai vấn đề cần xử lý riêng.** Binding không mặc nhiên giải quyết XSS: cần HTML autoescaping, quy tắc cho URL, serializer an toàn ở JavaScript, sanitizer khi cho phép rich text và tránh các filter bỏ escaping. Khi kết quả đi sang SQL, shell, LDAP, XPath hoặc LLM agent, hãy tiếp tục dùng API dữ liệu, binding hoặc kiểm soát quyền tương ứng.

Khi review mã, hãy hỏi: **“Dữ liệu đang được truyền vào *biến của một template do ứng dụng kiểm soát*, hay nó đang được ghép vào *mã nguồn mà một bộ diễn giải sẽ parse và thực thi*?”**
