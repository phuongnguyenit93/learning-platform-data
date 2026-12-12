# Thymeleaf auto-escaping và thẻ raw HTML

## Mục tiêu

Thymeleaf là template engine thường dùng trong ứng dụng Java/Spring để render HTML ở server. Khi đưa dữ liệu từ request, database hoặc service khác vào trang, cách template engine ghi giá trị ra HTML quyết định dữ liệu được giữ như văn bản hay bị browser phân tích thành markup. Thymeleaf cung cấp các biểu thức có escaping mặc định như **th:text** và các cơ chế ghi raw HTML như **th:utext**.

Nếu dùng raw HTML cho dữ liệu không tin cậy, ứng dụng có thể tạo stored XSS hoặc reflected XSS. Nếu chỉ dựa vào việc giá trị đã qua validation hoặc được lưu trong database, lỗi vẫn tồn tại vì dữ liệu có thể chứa cú pháp HTML/JavaScript. Cần hiểu chính xác ranh giới giữa auto-escaping, HTML sanitization và việc cố ý render markup.

Sau bài học này, bạn có thể:

- Phân biệt **th:text** với **th:utext** và biểu thức inline escaped/unescaped.
- Chọn cách render dữ liệu văn bản an toàn trong Thymeleaf.
- Xác định trường hợp thật sự cần hiển thị rich HTML và áp dụng sanitizer allowlist.
- Hiểu vì sao escaping HTML không thay thế URL validation hoặc JavaScript encoding.
- Tránh lỗi khi dùng template fragment, attribute và JavaScript inlining.
- Viết kiểm thử xác nhận response HTML và DOM cuối cùng không tạo XSS.

## 1. Thymeleaf render dữ liệu ở đâu trong luồng xử lý?

Trong ứng dụng Spring MVC, controller thường lấy dữ liệu từ request, service hoặc database rồi đặt vào model. Thymeleaf đọc template và thay biểu thức bằng giá trị tương ứng để tạo response HTML.

~~~text
Request / database / service khác
             |
             v
Controller và service
             |
             v
Model chứa dữ liệu
             |
             v
Thymeleaf xử lý template
             |
             v
Response HTML
             |
             v
Browser parse và render DOM
~~~

Giá trị trong model không tự động đáng tin chỉ vì controller đã nhận nó hoặc database đã lưu nó. Nội dung do người dùng tạo có thể được lưu lâu dài rồi hiển thị cho nhiều người khác; đây là một đường phổ biến dẫn tới stored XSS.

Output encoding phải được áp dụng tại điểm dữ liệu đi vào ngữ cảnh HTML cụ thể. Với văn bản thông thường, hãy dùng cơ chế escaping mặc định của Thymeleaf. Chỉ dùng raw HTML khi nghiệp vụ thực sự cho phép markup và nội dung đã được sanitize theo policy phù hợp.

## 2. th:text tự động escape HTML

**th:text** đặt giá trị biểu thức vào nội dung văn bản của phần tử và escape các ký tự có ý nghĩa trong HTML. Ví dụ:

~~~html
<h2 th:text="${profile.displayName}">Tên hiển thị</h2>
<p th:text="${comment.body}">Nội dung bình luận</p>
~~~

Nếu displayName chứa ký tự <, > hoặc &, Thymeleaf ghi chúng dưới dạng HTML entity để browser hiển thị như văn bản. Browser không tạo phần tử HTML từ các ký tự đó.

Đây là lựa chọn mặc định cho:

- Tên người dùng, tiêu đề, mô tả và thông báo.
- Nội dung bình luận hoặc ghi chú chỉ cần hiển thị như văn bản.
- Giá trị từ database, queue hoặc service khác mà sản phẩm không chủ động hỗ trợ HTML.
- Thông báo lỗi và dữ liệu được phản chiếu từ request.

Không cần tự escape chuỗi trước khi đưa vào model nếu template đã dùng th:text. Hãy giữ dữ liệu ở dạng gốc, sau đó để Thymeleaf escape tại sink. Escape trước ở controller rồi lại escape trong template có thể tạo double encoding, khiến người dùng nhìn thấy chuỗi entity thay vì ký tự mong muốn.

## 3. th:utext ghi nội dung không escape

**th:utext** có nghĩa là unescaped text. Giá trị được chèn vào response như HTML markup:

~~~html
<div class="article-body" th:utext="${article.htmlContent}"></div>
~~~

Nếu article.htmlContent chứa thẻ HTML, browser sẽ parse và tạo node DOM. Điều này cần thiết cho một số chức năng rich text, nhưng rất nguy hiểm nếu nội dung có thể bị người dùng kiểm soát.

**th:utext**:

- Không phải HTML sanitizer.
- Không kiểm tra tag hoặc attribute được phép.
- Không loại bỏ event handler.
- Không kiểm tra URL scheme trong href hoặc src.
- Không bảo đảm nội dung an toàn chỉ vì nó được lấy từ database.

Ví dụ, một bình luận được lưu trong database vẫn là dữ liệu không tin cậy nếu người dùng có thể nhập hoặc sửa nó. Nếu hiển thị bằng th:utext, nội dung có thể tạo markup hoặc thuộc tính ngoài ý muốn.

Chỉ dùng th:utext khi giá trị đã đi qua một quy trình sanitization đáng tin cậy, hoặc khi nội dung là markup tĩnh do nhà phát triển kiểm soát. Không dùng nó cho tên, email, tiêu đề, thông báo hay dữ liệu văn bản thông thường.

## 4. So sánh th:text, th:utext và inline expressions

| Cú pháp | Hành vi | Cách sử dụng |
| --- | --- | --- |
| th:text="${value}" | Escape giá trị cho HTML text context | Mặc định cho văn bản |
| th:utext="${value}" | Chèn giá trị như raw HTML | Chỉ cho HTML đã sanitize hoặc markup tĩnh được kiểm soát |
| [[${value}]] | Escaped inlining trong template text mode phù hợp | Dùng khi cần nội suy văn bản có escaping |
| [(${value})] | Unescaped inlining | Tránh với dữ liệu không tin cậy; chỉ dùng khi có lý do và policy rõ |

Ví dụ:

~~~html
<p>Xin chào, [[${profile.displayName}]]</p>
<div>[(${sanitizedArticleHtml})]</div>
~~~

Biểu thức **[[...]]** được escape theo template mode/context tương ứng. Biểu thức **[(...)]** là unescaped và có rủi ro tương tự th:utext khi được dùng để đưa raw markup vào HTML.

Đừng chọn cú pháp chỉ dựa vào việc output “trông đúng” trong một vài test. Hãy xác định dữ liệu là văn bản hay rich HTML, template mode là gì và parser ở browser sẽ diễn giải kết quả ra sao.

## 5. Ví dụ stored XSS khi dùng raw HTML

Giả sử người dùng gửi nội dung bình luận. Controller lưu nguyên văn:

~~~java
@PostMapping("/comments")
public String createComment(@RequestParam String body) {
    commentService.save(body);
    return "redirect:/comments";
}
~~~

Nếu trang danh sách render:

~~~html
<div th:each="comment : ${comments}"
     th:utext="${comment.body}"></div>
~~~

thì dữ liệu được lưu có thể trở thành markup khi người khác mở trang. Kiểm tra độ dài hoặc loại bỏ một vài ký tự ở lúc nhận không thay thế output encoding. Một dữ liệu đã lưu từ trước, được import hoặc đồng bộ từ service khác cũng có thể mang nội dung không an toàn.

Nếu bình luận chỉ cần hiển thị văn bản, sửa template:

~~~html
<div th:each="comment : ${comments}"
     th:text="${comment.body}"></div>
~~~

Controller có thể giữ nguyên dữ liệu gốc; template thực hiện escaping ở output sink. Không cần tạo một bản HTML-escaped riêng trong database.

## 6. Khi nào được phép render rich HTML?

Một số sản phẩm cần cho phép định dạng như đoạn văn, chữ đậm, danh sách hoặc liên kết. Trong trường hợp đó, không thể chỉ dùng th:text vì người dùng sẽ nhìn thấy markup như văn bản. Cách phù hợp là:

1. Xác định chính xác các tag và attribute mà chức năng cần.
2. Dùng HTML sanitizer được duy trì, có parser phù hợp và allowlist tối thiểu.
3. Kiểm tra URL trong các attribute có thể tải hoặc điều hướng.
4. Lưu trạng thái xử lý và version của sanitizer/policy nếu nội dung được lưu lâu dài.
5. Đưa kết quả đã sanitize vào th:utext tại đúng HTML sink.
6. Không nối hoặc sửa nội dung bằng dữ liệu không tin cậy sau lần sanitize cuối.

Ví dụ, một policy rich text có thể cho phép p, strong, em, ul, ol, li và a[href]; loại bỏ script, event handler, style, iframe, object, SVG và các phần tử không cần thiết.

Không tự viết sanitizer bằng regex. HTML có cú pháp lồng nhau, entity, namespace và quy tắc phục hồi markup lỗi; regex hoặc replace chuỗi đơn giản không thể thay parser và sanitizer chuyên dụng.

## 7. Ví dụ sanitize ở Java trước khi dùng th:utext

Ứng dụng Java có thể dùng OWASP Java HTML Sanitizer để tạo policy allowlist. Ví dụ:

~~~java
import org.owasp.html.HtmlPolicyBuilder;
import org.owasp.html.PolicyFactory;

public final class RichHtmlSanitizer {
    private static final PolicyFactory POLICY =
        new HtmlPolicyBuilder()
            .allowElements("p", "strong", "em", "ul", "ol", "li", "a")
            .allowAttributes("href").onElements("a")
            .allowAttributes("title").onElements("a")
            .allowUrlProtocols("https")
            .toFactory();

    public String sanitize(String untrustedHtml) {
        return POLICY.sanitize(untrustedHtml);
    }
}
~~~

Trong service:

~~~java
String safeHtml = richHtmlSanitizer.sanitize(untrustedHtml);
model.addAttribute("sanitizedArticleHtml", safeHtml);
~~~

Trong template:

~~~html
<article th:utext="${sanitizedArticleHtml}"></article>
~~~

Đây là ví dụ cấu hình cơ bản. Hãy kiểm tra API của phiên bản thư viện được dùng, chỉ thêm tag/attribute mà nghiệp vụ cần và kiểm thử URL policy. Ví dụ chỉ cho phép HTTPS; nếu ứng dụng cần liên kết tương đối hoặc host cụ thể, hãy thiết kế policy URL tương ứng thay vì mở mọi scheme.

Không cho phép style, on* event attributes hoặc URL scheme như javascript chỉ để giữ nguyên markup người dùng. Nếu cần ảnh, bảng hoặc định dạng khác, thêm từng thành phần sau khi review rủi ro và viết test cho chúng.

## 8. Escaping HTML không thay thế URL validation

Thymeleaf có thể escape giá trị khi đặt vào attribute, nhưng escaping cú pháp HTML không chứng minh URL an toàn. Ví dụ:

~~~html
<a th:href="${profile.website}">Trang cá nhân</a>
~~~

Attribute escaping giúp giá trị không thoát khỏi ranh giới thuộc tính HTML. Tuy nhiên, URL vẫn cần được parse và kiểm tra scheme, host hoặc đích đến theo mục đích. Một URL có scheme không phù hợp vẫn có thể nguy hiểm dù được đặt đúng trong attribute.

Với tính năng chỉ cho phép liên kết HTTPS tới một tập host, hãy dùng URL parser và allowlist:

~~~java
URI uri = URI.create(input);

if (!"https".equalsIgnoreCase(uri.getScheme())) {
    throw new IllegalArgumentException("Unsupported URL scheme");
}

if (!allowedHosts.contains(uri.getHost())) {
    throw new IllegalArgumentException("Host is not allowed");
}
~~~

Đoạn code minh họa cần bổ sung xử lý URI sai định dạng, hostname null, port, user-info, IDN và quy tắc canonicalization phù hợp với sản phẩm. Không kiểm tra host bằng phép tìm chuỗi con. Sau khi validation, vẫn để Thymeleaf xử lý attribute escaping.

Tương tự, th:src không thay thế kiểm tra URL ảnh, th:action không thay thế kiểm tra đích form và th:formaction không tự động tạo policy redirect an toàn.

## 9. JavaScript inlining trong Thymeleaf

Không đưa dữ liệu không tin cậy vào JavaScript bằng unescaped inlining hoặc nối chuỗi trong inline script:

~~~html
<script th:inline="javascript">
    const displayName = [(${profile.displayName})];
</script>
~~~

Đoạn này dùng cú pháp unescaped inlining: giá trị được chèn trực tiếp vào JavaScript expression và có thể trở thành code. JavaScript string context có quy tắc escaping riêng; HTML escaping đơn thuần không phải cách tổng quát để encode JavaScript.

Nếu cần JavaScript inlining, dùng cú pháp được Thymeleaf hỗ trợ trong JavaScript template mode:

~~~html
<script th:inline="javascript">
    const displayName = [[${profile.displayName}]];
    const settings = [[${pageSettings}]];
</script>
~~~

JavaScript inlining của Thymeleaf serialize giá trị thành biểu diễn JavaScript phù hợp hơn việc tự nối chuỗi. Tuy nhiên:

- Chỉ dùng dữ liệu cần thiết và giữ nó dưới dạng literal/data.
- Không dùng cú pháp unescaped [(${...})] cho dữ liệu không tin cậy.
- Không đưa giá trị vào vị trí code, tên biến, biểu thức hoặc fragment JavaScript.
- Không dùng eval hoặc Function constructor để diễn giải dữ liệu.
- Nếu có thể, lấy dữ liệu qua endpoint JSON riêng và xử lý bằng API DOM an toàn.

Output encoding cho JavaScript là một ngữ cảnh riêng. Không lấy chuỗi đã HTML-escape rồi giả định có thể đặt vào JavaScript string.

## 10. Attribute và template fragment

### 10.1. Attribute thông thường

Với attribute chứa văn bản, dùng attribute processor của Thymeleaf thay cho nối chuỗi HTML thủ công:

~~~html
<input type="text" th:value="${profile.displayName}">
<div th:attr="data-user-id=${profile.id}"></div>
~~~

Thymeleaf xử lý escaping theo template mode, nhưng giá trị vẫn cần validation theo yêu cầu nghiệp vụ. Với attribute mang ngữ nghĩa đặc biệt như URL, CSS hoặc JavaScript, cần kiểm tra theo ngữ cảnh riêng.

Không tạo tên attribute từ dữ liệu người dùng và không cho dữ liệu quyết định event handler attribute. Tránh đưa raw input vào style, srcdoc, srcset hoặc các attribute có thể làm browser diễn giải nội dung theo grammar khác.

### 10.2. Fragment và template selection

Các fragment được định nghĩa trong template là markup do nhà phát triển kiểm soát. Khi dùng th:insert hoặc th:replace, không cho người dùng tự chọn tên template, đường dẫn fragment hoặc view resolver expression.

Nếu sản phẩm có nhiều layout, dùng enum hoặc mapping cố định từ lựa chọn nghiệp vụ sang fragment đã biết. Không nối request parameter vào tên template hoặc đường dẫn fragment. Dữ liệu hiển thị bên trong fragment vẫn phải được encode/sanitize theo sink tương ứng.

## 11. Không pre-escape dữ liệu trong controller

Một lỗi thường gặp là escape dữ liệu ở nhiều lớp:

~~~java
String escaped = HtmlUtils.htmlEscape(userInput);
model.addAttribute("name", escaped);
~~~

~~~html
<span th:text="${name}"></span>
~~~

Nếu template tiếp tục escape, người dùng có thể thấy chuỗi entity đã bị encode hai lần. Cách tổ chức tốt hơn là:

- Giữ giá trị nghiệp vụ ở dạng gốc trong model.
- Chọn sink rõ ràng trong template.
- Dùng th:text cho văn bản.
- Dùng sanitizer cho rich HTML và chỉ sau đó mới dùng th:utext.
- Không dùng cùng một giá trị đã escape cho nhiều context khác nhau.

Encoding là thao tác theo output context, không phải thuộc tính vĩnh viễn của chuỗi. Một giá trị đã encode cho HTML text không được tái sử dụng tùy tiện trong URL, JavaScript, CSS hoặc SQL.

## 12. Kiểm thử Thymeleaf output

Kiểm thử cần xác nhận response HTML và DOM cuối, không chỉ kiểm tra controller trả đúng model. Có thể dùng integration test với Spring MVC/MockMvc để render template, sau đó kiểm tra response; với luồng quan trọng, kiểm thử thêm trên browser thật.

| Nhóm | Dữ liệu kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| th:text | Chuỗi có <, >, & và dấu nháy | Hiển thị như văn bản, không tạo phần tử/attribute |
| th:utext | Nội dung người dùng có markup | Không dùng raw nếu chưa sanitize |
| Stored content | Comment lấy từ database | Vẫn được xem là không tin cậy và escape/sanitize khi render |
| Sanitizer | Tag ngoài allowlist, event handler, URL scheme lạ | Bị loại bỏ theo policy |
| Post-sanitize mutation | Nối thêm HTML sau sanitizer | Test phát hiện nội dung mới chưa được kiểm tra |
| URL attribute | Scheme/host ngoài policy | Bị từ chối trước khi gán vào href/src |
| JavaScript inline | String chứa dấu nháy, newline hoặc nội dung giống code | Được serialize thành data; không tạo code mới |
| Attribute | Giá trị có dấu nháy và ký tự điều khiển | Không phá cấu trúc HTML |
| Fragment selection | Request chứa tên template không biết | Không thể chọn template tùy ý |
| Double encoding | Dữ liệu gốc có ký tự đặc biệt | Hiển thị đúng một lần, không lộ chuỗi entity |
| Error path | Template render thông báo lỗi | Vẫn dùng escaping mặc định |
| Browser DOM | Nội dung rich text đã sanitize | DOM cuối chỉ có tag/attribute được phép |

Có thể kiểm tra response HTML bằng parser để xác nhận các node và attribute. Với test XSS, xác minh không có event handler, URL ngoài policy hoặc node ngoài allowlist trong DOM cuối. Không chỉ tìm chuỗi script trong response vì XSS có thể tồn tại qua nhiều dạng markup khác.

## 13. Checklist khi review template

- Dữ liệu văn bản có dùng th:text hoặc escaped expression không?
- Có th:utext hoặc [(${...})] không? Nếu có, nguồn nội dung và sanitizer policy là gì?
- Database, cache và service nội bộ có bị xem nhầm là nguồn trusted không?
- Rich HTML có allowlist tag, attribute và URL scheme tối thiểu không?
- Có transformation nào chạy sau sanitizer và thêm markup không?
- URL trong href/src/action có được parse và kiểm tra theo policy không?
- JavaScript inlining có dùng th:inline="javascript" và biểu thức escaped không?
- Có dữ liệu nào được nối vào script, event handler, CSS hoặc raw HTML không?
- Template fragment hoặc tên view có bị điều khiển bởi request không?
- Controller có pre-escape khiến double encoding hoặc tái sử dụng sai context không?
- Integration test có kiểm tra response HTML và browser test có kiểm tra DOM cuối không?

Thymeleaf auto-escaping là lớp bảo vệ mặc định quan trọng khi hiển thị văn bản. th:utext và cú pháp unescaped chỉ phù hợp khi thật sự cần markup và nội dung đã được sanitize theo allowlist. Hãy giữ dữ liệu ở dạng gốc, chọn đúng sink, encode theo context và kiểm thử HTML mà browser thực sự parse; không coi raw HTML là an toàn chỉ vì nó đến từ model hoặc database.
