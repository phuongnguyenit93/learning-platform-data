# Encode theo context: phòng chống injection bằng cách xử lý dữ liệu đúng ngữ cảnh

## 1. Vì sao phải encode theo context?

Một chuỗi do người dùng cung cấp có thể hoàn toàn hợp lệ về nghiệp vụ nhưng trở nên nguy hiểm khi chương trình **đưa nó vào vị trí có ý nghĩa cú pháp**. Ví dụ, tên hiển thị `<img src=x onerror=alert(1)>` có thể chỉ là dữ liệu văn bản. Nếu chèn nguyên chuỗi vào HTML qua `innerHTML`, trình duyệt có thể hiểu nó là một phần của tài liệu; nếu gán vào `textContent`, nó được hiển thị dưới dạng chữ.

**Contextual encoding (mã hóa/escape theo ngữ cảnh)** là quá trình chuyển những ký tự mang ý nghĩa đặc biệt ở *vị trí đích* thành biểu diễn không còn khả năng điều khiển cú pháp ở vị trí đó. Phương pháp này đặc biệt quan trọng đối với **Cross-Site Scripting (XSS)** và injection vào HTML, URL, thuộc tính, JavaScript, CSS hay XML. Không tồn tại một hàm `escape()` duy nhất an toàn cho mọi vị trí.

Trong mô-đun **Injection Prevention**, dữ liệu không tin cậy có thể đi từ API client, query string, cookie, database, file, API đối tác hoặc kết quả mô hình ngôn ngữ sang các sink khác nhau như SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Bài này tập trung vào **nguyên tắc xử lý đúng ngữ cảnh**: ở các vị trí trình duyệt/render, dùng output encoding hoặc API DOM an toàn; ở SQL, dùng parameterization; với OS command, tách arguments; với prompt, tách dữ liệu khỏi chỉ dẫn có thẩm quyền.

Sau bài học, người đọc có thể:

- Xác định vị trí (*sink*) và ngữ cảnh cú pháp cuối cùng mà dữ liệu được đưa vào.
- Chọn HTML text encoding, HTML attribute encoding, URL component encoding hoặc API DOM an toàn theo trường hợp.
- Nhận biết các vị trí mà chỉ escape ký tự là **không đủ**, như `href="javascript:..."`, event handler hay script động.
- Phân biệt encoding, validation, sanitization, parameterization và các biện pháp giảm rủi ro bổ sung.
- Viết kiểm thử bảo đảm dữ liệu nguy hiểm được hiển thị như dữ liệu và không bị thực thi.

## 2. Cùng một giá trị, nhiều ngữ cảnh khác nhau

Xét chuỗi đầu vào do client kiểm soát:

```text
Tom & Jerry <script>alert(1)</script> "test"
```

Nếu nó được hiển thị trong đoạn văn HTML, các ký tự như `&`, `<`, `>` cần được biểu diễn an toàn để trình duyệt không tạo phần tử `<script>`. Một cách thể hiện đã encode trong HTML text là:

```html
<p>Tom &amp; Jerry &lt;script&gt;alert(1)&lt;/script&gt; "test"</p>
```

Nhưng khi chuỗi được chèn vào một thuộc tính HTML có dấu nháy, dấu nháy tương ứng cũng cần được encode; nếu dùng chuỗi làm một đoạn URL, cần encode theo **thành phần URL** và kiểm tra scheme/đích; nếu nó xuất hiện trong JavaScript, HTML entity encoding không có cùng ý nghĩa với việc escape chuỗi JavaScript.

| Đích nhận dữ liệu | Ví dụ vị trí | Nguyên tắc an toàn |
| --- | --- | --- |
| HTML text node | `<p>DATA</p>` | HTML text encoding hoặc API render text tự escape. |
| HTML attribute có quote | `<input value="DATA">` | HTML attribute encoding, **luôn có quote**; attribute name phải cố định/allowlist. |
| URL path/query component | `/search?q=DATA` | `encodeURIComponent` cho một component; giới hạn protocol/origin của URL hoàn chỉnh. |
| URL trong HTML attribute | `<a href="URL">` | Xây URL đúng quy tắc, **validate scheme**, rồi encode theo HTML attribute khi render. |
| JavaScript string / script block | `<script> ... DATA ... </script>` | Tránh inline insertion; truyền dữ liệu qua kênh tách khỏi script; nếu bắt buộc, cần serializer an toàn cho HTML script context. |
| CSS value / stylesheet | `style="color: DATA"` | Chọn giá trị từ allowlist hoặc dùng CSSOM với validation kiểu; tránh tạo CSS tùy ý. |
| DOM text | `element.textContent` | Gán như văn bản, tránh `innerHTML` cho nội dung text. |
| XML text/attribute | XML element/attribute | XML escaping hoặc API tạo node XML; XPath expression cần phòng vệ riêng. |
| SQL value | `WHERE name = ?` | Placeholder và bind value, không dùng HTML escaping. |
| OS command argument | `execFile(file, args)` | Tách executable và argv, thêm validation/allowlist option, không dùng shell string. |

**Điểm quyết định là nơi giá trị được sử dụng ở bước cuối**, không phải nguồn dữ liệu hay việc nó từng được encode ở bước trước. Một chuỗi đã được encode để hiển thị trong HTML text không tự động an toàn khi được chuyển sang URL, SQL hoặc shell.

## 3. HTML text và HTML attribute

### 3.1. Dữ liệu trong nội dung HTML (text node)

Khi ứng dụng thực sự cần tạo chuỗi HTML, hãy dùng hệ thống template có **auto-escaping** hoặc thư viện output encoding được duy trì. Ví dụ, trong EJS, cú pháp `<%= displayName %>` mặc định escape dữ liệu HTML, trong khi `<%- displayName %>` chèn nội dung raw và không nên dùng với dữ liệu không tin cậy.

```ejs
<h1>Xin chào, <%= displayName %></h1>
<p>Giới thiệu: <%= biography %></p>
```

Nếu `displayName` chứa `<script>`, template engine escape nội dung để trình duyệt hiển thị thành chữ. Tính đúng đắn cần được xác nhận theo phiên bản template engine thực tế; không giả định mọi template engine đều auto-escape ở tất cả các kiểu template.

Khi viết DOM bằng JavaScript, cách rõ ràng hơn là dùng API giữ kiểu văn bản:

```js
const nameFromApi = "<img src=x onerror=alert(1)>";
const heading = document.querySelector("#profile-name");

// Được hiển thị như chữ, không trở thành phần tử HTML.
heading.textContent = nameFromApi;

// Không an toàn với dữ liệu không tin cậy:
// heading.innerHTML = nameFromApi;
```

Lưu ý rằng `textContent` xử lý *văn bản*; nếu cần hiển thị HTML giàu định dạng do người dùng nhập, không thể chỉ chuyển sang `textContent` vì sẽ mất markup. Trường hợp cho phép một tập con HTML cần dùng **HTML sanitizer chuyên dụng** có allowlist thẻ/thuộc tính và được cập nhật theo trình duyệt, rồi tiếp tục áp dụng chính sách render an toàn.

### 3.2. Dữ liệu trong thuộc tính HTML

Trong thuộc tính có dấu nháy, dữ liệu chứa dấu nháy có thể kết thúc sớm giá trị attribute nếu được nối trực tiếp vào markup. Ví dụ nguy hiểm:

```js
// Không an toàn: tạo HTML bằng cách nối dữ liệu client.
const html = '<input value="' + userValue + '">';
container.innerHTML = html;
```

Thiết kế phù hợp hơn là truyền giá trị qua template auto-escape vào **attribute đã cố định tên và được quote**, hoặc dùng DOM property:

```js
const input = document.createElement("input");
input.value = userValue;
container.replaceChildren(input);
```

Ở HTML attribute, HTML escaping xử lý cú pháp quote/markup; nhưng nó không tự ngăn các loại **attribute có ngữ nghĩa thực thi**. Ví dụ, chèn chuỗi vào `onclick`, `onerror` hoặc `srcdoc` nguy hiểm dù đã HTML escape vì trình duyệt sẽ diễn giải chính giá trị đó theo ngữ cảnh script hoặc HTML. Không cho dữ liệu không tin cậy làm tên thuộc tính hay tạo event handler inline; dùng `addEventListener` với callback do ứng dụng viết.

### 3.3. HTML text không giống attribute, JavaScript hay CSS

Không dùng một hàm `escapeHtml` cho mọi nơi chỉ vì dữ liệu cuối cùng nằm “trong trang HTML”. Cấu trúc HTML có nhiều parser lồng nhau: trình duyệt trước tiên parse HTML, sau đó có thể parse URL, JavaScript hoặc CSS trong những vị trí đặc biệt. Escape ở lớp ngoài **không thay thế** các quy tắc của lớp bên trong.

## 4. URL: component encoding và kiểm tra scheme/đích

Khi xây một URL từ dữ liệu người dùng, cần phân biệt hai công việc:

1. **Encode từng thành phần** mà client được phép kiểm soát, như một path segment hoặc một query parameter.
2. **Validate URL hoàn chỉnh** khi người gọi được quyền chọn đường dẫn, host hoặc scheme, để ngăn `javascript:`, các origin ngoài chính sách, hoặc những scheme/tài nguyên không được phép.

Ví dụ Node/Browser JavaScript:

```js
const keyword = "ô tô & xe đạp";
const url = "/search?q=" + encodeURIComponent(keyword);
// /search?q=%C3%B4%20t%C3%B4%20%26%20xe%20%C4%91%E1%BA%A1p

// Cũng có thể dùng URLSearchParams để xây query đúng cách:
const query = new URLSearchParams({ q: keyword }).toString();
const searchLink = "/search?" + query;
```

Không encode **toàn bộ URL** bằng `encodeURIComponent` rồi hy vọng nó vẫn giữ đúng cấu trúc. Không dùng `encodeURI` để thay `encodeURIComponent` cho một query value vì các dấu phân cách như `&` và `=` có thể giữ ý nghĩa cú pháp không mong đợi.

Nếu cần nhận một link do người dùng cung cấp:

```js
function permittedInternalUrl(rawUrl) {
  const candidate = new URL(rawUrl, window.location.origin);
  if (!["https:", "http:"].includes(candidate.protocol)) {
    throw new Error("Unsupported scheme");
  }
  if (candidate.origin !== window.location.origin) {
    throw new Error("External origin is not allowed");
  }
  return candidate.href;
}

const link = document.createElement("a");
link.href = permittedInternalUrl(urlFromApi);
link.textContent = "Mở trang";
```

Ví dụ này cố ý giới hạn URL về cùng origin. Nếu sản phẩm hỗ trợ link ngoài, cần chính sách protocol/origin/hostname riêng. Với việc server tự lấy nội dung từ URL, ngoài injection còn có nguy cơ SSRF; cần xác thực đích kết nối và hạn chế mạng, không chỉ encode URL.

Khi đưa URL đã validate vào markup bằng template, vẫn cần **HTML attribute escaping**:

```ejs
<a href="<%= safeHref %>">Mở liên kết</a>
```

Nếu chỉ escape ký tự HTML mà không kiểm tra scheme, giá trị `javascript:alert(1)` có thể vẫn là URL thực thi khi người dùng bấm vào. **HTML encoding và URL validation là hai lớp khác nhau.**

## 5. JavaScript và CSS: ưu tiên tránh chèn dữ liệu vào cú pháp

### 5.1. Inline script là ngữ cảnh nguy hiểm

Một mẫu dễ gây XSS là ghép trực tiếp giá trị không tin cậy vào JavaScript:

```html
<!-- KHÔNG AN TOÀN: userName được chèn không qua cơ chế chuyên biệt -->
<script>
  const userName = "USER_INPUT";
</script>
```

Nếu chỉ HTML escape chuỗi này, parser trong phần tử `<script>` **không** hoạt động như text node thông thường; HTML entities không tự trở thành các ký tự JavaScript đã escape phù hợp. Ngay cả `JSON.stringify(data)` cũng chưa đủ để nhúng trực tiếp JSON tùy ý vào inline script HTML: những chuỗi như `</script>` có thể kết thúc phần tử script ở tầng HTML trước khi JavaScript parser xử lý.

**Cách ưu tiên:** đưa dữ liệu ra endpoint trả JSON với `Content-Type: application/json`, sau đó lấy qua `fetch`, hoặc đặt dữ liệu qua DOM API/thuộc tính data đã được template HTML attribute-escape rồi đọc bằng `dataset`. Từ JavaScript, dùng `textContent`, `value` và các property an toàn thay vì tạo script hoặc HTML string.

Nếu bắt buộc nhúng JSON trong tài liệu HTML, phải dùng cơ chế serializer chuyên dụng cho **HTML embedding context**, bảo đảm những ký tự nguy hiểm đối với HTML script parsing (đặc biệt `<`, chuỗi kết thúc script và các trường hợp cần escape khác) được xử lý đúng. Không tự viết một hàm thay thế chuỗi sơ sài rồi tái sử dụng ở mọi vị trí.

### 5.2. Dynamic CSS cần allowlist và kiểm tra kiểu

Các giá trị CSS có cấu trúc riêng: property, function, URL, selector hoặc quy tắc stylesheet. HTML attribute encoding không ngăn giá trị CSS có ngữ nghĩa không mong muốn. Khi chỉ cần chọn màu hoặc kiểu hiển thị, dùng mapping cố định:

```js
const colorClass = new Map([
  ["success", "notice-success"],
  ["warning", "notice-warning"],
  ["error", "notice-error"],
]);

const selected = colorClass.get(severityFromApi) ?? "notice-warning";
const badge = document.querySelector("#status-badge");
badge.className = selected;
```

Nếu bắt buộc gán giá trị động, dùng CSSOM/style property và validation cho đúng loại giá trị, ví dụ một kích thước số hợp lệ. Đừng nối dữ liệu người dùng vào `style`, selector hay nguyên khối `<style>`. Đối với `url(...)`, cần thêm chính sách URL tương ứng.

## 6. Contextual encoding khác input validation, sanitization và parameterization

| Kỹ thuật | Áp dụng ở đâu | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Input validation** | Khi nhận dữ liệu, theo hợp đồng field | `sort` chỉ nhận `name`/`newest`; giới hạn số ký tự | Không thể biết hết ngữ cảnh đích; chuỗi hợp lệ vẫn có thể gây XSS nếu render sai. |
| **Canonicalization** | Khi chuẩn hóa theo hợp đồng dữ liệu | Unicode NFC, decode URL đúng một lần | Không loại bỏ các cú pháp nguy hiểm; biến đổi sau validation có thể đổi ý nghĩa. |
| **Output encoding** | Tại hoặc sát sink nơi dữ liệu được render | HTML text/attribute escaping | Chỉ có ý nghĩa trong ngữ cảnh cụ thể; không kiểm tra URL scheme hay quyền truy cập. |
| **HTML sanitization** | Khi chủ động cho phép một phần HTML không tin cậy | Sanitizer allowlist thẻ/attribute | Cần sanitizer chuyên dụng; không thay thế các phòng vệ khác. |
| **SQL parameterization** | SQL query execution | `WHERE id = $1` với value tách riêng | Không bind được tên cột hay hướng `ORDER BY`: dùng allowlist. |
| **NoSQL schema/filter construction** | NoSQL APIs | Nhận scalar đã validate, tự dựng filter | Không truyền object/filter/operator tùy ý từ client. |
| **OS argument separation** | Subprocess | `execFile(binary, ["-e", term])` | Không tự chống option injection hay input mang nghĩa script của chương trình đích. |
| **Least privilege** | Dịch vụ và quyền thực thi | DB account chỉ có quyền cần dùng | Giảm tác động khi một lớp phòng vệ thất bại, không thay thế bảo vệ sink. |

Ví dụ, `sanitize` một chuỗi bằng cách loại dấu nháy đơn trước khi đưa vào SQL không đáng tin cậy như **bind parameters**. Tương tự, bind parameter trong SQL không làm dữ liệu đã lưu trở nên an toàn khi được đưa trực tiếp vào `innerHTML` ở trang quản trị. Mỗi bước sử dụng có ngữ cảnh và cơ chế phòng vệ riêng.

### Một số sink khác trong mô-đun injection prevention

- **SQL:** dùng prepared statements/placeholders và bind values; các phần cấu trúc như tên bảng/cột/`ORDER BY` phải chọn qua mapping cố định. HTML encode dữ liệu SQL có thể làm hỏng giá trị mà không chặn SQL injection.
- **NoSQL:** validate kiểu thật tại runtime, tránh nhận filter object/operator do client tùy ý định nghĩa. Một object như `{"$ne": null}` phải được xử lý theo schema của field, không tự trở thành điều kiện query.
- **OS command:** chọn executable đáng tin cậy, gọi bằng argument vector không qua shell; bảo vệ option/argument injection, đường dẫn và quyền filesystem.
- **LDAP filter:** dùng escape đúng cú pháp LDAP filter, không dùng HTML entity. Theo quy tắc filter, những ký tự như `*`, `(`, `)`, `\` và NUL có biểu diễn escape riêng; parser và library cụ thể quyết định API phù hợp.
- **XPath:** ưu tiên API hỗ trợ biến/binding thay vì nối input vào biểu thức XPath. Nếu thư viện không hỗ trợ, phải có cách dựng string literal đúng với dấu nháy và cấu trúc XPath; HTML escaping không thay thế xử lý XPath.
- **XML/template:** dùng thư viện tạo node/auto-escape đúng ngữ cảnh; không dựng XML hay mã template bằng cách ghép dữ liệu thành cú pháp thực thi.
- **Prompt injection:** không có “escape prompt” phổ quát bảo đảm mô hình bỏ qua chỉ dẫn độc hại. Phải giữ nguồn dữ liệu ít tin cậy tách khỏi chỉ dẫn có thẩm quyền, giới hạn quyền công cụ, kiểm tra hành động và phân quyền dữ liệu.

## 7. Ví dụ end-to-end với Express và EJS

Giả sử API cung cấp dữ liệu hồ sơ `displayName`, `bio` và một ID tài nguyên. Chuỗi có thể chứa dấu nháy, ngoặc nhọn hoặc ký tự HTML; không nên tước những ký tự đó chỉ vì chúng trông đặc biệt.

### Backend tạo dữ liệu cấu trúc an toàn

```ts
import express from "express";
import { z } from "zod";

const app = express();

const profileIdSchema = z.string().regex(/^[A-Za-z0-9_-]{1,40}$/);
const themeSchema = z.enum(["light", "dark"]);

app.get("/profiles/:id", async (req, res, next) => {
  const parsedId = profileIdSchema.safeParse(req.params.id);
  const parsedTheme = themeSchema.safeParse(req.query.theme ?? "light");

  if (!parsedId.success || !parsedTheme.success) {
    return res.status(400).send("Invalid request");
  }

  try {
    // Hàm service giả định đã kiểm tra quyền xem hồ sơ ở backend.
    const profile = await getAuthorizedProfile(req, parsedId.data);
    if (!profile) return res.sendStatus(404);

    // Chỉ encode ID như một URL path segment, do server kiểm soát prefix.
    const profileHref = "/profiles/" + encodeURIComponent(parsedId.data);

    return res.render("profile", {
      displayName: profile.displayName,
      bio: profile.bio,
      profileHref,
      theme: parsedTheme.data,
    });
  } catch (error) {
    return next(error);
  }
});
```

### Template HTML với auto-escaping và allowlist

```ejs
<section class="profile theme-<%= theme %>">
  <h1><%= displayName %></h1>
  <p><%= bio %></p>
  <a href="<%= profileHref %>">Xem hồ sơ</a>
</section>
```

Các điểm bảo vệ trong thiết kế:

1. `displayName` và `bio` có thể chứa các ký tự HTML nhưng được EJS escape ở **HTML text context**, không biến thành thẻ hoặc script.
2. `theme` là enum do server kiểm tra, rồi được EJS encode khi đặt trong attribute. Không cho phép người gọi đưa nguyên `class`, `style` hoặc tên attribute.
3. `profileHref` được server dựng từ prefix cố định và ID đã kiểm tra, encode như một URL component; EJS tiếp tục encode khi dùng trong thuộc tính HTML.
4. `getAuthorizedProfile` cần áp dụng phân quyền theo người gọi và tài nguyên cụ thể; output encoding không thay thế authorization.
5. Khi profile được đọc từ database, nguồn dữ liệu vẫn có thể không tin cậy. Việc từng được lưu hoặc kiểm tra trước đó không thay thế output encoding lúc render.

**Không dùng** cú pháp raw output như `<%- bio %>` cho dữ liệu người dùng. Nếu chức năng cần rich text, phải thiết kế pipeline HTML sanitizer có allowlist phù hợp, kiểm tra chế độ render của template và dùng CSP/Trusted Types như các lớp bảo vệ bổ sung khi triển khai được.

## 8. Các lỗi thường gặp khi encode theo context

### 8.1. Encode quá sớm và dùng sai nơi

Nếu một sản phẩm lưu vào database chuỗi `&lt;hello&gt;` thay cho giá trị gốc `<hello>`, lần hiển thị sau có thể xảy ra **double encoding** (thấy `&amp;lt;`) hoặc một tầng khác tự decode và làm tái xuất hiện cú pháp chưa được bảo vệ. Mặc định hữu ích cho văn bản thông thường là **lưu dữ liệu theo hợp đồng nghiệp vụ**, rồi encode ở gần mỗi sink. Khi có yêu cầu lưu rich HTML đã sanitize, phải quy định rõ định dạng, chính sách và nơi được phép sử dụng.

### 8.2. Nhầm output encoding với URL validation

`<a href="<%= rawUrl %>">` có thể được escape hoàn toàn về mặt HTML attribute mà vẫn trỏ đến `javascript:` hoặc một domain giả mạo. Phải kiểm tra protocol/origin/destination theo mục đích; sau đó mới render bằng attribute encoding.

### 8.3. Tin framework sẽ auto-escape ở mọi API

React mặc định escape dữ liệu trong text node, nhưng `dangerouslySetInnerHTML` mở một đường raw HTML. Vue có `v-html`, Angular có các API bypass sanitizer và nhiều template engine cung cấp toán tử raw output. Không áp dụng các lối tắt đó cho dữ liệu chưa được xử lý bằng cơ chế chuyên biệt. Framework auto-escaping cũng không tự kiểm tra authorization hay nội dung URL.

### 8.4. Cho dữ liệu người dùng chọn cấu trúc mã

Ngay cả khi mỗi giá trị được HTML escape, cho client chọn tên thẻ, tên attribute, event handler, script fragment hoặc CSS selector tùy ý có thể dẫn đến injection. **Cấu trúc phải do server/application kiểm soát**, còn client chỉ được điền các giá trị trong schema đã xác định.

### 8.5. Decode hoặc normalize sau khi đã kiểm tra

Một lớp xử lý khác có thể giải mã entity, percent-encoding hoặc chuẩn hóa Unicode rồi đưa kết quả vào sink mới. Nếu nó thay đổi ý nghĩa của dữ liệu, cần kiểm tra lại sau biến đổi và bảo vệ ở sink cuối cùng. Không có một “đầu vào đã sạch” có thể dùng an toàn mãi mãi.

## 9. Ma trận kiểm thử contextual encoding

| Trường hợp | Input hoặc điểm sử dụng | Hành vi mong đợi |
| --- | --- | --- |
| HTML markup | `<b>Admin</b>` làm tên hiển thị | Hiển thị đúng ký tự, không phát sinh thẻ `b` do input tạo. |
| Ký tự ampersand | `Tom & Jerry` | Hiển thị một dấu `&`; không double-encode. |
| Dấu nháy trong attribute | `" autofocus onfocus="...` | Không thoát khỏi thuộc tính được quote; không tạo attribute mới. |
| HTML script payload | `<script>alert(1)</script>` | Không tạo/phát chạy script khi render thành text. |
| HTML event handler | Chuỗi chứa `onerror` / `onclick` | Không trở thành attribute/event handler được thực thi. |
| URL query value | `a&b=c` | Được encode như **một** query value; không tạo tham số ngoài ý muốn. |
| URL protocol nguy hiểm | `javascript:alert(1)` | Bị từ chối ở bước kiểm tra scheme, không làm `href` điều hướng tới JavaScript. |
| URL origin ngoài chính sách | URL HTTP(S) tới domain khác | Bị từ chối hoặc xử lý theo chính sách link ngoài. |
| Inline script | Chuỗi `</script>` trong dữ liệu | Không được nhúng raw vào script; dùng kênh JSON hoặc serializer HTML-safe. |
| CSS value | CSS string do client gửi | Không tạo quy tắc CSS tùy ý; được thay bằng enum/giá trị validated. |
| SQL value | `' OR 1=1 --` | Không làm đổi cấu trúc query vì bind parameter, bất kể HTML escaping. |
| NoSQL operator | Object chứa `$ne` thay cho chuỗi | Bị schema từ chối hoặc không được truyền thành operator tùy ý. |
| Stored XSS | Lưu một chuỗi HTML rồi đọc từ database | Render lần sau vẫn escape theo context của nơi hiển thị. |
| Template raw output | Có một view sử dụng raw/unescaped interpolation | Kiểm thử phát hiện đường render thiếu escaping; sửa template. |
| Unicode/entity encoding | Dữ liệu có `&lt;`, ký tự Unicode kết hợp | Decode/normalize theo hợp đồng; encode đúng tại sink cuối, không làm lỗi hiển thị hoặc thực thi markup. |

Có thể viết test trên DOM thật hoặc môi trường browser test để xác nhận **không có element/event handler ngoài dự kiến**, thay vì chỉ tìm chuỗi `&lt;` trong HTTP response. Với URL, kiểm tra kết quả đã parse như `protocol` và `origin`, cùng số lượng query parameter. Với SQL và OS command, kiểm tra dữ liệu được truyền bằng binding/argv, không chỉ đối chiếu HTTP status.

## 10. Checklist khi thiết kế một luồng dữ liệu

1. Nguồn dữ liệu ít tin cậy nào đi vào tính năng: request body, URL, cookie, dữ liệu lưu, file, API bên thứ ba hay đầu ra mô hình?
2. Giá trị đến đích nào: HTML text, HTML attribute, URL, JavaScript, CSS, SQL, NoSQL, LDAP, XPath, shell, template hay LLM?
3. Tên thẻ, tên attribute, SQL identifier, executable, option hoặc chỉ dẫn có thẩm quyền có được giữ cố định hoặc chọn qua allowlist không?
4. Có thể dùng API xây dựng cấu trúc an toàn như `textContent`, `setAttribute` cho thuộc tính cho phép, `URLSearchParams`, parameterized query hoặc `execFile` thay cho ghép chuỗi không?
5. Nếu dùng template engine, vị trí nào auto-escape và vị trí nào hỗ trợ raw output? Có đường đi không tin cậy tới raw HTML, inline event handler hoặc script không?
6. URL có được encode theo từng component và validate protocol/origin theo nghiệp vụ trước khi render không?
7. HTML/CSS/JS có được xử lý theo **đúng ngữ cảnh cuối cùng** không? Có trường hợp decode, normalize hoặc sử dụng lại dữ liệu làm thay đổi context không?
8. Rich text có cần HTML sanitizer chuyên dụng không? Chính sách thẻ, thuộc tính, URL và cập nhật sanitizer đã rõ ràng chưa?
9. Đã kiểm thử ký tự `< > & " '`, payload có event handler, URL scheme nguy hiểm, dữ liệu lưu rồi hiển thị lại và double encoding chưa?
10. Đã dùng CSP, Trusted Types (nếu nền tảng hỗ trợ), phân quyền và giới hạn quyền dịch vụ làm lớp bảo vệ bổ sung cho những chỗ có nguy cơ cao chưa?

**Nguyên tắc cốt lõi:** chỉ quyết định cách xử lý dữ liệu khi biết **cú pháp và ngữ cảnh chính xác ở nơi nó được sử dụng**. Dữ liệu đưa vào HTML text cần escaping cho HTML text; URL cần xây và kiểm tra theo quy tắc URL; SQL cần bind parameters; shell cần argument separation; các sink khác cần cơ chế riêng. Kiểm tra đầu vào theo hợp đồng và xử lý an toàn tại sink phải cùng tồn tại để dữ liệu không tin cậy không trở thành lệnh hay cú pháp thực thi.
