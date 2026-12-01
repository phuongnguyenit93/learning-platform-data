# Template evaluation alert: giám sát và cảnh báo khi nội dung bị diễn giải như template

Trong các nền tảng web, email, báo cáo, CMS và hệ thống tạo tài liệu, template engine là một thành phần hợp pháp: ứng dụng nạp một **template được kiểm soát**, đưa vào các **giá trị dữ liệu**, rồi render thành HTML, text hoặc PDF. Rủi ro xuất hiện khi chuỗi chưa tin cậy bị chuyển từ **dữ liệu** thành **template source**, hoặc khi template được phép truy cập helper, object và capability vượt quá nhu cầu nghiệp vụ.

**Template evaluation alert** là cơ chế **thu thập tín hiệu, phát hiện bất thường và cảnh báo** khi ứng dụng thực thi hoặc cố gắng diễn giải template trong bối cảnh không đúng chính sách. Nó có thể hỗ trợ phát hiện **Server-Side Template Injection (SSTI)**, hành vi compile template không được cho phép, lỗi sandbox, helper/capability trái phép hoặc thay đổi bất thường về tần suất render. Tuy nhiên, cảnh báo **không phải** biện pháp ngăn injection duy nhất: chính sách tạo và render template, phân quyền, giới hạn sandbox và thiết kế data/template boundary mới là lớp phòng vệ gốc.

Bài thuộc chương **Monitoring** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Mối liên hệ với chủ đề injection là: dữ liệu chưa tin cậy có thể bị một engine diễn giải thành **cú pháp template** thay vì văn bản; giám sát tại ranh giới này giúp đội vận hành biết *có thể đã xảy ra hành vi nào*, *ảnh hưởng phạm vi nào* và *cần phản ứng ra sao*, nhưng không thay thế việc tham số hóa truy vấn, output encoding, kiểm tra quyền hoặc sandbox theo ngữ cảnh.

> **Nguyên tắc trọng tâm:** Không phát cảnh báo chỉ vì một request chứa ký tự giống template delimiter. Cảnh báo có giá trị khi đo được **quyết định hoặc hành vi tại template-evaluation boundary**, đối chiếu nguồn template với chính sách và gắn với endpoint, tenant, caller, engine, version và mức độ tin cậy — mà **không thu thập raw secrets, template source hay dữ liệu người dùng quá mức**.

Các đoạn mã và event bên dưới phục vụ thiết kế phòng vệ trong hệ thống do đội phát triển sở hữu. Tên miền ví dụ sử dụng **example.invalid** và mọi ID đều là giả định.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Phân biệt **template source**, **template data**, **compile/parse**, **render/evaluate** và **output serialization**.
- Hiểu vì sao một lần render template hợp pháp không tự là dấu hiệu SSTI.
- Xác định vị trí thu thập telemetry đủ tin cậy trong request pipeline, service, workers và template engine adapters.
- Xây dựng **trusted template registry** và chính sách ai được phép tạo, sửa, compile hoặc render template.
- Thiết kế structured security event cho **template_evaluation_allowed/blocked/failed/suspicious**.
- Sử dụng signal từ template provenance, dynamic compilation, sandbox violations, helper access, policy decisions, spikes, unexpected engine versions và resource budgets.
- Phân biệt **preventive blocking**, **detective alerting** và **forensic evidence**.
- Đề xuất ngưỡng, mức severity, enrichment, correlation, suppression và giảm false positives.
- Không nhầm validation error, template syntax error, HTML escaping và WAF pattern với xác nhận exploitation.
- Viết wrapper minh họa quanh template render và instrument an toàn với logger/metrics/tracing.
- Hiểu hướng instrument trong Jinja2, Nunjucks, Handlebars, Thymeleaf hoặc các engine khác mà không giả định có chung một API.
- Thiết kế alert rules, dashboard, incident runbook và kiểm thử kiểm soát nguồn template.
- Bảo vệ dữ liệu trong logs, traces, exception messages, output artifacts, email và báo cáo.
- Đo hiệu quả phát hiện bằng coverage, latency, false positive rate, noisy tenants và replay tests.

## 2. Template evaluation là gì?

### 2.1. Vòng đời template hợp pháp

Một hệ thống email có thể có template:

~~~text
Chào {{ customer_name }},
Đơn hàng {{ order_number }} đã được ghi nhận.
~~~

Ứng dụng lưu template do **đội sản phẩm** phê duyệt, sau đó render với **customer_name** và **order_number** là dữ liệu.

~~~mermaid
flowchart LR
  A["Template source<br/>được phê duyệt"] --> C["Compile / parse"]
  C --> D["Template đã biên dịch"]
  B["Typed data values<br/>từ request/DB"] --> E["Render"]
  D --> E
  E --> F["Output text/HTML/PDF"]
  F --> G["Output encoding / sanitizer<br/>theo context"]
~~~

Trong luồng này, nhiều lần render là bình thường, có thể tới hàng triệu lần một ngày. **Không nên alert cho mọi render**. Có thể dùng metrics tổng hợp cho baseline và chỉ tạo security event khi có policy deviation.

### 2.2. Data vs template source

| Thuộc tính | Template source | Template data |
| --- | --- | --- |
| Bản chất | Nội dung chứa cú pháp điều khiển engine | Giá trị được chèn vào template |
| Quyền tạo/sửa | Code owner, publisher hoặc tính năng editor được phân quyền | Request/DB/partner data theo nghiệp vụ |
| Xử lý | Parse/compile/evaluate theo engine | Bind như value, escape/output encode theo sink |
| Bảo mật trọng tâm | Provenance, helper/capability allowlist, sandbox | Validation, authorization, taint, output encoding |
| Rủi ro chính | Biến untrusted text thành biểu thức có quyền | Bị hiểu nhầm là template source hoặc raw HTML |
| Telemetry hữu ích | Template ID/version/hash, trust tier, compile policy | Type, source category; tránh raw values |

Một lỗi thiết kế điển hình là đưa nội dung request vào hàm **compileString** hoặc **renderFromString** cho mọi user, dù họ chỉ muốn hiển thị lời nhắn. Đó là sự thay đổi quyền từ **data** sang **program-like template language**.

### 2.3. Compile khác render, evaluate khác output encoding

- **Compile/parse**: engine diễn giải source thành cấu trúc trung gian như AST hoặc compiled template.
- **Render/evaluate**: engine dùng template và context để tạo output; biểu thức có thể được đánh giá.
- **HTML escaping/output encoding**: đưa output vào HTML text, attribute, URL hoặc JS context mà không biến data thành mã.
- **Sanitize**: áp chính sách cho HTML/rich text được phép, không phải sandbox cho mọi template engine.

Một ứng dụng có thể compile template một lần tại deploy rồi render nhiều lần; một ứng dụng khác compile ở từng request. **Tần suất compile nên được baseline theo kiến trúc**, không dùng một ngưỡng cố định cho mọi hệ thống.

### 2.4. Template evaluation luôn nguy hiểm?

Không. Render một template đáng tin với data đã validate/escape là một thao tác bình thường.

Nguy cơ SSTI phụ thuộc:

1. Input chưa tin có đi vào vị trí **template source** không?
2. Engine có đánh giá biểu thức/helper trong source không?
3. Template có quyền truy cập objects, methods, files, network hoặc command APIs không?
4. Source có được phê duyệt và bị giới hạn theo tenant, role, namespace không?
5. Một parser/renderer downstream có diễn giải lại output không?
6. Có giới hạn thời gian, memory, output size và sandbox không?

Sự xuất hiện của hai dấu ngoặc nhọn trong text không đủ trả lời những câu hỏi trên.

## 3. Threat model cho giám sát template evaluation

~~~mermaid
flowchart TD
  U["Client / partner / webhook / stored user text"] --> A["Input validation"]
  A --> B["Business service + authorization"]
  B --> C{"Template provenance<br/>được xác thực?"}
  R["Trusted template registry<br/>ID, version, owner, policy"] --> C
  C -->|Allowed| D["Engine adapter / render boundary"]
  C -->|Denied| X["Block + security decision event"]
  D --> E["Sandbox/helper/budget checks"]
  E --> F["Output sink"]
  D --> T["Structured telemetry"]
  X --> T
  T --> M["Metric / trace / event stream"]
  M --> Q["Detection rules + correlation"]
  Q --> S["Alert + triage + response"]
  Z["Raw source / context / secrets"] -. "Không tự động log" .-> T
~~~

### 3.1. Những gì attacker có thể kiểm soát

- Form field, comment, ticket, profile text.
- CMS rich text, email subject/body, report title.
- Search filters hoặc user-defined variables.
- Webhook payload và partner imports.
- Các bản ghi đã lưu trong database.
- Tệp tải lên chứa template-like content.
- URL/query/header nếu service vô tình dùng như template source.
- Tên template hoặc đường dẫn được client truyền vào.
- Một template editor được cấp quyền hạn chế, nếu sản phẩm hỗ trợ.

Một actor có thể là user hợp lệ nhưng chỉ có quyền nhập data, không có quyền tạo template. **Monitoring phải nắm rõ entitlement**, không chỉ có thông tin authenticated/unauthenticated.

### 3.2. Những gì engine có thể chạm tới

Theo thư viện/cấu hình, template evaluation có thể tác động:

- Helpers và filters được đăng ký.
- Models và object properties.
- Environment-specific globals.
- Filesystem/URL/resource loaders.
- Database/session references do ứng dụng truyền vào.
- HTTP clients hoặc runtime objects nếu cấu hình quá rộng.
- Template includes/imports/partials.
- Resource usage, CPU/memory/output size.
- HTML/URL/script output parser.

**Không mặc định engine nào cũng cho truy cập tất cả những capability này.** Threat model cần kiểm tra chính API và sandbox đang triển khai.

### 3.3. Ba kết quả khác nhau

| Trạng thái | Ý nghĩa | Hành động thông thường |
| --- | --- | --- |
| **Allowed render** | Render được phép, kết thúc đúng | Metrics baseline, có thể trace sampling |
| **Blocked evaluation** | Chính sách ngăn compile/render vì provenance, quyền hoặc capability | Structured security event, alert theo mức rủi ro |
| **Unexpected failure/violation** | Engine exception, sandbox/budget hit hoặc policy drift | Chẩn đoán, correlation và alert khi có evidence |

Một lỗi syntax trong template do chính developer viết có thể là **quality incident**, không nhất thiết là security incident. Một lần **untrusted source bị chính sách chặn** có thể là security signal đáng kể dù chưa có code nào được đánh giá.

### 3.4. Không nên xác nhận “đã khai thác thành công” từ một pattern

- User có thể nhập cú pháp giống template như nội dung tài liệu học lập trình.
- Security scanner được phép có thể gửi probe.
- Email template editor hợp lệ có thể chứa các placeholders.
- Text đã được escape có thể chứa delimiters.
- Compiler có thể báo syntax errors từ source không thuộc user.
- Template engine có thể ghi warning khi thiếu một biến bình thường.

Vì vậy một rule dựa trên **delimiters** chỉ nên là tín hiệu phụ trợ với confidence thấp, trừ khi kết hợp evidence từ **render boundary**.

## 4. Xác định scope giám sát: inventory trước khi viết alert

### 4.1. Danh mục các đường render

Một inventory hữu ích:

| Workload | Nguồn template | Quyền được phép | Renderer/sink | Monitoring cần có |
| --- | --- | --- | --- | --- |
| Trang web server-rendered | Bundled template từ code | Đội phát triển | HTML | Engine version, render failures |
| Email giao dịch | Template registry được phê duyệt | Publisher có quyền | HTML/text email | Template ID/version, renderer, sender tenant |
| CMS template editor | Template do tenant author tạo | Editor của tenant, policy hạn chế | HTML | Publish/compile decisions, sandbox, budget |
| Báo cáo/PDF | Trusted report template | Report service | HTML→PDF | Render/outbound assets, resource limits |
| Notifications | Code-defined template | Notification service | Text/HTML | Unexpected source changes |
| User-created dashboard | DSL/AST đã kiểm soát | Tenant owner theo role | Dashboard | Grammar violations, AST validation |
| Background replay | Versioned template từ queue | Worker service | Nhiều sink | Provenance/tenant context propagation |
| Migration/legacy imports | Dữ liệu chuyển đổi | Migration role riêng | DB/store | Unexpected compile, policy exceptions |

Không instrument chỉ HTTP controller nếu template engine thực sự được gọi trong queue worker, cron hoặc batch export.

### 4.2. Cơ sở xác định “được phép”

Một allowlist đáng tin nên bao gồm:

- Engine identifier và version family.
- Template ID, version hoặc content digest đã đăng ký.
- Source origin: bundled, registry, reviewed tenant editor, external.
- Tenant/project/owner và quyền publish/render.
- Allowed operations: compile, render, preview, publish, export.
- Trusted helper/filter list và include/import policy.
- Max render time, recursion/depth, output size.
- Sink: HTML, text, email, PDF, JSON.
- Có sandbox/capability restrictions phù hợp.
- Trạng thái policy: active, deprecated, revoked.

**Allowlist theo tên file string không tự đủ**, vì file có thể bị thay đổi hoặc path resolver thay đổi; dùng version/digest/provenance và quyền storage phù hợp.

### 4.3. “Không có dynamic templates” là một giả định cần chứng minh

Một sản phẩm có thể nói “chúng tôi không cho người dùng viết templates”, nhưng code vẫn có:

- Render HTML email từ DB string.
- Format notification bằng interpolation helper.
- Theme/configuration file được parse như template.
- CMS preview API.
- Report builder dùng expression syntax.
- Error page render dynamic fragment.
- Một dependency render from string mặc định.

Chỉ có inventory và runtime telemetry mới cho thấy tất cả đường thực thi.

## 5. Event taxonomy và signal hierarchy

Đặt tên event theo **điều đã quan sát**, không khẳng định quá mức.

| Event | Ý nghĩa | Mức khuyến nghị |
| --- | --- | --- |
| **template.compile.allowed** | Compile từ source được phép | Baseline/metric |
| **template.render.allowed** | Render template đúng policy | Baseline/metric |
| **template.compile.denied** | Chính sách từ chối nguồn/capability | Security decision |
| **template.render.denied** | Không đủ quyền render template | Security decision |
| **template.sandbox.violation** | Sandbox/engine report vi phạm policy | High-confidence signal nếu sensor tin cậy |
| **template.helper.denied** | Cố sử dụng helper/filter không được phép | Medium/high tùy editor/engine |
| **template.include.denied** | Include/import vượt allowlist | Medium/high tùy provenance |
| **template.budget.exceeded** | Vượt thời gian/output/complexity | Reliability; security nếu có context |
| **template.syntax.failed** | Parser/compile lỗi cú pháp | Operational, chỉ nâng khi correlated |
| **template.render.failed** | Render bất ngờ ném exception | Operational, điều tra nếu có security signal |
| **template.source.changed** | Template version/hash thay ngoài workflow | Integrity, thường high |
| **template.policy.changed** | Policy/sandbox/helper registry đổi | Audit/security change |
| **template.engine.changed** | Engine/plugin version thay | Change management |
| **template.evaluation.suspicious** | Kết quả rule correlation | Alert decision, không phải raw engine event |

### 5.1. Sự kiện quan sát và kết luận phải tách

Một **syntax.failed** event là sự kiện kỹ thuật. Một **evaluation.suspicious** là kết luận của detection engine dựa trên evidence và policy. Không ghi mọi syntax error thành “SSTI attack successful”.

### 5.2. Dữ liệu có thể tin cậy đến mức nào?

Ưu tiên theo thứ tự:

1. **Chính sách chặn ngay ở compile/render boundary**, có provenance và role.
2. **Sandbox/helper/loader denied event** do engine adapter đã kiểm soát phát ra.
3. **Thay đổi template source trái workflow**, có version/digest verification.
4. **Mẫu tần suất bất thường của syntax/validation failures** theo route/actor/tenant.
5. **WAF hoặc regex delimiter pattern** — chỉ là heuristics ngữ cảnh thấp.

Một pattern có thể hợp lệ trong tài liệu hướng dẫn về template engine. Tín hiệu quan trọng là **nó có được biên dịch như template source không**.

### 5.3. Phân loại severity dựa trên rủi ro, không chỉ volume

- **Critical/High:** Một compile attempt từ untrusted source bị policy chặn tại endpoint vốn không hỗ trợ user templates, hoặc sandbox runtime chạm capability đặc quyền; xác minh instrumentation đáng tin.
- **High/Medium:** Source digest của template production đổi ngoài pipeline phê duyệt; helper policy bị nới bất thường.
- **Medium:** Burst nhiều compile failures kèm nguồn user-controlled được xác định.
- **Low/Informational:** Một syntax error khi tenant editor preview template mới; render warning ở template mới deploy.

Severity cuối cùng còn tùy data sensitivity, exposure, khả năng bị ảnh hưởng và các tín hiệu bổ sung.

## 6. Structured telemetry: log gì và không log gì?

### 6.1. Event schema tối thiểu nhưng đủ điều tra

Ví dụ một event khi source không được phép đưa vào compile boundary:

~~~json
{
  "schemaVersion": 1,
  "eventType": "template.compile.denied",
  "eventId": "evt-example-01",
  "timestamp": "2026-11-30T09:00:00Z",
  "service": "notification-service",
  "environment": "production",
  "routeId": "notifications.preview",
  "operation": "compile",
  "outcome": "blocked",
  "reasonCode": "untrusted_template_source",
  "policyId": "template-policy-v4",
  "engine": "nunjucks",
  "engineVersion": "approved-version-family",
  "templateId": "template-reference",
  "templateVersion": "v12",
  "templateSourceClass": "user-supplied",
  "templateTrustTier": "untrusted",
  "principalKind": "tenant-user",
  "tenantRef": "internal-scoped-tenant-id",
  "requestId": "server-generated-request-id",
  "traceId": "opaque-trace-reference",
  "renderDurationMs": null,
  "outputBytes": null
}
~~~

Đây là schema *minh họa*, không phải định dạng bắt buộc. Giá trị **tenantRef** và **principalKind** chỉ nên được ghi ở kênh có quyền; không tự trả toàn bộ event cho end user. Engine version phải được xác định từ runtime hoặc release metadata, không tin metadata do client cung cấp.

### 6.2. Bảng fields và mức độ nhạy cảm

| Field | Cần để làm gì | Rủi ro/chính sách |
| --- | --- | --- |
| **eventType** | Rule matching | Enum ổn định, server-owned |
| **eventId** | Dedup/correlation | ID không mang secret |
| **timestamp** | Thứ tự và cửa sổ phát hiện | Clock sync |
| **service/environment** | Định tuyến owner/runbook | Không lộ topology ra public |
| **routeId / jobType** | Scope workload | Template route ID, không raw URL |
| **operation / outcome** | Compile, render, preview, block | Enum, không lấy từ request |
| **reasonCode** | Machine-readable detection reason | Allowlist; không raw error.message |
| **engine / engineVersion** | Xác định policy và regression | Từ deployment |
| **templateId/version** | Tìm template có liên quan | ID registry; tránh user content |
| **sourceClass/trustTier** | Phân biệt trusted/untrusted | Được xác thực từ provenance |
| **principalKind** | Role category | Không dùng raw email |
| **tenantRef** | Isolation và investigation | RBAC, retention, masking nếu cần |
| **requestId/traceId** | Tra log/traces | Opaque, có thể công khai ID đơn |
| **duration/outputBytes** | Phát hiện abuse/resource exhaustion | Bounded numeric measurements |
| **policyId** | Biết rule set đang áp dụng | Internal version |
| **stack/exception** | Debug sâu khi thật sự cần | Chỉ internal channel, redact |
| **template source / context** | Thường không cần cho detection | Không capture mặc định |

### 6.3. Không log raw template source

Một template có thể chứa:

- Nội dung email riêng tư.
- Hồ sơ khách hàng, đơn hàng, số tiền, địa chỉ.
- API key vô tình embedded trong source.
- Tài liệu nội bộ hoặc intellectual property.
- Helper names hoặc query logic nhạy cảm.
- Chuỗi do attacker tạo có ký tự CRLF, markup hay log injection.
- Dữ liệu tenant B nằm trong một render context bị nhầm scope.

Do đó **không ghi full source vào event log chỉ để giúp xác định có cú pháp template không**. Phần lớn detection có thể dùng **templateId/version, policy decision, sourceClass, reason code và bounded counters**.

Nếu cần evidence, dùng quy trình thu thập riêng có phê duyệt, mã hóa, RBAC, retention và chỉ lưu payload cần thiết. Không để mọi kỹ sư có quyền xem metrics cũng nhìn thấy source template.

### 6.4. Hash, HMAC và fingerprint

Hash một template có thể giúp biết source thay đổi, nhưng:

- Raw SHA-256 của template có entropy thấp có thể cho phép xác nhận bằng dictionary nếu attacker biết tập template ứng viên.
- Hash không chứng minh nội dung an toàn hoặc publisher có quyền.
- Một digest khớp registry chỉ có ích nếu registry được bảo vệ khỏi ghi trái phép.
- Hash raw source và hash normalized source có semantics khác nhau.
- Đừng đưa digest của private template vào public error response.

Với nhu cầu correlation riêng tư, có thể dùng **keyed HMAC** do server sở hữu, xoay khóa theo policy, không log key. Khi cần integrity verification, digest và nguồn phát hành phải được bảo vệ bởi workflow ký/phê duyệt đáng tin.

Không dùng fingerprint làm thay thế tenant authorization hoặc template source review.

### 6.5. Không log toàn bộ render context

Một context hợp pháp có thể chứa:

~~~json
{
  "customerName": "Sample Person",
  "shippingAddress": "Private Address",
  "paymentReference": "sensitive-value",
  "notificationPreference": "email"
}
~~~

Monitoring thường chỉ cần **contextSchemaId**, số keys/size đã giới hạn và error category. Không dump context để xác định một helper đã thất bại. Nếu phải debug trường hợp cụ thể, dùng redacted test fixture hoặc evidence channel tách biệt, có audit.

### 6.6. Structured logging chống log injection và cardinality blow-up

Một event không nên có key tự động tạo từ raw template expression hoặc exception message.

Sai về thiết kế:

~~~javascript
// KHÔNG NÊN:
metrics.increment("template_error", {
  expression: rawUserValue
});
~~~

Đúng hướng:

~~~javascript
metrics.increment("template_evaluation_events_total", {
  engine: "nunjucks",
  operation: "compile",
  outcome: "blocked",
  reason: "untrusted_template_source",
  route: "notifications.preview"
});
~~~

Metrics labels nên gồm enums/route templates có số giá trị hữu hạn. **Không** đưa raw template ID nếu số lượng template không giới hạn, requestId, user email, raw path, SQL, source hash hoặc exception message vào Prometheus labels.

### 6.7. Event taxonomy versioning

Khi thay đổi schema:

- Có **schemaVersion**.
- Giữ backward compatibility hoặc migrate detection rules.
- Định nghĩa enum additions.
- Không đổi nghĩa một reasonCode cũ mà không version.
- Kiểm thử parser/collector behavior với null hoặc missing fields.
- Phân biệt unavailable telemetry với thực sự không có vi phạm.
- Ghi deployment release để xác định regressions.

## 7. Instrumentation đúng điểm: từ nơi ra quyết định

### 7.1. Tại sao không chỉ giám sát HTTP request?

Một request có thể chứa text giống template nhưng vẫn được lưu và hiển thị như plain text — an toàn về template evaluation. Ngược lại, một worker có thể lấy stored text từ DB rồi compile thành template mà không có request nào mang dấu hiệu bất thường tại thời điểm đó.

Nên đặt instrumentation tại:

- **Source acquisition:** template được lấy từ registry hay raw user data?
- **Authorization/publish:** caller có quyền chọn hoặc tạo template này không?
- **Compile/parse:** API nào thực sự nhận template source?
- **Render:** compiled template ID nào được render, với context class nào?
- **Helper/loader boundaries:** include/import và capability nào được phép?
- **Resource budget:** thời gian/CPU, output bytes, depth giới hạn.
- **Output sink:** HTML/email/PDF/JSON có escaping/sanitization theo policy không?
- **Async handoff:** queue jobs có giữ template provenance và tenant scope không?

### 7.2. Điểm instrument phù hợp nhất

Một **central template service/adapter** có thể là nơi:

1. Nhận template reference dạng ID/version.
2. Authorize principal, tenant và operation.
3. Resolve source từ registry.
4. Xác minh nguồn và version/digest.
5. Chọn engine, sandbox và helper allowlist.
6. Compile hoặc lấy cached compiled template đã tin cậy.
7. Render với typed/bounded context.
8. Emit bounded metrics và high-signal events.
9. Encode/sanitize khi đưa output vào sink có yêu cầu.
10. Trả data hoặc internal error classification phù hợp.

Điều này thường đáng tin hơn **regex trong một web middleware**, vì adapter biết thật sự có đánh giá template hay không.

### 7.3. Những code paths có thể bỏ qua adapter

- Legacy direct calls từ controllers.
- Internal cron script tự gọi engine.
- CMS preview implementation.
- Email service do vendor SDK render.
- Worker chạy phiên bản cũ.
- Report builder plug-in.
- Import từ files/DB.
- Dynamic include/loaders.
- Code path dùng raw render-from-string method.
- Framework rendering implicit trong HTML error pages.

Một phần của monitoring chính là **đếm bypass paths** và hướng refactor tất cả template-evaluation entry points qua một abstraction có kiểm soát.

### 7.4. Compile và render instrumentation không đếm trùng

Một render có thể tái sử dụng compiled template. Nếu log mỗi render là “compile attempt”, alert sẽ nhiễu. Nên có **operation** riêng:

~~~text
template.resolve
template.compile
template.render
template.include
template.helper
template.publish
template.preview
~~~

Tùy engine, không phải mọi callback đều lộ API hook chính thức. Instrument những điểm có thể quan sát tin cậy; không tuyên bố có visibility đầy đủ khi chưa đo coverage.

## 8. Mẫu TypeScript: policy gate và telemetry quanh template adapter

Đây là **mã minh họa kiến trúc**, không ràng buộc một template engine cụ thể. Nó chủ động **không triển khai parse/compile raw source do caller đưa vào**.

~~~typescript
type SourceClass =
  | "bundled"
  | "approved_registry"
  | "reviewed_tenant_template"
  | "user_supplied";

type Reason =
  | "allowed"
  | "untrusted_template_source"
  | "tenant_scope_denied"
  | "template_revoked"
  | "render_failed";

interface AuthorizedContext {
  principalRef: string;  // từ authenticated authorization layer
  tenantRef: string;     // đã xác minh membership
  requestId: string;     // server-generated
}

interface TemplateRecord {
  id: string;
  version: number;
  tenantRef: string | null;
  sourceClass: SourceClass;
  active: boolean;
  engine: "nunjucks";   // chỉ minh họa
  source: string;        // KHÔNG ghi vào event/log
}

interface TemplateEvent {
  eventType: string;
  operation: "render";
  outcome: "blocked" | "failed";
  reasonCode: Reason;
  templateId: string;
  templateVersion: number;
  sourceClass: SourceClass;
  engine: string;
  requestId: string;
  tenantRef: string;
}

interface Dependencies {
  getTrustedTemplate(
    id: string, version: number
  ): Promise<TemplateRecord | null>;

  renderTrusted(
    template: TemplateRecord,
    values: Record<string, unknown>
  ): Promise<string>;

  // Các hàm này phải no-throw/bounded.
  // Nếu telemetry down, quyết định deny không thay đổi.
  tryEmitEvent(event: TemplateEvent): void;
  tryMetric(
    metric: string, labels: Record<string, string>
  ): void;
}

class TemplatePolicyError extends Error {
  constructor(readonly publicCode: string) {
    super(publicCode);
  }
}

async function renderByAuthorizedTemplateRef(
  deps: Dependencies,
  actor: AuthorizedContext,
  templateId: string,
  version: number,
  values: Record<string, unknown>
): Promise<string> {
  // Template ID/version là reference, không là quyền.
  const record = await deps.getTrustedTemplate(
    templateId, version
  );

  const reason: Reason =
    !record || !record.active
      ? "template_revoked"
      : record.sourceClass === "user_supplied"
        ? "untrusted_template_source"
        : record.tenantRef !== null &&
          record.tenantRef !== actor.tenantRef
          ? "tenant_scope_denied"
          : "allowed";

  const eventBase = {
    operation: "render" as const,
    templateId: record?.id ?? "unresolved",
    templateVersion: record?.version ?? 0,
    sourceClass:
      record?.sourceClass ?? "user_supplied" as SourceClass,
    engine: record?.engine ?? "unknown",
    requestId: actor.requestId,
    tenantRef: actor.tenantRef
  };

  if (reason !== "allowed") {
    deps.tryEmitEvent({
      ...eventBase,
      eventType: "template.render.denied",
      outcome: "blocked",
      reasonCode: reason
    });

    throw new TemplatePolicyError("template_not_available");
  }

  // reason == allowed => record đã có và đang active.
  const approved = record!;

  try {
    const output = await deps.renderTrusted(
      approved, values
    );

    // Normal render chỉ tính metric, không bắn alert mọi request.
    deps.tryMetric("template_render_total", {
      engine: approved.engine,
      outcome: "allowed"
    });
    return output;
  } catch {
    deps.tryEmitEvent({
      ...eventBase,
      eventType: "template.render.failed",
      outcome: "failed",
      reasonCode: "render_failed"
    });

    // Public mapper biến code thành 5xx/4xx phù hợp;
    // không gửi raw error.message hoặc stack cho caller.
    throw new TemplatePolicyError("render_unavailable");
  }
}
~~~

### 8.1. Vì sao ví dụ không nhận raw template source từ HTTP?

API nhận **templateId + version** do caller chọn rồi registry và authz kiểm chứng. Việc truyền raw string vào compile/render engine sẽ cần một use case khác: **một editor cấp phép**, có sandbox và schema riêng. Không mở đường raw source trong endpoint thông thường chỉ vì engine có render-from-string API.

### 8.2. SourceClass là provenance, không phải lời tự khai

**sourceClass** trong record phải được tạo bởi trusted registry hoặc deployment workflow. Nếu user tạo JSON với **sourceClass: "bundled"**, server không được tin trường ấy như quyền phê duyệt.

**reviewed_tenant_template** cũng chưa đủ nếu thiếu author/publish permission, tenant owner, immutable version, sandbox và revocation. Code trên chỉ minh họa *một phần* policy.

### 8.3. Monitoring và authorization là hai lớp

Hàm **tryEmitEvent** ghi nhận denial, nhưng bảo mật đến từ việc **không gọi renderTrusted khi policy fail**. Nếu telemetry down, service vẫn phải deny. Tránh coi “đã ghi cảnh báo” là bằng chứng ngăn evaluation.

### 8.4. Giới hạn của ví dụ

- Chưa thực thi per-action principal permissions ngoài tenant scope.
- Chưa enforce helper/include/capability allowlists.
- Chưa giới hạn render time, recursion, output bytes và context depth.
- Chưa chứng minh record source integrity từ registry.
- Chưa kiểm soát HTML/URL/JS output sinks.
- Chưa có error classification theo syntax, sandbox hay timeout.
- Chưa có compile/cache/worker orchestration.
- Chưa có multi-engine policy.
- Không triển khai một **sandbox thực tế** chỉ bằng type union.
- TypeScript **non-null assertion** không là runtime security mechanism.

Production cần bổ sung những lớp này và test với engine thật.

### 8.5. Nếu telemetry hỏng?

- **Preventive policy gate** vẫn phải hoạt động khi event pipeline down.
- Với các deny decisions cần audit nghiêm ngặt, cân nhắc local durable bounded queue; không bỏ kiểm tra quyền để giúp event ghi thành công.
- Metrics cho render bình thường có thể sample/drop khi pipeline nghẽn.
- Cảnh báo riêng khi sensor bất ngờ im lặng.
- Không tự retry render đã tạo side effect chỉ vì logging lỗi.
- Không ghi raw data sang fallback stdout không được kiểm soát.

## 9. Python/Jinja2: instrumentation ở điểm render, không log context

Jinja2 phổ biến cho HTML/email/text templates. Một wrapper có thể đo thời gian render và bắt các loại lỗi đã biết. Tuy nhiên, **Jinja2 thông thường không tự là sandbox đầy đủ**, và template source do người dùng kiểm soát là một use case nguy hiểm cần sandbox/capability policy riêng.

### 9.1. Ví dụ registry-only Jinja2 renderer

~~~python
import logging
import time
from dataclasses import dataclass
from jinja2 import Environment, DictLoader, StrictUndefined
from jinja2.exceptions import (
    TemplateError,
    TemplateNotFound,
)

logger = logging.getLogger("template.monitor")

# Registry ví dụ: source do server/deployment sở hữu.
TRUSTED_TEMPLATES = {
    "order_receipt_v1": (
        "Xin chào {{ customer_name }}. "
        "Đơn {{ order_number }} đã được ghi nhận."
    )
}

env = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=True,
    undefined=StrictUndefined,
)

@dataclass(frozen=True)
class RenderContext:
    template_id: str
    request_id: str
    tenant_ref: str

def render_approved_template(
    meta: RenderContext,
    values: dict,
) -> str:
    # Template name là immutable registry ref, không là path.
    if meta.template_id not in TRUSTED_TEMPLATES:
        logger.warning(
            "template.render.denied requestId=%s reason=%s",
            meta.request_id,
            "unknown_template_id",
        )
        raise ValueError("Template not available")

    started_ns = time.monotonic_ns()

    try:
        template = env.get_template(meta.template_id)
        result = template.render(**values)

        duration_ms = (
            time.monotonic_ns() - started_ns
        ) / 1_000_000

        logger.info(
            "template.render.completed requestId=%s templateId=%s durationMs=%.2f",
            meta.request_id,
            meta.template_id,
            duration_ms,
        )
        return result

    except (TemplateError, TemplateNotFound):
        # Không log raw template source, context hoặc traceback
        # trong structured detection event.
        logger.warning(
            "template.render.failed requestId=%s templateId=%s reason=%s",
            meta.request_id,
            meta.template_id,
            "engine_error",
        )
        raise RuntimeError("Template unavailable") from None
~~~

### 9.2. Mẫu này bảo đảm gì?

- Chỉ gọi **get_template** bằng ID nằm trong registry cố định.
- Không đưa user text thành **from_string** template source.
- Không log raw context values.
- Có event riêng cho unknown ID và render failure.
- Đo duration bằng **monotonic clock**.

### 9.3. Mẫu này *không* bảo đảm gì?

- **autoescape=True** là HTML output escaping, không là template sandbox chống arbitrary expression evaluation.
- Code chưa kiểm tra per-user/tenant authorization: **RenderContext.tenant_ref** là một metadata example, phải được cấp và xác minh bởi authz layer.
- **StrictUndefined** làm lỗi khi biến thiếu, không chặn mọi SSTI.
- **DictLoader** chỉ an toàn với source registry được bảo vệ; nếu nguồn dict thay thành user-controlled thì trust assumption mất.
- Catch **TemplateError** không bắt mọi runtime exception; generic unexpected failures vẫn cần central error boundary.
- Logger text example cần adapter structured fields và privacy/retention trong production.
- Output HTML nếu dùng ở JS/attribute/URL/HTML-rich-text sinks vẫn cần policy đúng context.
- Với tenant-authored templates thực sự, cần sandbox và isolation mạnh hơn cùng workflow phê duyệt.

### 9.4. Vì sao không gắn syntax error với attacker ngay?

Nếu deploy mới đổi biến **order_number** thành **order_id** nhưng template cũ chưa cập nhật, **StrictUndefined** có thể tạo render failure. Đây là lỗi release compatibility, không phải SSTI. Correlate theo release/templateVersion/contextSchemaId và nguồn source trước khi nâng severity.

### 9.5. Bảo vệ từ phía ứng dụng, không chỉ Jinja engine

Một template trusted có thể render đúng nhưng caller A chọn template của tenant B. Vì thế cần:

- Tenant authorization khi resolve template reference.
- Data scoping cho values.
- Kiểm tra template active/revoked.
- Output encoding theo HTML/email sink.
- Không đưa DB client, filesystem access hoặc secrets vào template context.
- Budget cho workload và logging không chứa nội dung nhạy cảm.

## 10. Các engine và hook điểm giám sát thường gặp

Không có một callback/exception taxonomy chung cho mọi template engine. Instrumentation tốt nhất dựa trên adapter thuộc sở hữu ứng dụng và hook chính thức của engine/framework.

| Engine / nhóm | Điểm cần kiểm tra | Lưu ý |
| --- | --- | --- |
| **Jinja2 / Flask** | Environment loader, get_template, render, undefined/sandbox failures | Autoescape không là sandbox; Flask context globals cần review |
| **Nunjucks / Node** | Environment, load/compile/render paths, custom filters/globals | Không mặc định custom globals an toàn nếu user-authored templates |
| **Handlebars / Node** | Precompiled templates, helper registry, partials, runtime render | Helper allowlist và prototype access policies tùy version |
| **Twig / PHP** | Loader, sandbox extension/policy, filters/functions | Theo dõi sandbox policy violations và cache changes |
| **Thymeleaf / Java** | Template resolver, expression evaluation, context objects | Không coi HTML escaping là expression sandbox |
| **FreeMarker / Java** | Configuration, template loader, object wrapper, method exposure | Quyền truy cập Java objects cần cấu hình cực chặt |
| **Velocity / Java** | Engine configuration, context, directives, class/introspection | Tách trusted templates khỏi data; quyền context |
| **Liquid / Ruby và các triển khai khác** | Tag/filter registry, parsing, drop objects, quotas | “Limited grammar” không tự loại bỏ cost/authorization issues |
| **Django Templates** | Template loaders, filters/tags, render methods | Tách template source và request data |
| **Mustache-like engines** | Logic-limited syntax, custom callbacks/partials | Lợi ích hạn chế expression không thay quyền helper/loader |
| **React server render + CMS** | Server components, raw HTML injection points, template/editor paths | Không mặc định JSX expression là arbitrary template source |
| **AI/LLM prompt templates** | Prompt source ownership, variable interpolation, tool access | Prompt injection có threat model khác; không coi prompt text là executable OS template |

### 10.1. Không gọi “sandbox violation” nếu engine không phát được tín hiệu ấy

Một engine không có sandbox hooks đáng tin có thể chỉ phát **render.failed**, **policy.denied** ở adapter, hoặc metric resource budget. Không tự suy rằng mọi exception từ engine đều là sandbox violation.

### 10.2. Precompiled templates

Nếu build pipeline precompile templates:

- CI/build sign/approve artifact;
- Runtime chỉ render compiled artifact trusted;
- Alert khi runtime cố compile raw source ngoài allowlist;
- Cảnh báo khi artifact version/digest không khớp registry;
- Khi rollout, cho phép compile tại deploy/bootstrap theo policy riêng;
- Đừng alert nhầm cold-start compile do chính engine cache behavior nếu có dự kiến.

### 10.3. User-editable templates có policy khác

Một SaaS có thể có legitimate “email template editor”. Khi đó compile từ text của tenant admin **là tính năng**. Các biện pháp cần có:

- Authorize editor vs renderer.
- Dùng dedicated engine configuration/sandbox.
- Chỉ cấp data schema hạn chế.
- Filter/helper allowlist.
- Không expose runtime objects, filesystem/network/DB connections.
- Compile preview trong isolated worker nếu rủi ro cao.
- Giới hạn thời gian, memory, output và include depth.
- Versioned publish/approval.
- Cross-tenant data access tests.
- Detect denied helper/include attempts thay vì đánh dấu mọi compile là tấn công.

### 10.4. Sandboxing là phần của defense in depth

Sandbox thư viện có thể có escape bugs hoặc thiếu ranh giới OS/network. Với template author chưa tin, cần cân nhắc:

- Process/container isolation đúng threat model;
- Runtime credentials tối thiểu;
- Không có outbound network ngoài nhu cầu;
- Read-only filesystem và resource quotas;
- Restricted data context;
- Patch/update libraries;
- Audit helper/capability changes;
- Isolation giữa tenants và workers;
- Kill switch/safe fallback.

Đừng dựa duy nhất vào parser regex “cấm dấu ngoặc” hoặc source code scanning để khẳng định sandbox an toàn.

## 11. Detection rules: từ raw event đến alert có giá trị

### 11.1. Rule một: untrusted source đến compile boundary

Nếu một endpoint **không được phép** compile template do user cung cấp, thì sự kiện **template.compile.denied / untrusted_template_source** có confidence cao hơn việc request body có delimiter.

Rule cơ bản:

~~~text
WHEN
  eventType == "template.compile.denied"
  AND reasonCode == "untrusted_template_source"
  AND routeId IN non_template_editor_routes
THEN
  create security finding
  severity = medium/high by route sensitivity
  group by service + route + principal/tenant scope
  attach eventId + requestId
~~~

**Phân biệt “attempt được chặn” với “render thành công”.** Rule này ghi nhận đường đi không phù hợp đã tới policy gate. Nó không chứng minh engine đã chạy untrusted source.

### 11.2. Rule hai: sandbox/helper/loader violation

Nếu một template editor được phân quyền và sandbox ghi event:

~~~text
template.helper.denied
template.include.denied
template.sandbox.violation
~~~

cần xem:

- Capability bị từ chối có thể đụng tới dữ liệu/đối tượng nhạy cảm không?
- SourceClass của template là tenant-authored hay bundled?
- Template ID/version đã được publish/approve chưa?
- Đây là preview hay production render?
- Actor có quyền edit/publish không?
- Có repeated failures, changes policy hoặc output artifacts liên quan không?
- Sensor có được cấu hình để phát event đáng tin không?

Một **sandbox.violation** do engine thực sự kiểm soát thường là signal mạnh, nhưng vẫn cần xác minh vì sandbox implementations, config và hook semantics khác nhau.

### 11.3. Rule ba: source integrity drift

Nếu compiled template production có digest/version không khớp registry:

~~~text
registeredVersion = v12
registeredDigest  = digest-reviewed
runtimeDigest     != registeredDigest
~~~

có thể là rollout chưa đồng bộ, cache stale/corrupt, build artifact bị thay đổi, registry mutation trái workflow hoặc đường render bypass registry.

Nên alert **integrity mismatch**, không tự kết luận attacker đã chèn template. Dùng release metadata và deployment timeline để phân loại.

### 11.4. Rule bốn: burst template failures

Một đợt syntax errors có thể phát sinh từ scanning hoặc từ bug mới deploy.

Gợi ý tương quan:

~~~text
template.compile.failed rate tăng
AND
sourceClass == "user_supplied" OR
route vốn không cho dynamic templates
AND
số principals/tenants bị ảnh hưởng thay đổi đáng kể
AND
không trùng release known migration/deploy
~~~

Không dùng một ngưỡng “10 lỗi/phút” cho mọi hệ thống. Một template editor preview có thể có nhiều syntax errors hợp lệ; một public comment endpoint bình thường không nên compile **bất kỳ** user text nào.

### 11.5. Rule năm: resource budget violations

Template loops, includes hoặc large output có thể làm CPU/heap/output size tăng. Một alert tốt cần:

- Actual render duration/CPU/output bytes.
- Configured budget và policy version.
- Template trust tier.
- Engine/worker pool.
- Request/tenant context.
- Concurrency và queue lag.
- Correlation với sandbox denied/helper events.

Vượt budget **không tự chứng minh injection**. Cũng có thể là mẫu email lớn, một dữ liệu hợp pháp bất thường hoặc regression. Tuy vậy nó có thể làm tăng severity của một source trust violation.

### 11.6. Rule sáu: unexpected template evaluation in new paths

Một endpoint trước đây chỉ lưu plain text nay bắt đầu gọi compile/render sau release. Có thể cần alert khi:

- Xuất hiện compile operation ở route chưa trong allowlist.
- Có template engine mới không nằm inventory.
- Template renderer được tạo từ dynamic string thay vì registry.
- Worker/cron mới không có policy instrumentation.
- Một error page/notification mới sử dụng unsafe render path.

Hãy gắn event với release version và code owner để phân biệt intentional change có review với drift.

### 11.7. Trạng thái bị chặn và đã thực thi

Cùng một source chưa tin có thể tạo các trạng thái:

~~~text
Input data received
  -> no compilation attempted
  -> compile requested, policy denied
  -> compile passed, engine parsed
  -> render started
  -> render completed
  -> output consumed by sink
~~~

Không nâng **blocked attempt** thành **confirmed exploitation**. Để xác minh tác động thực tế, cần evidence về đường engine đã chạy và capability/output/side effects; vẫn giữ nguyên nguyên tắc **không log raw dữ liệu nhạy cảm**.

## 12. Thiết kế metric và alert rules

### 12.1. Metric taxonomy

Một hệ thống Prometheus có thể dùng các tên minh họa:

| Metric | Type | Labels nên giữ ít |
| --- | --- | --- |
| **template_evaluation_events_total** | Counter | service, route, engine, operation, outcome, reason |
| **template_render_duration_seconds** | Histogram | service, engine, trust_tier |
| **template_output_bytes** | Histogram | service, sink, engine |
| **template_policy_denials_total** | Counter | service, route, reason |
| **template_sandbox_violations_total** | Counter | service, engine, capability_class |
| **template_source_integrity_mismatch_total** | Counter | service, engine, release |
| **template_worker_timeouts_total** | Counter | service, pool |
| **template_telemetry_dropped_total** | Counter | service, reason |
| **template_render_inflight** | Gauge | service, worker_pool |
| **template_registry_resolution_failures_total** | Counter | service, reason |

Các tên chỉ là đề xuất; hệ thống nên tuân quy ước metrics và unit của tổ chức.

**Không thêm tenant ID/user/template ID tùy ý vào tất cả time series**: với rất nhiều tenants/templates sẽ tạo cardinality lớn, thậm chí tăng chi phí hoặc gây outage. Tìm chi tiết theo requestId trong event store có phân quyền.

### 12.2. PromQL: alert cho policy denial có confidence cao

Ví dụ giả định counter **template_policy_denials_total** với labels **service, route, reason** đã được instrument thật:

~~~yaml
groups:
  - name: template-security
    rules:
      - alert: TemplateUntrustedCompilationDenied
        expr: |
          sum by (service, route) (
            increase(
              template_policy_denials_total{
                reason="untrusted_template_source"
              }[5m]
            )
          ) > 0
        for: 0m
        labels:
          severity: warning
          security_signal: template_source_policy
        annotations:
          summary: "Untrusted template source was denied"
          description: "Review template source provenance and request correlation in restricted telemetry."
~~~

Các label values trong rule là fixed strings, không copy raw input. Nếu một endpoint có nhiều legit previews, nên lọc theo route/operation/trust tier hoặc dùng rule khác.

### 12.3. PromQL: burst compile syntax failures

Ví dụ giả định **template_evaluation_events_total** có **operation, outcome, reason**:

~~~yaml
- alert: TemplateCompileSyntaxFailureBurst
  expr: |
    sum by (service, route) (
      increase(
        template_evaluation_events_total{
          operation="compile",
          outcome="failed",
          reason="syntax_error"
        }[10m]
      )
    ) > 25
  for: 5m
  labels:
    severity: info
  annotations:
    summary: "Template compile syntax failures increased"
~~~

Đây là một **volume threshold minh họa**, không phải ngưỡng an toàn phổ quát. Giá trị **25**, cửa sổ **10m** và **for: 5m** cần tuning bằng dữ liệu baseline, traffic và SLO của môi trường. Nếu syntax failures đã được ghi bằng reason code khác, phải dùng chính taxonomy thực tế.

### 12.4. PromQL: thêm tỷ lệ để tránh báo động giả ở traffic cao

Chỉ count có thể quá nhạy ở service có nhiều lượt preview. Một công thức minh họa:

~~~promql
sum by (service, route) (
  rate(template_evaluation_events_total{
    operation="compile",outcome="failed",reason="syntax_error"
  }[10m])
)
/
clamp_min(
  sum by (service, route) (
    rate(template_evaluation_events_total{
      operation="compile"
    }[10m])
  ),
  0.001
)
> 0.2
~~~

Không dùng ratio đơn độc khi số mẫu rất nhỏ: 1 lỗi / 1 lần compile cho tỷ lệ 100%. Kết hợp **absolute count floor** và request volume/baseline. Cần test PromQL với sample data để tránh vector matching/histogram semantics gây cảnh báo sai.

### 12.5. Khi nào alert “sensor im lặng”?

Nếu một workload chạy liên tục nhưng **template_render_total** mất hẳn sau deploy, có thể instrumentation bị hỏng. Song một cron chạy mỗi tuần im lặng ba mươi phút lại bình thường.

Cách làm:

- So sánh với traffic/job baseline của cùng workload.
- Theo dõi pipeline/collector heartbeat.
- Theo dõi số event bị drop và queue lag.
- Ghi release/feature flags.
- Phân biệt idle hợp lệ với visibility gap.

**Không alert chỉ vì absent một metric vốn có thể hoàn toàn không phát sinh khi system idle.**

### 12.6. Tách security alerts khỏi operational alerts

Một rule cho **template render failures** thường thuộc SRE/reliability. Một rule cho **untrusted source denied** hoặc **capability violation** thuộc security. Cùng một incident có thể tạo cả hai; cần dedup/correlation để không mở hai mươi tickets về một root cause.

### 12.7. Ngưỡng theo route/trust tier

| Route/trust tier | Baseline | Điều kiện alert gợi ý |
| --- | --- | --- |
| Public comment form không có template feature | Không compile | Một compile denial đáng điều tra |
| Email tenant editor preview | Có nhiều compile/syntax failures | Burst bất thường + policy/capability evidence |
| Production email render | Render ổn định, ít compile tại request | Unexpected compile hoặc integrity drift |
| PDF export worker | Render duration có phân phối | Budget hit + queue load hoặc policy anomalies |
| Deployment/migration | Compile có thể tăng trong window | Baseline theo release, không mute security-deny |
| Dev/test sandbox | Security scanners và syntax probes dự kiến | Route/env-specific thresholds, không áp trực tiếp prod |

### 12.8. Alert phải có owner và runbook

Một alert thiếu **đội sở hữu, mức độ khẩn cấp, dashboard liên quan, cách truy eventId/requestId, containment** dễ trở thành nhiễu. Thông điệp nên chứa **đủ metadata cố định** để người trực ca hiểu ngay phải mở đâu, nhưng không chứa user template source hoặc secrets.

## 13. Correlation và enrichment an toàn

### 13.1. Một request có thể sinh nhiều events

Một request preview template có thể:

~~~text
template.source.resolve
template.compile.denied
http.request.rejected
rate_limit.signal
~~~

Những events này liên quan một policy decision. Detection nên correlate bằng **requestId/traceId** và eventIds thay vì tạo bốn alerts riêng.

### 13.2. Correlate qua nhiều nguồn

Nguồn có thể gồm:

- Template adapter.
- AuthN/AuthZ service.
- WAF/edge logs.
- API gateway.
- Job queue/worker.
- Registry/publish audit.
- Deployment/release system.
- Sandbox/OS resource monitors.
- Output storage access logs.
- Central tracing.

Tương quan nên dựa vào **stable source labels và trusted identifiers**, không dùng raw attacker-controlled content làm khóa chính.

### 13.3. Correlation fields có tính ràng buộc

Một request ID được client gửi trong header không tự đáng tin. Hệ thống có thể chấp nhận distributed trace context theo policy, nhưng cần:

- Normalize charset/length.
- Chặn collisions hoặc impersonation trong nội bộ nếu có tác động.
- Không để client quyết định tenantRef/principalRef.
- Dùng trusted ingress ID cho audit.
- Không log user-provided trace values như dynamic field names.
- Có fallback khi trace context thiếu.

### 13.4. Kết hợp với change events

Một **helper.denied** ngay sau một thay đổi sandbox policy có thể là regression. Một **source.changed** không trùng approved publish/deploy event có thể đáng báo động hơn.

Dùng deployment annotations để xác định **khi nào phiên bản mới bắt đầu**, **template registry đổi ra sao**, **ai duyệt** và **policy nào đang active**.

### 13.5. Dùng session/principal correlation đúng privacy

Một actor có thể liên tục thử nhiều template IDs. Correlation theo principal/tenant giúp đánh giá abuse pattern, nhưng identity/tenant labels cần được giữ trong event store có quyền, không trong metrics labels có high-cardinality. Thực hiện retention, role access và legal/compliance policy.

### 13.6. Một alert cho từng incident, không cho từng request

Grouping gợi ý:

~~~text
service + route + engine + reason + trust tier
  trong một time window
  -> count distinct requests
  -> affected tenant/principal count (internal)
  -> firstSeen/lastSeen
  -> representative eventIds
~~~

Không gom những tenants có data sensitivity quá khác nhau vào một ticket thiếu visibility, nhưng cũng không gửi hàng nghìn thông báo tương tự làm người trực ca bỏ qua alert.

## 14. Dashboard và signal-to-noise

### 14.1. Tổng quan dashboard

Một dashboard hữu ích cần trả lời:

1. Template evaluation xảy ra ở đâu?
2. Bao nhiêu lượt allowed, denied, failed?
3. Engine/template release nào đang hoạt động?
4. Đường dynamic source nào được chấp nhận hợp lệ?
5. Mức độ resource budget violations ra sao?
6. Có drift ở registry/policy hay source integrity không?
7. Sensor coverage và event-drop rate ra sao?
8. Alerts có được xử lý đúng hạn?
9. Có tenant exposure hay data egress chưa được phép không?
10. Sau fix, các bất biến bảo mật đã được test lại chưa?

### 14.2. Bố trí dashboard theo nhiệm vụ

| Panel | Dữ liệu | Dùng để |
| --- | --- | --- |
| Evaluation total | Count/rate by engine/route | Baseline traffic |
| Policy denials | Count/rate by reason | Detect unexpected paths |
| Sandbox violations | Count by capability class | Investigate high-confidence cases |
| Compile vs render | Counters by operation | Phân biệt legitimate render với dynamic compilation |
| Syntax failures | Ratio, count, route | Phân biệt release bug với probing |
| Render latency | p50/p95/p99 histograms | Detect resource pressure |
| Output bytes | Histograms by sink | Phát hiện excessive output |
| Source integrity changes | Registry audit + digest mismatch | Detect unauthorized changes |
| Policy/engine version | Release metadata | Identify drift |
| Alert noise | Incidents per route, suppressed | Tuning |
| Telemetry health | Drops/lag/coverage | Detect blind spots |
| Response actions | Blocks, quarantines, rollbacks | Verify containment |

### 14.3. Dashboard phải có quyền

Một dashboard “Security” có thể hiện event metadata của nhiều tenants. Không chia sẻ link nội bộ chứa tenant references, trace IDs hoặc engine configuration cho khách hàng nếu không có authorization. Đặt retention và export access controls cho dashboards, không chỉ raw logs.

### 14.4. Bẫy tỷ lệ

Nếu có 2 template failures và 10 renders, tỷ lệ 20% có thể rất cao nhưng số mẫu nhỏ. Nếu có 1.000 failures và 10 triệu renders, tỷ lệ thấp nhưng khối lượng xử lý lớn. Cần cả:

- Absolute count.
- Denominator/traffic.
- Severity của policy reason.
- Trust/source provenance.
- Affected tenants.
- Resource impact.
- Time window và baseline.

### 14.5. Không đưa raw expression vào đồ thị

Một panel “Top template expressions causing failures” với raw user expression tạo rủi ro PII/log injection/high cardinality. Dùng **reasonCode**, **templateId của registry khi bounded**, **engine**, **sourceClass** và **routeId**. Khi cần xem source, mở công cụ evidence được phân quyền.

## 15. False positives, false negatives và detection gaps

### 15.1. Những tình huống dễ báo động giả

- User viết tài liệu hướng dẫn cú pháp template trong CMS.
- Template editor preview hợp lệ có nhiều lỗi syntax.
- Security scanner được phê duyệt thử những chuỗi test vô hại.
- Deploy mới thay context variable khiến trusted template lỗi.
- Cold-start engine compile lại trusted source.
- Cache invalidation làm tần suất compile tăng tạm thời.
- Template chứa escaped delimiters nhưng không được evaluate như source.
- Một translator/localization file có placeholder syntax.
- Engine sandbox log một warning không liên quan capability abuse.
- Worker bị thiếu data context khi upstream latency tăng.

**Đừng tắt mọi rule sau một false positive.** Bổ sung provenance, role, release và trusted-path context để cải thiện signal.

### 15.2. Những tình huống dễ bỏ sót

- Chỉ giám sát HTTP, không worker/stored-data route.
- Chỉ tìm delimiters trong body, không instrument render-from-string.
- Không thấy template engine được gọi qua dependency.
- Một route legacy bỏ qua central adapter.
- Security events bị drop khi collector nghẽn.
- Source đã được persisted từ lâu rồi compile lại hôm nay.
- Một privileged helper được gọi hợp lệ nhưng scope data sai tenant.
- Registry bị sửa trái phép nhưng hash baseline cũng bị cập nhật không kiểm soát.
- Output artifacts chứa dữ liệu ngoài scope nhưng engine không phát lỗi.
- Admin/support diagnostic path không qua normal policy.

### 15.3. Một số rủi ro không thể phát hiện chỉ bằng template events

- SQL injection xảy ra sau khi template render.
- Stored XSS khi output HTML không được encode/sanitize.
- Cross-tenant leak do data context được tạo sai.
- Prompt injection trong nội dung retrieved mà không có quyền tool.
- Credential exposure qua application log.
- Path traversal trong asset loaders.
- Race/replay jobs bỏ qua authorization.
- Supply-chain compromise của engine hoặc plugin.

Cần kết hợp các kiểm soát và detection riêng; **template evaluation alert không là hệ thống phát hiện mọi injection**.

### 15.4. Đo độ phủ detection

Các câu hỏi thực dụng:

- Có bao nhiêu entry points template được liệt kê trong inventory?
- Bao nhiêu entry points đi qua adapter có event policy?
- Có coverage cho source resolve, compile, render, helper/include và sink không?
- Có test chứng minh deny event được phát trong những đường thật không?
- Có monitoring khi event pipeline ngừng?
- Có kiểm tra event schema và version không?
- Có người phụ trách alert rule và runbook không?

Không khẳng định “100% coverage” chỉ vì đã instrument một helper nếu nhiều frameworks và direct API calls còn tồn tại.

## 16. Alert severity, triage và incident response

Một cảnh báo chỉ hữu ích khi đội trực ca biết cách xác minh và giảm rủi ro mà không làm lộ template source hoặc gây outage.

### 16.1. Bốn cấp độ điều tra

| Cấp | Tình huống minh họa | Hành động ban đầu |
| --- | --- | --- |
| **Informational** | Một syntax error ở tenant preview | Ghi metric, support docs |
| **Warning** | Burst compile failures tại endpoint editor | Kiểm tra nguồn, release, traffic |
| **High** | Untrusted source tới compile gate ở route không hỗ trợ template | Kiểm tra path bypass, policy, actor, scope |
| **Critical** | Có evidence engine đã thực hiện privileged capability trái phép hoặc rò secrets | Kích hoạt incident response, containment khẩn |

Các tên severity không phải chuẩn thống nhất giữa tổ chức. Đặt chúng theo business impact và chính sách incident.

### 16.2. Runbook đầu tiên khi alert phát ra

1. **Validate signal:** Event do sensor nào phát? Schema/version có đúng? Có rule bug không?
2. **Establish scope:** Service, route, engine, template trust tier, affected tenants, release và time window.
3. **Determine prevention status:** Compile/render bị block hay đã được thực hiện? Có output/side effects không?
4. **Check authorization:** Ai có quyền edit/publish/render? Template có thuộc tenant hiện hành không?
5. **Inspect safe metadata:** Request IDs, event IDs, reason codes, version/digest, duration; không paste raw source vào chat.
6. **Look for correlated evidence:** Source registry changes, sandbox violations, unusual error spikes, worker output.
7. **Contain if needed:** Disable vulnerable path, revoke template version, block dynamic compile, isolate worker hoặc rollback release.
8. **Preserve evidence:** Dùng secure incident store với RBAC/retention, không dump secrets vào public issue.
9. **Fix root cause:** Trusted template source boundary, helper restrictions, output encoding, authorization.
10. **Verify:** Positive và negative integration tests, telemetry coverage, alert firing, output/side-effect checks.
11. **Recover:** Rollout có giám sát, xử lý revocation/cache invalidation.
12. **Review:** Root cause, affected assets, post-incident improvements và alert tuning.

### 16.3. Containment không phụ thuộc alert transport

Nếu template policy quyết định deny thì **deny phải diễn ra synchronously ở boundary**. Đừng đợi SIEM nhận event rồi mới ngăn evaluation. Một response public có thể là **template_not_available** với requestId, không cần nói về sandbox capability hoặc engine internals.

### 16.4. Khi nào cần tắt feature?

Nếu có evidence raw untrusted source được compile tại endpoint không có quyền, lựa chọn containment có thể là:

- Feature flag tắt preview/render endpoint.
- Revoke template version.
- Switch sang precompiled trusted templates.
- Restrict worker network/filesystem privileges.
- Thay credentials có thể đã bị exposed theo IR policy.
- Tạm dừng export/publish nếu dữ liệu nhạy cảm có rủi ro.

Quyết định cần cân nhắc business continuity và quyền điều phối thay đổi. Không tạo **kill switch** mà attacker có thể tự kích qua hàng nghìn harmless syntax failures.

### 16.5. Khách hàng cần biết gì?

Nếu xảy ra incident thực sự, communication do incident/privacy/legal process quyết định. Không tự gửi cho người dùng full template source, exception stack, sandbox internal details hoặc dữ liệu tenant khác. Thông báo phải trung thực về điều đã xác minh, không khẳng định exploit chỉ vì thấy delimiter.

### 16.6. Phân loại benign scanner vs attack-like behavior

Một scanner được phép có thể tạo nhiều policy-denied events. Đối chiếu test window, authenticated scanner identity và allowlisted source IP **khi đáng tin**, nhưng không tắt enforcement hoặc toàn bộ telemetry. Có thể suppress *notification* cho window được phê duyệt trong khi vẫn ghi sự kiện.

Không tin duy nhất raw User-Agent “SecurityScanner” do caller tự khai.

## 17. Kiểm thử: không chỉ thấy alert, phải chứng minh boundary đúng

### 17.1. Bốn nhóm kiểm thử

| Nhóm | Mục tiêu | Minh chứng |
| --- | --- | --- |
| **Enforcement** | Source/role sai bị chặn trước engine | Engine mock không được gọi |
| **Instrumentation** | Quyết định allowed/denied/failed có event đúng | Structured event, reason, requestId |
| **Detection** | Rules nhận event rồi phát alert như mong đợi | Test rule với time-series fixtures |
| **Incident response** | Alert đến đúng owner và runbook hữu dụng | Dry-run, time-to-triage, containment |

Nếu chỉ test rule match một JSON giả mà engine code path có thể bypass adapter, ta chưa chứng minh bảo mật thực tế.

### 17.2. Fixture mẫu với hai tenants và hai vai trò

~~~text
Tenant A:
  Viewer A1: được xem rendered result, không được edit template
  Editor A2: được preview và submit template cho review
  Publisher A3: có quyền publish approved version

Tenant B:
  Viewer B1: chỉ được xem dữ liệu B
  Template B-1: được tạo trong registry của B

Global service:
  Trusted bundled template T-1
  Restricted worker role, không BYPASS isolation

Unauthorized source:
  Plain-text message chưa qua review
~~~

Với mỗi case, test authenticated principal, tenantRef và resource rights. Một template version có registry ID hợp lệ không có nghĩa caller A được dùng template của B.

### 17.3. Test engine không được gọi khi policy deny

Mẫu pseudocode:

~~~typescript
const fakeEngine = {
  calls: 0,
  async renderTrusted() {
    this.calls += 1;
    return "should not run";
  }
};

// Dựng deps với registry record sourceClass = user_supplied
// và actor không có quyền.
//
// Assert:
// - rejected with template_not_available
// - fakeEngine.calls === 0
// - exactly one bounded deny event
// - event reason == untrusted_template_source
// - event has requestId and no raw source/context
~~~

Đây là test quan trọng hơn việc chỉ kiểm tra API trả **403**: business/security side effects có thể xảy ra trước khi lỗi được trả.

### 17.4. Test happy path tránh alert mù

Dùng một bundled template hợp lệ và context nhỏ:

~~~text
Template:  "Xin chào {{ customer_name }}"
Context:   customer_name = "Mai & Team"
Expected:  render completes in approved context
           normal render metric increments
           no security alert
           output HTML/text uses correct sink encoding
~~~

Với HTML source, ampersand cần được output encoding thích hợp; với plain text, không được tự HTML-encode. Kết quả render an toàn theo context không chỉ dựa vào template provenance.

### 17.5. Test malicious-looking text nhưng không phải template source

Một user gửi plain text:

~~~text
Hướng dẫn: ký hiệu {{ variable }} trong một số template engines
~~~

Nếu ứng dụng chỉ lưu và hiển thị text bằng DOM text API, không có template compile/render từ chuỗi ấy. Alert **không** được xác nhận là SSTI chỉ vì có delimiter. Có thể ghi input-validation metric ở một use case nhất định, nhưng không kết luận exploitation.

### 17.6. Test nguồn stored text

Một record được lưu hôm trước có thể tới worker hôm nay và bị dùng làm template source. Test:

~~~text
API accepts text field
  -> DB stores semantic text
  -> queue job reads record
  -> template adapter receives untrusted source
  -> policy denies before compile
  -> event links jobId/requestId/provenance
~~~

Không chỉ test HTTP ingress; sự kiện phải được ghi ở **evaluation boundary** thực.

### 17.7. Test sandbox/helper denies khi engine hỗ trợ

Với một **dummy template feature** trong test env, yêu cầu một capability không nằm trong test allowlist. Engine/sandbox phải:

- Chặn evaluation ngoài policy.
- Emit helper/include/capability class event đúng taxonomy.
- Không thực hiện file/network/DB side effect.
- Không log raw template/source/context.
- Không trả exception stack cho client.
- Không bị bypass qua partial/include paths.

Không cần dùng payload có khả năng thực thi lệnh thật; test một helper giả **restrictedHelper** với callback đếm số lần gọi là đủ chứng minh deny gate.

### 17.8. Test telemetry thất bại

Giả lập **tryEmitEvent** hoặc metrics backend lỗi:

- Policy deny vẫn deny.
- Không gọi engine.
- Không làm lộ raw exception telemetry.
- Telemetry drop counter/health check phản ánh gap.
- Không làm retry render đã có side effects.
- Không block request quá budget định nghĩa.

Nếu audit policy yêu cầu durable storage trước một thao tác nhạy cảm, thiết kế khác có thể cần transaction/outbox; cần ghi rõ semantics.

### 17.9. Test detection rule trên dữ liệu thời gian

Một rule **increase counter[5m] > 0** có thể cần các điểm mẫu đủ để tính rate/increase. Test rule bằng time-series fixtures:

~~~text
Series A:
  t=0m counter=0
  t=1m counter=1
  t=2m counter=1
Expected:
  alert becomes active inside evaluation window
~~~

Với **for: 5m**, cần test thời điểm pending→firing. Với counter resets, tăng/giảm scrape intervals và missing data, kiểm tra semantics của Prometheus implementation thực.

**Không khẳng định cảnh báo sẽ fire ngay** nếu rule evaluation, scrape hoặc Alertmanager delivery chưa hoạt động.

### 17.10. Test false-positive correction

Seed các cases:

- Preview editor hợp lệ tạo 20 syntax errors.
- Normal text chứa delimiters.
- Trusted template compile ở cold start.
- Deploy version mới lỗi context schema.
- Automated scanner được phê duyệt.

Kỳ vọng alert được phân loại theo **sourceClass/route/role/release**, không high-severity tất cả.

### 17.11. Test data minimization

Tạo canary data giả:

~~~text
CANARY_TEMPLATE_SECRET_DO_NOT_LOG
CANARY_CONTEXT_VALUE_DO_NOT_LOG
CANARY_COOKIE_DO_NOT_LOG
~~~

Đưa chúng vào test template source/context ở môi trường kiểm soát, rồi assert:

- Structured security event không có chuỗi canary.
- Prometheus labels không có canary.
- Alert notification/ticket không có canary.
- Public response không có canary.
- Internal trace có theo policy nhưng không vô tình copy raw context.
- Sensitive evidence storage có RBAC/retention.

### 17.12. Test end-to-end không tạo sản phẩm phụ ngoài quyền

Một preview bị deny không được:

- Gửi email thật.
- Ghi PDF/report vào object storage.
- Query dữ liệu tenant khác.
- Gọi external HTTP endpoint.
- Chạy restricted helper.
- Tạo signed download link.
- Đưa secrets vào LLM prompt.
- Ghi raw data vào log.
- Trả success response.

Một alert **đúng event** nhưng side effects đã xảy ra trước khi chặn là dấu hiệu enforcement sai.

## 18. Tình huống thực tế: phân biệt security incident với lỗi vận hành

### 18.1. Trình xem ticket chứa literal template delimiters

Một khách hàng gõ hướng dẫn cho đồng nghiệp:

~~~text
Trong ví dụ có placeholder {{ team_name }}.
~~~

Hệ thống dùng textContent để hiển thị. WAF phát pattern delimiter.

**Phân tích:** Chưa có evidence engine evaluation. Đây có thể là tài liệu vô hại. Nếu chỉ tạo SSTI alert từ delimiter, false positive cao. Cần quan sát compile/render boundary và không chặn văn bản thông thường vô căn cứ.

### 18.2. Notification service nhận raw template trong request

Một endpoint chỉ cho chọn template ID, nhưng request JSON có field **templateSource**. Validator reject unknown field và template engine không được gọi.

**Phân tích:** Đó là contract violation. Có thể lưu bounded validation metric; chưa có compile attempt. Nếu ứng dụng lại chuyển field này vào compile path, adapter phải block và tạo high-value event. Phân biệt hai giai đoạn giúp incident severity đúng.

### 18.3. SaaS email editor hợp lệ có syntax lỗi

Tenant editor A2 nhập một template với placeholder chưa hoàn chỉnh trong preview. Compile báo syntax error, nhưng editor được phép dùng một subset grammar.

**Phân tích:** Error count tăng nhưng không tự là attack. Cần so **user role, route preview, allowed source, helper policy**. Có thể tạo operational feedback cho editor và đo lỗi để cải tiến UX.

### 18.4. Sandbox helper bị từ chối

Một approved template trong registry gọi helper không nằm trong capability allowlist. Sandbox phát **helper.denied**.

**Phân tích:** Cần xem version/publisher và policy change. Có thể do lỗi authoring hoặc một thay đổi trái phép; confidence cao hơn pattern input nhưng chưa đủ để kết luận thành công exploit. Security team cần bảo đảm helper không chạy và không có side effect.

### 18.5. Source digest đổi mà không có publish event

Một worker render template ID/version đã đăng ký nhưng source digest khác lần duyệt.

**Phân tích:** Có thể là drift, unauthorized mutation hoặc cache bug. Alert về **integrity mismatch** có mức ưu tiên cao. Containment là fail closed/revoke version, không cố đoán nội dung bằng regex.

### 18.6. Render time tăng trong đợt chiến dịch email

Một mẫu email hợp pháp với hàng nghìn recipients khiến render queue lag tăng.

**Phân tích:** Render latency cao có thể chỉ là tải hợp lệ. Cần nhìn per-render budgets, volume, engine version và authorization; một service busy không tự là SSTI.

### 18.7. Một template editor có quá nhiều include paths

Tenant editor được phép include một tập partial templates, nhưng gửi tên partial không thuộc registry.

**Phân tích:** Nếu loader adapter chặn **include.denied**, đó là signal trực tiếp về policy. Nó không tự xác nhận path traversal, nhưng là lý do review loader/path policy, tenant scope và các attempts liên quan.

### 18.8. PDF export worker bypass central adapter

HTTP preview dùng adapter có metrics; worker export PDF gọi engine trực tiếp từ string lưu trong DB.

**Phân tích:** Dashboard “0 violations” tạo cảm giác an toàn giả vì thiếu visibility. Cần inventory, instrument worker, ngăn raw DB text thành source, bảo vệ export output và thêm regression tests.

### 18.9. Security scan được phê duyệt gây alerts

Một lịch kiểm thử đã được security team công bố tạo nhiều deny events.

**Phân tích:** Không cần tắt policy. Có thể suppress notification theo test window và trusted job identity, nhưng giữ event để đối chiếu và kiểm tra sensor hoạt động.

### 18.10. Log pipeline bị nghẽn trong incident

Trong burst failures, collector drop events. Dashboard không còn thấy violations, nhưng ứng dụng vẫn đang nhận requests.

**Phân tích:** Alert về telemetry health phải đánh dấu blind spot. Không kết luận “không có tấn công”. Policy gate vẫn cần chặn; incident review phải ghi giới hạn bằng chứng.

### 18.11. Engine upgrade thay đổi exception taxonomy

Một thư viện đổi tên exception hoặc message khi nâng phiên bản.

**Phân tích:** Rule dựa raw message có thể mất hiệu lực. Dùng adapter map typed internal reason codes và kiểm thử event schema qua upgrade, không suy kết luận từ wording.

### 18.12. Multi-tenant preview và cross-tenant leak

Editor A có quyền với template A, nhưng context chứa data tenant B do một query thiếu filter.

**Phân tích:** Template evaluation có thể hoàn toàn đúng grammar/sandbox và không có alert. Đây là authorization/data isolation failure; cần telemetry và tests của data context boundary, không chỉ template event. Template engine không phải nơi tự suy tenant ownership của mọi field.

## 19. Quan hệ với các lớp phòng injection khác

### 19.1. Validation và input schema

Input schema cần xác định một field là plain text hay template reference. Nếu endpoint chỉ chấp nhận **templateId**, reject extra **templateSource**. Nếu có editor, enforce role, size, grammar, publish workflow và deny unsafe capabilities.

Không coi regex phát hiện delimiters là một **schema validator** tổng quát vì text data có thể hợp lệ dù chứa cú pháp nhìn giống template.

### 19.2. SQL/NoSQL parameterization

Template có thể tạo ra SQL-like text, nhưng không nên được phép làm query construction mechanism từ untrusted content. Query cần typed data binding/allowlists. Template evaluation alert chỉ cho biết source/render policy; không thay parameterized SQL/NoSQL grammar.

### 19.3. OS command và path injection

Một helper/template loader có quyền filesystem hoặc process execution tạo blast radius. Giới hạn capability ở sandbox/OS boundary, không chỉ gửi alert khi helper được gọi. Path loaders dùng allowlisted registry IDs và containment; không tin raw template include path từ caller.

### 19.4. HTML/XSS và output encoding

Một trusted server-side template vẫn có thể tạo XSS nếu render user data raw vào HTML source. Dùng framework autoescape, HTML attribute/URL/JS context encoding và sanitizer nếu cho rich HTML. **Một render allowed event không chứng minh output đã XSS-safe**.

### 19.5. LDAP/XPath/expression injection

Khi template expressions được dùng làm filter cho LDAP/XPath hoặc một expression evaluator khác, mỗi engine có grammar và quyền riêng. Không chuyển raw expression từ template sang interpreter mới. Monitoring cần gắn parent trace/event nhưng mỗi boundary có enforcement tương ứng.

### 19.6. Prompt injection và AI template workflows

Một “prompt template” khác với server-side template engine ở cơ chế execution: nó tạo văn bản hướng dẫn cho LLM; prompt injection thường liên quan **trust/authority của instructions**, không nhất thiết có template AST execute.

Monitoring có thể đo prompt template provenance và tool call authorization; không gọi mọi LLM response bất thường là “SSTI”. Phân biệt:

~~~text
Template source integrity
  -> prompt value interpolation
  -> retrieval of untrusted text
  -> model/tool decision boundary
  -> protected tool execution
~~~

Nếu dùng AI agent tạo báo cáo từ template, cả **template evaluation policies** và **prompt/tool injection defenses** đều cần thiết.

### 19.7. Error handling

Nếu engine ném syntax/sandbox exception, public response không được chứa stack, raw expression, context hoặc internal helper names. Structured event dùng reason code, requestId, template provenance; chi tiết chẩn đoán chỉ ở internal log đã redacted.

### 19.8. Least privilege và tenant isolation

- Rendering role không phải database superuser.
- Template context chỉ chứa data của authorized resource.
- User-authored templates không được phép gọi external APIs tùy ý.
- Tenant A không được include/preview templates B.
- Registry storage/key management có quyền ghi riêng.
- Jobs và exports giữ trusted tenant context.
- Output artifacts/signed URLs được authorize.

Một alert thành công phải giúp phân biệt **template security policy** với **data authorization** để tránh bỏ sót kết quả có hại dù template không vi phạm cú pháp.

## 20. Ma trận 100 ca kiểm thử Template evaluation alert

Ma trận dưới đây dùng **TEA-01..TEA-100** làm ID kiểm thử. Các kết quả được diễn đạt theo contract đã mô tả: endpoint chỉ render từ trusted registry trừ khi có **editor được phân quyền và sandbox phù hợp**. Đối với sản phẩm không dùng một engine hay protocol nhất định, thay test bằng cơ chế tương đương, không tự khẳng định mọi công nghệ có cùng hooks.

| ID | Tầng | Tình huống | Kết quả mong đợi |
| --- | --- | --- | --- |
| TEA-01 | Baseline | Bundled template được render đúng | Allowed metric, không security alert |
| TEA-02 | Baseline | 1.000 render hợp lệ | No alert storm, bounded metrics |
| TEA-03 | Baseline | Trusted template compile ở deploy | Chỉ operation/route đúng policy |
| TEA-04 | Baseline | Template đã compile được cache | Render không bị đếm nhầm compile |
| TEA-05 | Baseline | Data chứa literal delimiters | Không báo SSTI nếu không evaluation |
| TEA-06 | Baseline | User gửi text có dấu ngoặc nhọn | Không đủ evidence để kết luận attack |
| TEA-07 | Baseline | Template output HTML được escape | Render allowed và sink safe |
| TEA-08 | Baseline | Template output plain text | Không HTML pre-encode sai |
| TEA-09 | Baseline | Email transaction template v1 | Đúng registry ID/version |
| TEA-10 | Baseline | Background render theo job hợp lệ | Trusted tenant scope, metrics |
| TEA-11 | Source | Raw request body được chuyển thành template source | Policy deny trước compile |
| TEA-12 | Source | Unknown templateSource field trong API chỉ nhận ID | Schema reject, không compile |
| TEA-13 | Source | Stored user text được worker dùng làm source | Deny + event provenance |
| TEA-14 | Source | Partner webhook text đưa vào source | Deny theo trust boundary |
| TEA-15 | Source | CMS text chỉ render như text | Không false security alert |
| TEA-16 | Source | SourceClass client tự khai bundled | Bỏ lời tự khai, deny nếu không trusted |
| TEA-17 | Source | Template registry trả inactive version | Deny, reasonCode revoked |
| TEA-18 | Source | Template registry không có ID | Deny, không resolve dynamic path |
| TEA-19 | Source | Digest runtime khác approved digest | Integrity alert |
| TEA-20 | Source | Digest khớp nhưng registry bị sửa trái phép | Change/audit control phát hiện |
| TEA-21 | Auth | Viewer yêu cầu publish template | Deny, audit |
| TEA-22 | Auth | Editor preview đúng tenant | Allowed theo restricted policy |
| TEA-23 | Auth | Tenant A preview template B | Deny, không render |
| TEA-24 | Auth | Revoked editor tiếp tục preview | Deny theo current authz |
| TEA-25 | Auth | RequestId do caller tự chọn có controls | Không dùng raw làm trusted correlation |
| TEA-26 | Auth | Template ID hợp lệ nhưng action không được cấp | Deny |
| TEA-27 | Auth | Tenant admin muốn truy raw infrastructure traces | Phải có operator RBAC riêng |
| TEA-28 | Auth | Partner nhập tenantId không có quyền | Không tạo trusted tenant context |
| TEA-29 | Auth | Worker nhận job từ producer không tin cậy | Không cấp evaluation capability |
| TEA-30 | Auth | Registry object chuyển tenant ownership | Invalidate/recheck permissions |
| TEA-31 | Engine | Template helper hợp lệ | Allowed nếu được register |
| TEA-32 | Engine | Helper ngoài allowlist | Deny + helper class event |
| TEA-33 | Engine | Include partial cùng registry scope | Allowed |
| TEA-34 | Engine | Include partial ngoài registry/tenant | Deny + include event |
| TEA-35 | Engine | Invalid source syntax trong editor | Syntax event, không tự kết luận exploit |
| TEA-36 | Engine | Render thiếu context variable | Operational error, correlate release |
| TEA-37 | Engine | Sandbox denial có verified hook | Medium/high signal |
| TEA-38 | Engine | Engine không có sandbox hook | Không giả ghi fabricated violation |
| TEA-39 | Engine | Engine version thay sau deploy | Change metadata và regression |
| TEA-40 | Engine | Cấu hình autoescape tắt ngoài policy | Policy/config audit |
| TEA-41 | Engine | Raw compilation API xuất hiện ở route mới | Unexpected-evaluation alert |
| TEA-42 | Engine | Direct engine call bypass adapter | Inventory/static/integration phát hiện |
| TEA-43 | Engine | Runtime source digest drift trong cache | Integrity alert |
| TEA-44 | Engine | Safe helper nhận data ngoài tenant | Authz/data-isolation test fail |
| TEA-45 | Engine | Template syntax error chứa secret trong message | Không log raw detail |
| TEA-46 | Resource | Render vượt time budget | Timeout + bounded resource event |
| TEA-47 | Resource | Render output quá max bytes | Block/truncate theo policy |
| TEA-48 | Resource | Recursive partial include quá sâu | Budget/loader policy |
| TEA-49 | Resource | 1.000 concurrent preview requests | Quota và no event storm |
| TEA-50 | Resource | Engine process memory pressure | Isolate worker/alert đúng |
| TEA-51 | Telemetry | Event denied có đủ reason fields | Structured event đúng schema |
| TEA-52 | Telemetry | Event có raw template source | Privacy validation fail |
| TEA-53 | Telemetry | Event có raw context value | Privacy validation fail |
| TEA-54 | Telemetry | Event có full exception stack | Tách restricted log, không trong security metrics |
| TEA-55 | Telemetry | RequestId server-generated | Correlation đúng |
| TEA-56 | Telemetry | Event sourceClass lấy từ raw HTTP | Không tin field client |
| TEA-57 | Telemetry | SchemaVersion tăng | Collector/detector tương thích |
| TEA-58 | Telemetry | Lỗi serializer telemetry | Policy vẫn deny |
| TEA-59 | Telemetry | Telemetry collector down | Không fail-open evaluation |
| TEA-60 | Telemetry | Event queue bị nghẽn | Bounded drop/health signal |
| TEA-61 | Telemetry | Template ID có hàng triệu variants | Không metric-label cardinality explosion |
| TEA-62 | Telemetry | User input dùng làm event field key | Không chấp nhận |
| TEA-63 | Telemetry | Raw text chứa CRLF | Log viewer/collector xử lý an toàn |
| TEA-64 | Telemetry | Canary secret trong template context | Không trong event/alert/public response |
| TEA-65 | Telemetry | Canary secret trong URL header | Redacted/không capture |
| TEA-66 | Detection | Một compile denied ở non-editor route | Alert theo rule |
| TEA-67 | Detection | Một syntax error preview hợp lệ | Không high-severity incident |
| TEA-68 | Detection | Burst compile syntax errors | Threshold/correlation đúng |
| TEA-69 | Detection | 1 lỗi/1 request low volume | Ratio-only không false critical |
| TEA-70 | Detection | 10.000 failures high volume | Count/rate panel phản ánh |
| TEA-71 | Detection | Counter reset sau restart | PromQL vẫn hoạt động đúng |
| TEA-72 | Detection | Scrape intervals thay đổi | Test increase/rate semantics |
| TEA-73 | Detection | Alert for=5m | Pending→firing đúng |
| TEA-74 | Detection | Event đến trễ | Time window/dedup xử lý |
| TEA-75 | Detection | Duplicate eventId từ retry | Không tạo duplicate incidents |
| TEA-76 | Detection | Request có 3 events cùng cause | Một grouped alert |
| TEA-77 | Detection | Alert từ approved security scan | Enforcement vẫn bật, notification có policy |
| TEA-78 | Detection | Một endpoint hoàn toàn idle | Không alert sai “sensor silent” |
| TEA-79 | Detection | Live workload mất telemetry | Blind-spot alert |
| TEA-80 | Detection | Deployment legitimate source changes | Baseline theo release, không mute unauthorized change |
| TEA-81 | Response | Template compile bị chặn | HTTP/API public error không raw source |
| TEA-82 | Response | Engine exception trong GraphQL | Không raw error.extensions stack |
| TEA-83 | Response | Worker status failed | Không workerException.stack |
| TEA-84 | Response | HTML error page chứa text user | Text-safe, không XSS |
| TEA-85 | Response | Template preview allowed nhưng HTML unsafe | Output sanitizer/encoding test độc lập |
| TEA-86 | Response | PDF generation fail sau stream | No raw stack trong output artifact |
| TEA-87 | Storage | Output artifact tenant A | A-only permission |
| TEA-88 | Storage | Signed URL từ template export | Scope/expiry đúng |
| TEA-89 | Storage | Backup của template registry | ACL/encryption, không public |
| TEA-90 | Storage | Template revoked nhưng cache stale | Không render revoked source |
| TEA-91 | IR | Alert owner missing | Preflight rule validation fail |
| TEA-92 | IR | Sandbox violation event | Triage provenance + scope |
| TEA-93 | IR | High confidence attempt blocked | Phân biệt deny vs successful execution |
| TEA-94 | IR | Trusted template drift | Revoke/rollback approved version |
| TEA-95 | IR | Incidents nhiều tenants | Scope audit và communication policy |
| TEA-96 | IR | Telemetry unavailable trong incident | Ghi evidence limitations |
| TEA-97 | IR | Rollback sau fix | Monitors/test vẫn active |
| TEA-98 | IR | Chia sẻ alert screenshot ra public | Không lộ private metadata |
| TEA-99 | Regression | Nâng framework/engine/plugin | Instrumentation và policy tests PASS |
| TEA-100 | E2E | Request → gate → engine → event → rule → triage | Đúng prevention, telemetry và response |

### 20.1. Dùng ma trận theo kiến trúc thực tế

Nếu sản phẩm không cho tenant author template, các cases editor preview phải được thay bằng test “source không được chấp nhận”. Nếu có editor và sandbox, test đầy đủ role/publish/helper/quotas, không dùng rule deny mọi compile như trong một ứng dụng chỉ có bundled templates.

### 20.2. Test với resource giả thay vì helper nguy hiểm

Để chứng minh helper allowlist, tạo một fake helper chỉ tăng counter. Nếu nó bị cấm, counter phải bằng 0, engine phải trả policy denial và event không có raw content. Không cần dùng command execution hay truy xuất tệp thật để kiểm thử phòng vệ.

### 20.3. Test các khâu độc lập

Một test case nên assert cả:

~~~text
policy decision:
  correct allowed/blocked/failed

engine effect:
  no invocation on denial

event:
  correct reason, operation, requestId, bounded fields

detection:
  alert or no alert as expected

public response:
  safe code; no source, context, stack, secret

storage:
  no unauthorized output artifacts or jobs
~~~

Một rule có thể fire đúng nhưng policy gate sai; một policy gate đúng vẫn có thể mất telemetry. Hai lớp phải được kiểm thử độc lập rồi mới kiểm thử end-to-end.

### 20.4. Kiểm thử conformance khi thay đổi monitoring

Sau khi đổi schema event, PromQL label, template registry, engine plugin hoặc routing:

- Re-run representative positive/negative cases.
- Kiểm tra alert routing tới đúng owner.
- Kiểm tra no-alert ở benign input.
- Kiểm tra sample-rate/event drops.
- Kiểm tra data minimization/canary leaks.
- Kiểm tra dashboard vẫn phản ánh đúng số.
- Không để migration mở lại raw dynamic compilation.

## 21. Những sai lầm thường gặp khi thiết kế cảnh báo

### “Thấy hai cặp ngoặc nhọn là có SSTI”

Không. Chúng có thể là placeholder hợp lệ, đoạn hướng dẫn lập trình hoặc plain text. Cần evidence engine thực sự nhận untrusted source, policy deny hoặc sandbox event.

### “Mỗi lần render template phải tạo một security alert”

Không. Render trusted templates là công việc bình thường của ứng dụng. Log đầy đủ mọi render vào SIEM có thể tạo overload; dùng low-cardinality metrics và sampling, chỉ alert trên policy deviation hoặc anomalies có ngữ cảnh.

### “Có alert thì đã phòng được injection”

Không. Alert là detective control; **policy deny trước compile/render**, sandbox và quyền tối thiểu mới là preventive controls. Một engine đã thực thi side effect trước khi alert đến thì thông báo không thể hoàn tác hành động đó.

### “Tất cả syntax errors nghĩa là attacker đang dò SSTI”

Không. Editor previews, deploy lỗi schema context, localization placeholders và template version mismatch cũng gây syntax/render errors. Kiểm tra source provenance, route, release và actor trước khi phân loại.

### “Trả 500 và log stack là đủ để giám sát”

Không. Generic stack không cho biết **policy decision**, **sourceClass**, **operation** và **tenant authorization**; log raw stack có thể chứa secrets. Cần bounded structured security events và internal diagnostics có kiểm soát.

### “Autoescape của template engine ngăn SSTI”

Không. Autoescape chủ yếu giúp output HTML không bị diễn giải thành markup. Nó không tự ngăn untrusted source được template interpreter đánh giá. Phải kiểm soát nguồn source và capability của engine.

### “Sandbox có tên sandbox là chắc chắn không thể chạy hành vi ngoài ý định”

Không. Cần kiểm tra engine version, permissions, helpers, includes, object exposure, OS/process sandbox và cập nhật security patches. Một sandbox violation signal không thay kiểm thử policy và capability thật.

### “Template source đã nằm trong database nên đáng tin”

Không. DB có thể chứa nội dung do user/partner nhập, import legacy hoặc bị sửa trái workflow. Provenance phải được xác định bằng registry/publish workflow và authz, không chỉ bởi nơi lưu.

### “Registry record có sourceClass=bundled thì chắc chắn bundled”

Không nếu field có thể được client tạo/ghi. Provenance phải được kiểm soát, gắn immutable version/digest và được xác minh bởi service.

### “Hash template chứng minh template an toàn”

Không. Digest cho biết identity/integrity khi baseline được bảo vệ, không xác nhận security semantics. Digest không thay code review, sanitizer hay helper allowlist.

### “Không có alert nghĩa là không có lỗ hổng”

Không. Có thể thiếu instrumentation, worker bypass, collector outage, false negatives hoặc lỗi authorization/output sink mà template events không quan sát được.

### “Có thể log mọi template source để dễ điều tra”

Không. Source/context có thể chứa PII, secrets, business information. Data minimization và restricted evidence channel ưu tiên hơn raw payload capture.

### “Chỉ cần chặn những ký tự giống delimiter”

Không. Delimiters khác nhau theo engine, escaped text có thể vô hại và template injection không chỉ giới hạn ở một pattern. Regex có thể gây false positives/false negatives.

### “Chỉ cần gắn instrumentation ở HTTP controller”

Không. Worker, queue consumer, scheduled job, PDF/email renderer và stored-data path có thể đánh giá source ngoài HTTP ingress. Instrument engine adapter và inventory toàn bộ entry points.

### “Alert theo raw exception.message sẽ dễ hơn”

Không. Message có thể thay đổi theo version, chứa user input/secret, gây log injection/high cardinality. Dùng typed reason codes, exception details giữ trong restricted diagnostics.

### “Một ngưỡng tuyệt đối áp dụng được cho mọi route”

Không. Route preview có tỷ lệ syntax errors khác route production render. Baseline theo workload, trust tier, volume, release và data sensitivity.

### “Tỷ lệ lỗi cao luôn nghiêm trọng dù chỉ có một request”

Không. Cần absolute sample floor. Một lỗi duy nhất trong traffic nhỏ có thể có tỷ lệ 100% nhưng chưa chứng minh incident.

### “Khi chạy security scan thì tắt toàn bộ alerts và policy”

Không. Có thể mute notification có scope trong test window, nhưng giữ policy enforcement và telemetry. Một scanner không được quyền mở engine runtime capability.

### “Hệ thống giám sát down thì cho render qua để duy trì tính năng”

Không nên áp dụng chung cho security decisions. Nếu registry/authz không khả dụng, policy critical cần fail closed; mất telemetry không được làm bypass. Phân biệt availability của monitoring với enforcement.

### “Đếm đủ 100 case nghĩa là có 100% coverage”

Không. Coverage là độ phủ **entry points, trust boundaries, engines, worker paths và policies thực tế**, không phải số lượng test rows.

### “Có một sandbox deny là xác nhận compromise”

Không. Nó có thể là blocked attempt hoặc editor mistake. Xác minh liệu code đã chạy, output/capability bị tác động và có data leak hay không, rồi mới kết luận.

### “GraphQL/REST đã deny thì PDF/email export cũng deny”

Không mặc định. Các services/queues có authz, runtime roles và template adapters riêng. Cần kiểm thử mọi output pipeline.

### “Không cần quan tâm đến output encoding vì template có source trusted”

Không. Trusted template có thể render untrusted data vào HTML/URL/JS/CSS sinks; XSS vẫn có thể xảy ra nếu output không được encode đúng context.

### “Một prompt template giống hệt server-side template injection”

Không. Prompt injection liên quan đến authority của instruction với model/tools; SSTI liên quan template parser/evaluation capabilities. Hai lớp có thể chồng lấn ở workflow nhưng cần threat model và detections riêng.

### “Chỉ cần notification alert, không cần runbook”

Không. Alert thiếu owner, scope, các bước triage/containment và quyền truy logs sẽ dễ bị bỏ qua. Detection rule phải được quản trị như code vận hành.

### “Chỉ cần phát alert, không cần đo false positives”

Không. Một hệ thống alert có quá nhiều nhiễu làm mất tín hiệu quan trọng. Đo precision, coverage, triage latency, drop rate và phản hồi của người trực ca để tuning.

## 22. Checklist thiết kế, triển khai và review

### 22.1. Threat model và preventive boundary

- [ ] Đã phân biệt template source và template data trong mỗi use case.
- [ ] Đã inventory mọi compile/render entry point của HTTP, worker và batch.
- [ ] Có registry hoặc provenance mechanism do server sở hữu.
- [ ] Template ID/version là references, không là authority.
- [ ] AuthN/AuthZ kiểm tra ai được edit, preview, publish, render và include.
- [ ] Tenant scope cho template và data context được kiểm tra.
- [ ] API chỉ cần text không đưa user string vào compile/render-from-string.
- [ ] Dynamic user-authored templates có sandbox policy và use case rõ.
- [ ] Helper, filter, partial/include và loader allowlists được định nghĩa.
- [ ] Template runtime không có quyền DB/filesystem/network/process không cần.
- [ ] Runtime engine version/dependency có patch/update process.
- [ ] Context chỉ chứa fields cần thiết, không truyền environment/secrets toàn bộ.
- [ ] Có max render time, output bytes, depth, concurrency và worker quotas.
- [ ] Output HTML/URL/JS/CSV/PDF có encoding/sanitization theo sink.
- [ ] Registry changes có approval/audit/version/digest policy.
- [ ] Missing authz/provenance gây deny, không fallback thành untrusted compile.

### 22.2. Telemetry event design

- [ ] Có event taxonomy allowed/denied/failed/sandbox/budget/source-changed rõ ràng.
- [ ] Event ghi actual policy decision, không suy từ regex delimiter một mình.
- [ ] Compile và render được đo riêng.
- [ ] Engine/route/sourceClass/trustTier lấy từ trusted runtime metadata.
- [ ] Có schemaVersion và reasonCode enum do server kiểm soát.
- [ ] Có requestId/traceId phù hợp correlation, không raw client field.
- [ ] Có templateId/version hoặc registry ref bounded khi cần.
- [ ] Tenant/principal references chỉ lưu ở kênh có RBAC.
- [ ] Không log raw template source, render context hoặc user input theo mặc định.
- [ ] Exception stack/cause chỉ ở internal diagnostics có redaction khi cần.
- [ ] Không log SQL/password/token/Authorization/Cookie trong events.
- [ ] Structured log field names không bị raw input điều khiển.
- [ ] Prometheus labels có cardinality được kiểm soát.
- [ ] Event body/error value có length caps.
- [ ] Collector, queue, exporter có encryption, access controls, retention.
- [ ] Sensor health, event drop và lag được giám sát riêng.
- [ ] Telemetry outage không được bypass authorization/policy gates.
- [ ] Canary secret test chứng minh raw values không leak.

### 22.3. Detection logic và alert routing

- [ ] Rules phân biệt policy deny, sandbox violation, syntax failure và source drift.
- [ ] Không coi delimiter pattern một mình là confirmed SSTI.
- [ ] Có route/trust tier/role và release context để giảm false positives.
- [ ] High-confidence rule dựa trên compile/render policy events.
- [ ] Source integrity mismatch có alert độc lập.
- [ ] Sandboxed helper/include violations được map typed reason.
- [ ] Resource budget alerts kết hợp load baseline và trust tier.
- [ ] Compile syntax errors được baseline cho editor và production riêng.
- [ ] Count thresholds đi kèm ratio/sample floors khi thích hợp.
- [ ] PromQL rules đã được test với fixtures/counter resets.
- [ ] Alert grouping/dedup tránh incident storm.
- [ ] Security vs reliability alerts có routing riêng nhưng correlation chung.
- [ ] Alert severity gắn với business impact, không chỉ error count.
- [ ] Có owner, escalation path và runbook link nội bộ.
- [ ] Notification không chứa raw source/context/secrets.
- [ ] Approved scanner windows có notification suppression có phạm vi.
- [ ] Không tắt enforcement khi mute một security scan.
- [ ] Dashboard cho phép xem blind spots và policy/engine releases.
- [ ] Alert silence/mute/acknowledge có audit và expiry.
- [ ] Mọi rule change trải qua review và regression.

### 22.4. Testing, incident response và lifecycle

- [ ] Có unit test policy deny trước engine invocation.
- [ ] Có allowed-render test không tạo security alert.
- [ ] Có benign text chứa delimiters không false positive.
- [ ] Có stored-data-to-worker evaluation deny test.
- [ ] Có test cross-tenant template reference và context isolation.
- [ ] Có test helper/include/loader deny bằng fake capability vô hại.
- [ ] Có test source digest mismatch và version revocation.
- [ ] Có test time/output/depth budget và overload.
- [ ] Có test telemetry pipeline mất kết nối.
- [ ] Có test collector drop/counter reset/time-series rule.
- [ ] Có test alert grouping và owner routing.
- [ ] Có canary privacy test cho events, metrics và notifications.
- [ ] Có test public error response không raw stack/template source.
- [ ] Có test output artifact không tạo khi policy deny.
- [ ] Có E2E qua proxy → service → adapter → engine → SIEM.
- [ ] Có inventory/coverage report cho mọi template engines đang dùng.
- [ ] Có runbook xác định blocked attempt khác confirmed impact.
- [ ] Có containment path revoke version/disable feature/safe rollback.
- [ ] Evidence thu thập vào restricted incident store với retention.
- [ ] Sau incident có root-cause fix, regression và alert tuning.
- [ ] Tách hoàn thành viết bài Step 4 với Content QA Step 6.

## 23. Câu hỏi tự đánh giá

**Câu 1. Template evaluation alert là gì?**

**Trả lời:** Là cảnh báo dựa trên telemetry tại ranh giới parse/compile/render hoặc sandbox/policy, dùng để phát hiện template evaluation bất thường, nguồn không được phép, helper/include vi phạm hoặc risk signals được correlated. Nó không thay preventive controls.

**Câu 2. Vì sao không alert mọi lần render?**

**Trả lời:** Render trusted template với data hợp lệ là chức năng bình thường. Alert một-một tạo noise; nên dùng aggregate metrics, sampling và rule tập trung policy deviations.

**Câu 3. Template source và template data khác nhau thế nào?**

**Trả lời:** Source chứa cú pháp engine có thể được parse/evaluate; data là values được bind vào template và cần output encoding theo sink. Biến data thành source là sự thay đổi trust boundary quan trọng.

**Câu 4. Một text chứa chuỗi {{ value }} có phải chứng minh SSTI không?**

**Trả lời:** Không. Nó có thể là văn bản bình thường hoặc một placeholder được escape. Cần biết engine có nhận text đó làm source hay không, có evaluation/permission violation nào xảy ra không.

**Câu 5. Vì sao source provenance quan trọng hơn regex delimiter?**

**Trả lời:** Nó xác định source được tạo từ bundled code, approved registry hay input chưa tin, cùng quyền publish/render. Dữ liệu này gần chính sách hơn một pattern xuất hiện trong chuỗi.

**Câu 6. Một endpoint không hỗ trợ template editor nhận raw source nên làm gì?**

**Trả lời:** Reject ở input schema hoặc policy boundary, không compile. Nếu source đã tới compile adapter, ghi structured deny event có reason untrusted_template_source.

**Câu 7. Bị chặn và bị khai thác thành công khác nhau như thế nào?**

**Trả lời:** Bị chặn nghĩa là policy từ chối trước evaluation. Khai thác thành công đòi evidence engine đã thực hiện hành động trái phép hoặc dữ liệu bị ảnh hưởng. Không đồng nhất hai trạng thái.

**Câu 8. Một render.allowed event chứng minh output XSS-safe không?**

**Trả lời:** Không. Trusted template có thể render untrusted data sai HTML/JS/URL context. Output escaping/sanitization cần kiểm tra riêng.

**Câu 9. Autoescape của Jinja2 có làm template source chưa tin thành an toàn không?**

**Trả lời:** Không. Autoescape chủ yếu xử lý HTML output; arbitrary expression evaluation, object/helper access và loader permissions là vấn đề khác.

**Câu 10. Template editor được phân quyền có thể compile templates từ tenant user không?**

**Trả lời:** Có thể nếu đó là tính năng được thiết kế rõ với sandbox/capability restrictions, authorization, tenant isolation, versioned publish, resource limits và monitoring. Không nên blanket-deny mọi compile trong use case này.

**Câu 11. Vì sao không log raw template source?**

**Trả lời:** Template có thể chứa PII, secrets, business rules hoặc user-controlled log injection text. Thường chỉ cần registry ID/version, trust tier, policy decision và requestId để triage.

**Câu 12. Render context có được ghi đầy đủ để chẩn đoán không?**

**Trả lời:** Không theo mặc định. Context có thể chứa email, địa chỉ, payment references hoặc dữ liệu tenant khác. Dùng contextSchemaId, metadata bounded và evidence flow riêng khi thật sự cần.

**Câu 13. Template hash/digest có chứng minh template an toàn không?**

**Trả lời:** Không. Digest giúp xác định identity/integrity nếu baseline trusted, nhưng không chứng minh semantic security. Cần source review, sandbox và authorization.

**Câu 14. Khi nào một helper.denied event đáng điều tra?**

**Trả lời:** Khi sandbox/adapter tin cậy chặn helper ngoài allowlist, đặc biệt nếu helper có capability nhạy cảm hoặc template source chưa tin. Cần kiểm tra publish workflow, phiên bản và side effects.

**Câu 15. Một syntax failure trong editor preview có chắc là tấn công?**

**Trả lời:** Không. Có thể là lỗi biên tập. Correlate với role, route preview, trust tier, tần suất, deployment và policy violations khác.

**Câu 16. Vì sao cần instrument cả worker và queue?**

**Trả lời:** Stored user text hoặc job payload có thể được compile sau HTTP request, khi ingress monitoring không còn thấy hành vi. Instrument tại engine adapter và mọi async entry points.

**Câu 17. Vì sao không dùng raw template ID làm metric label khi có hàng triệu templates?**

**Trả lời:** Nó tạo high cardinality, tăng tài nguyên/cost và có thể lộ identifier. Dùng fixed labels, tìm chi tiết trong event store có quyền qua requestId/templateRef.

**Câu 18. Alert rule cho một policy denial có nên fire ngay không?**

**Trả lời:** Với route không cho dynamic compile, một denied event có thể đáng điều tra. Tuy nhiên severity và routing tùy sensitivity, false-positive baseline và reliability của sensor; “alert” không tự nghĩa đã khai thác thành công.

**Câu 19. Vì sao chỉ có tỷ lệ syntax error là không đủ?**

**Trả lời:** Một lỗi trong một lần compile có tỷ lệ 100% nhưng volume nhỏ. Cần sample floor, absolute count, route baseline và các signal policy bổ sung.

**Câu 20. Khi telemetry không sẵn sàng, có nên bỏ policy gate không?**

**Trả lời:** Không. Enforcement và observability phải tách biệt. Policy deny vẫn deny khi logger/SIEM down; đồng thời cảnh báo coverage gap theo telemetry health.

**Câu 21. Sensor im lặng có phải luôn là lỗi không?**

**Trả lời:** Không. Workload idle có thể không phát event. So sánh với traffic/job baseline, health heartbeat, drop counters và release để biết sensor bị hỏng hay đơn giản không có tác vụ.

**Câu 22. Tại sao cần phân biệt compile với render?**

**Trả lời:** Engine có thể compile một lần và render nhiều lần từ compiled artifact. Nếu đếm render thành compile attempts, sẽ sai baseline và tạo cảnh báo giả.

**Câu 23. Một source digest mismatch là dấu hiệu của điều gì?**

**Trả lời:** Có thể là unauthorized source mutation, cache drift hoặc deployment mismatch. Cần containment/điều tra integrity và change audit, không tự khẳng định attacker đã chèn code.

**Câu 24. Tại sao không được tắt toàn bộ alert khi security scanner chạy?**

**Trả lời:** Kiểm thử hợp lệ không nên làm vô hiệu policy. Có thể suppress notification theo thời gian/identity được duyệt trong khi giữ event logging và enforcement.

**Câu 25. Cảnh báo tốt nên mang những thông tin nào?**

**Trả lời:** Service/route, reason code, severity, trust tier, affected scope đã phân loại, eventId/requestId, time window, owner và runbook. Tránh raw source/context, secrets và stack trace.

**Câu 26. Tại sao phải test rằng engine chưa được gọi khi deny?**

**Trả lời:** Nếu deny chỉ xảy ra sau evaluation, side effects có thể đã thực hiện. Test counter/mock engine chứng minh policy chặn trước khi thực thi.

**Câu 27. Template engine sandbox có thay thế OS/network least privilege không?**

**Trả lời:** Không. Sandbox thư viện có thể thiếu capability restrictions hoặc có lỗi; process isolation, restricted credentials, outbound network policy và resource budgets vẫn quan trọng.

**Câu 28. Cross-tenant leak có thể xảy ra dù template không vi phạm policy không?**

**Trả lời:** Có. Template render hợp lệ nhưng data context lấy từ tenant khác sẽ tạo leak; phải có authorization/data scoping và test riêng.

**Câu 29. Vì sao template evaluation monitoring không giống prompt injection detection?**

**Trả lời:** Template engine parse/evaluate một ngôn ngữ với capabilities xác định; prompt injection liên quan nguồn instructions và authority của model/tools. Có thể kết hợp trong một sản phẩm nhưng enforcement/detection boundaries khác nhau.

**Câu 30. Những bất biến cốt lõi của Template evaluation alert là gì?**

**Trả lời:** Chỉ source được phép được evaluate; user data không ngầm trở thành template code; deny được thực thi trước engine; telemetry mô tả đúng event mà không rò dữ liệu; rules dùng provenance/context để giảm noise; và mỗi incident có khả năng correlation, triage, containment, regression testing.

## Kết luận

**Template evaluation alert là mắt xích quan sát được của một ranh giới an ninh**, không phải một regex phát hiện dấu ngoặc nhọn trong request. Một thiết kế tốt phải bắt đầu từ **nguồn template đáng tin và quyền compile/render**, rồi instrument chính các điểm resolve/compile/render/helper/include, thu structured event có thể đối chiếu với policy và biến chúng thành cảnh báo có severity, owner, runbook và incident evidence.

Các mẫu giám sát cần phân biệt **render hợp lệ**, **policy denial**, **sandbox/helper violation**, **syntax/reliability failure** và **source integrity drift**. Rules nên kết hợp volume, tỷ lệ, sourceClass, route, trust tier, release context và telemetry health; đồng thời tránh alert fatigue, false positives và việc chuyển raw template/context/secrets sang logs hoặc notifications.

Quan trọng nhất, **cảnh báo không thay thế việc ngăn injection tại nguồn**. Mọi untrusted input cần giữ vai trò data; khi có tính năng user-authored templates phải áp sandbox, giới hạn capabilities, tenant authorization, resource budgets và output encoding theo sink. Kiểm thử end-to-end cần chứng minh cả **lệnh đánh giá không được phép đã bị chặn**, **telemetry được ghi đúng nhưng không lộ dữ liệu**, và **đội vận hành có thể phản ứng hiệu quả mà không nhầm một tín hiệu bị chặn thành sự cố khai thác đã xảy ra**.















