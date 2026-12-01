# Reflected XSS: khi dữ liệu từ request bị phản chiếu thành mã chạy trong trình duyệt

> **Chương:** XSS và HTML injection  
> **Bài học:** Reflected XSS  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật cốt lõi gồm tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cơ chế **reflected Cross-Site Scripting (reflected XSS)**, nguồn dữ liệu, sink HTML và điều kiện trình duyệt diễn giải dữ liệu thành mã.
2. Phân biệt **reflected XSS**, **stored XSS**, **DOM-based XSS** và **HTML injection không có JavaScript** mà không đánh đồng chúng.
3. Xác định các vị trí phản chiếu input thường gặp: query string, path, form body, search results, trang lỗi, redirect/notification, header hoặc thông tin do upstream trả về.
4. Chọn **output encoding theo đúng context**: HTML text, HTML attribute, JavaScript string, URL attribute, CSS và DOM API.
5. Sử dụng template engine/framework để giữ dữ liệu ở vị trí biến; tránh raw HTML API như `innerHTML`, `dangerouslySetInnerHTML` hay `th:utext` với dữ liệu ngoài.
6. Hiểu vai trò và giới hạn của HTML sanitization, Content Security Policy (CSP), Trusted Types, cookie flags và SameSite.
7. Viết unit, integration và browser tests để xác minh **không có thực thi ngoài ý định**, đồng thời phân biệt lỗi false positive/false negative.
8. Áp dụng threat modeling, least privilege, authorization và quy trình phản ứng khi phát hiện reflected XSS trong sản phẩm.

## 1. Reflected XSS là gì?

**Reflected XSS** là một loại Cross-Site Scripting trong đó dữ liệu do người dùng hoặc nguồn khác cung cấp qua **request** được ứng dụng **đưa ngay vào response** mà không đặt đúng ranh giới giữa dữ liệu và cú pháp của trình duyệt. Nếu response chứa phần dữ liệu ở vị trí HTML/JavaScript có thể thực thi, trình duyệt có thể hiểu nó là markup hoặc code.

Ví dụ một trang tìm kiếm có thể hiển thị:

```text
Bạn đang tìm: laptop
```

Nếu developer tạo HTML bằng cách ghép trực tiếp `q` từ URL vào response, các ký tự như `<`, `>`, dấu nháy hoặc token của một ngôn ngữ nhúng có thể bị trình duyệt hiểu như **cấu trúc**, không chỉ là từ khóa tìm kiếm.

Tên **reflected** nhấn mạnh rằng payload đi từ **request hiện tại vào response hiện tại**, chứ không nhất thiết cần được lưu trong database. Một người dùng có thể bị dẫn tới một liên kết chứa input ngoài ý định, và trình duyệt của họ tải response do website đáng tin phục vụ.

**Điểm quan trọng:** XSS thường thực thi trong **origin và phiên duyệt web của website bị lỗi**, không phải trên máy chủ như SQLi hay server-side template injection. Tùy cấu hình và ứng dụng, hậu quả có thể là đọc nội dung trang, tác động DOM, thực hiện thao tác theo quyền phiên, đánh lừa giao diện hoặc truy cập dữ liệu ứng dụng mà script trong origin được phép.

## 2. Mô hình source → reflection → browser sink

```text
Browser của người dùng
       |
       | URL, query, path, form body, headers
       v
Server route/controller
       |
       | Đọc q, message, error hoặc dữ liệu khác
       v
Tạo HTTP response
       |
       +--------------------------+
       |                          |
       v                          v
Ghép input vào HTML       Template/response API
hoặc JavaScript source     đặt input như data
       |                          |
       v                          v
HTTP response có          Dữ liệu được encode
cú pháp do input tạo      theo output context
       |                          |
       +-------------+------------+
                     |
                     v
              Browser parser
           HTML / JS / URL / CSS
                     |
           +---------+----------+
           |                    |
           v                    v
        Có thể              Hiển thị dữ liệu
      thực thi code         không như mã
```

Một reflected XSS điển hình có đủ các yếu tố:

1. **Source không tin cậy:** ví dụ tham số `q` từ URL.
2. **Dataflow:** server nhận rồi chuyển/biến đổi giá trị.
3. **Sink:** vị trí xuất HTML, attribute, script, URL hoặc một chuỗi được browser parse như markup.
4. **Thiếu phòng vệ theo context:** output được đặt nguyên văn hoặc encode sai context.
5. **Điều kiện thực thi:** browser gặp cú pháp hoạt động và các chính sách bảo vệ còn cho phép hành vi đó.

**Chỉ có reflection không chứng minh XSS.** Một trang hiển thị nguyên văn `<b>test</b>` thành text là phản chiếu dữ liệu nhưng có thể an toàn. Muốn kết luận phải kiểm tra **vị trí trong response và cách browser diễn giải**.

## 3. Reflected XSS khác các loại XSS khác như thế nào?

| Loại | Dữ liệu đi từ đâu đến sink? | Thời điểm phát sinh | Điểm kiểm tra |
|---|---|---|---|
| **Reflected XSS** | Request hiện tại → response hiện tại | Khi URL/form được truy cập/gửi | Server-side output context |
| **Stored XSS** | Input → DB/cache/queue → response về sau | Khi người khác xem bản ghi đã lưu | Nơi lưu dữ liệu và nơi render |
| **DOM-based XSS** | JavaScript phía client đọc nguồn như URL/hash rồi gán vào DOM sink | Khi client script thao tác DOM | Source/sink trong trình duyệt |
| **HTML injection** | Dữ liệu thành markup ngoài ý muốn | Khi browser parse HTML | Có thể không có script execution nhưng vẫn sai giao diện |
| **SSTI** | Dữ liệu thành cú pháp của template engine trên server | Khi server biên dịch/render source | Template source vs context data |

Các nhánh **không loại trừ nhau**:

- Server có thể phản chiếu một chuỗi vào HTML rồi client JavaScript đưa chuỗi đó qua `innerHTML`.
- Dữ liệu từng đi qua request rồi lưu trong database; khi hiển thị về sau đó là stored XSS ở đường hiện tại.
- Một template engine server bị SSTI có thể tạo HTML chứa XSS; đó là hai interpreter và hai trust boundary khác nhau.

Trong bài này, **reflected XSS** là trọng tâm, còn DOM XSS và stored XSS được dùng để chỉ ra những ranh giới liền kề cần kiểm thử.

## 4. Trình duyệt là interpreter, không phải nơi hiển thị text đơn thuần

HTTP response có thể được trình duyệt phân tích qua nhiều bộ parser:

- **HTML parser:** tags, attributes, entities và cấu trúc DOM.
- **JavaScript parser:** nội dung `<script>`, event handlers, code source do script loader nhận.
- **URL parser:** giá trị của `href`, `src`, `action` và các URL-related attributes.
- **CSS parser:** style attributes, stylesheets, selectors và URL references.
- **SVG/MathML/HTML foreign content:** có grammar và behavior riêng.
- **DOM APIs:** `innerHTML` và các API khác có thể khiến chuỗi lại được parse như markup.

Một giá trị `<` an toàn trong JavaScript string chưa chắc an toàn nếu đang nằm trong HTML text. Một chuỗi đã escape cho HTML text chưa chắc đủ an toàn khi nhúng vào JavaScript literal hoặc URL attribute.

**Phòng vệ phải đặt tại output sink, đúng ngữ cảnh**, không phải chỉ gọi một hàm `sanitize(input)` khi nhận request rồi dùng chuỗi ở mọi nơi.

## 5. Ví dụ đầu tiên: trang tìm kiếm tự ghép HTML

Giả sử Node.js/Express có endpoint tìm kiếm:

```javascript
app.get("/search", (req, res) => {
  const q = req.query.q || "";
  res.type("html").send(
    "<h1>Kết quả tìm kiếm</h1>" +
    "<p>Bạn đang tìm: " + q + "</p>"
  );
});
```

Nếu `q` là string, server ghép nó vào **HTML text context** mà không encode. Ví dụ trong môi trường kiểm thử:

```text
/search?q=%3Cb%3Eprobe%3C%2Fb%3E
```

Sau khi decode, dữ liệu mang dạng `<b>probe</b>`. Response unsafe có thể tạo một phần tử `<b>` thật, thay vì hiển thị literal `<b>probe</b>`.

Đây là **HTML injection signal** hữu ích để xác định ranh giới dữ liệu/markup. Nó **chưa tự chứng minh JavaScript execution**. Khi review, nếu browser còn diễn giải được event-handler hoặc script-capable markup do input tạo, ảnh hưởng có thể tiến tới XSS.

Một giá trị dạng script chỉ nên dùng **probe vô hại trong local/staging được phép**, không cần triển khai hành vi đọc cookie, gửi request tới bên ngoài hay thay đổi tài nguyên thật.

### 5.1. Phiên bản đúng cho HTML text context

```javascript
const escapeHtml = require("escape-html");

app.get("/search", (req, res) => {
  const q = req.query.q;

  if (typeof q !== "string" || q.length > 200) {
    return res.status(400).json({
      error: "Invalid search query"
    });
  }

  const safeText = escapeHtml(q);

  res.type("html").send(
    "<h1>Kết quả tìm kiếm</h1>" +
    "<p>Bạn đang tìm: " + safeText + "</p>"
  );
});
```

`escape-html` ở đây là ví dụ thư viện chuyên encode **HTML text**. Với một ứng dụng thực tế, ưu tiên **template engine/framework có escaping mặc định** thay vì tự ghép HTML string.

Sau encoding, đầu vào `<b>probe</b>` có thể xuất hiện trong HTML source dưới dạng `&lt;b&gt;probe&lt;/b&gt;` và được hiển thị như **text**. Browser sẽ không tạo phần tử `b` từ giá trị đó trong vị trí text bình thường.

**Quan trọng:** hàm encoding trên không phải giải pháp tổng quát cho JavaScript source, URL schemes, CSS hoặc DOM sink khác.

## 6. Các nguồn phản chiếu input thường gặp

Một số nguồn ít được chú ý hơn query parameter:

| Nguồn | Ví dụ trong ứng dụng | Lỗi dễ xuất hiện |
|---|---|---|
| **Query string** | `?q=...`, `?sort=...`, `?message=...` | Hiển thị giá trị search/filter raw |
| **Path parameter** | `/products/:slug`, `/users/:name` | Gắn slug vào title hoặc breadcrumb |
| **Form body** | Trang báo lỗi form/validation | In lại giá trị người dùng nhập không encode |
| **HTTP headers** | User-Agent, Referer, forwarded headers | Trang debug, admin console, log viewer echo header |
| **Error message** | Internal error code, failed request detail | Gắn message/raw exception vào HTML |
| **Redirect status page** | “Đang chuyển đến …” | Hiển thị URL đích không encode/không allowlist |
| **Proxy/upstream content** | Tên file, metadata do service trả | Gán sai mức độ tin cậy cho dữ liệu upstream |
| **Localization placeholder** | Thay từ khóa trong bản dịch | Ghép raw HTML vào template/i18n output |
| **Import/config** | Tên report được gửi qua request | Đọc lại và render trực tiếp |

Một nguồn có vẻ “nội bộ” vẫn có thể chứa nội dung bắt nguồn từ người dùng hoặc hệ thống ngoài. Trust boundary nằm ở **tính đáng tin của giá trị đối với sink**, không chỉ tên biến hay việc dữ liệu đã qua một service khác.

## 7. Điều kiện nào khiến reflection trở thành XSS?

Một chuỗi phản chiếu cần đi qua một số điều kiện trước khi kết luận XSS:

1. Dữ liệu thật sự được đưa tới **response hoặc DOM** mà browser phân tích.
2. Vị trí dữ liệu cho phép nó tác động **HTML/JS syntax**, không chỉ text.
3. Output escaping/sanitization không ngăn cú pháp đó.
4. Browser và những policy đang áp dụng (như CSP) cho phép hành vi có liên quan.
5. Đường tấn công và người dùng mục tiêu có thể tiếp cận request/response theo threat model.

Ví dụ:

- Response có `Content-Type: text/plain` với dữ liệu như text thường có xử lý khác `text/html`; nhưng cần kiểm tra MIME type thực tế và cơ chế sniffing.
- Nếu HTML đã escape `<` thành `&lt;` trong text context, chuỗi không còn là tag.
- Nếu input được gắn qua `textContent`, browser tạo text node thay vì parse markup.
- Nếu input nằm trong `innerHTML`, browser sẽ parse markup; việc JS có chạy hay không phụ thuộc cách markup được tạo và chính sách trình duyệt, nhưng đây vẫn là sink không an toàn cho dữ liệu ngoài.

**Không dùng một phản hồi HTTP `200` hoặc sự xuất hiện của từ `script` trong response làm bằng chứng đủ để kết luận XSS.** Phải xem cách parser thực sự xử lý vị trí đó.

## 8. Context 1: HTML text node

Ví dụ:

```html
<p>Từ khóa: USER_VALUE</p>
```

Nếu `USER_VALUE` là dữ liệu chưa tin cậy, ký tự như `&`, `<`, `>`, dấu nháy theo nhu cầu cần được encode bởi thư viện phù hợp, để không tạo markup ngoài ý định.

Mẫu đúng trong Jinja2:

```jinja2
<p>Từ khóa: {{ query }}</p>
```

Khi **autoescape HTML** được bật đúng, `query` được đặt vào text context dưới dạng dữ liệu.

Mẫu không nên dùng:

```jinja2
<p>Từ khóa: {{ query | safe }}</p>
```

Filter `safe` trong Jinja2/MarkupSafe đánh dấu nội dung được tin là safe HTML; nếu `query` đến từ user, nó có thể **bỏ qua encoding**. Việc template chạy qua server không tự bảo đảm phản chiếu input an toàn.

Mẫu tốt với DOM:

```javascript
const target = document.querySelector("#search-term");
target.textContent = queryFromUser;
```

`textContent` biểu diễn một chuỗi như text trong DOM. Nó khác `innerHTML`:

```javascript
// Không dùng với dữ liệu ngoài chưa qua policy HTML sanitization.
target.innerHTML = queryFromUser;
```

**Với yêu cầu chỉ hiển thị text, dùng text API là lựa chọn rõ ràng nhất.**

## 9. Context 2: HTML attribute value

Một trang có thể phản chiếu query vào thuộc tính `value`:

```html
<input name="q" value="USER_VALUE">
```

Nếu developer ghép input vào markup không encode, ký tự dấu nháy kép có thể làm **kết thúc attribute value** và chuyển phần còn lại sang cấu trúc attribute mới. Đó là tình huống **attribute breakout**.

Trong template HTML, hãy:

- Đặt attribute trong dấu nháy.
- Dùng template engine **attribute encoding phù hợp** (bao gồm ít nhất xử lý `&`, `<`, dấu nháy phù hợp).
- Không xây dựng **tên attribute** từ user input.
- Không tạo event-handler attributes `onclick`, `onerror`... từ dữ liệu ngoài.
- Không đưa raw HTML string vào HTML parser khi chỉ muốn thay giá trị.

Jinja2:

```jinja2
<form action="/search">
  <input type="search" name="q" value="{{ query }}">
</form>
```

Trong browser, khi có element đã tồn tại:

```javascript
const input = document.querySelector('input[name="q"]');
input.value = queryFromUser;
```

Ở đây `value` là **DOM property chứa dữ liệu**, không phải text của HTML source. Việc set property thích hợp thường tránh phải tự escape quote.

**Không dùng các string trong HTML như `<div USER_VALUE>` rồi tự escape theo text context**, vì input ở vị trí **tên attribute/cấu trúc** không phải một giá trị attribute được encode an toàn. Cần allowlist cấu trúc.

## 10. Context 3: URL trong href, src và action

Một số trang phản chiếu URL:

```html
<a href="USER_URL">Xem kết quả</a>
```

HTML attribute encoding chỉ giải quyết việc giá trị **thoát khỏi dấu nháy**; nó **không xác nhận URL có scheme/đích an toàn**. URL có thể sử dụng scheme hoặc đích mà sản phẩm không cho phép.

Ví dụ chính sách cho một liên kết nội bộ:

- Chỉ cho phép đường dẫn tương đối trong ứng dụng theo hợp đồng.
- Hoặc chỉ cho phép `https:` với hostname nằm trong allowlist tin cậy, không tự đưa vào URL redirect tùy ý.
- Kiểm tra URL bằng **URL parser phù hợp**, không chỉ substring hoặc regex đơn giản.
- Nếu liên kết tới site ngoài, xử lý open redirect, phishing và các thuộc tính `rel` tương ứng khi mở tab mới.
- HTML attribute value vẫn phải được encode hoặc set bằng DOM API phù hợp.

Ví dụ Node.js chỉ cho phép đường dẫn tới danh mục nội bộ theo ID số:

```javascript
function productHref(rawId) {
  if (!/^[0-9]{1,12}$/.test(rawId)) {
    throw new Error("Invalid product ID");
  }

  return "/products/" + encodeURIComponent(rawId);
}
```

Vì target path do server chọn, user không thể đổi sang scheme khác. Đây là **validation + URL construction** theo nghiệp vụ, không thay cho HTML attribute encoding nếu sau đó chèn URL vào HTML source.

**Dùng `encodeURIComponent` để tạo từng URL component**, không lấy nó làm HTML encoding hoặc cách sửa một full URL không đáng tin.

## 11. Context 4: JavaScript embedded trong HTML

Mẫu sai:

```html
<script>
  const query = 'USER_VALUE';
</script>
```

Dữ liệu được đưa trực tiếp vào **JavaScript string literal** và đồng thời nằm trong một **HTML script element**. Có hai parser liên quan: HTML parser quyết định ranh giới `<script>`, sau đó JavaScript parser xử lý nội dung.

Một giải pháp thiếu an toàn là tự thay dấu nháy và kết luận đã đủ. Dù literal JavaScript có escaping đúng, nếu dữ liệu tạo một chuỗi đóng `</script>` trong HTML source, HTML parser vẫn có thể kết thúc script element theo grammar riêng.

**Ưu tiên không nhúng dữ liệu request trực tiếp vào executable JavaScript source.** Thay vào đó:

- Render dữ liệu trong HTML text/attribute đã encode rồi đọc qua DOM API.
- Hoặc gửi dữ liệu dưới dạng JSON từ endpoint riêng với `Content-Type: application/json` và xử lý bằng JS sau khi fetch.
- Nếu bắt buộc nhúng JSON vào `<script>`, dùng **serialization và escaping phù hợp cả HTML script context**, không chỉ `JSON.stringify` thuần.

Ví dụ HTML trang được render bằng template engine:

```html
<div id="search-term" data-query="TEMPLATE_ESCAPED_VALUE"></div>
```

JS:

```javascript
const el = document.getElementById("search-term");
const query = el.dataset.query;
document.getElementById("label").textContent = query;
```

Trong ví dụ, `TEMPLATE_ESCAPED_VALUE` là placeholder **do engine encode như HTML attribute value**. `dataset` cho JS đọc dữ liệu, không eval nó.

**Không dùng `eval` hoặc `new Function` để parse dữ liệu** vì điều đó tạo thêm một interpreter/capability ngoài ý định.

## 12. Context 5: JSON response và client rendering

Một backend API có thể trả:

```json
{
  "query": "<b>probe</b>",
  "results": []
}
```

Nếu body được phục vụ với JSON content type phù hợp, đó là **dữ liệu JSON**, không tự động thành HTML/XSS. Nhưng khi client làm:

```javascript
const data = await response.json();
document.getElementById("query").innerHTML = data.query;
```

thì dữ liệu lại đi vào **DOM HTML parser** và có thể tạo HTML injection hoặc DOM XSS. Đây là lý do cần theo dõi dataflow **sang sink cuối cùng**.

Mẫu đúng:

```javascript
const data = await response.json();
document.getElementById("query").textContent = data.query;
```

Các lớp nên dùng cùng nhau:

- API kiểm tra kiểu/kích thước dữ liệu và trả JSON đúng content type.
- Client đặt text bằng `textContent`/framework escaping.
- Hạn chế API raw HTML và các code paths có thể đánh dấu dữ liệu là trusted.
- Xác thực người dùng và quyền trên kết quả API độc lập với XSS prevention.

JSON encoding giúp hợp lệ hóa dữ liệu theo JSON grammar. **JSON data không đồng nghĩa an toàn khi sau đó được đưa qua `innerHTML`, script source, CSS hoặc URL sink.**

## 13. Context 6: CSS và style

Ví dụ không nên tự ghép input vào:

```html
<div style="color: USER_COLOR">Nội dung</div>
```

CSS có grammar riêng. Một giá trị CSS có thể tác động tới URL references, tài nguyên tải về, bố cục và khả năng che phủ giao diện tùy property/browser. CSS injection không đồng nghĩa mọi trường hợp đều thực thi JavaScript trên trình duyệt hiện đại, nhưng nó vẫn có thể gây hại hoặc mở sink khác.

Nếu sản phẩm cho người dùng chọn màu, **dùng allowlist/kiểu dữ liệu hẹp**:

```javascript
const COLORS = Object.freeze({
  red: "#b91c1c",
  blue: "#1d4ed8",
  green: "#15803d"
});

function allowedColor(choice) {
  if (!Object.prototype.hasOwnProperty.call(COLORS, choice)) {
    throw new Error("Unsupported color");
  }
  return COLORS[choice];
}
```

Thay vì cho user gửi raw CSS expression hoặc stylesheet, server tự map từ enum. Browser-side có thể dùng `element.style.color = allowedColor(choice)`; vẫn cần authorization và đảm bảo CSS property/selector do code tin cậy chọn.

**HTML encoding không đủ cho CSS context.** Đối với CSS/JS/URL nhiều trường hợp, phòng vệ tốt nhất là **tránh đặt dữ liệu vào ngôn ngữ ấy** hoặc dùng API chuyên biệt và allowlist.

## 14. Context 7: SVG, MathML và các HTML subcontexts

Trong HTML, một số element/attribute mang ngữ nghĩa đặc biệt:

- `svg` và các phần tử SVG.
- `math` và MathML.
- `iframe`, `object`, `embed`.
- `srcdoc`, `style`, `template`.
- Event-handler attributes.
- URL-bearing attributes như `href` hoặc `src`.

Một sanitizer chỉ dùng regex loại bỏ chuỗi `<script>` không hiểu đầy đủ HTML parser và các namespace/subcontext này. Nhiều payload không cần một `<script>` tag trực tiếp để gây hành vi không mong muốn.

Nếu nghiệp vụ chỉ cần **text**, đừng chấp nhận bất kỳ HTML nào. Nếu cần **rich HTML**, sử dụng sanitizer chuyên dụng, được duy trì và cấu hình với **allowlist tag/attribute/protocol**, kiểm thử đúng môi trường render.

Hạn chế việc cho phép iframe/embed/SVG phức tạp nếu không có nhu cầu sản phẩm. Một văn bản HTML hợp lệ **không đồng nghĩa đã an toàn** cho mọi chế độ sử dụng hoặc trình duyệt.

## 15. HTML entity và double-encoding

Khi trả HTML, việc encode cần xảy ra **tại sink**, không phải nhiều lần một cách mù quáng.

Ví dụ đầu vào là string:

```text
A&B <C>
```

Trong HTML text context, output source có thể là:

```html
A&amp;B &lt;C&gt;
```

Trình duyệt hiển thị văn bản `A&B <C>` thay vì tạo element `C`.

Nếu ứng dụng đã lưu encoded string vào DB rồi template engine lại encode lần nữa, có thể hiển thị `&amp;lt;` thay vì dấu `<`. Điều này là lỗi tính đúng đắn và có thể làm developer tìm cách **tắt escaping** toàn cục — một phản ứng nguy hiểm.

Khuyến nghị:

1. Lưu dữ liệu theo **dạng gốc hợp lệ** với schema/encoding được định nghĩa.
2. Áp dụng output encoding **một lần tại từng sink**, đúng context.
3. Không đánh dấu dữ liệu là `safe` vì “đã escape ở đầu vào” khi chưa biết context cuối.
4. Nếu chuyển HTML sang JavaScript, URL hoặc attribute context, xác định lại phép mã hóa tương ứng.
5. Viết test cả **security** và **display fidelity** để không tạo động lực bỏ encoding vì lỗi hiển thị.

**Normalization và URL decoding** có thể xảy ra trước khi dữ liệu tới sink. Test giá trị **sau khi các tầng parse/transform hoàn tất**, không chỉ byte URL ban đầu.

## 16. Input validation giúp gì và không giúp gì?

Validation cần kiểm tra kiểu, độ dài, enum, định dạng, permission và tính hợp lệ nghiệp vụ. Ví dụ:

- `sort` chỉ nhận `price` hoặc `date`.
- `page` là số nguyên an toàn trong khoảng xác định.
- `locale` nằm trong enum được hỗ trợ.
- `q` là string, giới hạn số ký tự và kích thước byte.

Validation giúp thu hẹp dữ liệu nhưng **không thay output encoding**:

- Một tên người có dấu nháy hoặc ký tự `<` có thể là dữ liệu hợp lệ.
- Một regex “chỉ chữ và số” có thể không đáp ứng nhu cầu tiếng Việt hoặc nội dung tự do.
- Một chuỗi lọt qua validator vẫn có thể nguy hiểm nếu được đưa vào `innerHTML` hoặc JavaScript source.
- Một data field được giới hạn 100 ký tự vẫn có thể thay cú pháp HTML nếu không encode.

Thiết kế đúng theo lớp:

```text
Request parsing / type validation
             |
             v
Authorization / business rules
             |
             v
Data model
             |
             v
Context-aware output encoding or safe DOM API
             |
             v
Browser parser
```

**Cấm ký tự nguy hiểm** thường là phòng vệ yếu vì không thể có blacklist chung cho toàn bộ HTML, JavaScript, URL, CSS và các transformation khác.

## 17. Template engine và framework rendering an toàn hơn

### 17.1. Python Flask/Jinja2

Trong Flask, mẫu thường dùng:

```python
from flask import Flask, render_template, request, abort

app = Flask(__name__)

@app.get("/search")
def search():
    q = request.args.get("q", "")
    if len(q) > 200:
        abort(400)
    return render_template("search.html", query=q)
```

File `templates/search.html` do dự án quản lý:

```jinja2
<h1>Tìm kiếm</h1>
<p>Bạn đang tìm: {{ query }}</p>
<input name="q" value="{{ query }}">
```

Với HTML templates, Jinja2/Flask thường autoescape theo cấu hình phù hợp. Không tắt autoescape hoặc dùng `|safe` cho dữ liệu request nếu không có HTML sanitization và lý do nghiệp vụ rõ.

**Phân biệt thêm SSTI:** nếu developer dùng `render_template_string("<p>" + q + "</p>")`, dữ liệu có thể được hiểu như **Jinja2 template source trên server**, không chỉ reflected XSS. Hai lỗi có sink khác nhau và cần được đánh giá riêng.

### 17.2. React

React escape text interpolation và attribute values thông thường:

```jsx
function SearchHeading({ query }) {
  return (
    <section>
      <h1>Tìm kiếm</h1>
      <p>Bạn đang tìm: {query}</p>
      <input value={query} readOnly />
    </section>
  );
}
```

Trong JSX này, `query` là một giá trị, không được parse thành HTML bởi text interpolation. Tuy nhiên:

```jsx
// Dễ gây XSS nếu query là HTML chưa đáng tin.
<div dangerouslySetInnerHTML={{ __html: query }} />
```

`dangerouslySetInnerHTML` cố ý đưa raw HTML vào DOM. Chỉ dùng khi có nhu cầu rich HTML thật và input được xử lý bằng **sanitizer phù hợp trước khi tới sink**.

React không tự đảm bảo mọi URL được chọn an toàn ở mọi phiên bản/context. Hãy dùng URL validation/allowlist cho navigation/resource URLs và tránh tạo component/prop nguy hiểm từ object request tùy ý.

### 17.3. Vue và Angular

Với Vue:

- `{{ value }}` trong template thông thường hiển thị text đã escape.
- `v-text` đặt text.
- `v-html` render raw HTML và cần chính sách sanitize nếu dữ liệu ngoài.

Với Angular:

- Interpolation và các bindings có cơ chế bảo vệ theo context.
- Các API **bypass security trust** hoặc DOM thao tác trực tiếp có thể vô hiệu hóa phòng vệ.
- Không dùng `bypassSecurityTrustHtml` để “sửa lỗi hiển thị” đối với dữ liệu chưa tin cậy.

Framework giúp giảm XSS ở **cách sử dụng mặc định**, nhưng các escape hatches và custom integrations vẫn phải review.

## 18. Java/Spring/Thymeleaf: text vs unescaped HTML

Một ứng dụng Spring dùng Thymeleaf có thể xuất dữ liệu:

```html
<p th:text="'Bạn đang tìm: ' + ${query}">placeholder</p>
```

`th:text` dùng để xuất nội dung như text được escape theo context phù hợp. Ngược lại:

```html
<!-- Cần tránh với query từ request chưa tin cậy -->
<p th:utext="${query}">placeholder</p>
```

`th:utext` tạo nội dung unescaped, phù hợp chỉ khi có rich HTML đáng tin/đã sanitize theo policy.

Trong Spring controller, truyền `query` vào model:

```java
@GetMapping("/search")
public String search(
        @RequestParam(defaultValue = "") String q,
        Model model) {

    if (q.length() > 200) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Invalid query"
        );
    }

    model.addAttribute("query", q);
    return "search"; // Tên view do server cố định.
}
```

Đây là ví dụ đơn giản; cần imports/framework configuration đúng phiên bản. Người dùng không được phép chọn raw view name/fragment/template expression nếu chức năng chỉ là search. Dynamic view name không được kiểm soát còn có rủi ro riêng về template/fragment selection.

**Output encoding bảo vệ browser parser; Spring model binding không tự biến dữ liệu HTML thành an toàn nếu cuối cùng dùng raw HTML rendering.**

## 19. Reflected XSS trong trang lỗi

Các trang lỗi thường đưa input chưa tin cậy vào HTML:

```text
Không tìm thấy trang: /search?q=...
Giá trị không hợp lệ: ...
Yêu cầu đến từ URL: ...
```

Ví dụ Node/Express sai:

```javascript
app.use((req, res) => {
  res.status(404).type("html").send(
    "<h1>Không tìm thấy</h1>" +
    "<p>" + req.originalUrl + "</p>"
  );
});
```

`req.originalUrl` có thể chứa path/query do client kiểm soát. Nếu ghép raw vào HTML, trang 404 có thể trở thành một nơi phản chiếu payload.

Thiết kế tốt hơn:

- Trả trang lỗi **cố định**, không in lại raw URL nếu không cần.
- Nếu cần hiển thị đường dẫn, encode trong HTML text.
- Không trả stack trace, exception message hay raw header vào HTML công khai.
- Dùng correlation/request ID do server kiểm soát và log có cấu trúc.
- Kiểm soát cả trang lỗi của reverse proxy, API gateway hoặc framework fallback.

Trang lỗi là một **code path riêng**, có thể bỏ qua template/encoding mà controller thông thường đã sử dụng.

## 20. Reflected XSS trong breadcrumb, search suggestion và thông báo

Các vị trí UI hay phản chiếu input:

- Dòng `Kết quả cho “…”`.
- Breadcrumb cho path slug hoặc tên danh mục.
- Tên file vừa upload vào trang kết quả.
- Notification như `Không tìm thấy sản phẩm ...`.
- Preview URL, tags, filter chips.
- Tên người dùng trong thông báo đăng nhập/lỗi.
- Trang gợi ý sửa lỗi hoặc nhập lại form.

Một trang có thể encode đúng ở heading nhưng sai ở **tooltip/attribute**:

```html
<h1>Tìm kiếm: ESCAPED_TEXT</h1>
<button title="RAW_QUERY">Thông tin</button>
```

Hoặc có điểm an toàn ở server nhưng bị client JS tạo DOM không an toàn:

```javascript
// Từ query string, đưa thẳng vào HTML sink phía client.
const query = new URLSearchParams(location.search).get("q");
document.getElementById("chip").innerHTML = query;
```

Đây là **DOM-based XSS** ở code client, dù source là cùng query parameter. Cần test **tất cả vị trí hiển thị và mọi bước render**, không chỉ một nơi nhìn thấy đầu tiên.

## 21. CSP: một lớp phòng vệ, không thay output encoding

**Content Security Policy (CSP)** cho phép website khai báo nguồn và kiểu nội dung có thể thực thi/tải về. Với cấu hình cẩn thận, CSP có thể làm giảm tác động của nhiều dạng XSS.

Ví dụ một policy định hướng cho ứng dụng có script được deploy theo file tĩnh:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Đây là **ví dụ khởi điểm**, không phải policy production áp dụng ngay: nguồn CDN, nonce/hash, dynamic imports, report-only rollout, worker, styles, forms và các resource khác cần được đánh giá theo ứng dụng.

Một số nguyên tắc:

- Tránh `'unsafe-inline'` trong `script-src` nếu có thể; nó nới lỏng bảo vệ với inline script/event handlers.
- Dùng nonce/hash hoặc strict CSP theo mô hình phù hợp với app.
- `object-src 'none'` giảm bề mặt plugin object; `base-uri` bảo vệ base URL; `frame-ancestors` liên quan clickjacking và phải được đặt trong response header.
- Kiểm tra thực tế trên trình duyệt được hỗ trợ và theo dõi violation reports **không chứa dữ liệu riêng tư quá mức**.
- CSP có thể cấu hình sai hoặc không ngăn mọi loại tác động HTML injection/phishing.
- **Một lỗi XSS vẫn phải sửa tại sink** dù CSP hiện tại làm payload thử không chạy.

Không coi việc “probe không bật alert vì CSP” là chứng cứ mã render an toàn. Phải kiểm tra **DOM tạo ra, output encoding và chính sách** riêng.

## 22. Trusted Types: giới hạn một số DOM XSS sinks

**Trusted Types** là cơ chế browser hỗ trợ chính sách kiểu cho một số DOM injection sinks, giúp ngăn việc đưa raw string vào các API cần trusted HTML/script-related values trong những môi trường được hỗ trợ.

Ví dụ header triển khai theo giai đoạn:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

Cần hiểu:

- Hỗ trợ và hành vi khác nhau giữa browser, phiên bản và API.
- Trusted Types tập trung vào **một số DOM sinks**, không tự động sửa reflected XSS nằm sẵn trong server-rendered HTML.
- Policy tạo `TrustedHTML` phải thực sự áp HTML sanitization đúng; một policy chỉ `return input` sẽ làm vô hiệu ý nghĩa bảo vệ.
- Dùng `Report-Only` khi khám phá các vi phạm trước khi enforcement theo kế hoạch.
- Không cho mọi thành phần tự tạo policy tùy ý hoặc dùng default policy chỉ để “cho ứng dụng chạy lại”.

Trusted Types là lớp **defense in depth** cho DOM rendering, không thay safe server templates và context-aware output encoding.

## 23. HTML sanitization: chỉ khi cần rich content

Nếu sản phẩm thật sự cho người dùng nhập nội dung có định dạng, ví dụ mô tả sản phẩm với `<b>`, `<i>` và `<a>`, **escape toàn bộ HTML** sẽ làm mất chức năng. Khi đó dùng một **HTML sanitizer chuyên dụng**.

Các yêu cầu:

1. Có allowlist **tags và attributes** tối thiểu.
2. Lọc URL schemes và thuộc tính liên quan link/media.
3. Không cho event-handler attributes, arbitrary scripts hoặc risky embeds.
4. Xử lý SVG/MathML, parser quirks, entities và HTML nesting theo thư viện phù hợp.
5. Dùng sanitizer **được duy trì, đúng phiên bản/runtime**.
6. Không tự viết sanitizer bằng regex.
7. Đảm bảo dữ liệu sau sanitize không bị **biến đổi tiếp** thành HTML không an toàn bởi các thư viện khác.
8. Nếu rich content được dùng ở nhiều context, sanitize/encode theo **đích xuất cụ thể**.

Trong browser, ví dụ một số hệ thống có thể dùng DOMPurify để sanitize HTML trước khi set `innerHTML`, với policy và version được kiểm tra. Với server-side sanitization, cần thư viện/DOM implementation được hỗ trợ và không dùng một HTML parser không đáng tin.

**Đối với reflected search query hoặc tên người dùng, thường không cần rich HTML**: dùng text encoding/safe DOM API đơn giản hơn nhiều.

## 24. Cookie flags, session và tác động XSS

Reflected XSS có thể xuất hiện trong một ứng dụng đã có HTTPS, login, CSRF token và session cookies.

Các biện pháp giảm tác động:

- `HttpOnly` giúp ngăn JavaScript đọc **cookie đó** qua `document.cookie`.
- `Secure` giới hạn cookie gửi qua kênh phù hợp HTTPS.
- `SameSite` giúp giảm một số nguy cơ cross-site request, tùy chế độ và ngữ cảnh.
- CSRF protection kiểm tra các request thay đổi trạng thái theo chính sách.
- Phân quyền ở server kiểm tra actor/action/resource thay vì tin dữ liệu UI.

Nhưng **không có biện pháp nào làm reflected XSS biến mất**:

- Script chạy trong origin của ứng dụng thường có thể gửi những request được browser tự kèm cookie phiên mà nó không đọc được.
- Nó có thể đọc dữ liệu hiển thị hoặc một số API response mà user có quyền, tùy Same-Origin Policy/CORS.
- Nó có thể thay giao diện hoặc dẫn người dùng tới thao tác ngoài ý định.
- Một CSRF token xuất hiện trong DOM có thể bị script cùng origin truy cập, tùy thiết kế.

Do đó, đánh giá rủi ro XSS dựa trên **quyền thực của phiên và tài nguyên có thể tiếp cận**, không chỉ câu hỏi “có đọc được cookie không?”.

## 25. Reflected XSS và authorization đa tenant

Một trang tìm kiếm đa tenant có thể encode đúng query nhưng vẫn lộ kết quả của tenant khác. Ngược lại, một reflected XSS có thể lợi dụng **quyền hiện có** của người dùng đang xem trang.

Ví dụ:

```text
User thuộc tenant A mở link /search?q=...
           |
           v
Server render kết quả của tenant A
           |
           v
Input q không được encode
           |
           v
Script ngoài ý định chạy trong origin ứng dụng
           |
           v
Có thể tương tác với giao diện/API theo quyền phiên A
```

Phòng vệ theo lớp:

1. **Output encoding:** ngăn q biến thành cú pháp thực thi.
2. **Authorization:** chỉ trả dữ liệu trong scope của caller/tenant.
3. **API permission checks:** không dựa vào việc UI ẩn nút để kiểm soát thao tác.
4. **CSP và browser controls:** giảm bề mặt khi còn lỗi.
5. **Audit/rate limits:** giám sát hành vi bất thường, không thay quyền.
6. **Data minimization:** UI/API chỉ trả trường cần thiết, không đặt secrets vào trang.

Nếu user thuộc role admin, tác động của XSS có thể khác đáng kể so với user có ít quyền. Threat model cần xét cả **phiên người dùng bị ảnh hưởng**, không chỉ request của người tạo input.

## 26. Cách kiểm thử reflected XSS có trách nhiệm

Chỉ kiểm thử trên **ứng dụng/môi trường được phép**, ưu tiên local/staging với dữ liệu giả lập. Một quy trình gồm:

1. Xác định route cần kiểm thử và vị trí đầu vào `q`, `name`, `message`...
2. Tạo **marker vô hại** dễ nhận biết, ví dụ `XSS_MARKER_001`.
3. Xem phản hồi HTML **thực tế**, không chỉ DOM sau khi JavaScript thay đổi.
4. Kiểm tra marker nằm trong **text node, attribute, script, URL** hay một context khác.
5. Thử một input có HTML markup vô hại như `<b>probe</b>` để xem browser có tạo node ngoài ý định không.
6. Kiểm tra encoder/framework sử dụng và **ngữ nghĩa input sau URL decoding**.
7. Nếu cần xác định khả năng thực thi trong sandbox, dùng một hành vi hoàn toàn vô hại và kiểm soát, không thử truy cập dữ liệu hay thực hiện request ra ngoài.
8. Ghi lại source, sink, context, HTTP headers, CSP và các transformations.
9. Sửa sink theo context, không chỉ chặn marker đã dùng.
10. Tạo test hồi quy tự động với nhiều context và dữ liệu đặc biệt.

**Không gửi link/payload tới người dùng không đồng ý, không quét website bên thứ ba và không dùng thử nghiệm có khả năng đọc hoặc gửi dữ liệu nhạy cảm.** Các ví dụ học tập có thể dùng HTML marker thay vì thực thi JavaScript để minh họa đa số nguyên nhân.

## 27. Ma trận test theo context

| Test case | Sink | Kỳ vọng |
|---|---|---|
| `q=hello` | HTML text | Hiển thị đúng text |
| `q=<b>probe</b>` | HTML text | Hiển thị literal, không tạo element `b` mới |
| `q=O'Reilly` | Attribute value | Giữ đúng giá trị; không phá markup |
| `q="quoted"` | Attribute value | Không tạo attribute ngoài ý định |
| `q=&<>"'` | HTML text/attribute | Encode theo vị trí |
| `q={{ 7*7 }}` | Server template | Dữ liệu không thành template source (SSTI check riêng) |
| `q=<script>...` | HTML text | Không tạo script element từ input |
| `q=javascript:...` | URL attribute | Bị từ chối/không dùng như scheme không được phép |
| `q=../path` | Template/file path | Không chọn file/template ngoài quyền |
| `q=URL-encoded markup` | HTTP query | Được decode đúng một lần theo request parser và encode ở sink |
| Input Unicode, emoji, dấu tiếng Việt | Text/attribute | Không mất dữ liệu, không tắt encoding |
| Input rỗng hoặc quá dài | Validation | Theo contract, không tạo fallback unsafe |
| Raw HTML trong `innerHTML` | DOM | Không được dùng nếu chỉ cần text |
| Response `Content-Type: text/html` | Browser | Content/encoding đúng |
| Response `Content-Type: application/json` | Client JS | Không đưa string qua unsafe DOM sink |
| Trang lỗi 404 có raw URL | HTML error | Không có reflection không encode |
| CSP enforcement | Response headers/browser | Không xem CSP thay việc sửa source |
| Cookie HttpOnly/SameSite | Auth | Không coi cookie flags thay chống XSS |

Từng test phải xét **output đúng chức năng**. Không được chỉ assert “response chứa marker” vì marker được phản chiếu an toàn hay không còn phụ thuộc context.

## 28. Unit test JavaScript: HTML text encoding

Ví dụ với `escape-html` và Node `assert`:

```javascript
const assert = require("node:assert/strict");
const escapeHtml = require("escape-html");

function renderSearchLabel(q) {
  if (typeof q !== "string" || q.length > 200) {
    throw new Error("Invalid query");
  }

  return "<p>Tìm kiếm: " + escapeHtml(q) + "</p>";
}

assert.equal(
  renderSearchLabel("<b>probe</b>"),
  "<p>Tìm kiếm: &lt;b&gt;probe&lt;/b&gt;</p>"
);

assert.equal(
  renderSearchLabel("O'Reilly"),
  "<p>Tìm kiếm: O&#39;Reilly</p>"
);

assert.throws(() => renderSearchLabel({ raw: "<b>" }));
```

Tùy thư viện/phiên bản, ký tự đơn quote có thể được encode thành entity tương đương khác; test cụ thể này giả định behavior của thư viện được dùng. Điều quan trọng là **giá trị nguy hiểm không được browser parse thành một cấu trúc mới**, và dữ liệu hợp lệ vẫn hiển thị đúng.

Một bài test thực tế còn cần test **trang HTML hoàn chỉnh** và browser parse result, không chỉ so sánh chuỗi raw vì output context có thể thay đổi khi template refactor.

## 29. Unit test Python/Flask với template autoescaping

Giả sử đã có route `/search` ở phần trước và file `search.html`:

```python
def test_reflected_query_is_escaped(app):
    client = app.test_client()

    response = client.get(
        "/search",
        query_string={"q": "<b>probe</b>"}
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)

    assert "&lt;b&gt;probe&lt;/b&gt;" in html
    assert "<b>probe</b>" not in html


def test_reflected_query_still_supports_text(app):
    client = app.test_client()

    response = client.get(
        "/search",
        query_string={"q": "Đà Nẵng"}
    )

    assert response.status_code == 200
    assert "Đà Nẵng" in response.get_data(as_text=True)
```

Đoạn trên minh họa fixture `app` do test suite chuẩn bị. Cần kiểm tra autoescape/config thực tế và làm rõ trang có những phần markup hợp lệ khác hay không; assert “không có `<b>probe</b>`” chỉ đáng tin khi marker cụ thể không xuất hiện sẵn trong template.

Unit/integration test response source hữu ích, nhưng **browser-based test** còn quan trọng để xác minh DOM cuối cùng và script injection ở JavaScript phía client.

## 30. Browser test: kiểm tra DOM, không chỉ tìm chuỗi

Một công cụ E2E như Playwright có thể kiểm tra rằng input phản chiếu **là text** thay vì tạo element. Pseudocode TypeScript:

```typescript
import { test, expect } from "@playwright/test";

test("query string renders as text", async ({ page }) => {
  const value = "<b>probe</b>";

  await page.goto(
    "http://127.0.0.1:3000/search?q=" +
    encodeURIComponent(value)
  );

  const label = page.locator("#search-label");

  await expect(label).toContainText(value);

  // Khi query là text, không tạo thẻ b bên trong label.
  await expect(label.locator("b")).toHaveCount(0);
});
```

Điều kiện test:

- Route và selector `#search-label` phải tồn tại trong fixture ứng dụng.
- Chỉ chạy trên server local/staging được phép.
- Kiểm tra browser console errors, CSP violations và network request nếu bài test cần.
- Nếu đang test một rich HTML editor hợp lệ, expected DOM sẽ khác; không áp dụng “mọi tag đều bị cấm” cho tính năng cho phép markup.
- Cần kiểm tra **mọi điểm reflected** (heading, form input, breadcrumb, tooltip, trang lỗi), không chỉ một label.

### 30.1. Không dựa vào alert() làm oracle duy nhất

Một số checklist XSS cũ coi việc bật `alert(1)` là bằng chứng. Tuy nhiên:

- Browser automation có thể chặn dialog.
- CSP có thể chặn inline script nhưng markup injection vẫn tồn tại.
- Dữ liệu có thể đi vào một ngữ cảnh không hiển thị popup mà vẫn nguy hiểm.
- Test có thể vô tình chạy payload ở **harness** chứ không phải ứng dụng.
- Rủi ro cần đánh giá dựa trên **source, sink, parser, quyền và behavior**, không chỉ popup.

Dùng **marker, DOM assertions và source inspection** để tăng độ tin cậy; khi cần test JavaScript execution, chỉ trong sandbox đã được phê duyệt và không làm hành động có hại.

## 31. Content-Type, charset và browser interpretation

Headers ảnh hưởng cách browser phân tích response:

- `Content-Type: text/html; charset=utf-8` báo HTML document.
- `Content-Type: application/json` báo dữ liệu JSON cho API.
- `Content-Type: text/plain` giúp phục vụ text thuần ở endpoint dự kiến.
- `X-Content-Type-Options: nosniff` giúp giảm một số rủi ro MIME-sniffing ở các loại resource được browser xử lý theo quy tắc tương ứng.
- CSP áp chính sách tải/thực thi phù hợp.

Một response JSON lỗi bị gửi với `text/html` hoặc một error page chứa raw request có thể tạo bề mặt XSS không cần thiết.

**Không chỉ đổi Content-Type để “vá” trang HTML cần hiển thị**: nếu giao diện phải là HTML, vẫn phải encode dữ liệu. Và `nosniff` không thay contextual output encoding.

Với charset, ưu tiên UTF-8 nhất quán, không tạo sai khác decode/encode giữa proxy, server, template và browser. Nếu có legacy encodings, test riêng các tình huống ambiguous decoding; không suy rằng Unicode normalization tự ngăn injection.

## 32. Kiểm thử trang ứng dụng nhiều bước và response trung gian

Một request có thể trải qua:

```text
Browser URL
    |
    v
Reverse proxy / gateway
    |
    v
App controller
    |
    +--> Redirect với thông báo
    +--> HTML 404/500
    +--> View template
    +--> JSON API
    |
    v
Browser/client-side hydration
    |
    v
DOM update
```

Mỗi bước có thể có reflection:

- Gateway tự tạo trang `400` phản chiếu path.
- Backend controller phản chiếu `q` trong HTML an toàn.
- Client hydration đọc `location.search` rồi gắn vào `innerHTML`.
- Notification framework dùng raw HTML cho “query không có kết quả”.
- Một redirect page in URL đích chưa validate.

**Không dừng kiểm thử ở status 302/301** nếu bước tiếp theo tải HTML hoặc JS từ ứng dụng. Nhưng tránh tự động follow các địa chỉ ngoài allowlist trong test harness; cần ngăn request vượt môi trường được phép.

Khi dùng SSR + hydration, test cả **HTML source** lẫn **DOM cuối cùng** để phân biệt lỗi server reflection và DOM-based XSS ở client.

## 33. Những hiểu nhầm thường gặp

### “Đã validate input rồi thì không cần encode”

Sai. Validation bảo vệ hợp đồng nghiệp vụ; browser vẫn diễn giải cú pháp HTML/JS nếu output không đặt đúng context. Một tên người có ký tự đặc biệt có thể hợp lệ và phải được hiển thị an toàn.

### “CSP chặn alert nên chắc chắn không có XSS”

Sai. CSP là defense in depth, có thể chặn một số payload nhưng không sửa chỗ nối raw HTML. Ngoài ra CSP có thể thay đổi, bị cấu hình sai hoặc không chặn mọi tác động HTML injection.

### “Có HttpOnly là XSS vô hại”

Sai. HttpOnly bảo vệ việc đọc cookie đó trực tiếp, nhưng script chạy trong origin vẫn có thể tương tác với ứng dụng theo quyền người dùng.

### “Reflected XSS phải có database”

Sai. Reflected XSS thường xảy ra ngay trong request/response; không cần lưu input. Lưu dữ liệu rồi render về sau là đường đi của stored XSS.

### “HTML injection và XSS là một”

Không hoàn toàn. Một input tạo phần tử HTML ngoài ý định là dấu hiệu mất ranh giới markup; để kết luận **script execution/XSS**, cần xem vị trí, khả năng hoạt động và browser policies. HTML injection vẫn có thể gây phishing/UI deception.

### “Một hàm escape HTML dùng được cho mọi nơi”

Sai. HTML text, attribute, JavaScript, CSS, URL có parser khác nhau. Chọn API chuyên dụng và allowlist theo context.

### “JSON.stringify tự chống XSS bên trong script tag”

Không đủ. HTML parser có thể kết thúc `<script>` trước khi JavaScript parser xử lý string. Cần giải pháp serialization/escaping dành cho **HTML script embedding context**, hoặc tránh nhúng dữ liệu vào script source.

### “React/Vue/Angular mặc định sẽ luôn chống XSS”

Các framework giúp bảo vệ interpolation thông thường, nhưng raw HTML APIs, bypass trust calls, dynamic URLs và direct DOM manipulation vẫn có thể tạo XSS.

### “Input đã được encode khi lưu thì chắc chắn an toàn”

Không. Encoding sớm có thể bị double-encode và sai context khi hiển thị. Lưu dữ liệu đúng schema rồi encode tại sink theo context là cách bền vững hơn.

### “Trang lỗi không cần kiểm thử bảo mật”

Sai. Trang 404, validation và debug rất hay phản chiếu raw URL/request/header; đôi khi không đi qua template an toàn của trang chính.

### “Test không tạo alert nghĩa là pass”

Không đủ. Cần kiểm tra DOM/parser, code path, dataflow, CSP và quyền. Một payload cụ thể bị chặn không chứng minh mọi ngữ cảnh đều an toàn.

## 34. Quy trình sửa reflected XSS trong codebase

Khi phát hiện một vùng reflection nghi ngờ:

1. **Xác định input source**: query, path, body, header hoặc giá trị upstream.
2. **Xác định output sink**: HTML text, attribute, script, URL, CSS hay DOM API.
3. **Truy toàn bộ dataflow**: có parse/decode/normalize, template, framework, gateway hoặc hydration không?
4. **Xem đúng context tại byte/DOM thực tế**, không chỉ dựa trên tên hàm hoặc screenshot.
5. **Sửa tại sink**: safe templating, text API, encoding đúng context, URL allowlist; tránh raw HTML nếu không cần.
6. **Giữ validation và authorization** độc lập để đảm bảo nguồn và tài nguyên đúng scope.
7. **Xem các route tương tự**: trang lỗi, breadcrumb, thông báo và phiên bản mobile/web khác.
8. **Đánh giá tác động**: dữ liệu/role của người dùng có thể bị tác động nếu script chạy, cần xử lý sự cố phù hợp.
9. **Thêm unit/integration/browser tests** và negative cases cho encoding/markup.
10. **Kiểm tra CSP và browser defenses** như lớp phụ trợ, không dùng thay sửa nguồn.
11. **Review logging/error response** để không lộ payload nhạy cảm hoặc tạo HTML injection trong dashboard.
12. **Theo dõi sau triển khai** bằng security tests và báo cáo lỗi, không cần giữ debug rendering công khai.

Khi lỗi ảnh hưởng ứng dụng đã vận hành, cân nhắc đánh giá log có giới hạn, phiên đăng nhập/credentials liên quan và những hoạt động bất thường theo quy trình ứng phó sự cố của tổ chức. Tránh khẳng định chắc chắn đã có exploit chỉ từ một marker phản chiếu.

## 35. Case study: trang kết quả tìm kiếm và lỗi 404

### 35.1. Bối cảnh

Một web application có trang `/search?q=...` và một error handler `404`. Developer đã dùng template engine cho trang chính nhưng tự nối raw HTML trong thông báo lỗi.

Trong một request hợp lệ:

```text
/search?q=giay
```

người dùng thấy `Kết quả cho giay`. Một kiểm thử an toàn với marker HTML cho thấy trang search chính hiển thị marker đúng dạng text, nhưng trang 404 lại **tạo thẻ HTML** từ path mà người dùng nhập.

### 35.2. Root cause

```text
Untrusted request path/query
              |
       +------+------+
       |             |
       v             v
Safe search view   Raw 404 HTML concatenation
       |             |
       v             v
Text escaped       Browser parses input as markup
       |             |
       +------+------+
              |
              v
         Cùng website/origin
```

Kết quả cho thấy **một chỗ đã encode đúng không bảo đảm cả ứng dụng an toàn**. Trang lỗi có thể bỏ qua những helper chuẩn.

### 35.3. Thiết kế cải thiện

- Dùng một **template 404 cố định** hoặc trả thông báo lỗi chung.
- Nếu phải hiện path, đưa nó vào **text variable** của template có autoescape.
- Tránh hiển thị raw request headers hoặc original URL khi không cần.
- Bật CSP có kiểm soát và `nosniff` ở response phù hợp.
- Giới hạn dữ liệu log, dùng request ID và không trả stack trace.
- Bổ sung test cả `/search` và `404` cho các ký tự `<`, `>`, dấu nháy, `&`, Unicode.
- Dùng browser test để xác nhận marker không tạo DOM element bất thường.
- Kiểm tra SSR và client hydration không gắn dữ liệu vào `innerHTML`.

### 35.4. Kết quả kỳ vọng

1. User vẫn có thể tìm kiếm bằng từ khóa chứa ký tự đặc biệt.
2. Response HTML hiển thị ký tự như text, không tạo markup từ request.
3. Trang lỗi không lộ path/stack trace ngoài contract.
4. Công cụ test nhận diện regressions khi helper/rendering thay đổi.
5. CSP là lớp bổ sung, không là nguyên nhân duy nhất khiến marker không thực thi.
6. Quyền dữ liệu và tenant vẫn được kiểm tra độc lập.

Đây là bài học về **coverage theo sink**: phản chiếu dữ liệu xảy ra ở nhiều chỗ nhỏ, và mỗi chỗ có thể dùng một parser context khác nhau.

## 36. Checklist review và kiểm thử Reflected XSS

- [ ] Đã xác định mọi input phản chiếu từ URL, path, query, form, headers, upstream, error page và redirect.
- [ ] Đã phân biệt **reflected**, **stored**, **DOM-based XSS** và HTML injection trong dataflow.
- [ ] Mỗi reflection được xác định chính xác output context (HTML text, attribute, URL, JS, CSS, DOM).
- [ ] Dữ liệu ở HTML text được encode theo text context hoặc đặt qua safe framework interpolation.
- [ ] HTML attribute values được quote và encode đúng; tên attributes/event handlers không do user tạo.
- [ ] URL attributes có allowlist scheme/host/path; URL component được encode theo URL grammar.
- [ ] Tránh chèn dữ liệu vào executable JavaScript source; nếu bắt buộc có serializer/escaping cho script element context.
- [ ] Dữ liệu client đặt vào text node bằng `textContent`/value property, không dùng `innerHTML` khi chỉ cần text.
- [ ] Không dùng raw HTML/bypass API như `|safe`, `th:utext`, `v-html`, `dangerouslySetInnerHTML` cho raw request data.
- [ ] Nếu cần rich HTML, có HTML sanitizer chuyên dụng và allowlist tag/attribute/protocol đã được test.
- [ ] Validation schema và authorization tồn tại độc lập với output encoding.
- [ ] Không chỉ dựa vào blacklist ký tự, CSP hoặc cookie flags để kết luận đã chặn XSS.
- [ ] Headers Content-Type/charset/nosniff được cấu hình theo response và kiểm tra sau proxy.
- [ ] CSP được đánh giá/giám sát, tránh `unsafe-inline` khi phù hợp, nhưng lỗi nguồn vẫn được sửa.
- [ ] Trusted Types được xem xét cho DOM sinks được hỗ trợ nếu kiến trúc cần.
- [ ] Unit test kiểm tra encoding, integration test kiểm tra HTTP, browser test kiểm tra DOM thực tế.
- [ ] Test marker có markup vô hại, dấu nháy, `&`, Unicode, URL-encoded input và input quá dài.
- [ ] Test mọi vị trí hiển thị dữ liệu (heading, input, tooltip, breadcrumb, notification, 404).
- [ ] Test SSR + hydration để không bỏ sót đường DOM XSS từ cùng một query parameter.
- [ ] Nếu template source do user kiểm soát, review SSTI/sandbox riêng thay vì chỉ XSS.
- [ ] Không có response lỗi chứa raw stack trace, request header hoặc dữ liệu riêng tư ngoài ý định.
- [ ] Nội dung log/tracing nếu hiển thị trên web dashboard phải output encode đúng context.
- [ ] Không chạy kiểm thử gây side effect hoặc quét website không được cấp phép.
- [ ] Regression tests được thêm cho mọi lỗi đã sửa và chạy khi thay template/framework/proxy.

## 37. Liên hệ với các loại injection khác

Điểm chung của các lớp injection là **dữ liệu vượt ranh giới và được parser/interpreter xem như cú pháp**, nhưng mỗi ngôn ngữ cần kỹ thuật bảo vệ đúng chỗ.

| Nhóm | Interpreter | Ranh giới cần giữ | Phòng vệ trọng tâm |
|---|---|---|---|
| **Reflected XSS / HTML injection** | Browser HTML/JS/URL/CSS parser | Request data không thành markup/script | Contextual output encoding, safe DOM API, URL policy |
| **Stored XSS** | Browser parser | Dữ liệu lưu không thành script lúc render | Encode ở mọi output sink, sanitize rich HTML khi cần |
| **DOM-based XSS** | Browser DOM APIs | Client-side data không vào raw HTML/code sink | `textContent`, safe bindings, Trusted Types khi phù hợp |
| **Template injection / SSTI** | Server template engine | User data không thành template source | Template cố định, context binding, capability limits |
| **SQL injection** | DB SQL parser | Dữ liệu không thành SQL expression/identifier | Prepared statements, bind và allowlist structure |
| **NoSQL injection** | NoSQL query DSL | Object input không thành operator tree tùy ý | Schema/DSL allowlist, server dựng query |
| **OS command injection** | Shell interpreter | Dữ liệu không thành shell command text | Không ghép shell; executable/argv riêng |
| **Argument injection** | CLI option parser | Data không thành option/subcommand | Fixed options, operand grammar, validation |
| **LDAP injection** | LDAP filter/DN parser | Value không đổi filter/entry path | FilterArgs, DN builder, escape đúng grammar |
| **XPath/XQuery injection** | XML query evaluator | String không thành expression | Variable binding, query templates |
| **Prompt injection** | LLM/agent/tool orchestration | Nội dung ngoài không thành lệnh cấp quyền | Tool schema, source separation, server authorization |

**HTML encoding không ngăn SQLi**, và **SQL parameterization không ngăn XSS** nếu dữ liệu truy vấn được render sai vào HTML. Mỗi lần một giá trị đi vào một interpreter mới, cần kiểm tra lại sink và quyền.

## 38. Ghi nhớ

**Reflected XSS** xuất hiện khi dữ liệu từ request được phản chiếu vào response nhưng lại được trình duyệt diễn giải như **HTML/JavaScript có hiệu lực**, thay vì chỉ là dữ liệu. Nó không cần bản ghi được lưu trong database và có thể nằm trong trang search, breadcrumb, form validation, thông báo hoặc trang lỗi.

Cách phòng vệ ưu tiên là **xác định output context, dùng escaping của template/framework hoặc safe DOM API, giữ URL/attribute/JS structure thuộc phần code đáng tin, và chỉ dùng HTML sanitizer khi thật sự cho phép rich content**. CSP, Trusted Types, cookie flags và least privilege là các lớp giảm tác động; chúng không thay sửa sink.

Kiểm thử cần đi từ **source → response → browser parser → DOM/side effect**. Một request có chứa ký tự đặc biệt hoặc HTML markup vô hại phải vẫn hiển thị đúng nội dung được phép, **không tạo cú pháp thực thi ngoài ý định và không vượt quyền người dùng**. Đó là tiêu chí quan trọng hơn việc chỉ tìm thấy payload trong response hoặc thấy một popup thử nghiệm.
