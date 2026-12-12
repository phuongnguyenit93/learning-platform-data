# HTML-encode rồi đưa cùng giá trị vào JavaScript hoặc URL

## Mục tiêu và phạm vi

Một lỗi thiết kế thường gặp là gọi hàm HTML escape cho input ngay khi nhận được, lưu kết quả đó như giá trị chuẩn rồi tái sử dụng ở mọi nơi: HTML page, JavaScript, URL, JSON hoặc log. Cách làm này nhầm lẫn giữa dữ liệu domain và cách biểu diễn dữ liệu trong một output context. HTML encoding chỉ bảo vệ một số vị trí trong HTML; nó không phải phép chuyển đổi tổng quát cho JavaScript, URL hay mọi sink khác.

Ví dụ, chuỗi `A&B` có thể cần được HTML-encode thành `A&amp;B` khi đặt trong HTML text hoặc attribute. Nhưng nếu cùng chuỗi được đưa vào JavaScript string, `&amp;` là các ký tự literal trong script context chứ không tự trở lại `&`. Nếu đưa vào URL query value, HTML entity cũng không thay thế percent encoding; ký tự `&` có ý nghĩa phân tách parameter trong URL. Ngược lại, percent encoding cho URL không tự bảo vệ một HTML attribute.

Bài học thuộc chương **Anti-pattern** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Mục tiêu là giữ domain data ở dạng có ý nghĩa, sau đó tạo representation riêng đúng context tại từng output sink.

Nguyên tắc cốt lõi:

- Không HTML-encode input như một bước làm sạch toàn cục và không lưu HTML entity làm domain value.
- Xác định chính xác context: HTML text, HTML attribute, JavaScript, URL component, JSON, CSS, log hay HTTP header.
- Dữ liệu đi vào nhiều sink phải được encode/serialize độc lập cho từng sink.
- Với JavaScript, ưu tiên truyền dữ liệu qua JSON/API hoặc DOM API an toàn; tránh nội suy input vào source code.
- Với URL, parse URL, validate scheme/origin và percent-encode từng component; không dùng HTML escaping thay thế.
- Khi URL được đặt trong HTML attribute, xử lý cả hai lớp: URL semantics trước, HTML attribute encoding ở outer context.
- Encode đúng một lần tại output boundary; tránh double encoding và tránh decode tùy tiện để sửa dữ liệu đã encode sai.

## 1. Phân biệt dữ liệu và representation

Domain data là giá trị ứng dụng hiểu theo nghiệp vụ, ví dụ tên hiển thị `A&B`, tiêu đề `Câu chuyện "mùa hè"` hoặc từ khóa tìm kiếm `red & blue`. Representation là cách serialize giá trị đó cho một parser/sink cụ thể.

Cùng một giá trị có thể có nhiều representation hợp lệ:

| Giá trị domain | HTML text | JavaScript/JSON data | URL query component |
| --- | --- | --- | --- |
| `A&B` | `A&amp;B` | JSON string `"A&B"` | `A%26B` |
| `Tom's book` | Có thể giữ apostrophe trong HTML text | JSON string `"Tom's book"` | `Tom's%20book` hoặc form encoding tương ứng |
| `x=y&z` | `x=y&amp;z` | JSON string giữ nguyên | `x%3Dy%26z` |
| `café` | UTF-8 text theo response charset | JSON Unicode/UTF-8 theo serializer | Percent-encoded UTF-8 bytes trong component |

Không có một representation duy nhất dùng an toàn cho mọi cột. HTML entity, JavaScript escape và percent encoding giải quyết các grammar khác nhau.

### 1.1. Không lưu HTML-encoded value làm dữ liệu chuẩn

Giả sử người dùng nhập `Tom & Jerry`. Nếu ứng dụng lưu `Tom &amp; Jerry` vào database như giá trị domain, những nơi đọc lại có thể hiển thị entity literal, tìm kiếm không khớp hoặc phải decode thủ công. Nếu sau đó HTML encoder chạy thêm lần nữa, kết quả có thể thành `Tom &amp;amp; Jerry`.

Thiết kế đúng:

1. Parse và validate input theo schema/field policy.
2. Lưu domain value ở dạng chuẩn theo nghiệp vụ, không phải representation dành cho HTML.
3. Khi render HTML, HTML-encode đúng context.
4. Khi tạo JSON, dùng JSON serializer.
5. Khi tạo URL, parse URL và encode component cần thiết.
6. Khi ghi log hoặc header, dùng serializer/API và policy riêng.

Không decode mọi entity trước khi dùng. Nếu database đã chứa dữ liệu legacy bị HTML-encode, cần migration có hiểu biết về nguồn và semantics; decode mù có thể biến dữ liệu literal thành markup.

### 1.2. Encode tại output boundary

Output encoding nên nằm sát nơi dữ liệu được đưa vào parser đích. Điều này giúp developer nhìn thấy sink và chọn encoder tương ứng. Nếu encode quá sớm, context ở bước nhận input có thể khác context sử dụng sau này; nếu encode quá muộn sau khi đã ghép vào source code, cấu trúc có thể đã bị thay đổi.

Không đặt một hàm `escapeAll()` ở middleware đầu vào rồi coi mọi giá trị downstream là safe. Dùng kiểu dữ liệu/DTO có tên rõ nếu cần phân biệt raw domain value, sanitized rich HTML và serialized output.

## 2. HTML encoding chỉ dành cho HTML context

HTML parser có các context khác nhau, gồm text node, quoted attribute, URL-valued attribute, raw-text element như `script`/`style` và các cấu trúc đặc biệt. Encoder cần phù hợp vị trí cụ thể.

### 2.1. HTML text node

Khi hiển thị chuỗi như text trong HTML, các ký tự có ý nghĩa markup cần được encode hoặc dùng template engine auto-escaping:

```html
<p class="profile-name">{{ displayName }}</p>
```

Đoạn template an toàn khi engine thực sự auto-escape HTML text và không dùng cú pháp raw/unescaped output. Trong DOM API, cách đơn giản là:

```js
const nameNode = document.querySelector("#profile-name");
nameNode.textContent = displayName;
```

`textContent` tạo text node; nó không parse chuỗi thành HTML. Không thay bằng `innerHTML` cho dữ liệu không tin cậy.

### 2.2. HTML attribute

Giá trị động trong attribute phải được quote và encode theo HTML attribute context:

```html
<input type="text" value="{{ displayName }}">
```

Template engine cần thực hiện attribute encoding đúng cách. Tránh attribute không quote, nối chuỗi HTML bằng tay hoặc dùng raw interpolation.

HTML attribute encoding vẫn không xác nhận URL có an toàn hay không. Ví dụ `href` là URL-valued attribute; sau khi tạo URL cần kiểm tra scheme/origin và encode URL component trước khi attribute encoder xử lý representation cuối.

### 2.3. HTML encoding không phải HTML sanitization

Encoding làm dữ liệu hiển thị như text; sanitization giữ lại một tập con markup mà sản phẩm cho phép. Nếu editor cần rich HTML, dùng HTML parser/sanitizer chuyên dụng với allowlist element, attribute và URL scheme. Không HTML-encode toàn bộ rich content rồi decode lại để render, và không dùng regex xóa tag.

Sanitized HTML chỉ được sử dụng ở HTML sink/policy đã định nghĩa. Nó không tự trở thành JavaScript-safe, URL-safe hoặc SQL-safe.

## 3. Vì sao HTML-encode rồi đưa vào JavaScript là sai?

HTML `script` element được parse theo raw-text behavior. Trong phần nội dung script, HTML character references như `&quot;` hoặc `&amp;` không được giải mã như trong text node thông thường trước khi JavaScript engine xử lý source. Do đó, HTML entity không phải JavaScript string escape.

Ví dụ anti-pattern:

```java
String htmlEncoded = htmlEscape(userDisplayName);
String page = "<script>const displayName = '"
        + htmlEncoded + "';</script>";
```

Đoạn này dùng encoder của một ngôn ngữ để tạo source cho ngôn ngữ khác. Có thể làm hỏng dữ liệu hiển thị vì JS nhận các ký tự `&...;` literal; đồng thời không bảo đảm các quy tắc của JavaScript string, template literal hoặc HTML script parsing được đáp ứng.

### 3.1. Script element có thêm một lớp parser

Ngay cả khi chuỗi nằm trong JavaScript string literal, HTML parser vẫn xử lý ranh giới của `<script>` trước JavaScript parser. Một chuỗi chứa closing-script sequence có thể kết thúc raw-text element trước khi JavaScript parser hiểu dấu quote theo ý định của developer. Vì vậy, chỉ dùng JavaScript string escaping cũng không đủ cho mọi cách nhúng vào inline script.

Quy tắc an toàn nhất là không nhúng dữ liệu không tin cậy vào JavaScript source. Giữ code tĩnh trong file ngoài và lấy dữ liệu qua API hoặc DOM.

### 3.2. Ví dụ sai với event handler attribute

Event handler như `onclick` là một HTML attribute chứa JavaScript source. Browser parse HTML attribute và giải mã character references trong attribute value trước khi xử lý handler như code. Vì vậy HTML attribute encoding không thay thế JavaScript context handling bên trong handler.

Anti-pattern:

```java
String htmlEncoded = htmlAttributeEscape(userValue);
String markup = "<button onclick=\"show('"
        + htmlEncoded + "')\">Open</button>";
```

Đây là nhiều lớp context lồng nhau: HTML attribute bao quanh JavaScript handler, bên trong lại có JavaScript string. Một encoder đơn lẻ không giải quyết tất cả. Tránh inline event handler; dùng button markup tĩnh và `addEventListener()` trong file JavaScript.

## 4. Truyền dữ liệu cho JavaScript an toàn

### 4.1. Ưu tiên API/JSON riêng

Code tĩnh có thể lấy dữ liệu qua endpoint JSON:

```js
const response = await fetch("/api/profile", {
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("profile_load_failed");
}

const profile = await response.json();
document.querySelector("#profile-name").textContent = profile.displayName;
```

Server dùng JSON serializer để tạo response. Client parse JSON thành data; sau đó đưa giá trị vào DOM bằng API an toàn. Nếu dữ liệu được đưa vào một sink khác, vẫn phải áp dụng kiểm soát riêng cho sink đó.

### 4.2. Bootstrap data trong HTML

Đôi khi ứng dụng cần nhúng một lượng nhỏ bootstrap data vào trang. Ưu tiên framework serializer có chế độ an toàn cho script context. Nếu dùng `<script type="application/json">`, nhớ rằng nội dung vẫn nằm trong HTML script element và chuỗi `</script>` có thể ảnh hưởng HTML parser trước khi JSON parser chạy.

Yêu cầu cho serializer:

- Serialize bằng JSON library, không nối chuỗi JSON thủ công.
- Escape `<` thành dạng Unicode escape như `\u003C` để dữ liệu không tạo literal closing-script sequence trong HTML source.
- Xử lý các ký tự đặc biệt theo yêu cầu của framework/browser, bao gồm U+2028/U+2029 nếu serializer/runtime cần.
- Không đặt raw user input vào JavaScript source hoặc expression.
- Parse dữ liệu bằng `JSON.parse()` hoặc cơ chế framework, rồi validate schema.

Ví dụ cấu trúc:

```html
<script id="bootstrap-data" type="application/json">
{"displayName":"...JSON_SAFE_SERIALIZER_OUTPUT..."}
</script>
<script src="/assets/app.js" defer></script>
```

```js
const node = document.getElementById("bootstrap-data");
const bootstrap = JSON.parse(node.textContent);
renderProfile(bootstrap);
```

Placeholder trong ví dụ phải được tạo bởi serializer có xử lý script-element termination như mô tả, không phải `JSON.stringify()` đơn thuần rồi ghép tùy ý vào HTML. Nếu framework có API chuyên biệt để serialize bootstrap state an toàn, ưu tiên API đó.

### 4.3. Tránh dynamic code generation

Không đưa dữ liệu vào `eval()`, `new Function()`, string timer hoặc template source. JSON parsing không phải code execution; dùng `JSON.parse()` cho JSON và schema validation sau parse.

Không dùng HTML entity để escape JavaScript string. Nếu một trường hợp đặc biệt buộc phải tạo JavaScript literal, dùng serializer/encoder chuyên dụng cho JavaScript context và vẫn kiểm soát outer HTML script context. Đây là trường hợp cần review kỹ; không tự viết encoder bằng replace.

## 5. Vì sao HTML-encode rồi đưa vào URL là sai?

URL có cấu trúc riêng: scheme, authority, host, port, path, query và fragment. Query parameter value có thể chứa các ký tự như `&`, `=`, `#`, `?` hoặc `%` có ý nghĩa cấu trúc. HTML entity encoding chỉ phục vụ HTML parser; nó không mã hóa URL component.

Ví dụ:

- Giá trị tìm kiếm domain: `red & blue`.
- Nếu đưa nguyên vào query: `?q=red & blue`, dấu `&` có thể được hiểu là phân cách parameter.
- HTML-encode thành `red &amp; blue` rồi ghép vào URL không giải quyết query semantics; khi browser parse HTML attribute, entity có thể được giải mã thành `&` trước khi URL được dùng.
- Cách đúng là encode giá trị query component, ví dụ `red%20%26%20blue` hoặc form encoding tương ứng, rồi serialize URL.

### 5.1. Encode component, không encode tùy tiện cả URL

Ví dụ JavaScript:

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", searchTerm);
url.searchParams.set("page", String(pageNumber));

window.location.assign(url);
```

`URLSearchParams` xử lý query component theo quy tắc form URL encoding. Không tự nối `?q=` với raw input. Nếu cần path segment động, encode từng segment bằng API phù hợp; không encode nguyên URL vì sẽ phá separator như `/`, `?` và `&`.

### 5.2. HTML attribute là lớp ngoài

Nếu URL đã được xây dựng đúng và được đặt vào `href`, output vẫn phải an toàn trong HTML attribute context:

```html
<a href="{{ validatedUrl }}">Mở kết quả</a>
```

Template engine cần attribute-encode giá trị URL cuối. Trình tự khái niệm:

1. Parse/validate URL theo policy.
2. Encode từng path/query component bằng URL API.
3. Serialize URL hoàn chỉnh.
4. Nếu chèn vào HTML, HTML-attribute encode serialized URL.

Không bỏ bước URL validation chỉ vì template engine HTML-escape attribute. Một `javascript:` URL có thể vẫn là một attribute value hợp lệ về HTML syntax nhưng không phù hợp policy ứng dụng.

### 5.3. Validate scheme và destination

Percent encoding không xác nhận đích đến đáng tin. Với redirect hoặc link:

- Parse URL bằng thư viện chuẩn.
- Allowlist scheme, thường chỉ `https` hoặc relative URL theo nhu cầu.
- Kiểm tra origin/host/port nếu chỉ được điều hướng trong hệ thống.
- Xử lý protocol-relative URL, userinfo, redirect chain và hostname canonicalization theo policy.
- Không cho phép `javascript:`, `data:` hoặc scheme khác nếu không có yêu cầu rõ và đánh giá rủi ro.
- Không dùng URL do client gửi làm server-side fetch target nếu chưa có SSRF controls.

HTML-encoding và percent-encoding đều không thay thế allowlist destination.

## 6. Các context lồng nhau cần xử lý theo thứ tự

Output có thể nằm trong nhiều grammar cùng lúc. Ví dụ URL được đặt trong HTML attribute; JavaScript handler nằm trong HTML attribute; JSON bootstrap nằm trong script element. Cần xử lý inner semantics trước, sau đó xử lý outer syntax.

| Ví dụ sink | Lớp bên trong | Lớp bên ngoài |
| --- | --- | --- |
| URL trong `href` | URL parse, scheme/origin validation, component encoding | HTML attribute encoding |
| JSON bootstrap trong script element | JSON serialization an toàn cho script element | HTML raw-text/script-element constraints |
| JavaScript handler trong attribute | JavaScript code/string context | HTML attribute parsing/encoding |
| CSS value trong style attribute | CSS value grammar/allowlist | HTML attribute encoding |

Thứ tự cụ thể phụ thuộc API/template. Không tự gọi nhiều hàm escape theo suy đoán; dùng framework có API context-aware và kiểm thử kết quả browser parse.

### 6.1. Ví dụ URL trong HTML

Giá trị query được encode trước khi URL hoàn chỉnh được tạo; sau đó URL được attribute-encode:

```js
const target = new URL("/search", "https://app.example");
target.searchParams.set("q", searchTerm);
const href = target.toString();
```

```html
<a href="{{ htmlAttributeEncode(href) }}">Search</a>
```

`htmlAttributeEncode` ở đây là API minh họa; trong thực tế ưu tiên template engine auto-escaping để tránh encode hai lần. URL vẫn phải được validate theo scheme/origin policy trước khi render.

### 6.2. Không dùng output của một context ở context khác

Không đặt `htmlEncodedName` vào JavaScript, `urlEncodedName` vào HTML text hoặc `jsonEncodedName` vào SQL. Tên biến nên thể hiện rõ representation để code review phát hiện việc dùng nhầm, nhưng tốt hơn là chỉ tạo representation ngay trước sink và giữ type/abstraction riêng.

## 7. Double encoding và decode sai thời điểm

Double encoding xảy ra khi output representation của một context bị encode lại như thể đó là raw domain data. Ví dụ:

```text
Domain value:       A&B
HTML encoding:      A&amp;B
HTML encode lần 2:  A&amp;amp;B
```

Browser hiển thị `A&amp;B` literal thay vì `A&B`. Lỗi này thường xuất hiện khi lưu HTML-encoded value, rồi template engine lại auto-escape.

### 7.1. Không decode mù để sửa double encoding

Không gọi `htmlUnescape()` nhiều lần trên mọi input trước khi render. Một chuỗi literal `&lt;` có thể là dữ liệu người dùng thực sự muốn lưu. Decode mù có thể biến representation thành markup hoặc thay đổi ý nghĩa dữ liệu.

Xác định nguồn và semantics của dữ liệu legacy trước khi migration. Nếu biết một cột được lưu theo một encoding cụ thể, migration phải có phạm vi, backup, test và quy tắc rõ; không thêm decode tùy tiện vào mọi request.

### 7.2. Encode đúng một lần cho từng sink

Cùng domain value có thể được render ở nhiều nơi:

```text
Raw domain value
   ├── HTML template → HTML text/attribute encoder
   ├── JSON API       → JSON serializer
   ├── URL query      → URLSearchParams/component encoder
   ├── JavaScript     → data channel/JS-context serializer nếu thật sự cần
   └── Log            → structured logger + redaction/limits
```

Mỗi nhánh tạo representation độc lập. Không lấy HTML-encoded output từ nhánh HTML để đưa vào nhánh URL hoặc JavaScript.

## 8. Validation, canonicalization và encoding không thay thế nhau

Việc encode đúng context không chứng minh giá trị hợp lệ về nghiệp vụ; validation cũng không làm output tự an toàn.

Ví dụ một `redirectUrl`:

1. Parse bằng URL parser.
2. Canonicalize host/port theo semantics của parser và policy.
3. Validate scheme và origin theo allowlist.
4. Dùng URL API để tạo query/path component.
5. Khi đưa vào `Location`, dùng framework header API và kiểm tra control character.

Ví dụ một `displayName`: validate độ dài/Unicode/control character theo nghiệp vụ, lưu domain value, sau đó HTML-encode trong template hoặc dùng `textContent`. Không cần xóa `<` khỏi tên nếu nó được hiển thị như text; encoder sẽ bảo đảm browser không coi nó là markup.

### 8.1. Sanitization chỉ khi cần rich markup

Nếu một field là rich HTML, output encoding toàn bộ sẽ hiển thị markup như text; nếu muốn render markup, dùng sanitizer parser-based theo allowlist. Không HTML-encode rồi decode để cố giữ một số tag; quy trình đó dễ sai và tạo parser differential.

Sanitized HTML chỉ được dùng ở sink HTML được xác định. Nếu nội dung được xuất thành JavaScript, URL hoặc CSS, cần xử lý riêng theo context đó.

## 9. Ví dụ Java/JSP và JavaScript

### 9.1. JSP/Servlet: HTML text

```jsp
<p><c:out value="${profile.displayName}" /></p>
```

Ví dụ sử dụng JSTL `c:out` với escaping mặc định cho HTML. Kiểm tra cấu hình tag/library và không bật `escapeXml=false` cho dữ liệu không tin cậy. Không tái sử dụng output đã escape như domain value.

### 9.2. Java/JSP: URL query

Trong Java, tạo query parameter bằng thư viện URL/form encoder phù hợp với contract. Ví dụ minh họa form encoding cho query:

```java
String encodedQuery = URLEncoder.encode(
        searchTerm, StandardCharsets.UTF_8);
String href = "/search?q=" + encodedQuery;
```

`URLEncoder` tạo `application/x-www-form-urlencoded` representation, trong đó space thường thành `+`; đây là semantics phù hợp query/form component, không phải encoder cho path segment hoặc toàn bộ URL. Sau khi tạo URL, template engine vẫn phải encode HTML attribute khi render `href`.

### 9.3. JavaScript: DOM text

```js
const label = document.createElement("span");
label.textContent = profile.displayName;
container.append(label);
```

Không cần HTML-encode trước khi gán `textContent`; nếu đưa `A&amp;B` đã HTML-encode vào `textContent`, người dùng sẽ thấy entity literal. Dùng domain value gốc đã validate.

### 9.4. JavaScript: URL query

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", profile.searchTerm);
searchLink.href = url.toString();
```

Ở đây URL API xử lý query component. Nếu `searchLink` nằm trong DOM, gán thuộc tính bằng DOM API không thay thế validation scheme/origin nếu URL có thể là absolute hoặc do user điều khiển. Ví dụ này tạo relative same-origin URL cố định.

## 10. Kiểm thử anti-pattern

Test cần xác minh dữ liệu được giữ nguyên trong domain và mỗi sink nhận representation phù hợp.

### 10.1. Bộ fixture

Dùng giá trị vô hại nhưng có ký tự đặc biệt:

| Fixture | Mục đích |
| --- | --- |
| `A&B` | Phân biệt HTML entity với URL query separator. |
| `Tom's book` | Kiểm tra quote trong text và attribute. |
| `red & blue = green` | Kiểm tra `&`/`=` trong query component. |
| `café / 東京` | Kiểm tra Unicode/UTF-8. |
| `literal &amp; text` | Phát hiện double encoding và decode sai. |
| `</script> sample` | Kiểm tra script-element serialization. |
| `a?b#c% d` | Kiểm tra URL component boundaries. |

Fixture chỉ là dữ liệu test; không cần thực thi code hay dùng payload phá hoại.

### 10.2. Assertions cho HTML

- HTML text hiển thị đúng domain value, không tạo element mới.
- Attribute giữ nguyên value mong đợi sau browser parse.
- Template auto-escaping được bật và không bị bypass bởi raw output.
- Rich HTML, nếu có, đi qua sanitizer riêng và DOM cuối chỉ có element/attribute được phép.
- Không có double encoding như `&amp;amp;` ngoài trường hợp dữ liệu literal thực sự chứa entity text.

### 10.3. Assertions cho JavaScript

- Dữ liệu không được nối vào executable source.
- Inline event handler không được tạo từ input.
- JSON bootstrap được tạo bởi serializer an toàn cho script element; closing-script sequence không thể kết thúc element.
- `JSON.parse()` tạo lại đúng domain value.
- `textContent` hiển thị literal data; không có DOM node ngoài ý muốn.
- Không có `eval`, `new Function` hoặc string timer để diễn giải dữ liệu.

### 10.4. Assertions cho URL

- Query parameter round-trip về đúng domain value sau URL parse.
- `&`, `=`, `#`, `%`, space và Unicode không làm thay đổi cấu trúc parameter.
- Scheme/host/origin được kiểm tra độc lập với percent encoding.
- Không có redirect tới origin ngoài allowlist.
- HTML `href` attribute parse đúng URL đã validate.
- Không có encode cả URL làm hỏng separator hoặc double encode component.

### 10.5. Kiểm tra source và regression

- Tìm các helper generic như `htmlEscapeInput`, `sanitizeAll`, `escapeForEverywhere` và rà soát call site.
- Tìm nơi lưu giá trị có `&amp;`, `&#...;` hoặc representation output trong database.
- Tìm raw interpolation trong `<script>`, event handler, URL và HTML attribute.
- Xác minh encoder được gọi đúng một lần tại từng sink.
- Kiểm tra cùng domain field được render ở ít nhất hai context khác nhau.
- Kiểm tra framework upgrade không đổi auto-escaping/serialization behavior ngoài dự kiến.

## 11. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| HTML-encode input ngay khi nhận | Lưu representation của một sink làm domain data; dữ liệu bị biến dạng. | Validate input và lưu domain value. |
| Đưa `&quot;`/`&#39;` vào JavaScript source | HTML entities không phải JavaScript escaping trong script raw text. | Tránh inline source; dùng JSON/API hoặc serializer đúng context. |
| HTML-encode trước khi tạo URL query | Không encode URL separator/component; browser có thể decode entity ở attribute parsing. | URL parser/URLSearchParams hoặc component encoder. |
| Percent-encode toàn bộ URL | Phá cấu trúc scheme/path/query separator. | Encode từng component. |
| Dùng URL component encoding cho HTML attribute | Không xử lý HTML attribute grammar. | Sau URL construction, attribute-encode ở outer HTML context. |
| Dùng `innerHTML` với giá trị đã HTML-encoded | Dễ double encode hoặc sai kỳ vọng parser; encoded data không phải sanitizer. | `textContent` hoặc sanitizer cho rich HTML. |
| Dùng JSON.stringify rồi ghép vào script tùy tiện | `</script>` có thể ảnh hưởng HTML parser trước JSON parsing. | Serializer an toàn cho script-element context hoặc API riêng. |
| Decode entity để sửa hiển thị | Có thể biến literal data thành markup hoặc thay đổi ý nghĩa. | Sửa nơi lưu/encode theo nguồn đã xác định; migration có kiểm soát. |
| Dùng một biến `safeValue` cho mọi sink | Không thể biết nó safe trong context nào. | Giữ domain value và tạo representation riêng theo sink. |
| Dựa vào validation thay encoding | Giá trị hợp lệ vẫn có thể phá cú pháp output context. | Validate và encode là hai kiểm soát riêng. |

## 12. Checklist review

- [ ] Domain value được lưu ở dạng nghiệp vụ, không phải HTML/JS/URL-encoded representation.
- [ ] Mỗi output field có sink/context rõ ràng.
- [ ] HTML text và attribute dùng auto-escaping/encoder đúng context.
- [ ] Không dùng HTML entity làm JavaScript string escape.
- [ ] Dữ liệu JavaScript đi qua JSON/API/DOM data channel; không nối input vào source code.
- [ ] JSON nhúng trong script element dùng serializer xử lý an toàn closing-script sequence.
- [ ] Không dùng event handler attribute hoặc `eval`/`new Function` với input.
- [ ] URL được parse và validate scheme/origin; query/path component được encode riêng.
- [ ] URL trong HTML attribute được HTML-attribute encode sau khi URL semantics đã được xử lý.
- [ ] Không dùng percent encoding thay HTML encoding hoặc ngược lại.
- [ ] Rich HTML dùng sanitizer parser-based; không encode rồi decode để giữ markup.
- [ ] Không double encode; không decode mù dữ liệu legacy.
- [ ] Cùng một domain value dùng nhiều sink được encode/serialize độc lập.
- [ ] Có test cho ampersand, quotes, Unicode, entity-like text, `</script>` và URL delimiters.
- [ ] Có test browser/round-trip xác nhận dữ liệu hiển thị và URL giữ đúng semantics.

## Kết luận

HTML-encode rồi đưa cùng giá trị vào JavaScript hoặc URL là anti-pattern vì mỗi parser có grammar riêng. HTML entity không phải JavaScript string escape và cũng không phải URL component encoding; dùng nhầm có thể làm sai dữ liệu, tạo double encoding hoặc vẫn để lại đường injection. Hãy giữ domain data ở dạng chuẩn, validate theo field, serialize JavaScript/JSON bằng cơ chế phù hợp, parse URL và encode từng component, rồi mới HTML-attribute encode nếu URL được render trong markup. Mỗi sink phải có kiểm soát riêng và được kiểm thử qua parser thực tế. Không dùng một biến đã encode cho nhiều context, không decode mù để sửa dữ liệu và không để input trở thành source code.
