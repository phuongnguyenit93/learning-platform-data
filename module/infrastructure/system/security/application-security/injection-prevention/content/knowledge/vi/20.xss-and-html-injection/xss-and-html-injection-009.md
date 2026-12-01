# Output encoding sau validation

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **input validation** với **output encoding** và lý giải tại sao dữ liệu đã hợp lệ theo nghiệp vụ vẫn có thể tạo **Cross-Site Scripting (XSS)** hoặc **HTML injection** nếu đặt vào sai ngữ cảnh.
- Xây luồng xử lý **parse/decode có kiểm soát → normalize khi cần → validate schema/quyền → lưu giá trị dữ liệu → encode/serialize tại output sink**.
- Chọn cơ chế bảo vệ phù hợp cho **HTML text, HTML attribute, URL attribute, JavaScript, CSS và DOM API**; không dùng một hàm `escape` chung cho mọi parser.
- Phân biệt **output encoding cho text** với **HTML sanitization cho rich HTML** và **URL scheme/origin validation**.
- Dùng template autoescaping, DOM `textContent`, API thuộc tính an toàn, serializer và các biện pháp phòng vệ bổ sung như **Content Security Policy (CSP)** và **Trusted Types** đúng vai trò.
- Nhận diện lỗi **double encoding**, lưu HTML entities quá sớm, decode sau encoding, chuyển dữ liệu qua nhiều ngữ cảnh và stored/DOM-based XSS.
- Thiết kế unit test, integration test và checklist code review chứng minh dữ liệu hợp lệ **không trở thành cú pháp thực thi** ở sink cuối.

Bài nằm trong chương **XSS và HTML injection**, thuộc module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát các dạng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection). Với bài này, ranh giới cần bảo vệ là **giá trị dữ liệu → HTML/DOM/JavaScript/CSS/URL parser ở đầu ra**. SPECIAL_NOTE không có yêu cầu bổ sung.

## 1. Hai câu hỏi bảo mật khác nhau

Giả sử ứng dụng nhận tên hiển thị:

~~~text
Tên: <b>An</b>
~~~

Nếu hợp đồng cho phép mọi chuỗi Unicode có độ dài tối đa 80 ký tự và không chứa NUL, tên này **có thể hợp lệ về nghiệp vụ**. Tuy nhiên, khi in tên vào một trang HTML, dấu `<` và `>` có thể được trình duyệt xem như **cú pháp thẻ HTML** nếu ứng dụng đưa dữ liệu vào trang một cách không an toàn.

Hai câu hỏi cần trả lời độc lập:

1. **Validation:** Giá trị có đúng kiểu, định dạng, giới hạn, trạng thái và quyền của nghiệp vụ không?
2. **Output encoding:** Khi đưa giá trị vào ngôn ngữ đầu ra cụ thể, nó có còn là **data**, hay có thể trở thành cú pháp được trình duyệt/engine diễn giải?

Một giá trị có thể đạt bước 1 nhưng thất bại bước 2. Ngược lại, một giá trị được HTML-escape đúng vẫn có thể sai nghiệp vụ, chứa URL bị cấm hoặc tham chiếu tài nguyên ngoài quyền.

### Minh họa

~~~html
<!-- KHÔNG AN TOÀN nếu displayName bị nối như raw HTML -->
<div class="name"><b>An</b></div>
~~~

Nếu mục đích là **hiển thị chính xác tên người dùng**, kết quả mong muốn là text:

~~~html
<!-- Giá trị HTML text đã được encode -->
<div class="name">&lt;b&gt;An&lt;/b&gt;</div>
~~~

Trình duyệt sẽ hiển thị `<b>An</b>` như **chuỗi ký tự**, không tạo thẻ `b` mới. Đây là nhiệm vụ của **HTML text encoding** tại sink đầu ra.

## 2. Bản chất của XSS và HTML injection

**HTML injection** xảy ra khi nội dung không tin cậy được đưa vào HTML parser dưới dạng markup ngoài chủ đích. Hệ quả có thể là thay đổi bố cục, giả mạo nội dung, chèn form/link hoặc làm sai cấu trúc DOM.

**Cross-Site Scripting (XSS)** là nhóm vấn đề trong đó dữ liệu không đáng tin cuối cùng bị trình duyệt diễn giải thành script hoặc hành vi thực thi ngoài ý định trong ngữ cảnh của trang/origin.

Không phải mọi HTML injection đều tự động tạo JavaScript execution. Ngược lại, XSS có thể xảy ra mà không dùng một thẻ `script` trực tiếp, ví dụ khi dữ liệu đi vào event handler, URL scheme có thể thực thi, DOM API hoặc JavaScript string.

| Hiện tượng | Ví dụ về ranh giới sai | Tác động cần đánh giá |
| --- | --- | --- |
| HTML injection | Raw user text vào `innerHTML` | Markup/DOM bị thay đổi |
| Reflected XSS | Query parameter vào response HTML thiếu encoding | Input được phản chiếu trong trình duyệt |
| Stored XSS | Nội dung lưu trong DB sau đó được render raw | Ảnh hưởng người xem dữ liệu đã lưu |
| DOM-based XSS | Browser JS đưa `location.search` vào HTML sink | Lỗi xảy ra trong code client |
| Unsafe URL | `href` lấy từ input chỉ qua HTML-escape | Scheme có thể nguy hiểm hoặc điều hướng ngoài chính sách |
| Unsafe JavaScript context | Input được nối vào source script | Dữ liệu trở thành một phần cú pháp JavaScript |

**Tính chất cốt lõi:** Output encoding phải giải quyết **parser đích**. Chỉ kiểm tra “có dấu `<` không?” không đủ để nhận diện mọi đường XSS.

## 3. Pipeline đúng: validate trước, encode khi xuất

~~~mermaid
flowchart TD
    U["HTTP / JSON / DB / file / API / AI"] --> P["Parse & decode theo giao thức"]
    P --> N["Normalize có chủ đích"]
    N --> V["Validate kiểu, schema, range, business rules"]
    A["Principal đã xác thực"] --> Z["Authorization theo resource/field"]
    V --> Z
    Z --> D["Dữ liệu nghiệp vụ đã kiểm soát"]
    D --> S["Lưu/đọc dữ liệu, không coi là HTML code"]
    S --> C{"Output sink là gì?"}
    C -->|"HTML text"| H["HTML text escape / autoescape"]
    C -->|"HTML attribute"| AT["Quoted attribute + attr encoding"]
    C -->|"URL"| URL["URL policy + URL API + HTML attribute encode"]
    C -->|"JavaScript"| JS["Serializer an toàn hoặc tránh inline script"]
    C -->|"DOM"| DOM["textContent / safe DOM APIs"]
    C -->|"Rich HTML"| SAN["Sanitizer theo policy"]
~~~

Quy trình gợi ý:

1. **Parse và decode đúng một lần theo giao thức.** URL query parser, JSON parser hoặc form parser đã có trách nhiệm decode tương ứng.
2. **Chuẩn hóa nếu hợp đồng yêu cầu.** Ví dụ Unicode NFC cho tên người dùng; phải nhất quán giữa validation, storage và lookup.
3. **Validate dữ liệu.** Kiểu, độ dài, enum, giá trị số, URL policy, cấu trúc object; từ chối trường lạ theo schema khi thích hợp.
4. **Authorization.** Kiểm tra chủ thể có quyền đọc/sửa dữ liệu hay tài nguyên không.
5. **Giữ dữ liệu ở dạng dữ liệu.** Không lưu chuỗi HTML entity như dạng chuẩn duy nhất của tên người dùng.
6. **Khi xuất**, xác định parser/ngữ cảnh cuối cùng, dùng encoder hoặc API phù hợp.
7. **Kiểm thử hành vi trình duyệt** và các biến thể lưu trữ/đầu ra, không chỉ so sánh một chuỗi encode.

**Không nên hiểu “sau validation” là “escape HTML một lần ngay khi nhận request rồi dùng mãi mãi”.** Cùng một giá trị có thể được dùng trong HTML text, HTML attribute, JSON response, log hoặc URL; mỗi đầu ra cần cách biểu diễn riêng.

## 4. Validation làm được gì và không làm được gì?

Validation trả lời câu hỏi về **hợp đồng dữ liệu**.

Ví dụ một tên hiển thị:

~~~js
function validateDisplayName(input) {
  if (typeof input !== "string") {
    throw new Error("displayName must be a string");
  }

  const normalized = input.normalize("NFC");
  const length = [...normalized].length; // tính theo Unicode code points

  if (length < 1 || length > 80 ||
      /[\u0000-\u001f\u007f]/u.test(normalized)) {
    throw new Error("Invalid displayName");
  }

  return normalized;
}
~~~

Chính sách mẫu chấp nhận những ký tự như `<`, `>`, `&`, `"`, `'` nếu chúng không vi phạm hợp đồng tên hiển thị. Đó có thể là lựa chọn đúng cho ứng dụng hiển thị nội dung kỹ thuật hoặc tên có ký tự đặc biệt.

Điểm cần lưu ý:

- `[...normalized].length` đếm code points chứ không phải số grapheme clusters mà người dùng nhìn thấy; production có thể cần bộ đếm grapheme và giới hạn bytes.
- Chỉ normalize khi nghiệp vụ có quy tắc rõ. Unicode normalization có thể làm thay đổi kết quả so sánh/định danh.
- Nếu một trường là email, ID, enum hoặc số, áp **validation phù hợp với trường đó**; không cố dùng một regex “chống XSS” chung.
- Nếu trường **không được phép** chứa markup theo chính sách sản phẩm, có thể từ chối markup, nhưng điều đó **không thay thế output encoding** tại sink.

**Validation không hiểu thay trình duyệt.** Một chuỗi lọt qua regex vẫn có thể nguy hiểm nếu sau đó được nối vào URL attribute, JavaScript source hoặc HTML parser.

## 5. Output encoding là gì?

**Output encoding** chuyển các ký tự có ý nghĩa cú pháp trong **ngữ cảnh đầu ra** sang biểu diễn mà parser hiểu là **dữ liệu literal**.

Ở HTML text context, những ký tự thường cần xử lý là:

| Ký tự dữ liệu | Biểu diễn HTML phổ biến | Vì sao |
| --- | --- | --- |
| `&` | `&amp;` | Bắt đầu character reference |
| `<` | `&lt;` | Có thể bắt đầu thẻ hoặc markup |
| `>` | `&gt;` | Giữ biểu diễn nhất quán |
| `"` | `&quot;` | Cần thiết trong thuộc tính double-quoted; nhiều encoder xử lý cả ở text |
| `'` | `&#39;` | Cần thiết trong thuộc tính single-quoted; nhiều encoder xử lý cả ở text |

Khi render một câu:

~~~text
Data:     5 < 8 & "An"
Encoded:  5 &lt; 8 &amp; &quot;An&quot;
Display:  5 < 8 & "An"
~~~

Người dùng vẫn **nhìn thấy dữ liệu gốc**; trình duyệt không phân tích dấu nhỏ hơn như thẻ HTML mới.

**Mấu chốt:** Encoded output không nhất thiết phải giống nhau về chuỗi với mọi thư viện. Có thể dùng entity dạng tên hoặc dạng số; thuộc tính cần bảo vệ là **ngữ nghĩa tại parser đích**, không phải một chuỗi entity duy nhất.

## 6. Ma trận ngữ cảnh output

| Đích/Context | Đầu ra ví dụ | Cách xử lý ưu tiên | Điều không đủ |
| --- | --- | --- | --- |
| **HTML text node** | `<p>{{ message }}</p>` | Template autoescape / HTML text encoding | Input regex blacklist |
| **HTML attribute value** | `title="..."` | Thuộc tính cố định, **luôn đặt trong dấu nháy**, HTML attribute encoding | HTML text encode đơn giản cho unquoted attribute |
| **URL trong attribute** | `href="..."` | Validate protocol/origin, dựng URL bằng API, sau đó attribute encoding | Chỉ URL-encode hoặc HTML-escape |
| **JavaScript source** | Giá trị trong `<script>` | Tránh inline injection; dùng serializer đúng JS+HTML context | HTML escaping chung |
| **CSS context** | `style="..."`, dynamic stylesheet | Fixed property + typed value/allowlist; tránh raw CSS | HTML encoding |
| **DOM text** | Text trên trang | `textContent`, `createTextNode` | `innerHTML` |
| **DOM URL attribute** | `a.href` | URL policy + DOM API | Chỉ `setAttribute` |
| **Rich HTML** | Mô tả có thẻ `p`, `strong` | HTML sanitizer theo allowlist + DOM policy | Encode text nếu yêu cầu giữ markup, hoặc regex lọc tag |
| **JSON API** | `application/json` | JSON serializer + đúng Content-Type | Tự nối thành HTML/JS string |
| **Email HTML** | Body email HTML | HTML/URL policy tương ứng | Tin nội dung từ DB là đã sạch |

Bảng là bản đồ **lựa chọn cơ chế bảo vệ**. Cần xem cả bước sử dụng tiếp theo: JSON string an toàn khi trả dưới `application/json` có thể thành XSS nếu client đọc rồi đưa raw vào `innerHTML`.

## 7. HTML text context: chỗ đơn giản nhất

Giả sử template:

~~~html
<article>
  <h2>Tên người dùng</h2>
  <p><!-- Dữ liệu hiển thị ở đây --></p>
</article>
~~~

Khi data được hiển thị giữa hai thẻ, dùng **HTML text encoder** hoặc autoescape của template engine:

~~~html
<!-- Ví dụ template Jinja2: source được developer phê duyệt -->
<p>{{ display_name }}</p>
~~~

Nếu `display_name` là `<b>An</b>`, output HTML mong muốn có thể là:

~~~html
<p>&lt;b&gt;An&lt;/b&gt;</p>
~~~

### Nếu không dùng template engine?

Hàm dưới đây chỉ minh họa **cơ chế HTML text escaping**, không phải thư viện encoder đầy đủ cho mọi ngữ cảnh:

~~~js
function escapeHtmlText(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected text");
  }

  const table = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };

  return value.replace(/[&<>"']/g, ch => table[ch]);
}
~~~

Ví dụ:

~~~js
const data = '<img src=x onerror="alert(1)">';

console.log(escapeHtmlText(data));
// &lt;img src=x onerror=&quot;alert(1)&quot;&gt;
~~~

Ở **HTML text context**, đầu ra trên được hiển thị như nội dung, không sinh phần tử `img`.

**Ưu tiên khi triển khai:** Dùng autoescaping của framework hoặc encoder được duy trì/kiểm chứng. Đừng copy một hàm text encoder rồi sử dụng cho JavaScript, URL, CSS, HTML tag name hoặc event handler.

## 8. HTML attribute context: đặt trong dấu nháy

Một attribute value có parser riêng với HTML text. Ví dụ:

~~~html
<div title="Tên của người dùng"></div>
~~~

Anti-pattern:

~~~js
// KHÔNG AN TOÀN: dấu nháy trong userTitle có thể phá cấu trúc attribute.
const html = '<div title="' + userTitle + '">Xem</div>';
~~~

Với thuộc tính có **tên cố định** và **giá trị luôn được quote**, hãy dùng HTML attribute encoding hoặc template autoescaping phù hợp:

~~~html
<!-- Source do developer kiểm soát -->
<div title="{{ user_title }}">Xem</div>
~~~

Ví dụ dữ liệu:

~~~text
User title:  An "Đặc biệt" & Bạn
HTML attr:   title="An &quot;Đặc biệt&quot; &amp; Bạn"
~~~

Trình duyệt giải mã entity thành giá trị attribute tương ứng, nhưng không sinh attribute mới từ dấu nháy của dữ liệu.

### Những nguyên tắc riêng

1. **Luôn dùng quoted attribute values**, ngay cả khi dữ liệu hiện tại không có khoảng trắng.
2. **Attribute name phải cố định hoặc được allowlist.** Không chấp nhận client tự quyết định tên attribute như `onclick`, `style` hoặc `srcdoc`.
3. **Đúng value encoding chưa đủ cho attribute có ngữ nghĩa đặc biệt**: `href` và `src` cần URL policy; event-handler attributes mang JavaScript context; `srcdoc` mang HTML document context.
4. Với boolean attributes hoặc thuộc tính có enum, tạo từ logic server thay vì nối một chuỗi tự do.
5. Nếu dùng framework, kiểm tra cách engine xử lý unquoted, URL, event-handler và raw-output escape hatch.

## 9. Vì sao unquoted attributes là bẫy?

Đây là cách tạo HTML nên tránh:

~~~html
<!-- KHÔNG NÊN: giá trị động không có dấu nháy. -->
<div title={{ user_title }}></div>
~~~

Ngay cả khi encoder thay dấu ngoặc nhọn hay dấu nháy, **khoảng trắng, dấu bằng và các quy tắc tokenization khác** có thể làm value bị tách thành thuộc tính mới nếu template không quote và xử lý đúng.

Chính sách có thể kiểm chứng:

- Tất cả attribute values động đều dùng dấu nháy.
- Attribute name được chọn tại source code từ tập hợp cho phép.
- Không xây markup bằng chuỗi từ `req.query` hoặc các giá trị trong DB.
- Với component frameworks, dùng **property/attribute binding API** thay vì string HTML.

**Không sử dụng HTML escaping để cho phép user viết toàn bộ đoạn attribute syntax.** Encoding giá trị khác với cấp quyền điều khiển tên attribute hoặc event handler.

## 10. URL attribute: encoding không thay URL policy

Một liên kết có hai lớp phân tích:

~~~html
<a href="DỮ LIỆU ĐỘNG">Mở liên kết</a>
~~~

- HTML parser cần biết **giá trị attribute ở đâu bắt đầu và kết thúc**.
- URL parser và trình duyệt cần biết **scheme, origin, path và hành vi điều hướng**.

Nếu dữ liệu là một URL, chỉ HTML-escape `&`, `"` không chặn một **scheme không được phép**. Cần **validate URL scheme và origin/destination policy**, sau đó encode value cho HTML attribute.

### Ví dụ URL policy phía server

~~~js
const APP_ORIGIN = "https://app.example";

function requireInternalHttpsUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048) {
    throw new Error("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw, APP_ORIGIN);
  } catch {
    throw new Error("Malformed URL");
  }

  // Ví dụ policy nghiêm: chỉ URL thuộc origin của ứng dụng.
  if (url.protocol !== "https:" ||
      url.origin !== APP_ORIGIN ||
      url.username || url.password) {
    throw new Error("External URL not allowed");
  }

  return url.toString();
}
~~~

Khi đưa URL vào HTML raw string ở ngữ cảnh có dấu nháy, **sau URL validation** vẫn cần HTML attribute encode:

~~~js
const approvedHref = requireInternalHttpsUrl(req.query.next);
const html = '<a href="' +
  escapeHtmlText(approvedHref) +
  '">Tiếp tục</a>';
~~~

Cách tốt hơn là dùng template hoặc DOM API an toàn, tránh tự nối HTML:

~~~html
<a href="{{ approved_href }}">Tiếp tục</a>
~~~

Trong ví dụ, server đã kiểm tra URL trước khi truyền vào `approved_href`; template autoescape attribute value theo cấu hình HTML.

**Lưu ý:** `APP_ORIGIN` là miền giả định để minh họa, không phải cấu hình cần copy. Với liên kết ngoài được phép, định nghĩa allowlist scheme/host rõ, chính sách redirect và thuộc tính `rel` phù hợp khi mở tab mới.

## 11. URL encoding khác HTML encoding

Hai thao tác có mục tiêu khác nhau:

- **URL component encoding** bảo đảm một giá trị dữ liệu được đặt đúng trong path segment hoặc query parameter; dùng `URL`/`URLSearchParams`/`encodeURIComponent` theo vị trí.
- **HTML attribute encoding** bảo đảm URL hoàn chỉnh không phá cấu trúc `href="..."`.

Ví dụ tạo query parameter:

~~~js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", "An & Bình");

console.log(url.toString());
// https://app.example/search?q=An+%26+B%C3%ACnh
~~~

Nếu URL này được đặt trong HTML attribute bằng template autoescape, ký tự cần bảo vệ trong HTML tiếp tục được xử lý theo **HTML context**.

**Không nhầm:** `encodeURIComponent` không xác minh scheme/origin và không phải HTML encoder. `escapeHtmlText` không làm URL trở thành destination được phép. Hai lớp cần kết hợp theo thứ tự phù hợp.

## 12. Không đưa user data trực tiếp vào JavaScript source

Ngữ cảnh này đặc biệt dễ tạo lỗi:

~~~html
<script>
  // KHÔNG AN TOÀN nếu username bị nối thẳng vào JS string literal.
  const username = "DỮ LIỆU_RAW";
</script>
~~~

Ở đây có ít nhất hai parser liên quan:

1. **HTML parser** xử lý phần tử `script` và điều kiện kết thúc phần tử.
2. **JavaScript parser** diễn giải string, dấu nháy, backslash và source code.

Do đó **HTML escaping chung không phải một bộ bảo vệ đầy đủ cho JavaScript source context**. Đặc biệt, việc một giá trị có thể tạo chuỗi kết thúc phần tử script ở tầng HTML phải được xét ngay cả khi JS string escaping được thực hiện.

### Ưu tiên 1: Không nhúng data bằng string concatenation

- Fetch từ JSON API với đúng Content-Type.
- Truyền data qua DOM properties hoặc data attributes đã encode đúng context.
- Dùng serializer chuyên biệt do framework cung cấp, không tự escape một số ký tự.

### Ví dụ: bootstrap JSON an toàn hơn

Trong trường hợp bắt buộc nhúng JSON vào HTML, server cần **serialize JSON** và **chống HTML parser hiểu nội dung JSON như markup/script boundary**.

~~~js
// Minh họa server-side serialization cho nội dung script data block.
function serializeForHtmlScriptData(value) {
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

const initialData = {
  username: userDisplayName,
  theme: "light"
};

const safeJsonText = serializeForHtmlScriptData(initialData);
~~~

Template source được server quản lý:

~~~html
<script id="initial-data" type="application/json">SAFE_JSON_TEXT</script>
~~~

Ở đây `SAFE_JSON_TEXT` được thay bằng **kết quả serializer chuyên dụng phía server**, không phải raw input. Phải dùng output path/trust type phù hợp để template engine không vô tình double-escape JSON hoặc chèn source chưa được serialize. Không cho client quyết định trực tiếp nội dung script element.

Client đọc dưới dạng data:

~~~js
const node = document.getElementById("initial-data");
const data = JSON.parse(node.textContent);
const label = document.getElementById("username");

label.textContent = data.username;
~~~

Giải pháp production nên ưu tiên **helper serialization đã được framework kiểm chứng**, ví dụ template helper JSON-to-script-context tương ứng. Không copy một chuỗi JSON được HTML-escape như thể nó là JavaScript literal hợp lệ.

## 13. Jinja2: dùng `tojson` đúng vị trí

Jinja2 có filter `tojson` phục vụ serialization của giá trị cho những ngữ cảnh HTML/script phù hợp. Ví dụ khi trang thật sự cần inline data:

~~~jinja2
<script>
  const pageData = {{ page_data | tojson }};
</script>
~~~

Phải bảo đảm source của template là **developer-controlled**, cấu hình và phiên bản engine đáp ứng yêu cầu. `tojson` được thiết kế để tạo output an toàn trong những ngữ cảnh được tài liệu hỗ trợ, nhưng **không áp dụng máy móc** vào mọi vị trí.

Đặc biệt, ở **HTML attribute double-quoted**, cần áp quy tắc trích dẫn/escape phù hợp; tài liệu Jinja lưu ý `tojson` có ngoại lệ trong ngữ cảnh double-quoted HTML attributes. Thay vì nhồi một object vào attribute, có thể dùng JSON API hoặc data block riêng với serializer phù hợp.

Nếu không cần inline data, hãy **tránh hẳn JS source context**. Đây thường là thiết kế dễ review hơn.

## 14. CSS: escaped HTML không ngăn mọi ngữ nghĩa style

Dữ liệu đưa vào CSS có thể thay đổi style hoặc cách giao diện hiển thị, ngay cả khi không dẫn đến thực thi JavaScript ở trình duyệt hiện đại.

Anti-pattern:

~~~js
// Không nên cho người dùng chọn CSS declaration text tự do.
element.setAttribute("style", req.body.rawStyle);
~~~

Cách phù hợp với tính năng hẹp:

~~~js
const COLOR_BY_THEME = Object.freeze({
  normal: "#1f2937",
  warning: "#9a3412",
  success: "#166534"
});

function setThemeColor(element, themeKey) {
  if (typeof themeKey !== "string" ||
      !Object.hasOwn(COLOR_BY_THEME, themeKey)) {
    throw new Error("Theme not allowed");
  }

  element.style.color = COLOR_BY_THEME[themeKey];
}
~~~

Nếu muốn cho người dùng đặt kích thước font, hãy nhận **số có range** và thêm đơn vị bằng code, không nhận raw CSS:

~~~js
function setFontSize(element, px) {
  if (!Number.isInteger(px) || px < 12 || px > 32) {
    throw new Error("Invalid font size");
  }
  element.style.fontSize = String(px) + "px";
}
~~~

**Không dùng `CSS.escape` như bộ lọc chung cho mọi CSS value**: nó chủ yếu dành cho CSS identifiers/selectors theo API được hỗ trợ, không thay policy cho style declarations hoặc URL trong CSS. Ưu tiên fixed property, giá trị có kiểu/allowlist và DOM style API.

## 15. DOM API: dùng `textContent` thay vì `innerHTML` cho text

Nếu dữ liệu chỉ là một chuỗi cần hiển thị:

~~~js
// KHÔNG AN TOÀN với nội dung không tin cậy.
document.getElementById("message").innerHTML = userMessage;
~~~

Hướng đúng:

~~~js
const node = document.getElementById("message");
node.textContent = userMessage;
~~~

Hoặc:

~~~js
const textNode = document.createTextNode(userMessage);
document.getElementById("message").appendChild(textNode);
~~~

Với `textContent` và `createTextNode`, dữ liệu được đặt vào DOM dưới dạng **text node**, không bị HTML parser diễn giải thành các phần tử mới.

### Tạo HTML có cấu trúc mà không nối markup

~~~js
function showUserMessage(parent, displayName, message) {
  const paragraph = document.createElement("p");

  const strong = document.createElement("strong");
  strong.textContent = displayName;

  paragraph.appendChild(strong);
  paragraph.appendChild(document.createTextNode(": " + message));
  parent.replaceChildren(paragraph);
}
~~~

Cách này giữ những node HTML cố định trong code và đặt hai giá trị động vào text nodes.

## 16. Danh sách DOM sinks cần kiểm soát

| API/Sink | Vai trò | Rủi ro nếu truyền raw user content |
| --- | --- | --- |
| `element.innerHTML` | Parse HTML string | Sinh markup ngoài ý định |
| `element.outerHTML` | Thay phần tử bằng HTML string | Tương tự HTML parser sink |
| `insertAdjacentHTML` | Parse/chèn HTML string | Có thể tạo DOM có yếu tố nguy hiểm |
| `document.write` | Viết HTML vào document stream | Gây HTML injection/XSS tùy ngữ cảnh |
| `Range.createContextualFragment` | Parse fragment markup | Raw HTML được diễn giải |
| `iframe.srcdoc` | HTML document source | Data thành tài liệu HTML |
| `eval`/`new Function` | JavaScript code source | Code injection |
| `setTimeout("code", ...)` trong browser | String callback source | Có thể thực thi source |
| `element.textContent` | Text node | Phù hợp với text thông thường |
| `document.createTextNode` | Text node | Phù hợp với text thông thường |
| `document.createElement("p")` | Tạo tag cố định | An toàn hơn khi tag name do code quyết định |
| `element.setAttribute("title", value)` | Value của attribute cố định | Phù hợp cho title text; không áp dụng bừa cho mọi tên attribute |

**Không tuyên bố mọi API `setAttribute` đều là safe sink.** Nếu tên thuộc tính là `onclick` hoặc `srcdoc`, hoặc một URL chưa qua policy được đặt vào `href`, rủi ro vẫn còn.

## 17. setAttribute: an toàn phụ thuộc tên attribute

Ví dụ tương đối phù hợp:

~~~js
const node = document.createElement("div");
node.setAttribute("title", userProvidedTitle);
~~~

Tên attribute `title` được code cố định. API nhận giá trị như attribute value, không yêu cầu backend tự nối HTML string.

Nhưng hai ví dụ sau vẫn cần chính sách riêng:

~~~js
// KHÔNG NÊN: tên attribute do client quyết định.
node.setAttribute(req.body.attributeName, req.body.value);

// KHÔNG ĐỦ: URL cần được kiểm tra scheme/origin trước.
link.setAttribute("href", req.body.url);
~~~

Cách làm với link:

~~~js
const link = document.createElement("a");
const approved = requireInternalHttpsUrl(userProvidedUrl);

link.setAttribute("href", approved);
link.textContent = "Tiếp tục";
~~~

Ở đây URL policy đã được thực thi; DOM API không cần một chuỗi HTML raw. Với thuộc tính `target="_blank"`, có thể bổ sung `rel="noopener noreferrer"` theo chính sách và nhu cầu hỗ trợ trình duyệt, nhưng điều đó **không thay URL scheme validation**.

## 18. Khi cần rich HTML: sanitization, không phải plain-text encoding

Một trình soạn nội dung có thể cho người dùng nhập:

~~~html
<p>Xin chào <strong>An</strong></p>
~~~

Nếu sử dụng **HTML text encoding**, người xem sẽ thấy các ký tự `<p>`, `<strong>` thay vì văn bản được định dạng. Điều đó an toàn cho **text-only**, nhưng không đáp ứng yêu cầu cho rich HTML.

Trong tính năng thực sự cho phép markup, cần **HTML sanitizer** với chính sách rõ:

- Tag nào được phép: ví dụ `p`, `strong`, `em`, `ul`, `li`, `a`.
- Attribute nào được phép cho từng tag.
- URL protocols/hosts nào được phép trong `href`/`src`.
- Các thành phần, event attributes, embed, SVG/MathML và inline style nào bị giới hạn.
- Chính sách xử lý HTML lỗi, entity encoding và nested markup.
- Quá trình sanitize ở server, client hoặc cả hai có nhất quán trước đúng sink không.

Ví dụ minh họa nguyên tắc bằng DOMPurify trong môi trường có DOM đáng tin và phiên bản được quản lý:

~~~js
// Giả định DOMPurify đã được import/khởi tạo đúng theo môi trường.
const allowedHtml = DOMPurify.sanitize(untrustedRichHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

// Chỉ dùng sau khi sanitizer/policy đã được đánh giá cho sink này.
target.innerHTML = allowedHtml;
~~~

**Cảnh báo triển khai:** Khi DOMPurify chạy server-side cần DOM implementation tương thích, được cập nhật và cấu hình đúng; nếu nội dung bị **biến đổi sau khi sanitize** trước lúc vào sink, bảo đảm sanitizer có thể bị phá. Tên thư viện hoặc phép sanitize một lần không tự chứng minh mọi downstream parser an toàn. Cần test và duy trì policy.

Khi chức năng không cần rich HTML, **đừng dùng sanitizer chỉ để cho phép `innerHTML`**; sử dụng `textContent` đơn giản và dễ bảo vệ hơn.

## 19. HTML sanitizer khác regex xóa thẻ

Một anti-pattern:

~~~js
// KHÔNG DÙNG làm biện pháp chống XSS.
function removeTags(input) {
  return input.replace(/<[^>]*>/g, "");
}
~~~

Regex trên không phải HTML parser. HTML có entity references, comment, attribute quoting, nested elements, malformed markup và nhiều trường hợp parser sửa cấu trúc.

Một bộ sanitize đáng tin phải dựa trên **HTML parsing và allowlist policy**, xử lý đúng các trường hợp browser hiểu và giải quyết URL/attribute semantics. Đồng thời:

- Nếu đầu ra cần text-only, dùng text nodes/encoding thay vì “strip tags” tự chế.
- Nếu cần rich text, dùng rich-text AST hoặc sanitizer đã kiểm chứng.
- Không dùng `decodeEntities` sau sanitization rồi đưa vào raw HTML sink.
- Không tự thêm các attribute/event handler sau khi đã sanitize mà không kiểm soát.
- Chạy regression tests khi thay engine, sanitizer, browser/runtime hoặc policy.

## 20. Framework autoescaping: đúng ngữ cảnh và đúng cú pháp

Các template/framework hiện đại thường encode giá trị text mặc định, nhưng **escape hatch** có thể bỏ qua bảo vệ.

### Jinja2 / Flask

~~~jinja2
<!-- Source do ứng dụng phê duyệt -->
<p>{{ comment }}</p>
~~~

Với autoescape bật đúng cho template HTML, `comment` được hiển thị như text. Cần tránh:

~~~jinja2
<!-- KHÔNG DÙNG cho nội dung người dùng tùy ý -->
<p>{{ comment | safe }}</p>
~~~

Filter `safe` báo engine rằng nội dung đã được xem là markup đáng tin; dùng sai có thể tạo XSS.

### EJS (Node.js)

~~~ejs
<!-- Escaped output -->
<p><%= comment %></p>

<!-- Raw/unescaped output: không dùng với user input -->
<p><%- comment %></p>
~~~

Đây là khác biệt quan trọng khi review template.

### Handlebars

~~~handlebars
<!-- Thường có HTML escaping cho value -->
<p>{{comment}}</p>

<!-- Raw HTML, cần chính sách rich content -->
<p>{{{comment}}}</p>
~~~

Việc một engine có autoescaping **không bảo đảm an toàn cho mọi vị trí**, đặc biệt URL scheme, CSS/JS context, tên attribute động, nội dung bị đánh dấu safe hoặc giá trị được render lại thành template source.

## 21. React và Vue: đừng phá bảo vệ mặc định

Trong React, JSX thông thường xử lý text values dưới dạng dữ liệu:

~~~jsx
function Profile({ displayName }) {
  return <p>{displayName}</p>;
}
~~~

Người dùng nhập chuỗi giống HTML sẽ được hiển thị như text, không phải HTML markup trong vị trí này.

Rủi ro xuất hiện khi sử dụng HTML escape hatch:

~~~jsx
// CHỈ được sử dụng với HTML đã được sanitize theo policy.
function UnsafeProfile({ rawHtml }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: rawHtml }} />
  );
}
~~~

Trong Vue, nên dùng text interpolation/`v-text` cho nội dung chữ; `v-html` render markup và cần rich-HTML policy tương ứng.

**Các lưu ý vẫn áp dụng khi framework tự escape text:**

- URL trong `href`/`src` vẫn cần scheme/host policy.
- Không dùng raw HTML escape hatches với dữ liệu chưa sanitize.
- Không xây JS source/eval từ values.
- Không tin nội dung từ API, database hoặc AI chỉ vì được gắn vào component.
- Cần kiểm tra component third-party có render content qua HTML parser hay không.

## 22. Stored XSS: đã validate khi ghi vẫn phải encode khi đọc

Luồng thường gặp:

~~~text
Người dùng đăng bình luận:
  "<b>An</b>"

API:
  Validate kiểu, độ dài, quyền đăng
  Lưu vào database dưới dạng text

Người khác xem bình luận:
  Load text từ database
  Render vào HTML/DOM

Nếu render raw:
  HTML parser có thể coi data là markup

Nếu render như text:
  Chuỗi được hiển thị nguyên văn
~~~

Đây là nơi phát sinh **stored XSS** khi tồn tại sink nguy hiểm. **Database không phải “máy lọc XSS”.** Một giá trị hợp lệ khi lưu vẫn là dữ liệu không tin cậy tại thời điểm render.

Hướng thiết kế:

1. Giữ bản text/cấu trúc gốc phù hợp nghiệp vụ.
2. Revalidate nếu bản ghi đã cũ và schema/chính sách sử dụng đã thay đổi.
3. Kiểm tra quyền xem nội dung.
4. Encode **ở mỗi lần xuất**, theo context cụ thể.
5. Không tái sử dụng HTML-encoded text cho JavaScript, URL, CSS hoặc log như thể đó là giá trị nguyên gốc.

## 23. Đừng encode quá sớm: double encoding và mất dữ liệu

Giả sử ứng dụng lưu chuỗi `Tom & Jerry` thành:

~~~text
Tom &amp; Jerry
~~~

Nếu template autoescape thêm lần nữa, output có thể thành:

~~~html
Tom &amp;amp; Jerry
~~~

Người dùng nhìn thấy `Tom &amp; Jerry` thay vì `Tom & Jerry`. Đây là **double encoding** và thể hiện việc nhầm **biểu diễn đầu ra** với **dữ liệu chuẩn của nghiệp vụ**.

Thiết kế khuyến nghị:

- Trong storage lưu `Tom & Jerry` (hoặc dữ liệu cấu trúc tương ứng).
- Khi render HTML text, encode thành `Tom &amp; Jerry`.
- Khi trả JSON, để JSON serializer biểu diễn đúng chuỗi gốc.
- Khi đưa vào URL query, encode như query parameter.
- Khi gửi vào một hệ thống khác, xử lý theo **giao thức đích**.

**Không có một giá trị “đã sanitize” duy nhất phù hợp mọi context**. Những chuỗi được đánh dấu safe/HTML trong một framework cần được kiểm soát nguồn gốc và không nên bị tái sử dụng tùy tiện.

## 24. Decode sau encoding có thể làm mất bảo vệ

Một luồng nguy hiểm:

~~~text
Raw data có ký tự <
   ↓
HTML encode thành &lt;
   ↓
Một helper khác decode HTML entities
   ↓
Chuỗi trở lại có ký tự <
   ↓
Đưa raw vào innerHTML
   ↓
HTML parser diễn giải thành markup
~~~

Đây là ví dụ **chuyển đổi sai thứ tự**. Cũng có thể xảy ra với URL percent decoding, HTML entity decoding hoặc Unicode normalization đặt **sau** bước validation/escaping.

Các nguyên tắc:

1. Xác định rõ layer nào chịu trách nhiệm decode protocol.
2. Nếu normalize, thực hiện có chủ đích **trước validation** trên giá trị sẽ dùng.
3. Encode cho **sink cuối cùng**, không dựa vào một lớp escaping đã bị decode sau đó.
4. Tránh decode lặp vô hạn để “đến dữ liệu thật”.
5. Test end-to-end cho input gửi qua JSON, query string, form và dữ liệu đã lưu.

## 25. Canonicalization: một giá trị, một chính sách

Hai biểu diễn dữ liệu có thể trông khác nhau trước và sau decode/normalize:

~~~text
HTTP query:        %3C
Sau URL decoding:  <

HTML entity text:  &lt;
Sau HTML decode:   <
~~~

Một ứng dụng có thể validate **chuỗi chưa decode** nhưng lại sử dụng **chuỗi đã decode** tại sink. Điều đó làm validation và output nhìn nhận hai giá trị khác nhau.

Chính sách tốt:

- Dùng framework parser chuẩn cho URL query, form hoặc JSON.
- Không viết lại decoder/encoder tự chế nếu đã có API được duy trì.
- Xác định Unicode normalization nào được áp dụng và vì sao.
- Kiểm tra độ dài bằng tiêu chí rõ: bytes, code points hoặc grapheme clusters.
- Không double-decode các chuỗi chỉ vì “sợ input encode nhiều lớp”.
- Kiểm thử các trường hợp có `&`, `<`, dấu nháy, Unicode và biểu diễn encoded.

**Đừng nhầm:** Canonicalization là quản lý biểu diễn dữ liệu; nó **không thay** output encoding. Dù dữ liệu đã được normalize hoàn hảo, khi đưa vào HTML/JS vẫn cần xử lý theo parser đích.

## 26. Output encoding và Content-Type

Server có thể trả nhiều loại tài liệu:

- `text/html; charset=UTF-8`: trình duyệt parse như HTML.
- `application/json`: dữ liệu JSON nên được serialize bằng JSON library.
- `text/plain; charset=UTF-8`: tài liệu text thuần không cần HTML markup.
- Các loại nội dung khác: XML, SVG, CSV, Markdown, file download… có cơ chế và rủi ro riêng.

Một API trả JSON không nên ghép raw text vào HTML rồi tuyên bố đó là JSON. Ngược lại, JSON string nếu bị nhúng vào `<script>` hoặc HTML attribute có thêm **HTML/JS context** cần xem xét.

Khi thiết kế endpoint:

1. Chọn đúng Content-Type và serializer.
2. Không MIME-sniff data bất ngờ trong những ngữ cảnh cần kiểm soát; có thể dùng `X-Content-Type-Options: nosniff` như một lớp giảm rủi ro phù hợp.
3. Không trả user upload dạng HTML/SVG có khả năng active content dưới origin đặc quyền khi hợp đồng chỉ cần file download/text.
4. Với file upload do người dùng điều khiển, cân nhắc origin riêng, CSP/sandbox và `Content-Disposition` phù hợp với chính sách.
5. Đánh giá **đường sử dụng của người nhận**, không chỉ response ban đầu.

## 27. CSP: phòng vệ bổ sung, không thay encoding

**Content Security Policy (CSP)** cho phép website thiết lập chính sách về nguồn script và một số loại tài nguyên/hành vi. Một CSP mạnh có thể giảm khả năng khai thác một số XSS, ví dụ giới hạn script sources và không cho inline script ngoài chính sách.

Định hướng cấu hình:

- Tránh cho phép `unsafe-inline` và `unsafe-eval` một cách không cần thiết.
- Ưu tiên script với nonce/hash được tạo và quản lý đúng.
- Có thể dùng chính sách hạn chế object embedding và base URL.
- Dùng reporting để phát hiện vi phạm, nhưng không coi việc không có report là bằng chứng không có XSS.

**CSP không thay thế output encoding hoặc sanitizer**. Một ứng dụng vẫn có thể bị HTML injection, lộ dữ liệu hoặc các lỗi DOM khác khi CSP mạnh. CSP cần được kiểm thử tương thích với môi trường và trình duyệt thực tế.

## 28. Trusted Types: kiểm soát một số DOM sinks

**Trusted Types** là một cơ chế trên các trình duyệt hỗ trợ, có thể yêu cầu những DOM sinks nhạy cảm nhận các kiểu dữ liệu đã đi qua chính sách tin cậy thay vì raw string.

Ứng dụng có thể sử dụng Trusted Types kết hợp sanitizer để giảm việc đưa chuỗi không kiểm soát vào `innerHTML` và các sink tương ứng.

Tuy nhiên:

- Không phải mọi trình duyệt/runtime đều hỗ trợ giống nhau.
- Trusted Types không thay URL authorization, backend validation hoặc server-side template safety.
- Nếu chính sách Trusted Types tự trả raw input mà không sanitize/validate, nó không tạo lớp bảo vệ thực chất.
- Cần giám sát các vùng code chưa tương thích và cấu hình rollout/test đúng.

Với nhu cầu hiển thị text, **`textContent` vẫn đơn giản hơn** so với dùng Trusted Types chỉ để tiếp tục gọi `innerHTML`.

## 29. Ví dụ end-to-end: profile có displayName hợp lệ nhưng chứa dấu HTML

Thiết kế một ứng dụng Node.js/Express với template EJS.

### 29.1. Nhận và validate

~~~js
const express = require("express");
const app = express();

app.use(express.json({ limit: "16kb" }));

app.post("/profile", async (req, res, next) => {
  try {
    const displayName = validateDisplayName(req.body.displayName);

    // currentUser đến từ authentication middleware đã được kiểm chứng.
    const principal = req.currentUser;
    if (!principal) {
      return res.sendStatus(401);
    }

    await profileRepository.updateOwnName(principal.id, displayName);

    return res.status(204).end();
  } catch (error) {
    next(error);
  }
});
~~~

Hàm repository và middleware xác thực là **thành phần minh họa**. Cần transaction, authorization và error handling theo codebase thực; không tự suy rằng `req.currentUser` đã an toàn chỉ vì tên thuộc tính.

Điểm chính: **Lưu giá trị dữ liệu sau validation**, không lưu sẵn HTML entities.

### 29.2. Đọc và render

~~~js
app.get("/profile", async (req, res, next) => {
  try {
    const principal = req.currentUser;
    if (!principal) return res.sendStatus(401);

    const profile = await profileRepository.findOwnProfile(principal.id);
    if (!profile) return res.sendStatus(404);

    return res.render("profile", {
      displayName: profile.displayName
    });
  } catch (error) {
    next(error);
  }
});
~~~

Tệp `views/profile.ejs` do developer quản lý:

~~~ejs
<!doctype html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <title>Hồ sơ</title>
</head>
<body>
  <h1>Hồ sơ</h1>
  <p>Tên hiển thị: <%= displayName %></p>
</body>
</html>
~~~

EJS `<%= ... %>` sử dụng escaping phù hợp cho HTML text trong ngữ cảnh này. Nếu giá trị là `<b>An</b>`, người xem thấy chuỗi đó như text.

### 29.3. Một thay đổi có thể phá bảo vệ

~~~ejs
<!-- KHÔNG DÙNG với dữ liệu từ người dùng -->
<p>Tên hiển thị: <%- displayName %></p>
~~~

`<%- ... %>` đưa output raw, cho phép dữ liệu được browser parse như markup. Bài học: **validation đã thành công không cho phép bỏ output encoding**.

## 30. Unit test cho HTML text encoder

Mục tiêu unit test là chứng minh text được biểu diễn thành data trong HTML text context:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("HTML text encoding xử lý dấu cú pháp", () => {
  assert.equal(
    escapeHtmlText('An & "<b>"'),
    "An &amp; &quot;&lt;b&gt;&quot;"
  );

  assert.equal(
    escapeHtmlText("Tom's <note>"),
    "Tom&#39;s &lt;note&gt;"
  );
});

test("giữ nội dung Unicode", () => {
  assert.equal(
    escapeHtmlText("Xin chào, Bình"),
    "Xin chào, Bình"
  );
});

test("không nhận input không phải string", () => {
  assert.throws(() => escapeHtmlText(null), TypeError);
  assert.throws(() => escapeHtmlText({ value: "x" }), TypeError);
});
~~~

Unit test này chỉ chứng minh **hàm minh họa cho text context**. Nó không xác nhận:

- Toàn bộ template có dùng đúng escape hay không.
- Giá trị có bị decode lại hay không.
- URL attribute có scheme hợp lệ hay không.
- DOM sau khi render có tạo element/event ngoài chủ đích không.
- Authorization đã được kiểm tra chưa.

Cần integration test và browser-level behavior tests cho các sink thực.

## 31. Kiểm thử URL scheme và origin

Ví dụ với URL policy ở mục 10:

~~~js
test("cho phép path nội bộ", () => {
  const url = requireInternalHttpsUrl("/help?q=An%20Binh");
  assert.equal(
    url,
    "https://app.example/help?q=An%20Binh"
  );
});

test("từ chối URL ngoài chính sách", () => {
  for (const candidate of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "https://other.example/path",
    "//other.example/path"
  ]) {
    assert.throws(() => requireInternalHttpsUrl(candidate));
  }
});
~~~

Vì `URL` parser chuẩn hóa một số biểu diễn, test nên so sánh các trường đã parse (`protocol`, `origin`, pathname) hoặc URL được chuẩn hóa theo hợp đồng, thay vì mặc định mọi cách viết ban đầu phải được giữ byte-for-byte.

Đối với sản phẩm hỗ trợ liên kết ngoài, thay điều kiện “chỉ origin nội bộ” bằng một chính sách được duyệt: scheme, host, port, redirect destination và những hạn chế cần thiết. Một quy tắc kiểu `hostname.includes("example")` không phải phép kiểm origin an toàn.

## 32. Kiểm thử DOM: textContent không sinh thẻ mới

Một integration/browser test có thể kiểm tra **cấu trúc DOM**, không chỉ text output.

Giả sử giao diện có:

~~~html
<div id="message"></div>
~~~

Và code:

~~~js
const message = '<img src=x onerror="alert(1)">';
const container = document.getElementById("message");

container.textContent = message;
~~~

Kỳ vọng:

~~~text
container.textContent === message
container.querySelector("img") === null
~~~

Vì dữ liệu trở thành **text node**, không có phần tử `img` mới do value tạo ra.

### Vì sao browser test có giá trị?

Một chuỗi HTML đã encode trông đúng trong unit test nhưng có thể bị:

- Một component khác lấy lại và đưa vào `innerHTML`.
- Một formatter gọi HTML entity decoder sau escaping.
- Một client-side helper tạo attribute/URL khác.
- Một template raw-output escape hatch làm bỏ escaping.
- Một thư viện third-party xử lý lại Markdown/HTML.
- Một đoạn script chuyển JSON response thành HTML string.

Test theo DOM structure và hành vi browser giúp phát hiện các bước trung gian như vậy.

## 33. Bộ test tổng hợp theo output context

| Context | Input mẫu | Điều cần xác minh |
| --- | --- | --- |
| HTML text | `<b>An</b>` | Hiển thị literal, không tạo thẻ `b` mới |
| HTML text | `Tom & Jerry` | Không lỗi entity/double encoding |
| Quoted attribute | Chuỗi có `"`, `'`, khoảng trắng | Không tạo attribute mới |
| Unquoted attribute | Giá trị có khoảng trắng | Code không sinh dynamic unquoted attributes |
| URL href | Scheme ngoài allowlist | Từ chối trước output |
| URL query | `An & Bình` | Query parameter đúng sau URL serialization |
| JavaScript data | Chuỗi có tag/script-like text | JSON serialize đúng JS/HTML context, không phá data block |
| DOM text | Chuỗi nhìn giống HTML | Không tạo element/event mới |
| DOM HTML sink | Raw value đưa vào innerHTML | Không còn đường đó hoặc đã sanitize theo policy |
| Rich HTML | Thẻ/tag ngoài allowlist | Bị loại bỏ hoặc biến thành text theo policy |
| CSS | Giá trị màu/đơn vị sai | Từ chối |
| JSON response | Chuỗi giống HTML | JSON hợp lệ, đúng Content-Type |
| Stored value | Bình luận trong database | Luôn encode khi hiển thị |
| Double decode | Giá trị được URL/HTML-encode | Không bị decode sau escaping rồi parse raw |
| Framework raw escape hatch | `safe`/`<%-`/triple braces | Không dùng với dữ liệu chưa sanitize |
| Cross-tenant | User A xem content B | Từ chối độc lập với encoding |
| AI output | Chuỗi do AI đề xuất dạng HTML/JS | Không tự được coi là markup/script đáng tin |
| CSP/Trusted Types | DOM sink có policy | Không thay đổi ranh giới data/syntax của code |

## 34. Code review: đi từ source đến sink

Một reviewer có thể áp dụng trình tự:

1. **Liệt kê sources**: HTTP, query, form, JSON, cookie, localStorage, DB, file, webhook, queue, dữ liệu đối tác, AI.
2. **Xác định trust level**: Ai sửa được value, ai có quyền xem và ai được phép tạo markup?
3. **Kiểm tra validation**: Kiểu, enum, giới hạn, normalization, URL policy, quyền resource.
4. **Tìm sinks**: Template output, HTML text/attribute, JS string, CSS, DOM HTML APIs, script data block, URL/redirect.
5. **Xác định parser cuối**: HTML, URL, JavaScript, CSS, JSON hay sanitizer.
6. **Kiểm tra encoding/serialization**: Dùng framework default, đúng context, tránh raw-output.
7. **Kiểm tra transforms sau encoding**: Decode, re-render, template compile, Markdown conversion, DOM rewrite.
8. **Kiểm tra downstream**: API client có sử dụng JSON dưới dạng raw HTML không?
9. **Kiểm tra authorization**: Dữ liệu/tài nguyên hiển thị có thuộc quyền caller không?
10. **Viết regression tests**: DOM structure, URL policy, stored data, Unicode, double-encoding và hành vi browser.

### Dấu hiệu cần ưu tiên tìm

| Dấu hiệu trong code | Vì sao cần review? |
| --- | --- |
| `element.innerHTML = userValue` | Raw data được HTML parser diễn giải |
| `insertAdjacentHTML(..., data)` | Một HTML fragment mới được parse |
| `document.write(data)` | Có thể viết source HTML động |
| `<%- comment %>` hoặc triple braces | Bỏ autoescaping |
| Jinja `|safe` trên user data | Đánh dấu nội dung chưa được kiểm chứng là HTML |
| `dangerouslySetInnerHTML` / `v-html` | Cần rich HTML sanitizer policy |
| `href="{{ user_url }}"` | URL scheme/origin có được kiểm tra không? |
| `onclick="{{ value }}"` | Event handler là JS context, không chỉ attribute text |
| Raw JSON nối vào `<script>` | JS/HTML parser có thể xử lý khác data |
| `decodeEntities(encoded)` trước `innerHTML` | Escaping có thể bị đảo ngược |
| `replace(/<[^>]*>/g, "")` | Regex không phải HTML sanitizer |
| Stored HTML entities trong DB | Dễ double-encode hoặc tái sử dụng sai context |
| `style="..."` từ input | Có thể tạo CSS declarations ngoài contract |
| `iframe.srcdoc = data` | Data thành HTML document |
| Text từ AI đưa vào HTML sink | Nguồn không tự được tin cậy |

## 35. Những sai lầm phổ biến

1. **“Đã validate nên không cần escape.”** Validation quyết định dữ liệu hợp lệ, không xác định browser sẽ parse nó như thế nào.
2. **“Cứ loại dấu `<` là đủ.”** XSS có thể ở attribute, URL, JavaScript hoặc DOM sink mà không yêu cầu một thẻ script trực tiếp.
3. **“Encode HTML ở input rồi lưu DB.”** Dễ double encoding, mất dữ liệu gốc và dùng sai context về sau.
4. **“Một hàm escape đủ cho HTML, URL, CSS và JS.”** Mỗi parser có quy tắc khác nhau.
5. **“HTML autoescape bảo vệ `href` hoàn toàn.”** Không thay scheme/origin URL validation.
6. **“Đã quote attribute rồi nên nhận mọi attribute name.”** Dynamic event handler hoặc `srcdoc` vẫn nguy hiểm.
7. **“JSON.parse/JSON.stringify là chống XSS cho mọi nơi.”** JSON là định dạng dữ liệu; khi nhúng vào script/HTML cần context rules bổ sung.
8. **“Chỉ cần CSP.”** CSP giảm rủi ro, không sửa việc HTML parser nhận raw user content.
9. **“Trusted Types làm `innerHTML` an toàn với mọi string.”** Cần một policy/sanitizer đúng; hỗ trợ trình duyệt khác nhau.
10. **“Rich HTML có thể sanitize bằng regex.”** HTML parsing phức tạp và cần sanitizer được duy trì.
11. **“DOMPurify giúp an toàn cả sau khi sửa chuỗi đã sanitize.”** Post-sanitize mutation có thể tạo vấn đề mới.
12. **“Dữ liệu trong DB là trusted.”** Người dùng có thể đã lưu nó từ trước.
13. **“Output encoded string có thể copy thẳng sang JavaScript.”** Context đổi, encoder phải đổi.
14. **“Chỉ cần test không thấy popup.”** Hành vi nguy hiểm không nhất thiết hiển thị popup.
15. **“Không có thẻ script nghĩa là không XSS.”** DOM sinks, event handlers và URL semantics có thể tạo vấn đề khác.
16. **“Phòng ngừa XSS đồng nghĩa phân quyền đúng.”** XSS và access control là hai nhóm lỗi độc lập.
17. **“Nội dung AI đã được sinh trong nội bộ nên đáng tin.”** AI output có thể chứa markup/code-like text hoặc chịu ảnh hưởng prompt injection.
18. **“Output encoding là sửa đổi data gốc.”** Đó là **cách biểu diễn theo nơi xuất**, không phải việc thay đổi danh tính nghiệp vụ của dữ liệu.

## 36. Tình huống tự luyện

**Tình huống A — Display name chứa HTML.** API đã validate tối đa 80 ký tự; sau đó dùng `innerHTML` để hiển thị `<b>An</b>`. Có đủ an toàn không?

*Phân tích:* Chưa. Tên hợp lệ về nghiệp vụ nhưng bị HTML parser xem là markup. Dùng `textContent` hoặc template HTML text escaping.

**Tình huống B — Đã HTML-escape URL.** Backend tạo `href` từ input, đã thay dấu `"` bằng entity nhưng không kiểm tra scheme. Có đủ?

*Phân tích:* Không. Attribute encoding giữ cấu trúc HTML, không quyết định URL destination được phép. Cần URL scheme/origin policy rồi encode đúng output context.

**Tình huống C — Đã lưu HTML entities.** DB chứa `Tom &amp; Jerry`; template autoescape và người dùng thấy `Tom &amp; Jerry`.

*Phân tích:* Double encoding do lưu output representation thay data gốc. Lưu text `Tom & Jerry`; encode khi render.

**Tình huống D — JSON vào script.** Code nối một object JSON serialize trực tiếp vào source `<script>` nhưng không xem HTML parser. Rủi ro gì?

*Phân tích:* JSON serialization chưa đủ cho mọi script embedding context. Cần serializer cho script/HTML hoặc tránh inline bằng JSON API.

**Tình huống E — Rich text.** Người dùng cần chữ đậm và danh sách, nhưng team HTML-encode toàn bộ nội dung.

*Phân tích:* An toàn với text-only nhưng không đạt nhu cầu rich content. Dùng rich-text AST hoặc sanitizer HTML dựa trên allowlist và kiểm soát URL/attribute.

**Tình huống F — React text.** JSX dùng `<p>{comment}</p>` và không có raw HTML escape hatch.

*Phân tích:* Với vị trí text bình thường, framework render data như text. Tuy nhiên URL, CSS, data đưa qua helper khác và quyền vẫn cần review.

**Tình huống G — Dùng Jinja safe.** Template `{{ comment | safe }}` với comment từ user, dù input đã validate độ dài.

*Phân tích:* Có thể tạo HTML injection/XSS vì `safe` bỏ HTML escaping. Nếu chỉ cần text, bỏ `safe`; nếu cần rich HTML, dùng sanitizer/policy.

**Tình huống H — Decode sau escape.** Backend encode HTML rồi frontend decode entities trước khi gán `innerHTML`.

*Phân tích:* Bước decode đã làm mất ranh giới. Dùng textContent hoặc tránh chuyển đổi qua raw HTML sink.

**Tình huống I — Lỗi cross-tenant.** HTML template escape chính xác, nhưng API trả bình luận riêng tư của tenant khác.

*Phân tích:* Đây là authorization failure, không phải XSS. Cần kiểm tra quyền dữ liệu trước render.

**Tình huống J — CSS tùy chọn.** Người dùng gửi `styleText` raw để chỉnh màu. Team đã HTML-escape trước khi gán vào style attribute.

*Phân tích:* HTML escaping không giới hạn ngôn ngữ CSS. Dùng enum màu, property cố định và giá trị có kiểu.

**Tình huống K — AI-generated text.** Model trả chuỗi chứa markup, UI gán vào `innerHTML` vì tin đó là “văn bản tóm tắt nội bộ”.

*Phân tích:* Output AI không tự đáng tin cho HTML parser. Hiển thị bằng text nodes hoặc sanitizer nếu nghiệp vụ thật sự cần rich HTML.

**Tình huống L — CSP tốt nhưng vẫn render raw.** CSP chặn nhiều script, song người dùng chèn được form giả qua HTML injection.

*Phân tích:* CSP không giải quyết mọi hình thức HTML injection/phishing. Giữ ranh giới data→markup bằng output encoding/sanitization.

## 37. Checklist cuối bài

- [ ] Dữ liệu đầu vào có **schema, kiểu, độ dài, normalization và business validation** rõ.
- [ ] Có **authorization** theo principal, resource, tenant và field trước khi trả dữ liệu.
- [ ] Output được xử lý tại **sink cuối**; không coi dữ liệu “đã validate” là HTML/JS/CSS an toàn.
- [ ] Với **HTML text**, dùng template autoescape/HTML text encoder hoặc DOM `textContent`.
- [ ] Với **HTML attribute**, dùng tên attribute cố định, giá trị được quote và encoder thích hợp.
- [ ] Không sinh dynamic unquoted attributes, event-handler attributes hoặc `srcdoc` từ user input.
- [ ] Với **URL**, kiểm tra protocol/scheme và origin/host theo policy, dựng bằng URL API, sau đó encode khi đưa vào HTML attribute.
- [ ] Với **JavaScript**, tránh nối raw string vào source; ưu tiên JSON API, serializer phù hợp hoặc data block đúng ngữ cảnh.
- [ ] Với **CSS**, chỉ cho fixed properties và typed/allowlisted values; không nhận raw stylesheet/declaration.
- [ ] Với **DOM**, không đưa untrusted text vào `innerHTML`/`outerHTML`/`insertAdjacentHTML` hoặc các HTML parsing sinks khác.
- [ ] Nếu cần **rich HTML**, dùng sanitizer được duy trì và HTML allowlist policy; không dùng regex xóa tag.
- [ ] Kiểm tra framework escape hatches: Jinja `safe`, EJS `<%-`, Handlebars triple braces, React `dangerouslySetInnerHTML`, Vue `v-html`.
- [ ] Không encode sẵn HTML entities để lưu như canonical data; tránh double encoding.
- [ ] Không có bước decode/normalize hoặc render raw sau output encoding làm thay đổi ngữ nghĩa an toàn.
- [ ] Đã xem xét Content-Type, response serialization và kênh nhận dữ liệu sau khi trả JSON.
- [ ] CSP/Trusted Types được dùng như **defense in depth**, không phải thay output encoding và URL policy.
- [ ] Có unit test cho HTML text/attr encoder và URL validation theo contract.
- [ ] Có integration/browser test quan sát **DOM structure**, không chỉ chuỗi response hoặc popup.
- [ ] Có test stored XSS, DOM-based XSS, Unicode, encoded input, double-decoding, nested output và các thuộc tính URL.
- [ ] Có test access control độc lập với XSS; user không được xem dữ liệu ngoài tenant dù đã escape.
- [ ] Dữ liệu từ database, CMS, file, đối tác, admin, queue hoặc AI vẫn được coi là **untrusted tại sink**.
- [ ] Mọi thay đổi template, sanitizer, frontend framework, browser/runtime hoặc render pipeline đều có regression tests.

## 38. Ghi nhớ

- **Validation** xác định dữ liệu có **đúng hợp đồng** hay không; **output encoding** xác định dữ liệu có giữ vai trò **literal value tại parser đích** hay không. Hai bước **bổ sung, không thay thế nhau**.
- **Encode tại output sink sau khi dữ liệu được parse/validate**, không HTML-escape mọi input rồi lưu vĩnh viễn dưới dạng entities.
- **HTML text, quoted attribute, URL, JavaScript, CSS và DOM** là các ngữ cảnh khác nhau. Chọn API/encoder theo **ngữ cảnh cuối**, không dùng một hàm `escape` chung.
- **URL policy + attribute encoding** là hai lớp độc lập; HTML-escaping một URL không biến scheme nguy hiểm thành destination được phép.
- **Text-only** nên dùng template autoescape hoặc `textContent`; **rich HTML** cần sanitizer/allowlist phù hợp. Tránh raw HTML sinks nếu chức năng không cần chúng.
- **Double rendering, decode sau encode và tái sử dụng data đã encode ở sai context** có thể xóa tác dụng bảo vệ hoặc làm hỏng dữ liệu.
- **CSP, Trusted Types, least privilege và authorization** là các lớp hỗ trợ; chúng không sửa một HTML/JS sink nhận raw data ngoài ý định.
- Dữ liệu lưu từ DB, nội dung từ AI hay dữ liệu đã qua validation **vẫn cần output encoding** mỗi khi tới HTML/DOM/JS sink mới.
