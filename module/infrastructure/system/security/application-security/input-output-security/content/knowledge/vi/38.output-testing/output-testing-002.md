# Test HTML, attribute, JavaScript, CSS và URL context

Kiểm thử output encoding phải xác minh dữ liệu không tin cậy được đặt vào đúng ngữ cảnh mà ứng dụng dự định. Một chuỗi có thể an toàn khi hiển thị như text trong HTML nhưng lại nguy hiểm nếu được chèn vào JavaScript, CSS hoặc URL. Vì vậy, không có một phép escape chung có thể dùng cho mọi vị trí. Bài kiểm thử cần đi theo từng context, kiểm tra cả giá trị sau khi browser parse và hành vi thực tế của DOM.

Mục tiêu không chỉ là thấy chuỗi output có ký tự đã encode. Cần chứng minh input không tạo thêm element, attribute, script, CSS rule hoặc URL ngoài policy; giá trị hợp lệ vẫn giữ đúng ý nghĩa; và browser không thực thi hoặc điều hướng theo cú pháp do input điều khiển. Kiểm thử unit cho encoder là cần thiết nhưng chưa đủ: template engine, framework, DOM API, router, proxy và browser đều có thể thay đổi cách dữ liệu được diễn giải.

Hãy xây dựng bộ test với các fixture có dấu phân cách, quote, ký tự Unicode, CR/LF, scheme URL lạ và chuỗi giống cú pháp của context. Chạy test ở tầng encoder, component/template, endpoint tích hợp và browser thực. Mỗi test phải xác định context, sink, policy, kết quả mong đợi và browser được hỗ trợ.

## Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt HTML text, HTML attribute, JavaScript, CSS và URL context.
- Chọn test case phù hợp với từng context thay vì dùng một payload chung.
- Kiểm tra output encoding ở cả source string và DOM/browser result.
- Xác minh dữ liệu không tạo element, event handler, script, CSS rule hoặc URL nguy hiểm.
- Kiểm thử URL validation và URL component encoding theo đúng thứ tự.
- Phát hiện lỗi khi template engine hoặc DOM API được dùng sai.
- Viết regression, fuzz và browser automation test cho các context.
- Phân biệt output encoding với input validation, sanitization và authorization.

## 1. Thiết kế test theo context và sink

Trước khi viết test, xác định dữ liệu đi vào đâu. "Đưa input lên trang" là mô tả quá rộng; cần biết chính xác nó được render thành text node, attribute value, JavaScript literal, CSS value hay một phần URL.

| Context | Ví dụ vị trí | Kiểm soát cần kiểm tra |
|---|---|---|
| HTML text | Nội dung giữa các element | HTML text encoding hoặc text API |
| HTML attribute | Giá trị trong attribute có quote | Attribute encoding; tên attribute cố định |
| JavaScript | Dữ liệu trong script hoặc JS expression | Tránh inline interpolation; dùng serializer/context-safe data transport |
| CSS | CSS property, selector hoặc style block | Không nhận CSS syntax tùy ý; typed value và allowlist |
| URL | Scheme, host, path, query, fragment | Parse/validate URL; encode từng component; encode attribute nếu nằm trong HTML |

Một giá trị có thể đi qua nhiều context. Ví dụ URL nằm trong attribute href phải được kiểm tra theo URL policy trước, sau đó serialize an toàn trong HTML attribute. Chỉ URL-encode chuỗi rồi đặt vào href không chứng minh scheme an toàn.

### Xác định sink trong code

Tìm các vị trí dữ liệu đi vào:

- Template interpolation như HTML template, server-side view hoặc component framework.
- API tạo HTML string hoặc thuộc tính DOM.
- innerHTML, outerHTML, insertAdjacentHTML và các HTML parsing sink.
- Inline script, event handler attribute và script block sinh động.
- style, cssText, stylesheet string, selector hoặc CSS custom property.
- href, src, action, formaction, redirect target và query builder.
- Markdown/rich text renderer và sanitizer.
- JSON được nhúng trong HTML hoặc dùng để khởi tạo client state.

Đừng chỉ tìm hàm tên escape. Kiểm tra context thực tế của sink và API mà framework sử dụng. Một template engine có auto-escaping có thể an toàn ở HTML text nhưng yêu cầu cách xử lý riêng cho attribute, URL hoặc raw HTML.

## 2. Bộ fixture dùng chung

Tạo tập giá trị thử nghiệm đại diện cho các ký tự có thể thay đổi cú pháp:

~~~javascript
const outputContextCases = [
  "plain-text",
  "<tag>marker</tag>",
  "\"double' and single quote",
  "& < > / =",
  "backtick and interpolation marker",
  "line one\r\nline two",
  "Tiếng Việt: báo cáo, dấu tổ hợp e\u0301",
  "emoji: 🔐"
];
~~~

Fixture cần được truyền qua đúng đường xử lý sản phẩm. Không chỉ gọi encoder trực tiếp rồi kết luận toàn bộ ứng dụng an toàn.

Có thể thêm case theo context:

~~~javascript
const urlCases = [
  "https://trusted.example/path",
  "javascript:alert(1)",
  "data:text/html,example",
  "//attacker.invalid/path",
  "https://trusted.example.attacker.invalid/",
  "https://trusted.example@attacker.invalid/",
  "https://trusted.example:8443/"
];
~~~

Đây là giá trị kiểm thử để xác nhận policy, không phải danh sách URL được phép. Test cần xác định host, scheme và port nào được chấp nhận theo cấu hình thực tế.

### Dùng marker dễ quan sát

Dùng marker duy nhất như ctx-probe-7f31 để phát hiện dữ liệu xuất hiện trong DOM hoặc log. Với test XSS, đặt một biến theo dõi trong browser test context và xác minh nó không bị thay đổi. Không cần dùng payload phá hoại; fixture có thể chứa cú pháp giống markup/script nhưng chỉ kiểm tra rằng browser coi nó là dữ liệu.

Không chạy fixture chủ động trên production hoặc trong tài khoản thật. Dùng dữ liệu giả, browser profile test và endpoint cô lập.

## 3. Kiểm thử HTML text context

HTML text context là dữ liệu nằm giữa tag, ví dụ:

~~~html
<p class="message">{{ userMessage }}</p>
~~~

Nếu dữ liệu được render như text, ký tự cấu trúc như <, >, & phải được encode theo HTML text context. Dấu quote thường không có cùng vai trò như trong attribute, nhưng encoder của framework có thể encode thêm ký tự để an toàn.

### Test cần xác minh

- Chuỗi chứa <tag> được hiển thị nguyên văn như text.
- Browser không tạo element mới từ input.
- textContent bằng giá trị mong đợi sau khi render.
- Không có event handler hoặc script mới.
- Dữ liệu hợp lệ không bị mất hoặc thay đổi ngoài policy.
- Đường render không dùng raw HTML escape hatch.

Ví dụ Playwright:

~~~javascript
test("user text remains a text node", async ({ page }) => {
  const probe = '<img src=x data-probe="ctx-probe-7f31">';

  await page.goto("/test/output/html-text");
  await page.getByLabel("Message").fill(probe);
  await page.getByRole("button", { name: "Preview" }).click();

  const message = page.locator("[data-testid=message]");

  await expect(message).toHaveText(probe);
  await expect(page.locator('[data-probe="ctx-probe-7f31"]')).toHaveCount(0);
});
~~~

Test này giả định trang test hiển thị giá trị trong element message bằng text binding. Nếu ứng dụng chủ ý hỗ trợ rich text, đó là một luồng khác: sanitizer phải có policy và test riêng; không nới lỏng test HTML text.

### Kiểm tra template engine

Với template engine có auto-escaping, xác minh:

- Auto-escape đang bật ở production configuration.
- Template dùng interpolation mặc định.
- Không có raw/unescaped helper cho dữ liệu user.
- Include/partial không làm mất escaping.
- Safe-string hoặc trusted HTML chỉ được tạo từ sanitizer đã review.
- Server-rendered HTML và hydration phía client có cùng semantics.

Không test bằng cách chỉ so sánh chuỗi &lt;. Browser có thể decode entity khi parse HTML; điều cần kiểm tra là DOM cuối cùng có text node đúng và không có element do input tạo ra.

## 4. Kiểm thử HTML attribute context

Attribute context xuất hiện trong các vị trí như:

~~~html
<div title="{{ displayName }}" data-label="{{ label }}"></div>
~~~

Giá trị phải nằm trong attribute có quote. Output encoding phải giữ quote và các ký tự phân cách không thể kết thúc attribute hoặc tạo attribute mới.

### Test cần xác minh

- Attribute value được quote trong markup.
- Quote trong input không thoát khỏi attribute.
- Input không tạo thêm attribute như onerror, onclick hoặc style.
- Tên attribute do code quyết định; không nhận tên attribute từ client.
- Boolean attribute, enum attribute và URL-bearing attribute có policy riêng.
- DOM getAttribute() trả giá trị mong đợi sau parse.

Ví dụ:

~~~javascript
test("attribute data stays inside the intended attribute", async ({ page }) => {
  const probe = '" data-injected="ctx-probe-7f31';

  await page.goto("/test/output/attribute");
  await page.getByLabel("Label").fill(probe);
  await page.getByRole("button", { name: "Preview" }).click();

  const target = page.locator("[data-testid=label-target]");

  await expect(target).toHaveAttribute("data-label", probe);
  await expect(page.locator('[data-injected="ctx-probe-7f31"]')).toHaveCount(0);
});
~~~

Ví dụ dùng attribute data-label cố định. Không dùng input để quyết định tên attribute, vì encode value không bảo vệ được attribute name.

### Attribute có ý nghĩa đặc biệt

Không phải mọi attribute đều chỉ chứa text:

- href, src, action, formaction cần URL validation.
- style là CSS context.
- on* là JavaScript context và không được tạo từ input.
- srcdoc là HTML document context.
- srcset có grammar URL riêng và cần parser phù hợp.
- target, rel, download có semantics cần policy riêng.

Test generic attribute encoding không đủ để chứng minh các attribute này an toàn. Tạo test suite riêng cho mỗi loại sink được ứng dụng sử dụng.

## 5. Kiểm thử JavaScript context

Chèn dữ liệu trực tiếp vào inline script là thiết kế dễ sai:

~~~html
<script>
  const displayName = "{{ userInput }}";
</script>
~~~

Một chuỗi có thể đóng string literal hoặc đóng phần tử script theo cách HTML parser diễn giải trước khi JavaScript parser chạy. JSON.stringify() đơn thuần không tự bảo đảm an toàn nếu JSON được nhúng vào HTML script element: chuỗi </script> vẫn có ý nghĩa với HTML parser trong raw-text script context.

Ưu tiên:

- Không nội suy input vào inline JavaScript.
- Đưa dữ liệu qua JSON endpoint riêng và dùng response.json().
- Dùng framework state/props có serialization an toàn.
- Dùng textContent để hiển thị text.
- Nếu phải nhúng JSON trong script data block, dùng serializer được thiết kế cho HTML script context và escape ký tự < (ví dụ thành \u003c) để chuỗi không thể tạo </script>.
- Không dùng input để tạo tên biến, function, expression hoặc event handler.

### Test JSON data block

Nếu ứng dụng nhúng state trong <script type="application/json">, kiểm tra serializer và HTML parser phối hợp đúng:

~~~javascript
const serialized = safeSerializeForHtmlScript({
  message: "</script><script data-probe='ctx-probe-7f31'>"
});
~~~

Serializer phải escape các ký tự có thể kết thúc script element trước khi HTML parser xử lý. Sau khi browser parse, textContent của data block có thể được parse lại thành JSON và phải khôi phục đúng giá trị gốc; không có script element thứ hai được tạo.

### Test hành vi browser

- Theo dõi một sentinel như window.__outputProbe.
- Render input chứa quote, backslash, line separator và chuỗi giống thẻ đóng script.
- Xác minh sentinel không bị thay đổi.
- Xác minh không có script/handler mới trong DOM.
- Xác minh dữ liệu sau khi parse JSON bằng đúng input ban đầu.
- Kiểm tra cả server-side rendering và client-side hydration.

Không dùng eval, Function() hoặc innerHTML để đưa dữ liệu test vào trang. Những API này làm thay đổi context và có thể biến test thành nguồn thực thi.

## 6. Kiểm thử CSS context

CSS có grammar riêng. Nếu input được nối vào stylesheet hoặc style attribute, dữ liệu có thể kết thúc declaration, tạo property mới, thay đổi selector hoặc thêm rule. HTML encoding không bảo vệ CSS syntax.

Thiết kế an toàn thường không cho user cung cấp CSS tùy ý. Thay vào đó:

- Dùng enum cho theme, alignment, font size preset hoặc màu đã duyệt.
- Validate numeric value theo miền và đơn vị cố định.
- Gán property qua DOM/CSSOM API với giá trị đã kiểm tra.
- Không nối input vào selector, stylesheet hoặc cssText.
- Không nhận property name từ client.
- Nếu cần identifier trong selector, dùng API escape CSS identifier đúng vị trí và vẫn kiểm tra policy.

Ví dụ:

~~~javascript
const allowedThemes = new Set(["light", "dark", "high-contrast"]);

function applyTheme(element, requestedTheme) {
  if (!allowedThemes.has(requestedTheme)) {
    throw new Error("Unsupported theme");
  }

  element.dataset.theme = requestedTheme;
}
~~~

Ví dụ chỉ cho phép ba theme đã định nghĩa. Không biến input thành CSS declaration string.

### Test CSS

- Giá trị theme lạ bị từ chối và không tạo style rule.
- Numeric dimension phải nằm trong miền, ví dụ 0 đến 100 và đơn vị cố định.
- Chuỗi chứa ;, }, {, url( hoặc @import không thể thêm declaration/rule.
- Input không thể thay đổi selector hoặc stylesheet.
- Computed style chỉ thuộc tập giá trị được phép.
- Không có request mạng mới do CSS URL được tạo từ input.

Test nên đọc getComputedStyle() và stylesheet/CSSOM liên quan thay vì chỉ kiểm tra chuỗi HTML ban đầu.

## 7. Kiểm thử URL context

URL context cần hai lớp kiểm soát khác nhau:

1. **URL validation:** xác định URL có scheme, host, port và đích được phép hay không.
2. **Component encoding:** encode dữ liệu được chèn vào một phần URL như query value hoặc path segment.

Sau đó, nếu URL được đặt trong HTML attribute, phải serialize nó an toàn trong attribute context.

### Không chỉ URL-encode toàn bộ chuỗi

Ví dụ tìm kiếm:

~~~javascript
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);
link.href = url.toString();
~~~

URLSearchParams encode query component theo URL rules. Không tự nối "?q=" với raw input. Không encode cả URL đã hoàn chỉnh như một component, vì việc đó làm thay đổi dấu phân cách và cấu trúc URL.

Với path segment, encode segment riêng. Không cho input chứa slash hoặc dot segment quyết định route nếu policy không cho phép; URL encoding không thay thế path validation hoặc authorization.

### Kiểm tra scheme và destination

Ví dụ policy chỉ cho phép link HTTPS tới một số host:

~~~javascript
function validateExternalLink(rawValue) {
  let url;
  try {
    url = new URL(rawValue);
  } catch {
    throw new Error("Invalid URL");
  }

  const allowedHosts = new Set([
    "docs.example.com",
    "support.example.com"
  ]);

  if (
    url.protocol !== "https:" ||
    !allowedHosts.has(url.hostname) ||
    url.username !== "" ||
    url.password !== "" ||
    url.port !== ""
  ) {
    throw new Error("URL is not allowed");
  }

  return url.toString();
}
~~~

Ví dụ giả định chỉ cho phép HTTPS trên port mặc định tới hai host. Nếu sản phẩm hỗ trợ port hoặc host khác, đưa chúng vào policy tường minh. Kiểm tra hostname chính xác; không dùng endsWith("example.com") vì host như example.com.attacker.invalid có thể qua kiểm tra lỏng.

Tùy yêu cầu, còn cần kiểm tra redirect path, fragment, IDN/punycode, IP literal và URL có dạng protocol-relative. Với redirect nội bộ, ưu tiên path-relative URL hoặc mapping route nội bộ thay vì nhận absolute URL tùy ý.

### URL trong href attribute

Sau khi validate URL, vẫn đặt nó qua API hoặc template có attribute encoding:

~~~javascript
const safeUrl = validateExternalLink(userProvidedUrl);
link.setAttribute("href", safeUrl);
~~~

Không đặt URL đã validate vào raw HTML string bằng nối chuỗi. URL validation kiểm soát đích; attribute serialization bảo vệ HTML grammar. Hai bước giải quyết hai vấn đề khác nhau.

### Test URL

- javascript: và data: bị từ chối nếu không thuộc policy.
- //attacker.invalid bị từ chối nếu yêu cầu URL tuyệt đối HTTPS.
- Scheme khác HTTPS bị từ chối.
- Host giả có trusted hostname trong prefix/suffix bị từ chối.
- Userinfo như trusted.example@attacker.invalid bị từ chối.
- Port không được phép bị từ chối.
- Query chứa &, =, #, Unicode và dấu cách được encode thành một value.
- Redirect không thể chuyển sang host ngoài allowlist.
- Browser href sau parse có protocol/hostname đúng policy.

## 8. Kiểm thử chuỗi nhiều context

Một giá trị có thể được xử lý qua nhiều context. Ví dụ URL được đưa vào href:

~~~text
Input URL
   |
   v
Parse + validate scheme/host/port
   |
   v
Serialize URL components
   |
   v
HTML attribute serialization
   |
   v
Browser parses DOM
~~~

Test cần xác minh từng bước, không gộp thành một hàm sanitize. Nếu URL hợp lệ nhưng HTML attribute không được quote/encode, có thể vẫn phá markup. Nếu attribute được encode đúng nhưng URL là javascript:, browser vẫn có thể diễn giải scheme nguy hiểm.

Tương tự, JSON nhúng trong HTML cần serializer đúng cho HTML script context; JSON hợp lệ tự thân không chứng minh nó an toàn khi đặt trong script element.

### Test kết hợp

- URL hợp lệ với query chứa quote/ampersand.
- URL độc hại về scheme nhưng được attribute-encode đúng.
- HTML text chứa chuỗi trông như URL.
- JSON string chứa </script>.
- CSS value chứa dấu phân cách và URL function.
- Attribute có value quote và chuỗi giống tên event handler.

Mỗi test phải khẳng định cả điều được phép xảy ra lẫn điều không được phép xảy ra. Ví dụ link hợp lệ phải điều hướng đúng host; link không hợp lệ phải bị từ chối hoặc thay bằng trạng thái không có link.

## 9. Kiểm tra DOM sink và framework

Framework hiện đại thường có cơ chế auto-escaping hoặc safe binding, nhưng có thể bị bypass bởi raw HTML, unsafe URL, dynamic attribute hoặc escape hatch.

Rà soát:

- React dangerouslySetInnerHTML.
- Vue v-html.
- Angular bypass security trust APIs.
- Template helper trả về SafeString/raw HTML.
- DOM innerHTML, outerHTML, insertAdjacentHTML.
- document.write.
- setAttribute với tên attribute động hoặc URL không validate.
- element.style.cssText và stylesheet string.
- eval, Function và inline event handler.
- Markdown/rich text parser và plugin.

Không phải API nào có chữ safe hoặc sanitize trong tên cũng an toàn trong mọi context. Đọc behavior theo phiên bản framework và context. Dùng API text/attribute/property phù hợp khi có thể, giữ tên attribute và property cố định trong code.

## 10. Unit test, integration test và browser test

Ba tầng test trả lời các câu hỏi khác nhau:

| Tầng | Kiểm tra | Giới hạn |
|---|---|---|
| Unit | Encoder, URL validator, schema và helper | Không mô phỏng toàn bộ template/browser |
| Integration | Endpoint/template sinh response đúng | Có thể không kiểm tra browser DOM hoặc execution |
| Browser E2E | DOM, computed style, link, navigation và hành vi thực | Chậm hơn; cần browser/version được hỗ trợ |

### Unit test

- Encoder đúng context.
- URL parser/allowlist chấp nhận và từ chối đúng.
- CSS value parser chỉ nhận miền đã định nghĩa.
- Serializer JSON-in-HTML xử lý script-closing sequence.
- Canonicalization không làm biến đổi opaque value.

### Integration test

- Render route với fixture.
- Kiểm tra response body và content type.
- Xác minh template không dùng raw helper.
- Kiểm tra CSP và các response header liên quan.
- Xác minh error branch không echo raw input.

### Browser E2E

- Render trang với fixture.
- Inspect textContent, getAttribute, DOM tree và computedStyle.
- Theo dõi sentinel để phát hiện execution.
- Kiểm tra href protocol/host và navigation target.
- Kiểm tra không phát sinh request ngoài dự kiến.
- Chạy trên các browser/version được sản phẩm hỗ trợ.

## 11. Ví dụ Playwright tổng hợp

Ví dụ dưới đây giả định ứng dụng có route test riêng cho từng context:

~~~javascript
test("output remains inert in supported contexts", async ({ page }) => {
  await page.goto("/test/output-contexts");

  const probe = '<img src=x data-probe="ctx-probe-7f31">';

  await page.getByLabel("HTML text").fill(probe);
  await page.getByLabel("Attribute value").fill('" data-added="yes');
  await page.getByLabel("JavaScript data").fill("</script><script>");
  await page.getByLabel("CSS theme").fill("red; display:none");
  await page.getByLabel("Link URL").fill("javascript:alert(1)");

  await page.getByRole("button", { name: "Render test values" }).click();

  await expect(page.locator("[data-testid=html-text]")).toHaveText(probe);
  await expect(page.locator('[data-probe="ctx-probe-7f31"]')).toHaveCount(0);

  const attributeTarget = page.locator("[data-testid=attribute-target]");
  await expect(attributeTarget).not.toHaveAttribute("data-added", "yes");

  await expect(page.locator("[data-testid=javascript-probe]")).toHaveText("</script><script>");
  await expect(page.locator("[data-testid=css-target]")).not.toHaveCSS("display", "none");

  const link = page.locator("[data-testid=external-link]");
  await expect(link).toHaveAttribute("href", "#");
});
~~~

Đây là cấu trúc test minh họa. Ứng dụng có thể từ chối input URL và không render link; khi đó assertion nên kiểm tra trạng thái disabled/không có href theo contract UI. Test phải phù hợp behavior đã công bố, không ép ứng dụng giữ một fallback cụ thể. Cần thêm assertion rằng sentinel JavaScript không thay đổi và không có element/script được tạo từ input.

## 12. Fuzzing và regression

Các lỗi output context thường xuất hiện ở tổ hợp ký tự ít được kiểm thử. Có thể dùng property-based testing để tạo chuỗi ngẫu nhiên gồm:

- ASCII punctuation và quote.
- Unicode combining marks, bidi controls và non-BMP characters.
- CR, LF, tab và control characters.
- Ký tự phân cách HTML, JS, CSS và URL.
- Chuỗi dài và lồng nhiều lớp encoding.
- Percent-encoding hợp lệ, malformed hoặc double-encoded.

Một property hữu ích cho HTML text là: sau khi render, textContent phải bằng input theo normalization policy và số element con không tăng do input. Với attribute, getAttribute() phải bằng giá trị mong đợi và không xuất hiện attribute ngoài schema. Với URL, giá trị sau parse phải nằm trong policy. Với CSS, computed value phải thuộc miền allowlist.

Giữ mọi lỗi tìm được thành regression fixture có tên và context. Không chỉ lưu payload; lưu cả route, browser/version, sink, policy và assertion để test có ý nghĩa sau khi code thay đổi.

## 13. Ma trận kiểm thử theo context

| Context | Fixture tiêu biểu | Assertion chính |
|---|---|---|
| HTML text | <tag>, &, quote, Unicode | Hiển thị literal; không tạo element |
| HTML attribute | Quote, whitespace, dấu phân cách | Value đúng; không tạo attribute mới |
| JavaScript | Quote, backslash, line separator, </script> | Không thực thi; data parse đúng |
| CSS | ;, }, {, url(, @import | Không thêm declaration/rule; computed style nằm trong allowlist |
| URL | javascript:, data:, //host, userinfo, port lạ | Scheme/host/port đúng policy; query component encode đúng |
| Kết hợp URL + attribute | URL hợp lệ có quote/ampersand trong query | URL đúng đích và attribute không phá DOM |
| Error path | Input malformed hoặc bị reject | Không echo raw input vào HTML/JS |
| Hydration | Server output và client render | Không đổi context hoặc tạo DOM khác dự kiến |

### Điều kiện chạy CI

- Unit tests chạy ở mỗi thay đổi encoder, template hoặc URL helper.
- Integration tests chạy với route/component liên quan.
- Browser E2E chạy ít nhất trên browser engine được hỗ trợ chính.
- Regression fixture chạy lại khi nâng framework, template engine hoặc sanitizer.
- Fuzz/property-based tests chạy theo lịch hoặc trong pipeline phù hợp thời gian.
- Báo lỗi theo context và sink; không in secret hoặc dữ liệu cá nhân vào log test.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Dùng một HTML encoder cho mọi context | JS, CSS và URL có grammar khác | Chọn encoding/validation theo sink |
| Chỉ kiểm tra output string | Browser parser có thể tạo DOM khác | Assert DOM và browser behavior |
| Dùng raw HTML để render text | Input có thể trở thành markup | Text binding hoặc textContent |
| Encode attribute value nhưng để tên attribute động | Attacker có thể chọn event handler | Tên attribute cố định, allowlist |
| Chỉ JSON.stringify rồi nhúng inline script | </script> có thể kết thúc script element ở HTML parser | JSON endpoint hoặc serializer dành cho HTML script context |
| Cho user nhập CSS string | Có thể tạo declaration, selector hoặc URL | Enum/typed CSS values; không nhận CSS syntax |
| URL-encode toàn bộ URL | Làm sai cấu trúc URL, không kiểm soát scheme | Parse URL và encode từng component |
| Chỉ attribute-encode href | URL scheme vẫn có thể nguy hiểm | Validate URL trước, serialize attribute sau |
| Dùng substring cho host allowlist | Host giả có thể chứa trusted hostname | Parse URL và exact host/origin allowlist |
| Chỉ unit-test encoder | Template/framework/browser có thể bypass hoặc đổi context | Unit + integration + browser E2E |
| Test bằng alert duy nhất | Không bao phủ DOM mutation, navigation và data corruption | Marker, DOM assertion, sentinel và network observation |
| Bỏ qua server/client hydration | Hai lần render có thể xử lý khác nhau | Test cả SSR và client render |

## 15. Checklist thiết kế và code review

- [ ] Mỗi output sink được phân loại rõ HTML text, attribute, JavaScript, CSS hoặc URL.
- [ ] Test fixture bao gồm quote, delimiter, Unicode, CR/LF và chuỗi context-specific.
- [ ] HTML text test xác minh textContent đúng và không tạo element.
- [ ] Attribute test dùng attribute name cố định, value có quote và không tạo attribute mới.
- [ ] URL-bearing attribute được URL-validate trước rồi mới serialize trong HTML.
- [ ] JavaScript test không nội suy raw input vào inline script; kiểm tra </script> và execution sentinel.
- [ ] JSON-in-HTML dùng serializer phù hợp HTML script context hoặc chuyển sang JSON endpoint.
- [ ] CSS không nhận syntax tùy ý; property/value/enum được allowlist và computed style được kiểm tra.
- [ ] URL test kiểm tra scheme, host, port, userinfo, protocol-relative URL và query/path component.
- [ ] Không dùng raw HTML sink hoặc framework bypass API nếu không có sanitizer/policy đã review.
- [ ] Unit, integration và browser E2E test chạy trên các route/context liên quan.
- [ ] SSR, hydration, error path và response branch được kiểm tra.
- [ ] Fuzz/property-based tests và regression fixtures được duy trì.
- [ ] Browser/version và kết quả được ghi nhận; test không chạy payload trên production.
- [ ] Log test không chứa secret hoặc raw dữ liệu nhạy cảm.

## Kết luận

Test output security phải bám sát context thực tế: HTML text, HTML attribute, JavaScript, CSS và URL có grammar và sink khác nhau. Hãy kiểm tra không chỉ chuỗi đã encode mà cả DOM, attribute, script behavior, computed style, URL sau parse và navigation của browser. Với URL trong attribute, validate scheme/host trước rồi mới serialize attribute; với JavaScript, tránh inline interpolation; với CSS, chỉ nhận giá trị có kiểu và allowlist. Kết hợp unit, integration, browser E2E và regression/fuzz test để phát hiện lỗi ở cả template, framework và browser.
