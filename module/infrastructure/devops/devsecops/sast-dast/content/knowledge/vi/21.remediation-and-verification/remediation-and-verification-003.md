# Kiểm tra đầu vào và mã hóa đầu ra đúng ngữ cảnh

Một lỗi bảo mật thường tồn tại không phải vì ứng dụng **không kiểm tra gì**, mà vì kiểm tra **sai ranh giới**. Ví dụ: frontend giới hạn một ô nhập tối đa 80 ký tự nhưng API vẫn nhận 8.000 ký tự; backend chỉ xóa dấu `<` rồi hiển thị dữ liệu trong JavaScript string; hoặc một template tự escape HTML text đúng nhưng đưa cùng giá trị vào thuộc tính `href` mà không kiểm tra URL scheme. Khi đó, có thể xuất hiện XSS, phá vỡ cấu trúc trang, chuyển hướng ngoài ý muốn, lỗi truy vấn hoặc rò dữ liệu.

Bài **“Kiểm tra đầu vào và mã hóa đầu ra đúng ngữ cảnh”** thuộc chương **Khắc phục và xác minh** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là **sửa nguyên nhân gốc và chứng minh bản sửa có hiệu lực**, không dừng ở việc một scanner hết báo lỗi. Ta kết hợp đọc mã nguồn bằng **Semgrep/CodeQL (SAST)** với kiểm tra ứng dụng đang chạy bằng **OWASP ZAP và browser/API tests (DAST)**; đối chiếu các cảnh báo sai và đưa regression tests vào CI/CD.

**Kết thúc bài, bạn có thể:**

- Xác định nguồn dữ liệu không tin cậy, hợp đồng đầu vào và từng điểm xuất dữ liệu vào HTML, JavaScript, JSON, URL, CSS hoặc DOM.
- Phân biệt **validation**, **canonicalization**, **output encoding**, **sanitization** và **tham số hóa truy vấn**; biết lớp nào giải quyết vấn đề nào.
- Viết quy tắc validation server-side theo kiểu dữ liệu, kích thước, enum, cấu trúc và bất biến nghiệp vụ; không phụ thuộc giao diện.
- Chọn cách xử lý đúng cho HTML text, HTML attribute, JS/script, URL attribute, JSON API, CSS và DOM sink.
- Sửa ví dụ Java/Spring, Thymeleaf và JavaScript bằng API phù hợp; tránh escape nhiều lần hoặc giải mã sai.
- Kiểm thử bằng marker **vô hại** ở phản hồi và DOM; xác minh cả ca ALLOW/DENY, response và side effect khi liên quan.
- Đọc kết quả Semgrep/CodeQL/ZAP, phân biệt finding đã xác minh với warning heuristic và đánh giá regression/CI quality gates.

> **Phạm vi an toàn:** Ví dụ dùng dữ liệu giả và môi trường staging/ứng dụng demo được cấp phép. Không thử mã thực thi, trích xuất session, làm thay đổi tài khoản người thật hoặc gửi payload tới ứng dụng ngoài phạm vi. Các marker cấu trúc chỉ dùng để kiểm tra **dữ liệu có bị parse thành HTML/attribute hay không**, không thực thi JavaScript.

## 1. Hai ranh giới cần bảo vệ: đi vào và đi ra

Dữ liệu có thể vào qua query, JSON body, form, path, header, cookie, file upload, webhook, message queue hoặc một kết quả từ dịch vụ khác. Dù “đến từ service nội bộ”, dữ liệu vẫn có thể do một người dùng điều khiển ở bước trước.

Một đường đi đơn giản:

```mermaid
flowchart LR
    A["Input HTTP / API / Queue"] --> B["Parse + canonicalize theo hợp đồng"]
    B --> C["Validate type, size, format, domain rules"]
    C --> D["Business logic + authorization"]
    D --> E["Persistence / DTO"]
    E --> F{"Output context"}
    F -->|HTML text| G["HTML text encoding"]
    F -->|HTML attribute| H["Quoted attribute encoding"]
    F -->|JavaScript / inline script| I["Tránh nhúng; serialize đúng"]
    F -->|URL| J["Validate scheme/origin + attribute encode"]
    F -->|JSON API| K["JSON serializer + media type"]
    F -->|DOM| L["textContent / safe APIs"]
    G --> M["Browser"]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
```

**Validation** quyết định dữ liệu có **hợp lệ với nghiệp vụ và schema** hay không. **Output encoding** quyết định dữ liệu đã hợp lệ được biểu diễn thành **text/data** thay vì cú pháp nguy hiểm trong một ngữ cảnh xuất cụ thể.

Cả hai đều cần thiết, nhưng **không thay thế lẫn nhau**.

### Ví dụ minh họa

Một ứng dụng tìm kiếm hỗ trợ từ khóa `<summer>`. Đối với chức năng text search, dấu `<` có thể là ký tự hợp lệ. Validation không nên tự xóa nó chỉ để chống XSS; khi hiển thị:

```html
<p>Kết quả cho: &lt;summer&gt;</p>
```

Browser hiển thị nguyên văn `<summer>`. Nếu cùng dữ liệu được dùng trong URL hoặc script, phải chọn biện pháp riêng cho ngữ cảnh ấy.

Ngược lại, trường `quantity` yêu cầu số nguyên từ 1 đến 10. HTML encoding không thể sửa lỗi một JSON chứa `quantity=-100`. Validation phải từ chối giá trị trước khi ghi database.

## 2. Phân biệt năm khái niệm thường bị trộn lẫn

| Cơ chế | Mục tiêu | Ví dụ | Không giải quyết |
|---|---|---|---|
| **Parsing** | Chuyển bytes thành cấu trúc đúng format | JSON parser, multipart parser | Tính hợp lệ nghiệp vụ |
| **Canonicalization / normalization** | Đưa các biểu diễn tương đương về dạng được quy định | Unicode NFC khi có yêu cầu, chuẩn hóa path đã được thống nhất | Tự động loại mã độc |
| **Input validation** | Chỉ cho phép giá trị phù hợp schema và business rules | `quantity` là integer 1–10 | XSS ở output sink |
| **Output encoding** | Biểu diễn dữ liệu đúng theo context của nơi nhận | `<` → `&lt;` trong HTML text | SQLi trong câu truy vấn |
| **Sanitization** | Giảm/bỏ cấu trúc không được phép khi cần nhận markup | Allowlist HTML rich text đã được review | Mọi ngữ cảnh sau khi dữ liệu bị tái sử dụng |

Ngoài ra, **parameterization** là cơ chế cốt lõi để phân biệt dữ liệu và cú pháp SQL trong truy vấn. Không gọi HTML escaping là biện pháp chống SQL injection.

### Vì sao “sanitize tất cả input” không phải thiết kế tốt?

Một hàm `sanitize(input)` có thể thay thế một số ký tự rồi được dùng cho mọi mục đích. Nhưng:

- HTML text có cú pháp khác HTML attribute.
- HTML attribute chứa `href` còn cần kiểm soát scheme/đích.
- JavaScript string khác HTML source bao quanh `<script>`.
- CSS có grammar riêng; mã hóa HTML không khiến giá trị CSS tùy ý trở nên an toàn.
- SQL parameter binding khác với HTML/URL escaping.
- Một chuỗi đi vào XML/CSV/Markdown hoặc shell command lại có rủi ro riêng.

**Quy tắc:** Dữ liệu nội bộ nên giữ ở dạng **dữ liệu**; validation tại ranh giới phù hợp, encoding **ngay tại sink** theo cú pháp được parser tiếp theo sử dụng. Với rich HTML cần sanitizer được thiết kế riêng, không phải regex tự viết.

## 3. Lập inventory source, schema, transformations và sink

Trước khi sửa, cần xác định những chỗ dữ liệu đi qua.

| Source | Ví dụ | Validation cần xem | Sink cần xem |
|---|---|---|---|
| Query | `GET /search?q=...` | Độ dài, Unicode, contract filter | HTML heading, input value, client JS |
| Path ID | `/orders/{id}` | Cú pháp ID, object tồn tại, authorization | Repository lookup, URL, logging |
| JSON body | `POST /comments` | Kiểu, kích thước, nested schema | Database, JSON output, HTML comments |
| Form/multipart | Upload metadata | Tên/size/type, file rules | Download headers, file path, DOM preview |
| HTTP header | `Referer`, `X-Forwarded-*` | Trust boundary, allowlist | Redirects, logs, origin calculation |
| Cookie/session | Locale, display settings | Validated identity vs client control | HTML/nav, feature flags |
| API/webhook/queue | Data from another system | Schema, signature/source và business constraints | Browser, email, downstream APIs |
| Database | User-provided content persisted earlier | Provenance không tự đáng tin | Templates, search/export, DOM |
| Browser URL | `location.search`/`hash` | Client-side parsing, safe URL policy | `innerHTML`, `textContent`, navigation |

Một sơ đồ source-to-sink có ích khi đánh giá finding:

```text
GET /search?q=<input>
  -> Spring @RequestParam String q
  -> SearchService.validateQuery(q)
  -> Model.addAttribute("query", q)
  -> templates/search.html: th:text / th:utext
  -> HTTP Content-Type: text/html
  -> browser HTML parser
```

**Dừng ở `Model.addAttribute` chưa đủ để kết luận XSS.** Cần biết template dùng cơ chế escaping nào và trình duyệt nhận dữ liệu trong context nào.

### Đặt câu hỏi theo từng ranh giới

- Dữ liệu do ai kiểm soát? Có phải từ request/cookie hay từ nguồn có chữ ký đã kiểm tra?
- Có bước decode/normalize nào trước validation? Có giải mã lặp lại không?
- Có validation khác nhau giữa frontend, API gateway và backend?
- Controller bind vào DTO cho phép field nào? Có mass assignment không?
- Dữ liệu có đi đến một sink khác ngoài nơi scanner chỉ ra?
- Có nhánh lỗi, SSR/SPA, locale và async rendering cần kiểm tra?
- Một bản sửa ở template này có áp dụng cho export, email HTML và PDF không?

## 4. Thiết kế hợp đồng validation theo rủi ro và nghiệp vụ

Một quy tắc đầu vào tốt phải **có thể kiểm thử** và được owner nghiệp vụ chấp thuận.

| Field | Contract giả định | Valid | Invalid có chủ đích |
|---|---|---|---|
| `quantity` | Integer 1–10 | `3` | `0`, `11`, `"3"` nếu JSON schema chỉ nhận integer |
| `currency` | Enum `VND`, `USD` theo catalog | `VND` | `"XXX"` |
| `displayKey` | ASCII alnum, underscore, dash; 1–40 ký tự | `team_01` | khoảng trắng, quá dài |
| `commentText` | Unicode text 1–1.000 code points theo policy | `Xin chào <3` | rỗng, quá dài |
| `email` | Định dạng email và business restrictions | `test@example.invalid` | sai định dạng |
| `orderId` | UUID hoặc opaque ID hợp lệ theo contract | Một UUID từ fixture | ID rỗng, sai cú pháp |
| `sortField` | Allowlist `createdAt`, `total` | `createdAt` | tên cột do user tự đặt |
| `returnUrl` | Internal path hoặc origin allowlist | `/account` | URL ngoài phạm vi/active scheme |

Các con số là **chính sách ví dụ**. Trong một sản phẩm thật, phải xác định độ dài theo **byte, Unicode code point hay grapheme cluster** và đảm bảo frontend/backend dùng cùng đơn vị nếu điều này quan trọng.

### Các lớp validation

1. **Syntactic/schema validation:** content type, JSON parse, field required, type, length, nesting, enum.
2. **Semantic/business validation:** ngày bắt đầu trước ngày kết thúc, số lượng trong hạn mức, trạng thái được chuyển.
3. **Relationship validation:** foreign keys, tenant, owner, object tồn tại.
4. **Authorization:** caller có quyền trên object/action/field. Đây là quyết định **khác** với input validation.
5. **Resource limits:** kích thước request, độ sâu JSON, tổng số phần tử, timeout, số file và mức tải.
6. **Output invariant:** response chỉ chứa field được phép, đúng context và Content-Type.

**Đừng dùng frontend validation làm bảo vệ chính.** Client có thể bỏ JavaScript, sửa body hoặc gọi API trực tiếp. Frontend validation giúp UX; backend validation là ranh giới kiểm soát.

### Allowlist hay denylist?

Với field có tập giá trị hữu hạn như `sortField`, allowlist là lựa chọn chính xác. Với trường văn bản tự do, việc cấm các ký tự `<`, `>`, dấu nháy hoặc tiếng Việt thường **làm hỏng nghiệp vụ mà không bảo đảm an toàn**. Hãy giới hạn độ dài/loại dữ liệu và encode ở điểm xuất.

Không chấp nhận một input chỉ vì “không chứa `script`”: XSS và các lỗi khác có nhiều cú pháp, nhiều ngữ cảnh và cách biểu diễn; lọc tên tag bằng substring không tạo ranh giới an toàn.

## 5. Canonicalization: thống nhất cách hiểu trước khi quyết định

Một chuỗi có thể có nhiều dạng tương đương: URL percent encoding, JSON escape, Unicode normalization hoặc các dạng path khác nhau. Nếu gateway validate **raw path** còn origin route theo **decoded path**, hai bên có thể ra quyết định khác.

### Quy tắc phòng thủ

- Xác định **định dạng canonical** theo loại dữ liệu và chuẩn của thành phần nhận.
- Decode đúng số lần theo hợp đồng; không “decode đến khi không còn ký tự `%`”.
- Reject encoding bất thường, byte/Unicode không hợp lệ và representation mơ hồ khi không có nghĩa nghiệp vụ.
- Không normalize tùy tiện dữ liệu như password, digital signature hoặc opaque token; điều đó có thể phá xác thực.
- Validate **effective path/route** mà backend thực sự xử lý; không dựa vào một biểu diễn khác ở proxy.
- Tránh cho proxy và app dùng parser có semantics trái nhau khi áp dụng routing/auth/cache policies.

### Ví dụ Unicode

Tên hiển thị tiếng Việt có thể có dạng composed hoặc decomposed. Nếu sản phẩm cần so sánh/khử trùng lặp tên, có thể chuẩn hóa **NFC** theo policy đã chọn; nhưng không tự áp dụng NFC cho mọi dữ liệu, nhất là credential hoặc chữ ký. **Normalization không phải output encoding**: sau NFC, chuỗi vẫn cần được encode đúng context khi hiển thị.

### Không dùng canonicalization để thay URL validation

Một `returnUrl` phải tuân thủ allowlist origin hoặc relative path. Normalize URL rồi chấp nhận mọi scheme/host không ngăn open redirect hay các scheme chủ động. Cần kiểm tra **scheme, origin và cách URL được sử dụng**.

## 6. Validation Java/Spring ở ranh giới HTTP

Ví dụ dịch vụ nhận comment. Nghiệp vụ cho phép chữ tiếng Việt, dấu câu và ký tự `<`/`>` trong **văn bản thuần**; giới hạn độ dài và bắt buộc mã sản phẩm hợp lệ.

### DTO dùng Bean Validation

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import jakarta.validation.constraints.Positive;

public record CreateCommentRequest(
    @NotNull @Positive Long productId,
    @NotBlank @Size(max = 1000) String text
) {}
```

Trong Java/Spring, `@Valid` trên `@RequestBody` thường kích hoạt validation khi tích hợp Bean Validation provider và cấu hình cần thiết có mặt:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/comments")
class CommentController {
    private final CommentService service;

    CommentController(CommentService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    CommentResponse create(
        @Valid @RequestBody CreateCommentRequest request,
        AuthenticatedActor actor
    ) {
        // actor phải được resolve từ security context đáng tin.
        return service.create(request.productId(), request.text(), actor);
    }
}
```

**Mã là ví dụ định hướng**, không phải một class tự chạy được: `CommentService`, `CommentResponse` và `AuthenticatedActor` do dự án cung cấp. Thực tế cần cấu hình resolve actor từ session/JWT đã xác minh; **không bind actor từ request body để cấp quyền**.

### Những điều validation annotation chưa đảm bảo

- Product tồn tại và caller có quyền comment?
- Product và caller cùng tenant?
- Comment đã được moderation theo chính sách?
- Database có giới hạn tương thích với Unicode/character count?
- File/JSON body có kích thước và nesting hợp lý?
- Response JSON/HTML có lộ field nội bộ hoặc render sai context?
- Có đường lưu comment nào không qua controller hoặc không chạy validation?
- Có batch import, admin API, webhook hay queue consumer viết dữ liệu theo một đường khác?

Với `text`, `@NotBlank` và `@Size` là kiểm soát cấu trúc/độ dài, **không loại XSS ở template render sau đó**. Hệ thống có thể lưu text nguyên bản rồi encode ở điểm xuất. Nếu nghiệp vụ cho phép rich HTML, phải có sanitizer riêng theo mục 11.

### Schema trên API và database

Trong API, cân nhắc `additionalProperties: false` hoặc field allowlist của DTO để từ chối/bỏ qua các field client không được phép, tùy hợp đồng. Đồng bộ OpenAPI/JSON Schema với validation trong service; đừng để schema bên gateway nhận kiểu A nhưng backend parse kiểu B mà không có quy tắc rõ.

**DTO là phòng thủ tốt hơn bind trực tiếp entity JPA**, vì nó tránh vô tình nhận `isAdmin`, `ownerId`, `tenantId` hoặc các trường đặc quyền không có trong hợp đồng.

## 7. Trả lỗi validation mà không phản chiếu dữ liệu nguy hiểm

Một API từ chối input sai cần thông báo hữu ích nhưng không được đưa lại raw input vào HTML/JS/error page không an toàn.

Ví dụ response JSON đã giảm dữ liệu:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json; charset=utf-8
X-Content-Type-Options: nosniff

{
  "type": "https://example.invalid/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "errors": [
    {"field": "text", "code": "TOO_LONG"}
  ],
  "requestId": "test-request-001"
}
```

Đây là **hợp đồng ví dụ**, không phải bắt buộc mọi API trả chính xác `400`. Một số API trả `422` hoặc mô hình lỗi khác. Điều cần giữ là **không echo raw input/credential** trong `detail`, stack trace, `message` hoặc HTML error template khi không có lý do chính đáng.

### Thứ cần kiểm tra ở error handler

- Không serialize toàn bộ rejected request body vào response.
- Không chép bearer token/cookie hoặc API key vào log.
- Mã lỗi ổn định cho client; không cần trả raw regex hoặc database exception.
- Nếu có hiển thị lại giá trị trong form, output encoding đúng context.
- Không trả trang HTML login/exception với `200` khiến DAST hiểu nhầm validation đã đạt.
- Không leak dữ liệu tenant khác trong thông báo “ID không tồn tại”.
- Có correlation ID để truy vết mà không phải lưu toàn bộ request.

## 8. HTML text node: dữ liệu không được thành markup

Một đoạn HTML hiển thị:

```html
<p>Kết quả tìm kiếm: USER_INPUT</p>
```

Nếu dữ liệu được ghép thẳng vào HTML source, trình duyệt có thể parse nó thành phần tử. Đối với **vùng chỉ hiển thị văn bản**, dùng HTML text encoding do template engine/framework cung cấp.

Ví dụ Thymeleaf:

```html
<!-- Thymeleaf: nội dung được escape theo HTML text context. -->
<p>Kết quả:
  <span data-testid="search-query" th:text="${query}">
    Từ khóa
  </span>
</p>
```

`th:text` xử lý giá trị model thành **văn bản HTML đã được escape**, trong khi `th:utext` có thể xuất **markup không được escape**. Với đoạn trên, biểu thức Thymeleaf `${query}` lấy giá trị `query` trong model và hiển thị như text; phải bảo đảm template engine được cấu hình và dùng đúng ngữ cảnh.

**Dạng cần review:**

```html
<!-- Chỉ phù hợp nếu được phép dùng rich HTML và có sanitizer đáng tin. -->
<div th:utext="${query}"></div>
```

Một cảnh báo về `th:utext` chưa tự chứng minh có XSS: dữ liệu có thể là HTML tĩnh từ server hoặc đã qua sanitizer phù hợp. Phải truy source và xem output runtime.

### Marker vô hại để kiểm tra

```text
<em data-security-probe="1">TEST_ONLY_MARKER_001</em>
```

Trong vùng chỉ hiển thị text:

- Text người dùng thấy phải là chuỗi nguyên văn có `<em>`, không phải chữ in nghiêng do thẻ mới.
- DOM **không** có element `em[data-security-probe="1"]` được tạo từ marker.
- HTTP response có thể biểu diễn dấu `<` bằng `&lt;`; không phụ thuộc một dạng entity duy nhất khi test.

Nếu element mới xuất hiện, đó là bằng chứng **HTML injection** ở vùng text-only; chưa mặc định là bằng chứng JavaScript execution. Cần sửa output encoding và đánh giá đường có thể tạo hành vi chủ động theo phạm vi được cho phép.

## 9. HTML attribute: quote và escape không phải tùy chọn

Một input search được phản chiếu vào `value`:

```html
<input name="q" value="USER_INPUT">
```

Ở đây, dấu quote không được phép trở thành cú pháp kết thúc attribute. Dùng **attribute được quote** và template engine xử lý escaping. Với Thymeleaf:

```html
<input
  data-testid="search-input"
  name="q"
  type="search"
  th:value="${query}"
>
```

Chỉ cho input làm **giá trị của thuộc tính dữ liệu vô hại**. Không cho input xác định **tên tag, tên thuộc tính, `on*` event handler hoặc toàn bộ chuỗi HTML**.

Marker cấu trúc không thực thi:

```text
" data-security-probe="attr-001
```

Expected: toàn bộ marker nằm trong DOM `value`, **không tạo attribute** `data-security-probe` mới. Nếu attr mới xuất hiện, quote/attribute boundary đã bị phá.

### Các thuộc tính có semantics đặc biệt

| Attribute | Cần chú ý ngoài HTML encoding |
|---|---|
| `value`, `title` | Quote + encoding đúng context |
| `href`, `src`, `action` | URL scheme/origin validation trước khi attribute encoding |
| `onclick`, `onerror` | Là JavaScript context; **không nhúng input vào handler code** |
| `style` | Là CSS context; tránh chèn arbitrary CSS |
| `srcdoc` | Chứa HTML document; không xử lý như URL/text đơn giản |
| `data-*` | Có thể là text nhưng JS sau đó có thể đọc và đưa vào sink nguy hiểm |

**Không có một hàm escape HTML chung đủ cho mọi attribute.** Ví dụ `href` đã quote/escape đúng vẫn nguy hiểm nếu nhận một URL scheme chủ động không được phép.

## 10. JavaScript và DOM: tránh chuyển dữ liệu thành code/HTML

Nhúng input vào inline script như:

```html
<script>
  const userQuery = "USER_INPUT_INTERPOLATED_HERE";
</script>
```

tạo **hai lớp cú pháp**: HTML parser xử lý `<script>`, rồi JavaScript parser xử lý string. Một phép `replaceAll("'", "\\'")` không thể coi là đủ cho mọi trường hợp. Nếu input chứa chuỗi kết thúc script theo quy tắc HTML, JS string escaping một mình cũng không giải quyết hoàn toàn.

**Cách ưu tiên:** Không nhúng dữ liệu user vào inline JavaScript. Trả JSON bằng serializer chuẩn, nhận ở client và gắn DOM bằng API chỉ tạo văn bản:

```javascript
async function showSearchSummary() {
  const response = await fetch("/api/search-summary", {
    credentials: "same-origin"
  });
  if (!response.ok) throw new Error("Search summary unavailable");

  const data = await response.json();
  const target = document.querySelector("#search-summary");
  if (!target) throw new Error("Missing target");

  target.textContent = String(data.query ?? "");
}
```

`textContent` xử lý string như text, không parse HTML.

### Những DOM sink cần rà soát

| API | Ý nghĩa | Hướng sửa |
|---|---|---|
| `textContent` | Gắn văn bản | Ưu tiên cho text do user nhập |
| `createTextNode` | Tạo text node | Dựng DOM có cấu trúc rõ |
| `innerHTML`, `outerHTML` | Parse string thành HTML | Tránh dùng input thô; rich HTML cần sanitizer |
| `insertAdjacentHTML` | Chèn markup bằng parser | Tránh với input không tin cậy |
| `document.write` | Ghi HTML source | Không dùng cho dữ liệu ngoài |
| `eval`, `new Function` | Thực thi string như JS | Không đưa dữ liệu ngoài vào |
| `setTimeout("...")` | String được parse thành code | Dùng callback function |
| `setAttribute("title", text)` | Đặt data attribute | Phù hợp nếu attribute không thực thi |
| `setAttribute("on...", value)` | Event handler semantics | Không dùng input cho handler |
| `location.href`, `window.open` | Điều hướng | Validate URL/origin trước |

Một thư viện component có auto-escaping thường an toàn cho **text interpolation** nhưng vẫn có cơ chế raw HTML/bypass escape. Phải hiểu các escape hatches mà codebase sử dụng, không chỉ tên framework.

### DAST không thể chỉ đọc response thô

Với SPA, dữ liệu có thể nằm trong `window.location.search`, không được server phản chiếu trong HTML response, rồi script client đưa vào `innerHTML`. Cần xem **DOM sau render** và đường đi runtime, không kết luận “không có XSS” chỉ vì string không xuất hiện trong response bytes.

## 11. JSON, URL, CSS và rich HTML: ngữ cảnh khác, chính sách khác

### 11.1. JSON response

Khi API trả JSON, dùng serializer chuẩn, chính xác `Content-Type: application/json` và `X-Content-Type-Options: nosniff` theo chính sách.

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"query":"<em>TEST_ONLY_MARKER_001</em>"}
```

Một JSON string chứa `<` **không tự tạo XSS**. Nếu client parse JSON rồi gắn `innerHTML`, lỗi nằm ở **DOM sink**. Cũng không nên nối string thủ công để dựng JSON hoặc nhúng JSON thẳng vào `<script>` mà không xét thêm HTML parser. Ưu tiên endpoint JSON riêng và client dùng `textContent`.

### 11.2. URL và các thuộc tính điều hướng

Một URL có thể đúng cú pháp nhưng không được phép theo nghiệp vụ. Cần:

1. Xác định chỉ cho **relative internal path** hay cho một danh sách HTTPS origins cụ thể.
2. Parse bằng URL parser, kiểm tra `protocol`, `origin` và redirect/host theo policy.
3. Không chấp nhận scheme khác vì đã HTML-escape; **URL validation là bước độc lập**.
4. Đưa URL được chấp thuận vào thuộc tính `href` có quote bằng DOM API/template encoding.

Ví dụ browser-side validation cho link chỉ nội bộ:

```javascript
function safeInternalLink(candidate, baseOrigin) {
  const url = new URL(candidate, baseOrigin);
  if (url.protocol !== "https:" || url.origin !== baseOrigin) {
    throw new Error("Destination not allowed");
  }
  return url;
}

const allowedOrigin = window.location.origin;
const link = document.querySelector("#details-link");
const target = safeInternalLink("/orders/test-only", allowedOrigin);
link.href = target.toString();
```

**Giới hạn:** Ví dụ giả định origin hiện tại dùng HTTPS, và điều kiện chỉ cho same-origin. Nếu app phục vụ qua HTTP ở test local hoặc cần allowlist nhiều origins, phải thay hợp đồng. Cần kiểm tra redirects ở server và không dùng dữ liệu do client kiểm soát làm nguồn quyết định quyền. Một link mở tab mới có thể cần `rel="noopener noreferrer"`; đó là phòng thủ bổ sung, không thay URL validation.

### 11.3. CSS context

Nếu nghiệp vụ chỉ cho chọn màu nền, dùng allowlist các tên màu/giá trị được duyệt, hoặc gán CSS property bằng API với kiểu dữ liệu được kiểm soát. Không cho user viết **raw CSS rules** rồi đặt vào `style` hoặc `<style>`. HTML escaping không bảo vệ grammar của CSS.

```javascript
const allowedThemes = new Set(["light", "dark", "contrast"]);
function applyTheme(value) {
  if (!allowedThemes.has(value)) {
    throw new Error("Invalid theme");
  }
  document.documentElement.dataset.theme = value;
}
```

Theme CSS nên được định nghĩa trước trong stylesheet. Đừng biến input thành tên property, URL trong CSS hoặc raw selector tùy ý.

### 11.4. Rich HTML cần sanitization có chính sách

Nếu nghiệp vụ cho phép bài viết dùng `<strong>`, `<em>` hoặc một số link, encoding toàn bộ thành text sẽ **không đáp ứng mục tiêu định dạng**. Khi đó:

- Xác định allowlist tag/attribute/scheme được phép.
- Dùng sanitizer được duy trì, phù hợp HTML parser/browser, không tự viết regex loại `<script>`.
- Xử lý `href`/`src` với URL policy; loại event-handler attributes và nội dung chủ động ngoài chính sách.
- Rà soát SVG/MathML, iframe và namespaces khi sanitizer có hỗ trợ.
- Không sanitize rồi tiếp tục nối raw HTML khiến dữ liệu quay lại ngữ cảnh nguy hiểm.
- Viết regression fixtures cho **markup hợp lệ được giữ** và **markup ngoài allowlist bị loại**.

**Không lấy phép thử `<em>` tạo được element làm bằng chứng XSS nếu field được thiết kế để render rich HTML đã sanitize.** Expected cần dựa trên **hợp đồng của vị trí hiển thị**.

### 11.5. CSP và Trusted Types

**Content Security Policy (CSP)** có thể giới hạn nguồn script và một số cách chạy inline JS. **Trusted Types** (trên browser hỗ trợ, nhất là Chromium) có thể hạn chế việc gán string tùy ý vào một số DOM sink. Đây là **defense in depth**, không thay thế validation, output encoding hoặc sanitizer.

`HttpOnly` không làm XSS trở nên vô hại: script chạy trong origin có thể thực hiện nhiều thao tác theo phiên ngay cả khi không đọc được cookie. Không dùng “cookie đã HttpOnly” làm lý do bỏ sửa sink.

## 12. Khác biệt giữa output encoding và phòng chống injection ở các sink khác

Cần tránh nhầm công cụ:

| Sink | Biện pháp chính | Biện pháp dễ bị dùng sai |
|---|---|---|
| HTML text | HTML text escaping/template engine | Chỉ xóa `<script>` |
| HTML attribute | Quoted attribute encoding | Chỉ escape dấu `<` |
| URL attribute | URL allowlist + attribute encoding | Chỉ HTML escape |
| JavaScript code | Tránh nội suy input vào code, serialize phù hợp | HTML escaping như JS string encoding |
| JSON | Serializer chuẩn; client safe DOM | Raw JSON string concatenation |
| SQL | Prepared statement/bound parameters | HTML/URL escaping, nối SQL |
| Shell/process | API dùng argument array cố định + allowlist | Nối user input thành command string |
| File path | ID mapping, canonical path containment, scope | Thay substring `../` đơn thuần |
| HTTP header | Framework API + validate ký tự/header semantics | Nối raw input vào response header |
| CSV export | Chính sách chống formula interpretation phù hợp nơi mở | HTML escaping cho cell |

### SQL injection: validation không thay parameter binding

Giả sử có API search theo tên:

```java
// KHÔNG AN TOÀN: user input tham gia trực tiếp vào SQL syntax.
String sql = "SELECT id FROM products WHERE name = '" + query + "'";
```

Nên dùng parameter binding:

```java
// Ví dụ Spring JdbcTemplate; query là dữ liệu của placeholder.
List<Long> ids = jdbcTemplate.queryForList(
    "SELECT id FROM products WHERE name = ?",
    Long.class,
    query
);
```

Dù đã validation `query` dài tối đa 80 ký tự, vẫn cần prepared statements. Nếu user chọn **sort column**, placeholder không thay thế được SQL identifier; hãy dùng **allowlist** map từ tên hợp lệ sang chuỗi SQL cố định:

```java
String orderBy = switch (sortField) {
    case "createdAt" -> "created_at";
    case "price" -> "unit_price";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String sql = "SELECT id FROM products ORDER BY " + orderBy;
// orderBy chỉ có thể đến từ hằng số do server định nghĩa.
```

Đây là minh họa logic; câu SQL thực phải xem schema, quyền DB, pagination và cách query được xây dựng. Không kết luận “SAST hết SQLi” vì chỉ thêm một regex validation trên input.

### Path handling và directory traversal

Không chỉ bỏ `..` bằng replace. Tùy hệ thống, an toàn hơn là lấy **opaque file ID** từ client rồi tra trong database ra một đường dẫn đã được cấp quyền. Nếu vẫn phải nhận path, cần resolve/canonicalize trong root được duyệt, kiểm tra containment và xử lý symlink/race condition theo mô hình filesystem. Test trên thư mục dữ liệu giả, không thực hiện thao tác file ngoài phạm vi.

### Command execution

Dùng API tạo process với **executable cố định và argument array**, hạn chế allowlist của argument, không ghép raw input thành shell command. Output encoding HTML hoàn toàn không ngăn command injection nếu input đi đến shell parser.

## 13. Khắc phục xuyên suốt: lưu text thuần, encode tại điểm hiển thị

Giả sử ứng dụng có chức năng comment:

1. Backend nhận `CreateCommentRequest`, validate text không rỗng, đủ giới hạn.
2. Service kiểm tra actor có quyền comment trên product trong tenant.
3. Lưu **văn bản thuần** (không tự HTML-encode để cất ở database).
4. REST API trả comment qua JSON serializer chuẩn.
5. Trang server-rendered dùng `th:text="${comment.text}"`.
6. SPA dùng `element.textContent = comment.text`.
7. Email HTML và report export cần **encoder tương ứng** ở đúng output sink của mỗi loại file.
8. Nếu một endpoint rich HTML có chính sách riêng, đó là **một đường xử lý tách biệt** với text thuần.

```mermaid
flowchart TD
    A["Text từ request"] --> B["@Valid + business constraints"]
    B --> C{"Được phép tạo comment?"}
    C -->|Không| D["DENY, không lưu"]
    C -->|Có| E["Lưu raw text như dữ liệu"]
    E --> F{"Kênh hiển thị"}
    F -->|Thymeleaf HTML text| G["th:text (autoescape)"]
    F -->|JSON API| H["Jackson serializer"]
    H --> I["Client textContent"]
    F -->|Email HTML| J["HTML-safe template"]
    F -->|Rich text editor| K["HTML sanitizer theo allowlist"]
```

### Vì sao không encode trong database?

Nếu lưu `&lt;em&gt;` thay cho text gốc, client JSON có thể thấy entities thay vì văn bản mong đợi, template khác có thể double-escape thành `&amp;lt;`; một developer sau đó có thể “sửa” bằng raw HTML output và tạo đường XSS. Giữ dữ liệu ở dạng trung lập giúp mỗi sink tự xử lý đúng context.

**Ngoại lệ:** Nếu hệ thống cố ý lưu **HTML đã sanitize** theo một content type riêng, dữ liệu đó phải mang hợp đồng và vòng đời riêng; không tái dùng như một chuỗi an toàn cho JavaScript, URL hoặc CSS.

## 14. Bảng kiểm thử theo ngữ cảnh và ca đối chứng

Một bản sửa không đạt chỉ vì scanner không còn báo. Cần định nghĩa expected rõ cho từng sink.

| Test ID | Điểm kiểm | Input vô hại | Expected | Điều kiện FAIL |
|---|---|---|---|---|
| `VAL-01` | `quantity` | `0` hoặc `11` | Validation error theo API contract | Lưu số lượng ngoài giới hạn |
| `VAL-02` | JSON type | `"quantity":"3"` | Reject nếu schema chỉ cho integer | Backend nhận kiểu sai trái policy |
| `VAL-03` | `sortField` | `unknownField` | Reject | Đưa raw identifier vào query |
| `VAL-04` | Text comment | `Xin chào <3` | ALLOW theo nghiệp vụ | Input bị xóa ký tự hợp lệ không cần thiết |
| `CTX-01` | HTML text | `<em data-security-probe="1">MARKER</em>` | Chỉ là text, không tạo `em` | DOM có tag mới |
| `CTX-02` | HTML attribute | `" data-security-probe="1` | Toàn chuỗi nằm trong `value` | DOM có attribute mới |
| `CTX-03` | JSON response | Chuỗi chứa `<` và quote | JSON parse đúng, client hiển thị text | Client đưa vào raw HTML |
| `CTX-04` | URL href | `data:` hoặc origin ngoài allowlist | Bị reject theo policy | Link chấp nhận đích trái phép |
| `CTX-05` | DOM rendering | Marker cấu trúc | `textContent` hiển thị nguyên văn | `innerHTML` tạo element |
| `CTX-06` | Rich HTML | `<em>Marker</em>` | Được phép nếu sanitizer allowlist tag | Tự coi markup được phép là XSS |
| `AUTHZ-01` | Cross-owner object | Token buyer-B + object A | DENY | Trả dữ liệu A cho B |
| `REG-01` | Error template | Input không hợp lệ có ký tự đặc biệt | Error text không parse input | Error page làm lộ HTML injection |
| `REG-02` | Locale/template khác | Cùng marker ở `vi` và `en` | Cùng bảo vệ theo context | Chỉ một template được sửa |
| `REG-03` | API và UI cùng data | Comment test giả | JSON vẫn là dữ liệu, UI text | Double encoding/markup injection |
| `REG-04` | Bản build sau sửa | Finding cũ, đúng artifact | SAST+DAST regression đạt | Scan thiếu module hoặc sai build |

**Chú ý:** `data:` trong bảng chỉ là ví dụ một scheme phải bị từ chối nếu policy link nội bộ không cho phép; không cần kích hoạt hành vi script để chứng minh chính sách URL.

### Một test âm tính cần ca dương tính đối chứng

- Nếu gửi comment hợp lệ không hiển thị gì do lỗi route, việc không thấy tag `em` **không chứng minh escaping đúng**.
- Nếu API bị `401` do session lỗi, negative XSS test chưa tới sink.
- Nếu object không tồn tại, `404` không chứng minh authorization.
- Nếu locale khác không bật, không coi route đó đã covered.

Với một test protection, nên có **ca xác nhận chức năng hoạt động** rồi mới chạy ca kiểm tra biên bảo mật.

## 15. Kiểm chứng bằng Playwright: response và DOM phải đồng nhất

Đối với reflected input, một phép kiểm tra tốt quan sát cả **HTTP response** lẫn **DOM sau khi browser parse/render**. Chỉ kiểm tra chuỗi xuất hiện trong response không đủ: HTML entities có thể khác nhau nhưng cùng hiển thị thành text; trong SPA, input có thể không xuất hiện trong response thô mà được script đọc từ URL.

Ví dụ dưới đây dùng **marker vô hại**, không chứa script hay event handler. Chỉ chạy trên trang tìm kiếm thuộc **staging host đã được phê duyệt**, với hợp đồng rằng `#search-query` là text-only, còn `#search-input` là input value.

```typescript
// tests/security/output-context.spec.ts
import { test, expect } from "@playwright/test";

function approvedSearchUrl(query: string): string {
  const rawBase = process.env.DAST_STAGING_BASE_URL;
  const approvedHost = process.env.DAST_APPROVED_HOST;

  if (!rawBase || !approvedHost) {
    throw new Error("Missing staging scope");
  }

  const base = new URL(rawBase);
  if (base.protocol !== "https:" || base.hostname !== approvedHost) {
    throw new Error("Refusing unapproved host/scheme");
  }

  const target = new URL("/search", base);
  target.searchParams.set("q", query);
  return target.toString();
}

test("HTML-text field keeps markup-like input as text", async ({ page }) => {
  const marker = "TEST_ONLY_MARKER_001";
  const probe = '<em data-security-probe="1">' + marker + "</em>";

  const response = await page.goto(approvedSearchUrl(probe), {
    waitUntil: "domcontentloaded"
  });

  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);
  expect(response!.headers()["content-type"] ?? "").toContain("text/html");

  const output = page.locator('[data-testid="search-query"]');
  await expect(output).toHaveText(probe);
  await expect(page.locator('em[data-security-probe="1"]')).toHaveCount(0);
});

test("quoted attribute does not create another attribute", async ({ page }) => {
  const probe = '" data-security-probe="attr-001';

  const response = await page.goto(approvedSearchUrl(probe), {
    waitUntil: "domcontentloaded"
  });
  expect(response?.status()).toBe(200);

  const input = page.locator('[data-testid="search-input"]');
  await expect(input).toHaveValue(probe);
  await expect(input).not.toHaveAttribute(
    "data-security-probe",
    "attr-001"
  );
});
```

### Vì sao test này có giá trị?

- **Baseline ALLOW:** request phải tới trang thật và trả `200`, không bị redirect về trang login `200`.
- **HTML text:** marker được hiển thị nguyên văn, không tạo thẻ `em`.
- **Attribute:** dấu quote ở giá trị do user điều khiển không trở thành attribute mới.
- **Không cần JavaScript payload:** test chứng minh invariant về cách browser parse dữ liệu, không phát sinh hành động nguy hiểm.
- **Có ngữ cảnh:** selectors và response type phải đúng contract của app; không dùng test của text-only field cho rich-text field.

### Giới hạn của minh họa

- Không bao phủ inline JS, CSS, URL policy, error template, locale hay export; cần test riêng từng sink.
- Nếu trang dùng route khác hoặc render async, chỉnh locator/wait theo app; không vội kết luận thất bại là XSS.
- Một GET có thể được triển khai sai và tạo side effect; xác nhận test endpoint an toàn trước khi tự động chạy.
- `page.goto()` có thể nhận redirect và trang có thể tải tài nguyên từ origin khác. Runner thực cần kiểm soát **network scope/allowlist** và không theo liên kết ngoài quyền.
- Browser trace, HAR, video và screenshot có thể ghi token; tắt hoặc giới hạn retention/redaction khi dùng account đăng nhập.
- Test cho HTTP/2, reverse proxy và cache có thể ảnh hưởng ngữ nghĩa phản hồi; ghi artifact/version để tái hiện.
- Một test “không có DOM element lạ” không chứng minh mọi đường XSS đã an toàn.

## 16. Kiểm chứng validation bằng unit, integration và API tests

### Unit test đúng hợp đồng Bean Validation

Đối với `CreateCommentRequest` ở mục 6, có thể kiểm tra validation không cần HTTP hoặc database:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class CreateCommentRequestValidationTest {
    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void rejectsBlankComment() {
        CreateCommentRequest input = new CreateCommentRequest(1L, "   ");
        Set<ConstraintViolation<CreateCommentRequest>> violations =
            validator.validate(input);

        assertFalse(violations.isEmpty());
    }

    @Test
    void rejectsMissingProductId() {
        CreateCommentRequest input =
            new CreateCommentRequest(null, "Xin chào");

        assertFalse(validator.validate(input).isEmpty());
    }

    @Test
    void permitsMarkupLikePlainText() {
        CreateCommentRequest input =
            new CreateCommentRequest(1L, "Xin chào <3");

        assertTrue(validator.validate(input).isEmpty());
    }
}
```

Ví dụ giả định project có **Jakarta Bean Validation implementation** và JUnit 5. Khi dùng `Validation.buildDefaultValidatorFactory()` trong sản phẩm thật, cân nhắc vòng đời factory/test setup; đây chỉ là minh họa ngắn.

**Vì sao có test “cho phép dấu `<`”?** Nó giúp tránh một bản sửa anti-XSS quá mức, xóa mọi ký tự đặc biệt khiến dữ liệu người dùng không còn đúng. Test này **không bảo đảm HTML output an toàn**; việc đó thuộc regression test tại template/DOM.

### Integration/API tests: xác nhận lỗi thật sự bị chặn

Sau validation unit, cần kiểm tra đường HTTP:

| Test | Input | Expected response | Hậu điều kiện |
|---|---|---|---|
| `API-01` | Product ID hợp lệ + text bình thường | `201` theo hợp đồng | Lưu comment của actor đúng |
| `API-02` | Text toàn whitespace | `400/422` theo API contract | Không tạo comment |
| `API-03` | Text dài hơn max | Validation error có mã ổn định | Không tạo bản ghi |
| `API-04` | Field `ownerId` ngoài schema | Reject/ignore theo contract | Owner/tenant không đổi trái quyền |
| `API-05` | Product của tenant khác | DENY | Không lưu cross-tenant |
| `API-06` | Text có marker HTML vô hại | ALLOW nếu text tự do | Lưu đúng chuỗi; UI hiển thị text |
| `API-07` | Error page chứa input không hợp lệ | Error response có MIME type đúng | Không phát sinh HTML injection |
| `API-08` | Tương tự qua batch/import khác | Cùng validation theo contract | Không bypass business constraint |

Nếu ứng dụng cần session, dùng **test principal được xác thực**. Một response `401` ở mọi case khiến validation tests không có ý nghĩa vì request không tới controller. Nếu bản ghi được lưu trước rồi API trả `400`, test phải FAIL dù HTTP status trông đúng.

### Không tự sửa expected để làm test xanh

Một API có thể trả `422` thay vì `400`, hoặc dùng `404` để ẩn tài nguyên không có quyền. **Expected lấy từ contract đã được owner duyệt**, không điều chỉnh để hợp thức hóa behavior bất thường sau khi phát hiện lỗi.

## 17. Semgrep: rà soát những nơi đầu vào đi tới output nguy hiểm

**Semgrep** hữu ích để rà soát các pattern có khả năng chuyển input thành HTML/JavaScript mà không có cơ chế bảo vệ rõ ràng. Ví dụ rule **review/inventory**, không phải khẳng định mọi match đều là XSS:

```yaml
rules:
  - id: js-dynamic-html-sink-review
    languages: [javascript, typescript]
    severity: WARNING
    message: Review untrusted data flowing into an HTML-parsing sink.
    metadata:
      category: security
      confidence: LOW
    pattern-either:
      - pattern: $EL.innerHTML = $VALUE
      - pattern: $EL.outerHTML = $VALUE
      - pattern: $EL.insertAdjacentHTML(..., $VALUE)

  - id: java-response-writer-review
    languages: [java]
    severity: WARNING
    message: Check response Content-Type and context-specific encoding.
    metadata:
      category: security
      confidence: LOW
    pattern: $RESPONSE.getWriter().write($DATA)

  - id: thymeleaf-unescaped-output-review
    languages: [generic]
    severity: WARNING
    message: Verify source and sanitization of unescaped template output.
    metadata:
      category: security
      confidence: LOW
    pattern-regex: 'th:utext\s*='
```

Lệnh minh họa nếu team đã tạo và review file rule:

```bash
semgrep scan --config rules/output-context-review.yml .
```

### Vì sao rule phải là WARNING/review?

- `innerHTML` có thể nhận **constant trusted markup** và không tạo lỗ hổng.
- `getWriter().write` có thể trả `text/plain`, JSON hoặc dữ liệu đã được encode đúng.
- `th:utext` có thể phục vụ rich HTML đã được sanitize theo allowlist.
- Các rule đơn giản không có taint tracking hoàn chỉnh, không thấy mọi framework wrapper hoặc component templates.
- Không biết Content-Type, CSP và policy nghiệp vụ chỉ từ một lời gọi.

Muốn tăng độ chính xác, có thể bổ sung **taint sources** như `@RequestParam`/`request.getParameter` hoặc `location.search`, và **sinks** đặc thù của framework. Nhưng không gọi một hàm `sanitize` bất kỳ là sanitizer an toàn cho mọi context.

### Rule fixture: true/false theo mục đích review

```javascript
// ruleid: js-dynamic-html-sink-review
target.innerHTML = userProvidedHtml;

// ok: js-dynamic-html-sink-review
target.textContent = userProvidedText;

// Match cần review, nhưng không mặc định confirmed XSS:
target.innerHTML = "<strong>Trusted constant</strong>";
```

Chú thích fixture là **hướng kiểm tra detector**; đoạn `innerHTML` thứ ba vẫn có thể match heuristic và cần một test/cơ chế suppression riêng nếu rule muốn nhận biết constant. Việc kiểm thử rule phải phân biệt **đúng mục đích tìm điểm review** với **đúng khả năng xác định exploitability**.

## 18. CodeQL: đọc dataflow cùng ngữ cảnh trước khi quyết định sửa

**CodeQL** có thể giúp đi từ HTTP/DOM source tới sink, tùy bộ query, ngôn ngữ và model framework:

```text
SOURCE:
  @RequestParam / HttpServletRequest.getParameter(...)
  request JSON/body / path / header
  browser location.search / location.hash
  API response field do user điều khiển

PROPAGATION:
  controller -> model -> template
  API -> state management -> UI component
  DTO -> service -> repository
  wrapper/helper -> HTML or URL builder

SINK:
  raw HTML response writer
  unescaped template output
  element.innerHTML / insertAdjacentHTML
  inline script, event handler, unsafe URL
  raw SQL concat (một loại injection riêng)

REVIEW:
  validation / normalization assumptions
  escaping đúng output context?
  source có tới sink thật sự?
  có đường đi khác qua error/async/batch không?
```

Đây là **mô hình khái niệm**, không phải truy vấn QL chạy được. Một query hoặc library model không hiểu Thymeleaf auto-escaping có thể báo **false positive**. Một custom DOM wrapper không được model có thể tạo **false negative**.

### Triage finding CodeQL theo sáu câu hỏi

1. Dữ liệu ở source có do user/client điều khiển được trong môi trường đang chạy không?
2. Sink cuối cùng là **HTML text, attribute, JavaScript, JSON, URL hay DOM parsing**?
3. Có validation theo schema? Nếu có, nó kiểm soát điều gì và điều gì chưa được bảo vệ?
4. Có encoder/sanitizer đúng context tại output sink không? Có double encoding/unescape ở bước sau không?
5. Endpoint/feature flag có reachable, Content-Type và parser thực tế là gì?
6. Đã có regression test trên **artifact sau sửa** với marker vô hại và ca ALLOW đối chứng chưa?

**SAST giúp chọn vị trí để kiểm thử**, không tự chứng minh browser đã diễn giải input thành code. DAST giúp quan sát runtime, nhưng nếu scanner chưa tới nhánh do auth/fixture sai, không thể đóng finding SAST.

## 19. OWASP ZAP: kiểm chứng bản sửa ở ứng dụng đang chạy

DAST gửi request tới ứng dụng đã triển khai, quan sát status/response và có thể giúp phát hiện các output context chưa được xử lý đúng. **OWASP ZAP** hỗ trợ proxy HTTP, passive scan, API import, browser-based discovery và active scan tùy version/add-on. Tuy nhiên, scanner không tự biết mọi business rule hoặc contract rich HTML.

### Quy trình có giới hạn trên staging

1. **Phê duyệt scope:** host, routes, test identities, dữ liệu giả, ngân sách request và thao tác được phép.
2. **Xác minh phiên:** login đúng test role, kiểm tra protected endpoint; không nhầm trang đăng nhập `200` với content của route cần quét.
3. **Khám phá nguồn input:** từ OpenAPI, UI, forms và code paths tìm được bởi Semgrep/CodeQL; xác định query, path, body và headers có thể ảnh hưởng response.
4. **Gửi baseline hợp lệ:** nhập `TEST_ONLY_MARKER_001` để xác nhận app phản chiếu vào sink dự kiến.
5. **Chọn marker cấu trúc vô hại:** `<em ...>` cho text context, dấu quote + `data-security-probe` cho attribute; không cần payload thực thi script.
6. **Quan sát raw response:** `Content-Type`, HTML entities, status/redirect và các vị trí reflection.
7. **Quan sát DOM runtime:** element/attribute mới có được tạo không; client dùng `innerHTML` hay `textContent`; route/lazy rendering có hoạt động không?
8. **Đối chiếu SAST:** đọc template/DOM code, xác định encoder/sanitizer và mọi sink khác có cùng dữ liệu.
9. **Chỉ active scan theo phép:** tách endpoint có side effect, giới hạn tốc độ, không chạy mù trên môi trường production hay dữ liệu thật.
10. **Đánh giá kết quả:** báo confirmed/needs verification/false positive theo bằng chứng, tạo regression test và kiểm tra bản sửa.
11. **Giảm dữ liệu report:** không publish raw HAR, `Authorization`, cookies hoặc body chứa dữ liệu cá nhân.

### Vai trò của từng công cụ

| Công cụ | Giúp trả lời | Không tự trả lời |
|---|---|---|
| Semgrep | Những pattern/sink đáng review nằm ở file nào? | Runtime context và exploitability đã được xác minh? |
| CodeQL | Dữ liệu đi qua các hàm/source-to-sink ra sao? | Proxy/template/browser thực tế xử lý đúng mọi ngữ cảnh? |
| ZAP | Request/response nào được quan sát ở ứng dụng đang chạy? | Mọi policy, stateful journey và DOM sink đã được bao phủ? |
| Playwright | Browser có tạo markup/attribute ngoài dự kiến không? | Mọi đường code/rich HTML policy đã an toàn? |
| API/MockMvc tests | Schema/validation và HTTP contract có được thực thi không? | Tất cả giao diện và sink đầu ra có được encode đúng? |

**Một lần ZAP không tạo alert** là “không phát hiện trong phạm vi đã quét”, không phải chứng chỉ an toàn. Một lần Semgrep im lặng cũng không loại bỏ sai cấu hình proxy hoặc sink không có trong codebase đã scan.

## 20. Đọc finding và phân biệt false positive, false negative, fix chưa đủ

| Quan sát | Cách diễn giải | Bước cần làm |
|---|---|---|
| Semgrep báo `innerHTML` nhận trusted constant | Có thể heuristic false positive | Xác minh provenance, ghi lý do/suppression hẹp |
| CodeQL báo `th:utext` nhưng content là rich HTML đã sanitize | Cần review chính sách sanitizer | Test allowlisted/forbidden markup; không tự coi là safe |
| ZAP thấy marker trong HTTP response dạng `&lt;em&gt;` | Chưa chứng minh XSS | Kiểm tra browser text node/DOM |
| Playwright thấy `em[data-security-probe]` trong text-only field | HTML injection của sink đó đã có bằng chứng | Sửa encode/template và kiểm tra các sink khác |
| User nhập `<3` nhưng validation từ chối | Có thể overvalidation | Rà business contract, tránh xóa dữ liệu hợp lệ |
| API trả `400` nhưng vẫn lưu record | Bản sửa chưa đúng | Kiểm tra transaction/side effect, sửa luồng |
| ZAP chỉ crawl trang login và không tới `/search` | Scan incomplete | Sửa auth/journey trước khi kết luận |
| SAST không còn báo vì code chỉ rename wrapper | Có thể false negative | Rà dataflow thực và DAST test |
| Template được sửa, nhưng error page vẫn dùng raw HTML | Partial fix | Bổ sung test lỗi, locale và alternate paths |
| Đổi HTML escaping trong controller khiến UI hiện `&amp;lt;` | Double encoding | Đưa encoding về đúng output sink |
| URL đã HTML-encode nhưng vẫn dẫn tới scheme ngoài policy | URL validation thiếu | Validate scheme/origin độc lập |
| SQL concatenation còn tồn tại nhưng input có regex | Nguy cơ SQLi chưa sửa gốc | Prepared statements/identifier allowlist |

### Các nhãn triage nên có

- **Confirmed:** có bằng chứng vi phạm security invariant trên đúng artifact và context.
- **Needs verification:** chưa đủ source-to-sink, output context, fixture hoặc phép thử browser.
- **False positive:** scanner/tool cảnh báo nhưng code+runtime chứng minh context đã an toàn ở đường đó.
- **Conditionally unreachable:** nhánh tồn tại nhưng chưa được bật trong artifact/feature flag đã kiểm tra.
- **Mitigated:** có biện pháp giảm rủi ro (ví dụ CSP) nhưng root cause encoding chưa sửa.
- **Fixed:** bản sửa đã triển khai và regression tests chứng minh behavior đúng.
- **Accepted risk:** có owner, phạm vi, biện pháp bù và hạn theo chính sách tổ chức.
- **Scan incomplete/failed:** công cụ không chạy đủ/không tới route; không đồng nghĩa zero vulnerabilities.

**Ví dụ:** Một finding reflected XSS có thể vẫn cần được sửa dù CSP đang chặn inline script. Nếu chỉ thêm CSP, cần ghi mitigated chứ không mặc nhiên là fixed; mã vẫn đưa dữ liệu không tin cậy vào raw HTML context.

### Cách viết bằng chứng đủ dùng mà không lộ bí mật

```yaml
finding_id: OUTPUT-CTX-017
environment: staging
artifact_ref: approved-build-digest
route_template: GET /search
source: query parameter q
sink: Thymeleaf search heading
context: HTML_TEXT
expected: "Render text only; no new DOM element"
observed: "NEEDS_VERIFICATION"
marker: "TEST_ONLY_MARKER_001"
raw_http_evidence_ref: "RESTRICTED-EVIDENCE-017"
review_status: NEEDS_VERIFICATION
owner: web-platform-team
```

Không đính kèm token, cookies, PII hay nguyên HAR vào issue phổ biến. Report phải gắn đúng commit, môi trường, input field, source/sink, expected/actual và ranh giới đã test.

## 21. Đưa khắc phục và xác minh vào CI/CD

```mermaid
flowchart LR
    A["PR thay API/template/DOM"] --> B["Review schema + Semgrep / CodeQL"]
    B --> C["Bean Validation + policy unit tests"]
    C --> D["Build + integration / API tests"]
    D --> E["Deploy staging cô lập, seed fixture"]
    E --> F["Playwright DOM context regression"]
    F --> G["ZAP discovery + safe DAST"]
    G --> H{"Quality gate đạt?"}
    H -->|Không| I["Sửa root cause / fixture / triage"]
    I --> B
    H -->|Có| J["Promote theo quy trình"]
```

### Ở PR

- Review thay đổi DTO, validation annotations, JSON schema, controller, serializers, SQL builders, templates và JavaScript sinks.
- Semgrep/CodeQL có cấu hình phù hợp với module, không bỏ qua job lỗi.
- Unit tests cho valid/invalid/boundary inputs, including dữ liệu tiếng Việt và các ký tự đặc biệt hợp lệ.
- Review `th:utext`, raw response writer, `innerHTML`, inline script, dynamic URL/CSS và raw SQL concat.
- Kiểm tra decoder/normalizer, Unicode, không giải mã nhiều lần, field allowlist và authz.

### Ở integration/staging

- Deploy đúng artifact cần kiểm chứng, có test fixture/tài khoản ít quyền.
- Chạy baseline nghiệp vụ hợp lệ trước security probes.
- Test response schema, status, side effects và authorization ranh giới tenant/owner.
- Chạy browser tests cho HTML text, attribute, URL và error page.
- ZAP xác minh request/response theo scope; active scan chỉ nếu được phép và không gây side effect ngoài kế hoạch.
- Nếu app có rich HTML, test allowlist/sanitizer với fixture đã phê duyệt.
- Không log credential/response body nhạy cảm trong test report hoặc HAR artifact.

### Quality gate gợi ý

| Điều kiện | Quyết định |
|---|---|
| Input sai schema được lưu xuống DB | **FAIL** |
| Text-only field tạo element từ marker vô hại | **FAIL** theo hợp đồng text-only |
| Attribute value có quote tạo attribute mới | **FAIL** |
| Internal link cho URL ngoài allowlist | **FAIL** |
| Source SQL vẫn nối input, không parameterization | **REVIEW/BLOCK** theo policy và finding đã xác minh |
| Test valid input bị reject do lọc ký tự quá mức | **FAIL** chức năng/contract |
| Scanner không tới sink do auth hoặc fixture lỗi | `SCAN_INCOMPLETE`, không coi pass |
| CodeQL không trích xuất đủ module | `SCAN_FAILED` hoặc coverage gap |
| Semgrep heuristic báo constant trusted markup | Review/suppression hẹp có bằng chứng |
| CSP chặn test nhưng template còn raw output | Chưa đánh dấu root cause fixed |
| Bản sửa đạt SAST + context-specific DAST trên artifact mới | Có thể chuyển `FIXED` theo quy trình |
| Ngoại lệ còn hiệu lực có owner và phạm vi | Tiếp tục theo quy trình risk acceptance |

### Các chỉ số đo chất lượng

- Tỷ lệ source/sink quan trọng có **ngữ cảnh và owner** được ghi rõ.
- Tỷ lệ validation contract có cả test hợp lệ, không hợp lệ và boundary.
- Tỷ lệ output contexts (HTML/attribute/JS/URL/DOM/error) có regression test.
- Số finding đã xác minh, false positive và lần sửa bị regression.
- Số job SAST/DAST lỗi, bị skip hoặc không tới endpoint.
- Số template/DOM sink thay đổi mà chưa có browser assertion.
- Thời gian khắc phục và tỷ lệ kiểm chứng trên bản build thực sự deploy.

Đừng dùng “Semgrep hết warning” hoặc “ZAP 0 alert” làm tiêu chí duy nhất, vì rule có thể bị tắt, scan thiếu coverage hoặc app chỉ trả trang đăng nhập.

## 22. Bài thực hành: sửa và xác minh ứng dụng tìm kiếm + comment

**Bối cảnh:** Một ứng dụng Spring Boot/Thymeleaf có trang `/search?q=...`, API `POST /api/comments` và trang hiển thị comment. SPA có toast hiển thị lỗi từ JSON API. Mọi test dùng dữ liệu giả ở staging, không cần script payload.

### Mã cũ cần xem xét

```java
// Ví dụ không an toàn về output HTML nếu q do user điều khiển.
String q = request.getParameter("q");
response.setContentType("text/html; charset=UTF-8");
response.getWriter().write("<h1>Search: " + q + "</h1>");
```

```javascript
// Ví dụ DOM sink cần sửa nếu message từ API chưa đáng tin.
document.querySelector("#toast").innerHTML = apiError.message;
```

Một API khác xây SQL:

```java
// Ví dụ SQL string concat không an toàn.
String sql = "SELECT id FROM products WHERE name = '" + query + "'";
```

### Nhiệm vụ 1 — Xác định validation contract

Với `query`, quyết định max length phù hợp; cho phép chữ Unicode, dấu ngoặc nhọn/quote nếu sản phẩm có nhu cầu search văn bản tự do. Với comment, đặt `@NotBlank`/`@Size` và business authorization. Với `sortField`, dùng allowlist.

**Kết quả:** bảng valid/invalid/boundary, expected response và expected side effect.

### Nhiệm vụ 2 — Sửa ba sink theo đúng nguyên nhân

- Trang tìm kiếm dùng template `th:text` hoặc HTML text encoder đúng context.
- Toast gắn `apiError.message` bằng `textContent`, không `innerHTML`.
- Truy vấn SQL dùng parameter binding; không dùng HTML escaping để sửa SQL.

Nếu có link từ query, áp dụng URL allowlist + attribute encoding, không chỉ `th:text`. Nếu có đoạn rich HTML thật sự, tách đường riêng với sanitizer đã được review.

### Nhiệm vụ 3 — Kiểm tra bằng marker an toàn

Thử `<em data-security-probe="1">TEST_ONLY_MARKER_001</em>` ở heading và toast: DOM phải giữ text, không tạo `em`. Thử dấu quote + `data-security-probe` tại input value: không tạo attribute mới.

**Không thực thi script hoặc dùng request để lấy cookie**, không cần cho việc kiểm tra text/attribute boundary.

### Nhiệm vụ 4 — Viết test ở nhiều tầng

- Unit test Bean Validation cho query/comment.
- Integration test HTTP cho 201/400 và dữ liệu không bị lưu nếu invalid.
- API test cho SQL query với fixture giả, xác minh query semantics không đổi do input.
- Playwright browser assertions cho heading, input value, toast, error page và locale.
- SAST Semgrep/CodeQL kiểm tra raw output, DOM sink và SQL concat.
- ZAP trên staging xác minh request tới đúng trang với auth/fixture và Content-Type.

### Nhiệm vụ 5 — Triage kết quả

| Kết quả | Cách đánh giá |
|---|---|
| API giữ đúng comment `Xin chào <3` | Validation hợp lý, tiếp tục kiểm tra output |
| HTML heading hiển thị `<em>...` như text | Đạt text-context assertion |
| Browser tạo tag `em` trong text-only heading | HTML injection chưa được sửa |
| Toast HTML không tạo thêm element | Đạt DOM-safe text assertion |
| SQLi alert hết nhưng SQL vẫn nối string | Không chốt fix; review/query test |
| SAST báo `th:utext` cho content trusted constant | Có thể false positive, cần chứng cứ |
| ZAP không tới route do login lỗi | Scan incomplete |
| CSP chặn script nhưng `innerHTML` vẫn dùng input | Root cause chưa được sửa |

### Nhiệm vụ 6 — Báo cáo đóng finding

Ghi case ID, method/route, source và sink, output context, validation contract, expected/actual, artifact đã test, code change, kết quả SAST/DAST và trạng thái. Nếu bằng chứng có token/PII, chỉ chia sẻ bản đã giảm dữ liệu và reference restricted.

### Câu hỏi tự kiểm tra

1. **Validation max length có thay HTML escaping?** Không; chúng bảo vệ hai ranh giới khác nhau.
2. **Một chuỗi `<3` phải bị xóa khỏi comment để tránh XSS?** Không mặc định; encode khi hiển thị.
3. **`th:text` và `th:utext` khác nhau ra sao?** Text escaping so với unescaped markup.
4. **HTML attribute đã escape thì `href` luôn an toàn?** Không; phải validate scheme/origin.
5. **JSON chứa `<em>` có tự động tạo XSS?** Không; cần xem client output sink.
6. **Dùng CSP là có thể giữ raw HTML injection?** Không; chỉ là defense in depth.
7. **Thay input bằng HTML entities trước khi lưu có luôn tốt?** Không; có thể double encoding và làm hỏng context khác.
8. **Giới hạn ký tự SQL có thay prepared statement?** Không; phải parameter binding.
9. **Frontend từ chối input sai thì API đã an toàn?** Không; backend vẫn cần validation.
10. **Semgrep match `innerHTML` chứng minh XSS?** Không mặc định; phải xem nguồn và runtime context.
11. **ZAP trả 0 alert có chứng minh bản sửa hoàn chỉnh?** Không nếu thiếu nhánh và coverage.
12. **Bản sửa ở page chính có bao phủ validation error template?** Không tự động; cần test riêng.
13. **Một request trả `400` có chắc không thay database?** Không; kiểm tra side effect khi có thể ghi.
14. **Bao giờ gắn finding `FIXED`?** Khi nguyên nhân đã sửa và regression đạt trên artifact đã triển khai.

## 23. Checklist trước khi xác nhận khắc phục

- [ ] Có inventory nguồn dữ liệu không tin cậy, nơi decode/normalize, schema và sinks.
- [ ] Phân biệt parsing, canonicalization, input validation, output encoding và HTML sanitization.
- [ ] Validation được thực thi server-side, theo type/size/format/business rules, không chỉ frontend.
- [ ] Có ca valid/invalid/boundary; không từ chối dữ liệu tự do hợp lệ vô cớ.
- [ ] Unicode, URL decoding, duplicate query/JSON keys và dạng nhập mơ hồ được xử lý theo contract.
- [ ] DTO/field allowlist ngăn mass assignment; object authorization được đánh giá riêng.
- [ ] HTML text dùng auto-escaping/text API, không raw concatenation.
- [ ] HTML attribute luôn quote/encode; không đưa input vào tag/attribute names hoặc `on*` handlers.
- [ ] URL dùng allowlist scheme/origin và encoding attribute; không tin input chỉ vì đúng cú pháp.
- [ ] JavaScript không xây code từ input; DOM dùng `textContent`/safe APIs cho text.
- [ ] JSON dùng serializer chuẩn, Content-Type phù hợp; client không đưa response field thô vào `innerHTML`.
- [ ] CSS không nhận raw rules; rich HTML có sanitizer đáng tin, policy allowlist và regression.
- [ ] SQL dùng parameter binding, identifier dùng allowlist; không nhầm HTML escaping với SQLi prevention.
- [ ] Error handlers không phản chiếu raw input, credentials, stack traces hoặc PII sai ngữ cảnh.
- [ ] Có kiểm tra cả response và DOM, gồm happy path, error path, locale/SPA/SSR khi liên quan.
- [ ] Test an toàn trên staging có fixture, auth đúng và không gây side effect ngoài kế hoạch.
- [ ] Semgrep/CodeQL được triage theo source-to-sink thực; warning heuristic không tự là confirmed.
- [ ] ZAP có bằng chứng đã tới đúng sink; lỗi quét không được tính thành zero findings.
- [ ] Finding được đánh giá lại theo code change, artifact, expected/actual và regression tests.
- [ ] CI/CD gate kiểm tra scanner health, contract tests, browser assertions và exceptions có hạn.
- [ ] Báo cáo đã giảm dữ liệu; không đính kèm raw token, cookies, PII hoặc HAR chưa được kiểm soát.

**Kết luận:** **Kiểm tra đầu vào** và **mã hóa đầu ra đúng ngữ cảnh** là hai lớp kiểm soát bổ sung, không phải hai tên của cùng một kỹ thuật. Validation bảo đảm dữ liệu phù hợp schema và quy tắc nghiệp vụ; encoding/safe DOM APIs bảo đảm dữ liệu được hiển thị như dữ liệu chứ không bị parser của HTML, JavaScript, URL hoặc CSS diễn giải thành cú pháp điều khiển. SQL lại cần **tham số hóa**, rich HTML cần **sanitizer theo allowlist**, còn authorization phải gắn với actor và object thực. Khi sửa lỗi, nhóm DevSecOps cần đối chiếu **Semgrep/CodeQL với ZAP, kiểm thử API và browser trên fixture an toàn**, xác minh trên artifact mới và duy trì regression quality gates trong CI/CD, thay vì chỉ theo dõi số cảnh báo còn lại.
