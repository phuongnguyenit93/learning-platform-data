# HtmlUtils hoặc encoder đúng context

Trong ứng dụng Java, dữ liệu từ request, database, message queue hoặc dịch vụ ngoài có thể được đưa vào HTML, attribute, JavaScript, CSS, URL hoặc JSON. Mỗi nơi có quy tắc phân tích cú pháp khác nhau. Nếu dùng một hàm escape chung cho mọi nơi, ký tự có thể được xử lý đúng trong HTML text nhưng vẫn phá vỡ JavaScript string, URL hoặc CSS. Kết quả có thể là cross-site scripting (XSS), điều hướng không an toàn hoặc dữ liệu bị diễn giải sai.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Java thực hành** và tập trung vào cách chọn Spring HtmlUtils hoặc encoder đúng context. Nguyên tắc là xác định sink cuối cùng, dùng encoder dành riêng cho context đó ngay trước khi xuất dữ liệu, ưu tiên API/template tự encode, và dùng validation riêng cho các giá trị có semantics như URL, CSS property, tên file hoặc identifier. HtmlUtils là tiện ích HTML escaping; nó không phải encoder đa năng cho mọi ngữ cảnh.

## 1. Phân biệt validation, canonicalization, sanitization và output encoding

Bốn cơ chế thường được nhắc cùng nhau nhưng giải quyết những vấn đề khác nhau:

| Cơ chế | Mục tiêu | Ví dụ | Có thay thế output encoding không? |
|---|---|---|---|
| Input validation | Kiểm tra dữ liệu có đúng contract, kiểu và miền giá trị không | Email đúng format, số lượng trong range, enum thuộc allowlist | Không. |
| Canonicalization | Đưa biểu diễn về dạng chuẩn để kiểm tra và so sánh nhất quán | Decode đúng một lần, Unicode normalization theo contract | Không. |
| Sanitization | Loại bỏ hoặc biến đổi cấu trúc không được phép khi cần chấp nhận một tập nội dung | HTML sanitizer allowlist cho rich text | Không thay encoder của sink khác. |
| Output encoding | Biến dữ liệu thành biểu diễn an toàn trong parser context cụ thể | HTML text, quoted attribute, JavaScript string, URL component | Đây là lớp bảo vệ tại điểm xuất dữ liệu. |

Ví dụ, một chuỗi tên hiển thị có thể hợp lệ theo business validation nhưng vẫn chứa ký tự có ý nghĩa trong HTML. Canonicalization không làm chuỗi đó vô hại; sanitizer HTML không phù hợp để đưa nó vào JavaScript; và output encoding không xác nhận tên đó có đúng nghiệp vụ hay không.

Một pipeline thường gồm:

1. Nhận input và parse theo giao thức.
2. Canonicalize đúng một lần nếu contract yêu cầu.
3. Validate type, length, range, format và quyền nghiệp vụ.
4. Lưu dữ liệu dạng logic/original theo yêu cầu nghiệp vụ, không lưu HTML-escaped chỉ để tái sử dụng ở mọi nơi.
5. Tại mỗi output sink, encode theo context hoặc dùng API an toàn của framework.

Không encode sớm rồi lưu dữ liệu đã escape trong database. Cùng một giá trị có thể được xuất ra HTML text, JSON, email hoặc log; mỗi sink cần cách biểu diễn riêng. Encode ở nơi sử dụng giúp tránh double encoding và sai context.

## 2. HtmlUtils là gì và dùng khi nào?

Spring cung cấp tiện ích org.springframework.web.util.HtmlUtils để escape/unescape HTML. Hàm htmlEscape chuyển các ký tự đặc biệt của HTML thành HTML character reference/entity để chuỗi được hiển thị như nội dung thay vì được parse thành markup.

Ví dụ:

~~~java
import org.springframework.web.util.HtmlUtils;

String userText = "<script>alert('x')</script>";
String safeHtmlText = HtmlUtils.htmlEscape(userText);
~~~

Khi đặt safeHtmlText vào một HTML text node, browser hiển thị chuỗi đầu vào như văn bản. Hàm này hữu ích trong code Spring cũ hoặc khi cần escape một đoạn HTML text đơn giản. Nếu template engine đã tự động escape, không gọi thêm htmlEscape trước khi truyền dữ liệu vào template vì có thể tạo double encoding.

### 2.1. HtmlUtils không phải encoder cho mọi context

Không dùng HtmlUtils.htmlEscape như một giải pháp tổng quát cho:

- JavaScript source hoặc JavaScript string.
- CSS string, CSS selector hoặc CSS property value.
- URL đầy đủ, URL path hoặc query component.
- JSON serialization.
- SQL, shell command, HTTP header hoặc filesystem path.
- Rich HTML mà sản phẩm chủ đích cho phép một tập tag/attribute.

HTML entity escaping được thiết kế cho HTML parsing context. Nó không xác minh scheme của URL, không tạo JavaScript string literal an toàn theo mọi vị trí, không xác định giá trị CSS hợp lệ và không biến markup không tin cậy thành rich HTML an toàn.

Ngay cả trong HTML, cần biết dữ liệu được đặt ở đâu. HTML text node và attribute có quoted/unquoted syntax khác nhau. Hãy ưu tiên template auto-escaping; nếu phải encode thủ công, chọn API chỉ rõ context.

## 3. Encoder chuyên biệt với OWASP Java Encoder

OWASP Java Encoder cung cấp các hàm encode theo output context. Trong dự án Java, có thể thêm dependency org.owasp.encoder:encoder với phiên bản đã được tổ chức phê duyệt và pin trong dependency management/lockfile. Dùng API tương ứng với sink:

| Context | API thường dùng | Ví dụ vị trí |
|---|---|---|
| HTML text content | Encode.forHtmlContent(value) | Nội dung giữa hai tag. |
| HTML attribute | Encode.forHtmlAttribute(value) | Giá trị của attribute có dấu quote. |
| HTML unquoted attribute | Encode.forHtmlUnquotedAttribute(value) | Chỉ khi markup bắt buộc dùng attribute không quote; nên tránh thiết kế này. |
| JavaScript string | Encode.forJavaScript(value) | Giá trị dữ liệu nằm trong JavaScript string literal. |
| JavaScript attribute | Encode.forJavaScriptAttribute(value) | JavaScript nằm trong một HTML attribute context. |
| CSS string | Encode.forCssString(value) | Giá trị string bên trong CSS. |
| URI component | Encode.forUriComponent(value) | Một path/query component, không phải URL đầy đủ. |

Tên API không thay thế việc xác định context. Một đoạn dữ liệu có thể nằm trong nhiều parser context lồng nhau, ví dụ JavaScript nằm trong HTML attribute. Khi đó cần xem xét toàn bộ cấu trúc hoặc loại bỏ cách nhúng phức tạp bằng cách chuyển dữ liệu sang một kênh riêng.

### 3.1. HTML text content

Với dữ liệu chỉ hiển thị như văn bản giữa các tag, dùng encoder HTML content:

~~~java
import org.owasp.encoder.Encode;

String displayName = request.getParameter("displayName");
String html = "<p>" + Encode.forHtmlContent(displayName) + "</p>";
~~~

Ví dụ minh họa output thủ công. Trong ứng dụng thực tế, ưu tiên template engine có auto-escaping và truyền displayName như model value. Không dùng API render raw HTML cho dữ liệu văn bản.

### 3.2. HTML attribute có quote

Khi dữ liệu nằm trong attribute, dùng encoder attribute và luôn đặt giá trị trong dấu quote:

~~~java
String title = request.getParameter("title");
String html = "<input type=\"text\" title=\""
    + Encode.forHtmlAttribute(title)
    + "\">";
~~~

Encoder attribute bảo vệ vị trí giá trị attribute; dấu quote giúp cấu trúc markup rõ ràng. Không tạo attribute name từ input, không cho input quyết định event-handler attribute như onclick, và không dùng unquoted attribute trong markup mới. Encoder không biến một attribute nguy hiểm thành attribute được phép.

### 3.3. Không tự tạo HTML tag hoặc attribute name

Đoạn code sau là thiết kế nguy hiểm:

~~~java
String attributeName = request.getParameter("attribute");
String value = request.getParameter("value");
String html = "<div " + attributeName + "=\""
    + Encode.forHtmlAttribute(value) + "\">Content</div>";
~~~

forHtmlAttribute chỉ xử lý value. Nó không kiểm tra attributeName; attacker có thể chọn event handler hoặc thay đổi cấu trúc markup. Tên tag, attribute và cấu trúc HTML phải do ứng dụng kiểm soát. Nếu cần chọn loại hiển thị, nhận một enum logic rồi map sang template/fragment cố định.

## 4. JavaScript context: tránh nhúng dữ liệu vào script

JavaScript parser và HTML parser cùng tham gia khi script được viết trực tiếp trong HTML. Dùng HTML escaping cho dữ liệu trong JavaScript string là sai context. Nếu có thể, không nội suy dữ liệu người dùng vào script source:

- Trả dữ liệu qua JSON API và đọc bằng fetch.
- Gắn dữ liệu vào DOM bằng textContent.
- Dùng data attribute đã encode đúng HTML attribute context khi dữ liệu nhỏ và phù hợp.
- Dùng event listener và module tĩnh thay vì inline event handler.

Nếu một trường hợp thực sự cần JavaScript string literal, dùng encoder JavaScript chuyên dụng và đặt dữ liệu trong vị trí string được quote rõ ràng:

~~~java
String label = request.getParameter("label");
String script = "const label = \""
    + Encode.forJavaScript(label)
    + "\";";
~~~

Đoạn ví dụ chỉ minh họa JavaScript string context. Khi script được nhúng trực tiếp trong HTML script element, HTML parser xử lý raw-text element trước JavaScript parser; phải bảo đảm cách sinh toàn bộ document xử lý được closing script sequence và không nối thêm markup không tin cậy. Thiết kế tốt hơn là tránh inline script động và tải dữ liệu từ endpoint JSON.

Không dùng Encode.forJavaScript cho HTML attribute như onclick. Attribute đó là HTML attribute chứa JavaScript context lồng bên trong; encoder JavaScript đơn lẻ không xử lý đầy đủ HTML parsing context bên ngoài. Loại bỏ inline event handler và gắn listener từ file JavaScript tĩnh.

## 5. CSS context: tốt nhất không tạo CSS từ input

CSS có cú pháp riêng cho string, URL, identifier, selector và property value. Encoder cho CSS string không biến một chuỗi tùy ý thành một giá trị CSS hợp lệ ở mọi vị trí.

Nếu chỉ cần chọn màu hoặc kích thước, validate theo allowlist hoặc kiểu dữ liệu:

~~~java
enum ThemeColor {
    BLUE("#2457A7"),
    GREEN("#237A48"),
    GRAY("#5B6470");

    private final String cssValue;

    ThemeColor(String cssValue) {
        this.cssValue = cssValue;
    }

    public String cssValue() {
        return cssValue;
    }
}
~~~

API nhận khóa BLUE, GREEN hoặc GRAY, rồi server chọn literal cố định. Không nhận nguyên văn CSS như background: ... hoặc selector từ client. Với dữ liệu string thực sự cần nằm trong CSS string context, có thể dùng Encode.forCssString; nhưng không dùng encoder đó cho selector, property name hoặc URL policy.

Ưu tiên class CSS cố định:

~~~html
<div class="theme-blue">...</div>
~~~

Thay vì:

~~~html
<div style="color: USER_VALUE">...</div>
~~~

Class allowlist thường đơn giản hơn việc tạo style attribute động. Nếu cần numeric style value, parse thành số, giới hạn range và thêm unit do code kiểm soát.

## 6. URL context gồm validation và component encoding

URL cần được xử lý theo hai bước khác nhau:

1. **Validate URL semantics:** kiểm tra scheme, host, port, userinfo, path và đích được phép theo use case.
2. **Encode component:** encode dữ liệu được đặt trong một thành phần URL như query value hoặc path segment.

Encode.forUriComponent phù hợp cho một URI component. Không áp dụng nó lên toàn bộ URL vì có thể encode cả dấu phân cách cấu trúc như :, /, ? và &, làm thay đổi ý nghĩa. Ngược lại, không nối raw input vào query string vì ký tự & hoặc = có thể tạo parameter khác.

### 6.1. Tạo query parameter bằng URI builder

Với Spring, dùng UriComponentsBuilder để thêm query parameter thay vì nối chuỗi:

~~~java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

String searchTerm = request.getParameter("q");

URI searchUri = UriComponentsBuilder
    .fromUriString("https://search.example.com/results")
    .queryParam("q", searchTerm)
    .build()
    .encode()
    .toUri();
~~~

Ví dụ này tạo URI với host cố định và encode component theo builder. Nếu URL đích do người dùng chọn, vẫn phải parse và allowlist scheme/host trước; URI builder không tự ngăn open redirect hoặc SSRF. Với redirect, thường chỉ cho relative path hoặc origin đã được cấu hình tin cậy. Với backend fetch, kiểm tra DNS/IP và redirect chain theo SSRF policy.

### 6.2. URL trong HTML attribute

Một URL đặt trong href hoặc src nằm trong HTML attribute context. Cần cả URL validation lẫn HTML attribute encoding:

~~~java
String rawTarget = request.getParameter("target");
URI validatedTarget = validateAllowedRedirect(rawTarget);

String html = "<a href=\""
    + Encode.forHtmlAttribute(validatedTarget.toASCIIString())
    + "\">Mở liên kết</a>";
~~~

validateAllowedRedirect là logic bắt buộc do ứng dụng định nghĩa; nó phải kiểm tra scheme/origin/path theo allowlist. forHtmlAttribute chỉ đảm bảo biểu diễn không phá vỡ attribute syntax. Nếu template engine tự escape attribute, truyền URL đã validate như model value và không encode lần thứ hai.

Không chỉ kiểm tra URL bắt đầu bằng https://trusted.example. Cần parse URL và so sánh origin/host chính xác; chú ý userinfo, port, IDN, trailing dot, scheme-relative URL và redirect. Không dùng substring hoặc startsWith làm allowlist hostname.

## 7. JSON: dùng serializer, không dùng HtmlUtils

JSON có grammar riêng. Dùng Jackson hoặc JSON serializer của framework để serialize object:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(responseDto);
~~~

Không tự tạo JSON bằng nối chuỗi hoặc thay dấu quote bằng regex. Serializer xử lý quote, backslash và ký tự điều khiển theo JSON grammar. Chỉ đưa vào response DTO các field được phép công khai; serialization không thay thế response allowlist hay authorization.

Trả JSON với content type application/json và charset phù hợp. Không dùng HtmlUtils.htmlEscape trước khi serialize JSON; điều đó làm thay đổi dữ liệu và có thể gây double encoding. Không đưa raw JSON vào HTML sink như thể JSON serialization đã bảo vệ HTML.

### 7.1. JSON nhúng trong HTML

JSON được đặt trong một script type="application/json" element vẫn nằm trong HTML document parsing context. Browser HTML parser có thể kết thúc script element khi gặp closing tag sequence dù type không phải JavaScript. Vì vậy, serializer JSON đơn thuần không phải bảo đảm cho việc nhúng tùy tiện vào HTML.

Ưu tiên endpoint JSON riêng. Nếu kiến trúc bắt buộc nhúng dữ liệu, dùng cơ chế framework/template được thiết kế cho việc đó và kiểm tra cách nó xử lý dấu nhỏ hơn, closing script sequence và Unicode separator. Không tự nối JSON vào script source và không dùng HtmlUtils để escape toàn bộ JSON rồi giả định browser sẽ parse đúng.

## 8. Template engine thường an toàn hơn nối chuỗi

Template engine có thể tự encode dữ liệu theo vị trí nếu dùng đúng cú pháp:

| Công nghệ | Cách dùng thông thường | Cần tránh |
|---|---|---|
| Thymeleaf | th:text cho text; th:field/attribute binding phù hợp cho form | th:utext với dữ liệu không tin cậy; tự nối markup. |
| JSP/JSTL | c:out cho nội dung text theo cấu hình escaping | Scriptlet tạo raw HTML; tắt escaping không cần thiết. |
| Spring MVC + template | Truyền DTO/model value và để template engine encode context | Đưa chuỗi đã encode thủ công vào nhiều context. |
| JavaScript frontend | textContent, DOM API và JSON endpoint | innerHTML với dữ liệu không tin cậy; inline event handler. |

Auto-escaping phụ thuộc template engine, cú pháp và context. Không phải mọi template expression đều an toàn như nhau; một số chế độ raw/unescaped hoặc template fragment có thể bỏ qua encoding. Review cú pháp thực tế và viết test output.

Không encode trước ở controller rồi lại để template auto-escape. Ví dụ, &lt; có thể bị hiển thị thành chính chuỗi &lt; thay vì ký tự <; đây là double encoding. Chọn một lớp chịu trách nhiệm encoding và ghi rõ dữ liệu trong model là raw text hay trusted sanitized HTML.

## 9. Rich HTML cần sanitizer, không chỉ encoder

Nếu sản phẩm cho phép người dùng viết nội dung có định dạng như đoạn văn, danh sách hoặc liên kết, HTML escaping sẽ hiển thị toàn bộ markup thành chữ. Nếu cần giữ một tập HTML, dùng sanitizer dựa trên parser với allowlist tag/attribute/URL rõ ràng.

Sanitizer và encoder có vai trò khác:

- Sanitizer quyết định markup nào được phép tồn tại.
- Output encoder xử lý dữ liệu ở context khi đưa vào output.
- URL validator kiểm tra đích điều hướng hoặc tài nguyên.
- CSP bổ sung giới hạn hành vi browser nhưng không thay sanitizer.

Không dùng HtmlUtils.htmlUnescape để “sanitize” dữ liệu. Unescape chỉ chuyển entity về ký tự tương ứng; nó có thể khôi phục markup hoặc ký tự có ý nghĩa. Không sanitize bằng regex loại bỏ script tag vì HTML parser có nhiều cú pháp và mutation behavior.

Với rich HTML đã sanitize, chỉ đưa vào HTML sink đã được xác định và không ghép thêm raw input sau bước sanitize. Nếu nội dung chỉ cần hiển thị, dùng text encoding thay vì cho phép HTML.

## 10. Các context lồng nhau và quy tắc chọn encoder

Một giá trị có thể nằm trong nhiều context cùng lúc. Ví dụ URL trong href có cả URL semantics và HTML attribute syntax; JavaScript trong HTML attribute có cả HTML và JavaScript parser. Không có một encoder duy nhất giải quyết mọi lớp.

| Ví dụ sink | Kiểm soát cần có |
|---|---|
| HTML text node | HTML content encoding hoặc template auto-escaping. |
| title="..." | HTML attribute encoding và quote attribute. |
| href="..." | Validate URL scheme/origin, sau đó HTML attribute encoding. |
| JavaScript string trong script | Tránh inline; nếu bắt buộc, JavaScript string encoding và xử lý HTML script-element boundary. |
| onclick="..." | Loại bỏ inline handler; dùng event listener trong script tĩnh. |
| CSS string | Tránh dynamic CSS; nếu cần, CSS string encoder và validation property/value. |
| CSS selector/property name | Allowlist enum; không nhận identifier tùy ý. |
| JSON response | JSON serializer và response DTO allowlist. |
| JSON nhúng trong HTML | Tránh; nếu bắt buộc dùng framework mechanism xử lý HTML parser boundary. |
| Log line | Structured logger, giới hạn và escape control characters theo log sink. |
| HTTP header | API header của framework, validation theo header grammar; không dùng HTML encoder. |

Quy tắc thực hành: xác định parser cuối cùng sẽ đọc chuỗi nào, ở vị trí nào; validate semantics nếu giá trị có ý nghĩa đặc biệt; encode đúng context ngay trước sink; không decode lại sau encoding.

## 11. Ví dụ Spring MVC: truyền dữ liệu raw vào template an toàn

Controller nên truyền dữ liệu dưới dạng model value, không tự tạo HTML:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
public class ProfileController {

    @GetMapping("/profile")
    public String profile(
            @RequestParam String displayName,
            Model model) {
        if (displayName.length() > 80) {
            throw new IllegalArgumentException("Tên hiển thị quá dài");
        }

        model.addAttribute("displayName", displayName);
        return "profile";
    }
}
~~~

Trong Thymeleaf, render như text:

~~~html
<p th:text="${displayName}">Tên hiển thị</p>
~~~

th:text xử lý dữ liệu như text và escape theo cơ chế của Thymeleaf. Không đổi thành th:utext để hiển thị raw value. Ví dụ controller chỉ minh họa giới hạn độ dài; ứng dụng còn cần validation Unicode/normalization theo contract, authorization và xử lý lỗi phù hợp.

## 12. Tránh double encoding và encoding sai thời điểm

Double encoding xảy ra khi cùng dữ liệu bị encode nhiều lần trong cùng context hoặc dữ liệu đã encode được dùng như raw data ở context khác. Ví dụ:

1. Controller gọi HtmlUtils.htmlEscape(name).
2. Template engine tiếp tục auto-escape.
3. Browser hiển thị entity literal thay vì ký tự mong muốn.

Sai context nguy hiểm hơn: một chuỗi được HTML-escape rồi đưa vào JavaScript string vẫn có thể bị JavaScript parser diễn giải theo quy tắc khác.

Quản lý rõ trạng thái dữ liệu:

- Domain/service layer giữ giá trị logic, không phụ thuộc HTML.
- DTO response giữ dữ liệu theo contract, không chứa chuỗi đã encode cho một sink khác.
- View layer chịu trách nhiệm encode theo context.
- Sanitized HTML cần type/abstraction riêng hoặc API template raw có review; không dùng cùng kiểu String chung cho cả raw text và trusted markup nếu có thể tránh.

Không gọi htmlUnescape để sửa double encoding ở một output path mà không hiểu nguồn gốc. Hãy sửa nơi encode sai hoặc encode lặp; unescape có thể khôi phục payload nguy hiểm.

## 13. Kiểm thử encoder trong Java

Kiểm thử cần xác minh output trong browser/parser context, không chỉ kiểm tra chuỗi có chứa entity hay không. Một encoder có thể tạo chuỗi đúng nhưng được đặt vào sai context.

| Nhóm | Input/điều kiện | Kết quả mong đợi |
|---|---|---|
| HTML text | Dấu <, >, &, quote và markup giả | Hiển thị như text, không tạo element. |
| HTML attribute | Quote, whitespace, > và event-handler-like text | Không thoát khỏi quoted attribute; không tạo attribute mới. |
| Attribute name | Client gửi tên attribute hoặc on... | Không được dùng input làm tên attribute. |
| JavaScript string | Quote, backslash, newline, closing-tag sequence | Không thoát khỏi string hoặc phá HTML document; ưu tiên không inline. |
| JavaScript attribute | Input vào inline handler | Thiết kế bị từ chối; chuyển sang listener tĩnh. |
| CSS | Dấu phân cách, brace, semicolon và URL-like value | Chỉ allowlist value; không tạo declaration khác. |
| URL component | &, =, ?, #, Unicode và percent sign | Chỉ component được encode; cấu trúc URL được builder tạo. |
| Redirect URL | Scheme lạ, userinfo, host gần giống và port khác | Bị URL policy từ chối. |
| JSON | Quote, backslash, control character và Unicode | Serializer tạo JSON parse được; không nối chuỗi thủ công. |
| JSON in HTML | Closing script sequence | Không phá HTML parser; ưu tiên endpoint JSON riêng. |
| Template | th:text so với th:utext | Text được escape; raw mode chỉ nhận sanitized HTML có kiểm soát. |
| Double encoding | Dữ liệu đã HTML-escape đi qua template | Test phát hiện entity literal; chỉ một lớp chịu trách nhiệm encode. |
| Regression | Nâng Spring, template engine hoặc encoder library | Context tests tiếp tục pass. |

Tạo integration test lấy response HTML thực tế rồi parse bằng browser automation hoặc HTML parser tương ứng. Kiểm tra DOM cuối: không có event handler hoặc element ngoài allowlist, attribute giữ nguyên ranh giới và link chỉ trỏ đến đích được phép. Với JSON, parse bằng JSON parser và kiểm tra schema/field allowlist.

## 14. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng HtmlUtils.htmlEscape cho mọi output | Sai context với JavaScript, CSS, URL và JSON. | Chọn encoder theo sink hoặc dùng framework API. |
| Dùng htmlUnescape như sanitizer | Có thể khôi phục markup nguy hiểm. | Dùng HTML sanitizer parser-based nếu cần rich HTML. |
| HTML-escape URL rồi cho phép mọi scheme | Có thể vẫn có javascript: hoặc đích không được phép. | Validate scheme/origin, encode component và attribute. |
| Dùng forUriComponent cho toàn bộ URL | Làm hỏng dấu phân cách cấu trúc hoặc semantics. | Dùng URI builder và encode từng component. |
| Dùng HTML encoder trong JavaScript string | JavaScript parser có quy tắc khác. | Dùng JS encoder đúng vị trí hoặc bỏ inline data. |
| Nối JSON thủ công | Quote/control character có thể làm JSON sai hoặc tạo injection. | Dùng Jackson/framework serializer. |
| Dùng sanitizer cho mọi string | Thay đổi dữ liệu và không bảo vệ sink khác. | Chỉ sanitize rich HTML; encode theo context còn lại. |
| Encode trong controller rồi template encode lần nữa | Double encoding và lỗi hiển thị. | Giữ raw model data; template chịu trách nhiệm. |
| Cho input tạo tag/attribute name | Có thể tạo event handler hoặc cấu trúc HTML tùy ý. | Cấu trúc markup do code kiểm soát. |
| Tin template auto-escape ở mọi mode | Raw/unescaped expression có thể bỏ qua bảo vệ. | Review mode và test output thực tế. |

## 15. Checklist thiết kế và review

1. Sink cuối cùng là HTML text, attribute, JavaScript, CSS, URL, JSON, log hay HTTP header?
2. Có thể dùng template/API tự encode hoặc tránh đưa dữ liệu vào executable context không?
3. Nếu dùng Spring HtmlUtils, dữ liệu có thực sự chỉ là HTML text đơn giản không?
4. Nếu dùng OWASP Java Encoder, method có khớp chính xác context không?
5. URL có được parse và validate scheme/host/origin trước khi encode component không?
6. JSON có dùng Jackson/framework serializer và response DTO allowlist không?
7. Rich HTML có sanitizer parser-based với allowlist và URL policy không?
8. Tag, attribute name, CSS property, selector và executable source có do ứng dụng kiểm soát không?
9. Dữ liệu có bị encode trước khi lưu hoặc encode hai lần qua controller/template không?
10. Có bước decode sau output encoding hoặc canonicalize sai tầng không?
11. Test có kiểm tra DOM/URL/JSON cuối cùng, không chỉ chuỗi encoder trả về không?
12. Dependency Spring, template engine và encoder library có được pin và cập nhật bảo mật không?

HtmlUtils phù hợp cho HTML escaping đơn giản, còn OWASP Java Encoder cung cấp API rõ context hơn cho HTML, JavaScript, CSS và URI component. Hãy chọn encoder theo parser sẽ đọc dữ liệu, validate semantics riêng cho URL/CSS/identifier, dùng JSON serializer cho JSON và sanitizer cho rich HTML. Ưu tiên template auto-escaping và safe DOM API, giữ dữ liệu raw trong domain layer, encode ngay tại sink và kiểm thử output thực tế để phát hiện sai context hoặc double encoding.
