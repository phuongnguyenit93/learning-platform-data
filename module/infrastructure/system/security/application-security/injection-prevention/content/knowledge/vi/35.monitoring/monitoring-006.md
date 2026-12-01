# XSS payload detection: Giám sát và phát hiện dấu hiệu Cross-Site Scripting theo ngữ cảnh

## 1. XSS payload detection là gì?

**XSS payload detection** là việc thu thập và phân tích tín hiệu để phát hiện **đầu vào, đầu ra hoặc hành vi trình duyệt có khả năng liên quan đến Cross-Site Scripting (XSS)**. Mục tiêu không chỉ là tìm một chuỗi trông giống thẻ HTML, mà là hỗ trợ trả lời những câu hỏi an ninh có thể kiểm chứng:

- Có dữ liệu ít tin cậy nào đang đi tới **HTML, JavaScript, URL, CSS hoặc DOM sink** có khả năng diễn giải như cú pháp không?
- Một cơ chế như **WAF, application validation, CSP, Trusted Types hoặc sanitizer** đã từ chối thao tác nào?
- Có dấu hiệu request đang thăm dò nhiều ngữ cảnh, hoặc một bản ghi stored content được phát tán tới nhiều người xem?
- Tín hiệu đó là **attempt, policy violation, vulnerable code path hay XSS thành công**?
- Có thể khoanh vùng route, component, template, tenant và phiên bản phần mềm liên quan **mà không lưu raw payload/PII** không?

Trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, lỗ hổng injection xuất hiện khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong chương **Monitoring**, XSS payload detection là lớp **phát hiện/điều tra** bổ sung cho việc thiết kế **safe sinks, context-aware encoding, sanitization, CSP, Trusted Types và authorization**.

> **Bất biến:** Không được coi “không thấy payload” là bằng chứng không có XSS, và cũng không được coi “thấy payload” là bằng chứng mã đã chạy. Detection phải mô tả **đã quan sát điều gì, ở đâu, với độ tin cậy nào**.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **reflected, stored và DOM-based XSS**, cùng các tín hiệu đặc thù.
2. Thiết kế pipeline phát hiện ở **edge, API, renderer, browser, CSP reporting và logging**.
3. Nhận diện vì sao **regex trên raw strings** có nhiều false positives và false negatives.
4. Giải thích **HTML/URL/Unicode parsing, decoding order, canonicalization và nested contexts**.
5. Xây dựng **structured event schema** với request ID, route, field, sink, reason code và hạn chế dữ liệu nhạy cảm.
6. Dùng **CSP violation reports** và **Trusted Types enforcement** đúng mức, không suy diễn quá khả năng.
7. Viết detection rule an toàn, có kiểm thử, bounded, không phát tán executable payloads.
8. Triage alert bằng bằng chứng dữ liệu thật đi vào sink, browser behavior và tác động theo user/tenant.
9. Thiết kế response playbook, regression tests, metrics và cách xử lý tín hiệu khi scanner hoặc thư viện bị nâng cấp.

## 2. Detection khác prevention và verification như thế nào?

| Hoạt động | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Prevention** | Làm sao không cho text trở thành code/HTML? | Dùng `textContent` thay `innerHTML`, autoescape, URL allowlist. |
| **Detection** | Có tín hiệu nào gợi ý đang bị thử hoặc có đường truyền dữ liệu nguy hiểm? | WAF rule match, CSP violation, unsafe-sink telemetry. |
| **Verification** | Có chứng cứ dữ liệu chưa tin cậy thật sự tạo DOM/cú pháp/hành vi ngoài ý định? | Test trình duyệt xác nhận element bất ngờ hoặc policy violation ở sink. |
| **Investigation** | Đầu vào từ đâu, đi qua code nào, ảnh hưởng ai? | Liên kết request ID, object ID, component, deployment. |
| **Response** | Cô lập, sửa nguyên nhân và kiểm tác động ra sao? | Disable unsafe HTML path, sanitize/quarantine stored content. |

### 2.1. Một request đáng ngờ không đồng nghĩa XSS thành công

~~~text
POST /comments
body.text = "<b>example</b>"
~~~

Nội dung trên có thể là ví dụ kỹ thuật trong một bài viết hợp lệ. Nếu server lưu như text và browser hiển thị bằng `textContent`, nó **không phải XSS chỉ vì có ký tự `<` và `>`**.

Ngược lại, một XSS đã được tạo bởi **lỗi DOM logic hoặc template/helper** có thể không để lại một dấu hiệu raw request tương ứng trong WAF log.

### 2.2. CSP report không nhất thiết chứng minh khai thác

CSP violation có thể được tạo bởi browser extension, script của bên thứ ba, cấu hình deployment lỗi hoặc input ác ý. Nó là **tín hiệu về chính sách trình duyệt**, không phải bằng chứng tự động về malicious actor hay data exfiltration.

### 2.3. Không lấy detection thay việc sửa sink

Nếu code đang thực thi:

~~~javascript
// KHÔNG NÊN nếu value đến từ user.
panel.innerHTML = value;
~~~

thì thêm WAF rule không chứng minh mọi biến thể XSS bị chặn. Sửa đúng là **dùng text sink hoặc HTML sanitizer theo chính sách**; detection giúp tìm đường bị ảnh hưởng và kiểm hồi quy.

## 3. Threat model của monitoring XSS

### 3.1. Nguồn dữ liệu ít tin cậy

- URL query/hash, request form/JSON, HTTP headers được hiển thị về sau.
- Comment, review, profile, chat message, CMS rich text và file metadata.
- Partner APIs, imported CSV/JSON, webhook body và sự kiện trong queue.
- Client storage, `postMessage`, browser referrer và dữ liệu từ extension.
- Log/search events, error messages hoặc stack traces được đưa lên dashboard.
- Template snippets, HTML-to-PDF input, Markdown và nội dung do AI sinh.

**Stored data không tự là trusted.** Một string từ DB có thể ban đầu do user nhập; khi được đưa vào dashboard quản trị, phạm vi người bị ảnh hưởng có thể khác người gửi ban đầu.

### 3.2. Các sinks cần quan sát

| Sink | Vì sao quan trọng? | Cách phòng vệ ưu tiên |
| --- | --- | --- |
| `textContent`, text node | Hiển thị text, thường không parse HTML. | Giữ data-only; kiểm những consumer tiếp theo. |
| `innerHTML`/`outerHTML` | HTML fragment parser có thể tạo markup mới. | Tránh hoặc dùng sanitizer/TrustedHTML được duyệt. |
| `insertAdjacentHTML` | Chèn HTML source vào DOM. | Tránh raw user HTML. |
| `document.write` | Đưa string vào HTML document parser. | Không dùng với input chưa tin cậy. |
| JSX/raw template, `v-html` | Escape hatch của UI frameworks. | Render text hoặc sanitized rich HTML. |
| `href`, `src`, `srcdoc` | URL navigation, tải resource, embedded document. | Scheme/origin/resource policy và sandbox. |
| Inline handler/`eval` | Chuỗi được hiểu như JS source. | Handler/function cố định, không eval. |
| `style.cssText`/CSS sources | Cho data đi vào CSS grammar. | Property/value allowlist. |
| SSR/html email/PDF | Server render hoặc browser khác tiếp nhận HTML. | Autoescape/sanitize + renderer isolation. |

Một detector thấy chuỗi `<svg` trong request **không biết** dữ liệu đó có được đưa tới bất kỳ sink nào trong bảng. Vì vậy cần correlation giữa nguồn, object và **đường render thực tế**.

### 3.3. Mục tiêu tấn công và tác động

XSS có thể dẫn tới hành động dưới session của người xem, đọc hoặc sửa DOM, giả giao diện, điều khiển request đến những API mà page được phép gọi, hoặc tiếp cận dữ liệu hiển thị trên trang. Không phải XSS nào cũng có khả năng lấy cookie: `HttpOnly`, origin policy và CSP ảnh hưởng capabilities. Cần đánh giá **quyền của người xem, origin, dữ liệu trên trang và các browser controls** thay vì suy luận tác động chỉ từ một payload string.

## 4. Phân biệt reflected, stored và DOM-based XSS khi phát hiện

### 4.1. Reflected XSS

~~~text
User-supplied query parameter
  -> server inserts into HTML response
  -> browser parses response
~~~

Tín hiệu có thể là request parameters đáng ngờ, một route tạo `text/html` và output encoding sai. Nhưng **chỉ nhìn raw request không đủ**: cần kiểm kết quả server render và HTML context.

### 4.2. Stored XSS

~~~text
Write request -> database/CMS/queue -> later read
  -> admin/customer page -> DOM/HTML sink
~~~

Tín hiệu input có thể xuất hiện **nhiều giờ hoặc nhiều tháng trước** một browser violation. Cần kết nối **stored object ID/version, original write event, readership và consumer component** để tìm nguồn thật. Đừng tự suy rằng browser của người báo cáo là nguồn phát tán.

### 4.3. DOM-based XSS

~~~text
location.hash / postMessage / storage / API response
  -> client-side transformations
  -> unsafe DOM sink
~~~

Server có thể trả HTML shell hoàn toàn bình thường; request body WAF không chứa chuỗi tấn công trong dạng mong đợi. DOM sink instrumentation, browser tests, Trusted Types violations và source-to-sink analysis thường có giá trị cao hơn regex gateway.

### 4.4. Cùng một source có thể ảnh hưởng nhiều consumer

Một tên sản phẩm có thể đi tới web SPA, SSR, email HTML, admin dashboard, mobile WebView và PDF renderer. Cần phát hiện theo **consumer context và phiên bản**: việc web SPA dùng `textContent` an toàn không chứng minh admin dashboard không dùng raw HTML.

## 5. Pipeline tín hiệu: từ edge đến browser

~~~mermaid
flowchart LR
  U["Browser / API client"] --> W["Edge / WAF"]
  W --> A["API + schema / sanitizer"]
  A --> D[("Storage / queue")]
  D --> R["SSR / frontend"]
  R --> B["Browser DOM + CSP/TT"]
  W --> E["Security event collector"]
  A --> E
  R --> E
  B --> E
  E --> P["Normalize + redact + deduplicate"]
  P --> C["Correlate request/object/sink"]
  C --> T["Triage + alert + investigation"]
  T --> F["Fix source-to-sink boundary"]
~~~

### 5.1. Tín hiệu từ edge/WAF

- Rule category hoặc rule ID liên quan XSS.
- Request route/method và nguồn đã được bảo vệ quyền riêng tư.
- Action `log`, `challenge`, `block` hoặc `allow`.
- Count/tần suất, nhóm request IDs, bot-like repetition.
- Không mặc định ghi full raw body vào centralized logs.

**WAF nhìn thấy request**, nhưng có thể không biết template/DOM sink hay quyết định authorization ở backend. WAF block có thể là false positive; WAF allow không chứng minh safe output.

### 5.2. Tín hiệu từ ứng dụng

- Validation reject vì field không đúng data contract.
- Sanitizer loại bỏ markup/attribute theo policy đã định.
- Attempt gọi raw HTML helper với source chưa trusted.
- Template render lỗi khi xử lý field/object cụ thể.
- Mã path route/component/DTO-field được server định nghĩa.
- Bounded detection rule match theo **field classification**, không lặp raw payload.

### 5.3. Tín hiệu từ trình duyệt

- CSP violation reports từ policy report-only hoặc enforced.
- Trusted Types violation khi gán plain string vào protected sinks.
- Runtime/client error gần một renderer hoặc markup parser.
- Component-level telemetry **được phép thu thập** về unsafe sink call.
- Security regression tests có DOM structure assertions.

### 5.4. Tín hiệu từ hệ thống lưu trữ/worker

Một nội dung stored có thể được sửa bởi editor ít quyền rồi phát tán qua notifications. Với nguồn này, nên ghi **content ID/version/hash hoặc record revision**, tenant/workflow đã được xác thực, sanitizer policy version và danh sách consumer class, không dump toàn bộ body.

### 5.5. Mỗi tầng có điểm mù

Nếu edge nhìn thấy text `&lt;...&gt;`, browser có thể chỉ hiển thị text; ngược lại một đoạn JS tự gọi `innerHTML` với data từ localStorage có thể không có WAF XSS match nào. Một hệ detection tốt dùng **nhiều loại tín hiệu có bổ sung cho nhau**, không cộng hết chúng như bằng chứng độc lập tuyệt đối.

## 6. Nhận biết dấu hiệu cú pháp mà không đồng nhất với exploit

### 6.1. Dấu hiệu tham khảo

Một số nhóm token đáng chú ý **khi xuất hiện trong field vốn chỉ được chứa plain text/ID**:

- Tag-like markup như `<tag>` hoặc closing tags.
- Attribute names có ý nghĩa hành vi, ví dụ bắt đầu bằng `on` trong **HTML attribute grammar**.
- URL schemes khác danh sách cho phép ở **URL-bearing sink**.
- Strings có khả năng đóng HTML comment, quoted attribute hoặc script element **trong parser context tương ứng**.
- HTML entity/percent encoding bất thường hoặc nested encodings tại input không chấp nhận.
- Hành vi chuyển dữ liệu sang **raw HTML sink hoặc code evaluation**.

**Đây chỉ là hints**, không phải một bộ payload đầy đủ hay danh sách ký tự cấm chung. Một blog dạy HTML có thể chứa tất cả dấu hiệu trên một cách hợp lệ.

### 6.2. Vì sao chỉ tìm `<script>` là không đủ?

XSS không đòi hỏi một thẻ `script` nguyên văn trong HTTP request: có nhiều browser contexts, event handler attributes, URL behavior, transformation, encoding và DOM APIs. Tuy nhiên **không cần liệt kê payload phức tạp** để triển khai monitoring đúng; hãy đo **data có chạm unsafe sink, policy có bị vi phạm, và parser có tạo cấu trúc ngoài contract**.

### 6.3. Không dùng blacklist thay output encoding

~~~javascript
// KHÔNG NÊN: chỉ xóa một chuỗi rồi dùng raw HTML sink.
const filtered = userText.replaceAll("<script>", "");
node.innerHTML = filtered;
~~~

Đây không phải sanitizer. Với plain text, dùng:

~~~javascript
node.textContent = userText;
~~~

Với rich text hợp lệ, dùng HTML sanitizer chuyên dụng theo **allowlist tags/attributes/URL scheme**, kiểm thư viện và integration.

### 6.4. Không coi input có ký tự lạ là hành vi ác ý

Tên người dùng có dấu ngoặc kép, bài code chứa HTML, trang tài liệu có JavaScript snippets hoặc nội dung toán học chứa `<`/`>`. **Alert severity phải phụ thuộc field contract, sink, policy violation và dấu hiệu hành vi**, không chỉ một ký tự.

## 7. Canonicalization: phải biết dữ liệu đang ở representation nào

Một request có thể được biểu diễn qua nhiều lớp:

~~~text
Raw HTTP bytes
  -> HTTP content decoding
  -> UTF-8 decoding
  -> URL/form decoding (nếu là form/query)
  -> JSON string parsing (nếu là JSON)
  -> HTML/template rendering
  -> browser HTML entity parsing
  -> DOM insertion
~~~

Một detector **không được tự decode tất cả cho tới khi "hết encoding"**. Mỗi interpreter có grammar, encoding và số lần decode riêng; nếu detector tự tạo một representation khác application, nó có thể báo sai hoặc bỏ sót.

### 7.1. Ví dụ HTML entities không cùng nghĩa ở mọi nơi

~~~text
Text sent as: "&lt;b&gt;hello&lt;/b&gt;"
~~~

Khi được đặt qua `textContent`, người xem có thể thấy đúng chuỗi entity; khi đặt vào HTML source, browser có thể giải mã entity thành text theo vị trí; khi code tự gọi HTML decode rồi chuyển qua raw HTML sink, ranh giới thay đổi.

### 7.2. Percent-encoding là quy tắc URL component

Một chuỗi có `%3C` không tự đồng nghĩa với tag HTML ở mọi context. Nếu framework đã URL-decode `q` rồi application URL-decode thêm, đó là **một phép diễn giải mới** và cần được review. Detector nên giữ metadata `representation=decoded_query_value` thay vì đoán.

### 7.3. Unicode normalization

NFC/NFKC có thể thay đổi representation của một số strings; normalization phù hợp cho domain identifiers ở những trường hợp nhất định nhưng **không phải XSS sanitizer tổng quát**. Đừng áp normalization không nhất quán giữa WAF, validation, storage và render.

### 7.4. Đầu vào JSON có escapes

Trong JSON source, `\u003c` có thể trở thành ký tự `<` sau parse; nhưng việc JSON parser giải mã escapes không tự tạo XSS nếu value được render như text. Detector cần nhận ra **đây là JSON-decoded string ở một field nhất định**, không chỉ grep raw body.

### 7.5. Dữ liệu thu thập cho điều tra

Nếu phải so sánh representation giữa các tầng, dùng **approved test fixtures hoặc một restricted evidence path**. Không bật logging toàn raw body để “quan sát mọi encoding” trên production. Với raw snippets thực sự cần điều tra, giới hạn kích thước, loại bỏ dữ liệu nhạy cảm, RBAC và retention riêng.

## 8. Một detection rule tốt có những thành phần nào?

Có thể mô hình hóa một rule:

~~~text
DetectionRule:
  name/version
  applicable fields or sink classes
  expected data contract
  representation stage (parsed, canonicalized, rendered)
  signal or policy violation
  context-specific confidence
  severity and action
  sampling/aggregation policy
  privacy/logging policy
  regression fixtures
~~~

### 8.1. Áp rule theo field contract

Một field `username` chỉ cho ký tự từ tập xác định có thể reject dữ liệu khác ngay ở validation. Một field `articleBody` cho phép Markdown/HTML snippets có contract khác. **Không áp cùng độ nhạy** cho mọi field rồi yêu cầu người viết tài liệu bỏ ký tự kỹ thuật.

### 8.2. Tách rule match và hành động

Một `rule matched` không nhất thiết dẫn tới `block`. Trong giai đoạn tuning, có thể ở chế độ `observe` và đánh giá tỷ lệ false positives, privacy impact và severity. Những rủi ro rõ ràng như **untrusted string tới active HTML sink** nên được **sửa code**, không chỉ đánh dấu request.

### 8.3. Chỉ đánh giá confidence từ bằng chứng có thực

Ví dụ:

- **Low confidence:** ký tự markup xuất hiện trong một text field.
- **Medium confidence:** cùng actor gửi nhiều request có thay đổi input gần một endpoint render HTML và bị validator/WAF cảnh báo.
- **High confidence for unsafe path:** telemetry xác nhận raw user value đã vào `innerHTML` không qua sanitizer policy; hoặc Trusted Types enforcement đã ngăn thao tác.
- **Confirmed impact:** môi trường test/điều tra được phép chứng minh dữ liệu tạo markup/behavior ngoài ý định tại sink.

Các mức trên **là taxonomy minh họa**, không phải score số học phổ quát. CSP violation đơn lẻ không đủ để tuyên bố “confirmed compromise”.

## 9. Thiết kế event schema cho XSS detection

Một event nên giúp điều tra **nơi dữ liệu có thể đi vào cú pháp** mà không phải thu quá nhiều nội dung.

~~~json
{
  "eventType": "security.xss.signal",
  "schemaVersion": "1",
  "eventId": "evt-demo-006",
  "requestId": "req-demo-006",
  "time": "2026-11-30T09:00:00Z",
  "environment": "staging",
  "operation": "comments.create",
  "field": "commentBody",
  "sourceClass": "http_json",
  "sinkClass": "rich_html_renderer",
  "representation": "parsed_json_string",
  "signal": "DISALLOWED_HTML_ATTRIBUTE",
  "decision": "sanitize",
  "policyVersion": "comment-html-v4",
  "confidence": "medium",
  "contentIncluded": false
}
~~~

**Tất cả dữ liệu trên là minh họa**, không phải event bắt buộc. Các nhãn `operation`, `field`, `sinkClass` và `signal` nên là **allowlisted constants**, không lấy từ raw request body. Timestamp/sample IDs không đại diện một sự cố có thật.

### 9.1. Fields cốt lõi

| Field | Mục đích | Privacy rule |
| --- | --- | --- |
| `eventId`, `requestId` | Liên kết log/trace có quyền. | Sinh từ trusted runtime, không mang PII. |
| `operation` | Route/action ổn định. | Không dùng URL path với user IDs thô làm label. |
| `sourceClass` | HTTP JSON, DB, queue, postMessage... | Enum; không ghi raw source text. |
| `sinkClass` | HTML fragment, URL, JS source, CSS... | Enum; tránh raw code hoặc selector chứa PII. |
| `signal` | Rule/violation/reason code. | Approved taxonomy. |
| `decision` | Observe, sanitize, reject, block. | Không suy “block = exploit”. |
| `policyVersion` | Gắn với sanitizer/CSP/feature version. | Metadata từ deployment. |
| `actorScope`/`tenantScope` | Correlation và quota. | Hash/pseudonymize phù hợp, access-controlled. |
| `contentLength` | Giới hạn công việc/risk score. | Quantity; không log body. |
| `contentHash` | Nhóm repetition khi cần. | Hash có key/rotation để giảm guessing/linkability. |

### 9.2. Không log raw payload làm mặc định

Payload có thể chứa **PII, authorization tokens hoặc những đoạn HTML chứa thông tin cá nhân**. Central logs có nhiều người dùng và retention lâu; raw payload còn có thể gây **stored XSS trong log viewer** nếu UI hiển thị không escape.

### 9.3. Hash cũng có giới hạn quyền riêng tư

Một hash không key của chuỗi ngắn hoặc phổ biến có thể bị đoán bằng dictionary. Nếu cần liên kết repeated contents, cân nhắc **HMAC với key được bảo vệ**, rotation và scope/time window rõ; **không coi hash là dữ liệu đã hoàn toàn ẩn danh**.

### 9.4. Field names và route labels có thể nhạy cảm

Một event với `route=/admin/customer/12345` có thể lộ customer ID dù không có payload. Dùng route template `/admin/customer/:id` và một reference ID được quản lý riêng, không gắn raw identifier làm high-cardinality metric label.

## 10. Privacy-by-design trong monitoring XSS

### 10.1. Thu đúng mức cần thiết

Nếu mục tiêu là phát hiện việc một component dùng `innerHTML` sai chỗ, event có thể chỉ cần `componentCode`, `sinkClass`, `policyVersion` và `requestId`. **Không cần lưu text người dùng** để chứng minh phương thức DOM nào đã được gọi.

### 10.2. Phân quyền kênh chẩn đoán

- Dashboard tổng hợp có thể hiển thị counts/ratios.
- Security investigators xem event metadata với RBAC và audit.
- Access đến original content phải qua application data authorization, không qua link từ log public.
- Evidence tạm thời có **retention ngắn, mã hóa và quyền giới hạn**.
- Không chuyển raw captured content tới bên thứ ba mà chưa có data-transfer policy.

### 10.3. Đừng biến error logger thành sink mới

~~~javascript
// KHÔNG NÊN: raw user content được dựng thành HTML ở dashboard log.
logDashboard.innerHTML = event.payload;
~~~

Dùng `textContent` hoặc template escaped interpolation; đặc biệt không dùng “safe HTML” marker cho event message.

### 10.4. Log forging và metric cardinality

Newlines/control chars trong input có thể gây giả log line nếu logger nối chuỗi. User-provided field names, URLs hoặc tags dùng làm metric labels có thể tạo **cardinality explosion**. Log structured **fixed labels** và giới hạn kích thước values nếu bắt buộc.

### 10.5. Giám sát cũng cần resource budgets

Detector hoặc WAF regex phức tạp có thể bị lạm dụng để gây CPU exhaustion (ReDoS); queue telemetry có thể đầy; CSP report endpoints có thể bị spam. Áp **byte caps, parser limits, rate limits, bounded queues và backpressure** cho chính pipeline phát hiện.

## 11. Phát hiện ở HTTP/API boundary: biết field và contract

### 11.1. Quan sát sau khi framework đã parse đúng format

Một HTTP body có thể là JSON, form, multipart hoặc text. Detector nên làm việc trên **giá trị đã được parser và schema xác định**, có metadata `operation`/`field`. Nếu tự parse raw body lần nữa bằng một parser có cách xử lý duplicates/escapes khác backend, detector có thể nhìn một đối tượng khác với ứng dụng.

~~~text
HTTP bytes / media type
    |
    v
Ingress size + encoding checks
    |
    v
Approved parser (JSON/form/...)
    |
    v
Schema/field validation
    |
    +-- invalid -> validation reason code
    |
    v
Approved source-to-sink routing
    |
    +-- signal about sink/policy violation
~~~

Một rule chạy trên `username` cần khác rule trên `blogPostMarkdown`. **Không coi HTML syntax trong bài blog là bằng chứng tấn công**.

### 11.2. Ví dụ event khi schema từ chối input

~~~json
{
  "eventType": "security.input.rejected",
  "operation": "accounts.updateDisplayName",
  "field": "displayName",
  "reasonCode": "DISPLAY_NAME_CONTRACT_VIOLATION",
  "contentIncluded": false
}
~~~

Mã lỗi mô tả **validation failure**, không khẳng định input là XSS. Nếu input sai kiểu/độ dài, nên phân loại theo contract thay vì gán nhãn `XSS_EXPLOIT`.

### 11.3. Tránh detector tự thực thi hoặc tự render input

Không thử chèn request data vào HTML để “xem có XSS không” trong production. Detector là một **data-processing component**, không phải browser sandbox có quyền tạo hiệu ứng. Nếu cần active verification, dùng **test harness cô lập, dữ liệu giả và có giới hạn**.

### 11.4. Các quyết định cần nhất quán

Nếu validator reject duplicate JSON keys nhưng telemetry dùng map đã mất duplicates, event có thể không mô tả đúng input; nếu gateway percent-decode hai lần mà backend decode một lần, rule match không cùng representation. Ghi rõ **stage, parser version và contract** cho pipeline.

## 12. WAF signals: hữu ích nhưng không phải sự thật cuối cùng

### 12.1. WAF quan sát gì?

Web Application Firewall có thể nhận diện cú pháp HTML/JavaScript nghi ngờ, encoding patterns, request anomaly scores, reputation/rate patterns hoặc rule groups theo dữ liệu HTTP mà nó nhận. WAF có thể chặn trước khi request tới ứng dụng.

### 12.2. Hạn chế cần tính

- **False positive:** tài liệu kỹ thuật, bài viết có HTML snippets, tên chứa ký tự đặc biệt.
- **False negative:** DOM XSS xuất phát từ client-side state hoặc stored data không đi qua request hiện tại.
- **Parser differential:** WAF và backend hiểu URL/JSON/encoding khác nhau.
- **Context blindness:** WAF không biết string được đưa vào `textContent` hay `innerHTML`.
- **Version drift:** rule updates thay detection behavior hoặc giá trị của anomaly score.
- **TLS/topology:** WAF chỉ thấy nội dung được phép/được giải mã trong vị trí triển khai của nó.

### 12.3. Mô hình sự kiện WAF nên có

~~~json
{
  "source": "edge_waf",
  "operation": "comments.create",
  "ruleGroup": "xss-pattern",
  "ruleId": "xss-rule-example",
  "action": "challenge",
  "anomalyBand": "medium",
  "requestId": "req-demo-006"
}
~~~

Đây là **schema minh họa**. Rule ID là identifier, không phải danh sách đầy đủ tất cả hành vi XSS. Đừng dùng raw `matchedData` làm metric label, vì có thể chứa dữ liệu nhạy cảm hoặc gây cardinality cao.

### 12.4. Khi nào nên chặn?

Chặn request sai contract (ví dụ JSON type không hợp lệ) thường là quyết định application rõ hơn một blacklist chung. Với WAF rule, phải đánh giá **độ tin cậy, traffic nền, use case và chi phí false positives** trước khi chuyển từ log-only sang block/challenge. Đối với sink được xác định là unsafe, **sửa sink** là nhiệm vụ độc lập, không phụ thuộc rule block.

## 13. CSP violation reporting: tín hiệu từ trình duyệt

**Content Security Policy (CSP)** cho phép server mô tả giới hạn với script, style, object, frame và các nguồn tài nguyên hoặc cách thực thi nhất định. Trình duyệt có thể tạo **violation report** khi một hành động vi phạm policy, nếu reporting được hỗ trợ và cấu hình.

### 13.1. Report-Only và enforced policy

- `Content-Security-Policy`: browser cố gắng **enforce** những directive hỗ trợ.
- `Content-Security-Policy-Report-Only`: browser **đánh giá và report**, nhưng không chặn chỉ vì policy report-only đó.

**Report-Only là cách quan sát compatibility/tuning**, không phải cơ chế blocking. Một số directives có restrictions về Report-Only hoặc browser support; luôn test trên browser versions triển khai thật.

### 13.2. Ví dụ chính sách thử nghiệm

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri /security/csp-reports
~~~

Policy minh họa có thể report nhiều legitimate inline scripts nếu ứng dụng đang dùng chúng. `report-uri` là cơ chế legacy vẫn hữu ích cho tương thích; các triển khai hiện đại có thể sử dụng **Reporting API, Reporting-Endpoints và report-to** tùy browser. **Không giả định mọi browser sẽ gửi report hoặc hỗ trợ cả hai giống nhau.**

### 13.3. Violation report chứa gì?

Một report có thể bao gồm những thông tin như:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.test/page",
    "effective-directive": "script-src-elem",
    "blocked-uri": "inline",
    "disposition": "report",
    "source-file": "https://app.example.test/app.js",
    "line-number": 1
  }
}
~~~

Hình dạng/field availability thay đổi theo browser, CSP version và reporting mechanism. Đây là **ví dụ minh họa**, không phải format được cam kết cho mọi client.

### 13.4. CSP report không tự chứng minh payload độc hại

Một report `blocked-uri=inline` có thể do mã inline của chính ứng dụng, script injection, extension, third-party widget, hoặc policy sai. Cần correlation với **deployment, route, user action, code stack và DOM sink**.

### 13.5. Privacy lưu ý

`document-uri`, `source-file` và `sample` nếu được bật có thể chứa URLs/query params hoặc fragments có thông tin nhạy cảm. Không lưu full URLs/snippets mặc định; giảm về route template, origin class và reason code. Report endpoint nhận dữ liệu từ client nên **không tin các trường report là bằng chứng xác thực**.

## 14. Thiết kế CSP report endpoint có giới hạn

CSP reporting endpoint có thể bị gửi trực tiếp từ bất kỳ client có network access, không chỉ browser thật. Đây là một **ingress nhận dữ liệu chưa tin cậy**, cần parse, rate và quota như API khác.

### 14.1. Ví dụ Node/Express chỉ thu metadata tối thiểu

~~~javascript
import express from "express";
import crypto from "node:crypto";

const app = express();

app.post(
  "/security/csp-reports",
  express.json({
    type: ["application/csp-report", "application/reports+json"],
    limit: "16kb",
    strict: true
  }),
  (req, res) => {
    // Legacy report shape, hoặc một Reporting API array.
    const payload = req.body;
    const legacy = (
      payload && typeof payload === "object" &&
      !Array.isArray(payload) && payload["csp-report"]
    ) || null;

    const modern = Array.isArray(payload) &&
      payload.length > 0 &&
      payload[0] &&
      typeof payload[0] === "object"
      ? payload[0].body
      : null;

    const report = legacy || modern;
    if (report && typeof report === "object") {
      const directive =
        report["effective-directive"] ||
        report.effectiveDirective ||
        "unknown";

      const allowedDirectives = new Set([
        "script-src", "script-src-elem", "script-src-attr",
        "style-src", "style-src-elem", "style-src-attr",
        "object-src", "trusted-types"
      ]);

      // Không log raw URL, sample, request headers hay report body.
      // Labels được allowlist để tránh metric cardinality bùng nổ.
      if (typeof directive === "string") {
        const label = allowedDirectives.has(directive)
          ? directive
          : "other";

        // Dùng bounded security telemetry client trong production.
        console.info("csp_violation_received", {
          eventId: crypto.randomUUID(),
          directive: label,
          source: "client_report",
          authenticated: false
        });
      }
    }

    // Không trả echo của payload.
    return res.status(204).end();
  }
);
~~~

### 14.2. Giới hạn của ví dụ

- Một số browsers gửi legacy `application/csp-report`, một số gửi Reporting API batch qua `application/reports+json`; shapes có thể thay đổi. Mã demo **chỉ xét một report đầu tiên** trong modern batch để minh họa data minimization, không phải production ingestion đầy đủ.
- Middleware có `limit` nhưng vẫn cần **ingress byte cap, rate/abuse limit và queue/backpressure**.
- Endpoint không nên yêu cầu cookie auth hoặc CSRF token để browser reporting hoạt động trong mọi trường hợp; thay vào đó **xem report là dữ liệu chưa xác thực**, không dùng nó thay authorization.
- Browser có thể không gửi report nếu offline, network policy chặn hoặc implementation không hỗ trợ. **Absence of reports không chứng minh absence of XSS**.
- Nếu dùng sampling hoặc sampling report-only trong production, ghi rõ sampling rate để metrics không bị diễn giải sai.
- Không gửi raw `document-uri`/`blocked-uri` vào logs; nếu cần correlation, dùng privacy-reviewed fields và server-side join policy.
- Parser vẫn cần error handler và không để report lỗi tự tạo stack leak.

### 14.3. Test endpoint chống spam

Thử invalid JSON, arrays lớn, nhiều reports, missing fields, wrong content types và high request rate trong staging có budgets. Không để một report giả do client gửi trở thành **security incident xác nhận** mà không có server-side bằng chứng độc lập.

## 15. CSP policy development là một quá trình, không phải một chuỗi header

### 15.1. Triển khai tuần tự

1. Inventory các scripts, inline handlers, third-party dependencies và HTML sinks.
2. Thiết kế policy phù hợp origin/nonce/hash và business need.
3. Bật **Report-Only** để thu tín hiệu compatibility và baseline.
4. Phân loại reports theo directive, route, browser, release và signal source.
5. Sửa code phụ thuộc inline script/handler không cần thiết; tránh mở `'unsafe-inline'` chỉ để không có report.
6. Bật enforce theo cohort/route có kiểm thử và rollback strategy.
7. Tiếp tục kiểm reports, source-to-sink code và browser tests.

### 15.2. Nonce không thể là một constant trong production

Một nonce cho script cần **giá trị khó đoán, mới theo response** và được gắn vào những script elements mà server thực sự cho phép. Caching/SSR phải được xem xét khi nonce khác nhau giữa responses. Một literal như `nonce-EXAMPLE` chỉ dành cho tài liệu mẫu.

### 15.3. Không phụ thuộc CSP để che lỗi DOM

CSP có thể ngăn một số kiểu thực thi script, nhưng raw HTML còn có thể gây **phishing/UI redress, resource loads hoặc dữ liệu hiển thị ngoài ý định**. Vì vậy sửa `innerHTML` sai vẫn là việc chính, ngay cả khi browser báo script bị block.

### 15.4. Báo cáo không bằng 0 có thể là một cải tiến

Sau khi bật CSP enforce mới, số reports có thể **tăng** vì nhiều hành vi cũ giờ bị phát hiện/chặn. Không diễn giải tăng report count như bằng chứng XSS risk tăng mà không xem **policy version, traffic và denominator**.

## 16. Trusted Types: tín hiệu ở HTML/script injection sinks

**Trusted Types** là tính năng được một số browsers hỗ trợ, cho phép policy kiểm soát việc đưa strings vào một số DOM injection sinks; khi enforce qua CSP, việc gán plain string vào protected sinks có thể bị từ chối.

### 16.1. Ví dụ CSP

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Bộ directives trên là **ví dụ trên browsers có hỗ trợ**. `trusted-types app-html` hạn chế policy names được tạo, còn `require-trusted-types-for 'script'` yêu cầu typed values ở tập sinks được hỗ trợ. Đây không phải cơ chế phổ quát cho mọi CSS/URL/database sink.

### 16.2. Một violation có giá trị chẩn đoán gì?

Nếu code thực hiện:

~~~javascript
// Có thể bị Trusted Types enforcement chặn trên browser hỗ trợ.
container.innerHTML = untrustedString;
~~~

và browser ghi report, điều này hỗ trợ phát hiện **code path gán string vào protected sink**. Nó **không tự chứng minh string chứa XSS payload hoặc sẽ thực thi mã khi không bị chặn**; nhưng code path đó đáng review.

### 16.3. Không tạo pass-through policy để bỏ cảnh báo

~~~javascript
// KHÔNG NÊN: policy không sanitize.
const unsafePolicy = trustedTypes.createPolicy("unsafe", {
  createHTML: (value) => value
});
~~~

Dùng pass-through policy chỉ để giảm violations sẽ làm tín hiệu biến mất trong khi rủi ro có thể còn. Nếu cần render HTML do user cung cấp, policy phải chạy **HTML sanitizer có allowlist và URL policy thực sự**, được test theo version.

### 16.4. Phát hiện theo code path thay vì raw user string

Ưu tiên event có `componentCode`, `sinkClass=html_fragment`, `policyName`, `releaseVersion` và correlation ID. Không tự gửi nguyên HTML fragment vào telemetry vì một violation đã đủ nói đến **kiểu thao tác** bị chặn.

### 16.5. Browser support là một phần độ tin cậy

Nếu chỉ một phần clients hỗ trợ Trusted Types, số violations cần được **chuẩn hóa theo số sessions/client versions có enforcement**. Không lấy tỷ lệ trên tổng sessions rồi kết luận mọi client đều được bảo vệ như nhau.

## 17. Giám sát DOM sink trong ứng dụng

### 17.1. Ưu tiên APIs có hợp đồng an toàn

~~~javascript
function renderDisplayName(node, value) {
  if (typeof value !== "string") {
    throw new TypeError("Invalid display name");
  }
  node.textContent = value;
}
~~~

Nếu một function chỉ hiển thị text, **không nên có tùy chọn tự động chuyển sang raw HTML**. Một sink review rule có thể scan code để bảo đảm những components này không gọi `innerHTML`.

### 17.2. Với rich HTML, đo policy decision

~~~javascript
function renderCommentHtml(node, rawHtml, sanitizer, report) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 12000) {
    throw new TypeError("Invalid comment size");
  }

  // Sanitizer phải do ứng dụng cấp và đã được kiểm chứng.
  const sanitized = sanitizer(rawHtml);

  if (typeof sanitized !== "string") {
    throw new TypeError("Invalid sanitizer output");
  }

  // Telemetry không thu rawHtml, chỉ event metadata.
  if (sanitized !== rawHtml) {
    report({
      operation: "comments.render",
      signal: "HTML_SANITIZER_TRANSFORMED",
      policyVersion: "comment-html-v4"
    });
  }

  // Chỉ phù hợp khi sanitizer và sink policy được review,
  // kể cả Trusted Types nếu browser yêu cầu TrustedHTML.
  node.innerHTML = sanitized;
}
~~~

**Cảnh báo:** Ví dụ minh họa một **boundary giàu markup**. Trong production có Trusted Types enforcement, `sanitizer` cần được tích hợp với policy trả `TrustedHTML` tương ứng, không tự đổi thành string. So sánh chuỗi khác nhau không phải bằng chứng exploit; sanitizer có thể thay whitespace/normalization hoặc attributes hợp lệ. Không coi function demo là sanitizer hoàn chỉnh.

### 17.3. Monitoring không được làm thay đổi trình tự bảo mật

Đừng gọi một detector có side effects hoặc một HTML parser khác **trước sanitizer** chỉ để thu “matched payload”. Phải giữ đường an toàn: validate → sanitize → render, telemetry bất đồng bộ không ngăn cleanup hoặc làm chậm UI quá mức.

### 17.4. Không monkey-patch mọi browser sink trong production một cách mù quáng

Override `Element.prototype.innerHTML` hoặc các global DOM APIs có thể phá framework/library, gây overhead, xung đột Trusted Types và thu quá nhiều dữ liệu. Ưu tiên **typed component interfaces, lint/taint checks, browser tests và targeted instrumentation** đã được đo.

## 18. Output-context monitoring: đúng vị trí mới đúng kết luận

Một request có thể chứa string giống HTML/JS nhưng browser chỉ hiển thị nó dưới dạng text. Việc data được xem là XSS hay không phụ thuộc **ngữ cảnh**.

### 18.1. HTML text

- Safe sink: `textContent`, text node, auto-escaped template interpolation.
- Monitoring: xác nhận DOM không xuất hiện element mới từ user string.
- Không đưa entity-encoded text qua `innerHTML` để “giải mã” vì dễ mở parser boundary.

### 18.2. HTML attribute

- Fixed, quoted attribute hoặc DOM property tương ứng.
- Event handler attributes như `onclick` là JS code contexts, **không phải text attr thường**.
- Monitoring: code paths dùng dynamic attribute name, raw HTML attribute interpolation hoặc sanitizer removed attrs.

### 18.3. URL

- `href`/`src` và server fetch URLs cần scheme/origin policy.
- Một URL có HTML escaping vẫn có thể dùng scheme không được phép.
- Monitoring: `URL_SCHEME_REJECTED`, blocked origin class, component code; không ghi full signed URLs/tokens.

### 18.4. JavaScript và JSON-in-HTML

- Tránh JS source interpolation, string handlers và `eval`.
- Khi server nhúng JSON vào `<script type="application/json">`, phải bảo vệ **HTML script termination**; JSON encoding đơn lẻ không đủ.
- Monitoring: source-to-script-data path được tests xác nhận serialize đúng, không chỉ grep request `<script>`.

### 18.5. CSS, SVG và rich HTML

- CSS value có thể dùng `url(...)` hoặc nhiều grammar properties.
- SVG behavior phụ thuộc embedding mode và sanitizer/browser.
- Với rich HTML, logs nên phản ánh **policy decisions** thay vì nhận xét một tag có ác ý hay không.

## 19. Template/SSR diagnostics là tín hiệu nhưng có thể rò thông tin

Một template error có thể nêu path, source line, object attributes, stack và data trong render context. Cần **mapping sang public code** và log nội bộ đã hạn chế dữ liệu, đặc biệt với template có thể được user tạo.

### 19.1. Không dùng raw template exception làm payload-detection log

~~~javascript
// KHÔNG NÊN:
console.error("Potential XSS", err.stack, templateContext);
~~~

Context có thể chứa PII/secrets. Việc thu nhiều hơn không làm detector chính xác hơn nếu không biết sink nào đã được sử dụng.

### 19.2. Mã event an toàn hơn

~~~json
{
  "operation": "invoice.render",
  "sourceClass": "stored_data",
  "sinkClass": "html_template",
  "signal": "TEMPLATE_RENDER_ERROR",
  "errorFamily": "render",
  "requestId": "req-demo-007",
  "contentIncluded": false
}
~~~

Lỗi render chỉ là **error signal**. Không tự phân loại thành SSTI/XSS nếu không có dữ kiện input đã thành source code/HTML hoặc một policy violation liên quan.

### 19.3. Development overlays

SSR/dev overlays có thể hiển thị code frame hoặc stack. Phải tắt public debug, không expose source maps server-side ngoài policy. Monitoring nên kiểm bằng integration test rằng **public response không chứa internal template details**.

## 20. Stored-XSS detection: cần xem cả đường ghi lẫn đường đọc

### 20.1. Kiểm tra lúc ghi

Khi nhận comment hay CMS content:

- Áp schema, maximum length và loại nội dung được phép.
- Nếu plain text, lưu nguyên nghĩa và render như text.
- Nếu rich HTML, sanitize theo policy phù hợp hoặc lưu structured document rồi sanitize khi render.
- Nếu có signal, ghi **content reference/version, operation, sanitizer policy code**, không cần raw body.

### 20.2. Kiểm tra lúc đọc

Nhiều stored-XSS cases xuất hiện khi **một consumer mới** dùng raw HTML nơi consumer cũ an toàn. Monitoring cần theo dõi:

- Consumer class: web product page, admin dashboard, email, PDF, WebView.
- Template/component release version.
- Sink class và sanitizer policy version.
- Actor/tenant permissions và phạm vi dữ liệu được đọc.
- CSP/Trusted Types violation từ browser hỗ trợ.

### 20.3. Không sửa dữ liệu lịch sử bằng regex “remove script”

Nếu phát hiện stored content đáng ngờ, đừng chạy mass regex replace làm mất dữ liệu hợp lệ và bỏ sót browser grammar. Ưu tiên **tắt/đổi unsafe sink**, quarantine những records được xác minh, re-sanitize với allowlist và có audit/rollback.

### 20.4. Không khẳng định input là payload trước khi xác minh

Một stored field là bài hướng dẫn bảo mật có thể chứa HTML snippets hợp lệ. Tránh chặn tài khoản hoặc xóa dữ liệu chỉ vì detector thấy angle brackets; xác minh contract và **người xem có thể bị ảnh hưởng thế nào**.

## 21. Correlation: liên kết request, stored object, sink và browser event

### 21.1. Vì sao một alert đơn lẻ thiếu ngữ cảnh?

Một WAF match ở `POST /comments` và một CSP violation ở `GET /admin/reviews` có thể liên quan cùng một comment, nhưng **không thể kết luận chỉ vì chúng cùng xuất hiện trong ngày**. Cần các khóa liên kết đáng tin, đúng quyền truy cập và đúng thời gian:

~~~text
comment.write
  requestId = R1
  contentRef = C42 / version 3
  tenantScope = T
      |
      v
comment.read
  requestId = R2
  contentRef = C42 / version 3
  consumer = admin-review-table
  release = frontend-24
      |
      v
browser violation
  pageRoute = /admin/reviews/:id
  sinkClass = html_fragment
  reportId = B1
      |
      v
correlation: candidate incident
~~~

Nếu các ID không được liên kết từ code đáng tin, một client có thể giả correlation ID để gây false attribution. **Không dùng các giá trị client tự khai làm khóa danh tính duy nhất.**

### 21.2. Bằng chứng tăng dần

Một case có thể bắt đầu từ:

1. **Input signal:** validation/WAF nghi vấn.
2. **Stored record signal:** field đáng ngờ được lưu theo contract.
3. **Sink signal:** consumer dùng raw HTML hoặc sanitizer báo thay đổi.
4. **Browser signal:** CSP/Trusted Types violation có cùng route/release.
5. **Verified defect:** code review hoặc test chứng minh untrusted data có thể thành cấu trúc/hành vi ngoài hợp đồng.

Cấp 5 có giá trị hơn một regex match; **không phải mọi case đều cần đủ năm bước**. Nếu code review phát hiện raw user input trực tiếp vào `innerHTML`, đã có bằng chứng defect đáng sửa dù không có traffic được gắn cờ.

### 21.3. Correlation không được xâm phạm tenant boundary

Security analysts có thể cần điều tra xuyên hệ thống, nhưng dashboard cho tenant A không được hiển thị event metadata của tenant B. Event store, query APIs và exports phải có **RBAC/tenant segmentation**; event ID không tự cho quyền đọc raw content.

### 21.4. Time window và clock skew

Server, browser và edge có thể dùng đồng hồ khác nhau, hoặc gửi CSP reports trễ. Correlation cần **event time + ingest time + tolerance window** phù hợp; đừng loại kết nối hợp lý chỉ vì browser report đến chậm, hoặc gom mọi sự kiện gần nhau thành một attempt.

## 22. Phân loại tín hiệu theo độ chắc chắn và tác động

### 22.1. Signal taxonomy

| Cấp tín hiệu | Điều biết chắc | Điều chưa biết |
| --- | --- | --- |
| `INPUT_MARKUP_LIKE` | Một field có mẫu giống markup. | Nó có tới sink nào không, intent là gì. |
| `VALIDATION_REJECTED` | Input sai data contract. | Có phải XSS attempt hay nhập nhầm. |
| `WAF_RULE_MATCH` | WAF nhận diện mẫu theo rule hiện hành. | Browser có render/execute hay không. |
| `SANITIZER_TRANSFORMED` | Nội dung đã bị sanitizer thay theo policy. | Thay đổi đó có ngăn exploit không. |
| `TRUSTED_TYPES_VIOLATION` | Protected sink nhận value không đúng policy trên browser hỗ trợ. | Value có mang mã độc không. |
| `CSP_VIOLATION` | Browser report policy violation. | Nguyên nhân là user input, extension hay app code. |
| `UNTRUSTED_TO_HTML_SINK` | Code/telemetry chứng minh input tới raw HTML path. | Có bị policy khác chặn trước thực thi không. |
| `VERIFIED_XSS_DEFECT` | Test/code review có bằng chứng browser/parser behavior ngoài contract. | Số nạn nhân/impact thực tế cần điều tra. |

### 22.2. Đừng gọi tất cả tín hiệu là `XSS_ATTACK`

Khi event name đã là “attack”, analysts có thể vô thức suy luận intent và severity cao. Dùng **tên dựa trên observation**. Có thể thêm `assessmentStatus` do analyst cập nhật: `unreviewed`, `benign`, `defect-confirmed`, `incident-confirmed`.

### 22.3. Severity không chỉ là confidence

Một defect có confidence cao nhưng ảnh hưởng trang thử nghiệm ít quyền có thể khác một defect trên admin dashboard với nhiều thông tin nhạy cảm. Severity cần cân nhắc **viewer privileges, origin, reachable route, persistence, audience, exploit preconditions và protections**.

### 22.4. Mức độ ưu tiên

Một ưu tiên vận hành có thể gồm:

- **Immediate investigation:** code path xử lý stored untrusted content qua raw HTML trên dashboard đặc quyền.
- **High:** CSP/TT signals tăng đột biến sau deploy ở route nhạy cảm, kèm sink telemetry.
- **Medium:** repeated validation/WAF signals trên route render HTML, chưa chứng minh sink.
- **Low:** bài viết hợp lệ chứa HTML snippets và bị rule quá rộng ghi nhận.

Đây là **thí dụ triage**, phải hiệu chỉnh theo rủi ro và năng lực team.

## 23. Kỹ thuật giảm false positives

### 23.1. Dựa trên data contract

Một rich-text editor cho phép `<strong>` có thể tạo nhiều tag-like inputs, nhưng đó không phải bất thường. Với rich content, monitoring nên chú ý **sanitizer policy violations, unapproved attributes/URL schemes và unsafe sinks**, không chỉ dấu `<`.

### 23.2. Kiểm browser/extension baseline

Một số CSP reports có thể đến từ browser extensions hoặc automated tools. Đừng block người dùng chỉ dựa trên source URL không quen thuộc. So sánh **browser family, deployment build, route, script baseline và report disposition**; giữ nguyên tắc privacy-by-design.

### 23.3. Phân biệt scanner đã được cho phép

Tổ chức có thể chạy DAST/pentest trên staging hoặc theo cửa sổ thay đổi. Những requests này có thể tạo rule matches/violation reports. Gắn **authorized test campaign ID** được hạ tầng cấp, không tin user query parameter `scanner=true` là chứng cứ hợp lệ.

### 23.4. Dùng deduplication theo rule/route/time window

Một input lặp nhiều lần trong một đợt có thể tạo hàng nghìn events; deduplicate theo **stable signature** như `policyVersion + operation + signal + sinkClass`. Không gộp mọi sự kiện chỉ vì cùng IP hoặc cùng ký tự raw—có thể che nhiều tenants hoặc vulnerabilities khác nhau.

### 23.5. Lý do false positive cần được lưu thành feedback

Khi analyst xác nhận benign, lưu **rule version, field contract, root cause và regression fixture** (dữ liệu giả), để rule được cải thiện. Không chỉ tắt detection toàn cục hoặc thêm ngoại lệ `allow *` không có thời hạn.

## 24. Hiểu false negatives và điểm mù

### 24.1. Các trường hợp dễ bỏ sót

- Stored input được render sau lâu ngày, ở một route ít truy cập.
- DOM XSS từ `location.hash` hoặc `postMessage` không được WAF nhìn thấy.
- Browser không hỗ trợ Trusted Types hoặc không gửi CSP reports.
- HTML/JS ngữ cảnh thay đổi qua decode/serialization hoặc third-party renderer.
- Ứng dụng nhận dữ liệu từ queue/partner không qua public ingress WAF.
- User content đi vào HTML-to-PDF hoặc WebView khác browser baseline.
- Payload không dùng literal `<script>` và bị rule regex đơn giản bỏ qua.
- Tín hiệu bị drop vì sampling, network failures hoặc collector overload.

### 24.2. Tăng coverage mà không thu mọi payload

- Static analysis/taint tracking cho raw sinks.
- Security tests trên browser thật theo routes/components quan trọng.
- Trusted Types enforcement ở clients hỗ trợ.
- CSP policy chặt và reports đã hiệu chỉnh.
- Sanitizer policy telemetry và versioning.
- Kiểm stored object → consumer mapping.
- Review HTML-to-PDF, mobile WebView và admin dashboards riêng.

### 24.3. “Không có alert trong 30 ngày” không là bằng chứng an toàn

Nếu collector hỏng, traffic thay đổi hoặc report-only header bị mất, count có thể về zero. Cần **health metrics/coverage controls** để phân biệt “không có sự kiện” với “không nhận dữ liệu”.

## 25. Phân tích xu hướng và baseline đúng cách

### 25.1. Denominator matters

Đừng chỉ vẽ số WAF/CSP events mỗi ngày. Cần so với:

- Tổng số requests vào operation có policy.
- Số sessions/browsers hỗ trợ CSP/Trusted Types.
- Số render operations của relevant component.
- Số stored records được tạo và số consumers đọc.
- Tỷ lệ traffic có telemetry được thu thật.

Một số report tăng có thể do rollout policy tới nhiều users, không phải tăng hoạt động tấn công.

### 25.2. Quan sát trước/sau deployment

Đặt chiều thời gian theo `releaseVersion` và `policyVersion`. Ví dụ khi component chuyển từ `textContent` sang `innerHTML` vì thêm highlight, Trusted Types violations có thể tăng ngay sau deploy. Đó là **tín hiệu regression cần xem xét** dù WAF requests không thay đổi.

### 25.3. Seasonal/feature traffic

Một sự kiện ra mắt Markdown editor có thể tăng số snippets giống HTML hợp lệ. Nếu alert tăng cùng adoption của feature, kiểm **data contract và sink behavior** trước khi gán intent xấu.

### 25.4. Baseline không được tự biến thành allowlist

Nếu một raw HTML sink đã được dùng sai từ lâu, nó có thể tạo một “baseline ổn định”. Ổn định không đồng nghĩa an toàn; cần **code review và security invariants** bên cạnh anomaly detection.

## 26. Thiết kế pipeline alert và SIEM có thể kiểm chứng

~~~mermaid
flowchart TD
  A["WAF, application, CSP, Trusted Types, CI tests"] --> B["Schema validation + bounded ingestion"]
  B --> C["Redact + fixed labels"]
  C --> D["Deduplicate + trusted-ID correlation"]
  D --> E["Versioned rules, calibrated thresholds"]
  E --> F{"Triage"}
  F -->|"Weak signal"| G["Aggregate trend / review later"]
  F -->|"Actionable"| H["Case with evidence and owner"]
  H --> I["Verify source-to-sink behavior"]
  I --> J["Fix code + regression test"]
~~~

### 26.1. Rule: tăng đột biến CSP/TT violations

~~~text
IF:
  operation = "comments.render"
  AND signal IN {"CSP_VIOLATION", "TRUSTED_TYPES_VIOLATION"}
  AND report_count exceeds calibrated baseline
  AND releaseVersion recently changed
THEN:
  open triage case with route, release and coverage denominator
  do not mark "compromised" automatically
~~~

Threshold dựa trên traffic, sampling, browser support và health của collector, không chỉ count. Đây là **pseudocode**, không phải cú pháp một SIEM cụ thể.

### 26.2. Rule: source tới raw HTML sink

~~~text
IF:
  static analysis confirms untrusted source reaches raw HTML sink
  AND no approved sanitizer/TrustedHTML boundary exists
THEN:
  fail CI or require security review
~~~

Rule này mạnh hơn grep payload vì **phát hiện defect ngay khi không có traffic**. Taint analysis vẫn cần xử lý false positives khi source đã được giới hạn đúng ngữ cảnh.

### 26.3. Rule: nhiều input-contract violations

~~~text
IF:
  trusted principal/session cohort repeatedly triggers
  field-validation failures across adjacent render endpoints
THEN:
  raise investigation priority
  consider abuse controls under reviewed policy
~~~

Không tự suy ra malicious intent: client bị lỗi hoặc phép thử được phê duyệt cũng có thể kích hoạt. Không nhận `scanner=true` do client khai làm chứng cứ miễn kiểm.

### 26.4. Không để event do client gửi tự quyết severity

Một CSP report với `severity=critical` là **dữ liệu chưa xác thực**; SIEM phải xác định severity bằng bằng chứng và policy riêng. CSP reporting endpoint cần chống spam/rate/size abuse, không mở incident hoặc khóa tài khoản chỉ từ report chưa xác minh.

## 27. Triage một cảnh báo XSS: quy trình điều tra

### Bước 1 — Kiểm tra chất lượng tín hiệu

Event tới từ WAF, ứng dụng, CSP reporting, Trusted Types hay test automation? Collector có đang hoạt động? Có rollout policy, browser update, sampling hoặc clock skew gần đây không?

### Bước 2 — Phân biệt observation và kết luận

Ghi rõ `sourceClass`, `sinkClass`, `operation`, `policyVersion`, `decision`, `disposition` và mức confidence; không dán nhãn “XSS thực thi thành công” khi chỉ thấy input giống HTML.

### Bước 3 — Xác minh đường dữ liệu

Tìm actor/producer có thể kiểm soát data, original stored revision nếu có, transforms/decoders, cùng consumer route và template/DOM component đã sử dụng value.

### Bước 4 — Xác minh sink

Code có dùng `textContent`, escaped interpolation, sanitizer, `innerHTML`, inline handler, URL navigation hay script source không? Theo dõi helper và widget library, không dừng ở controller.

### Bước 5 — Kiểm control và coverage

CSP `Report-Only` không chặn; Trusted Types enforcement chỉ bảo vệ một tập sinks trên browsers hỗ trợ; WAF block không chứng minh mọi stored/DOM variants đã được xử lý.

### Bước 6 — Đánh giá tác động

Trang/người xem có những privileges gì? Input tồn tại bao lâu, có tới admin dashboard không? Có dữ liệu khách hàng/tenant khác trong DOM không? Có log/evidence đủ để ước lượng số users đã đọc nội dung?

### Bước 7 — Tái hiện an toàn

Trong staging có quyền, dùng **sentinel markup và DOM assertions**; không dùng tài khoản admin thật hay cookies/tokens thật để thực hiện exploit chain. Thử cả browser/renderer thực tế khi có thể.

### Bước 8 — Sửa và theo dõi

Sửa source-to-sink boundary; cân nhắc tạm tắt raw HTML path hoặc quarantine dữ liệu theo chính sách. Thêm regression tests và theo dõi **cùng operation/policy/release** sau deploy; không lấy WAF count giảm làm bằng chứng duy nhất.

## 28. Case study: comment có markup làm lộ raw HTML path trong admin dashboard

### 28.1. Hệ thống

Một website nhận bình luận dạng plain text. Trang sản phẩm dùng text interpolation, còn admin dashboard dùng grid plugin ở chế độ raw HTML để tô sáng.

~~~text
POST /comments (plain text)
    -> database
    -> GET /admin/reviews
    -> grid renderer uses HTML insertion
    -> browser CSP violation report
~~~

### 28.2. Tín hiệu

- API validation chấp nhận chuỗi dưới giới hạn độ dài.
- WAF ghi nhận `INPUT_MARKUP_LIKE`, không có bằng chứng execution.
- CSP report-only xuất hiện ở dashboard, có thể do nhiều nguyên nhân.
- Code review xác nhận renderer đưa raw user comment vào HTML fragment sink.

**Chỉ bước cuối mới xác minh được defect data-to-sink**; chưa có bằng chứng XSS được khai thác trong production.

### 28.3. Khắc phục

Nếu chỉ cần text, dùng text-node rendering. Nếu cần highlight, tạo `strong`/`mark` bằng DOM APIs **do code sở hữu** và chèn các đoạn text bằng `textContent`. Không sửa bằng regex chỉ chặn `<script>`. Kiểm các consumers khác như email HTML, PDF, WebView và search-result previews.

### 28.4. Sentinel test

~~~javascript
const row = document.createElement("div");
const sample = "<b>example</b>";

row.textContent = sample;

console.assert(row.textContent === sample);
console.assert(row.querySelector("b") === null);
~~~

Đây là unit-level demonstration; integration test với **grid component thật** phải chứng minh không có element/handler ngoài ý định. Sau deploy, dùng CSP/TT telemetry để quan sát, không coi zero reports là bằng chứng độc lập.

## 29. Email, PDF, WebView và dashboards cũng là consumers

### 29.1. HTML email

Các email clients xử lý HTML khác nhau; việc một client chặn script không thay output encoding. Giám sát **template class, sanitizer policy và test output**, không chờ CSP report của browser người dùng.

### 29.2. HTML-to-PDF/headless renderer

Renderer có thể tải file/URL và tiêu thụ CPU tùy config. Kết hợp **HTML sink checks, network/asset policy, SSRF controls, sandboxing và quotas**; không dựa chỉ vào browser CSP telemetry.

### 29.3. WebView và native bridge

WebView có origin policy, JS/native bridges và capabilities khác desktop browser. Review **app version, allowed navigation, bridge scope và content origin**; test runtime thực tế thay vì suy từ một WAF match.

### 29.4. Log/SIEM dashboards

Log text có thể do attacker kiểm soát. Nếu analyst UI hiển thị raw log bằng `innerHTML`, **monitoring tự tạo stored XSS surface**. Render event fields như text, phân quyền evidence, không mở untrusted HTML preview trong cùng origin dashboard đặc quyền.

## 30. Ví dụ Python: phát hiện sơ bộ markup-like input

Trong một endpoint có **plain-text-only field**, ứng dụng có thể phát tín hiệu rằng value *trông giống markup*. Đây **không phải HTML parser, sanitizer hay XSS detector đầy đủ**.

### 30.1. Hàm đánh dấu độ tin cậy thấp

~~~python
from dataclasses import dataclass
import re

MAX_CHARS = 512
MAX_UTF8_BYTES = 2048

# Bounded heuristic, not proof of XSS.
TAG_LIKE = re.compile(r"<\s*/?\s*[A-Za-z][^<>]{0,120}>")

@dataclass(frozen=True)
class DetectionEvent:
    operation: str
    field: str
    signal: str
    confidence: str
    content_included: bool = False

def observe_plain_text(value: str) -> DetectionEvent | None:
    if type(value) is not str:
        raise ValueError("Expected a string")

    if len(value) > MAX_CHARS:
        raise ValueError("Text size exceeded")
    if len(value.encode("utf-8")) > MAX_UTF8_BYTES:
        raise ValueError("Encoded byte size exceeded")

    if TAG_LIKE.search(value):
        return DetectionEvent(
            operation="profiles.updateBio",
            field="bio",
            signal="INPUT_MARKUP_LIKE",
            confidence="low"
        )
    return None
~~~

### 30.2. Ý nghĩa bảo mật

- Chỉ chạy trên **giá trị đã parse**, có length/bytes limit.
- Không đưa string qua JS interpreter, template engine hoặc live browser.
- Event dùng **operation/field constants**, không thu raw input.
- Rule chỉ tạo **low-confidence hint**, không tự xóa bài hay khóa tài khoản.
- Dữ liệu quá giới hạn được reject theo business contract, không bị cắt để detector xử lý một prefix rồi bỏ phần còn lại.

### 30.3. Không dùng kết quả này làm điều kiện an toàn

Một input không khớp regex vẫn có thể gây XSS trong URL/DOM/template context hoặc sau nhiều bước decode. Ngược lại một bài hướng dẫn HTML hợp lệ có thể bị gắn cờ. **Không bao giờ viết `if (observe_plain_text(...) === null) innerHTML = ...`**.

### 30.4. Safe sink phải độc lập detector

~~~javascript
document.getElementById("bio").textContent = profile.bio;
~~~

Plain-text renderer luôn dùng text sink. Nếu sản phẩm hỗ trợ rich HTML, phải chọn **schema/sanitizer có allowlist riêng**, không đổi sang raw HTML dựa vào việc detector không thấy pattern.

## 31. Unit test và browser regression

### 31.1. Unit tests Python

~~~python
def test_markup_hint_not_exploit():
    result = observe_plain_text("<b>Ví dụ</b>")
    assert result is not None
    assert result.signal == "INPUT_MARKUP_LIKE"
    assert result.confidence == "low"
    assert result.content_included is False

def test_normal_text():
    assert observe_plain_text("Xin chào!") is None

def test_oversized_value():
    try:
        observe_plain_text("x" * (MAX_CHARS + 1))
    except ValueError:
        pass
    else:
        raise AssertionError("Expected rejection")

def test_math_text_not_proof():
    assert observe_plain_text("2 < 3 và 5 > 4") is None
~~~

Các tests trên xác minh **heuristic event contract**, không chứng minh output sink của ứng dụng an toàn.

### 31.2. Playwright minh họa DOM regression

~~~javascript
// Test route/fixture giả định chỉ tồn tại ở staging/test env.
import { test, expect } from "@playwright/test";

test("plain comment stays text", async ({ page }) => {
  await page.goto("/test/comments/plain-text-fixture");

  const body = page.locator("[data-test=comment-body]");
  await expect(body).toHaveText("<b>example</b>");
  await expect(body.locator("b")).toHaveCount(0);
});
~~~

Khi component dùng `innerHTML` sai chỗ, DOM assertion phát hiện `b` element mới. Test với **component, route, framework và browser thực tế**, không chỉ một helper tự tạo trong test.

### 31.3. CSP/TT tests

Trong browser hỗ trợ, tạo **một fixture synthetic được phép** khiến protected sink phát violation; kiểm report-only hay enforced mode, sự xuất hiện của event và rằng collector **không ghi raw user value**. Nếu không nhận report, kiểm policy headers, browser support, network và sampling trước khi kết luận.

### 31.4. Không dùng một bộ payload cho mọi context

Plain text, rich HTML, JS-in-HTML, URL, CSS, SVG, PDF và WebView có **parser semantics khác nhau**. Test đúng contract/sink, không dùng một regex hoặc vài literal strings làm chứng cứ tổng quát.

## 32. Ma trận kiểm thử XSS payload detection

Dùng **synthetic fixtures nhỏ** trong môi trường được phép, không đưa live token hoặc PII vào payload/evidence.

| Trường hợp | Assertion/tín hiệu | Không được suy diễn |
| --- | --- | --- |
| Plain text bình thường | Không auto-alert. | Không alert ≠ mọi consumer an toàn. |
| Bài HTML có `<b>` | Có thể low-confidence hint. | Không mặc định malicious. |
| Text đi vào `textContent` | Browser DOM không tạo tag. | Không cần sanitizer nếu chỉ là text. |
| Same text vào raw `innerHTML` | Static/DOM review xác định sink risk. | Không cần chờ exploit production. |
| Rich HTML đúng policy | Cho phép approved markup. | Không cho phép mọi attributes. |
| Rich HTML attr sai policy | Sanitizer loại bỏ attr, ghi reason. | Sanitizer changed không chứng minh exploit. |
| URL scheme ngoài allowlist | URL validation từ chối. | HTML escaping không thay URL policy. |
| Event handler interpolation | Static analysis xác định code sink. | Không thu code payload làm metric label. |
| `srcdoc` từ input | Review HTML document sink. | Iframe sandbox không thay authz. |
| JSON-in-HTML | Browser không kết thúc script sớm. | JSON serialization một mình chưa đủ. |
| CSS enum | Fixed property/value mapping. | Không cho arbitrary CSS. |
| Markdown renderer | Sanitized HTML + DOM checks. | Markdown không tự trusted. |
| Stored content | Event nối content revision với consumer. | Không chỉ kiểm write path. |
| Admin log viewer | Render event như text. | Logs không trusted HTML. |
| DOM từ location.hash | Client-side tests/telemetry. | WAF có thể không nhìn thấy. |
| postMessage sai origin | Origin/source/type checks. | CSP report không phải auth evidence. |
| CSP Report-Only | Violation được ghi nhưng không block. | Không gọi đó là blocked execution. |
| CSP enforce | Browser hỗ trợ chặn policy violation. | Không bảo vệ mọi HTML/UI abuse. |
| Trusted Types supported | Protected sink bị kiểm kiểu. | Không áp trên mọi browser. |
| Browser không hỗ trợ TT | Coverage được đánh dấu thiếu. | Không có report ≠ an toàn. |
| CSP report giả | Bounded ingestion, không auto-confirm. | Client reports không tự xác thực. |
| WAF false positive | Hợp lệ technical content được triage. | Không khóa account vì một match. |
| JSON/URL decoding | Representation stage được ghi đúng. | Không decode lặp vô điều kiện. |
| Unicode/HTML entities | Context-aware parser tests. | Normalization không là sanitizer. |
| Payload quá dài | Giới hạn trước detection regex. | Detector không được tạo ReDoS. |
| CSP report spam | Rate/queue limits và drop metrics. | Telemetry không được cạn storage. |
| Unknown event label | Reject hoặc map thành `other`. | Không dùng user strings làm labels. |
| Sensitive document URI | Route template, không full query. | Không lưu signed URLs. |
| Stored comment khác tenant | AuthZ trước lấy event details. | Incident ID không cấp quyền đọc. |
| Browser extension report | Baseline/cohort context. | Không tự kết luận attacker. |
| Approved security test | Trusted campaign metadata. | Không tin `scanner=true` input. |
| Upgraded sanitizer | Chạy lại policy fixtures. | Không coi version behavior bất biến. |
| Lỗi template | Mask/error reason code. | Template error không chứng minh SSTI. |
| No reports | Kiểm collector health và coverage. | Zero count ≠ zero risk. |

### 32.1. Negative và positive tests

**Negative:** unsafe sink không được nhận untrusted string, disallowed URL/attribute bị chặn, report endpoint chịu được input lỗi, và lỗi không rò raw payload. **Positive:** bài kỹ thuật vẫn có thể hiển thị `<script>` như text, rich markup hợp lệ được giữ, approved links hoạt động.

### 32.2. Assertions về privacy

Gửi fake marker vào test event, xác minh **public logs, SIEM labels, CSP event store và analyst UI** không tự chứa marker. Nếu cần giữ evidence, dùng restricted store, RBAC và retention riêng.

## 33. Dashboard, metrics và coverage

### 33.1. Những chỉ số nên có

- WAF rule matches theo operation/action và rule version.
- CSP/TT violations theo route, policy/release, browser support cohort.
- Số đường `untrusted → raw HTML sink` còn trong static analysis.
- Sanitizer transforms/rejects theo policy version.
- Tỷ lệ ingest failures, dropped events, queue backlog và report latency.
- Số cases confirmed defect vs false positive; thời gian triage/remediation.
- Browser regression test coverage ở các components quan trọng.

### 33.2. Mẫu số quyết định ý nghĩa

~~~text
TT violation rate =
  violations ở browsers có TT enforcement
  / sessions hoặc protected sink opportunities của chính cohort đó
~~~

Công thức là **khái niệm**; không phải mọi implementation đều đo được sink opportunities. Nếu chỉ 10% users có policy, không chia count cho 100% users rồi tuyên bố độ an toàn toàn hệ thống.

### 33.3. Health là chỉ số độc lập

Một dashboard có thể hiển thị:

~~~text
Edge event ingestion: operational/degraded
CSP headers installed on critical routes: %
CSP endpoint: operational/degraded
Trusted Types capable sessions: %
Reviewed raw HTML sinks: count
Critical browser renderer tests: passed/failed
Security event queue backlog/drop rate: monitored
~~~

Nếu collector ngắt và event count về zero, phải hiện **telemetry gap**, không hiển thị trạng thái “không có XSS”.

### 33.4. Không cho raw payload làm metrics labels

User-provided URL, string hoặc field names có thể lộ PII và tạo cardinality explosion. Dùng **fixed enums, route templates, bounded sampling**; full evidence cần một kho riêng được phân quyền.

## 34. Incident response khi nghi ngờ hoặc xác nhận XSS

### 34.1. Xác minh mức độ

Xác định source/sink, route, policy/release, persistence, viewer roles và bằng chứng browser behavior. Đừng chờ chứng minh attacker khai thác thành công mới sửa một direct unsafe source-to-sink path.

### 34.2. Containment theo đúng ranh giới

1. Chuyển plain text sang safe sink như `textContent`.
2. Với rich HTML, dùng sanitizer allowlist đã kiểm chứng và versioned.
3. Tạm ngừng raw preview, quarantine đúng records hoặc feature nếu cần.
4. Kiểm các consumers: admin, email, PDF, WebView, caches.
5. Giữ CSP/Trusted Types như defense in depth theo compatibility policy.
6. Không chỉ tăng WAF score hoặc chạy regex xóa một vài tags.

### 34.3. Đánh giá tác động và xử lý thông tin nhạy cảm

Xác định những người xem có thể bị ảnh hưởng, dữ liệu/permissions trang và phạm vi đã render. Không khẳng định mọi cookie bị lấy: `HttpOnly` và browser controls có tác dụng khác nhau; cũng không bỏ qua khả năng request được gửi theo session. Nếu xác minh lộ tokens/sessions, thực hiện revocation/rotation, forensic và thông báo theo quy trình của tổ chức.

### 34.4. Evidence và recovery

Ghi request/correlation IDs, content version, route, release, sanitizer/CSP policy. Nếu phải giữ raw content, dùng restricted evidence store. Sau khi sửa, **DOM tests, taint checks, URL/sanitizer regression** và telemetry theo release phải cùng cho thấy tình trạng cải thiện.

### 34.5. Postmortem

Ghi root cause của trust boundary, controls có/không hoạt động, data impact đã xác minh, chi phí false positives/negatives và lý do monitoring không cảnh báo sớm. Thêm rules/tests để tránh tái diễn.

## 35. Quy trình đưa XSS detection vào vận hành

### Bước 1 — Lập danh mục routes, fields và sinks

Bắt đầu từ các workflows có nhiều người xem hoặc quyền cao: search result, comment, profile, chat, admin dashboard, log viewer, email templates, document preview. Ghi `sourceClass` và **sink implementation thực tế**, kể cả third-party components.

### Bước 2 — Phân loại data contract

Đặt nhãn `plain_text`, `approved_rich_html`, `url`, `css_enum`, `json_data` hoặc loại thích hợp. Một rule có ý nghĩa khác nhau với mỗi class; không áp “phát hiện mọi thẻ HTML” rồi cấm viết bài hướng dẫn kỹ thuật.

### Bước 3 — Sửa obvious unsafe sinks trước

Ưu tiên `textContent`/escaped interpolation cho plain text; URL scheme/origin allowlist cho links; sanitizer chuyên dụng cho rich HTML; bỏ `eval`, handler strings và arbitrary template compilation từ untrusted data. **Không đợi WAF/CSP reports xác nhận** một direct untrusted-to-code path đã nhìn thấy trong source.

### Bước 4 — Thiết kế event schema và privacy controls

Chốt `operation`, `field`, `sourceClass`, `sinkClass`, `signal`, `decision`, `policyVersion`, IDs và retention. Dùng cố định labels, hạn chế raw payload, xác định ai được xem event hay evidence.

### Bước 5 — Bật tín hiệu từ nhiều tầng

Kết nối WAF/app validation, sanitizer decisions, CSP Report-Only và Trusted Types (nếu được hỗ trợ), cùng static analysis/DOM tests. Không coi cùng một event được báo từ nhiều tầng là **nhiều bằng chứng độc lập** nếu tất cả do một request đơn lẻ sinh ra.

### Bước 6 — Kiểm CSP/report collector

Kiểm headers ở route thực, browser support, report endpoint Content-Type/shape, rate/bytes limits, queue, drop metrics và spoofing threat. Bắt đầu với Report-Only khi cần kiểm compatibility, rồi triển khai enforce theo chính sách.

### Bước 7 — Tuning bằng dữ liệu hợp lệ và synthetic fixtures

Chạy regression cases: bài viết chứa HTML snippets, dấu so sánh toán, text có Unicode, URL hợp lệ/không hợp lệ và những HTML fragments được sanitizer cho phép. Ghi feedback cho false positives, không mở ngoại lệ vô thời hạn.

### Bước 8 — Xây triage queue có owner và evidence levels

Mỗi case phân biệt `candidate`, `policy_violation`, `confirmed_defect` và `incident_confirmed`. Không tự suy ra intent hay damage từ WAF signature. Cases phải có owner, SLA theo rủi ro và bước remediation kiểm chứng được.

### Bước 9 — Canary và giám sát sau release

Rollout CSP/TT hoặc sanitizer changes theo phiên bản/cohort; quan sát legitimate content breakage, reports, render errors, queue backlog và client coverage. Chuẩn bị rollback rõ mà không mở lại raw HTML sinks như một “fix nhanh”.

### Bước 10 — Review định kỳ

Khi thay framework, UI library, sanitizer, browser policy hoặc feature rich text, kiểm lại **sink ownership, library versions, CSP reporting và tests**. Monitoring là một lifecycle, không phải triển khai một lần rồi giữ nguyên rules mãi mãi.

## 36. Những ngộ nhận phổ biến

**“Tìm thấy `<script>` nghĩa là XSS đã xảy ra.”** Không. Đó có thể chỉ là text trong một bài viết được render an toàn; phải biết sink và parser behavior.

**“Không có `<script>` nghĩa là không có XSS.”** Sai. XSS có nhiều context và có thể xuất hiện sau transformations hoặc ở DOM sink mà WAF không nhìn thấy.

**“Regex tìm payload là một sanitizer.”** Không. Regex detection không thay HTML sanitizer, autoescaping hay safe DOM API.

**“Input đã qua JSON parser nên không thể là XSS.”** Không. JSON value có thể được dùng trong `innerHTML`, event handler hoặc inline script context sau đó.

**“WAF chặn được mọi reflected và stored XSS.”** Không. WAF có visibility hạn chế, parser differentials và không tự biết client-side DOM behavior.

**“WAF rule match là bằng chứng malicious user.”** Không. Technical documentation, scanner hợp lệ và client bug có thể match.

**“CSP Report-Only đang chặn script.”** Không. Nó chủ yếu báo vi phạm để quan sát, không enforce chính sách đó.

**“CSP violation chứng minh attacker chạy mã.”** Không. Violation có thể là blocked action, extension, app code hoặc policy conflict.

**“Trusted Types phát hiện mọi XSS.”** Không. Chỉ áp cho protected sink classes trong browsers hỗ trợ; không thay server rendering, URL policy hoặc business authorization.

**“Trusted Types policy trả lại raw input là đủ an toàn.”** Không. Pass-through policy làm mất kiểm soát nội dung.

**“Sanitizer làm thay đổi HTML nghĩa là payload đang tấn công.”** Không. Sanitizer còn normalize markup và loại các thuộc tính không cần thiết từ dữ liệu hợp lệ.

**“Không có sanitizer transformation nghĩa là HTML an toàn cho mọi sink.”** Không. Output policy có phạm vi; HTML-safe fragment không tự là JS/CSS/SQL-safe.

**“Stored comment đã sạch từ lúc ghi thì mọi consumer đều sạch.”** Không. Consumer mới có thể dùng raw HTML path, hoặc sanitizer/version/context thay đổi.

**“Dữ liệu trong log là trusted.”** Không. Log line có thể chứa user input; analyst dashboard phải hiển thị như text.

**“URL percent-encoding chặn được mọi script URL.”** Không. URL scheme/origin và HTML/JS context policy là những lớp khác nhau.

**“Chạy detector decode đến khi không đổi là chắc chắn hơn.”** Không. Nó có thể hiểu khác ứng dụng và tạo false positives/negatives; mỗi parser stage cần contract rõ.

**“Một CSP report tới collector đã được xác thực.”** Không. Report endpoint nhận client data và có thể bị gửi giả/spam.

**“Dùng `blocked-uri` nguyên văn làm metric label tốt hơn.”** Không. Nó có thể chứa data nhạy cảm hoặc gây high cardinality.

**“Hash raw payload là hoàn toàn ẩn danh.”** Không. Hash chuỗi ngắn dễ bị đoán, và có thể liên kết hành vi; cân nhắc key/retention/scope.

**“Không nhận được báo cáo trong nhiều ngày chứng minh không có XSS.”** Không. Collector có thể hỏng hoặc browser không hỗ trợ policy.

**“Chỉ cần alert count là đo được risk.”** Không. Cần mẫu số, coverage, traffic, severity, confirmed defects và data impact.

**“Có cảnh báo thì phải khóa account ngay.”** Không. Cần triage, intent evidence và abuse policy để tránh gây hại người dùng hợp lệ.

**“Test UI thấy ký tự `<` được hiển thị là đủ.”** Không. Test phải kiểm DOM structure, attributes, URLs và actual browser parser context.

**“CSP/TT có thể thay sửa `innerHTML`.”** Không. Chúng là defense in depth; code nên dùng safe sink hoặc sanitizer phù hợp.

**“Payload detection đã bao phủ PDF và WebView.”** Không. Những renderers này có capabilities riêng và có thể không gửi browser CSP reports.

**“Tăng WAF threshold khi false positive là cách duy nhất.”** Không. Có thể sửa field classification, phân biệt content types, sửa app contract và tăng sink observability.

**“Nhìn thấy exception khi template render là bằng chứng SSTI.”** Không. Lỗi template có nhiều nguyên nhân; SSTI cần chứng cứ untrusted source được compile/interpreted.

**“Một SIEM event tự khai severity=critical nghĩa là incident confirmed.”** Không. Event từ client hoặc service ít tin cậy có thể bị giả; severity phải do policy/evidence tính.

## 37. Checklist trước khi merge và đưa monitoring vào production

1. **Scope:** Đã liệt kê route, field, template và consumer quan trọng?
2. **Data contracts:** Biết field nào là plain text, rich HTML, URL hay CSS data?
3. **Sink mapping:** Đã xác định final HTML/JS/URL/CSS/DOM sinks?
4. **Safe rendering:** Plain text luôn dùng text node/escaped template?
5. **Rich HTML:** Có sanitizer allowlist, version, integration tests?
6. **URL:** Scheme/origin/path/resource policy độc lập với HTML escaping?
7. **Script:** Không nối user data vào `eval`, handler code, template source?
8. **Stored flow:** Có mapping write revision → các consumer/renderers?
9. **DOM flow:** Có tests cho `location`, storage, postMessage và wrappers?
10. **WAF contract:** Hiểu WAF parsing/normalization khác backend chỗ nào?
11. **WAF false positives:** Có test content kỹ thuật/Markdown hợp lệ?
12. **CSP:** Report-Only/enforce được ghi rõ và test trên browser thật?
13. **CSP reporting:** Endpoint chịu byte/rate limits và không echo input?
14. **Report authenticity:** Không coi browser report là server-authenticated fact?
15. **Trusted Types:** Có feature support matrix và bảo vệ sink classes đúng?
16. **TT policies:** Không tạo pass-through để làm hết warning?
17. **Source-to-sink rules:** Có static/taint review cho raw HTML helpers?
18. **Representation:** Detector biết data đã URL/JSON/HTML-decode ở bước nào?
19. **No re-decoding:** Không canonicalize lặp không theo application contract?
20. **Rule versioning:** Rule IDs/versions/field policies được ghi trong events?
21. **Semantic labels:** Không gọi mọi match là successful XSS?
22. **Confidence:** Có phân biệt input hint, policy violation và verified defect?
23. **Impact:** Severity xét role/origin/persistence/audience?
24. **Telemetry schema:** Event fields dùng enums/route templates?
25. **Privacy:** Không log raw payload/body/secret theo mặc định?
26. **Hashing:** Pseudonymization có key, retention và threat model nếu cần?
27. **Log UI:** Analyst dashboard render event text an toàn?
28. **Metrics:** Labels không chứa full URL/user text/tenant IDs thô?
29. **RBAC:** Event/evidence APIs có quyền và tenant isolation?
30. **Collector limits:** Ingress, queue, size, CPU/rate và drop metrics bounded?
31. **Health:** Có tín hiệu báo collector/reporter ngừng hoạt động?
32. **Sampling:** Tỷ lệ và mẫu số đo được ghi rõ?
33. **Coverage:** Có browser support denominator và route coverage?
34. **Correlation:** IDs đến từ trusted sources, không do client tự khai?
35. **Deduplication:** Không tạo duplicate incidents từ cùng request?
36. **Triage:** Có owner, queue, evidence levels và review false positives?
37. **Response:** Fix unsafe sink, không chỉ tăng WAF score?
38. **Tests:** Có DOM, sanitizer, URL, CSP/TT và log privacy assertions?
39. **Non-browser:** Email, PDF, WebView, SSR và admin dashboard được review?
40. **Rollout:** Có canary, compatibility metrics và rollback policy an toàn?
41. **Upgrade:** Framework/sanitizer/WAF/browser policy changes chạy regression?
42. **Audit:** Có quy trình incident response và bằng chứng đã giảm thiểu?
43. **Governance:** Các ngoại lệ rule/sink có owner, expiry và lý do?
44. **Defense in depth:** Detection không được dùng thay output encoding và authorization?

## 38. Câu hỏi tự đánh giá

**Câu 1.** XSS payload detection khác XSS prevention thế nào?

**Trả lời:** Detection tìm tín hiệu input/sink/policy liên quan XSS để điều tra; prevention ngăn untrusted data trở thành HTML/JS/URL syntax nguy hiểm. Detection không thay safe DOM sink hoặc sanitizer.

**Câu 2.** Vì sao một chuỗi `<b>hello</b>` không tự là XSS?

**Trả lời:** Nó có thể là nội dung kỹ thuật hợp lệ. Nếu hiển thị bằng `textContent`, browser không tạo element từ string; phải biết dữ liệu đi đến sink nào.

**Câu 3.** WAF báo XSS rule matched có chứng minh browser đã chạy script không?

**Trả lời:** Không. WAF nhìn request và rules của nó; không tự quan sát context cuối, khả năng render, execution hay tác động.

**Câu 4.** CSP Report-Only khác CSP enforce ở đâu?

**Trả lời:** Report-Only dùng để quan sát policy violations mà không chặn chỉ vì policy đó; enforce yêu cầu browser áp các directive được hỗ trợ. Cả hai đều cần test browser support và reporting transport.

**Câu 5.** Một Trusted Types violation chứng minh điều gì?

**Trả lời:** Trên browser có enforcement, một protected sink đã nhận value không đáp ứng typed policy. Nó chỉ ra code path cần review, không tự chứng minh input là exploit.

**Câu 6.** Vì sao raw CSP report không nên là bằng chứng duy nhất để xử phạt user?

**Trả lời:** Report endpoint nhận dữ liệu từ client, có thể bị gửi giả; report cũng có thể do extensions hoặc ứng dụng chính gây ra. Cần server/browser/code evidence tương quan.

**Câu 7.** Bài viết học HTML có tags liên tục bị XSS detector đánh dấu; nên xử lý thế nào?

**Trả lời:** Kiểm field contract là technical content/rich text, giảm độ nhạy của markup-like hint và tập trung vào sanitizer/URL/sink policy. Không cấm ký tự hợp lệ trên toàn hệ thống.

**Câu 8.** Tại sao stored XSS detection phải liên kết write với read?

**Trả lời:** Nội dung có thể được lưu lâu trước khi admin hoặc user khác xem. Lỗi có thể nằm ở consumer mới, không phải bước ghi; cần content version và consumer/sink correlation.

**Câu 9.** Làm sao tránh SIEM trở thành nơi lưu dữ liệu nhạy cảm?

**Trả lời:** Dùng structured fixed labels, request/content references, redaction/minimization, RBAC và retention. Raw evidence nếu thật cần phải ở kho riêng có quyền.

**Câu 10.** Zero CSP reports chứng minh điều gì?

**Trả lời:** Chỉ chứng minh collector không ghi nhận events trong khoảng quan sát. Cần kiểm headers, browser support, traffic, network, sampling và health trước khi suy luận thêm.

**Câu 11.** Cách kiểm tra một component không diễn giải plain text thành HTML là gì?

**Trả lời:** Dùng synthetic markup-like string trên browser test và assert `textContent` giữ nguyên, DOM không tạo element/handler ngoài ý định; review source-to-sink path.

**Câu 12.** Khi phát hiện một admin grid dùng `innerHTML` trực tiếp với comment, nên làm gì?

**Trả lời:** Xác nhận data flow, sửa renderer dùng text nodes hoặc sanitizer chính sách nếu thật cần rich HTML; tìm các consumers khác, thêm tests và giám sát rollout. Không chỉ thêm regex/WAF rule.

**Câu 13.** Vì sao need denominator khi vẽ biểu đồ violations?

**Trả lời:** Số reports phụ thuộc traffic, policy rollout và browser support. So sánh counts thuần giữa hai ngày có thể tạo kết luận sai về mức độ rủi ro.

**Câu 14.** Monitoring XSS có thể bị DoS không?

**Trả lời:** Có. Regex tốn CPU, spam report endpoint, raw payload logging và metric cardinality cao có thể cạn tài nguyên. Detector cần byte/rate/queue/retention limits.

## 39. Ghi nhớ

**XSS payload detection là một hệ thống quan sát dựa trên nhiều tín hiệu chứ không phải một regex tìm từ khóa.** Nó liên kết source, field contract, transforms, output sink, browser policy và data-flow evidence để phân biệt: input trông giống markup; validator/sanitizer/WAF/Trusted Types/CSP phát hiện hoặc chặn hành vi; code path dùng unsafe sink; và lỗi XSS đã được xác minh trong môi trường được phép.

**Cách triển khai đáng tin cậy:** bảo vệ dữ liệu tại sink bằng text API/autoescape, sanitizer và URL policy → thu structured metadata từ edge, app, renderer và browser → giảm thiểu dữ liệu nhạy cảm → correlate bằng trusted IDs → triage theo confidence/impact → sửa đúng trust boundary → kiểm thử hồi quy và theo dõi policy version, coverage, collector health. CSP, Trusted Types, WAF, detection rules và SIEM là **defense in depth**, không thay thế source-to-sink security design.

Đây là ứng dụng của nguyên tắc trong **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu chưa tin cậy không được tự quyết định cú pháp hoặc khả năng thực thi của interpreter; hệ thống giám sát cũng không được tự biến dữ liệu đó thành một nguồn rò rỉ hay tấn công mới**. Một kết luận an ninh tốt luôn nêu **đã quan sát điều gì, tại ranh giới nào, với giới hạn bằng chứng ra sao**.
