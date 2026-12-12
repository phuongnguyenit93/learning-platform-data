# Kiểm thử template escape và bypass

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, template engine thường tự động escape dữ liệu khi render HTML. Cơ chế này chỉ hiệu quả khi được bật đúng, template được nhận diện đúng loại nội dung, dữ liệu đi vào đúng context và không bị đánh dấu nhầm là nội dung an toàn. Một nhánh dùng raw syntax, helper trusted, HTML fragment hoặc DOM sink bỏ qua escape có thể tạo XSS dù phần lớn template vẫn dùng auto-escaping.

Kiểm thử cần chứng minh dữ liệu không tin cậy hiển thị đúng như văn bản trong ngữ cảnh dự kiến, đồng thời trình duyệt không diễn giải dữ liệu thành markup, thuộc tính hoặc URL ngoài ý muốn. Cần kiểm tra cấu hình engine, template thực tế, nhánh render và DOM sau khi browser parse. Chỉ kiểm tra output có chứa entity HTML là chưa đủ nếu dữ liệu được đưa vào context khác hoặc bị decode ở tầng tiếp theo.

Bài học phân biệt XSS do dữ liệu được render sai với server-side template injection (SSTI) do người dùng điều khiển template source; xây dựng bộ kiểm thử auto-escaping và tìm các đường bypass; xác định khi nào cần sanitizer; bảo đảm mỗi output sink được bảo vệ theo đúng context.

## 1. Auto-escaping làm gì và không làm gì

Template engine kết hợp template do ứng dụng kiểm soát với dữ liệu runtime để tạo output. Với HTML template, auto-escaping thường encode ký tự đặc biệt để dữ liệu được hiểu là văn bản hoặc giá trị thuộc tính, thay vì markup. Cơ chế cụ thể phụ thuộc engine, cấu hình, template mode và context.

Ví dụ:

```html
<p class="comment">{{ comment }}</p>
```

Nếu engine đang ở HTML mode và biểu thức được escape theo HTML, dữ liệu chứa dấu nhỏ hơn sẽ được phát ra dưới dạng character reference. Khi browser parse output, nội dung trở thành text node.

Auto-escaping thường giúp giảm rủi ro trong HTML text và một số attribute context mà engine hỗ trợ. Nó không tự động giải quyết mọi output context:

- JavaScript source trong script element có quy tắc escaping khác HTML text.
- CSS source và style context cần xử lý riêng.
- URL cần parse và validate scheme/host/đích; HTML escaping không làm URL an toàn.
- HTML fragment được đánh dấu safe/raw có thể bỏ qua escape.
- JSON serialization không đồng nghĩa với JavaScript string encoding.
- Output đã encode ở một context rồi chuyển sang context khác có thể mất bảo vệ hoặc bị double encode.

Vì vậy, test phải xác định template đang render loại tài liệu nào, dữ liệu đi vào vị trí nào và engine áp dụng encoder nào tại vị trí đó.

## 2. Phân biệt XSS và server-side template injection

**XSS qua template** xảy ra khi template source do ứng dụng kiểm soát nhưng dữ liệu không tin cậy được đưa vào output mà không được escape hoặc sanitizer phù hợp. Attacker kiểm soát giá trị, còn template logic là của ứng dụng.

**Server-side template injection (SSTI)** xảy ra khi dữ liệu không tin cậy được dùng như template source hoặc biểu thức template được đánh giá. Input có thể bị engine diễn giải như cú pháp, biểu thức hoặc lời gọi chức năng phía server. Tác động tùy engine và sandbox; có thể nghiêm trọng hơn lỗi hiển thị HTML.

| Tình huống | Dữ liệu không tin cậy điều khiển | Kiểm soát chính |
|---|---|---|
| Template cố định render bình luận | Giá trị comment | Auto-escaping theo context, validation và safe sink |
| Người dùng chọn template | Key chọn template | Allowlist template ID, ánh xạ sang template cố định |
| Người dùng gửi nội dung cho template compiler | Template source | Không compile/execute source không tin cậy; nếu bắt buộc, sandbox và giới hạn nghiêm ngặt |
| Người dùng gửi rich HTML | Markup được phép | HTML sanitizer theo allowlist và sink dành riêng |
| Người dùng gửi biểu thức báo cáo | Template expression | DSL giới hạn, parser riêng, allowlist function và sandbox |

Không nhầm auto-escaping với sandbox. Auto-escaping xử lý dữ liệu trong output; nó không ngăn template source không tin cậy truy cập object, gọi hàm hoặc thực hiện thao tác phía server.

## 3. Context cần có trong test matrix

Một giá trị an toàn ở HTML body text chưa chắc an toàn ở context khác. Bộ test cần bao phủ các vị trí thực tế:

| Context | Ví dụ | Điều cần xác minh |
|---|---|---|
| HTML body text | Biến nằm trong thẻ p | Dữ liệu trở thành text node, không tạo element |
| HTML attribute | Biến nằm trong title có dấu nháy | Không thoát khỏi attribute hoặc thêm attribute khác |
| URL attribute | Biến nằm trong href | URL được parse/allowlist riêng; HTML escaping không thay URL validation |
| JavaScript | Biến trong script element | Không nội suy trực tiếp; dùng JSON serializer/data channel phù hợp |
| CSS | Biến trong declaration | Không đưa chuỗi tùy ý vào CSS; dùng token/typed CSSOM |
| HTML fragment | Biến qua raw/safe filter | Chỉ fragment đã sanitize đúng chính sách mới được render raw |
| JSON response | JSON serializer/filter | Dùng JSON serializer; không dùng HTML escaping thay JSON encoding |
| Email/text template | Template không phải HTML | Không áp dụng HTML entity encoding sai định dạng |

Đối với attribute, ưu tiên đặt giá trị trong dấu nháy và để engine thực hiện attribute escaping. Với URL, parse giá trị thành URL, giới hạn scheme và đích theo nghiệp vụ trước khi render. Không cho URL có scheme không hỗ trợ đi qua chỉ vì dấu nháy đã được escape.

Ghi rõ context trong hợp đồng component/partial để khi chuyển một trường từ text node sang attribute hoặc script, reviewer biết phải thay đổi kiểm soát và test.

## 4. Bộ kiểm thử escape cơ bản

Dùng tập giá trị có thể phát hiện parser diễn giải sai, double encoding và lỗi Unicode. Chỉ sử dụng trong môi trường test:

```text
<probe data-marker="t1">text</probe>
A & B
"quoted" and 'single-quoted'
&lt;probe&gt;
line 1
line 2
Tiếng Việt — café — 😀
```

Khi render trường văn bản trong HTML body text:

- Chuỗi probe phải hiển thị nguyên văn như text.
- DOM không được chứa element probe do dữ liệu tạo ra.
- textContent của node phải bằng dữ liệu đầu vào theo hợp đồng.
- Ampersand và chuỗi entity literal phải hiển thị đúng, không bị decode ngoài ý muốn.
- Dấu nháy, Unicode và newline phải được giữ theo quy tắc hiển thị.
- Không xuất hiện lỗi encoding hoặc ký tự thay thế không dự kiến.

Ví dụ browser-side test:

```javascript
const input = "<probe data-marker=\"t1\">text</probe>";
const host = document.createElement("div");

renderComment(host, input);

assert.equal(host.querySelector("probe"), null);
assert.equal(host.textContent, input);
```

Test xác minh DOM sau parse, không chỉ kiểm tra source string. Nếu engine render server-side, dùng browser integration test hoặc DOM parser trong môi trường test để kiểm tra cấu trúc kết quả.

## 5. Kiểm tra cấu hình auto-escaping

Không giả định engine luôn bật auto-escaping. Kiểm tra cấu hình ở nơi ứng dụng tạo engine/environment và đúng loại template.

- Auto-escaping có được bật cho mọi HTML template không?
- Cấu hình có phụ thuộc phần mở rộng file hoặc template name không?
- Template render từ string có dùng đúng environment không?
- Có đường render riêng cho email, text, XML hoặc JSON không?
- Có template compile trước hoặc cache với cấu hình cũ không?
- Có helper/filter/extension tùy biến trả về kiểu safe markup không?
- Có template inheritance, macro, partial hoặc component tắt escape cục bộ không?
- Khi lỗi cấu hình, engine fail closed hay âm thầm render raw?
- Cấu hình có đồng nhất giữa development, staging và production không?

Một test unit chỉ khởi tạo engine với cấu hình tốt không chứng minh mọi đường render dùng cùng environment. Kiểm tra controller, email renderer, background worker, preview tool và chức năng export nếu chúng dùng template engine.

## 6. Các đường bypass auto-escaping thường gặp

Bypass thường xuất hiện khi code chủ động đánh dấu nội dung là trusted hoặc chuyển sang API raw output.

| Pattern | Ví dụ phổ biến | Rủi ro và cách kiểm tra |
|---|---|---|
| Raw/unescaped syntax | safe filter, triple braces | Bỏ qua auto-escape; xác minh nguồn và sanitizer |
| Trusted markup wrapper | Markup(value), SafeString(value) | Gắn nhãn HTML an toàn mà không chứng minh đã sanitize |
| Raw HTML directive | th:utext, dangerouslySetInnerHTML | Render HTML thay vì text; chỉ nhận fragment đã sanitize |
| Tắt auto-escape | autoescape false, config override | Biến trong phạm vi có thể không còn được escape |
| Helper tùy biến | Filter trả về safe HTML | Có thể ghép input thành markup hoặc bỏ qua encoder |
| Decode sau escape | HTML entity decode | Có thể khôi phục ký tự markup trước khi đưa vào sink |
| DOM raw sink | innerHTML, insertAdjacentHTML | Browser parse chuỗi thành HTML; dùng textContent khi chỉ hiển thị text |
| Template source động | Compile template từ input | Nguy cơ SSTI; auto-escape không sandbox template |
| Reuse output sai context | HTML-escaped string dùng trong JS/CSS/URL | Encoder không khớp sink mới |
| Cache output sai mode | Fragment render trong text mode rồi dùng như HTML | Context và trust label không còn đúng |

Không phải mọi API raw đều luôn sai. Rich text có thể cần render HTML đã sanitize. Tuy nhiên, trạng thái safe phải gắn với quy trình tạo nội dung, sanitizer, policy version và sink được phép. Không đánh dấu toàn bộ chuỗi từ user hoặc database là safe chỉ vì nó đã được lưu hoặc qua một validator khác.

## 7. Kiểm thử bypass theo engine

Mỗi template engine có cú pháp và cơ chế trust riêng. Tên filter/directive có thể thay đổi theo phiên bản và cấu hình, nên cần kiểm tra tài liệu runtime đang dùng.

### Jinja

- Kiểm tra autoescape bật cho HTML template, kể cả template có tên không theo phần mở rộng thông thường.
- Tìm filter safe, đối tượng Markup và block autoescape false.
- Kiểm tra template tạo từ string dùng đúng environment.
- Kiểm tra macro, include và inheritance không làm mất escape.
- Render chuỗi có dấu nhỏ hơn, ampersand, dấu nháy và entity literal; kiểm tra DOM.

### Twig

- Kiểm tra chế độ autoescape và strategy theo template.
- Tìm filter raw và biến/fragment được đánh dấu safe.
- Kiểm tra include, macro và template inheritance.
- Xác minh template HTML dùng HTML strategy; template JS/CSS/URL có cách truyền dữ liệu riêng.
- Kiểm tra helper tùy biến không trả safe markup từ input chưa sanitize.

### Thymeleaf

- Phân biệt th:text (text có escaping) với th:utext (unescaped text/markup).
- Tìm mọi trường hợp dùng th:utext với dữ liệu từ user, database hoặc message.
- Kiểm tra template mode HTML/XML và xử lý attribute.
- Kiểm tra fragment/layout và biểu thức không chuyển dữ liệu thành template source.
- Test DOM xác nhận dữ liệu văn bản không tạo node.

### Handlebars

- Kiểm tra cú pháp hai ngoặc nhọn và ba ngoặc nhọn; triple braces là output không escape.
- Tìm helper dùng SafeString; xác minh mọi thành phần được nối vào safe output đã được xử lý.
- Kiểm tra helper nhận dữ liệu từ nhiều nguồn và có thể trả HTML.
- Không dùng helper escape tổng quát thay sanitizer rich HTML.

### React và JSX

- Text/attribute interpolation trong JSX được React escape theo cơ chế framework.
- Tìm dangerouslySetInnerHTML và mọi wrapper tạo object __html.
- Kiểm tra dữ liệu truyền vào dangerouslySetInnerHTML chỉ là fragment đã sanitize.
- Không nối dữ liệu không tin cậy vào script, CSS hoặc URL rồi giả định JSX bảo vệ mọi context.
- Kiểm tra component wrapper và thư viện render HTML không bỏ qua escaping.

Test suite nên ghi nhận engine, version, autoescape mode và API raw được phép. Không sao chép cú pháp bypass từ engine này sang engine khác rồi giả định chúng có cùng semantics.

## 8. Kiểm tra HTML attribute và URL

Một template có thể escape dấu nháy trong attribute nhưng vẫn chấp nhận URL không an toàn.

```html
<a href="{{ profileUrl }}">Mở hồ sơ</a>
```

Auto-escaping giúp ngăn chuỗi đóng dấu nháy và thêm attribute, nhưng không xác định URL có scheme/host được phép hay không. Trước khi render, parse URL bằng thư viện phù hợp và áp dụng allowlist scheme, host, port và đường dẫn theo chức năng. Với liên kết nội bộ, ánh xạ resource ID sang URL do server tạo.

Kiểm thử gồm URL tương đối hợp lệ, HTTPS tới host được phép, scheme không hỗ trợ, credentials/port bất thường, ký tự điều khiển, whitespace, encoding mơ hồ và redirect tới đích không được phép nếu server fetch. Thử cả giá trị chứa dấu nháy và ký tự HTML.

Đừng chỉ assert output chứa entity cho dấu nháy. Hãy parse DOM, kiểm tra đúng một anchor được tạo và xác nhận giá trị thuộc tính sau parse khớp URL đã validate.

## 9. JavaScript, CSS và JSON trong template

Không nhúng chuỗi người dùng trực tiếp vào JavaScript source chỉ vì template engine đang auto-escape HTML. HTML escaping và JavaScript string encoding là các quy tắc khác nhau.

Tránh mẫu:

```html
<script>
  const displayName = "{{ displayName }}";
</script>
```

Hãy truyền dữ liệu qua kênh có serializer phù hợp, chẳng hạn endpoint JSON hoặc data binding được framework hỗ trợ. Nếu dùng JSON trong HTML, dùng JSON serializer và xử lý cả ranh giới HTML script context theo hướng dẫn framework; JSON hợp lệ không tự động có nghĩa là an toàn khi đặt nguyên xi trong script element.

Đối với CSS, không nội suy dữ liệu vào stylesheet source. Dùng class/token cố định hoặc CSSOM với property/value allowlist. Đối với JSON response, dùng JSON serializer thay vì HTML template engine để tự escape từng trường.

Test nên xác nhận dữ liệu có chuỗi đóng script, dấu nháy, backslash, newline và Unicode không thể kết thúc hoặc làm thay đổi cấu trúc script/template. Ưu tiên tránh đặt dữ liệu không tin cậy trong script source.

## 10. Raw HTML và sanitizer

Một số sản phẩm cần rich text, ví dụ bài viết cho phép in đậm, danh sách hoặc liên kết. Trong trường hợp này, entity-encode toàn bộ chuỗi sẽ khiến markup hợp lệ hiển thị như văn bản. Cần HTML sanitizer hiểu cấu trúc tài liệu và giữ lại đúng tập nội dung được phép.

Chính sách sanitizer nên định nghĩa:

- Tag được phép, ví dụ paragraph, emphasis và list.
- Attribute được phép trên từng tag; loại bỏ event handler.
- URL scheme/host được phép cho link và media.
- Cách xử lý style, SVG, MathML, custom element và namespace.
- Quy tắc xử lý malformed HTML, duplicate attribute và parser repair.
- Phiên bản thư viện và policy; cách re-sanitize dữ liệu đã lưu khi policy thay đổi.

Không dùng regex để xóa tag hoặc từ khóa. HTML parser có thể sửa markup sai cấu trúc và có nhiều context đặc biệt. Sanitizer cần dùng parser phù hợp, được duy trì và cấu hình rõ.

Sau sanitize, chỉ render fragment qua sink HTML dành cho rich text. Không dùng fragment đó trong JavaScript, CSS, URL, HTML attribute hoặc XML. Nếu sanitizer trả object trusted/safe, không chuyển object đó thành string rồi ghép vào context khác.

## 11. Double encoding và decode sau render

Escape quá nhiều lần có thể làm sai nội dung; decode sau escape có thể làm mất bảo vệ.

Ví dụ dữ liệu người dùng nhập literal entity dạng &lt;probe&gt;. Nếu engine escape HTML đúng một lần, ký tự ampersand được encode để trình duyệt hiển thị chính chuỗi entity literal. Nếu ứng dụng decode entity trước khi render, chuỗi có thể trở thành tag rồi được parser hiểu là markup nếu lại đi vào raw sink.

- Lưu dữ liệu theo ngữ nghĩa ban đầu, không HTML-encode ở thời điểm nhập chỉ để render.
- Auto-escape một lần tại output sink phù hợp.
- Không gọi HTML entity decode để sửa double encoding một cách tổng quát.
- Không tái sử dụng chuỗi đã encode cho context khác.
- Nếu dữ liệu legacy đã lưu dưới dạng encoded, migration phải dựa trên nguồn gốc và hợp đồng cũ; không decode đại trà.
- Test cả entity literal, ký tự đặc biệt và dữ liệu được render lặp lại.

## 12. Kiểm tra template source và template selection

Nếu người dùng được chọn một template, hãy nhận ID/key rồi ánh xạ sang template cố định:

```javascript
const templates = {
  receipt: "emails/receipt.html",
  notice: "emails/notice.html"
};

function renderNamedTemplate(templateKey, model) {
  const templatePath = templates[templateKey];
  if (!templatePath) {
    throw new Error("Unsupported template");
  }

  return templateEngine.render(templatePath, model);
}
```

Không ghép tên file, đường dẫn template hoặc nội dung template trực tiếp từ input. Template source nên được quản lý như code, có review, kiểm soát quyền chỉnh sửa và pipeline triển khai riêng. Nếu sản phẩm cho phép tenant tùy biến template, cần giới hạn syntax, sandbox object/function, cấm truy cập filesystem/network/secret, giới hạn thời gian/bộ nhớ và cô lập tenant. Auto-escaping không phải sandbox cho SSTI.

Kiểm thử selection gồm key hợp lệ, key không tồn tại, path-like value, template alias và trường hợp cache. Đảm bảo template ID không thể trỏ tới file tùy ý hoặc template thuộc tenant khác.

## 13. Bộ test tích hợp từ template tới DOM

Unit test encoder hữu ích nhưng chưa đủ. Bộ test tích hợp cần đi qua đúng đường render:

1. Gửi dữ liệu test qua API hoặc application service như người dùng thật.
2. Xác nhận dữ liệu được lưu theo dạng domain dự kiến, không bị encode/decode ngoài hợp đồng.
3. Render trang bằng template engine và cấu hình production-like.
4. Parse output bằng browser hoặc DOM parser trong môi trường test.
5. Kiểm tra textContent, attribute value, element count và các node không được tạo.
6. Kiểm tra URL đã validate, CSS chỉ chứa token/giá trị được phép và script data được serialize đúng.
7. Kiểm tra partial, layout, email, preview và background job dùng cùng chính sách.
8. Kiểm tra response header và CSP theo cấu hình triển khai.

Assertion nên kiểm tra cấu trúc DOM, không chỉ snapshot HTML source. Snapshot hữu ích để phát hiện thay đổi, nhưng không chứng minh browser diễn giải output theo cách an toàn.

## 14. Test regression cho đường bypass

Tạo test riêng cho từng cơ chế có thể bỏ qua auto-escaping:

| Cơ chế | Test cần có |
|---|---|
| Raw filter/syntax | Dữ liệu user không được truyền vào nhánh raw; nếu raw được phép, chỉ nhận sanitized fragment |
| SafeString/Markup | Constructor/helper không đánh dấu input tùy ý là safe |
| Tắt autoescape | Test cấu hình phát hiện template/route render raw ngoài danh sách cho phép |
| Template mode/extension | File HTML không bị render trong text/XML mode ngoài ý muốn |
| Partial/macro/include | Escape vẫn được giữ qua mọi lớp template |
| th:utext/dangerouslySetInnerHTML | Chỉ dùng dữ liệu sanitized; có test DOM |
| Decode sau escape | Không có bước HTML-decode trước raw sink |
| Dynamic template source | Input không thể trở thành template expression/source |
| Cache | Output không bị chia sẻ sai giữa tenant/context hoặc render mode |
| Helper tùy biến | Helper xử lý ký tự đặc biệt và không trả safe output sai cách |

Có thể bổ sung static search trong code review/CI để phát hiện API raw như safe, raw, SafeString, Markup, th:utext, dangerouslySetInnerHTML, innerHTML, autoescape false và hàm decode entity. Static search tạo danh sách điểm cần review; không tự chứng minh mọi trường hợp đều có hoặc không có lỗ hổng.

## 15. Logging, lỗi và vận hành

Khi template render lỗi hoặc sanitizer từ chối nội dung, log nên ghi route/template ID, engine version, correlation ID, context và mã lỗi. Không ghi toàn bộ payload nhạy cảm hoặc token.

- Phân biệt lỗi parse template, lỗi schema/model và lỗi sanitizer.
- Không hiển thị stack trace hoặc template path nội bộ cho client.
- Ghi nhận số lần dùng raw helper và nguồn dữ liệu được đánh dấu trusted.
- Theo dõi thay đổi cấu hình autoescape, template mode và thư viện sanitizer.
- Có quy trình review khi thêm template, macro, helper hoặc raw sink.
- Cập nhật engine/sanitizer và chạy lại regression suite trước khi triển khai.

Nếu template có thể được chỉnh sửa qua giao diện quản trị, kiểm soát quyền sửa template, audit thay đổi và yêu cầu review. Template lưu trong database vẫn là code có thể ảnh hưởng người xem; vị trí lưu không làm nó trở thành dữ liệu an toàn.

## 16. Ví dụ xuyên suốt: trang hồ sơ và bình luận

Giả sử ứng dụng render tên người dùng, URL hồ sơ và bình luận.

**API boundary:** parse request, kiểm tra kiểu và độ dài; xác thực actor và quyền tạo bình luận. Không HTML-encode trước khi lưu.

**Domain/storage:** lưu tên/bình luận như dữ liệu văn bản; URL hồ sơ được parse và kiểm tra theo chính sách. Không gắn nhãn dữ liệu là HTML safe chỉ vì đã qua validation.

**Template:** dùng HTML template có auto-escaping được xác minh. Tên và bình luận đặt trong body text node. URL được validate trước, sau đó render trong href với attribute escaping của engine. Không dùng raw filter.

**Browser:** kiểm tra output bằng DOM test. Tên và bình luận trở thành text; anchor có URL hợp lệ; không có node ngoài dự kiến.

**Rich text:** nếu bình luận hỗ trợ markup, dùng sanitizer riêng và chỉ render fragment đã sanitize ở một component dành cho rich text.

**CSP và giám sát:** triển khai CSP phù hợp, theo dõi violation report và log template ID/correlation ID mà không ghi dữ liệu nhạy cảm.

## 17. Checklist kiểm thử và review

- [ ] Xác định engine, version, template mode và nơi cấu hình auto-escaping.
- [ ] Auto-escaping được bật cho mọi HTML template được phép.
- [ ] Có test riêng cho HTML text, attribute, URL, JavaScript, CSS và JSON sink.
- [ ] Test dùng chuỗi có dấu nhỏ hơn/lớn hơn, ampersand, dấu nháy, entity literal, Unicode và newline.
- [ ] Test parse DOM xác nhận dữ liệu text không tạo element/attribute ngoài ý muốn.
- [ ] Review mọi raw/safe/unescaped syntax, trusted wrapper và helper tùy biến.
- [ ] Review innerHTML, th:utext, dangerouslySetInnerHTML và API raw tương đương.
- [ ] Không có input không tin cậy được dùng làm template source hoặc template path.
- [ ] URL được parse/allowlist riêng; CSS/JavaScript không nhận chuỗi tùy ý từ template.
- [ ] Rich HTML dùng sanitizer parser-based với allowlist và policy version rõ ràng.
- [ ] Không HTML-decode sau escape; không encode trước khi lưu nếu không thuộc hợp đồng.
- [ ] Test qua layout, partial, macro, include, email, preview, worker và cache.
- [ ] Có regression test cho mọi đường bypass đã biết.
- [ ] CSP, log và alert hỗ trợ phát hiện lỗi nhưng không thay output encoding.
- [ ] Thay đổi engine, helper, sanitizer hoặc template config đều kích hoạt kiểm thử lại.

## 18. Nguyên tắc thiết kế cần giữ

Template source phải do ứng dụng kiểm soát; dữ liệu không tin cậy chỉ được truyền vào qua model có kiểu. Auto-escaping cần được bật và kiểm thử ở đúng engine, đúng template mode và đúng context. Raw output chỉ dành cho fragment được sanitizer theo allowlist và chỉ tại sink phù hợp. URL, JavaScript, CSS và JSON cần serializer/validator riêng. Kiểm thử phải đi từ giá trị đầu vào qua template render đến DOM cuối cùng, đồng thời bao phủ các helper và API có thể bypass escaping.

Một test escape tốt chứng minh dữ liệu hiển thị đúng như người dùng nhập và không thể thay đổi cấu trúc tài liệu ngoài ý muốn. Một test bypass tốt chứng minh các đường raw, safe, decode, dynamic template và cache đều bị kiểm soát. Giữ hai nhóm test này trong regression suite để mỗi thay đổi template hoặc cấu hình engine không âm thầm làm suy yếu bảo vệ XSS.
