# Không tin giá trị đã được encode nếu chuyển sang context khác

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, output encoding phải gắn với đúng ngữ cảnh mà dữ liệu sẽ được sử dụng. Một chuỗi đã encode không trở thành dữ liệu an toàn cho mọi nơi. HTML text encoding bảo vệ một text node HTML; nó không biến chuỗi thành JavaScript literal, URL hợp lệ, CSS value, JSON document, SQL parameter hay shell argument. Khi chuyển một giá trị đã encode từ sink này sang sink khác, ký tự escape có thể bị diễn giải khác, bị decode, bị encode lặp hoặc làm thay đổi cú pháp.

Nguyên tắc quan trọng là lưu và truyền dữ liệu theo ngữ nghĩa gốc, sau đó áp dụng kiểm soát dành riêng cho sink cuối cùng. Không gắn nhãn chung như “safe string” cho dữ liệu chỉ vì nó đã qua một encoder. Hãy xem kết quả encoding là một biểu diễn dành cho một context cụ thể, với phạm vi sử dụng hẹp. Nếu dữ liệu rời context ban đầu, hãy quay lại giá trị domain gốc (nếu có) và xử lý lại theo context đích; không tái sử dụng hoặc decode một chuỗi encoded một cách tùy tiện.

## 1. Encoding phụ thuộc vào context

Mỗi parser có ngữ pháp riêng. Cùng một chuỗi có thể là văn bản bình thường trong một nơi nhưng trở thành cú pháp trong nơi khác. Một encoder chỉ bảo vệ cách parser tương ứng diễn giải dữ liệu.

| Context đích | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| HTML body text | Nội dung trong thẻ p | HTML text encoding hoặc DOM text API |
| HTML attribute | Giá trị title trong thẻ div | Attribute encoding, đặt trong dấu nháy; ưu tiên DOM API |
| URL component | Một giá trị query parameter | URL component encoding và URL parser |
| URL destination | href hoặc src | Parse URL, allowlist scheme/host/đích; sau đó serialize vào attribute |
| JavaScript string/value | Dữ liệu trong script | Tránh nội suy; dùng JSON serializer/data channel an toàn |
| CSS property value | Màu hoặc khoảng cách | Typed value, property allowlist, CSSOM |
| JSON | API response/body | JSON serializer |
| SQL | Giá trị truy vấn | Parameterized query/prepared statement |
| Shell/process | Tham số chương trình | API truyền argument array; tránh shell string |
| Log | Structured field | Structured logging và escaping theo log format |

Ví dụ, HTML text encoder có thể đổi dấu nhỏ hơn thành character reference. Trong HTML text node, browser parse character reference thành ký tự hiển thị. Nhưng chuỗi kết quả đó không phải là một JavaScript string đã escape. Nếu đưa nó vào script, dấu ampersand và dấu chấm phẩy vẫn có thể là ký tự trong JavaScript string; encoder HTML không xử lý dấu nháy, backslash, line terminator hay quy tắc JavaScript.

Tương tự, URL encoding một giá trị query không xác thực URL đích. JSON serialization không kiểm tra quyền truy cập object. SQL escaping thủ công không thay prepared statement. Không có một hàm encode tổng quát nào bảo vệ mọi sink.

## 2. Giá trị encoded chỉ có hiệu lực trong context đã chọn

Hãy phân biệt ba thứ:

- **Raw/domain value:** giá trị theo ý nghĩa nghiệp vụ, ví dụ tên hiển thị hoặc ghi chú người dùng.
- **Context-encoded representation:** biểu diễn được tạo để chèn vào một vị trí cụ thể, ví dụ HTML text node hoặc URL component.
- **Trusted structure:** cấu trúc do ứng dụng kiểm soát, ví dụ tên tag, property, SQL statement hoặc command executable.

Ví dụ với dữ liệu đầu vào là chuỗi chứa dấu nhỏ hơn và tên tag:

```text
<notice>Xin chào</notice>
```

Khi render thành HTML body text, encoder có thể tạo ra:

```html
&lt;notice&gt;Xin chào&lt;/notice&gt;
```

Đây là biểu diễn phù hợp để parser HTML tạo ra text node chứa chuỗi gốc. Nếu ứng dụng lấy chuỗi encoded này làm dữ liệu domain rồi đưa vào một template HTML khác, encoder có thể encode ampersand thêm lần nữa và người dùng nhìn thấy literal entity. Nếu ứng dụng HTML-decode chuỗi trước khi gán vào raw HTML sink, markup có thể được khôi phục và parser diễn giải thành element.

Không thể kết luận “đã encode một lần nên an toàn”. Cần biết:
1. Encoder nào đã được dùng?
2. Nó được thiết kế cho context nào?
3. Giá trị đang ở dạng raw hay encoded?
4. Nó đã đi qua parser/decode nào sau đó?
5. Sink cuối cùng hiện tại là gì?

Nếu không trả lời được các câu hỏi này, hãy coi chuỗi là dữ liệu không tin cậy và xử lý lại từ nguồn domain đã xác định.

## 3. Không lưu trạng thái encoded như dữ liệu nghiệp vụ

Thông thường, database và domain model nên lưu giá trị theo ngữ nghĩa gốc sau khi parse, canonicalize và validate theo hợp đồng. Không HTML-encode mọi input trước khi lưu chỉ để dùng lại trên web.

Lưu dữ liệu encoded tạo ra một số vấn đề:

- Cùng một trường có thể được render trong HTML, email, JSON API, mobile app và log; mỗi nơi cần xử lý riêng.
- Người dùng có thể nhìn thấy entity literal khi dữ liệu encoded được đưa vào textContent hoặc một text format.
- Một template auto-escape có thể encode lần nữa, gây double encoding.
- Một lớp decode để “sửa hiển thị” có thể khôi phục cú pháp trước khi dữ liệu đến raw sink.
- Một chuỗi encoded cho HTML text có thể bị tái sử dụng nhầm trong attribute, JavaScript hoặc URL.
- Việc truy vấn, so sánh, tìm kiếm và uniqueness có thể dựa trên biểu diễn đã escape thay vì giá trị domain.

Có thể lưu một bản export hoặc snapshot đã render nếu sản phẩm có nhu cầu lưu tài liệu bất biến. Nhưng cần phân biệt rõ artifact đã render với dữ liệu domain, ghi rõ format/context/version và không tái sử dụng artifact đó như raw input ở một sink khác.

Ví dụ, bảng bình luận nên lưu text bình luận; trang HTML encode khi render; API JSON serialize object; log ghi ID và metadata có kiểm soát. Không cần lưu đồng thời một trường commentHtmlEscaped rồi coi nó là nguồn dữ liệu chính.

## 4. Khi chuyển từ HTML text sang DOM API

Nếu dữ liệu đã HTML-encode cho text node, rồi được gán vào DOM bằng textContent, browser sẽ hiển thị cả các ký tự entity như văn bản. Đây là một dạng lỗi chuyển context: chuỗi đã encode cho HTML parser lại được đưa vào một API nhận raw text.

Ví dụ:

```javascript
const rawComment = "<notice>Xin chào</notice>";
const htmlEncoded = "&lt;notice&gt;Xin chào&lt;/notice&gt;";

// Không đúng nếu muốn hiển thị nguyên văn dữ liệu gốc:
element.textContent = htmlEncoded;

// Đúng: DOM API nhận raw text và giữ nó ở vai trò text node:
element.textContent = rawComment;
```

Với textContent, không cần HTML-encode trước. DOM API tạo text node, không parse chuỗi như HTML. Tương tự, dùng document.createTextNode(rawValue) khi cần thêm text vào một node cụ thể.

Ngược lại, nếu ứng dụng tạo HTML source string, phải dùng encoder phù hợp với vị trí HTML text/attribute hoặc template engine có auto-escaping đã được kiểm chứng. Đừng dùng cùng một biến encoded cho innerHTML và textContent; hai API có semantics khác nhau.

## 5. HTML text, attribute và URL là các context khác nhau

HTML body text và HTML attribute cùng thuộc tài liệu HTML nhưng có parser state khác nhau. Attribute value còn có thể chứa một URL, do đó có thể có nhiều lớp kiểm soát.

Ví dụ:

```html
<p>USER_TEXT</p>
<div title="USER_ATTRIBUTE">...</div>
<a href="USER_URL">Mở liên kết</a>
```

- Với USER_TEXT, encode cho HTML text node hoặc gán qua textContent.
- Với USER_ATTRIBUTE, dùng attribute encoder phù hợp, luôn đặt giá trị trong dấu nháy và ưu tiên DOM API cho attribute không thực thi như title.
- Với USER_URL, parse và validate URL trước; chỉ cho phép scheme/host/port/path được nghiệp vụ hỗ trợ. Sau đó mới đưa URL đã chấp nhận vào href/src và để HTML serializer/attribute encoder xử lý lớp HTML bên ngoài.

HTML-attribute-encoding có thể ngăn một giá trị đóng dấu nháy và tạo attribute mới, nhưng nó không từ chối scheme nguy hiểm. URL component encoding có thể bảo vệ một phần dữ liệu khi đưa vào query, nhưng nó không xác minh destination. Một URL có thể được encode đúng trong attribute mà vẫn dẫn tới đích không được phép.

Khi sử dụng DOM API, setAttribute giúp tránh việc parse chuỗi thành HTML source, nhưng không thay URL validation. Ví dụ:

```javascript
function setProfileLink(anchor, candidate) {
  const parsed = new URL(candidate, window.location.origin);
  const allowedOrigins = new Set([
    window.location.origin,
    "https://profiles.example.test"
  ]);

  if (parsed.protocol !== "https:") {
    throw new Error("Unsupported URL scheme");
  }
  if (!allowedOrigins.has(parsed.origin)) {
    throw new Error("Unsupported URL destination");
  }
  if (parsed.username || parsed.password) {
    throw new Error("Credentials are not allowed in profile links");
  }

  anchor.setAttribute("href", parsed.href);
}
```

Ví dụ dùng allowlist origin rõ ràng và chỉ chấp nhận HTTPS. Điều chỉnh danh sách theo chính sách sản phẩm; nếu chỉ cho phép liên kết cùng origin, bỏ origin ngoài. Không dùng startsWith trên URL string để xác minh host vì tên host có thể chứa chuỗi prefix gây nhầm lẫn.

## 6. Không chuyển HTML-encoded string vào JavaScript

HTML encoder không phải JavaScript string encoder. Một chuỗi an toàn trong HTML body text không được mặc nhiên nhúng vào JavaScript literal.

Ví dụ thiết kế dễ sai:

```html
<script>
  const displayName = "HTML_ENCODED_VALUE";
</script>
```

Ngay cả khi dấu nhỏ hơn đã được đổi thành entity, chuỗi vẫn có thể chứa dấu nháy, backslash, line terminator hoặc nội dung làm thay đổi JavaScript string. Hơn nữa, HTML parser xử lý nội dung trong script element theo quy tắc đặc biệt; HTML character references không được xử lý giống text node thông thường bên trong script raw-text element.

Cách tốt hơn là tránh nội suy dữ liệu không tin cậy vào script source. Đưa dữ liệu qua endpoint JSON, data attribute đã được xử lý đúng context, hoặc API DOM sau khi trang tải. Nếu cần nhúng JSON vào HTML, dùng serializer và cơ chế framework được thiết kế để bảo vệ cả JSON syntax lẫn ranh giới HTML script element. Không tự ghép chuỗi JSON rồi đặt vào script.

Ví dụ browser fetch:

```javascript
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Unable to load profile");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
```

JSON parser tạo object từ response; DOM text API đưa tên hiển thị vào text node. Không cần HTML-decode hay HTML-encode trường JSON trước khi gán textContent.

## 7. Không chuyển HTML-encoded string vào CSS

HTML entity encoding không phải CSS escaping và cũng không xác thực CSS property value. Nếu chuỗi đã HTML-encode được đưa vào style attribute hoặc stylesheet source, các entity có thể được diễn giải ở lớp HTML trước khi CSS parser nhận giá trị, hoặc tạo ra value sai mà ứng dụng tưởng đã an toàn.

Không làm như sau:

```javascript
const encodedColor = htmlEncode(userColor);
styleElement.textContent = ".card { color: " + encodedColor + "; }";
```

Thay vào đó, giữ CSS structure tĩnh và chỉ cho phép token hoặc typed value:

```javascript
const colorTokens = {
  ocean: "#176b87",
  forest: "#28734a"
};

function applyAccent(element, requestedColor) {
  const color = colorTokens[requestedColor];
  if (!color) {
    throw new Error("Unsupported color");
  }

  element.style.setProperty("--accent-color", color);
}
```

CSSOM tránh việc input trở thành một đoạn stylesheet mới, nhưng property và value vẫn phải được giới hạn theo nghiệp vụ. Với URL trong CSS, áp dụng URL policy riêng; không coi CSS escaping hoặc HTML encoding là xác minh scheme/host.

## 8. Không chuyển URL-encoded data thành URL đích

Percent-encoding được dùng để biểu diễn byte trong một URL component. Nó không phải một URL validator và không nên được áp dụng toàn bộ URL như một cách “làm sạch”.

Ví dụ, nếu một trường là từ khóa tìm kiếm, encode nó như query parameter qua URL API:

```javascript
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", rawSearchTerm);

window.location.assign(target.href);
```

URL API xử lý component theo quy tắc phù hợp. Không encode toàn bộ URL string rồi gán vào href; việc đó có thể làm sai scheme, host, separator và cấu trúc query. Không decode một query parameter nhiều lần vì dữ liệu có thể biến đổi thành dấu phân cách hoặc cú pháp sau khi đã kiểm tra.

Nếu nhận URL hoàn chỉnh từ người dùng, parse URL rồi kiểm tra protocol, origin/host, port, credentials và đích theo policy. Encode component không chứng minh URL đó được phép.

## 9. Không chuyển JSON-encoded string thành HTML hoặc JavaScript source

JSON serialization bảo vệ cấu trúc JSON: dấu nháy, backslash, control character và các kiểu dữ liệu được biểu diễn theo JSON grammar. Kết quả không tự động an toàn cho HTML text, HTML attribute, JavaScript source hoặc URL.

Ví dụ JSON response:

```javascript
const responseBody = JSON.stringify({
  displayName: rawDisplayName
});
```

Đây là cách tạo JSON payload cho API. Nếu cần hiển thị giá trị, client parse JSON rồi đưa giá trị vào sink phù hợp. Không lấy toàn bộ JSON string và nối vào innerHTML. Không coi chuỗi do JSON serializer tạo ra là HTML-safe.

Nếu JSON được nhúng trong HTML, phải dùng cơ chế framework/serializer dành cho vị trí đó, xử lý các ranh giới HTML parser đặc biệt. Tốt nhất tách JSON ra response riêng hoặc dùng data binding an toàn. JSON parser ở client không thay validation schema, authorization hay output encoding tại sink tiếp theo.

## 10. SQL, shell và log không được bảo vệ bằng HTML encoding

Một lỗi thiết kế khác là dùng một chuỗi đã HTML-encode rồi cho rằng nó an toàn khi truyền vào database hoặc process.

**SQL:** HTML entity không có ý nghĩa bảo vệ SQL syntax. Dùng prepared statement/parameterized query để dữ liệu được truyền như parameter, không nối chuỗi query. Tên bảng, cột hoặc sort direction thường không thể bind như value parameter; nếu cần lựa chọn động, dùng allowlist identifier cố định.

**Shell/process:** HTML encoding không bảo vệ command line. Ưu tiên gọi process API với executable cố định và argument array, không gọi shell với command string ghép từ input. Validate từng argument theo ý nghĩa chương trình và giới hạn quyền process.

**Log:** HTML encoding không ngăn log injection. Dùng structured logging, giữ trường dữ liệu riêng, xử lý CR/LF và control character theo format log, giới hạn độ dài và redact secret. Không đưa HTML-encoded payload vào log rồi cho rằng nó an toàn.

Ví dụ, chuỗi có newline có thể hiển thị vô hại trong HTML nhưng tạo một dòng log giả nếu được ghi raw vào log text. Cùng một raw value có thể cần ba cách xử lý khác nhau tùy sink.

## 11. Không decode một encoded value để tái sử dụng tùy tiện

Một cách sửa thường gặp khi hiển thị sai là decode entity hoặc percent-encoding cho đến khi chuỗi “trông đúng”. Điều này nguy hiểm vì mỗi lần decode có thể tạo ký tự cấu trúc mới sau bước validation.

Ví dụ khái niệm:

| Giai đoạn | Biểu diễn | Ý nghĩa |
|---|---|---|
| Raw input | Chuỗi domain ban đầu | Dữ liệu cần validate theo schema |
| HTML text output | Character references cho parser HTML | Dùng riêng để tạo text node từ HTML source |
| DOM text API | Raw domain string | Truyền trực tiếp, không cần HTML entity encoding |
| URL component | Percent-encoded bytes | Chỉ dành cho component trong URL |
| JavaScript/JSON | Serialized value | Chỉ dùng theo parser/serializer tương ứng |

Không chạy HTML entity decode, URL decode hoặc unescape JSON trên một chuỗi chỉ vì nó chứa ký tự giống encoding. Chỉ decode khi schema/giao thức xác định rõ dữ liệu hiện tại đang ở lớp encoding đó và thành phần hiện tại sở hữu việc decode. Giới hạn số lớp và thứ tự decode theo hợp đồng; từ chối biểu diễn sai hoặc mơ hồ.

Nếu không biết nguồn gốc của một giá trị legacy, không tự động decode nhiều lần để “đưa về raw”. Cần xác định dữ liệu được tạo ra bởi phiên bản nào, encoder nào, sink nào và chính sách migration có kiểm soát.

## 12. DOM API giúp giữ cấu trúc tách khỏi dữ liệu

DOM API thường an toàn hơn việc ghép HTML string vì dữ liệu được truyền như node value hoặc attribute value, thay vì được parser HTML diễn giải thành cấu trúc mới.

Ví dụ:

```javascript
const card = document.createElement("section");
card.className = "profile-card";

const heading = document.createElement("h2");
heading.textContent = profile.displayName;

const note = document.createElement("p");
note.textContent = profile.note;

card.append(heading, note);
container.appendChild(card);
```

Tên và ghi chú được thêm dưới dạng text node. Class name là hằng số do ứng dụng kiểm soát. Không có input nào được ghép vào HTML source.

DOM API vẫn cần chọn đúng phương thức:

- textContent cho text.
- createTextNode cho text node riêng.
- setAttribute cho attribute không thực thi, với tên attribute do ứng dụng kiểm soát.
- URL API để parse và validate URL trước khi gán href/src.
- CSSOM và property/value allowlist cho style.
- Tránh innerHTML, outerHTML, insertAdjacentHTML, document.write với dữ liệu không tin cậy.
- Tránh đặt dữ liệu vào event handler attribute hoặc script source.

Trusted Types có thể giúp giới hạn việc gán string vào các DOM XSS sinks bằng cách yêu cầu TrustedHTML/TrustedScript/TrustedScriptURL theo policy. Tuy nhiên, Trusted Types không tự sanitize dữ liệu; policy tạo trusted value vẫn phải có logic đúng và chỉ áp dụng cho đúng loại sink. TrustedHTML không phải URL an toàn, TrustedScriptURL không phải HTML fragment, và một trusted value không được tái sử dụng tùy tiện ở context khác.

## 13. Type và API giúp ngăn tái sử dụng nhầm encoded string

Trong codebase lớn, lỗi thường xuất hiện khi mọi giá trị đều được biểu diễn bằng string. Một chuỗi raw, một chuỗi HTML-encoded và một URL đã validate nhìn giống nhau về kiểu dữ liệu, nên caller có thể vô tình truyền nhầm.

Có thể dùng wrapper/type riêng để làm rõ trạng thái:

```typescript
type RawUserText = {
  readonly kind: "RawUserText";
  readonly value: string;
};

type ValidatedHttpsUrl = {
  readonly kind: "ValidatedHttpsUrl";
  readonly value: string;
};

type HtmlTextOutput = {
  readonly kind: "HtmlTextOutput";
  readonly value: string;
};

function renderPlainText(value: RawUserText, node: HTMLElement): void {
  node.textContent = value.value;
}

function setValidatedLink(value: ValidatedHttpsUrl, anchor: HTMLAnchorElement): void {
  anchor.href = value.value;
}
```

Ví dụ này minh họa ý tưởng type boundary; type wrapper không tự chứng minh dữ liệu hợp lệ. Constructor/factory tạo ValidatedHttpsUrl phải parse URL và enforce policy; không export constructor tùy tiện cho mọi caller. HtmlTextOutput chỉ nên được tiêu thụ bởi API tạo HTML source đúng text context, không truyền vào DOM textContent, URL hoặc JavaScript.

Trong ngôn ngữ không có type system mạnh, có thể dùng tên biến, module boundary, object wrapper và API chuyên biệt. Mục tiêu là làm trạng thái dữ liệu rõ ràng và giảm khả năng một encoded string được truyền vào sink sai.

## 14. Kiểm thử chuyển context

Bộ test cần mô phỏng đường đi của cùng một giá trị qua nhiều sink. Không chỉ test encoder độc lập; cần xác minh dữ liệu không bị tái sử dụng sai sau khi đã encode.

| Nguồn | Context đầu tiên | Chuyển sang context khác | Kết quả mong đợi |
|---|---|---|---|
| Tên người dùng raw | HTML text | DOM textContent | Dùng raw domain value; hiển thị đúng, không tạo element |
| Tên người dùng raw | HTML text source | JavaScript string | Không tái sử dụng HTML-encoded output; dùng JSON/data channel |
| URL component | Query parameter | href destination | Parse/validate URL hoàn chỉnh; không coi component encoding là URL policy |
| Màu sắc | HTML text display | CSS property | Dùng token/typed CSS value, không tái sử dụng HTML text output |
| JSON field | API JSON response | HTML body | Parse JSON rồi render field bằng text API/template escape |
| Log field | Structured log | HTML dashboard | Dashboard phải encode theo HTML context; log escaping không thay HTML escaping |

Test chuyển context cần có:

- Dữ liệu chứa dấu nhỏ hơn/lớn hơn, ampersand, dấu nháy đơn/kép, backslash và newline.
- Dữ liệu có entity literal như &lt; và percent sequence như %2F.
- Unicode đa ngôn ngữ, ký tự kết hợp và emoji.
- Dữ liệu được render nhiều lần qua template/partial/component.
- Chuỗi đã HTML-encode bị truyền vào textContent; test xác nhận không dùng encoded representation khi cần raw display.
- Giá trị URL đã percent-encode nhưng có scheme/host không được phép; URL policy phải từ chối.
- JSON string có dấu nháy/backslash và ký tự điều khiển; parse và render đúng.
- Giá trị đi qua cache, queue hoặc database; không có lớp decode/encode tự động không được khai báo.
- DOM test xác nhận đúng text, đúng attribute và không tạo element/script ngoài dự kiến.

Test nên theo dõi cả raw value và output value trong fixture, nhưng không ghi payload nhạy cảm vào log production. Dùng marker giả lập và assert cấu trúc DOM thay vì chỉ so sánh chuỗi HTML.

## 15. Code review và tìm kiếm các điểm chuyển context

Khi review, tìm các API nhận string và có thể parse/diễn giải nó:

- HTML: innerHTML, outerHTML, insertAdjacentHTML, template raw/safe helper.
- DOM text/attribute: textContent, setAttribute, createTextNode; xác minh dùng đúng sink.
- URL: href, src, URL, URLSearchParams, redirect helper.
- JavaScript: eval, Function, script source, event handler, JSON embedded in HTML.
- CSS: cssText, style.setProperty, style element content, insertRule.
- JSON: JSON.stringify, serializer framework, parse lồng nhau.
- SQL: query string builder và parameter binding.
- Shell: process invocation, command string, argument array.
- Log: formatter, multiline field, structured logging.

Tìm các tên hàm như htmlEncode, escapeHtml, urlEncode, decodeURIComponent, unescape, sanitize, safe, raw và wrapper trusted. Mục đích là lần theo data flow: nguồn nào tạo giá trị, encoder nào được gọi, output đi qua parser nào và sink cuối cùng là gì. Tên hàm không đủ để chứng minh đúng context; cần xem implementation và caller.

Một điểm cần review kỹ là helper trả về string đã encoded. Hãy xác định helper được thiết kế cho HTML text, attribute hay một context cụ thể; kiểm tra mọi caller. Nếu helper được dùng ở nhiều sink, tách API theo context hoặc trả typed value để không thể dùng nhầm.

## 16. Ví dụ xuyên suốt: hồ sơ người dùng hiển thị trên web và API

Giả sử hệ thống lưu tên hiển thị, ghi chú và URL hồ sơ của người dùng. Cùng dữ liệu được sử dụng ở web UI, API, email và log.

**Tại API boundary:** parse request, kiểm tra kiểu và giới hạn độ dài. Không HTML-encode trường trước khi đưa vào domain model.

**Tại domain:** lưu tên và ghi chú như text; parse URL hồ sơ thành URL có kiểu và kiểm tra scheme/host theo chính sách. Authorization kiểm tra người dùng có quyền cập nhật hồ sơ.

**Tại HTML UI:** template engine auto-escape đúng context hoặc browser dùng textContent. Không dùng chuỗi HTML-encoded lưu trong database.

**Tại link:** dùng URL đã validate; attribute serializer xử lý lớp HTML. Không nhầm URL component encoding với URL destination validation.

**Tại JSON API:** serializer tạo JSON response từ domain object. Client parse JSON và dùng DOM text API để hiển thị. Không HTML-decode JSON field.

**Tại email:** template HTML email dùng auto-escaping; plain text email dùng text representation. Không tái sử dụng HTML source đã render cho plain text.

**Tại log:** ghi user ID, action và result; redact secret, xử lý newline/control characters theo log format. Dashboard encode field khi hiển thị trong HTML.

Luồng này giữ raw/domain data làm nguồn chính và áp dụng xử lý riêng tại từng sink.

## 17. Lỗi thường gặp

- Tin rằng HTML-encoded string an toàn ở JavaScript, CSS, URL, SQL hoặc shell.
- Dùng HTML-encoded output cho DOM textContent, làm entity hiển thị literal.
- Đưa JSON string vào innerHTML hoặc script source mà không xử lý context ngoài.
- Percent-encode toàn bộ URL rồi coi URL đó đã được xác minh.
- HTML-encode URL nhưng không kiểm tra scheme/host.
- Dùng CSS escape hoặc HTML escape thay property/value allowlist.
- Lưu dữ liệu đã encoded rồi decode nhiều lần ở các service.
- Gọi entity decode để chữa double encoding mà không xác định nguồn và sink.
- Dùng một helper safeString cho nhiều output context.
- Coi setAttribute là đủ để bảo vệ URL hoặc event handler attribute.
- Coi Trusted Types là sanitizer tự động.
- Dùng HTML encoding để chống SQL injection, command injection hoặc log injection.
- Chỉ kiểm tra output source mà không kiểm tra DOM/URL/process/query thực tế.

## 18. Checklist thiết kế

- [ ] Giá trị domain được lưu/truyền theo ngữ nghĩa gốc sau parse, canonicalize và validation.
- [ ] Mỗi encoder được gắn với một context đích rõ ràng.
- [ ] Không tái sử dụng HTML-encoded string trong JavaScript, CSS, URL, JSON, SQL, shell hoặc log.
- [ ] Khi chuyển context, lấy raw/domain value và áp dụng kiểm soát phù hợp với sink mới.
- [ ] Không decode encoded value chỉ vì nó chứa ký tự giống encoding; decode theo schema/giao thức tại đúng boundary.
- [ ] HTML text dùng textContent hoặc HTML text encoder; attribute dùng cơ chế attribute phù hợp.
- [ ] URL được parse và validate scheme/host/đích; URL component encoding chỉ áp dụng cho component.
- [ ] JavaScript source không nhận string nội suy tùy ý; ưu tiên JSON/data channel và DOM API.
- [ ] CSS structure do ứng dụng kiểm soát; property/value dùng token hoặc typed CSSOM.
- [ ] JSON tạo bằng serializer; client parse rồi xử lý từng field theo sink.
- [ ] SQL dùng parameterized query; process dùng argument array; log dùng structured logging.
- [ ] Raw/safe wrapper và Trusted Types policy có phạm vi, nguồn và sink được kiểm soát.
- [ ] Test theo data flow qua nhiều context, bao gồm DOM assertion và regression cho decode/encode lặp.
- [ ] Code review theo dõi từ source qua encoder/parser đến sink cuối cùng.

Không tin giá trị đã được encode nếu chuyển sang context khác vì encoding không tạo ra một trạng thái an toàn tổng quát. Mỗi encoder chỉ bảo vệ một ngữ cảnh và một vị trí sử dụng cụ thể. Giữ dữ liệu domain ở dạng có ý nghĩa, validate theo hợp đồng, rồi serialize/encode hoặc dùng API cấu trúc tại sink cuối cùng. Khi dữ liệu chuyển qua HTML, DOM, URL, JavaScript, CSS, JSON, SQL, shell hay log, hãy áp dụng kiểm soát của context đích và kiểm thử toàn bộ đường đi để tránh bypass, double encoding và injection.
