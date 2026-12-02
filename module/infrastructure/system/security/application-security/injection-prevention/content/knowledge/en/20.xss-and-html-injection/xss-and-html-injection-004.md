# HTML context encoding: mã hóa đầu ra đúng ngữ cảnh để ngăn XSS và HTML injection

## 1. HTML context encoding là gì?

**HTML context encoding** là cách biểu diễn dữ liệu không tin cậy bằng những ký tự/chuỗi an toàn cho **vị trí cụ thể trong tài liệu HTML**, nhằm ngăn trình duyệt hiểu dữ liệu đó như thẻ, thuộc tính hoặc cú pháp có hiệu lực ngoài ý định.

Ví dụ, ứng dụng muốn hiển thị đúng dòng chữ `<b>Thử nghiệm</b>` do một người dùng nhập. Nếu đưa trực tiếp vào HTML text, trình duyệt có thể tạo thẻ `<b>`. Nếu mã hóa theo ngữ cảnh HTML text, đầu ra chứa `&lt;b&gt;Thử nghiệm&lt;/b&gt;` và trình duyệt hiển thị chuỗi ký tự gốc như văn bản, **không tạo thẻ mới**.

Trong chương **XSS và HTML injection** của mô-đun **Injection Prevention**, HTML context encoding là một nguyên tắc phòng vệ thiết yếu. XSS (*Cross-Site Scripting*) xảy ra khi dữ liệu không tin cậy đi vào ngữ cảnh mà trình duyệt có thể diễn giải thành mã/cú pháp chủ động; HTML injection có thể làm thay đổi cấu trúc tài liệu, giao diện và hành vi, không nhất thiết lúc nào cũng thực thi JavaScript.

Cùng với SQL/NoSQL, OS command, LDAP, XPath, template và prompt injection, bài toán chung là **không để dữ liệu bị diễn giải như chỉ dẫn**. Nhưng các hệ thống dùng những grammar khác nhau: SQL parameterization, LDAP filter escaping và HTML text encoding **không thể thay thế lẫn nhau**.

### Học xong bài này, bạn cần làm được gì?

1. Xác định đúng *output context* trước khi chọn phương pháp encoding.
2. Phân biệt HTML text, quoted attribute, URL attribute, JavaScript, CSS và các vùng HTML không nên chèn dữ liệu tùy ý.
3. Dùng template autoescaping, DOM `textContent` và những API phù hợp thay vì nối raw HTML.
4. Hiểu tại sao HTML escaping **không tự đảm bảo an toàn** cho `href`, inline event handler, `script`, `style` hoặc HTML do người dùng soạn.
5. Phân biệt output encoding, input validation, URL allowlist và HTML sanitization.
6. Viết kiểm thử xác nhận dữ liệu được hiển thị mà không tạo DOM node/hành vi ngoài ý định.

## 2. Điểm quyết định là dữ liệu đi vào đâu

Không có một phép `escape(input)` tổng quát dùng đúng cho mọi chỗ trong HTML. Một chuỗi hiển thị bình thường ở HTML text có thể nguy hiểm nếu được chèn vào **thuộc tính sự kiện**, URL hoặc JavaScript source.

```mermaid
flowchart TD
    A["Input từ client / DB / API ngoài"] --> B["Xác định ngữ cảnh xuất"]
    B --> C{"HTML sink"}
    C -->|"HTML text"| D["HTML text encoding / textContent"]
    C -->|"Quoted attribute"| E["HTML attribute encoding + tên attr cố định"]
    C -->|"href / src URL"| F["Validate scheme/host/path + encode theo URL và HTML"]
    C -->|"JavaScript / CSS / event handler"| G["Đổi thiết kế: dùng API dữ liệu, tránh raw source"]
    C -->|"Rich HTML được phép"| H["Sanitizer HTML đã kiểm định + policy"]
    D --> I["Trình duyệt parse/render"]
    E --> I
    F --> I
    G --> I
    H --> I
```

| Vị trí sử dụng input | Ví dụ minh họa | Phòng vệ ưu tiên |
| --- | --- | --- |
| **HTML text node** | `<p>GIÁ_TRỊ</p>` | HTML text encoding; DOM `textContent` |
| **Thuộc tính được quote** | `<input value="GIÁ_TRỊ">` | Giữ tên thuộc tính cố định; autoescape/HTML attribute encoding; quote đầy đủ |
| **Thuộc tính không quote** | `<input value=GIÁ_TRỊ>` | **Không dùng kiểu này** với input không tin cậy; chuyển sang quoted attribute |
| **URL attribute** | `<a href="GIÁ_TRỊ">` | Cho phép scheme/host/path theo policy, URL component encoding, rồi HTML attribute encoding |
| **Inline event handler** | `<button onclick="GIÁ_TRỊ">` | **Không đặt dữ liệu vào code**; dùng `addEventListener` |
| **Script block** | `<script>const x = GIÁ_TRỊ</script>` | Tránh chèn vào JS source; truyền dữ liệu bằng JSON đã serialize an toàn hoặc DOM data |
| **CSS/style** | `<div style="GIÁ_TRỊ">` | Cho phép property/value theo policy; dùng CSSOM hoặc class định sẵn |
| **Tên tag/attribute** | `<GIÁ_TRỊ>`, `<div GIÁ_TRỊ="x">` | Không lấy identifier raw từ client; chọn từ enum/registry |
| **HTML comment** | `<!-- GIÁ_TRỊ -->` | Không đặt untrusted text vào comment; delimiter có thể làm đổi cấu trúc |
| **Rich HTML** | Nội dung bài viết cho phép thẻ | Sanitizer chuyên dụng với allowlist tag/attribute/URL và giới hạn tài nguyên |

Lưu ý: nhiều *template engine* mặc định escape được HTML text và quoted attribute, nhưng mức bảo vệ còn phụ thuộc engine, cấu hình, sink cuối và có bật bypass như `safe` hay không. Không giả định một thư viện có thể tự nhận diện và bảo vệ **mọi ngữ cảnh lồng nhau**.

## 3. Mã hóa trong HTML text context

### 3.1. Những ký tự đặc biệt

Khi dựng HTML source có một **text node**, các ký tự đáng chú ý gồm:

| Dữ liệu gốc | Dạng entity HTML thường gặp | Ý nghĩa |
| --- | --- | --- |
| `&` | `&amp;` | Bắt đầu character reference trong HTML |
| `<` | `&lt;` | Có thể bắt đầu markup/tag |
| `>` | `&gt;` | Đóng cấu trúc markup; thường encode cùng `<` |
| `"` | `&quot;` | Quan trọng trong double-quoted attribute |
| `'` | `&#x27;` hoặc `&#39;` | Quan trọng trong single-quoted attribute |

Trong **HTML text thuần**, mã hóa `&` và `<` là trọng tâm để ngăn parser tạo markup; nhiều bộ encoder đáng tin còn mã hóa thêm `>`, dấu nháy để dùng chính sách nhất quán. Không nên tự suy ra một thuật toán cho những sink khác từ bảng này.

Ví dụ dữ liệu:

```text
Dữ liệu do người dùng nhập:
Tom & Jerry <b>QA</b>

Kết quả được chèn an toàn vào HTML text:
<p>Tom &amp; Jerry &lt;b&gt;QA&lt;/b&gt;</p>

Trình duyệt hiển thị:
Tom & Jerry <b>QA</b>

Phần <b> chỉ là chữ, không trở thành phần tử HTML.
```

**Thời điểm encode:** khi đưa dữ liệu tới **output sink** cụ thể. Thông thường hãy lưu giá trị gốc (hoặc dạng chuẩn hóa đã quy định theo nghiệp vụ) trong database, không lưu sẵn HTML entities vì dữ liệu có thể còn cần sử dụng ở JSON, email plain text, SQL, LDAP hay các ngữ cảnh khác.

### 3.2. Ví dụ JavaScript minh họa HTML text escaping

Trong ứng dụng có template engine, **ưu tiên autoescape của engine**. Hàm sau chỉ minh họa cơ chế trên một chuỗi text khi buộc phải sinh một mẩu HTML text; không phải sanitizer HTML và không phải encoder tổng quát:

```js
function escapeHtmlText(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#x27;",
  };

  return String(value).replace(/[&<>"']/g, (ch) => entities[ch]);
}

const raw = 'Tom & Jerry <b>QA</b>';
const html = "<p>" + escapeHtmlText(raw) + "</p>";
// <p>Tom &amp; Jerry &lt;b&gt;QA&lt;/b&gt;</p>
```

**Giới hạn:** hàm này dành cho **phần văn bản của HTML**. Không dùng nó để bảo vệ JavaScript, CSS, raw URL, tên tag, tên thuộc tính, event handler hoặc HTML rich text. Hàm `String(value)` trong ví dụ mang mục đích trình diễn; API thực tế nên validate kiểu `string` trước khi render, không tự ép một object bất kỳ thành text.

Không thay `escapeHtmlText` bằng `encodeURIComponent`; URL percent-encoding không xử lý grammar của HTML parser. Cũng không dùng `JSON.stringify` như một HTML encoder.

## 4. Quoted HTML attribute context

Khi dữ liệu nằm trong một thuộc tính:

```html
<input type="text" value="TÊN_NGƯỜI_DÙNG">
```

Ứng dụng cần giữ **tên thuộc tính** và dấu quote thuộc về code, còn **giá trị** được mã hóa theo ngữ cảnh thuộc tính. Với double-quoted attribute, dấu `"` cần được escape để không đóng thuộc tính; dấu `&` cũng phải escape để tránh tạo HTML entity ngoài ý định. Một HTML encoder phổ biến sẽ encode `<`, `>`, `"` và `'` khi xuất từ chuỗi không tin cậy.

Ví dụ:

```text
Giá trị đầu vào:
Alice "QA" & Bob

HTML source với value được encode:
<input type="text" value="Alice &quot;QA&quot; &amp; Bob">

Giá trị thuộc tính mà DOM đọc được:
Alice "QA" & Bob
```

Đây là sự khác biệt quan trọng: **HTML source được encode** để parser không hiểu nhầm ranh giới cú pháp; sau khi parse, giá trị trong DOM trở lại dạng text gốc mà ứng dụng muốn dùng.

### Vì sao tránh unquoted attribute?

```html
<!-- KHÔNG AN TOÀN nếu value do user kiểm soát -->
<input value=UNTRUSTED>

<!-- Cách đặt cấu trúc phù hợp hơn -->
<input value="ENCODED_VALUE">
```

Trong unquoted attribute, khoảng trắng và các ký tự như `=`, `>`, `'`, `"` hoặc backtick có thể ảnh hưởng đến cách parser phân tách. Không nên cố tạo một hàm “escape đủ cho mọi thuộc tính không quote”. **Chuyển sang quoted attribute** và để template engine xử lý đúng vị trí value.

### Attribute name và value có chính sách khác nhau

Một chuỗi hoàn toàn hợp lệ về HTML vẫn có thể nguy hiểm nếu caller được chọn **tên thuộc tính**:

```text
Không an toàn:
  client gửi attributeName = "onclick"
  server tự ghép <div attributeName="...">

An toàn hơn:
  server định nghĩa đúng thuộc tính "title" hoặc "aria-label"
  client chỉ gửi giá trị text đã validate
```

Không nhận raw `tagName`, `attributeName`, `eventName`, `data-*` key hay helper cú pháp rồi coi chúng là text cần escape. Với tag/attribute động, chọn từ một tập identifier **do server quy định** và kiểm tra quyền nghiệp vụ.

## 5. URL attribute: HTML escaping không kiểm tra URL

Giả sử template được cấu trúc đúng:

```html
<a href="USER_SUPPLIED_URL">Xem chi tiết</a>
```

Ngay cả khi giá trị được **HTML attribute-encode**, trình duyệt vẫn diễn giải kết quả như một **URL**. Một chuỗi bắt đầu bằng một scheme không được phép có thể không làm vỡ thuộc tính nhưng vẫn không phù hợp với chính sách an toàn. Chỉ encode dấu `"` và `&` không quyết định scheme, host hoặc quyền truy cập.

### 5.1. Chọn cấu trúc URL do ứng dụng kiểm soát

Nếu đường dẫn được tạo từ một ID nghiệp vụ, không cần nhận URL raw:

```ts
function orderDetailPath(rawId: unknown): string {
  if (typeof rawId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(rawId)) {
    throw new Error("INVALID_ORDER_ID");
  }

  // Không chứa URL scheme, host, dấu / hoặc dấu chấm từ client.
  return "/orders/" + encodeURIComponent(rawId);
}
```

Sau đó chuyển `orderDetailPath(id)` vào **thuộc tính `href` đã quote** bằng template autoescape hoặc DOM API. Kiểm tra quyền xem order ID đó ở backend vẫn là bước bắt buộc; URL đúng cú pháp không tự đồng nghĩa đã được phân quyền.

### 5.2. Khi buộc phải nhận một URL đầy đủ

Hãy parse URL bằng API chuẩn, rồi áp chính sách **scheme + host + credential + redirect**. Ví dụ nếu nghiệp vụ chỉ chấp nhận link HTTPS đúng một host:

```ts
function validatedHelpUrl(raw: unknown): string {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      url.hostname !== "help.example.org" ||
      url.username !== "" ||
      url.password !== "" ||
      url.port !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}
```

Lưu ý về chính sách:

- `new URL(raw)` có thể throw nếu chuỗi không hợp lệ; gọi trong lớp validation và ánh xạ thành lỗi input phù hợp.
- Check chính xác `url.hostname`, không dùng `endsWith("example.org")` mơ hồ, không tin vào text gần giống hostname.
- Khi chính sách yêu cầu cùng origin, so sánh **`url.origin`** với origin đã cấu hình và kiểm tra redirect thực tế nếu có server-side fetch.
- Các URL rút gọn, redirect/open redirect hoặc domain hợp lệ bị chiếm quyền vẫn có rủi ro ngoài XSS; xét thêm hành vi click/fetch và threat model.
- **Sau** URL validation, nếu URL được đưa vào HTML source, vẫn cần HTML attribute encoding. URL validation **không thay** HTML encoding.
- `encodeURIComponent` chỉ dùng cho **thành phần** URL như path segment/query parameter, không coi là cách “sanitize” một URL hoàn chỉnh.
- Với các giá trị không cần link tùy ý, cách an toàn nhất vẫn là tự tạo link từ route/ID đã kiểm tra.

Thuộc tính `src`, `srcset`, `formaction` và các thuộc tính chứa URL có parser/semantics riêng. Đừng giả định tất cả dùng cùng chính sách với `href`; hãy hạn chế danh sách thuộc tính và kiểu tài nguyên theo nhu cầu thực sự.

## 6. JavaScript context: tránh đặt dữ liệu vào script source

### 6.1. HTML encoding không phải JavaScript encoding

Đây là một anti-pattern:

```html
<!-- KHÔNG AN TOÀN với tên đến từ user -->
<script>
  const displayName = 'UNTRUSTED';
</script>
```

Trình duyệt xử lý nội dung `script` theo quy tắc đặc biệt của HTML parser và JavaScript parser. **HTML entity encoding không tự biến dữ liệu thành một JavaScript string literal an toàn.** Đồng thời, một chuỗi chứa chuỗi đóng `</script>` trong HTML source có thể khiến parser kết thúc phần tử `script` trước khi JavaScript engine bắt đầu chạy, kể cả nếu lập trình viên nghĩ rằng chuỗi đang nằm trong dấu nháy JavaScript.

Không viết:

```js
// KHÔNG AN TOÀN: userName được nối vào JavaScript source.
const source = "const displayName = '" + userName + "';";
```

Nối input vào JavaScript, CSS hoặc script template không giải quyết được bằng một hàm HTML escaping dùng ở text context.

### 6.2. Dùng DOM data thay vì inline script

Nếu JavaScript cần biết tên hiển thị, hãy render tên như dữ liệu trong HTML text hoặc `data-*` attribute đã quote/encode, rồi dùng API DOM đọc giá trị:

```html
<div id="profile" data-display-name="GIÁ_TRỊ_ĐÃ_HTML_ATTRIBUTE_ENCODE"></div>
```

```js
const profile = document.getElementById("profile");
const name = profile.dataset.displayName;

const textNode = document.createElement("span");
textNode.textContent = name;
profile.appendChild(textNode);
```

Lưu ý: chuỗi `data-display-name` **không được** dùng trực tiếp như một URL, CSS, SQL, selector hay JS source ở bước tiếp theo. Nó chỉ được bảo vệ đúng **ngữ cảnh HTML attribute** ở thời điểm browser parse. Mỗi sink mới lại có hợp đồng riêng.

### 6.3. JSON data island khi cần truyền dữ liệu có cấu trúc

Với dữ liệu phức tạp, có thể đưa JSON vào phần tử chuyên chứa dữ liệu và parse ở JavaScript. Quan trọng là **serialize JSON** và **bảo vệ ranh giới HTML script element**; chỉ gọi `JSON.stringify` không tự đảm bảo chống chuỗi `</script>` trong HTML source.

Ví dụ khái niệm ở phía server (Node.js):

```js
// data được kiểm tra schema và chỉ gồm các trường được phép.
const jsonText = JSON.stringify(data)
  .replace(/</g, "\\u003c");

// Chỉ dùng jsonText trong một phần tử script type application/json
// có cấu trúc thẻ do server dựng; không nối raw object thành JS code.
```

Markup được dựng bởi template trusted:

```html
<script id="page-data" type="application/json">JSON_TEXT_DA_DUOC_XU_LY</script>
```

Ở browser:

```js
const rawJson = document.getElementById("page-data").textContent;
const pageData = JSON.parse(rawJson);
```

`\u003c` ở **JSON đầu ra** là escape Unicode biểu diễn ký tự `<`; trong **mã nguồn JavaScript** cần viết chuỗi thay thế thành `"\\u003c"` để tạo đúng ký tự backslash ở JSON. Nhờ đó giá trị JSON trong HTML source không còn chứa ký tự `<` có thể bắt đầu chuỗi đóng tag. Đây là **một kỹ thuật cụ thể cho JSON trong HTML script data element**, không phải encoder JavaScript/HTML phổ quát. Trong thực tế, ưu tiên helper serialize-into-HTML đã kiểm chứng của framework, và kiểm thử với các giá trị chứa `</script>`, `<`, `&`, ký tự Unicode và dữ liệu nhiều dòng.

**Không lấy output JSON rồi đưa vào `eval`, `new Function` hoặc `innerHTML`.** `JSON.parse` phân tích dữ liệu JSON; `eval` diễn giải JavaScript code.

## 7. CSS context và những vùng HTML nên tránh hẳn

### 7.1. CSS là một ngôn ngữ riêng

Ví dụ:

```html
<!-- KHÔNG AN TOÀN nếu rawStyle do user quyết định -->
<div style="RAW_STYLE">Nội dung</div>
```

Ngay cả khi dấu nháy đã được HTML-encode, browser vẫn phân tích **CSS grammar** trong thuộc tính `style`. Nếu caller chỉ cần chọn màu, đừng cho họ nhập một đoạn CSS; dùng **enum** hoặc danh sách màu đã kiểm soát.

```js
const COLOR_BY_KIND = {
  info: "royalblue",
  warning: "darkorange",
  success: "seagreen",
};

function setBadgeKind(badge, rawKind) {
  if (!Object.hasOwn(COLOR_BY_KIND, rawKind)) {
    throw new Error("INVALID_KIND");
  }

  badge.style.color = COLOR_BY_KIND[rawKind];
}
```

Đây là cách giữ quyền quyết định **CSS value** trong code. Nếu sản phẩm cần màu tùy chỉnh, validate đúng kiểu giá trị (ví dụ chỉ một mã màu hex đúng mẫu), không nhận một CSS declaration hoặc `url(...)` tùy ý rồi đặt vào style.

### 7.2. Những vị trí không nên nhét dữ liệu raw

- **Tên tag hoặc tên thuộc tính:** dùng phần tử/thuộc tính được chọn từ allowlist; không tạo markup tên tùy ý.
- **HTML comment:** chuỗi dấu kết thúc comment có thể thay đổi cấu trúc; không dùng comment làm kênh cất input.
- **`<style>`, `<script>`:** các vùng raw text có parser riêng; không dùng HTML text encoding thay cho quy tắc CSS/JS.
- **Event attributes như `onclick`, `onload`:** chính giá trị thuộc tính là code trong một số ngữ cảnh; HTML encoding không biến code thành data.
- **`iframe srcdoc`:** nội dung được diễn giải như một tài liệu HTML khác; một giá trị được quote/HTML-encode không tự làm tài liệu đó an toàn.
- **SVG và MathML:** có cú pháp, liên kết và thuộc tính riêng; không coi bất kỳ chuỗi markup nào cũng là HTML text thông thường.

Nếu chỉ cần hiển thị văn bản, dùng `textContent` hoặc text binding của framework là lựa chọn đơn giản và ít rủi ro hơn nhiều so với dựng HTML source.

## 8. Lập trình ở trình duyệt: ưu tiên safe DOM APIs

### 8.1. `textContent` thay vì `innerHTML`

```js
const rawName = userProfile.displayName;

// Không an toàn nếu muốn hiển thị như văn bản.
document.querySelector("#name").innerHTML = rawName;

// An toàn hơn cho text node.
document.querySelector("#name").textContent = rawName;
```

`textContent` tạo nội dung text; browser không parse `rawName` thành HTML. Điều này không có nghĩa mọi assignment vào property đều an toàn: `location.href`, `iframe.src`, `element.style` và các thuộc tính hành vi vẫn cần validation theo semantics của từng sink.

### 8.2. Tạo element và property với tên cố định

```js
const label = document.createElement("label");
label.htmlFor = "display-name";
label.textContent = "Tên hiển thị";

const input = document.createElement("input");
input.id = "display-name";
input.type = "text";
input.value = userProfile.displayName;

const container = document.getElementById("form");
container.append(label, input);
```

Ở đây, các tag và tên property do code cố định, còn giá trị là data. Trình duyệt không cần parse một chuỗi HTML chứa tên từ user. Vẫn phải validate kích thước/kiểu dữ liệu ở boundary và xử lý quyền ở backend.

### 8.3. Sự kiện: dùng listener, không ghép handler attribute

```js
const button = document.getElementById("open-profile");

// Không lấy raw input để viết thành "onclick=..." trong HTML.
button.addEventListener("click", () => {
  // Đường dẫn được chọn từ route/ID đã validate.
  window.location.assign(orderDetailPath(verifiedOrderId));
});
```

`addEventListener` cho phép ứng dụng giữ callback là JavaScript do developer viết, thay vì biến một chuỗi đầu vào thành mã handler. Tuy nhiên, đích điều hướng vẫn phải thuộc phạm vi cho phép; chỉ dùng API listener **không tự kiểm tra URL**.

## 9. Template engine và framework autoescaping

### 9.1. Jinja2/Flask với template HTML cố định

Ví dụ Flask:

```python
from flask import Flask, render_template, request, abort

app = Flask(__name__)

@app.get("/profile")
def profile():
    name = request.args.get("name", "")
    if not (1 <= len(name) <= 80):
        abort(400)

    # Source template là file do server quản lý.
    return render_template("profile.html", display_name=name)
```

Template `templates/profile.html`:

```jinja2
<h1>{{ display_name }}</h1>
<input type="text" value="{{ display_name }}">
```

Khi dùng template `.html` trong cấu hình Flask thông thường, autoescaping được bật; dấu `<`/`&` và dấu quote trong dữ liệu được biến thành HTML entities tại lúc xuất. Trình duyệt nhận văn bản/giá trị thuộc tính, không nhận markup từ input.

Nhưng phải tránh:

```jinja2
{# KHÔNG AN TOÀN nếu display_name không tin cậy #}
<h1>{{ display_name | safe }}</h1>
```

Filter `safe` bỏ qua escaping cho giá trị ấy. Tương tự, không chèn dữ liệu vào template source rồi gọi `render_template_string` trên source đã ghép.

**Giới hạn:** template autoescape không tự xác nhận URL scheme trong `href`, không ngăn việc dùng dữ liệu ở `onclick` hoặc trong JavaScript raw source, và không cấp quyền đọc user profile khác. Có thể cần các API/context-specific helpers bổ sung.

### 9.2. React JSX và Vue template

Trong React, biểu thức text:

```tsx
function UserName({ name }: { name: string }) {
  return <span>{name}</span>;
}
```

Thông thường React render `name` như text, không parse thành markup HTML. Nhưng API như `dangerouslySetInnerHTML` là một **raw HTML sink** và không được dùng với dữ liệu chưa qua sanitizer thích hợp. Tương tự, Vue `{{ name }}` escape nội dung text theo framework, còn `v-html` render raw HTML và cần kiểm soát nguồn hoặc sanitization.

Không suy ra rằng mọi thư viện hoặc mọi cách render đều autoescape như nhau. Các cơ chế `unsafeHTML`, raw slots, helper `safe`, triple braces, template compilation runtime và DOM injection có thể vượt qua ranh giới data-vs-markup.

## 10. Khi sản phẩm thực sự cho phép người dùng nhập HTML

Đôi khi nghiệp vụ yêu cầu nội dung rich text có thẻ như `<strong>`, `<em>`, danh sách hoặc liên kết. Khi đó, **mã hóa mọi dấu `<`** sẽ khiến toàn bộ thẻ trở thành chữ, không đáp ứng yêu cầu.

Có hai hướng thiết kế:

1. **Lưu cấu trúc dữ liệu rich text có schema** (document model/AST của trình soạn thảo) rồi render bằng các element/attribute cho phép.
2. **Sanitize HTML** với thư viện chuyên dụng được cập nhật, theo allowlist tag/attribute/protocol và cơ chế parse DOM đúng chuẩn.

Ví dụ minh họa trong browser với sanitizer đáng tin:

```js
// Ví dụ: DOMPurify đã được cài đặt và cấu hình theo policy ứng dụng.
const cleanedHtml = DOMPurify.sanitize(userSuppliedHtml, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"],
});

richTextContainer.innerHTML = cleanedHtml;
```

**Đây không phải thay thế cho việc review policy**. Cần đảm bảo thư viện sanitizer được dùng đúng runtime và phiên bản cập nhật, các giao thức URL được kiểm soát, không ghép thêm text/raw HTML sau bước sanitize, không để parser/sanitizer bất đồng cách hiểu, và không đưa kết quả sạch vào một **sink ngữ nghĩa khác** như JavaScript hoặc CSS.

Nếu ứng dụng chỉ cần hiển thị lời bình luận dưới dạng text, **đừng dùng sanitizer để giữ HTML**, mà dùng text binding/`textContent`. Sanitization có mục tiêu khác output encoding: nó cho phép **một tập markup nhỏ** tồn tại trong nội dung.

### Phân biệt encoding và sanitization

| Bài toán | Công cụ phù hợp |
| --- | --- |
| Hiển thị văn bản nhập vào như chữ | Output encoding hoặc safe text API |
| Chèn dữ liệu vào quoted attribute | Attribute encoding + tên attribute cố định |
| Liên kết tùy chỉnh | URL validation/allowlist + attribute encoding |
| Chấp nhận HTML rich text có giới hạn | Parser/sanitizer HTML chuyên dụng + policy |
| Chạy HTML/JS/CSS do user viết | Không coi escaping là sandbox; cần thiết kế quyền và isolation riêng |

## 11. Phòng vệ chiều sâu: CSP, Trusted Types và kiểm soát dữ liệu

### 11.1. Content Security Policy (CSP)

**CSP** là chính sách gửi qua HTTP header để hạn chế những nguồn script/style và một số hành vi thực thi trên trang. Một CSP được thiết kế phù hợp (chẳng hạn dùng nonce/hash cho script được phê duyệt, tránh `unsafe-inline` không cần thiết, đặt `object-src 'none'` và `base-uri 'none'` theo nhu cầu) có thể **giảm tác động** của một số XSS.

Tuy nhiên, CSP **không thay thế encoding đúng ngữ cảnh**:

- HTML injection vẫn có thể thay đổi giao diện hoặc đưa người dùng đến hành vi sai dù script bị chặn.
- Một CSP quá rộng, có `unsafe-inline` hoặc nguồn script không đáng tin có thể không giảm được rủi ro như dự kiến.
- Một số DOM sink hoặc tính năng không nằm trong phạm vi chính sách script.
- Cần kiểm thử CSP trên chính các trình duyệt mục tiêu và theo dõi báo cáo vi phạm.

### 11.2. Trusted Types

Trên những trình duyệt hỗ trợ, **Trusted Types** kết hợp chính sách CSP như `require-trusted-types-for 'script'` có thể giúp kiểm soát một số DOM injection sinks nguy hiểm, buộc dữ liệu đi qua các policy chuyển đổi được ứng dụng chỉ định.

Trusted Types không tự làm sạch input và **không được hỗ trợ như nhau ở mọi browser**. Viết một policy trả lại nguyên input không tin cậy sẽ phá mục đích của cơ chế. Hãy xem đây là lớp hỗ trợ thực thi quy tắc dùng API an toàn, không phải một encoder toàn năng.

### 11.3. Validation, authorization và vòng đời dữ liệu

- **Input validation:** giới hạn kiểu, độ dài, tập ký tự khi nghiệp vụ cần, cấu trúc và nguồn gốc dữ liệu; không xem là thay thế output encoding.
- **Output encoding:** áp dụng tại đúng sink sau cùng, không áp cứng một dạng HTML vào database.
- **Authorization:** chỉ render thông tin mà caller có quyền xem; encode đúng không ngăn lộ PII từ record trái tenant.
- **Audit:** kiểm tra nơi dữ liệu từ request, database, log, markdown hoặc response LLM được ghép vào HTML/DOM.
- **Dependency security:** cập nhật framework/template engine/sanitizer, tắt cơ chế raw output không cần thiết.
- **Caching:** dữ liệu đã encode cho một ngữ cảnh có thể **không phù hợp cho ngữ cảnh khác**; tránh dùng lại biến “đã safe” ở nhiều sink.

## 12. Ma trận kiểm thử HTML context encoding

Kiểm thử trong môi trường cô lập, dùng dữ liệu thử không nhạy cảm. Mục đích là chứng minh **DOM được tạo đúng cấu trúc** và input không làm thay đổi hành vi, không chỉ so sánh một chuỗi HTML đã escape.

| Ca kiểm thử | Input/kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| HTML text đơn giản | `Alice & Bob` | Hiển thị đúng dấu `&`; HTML source mã hóa `&amp;` khi cần. |
| Thẻ giả trong text | `<strong>QA</strong>` | Hiển thị như chữ, không tạo node `strong` mới. |
| HTML tag không mong muốn | `<img src=x>` | Không xuất hiện element `img` do dữ liệu tạo. |
| Dấu quote trong thuộc tính | `Alice "QA"` | Không đóng `value="..."`; DOM value đúng văn bản. |
| Dấu nháy đơn | `O'Reilly` | An toàn trong single-quoted attribute nhờ attribute encoding hoặc dùng double-quoted template với autoescape. |
| Khoảng trắng/dấu bằng | `hello world=x` | Không tạo attribute mới; không dùng unquoted attribute. |
| HTML entity literal | `&lt;demo&gt;` | Khi render như text, hiển thị đúng các ký tự đầu vào, không bị double decode ngoài ý định. |
| URL scheme không cho phép | Một URL có scheme không nằm trong policy | Bị từ chối trước khi gán vào `href`. |
| Host giả gần giống | Host nhìn giống domain allowlist | So sánh URL parse chính xác, không substring matching. |
| Đường dẫn ID | `orderId` chứa slash hoặc `..` | Bị policy validate từ chối; không sinh route ngoài ý định. |
| Marker đóng script | Chuỗi `</script>` trong data | Không thoát script data island hoặc tạo DOM/script mới. |
| JS-looking string | `"; something(); //` làm text | Không được chèn vào JavaScript source. |
| CSS tùy ý | Giá trị `style` raw trong request | API từ chối; chỉ áp enum property/value được phép. |
| Event handler | Request yêu cầu attribute `onclick` | Không cho chọn tên attribute; không tạo inline handler. |
| `iframe srcdoc` | Caller gửi HTML document | Không truyền raw; cần policy riêng nếu chức năng thực sự dùng iframe. |
| Rich text hợp lệ | `<strong>OK</strong>` | Nếu rich text được phép, sanitizer chỉ giữ markup cho phép. |
| Rich text chứa attribute bị cấm | Thẻ có event attribute | Sanitizer loại bỏ attribute không được phép. |
| Second-order | Text đã lưu DB giống markup | Khi đọc lại vẫn được encode tại HTML sink. |
| Raw output helper | Template có `safe`/`v-html`/`innerHTML` | Review/test phát hiện chỗ bypass encoding. |
| Context khác nhau | Cùng input đi vào text, href, JS và CSS | Mỗi sink áp dụng policy riêng; không tái dùng HTML encoding như universal fix. |
| Tenant khác | Record đúng cấu trúc nhưng trái quyền | Authorization từ chối trước render. |
| Unicode/emoji | Chuỗi UTF-8, combining marks, emoji | Hiển thị đúng; không làm sai cấu trúc HTML hoặc gây lỗi encoding. |
| Input dài/biểu diễn lớn | Text vượt giới hạn | Có validation/quota và không gây resource exhaustion. |
| CSP/Trusted Types | Thử nghiệm trên browser mục tiêu | Policy hỗ trợ chặn sink ngoài ý định, không phá chức năng hợp lệ. |

### 12.1. Kiểm thử DOM thay vì chỉ so khớp HTML source

Trong trình duyệt test, bạn có thể khẳng định:

```js
const rawName = "<strong>QA</strong>";
const container = document.createElement("div");
container.textContent = rawName;

console.assert(container.textContent === rawName);
console.assert(container.querySelector("strong") === null);
```

Điều quan trọng là **DOM không xuất hiện node do input tạo**. Một unit test chỉ so sánh chuỗi `&lt;` có thể bỏ qua trường hợp dữ liệu đi vào attribute, URL hoặc bị decode/render lần hai.

### 12.2. Tích hợp và end-to-end

Ngoài unit test encoder/safe DOM API, nên kiểm tra:

1. Một request đến server với text thử → response HTML → browser parse → DOM tree không có phần tử/thuộc tính ngoài ý định.
2. Một giá trị text lưu trong database và lấy lại → được encode khi output, không cần giả định nó đã an toàn lúc lưu.
3. Template và framework không bật raw/safe helpers trên field không tin cậy.
4. Link có scheme/host không được phép bị từ chối **kể cả khi HTML attribute quoting đúng**.
5. Dữ liệu trong JSON script island không đóng tag sớm; parse lại đúng giá trị gốc bằng `JSON.parse`.
6. Sanitizer xử lý đúng URL, SVG/MathML, attribute và HTML parser theo policy thực.
7. Báo cáo CSP/Trusted Types không chứa lỗi chức năng hợp lệ hoặc lỗ hổng bypass đã biết.

## 13. Những hiểu lầm thường gặp

- **“Escape `<` là đủ cho mọi ngữ cảnh.”** Quoted attribute, URL, JavaScript và CSS có grammar khác nhau.
- **“HTML encoding giúp chặn URL nguy hiểm.”** URL được browser diễn giải sau khi parse attribute; cần kiểm tra scheme, host và mục đích link.
- **“`encodeURIComponent` là HTML encoding.”** Nó dành cho thành phần URL, không phải HTML parser.
- **“`JSON.stringify` có thể đặt thẳng vào mọi script tag.”** Khi JSON nằm trong HTML script element còn phải bảo vệ ranh giới HTML, như chuỗi đóng `</script>`.
- **“`innerHTML` và `textContent` như nhau nếu input nhìn vô hại.”** `innerHTML` parse markup; `textContent` xử lý text.
- **“Dữ liệu đã encode một lần thì dùng đâu cũng an toàn.”** Encoding theo context, và xử lý/giải mã ở bước sau có thể thay đổi ngữ cảnh.
- **“Có autoescape thì mọi attribute đều an toàn.”** Event handlers, URL scheme, script/style còn cần thiết kế/validation khác.
- **“HTML sanitizer nên dùng cho mọi text.”** Text thông thường phù hợp hơn với output encoding hoặc safe DOM API; sanitizer dành cho HTML được phép.
- **“Cho phép raw HTML nhưng tự xóa chuỗi `<script>` là đủ.”** Cần sanitizer parser-based theo allowlist và chính sách URL/attribute; blacklist string có nhiều đường bỏ sót.
- **“CSP thay thế output encoding.”** CSP chỉ phòng vệ chiều sâu và có giới hạn theo policy/browser.
- **“Có Trusted Types nghĩa là input tự sạch.”** Trusted Types cần policy chuyển đổi an toàn; không tự sanitize.
- **“Không có JavaScript thì HTML injection không đáng lo.”** Markup giả, link giả, form giả hoặc biến dạng giao diện vẫn có thể gây hậu quả.
- **“XSS chỉ xuất hiện ở HTTP input.”** Nội dung từ DB, queue, log, file, API khác hoặc LLM vẫn ít tin cậy khi được xuất ra.
- **“Dùng regex cấm thẻ là đủ.”** Browser parser có quy tắc phức tạp; encoding/sanitizer theo sink an toàn hơn.

## 14. Checklist code review: HTML context encoding

1. Mỗi chỗ đưa dữ liệu vào HTML có xác định rõ text, quoted attribute, URL, JavaScript, CSS, raw HTML hay DOM sink không?
2. Với HTML text, có dùng template autoescape hoặc `textContent` thay vì nối raw string vào `innerHTML` không?
3. Thuộc tính chứa dữ liệu có được quote và encode; tên attribute/tag có cố định hoặc allowlist không?
4. Có tránh inline event handler, `srcdoc`, tên tag/attribute do client chọn và raw script/style với input không tin cậy không?
5. Với `href`/`src`/`formaction`, có validate URL scheme/host/path phù hợp và encode HTML attribute sau khi tạo URL không?
6. Có tránh dùng `encodeURIComponent`, `JSON.stringify`, SQL escaping hoặc Unicode normalization để thay thế HTML context encoding không?
7. Nếu truyền data sang JavaScript, có dùng DOM data hoặc JSON serialization an toàn cho HTML script context thay vì nối JS source không?
8. Có sử dụng API DOM như `textContent`, `createTextNode`, `createElement` và property setter thích hợp thay vì tự dựng markup không?
9. Template engine autoescaping có được bật đúng cách; có kiểm tra các bypass như `safe`, `raw`, `v-html`, `dangerouslySetInnerHTML` và render lần hai không?
10. Khi cho phép rich HTML, sanitizer có dùng parser/allowlist chuyên dụng, cập nhật phiên bản và kiểm tra protocol/attribute/namespace không?
11. CSP và Trusted Types có được cấu hình phù hợp, kiểm thử theo browser và không được coi là thay thế output encoding không?
12. Dữ liệu từ database, cache, file, API đối tác, log hoặc LLM có được xem là untrusted tại output sink không?
13. Quyền đọc dữ liệu theo user/tenant có được kiểm tra trước khi render không?
14. Test có xác nhận DOM tree, attribute/URL semantics và dữ liệu second-order, không chỉ HTTP status hoặc chuỗi output hay không?
15. Có chính sách giới hạn input/output, error logging và không để HTML/diagnostics lộ secret hoặc nội dung riêng tư không?

**Nguyên tắc cốt lõi:** **encoding phải đúng ngữ cảnh mà browser sẽ phân tích dữ liệu**. HTML text nên được chèn bằng text binding/`textContent`; attribute phải quote và encode, URL phải được validate theo scheme/host, JavaScript/CSS nên tránh nội suy dữ liệu như source, còn rich HTML cần sanitizer chuyên dụng. Kết hợp authorization, template autoescape, safe DOM APIs, CSP/Trusted Types và kiểm thử DOM thực tế để ngăn XSS và HTML injection theo nhiều lớp.
