# Stored XSS: mã độc được lưu trữ và thực thi khi dữ liệu được hiển thị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Stored Cross-Site Scripting (Stored XSS)**, nguồn dữ liệu, vị trí lưu trữ, điểm hiển thị (*sink*) và ranh giới tin cậy bị vượt qua.
2. Phân biệt Stored XSS với Reflected XSS, DOM-based XSS, HTML injection và template injection; nhận diện các trường hợp có thể kết hợp nhiều dạng.
3. Hiểu vì sao một chuỗi được lưu an toàn trong database vẫn có thể gây XSS khi được trình duyệt diễn giải như **HTML, JavaScript hoặc nội dung thực thi**.
4. Áp dụng **output encoding theo ngữ cảnh**, DOM text APIs và auto-escaping của framework cho dữ liệu chỉ cần hiển thị như văn bản.
5. Sử dụng **HTML sanitization theo allowlist** khi sản phẩm thật sự hỗ trợ rich text, đồng thời xử lý URL schemes, attributes, SVG, Markdown, editor và các bước xử lý sau sanitization.
6. Thiết kế bảo vệ chiều sâu với CSP, Trusted Types, cookie flags, phân quyền và giới hạn tính năng mà không nhầm chúng với biện pháp xử lý gốc.
7. Tạo kiểm thử từ lúc **ghi dữ liệu → đọc lại → render trong browser**; xác nhận payload không thể biến thành phần tử/thuộc tính hoạt động hoặc gọi mã trái dự kiến.

Bài thuộc chương **XSS và HTML injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi module là lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm trực tiếp của tài liệu này là **Stored XSS**: đầu vào chưa đáng tin được lưu lại, rồi bị diễn giải thành nội dung thực thi khi một người khác hoặc chính người gửi mở trang.

## 1. Stored XSS là gì?

**Cross-Site Scripting (XSS)** là lớp lỗ hổng cho phép dữ liệu do bên không tin cậy kiểm soát được trình duyệt hoặc một thành phần web diễn giải như nội dung có thể thực thi trong ngữ cảnh của ứng dụng, thay vì chỉ là dữ liệu. **Stored XSS** xảy ra khi dữ liệu đó **được lưu hoặc tồn tại qua một bước trung gian**, sau đó được hiển thị không an toàn cho một hoặc nhiều người dùng.

Ví dụ một diễn đàn có chức năng bình luận:

1. Người dùng A gửi một bình luận chứa cú pháp HTML/JavaScript mà hệ thống lẽ ra phải hiển thị như văn bản.
2. API ghi bình luận vào database.
3. Người dùng B mở trang bài viết; backend hoặc frontend lấy bình luận từ database.
4. Code render đưa bình luận vào một **HTML sink** không an toàn.
5. Trình duyệt diễn giải phần dữ liệu đó như markup và có thể kích hoạt hành vi ngoài dự kiến.

~~~mermaid
flowchart LR
    A["Nguồn chưa tin cậy: bình luận, hồ sơ, webhook"] --> B["API tiếp nhận"]
    B --> C[("Database / cache / file / queue")]
    C --> D["API đọc dữ liệu"]
    D --> E{"Render theo ngữ cảnh nào?"}
    E -->|Text API / encoding đúng| F["Văn bản an toàn"]
    E -->|Raw HTML / script sink| G["Browser phân tích thành markup hoặc code"]
    G --> H["Stored XSS: tác động trong origin ứng dụng"]
~~~

Chữ **stored** mô tả *đường đi và vòng đời dữ liệu*: payload không cần xuất hiện trong URL của trang người bị tác động. Nó có thể tồn tại trong database, CMS, log, object storage, hệ thống hỗ trợ khách hàng, kết quả import hoặc nội dung do dịch vụ bên ngoài trả về.

Không phải mọi chuỗi HTML đã được lưu đều là lỗ hổng. Vấn đề chỉ xuất hiện khi chuỗi chưa đáng tin đi vào **ngữ cảnh có thể diễn giải nó thành markup, mã hoặc hành vi ngoài ý định** mà không được encode, sanitize hoặc giới hạn đúng cách.

## 2. Phân biệt Stored XSS và những vấn đề gần kề

| Loại | Dữ liệu đi qua đâu? | Điểm khác biệt |
|---|---|---|
| **Stored XSS** | Được lưu/duy trì rồi được render ở lượt xem sau | Một lần ghi có thể ảnh hưởng nhiều người xem |
| **Reflected XSS** | Request được phản chiếu vào response hiện tại | Thường cần tạo request/đường dẫn đưa dữ liệu tới sink |
| **DOM-based XSS** | JavaScript phía client xử lý dữ liệu và ghi vào DOM sink | Nơi phát sinh lỗi là luồng xử lý DOM; nguồn có thể là dữ liệu đã lưu |
| **HTML injection** | Dữ liệu trở thành cấu trúc HTML ngoài dự kiến | Có thể gây UI redressing/phishing dù chưa thực thi script |
| **Server-side template injection** | Dữ liệu trở thành cú pháp template ở server | Bộ thông dịch bị tấn công là template engine, không nhất thiết là browser |

Các nhãn này **không loại trừ nhau**. Ví dụ: một đoạn nội dung được lưu trong database và API trả về dưới dạng JSON; JavaScript phía client gọi `innerHTML` để hiển thị nó. Đây đồng thời có yếu tố **stored** (nguồn được lưu) và **DOM-based** (sink phía client).

Ngược lại, nếu API trả dữ liệu chứa cú pháp HTML nhưng frontend chỉ gán vào `textContent`, payload vẫn là văn bản, không tự trở thành XSS.

## 3. Ranh giới tin cậy: lưu được dữ liệu không có nghĩa đã an toàn để render

Một ứng dụng có thể dùng SQL parameter binding, ORM hoặc NoSQL query builder đúng cách:

~~~text
Input người dùng
  -> SQL prepared statement hoặc query builder
  -> database lưu nguyên giá trị
  -> API đọc nguyên giá trị
  -> frontend hiển thị
~~~

**Parameter binding bảo vệ cú pháp truy vấn của database**, không thực hiện HTML output encoding. Dữ liệu vẫn có thể chứa những ký tự mà HTML parser coi là cấu trúc markup khi nó được đưa vào nơi không an toàn.

Mẫu phân tích rủi ro:

| Nơi dữ liệu đang nằm | Dạng tin cậy thực tế | Rủi ro khi chuyển sang bước sau |
|---|---|---|
| HTTP request | User-controlled | Có thể bị lưu dưới dạng một chuỗi |
| Database row | Persisted user-controlled | Không tự thành trusted chỉ vì ở database |
| Cache hoặc search index | Bản sao của dữ liệu từ nguồn khác | Kết quả có thể được tái sử dụng ở nhiều màn hình |
| JSON response | Data serialization | Không tự gây XSS nếu không được render vào active sink |
| HTML text node | Nội dung văn bản | An toàn khi gán bằng DOM text APIs hoặc encode đúng |
| HTML attribute/URL | Ngữ cảnh có cú pháp và chính sách riêng | Cần thuộc tính cố định, encoding và URL validation |
| HTML markup / script | Browser có thể diễn giải hành vi | Phải tránh raw HTML; nếu cần markup, sanitize đúng cách |

**Bất biến bảo mật:** dữ liệu từ nguồn chưa tin cậy phải giữ vai trò *dữ liệu* tại **mỗi lần được xuất ra hoặc diễn giải lại**.

## 4. Các nguồn Stored XSS thường bị bỏ sót

Stored XSS không chỉ xuất hiện trong bình luận công khai. Một hệ thống có nhiều đường ghi và đường hiển thị:

- **Hồ sơ người dùng:** tên hiển thị, bio, tên công ty, chức danh, địa chỉ, chữ ký.
- **Nội dung cộng đồng:** bình luận, đánh giá, bài viết, tin nhắn, câu hỏi, câu trả lời.
- **CMS và rich-text editor:** HTML, Markdown, nội dung nhúng, ảnh, bảng, liên kết.
- **Tên file và metadata:** filename, title, EXIF description, tên thư mục, tài liệu import.
- **Dữ liệu nghiệp vụ:** mô tả đơn hàng, ghi chú hợp đồng, tiêu đề báo cáo, tùy chọn sản phẩm.
- **Log và trang quản trị:** HTTP header, user-agent, URL, error message, audit event.
- **Tích hợp bên thứ ba:** webhook, CRM, support ticket, email import, RSS, CSV, đồng bộ dữ liệu.
- **Nội dung sinh bởi AI:** phản hồi, tóm tắt, trích dẫn, thông tin lấy từ web/file của người dùng.
- **Bản nháp và cache:** có thể được hiển thị cho nhiều người dù form nhập ban đầu chỉ có một người sử dụng.

Trang **quản trị** không an toàn chỉ vì người nhập và người xem khác vai trò. Dữ liệu log do một request chưa tin cậy tạo ra có thể được admin xem; điều đó làm tăng mức tác động nếu trang log render raw HTML.

Một payload cũng có thể vượt qua kiểm soát ở một đường hiển thị khác. Ví dụ nội dung được encode đúng trên trang bài viết nhưng lại render bằng raw HTML trong email preview, dashboard, mobile WebView hoặc kết quả tìm kiếm.

## 5. Ví dụ lỗi end-to-end: bình luận được lưu và hiển thị lại

Giả sử ứng dụng nhận bình luận dưới dạng JSON:

~~~json
{
  "postId": "post-42",
  "body": "Bài viết rất hữu ích!"
}
~~~

Ví dụ phản hồi kiểm thử có chứa markup và event handler **chỉ dành cho môi trường thử nghiệm cô lập**:

~~~html
<img src="missing-image" onerror="console.log('stored-xss-probe')">
~~~

Đây là một ví dụ minh họa **dữ liệu có khả năng trở thành HTML hoạt động**, không cần sử dụng mã đánh cắp thông tin hoặc tạo tác động phá hoại để hiểu vấn đề.

Backend ghi bình luận có thể hoàn toàn đúng về SQL injection:

~~~javascript
// Mô hình minh họa: các giá trị được truyền riêng tới SQL driver.
await db.query(
  "INSERT INTO comments (post_id, author_id, body) VALUES ($1, $2, $3)",
  [postId, auth.userId, validatedBody]
);
~~~

Sau đó API trả dữ liệu:

~~~json
{
  "id": "comment-17",
  "body": "<img src=\"missing-image\" onerror=\"console.log('stored-xss-probe')\">"
}
~~~

Phía frontend mắc lỗi:

~~~javascript
// SAI: comment.body được trình duyệt phân tích như HTML.
const container = document.getElementById("comments");
container.innerHTML += comment.body;
~~~

Nếu browser được phép thực thi inline event handler, phần tử ảnh vừa tạo có thể kích hoạt handler khi ảnh không tải được. Nếu CSP chặn inline handler, hành vi cụ thể có thể bị chặn, nhưng **raw HTML injection vẫn tồn tại**; kiểm thử phải kiểm cả DOM lẫn chính sách CSP, không chỉ xem một payload có chạy hay không.

### Sửa đúng cho bình luận văn bản thuần

~~~javascript
const container = document.getElementById("comments");
const paragraph = document.createElement("p");
paragraph.className = "comment-text";

// ĐÚNG: dữ liệu là text, không đi qua HTML parser.
paragraph.textContent = comment.body;
container.appendChild(paragraph);
~~~

Trình duyệt hiển thị nguyên chuỗi `<img ...>` như văn bản. Nếu bình luận có nhiều dòng, dùng CSS:

~~~css
.comment-text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
~~~

`white-space: pre-wrap` giúp giữ xuống dòng khi hiển thị văn bản; không cần biến dòng mới thành thẻ `<br>` bằng cách nối HTML.

### Hai lỗi khác trong code minh họa

Ngoài XSS, code cần kiểm tra `postId` và quyền đăng bình luận; `authorId` phải đến từ phiên xác thực chứ không từ body. **Authorization** và **output safety** là hai lớp bảo vệ độc lập, cùng cần thiết.

## 6. Stored XSS tác động thế nào khi trình duyệt thực thi?

Khi nội dung không tin cậy trở thành script hoặc markup có hành vi trong origin ứng dụng, tác động có thể gồm:

1. Đọc hoặc chỉnh sửa phần DOM mà script được phép truy cập, tạo UI giả và thực hiện các thao tác theo khả năng của trang.
2. Gửi request tới backend bằng session hiện có của người xem, trong giới hạn cookie, CORS, CSP và kiểm soát server; có thể tác động tới trạng thái nếu endpoint không kiểm quyền đúng.
3. Đọc dữ liệu đã được render trên trang hoặc những API response mà script trong origin có thể gọi và đọc.
4. Gửi dữ liệu ra ngoài nếu chính sách mạng/CSP và các cơ chế khác cho phép; không mặc định mọi payload đều có thể exfiltrate.
5. Thay đổi liên kết, form, giao diện hoặc nội dung trao đổi để lừa người dùng.
6. Gây ảnh hưởng lặp lại cho nhiều người hoặc người có quyền cao hơn khi cùng xem một bản ghi được lưu.

**Cookie `HttpOnly` không biến XSS thành vô hại.** Nó giúp ngăn JavaScript đọc trực tiếp cookie được gắn cờ, nhưng script chạy trong origin vẫn có thể thực hiện một số hành động bằng quyền phiên của người dùng, tùy API và bảo vệ khác.

Tương tự, `SameSite`, CSRF token, xác thực đa yếu tố, CSP và phân quyền backend là những lớp giảm tác động hoặc kiểm soát hành động. Chúng **không thay thế xử lý XSS ở đầu ra**.

## 7. Output encoding: “escape” đúng chỗ, không phải thay thế ký tự tùy ý

Khi nội dung người dùng chỉ cần hiển thị như văn bản, cách phòng vệ ưu tiên là **encode theo ngữ cảnh đầu ra**. Cùng một chuỗi dữ liệu có thể được chèn vào nhiều ngữ cảnh:

| Ngữ cảnh | Ví dụ vị trí hiển thị | Cách phòng vệ |
|---|---|---|
| HTML text | Giữa `<p>` và `</p>` | HTML text encoding hoặc `textContent` |
| HTML attribute | `title="..."`, `alt="..."` | Attribute encoding + luôn quote + tên attribute cố định |
| URL attribute | `href="..."`, `src="..."` | Validate URL scheme/destination + attribute-safe insertion |
| JavaScript string trong HTML | Giá trị nhúng vào `<script>` | Tránh inline JS; dùng JSON serialization an toàn theo HTML context |
| CSS/style | `style="..."`, stylesheet | Tránh raw CSS; chọn class/giá trị thuộc allowlist |
| Rich HTML fragment | WYSIWYG, Markdown hỗ trợ HTML | HTML sanitizer theo allowlist ở sink phù hợp |
| DOM text | `element.textContent` | Text API, không cần HTML escape thủ công |

**Không có một hàm `escapeEverything()` an toàn cho mọi ngữ cảnh.** HTML text encoding không tự bảo vệ URL scheme như `javascript:`; URL encoding không thay cho HTML attribute encoding; JavaScript string escaping không đảm bảo an toàn khi nội dung còn nằm trong HTML parser.

### Ví dụ HTML text encoding ở server

Với Node.js, một encoder HTML phù hợp có thể biến những ký tự đặc biệt thành entities khi chèn vào HTML text. Dưới đây là hàm minh họa tối thiểu **chỉ dùng trong HTML text context**:

~~~javascript
function encodeHtmlText(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

const safeText = encodeHtmlText(comment.body);
const fragment = "<p>" + safeText + "</p>";
~~~

Hàm trên **không dùng cho HTML attribute, JavaScript, CSS hoặc URL**. Trong ứng dụng production, ưu tiên bộ encode/escaping của template framework được duy trì và API DOM an toàn. Không tự viết một bộ escaping đa ngữ cảnh rồi giả định đã bao phủ hết các parser.

## 8. Những API DOM nên tránh khi nhận dữ liệu chưa tin cậy

| API hoặc pattern | Vấn đề |
|---|---|
| `element.innerHTML = raw` | Đưa raw string vào HTML parser |
| `element.outerHTML = raw` | Thay element bằng markup được parse |
| `element.insertAdjacentHTML(..., raw)` | Parse HTML string thành node |
| `document.write(raw)` | Ghi markup vào document parsing context |
| `DOMParser.parseFromString(raw, "text/html")` | Tạo DOM từ markup; chưa có sanitization |
| `Range.createContextualFragment(raw)` | Chuyển string thành document fragment có markup |
| Framework escape bypass như `dangerouslySetInnerHTML` | Chủ động bỏ đường escaping mặc định |

Danh sách trên nêu những **sink cần được kiểm soát**, không có nghĩa mọi lời gọi đều luôn bị khai thác. Chúng hợp lệ nếu source là HTML đã được duyệt và quy trình sanitization/bảo vệ tương ứng đã được xác minh.

### API nên ưu tiên cho dữ liệu thuần văn bản

~~~javascript
// DOM text node:
node.textContent = untrustedText;

// Text node explicit:
node.appendChild(document.createTextNode(untrustedText));

// Input value:
input.value = untrustedText;

// Attribute có tên cố định, không phải event handler:
image.alt = untrustedText;
image.title = untrustedText;
~~~

`setAttribute("title", rawText)` thường đặt dữ liệu vào attribute được đặt tên cố định; nhưng **không áp dụng nguyên tắc này** cho `onload`, `onclick`, `srcdoc`, URL schemes nguy hiểm hoặc attribute names do client chọn. An toàn của API còn phụ thuộc **attribute nào** được gán.

## 9. Attribute context: quote, allowlist tên thuộc tính và kiểm URL

Ví dụ server-side HTML string không an toàn:

~~~javascript
// SAI: tên người dùng nằm trong attribute chưa được quote/encode.
const html = "<input value=" + profile.displayName + ">";
~~~

Ngay cả khi dùng dấu nháy bao quanh giá trị, code phải dùng encoder **dành cho HTML attribute**; nếu chuỗi chứa cùng loại dấu nháy với attribute delimiter mà không được encode, cấu trúc tag có thể bị thay đổi.

Thiết kế client-side dễ an toàn hơn:

~~~javascript
const input = document.createElement("input");
input.type = "text";
input.value = profile.displayName;

const img = document.createElement("img");
img.alt = profile.displayName;
~~~

Không cho người dùng chọn tên attribute để gọi `setAttribute(userKey, userValue)` nếu không có allowlist. Nhiều tên attribute mang ngữ nghĩa kích hoạt hành vi hoặc truy cập tài nguyên.

### URL không an toàn dù đã attribute-encode

Giả sử app render liên kết từ user:

~~~html
<a href="UNTRUSTED_URL">Xem hồ sơ</a>
~~~

Chỉ HTML-encode dấu nháy không ngăn một URL có scheme bị cấm; browser sẽ xử lý URL theo ngữ nghĩa riêng. Hãy xác định chính sách, ví dụ chỉ cho phép URL HTTPS tới host được duyệt:

~~~javascript
const APPROVED_HOSTS = new Set([
  "docs.example.com",
  "help.example.com"
]);

function approvedLink(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new Error("Invalid URL");
  }

  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("Invalid URL");
  }

  if (url.protocol !== "https:" ||
      !APPROVED_HOSTS.has(url.hostname)) {
    throw new Error("URL not allowed");
  }
  return url.href;
}

const anchor = document.createElement("a");
anchor.textContent = profile.linkLabel;
anchor.href = approvedLink(profile.linkUrl);
anchor.rel = "noopener noreferrer";
~~~

Trong ví dụ này, `example.com` là host minh họa cần thay bằng domain thật được cho phép. Nếu sản phẩm cho phép mọi external HTTPS link, chính sách có thể khác; quan trọng là **URL validation có chủ đích**, không coi mọi chuỗi được encode là an toàn. Cần kiểm redirect, quyền và resource nếu ứng dụng hoặc proxy tải URL ở phía server.

## 10. JavaScript, JSON và dữ liệu nhúng trong script

Một lỗi thường thấy là dùng template để nhúng trực tiếp input vào JavaScript:

~~~html
<script>
  // SAI nếu userName chưa được xử lý đúng ngữ cảnh.
  const userName = 'USER_INPUT_HERE';
</script>
~~~

HTML parser phân tích nội dung script trong document trước khi JavaScript engine chạy; HTML comment/script terminator và JavaScript string quoting tạo **nhiều lớp ngữ pháp**. Không thể chỉ gọi một HTML text encoder rồi chèn vào JavaScript source.

### Phương án ưu tiên: chuyển dữ liệu qua API/DOM

~~~javascript
// Endpoint trả application/json với cấu trúc có schema.
const response = await fetch("/api/profile", {
  credentials: "same-origin"
});
if (!response.ok) throw new Error("Cannot load profile");

const profile = await response.json();
document.getElementById("display-name").textContent =
  profile.displayName;
~~~

Response JSON không tự làm sạch dữ liệu. Phương án an toàn ở đây đến từ việc **chưa bao giờ coi trường JSON như mã hoặc HTML**; nó được đưa vào `textContent`.

### Nếu phải nhúng JSON vào HTML server-rendered

Không nối JSON raw vào script element rồi coi JSON serialization đủ an toàn. Browser vẫn có HTML parsing rules, trong đó dấu `<` và chuỗi giống đóng script có thể quan trọng. Dùng cơ chế serialization do framework cung cấp dành riêng cho **JSON trong HTML/script context**, được kiểm thử với ký tự `<`, `>`, `&` và các escape cần thiết.

Ví dụ cách thay thế thuận tiện là đặt JSON trong một response riêng, hoặc thiết kế hydration data được framework xử lý với serializer đã được duyệt. Không tự build JavaScript statement bằng string interpolation từ dữ liệu người dùng.

## 11. Stored XSS qua Markdown: không phải cứ Markdown là an toàn

Markdown thường được dùng để cho phép nội dung có định dạng đơn giản. Tuy nhiên, khả năng hỗ trợ raw HTML, link, image, extension syntax và plugin khác nhau giữa các trình chuyển đổi.

~~~text
Nội dung Markdown từ người dùng
   |
   v
Markdown renderer
   |
   v
HTML string
   |
   v
HTML sanitizer / DOM policy
   |
   v
Trang hiển thị
~~~

Những điểm dễ bị bỏ sót:

- Một số Markdown parsers cho phép raw HTML theo mặc định hoặc qua tùy chọn.
- Link destination có thể chứa scheme mà sản phẩm không muốn cho phép.
- Markdown extensions có thể hỗ trợ HTML attributes hoặc cú pháp nhúng.
- Autolink/linkify chạy **sau** sanitization có thể tạo HTML mới chưa được kiểm soát.
- Highlighting, syntax plugins, preview renderers và email exporters có thể tạo đường hiển thị riêng.
- Rendering ở browser và rendering ở server có thể dùng hai parser hoặc hai policy khác nhau.

**Ưu tiên:** tắt raw HTML trong Markdown nếu không cần. Nếu sản phẩm cần HTML đã render, hãy sanitize **kết quả HTML bằng thư viện phù hợp** và bảo đảm không có bước sau đó làm mất an toàn của kết quả.

## 12. Rich text: khi không thể chỉ dùng textContent

Một trình soạn thảo WYSIWYG có thể cần cho phép:

- Paragraphs, headings và line breaks.
- Bold, italic, emphasis, danh sách.
- Liên kết an toàn.
- Có thể có bảng hoặc hình ảnh từ nguồn đã quản lý.

Khi đó render toàn bộ nội dung như text sẽ làm mất định dạng. **HTML sanitization** là một giải pháp cho *HTML fragments có định dạng đã được phép*, với điều kiện policy được thiết kế chặt chẽ:

1. Chỉ cho phép những element phù hợp sản phẩm.
2. Chỉ cho phép attributes cần thiết; loại bỏ event handlers và những features ngoài hợp đồng.
3. Xác thực URL protocols và destinations.
4. Xử lý namespace, encoding, nesting, DOM parsing và những biến thể HTML parser.
5. Không tin HTML được tạo từ một editor chỉ vì editor có toolbar giới hạn; attacker có thể gửi API request trực tiếp.
6. Sanitize ở **ranh giới lưu/xuất phù hợp**, lưu ý các đường render khác nhau, parser version và policy upgrades.

**Sanitizer không phải một bộ lọc regex tự viết.** HTML là một ngôn ngữ với parsing và error recovery phức tạp; việc dùng pattern thay chuỗi dễ bỏ sót trường hợp tag lồng, attribute quoting, entity và các namespace.

## 13. Sử dụng thư viện sanitization được duy trì

Ví dụ minh họa với **DOMPurify** trong môi trường browser; giả định dự án đã cài, pin và cập nhật phiên bản thư viện tin cậy:

~~~javascript
import DOMPurify from "dompurify";

function renderRichText(target, untrustedHtml) {
  if (typeof untrustedHtml !== "string") {
    throw new TypeError("Invalid rich text");
  }

  const sanitized = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em", "ul", "ol", "li", "a"
    ],
    ALLOWED_ATTR: ["href", "title"]
  });

  // Chỉ gán HTML đã được sanitize theo policy đã review.
  target.innerHTML = sanitized;
}
~~~

Đây là **ví dụ về cách sử dụng thư viện**, không phải policy hoàn chỉnh cho mọi ứng dụng. Cần xem tài liệu và phiên bản DOMPurify để hiểu chính xác xử lý URL scheme, thuộc tính, parser và môi trường chạy. Nếu ứng dụng cần chặn host hoặc hạn chế outbound links, hãy **bổ sung bước kiểm URL theo chính sách riêng**; `ALLOWED_ATTR` chỉ liệt kê tên attribute, không thay thế mọi quy tắc URL.

### Các điều kiện để sanitization có hiệu quả

- Chạy sanitizer đúng trên **HTML cuối cùng dự định render**, với DOM/parser và policy được hỗ trợ.
- Nếu render trên server, dùng **DOM implementation/adapter được thư viện hỗ trợ và cập nhật**, không giả định chỉ cần cài một package là đủ.
- Không chỉnh sửa, nối raw HTML hoặc đưa lại nội dung qua một parser không tin cậy **sau khi sanitize**.
- Kiểm tra những chế độ editor/Markdown liên quan SVG, MathML, `iframe`, `srcdoc`, `style`, `data:` URLs hoặc embed markup.
- Đảm bảo link schemes và image sources đúng chính sách; không nhận tự do event attributes.
- Đừng đánh dấu một string là trusted HTML từ controller/API chỉ vì nó đã từng qua sanitizer ở lần lưu trước; policy và đường sử dụng có thể đã thay đổi.

Đối với trường chỉ cần văn bản như title hoặc username, **không nên dùng `innerHTML` chỉ để sau đó dựa vào sanitizer**. Cách đơn giản và mạnh hơn là `textContent`.

## 14. Mối nguy khi HTML được xử lý nhiều lần

HTML parsing không chỉ là đổi các chuỗi `<tag>` thành element. Browser có thể thực hiện error recovery, decode entities và xử lý SVG/MathML namespaces. Một chuỗi được lọc bằng một parser nhưng được trình duyệt xây lại bằng parser khác có thể tạo cấu trúc DOM ngoài dự kiến.

Một nhóm lỗi cần biết là **mutation-based XSS (mXSS)**: nội dung có thể thay đổi hình dạng qua các lần parse/serialize DOM, khiến kết quả sau một bước xử lý không còn giống cấu trúc đã được kiểm tra trước đó. Điều này là lý do không nên tự dùng regex, parser HTML không tương thích hoặc chuỗi replace đơn giản để làm sanitizer.

### Đường xử lý cần review

~~~text
Raw HTML do người dùng gửi
  -> parse thành DOM
  -> sanitize
  -> serialize thành HTML
  -> Markdown/linkify/syntax highlight
  -> innerHTML / template / iframe
~~~

Ngay cả khi sanitizer ở bước thứ ba hoạt động đúng, một plugin chạy ở bước thứ năm có thể **tạo thêm HTML** chưa đi qua policy. Phải biết rõ những transformation nào xảy ra sau sanitize, hoặc sắp xếp pipeline để sanitize **markup cuối cùng** trước khi đưa vào HTML sink.

Những điểm cần xác nhận khi thiết kế sanitizer:

1. Browser/DOM parser mà thư viện hỗ trợ có cùng hành vi với môi trường thực tế không?
2. Có hỗ trợ hoặc cố tình loại SVG/MathML, `foreignObject`, `iframe`, `srcdoc` không?
3. Có custom hooks/plugins nào tự thêm thuộc tính hoặc tag sau khi sanitize không?
4. Có cơ chế decode HTML entities, URL decode hoặc convert Markdown thêm một lần sau bước xử lý không?
5. Nội dung đã sanitize có bị nối với raw HTML trong cùng một `innerHTML` không?
6. Có đảm bảo thư viện sanitization và DOM implementation được cập nhật khi xuất hiện lỗ hổng mới không?

## 15. Sanitize khi lưu hay khi hiển thị?

Đây là một quyết định thiết kế phụ thuộc dữ liệu và các ngữ cảnh sử dụng.

### Dữ liệu văn bản thuần

**Ưu tiên lưu dữ liệu như văn bản**, kiểm tra type/length/format/authorization khi nhận, rồi encode hoặc dùng text API theo **ngữ cảnh hiển thị cụ thể**. Nếu encode HTML ngay lúc lưu:

- Cùng giá trị có thể phải dùng trong JSON, PDF, email text, SQL và HTML attribute.
- Có thể bị **double encoding** khi template tiếp tục autoescape (`&lt;` thành `&amp;lt;`).
- Một lập trình viên khác có thể decode lại để “sửa hiển thị”, tạo đường đi mới không an toàn.
- Bạn có thể mất dữ liệu gốc, khiến search và xử lý nghiệp vụ không còn đúng.

Không nên dựa vào việc “đã escape ở database” để bỏ escaping ở output.

### Dữ liệu rich HTML

Với dữ liệu mà sản phẩm thật sự coi là HTML fragment, có thể sanitize ở bước nhận **để loại nội dung bị cấm sớm**, lưu bản canonical theo policy, đồng thời áp dụng bảo vệ ở **đường render/HTML sink** khi cần. Cần duy trì provenance, version của sanitizer/policy, kế hoạch migration và kiểm thử khi policy thay đổi.

Điểm quan trọng không phải khẩu hiệu “chỉ sanitize khi lưu” hay “chỉ sanitize lúc hiển thị”, mà là:

> **Mỗi nơi đưa nội dung chưa đáng tin vào một HTML-capable sink phải bảo đảm nội dung có policy đúng cho sink đó.**

Một đoạn HTML được sanitize cho **phần thân bình luận** không tự an toàn khi được nối vào **attribute**, **script**, **style**, **URL** hay **email template**. Những ngữ cảnh này cần biện pháp riêng.

## 16. Framework mặc định giúp gì và bị bỏ qua ở đâu?

Phần lớn framework có cơ chế escaping mặc định cho **văn bản động trong template**, nhưng đều có API cho phép render raw HTML khi nghiệp vụ cần. Những API escape bypass cần được review đặc biệt.

| Framework / engine | Hướng an toàn cho text | API cần chú ý |
|---|---|---|
| React | JSX text expression `{comment.body}` | `dangerouslySetInnerHTML` |
| Vue | Interpolation `{{ comment.body }}` | `v-html` |
| Angular | Interpolation và DOM binding được framework xử lý theo context | `[innerHTML]` cần hiểu sanitization; `bypassSecurityTrustHtml` bỏ cơ chế |
| Svelte | Text interpolation mặc định | `{@html ...}` |
| Thymeleaf | `th:text` | `th:utext` |
| Django templates | Autoescaping khi cấu hình bật | `safe`, `mark_safe` |
| Jinja2 | Autoescape được bật cho HTML templates | `safe`, dùng renderer không bật autoescape |
| EJS | `<%= expression %>` HTML-escapes | `<%- expression %>` raw output |
| Handlebars | Double braces `{{value}}` | Triple braces `{{{value}}}` |

Tính năng và escape rules có thể thay đổi theo phiên bản/ngữ cảnh của framework. **Không lấy bảng này làm bằng chứng rằng bất kỳ binding nào trong framework cũng an toàn:** URL, style, property/attribute và những cách tương tác DOM thủ công vẫn cần kiểm tra riêng.

### React: text an toàn so với raw HTML

~~~jsx
// ĐÚNG cho bình luận văn bản:
function Comment({ comment }) {
  return <p className="comment-text">{comment.body}</p>;
}

// RỦI RO nếu comment.body chưa được sanitize đúng policy:
function RawComment({ comment }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: comment.body }} />
  );
}
~~~

React thường escape text interpolations để tránh biến dữ liệu thành markup trong trường hợp đầu. `dangerouslySetInnerHTML` là một đường render HTML thô; tên API cố ý nhắc lập trình viên rằng dữ liệu phải được tin cậy ở cấp **HTML fragment policy**.

### Vue: interpolation khác v-html

~~~html
<!-- ĐÚNG cho text -->
<p>{{ comment.body }}</p>

<!-- CẦN sanitization nếu comment.body là rich text -->
<div v-html="comment.body"></div>
~~~

Vue interpolation thông thường render dữ liệu như text. `v-html` đưa dữ liệu vào nội dung HTML của element, mở ra bề mặt XSS nếu nguồn không được kiểm soát.

### Angular: hiểu rõ security context

Angular có cơ chế context-aware sanitization với một số bindings như HTML, và template interpolation được xử lý khác raw DOM APIs. Tuy nhiên, việc gọi `DomSanitizer.bypassSecurityTrustHtml` là hành động **đánh dấu nội dung đáng tin để bỏ sanitization tương ứng**; không dùng với HTML chưa đáng tin.

Đừng suy ra `[innerHTML]` và `textContent` có cùng ý nghĩa. Angular thường sanitize HTML binding theo chính sách của framework, nhưng khi sản phẩm yêu cầu rich text, vẫn cần xác định chính sách tag/attribute, URLs, dữ liệu được phép hiển thị và xử lý các bypass đã được đánh dấu trusted.

### Thymeleaf: th:text và th:utext

~~~html
<!-- ĐÚNG cho text: Thymeleaf escape HTML khi render -->
<p th:text="${comment.body}">Fallback text</p>

<!-- CHỈ khi fragment đã được sanitize theo HTML policy -->
<div th:utext="${comment.safeRichHtml}">Fallback</div>
~~~

`th:text` dùng escaped text output; `th:utext` là unescaped text, nên sẽ làm browser hiểu markup. Với text thuần, không dùng `th:utext`.

### Express + EJS

~~~ejs
<!-- ĐÚNG cho HTML text -->
<p><%= comment.body %></p>

<!-- CHỈ dùng khi nội dung là HTML đã sanitize đúng -->
<div><%- comment.safeRichHtml %></div>
~~~

Nếu template còn được đặt trong attribute, JavaScript hoặc URL context, cần áp dụng quy tắc tương ứng thay vì mặc định “escape text” giải quyết toàn bộ.

## 17. Spring Boot + Thymeleaf: ví dụ Stored XSS theo luồng ứng dụng

Giả sử API lưu comment:

~~~java
// Minh họa service: schema validation + authorization là bước trước lưu.
public Comment createComment(
        AuthContext auth,
        String postId,
        String body) {

    if (body == null || body.length() > 5000) {
        throw new IllegalArgumentException("Invalid comment body");
    }

    postAccess.requireCanComment(auth, postId);

    Comment comment = new Comment();
    comment.setPostId(postId);
    comment.setAuthorId(auth.userId());
    comment.setBody(body); // Lưu plain text nguyên vẹn.

    return commentRepository.save(comment);
}
~~~

Các kiểu `AuthContext`, `Comment`, `postAccess` và `commentRepository` là thành phần giả định, cần triển khai đúng nghiệp vụ. Việc dùng ORM giúp tránh việc tự ghép SQL nhưng **không phải biện pháp HTML encoding**.

Khi render qua Thymeleaf:

~~~html
<section>
  <article th:each="comment : ${comments}">
    <p th:text="${comment.body}">Nội dung bình luận</p>
  </article>
</section>
~~~

Đây là lựa chọn phù hợp nếu `body` được định nghĩa là plain text. Các chuỗi trông như thẻ HTML sẽ được escape trong HTML output. Với JavaScript phía client đọc comment qua JSON, vẫn cần `textContent` hoặc cơ chế tương đương.

### Đường khác không được bỏ sót

Ngay cả khi trang HTML server-side an toàn, một trang quản trị có thể làm:

~~~javascript
// SAI: một đường hiển thị khác bỏ qua escaping.
adminPreview.innerHTML = comment.body;
~~~

Stored XSS có thể xuất hiện ở **đường hiển thị thứ hai** của cùng bản ghi. Cần kiểm tra mọi nơi sử dụng field `body`, không chỉ template của trang công khai.

## 18. HTML injection không có JavaScript vẫn có tác động

Nội dung được render thành raw HTML có thể gây **giao diện giả**, che khuất nút, thay đổi nội dung lời nhắc, tạo form/lời mời nhập thông tin, hoặc thêm liên kết điều hướng đến địa điểm không mong muốn, dù CSP chặn inline script.

Ví dụ:

~~~html
<div class="notice">
  Vui lòng xem thông tin trong tài khoản của bạn.
</div>
~~~

Nếu một attacker được phép chèn nguyên markup vào thông báo đang hiển thị như nội dung hệ thống, người xem có thể hiểu nhầm **nguồn gốc/thẩm quyền** của thông báo. Đây là HTML injection và có thể dẫn tới phishing hoặc UI redressing ngay cả khi không có code execution.

Vì vậy policy sanitization cần nghĩ tới **ngữ nghĩa UI**, không chỉ loại bỏ `<script>`. Ví dụ form, iframe, styles làm che giao diện, elements mang quyền hiển thị đặc biệt hoặc attribute thay đổi navigation đều có thể không phù hợp trong một bình luận.

## 19. SVG, MathML, file uploads và nội dung nhúng

Các định dạng như SVG là XML/markup có thể chứa nhiều khả năng hơn một ảnh raster tĩnh. Nếu người dùng upload SVG rồi ứng dụng phục vụ nó theo cách trình duyệt có thể diễn giải như một document trong origin chính, rủi ro khác với việc render một ảnh PNG thông thường.

Thiết kế nên xem xét:

1. **Cho phép định dạng nào?** Nếu chỉ cần avatar, ưu tiên PNG/JPEG/WebP hoặc dùng image transcoding/re-encoding an toàn.
2. **Serving origin:** tài nguyên do user upload và có khả năng chứa active content nên được phục vụ từ origin cô lập phù hợp, không mặc nhiên cùng origin của ứng dụng.
3. **MIME và headers:** trả `Content-Type` chính xác, `X-Content-Type-Options: nosniff` khi phù hợp; với file không phải nội dung web được phép hiển thị, cân nhắc `Content-Disposition: attachment`.
4. **Iframe/embed:** dùng chính sách sandbox, origin isolation và allowlist embed sources khi tính năng cần.
5. **Sanitizer:** không mặc định sanitizer cho HTML đơn giản an toàn đối với mọi SVG/MathML content, namespace hoặc `foreignObject`.
6. **File metadata:** cả tên file, caption và mô tả ảnh cũng có thể chứa chuỗi cần output encoding.

`<img src="...">` tải một nguồn ảnh không có cùng ngữ nghĩa với việc đưa raw SVG markup trực tiếp vào DOM hoặc điều hướng đến SVG document. Tuy nhiên, upload security, content sniffing và các biến thể browser vẫn cần kiểm soát theo sản phẩm.

### Iframe chứa rich content không tin cậy

Nếu bắt buộc hiển thị tài liệu HTML từ người dùng, việc chạy trong iframe với **origin cô lập** và **sandbox policy hạn chế** có thể giảm tác động. Không đơn giản kết hợp mọi khả năng `allow-scripts` và `allow-same-origin` rồi coi iframe như một sandbox mạnh trong cùng origin; mức cô lập thực tế phụ thuộc cách phục vụ tài liệu và các flags được bật.

Đây là **phòng vệ bổ sung** cho nội dung có tính chủ động, không thay cho kiểm tra origin, permission, sanitization và link/navigation policy.

## 20. Content Security Policy (CSP): phòng vệ chiều sâu

**Content Security Policy (CSP)** là chính sách trình duyệt do server phân phối, thường qua HTTP header, nhằm hạn chế nguồn script và những khả năng tải/thực thi khác. Một CSP được thiết kế chặt có thể giảm tác động của nhiều dạng XSS, nhưng **không sửa nguyên nhân raw HTML được render**.

Ví dụ khung chính sách minh họa cho ứng dụng có script được gắn nonce ngẫu nhiên riêng từng response:

~~~http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'
~~~

Chuỗi `RANDOM_PER_RESPONSE` là **placeholder giảng dạy**, không phải nonce dùng trực tiếp. Trong thực tế nonce phải khó đoán, riêng từng response và được chèn đúng vào các script hợp lệ. Các directives cần được thiết kế theo ứng dụng, browser support và tính tương thích; có thể cần bổ sung `default-src`, `connect-src`, `img-src`, `style-src`, `frame-ancestors`, `form-action` và policy khác.

### Những điều CSP không thay thế

- Không thể dùng CSP làm lý do chèn raw HTML từ comment.
- Ngay cả khi inline script bị chặn, HTML injection/UI spoofing vẫn có thể xảy ra.
- CSP sai hoặc quá rộng như cho phép inline script tùy tiện có thể làm giảm hiệu quả.
- Một số luồng XSS có thể tận dụng những script/chức năng được ứng dụng cho phép; cần review cả code và CSP.
- `Content-Security-Policy-Report-Only` dùng để quan sát vi phạm nhưng **không chặn hành vi**.
- Báo cáo CSP hữu ích cho monitoring, không phải phép kiểm thử duy nhất.

Ưu tiên khắc phục ở **sink** (encoding, safe DOM APIs, sanitization đúng chính sách), rồi dùng CSP để hạn chế hậu quả khi còn lỗi chưa phát hiện.

## 21. Trusted Types: giảm việc đưa chuỗi tới HTML sinks

**Trusted Types** là một cơ chế trình duyệt dành cho việc hạn chế các DOM injection sinks nhất định. Khi được hỗ trợ và áp dụng chính sách tương ứng, ứng dụng có thể yêu cầu những sinks như `innerHTML` nhận giá trị **trusted** từ một policy được định nghĩa thay vì arbitrary string.

Ví dụ directive:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'
~~~

Không nên cho rằng directive này được hỗ trợ giống nhau trên mọi browser hoặc tự loại bỏ mọi loại XSS. Cần đánh giá compatibility và phạm vi sinks mà trình duyệt đang áp dụng. Việc định nghĩa một **Trusted Types policy trả nguyên raw HTML** chỉ chuyển tên rủi ro sang chỗ khác, không sanitize gì cả.

Thiết kế phù hợp:

~~~text
Rich HTML chưa tin cậy
  -> sanitizer có policy đã review
  -> TrustedHTML qua Trusted Types policy đúng cách
  -> sink được phép
~~~

Khi áp dụng với framework/sanitizer, xem hướng dẫn tích hợp và phiên bản tương ứng; tránh tự viết một policy permissive để “tắt lỗi” khi bật enforcement. Với dữ liệu text thuần, `textContent` vẫn là giải pháp ưu tiên và không cần trusted HTML.

## 22. Cookie security, CSRF và quyền truy cập không thay thế XSS prevention

Stored XSS thường bị đánh giá sai bằng câu: “Cookie đã có `HttpOnly`, nên không nghiêm trọng.” Cần phân biệt:

| Biện pháp | Bảo vệ được điều gì? | Giới hạn với Stored XSS |
|---|---|---|
| `HttpOnly` cookie | Ngăn JavaScript đọc trực tiếp cookie đó | Script vẫn có thể tương tác với trang và một số API dưới quyền phiên |
| `Secure` cookie | Chỉ gửi cookie qua kết nối an toàn phù hợp | Không ngăn DOM script execution |
| `SameSite` cookie | Giảm một số request cross-site | Script đã chạy trong origin ứng dụng không tự bị chặn |
| CSRF token | Giảm giả mạo request từ nguồn khác | XSS trong origin có thể ảnh hưởng tới luồng request tùy thiết kế |
| Authorization backend | Chặn action/resource ngoài quyền người xem | Không ngăn code chạy trong quyền của chính người xem |
| CSP/Trusted Types | Giảm khả năng active HTML/DOM injection | Không thay xử lý dữ liệu ở output |
| Output encoding/sanitization | Giữ dữ liệu không trở thành markup/code | Cần áp dụng **đúng context và sink** |

Một thiết kế an toàn cần **phòng XSS trực tiếp** và **giới hạn thiệt hại** khi có sai sót. Đặc biệt với UI của quản trị viên, người dùng hỗ trợ khách hàng hoặc tài khoản có quyền truy xuất dữ liệu rộng, cần kiểm tra cả nội dung họ có thể xem và những API hành động mà trình duyệt có thể gọi.

## 23. Multi-tenant, phân quyền và đường hiển thị dành cho quản trị

Một hệ thống nhiều tenant có thể cho phép người dùng A lưu ghi chú mà người dùng B cùng tenant sẽ xem. Nếu dữ liệu được render raw HTML trên dashboard admin, XSS có thể tác động tới người có quyền cao hơn người tạo dữ liệu.

Phải kiểm tra đồng thời:

1. **Ai được ghi nội dung?** Tác giả, đối tác, người gửi email, webhook, file import và người có quyền sửa nội dung.
2. **Ai có thể đọc?** Owner, người dùng trong tenant, nhóm hỗ trợ, administrator, nhân viên vận hành.
3. **Nội dung đi qua màn hình nào?** Trang người dùng, trang quản trị, preview, search, export, notification, email, WebView.
4. **Màn hình dùng sink nào?** Text interpolation, HTML raw, attribute, URL, script, Markdown renderer.
5. **Có các API nhạy cảm trong origin không?** Ví dụ cấu hình phân quyền, xuất dữ liệu hoặc thao tác tài khoản.

Stored XSS có thể được tăng tác động nếu một người quyền thấp tạo dữ liệu mà người quyền cao thường xuyên mở. Bởi vậy, một bản ghi **không công khai** vẫn có thể là vector có rủi ro cao trong dashboard vận hành.

### Authorization vẫn bắt buộc

~~~text
CanCreateComment(user, post)
CanReadComment(viewer, comment)
SafeRender(comment.body, HTML_TEXT_CONTEXT)
~~~

Ba quyết định này độc lập. Output encoding không cấp quyền đọc bình luận. Authorization không ngăn một bình luận đã được phép đọc trở thành mã trong browser. Mọi tenant/resource scope phải do backend xác minh, không dựa vào một `tenantId` tự khai trong request.

## 24. Ma trận kiểm thử Stored XSS

| Trường hợp | Nguồn đầu vào hoặc đường hiển thị | Kỳ vọng |
|---|---|---|
| Bình luận thông thường | Plain text | Hiển thị nguyên nội dung |
| Dấu nhỏ hơn/lớn hơn | `<b>hello</b>` trong plain text | Hiển thị chữ, không tạo element `b` |
| HTML với event handler | Chuỗi `img` có `onerror` | Không xuất hiện executable handler trong DOM |
| Chuỗi giống script | `<script>...</script>` trong text | Không tạo script element từ dữ liệu |
| Dấu nháy kép | Tên hiển thị chứa `"` | Không phá cấu trúc HTML attribute |
| Dấu nháy đơn | Tên hiển thị chứa `'` | Không đổi JavaScript/HTML context |
| Entity encoded | `&lt;img...&gt;` | Không bị decode rồi parse thành markup ngoài ý muốn |
| Unicode/HTML entities | Nội dung có escape và ký tự Unicode | Cách decode/render nhất quán |
| URL có scheme không duyệt | `href` từ nội dung người dùng | Scheme bị chặn hoặc link không được tạo |
| Link hợp lệ | HTTPS tới destination được duyệt | Render link với URL đã validate |
| Markdown raw HTML | User gửi HTML trong Markdown | Bị tắt hoặc sanitize theo policy |
| Markdown plugin/linkify | Tool tạo HTML sau renderer | Markup cuối cùng vẫn qua policy |
| Rich text tags hợp lệ | `<strong>`, `<em>`, `<p>` | Giữ định dạng được phép |
| Event attributes trong rich text | `onload`, `onerror` | Bị loại bỏ |
| SVG/MathML | Markup dùng namespace đặc biệt | Bị chặn hoặc được xử lý theo policy đã review |
| `iframe`/`srcdoc` | Nội dung nhúng | Không tự được phép ngoài chính sách |
| DOM clobbering | HTML có `id`/`name` nhạy cảm | Không làm thay đổi API/logic dựa vào DOM |
| Admin dashboard | Ghi chú từ user được admin xem | Không tạo active markup/script |
| Search preview | Tóm tắt từ database/index | Encoding đúng tại trang kết quả |
| JSON API → DOM | Client nhận JSON rồi render | Dùng `textContent`, không dùng raw `innerHTML` |
| Email/report preview | Dữ liệu lấy lại từ database | Render bằng policy riêng phù hợp kênh |
| File metadata | Tên file/description không tin cậy | Không biến thành HTML |
| Upload SVG | Tệp của user được phục vụ lại | Content type, origin, attachment/sandbox đúng policy |
| CSP chặn handler | Inline event không chạy | Vẫn assert DOM không có unsafe HTML |
| Hai tenant | Cùng record ID khác scope | Không xem dữ liệu ngoài quyền và render an toàn |
| Đổi sanitizer version | Nội dung đã lưu từ phiên bản cũ | Test policy/regression và migration |
| Đầu vào quá dài | Nhiều HTML nodes/nested content | Giới hạn độ dài/độ phức tạp |

**Quan trọng:** một phép thử kiểm tra “JavaScript không chạy” có thể **đậu giả** vì CSP hoặc browser behavior tạm thời ngăn một dạng payload, trong khi ứng dụng vẫn đang render raw HTML. Cần assert cả **cấu trúc DOM** và **không có hành vi ngoài dự kiến**.

## 25. Unit test: textContent giữ chuỗi HTML như dữ liệu

Ví dụ dùng JavaScript trong môi trường DOM/browser; đoạn test có thể được chạy trong môi trường thử nghiệm frontend đã có `document` và assertion framework phù hợp.

~~~javascript
function renderComment(container, body) {
  if (typeof body !== "string") {
    throw new TypeError("Comment body must be a string");
  }

  const paragraph = document.createElement("p");
  paragraph.className = "comment-text";
  paragraph.textContent = body;
  container.replaceChildren(paragraph);
}

function assertSafePlainTextRendering() {
  const container = document.createElement("div");
  const payload =
    '<img src="missing-image" onerror="console.log(1)">';

  renderComment(container, payload);

  const paragraph = container.querySelector(".comment-text");
  if (!paragraph || paragraph.textContent !== payload) {
    throw new Error("Plain text content was not preserved");
  }
  if (container.querySelector("img") !== null) {
    throw new Error("Data was parsed as an HTML element");
  }
  if (container.querySelector("[onerror]") !== null) {
    throw new Error("An event-handler attribute appeared");
  }
}
~~~

Test này tập trung vào **DOM contract**: không có phần tử `img` được tạo từ chuỗi dữ liệu. Nó không cần cố kích hoạt hành vi có hại. Có thể đưa hàm `renderComment` vào source của ứng dụng và dùng unit test DOM từ Jest/Vitest với môi trường DOM đã cấu hình.

### Test bằng hàm pure không cần DOM

Nếu backend dùng HTML text encoder, có thể kiểm đơn vị:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("HTML text encoder escapes markup boundaries", () => {
  const raw = '<b title="x">A&B</b>';
  const encoded = encodeHtmlText(raw);

  assert.equal(
    encoded,
    '&lt;b title="x"&gt;A&amp;B&lt;/b&gt;'
  );
});

test("ordinary text is preserved", () => {
  assert.equal(encodeHtmlText("Xin chào"), "Xin chào");
});
~~~

Ở đây `encodeHtmlText` là hàm ở mục 7, cần import/khai báo trong cùng test module. **Không sử dụng hàm này như HTML sanitizer** hoặc encoder dành cho attribute/script context.

## 26. Integration test: ghi dữ liệu, tải lại trang và kiểm tra browser

Stored XSS có đặc trưng **persisted payload được một route khác đọc lại**. Một test chỉ render một string trực tiếp bỏ qua lỗi ở các bước đọc, transform, cache và template. Vì vậy integration test có thể theo mẫu:

~~~text
Seed hoặc POST comment với nội dung kiểm thử
   -> xác nhận backend ghi thành công
   -> mở lại trang hoặc API từ một session có quyền xem
   -> kiểm tra DOM chứa văn bản nguyên vẹn
   -> kiểm tra không tạo element/event handler không được phép
   -> kiểm tra không có tác động JavaScript ngoài dự kiến
~~~

Ví dụ **Playwright minh họa** (dự án cần tự cung cấp đăng nhập, route và fixture database test):

~~~javascript
import { test, expect } from "@playwright/test";

test("stored comment stays text after save and reload", async ({ page }) => {
  // Fixture login phải được thiết lập ở môi trường test.
  const probe =
    '<img src="missing-image" ' +
    'onerror="window.__storedXssProbe = true">';

  // app route minh họa; dùng tài khoản và post fixture có quyền.
  const create = await page.request.post(
    "/api/posts/post-42/comments",
    { data: { body: probe } }
  );
  expect(create.ok()).toBeTruthy();

  const { id } = await create.json();

  await page.addInitScript(() => {
    window.__storedXssProbe = false;
  });
  await page.goto("/posts/post-42");

  // Fixture UI có data-comment-id trỏ đúng bản ghi.
  const comment = page.locator('[data-comment-id="' + id + '"]');
  await expect(comment).toContainText(probe);
  await expect(comment.locator("img")).toHaveCount(0);
  await expect(comment.locator("[onerror]")).toHaveCount(0);
  expect(
    await page.evaluate(() => window.__storedXssProbe)
  ).toBe(false);
});
~~~

Mã này là **test template**: ứng dụng thực cần xác định cách đăng nhập, endpoint, response shape và selectors. Dùng dữ liệu giả trong database test; không sử dụng tài khoản admin thật, không gửi dữ liệu ra ngoài và không chạy trên production.

Nếu sản phẩm **từ chối lưu HTML ngay từ validation** theo hợp đồng, test có thể khẳng định API từ chối input. Nếu sản phẩm cho phép lưu markup như text, test phải xác nhận lưu được nhưng khi render **không tạo active HTML**. Hai hợp đồng khác nhau đều có thể an toàn nếu được thiết kế và kiểm thử nhất quán.

### Kiểm thử rich text

Với tính năng HTML được phép, kiểm thử:

- `<p>`, `<strong>` và `<em>` còn được render đúng.
- Event attributes không còn trong DOM.
- Link không sử dụng scheme ngoài policy.
- SVG/MathML/iframe bị loại hoặc chịu chính sách riêng.
- Không có thay đổi DOM nguy hiểm sau bước linkify, syntax highlighting hoặc custom rendering.
- Những parser/browser được sản phẩm hỗ trợ có kết quả phù hợp.

Một test rich-text sanitizer chỉ xác nhận output string của thư viện là **chưa đủ** nếu giao diện còn có biến đổi markup ở giai đoạn sau.

## 27. Phát hiện Stored XSS trong code review

Cách review hiệu quả là truy dấu từ **source** tới **sink**:

~~~text
Source:
  req.body.comment
  req.query.title
  upload.filename
  webhook.description
  stored log event
  AI-generated summary

Persistence:
  database / search index / cache / CMS / object storage / queue

Transformation:
  markdown / rich editor / sanitize / linkify / highlight / template

Sink:
  innerHTML / th:utext / dangerouslySetInnerHTML / v-html
  HTML attribute / href / script / srcdoc / raw template
~~~

Đừng bỏ qua dữ liệu đến từ **log, exception, third-party integration, support ticket hoặc nội dung do agent/AI tổng hợp**. Những nguồn này có thể mang text do bên ngoài kiểm soát ngay cả khi đối tượng được lưu bởi một service nội bộ.

### Những câu hỏi cần trả lời

1. Ai có thể thay đổi field được render?
2. Field được lưu ở đâu và được đọc lại qua những API/consumer nào?
3. Field có được render như text, attribute, URL, JavaScript hay HTML fragment?
4. Trong đường hiển thị nào có API raw HTML, escape bypass hoặc template với autoescape bị tắt?
5. Nếu sử dụng sanitizer, nó được chạy **trước lần parse cuối** hay có bước tạo markup sau đó?
6. Có policy về allowed tags/attributes/URLs/SVG/iframes và version thư viện không?
7. Frontend dùng browser APIs trực tiếp ở đâu, ngoài vùng framework kiểm soát?
8. Có các trang admin/support/email preview sử dụng lại dữ liệu với chính sách khác không?
9. CSP và Trusted Types có được thực thi và kiểm thử, hay chỉ ở report-only?
10. Có test lưu → đọc → render và assert DOM/behavior không?

### Dấu hiệu code cần rà soát

~~~text
innerHTML
outerHTML
insertAdjacentHTML
document.write
dangerouslySetInnerHTML
v-html
{@html ...}
th:utext
|safe
mark_safe
<%- ... %>
{{{ ... }}}
srcdoc
DOMParser.parseFromString
createContextualFragment
~~~

Đây là **gợi ý để tìm nơi cần review**, không phải danh sách API phải xóa bằng mọi giá. Nhiều nơi có thể hợp lệ nếu nguồn HTML đã được kiểm soát. Mục tiêu là kiểm chứng ranh giới tin cậy theo từng đường.

## 28. Khắc phục một lỗi Stored XSS đã tồn tại

Khi phát hiện một trường dữ liệu đang được render không an toàn, quy trình sửa nên bao gồm:

1. **Khoanh vùng sink:** xác định mọi nơi đọc cùng field, bao gồm trang công khai, admin, email preview và ứng dụng khác.
2. **Dừng parse dữ liệu như HTML** ở nơi chỉ cần text; dùng autoescaping hoặc DOM text APIs.
3. **Thiết kế rich HTML policy** cho nơi thật sự cần markup; chọn sanitizer đã được duy trì thay vì regex tự viết.
4. **Giới hạn side effects:** rà soát CSP, Trusted Types, quyền API, cookie flags, sandbox và serving origin.
5. **Đánh giá dữ liệu đã lưu:** bản ghi cũ có thể vẫn chứa markup nguy hiểm. Sửa một đường nhập mới **không làm sạch các bản ghi cũ** hoặc những consumers khác.
6. **Không làm hỏng dữ liệu hợp lệ:** khi migration/sanitization, thử nội dung có dấu nháy, Unicode, dấu `<`, ký tự `&`, Markdown và rich text được phép.
7. **Thêm regression tests** qua workflow lưu → đọc → render, bao gồm đường admin.
8. **Theo dõi vi phạm và logs có kiểm soát**, không công khai payload/secret; xử lý theo quy trình ứng phó sự cố nếu có bằng chứng XSS đã bị khai thác.

### Có nên sửa trực tiếp mọi bản ghi trong database?

Không có đáp án “luôn luôn”. Với plain text, giữ dữ liệu gốc và đảm bảo **mọi sink escape đúng** thường đơn giản hơn migration toàn bộ giá trị thành HTML entities. Với rich HTML, có thể cần **sanitize lại dữ liệu cũ** theo policy mới nếu những đường hiển thị hiện tại không thể bảo đảm dữ liệu có phiên bản policy phù hợp.

Nếu phải migrate, cần backup, kiểm thử trên dữ liệu mẫu, xử lý encoding chính xác và tránh tự động decode các bản ghi không rõ provenance. Cách sửa phải thống nhất với schema sản phẩm và mọi consumer.

## 29. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Giải pháp |
|---|---|---|
| “Đã dùng SQL prepared statements nên không có XSS” | Database query khác HTML rendering | Encode/sanitize theo sink |
| “Dữ liệu lấy từ DB là đáng tin” | Có thể do user/third-party ghi trước | Giữ nguồn gốc trust trong toàn bộ luồng |
| “Chặn chuỗi `<script>` là đủ” | Có nhiều dạng markup/attributes và parser behavior | Text API hoặc sanitizer chuyên dụng |
| “Đã HTML-encode nên dùng được trong href” | URL scheme/destination vẫn có ngữ nghĩa riêng | URL policy + attribute-safe insertion |
| “Đã sanitize khi nhập nên khỏi kiểm trang admin” | Sink khác và dữ liệu cũ vẫn tồn tại | Review mọi đường render |
| “Có CSP nên có thể dùng innerHTML raw” | CSP không ngăn mọi HTML injection | Sửa raw HTML sink |
| “Cookie có HttpOnly nên XSS vô hại” | Script có thể tác động trong origin | Phòng XSS và giảm quyền |
| “Markdown không phải HTML” | Renderer có thể tạo HTML, raw HTML hoặc links | Tắt raw HTML, sanitize final fragment |
| “Rich editor chỉ có nút bold/italic” | Client có thể gọi API trực tiếp | Server/client policy rõ ràng |
| “Sanitizer chỉ cần regex bỏ event handler” | HTML parser, nesting, entities, namespaces phức tạp | Thư viện được duy trì + allowlist |
| “JSON response tự chống XSS” | Frontend vẫn có thể gọi `innerHTML` | DOM safe API |
| “Escape HTML khi lưu là tối ưu cho mọi nơi” | Double encode và nhiều output contexts | Lưu data, encode tại output |
| “Sanitize xong thì linkify thế nào cũng được” | Bước sau tạo thêm markup | Sanitize markup cuối cùng |
| “Trang admin không nhận input trực tiếp” | Log/ticket/webhook vẫn đến từ nguồn chưa tin | Review data lineage |
| “Payload test không chạy tức là hết lỗ hổng” | CSP hoặc browser có thể chặn riêng payload đó | Assert DOM structure, policy và behavior |

## 30. Checklist code review Stored XSS

1. Field nào có thể được user, đối tác, webhook, file upload hoặc AI thay đổi?
2. Những field đó có được lưu trong database/cache/CMS/index trước khi hiển thị không?
3. Có danh sách mọi consumer (public, admin, export, preview, email, WebView) của cùng field không?
4. Dữ liệu thuần text có đi qua HTML text encoding hoặc DOM text APIs không?
5. Template framework có autoescape đúng ngữ cảnh không? Có bypass như `th:utext`, `v-html`, `dangerouslySetInnerHTML` không?
6. HTML attributes có được quote, encode theo attribute context và dùng **tên attribute cố định** không?
7. URL có được validate scheme/host/destination theo nghiệp vụ không?
8. Có raw JavaScript/CSS/script data được ghép từ user input không?
9. Nếu có Markdown/rich text, raw HTML có cần bật không? Sanitizer có allowlist cụ thể không?
10. Có SVG, MathML, `iframe`, `srcdoc`, upload HTML hoặc active content không?
11. Sau sanitization còn transformation nào tạo HTML mới không?
12. Có policy cho dữ liệu cũ và các phiên bản sanitizer trước không?
13. CSP/Trusted Types có phù hợp và được test trên browser hỗ trợ không?
14. Backend có kiểm quyền người ghi/người xem, tenant và resource scope không?
15. API actions nhạy cảm có yêu cầu authorization ở server, không dựa vào UI không?
16. Plain text có được lưu như data thay vì encode theo một output context ngay từ database không?
17. Test có đi từ **lưu → đọc → hiển thị**, kiểm DOM và khả năng thực thi không?
18. Có test các đường admin/support và những nguồn như log/filename/third-party không?
19. Có giới hạn kích thước, HTML depth/complexity, media và output không?
20. Các bản ghi cũ, template khác và môi trường browser chưa được test có được xem là phần rủi ro còn lại không?

## 31. Bài tập tình huống: bình luận, đánh giá và trang quản trị

Một nền tảng quản lý giao dịch có:

- Màn hình khách hàng đăng bình luận về đơn hàng.
- Trang người dùng hiển thị danh sách bình luận bằng React.
- Trang quản trị hiển thị bình luận bằng Thymeleaf.
- Email thông báo cho nhân viên hỗ trợ với một đoạn preview.
- Tính năng ghi chú rich text chỉ dành cho người có quyền hỗ trợ.

API tạo bình luận nhận:

~~~json
{
  "orderId": "order-2048",
  "body": "<b>Đơn hàng đã được xử lý</b>"
}
~~~

Yêu cầu:

1. Bình luận khách hàng là **plain text**: chuỗi có `<b>` phải được giữ như dữ liệu hiển thị, không tạo element bold ở UI.
2. Ghi chú nhân viên là **rich text giới hạn**: cho phép `p`, `strong`, `em`, `ul`, `li`, liên kết HTTPS hợp lệ; không cho event handlers, iframe hoặc HTML thực thi.
3. `orderId` phải thuộc phạm vi quyền của người gửi và người xem; không dựa vào ID hợp lệ về format để cấp quyền.
4. React phải render bình luận plain text bằng JSX text; Thymeleaf dùng `th:text`.
5. Email preview phải encode theo template/email client context; không lấy raw rich HTML từ request rồi chèn tùy tiện.
6. Admin không được xem nội dung HTML hoạt động chỉ vì trường đó được lưu trong database.
7. Có test payload text chứa dấu nháy, `<img ... onerror=...>`, `<script>` và URL scheme ngoài policy ở test environment.
8. Có test từ lúc POST bình luận cho tới khi admin xem dữ liệu được lưu, xác nhận DOM và quyền API không thay đổi.
9. Có cơ chế nâng cấp sanitizer/policy mà không làm những bản ghi cũ trở thành nguồn XSS khi render lại.
10. Có CSP, cookie flags và sandbox/attachment policy hỗ trợ giảm hậu quả nếu vẫn có lỗi.

### Sơ đồ thiết kế gợi ý

~~~mermaid
flowchart TD
    A["User nhập bình luận plain text"] --> B["Validate type/length + quyền order"]
    B --> C[("Lưu text nguyên vẹn")]
    C --> D["API trả dữ liệu JSON"]
    D --> E["React JSX text / textContent"]
    C --> F["Thymeleaf th:text"]
    C --> G["Email text/HTML template có encoding"]
    H["Nhân viên nhập rich text"] --> I["Validate quyền + policy HTML"]
    I --> J[("Lưu rich content theo schema")]
    J --> K["Sanitize HTML cuối cùng"]
    K --> L["Render qua HTML sink được kiểm soát"]
~~~

### Tiêu chí đánh giá

Bài làm đạt yêu cầu khi chỉ rõ **nguồn tin cậy của mỗi field**, **nơi lưu**, **ngữ cảnh output**, **phương thức encoding/sanitization**, **quyền của người xem**, và **test thực tế** chứng minh một payload đã lưu không làm trình duyệt tạo nội dung hoạt động trái dự kiến.

## 32. Câu hỏi tự kiểm tra

1. Stored XSS khác Reflected XSS ở đoạn nào trong vòng đời dữ liệu?
2. Một Stored XSS có thể đồng thời là DOM-based XSS không? Cho ví dụ.
3. Vì sao lưu dữ liệu bằng prepared SQL statement không tự phòng Stored XSS?
4. Một JSON API trả về HTML string có tự gây XSS không? Điều gì quyết định?
5. `textContent` khác `innerHTML` thế nào khi gán bình luận do user viết?
6. Tại sao HTML text encoding không thay thế URL scheme validation?
7. Khi HTML attribute được quote, có còn cần encoding/validation theo ngữ cảnh không?
8. Vì sao việc cấm thẻ `<script>` không đủ xử lý mọi HTML injection?
9. Markdown renderer có thể tạo HTML nguy hiểm theo những đường nào?
10. Với rich text, khi nào nên dùng sanitizer và khi nào chỉ cần text API?
11. Vì sao không nên viết HTML sanitizer bằng một vài regex?
12. Bước linkify hoặc highlight sau sanitization có thể tạo vấn đề gì?
13. SVG upload được phục vụ cùng origin cần những cân nhắc gì?
14. `dangerouslySetInnerHTML`, `v-html`, `th:utext` và `|safe` có điểm chung gì?
15. `HttpOnly`, `SameSite` và CSP có giúp giảm tác động nhưng không thay thế việc sửa XSS vì sao?
16. Trusted Types hỗ trợ điều gì, và tại sao một policy cho qua raw HTML không đủ?
17. Vì sao một comment chỉ hiển thị trên trang admin vẫn đáng lo?
18. HTML encoding nên được thực hiện ngay lúc lưu cho mọi trường hay theo output context? Vì sao?
19. Unit test của sanitizer có đủ để chứng minh không có Stored XSS sau khi render không?
20. Một Playwright test Stored XSS cần kiểm cả quá trình lưu/đọc và DOM như thế nào?
21. Nếu CSP chặn một event handler, có thể kết luận raw HTML sink đã an toàn không?
22. Khi vá XSS, những bản ghi đã lưu và các trang preview/export khác phải được xử lý thế nào?

## Kết luận

**Stored XSS** là lỗi vượt ranh giới tin cậy **qua thời gian và qua nơi lưu trữ**: dữ liệu chưa đáng tin được ghi lại rồi bị browser diễn giải thành markup hoặc nội dung thực thi khi hiển thị. Việc dữ liệu nằm trong database, cache, log, CMS hay JSON API không tự biến nó thành nội dung an toàn. Với plain text, ưu tiên **autoescaping, output encoding theo context và DOM text APIs**; với rich HTML thật sự cần thiết, dùng **sanitizer có allowlist được duy trì**, kiểm URL và bảo vệ mọi bước biến đổi trước sink. Kết hợp CSP, Trusted Types, quyền backend, cookie policies và isolation để giảm hậu quả nhưng không coi đó là bản vá thay cho xử lý output đúng. Chứng minh phòng vệ bằng kiểm thử **từ lúc ghi dữ liệu tới khi browser render lại**, bao gồm trang công khai, quản trị và mọi consumer khác. Chỉ khi nội dung vẫn giữ vai trò dữ liệu ở từng ranh giới, Stored XSS mới được ngăn một cách bền vững.
