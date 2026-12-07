# Phân tích XSS qua template, nội dung HTML và dữ liệu trả về

Trong ứng dụng Java/Spring, dữ liệu từ người dùng có thể được đưa vào trang Thymeleaf, JSP, nội dung HTML do controller tạo, hoặc JSON mà frontend tiếp tục hiển thị. Cùng một giá trị như tên khách hàng có thể vô hại khi đặt bằng `textContent`, nhưng trở thành nguy cơ **Cross-Site Scripting (XSS)** khi được diễn giải như HTML hoặc mã JavaScript. Vì thế, một cảnh báo SAST kiểu “dữ liệu từ request đi đến response” cần được đọc **theo đường dữ liệu và ngữ cảnh đầu ra**, chứ không chỉ dựa vào việc controller có nhận `@RequestParam` hay không.

Bài thuộc chương **SAST Java và Spring** của module **DEVSECOPS_SAST_DAST**. Nội dung kết nối việc đọc mã nguồn Java/Spring, nhận diện sink XSS trong template và response, xác minh cảnh báo bằng **Semgrep/CodeQL**, rồi bổ sung **DAST với OWASP ZAP** và kiểm thử trình duyệt trong môi trường được phép. Mục tiêu là phân biệt lỗ hổng thật với cảnh báo sai, đồng thời đưa những phép kiểm tra phù hợp vào CI/CD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **reflected XSS**, **stored XSS** và **DOM-based XSS** theo nguồn và điểm dữ liệu trở thành mã được trình duyệt xử lý.
2. Theo dõi dữ liệu từ `@RequestParam`, `@PathVariable`, `@RequestBody`, database hoặc dịch vụ ngoài qua Spring MVC `Model` tới **Thymeleaf/JSP** và response.
3. Giải thích vì sao `th:text`, `th:utext`, `<c:out>`, `ResponseEntity<String>` và `@RestController` có đặc tính an toàn **khác nhau tùy cách dùng**.
4. Phân biệt ngữ cảnh **HTML text, HTML attribute, URL, JavaScript, CSS** và chọn phương thức render/encode phù hợp.
5. Hiểu vì sao JSON được serialize đúng chưa đủ để kết luận frontend không có XSS nếu dữ liệu được đưa tới `innerHTML`.
6. Thiết kế rule/luồng phân tích SAST, xác minh source–sink–barrier, thực hiện kiểm thử dương tính/âm tính và đưa việc xác minh vào CI/CD.

## 2. Bản chất của XSS: dữ liệu bị hiểu thành mã ở điểm xuất

**XSS** là một lớp lỗ hổng xảy ra khi nội dung mà chủ thể không tin cậy điều khiển được trình duyệt xử lý trong **ngữ cảnh có khả năng thực thi mã**, thay vì chỉ là dữ liệu. Mục tiêu phân tích không chỉ là tìm chuỗi có ký tự `<` hoặc `>`: phải xác định **bộ phân tích HTML/JavaScript/DOM** sẽ xử lý nội dung cuối cùng ra sao.

Ví dụ, người dùng nhập một tên hiển thị chứa ký tự markup:

```text
Tên nhập vào: <b>Người dùng thử</b>
Mục tiêu nghiệp vụ: hiển thị nguyên văn như một chuỗi tên
```

Hai cách xử lý khác nhau:

```html
<!-- Hiển thị như văn bản, dấu < và > không tạo nút HTML mới. -->
<span>&lt;b&gt;Người dùng thử&lt;/b&gt;</span>

<!-- Hiển thị như markup, trình duyệt tạo phần tử b. -->
<span><b>Người dùng thử</b></span>
```

Thẻ `<b>` chỉ là ví dụ **không gây hại** để nhìn thấy sự khác biệt giữa *data* và *markup*. Trong lỗ hổng XSS thực tế, nội dung có thể tạo script, handler sự kiện hoặc các hành vi nguy hiểm khác khi được đưa đến sink không phù hợp. Việc thử payload xác nhận phải thực hiện trên môi trường **được phép**, có dữ liệu giả và không tác động người dùng thật.

### 2.1. Ba dạng XSS thường gặp

| Dạng | Đường đi điển hình | Ví dụ Java/Spring | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Reflected XSS** | HTTP input → response ngay trong request hiện tại | Controller nối `@RequestParam` vào `text/html` | Dữ liệu có được encode đúng ngữ cảnh trước khi trả HTML không? |
| **Stored XSS** | HTTP input → DB/queue → trang của người khác | Bình luận lưu DB, template dùng `th:utext` | Dữ liệu từ DB vẫn là input không tin cậy; có bị render thành HTML không? |
| **DOM-based XSS** | URL/API/storage → JavaScript trong browser → DOM sink | Frontend lấy JSON từ Spring API rồi dùng `innerHTML` | Dữ liệu tới `textContent` hay tới HTML parser? |

Đây là các cách phân loại về **đường đi và nơi phát sinh hành vi**. Một trường hợp stored XSS cũng có thể được kích hoạt qua DOM sink khi frontend lấy dữ liệu đã lưu từ API. Không nên xem ba tên gọi là những tập hoàn toàn tách biệt.

### 2.2. Vì sao chỉ kiểm tra “có đăng nhập” là chưa đủ?

Một ứng dụng Spring Security có thể xác thực người dùng thành công và kiểm tra đúng quyền truy cập một trang, nhưng vẫn đưa nội dung do người dùng hoặc đối tác gửi đến vào template bằng chế độ **không escape**. Authentication và authorization xử lý **ai được phép làm gì**; output encoding và việc dùng API DOM an toàn xử lý **trình duyệt hiểu dữ liệu như thế nào**.

CSRF protection, `HttpOnly` cookie, HTTPS, CORS và CSP có tác dụng ở các lớp khác nhau, nhưng **không thay thế** việc render dữ liệu đúng ngữ cảnh. CSP có thể giảm khả năng khai thác hoặc hậu quả của một số XSS, chứ không chứng minh template đã an toàn.

## 3. Đọc đường dữ liệu XSS trong ứng dụng Spring

Đối với SAST, hãy nối bốn thành phần: **source → propagation → sink → biện pháp xử lý phù hợp**.

### 3.1. Nguồn dữ liệu (sources)

Các nguồn thường cần xem xét trong Java/Spring:

- `@RequestParam`, `@PathVariable`, `@RequestHeader`, `@CookieValue` và `@RequestBody`;
- `HttpServletRequest.getParameter(...)`, header, cookie, nội dung upload;
- Dữ liệu đọc từ DB do người dùng có thể đã nhập trước đây, đặc biệt là tên, bình luận, địa chỉ, nội dung Markdown/rich text;
- Webhook, API đối tác, message queue, email, log, thông tin do hệ thống khác trả về;
- Các chuỗi trong URL, fragment, local storage hoặc JSON response khi đã tới frontend.

**Dữ liệu nằm trong DB không mặc định đáng tin.** Với stored XSS, DB chỉ là nơi lưu trung gian giữa source và sink. Ngay cả một giá trị có kiểu `String` hoặc đã được validate độ dài vẫn có thể chứa ký tự có ý nghĩa đặc biệt ở ngữ cảnh HTML.

### 3.2. Bước truyền dữ liệu (propagation)

Thông tin có thể di chuyển qua:

```text
@RequestParam String name
    └── controller -> service -> DTO -> Model.addAttribute(...)
                                   └── template -> HTML response

@RequestBody CommentRequest
    └── service -> repository.save(...)
                  ... một request khác ...
         repository.findById(...) -> Model -> template

GET /api/profile -> Jackson JSON -> frontend fetch()
                                  └── component.innerHTML = json.name
```

AST giúp nhận diện lời gọi và biểu thức; phân tích luồng dữ liệu liên hàm giúp nối các bước trong Java. Tuy nhiên, đường **Model → tên thuộc tính trong file template** và đường **JSON → JavaScript frontend** vượt qua ranh giới ngôn ngữ/tầng ứng dụng; không phải mọi rule SAST đều mô hình được đầy đủ.

### 3.3. Sink: dữ liệu được diễn giải ở đâu?

| Sink / vị trí | Hành vi | Câu hỏi rà soát |
| --- | --- | --- |
| Thymeleaf `th:text` | Đưa giá trị vào HTML text theo cơ chế escape | Giá trị được đặt đúng ngữ cảnh text không? |
| Thymeleaf `th:utext` | Render **unescaped text** như HTML | Có nhu cầu rich text và sanitizer HTML đáng tin không? |
| JSP `<%= value %>` | Chèn giá trị theo biểu thức JSP, **không tự HTML-escape** | Giá trị có không tin cậy và được encode đúng không? |
| JSP JSTL `<c:out>` | Mặc định escape các ký tự XML/HTML liên quan | Có ai tắt `escapeXml` hoặc chuyển sang script/URL context không? |
| `response.getWriter().write(...)` | Ghi chuỗi vào response body | `Content-Type` gì? Chuỗi có markup động không? |
| `ResponseEntity<String>` với `text/html` | Trả trực tiếp HTML body | Có nối input vào markup hoặc script không? |
| JavaScript `innerHTML` / `insertAdjacentHTML` | Browser parse chuỗi như HTML | Dữ liệu có qua HTML sanitizer phù hợp không? |
| JavaScript `textContent` | Đặt nội dung là văn bản | Có đường khác dùng cùng dữ liệu vào sink HTML nguy hiểm không? |

**Quan trọng:** `Model.addAttribute("name", name)` chưa phải là sink XSS. Chỉ khi kiểm tra template dùng thuộc tính `name` theo cách nào mới có đủ ngữ cảnh để đánh giá nguy cơ. Ngược lại, chỉ đọc file template cũng có thể bỏ sót nguồn dữ liệu không tin cậy được truyền qua controller/service.

## 4. Phân tích Thymeleaf: `th:text` và `th:utext`

Thymeleaf là một template engine thường dùng với Spring MVC. Sự khác nhau giữa **xuất giá trị đã escape** và **xuất HTML nguyên bản** là điểm quan trọng khi rà soát XSS.

### 4.1. Controller truyền dữ liệu đến view

Ví dụ Spring MVC:

```java
@Controller
public class GreetingController {

    @GetMapping("/greeting")
    public String greeting(@RequestParam String name, Model model) {
        model.addAttribute("displayName", name);
        return "greeting";
    }
}
```

Đường dữ liệu:

```mermaid
flowchart TD
    A[HTTP query: name] --> B[Spring @RequestParam]
    B --> C[Model.addAttribute displayName]
    C --> D[Thymeleaf xử lý greeting.html]
    D --> E{Template dùng giá trị thế nào?}
    E -->|th:text| F[Đầu ra văn bản được escape]
    E -->|th:utext| G[Đầu ra có thể được parse như HTML]
```

Đến bước `Model.addAttribute`, ta biết nguồn chưa tin cậy được đưa vào model. Chưa thể kết luận XSS nếu không xem **template tương ứng** và ngữ cảnh sử dụng.

### 4.2. Dùng `th:text` khi chỉ cần hiển thị chữ

```html
<!-- templates/greeting.html -->
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <p>Xin chào, <span th:text="${displayName}">Tên mẫu</span>!</p>
</body>
</html>
```

Với tên người dùng chứa `<b>Ví dụ</b>`, `th:text` đưa ký tự đặc biệt về biểu diễn an toàn cho ngữ cảnh văn bản HTML. Trình duyệt sẽ **hiển thị chữ** thay vì tạo thẻ do người dùng nhập. Đây là hành vi mong muốn khi trường chỉ là tên hiển thị.

SAST có thể tìm thấy source `name` đi đến `Model.addAttribute`, nhưng một mô hình đúng cần nhận ra `th:text` là cách đưa giá trị vào **text context** có escape, để tránh cảnh báo XSS chỉ vì có dữ liệu không tin cậy trên trang.

### 4.3. `th:utext` là điểm cần điều tra

```html
<!-- Không phù hợp nếu displayName là chuỗi tùy ý do client nhập. -->
<p>Xin chào, <span th:utext="${displayName}"></span>!</p>
```

`th:utext` xuất nội dung **không escape**. Nếu giá trị do người dùng điều khiển có markup, browser sẽ nhận markup ấy và có thể tạo các phần tử hoặc hành vi không mong muốn.

Điều đó **không** có nghĩa mọi `th:utext` chắc chắn là lỗ hổng: một trang có thể cần xuất rich text đã được làm sạch bằng chính sách HTML có kiểm chứng, hoặc một đoạn HTML hoàn toàn tĩnh, đáng tin. Kết luận phải dựa trên **nguồn dữ liệu, đường đi, sanitizer, cách dùng thực tế và cấu hình**.

### 4.4. Không chỉ nhìn vào tên thuộc tính

Thymeleaf có thể đặt giá trị vào attribute, URL hoặc JavaScript inline. Ví dụ:

```html
<!-- Thông điệp văn bản: tương ứng với HTML text. -->
<h2 th:text="${title}">Tiêu đề</h2>

<!-- Giá trị trong thuộc tính: cần xem chính sách của thuộc tính. -->
<input type="text" th:value="${title}">

<!-- URL: escaping thuộc tính không tự kiểm tra scheme hoặc đích. -->
<a th:href="${externalLink}">Tài liệu</a>
```

`th:value` đặt dữ liệu vào HTML attribute theo cơ chế xử lý template, nhưng không nên dùng những giá trị không tin cậy để tạo **tên thuộc tính xử lý sự kiện** hoặc đoạn mã trong JavaScript. Đối với `th:href`, việc escape ký tự của attribute **không chứng minh URL được phép**: cần parse và áp dụng allowlist giao thức, origin hoặc route theo chính sách ứng dụng. Một URL có giá trị cú pháp hợp lệ vẫn có thể trỏ tới nơi không mong muốn.

### 4.5. JavaScript inlining cần cơ chế dành riêng

Khi server phải đưa dữ liệu vào JavaScript được nhúng trong HTML, **HTML text escaping đơn thuần không đủ** vì parser HTML và parser JavaScript có các quy tắc khác nhau.

Thymeleaf hỗ trợ chế độ JavaScript inlining; ví dụ:

```html
<script th:inline="javascript">
  // Thymeleaf JavaScript inlining có cơ chế serialization/escaping
  // dành cho biểu thức được inlining trong script.
  const displayName = [[${displayName}]];
</script>
```

Đây là ví dụ **cú pháp inlining của Thymeleaf**, không phải chỉ dẫn để đặt dữ liệu vào mọi vị trí trong script. Phải kiểm tra cấu hình và phiên bản template engine, không biến giá trị thành **một phần mã JavaScript, tên hàm, tên thuộc tính hoặc biểu thức** được dựng bằng nối chuỗi. Với ứng dụng hiện đại, thường an toàn và dễ bảo trì hơn nếu dữ liệu được trả dưới dạng JSON rồi hiển thị bằng DOM API an toàn; khi bắt buộc có inline script, dùng cơ chế serialization theo **ngữ cảnh JavaScript trong HTML** do framework hỗ trợ.

## 5. JSP và các template engine khác: không mặc định mọi biểu thức đều escape

Ứng dụng Java cũ có thể dùng JSP, JSTL, FreeMarker hoặc hệ template riêng. **SAST cần đọc đúng engine và cấu hình thực tế**, không suy rằng mọi cú pháp `${...}` đều có cùng ý nghĩa.

### 5.1. JSP scriptlet/expression có thể đưa HTML thô ra response

Ví dụ cần rà soát:

```jsp
<h1>Xin chào <%= request.getParameter("name") %></h1>
```

Biểu thức JSP `<%= ... %>` ghi kết quả biểu thức vào response; nó **không tự HTML-escape** giá trị. Nếu giá trị đến từ request và được đưa vào HTML, cần đổi sang cơ chế escape đúng ngữ cảnh hoặc cách render an toàn.

Với JSTL, một trường hợp hiển thị văn bản:

```jsp
<%@ taglib uri="http://java.sun.com/jsp/jstl/core" prefix="c" %>
<h1>Xin chào <c:out value="${param.name}" /></h1>
```

`<c:out>` mặc định dùng XML escaping, phù hợp với nhiều trường hợp đưa dữ liệu vào **HTML text**. URI taglib phụ thuộc dòng Jakarta EE/JSTL và các thư viện trong ứng dụng; khi triển khai thật cần kiểm tra taglib tương ứng. Cũng phải xem có đoạn `escapeXml="false"` hoặc cơ chế in giá trị thô ở nơi khác không.

**Giới hạn:** XML/HTML escaping không thay thế kiểm tra URL scheme, CSS hay serialization cho JavaScript. Một file JSP không có scriptlet vẫn có thể có XSS nếu logic khác xuất nội dung không được xử lý đúng ngữ cảnh.

### 5.2. FreeMarker, Mustache và engine tùy chỉnh

Với FreeMarker, cơ chế auto-escaping liên quan đến **output format** và cấu hình template; với Mustache, nhiều implementation escape HTML theo mặc định cho biến thông thường nhưng cho phép một số cú pháp đưa HTML thô. Không nên suy từ cái tên engine rằng **mọi vị trí đều an toàn**.

Người rà soát SAST cần xác định:

1. Engine và phiên bản thực tế;
2. Có bật autoescape đúng output format hay không;
3. Có cách xuất “raw/unescaped” nào được dùng trong template không;
4. Giá trị nằm trong **text, attribute, URL, script** hay kiểu ngữ cảnh khác;
5. Có template fragment, helper hoặc macro nào thay đổi cơ chế escape không.

Một finding “giá trị không tin cậy đi vào template” **chưa đủ** để chứng minh XSS nếu template thực hiện escape đúng. Ngược lại, việc thấy autoescape ở một template không chứng minh các template khác hoặc đường trả HTML trực tiếp cũng được bảo vệ.

## 6. Controller trực tiếp trả HTML: một sink dễ bị bỏ sót

Không phải ứng dụng Spring nào cũng render qua Thymeleaf. Một controller có thể tự dựng chuỗi HTML và trả response, làm mất lớp escape mặc định của template engine.

### 6.1. Ví dụ reflected XSS qua `@ResponseBody`

```java
@RestController
public class PreviewController {

    @GetMapping(value = "/preview", produces = MediaType.TEXT_HTML_VALUE)
    public String preview(@RequestParam String title) {
        return "<h1>" + title + "</h1>";
    }
}
```

Đường dữ liệu ở đây khá trực tiếp:

```text
GET /preview?title=...
    ↓
@RequestParam title          [source]
    ↓
"<h1>" + title + "</h1>"    [nối vào HTML]
    ↓
@RestController String      [response body]
    ↓
Content-Type: text/html     [browser HTML parser]
```

Đoạn trên **không có bước escape** khi đặt `title` vào HTML text. Nếu endpoint được truy cập và trình duyệt xử lý response như HTML, đây là đường phản xạ đầu vào không tin cậy vào HTML và cần khắc phục.

### 6.2. Sửa bằng template escape đúng ngữ cảnh

Khi mục đích là trang HTML, ưu tiên view được quản lý:

```java
@Controller
public class PreviewController {

    @GetMapping("/preview")
    public String preview(@RequestParam String title, Model model) {
        model.addAttribute("title", title);
        return "preview";
    }
}
```

```html
<!-- templates/preview.html -->
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <h1 th:text="${title}">Tiêu đề</h1>
</body>
</html>
```

Nếu bắt buộc tạo HTML trực tiếp ở server, phải dùng **HTML text encoder đúng ngữ cảnh** cho phần nội dung text hoặc API tạo DOM/HTML có cơ chế escape. Spring cung cấp một số tiện ích HTML escaping như `HtmlUtils.htmlEscape`, nhưng chúng **không phải encoder tổng quát cho JavaScript, CSS, URL hay SQL**, và dùng thủ công dễ bỏ sót vị trí. Template autoescape thường dễ nhất quán hơn.

### 6.3. `ResponseEntity<String>` không tự bảo đảm an toàn

```java
@GetMapping(value = "/receipt", produces = MediaType.TEXT_HTML_VALUE)
public ResponseEntity<String> receipt(@RequestParam String customer) {
    String html = "<p>Khách hàng: " + customer + "</p>";
    return ResponseEntity.ok()
            .contentType(MediaType.TEXT_HTML)
            .body(html);
}
```

Không phải `ResponseEntity` là vấn đề; vấn đề là **chuỗi HTML động** được xây bằng dữ liệu không tin cậy mà không có cơ chế escape phù hợp. Khi đọc finding, cần kiểm tra `Content-Type` thực tế, converter, view resolver và các header, chứ không kết luận chỉ từ kiểu trả về `String`.

Các đường khác cũng cần xem: `HttpServletResponse.getWriter().write`, streaming response, mã HTML dựng trong `@ExceptionHandler`, email HTML, trang báo cáo, chức năng in hóa đơn và endpoint tải file có thể được browser diễn giải. Đường gửi email HTML cũng cần encoding hoặc sanitizer theo hợp đồng của trình đọc email, dù cách khai thác và môi trường khác trang web.

## 7. Trả JSON từ Spring: cần theo dõi tới frontend

Một API Spring có thể trả JSON được serialize bằng Jackson. Khi API thực sự trả `application/json` và giá trị chuỗi được đưa vào thuộc tính JSON, đây **không phải một HTML sink trực tiếp** chỉ vì chuỗi có `<` hoặc `>`.

### 7.1. Ví dụ DTO trả JSON

```java
public record ProfileResponse(String displayName) {}

@RestController
@RequestMapping("/api")
public class ProfileController {

    @GetMapping(value = "/profile", produces = MediaType.APPLICATION_JSON_VALUE)
    public ProfileResponse profile() {
        // Ví dụ: dữ liệu trong DB có thể do người dùng tự đặt trước đó.
        return new ProfileResponse("<b>Tên ví dụ</b>");
    }
}
```

Trong ứng dụng Spring Boot đã cấu hình JSON message converter, DTO trên được serialize thành JSON. Phần `displayName` là một chuỗi dữ liệu; không nên gọi một giá trị là “đã sạch XSS” chỉ vì JSON encoder đã serialize nó. Cần xem **client hiển thị chuỗi đó bằng API nào**.

### 7.2. Frontend có thể tạo DOM XSS từ JSON hợp lệ

```javascript
const response = await fetch('/api/profile');
const profile = await response.json();

// Sai khi chỉ muốn hiển thị tên như văn bản.
document.querySelector('#name').innerHTML = profile.displayName;

// Phù hợp hơn cho tên hiển thị.
document.querySelector('#name').textContent = profile.displayName;
```

`innerHTML` yêu cầu trình duyệt **parse một chuỗi thành HTML**. `textContent` đưa chuỗi vào text node. SAST chỉ nhìn Java controller có thể không thấy sink ở JavaScript; SAST chỉ nhìn JavaScript có thể thấy sink nhưng không biết dữ liệu trong DB xuất phát từ ai. Muốn đánh giá end-to-end, cần nối **API contract, serializer, JavaScript/TypeScript, template hoặc framework frontend**.

### 7.3. Các nhầm lẫn về JSON và Content-Type

| Nhận định | Đánh giá |
| --- | --- |
| “API trả JSON nên dữ liệu đã sạch XSS.” | Sai: khi client đưa chuỗi vào `innerHTML` hoặc sink khác, rủi ro vẫn có. |
| “Mọi chuỗi từ `@ResponseBody` là HTML.” | Sai: cần xem converter, `produces`, Accept/Content-Type và response thực tế. |
| “HTML escape dữ liệu rồi lưu DB để API trả về là đủ.” | Không bền vững: dữ liệu có thể bị double-encode, decode hoặc dùng ở ngữ cảnh khác. |
| “`JSON.stringify` luôn an toàn khi nhúng JSON vào `<script>`.” | Không đủ nếu tự nối vào script HTML mà thiếu serialization/escaping dành riêng cho ngữ cảnh nhúng. |
| “Có `X-Content-Type-Options: nosniff` là hết XSS.” | Không: header này giúp giảm một số rủi ro MIME sniffing, không sửa DOM sink hoặc HTML unescaped. |

**Nguyên tắc:** giữ dữ liệu đúng ngữ nghĩa nghiệp vụ khi lưu/truyền; áp dụng **đúng cách render hoặc output encoding ở đích sử dụng**. Nếu cần nhúng JSON vào một trang HTML được server render, dùng chức năng inlining/serialization phù hợp của framework, không tự ghép chuỗi vào JavaScript.

## 8. Stored XSS: dữ liệu trong database vẫn phải xét nguồn gốc

Giả sử ứng dụng cho khách hàng để lại bình luận:

```java
@PostMapping("/comments")
public String createComment(@RequestParam String body) {
    commentService.save(body);
    return "redirect:/comments";
}

@GetMapping("/comments")
public String comments(Model model) {
    model.addAttribute("comments", commentService.findRecent());
    return "comments";
}
```

Luồng lưu trữ:

```mermaid
flowchart TD
    A[Khách nhập comment] --> B[Spring @RequestParam body]
    B --> C[Service / repository]
    C --> D[(Database)]
    D --> E[Controller đọc comments]
    E --> F[Model.addAttribute]
    F --> G[Thymeleaf template]
    G --> H{th:text hay th:utext?}
    H -->|th:text| I[Hiển thị nội dung như text]
    H -->|th:utext| J[HTML thô: cần sanitizer đáng tin]
```

Template với nội dung bình luận **thuần văn bản**:

```html
<ul>
  <li th:each="comment : ${comments}"
      th:text="${comment.body}">
    Bình luận mẫu
  </li>
</ul>
```

Đây là hướng phù hợp khi muốn hiển thị nội dung người dùng như chữ. Một comment hợp lệ có dấu `<`, `>` hoặc `&` vẫn cần hiển thị đúng, chứ không phải bị xóa ký tự.

### 8.1. Nếu sản phẩm cần rich text thật sự

Nếu nghiệp vụ yêu cầu một số thẻ như `<p>`, `<strong>`, `<em>`, ứng dụng cần **HTML sanitizer được duy trì** với policy allowlist tag, attribute và URL theo mục đích.

Ví dụ khái niệm dùng **OWASP Java HTML Sanitizer**:

```java
import org.owasp.html.HtmlPolicyBuilder;
import org.owasp.html.PolicyFactory;

public final class CommentHtmlPolicy {
    // Cố ý chỉ cho phép vài tag định dạng, không cho phép script,
    // iframe, event handler hay thuộc tính/URL tùy ý.
    private static final PolicyFactory POLICY =
            new HtmlPolicyBuilder()
                    .allowElements("p", "strong", "em", "ul", "li")
                    .toFactory();

    public static String sanitize(String rawHtml) {
        return POLICY.sanitize(rawHtml);
    }
}
```

Đây là ví dụ **policy hẹp** dùng làm tư liệu giảng dạy, không phải khẳng định đã đánh giá đầy đủ mọi tag/attribute của ứng dụng thật. Với liên kết, hình ảnh, CSS hoặc HTML phức tạp, cần cấu hình và test chính sách URI protocol, attribute, style và cập nhật thư viện phù hợp.

Nếu đã có HTML fragment được xử lý đúng:

```java
model.addAttribute("safeCommentHtml",
        CommentHtmlPolicy.sanitize(comment.getBody()));
```

```html
<!-- Chỉ dùng với HTML đã được kiểm tra theo policy phù hợp. -->
<div th:utext="${safeCommentHtml}"></div>
```

Tuy vậy, tên `safeCommentHtml` **không tự là bằng chứng**. Người rà soát phải xác minh ai tạo giá trị, policy nào được áp dụng, phiên bản thư viện nào, có thay đổi/giải mã nào xảy ra sau sanitize hay không và HTML fragment có đúng ngữ cảnh chèn vào hay không. Với nội dung chỉ có chữ, **`th:text` thường là lựa chọn đơn giản và đáng tin hơn**.

### 8.2. Không nên tự “lọc XSS” bằng regex

Các cách như xóa riêng `<script>`, dấu ngoặc nhọn, chuỗi `onerror` hoặc chỉ kiểm tra `body.length()` không phải biện pháp tổng quát chống XSS. HTML có ngữ pháp phức tạp, nhiều vị trí diễn giải và những cách biểu diễn tương đương. Một quy tắc đơn giản có thể vừa **làm hỏng nội dung hợp lệ** vừa **bỏ sót đường nguy hiểm**.

Tương tự, `HtmlUtils.htmlEscape` thích hợp khi cần HTML escaping cho text/attribute theo trường hợp hỗ trợ, **không phải sanitizer rich text**: nếu muốn cho phép một phần markup và loại phần nguy hiểm, cần xử lý theo cú pháp HTML bằng công cụ phù hợp.

## 9. Đúng ngữ cảnh đầu ra quan trọng hơn “escape một lần”

Các vị trí khác nhau trong một trang có quy tắc diễn giải khác nhau:

| Ngữ cảnh | Ví dụ | Cách phòng vệ ưu tiên | Điều không đủ |
| --- | --- | --- | --- |
| **HTML text** | `<p>${name}</p>` | `th:text`, HTML text autoescape, DOM `textContent` | `trim()`, kiểm tra độ dài |
| **HTML attribute** | `value="..."` | Attribute encoding/DOM API, luôn sử dụng cú pháp thuộc tính đúng | Chỉ encode mỗi dấu `<` |
| **URL trong attribute** | `href="..."`, `src="..."` | Kiểm tra URL scheme/origin/path và encode thuộc tính đúng | Chỉ `HtmlUtils.htmlEscape` hoặc `encodeURIComponent` |
| **Inline JavaScript** | `<script>const x = ...</script>` | Serialization/inlining an toàn đúng ngữ cảnh, ưu tiên tách dữ liệu khỏi code | Nối chuỗi với HTML text escaping |
| **CSS/style** | Giá trị CSS trong attribute hoặc stylesheet | Giới hạn giá trị theo allowlist, tránh cho phép CSS tùy ý | HTML encode chung cho mọi CSS |
| **Rich HTML** | Bình luận cho phép tag | HTML sanitizer có policy được kiểm thử; render đúng vùng cho phép | Regex xóa một vài tag |
| **JSON response** | `application/json` | JSON serialization và dùng API DOM an toàn ở client | Coi JSON là chứng nhận dữ liệu không thể gây XSS |

### 9.1. Không mã hóa đầu vào một lần cho tất cả sink

Giả sử tên doanh nghiệp là `A & B`. Nếu lưu luôn vào DB thành `A &amp; B` để “chống XSS”, API JSON, email văn bản, PDF hoặc ứng dụng khác có thể hiển thị sai; khi template autoescape thêm lần nữa, người dùng có thể nhìn thấy `&amp;amp;`.

Hướng bền vững hơn: lưu dữ liệu theo hợp đồng nghiệp vụ, kiểm tra kiểu/độ dài, áp dụng chính sách rich text nếu thật sự cần, rồi **encode/render đúng tại sink**. Khi ứng dụng đã có dữ liệu legacy được HTML-encoded sẵn, việc chuyển đổi cần kế hoạch tránh decode sai rồi đưa vào HTML raw.

### 9.2. Cẩn thận khi đưa dữ liệu vào URL

Một template có thể escape attribute đúng mà vẫn tạo liên kết tới một URL không được phép. Ví dụ, nếu chỉ cho phép liên kết tới tài liệu nội bộ, hãy định nghĩa rõ một tập route hoặc sử dụng URL parser kết hợp allowlist. Không đánh đồng **URL encoding** với **URL validation**.

Nếu frontend lấy URL từ API rồi gán cho `anchor.href`, cần kiểm tra scheme/origin trước khi gán. Với link được tạo từ ID tài liệu, thường an toàn hơn nếu server ánh xạ **ID hợp lệ → đường dẫn nội bộ đáng tin**, thay vì cho phép người dùng nhập tùy ý cả URL đích.

### 9.3. Các cơ chế bổ trợ không thay thế encode

**Content Security Policy (CSP)** có thể hạn chế nguồn thực thi script và giúp giảm tác động của một số XSS. **Trusted Types**, ở những trình duyệt và kiến trúc có hỗ trợ, có thể giúp quản lý luồng dữ liệu vào các DOM sink nguy hiểm. **HttpOnly** hạn chế JavaScript đọc một số cookie. **SameSite/CSRF protection** giúp giải quyết các dạng rủi ro khác. Tất cả đều hữu ích như **phòng vệ nhiều lớp**, nhưng không biện minh cho việc trả HTML raw với dữ liệu không tin cậy.

## 10. Phân tích kết quả SAST qua các tầng Java và template

Một quy tắc SAST muốn tìm XSS trong Spring phải xác định được:

1. **Source:** tham số request, nội dung user-generated trong DB, API đối tác hay nguồn khác;
2. **Propagation:** giá trị đi qua biến, helper, service, DTO, `Model`, template model và serializer thế nào;
3. **Sink:** có thực sự bị xử lý như HTML/JavaScript/DOM hay chỉ được gửi dưới dạng JSON/text;
4. **Barrier:** template autoescape, HTML sanitizer theo policy, DOM text API hoặc serializer phù hợp;
5. **Runtime context:** response content type, cấu hình template, endpoint có thể được truy cập và frontend sử dụng dữ liệu.

### 10.1. Semgrep: một quy tắc Java theo luồng dữ liệu ở Servlet

Ví dụ **quy tắc taint mang tính học tập** tìm nguồn `getParameter(...)` tới đối số của `getWriter().write(...)`:

```yaml
rules:
  - id: demo.java.servlet-response-write
    languages: [java]
    mode: taint
    severity: WARNING
    message: "Rà soát giá trị HTTP input được ghi trực tiếp vào response."
    pattern-sources:
      - pattern: $REQUEST.getParameter(...)
    pattern-sinks:
      - patterns:
          - pattern: $RESPONSE.getWriter().write($VALUE)
          - focus-metavariable: $VALUE
```

Ví dụ mã mà rule này hướng tới:

```java
void render(HttpServletRequest request, HttpServletResponse response)
        throws IOException {
    String name = request.getParameter("name");
    response.setContentType("text/html;charset=UTF-8");
    response.getWriter().write("<p>" + name + "</p>");
}
```

**Giới hạn quan trọng của rule minh họa:**

- Rule dựa vào hình dạng lời gọi và giả định nguồn/sink; nó **không tự xác nhận Content-Type** hay cách dữ liệu được encode trong mọi đường đi.
- Nếu response là `text/plain`, một cảnh báo “XSS đã khai thác” có thể không đúng với bối cảnh đó.
- Có thể bỏ sót `print(...)`, `ResponseEntity<String>`, `Model → th:utext` hoặc frontend DOM sink vì các đường này không khớp mẫu sink đã khai báo.
- Các lần gán, wrapper, lời gọi liên hàm hoặc library có thể được mô hình khác nhau tùy engine, ngôn ngữ và chế độ Semgrep.
- Không nên coi bất kỳ hàm tên `sanitize` là barrier toàn cục: phải xác minh bảo vệ **đúng HTML context** và nơi giá trị được sử dụng.

Ví dụ, khi lưu rule trong `.semgrep/xss-java.yml` của một repo thực hành, cách chạy có thể là:

```bash
semgrep scan --config .semgrep/xss-java.yml src/main/java
```

Lệnh không được thực thi trong bài này. Quy tắc cần **được test bằng ca dương tính/âm tính** với phiên bản Semgrep được dự án chọn trước khi đưa vào quality gate. Một rule nguồn–đích đơn giản là công cụ chỉ dẫn review, không phải máy chứng minh XSS ở mọi trường hợp.

### 10.2. Quét template cần nhận diện các vị trí xuất thô

Ngoài mã Java, cần rà soát template có những dấu hiệu như:

| Dấu hiệu | Câu hỏi cần đặt | Có đủ để kết luận XSS không? |
| --- | --- | --- |
| `th:utext="${...}"` | Giá trị được lấy từ đâu? Có sanitizer HTML phù hợp không? | **Chưa**, là điểm cần điều tra |
| `th:text="${...}"` | Giá trị nằm ở HTML text hay bị xử lý lại ở nơi khác? | Thường là cơ chế phù hợp cho text, không phải kết luận toàn trang |
| JSP `<%= ... %>` | Dữ liệu có không tin cậy? Có HTML escaping ở trước không? | **Chưa**, phải xem nguồn và ngữ cảnh |
| JSP `<c:out escapeXml="false">` | Vì sao tắt escaping? Nội dung có đáng tin không? | **Chưa**, nhưng tăng mức ưu tiên rà soát |
| Template inline JS / raw serialization | Dữ liệu có được encode riêng cho JS-in-HTML không? | **Chưa**, tùy engine và cách inlining |
| Raw HTML response trong controller | Có nối chuỗi từ request/DB vào HTML không? | Cần xem Content-Type và encode đúng ngữ cảnh |

Trong CI, quét chỉ `src/main/java` có thể **bỏ sót** `src/main/resources/templates`, trang JSP hoặc mã JavaScript dưới `static`. Nếu công cụ hiện tại không phân tích template hoặc liên kết Java→template, cần ghi nhận **khoảng trống bao phủ** và bổ sung kiểm tra cấu trúc/template hoặc review thủ công, thay vì báo “không có XSS”.

### 10.3. CodeQL: đường dữ liệu Java và giới hạn ở ranh giới template

CodeQL dùng extractor và cơ sở dữ liệu phân tích theo ngôn ngữ, cho phép truy vấn AST và quan hệ luồng dữ liệu. Với Java, các truy vấn taint có thể theo dõi dữ liệu từ request qua helper/service tới API phản hồi nhạy cảm nếu **source/sink model** phù hợp.

Ví dụ mô hình truy vấn, **không phải cú pháp QL có thể chạy nguyên văn**:

```text
Source = Spring @RequestParam hoặc HttpServletRequest.getParameter
        (và dữ liệu người dùng đọc từ repository nếu mô hình có nguồn đó)
Propagation = gán biến, gọi hàm, trả về, tạo DTO, Model.addAttribute
Sink = Servlet response writer khi output là HTML
       hoặc template raw output / JavaScript DOM sink
Barrier = cách render/escaping/sanitizer đúng ngữ cảnh
Report = source → ... → sink + điều kiện và điểm chưa mô hình
```

Không mặc định một thư viện CodeQL Java hiện có **đã liên kết hoàn hảo** tất cả `Model.addAttribute` với `th:utext` trong file Thymeleaf, JSP runtime, hoặc mã JavaScript frontend. Khả năng hỗ trợ phụ thuộc truy vấn, thư viện, template engine, dependency và mức trích xuất. Một phân tích Java thành công nhưng **thiếu template** vẫn có thể tạo false negative cho XSS ở view.

Ví dụ lệnh CLI tham khảo cho dự án Maven có wrapper:

```bash
# Tại root một dự án Java/Spring, sau khi chuẩn bị CodeQL CLI.
codeql database create codeql-java-db \
  --language=java-kotlin \
  --command="./mvnw -q -DskipTests compile"

# Chạy query pack Java phù hợp đã được cài trong CodeQL bundle.
codeql database analyze codeql-java-db codeql/java-queries \
  --format=sarif-latest --output=codeql-java.sarif
```

Đây là **lệnh tham khảo**, cần điều chỉnh build, phiên bản CodeQL, query pack, hệ điều hành và modules theo dự án. Một số môi trường trích xuất Java theo cách không yêu cầu command build, nhưng vẫn phải xác minh **database có đủ source cần kiểm tra**. Nếu extraction/build lỗi, trạng thái đúng là **analysis incomplete**, không phải “0 lỗ hổng”.

### 10.4. Bảng chọn kỹ thuật theo đường XSS

| Tình huống | Semgrep/SAST cấu trúc | CodeQL/data flow | DAST hoặc test bổ sung |
| --- | --- | --- | --- |
| Servlet ghi `getParameter` vào HTML writer | Có thể tìm lời gọi trực tiếp và một số đường taint | Có thể truy nguồn→writer theo model Java | Xác minh response Content-Type và nội dung trong staging |
| Controller truyền model đến `th:utext` | Có thể tìm template raw sink; cần liên hệ nguồn | Có thể tìm luồng Java đến model, nhưng template boundary có thể thiếu | Render view thực tế và kiểm tra dữ liệu có markup |
| JSP dùng expression thô | Dễ nhận diện cú pháp JSP theo công cụ hỗ trợ | Phụ thuộc mức mô hình JSP | Kiểm tra response thực tế và view |
| Stored XSS từ DB | Chỉ thấy khi model dữ liệu từ DB và sink phù hợp | Có thể cần taint model/source bổ sung | Dùng fixture bình luận giả, đọc lại bằng vai trò khác |
| API JSON rồi frontend dùng `innerHTML` | Cần quét cả JavaScript và Java/template | Phân tích Java có thể không nối tới DOM client | Test browser và API với dữ liệu không tin cậy |
| URL không được kiểm soát trong `href` | Tìm sink attribute và URL source | Có thể cần mô hình URL/validation riêng | Kiểm tra route/scheme/origin với input giả có kiểm soát |

## 11. Đọc finding đúng cách: phân biệt sai sót thật với cảnh báo sai

Kết quả SAST cần được xử lý như **giả thuyết có bằng chứng kỹ thuật**, không phải kết luận mặc định. Với một finding “Potential XSS” trên Spring, nên kiểm tra lần lượt:

1. **Xác định vị trí:** route, controller, template, response header, frontend component, commit và bản triển khai.
2. **Xác định source:** dữ liệu do người dùng/đối tác điều khiển, hay literal cố định? Dữ liệu DB được nhập từ ai và vào lúc nào?
3. **Theo dõi propagation:** biến nào, DTO nào, model key nào, template nào, field JSON nào?
4. **Đọc sink thực tế:** `th:text` hay `th:utext`? HTML text hay inline script? `textContent` hay `innerHTML`?
5. **Xác minh biện pháp bảo vệ:** template autoescape, sanitizer HTML được duy trì, serializer đúng ngữ cảnh, URL allowlist, CSP defense-in-depth.
6. **Đối chiếu môi trường:** endpoint được triển khai không? Response thực sự có Content-Type gì? Template nào được chọn?
7. **Kiểm thử đối chứng trong staging:** giá trị có markup hiển thị như text hay bị parse thành node? Với stored XSS, người xem khác có gặp nội dung đó không?
8. **Ghi trạng thái:** confirmed / needs review / false positive / not tested / risk accepted; nêu bằng chứng và phần còn thiếu.

### 11.1. Cảnh báo sai vì dữ liệu đã được escape đúng

```java
model.addAttribute("name", requestName);
```

```html
<span th:text="${name}"></span>
```

Nếu rule báo XSS chỉ vì `requestName` xuất hiện trong `Model`, nhưng template xuất văn bản bằng `th:text`, cảnh báo về **HTML text XSS tại vị trí này** có thể là false positive. Tuy nhiên vẫn cần chắc chắn không có vị trí khác cùng dùng biến đó bằng `th:utext` hoặc inline script nguy hiểm.

### 11.2. Cảnh báo sai vì response thực sự là JSON

```java
@GetMapping(value = "/api/name", produces = MediaType.APPLICATION_JSON_VALUE)
public Map<String, String> name(@RequestParam String value) {
    return Map.of("name", value);
}
```

Nếu controller và Jackson thực sự serialize thành JSON, rule chỉ thấy `@RequestParam → response` rồi khẳng định server HTML XSS có thể quá rộng. **Nhưng** khi một frontend lấy JSON này rồi đưa `name` vào `innerHTML`, nguy cơ xuất hiện ở phía client. Không nên chốt “không XSS trong toàn hệ thống” chỉ dựa trên response JSON.

### 11.3. Bỏ sót vì dữ liệu qua DB hoặc service

```java
@GetMapping("/reviews")
public String reviews(Model model) {
    model.addAttribute("reviews", reviewService.loadAll());
    return "reviews";
}
```

Nếu template dùng `th:utext` với `review.body`, XSS vẫn có thể tồn tại dù trong controller **không có `@RequestParam`**. Dữ liệu đã được người dùng nhập ở một request khác và lưu qua DB. Một rule chỉ coi parameter của request hiện tại là source có thể bỏ sót stored XSS.

### 11.4. Thấy sanitizer nhưng chưa thể đóng finding

```java
String cleaned = customSanitize(userContent);
model.addAttribute("html", cleaned);
```

```html
<div th:utext="${html}"></div>
```

Tên hàm `customSanitize` **không chứng minh** có HTML sanitizer đúng chuẩn. Cần xem implementation, policy, version, URL/attribute allowlist và phép biến đổi sau đó. Một hàm chỉ thay `<script>` bằng chuỗi rỗng không phải rào chắn đủ tin cậy. Khi thiếu bằng chứng, phân loại **needs review**, không tùy tiện đánh dấu false positive.

### 11.5. Đừng nhầm mức rủi ro với tính đúng của finding

Một trường `adminNote` chỉ nhân viên quản trị mới xem được có thể giảm phạm vi ảnh hưởng so với bình luận công khai. Tuy nhiên, nếu dữ liệu không tin cậy vẫn bị chèn vào HTML không escape và có người xem có quyền, đường XSS không tự biến thành false positive. Hãy phân biệt **điểm yếu**, **điều kiện khai thác**, **tác động** và **mức ưu tiên sửa**.

## 12. Kiểm thử có kiểm soát bằng Spring MVC, trình duyệt và ZAP

### 12.1. Test mức server: bảo đảm Thymeleaf escape ký tự HTML

Ví dụ kiểm thử với **Spring Boot Test + MockMvc + Thymeleaf** (giả định đã có `GreetingController` và template `greeting.html` như ở mục 4):

```java
@SpringBootTest
@AutoConfigureMockMvc
class GreetingHtmlTest {

    @Autowired
    MockMvc mvc;

    @Test
    void nameIsRenderedAsText() throws Exception {
        mvc.perform(get("/greeting")
                .param("name", "<b>Ví dụ</b>"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    containsString("&lt;b&gt;Ví dụ&lt;/b&gt;")));
    }
}
```

Các import JUnit, MockMvc và Hamcrest được lược bớt để tập trung vào ý tưởng; dự án cần dependency test và ứng dụng có thể khởi động trong test context. Test xác nhận **HTML response đã escape chuỗi mẫu tại vị trí đó**, nhưng không thay thế test browser cho các sink động ở phía client.

### 12.2. Test mức API/DOM: quan sát điều trình duyệt thực sự tạo ra

Đối với frontend tải JSON từ Spring, test nên xác minh:

- Request API thành công bằng tài khoản test có quyền;
- Chuỗi chứa ký tự có nghĩa với HTML vẫn được hiển thị như chữ;
- Không phát sinh node HTML bất ngờ do dữ liệu người dùng;
- Không có đoạn script hoặc handler sự kiện không thuộc giao diện được thực thi;
- Các đường UI khác dùng cùng dữ liệu cũng áp dụng cách render phù hợp.

Một test chỉ kiểm tra HTTP `200` hoặc JSON hợp lệ **không chứng minh** DOM sink an toàn. Với stored XSS, cần dữ liệu giả được tạo bởi **tài khoản A** và sau đó xem bằng **tài khoản B** có quyền đọc trang liên quan, để xác nhận nội dung có đi qua đường lưu trữ hay không.

### 12.3. ZAP DAST bổ sung điều gì?

OWASP ZAP quan sát và gửi HTTP request đến **ứng dụng đã chạy** theo scope được cấu hình. Nó có thể giúp phát hiện các hành vi XSS trong những đường mà scanner khám phá và kích hoạt, cùng các vấn đề cấu hình/header liên quan.

Tuy vậy:

- **Passive scan** chủ yếu phân tích lưu lượng quan sát; không tự gửi toàn bộ biến thể input để chứng minh mọi XSS.
- **Active scan** gửi request thử nghiệm và có thể ảnh hưởng trạng thái; chỉ dùng trong lab/staging có quyền và giới hạn phù hợp.
- Một scanner không biết rõ đăng nhập, trạng thái đa bước, đường SPA hay nguồn dữ liệu DB có thể **không tới được sink cần kiểm tra**.
- Với DOM XSS, có thể cần browser-capable tooling và kiểm thử frontend có kịch bản; không nên coi “ZAP không có alert” là bằng chứng mọi DOM sink an toàn.

### 12.4. Ma trận kiểm thử nên có

| Test ID | Đường cần kiểm tra | Dữ liệu / tài khoản thử | Kỳ vọng |
| --- | --- | --- | --- |
| `XSS-01` | Spring `@RequestParam → th:text` | Chuỗi có `<b>` và `&` | Được hiển thị như text, không tạo tag |
| `XSS-02` | Spring `@RequestParam → th:utext` | Dữ liệu không tin cậy | Không xuất HTML raw nếu không có sanitizer phù hợp |
| `XSS-03` | JSP raw expression | Chuỗi chứa ký tự đặc biệt | Không tạo markup từ dữ liệu chưa escape |
| `XSS-04` | Controller trả `text/html` | Tiêu đề có ký tự HTML | Response escape đúng tại vị trí text |
| `XSS-05` | API JSON → client text node | Tên hiển thị có markup text | API trả JSON đúng và frontend dùng API DOM an toàn |
| `XSS-06` | API JSON → client HTML sink | Dữ liệu giống XSS-05 | Không dùng `innerHTML` với nguồn không tin cậy khi chỉ cần text |
| `XSS-07` | Stored comment | A tạo, B xem trong staging | B thấy nội dung đúng mục đích, không chạy mã người dùng |
| `XSS-08` | Rich text allowlist | Tag hợp lệ và tag/attribute bị cấm | HTML cho phép giữ đúng, phần bị cấm được xử lý |
| `XSS-09` | URL/link trong template | URL hợp lệ và URL ngoài chính sách | Chỉ scheme/origin/path được duyệt xuất hiện |
| `XSS-10` | Template inline JavaScript | Dữ liệu có ký tự quote, dấu đặc biệt | Serializer/inlining phù hợp, không làm đổi cú pháp script |
| `ENV-01` | Ranh giới DAST | Kiểm tra URL, phiên, dữ liệu giả | ZAP chỉ quét môi trường được phép và báo đúng độ bao phủ |

## 13. Đưa kiểm tra XSS vào CI/CD

Một pipeline hữu ích nên có **ba lớp bằng chứng**: SAST tìm đường mã đáng ngờ, test ứng dụng xác nhận đầu ra theo hợp đồng và DAST kiểm chứng hành vi ở môi trường chạy phù hợp.

```mermaid
flowchart TD
    PR[Pull request / commit] --> STATIC[SAST: Semgrep / CodeQL]
    PR --> TEST[JUnit / MockMvc / template tests]
    STATIC --> CHECK{Phân tích đủ phạm vi?}
    CHECK -->|Không| FAIL[Analysis incomplete - sửa cấu hình]
    CHECK -->|Có| TRIAGE[Đánh giá finding mới]
    TEST --> TRIAGE
    TRIAGE --> BUILD[Build cùng commit]
    BUILD --> STAGING[Staging: dữ liệu giả, quyền kiểm thử]
    STAGING --> ZAP[ZAP / browser tests theo scope]
    ZAP --> REVIEW[Phân loại và xác minh tác động]
    REVIEW --> FIX[Fix và hồi quy]
```

### 13.1. Lựa chọn phạm vi quét

Tối thiểu cần quyết định rõ ứng dụng nằm ở đâu:

```text
src/main/java/                   # Controllers, services, DTOs, response builders
src/main/resources/templates/    # Thymeleaf, FreeMarker hoặc template khác
src/main/webapp/                 # JSP nếu dự án dùng kiến trúc này
src/main/resources/static/       # JavaScript/TypeScript đã quản lý nguồn
frontend/                        # Ứng dụng SPA nếu là repo đa dự án
```

Đường dẫn chỉ là **ví dụ cấu trúc phổ biến**, không phải mặc định đúng cho mọi dự án. Không quét được file template thì không thể kết luận đã kiểm tra mọi sink template. Nếu JavaScript được build từ TypeScript, cần quét nguồn tương ứng và bảo đảm artifact deploy đến từ commit đã kiểm tra. Mã sinh tự động hoặc dependencies nên được quản lý phạm vi/kiểm tra riêng, không mặc định “loại bỏ toàn bộ frontend khỏi SAST”.

### 13.2. Chia các phép kiểm tra theo giá trị

| Bước | Kiểm tra | Thất bại cần phân biệt |
| --- | --- | --- |
| **Máy phát triển** | Semgrep rule tìm raw output, Java response writer; unit test escape/render | Finding thực hay rule quá rộng? |
| **PR CI** | Semgrep Java/JS và template checks; CodeQL Java data flow | Parser/extractor lỗi, template bỏ sót, finding chưa được xác minh |
| **PR CI** | MockMvc/test integration của view/response và validation URL | Response có escape nhưng một template khác dùng raw output |
| **Staging được phép** | ZAP trong scope, browser/API tests cho stored/DOM XSS | Scanner không vào được trang hoặc test thiếu fixture |
| **Trước phát hành** | Review finding, kiểm tra CSP/header qua đúng proxy, test hồi quy | Lỗ hổng xác nhận nhưng chưa sửa, hoặc kết luận dựa trên phạm vi thiếu |

Không nên bật tùy chọn “bỏ qua mọi lỗi” chỉ để pipeline xanh: một bước phân tích không hoàn tất phải được ghi là **analysis incomplete**. Chỉ nên chặn merge theo chính sách có căn cứ, chẳng hạn lỗ hổng XSS nghiêm trọng đã xác nhận, test template an toàn thất bại, hoặc thiếu bao phủ ở thành phần bắt buộc.

### 13.3. Lưu bằng chứng tìm thấy

```text
Finding ID / rule ID:
Commit / file Java / template / frontend file:
Engine version / ruleset / query pack:
Source và khả năng chủ thể điều khiển:
Propagation: controller -> service -> Model/JSON -> sink:
Output context: HTML text / attribute / JS / URL / DOM:
Escaping / sanitizer / policy / phiên bản:
Response Content-Type / runtime route / browser behavior:
Evidence: code path, test output, HTTP response đã che dữ liệu:
Classification: confirmed | needs review | false positive | not tested
Owner / fix / regression test / retest:
Scope limitations: template hoặc client code nào chưa kiểm tra:
```

Một finding có **hai lớp bằng chứng** đáng phân biệt: “mô hình SAST tìm ra đường source→sink” và “ứng dụng đang triển khai có hành vi nguy hiểm”. Không có bằng chứng runtime **không có nghĩa** finding tĩnh chắc chắn sai; ngược lại, một kết quả runtime ở môi trường cấu hình khác production cần ghi rõ giới hạn.

## 14. Bài tập thực hành: rà XSS cho ứng dụng quản lý bình luận

Một ứng dụng Spring Boot dùng Thymeleaf để render trang chi tiết bài viết, lưu bình luận vào PostgreSQL và có endpoint JSON cho SPA. Hãy đánh giá bốn đoạn mã sau.

### 14.1. Trường hợp A: view xuất text

```java
@GetMapping("/post/{id}")
public String post(@PathVariable Long id, Model model) {
    model.addAttribute("post", service.findPost(id));
    return "post";
}
```

```html
<h1 th:text="${post.title}">Tiêu đề</h1>
```

**Câu hỏi:** chỉ vì `post.title` từng đến từ người dùng, có thể khẳng định đoạn này đang bị XSS không?

**Đáp án:** không. Với HTML text, `th:text` là cơ chế escape phù hợp. Vẫn cần xem các đường khác dùng `post.title`, nhưng một cảnh báo chỉ phát sinh vì `Model.addAttribute` và giá trị trong DB chưa đủ để kết luận XSS ở vị trí này.

### 14.2. Trường hợp B: view xuất raw HTML

```html
<div class="comment" th:utext="${comment.body}"></div>
```

**Câu hỏi:** cần xác minh gì?

**Đáp án:** ai có thể tạo/sửa `comment.body`, dữ liệu đi qua DB/service thế nào, sản phẩm cần plain text hay rich text, có HTML sanitizer được đánh giá theo allowlist và policy URL/attribute hay không. Nếu `body` không tin cậy và không có cơ chế bảo vệ phù hợp, đây là điểm ưu tiên sửa; với bình luận thuần văn bản, dùng `th:text`.

### 14.3. Trường hợp C: response là JSON

```java
@GetMapping(value = "/api/comments/{id}",
            produces = MediaType.APPLICATION_JSON_VALUE)
public CommentDto comment(@PathVariable Long id) {
    return service.loadDto(id);
}
```

```javascript
const data = await (await fetch('/api/comments/123')).json();
document.querySelector('#comment').innerHTML = data.body;
```

**Câu hỏi:** lớp nào nên được sửa trước?

**Đáp án:** đối với mục tiêu hiển thị plain text, frontend phải tránh `innerHTML` và dùng `textContent` hoặc framework render text an toàn. Jackson serialize JSON đúng không tự làm chuỗi trong `data.body` an toàn cho HTML. Nếu cần rich text, phải có chính sách sanitizer tương ứng và test end-to-end.

### 14.4. Trường hợp D: controller trả HTML trực tiếp

```java
@GetMapping(value = "/banner", produces = MediaType.TEXT_HTML_VALUE)
@ResponseBody
public String banner(@RequestParam String message) {
    return "<div class=\"banner\">" + message + "</div>";
}
```

**Câu hỏi:** cảnh báo có đủ cơ sở ở tầng mã nguồn chưa, và nên sửa thế nào?

**Đáp án:** có đường dữ liệu trực tiếp từ request vào HTML text không escape. Ưu tiên view/template escape thích hợp; nếu không dùng template, dùng encoder HTML text đúng vị trí, tránh nối raw markup. Sau sửa, dùng MockMvc kiểm tra ký tự đặc biệt được hiển thị dưới dạng dữ liệu, rồi kiểm tra runtime trên staging nếu cần.

### 14.5. Đề bài tự kiểm tra về phương pháp

Hãy thiết kế một bộ test SAST cho bốn trường hợp trên, với **ca dương tính** (raw HTML có nguồn không tin cậy) và **ca âm tính** (render text hoặc JSON chỉ được dùng bằng `textContent`). Nêu rõ rule nào chỉ nhìn được Java, rule nào cần đọc template, và phần nào phải kiểm chứng với browser. Khi phát hiện false positive, hãy ghi **vì sao cơ chế escape phù hợp ở sink**, không chỉ viết “hàm này có tên safe”.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Có `@RequestParam` và `Model.addAttribute` là XSS.” | Cần xem template sử dụng giá trị ở **ngữ cảnh nào**, có escape đúng không. |
| “`th:text` và `th:utext` tương đương.” | `th:text` dành cho text được escape; `th:utext` xuất HTML thô cần bảo vệ riêng. |
| “Mọi `String` trả từ Spring là HTML.” | Kiểm tra `@Controller`/`@ResponseBody`, converter, `Content-Type` và view. |
| “JSON response không thể gây XSS.” | JSON chỉ là một định dạng truyền dữ liệu; DOM sink ở client có thể tạo XSS. |
| “Dữ liệu từ database là đáng tin.” | Stored input vẫn có thể do người dùng hoặc đối tác điều khiển. |
| “Dùng `HtmlUtils.htmlEscape` là an toàn cho URL và script.” | HTML escaping không tự đúng cho mọi HTML attribute, URL, JS, CSS hay JSON-in-script. |
| “Có sanitizer là không cần xem thêm.” | Cần biết thư viện, policy, config, phiên bản và sink tương ứng. |
| “Bật CSP rồi có thể dùng `th:utext` tùy ý.” | CSP chỉ là phòng vệ nhiều lớp, không thay thế xử lý dữ liệu tại sink. |
| “Semgrep/CodeQL không báo là toàn bộ template an toàn.” | Phải kiểm tra parser/extractor, template coverage và JavaScript/DOM client code. |
| “ZAP không phát hiện XSS là chắc chắn không có XSS.” | DAST phụ thuộc URL, phiên, trạng thái, loại scan và kịch bản khám phá. |

## 16. Checklist trước khi chấp nhận kết quả quét XSS

- [ ] Đã xác định source: `@RequestParam`, `@RequestBody`, DB, webhook hoặc API ngoài?
- [ ] Đã theo đúng đường source → service → model/template hoặc response/JSON → DOM sink?
- [ ] Đã kiểm tra **mọi template liên quan**, kể cả JSP, Thymeleaf, fragment, email HTML và view lỗi?
- [ ] Với Thymeleaf, đã phân biệt `th:text` và `th:utext`, cũng như các vị trí attribute/URL/inline JavaScript?
- [ ] Có đường trả `text/html` bằng `@ResponseBody`, `ResponseEntity<String>` hoặc writer trực tiếp chưa được encode?
- [ ] Với REST API, đã kiểm tra **JSON serializer** và **cách frontend hiển thị**, không chỉ mã Java?
- [ ] Stored content có thể do người dùng không tin cậy nhập từ request trước hoặc dịch vụ ngoài không?
- [ ] Nếu cần rich HTML, có sanitizer đáng tin với allowlist đã kiểm thử và dependency được cập nhật không?
- [ ] Biện pháp escape có đúng ngữ cảnh **HTML text, attribute, URL, JavaScript, CSS** không?
- [ ] CSP, HttpOnly và security header được xem là phòng vệ bổ trợ, không phải lý do bỏ qua encode?
- [ ] Semgrep/CodeQL đã quét đúng commit, source, template, frontend và báo rõ phần không phân tích được chưa?
- [ ] Finding có evidence source, sink, phiên bản, đường dữ liệu, test dương/âm và phân loại đúng không?
- [ ] Đã có kiểm thử MockMvc, browser/DOM hoặc ZAP trên môi trường được phép với dữ liệu giả khi cần?
- [ ] Sau khi sửa có test hồi quy và quét xác nhận, tránh suppression rộng hoặc kết luận dựa chỉ vào HTTP 200?

**Ghi nhớ:** XSS không nằm ở việc dữ liệu có dấu `<` hay không, mà ở **lúc dữ liệu không tin cậy được đưa vào ngữ cảnh để trình duyệt diễn giải thành markup hoặc mã**. Với Java/Spring, hãy theo dấu dữ liệu từ controller qua model/DB/JSON đến **Thymeleaf, JSP, HTML response hoặc DOM sink**; chọn escape/sanitizer đúng ngữ cảnh thay vì “làm sạch chung”. Semgrep và CodeQL giúp phát hiện đường mã đáng ngờ, còn kiểm thử Spring MVC, trình duyệt và ZAP bổ sung bằng chứng runtime. Đây là cách giảm cả cảnh báo sai lẫn XSS bị bỏ sót khi đưa SAST/DAST vào CI/CD.
