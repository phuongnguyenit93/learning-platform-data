# Trusted Types cho DOM sink khi khả dụng

DOM-based XSS thường xảy ra khi dữ liệu không tin cậy đi vào một API khiến trình duyệt diễn giải chuỗi thành HTML hoặc mã. Các sink như innerHTML, outerHTML, insertAdjacentHTML, document.write, eval và một số API tải script có thể biến dữ liệu thành cấu trúc hoặc hành vi thực thi. Output encoding và sanitizer vẫn là các kiểm soát quan trọng, nhưng một ứng dụng lớn có thể có nhiều sink nằm rải rác trong component, thư viện và code cũ.

Trusted Types là một cơ chế của trình duyệt giúp ràng buộc kiểu dữ liệu được đưa vào một số DOM XSS sink. Khi CSP bật require-trusted-types-for 'script', các sink được hỗ trợ sẽ yêu cầu giá trị thuộc Trusted Type phù hợp thay vì chấp nhận chuỗi thông thường. Ứng dụng phải tạo trusted value thông qua policy được định nghĩa trong code đáng tin cậy. Policy có thể gọi sanitizer đã được duy trì, kiểm tra nguồn URL hoặc từ chối dữ liệu không hợp lệ.

Trusted Types không tự sanitize chuỗi và không tự biến mọi dữ liệu thành an toàn. Nếu policy trả nguyên input không tin cậy, cơ chế này chỉ chuyển điểm nguy hiểm vào policy. Bài học tập trung vào cách dùng Trusted Types khi trình duyệt hỗ trợ, tạo policy hẹp và có trách nhiệm, triển khai CSP theo giai đoạn, và duy trì fallback an toàn ở môi trường chưa hỗ trợ.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích Trusted Types và vai trò của nó trong phòng chống DOM-based XSS.
- Phân biệt TrustedHTML, TrustedScript và TrustedScriptURL.
- Nhận diện các DOM sink được Trusted Types bảo vệ.
- Bật require-trusted-types-for 'script' qua Content Security Policy.
- Tạo policy chỉ trong code đáng tin cậy và giới hạn mục đích.
- Tích hợp policy với HTML sanitizer được duy trì.
- Tránh identity policy và default policy quá rộng.
- Kiểm tra URL script và nguồn tài nguyên theo allowlist.
- Rollout enforcement theo giai đoạn, xử lý tương thích trình duyệt.
- Kiểm thử sink, policy, CSP report và fallback trong production-like environment.

## 1. Trusted Types giải quyết vấn đề gì?

Một ứng dụng có thể có hàng trăm nơi đưa dữ liệu vào DOM. Một số nơi dùng API an toàn như textContent; một số nơi cần HTML có định dạng; một số nơi tải script động. Nếu mỗi developer tự nhớ cách xử lý từng sink, rất dễ có một đường code bỏ sót sanitizer hoặc dùng nhầm encoder.

Trusted Types bổ sung một ranh giới kiểu dữ liệu ở các sink được hỗ trợ. Thay vì nhận bất kỳ string nào, sink yêu cầu một loại giá trị tin cậy được tạo thông qua policy.

Ví dụ về sink HTML:

~~~js
const target = document.querySelector("#content");
target.innerHTML = untrustedHtml;
~~~

Khi enforcement được bật trong browser hỗ trợ, việc gán string thường vào sink được bảo vệ sẽ bị từ chối nếu không có policy/default policy phù hợp. Ứng dụng phải chuyển dữ liệu qua policy tạo TrustedHTML.

### 1.1 Trusted Types không thay thế cách viết DOM an toàn

Nếu mục tiêu là hiển thị văn bản, dùng textContent:

~~~js
target.textContent = untrustedText;
~~~

Không cần tạo TrustedHTML cho văn bản thông thường. Việc đưa chuỗi qua Trusted Types policy chỉ nên xảy ra khi use case thật sự cần sink có khả năng parse HTML hoặc thực thi nội dung.

Ưu tiên:

- textContent và text node cho văn bản.
- createElement và DOM API có cấu trúc để tạo giao diện.
- URL parser và allowlist cho liên kết/tài nguyên.
- HTML sanitizer cho rich text được cho phép.
- Trusted Types để cưỡng chế ranh giới ở sink có hỗ trợ.

### 1.2 Những gì Trusted Types không làm

Trusted Types không:

- Tự động sanitize HTML.
- Xác nhận quyền truy cập hoặc quyền nghiệp vụ.
- Thay thế validation dữ liệu đầu vào.
- Bảo vệ mọi URL, CSS property hoặc mọi API của trình duyệt.
- Thay thế Content Security Policy.
- Bảo vệ browser không hỗ trợ cơ chế này.
- Làm an toàn một policy trả nguyên input.
- Thay thế kiểm thử source-to-sink và review code.

Trusted Types là lớp phòng thủ bổ sung ở phía trình duyệt. Sink an toàn, sanitizer phù hợp và authorization vẫn là trách nhiệm của ứng dụng.

## 2. Ba loại Trusted Type chính

Trusted Types API định nghĩa các loại giá trị cho một số nhóm sink:

| Type | Mục đích | Ví dụ use case |
|---|---|---|
| TrustedHTML | HTML đã qua policy | Nội dung rich text đưa vào innerHTML |
| TrustedScript | Script đã qua policy | Một số sink thực thi script dạng chuỗi |
| TrustedScriptURL | URL được phép dùng làm nguồn script | Nạp script từ nguồn/manifest được kiểm soát |

Tên type thể hiện loại ngữ cảnh mà giá trị được tạo cho. Không dùng TrustedHTML cho URL script hoặc TrustedScriptURL cho HTML.

### 2.1 TrustedHTML

TrustedHTML được dùng cho các sink HTML được Trusted Types bảo vệ, ví dụ innerHTML và một số API parse/chèn markup. Policy tạo TrustedHTML phải bảo đảm nội dung đáp ứng HTML allowlist và không có cấu trúc thực thi ngoài ý muốn.

Nếu chỉ hiển thị text, không tạo TrustedHTML. Nếu cần rich text, dùng sanitizer HTML chuyên dụng rồi mới tạo TrustedHTML.

### 2.2 TrustedScript

TrustedScript dành cho một số sink nhận source code JavaScript. Trong ứng dụng thông thường, không nên có nhu cầu tạo script động từ dữ liệu. Hãy loại bỏ eval, Function constructor và string-based timer.

Nếu hệ thống cũ có một use case thực sự cần TrustedScript, phải có threat model và policy rất hẹp. Không tạo TrustedScript bằng cách kiểm tra vài từ khóa hoặc xóa ký tự nguy hiểm.

### 2.3 TrustedScriptURL

TrustedScriptURL dùng cho một số sink nhận URL script, chẳng hạn script source. URL phải đến từ manifest hoặc allowlist được ứng dụng kiểm soát. Không cho người dùng gửi URL tùy ý rồi bọc nó thành TrustedScriptURL.

Ví dụ nguyên tắc:

- Chỉ tải script từ nguồn đã duyệt.
- Dùng asset manifest/build manifest do pipeline phát hành tạo.
- Kiểm tra origin, path và version theo policy.
- Dùng integrity metadata khi phù hợp.
- Không tạo script URL từ query string hoặc dữ liệu profile.
- Không coi việc tạo TrustedScriptURL là xác minh nội dung script.

## 3. Bật enforcement bằng Content Security Policy

CSP directive require-trusted-types-for 'script' yêu cầu Trusted Types đối với các sink được hỗ trợ trong nhóm script-related DOM XSS sink.

Ví dụ response header:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html dompurify;
~~~

Trong ví dụ, require-trusted-types-for 'script' bật enforcement. trusted-types giới hạn tên policy được phép tạo. Danh sách policy phải khớp với policy của ứng dụng và thư viện sanitizer đang dùng.

CSP thực tế cần được kết hợp với các directive khác như default-src, script-src, object-src, base-uri và frame-ancestors theo kiến trúc ứng dụng. Ví dụ trên chỉ tập trung vào Trusted Types, không phải CSP hoàn chỉnh.

### 3.1 trusted-types directive

Directive trusted-types giới hạn tên policy có thể được tạo qua trustedTypes.createPolicy. Ví dụ:

~~~http
Content-Security-Policy: trusted-types app-html dompurify;
~~~

Nếu ứng dụng tạo policy tên app-html nhưng CSP không cho phép tên đó, việc tạo policy sẽ bị chặn. Nếu sanitizer dùng một policy nội bộ riêng, cần xem tài liệu của đúng phiên bản thư viện và cho phép tên policy cần thiết một cách có chủ đích.

Không thêm wildcard hoặc cho phép mọi policy name chỉ để làm lỗi biến mất. Mỗi policy được cho phép là một điểm tạo trusted value cần được review.

### 3.2 Không bật enforcement mà chưa kiểm tra policy

Nếu bật enforcement trước khi các sink cũ được xử lý, chức năng có thể bị lỗi. Cần inventory sink, tạo policy đúng use case, chạy báo cáo và kiểm thử trên bản build gần production.

Có thể triển khai CSP report-only trước để quan sát vi phạm, sau đó sửa code và bật enforcement. Report-only giúp tìm sink đang nhận string, nhưng không tự chặn hành vi.

## 4. Tạo policy có trách nhiệm

Policy là nơi ứng dụng quyết định cách chuyển input thành Trusted Type. Chỉ code đáng tin cậy được phép tạo policy. Không để plugin, nội dung người dùng hoặc module không kiểm soát tự đăng ký policy.

Một policy nên:

- Có tên cụ thể theo mục đích.
- Có đầu vào và đầu ra rõ ràng.
- Dùng sanitizer/parser được duy trì khi xử lý HTML.
- Dùng allowlist khi xử lý script URL.
- Từ chối input không hợp lệ.
- Không trả nguyên input không tin cậy.
- Không cung cấp quyền rộng cho mọi sink.
- Có unit/integration test.
- Được kiểm soát thay đổi và review bảo mật.

### 4.1 Tránh identity policy

Identity policy trả nguyên chuỗi đầu vào:

~~~js
const unsafePolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return input;
  }
});
~~~

Đây là cách dùng sai. Policy biến string không tin cậy thành TrustedHTML mà không xử lý nội dung. Sink sẽ chấp nhận dữ liệu nguy hiểm chỉ vì nó đã được gắn nhãn trusted.

Không tạo policy kiểu identity để vượt qua lỗi enforcement. Nếu dữ liệu chỉ là text, dùng textContent. Nếu cần HTML, dùng sanitizer theo allowlist.

### 4.2 Không tạo policy tổng quát cho mọi context

Không tạo một helper như trust(value) trả TrustedHTML, TrustedScript hoặc TrustedScriptURL tùy theo tham số người dùng. Một policy tổng quát khó review và dễ bị dùng sai context.

Tách policy theo mục đích:

- Policy rich text tạo TrustedHTML từ sanitizer.
- Policy script URL chỉ chấp nhận URL có trong manifest.
- Không có policy TrustedScript nếu ứng dụng không có nhu cầu được chứng minh.
- Không export policy object rộng cho code không cần dùng.

Tên policy không phải quyền hạn. Điều quan trọng là callback của policy và nơi giá trị được sử dụng.

## 5. Tích hợp HTML sanitizer được duy trì

Nếu sản phẩm cần hiển thị rich text, dùng HTML sanitizer chuyên dụng có allowlist. Trusted Types giúp bảo đảm sink nhận kết quả đã đi qua policy; sanitizer quyết định markup nào được phép.

Ví dụ minh họa với DOMPurify:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
      ALLOWED_ATTR: ["href", "title"],
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const trustedMarkup = htmlPolicy.createHTML(untrustedHtml);
document.querySelector("#article").innerHTML = trustedMarkup;
~~~

Trong callback createHTML, DOMPurify trả string đã sanitize vì RETURN_TRUSTED_TYPE được đặt false; Trusted Types policy tạo TrustedHTML từ kết quả đó. Cấu hình thực tế cần theo tài liệu của phiên bản DOMPurify đang dùng, đặc biệt tên policy nội bộ, URL policy và cách tích hợp Trusted Types.

### 5.1 Allowlist phải phù hợp use case

Không cho phép toàn bộ HTML nếu chỉ cần đoạn văn và liên kết. Xác định:

- Thẻ được phép.
- Attribute được phép trên từng thẻ.
- URL scheme được phép trong href.
- Có cho phép target hay không.
- Có cho phép style hay không.
- Có cho phép id/name hay không.
- Cách xử lý SVG, MathML và namespace.
- Cách xử lý malformed markup.

DOMPurify có các kiểm soát URL mặc định, nhưng cấu hình phải được xem xét và kiểm thử. Không dùng regex để thay sanitizer.

### 5.2 Không sửa nội dung sau sanitize

Nếu ứng dụng sanitize HTML rồi nối thêm chuỗi không tin cậy, sửa attribute hoặc chuyển kết quả sang context khác, bảo đảm của sanitizer có thể mất.

Quy tắc:

- Sanitize gần sink sử dụng.
- Không nối thêm input sau sanitizer.
- Không dùng TrustedHTML làm JavaScript, CSS hoặc URL script.
- Không chuyển nội dung đã sanitize sang một sink khác mà không đánh giá context.
- Khi policy thay đổi, đánh giá nội dung đã lưu và sanitize lại nếu cần.
- Giữ raw content như dữ liệu không tin cậy.

### 5.3 Sanitizer không thay thế validation

Sanitizer quyết định markup nào được phép. Validation kiểm tra nội dung có đáp ứng hợp đồng và giới hạn hay không. Một rich text payload vẫn cần giới hạn byte, số node, độ sâu, độ dài URL và tần suất xử lý.

Không dùng sanitizer để xác minh quyền, chủ sở hữu hoặc tính hợp lệ nghiệp vụ của nội dung.

## 6. Policy cho script URL

Một số ứng dụng tải module hoặc script theo tên tính năng. Không lấy URL từ input rồi tạo TrustedScriptURL trực tiếp.

Ví dụ policy dựa trên manifest cố định:

~~~js
const scriptManifest = new Map([
  ["charts", "/assets/charts.8f31a2.js"],
  ["editor", "/assets/editor.71bc90.js"]
]);

const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(name) {
    const path = scriptManifest.get(name);

    if (!path) {
      throw new TypeError("Unknown script asset");
    }

    return new URL(path, location.origin).href;
  }
});

const trustedScriptUrl = scriptUrlPolicy.createScriptURL("charts");
const script = document.createElement("script");
script.src = trustedScriptUrl;
document.head.append(script);
~~~

Ở đây caller chọn một logical key; ứng dụng lấy URL từ manifest do build/release quản lý. Không chấp nhận arbitrary URL hoặc chỉ kiểm tra hostname bằng substring.

Nếu CSP bật trusted-types directive, thêm app-script-url vào danh sách tên policy được phép. Dùng script-src allowlist/nonce/hash phù hợp và Subresource Integrity khi kiến trúc hỗ trợ.

### 6.1 TrustedScriptURL không kiểm tra nội dung script

TrustedScriptURL chỉ chứng minh URL đã được tạo qua policy. Policy phải đảm bảo URL thuộc nguồn và asset được phép. Nó không xác minh bytes tải về có đúng artifact dự kiến hay không.

Kết hợp:

- Asset manifest có version.
- HTTPS và nguồn tin cậy.
- CSP script-src.
- Integrity metadata khi phù hợp.
- Kiểm soát deploy/CDN.
- Review thay đổi manifest.

Không cho phép người dùng chọn script URL từ dữ liệu hồ sơ, query string hoặc message.

## 7. TrustedScript và lý do nên tránh dynamic code

TrustedScript có thể được dùng ở một số sink nhận JavaScript source. Nhưng trong đa số ứng dụng, dữ liệu không nên trở thành mã.

Thay thế:

- eval(expression) bằng parser biểu thức giới hạn và interpreter.
- Function(source) bằng hàm đã định nghĩa trong code.
- setTimeout(string) bằng callback function.
- Event handler string bằng addEventListener với function.
- Script text động bằng module đã build và manifest allowlist.

Không tạo TrustedScript bằng cách lọc một số từ khóa, encode dấu nháy hoặc kiểm tra regex. JavaScript grammar phức tạp và có nhiều cú pháp hợp lệ khác nhau. Nếu không thể loại bỏ dynamic code, phải có thiết kế cô lập và review chuyên biệt; Trusted Types không phải sandbox.

## 8. Default policy và nguy cơ che giấu sink cũ

Trusted Types có thể hỗ trợ default policy. Policy này được gọi khi code đưa string thường vào sink được bảo vệ trong một số tình huống. Nó có thể giúp migration một ứng dụng lớn, nhưng rất dễ biến thành đường chuyển đổi chung cho mọi string.

Rủi ro:

- Sink cũ tiếp tục hoạt động mà không được sửa.
- Developer không biết dữ liệu nào cần HTML sanitizer.
- Một default policy rộng có thể cho phép input nguy hiểm.
- Việc ghi nhận vi phạm bị che khuất.
- Các context khác nhau bị xử lý chung.

Không dùng default policy identity. Trong production enforcement, ưu tiên không có default policy hoặc default policy từ chối rõ ràng. Nếu dùng trong giai đoạn migration, giới hạn thời gian, ghi nhận callsite và chỉ cho phép chuyển đổi theo policy đã review.

Không tạo default policy chỉ để mọi test hoặc trang cũ tiếp tục chạy.

## 9. CSP và Trusted Types là hai lớp phối hợp

Trusted Types thường được bật qua CSP, nhưng mục tiêu của chúng khác nhau:

- Trusted Types kiểm soát kiểu giá trị đi vào một số DOM sink.
- CSP giới hạn nguồn và loại nội dung trình duyệt được phép tải/thực thi.
- Sanitizer lọc HTML theo allowlist.
- Output encoding giữ dữ liệu ở dạng dữ liệu trong đúng context.
- Authorization quyết định ai được truy cập dữ liệu.

Một CSP có script-src nghiêm ngặt nhưng không có Trusted Types vẫn có thể còn DOM XSS ở sink không được CSP chặn trực tiếp. Trusted Types enforcement nhưng policy yếu cũng không an toàn.

Ví dụ header kết hợp cần được điều chỉnh theo ứng dụng:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-random-value'; object-src 'none'; base-uri 'self'; require-trusted-types-for 'script'; trusted-types app-html app-script-url dompurify;
~~~

Nonce phải được tạo mới phù hợp mỗi response theo thiết kế CSP; không dùng literal mẫu này. Các nguồn script và policy name phải phản ánh ứng dụng thực tế. Không thêm unsafe-eval để sửa lỗi Trusted Types.

## 10. Feature detection và browser compatibility

Trusted Types chưa được hỗ trợ đồng đều ở mọi browser và WebView. Một số trình duyệt Chromium hỗ trợ rộng; các engine hoặc phiên bản khác có thể không hỗ trợ hoặc có mức hỗ trợ khác nhau.

Kiểm tra khả năng trước khi dùng API:

~~~js
const supportsTrustedTypes =
  typeof window !== "undefined" &&
  "trustedTypes" in window;
~~~

Nếu browser hỗ trợ, tạo policy và dùng Trusted Type ở sink cần thiết. Nếu không hỗ trợ, vẫn phải dùng sanitizer, DOM API an toàn và CSP phù hợp. Không fallback bằng cách bỏ qua sanitizer hoặc trả raw input vào innerHTML.

### 10.1 Fallback an toàn

Fallback nên giữ nguyên nguyên tắc bảo mật:

- Văn bản dùng textContent.
- Rich HTML vẫn đi qua sanitizer được duy trì.
- Script URL vẫn lấy từ manifest/allowlist.
- Dynamic code vẫn bị loại bỏ.
- CSP vẫn được áp dụng theo khả năng browser.
- Các browser không hỗ trợ được kiểm thử riêng.

Nếu API không tồn tại, không gọi trustedTypes.createPolicy. Có thể dùng wrapper có hai nhánh: nhánh hỗ trợ tạo TrustedHTML sau sanitizer; nhánh không hỗ trợ trả sanitized string đã qua cùng sanitizer. Sink vẫn phải nhận kết quả đã sanitize.

Không coi feature detection là quyết định có thể tắt các lớp bảo vệ khác.

## 11. Tích hợp với framework

Framework có thể tự quản lý DOM sink và có cơ chế riêng cho HTML thô. Trusted Types enforcement có thể phát hiện những đường code dùng API bypass.

### 11.1 React

React text interpolation thông thường giữ nội dung ở dạng text. API dangerouslySetInnerHTML cần nội dung HTML đã sanitize và policy phù hợp. Không dùng dangerouslySetInnerHTML cho dữ liệu thô.

Khi Trusted Types enforcement được bật, kiểm thử phiên bản React và renderer đang dùng để xác định sink nào được bảo vệ và cách framework chuyển TrustedHTML. Không ép kiểu để làm mất cảnh báo.

### 11.2 Vue

Interpolation thông thường render text. v-html đưa nội dung vào HTML sink và cần sanitizer. Kiểm thử phiên bản Vue, compiler và runtime với CSP Trusted Types enforcement.

Không dùng v-html như cách hiển thị chuỗi có markup đơn giản. Nếu chỉ cần text, dùng interpolation.

### 11.3 Angular

Angular có sanitizer và các SafeValue abstraction riêng. Các API bypass security trust có thể làm mất lớp bảo vệ framework. Không gọi bypassSecurityTrustHtml cho dữ liệu không tin cậy.

Kiểm tra tương thích giữa Angular version, sanitizer và browser Trusted Types. Không nhầm SafeHtml của framework với TrustedHTML của browser; chúng có contract khác nhau.

### 11.4 Thư viện bên thứ ba

Editor, chart, markdown renderer, widget và analytics SDK có thể chạm vào DOM sink. Kiểm tra:

- Có tạo innerHTML hoặc script URL không?
- Có hỗ trợ Trusted Types không?
- Policy name nào được tạo?
- Có yêu cầu default policy không?
- Có sanitizer riêng hay cho phép raw HTML?
- Dependency có được duy trì và cập nhật không?

Không mở rộng CSP policy names hoặc tạo default policy toàn cục chỉ để một thư viện không được review hoạt động.

## 12. Quy trình rollout cho ứng dụng hiện hữu

Bật Trusted Types trong một ứng dụng lớn cần kế hoạch để tránh làm hỏng chức năng.

### Giai đoạn 1: Inventory

- Tìm innerHTML, outerHTML, insertAdjacentHTML và document.write.
- Tìm eval, Function và string-based timer.
- Tìm framework raw HTML API.
- Tìm script.src hoặc API tạo script động.
- Xác định source dữ liệu cho từng sink.
- Phân loại sink: text, rich HTML, script code hoặc script URL.

### Giai đoạn 2: Loại bỏ sink không cần thiết

- Thay innerHTML dùng cho text bằng textContent.
- Thay document.write bằng DOM API.
- Thay string timer bằng callback.
- Thay eval bằng parser hoặc mapping cố định.
- Thay URL tùy ý bằng manifest/allowlist.

### Giai đoạn 3: Tạo policy hẹp

- Tạo policy riêng cho rich HTML nếu thật sự cần.
- Dùng sanitizer được duy trì và allowlist.
- Tạo script URL policy chỉ nếu cần tải asset động.
- Không tạo TrustedScript policy nếu không có use case được duyệt.
- Review policy name và callback.
- Không cấp identity/default policy.

### Giai đoạn 4: Report-only và quan sát

- Triển khai CSP report-only theo hỗ trợ browser.
- Thu thập vi phạm theo route và callsite.
- Loại bỏ false positive bằng điều tra nguyên nhân.
- Không đưa raw payload nhạy cảm vào report.
- Theo dõi browser version và WebView được hỗ trợ.

### Giai đoạn 5: Enforce và regression test

- Bật require-trusted-types-for 'script'.
- Giới hạn tên policy qua trusted-types.
- Chạy browser test cho route quan trọng.
- Theo dõi lỗi console và CSP report.
- Có rollback plan theo release nếu chức năng bị ảnh hưởng.
- Giữ enforcement trong các bản phát hành tiếp theo.

Không bật enforcement trên production mà không kiểm tra flow đăng nhập, thanh toán, upload, rich text, lazy loading và các widget quan trọng.

## 13. Kiểm thử Trusted Types

### 13.1 Unit test policy

- HTML sanitizer loại bỏ thẻ/attribute ngoài allowlist.
- URL scheme ngoài policy bị từ chối.
- Script asset key không nằm trong manifest bị từ chối.
- Policy không trả nguyên input.
- Input quá lớn hoặc sai kiểu bị từ chối.
- Policy không tạo TrustedHTML cho dữ liệu chỉ cần text.
- Không có default policy identity.

### 13.2 Browser integration test

Chạy test trên browser có hỗ trợ Trusted Types:

- Gán string thường vào innerHTML bị chặn khi enforcement bật.
- TrustedHTML từ policy hợp lệ được chấp nhận.
- HTML nguy hiểm bị sanitizer loại bỏ.
- eval/Function không được thêm trở lại.
- Script URL ngoài manifest bị từ chối.
- CSP violation được ghi nhận.
- Policy name ngoài allowlist không tạo được.
- Framework component hoạt động đúng với sanitizer.
- Không có sink mới phát sinh khi hydration hoặc route change.

### 13.3 Test browser không hỗ trợ

- Feature detection đi vào nhánh fallback.
- Fallback vẫn sanitize HTML.
- Văn bản vẫn dùng textContent.
- Script URL vẫn dùng allowlist.
- Không có raw string bypass.
- CSP và các lớp bảo vệ còn lại vẫn có hiệu lực.
- Các chức năng quan trọng không phụ thuộc riêng vào Trusted Types API.

### 13.4 Static analysis và code review

Tìm các API/syntax:

- innerHTML, outerHTML, insertAdjacentHTML.
- document.write và DOMParser.
- eval, Function, string-based timer.
- dangerouslySetInnerHTML, v-html và bypass trust APIs.
- script.src từ dữ liệu động.
- trustedTypes.createPolicy và default policy.
- Policy callback trả nguyên input.
- TrustedHTML/TrustedScriptURL được tạo ở module không đáng tin.

Mỗi policy phải có owner, purpose, sanitizer/allowlist và test tương ứng.

## 14. Các lỗi triển khai thường gặp

- **Nghĩ Trusted Types tự sanitize:** policy mới là nơi quyết định nội dung có an toàn hay không.
- **Tạo identity policy:** biến raw string thành TrustedHTML mà không xử lý.
- **Một policy cho mọi sink:** trộn HTML, JavaScript và script URL.
- **Cho phép mọi policy name trong CSP:** mất khả năng kiểm soát policy creation.
- **Dùng default policy quá rộng:** che giấu sink cũ và cho phép chuyển đổi tùy tiện.
- **Dùng TrustedHTML cho văn bản:** làm phức tạp code và mở sink không cần thiết.
- **Dùng regex để tạo TrustedScript:** không thể chứng minh JavaScript an toàn.
- **Tạo TrustedScriptURL từ URL người dùng:** mở đường tải script tùy ý.
- **Sanitize xong rồi sửa HTML:** làm mất bảo đảm sanitizer.
- **Coi SafeHtml framework là TrustedHTML:** hai loại có contract khác nhau.
- **Bật enforcement mà chưa inventory sink:** có thể phá chức năng production.
- **Bỏ sanitizer khi browser không hỗ trợ:** fallback trở thành đường XSS.
- **Không test WebView/browser cũ:** bỏ sót môi trường người dùng thực tế.
- **Thêm unsafe-eval để sửa CSP:** làm yếu lớp phòng thủ và che nguyên nhân.
- **Tin rằng Trusted Types thay CSP hoặc authorization:** phạm vi bảo vệ không giống nhau.

## 15. Checklist trước khi phát hành

- [ ] Đã inventory DOM sink và source dữ liệu.
- [ ] Văn bản thông thường dùng textContent hoặc framework interpolation.
- [ ] Sink HTML chỉ dùng khi cần rich text.
- [ ] HTML đi qua sanitizer được duy trì và allowlist.
- [ ] Trusted Types policy được tạo trong code đáng tin cậy.
- [ ] Policy có tên và mục đích cụ thể.
- [ ] Không có identity policy hoặc default policy pass-through.
- [ ] trusted-types CSP chỉ cho phép các policy name đã review.
- [ ] require-trusted-types-for 'script' được triển khai sau rollout/test.
- [ ] TrustedHTML chỉ dùng cho HTML sink phù hợp.
- [ ] TrustedScriptURL chỉ lấy từ manifest/allowlist.
- [ ] Không dùng TrustedScript để hợp thức hóa dữ liệu người dùng.
- [ ] Không sửa nội dung sau sanitization trước khi đưa vào sink.
- [ ] Framework raw HTML API và bypass trust được review.
- [ ] Browser support được feature-detect và fallback vẫn sanitize.
- [ ] CSP report không chứa payload nhạy cảm.
- [ ] Có unit test policy và browser integration test.
- [ ] Có test cho browser không hỗ trợ Trusted Types.
- [ ] Dependency sanitizer/framework được duy trì và cập nhật.
- [ ] Không thêm unsafe-eval để vượt qua enforcement.
- [ ] Regression test bao phủ route, hydration, rich text và lazy loading.

## Kết luận

Trusted Types giúp trình duyệt cưỡng chế ranh giới kiểu dữ liệu tại một số DOM XSS sink khi browser hỗ trợ. Hãy bật require-trusted-types-for 'script', giới hạn policy name bằng trusted-types và tạo policy hẹp cho từng use case. TrustedHTML chỉ nên được tạo sau sanitizer HTML được duy trì; TrustedScriptURL chỉ nên đến từ manifest hoặc allowlist; TrustedScript thường có thể tránh bằng cách loại bỏ dynamic code. Không dùng identity policy hoặc default policy pass-through. Rollout theo giai đoạn, kiểm thử framework và browser support, đồng thời giữ textContent, sanitizer, CSP và authorization. Trusted Types có hiệu quả khi policy thực sự kiểm soát dữ liệu trước khi nó đến sink.
