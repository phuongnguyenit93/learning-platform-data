# Đã có alert: checklist xác minh cảnh báo injection hoạt động trên production

> **Chương:** Checklist production  
> **Bài học:** Đã có alert  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng ngừa việc dữ liệu không đáng tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Bài học liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và các biện pháp tham số hóa, output encoding, kiểm thử, phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Giải thích tiêu chí **“Đã có alert”** ở cổng kiểm tra trước/sau triển khai production, phân biệt cấu hình tồn tại với alert thật sự có thể được người trực nhận và xử lý.
2. Thiết kế coverage theo **đường dữ liệu không tin cậy → parser/validator → sink → tác động** thay vì chỉ đếm số luật WAF.
3. Chọn tín hiệu có ý nghĩa cho SQL/NoSQL, OS command, LDAP, XPath, SSTI, XSS và prompt injection, đồng thời tránh đồng nhất mọi payload đáng ngờ với exploit thành công.
4. Xác định điều kiện phát hiện, ngưỡng, cửa sổ thời gian, tối thiểu mẫu và mức độ ưu tiên phù hợp lưu lượng.
5. Phân biệt severity, confidence, trạng thái **blocked/attempted/confirmed** và tác động tới dữ liệu hoặc hành động có quyền.
6. Kiểm alert routing, ownership, delivery, acknowledgment, backup escalation và runbook bằng thử nghiệm an toàn có biên bản.
7. Đảm bảo **no-data, exporter failure, scan incomplete, policy timeout** không tự biến thành trạng thái PASS.
8. Thiết kế log, metrics, trace và sự kiện từ database/tool với tính riêng tư, giới hạn cardinality và correlation IDs đáng tin.
9. Thiết lập checklist nghiệm thu, kịch bản diễn tập, quy trình triage và các tài liệu chứng minh gate production.
10. Cải tiến cảnh báo sau mỗi lần phát hiện nhiễu, false negative, triển khai phiên bản mới hoặc sự cố thực.

## 1. “Đã có alert” nghĩa là gì?

Trong checklist production, **“Đã có alert”** không có nghĩa hệ thống từng gửi một email bất kỳ hay dashboard có biểu đồ màu đỏ. Đây là xác nhận một bộ cảnh báo bảo mật **đã được triển khai, có phạm vi bao phủ được mô tả, phát hiện được các tình huống có ý nghĩa và được con người hoặc hệ thống trực xử lý**.

Một tiêu chí nghiệm thu tốt trả lời:

- Alert phát hiện **cái gì** và từ tín hiệu nguồn nào?
- Phát hiện ở service, route, sink, môi trường và tenant scope nào?
- Điều kiện/ngưỡng/cửa sổ có hợp lý không?
- Alert có đi qua toàn pipeline đến notification channel không?
- Ai trực tiếp nhận và ai thay thế khi người chính không phản hồi?
- Người nhận có runbook, dashboard, evidence pointer và quyền xử lý không?
- Đã chạy synthetic test an toàn và lưu bằng chứng gần đây chưa?
- Nếu nguồn tín hiệu biến mất, có phát hiện **mất quan sát** không?
- Có cách phân loại false positive/false negative và cải thiện rule không?
- Kết quả “PASS” đúng với release và cấu hình production hiện hành chứ?

**Alert khả dụng** phải tạo được quyết định hoặc hành động đúng, không chỉ tạo notification.

## 2. Checklist là cổng chất lượng, không phải tuyên bố tuyệt đối

Nội dung `Đã có alert` có thể đạt khi team chứng minh được:

1. Đã inventory các hành động/sinks quan trọng.
2. Có rule hoặc tín hiệu phù hợp cho rủi ro ưu tiên.
3. Alerts chạy ở môi trường production hoặc nơi vận hành được định nghĩa.
4. Tín hiệu và kết quả được gắn đúng service/release.
5. Pipeline ingest và routing khỏe.
6. Có on-call owner và fallback owner.
7. Có runbook và đường escalation.
8. Đã test notification bằng event synthetic có phân biệt thật/giả.
9. Có chính sách no-data và xử lý khi alert engine hỏng.
10. Các khoảng trống detection được biết, có owner và kế hoạch.

Điều đó **không chứng minh hệ thống không thể bị injection**. Một cuộc tấn công thành công có thể ít hoặc không gây lỗi, và một số dataflow chỉ thấy khi chạy trong worker, browser hoặc tool gateway.

## 3. Ba điều kiện cần cho một alert vận hành được

Một mô hình đơn giản:

```text
Signal exists and is trustworthy
       +
Detection rule evaluates correctly
       +
Delivery and response ownership works
       =
Operational alert capability
```

Chỉ thiếu một trong ba:

- Có logs nhưng query rule sai → không phát hiện.
- Rule đúng nhưng exporter im lặng → không có dữ liệu.
- Alert bắn nhưng channel/bot lỗi hoặc không ai trực → không được xử lý.
- Có email nhưng thiếu case context/permissions → không ai biết phải làm gì.

Một test chỉ gọi API gửi notification trực tiếp **chưa chứng minh đường signal→rule→route**. Một test chỉ thấy Prometheus rule `firing` **chưa chứng minh pager đã nhận**.

## 4. Phân biệt event, metric, finding, alert và incident

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Event** | Một quan sát cụ thể | Validation reject ở API |
| **Metric** | Giá trị tổng hợp theo thời gian | Tỷ lệ 5xx mỗi route |
| **Finding** | Kết quả phân tích về code/config/hành vi | SAST báo raw SQL interpolation |
| **Alert** | Điều kiện phát hiện cần chú ý hoặc hành động | Tăng đột biến SQL parser errors sau deploy |
| **Incident** | Sự kiện được phân loại và điều phối ứng cứu | DB audit xác minh truy cập ngoài tenant |

Không biến mọi event thành pager và không coi finding tự là sự cố production. Alert là **đầu vào của triage**, không phải kết luận pháp lý hoặc bằng chứng compromise.

## 5. Injection alert cần dựa trên threat model

Với mỗi ranh giới, ghi:

| Thành phần | Câu hỏi |
|---|---|
| Entry/source | HTTP, queue, DB stored content, file, template, tool output nào ít tin cậy? |
| Parser/transform | Decode, normalize, schema validate, bind/escape thế nào? |
| Interpreter sink | SQL/NoSQL, OS, LDAP, XPath, HTML, template, URL hay tool executor? |
| Security invariant | Dữ liệu phải được giữ ở value position hoặc action phải được authorize ra sao? |
| Detection signal | Guard decision, query shape, execution audit, egress outcome, DOM/CSP? |
| Impact evidence | Có truy cập dữ liệu, process, file, email, export, tool side effect không? |
| Scope | Service, route, job, tenant, release, region nào? |
| Control owner | Team nào chịu trách nhiệm sửa, kiểm và nhận alert? |

Nếu chỉ tìm chuỗi như dấu nháy hoặc từ khóa, rule khó phản ánh đầy đủ **vi phạm data-to-code boundary**.

## 6. Sơ đồ alert pipeline từ sự kiện đến người xử lý

```mermaid
flowchart TD
  A[Untrusted input and application activity] --> B[WAF API DB worker browser tool telemetry]
  B --> C[Ingest normalization and provenance]
  C --> D{Telemetry healthy?}
  D -- No --> E[Coverage or no-data alert]
  D -- Yes --> F[Detection rules and baselines]
  F --> G[Grouping and deduplication]
  G --> H[Severity confidence and ownership]
  H --> I[Pager chat ticket or SIEM queue]
  I --> J{Acknowledged within policy?}
  J -- No --> K[Backup escalation]
  J -- Yes --> L[Triage and preserve evidence]
  K --> L
  L --> M[Contain fix verify and tune]
```

Dòng chảy không nhất thiết là một sản phẩm duy nhất. Gateway/WAF, ứng dụng, DB, SIEM, metrics và pager có thể thuộc nhiều nhóm vận hành.

## 7. Kiểm soát phải nằm trước hoặc tại sink, không chờ alert

Alert chỉ giúp phát hiện/vận hành; biện pháp phòng ngừa chính vẫn là:

- SQL prepared statements và allowlisted identifier mappings.
- Strict JSON/NoSQL DTO và server-built query operators.
- Fixed OS executable, validated argv và runtime confinement.
- LDAP filter builder, XPath variables, XML parser hardening.
- Trusted template source và rendering data separation.
- Contextual HTML output encoding và safe DOM APIs.
- Protected URL destinations, bounded redirects và egress.
- Verified principal/action/resource authorization tại tool executor.

Nếu một protected action có thể chạy với input không hợp lệ, **không chấp nhận “đã có alert” thay bản sửa**.

## 8. Xác định mức độ tin cậy của tín hiệu

Một số mức gợi ý:

| Confidence | Bằng chứng |
|---|---|
| Unverified | Chỉ có signature hoặc heuristic |
| Plausible | Có source/sink đáng ngờ, chưa biết reachability |
| Corroborated | Nhiều nguồn tương quan phù hợp |
| Confirmed unsafe construction | Dữ liệu thực bị đưa vào vị trí ngữ pháp trong code/runtime |
| Confirmed unauthorized effect | Audit chứng minh read/write/execute ngoài quyền |

Đây là taxonomy **minh họa cho tổ chức**, không phải tiêu chuẩn bắt buộc. Cùng một event có thể là **high-severity potential** và **low-confidence exploit**, cần điều tra nhanh nhưng không được gọi là breach đã được xác nhận.

## 9. Severity khác confidence và alert priority

- **Severity:** hậu quả tiềm năng hoặc đã xác minh đối với dữ liệu, hệ thống, người dùng.
- **Confidence:** bằng chứng mạnh đến đâu.
- **Alert priority:** việc nào phải được xử lý trước, xét đang diễn ra hay không, khả năng lan rộng, business criticality và độ tin cậy.

Ví dụ:

- Một WAF rule match SQL-like text ở search tài liệu: có thể cần tuning, không nhất thiết đánh thức on-call.
- Một DB audit cho thấy table nhạy cảm truy cập bằng role bất thường: ưu tiên cao dù chỉ một event.
- Một policy Deny cho tool action có quyền cao: điều tra pattern, phân biệt attempted và executed.
- Một SAST finding ở nhánh chưa deploy: cần fix trước release, thường không phải incident lúc 2 giờ sáng.

Thiết kế routing theo **risk và actionability**, không chỉ nhãn từ một công cụ.

## 10. Đặt alert theo trạng thái blocked, allowed và unknown

Một event schema nên phân biệt:

- `ATTEMPTED`: đã nhận input/action đáng nghi.
- `REJECTED`: schema/parser từ chối.
- `BLOCKED`: WAF/policy/firewall ngăn.
- `ALLOWED`: guard đã Permit một hành động.
- `EXECUTED`: protected sink được gọi.
- `COMMITTED`: side effect đã được xác nhận.
- `UNKNOWN`: timeout, thiếu audit, chưa biết kết quả.

Một HTTP 403 có thể đến **sau** khi job đã enqueue. Một tool-call proposal không chứng minh tool đã thực thi. Khi alert được gửi, dùng **đúng trạng thái trong chứng cứ**, không nâng `attempt` thành `compromise`.

## 11. Nguồn dữ liệu nên bao phủ các lớp nào?

| Nguồn | Signal có ích | Giới hạn |
|---|---|---|
| CDN/WAF | Rule match, allow/block/challenge, route | Không thấy DB side effects |
| API gateway | Request ID, route, authn outcome, parse rejection | Có thể không thấy worker |
| Application | Validation reason, safe query ID, authz result, exceptions | Logger có thể thiếu/thừa PII |
| Database | Role, query family, transaction outcome, row/table access | Actor attribution đôi khi gián tiếp |
| Runtime/EDR | Process starts, file/network activity | Có thể không biết business intent |
| Network/egress | Actual connect destination và allow/deny | Không tự chứng minh data exfiltration |
| Browser/CSP | Script policy violation, DOM outcomes | Report-only khác enforced |
| Queue/worker | Job ID, producer, validation, retries, effects | Mất liên kết nếu không truyền trace |
| AI/tool gateway | Proposed vs authorized vs executed action | Model text không là quyền |
| SAST/DAST/fuzzer | Code paths và test oracle | Không thay runtime coverage |

Không yêu cầu thu thập mọi dữ liệu ở mọi nơi; **coverage phải phù hợp asset và trust boundary**.

## 12. Metadata của một alert có thể xử lý

Ví dụ schema giả định:

```yaml
alert_id: "SEC-EXAMPLE-2026-001"
rule_id: "security.injection.query-source"
detected_at_utc: "2026-11-30T08:00:00Z"
service_id: "reports-api"
environment: "production"
route_id: "reports.export"
release_id: "build-example"
event_class: "unsafe-query-construction"
observed_action: "detected"
confidence: "corroborated"
severity: "high"
response_owner: "security-oncall"
correlation_id: "server-issued-opaque-id"
evidence_pointer: "restricted://incident/example"
raw_payload_present: false
```

**Toàn bộ giá trị chỉ là ví dụ.** `evidence_pointer` là pseudo-URI để mô tả link tới kho chứng cứ được bảo vệ, không phải địa chỉ có thật.

Yêu cầu thực tế có thể có region, feature flag, sink family, last-seen, count, baseline, suppression version và time-window.

## 13. Log dữ liệu nào để giảm rủi ro riêng tư?

Ưu tiên:

- Server-issued correlation ID.
- Stable service/route/query-template ID.
- Parser/validator decision và reason code.
- SQLSTATE/error class thay vì raw SQL có giá trị nhạy cảm.
- Actor/tenant opaque ID hoặc HMAC theo policy.
- Outcome `blocked/denied/committed` rõ nguồn.
- Bytes/count buckets thay vì raw documents.
- Rule engine version và config revision.
- Deployment/feature flag state.
- Bounded stack/error fingerprints.

Tránh mặc định log:

- Raw passwords, bearer tokens, cookies, signed URLs.
- Query bind values hoặc entire row results.
- Raw prompt/tool output chứa bí mật.
- Input HTML/commands khi không cần.
- Identifiers chứa dữ liệu người dùng làm metric labels.

Khi forensic cần raw artifact, dùng kho evidence có quyền riêng, retention và checksum/integrity theo policy.

## 14. Correlation ID phải có provenance

Một request có thể đi:

```text
Gateway request ID
  → API trace/span
  → DB statement/transaction
  → outbox/job ID
  → worker execution
  → object-storage export
  → customer download
```

Không tin `X-Request-ID` từ client như định danh đáng tin nếu gateway không xác thực/đánh dấu provenance. Correlation qua HTTP/queue phải giữ links tới **server-generated IDs**.

Một WAF event và DB error gần nhau về thời gian **chưa đủ** để xác nhận cùng nguyên nhân. Cần trace/job graph hoặc bằng chứng tương đương.

## 15. Timestamp: event time khác ingestion time

Cần ghi:

- Timestamp của sự kiện gốc.
- Timestamp alert engine nhận dữ liệu.
- Timestamp rule evaluate/firing.
- Timestamp notification được gửi.
- Timezone hoặc offset rõ ràng.
- Clock drift và queue/collector latency.
- Retention và khả năng query lại.

Một queue job có thể thực thi nhiều phút hoặc giờ sau request. Một “trong 5 phút không có lỗi” chưa nói gì về second-order injection ở worker hoặc stored XSS hiển thị ngày hôm sau.

## 16. WAF alert: biết rule nào, mode nào, action nào

Một WAF có thể ở:

- Detection-only.
- Challenge.
- Block.
- Managed-rule exception.
- Per-route/custom rule.
- Canary/staged mode.

Checklist:

1. Rule ID/revision có ổn định không?
2. Effective mode trên region/route đang bảo vệ là gì?
3. Có ingress không đi qua WAF không?
4. Normalization của WAF và backend có khác không?
5. Có false-positive history với input hợp lệ không?
6. Có legitimate JSON/HTML/SQL text use case không?
7. Backend telemetry có cho biết request được forward không?
8. Alert có tách blocked vs allowed không?
9. Có recipient phù hợp cho rule tuning và incident không?
10. WAF failure/telemetry silence có được báo không?

**WAF match là tín hiệu**, không phải bằng chứng SQLi thực thi.

## 17. Application validation alerts: điều gì đáng báo?

Các sự kiện có ích:

- Invalid structured query/filter operators.
- Không nhận field ngoài allowlist.
- Invalid sort/column identifiers.
- Malformed/oversized JSON/CSV/XML.
- Attempted template source ở field chỉ cho plain text.
- Disallowed URL scheme/destination.
- CLI option/operand bị loại.
- GraphQL complexity budget reject.
- Unexpected parser canonicalization mismatch.

Một input validation reject đơn lẻ có thể là lỗi UX. Alert chỉ nên phát khi có **mẫu, mức nhạy cảm hoặc dấu hiệu phối hợp** đáng triage, chẳng hạn tăng đột biến sau deploy hoặc lặp lại trên endpoint nhạy cảm.

Cần reason code đã chuẩn hóa; không gửi raw payload vào metric labels.

## 18. Query construction instrumentation thay vì log SQL thô

Tín hiệu có ích:

```json
{
  "service": "orders-api",
  "queryTemplateId": "orders.search.v4",
  "queryShapeApproved": true,
  "usesBoundValues": true,
  "dynamicIdentifierPolicy": "sort-enum-map",
  "tenantScopeSource": "verified-principal",
  "outcome": "success"
}
```

Đây là ví dụ schema giả định; **không được tự suy chúng đã được thực thi đúng** chỉ vì service tự log các flags. Có thể cần audit từ query builder, driver, query-review tests hoặc DB-side evidence.

Đừng log toàn bộ SQL/bind data vào SIEM nếu chứa PII/secrets; lưu shape ID, runtime DB role và outcome phù hợp.

## 19. Database signals: error rate và audit có vai trò khác

Một vài tín hiệu:

- SQL parser/syntax exceptions tăng đột biến trên route.
- DB permission denied cho runtime service role.
- Query-template/statement shape bất thường.
- Unexpected table/view access hoặc function execution.
- Writes/deletes/DDL vượt phạm vi role/action.
- Query count/rows returned vượt budget.
- Queries quá chậm sau một input class cụ thể.
- Cross-tenant result mismatch được xác minh qua policy audit.
- Unusual DB session/role connections.

Một **SQLSTATE parse error** chưa chứng minh injection; có thể do deploy bug hoặc input hợp lệ nhưng app xây query sai. Ngược lại SQLi thành công có thể không gây error. Chọn nhiều tín hiệu bổ trợ.

## 20. OS command/argument signals: kiểm actual process activity

Tín hiệu đáng quan sát:

- Child process xuất hiện ngoài executable allowlist của worker.
- Runtime gọi shell interpreter trên đường chỉ cần fixed argv.
- CLI option bị từ chối bởi app validation.
- Unexpected filesystem write hoặc network egress từ parser/converter.
- Child process identity/capabilities không phù hợp.
- Process tree/command class bất thường sau upload.
- Resource usage tăng ở subprocess.
- Unknown executable hash/path.

Alert không nên in full command line nếu chứa secrets. Một converter có thể chạy helper hợp lệ; cần **baseline executable/process tree theo workload** và evidence về hành động ngoài quyền.

`shell=False` làm giảm shell interpolation trong cách dùng đúng nhưng **không loại argument injection** nếu CLI parser coi user operand là option.

## 21. NoSQL alert: cảnh giác operator structure

Các dấu hiệu:

- Raw JSON request object được truyền tới `find`/aggregation pipeline.
- Nested operators không thuộc allowlisted DTO.
- Unknown field/operator rejection tăng bất thường.
- Tenant scope có thể bị client override.
- Query result/aggregation complexity khác business contract.
- Cursor `toArray()` materialize vượt budget.
- Runtime collection role truy cập không đúng phạm vi.

Một JSON document hợp cú pháp **không mặc nhiên là query object hợp lệ**. Khi gửi alert, phân biệt “đã reject operator” với “query ngoài quyền đã chạy”.

## 22. LDAP filter alerts

Có thể theo dõi:

- Raw input đi vào LDAP filter concatenation.
- Dynamic attribute/filter operator do client chọn.
- LDAP syntax errors tăng.
- Unexpected search bases/scope.
- Bind identity có quyền quá rộng.
- Abnormally broad result count.
- Fallback từ strict lookup sang broad search.

Không coi mọi dấu ngoặc hoặc dấu sao trong input là cuộc tấn công. Alert mạnh hơn cần filter construction/audit và scope thực.

## 23. XPath/XQuery alerts và XML parser boundary

Tín hiệu:

- User text được ghép vào XPath expression source.
- Dynamic path/attribute/function selection.
- XPath parser errors hoặc result scope bất thường.
- XML DTD/external entity resolution.
- XSLT/XInclude import ngoài policy.
- Worker parse lại raw XML bằng engine khác.
- Parser process có file/network access attempt.

**XML hardening và XPath variable binding là hai control riêng**. Một XML parse failure không tự chứng minh XPath injection.

## 24. SSTI: template source phải được quản trị

Alert có thể phát hiện:

- Renderer compile template text do user/partner cung cấp ngoài use case.
- Template source xuất hiện ngoài approved loader.
- Expression errors trong field vốn chỉ cho plain text.
- Include/import, custom function, file/network action ngoài policy.
- Render recursion/output size vượt budget.
- Raw templates đi qua queue sang privileged worker.

Một tài liệu chứa `{{variable}}` không tự là SSTI. Cần xem **data có thực trở thành template source** và engine chạy với capability gì.

## 25. XSS: cần đúng browser/HTML context

Tín hiệu:

- Raw HTML sink từ tainted data, như `innerHTML`.
- Template autoescape bypass.
- Stored user content được render ở admin UI.
- Dynamic JavaScript/CSS/URL source.
- CSP violation report.
- Browser event liên quan unexpected active markup.
- HTML sanitizer policy exception.

Không nâng việc có `<script>` trong dữ liệu thành “XSS thành công” nếu đã được text-encode và hiển thị an toàn. Alert phải phân biệt sink nguy hiểm với dữ liệu chứa ký tự hợp lệ.

## 26. CSP Report-Only và enforce là hai trạng thái khác

Checklist:

1. Policy ID/version và directive nào vi phạm?
2. Browser đang enforce hay chỉ Report-Only?
3. Event có thể từ third-party script/browser extension không?
4. DOM sink/source có liên quan tainted data không?
5. Có network/API side effects đáng kể không?
6. Report endpoint có thể bị spam hay chứa PII không?
7. Alert có bị flood sau CSP rollout không?
8. Browser/team owner đã được gắn đúng routing không?

CSP là **defense-in-depth và nguồn telemetry**, không thay contextual encoding/safe DOM APIs.

## 27. Header/CRLF và email-header alerts

Các sự kiện:

- Header setter từ chối control characters.
- Raw response header assembly trong code.
- Unexpected duplicate headers giữa proxy và app.
- Invalid `Location`/`Content-Disposition` inputs.
- Email `Subject`/`To`/`Reply-To` có control characters.
- Header parse mismatch.
- Header-size quota rejection.

Phân biệt **rejected input** với response/email thật sự bị downstream parser hiểu sai. Không log raw newline khiến alert dashboard có event giả.

## 28. CSV formula và log injection

**CSV:** serializer quote/escape để tạo CSV hợp lệ không tự bảo vệ spreadsheet khỏi formula interpretation. Alert nên xem export policy và consumer context, không chỉ ký tự `=`.

**Log:** caller có thể đặt newline/control text trong user field làm giống dòng `authz=permit`. Audit decision phải là structured event do guard phát, không phải token trích từ raw log message.

Cần phân biệt producer provenance, output encoding và consumer thực sự diễn giải cú pháp.

## 29. XXE/deserialization alerts

Tín hiệu:

- DTD/external entity rejected.
- Parser depth/node/decoded bytes bị vượt.
- Deserializer gặp type tag/constructor không được phép.
- External URI resolution/file/network attempt.
- Worker parser config khác API.
- Error fallback strict→permissive loader.
- Resource amplification/OOM liên quan document import.
- Unexpected custom deserializer hooks.

Một setting “safe loader” không thể bảo đảm mọi consumer/library đều dùng nó. Alert nên gắn parser version, workload và actual outcome.

## 30. SSRF: URL input khác actual connection

Alert đáng quan tâm:

- URL scheme/host/port ngoài allowlist.
- DNS resolution tới prohibited range.
- Redirect target không tái kiểm.
- Egress firewall Deny.
- Unexpected actual network connection.
- Sensitive headers bị gửi sang destination lạ.
- URL importer/worker gọi cloud/internal resources không nằm trong policy.

Một URL string xuất hiện trong tài liệu không đồng nghĩa đã có outbound connection. Cần network/client telemetry và destination policy; không thử fetch internal metadata thật để kiểm.

## 31. Prompt injection: nội dung ít tin cậy và tool proposal

Mô hình:

```text
Untrusted document/tool output
  → model proposal
  → schema and authorization checks
  → tool executed, denied, or unknown
```

Phân biệt các events:

- Suspicious instruction-like content observed.
- Model proposed action khác verified user request.
- Tool arguments rejected.
- Policy Deny/Indeterminate.
- Protected tool call executed.
- Confirmed unauthorized side effect.

**Tool proposal không chứng minh exfiltration**; tuy nhiên repeated unauthorized proposals có thể được ghi nhận và triage để đánh giá input boundary.

## 32. Tool execution guard: signal có độ tin cậy cao

Ưu tiên cảnh báo:

- Model-driven action thiếu verified principal.
- Model-supplied `isAdmin` được dùng làm quyền.
- Policy Deny nhưng tool vẫn thực thi.
- Wrong-tenant resource được đọc/xuất.
- Policy timeout được coi như Permit.
- Network destination nằm ngoài allowlist.
- Retry non-idempotent action ngoài policy.
- Runtime tool credential có grants bất thường.

Nếu evidence cho thấy **Deny nhưng side effect đã xảy ra**, đó là vi phạm bảo mật quan trọng hơn heuristic text detector.

## 33. Resource authorization events liên quan injection

Các dấu hiệu:

- Parameterized query nhưng trả object khác tenant.
- NoSQL operator tree loại bỏ điều kiện tenant.
- Stored template truy cập dữ liệu ngoài scope.
- Tool action đúng JSON schema nhưng sai resource.
- Cache trả data ngoài quyền.
- Export job chạy sau khi API authz Deny.

Alert phải liên kết **actor, action, resource, policy decision và outcome**, không chỉ payload syntax. Một wrong-tenant read được xác minh có thể quan trọng dù input không chứa ký tự SQL.

## 34. Injection/DoS performance signals

Injection prevention liên quan tài nguyên khi:

- JSON/XML input expansion.
- Regex backtracking và hàng chờ tăng.
- SQL/NoSQL query memory/CPU nặng.
- Template render loop/output amplification.
- GraphQL alias fan-out.
- Archive/PDF/image decompression.
- Child process stdout bị buffer không giới hạn.
- LLM tool output/context expansion.
- Worker OOM và retry storm.

Theo dõi decoded bytes, parser rejects, CPU/RSS/cgroup memory, queue age, DB timeouts và in-flight cost. Đừng tự gán OOM thành tấn công: legitimate traffic/regression có thể gây triệu chứng giống nhau.

## 35. Error-rate signals: 4xx, 5xx và policy Deny khác nhau

- 4xx schema/authz rejects.
- 5xx app failures.
- SQL syntax/permission/timeouts.
- WAF blocks/challenges.
- Worker failures.
- Tool policy Deny.
- Browser CSP reports.
- Client disconnects.

Một tỷ lệ 5xx tăng có thể do deploy bug; exploit thành công có thể vẫn trả 200. Error-rate là **tín hiệu điều tra bổ trợ**, không đủ xác nhận injection.

## 36. Baseline và anomaly detection

Rule anomaly nên có:

- Traffic history theo route và giờ.
- Minimum volume gate.
- Release/feature flag marker.
- Retry amplification.
- Bot traffic hợp lệ/benign scanners.
- Baseline model version.
- Suppression và exception history.
- Collector health.
- Known incident cases để regression.

Nếu model học một đợt traffic tấn công là “bình thường”, anomaly detection có thể bỏ sót. Nếu deploy thay response behavior, baseline cũ có thể tạo false positives.

## 37. Threshold: count, rate, ratio và overrides

Ví dụ:

\[
\text{reject ratio} =
\frac{\text{matching rejected events}}{\text{eligible requests}}
\]

Ngưỡng nên cân nhắc:

- Tỷ lệ cùng **absolute count**.
- Minimum number of eligible requests.
- Cửa sổ 1–5 phút và cửa sổ dài hơn tùy hệ thống.
- Trường hợp **one severe event** cần bypass volume gate.
- Sensitivity của endpoint.
- False-positive cost và khả năng xử lý của on-call.
- Sự khác biệt 0 events vs không có dữ liệu.

Không lấy một ngưỡng từ ví dụ mà dùng cho toàn bộ routes.

## 38. PromQL rule mẫu cho 5xx ratio và volume gate

Ví dụ giả định có metric `http_requests_total` với labels `status`, `service` và `route`:

```promql
(
  sum by (service, route) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
/
  clamp_min(
    sum by (service, route) (
      rate(http_requests_total[5m])
    ),
    0.001
  )
) > 0.05
and on (service, route)
sum by (service, route) (
  increase(http_requests_total[5m])
) >= 100
```

Đây chỉ là **minh họa công thức**, cần điều chỉnh metric names/labels, `environment`, sampling, scrape interval, `for` và routing.

Nó không chứng minh SQLi và **có thể im lặng khi mất metric**. Bắt buộc thiết kế no-data/health rules riêng.

## 39. SIEM: join trusted events, không grep payload là đủ

Một truy vấn minh họa trên schema sự kiện giả định:

```sql
SELECT
  event_time_utc,
  service_id,
  route_id,
  event_class,
  guard_decision,
  operation_outcome,
  correlation_id
FROM security_events
WHERE service_id = :service
  AND event_time_utc >= :window_start
  AND event_time_utc < :window_end
  AND event_class IN (
    'query_structure_reject',
    'authorization_deny',
    'unsafe_sink_detected'
  )
ORDER BY event_time_utc;
```

Không khẳng định bảng này tồn tại. Trên hệ thống thực, query phải có quyền, parameterization, retention, time window và bounded output.

Để xác nhận tác động, nối gateway/app events với DB transactions, queue jobs, process/egress hoặc tool operation IDs.

## 40. Metric cardinality và log volume phải bounded

Tránh labels/fields như:

```text
payload=<full user content>
url=<arbitrary signed URL>
requestId=<every request as label>
userId=<unbounded identities>
sql=<raw statement with bind values>
token=<secret>
```

Chúng có thể tạo cardinality không giới hạn, tốn memory/chi phí và làm rò dữ liệu.

Ưu tiên stable `serviceId`, `routeId`, `ruleId`, `reasonCode`, `outcome`, `environment`. Dùng **trace ID/evidence pointer** để tra cứu request cụ thể trong kho có quyền, không tạo metric series cho từng request.

## 41. Phân biệt zero events với no data

Ba trạng thái không được gộp:

1. **Healthy, zero observed events:** nguồn đang hoạt động, không thấy event thuộc loại đo trong window.
2. **No telemetry:** nguồn im lặng, có thể do exporter chết, routing lỗi, sampling hoặc traffic path không qua instrumentation.
3. **Partial telemetry:** chỉ một số pods, regions, routes hoặc workers gửi dữ liệu.

Nếu dashboard hiện `0` mà không cho biết `collector health`, đội trực có thể tưởng hệ thống sạch trong khi pipeline mất kết nối.

Cần một **health/synthetic heartbeat signal** hoặc điều kiện độc lập kiểm lượng telemetry kỳ vọng theo loại workload; điều chỉnh cho service hiếm có traffic để tránh false alarms.

## 42. Heartbeat và source health

Một nguồn event có thể phát:

```json
{
  "eventType": "telemetry.health",
  "service": "reports-worker",
  "region": "example-region",
  "emitterVersion": "build-example",
  "status": "ready",
  "timestampUtc": "2026-11-30T08:00:00Z"
}
```

Đây là schema minh họa. Health signal cần phản ánh:

- Source process/exposer hoạt động.
- Log/metric exporter gửi tới backend quan sát.
- Backend đang ingest và rule query được.
- Không có backlog lớn hoặc dropped events.
- Time skew trong ngưỡng được phê duyệt.
- Tất cả replicas/regions bắt buộc được bao phủ.

Một heartbeat **không bảo đảm mỗi security event đều không mất**, nhưng giúp phát hiện mất đường truyền và hoàn thành một phần gate vận hành.

## 43. PromQL: phát hiện thiếu metric theo scope

Ví dụ khái niệm:

```promql
absent_over_time(
  security_telemetry_heartbeat{
    service="reports-api",
    environment="production"
  }[10m]
)
```

Lưu ý:

- Rule phụ thuộc series/labels thực.
- Nếu có nhiều instances, `absent_over_time` ở service scope có thể **không** báo khi chỉ một replica mất.
- Với workloads không phải luôn online, phải dùng lịch hoạt động/expected job heartbeats thay vì giả định mỗi phút đều có event.
- Nếu chính Prometheus/alerting backend chết, query này cũng không thể tự phát hiện sự cố của bản thân.
- Dùng external health/black-box monitoring và alert pipeline checks khi phù hợp.

**Không coi no-data rule đơn giản là đủ chứng minh coverage toàn service**.

## 44. Completeness: có đủ regions, pods và workers không?

Cần inventory:

| Đơn vị | Mục kiểm |
|---|---|
| Production region | Có telemetry và active rule group không? |
| Gateway/WAF | Mọi ingress quan trọng được instrument? |
| API replicas | Version/health/exporter trạng thái nào? |
| Worker deployments | Có queue consumer telemetry độc lập? |
| DB audit | Role/query family nào đang được ghi? |
| Browser/CSP | Có policy và report endpoint tương thích? |
| Tool gateway | Có decision và effect logging được xác minh? |
| Schedulers/batch | Jobs hiếm chạy có giám sát theo lịch? |

Một `service` metric còn tồn tại từ một replica không chứng minh các replica khác cũng gửi tín hiệu.

## 45. Alert rule version và cấu hình hiệu lực

Lưu ít nhất:

- Rule ID và version/revision.
- Query/rule expression.
- Environment/region/service selector.
- For duration, evaluation interval, window.
- Severity, confidence và grouping.
- Suppression/silence/inhibition policy.
- Owner/backup owner.
- Routing channel.
- Runbook link.
- Effective deployment/config checksum.
- Last synthetic firing test.
- Last reviewed date.

Một PR sửa rule chưa triển khai **không phải rule hiệu lực trên production**. Kiểm rule engine/alert manager đã nạp cấu hình, không chỉ file YAML trong source repository.

## 46. Ngưỡng phải được review theo release và traffic

Khi nâng ứng dụng hoặc đổi traffic:

- WAF rule category có thể thay.
- API routes đổi tên/ID.
- Database query-template IDs đổi.
- Traffic thấp/cao theo feature.
- Metrics labels đổi từ `status` sang `code`.
- Sampling thay đổi.
- New worker path bỏ qua gateway.
- Middleware validation behavior đổi.
- Authz policy đặt trước/sau queue.
- New prompt/tool integration tạo event family mới.

Mỗi thay đổi có thể khiến rule cũ **im lặng** hoặc **báo sai liên tục**. Đặt checklist review alert config trong change management, không chỉ lúc khởi tạo service.

## 47. Gắn rule với owner và hành động cụ thể

Một alert không có owner hoặc runbook link là **nợ vận hành**.

Ví dụ:

| Rule | Owner đầu tiên | Hành động đầu tiên |
|---|---|---|
| WAF SQLi high-volume block | AppSec/WAF on-call | Xác minh mode, route và legitimate traffic |
| DB wrong-tenant read | Security + data owner/IC | Protect impacted access, scope records |
| OS unexpected child process | Security/SRE | Process tree, identity, egress evidence |
| Template source anomaly | App owner/Security | Check renderer provenance/capabilities |
| CSP violation surge | Frontend/security | Check mode, DOM sink, deploy |
| Tool Deny followed by execution | Tool security/IC | Disable affected action, reconcile side effects |
| Telemetry no-data | SRE/observability | Restore source/collector; track coverage gap |

Một người trực không cần biết hết mọi framework, nhưng cần biết **gọi đúng owner và làm thao tác không phá chứng cứ**.

## 48. Routing: pager, chat và ticket phục vụ mục tiêu khác

- **Pager/on-call:** cần chú ý tức thì vì rủi ro khẩn.
- **Security triage queue:** cần phân loại và xử lý theo lịch phù hợp.
- **Chat channel:** trao đổi nhóm, cập nhật không thay pager khi khẩn.
- **Ticket/backlog:** sửa code, tuning, theo dõi risk acceptance.
- **Incident bridge:** điều phối khi sự cố được tuyên bố.
- **Status page/customer notification:** thông điệp được duyệt theo phạm vi khác.

Đừng gửi mọi `validation reject` vào pager hoặc một event wrong-tenant read nghiêm trọng vào backlog không ai xem. **Channel phải khớp mức ưu tiên và nhu cầu hành động**.

## 49. Acknowledgment, ownership transfer và fallback escalation

Một pager delivered không chứng minh ai đã nhận xử lý. Cần:

1. Có primary on-call và backup.
2. Kiểm lịch trực và timezone.
3. Có acknowledge state và timestamp.
4. Không ack xong rồi bỏ case; có case owner rõ.
5. Khi không ack theo policy, tự/escalate theo cấu hình.
6. Nếu primary vắng, backup có dashboard và quyền tối thiểu cần thiết.
7. Nếu triage cần DB/IAM owner, có escalation path riêng.
8. Khi thay ca, có handoff note còn unknowns, containment và next actions.

Test escalation bằng drill an toàn có thông báo trước cho người có trách nhiệm; **không làm nhiễu hotline production bằng giả sự cố không được gắn nhãn**.

## 50. Grouping và dedup không làm mất events nghiêm trọng

Group theo:

- Rule family và source.
- Service/route/sink.
- Time window.
- Release/environment.
- Action outcome.
- Correlation/operation IDs khi phù hợp.
- Tenant group dưới quyền truy cập hạn chế.
- Severity/confidence.

Cẩn trọng: 100 WAF blocked requests và 1 DB committed unauthorized query có thể thuộc cùng traffic pattern nhưng **không phải cùng impact**.

Dedup để giảm thông báo lặp, không loại mất evidence. Alert đại diện nên có count, first/last seen, examples dưới dạng evidence pointers.

## 51. Silence và suppression phải có phạm vi, owner, expiry

Những lý do có thể hợp lệ:

- Rule gây false positives đã được xác minh trong một route content-heavy.
- Có planned maintenance với alternate monitoring.
- Synthetic test đã được gắn tag để không pager người ngoài nhóm test.
- Known issue đang xử lý với approved risk acceptance.

Một suppression hợp lệ ghi:

- Rule ID và lý do.
- Scope hẹp theo route/workload.
- Owner/approver.
- Start/end time hoặc review trigger.
- Evidence của false positive.
- Alternate risk controls/monitoring.
- Cách kiểm sau expiry.

Không silence toàn bộ `security.*` vô thời hạn để dashboard yên. **Chặn alert không đồng nghĩa loại rủi ro**.

## 52. Runbook cần giải thích “điều đầu tiên phải làm”

Một runbook tốt có:

```text
Alert ID, rule version, description
Signals and thresholds
Expected affected service / route / sink
Severity and confidence semantics
Dashboard and restricted evidence links
How to verify source and telemetry health
How to correlate with app, DB, worker and tool
How to distinguish blocked vs executed
Safe containment options and approval owners
What not to do on production
Escalation contacts and fallback
Closure criteria and regression follow-ups
```

Runbook phải có phiên bản, owner và thời điểm kiểm gần đây. Không chỉ trỏ tới trang wiki cũ với lệnh nguy hiểm hoặc deployment settings đã đổi.

## 53. Triage an toàn: đừng thử payload phá hoại trên production

Khi có alert:

- Xác minh nguồn và mức độ tin cậy.
- Đọc event metadata và correlation.
- Xem route/sink/release đang chạy.
- Đối chiếu WAF/app/DB/worker/browser/tool outcomes.
- Kiểm telemetry completeness.
- Bảo toàn evidence theo policy.
- Escalate nếu có unauthorized effects.
- Contain action có nguy cơ theo owner/approval.
- Fix query/DOM/template/tool guard tại boundary.
- Dùng synthetic fixtures trong staging/sandbox để test.

Không chạy lại raw commands/queries, thử truy cập dữ liệu của người khác hoặc làm cạn bộ nhớ production chỉ để tạo alert. **Drill phải an toàn, có phạm vi và nhận dạng riêng**.

## 54. Mẫu trạng thái triage chuẩn

```yaml
incident_id: "INC-EXAMPLE"
alert_id: "SEC-EXAMPLE-001"
classification: "under-investigation"
source: "waf-and-api"
confirmed:
  - "edge blocked the referenced request"
unknown:
  - "any alternate ingress reached the sink"
  - "worker side effects"
impact: "not yet established"
containment: "not requested"
response_owner: "security-oncall"
next_action: "correlate with server-issued trace and DB audit"
next_update: "defined by incident commander"
evidence: "restricted-pointer"
```

Giá trị **giả định**. Quan trọng là phân biệt confirmed, unknown và affected scope, không tuyên bố “no impact” khi worker logs thiếu.

## 55. Synthetic alert tests: có ít nhất hai tầng

**Tầng 1 – Routing test:** tạo event test theo API alert manager để kiểm pager/channel, acknowledgment và fallback.

**Tầng 2 – End-to-end detector test:** gửi một sự kiện **lành tính, được phép** qua nguồn instrumentation thực để kiểm source→ingest→rule→route.

Một routing test PASS không chứng minh detection rule hoạt động. Một detector test PASS không chứng minh on-call pager đến đúng người nếu chỉ kiểm dashboard.

Nên có test metadata như `synthetic=true` và `testRunId` để tránh gọi nhầm sự cố, đồng thời bảo đảm không silently suppress toàn bộ detection pathway.

## 56. Ví dụ sự kiện test lành tính cho reject rule

Nếu ứng dụng cho phép kiểm thử một route staging:

```json
{
  "status": "not-a-valid-enum",
  "limit": 20
}
```

Expectation:

1. Schema reject theo contract.
2. Không gọi DB/queue/tool protected sinks.
3. App phát bounded event `validation.reject` với reason.
4. SIEM/metrics nhận event.
5. Rule theo môi trường staging nhận đủ số events cần thiết.
6. Routing tới sandbox test channel hoặc on-call drill có phê duyệt.
7. Delivery và acknowledgement được ghi.
8. Không có dữ liệu thật và không side effect.

Một rejected enum **không chứng minh SQL injection detector đã bao phủ mọi bug**; nó chứng minh cụ thể validation/reject pipeline. Cần các controlled tests khác cho từng invariant quan trọng.

## 57. Kiểm rule cho “một event nguy hiểm” không bị volume gate che

Nếu chỉ alert khi error count đạt 100, một sự kiện vi phạm authorization nghiêm trọng có thể bị bỏ qua.

Ví dụ ưu tiên riêng:

- Policy Deny nhưng protected operation committed.
- Confirmed DB query đọc ngoài tenant.
- Unexpected production process với sensitive access.
- Tool export tới destination ngoài policy.
- Sensitive table/DDL action bằng runtime role bất thường.
- Verified secret material access.

Rule loại này có thể dùng exact invariant/critical event, với fingerprint/dedup để tránh trùng lặp. Phải có **độ tin cậy đủ cao** để không tạo pager flood do event schema giả.

## 58. Kiểm alert bình thường không bị kích hoạt sai

Positive test chưa đủ. Negative fixtures cần:

- SQL parameterized input chứa apostrophe nhưng query source constant.
- HTML-looking user text render bằng `textContent`.
- JSON object hợp schema không có operator passthrough.
- Valid LDAP/XPath value được bind đúng.
- Fixed argv với approved file path.
- Document chứa code samples được lưu/hiển thị như data.
- Tool proposal bị Deny và không có execution side effect.
- Expected converter child process.
- Valid large request dưới budget theo contract.

Nếu các trường hợp này pager liên tục, đội trực sẽ mute alerts hoặc bỏ qua rủi ro thật. Tinh chỉnh signal theo context, giữ security invariant.

## 59. Thử mất nguồn telemetry mà không làm gián đoạn production

Trong môi trường cô lập/staging hoặc bằng controlled test:

- Dừng exporter test.
- Tạo metric heartbeat missing.
- Đổi metric label giả định để kiểm rule mismatch.
- Simulate collector network error trong harness.
- Simulate delayed ingestion.
- Bỏ sót một replica test.
- Kiểm rule/no-data coverage và routing.
- Kiểm dashboard hiển thị “partial” thay vì “0”.
- Test Pager/Alertmanager outage qua đường sandbox được phép.

**Không tắt audit hoặc collector production để làm drill** nếu không có kế hoạch/approval nghiêm ngặt; có thể làm mất chứng cứ thật.

## 60. Failure modes của alert pipeline

| Failure | Nếu bỏ qua | Cần quan sát |
|---|---|---|
| App không phát event | Blind spot tại source | Synthetic or contract test |
| Exporter/collector mất | No-data trông như zero | Health/lag/dropped metrics |
| Rule query lỗi | Không có alert | Rule evaluation status/error |
| Wrong label selectors | Rule im lặng | Test matching series |
| Silence quá rộng | Alert bị nuốt | Suppression audit |
| Alertmanager down | Không có delivery | External pipeline health |
| Pager routing sai | Không người nhận | Delivery test/ack |
| On-call không trả lời | Chậm containment | Fallback escalation |
| Dashboard link lỗi/quyền thiếu | Triage trì hoãn | Access/permission check |
| Rule quá ồn | Alert fatigue | Precision and triage metrics |
| Retention quá ngắn | Mất evidence | Retention/forensic process |
| Time skew | Correlation sai | NTP/clock/ingestion lag checks |

Mục `Đã có alert` chỉ đạt khi **phần hỏng quan trọng của hệ thống phát hiện** cũng có kế hoạch kiểm và ứng phó.

## 61. Kiểm tra alert ngay sau deploy

Sau khi đổi route, input parser, query builder, WAF policy hoặc tool gateway:

1. Xác nhận build/release/region thực đang chạy.
2. So metric names, labels và route IDs với rule selectors.
3. Kiểm event sources ở API, worker, DB, browser và tool có dữ liệu.
4. Kiểm rule config đã nạp, không chỉ merge vào repo.
5. Chạy synthetic detector test lành tính có nhận dạng riêng.
6. Xác minh rule fires và pager/channel nhận thông báo.
7. Kiểm primary/backup acknowledgement và runbook access.
8. Xem suppression/silence có che rule không.
9. Theo dõi unexpected false-positive spikes sau deploy.
10. Ghi reviewer, time, result và restricted evidence pointers.

Một staging test trước lần đổi label không chứng minh production alert hiện tại còn hoạt động.

## 62. Định nghĩa gate PASS/FAIL có thể kiểm toán

| Mục kiểm | PASS khi | FAIL/UNKNOWN khi |
|---|---|---|
| Critical sink coverage | Có inventory và detection/control mapping | Không biết service nào được theo dõi |
| Source health | Event producer và exporter gửi dữ liệu | Collector mất hoặc route chưa instrument |
| Rule health | Evaluate thành công, selector đúng | Lỗi query/version/label |
| End-to-end test | Safe event đi nguồn→rule→route | Chỉ test webhook |
| Delivery | Đúng primary owner nhận alert | Sai channel hoặc silence |
| Escalation | Backup và ack được kiểm | Không ai trả lời |
| Runbook | Có links, scope, hành động và owner | Tài liệu không truy cập được |
| No-data | Có health/coverage monitor | Mất logs nhưng dashboard báo zero |
| Privacy | Payload/secrets không lọt logs/labels | Alert chứa thông tin nhạy cảm |
| Exceptions | N/A/waiver rõ lý do và thời hạn | Suppression vô hạn |
| Evidence | Version, timestamp, kết quả được lưu | Chỉ ghi “đã cấu hình” |

Các yêu cầu không áp dụng phải ghi **N/A có căn cứ**; phần chưa kiểm là UNKNOWN, không phải PASS.

## 63. Mẫu bằng chứng release readiness

```yaml
control: "injection.alerting.ready"
service: "example-reports-api"
environment: "production"
release_id: "example-build"
reviewed_at_utc: "2026-11-30T08:00:00Z"
rule_revision: "example-rev"
source_health: "verified"
rule_evaluation: "verified"
synthetic_detection: "pass"
routing_delivery: "pass"
ack_escalation: "pass"
no_data_control: "verified"
runbook_access: "pass"
exceptions: []
result: "pass"
evidence: "restricted-evidence-pointer"
```

Đây là **ví dụ giả định**. Không tự điền `verified` cho một tiêu chí chưa test. Ghi `unknown` và risk owner nếu còn khoảng trống.

## 64. Chỉ số vận hành cảnh báo

Các metrics có thể dùng:

- Event occurrence → detection time.
- Detection → notification delivered.
- Delivered → acknowledged.
- Acknowledged → triage started.
- Evaluation success/error rate.
- Telemetry ingestion lag, drops, completeness.
- Percentage of alerts assigned to valid owner.
- False positives trên corpus đã triage.
- No-data detection time.
- Time to restore failed alert pipeline.
- Retest pass rate after deployments.

Mục tiêu phải dựa trên risk/incident process, không dùng một SLA chung cho mọi tổ chức. **Nhanh nhưng sai hoặc không actionable** không phải chất lượng tốt.

## 65. False-positive triage phải giữ coverage

Khi alert ồn:

1. Xác minh signal và rule ID.
2. Kiểm source/field/parser/context.
3. Phân biệt code samples, literal HTML và malformed data.
4. Xác minh guard đã reject hay sink bị truy cập.
5. Tìm đường khác tới sink trước khi suppress.
6. Viết negative fixture.
7. Tune rule theo route/field/semantics.
8. Review risk trước khi silence.
9. Test lại true positive mẫu.
10. Theo dõi sau rollout.

Đừng tắt toàn bộ WAF/SQL/HTML alert families vì một trường tìm tài liệu chứa cú pháp kỹ thuật hợp lệ.

## 66. False-negative review sau incident hoặc pentest

Nếu bug thật không tạo alert:

- Source/worker/alternate ingress chưa instrument?
- SQL/NoSQL/DOM/tool sink chưa model?
- Rule chỉ tìm error trong khi exploit trả 200?
- Thực thi bất đồng bộ diễn ra ngoài time window?
- Telemetry sample/drop hoặc pipeline hỏng?
- Threshold/volume gate che single severe event?
- Label selectors không khớp sau deploy?
- Suppression đang hoạt động?
- Notification route lỗi hoặc không người nhận?
- SAST/DAST chưa bao phủ package/framework?

Thêm positive regression event, sửa instrumentation và chạy lại full path. Không coi “không có alert” là bằng chứng không có lỗ hổng.

## 67. Ma trận owner theo injection family

| Family | Chủ sở hữu đầu tiên | Nhóm hỗ trợ |
|---|---|---|
| WAF signature | AppSec/edge | API owner |
| SQL query anomaly | Security/DB | Repository owner |
| NoSQL operator reject | API/data | ODM owner |
| OS child process | Security/SRE | Converter/worker owner |
| LDAP/XPath/XXE | AppSec | Directory/XML owner |
| XSS/CSP | Frontend security | Product/browser owner |
| Prompt/tool authorization | AI/tool security | Data owner |
| Alert pipeline/no-data | Observability/SRE | Security on-call |
| Cross-tenant data action | Incident lead | DB/privacy/legal |

Ghi người có **ca trực thực**, không chỉ tên một nhóm trên sơ đồ. Rõ ai được containment, ai giữ evidence và ai sửa code.

## 68. Runbook từ alert đến remediation

1. Acknowledge theo policy.
2. Xác minh source, time, rule/version, service/release.
3. Kiểm telemetry health và correlation IDs.
4. Phân loại attempted, blocked, executed, committed hoặc unknown.
5. Xác định impacted action/resource/tenant scope.
6. Nếu có rủi ro tiếp diễn, escalate incident commander.
7. Bảo toàn chứng cứ; không paste raw secrets/payload.
8. Contain endpoint/worker/role/egress theo approval.
9. Đối chiếu DB/queue/process/browser/tool side effects.
10. Sửa parameterization, safe query DSL, safe DOM/template hoặc tool guard.
11. Chạy regression và staged deployment.
12. Cập nhật rule/negative fixture nếu cần.
13. Ghi missing evidence và residual risk.
14. Đóng case theo owner/incident policy.

Không dùng alert làm cớ thử payload phá hoại trên production.

## 69. Bảo vệ evidence trong alerts

Alert có thể gián tiếp chứa token, cookie, signed URL, khách hàng, filenames, raw SQL bind values hoặc prompt/tool context.

Hạn chế:

- Redacted summary trong pager.
- Restricted artifact store và safe viewer.
- Evidence ID thay raw body.
- Need-to-know access, audit và retention.
- Structured fields có provenance.
- Bounded context/stack traces.
- Không đưa raw payload vào metric labels.
- Thận trọng với log/HTML/prompt injection trong dashboard/AI summarizer.
- Nếu cần legal/privacy review, chia sẻ đúng quyền và scope.

Một hệ thống cảnh báo bảo mật **không được tạo thêm data exposure** chỉ vì ghi quá nhiều.

## 70. Quyết định khi gate chưa đạt

Khi alert pipeline thiếu control:

1. Chỉ ra chính xác missing source/rule/route.
2. Đánh giá tính nghiêm trọng theo protected action.
3. Quyết định block release, rollback hoặc exception theo thẩm quyền.
4. Thiết kế compensating control có hiệu lực rõ.
5. Gắn owner, approval, deadline, expiry.
6. Kiểm các route/worker có cùng gap.
7. Không tự ghi PASS cho test chưa chạy.
8. Sau khi sửa, chạy lại end-to-end.
9. Lưu evidence và bài học cho release sau.

Không nên giả vờ “WAF đã có” là đủ cho DB audit/tool authorization gap của một action nhạy cảm.

## 71. Case study 1: WAF rule chỉ log, không chặn

**Tình huống giả định:** Nhóm release nói đã bật WAF SQLi. Thực tế rule ở chế độ detect-only và chỉ ghi ticket, không có on-call cuối tuần.

Kiểm:

- Effective WAF mode trên route/region.
- Event matching và forwarding tới backend.
- False-positive cases trên search text hợp lệ.
- SIEM alert criteria.
- Delivery, ack, backup coverage.

Khắc phục: ghi đúng detect-only, cấu hình escalation theo risk, xem xét enforcement có kiểm thử và rollout, giữ backend binding/allowlists riêng.

**Bài học:** rule tồn tại, bảo vệ edge và xử lý cảnh báo là ba trạng thái khác nhau.

## 72. Case study 2: SQL raw query vẫn trả 200

**Tình huống giả định:** Có raw `ORDER BY` interpolation từ user sort key trong một report path. Rule chỉ kiểm HTTP 5xx; các response vẫn trả 200.

Phân tích:

- Zero 5xx không chứng minh SQL an toàn.
- Source/sink dataflow cần SAST/integration tests.
- Query shape và identifier mapping cần kiểm.
- DB role, tenant authorization, actual results cần đối chiếu.
- Alert nên xem query policy violations chứ không chỉ exception count.

Sửa bằng server-owned sort mapping và bound scalar values. Không tuyên bố có data theft nếu chưa có audit chứng minh.

## 73. Case study 3: NoSQL schema reject gây pager flood

**Tình huống giả định:** Sau rollout DTO mới, đối tác gửi trường search legacy. Rule page mọi `unknown field` và hàng nghìn alerts xuất hiện.

Cách xử lý:

- Phân loại lỗi contract vs nested operator risk.
- Giữ strict DTO/approved query builder.
- Alert thresholds dựa route, count/ratio/volume.
- Một invalid field thông thường gửi triage queue thay vì pager.
- High-confidence unauthorized operator path có policy riêng.
- Thêm negative tests với legitimate input.
- Cập nhật partner contract và theo dõi rollout.

**Bài học:** alert quá ồn làm giảm khả năng phát hiện thật.

## 74. Case study 4: worker XML không gửi telemetry

**Tình huống giả định:** API có XML rejects, nhưng queue worker dùng parser khác và exporter worker mất sau deploy. Dashboard ghi zero security alerts.

Cần:

- Inventory worker là expected source.
- No-data theo workload, không chỉ API.
- Kiểm DTD/external resolution và worker file/network grants.
- Correlate job IDs, retries và effects.
- Test parser reject với dummy input trong sandbox.
- Đừng kết luận không có XXE/DoS từ mất log.

**Bài học:** zero alerts và no-data là hai trạng thái khác nhau.

## 75. Case study 5: stored XSS report đến sai team

**Tình huống giả định:** Admin UI có raw HTML sink. CSP reports chỉ gửi về team frontend backlog, không có security escalation.

Khắc phục:

- Kiểm CSP Report-Only hay enforce.
- Xem DOM sink, stored content provenance và browser outcomes.
- Sửa safe text rendering hoặc sanitizer theo policy.
- Route admin-sensitive events tới AppSec/frontend on-call.
- Chặn alert flood bằng grouping.
- Giảm PII trong CSP/log data.
- Test delivery tới đúng người và reviewer.

**Bài học:** có signal nhưng không đúng owner vẫn là alert không vận hành được.

## 76. Case study 6: model đề xuất export nhưng policy Deny

**Tình huống giả định:** Retrieved document có chỉ dẫn yêu cầu export. Model đề xuất tool call; policy Deny và executor không thực hiện. Dashboard gọi là “confirmed data leak”.

Sửa:

- Event schema tách proposal, policy decision, execution, side effect.
- Triage attempts khác confirmed impact.
- Alert quan trọng khi Deny nhưng vẫn có effect hoặc resource sai quyền được xử lý.
- Tool authorization độc lập với model.
- Giữ operation IDs và bounded evidence.
- Kiểm trong sandbox bằng synthetic instruction-like document.

**Bài học:** đừng biến model output thành kết luận về hành động đã xảy ra.

## 77. Case study 7: rule firing nhưng không ai nhận pager

**Tình huống giả định:** Alert unexpected OS child process firing đúng; Pager integration gửi lịch trực cũ, không có backup.

Cần:

- Kiểm active rotation và primary/backup.
- Chạy routing drill có test ID phân biệt sự cố thật.
- Kiểm ack và fallback escalation.
- Xác minh người trực có evidence link/runbook access.
- Đo time fired→delivered→acknowledged.
- Có ownership cho process/runtime containment.
- Không yêu cầu người trực chạy lại command đáng ngờ.

**Bài học:** trạng thái `firing` chưa đủ để khẳng định alert sẵn sàng.

## 78. Checklist production “Đã có alert”

### Coverage

- [ ] Critical untrusted sources và interpreter sinks đã inventory.
- [ ] SQL/NoSQL/OS/LDAP/XPath/SSTI/XSS/tool signals phù hợp đã định nghĩa.
- [ ] WAF match, guard outcome và impact evidence được phân biệt.
- [ ] Authz, tenant scope và protected side effects có event/audit.
- [ ] Worker/queue/stored content/alternate ingress được xem xét.
- [ ] DoS/resource budgets có telemetry nếu cần.

### Rules

- [ ] Rule ID/version, selectors, windows, thresholds có owner.
- [ ] Minimum volume cho rate/ratio rules.
- [ ] Severe one-off events không bị volume gate che.
- [ ] False-positive and known-bug fixtures có scope phù hợp.
- [ ] Alerts đang active ở đúng deployment/release.
- [ ] Silences có lý do, phạm vi hẹp và expiry.
- [ ] Payload/secrets/PII không nằm trong labels.

### Health and routing

- [ ] Ingestion/exporter/collector health đang đo.
- [ ] No-data khác zero, partial source coverage được đánh dấu.
- [ ] Expected region/replica/worker telemetry được kiểm.
- [ ] Correlation ID do trusted source phát.
- [ ] Primary/backup on-call và escalation đã kiểm.
- [ ] Alert delivery/ack có test.
- [ ] Runbook/evidence links truy cập được.

### Release evidence

- [ ] Safe detector test đi qua source→rule→notification.
- [ ] Routing-only test được ghi riêng.
- [ ] Có review sau framework/route/metric/config change.
- [ ] Có release ID, UTC timestamp, tester, approval và result.
- [ ] FAIL/UNKNOWN/N/A/exception có rationale/owner/deadline.
- [ ] Không dùng alert thay bản sửa injection tại sink.
- [ ] Post-incident coverage gaps được chuyển vào regression backlog.

## 79. Bài tập thực hành: đánh giá alert gate của một service

Hệ thống giả định:

```text
Public search API
  → strict JSON DTO
  → SQL/NoSQL repository
  → async export worker
  → object storage

Admin UI
  → stored profile text
  → DOM renderer

AI assistant
  → external document
  → protected export tool
```

Đã có WAF managed rule, HTTP 5xx dashboard và một chat security channel. Team nói “đã có alert”.

### Yêu cầu

1. Chỉ ra những controls nào đã chứng minh, những controls còn assumed.
2. Liệt kê năm injection-specific signals cần thiết.
3. Thiết kế no-data alert cho export worker.
4. Định nghĩa event `policy Deny` nhưng tool vẫn thực thi.
5. Phân biệt input blocked với unauthorized read confirmed.
6. Thiết kế rule threshold cho schema rejects tránh pager flood.
7. Xác minh admin DOM/CSP alerts có đúng routing.
8. Xác định primary/backup và ack drill.
9. Lập evidence package gồm release, versions, timestamp, result.
10. Đề xuất go/no-go kèm exception workflow cho gaps.

### Tiêu chí đạt

Không đồng nhất WAF/5xx với full coverage; có sources/sinks, no-data, on-call, safe testing, privacy và decision owner. Chỉ đánh PASS khi có bằng chứng; phần thiếu ghi UNKNOWN/FAIL và action rõ ràng.

## 80. Tổng kết

Trong checklist production, **“Đã có alert” phải được kiểm chứng bằng luồng phát hiện và phản hồi hoạt động**, không chỉ bằng một rule được khai báo hoặc dashboard đang xanh.

Sáu nguyên tắc:

1. **Chọn signal theo threat model:** mỗi loại SQL/NoSQL, command, LDAP/XPath, template/HTML và prompt/tool có ranh giới riêng.
2. **Không nhầm signal với impact:** attempted, blocked, executed, committed và unknown cần có bằng chứng khác nhau.
3. **Giám sát sức khỏe telemetry:** source silence, partial coverage và alert engine failure không được diễn giải là zero findings.
4. **Đảm bảo nhận và xử lý:** rule firing, notification, acknowledgement, backup và runbook tạo thành một hệ thống.
5. **Đo chất lượng:** threshold, false positive/negative, bounded cardinality, privacy và synthetic drills.
6. **Kiểm sau thay đổi:** release, parser, route, rule label, worker và tool mới có thể phá detection dù code nghiệp vụ vẫn chạy.

Chu trình nghiệm thu:

```text
Inventory source-to-sink risks
  → define trustworthy detection events
  → deploy and verify active rules
  → monitor no-data and coverage
  → exercise safe source-to-rule-to-pager path
  → confirm owner, ack, backup and runbook
  → record proof, gaps and exceptions
  → tune, revisit and retest after changes
```

Mục tiêu cuối cùng không phải tạo thật nhiều cảnh báo hay giữ màn hình luôn xanh, mà là **phát hiện được những dấu hiệu injection quan trọng và chuyển chúng thành hành động bảo vệ đúng người, đúng thời điểm, có bằng chứng — đồng thời nhận biết rõ khi hệ thống quan sát đang thiếu dữ liệu hoặc đường gửi cảnh báo đã hỏng**.
