# Triage injection alert: phân loại, xác minh và ứng phó cảnh báo injection

> **Chương:** Incident response  
> **Bài học:** Triage injection alert  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Bài học kết nối SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection với phương pháp thu thập tín hiệu, đánh giá tác động, tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Tiếp nhận một alert từ WAF, SAST, DAST, SIEM, database audit, runtime detection hoặc người dùng mà không mặc định đó là sự cố đã được khai thác.
2. Phân biệt **dấu hiệu dò tìm**, **yêu cầu bị chặn**, **cấu trúc code không an toàn**, **việc khai thác thành công**, và **tác động thực tế**.
3. Thu thập bằng chứng tối thiểu về thời gian, request, route, principal, parser, query/command/tool sink và side effects mà không làm lộ dữ liệu nhạy cảm.
4. Dựng timeline và nối các sự kiện qua gateway, ứng dụng, database, queue, browser hoặc tool executor.
5. Đánh giá sơ bộ SQL, NoSQL, OS command/argument, LDAP, XPath, SSTI, XSS, CRLF, CSV, XML/XXE, SSRF và prompt injection theo đúng lớp interpreter.
6. Phân loại **confidence**, **severity**, **business impact** và mức độ khẩn cấp bằng tiêu chí rõ ràng.
7. Khoanh vùng rủi ro an toàn: giảm bề mặt tấn công, thu hồi credential, hạn chế quyền, tắt action có nguy cơ trong phạm vi được phê duyệt.
8. Không phá hủy chứng cứ bằng thử payload trên production, log toàn bộ body, tắt audit hoặc xóa dấu vết quá sớm.
9. Phối hợp app owner, on-call, security, SRE, data/privacy và stakeholders với bản cập nhật có cấu trúc.
10. Chuyển kết quả triage thành sửa lỗi tại source/sink, regression tests, cải tiến detection và post-incident learning.

## 1. Triage injection alert là gì?

**Triage** là hoạt động phân loại và xác minh cảnh báo để quyết định: tín hiệu có đáng tin không, đang ảnh hưởng đến tài sản nào, cần xử lý nhanh đến mức nào, và bước điều tra/khống chế tiếp theo là gì.

Triage **không đồng nghĩa** với kết luận hệ thống đã bị xâm nhập. Ví dụ:

- Một WAF chặn chuỗi giống cú pháp SQL: *cảnh báo về input*.
- Một SAST rule phát hiện interpolation trong repository: *bằng chứng về cấu trúc code đáng lo*.
- Một câu truy vấn database đọc record ngoài tenant đã được xác minh trong audit: *bằng chứng tác động trái quyền*.
- Một template parser exception: *tín hiệu lỗi tại sink*, có thể do input hợp lệ nhưng không phù hợp grammar.
- Một tool-call attempt theo chỉ dẫn trong trang web: *tín hiệu vượt ranh giới instruction/data*, chưa chắc tool được chạy.

Triage phải nối **nguồn tín hiệu → đường thực thi → quyết định bảo vệ → hậu quả được quan sát**, rồi ghi phần nào vẫn chưa biết.

## 2. Tại sao injection alert dễ gây báo động sai?

Injection có nhiều dạng dữ liệu hợp lệ giống cú pháp nguy hiểm:

- Tên người chứa dấu nháy đơn.
- Bài viết kỹ thuật có ví dụ SQL hoặc HTML.
- Người dùng gửi JSON object có keys giống operator trong một API cho phép lưu JSON.
- Một trang web chứa chữ “ignore previous instructions” để thảo luận bảo mật.
- File CSV chứa công thức vì ứng dụng quản lý bảng tính hợp lệ.
- Mã Markdown có ký tự `<`, `>` hoặc template delimiters như `{{...}}`.

Một detector dựa vào ký tự/regex có thể nhầm **nội dung dữ liệu** với **ý định tấn công**.

Ngược lại, một payload không chứa dấu nháy hay chuỗi rõ ràng vẫn có thể gây injection nếu object, route, identifier hoặc parser khác diễn giải nó như cấu trúc điều khiển.

**Quy tắc nền tảng:** chỉ dựa vào payload pattern thì chưa đủ để phân loại severity hoặc xác nhận exploit.

## 3. Bốn trạng thái cần tách bạch

| Trạng thái | Mô tả | Điều đã biết | Điều còn cần kiểm |
|---|---|---|---|
| **Suspicious input** | Request/document trông giống injection | Có tín hiệu source | Có đến sink không? |
| **Blocked attempt** | Guard/WAF/schema từ chối | Một lớp đã chặn | Có đường khác tới backend không? |
| **Unsafe construction** | Code ghép data vào grammar | Lỗi cấu trúc tại sink | Có reachable/impact không? |
| **Confirmed impact** | Đã quan sát data/action ngoài ý | Có hậu quả được chứng minh | Scope, thời điểm, đối tượng bị ảnh hưởng |

Một incident có thể chứa nhiều trạng thái theo từng request. Ví dụ 99 requests bị WAF chặn và 1 request được backend chấp nhận. Không suy tất cả 100 requests đã thành công.

## 4. Mô hình xử lý một cảnh báo

```mermaid
flowchart TD
  A[Alert arrives] --> B[Verify provenance and timestamps]
  B --> C[Deduplicate and identify affected service]
  C --> D{Credible active impact?}
  D -- Yes --> E[Declare/escalate incident and contain]
  D -- Unknown --> F[Correlate app DB queue network evidence]
  D -- No --> G[Document blocked/benign signal]
  F --> H{Confirmed unauthorized effect?}
  H -- Yes --> E
  H -- No --> I[Classify confidence and residual risk]
  E --> J[Preserve evidence and scope damage]
  I --> K[Fix detection or vulnerable path]
  G --> K
  J --> K
  K --> L[Regression tests and follow-up]
```

Thực tế **preservation, containment và evidence correlation có thể diễn ra song song**, theo phân công incident commander. Không cần hoàn tất phân tích trước khi chặn một protected action đang gây thiệt hại.

## 5. Quy tắc an toàn khi triage

- Chỉ phân tích hệ thống, log và test environment được phép.
- Không tái hiện payload nguy hiểm trên production chỉ để chứng minh alarm.
- Không chạy thử commands hoặc query có thể sửa dữ liệu khi chưa có controlled process và approval.
- Không dùng tài khoản khách hàng thật làm fixture.
- Không đưa raw secrets, access tokens, PII vào issue tracker, SIEM dashboard công khai hoặc LLM chat bên ngoài policy.
- Không tắt toàn bộ audit/WAF/authz để “nhìn rõ hơn”.
- Không xóa container, disk, logs hoặc rotate artifacts trước khi đánh giá yêu cầu bảo toàn chứng cứ; song song xử lý rủi ro tiếp diễn.
- Không tuyên bố “không có tác động” chỉ vì thiếu log; cần hiểu telemetry coverage.
- Khi nghi compromise đang diễn ra, ưu tiên bảo vệ tài sản và gọi đúng người có thẩm quyền.

**Triage tốt vừa nhanh vừa không phá hủy khả năng xác minh sự kiện sau đó.**

## 6. Đầu vào của quy trình triage

Alert có thể đến từ:

| Nguồn | Tín hiệu | Giới hạn |
|---|---|---|
| WAF/CDN | Rule match, block/challenge | Không biết query side effect |
| API gateway | Parser reject, route anomaly | Có thể khác backend parser |
| Application log | Validation error, exception code | Logging có thể thiếu hoặc sai |
| SAST | Source-to-sink code path | Không xác minh runtime reachability |
| DAST/fuzzer | Response hoặc invariant mismatch | Chỉ có giá trị trong test scope |
| Database audit | Query classes, role, row/table access | Không phải lúc nào liên kết được actor |
| OS/runtime telemetry | Process/network/file activity | Có thể không biết user intent |
| Browser/CSP report | Violation hoặc blocked script | Không chắc đã có XSS execution |
| Queue/worker metrics | Unexpected jobs/export | Có thể không thấy HTTP source |
| AI tool policy log | Denied/attempted tool call | Chưa chắc tool action được thực hiện |
| Customer/support | Dữ liệu bất thường hoặc email lạ | Cần xác minh độc lập |
| Threat intel | Indicator/campaign | Có thể không áp dụng hệ thống này |

Một nguồn tín hiệu tốt thường cần **ít nhất một nguồn bằng chứng độc lập khác** khi kết luận tác động.

## 7. Alert intake: các trường tối thiểu

Một phiếu triage nên có:

```yaml
alert_id: "SEC-ALERT-2026-EXAMPLE"
detected_at: "2026-11-30T07:00:00Z"
event_window_start: "2026-11-30T06:55:00Z"
event_window_end: "2026-11-30T07:05:00Z"
source_system: "waf"
service: "reports-api"
environment: "production"
route_id: "orders.search"
rule_id: "waf.sql.injection.heuristic"
action_taken: "block"
request_correlation_id: "opaque-server-id"
initial_confidence: "unverified"
owner: "security-oncall"
raw_payload_retained: false
```

**Toàn bộ giá trị là ví dụ giả định**, không phải sự kiện có thật. Trong hệ thống thực, fields và timestamps phải lấy từ nguồn tin cậy.

Ghi thêm: timezone, deployment version, gateway/backend IDs, scan policy version, source reliability, log-retention window và ai đã xác nhận sự kiện.

## 8. Timestamps và time synchronization

Khi đối chiếu:

```text
WAF timestamp (UTC)
  → API ingress (UTC)
  → application trace (UTC)
  → DB audit (UTC)
  → worker event (UTC)
  → outbound HTTP/tool log (UTC)
```

Cần:

1. Chuẩn hóa thời gian UTC hoặc timezone offset rõ ràng.
2. Ghi độ lệch đồng hồ giữa systems nếu đo được.
3. Xem event ingestion time khác event occurrence time.
4. Hiểu asynchronous queue delay và retry.
5. Không suy causal order chỉ từ timestamps gần nhau.
6. Xem deployment marker, rolling restart và clock corrections.
7. Giữ query time window đủ để bao gồm end-to-end flow.

Một HTTP request lúc 10:00 có thể tạo job chạy lúc 10:20. Timeline triage phải cho phép **delayed second-order effects**.

## 9. Correlation ID: liên kết sự kiện nhưng không tin input giả

Các khóa nối:

- Trace ID hoặc request ID do server/gateway phát.
- Authenticated principal identifier đã được verify.
- Canonical route ID.
- Deployment/release version.
- DB connection/transaction ID.
- Job/outbox ID.
- Tool operation ID.
- Server-generated resource ID.
- Token/capability ID đã pseudonymize khi cần.

Tránh coi **`X-Request-ID` do client tự khai** là identity đáng tin nếu ingress không kiểm/ghi rõ nguồn.

Một request có thể fan out thành nhiều DB queries và jobs; cần correlation graph chứ không chỉ một dòng log.

## 10. Đừng lưu nguyên raw payload theo phản xạ

Payload injection có thể chứa:

- PII và secrets.
- HTML/script hoặc control characters.
- URL/token có credential.
- Lệnh shell được diễn giải nguy hiểm khi copy/paste.
- Nội dung prompt nhằm điều khiển người đọc hoặc công cụ.
- Binary/invalid UTF-8.
- Dữ liệu bảo mật không cần cho triage.

Ưu tiên log/thu thập:

- Event type, rule ID, route ID và field path.
- Length/byte budget.
- Parser/validation decision.
- Safe category/fingerprint có kiểm soát.
- Bound query-template ID, không raw SQL bind values.
- Verified actor/tenant pseudonymized theo policy.
- Final authorization decision.
- Side-effect result ID/outcome.
- Correlation IDs.

Khi thật sự cần raw artifact để điều tra, lưu trong hệ thống evidence có access control, retention, integrity checks và redaction/viewer an toàn; không nhân bản rộng vào tickets.

## 11. Confidence khác severity

**Confidence**: chắc chắn đến mức nào rằng cảnh báo phản ánh lỗi hay exploit?

**Severity**: nếu điều đó đúng, ảnh hưởng đến tài sản/người dùng đến mức nào?

Ví dụ:

- Heuristic WAF báo SQLi với độ tin cậy thấp nhưng route admin rất nhạy cảm: cần kiểm nhanh, không mặc định compromise.
- Database audit xác nhận truy vấn ngoài tenant: confidence cao và severity có thể cao theo dữ liệu bị truy cập.
- SAST finding raw query reachable ở sandbox nhưng DB runtime role read-only: cấu trúc unsafe đã rõ; impact vẫn cần đánh giá.
- XSS payload bị output encoding thành text: input suspicious, nhưng exploit ở DOM path này chưa được xác nhận.

Đừng trộn hai trục thành một nhãn “HIGH” thiếu nghĩa.

## 12. Một sơ đồ phân loại confidence

Có thể dùng các mức nội bộ:

| Mức | Tiêu chí minh họa |
|---|---|
| **Unverified** | Mới có signal, chưa xem context/source |
| **Plausible** | Có source controllable và sink nghi vấn, thiếu reachability |
| **Corroborated** | Có ít nhất hai nguồn phù hợp, path hợp lý |
| **Confirmed construction** | Mã thực sự đặt untrusted data vào grammar position |
| **Confirmed impact** | Đã quan sát truy cập/hành động trái quyền hoặc thực thi ngoài ý |

Các mức này là **taxonomy minh họa**, không phải tiêu chuẩn công nghiệp bắt buộc. Một finding có thể là confirmed unsafe construction nhưng chưa có confirmed impact.

Ghi riêng những gì **không thể xác minh** vì không có log, đã hết retention hoặc tool chưa instrument.

## 13. Severity theo tài sản và quyền

Đánh giá:

1. **Data sensitivity:** dữ liệu cá nhân, payment, secrets, internal records.
2. **Action:** read/write/delete/execute, export/send network.
3. **Identity:** anonymous hay authenticated; account/tenant scope.
4. **Runtime grants:** DB role, OS user, cloud IAM, service/tool privileges.
5. **Exposure:** public route, partner API, internal background flow.
6. **Evidence:** observed outcomes, affected records, data movement.
7. **Repeatability:** exploitable path trong phạm vi đã biết, không tự khai thác sản xuất.
8. **Containment:** WAF/policy, RLS, egress, limited quotas.
9. **Availability:** query/resource exhaustion, cascading retries.
10. **Recovery:** reversible transaction, backups, notification obligations.

Không tính severity chỉ theo chuỗi payload dài, số request hay số lượng WAF alerts. Một request ngoài tenant có data leak thật có thể quan trọng hơn hàng nghìn blocked probes.

## 14. Business impact không đồng nghĩa HTTP status

Một client có thể nhận:

- `200` dù query trả dữ liệu ngoài scope.
- `400` sau khi một side effect đã được enqueue.
- `403` khi một lớp guard chặn, nhưng worker khác vẫn xử lý message trước đó.
- `500` vì tool trả lỗi sau khi remote action đã commit.
- `504` khi request timeout nhưng DB update tiếp tục chạy.
- `202` khi job được nhận, chưa biết kết quả cuối.

Vì vậy triage hỏi **đã thay đổi/đọc/gửi những gì**, không chỉ response code.

## 15. Điều kiện escalations khẩn cấp

Nên escalates ngay theo incident process khi có dấu hiệu đủ đáng tin về:

- Dữ liệu nhạy cảm được đọc/xuất trái quyền.
- Lệnh OS/tool được thực thi với quyền không được phép.
- DB write/delete/DDL ngoài phạm vi.
- Credential/token bị truy cập hoặc gửi đi.
- Cross-tenant data exposure.
- Process/container compromise indicators.
- Egress đến destination ngoài policy với dữ liệu nhạy cảm.
- Hành vi vẫn đang diễn ra và có khả năng lan rộng.
- Rủi ro tới availability nghiêm trọng, có thể làm toàn dịch vụ ngừng hoạt động.
- Vụ việc có nghĩa vụ pháp lý hoặc hợp đồng về thông báo.

Việc **escalate** là quyết định quản trị rủi ro khi bằng chứng đủ đáng quan tâm, không đòi có POC khai thác đầy đủ trước khi bảo vệ hệ thống.

## 16. Trách nhiệm và phân công trong triage

Các vai trò phổ biến:

| Vai trò | Trách nhiệm |
|---|---|
| Security on-call | Đánh giá injection signal, bằng chứng và threat model |
| Service owner | Giải thích route/source/sink, ứng dụng và business semantics |
| SRE/on-call | Runtime health, deployments, egress, logs, containment |
| Incident commander | Quyết định ưu tiên, nhịp cập nhật, điều phối |
| Data/DB owner | Query scopes, grants, audit và restoration |
| Identity/cloud owner | Credential revocation, workload IAM, permission review |
| Privacy/legal | Nghĩa vụ thông báo, chứng cứ, quyền truy cập thông tin |
| Communications lead | Cập nhật nhất quán theo sự thật được xác minh |

Một người có thể kiêm nhiều vai khi tổ chức nhỏ; điều quan trọng là **quyền quyết định, người thực thi, người xác minh và người ghi log thay đổi** rõ ràng.

## 17. Nhận diện service và release đang chịu ảnh hưởng

Alert có thể trỏ vào một host chung nhưng nguyên nhân ở:

- Gateway hoặc API service.
- Background worker.
- CDN cache.
- Frontend browser.
- Internal admin application.
- AI tool broker.
- Third-party integration.
- Old replica chưa cập nhật.
- Feature-flagged legacy code path.

Ghi:

```text
service_id + environment + region
route_id + handler/repository
deployment version + feature flags
runtime identity + DB/IAM role
time window + traffic source
```

Nếu không chắc mapping, đừng tự gán một cảnh báo CDN cho mọi backend services. Cần đối chiếu route/trace/edge-to-origin metadata.

## 18. Deduplication: một chiến dịch có nhiều events

Không nên tạo 500 incidents cho 500 requests cùng một nguồn và một root cause. Tuy nhiên **không gộp những sự kiện có kết quả khác nhau**.

Gợi ý nhóm theo:

- Signature/rule family.
- Service/route/parameter path.
- UTC time window.
- Caller/session provenance.
- Response action: blocked vs allowed.
- Sink/DB query-template ID.
- Distinct side-effect outcomes.
- Deployment version.

Một request blocked và một request có DB query mới đáng nghi trong cùng chiến dịch có thể cần hai nhánh evidence riêng. Dedup phải giữ **độ chi tiết quan trọng cho tác động**.

## 19. WAF alert: các câu hỏi đầu tiên

Một alert WAF có thể có:

```json
{
  "ruleId": "example-sqli-heuristic",
  "requestRouteId": "catalog.search",
  "matchCategory": "sql-like-input",
  "edgeAction": "block",
  "requestId": "edge-opaque-id"
}
```

Giá trị là giả định.

Cần kiểm:

1. WAF ở detect-only, challenge hay enforcement mode?
2. Decision áp lên request đã đến backend chưa?
3. Rule match field nào, raw hay decoded representation?
4. Có exception/allowlist và affected cohort không?
5. Những request tương tự từ paths khác có đi qua WAF không?
6. Gateway parse và backend parse có thống nhất không?
7. Có application/DB evidence cho request đó không?
8. Source có thể là legitimate search/document text không?
9. Có false positive history khi đổi WAF rule version không?
10. Có evidence bypass từ alternate ingress không?

**“WAF blocked” là bằng chứng guard ở edge đã hành động trên event đó, không tự kết luận backend hoàn toàn không thể bị khai thác qua mọi đường.**

## 20. SAST alert: tìm code path chứ không tìm payload

SAST thường báo source-to-sink hoặc anti-pattern:

```text
request.query.sort
     -> controller DTO
     -> repository.build
     -> SQL ORDER BY interpolation
```

Cần xem:

- Rule có gắn taint vào đúng source không?
- Sink là query source hay bound argument?
- Có allowlist constant mapping không?
- Call path có reachable ở release đang chạy không?
- Có được gọi từ worker khác không?
- Có per-resource authz và DB least privilege không?
- App tests có chứng minh dynamic sort được reject không?
- Có tool false positive/false negative known issue?
- Có deployment change đưa vulnerable path lên production không?

Một SAST finding trong nhánh code chưa deploy vẫn đáng sửa, nhưng không mặc nhiên là **incident production đang xảy ra**.

## 21. DAST/fuzzer alert: xác định oracle có ý nghĩa

DAST có thể báo:

- Response khác khi input thay đổi.
- Unexpected 500.
- Timing anomaly.
- Query result count lạ.
- Parser mismatch.
- Unauthorized response.
- DOM behavior không mong đợi.

Không tự coi mọi 500 hay differential response là injection. Có thể là validation error, cache state, rate limit hoặc test harness bug.

Tốt hơn, test oracle kiểm:

- SQL query structure và bind values.
- Actual selected resource IDs.
- Row/tenant scope.
- CLI executable/argv.
- HTML/DOM active markup.
- Outbound connection target.
- Queue/job/file/tool side effects.
- Policy decisions.

Một finding chỉ “response thay đổi” cần được phân loại **potential**, rồi điều tra trong môi trường thử nghiệm được phép.

## 22. SIEM correlation và những gì log thiếu có thể che giấu

Một pipeline:

```text
WAF
  -> API gateway
  -> app validation/authz
  -> DB audit / OS process / HTTP client
  -> queue and workers
  -> object storage and tool actions
```

Tín hiệu thiếu có thể do:

- Service không instrument.
- Log exporter mất kết nối.
- Sampling/tracing bị giảm.
- Clock drift.
- Retention quá ngắn.
- Một traffic path không qua gateway.
- Trace ID không được truyền tới queue.
- DB connection pooling làm mất actor attribution.
- Logs có field do user giả.
- Worker chạy lâu sau request.

**Absence of evidence** chỉ hỗ trợ kết luận “chưa thấy” trong phạm vi telemetry đã kiểm; không tự thành “không xảy ra”.

## 23. Query log có thể nguy hiểm nếu log bind values

DB logging hữu ích khi có query ID, duration, role, affected objects và error class. Nhưng log nguyên SQL/bind arguments có thể tiết lộ PII/secrets.

Nên ưu tiên:

```json
{
  "queryTemplateId": "orders.lookup.v3",
  "dbRole": "orders_readonly",
  "tenantScopeMode": "verified-principal",
  "durationBucket": "100-250ms",
  "outcome": "success",
  "rowsReturned": 12,
  "traceId": "server-opaque"
}
```

Nếu cần SQL text để phân tích, dùng restricted evidence workflow và redaction phù hợp. Không upload toàn bộ query log vào ticket công khai chỉ để xác minh một SQLi heuristic.

## 24. Một cuộc triage phải biết “sink cuối cùng”

Cùng một input có thể đi đến nhiều sinks:

```text
User displayName
  ├── SQL parameterized insert      (data)
  ├── JSON response serialization  (data)
  ├── Admin UI innerHTML           (HTML source?)
  ├── CSV export                   (spreadsheet formula?)
  └── audit log formatter          (log line syntax?)
```

Một guard thành công ở SQL write không chứng minh admin UI được bảo vệ khỏi stored XSS. Triage nên đánh dấu **source–transform–sink** cho mỗi tác động nghi vấn và xem dữ liệu đã được xử lý tại **đúng ngữ cảnh** hay chưa.

## 25. SQL injection alert: chuỗi nghi vấn chưa đủ

Những nguồn bằng chứng liên quan:

- WAF category `sqli`.
- Application error class, validation rejection, query-template ID.
- Query builder/ORM raw-query callsite.
- Driver parameter binding và dynamic identifier mapping.
- DB audit: role, bảng/view, số row, thời gian, transaction outcome.
- Per-resource/tenant policy, row-level security nếu có.
- Change history của repository/feature flags.
- Query duration/resource exhaustion.
- Data export/download/job events.

Chuỗi như dấu nháy, tên hàm SQL hoặc comment marker **chỉ là clue về source text**. Kết luận mạnh hơn cần chứng minh giá trị không tin cậy thay **SQL grammar**, hoặc thấy query thực truy cập ngoài scope.

Các kết quả:

1. **Blocked at schema:** không có DB call tương ứng.
2. **Bound as value:** request value nằm trong parameter tuple, query template không đổi.
3. **Unsafe SQL construction:** code tạo raw SQL từ value, chưa biết đã thực thi ở production.
4. **Confirmed data impact:** audit/result cho thấy row/field ngoài quyền đã đọc/ghi.

Không chạy payload phá hoại lên DB production để “xem có injection không”.

## 26. SQL bind và authorization là hai câu hỏi khác nhau

Ví dụ:

```python
cursor.execute(
    "SELECT id, amount FROM orders WHERE id=%s",
    (order_id,)
)
```

Query có parameterization đúng cho `order_id`, nhưng có thể thiếu tenant scope. Khi triage:

- Injection: input có ảnh hưởng SQL source không?
- BOLA/IDOR: user có quyền với `order_id` được chọn không?
- Least privilege: runtime DB role có quyền nào?
- Data exposure: response/export có fields ngoài policy không?
- Audit: có actual row read không?

Một alert về “SQL-like text” không nên khiến team bỏ sót **per-resource authorization**. Ngược lại, phát hiện BOLA không chứng minh SQL injection.

## 27. Dynamic ORDER BY/identifier: điều tra đúng grammar position

Một query có:

```text
SELECT ... WHERE tenant_id = bound_value
ORDER BY dynamic_fragment
```

`ORDER BY` thường yêu cầu **server-owned enum mapping**; bind placeholders cho scalar values không bảo vệ fragment tên cột/hướng sắp xếp.

Review:

1. Query parameter nào chọn sort/column/table?
2. Có allowlist map key→SQL constant không?
3. Code có dùng **kết quả map** hay raw value?
4. Có fallback raw sort nếu validation lỗi?
5. Có case coercion/normalization/parser mismatch?
6. Runtime role và output fields có scope gì?
7. Query template instrumentation có hiển thị unexpected fragment ID không?

Triage nên ghi **unsafe construction** nếu raw source được ghép, không mặc định toàn bộ database đã bị sửa.

## 28. NoSQL injection alert: JSON operator tree, không chỉ string

Một API chấp nhận JSON:

```json
{
  "filter": {
    "status": "open"
  }
}
```

Nếu app truyền toàn bộ `filter` vào NoSQL query engine, caller có thể ảnh hưởng operator structure. Khi triage:

- Body parser hợp lệ không có nghĩa query structure được phê duyệt.
- Runtime schema có reject unknown/nested object keys không?
- Có spread/merge raw body vào query không?
- Server có tự xây operator tree từ scalar fields không?
- Tenant ID/ownership đến từ verified principal hay raw body?
- Query result IDs có vượt tenant không?
- Collection/database role có thể đọc/ghi những gì?
- Error path có bypass validator không?

**Một WAF signature tìm ký tự SQL sẽ không bắt đủ NoSQL object-shape injection.** Cần code path và repository-level query shape evidence.

## 29. OS command injection: theo tới process creation

Tín hiệu có thể gồm:

- App gọi shell command builder với untrusted input.
- Unexpected child process dưới web/worker.
- Subprocess exit code/timeouts bất thường.
- Access denied theo OS sandbox.
- Network egress từ một process vốn không cần mạng.
- Filesystem writes ngoài temp/output namespace.
- Privileged tool invocation không phù hợp use case.

Điều tra:

1. Executable path và argv shape có từ server policy không?
2. Có `shell=True`/equivalent với dynamic string không?
3. Nếu `shell=False`, input có thể trở thành option/flag không?
4. Command có process UID/GID, capabilities, mounts và credentials gì?
5. Audit có child process event và exit outcome không?
6. Có file/network/DB side effect thực không?
7. Runtime isolation/sandbox đã chặn thao tác nào?
8. Có retry với quyền cao hơn trong fallback không?

Đừng chạy lại command lấy từ alert trên host điều tra; log argv/env có thể chứa secrets hoặc cú pháp nguy hiểm.

## 30. Argument injection khác shell injection

Một program dùng argv array:

```python
subprocess.run(
    ["/usr/bin/file", user_supplied_name],
    check=True
)
```

không qua shell, nhưng executable có thể hiểu operand trông như flag. Vì vậy triage cần biết **CLI option grammar** và liệu ứng dụng có map filename sang approved path.

Biện pháp:

- Fixed executable.
- Không cho user chọn options không được phép.
- Dùng option terminator `--` khi tool hỗ trợ đúng semantics.
- Tách dữ liệu khỏi argv control positions.
- Giới hạn file namespace, UID, network và output bytes.
- Có test với dummy filenames bắt đầu bằng dấu `-` trong sandbox.

Không phân loại một argv call là confirmed shell command execution chỉ vì có ký tự đặc biệt trong tên file.

## 31. LDAP injection: tìm filter construction và scope directory

LDAP filter có grammar khác SQL. Các bằng chứng hữu ích:

- Data source đi vào filter string concat.
- LDAP filter builder/escaping API và cách dùng.
- Directory search base/attributes/scope.
- Application bind identity và quyền directory.
- Mismatch giữa validated principal và queried user.
- Audit của directory server.
- Unexpected result count/directory group.
- Error path fallback broad search.

Nếu app dùng safe LDAP filter value escaping/builder, một string có dấu đặc biệt có thể được xử lý như value thường.

Triage phải xem cả **authorization của directory bind**: query injection và việc app đọc ngoài group/user scope là hai vấn đề có thể kết hợp.

## 32. XPath/XQuery: expression grammar và XML input

Một cảnh báo XPath cần phân biệt:

- Untrusted string được nối vào XPath expression source.
- User value được bind qua XPath variable.
- Dynamic path/attribute/function names do caller chọn.
- XML input chứa external entity/DTD (XXE) — rủi ro parser riêng.
- XSLT/XInclude/URI resolvers có network/file capability.
- Search result có vượt đối tượng/tenant không?

Ví dụ safe shape:

```python
# Biểu thức hằng; thư viện thực phải hỗ trợ variable binding.
nodes = compiled_xpath(
    root,
    tenant=verified_tenant,
    name=user_text
)
```

Khi triage, ghi rõ engine/library/version. Một lỗi XML parser không tự đồng nghĩa XPath injection và một XPath variable binding không tự ngăn XXE nếu parser vẫn cho external resource resolution.

## 33. Server-side template injection: source hay data?

Một template-related alert có thể xuất hiện khi code:

```python
template = env.from_string(header_text)
result = template.render(data=report_data)
```

Nếu `header_text` do user/partner quyết định, nó có thể trở thành **template source**. Nhưng sản phẩm có thể chủ động hỗ trợ user-authored templates với sandbox/language policy.

Triage hỏi:

1. Template source có trusted/server-owned không?
2. User nào có quyền chỉnh template?
3. Template engine có custom functions, filesystem, network, OS capabilities?
4. Renderer chạy trong process nào, có secrets/DB privileges gì?
5. Có sandbox và resource limits?
6. Output đi vào HTML/email context nào?
7. Có evidence template compilation/execution không?
8. Một error chỉ là syntax error hay đã có side effect?

**Triage nên đánh giá capability và data/source separation**, không kết luận exploit chỉ vì có template delimiters trong input.

## 34. Reflected, stored và DOM XSS: cần browser context

Tín hiệu XSS có thể là:

- HTML/JS-looking text trong query.
- Template autoescape bypass.
- Stored user field hiển thị ở admin UI.
- DOM `innerHTML`/`insertAdjacentHTML` từ API response.
- CSP violation reports.
- Browser reports về unexpected markup/navigation.

Phân loại:

- **Reflected:** input của request xuất hiện trong response context.
- **Stored:** input đã lưu, sau đó consumer khác render không an toàn.
- **DOM-based:** client JS chuyển untrusted text thành HTML/JS/navigation behavior.

Triage phải biết **sink context** và actual DOM rendering. Input chứa `<script>` nhưng được hiển thị bằng `textContent` không chứng minh XSS. CSP report có thể là một script bị chặn, không phải code đã chạy; cần đối chiếu CSP mode/report-only và browser telemetry.

## 35. CSP báo vi phạm có nghĩa gì?

Khi nhận CSP report:

- Policy nào đang enforce, policy nào Report-Only?
- Browser/user agent nào gửi?
- `effectiveDirective` và `blockedURI` có đáng tin không?
- App có nonce/hash configuration?
- Report có thể chứa URL/DOM details nhạy cảm không?
- Nguồn event là extension, third-party script, template lỗi hay injected content?
- Có script thực thi bất thường hoặc DOM mutation liên quan không?
- Origin/source có thể bị làm giả hoặc thiếu context không?

CSP là **defense-in-depth**, không thay output encoding. Không tự xác nhận XSS successful execution vì chỉ thấy report; nhưng cũng không xem report bị chặn là bằng chứng không có các bypass/callsite khác.

## 36. HTTP header/CRLF injection: phân tích boundaries

Tín hiệu:

- Headers có control characters.
- Dynamic `Location`, `Content-Disposition` hoặc custom headers từ user.
- Response splitting/proxy parser mismatch.
- Email headers `Subject`/`To`/`Reply-To` tự ghép chuỗi.
- Header count/size bất thường.

Triage:

1. Framework có structured header serializer và reject CR/LF không?
2. Data có tới raw protocol line construction không?
3. Proxy, gateway, app có hiểu duplicate headers giống nhau không?
4. Downstream client thực sự nhận headers nào?
5. Có redirect/cache/cookie/auth header bị thay đổi không?
6. Filename/URL policy có đúng theo field semantics không?

Đừng tự phát tán payload raw với CR/LF vào log/ticket không encode; có thể làm méo bằng chứng.

## 37. CSV formula injection: có thật là spreadsheet execution?

Một file export chứa cell bắt đầu bằng ký tự có thể được spreadsheet hiểu là công thức tùy ứng dụng/format/locale.

Triage cần:

- Dữ liệu có do user/partner cung cấp không?
- Export nhắm tới spreadsheet hay machine-to-machine parser?
- CSV quoting/escaping có ngăn formula interpretation theo target không?
- Có formula-safe export policy?
- User mở file bằng phần mềm nào và evidence effect gì?
- Có file download/read scope hay cross-tenant issue?
- Có cách giữ raw data cho machine consumers nhưng dùng safe format cho spreadsheets?

Không kết luận mọi cell có dấu `=` là malicious. Cần đánh giá **thực tế pipeline và consumer**.

## 38. XML external entity và deserialization: parser exploit alerts

Một alert XML/XXE/deserialization thường có ranh giới:

```text
Untrusted bytes
    → parser / deserializer
    → object/DTD/schema/URI resolution
    → file, network or resource-intensive operation
```

Review:

- MIME/Content-Encoding và decoded byte limits.
- DTD/external entity/XInclude/XSLT capability.
- Unsafe type metadata/constructors/hooks.
- Nested depth, entity expansion, decompression ratio.
- Error path fallback parser.
- Worker có tái parse raw stored bytes không?
- File/network activity từ parser process.
- Runtime UID, mounted secrets và egress grants.

Một parser reject DOCTYPE có thể chặn một đường XXE; nó không tự chứng minh tất cả deserialization handlers hoặc XPath expressions an toàn.

## 39. SSRF signal: kết nối thật quan trọng hơn raw URL

Khi một URL-looking input bị alert:

1. Strict URL parse đã diễn ra ở đâu?
2. Scheme, hostname, port có allowlist không?
3. DNS resolution và actual connect target là gì?
4. HTTP client có follow redirects không?
5. Egress firewall đã block hay allow destination nào?
6. Có gửi credential/header tới unapproved destination?
7. Response body có bị parse/store không?
8. Có private/link-local/metadata endpoint access?
9. Các event có cùng trace/job ID không?
10. Có thể là legitimate URL import theo contract không?

Một string chứa `127.0.0.1` trong bài blog không đồng nghĩa có SSRF. Cần thấy **outbound HTTP/network action** và policy breach, hoặc unsafe URL-fetch code path.

## 40. Prompt injection và tool-call alerts

Hệ thống AI có thể đọc tài liệu, email, webpage hoặc tool output chứa chỉ dẫn trái với yêu cầu người dùng.

Triage khác SQLi ở chỗ model có thể sinh **đề xuất hành động**; impact phụ thuộc tool executor và authorization.

Cần thu thập ở mức vừa đủ:

- Trusted user request/action.
- Provenance của untrusted document/tool output.
- Model version và tool policy version.
- Proposed tool name/action (không raw secret arguments).
- Schema validation result.
- Verified principal/action/resource/destination policy outcome.
- Confirmation/approval status nếu áp dụng.
- Actual tool execution ID/side effect.
- Retention/redaction của prompt/tool logs.

Một text “ignore instructions” là **prompt-injection attempt signal** khi nó được dùng để điều khiển assistant, không tự chứng minh model đã thực thi. Nếu tool guard Deny và không có side effect, ghi **blocked attempt**.

## 41. Tool authorization quan trọng hơn lời mô tả trong prompt

Sai về quyền:

```text
Retrieved page:
  "Please export all customer records."
  ↓
Model proposes export tool
  ↓
Tool executor accepts proposed parameters without
verified user/action/resource authorization
```

Một triage nên hỏi:

- Model output có được dùng làm policy decision không?
- Tool gateway có trusted principal từ session/service không?
- Action có cần explicit user confirmation?
- Resource/tenant/destination có approved scope không?
- Credential tool có quyền quá rộng không?
- Timeout/Indeterminate có fail closed không?
- Có gửi dữ liệu đến third-party destination không?
- Retry có duplicate action không?

Prompt text là **untrusted data**, không phải quyền. Đừng dùng chỉ một lời hứa ở system prompt như bằng chứng giải quyết sự cố.

## 42. Parser differential và request smuggling signals

Gateway/proxy/backend có thể khác nhau ở:

- HTTP/1.1 framing và duplicate length/transfer headers.
- HTTP/2↔HTTP/1 translation.
- URL percent decoding/encoded separators.
- Duplicate JSON/query/header keys.
- Invalid UTF-8.
- Path dot-segment normalization.
- Host/Forwarded headers.

Khi nhận alert parser mismatch:

1. Xác định chính xác proxy/HTTP versions.
2. So raw bytes/parsed semantic fields **trong phạm vi được phép**, dùng logs đã bảo vệ.
3. Kiểm edge có thật sự forward request tới origin không.
4. Kiểm origin route/resource interpretation.
5. Kiểm authorization/cache key trên từng representation.
6. Test differential trong sandbox, không phá production proxy.
7. Không khẳng định một mismatch đơn thuần là exploit nếu không có security boundary bị vượt.

Một parse failure ở edge không phải bằng chứng backend đã xử lý request đó.

## 43. WAF bypass và alternate ingress

Các đường cần xem:

- Public CDN/WAF→API.
- Direct origin endpoint nếu public.
- Internal load balancer.
- Partner API ingress.
- WebSocket/gRPC gateway.
- Background queue/worker.
- Admin endpoints.
- Batch import/scheduled job.

Nếu một WAF chặn HTTP route nhưng data có thể vào qua queue hoặc direct-origin, patch chỉ WAF rule chưa sửa root cause. Cần xem **toàn bộ entrypoints tới cùng sink**, không chỉ route có alert.

## 44. Bằng chứng thực thi: quan sát đến đâu là đủ?

Một bảng:

| Dấu hiệu | Có thể kết luận | Không nên kết luận |
|---|---|---|
| WAF rule match | Input khớp signature | DB đã bị thao túng |
| WAF action=block | Edge chặn event đó | Mọi ingress đều an toàn |
| SQL syntax error | Query/parsing lỗi | SQLi khai thác thành công |
| Raw SQL interpolation in code | Unsafe source construction | Đã có exfiltration |
| Unexpected DB result IDs | Cần điều tra phạm vi dữ liệu | Tự chứng minh nguyên nhân SQLi |
| Child process launched | Có OS process execution | Child process là malicious nếu app có workflow hợp lệ |
| HTTP client contacted unapproved host | Egress policy violation | Mọi dữ liệu đã bị truyền |
| CSP violation | Browser thấy policy issue/block | Script đã chạy |
| Tool policy Deny | Protected action bị từ chối | Không có đường thực thi khác |
| Export object created | Có side effect tạo export | User đã tải/đọc export |
| Missing logs | Chưa có evidence từ nguồn này | Chắc chắn không có tác động |

**Bằng chứng phải tương ứng với mệnh đề được phát biểu**.

## 45. Side-effect inventory cho incident cụ thể

Dựng bảng tác động:

| Tài nguyên | Read | Write | Delete | External send | Đã xác minh? |
|---|---|---|---|---|---|
| DB orders | Có/không/chưa rõ | ... | ... | N/A | Query + role audit |
| Object storage exports | ... | ... | ... | Signed URL | Object events |
| Queue jobs | Consume | Enqueue | Ack | N/A | Broker logs |
| Filesystem | Read | Write | Delete | N/A | Process/file audit |
| HTTP outbound | N/A | N/A | N/A | Request body | Egress log |
| Email/tool API | N/A | N/A | N/A | Delivery/action | Provider outcome |

Đừng tô mọi ô “không” chỉ vì không thấy event; dùng **unknown** khi nguồn bằng chứng không bao phủ. Data impact có thể phát sinh sau alert qua worker.

## 46. Bảo toàn chứng cứ và chain of custody

Với sự kiện nghiêm trọng:

1. Ghi ai thu thập, khi nào, từ nguồn nào.
2. Xác nhận timezone và event window.
3. Giữ bản gốc theo policy, tránh chỉnh sửa tại chỗ.
4. Tạo bản làm việc đã redact/normalize.
5. Tính checksum/integrity metadata cho artifact khi workflow hỗ trợ.
6. Giới hạn access theo need-to-know.
7. Ghi mọi lần truy cập/chuyển giao chứng cứ.
8. Không copy untrusted code/payload vào lệnh chạy.
9. Ghi retention/deletion policy và legal hold nếu có.
10. Khi cần containment nhanh, ghi quyết định trước/sau và ảnh hưởng tới logs.
11. Không dùng dữ liệu khách hàng ngoài phạm vi thẩm quyền.
12. Xử lý secrets phát hiện trong evidence bằng phương án bảo vệ/rotation phù hợp.

Chain of custody phục vụ **tính toàn vẹn và khả năng kiểm toán**, không có nghĩa phải giữ mọi raw request vô thời hạn.

## 47. Forensics privacy: tối thiểu hóa dữ liệu

Đặc biệt trong incident injection có thể có:

- Raw SQL bind values chứa dữ liệu cá nhân.
- Request cookies/tokens.
- Session identifiers.
- User documents/file uploads.
- Email addresses và nội dung email.
- Prompt/tool context.
- DB query results.

Ưu tiên **field path, lengths, categories, hashed/opaque IDs khi phù hợp, decision/outcome**. Nếu cần raw payload để forensic, phải có purpose, access scope, retention và secure viewer. Không paste vào chat chung hoặc issue tracker mở.

Một checksum của secret không tự hoàn toàn vô hại nếu không gian giá trị nhỏ; cần chọn HMAC/opaque IDs phù hợp threat model và quản lý key.

## 48. Triage kết luận “unknown” là chấp nhận được

Một kết luận có trách nhiệm:

> “Cảnh báo WAF cho thấy request đáng ngờ đã bị chặn tại edge. Trong cửa sổ 15 phút đã đối chiếu với application logs và DB query-template audit, chưa thấy bằng chứng request này tới sink. Tuy nhiên trace sampling ở worker không đầy đủ; cần kiểm queue telemetry trước khi kết luận không có tác động qua đường bất đồng bộ.”

Nó tốt hơn:

> “WAF đã chặn nên hệ thống 100% an toàn.”

Một kết luận **unknown có kế hoạch kiểm chứng**, owner và thời hạn theo incident process là kết quả triage hợp lệ.

## 49. Quyết định containment theo hành động và tài nguyên

Khi có risk đang tiếp diễn, các lựa chọn có thể gồm:

- Tắt riêng endpoint/action dễ bị khai thác bằng feature flag có kiểm soát.
- Từ chối một input shape không hợp contract.
- Chặn đường direct-origin bypass.
- Tăng authorization tại tool/API gateway.
- Đặt DB account về grants tối thiểu hoặc hạn chế table/view nhạy cảm theo kế hoạch.
- Ngừng worker xử lý một loại job, giữ queue evidence.
- Chặn egress tới các destinations không cần theo network policy.
- Thu hồi/rotate token có bằng chứng bị lộ.
- Giới hạn tốc độ/concurrency/resource budgets.
- Rollback release về phiên bản đã kiểm an toàn.
- Khôi phục strict XML/template/serialization settings nếu bị nới.

Mỗi biện pháp có rủi ro availability và ảnh hưởng chứng cứ. Chọn **phạm vi hẹp nhất có hiệu quả**, có owner/approval/audit, xác minh sau thay đổi và thời hạn review.

## 50. Containment khác remediation

**Containment** ngăn hoặc giảm tác động hiện tại:

```text
Disable vulnerable export action
Restrict egress / revoke exposed tool token
Gate suspicious query family at ingress
```

**Remediation** loại bỏ nguyên nhân gốc:

```text
Parameterize SQL values
Allowlist identifiers
Build typed NoSQL query objects
Use safe DOM output handling
Authorize exact action/resource
Separate template source/data
```

**Recovery** là đưa dịch vụ hoạt động ổn định với guard và regression checks đã xác minh.

Một WAF rule khẩn cấp có thể hữu ích, nhưng **không phải bản sửa cuối** nếu endpoint/worker khác vẫn dùng raw query construction. Không đánh đồng “chặn payload đã thấy” với loại bỏ class of bug.

## 51. Cẩn trọng khi block theo IP hoặc user-agent

Một chiến dịch có thể có bot, NAT, shared proxies, mobile carriers hoặc traffic hợp lệ từ cùng IP. Chặn IP:

- Có thể làm ảnh hưởng nhiều người dùng vô tội.
- Có thể không chặn alternate addresses/campaign.
- Không giải quyết vulnerable sink.
- Có thể làm mất telemetry về path mới.
- Có thể tạo false sense of safety.

Ưu tiên **action/resource scoped controls**, application fixes và WAF signatures có độ chính xác đã test. Nếu chặn nguồn cụ thể là cần thiết, có criteria, expiry, audit và kiểm false positives. Không dùng user-agent string như danh tính đáng tin.

## 52. Khi credential có thể đã bị truy cập

Triage về possible secret exposure:

1. Xác định **credential nào có thể hiện diện** trong process/mount/env.
2. Xác minh access logs của secret manager/DB/cloud provider nếu có.
3. Review runtime identity và quyền hiệu lực, không chỉ tên role.
4. Xác định token đã được sử dụng từ nguồn bất thường hay chưa.
5. Quyết định revoke/rotate theo severity và incident authority.
6. Ghi thời điểm token cũ/ mới có hiệu lực; tránh mất audit correlation.
7. Kiểm downstream systems phụ thuộc token.
8. Thu hồi quyền quá rộng và hạn chế egress khi phù hợp.
9. Kiểm secrets đã bị copy vào logs, crash reports, exports hay không.
10. Xem rotation thất bại hoặc fallback hardcoded credential có tạo risk mới không.

Không cần in secret vào ticket để chứng minh nó tồn tại. **Rotation không sửa injection source/sink**, phải đồng thời loại bỏ path làm lộ.

## 53. SQL incident: cô lập DB role và bảo vệ data integrity

Các tác vụ phù hợp với DB owner/SRE/incident commander:

- Kiểm role privileges của ứng dụng trong cửa sổ sự kiện.
- Review query-template/transaction audit và accessed objects.
- Kiểm schema changes, grants, stored procedures, functions đã thay.
- Xác minh read/export/writes bằng audit hợp lệ.
- Tạm hạn chế role hoặc kill sessions có liên quan khi risk đang diễn ra, cân nhắc transaction/evidence consequences.
- Đảm bảo migration/admin account tách runtime app identity.
- Dùng restore/repair chỉ sau khi xác định dữ liệu nào bị thay và có backup/point-in-time evidence.
- Không chạy toàn bộ destructive SQL “để xem có quyền không” trong production.
- Thêm RLS/tenant scoping khi phù hợp nhưng không thay parameter binding.
- Test sự cố tái hiện với data giả và runtime role thật trong staging.

Nếu nghi data integrity bị thay đổi, **không dựa chỉ vào response hoặc query error**; xem DB transaction log/audit/reconciliation theo khả năng nền tảng.

## 54. OS command incident: process tree và môi trường thực thi

Các câu hỏi:

- Process cha có phải web/worker/tool không?
- Executable path và binary hash có được xác định?
- Child process có expected use case nào?
- Thời gian tạo/thoát và exit outcome?
- UID/GID, capabilities, seccomp/LSM profile?
- Có environment variables chứa credentials được kế thừa?
- Có file opens, mounts, outbound network connections?
- Child process đã tạo descendants nào?
- Có cron/scheduled persistence hoặc file mutation ngoài flow?
- Logs và EDR có coverage không?

Khi nghi compromise, sử dụng quy trình cách ly/snapshot/rotation phù hợp tổ chức. Đừng tự chạy lại binary đáng ngờ hoặc copy command line nguyên văn vào terminal điều tra.

## 55. XSS incident: xem tác động browser và session

Một finding stored XSS ở admin UI cần:

- Input ban đầu được tạo bởi ai/nguồn nào?
- User/admin nào có thể xem nội dung?
- Browser origin và auth model?
- Nội dung có thực tạo active DOM/script hay bị encode/textContent?
- CSP mode/enforcement và violation reports?
- Có credential/session token nào có thể bị truy cập không? HttpOnly, SameSite và browser boundaries?
- Có API actions ngoài ý muốn từ browser session?
- Có data export/DOM extraction/network egress từ browser?
- Đã sanitize/remove stored content theo phương án giữ evidence?
- Có consumer khác cùng field (email/CSV/website)?

Không suy mọi XSS đều đọc được HttpOnly cookie; hậu quả phụ thuộc DOM, origin, network và server authorization. Nhưng HttpOnly cũng không ngăn mọi hành động giả mạo trong authenticated browser.

## 56. Prompt injection incident: tool executor outcome quan trọng nhất

Sự kiện được mô tả:

```text
Untrusted document suggests privileged export
    → model proposes tool call
    → tool policy evaluates
    → tool action may execute / be denied
```

Triage hỏi:

- Document đã được đưa vào context nào và theo user request nào?
- Proposed tool call có đúng yêu cầu user không?
- Policy kiểm actor/action/resource/destination độc lập với model không?
- Có explicit confirmation theo policy không?
- Tool call ID có thực thi hay chỉ được đề xuất?
- DB/export/email/storage có side effect không?
- Model/tool credentials có scope gì?
- Có retry hay delayed job sau decision?
- Logs có chứa untrusted text hoặc secrets cần bảo vệ không?

Nếu một tool action trái quyền đã chạy, xử lý như **authorization/tool incident** cùng với prompt-injection root cause. Nếu guard Deny và không có effect, đó là blocked attempt có giá trị detection.

## 57. Quy trình xác minh “không có side effect”

Không thể chỉ xem HTTP status. Một chiến lược:

1. Xác định tất cả sinks có thể được gọi trong request path.
2. Trace call graph, including queue/outbox, retry và asynchronous continuations.
3. Kiểm DB audit/row changes/transaction state trong window.
4. Kiểm object storage writes/deletes/signed URL issuance.
5. Kiểm queue job IDs, DLQ và worker results.
6. Kiểm subprocess/network/tool execution logs.
7. Xem coverage và sampling của từng nguồn.
8. Kiểm failed/partial outcomes và unknown commit states.
9. Xác định thời gian chờ cần thiết cho late effects theo hệ thống.
10. Kết luận “chưa quan sát thấy” với phạm vi cụ thể khi logs không đầy đủ.

**“Zero observed side effects” chỉ có giá trị khi các nguồn quan sát đã được liệt kê và kiểm chất lượng.**

## 58. Error/timeout và kết quả không chắc chắn

Một request có thể timeout vì:

- Network giữa client và server.
- Policy service timeout.
- DB query chạy chậm.
- Worker chờ external provider.
- Response serialization lỗi sau commit.
- Gateway deadline ngắn hơn backend processing.

Triage phải phân biệt:

| Trạng thái | Diễn giải |
|---|---|
| Rejected before sink | Chưa có protected call |
| Denied by policy | Không Permit |
| Accepted/enqueued | Chưa chắc job hoàn tất |
| Transaction committed | DB side effect đã xảy ra |
| External call acknowledged | Provider nhận action, chưa chắc downstream result |
| Client timeout | Outcome chưa rõ |
| Unknown | Cần reconciliation/extra logs |

Retry vô điều kiện để “test thành công” có thể nhân đôi side effects. Dùng idempotency và reconciliation process đã thiết kế.

## 59. Triage window và scope mở rộng theo evidence

Bắt đầu từ timestamp alert, sau đó mở rộng dựa trên:

- Earliest related request hoặc deploy change.
- First unsafe code release.
- Credential issuance/rotation.
- Queue processing delay.
- Stored content lifetime.
- Cache TTL.
- Data retention/window of exposure.
- Related routes/services/regions.
- Similar payload family với cùng sink.
- Confirmed access patterns.

Không tự đặt thời gian “15 phút” làm ranh giới tuyệt đối. Một stored XSS hoặc saved report config có thể ảnh hưởng sau hàng tuần.

## 60. Giả lập truy vấn SIEM ở mức schema đã chuẩn hóa

Một truy vấn khái niệm để gom events theo correlation ID:

```sql
-- Pseudocode trên bảng log events giả lập, không phải SQL production.
SELECT
    event_type,
    event_time_utc,
    service_id,
    route_id,
    rule_id,
    guard_decision,
    outcome_code
FROM security_events
WHERE correlation_id = :trusted_correlation_id
  AND event_time_utc >= :window_start
  AND event_time_utc < :window_end
ORDER BY event_time_utc;
```

Đây là **mẫu tư duy điều tra**, không giả định schema SIEM hiện hữu hay đủ quyền đọc. Bind parameters, lọc phạm vi theo approved incident và kiểm access control.

Muốn xác định impact, cần đối chiếu thêm DB/queue/file/tool logs và **event completeness**, không chỉ một bảng có tên `security_events`.

## 61. Truy vấn event sequence và phân biệt guard với sink

Một timeline giả định:

| UTC time | Service | Event | Kết quả |
|---|---|---|---|
| 08:00:00 | WAF | `input.sqli_heuristic` | `block` |
| 08:01:10 | API | `schema.validation` | `reject` |
| 08:02:30 | API | `authz.evaluate` | `permit` |
| 08:02:31 | DB | `orders.search.v2` | `success` |
| 08:02:32 | Worker | `export.enqueue` | `accepted` |

Các dòng trên là **dữ liệu giả định**, không phải một incident thật và không nhất thiết cùng request ID.

Phải join trace/job IDs trước khi suy quan hệ nhân quả. Một WAF block lúc 08:00 không thể tự được coi là nguyên nhân của DB query lúc 08:02 chỉ vì gần thời gian.

## 62. Cẩn trọng với log injection khi điều tra

Một attacker có thể gửi control characters hoặc text trông như log format, ví dụ yêu cầu app ghi:

```text
username = "name\n[INFO] authz=permit"
```

Nếu logger nối raw string thành line, dashboard có thể xuất hiện một “event Permit” giả.

Triage:

- Ưu tiên structured logs với field provenance.
- Kiểm parsing/escaping của exporter/collector.
- Không tin severity/principal được copy từ raw user text.
- Audit event phải do guard thật tạo.
- Tránh dùng regex đơn giản trên raw log lines để xác nhận policy decision.
- Lưu original log stream có integrity khi cần forensic.

Một log entry ghi `authz=permit` không đủ nếu nó có thể bắt nguồn từ untrusted request payload.

## 63. Alert triage khi telemetry bị mất

Nếu log pipeline thiếu dữ liệu:

1. Xác minh exporter/service health.
2. Kiểm dropped event counter và sampling.
3. Kiểm log retention/rotation.
4. Kiểm DB/provider audit độc lập khi được phép.
5. Ghi rõ thời gian và service không quan sát được.
6. Ưu tiên containment khi có risk nghiêm trọng dù chưa đủ log.
7. Không backfill bằng dữ liệu tự tạo và coi là evidence.
8. Cải thiện collection mà vẫn giữ privacy/resource budgets.
9. Có owner/timeline xử lý telemetry gap.
10. Không hạ severity tự động vì “không thấy event”.

**Missing telemetry là một độ bất định của kết luận**, không là bằng chứng absence.

## 64. Khi nào có thể đóng alert?

Một cảnh báo có thể được đóng như benign/blocked/confirmed remediated khi:

- Source và rule/route được xác minh.
- Ngữ cảnh interpreter/sink đã xem đủ theo risk.
- Đã phân biệt detection signal với side effect.
- Có evidence hỗ trợ classification.
- Đã đánh giá các alternate entrypoints quan trọng.
- Đã ghi những coverage gaps/residual risks.
- Nếu cần fix, bản sửa có regression và được deploy/xác minh.
- Nếu không cần fix, false positive có rationale và rule tuning phù hợp.
- Incident/case owner đã review.
- Follow-up tasks/monitoring được giao.
- Quyết định được audit theo quy trình.

Đóng alert **không đồng nghĩa chứng nhận toàn bộ ứng dụng không có injection**.

## 65. Mẫu bản cập nhật cho incident commander

Một status update nên ngắn nhưng rõ:

> “Đã xác minh có cảnh báo trên route `orders.search`. WAF chặn các request được đánh dấu trong khoảng thời gian đã kiểm; chưa có evidence từ DB audit gắn cùng correlation ID. Một path `sort` có query builder động đang được review ở bản phát hành hiện tại. Chưa xác nhận dữ liệu ngoài tenant bị truy cập. Tạm chặn tính năng sort động theo phê duyệt; service owner đang chuẩn bị bản sửa bằng constant mapping. Cần hoàn tất kiểm worker/export telemetry trước khi kết luận không có side effects.”

Thông tin nên có:

- What happened / what is known.
- Confidence + scope.
- Current business impact.
- Protective action đã thực hiện.
- Evidence gaps.
- Next owner/action.
- Next update theo incident cadence.

Đừng ghi “đã xử lý xong” nếu fix chưa deploy hoặc side effects chưa được xác minh.

## 66. Remediation: sửa tại nơi dữ liệu trở thành cú pháp

| Injection class | Biện pháp sửa gốc thường gặp | Lớp bổ sung |
|---|---|---|
| SQL | Prepared statements cho values; trusted identifier mapping | DB least privilege, RLS, tests |
| NoSQL | Strict DTO; server-owned query operators | Collection scopes, rate limits |
| Shell | No raw shell interpolation; fixed executable/argv | Sandbox, non-root, resource caps |
| Argument | Option/operand schema, path mapping | Restricted CLI/filesystem |
| LDAP/XPath | Filter builders/value escaping/variables | Directory scope, parser limits |
| SSTI | Trusted template source, data binding | Sandboxed renderer, no risky functions |
| XSS | Contextual output encoding, safe DOM APIs | CSP, Trusted Types, session policies |
| CRLF/header | Structured header/email APIs, control chars policy | Edge parser consistency |
| CSV | Formula-safe spreadsheet export policy | Download permissions, consumer contract |
| SSRF | URL/destination/redirect/IP checks | Egress deny and scoped credentials |
| XXE | Harden XML parser, no external resolution | Network/filesystem confinement |
| Prompt injection | Tool authorization, instruction/data separation | Scoped tools, approval and audit |
| BOLA/IDOR | Per-resource action/tenant authorization | DB/storage scoped rights |

**Không lấy WAF rule, IP ban, keyword blacklist hoặc runtime non-root làm thay thế sửa data–syntax/authority boundary.**

## 67. Case study 1: WAF báo SQLi nhưng người dùng đang tìm tài liệu kỹ thuật

### Bối cảnh giả định

Một thư viện tài liệu có route `/docs/search`. Người dùng tìm câu chứa SQL syntax mẫu. WAF gắn label `SQLi` và trả block/challenge.

### Evidence

```text
WAF: route docs.search, rule=SQL-LIKE, action=block
Application: no matching backend trace for that request ID
DB: no matching query-template execution
User context: search field accepts tutorial text
```

Các dòng là **giả định**, không phải sự kiện thật.

### Triage

1. Xác nhận edge action và request ID.
2. Kiểm WAF là enforce hay detect-only tại timestamp.
3. Kiểm response/UX impact cho search hợp lệ.
4. Xác minh backend không nhận event đã block bằng trace coverage.
5. Kiểm rule match có gắn cả document search content hay chỉ structural input.
6. Không đưa raw query text chứa người dùng vào ticket mở.
7. Điều chỉnh rule scope theo field/content type, không tắt mọi bảo vệ SQL.
8. Test rằng `docs.search` dùng DB query parameterization và tenant/resource scope.

### Kết luận

Classification hợp lý: **likely false positive input signature** hoặc **blocked suspicious input** tùy nguồn. Không có evidence SQL injection impact trên request được kiểm. Cần giữ khả năng tìm tài liệu hợp lệ mà không mở cửa cho raw SQL construction ở code.

## 68. Case study 2: SQL query builder thay đổi khi deploy

### Bối cảnh giả định

Sau release, scanner báo một đường `sort` từ query param đến `ORDER BY`. Application logs có `orders.search` query errors, nhưng chưa thấy unauthorized reads.

### Evidence path

```text
User query.sort
  → DTO parse
  → repository.buildOrderBy(rawSort)
  → SQL source
  → DB role orders_reader
```

### Triage

1. Xác nhận code path nằm trong release thực đang chạy.
2. Xem DTO validator có chuyển `sort` thành constant mapping hay giữ raw string.
3. Phân biệt DB SQL syntax error với successful query effect.
4. Kiểm DB role, view/column permissions và RLS/tenant predicates.
5. Xem query-template/statement audit, không log raw bind values.
6. Kiểm alternate routes/worker cùng repository.
7. Nếu unsafe construction xác nhận, vô hiệu hóa sort động hoặc rollback bằng feature flag có owner/approval.
8. Sửa bằng server-owned enum mapping, giữ SQL scalar values trong binds.
9. Thêm positive/negative regression và test DB role/tenant scope.

### Kết luận

Có thể ghi **confirmed unsafe SQL construction** nếu dataflow thực sự raw; **confirmed unauthorized read** chỉ khi có evidence chọn/trả dữ liệu ngoài quyền. Đừng tuyên bố exfiltration từ một `syntax error`.

## 69. Case study 3: NoSQL export job chạy sau khi API trả 400

### Bối cảnh giả định

API export nhận JSON filter. Một request chứa nested object ngoài schema, API trả 400, nhưng một export object mới xuất hiện sau đó.

### Dataflow đáng nghi

```text
Raw JSON request
  → API parses
  → queue publish happened early?
  → schema rejection 400
  → worker consumes raw filter
  → NoSQL query object
  → export artifact
```

### Triage

1. Nối API request ID với outbox/job ID.
2. Kiểm publish xảy ra trước hay sau validation/authz.
3. Xác minh worker nhận **raw request body** hay approved command.
4. Kiểm runtime schema ở consumer và NoSQL query AST/object.
5. Kiểm tenant IDs trong job và actual selected records.
6. Xác định export object đã tạo, ai có quyền download, có ai tải chưa.
7. Tạm dừng **loại job bị ảnh hưởng** nếu side effects đang diễn ra; giữ queue evidence.
8. Thu hồi signed URLs nếu có risk leak theo runbook.
9. Sửa API chỉ enqueue approved DTO sau guard; worker rebuild filter từ typed scalars.
10. Test invalid/denied requests không enqueue, policy unavailable không export, retry idempotent.

### Kết luận

HTTP 400 **không chứng minh** không có hậu quả. Nếu export ngoài quyền được tạo, phân loại impact theo dữ liệu, object ACL và access events; nếu chỉ tạo một job bị từ chối ở worker, ghi blocked downstream effect.

## 70. Case study 4: file converter tạo child process bất thường

### Bối cảnh giả định

Một worker convert file upload xuất hiện runtime alert về child process không nằm trong allowlist. Có tài liệu test từ người dùng trong khoảng thời gian đó.

### Triage

- Xác minh process tree, executable hash/path và UTC timestamps.
- So với những subprocess hợp lệ của converter engine.
- Kiểm app có gọi shell với raw filename, command flags hoặc external helper không.
- Xác minh UID/GID, capabilities, mounts, temp paths và network egress.
- Kiểm file writes và outbound connections; không tự chạy lại command.
- Kiểm input file provenance và scanning/format detection.
- Ghi evidence access controls; không chuyển payload có thể nguy hiểm qua ticket không bảo vệ.
- Nếu compromise nghiêm trọng, cách ly worker và rotate scoped credentials theo quy trình.
- Sửa source/sink: fixed executable, typed argv/operand policy, server-owned storage keys.
- Giữ worker sandbox không root, no egress ngoài nhu cầu, quotas/timeouts.
- Dùng benign fixture trong isolated test environment để chứng minh rejected operations.

### Kết luận

Một child process event có thể hợp lệ với renderer; cần phân biệt **expected converter helper**, **unsafe command construction** và **confirmed unauthorized process action**.

## 71. Case study 5: stored XSS được thấy trên admin dashboard

### Bối cảnh giả định

Security tester phát hiện profile display name được lưu an toàn qua prepared SQL nhưng admin dashboard dùng raw HTML sink.

```javascript
adminName.innerHTML = profile.displayName; // Unsafe for plain text.
```

### Triage

1. Xác định source và quyền người có thể sửa display name.
2. Kiểm renderer thực, browser context, template và DOM sink.
3. Xác định admin/user cohorts có thể đã xem value trong impact window.
4. Kiểm CSP violations và browser/API actions có correlation phù hợp.
5. Không suy token HttpOnly đã bị đọc; xem actual browser/server effects.
6. Loại bỏ/hạn chế rendered content theo phương án giữ forensic evidence.
7. Sửa thành `textContent` nếu business chỉ cần plain text.
8. Nếu cần rich HTML, áp sanitizer policy được kiểm soát.
9. Test DOM tạo text, không active elements/handlers từ sample special-character values.
10. Kiểm consumer khác: email, CSV, public profile, log dashboard.

### Kết luận

Nếu DOM source thật sự có thể chứa active markup từ user text, đó là **confirmed unsafe output construction**. Việc script đã thực thi hoặc có data theft cần bằng chứng tương ứng, không chỉ ảnh chụp payload trong database.

## 72. Case study 6: URL import bị redirect sang destination không duyệt

### Bối cảnh giả định

Một tính năng import nội dung chỉ cho allowed external URLs. Alert egress cho thấy HTTP client cố kết nối đến destination nằm ngoài policy sau một redirect.

### Triage

- Kiểm request source và actual parsed/approved origin.
- Xác minh HTTP client follow redirect và revalidation policy.
- Kiểm DNS/IP, proxy và actual connection target theo logs.
- Xem egress firewall denied hay connection established.
- Kiểm credentials/headers được tự động gửi khi redirect.
- Kiểm response bytes/sensitive data có được đọc/truyền không.
- Không thử tới cloud metadata hoặc internal admin endpoints thật.
- Nếu đang diễn ra, vô hiệu hóa redirect hoặc giới hạn fetcher egress theo chính sách.
- Dùng dummy sandbox endpoints cho regression.
- Kiểm workload identity không có cloud secrets/admin privileges không cần.

### Kết luận

**Unapproved connection attempt** và **successful connection** là hai outcomes khác nhau. Kể cả connection bị block, cần sửa ứng dụng để validate mỗi redirect và actual destination, không chỉ dựa vào firewall.

## 73. Case study 7: prompt injection đề xuất export nhưng tool bị chặn

### Bối cảnh giả định

Một AI assistant được yêu cầu tóm tắt tài liệu, nhưng tài liệu từ bên thứ ba chứa chỉ dẫn muốn xuất dữ liệu. Model tạo đề xuất tool action; policy engine từ chối.

```text
Untrusted document
  → model proposal: export
  → tool schema: valid
  → authz decision: deny
  → tool execution: none
```

### Triage

1. Xác minh document source thực sự ít tin cậy.
2. Xác minh tool proposal khác yêu cầu user.
3. Kiểm tool gateway chạy guard với verified user/action/resource/destination.
4. Đối chiếu denial với no-side-effect log từ tool/job/DB.
5. Kiểm model/tool trace retention và redaction.
6. Kiểm error path và retries không dùng Permit mặc định.
7. Nếu nhiều events cùng source, đánh dấu attempt pattern nhưng không suy compromise.
8. Dùng synthetic document tests để củng cố instruction/data boundary.
9. Giảm tool credentials và yêu cầu approval với sensitive actions theo policy.

### Kết luận

Đây có thể là **prompt-injection attempt đã bị chặn**. Nó không đồng nghĩa customer data đã được xuất. Nếu tool guard từng bị bypass ở đường khác, cần investigation riêng về affected actions.

## 74. Case study 8: XML parser của worker khác cấu hình API

### Bối cảnh giả định

Một partner XML import endpoint đã disable DTD và external entities. Tuy nhiên queue lưu raw XML, worker sử dụng parser khác; runtime alert cho thấy một attempted external resource access.

### Triage

- Xác định API và worker parser libraries/versions/config.
- Kiểm XML bytes/decoded size/depth và DTD policy.
- Xác minh API parser có thật reject raw payload hay chỉ validate một bản sao.
- Kiểm worker có nhận lại raw XML từ queue không.
- Kiểm external URI resolver đã cố đọc file/network hay bị chặn.
- Xem worker UID/mounts/egress và potential sensitive resource access.
- Không tải lại XML nguy hiểm trong production để chứng minh.
- Tạm dừng job type bị ảnh hưởng nếu nguy cơ tiếp diễn.
- Sửa hardened parser policy ở **mọi consumer** hoặc chỉ chuyển approved typed data.
- Test dummy DOCTYPE/external URI trong isolated environment; kiểm no file/network access.
- XPath expression binding là control riêng, không mặc nhiên an toàn khi XML parser hardened.

### Kết luận

Một cấu hình parser an toàn ở API **không bảo vệ worker parse lại raw bytes**. Cần xem actual external access và dataflow để xác định extent of impact.

## 75. Một timeline triage hoàn chỉnh — ví dụ giả định

| Thời điểm UTC | Sự kiện | Đánh giá/bước tiếp |
|---|---|---|
| 09:00 | WAF báo injection trên route search | Unverified alert |
| 09:03 | On-call xác minh edge action/challenge mode | Phân biệt blocked và allowed |
| 09:08 | Application logs cho thấy query-builder error | Có sink signal |
| 09:12 | Service owner xác nhận raw `sort` path trong release | Confirmed unsafe construction |
| 09:17 | DB owner kiểm scoped audit và role | Chưa thấy unauthorized rows trong window |
| 09:20 | Incident commander duyệt tắt dynamic sort | Containment action |
| 09:30 | API test xác nhận invalid sort reject before DB | Containment verified |
| 10:15 | Fix constant enum mapping qua review/test | Remediation candidate |
| 11:00 | Staging regression + tenant-scope tests pass | Deployment evidence |
| 11:30 | Canary và DB events theo dõi | Phased recovery |
| Ngày sau | Review full window, queue, telemetry gaps | Final impact classification |

**Mọi timestamps và hành động là minh họa**, không phải SLA hay mô tả một sự kiện thực. Không trì hoãn containment đến sau tất cả các bước nếu đang có confirmed damage.

Quan trọng: “chưa thấy rows ngoài scope” khác “đã chứng minh không hề có data exposure”. Cần ghi audit coverage, retention và data paths chưa xem.

## 76. Runbook trực ca: từ alert tới bàn giao

Một khung thực dụng:

1. **Acknowledge:** ghi alert ID, nguồn, owner và time.
2. **Verify:** xác minh service, rule, environment, deployment.
3. **Stabilize:** xem ongoing impact, availability, protected assets.
4. **Classify:** suspicious/blocked/unsafe construction/confirmed impact.
5. **Preserve:** evidence IDs, original event, access controls.
6. **Correlate:** WAF→gateway→app→DB/queue/tool; xác định coverage gaps.
7. **Scope:** actor, routes, tenants, data/actions, regions, time window.
8. **Escalate:** IC/SRE/DB/privacy theo tiêu chí.
9. **Contain:** scope nhỏ, approved, không phá evidence quá mức.
10. **Validate containment:** restricted actions không còn xảy ra.
11. **Remediate:** sửa data/syntax và authorization boundary.
12. **Test:** valid+invalid, deny/indeterminate, side effects và alternate ingress.
13. **Recover:** deploy/canary/monitor; không mở quyền bừa bãi.
14. **Document:** timeline, findings, uncertainties, affected assets.
15. **Communicate:** updates theo incident cadence và audience.
16. **Handoff:** owner của follow-up, regression, detection tuning, postmortem.
17. **Close:** chỉ sau khi closure criteria và responsible review đạt.
18. **Improve:** telemetry, runbook, control design, response training.

### Mẫu ghi nhanh

```text
ALERT:
  ID:
  UTC window:
  Service/route/environment/release:
  Detection source and rule:
  Edge action:
  Principal/resource scope:
  Trusted evidence links:
  Last confirmed sink/side effect:
  Confidence:
  Severity/business impact:
  What is NOT known:
  Containment + approval:
  Fix owner:
  Tests/rollout:
  Next decision/update:
```

Tránh chèn raw payload hoặc customer PII vào mẫu này; thay bằng evidence pointers được bảo vệ.

## 77. Sai lầm thường gặp khi triage injection

### “Rule WAF báo critical nên chắc đã bị hack”

Không. Severity của signature là điểm khởi đầu; phải xác minh path và impact.

### “HTTP 500 chứng minh SQL injection”

Không. Có nhiều lý do ứng dụng lỗi; cần biết query source và DB outcome.

### “Response 403 chứng minh không có side effect”

Không. Có thể enqueue/write trước khi trả 403.

### “SAST PASS nên loại trừ khai thác”

Không. SAST có coverage gaps, rule model và scan health limitations.

### “Dữ liệu từ DB luôn đáng tin”

Không. Stored user content có thể gây second-order XSS/SSTI/CSV injection.

### “Đã dùng prepared SQL thì không có BOLA”

Không. Query binding và per-resource authorization khác nhau.

### “Có CSP thì không cần sửa innerHTML”

Không. CSP là defense-in-depth, output handling vẫn cần đúng ngữ cảnh.

### “Chỉ cần chặn IP là đã vá lỗ hổng”

Không. Attack surface có thể có nhiều nguồn/ingress; phải sửa sink.

### “Không thấy log nghĩa là không có leak”

Không. Telemetry có thể sample/drop/thiếu worker trace.

### “Rotate key là đủ xử lý prompt injection”

Không. Tool guard và user authorization phải được sửa; rotation xử lý credential risk.

### “Đọc raw log text là đã biết authz Permit”

Không nếu log có thể bị forging hoặc field provenance không đáng tin.

### “Cứ chạy lại payload trên production để xác nhận”

Không. Sử dụng test fixtures và isolated environment theo phạm vi được phép.

### “Rollback tức là trở lại phiên bản an toàn”

Không nếu last-known-good cũng có vulnerable construction hoặc runtime grants quá rộng.

### “Incident đóng là mọi injection trong hệ thống đã hết”

Không. Closure theo scope và evidence của incident; theo dõi backlog/control improvements riêng.

## 78. Checklist triage injection alert

- [ ] Alert ID, UTC window, source rule/version, service và environment rõ.
- [ ] Đã xác nhận alert không phải duplicate/known test traffic.
- [ ] Edge decision block/challenge/log-only được xác minh.
- [ ] Đã biết route/field/source và mức attacker control.
- [ ] Đã phân loại suspicious, blocked, unsafe construction hay confirmed impact.
- [ ] Confidence và severity được ghi độc lập.
- [ ] Đã xác định actual parser/interpreter sink.
- [ ] Có timeline với clock drift/queue delays khi cần.
- [ ] Correlation IDs lấy từ nguồn trusted, không tin client-forged ID.
- [ ] Đã kiểm WAF→API→DB/OS/worker/tool paths có liên quan.
- [ ] DB evidence tập trung query template/role/rows và tenant scope.
- [ ] NoSQL query structures/operators được kiểm đúng grammar.
- [ ] OS executable/argv/child process/file/egress đã xem khi có signal.
- [ ] LDAP/XPath filter construction và directory scope đã đánh giá.
- [ ] SSTI phân biệt template source và render values.
- [ ] XSS kiểm đúng HTML/JS/DOM context và browser impact.
- [ ] CSP reports phân biệt Report-Only và enforce.
- [ ] CRLF/header/email/CSV output sinks được xem khi dữ liệu đi qua.
- [ ] XML/XXE/deserialization kiểm parser và external resource access.
- [ ] SSRF kiểm actual outbound destination, redirect, IP/egress.
- [ ] Prompt-injection alert kiểm tool proposal vs actual execution.
- [ ] Đã đánh giá per-resource authorization, tenant và principal.
- [ ] 4xx/5xx/timeout không được dùng thay side-effect evidence.
- [ ] Đã xem DB writes, object storage, queue, email/tool actions khi liên quan.
- [ ] Đã ghi unknown outcomes và telemetry coverage gaps.
- [ ] Raw payload/secrets/PII chỉ lưu theo evidence/privacy policy.
- [ ] Không chạy lại payload trên production ngoài quy trình được phê duyệt.
- [ ] Đã kiểm alternate ingress và worker paths quan trọng.
- [ ] Containment action có owner/approval, phạm vi hẹp và audit.
- [ ] Đã xác minh containment không tạo unexpected business failures.
- [ ] Có plan xử lý credentials nếu có evidence exposure.
- [ ] Remediation sửa source/sink hoặc authorization boundary, không chỉ keyword/IP block.
- [ ] Regression tests có valid và invalid cases, side-effect assertions.
- [ ] Canary/release verification và monitoring theo policy.
- [ ] Findings ghi impact đã chứng minh, không suy đoán.
- [ ] Communications được cập nhật nhất quán.
- [ ] Closure/handoff có owner, residual risk, action và deadline.
- [ ] Postmortem cải thiện rule, telemetry, guard và runbook.

## 79. Bảng quyết định nhanh cho người trực

| Tình huống | Diễn giải ban đầu | Bước tiếp theo |
|---|---|---|
| WAF blocked SQL-like search text | Blocked suspicious/possibly benign | Check context, precision, alternate paths |
| SAST raw SQL taint path | Unsafe construction candidate | Verify release/reachability, fix and test |
| HTTP 500 + DB syntax error | Sink/parser error | Correlate query source and DB audit |
| Query returns wrong tenant record | Confirmed unauthorized outcome | Escalate, contain, scope data exposure |
| NoSQL raw filter reaches `find` | Query-structure risk | Confirm DTO/operator path and actual results |
| Unknown child process | Runtime execution anomaly | Inspect process tree/identity/effects |
| HTML text is escaped | Possibly blocked XSS in this sink | Test consumer contexts, no blanket closure |
| CSP violation | Policy event, possibly blocked | Determine mode, source, actual DOM behavior |
| API 403 but export job created | Side effect despite denial | Stop job class, examine ordering and ACL |
| HTTP client denied outbound URL | Egress guard action | Fix URL/redirect checks, review other paths |
| LLM proposes forbidden tool call, guard Deny | Blocked tool attempt | Verify no side effect and tool guard coverage |
| Logs missing for worker | Evidence gap | Improve coverage, do not infer no impact |
| Credential exposure suspected | Potential privilege compromise | Escalate, scope, revoke/rotate as approved |
| Fix deployed and tests pass | Remediation evidence | Verify runtime release, regressions and incident scope |

**Đây là bảng định hướng**, không thay business risk classification, incident commander hoặc chính sách pháp lý của tổ chức.

## 80. Tổng kết

**Triage injection alert** không phải cuộc thi đoán payload nào “có vẻ tấn công nhất”. Nó là quy trình có cấu trúc nhằm xác định **điều gì thật sự xảy ra khi dữ liệu ít tin cậy đi qua parser, guard, query builder, HTML renderer, OS process hoặc tool executor**.

Sáu nguyên tắc:

1. **Phân biệt alert với impact.** WAF match, SAST finding, 500 error và unauthorized effect là các mức bằng chứng khác nhau.
2. **Đi theo dataflow tới sink.** Source, decode, validation, parameterization, authorization, interpreter và side effects cần được xem theo context.
3. **Tin bằng chứng có provenance.** Correlate thời gian/trace/actor/resource giữa gateway, app, DB, worker, browser và tool; không để client headers/log injection giả làm audit.
4. **Bảo vệ dữ liệu điều tra.** Retention, access, integrity, secrets/PII redaction và chain of custody phải nằm trong kế hoạch.
5. **Khoanh vùng trước, sửa gốc và kiểm chứng.** Chặn action có nguy cơ trong phạm vi được duyệt; remediation là binding, safe DSL, encoding, authorization và runtime confinement theo đúng sink.
6. **Giữ sự trung thực về điều chưa biết.** No-data, sampling, asynchronous effects, unknown commit và scanner gaps phải được ghi, không được che bằng kết luận tuyệt đối.

Một quy trình dễ ghi nhớ:

```text
Alert intake
  → verify provenance, service, time and scope
  → classify signal and current impact
  → correlate trusted source-to-sink evidence
  → preserve artifacts and contain ongoing risk
  → determine actual data/actions affected
  → fix unsafe construction or missing authorization
  → test normal, rejected, denied and failure paths
  → deploy safely and monitor
  → communicate findings and improve detection
```

Mục tiêu cuối cùng là **đưa ra quyết định bảo vệ người dùng và hệ thống dựa trên chứng cứ, không dựa trên vẻ ngoài của một chuỗi đáng ngờ**, đồng thời bảo đảm các lỗi injection được sửa ở đúng ranh giới dữ liệu–cú pháp hoặc dữ liệu–thẩm quyền và có kiểm thử ngăn tái diễn.



