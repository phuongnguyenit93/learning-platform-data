# Điểm đánh dấu nội dung trusted phải có kiểm soát

Template engine thường tự động escape dữ liệu động trước khi đưa vào HTML. Cơ chế này giúp một chuỗi như tên người dùng hoặc bình luận được hiển thị như văn bản thay vì trở thành markup hay mã thực thi. Tuy nhiên, nhiều template engine cũng có cách đánh dấu một giá trị là “trusted”, “safe” hoặc “đã an toàn” để bỏ qua bước escape. Tính năng đó cần thiết khi ứng dụng chủ động hiển thị một fragment HTML đã được kiểm duyệt, nhưng cũng tạo ra một ranh giới bảo mật rất quan trọng.

Một điểm đánh dấu trusted không chứng minh dữ liệu thực sự an toàn. Nó chỉ yêu cầu template engine tin rằng bên tạo giá trị đã xử lý dữ liệu đúng cách. Nếu ứng dụng đánh dấu trực tiếp input người dùng, dữ liệu lấy từ database, CMS hoặc service khác, auto-escaping sẽ bị bỏ qua và XSS có thể xuất hiện.

**Điểm đánh dấu nội dung trusted phải có kiểm soát** nghĩa là chỉ một số hàm hoặc module được quyền tạo giá trị trusted, và chỉ sau khi nội dung đã qua quy trình bảo vệ phù hợp với đúng ngữ cảnh đầu ra. Với HTML do người dùng cung cấp, quy trình đó thường là HTML sanitization bằng parser và allowlist. Với văn bản thuần, hãy giữ auto-escaping. Một giá trị trusted cho HTML cũng không được tái sử dụng như trusted JavaScript, CSS, URL hoặc SQL.

## 1. Trusted marker thực sự có ý nghĩa gì?

Template engine cần phân biệt dữ liệu thông thường với fragment mà ứng dụng muốn trình duyệt diễn giải thành markup. Một số framework biểu diễn sự khác biệt này bằng kiểu dữ liệu hoặc API đặc biệt; một số khác dùng cú pháp template để tắt escape.

| Công nghệ | Cách hiển thị mặc định | Cách thường dùng để bỏ qua HTML escaping |
|---|---|---|
| Jinja/MarkupSafe | Autoescape theo cấu hình template | Giá trị `Markup` hoặc filter `safe` |
| Django Templates | Autoescape mặc định | `mark_safe()` hoặc filter `safe` |
| Handlebars | `{{value}}` được HTML-escape | `{{{value}}}` hoặc `SafeString` |
| React JSX | Text node được escape | `dangerouslySetInnerHTML` |
| Thymeleaf | `th:text` escape nội dung | `th:utext` chèn nội dung không escape |
| ASP.NET Razor | Biểu thức `@value` được encode | `Html.Raw()` |

Tên gọi khác nhau nhưng ý nghĩa bảo mật tương tự: ứng dụng yêu cầu engine không áp dụng cơ chế escape mặc định cho giá trị đó. Nếu giá trị chứa markup hoặc cú pháp độc hại, browser có thể diễn giải chúng.

### 1.1. Trusted marker là lời khẳng định của ứng dụng

Ví dụ, `Markup(rawInput)`, `mark_safe(rawInput)`, `new SafeString(rawInput)` hoặc `Html.Raw(rawInput)` không làm thay đổi nội dung đầu vào. Chúng chỉ gắn một trạng thái khiến framework bỏ qua bước bảo vệ mặc định. Vì vậy, đoạn code sau không an toàn:

```python
from markupsafe import Markup

def render_comment(user_input: str):
    # Không an toàn: dữ liệu chưa kiểm tra được đánh dấu trusted.
    return Markup(user_input)
```

Kết quả vẫn chứa nguyên dữ liệu người dùng. Nếu chuỗi có thẻ HTML, event handler hoặc URL nguy hiểm, trình duyệt có thể diễn giải chúng. Việc giá trị đến từ database hoặc một service nội bộ cũng không thay đổi kết luận nếu nguồn gốc ban đầu là input không tin cậy.

### 1.2. Trusted không có nghĩa là tin cậy trong mọi ngữ cảnh

Một fragment đã được sanitize cho HTML chỉ được xem là an toàn trong phạm vi chính sách HTML và HTML fragment sink mà sanitizer hỗ trợ. Nó không tự động an toàn khi đặt trong:

- JavaScript string, inline script hoặc event handler.
- CSS declaration, selector hoặc stylesheet.
- URL, redirect, query parameter hoặc thuộc tính điều hướng.
- SQL query hoặc shell command.
- Log, CSV hoặc giao thức có delimiter riêng.

Mỗi ngữ cảnh có parser và quy tắc riêng. Không tạo một kiểu chung tên `SafeString` rồi dùng cho mọi sink. Hãy đặt tên thể hiện rõ định dạng và mục đích, chẳng hạn `SanitizedHtmlFragment`, và giữ giá trị đó trong đúng đường đi render HTML.

## 2. Giữ auto-escaping làm mặc định

Template engine nên bật auto-escaping cho HTML template. Dữ liệu động thông thường phải đi qua cơ chế này, bao gồm tên, tiêu đề, bình luận văn bản, nội dung metadata và giá trị lấy từ database.

```html
<!-- Template minh họa: dữ liệu văn bản vẫn được auto-escape. -->
<h1>{{ page_title }}</h1>
<p>{{ user_comment }}</p>
```

Nếu `user_comment` chứa chuỗi giống thẻ `<script>`, engine phải encode các ký tự đặc biệt để browser hiển thị chúng như văn bản. Không tắt auto-escaping toàn cục để giải quyết một trường hợp rich text. Hãy chỉ định rõ fragment nào thực sự cần HTML và giới hạn quyền tạo giá trị trusted cho fragment đó.

### 2.1. Không tắt escape ở cấp template hoặc toàn ứng dụng

Các cấu hình như tắt autoescape, dùng chế độ raw HTML toàn trang hoặc bọc toàn bộ context bằng một safe type khiến mọi template phải tự bảo vệ từng giá trị. Một template mới hoặc một thay đổi nhỏ có thể vô tình đưa dữ liệu không tin cậy vào HTML sink.

Hãy giữ autoescape bật theo mặc định, dùng template context có kiểu rõ ràng và chỉ dùng cú pháp bỏ escape tại vị trí có lý do nghiệp vụ. Code review nên coi `safe`, `mark_safe`, `Markup`, `SafeString`, `Html.Raw`, `th:utext`, triple braces và `dangerouslySetInnerHTML` là các điểm nhạy cảm cần truy ngược nguồn dữ liệu.

## 3. Tạo trusted HTML qua một cổng duy nhất

Nếu sản phẩm cho phép rich text, hãy thiết kế một API hẹp để tạo HTML đã sanitize. Hàm này phải:

1. Nhận dữ liệu HTML thô như input không tin cậy.
2. Dùng HTML sanitizer được duy trì, có parser thực sự và allowlist rõ ràng.
3. Giới hạn phần tử, thuộc tính, URL scheme, kích thước và độ phức tạp.
4. Trả về một kiểu hoặc wrapper chỉ dùng cho HTML fragment.
5. Không cho code nghiệp vụ tùy ý tự tạo trusted marker từ chuỗi bất kỳ.

Ví dụ TypeScript dùng DOMPurify:

```ts
import DOMPurify from 'dompurify';

declare const sanitizedHtmlBrand: unique symbol;
export type SanitizedHtmlFragment = string & {
  readonly [sanitizedHtmlBrand]: true;
};

const richTextPolicy = {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
};

// Chỉ export hàm tạo; không export hàm ép kiểu hoặc constructor tùy ý.
export function sanitizeRichText(rawHtml: string): SanitizedHtmlFragment {
  const clean = DOMPurify.sanitize(rawHtml, richTextPolicy);
  return clean as SanitizedHtmlFragment;
}
```

Kiểu `SanitizedHtmlFragment` giúp TypeScript phân biệt fragment đã qua cổng sanitization với chuỗi thường. Đây là hàng rào hỗ trợ lập trình và review, không phải kiểm soát runtime: type assertion có thể bị ép từ bất kỳ chuỗi nào và JavaScript thuần không thực thi brand. Vì vậy, cần giữ hàm tạo trong module nhỏ, hạn chế quyền import, kiểm tra code review và không cung cấp một helper chung kiểu `trust(value)`.

Allowlist trong ví dụ là điểm khởi đầu cho nội dung văn bản có liên kết. Chính sách thật cần xác định scheme URL được phép, xử lý URL tương đối, giới hạn kích thước và cập nhật sanitizer. Nếu không cần rich HTML, đừng gọi sanitizer; dùng text node hoặc auto-escaping.

### 3.1. Dùng trusted value đúng tại HTML sink

Một component render riêng có thể nhận kiểu `SanitizedHtmlFragment` và là nơi duy nhất sử dụng API chèn HTML thô:

```tsx
type RichTextProps = {
  html: SanitizedHtmlFragment;
};

export function RichText({ html }: RichTextProps) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}

// Khi tạo component:
const fragment = sanitizeRichText(rawHtmlFromUser);
const view = <RichText html={fragment} />;
```

React escape text trong JSX thông thường. `dangerouslySetInnerHTML` bỏ qua đường đi đó, vì vậy component này cần được giữ hẹp và chỉ nhận fragment do sanitizer tạo. Không cho caller truyền một chuỗi tùy ý hoặc object `__html` tự dựng.

Nếu dùng Trusted Types trong browser, có thể yêu cầu các DOM sink nhạy cảm nhận `TrustedHTML`. Policy tạo `TrustedHTML` phải gọi sanitizer đáng tin cậy và chỉ áp dụng đúng chính sách. Trusted Types không tự làm sạch dữ liệu và không thay thế việc kiểm soát quyền tạo trusted value.

## 4. Ví dụ với các template engine phổ biến

### 4.1. Jinja và MarkupSafe

Jinja có thể dùng autoescape và MarkupSafe để biểu diễn markup đã được tin cậy. Giữ autoescape bật, hiển thị chuỗi thô bình thường và chỉ chuyển kết quả sanitizer thành `Markup`:

```python
from markupsafe import Markup

def trusted_rich_text(raw_html: str) -> Markup:
    # sanitize_html là adapter tới HTML sanitizer đã được cấu hình.
    clean_html = sanitize_html(
        raw_html,
        allowed_tags={"p", "br", "strong", "em", "ul", "ol", "li", "a"},
        allowed_attributes={"a": {"href", "title"}},
        allowed_protocols={"https", "http", "mailto"},
    )
    return Markup(clean_html)
```

Trong template:

```jinja2
<p>{{ user_comment }}</p>
<section>{{ sanitized_comment }}</section>
```

`user_comment` vẫn được autoescape. `sanitized_comment` là `Markup` chỉ vì đã đi qua hàm tạo trusted ở phía máy chủ. Không gọi `Markup()` trực tiếp trên dữ liệu thô và không dùng filter `safe` như cách sửa nhanh một lỗi hiển thị.

### 4.2. Django Templates

Trong Django, autoescape được bật mặc định trong template thông thường. `mark_safe()` và filter `safe` đánh dấu nội dung là an toàn để render mà không escape. Chỉ dùng chúng sau sanitizer hoặc cho hằng số HTML tĩnh do ứng dụng kiểm soát.

```python
from django.utils.safestring import mark_safe

def make_rich_text(raw_html):
    clean_html = sanitize_html_with_allowlist(raw_html)
    return mark_safe(clean_html)
```

Không viết `mark_safe(request.POST["content"])`. Nếu dữ liệu được nối thêm sau khi đã sanitize, phần nối thêm cũng phải được xử lý đúng; tốt hơn là tạo fragment bằng DOM/template API hoặc sanitize lại toàn bộ kết quả cuối.

### 4.3. Handlebars

Trong Handlebars, `{{value}}` escape HTML, còn `{{{value}}}` chèn nội dung không escape. `SafeString` cũng biểu thị một kết quả không cần escape. Custom helper tạo `SafeString` phải escape các tham số không tin cậy hoặc dùng sanitizer cho rich HTML trước khi tạo kết quả.

Không dùng triple braces chỉ vì nội dung đến từ CMS hoặc database. Hệ thống quản trị nội dung vẫn có thể nhận dữ liệu từ nhiều người viết, import hoặc integration; quyền biên tập không đồng nghĩa quyền đưa script vào mọi trang.

### 4.4. Razor, Thymeleaf và React

- Trong Razor, biểu thức `@value` được encode theo mặc định; `Html.Raw()` bỏ qua encoding. Chỉ truyền kết quả đã được sanitize và giới hạn ở HTML fragment sink.
- Trong Thymeleaf, `th:text` hiển thị text có escape; `th:utext` chèn unescaped text. Không bind trực tiếp nội dung người dùng vào `th:utext`.
- Trong React, JSX text được escape; `dangerouslySetInnerHTML` là sink HTML thô. Đặt sink trong component riêng và chỉ nhận fragment đã qua sanitizer.

Tên API khác nhau nhưng quy tắc review giống nhau: xác định nguồn dữ liệu, tìm nơi đánh dấu trusted, kiểm tra sanitizer/policy và xác nhận giá trị chỉ đi tới đúng sink.

## 5. Nội dung trusted có thể mất trạng thái an toàn sau khi biến đổi

Một giá trị đã sanitize không có nghĩa mọi phép biến đổi tiếp theo đều an toàn. Khi nối thêm chuỗi, decode entity, thay thế ký tự, chèn attribute hoặc ghép một fragment khác, kết quả cuối có thể chứa cú pháp mới mà sanitizer chưa kiểm tra.

Ví dụ, giả sử `cleanHtml` đã được sanitizer xử lý:

```ts
const cleanHtml = sanitizeRichText(rawHtml);

// Không an toàn: nối chuỗi không tin cậy sau bước sanitize.
const finalHtml = `${cleanHtml}${rawSuffix}`;
```

`rawSuffix` không được sanitizer kiểm tra. Nếu đưa `finalHtml` vào HTML sink, trạng thái trusted trước đó không còn bảo đảm cho toàn bộ chuỗi. Hãy xây dựng nội dung qua API có cấu trúc, escape text node riêng hoặc sanitize lại toàn bộ fragment cuối cùng.

Các thao tác cần xem xét kỹ:

- Decode HTML entity sau sanitization.
- Nối chuỗi hoặc template fragment mới vào kết quả đã sanitize.
- Thay URL hoặc attribute bằng string replacement.
- Chuyển đổi qua một parser/serializer khác có thể thay đổi cấu trúc.
- Lưu giá trị đã đánh dấu trusted rồi đọc lại ở một context khác.
- Đưa HTML trusted vào attribute, script, style hoặc URL.

Nếu nội dung cần được lưu trữ lâu dài, hãy lưu raw input tách biệt với bản đã sanitize (nếu có nhu cầu audit) và ghi nhận phiên bản policy/sanitizer. Khi policy thay đổi hoặc phát hiện lỗ hổng sanitizer, cần có quy trình tái sanitize dữ liệu cũ. Không render raw content chỉ vì nó từng được sanitize trong một phiên bản trước.

## 6. Kiểm soát quyền tạo trusted marker

Một thiết kế an toàn cần giới hạn nơi có thể tạo trusted marker và nơi có thể tiêu thụ nó.

### 6.1. Một cổng tạo trusted duy nhất

Đưa việc sanitize và tạo wrapper vào một module riêng. Các module nghiệp vụ gọi hàm này thay vì gọi trực tiếp `safe`, `mark_safe`, `Markup`, `SafeString` hoặc `Html.Raw`. Nếu framework không hỗ trợ kiểu riêng, có thể dùng wrapper nội bộ hoặc quy ước API có kiểm tra static analysis.

Hàm tạo nên nhận raw string, áp dụng một policy xác định và trả kiểu cụ thể. Không nhận một tham số `alreadySafe=true` từ client, không cho người dùng gửi object serialized có thuộc tính `trusted`, và không dùng tên trường như `isTrusted` trong JSON/XML làm bằng chứng.

### 6.2. Phân quyền theo nguồn và mục đích

Nếu chỉ một nhóm biên tập viên được nhập rich HTML, vẫn cần sanitizer. Phân quyền biên tập xác định ai được tạo nội dung; sanitizer giới hạn cấu trúc mà browser được phép diễn giải. Hai kiểm soát bảo vệ các rủi ro khác nhau.

Không đánh dấu HTML trusted dựa trên:

- Nội dung được lấy từ database hoặc cache.
- Nội dung do CMS hoặc một service nội bộ cung cấp.
- Người dùng có role quản trị hoặc nhân viên.
- Nội dung đến từ file đã upload hoặc email.
- Một cờ `trusted` trong request hoặc record.

Nguồn và quyền có thể ảnh hưởng chính sách chấp nhận nội dung, nhưng không thay thế kiểm tra cấu trúc HTML và URL.

### 6.3. Giữ loại trusted theo context

Đặt tên và API theo ngữ cảnh, ví dụ `SanitizedHtmlFragment`, `ValidatedCssColor` hoặc `AllowedNavigationUrl`. Không tạo `SafeString` dùng chung cho HTML, CSS, JavaScript và URL. Nếu một framework cung cấp một safe type chung, hãy bọc nó bằng API ứng dụng có mục đích rõ ràng và không để type đó thoát khỏi lớp render tương ứng.

## 7. Sanitization, output encoding và Trusted Types

Ba cơ chế này liên quan nhưng không thay thế nhau:

| Cơ chế | Vai trò | Giới hạn |
|---|---|---|
| Output encoding/autoescaping | Hiển thị dữ liệu như text trong context cụ thể | Không giữ lại markup có chủ đích; phải chọn đúng HTML/attribute/JS/URL context |
| HTML sanitization | Phân tích HTML và chỉ giữ cấu trúc, thuộc tính, URL được allowlist | Chỉ bảo vệ policy và loại fragment mà sanitizer hỗ trợ; không làm HTML an toàn trong JS/CSS/URL |
| Trusted Types | Ép DOM sink nhạy cảm nhận kiểu trusted do policy tạo | Không tự sanitize; policy tạo trusted value vẫn phải an toàn |

Với văn bản thuần, ưu tiên autoescaping hoặc `textContent`. Với rich HTML, dùng sanitizer rồi mới tạo trusted HTML marker. Với JavaScript, CSS, URL hoặc JSON, dùng serializer/encoder hoặc API chuyên dụng cho ngữ cảnh đó. Đừng dùng HTML sanitizer để bảo vệ một JavaScript string hoặc dùng Trusted Types như bằng chứng rằng mọi dữ liệu đã được kiểm tra.

## 8. Kiểm thử và giám sát các điểm trusted

Các điểm bỏ qua autoescape cần được xem là security-sensitive API. Kiểm thử phải xác minh cả dữ liệu đầu vào, policy sanitizer, nơi tạo marker và sink cuối.

### 8.1. Kiểm thử nội dung

Tạo test cases bao gồm:

1. Văn bản thuần chứa dấu `<`, `>`, `&`, dấu nháy và chuỗi giống thẻ: phải hiển thị như text khi đi qua autoescape.
2. Markup hợp lệ trong allowlist: đoạn văn, nhấn mạnh, danh sách và liên kết hợp lệ vẫn hoạt động.
3. Thẻ nguy hiểm: `script`, `iframe`, `object`, `embed`, `style` hoặc SVG/MathML nếu không được phép.
4. Event handler: các thuộc tính `on...` phải bị loại bỏ.
5. URL nguy hiểm: scheme thực thi, URL lỗi, ký tự điều khiển và URL tương đối ngoài policy.
6. HTML malformed, entity, comment, attribute trùng và parser edge cases.
7. Dữ liệu nối sau sanitization: test phải chứng minh raw suffix không được xem là trusted.
8. Nội dung đọc từ database, CMS, cache hoặc queue vẫn đi qua đúng cổng tạo trusted.
9. Nội dung đã sanitize theo policy cũ được tái xử lý khi policy hoặc sanitizer thay đổi.
10. Trusted HTML được đưa vào đúng HTML fragment sink; không được tái sử dụng trong JavaScript, CSS, URL hoặc log.

### 8.2. Kiểm thử quyền tạo marker

Tìm và rà soát các API có thể bỏ escape. Có thể dùng code search hoặc static analysis để phát hiện:

- `safe`, `mark_safe`, `Markup`, `SafeString`.
- `Html.Raw`, `th:utext`, `dangerouslySetInnerHTML`.
- Triple braces hoặc cú pháp unescaped của template engine.
- Hàm wrapper có tên `trust`, `raw`, `html`, `unsafe` hoặc tương tự.

Với mỗi điểm, ghi rõ nguồn dữ liệu, hàm tạo trusted, policy được dùng và sink cuối. Mọi đường đi không truy được nguồn hoặc không có sanitizer/allowlist cần được xem xét như rủi ro.

### 8.3. Quan sát vận hành

Không ghi toàn bộ HTML thô hoặc nội dung cá nhân vào log chỉ để kiểm tra sanitizer. Có thể ghi mã policy, phiên bản sanitizer, loại nguồn, mã lỗi và correlation ID. Theo dõi số lần sanitizer từ chối nội dung, lỗi parser và thay đổi allowlist. Khi cập nhật thư viện hoặc policy, chạy regression test trên nội dung đã lưu trước khi triển khai.

## 9. Các lỗi triển khai thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Đánh dấu raw input là trusted | Bỏ qua autoescaping và tạo XSS | Chỉ tạo marker sau sanitizer hoặc với hằng số do ứng dụng kiểm soát |
| Tin dữ liệu từ database/CMS | Nội dung không tin cậy được lưu trữ lâu dài vẫn có thể chứa HTML độc hại | Xác định nguồn gốc và sanitize ở ranh giới render |
| Tắt autoescape toàn cục | Mọi template phải tự bảo vệ dữ liệu | Giữ autoescape bật, chỉ mở ngoại lệ tại component cụ thể |
| Dùng một `SafeString` cho mọi context | HTML fragment bị dùng sai trong JS, CSS hoặc URL | Dùng type/API riêng cho từng context |
| Nối dữ liệu sau sanitization | Kết quả cuối có thể chứa cú pháp chưa được kiểm tra | Dựng fragment có cấu trúc hoặc sanitize lại toàn bộ kết quả |
| Cho client gửi cờ `trusted=true` | Client tự nâng dữ liệu lên trạng thái bypass escape | Trusted marker chỉ được tạo ở server từ policy nội bộ |
| Không cập nhật nội dung đã lưu | Policy cũ hoặc sanitizer lỗi tiếp tục tồn tại trong dữ liệu | Lưu phiên bản policy và có quy trình tái sanitize |
| Chỉ dựa vào CSP/Trusted Types | Lỗ hổng vẫn có thể tồn tại trong policy hoặc sink khác | Kết hợp autoescape, sanitizer, context typing và kiểm thử |

## 10. Checklist áp dụng

- [ ] Autoescaping được bật mặc định cho template HTML.
- [ ] Văn bản thuần luôn đi qua text sink hoặc autoescaping.
- [ ] Mọi API bỏ escape được xác định và rà soát.
- [ ] Trusted marker chỉ được tạo qua một cổng nội bộ có kiểm soát.
- [ ] HTML do người dùng cung cấp được sanitize bằng parser và allowlist trước khi đánh dấu trusted.
- [ ] Allowlist xác định phần tử, thuộc tính, URL scheme và giới hạn kích thước.
- [ ] Không đánh dấu trusted dựa trên database, CMS, role người dùng hoặc cờ trong payload.
- [ ] Trusted type thể hiện đúng context, chẳng hạn HTML fragment; không tái sử dụng cho JS/CSS/URL/SQL.
- [ ] Không nối hoặc biến đổi dữ liệu không tin cậy sau sanitization mà không xử lý lại.
- [ ] Nội dung lưu trữ có phiên bản policy và quy trình tái sanitize khi cần.
- [ ] Trusted Types/CSP được dùng như lớp phòng vệ bổ sung với policy tạo giá trị an toàn.
- [ ] Có test cho XSS, malformed HTML, URL nguy hiểm, bypass marker, sai sink và quyền tạo trusted.
- [ ] Log ghi nhận policy/version và mã lỗi, không ghi toàn bộ nội dung nhạy cảm.

Điểm đánh dấu trusted là một quyền bỏ qua cơ chế escape mặc định của template engine. Quyền này phải nằm trong một cổng tạo hẹp, có thể kiểm tra và chỉ áp dụng sau khi dữ liệu được xử lý theo đúng ngữ cảnh. Giữ autoescaping cho dữ liệu thông thường, sanitize rich HTML bằng allowlist, giới hạn sink và kiểm thử mọi đường đi tạo trusted marker giúp ứng dụng hỗ trợ nội dung định dạng mà vẫn kiểm soát được XSS.
