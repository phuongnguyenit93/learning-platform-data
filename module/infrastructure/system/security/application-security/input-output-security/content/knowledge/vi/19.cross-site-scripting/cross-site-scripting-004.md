# Context-sensitive output encoding

## Mục tiêu và phạm vi

Cross-site scripting (XSS) xảy ra khi trình duyệt diễn giải dữ liệu không tin cậy thành HTML, JavaScript hoặc một cấu trúc có thể thực thi/thay đổi trang. Một giá trị có thể hợp lệ về nghiệp vụ nhưng vẫn chứa ký tự có ý nghĩa trong cú pháp của nơi hiển thị. Ví dụ tên hiển thị có thể chứa dấu `<`, dấu nháy hoặc chuỗi giống một thẻ HTML; nếu nối trực tiếp vào markup, trình duyệt có thể diễn giải nó thành element hay thuộc tính.

Output encoding theo ngữ cảnh (context-sensitive output encoding) biến dữ liệu thành dạng an toàn cho đúng vị trí cú pháp nơi dữ liệu được chèn vào. Cùng một chuỗi cần cách xử lý khác nhau khi đặt trong HTML text node, HTML attribute, URL component, JavaScript, CSS hoặc JSON. Không có một hàm `escape()` duy nhất phù hợp với tất cả các ngữ cảnh.

Bài học thuộc chương **Cross-site scripting** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Trọng tâm ở đây là chọn đúng encoder hoặc API an toàn tại từng sink để trình duyệt tiếp tục coi dữ liệu là dữ liệu, không coi nó là cú pháp.

Nguyên tắc chính:

- Encode tại điểm xuất dữ liệu, ngay trước khi đưa giá trị vào sink.
- Xác định chính xác parser/context đang xử lý vị trí đó; HTML text, attribute, URL, JavaScript và CSS có grammar khác nhau.
- Ưu tiên API DOM và template engine có auto-escaping đúng context thay vì tự nối chuỗi markup hoặc source code.
- Nếu một giá trị nằm trong các context lồng nhau, xử lý từng lớp theo đúng thứ tự; ví dụ URL component trước, HTML attribute sau.
- Không lưu dữ liệu nghiệp vụ dưới dạng đã HTML-escape để dùng lại ở mọi nơi.

## 1. Vì sao encoding phải phụ thuộc ngữ cảnh

Trình duyệt không nhìn mọi output như văn bản thuần. Nó có thể parse HTML, sau đó parse URL, JavaScript, CSS hoặc SVG theo quy tắc riêng. Ký tự đặc biệt trong một context có thể vô hại ở context khác.

Ví dụ cùng một giá trị `A&B`:

| Nơi sử dụng | Cách biểu diễn phù hợp | Lý do |
| --- | --- | --- |
| HTML text | `A&amp;B` trong HTML source, hoặc gán bằng `textContent` | `&` có ý nghĩa trong HTML character reference. |
| Query parameter | `A%26B` hoặc để URL API tự serialize | `&` phân tách query parameter. |
| JSON string | JSON serializer tạo chuỗi hợp lệ | JSON có quy tắc escape riêng. |
| SQL value | Parameterized query | SQL parser có grammar riêng; không dùng HTML encoding. |
| Log field | Structured logger và xử lý control character | Log record có ranh giới riêng; HTML entity không bảo vệ log. |

Encoder sai context có thể làm hỏng nội dung hoặc không ngăn được XSS. Ví dụ HTML-escape một chuỗi rồi đưa vào JavaScript string không bảo đảm an toàn cho JavaScript parser. Tương tự, percent-encode một URL không chứng minh scheme hoặc host của URL là đáng tin cậy.

### 1.1. Xác định sink trước khi chọn encoder

Trước khi render, hãy lần theo luồng dữ liệu và trả lời:

1. Dữ liệu được đưa vào HTML text, attribute, URL, script, style, SVG hay một API DOM?
2. Giá trị có nằm trong một context khác không, ví dụ URL nằm bên trong `href` attribute?
3. Template engine/framework đã tự encode ở vị trí đó chưa?
4. Giá trị có phải nội dung rich text được phép chứa HTML hay chỉ là văn bản thuần?
5. Sau khi encode, có lớp nào decode hoặc diễn giải lại dữ liệu không?

Không chọn encoder dựa trên tên trường hoặc nguồn dữ liệu. Một trường `description` có thể được hiển thị trong HTML text ở trang này, được đưa vào query parameter ở trang khác và được serialize thành JSON ở API. Sink quyết định cách encode.

### 1.2. Validation, sanitization và encoding có vai trò khác nhau

| Kỹ thuật | Mục đích | Ví dụ |
| --- | --- | --- |
| Input validation | Chấp nhận giá trị đúng schema, kiểu và quy tắc nghiệp vụ | ID đúng định dạng, trạng thái thuộc enum. |
| Canonicalization | Đưa biểu diễn tương đương về dạng thống nhất trước khi so sánh | Chuẩn hóa Unicode hoặc parse URL theo quy tắc chuẩn. |
| Sanitization | Giữ lại một tập cấu trúc được phép khi sản phẩm chủ động hỗ trợ nội dung có cấu trúc | HTML sanitizer allowlist cho rich text. |
| Output encoding | Giữ dữ liệu ở dạng data trong grammar của sink đích | HTML-escape khi render text; encode URL component. |

Validation không thay thế output encoding. Một tên sản phẩm đúng độ dài và đúng Unicode vẫn có thể chứa `<` hoặc dấu nháy. Sanitization cũng không phải encoder tổng quát; chỉ dùng khi thực sự cho phép một cấu trúc như HTML.

## 2. HTML text node

HTML text node là vị trí văn bản nằm giữa các thẻ, ví dụ:

```html
<p>Giá trị hiển thị ở đây</p>
```

Khi tự tạo HTML source, các ký tự quan trọng cần được encode tối thiểu gồm `&`, `<` và `>`. Một HTML encoder chuẩn thường xử lý thêm dấu nháy theo chính sách thư viện. Dùng template engine auto-escaping hoặc API DOM như `textContent` sẽ an toàn và dễ bảo trì hơn.

### 2.1. Dùng textContent

```js
const message = document.createElement("p");
message.textContent = userSuppliedMessage;
container.append(message);
```

`textContent` tạo nội dung văn bản. Trình duyệt không parse chuỗi thành thẻ HTML. Nếu người dùng nhập `<img src=x onerror=...>`, chuỗi đó được hiển thị như text thay vì tạo image element.

Đây thường là lựa chọn tốt nhất khi cần hiển thị văn bản thuần trong client-side code. Không chuyển sang `innerHTML` chỉ để hiển thị dấu câu hoặc entity.

### 2.2. Dùng template engine auto-escaping

```html
<p>{{ displayName }}</p>
```

Ví dụ giả định cú pháp `{{ ... }}` của template engine đang dùng auto-escape HTML. Giá trị phải được truyền như data và engine encode khi render. Hãy xác minh cấu hình của engine, loại template và cú pháp raw; không phải mọi template engine hoặc mọi cú pháp interpolation đều tự escape.

Nếu tự encode thủ công rồi đưa vào template auto-escape, dữ liệu có thể bị double encode. Hãy chọn một lớp chịu trách nhiệm HTML encoding và giữ dữ liệu nghiệp vụ ở dạng chưa encode.

## 3. HTML attribute context

Attribute có cú pháp riêng. Giá trị nên được đặt trong dấu nháy và encode phù hợp với HTML attribute context. Tên attribute phải cố định do ứng dụng quản lý.

Ví dụ dùng DOM API:

```js
const input = document.createElement("input");
input.setAttribute("value", userSuppliedName);
```

Ví dụ template:

```html
<input type="text" value="{{ displayName }}">
```

Template engine cần thực hiện attribute encoding. Không nối input vào markup và không cho dữ liệu quyết định tên attribute.

### 3.1. Không đưa dữ liệu vào event handler attribute

Tránh các vị trí như:

```html
<button onclick="...">
<img onerror="...">
```

Đây là JavaScript execution context nằm trong HTML attribute. HTML attribute encoding đơn thuần không phải cách an toàn để nhúng một biểu thức JavaScript. Dùng event listener trong code tĩnh:

```js
button.addEventListener("click", () => {
  submitForm();
});
```

Nếu cần truyền giá trị cho handler, giữ giá trị trong object hoặc DOM property/data field rồi đọc bằng code tĩnh. Không tạo source code từ input.

### 3.2. Tên attribute và cấu trúc markup phải cố định

Không dùng input làm tên attribute, tên thẻ hoặc mảnh markup. Ví dụ `setAttribute(attributeName, value)` chỉ an toàn khi `attributeName` được chọn từ allowlist phù hợp; một tên như `onclick` có ngữ nghĩa thực thi. Tốt hơn là map lựa chọn client sang một tập tên thuộc tính cố định và chỉ cho phép thuộc tính thực sự cần.

HTML attribute encoding bảo vệ giá trị trong attribute đã chọn. Nó không biến một attribute nguy hiểm thành an toàn và không xác thực URL trong `href` hoặc `src`.

## 4. URL trong HTML và URL component

URL thường xuất hiện trong `href`, `src`, `action` hoặc thuộc tính điều hướng. Có hai lớp grammar cần xử lý:

1. URL parser: scheme, host, port, path, query và fragment phải có cấu trúc hợp lệ; đích điều hướng phải tuân theo allowlist của ứng dụng.
2. HTML parser: nếu URL được đặt trong attribute HTML, toàn bộ attribute value phải được encode cho HTML attribute context.

Ví dụ:

```js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", userSearchTerm);
const href = url.toString();
link.setAttribute("href", href);
```

URL API xử lý query component; DOM API đặt giá trị vào attribute. Nếu dùng template, template engine cần tiếp tục HTML-escape `href` như attribute. Đây là hai bước bảo vệ hai context khác nhau, không phải lặp cùng một encoder.

### 4.1. Validate scheme và host

Percent encoding hoặc HTML attribute encoding không ngăn open redirect hay `javascript:` URL. Nếu người dùng có thể cung cấp URL:

- Parse bằng URL library chuẩn.
- Chỉ cho phép scheme cần thiết, thường là `https` (và `http` nếu nghiệp vụ thực sự yêu cầu).
- Với redirect hoặc link tới hệ thống nội bộ, kiểm tra hostname/origin/port theo allowlist chính xác.
- Ưu tiên mã đích nội bộ ánh xạ sang URL do server quản lý thay vì nhận URL tuyệt đối tùy ý.
- Từ chối URL không parse được, userinfo bất thường hoặc thành phần không được hỗ trợ.

Không dùng phép so khớp hậu tố hostname đơn giản như `endsWith("example.com")` vì có thể chấp nhận `attackerexample.com`. So sánh hostname đã parse theo quy tắc domain/subdomain có ranh giới rõ.

### 4.2. Encode từng URL component

Query value và path segment cần được encode theo component. Dùng `URLSearchParams` cho query; dùng URL builder hoặc `encodeURIComponent()` cho một path segment khi phù hợp. Không encode toàn bộ URL bằng một hàm component encoder vì sẽ phá các dấu phân cách cấu trúc.

Không encode query value trước rồi đưa vào `URLSearchParams.set()`. API này nhận giá trị thô và tự serialize; encode trước có thể khiến dấu `%` bị encode lần nữa.

## 5. JavaScript context

JavaScript có grammar riêng và có thể thực thi code. Nguyên tắc an toàn nhất là không nhúng dữ liệu không tin cậy trực tiếp vào JavaScript source.

### 5.1. Tránh nối input vào script

Không tạo inline script bằng string concatenation hoặc template literal chứa input:

```js
// Không an toàn: dữ liệu trở thành một phần của JavaScript source.
const script = "showMessage('" + userInput + "')";
```

Dấu nháy, backslash, newline, comment marker và các chuỗi có thể kết thúc script element làm việc escape thủ công rất dễ sai. HTML parser cũng có thể nhận `</script>` trước khi JavaScript parser xử lý nội dung.

Ưu tiên truyền dữ liệu qua endpoint JSON riêng rồi gọi hàm bằng code tĩnh:

```js
const response = await fetch("/api/page-data");
const pageData = await response.json();
showMessage(pageData.message);
```

Khi đưa `pageData.message` lên trang, dùng `textContent` hoặc template auto-escaping. JSON parsing không tự làm giá trị an toàn cho `innerHTML`.

### 5.2. Nếu phải nhúng dữ liệu trong script

Nếu kiến trúc cần bootstrap data trong HTML, dùng serializer chuyên dụng cho JavaScript/HTML script context. Một mẫu phổ biến là serialize object thành JSON rồi escape ký tự `<` thành `\u003C` (có thể escape thêm `>`, `&`, U+2028 và U+2029 theo helper đã được kiểm chứng). Như vậy chuỗi `</script>` không xuất hiện nguyên dạng trong HTML source.

Không chỉ gọi `JSON.stringify()` rồi chèn kết quả thẳng vào `<script>`. JSON serializer bảo đảm cú pháp JSON, nhưng HTML parser vẫn có thể kết thúc script element khi gặp end tag. Nếu dùng `<script type="application/json">`, nội dung vẫn nằm trong script element và cũng cần script-safe serialization.

Client nên đọc data block qua `textContent` rồi parse bằng `JSON.parse()`. Không lấy nội dung đó rồi đưa vào `innerHTML` hoặc compile như JavaScript.

### 5.3. JavaScript string và JSON không phải cùng context

JSON string escaping và JavaScript source escaping có nhiều điểm tương đồng nhưng không nên tự coi là thay thế cho nhau trong mọi vị trí. JSON serialization phù hợp khi truyền dữ liệu theo JSON contract; script-safe JSON serialization cần thêm xử lý để HTML parser không nhận diện thẻ đóng script. Với JavaScript source, ưu tiên loại bỏ việc nhúng dữ liệu thay vì viết một encoder tự chế.

Không đưa dữ liệu vào inline event handler, `eval`, `Function`, `setTimeout(string)` hoặc `setInterval(string)`. Dùng callback/function reference đã viết trong code và truyền giá trị qua tham số.

## 6. CSS context

CSS cũng là một ngôn ngữ có cú pháp. Dữ liệu không tin cậy đưa vào selector, property, URL trong CSS hoặc style block có thể làm thay đổi style và trong một số môi trường tạo ra hành vi không mong muốn.

Ưu tiên không đưa input trực tiếp vào CSS source:

- Map lựa chọn giao diện sang class cố định hoặc enum allowlist.
- Dùng DOM style property cho giá trị đã validate theo loại và miền cụ thể, ví dụ số pixel trong một khoảng hợp lý.
- Không nối input vào selector, property name, `style` attribute hoặc `<style>` block.
- Không cho dữ liệu client điều khiển `url(...)` trong CSS.

Ví dụ:

```js
const allowedSizes = new Set(["small", "medium", "large"]);
const requestedSize = formData.size;

if (!allowedSizes.has(requestedSize)) {
  throw new Error("Unsupported size");
}

panel.classList.add(`panel-${requestedSize}`);
```

Ở đây input chỉ chọn một class đã được ứng dụng định nghĩa. Không tạo CSS source từ chuỗi tùy ý.

CSS escaping không phải giải pháp chung cho HTML, JavaScript hoặc URL. Nếu không có nhu cầu thực sự phải sinh CSS động, tránh hoàn toàn việc chèn dữ liệu vào CSS grammar.

## 7. SVG, MathML và các context đặc biệt

SVG được nhúng trong HTML có thể chứa element, attribute và URL reference; một số cấu trúc có khả năng kích hoạt script hoặc tải tài nguyên tùy môi trường và cách nhúng. Không xem SVG là ảnh vô hại chỉ vì file có đuôi `.svg`.

Nếu cần hiển thị SVG do người dùng tải lên:

- Ưu tiên rasterize hoặc phục vụ như file tải xuống với media type và header phù hợp nếu không cần tương tác SVG.
- Nếu phải inline SVG, dùng sanitizer chuyên dụng có allowlist element/attribute/URL đã được duy trì và kiểm tra cấu hình.
- Không nối trực tiếp SVG source vào HTML hoặc gán vào `innerHTML`.
- Loại bỏ script, event handler, external resource và các cấu trúc không cần thiết theo policy.

MathML và các loại markup có namespace cũng cần parser/sanitizer hiểu đúng định dạng. HTML text encoder không phải sanitizer cho SVG/MathML; sanitizer HTML tổng quát cũng có thể không đủ nếu cấu hình không hỗ trợ namespace đó.

## 8. JSON và các API DOM an toàn

JSON serializer tạo JSON text hợp lệ. Khi server trả JSON riêng, khai báo `Content-Type: application/json`, serialize bằng framework và để client gọi `response.json()`. Không HTML-escape toàn bộ JSON trước khi serialize.

Ở client, chọn API theo mục đích:

| Mục đích | API phù hợp | Tránh |
| --- | --- | --- |
| Hiển thị văn bản | `textContent`, `createTextNode` | `innerHTML` với string không tin cậy. |
| Đặt attribute cố định | `setAttribute()` với tên attribute do code chọn và value đã validate | Nối chuỗi HTML hoặc tên attribute do client quyết định. |
| Tạo link | `URL`/`URLSearchParams`, kiểm tra scheme/host, sau đó `setAttribute` | Ghép query thủ công hoặc tin URL do client gửi. |
| Tạo element | `createElement()` rồi gán property an toàn | Parse chuỗi input thành markup. |
| Xử lý event | `addEventListener()` với function reference | Inline handler và code string. |
| Trả JSON | JSON serializer và media type chính xác | Nối JSON bằng chuỗi hoặc trả JSON như `text/html`. |

Không phải mọi API DOM đều tự an toàn cho mọi thuộc tính. Ví dụ `setAttribute("href", value)` vẫn cần kiểm tra URL scheme/host; `setAttribute("onclick", value)` vẫn tạo event handler attribute và không nên dùng. Hãy chọn tên thuộc tính cố định, API đúng và validation bổ sung theo semantics.

## 9. Sanitization cho rich text

Nếu sản phẩm cho phép người dùng viết bài rich text có một số thẻ HTML, output encoding toàn bộ nội dung sẽ hiển thị markup như text và không đáp ứng tính năng. Khi đó cần sanitization bằng thư viện chuyên dụng, không phải tự viết regex.

Policy sanitizer nên quy định rõ:

- Element được phép, ví dụ một tập giới hạn như `p`, `strong`, `em`, `ul`, `li`.
- Attribute được phép, thường loại bỏ event handler và attribute không cần.
- URL scheme được phép trong `href`/`src`; loại bỏ scheme nguy hiểm và đích không phù hợp.
- Cách xử lý SVG, MathML, namespace, CSS và embedded content; mặc định loại bỏ nếu không cần.
- Phiên bản thư viện, policy và cách re-sanitize khi cập nhật do phát hiện lỗ hổng.

Sanitization và output encoding giải quyết hai mục đích khác nhau. Sau khi sanitize, nội dung HTML được render qua API có chủ đích cho rich text. Nếu cùng nội dung được dùng như văn bản trong email, JSON hoặc log, phải encode theo sink đó.

Không nối thêm dữ liệu chưa sanitize vào một chuỗi đã được đánh dấu safe. Không coi một giá trị `SafeHtml` là an toàn trong URL, JavaScript hoặc CSS context.

## 10. Template engine và trách nhiệm auto-escaping

Template engine có auto-escaping giúp giảm lỗi khi đưa dữ liệu vào HTML text hoặc attribute. Tuy nhiên cần xác minh:

- Auto-escape có bật cho đúng loại template và loader không?
- Cú pháp interpolation nào tự escape, cú pháp nào bypass như raw/triple braces/safe filter?
- Engine có context-aware escaping hay chỉ dùng một HTML encoder chung?
- URL trong attribute có được validate scheme/host riêng không?
- JavaScript/CSS context có bị đưa dữ liệu trực tiếp vào source không?

Ví dụ template HTML:

```html
<p>{{ displayName }}</p>
<a href="{{ profileUrl }}">Hồ sơ</a>
```

Auto-escaping có thể bảo vệ HTML text và attribute syntax, nhưng `profileUrl` vẫn phải được parse và kiểm tra scheme/host. Template engine không thể suy ra một URL có hợp lệ về nghiệp vụ hoặc được phép điều hướng hay không.

Không escape thủ công trước khi truyền dữ liệu vào template đã auto-escape. Giữ giá trị nghiệp vụ ở dạng chưa encode; để đúng một lớp sở hữu HTML output encoding. Với raw HTML, chỉ dùng dữ liệu rich text đã qua sanitizer phù hợp.

## 11. Những sink không được bảo vệ bằng HTML encoding

XSS là trọng tâm của bài, nhưng dữ liệu thường đi tiếp tới các sink khác. Không dùng HTML encoder thay cho cơ chế dành riêng:

| Sink | Biện pháp |
| --- | --- |
| SQL | Prepared statement/parameterized query; allowlist identifier nếu cần |
| Shell/process | Tránh shell; dùng API process truyền executable và argument riêng |
| Log | Structured logging, escape control characters và redact secrets |
| HTTP response header | API đặt header, validate value và từ chối CR/LF không được phép |
| File path | Path API, canonicalize và xác minh nằm trong thư mục gốc cho phép |

Ví dụ một chuỗi đã HTML-escape vẫn không an toàn để nối vào SQL hoặc shell. Output encoding luôn gắn với grammar cụ thể; khi sink thay đổi, phải đánh giá lại cách xử lý.

## 12. CSP và Trusted Types là lớp phòng vệ bổ sung

Content Security Policy (CSP) có thể hạn chế nguồn script được phép chạy. Chính sách chặt với nonce hoặc hash phù hợp giúp giảm tác động của một số lỗi injection. Tuy nhiên CSP không thay thế output encoding: markup độc hại vẫn có thể thay đổi DOM, và policy có thể bị cấu hình rộng hoặc có ngoại lệ.

Trusted Types có thể giúp kiểm soát các DOM injection sink như `innerHTML` bằng cách yêu cầu giá trị được tạo qua policy đã định nghĩa. Đây là lớp kiểm soát hữu ích trong ứng dụng hỗ trợ, nhưng policy tạo TrustedHTML vẫn phải sanitize/validate đúng; không biến mọi string thành trusted một cách tự động.

Áp dụng các lớp này:

- Bật CSP theo kiến trúc ứng dụng; ưu tiên nonce/hash và tránh `unsafe-inline` khi có thể.
- Thu hẹp `script-src`, `object-src`, `base-uri` và các directive liên quan theo nhu cầu thực tế.
- Triển khai Trusted Types ở những browser/framework hỗ trợ; kiểm kê sink trước khi enforce.
- Theo dõi report và sửa vi phạm; không thêm allowlist rộng chỉ để làm biến mất cảnh báo.
- Vẫn giữ output encoding, DOM API an toàn và sanitizer cho rich text.

## 13. Ví dụ luồng dữ liệu end-to-end

Giả sử người dùng cập nhật tên hiển thị và website cần render tên trong HTML, trả về JSON và tạo link tìm kiếm:

```ts
async function updateProfile(request, response) {
  const actor = await requireAuthenticatedPrincipal(request);
  const input = validateProfileInput(request.body);
  const profile = await loadProfile(actor.userId);
  await authorize(actor, "profile:update", profile);

  // Lưu giá trị nghiệp vụ, chưa HTML-escape.
  profile.displayName = input.displayName;
  await saveProfile(profile);

  const searchUrl = new URL("/search", PUBLIC_BASE_URL);
  searchUrl.searchParams.set("q", input.displayName);

  // JSON serializer của framework xử lý response JSON.
  return response.json({
    displayName: profile.displayName,
    searchUrl: searchUrl.toString()
  });
}
```

Ở client:

```js
const result = await response.json();
displayNameNode.textContent = result.displayName;

const link = document.createElement("a");
link.textContent = "Tìm kiếm tên này";
link.setAttribute("href", result.searchUrl);
container.append(link);
```

Trong luồng này, validation và authorization diễn ra ở server; dữ liệu lưu ở dạng nghiệp vụ; URL API encode query value; JSON serializer tạo response; `textContent` render tên; `href` nhận URL đã được kiểm tra theo chính sách. Nếu server render HTML trực tiếp, template engine sẽ chịu trách nhiệm HTML encoding đúng context.

## 14. Kiểm thử output encoding theo context

Test cần xác minh parser cuối cùng diễn giải dữ liệu như mong đợi. Kiểm tra chuỗi output bằng mắt chưa đủ; cần test DOM hoặc browser để xác nhận không có element, event handler hay script ngoài ý muốn.

### 14.1. Bộ dữ liệu kiểm thử

| Input | HTML text | HTML attribute | URL component |
| --- | --- | --- | --- |
| `A&B` | Hiển thị `A&B` như text | Attribute giữ nguyên value sau parse | `&` được encode để không tách parameter |
| `<tag>` | Hiển thị nguyên văn, không tạo element | Không phá attribute | `<` được percent-encode trong component |
| `"quoted"` | Hiển thị dấu nháy | Không thoát khỏi quoted attribute | Được encode theo component rules |
| `</script>` | Hiển thị như text | Không tạo markup | Được encode nếu là parameter value |
| `javascript:...` | Có thể hiển thị như text | Nếu là URL, phải bị policy scheme từ chối | Không được xem percent encoding là validation URL |
| `&lt;` (literal do user nhập) | Hiển thị đúng chuỗi literal | Không tự decode thành `<` | Giữ đúng value qua round-trip |

### 14.2. Kiểm thử theo sink

- HTML text: xác nhận input như `<img ...>` tạo text node, không tạo `img` element.
- HTML attribute: xác nhận dấu nháy không thoát khỏi attribute và tên attribute luôn cố định.
- URL: xác nhận query value round-trip, scheme/host bị kiểm tra và không có double encoding.
- JavaScript: xác nhận input không được nối vào source, inline handler hoặc `eval`.
- CSS: xác nhận input không tạo selector/property tùy ý; class chỉ đến từ allowlist.
- Rich text: xác nhận sanitizer loại bỏ element/attribute/scheme ngoài policy và thư viện đang được cập nhật.
- JSON: xác nhận serializer trả JSON hợp lệ, client parse rồi render bằng API an toàn.
- Template: xác nhận auto-escaping bật và raw/safe escape hatch chỉ dùng theo hợp đồng.

### 14.3. Kiểm thử tích hợp

Test qua toàn bộ luồng từ request tới browser:

1. Gửi dữ liệu kiểm thử qua API hoặc form.
2. Xác nhận parser và validation trả giá trị nghiệp vụ đúng.
3. Xác nhận database không lưu một phiên bản đã HTML-escape nếu field là plain text.
4. Xác nhận response media type và serializer đúng.
5. Mở trang trong browser và kiểm tra DOM tree, text content, attribute value và network navigation.
6. Xác nhận CSP/Trusted Types report nếu được bật, đồng thời kiểm tra encoding vẫn đúng khi policy không can thiệp.

Không dùng payload phá hoại hoặc thực thi lệnh thật để kiểm thử XSS. Chuỗi canary vô hại và browser automation đủ để xác nhận ranh giới context.

## 15. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Dùng một hàm escape cho mọi output | Encoder sai grammar, có thể làm hỏng dữ liệu hoặc bỏ sót XSS. | Chọn encoder/API theo sink. |
| HTML-escape rồi đưa vào JavaScript | HTML encoding không bảo vệ JavaScript string/source. | Không nhúng input vào script; dùng JSON/API. |
| Chỉ encode URL mà không kiểm tra scheme/host | Open redirect hoặc URL nguy hiểm vẫn có thể hợp lệ về encoding. | Parse và allowlist URL độc lập. |
| Ghép input vào `innerHTML` | Trình duyệt parse dữ liệu thành markup. | Dùng `textContent`, DOM API hoặc sanitizer cho rich text. |
| Tin auto-escaping bảo vệ mọi context | Một số context hoặc raw syntax không được bảo vệ đúng. | Xác minh engine/context; tránh JS/CSS source injection. |
| Encode trước khi lưu database | Dữ liệu bị gắn với một sink và có thể double encode ở nơi khác. | Lưu giá trị nghiệp vụ; encode khi xuất. |
| Dùng regex để sanitize HTML | Bỏ sót grammar phức tạp và parser edge cases. | Dùng HTML sanitizer chuyên dụng với allowlist. |
| Cho input quyết định tên attribute hoặc event handler | Có thể tạo event handler hoặc cấu trúc ngoài ý muốn. | Tên attribute cố định, API DOM và allowlist. |
| Dùng CSP thay cho encoding | Policy có thể có ngoại lệ; dữ liệu vẫn có thể phá DOM. | CSP là defense-in-depth, không thay output encoding. |
| Đưa dữ liệu vào SQL/shell sau HTML encoding | Sink khác vẫn diễn giải theo grammar riêng. | Parameterized SQL và API process an toàn. |

## 16. Checklist review

- [ ] Mỗi giá trị output đã xác định rõ sink và parser/context đích.
- [ ] HTML text dùng auto-escaping đúng context hoặc `textContent`/text node API.
- [ ] HTML attribute được quote, tên attribute cố định và value được encode đúng.
- [ ] Không đưa input vào event handler attribute, tên tag hoặc tên attribute động.
- [ ] URL được parse, scheme/host được kiểm tra; query/path component được encode riêng.
- [ ] JavaScript source không được tạo bằng nối input; bootstrap data dùng JSON/API hoặc script-safe serialization.
- [ ] CSS không nhận source/selector/property tùy ý; lựa chọn style đi qua enum/allowlist.
- [ ] SVG/MathML/rich text được xử lý bằng sanitizer phù hợp hoặc không inline nội dung không tin cậy.
- [ ] Template auto-escaping được bật và raw/safe escape hatch được kiểm soát.
- [ ] Dữ liệu nghiệp vụ không bị lưu sẵn HTML-escaped để dùng lại cho nhiều sink.
- [ ] JSON serializer, SQL parameterization, process API và structured logger được dùng đúng mục đích.
- [ ] CSP và Trusted Types được xem là lớp bổ sung, không thay validation/encoding.
- [ ] Có test cho dấu `<`, `>`, `&`, dấu nháy, `</script>`, URL scheme, Unicode và literal entity string.
- [ ] Browser test xác nhận dữ liệu hiển thị như text và không tạo element/event/script ngoài ý muốn.

## Kết luận

Context-sensitive output encoding yêu cầu chọn cách bảo vệ dựa trên vị trí chính xác mà dữ liệu được đưa vào. HTML text, attribute, URL component, JavaScript, CSS và JSON có grammar riêng; encoder của context này không thay thế encoder hoặc API của context khác. Ưu tiên DOM API và template auto-escaping, tránh đưa dữ liệu vào source code, kiểm tra scheme/host của URL và dùng sanitizer chuyên dụng khi cho phép rich text. Kết hợp kiểm tra đầu vào, authorization, CSP/Trusted Types và test trên browser giúp giảm XSS mà vẫn giữ nội dung người dùng hiển thị đúng.
