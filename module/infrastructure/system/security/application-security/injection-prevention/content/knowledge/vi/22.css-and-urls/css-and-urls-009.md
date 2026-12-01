# CSS sanitizer: kiểm soát stylesheet và style không tin cậy bằng parser, allowlist và policy

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **CSS sanitizer** với **CSS escaping**, **HTML sanitization**, **CSS validation** và **Content Security Policy (CSP)**.
2. Xác định đúng những đầu vào CSS mà ứng dụng cần hỗ trợ: một **giá trị có kiểu**, một **declaration list** trong `style` attribute hay cả **stylesheet** với selector và at-rule.
3. Giải thích vì sao dùng **regex xóa từ khóa, HTML escaping hoặc `CSS.escape()`** không thể thay một sanitizer CSS theo ngữ pháp.
4. Xây dựng chính sách **allowlist property, value grammar, selector, at-rule và URL**, từ chối những cấu trúc không được thiết kế.
5. Sử dụng **CSS parser/AST** để kiểm tra thành phần cú pháp, sau đó **tái tạo CSS chuẩn hóa từ giá trị được phê duyệt**, không ghép lại raw input.
6. Thực hành một sanitizer rất hạn chế cho **inline declaration list** bằng Python `tinycss2`, hiểu giới hạn và cách mở rộng an toàn.
7. Áp dụng một thiết kế thay thế an toàn hơn bằng **theme token, dữ liệu có kiểu và CSSOM** khi không thực sự cần người dùng tự viết CSS.
8. Phân tích rủi ro **CSS URL, @import, custom properties, selector vượt scope, UI manipulation, exfiltration có điều kiện, PDF/email rendering và nhiều tenant**.
9. Lập checklist và test matrix cho cả cấu trúc CSS, HTML parser, quyền dữ liệu, tải tài nguyên, khả năng tương thích và giới hạn CPU/RAM.

## 1. CSS sanitizer giải quyết vấn đề gì?

**CSS sanitizer** là một cơ chế nhận CSS từ nguồn chưa đủ tin cậy và cố gắng tạo ra **một tập CSS bị giới hạn theo chính sách ứng dụng**. Mục tiêu không chỉ là CSS có cú pháp hợp lệ, mà là CSS **không có các cấu trúc, thuộc tính, nguồn tài nguyên hoặc tác dụng ngoài phạm vi được cho phép**.

Ví dụ người dùng được phép đổi **màu chữ** và **cỡ chữ** trong phần mô tả. Ứng dụng **không** có lý do cho phép họ:

- Ẩn thông báo bảo mật hoặc nút xác nhận bằng thay đổi layout.
- Tạo rule cho `body` hoặc các thành phần giao diện ngoài mô tả.
- Tải stylesheet/font/ảnh từ những máy chủ tùy ý.
- Điều chỉnh `position`, `z-index` hoặc `pointer-events` để làm lệch thao tác.
- Dùng selector quan sát trạng thái, thuộc tính hoặc nội dung DOM ngoài vùng được phép.
- Tạo lượng lớn rule và vòng animation gây tốn tài nguyên.

Nếu một sản phẩm chỉ cần màu `#RRGGBB`, hướng tốt nhất là **không nhận CSS source**, mà nhận một trường `accentColor` có kiểu. Chỉ khi nghiệp vụ thật sự đòi **mã CSS do người dùng viết** mới cần một sanitizer/policy có khả năng hiểu một phần ngữ pháp CSS.

### CSS sanitizer không phải “làm cho mọi CSS đều an toàn”

CSS là ngôn ngữ trình bày có nhiều tính năng; browser có cơ chế parse, khôi phục lỗi và tải tài nguyên. Một sanitizer phù hợp cho **màu chữ trong chữ ký email** không nhất thiết phù hợp cho **stylesheet của một CMS**. Một stylesheet phù hợp cho trang web có thể không phù hợp cho **PDF renderer** có quyền đọc file hoặc truy cập mạng nội bộ.

Vì vậy, “an toàn” phải luôn gắn với:

- **Ngữ cảnh sử dụng:** inline style, stylesheet, rich HTML hay CSS-in-JS.
- **Policy cho phép:** property, value, selector, URL và các tính năng khác.
- **Đích render:** browser, email client, WebView, PDF/HTML converter.
- **Người được cấp quyền:** ai tạo, sửa, publish và xem nội dung.
- **Nguồn dữ liệu:** raw request, database, cấu hình tenant, import hoặc nội dung đã qua xử lý.

## 2. Phân biệt encoding, validation, sanitization và isolation

| Cơ chế | Nó xử lý gì? | Ví dụ đúng | Điều nó không tự đảm bảo |
| --- | --- | --- | --- |
| **CSS identifier escaping** | Biểu diễn một identifier literal trong selector | `CSS.escape(id)` | Không lọc stylesheet, không kiểm soát property |
| **CSS string serialization** | Biểu diễn literal string theo cú pháp CSS | String serializer phù hợp CSS Syntax | Không quyết định nội dung có được phép hay không |
| **Typed validation** | Kiểm tra giá trị đúng miền cho phép | `#RRGGBB`, size 12–20 px | Không xử lý toàn bộ stylesheet source |
| **CSS sanitizer** | Parse và lọc CSS theo policy, tái tạo output | Chỉ cho phép `color` và `font-size` | Không tự phân quyền hoặc bảo vệ browser khỏi mọi bug |
| **HTML sanitizer** | Lọc HTML tag, attribute và URL theo policy | Loại event handler, tag cấm | Không mặc nhiên có CSS parser/allowlist đầy đủ |
| **CSP** | Hạn chế một số nguồn style/script/resource | `style-src`, `img-src`, `font-src` | Không xác minh CSS có đúng ý nghĩa nghiệp vụ |
| **Isolation** | Giới hạn tác động của nội dung render | Iframe/origin riêng, network policy cho PDF worker | Không làm selector/property ngoài policy trở nên hợp lệ |

**Không có một hàm `sanitize(input)` dùng chung cho HTML, CSS, URL, JavaScript, SQL hay XPath.** Mỗi ngôn ngữ có grammar và sink riêng.

Đặc biệt, một rule CSS **hoàn toàn hợp lệ về cú pháp** như `display: none` có thể vi phạm policy vì nó ẩn thành phần quan trọng. Việc escape dấu ngoặc hoặc dấu chấm phẩy không giải quyết **ngữ nghĩa** này.

## 3. Threat model: input đi qua những parser nào?

Giả sử nền tảng cho tenant nhập HTML mô tả có style:

```text
POST /pages { html: "<p style='color: ...'>...</p>" }
```

Dữ liệu có thể qua các tầng:

```mermaid
flowchart TD
    A["HTTP / CMS / file import / database"] --> B["Parse + schema validation"]
    B --> C["Authentication + tenant authorization"]
    C --> D{"Loại dữ liệu style?"}
    D -- "Theme token/màu/size" --> E["Typed validator + CSSOM/template cố định"]
    D -- "Style attribute / CSS source" --> F["CSS parser tạo AST/tokens"]
    F --> G["Policy: property, value, selector, at-rule, URL"]
    G --> H["Serialize output chỉ từ giá trị được phép"]
    H --> I["HTML context-safe rendering"]
    E --> I
    I --> J["Browser / WebView / email / PDF"]
    J --> K["DOM, layout, network request, output"]
```

Có **ba ranh giới độc lập** thường bị gộp làm một:

1. **Input → CSS syntax:** một string có được phép tạo thêm declaration, selector hoặc at-rule không?
2. **CSS → tài nguyên/hành vi:** CSS được chấp nhận có thể thay layout, che thành phần hoặc tải URL ngoài policy không?
3. **CSS/HTML → trình render:** nội dung có thể thoát khỏi `style` attribute hoặc `<style>` element khi HTML parser xử lý không; trình render có quyền file/network nào?

Một sanitizer CSS chỉ có ý nghĩa nếu nó được đặt **đúng trước nơi dữ liệu trở thành CSS source** và tích hợp với HTML/URL policy và quyền render phù hợp.

## 4. Trước hết hãy giảm năng lực của API

Thay vì API cho sửa CSS tùy ý:

```json
{
  "css": ".card { color: red; position: fixed; }"
}
```

hãy hỏi nghiệp vụ cần những gì. Với chức năng “chọn màu thương hiệu”:

```json
{
  "theme": "ocean",
  "accentColor": "#225588",
  "fontSizePx": 16
}
```

Server/frontend chọn template và áp giá trị có kiểu.

| Yêu cầu | Hợp đồng nên ưu tiên | Có cần CSS sanitizer tổng quát? |
| --- | --- | --- |
| Đổi theme | Theme ID enum → stylesheet được review | Không |
| Đổi màu chủ đạo | Màu `#RRGGBB` hoặc token đã phê duyệt | Không |
| Đổi cỡ chữ | Số giới hạn → `px`/`rem` do app quyết định | Không |
| Hiển thị rich text cơ bản | AST editor → HTML tags/classes từ allowlist | Thường không cần nhận CSS source |
| Cho phép vài inline styles | Declaration-list parser + property/value allowlist | Cần policy rất hẹp nếu nhận chuỗi |
| Cho tenant tự viết stylesheet | Stylesheet parser, AST policy, sandbox/render isolation | Có; độ phức tạp đáng kể |
| Trình chỉnh sửa CSS chuyên nghiệp | User-authored source trong môi trường riêng | Có thể cần cách ly mạnh hơn chỉ sanitizer |

**Quy tắc thiết kế:** càng ít quyền biểu đạt trong input, càng dễ xác minh việc không có **CSS injection**. Không mở một trường `customCss` chỉ để tránh thêm vài property có kiểu vào API.

## 5. Tại sao không thể sanitizer CSS bằng regex?

Một bộ lọc dựa trên chuỗi thường cố xóa:

```text
@import
url(
expression(
position:
display:
!important
```

Cách này không đáng tin cho một ngôn ngữ có:

- Whitespace và comment giữa các token.
- Backslash escape và escaped identifier.
- Chuỗi có ký tự đặc biệt nhưng không phải dấu kết thúc declaration.
- Hàm lồng nhau, dấu ngoặc và các giá trị gồm nhiều token.
- At-rule, custom property, CSS nesting và những cú pháp được mở rộng.
- Parser recovery khi CSS lỗi: trình duyệt có thể bỏ một phần nhưng vẫn nhận phần sau.
- Khác biệt giữa browser, engine phiên bản cũ và trình render HTML/PDF/email.

Ví dụ một phép tách đơn giản:

```python
# KHÔNG AN TOÀN cho raw CSS:
declarations = raw_style.split(";")
for item in declarations:
    name, value = item.split(":", 1)
```

Dấu `;` hay `:` có thể xuất hiện trong **string/function/URL**. Việc tách bằng ký tự đơn không hiểu ngữ cảnh token.

Một blacklist tên thuộc tính cũng dễ bỏ sót đường qua **custom property, shorthand, nested rule hoặc extension**. Trái lại, một **allowlist nhỏ** nêu rõ property và **grammar của value** dễ kiểm tra hơn.

**Parser/AST là điều kiện cần khi xử lý raw CSS phức tạp, không phải điều kiện đủ.** Một parser chỉ giúp hiểu cấu trúc; ứng dụng vẫn phải quyết định phần nào được phép.

## 6. Hai loại dữ liệu cần chính sách khác nhau

### 6.1. Declaration list trong HTML style attribute

Ví dụ:

```html
<p style="color: #334455; font-size: 16px">Nội dung</p>
```

Ngữ cảnh này là một **danh sách declaration**, không có selector và không cần at-rule. Policy có thể cho phép đúng:

```text
color: <màu trong tập cho phép>
background-color: <màu trong tập cho phép>
font-size: <số nguyên 12..20>px
```

Các property khác, `!important`, `url()`, `var()`, CSS function tùy ý, comment ngoài dự kiến hoặc token không hợp lệ có thể bị từ chối theo hợp đồng.

### 6.2. Stylesheet gồm rule, selector và at-rule

Ví dụ:

```css
.card {
  color: #334455;
}

@media (max-width: 600px) {
  .card { font-size: 14px; }
}
```

Policy lúc này còn phải quyết định:

- Rule nào được phép có **selector nào**?
- Selector có thể chọn node ngoài vùng preview không?
- Có cho phép `@media`, `@supports`, `@container`, `@layer` hay `@import` không?
- Nested rule và selector list xử lý ra sao?
- Có được khai báo `@font-face`, `@keyframes`, `@property` không?
- Có thể tải URL hoặc ghi đè các style toàn trang không?
- Khi serializer xuất CSS mới, có bảo đảm cấu trúc scope theo policy không?

**Không dùng một sanitizer declaration list như thể nó đã xử lý một stylesheet hoàn chỉnh.** Hai grammar có cấp và khả năng khác nhau.

## 7. Mẫu kiến trúc sanitizer dùng CSS AST

Một pipeline chuyên biệt:

```text
raw CSS bytes
  -> kiểm tra kích thước, charset và loại input
  -> CSS tokenizer/parser đáng tin, version đã quản lý
  -> AST/rule/declaration tree
  -> validate theo policy và phạm vi được phép
      - selector
      - property
      - value types/function
      - at-rule
      - URL/resource origin
      - nesting/important/custom properties
  -> tạo AST mới chỉ chứa node được duyệt
  -> serialize CSS chuẩn hóa từ AST mới
  -> output được dùng đúng HTML/CSS context
  -> test trên browser/renderer thật
```

Một số nguyên tắc quan trọng:

1. **Không chỉ xóa chuỗi bị cấm** rồi dùng lại raw source.
2. **Không tin parse thành công = an toàn**; parser thường chấp nhận rất nhiều tính năng CSS.
3. Nếu có parse error hoặc node không hỗ trợ, xác định policy **fail closed**. Với use case bảo mật cao, từ chối toàn bộ input thay vì giữ phần còn lại.
4. **Tạo output mới** từ các property/value/selector đã được phê duyệt, không serialize lại AST raw nếu còn node, comment hoặc token không được kiểm soát.
5. Nếu hỗ trợ URL, parse và kiểm tra **URL theo ngữ nghĩa**, không chỉ token CSS.
6. Khi dùng HTML sanitizer cho rich text, tích hợp lớp CSS vào quá trình xử lý `style` attribute và `<style>` theo policy tương ứng; không mặc định thư viện HTML giải quyết toàn bộ CSS grammar.
7. Kiểm thử **chính serializer và browser**: một giá trị có thể có nhiều biểu diễn tương đương; output canonical giúp giảm sai lệch.

**Quan trọng:** “Parse → whitelist property name → ghép lại raw value” vẫn không đủ khi giá trị chứa `url()`, `var()`, function hoặc các cấu trúc mà policy không định nghĩa.

## 8. Property allowlist: chọn khả năng thật sự cần

Một allowlist ví dụ dành cho rich text chỉ cần định dạng nhẹ:

| Property | Miền giá trị cho phép | Rủi ro cần cân nhắc |
| --- | --- | --- |
| `color` | Màu hex sáu chữ số hoặc một số tên màu | Contrast, theme access |
| `background-color` | Tập màu hữu hạn | Che thông tin, contrast |
| `font-size` | Số nguyên từ 12 đến 20 px | Layout, accessibility |
| `font-weight` | Enum `normal`, `bold` | Rủi ro tương đối nhỏ khi scope hẹp |
| `text-align` | Enum `left`, `center`, `right` | Chỉ trong phần nội dung được phép |

Một policy khác có thể cố ý **không cho phép**:

- `position`, `z-index`, `inset`, `top`, `left`: tạo lớp phủ hoặc làm lệch layout.
- `display`, `visibility`, `opacity`: ẩn nội dung hay trạng thái.
- `pointer-events`, `cursor`: ảnh hưởng tương tác.
- `content`: chèn nội dung trình bày hoặc tham chiếu dữ liệu.
- `background-image`, `list-style-image`, `border-image` và các nguồn tài nguyên: tải URL.
- `animation`, `transition`, `filter`, `backdrop-filter`: hiệu ứng, tài nguyên, chi phí render.
- `--custom`: có thể đưa token vào property khác qua `var()`.
- Các property ngoài danh sách, bao gồm vendor-specific extensions.

Danh sách trên **không phải định nghĩa vĩnh viễn về “property nguy hiểm”**. Chúng có tác động tùy context. Ví dụ `display: none` hữu ích trong code ứng dụng đáng tin, nhưng không có lý do được trao qua input của rich-text editor chỉ có chức năng đổi màu.

**Hãy dùng allowlist thay blacklist**, vì property mới và chức năng mới có thể được bổ sung theo thời gian.

## 9. Value grammar: whitelist property chưa đủ

Nếu sanitizer chỉ kiểm tra `property == "color"` rồi chấp nhận mọi `value`, nó có thể cho phép những giá trị hợp lệ nhưng ngoài chính sách; đối với các property khác có thể có URL, hàm hoặc biến tham chiếu.

Một kiểm tra đúng nên gắn với **mỗi property**:

```text
Policy color:
  value = "#RRGGBB" hoặc enum màu
  reject: var(), currentColor nếu không có policy, function tùy ý

Policy font-size:
  value = integer(px) trong [12,20]
  reject: calc(), clamp(), var(), tỷ lệ % nếu không hỗ trợ

Policy text-align:
  value ∈ {left, center, right}
  reject: bất kỳ token khác

Policy background-image:
  không có trong allowlist
  => mọi value đều bị từ chối
```

Cần quyết định rõ xử lý:

- `!important`: bỏ hoặc từ chối, tránh ép độ ưu tiên vượt rule an toàn.
- Shorthand: có thể mở rộng thành nhiều longhand; không chấp nhận nếu policy không hiểu đầy đủ.
- Function calls: `calc()`, `min()`, `max()`, `var()`, `env()`, `attr()` và các extension cần quy tắc riêng, không mặc định vô hại.
- Escape sequences: phải so sánh giá trị **sau khi parser chuẩn hóa token**, không dựa chỉ vào raw text.
- Multiple values: `margin`, `box-shadow`, font families và gradients có grammar phức tạp; chỉ hỗ trợ nếu thật sự cần.
- Case-insensitive names/keywords: chuẩn hóa theo quy tắc CSS.
- Units: `px`, `em`, `rem`, `%` không đồng nhất về ý nghĩa và phạm vi.
- CSS-wide keywords: `inherit`, `initial`, `unset`, `revert`, `revert-layer` có thể thay đổi style ngoài giá trị đơn mà nghiệp vụ cho phép.

Một validator trả “CSS.supports(property, value) = true” **chỉ chứng minh browser công nhận cú pháp trong môi trường đó**, không chứng minh giá trị phù hợp policy về bảo mật hoặc nghiệp vụ.

## 10. Python tinycss2: sanitizer giới hạn cho inline declaration list

Ví dụ này minh họa **một sanitizer nhỏ, từ chối theo chính sách**, chỉ dành cho **giá trị bên trong `style` attribute**; không hỗ trợ stylesheet với selector hoặc at-rule.

Giả sử ứng dụng cho phép ba property: `color`, `background-color` và `font-size`. Màu chỉ nhận `#RRGGBB` hoặc tên trong tập cố định; cỡ chữ là số nguyên 12–20 px. Các thành phần khác bị từ chối.

```python
import math
import re
import tinycss2

COLORS = {"black", "white", "navy", "teal"}
COLOR_PROPERTIES = {"color", "background-color"}

def sanitize_inline_style(raw: str) -> str:
    if not isinstance(raw, str) or len(raw) > 512:
        raise ValueError("Inline style sai kiểu hoặc quá dài")

    declarations = tinycss2.parse_declaration_list(
        raw,
        skip_comments=True,
        skip_whitespace=True,
    )

    result = []
    seen_properties = set()

    for decl in declarations:
        # ParseError, AtRule, Qualification... đều không được chấp nhận.
        if decl.type != "declaration":
            raise ValueError("Không phải CSS declaration hợp lệ")

        prop = decl.lower_name
        if prop in seen_properties:
            raise ValueError("Property bị lặp")
        seen_properties.add(prop)

        if decl.important:
            raise ValueError("Không hỗ trợ !important")

        # Chỉ chấp nhận đúng một token giá trị có ý nghĩa.
        tokens = [
            token for token in decl.value
            if token.type not in ("whitespace", "comment")
        ]
        if len(tokens) != 1:
            raise ValueError("Value không đúng grammar")

        token = tokens[0]

        if prop in COLOR_PROPERTIES:
            if token.type == "hash" and re.fullmatch(
                r"[0-9a-fA-F]{6}", token.value
            ):
                canonical_value = "#" + token.value.lower()
            elif token.type == "ident" and token.value.lower() in COLORS:
                canonical_value = token.value.lower()
            else:
                raise ValueError("Màu không thuộc miền cho phép")

        elif prop == "font-size":
            if token.type != "dimension":
                raise ValueError("font-size cần đơn vị px")
            number = token.value
            if (
                token.unit.lower() != "px"
                or not math.isfinite(number)
                or number != int(number)
                or not (12 <= number <= 20)
            ):
                raise ValueError("font-size ngoài phạm vi")
            canonical_value = str(int(number)) + "px"

        else:
            raise ValueError("CSS property không được phép")

        # Không serialize lại raw value từ client.
        result.append(prop + ": " + canonical_value)

    return "; ".join(result)
```

Ví dụ kết quả:

```python
assert sanitize_inline_style(
    "color: #1122AA; font-size: 16px"
) == "color: #1122aa; font-size: 16px"

# Các input sau dự kiến phải bị từ chối:
# "background-image: url(https://example.test/a.png)"
# "color: #112233 !important"
# "color: var(--unknown)"
# "font-size: calc(10px + 10px)"
# "color: red; position: fixed"
```

### Phân tích tính chất bảo vệ

- `tinycss2.parse_declaration_list` giúp phân biệt **declaration/token** theo CSS Syntax, không tách chuỗi bằng dấu `;`.
- `decl.lower_name` so sánh tên property đã được parser phân tích; tránh phụ thuộc hoàn toàn raw spelling.
- Một property được phép **không đồng nghĩa value được phép**: code xét **token type và nội dung**.
- Value chỉ được chấp nhận khi đúng **một token** thuộc dạng đã quy định, nên `url()`, `var()`, hàm lồng, chuỗi thêm dấu phân cách không lọt qua.
- `!important` và property lặp đều bị từ chối, tránh thay đổi ngữ nghĩa cascade không được thiết kế.
- Output được **tạo mới** từ tên property cố định và giá trị canonical, không sao chép toàn bộ raw CSS.
- Nếu một declaration lỗi, toàn bộ đầu vào bị từ chối (**fail closed**), phù hợp use case bảo mật cao.

### Những giới hạn bắt buộc ghi nhớ

1. **Đây không phải CSS sanitizer tổng quát.** Nó chỉ xử lý declaration list với đúng ba property và grammar cực nhỏ.
2. Code cần dependency `tinycss2` phù hợp phiên bản được kiểm chứng; phải kiểm thử chính token API/behavior trong deployment.
3. Những giá trị hợp lệ khác của CSS như `rgb(...)`, `rem` hoặc CSS variables đều bị từ chối có chủ đích, không phải vì chúng luôn nguy hiểm.
4. Sanitizer không xác minh **ai có quyền thay màu**, nội dung thuộc tenant nào hoặc style có gây contrast kém không.
5. Với HTML string, output `"color: #...; font-size: ..."` vẫn phải được **đưa vào HTML attribute bằng renderer/escaping phù hợp**, không ghép raw input quanh dấu nháy.
6. Parser có thể tiêu thụ tài nguyên; `len(raw)` chỉ là một giới hạn ký tự minh họa. Với dịch vụ có nguy cơ DoS cần giới hạn cả byte, request size và resource budget.
7. Khi CSS source thay đổi, không tự thêm support cho property/function mới mà chưa mở rộng policy và test.
8. Nếu sản phẩm chỉ cần màu/cỡ chữ theo schema, **không cần parse CSS text**; nhận JSON có kiểu sẽ đơn giản hơn.

## 11. Khi dùng HTML style attribute, phải bảo vệ cả HTML context

Một HTML fragment:

```html
<span style="color: #223344">Tên khách hàng</span>
```

đi qua **HTML attribute parser** trước khi thuộc tính `style` được CSS parser diễn giải. Nếu ứng dụng ghép HTML source:

```python
# KHÔNG AN TOÀN: đây là ví dụ path cần sửa.
html = '<span style="' + untrusted_style + '">' + username + "</span>"
```

thì có ít nhất hai vấn đề:

1. `untrusted_style` có thể làm hỏng **HTML attribute boundary** nếu không được xử lý theo ngữ cảnh HTML.
2. Dù vẫn nằm bên trong attribute, CSS declarations có thể tạo hành vi ngoài policy.
3. `username` cũng cần HTML text encoding nếu được chèn thành HTML source.

Quy trình phù hợp với server template:

```text
raw style input
  -> CSS parse + allowlist + canonical serializer
  -> HTML attribute encoding trong template engine
  -> browser HTML parser
  -> browser CSS parser
```

Nếu dùng frontend DOM API, có thể bỏ hẳn việc tạo HTML string:

```javascript
const label = document.createElement("span");
label.textContent = username;

// Giá trị style đã được parse/validate trước đó theo policy;
// không cho client chọn nguyên set of CSS declarations.
label.style.setProperty("color", validatedColor);
container.appendChild(label);
```

Đừng dùng `setAttribute("style", rawCss)` hoặc `element.style.cssText = rawCss` cho input không tin cậy chỉ để “bỏ qua HTML escaping”; những API đó vẫn cho **CSS declaration source** được phân tích.

## 12. JavaScript CSSOM: áp typed style không cần sanitizer tổng quát

Một API hỗ trợ giao diện cá nhân có thể nhận:

```json
{
  "accentColor": "#315F87",
  "fontSizePx": 16
}
```

Frontend:

```javascript
function requireHexColor(value) {
  if (typeof value !== "string"
      || !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new TypeError("Màu không hợp lệ");
  }
  return value.toLowerCase();
}

function requireFontSize(value) {
  if (!Number.isInteger(value) || value < 12 || value > 20) {
    throw new RangeError("Cỡ chữ ngoài phạm vi");
  }
  return value;
}

function applyAppearance(element, config) {
  const color = requireHexColor(config.accentColor);
  const fontSize = requireFontSize(config.fontSizePx);

  // Property names là hằng của ứng dụng.
  element.style.setProperty("color", color);
  element.style.setProperty("font-size", String(fontSize) + "px");
}
```

Ở đây:

- Không có CSS source do người dùng gửi.
- Tên property được code quyết định.
- Giá trị có format/miền rõ ràng.
- CSSOM xử lý từng property, giảm nguy cơ một string được parse thành nhiều declaration.
- Không dùng regex để “sanitize CSS tổng quát”; regex chỉ **validate một kiểu dữ liệu rất hẹp** là mã màu hex.
- Nếu muốn nhiều lựa chọn style, dùng **mapping allowlist** từ tên nghiệp vụ tới hàm setter cụ thể.

**Lưu ý:** `style.setProperty(propertyName, value)` không phải một cơ chế bảo mật đủ nếu `propertyName` và `value` đều lấy raw từ request. CSS parser có thể chặn một số value malformed, nhưng vẫn có hàng loạt property hợp lệ có tác động không được phép.

## 13. CSS.escape() và CSS.supports() không phải sanitizer

### CSS.escape()

`CSS.escape(value)` dành cho **một CSS identifier**, ví dụ khi tạo selector tìm phần tử theo ID:

```javascript
const node = document.querySelector("#" + CSS.escape(userId));
```

Nó **không** bảo vệ an toàn cho:

- Nguyên một CSS rule hoặc stylesheet.
- Nhiều declarations ngăn bằng `;`.
- CSS string literal được đặt giữa dấu nháy.
- URL bên trong `url()`.
- Tên property/value tự do, at-rule hoặc toàn selector structure.

Nếu chỉ cần truy cập ID, `document.getElementById(userId)` thậm chí tránh tạo selector text.

### CSS.supports()

`CSS.supports("color", candidate)` có thể cho biết browser **hiểu và hỗ trợ** một property/value. Nó **không** cho biết:

- User có quyền thay property hay không;
- Giá trị có thuộc format/màu/size mà ứng dụng cho phép không;
- Một URL, layout, animation hoặc giá trị ngoài policy có nguy cơ gây tác động hay không;
- Tất cả browser/renderer sẽ diễn giải giống nhau hay không.

Ví dụ `display: none` là CSS hợp lệ nhưng thường phải bị cấm nếu người dùng chỉ được chọn màu chữ.

**Không thay sanitizer bằng một vòng lặp “nếu CSS.supports trả true thì cho qua”**. API đó kiểm tra mức hỗ trợ cú pháp, không phải chính sách bảo mật.

## 14. Selector policy: vì sao sanitize declarations thôi chưa đủ

Với **toàn bộ stylesheet**, một selector ngoài phạm vi có thể tác động tới thành phần không liên quan:

```css
.invoice-preview .note {
  color: #225588;
}
```

Đây có thể là selector được mong muốn trong preview. Nhưng nếu client được đặt:

```css
body, .security-warning, button {
  display: none;
}
```

thì thay đổi giao diện có thể ảnh hưởng toàn trang, kể cả các nút/cảnh báo không thuộc quyền tùy chỉnh.

**Selector scoping** phải là một phần của policy khi sản phẩm chấp nhận stylesheet không tin cậy:

1. Xác định chính xác **root** được phép style, ví dụ một subtree preview.
2. Dùng selector parser/AST; không chỉ kiểm tra raw selector bắt đầu bằng `.preview`.
3. Cấm selector chọn ngoài root, selector list có nhánh ngoài root, combinator hoặc pseudo không được policy hỗ trợ.
4. Quy định rõ có cho phép `:is()`, `:where()`, `:has()`, `:not()`, `:host`, `::part`, `::slotted` hoặc attribute selectors không.
5. Nếu hỗ trợ CSS nesting, bảo đảm **mọi nested rule** được kiểm tra theo đúng phạm vi cuối cùng.
6. Không cho phép selectors tham chiếu trạng thái/thuộc tính nhạy cảm của DOM ngoài phạm vi.
7. Thay vì “prefix mọi selector bằng một class” thủ công, có thể chỉ cho phép **một tập selector token đã định nghĩa**.

Ví dụ một registry rất hẹp:

```json
{
  "target": "note",
  "textColor": "#225588"
}
```

Ứng dụng ánh xạ `target="note"` sang selector cố định `.invoice-preview .note`. Nó không nhận raw selector và vì vậy không phải giải quyết toàn bộ selector grammar.

**Scoping bằng selector không phải isolation bảo mật tuyệt đối.** Cascade, kế thừa CSS, pseudo-element, custom property và các cơ chế Shadow DOM có những ngoại lệ/đường tương tác cần được kiểm tra. Với user-authored stylesheet nhiều khả năng, một document/iframe cách ly ở origin riêng có thể phù hợp hơn.

## 15. At-rules: quyết định rõ được phép gì

CSS không chỉ có các rule với selector. **At-rules** có thể có ảnh hưởng đặc biệt:

| At-rule/nhóm | Khả năng | Chính sách thường cân nhắc |
| --- | --- | --- |
| `@import` | Nạp stylesheet khác | Thường cấm với CSS không tin cậy |
| `@font-face` | Định nghĩa font và URL resource | Cấm hoặc chỉ dùng font registry được phê duyệt |
| `@keyframes` | Animation có thể tốn tài nguyên | Cấm nếu chỉ cần style tĩnh |
| `@media` | Rule theo môi trường/kích thước viewport | Chỉ hỗ trợ khi parser/policy xử lý nested rules |
| `@supports` | Rule theo tính năng browser | Không tự biến nội dung bên trong thành an toàn |
| `@container` | Rule theo container | Cần kiểm tra selector/declaration bên trong |
| `@layer` | Thay quan hệ ưu tiên cascade | Chỉ cho phép khi có lý do rõ |
| `@property` | Đăng ký kiểu custom property | Không cho phép nếu ngoài yêu cầu |
| `@scope` | Quy định phạm vi style | Không thay việc kiểm tra root đáng tin |
| CSS nesting và extension | Sinh cấu trúc rule sâu | Đặt giới hạn và hỗ trợ parser chính xác |

Một ứng dụng dùng sanitizer cho **inline declarations** thường có thể **từ chối tất cả at-rules**. Với standalone stylesheet, đừng chấp nhận `@media` chỉ vì bản thân nó trông vô hại: mọi rule **bên trong** vẫn cần kiểm tra.

Quy tắc an toàn cho tình huống cần nhiều theme: **không cho tenant soạn at-rule**, mà chọn một trong các stylesheet đã được đội phát triển review.

## 16. URL trong CSS: parse, giới hạn và kiểm tra resource policy

Một URL CSS có thể xuất hiện ở nhiều nơi như `background-image`, `@import`, `@font-face`, `list-style-image`, `cursor` hoặc bên trong các hàm phức tạp.

```css
.card {
  background-image: url("/assets/approved-background.png");
}
```

Nếu ứng dụng cho phép URL động, một sanitizer cần nhiều hơn là “xóa chuỗi `javascript:`”:

1. **Xác định property nào được phép nhận URL.** Với rich text chỉ đổi màu, tốt nhất là **không cho URL** trong CSS.
2. **Phân tích CSS token/function** để xác định chính xác URL, kể cả quoted/unquoted và escape. Không dùng regex chỉ tìm `url(`.
3. Parse URL bằng URL parser phù hợp với **base URL thực tế** khi render; URL tương đối có thể đổi đích tùy document.
4. Chỉ cho những scheme cần thiết (ví dụ HTTPS), origin/hostname/path hoặc **asset ID do server cấp**.
5. Kiểm tra redirect, CDN mapping, authentication/tenant scope và chính sách cache khi dữ liệu nhạy cảm.
6. Từ chối protocol không cần như `file:`, `data:`, `blob:` theo yêu cầu (không mặc định chúng an toàn hoặc nguy hiểm trong mọi context).
7. Nếu rendering diễn ra **ở server** như PDF generator, hạn chế network/file của worker để tránh SSRF hoặc local file access.
8. Giới hạn số URL, kích thước resource, timeout và tổng thời gian render.
9. Kiểm tra CSP browser phù hợp với loại tài nguyên (`style-src`, `img-src`, `font-src`).
10. Chỉ serialize output CSS URL từ kết quả parse/validation đã phê duyệt, không ghép raw URL vào `url(...)`.

**URL được escape đúng CSS vẫn có thể trỏ tới origin ngoài policy.** Encoding giữ cú pháp; URL policy kiểm soát **đích và hành vi**.

### Vì sao asset ID thường tốt hơn URL?

Thay vì:

```json
{ "backgroundUrl": "https://anywhere.example.test/image.png" }
```

chỉ nhận:

```json
{ "backgroundAssetId": "asset-123" }
```

Server kiểm tra asset thuộc người dùng/tenant, loại nội dung được phép, rồi ánh xạ sang URL nội bộ/CDN đã kiểm soát. Khi đó CSS value được sinh từ cấu hình đáng tin, không cần cho user tạo một chuỗi `url(...)` bất kỳ.

## 17. CSS custom properties và var(): kiểm tra cả điểm tiêu thụ

Custom property có dạng:

```css
.card {
  --accent: #225588;
  color: var(--accent);
}
```

Dễ xuất hiện lập luận “giá trị nằm trong `--accent` nên không phải CSS source”. Trên thực tế, custom property có thể lưu một dãy CSS token và được tiêu thụ trong **property khác**. Nếu cho input tùy ý:

```javascript
card.style.setProperty("--user-value", rawCssValue);
```

thì cần biết `--user-value` được dùng vào đâu. Nếu một chỗ dùng nó cho `background-image`, chính sách khác với khi chỉ dùng cho `color`.

**Quy tắc:**

- Chỉ cho phép custom property có tên cố định đã review.
- Validate **giá trị theo kiểu của điểm tiêu thụ**, không chỉ theo tên bắt đầu bằng `--`.
- Không coi `var()` là parameter binding kiểu prepared statement.
- Cấm hoặc giới hạn `var()`/`env()` trong CSS không tin cậy nếu policy không hỗ trợ theo dõi giá trị.
- Test fallback và giá trị kế thừa từ ancestor; custom property có thể chịu ảnh hưởng của cascade.
- Không cho client điều khiển những custom property dùng cho security warning, visibility hoặc layout ngoài phạm vi.

Một cách đơn giản cho đổi theme là **typed color value → CSSOM `setProperty("--accent", validatedHexColor)`**. Nếu domain chỉ cho màu hex, không cần nhận toàn bộ CSS declaration list.

## 18. HTML sanitizer và CSS sanitizer phải phối hợp

Với rich HTML:

```html
<p style="color: #225588">Xin chào</p>
```

Một **HTML sanitizer** có thể quyết định giữ hay bỏ tag `p` và attribute `style`. Nếu cho phép `style`, còn cần chính sách xử lý **giá trị CSS bên trong**. Không thể suy luận thư viện HTML sanitizer nào cũng phân tích, whitelist và canonicalize đầy đủ mọi CSS property/value.

Lựa chọn an toàn thường là:

1. Chỉ cho tags cần thiết: `p`, `strong`, `em`, `ul`, `li`...
2. **Bỏ hoàn toàn `style` attribute và `<style>` element** nếu nghiệp vụ không cần CSS tùy chỉnh.
3. Thay tính năng “màu chữ” bằng **class token** từ editor có schema rồi render class được review.
4. Nếu bắt buộc giữ inline style, chạy **CSS declaration-list sanitizer chuyên biệt** trên mỗi attribute `style` được giữ.
5. Nếu cho phép `<style>`, cần **stylesheet sanitizer** và chính sách parser HTML raw-text riêng; tốt nhất tách nguồn template/stylesheet.
6. Kiểm tra `href`, `src`, `srcset` và các URL trong HTML **riêng** với CSS URL.
7. Không tự viết một regex “xóa `onerror` và `javascript:`” thay cho HTML sanitizer.

### Một lỗi tích hợp thường gặp

```text
HTML sanitizer giữ attribute style
    ↓
Ứng dụng nghĩ HTML đã "sạch"
    ↓
Browser CSS parser nhận value tự do
    ↓
Rule/value có tác dụng ngoài policy
```

Giải pháp là **kiểm tra cấu hình sanitizer và output thực tế**, không chỉ kiểm tra tên thư viện đã được cài.

Ngược lại, một CSS sanitizer tốt cũng **không thay được HTML sanitization**: HTML còn event handlers, script tags, URL attributes, DOM clobbering, namespace SVG/MathML và những bề mặt khác.

## 19. <style> là HTML raw-text context: không ghép source tùy ý

Một stylesheet khi được chèn vào `<style>` nằm trong một **HTML raw-text element**:

```html
<style>
  .card { color: #225588; }
</style>
```

Nếu ứng dụng dựng HTML string:

```javascript
// RỦI RO: CSS source do client kiểm soát được nhúng vào HTML raw-text.
const html = "<style>" + userProvidedCss + "</style>";
```

thì có một ranh giới quan trọng: **HTML parser có thể nhận một chuỗi kết thúc style element trong nội dung trước khi CSS parser xử lý**. Không thể chỉ dựa vào một hàm escape token CSS để khẳng định đã bảo vệ HTML raw-text context.

Thiết kế tốt hơn:

- Không cho user gửi CSS source nếu chỉ cần theme.
- Giữ stylesheet do server đóng gói/duyệt, chọn bằng enum/ID đã phân quyền.
- Nếu có user-authored CSS, **không ghép raw source vào HTML template**; cần hệ thống sanitizer/serializer phù hợp cả HTML và CSS, cân nhắc stylesheet độc lập với namespace và quyền rõ.
- Với nội dung có rủi ro cao, render trong **document được cách ly** với origin/network policy phù hợp.
- Kiểm thử chính HTML parser và DOM cuối, không chỉ AST CSS.

**Một CSS AST “hợp lệ” không tự chứng minh nội dung an toàn để nội suy trực tiếp vào mọi HTML context.**

## 20. CSP và network policy: defense in depth

**Content Security Policy** có thể giảm khả năng tải style/resource ngoài nguồn được phép:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'
```

Với browser hỗ trợ, có thể tách chính sách qua `style-src-elem` và `style-src-attr` khi cần. Chính sách thực tế phải xem cách framework áp inline style, nonce/hash, CSSOM, external stylesheet và browser compatibility.

CSP là lớp bổ sung, **không phải CSS sanitizer**:

- Nếu source CSS không tin cậy được đặt **ngay trong một stylesheet được cho phép**, CSP không quyết định các rule đó có đổi layout hoặc ẩn cảnh báo hay không.
- CSP có thể giảm request tài nguyên tới origin lạ, nhưng không thay **URL policy, asset authorization hoặc network sandbox của server-side renderer**.
- Một số cách render nội dung HTML/CSS như email client hoặc PDF generator có cơ chế khác browser thông thường.
- Nới `'unsafe-inline'` chỉ để “cho qua lỗi” có thể làm suy yếu chính sách; phải đánh giá threat model, reporting và đường render thật.
- CSP không tự quyết định user A có quyền chỉnh theme của tenant B.

Có thể triển khai CSP qua Report-Only để quan sát vi phạm, sau đó enforce khi tương thích, nhưng **việc thiếu CSP violations không chứng minh CSS đã an toàn**.

## 21. CSS injection có tác động gì nếu không chạy JavaScript?

Một quan niệm sai phổ biến là “CSS không thực thi JavaScript trong browser hiện đại nên không cần sanitizer”. Thực tế CSS vẫn có thể tạo hậu quả:

| Khả năng bị điều khiển | Tác động | Biện pháp |
| --- | --- | --- |
| Layout/visibility | Che cảnh báo, nút xác nhận, thông tin quan trọng | Property/selector allowlist |
| Overlay/UI redressing | Tạo vùng chồng lớp hoặc làm lệch tương tác | Cấm position/z-index/pointer-events ngoài nhu cầu |
| Network resource loading | Tải image/font/stylesheet bên ngoài | URL/resource policy, CSP/network isolation |
| Dò trạng thái qua selector + URL | Trong một số tình huống DOM và browser phù hợp, tạo request phụ thuộc selector match | Giới hạn selector, URL, không expose DOM nhạy cảm |
| Content presentation | Đổi nội dung hiển thị qua pseudo-element/content | Cấm `content` nếu không cần |
| Resource exhaustion | Nhiều rule, selector phức tạp, animation hoặc ảnh lớn | CSS size/AST quotas, worker limits |
| Lộ dữ liệu giữa tenant | Stylesheet/render/caches của tenant này bị dùng cho tenant khác | Object authorization và cache scoping |
| Downstream SSRF | PDF/email renderer tải URL hoặc file | Server-side network/file sandbox |

**CSS injection ≠ XSS trong mọi trường hợp.** XSS liên quan đến việc thực thi script ngoài ý định trong security context của trang; CSS injection có thể dẫn tới UI manipulation, tải tài nguyên, side channels hoặc góp phần vào chuỗi khai thác. Nếu dữ liệu CSS phá được ranh giới HTML `style`/`<style>`, nguy cơ HTML injection/XSS có thể xuất hiện qua một parser khác.

Không nên đánh giá rủi ro chỉ bằng câu hỏi “có chạy alert() không?”. Cần xem **dữ liệu nào bị lộ, thành phần nào bị ảnh hưởng và request nào được browser/renderer phát ra**.

## 22. Isolation khi doanh nghiệp thật sự cần user-authored stylesheet

Một số sản phẩm như website builder hoặc trình tạo báo cáo có nhu cầu cho người dùng soạn CSS. Khi không thể giảm thành theme token, cần cân nhắc **cô lập môi trường render**.

Các lựa chọn tùy threat model:

- **Subtree với policy selector nghiêm ngặt:** phù hợp CSS rất hạn chế, nhưng phải kiểm tra cascade, inheritance, pseudo/at-rule và parser thực.
- **Shadow DOM:** có thể giới hạn phạm vi một số stylesheet, nhưng không phải boundary bảo mật tuyệt đối; `:host`, `::part`, `::slotted` và custom properties có những tương tác cần đánh giá.
- **Sandboxed iframe:** có thể giúp tách document/DOM/interaction, nhưng cần kiểm soát `sandbox` flags, origin, postMessage, frame policy, resource loading và quyền parent/child. Không đặt tổ hợp flags làm mất ý nghĩa isolation mà không đánh giá.
- **Separate origin:** tách preview không tin cậy khỏi origin có cookies/tokens hoặc dữ liệu nhạy cảm; dùng channel giao tiếp có kiểm tra origin và message schema.
- **Server-side render worker:** xử lý HTML/CSS/PDF trong process/container/VM riêng với network deny-by-default, filesystem mount hạn chế, timeout, CPU/RAM/output quotas, không mang app credentials.
- **Approval/version:** chỉ publish CSS đã được xét duyệt theo policy; lưu nội dung/version/hash, có đường thu hồi.

Cô lập không chữa một stylesheet bất hợp lệ hoặc làm CSS trở thành “an toàn về UX”. Nó **giảm tác động** nếu chính sách CSS bị bỏ sót hoặc engine có bug.

## 23. Email và PDF renderer: policy phải theo đích sử dụng

Một HTML fragment được hiển thị trong browser có thể được chuyển sang **email** hoặc **PDF**. Đây là các môi trường với trình phân tích và quyền tài nguyên khác:

### Email

- Email client hỗ trợ CSS khác nhau; có thể bỏ hoặc diễn giải khác một số property/selector.
- Inline styles thường được dùng vì tương thích, nhưng điều đó không có nghĩa chấp nhận CSS do user viết tùy ý.
- URL image/font ngoài ý định có thể liên quan theo dõi và quyền riêng tư người nhận.
- Nếu chỉ cần mẫu thông báo, nên có **template được review + theme tokens**; không cho sender chèn stylesheet đầy đủ.

### PDF/HTML-to-PDF

- Renderer có thể chạy trên server có quyền file/network; CSS `url()` và HTML resource URLs cần **network/file policy**.
- Không cho renderer tải resource từ internal IP/service hoặc đường file tùy ý chỉ vì input đã qua một CSS parser.
- Giới hạn thời gian, dung lượng ảnh/font, số trang, số node, bộ nhớ và số job đồng thời.
- Đầu ra PDF có thể chứa link/resource/action tùy công cụ; cần kiểm tra output theo yêu cầu.
- Renderer và version cụ thể có thể hiểu CSS khác browser; test bằng chính engine triển khai.

Một CSS sanitizer chỉ cho `color`/`font-size` có thể phù hợp email cơ bản. Nếu sản phẩm cần in biểu đồ/tài liệu phức tạp, dùng stylesheet trusted hoặc PDF library chuyên dụng thường dễ bảo vệ hơn chạy CSS tùy ý trên worker có nhiều quyền.

## 24. Authorization, provenance và second-order CSS injection

Một chuỗi CSS đã lưu trong database không tự trở thành tin cậy:

```text
Bước 1:
  Client gửi customStyle.
  Backend dùng parameterized SQL để lưu.
  => Không có SQL injection tại thao tác lưu.

Bước 2:
  Background renderer lấy customStyle từ DB.
  Gắn nó vào <style> hoặc style attribute.
  => Có thể sinh CSS/HTML injection ở lần sử dụng sau.
```

Đây là **second-order injection**: chuỗi được xử lý như data khi lưu rồi trở thành cú pháp có quyền khi render.

Đồng thời, phải tách **an toàn cú pháp** khỏi **quyền thay đổi/nhìn thấy dữ liệu**:

1. Lấy principal từ authentication context đã xác minh.
2. Kiểm tra quyền `appearance.update` hoặc `templates.publish` đối với tenant/document cụ thể.
3. Không coi `X-Tenant-Id`, `role` hoặc `approved` do client gửi là bằng chứng quyền.
4. Kiểm tra owner/tenant của image/font asset và đường xuất tài liệu.
5. Version hóa theme/style, ghi nguồn thay đổi và phê duyệt khi cần.
6. Khi render, dùng cấu hình thuộc tenant/đối tượng đúng quyền; cache key theo tenant + artifact version.
7. Không cho một CSS/style token đã sanitize của tenant B được hiển thị cho tenant A nếu chứa dữ liệu hoặc URL riêng.
8. Nếu policy/sanitizer version thay đổi, xác định rõ có cần **re-sanitize** nội dung cũ trước khi publish/render không.

**Sanitization không phải authorization.** Một màu có format hợp lệ vẫn có thể bị user không đủ quyền dùng để sửa giao diện của tổ chức khác.

## 25. Resource limits và chính sách lỗi

Sanitizer và renderer đều có thể bị lạm dụng tài nguyên nếu xử lý dữ liệu quá lớn:

- CSS source cực dài, nhiều comment/token, selector list lớn.
- Nested at-rules, CSS nesting hoặc các rule lặp lại.
- Tập URL ảnh/font lớn khiến trình render gửi nhiều request.
- CSS hợp lệ nhưng tạo layout/animation tốn CPU.
- Một stylesheet nạp nhiều resource kích thước lớn.
- Nhiều request render/sanitize đồng thời.
- Lỗi parser bị retry vô hạn hoặc fallback sang code kém hạn chế.

Nên đặt các giới hạn **theo chức năng**, ví dụ:

| Tài nguyên | Kiểm soát |
| --- | --- |
| Request body | Byte/character limit trước parser |
| CSS tokens/AST nodes | Giới hạn số declaration, rule, selector và nesting depth |
| Property list | Số lượng declaration tối đa |
| URL resources | Số URL cho phép và quota tải |
| CPU/memory | Worker/container resource budget |
| Render wall time | Timeout có khả năng dừng process |
| Output size | Giới hạn CSS canonical output và HTML/PDF output |
| Concurrency | Queue và quota theo tenant |
| Error policy | Từ chối không hợp lệ, không retry bằng raw CSS |
| Logging | Không log secret hoặc toàn bộ nội dung nhạy cảm |

**Không “fail open”** bằng cách trả lại raw CSS khi sanitizer báo lỗi hoặc khi một CSS property chưa được nhận diện. Nếu ứng dụng muốn tương thích tốt hơn, hãy thay bằng một **theme mặc định được review**, không âm thầm cho CSS không kiểm tra đi qua.

Có thể chọn **drop từng declaration** thay vì reject toàn bộ trong một editor rich text, nhưng phải xác định rõ chính sách, tính nhất quán và test. Đối với hệ thống bảo mật cao hoặc CSS dùng trong email/PDF có quyền lớn, **reject toàn bộ input bất thường** thường dễ đánh giá hơn.

## 26. Ma trận kiểm thử CSS sanitizer

Kiểm thử trong môi trường được phép, dùng HTML/CSS fixture giả; không cố tải resource ngoài quyền thật. Cần kiểm tra **canonical CSS output, DOM/CSSOM, network requests và quyền tenant**.

| Ca thử | Input hoặc hoàn cảnh | Kỳ vọng |
| --- | --- | --- |
| Màu hex hợp lệ | `color: #AABBCC` | Chấp nhận, chuẩn hóa thành `#aabbcc` |
| Tên màu allowlisted | `color: navy` | Chấp nhận |
| Tên màu ngoài allowlist | `color: red` nếu policy không hỗ trợ | Từ chối |
| Cỡ chữ hợp lệ | `font-size: 16px` | Chấp nhận |
| Cỡ chữ ngoài phạm vi | `font-size: 99px` | Từ chối |
| Unit không hỗ trợ | `font-size: 1rem` | Từ chối theo policy minh họa |
| Một property nguy hiểm | `position: fixed` | Từ chối |
| Property lặp | Hai declaration `color` | Từ chối trong policy strict |
| Important | `color: navy !important` | Từ chối |
| Value phức tạp | `color: var(--x)` | Từ chối nếu chưa hỗ trợ |
| CSS function | `font-size: calc(10px + 10px)` | Từ chối |
| URL | `background-image: url(...)` | Từ chối nếu rich text không cần URL |
| CSS escape | Escaped property/function names | Parser chuẩn hóa; policy vẫn áp theo token |
| Comment/whitespace | Comment ở vị trí hợp lệ | Parser/serializer xử lý nhất quán |
| Parse error | CSS chưa đóng quote/dấu ngoặc | Từ chối |
| CSS at-rule | `@import`, `@font-face` | Từ chối trong declaration-list policy |
| Selector tự do | `body`, `*`, `.security-warning` | Không có quyền đổi toàn trang |
| Nested selector | `:is(...)`, `:has(...)` | Từ chối ngoài grammar nếu không hỗ trợ |
| Custom property | `--user-style`/`var()` | Không được dùng để vượt value policy |
| HTML attribute quote | Giá trị có ký tự dấu nháy | Không thoát `style` attribute |
| Style element boundary | Chuỗi giống thẻ kết thúc | Không đưa raw source vào HTML |
| HTML sanitizer | Rich text có `style` không hợp lệ | Loại/từ chối theo chính sách CSS |
| Server-side render | CSS có resource ngoài policy | PDF worker không tải URL/file không cho phép |
| CSS injection tác động UX | Cố ẩn warning/nút bằng property | Property/selector bị từ chối |
| DoS | CSS quá dài/rất nhiều rule | Bị giới hạn trước/ở parser |
| Tenant khác | User A sửa theme B | Từ chối trước lưu |
| Cache chéo tenant | A/B có styles khác nhau | Không lẫn kết quả |
| Version thay đổi | CSS cũ dưới sanitizer policy mới | Revalidate hoặc chặn theo quy định |
| Error handling | Parser thất bại | Không trả lại raw CSS |
| Log | Input chứa dữ liệu nhạy cảm giả | Không ghi lộ bí mật |

### Test unit theo ví dụ tinycss2

```python
import pytest

def test_valid_style():
    assert sanitize_inline_style(
        "color: #AABBCC; font-size: 16px"
    ) == "color: #aabbcc; font-size: 16px"

@pytest.mark.parametrize("raw", [
    "position: fixed",
    "color: red",
    "color: #123456 !important",
    "color: var(--accent)",
    "font-size: calc(10px + 10px)",
    "background-image: url(https://example.test/a.png)",
    "color: navy; color: white",
    "@import url(https://example.test/a.css)",
])
def test_rejects_outside_policy(raw):
    with pytest.raises(ValueError):
        sanitize_inline_style(raw)
```

Đoạn test này giả định hàm `sanitize_inline_style` đã được import trong test project và `pytest` sẵn có; đó là minh họa cho **kiểm thử chính sách**, không phải một bộ test chứng minh mọi CSS parser/browser đã an toàn.

### Property-based và integration tests

Khi cần hỗ trợ CSS phức tạp hơn, nên bổ sung:

- Generate các CSS token/escape/comment/invalid syntax và kiểm tra sanitizer không crash.
- So sánh AST output với **policy**: không có property/at-rule/selector/function bị cấm.
- Parse **output canonical** lần nữa để bảo đảm không tạo syntax ngoài dự kiến.
- Render HTML trong browser hỗ trợ và kiểm tra computed style/DOM; không chỉ so sánh text.
- Kiểm tra requests thực tế; browser/PDF worker không được fetch URL ngoài whitelist.
- Thử hai tenant có cùng tên template và khác style; bảo đảm không lẫn cache.
- Kiểm tra performance với input lớn, nesting sâu, nhiều rule và job song song.
- Kiểm tra sau khi cập nhật parser, serializer, HTML sanitizer hoặc browser engine.

**Một test chỉ chứng minh “không chạy JavaScript” không đủ** để đánh giá CSS sanitizer: tác động còn gồm layout, resources, privacy và authorization.

## 27. Ngộ nhận thường gặp

| Ngộ nhận | Thực tế | Cách làm đúng |
| --- | --- | --- |
| “CSS không phải code nên vô hại” | CSS có selector, rule, URL, effects và tác động UI | Threat model theo quyền và sink |
| “Chỉ cần HTML escape là sạch CSS” | HTML và CSS có grammar khác nhau | HTML context + CSS policy riêng |
| “CSS.escape() sanitize nguyên stylesheet” | Chỉ dùng để serialize identifier | Dùng parser + AST allowlist |
| “CSS.supports=true nghĩa là an toàn” | Nó kiểm tra syntax/support, không kiểm tra policy | Typed validation và allowlist |
| “Xóa @import và url( bằng regex là đủ” | Escape, comment, function, parser recovery phức tạp | Parser/AST và URL policy |
| “Whitelisted property thì nhận value tùy ý” | Value có thể chứa function/URL/token ngoài policy | Grammar theo từng property |
| “Custom property là data an toàn” | `var()` tiêu thụ token theo property khác | Kiểm tra nơi tiêu thụ |
| “Có CSP nên raw CSS được phép” | CSP không kiểm tra hành vi rule hợp lệ | Sanitize/allowlist và isolation |
| “DOMPurify mặc định là CSS sanitizer tổng quát” | HTML sanitization và CSS sanitization khác nhau | Kiểm tra cấu hình/style policy thực |
| “Đã parse thành AST là đã sạch” | AST còn chứa khả năng nguy hiểm | Lọc policy và tái tạo CSS |
| “Chỉ prefix selector bằng .preview là cô lập” | CSS selector/cascade có cấu trúc phức tạp | Scoped AST policy hoặc origin riêng |
| “CSS sanitizer ngăn đọc dữ liệu tenant khác” | Không kiểm tra object ownership | Authorization và cache scope |
| “PDF giống browser nên test một nơi là đủ” | Renderer có quyền/behavior khác nhau | Test đúng engine + network/file sandbox |
| “Lỗi sanitizer thì trả lại raw CSS” | Fail-open tạo đường bypass | Từ chối hoặc dùng theme trusted mặc định |

## 28. Checklist code review và triển khai

1. Dữ liệu thực sự cần đi vào CSS source, hay có thể thay bằng theme tokens/typed values?
2. Source là HTML `style` attribute, `<style>`, stylesheet, CSSOM, CSS-in-JS hoặc template sinh CSS?
3. Input đến từ client, database, webhook, file import hay nội dung đã lưu lâu ngày?
4. Có parser CSS thực sự không, hay code tự tách bằng regex/dấu `;` và `:`?
5. AST parser có được pin/test theo version và xử lý lỗi theo chính sách không?
6. Có allowlist **property names** và **value grammar theo từng property** không?
7. Có kiểm tra `!important`, shorthand, keyword, CSS function, escape, comments và duplicate declaration không?
8. Nếu có selector, scope có được kiểm tra trên AST thay vì string prefix không?
9. Có cho phép at-rule/nested rule? Từng loại được phân tích và kiểm tra chưa?
10. Có CSS URL, image/font/@import hay custom property ảnh hưởng resource khác không?
11. URL đã được parse, kiểm tra scheme/origin/resource owner, redirect và base URL chưa?
12. Nếu output vào HTML, có bảo vệ đúng **HTML attribute/raw-text context** bên ngoài CSS parser không?
13. HTML sanitizer có bỏ `style` khi không cần, hoặc có CSS policy rõ khi cho phép không?
14. Output được **tạo mới từ AST/value đã duyệt**, không đưa raw CSS qua fallback chứ?
15. CSSOM/CSS-in-JS có cho client chọn property hoặc whole style text tùy ý không?
16. CSP, browser support, PDF/email renderer và network sandbox đã được test theo môi trường thật chưa?
17. Có hạn mức input bytes, token/node count, nesting, URL, CPU/RAM/time/output không?
18. Có kiểm tra principal, tenant, action, asset quyền và cache scoping không?
19. Có xử lý second-order data từ DB/template/theme version cũ không?
20. Nếu sanitizer lỗi, có fail closed và báo mã lỗi ổn định mà không lộ input/secret không?
21. Có test lỗi CSS parser, CSS escapes, URL, selectors, DOM/UX, performance và các engine render không?
22. Mọi ngoại lệ “cho user viết CSS tự do” có owner, approval, sandbox và quy trình thu hồi không?

## 29. Bài tập tình huống: trang hồ sơ cho phép CSS tùy chỉnh

Một nền tảng SaaS cho tenant đổi giao diện trang hồ sơ. Client gửi:

```json
{
  "tenantId": "tenant-b",
  "customCss": ".profile { color: navy; }",
  "backgroundUrl": "https://cdn-external.example.test/asset.png"
}
```

Backend hiện tại:

```python
# KHÔNG AN TOÀN: minh họa nhiều trust boundary bị trộn.
tenant_id = request_json["tenantId"]
css = request_json["customCss"]
background = request_json["backgroundUrl"]

db.save_theme(tenant_id, css, background)  # SQL dùng parameters.

# Về sau trong một job render:
html = (
    "<style>" + css + "</style>"
    + '<div style="background-image: url(' + background + ')">'
    + profile_html
    + "</div>"
)
pdf_service.render(html)
```

Trong hệ thống này, web worker/PDF renderer chạy có network access tới nhiều dịch vụ nội bộ; người gọi chỉ có quyền ở tenant A nhưng có thể tự gửi `tenantId` bất kỳ.

**Câu hỏi:** Có những lỗi độc lập nào? Nếu business chỉ cần đổi màu, phông và background đã được upload, nên thiết kế lại thế nào? Nếu thật sự cần CSS tự do, bổ sung kiểm soát nào?

### Gợi ý lời giải: phân tích lỗi

1. **Authorization:** `tenantId` tự khai, chưa đối chiếu principal; người ở A có thể sửa style của B.
2. **CSS source injection:** `customCss` được lưu như data rồi đưa vào `<style>` lúc render; parameterized SQL không bảo vệ sink CSS/HTML.
3. **HTML raw-text boundary:** ghép trực tiếp `css` vào `<style>` tạo rủi ro cho HTML parser, không chỉ CSS parser.
4. **CSS URL/resource:** `backgroundUrl` từ client có thể làm PDF worker tải tài nguyên ngoài policy hoặc nội bộ, tùy engine và network.
5. **Thiếu selector/property/value policy:** user có thể thêm rule thay đổi vùng ngoài trang profile hoặc che cảnh báo.
6. **Thiếu resource limits:** CSS lớn, URL ảnh/font và quá trình render có thể tốn CPU/RAM.
7. **Thiếu isolation:** PDF renderer có network/file access rộng; tác động lớn nếu input khiến engine tải nguồn không mong đợi.
8. **Dữ liệu profile:** `profile_html` cũng phải được tạo từ template/HTML sanitizer đúng ngữ cảnh; CSS sanitizer không thay XSS protection.
9. **Không có version/approval:** cần định nghĩa quyền tạo draft, publish và rollback theme, kiểm tra cache theo tenant.
10. **Second-order injection:** input lưu trong DB vẫn không trusted khi job nền sử dụng.

### Thiết kế khi chỉ cần theme có cấu trúc

Client chỉ gửi:

```json
{
  "tenantId": "tenant-a",
  "theme": "ocean",
  "accentColor": "#225588",
  "fontSizePx": 16,
  "backgroundAssetId": "asset-143"
}
```

Luồng xử lý:

```text
HTTP request
  -> authenticate principal
  -> authorize appearance.update đối với requested tenant
  -> parse/validate theme enum, màu hex và font size range
  -> check backgroundAssetId thuộc tenant, type và trạng thái
  -> lưu cấu hình có schema, không lưu CSS source
  -> render trusted HTML template + theme CSS từ registry
  -> chỉ cấp URL asset được phê duyệt
  -> PDF renderer có network/file restrictions và resource quotas
  -> output thuộc đúng tenant, có audit/version/cache key
```

Ví dụ áp dụng một phần style ở frontend:

```javascript
function applyTheme(root, config) {
  const themes = {
    ocean: "profile-theme-ocean",
    neutral: "profile-theme-neutral",
  };
  if (!Object.hasOwn(themes, config.theme)) {
    throw new Error("Theme không được phép");
  }
  root.className = "profile " + themes[config.theme];

  if (!/^#[0-9a-fA-F]{6}$/.test(config.accentColor)) {
    throw new Error("Màu không hợp lệ");
  }
  root.style.setProperty("color", config.accentColor);
}
```

Đoạn này chưa xác thực tenant, asset hoặc nguồn `config` — các kiểm tra đó phải do backend thực hiện trước khi cấp cấu hình cho client. Mục đích là minh họa **typed value + property cố định**, không phải một CSS sanitizer tổng quát.

### Khi business thật sự cần raw CSS

Cần thêm **một chức năng riêng** với:

- Parser/AST cho stylesheet, allowlist có phạm vi và canonical serializer.
- Selector scope, at-rule, property/value, custom property và URL policy rõ.
- Giới hạn số rule/node/nesting/URL và thời gian render.
- Preview cách ly khỏi DOM có dữ liệu/credential nhạy cảm.
- PDF worker không mang app secrets và bị hạn chế network/file.
- Versioning, approval, revoke, tenant scoping và audit.
- Regression tests trên đúng CSS parser, browser, email/PDF renderer.
- Fail closed khi sanitizer hoặc validator không hiểu CSS syntax mới.

### Ca kiểm thử tối thiểu

Yêu cầu ít nhất: user A không sửa B; theme lạ bị từ chối; mã màu ngoài format; raw stylesheet không có trong API mới; background asset của tenant khác bị từ chối; PDF worker không tải URL ngoài policy; HTML content không thoát context; output không lẫn cache; CSS sanitizer strict từ chối `@import`, `url()`, `!important` và selector ngoài scope khi các tính năng ấy bị cấm.

## 30. Ghi nhớ

**CSS sanitizer không chỉ là escaping chuỗi, mà là một policy hạn chế cú pháp và khả năng của CSS.** Nếu chỉ cần một màu, cỡ chữ hay theme, hãy **không nhận raw CSS**: dùng enum, typed values, CSSOM và stylesheet do ứng dụng quản lý. Nếu buộc phải nhận declaration hoặc stylesheet, hãy **parse đúng grammar, kiểm tra AST theo allowlist property/value/selector/at-rule/URL, giới hạn tài nguyên và tạo CSS canonical mới**. Không dùng regex blacklist, `CSS.escape()`, `CSS.supports()`, HTML sanitizer mặc định hoặc CSP như phương án thay thế toàn bộ.

Bảo vệ đồng thời **HTML attribute/`<style>` context**, quyền dữ liệu/tenant, URL và network access, source từ database, các engine browser/email/PDF và isolation khi cần. Chỉ đánh dấu CSS được chấp nhận khi bạn biết rõ **nó được phép biểu đạt những gì**, **nó tác động tới DOM và tài nguyên nào**, và **ai có quyền sử dụng nội dung đó**.

