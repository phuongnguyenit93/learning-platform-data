# Không lộ template detail: Thiết kế xử lý lỗi an toàn cho template và quá trình render

## 1. Vì sao không được lộ chi tiết template?

Trong ứng dụng web, **template** là khuôn mẫu mà ứng dụng dùng để tạo HTML, email, thông báo, tài liệu PDF hoặc những đầu ra khác từ dữ liệu và ngữ cảnh. Các engine như **Jinja2, Django Templates, EJS, Handlebars, Thymeleaf, FreeMarker** hoặc hệ thống server-side rendering (SSR) thường tạo ra **exception** khi template không tồn tại, cú pháp sai, biến không được cung cấp, bộ lọc thất bại, truy cập dữ liệu bị từ chối hoặc helper bên trong gặp lỗi.

Nếu ứng dụng trả nguyên exception cho client, thông báo lỗi có thể vô tình làm lộ:

- Đường dẫn filesystem chứa template hoặc source code.
- Tên tệp, thư mục, layout/partial, số dòng và đoạn source của template.
- Biểu thức, tên biến và cấu trúc render context.
- Stack trace, framework version, tên function/class, module và thư viện.
- Một phần dữ liệu đã được chèn vào template, bao gồm PII, token hoặc secret.
- Tên nội bộ của service, tenant, route hoặc tính năng chưa công khai.
- Dấu hiệu cho biết một biểu thức hoặc biến nào đó đã được evaluator thực thi.

**Không lộ template detail** nghĩa là: **thông tin chẩn đoán về cấu trúc template và render context phải được kiểm soát theo quyền, không được tự động đưa vào thông báo lỗi công khai**. Người dùng vẫn cần một phản hồi hữu ích, nhưng phản hồi đó nên diễn tả **trạng thái nghiệp vụ hoặc lỗi dịch vụ** bằng ngôn ngữ và mã lỗi ổn định, không tiết lộ cú pháp và kiến trúc nội bộ.

Bài thuộc chương **Error handling** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây, lỗi render template là **một kênh rò rỉ dữ liệu và tín hiệu phản hồi cho kẻ tấn công**, nhất là trong bối cảnh server-side template injection (SSTI).

> **Nguyên tắc:** Client nhận **mã lỗi và lời giải thích an toàn ở mức nghiệp vụ**; hệ thống giám sát nhận **dữ liệu chẩn đoán đã giảm thiểu và phân quyền**; tuyệt đối không chuyển nguyên exception, template source hoặc render context ra response chỉ để tiện debug.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện template-detail leaks qua **HTTP response, API/GraphQL error, HTML error page, email preview, logs, trace hoặc debug endpoint**.
2. Phân biệt **template parsing, compilation, rendering, helper/filter execution** và lỗi do downstream interpreter.
3. Thiết kế **public error contract** có mã lỗi, correlation ID và HTTP status phù hợp.
4. Tách **diagnostics nội bộ** khỏi response và tránh ghi secret/PII vào logging hoặc APM.
5. Viết exception handler an toàn cho Flask/Jinja2, Node.js/Express/EJS và Java/Thymeleaf.
6. Không dùng **template engine có thể thất bại** để render error fallback theo vòng đệ quy.
7. Kết hợp **parameterization, template-source trust boundaries, output encoding, authorization và limits**.
8. Kiểm thử cả lỗi syntax, missing template, missing variable, unauthorized preview và lỗi trước/sau khi response được gửi.
9. Lập checklist review, quy trình xử lý sự cố và hồi quy sau nâng cấp framework.

## 2. Threat model: ai có thể tác động vào lỗi render?

Một request có thể không điều khiển trực tiếp template source nhưng vẫn làm xảy ra lỗi qua **dữ liệu được render, template selector, locale, component ID hoặc những service mà helper gọi**.

~~~mermaid
flowchart TD
    A["Input ít tin cậy: HTTP/JSON/DB/partner/CMS"] --> B["Controller + auth + data validation"]
    B --> C["Template selection / rendering context"]
    C --> D["Template engine: parse, compile, render"]
    D --> E["HTML / email / PDF response"]
    D --> F{"Exception / error"}
    F --> G["Unsafe: echo error.message, stack, source, context"]
    G --> H["Client / logs / trace lộ nội bộ"]
    F --> I["Safe: classify + minimal client error"]
    I --> J["Generic error page / stable JSON problem"]
    F --> K["Restricted diagnostics: reason code, requestId"]
~~~

### 2.1. Những nguồn có thể gây lỗi

| Nguồn | Ví dụ tình huống | Rủi ro nếu phản hồi chứa chi tiết |
| --- | --- | --- |
| Query/body field | Client gửi tên ngôn ngữ, theme hoặc giá trị không đúng kiểu. | Lộ tên biến/bộ lọc và cấu trúc template. |
| Template name/ID | Client chọn template preview hoặc hóa đơn. | Lộ template path và cách resolve partial. |
| Dữ liệu stored | Bình luận hoặc cấu hình trước đây được render. | Stored/second-order leak khi worker báo lỗi. |
| Partner feed | Một field null hoặc sai kiểu. | Lộ helper implementation và object schema nội bộ. |
| User-authored template | User được phép tạo mẫu email hoặc báo cáo. | Lộ engine capabilities, include paths và variables nhạy cảm. |
| Localization | Thiếu template/translation theo locale. | Lộ thư mục/tên resource chưa công khai. |
| Email/PDF renderer | Worker có quyền đọc file hoặc gọi network. | Lộ filesystem, asset, service và data trong job. |
| Dependency/feature update | Helper hoặc engine thay behavior. | Lộ stack/module version qua exception không được mask. |

### 2.2. Mục tiêu của attacker

Attacker có thể muốn:

- **Reconnaissance:** đoán engine, template names, file layout hoặc code paths.
- **Confidentiality:** đọc context values, session data, API tokens hoặc thông tin người dùng khác.
- **Integrity:** lợi dụng debugging behavior/fallback để chọn template khác hoặc bỏ authorization.
- **Availability:** lặp lại input gây lỗi để tốn CPU, làm đầy logs hoặc tạo retry storm.
- **Exploit feedback:** dùng thông báo lỗi để điều chỉnh chuỗi đầu vào có thể kích hoạt SSTI hoặc parser confusion.

Một lỗi có stack trace không tự chứng minh SSTI đang tồn tại; ngược lại, **che stack trace không sửa SSTI**. Hai vấn đề cần được kiểm tra độc lập.

### 2.3. Tư duy bảo vệ theo ranh giới

Dữ liệu do client gửi không được quyết định **template source, runtime functions, privileged context hoặc nơi chẩn đoán được gửi**. Exception handling phải là đường **giảm đặc quyền và giảm chi tiết**, không phải một kênh xuất toàn bộ trạng thái nội bộ.

## 3. “Template detail” gồm những loại thông tin nào?

### 3.1. Đường dẫn và cấu trúc source

Ví dụ một lỗi nội bộ có thể nhắc tới:

~~~text
TemplateNotFound: invoices/customer/detail.html
Template root: /srv/app/templates/
Referenced from: layouts/private-dashboard.html
~~~

Đây là **minh họa thông tin nội bộ**, không phải output được phép đưa ra public API. Các đoạn path có thể cho thấy cách đặt tên module, dữ liệu nào có tồn tại hoặc vị trí tương đối mà attacker dùng cho bước tiếp theo.

### 3.2. Dòng source và biểu thức

~~~text
Template error at line 42:
{{ customer.billing_account.secret_token }}
~~~

Ngay cả khi không có value thật, biểu thức vẫn có thể lộ **tên field nhạy cảm, domain model và các điểm truy cập nội bộ**. Lỗi renderer không nên trả snippet này cho client.

### 3.3. Stack trace và framework internals

~~~text
at renderInvoice(...)
at templateLookup(...)
at middleware(...)
at framework/engine/internal-module...
~~~

Stack traces có ích cho developer trong môi trường đáng tin, nhưng khi công khai có thể lộ đường gọi, package names, paths và implementation hints. Không đưa `error.stack` hoặc Python traceback vào HTTP body.

### 3.4. Render context, request object và secrets

Một số frameworks/debuggers cho phép inspect local variables, request headers, session, authentication object hoặc model instances khi exception xảy ra. Điều này rất nguy hiểm nếu:

- Context có access token, session cookie, API key hoặc password reset token.
- Context chứa object của tenant khác.
- APM tự thu headers/body hoặc function arguments.
- Logger tự gọi `repr()`, `toString()` hoặc serialize một object lớn chứa secrets.

**Chỉ mask stack trace ở response là chưa đủ** nếu internal logging/monitoring vẫn đưa secrets sang nơi người không đủ quyền truy cập.

### 3.5. Query, file và URL từ helpers

Một template helper có thể gọi database, filesystem, asset service hoặc API khác. Nếu helper lỗi và exception bị bọc nguyên văn vào template error, message có thể chứa **raw SQL, file path, URL với credential hoặc endpoint nội bộ**. Review phải theo **chuỗi exception cause**, không chỉ top-level template error.

### 3.6. Dữ liệu phản hồi bị trộn lẫn

Một template render được một phần rồi thất bại có thể đã gửi **đầu trang chứa dữ liệu**, sau đó server nối traceback vào output còn lại. Trường hợp này khác với exception trước khi bắt đầu response; cần buffer/streaming policy và không cố gửi thêm một HTML error page vào response đã bắt đầu.

## 4. Phân loại các pha phát sinh lỗi

Một template system có thể lỗi tại nhiều thời điểm:

| Pha | Lỗi ví dụ | Dữ liệu có thể rò nếu debug |
| --- | --- | --- |
| **Selection** | Template ID/tên không tồn tại hoặc ngoài allowlist. | Tên/path template, chiến lược tìm kiếm file. |
| **Loading** | Loader không đọc được file, include cycle. | Filesystem root, permissions, partial names. |
| **Parsing** | Tag/delimiter/cú pháp không hợp lệ. | Dòng source, token và vị trí lỗi. |
| **Compilation** | Expression/helper không được hỗ trợ. | AST, compiled code, engine internals. |
| **Render evaluation** | Undefined variable, filter/helper throw. | Variable names, type/model structure, context values. |
| **Data access** | DB/API/file lỗi trong helper. | SQL, credentials, endpoint, tenant metadata. |
| **Serialization/streaming** | Response encoding, write to socket, client disconnect. | Partial output, stack trong HTML hoặc log. |
| **Email/PDF post-processing** | Asset unavailable, renderer timeout. | File paths, local URLs và worker config. |

### 4.1. Không tạo những thông báo lỗi khác nhau dựa trên tài nguyên bí mật

Ví dụ một endpoint preview template nhận ID. Nếu attacker không được phép xem template A, response không nên tiết lộ thông qua thông báo “template A tồn tại nhưng bạn không có quyền” còn template B trả “không tồn tại”, khi **existence itself** là thông tin cần bảo vệ. Quyết định gộp 403/404 phụ thuộc product policy, nhưng cần **nhất quán trên những trường hợp nhạy cảm**.

### 4.2. Lỗi template syntax khác lỗi user input

Nếu người dùng **được cấp quyền viết source template** trong editor, một lỗi syntax ở vùng làm việc riêng có thể cần feedback cấu trúc **của chính template user sở hữu** (dòng/cột hoặc cú pháp được hỗ trợ). Nhưng một request xem hóa đơn, profile hoặc trang web bình thường **không cần biết** server-side template đang có syntax nào.

Sự khác biệt nằm ở **khả năng của actor và mục đích endpoint**, không phải loại exception tự thân.

## 5. Tách public response khỏi internal diagnostics

Một thiết kế có thể sử dụng hai cấp thông tin:

~~~text
Internal exception:
  engine=jinja2
  template=invoices/detail.html
  line=42
  cause=UndefinedError
  internal trace=...

Public error:
  code=TEMPLATE_RENDER_FAILED
  message="Không thể hoàn thành yêu cầu."
  requestId="req-example-003"
~~~

Thông báo công khai **không cần chứa** template name, line number hoặc variable name. Internal diagnostics cũng phải được **giảm thiểu theo nhu cầu thực**; không mặc định ghi raw context.

### 5.1. Ví dụ API error contract

~~~json
{
  "error": {
    "code": "DOCUMENT_RENDER_UNAVAILABLE",
    "message": "Không thể tạo tài liệu lúc này.",
    "requestId": "req-example-003"
  }
}
~~~

Client biết **loại tác vụ thất bại** và **mã để liên hệ hỗ trợ**, không biết engine, path, expression hoặc secret.

### 5.2. Ví dụ trang HTML lỗi tối giản

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Không thể hoàn thành yêu cầu</title>
</head>
<body>
  <main>
    <h1>Không thể hiển thị nội dung</h1>
    <p>Vui lòng thử lại hoặc liên hệ hỗ trợ.</p>
  </main>
</body>
</html>
~~~

Đây là **trang lỗi tĩnh**. Nó không được tự động nội suy `exception.message` hay full traceback. Có thể thêm request ID nếu đã tạo từ trusted server middleware và render qua escaping hoặc placeholder an toàn.

### 5.3. Không để API message phản chiếu untrusted text

~~~javascript
// KHÔNG NÊN:
res.status(500).json({ error: err.message });
~~~

Một exception message có thể chứa **tên field, giá trị input, biểu thức template hoặc dữ liệu từ helper**. Nếu cần nói field nào sai trong 400 validation error, phải dùng **tập field names công khai từ schema** và messages được kiểm soát, không bê nguyên runtime error.

### 5.4. Trạng thái HTTP và thông điệp

- **400 / 422**: input sai hợp đồng, trong phạm vi API và routing phù hợp.
- **401 / 403**: yêu cầu xác thực hoặc thiếu quyền, theo authentication/authorization policy.
- **404**: resource không tìm thấy hoặc cần che existence tùy chính sách.
- **429**: giới hạn tốc độ/quota.
- **500**: lỗi server không mong muốn, gồm lỗi render template nội bộ.
- **503**: dependency/rendering service tạm thời không sẵn sàng, khi thật sự phù hợp.

Không chuyển một **server template syntax error** thành “400 bạn nhập sai” chỉ để giảm 500. HTTP status phải có semantics đúng; thông báo vẫn phải an toàn.

## 6. Public error codes nên ổn định và ít tiết lộ

Một error code giúp client và support thống nhất mà không phải gửi implementation detail.

| Code minh họa | Trường hợp công khai | Không nên kèm |
| --- | --- | --- |
| `INVALID_DOCUMENT_OPTIONS` | User gửi tùy chọn tài liệu không hợp lệ. | Raw template expression, stack trace. |
| `DOCUMENT_NOT_AVAILABLE` | Không có quyền/không tìm thấy tài liệu theo policy. | Nội bộ “exists but hidden” khi existence nhạy cảm. |
| `DOCUMENT_RENDER_UNAVAILABLE` | Server không thể render tài liệu. | Path, line, engine version, SQL error. |
| `PREVIEW_SYNTAX_INVALID` | User-authorized editor có mẫu riêng sai cú pháp. | Server template paths, privileged context values. |
| `SERVICE_BUSY` | Worker/renderer quá quota. | Internal capacity topology, process ID. |

### 6.1. Error code không nên là tên exception class

Nếu response trả `jinja2.exceptions.UndefinedError` hoặc `TemplateNotFound` nguyên văn, nó đã tiết lộ engine/implementation. Mapping từ exception class sang **business-level code** nên ở trusted server layer.

### 6.2. Correlation ID không là secret

`requestId` hỗ trợ truy vết nhưng không nên chứa tenant/user ID hoặc request payload. Sinh ID có độ ngẫu nhiên/duy nhất phù hợp tại server hoặc hạ tầng tin cậy. Nếu nhận upstream request ID, chỉ tin khi nguồn header đã được gateway xác nhận; **không để client chọn một ID rồi ảnh hưởng authorization hoặc đường log**.

### 6.3. Không trả toàn bộ debug data theo query flag

Một pattern không an toàn:

~~~text
GET /invoice/42?debug=1
  -> returns template source and stack trace
~~~

Người dùng không được tự bật debug chỉ bằng query parameter, cookie hoặc một header họ tự gửi. Nếu có công cụ hỗ trợ nội bộ, dùng **xác thực/ủy quyền mạnh, môi trường riêng, dữ liệu giả và audit**, không thêm flag cho public endpoint.

## 7. API Problem Details và ngăn details tùy tiện

Một API có thể dùng format **Problem Details for HTTP APIs** (RFC 9457) hoặc hợp đồng JSON riêng; điều cốt lõi là những fields được gửi phải có policy.

### 7.1. Ví dụ response kiểu Problem Details

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/document-render",
  "title": "Không thể tạo tài liệu",
  "status": 500,
  "detail": "Vui lòng thử lại sau.",
  "instance": "/requests/req-example-003"
}
~~~

**Đây là ví dụ:** `type` phải trỏ tới loại vấn đề công khai, ổn định và không lộ resource path nhạy cảm; `instance` không tự được dùng làm URL cho phép xem full trace. `detail` là nơi dành cho mô tả an toàn **về vấn đề**, không phải chỗ copy `exception.message`.

### 7.2. Không dùng arbitrary exception properties làm extensions

Một số framework hỗ trợ `extensions` hoặc bổ sung key-value fields trong Problem Details. Không serialize toàn bộ exception object hoặc `error.__dict__`, vì đó là đường làm lộ stack, path hoặc internal metadata qua một API tưởng chuẩn hóa.

### 7.3. Tránh thông điệp nhạy cảm ở 4xx

Một lỗi authorization có thể cần giữ thông điệp chung “Không tìm thấy tài nguyên” thay vì nói “Template thuộc tenant B” nếu business policy yêu cầu che existence. **Kênh lỗi thông thường cũng là kênh suy luận trạng thái**.

## 8. Đừng phản chiếu nguyên exception hoặc template source trong HTML

### 8.1. Anti-pattern server-side

~~~python
# KHÔNG NÊN với lỗi internal:
# return f"<pre>{str(exc)}</pre>", 500
~~~

Ngoài **lộ template details**, việc chèn `str(exc)` vào HTML source có thể tạo **XSS phản hồi qua error page** nếu exception chứa một phần input attacker điều khiển.

### 8.2. Anti-pattern client-side

~~~javascript
// KHÔNG NÊN: error từ API trở thành HTML source.
const box = document.querySelector("#error-box");
box.innerHTML = apiError.message;
~~~

Ngay cả khi backend đã cố trả thông điệp chung, một API khác hoặc middleware/proxy có thể đưa vào text ngoài dự kiến. Frontend nên xử lý errors như **dữ liệu**, dùng `textContent` hoặc framework escaped interpolation.

### 8.3. Cách hiển thị an toàn ở frontend

~~~javascript
const PUBLIC_MESSAGES = {
  DOCUMENT_RENDER_UNAVAILABLE: "Không thể tạo tài liệu lúc này.",
  INVALID_DOCUMENT_OPTIONS: "Tùy chọn tài liệu không hợp lệ."
};

function showError(errorResponse) {
  const code = errorResponse?.error?.code;
  const text = Object.prototype.hasOwnProperty.call(
    PUBLIC_MESSAGES, code
  )
    ? PUBLIC_MESSAGES[code]
    : "Yêu cầu chưa thể hoàn thành.";

  document.querySelector("#error-box").textContent = text;
}
~~~

Frontend dùng **mapping thông điệp** do code sở hữu; không yêu cầu hiển thị arbitrary `detail`. Nếu nghiệp vụ cho phép hiển thị validation messages từ server, vẫn phải **encode như text** và kiểm không có dữ liệu nhạy cảm.

## 9. Lỗi render là tín hiệu feedback cho SSTI

**Server-Side Template Injection (SSTI)** xảy ra khi dữ liệu ít tin cậy bị đưa vào **template source hoặc expression grammar** thay vì chỉ được cung cấp làm giá trị. Lỗi render tiết lộ:

- Engine hoặc cú pháp template đang dùng.
- Tên filters/functions/objects có sẵn.
- Cấu trúc dữ liệu, attributes hoặc include paths.
- Sự khác biệt giữa input được parse như text và input được parse như expression.

### 9.1. Phải sửa đúng injection boundary

Sai thiết kế:

~~~python
# KHÔNG NÊN: user_text trở thành template source.
# template = env.from_string(user_text)
# result = template.render(privileged_context)
~~~

Đúng hướng:

~~~python
# Trusted template source do ứng dụng sở hữu.
template = env.get_template("messages/public_message.html")

# user_text chỉ là data được nội suy trong template tin cậy.
html = template.render(message=user_text)
~~~

Ngoài kiểm template source, cần autoescape/output encoding phù hợp, giới hạn context values và authorization.

### 9.2. Che chi tiết lỗi không chứng minh render đã an toàn

Nếu ứng dụng tiếp tục compile `user_text` thành template với privileged context, việc trả chung “Render failed” chỉ làm attacker ít nhận feedback hơn; **rủi ro thực thi server-side vẫn còn**. Không dùng error masking thay code review về template source provenance.

### 9.3. Lỗi không được kích hoạt fallback không an toàn

Một anti-pattern:

~~~text
try render with strict template
catch:
    render raw user HTML / switch to unsafe template mode
~~~

Fail closed: nếu template không thể render theo policy, trả error an toàn; không dùng `safe`, tắt sandbox/autoescape hoặc bật debug để “cứ chạy được” bằng mọi giá.

## 10. Phân quyền với template preview/editor

Một API cho phép user tạo template email, hóa đơn hoặc báo cáo có nhu cầu **feedback lỗi syntax** khác với trang xem invoice của khách hàng thông thường.

### 10.1. Phân tầng khả năng

| Actor/use case | Có thể nhận | Không được nhận |
| --- | --- | --- |
| Khách xem trang | Mã lỗi và thông điệp chung. | Server template source, path, stack/context. |
| Người dùng tạo mẫu riêng | Lỗi cú pháp nằm trong **source họ sở hữu**, line/column sau khi xác thực quyền. | Server-only templates, secrets, engine internals, arbitrary include path. |
| Nhân viên hỗ trợ | Request ID và reason code sau khi được cấp quyền. | Raw secret/context nếu không có nhu cầu được phê duyệt. |
| Developer trong môi trường test | Diagnostics chuyên sâu trong hạ tầng nội bộ, với dữ liệu giả. | Publicly reachable debugger/trace. |
| Worker/service account | Structured failure reason, retry/quarantine decision. | Dữ liệu nhạy cảm vượt scope cần xử lý. |

### 10.2. Xác thực quyền trước khi trả lỗi chi tiết

Nếu client gửi `templateId` hoặc `templateVersion`:

1. Xác thực actor.
2. Lookup template theo **owner/tenant/resource authorization**.
3. Kiểm actor có quyền **edit/preview**, không chỉ read.
4. Chỉ cho phép **diagnostic của user-authored source đã được phép xem**.
5. Không đưa vào response **helper context, server includes hoặc engine stack**.
6. Giới hạn số lượng lỗi/preview requests, size và thời gian chạy.
7. Audit thao tác preview nếu nó có thể chạm dữ liệu thật.

### 10.3. Syntax feedback có thể hữu ích nhưng phải bounded

Ví dụ error editor được phép:

~~~json
{
  "error": {
    "code": "PREVIEW_SYNTAX_INVALID",
    "message": "Cú pháp mẫu chưa hợp lệ.",
    "line": 6,
    "column": 12,
    "requestId": "req-example-preview"
  }
}
~~~

**Chỉ trả line/column của mẫu thuộc quyền user**, không trả source line của server partial. Với error do helper nội bộ, chuyển sang mã chung hoặc thông báo “Mẫu không thể render” theo chính sách, không giả lập rằng mọi lỗi là lỗi cú pháp của người dùng.

### 10.4. Preview luôn dùng dữ liệu mẫu ít quyền

Không render template tùy chỉnh bằng context chứa live session objects, credentials hoặc customer data không được phép. **Dữ liệu mẫu, helpers ít năng lực và rendering isolation** là biện pháp quan trọng hơn che exception message.

## 11. Trước hay sau khi gửi response: điểm quyết định error handling

Không phải mọi lỗi render đều xảy ra trước khi client nhận bytes. Một hệ thống có thể:

- Render hoàn chỉnh vào buffer rồi mới gửi response.
- Stream từng phần HTML khi template đang chạy.
- Render một layout và include component/lazy data sau đó.
- Trả job ID trước, rồi worker tạo tài liệu và thông báo lỗi qua polling/webhook.

### 11.1. Render-before-send dễ kiểm soát rò rỉ hơn

~~~text
Controller
  -> fetch data đã được phân quyền
  -> render toàn bộ HTML vào buffer bounded
  -> nếu thành công: send HTTP 200 + HTML
  -> nếu thất bại: send HTTP 500 + static generic page
~~~

Điều này cho phép **quyết định status/body trước khi commit**. Tuy nhiên buffering HTML quá lớn có thể tiêu tốn RAM; cần **output size và render deadline**.

### 11.2. Khi headers/body đã gửi

~~~text
HTTP 200 + một phần trang đã đến client
  -> render tiếp
  -> helper ném exception
  -> không thể đổi status 200 thành 500 trong response đã commit
~~~

Ứng dụng không thể “thu hồi” bytes đã đến client. Nếu cố append stack trace hoặc trang lỗi HTML khác, có thể vừa **lộ chi tiết** vừa làm hỏng cấu trúc DOM.

**Cách xử lý:** Dừng ghi nội dung nội bộ, hủy/đóng stream hoặc dùng **protocol-level stream error framing** nếu đã được thiết kế; log một event an toàn và cleanup resources. Client phải hiểu response bị lỗi, không coi nội dung còn thiếu là thành công.

### 11.3. Các vấn đề khác streaming có thể gây ra

- Partial HTML đã chứa dữ liệu riêng tư có thể bị cache nếu headers sai.
- A component error boundary có thể gửi một fallback đã được phê duyệt, nhưng **không được đưa raw exception vào fallback**.
- Pipeline có thể retry một job và gửi phần output trùng nếu không có idempotency.
- Reverse proxy hoặc CDN có thể ghi đệm một response chưa hoàn chỉnh; cần cache/error policy phù hợp.

### 11.4. “Trả lỗi chung” không có nghĩa trả về 200

Nếu render thất bại hoàn toàn trước khi gửi response, hãy dùng status phù hợp, thường là 5xx. Trả một trang “có lỗi” với HTTP 200 có thể làm caches/monitoring hiểu nhầm hoặc client tiếp tục xử lý như success.

## 12. Flask/Jinja2: xử lý TemplateError mà không lộ source

Ví dụ Python với Flask/Jinja2 minh họa cách **render mẫu do server sở hữu**, tách lỗi khỏi response và sử dụng HTML fallback tĩnh.

### 12.1. Handler an toàn ở mức ứng dụng

~~~python
import logging
import uuid

from flask import Flask, Response, g, render_template
from jinja2 import TemplateError

app = Flask(__name__)
app.config["DEBUG"] = False

# Artifact tĩnh do server sở hữu, không nhận giá trị từ exception.
GENERIC_ERROR_HTML = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<title>Không thể hiển thị nội dung</title></head>
<body><h1>Không thể hiển thị nội dung</h1>
<p>Vui lòng thử lại sau.</p></body></html>"""

@app.before_request
def assign_request_id():
    # Ví dụ tối giản. Hạ tầng thực có thể cấp ID ở gateway.
    g.request_id = uuid.uuid4().hex

@app.get("/example")
def show_example():
    # Trong hệ thống thực: xác thực actor, lấy dữ liệu đúng quyền.
    display_name = "Tên mẫu"
    # Template path phải do server lựa chọn.
    return render_template(
        "public/example.html",
        display_name=display_name,
    )

@app.errorhandler(TemplateError)
def handle_template_error(exc):
    request_id = getattr(g, "request_id", "unavailable")

    # Chỉ log metadata tối thiểu ở đây.
    # Tránh exc, str(exc), stack và render context nếu chưa có policy.
    app.logger.error(
        "template_render_failed request_id=%s exception_type=%s",
        request_id,
        type(exc).__name__,
    )

    response = Response(
        GENERIC_ERROR_HTML,
        status=500,
        mimetype="text/html",
    )
    response.headers["Cache-Control"] = "no-store"
    return response
~~~

### 12.2. Tại sao ví dụ giảm rò rỉ?

- **Template source** `public/example.html` là literal do code sở hữu.
- `display_name` chỉ là data; template HTML phải bật **autoescaping**.
- `TemplateError` được biến thành **trang tĩnh** không chứa exception message/trace.
- Logging chỉ dùng `request_id` và **class name**; không log full context.
- `no-store` giảm nguy cơ shared browser/proxy caches lưu trang lỗi chứa thông tin tình cờ, nhưng không thay các thiết lập cache cho những response khác.

### 12.3. Những phần chưa được demo bao phủ

- Flask/Jinja2 có nhiều loại exceptions, lỗi ở database helpers hoặc lỗi nằm ngoài `TemplateError` có thể đi qua handler khác. **Phải cấu hình một generic 500 handler/error policy** của ứng dụng và reverse proxy, không chỉ handler này.
- Khi `DEBUG=True`, framework có thể dùng debugger, traceback hoặc interactive console khác với production. **Không đưa debugger ra internet**.
- Ví dụ không thể ngăn data leakage đã xảy ra **trước khi** exception được bắt hoặc khi một response đã được stream.
- Trong Flask, lựa chọn trả error response khác nhau tùy route: API nên trả JSON, HTML pages có thể trả static HTML; phải áp hợp đồng phù hợp.
- `app.logger.error` vẫn ghi metadata vào hệ log; hệ đó cần **RBAC, retention và secret redaction**.
- Cần xác thực actor, authorization, timeout/rate limit và kết quả được output encode; ví dụ không triển khai toàn bộ production stack.

### 12.4. Không dùng debug response để xác thực template tồn tại

Không nên cho route nhận `templateName` rồi gọi `render_template(templateName)` và trả nguyên `TemplateNotFound`. Nếu user chọn template, map **server-issued ID → template đã được phép** và chỉ trả generic error nếu không thể render.

## 13. Flask/Jinja2: tránh ghi raw render context vào exception

Một số handlers dùng:

~~~python
# KHÔNG NÊN với dữ liệu nhạy cảm:
# app.logger.exception("Failed context=%r", context)
~~~

Dù response đã được mask, giá trị `context` có thể chứa:

- Token của request hiện tại.
- Email/địa chỉ/số điện thoại của khách hàng.
- Service objects với `repr` chứa connection config.
- Object graphs lớn gây log amplification.
- PII thuộc tenant khác nếu code upstream có lỗi.

### 13.1. Tạo allowlist metadata log

~~~python
def log_render_failure(logger, request_id, operation, exc):
    # Chỉ nhận operation label từ code được kiểm soát.
    # Không truyền template source/path/user input vào log.
    logger.error(
        "render_failed",
        extra={
            "request_id": request_id,
            "operation": operation,
            "exception_family": type(exc).__name__,
            "reason_code": "TEMPLATE_RENDER_FAILED",
        },
    )
~~~

Đây là **pattern minh họa**: cách structured fields được biểu diễn phụ thuộc logging formatter. Tên exception class có thể được phép trong **log nội bộ đã phân quyền**, nhưng không nên trở thành label/response công khai.

### 13.2. Nếu cần stack trace để điều tra thì sao?

Stack trace có thể có giá trị trong **kênh chẩn đoán riêng** với quyền hẹp, thời gian lưu ngắn và redaction. Một số stack-trace collectors thu argument values/local variables theo cấu hình; phải **tắt hoặc kiểm kỹ** vì thông tin nhạy cảm có thể xuất hiện.

Không chỉ dùng regex đơn giản thay mọi occurrence của “password”: secrets có thể nằm trong nested objects hoặc tên field không chuẩn. **Giảm thu thập ngay từ nguồn** an toàn hơn phụ thuộc masking sau đó.

### 13.3. Không serialize exception vào JSON

~~~python
# KHÔNG NÊN:
# return jsonify(vars(exc)), 500
~~~

Exception class có thể chứa attributes tùy engine, including template name, line, source, raw AST/context hoặc nested cause; cấu trúc này **không phải public API schema**.

## 14. Node.js/Express/EJS: dùng render callback và static fallback

Express có thể render EJS/Handlebars hoặc view engines khác. Đặc điểm quan trọng là **phân biệt callback render fail với client error response**, không đưa `err.message` vào HTML.

### 14.1. Render xong mới gửi, không phụ thuộc fallback template

~~~javascript
import express from "express";
import crypto from "node:crypto";

const app = express();
app.set("view engine", "ejs");
app.set("views", "./views");

// Static fallback string do server sở hữu.
const SAFE_ERROR_HTML =
  '<!doctype html><html lang="vi"><meta charset="utf-8">' +
  "<title>Không thể hiển thị nội dung</title>" +
  "<body><h1>Không thể hiển thị nội dung</h1></body></html>";

app.use((req, res, next) => {
  res.locals.requestId = crypto.randomUUID();
  next();
});

app.get("/example", (req, res) => {
  // Tương đương service đã auth và chỉ trả dữ liệu được phép.
  const model = { displayName: "Tên mẫu" };

  // Express callback nhận (err, html) mà không tự send response.
  res.render("public/example", model, (err, html) => {
    if (err) {
      // Không ghi err.message/err.stack hoặc model nguyên vẹn.
      console.error("template_render_failed", {
        requestId: res.locals.requestId,
        errorFamily: err.name,
      });

      return res.status(500)
        .set("Cache-Control", "no-store")
        .type("html")
        .send(SAFE_ERROR_HTML);
    }

    return res.status(200).type("html").send(html);
  });
});
~~~

### 14.2. EJS escaping trong template

~~~ejs
<!-- Dạng escaped output, phù hợp HTML text. -->
<p><%= displayName %></p>

<!-- KHÔNG NÊN với nội dung user chưa được sanitize. -->
<div><%- rawHtml %></div>
~~~

Mức độ an toàn phụ thuộc cấu hình EJS và context thực. HTML escaping ở `<%= ... %>` không có nghĩa arbitrary URL/JavaScript/CSS context đều an toàn.

### 14.3. Generic error middleware

~~~javascript
// Đặt sau route handlers.
app.use((err, req, res, next) => {
  const requestId = res.locals.requestId || "unavailable";

  console.error("request_failed", {
    requestId,
    errorFamily: err?.name || "Error",
  });

  if (res.headersSent) {
    // Response đã bắt đầu: không append traceback.
    return next(err);
  }

  return res.status(500)
    .set("Cache-Control", "no-store")
    .type("html")
    .send(SAFE_ERROR_HTML);
});
~~~

**Chú ý:** `next(err)` khi headers đã gửi sẽ chuyển cho error handlers tiếp theo hoặc cơ chế mặc định đóng connection/ghi log theo Express version/cấu hình. Nó **không thu hồi bytes đã gửi**. Một production service nên có chính sách logging riêng và **không để default dev error page xuất hiện trước khi commit**.

### 14.4. Những việc cần bổ sung

- `NODE_ENV=production` và cấu hình engine phù hợp có thể ảnh hưởng cách trả lỗi mặc định, nhưng **không thay custom safe handler**.
- Errors có thể xuất hiện trong asynchronous work, promise rejection hoặc middleware khác; cần thống nhất error pipeline.
- Không dùng `res.send(err.stack)` hoặc `res.render("error", { error: err })` với template error page phụ thuộc cùng engine.
- Nếu `res.render` callback bên trong lại ném exception, cần cơ chế catch/handler phù hợp; ví dụ chỉ minh họa luồng cơ bản.
- Render HTML trong memory có thể quá lớn; cần output quotas và streaming policy.
- Một endpoint API phải trả **JSON error contract** theo media type phù hợp, không tùy tiện dùng HTML page.

## 15. Java/Spring/Thymeleaf: kiểm soát template engine exceptions

Các framework Java có thể bọc lỗi render trong nhiều lớp exception (view resolution, template processing, IO, filter). Không mặc định rằng bắt một class duy nhất đã bao phủ **mọi đường render thất bại**.

### 15.1. Ví dụ service render trước khi trả HTTP response

~~~java
import org.thymeleaf.TemplateEngine;
import org.thymeleaf.context.Context;
import org.thymeleaf.exceptions.TemplateEngineException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

public final class InvoiceHtmlRenderer {
    private final TemplateEngine engine;

    public InvoiceHtmlRenderer(TemplateEngine engine) {
        this.engine = engine;
    }

    public ResponseEntity<String> renderForAuthorizedUser(
            String safeDisplayName) {

        // Caller phải authenticate + authorize invoice trước.
        Context context = new Context();
        context.setVariable("displayName", safeDisplayName);

        try {
            // Tên template do server chọn, không lấy từ request.
            String html = engine.process("invoice/public", context);
            return ResponseEntity.ok()
                    .contentType(MediaType.TEXT_HTML)
                    .body(html);
        } catch (TemplateEngineException ex) {
            // Log nội bộ: chỉ reason code / request ID ở tầng gọi.
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.TEXT_HTML);
            headers.setCacheControl("no-store");
            return new ResponseEntity<>(
                    "<!doctype html><html><meta charset=\"utf-8\">" +
                    "<title>Render unavailable</title>" +
                    "<body>Không thể hiển thị nội dung.</body></html>",
                    headers,
                    HttpStatus.INTERNAL_SERVER_ERROR
            );
        }
    }
}
~~~

### 15.2. Điều ví dụ có và chưa có

- Nó tạo HTML **trước khi commit**, nên có thể trả error body tĩnh khi template processing lỗi.
- Tên template là **literal do server sở hữu**.
- Không đưa `ex.getMessage()`, line number hoặc exception cause vào response.
- `safeDisplayName` phải là **giá trị dữ liệu** được template engine escape đúng HTML context; tên biến trong ví dụ không tự chứng minh input an toàn.
- Ví dụ **chưa triển khai** log/tracing, request ID, endpoint controller, authz, render budget và HTML output size limits.
- Exceptions không thuộc `TemplateEngineException` vẫn cần generic server error pipeline.
- Nếu dùng Spring MVC view rendering **sau khi controller đã return** hoặc server-side streaming, handler tại method này không bắt mọi lỗi; cần test pipeline thực tế.

### 15.3. Spring error pages không được chứa exception metadata

Những model attributes như `error`, `exception`, `trace`, `message`, `path` hoặc dữ liệu debugger có thể được view resolution hoặc error controllers đưa vào template. **Không tự xuất** những giá trị nội bộ này trong trang lỗi công khai. Tên/behavior tùy Spring Boot version và cấu hình; phải kiểm actual response.

### 15.4. Không lấy error template từ query parameter

Một endpoint có tham số `errorView` không nên đưa string đó vào `ModelAndView` hoặc template resolver rồi trả nguyên `TemplateInputException`. Nếu cần chọn branding/locale cho error page, map **giá trị từ allowlist** sang static template/resource đã phê duyệt.

## 16. SSR và hydration: lỗi component cũng có thể tiết lộ nội bộ

SSR có thể render React/Vue/Angular hoặc framework khác ở server trước khi gửi HTML. Ở đây có nhiều kênh:

- Server exception khi component render.
- Server logs/tracing chứa component props.
- Initial state hoặc hydration payload được nhúng vào HTML.
- Error boundary hiển thị `error.message`.
- Framework development overlay/source map.
- Streaming chunks chứa diagnostic frames.

### 16.1. Error boundary không là kênh hiển thị stack

~~~jsx
// KHÔNG NÊN trên trang public:
function ErrorFallback({ error }) {
  return <pre>{error?.stack}</pre>;
}
~~~

Dù JSX interpolation escape HTML syntax, **nội dung stack vẫn bị lộ dưới dạng text**. Encoding giúp tránh XSS, nhưng **không thay confidentiality policy**.

### 16.2. Fallback được định nghĩa sẵn

~~~jsx
function SafeErrorFallback() {
  return (
    <section role="alert">
      <h2>Không thể hiển thị nội dung</h2>
      <p>Vui lòng thử lại sau.</p>
    </section>
  );
}
~~~

Fallback không cần biết tên component đang hỏng hoặc giá trị props. Thông tin chẩn đoán nên được ghi qua kênh nội bộ có giới hạn.

### 16.3. Dev overlay và source maps

Một SSR framework ở chế độ development có thể hiển thị **component stack, code frames hoặc source maps** trên browser. Chỉ chạy ở môi trường test có hạn chế truy cập. **Không publish development bundles/sourcemaps chứa source nội bộ** nếu chính sách production không cho phép, và phải hiểu public source maps của client code có mục đích/độ nhạy khác server code.

### 16.4. Error digest/opaque IDs

Một số frameworks có cơ chế che thông tin lỗi trên server và chỉ trả **opaque digest/error ID** cho client. Khi dùng, phải kiểm **digest không tự chứa stack/PII**, logs có ánh xạ ID thích hợp và không để một handler khác trả nguyên exception khi tính năng framework thay đổi.

## 17. Template selection, partials và includes: tránh lộ cây tài nguyên

Một template thường tham chiếu nhiều nguồn:

~~~text
invoice.html
  -> layouts/base.html
  -> partials/header.html
  -> partials/payment-summary.html
  -> locale/vi/messages.html
~~~

Nếu một partial missing, lỗi nội bộ có thể tiết lộ **danh sách đường dẫn đã tìm kiếm** hoặc code path. Đừng trả `"tried paths: ..."` cho client.

### 17.1. Chọn template qua allowlist

~~~python
TEMPLATE_VARIANTS = {
    "standard": "invoices/standard.html",
    "compact": "invoices/compact.html",
}

def server_template_for_variant(value: str) -> str:
    if value not in TEMPLATE_VARIANTS:
        raise ValueError("Unsupported invoice layout")
    return TEMPLATE_VARIANTS[value]
~~~

Nếu template name đến từ user lựa chọn, nó chỉ được map tới **những artifacts được code cho phép**, không nối với directory path. Trường hợp user có template riêng, dùng **server-side template ID → authorized stored artifact**, không arbitrary filesystem path.

### 17.2. Không đưa internal path vào validation error

Nếu client gửi `variant="unknown"`, có thể trả `INVALID_DOCUMENT_OPTIONS`. Không trả danh sách **các template riêng tư** hoặc file search paths mà engine đã thử.

### 17.3. Partial path an toàn không thay isolation

Ngay cả template được chọn qua allowlist vẫn có thể chứa helper truy cập dữ liệu vượt quyền. Cần review **render context, include capabilities và execution policies**; lỗi không lộ path chỉ giải quyết confidentiality qua error, không bảo vệ toàn bộ SSTI.

## 18. Helpers, filters và lazy data access: nguyên nhân sâu của error leakage

Template engine có thể gọi helper như `formatCurrency`, `renderAvatar`, `loadInvoiceLine` hoặc formatter tùy chọn. Lỗi từ helper có thể lan truyền và được engine bọc thành `TemplateError` kèm context.

### 18.1. Không đưa exception nội bộ vào một field của template

~~~javascript
// KHÔNG NÊN: biến error.message thành dữ liệu render.
try {
  model.payment = await loadPaymentDetails();
} catch (err) {
  model.payment = err.message;
}
~~~

Nếu template sau đó hiển thị `model.payment`, nội dung exception có thể lộ URL, DB query hoặc token. **Output HTML escaping không ngăn lộ dữ liệu dưới dạng text**.

### 18.2. Dùng trạng thái nghiệp vụ cố định

~~~javascript
const model = {
  paymentStatus: "UNAVAILABLE",
  paymentDisplay: "Chưa thể tải thông tin thanh toán."
};

// Nếu helper lỗi, chỉ lưu reason code ở internal telemetry,
// không copy raw exception thành public model.
~~~

### 18.3. Không gửi toàn bộ request object vào render context

Một pattern nguy hiểm là:

~~~text
render(template, { request, session, user, app, config, db, ... })
~~~

Nếu template source có thể bị user điều khiển hoặc một helper debug lấy `repr` của context, **nhiều capabilities/secrets được đặt rất gần dữ liệu thấp tin cậy**. Đưa vào template chỉ những **DTO fields cần thiết**, không toàn bộ service objects, session internals hoặc config.

### 18.4. Lỗi từ template engine không là nguồn quyền

Một helper hoặc policy có thể ném exception khi actor không có quyền. Error mapper phải giữ **authorization failure** như một quyết định quyền phù hợp; đừng “cứ render tiếp” bằng context đặc quyền, cũng đừng tiết lộ tài nguyên nào tồn tại qua raw exception.

## 19. Logging error details: dữ liệu chẩn đoán cũng có trust boundary

Hệ thống nội bộ có thể cần giữ **loại lỗi, component, request ID, build version hoặc thông tin điều tra có chọn lọc**. Nhưng hệ log không mặc định là một kho chứa mọi secret được phép, nhất là trong hệ thống multi-tenant.

### 19.1. Thiết kế sự kiện có allowlist

~~~json
{
  "event": "template_render_failure",
  "requestId": "req-example-003",
  "operation": "invoice.preview",
  "templateClass": "INVOICE_PUBLIC",
  "reasonCode": "RENDER_INTERNAL_ERROR",
  "severity": "error",
  "schemaVersion": "invoice-v2"
}
~~~

`templateClass` trong ví dụ là **nhãn trừu tượng đã được phê duyệt**, không phải path của file. `schemaVersion` là metadata cho vận hành, không phải đầu vào tự do từ user.

### 19.2. Không log raw data theo mặc định

~~~python
# KHÔNG NÊN:
# logger.error("render error=%s input=%s context=%s", exc, body, ctx)
~~~

Trong logs, encoded HTML/JSON strings vẫn có thể chứa PII. Không cần cả request body để biết một template renderer báo lỗi tại bước nào. Nếu cần điều tra đặc biệt, chọn **sampling/secure evidence workflow** với RBAC, retention, audit và secret handling.

### 19.3. Log forging

Một exception message chứa ký tự xuống dòng, tab hoặc terminal controls có thể làm **text log lines** gây nhầm lẫn. Dùng structured logging, reject/truncate bất thường, tránh đưa raw untrusted string vào log formatter.

### 19.4. Log amplification và exception storms

Attacker có thể gửi nhiều inputs gây cùng lỗi để làm tăng disk/network logging chi phí cao hoặc khiến đội vận hành bỏ lỡ tín hiệu. Cần rate limiting, aggregation theo reason code, sampling và alert thresholds. **Không để chính lỗi template tạo ra hàng megabyte stack dump trên mỗi request**.

### 19.5. Internal log không được công khai qua dashboard

Một hệ log có UI HTML đôi khi hiển thị raw `message` bằng HTML sink. Nếu log viewer render exception như HTML, rủi ro có thể trở thành **stored XSS trong dashboard điều hành**. Log values phải được output-encoded theo UI sink như những dữ liệu chưa tin cậy khác.

## 20. Tracing, APM và third-party error reporting

Một agent tracing có thể tự thu:

- Request URL, headers, cookies, body.
- SQL statement hoặc HTTP downstream URLs.
- Exception message, stack và custom attributes.
- Template/component name, rendering span tags.
- User/tenant identifiers, session-related data.

### 20.1. Thu thập ít hơn theo thiết kế

Cấu hình **deny-by-default cho headers/body/locals**, và bật chỉ những fields được duyệt. Nếu một APM vendor mặc định thu exception messages, phải kiểm message đó có thể chứa template source, raw input hoặc secrets hay không.

### 20.2. Nhãn telemetry có cardinality phù hợp

Dùng `operation="invoice.render"` thay vì label `templatePath=<user-supplied-string>` hoặc `exceptionMessage=<dynamic-string>`. Cardinality vô hạn có thể làm tăng chi phí và vô tình lưu lại dữ liệu nhạy cảm qua metrics.

### 20.3. Phân quyền, retention và chuyển dữ liệu

Báo cáo lỗi gửi cho third-party là một **data transfer**. Cần xem data classification, access control, retention, nơi lưu trữ và quy trình xóa. Che lỗi ở public HTML không đủ nếu raw context được tải lên một dịch vụ mà nhiều nhóm có thể truy cập.

### 20.4. Correlation ID giúp giảm nhu cầu public debug

Client có thể gửi `requestId` khi liên hệ hỗ trợ. Nội bộ dùng ID này tra một **bản ghi đã giảm thiểu** rồi chẩn đoán tiếp qua công cụ được phân quyền. Không cần bắt client đính kèm screenshot chứa raw stack trace.

## 21. Error fallback không phụ thuộc chính template engine đang lỗi

Nếu template engine không render được vì loader, config hoặc dependency hỏng, ứng dụng có thể vào vòng lặp:

~~~text
render invoice.html -> error
  -> render error.html bằng cùng engine -> error
  -> render secondary-error.html bằng cùng engine -> error
  -> unhandled exception / debug trace
~~~

### 21.1. Nguyên tắc fallback độc lập

Một **last-resort fallback** nên:

- Không cần load template, compile expression hoặc gọi helper.
- Không cần database, cache hoặc network để dựng nội dung.
- Không chứa `exception.message`, path, stack, code frame hoặc context.
- Có body **tĩnh, nhỏ, đã kiểm tra**; đúng Content-Type/encoding.
- Không cho client tùy ý chọn locale/theme/template path.
- Không tự lặp retry/render khi fallback lỗi.
- Có error code ổn định và correlation ID nếu encoder hỗ trợ an toàn.

### 21.2. Ví dụ HTML và JSON fallback

~~~javascript
const SAFE_HTML_ERROR =
  '<!doctype html><html lang="vi"><meta charset="utf-8">' +
  '<title>Không thể hoàn thành yêu cầu</title>' +
  '<body><h1>Không thể hiển thị nội dung</h1></body></html>';

const SAFE_JSON_ERROR = {
  error: {
    code: "DOCUMENT_RENDER_UNAVAILABLE",
    message: "Không thể tạo tài liệu lúc này."
  }
};
~~~

Hai đối tượng trên do code sở hữu, không có biến từ exception. Khi gửi JSON, dùng serializer chuẩn, không tự nối chuỗi. Nếu cần `requestId`, lấy ID do hạ tầng tin cậy cấp và đưa vào đúng encoder.

### 21.3. Nếu ngay cả error middleware thất bại

Kiến trúc cần một **boundary ngoài cùng** như HTTP server/proxy có thể trả lỗi tối giản hoặc đóng kết nối. Không mặc định exception handler tự bắt lỗi của chính nó. Test các trường hợp **error handler throws, static fallback unavailable, stream already committed** và logger failure.

### 21.4. Không personalization ở fallback cuối cùng

Một trang lỗi lấy username/document title hoặc theme từ DB có thể **gây thêm lỗi hoặc tiết lộ dữ liệu** khi hệ thống đang bất ổn. Last-resort fallback nên không phụ thuộc dữ liệu người dùng.

## 22. Cache, HTTP headers và reverse proxy khi render lỗi

### 22.1. Chống lưu trang lỗi không mong muốn

~~~http
HTTP/1.1 500 Internal Server Error
Cache-Control: no-store
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
~~~

`Cache-Control: no-store` giảm nguy cơ browser/proxy lưu response; không thay **CDN cache key, authentication và cache policy** cho dữ liệu cá nhân hóa. `nosniff` không sửa việc lộ stack trong body.

### 22.2. Đổi Content-Type không giấu được nội dung

`text/plain` có thể khiến browser không parse HTML, nhưng nếu body còn `template path` hoặc traceback thì **thông tin vẫn công khai dưới dạng text**. Phải **loại thông tin nhạy cảm**, không chỉ đổi MIME type.

### 22.3. Proxy cũng có error page

Reverse proxy/CDN có thể thay backend 500 bằng error page riêng. Review **upstream hostnames, server signatures, internal headers, config debug** và caching. Ứng dụng mask đúng nhưng proxy tiết lộ đường nội bộ vẫn là một gap.

### 22.4. Không đưa exception vào redirect URL

~~~text
KHÔNG NÊN:
  /error?reason=<raw exception message>
~~~

Query strings có thể nằm trong history, logs, referrer hoặc analytics. Nếu cần redirect, chỉ gửi **stable public code và opaque reference** với URL encoding đúng.

## 23. HTML, JSON, GraphQL và các kênh hiển thị lỗi

### 23.1. HTML

Dùng **static/approved error markup**. Không nhúng traceback vào `<pre>` hoặc HTML comment: HTML comment vẫn được người dùng đọc trong page source.

### 23.2. JSON

~~~json
{
  "error": {
    "code": "DOCUMENT_RENDER_UNAVAILABLE",
    "message": "Không thể tạo tài liệu lúc này.",
    "requestId": "req-example-003"
  }
}
~~~

JSON serializer tách string khỏi JSON syntax, nhưng frontend vẫn phải hiển thị lỗi bằng **textContent/escaped interpolation**, không `innerHTML`.

### 23.3. GraphQL errors

GraphQL errors thường có `message` và có thể chứa `extensions`. Không đẩy `TemplateError.message` hoặc nested stack vào các trường ấy:

~~~json
{
  "data": {
    "preview": null
  },
  "errors": [
    {
      "message": "Không thể tạo bản xem trước.",
      "extensions": {
        "code": "DOCUMENT_RENDER_UNAVAILABLE"
      }
    }
  ]
}
~~~

Shape minh họa; schema nullability và execution semantics của API quyết định data/error thực tế. Không public `stacktrace`, `exception`, template path hoặc nested causes trong `extensions`.

### 23.4. SSE/WebSocket

Với response đã stream, không đổi HTTP status sau commit. Định nghĩa **error event/message** chỉ chứa code/request ID rồi cleanup/đóng theo protocol. Không broadcast raw stack cho cả channel/tenant khác.

### 23.5. Email và thông báo hỗ trợ

Email báo lỗi tài liệu không nên đính kèm raw template source/context. Dùng request ID và một công cụ điều tra được phân quyền thay vì đưa stack vào email dễ chuyển tiếp.

## 24. Authorization và tồn tại của tài nguyên

Render thường xảy ra sau khi chọn invoice, account, template hoặc theme. Nếu error mapper phản chiếu resource state, nó có thể trở thành **kênh enumeration**.

### 24.1. Ví dụ hai trường hợp cần chính sách giống nhau

~~~text
Case A: invoice 42 tồn tại nhưng thuộc tenant B
Case B: invoice 42 không tồn tại
~~~

Nếu sự tồn tại là thông tin nhạy cảm, public outcome có thể phải thống nhất theo policy (ví dụ 404 trong cả hai). Không trả “Invoice 42 belongs to B” hoặc “B's partial not available”. Xem xét **status, body, headers và timing**, nhưng không hứa timing tuyệt đối đồng nhất nếu chưa được thiết kế.

### 24.2. Authorize trước khi load/compile template riêng

Nếu client gửi template ID:

1. Authenticate actor.
2. Lookup template trong tenant/resource scope được phép.
3. Authorize **read/edit/preview** theo operation.
4. Chỉ load/compile template đã được phép.
5. Lỗi unauthorized không trả loader paths/source code.
6. Logs/diagnostics cũng chịu kiểm soát theo tenant.

### 24.3. Template loading không thay authorization

Một lỗi missing partial không chứng minh không có data leakage: ứng dụng có thể đã fetch, log hoặc gửi một phần dữ liệu trước lỗi. Error handling phải được đặt cùng **data authorization** và response lifecycle.

## 25. Localization, branding và template variants

App đa ngôn ngữ hoặc thương hiệu có thể chọn template theo `locale` và `theme` từ input.

### 25.1. Không dùng raw input để ghép đường dẫn template

~~~javascript
// KHÔNG NÊN:
const view = "templates/" + req.query.locale + "/" +
             req.query.theme + "/invoice";
~~~

Dù server cuối cùng trả generic error, **arbitrary template path resolution** vẫn có thể tạo path traversal, resource probing hoặc unauthorized template selection.

### 25.2. Map giá trị được phép

~~~javascript
const ALLOWED = {
  vi: { standard: "invoice/vi/standard" },
  en: { standard: "invoice/en/standard" }
};

function selectInvoiceTemplate(locale, theme) {
  const chosen = ALLOWED[locale]?.[theme];
  if (!chosen) throw new TypeError("Invalid view preference");
  return chosen;
}
~~~

Chỉ có **server-owned constants** được gửi đến loader. Không phản chiếu `"tried paths"` hoặc tên partial nội bộ khi value không được hỗ trợ.

### 25.3. Static fallback locale

Nếu không tìm được bản lỗi theo locale được duyệt, dùng **static default language** đã đóng gói trong app. Đừng cho error page tự động dò hàng trăm template paths hoặc gọi CMS/network khi renderer đang lỗi.

## 26. Email, PDF và background jobs: lỗi template có thể lưu lại

Một worker tạo email/PDF có thể lưu error text vào database rồi job-status API trả lại sau đó. Đây là **second-order disclosure path**.

### 26.1. Chia public và restricted fields

~~~text
render_jobs:
  id, tenant_id, actor_id, status = FAILED
  public_reason_code = DOCUMENT_RENDER_UNAVAILABLE
  correlation_id = ...
  restricted_diagnostic_ref = ...  # Chỉ nội bộ
~~~

**Không lưu `exception.message` nguyên văn làm public_error_message**. Một worker có quyền rộng không được tự đưa toàn bộ stack/context cho người tạo job.

### 26.2. Webhooks cho đối tác

Webhook failure body chỉ nên chứa **approved reason code và reference ID**, không internal template path. Một webhook có thể được partner lưu vào logs hoặc gửi tiếp cho hệ thống khác.

### 26.3. HTML-to-PDF renderer

Lỗi có thể chứa local asset path, internal URL hoặc browser console messages. Không phản chiếu chúng vào API tải PDF; dùng **network/file isolation, asset URL policy, quotas** và generic error mapping.

### 26.4. Retry có chọn lọc

Lỗi syntax deterministic thường **không được giải quyết bằng retry cùng template**. Chỉ retry những lỗi tạm thời phù hợp và idempotent, với backoff, max attempts và dead-letter/quarantine.

## 27. Resource limits cho lỗi và debug feedback

Error handling cũng tiêu thụ CPU/RAM/network: dựng traceback, serialize context, gửi telemetry, render fallback và retry.

### 27.1. Ngân sách trước render

- Max template source bytes nếu user được phép tạo mẫu.
- Max include/partial depth và recursion.
- Max rendered output bytes.
- CPU/wall-clock/memory quota của worker.
- Max preview requests/actor/tenant.
- Giới hạn DB/network/filesystem helpers.
- Rate, concurrency và error telemetry quotas.

### 27.2. Feedback editor cũng phải bounded

Nếu trả line/column cho user-owned template, giới hạn số diagnostics, độ dài snippets và số lần preview. Không trả toàn bộ source file hoặc environment variables trong error body.

### 27.3. Ví dụ log amplification

~~~text
1000 lỗi/giây × 100 KB trace/context
  = 100 MB/giây log chưa kể overhead
~~~

Phép tính chỉ minh họa. Attacker không cần nhìn được stack để gây **log amplification, alert fatigue** hoặc tăng chi phí APM.

### 27.4. HTTP timeout không hủy server render mặc định

Nếu client ngắt kết nối nhưng worker vẫn chạy, CPU hoặc privileges có thể tiếp tục bị sử dụng. Cần cancellation thực sự ở worker/engine hoặc process isolation nếu engine không có giới hạn đáng tin.

## 28. Debug mode theo môi trường

| Môi trường | Mục đích | Chính sách |
| --- | --- | --- |
| Developer local | Debug trên máy đáng tin và dữ liệu giả. | Detailed diagnostics chỉ trong phạm vi riêng. |
| CI/tests | Chạy test và kiểm regression. | Controlled logs, public response luôn generic. |
| Staging | Tái hiện production. | Không public debugger; dùng dữ liệu giả/đã giảm thiểu. |
| Production | Phục vụ khách và xử lý sự cố. | Minimal public error, restricted logs, no interactive debugger. |
| Support tools | Tra cứu bằng request ID. | RBAC, audit, expiry và data minimization. |

### 28.1. DEBUG không chỉ là một flag

Cần review: Flask debugger; Express default error handler; Spring error attributes; SSR dev overlay/source maps; APM capture locals/headers/body; reverse proxy debug pages; feature flags. Một ứng dụng có `DEBUG=false` nhưng upstream trả traceback vẫn có thể lộ dữ liệu.

### 28.2. Không bật debug bằng header do client tự gửi

Header như `X-Debug: true` không chứng minh caller là developer. Nếu có luồng diagnostic privileged, phải có **authentication, authorization, mạng riêng và audit**.

### 28.3. Staging có thể vẫn chứa dữ liệu nhạy cảm

Không dùng production secrets/customer records thật để debug nếu môi trường không có protections tương đương. Một trace từ staging vẫn là disclosure nếu chứa dữ liệu nhạy cảm.

## 29. Quy trình code review xử lý lỗi template

~~~text
Untrusted request / stored input
  |
  v
Authenticate + authorize + DTO validation
  |
  v
Trusted template selection + bounded context
  |
  v
Render / helper / partial
  | success                       | failure
  v                               v
Contextual output encoding      Classify exception
  |                               |
  v                         +-----+-----+
Successful response         |           |
                            v           v
                     Restricted log    Safe static HTML / JSON
                     with RBAC          no path/source/stack
~~~

### 29.1. Câu hỏi reviewer cần trả lời

1. Ai có thể sửa template source, template ID, helpers và context values?
2. Template có được chọn qua allowlist hoặc authorized ID không?
3. Có truyền request/session/config/db objects vào render context không?
4. Exception có thể phát sinh ở loader, parser, helper, DB, serializer và stream?
5. Có nơi nào gửi `err.message`, `error.stack`, raw AST, code frame hoặc context không?
6. Fallback có phụ thuộc cùng engine/DB/network đang lỗi không?
7. Nếu response đã commit, handler có append raw diagnostics không?
8. Logs/APM có capture local variables/body/headers/SQL/URL không?
9. Có lưu exception vào job status, email hoặc webhook public không?
10. Client/editor có chỉ nhận diagnostics của template **thuộc quyền mình** không?
11. Frontend có render public error message bằng `innerHTML` không?
12. Status/cache/error proxy có làm rò thêm thông tin không?
13. Negative tests có kiểm **response cuối cùng và zero unexpected side effects** không?

### 29.2. Kiểm exception causes và lỗi bọc lồng nhau

Một `TemplateError` có thể bọc lỗi SQL/URL/file. Nếu handler truy cập `cause.message` hoặc `innerError` để “hữu ích hơn”, có thể lộ hệ thống phía dưới. Không đưa nested causes/stack vào public response.

### 29.3. Không dựa vào format exception hiện tại

Nâng cấp framework có thể đổi message từ “Render failed” thành “Failed in template path X line Y”. **Không bao giờ dùng raw message làm public error contract**; mapping qua reason code mới bền vững.

## 30. Case study: lỗi render hóa đơn làm lộ cấu trúc backend

Một sản phẩm SaaS cho khách xem hóa đơn qua `GET /invoices/{id}/html`. Server dùng template nội bộ, truyền vào một object `invoice`, thông tin người xem và các formatters.

### 30.1. Luồng có vấn đề

~~~text
Client requests invoice ID
  -> controller loads invoice from repository
  -> invoice.html template
  -> helper paymentLabel(invoice.payment)
  -> helper throws exception containing internal field name
  -> handler returns "<pre>" + exception.stack + "</pre>"
~~~

Một lỗi helper có thể không liên quan đến SSTI, nhưng response sẽ lộ **đường dẫn, template file, line, helper name và cả field name nhạy cảm**. Nếu stack/message được lấy một phần từ `invoice.payment` hoặc input client, việc chèn vào HTML bằng string còn có thể thành **XSS qua error page**.

### 30.2. Kiểm soát tối thiểu cần có

1. Xác thực actor và **authorize invoice theo tenant/resource** trước render.
2. Template source do server chọn, không ghép path từ `id`/`theme`.
3. Context DTO chỉ chứa fields mà trang được phép hiển thị; không chứa raw payment token.
4. Helpers không truy cập arbitrary service object do template lựa chọn.
5. Render-before-send khi hợp lý, có output/time budget.
6. Bắt lỗi và map sang `DOCUMENT_RENDER_UNAVAILABLE`, **không copy exception message**.
7. Gửi HTML fallback tĩnh với HTTP status phù hợp.
8. Ghi log với request ID, operation label và reason code; không raw invoice/context.
9. Đảm bảo API/GraphQL/job status hoặc email thông báo không xuất stack qua đường khác.
10. Thêm regression test cho helper failure, cache headers và zero raw error details.

### 30.3. Khi user có quyền chỉnh template hóa đơn riêng

Bài toán thay đổi: user có thể cần dòng/cột lỗi trong source template do chính họ tạo. Điều đó **không cấp quyền** xem server partials hoặc context bí mật. Dùng editor/preview endpoint tách biệt với live invoice endpoint, sample data, template capabilities hạn chế và authorization theo template ID/version.

### 30.4. Bằng chứng kiểm thử

Cho một fake helper ném exception chứa marker nội bộ:

~~~text
marker = "INTERNAL_TEMPLATE_PATH_DO_NOT_DISCLOSE"
~~~

Gọi endpoint bằng client test, kiểm:

- Response không chứa marker, exception class, path hoặc stack.
- HTTP status và Content-Type đúng; no-store khi phù hợp.
- User không có quyền không thể ép lookup/render invoice thuộc tenant khác.
- Log restricted có request ID và reason code; không chứa marker hoặc raw context.
- Khi helper lỗi, hệ thống không tự bật raw template mode hoặc retry vô hạn.
- Frontend hiển thị error code như text, không HTML.

Đây là **test với dữ liệu giả**, không cần chạy SSTI payload để chứng minh confidentiality của error path.

## 31. Ma trận kiểm thử không lộ template detail

| Nguồn/lỗi | Tình huống kiểm thử | Kết quả cần chứng minh |
| --- | --- | --- |
| Missing template | Tên template server-owned bị thiếu | Public error chung, không loader search paths. |
| Missing partial | Include không tồn tại | Không tiết lộ partial/layout paths. |
| Template syntax | Biểu thức lỗi trong artifact nội bộ | Không trả source/line/AST cho public user. |
| Undefined variable | Template dùng field không tồn tại | Không lộ context keys hoặc object class. |
| Helper exception | Helper ném lỗi có raw SQL | Không phản chiếu query/DB credentials. |
| Upstream network | Helper fetch lỗi URL nội bộ | Không lộ hostname/headers/token. |
| File permission | Loader không đọc được template asset | Không lộ filesystem path hoặc OS permission details. |
| Custom filter | Filter có exception marker | Không đưa marker vào body/cache headers. |
| Generic 500 | Exception không thuộc TemplateError | Outer error pipeline vẫn trả thông báo chung. |
| Error handler failure | Fallback path ném exception | Không tạo recursion, không public traceback. |
| Response committed | Partial HTML đã stream, rồi lỗi | Không append stack vào body. |
| SSR component | Error boundary nhận stack | Fallback không hiển thị stack/source map. |
| Debug flag | Client gửi `debug=1` | Không bật interactive debugger. |
| Debug header | Client gửi `X-Debug: true` | Không tăng detail nếu thiếu quyền thực sự. |
| Production overlay | Framework chạy production | Không public dev overlay/code frames. |
| HTML error sink | API error chứa markup-like text | Frontend dùng escaped text, không raw HTML. |
| JSON error | API trả JSON thất bại | Không có `stack`, `path`, `templateSource`. |
| Problem Details | `detail`/extensions | Không copy raw exception. |
| GraphQL errors | Resolver/template processing lỗi | Không đưa stack/context vào `extensions`. |
| Job status | Worker tạo PDF thất bại | Public job error chỉ có code và ID. |
| Email failure | Worker gửi email không được | Email/webhook không chứa raw template error. |
| Authorization | Tenant A truy vấn template của B | Không có diagnostics/source của B. |
| Missing vs hidden | Hai trạng thái existence nhạy cảm | Public responses theo policy nhất quán. |
| User editor | User-owned template sai syntax | Chỉ trả sanitized/bounded line/column thuộc quyền. |
| Server partial in editor | Lỗi phát sinh từ internal include | Không lộ server partial source. |
| Preview context | User chỉnh template nhận mock data | Không thể xem live secrets/service objects. |
| Context logging | Context chứa fake token marker | Log không ghi marker. |
| APM collection | Agent capture arguments/locals | Secret fields không được thu thập. |
| Trace access | User không có quyền support | Không mở internal diagnostics bằng request ID. |
| Log forging | Message chứa newline/control chars | Structured logger không tạo records giả. |
| Error storm | Nhiều malformed previews | Rate/error telemetry bounded. |
| Cache | 500 trên endpoint cá nhân hóa | Không public-cache nhầm error. |
| Redirect | Error được chuyển trang | Không đưa raw exception vào URL query. |
| CSP | Trang lỗi render trong browser | CSP phù hợp; không coi CSP thay encoding. |
| Code upgrade | Framework thay exception formatting | Public response vẫn ổn định. |
| Third-party library | Renderer/logger đổi defaults | Tests phát hiện raw stack/arguments bị mở. |
| Multi-consumer | Web, admin, PDF, email dùng cùng data | Mỗi error channel có contract đúng. |

### 31.1. Positive tests cũng quan trọng

- Người dùng thấy thông báo tiếng Việt dễ hiểu, không phải trang trắng.
- Request ID được truyền đúng và có thể tìm trong hệ thống hỗ trợ.
- API clients nhận mã lỗi ổn định để hiển thị/retry phù hợp.
- User **được phép edit template** vẫn nhận syntax feedback của nguồn **do mình sở hữu**.
- Lỗi thật được metrics/logs nội bộ ghi nhận mà không phải mở lại debug ở production.
- Không có retry storm hoặc vô hạn error-handler recursion.

### 31.2. Assert body không đủ

Một lỗi có thể không lộ trong HTML body nhưng xuất hiện ở **Response headers, redirect Location, cookies, GraphQL extensions, SSE events, log records, APM hoặc job status**. Integration tests cần kiểm **các kênh liên quan đến chức năng đang review**.

### 31.3. Kiểm lỗi ở trước/sau commit

Dùng test fixture render failure **trước khi gửi bytes** và failure **sau khi streaming đã bắt đầu**. Với lỗi trước commit, kỳ vọng generic status/body; với lỗi sau commit, không thể thay status nhưng cần **không appending raw diagnostics và cleanup**.

## 32. Unit tests: kiểm public error mapping không phản chiếu exception

Hãy tách **logic tạo public error contract** thành hàm nhỏ, có thể test với exception giả chứa dữ liệu nhạy cảm. Ví dụ Python data-only:

~~~python
from dataclasses import dataclass

PUBLIC_MESSAGES = {
    "DOCUMENT_RENDER_UNAVAILABLE": (
        "Không thể tạo tài liệu lúc này."
    ),
    "INVALID_DOCUMENT_OPTIONS": (
        "Tùy chọn tài liệu không hợp lệ."
    ),
}

@dataclass(frozen=True)
class PublicError:
    code: str
    message: str
    request_id: str

def safe_public_error(
    code: str,
    request_id: str
) -> PublicError:
    # Caller phải phân loại lỗi bằng server-owned code.
    if code not in PUBLIC_MESSAGES:
        code = "DOCUMENT_RENDER_UNAVAILABLE"

    # Correlation ID do trusted server middleware cấp.
    if (type(request_id) is not str or
        len(request_id) > 64 or
        not request_id.isascii() or
        not request_id.isalnum()):
        raise ValueError("Invalid server correlation ID")

    return PublicError(
        code=code,
        message=PUBLIC_MESSAGES[code],
        request_id=request_id,
    )
~~~

### 32.1. Unit tests cơ bản

~~~python
def test_public_error_has_no_technical_details():
    fake_internal_exception = RuntimeError(
        "INTERNAL_TEMPLATE_PATH_DO_NOT_DISCLOSE " +
        "/srv/app/templates/invoice.html " +
        "secret_token=FAKE_SECRET"
    )

    response = safe_public_error(
        "DOCUMENT_RENDER_UNAVAILABLE", "reqabc123"
    )
    payload = {
        "error": {
            "code": response.code,
            "message": response.message,
            "requestId": response.request_id,
        }
    }

    rendered = str(payload)
    assert "INTERNAL_TEMPLATE_PATH" not in rendered
    assert "/srv/app/templates" not in rendered
    assert "FAKE_SECRET" not in rendered
    assert str(fake_internal_exception) not in rendered

def test_unknown_code_maps_to_safe_default():
    response = safe_public_error(
        "org.example.jinja2.TemplateError", "reqabc123"
    )
    assert response.code == "DOCUMENT_RENDER_UNAVAILABLE"

def test_untrusted_request_id_is_rejected():
    for candidate in (
        "line1\nline2",
        "../../trace",
        "contains space",
        "",
        "A" * 65,
    ):
        try:
            safe_public_error(
                "DOCUMENT_RENDER_UNAVAILABLE", candidate
            )
        except ValueError:
            pass
        else:
            raise AssertionError("Unsafe ID should be rejected")
~~~

### 32.2. Giới hạn của ví dụ

- `fake_internal_exception` là **test fixture**, không phải input chuyển vào mapper; đó chính là đặc tính muốn chứng minh.
- Logic ví dụ không tạo HTTP response, status, headers hoặc logs; integration tests vẫn phải kiểm controller/error handler.
- `request_id` do server cấp nên tránh tự lấy header request chưa kiểm; validation ở ví dụ bổ sung defense in depth, không thay provenance.
- Một plain dataclass không phải HTML encoder; nếu hiển thị `message` hoặc ID trong HTML, vẫn dùng **text sink/escaped interpolation**.

### 32.3. Test with spies/mocks

Khi template syntax lỗi hoặc user không có quyền, cần test **số lượt gọi service/DB** và output. Không chỉ assert response 500. Với user không có quyền xem template, **không render source rồi mới quyết định cấm**.

### 32.4. Không đưa payload khai thác thật vào production test

Có thể chứng minh lỗi không lộ bằng một **marker nội bộ giả** trong exception. Không cần đưa SSTI gadget, live secret hoặc user PII vào test. Với giới hạn resource/DoS, dùng fixtures có hard budgets ở lab/staging.

## 33. Quy trình xử lý sự cố khi đã lộ template detail

### 33.1. Phát hiện và xác định kênh lộ

Một báo cáo có thể là:

- Screenshot từ browser hiển thị stack/code frame.
- JSON/GraphQL error có template path.
- Job status hoặc email/webhook chứa context.
- APM/logging tự động thu secrets.
- CDN/proxy error page lộ upstream details.

Xác định **URL/operation, thời gian, environment, user scope và engine/framework version**. Không sao chép nguyên secret vào ticket/chat hoặc log mới.

### 33.2. Khoanh vùng ban đầu

1. Vô hiệu hóa public debug overlay/interactive console nếu còn bật.
2. Bật generic error mapping hoặc static fallback ở vị trí đúng.
3. Chặn xuất raw `message`/`stack`/`context` ra response.
4. Nếu trace có PII/tokens, **giới hạn quyền xem và retention** của kênh đã lưu.
5. Nếu có nghi vấn SSTI, **đánh giá template source provenance và privileges**, không chỉ che lỗi.
6. Throttle những requests liên tục gây lỗi và bảo đảm logs không bị phình quá mức.

### 33.3. Xác định mức độ tác động

- Lộ đường dẫn/framework metadata, hay đã lộ PII/secrets thật?
- Nội dung có chứa data của tenant/user khác?
- Có thông tin hỗ trợ SSRF, path traversal, SSTI hoặc privilege escalation?
- Lỗi xảy ra trước hay sau commit/streaming?
- CDN, browser, proxy, APM, logs hoặc webhook đã lưu/copy response chưa?
- Có dấu hiệu attacker dùng feedback lặp lại hoặc thao tác khác theo sau không?

### 33.4. Secret rotation và hỗ trợ nạn nhân

Nếu credentials/tokens thực sự đã lộ, cần **thu hồi/rotate** theo quy trình của tổ chức, xem xét session invalidation và điều tra truy cập ngoài quyền. Không tự khẳng định chỉ vì response đã đổi thành generic là secrets cũ an toàn trở lại.

### 33.5. Khắc phục bền vững

Sửa tận gốc **input-to-template boundary**, helper/context policy, safe fallback, logging/APM configuration và output sinks. Tạo regression tests trên **response thực, stored job status và monitoring**, không chỉ test một hàm xử lý lỗi.

### 33.6. Hậu kiểm

Báo cáo sự cố nên ghi root cause, lộ dữ liệu gì, ai có thể truy cập, thời gian tồn tại, cách phát hiện, kiểm soát đã hoạt động và kế hoạch tránh tái diễn. Không đưa raw secrets vào báo cáo rộng rãi.

## 34. Những ngộ nhận phổ biến

**“Template exception chỉ chứa một message ngắn.”** Không. Engine/framework có thể thêm path, line, source frame, nested cause hoặc context.

**“Trả `error.message` an toàn vì đã qua JSON serializer.”** Không. JSON serializer bảo vệ JSON syntax, không bảo vệ tính bí mật của nội dung.

**“Escape stack trace thành HTML entities là không còn lộ thông tin.”** Không. Stack vẫn hiện dưới dạng text; đây là confidentiality leak, không nhất thiết phải là XSS.

**“Một HTTP 500 có stack là bình thường.”** Không ở public endpoint. Client cần error contract, không cần implementation internals.

**“Ẩn stack trace sẽ sửa SSTI.”** Không. Nếu user input vẫn được compile thành template source hoặc context có capabilities nguy hiểm, nguyên nhân vẫn tồn tại.

**“TemplateNotFound không nhạy cảm vì chỉ là tên file.”** Không luôn. Nó có thể tiết lộ internal paths, tenant artifacts hoặc feature names chưa công khai.

**“Mọi user được quyền preview đều xem được helper context.”** Không. Quyền chỉnh **mẫu mình sở hữu** khác quyền xem server source, customer PII hoặc secrets.

**“Debug=1 ở query parameter là đủ phân quyền debug.”** Không. Client tự đặt flag không chứng minh quyền.

**“Đặt DEBUG=false chắc chắn không còn trace.”** Không. Framework, middleware, SSR overlays, proxy và APM có thể có các kênh độc lập.

**“Error page dùng cùng template engine luôn an toàn.”** Không. Nếu engine đang lỗi, error template có thể lỗi tiếp; cần last-resort static fallback.

**“Bắt mọi exception rồi trả 200 và chữ có lỗi là an toàn.”** Không. Status sai có thể khiến cache, monitoring và client hiểu nhầm kết quả.

**“Nếu response đã stream, có thể đổi lại status 500.”** Không sau commit. Cần protocol-level error handling/cleanup, không append traceback.

**“Không lộ trong response nghĩa là không lộ ở đâu.”** Không. Stack có thể nằm trong logs, APM, emails, job status hoặc GraphQL extensions.

**“Log nội bộ có thể chứa mọi thứ.”** Không. Internal logs vẫn có RBAC, retention, nhiều người dùng và third-party agents; cần data minimization.

**“Redact bằng regex các tên password/token là đủ.”** Không. Secret có thể xuất hiện ở key không quen thuộc hoặc nested values. Hạn chế thu thập là phòng vệ tốt hơn.

**“Exception class name nên là public error code.”** Không. Nó ràng buộc API vào framework và tiết lộ implementation.

**“Nếu HTML fallback không có script thì không cần cache policy.”** Không. Error page và upstream responses vẫn phải có status/headers phù hợp, nhất là trong luồng cá nhân hóa.

**“Correlation ID là quyền truy cập trace.”** Không. ID chỉ giúp lookup; trace cần authorization độc lập.

**“Error có phần syntax của template user sở hữu thì phải giấu hết.”** Không nhất thiết. User editor có thể nhận line/column và feedback **giới hạn theo quyền và source của họ**, không lộ server partial/context.

**“Lỗi syntax nên retry tới khi thành công.”** Không. Với cùng source, syntax failure thường deterministic; retry tạo tải không cần thiết.

**“Đổi exception message chung sẽ sửa lộ thông tin cũ.”** Không. Trace/response đã được cache, logs hoặc webhook trước đó cần đánh giá, thu hồi và cleanup phù hợp.

**“Không có SSTI nghĩa là lỗi template công khai vô hại.”** Không. Confidentiality/stack disclosure và log XSS có thể tồn tại độc lập với SSTI.

**“GraphQL extensions có thể chứa full debug object vì client là lập trình viên.”** Không. Extensions public vẫn là dữ liệu gửi cho client, cần allowlist.

**“Email/PDF renderer không cần error policy web.”** Không. Worker errors có thể xuất qua job status, email, logs, webhooks và admin UI.

## 35. Checklist trước khi merge

1. **Source:** Template source, template ID và data context có thể bị ai điều khiển?
2. **Scope:** Actor có quyền xem/sửa/preview template được chọn không?
3. **Selection:** Chỉ dùng allowlist hoặc authorized stored template ID, không raw path?
4. **Context:** Không truyền session/config/db/service objects khi không cần?
5. **Secret minimization:** Render context không có tokens/PII ngoài mục đích?
6. **Engine boundaries:** Untrusted data không được compile như source/expression?
7. **Autoescaping:** Template HTML dùng đúng contextual escaping?
8. **Error classes:** Có phân biệt input/authorization/internal/dependency failures?
9. **Public code:** Client nhận stable business error code, không engine class?
10. **Public message:** Không chứa raw exception message/cause/stack?
11. **Template paths:** Không lộ file/partial/loader search paths?
12. **Source frames:** Không lộ template source, line/AST ở public endpoint?
13. **Editor scope:** Chỉ trả diagnostics của user-owned template, bounded theo quyền?
14. **Fallback:** Last-resort page độc lập engine/DB/network?
15. **Error handler recursion:** Có test fallback và logger error?
16. **Response commit:** Streaming failure không append stack và có cleanup?
17. **Status:** 4xx/5xx đúng semantics, không trả 200 giả?
18. **Headers:** Content-Type, Cache-Control, nosniff và proxy policy phù hợp?
19. **URL redirects:** Không đưa raw error message vào query string?
20. **JSON:** Serializer chỉ chứa approved fields; không `vars(exc)`/spread error?
21. **GraphQL:** `errors.message/extensions` được mask, không chứa exception object?
22. **Frontend:** Error message đi qua text sink, không `innerHTML`?
23. **SSR:** Không có dev overlay hoặc component stack public?
24. **Production debug:** Không interactive debugger hoặc source code frame?
25. **APM:** Không tự thu headers/body/locals/context có secrets?
26. **Logging:** Structured allowlist fields, không raw request/stack theo mặc định?
27. **Log security:** RBAC, tenant segmentation, retention, redaction và audit?
28. **Log amplification:** Rate/cost budget cho errors/telemetry?
29. **Background jobs:** Public status/webhook/email không chứa internal diagnostics?
30. **PDF renderer:** Error không lộ filesystem/network URLs/credentials?
31. **Retry:** Deterministic template errors không bị retry storm?
32. **Resource budget:** Rendering, output size, preview rate và worker cancellation bounded?
33. **Authorization:** Không lộ existence của resource qua chi tiết lỗi ngoài policy?
34. **Parser/formatter upgrades:** Có regression tests khi framework exception format đổi?
35. **Negative tests:** Marker nội bộ không xuất ở body/headers/logs/job status?
36. **Positive tests:** User thấy thông điệp hữu ích và support tra được request ID?
37. **Incident readiness:** Có quy trình quay vòng secret, cache cleanup và triage?
38. **Ownership:** Public error contract và restricted diagnostics có người chịu trách nhiệm?

## 36. Câu hỏi tự đánh giá

**Câu 1.** “Không lộ template detail” thực chất bảo vệ thông tin gì?

**Trả lời:** Bảo vệ path/source/line/AST, framework internals, stack, helper exceptions, render context và những secrets/PII có thể xuất hiện khi template lỗi. Client nhận mã lỗi an toàn thay vì thông tin nội bộ.

**Câu 2.** Tại sao dùng HTML escaping để hiển thị stack trace vẫn không đủ?

**Trả lời:** Encoding có thể tránh việc stack bị parse như HTML, nhưng nội dung stack vẫn được người dùng đọc. Đây là rò rỉ thông tin, độc lập với XSS.

**Câu 3.** Một lỗi Jinja2 được catch và trả “Render failed” đã chứng minh không có SSTI chưa?

**Trả lời:** Chưa. Phải kiểm liệu data có bị compile như template source, helpers/context có capabilities mạnh và template được chọn theo input như thế nào. Error masking chỉ che feedback.

**Câu 4.** Vì sao error page cuối cùng nên là static artifact?

**Trả lời:** Nếu chính template engine/DB/helper đang lỗi, tiếp tục render error template bằng dependency ấy có thể gây recursion/stack leak. Static fallback giảm dependency và giữ phản hồi ổn định.

**Câu 5.** Một khách không có quyền xem template ID của tenant khác có thể nhận “line 42 of B's template” không?

**Trả lời:** Không. Diagnostics source/line chỉ dành cho đúng editor/resource có quyền, còn unauthorized requests phải theo policy che existence/authorization.

**Câu 6.** HTTP 500 đã gửi đi thì có đổi thành 200 hoặc 503 sau streaming failure không?

**Trả lời:** Không thể đổi HTTP status đã commit. Hãy dùng protocol-level error/close/cleanup, không append raw stack.

**Câu 7.** Vì sao raw `exception.message` không nên đi vào GraphQL `extensions`?

**Trả lời:** `extensions` cũng là response gửi cho client. Nó có thể lộ template path/source, internal SQL/URLs hoặc PII; chỉ dùng allowlisted code/metadata an toàn.

**Câu 8.** Nếu người dùng được quyền tạo email template của họ, có phải giấu mọi syntax feedback không?

**Trả lời:** Không nhất thiết. Có thể trả lỗi dòng/cột của source mà actor được quyền xem, bounded, nhưng không tiết lộ server includes, privileged context hoặc raw engine stack.

**Câu 9.** Vì sao log nội bộ không nên tự lưu toàn bộ render context?

**Trả lời:** Context có thể chứa token/PII/objects, log có người truy cập và thời gian lưu khác ứng dụng; việc thu thập quá mức tạo thêm disclosure surface và tăng chi phí.

**Câu 10.** Test nào xác minh handler không lộ template path?

**Trả lời:** Dùng một fake exception chứa marker/path giả, trigger endpoint thực, xác nhận response body/headers, JSON/GraphQL/job status và những logs public không chứa marker; đồng thời xác nhận error status/mã lỗi đúng.

**Câu 11.** Client gửi `debug=true` có thể được cấp quyền xem traceback không?

**Trả lời:** Không chỉ nhờ flag. Debug diagnostics cần trusted identity, authorization, môi trường hạn chế và audit; production public endpoints không tự mở debug mode theo request input.

**Câu 12.** Khi phát hiện lộ token qua template error, đổi response chung có đủ không?

**Trả lời:** Không. Cần thu hồi/rotate token, rà nơi đã lưu như cache/APM/logs/webhooks, điều tra truy cập và sửa nguyên nhân trong render context/error pipeline.

## 37. Ghi nhớ

**Không lộ template detail** là yêu cầu đối với mọi đường xử lý lỗi khi template loading, parsing, compiling, rendering hoặc helper execution thất bại. Người dùng chỉ nhận **thông báo nghiệp vụ và mã lỗi ổn định**, trong khi source/paths/line numbers, stack traces, render contexts và secrets được giữ ngoài các kênh public. Diagnostics nội bộ cũng cần **data minimization, RBAC, retention, audit và quota**, không phải nơi tự động trút mọi exception object.

**Thứ tự thiết kế đúng:** xác thực và phân quyền resource/template → chỉ chọn source template đã được phép → truyền DTO/context tối thiểu → giới hạn render work → khi thất bại, phân loại và map sang public code → trả static fallback/JSON có status/headers phù hợp → ghi telemetry giảm thiểu vào kênh restricted → cleanup, bounded retry và hồi quy. Nếu data có thể bị engine hiểu thành template source hoặc code, phải **sửa injection boundary**, không chỉ che lỗi.

Điều này thực hiện nguyên tắc của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu chưa được tin cậy không được tự quyết định cú pháp, khả năng thực thi hay quyền của interpreter; và thông tin lỗi không được vô tình biến thành một kênh làm lộ chính những ranh giới cần bảo vệ.**
