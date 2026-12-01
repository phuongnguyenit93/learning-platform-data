# Attribute context encoding: mã hóa đúng giá trị thuộc tính HTML để phòng chống XSS

## 1. Vì sao thuộc tính HTML là một ranh giới bảo mật riêng?

Trong HTML, dữ liệu có thể xuất hiện ở **nội dung phần tử** hoặc ở **giá trị thuộc tính**. Hai vị trí này không có cùng quy tắc phân tích cú pháp. Ví dụ:

~~~html
<p>Tên hiển thị</p>
<input type="text" value="Tên hiển thị">
~~~

Ở thẻ `p`, dữ liệu nằm trong **HTML text context**. Ở thẻ `input`, dữ liệu nằm trong **HTML attribute value context**, cụ thể là giá trị của thuộc tính `value`, được bao bởi dấu nháy kép. Nếu ứng dụng đưa dữ liệu không đáng tin vào vị trí này bằng cách nối chuỗi thô, người gửi có thể làm HTML parser hiểu sai điểm kết thúc thuộc tính hoặc tạo thêm cấu trúc HTML mà ứng dụng không định tạo.

**Attribute context encoding** là việc biểu diễn những ký tự có ý nghĩa với cú pháp thuộc tính HTML thành dạng an toàn, để giá trị do người dùng cung cấp vẫn nằm **bên trong một thuộc tính đã được ứng dụng quyết định trước**. Cách thực hiện điển hình là **bao giá trị thuộc tính bằng dấu nháy** và dùng **HTML attribute escaping/encoding** do thư viện hoặc template engine cung cấp.

Ví dụ minh họa:

~~~python
# KHÔNG AN TOÀN: user_name đi thẳng vào HTML source.
html = '<input type="text" value="' + user_name + '">'
~~~

Với đầu vào chỉ là text bình thường, kết quả có vẻ đúng. Nhưng khi chuỗi chứa dấu nháy kép hoặc ký hiệu HTML, đoạn HTML sau phép nối có thể bị parser hiểu thành các thuộc tính hoặc phần tử ngoài ý định.

Trong bài **“Attribute context encoding”** thuộc chương **“XSS và HTML injection”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, trọng tâm là giữ dữ liệu không đáng tin ở vai trò **giá trị thuộc tính**, không cho nó trở thành **cú pháp HTML hoặc cú pháp ở những ngôn ngữ lồng bên trong thuộc tính**.

Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, với nguyên tắc chung: **dữ liệu không tin cậy không được diễn giải như lệnh, truy vấn, mã hay chỉ dẫn có thẩm quyền**. HTML attribute là một sink cần xử lý bằng **output encoding đúng ngữ cảnh**, khác với SQL parameter binding hoặc shell argument arrays.

### Mục tiêu sau bài học

1. Phân biệt HTML text context, quoted/unquoted attribute value và các **ngữ cảnh lồng** như URL, JavaScript, CSS.
2. Hiểu cách dấu nháy, `&` và những ký tự đặc biệt ảnh hưởng HTML parser.
3. Dùng **attribute encoding** đúng khi tạo HTML bằng template engine hoặc API chuyên dụng.
4. Biết vì sao không nên tạo thuộc tính không có dấu nháy hoặc cho người dùng quyết định attribute name.
5. Phân biệt **HTML attribute escaping** với **URL validation**, JavaScript escaping, CSS policy và HTML sanitization.
6. Áp dụng an toàn trong Jinja2/Flask, Java, DOM API và frontend frameworks.
7. Viết test để chứng minh đầu vào không tạo thêm thuộc tính, phần tử hoặc hành vi ngoài ý định.

## 2. HTML parser hiểu thuộc tính như thế nào?

Một phần tử có thể gồm **tag name**, **attribute name** và **attribute value**:

~~~html
<input
  id="customer-name"
  type="text"
  value="Alice Nguyen"
  aria-label="Tên khách hàng"
>
~~~

Ở đây, `id`, `type`, `value` và `aria-label` là tên thuộc tính do code xác định. `Alice Nguyen` và `Tên khách hàng` là **giá trị**. Đầu vào bên ngoài chỉ nên được điền vào những value positions mà ứng dụng đã kiểm soát.

HTML có thể biểu diễn thuộc tính theo nhiều dạng:

~~~html
<div title="Giá trị trong nháy kép">...</div>
<div title='Giá trị trong nháy đơn'>...</div>
<div title=mot_gia_tri_khong_nhay>...</div>
~~~

Về bảo mật, **ưu tiên luôn đặt giá trị động trong dấu nháy**. Giá trị không có dấu nháy có nhiều ký tự cần tránh hơn, bao gồm khoảng trắng và một số ký hiệu đặc biệt; dùng một giá trị do người dùng quyết định ở vị trí không được quote làm code khó kiểm tra và dễ phát sinh lỗi.

### 2.1. Ba tình huống khi đưa cùng một chuỗi vào HTML

| Vị trí | Mẫu | Vấn đề cần kiểm soát |
| --- | --- | --- |
| HTML text | `<span>DATA</span>` | Dữ liệu không tạo tag/markup ngoài ý định |
| Quoted attribute | `<input value="DATA">` | Dữ liệu không kết thúc dấu nháy hoặc tạo thuộc tính mới |
| Unquoted attribute | `<input value=DATA>` | Khoảng trắng, dấu nháy và nhiều ký tự có thể đổi ranh giới token |

Ngoài ba tình huống này còn có **ngữ cảnh con**: giá trị `href` là URL, `style` là CSS, `onclick` là mã JavaScript và `srcdoc` là HTML của một tài liệu khác. Với chúng, HTML attribute encoding **cần nhưng không đủ** hoặc thậm chí không phải cách phù hợp để cho phép nội dung tùy ý.

### 2.2. Sơ đồ đường đi từ input tới browser

~~~mermaid
flowchart TD
    A["Dữ liệu không tin cậy<br/>request / database / webhook"] --> B["Xác thực quyền + schema validation"]
    B --> C{"Đặt dữ liệu vào đâu?"}
    C --> D["Text / attribute value<br/>được framework bind"]
    C --> E["Nối raw vào HTML source"]
    D --> F["Encoding theo context"]
    E --> G["HTML parser có thể hiểu<br/>nhầm thành syntax"]
    F --> H["HTML parser"]
    G --> H
    H --> I{"Thuộc tính có interpreter con?"}
    I -->|Không| J["Giá trị dữ liệu"]
    I -->|URL| K["URL policy + URL parser"]
    I -->|JavaScript / CSS / srcdoc| L["Không nhận raw code;<br/>dùng API/DSL hạn chế"]
~~~

**Điểm quyết định:** vị trí của dữ liệu trong output phải được xác định **trước khi chọn encoder**. Một hàm HTML escaping dùng bừa cho mọi trường hợp không thay thế được việc nhận diện sink.

## 3. Ví dụ lỗi: dữ liệu kết thúc thuộc tính sớm

Giả sử ứng dụng tạo HTML bằng cách nối chuỗi:

~~~python
def render_search_box_unsafe(query: str) -> str:
    return '<input name="q" value="' + query + '">'
~~~

Nếu người dùng nhập:

~~~text
" data-preview="enabled
~~~

HTML được tạo thành:

~~~html
<input name="q" value="" data-preview="enabled">
~~~

Tác giả chương trình chỉ định tạo `name` và `value`, nhưng parser có thể nhận thêm thuộc tính `data-preview`. Đây là ví dụ **thay đổi cấu trúc HTML không mang hành vi phá hoại** để minh họa *attribute breakout*. Trong tình huống thực tế, việc tạo một thuộc tính hoặc cấu trúc ngoài ý định có thể mở đường cho HTML injection/XSS tùy thuộc tag, attribute, browser và chính sách hệ thống.

**Nguyên nhân gốc không phải người dùng nhập một ký tự “xấu”, mà là ứng dụng đặt chuỗi đó vào source HTML mà không có encoding cho attribute context.**

### 3.1. Dùng encoder thay vì nối raw

Python cung cấp `html.escape` có tham số `quote=True` để xử lý một tập ký tự quan trọng khi sinh HTML:

~~~python
from html import escape

def render_search_box(query: str) -> str:
    if type(query) is not str or len(query) > 200:
        raise ValueError("Invalid query")

    safe_value = escape(query, quote=True)
    return '<input name="q" value="' + safe_value + '">'
~~~

Với đầu vào ở trên, phần source giá trị sẽ có dạng:

~~~html
<input name="q" value="&quot; data-preview=&quot;enabled">
~~~

HTML parser hiểu toàn bộ phần đã encode là **một giá trị `value`**. Không có thuộc tính `data-preview` mới do input tạo ra.

**Lưu ý:** ví dụ trên cho mục đích học tập khi tạo một fragment HTML đơn giản. Trong ứng dụng thực, **template engine có autoescape đúng context** hoặc DOM/framework binding thường dễ bảo trì và ít lỗi hơn việc tự nối HTML dù đã gọi `html.escape`.

## 4. Các ký tự cần encode trong quoted attribute

Ở HTML attribute value context, các ký tự có ý nghĩa cú pháp và ký tự tham chiếu entity cần được xử lý theo quy tắc của HTML.

| Ký tự dữ liệu | Dạng HTML entity thường dùng | Lý do |
| --- | --- | --- |
| `&` | `&amp;` | Ngăn dữ liệu bị hiểu thành character reference; bảo toàn giá trị literal |
| `<` | `&lt;` | Tránh ký hiệu mở markup và hỗ trợ serialize an toàn |
| `>` | `&gt;` | Tránh ký hiệu kết thúc markup trong HTML source |
| `"` | `&quot;` | Không kết thúc giá trị bọc trong dấu nháy kép |
| `'` | `&#x27;` hoặc `&#39;` | Không kết thúc giá trị bọc trong dấu nháy đơn |

Đây là những dạng tham khảo phổ biến, **không bắt buộc dùng đúng một chuỗi entity duy nhất**. Các thư viện có thể dùng numeric character references tương đương. Không nên tự viết hàng loạt `replace(...)`; hãy dùng **HTML attribute encoder** đã được kiểm chứng.

### 4.1. Có phải lúc nào cả hai dấu nháy đều cần encode?

Nếu giá trị được bọc trong **nháy kép**, dấu nháy kép là ký tự trực tiếp chấm dứt attribute value; dấu nháy đơn không có vai trò tương tự trong chính ngữ cảnh ấy. Nếu bọc trong **nháy đơn**, điều ngược lại xảy ra. Nhiều encoder thông dụng encode **cả hai dấu nháy** để dùng ổn định với quoted attributes. Đây là lựa chọn thực tế tốt.

Tuy nhiên, **không vì có encoder encode dấu nháy mà được bỏ dấu nháy quanh attribute**. Giá trị không quote còn có các quy tắc delimiter khác và nên được tránh hoàn toàn đối với dữ liệu động.

### 4.2. Không tự encode các dấu đặc biệt theo cảm tính

Ví dụ:

~~~python
# Không nên tự xây encoder thiếu ngữ cảnh.
safe = user_input.replace('"', "&quot;")
~~~

Đoạn này chưa xử lý `&`, dấu nháy đơn và các trường hợp encoding khác; dễ dẫn đến lỗi double encoding hoặc thiếu encoding sau khi code được tái sử dụng ở ngữ cảnh khác.

**Không dùng HTML escaping để xử lý CSS, JavaScript, URL scheme hoặc template expression source.** Một giá trị có thể được encode đúng ở tầng HTML nhưng vẫn nguy hiểm khi được một parser lồng bên trong đánh giá.

## 5. Luôn quote giá trị động của thuộc tính

So sánh hai mẫu:

~~~html
<!-- KHÔNG NÊN: attribute value động không có dấu nháy -->
<input value={{ user_name }}>

<!-- NÊN: attribute value động có dấu nháy -->
<input value="{{ user_name }}">
~~~

Ví dụ giả định template engine có autoescaping HTML bật và `user_name` được truyền như context variable, không phải source template do user viết.

Ở bản không quote, nếu `user_name` chứa khoảng trắng, parser có thể hiểu phần sau là token thuộc tính mới nếu escaping không đủ cho unquoted context. **Quoting làm ranh giới rõ ràng và đơn giản hóa quy tắc encoding**.

### 5.1. Lỗi thường gặp khi đổi style HTML

Một team có thể dùng cùng biến trong hai template:

~~~html
<input title="{{ note }}">
<input title={{ note }}>
~~~

Dù cả hai trông tương tự, **không được dùng kết luận an toàn từ bản thứ nhất để mặc định bản thứ hai đúng**. Với dữ liệu động, quy tắc review là: **quote + encoder của attribute context**, không phụ thuộc may mắn của tập input hiện tại.

### 5.2. Thuộc tính boolean không phải chuỗi “true/false” bất kỳ

Một số HTML attributes như `disabled`, `checked`, `required` có tính chất **boolean theo sự hiện diện**. Tạo markup dạng `disabled="false"` vẫn có thể làm phần tử **bị vô hiệu hóa** vì thuộc tính hiện diện.

Không tạo các thuộc tính như vậy bằng string interpolation tùy ý:

~~~html
<!-- Có thể không có nghĩa như người viết nghĩ -->
<button disabled="{{ user_flag }}">Lưu</button>
~~~

Thay vào đó, dùng template condition do server kiểm soát hoặc framework DOM property binding:

~~~javascript
button.disabled = Boolean(isDisabledByTrustedPolicy);
~~~

`isDisabledByTrustedPolicy` phải là kết quả logic được server/ứng dụng kiểm chứng; khả năng bật hoặc tắt UI không thay cho authorization ở API.

## 6. HTML attribute encoding khác HTML text encoding

Khi dữ liệu nằm trong body text:

~~~html
<p>{{ display_name }}</p>
~~~

mục tiêu chính là ngăn text trở thành markup. Khi dữ liệu nằm trong thuộc tính:

~~~html
<input aria-label="{{ display_name }}">
~~~

mục tiêu còn bao gồm **giữ nguyên ranh giới của một attribute value**. Trong nhiều template engine, HTML autoescape cho cả text và quoted attribute values thường đủ để biểu diễn các ký tự đặc biệt thông dụng. Tuy nhiên, cách chọn API encoder chuyên dụng vẫn quan trọng trong các thư viện tách biệt context.

| Nơi dùng dữ liệu | Cơ chế phù hợp |
| --- | --- |
| HTML text node | HTML text encoding / safe text binding |
| HTML quoted attribute value | HTML attribute encoding / quoted attribute binding |
| HTML attribute name | Chọn **tên literal/allowlist**; không coi là một value có thể escape tùy ý |
| URL trong `href` | URL construction + scheme/host policy **và** HTML attr binding |
| JavaScript trong event attribute | Không đưa raw input vào JS source; dùng event listener và data API |
| CSS trong `style` | Dùng class/preset hoặc CSS property binding với type/value restrictions |
| HTML trong `srcdoc` | Không cho raw HTML tùy ý; riêng một HTML document sink |
| Template source | Giữ source tin cậy; input đi qua render variables |

**Đừng dựa vào tên gọi “HTML escape” để suy luận an toàn cho mọi nơi.** Phải xác minh library/framework có hỗ trợ quoted attribute context thực sự và không có lựa chọn nào tắt escaping.

## 7. Browser sẽ decode HTML entities như thế nào?

HTML source an toàn có thể trông như:

~~~html
<input value="&quot; data-preview=&quot;enabled">
~~~

Khi browser phân tích, nó **giải mã character references trong attribute value**. Giá trị DOM sau parse là:

~~~text
" data-preview="enabled
~~~

Điều này **không có nghĩa encoding thất bại**. HTML tokenizer đã quyết định rằng những ký tự được decode nằm **trong giá trị attribute hiện tại**, không phải delimiter ngoài attribute. Dấu nháy được tạo ra khi decode entity **không bị parser dùng lại để đóng thuộc tính** trong cùng lượt tokenize.

### 7.1. Không double decode rồi ghép lại thành HTML

Một pipeline có thể gây nguy hiểm nếu:

1. Dữ liệu được HTML-encode trước khi xuất.
2. Một helper/browser code lấy giá trị đã decode.
3. Code nối giá trị đó vào một chuỗi HTML source mới.
4. `innerHTML` hoặc một HTML parser khác parse source lần nữa.

Ví dụ:

~~~javascript
const original = input.getAttribute("value");

// ANTI-PATTERN: đưa giá trị đã được decode vào HTML source mới.
preview.innerHTML = '<input value="' + original + '">';
~~~

Thay vào đó, gán dữ liệu qua DOM properties:

~~~javascript
const field = document.createElement("input");
field.type = "text";
field.value = original;
preview.replaceChildren(field);
~~~

**Mỗi lần đưa dữ liệu vào một parser mới là một trust boundary mới.** Không giữ trạng thái “đã escape một lần nên an toàn mãi mãi”.

### 7.2. Vì sao phải encode dấu &?

Nếu input ban đầu chứa chuỗi ký tự literal `&quot;` và ứng dụng muốn **hiển thị chính chuỗi ấy**, dấu `&` phải được encode thành `&amp;` trong HTML source. Nếu không, trình duyệt có thể hiểu `&quot;` là một character reference và hiển thị dấu nháy thay vì sáu ký tự dữ liệu ban đầu.

Điểm quan trọng là **giữ nguyên giá trị dữ liệu**, không phải chỉ ngăn thay đổi cấu trúc.

## 8. Python/Jinja2: attribute binding với autoescape

Trong Jinja2, một cách an toàn phổ biến là giữ template source do code kiểm soát, đưa giá trị user vào **render context** và bật autoescape cho HTML:

~~~python
from jinja2 import DictLoader, Environment, select_autoescape

TEMPLATES = {
    "profile.html": """
        <label for="display-name">Tên hiển thị</label>
        <input
            id="display-name"
            type="text"
            name="display_name"
            value="{{ display_name }}"
            aria-label="{{ label }}"
        >
    """,
}

env = Environment(
    loader=DictLoader(TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
)

def render_profile(display_name: str, label: str) -> str:
    if type(display_name) is not str or len(display_name) > 120:
        raise ValueError("Invalid display name")
    if type(label) is not str or len(label) > 200:
        raise ValueError("Invalid label")

    return env.get_template("profile.html").render(
        display_name=display_name,
        label=label,
    )
~~~

**Vì sao an toàn hơn nối chuỗi raw?**

- `value` và `aria-label` là tên thuộc tính cố định.
- Dấu nháy bao quanh giá trị được viết **trong template source**.
- Autoescape xử lý dữ liệu trước khi tạo HTML output.
- Chuỗi user có dấu nháy, `<` hoặc `&` vẫn được dùng như **value**.
- Không compile nội dung user thành template source ở một bước sau.

### 8.1. Những cách vô tình tắt bảo vệ trong Jinja

~~~html
<!-- KHÔNG NÊN với input chưa được tin cậy: bỏ escaping -->
<input value="{{ display_name | safe }}">
~~~

Và:

~~~python
from markupsafe import Markup

# KHÔNG NÊN: đánh dấu input raw là HTML trusted.
trusted = Markup(user_input)
~~~

Filter `safe` hoặc `Markup(...)` chỉ phù hợp khi giá trị thực sự là **HTML đã được kiểm soát nguồn và xử lý theo chính sách**. Không dùng để “sửa” việc dấu nháy hiển thị dưới dạng entity trong HTML source: browser sẽ decode entity đúng khi đọc value.

### 8.2. Flask render_template và render_template_string

Với Flask, hướng phổ biến:

~~~python
from flask import render_template, request

@app.get("/profile")
def profile():
    display_name = request.args.get("name", "")
    return render_template(
        "profile.html",
        display_name=display_name,
        label="Tên hiển thị",
    )
~~~

Tên template nên do server chọn, file template nằm trong nguồn tin cậy, và biến được đi qua context. `render_template_string` **không tự nguy hiểm** khi source là literal tin cậy; rủi ro SSTI xuất hiện nếu user content trở thành source được parse. Đó là **lớp lỗi khác** bên cạnh HTML attribute injection.

## 9. Java: sử dụng encoder cho HTML attribute

Trong ứng dụng Java sinh HTML bằng code, nên dùng một encoder hỗ trợ context cụ thể, ví dụ thư viện **OWASP Java Encoder** với API `Encode.forHtmlAttribute(...)` (cần khai báo dependency phù hợp dự án).

~~~java
import org.owasp.encoder.Encode;

public final class ProfileHtml {
    public static String input(String displayName) {
        if (displayName == null || displayName.length() > 120) {
            throw new IllegalArgumentException("Invalid name");
        }

        return "<input type=\"text\" name=\"display_name\" value=\""
            + Encode.forHtmlAttribute(displayName)
            + "\">";
    }
}
~~~

**Ý nghĩa của `Encode.forHtmlAttribute`:** encode chuỗi như **giá trị của HTML attribute**, không phải như một thuộc tính có tên hoặc ngữ nghĩa tùy ý. Tên `value` và cấu trúc thẻ vẫn phải được code kiểm soát.

Dù có encoder, việc trực tiếp ghép HTML dài thường khó review; với nhiều view, một template engine có autoescape đúng cấu hình hoặc một DOM/component framework là lựa chọn tốt hơn.

### 9.1. Không dùng nhầm encoder giữa context

- Encoder HTML attribute không phải encoder cho **JavaScript source**.
- URL encoding chỉ dành cho **URL components** theo rules của URL; nó không thay HTML attribute encoding khi URL được đưa vào HTML source.
- XML escaping và HTML5 parsing không có mọi chi tiết giống nhau; hãy chọn API đúng output format.
- CSV escaping không thay HTML escaping, kể cả một field có nguồn từ CSV.
- SQL parameter binding không ngăn XSS khi nội dung DB được đưa vào HTML.

Nếu giá trị đã được encode và sau đó ứng dụng chuyển sang một sink khác (HTML text, JS code, CSS hoặc JSON), hãy **giữ dữ liệu gốc như data** và dùng cơ chế theo sink mới, không copy chuỗi entity đã encode như một “safe string” toàn cục.

## 10. JavaScript DOM: tránh tạo markup string

Khi tạo giao diện ở browser, cách đáng tin cậy hơn là dùng DOM API cho các thuộc tính và text cố định:

~~~javascript
function makeProfileInput(userName) {
  if (typeof userName !== "string" || userName.length > 120) {
    throw new Error("Invalid username");
  }

  const input = document.createElement("input");
  input.type = "text";
  input.name = "display_name";
  input.value = userName;
  input.setAttribute("aria-label", "Tên hiển thị");

  return input;
}
~~~

Ở đây `input.value = userName` đặt giá trị qua property API, không bắt browser parse một chuỗi HTML như source. Dấu nháy trong `userName` chỉ là dữ liệu input.

So sánh:

~~~javascript
// KHÔNG AN TOÀN: dynamic HTML source với attribute value raw.
container.innerHTML =
  '<input name="display_name" value="' + userName + '">';

// NÊN: tạo element và gán data qua DOM API.
const field = document.createElement("input");
field.name = "display_name";
field.value = userName;
container.replaceChildren(field);
~~~

### 10.1. setAttribute có luôn an toàn không?

**Không.** `setAttribute("title", userText)` đặt text vào một thuộc tính có ngữ nghĩa văn bản và thường không đi qua HTML markup parser. Nhưng `setAttribute("onclick", userCode)` đặt giá trị vào **event-handler code context**, nơi browser có thể xử lý như JavaScript. Tương tự, `setAttribute("href", rawUrl)` không tự xác minh URL scheme và `setAttribute("style", rawCss)` vẫn giao dữ liệu cho CSS parser.

DOM API giúp bỏ bước **HTML serialization/parsing** nhưng không tự vô hiệu hóa **interpreter con của attribute**.

### 10.2. Đặt tên thuộc tính cố định

Không nên:

~~~javascript
// KHÔNG NÊN: attribute name đến thẳng từ user input.
element.setAttribute(requestedAttribute, userValue);
~~~

Thay vào đó, chỉ cho phép những **thuộc tính literal phù hợp sản phẩm**:

~~~javascript
const ALLOWED_TEXT_ATTRIBUTES = new Set([
  "title",
  "aria-label",
  "data-note",
]);

function setAllowedTextAttribute(element, name, value) {
  if (!ALLOWED_TEXT_ATTRIBUTES.has(name)) {
    throw new Error("Unsupported attribute");
  }
  if (typeof value !== "string" || value.length > 500) {
    throw new Error("Invalid value");
  }
  element.setAttribute(name, value);
}
~~~

Danh sách này chỉ gồm các thuộc tính có semantics tương đối phù hợp cho text trong **tình huống minh họa**. Production cần xem từng tag, role, privacy và nơi giá trị sẽ được dùng tiếp.

## 11. React, Vue và framework binding

Các framework UI hiện đại thường cung cấp **data binding** để gán text và attributes mà không phải tự nối một string HTML. Ví dụ React JSX:

~~~jsx
function ProfileField({ displayName, description }) {
  return (
    <input
      type="text"
      name="display_name"
      value={displayName}
      title={description}
      readOnly
    />
  );
}
~~~

Nếu `displayName`/`description` là string thông thường, React sẽ dùng cơ chế render/binding của framework thay vì yêu cầu lập trình viên tự đưa raw text vào HTML source. Điều này giúp giảm nguy cơ **attribute breakout**. Tuy vậy, framework không tự xác định quyền của người dùng hoặc policy của những thuộc tính có ngữ nghĩa đặc biệt.

Vue:

~~~html
<template>
  <input
    type="text"
    :value="displayName"
    :title="description"
    readonly
  >
</template>
~~~

Đây là binding cho các **tên thuộc tính cố định**. Với Vue, tránh dùng `v-html` để đưa HTML ngoài vào DOM nếu không có chính sách sanitization phù hợp. Tương tự, React có `dangerouslySetInnerHTML` cần đánh giá riêng.

### 11.1. URL vẫn cần policy

~~~jsx
// Chưa đủ nếu rawUrl do bên ngoài điều khiển.
<a href={rawUrl}>Mở liên kết</a>
~~~

Việc `href` được bind qua JSX không chứng minh URL scheme/host đáng tin. Cần dùng **URL policy** phù hợp trước khi đặt value; nhiều framework có các cơ chế cảnh báo/hạn chế riêng theo phiên bản, nhưng không nên dựa hoàn toàn vào mặc định nếu ứng dụng cho phép điều hướng tới URL ngoài.

### 11.2. Không đưa text ngoài vào event-handler source

~~~jsx
// NÊN: handler là code tin cậy; giá trị là data.
<button onClick={() => openAuthorizedDocument(documentId)}>
  Mở tài liệu
</button>
~~~

`openAuthorizedDocument` còn phải xác minh quyền tài liệu ở backend. Framework binding không thay thế API authorization. Không biến một chuỗi nhận từ client thành source JavaScript handler.

## 12. URL attributes: encoding không thay kiểm tra URL

Giá trị của `href`, `src`, `action`, `formaction` và một số URL-valued attributes vừa nằm trong **HTML attribute** vừa được browser hiểu là **URL** hoặc tài nguyên.

Ví dụ:

~~~html
<a href="{{ destination }}">Xem tài liệu</a>
~~~

Nếu template engine autoescape, dấu nháy và `&` sẽ không phá HTML attribute. Tuy nhiên, **URL đã được encode hợp lệ trong HTML vẫn có thể là một URL có scheme hoặc đích không được phép**.

### 12.1. Hai bước kiểm soát độc lập

1. **Xây và kiểm tra URL**: scheme, origin/host, path, redirect, userinfo và những hạn chế khác theo mục đích.
2. **Đặt URL vào HTML quoted attribute** bằng template engine/DOM property/attribute encoder phù hợp.

Ví dụ xây link với **đường dẫn nội bộ do server định nghĩa**:

~~~python
from urllib.parse import urlencode

def product_link(product_id: str) -> str:
    if type(product_id) is not str or not product_id.isascii():
        raise ValueError("Invalid product ID")
    if not (1 <= len(product_id) <= 64) or not product_id.isalnum():
        raise ValueError("Invalid product ID")

    # Path cố định, data chỉ đi vào query parameter đã encode cho URL.
    return "/products/view?" + urlencode({"id": product_id})
~~~

Sau đó, trong Jinja2:

~~~html
<a href="{{ product_url }}">Xem sản phẩm</a>
~~~

`urlencode` bảo vệ **URL query component**, còn HTML autoescape bảo vệ **HTML attribute context**. Nếu `product_url` được tạo từ input raw tùy ý thay vì từ server-controlled URL builder, cần thêm chính sách chặn URL nguy hiểm.

### 12.2. Không chỉ kiểm tra chuỗi bắt đầu bằng "http"

Các kiểm tra dạng `rawUrl.startswith("http")` hoặc chuỗi con `"example.org" in rawUrl` dễ sai. URL parser có các quy tắc về scheme, host, dấu gạch chéo, encoding, userinfo và redirect. Nếu cho phép liên kết ngoài, nên dùng thư viện URL chuẩn và **allowlist scheme như `https` cùng host/origin đúng mục đích**; đồng thời xem xét redirect và chính sách tải resource.

Một ví dụ policy thu hẹp cho link ngoài (chỉ minh họa, không phải URL verifier tổng quát):

~~~python
from urllib.parse import urlsplit

ALLOWED_HOSTS = frozenset({"docs.example.org"})

def validate_external_link(raw: str) -> str:
    if type(raw) is not str or len(raw) > 2048:
        raise ValueError("Invalid URL")
    if any(ord(c) < 0x20 or ord(c) == 0x7f for c in raw):
        raise ValueError("Control characters are not allowed")

    parsed = urlsplit(raw)
    if parsed.scheme.lower() != "https":
        raise ValueError("HTTPS is required")
    if parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("Unsupported host")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Userinfo is not allowed")
    if parsed.port not in (None, 443):
        raise ValueError("Unsupported port")

    return raw
~~~

**Phạm vi:** ví dụ dành cho **liên kết hiển thị** với host cố định. Nó không phải chính sách đủ cho server-side URL fetching hay SSRF; trường hợp fetch cần kiểm soát DNS/IP, redirect, network egress và TLS. Với URL rối, cũng cần thống nhất parser của backend và browser, kiểm tra normalize/encoding và canonicalization phù hợp.

### 12.3. Tránh những attribute có thể gây tác dụng ngoài ý định

Ngay cả URL hợp lệ có thể dẫn đến lộ dữ liệu qua request tải ảnh, tracking, submit form hoặc mở trang ngoài. Cần chọn đúng attribute/tag, CSP, referrer policy, navigation policy và authorization. Đối với link mở tab mới, dùng `rel="noopener noreferrer"` theo mục tiêu bảo mật/riêng tư phù hợp.

**Một chuỗi được HTML-attribute-encode không có nghĩa URL đáng tin.**

## 13. Event-handler attributes là JavaScript context, không phải text

Một lỗi nghiêm trọng là đưa user input vào event attribute:

~~~html
<!-- KHÔNG AN TOÀN về thiết kế: data nằm trong JS source. -->
<button onclick="performSearch('{{ search_term }}')">
  Tìm kiếm
</button>
~~~

Cho dù `search_term` được HTML-attribute-encode, browser sẽ **decode HTML character references** trước khi JavaScript engine xử lý nội dung handler. Ở bước thứ hai, dấu nháy hoặc ký tự khác có thể mang ý nghĩa với **JavaScript string literal**.

Vì vậy:

- **Không đưa dữ liệu ngoài vào inline event attributes** như `onclick`, `onmouseover`, `onerror`.
- Không xem HTML escaping là đủ để tạo JavaScript source.
- Dùng `addEventListener` với code cố định; lấy dữ liệu bằng DOM property hoặc biến được truyền an toàn.
- Nếu phải truyền dữ liệu từ backend sang JS, dùng JSON serialization/transport được thiết kế đúng context, không ghép trực tiếp vào source JavaScript trong HTML.

### 13.1. Cách an toàn hơn

~~~html
<input id="search-term" type="text" value="{{ search_term }}">
<button id="search-button" type="button">Tìm kiếm</button>
~~~

~~~javascript
const button = document.getElementById("search-button");
const input = document.getElementById("search-term");

button.addEventListener("click", () => {
  const term = input.value;
  performSearchWithAuthorizedApi(term);
});
~~~

`performSearchWithAuthorizedApi` là interface ứng dụng minh họa. API backend phải kiểm tra input/quyền riêng; việc giữ dữ liệu ngoài khỏi JavaScript source chỉ giải quyết một phần của đường tấn công.

### 13.2. setAttribute không làm event handler an toàn

~~~javascript
// ANTI-PATTERN: DOM API không tự an toàn khi attribute là code.
button.setAttribute("onclick", untrustedString);
~~~

Đây vẫn là đưa text vào **JavaScript handler context**, dù không có phép nối HTML. Cách sửa là **không nhận handler source từ user**.

## 14. style attribute là CSS context

Thuộc tính `style` được HTML parser đọc như attribute value, nhưng sau đó được **CSS parser** đánh giá. HTML attribute encoding chỉ đảm bảo ranh giới dấu nháy/markup, **không hạn chế ngữ nghĩa CSS**.

~~~html
<!-- Không nên cho client quyết định cả chuỗi CSS -->
<div style="{{ user_supplied_css }}">...</div>
~~~

Rủi ro phụ thuộc browser, CSS features, URL loading và chính sách hệ thống. Không dùng một hàm escape HTML rồi xem raw CSS của người dùng là đáng tin.

### 14.1. Chọn class hoặc preset

Nếu mục tiêu là chọn màu nhãn, hãy nhận enum:

~~~json
{"badge_style": "warning"}
~~~

Backend/frontend map sang class cố định:

~~~javascript
const CLASS_BY_STYLE = {
  neutral: "badge badge--neutral",
  success: "badge badge--success",
  warning: "badge badge--warning",
};

function applyBadgeStyle(element, styleKey) {
  const cls = CLASS_BY_STYLE[styleKey];
  if (!cls) throw new Error("Unsupported style");
  element.className = cls;
}
~~~

Nếu cần CSS property động như kích thước, hãy dùng **typed numeric value với giới hạn và đơn vị cố định**, không nhận nguyên declaration hay stylesheet. Ngay cả `element.style.setProperty(...)` vẫn là giao diện CSS, nên property name và value phải được giới hạn theo nhu cầu.

## 15. srcdoc, srcset và các thuộc tính phức hợp

Không phải mọi attribute nhận một string đơn giản:

| Thuộc tính / nhóm | Ngữ nghĩa bên trong | Hướng phòng vệ |
| --- | --- | --- |
| `srcdoc` của `iframe` | **HTML document** được browser parse riêng | Không nhận raw HTML tùy ý; sandbox/isolation/sanitizer theo threat model |
| `srcset` | Danh sách URL và image descriptors | Xây từ URL/descriptor đã validate; không nối raw list |
| `style` | CSS declarations | Dùng class/preset hoặc property-specific restrictions |
| `on*` | JavaScript event handler source | Không nhận data vào code; addEventListener |
| `href`, `src`, `action`, `formaction` | URL/navigation/resource | Validate URL semantics, then attr binding |
| `target` | Nơi mở browsing context | Chọn từ enum và phối hợp `rel` phù hợp |
| `sandbox` / `allow` trên iframe | Capability policy | Do code tin cậy quyết định, không nhận text tự do |
| `nonce`, `integrity` | Thuộc tính ảnh hưởng CSP/subresource integrity | Do cơ chế bảo mật của ứng dụng cấp; không cho client tự đặt |

### 15.1. srcdoc có thể nhận HTML sau khi attribute được parse

Một iframe:

~~~html
<iframe srcdoc="{{ user_html }}"></iframe>
~~~

có thể được dựng **đúng quoted attribute** nhờ HTML autoescape, nhưng browser vẫn diễn giải giá trị `srcdoc` như **HTML document**. Do đó, nếu user HTML không được kiểm soát, bạn đã tạo một **HTML injection sink mới** bên trong iframe. Cần đánh giá sanitizer, iframe sandbox, origin isolation và policy tài nguyên nếu sản phẩm thật sự yêu cầu render user-authored HTML.

**HTML attribute encoding không biến một chuỗi HTML tùy ý thành “plain text document” trong `srcdoc`.**

### 15.2. srcset không phải một URL đơn lẻ

`srcset` có cú pháp danh sách URL kèm width/density descriptors. Nếu ứng dụng cho client gửi toàn bộ `srcset` raw, một URL validator cho một link đơn có thể không bao phủ hết. Hãy dùng **mảng object có schema** gồm URL đã kiểm soát và width/density hợp lệ, sau đó serialize bằng một builder đáng tin.

## 16. Attribute name là cấu trúc, không phải attribute value

Một anti-pattern khác:

~~~python
# KHÔNG AN TOÀN: user chọn tên thuộc tính hoặc toàn bộ fragment.
html = "<div " + user_attribute_name + '="' + safe_value + '"></div>'
~~~

Dù `safe_value` đã được encode đúng, `user_attribute_name` vẫn nằm ở **vị trí cú pháp**. Nó có thể quyết định browser sẽ diễn giải value như text, URL, event code, CSS hay thậm chí ảnh hưởng chính sách security-sensitive attributes.

**Không có một “attribute name encoder” tổng quát có thể biến arbitrary input thành tên thuộc tính an toàn về ngữ nghĩa.** Phải dùng:

- Tên literal do developer chọn.
- Một **allowlist** rất nhỏ theo tag và mục đích.
- Kiểm tra quyền trước khi cho phép chọn thuộc tính nhạy cảm.
- DOM/component APIs với tên thuộc tính cố định nếu có thể.

### 16.1. Cho user chọn option thay vì attribute

Thay vì:

~~~json
{"attribute_name": "onclick", "attribute_value": "some text"}
~~~

hãy thiết kế:

~~~json
{"field_hint": "shipping_address"}
~~~

Backend map `field_hint` sang thuộc tính dữ liệu thích hợp, ví dụ `aria-label` hoặc text hiển thị, từ tập đã được duyệt. Người dùng chỉ chọn **tính năng nghiệp vụ**, không chọn ngữ pháp HTML.

## 17. data-* và aria-* cũng không tự tin cậy ở sink tiếp theo

Thuộc tính `data-*` hữu ích để truyền metadata tới JavaScript và thường mang ngữ nghĩa dữ liệu:

~~~html
<div id="preview" data-note="{{ note }}"></div>
~~~

Nếu autoescaping đúng, `note` không phá HTML attribute. Nhưng JavaScript có thể đọc:

~~~javascript
const note = document.getElementById("preview").dataset.note;
~~~

Giá trị lấy ra **vẫn là dữ liệu không đáng tin**. Nếu tiếp tục:

~~~javascript
// ANTI-PATTERN: biến data-note thành HTML source.
panel.innerHTML = note;
~~~

có thể phát sinh **DOM XSS** ở sink thứ hai. Cách an toàn:

~~~javascript
panel.textContent = note;
~~~

Tương tự, `aria-label`, `title` hoặc `alt` không tự là nguồn dữ liệu đáng tin cho một bước xử lý khác. Nếu chuỗi được dùng trong selector, URL, JSON, search expression hoặc LLM prompt, phải đánh giá **ngữ cảnh mới**.

### 17.1. Không lạm dụng data-* để lưu bí mật

`data-*` thường truy cập được từ DOM/page scripts, extension hoặc người dùng đang xem trang. Không lưu token xác thực, secret, thông tin nội bộ hoặc dữ liệu tenant khác vào attribute chỉ vì nó “ẩn trên UI”.

HTML encoding **không mã hóa bí mật** và không phải cơ chế bảo vệ truy cập.

## 18. Input validation, encoding và sanitization có vai trò khác nhau

| Biện pháp | Giải quyết chính | Không thay thế được |
| --- | --- | --- |
| **Schema validation** | Kiểu dữ liệu, độ dài, enum, business format | Contextual output encoding |
| **HTML attribute encoding** | Ngăn value trở thành cú pháp markup/attribute mới | URL policy, JS/CSS code safety |
| **URL validation** | Kiểm soát scheme/host/path và mục đích điều hướng | HTML attribute encoding khi serialize |
| **HTML sanitization** | Cho phép subset HTML an toàn khi phải nhận rich text | Template source safety, authorization, nested sinks ngoài policy |
| **DOM safe APIs** | Truyền data qua properties/text thay vì parse HTML string | URL/CSS/event semantics của thuộc tính |
| **CSP / Trusted Types** | Giảm tác động của một số XSS và hạn chế unsafe DOM sinks | Thay thế code-side contextual encoding |
| **Authorization** | Kiểm tra actor có quyền xem/đổi tài nguyên không | Browser parsing và output encoding |

### 18.1. “Chỉ nhận chữ và số” có đủ không?

Một form họ tên, địa chỉ hoặc ghi chú có thể hợp lệ khi chứa dấu nháy, dấu `&` hoặc ký tự Unicode. Cấm hết ký tự đặc biệt vừa gây hỏng chức năng vừa không giải quyết nguyên nhân nếu code vẫn nối raw input ở vị trí HTML source.

Validate theo nghiệp vụ, rồi **encode khi xuất ra đúng sink**. Ví dụ tên `O'Brien` hoàn toàn có thể nằm trong `value="..."` an toàn khi encode attribute.

### 18.2. Rich text là nhu cầu riêng

Nếu ứng dụng cho phép người dùng nhập HTML có định dạng, không nên đặt raw markup vào `title`, `value` hoặc một attribute thông thường. Dùng rich-text editor/AST, sanitizer với tập tag/attribute/URL cho phép, render ở **HTML content sink** được kiểm soát và vẫn giới hạn các thuộc tính nhạy cảm. Sanitizer phải được duy trì theo phiên bản và kiểm thử thực tế.

## 19. Encoding khi nào? Tránh double encoding và ngữ cảnh lẫn lộn

**Quy tắc:** lưu và xử lý data ở dạng giá trị phù hợp; **encode càng gần điểm xuất ra sink càng tốt** theo loại sink đó.

Ví dụ một tên người dùng có `&`:

~~~text
Dữ liệu nguồn:
  R&D

HTML source trong quoted attr:
  value="R&amp;D"

Giá trị DOM sau parse:
  R&D
~~~

Nếu ứng dụng encode từ lúc ghi database rồi đến khi render lại encode lần thứ hai, browser có thể hiển thị `R&amp;D` như text thay vì `R&D`, gây **double encoding**.

### 19.1. Không tự decode để “sửa” hiển thị

Một sai lầm tương tự là gọi HTML entity decoding trên giá trị được người dùng nhập **trước khi đưa raw trở lại HTML source**, khiến ranh giới escaping biến mất. Quy tắc tốt hơn:

- Không đánh dấu dữ liệu chưa tin cậy là safe HTML.
- Không lưu một “chuỗi đã escaped cho mọi mục đích”.
- Để template engine/DOM API xử lý đúng ngữ cảnh cuối.
- Nếu pipeline thực sự có nhiều lớp encoding, định nghĩa contract rõ ở từng bước; kiểm thử đường đi end-to-end.

### 19.2. Canonicalization khác encoding

URL decoding, Unicode normalization, loại bỏ khoảng trắng và biến đổi case có thể thay đổi giá trị trước khi xuất. Chúng cần diễn ra theo **hợp đồng của field**; không được validate một giá trị rồi sử dụng phiên bản khác sau bước transform mà không kiểm tra lại.

Tuy nhiên, canonicalization **không thay thế** HTML attribute escaping. Một chuỗi đã normalize vẫn có thể chứa dấu nháy hoặc `&` có ý nghĩa với HTML.

## 20. Case study: hồ sơ người dùng và nút mở tài liệu

Một trang hồ sơ hiển thị tên và cung cấp liên kết đến tài liệu mà người dùng được phép xem.

Request:

~~~json
{
  "display_name": "O'Brien & Co.",
  "document_id": "doc_123"
}
~~~

### 20.1. Thiết kế ban đầu có ba lỗi

~~~python
# KHÔNG AN TOÀN: ghép raw input vào HTML.
name = request_data["display_name"]
url = request_data.get("document_url", "")

html = (
    '<input name="display_name" value="' + name + '">'
    '<a href="' + url + '">Mở tài liệu</a>'
)
~~~

Vấn đề:

1. `name` có thể phá attribute value.
2. `url` được client chọn tùy ý, không có URL policy.
3. Không chứng minh actor có quyền xem tài liệu; một URL hoặc ID hợp lệ không tự là authorization.

### 20.2. Thiết kế cải tiến

Backend:

~~~python
from urllib.parse import quote

def build_document_path(actor, doc_id, repository):
    if type(doc_id) is not str or not 1 <= len(doc_id) <= 64:
        raise ValueError("Invalid document ID")
    if not doc_id.isascii() or not doc_id.replace("_", "").isalnum():
        raise ValueError("Invalid document ID")

    # Helper nghiệp vụ: xác minh quyền actor + tenant đối với document.
    repository.require_can_view(actor, doc_id)

    # Chọn route nội bộ cố định, encode path component khi cần.
    return "/documents/" + quote(doc_id, safe="")
~~~

Template `profile.html`:

~~~html
<label for="display-name">Tên hiển thị</label>
<input
  id="display-name"
  type="text"
  name="display_name"
  value="{{ display_name }}"
>

<a href="{{ document_path }}" rel="noopener">
  Mở tài liệu
</a>
~~~

Server render `display_name` và `document_path` bằng template engine có **HTML autoescape bật**. `document_path` được tạo từ route do server kiểm soát, không phải URL tùy ý client gửi. Endpoint `/documents/...` phải **tự kiểm tra quyền một lần nữa** khi tài liệu được tải, không chỉ ở lúc tạo link.

`repository.require_can_view` là helper ứng dụng minh họa, không phải API có sẵn. Hệ thống thật phải xác minh tenant/owner/role và trạng thái tài liệu; không coi path là bí mật bảo vệ truy cập.

### 20.3. Những điều cần test

- Tên có dấu nháy, `&`, dấu `<`, `>` hiển thị lại đúng trong input.
- HTML parser chỉ thấy đúng những thuộc tính mà template đã định.
- `href` vẫn là route nội bộ đã được server tạo.
- User tenant A không thể tạo hoặc mở link tới document tenant B.
- DOM không có inline event handler hoặc dynamic style do input tạo.
- User data đọc từ DB không bị gắn nhãn safe HTML khi render lại.
- Một giá trị đã được decode từ DOM không được ghép vào `innerHTML` ở bước tiếp theo.

## 21. Viết unit test cho attribute encoding

Có thể kiểm tra một HTML fragment với Python `html.parser.HTMLParser`. Đây là kiểm thử parser chuẩn của Python, **không phải trình duyệt đầy đủ**, nhưng hữu ích để phát hiện việc input tạo thêm thuộc tính.

~~~python
from html import escape
from html.parser import HTMLParser

def render_input(name: str) -> str:
    return '<input name="display_name" value="' + escape(name, quote=True) + '">'

class InputCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.input_attrs = []

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            self.input_attrs.append(dict(attrs))

def parse_inputs(html: str):
    parser = InputCollector()
    parser.feed(html)
    parser.close()
    return parser.input_attrs

def test_quotes_do_not_create_attributes():
    value = '" data-preview="enabled'
    attrs = parse_inputs(render_input(value))

    assert len(attrs) == 1
    assert attrs[0]["name"] == "display_name"
    assert attrs[0]["value"] == value
    assert "data-preview" not in attrs[0]

def test_symbols_are_preserved_as_data():
    value = 'O\'Brien & Co. <review> "ready"'
    attrs = parse_inputs(render_input(value))

    assert attrs[0]["value"] == value
    assert set(attrs[0]) == {"name", "value"}

def test_literal_entity_text_is_preserved():
    value = "&quot;"
    attrs = parse_inputs(render_input(value))

    assert attrs[0]["value"] == value
~~~

Điều quan trọng trong assertions:

- Parser chỉ có **một phần tử input**.
- Tập attribute names vẫn là **tập cố định** do code tạo.
- Giá trị DOM/parsed attribute đúng bằng **dữ liệu gốc**.
- Không chỉ so sánh output source có chuỗi `&quot;` vì encoder có thể sử dụng dạng entity tương đương.

### 21.1. Hạn chế của unit test này

`HTMLParser` không mô phỏng đầy đủ HTML5 browser parsing, DOM mutations, JavaScript execution, CSS/URL semantics hoặc framework hydration. Với ứng dụng giao diện quan trọng, cần bổ sung **browser-based integration tests** để kiểm tra DOM sau render và sự kiện thực tế.

Không sử dụng các chuỗi thử phá hoại, gọi mạng hay truy xuất dữ liệu thật. Input có dấu nháy và tên attribute phụ vô hại đủ để minh họa ranh giới markup.

## 22. Browser integration test: kiểm tra DOM thay vì chỉ xem HTML string

Ví dụ dạng kiểm thử bằng Playwright (JavaScript), giả định trang test đã tải một form được render từ dữ liệu tổng hợp:

~~~javascript
import { test, expect } from "@playwright/test";

test("quoted attribute preserves user data", async ({ page }) => {
  const value = '" data-preview="enabled';

  // Route test trong hệ thống thực phải nhận dữ liệu test qua fixture
  // hoặc cơ chế API giả lập; không gửi dữ liệu khách hàng thật.
  await page.goto("/test/profile-attribute");

  const input = page.locator('input[name="display_name"]');
  await expect(input).toHaveCount(1);

  // Giả định server đã render value từ fixture.
  await expect(input).toHaveAttribute("value", value);
  await expect(input).not.toHaveAttribute("data-preview");
});
~~~

Đây là **khung test**; fixture/route cần được xây dựng trong ứng dụng test. Không thể kiểm chứng encoding từ `page.goto` nếu fixture không thật sự đưa `value` qua **đường server render cần kiểm tra**. Nên tạo test fixture có input đúng chuỗi này rồi render bằng template production tương ứng.

### 22.1. Nên assert những gì?

1. DOM có đúng số lượng phần tử/tag dự kiến.
2. Không có attribute mới ngoài những thuộc tính template định nghĩa.
3. `getAttribute` hoặc DOM property trả **giá trị literal gốc**.
4. Không xuất hiện inline `on*` handler từ dữ liệu.
5. Link không mang scheme/host ngoài policy.
6. Text hiển thị và giá trị ô nhập không bị double encoding.
7. Những đường render khác như email preview, table cell, tooltip và export cũng được thử nếu chúng sử dụng attribute binding.

## 23. Ma trận kiểm thử theo context

| Ngữ cảnh | Input hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| `value="..."` | Dấu nháy kép | Không kết thúc attribute, DOM giữ nguyên value |
| `title='...'` | Dấu nháy đơn | Không kết thúc attribute |
| Quoted attribute | `&`, `<`, `>` | Value bảo toàn, source được encode |
| Quoted attribute | Text `&quot;` literal | DOM giữ nguyên chuỗi literal |
| Unquoted value | Dữ liệu có khoảng trắng | Không dùng thiết kế này; chuyển sang quoted binding |
| Event handler | Raw text từ user ở `onclick` | Không có data-to-code; dùng event listener |
| `href` | URL có scheme ngoài allowlist | Bị từ chối trước khi bind |
| `src` / `formaction` | URL điều hướng/tải resource | URL policy riêng theo mục đích |
| `style` | CSS source do user gửi | Bị từ chối hoặc map sang class/preset |
| `srcdoc` | User-authored HTML | Cô lập/sanitize theo chính sách; không coi attribute encode là đủ |
| `srcset` | Danh sách URL/descriptors | Validate từng thành phần rồi serialize có cấu trúc |
| Dynamic attribute name | Client gửi `onerror`/`href` | Bị từ chối nếu ngoài allowlist |
| `data-*` | Chuỗi có HTML-like text | Lưu như data, consumer tiếp theo dùng `textContent` |
| Boolean attribute | Value là chuỗi `false` | Bind boolean semantic thay vì interpolate string |
| Server template | Input chứa `{{ ... }}` | Chỉ là value, không được compile thành template |
| Stored content | Text đọc từ database | Vẫn encode tại output sink |
| Unicode | Tiếng Việt, emoji, combining characters | Bảo toàn dữ liệu và encoding |
| Double encoding | `R&D` | DOM là `R&D`, không thành `R&amp;D` |
| Cross-tenant | Field/URL tới resource khác tenant | API từ chối dù encoding đúng |
| Output reuse | DOM attribute đưa vào `innerHTML` | Không parse lại; dùng safe DOM properties |
| Browser differences | Cùng fragment trên browser hỗ trợ | DOM có cùng thuộc tính và value mong đợi |

## 24. Những ngộ nhận thường gặp

**“Chỉ escape dấu `<` và `>` là đủ.”** Không. Trong quoted attribute, dấu nháy delimiting đóng vai trò trọng yếu; dấu `&` cũng cần xử lý để bảo toàn data và tránh entity interpretation.

**“Cứ có dấu nháy quanh attribute là an toàn.”** Chưa đủ nếu input không được encode. Dấu nháy xuất hiện trong input có thể kết thúc value sớm khi nối raw.

**“Có HTML attribute encoder thì bất kỳ attribute nào cũng an toàn.”** Không. `onclick` chứa JavaScript, `style` chứa CSS, `href` chứa URL và `srcdoc` chứa HTML document. Mỗi loại có semantics và policy khác.

**“setAttribute tự loại bỏ mọi XSS.”** Không. DOM API không parse markup string thông thường, nhưng value ở event handler hoặc URL attribute vẫn có thể được interpreter khác xử lý.

**“URL encoding thay cho HTML attribute encoding.”** Không. URL encoding dùng để xây thành phần URL; khi serialize URL vào HTML source vẫn cần HTML attribute binding/encoding. Và cả hai không thay URL scheme validation.

**“Autoescape giúp an toàn ngay cả khi dùng `|safe`.”** Không. Các marker “safe” thường bỏ qua escaping theo cơ chế engine, cần audit chặt và không áp với input raw.

**“HTML entity trong source là giá trị người dùng sẽ nhìn thấy.”** Browser sẽ decode entities. Nên test parsed DOM value và tránh double escaping.

**“Unquoted attribute có autoescape nên chắc chắn an toàn.”** Không nên mặc định. Quoted attribute values là quy tắc thiết kế đơn giản và đáng tin hơn.

**“Data attribute chỉ chứa data nên luôn an toàn.”** Chỉ ở bước tạo attribute có thể an toàn. Nếu JS đọc `dataset` rồi đưa vào `innerHTML`/URL/code sink, rủi ro mới phát sinh.

**“Đã lưu bằng prepared SQL thì không cần HTML encoding.”** Sai. SQL binding chống SQL injection tại database; nội dung từ DB vẫn không đáng tin khi được đưa vào HTML.

**“CSP thay thế escaping.”** Không. CSP là defense in depth với những điều kiện cụ thể, không thay việc giữ dữ liệu trong đúng context. Một số lỗi markup, URL và lộ dữ liệu vẫn xảy ra dù CSP được bật.

**“Encode ngay lúc lưu database là tốt nhất.”** Không mặc định. Chuỗi đã encode cho HTML attribute có thể sai khi dùng trong JSON/SQL/CSV; hãy encode theo sink ở lúc render.

## 25. Checklist code review

1. **Đã xác định HTML sink chưa?** Dữ liệu đi vào text node, quoted attribute, unquoted attribute, URL, JS, CSS hay `srcdoc`?
2. **Có nối HTML source từ input không?** Tìm string concatenation, template literals hoặc `innerHTML` chứa request/DB values.
3. **Attribute value có luôn được quote không?** Tránh `title=DATA` hoặc `value=DATA` với text động.
4. **Attribute encoder có đúng context không?** Thư viện/template engine có autoescape thật sự bật và không bị đánh dấu safe?
5. **Những ký tự `& < > " '` được xử lý và bảo toàn data đúng không?**
6. **Attribute name/tag name có cố định không?** Nếu động, đã allowlist theo tag/operation?
7. **URL-valued attribute có URL policy riêng không?** Scheme, host/origin, path, redirects và authorization?
8. **Có inline `on*` event handlers nhận raw input không?** Thay bằng listener và variables.
9. **Có style/srcdoc/srcset là sublanguage sink không?** Dùng cấu trúc, presets hoặc isolation thay raw text.
10. **Boolean/security attributes có do code/permissions quyết định không?** Tránh input quyết định `disabled`, `sandbox`, `nonce`, `integrity` tùy ý.
11. **Có DOM `setAttribute` ở thuộc tính nguy hiểm hoặc dùng `innerHTML` không?**
12. **Dữ liệu từ `data-*`/DOM attribute có đi sang parser khác không?** Khi đó cần bảo vệ ở sink tiếp theo.
13. **Template engine có bị render hai lần không?** User data phải là context variable, không thành template source.
14. **Có double encoding/decoding ngoài ý muốn không?** Test parsed DOM value bằng input có `&quot;` và `&`.
15. **Có authorization theo tenant/resource trước render và ở endpoint đích không?**
16. **Đã thử trong browser thật chưa?** Assert DOM attribute names, values, link destinations và handlers.
17. **Có kiểm thử Unicode, quote, whitespace, null/empty, độ dài và dữ liệu nhiều nguồn không?**
18. **Output có dùng lại trong email, PDF, JSON, CSV hoặc AI tools không?** Mỗi sink cần chính sách riêng.

## 26. Bài tập thực hành

### Bài 1 — Giữ đúng ranh giới attribute

Cho đoạn mã:

~~~python
html = '<input value="' + request.args["name"] + '">'
~~~

**Yêu cầu:** giải thích vì sao input có dấu nháy kép có thể tạo thuộc tính mới. Viết lại với HTML attribute encoder và dẫn giải vì sao parsed DOM vẫn giữ nguyên value.

### Bài 2 — Quoted và unquoted

So sánh:

~~~html
<input title="{{ note }}">
<input title={{ note }}>
~~~

**Yêu cầu:** trình bày khác biệt HTML parser context và lý do chọn mẫu thứ nhất với autoescape bật. Nêu trường hợp nào vẫn không an toàn dù quote đầy đủ (ví dụ khi tên thuộc tính là event handler).

### Bài 3 — URL không chỉ là markup

Một ứng dụng có:

~~~html
<a href="{{ target_url }}">Mở trang</a>
~~~

**Yêu cầu:** liệt kê hai bước độc lập để bảo vệ link; giải thích vì sao HTML encoding không chứng minh scheme/origin hợp lệ. Đề xuất mẫu tạo relative URL từ route và ID do server đã kiểm tra.

### Bài 4 — DOM API và interpreter con

Một developer đổi từ nối `innerHTML` sang:

~~~javascript
button.setAttribute("onclick", userValue);
~~~

**Yêu cầu:** phân tích vì sao rủi ro data-to-JavaScript vẫn tồn tại. Viết lại bằng `addEventListener` và `input.value` hoặc `dataset`, nhưng không biên dịch chuỗi thành handler source.

### Bài 5 — Double encoding

Ứng dụng lưu `R&amp;D` vào DB vì tưởng đã “làm sạch HTML”, sau đó Jinja autoescape thêm lần nữa.

**Yêu cầu:** mô tả vì sao tên hiển thị bị sai; đề xuất lưu giá trị `R&D` ở data layer và encode chỉ tại sink HTML/attribute thích hợp. Nêu test bằng DOM value sau parse.

### Bài 6 — data-* dẫn đến DOM XSS

Template an toàn:

~~~html
<div id="comment" data-note="{{ note }}"></div>
~~~

Script đọc `dataset.note` rồi nối vào `innerHTML`.

**Yêu cầu:** xác định bước tạo attribute có thể đúng, nhưng bước tiêu thụ value ở sink mới sai như thế nào; sửa bằng `textContent`.

## 27. Kết luận

**Attribute context encoding** là kỹ thuật nền tảng chống HTML injection/XSS khi giá trị không đáng tin được đưa vào **thuộc tính HTML có dấu nháy**. Ứng dụng phải giữ **attribute name, tag structure và vị trí dữ liệu** do code tin cậy kiểm soát; dùng HTML attribute encoder hoặc framework binding phù hợp để dấu nháy, `&` và các ký tự đặc biệt không thoát khỏi vai trò **value**.

Tuy nhiên, **một thuộc tính HTML có thể chứa thêm một ngôn ngữ**: URL trong `href`, JavaScript trong `onclick`, CSS trong `style`, HTML document trong `srcdoc` hoặc danh sách URL trong `srcset`. Vì vậy, **encoding đúng HTML chưa tự làm nội dung của các subcontext này an toàn**. Hướng bền vững là không cho data quyết định code/attribute name, dùng DOM/component APIs, URL validation, class/preset allowlist, data model tối thiểu và quyền phù hợp.

Nguyên tắc xuyên suốt module phòng chống injection là **tách dữ liệu khỏi cú pháp tại từng sink**. Một chuỗi đã được lưu an toàn trong SQL vẫn cần HTML attribute encoding khi render; một giá trị đã an toàn trong HTML attribute vẫn cần kiểm soát mới nếu được đưa sang JavaScript, CSS, shell, template, XPath hoặc công cụ AI. Đọc đúng ngữ cảnh trước khi chọn encoding là chìa khóa để bảo vệ ranh giới này.
