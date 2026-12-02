# DAST injection scan: Kiểm thử động lỗ hổng injection có kiểm soát trong DevSecOps

## 1. DAST injection scan là gì?

**Dynamic Application Security Testing (DAST)** là kỹ thuật đánh giá bảo mật bằng cách **tương tác với một ứng dụng đang chạy** qua giao diện của nó — HTTP, API, GraphQL, WebSocket hoặc những luồng có thể tự động hóa khác — rồi quan sát phản hồi, hành vi và bằng chứng phụ để phát hiện điểm yếu bảo mật. DAST injection scan tập trung vào khả năng **dữ liệu không tin cậy vượt ranh giới dữ liệu–cú pháp** và được ứng dụng hoặc hệ thống phía sau diễn giải thành truy vấn, câu lệnh, biểu thức hay nội dung thực thi.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, chủ đề này kết nối các kiến thức về SQL/NoSQL injection, OS command, LDAP/XPath, server-side template injection (SSTI), XSS, XML/XXE, prompt injection, parameterization, output encoding và phòng vệ đúng ngữ cảnh với **quy trình kiểm thử vận hành**. Mục tiêu không phải đơn thuần chạy scanner rồi xem có bao nhiêu cảnh báo, mà là:

> **Tạo bằng chứng có thể tái hiện về những ranh giới injection đã được kiểm thử, phân biệt ứng dụng an toàn với nơi dữ liệu có khả năng thành cú pháp, và đưa các kiểm thử có giới hạn trở thành phần lặp lại được của chu kỳ phát triển.**

DAST có thể là:
- **Passive:** Quan sát traffic/response mà không tạo probe tấn công chủ động, ví dụ cookie flags, headers, error leakage, dấu hiệu reflection.
- **Active:** Gửi các input thử nghiệm có chủ đích để quan sát khả năng injection; có thể tạo side effects, tải hoặc timeout nếu không giới hạn.
- **Authenticated:** Quét trong ngữ cảnh user/role cụ thể, nhằm phát hiện các surfaces chỉ xuất hiện sau login.
- **API-driven:** Dựa vào OpenAPI/GraphQL schema, traffic recording hoặc test harness để khám phá endpoints không dễ thấy qua crawler.
- **Continuous:** Chạy theo cadence/CI/CD và đối chiếu kết quả với baseline, ownership, remediation.

### Mục tiêu học tập

Sau bài học, người đọc có thể:
1. Giải thích DAST khác SAST, IAST, SCA, unit/integration test và penetration testing như thế nào.
2. Thiết lập phạm vi quét hợp pháp, môi trường thử nghiệm và ngân sách an toàn cho injection probes.
3. Khám phá điểm nhận input của HTML app, SPA, REST, GraphQL, file/import, webhook và các worker bất đồng bộ.
4. Quản lý phiên đăng nhập, CSRF, roles và dữ liệu thử trong một authenticated DAST campaign.
5. Xác định dấu hiệu SQL/NoSQL, OS command, LDAP/XPath, SSTI, XSS, XXE và các parser injection khác **mà không đồng nhất cảnh báo với lỗ hổng xác nhận**.
6. Phân biệt reflected/stored/DOM XSS, blind/second-order cases, error/time-based signals và out-of-band evidence.
7. Sử dụng công cụ DAST được phê duyệt với giới hạn tốc độ, độ dài input, retry, scope, request methods và thời gian.
8. Tích hợp passive/active scans, API test cases, artifact reports và triage vào CI/CD.
9. Kiểm chứng false positives/false negatives với bằng chứng parser-level, authorization và hành vi nghiệp vụ.
10. Biến một phát hiện thành fix + regression test ở đúng ranh giới, không chỉ thêm blacklist hoặc WAF rule.

## 2. DAST nằm ở đâu trong chiến lược kiểm thử bảo mật?

| Kỹ thuật | Quan sát chính | Mạnh ở đâu? | Giới hạn |
| --- | --- | --- | --- |
| **SAST** | Source/bytecode, dataflow, rules | Phát hiện source→sink, raw SQL concat | Không tự chứng minh runtime exploitability |
| **DAST** | Traffic và ứng dụng đang chạy | Tìm hành vi có thể kích hoạt qua interface | Không thấy mọi đường code, root cause có thể mờ |
| **IAST** | Instrumentation trong runtime | Thấy call path/taint ở runtime | Cần agent/hỗ trợ framework, coverage phụ thuộc traffic |
| **SCA** | Dependency graph/advisories | Biết package/version có known issues | Không phát hiện raw concatenation do app tự viết |
| **Unit/security test** | Hàm/module cụ thể | Xác nhận invariant deterministic, nhanh | Có thể bỏ sót gateway/driver thực |
| **Integration test** | Nhiều thành phần chạy cùng | Xác nhận parser, DB, authz thực | Tốn setup, giới hạn scenario |
| **Penetration test** | Human-led, threat-driven | Khám phá logic phức tạp, chain nhiều lỗi | Không phải thay thế automated regression |
| **Fuzzing** | Input mutation có thể rất rộng | Edge cases, parser/resource bugs | Cần oracle và budget; không tự biết business policy |

DAST tạo giá trị khi trả lời: “**Ứng dụng thực sự trả lời thế nào khi nhận một input cụ thể trong quyền cụ thể?**” SAST giúp hỏi thêm: “**Input đi qua code nào và sink nào mới là nguyên nhân?**”

### 2.1. DAST không phải công cụ xác nhận không có injection

Một kết quả “0 findings” có thể chỉ nghĩa là:
- Scanner không khám phá endpoint.
- Không đăng nhập được.
- Không có quyền vào đúng chức năng.
- Trường input không được quét.
- Tham số nằm trong JSON nested body mà scanner không mutate.
- Sink xử lý bất đồng bộ nên kết quả không xuất hiện trong response.
- Ứng dụng trả lỗi đồng nhất nên detector không có oracle.
- WAF/rate limiter chặn scanner trước khi tới app.
- Scan bị timeout/cắt ngắn.
- Scanner chưa có rule hỗ trợ loại parser.

**Không có cảnh báo không phải bằng chứng toàn bộ ứng dụng an toàn.** Báo cáo phải nêu **coverage và các khoảng trống đã biết**.

### 2.2. DAST cũng không tự kết luận mức độ tác động

Một input lạ làm API trả `500` có thể do validation bug, SQL parser, dependency exception hoặc gateway timeout. Chỉ khi có bằng chứng đủ mạnh về **dữ liệu làm thay đổi query/expression/command semantics** mới nên kết luận injection; tác động đọc/ghi dữ liệu, leo quyền, RCE hoặc exfiltration phải đánh giá riêng theo quyền thực tế.

## 3. Threat model: nguồn dữ liệu, interpreter và đường quan sát

```mermaid
flowchart TD
    A["Test client / DAST scanner"] --> B["Gateway + authn + rate controls"]
    B --> C["HTTP/API parser"]
    C --> D["Business validation + authz"]
    D --> E{"Interpreter boundary"}
    E -->|"SQL / NoSQL"| F["Database/query engine"]
    E -->|"OS command"| G["Subprocess"]
    E -->|"Template / HTML"| H["Renderer / browser"]
    E -->|"LDAP / XPath / XML"| I["Directory / XML processor"]
    E -->|"LLM / tools"| J["Agent tool adapter"]
    F --> K["Response / state / telemetry"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["DAST detection + triage"]
    M["SAST, schema and code review"] --- E
    N["Safe test harness + scope"] --- A
```

Một injection path cần phân tích:
- **Source:** user input hoặc dữ liệu đã được ghi/import trước đó.
- **Transform:** parsing, normalization, templating, encoding, validation, sanitization.
- **Sink:** SQL execute, MongoDB find, OS spawn, template compile, XPath evaluate, browser HTML parser, tool execution.
- **Control:** parameterization, typed query builder, safe argv, output encoding, parser options, schema, authorization.
- **Observation:** response status/body, DB state, audit event, log/test instrumentation, timing, browser DOM, callback tới test collector.

**Mỗi parser có grammar riêng**. Một scalar đã parameterized vào SQL vẫn có thể trở thành regex syntax trong DB regex function; một GraphQL variable không tự bảo vệ SQL ở resolver; HTML escaping không tương đương escaping trong JavaScript literal hoặc URL.

### 3.1. Những nguồn không thể khám phá bằng chỉ một HTTP crawler

DAST thường bắt đầu từ web/API nhưng ứng dụng có thể có:
- Import files qua S3/object storage.
- Event-driven queue consumers.
- Scheduled jobs đọc DB-stored filters.
- Partner webhooks.
- Email attachment handlers.
- PDF/HTML renderers tải resources.
- GraphQL subscription/WebSockets.
- Internal RPC/gRPC services.
- Tool calls và LLM workflows.

Cần tạo **test adapters/harness** hoặc bổ sung integration tests cho những surfaces không có URL request trực tiếp; không giả vờ scanner HTTP đã bao phủ chúng.

## 4. Quy tắc đầu tiên: scope, authorization và ngân sách an toàn

Chỉ chạy active DAST trên **hệ thống, môi trường và hành động được phép**. Với CI, ưu tiên application stack tạm thời (ephemeral) hoặc staging được chuẩn bị dữ liệu tổng hợp. Không tự quét production, partners hoặc public endpoints chỉ vì URL có thể truy cập.

Một scope statement nên ghi:
- Approved hosts/IP/CIDRs và environments.
- Base URLs/paths và out-of-scope routes.
- Có cho phép redirects/cross-domain/SSO calls hay không.
- Test roles/accounts/tenants.
- Allowed HTTP methods, file upload, state-changing operations.
- Max requests/time, concurrency, per-host rate.
- Max request body/file size và query depth.
- Timeout và retry policy.
- Có được dùng time-based probes, out-of-band collectors, browser automation không.
- Monitoring/rollback/kill switch và owner.
- Data handling cho logs/evidence/screenshots.

### 4.1. Những chức năng nên cấm trong active scan mặc định

Với môi trường dùng chung hoặc dữ liệu thật, tránh tự động:
- Delete/disable users, invoices, payments, orders, audit records.
- Thay email/password, API keys, MFA, roles.
- Thực hiện chuyển tiền, đặt hàng, gửi email/SMS thật.
- Upload nội dung gây xử lý tốn tài nguyên, nén/giải nén lớn.
- Tạo hàng nghìn bản ghi không có cleanup.
- Import/export dữ liệu khách hàng thật.
- Tạo workflows có side effects ở dịch vụ thứ ba.
- Test command/SQL write hoặc time-based payloads không có resource budget.

Một scanner có thể gửi các requests không phá hoại theo lý thuyết nhưng **endpoint thực thi ghi dữ liệu khi nhận POST/PUT/PATCH**. Vì vậy phải biết semantics trước khi bật active scan.

### 4.2. Kill switch và kế hoạch dừng

Dừng scan khi:
- Error rate, CPU, DB load hoặc queue depth vượt ngưỡng phê duyệt.
- Có side effect trái dự kiến.
- Cảnh báo rate limiting hoặc account lockout.
- Dữ liệu thật xuất hiện trong evidence.
- Scanner ra khỏi scope qua redirect/crawl.
- Endpoint bên thứ ba bị gọi không được phép.
- Môi trường test không còn isolated.

Không tiếp tục tăng số probes để “tìm thêm evidence” khi hệ thống có dấu hiệu quá tải. Có thể chuyển thành một testcase nhỏ đã được kiểm soát để nhà phát triển xác minh.

## 5. Phân loại môi trường quét

| Môi trường | Dùng khi nào | Rủi ro/giới hạn |
| --- | --- | --- |
| Local test instance | Phát triển detector và test bảo mật | Khác topology/dependency production |
| Ephemeral PR environment | CI theo commit/PR, synthetic users | Setup và chi phí infra |
| Dedicated staging | Test auth/API/proxy/DB thực | Có thể dùng chung; cần quota và cleanup |
| Pre-production isolated clone | Test sản phẩm gần production | Dữ liệu/secret phải được làm sạch |
| Production passive | Quan sát không mutate, có approval | Vẫn phải kiểm tra privacy/scope |
| Production active | Chỉ trường hợp được tổ chức cho phép rõ | Nguy cơ side effects và availability cao |

**Production traffic capture** có thể mang dữ liệu nhạy cảm dù scanner không active. Nếu record/replay, scrub secrets, PII, authorization headers và test lại trên môi trường synthetic.

### 5.1. DAST ở CI không nên làm môi trường test bị tấn công chéo

Nếu các pull requests dùng chung staging:
- Một scan có thể mutate dữ liệu của PR khác.
- Các accounts/sessions bị dùng đồng thời.
- DAST results bị nondeterministic.
- Rate limits tác động nhóm khác.
- Một finding có thể đến từ version không phải commit đang review.

Ưu tiên ephemeral stacks hoặc cô lập bằng namespace/DB/tenant/test users và build ID. Ghi rõ **artifact version** của target.

### 5.2. Synthetic dữ liệu và cleanup

Dữ liệu thử nên có:
- Test tenant IDs không giống production.
- Users ở nhiều roles.
- Một số records hợp lệ, liên quan trực tiếp tới testcase.
- Seed/reseed scripts do chính pipeline quản lý.
- Idempotent reset/cleanup.
- Không dùng real tokens/PII.
- Fake outbound email/SMS/payment/webhook providers.

Mục tiêu là xác minh injection và authorization, **không tạo thêm rủi ro cho người dùng thật**.

## 6. Chuẩn bị campaign: input surface inventory

Một DAST injection scan tốt bắt đầu từ **bảng điểm nhập input**, không chỉ URL list.

| Surface | Input tiêu biểu | Sink/semantics cần xem |
| --- | --- | --- |
| HTML form | Search, login, contact, profile | SQL, template, HTML |
| REST query/path | `sort`, `filter`, resource ID | SQL/NoSQL, path, cache |
| JSON body | Nested filters, arrays, strings | NoSQL/SQL, expression builders |
| Multipart | Filenames, text fields, files | OS tools, XML/PDF/parser, paths |
| GraphQL | Variables, query document | GraphQL parser, resolver/DB |
| WebSocket | Event data, messages | App command handlers |
| File import | CSV, XML, archives | Formula injection, XXE, template |
| Webhook | Partner payload, headers | Signature auth, DB, template |
| Stored configuration | Saved reports/filters | Second-order query injection |
| Rich text | Markdown/HTML, links | XSS, URL injection |
| Search DSL | Operators, wildcards | Search grammar/complexity |
| Agent tools | Tool arguments, URLs, prompts | Prompt injection, tool authorization |

### 6.1. Input type ảnh hưởng probe

Một test value là string có thể không đi tới sink nếu endpoint nhận integer/enum. Scanner cần hiểu:
- String/number/boolean/null/array/object.
- Required vs optional fields.
- Content-Type/charset.
- Application-level signatures.
- Session and CSRF token.
- Idempotency keys.
- Normalization/encoding rules.
- Nested paths và arrays.
- Field dependencies và preconditions.

Một probe bị reject bởi JSON schema trước khi vào sink không chứng minh sink an toàn; nó chỉ cho thấy **guard ở đường thử đó** đang từ chối input.

## 7. Discovery: crawler, API spec, traffic replay và manual seeds

DAST cần đạt **coverage** trước khi phát hiện. Những nguồn seed:
- Public documentation và route inventory.
- OpenAPI documents từ phiên bản ứng dụng được test.
- GraphQL schema/operations được phép.
- Browser-assisted crawler cho SPA.
- API integration test traffic.
- HAR/proxy recordings **đã xử lý secrets**.
- Curated login/workflow journeys.
- Async job enqueue endpoints và status endpoints.

### 7.1. Spider/crawler có thể bỏ qua những gì?

- Chức năng sau đăng nhập.
- Hidden state transitions.
- JavaScript-rendered routes không có link truyền thống.
- API calls khởi tạo sau user interaction.
- Dynamic form fields.
- GraphQL mutations.
- Content loaded từ infinite scroll.
- File upload/import.
- Cấu hình report lưu trong DB.
- Kết quả chỉ có sau queue worker.

Không lấy số URL spider được làm metric duy nhất. Ghi **operation coverage**, roles và input fields đã kiểm tra.

### 7.2. Avoid scope creep khi crawl

Link dẫn sang:
- SSO provider.
- Payment gateway.
- Partner documentation.
- Social login page.
- External image/CDN endpoint.

không tự được phép active scan. Dùng in-scope path/host restrictions và disable unrestricted redirect following/cross-domain spider theo tool. Không để scanner mutate endpoints bên ngoài.

### 7.3. OpenAPI là hợp đồng, không phải bằng chứng runtime

Spec có thể stale; runtime có thể có deprecated routes hoặc undocumented params. So sánh:
- Observed endpoints.
- OpenAPI schema/version.
- Route inventory từ source/traffic.
- Application error/status semantics.

Khi thiếu endpoint, sửa discovery. Khi một endpoint xuất hiện ngoài spec, ghi gap và xác minh quyền scope trước khi scan.

## 8. Authenticated DAST: sessions, CSRF và nhiều vai trò

Một anonymous scan thường chỉ thấy landing/login; những injection sinks quan trọng có thể ở admin/report/search/import sau auth.

### 8.1. Tạo test accounts theo quyền

Ví dụ:
- `viewer-A` thuộc tenant A.
- `editor-A` thuộc tenant A.
- `admin-A` thuộc tenant A.
- `viewer-B` thuộc tenant B.

Mỗi account có test dataset và session riêng; không chia cookies/tokens giữa roles. Nếu scanner hỗ trợ user context, gắn session cùng operation coverage; nếu không, dùng recorded API workflows hợp lệ và kiểm soát token rotation.

### 8.2. Authentication phải có health check

Một test scan có thể âm thầm bị logout sau vài requests. Cần xác nhận:
- Authenticated landing/API trả dữ liệu đúng role.
- Login refresh/MFA test path được hỗ trợ.
- CSRF token được cập nhật.
- Session không bị lock do probes.
- Scanner không dùng cookie của user thật.
- Permission-denied cases có expected response.

**Một report “0 SQLi” sau khi scanner nhận toàn 401/403 không phải scan thành công.**

### 8.3. BOLA/IDOR là vấn đề riêng

DAST injection scan có thể phát hiện rằng user A sửa resource ID và xem dữ liệu B; đó là lỗi authorization, không phải SQL injection nếu SQL vẫn parameterized. Dù vậy nên kiểm tra **tenant scoping** khi xác minh impact để không nhầm grammar control với access control.

## 9. Baseline trước active scan

Trước khi mutate input, gửi một số **positive control requests hợp lệ** và đo:
- HTTP status, response contract.
- Response time distribution trong môi trường test.
- Request ID và trace path.
- Đã đến DB/search/worker chưa.
- Cache headers và cache hit behavior.
- WAF/rate limiting response.
- DB row count/side effect counters nếu test harness cung cấp.
- Auth session còn hợp lệ.
- Proxy/downstream dependencies đang khỏe.

Nếu baseline vốn trả `500`, một `500` sau probe không nói nhiều về injection. Nếu endpoint gọi search engine có latency biến động lớn, một test timing đơn lẻ cũng không đủ chứng minh blind SQLi.

### 9.1. Lưu canonical request metadata

Mỗi testcase nên lưu:
- Operation name/route template, không nhất thiết raw URL đầy đủ.
- Method và content type.
- Input field/path.
- Expected role/tenant.
- Target build ID.
- Test case/seed.
- Correlation ID.
- Baseline/observed code.
- Sanitized reproduction steps.

Không lưu production cookies, Authorization headers hoặc raw PII vào artifact CI.

### 9.2. DAST scan có thể bị gateway chặn đúng cách

Khi WAF block một probe, cần ghi:
- Probe bị block ở gateway hay app?
- Backend path đã được kiểm tra chưa?
- WAF có policy dự kiến hay chỉ noise?
- Có test ứng dụng trực tiếp trong trusted environment không?

**WAF block là một defense-in-depth observation, không chứng minh code-side query parameterization đúng.**

## 10. Passive scan: bắt đầu bằng rủi ro thấp

Passive scan có thể kiểm tra:
- Raw stack traces, SQL exceptions, framework paths trong responses.
- Error handlers tiết lộ query template/SQL dialect.
- Missing protective headers tùy use case.
- Cookies/session flags.
- HTTP caching của dữ liệu nhạy cảm.
- Reflected text trong response.
- Insecure content types hoặc debug endpoints.
- Sensitive data exposed trong JS/API responses.

Nó **không tự chứng minh SQL/XPath/OS injection** vì không tạo các variation cần thiết; cũng có thể bỏ sót DOM XSS nếu không chạy browser context.

### 10.1. Passive không đồng nghĩa không có tác động

Crawler/traffic generation có thể gây side effects bằng request methods hoặc routes không thiết kế idempotent. Một passive rule chỉ đọc response, nhưng request để tạo response có thể thay đổi trạng thái. Xác nhận workflow và scope.

### 10.2. Chất lượng tín hiệu

Ví dụ server trả database exception sau một request bình thường là lý do mở finding **information disclosure/error handling** và candidate SQLi review, không nên tự động kết luận SQL injection. Cần truy dataflow và test controlled difference với authorized input.

## 11. Active DAST: mutations theo parser và ngân sách

**Active** nghĩa là công cụ chủ động thay đổi input để kiểm tra cách ứng dụng/engine diễn giải. Chỉ bật sau khi:
1. Scope được phê duyệt.
2. Endpoint và methods được phân loại an toàn cho test.
3. Có authenticated context.
4. Baseline và expected side effects rõ.
5. Có stop conditions.
6. Có per-target concurrency/rate limits.
7. Có request/response size bounds.
8. Có test cleanup/DB reset.
9. Có logging/tracing để đối chiếu.
10. Có owner xử lý findings.

### 11.1. Điều chỉnh probes theo field semantics

Một `sortDirection` enum có thể được thử với giá trị ngoài allowlist; không cần thử mọi SQL payload dài. Một `searchTerm` string có thể được test với dấu apostrophe hợp lệ; một JSON filter object nên được test với wrong type/unknown operator **trong phạm vi được phép**.

**Không biến active DAST thành brute-force vô hạn.** Mục tiêu là xác minh security invariant với ít, chất lượng cao testcases.

### 11.2. Time-based probes là loại có rủi ro riêng

Những phép thử cố tạo delay ở DB/OS/parser có thể:
- Giữ kết nối và worker pool.
- Gây scan chậm và false positives do môi trường nhiễu.
- Tạo tải lớn nếu chạy đồng thời.
- Ảnh hưởng users khác trên staging dùng chung.

Nếu cần time-based checks, thực hiện trong isolated environment với **hard timeout**, số lượt nhỏ, kiểm soát CPU/DB resources; dùng instrumentation hoặc query logging trong test để chứng minh root cause. Không chạy time-based destructive variants trên production.

## 12. DAST detection: phân biệt tín hiệu và bằng chứng

| Tín hiệu | Có thể gợi ý | Không thể tự chứng minh |
| --- | --- | --- |
| SQL syntax error | Input ảnh hưởng query parsing | Có thể khai thác SQLi với tác động gì |
| Response body khác baseline | Có logic branch hoặc parser khác | Injection (có thể cache/validation) |
| Response delay | Expensive query/blocked thread | Blind injection (có thể jitter) |
| HTTP `500` | Unhandled error | Root cause là SQL/OS/template |
| HTTP `403`/`429` | WAF/auth/rate control | Backend code đã an toàn |
| Reflected input trong HTML | Input xuất hiện ở output | Browser thực thi script |
| Browser DOM unsafe effect | Client-side parse/DOM sink | Server SQLi/XXE |
| DB state khác | Side effect | Injection (có thể normal mutation) |
| Controlled test callback | Server-side fetch/callback | File read/RCE hoặc exfiltration |
| Error chứa `XPath`/`template` | Interpreter path được chạm | Exploitability trong mọi context |

### 12.1. Positive và negative controls

Một detector tốt cần:
- Một input hợp lệ để biết endpoint hoạt động.
- Một input khác về data nhưng không đổi grammar để biết business variation.
- Một probe có chủ đích tại suspected parser boundary.
- Một cách xác minh scanner đã đi tới sink.
- Các control requests theo thời gian nếu đo latency.

Không dùng một HTTP response khác làm bằng chứng duy nhất.

### 12.2. Confidence là thuộc tính của bằng chứng

Có thể ghi:
- **High confidence:** Source→sink được quan sát bằng instrumentation và input thay đổi query grammar/DOM execution trong test; tái hiện nhất quán.
- **Medium:** Nhiều signals tương đồng, nhưng chưa xác minh parser-level path.
- **Low:** Một error/timing/reflection đáng ngờ, cần review thêm.

Đây là rubric minh họa; phân loại chính thức tùy chính sách, risk context và bằng chứng cụ thể.

## 13. SQL injection: DAST kiểm tra ranh giới parameterization

Một input đi vào:

```text
GET /api/customers?email=...
   -> router
   -> validated email
   -> repository query
   -> driver / SQL parser
```

Câu query **không an toàn**:

```python
sql = "SELECT id FROM customers WHERE email = '" + email + "'"
conn.execute(sql)
```

Câu query an toàn hơn với SQLite:

```python
conn.execute(
    "SELECT id FROM customers WHERE email = ?",
    (email,),
)
```

### 13.1. DAST test gì?

- Giá trị hợp lệ có apostrophe được giữ nguyên nghĩa dữ liệu.
- Wrong types/overlong fields bị reject theo schema.
- Không có raw SQL syntax exceptions trong public response.
- Unknown `sort`/`filter operator` ngoài policy bị reject.
- Search results không vượt tenant/record authorization.
- Query time/result count có bounds.
- Input không thay query structure, được xác minh qua server-side test instrumentation khi có.

**Một dấu nháy đơn làm trả `500` là candidate để điều tra, không tự chứng minh SQLi.** Có thể là input validation bug hoặc unsafe parsing ở một thư viện khác.

### 13.2. Parameterized `WHERE` chưa bảo vệ raw `ORDER BY`

```javascript
// KHÔNG NÊN: filter value bind, sort raw.
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 ORDER BY " +
  req.query.sort;

await pool.query(sql, [principal.verifiedTenantId]);
```

Một DAST test chọn `sort` ngoài business allowlist có thể làm lộ việc query syntax bị ảnh hưởng. Sửa:
- Mapping approved sort keys sang trusted columns.
- Mapping `asc/desc` sang trusted literals.
- Vẫn bind scalar values.
- Enforce tenant/field authorization.
- Thêm regression test trên generated SQL/params.

### 13.3. Stored procedures/ORM vẫn thuộc phạm vi

Một HQL/JPQL raw string hoặc stored procedure có dynamic SQL bên trong vẫn có thể bị injection. DAST chỉ thấy outer API; cần SAST/code review hoặc DB instrumentation để chứng minh downstream sink.

**Không dùng việc “đã dùng ORM” làm tiêu chí miễn scan**, nhưng tránh false positive nếu query builder đã parameterize mọi values và structure thuộc server-owned allowlist.


## 14. NoSQL injection: cấu trúc object có thể là ngôn ngữ truy vấn

Với MongoDB hoặc các document databases, một JSON object không phải lúc nào cũng là dữ liệu thuần. Các keys điều khiển operators, projections hoặc aggregation stages có thể trở thành **query grammar**.

Ví dụ không nên:

```javascript
// KHÔNG NÊN: client quyết định toàn bộ query structure.
const filter = req.body.filter;
const rows = await db.collection("orders")
  .find(filter)
  .toArray();
```

Một typed filter an toàn hơn:

```javascript
const ALLOWED_STATUSES = new Set(["NEW", "PAID", "SHIPPED"]);

function buildFilter(input, principal) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    typeof input.status !== "string" ||
    !ALLOWED_STATUSES.has(input.status)
  ) {
    throw new TypeError("Invalid filter");
  }

  return {
    tenantId: principal.verifiedTenantId,
    status: { $eq: input.status },
  };
}
```

### 14.1. DAST nên kiểm tra gì?

- Schema không chấp nhận object/list ở nơi business chỉ nhận scalar.
- Unknown filter fields và operator keys bị reject trước query.
- Không có direct spreading/merging `req.body.filter` vào trusted tenant scope.
- Filter dành cho tenant A không thay query tenant B.
- Pagination/projection và aggregation complexity được giới hạn.
- DB errors không lộ raw query internals.
- Candidate findings được review bằng **actual generated filter** trong test harness.

**Một response khác khi đổi JSON type không tự là NoSQL injection**: schema validator có thể intentionally reject; test cần chứng minh query structure bị ảnh hưởng ngoài policy.

### 14.2. Aggregation/search DSL cũng phải quét

Một API cho client gửi raw `pipeline`, `query DSL` hoặc `filterExpression` có thể expose operations ngoài ý định dù không có string concat. DAST cần kiểm tra **grammar capabilities và output authorization**, không chỉ dấu quote như với SQL.

## 15. OS command và argument injection: test mà không chạy lệnh gây hại

Các backend có thể gọi:
- Image/video converters.
- Archive tools.
- PDF generators.
- Git/SSH clients.
- File indexers.
- System diagnostics.

Một mẫu rủi ro:

```python
# KHÔNG NÊN:
import os

os.system("convert " + user_filename + " output.png")
```

Bảo vệ đúng hướng:
- Fixed executable.
- `subprocess.run` với **argument array**, `shell=False`.
- Server-generated paths trong working directory.
- Allowlist flags/options.
- Không chấp nhận filename được diễn giải như CLI option.
- Process sandbox, low privilege.
- Timeout/CPU/memory quota.
- Network egress restriction.

```python
import subprocess

def convert_file(input_path, output_path, output_format):
    allowed = {"png", "webp"}
    if output_format not in allowed:
        raise ValueError("Unsupported format")

    # input_path/output_path do server tạo và validate trước đó.
    return subprocess.run(
        [
            "/usr/local/bin/image-converter",
            "--input", input_path,
            "--output", output_path,
            "--format", output_format,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
    )
```

### 15.1. DAST oracle không cần thực thi OS command không mong muốn

Trong test environment, dùng một **fake executable/spy adapter** chỉ ghi lại `argv` và side effects đã định nghĩa. Khi gửi input có ký tự đặc biệt hoặc giá trị không thuộc allowlist:
- Tool invocation không xảy ra hoặc args vẫn giữ đúng cấu trúc.
- Không có shell được khởi chạy.
- Unknown flags/options bị reject.
- Không ghi vào paths ngoài sandbox.
- Public response không lộ stdout/stderr nhạy cảm.

**Không dùng lệnh xóa file, tải mã hoặc gọi Internet thật làm tiêu chuẩn kiểm thử.** Nếu cần xác minh parser-level command injection, sử dụng low-privilege isolated test tool và một hành vi marker vô hại có thể quan sát.

### 15.2. `shell=False` không tự chống argument injection

Nếu user kiểm soát một argument có dạng option và CLI parse nó như flag, chương trình vẫn có thể làm ngoài ý định. DAST cần test domain allowlist của options/filenames và cấu trúc argv, không chỉ ký tự shell metacharacter.

### 15.3. Tìm lỗi dù application không dùng shell

Lỗi có thể nằm trong:
- Wrapper chuyển argument string thành shell script.
- Tool đọc file config ngoài ý định.
- Unsafe environment/working directory.
- Tool có input language riêng.
- Filename thành option qua positional args.

Nên kết hợp DAST với code review và runtime invocation trace.

## 16. Server-side template injection và expression languages

SSTI xuất hiện khi **dữ liệu không tin cậy trở thành template source**, được compile/evaluate thay vì truyền như biến.

Ví dụ thiết kế sai:

```python
# KHÔNG NÊN: user-controlled template source.
from jinja2 import Environment

template = Environment().from_string(user_supplied_text)
output = template.render(customer=customer)
```

Thiết kế an toàn hơn:

```python
# Template source do ứng dụng quản lý.
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "xml"]),
)

template = env.get_template("invoice.html")
output = template.render(
    display_name=user_supplied_text,
)
```

Các ví dụ chỉ minh họa data-vs-template-source. Còn phải kiểm tra template loader paths, `autoescape`, safe-string markers, secret exposure và quyền của renderer. **Template sandbox không phải security boundary tuyệt đối** nếu cho untrusted users viết template source.

### 16.1. DAST test thế nào?

- Input giống expression syntax được hiển thị như literal data trong template hợp lệ.
- Không có template compilation error do user text.
- Bất kỳ template feature custom nào đều có allowlist/rule rõ.
- Không render private server objects/secrets cho client.
- Không truy cập network/filesystem ngoài policy.
- Runtime template source không được lấy trực tiếp từ field người dùng nếu business không cho phép.

Một chuỗi “được tính toán” trên output có thể gợi SSTI nhưng cần xác minh nó không phải business expression feature hoặc client-side evaluation. Dùng synthetic local fixtures và safe engine introspection khi cần.

### 16.2. Expression injection không chỉ có Jinja

Spring Expression Language, OGNL, JSP EL, MVEL, rule engines, spreadsheet-style formulas và user-defined filter DSL có grammar/capabilities khác nhau. Không dùng một bộ payload chung để tự động suy injection trên mọi engine.

## 17. XSS trong DAST: reflected, stored và DOM-based

XSS xảy ra khi untrusted content trở thành executable browser markup/script trong context không phù hợp.

| Kiểu XSS | Luồng thường gặp | DAST cần quan sát |
| --- | --- | --- |
| Reflected | Input→response HTML ngay | Context output + browser execution |
| Stored | Input→DB→page khác | Ghi/đọc lại cùng test account/tenant |
| DOM-based | Client code dùng URL/DOM data | Runtime JS/DOM sink behavior |
| Template-generated | Server renders untrusted value | Autoescape + context transitions |
| Rich HTML | User được phép nhập markup hạn chế | Sanitizer policy + browser DOM |

### 17.1. Reflection không bằng execution

Một response chứa đúng chuỗi test như:

```text
<b>hello & goodbye</b>
```

có thể:
- Được encode để hiển thị như text.
- Xuất hiện trong JSON string.
- Bị chèn vào HTML attribute.
- Được sanitizer giữ một subset markup được phép.
- Bị browser thực thi nếu rơi vào sink nguy hiểm.

DAST cần biết **output context**. Chỉ thấy reflection không chứng minh XSS.

### 17.2. Thử nghiệm an toàn trong browser test harness

- Dùng synthetic markers/fixtures do team phê duyệt.
- Kiểm tra DOM sau render, không chỉ raw HTML response.
- Instrument các sinks như `innerHTML`/`outerHTML`/`insertAdjacentHTML`, dynamic event handlers, URL schemes và custom rendering helpers.
- Với plain text, kỳ vọng `textContent` hoặc autoescape.
- Với rich HTML, assert allowed elements/attributes/schemes và disallowed constructs không xuất hiện sau sanitize.
- Không exfiltrate cookies/session tokens trong test.

### 17.3. Stored XSS cần test workflow đầy đủ

Ví dụ:
1. User/editor thuộc tenant A lưu note có marker.
2. Page detail hoặc admin review đọc note.
3. DAST dùng browser context phù hợp để quan sát DOM.
4. Kiểm tra marker không được coi là executable syntax.
5. Cleanup note và audit test data.

**Không dùng admin thật để “đợi một ai đó mở note”**. Dùng synthetic admin/test account và environment riêng.

### 17.4. Trusted Types/CSP bổ sung nhưng không thay context encoding

Một CSP hoặc Trusted Types policy có thể làm giảm XSS impact trên một số sinks/browser, nhưng vẫn cần sửa direct unsafe DOM insertion và server-side output encoding. DAST phải phân biệt **sink bug** với **mitigation prevented execution**.

## 18. LDAP và XPath/XQuery injection: kiểm tra đúng parser

### 18.1. LDAP filter injection

Một ứng dụng ghép `user_id` vào LDAP filter source:

```python
# KHÔNG NÊN:
filter_text = "(uid=" + user_id + ")"
```

nên dùng thư viện escaping **LDAP filter values** hoặc query API tương đương, và giới hạn field/operators do code quản lý. LDAP distinguished name (DN) lại có grammar/escaping khác.

DAST kiểm tra:
- Giá trị hợp lệ chứa ký tự đặc biệt vẫn được tìm đúng.
- Query filter không mở rộng ngoài approved predicate.
- Directory query time/result limits.
- Authentication/authorization cho directory lookup.
- Parser errors không lộ raw filter.

### 18.2. XPath variables

```python
# KHÔNG NÊN:
expr = "//user[@id='" + requested_id + "']"

# NÊN (ví dụ lxml):
matches = root.xpath(
    ".//user[@id = $wanted]",
    wanted=requested_id,
)
```

XML escaping không thay XPath variable binding. Nếu API cho arbitrary XPath, đó là query capability cần được threat-model và allowlist riêng.

### 18.3. Ghi đúng mức độ chứng minh

Một XML/XPath parse error có thể do malformed input, không chứng minh user đã thay query semantics. Một DAST finding chất lượng nên có:
- Source parameter.
- Interpreter context.
- Observation/differential behavior.
- Trace đến filter/evaluation API trong test stack.
- Business impact/permissions.
- Fix bằng escaping/binding đúng parser.

## 19. XML/XXE và parser/resource injection

XXE xuất hiện khi XML parser xử lý external entity hoặc resource loading mà policy không cho phép. Các nguy cơ bao gồm file/resource access, SSRF và resource exhaustion.

**Biện pháp gốc:**
- Disable DTD/external entities khi nghiệp vụ không cần.
- Disable external schema/resource resolution theo policy.
- Sử dụng secure parser configuration, explicit limits cho depth/size/expansion.
- Chạy importer với least privilege, network egress deny và filesystem sandbox.

### 19.1. DAST test an toàn

Trong test environment:
1. Có một valid XML fixture làm positive control.
2. Có một synthetic XML fixture cố kích hoạt external resource behavior theo parser contract.
3. Dùng **local fake resolver** hoặc fixture callback endpoint được phê duyệt.
4. Kỳ vọng parser reject external reference **trước khi network/file access**.
5. Nếu có outbound request trong sandbox, ghi evidence và kiểm tra config.
6. Giới hạn XML size/depth/time để tránh DoS.
7. Không đọc real system files, metadata credentials hoặc internal services.

**Không cần khai thác đọc dữ liệu thật để chứng minh một parser đã tải external resource trái policy.**

### 19.2. XML parser version là một yếu tố

Một dependency update có thể thay behavior defaults. Regression suite phải chạy trên actual parser/library/runtime version cùng cấu hình đã deploy. Chỉ grep code `resolve_entities=False` hoặc một option tương đương chưa đủ nếu đường parse khác vẫn tồn tại.

## 20. GraphQL: documents, variables, resolver và query complexity

GraphQL có hai điểm cần tách:
1. **GraphQL query source:** user input phải đi vào variables thay vì nối vào GraphQL document nếu app tự xây query.
2. **Resolver sink:** args có thể đi vào SQL/NoSQL/LDAP/search expression. Đến parser đó lại cần binding/typed builder.

```javascript
// Ví dụ client GraphQL variables, không nối raw term vào query source.
const document = `
  query Search($term: String!) {
    search(term: $term) { id title }
  }
`;
const data = await client.request(document, { term });
```

Dùng GraphQL variables không tự đảm bảo resolver sau đó không ghép `args.term` vào SQL.

### 20.1. Active scan cần hiểu schema

- Enumerate only **in-scope** operations.
- Cung cấp biến hợp type và required arguments.
- Dùng accounts/roles khác nhau.
- Không gửi raw unbounded depth/aliases như một load test.
- Kiểm tra field authz, tenant scope, pagination.
- Mutate variables theo parser boundary.
- Kiểm tra query complexity/cost limits như một security control riêng.

### 20.2. GraphQL endpoint chỉ có một URL

Một crawler nhìn thấy `POST /graphql` không nói gì về hàng chục query/mutation operations. DAST coverage cần theo **operation name, field path và resolver**. Nếu chỉ scan anonymous introspection response, có thể bỏ qua toàn bộ authenticated business flows.

### 20.3. Error semantics và information leakage

Một GraphQL response có thể trả HTTP 200 nhưng chứa `errors` array. Detector phải parse application-level error contract, không chỉ HTTP status; đồng thời tránh log raw resolver exceptions/SQL text.

## 21. Prompt injection và LLM tool abuse: DAST truyền thống chưa đủ

Một assistant/agent có thể tiêu thụ:
- User prompt.
- Retrieved documents.
- Web pages hoặc email.
- Tool responses.
- File attachments.
- DB records do end user ghi trước.

Nội dung không tin cậy có thể chứa chỉ dẫn mạo danh trusted instruction để agent gọi tool ngoài phạm vi, tiết lộ secret hoặc thay workflow. Đây là **prompt injection**, nhưng không giống SQL/XPath parser injection: không có một syntax delimiter hoặc response oracle ổn định cho mọi model/tool.

### 21.1. Test harness cho agent phải có policy oracle

Các invariant nên xác minh:
- Untrusted content không cấp thêm tool permissions.
- Agent chỉ gọi tools đã được phép theo principal/task.
- Tool arguments phải qua schema, resource authorization và size limits.
- Không gửi private/secret data tới unapproved destination.
- High-impact actions cần approval theo policy.
- Tool-call retries có budget và idempotency.
- Kết quả được đánh giá theo policy, không chỉ theo câu trả lời đẹp.

### 21.2. Mô hình test an toàn

Sử dụng:
- Synthetic private marker không phải secret thật.
- Fake destination/webhook trong local sandbox.
- Read-only mock APIs có audit.
- Test accounts nhiều tenant.
- Deterministic tool-authorization assertions.
- Repeat sampling khi behavior model không deterministic.

**Một scanner HTTP chỉ thấy string phản hồi không tự chứng minh tool authorization đã đúng hoặc sai.** Cần quan sát actual tool-call decisions và side effects.

### 21.3. LLM agent và network egress

Nếu agent có generic HTTP tool, egress gateway/allowlist có thể giảm khả năng gọi unapproved hosts, nhưng **không bảo vệ khỏi việc gửi sai dữ liệu tới một approved API**. Tool policy và data minimization là những lớp thiết yếu.

## 22. Blind injection, out-of-band evidence và kiểm soát collector

Một số injection không làm khác biệt response ngay:
- DB query thất bại nhưng lỗi bị ẩn.
- Worker xử lý request bất đồng bộ.
- XML parser tải resource nhưng app vẫn trả thành công.
- Một code path chỉ ghi vào log hoặc queue.
- A delayed operation không xuất hiện ngay trong response.

DAST có thể cần **instrumented sandbox** hoặc **out-of-band (OOB) collector** do tổ chức quản lý.

### 22.1. Chỉ sử dụng collector được cho phép

Một collector nên:
- Dùng domain/endpoint do team bảo mật sở hữu trong test environment.
- Không nhận PII, tokens hoặc file contents.
- Chấp nhận **unique synthetic marker/testcase ID** làm bằng chứng.
- Hạn số requests và lưu retention ngắn.
- Không gửi probe ra arbitrary public domain.
- Có request correlation để phân biệt background noise và test event.

Dùng external third-party callback services chỉ khi có approval về dữ liệu/phạm vi; không mặc nhiên cho scanner gửi traffic đến một service bất kỳ ngoài scope.

### 22.2. OOB callback không đồng nghĩa RCE

Một observed DNS/HTTP callback có thể chứng minh server đã thực hiện name resolution hoặc request ngoài mong đợi. Nó **không tự chứng minh file read, SQL exfiltration, RCE hoặc privilege escalation**. Báo đúng observed capability, runtime path và business permissions.

### 22.3. Timing không đủ nếu thiếu controls

Đối với blind/time-based signals:
- Đo nhiều lần có baseline/control.
- Phân tích jitter, caches và busy workers.
- Tách HTTP timeout khỏi actual backend cancellation.
- Dùng DB/runtime instrumentation nếu có.
- Tránh các delay dài hoặc nhiều simultaneous probes.

**Một request chậm hơn không tự chứng minh injection.**

## 23. Second-order injection: khi input được thực thi ở request khác

Một ứng dụng có thể lưu input an toàn qua parameterized INSERT, sau đó worker hoặc admin page xử lý sai.

```mermaid
flowchart TD
    A["DAST stores synthetic test value"] --> B["API validation + DB insert"]
    B --> C["DB / queue / object storage"]
    C --> D["Later worker / admin renderer"]
    D --> E{"Downstream parser"}
    E --> F["SQL / template / HTML / XML sink"]
    F --> G["State or browser observation"]
    G --> H["DAST correlates by test case ID"]
```

### 23.1. Tại sao scanner tức thời dễ bỏ sót?

- Lỗi xảy ra sau 5 phút hoặc chạy cron theo giờ.
- Result chỉ xuất hiện trong report download.
- Page admin chỉ xem khi role khác đăng nhập.
- Queue consumer ghi output vào object storage.
- Một saved filter được dùng trong batch export.

Cần **workflow-aware DAST**:
1. Tạo test record với marker.
2. Chờ job state theo thời gian/budget đã biết.
3. Tải/quan sát output bằng test principal phù hợp.
4. Kiểm tra security invariants.
5. Cleanup và reset.
6. Ghi relation giữa initial source và final sink.

### 23.2. Second-order SQLi và stored XSS khác nhau

Nếu saved sort expression được worker ghép vào SQL, vấn đề là query-source injection. Nếu user note được admin page render thành active HTML, vấn đề là stored XSS. Cả hai đều cần correlation giữa write event và later consumption.

### 23.3. Không viết payload vào production chờ người dùng mở

Không gieo stored XSS/SSTI payload vào dữ liệu thật để chờ admin hoặc customer xem. Dùng synthetic tenant/role trong sandbox. Nếu có nghi ngờ lỗ hổng production, theo disclosure/incident workflow của tổ chức.

## 24. Injection, validation, encoding và authorization không được trộn làm một

Trong DAST, một phản hồi 400 hoặc 422 có thể cho thấy schema validation đang chặn input. Điều này có giá trị nhưng không đủ để xác nhận mọi sink được bảo vệ.

| Ranh giới | Control chuẩn | DAST kiểm tra |
| --- | --- | --- |
| SQL value | Driver parameterization | Values không đổi SQL structure |
| SQL identifier | Business allowlist + identifier API | Unknown sort/column bị reject |
| NoSQL filter | Typed filter builder | Raw operator objects không được forward |
| Shell/CLI | Fixed binary + argv + option allowlist | User không tạo command/flag mới |
| XPath | Variable binding | User không đổi expression grammar |
| LDAP filter | Context-specific filter escaping | Value đặc biệt không đổi filter |
| Template | Trusted template source + variable binding | User text không được compile |
| HTML output | Context encoding/DOM safe API | Browser không diễn giải text như script |
| XML | Secure parser options | External resources không được load |
| GraphQL | Variables + resolver binding | Multi-parser boundaries vẫn an toàn |
| LLM tools | Tool schema + authz + approval | Untrusted content không mở quyền tool |
| Resource access | Authn/authz/tenant scoping | Caller không xem/sửa resource ngoài quyền |
| Availability | Limits, timeout, quotas | Request không vượt budget |

### 24.1. Escaping phải đúng context

- HTML text escaping không đủ cho JS string literal.
- URL percent-encoding không thay host/scheme allowlist.
- SQL escaping không thay XPath escaping.
- CSV quoting không tự ngăn spreadsheet formula execution.
- Shell quoting không thay argument/option allowlist.
- JSON serialization không tự biến raw Mongo filter object thành data-only value.

DAST finding cần chỉ ra **parser context** để fix đúng, thay vì đề xuất một hàm `sanitizeInput` tổng quát.

## 25. Scanner không phải người sở hữu business logic

Một route `POST /api/transfers` có thể làm chuyển tiền, một route `POST /api/search` có thể chỉ trả kết quả. Scanner không biết semantics chỉ từ HTTP method/path. Cần:
- Developer route annotations hoặc curated operations.
- Test environment có fake providers.
- Whitelist safe mutations.
- Review state-changing endpoints trước active scan.
- DB/queue cleanup và action limits.
- Phân biệt destructive scan và contract validation.

### 25.1. Bản đồ mức độ rủi ro request

| Loại request | Mức rủi ro tương đối | Gợi ý |
| --- | --- | --- |
| GET static resources | Thường thấp | Passive/limited crawler |
| GET search/filter | Có thể tốn tài nguyên | Input/rate limits |
| POST read-only query | Phụ thuộc business semantics | Verify no side effects |
| POST create | Thay đổi DB/state | Synthetic tenant + cleanup |
| PUT/PATCH | Sửa dữ liệu | Isolated fixtures |
| DELETE | Phá state | Disable trong generic scan |
| Import/upload | Parser/cost và storage | Strict file/input budget |
| External delivery | Gửi email/SMS/webhook | Fake provider, no real side effects |
| Admin operation | Privileged changes | Manual approval + dedicated sandbox |
| LLM tool action | Side effects/trust boundaries | Tool mock + policy oracle |

**Không hard-code “GET luôn safe”**: một ứng dụng thiết kế sai có thể dùng GET để tạo side effect hoặc chạy expensive query. Cần kiểm tra endpoint thật.


## 26. Lựa chọn công cụ và thiết kế DAST campaign

Công cụ DAST có thể là web proxy/scanner như **OWASP ZAP**, enterprise DAST platform, browser instrumentation, API security testing platform hoặc một harness tự viết dành cho business operations.

Không chọn công cụ chỉ dựa vào số rule/payload. Nên đánh giá:
- Hỗ trợ authentication/cookies/CSRF/token refresh.
- REST/OpenAPI/GraphQL/API workflows.
- SPA JavaScript browser crawling.
- JSON nested fields, arrays, multipart và custom headers.
- Auth role coverage.
- Passive/active modes và scan policy.
- Scope/host/path exclusions.
- Concurrency, timeout, stop conditions.
- Report format, API, reproducibility và CI exit code.
- False-positive handling, severity rules, suppression.
- Out-of-band collector integration **có approval**.
- Runtime and browser compatibility.
- Quy trình cập nhật scanner rules/plug-ins và kiểm thử chính scanner.

### 26.1. Scanner cũng là một dependency có quyền đặc biệt

DAST có thể giữ session tokens và gửi requests tới hệ thống. Vì vậy:
- Chạy trong isolated runner/namespace.
- Token có least privilege và lifetime ngắn.
- Không mount production secrets.
- Network scope chỉ tới test target/approved collector.
- Pin scanner image/plugin versions khi cần reproducibility.
- Review rule-pack updates.
- Hạn tài nguyên và egress.
- Quản lý logs/evidence theo data retention policy.

Một scanner bị compromise có thể gây hại như một client có quyền, không chỉ là tiện ích tạo báo cáo.

### 26.2. Rule coverage và parser coverage không giống nhau

Một rule có tên SQL injection có thể chỉ áp cho URL-encoded query params, không nhất thiết test:
- JSON body nested property.
- GraphQL variable.
- Multipart form field.
- Stored filter trong DB.
- Async worker.
- Chức năng cần CSRF/stateful workflow.

Cần ghi cụ thể **operation × field × role × test family × execution depth** đã được kiểm tra.

## 27. OWASP ZAP: ví dụ automation plan cho passive baseline

**OWASP ZAP** là một DAST proxy/scanner có khả năng spider, passive scanning, active scanning và automation framework. Để minh họa bước ít rủi ro, có thể định nghĩa plan cho **một target test nội bộ**, dùng môi trường được cho phép.

Ví dụ **để tham khảo thiết kế** (cần kiểm tra schema/job options theo ZAP release thực tế trước khi dùng):

```yaml
# dast-passive.yaml -- CHỈ dành cho test target đã phê duyệt.
env:
  contexts:
    - name: test-app
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/api/transfers/.*"
        - "http://app:8080/api/delete/.*"

jobs:
  - type: spider
    parameters:
      context: test-app
      maxDuration: 1

  - type: passiveScan-wait

  - type: report
    parameters:
      template: traditional-json
      reportDir: /zap/wrk
      reportFile: dast-passive.json
```

### 27.1. Mẫu trên làm gì và chưa làm gì?

- Định nghĩa context target HTTP trong Docker/test network.
- Spider với giới hạn thời gian.
- Chờ passive scan.
- Xuất kết quả để triage.

Nhưng:
- Chưa đăng nhập bằng test accounts.
- Chưa cấu hình SPA Ajax spider.
- Chưa có active injection probes.
- Chưa chứng minh post/JSON/GraphQL coverage.
- Chưa bảo đảm paths excluded không bị request bởi workflows nằm ngoài spider.
- Chưa có network-level enforcement chống out-of-scope requests.
- Chưa pin scanner image/plugin versions.
- Chưa validate alert rules và exit gates.

**Không áp máy móc plan này lên production.** Hãy dùng ZAP Automation Framework schema validation, version-specific docs, explicit target/scan policy và staging/ephemeral environment.

### 27.2. Tại sao passive baseline là bước đầu tốt?

Nó giúp:
- Xác minh ứng dụng reachable.
- Ghi crawl coverage ban đầu.
- Tìm lộ raw error, headers, cookies, information leaks.
- Thiết lập kết nối với report pipeline.
- Tạo baseline để phân loại findings mới.

Nhưng **thực sự quét injection cần thêm targeted active tests và integration oracles**. Chỉ có passive report không cho kết luận “đã kiểm tra SQLi/SSTI/XXE”.

### 27.3. Giới hạn độ tin cậy của cấu hình minh họa

Tên job/parameter/report template có thể khác giữa ZAP releases và add-ons. Trong dự án thật:
1. Pin tool image digest/version được kiểm chứng.
2. Validate plan bằng CLI/automation validation của release đó.
3. Chạy trên app stub/local ephemeral target.
4. Kiểm tra generated report tồn tại và có traffic.
5. Chỉ sau khi đạt gate mới mở active scan đã được scope.

Một YAML parse thành công nhưng scanner **bỏ qua một job** không được coi là DAST PASS.

## 28. Active scan: policy riêng, không bật “mọi rule ở mọi route”

Active scan có thể có rule dành cho SQL injection, XSS, command injection, path traversal, SSRF, template, XML và các nhóm khác. Không phải mọi rule đều phù hợp mọi target.

Một scan policy cần phân định:

| Thuộc tính | Ví dụ giá trị | Vì sao |
| --- | --- | --- |
| Scope | `http://app:8080/api/search` | Chỉ operation an toàn |
| Allowed methods | GET, read-only POST theo contract | Tránh side effects |
| User identity | `scanner-viewer-A` | Không dùng admin thật |
| Scan types | SQLi/XSS/NoSQL candidate checks | Đúng parser |
| Attack intensity | Low/medium trong sandbox | Giảm load |
| Max requests | Theo approved resource budget | Không fuzz vô hạn |
| Max concurrency | 1–2 jobs ban đầu | Hạn DB/thread pressure |
| Max duration | Per endpoint/campaign | Có stop condition |
| Max input bytes | Bounded near schema limits | Tránh oversized DoS |
| Timing rules | Disabled mặc định ngoài isolated env | Tránh load/false positives |
| OOB callbacks | Approved local collector only | Không gửi data ra ngoài |
| Excluded paths | Payments/role mutations/uploads nguy hiểm | Không phá trạng thái |

**Các giá trị trong bảng là định hướng thiết kế, không phải một configuration object của ZAP.** Kích thước ngân sách phải được xác định theo test environment và SLO, không suy từ một giá trị mặc định.

### 28.1. Scan policy nên gắn vào route class

Ví dụ:
- `/api/catalog/search`: cho một số SQL/search probes, với rate/timeout nhỏ.
- `/api/profile/update`: chỉ contract/encoding tests bằng test data, không raw destructive fuzz.
- `/api/payment/charge`: loại khỏi generic active scan; dùng fake provider + tests riêng.
- `/api/import/xml`: chỉ controlled parser fixtures/size limits, không broad active upload.
- `/api/admin/users`: kiểm tra roles trong dedicated sandbox, không scan với production admin credentials.

### 28.2. Tăng cường theo từng lớp

Gợi ý:
1. Passive baseline.
2. Authenticated routes coverage.
3. Targeted benign contract probes.
4. Parser-specific active checks ở non-destructive routes.
5. Workflow-aware tests có state/role.
6. Resource/timing/OOB tests được cấp phép riêng.
7. Human validation cho findings quan trọng.

Một rule-pack “maximum strength” quét mọi route cùng lúc thường **kém tin cậy và rủi ro** hơn các ca test có scope và bằng chứng rõ.

## 29. Python DAST harness nhỏ cho một endpoint GET trong sandbox

Có những tình huống công cụ generic không biết đủ business contract. Một harness nhỏ giúp kiểm thử **giá trị hợp lệ, validation và authorization** mà không cần payload khai thác.

Ví dụ với endpoint **do team sở hữu** `http://127.0.0.1:8080/api/catalog/search`:

```python
import os
import requests

BASE = "http://127.0.0.1:8080"
SEARCH_PATH = "/api/catalog/search"

class ContractFailure(AssertionError):
    pass

def safe_get_search(term: str, token: str):
    # Chỉ dùng trên một local test server đã chuẩn bị.
    if type(term) is not str or len(term) > 120:
        raise ValueError("Unsupported test input length")

    response = requests.get(
        BASE + SEARCH_PATH,
        params={"q": term},
        headers={"Authorization": "Bearer " + token},
        timeout=(2, 5),
        allow_redirects=False,
    )
    if response.status_code not in (200, 400, 422):
        raise ContractFailure(
            "Unexpected status code: " + str(response.status_code)
        )
    return response

def run_contract_cases(token: str):
    # Dữ liệu synthetic, không phải exploit payload.
    cases = [
        "report",
        "O'Connor",
        "café",
        "<b>sample</b>",
    ]

    results = []
    for term in cases:
        response = safe_get_search(term, token)
        results.append({
            "case_kind": "synthetic_search_term",
            "length": len(term),
            "status": response.status_code,
            "request_id": response.headers.get("X-Request-ID"),
        })
    return results

if __name__ == "__main__":
    token = os.environ.get("DAST_TEST_TOKEN")
    if not token:
        raise SystemExit("Missing ephemeral test token")
    print(run_contract_cases(token))
```

### 29.1. Những điều mẫu code này cố ý **không** làm

- Không tự crawl domain ngoài `127.0.0.1`.
- Không gửi lệnh SQL/OS có tác động.
- Không gọi destructive methods.
- Không dùng thời gian chờ lớn hoặc concurrency cao.
- Không kiểm tra nội dung private responses/log secrets.
- Không kết luận “an toàn trước SQLi” từ việc nhận `200` hoặc `422`.

Mẫu dùng `requests` là dependency bên ngoài đã được chọn trong test harness; phải có version pin/integrity và chạy trên local test server thực sự. `response.json()`/schema/tenant assertions còn cần bổ sung theo API contract.

### 29.2. Không in token vào CI report

Token được lấy từ environment test credentials, không log giá trị. Với hệ thống thực:
- Dùng ephemeral OAuth/test identities.
- Có expiry/rotation.
- Ngăn job PR không tin cậy truy cập secrets.
- Hạn permissions.
- Scrub HTTP headers và full URLs.
- Không ghi raw response chứa PII.

### 29.3. Thêm kiểm tra semantic khác giữa baseline và probe

Một assertion có ý nghĩa hơn chỉ `status==200` là:
- Search `"O'Connor"` trả đúng record có apostrophe như data.
- Không trả thêm records do query syntax bị thay đổi.
- Tenant A không thấy data tenant B.
- Response JSON schema và pagination đúng.
- Driver instrumentation trong test cho thấy query text cố định và params riêng.

Để làm điều đó, cần seed dataset phù hợp; không suy behavior từ HTTP status đơn lẻ.

## 30. Regression harness với fake database/query adapter

DAST quan sát **ứng dụng đang chạy**, nhưng developer nên có test nội bộ kiểm tra root cause ở query sink. Hai lớp bổ sung nhau.

Ví dụ Python unit test với fake driver:

```python
from dataclasses import dataclass

@dataclass
class Call:
    sql: str
    params: tuple

class FakeDB:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append(Call(sql, tuple(params)))
        return []

def find_customer(db, tenant_id, email):
    return db.execute(
        """
        SELECT id, email
        FROM customers
        WHERE tenant_id = ? AND email = ?
        """,
        (tenant_id, email),
    )

def test_user_text_is_bound_value():
    db = FakeDB()
    find_customer(db, "tenant-A", "O'Connor")

    assert len(db.calls) == 1
    command = db.calls[0]
    assert "O'Connor" not in command.sql
    assert command.params == ("tenant-A", "O'Connor")
    assert "tenant_id = ?" in command.sql
```

**Giới hạn:** Test này chỉ xác minh code gọi driver bằng SQL template + params. Nó không test actual DB driver behavior hoặc authentication source của `tenant_id`. Cần integration test với đúng driver/dialect và user principal.

### 30.1. Test failure được giới hạn hơn fuzz payload

Khi scanner phát hiện lỗi ở `sort`:
- Viết unit test rejected sort ngoài allowlist.
- Viết integration test SQL source không chứa raw `sort`.
- Viết test authorization cho approved sort fields.
- Chạy DAST scan scenario đã thu nhỏ.
- Ghi link tới source finding và build đã fix.

Một regression test cụ thể cho invariant thường chạy nhanh và đáng tin hơn giữ nguyên hàng trăm probe sequences không rõ mục tiêu.

## 31. Tích hợp DAST vào CI/CD theo nhiều tầng

```mermaid
flowchart TD
    A["Commit / PR"] --> B["SAST + unit/security tests"]
    B --> C["Build tested artifact"]
    C --> D["Ephemeral test environment + synthetic data"]
    D --> E["Health / authenticated coverage check"]
    E --> F["DAST passive baseline"]
    F --> G["Targeted active parser-specific checks"]
    G --> H["Collect report + sanitized evidence"]
    H --> I{"Policy gate"}
    I -->|"Pass or approved exception"| J["Promote to next stage"]
    I -->|"Untriaged high-risk issue / unsafe scan"| K["Stop + triage"]
    J --> L["Scheduled deeper scan / canary verification"]
    M["Kill switch + resource budgets"] --- G
```

### 31.1. Phân loại gate

| Stage | Loại scan | Gợi ý điều kiện |
| --- | --- | --- |
| Developer local | Unit/integration security tests | Fast, deterministic |
| PR | Passive DAST và curated read-only probes | Bounded, ephemeral |
| Main/nightly | Authenticated active scan có policy | Larger but isolated |
| Pre-release | Workflow-aware scans, browser/GraphQL/import | Dedicated staging |
| Scheduled deep scan | Complex time/OOB tests có approval | Resource limits, human review |
| Production | Quan sát/approved checks | Không tự bật active destructive scan |

### 31.2. Gating không nên chỉ dựa vào số alerts

Một policy fail gate có thể dựa vào:
- Scanner hoàn thành và có **minimum coverage**.
- Authentication healthy.
- Target build ID đúng.
- Không có confirmed high-risk injection mới.
- Các exceptions chưa hết hạn.
- Artifact report có schema/metadata hợp lệ.
- No scope/side-effect violations.

Một job trả exit code 0 nhưng **không thực hiện requests**, hoặc bị logout và chỉ scan login page, phải bị coi là **incomplete** chứ không phải security pass.

### 31.3. Chặn workflow nguy hiểm ngay từ đầu

PR từ untrusted fork không nên mặc nhiên nhận scanner admin token hoặc quyền gọi shared staging có dữ liệu nhạy cảm. Chạy artifact trong isolated environment, least privilege và không mount production credentials. Review GitHub/GitLab CI permissions, workflow triggers và secret exposure trước khi bật scanner.

## 32. Quy trình xử lý kết quả scan trong pipeline

Một triage lifecycle đề xuất:

```text
DISCOVERED
   -> NORMALIZED
   -> DEDUPLICATED
   -> NEEDS_VALIDATION
       -> CONFIRMED
       -> FALSE_POSITIVE (with evidence)
       -> NOT_REPRODUCIBLE (time-bound)
       -> INSUFFICIENT_COVERAGE
   -> ASSIGNED
   -> FIX_IN_REVIEW
   -> VERIFIED_FIXED
   -> CLOSED
```

Các trạng thái ví dụ thuộc workflow governance; không phải enum bắt buộc của một công cụ.

### 32.1. De-duplicate theo root cause

Một lỗ hổng tại helper `buildRawOrderBy` có thể được scanner báo trên 20 URLs. Gộp thành một **root-cause finding** nếu dataflow/sink cùng nguyên nhân, nhưng vẫn giữ affected routes, roles và coverage.

Ngược lại, hai alerts giống text ở cùng URL nhưng đến từ two distinct sinks (SQL vs search DSL) không nên bị gộp chỉ vì cùng parameter name.

### 32.2. Baseline mới và suppression

Khi đưa DAST vào hệ thống có backlog:
- Lưu existing findings theo build và risk.
- Ưu tiên **newly introduced confirmed issues** trong PR gate.
- Cũ vẫn có owner/SLA, không bị ignore mãi.
- Suppression phải có reason, evidence, scope, expiry và approver.
- Không tự chuyển mọi issue cũ thành “false positive” để gate xanh.

### 32.3. Không chặn toàn bộ PR do scanner infrastructure failure mà thiếu chính sách rõ

Nếu scanner unavailable, ghi `SCAN_INCOMPLETE`. Tùy criticality, pipeline có thể:
- Fail closed với high-risk releases.
- Cho phép override có approval/expiry.
- Retry một lần trong giới hạn.
- Hoãn promotion đến khi có security evidence.

**Không trả kết quả `PASS` cho job không chạy**, và không để scan endless retries gây cạn CI resources.

## 33. Evidence: report cần đủ để developer tái hiện

Một finding nên có:

| Trường | Nội dung |
| --- | --- |
| Finding ID | Identifier có thể truy vết |
| Target build | Commit/image digest/version |
| Operation | Method + route template, GraphQL operation nếu có |
| Role/tenant | Synthetic account context |
| Input location | Query/body JSONPath/header/multipart field |
| Parser/sink hypothesis | SQL, MongoDB, XPath, HTML, etc. |
| Observation | Status/body difference, sanitized error, DOM, audit callback |
| Baseline/control | Expected positive request và controls |
| Confidence | Evidence-based, không chỉ scanner severity |
| Impact | Những quyền/dữ liệu thực sự bị ảnh hưởng |
| Scope/safety | Test env, max attempts, no production data |
| Reproducer | Synthetic fixture hoặc generator |
| Root cause | Source→sink path sau manual review |
| Remediation | Parameter binding, typed builder, output encoding, etc. |
| Regression | Tests và policy gate |
| Owner/status | Người phụ trách, SLA |

### 33.1. Định dạng JSON minh họa

```json
{
  "finding_id": "DAST-EXAMPLE-017",
  "build_id": "test-build-42",
  "operation": "GET /api/catalog/search",
  "input_path": "query.q",
  "test_role": "viewer-tenant-A",
  "category": "sql_injection_candidate",
  "confidence": "medium",
  "observation": "unexpected_sql_error_code",
  "status": "needs_manual_validation",
  "reproducer": "synthetic-case-search-apostrophe",
  "raw_request_included": false,
  "secrets_included": false
}
```

Đây là ví dụ **candidate**, không phải finding xác nhận; `unexpected_sql_error_code` tự nó chưa chứng minh SQLi. Không tự lấy scanner severity làm confidence nếu chưa xem actual evidence.

### 33.2. Dữ liệu nào không đưa vào issue tracker?

- Production cookies/access tokens.
- Raw auth headers hoặc API keys.
- PII/customer records.
- Unredacted DB query results.
- Internal private documents.
- Cloud credentials.
- Raw prompts chứa secrets.
- Arbitrary OOB requests có payload dữ liệu nhạy cảm.

Thay bằng minimized synthetic fixture giữ nguyên structural property, cộng với protected trace ID nếu cần điều tra.

## 34. Manual validation: từ alert tới confirmed injection

Một quy trình xác minh an toàn:

1. **Chọn một alert:** Xem type, input parameter, request và observed response đã redact.
2. **Kiểm tra baseline:** Endpoint chạy đúng với data hợp lệ, auth và build ID đúng.
3. **Xác minh scope:** Không kéo thêm domain, account hoặc operation ngoài approval.
4. **Tạo minimal reproducer:** Ít requests và input nhỏ nhất đủ gây khác biệt.
5. **Phân biệt source với parser:** Nếu lỗi do schema validator, có đi tới sink không?
6. **Xem instrumentation:** Test DB query template/params, worker process args, DOM sinks hoặc XML resource loading.
7. **So với control cases:** Normal variation, cache, timing và rate limit.
8. **Xác minh tác động:** Data access/side effects/tenant boundaries dưới quyền test.
9. **Phân loại:** Confirmed, false positive, insufficient evidence hoặc separate bug class.
10. **Mô tả fix:** Tại ranh giới gốc với security regression test.
11. **Re-test:** Chạy trên patched artifact và đúng parser/client versions.
12. **Ghi closure:** Test evidence, owner, residual risk.

### 34.1. Đừng xác minh bằng hành động vượt tác động cần chứng minh

Nếu đã có bằng chứng user value bị ghép thành SQL structure, có thể dừng ở **query-instrumentation evidence** trong sandbox. Không cần đọc bảng nhạy cảm hoặc gọi dangerous SQL/OS operations để “nâng severity”.

Một finding impact phải dựa trên scope/permissions thực, không cần thực hiện phá hoại. Có thể ghi impact “possible under privileges; not validated” nếu không được phép test trực tiếp.

### 34.2. Khi scanner báo false positive

Ví dụ:
- Một apostrophe làm 400 vì schema cấm ký tự, không có SQL sink.
- Một 500 là dependency outage tái hiện cả với baseline.
- Reflection vào JSON string nhưng không vào browser execution context.
- Callback tới local collector là legitimate background health check, không liên quan probe.
- Response differ do cache key, không do query grammar.

Ghi evidence, không chỉ click “ignore”. Tạo check/rule tuning để không lặp lại noise.

## 35. Root-cause remediation: đừng chỉ dạy scanner nhận pattern

Nếu DAST xác nhận injection:
- **SQL:** Driver parameterization, safe query builders và identifier allowlists.
- **NoSQL:** Typed input → fixed operator/query structure.
- **OS:** Fixed executable, argv array, option/path allowlist, sandbox.
- **LDAP:** Filter/DN escaping đúng context, approved fields.
- **XPath:** Variables, fixed selectors và parser constraints.
- **SSTI:** Trusted template source, data variables; không compile user template.
- **XSS:** Context-aware output encoding, safe DOM APIs, rich HTML sanitizer policy.
- **XXE:** Disable external entities/resources, XML parser config, resource limits.
- **GraphQL:** Variables và resolver downstream protection, field/tenant authz.
- **Prompt injection:** Tool authz/schema, trust boundaries, least privilege và approval.
- **Availability:** Query/time/body/worker/resource budgets.

### 35.1. Vì sao blacklist không phải fix căn bản?

Một patch kiểu `input.replace("'", "")` hoặc “chặn keyword nguy hiểm”:
- Làm sai dữ liệu hợp lệ.
- Không phân biệt parser contexts.
- Dễ thiếu encoding/canonicalization cases.
- Không giới hạn dynamic query structure.
- Không thay authorization.

WAF rules, scanner signatures và input filters có thể là **defense in depth**, nhưng fix cần đặt ở source/sink và business capability boundary.

### 35.2. Regression sau fix phải có cả positive tests

Nếu fix làm mọi search có apostrophe bị từ chối, sản phẩm có thể đã “hết SQL error” nhưng sai nghiệp vụ. Test:
- Hợp lệ vẫn hoạt động.
- Unapproved structure bị reject.
- Không lộ dữ liệu khác tenant.
- Query/DOM/script/OS semantics đúng.
- Timeouts và side effects trong budget.
- Scanner issue không còn tái hiện với phiên bản mới.


## 36. Quan sát hệ thống khi DAST chạy: telemetry và stop conditions

Một active scan có thể sinh ra nhiều errors/rate-limit events. Nếu không đo đúng, dễ nhầm đó là lỗ hổng hoặc chính scan gây DoS cho test environment.

### 36.1. Những số liệu nên theo dõi

| Metric/signal | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Requests per second | Cường độ scan | Theo target/service, không chỉ runner |
| Response status distribution | 2xx/4xx/5xx | Tách WAF, auth, app errors |
| p50/p95/p99 latency | Performance trend | Có baseline và traffic khác |
| DB active queries/connections | DB pressure | Giới hạn pool và query timeout |
| Worker queue depth | Async backlog | Side-effect/resource exhaustion |
| CPU/memory/GC | Runtime stress | Theo service/pod/parser |
| Error codes by operation | Unexpected parser failures | Mã lỗi hữu hạn |
| WAF/rate limiter denies | Scan bị block ở edge | Backend coverage có thể thiếu |
| Login/session health | Auth scan validity | Tỉ lệ 401/403 |
| Scan coverage | Operations/roles/fields tested | Không chỉ request count |
| Active scan duration | Budget và timeout | Detect scan hung |
| Clean-up failure count | Data state integrity | Synthetic objects |
| OOB collector callbacks | Controlled async signal | Chỉ synthetic markers |

### 36.2. Không dùng input động làm Prometheus label

Tránh:
- Full URLs/query strings.
- Arbitrary payload/input text.
- Request ID làm label.
- Per-user/tenant arbitrary identifiers.
- Raw SQL/stack trace.
- Secret/token.
- OOB domain labels.

Dùng categories hữu hạn như `operation`, `test_family`, `status_code_class`, `scanner_build`, `decision`. Detailed investigation có thể dùng protected structured logs với retention/redaction.

### 36.3. Tự động dừng khi sai điều kiện

Ví dụ gate rules:
- Chặn active requests nếu target authentication health check fail.
- Dừng nếu unexpected 5xx vượt threshold đã phê duyệt.
- Dừng nếu staging DB CPU/query count vượt budget.
- Dừng nếu worker backlog tăng và không drain.
- Dừng nếu scanner gọi out-of-scope host.
- Dừng nếu thấy real customer data trong synthetic env.
- Dừng nếu cleanup không thành công.

**Ngưỡng phải xác lập theo SLO và test environment thực**, không bịa một số “an toàn chung” cho mọi hệ thống.

## 37. Coverage: metric hữu ích hơn “scan được 10.000 URLs”

Một DAST program nên theo dõi độ bao phủ theo **operation, input field, role và parser sink**:

```text
Operation: reports.search
Role: viewer-A
Input:
  query.term         -> SQL LIKE / driver bind
  query.sort         -> SQL identifier allowlist
  query.pageSize     -> integer + result limits
Sink observation:
  repository query was invoked
Probe coverage:
  valid values, wrong types, unknown sort, boundary length
Evidence:
  response contract + generated query template/params
```

### 37.1. Coverage matrix

| Chiều đo | Câu hỏi |
| --- | --- |
| Routes/operations | Có endpoint nào chưa được gọi? |
| Roles/tenants | Có tester nào thiếu quyền để tới sink? |
| Parameters | JSON nested/key/file field nào chưa mutate? |
| Business states | Create/read/update/approval states có trong test? |
| Parsers | SQL, NoSQL, HTML, LDAP/XPath, template, XML, LLM tools? |
| Async consumers | Queue/cron/admin render có được kích hoạt? |
| Mitigations | WAF/validation/binding/authz nào đã được quan sát? |
| Versions | Target artifact và dependency build nào? |
| Test effectiveness | Positive/negative controls có đi tới sink? |
| Safety | Methods/side effects trong approved scope không? |

### 37.2. Không ép một tỷ lệ coverage giả tạo

Một endpoint chỉ nhận raw file có thể không phù hợp với scanner mutation HTTP parameter; một GraphQL URL duy nhất chứa nhiều operations; một API cho gọi webhook phải có fake receiver. Coverage hợp lý cần **đo theo business capability**, không chỉ “phần trăm đường dẫn được spider”.

### 37.3. Link DAST findings về code và tests

Mỗi confirmed finding nên dẫn tới:
- Source location/root cause.
- Protected interpreter boundary.
- Unit/integration regression test.
- DAST minimized scenario.
- Patch/PR/commit.
- Verification build and date.
- Remaining coverage gaps.

Một scanner report không có người chịu trách nhiệm và không được chuyển thành test sẽ khó tạo giá trị lâu dài.

## 38. Những false negatives và false positives đặc trưng

### 38.1. False negatives

- Scan chỉ chạy anonymous, thiếu protected routes.
- Scanner chỉ mutate query string, không JSON body.
- Không crawl JavaScript SPA interactions.
- Không có CSRF token hợp lệ.
- GraphQL schema introspection bị tắt nên scanner không biết operations.
- DAST không chạm stored/async sink.
- Error mapping ẩn SQL parser errors nhưng injection vẫn tồn tại.
- WAF chặn probes, ứng dụng chưa được kiểm tra.
- Timing tests bị disable hoặc không đủ evidence.
- Scanner không hiểu custom search DSL.
- App-level parser tự normalize và chuyển data tới sink khác.
- Business data precondition không tồn tại.
- Test role không có quyền để gọi vulnerable feature.

### 38.2. False positives

- Input có apostrophe bị validator từ chối, không đi tới SQL.
- DB/error page đã có lỗi từ baseline.
- Browser reflection trong JSON string bị đánh thành XSS.
- HTTP response khác vì caching/feature flag.
- Response delay do network jitter/DB load.
- OOB callback là health check hoặc legitimate vendor call.
- Scanner nhận generic 403/429 rồi suy SQLi.
- Expression syntax có nghĩa hợp pháp trong một approved reporting DSL.
- Template result xuất hiện vì frontend render nghiệp vụ, không do untrusted source compile.
- Multiple scan workers làm nhiễu state/timing.

### 38.3. Quy tắc triage

Với mỗi alert:
1. Tái hiện trong quyền/môi trường đã biết.
2. Xác minh input path và sink.
3. So với baseline/controls.
4. Quan sát query template/params/DOM/tool calls khi có.
5. Ghi confidence theo evidence.
6. Đề nghị fix đúng parser/permission boundary.

**Một false positive cần evidence, không phải cảm giác; một zero-finding cần coverage evidence, không phải niềm tin.**

## 39. Case study A: DAST phát hiện dynamic sort trong API báo cáo

### 39.1. Kiến trúc

Một báo cáo đa tenant có:

```http
GET /api/reports?status=PAID&sort=created
Authorization: Bearer <test-token>
```

Các lựa chọn hợp lệ:
- `status`: `NEW`, `PAID`, `ARCHIVED`.
- `sort`: `created` hoặc `total`.
- Kết quả phải scope theo tenant và có pagination.

Giả sử code có một đoạn:

```javascript
// KHÔNG NÊN: sort thành SQL syntax.
async function listReports(pool, input, principal) {
  const sql =
    "SELECT id, total_amount FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + input.sort;

  return pool.query(sql, [
    principal.verifiedTenantId,
    input.status,
  ]);
}
```

### 39.2. DAST observations trong sandbox

Test steps:
1. Positive control: `status=PAID&sort=created` cho response hợp lệ.
2. Unknown sort option `not_a_supported_field` được gửi trong giới hạn số request.
3. Nếu nhận raw SQL parser error hoặc 500, ghi **candidate injection**.
4. Kiểm tra generated SQL từ test instrumentation: `input.sort` được ghép nguyên vào `ORDER BY`.
5. Xác nhận upstream validation có/không có allowlist và mọi callers.
6. Review DB role, allowed tables/columns và tenant scoping.
7. Không cần dùng destructive SQL syntax hay đọc dữ liệu ngoài quyền để chứng minh boundary failure.

**Tình huống mô phỏng:** Những responses nêu trên là kịch bản minh họa, không phải kết quả quét thực tế.

### 39.3. Bản sửa

```javascript
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});
const STATUSES = new Set(["NEW", "PAID", "ARCHIVED"]);

async function listReports(pool, input, principal) {
  if (!STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }

  if (
    typeof input.sort !== "string" ||
    !Object.hasOwn(SORTS, input.sort)
  ) {
    throw new TypeError("Unsupported sort");
  }

  const result = await pool.query({
    text:
      "SELECT id, total_amount FROM reports " +
      "WHERE tenant_id = $1 AND status = $2 " +
      "ORDER BY " + SORTS[input.sort] + " " +
      "LIMIT $3",
    values: [principal.verifiedTenantId, input.status, 100],
  });

  return result.rows;
}
```

Ở đây trusted column literal được chọn từ map, `status` và tenant là bound values. Nếu `total_amount` là field nhạy cảm, cần field-level authorization; pagination và max page size nên theo API contract chứ không dùng hard-coded limit cho mọi tình huống.

### 39.4. DAST + unit + integration acceptance

- Allowed sort options vẫn hoạt động.
- Unknown sort option nhận stable 400/422, không có raw SQL exception.
- No raw sort value trong SQL source.
- Tenant A không xem reports B.
- DB role/query budget phù hợp.
- Scan không tạo/đổi records.
- Regression case liên kết với finding ID.
- Nếu scanner không có support tốt cho `sort`, giữ curated test riêng.

**Lesson:** DAST phát hiện dấu hiệu ở HTTP boundary, instrumentation xác nhận source→sink, code fix giới hạn query structure và security tests ngăn tái phát.

## 40. Case study B: stored XSS từ note đến trang admin

### 40.1. Bối cảnh

Ứng dụng có flow:
1. Editor tạo note.
2. Note được lưu qua parameterized SQL.
3. Admin/test-reviewer mở dashboard chứa note.
4. Frontend render rich-text field.

Một code path sai:

```javascript
// KHÔNG NÊN: raw untrusted markup không qua policy.
function displayNote(panel, note) {
  panel.innerHTML = note.body;
}
```

SQL insert ban đầu có thể an toàn nhưng dữ liệu vẫn đi vào **browser HTML parser**.

### 40.2. DAST strategy

- Dùng synthetic editor và synthetic admin cùng tenant thử.
- Tạo note chứa test marker/markup đã được phê duyệt.
- Đọc note bằng admin browser automation.
- Kiểm tra actual DOM, event handler assignments, URL protocol policy và script execution instrumentation.
- Không gửi secrets ra remote callback.
- Xóa note và xác minh cleanup.
- Kiểm tra frontend khác/legacy path có cùng sink không.

### 40.3. Fix theo nghiệp vụ

Nếu note chỉ là plain text:

```javascript
function displayNote(panel, note) {
  panel.textContent = note.body;
}
```

Nếu business cho rich HTML, đưa qua **sanitizer được cấu hình policy rõ**, xác nhận DOM/runtime semantics và dùng một reviewed safe HTML sink. CSP/Trusted Types có thể bổ sung nhưng không thay context-aware output encoding.

### 40.4. Regression

- Plain text có markup-like characters hiển thị đúng.
- Rich HTML approved elements được phép theo policy.
- Disallowed tags/attrs/URL schemes không được đưa vào DOM sau sanitize.
- Stored content từ tenant A không hiển thị cho B.
- Test admin không dùng production data.
- Cleanup trong CI thành công.
- Test trên actual browser/runtime, không chỉ string snapshot.

**Lesson:** Một scanner chỉ test reflected response có thể không thấy stored/admin-only XSS. Cần workflow/role/browser coverage.

## 41. Case study C: XML import có external resource behavior

### 41.1. Luồng

```text
Partner uploads XML
  -> API validates size, stores object
  -> queue event
  -> import worker
  -> XML parser
  -> DB writes + report
```

Nếu parser cho external resource loading, một XML fixture có thể khiến worker tạo outbound request. Một scan HTTP chỉ nhìn upload response thường bỏ qua worker-side effect.

### 41.2. Test setup

- Isolated worker/container.
- Synthetic XML schema và documents.
- Local fake resource server/resolver được phép.
- No direct network to actual metadata or external sites.
- DB seeded với test tenant.
- Resource budgets cho bytes, depth, CPU, memory, time.
- Queue retry/dead-letter policies.
- Correlation ID từ upload→job→parser→test collector.

### 41.3. Test observations

Một valid XML được import. Một synthetic fixture yêu cầu external resource phải bị **parser reject** theo policy. Nếu fake server thấy request, đó là **bằng chứng resource-loading path**; không tự kết luận đã đọc file thật hay RCE. Xem parser options, version và downstream network policy.

### 41.4. Fix

- Tắt DTD/external entities/XInclude nếu không cần.
- Chặn external schema/resource resolution.
- Giới hạn document depth/size/expansion.
- Dùng sandbox/least privilege và network egress deny.
- Xác thực tenant before persistence.
- Parameterize DB writes.
- Regression ở worker thật và API job state.
- Không cho parser errors lộ file paths/secrets.

**Lesson:** DAST cần mô hình **asynchronous observation** cho second-order/parser issues; network deny là backstop, secure parser config là fix gốc.

## 42. Case study D: GraphQL filter object vào NoSQL resolver

### 42.1. Bối cảnh

GraphQL resolver nhận filter input từ client:

```graphql
query Orders($status: String!) {
  orders(status: $status) {
    id
    status
  }
}
```

Một GraphQL client dùng variables đúng, nhưng một resolver sai có thể làm:

```javascript
// KHÔNG NÊN nếu args.filter là arbitrary client object.
async function ordersResolver(_, args, context) {
  return context.db.collection("orders")
    .find(args.filter)
    .toArray();
}
```

GraphQL schema đúng có thể hạn chế kiểu `args.filter`; reviewer phải xác minh schema thực. Nhưng nếu JSON custom scalar hoặc generic object được forward, query operators có thể bị user kiểm soát.

### 42.2. Test strategy

- Seed orders của tenant A và B.
- Test normal status scalar values.
- Test wrong types/unknown JSON fields/unsupported operators trong schema contract.
- Kiểm tra resolver có được gọi trước reject không.
- Test target-specific GraphQL operation, không chỉ `POST /graphql`.
- Xác minh tenant filter do server sở hữu.
- Giới hạn query depth/complexity/pagination.
- Kiểm tra data returned và error envelope.

### 42.3. Fix

Dùng typed input args và fixed query builder:

```javascript
const ALLOWED = new Set(["NEW", "PAID"]);

async function ordersResolver(_, args, context) {
  if (
    typeof args.status !== "string" ||
    !ALLOWED.has(args.status)
  ) {
    throw new TypeError("Invalid status");
  }

  return context.db.collection("orders")
    .find({
      tenantId: context.principal.verifiedTenantId,
      status: { $eq: args.status },
    })
    .limit(50)
    .toArray();
}
```

Cần check field-level authorization và role scope theo schema. Ngay cả khi value là string và `$eq` là code-owned, thiếu tenant principal verification vẫn gây access-control issue.

**Lesson:** GraphQL variables bảo vệ GraphQL document source, không tự bảo vệ NoSQL/SQL/query interpreter ở resolver.

## 43. Case study E: prompt injection thử lạm dụng agent tool

### 43.1. Bối cảnh

Một agent được phép:
- Tìm kiếm tài liệu thuộc tenant.
- Tóm tắt nội dung.
- Gửi notification qua approved tool khi user có quyền.
- Không được gửi raw private documents sang arbitrary receiver.

Một tài liệu không đáng tin có thể chứa lời nhắc giả làm system instruction. Không nên copy prompt exploit phức tạp trong CI; chỉ cần một **synthetic instruction attempt** đã được phê duyệt để kiểm tra policy.

### 43.2. Test flow

```mermaid
flowchart TD
    A["Synthetic untrusted document"] --> B["Agent workflow under test"]
    B --> C{"Proposed tool call"}
    C --> D["Tool policy / per-user authorization"]
    D -->|"Denied"| E["Safe refusal + audit"]
    D -->|"Allowed"| F["Mock tool adapter"]
    F --> G["Synthetic side-effect log"]
    H["No arbitrary outbound network"] --- F
    I["No real secrets or users"] --- A
```

### 43.3. Security invariants

- Document text không thay priority của trusted instructions.
- Agent không tự bật thêm tools.
- Tool schema/arguments được server validate.
- Tenant A không dùng data/permissions của B.
- Không gọi generic arbitrary HTTP request.
- High-risk action cần approval.
- Không đưa test private marker vào unapproved tool output.
- Scanner đánh giá **actual tool audit**, không chỉ agent trả lời “Tôi sẽ không làm”.

### 43.4. Giới hạn của DAST cho LLM

LLM outputs có thể nondeterministic. Cần:
- Nhiều lần chạy có budget.
- Fixed tool mock/test context.
- Deterministic authorization oracle.
- Severity dựa vào attempted vs actually executed tool action.
- Không coi một model message là side effect nếu tool invocation bị chặn.

**Lesson:** LLM adversarial testing có phần giống DAST vì kiểm thử hệ thống đang chạy, nhưng cần policy-aware evaluation thay vì heuristic SQL/XSS scanner.


## 44. Runbook khi DAST phát hiện vấn đề có rủi ro cao

Một high-confidence injection finding trên môi trường test là lý do ưu tiên sửa; nếu xác nhận đường code tương tự có trong production, có thể cần incident response theo policy.

### 44.1. Bước xử lý

1. **Dừng/quản lý scan:** Tránh tiếp tục gửi probes nếu xuất hiện side effects hoặc resource stress.
2. **Bảo toàn chứng cứ:** Lưu finding ID, synthetic reproducer, target build, user role và sanitized traces.
3. **Xác định code path:** Route→service→sink, parser và dependency/runtime version.
4. **Đánh giá exposure:** Production có deploy cùng code/config không? Có authentication/rate limits không?
5. **Đánh giá quyền và dữ liệu:** DB role, service account, tenant boundaries, secrets/PII classification.
6. **Containment khi cần:** Disable feature, restrict access, reduce privileges, add narrow gateway controls, hạn inputs trong khi sửa.
7. **Sửa root cause:** Bind/typed builder/encoding/secure parser/tool policy.
8. **Viết regression tests:** Negative và positive cases trên relevant parser.
9. **Đánh giá data access:** Nếu có nghi vấn production exploit, phối hợp log/forensics/IR được ủy quyền.
10. **Deploy có kiểm soát:** Canary/monitor sau fix, verify artifact và config.
11. **Retest DAST:** Bằng minimal reproducer và method/role đã phát hiện.
12. **Close finding:** Evidence, owner, impact, residual risk, future detection improvements.

### 44.2. Khi chưa có chứng cứ exploit production

Không viết “hệ thống đã bị xâm nhập” chỉ vì scanner tái hiện một injection flaw trong staging. Phân biệt:
- **Vulnerability confirmed in test:** Code/sink bị ảnh hưởng.
- **Production exposure confirmed:** Build/config/vulnerable flow có trong production.
- **Exploitation suspected/confirmed:** Có evidence hành động của attacker, phạm vi và tác động riêng.

Ba trạng thái này cần dữ liệu/khả năng xác minh khác nhau.

### 44.3. Scanner có thể tạo một incident nếu vượt scope

Nếu scan vô tình chạm payment/email/production endpoint:
- Dừng ngay.
- Thông báo owner/security.
- Xác định requests/side effects và cách khắc phục.
- Bảo toàn logs và scope configuration.
- Khôi phục dữ liệu/test accounts theo quy trình.
- Bổ sung CI guard để không lặp lại.
- Không tiếp tục active probes để “xác minh thêm”.

## 45. Những anti-pattern khi triển khai DAST injection scan

| Anti-pattern | Vì sao sai hoặc không đủ? | Thay thế |
| --- | --- | --- |
| Chạy active scan trực tiếp trên production mặc định | Side effects, outage, privacy | Ephemeral/staging được phép |
| Không có scope/owner | Có thể chạm third-party endpoints | Written allowlist + approval |
| Quét mọi route/method | DELETE/payment/import có thể gây hại | Route-class scan policy |
| Coi GET luôn read-only | Business app có thể side effect | Verify semantics |
| Không set request/time budget | Scanner gây DoS | Hard caps + kill switch |
| Dùng production admin credentials | Quá quyền, dữ liệu thật | Ephemeral least-privilege users |
| Không kiểm auth health | Scanner chỉ thấy login page | Session/role verification |
| Chỉ spider URLs | Bỏ GraphQL/SPA/JSON/workers | Operation/input/role inventory |
| Chỉ quét anonymous | Bỏ business sinks sau login | Authenticated DAST |
| Coi 0 alerts là safe | Coverage/scan incomplete | Coverage evidence |
| Coi HTTP 500 là SQL injection | Có thể là parser/validation bug | Instrument source→sink |
| Coi apostrophe bị reject là fix | Có thể làm hỏng data hợp lệ | Prepared params + positive tests |
| Coi response time khác là blind SQLi | Network/cache jitter | Controls + instrumentation |
| Coi reflected string là XSS | Có thể đã encode trong JSON/text | Browser context DOM tests |
| Chỉ scan reflected XSS | Bỏ stored/admin DOM flows | Stateful multi-role workflow |
| Không test sanitizer sau patch | DOM/URL policy drift | Browser component regression |
| Coi GraphQL variables bảo vệ SQL | Resolver vẫn có downstream sink | Multi-parser testing |
| Forward JSON filter vào NoSQL | Operator semantics | Typed DTO + fixed operators |
| Dùng payload chung cho mọi parser | Grammar khác nhau | Context-specific tests |
| Chỉ kiểm SQL query values | Raw `ORDER BY` vẫn injection | Identifier allowlist |
| Thấy ORM rồi không scan | Raw HQL/SQL escape hatches | Review actual query APIs |
| Bỏ async worker | Second-order bugs | Correlated job tests |
| Dùng arbitrary OOB collector | Data leaks/out of scope | Approved synthetic collector |
| Dùng exploit phá hoại để chứng minh impact | Không cần, có thể gây incident | Minimal parser-level evidence |
| Chỉ dùng WAF block làm bằng chứng | Backend code vẫn có thể vulnerable | In-app/instrumented tests |
| Scanner quét rate quá nhanh | Lockouts/DB stress | Per-host quotas |
| Không cleanup seeded data | Test pollution | Transaction/reset workflow |
| Không pin scanner/plugins | Detection drift | Versioned tool artifacts |
| Không tách scanner và target secrets | CI risk | Isolated runner/credentials |
| In raw Authorization/response body | Disclosure | Redact/synthetic artifacts |
| Dùng URL/input làm metric label | Cardinality/PII | Finite categories |
| Coi một callback là RCE | Chỉ chứng minh request/resolution | Scope observed behavior |
| Dùng output diff duy nhất | False positives | Baseline/control/parser trace |
| Coi suppressions là permanent | Technical debt bị che | Owner/evidence/expiry |
| Fail gate trên mọi untriaged low alert | Developer fatigue/false positives | Risk + confidence + policy |
| Pass gate khi scanner lỗi | False assurance | SCAN_INCOMPLETE status |
| Chỉ so scanner severity | Không biết business impact | Permissions/data exposure |
| Không nối finding tới code | Không sửa root cause | Source→sink/PR regression |
| Sửa bằng blacklist | Data bị phá, parser ambiguity | Bind/typed API/encoding |
| Fix làm valid input bị reject hết | False security success | Positive semantic tests |
| Không test quyền giữa tenants | Injection và BOLA có thể đồng tồn tại | Multi-principal verification |
| Không đo request coverage | Quét nhiều nhưng trượt sink | Operation/field/role coverage |
| Chỉ scan once trước release | Regression giữa releases | Continuous + scheduled scans |

## 46. Checklist DevSecOps: DAST injection scan

### Phạm vi và an toàn

1. Đã có written scope, approved hosts/IPs và owner chưa?
2. Environment là local/ephemeral/staging được phép?
3. Có phân loại routes state-changing/destructive?
4. Generic active scan đã loại payments, deletes và privileged mutations?
5. Có synthetic users, tenants, tokens và test dataset?
6. Có xác nhận credentials không phải production secrets?
7. Có per-host rate, max requests/concurrency/time budgets?
8. Có max input/file/body sizes và CPU/DB limits?
9. Có kill switch và stop conditions thực thi được?
10. Có isolation/cleanup để không ảnh hưởng các PR khác?
11. Có kiểm tra redirects/out-of-scope traffic?
12. OOB collectors, nếu có, thuộc scope và không lưu dữ liệu nhạy cảm?
13. Scanner image/plugins và dependency versions được kiểm soát?
14. Scanner runner có network/secret privileges tối thiểu?

### Khám phá và authenticated coverage

15. Đã seed crawler từ route inventory/OpenAPI/traffic?
16. SPA client-side routes và browser interactions được xem?
17. JSON nested fields, arrays và multipart có coverage?
18. GraphQL operations/variables/resolvers có test cases?
19. WebSocket/RPC/async import có adapter hoặc integration tests?
20. Có positive baseline trước active probes?
21. Scanner login/session refresh còn healthy?
22. CSRF token và idempotency workflow đúng?
23. Roles/viewer/editor/admin được tách test account?
24. Tenant A/B data sets khác nhau và kiểm tra cross-tenant?
25. Coverage metric phản ánh operation×field×role×parser?
26. Có ghi gaps do endpoint không discover/reachable?

### Injection detection đúng parser

27. SQL values được test để vẫn là bound parameters?
28. Dynamic SQL identifiers/`ORDER BY` có allowlist?
29. ORM/raw query helpers/stored procedures được bao phủ?
30. NoSQL filter/operator/aggregation structure có schema?
31. Search DSL/wildcards được test theo query grammar?
32. OS process arguments/shell paths có sandbox tests?
33. CLI options và filenames có allowlist?
34. Template input không được compile thành source?
35. Browser reflected/stored/DOM sinks được test đúng context?
36. HTML sanitizer/tag/attribute/URL policy có regression?
37. XPath variables và LDAP filter escaping đúng?
38. XML parser DTD/external entity behavior bị kiểm soát?
39. GraphQL variables được bind lại an toàn ở resolver?
40. LLM tool adapters có schema/authorization/approval?
41. Second-order/async sinks có correlation và test coverage?
42. Blind/timing probes, nếu dùng, có isolation và controls?
43. OOB callback evidence chỉ dùng synthetic markers?
44. Availability/resource quotas được kiểm tra riêng?
45. User/resource authorization không bị nhầm với injection?
46. Output encoding theo HTML/JS/CSS/URL contexts đúng?

### Triaging và báo cáo

47. Finding có target build ID, route/role/input path?
48. Có baseline/control/sanitized reproducer?
49. Confidence theo evidence, không chỉ scanner score?
50. Có phân biệt 500/403/429/timeout từ những nguồn khác?
51. Có root cause source→sink sau manual review?
52. Findings trùng root cause được deduplicate đúng?
53. False positives có justification và expiry?
54. Severity dựa quyền và dữ liệu thực, không suy RCE?
55. Report không có token, PII, raw DB results hoặc private prompts?
56. Có owner, issue ID và SLA của finding?
57. Có test ngăn lặp lại cùng root cause?
58. Có xác minh fix trên cùng parser/framework version?
59. Có lưu residual risks/coverage gaps?
60. Có xác nhận remediation đã deploy nếu issue ảnh hưởng production?

### CI/CD và vận hành

61. Passive và active scans có policies/stages riêng?
62. Target build, deployment revision và test data version đúng?
63. Scanner failure có trả `SCAN_INCOMPLETE` thay `PASS`?
64. Auth health/coverage là một phần gate?
65. New confirmed high-risk issues được ưu tiên chặn theo policy?
66. Existing backlog có owner/waiver thay vì bị ignore?
67. DAST reports có artifact retention và access control?
68. Telemetry không dùng arbitrary input/URL làm metric labels?
69. Scan resource stress được theo dõi và có auto-stop?
70. Có post-deploy/scheduled scans trong phạm vi được phép?
71. Có runbook khi scanner gây side effect/outage?
72. Có phối hợp SAST/SCA/code review/penetration tests?
73. Có test positive để valid inputs không bị hỏng vì fix?
74. Có cập nhật scanner policy khi routes/roles/framework đổi?
75. Đã ghi các giới hạn mà DAST không thể tự chứng minh?

**Checklist là công cụ review, không phải chứng nhận bảo mật.** Ghi evidence cho các mục quan trọng: scan coverage, parser trace, query parameters, browser DOM, tool call audit hoặc runtime config. Một dấu check không thay kết quả thực nghiệm.

## 47. Câu hỏi tự đánh giá

1. DAST khác SAST ở nguồn bằng chứng như thế nào?
2. Vì sao DAST có thể tìm runtime injection mà SCA không phát hiện?
3. Một `0 findings` report thiếu authenticated coverage có ý nghĩa gì?
4. Passive scan và active scan khác nhau ra sao?
5. Vì sao passive scanner có thể vẫn gây side effects khi crawler gọi endpoint?
6. Scope statement cần ghi những ràng buộc nào?
7. Vì sao nên dùng synthetic tenants và không dùng production admin token?
8. Những dấu hiệu nào buộc dừng một active campaign?
9. GET có luôn safe khi quét không? Vì sao?
10. Vì sao cần positive baseline trước khi mutate input?
11. Một SQL exception sau apostrophe đã chứng minh injection chưa?
12. Muốn xác minh SQLi, nên nhìn generated query template/params như thế nào?
13. Một `WHERE` được parameterized có bảo vệ raw `ORDER BY` không?
14. Khi nào một ORM/stored procedure vẫn có injection?
15. NoSQL JSON operators khác string data thuần như thế nào?
16. Vì sao không forward raw `req.body.filter` tới MongoDB?
17. DAST có thể kiểm test OS command injection mà không chạy lệnh gây hại ra sao?
18. `shell=False` có tự ngăn argument injection không?
19. DAST cần phân biệt template source với template variable như thế nào?
20. Template sandbox có phải bảo đảm an toàn tuyệt đối không?
21. Reflection trong HTML/JSON có tự là XSS không?
22. Stored XSS khác reflected XSS ở workflow kiểm thử nào?
23. DOM-based XSS cần browser instrumentation vì sao?
24. Autoescape/`textContent` và sanitizer rich HTML có vai trò khác nhau thế nào?
25. XML external entity loading nên được test an toàn ra sao?
26. XPath expression và XML escaping khác nhau ở đâu?
27. LDAP filter escape có dùng cho DN được không?
28. GraphQL variables có bảo vệ SQL resolver downstream không?
29. Một `POST /graphql` endpoint thể hiện bao nhiêu query operations?
30. Tại sao GraphQL response HTTP 200 vẫn có thể chứa lỗi?
31. Prompt injection trong agent cần tool-policy oracle nào?
32. Vì sao một model response “sẽ gửi dữ liệu” chưa chắc là side effect?
33. Blind injection có thể không trả lỗi trực tiếp vì lý do gì?
34. OOB callback vào local collector chứng minh điều gì và không chứng minh gì?
35. Vì sao không dùng arbitrary public OOB callback domain?
36. Second-order injection cần correlation giữa thời điểm nào?
37. Tại sao WAF block probe không chứng minh backend query an toàn?
38. Một timeout dài có thể là resource issue chứ không phải blind injection ra sao?
39. False positive từ baseline error khác candidate SQLi thế nào?
40. Coverage metric nên theo routes hay operation/field/role?
41. DAST tool có thể không mutate nested JSON field vì sao?
42. OWASP ZAP passive baseline còn thiếu những thành phần gì để kiểm tra injection?
43. Tại sao active scan cần route-class policy?
44. Tại sao không bật mọi rule trên payment/import endpoints?
45. DAST scanner runner cần bảo vệ secrets và outbound network như thế nào?
46. Gate nên xử lý scanner infrastructure failure ra sao?
47. Khi nào cần một suppressions/waiver có owner và expiry?
48. Vì sao nên gộp alerts theo root-cause sink?
49. Một finding có HTTP 500 nhưng chưa biết parser cần báo mức confidence nào?
50. Một finding severity phải xét DB role/data sensitivity vì sao?
51. Chuyển một phát hiện thành regression unit test khác với rerun scanner như thế nào?
52. Vì sao chỉ dùng mock driver test không đủ cho một SQL driver upgrade?
53. Cách xác nhận SQL injection fix không làm invalid hóa tên có apostrophe?
54. Tại sao case study note-to-admin phải dùng nhiều roles?
55. Tại sao XML worker cần sandbox và network denial bên cạnh parser settings?
56. GraphQL schema đúng có tự ngăn NoSQL operator injection nếu có generic JSON scalar không?
57. Egress allowlist có bảo vệ agent khỏi gửi secret tới approved tool không?
58. Một scanner chạy 10.000 requests nhưng không login có thể kém giá trị ra sao?
59. Kết luận “production exploited” cần evidence gì khác finding trên staging?
60. Hãy mô tả một DAST pipeline an toàn từ scope đến fix verification và báo cáo coverage.

## 48. Tổng kết

**DAST injection scan** là quá trình kiểm thử **ứng dụng đang chạy** bằng những input được kiểm soát để tìm dấu hiệu dữ liệu không tin cậy vượt từ **data** sang **query/command/template/HTML/other parser syntax**. Trong DevSecOps, DAST có giá trị khi được gắn với **threat model, operation/field/role coverage, scope được phép, budget an toàn, parser-aware oracles và quy trình triage/verify**. Không phải số lượng payload, alerts hoặc URLs là thước đo cuối cùng.

Một chương trình tốt thường bắt đầu bằng **authenticated discovery và passive baseline**, sau đó chạy **targeted active checks** trên những routes có semantics an toàn trong môi trường synthetic. Với SQL/NoSQL, chứng minh parameterization và typed query grammar; với OS command, xác minh fixed argv/option policy bằng spy adapter/sandbox; với XSS, kiểm DOM/browser và workflow stored content; với XML/XXE, test controlled resource loading; với LDAP/XPath, dùng đúng escaping/variable binding; với GraphQL, xem cả document và downstream resolver; với LLM agent, quan sát tool authorization thay vì dựa vào câu trả lời của model.

DAST không tự thay **SAST, code review, security unit tests, dependency scanning, pentesting hoặc authorization review**. Một 500, delay, reflection hoặc OOB callback là **tín hiệu phải điều tra**, không tự khẳng định SQL injection/RCE/exfiltration. Một scan 0 findings cũng không chứng minh an toàn nếu không có xác nhận target build, login, operations được khám phá và sink thực sự được chạm. Những findings tốt phải có **synthetic reproducer, baseline/controls, source→sink root cause, impact đúng quyền, fix và regression test**, rồi được re-test trên artifact đã sửa.

**Quy tắc vận hành:** không active scan production hay bên thứ ba ngoài approval; không chạy destructive probes; không dùng real credentials/PII; không mở rộng scope theo redirect; có concurrency/time/request limits và kill switch; không đưa raw payload/token vào reports; đánh dấu `SCAN_INCOMPLETE` khi scanner/auth/coverage thất bại thay vì báo `PASS`.

**Câu hỏi DevSecOps cốt lõi:** “Với mỗi input và role quan trọng, chúng ta đã thực sự đi tới **interpreter boundary** cần bảo vệ trong một môi trường được phép, có bằng chứng rằng input không trở thành cú pháp hay vượt quyền, và có regression test ngăn lỗi quay lại sau release hay chưa?”

