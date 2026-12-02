# Không mark untrusted HTML safe: giữ đúng ranh giới giữa dữ liệu và mã HTML

## 1. Vì sao không được đánh dấu HTML chưa tin cậy là “safe”?

Trong các hệ thống hiển thị nội dung web, người dùng thường nhập **tên, bình luận, mô tả sản phẩm, bài viết, chữ ký email hoặc nội dung rich text**. Những giá trị này là **dữ liệu**, ngay cả khi bản thân chuỗi chứa các ký tự giống HTML như `<b>`, `<a>` hoặc `<script>`. Một template engine hoặc UI framework thường có cơ chế **escape** dữ liệu trước khi chèn vào HTML, giúp trình duyệt hiển thị ký tự thay vì diễn giải chúng như markup do ứng dụng tạo ra.

Lỗ hổng xuất hiện khi developer dùng một API hoặc một cờ đánh dấu rằng chuỗi **“đã an toàn”** để **bỏ qua escaping**, trong khi giá trị vẫn có thể được người dùng, đối tác, tài liệu tải lên, database hoặc mô hình AI điều khiển. Khi đó trình duyệt có thể phân tích HTML từ nguồn không tin cậy; nếu nội dung có khả năng tạo script/event handler/URL nguy hiểm, ứng dụng có thể mắc **Cross-Site Scripting (XSS)** hoặc HTML injection.

Ví dụ với Jinja2:

```jinja2
{# Cách hiển thị văn bản: autoescaping xử lý các ký tự HTML. #}
<p>{{ comment }}</p>

{# NGUY HIỂM nếu comment do người dùng nhập và chưa được sanitize: #}
<p>{{ comment | safe }}</p>
```

Filter `safe` không kiểm tra comment có thực sự an toàn hay không. Nó **thay đổi cách template engine đối xử với giá trị**: dữ liệu được coi là markup đã tin cậy, nên cơ chế HTML escaping bị bỏ qua ở vị trí đó. Với các framework khác, những API như `mark_safe`, `html_safe`, `raw`, `dangerouslySetInnerHTML` hoặc `bypassSecurityTrustHtml` có thể tạo vấn đề tương tự khi sử dụng sai.

**Nguyên tắc chính:** Không bao giờ chuyển một chuỗi chưa tin cậy thành *trusted/safe HTML* chỉ để giữ nguyên định dạng hoặc sửa lỗi hiển thị. Nếu nội dung chỉ là văn bản, **giữ nó là text và để framework escape**. Nếu nghiệp vụ thật sự cho phép một tập HTML, phải **sanitize theo chính sách rõ ràng trước khi render HTML**, kiểm soát ngữ cảnh hiển thị và kiểm thử kết quả.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **HTML escaping**, **HTML sanitization** và thao tác **mark safe**.
2. Nhận diện các API bỏ qua escaping trong Jinja2, Django, Rails, React, Vue, Svelte và Angular.
3. Phân biệt XSS, HTML injection, server-side template injection (SSTI) và các ranh giới liên quan.
4. Thiết kế đường xử lý **plain text** và **rich-text HTML** riêng biệt, theo nguồn gốc tin cậy của dữ liệu.
5. Kiểm soát URL, attribute, SVG, CSS, HTML fragment và ngữ cảnh DOM khi sanitize.
6. Viết negative tests để bảo đảm HTML chưa được duyệt không thể được render như mã có thể thực thi.

## 2. Trust boundary: chuỗi text trở thành cú pháp DOM ở đâu?

Một ứng dụng có thể nhận một bình luận rồi hiển thị cho nhiều người dùng:

```mermaid
flowchart TD
    A["User / webhook / file / DB / AI output"] --> B["Parse + validate dữ liệu"]
    B --> C{"Yêu cầu hiển thị loại gì?"}
    C -->|"Plain text"| D["Text value + framework autoescaping"]
    C -->|"Rich HTML được cho phép"| E["HTML sanitizer theo allowlist"]
    E --> F["Chỉ HTML fragment đã được sanitize"]
    D --> G["HTML / DOM output"]
    F --> G
    C -->|"Mark untrusted input safe"| X["Bỏ escaping trên dữ liệu chưa duyệt"]
    X --> Y["HTML injection / XSS risk"]
    G --> H["Browser diễn giải theo context"]
```

Ở đây có ít nhất ba trách nhiệm khác nhau:

- **Input validation:** comment có đúng kiểu string, giới hạn độ dài, encoding và quyền tạo/sửa không?
- **HTML output handling:** comment được hiển thị như văn bản hay cho phép HTML fragment? Framework escape hay sanitizer được áp dụng ở đâu?
- **Authorization:** người dùng có quyền sửa nội dung nào, người xem có quyền truy cập tài nguyên nào, và bản render có chứa dữ liệu của tenant khác không?

Không nên nói “đầu vào đã qua backend nên an toàn”: một bình luận được lưu bằng SQL prepared statement **vẫn là dữ liệu chưa tin cậy** khi đọc lên để hiển thị. Parameterization ở tầng SQL ngăn SQL injection tại thời điểm lưu, nhưng **không biến chuỗi đó thành trusted HTML**.

### Ranh giới quan trọng nhất

| Trạng thái của chuỗi | Ví dụ | Được phép làm gì? |
| --- | --- | --- |
| **Untrusted text** | Tên người dùng, comment, title | Đưa vào text node hoặc template có autoescaping |
| **Untrusted rich HTML** | Nội dung editor WYSIWYG, HTML import từ đối tác | Phân tích và sanitize bằng policy trước khi chèn thành HTML |
| **Sanitized HTML fragment** | Kết quả sanitizer đã được cấu hình và kiểm thử | Có thể đưa vào **HTML-fragment sink phù hợp**, không mặc định phù hợp mọi context |
| **Trusted application markup** | HTML literal do developer viết/review | Có thể render trực tiếp trong template/source thuộc ứng dụng |
| **Trusted script/style/URL** | Nội dung cho interpreter khác | Cần policy khác; việc HTML fragment được sanitize không tự khiến nó an toàn cho JS/CSS/URL |

Từ khóa `safe` trong API thường là **lời khẳng định từ lập trình viên**, không phải một hệ thống tự chứng minh nội dung đã sạch. Vì thế, review bảo mật phải tìm được **lý do cụ thể và nguồn gốc** của mỗi giá trị được đánh dấu “safe”.

## 3. Phân biệt escaping, sanitization và “mark safe”

### 3.1. HTML escaping: hiển thị dữ liệu như văn bản

Khi chuỗi `"<b>Xin chào</b>"` được chèn vào **HTML text context** bằng output encoding, ký tự đặc biệt được biểu diễn thành HTML entities:

```text
Input:          <b>Xin chào</b>
HTML-escaped:   &lt;b&gt;Xin chào&lt;/b&gt;
Browser shows:  <b>Xin chào</b> (dưới dạng chữ, không phải thẻ b)
```

Output encoding giúp dấu `<` trong dữ liệu không bị coi là bắt đầu một phần tử HTML. Trong nhiều template engine và UI framework, đây là chế độ mặc định khi render một **string value** đúng vị trí. Hãy giữ mặc định này cho tên, bình luận dạng text, mô tả thông thường và giá trị từ API.

### 3.2. HTML sanitization: cho phép một tập markup có kiểm soát

Một trình soạn thảo rich text có thể cần hỗ trợ `<strong>`, `<em>`, `<p>`, `<ul>` và các liên kết. Nếu escape toàn bộ, người dùng sẽ thấy cả thẻ HTML thay vì định dạng. Trong trường hợp này, **sanitizer HTML được thiết kế cho nội dung không tin cậy** có thể phân tích DOM/HTML và chỉ giữ các phần tử, thuộc tính và URL đã được chính sách cho phép.

Ví dụ chính sách sản phẩm:

- Cho phép `p`, `strong`, `em`, `ul`, `ol`, `li`, `br`, `a`.
- Chỉ cho `href` có scheme phù hợp, chẳng hạn `https:` hoặc các đường dẫn tương đối được chính sách chấp nhận.
- Không cho event attributes như `onclick`, `onerror`; không cho `script`, `iframe` hoặc phần tử/cơ chế được coi là nguy hiểm đối với chức năng.
- Không cho style tùy ý, SVG/MathML hoặc URL scheme đặc biệt trừ khi có nhu cầu và kiểm soát riêng.

Sanitizer phải được cập nhật và kiểm thử theo môi trường browser/server thực tế. **Một regex tự viết để xóa `<script>` không phải HTML sanitizer đáng tin**: HTML parser có nhiều cách xử lý entity, attribute, fragment, malformed markup và namespace.

### 3.3. Mark safe: bỏ qua cơ chế escaping

`mark_safe`, `|safe`, `html_safe` hoặc các cơ chế tương đương thường chỉ thay đổi **trạng thái tin cậy của giá trị trong framework**. Nếu giá trị chưa được sanitize, thao tác này làm mất một tầng bảo vệ; nó **không tự sanitize**.

```text
Untrusted input
   ├─> Đưa làm text + escaping                 → ưu tiên cho văn bản
   ├─> Sanitize HTML bằng allowlist, rồi render → dùng cho rich text được phép
   └─> Mark raw input as safe                  → mất lớp escaping; nguy cơ XSS
```

Một chuỗi đã sanitize có thể phù hợp làm **HTML fragment**, nhưng không nên được tái sử dụng nguyên dạng trong `<script>`, CSS, URL hoặc một template/expression source mới. **An toàn luôn phụ thuộc ngữ cảnh cuối cùng**, không chỉ một nhãn “safe” có hiệu lực mọi nơi.

## 4. Autoescaping không phải sanitizer và cũng không phải bảo vệ SSTI

Ba khái niệm dễ bị nhầm:

1. **Autoescaping:** mặc định encode giá trị đầu ra cho HTML hoặc một context do engine hỗ trợ.
2. **Sanitization:** kiểm tra, loại bỏ hoặc biến đổi markup chưa tin cậy theo chính sách phần tử/thuộc tính/URL được phép.
3. **SSTI prevention:** không cho dữ liệu chưa tin cậy trở thành **template source** để template engine biên dịch và thực thi.

Ví dụ trong Jinja2:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ comment }}</p>")

untrusted = "<b>Xin chào</b>"
assert template.render(comment=untrusted) == (
    "<p>&lt;b&gt;Xin chào&lt;/b&gt;</p>"
)
```

Với template source cố định, `comment` chỉ là **context value**, không được Jinja2 parse lại như source. HTML autoescaping bảo vệ text context. Nhưng nếu một chương trình ghép `comment` vào source **trước khi compile**, có thể xuất hiện SSTI, một loại injection ở **phía server**. Bật autoescape hoặc không thêm `|safe` cũng **không tự sửa** lỗi compile template source từ user input.

Ngược lại, dùng template cố định nhưng `{{ comment | safe }}` có thể tạo **XSS** mà không có SSTI. Đây là hai ranh giới khác nhau:

| Ranh giới | Câu hỏi | Phòng vệ cốt lõi |
| --- | --- | --- |
| **Server template source** | Có ghép input vào mã nguồn template trước khi parse không? | Template cố định + context value |
| **Browser HTML/DOM** | Output chứa HTML do user kiểm soát và bị render như markup không? | HTML escaping hoặc sanitization đúng ngữ cảnh |
| **Script/URL/attribute** | Giá trị cuối cùng có đi vào JavaScript, URL hoặc thuộc tính đặc biệt không? | Contextual encoding, policy giá trị và DOM API phù hợp |

Khi test, một chuỗi chứa cú pháp `{{ 7 * 7 }}` giúp minh họa SSTI ở source Jinja2; một chuỗi chứa thẻ HTML là bài toán output HTML. **Không dùng một phép thử duy nhất để kết luận cả hai loại lỗi**.

## 5. Những API “safe/raw HTML” phổ biến cần nhận diện

| Nền tảng | Cơ chế bỏ escaping hoặc chèn HTML | Ý nghĩa khi input chưa tin cậy |
| --- | --- | --- |
| **Jinja2 / Flask** | Filter `|safe`; `markupsafe.Markup` | Đánh dấu chuỗi là HTML đáng tin, bỏ autoescape cho giá trị đó |
| **Django templates** | `mark_safe(...)`, filter `safe` | Đánh dấu chuỗi an toàn cho HTML output dù chưa chắc đã sanitize |
| **Ruby on Rails** | `raw(...)`, `html_safe` | Cho chuỗi vào HTML output như markup, không escape như text |
| **React** | `dangerouslySetInnerHTML` | Đưa HTML string vào DOM sink; React không sanitize thay ứng dụng |
| **Vue** | Directive `v-html` | Hiển thị raw HTML thay vì text interpolation đã escape |
| **Svelte** | `{@html ...}` | Render raw HTML; không mặc nhiên sanitize |
| **Angular** | `bypassSecurityTrustHtml(...)` | Chủ động bỏ qua sanitizer bảo vệ HTML của Angular |
| **Handlebars** | Triple-stash `{{{value}}}` hoặc `SafeString` | Bỏ escaping mà double-stash thông thường áp dụng |
| **DOM APIs** | `innerHTML`, `insertAdjacentHTML` | Đưa chuỗi vào HTML parser; cần sanitization/trusted input |

**Không có một API duy nhất để “biến chuỗi thành HTML an toàn” áp dụng mọi framework.** Cơ chế safe thường là **bypass hoặc khẳng định về trust**, không phải bước kiểm tra độc lập. Tên API đôi khi có chữ “safe” hoặc “trust” nên càng cần lưu ý nó đã được cấp cho **chuỗi từ đâu**.

### Cách rà soát nhanh trong code review

Tìm các vị trí dùng `safe`, `Markup`, `mark_safe`, `html_safe`, `raw`, `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `bypassSecurityTrustHtml`, `SafeString`, `innerHTML` và các helper có chức năng tương đương. Với từng vị trí, truy vết **nguồn của giá trị được chèn** và **chính sách đã được áp dụng trước đó**.

Đừng mặc định mọi occurrence đều là lỗ hổng: chẳng hạn HTML literal do developer quản lý hoặc HTML fragment đã được sanitize chính xác cho context cụ thể có thể là use case hợp lệ. Nhưng không được coi tên biến `safeHtml`, `trustedContent` hoặc `sanitizedBody` là bằng chứng đã có biện pháp bảo vệ; phải kiểm chứng nơi tạo giá trị.

## 6. Jinja2 và MarkupSafe: hiểu chính xác `|safe`

Trong Jinja2, autoescaping có thể được bật theo môi trường/loại template. Với `Environment(autoescape=True)`, biến thông thường được escape khi render vào HTML. Filter `safe` nói với engine rằng giá trị **được phép chèn như markup**.

```python
from jinja2 import Environment

env = Environment(autoescape=True)
source = "<section>{{ comment }}</section>"
template = env.from_string(source)

untrusted = "<strong>Ghi chú</strong>"
escaped = template.render(comment=untrusted)

assert escaped == (
    "<section>&lt;strong&gt;Ghi chú&lt;/strong&gt;</section>"
)
```

Thay đổi template thành:

```jinja2
{# KHÔNG AN TOÀN nếu comment chưa tin cậy. #}
<section>{{ comment | safe }}</section>
```

Khi đó đoạn `<strong>` có thể được hiển thị như HTML thực. Nhưng **mọi markup khác được browser cho phép phân tích cũng có thể lọt qua**, bao gồm những thành phần nguy hiểm nếu input do người dùng kiểm soát. Không thêm `|safe` chỉ vì “HTML bị hiển thị thành ký tự lạ”: đó thường là tín hiệu cơ chế escaping đang hoạt động đúng.

### MarkupSafe.Markup có phải sanitizer không?

Không. Đối tượng `markupsafe.Markup` gắn ngữ nghĩa **HTML markup được tin cậy** cho giá trị. Bọc một chuỗi chưa sanitize bằng `Markup(untrusted_html)` không làm sạch thẻ/attribute độc hại:

```python
from markupsafe import Markup
from jinja2 import Environment

env = Environment(autoescape=True)

untrusted_html = "<em>Xin chào</em>"

# KHÔNG được dùng với HTML từ user chưa được sanitize:
unsafe_marked = Markup(untrusted_html)
result = env.from_string("{{ body }}").render(body=unsafe_marked)
assert result == "<em>Xin chào</em>"
```

Ví dụ này chỉ dùng `em` để minh họa **bỏ escaping** và không yêu cầu thực thi script. Trong code thật, những chuỗi Markup được truyền từ nhiều tầng nên có **provenance rõ ràng**: HTML literal do ứng dụng sở hữu, hoặc HTML đã đi qua sanitizer được kiểm soát.

### Không lẫn HTML escaping với output context khác

`Markup` liên quan chủ yếu đến việc xử lý HTML theo hệ sinh thái MarkupSafe. Không suy rằng một chuỗi đã được `escape` theo HTML text tự động an toàn trong CSS, JavaScript hoặc URL. Hãy để template sử dụng giá trị ở đúng context; đặc biệt tránh dùng `|safe` quanh chuỗi JavaScript/JSON/URL chưa được xử lý theo quy tắc riêng.

## 7. Django và Rails: `mark_safe`, `format_html`, `html_safe`, `raw`

### Django: `mark_safe` chỉ tuyên bố giá trị đáng tin

Django templates thường bật autoescaping cho giá trị output. Hàm `django.utils.safestring.mark_safe` có thể biến một string thành đối tượng được coi là HTML an toàn, khiến engine không tiếp tục escape nó khi đưa vào template.

```python
from django.utils.safestring import mark_safe
from django.utils.html import format_html

def unsafe_badge(untrusted_label: str):
    # KHÔNG AN TOÀN: chèn giá trị vào HTML rồi đánh dấu toàn bộ là safe.
    return mark_safe("<strong>" + untrusted_label + "</strong>")

def safe_badge(untrusted_label: str):
    # format string là literal do ứng dụng sở hữu;
    # format_html escape biến untrusted_label trước khi nối vào markup.
    return format_html("<strong>{}</strong>", untrusted_label)
```

Ở đây `format_html` thích hợp với nhu cầu **markup cố định + text chưa tin cậy**. Hàm này escape những đối số bình thường theo ngữ nghĩa HTML trước khi tạo HTML fragment. Nhưng nếu caller cố tình gắn nhãn `SafeString` cho một đối số chưa tin cậy trước đó thì cơ chế này có thể bị bypass. Vì vậy **đừng mark input là safe ở tầng khác rồi hy vọng format_html sửa lại**.

Một anti-pattern:

```python
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

def unsafe_html(untrusted_html: str):
    # KHÔNG dùng strip_tags như HTML sanitizer bảo mật.
    return mark_safe(strip_tags(untrusted_html))
```

`strip_tags` không được thiết kế để chứng minh nội dung HTML an toàn cho việc bỏ escaping. Nếu chỉ cần text, để template tự escape, hoặc dùng APIs chuyển HTML thành văn bản theo mục tiêu rõ ràng và **vẫn giữ output encoding**. Nếu cần rich HTML, chọn sanitizer đáng tin, cấu hình policy và kiểm thử riêng.

### Ruby on Rails: `html_safe` và `raw` không kiểm tra đầu vào

Trong view template của Rails, output của biến kiểu string thông thường được HTML escape theo cơ chế render hiện hành. Một developer có thể cố “sửa” việc thẻ HTML bị hiển thị thành chữ bằng cách gọi `raw` hoặc `html_safe`:

```erb
<%# Ưu tiên cho comment là văn bản bình thường: %>
<p><%= comment.body %></p>

<%# KHÔNG AN TOÀN nếu comment.body chưa qua sanitizer: %>
<div><%= raw(comment.body) %></div>
<div><%= comment.body.html_safe %></div>
```

Rails có các HTML helpers (ví dụ `sanitize`) có thể xử lý HTML theo policy; sử dụng chúng cần hiểu version/cấu hình, chính sách tag/attribute/scheme và ngữ cảnh sử dụng. **Không tự gọi `html_safe` trên dữ liệu user chỉ vì trong đó có thẻ `<br>`**. Với văn bản chứa xuống dòng, hãy dùng component/helper hiển thị dòng phù hợp thay vì cho phép arbitrary HTML.

### Điểm chung của template engines

Một giá trị được wrapper bằng loại như `SafeString` hoặc `Markup` có thể đi qua nhiều helper mà không được escape tiếp. Đây là lý do cần theo dõi **ai đã tạo nhãn trusted**, không chỉ nhìn tại dòng render cuối cùng. Một tên biến như `trusted_html` không chứng minh nó đã được sanitize; kiểm tra thực tế phải truy ngược tới policy và dữ liệu đầu vào.

## 8. React: text interpolation khác `dangerouslySetInnerHTML`

React render một chuỗi trong JSX bằng cơ chế tạo text/escape phù hợp, không diễn giải chuỗi đó như một template JSX mới:

```tsx
type Comment = { body: string };

function PlainComment({ comment }: { comment: Comment }) {
  // Dù comment.body có chứa "<img ...>", React xử lý như text.
  return <p>{comment.body}</p>;
}
```

Trái lại, `dangerouslySetInnerHTML` truyền một HTML string vào DOM theo cách bỏ qua ranh giới text:

```tsx
function UnsafeComment({ comment }: { comment: Comment }) {
  // KHÔNG AN TOÀN khi body do user kiểm soát và chưa sanitize.
  return <div dangerouslySetInnerHTML={{ __html: comment.body }} />;
}
```

Tên API cảnh báo đúng bản chất của nó: **React không tự sanitize một HTML string được đưa vào `dangerouslySetInnerHTML`**. Nếu sản phẩm có rich-text HTML, phải có pipeline sanitize chặt chẽ.

### Ví dụ React với HTML sanitizer

Ví dụ dưới giả định dự án đã cài và cấu hình phiên bản **DOMPurify** được duy trì:

```tsx
import DOMPurify from "dompurify";

type RichCommentProps = {
  untrustedHtml: string;
};

function RichComment({ untrustedHtml }: RichCommentProps) {
  const sanitized = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  return <div dangerouslySetInnerHTML={{ __html: sanitized }} />;
}
```

Điểm quan trọng không phải ghi nhớ chính xác cấu hình này cho mọi sản phẩm, mà là **dùng sanitizer chuyên dụng, allowlist theo nghiệp vụ và đưa kết quả trực tiếp vào HTML-fragment sink**. Trong thực tế còn cần kiểm soát URL scheme/protocol và liên kết đích; không mở rộng `ALLOWED_TAGS`/`ALLOWED_ATTR` theo yêu cầu ngẫu nhiên mà không đánh giá rủi ro.

**Giới hạn của ví dụ:**

- DOMPurify có các mặc định bảo vệ nhiều vector HTML XSS, nhưng an toàn phụ thuộc phiên bản, cấu hình, DOM implementation và cách dùng.
- Khi sanitize **trên server Node.js**, không phải chỉ import DOMPurify là đủ trong mọi môi trường; thường cần một DOM implementation được hỗ trợ và cập nhật. Không dùng các DOM implementations cũ có lỗi parsing đã biết.
- Không chỉnh sửa HTML đã sanitize bằng thao tác nối raw input sau đó; việc thêm attribute/nội dung không tin cậy có thể **tái tạo XSS**.
- Không truyền HTML đã sanitize như HTML fragment vào `<script>`, `style`, URL hoặc một interpreter khác và nghĩ “đã làm sạch”.
- Một policy cho comment có thể chỉ cần plain text; khi không cần HTML, **không dùng `dangerouslySetInnerHTML`** là lựa chọn ít rủi ro hơn.

## 9. Vue, Svelte và Angular: đừng nhầm raw rendering với binding thường

### Vue: interpolation an toàn hơn `v-html` đối với text

```vue
<script setup lang="ts">
defineProps<{
  comment: string;
  sanitizedRichHtml: string;
}>();
</script>

<template>
  <!-- Comment bình thường: hiển thị như text. -->
  <p>{{ comment }}</p>

  <!-- Chỉ được dùng với HTML đã được sanitizer xử lý theo policy. -->
  <div v-html="sanitizedRichHtml"></div>
</template>
```

Directive `v-html` cho phép render raw HTML; **nó không tự xác minh dữ liệu đã được sanitize**. Việc biến một chuỗi API thành `sanitizedRichHtml` chỉ bằng cách đổi tên biến không tạo lớp bảo vệ. Nếu comment chỉ là text, luôn ưu tiên interpolation.

### Svelte: `{@html ...}` cần nguồn đã được bảo vệ

```svelte
<script lang="ts">
  let comment = "<b>Nội dung do user nhập</b>";
  let sanitizedRichHtml = "<strong>Nội dung được duyệt</strong>";
</script>

<!-- Text bình thường: framework escape. -->
<p>{comment}</p>

<!-- Raw HTML: phải bảo đảm sanitizedRichHtml có provenance đáng tin. -->
<div>{@html sanitizedRichHtml}</div>
```

Ở đây `sanitizedRichHtml` chỉ mang tính minh họa; trong sản phẩm phải có bước sanitizer và chính sách tương ứng. Svelte không tự bảo vệ nội dung HTML khi bạn chủ động yêu cầu chèn bằng `{@html}`.

### Angular: đừng gọi `bypassSecurityTrustHtml` để làm mất cảnh báo

Angular có cơ chế sanitization cho một số bindings vào DOM, chẳng hạn `[innerHTML]` ở HTML context. Khi developer dùng `DomSanitizer.bypassSecurityTrustHtml`, họ chủ động nói rằng nội dung **đã đủ đáng tin** để bỏ qua cơ chế đó.

```typescript
import { DomSanitizer, SafeHtml } from "@angular/platform-browser";

class ExampleComponent {
  untrustedHtml = "<b>Do API cung cấp</b>";

  constructor(private sanitizer: DomSanitizer) {}

  unsafeBypass(): SafeHtml {
    // KHÔNG AN TOÀN nếu untrustedHtml chưa đáng tin:
    return this.sanitizer.bypassSecurityTrustHtml(this.untrustedHtml);
  }
}
```

```html
<!-- Angular sanitizes HTML context theo cơ chế framework. -->
<div [innerHTML]="untrustedHtml"></div>

<!-- KHÔNG dùng giá trị trả từ unsafeBypass() làm bằng chứng an toàn. -->
<div [innerHTML]="unsafeBypass()"></div>
```

Không nên bỏ qua các cảnh báo sanitizer bằng `bypassSecurityTrustHtml` để giữ một số tag/style không nằm trong policy. Nếu cần rich text theo một tập HTML cụ thể, hãy thiết kế sanitizer/policy được kiểm tra theo business requirements. Angular cũng phân biệt nhiều security contexts như URL, resource URL, style và HTML: **HTML được xử lý bởi framework ở một sink không tự an toàn khi đổi sang sink khác**.

### Bảng đối chiếu

| Framework | Plain text | Raw HTML cần đặc biệt thận trọng |
| --- | --- | --- |
| React | `<p>{text}</p>` | `dangerouslySetInnerHTML` |
| Vue | `{{ text }}` | `v-html` |
| Svelte | `{text}` | `{@html text}` |
| Angular | `{{ text }}` | Các cơ chế bypass trust; `[innerHTML]` có sanitizer theo HTML context |

Đối với cả bốn, ranh giới kiểm soát không nằm ở tên component hay tên biến. Nó nằm ở chỗ **framework được yêu cầu tạo text node hay phân tích HTML string**, và liệu chuỗi đó đã được xử lý đúng policy trước khi đưa vào HTML parser hay chưa.

## 10. DOM API: `textContent` và `innerHTML` có ý nghĩa khác nhau

Trong JavaScript thuần, cách gán dữ liệu vào DOM ảnh hưởng trực tiếp đến XSS:

```js
function showPlainText(container, untrustedText) {
  // Tạo text node, không parse HTML từ dữ liệu.
  container.textContent = untrustedText;
}

function unsafeShowHtml(container, untrustedHtml) {
  // KHÔNG AN TOÀN nếu giá trị chưa sanitize.
  container.innerHTML = untrustedHtml;
}
```

Nếu cần tạo markup có cấu trúc do ứng dụng kiểm soát, dùng DOM APIs tạo element và text:

```js
function showLabel(container, label) {
  const strong = document.createElement("strong");
  strong.textContent = label; // label luôn là dữ liệu.
  container.replaceChildren(strong);
}
```

Mẫu này không cần sanitizer vì **HTML structure do code quyết định**. Tuy nhiên, khi tạo attribute như `href`, `src` hoặc các giá trị khác, vẫn phải kiểm tra ý nghĩa cụ thể của attribute: tạo element qua DOM API không tự làm URL `javascript:` trở nên an toàn.

**Tránh dùng** `insertAdjacentHTML`, `outerHTML`, parser HTML hoặc string concatenation để chèn raw user content khi nghiệp vụ chỉ cần hiển thị text. Các sink chèn HTML tương tự nhau ở điểm để browser **parse dữ liệu thành markup**, dù API có tên khác `innerHTML`.

## 11. Sanitization phải đúng HTML context, không phải danh sách regex

### 11.1. HTML parser xử lý nhiều dạng đầu vào

HTML không chỉ gồm các thẻ mở/đóng đơn giản. Một sanitizer phải hiểu các yếu tố như **entities, thẻ lồng, thuộc tính không có quote, malformed markup, namespaces, SVG/MathML và cách browser sửa DOM**. Đây là lý do các cách như:

```js
// KHÔNG dùng regex này làm HTML sanitizer bảo mật.
const result = input.replace(/<script.*?>.*?<\/script>/gi, "");
```

không thể được coi là phòng vệ đủ tin cậy. XSS có thể không dùng thẻ `script` và những cách biểu diễn HTML khác nhau có thể phá các giả định về regex. Dùng thư viện sanitizer được duy trì, có mô hình parse DOM/HTML phù hợp.

### 11.2. Allowlist tag, attribute và scheme

Chính sách tối thiểu cho comment thường chỉ cần phần tử trình bày (`p`, `b`, `strong`, `em`, `ul`, `ol`, `li`, `br`). Nếu cho liên kết, cần kiểm soát `href` và chỉ chấp nhận scheme/host theo contract. Không cho event-handler attributes (thường bắt đầu bằng `on...`), iframe hoặc attribute điều khiển hành vi phức tạp khi không cần.

**Không nên cho phép tùy ý** `style`, `srcdoc`, `iframe`, `form`, `base`, SVG/MathML hoặc các nguồn tài nguyên có thể kết nối tới bên ngoài mà không đánh giá riêng. Một tập HTML an toàn cho **rich text** không có nghĩa phù hợp để render mọi loại tài liệu nhúng.

### 11.3. Không chỉnh sửa chuỗi sau khi sanitize bằng raw input

```js
const sanitized = DOMPurify.sanitize(untrustedHtml);

// KHÔNG AN TOÀN: nối thêm HTML từ nguồn chưa tin cậy sau sanitizer.
const unsafeCombined = sanitized + untrustedFooterHtml;
```

Nếu cần thêm footer, hãy đưa footer như **text node hoặc dữ liệu qua renderer an toàn**, hoặc thiết kế bước sanitize cho HTML fragment cuối cùng. Với rich-text editor, cần đánh giá cả plugins/postprocessors có thể thay đổi DOM sau sanitization; một plugin tự chèn raw HTML có thể phá ranh giới bảo vệ dù sanitizer ban đầu đúng.

### 11.4. Sanitizer và DOM runtime phải được cập nhật

Các phiên bản sanitizer hoặc DOM implementation cũ có thể chứa parsing bugs; cấu hình mở rộng tùy ý cũng có thể vô hiệu các mặc định an toàn. Cần khóa phiên bản dependency theo quy trình phát hành, theo dõi bản vá và kiểm thử lại khi đổi browser, sanitizer, editor hay định dạng đầu vào.

Không có một cấu hình allowlist bất biến phù hợp mọi ứng dụng. Policy phải xuất phát từ **mức HTML thực sự cần được hỗ trợ** và các đường hiển thị cụ thể.

## 12. Nguồn gốc tin cậy: chứng minh được vì sao một HTML fragment được phép render

Thay vì hỏi “chuỗi này tên là `safeHtml` chưa?”, hãy hỏi **“Ai đã quyết định nó an toàn, theo policy nào, ở thời điểm nào và cho sink nào?”**. Đây là vấn đề *provenance* và *trust boundary*.

Một đường đi có thể kiểm toán cho rich text:

```mermaid
flowchart TD
    A["Untrusted rich HTML từ user/DB/queue"] --> B["Parse đúng format và enforce quota"]
    B --> C["Sanitizer được duy trì + HTML policy"]
    C --> D["Sanitized HTML fragment"]
    D --> E{"Đích là HTML fragment sink?"}
    E -->|"Có"| F["Render raw fragment theo API framework"]
    E -->|"Không: JS/CSS/URL/DSL"| G["Không tái sử dụng; xử lý riêng theo context"]
    A -.-> X["Mark raw value safe trực tiếp"]
    X --> Y["Bypass output encoding; nguy cơ XSS"]
```

Một hồ sơ provenance tốt nên xác định:

- **Nguồn:** user, đối tác, CMS, database, file upload hoặc nội dung do AI tạo.
- **Loại dữ liệu:** plain text, rich HTML fragment, Markdown, URL, JSON hoặc template source.
- **Chính sách:** sanitizer/version/allowlist áp dụng; có cho links, images, styles hay không.
- **Context cuối:** HTML text, HTML fragment, attribute, URL, JavaScript, CSS, email hoặc PDF.
- **Ai được phép:** quyền tạo/chỉnh sửa/duyệt nội dung và quyền xem theo tenant.
- **Vòng đời:** nội dung được thay đổi, nối thêm hoặc render lại ở những bước nào.

**Không dùng một nhãn “safe” toàn cục cho mọi ngữ cảnh.** Một HTML fragment đã được sanitize cho phần thân bài viết không có nghĩa có thể chèn vào một attribute không quote, một JavaScript string, một CSS declaration hoặc một cấu trúc template source.

### Dùng kiểu dữ liệu để làm rõ ý định, không thay thế runtime checking

Trong TypeScript, ứng dụng có thể định nghĩa một loại có thương hiệu (*branded type*) để giảm khả năng vô tình truyền chuỗi chưa sanitize tới HTML sink:

```ts
import DOMPurify from "dompurify";

declare const sanitizedHtmlBrand: unique symbol;
type SanitizedHtmlFragment = string & {
  readonly [sanitizedHtmlBrand]: true;
};

function sanitizeCommentHtml(raw: string): SanitizedHtmlFragment {
  const html = DOMPurify.sanitize(raw, {
    ALLOWED_TAGS: ["p", "strong", "em", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });
  return html as SanitizedHtmlFragment;
}

function buildRichComment(raw: string): SanitizedHtmlFragment {
  return sanitizeCommentHtml(raw);
}
```

Đây là một **gợi ý thiết kế API**, không phải ranh giới an ninh độc lập. TypeScript types bị xóa khi chạy; một developer có thể dùng `as` để ép kiểu hoặc dữ liệu JSON có thể bypass type tại runtime. Vì vậy **chỉ hàm sanitizer đáng tin mới được tạo loại này theo convention**, đồng thời code review, lint rules và integration tests cần phát hiện việc ép kiểu bừa bãi. Đừng tin một trường API client tự khai báo `isSanitized: true`.

### Tránh “đánh dấu safe rồi chuyển qua nhiều tầng”

Một object `Markup` hoặc `SafeString` có thể mang trạng thái đặc biệt trong một số framework; khi serialize sang JSON, cache, queue hoặc chuyển framework, trạng thái đó có thể thay đổi hoặc bị hiểu khác. Bên nhận phải có **hợp đồng dữ liệu rõ ràng và kiểm tra tại sink**, không suy rằng nội dung an toàn vĩnh viễn vì một service trước đó đã đặt nhãn.

Nếu sanitizer policy đổi, nội dung cũ được lưu với policy cũ có thể cần được **sanitize lại trước khi xuất**. Nên phân biệt nội dung raw được lưu (phải kiểm soát quyền truy cập) với bản HTML fragment đã sanitize dành cho một trường hiển thị cụ thể; việc lưu bản sạch có thể giúp hiệu năng nhưng cần chiến lược cập nhật policy và tránh các nơi dùng nhầm bản raw.

## 13. URL, attribute, JavaScript và CSS: mỗi sink có quy tắc riêng

Việc HTML escaping được bật **không xác định ý nghĩa URL**. Ví dụ một chuỗi URL có thể chứa scheme không được phép dù dấu nháy của nó đã HTML-escape. Cần xử lý hai vấn đề:

1. **HTML syntax safety:** dữ liệu không làm thoát khỏi attribute/text context.
2. **Semantic safety:** URL, style, nguồn tài nguyên và hành động mà trình duyệt thực hiện có nằm trong policy không?

### Liên kết: parse URL và kiểm tra chính sách, không chỉ encode

```js
const APPROVED_HOSTS = new Set(["docs.example.org"]);

function approvedDocumentationUrl(rawUrl) {
  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("INVALID_URL");
  }

  // Chính sách ví dụ: chỉ URL https tuyệt đối và host đã duyệt.
  if (url.protocol !== "https:" ||
      !APPROVED_HOSTS.has(url.hostname) ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}

function createDocsLink(rawUrl, label) {
  const a = document.createElement("a");
  a.href = approvedDocumentationUrl(rawUrl);
  a.textContent = label; // Không parse label thành HTML.
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
```

Ví dụ này minh họa **URL allowlist rất hẹp** cho một sản phẩm có một host tài liệu được phê duyệt; không nói rằng mọi ứng dụng phải dùng đúng host. Một policy khác có thể cho internal relative URLs hoặc nhiều hosts, nhưng phải định nghĩa riêng. **Không cho scheme `javascript:`, `data:` hoặc những scheme khác chỉ vì HTML đã được escape**. Cũng cần kiểm tra redirects và mục đích truy cập khi URL được backend fetch — khi đó còn là vấn đề SSRF/network policy.

### HTML attribute: để framework tạo attribute có quote

Một framework có API tạo element/binding giúp gắn **giá trị như data**, nhưng giá trị của các attribute nhạy cảm vẫn cần policy. Tránh ghép chuỗi như:

```js
// KHÔNG AN TOÀN: giá trị chen vào cú pháp markup.
container.innerHTML = '<a href="' + untrustedUrl + '">Xem</a>';
```

Thay bằng DOM `createElement`, `textContent` và URL validation như trên. Tương tự, những attribute event-handler bắt đầu bằng `on...` là **nơi thực thi code phía browser**; không nhận tên attribute và giá trị tự do rồi đưa vào DOM chỉ vì chúng đã HTML-escape.

### JavaScript và CSS không phải HTML text

Không đưa chuỗi chưa tin cậy trực tiếp vào **mã JavaScript** bằng string concatenation hoặc `|safe` trong template:

```html
<!-- ANTI-PATTERN: nội suy text vào script source dưới dạng raw HTML. -->
<script>
  const message = "USER_CONTENT_INSERTED_HERE";
</script>
```

Trong ứng dụng thật, hãy truyền dữ liệu bằng **JSON serialization phù hợp cách nhúng**, hoặc qua data binding/DOM APIs theo hướng framework hỗ trợ, tránh tự xây script source. Khi nhúng JSON vào HTML, cần xem xét ký tự đóng thẻ script, các quy tắc escape của serializer/template helper và CSP.

CSS có cú pháp, URL và khả năng tác động tới hiển thị riêng. Nếu người dùng chỉ được chọn màu hoặc kích cỡ, nhận **enum/range hoặc CSS values đã giới hạn**, không nhận nguyên `style` hoặc stylesheet raw. Việc một chuỗi đã là sanitized HTML fragment **không làm CSS source an toàn**.

### `iframe srcdoc`, SVG và MathML

`srcdoc` là một HTML document riêng được trình duyệt phân tích; không thể coi nó như attribute text thông thường. SVG/MathML có namespaces, thuộc tính và cách tương tác với HTML DOM khác nhau; các sanitizer cần cấu hình và kiểm thử phù hợp. Với comment/rich text cơ bản, giải pháp ít rủi ro là **không cho phép những loại cấu trúc này** trừ khi tính năng thật sự yêu cầu.

## 14. Stored, reflected và DOM-based XSS: dữ liệu nào đang bị mark safe?

Một chuỗi có thể tới HTML sink theo nhiều đường:

| Dạng XSS | Đường dữ liệu thường gặp | Điểm cần bảo vệ |
| --- | --- | --- |
| **Reflected XSS** | Query/body/header → server render ngay vào response | Template escaping hoặc sanitize khi cần HTML |
| **Stored XSS** | User nhập comment → lưu DB → hiển thị cho người khác | Đọc dữ liệu vẫn là untrusted; escape/sanitize khi xuất |
| **DOM-based XSS** | URL fragment/query/local data/API → browser JS → `innerHTML`/raw sink | Dùng `textContent`/safe DOM API hoặc sanitized fragment |

**Stored XSS** đặc biệt nguy hiểm vì payload có thể được hiển thị nhiều lần và tới nhiều người dùng khác nhau, kể cả admin. Dữ liệu đã được server nhận, lưu và đọc từ database **không làm thay đổi nguồn gốc tin cậy**.

### Ví dụ second-order XSS

```text
Người dùng A gửi comment có markup
    ↓
Backend lưu vào DB bằng prepared SQL
    ↓
Một job xuất báo cáo đọc comment từ DB
    ↓
Template sử dụng |safe hoặc mark_safe trực tiếp
    ↓
Người dùng B mở HTML report
    ↓
Browser phân tích markup từ người dùng A
```

SQL parameterization bảo vệ **câu lệnh ghi**, nhưng không xử lý ngữ cảnh HTML ở **lúc hiển thị**. Tương tự, một CSV, email, file Markdown, CMS import hoặc output từ LLM có thể mang nội dung không tin cậy đến HTML rendering sink trong tương lai.

### Rich text và Markdown

Một editor WYSIWYG có thể lưu HTML raw; khi hiển thị cần sanitizer theo policy. Một trình Markdown renderer có thể hỗ trợ raw HTML, link hoặc image syntax tùy cấu hình. Vì vậy **“đã chuyển từ Markdown sang HTML” không có nghĩa HTML an toàn**. Có thể cần vô hiệu raw HTML hoặc sanitize **HTML đầu ra của Markdown renderer**, đồng thời kiểm tra URL schemes và các plugin có thể chèn markup.

Đừng dùng `|safe` quanh toàn bộ output Markdown chỉ vì Markdown là một định dạng văn bản: cần hiểu chính xác Markdown engine, extensions, link handling và HTML sanitization trước khi coi HTML cuối cùng là đáng tin.

## 15. Hệ thống nhiều tenant và tác vụ được cấp quyền: HTML “safe” không thay thế authorization

Giả sử một CMS cho editor của tenant A viết bài. Backend có thể sanitize nội dung bài trước khi hiển thị, nhưng vẫn cần bảo đảm:

- Editor chỉ được sửa bài viết thuộc tenant A.
- Viewer chỉ nhận nội dung được phép xem.
- Component không đưa user token, internal object hoặc dữ liệu của tenant B vào DOM/HTML source.
- Admin moderation UI không mở raw HTML chưa qua policy từ nguồn có thể bị thao túng.
- Nội dung “đã duyệt” thực sự có bản/version và cơ chế sửa đổi lại theo quyền rõ ràng.
- Các job export/email/PDF dùng policy hiển thị riêng, tránh dùng lại một nhãn safe giữa các output khác context.

Nếu một admin **chủ động phê duyệt một bài viết** không có nghĩa mọi dòng HTML trong đó trở thành code đáng tin: người duyệt có thể không thấy mọi attribute/URL hoặc không hiểu cách browser parse một fragment phức tạp. Phê duyệt nội dung và **sanitization kỹ thuật** là hai bước bổ sung.

### Nội dung do AI tạo cũng là untrusted

Một LLM được dùng để soạn mô tả hoặc HTML email có thể tạo chuỗi markup từ tài liệu tham chiếu mà nó đọc. Không gọi `Markup(ai_output)`, `mark_safe(ai_output)` hoặc `dangerouslySetInnerHTML` trực tiếp chỉ vì kết quả do một “assistant nội bộ” tạo ra. Nếu sản phẩm cần HTML từ AI, hãy giới hạn schema/format, sanitize theo policy và render bằng component đáng tin; những đề xuất URL/action vẫn phải được backend xác thực theo quyền nghiệp vụ.

## 16. Content Security Policy và Trusted Types là lớp hỗ trợ, không phải sanitizer

**Content Security Policy (CSP)** có thể hạn chế một số nguồn script/style và một số cơ chế thực thi JavaScript. **Trusted Types** (ở browser hỗ trợ và khi cấu hình thực thi policy phù hợp) có thể hạn chế việc gán string trực tiếp vào một số DOM injection sinks. Chúng giúp **giảm hậu quả hoặc giảm đường tạo XSS**, nhưng không chứng minh một HTML fragment là an toàn.

| Biện pháp | Có ích ở đâu? | Điều không tự làm |
| --- | --- | --- |
| HTML escaping | Giữ text không thành markup | Không cho phép rich HTML có chọn lọc |
| HTML sanitizer | Giới hạn HTML fragment theo allowlist | Không sửa JS/CSS/URL source hoặc quyền tenant |
| CSP | Giới hạn một số đường chạy script và nguồn tải | Không xóa HTML độc hại; không thay thế escaping |
| Trusted Types enforcement | Giúp buộc các DOM sinks dùng loại giá trị/policy thích hợp | Policy được viết sai vẫn có thể chấp nhận HTML nguy hiểm |
| Authorization | Ngăn xem/sửa tài nguyên trái quyền | Không làm comment trở thành HTML an toàn |
| HttpOnly/SameSite cookies | Giảm một số kiểu đánh cắp credential và CSRF | Không ngăn mọi side effect của XSS |

Trong triển khai thực tế, ưu tiên **không dùng raw HTML sink nếu không cần**, đặt sanitizer trước HTML insertion, sau đó dùng CSP và Trusted Types như defense in depth khi phù hợp browser/framework. Đừng nới CSP hoặc tạo một Trusted Types policy chỉ trả lại nguyên string để “làm hết cảnh báo” — điều này có thể phá mục tiêu kiểm soát sink.

## 17. Ma trận kiểm thử: đánh giá cả HTML output lẫn đường tới sink

Một phép thử chỉ gửi `<script>` rồi quan sát trình duyệt có chạy hay không **không đủ**. Browser parsing, CSP và các biến thể XSS có nhiều điều kiện; một chuỗi có thể không tạo script nhưng vẫn bị parse như HTML ngoài ý định hoặc tạo link/form độc hại. Hãy kiểm tra cả **cấu trúc DOM**, chính sách sanitizer, quyền truy cập và đường data-flow.

| Trường hợp kiểm thử | Dữ liệu / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Plain-text comment bình thường | `"Xin chào"` | Hiển thị đúng text |
| HTML-like text | `"<strong>Xin chào</strong>"` | Hiển thị dưới dạng ký tự nếu contract là plain text |
| HTML entity | `"&lt;b&gt;"` hoặc `"&"` | Không double-decode/reparse thành HTML do user điều khiển |
| Thẻ script | `"<script>demo</script>"` | Không được trở thành script được chạy trong DOM |
| Event handler attribute | `'<img src=x onerror="alert(1)">'` | Không còn attribute thực thi trong HTML đã sanitize |
| Liên kết URL scheme nguy hiểm | Link có scheme `javascript:` | Bị URL policy/sanitizer từ chối hoặc bỏ thuộc tính |
| HTML attribute chứa quote | `'" onclick="..."'` ở text field | Không thoát khỏi attribute/text context được sinh bởi code |
| Rich-text `strong` | `"<strong>Đậm</strong>"` | Được giữ nếu policy cho phép `strong` |
| Rich-text `iframe` | HTML fragment chứa iframe | Bị loại nếu policy không cho |
| Rich-text `svg`/MathML | Nội dung namespace đặc biệt | Bị loại hoặc xử lý theo policy đã kiểm thử |
| CSS/style inline | `style` hoặc stylesheet trong rich HTML | Bị từ chối nếu tính năng không cho tùy biến CSS |
| Dữ liệu dài/quá phức tạp | Fragment lớn, lồng sâu | Chịu giới hạn input/size/time; không làm treo dịch vụ |
| Sanitization sau khi chèn | Sanitize xong lại nối raw footer | Test phát hiện HTML chưa duyệt xuất hiện trong output |
| Markdown chứa raw HTML | Bài viết Markdown có thẻ HTML | Renderer và sanitizer cuối cùng áp dụng đúng policy |
| Link hợp lệ | URL `https:` tới host được duyệt | Link hợp lệ, label là text |
| Link sai quyền | URL/đối tượng nội bộ ngoài quyền người dùng | Không cấp quyền qua UI dù format URL hợp lệ |
| Nội dung từ DB | Stored comment đã tồn tại | Khi đọc lại vẫn áp dụng escape/sanitize |
| Nội dung từ queue/email/AI | Chuỗi có HTML nhưng không do developer tạo | Không tự được mark safe |
| User A sửa bài user B | ID hợp lệ nhưng khác tenant | Authorization deny trước khi ghi hoặc publish |
| Trang admin moderation | Hiển thị bài chưa duyệt từ user | Không chèn raw HTML vào giao diện admin |
| Template literal và `|safe` | Giá trị chưa sanitize được ép safe | Test/code review nhận diện nguồn raw đi tới safe sink |
| Angular bypass | `bypassSecurityTrustHtml` nhận HTML raw | Không được sử dụng với input chưa được duyệt |
| DOM `innerHTML` từ query string | URL parameter trực tiếp vào DOM sink | Bị thay bằng `textContent` hoặc sanitizer theo policy |
| CSP/Trusted Types | Browser bật policy | Kiểm tra behavior, nhưng không dùng nó làm bằng chứng duy nhất |

### Test phải quan sát **đúng sink**

Một string có chứa `<img ...>` trong database không tự gây XSS. Nó trở nên nguy hiểm khi **browser được yêu cầu parse nó thành HTML/DOM** ở một ngữ cảnh cho phép script hoặc hành vi ngoài dự kiến. Vì vậy cần kiểm tra cả **cách đưa dữ liệu vào HTML**:

- SSR: template engine có autoescape không? Có `safe`, `Markup` hoặc helper trả raw fragment không?
- SPA: component dùng text interpolation hay raw-HTML directive?
- DOM JavaScript: dùng `textContent`/`createElement` hay `innerHTML`?
- Email/PDF: có một renderer khác đang nhận HTML string mà chính sách khác chưa được áp dụng không?
- Luồng async: dữ liệu có được xử lý đúng khi worker đọc từ DB/queue sau nhiều giờ không?

Test một endpoint web không bảo đảm job export PDF hoặc email template không có sink raw HTML riêng. Tìm và kiểm thử **tất cả các sink có thể được user input đi tới**.

## 18. Ví dụ kiểm thử hồi quy với Python và JavaScript

### 18.1. Jinja2: test plain text không bị mark safe

```python
from jinja2 import Environment

def render_comment(comment: str) -> str:
    env = Environment(autoescape=True)
    template = env.from_string("<article>{{ comment }}</article>")
    return template.render(comment=comment)

def test_untrusted_html_remains_text() -> None:
    html = render_comment("<b>Hi</b>")
    assert "&lt;b&gt;Hi&lt;/b&gt;" in html
    assert "<b>Hi</b>" not in html

def test_event_handler_is_not_rendered_as_markup() -> None:
    marker = '<img src=x onerror="window.__xssProbe=1">'
    html = render_comment(marker)
    assert "&lt;img" in html
    assert "<img" not in html

def test_template_syntax_remains_data() -> None:
    html = render_comment("{{ 7 * 7 }}")
    assert "{{ 7 * 7 }}" in html
    assert "<article>49</article>" not in html
```

Những test này chứng minh **template source cố định + context value + autoescape** xử lý comment như văn bản. Test thứ ba liên quan đến ranh giới SSTI: chuỗi biểu thức không được parse lần hai. Chúng không thay thế test rich-text sanitizer nếu sản phẩm chủ động cho phép HTML fragment.

### 18.2. DOMPurify: test cho phép tag trình bày nhưng chặn hành vi

Ví dụ dưới giả định **DOMPurify được chạy trong môi trường DOM được hỗ trợ**, chẳng hạn một browser test đã chuẩn bị DOM. Không xem đây là bằng chứng mọi bản cài DOMPurify/server DOM đều có cấu hình an toàn.

```js
import DOMPurify from "dompurify";

function sanitizeComment(raw) {
  return DOMPurify.sanitize(raw, {
    ALLOWED_TAGS: ["p", "strong", "em", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });
}

const rich = sanitizeComment("<strong>OK</strong>");
if (!rich.includes("<strong>OK</strong>")) {
  throw new Error("POLICY_REMOVED_ALLOWED_MARKUP");
}

const untrusted =
  '<img src=x onerror="window.__xssProbe=1">' +
  "<strong>OK</strong>";
const clean = sanitizeComment(untrusted);

if (clean.includes("onerror") || clean.includes("<img")) {
  throw new Error("UNTRUSTED_HTML_NOT_SANITIZED");
}
```

Payload chỉ có một marker thử nghiệm không phá hoại; không cần cho nó thực sự thực thi để chứng minh policy phải loại bỏ cấu trúc ngoài allowlist. Ngoài test string, browser integration test nên **parse HTML thực tế** và xác nhận DOM không còn event-handler attributes, tag ngoài policy hoặc URL scheme bị cấm.

### 18.3. Test DOM: `textContent` không tạo element từ input

```js
const container = document.createElement("div");
const userContent = "<strong>Không phải markup</strong>";

container.textContent = userContent;

if (container.textContent !== userContent) {
  throw new Error("TEXT_MISMATCH");
}
if (container.querySelector("strong") !== null) {
  throw new Error("UNEXPECTED_HTML_ELEMENT");
}
```

Test này rất trực tiếp: trình duyệt giữ chuỗi như **text node**, không tạo thẻ `strong` từ đầu vào. Đây là lựa chọn tốt nhất khi người dùng **không được viết HTML**.

### 18.4. Integration test và các side effects

Trong hệ thống thật, test có thể dùng Playwright hoặc công cụ tương đương ở **test app với dữ liệu giả**:

1. Tạo một bình luận chứa HTML-like text, các event attributes và URL scheme ngoài policy.
2. Lưu qua API thật, sau đó tải lại từ database qua endpoint hiển thị.
3. Xác minh text được giữ nguyên nếu contract là plain text; hoặc DOM chỉ chứa tag/attribute nằm trong rich-text allowlist.
4. Quan sát DOM và event hooks test-only, bảo đảm **không có script/event handler ngoài ý định**.
5. Kiểm tra user khác, admin, email preview và trang export nếu cùng nội dung được dùng ở đó.
6. Kiểm tra CSP/Trusted Types nếu được bật, nhưng vẫn khẳng định sanitizer/escaping đã đúng ngay cả khi bỏ lớp giảm thiệt hại bổ sung.
7. Dọn dữ liệu thử nghiệm và tránh log nội dung chưa tin cậy hoặc credential thật.

Một test chỉ quan sát nội dung **source HTML** có thể bỏ qua hành vi khi browser parse hoặc JavaScript sửa DOM sau đó. Với DOM-based XSS, cần kiểm tra **DOM sau khi code chạy**, không chỉ HTML ban đầu từ server.

## 19. Error handling, monitoring và checklist review

### Khi HTML bị từ chối hoặc sanitizer gặp lỗi

Một sanitizer có thể báo lỗi, quá hạn mức hoặc trả kết quả đã loại phần lớn markup. Nếu ứng dụng cần rich-text HTML mà bước sanitizer **thất bại**, không nên fallback sang `raw(input)` để “người dùng vẫn thấy bài viết”. Các phương án an toàn hơn tùy contract:

- Từ chối thao tác với mã lỗi validation/render ổn định.
- Hiển thị nội dung như **plain text có escaping**.
- Trì hoãn publish và yêu cầu editor chỉnh lại nội dung.
- Ghi audit event và correlation ID để đội vận hành kiểm tra policy.

Không trả raw input chứa secret, full stack trace, DOM parser exception hoặc toàn bộ HTML content vào lỗi công khai. Logging có thể ghi **policy ID, sanitizer version, template/component key, loại lỗi, input length và correlation ID** mà không cần lưu nguyên văn PII hoặc payload.

### Checklist cho từng vị trí mark safe

1. Chuỗi đến từ đâu: user, DB, queue, file, đối tác, AI hay literal do developer sở hữu?
2. Mục đích của trường dữ liệu là **plain text** hay **rich HTML**?
3. Nếu chỉ là text, có thể dùng autoescaping, JSX interpolation, `textContent` hoặc DOM APIs thay cho HTML sink không?
4. Nếu cần rich HTML, sanitizer nào được sử dụng, phiên bản nào và **policy tag/attribute/URL** là gì?
5. Có mã nào gọi `|safe`, `mark_safe`, `Markup`, `html_safe`, `raw`, `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `bypassSecurityTrustHtml` hoặc `innerHTML` không?
6. Với từng call site, **nguồn của giá trị được mark** có bằng chứng đã sanitize theo đúng context không?
7. Có bước nối, decode, format, render lại hoặc DOM mutation **sau** sanitization không?
8. HTML sanitizer có chặn event-handler attributes, script/iframe, SVG/MathML và cấu trúc không cần thiết theo policy không?
9. Có kiểm tra URL scheme, host, target/redirect và các resource URL khi feature cho phép links/images không?
10. Giá trị có thể được tái sử dụng trong JavaScript, CSS, attribute hoặc URL context khác HTML fragment không?
11. Autoescaping có đang bật đúng mặc định ở engine/template không? Có bypass escape ở helper/partial nào không?
12. HTML literal do developer tạo có bị ghép giá trị user **trước** khi được mark safe không?
13. Nếu lưu HTML vào DB, nội dung có được xử lý đúng khi đọc lại ở từng sink SSR, SPA, email, PDF và admin UI không?
14. Có kiểm tra ownership/tenant, quyền sửa bài, quyền publish và quyền xem trước khi hiển thị không?
15. CSP và Trusted Types có được dùng như defense in depth, không thay sanitizer, và policy có tránh kiểu “return input unchanged” không?
16. Test có dùng HTML-like text, event attributes, URL scheme ngoài policy, content từ DB và DOM sau render không?
17. Khi sanitizer lỗi, hệ thống có tránh fallback sang raw HTML rendering không?
18. Log, error response và metrics có tránh ghi raw HTML, PII, token hoặc các giá trị tạo high-cardinality labels không?

### Dấu hiệu code review cần ưu tiên

| Dấu hiệu | Câu hỏi cần trả lời |
| --- | --- |
| `mark_safe(user.description)` | User có thể sửa `description` không? Sanitizer ở đâu? |
| `comment.body.html_safe` | Có phải markup do developer tạo hay stored user HTML? |
| `Markup(api_response["html"])` | API đó có trust contract và policy HTML rõ ràng không? |
| `dangerouslySetInnerHTML={{__html: result}}` | `result` có provenance từ sanitizer hay chỉ đổi tên từ response? |
| `v-html="responseText"` | Vì sao nội dung dạng text cần raw HTML rendering? |
| `innerHTML = location.hash` | Có đang chuyển URL data thành DOM markup không? |
| `bypassSecurityTrustHtml(value)` | Vì sao framework sanitizer bị bypass? Ranh giới nào bảo đảm an toàn? |
| `raw(markdownToHtml(markdown))` | Markdown renderer có cho raw HTML/link nguy hiểm không? Sanitizer cuối cùng ở đâu? |

## 20. Bài tập tình huống và cách phân tích

### Tình huống A — Bình luận bị hiển thị “mất định dạng”

Một developer thấy người dùng nhập `<b>Xin chào</b>` nhưng trang hiển thị cả dấu ngoặc. Developer thêm `|safe` vào template.

**Phân tích:** Nếu bình luận theo contract là text, việc hiển thị dấu ngoặc là đúng; không sửa. Nếu sản phẩm cần rich text, phải xây **chính sách HTML được phép và sanitizer** thay vì ép mọi comment thành trusted HTML. `|safe` không loại bỏ thẻ hoặc thuộc tính nguy hiểm.

### Tình huống B — Hệ thống đã dùng SQL prepared statement

Bình luận được lưu bằng truy vấn parameterized rồi đọc lại. Một admin dashboard gọi `mark_safe(comment.body)` để hiển thị.

**Phân tích:** SQL parameter chỉ bảo vệ lệnh ghi/query; chuỗi trong DB vẫn có thể được user tạo. Đây là **stored XSS** nếu browser được phép diễn giải markup có khả năng thực thi. Admin dashboard thường là nơi cần đặc biệt bảo vệ vì người xem có thể có quyền cao.

### Tình huống C — Đã sanitize xong nhưng nối thêm footer

Backend sanitize body theo allowlist, sau đó nối `footerHtml` lấy từ request vào cuối chuỗi rồi chèn toàn bộ bằng `dangerouslySetInnerHTML`.

**Phân tích:** `footerHtml` đã **bỏ qua sanitizer** vì được thêm sau bước làm sạch. Render footer như text hoặc sanitize composite HTML theo chính sách, tránh postprocessing raw input làm mất thuộc tính bảo vệ.

### Tình huống D — Angular báo HTML bị loại style

Component dùng `[innerHTML]` và một số thuộc tính style bị Angular sanitizer loại bỏ. Developer định gọi `bypassSecurityTrustHtml(input)` để giữ style.

**Phân tích:** Đây là việc **tắt cơ chế bảo vệ**, không phải sửa lỗi dữ liệu. Xem lại yêu cầu trình bày: dùng component/CSS classes từ allowlist hoặc một rich-text sanitizer có policy thích hợp, không đánh dấu raw input trusted.

### Tình huống E — Markdown do AI sinh

Một LLM tạo nội dung Markdown cho email. Backend chuyển Markdown sang HTML rồi gọi `raw(html)`.

**Phân tích:** LLM output là dữ liệu chưa tin cậy; Markdown engine có thể cho raw HTML hoặc links tùy cấu hình. Cần giới hạn cú pháp Markdown, kiểm tra URL và **sanitize HTML đầu ra trước khi dùng raw HTML sink**, hoặc hiển thị như text nếu không yêu cầu định dạng.

### Tình huống F — Dùng CSP có nonce nên bỏ sanitizer?

Ứng dụng triển khai CSP chặt, sau đó một component nhận HTML từ đối tác và đưa thẳng vào `innerHTML`.

**Phân tích:** CSP giảm một số đường thực thi nhưng không khiến raw HTML trở thành được cấp quyền. HTML injection có thể gây thay đổi giao diện, giả mạo form hoặc tạo đường hoạt động khác không chỉ phụ thuộc JavaScript. Giữ sanitizer và contextual encoding, dùng CSP làm lớp bổ sung.

## 21. Tổng kết

**“Safe HTML” là một lời khẳng định phải có bằng chứng, không phải một phép biến đổi làm sạch dữ liệu.** Khi developer dùng `|safe`, `mark_safe`, `html_safe`, `dangerouslySetInnerHTML` hoặc một HTML sink tương tự trên chuỗi chưa tin cậy, họ đang cho trình duyệt diễn giải dữ liệu thành markup, có thể mở đường cho XSS.

Chiến lược phòng vệ thực tế:

1. **Plain text:** luôn render như text bằng autoescaping, JSX/Vue/Svelte interpolation, `textContent` hoặc DOM API tương đương; **không mark safe**.
2. **Rich HTML cần thiết:** dùng sanitizer đáng tin theo **allowlist tag, attribute, URL và context**, sau đó đưa HTML fragment đã xử lý vào đúng sink, không nối thêm raw input.
3. **Không nhầm ngữ cảnh:** HTML fragment không mặc nhiên an toàn cho JavaScript, CSS, URL, HTML attribute hoặc template source.
4. **Giữ provenance:** biết ai tạo nội dung, ai sanitize, policy nào, quyền tenant nào và nội dung còn bị biến đổi sau bước sanitize không.
5. **Defense in depth:** least privilege, authorization, CSP/Trusted Types phù hợp và kiểm thử cả SSR, SPA, stored content, email/PDF/Markdown.
6. **Regression tests:** kiểm tra dữ liệu không thành DOM markup ngoài policy, script/event-handler không lọt qua và request bị từ chối không tạo side effect.

**Ghi nhớ:** *Đừng mark untrusted HTML safe chỉ để vượt qua cơ chế escaping.* Hãy giữ dữ liệu là text khi có thể; nếu buộc phải render rich HTML, chỉ trao trạng thái trusted cho **fragment đã được xử lý và kiểm thử đúng ngữ cảnh**. Đây là ranh giới cốt lõi để giảm XSS và HTML injection.
