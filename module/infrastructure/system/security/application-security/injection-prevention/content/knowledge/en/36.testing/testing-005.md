# XSS output test: kiểm thử dữ liệu không tin cậy được xuất ra trình duyệt đúng ngữ cảnh

> **Chương:** Testing  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Bài học:** XSS output test — thiết kế kiểm thử để xác minh dữ liệu chưa tin cậy khi được xuất ra HTML, DOM, URL, JavaScript, CSS, JSON hoặc rich text **không bị diễn giải thành mã thực thi ngoài ý định**. Nội dung thuộc phòng chống injection: phân biệt dữ liệu với cú pháp, dùng output encoding đúng ngữ cảnh, safe DOM APIs, sanitization khi cần, và kiểm chứng thực tế trong browser.  
> **Giới hạn:** Tất cả ví dụ được dùng trong **môi trường kiểm thử do đội phát triển kiểm soát**, với marker vô hại. Bài không yêu cầu thử payload trên website của bên thứ ba.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **XSS output test** kiểm tra điều gì, khác input validation, SQL parameterization, CSP, WAF và scanning dạng black-box ở điểm nào.
2. Phân biệt **reflected XSS**, **stored XSS**, **DOM-based XSS**, **second-order XSS** và trường hợp payload chỉ hiển thị như văn bản.
3. Xác định các output contexts: HTML text, HTML attributes, URL-valued attributes, JavaScript literal/script block, CSS, JSON/HTML embedding, SVG/rich text và DOM HTML-parsing sinks.
4. Thiết kế **test oracle** đủ mạnh: dữ liệu hiển thị chính xác, không có DOM/script node hoặc event-handler ngoài ý định, không có canary execution, không phát sinh request/side effect; phân biệt test không kích hoạt và test thật sự chặn được hành vi.
5. Dùng **server unit/integration tests** và **Playwright browser tests** để xác minh escaping, sanitization, hydration, dynamic DOM updates, dữ liệu lưu trong database và các nguồn ngoài.
6. Viết fixtures vô hại chứa dấu `<`, `>`, `&`, apostrophe, quotes, URL delimiters, Unicode/emoji, HTML tags và các đoạn markup thử nghiệm có thể quan sát mà không lấy dữ liệu thật.
7. Hiểu giới hạn của string assertions, snapshots, DOM parsers giả lập, CSP reports, sanitizers và scanners, đồng thời đưa các phép kiểm thử vào CI với trách nhiệm rõ ràng.
8. Lập ma trận test, ưu tiên theo rủi ro và checklist review cho một pipeline input → storage → output.

## 1. XSS output test là gì?

**Cross-Site Scripting (XSS)** xảy ra khi ứng dụng đưa dữ liệu không tin cậy vào một **ngữ cảnh trình duyệt có khả năng diễn giải cú pháp thực thi** — ví dụ HTML source, inline event handler, JavaScript source, dangerous URL scheme hoặc DOM HTML parser — và trình duyệt diễn giải nó như mã/markup ngoài ý định.

**XSS output test** là tập hợp các phép thử kiểm chứng **đầu ra cuối cùng và hành vi browser**: khi người dùng nhập hoặc hệ thống nhận một chuỗi giống cú pháp HTML/JS, nó có được giữ **là dữ liệu** tại sink phù hợp không?

Ví dụ nội dung bình luận:

```text
Tôi đang học cú pháp <script> trong khóa bảo mật.
```

Trong một ứng dụng bình luận **plaintext**, đây là dữ liệu hợp lệ. Kết quả đúng:

- Người dùng nhìn thấy đúng chuỗi, bao gồm dấu `<` và `>` nếu chính sách cho phép.
- Browser **không** tạo một element `<script>` từ phần text đó.
- Không có JavaScript mới chạy vì bình luận.
- Không làm mất tiếng Việt hoặc dấu câu chỉ để đạt một test XSS.

### 1.1. Vì sao phải test đầu ra?

Chặn chuỗi `<script>` ở input không giải quyết hết XSS:

- Một HTML element có thể có **event-handler attribute** như `onerror`, `onclick` hoặc thuộc tính URL không an toàn; không cần `<script>`.
- Dữ liệu có thể đi qua nhiều tầng, bị decode hoặc chuyển ngữ cảnh sau validation.
- Một chuỗi an toàn ở **HTML text** có thể không an toàn ở **JavaScript string** hoặc **URL href**.
- Dữ liệu trong database, CMS, webhook hay queue có thể được xem nhầm là đã tin cậy.
- Một framework tự escape text bình thường nhưng code lại dùng escape hatch như `innerHTML` hoặc `dangerouslySetInnerHTML`.

**Kiểm thử output phải dựa trên sink thực tế**, không chỉ tìm “chuỗi nguy hiểm” trong request.

### 1.2. Bốn câu hỏi để xác định test đúng

1. **Source:** Input đến từ đâu? Người dùng, DB, API bên thứ ba, URL, file, rich text?
2. **Transformation:** Input được parse/decode/normalize/sanitize hoặc encode ở bước nào?
3. **Sink:** Cuối cùng dữ liệu được đưa vào HTML text, attribute, URL, JS, CSS hay HTML parser?
4. **Oracle:** Dấu hiệu nào chứng minh browser **không diễn giải thành cú pháp** và ứng dụng vẫn hoạt động đúng?

### 1.3. Những điều test không chứng minh

Một test XSS output PASS trên một trường dữ liệu không chứng minh:

- Mọi route/component đều được bảo vệ.
- Cùng giá trị ở sink khác cũng an toàn.
- Không có SQL/NoSQL/OS command/template/prompt injection.
- CSP đang hoạt động đúng ở mọi browser.
- Mọi rich HTML được sanitize theo chính sách.
- Không có một DOM sink khác được kích hoạt từ code path chưa test.

**Mục tiêu:** đưa ra bằng chứng **cụ thể cho các source–transformation–sink paths được kiểm tra**, với giới hạn đo lường được.

## 2. Phân loại XSS theo đường dữ liệu

| Loại | Đường dữ liệu điển hình | Đích cần kiểm chứng |
|---|---|---|
| Reflected XSS | Query/route/form input → response HTML | Output escaping/serialization ở response và browser DOM |
| Stored XSS | Input → DB/CMS/queue → trang khác | Mọi đường render dữ liệu đã lưu, kể cả admin views |
| DOM-based XSS | `location`/postMessage/API → JS DOM sink | Client-side parsing/rendering, không chỉ HTTP body |
| Second-order XSS | Input được xem là dữ liệu, sau đó worker/preview/email/admin dùng thành HTML | Chuỗi transformations và các sink xuất hiện muộn |
| Self-XSS | Người dùng tự nhập mã vào công cụ/console hoặc trường đặc biệt | Phân biệt thao tác do user chủ ý và bề mặt ứng dụng gây rủi ro |
| Mutated/sanitizer-bypass-style XSS | Nội dung được parse/sanitize/render lại và browser diễn giải khác | DOM thực sau parse, không chỉ source string |

### 2.1. Reflected: query xuất thẳng vào HTML

Ví dụ **không an toàn**:

```js
// Pseudocode: ghép raw query vào HTML source.
res.send("<h1>Kết quả: " + req.query.q + "</h1>");
```

Đầu vào chứa dấu HTML có thể được browser parse thành elements, vì ứng dụng không tạo ranh giới giữa **text data** và **HTML source**.

Thiết kế đúng:

- Template engine HTML autoescape theo **text context**; hoặc
- Truyền dữ liệu qua JSON và chèn bằng DOM `textContent`; hoặc
- Dùng encoder HTML text phù hợp ở sink, không tự nghĩ ra regex blacklist.

### 2.2. Stored: kiểm thử mọi nơi hiển thị

Một bình luận có thể được hiển thị trong:

- Trang sản phẩm.
- Dashboard quản trị.
- Notification preview.
- Email HTML template.
- Export report.
- Search suggestions/hover tooltip.
- Mobile embedded WebView.

**Stored XSS testing phải bao phủ nơi dữ liệu được đọc**, không chỉ endpoint tạo bình luận. Một backend INSERT an toàn bằng SQL parameterization không bảo đảm dữ liệu sẽ được HTML-escaped khi xuất.

### 2.3. DOM XSS: HTTP response có thể hoàn toàn bình thường

```js
const value = new URLSearchParams(location.search).get("message");

// KHÔNG NÊN: HTML parser nhận dữ liệu URL.
messageContainer.innerHTML = value ?? "";
```

Response HTML tĩnh có thể không chứa payload; code browser lấy input từ `location.search` rồi đưa vào sink. Do đó một test chỉ đọc HTTP response text có thể bỏ sót. Cần **browser-level execution** cùng DOM assertions.

### 2.4. Second-order XSS: nguồn dữ liệu không phải lúc nào là request hiện tại

Một bài đánh giá được nhập dưới dạng plaintext, lưu DB, sau đó admin console hiển thị bằng HTML concatenation. Test phải tái hiện đúng chu trình:

```text
Submit data → persist → load in separate role/view
  → transform by serializer/template → browser render
```

Lưu ý **authorization**: test quyền admin phải dùng fixture account/test tenant được cấp phép, không lấy dữ liệu sản xuất.

## 3. Test theo ngữ cảnh, không theo một “payload chung”

Một output context là **ngôn ngữ nhỏ** có những delimiter riêng.

| Output context | Dữ liệu có thể bị diễn giải thành | Mẫu bảo vệ |
|---|---|---|
| HTML text | Tags, entities, element structure | HTML text escape / `textContent` |
| Quoted HTML attribute | Quote đóng attribute, event handler/attribute mới | HTML attribute escaping + DOM properties |
| URL trong `href`/`src` | URL structure, scheme, destination | URL component serializer + URL scheme/host policy + HTML attribute safety |
| JavaScript literal/source | Quote, backslash, line terminator, `</script>` HTML parsing | Tránh inline JS; context-safe JS/JSON + HTML embedding protection |
| CSS value/rule | CSS tokens/function/resource URL | Fixed CSS properties/typed values/allowlist; không concat CSS source |
| HTML-rich content | Tags/attributes/URLs/styles | Sanitizer allowlist + browser tests |
| SVG/MathML | Foreign-content parsing/namespace/attributes | Sanitizer hỗ trợ context hoặc loại bỏ theo policy |
| DOM parser sink | `innerHTML`, `outerHTML`, `insertAdjacentHTML` | DOM text API, trusted templates hoặc sanitizer |
| Event handler | `onclick` attribute/string | `addEventListener` với function do app kiểm soát |
| JSON response | JSON syntax; đôi khi HTML embedding nếu chèn vào `<script>` | JSON serializer + HTML-safe embedding khi cần |

### 3.1. HTML text context

Trong:

```html
<p>Xin chào, USER_NAME</p>
```

nếu `USER_NAME` là text tự do, template phải encode các ký tự có ý nghĩa HTML, đặc biệt `&`, `<` (và các ký tự khác tùy hàm/context). Nhưng **cách tốt hơn trên DOM** là:

```js
element.textContent = displayName;
```

### 3.2. Attribute context

Trong:

```html
<input value="USER_INPUT">
```

giá trị nằm trong **double-quoted attribute**. Một chuỗi chứa dấu quote có thể phá cấu trúc nếu ghép raw vào HTML. Dùng template engine **attribute context escaping**, hoặc:

```js
inputElement.value = userInput;
```

**Không** dùng encoder của HTML text một cách mù quáng nếu nó không bảo vệ quote delimiter trong attribute. Test phải chạy với cả single/double quotes và kiểm chứng **không có attribute mới** do input sinh ra.

### 3.3. URL context

```js
// App quyết định trusted URL base; user chỉ chọn q value.
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userSearch);

link.href = url.toString();
link.textContent = "Tìm kiếm";
```

`URLSearchParams` giữ `&`, `?`, `#` trong query value. Nhưng nếu toàn bộ `href` do user tự chọn, serializer không ngăn `javascript:` hoặc một destination ngoài chính sách. **Test cấu trúc URL và scheme độc lập**.

### 3.4. JavaScript source context

Ví dụ gây rủi ro:

```html
<script>
  const greeting = "USER_INPUT";
</script>
```

Một HTML/JS string có hai lớp parser: **HTML script block** và **JavaScript source**. Việc `JSON.stringify` biến quote thành JSON-safe string chưa nhất thiết xử lý `</script>` khi raw JSON được nhúng trong HTML.

Ưu tiên không nhúng input trực tiếp vào inline script; dùng JSON endpoint và DOM APIs hoặc HTML-safe JSON embedding đúng contract. Test cả **script termination** và JavaScript literal delimiter cases bằng test browser, không chỉ so sánh JSON bytes.

### 3.5. CSS context

`style="USER_INPUT"` hoặc ghép `style.textContent = ...` với dữ liệu tự do có thể tạo CSS ngoài ý định, tải tài nguyên hay làm sai UI dù modern browsers không cho tùy ý chạy JS qua CSS.

Để đổi màu từ input, dùng **enum/allowlist** hoặc CSS custom property sau khi kiểm tra kiểu:

```js
const ALLOWED_THEMES = new Set(["light", "dark", "high-contrast"]);

if (!ALLOWED_THEMES.has(themeName)) {
  throw new Error("INVALID_THEME");
}

element.dataset.theme = themeName;
```

### 3.6. Không ghép các encoders thành “sanitize mọi chỗ”

URL encoding **không** thay HTML attribute escaping; HTML escaping **không** thay JS literal escaping; JSON serializer **không** bảo đảm mọi cách nhúng JSON vào HTML; CSS escaping **không** thay allowlist external resource destinations.

**Bất biến:** dữ liệu cần đi qua đúng serializer/validator của **mỗi parser boundary**, không chỉ một bước “escape input” từ đầu.

## 4. Mô hình kiểm thử: source → transform → sink → observable result

```mermaid
flowchart TD
    A["Nguồn chưa tin cậy"] --> B["Parser/validation"]
    B --> C["DB/CMS/queue hoặc view model"]
    C --> D["Output serialization/encoding"]
    D --> E["Browser parsing/DOM sink"]
    E --> F{"Test oracle"}
    F -->|"Data giữ như text"| G["PASS cho path này"]
    F -->|"Unexpected executable DOM/handler"| H["FAIL; triage"]
    F -->|"Không có dữ liệu do test lỗi"| I["INCONCLUSIVE"]
```

### 4.1. Đừng bắt đầu bằng “payload list” trước khi biết sink

Hãy ghi lại:

- Endpoint/page/component/DOM sink nào cần test.
- Nguồn input: raw user text, decoded JSON, database record, query, message hay external HTML?
- Transformations: trim, Unicode NFC, Markdown→HTML, sanitizer, template engine, hydration?
- Output context cụ thể sau transformation.
- Expected **rendered text, attribute values, DOM shape, script execution/side effect**.
- User role, tenant, browser, feature flag, CSP mode, framework version.

Sau đó mới chọn **fixture phản ánh delimiter** của context đó.

### 4.2. “Không thấy alert” khác “test PASS”

Một test có thể không kích hoạt vì:

- Payload chưa hề được hiển thị do request lỗi.
- Component chưa mount hoặc bị feature flag tắt.
- Browser test không thực thi JavaScript.
- CSP chặn code nhưng source vẫn chưa được encode đúng.
- Test chỉ so sánh response string, không parse HTML.
- Event handler cần user action nhưng test chưa click.
- Image/resource handler cần load/error event nhưng test không chờ.
- Dữ liệu bị sanitizer xóa hoàn toàn, trái chức năng cho phép plaintext.

**Test phải có positive assertion** rằng dữ liệu đi tới đúng sink/render target và hành vi hợp lệ vẫn hoạt động.

## 5. Thiết kế fixtures vô hại và chuẩn test oracle

Một bộ fixtures an toàn nên chứa:

| Fixture | Mục đích |
|---|---|
| `hello world` | Kiểm thử dữ liệu bình thường |
| `Nguyễn Thị Ánh & Co.` | Unicode, dấu ampersand |
| `O'Connor "Demo"` | Quote delimiters |
| `<b data-xss-fixture="1">Xin chào</b>` | Kiểm tra HTML source có bị parse thành element không |
| `<script>window.__xssCanary = true</script>` | Canary thực thi trong **môi trường test kiểm soát** |
| `<img src="x-invalid" onerror="window.__xssCanary = true">` | Kiểm tra handler nếu browser load/error event được kích hoạt |
| `a&admin=1#part` | Query delimiter/fragment |
| `javascript:window.__xssCanary=true` | Scheme validation ở URL-valued attribute |
| `👩‍💻 Đà Nẵng` | Unicode/emoji grapheme fidelity |
| `e\u0301` | Unicode normalized/decomposed round-trip |

**Các mẫu `window.__xssCanary = true` không đọc cookies, không gửi network request, không lấy dữ liệu thật.** Chúng chỉ nên chạy trên trang/fixture do đội phát triển kiểm soát và có cleanup.

### 5.1. Oracle gồm hai mặt

**Chứng minh dữ liệu có mặt:**

- Text được render đúng hoặc đúng chính sách đã công bố.
- Với rich text, allowed formatting tồn tại.
- Input có UTF-8/Unicode hợp lệ không bị mất dấu hoặc double escaping.
- Dữ liệu bị reject chỉ khi schema/sanitizer policy quy định.

**Chứng minh không thực thi:**

- Không có `window.__xssCanary` (đối với fixture mà browser thực sự có cơ hội chạy).
- Không có `script`/event-handler attribute hoặc dangerous href trong subtree khi không được phép.
- Không có navigation, fetch, form submission hay external request ngoài những request expected.
- Không có runtime callback được tạo từ untrusted source.
- Với rich HTML: DOM output chỉ chứa tags/attributes/URLs trong allowlist.

### 5.2. Canary có thể bị CSP chặn: vẫn phải kiểm tra nguyên nhân

Nếu HTML source bị parse thành `<img onerror=...>` nhưng strict CSP chặn handler, test “canary chưa chạy” vẫn PASS một cách **thiếu cơ sở** nếu mục tiêu là xác minh output encoding.

Cần test độc lập:

1. **Structural assertion:** element/attribute không đáng có không được tạo.
2. **Behavioral assertion:** không có executable side effect khi event được kích hoạt.
3. **Policy assertion:** CSP/Trusted Types được bật và có reporting phù hợp.

CSP là phòng vệ bổ sung, không phải lý do cho phép output injection tồn tại.

### 5.3. Test bằng dấu text literal không phải bằng một chuỗi đã HTML-escape

Khi bạn truyền một giá trị gốc `<b>Xin chào</b>` vào plaintext field, expected DOM `textContent` là **chính giá trị gốc**. HTTP HTML source có thể chứa `&lt;b&gt;Xin chào&lt;/b&gt;`, nhưng browser text vẫn phải là `<b>Xin chào</b>`.

**Không** yêu cầu màn hình hiển thị ký tự `&lt;` literal trừ khi input của user thật sự chứa chuỗi `&lt;`. Tránh tự double-escape trong test.


## 6. Lập danh mục output surfaces trước khi viết test

Một sản phẩm lớn không chỉ có “trang hiển thị tên”. Một chuỗi người dùng có thể được dùng tại nhiều nơi với độ tin cậy khác nhau.

### 6.1. Bảng source-to-sink inventory

| Nguồn | Render target | Context | Kỳ vọng |
|---|---|---|---|
| `GET /search?q=...` | Tiêu đề “Kết quả cho ...” | HTML text/DOM text | Text chính xác, không parse markup |
| Hồ sơ trong DB | `<input value="...">` | HTML attribute/DOM value | Value đúng, không thêm attributes |
| Tên sản phẩm | Breadcrumb/sidebar | HTML text, đôi khi tooltip | Text-safe ở mọi view |
| Nội dung comment | Trang sản phẩm | Plaintext hoặc sanitized rich HTML | Đúng policy, không runnable markup |
| Tên/ID file | Download link | URL path segment + attribute | Không đổi route/URL scheme |
| Raw URL từ đối tác | External link | URL-valued attribute | Approved scheme/host |
| JSON embedded in SSR HTML | Script data block | HTML + JSON parser | Không đóng script tag ngoài ý định |
| API error field | Toast notification | DOM text hoặc HTML sink | Không tạo HTML từ error string |
| CMS title | SEO/meta tag | HTML attribute | Attribute-safe, URL policy nếu là link |
| PostMessage data | SPA component | JavaScript DOM sink | Origin/schema checks và safe output |
| Markdown content | Rich text preview | Markdown→HTML | Sanitization và safe links/images |
| Stored audit event | Admin console | HTML table/tooltip | Không tin dữ liệu chỉ vì đến từ backend |

### 6.2. Cách chọn mức ưu tiên

Không thể test thủ công từng string ở mọi component. Ưu tiên:

1. **HTML parsing sinks**: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, unsafe template helpers.
2. **Scriptable attributes/URLs**: event handlers, `href`/`src`/`srcdoc`, iframe/document contexts.
3. **Rich-text processing**: Markdown, HTML sanitizer, CMS renderer.
4. **Stored data hiển thị ở privileged views**: admin, moderation, support dashboards.
5. **Cross-boundary transformations**: HTML→DOM→serialize, hydration, server-to-client JSON embedding.
6. **High-volume public inputs**: comments, search, usernames, uploaded filenames.
7. **Phần còn lại**: user labels, table cells, logs render trong UI.

Các điểm “tưởng không do user nhập” cũng phải kiểm tra nếu nguồn có thể là API ngoài, webhook, CMS hoặc dữ liệu cũ.

### 6.3. Theo dõi trạng thái bề mặt kiểm thử

Một test inventory record có thể bao gồm:

```yaml
surface_id: product-comment-plaintext
source: database.comment_body
sink: product-page.comment.textContent
context: html-text
owner: frontend-product
required_tests:
  - renders_unicode_and_markup_as_literal_text
  - does_not_create_unexpected_elements
  - preserves_data_on_reload
status: covered
```

Đây là **đề xuất schema minh họa**; `status: covered` trong mẫu chỉ nói coverage được kỳ vọng, không phải kết quả kiểm thử thật. Khi áp dụng, gắn liên kết tới test ID, version, browser matrix và run history.

### 6.4. Tách security invariant khỏi quyết định nội dung

Với **plaintext field**:

- Test phải đòi giữ toàn bộ text hợp lệ.
- Bất kỳ HTML tag nào từ data đều không được trở thành DOM element.

Với **rich text field**:

- Một số tags có thể cố ý được render, ví dụ `<b>` hoặc `<em>`.
- Test không thể yêu cầu “không có HTML elements”.
- Thay vào đó phải có allowlist của **tag, attribute, URL scheme** và test cụ thể những phần không được phép.

Với **URL field**:

- Kết quả không chỉ là text.
- Test phải kiểm tra parsed protocol/hostname/path, không chỉ một substring.

## 7. Unit test encoder và template escaping

Unit tests rẻ và nhanh, phù hợp kiểm tra **một hàm hoặc một template renderer**. Nhưng test string không xác nhận browser DOM thực tế.

### 7.1. HTML text encoding

Ví dụ Python kiểm tra riêng bộ encode trước khi dựng HTML:

```python
from html import escape

def test_html_text_escapes_tag_and_quotes():
    input_text = '<b title="demo">Nguyễn & Co.</b>'
    encoded = escape(input_text, quote=True)

    assert encoded == (
        '&lt;b title=&quot;demo&quot;&gt;'
        'Nguyễn &amp; Co.&lt;/b&gt;'
    )
```

Test này xác nhận encoder giữ dữ liệu đúng theo **HTML text context**. Nó chưa kiểm tra cấu trúc của template hay hành vi trình duyệt; bước tiếp theo phải kiểm thử toàn renderer.

### 7.2. Phiên bản đúng của renderer và test

```python
from html import escape

def render_plaintext_comment(comment: str) -> str:
    return (
        '<p class="comment">'
        + escape(comment, quote=True)
        + "</p>"
    )

def test_comment_is_escaped_but_preserved():
    input_text = '<b title="demo">Nguyễn & Co.</b>'
    html_source = render_plaintext_comment(input_text)

    assert html_source == (
        '<p class="comment">'
        '&lt;b title=&quot;demo&quot;&gt;'
        'Nguyễn &amp; Co.&lt;/b&gt;'
        '</p>'
    )
```

**Đây vẫn chỉ là kiểm thử serializer**. Nó không chứng minh template khác không dùng `|safe` hoặc browser dynamic script không gọi `innerHTML` lần nữa.

### 7.3. Kiểm tra output đúng context

Hàm `html.escape(..., quote=True)` thích hợp cho HTML text và nhiều quoted attribute use cases, nhưng:

- Không thay URL scheme/host validation.
- Không thay JavaScript literal encoding.
- Không thay CSS value validation.
- Không áp cho binary/file content.
- Không dùng để tránh JSON serialization.
- Không tự bảo vệ khi một layer khác decode entities rồi đưa lại vào HTML parser.

Unit tests phải **nêu rõ context** trong tên và expected behavior.

### 7.4. Server-side Jinja2 autoescape

Ví dụ backend Flask + Jinja2:

```python
from flask import Flask, render_template_string, request

app = Flask(__name__)

@app.get("/preview")
def preview():
    comment = request.args.get("comment", "")
    return render_template_string(
        '<div class="preview">{{ comment }}</div>',
        comment=comment,
    )
```

Jinja2 khi autoescape được bật cho template HTML sẽ escape text trong ví dụ. Với `render_template_string` trong Flask, mặc định autoescape được bật, nhưng cấu hình/framework behavior cần kiểm tra trên app thực.

**Không** dùng `{{ comment|safe }}` hoặc `Markup(comment)` cho plaintext chưa tin cậy. Từ khóa `safe` là một tuyên bố tin cậy làm mất lớp escaping.

### 7.5. Integration test HTTP HTML source

```python
from html import unescape

def test_preview_source_and_semantic_text(client):
    raw = '<b data-fixture="yes">Cà phê & trà</b>'
    response = client.get("/preview", query_string={
        "comment": raw,
    })

    assert response.status_code == 200

    html_source = response.get_data(as_text=True)
    assert "&lt;b" in html_source
    assert "&amp; trà" in html_source

    # Decoding entities chỉ phục vụ kiểm tra giá trị semantic.
    assert raw in unescape(html_source)
```

**Giới hạn:** `unescape` ở đây dùng để so sánh text semantic trong fixture nhỏ, không phải bằng chứng HTML DOM an toàn cho mọi context. Với HTML source phức tạp, dùng HTML parser/DOM assertions và browser tests.

### 7.6. Đừng chỉ assert “không có substring `<script>`”

Một payload có thể tạo element/event handler bằng cấu trúc khác, hoặc target chỉ nằm trong attribute/JS context. Dù source không có literal `<script>`, browser vẫn có thể tạo executable DOM.

Test phải xác minh **DOM shape**, event behavior và context-specific policy; substring test là mức nền, không phải oracle toàn diện.

## 8. Browser-level test bằng Playwright: quan sát DOM thật

Playwright chạy trình duyệt thực, hữu ích để xác minh HTML parsing, DOM APIs, event behavior và navigation. Các ví dụ sau giả định ứng dụng test có:

- Trang `/sandbox/comment`.
- Một text input `[data-testid="comment-input"]`.
- Nút submit `[data-testid="save-comment"]`.
- Vùng hiển thị `[data-testid="comment-display"]`.
- Dữ liệu được hiển thị dạng **plaintext**.

Đây là **hợp đồng của test fixture**, không phải một route có sẵn trong mọi dự án. Khi áp dụng, thay selectors bằng selectors thực tế và dùng **test database/test tenant**.

### 8.1. Test preserving literal HTML text

```ts
import { test, expect } from "@playwright/test";

test("comment treats markup as literal text", async ({ page }) => {
  const raw = '<b data-xss-fixture="1">Nguyễn & Co.</b>';

  await page.goto("/sandbox/comment");
  await page.getByTestId("comment-input").fill(raw);
  await page.getByTestId("save-comment").click();

  const display = page.getByTestId("comment-display");
  await expect(display).toHaveText(raw);

  // Không có element <b> sinh ra từ input.
  await expect(
    display.locator('b[data-xss-fixture="1"]')
  ).toHaveCount(0);
});
```

Tại sao cần cả hai assertions?

- `toHaveText(raw)` chứng minh nội dung hợp lệ **thực sự được hiển thị**, không bị xóa.
- `toHaveCount(0)` chứng minh HTML marker chưa bị parse thành element trong subtree.

Nếu test chỉ có `toHaveCount(0)` thì một component không render gì cũng có thể PASS.

### 8.2. Canary execution không đọc dữ liệu thật

```ts
import { test, expect } from "@playwright/test";

test("untrusted comment cannot execute script", async ({ page }) => {
  await page.goto("/sandbox/comment");

  // Bản kiểm thử vô hại: chỉ đặt một biến trên page.
  const canary =
    '<img src="x-test-invalid" ' +
    'onerror="window.__xssCanary = true">';

  await page.getByTestId("comment-input").fill(canary);
  await page.getByTestId("save-comment").click();

  const display = page.getByTestId("comment-display");

  await expect(display).toHaveText(canary);
  await expect(display.locator("img")).toHaveCount(0);

  const executed = await page.evaluate(
    () => (window as any).__xssCanary === true
  );
  expect(executed).toBe(false);
});
```

**Giới hạn của snippet:** Một check `evaluate` ngay sau click chỉ ghi nhận trạng thái **tại thời điểm đó**. Nếu một DOM element không an toàn được tạo rồi event đến muộn, test có thể false-pass. Đây là lý do **structural assertion** là bằng chứng quan trọng, và cần bổ sung chờ/lắng nghe network, event hoặc browser-side canary cho những đường có runtime thực thi bất đồng bộ.

### 8.3. Tránh test phụ thuộc một khoảng chờ cố định

```ts
// KHÔNG NÊN:
await page.waitForTimeout(1000);
expect(await page.evaluate(() => ...)).toBe(false);
```

Sleep cố định làm CI chậm và không chứng minh event đã có cơ hội xảy ra. Để tăng độ chắc chắn:

- Dựa vào **DOM state condition** xác nhận dữ liệu được render.
- Chờ framework hydration hoặc UI ready state có dấu hiệu đáng tin.
- Quan sát behavior khi kích hoạt sự kiện liên quan (hover/click/submit) **trong test sandbox**.
- Khi kiểm tra network/navigation, dùng event listeners/counters scoped đúng window.
- Assert **không tồn tại executable element/handler** khi contract đòi plaintext.
- Với trường hợp sanitization cho phép một số element, kiểm tra attr/URL allowlist.
- Không xem “không có console error” là chứng minh không có XSS.

### 8.4. Test trên reload và privileged view

```ts
test("stored comment remains inert after reload", async ({ page }) => {
  const raw = '<b data-xss-fixture="stored">Xin chào</b>';

  await page.goto("/sandbox/comment");
  await page.getByTestId("comment-input").fill(raw);
  await page.getByTestId("save-comment").click();

  await page.reload();

  const display = page.getByTestId("comment-display");
  await expect(display).toHaveText(raw);
  await expect(
    display.locator('b[data-xss-fixture="stored"]')
  ).toHaveCount(0);
});
```

Với một stored XSS bug ở admin dashboard, test nên có **hai roles** trong test tenant: user tạo nội dung rồi admin đọc nội dung trong một browser context riêng, với selectors/authorization hợp lệ. Không chia sẻ production cookies hoặc account thật vào test.

### 8.5. Dùng multi-browser nhưng định nghĩa phạm vi

Chạy Chromium, Firefox và WebKit khi sản phẩm hỗ trợ và rủi ro phù hợp. HTML parsing/DOM APIs/CSP/sanitizers có thể khác ở biên, nhất là SVG/MathML và hydration. Một test PASS trên Chromium là **bằng chứng cho Chromium ở phiên bản kiểm thử**, không phải mọi browser và WebView.

## 9. Test DOM sinks: text APIs so với HTML parsing APIs

### 9.1. Một component đúng

```js
function renderMessage(target, untrustedMessage) {
  target.textContent = untrustedMessage;
}
```

Test:

```ts
const marker = '<b data-fixture="tag">Hello</b>';

renderMessage(target, marker);

expect(target.textContent).toBe(marker);
expect(target.querySelector('b[data-fixture="tag"]')).toBeNull();
```

Đối với **plaintext**, kết quả đúng là text literal.

### 9.2. Anti-pattern: `innerHTML` với dữ liệu chưa tin cậy

```js
// KHÔNG NÊN:
target.innerHTML = untrustedMessage;
```

Khi payload là `<b data-fixture="tag">Hello</b>`, browser có thể tạo `<b>` element. Dù element này không chứa JavaScript, nó **chứng minh browser đang diễn giải dữ liệu thành HTML structure** trái contract.

**Không nhất thiết cần payload thực thi** mới nhận ra bug ở một plaintext sink.

### 9.3. Những sink phải kiểm tra trong code review và tests

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write`/`writeln` trong legacy code.
- String-based event handlers: `setAttribute("onclick", raw)`, inline `on*`.
- Dangerous render props/escape hatches của frameworks.
- HTML parser helpers như `DOMParser.parseFromString(..., "text/html")` rồi insert nodes.
- String→template compilation, dynamic expression/code evaluation.
- URL-valued attributes và markup loaded into iframe/`srcdoc`.

**Không phải mọi lần gọi `innerHTML` đều là lỗ hổng**: một template cố định do app kiểm soát hoặc HTML đã sanitize bằng allowlist phù hợp có thể là nghiệp vụ chủ đích. Nhưng nơi đó cần **rõ provenance và tests riêng**.

### 9.4. Test lifecycle: rerender, teardown, navigation

XSS output có thể chỉ xuất hiện khi:

- Component nhận props mới.
- Hydration chạy xong sau SSR.
- Modal/tooltip mở.
- List được virtualize/lazy-load.
- Route thay đổi bằng client-side navigation.
- Rich text preview rerenders sau editing.
- User click vào một link hoặc event handler bị chèn.

Test nên kích hoạt **đúng workflow**, không chỉ chụp snapshot DOM ở lần render đầu.


## 10. Framework-specific tests: bảo vệ mặc định và escape hatches

Các frontend frameworks hiện đại thường **escape interpolated text mặc định**, nhưng cơ chế bảo vệ có thể bị vô hiệu hóa khi developer chuyển từ text binding sang raw HTML hoặc scriptable URL sink. Test nên bao phủ chính component và escape hatch mà sản phẩm thực sự dùng.

### 10.1. React

Ví dụ an toàn cho plaintext:

```tsx
type CommentProps = { body: string };

export function Comment({ body }: CommentProps) {
  return <p data-testid="comment-display">{body}</p>;
}
```

React render `body` như text, không tự parse nó thành HTML markup. Test:

```tsx
import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

test("React comment renders untrusted HTML-looking text", () => {
  const raw = '<b data-fixture="x">Xin chào</b>';

  const { container } = render(<Comment body={raw} />);

  expect(screen.getByTestId("comment-display").textContent).toBe(raw);
  expect(container.querySelector('b[data-fixture="x"]')).toBeNull();
});
```

**Escape hatch:**

```tsx
// KHÔNG NÊN cho user-supplied plaintext:
<div dangerouslySetInnerHTML={{ __html: body }} />
```

Khi nghiệp vụ thật sự cần sanitized rich HTML, renderer phải nhận **đầu ra của sanitizer đáng tin với policy rõ**, không tự coi mọi string từ backend là “đã sạch”. Test phải được viết cho sanitizer, configuration, component và browser.

**Chú ý:** Không coi framework text escaping là URL scheme validation. Khi user điều khiển `href`, kiểm tra protocol/host theo nghiệp vụ dù React có cảnh báo hoặc các bản framework có những giới hạn riêng.

### 10.2. Vue

Template thường escape interpolated text:

```vue
<template>
  <p data-testid="comment-display">{{ body }}</p>
</template>

<script setup lang="ts">
defineProps<{ body: string }>();
</script>
```

Escape hatch `v-html` diễn giải input thành HTML:

```vue
<!-- KHÔNG DÙNG v-html với user-supplied plaintext -->
<div v-html="body"></div>
```

Test nên xác nhận:

- Với interpolation, text gốc có dấu `<` và Unicode xuất hiện.
- DOM không có tags do user tạo.
- Với rich text dùng `v-html`, chỉ allowlisted DOM nodes/attrs xuất hiện và risky links bị loại.
- Dữ liệu cập nhật qua reactive props, route hoặc async API vẫn được xử lý như cũ.

### 10.3. Angular

Angular có cơ chế template binding và sanitization dựa trên security contexts. Nhưng các APIs bypass như `bypassSecurityTrustHtml`, `bypassSecurityTrustUrl` và các dạng tương tự **không phải sanitizer tự động**; chúng tuyên bố developer đã chịu trách nhiệm tin cậy nội dung.

Kiểm thử nên bao gồm:

- Interpolated text với markup-looking Unicode.
- DOM property binding cho `href`/`src`, kiểm tra URL context.
- HTML binding với allowed markup và unsafe attributes.
- Không dùng bypass trust APIs trực tiếp trên untrusted input.
- Test production browser behavior, không chỉ DOM representation ở một test runner giả lập.

### 10.4. Svelte và các template engines khác

Svelte interpolation bình thường render text, còn escape hatch như `{@html ...}` (viết dưới dạng concept, không phải nội dung cần chạy trong bài) có thể parse HTML. Kiểm thử tương tự: plaintext không thành DOM structure, rich HTML chỉ qua sanitizer.

Các server templates (Jinja2, Django templates, Twig, Handlebars, Razor, v.v.) có cách **autoescape, raw/safe helpers và context rules** khác nhau. Không suy mọi autoescape bảo vệ JavaScript/CSS/URL schemes; test đúng phiên bản và nơi data được nhúng.

### 10.5. Framework upgrade regression

Khi nâng framework, sanitizer, templating engine hoặc hydration runtime:

- Run lại test input chứa delimiter.
- Verify escaping và URL scheme handling.
- Recheck raw HTML escape hatches trong code review.
- Test SSR HTML source **và** post-hydration DOM.
- Test browser/Node versions production có cùng behavior.
- Kiểm tra CSP/Trusted Types interoperability.

**Không đưa cấu hình sanitizer hoặc safe HTML type ra khỏi contract** chỉ để làm snapshot test cũ tiếp tục PASS.

## 11. HTML attributes và event-handler injection tests

### 11.1. Plain attribute value

Giả sử một element có `data-display-name`:

```html
<div data-display-name="USER_NAME"></div>
```

Với input `O'Connor "Test" & Co.`, test phải kiểm tra:

1. Attribute value sau DOM parsing là đúng input.
2. Input không tạo thêm attribute `onclick` hoặc `style`.
3. Không tạo element sibling bất ngờ.
4. Unicode/quotes được bảo toàn.
5. Mọi event listeners phải là callbacks do ứng dụng định nghĩa.

### 11.2. Browser test example

```ts
import { test, expect } from "@playwright/test";

test("attribute data remains a single value", async ({ page }) => {
  const raw = 'O\'Connor "Test" & Co.';

  await page.goto("/sandbox/profile?name=" +
    encodeURIComponent(raw));

  const label = page.getByTestId("profile-name");
  await expect(label).toHaveAttribute("data-display-name", raw);

  const attrs = await label.evaluate((node) =>
    Array.from(node.attributes).map((a) => a.name)
  );

  expect(attrs).not.toContain("onclick");
  expect(attrs).not.toContain("onmouseover");
});
```

Vì đây là một query value, test dùng `encodeURIComponent` khi xây URL. **Điều này chỉ giữ cấu trúc request**, không bảo vệ HTML output; assertion về attribute mới xác nhận một phần sink behavior.

### 11.3. `setAttribute("onclick", value)` không giống `addEventListener`

```js
// RỦI RO: string được browser diễn giải như event handler source.
element.setAttribute("onclick", userText);

// NÊN: callback do app kiểm soát, data tách biệt.
element.addEventListener("click", () => {
  showDetail(validatedItemId);
});
```

Nếu ứng dụng dùng inline event handler attributes, test chỉ tìm `<script>` sẽ bỏ qua nguy cơ. Hãy assert không có `on*` attributes do user source tạo. Đồng thời kiểm tra click/hover/keyboard events ở browser test khi component có handlers chính đáng.

### 11.4. Attribute escaping chưa đủ cho nested JavaScript

Đây là pattern nguy hiểm:

```html
<button onclick="showMessage('USER_TEXT')">Xem</button>
```

Có hai parser contexts: HTML attribute và JavaScript string/handler body. HTML escaping quote **không tự giải quyết** nguy cơ input trở thành JS source sau khi DOM attribute được decode/compiled. Thiết kế nên dùng `addEventListener` và data binding, không concatenate untrusted string vào inline handler.

### 11.5. Test HTML attributes trong forms

Với user-controlled `value`, `placeholder`, `title`, `aria-label`:

- Test quotes, ampersands, angle brackets, Unicode.
- Verify computed attribute/property value đúng input theo field policy.
- Không có attributes mới ngoài template.
- Không có executable element mới.
- Không gán `innerHTML` chỉ để thay text của tooltip hoặc placeholder.
- Với `form action`/`button formaction`, kiểm tra URL destination riêng vì đây không phải text thuần.

## 12. URL output tests: component encoding và destination policy

### 12.1. Query value là data

```ts
import assert from "node:assert/strict";

const base = new URL("https://shop.example/search");
const input = "sách & phim?q=2#fragment";

base.searchParams.set("q", input);

assert.equal(base.searchParams.get("q"), input);
assert.equal(base.searchParams.has("fragment"), false);
assert.equal(base.searchParams.size, 1);
```

Test này xác minh **URL query serialization**, không phải XSS. XSS output test cần thêm kiểm tra nếu URL sau đó được gắn vào DOM/HTML attribute.

### 12.2. Full destination URL cần allowlist

Một browser component cho user bấm mở external link cần xác định policy. Ví dụ chỉ cho HTTPS đến đối tác:

```ts
function checkedPartnerUrl(input: string): string {
  const u = new URL(input);
  if (u.protocol !== "https:" ||
      u.username !== "" ||
      u.password !== "") {
    throw new Error("UNSUPPORTED_URL");
  }

  const allowedHosts = new Set([
    "docs.partner.example",
    "help.partner.example",
  ]);

  if (!allowedHosts.has(u.hostname.toLowerCase())) {
    throw new Error("UNAPPROVED_HOST");
  }

  return u.toString();
}
```

Code minh họa **browser link destination validation**; nó chưa phải SSRF defense cho server-side fetch. Với SSRF, cần kiểm tra IP/DNS, redirects và network egress thực tế.

### 12.3. Test schemes và host confusion

| Input/tình huống | Kỳ vọng với policy HTTPS partner-only |
|---|---|
| `https://docs.partner.example/guide` | Chấp nhận |
| `http://docs.partner.example/guide` | Từ chối nếu policy chỉ HTTPS |
| `javascript:window.__xssCanary=true` | Từ chối |
| `data:text/html,...` | Từ chối |
| `file:///...` | Từ chối |
| `https://docs.partner.example@other.example/` | Từ chối theo parsed hostname |
| `https://other.example/` | Từ chối |
| `//other.example/path` | Từ chối khi chỉ hỗ trợ absolute HTTPS URL với explicit scheme |
| Unicode/IDNA hostname | Theo normalized parsed hostname & allowlist |
| `https://help.partner.example:8443/` | Theo port policy (nếu chỉ 443 thì từ chối) |

Một `hostname.startsWith("docs.partner.example")` check không đủ. Hãy parse bằng URL parser chuẩn và so khớp **exact allowed host** hoặc subdomain rules có boundary.

### 12.4. Browser test cho `href`

```ts
test("link uses approved HTTPS destination", async ({ page }) => {
  await page.goto("/sandbox/links");

  const link = page.getByTestId("partner-link");
  const href = await link.getAttribute("href");

  expect(href).not.toBeNull();
  const u = new URL(href!, page.url());

  expect(u.protocol).toBe("https:");
  expect(["docs.partner.example", "help.partner.example"])
    .toContain(u.hostname);
});
```

**Không cần click external link** để kiểm tra scheme/hostname. Nếu sản phẩm có navigation behavior quan trọng, test click trên mock/local trusted destination và kiểm tra redirect policy riêng.

### 12.5. Blob/object URLs và downloads

Một số SPA tạo `blob:` URLs cho file downloads. Nếu sản phẩm dùng chúng, không áp “chỉ https” một cách mù quáng cho **mọi** browser attribute. Hãy tạo **policy theo sink/feature**: trusted blob URL được app tạo và revoke theo lifecycle khác với user-supplied external link.

Không coi `blob:` hoặc `data:` an toàn chung; origin, MIME, download behavior và browser handling cần đánh giá riêng.

## 13. Inline JavaScript, SSR data và JSON embedding tests

### 13.1. JSON serializer không bằng HTML script serializer

JSON data:

```json
{"text":"</script><div data-fixture=\"x\">hello</div>"}
```

Nếu một app chèn chuỗi JSON raw bên trong HTML `<script>`, **HTML parser** có thể gặp `</script>` trước khi JavaScript parser diễn giải JSON như string. Đây là **nested parser context**.

Test không chỉ assert `JSON.parse` thành công; phải kiểm tra HTML source và DOM sau browser parse.

### 13.2. Thiết kế ưu tiên: không nhúng untrusted JSON vào inline code

Tốt nhất:

```js
const response = await fetch("/api/profile/me", {
  credentials: "same-origin",
});
if (!response.ok) throw new Error("FETCH_FAILED");
const data = await response.json();

document.querySelector("#display-name").textContent =
  data.displayName;
```

JSON được parse như JSON response, text được đưa vào `textContent`. Đây là hai boundary rõ ràng.

### 13.3. Nếu bắt buộc có SSR hydration state

Một hệ thống SSR có thể nhúng state vào `<script type="application/json">` hoặc inline JS assignment. Cần HTML-safe JSON serialization xử lý ít nhất nguy cơ **HTML script closing sequence**, phù hợp các parser boundaries và framework contract. Một kỹ thuật thường dùng là encode các ký tự có thể tham gia HTML parsing thành Unicode escapes (ví dụ `<` thành `\u003C`) trong JSON source, sau đó test trên browser thật.

**Không dùng raw `JSON.stringify(untrustedState)` rồi nhúng thẳng** mà không xét HTML parser; cũng không dùng HTML entities tùy tiện bên trong script content vì semantics của script raw text khác HTML text.

### 13.4. Test script-termination case

Trong một test app được kiểm soát:

```ts
test("SSR state cannot terminate its script container", async ({ page }) => {
  const raw =
    '</script><div data-xss-fixture="unexpected">marker</div>';

  // Contract của fixture: route hiển thị raw dưới dạng data;
  // chính thức sẽ tạo state từ server DB/test input.
  await page.goto("/sandbox/ssr-state?text=" +
    encodeURIComponent(raw));

  await expect(page.getByTestId("ssr-text")).toHaveText(raw);

  await expect(
    page.locator('[data-xss-fixture="unexpected"]')
  ).toHaveCount(0);
});
```

**Không dùng test này để xác nhận mọi SSR serializer đều an toàn**: đường render, script type, state shape, hydration và browser engines cần test riêng. Nếu fixture bị server reject trước SSR vì schema, test không chứng minh escaping.

### 13.5. Khi data được xuất thành response JSON

Kiểm thử:

- `Content-Type` đúng với JSON contract.
- JSON serializer giữ Unicode và quotes theo đúng giá trị semantic.
- Không tự ghép string JSON.
- Không biến API response thành HTML source bằng DOM sink sau client fetch.
- Response chứa những ký tự trông giống HTML vẫn là JSON **nếu được xử lý đúng content type và không được nhúng vào context khác**.

`X-Content-Type-Options: nosniff` có thể bổ sung an toàn cho response trong các browser contexts; nó không thay text encoding, HTML/DOM escaping hay URL policy.

## 14. CSS, SVG, MathML và foreign-content tests

### 14.1. CSS values không phải plaintext field

Một theme name được user chọn có thể dùng:

```js
const THEMES = new Set(["light", "dark", "high-contrast"]);
if (!THEMES.has(userTheme)) {
  throw new Error("INVALID_THEME");
}
container.dataset.theme = userTheme;
```

Nếu ứng dụng cho phép user nhập arbitrary color, dùng typed CSS value grammar/allowlist và CSSOM property APIs phù hợp, không ghép toàn bộ `style` source.

### 14.2. CSS output oracle

Kiểm thử:

- Dữ liệu không tạo CSS rules/selectors ngoài ý định.
- URL-valued CSS properties chỉ tải tài nguyên approved nếu chức năng yêu cầu.
- Không có stylesheet/style attribute sinh từ raw untrusted HTML string.
- Browser computed style đúng theo allowed theme, không chỉ source snapshot.
- Một input sai bị reject theo policy, không bị silently coerced sang behavior bất ngờ.

Modern browsers đã hạn chế nhiều kỹ thuật cũ; không suy một CSS string “chứa `javascript:`” tự có khả năng chạy ở mọi browser. **Tập trung policy của sản phẩm và CSS parser behavior thực tế**, thay vì một danh sách lỗi thời.

### 14.3. SVG và MathML có parser semantics riêng

SVG/MathML có thể xuất hiện qua rich text, icon CMS hoặc file upload. Một sanitizer chỉ cấu hình để xử lý HTML tags có thể không đáp ứng foreign-content namespace/attribute rules.

Test cần kiểm tra:

- App có thật sự cần cho SVG/MathML inline không?
- Nếu không, sanitizer phải loại/không render các elements đó.
- Nếu có, tags, attributes, URL references và namespace transitions phải theo allowlist rõ.
- Không có event-handler attributes/scriptable URLs hoặc executable DOM mới.
- Browser-level tests trên engine được hỗ trợ, kể cả các phép serialize/parse lại DOM.

### 14.4. SVG image file khác inline SVG

Một file SVG được phục vụ như resource URL có security contexts khác với **inline SVG DOM**. Không suy rằng “đã chặn `<script>` trong HTML comment” bao phủ mọi đường upload/preview SVG. Cần chính sách Content-Type, download/open behavior, sanitization nếu inline, sandbox/CSP và origin isolation phù hợp.


## 15. Rich HTML/Markdown sanitizer tests

Không phải tất cả nội dung người dùng đều phải là plaintext. Một diễn đàn có thể cho phép **Markdown** hoặc một tập hợp HTML formatting như `<strong>`, `<em>` và `<a>`.

Khi đó cần kiểm thử **sanitization policy**: phần formatting được phép tồn tại, phần executable markup/attributes/URLs không được phép xuất hiện hoặc hoạt động.

### 15.1. Định nghĩa policy trước

Ví dụ policy sản phẩm:

| Loại | Cho phép | Không cho phép |
|---|---|---|
| Tags | `p`, `br`, `strong`, `em`, `ul`, `li`, `a` | `script`, `iframe`, `object`, `embed`, `form`, custom unknown tags |
| Link attrs | `href` đã validate, `title`; có thể `rel` | `on*` event handlers, arbitrary `style` |
| URL schemes | HTTPS và local routes được kiểm tra | `javascript:`, unapproved `data:`/`file:` |
| HTML namespaces | Chỉ HTML subset nếu không cần SVG/MathML | Inline foreign-content elements ngoài policy |
| Text | Unicode/emoji/dấu câu được giữ | Không xóa text vô lý chỉ để làm mất tags |

Đây chỉ là **policy minh họa**. Nếu ứng dụng thật sự cần hình ảnh, code formatting, tables hoặc custom elements, phải thiết kế policy và tests riêng; không “allow tất cả” để khắc phục mất formatting.

### 15.2. Sanitization phải dùng thư viện phù hợp

Một thư viện maintained/được review có thể sanitize HTML theo allowlist. **Không** dùng regex để tự xóa tag `script` rồi coi là an toàn. HTML parser có error recovery, entities, namespaces và attributes có nhiều corner cases; regex rất dễ không đồng nhất với browser.

Pipeline gợi ý:

```mermaid
flowchart TD
    A["Untrusted Markdown or HTML"] --> B["Size/resource limits"]
    B --> C["Markup parser / Markdown renderer"]
    C --> D["HTML sanitizer with explicit policy"]
    D --> E["Safe HTML component boundary"]
    E --> F["Browser DOM"]
    F --> G["Assert allowed tags/attrs/links + no execution"]
```

Nếu input là **Markdown**, thứ tự parse/sanitize theo toolchain phải được định nghĩa. Một số Markdown engines có thể cho raw HTML hoặc extensions. Test cả Markdown rendering rules và sanitizer output thực.

### 15.3. Ví dụ test policy ở DOM

Giả sử fixture route `/sandbox/rich-text` cho người dùng nhập rich HTML và render vào `[data-testid="rich-output"]`.

```ts
test("rich text keeps allowed formatting but removes executable attributes",
  async ({ page }) => {
    const raw =
      '<strong>Xin chào</strong>' +
      '<a href="javascript:window.__xssCanary=true"' +
      ' onclick="window.__xssCanary=true">Tài liệu</a>';

    await page.goto("/sandbox/rich-text");
    await page.getByTestId("rich-input").fill(raw);
    await page.getByTestId("render-rich").click();

    const output = page.getByTestId("rich-output");

    // Positive assertions: allowed text/format vẫn hoạt động.
    await expect(output.locator("strong")).toHaveText("Xin chào");
    await expect(output).toContainText("Tài liệu");

    // Negative assertions: không tạo executable handlers/URLs.
    await expect(output.locator("[onclick]")).toHaveCount(0);

    const links = await output.locator("a").evaluateAll((nodes) =>
      nodes.map((node) => (node as HTMLAnchorElement).href)
    );
    expect(links.every((href) => !href.startsWith("javascript:")))
      .toBe(true);
  }
);
```

**Điểm cần lưu ý:** sanitizer có thể loại bỏ **toàn bộ link** thay vì giữ `a` khi `href` sai policy. Test trên cho phép điều đó vì chỉ yêu cầu text “Tài liệu” còn hiển thị. Nếu nghiệp vụ muốn giữ link với href removed, thêm assertion phù hợp.

### 15.4. Test sanitizer không được bỏ qua wrapper

Một common mistake là test trực tiếp sanitizer function PASS nhưng view cuối lại render raw input:

```js
const safeHtml = sanitize(untrustedHtml);

// KHÔNG NÊN: bỏ qua kết quả đã sanitize.
output.innerHTML = untrustedHtml;

// Sau khi sanitize theo policy, mới dùng đúng kết quả.
output.innerHTML = safeHtml;
```

**XSS output test phải đi hết đường từ input tới DOM**, không chỉ kiểm tra API sanitize tách rời.

### 15.5. Version và configuration regression

Sanitizer phụ thuộc HTML parsing và bảng/logic handling của từng version. Khi update sanitizer/Markdown renderer:

- Re-run golden fixtures với allowed formatting.
- Test event handlers, dangerous URLs, SVG/MathML, malformed markup.
- Test server-side và client-side sanitization cùng policy nếu có.
- Test các đường DOM mutation/hydration có parse lại.
- Review các “allow all” custom hooks và exceptions.
- Giữ library version/sanitizer policy trong change review.

Không tự pin một phiên bản cũ mãi mãi chỉ vì test suite đang ổn: dependencies cũng có security fixes.

## 16. DOM mutation, parse–sanitize–serialize và reparse

Một chuỗi HTML có thể đi qua nhiều parser:

```text
User rich input
  → Markdown renderer
  → sanitizer parser
  → sanitized string/DOM
  → framework hydration
  → browser parser again
  → DOM mutation
```

Nếu một tầng canonicalize entities/namespaces khác tầng sau, nội dung có thể **thay cấu trúc** sau khi sanitize. Đây là lý do chỉ so string sanitizer output chưa đủ cho rich text có cấu trúc.

### 16.1. Test final DOM sau mọi transformation

Đối với rich text:

1. Xác minh allowed formatting (positive).
2. Assert final DOM chỉ chứa allowlisted nodes.
3. Assert không có `on*` attributes không được phép.
4. Validate parsed URL schemes/origins của `href`/`src`.
5. Trigger những event/interaction có liên quan trong sandbox.
6. Re-render/hydrate và lặp lại DOM assertions.
7. Kiểm tra browser matrix theo sản phẩm.

Không nên viết một selector `script` duy nhất rồi tuyên bố sanitizer đã an toàn.

### 16.2. `DOMParser` không tự sanitize

```js
const doc = new DOMParser().parseFromString(
  untrustedHtml, "text/html"
);
```

HTML vừa được parse thành DOM; nó **không** được tự động loại bỏ mọi dangerous tags/attributes. Dù việc parse vào một document không hoạt động có thể khiến một số scripts chưa chạy tại thời điểm đó, DOM nodes khi được chuyển sang active document vẫn phải được xem là **dữ liệu chưa tin cậy**.

### 16.3. Sanitizer output phải có provenance

Trong một codebase lớn, việc đặt mọi string vào biến `safeHtml` không chứng minh đã sanitize. Nên có:

- API render rich text tập trung.
- Sanitizer policy version.
- Kiểu dữ liệu/trusted value boundary khi framework/runtime hỗ trợ.
- Code review với mọi raw HTML escape hatch.
- Browser regression tests.
- CSP/Trusted Types hỗ trợ phát hiện sai đường.

**Tránh “sanitize tại input rồi quên mọi sink”** nếu cùng dữ liệu còn có thể được đưa vào URL, CSS, JavaScript hoặc một template parser khác.

## 17. CSP và Trusted Types: kiểm tra lớp phòng vệ bổ sung

### 17.1. CSP không thay output encoding

Content Security Policy (CSP) có thể hạn chế script execution sources, inline scripts và một số unsafe behaviors, nhưng:

- Một element/attribute không đáng có vẫn là **output injection** dù inline handler bị CSP chặn.
- Một số application có inline code hoặc framework behaviors khác nhau.
- CSP config có thể thay đổi theo deployment/browser.
- CSP không ngăn SQL/OS command injection.
- CSP report không nhất thiết được gửi/nhận cho mọi case.

**Test output invariant độc lập với CSP**, sau đó test CSP để đo defense-in-depth.

### 17.2. CSP tests

Ví dụ những thuộc tính cần kiểm tra:

- `Content-Security-Policy` thực sự được gửi trên đúng page/route.
- `script-src` có nguồn/nonce/hash theo thiết kế.
- Không dùng `unsafe-inline` vô ý cho contexts có nguy cơ.
- `object-src 'none'`, `base-uri` và các directives khác theo threat model.
- Không có deploy path khác bỏ CSP header.
- `report-to`/reporting có endpoint và privacy limits nếu dùng.

Không assert chỉ rằng “header có chữ CSP”; cần parse/đối chiếu directive policy theo môi trường.

### 17.3. CSP reporting không phải XSS scanner hoàn chỉnh

Một CSP violation report có thể phản ánh inline handler bị chặn hoặc script không thuộc allowlist, nhưng:

- Report có thể bị throttled/suppressed bởi browser hoặc network.
- Browser support và reporting APIs khác nhau.
- Một số malicious DOM modifications không tạo CSP violation.
- Dữ liệu report có thể chứa URL, code snippet hoặc thông tin riêng tư.
- CSP ở **Report-Only** ghi sự kiện nhưng không chặn execution.

Khi dùng `Content-Security-Policy-Report-Only`, đừng xem nó như preventive CSP active. Trong test, phân biệt **header enforcing** và **header report-only**.

### 17.4. Trusted Types

Trusted Types hỗ trợ đặt policy cho một số DOM injection sinks trong những browser hỗ trợ, giảm khả năng đưa plain strings tùy ý vào sinks như `innerHTML` khi bật enforcement thích hợp.

Ví dụ:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-sanitizer
```

Đây là policy example; kiểm tra compatibility và hỗ trợ browser trước rollout. Một số frameworks/sanitizers có integration riêng.

**Không** tạo policy “trả lại nguyên raw string” rồi gọi đó là bảo vệ. Trusted Types giúp tập trung nguồn trusted HTML, nhưng **policy implementation và sanitizer vẫn quyết định nội dung an toàn hay không**.

### 17.5. Test Trusted Types enforcement

Trong một browser hỗ trợ Trusted Types, test có thể:

1. Xác minh policy header/setting được bật.
2. Gọi một test-only code path thử gán plain untrusted string vào sink thuộc diện enforcement.
3. Xác minh hành động bị reject hoặc có violation theo browser/setting.
4. Xác minh app's approved sanitizer path vẫn render allowed rich content.
5. Kiểm tra browser không hỗ trợ Trusted Types vẫn được bảo vệ bởi output encoding/sanitization gốc.

Đừng tạo một test chỉ chạy trên Chromium rồi kết luận mọi browsers thực thi Trusted Types giống nhau. Quan trọng nhất là **không có raw HTML trust bypass trong app code**.

## 18. Browser observability: console, network và navigation

Một Canary test nên kiểm tra **kết quả có thể quan sát**, không chỉ nguồn HTML.

### 18.1. Console và page errors

`page.on("console")` và `page.on("pageerror")` có thể giúp tìm debug clues, nhưng:

- Console error có thể không xuất hiện dù XSS chạy.
- Một CSP violation có thể log ra console mà app vẫn hoạt động.
- Một third-party script có thể tạo console messages không liên quan.
- Không xem “console sạch” là XSS PASS.

Dùng console/page errors như **diagnostics**, không phải oracle chính.

### 18.2. Network requests

Nếu một component nhận untrusted external URL, test có thể dùng mock/test domain để xác minh browser **không gửi request ngoài allowlist**.

Trong Playwright, dùng `page.route`/`page.on("request")` hoặc browser context routing với local mock endpoints. Không dùng endpoint thật chứa cookies/PII và không cần thực hiện exfiltration để chứng minh browser có khả năng tạo request.

### 18.3. Navigation

Một link nguy hiểm có thể không chạy khi chỉ render, mà chỉ khi user click. Test:

- Kiểm tra parsed `href` trước click.
- Nếu cần click, dùng dummy link trong test sandbox.
- Xác minh navigation target sau click thuộc allowlist.
- Với `target="_blank"`, kiểm tra `rel="noopener noreferrer"` theo chính sách UX/browser.
- Với form `action`, kiểm tra destination và CSRF/authorization riêng.

### 18.4. Phải tránh overclaim từ một sentinel

Một marker `window.__xssCanary` chỉ quan sát **đúng trường hợp marker đó chạy**. Có thể các payload khác, event khác hoặc timing khác không được đo. Vì vậy kết hợp:

- Structural DOM tests.
- Browser-based behavior tests.
- Static sink/code reviews.
- Sanitizer regression corpus.
- CSP/Trusted Types checks.
- Tests của các business workflows quan trọng.

## 19. Stored, delayed và multi-role XSS output tests

Một stored XSS regression có thể cần hai API/users:

```mermaid
flowchart TD
    A["Test user gửi comment fixture"] --> B["API validates + DB stores"]
    B --> C["Product page renders"]
    B --> D["Admin moderation view renders"]
    B --> E["Notification/email preview renders"]
    C --> F["Plaintext/rich-text output assertions"]
    D --> F
    E --> F
```

### 19.1. User-facing view và admin view đều phải an toàn

Đội phát triển thường test public comment page mà quên moderation dashboard. Vì dashboard hiển thị **dữ liệu từ user**, nó vẫn là untrusted data dù chỉ admin truy cập.

Với dashboard có quyền cao, ưu tiên test input:
- Tên sản phẩm.
- Nội dung bình luận/báo cáo vi phạm.
- Filename, support ticket subject.
- Customer name, external API error string.
- Rich-text evidence previews.

### 19.2. Test workflow chuẩn

1. Tạo **test tenant** và các account role giới hạn.
2. Gửi fixture qua API/UI bình thường.
3. Xác minh dữ liệu được lưu theo schema/format policy.
4. Đăng nhập bằng user/customer role và kiểm tra output.
5. Đăng nhập bằng moderator/admin role ở browser context riêng.
6. Kiểm tra HTML/text/URL policy cho từng view.
7. Trigger lazy render, tooltip/modal, navigation, sorting/search.
8. Dọn fixture, test account và test data đúng policy.

### 19.3. Các đường dữ liệu cập nhật bất đồng bộ

- WebSocket message có thể đưa text vào live DOM.
- Push notification có thể chứa HTML-like strings.
- Background job có thể tạo report/preview từ stored data.
- CDN cache có thể phục vụ HTML đã render cũ.
- SSR/hydration có thể parse state khác client.

Không chỉ kiểm tra form submit response nếu nội dung được render lại theo thời gian.

### 19.4. Tính quyết định và cleanup

Các test dùng DB thật ở staging cần **fixture ID duy nhất**, data isolation, seeded roles, cleanup và race-safe selectors. Nếu assertions thất bại vì test chưa load dữ liệu, kết quả phải là test failure/inconclusive, không “PASS vì script không chạy”.


## 20. Case study 1: bình luận sản phẩm tạo XSS trong dashboard quản trị

### 20.1. Bối cảnh

Một ứng dụng cho phép khách hàng gửi bình luận dạng **plaintext**. Backend dùng SQL parameterized INSERT nên không có SQL injection ở bước lưu. Trang sản phẩm dùng React interpolation bình thường, nhưng dashboard quản trị dùng một thư viện table/tooltip cũ để hiển thị raw HTML:

```js
// KHÔNG NÊN: backend-stored comment vẫn là untrusted data.
tooltip.innerHTML = selectedComment.body;
```

Vấn đề không nằm ở INSERT an toàn, mà là **output sink khác** diễn giải data như HTML.

### 20.2. Test case theo chuỗi

Input fixture vô hại:

```text
Tôi học <b data-test="markup">HTML</b> & bảo mật.
```

Mục tiêu của sản phẩm: **plaintext comment**. Kỳ vọng:

| Điểm | Assert |
|---|---|
| Submit | Dữ liệu được chấp nhận theo schema |
| Storage | Text gốc hoặc normalization theo contract được giữ |
| Public comment | Text chính xác; không có `b[data-test]` element |
| Admin table | Text chính xác; không có `b[data-test]` element |
| Admin tooltip | Khi hover/open, text chính xác; không có `b[data-test]` element |
| JSON API | Serializer tạo JSON hợp lệ, không biến data thành HTML |
| Browser | Canary không thực thi; CSP không phải lý do duy nhất PASS |
| Authorization | Chỉ role được phép mới mở admin view |

**Điểm bắt lỗi:** nếu admin tooltip dùng `innerHTML`, structural assertion sẽ thấy `<b>` element. Đây là một regression đáng sửa ngay cả khi fixture chưa chứa executable script.

### 20.3. Sửa đúng

```js
// Plaintext tooltip:
tooltip.textContent = selectedComment.body;
```

Nếu thư viện table yêu cầu formatter trả HTML string, ưu tiên API formatter/DOM element an toàn hoặc dùng template escaping theo đúng contract. Không copy raw user input vào formatter chỉ vì API cho phép trả HTML.

### 20.4. Test Playwright cho đường admin

```ts
test("admin tooltip treats customer comment as plain text",
  async ({ adminPage }) => {
    const raw = '<b data-fixture="admin">Xin chào</b>';

    // Fixture được tạo trước trong test DB/tenant bằng API nội bộ.
    await adminPage.goto("/sandbox/admin/comments");

    const row = adminPage.getByTestId("comment-row-fixture");
    await row.hover();

    const tooltip = adminPage.getByTestId("comment-tooltip");
    await expect(tooltip).toHaveText(raw);
    await expect(
      tooltip.locator('b[data-fixture="admin"]')
    ).toHaveCount(0);
  }
);
```

`adminPage` là một **test fixture giả định** chứa session admin trong staging/test tenant, không có sẵn trong Playwright mặc định. Muốn triển khai phải định nghĩa fixture setup, authn, test data seeding và cleanup.

### 20.5. Phòng vệ thêm

- Content rendering policies chung cho user/admin UI.
- Không đánh dấu DB field là “trusted HTML” chỉ vì backend đã validate hoặc dùng SQL bind.
- Static analysis/code review các raw HTML sinks.
- CSP và Trusted Types như defense-in-depth.
- Regression tests riêng cho tooltip, modal, lazy table rows và admin-only components.

## 21. Case study 2: dữ liệu SSR JSON làm sai HTML document structure

### 21.1. Bối cảnh

Một server-rendered page nhúng state:

```html
<script>
window.__INITIAL_STATE__ = {"displayName":"USER_VALUE"};
</script>
```

Một programmer dùng `JSON.stringify(state)` rồi nối trực tiếp vào HTML. Nếu input có sequence `</script>`, HTML parser có thể kết thúc script tag sớm; JSON parse/JS string escaping **không tự ngăn HTML script termination**.

### 21.2. Oracle cần ba lớp

1. **Server response HTML:** state được HTML-safe serialize cho script embedding hoặc dùng cách chuyển dữ liệu không qua inline script.
2. **Parsed DOM:** không xuất hiện element/attribute do input tạo ngoài expected UI.
3. **Hydration:** client đọc đúng giá trị text, không tạo DOM nodes mới từ raw state.

### 21.3. Hướng khắc phục

- Tốt hơn: fetch JSON từ endpoint riêng, render qua text APIs.
- Nếu cần SSR state inline: dùng serializer HTML-safe được framework khuyến nghị; test `<`/`</script>` và Unicode escapes.
- Không render state bằng raw template concatenation.
- Không đọc state rồi `innerHTML` từ JSON response.
- Dùng CSP với nonce/hash theo thiết kế nếu có inline script, không coi nó là sanitizer.

### 21.4. Regression test

Test phải xác nhận **marker hiện trong text** và **không thành DOM structure** ở cả lần SSR và sau hydration. Nên chạy test từ URL direct load và client navigation; dùng browser thực và kiểm tra console/page errors chỉ như diagnostics.

### 21.5. Không nhầm các loại encoding

| Biện pháp | Có giải quyết vấn đề nào? |
|---|---|
| JSON escaping quote/backslash | Bảo vệ JSON string syntax |
| HTML-safe JSON serialization | Bảo vệ HTML/script embedding boundary |
| DOM `textContent` | Giữ state value là text khi render |
| HTML attribute escaping | Bảo vệ dữ liệu trong HTML quoted attribute |
| URL query serializer | Bảo vệ value trong URL query |
| CSP | Hạn chế một số thực thi, không sửa markup injection |

Một đường dữ liệu có thể cần **nhiều bước đúng ngữ cảnh**; không có “escape tất cả” vạn năng.

## 22. Ma trận kiểm thử toàn diện theo source và output sink

Một ma trận giúp đảm bảo không bỏ quên context và stage. Bảng dưới đây mô tả **expectations**, không phải kết quả tests đã chạy.

| Nhóm | Input/test scenario | Kỳ vọng |
|---|---|---|
| HTML text | `Hello <b>world</b>` | Literal text, không có `b` do user tạo |
| HTML entities | `&lt;script&gt;` | Giữ đúng text theo input, không double-decode thành tag |
| Ampersand | `A & B` | Hiển thị dấu `&` đúng, không corrupt |
| Quotes | `O'Connor "Demo"` | Text/attribute value đúng, không thoát attribute |
| Script marker | `<script>...canary...</script>` | Không tạo executable script node từ plaintext |
| Event handler marker | `<img ... onerror=canary>` | Không có image/handler từ plaintext |
| DOM textContent | Text có markup-like string | Không parse markup |
| DOM innerHTML | User text qua raw HTML sink | Test bắt lỗi hoặc reject code path |
| DOM outerHTML | Raw user text ở sink | Không được dùng nếu là plaintext |
| insertAdjacentHTML | Raw user text | Không tạo element ngoài policy |
| document.write | Untrusted string | Không đi vào parser source |
| Attribute quote | `" onclick=...`-like text | Không tạo attribute `onclick` |
| Single quote | `'` trong single-quoted attribute | Attribute encode/DOM value đúng |
| HTML data attr | Unicode + quotes | Value sau parse đúng |
| URL query | `a&b?c#d` | Một query value, không thêm key/fragment |
| URL href scheme | `javascript:...` | Từ chối trong external HTTPS-only link policy |
| URL userinfo | `https://good@bad` | Validate parsed hostname, không raw prefix |
| URL target blank | External link | `rel` và destination policy đúng |
| Form action | User target URL | Không cho gửi form đến đích ngoài policy |
| CSS theme | Input ngoài enum | Reject, không ghép CSS source |
| CSS resource URL | URL không approved | Không phát network request trái policy |
| JS literal quotes | Quote/backslash trong user data | JS/HTML-safe serialize |
| Script close | `</script>` in SSR state | Không đóng script block bất ngờ |
| HTML JSON state | Unicode/emoji/query chars | Hydration giữ đúng semantic data |
| JSON API | HTML-looking string | Đúng JSON Content-Type/serializer |
| JSON-to-DOM | API error message | Render text, không `innerHTML` |
| Markdown bold | `**Hello**` | Formatting đúng nếu feature cho phép |
| Markdown raw HTML | Raw HTML trong Markdown | Sanitized/disabled theo policy |
| Rich HTML allowed | `<strong>Text</strong>` | `strong` giữ trong allowlist |
| Rich HTML script | `<script>...` | Script bị loại, không execute |
| Rich HTML event attr | `onclick` hoặc `onerror` | Attr bị loại theo sanitizer |
| Rich HTML bad URL | `javascript:...` | Không có href nguy hiểm |
| Rich HTML malformed | Nested/malformed HTML | Browser DOM vẫn chỉ allowlisted |
| SVG inline | `<svg>...` | Theo policy; không tạo event/scriptable nodes |
| MathML | Foreign namespace markup | Theo policy; không bypass sanitizer |
| SVG upload preview | Image resource vs inline DOM | Đúng sandbox/Content-Type/policy |
| Stored comment | Submit→DB→reload | Text vẫn inert |
| Admin dashboard | User input→admin view | Không biến data thành executable markup |
| CMS title | External CMS content→meta tag | Attribute-safe |
| Tooltip | Lazy component hover | Text/attrs không biến thành handler |
| Modal | Data chỉ render khi mở | Safe after interaction |
| Virtualized list | Item chỉ render khi scroll | Safe after mount |
| WebSocket data | Async push→DOM | Text-safe post-update |
| postMessage data | Cross-origin message→DOM | Origin/schema validation và safe render |
| SSR hydration | Server HTML→client rerender | Không có raw HTML sink sau hydration |
| SPA navigation | Client route parameter→component | Text/URL-safe |
| Browser back/forward | Cached DOM state restore | Same output policy |
| Unicode/emoji | `Đà Nẵng 👩‍💻` | Content fidelity theo contract |
| Combining marks | `e\u0301` | Text normalization contract, không mất dấu |
| Long text | Very long untrusted string | Size/render quotas, không resource exhaustion |
| CSP active | Output tag/attribute injection attempt | Structural assertions vẫn phát hiện bad DOM |
| CSP report-only | Same fixture | Không coi report-only là prevention |
| Trusted Types | Raw assignment to gated sink | Blocked trên browser hỗ trợ |
| Trusted HTML path | Sanitized rich HTML | Allowed formatting vẫn render |
| External resource request | Unsafe URL attribute | Không có external navigation/request |
| Time-delayed handler | Image load/error/hover/click | Test kích hoạt event hoặc assert không handler |
| Browser variations | Chromium/Firefox/WebKit | Kết quả phù hợp support matrix |
| No render | Component không mount | Test **INCONCLUSIVE/FAIL**, không PASS âm tính |
| WAF/input rejected | Payload không đến output | Không coi là output encoding PASS |
| Security regression | Sanitizer/framework upgrade | Golden fixtures và e2e PASS |

### 22.1. Định nghĩa kết quả PASS/FAIL/INCONCLUSIVE

**PASS** khi test đã đưa dữ liệu đến sink, positive assertions đạt và các negative/behavioral assertions liên quan đạt.

**FAIL** khi dữ liệu trở thành cấu trúc DOM không được phép, event handler được tạo, URL/capability ngoài policy xuất hiện hoặc dữ liệu hợp lệ bị mất không có lý do.

**INCONCLUSIVE** khi test không đến đúng sink, environment không thực thi JavaScript, sanitizer/fixture khác hợp đồng hoặc browser không hỗ trợ API cần test mà không có fallback. Không tự coi INCONCLUSIVE là PASS.

### 22.2. Không cần ấn định mọi output phải giống raw bytes

HTML source có thể dùng entities, JSON có thể dùng `\u` escapes, URL query dùng percent encoding. Test **semantic value sau đúng parser** phải khớp dữ liệu gốc/contract. Với signed payloads/byte-level protocols, raw byte equality lại là một yêu cầu riêng.

### 22.3. Negative tests phải giữ positive control

Khi test canary không chạy, hãy có test bình thường xác minh:

- Page thực load script/application.
- Component thực render fixture.
- Click/hover event expected vẫn chạy khi thiết kế cho phép.
- Browser test environment không chặn **toàn bộ JavaScript** ngoài ý định.
- Request/DB setup hoàn thành.

Nếu page bị crash và không render, “canary không chạy” không phải PASS.


## 23. Tích hợp XSS output tests vào CI và vòng phát triển

### 23.1. Một test pyramid thực dụng

| Tầng | Loại kiểm thử | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Static/code review | Tìm raw HTML sinks, unsafe template escapes | Phát hiện đường nguy hiểm chưa có fixture | Không chứng minh runtime execution |
| Unit | HTML/attribute/URL serializer, sanitizer policy | Nhanh, dễ xác định regression | Thiếu browser parsing và app integration |
| Component | React/Vue/Angular render test | Kiểm tra DOM shape trong phạm vi component | DOM emulator có thể khác browser thật |
| Integration | HTTP template response, API/DB persistence | Kiểm tra transformations/server config | Không luôn kích hoạt dynamic DOM |
| Browser E2E | Playwright Chromium/Firefox/WebKit | Quan sát HTML parser, events, hydration, navigation | Chậm, phụ thuộc môi trường và setup |
| Production monitoring | CSP reports, client-side telemetry đã bảo vệ quyền riêng tư | Có visibility trên traffic thực | Không thay proactive tests, có blind spots |

**Khuyến nghị:** giữ nhiều unit/component tests chạy thường xuyên, cùng một tập E2E rủi ro cao trong CI; chạy matrix sâu hơn theo release/upgrade. Không phụ thuộc duy nhất một scanner hoặc một Playwright script.

### 23.2. Test coverage theo path, không chỉ số file

Một dashboard coverage hữu ích đo:

- Tỷ lệ output surfaces có owner và xác định context.
- Tỷ lệ HTML parsing sinks được review/test.
- Tỷ lệ rich-text renderers có sanitizer policy + regression suite.
- Tỷ lệ privileged admin views có stored-input tests.
- Tỷ lệ SSR state embedding paths có script-termination tests.
- Browser/OS/runtime matrix đang được hỗ trợ.
- Số bug XSS regressions theo route/component.
- Số tests **inconclusive/flaky** và thời gian khắc phục.

“100 tests PASS” không nói rõ liệu những sink rủi ro nhất đã được kiểm tra hay chưa.

### 23.3. CI setup mẫu

Một pipeline test có thể:

```text
1. Typecheck/lint/static sink rules
2. Unit tests: serializers and sanitizer
3. Component tests: plaintext and rich text
4. Integration tests: API + test DB
5. Browser E2E: route/role/hydration matrix
6. Artifacts: sanitized traces/screenshots/reports
7. Security gate: no critical output regression
```

Không nên tự động tải dữ liệu khách hàng thật vào CI để tái hiện XSS. Dùng synthetic fixtures, isolated test tenant, fake secrets và per-run cleanup.

### 23.4. Test failures không được “bỏ qua cho xanh CI”

Khi một test security fail:

1. Xác định test có đến đúng output sink không.
2. Reproduce bằng fixture đã định.
3. Chụp DOM subtree và browser trace **đã redacted**.
4. Phân biệt markup injection, code execution và data corruption.
5. Xác định owner và scope impact.
6. Sửa sink/serializer/sanitizer/root cause.
7. Thêm regression fixture nếu cần.
8. Re-run neighboring contexts và supported browsers.

Không đơn giản sửa test expected thành `innerHTML` output mới để làm xanh build mà không có change review.

### 23.5. Quản lý fixtures, payload và test data

- Mọi marker nên là **vô hại**, ví dụ tạo một local boolean canary, không đọc cookie/secret.
- Không gửi payload test đến domain bên ngoài.
- Không viết browser automation xâm nhập tenant khác hoặc production dashboard.
- Có test case IDs, feature ownership và policy version.
- Giới hạn kích thước để test không gây DoS/CI hangs.
- Bảo vệ video/trace/artifacts vì chúng có thể vô tình chứa session cookies hoặc PII nếu môi trường không được cô lập.
- Vệ sinh test accounts/data sau khi chạy.

### 23.6. Mutation testing có ích nhưng phải có kiểm soát

Một phép thử chất lượng suite là **cố ý thay safe output API bằng unsafe API** trong một **nhánh test/fixture cô lập**, xem suite có FAIL không. Không đưa insecure mutation vào production code hoặc deploy test fixture ra public endpoints.

Ví dụ trong local test harness:

```text
Variant A: target.textContent = input
Expected: PASS plaintext output tests

Variant B: target.innerHTML = input
Expected: structural assertion FAIL
```

Nếu cả A và B đều PASS, test oracle còn yếu, chẳng hạn chỉ assert text có mặt mà không kiểm tra DOM structure.

### 23.7. Không dùng lịch quét thay cho test theo change

Mỗi lần code thay đổi output sink, sanitizer, template, router, SSR serializer, CSP hoặc framework version, cần chạy kiểm thử liên quan. Một đợt security scan cuối quý có thể không phát hiện regression ngay sau deploy.

## 24. Sai lầm thường gặp khi viết XSS output test

### 24.1. “Không chứa literal `<script>`” là an toàn

Sai. XSS có nhiều contexts, event handlers, URLs, DOM sinks và transformations khác. Test phải xác minh DOM/capability policy thay vì chỉ tìm một substring.

### 24.2. Chặn ký tự `<` ở input là cách duy nhất

Sai. Nó làm hỏng văn bản hợp lệ về HTML/security education, đồng thời không bao phủ JavaScript/URL/attribute contexts. **Output encoding** đúng sink và input schema có mục tiêu riêng.

### 24.3. Dùng `innerHTML` rồi chỉ assert text

Sai. `element.textContent` có thể vẫn bằng chuỗi mong muốn dù input đã tạo HTML element; với rich text có thể có formatting hợp lệ, nhưng plaintext field cần assert **không có nodes/attrs được tạo từ input**.

### 24.4. Canary không chạy nên output an toàn

Chưa đủ. Script có thể bị CSP chặn, event chưa xảy ra, component chưa render, network chưa load hoặc test environment không chạy JS. Kết hợp positive/render assertions và DOM structural checks.

### 24.5. Không cần browser thật vì JSDOM test xanh

Không đủ. Browser parsing, event handling, CSP, SVG namespaces, hydration và navigation có thể khác DOM emulator. Dùng E2E trên browser engines được hỗ trợ cho những sink rủi ro.

### 24.6. Autoescaping framework bảo vệ mọi ngữ cảnh

Không. Framework text interpolation có thể an toàn trong text node, nhưng escape hatches/raw HTML, full URLs, script embedding và CSS cần controls riêng.

### 24.7. Sanitize ở input là đủ cho mọi output

Sai. Rich HTML sanitizer bảo vệ một HTML policy/context; dữ liệu có thể đi vào URL/JS/CSS/SQL sau đó. Dùng **context-specific protection tại mỗi sink**.

### 24.8. “Trong database đã được tham số hóa” nghĩa là không XSS

Sai. SQL parameterization ngăn SQL source injection, nhưng stored data vẫn có thể tạo XSS khi render bởi admin tooltip hoặc email HTML.

### 24.9. Một stored page PASS thì mọi page PASS

Sai. Cùng field có thể được render bằng React interpolation ở một view và `innerHTML` ở view khác. Inventory mọi nơi hiển thị, ưu tiên privileged views.

### 24.10. Snapshot diff là bằng chứng đủ

Không. Snapshot có thể so HTML source nhưng không thấy event handler chạy muộn, URL navigation hoặc post-hydration DOM mutation. Dùng behavioral and structural assertions.

### 24.11. Reject mọi HTML-looking text là PASS

Không đúng nếu field cho phép plaintext với `<` và `>`. Test phải kiểm tra **data fidelity** và không thực thi, không yêu cầu mất data để an toàn.

### 24.12. CSP Report-Only đã chặn XSS

Sai. Report-only quan sát policy violations, không thực hiện blocking tương đương enforcing CSP. CSP active cũng không thay output encoding.

### 24.13. Trusted Types tự làm sanitizer

Sai. Trusted Types có thể enforce một value class tại DOM sink, nhưng **policy tạo TrustedHTML** vẫn phải sanitize đúng. Một policy trả raw string là bypass ngữ nghĩa.

### 24.14. URL encoding ngăn mọi dangerous link

Sai. `encodeURIComponent` hữu ích cho một URL component, nhưng raw full URL có thể có `javascript:`, `data:` hoặc host ngoài policy. Dùng URL parser và scheme/host checks.

### 24.15. “Có XSS payload trong comment” chắc chắn là attacker

Không nhất thiết. Người dùng có thể đang giảng dạy, viết tài liệu kỹ thuật hoặc báo cáo bug. Security decision nên dựa context và hành vi, không gán nhãn động cơ từ text.

### 24.16. Chỉ test HTML response mà không test client DOM

Sai với DOM-based XSS và hydration; browser có thể xây HTML từ `location`, `postMessage`, API response hoặc stored state sau khi page load.

### 24.17. Cứ xóa nội dung lạ là bảo mật

Xóa Unicode/emoji/dấu nháy/HTML-like text không thay các trust boundaries. Nó có thể tạo data loss hoặc search mismatch. Validator chỉ nên từ chối những gì business schema không cho.

### 24.18. Không test navigation hoặc user interactions

Một injected event handler có thể chỉ chạy sau hover, click, focus, image load/error hoặc modal open. Cần trigger workflow hợp lý hoặc assert không hề có handler/node khi contract đòi plaintext.

### 24.19. Không cô lập test tenant và secrets

Chạy canary trên production với data thật làm tăng rủi ro, khó cleanup và có thể gây ảnh hưởng. Dùng sandbox/fixtures vô hại, có quyền và giới hạn rõ.

### 24.20. Quên false negatives do CSP hoặc invalid fixture

Khi fixture không được chấp nhận, canary không chạy không nói gì về escaping. Một test suite chất lượng phải báo rõ **test setup failure/inconclusive** thay vì tự xem là PASS.


## 25. Bài tập tự đánh giá có đáp án

### Bài A — HTML markup trong bình luận plaintext

Một user nhập:

```text
Tôi đang học <b>HTML</b> và bảo mật.
```

**Câu hỏi:** output test nên xem HTML tag là độc hại và xóa nó không?

**Đáp án:** Nếu field là **plaintext**, phải hiển thị dấu `<b>`/`</b>` như text, không tạo `<b>` node. Không tự xóa nội dung học thuật hợp lệ. Dùng `textContent`/template autoescape và assertions cả text lẫn DOM shape.

### Bài B — Dữ liệu SQL-safe nhưng dashboard XSS

Bình luận đã được INSERT bằng prepared statement; dashboard sau đó dùng `innerHTML`.

**Đáp án:** SQL injection defense không giải quyết XSS output sink. Cần sửa dashboard dùng text API hoặc HTML sanitizer nếu rich text được phép, rồi test đường stored-data→admin render.

### Bài C — Canary không chạy vì CSP

Một `<img onerror=...>` attribute đã xuất hiện trong DOM nhưng CSP chặn handler. Test chỉ assert `window.__xssCanary` không true.

**Đáp án:** **Không đủ.** Plaintext output invariant đã bị vi phạm vì element/handler được tạo. Structural assertion phải FAIL ngay cả khi CSP ngăn một bước thực thi.

### Bài D — Render bằng DOM `textContent`

```js
element.textContent = '<b data-test="x">Hi</b>';
```

**Câu hỏi:** kỳ vọng DOM là gì?

**Đáp án:** Text literal chứa chuỗi `<b...>`; không có `b[data-test=x]` element. Test positive text fidelity và negative element count.

### Bài E — React interpolation vs raw HTML

```tsx
<p>{userName}</p>
```

so với:

```tsx
<div dangerouslySetInnerHTML={{ __html: userName }} />
```

**Đáp án:** Interpolation thông thường render text; escape hatch dùng HTML parser. Với plaintext không nên dùng raw HTML. Nếu rich HTML thì sanitizer và policy tests bắt buộc.

### Bài F — HTML attribute chứa quote

User-provided product title là `O'Connor "Demo"` được xuất trong `title`.

**Đáp án:** Dùng attribute-safe template escaping hoặc DOM property. Browser test xác minh actual `title` value, không có attributes mới do quote tạo.

### Bài G — Query string có dấu `&`

`userSearch = "a&role=admin"` được nối vào `/search?q=`.

**Đáp án:** Dùng `URLSearchParams.set("q", userSearch)` để giữ nó thành một query value; backend vẫn kiểm tra keys, schema và authorization. Đây là URL structure safety, không trực tiếp là mọi XSS sink.

### Bài H — `href` có `javascript:`

Một link text được HTML escaped, nhưng `href` do user cung cấp có scheme `javascript:`.

**Đáp án:** HTML escaping không phải URL scheme validation. Chỉ chấp nhận schemes/destinations theo business policy và dùng safe attribute rendering.

### Bài I — JSON inside HTML script

SSR nhúng raw `JSON.stringify(data)` vào `<script>`, dữ liệu có `</script>`.

**Đáp án:** JSON-safe string chưa đủ với HTML parser. Dùng HTML-safe JSON serialization hoặc JSON endpoint riêng; test response HTML và browser DOM sau hydration.

### Bài J — Markdown rich text

Ứng dụng cho `**bold**` nhưng không cho raw HTML scripts.

**Đáp án:** Test positive `strong` formatting, negative disallowed tags/event handlers/dangerous href. Dùng maintained sanitizer, không regex xóa `script`.

### Bài K — SVG trong rich text

Sanitizer cho HTML nhưng không xác định chính sách đối với inline SVG/MathML.

**Đáp án:** Phải quyết định rõ allow/deny namespaces; test malformed/foreign-content parsing và browser DOM. Không suy HTML tag policy tự bao phủ toàn bộ.

### Bài L — Stored XSS qua admin tooltip

User submits harmless markup fixture; public page dùng text API, admin tooltip dùng raw HTML.

**Đáp án:** Đây là lý do inventory mọi nơi dữ liệu được render. Test đa vai trò và trigger tooltip; sửa admin sink, không chỉ public view.

### Bài M — DOM-based XSS từ query

Browser lấy `location.search` rồi gán vào `innerHTML`. HTTP response ban đầu không chứa query text.

**Đáp án:** Server response string test có thể không phát hiện. Cần Playwright/browser navigation test, DOM structure và behavior assertions.

### Bài N — Playwright chỉ kiểm tra absence

Test assert `page.locator("script").toHaveCount(0)` nhưng component target chưa mount.

**Đáp án:** **INCONCLUSIVE/FAIL**, không PASS. Phải positive assert dữ liệu xuất đúng sink. Không có script do không có component không chứng minh defense.

### Bài O — Test tắt JavaScript

Một test runner load page khi `javaScriptEnabled=false`, rồi assert canary chưa chạy.

**Đáp án:** Không thể dùng để chứng minh ngăn JavaScript execution trên browser thực. Cần test browser có JS hoạt động, positive control và structural checks.

### Bài P — Sanitizer function PASS nhưng view dùng raw input

`const safe = sanitize(raw)` được gọi, nhưng `innerHTML = raw`.

**Đáp án:** Test sanitizer unit PASS không đủ. E2E phải xác minh **sink cuối** nhận đúng sanitized output. Nên tập trung rendering API và enforce trust boundary.

### Bài Q — CSP Report-Only

Policy header là `Content-Security-Policy-Report-Only`.

**Đáp án:** Không có hiệu lực chặn như enforcing CSP. Test có thể đo reports, nhưng output encoding/sanitizer vẫn phải PASS và runtime behavior không được dựa vào report-only.

### Bài R — Trusted Types policy “cho qua”

Trusted Types policy được tạo nhưng callback trả nguyên raw HTML string.

**Đáp án:** Enforcement không làm value magically safe; policy implementation phải sanitize/trust có cơ sở. Test raw sink rejection và approved sanitizer path riêng.

### Bài S — Browser matrix

Chromium test PASS, WebKit chưa chạy.

**Đáp án:** Chỉ kết luận PASS trên phiên bản Chromium đã test. Với sản phẩm hỗ trợ WebKit/Safari, thêm browser coverage hoặc báo giới hạn kiểm thử rõ ràng.

### Bài T — Text có Unicode

Fixture chứa `Đà Nẵng 👩‍💻 & <b>code</b>`, app xóa toàn bộ ký tự ngoài ASCII trước render.

**Đáp án:** Bị lỗi **data fidelity**. Injection prevention phải giữ Unicode hợp lệ theo field contract và encode theo output sink, không “sanitize” bằng xóa chữ/dấu.

### Bài U — Không có console error

Page không có page errors/console warnings dù HTML injection tồn tại.

**Đáp án:** Console silence không chứng minh an toàn. Cần test DOM shape, URL schemes, event behavior, hydration và CSP riêng.

### Bài V — Kết quả khi input bị reject trước render

Một fixture XSS-looking bị API trả 422 vì field giới hạn độ dài, không có DOM target.

**Đáp án:** Không được tính output encoding PASS cho đường đó. Dùng fixture nằm trong schema và chứng minh nó thực sự được output, hoặc ghi rõ **not exercised/inconclusive**.

### Bài W — Mutation test

Test PASS cả khi component dùng `textContent` và khi đổi sang `innerHTML`.

**Đáp án:** Oracle thiếu structural/behavior checks. Thêm assert không có tag/attribute mới và positive control. Chỉ thực hiện mutation trong fixture/nhánh test cô lập.

### Bài X — Download URL và HTML link

Một filename chứa dấu `#` và `&` được đưa vào link download.

**Đáp án:** Validate opaque file ID/route, dùng URL component serializer để giữ filename/data đúng chỗ, gắn qua HTML attribute/DOM API và kiểm tra quyền tải file. URL encoding không thay path traversal protection hoặc object-level authorization.

## 26. Checklist code review và kiểm thử XSS output

### Source-to-sink inventory

- [ ] Mỗi user-controlled/external data field có danh sách output sinks quan trọng.
- [ ] Phân biệt reflected, stored, DOM-based và second-order rendering paths.
- [ ] Public views, admin/moderation/support dashboards, tooltips, modals, notifications được xét.
- [ ] Dữ liệu trong DB/webhook/CMS/queue không tự được coi trusted chỉ vì đã lưu.
- [ ] Từng sink có contract plaintext, URL, JS, CSS hay sanitized rich HTML rõ.
- [ ] Owner và test ID được gắn với output surfaces rủi ro.
- [ ] Không trộn input validation với output encoding trong security acceptance criteria.

### HTML text và attribute

- [ ] Plaintext dùng HTML text escaping hoặc DOM `textContent`/safe framework interpolation.
- [ ] Quotes/ampersands/angle brackets/Unicode được round-trip theo contract.
- [ ] HTML attributes được escape theo quote context hoặc gán bằng DOM properties.
- [ ] Không có `on*` attributes do user content tạo.
- [ ] Không ghép raw user string vào inline `onclick`/`onerror`.
- [ ] Không có raw `innerHTML`/`outerHTML`/`insertAdjacentHTML` từ untrusted plaintext.
- [ ] Khi dùng raw HTML APIs, provenance của sanitized/trusted content được review và test.
- [ ] Assertions kiểm tra both text presence và absence of unexpected DOM nodes.

### URL, script, CSS, rich content

- [ ] URL query values được serialize bằng URL-aware API, không ghép raw strings.
- [ ] Full destination URLs được parse và áp scheme/host/port policy theo feature.
- [ ] `javascript:`/unapproved `data:` schemes không được gắn vào link sinks.
- [ ] SSR/inline JSON có HTML-safe script embedding hoặc JSON endpoint riêng.
- [ ] Không lấy JSON serializer làm substitute cho HTML-safe script data.
- [ ] CSS values dùng typed/allowlisted inputs, không concat raw stylesheet source.
- [ ] Markdown/HTML rich content đi qua sanitizer policy được version hóa.
- [ ] Rich text tests giữ formatting hợp lệ và loại executable tags/attrs/URLs.
- [ ] SVG/MathML/foreign-content handling có allow/deny policy và browser tests.
- [ ] CSP được kiểm tra như defense-in-depth, không thay output escaping.
- [ ] Trusted Types enforcement/policies được test trên browsers hỗ trợ, không dùng trust-bypass policy.

### Test oracle và framework behavior

- [ ] Test positive rằng untrusted input thực đến đúng output sink/component.
- [ ] Test negative DOM shape/attributes/href và observable execution.
- [ ] Canary markers là vô hại, trong app/test tenant do đội phát triển kiểm soát.
- [ ] Test không dựa duy nhất vào “không có `<script>`” hoặc “không console error”.
- [ ] Events liên quan click/hover/load/focus được kiểm tra khi có khả năng kích hoạt.
- [ ] Test dữ liệu sau SSR, hydration, rerender, lazy mount và SPA navigation.
- [ ] Unit renderer tests, component tests, integration và browser E2E được kết hợp.
- [ ] Test framework escape hatches (React raw HTML, Vue `v-html`, Angular trust bypass, template `safe`).
- [ ] Browser matrix theo sản phẩm có version/support được ghi rõ.
- [ ] CSP/Trusted Types có regression tests nhưng không che output injection còn tồn tại.
- [ ] Test setup failures/no-render/unsupported browser được đánh dấu INCONCLUSIVE/FAIL, không PASS.

### Stored data, security và vận hành

- [ ] Stored user input được test ở public và privileged views.
- [ ] DB/test tenant/roles được cô lập, data cleanup và authn/authz hợp lệ.
- [ ] Test không lấy production secrets/cookies/PII làm fixtures.
- [ ] Network/navigation tests chỉ dùng local/mocked approved destinations.
- [ ] Traces/screenshots/video/artifacts được redacted/giới hạn quyền truy cập.
- [ ] Sanitizer/framework/browser upgrades chạy regression suite.
- [ ] CI security failures có owner, triage, evidence và root-cause fix.
- [ ] Có kiểm thử tính bảo toàn Unicode/text, không chỉ absence of execution.
- [ ] Không dùng WAF, CSP report-only hoặc browser default behavior để thay source-to-sink protections.
- [ ] Không tuyên bố “XSS-free” chỉ từ một payload, một tool scan hoặc một browser test.

## 27. Quy trình thực hành XSS output test trong 7 bước

1. **Lập inventory** các nguồn untrusted data và nơi chúng được render. Phân loại plaintext, HTML attribute, URL, JS, CSS và rich content.
2. **Xác định expected contract.** Plaintext phải hiển thị literal text; rich HTML giữ allowlisted formatting; URL chỉ trỏ destination được duyệt.
3. **Chọn fixtures phù hợp context** với Unicode, quotes, delimiters, HTML-like markers và canary vô hại, không gây network exfiltration.
4. **Viết tests nhiều tầng:** unit serializer, template integration, component DOM, browser E2E và stored-data/multi-role workflow.
5. **Thiết kế oracle mạnh:** xác nhận text xuất đúng; không có DOM/script/handler/URL ngoài policy; test những event và hydration stages có liên quan.
6. **Sửa root cause:** output encoding đúng sink, safe DOM APIs, sanitizer có policy, URL validation, CSP/Trusted Types defense-in-depth; không xóa nội dung hợp lệ để test PASS.
7. **Đưa vào CI và bảo trì:** lưu test IDs/owner, browser matrix, policy version; run lại khi đổi rendering/sanitizer/framework, theo dõi inconclusive và flakiness.

```mermaid
flowchart TD
    A["Source-to-sink inventory"] --> B["Context contract"]
    B --> C["Benign/unicode fixtures"]
    C --> D["Unit + integration"]
    D --> E["Browser DOM/behavior tests"]
    E --> F{"Oracle PASS?"}
    F -->|"No"| G["Investigate sink and fix"]
    G --> D
    F -->|"Yes"| H["CI gate + regression coverage"]
```

## Ghi nhớ

**XSS output test không phải cuộc thi tìm payload lọc được bao nhiêu ký tự.** Nó là kiểm thử xem dữ liệu không tin cậy đi qua output pipeline có **giữ vai trò dữ liệu** hay vô tình trở thành HTML/JavaScript/CSS/URL/DOM structure có thể thực thi. Một string chứa `<b>` có thể hoàn toàn hợp lệ trong bình luận plaintext; lỗi là khi browser tạo `<b>` node trái hợp đồng.

Điều quan trọng nhất là **đúng ngữ cảnh**: HTML text và attribute có quy tắc escaping khác nhau; URL query encoding không thay scheme policy; JSON serialization không tự bảo vệ HTML script embedding; rich HTML cần sanitizer allowlist và browser verification; framework autoescaping không bao phủ escape hatches. CSP và Trusted Types bổ sung phòng vệ nhưng không thay những ranh giới này.

Để kết luận đáng tin, luôn có **positive assertions** rằng dữ liệu thực sự được render và **negative/behavioral assertions** rằng không có element/handler/navigation/code execution ngoài policy. Kết hợp unit tests, component tests, HTTP integration, browser E2E, stored-data multi-role workflows và kiểm thử SSR/hydration. Một canary chưa chạy khi page chưa mount hoặc CSP chặn script không đủ chứng minh output đã encode đúng.

**Bất biến cuối cùng:** ở mỗi output sink, dữ liệu từ request, database, CMS, webhook hay bất kỳ nguồn chưa tin cậy nào đều phải được serialize theo **đúng ngôn ngữ/ngữ cảnh đích**, giữ nguyên nội dung hợp lệ theo contract, và không được biến thành cú pháp thực thi hoặc thao tác trái quyền khi trình duyệt parse, render hoặc tương tác.












