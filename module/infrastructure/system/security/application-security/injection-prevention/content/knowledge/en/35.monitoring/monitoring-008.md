# High error rate: giám sát tỷ lệ lỗi cao để phát hiện bất thường và điều tra nguy cơ injection

> **Chương:** Monitoring  
> **Bài học:** High error rate  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và các biện pháp như tham số hóa, output encoding, kiểm thử, kiểm soát quyền và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Giải thích **high error rate** là tín hiệu quan sát có thể liên quan lỗi cấu hình, hỏng dịch vụ, tải bất thường hoặc hành vi dò thử injection nhưng **không tự chứng minh bị tấn công**.
2. Phân biệt **error count, error rate, error ratio, latency, request volume, rejection ratio, retry ratio** và SLO/error-budget burn rate.
3. Phân loại HTTP 4xx/5xx, validation failures, authentication/authorization denials, DB syntax/permission errors, query builder failures, parser errors và WAF blocks **theo nguyên nhân và độ tin cậy nguồn**.
4. Dùng structured logs, metrics, distributed traces và database audit để nối **request → validation → service → DB/interpreter → outcome** mà không log raw payload hoặc secrets.
5. Viết truy vấn PromQL tránh sai mẫu số, chia cho zero, label cardinality cao, lookback window quá ngắn, sampling thiên lệch và traffic thấp.
6. Thiết kế cảnh báo **multi-window, minimum volume, severity, burn-rate** phù hợp cho lỗi availability và tín hiệu security.
7. Đối chiếu rate tăng với deployment, traffic spikes, WAF rule rollout, client behavior, bot scanning, DB changes, failures của dependencies và thay đổi policy.
8. Hiểu mối quan hệ giữa **lỗi bị chặn an toàn** (ví dụ 400/403/422), **lỗi server** (5xx) và **injection thành công có thể không sinh lỗi**.
9. Thiết lập alert triage, runbook, dedup, escalation, redaction, privacy và response phù hợp mà không tự khóa nhầm người dùng hợp lệ.
10. Tự kiểm thử bằng request fixtures an toàn, synthetic signals và chaos testing giới hạn trong sandbox; kiểm tra metrics chính xác, error classification và không có side effects trái phép.

## 1. High error rate là gì?

**High error rate** thường chỉ trạng thái một hệ thống có tỷ lệ hoặc tốc độ lỗi cao bất thường so với baseline, SLO hoặc ngưỡng policy trong một khoảng thời gian.

Ví dụ:

- Trước triển khai: khoảng 0,2% requests có HTTP 5xx.
- Sau triển khai: 7% requests có HTTP 5xx trong cùng nhóm route.
- Trong một endpoint: schema-rejection count tăng nhiều lần so với baseline.
- Một DB role: số permission-denied events tăng đột ngột.
- Một API import: parser exceptions tăng sau khi nhận một nhóm tài liệu không mong đợi.

Các tình huống này **khác nhau**:

- 5xx tăng có thể là **availability incident**.
- 400/422 tăng có thể là **client compatibility**, bot scanning hoặc nỗ lực đưa dữ liệu sai grammar.
- 403 tăng có thể cho thấy **authorization hoạt động đúng**, policy sai hoặc hoạt động dò thử tài nguyên.
- DB syntax errors tăng có thể liên quan SQL injection **hoặc một release có query lỗi**.
- 200 vẫn có thể đi kèm khai thác thành công nếu injection không tạo exception.

Vì vậy, cần đo **đúng loại lỗi và đúng phạm vi**, không dùng một con số error rate duy nhất để kết luận.

## 2. Vai trò trong Injection Prevention

High error rate là một **detective signal**, không phải biện pháp ngăn injection trực tiếp.

```text
Untrusted input
      |
      v
Parser + validation + authorization
      |
      v
Parameterized queries / safe builders / output encoding
      |
      v
Database / template / shell / other interpreter
      |
      +---------------------------+
      |                           |
      v                           v
Expected rejects            Unexpected failures
400 / 401 / 403 / 422        500 / driver / parser error
      |                           |
      +---------------------------+
                  |
                  v
      Metrics + traces + structured events
                  |
                  v
         Baselines + alert policy
                  |
                  v
    Triage + root cause + safe remediation
```

Một nỗ lực injection có thể dẫn tới **không có lỗi** nếu dữ liệu được parameterize đúng. Ngược lại, một lỗi SQL parser liên tục có thể do code ghép SQL sai hoặc migration thiếu cột chứ chưa chắc là tấn công.

**Giám sát cho biết hệ thống có gì khác thường; phân tích source → interpreter → behavior và authorization mới xác định được nguy cơ.**

## 3. Định nghĩa rõ “error” trước khi đo

Một API có thể có nhiều góc nhìn:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| HTTP status error | Response class nào? | 5xx, 4xx |
| Business rejection | Dữ liệu không đáp ứng điều kiện? | Mã giảm giá hết hạn |
| Security rejection | Một guard chặn thao tác? | Invalid token, tenant mismatch |
| Interpreter error | Parser/engine thất bại? | SQLSTATE syntax error, template compile error |
| Dependency failure | Service phụ thuộc lỗi? | DB unavailable, policy timeout |
| Timeout | Deadline vượt giới hạn? | Export worker timeout |
| Retry/fallback | Client/server thử lại? | Nhiều attempts cho một logical operation |
| Partial failure | Một phần batch thất bại? | 3/100 records bị reject |

Cần gắn taxonomy với **event source**:

- HTTP middleware quan sát response class.
- Application validation quan sát field/schema reject.
- Auth middleware quan sát token verification result.
- Policy engine quan sát Permit/Deny/Indeterminate.
- Database audit/logs quan sát statement/action/permission events theo scope cấu hình.
- Worker quan sát job attempts, retries, DLQ.
- Browser/client quan sát network parse/render errors.
- Security detector đưa ra **signal**, không phải chứng cứ kết luận exploit.

**Đừng gộp tất cả vào một `error=true` nếu các đội cần phản ứng khác nhau.**

## 4. Error count, rate và ratio khác nhau

Giả sử một dịch vụ xử lý 10.000 requests trong 5 phút, trong đó 150 responses là 5xx.

- **Error count**: 150.
- **Request count**: 10.000.
- **Error ratio**: 150 / 10.000 = 0,015 = **1,5%**.
- **Average errors per second**: 150 / 300 = **0,5 lỗi/s**.
- **Average requests per second**: 10.000 / 300 ≈ **33,33 requests/s**.

Công thức:

\[
\text{Error ratio}(W) =
\frac{\text{Số request lỗi trong khoảng }W}
{\text{Tổng request thuộc cùng phạm vi trong khoảng }W}
\]

\[
\text{Error rate}(W) =
\frac{\text{Số lỗi trong khoảng }W}{\text{Số giây của }W}
\]

Trong nhiều dashboard, tên “error rate” thực tế được dùng cho **ratio**; phải đọc đơn vị. `0.015` ở ratio là 1,5%, trong khi `0.015 errors/s` không mang cùng ý nghĩa.

## 5. Sai mẫu số làm méo alert

Ví dụ một route có 100 requests, 10 lỗi trong 5 phút → 10%. Toàn hệ thống có 100.000 requests, 10 lỗi → 0,01%.

Nếu nhóm dùng **toàn service traffic** làm mẫu số cho lỗi của route nhạy cảm, tỷ lệ lỗi route có thể bị “làm loãng”.

Phải bảo đảm numerator/denominator có cùng:

- Service và environment.
- Logical route hoặc endpoint class.
- Traffic class (external/internal/batch).
- Operation type nếu là metric operation-level.
- Time window và scrape population.
- Region/cluster khi thực sự cần phân tách.
- Success/error semantics.
- Sampling/measurement source.

**Một lỗi nghiêm trọng ở endpoint đổi role không được che bởi hàng triệu successful health checks.** Ngược lại, một route rất ít traffic có thể xuất hiện 50% error ratio chỉ vì hai requests.

## 6. Traffic thấp và mẫu quá nhỏ

Một endpoint admin có 2 requests trong 10 phút và 1 request thất bại: ratio là 50%. Điều này có thể đáng điều tra nhưng không đồng nghĩa “hệ thống suy sụp”.

Bài toán **small denominator**:

```text
1 error / 2 requests       = 50%
100 errors / 200 requests  = 50%
```

Hai tập có cùng ratio nhưng độ chắc chắn và impact khác nhau.

Để alert hợp lý:

1. Kết hợp **ratio và minimum request volume** cho alert availability.
2. Với action đặc quyền, có thể alert **event đơn lẻ** nếu loại event luôn nghiêm trọng (ví dụ một role bất ngờ có quyền DDL).
3. Dùng nhiều windows để tránh noise.
4. Biết `rate()` theo counter/scrape samples có thể nhiễu ở workload rất thưa.
5. Đừng chỉ nhìn phần trăm mà bỏ qua absolute count, unique actors và success/failure correlation.
6. Chọn ngưỡng riêng cho routes có traffic thấp, không dùng một giá trị cho mọi API.

**Tỷ lệ cao không đủ để kết luận high-impact incident; nhưng một event đơn lẻ nhạy cảm cũng không được bỏ qua chỉ vì chưa vượt volume threshold.**

## 7. HTTP 5xx: availability và security implication

Nhóm HTTP 5xx thường phản ánh server/gateway không hoàn thành xử lý thành công.

Một số tình huống:

- 500: unexpected handler/serialization exception.
- 502: bad gateway/upstream response theo proxy.
- 503: service unavailable hoặc policy dependency outage.
- 504: upstream timeout.
- 507 hoặc service-specific errors: storage/capacity issues.

Tương quan với injection:

- Malformed input chui tới unsafe SQL construction có thể gây SQL syntax exception rồi trả 500.
- Một regex validator bị ReDoS có thể làm latency tăng rồi 504.
- Template engine compile user-controlled source có thể trả 500.
- OS command wrapper xử lý stderr sai có thể phát 500.
- Lỗi permission ở DB có thể thành 500 nếu app map không đúng.

Nhưng 5xx tăng cũng có thể do **release bug, DB outage, network partition, storage full, schema migration**. Không nên khẳng định là injection nếu chưa có evidence từ request shape, code và sink behavior.

## 8. HTTP 4xx: “lỗi” có thể là kiểm soát hoạt động đúng

Nhóm 4xx thường là request không được xử lý theo contract hoặc không có quyền:

| Status | Trường hợp thường gặp | Cách diễn giải |
|---|---|---|
| `400` | Malformed JSON, invalid syntax | Parser/validation reject |
| `401` | Chưa xác thực/token sai | Authn reject |
| `403` | Không có quyền | Authz reject |
| `404` | Không tìm thấy/ẩn resource | Có thể policy bảo vệ existence |
| `405` | Method không hỗ trợ | Router/contract reject |
| `413` | Payload vượt size limit | Resource guard |
| `415` | Unsupported media type | Protocol guard |
| `422` | Semantic validation fail theo framework | Input schema reject |
| `429` | Rate limit | Overload/abuse guard |

Một tăng `400/422` có thể cho thấy client bug hay probing; nhưng nếu hệ thống đã **reject trước DB**, đây có thể là biểu hiện *phòng vệ đang hoạt động*, không phải exploit đã thành công.

Một tăng `403` có thể là user hợp lệ bị lỗi policy rollout hoặc một nhóm actor thử truy cập không đúng quyền.

**Không tạo một alert “4xx = server error” không phân biệt.** Lỗi availability/SLO và abuse signals phải có policy riêng.

## 9. 401/403/404 và phân biệt người dùng với bot

Các tín hiệu có thể liên quan enumeration:

- Một actor/session thử nhiều resource IDs không thuộc quyền.
- 404 tăng ở một route chứa IDs có hình dạng có thể đoán.
- 403 tăng với nhiều tenant contexts.
- 401 tăng từ nhiều auth attempts.
- Một IP/network có lưu lượng lớn với nhiều request invalid.

Nhưng **IP không phải danh tính chắc chắn** (NAT, proxies, mobile networks) và lỗi 404 có thể do link cũ, crawler hoặc client bug.

Trước khi phản ứng:

1. Xác thực logs từ trusted proxy/auth layer.
2. Dùng principal/session/service identity khi có.
3. Tránh lưu raw token hoặc full path có PII.
4. Phân biệt 401 do invalid credentials và 503 do identity provider unavailable.
5. Không tự khóa account chỉ vì một IP có lỗi nhiều.
6. Dùng bounded rate limits/step-up auth theo risk và policy.
7. So sánh hành vi theo release/client version/traffic source.

**Đừng để hệ thống monitoring trở thành công cụ khiến kẻ tấn công có thể gây khóa tài khoản hàng loạt bằng traffic lỗi giả mạo.**

## 10. Validation rejection rate

Ở input boundary, track:

- JSON syntax failures.
- JSON schema/type mismatch.
- Required fields missing.
- Unknown object properties/NoSQL operator keys.
- URL/path format rejects.
- Oversized bodies/depth limits.
- Header/control-character rejects.
- Unsafe filename/path patterns.
- Unsupported content types.

Ví dụ event chuẩn hóa:

```json
{
  "eventType": "input.validation.rejected",
  "service": "orders-api",
  "routeId": "orders.search",
  "reasonCode": "UNEXPECTED_QUERY_FIELD",
  "severity": "info",
  "stage": "request_validation",
  "enforcement": "blocked"
}
```

Không log trực tiếp `req.body` hay raw query filter để làm metrics labels. Có thể phân nhóm theo **mã lỗi hữu hạn**.

Để tính tỷ lệ rejection, mẫu số là **những requests thực sự đi qua validation gate tương ứng**, không phải toàn service nếu gateway đã chặn nhiều requests trước đó.

## 11. Authentication và authorization error rates

Theo dõi tách biệt:

- `authn_invalid_token` / token malformed / signature invalid.
- `authn_expired_token`.
- `authn_identity_provider_unavailable`.
- `authz_denied`.
- `authz_indeterminate` do policy timeout.
- `authz_mis_scoped_decision` (decision không khớp action/resource).
- `authz_guard_not_invoked` nếu có canary/test coverage.

Một tăng authz Deny cùng lúc các user cập nhật role có thể là **policy bug**; một tăng Indeterminate với 503 là **dependency incident**; một tăng invalid-token từ nhiều nguồn có thể là **abuse signal**.

Quy trình điều tra phải phân biệt:

```text
Deny (expected security enforcement)
     vs
Indeterminate (cannot decide; fail closed)
     vs
Unauthorized action actually executed (security failure)
```

**Không đếm Indeterminate như Deny vì chúng cần remediation khác nhau**, dù cả hai đều không cho hành động được bảo vệ tiếp tục.

## 12. SQL parser/syntax error rate

SQL injection thường liên quan raw input bị diễn giải như SQL syntax. Một số hệ thống có thể quan sát:

- SQL syntax errors từ driver/DB.
- Permission denied.
- Unexpected query fingerprint.
- Query class/object mismatch.
- Stored procedure execution errors.
- Excessive database queries/latency.
- Unexpected DDL/GRANT/REVOKE từ service role.

Ví dụ PostgreSQL có nhóm SQLSTATE:

- Class `42` liên quan **syntax error or access rule violation**.
- `42601` là syntax error.
- `42501` là insufficient privilege.
- Class `08` liên quan connection exceptions.
- Class `40` liên quan transaction rollback/retryable conflicts theo mã cụ thể.
- `23505` là unique-violation, thường là business conflict chứ không phải injection.

Cần hiểu **SQLSTATE class** không đồng nghĩa “tấn công”. Ví dụ `42601` sau deploy có thể do ORM migration sai. Chỉ có SQL syntax error count **không chứng minh giá trị người dùng đã trở thành cấu trúc SQL**.

Các driver/database khác có error codes riêng; adapter nên map sang **bounded semantic reasonCode** và giữ raw code ở trường có quyền phù hợp nếu cần.

## 13. NoSQL operator injection và query errors

Một ứng dụng NoSQL có thể gặp:

- Unsupported operator errors.
- Invalid query selector/type.
- Unauthorized collection access.
- Unexpected query shape hoặc field usage.
- Query timeout/scan volume.
- Validation fails với nested JSON operators.
- Complex aggregation pipeline errors.

Những dấu hiệu này có thể phản ánh **NoSQL operator injection**, nhưng cũng có thể là application bug.

Phòng vệ đúng:

1. Parse JSON với bytes/depth limits.
2. Strict schema cho filter DSL.
3. Server tự xây keys/operators.
4. Tenant scope/authorization.
5. Query limits và least privilege.
6. Khi query lỗi, không fallback raw request filter.
7. Metrics ghi query family + safe error code, không raw nested filter.

**High error rate không thể thay việc chặn operator keys từ nguồn không tin cậy.** Một query injection hợp lệ cú pháp có thể trả HTTP 200 và không có error event.

## 14. OS command/argument injection và process errors

Các tín hiệu:

- Subprocess exit code khác 0 tăng đột biến.
- Invalid option/argument usage.
- Timeout hoặc resource-limit hits.
- Unexpected executable invocation.
- Filesystem permission denied.
- Command stderr chứa lỗi parser.
- Process creation rate bất thường.

Không dùng **stderr raw** làm metric label hoặc log công khai; nó có thể chứa input không tin cậy và paths/credentials.

Thiết kế an toàn:

- Fixed executable và argv array.
- User values là operands theo grammar, không shell code.
- Allowlist flags/paths/options.
- OS user quyền tối thiểu.
- Timeouts/bounded output.
- Fail closed nếu operand validation/process policy lỗi.
- Audit process/executable identity khi cần.

**Một process exit code 0 không chứng minh tham số được diễn giải đúng quyền; một exit code 2 cũng không đủ kết luận là command injection.**

## 15. LDAP/XPath/query-expression errors

Trong LDAP hoặc XPath/XQuery, malformed filter/expression errors tăng có thể chỉ ra:

- Dữ liệu được nối vào filter source.
- Escaping/binding bị lỗi.
- Thay đổi schema/namespace.
- Client gửi sai format.
- Directory/XML service timeout.
- Query-builder compatibility regression.

Giám sát:

- Bounded filter build errors.
- Directory protocol result categories.
- Invalid/unknown attributes.
- Permission denied.
- Backend latency và timeout.
- Policy source, route và operation ID.

Không log raw user-controlled LDAP filter/XPath source rộng rãi nếu có PII hoặc dữ liệu nhạy cảm. Hãy giữ application-controlled query template IDs.

**Tách dữ liệu khỏi biểu thức** qua query builder/variable binding vẫn là phòng vệ; high error rate chỉ là tín hiệu hỗ trợ code review.

## 16. Template/SSTI và HTML/XSS: error signals khác nhau

Template engine compile/render errors có thể tăng nếu:

- Code deploy template hỏng.
- Template source được tạo động từ user input.
- Data type không khớp template contract.
- Sanitizer/escaping helper gặp lỗi.
- Dependency template/cache bị lỗi.

Nhưng **XSS thành công có thể không tạo server error**: server trả 200 và browser chạy nội dung ngoài ý định.

Cần kết hợp:

- Monitoring template compile/render exceptions.
- Security review cho data/source separation.
- CSP violation reports **khi được cấu hình** và có policy/retention.
- Client-side errors/DOM telemetry với privacy controls.
- Unit tests về HTML/attribute/JS output encoding.
- Browser integration tests/Trusted Types khi hỗ trợ.

**CSP violations không tự chứng minh XSS**; extensions, browser behavior và chính sách CSP có thể sinh nhiễu. Không dùng CSP reports như một pipeline thu thập raw user HTML tùy tiện.

## 17. Prompt injection và tool-error signals

Một agent có thể nhận tài liệu/web content chứa chỉ dẫn trái với policy. Những hiện tượng liên quan:

- Tool policy Deny tăng.
- Tool calls bị từ chối vì thiếu quyền.
- Destination allowlist rejects.
- Schema-invalid tool arguments.
- Unexpected tool-chain depth/tokens.
- Prompt/tool budgets exceeded.
- Retrieval-source policy mismatch.
- Model/tool retry loops.

Monitoring nên tách:

- `tool_proposal_rejected`: tool action bị chặn.
- `tool_execution_error`: đã gọi tool, tool lỗi.
- `tool_execution_succeeded`: action thành công, không chứng minh được ủy quyền.
- `policy_indeterminate`: không thể xác minh quyền.
- `unsafe_source_instruction_detected`: detector signal với false positives.

**LLM output không phải nguồn authorization**. Tool guard phải áp Permit/deny theo verified user, action, resource và destination. Error rate của tool chỉ là nguồn bổ sung để tìm điểm policy/UX bất ổn.

## 18. Không gộp availability alerts và abuse alerts

Hai dashboard có thể cùng dùng từ “errors”, nhưng câu hỏi khác:

| Availability | Security/abuse |
|---|---|
| SLO 5xx budget bị đốt nhanh? | Input rejects/denies bất thường? |
| Latency và timeout tăng ở đâu? | Source/action/query-shape thay đổi ra sao? |
| User hợp lệ bị ảnh hưởng bao nhiêu? | Có query/resource access ngoài policy không? |
| Release/DB dependency nào lỗi? | Có parser/sink khác biệt hoặc exploit path không? |
| Khôi phục service an toàn thế nào? | Containment và bảo toàn evidence thế nào? |

Một alert `5xx > 5%` nên đến on-call availability. Một alert `APP DB role thực hiện DDL ngoài policy` có thể cần security on-call ngay cả khi HTTP 5xx = 0.

**Error ratio chỉ là một chiều quan sát**, cần scope và mục tiêu vận hành cụ thể.

## 19. Correlation: logs, metrics, traces và audit

```mermaid
flowchart TD
  A[HTTP request] --> B[Gateway/Router]
  B --> C[Validation + Authn/Authz]
  C --> D[App handler]
  D --> E[DB/NoSQL/Template/CLI/Tool]
  B --> M[Metrics counters]
  C --> M
  D --> M
  E --> M
  B --> L[Structured logs]
  C --> L
  D --> L
  E --> U[DB/Tool audit]
  B --> T[Distributed trace]
  C --> T
  D --> T
  M --> X[Dashboard/alerts]
  L --> X
  T --> X
  U --> X
```

Mỗi nguồn có ưu/nhược:

- **Metrics:** thống kê nhanh, bounded labels; không cho mọi chi tiết của từng request.
- **Structured logs:** bối cảnh/trạng thái/nguồn lỗi; có privacy và cost risks.
- **Traces:** quan hệ spans/latency; sampling có thể bỏ nhiều requests.
- **Database audit:** quan sát DB role/object/statement theo cấu hình; có thể không biết end-user actor.
- **Security events:** policy decisions và source trust, cần được bảo vệ khỏi giả mạo.

**Một request ID giúp tương quan nhưng không tự là bằng chứng danh tính** nếu do caller tùy ý cung cấp. Ưu tiên ID server-generated và ghi provenance.

## 20. Một schema structured error event

Ví dụ schema nội bộ do tổ chức định nghĩa:

```json
{
  "eventType": "request.error",
  "eventVersion": 1,
  "occurredAt": "2026-11-30T08:00:00Z",
  "service": "orders-api",
  "environment": "production",
  "routeId": "orders.search",
  "requestId": "srv-generated-opaque-id",
  "traceId": "server-generated-trace-id",
  "stage": "query_execution",
  "errorClass": "database_syntax",
  "reasonCode": "SQL_SYNTAX_ERROR",
  "httpStatus": 500,
  "enforcement": "blocked",
  "retryable": false,
  "source": "service-instrumentation"
}
```

Đây là **ví dụ schema chuẩn hóa**, không phải event mặc định của OpenTelemetry hay DB nào.

Điểm cần làm rõ:

- `enforcement` chỉ ghi `blocked` khi đã xác minh **không có protected side effect**. Nếu network timeout sau commit, trạng thái có thể là `unknown`.
- `stage` là nơi phát hiện; không tự là root cause.
- `reasonCode` thuộc **bounded allowlist**, không raw exception text.
- `requestId`/`traceId` không biến thành metric labels có cardinality lớn.
- `routeId` là template/ID như `orders.detail`, không raw path có user IDs.
- Nếu log chứa user/tenant identifiers, có privacy policy/redaction riêng.
- Time fields có clock skew; truy vết thứ tự còn cần source sequence/transaction metadata.

## 21. Không log raw payload làm telemetry mặc định

Một lỗi SQL có thể chứa:

- Raw SQL literals/bind values.
- Email, phone, token, password.
- File paths/hostnames.
- Data mà user đã nhập vào HTML form.
- Query filter/JSON nested object.
- SQLSTATE/driver stack trace.
- Template source.
- LLM retrieved content.

Nếu bật logging toàn bộ để “tìm injection”, kho log có thể trở thành **nguồn rò rỉ dữ liệu mới**.

Khuyến nghị:

1. Structured allowlisted fields.
2. Stable error codes và query/template identifiers.
3. Length limits và log-safe escaping để tránh CRLF/log forging.
4. Redact secrets **trước log pipeline**.
5. Chỉ giữ raw evidence theo quy trình điều tra được phép, truy cập hạn chế và retention cụ thể.
6. Tách security audit khỏi operational debug logs.
7. Không đưa free-text input vào metric labels.
8. Đặt per-event/per-route log budgets.
9. Access control, encryption và retention cho tất cả logs/traces.
10. Tests bảo đảm các chuỗi secrets giả không xuất hiện trong exported logs.

**Monitoring phải bảo vệ dữ liệu tốt như nơi dữ liệu được giám sát.**

## 22. Metrics labels và cardinality explosion

Một Prometheus counter có thể dùng labels:

```text
service, route, method, status_class, error_class
```

Nhưng không nên dùng:

```text
raw_url, query_text, user_id, email, token,
filename, error_message, request_id, SQL_statement
```

Vì mỗi giá trị khác nhau tạo một time series mới. Với input tự do, số series có thể tăng vô hạn, gây:

- RAM/storage blowup ở monitoring stack.
- Query/alert latency tăng.
- Mất sự kiện do ingestion limits.
- PII/secrets tràn vào labels/indexes.
- Kẻ tấn công khai thác metrics cardinality thành DoS.

Ví dụ chỉ dùng:

```text
http_requests_total{
  service="orders-api",
  route="orders.search",
  method="POST",
  status_class="4xx"
}
```

**Route phải là template/route ID**, không raw `/orders/ORDER-123`. Nếu dùng DB error codes, map về tập hữu hạn hợp lý; tránh lấy raw exception message làm giá trị label.

## 23. Counter, histogram và gauge: chọn đúng loại

| Metric | Loại thường dùng | Ví dụ |
|---|---|---|
| Tổng HTTP requests | Counter | `http_requests_total` |
| Tổng request lỗi | Counter hoặc derived từ status | `http_requests_total{status_class="5xx"}` |
| Validation rejects | Counter | `security_validation_rejections_total` |
| DB syntax errors | Counter | `db_errors_total{category="syntax"}` |
| Policy indeterminate | Counter | `authz_decisions_total{decision="indeterminate"}` |
| Request duration | Histogram | `http_request_duration_seconds_bucket` |
| Worker queue depth | Gauge | `queue_depth` |
| Outstanding requests | Gauge | `inflight_requests` |
| Last event ingest timestamp | Gauge | `audit_last_ingest_timestamp_seconds` |
| Log/drop count | Counter | `telemetry_dropped_events_total` |

**Counter** tăng đơn điệu giữa resets; dùng `rate`/`increase` thay vì lấy chênh tùy tiện khi có process restart.

**Histogram** hỗ trợ phân bố latency/size (nếu buckets đủ hợp lý). **Gauge** cho trạng thái hiện tại có thể tăng/giảm.

Nếu scrape metrics bị mất hoặc có gaps, **một metric rỗng không có nghĩa lỗi = 0**. Cần monitoring chính pipeline và target `up`.

## 24. Baseline: lỗi thế nào là “cao”?

Một alert chỉ dựa trên:

```text
Error count > 100
```

có thể vô nghĩa khi traffic tăng từ 10.000 lên 10 triệu requests.

Ngược lại:

```text
Error ratio > 1%
```

có thể noisy ở traffic thấp hoặc bình thường với endpoint có nhiều invalid client inputs.

Thiết kế baseline theo:

- Error class và route/action.
- Business cycles, time of day/week, rollout.
- Client versions.
- Region/cluster khi phù hợp.
- Traffic volume và sample size.
- Expected validation/authorization reject rate.
- SLO/error budget cho availability.
- Known bots/crawlers và test traffic.
- Security-critical event taxonomy.

Baseline không nên được xây từ dữ liệu đã có incident mà không đánh dấu; một attack kéo dài có thể bị xem là “bình thường” nếu hệ thống tự động học threshold theo toàn bộ lịch sử.

**Absolute rule + baseline change + corroborating signals** thường hữu ích hơn một threshold duy nhất cho mọi lỗi.

## 25. Prometheus: error ratio cho HTTP 5xx

Giả sử service xuất counter:

```text
http_requests_total{
  service="orders-api",
  route="orders.search",
  method="POST",
  status_class="5xx"
}
```

Tỷ lệ lỗi **5xx toàn service** trong 5 phút:

```promql
sum(rate(http_requests_total{
  service="orders-api",
  status_class="5xx"
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="orders-api"
  }[5m])),
  1e-9
)
```

Điểm cần hiểu:

- `rate(counter[5m])` ước lượng tốc độ mỗi giây và xử lý counter reset.
- Cả numerator/denominator đều đo **cùng metric/source/service**.
- `clamp_min` tránh mẫu số bằng 0 về mặt số học; nó **không giải quyết no-traffic/no-data** thành “tỷ lệ 0” hay “không có sự cố”.
- Không dùng chỉ số ratio này cho validation attacks nếu alert cần phân biệt 4xx.
- Counter có thể bị mất series/scrape; phải theo dõi `up` và metric liveness.
- Nếu metric có labels route, method và status_class, phép `sum` gộp chúng; đó là intentional service-wide summary.

**PromQL ở đây là ví dụ**, cần thay đúng metric names/labels thực tế của ứng dụng và data pipeline.

## 26. Prometheus: error ratio theo route

Để không che khuất lỗi ở một endpoint:

```promql
sum by (route) (
  rate(http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[5m])
)
/
clamp_min(
  sum by (route) (
    rate(http_requests_total{
      service="orders-api"
    }[5m])
  ),
  1e-9
)
```

Truy vấn trả ratio theo label `route` **chỉ cho các routes có matching error series**. Với route chưa từng có series `5xx`, kết quả có thể không hiện “0” ở dashboard; đó là đặc tính series matching, không phải chắc chắn đã có telemetry đầy đủ.

Với thiết kế alert:

- Dùng route templates/IDs có cardinality thấp.
- Kiểm tra routes ít traffic riêng.
- Kèm minimum request count.
- Phân biệt route của external API và health endpoints.
- Nếu cần group cả `method`, numerator và denominator đều phải `sum by (route, method)`.
- Không grouping theo raw paths hoặc user IDs.
- Đo exact HTTP classes, không tạo nhiều counter source khác nhau thiếu nhất quán.

## 27. Minimum volume gate

Một alert chỉ dựa trên ratio có thể báo động khi 1/2 requests bị lỗi. Có thể kết hợp:

```promql
(
  sum(rate(http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[5m]))
  /
  clamp_min(
    sum(rate(http_requests_total{
      service="orders-api"
    }[5m])),
    1e-9
  )
) > 0.02
and on()
(
  sum(increase(http_requests_total{
    service="orders-api"
  }[5m])) > 100
)
```

Đây là ví dụ:

- `0.02` tương ứng 2% trên khoảng 5 phút.
- Gate cần hơn 100 requests trong khoảng đó.
- `and on()` dùng cho **scalar-like aggregate instant vectors** trong ví dụ này.
- Ngưỡng không phải “chuẩn” cho mọi hệ thống; chọn theo SLO và error budget.
- Nhóm high-impact nhưng low-traffic cần alerts riêng theo event type.
- `increase` trên counter với scrape sampling là **ước lượng có thể là số thực** do extrapolation, không phải luôn integer count tuyệt đối.
- Nếu không có target metrics, biểu thức có thể trả empty; phải alert liveness.

**Không đặt minimum volume cho mọi security alert**, vì một lần trái quyền đặc biệt nghiêm trọng có thể đáng báo ngay cả ở traffic thấp.

## 28. Alert theo cửa sổ ngắn và dài

Một spike trong 30 giây có thể do deployment hoặc burst scanner. Một xu hướng tăng 1 giờ có thể là regression dai dẳng.

Để tránh noisy alerts, có thể dùng:

- **Short window:** phát hiện thay đổi nhanh.
- **Longer window:** xác nhận sự cố kéo dài.
- **Minimum volume:** hạn chế noise.
- **Severity:** ví dụ warning cho thay đổi cục bộ, critical cho lỗi rộng và nhiều users.
- **Multi-source corroboration:** 5xx + DB errors hoặc validation rejects + WAF blocks.

Ví dụ logic khái niệm:

```text
5-minute 5xx ratio > 3%
AND
30-minute 5xx ratio > 1%
AND
5-minute request count > 100
    -> page service on-call
```

**Đây không phải công thức chuẩn duy nhất**. Với SLO-based burn-rate, thresholds/windows được suy từ error budget; cần tránh copy các con số tùy ý.

Một incident có thể phát sinh ở route ít traffic nhưng quyền rất cao: vẫn cần **high-sensitivity event alert** độc lập.

## 29. Error budget và burn rate

Giả sử một API có availability SLO **99,9%** trong một kỳ, nghĩa là error budget ratio là:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Nếu tỷ lệ lỗi hiện tại là **1%** trong một window, mức đốt ngân sách theo tỷ lệ xấp xỉ:

\[
\text{Burn rate} =
\frac{0.01}{0.001} = 10
\]

Nghĩa là mức lỗi trong window đang **cao gấp 10 lần mức trung bình được budget cho kỳ SLO**, không có nghĩa “đã hết 10 lần ngân sách trong một giờ” nếu chưa biết thời gian, traffic và SLO definition.

Điều kiện cần:

- Xác định **SLI**: request success theo người dùng, không đồng nhất với mọi HTTP 5xx nếu sản phẩm có exceptions/chống lạm dụng.
- Xác định SLO period và error budget.
- Phân biệt request-based với time-based SLIs.
- Dùng multi-window multi-burn alerts khi cần độ nhạy và độ ổn định.
- Review traffic mix, high-value operations và low-traffic behavior.
- Tránh tính expected 4xx validation rejects thành SLO failures nếu SLI không định nghĩa như vậy.

**Burn rate là đo mức tiêu thụ ngân sách chất lượng dịch vụ**, không tự đo injection attempts hay security posture.

## 30. PromQL: burn rate từ HTTP 5xx như SLI minh họa

Với SLO 99,9%, giả sử `5xx` là **bad events duy nhất** (một simplification phải ghi rõ):

```promql
(
  sum(rate(http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[1h]))
  /
  clamp_min(
    sum(rate(http_requests_total{
      service="orders-api"
    }[1h])), 1e-9
  )
) / 0.001
```

Nếu kết quả là 14, nghĩa là observed bad-event ratio đang gấp 14 lần budget fraction.

Không áp công thức này máy móc nếu:

- API returns 200 cho business failures ảnh hưởng user.
- HTTP 429 do service overload cần tính bad theo SLO policy.
- WAF blocks/400s là expected rejections.
- User-perceived errors xảy ra trước/ngoài server metric.
- Có synthetic, bot/internal, health traffic làm lệch baseline.
- Traffic và bad-event counters có khác sampling sources.

**SLI phải phản ánh trải nghiệm mà SLO cam kết, không chỉ tên metric dễ lấy.**

## 31. Detection rules không dựa chỉ vào 5xx

Một bộ signal an toàn hơn cho SQL injection suspicion có thể yêu cầu:

1. `input.validation.rejected` tăng ở cùng route/action.
2. `db_errors_total{category="syntax"}` tăng từ cùng service role.
3. New query fingerprints trên workload không phải migration.
4. Authz denied hoặc RLS/tenant mismatch signals.
5. Unusual result-volume/export job activity.
6. Change window/release/config correlation.
7. Không có matching approved feature/test campaign.

Ví dụ:

```text
Validation rejects spike + DB syntax errors
  -> Review input-to-query construction immediately

New DB object access by API role
  -> Escalate as security anomaly even with 0 HTTP errors

Only 4xx spike with no DB queries/side effects
  -> Could indicate functioning defense; triage source/cause
```

**Một rule dạng “chuỗi UNION SELECT trong log = injection” có nhiều false positives và privacy risks**. Ưu tiên semantic categories và baseline của những queries/actions đã được phép.

## 32. Phát hiện thay đổi tỷ lệ so với baseline

Một ví dụ heuristic:

```text
current validation reject ratio = 12%
baseline reject ratio = 1.5%
traffic volume sufficient
baseline built from comparable route/client/time
recent release absent
     |
     v
Investigation signal
```

Một ratio tăng 8 lần đáng xem, nhưng nguyên nhân có thể là:

- Một client version mới gửi sai schema.
- Một bot/crawler quét API.
- WAF rule mới chặn traffic trước đây đã qua.
- Gateway đổi URL decoding.
- Test automation chạy vào production.
- API contract change chưa phối hợp.
- Người dùng thực sự gặp form validation bug.
- Injection probing.

Cần xem **raw counts, số affected users/clients, error reason mix, deployments và sink access**. Một baseline thay đổi theo giờ/mùa cần xử lý các yếu tố đó.

## 33. Lệch baseline do deploy và client rollout

Trước khi đánh dấu security incident, kiểm tra:

- Commit/image/release SHA.
- Feature flag/policy bundle version.
- API schema versions.
- Client SDK/app version.
- Proxy/WAF rule version.
- DB migration/ORM version.
- Certificates/credential rotation.
- New endpoint/route matcher.
- New default status mapping.
- Metrics naming/label instrumentation changes.

Ví dụ:

```text
15:00 rollout new form validation
15:05 422 ratio jumps from 1% to 15%
15:08 5xx remains stable
15:10 mobile client v1 sends deprecated field
```

Đây có thể là **compatibility regression**. Tuy vậy, security check không nên bị tắt vội chỉ để hạ 422; cần sửa contract/migration hoặc thiết kế versioned compatibility an toàn.

**Thay đổi lỗi trùng thời điểm deploy là tín hiệu, không phải bằng chứng cuối cùng về root cause.**

## 34. Error amplification qua retry và backoff

Một client có thể retry khi thấy lỗi:

```text
1 logical request
    |
    v
attempt #1 -> 503
    |
    v
attempt #2 -> 503
    |
    v
attempt #3 -> success
```

Nếu metrics đếm từng HTTP attempt, ta thấy 2/3 error ratio ở attempts, trong khi user operation cuối cùng thành công. Cả hai phép đo có giá trị khác nhau.

Nên có:

- Attempt-level error metrics.
- Logical operation outcome metrics (khi có correlation đáng tin).
- Retry count và reason.
- Max retries/backoff/jitter.
- Request deadlines và cancellation.
- Idempotency keys cho actions có side effects.
- Distinguish client retry storms vs fresh requests.

**Không tự coi mọi 503 là injection probing** khi retry storm có thể tạo tỷ lệ lỗi cao từ cùng một lỗi gốc.

## 35. Batch, GraphQL và HTTP 200 chứa lỗi nghiệp vụ

Một GraphQL response có thể trả HTTP 200 với:

```json
{
  "data": null,
  "errors": [
    {"message": "Operation not allowed"}
  ]
}
```

Một batch có thể trả 207 hoặc 200 với một số items fail.

Nếu chỉ đo 5xx, những lỗi này **không xuất hiện trong error ratio** dù người dùng thấy thất bại.

Đề xuất:

- Đo per-operation/per-field failures với bounded labels.
- Không dùng raw GraphQL query làm label.
- GraphQL operation name có thể do client điều khiển; chuẩn hóa sang **server-known operation ID** hoặc capped allowlist.
- Tách validation deny/authorization reject khỏi server failure.
- Với batch, biết tổng items, successful/failed count và partial side effects.
- Định nghĩa SLI theo logical operation contract.

**Monitoring phải đặt ở đúng tầng kết quả người dùng quan sát**, không chỉ ở HTTP transport.

## 36. OpenTelemetry: spans, attributes và sampling

Distributed tracing giúp trả lời:

- Request nào tăng lỗi?
- Lỗi xảy ra tại validation, authorization, DB hay template?
- Dependency latency ở đâu?
- Có retry/circuit breaker không?
- Một request có gọi DB sau khi validation reject không?
- Trace có liên quan đến deployment/region nào?

Các nguyên tắc:

1. Gắn service/route/operation attributes có cardinality thấp.
2. Dùng error-type/class chuẩn hóa khi có thể.
3. Tránh raw request body, headers chứa secrets, SQL bind values và user text.
4. Trace context (traceparent) có thể đi qua boundary từ client; **không lấy trace ID làm authority của danh tính**.
5. Sampling có thể làm mất các traces quan trọng; metrics counters cần đại diện đầy đủ traffic hoặc có mô hình sampling rõ.
6. Exemplars liên kết một số metric observations với trace được chọn, nhưng trace vẫn cần privacy safeguards.
7. Phân biệt SpanStatus/error conventions với HTTP status; HTTP 4xx không nhất thiết là server span ERROR theo mọi semantic convention.

**Trace là công cụ giải thích request cụ thể; metrics là công cụ đo tần suất**, không nên lấy sample trace count làm denominator hệ thống.

## 37. Trace sampling và security signals

Một trace system chỉ lưu 1% traffic không thể cung cấp raw error counts đầy đủ nếu không điều chỉnh.

Ví dụ:

```text
1000 requests
  20 validation rejects
  10 server failures

1% random trace sample:
  might capture 0 or 1 failure by chance
```

Do đó:

- Instrument **counters** ở source trước sampling khi cần accuracy.
- Dùng head/tail sampling phù hợp với high-value error traces và giới hạn privacy/cost.
- Nếu traces được sample, ghi rõ rates chỉ ước lượng từ sample theo method nào.
- Giữ query/error identifiers ở logs/events thay vì raw input.
- Tail sampling latency và ingest delays có cost; không bật vô hạn.
- Sensitive operations cần compliance audit riêng, không dựa trên trace sampling.

## 38. Node.js/Express: HTTP request counter có bounded labels

Ví dụ với `prom-client` (tên packages/APIs cần kiểm theo version runtime):

```javascript
const express = require("express");
const client = require("prom-client");

const app = express();

const requests = new client.Counter({
  name: "http_requests_total",
  help: "HTTP requests by bounded route and status class",
  labelNames: ["service", "route", "method", "status_class"]
});

app.use((req, res, next) => {
  res.on("finish", () => {
    // req.route có thể chưa có nếu route không match.
    // Chỉ dùng route template, không dùng req.originalUrl.
    const routeTemplate = req.route?.path || "unmatched";
    const method = new Set(["GET", "POST", "PUT", "PATCH", "DELETE"])
      .has(req.method) ? req.method : "OTHER";

    requests.inc({
      service: "orders-api",
      route: routeTemplate,
      method,
      status_class: Math.floor(res.statusCode / 100) + "xx"
    });
  });

  next();
});
```

Đây là **minh họa**; nếu router mount paths hoặc dynamic route templates, cần bảo đảm `routeTemplate` đã được chuẩn hóa và có bounded cardinality (không dùng arbitrary strings từ custom router). Với unmatched routes, constant `"unmatched"` giảm cardinality.

Một số caveats:

- Có `finish` khi response hoàn tất; client disconnect trước finish có thể được quan sát qua `close`/request-abort metrics riêng.
- Một exception trước khi response status được set có thể không được ghi đúng nếu central error handler không phản hồi.
- Chọn instrumentation middleware order để đo cả routes mong muốn và không đếm duplicate.
- `http_requests_total` với registry mặc định cần scrape endpoint được bảo vệ theo policy; không lộ metrics nhạy cảm công khai.
- Với metrics cho security rejections, instrument **tại guard** thay vì suy từ 4xx status alone.

## 39. FastAPI: metrics ở middleware và error boundary

Một sketch với Python `prometheus_client`:

```python
from fastapi import FastAPI, Request
from prometheus_client import Counter

app = FastAPI()

http_requests = Counter(
    "http_requests_total",
    "Requests grouped by bounded operation and status class",
    ["service", "route", "method", "status_class"]
)

@app.middleware("http")
async def count_http_requests(request: Request, call_next):
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        route_name = getattr(route, "name", None) or "unmatched"

        allowed_methods = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        method = request.method if request.method in allowed_methods else "OTHER"

        # route_name phải là ID/tên route do server sở hữu,
        # không biến user-provided path thành label.
        http_requests.labels(
            "orders-api",
            route_name,
            method,
            f"{status_code // 100}xx"
        ).inc()
```

Caveats:

- Một số middleware execution patterns có thể không cung cấp `scope["route"]` như mong đợi ở mọi framework/version; fallback `unmatched` cần kiểm thử thật.
- Khi `call_next` ném exception, `status_code` mặc định 500 là một **operational error attempt**, nhưng actual response có thể được tạo bởi outer middleware; test sau khi stack hoàn tất.
- Trường hợp disconnect/streaming failure cần metrics riêng; response object returned không đồng nghĩa toàn bộ body đã gửi.
- Nếu instrument cả Prometheus ASGI middleware sẵn có, tránh double count.
- Bảo vệ metrics endpoint và cấu hình workers/multiprocess registry đúng để counter không bị mất/sai.

**Ví dụ chứng minh pattern instrument bounded labels**, không phải bộ instrumentation hoàn chỉnh cho mọi ASGI deployment.

## 40. Micrometer/Spring Boot: counters và route templates

Trong Spring Boot, Micrometer + Observation/Actuator thường cung cấp HTTP server request metrics theo cấu hình và version.

Review:

- Metrics instrumentation đang dùng route/method/status/outcome attributes nào?
- Dynamic URI labels có được biến thành route templates không?
- Có bị ghi raw `/orders/{actualId}` hoặc query string làm label không?
- Validation failures và AccessDeniedExceptions được gắn status chính xác không?
- GraphQL/batch logical outcomes có metrics riêng không?
- SQL driver exceptions có tag `errorCode` với cardinality bounded không?
- Custom metrics có trùng count với framework metrics không?
- Endpoint Actuator/Prometheus có được bảo vệ truy cập không?
- PII/trace attributes có được lọc không?

Một custom counter nên có labels hạn chế:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class ValidationMetrics {
    private final MeterRegistry registry;

    public ValidationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void rejected(String routeId, String reasonCode) {
        // Caller phải bảo đảm cả hai lấy từ server-owned allowlists.
        Counter.builder("security.validation.rejections")
            .tag("route", routeId)
            .tag("reason", reasonCode)
            .register(registry)
            .increment();
    }
}
```

Không gọi hàm này với raw `request.getRequestURI()` hoặc `exception.getMessage()`.

## 41. Go net/http: wrapper quan sát status

Trong Go, một HTTP handler wrapper có thể ghi status:

```go
package main

import "net/http"

type statusWriter struct {
    http.ResponseWriter
    status int
}

func (w *statusWriter) WriteHeader(code int) {
    if w.status == 0 {
        w.status = code
    }
    w.ResponseWriter.WriteHeader(code)
}

func (w *statusWriter) Write(p []byte) (int, error) {
    if w.status == 0 {
        w.status = http.StatusOK
    }
    return w.ResponseWriter.Write(p)
}

func instrument(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        wrapper := &statusWriter{ResponseWriter: w}
        next.ServeHTTP(wrapper, r)

        status := wrapper.status
        if status == 0 {
            status = http.StatusOK
        }

        // Increment a counter with SERVER-OWNED route ID and
        // status class; never use r.URL.String() as a label.
        _ = status
    })
}
```

Đây là **minh họa đơn giản, không phải drop-in production middleware**:

- Wrapper thay đổi interface behavior nếu underlying writer hỗ trợ `http.Flusher`, `http.Hijacker`, `http.Pusher`, `io.ReaderFrom` hoặc các capability khác.
- Panics, connection close và response streaming có thể cần instrumentation đặc biệt.
- Một route ID nên được framework router cung cấp hoặc đặt từ code, không lấy raw path.
- Với HTTP status 0 trước response, Go có implicit 200 trên write, nhưng timing của header/body cần phân biệt.
- Dùng instrumentation library đã kiểm chứng khi có để tránh phá transport semantics.

## 42. Metrics ở security guard thay vì chỉ HTTP status

Một endpoint có thể trả `404` cho resource ngoài tenant để hạn chế enumeration. Nếu cần biết nó là authorization deny, không thể suy chỉ từ HTTP 404.

Instrument tại policy layer:

```javascript
function recordPolicyOutcome({ routeId, actionId, result }) {
  // routeId/actionId từ server-owned allowlists.
  // result là normalized trusted policy outcome.
  const decision = ["permit", "deny", "indeterminate"]
    .includes(result.decision)
      ? result.decision
      : "indeterminate";

  authzDecisionsTotal.inc({
    route: routeId,
    action: actionId,
    decision
  });
}
```

Đây là **sketch**: `authzDecisionsTotal` là counter được định nghĩa trong ứng dụng và phải dùng label names tương ứng.

Các nguồn cần liên hệ:

- HTTP 404/403 route request count.
- App policy decision count.
- DB query invocation count.
- Business resource count.
- Audit events với source/provenance.
- Per-resource authorization test coverage.

**Một guard Deny và không có DB side effect là sự kiện bảo vệ thành công**, dù dashboard “4xx errors” vẫn tăng.

## 43. Query fingerprint thay raw SQL text

Một query fingerprint có thể giúp phát hiện **cấu trúc truy vấn ngoài baseline**.

Ví dụ:

```text
orders.list_by_tenant
orders.detail
orders.update_status
```

Điều nên ghi:

- Server-owned query family ID.
- DB role/service.
- Operation type.
- Bounded error class.
- Latency/timeout.
- Relation/collection category theo audit scope.

Không dùng SQL text có user values làm metric label. Nếu lưu fingerprints như hash, phải tính cardinality và privacy; một hash cho mọi query khác nhau vẫn có cardinality cao và khó review.

Một số hệ quản trị tự nhóm queries theo shape nhưng thuật toán khác nhau; một shape mới có thể là release hợp lệ. **Fingerprint không chứng minh query an toàn hay injection thành công**, chỉ là tín hiệu cần ghép với quyền và dataflow.

## 44. WAF/edge anomaly: blocked không có nghĩa compromised

WAF có thể gửi:

```text
action=block
rule_id=known-bounded-rule
route_class=api
source_category=unknown
```

Một tăng WAF blocks có thể xuất phát từ:

- Automated scans.
- Legitimate user input chứa SQL/HTML-looking text.
- Rule mới bật quá chặt.
- CDN/proxy encoding mismatch.
- Crawlers/search bots.
- Malformed client SDK.
- Một cuộc dò thử injection có thật.

Phân biệt:

- Edge blocked requests **không vào backend**.
- Backend 4xx do validation **đã vào app**.
- DB error events **thường yêu cầu một query đã được gửi**, nhưng có thể là application bug.
- DB successful operation ngoài policy có thể nghiêm trọng hơn hàng nghìn WAF blocks.

**Không cộng edge WAF blocks vào backend request denominator** trừ khi SLI/traffic semantics được định nghĩa lại rõ ràng; khác source có thể gây double count và lệch tỷ lệ.

## 45. Detection với 401/403 theo principal: bảo vệ privacy và tránh phản tác dụng

Một actor có nhiều denials không tự động là attacker. Các yếu tố:

- User ở tenant khác do UI navigation bug.
- API client với cached token hết hạn.
- Service account bị rotate credentials.
- Bot thử unknown resource IDs.
- Một network NAT chia sẻ hàng nghìn người dùng.
- Invalid requests phát ra bởi synthetic monitors.

Nếu muốn per-principal threshold:

- Sử dụng **trusted identity** sau authn.
- Nếu chưa xác thực, dùng bounded network grouping/rate-limit features có privacy policy.
- Không đưa user ID/email/IP raw vào Prometheus labels.
- Sử dụng security event store có access controls và aggregation/tokens phù hợp.
- Ưu tiên progressive mitigation: challenge, throttling, step-up auth và triage.
- Không khóa nhiều accounts chỉ vì attacker có thể chủ động sinh 401/403.
- Có whitelist/exceptions thời hạn cho test/maintenance nhưng không tắt authorization.

## 46. Alert routing và severity theo hậu quả

Gợi ý routing:

| Signal | Người xử lý chính | Ưu tiên gợi ý |
|---|---|---|
| 5xx burn-rate vượt SLO diện rộng | Service on-call/SRE | Cao |
| DB syntax errors spike sau deploy | App+DB owners | Vừa–cao |
| Validation rejects spike ở route mới | API owner + security review | Vừa |
| WAF blocks spike không backend effects | Edge/security operations | Tùy mức |
| App role thực thi DDL trái policy | Security/DB on-call | Cao |
| Cross-tenant authorization deny spike | Product/security | Vừa–cao |
| Audit pipeline mất coverage | Security operations | Cao nếu forensic bắt buộc |
| Prompt/tool policy rejects tăng | AI/tool/security owners | Vừa, tùy action |
| Public docs bot 404 spike | Ops, có thể theo dõi | Thấp |
| Error telemetry lộ token/PII | Security/privacy incident process | Cao theo scope |

Ưu tiên không chỉ theo con số `error_rate` mà còn theo **tài sản, quyền, scope, confidence, hậu quả và tính cấp bách**.

## 47. Alert anti-noise: dedup, grouping và inhibition

Một DB outage có thể sinh hàng loạt alerts:

```text
DB connection errors
  -> API 5xx
  -> GraphQL failures
  -> queue retries
  -> export job errors
```

Nếu page bốn nhóm vào cùng một người với không có context, phản ứng có thể chậm hơn.

Thiết kế:

- Group theo environment/service/failure domain và time.
- Tạo top-level availability incident.
- Inhibit downstream symptom pages khi parent incident được xác nhận (theo policy).
- **Không inhibit security critical events** như privilege changes hoặc audit tampering chỉ vì đang có DB outage.
- Giới hạn notification storm và giữ event evidence.
- Alert chứa runbook link, current ratio/count, target SLO, implicated routes/regions.
- Không đính kèm raw customer payloads hoặc SQL statements vào thông báo rộng quyền.
- Có ownership và escalation khi on-call không ack.

## 48. Một cảnh báo Prometheus rule minh họa

Ví dụ YAML cho Prometheus Alerting Rules:

```yaml
groups:
  - name: orders-api-availability
    rules:
      - alert: OrdersApiHigh5xxRatio
        expr: |
          (
            sum(rate(http_requests_total{
              service="orders-api",
              status_class="5xx"
            }[5m]))
            /
            clamp_min(
              sum(rate(http_requests_total{
                service="orders-api"
              }[5m])),
              1e-9
            )
          ) > 0.03
          and on()
          (
            sum(increase(http_requests_total{
              service="orders-api"
            }[5m])) > 100
          )
        for: 5m
        labels:
          severity: warning
          team: orders
        annotations:
          summary: "Orders API has high 5xx ratio"
          description: "Review SLO, recent deploy and dependencies"
```

Giải thích:

- `expr` yêu cầu ratio >3% và tối thiểu 100 requests trong **rolling 5-minute window**.
- `for: 5m` đòi điều kiện còn đúng trong 5 phút đánh giá, không có nghĩa chính xác 5 phút lỗi liên tục trong mọi sampling scheme.
- Ngưỡng/scope mang tính **minh họa**, không có tính chuẩn hóa cho mọi hệ thống.
- Rule không bắt 4xx abuse hoặc DB successful out-of-policy access.
- Nếu service metric biến mất, rule này có thể không fire; cần `absent`/`up`/ingestion-health alerts riêng.
- Khi testing rule, xem series label matching, Prometheus evaluation interval, counters và restart.

**Không copy trực tiếp rule tới production mà chưa xác minh metric labels, route filtering và SLO policy.**

## 49. Khi telemetry biến mất: no data khác với no errors

Một trong những lỗi monitoring nguy hiểm nhất:

```text
Metric stopped arriving
        |
        v
Dashboard shows "No data"
        |
        v
Operator interprets as 0% errors
```

Nếu agent chết, exporter bị misconfig hoặc route mới không instrument, một biểu thức error ratio có thể **không có series**. Nó không phải số 0.

Cần cảnh báo riêng:

- Exporter/scrape target `up == 0` trên targets được biết.
- `absent(...)` với metric luôn phải xuất hiện theo policy.
- `last_over_time` / time since last sample khi phù hợp với kiểu metric.
- Ingest lag/dropped-series tại remote-write và collector.
- Metrics registry cardinality limits/exceeded samples.
- Release nào đột nhiên mất labels/route metrics.
- Canary synthetic requests tạo events đúng.
- Một nguồn DB audit mất logs hoặc quyền đọc thay đổi.

Lưu ý `absent` có semantics trên **series/filter cụ thể**; nếu route vốn không có traffic thì không thể dùng sự vắng mặt của request counter làm bằng chứng exporter hỏng. Dùng heartbeat/health signal độc lập.

**Monitoring pipeline cũng cần monitoring, nếu không hệ thống có thể “khỏe” vì không còn nhìn thấy bệnh.**

## 50. Tỷ lệ lỗi trong nhiều regions/replicas

Một service chạy nhiều replicas:

```text
Region A: 1.000 req, 0 error
Region B:    50 req, 25 errors
```

Toàn hệ thống: 25 / 1.050 ≈ 2,38% lỗi. Region B riêng: 50%.

Nếu gộp mọi instance trước, có thể che incident cục bộ. Nhưng nếu alert từng pod với lưu lượng thấp, dễ noisy.

Thiết kế:

1. Có service-wide summary.
2. Có region/cluster segmentation cho incident localization.
3. Theo dõi deployment version để tìm canary errors.
4. Áp minimum volume và multi-window cho alerts cục bộ.
5. Tránh per-pod pages trùng lặp nếu cùng root cause.
6. Đo user-impact theo traffic (weighted) khi tổng hợp, không lấy **trung bình số học của ratios từ các replicas**.
7. Không tạo label giá trị không giới hạn cho request/user.

**Tổng ratio đúng là tổng errors chia tổng requests**, không phải trung bình tỷ lệ của các nhóm có traffic khác nhau.

## 51. Client-side errors và những lỗi không có HTTP 5xx

Một API có thể trả 200 nhưng user vẫn bị lỗi nếu:

- Browser parse response như JSON nhưng body không đúng contract.
- DOM render fails.
- CSP chặn script hợp lệ sau rollout.
- JavaScript exception ngăn thao tác.
- Browser không gửi request vì kết nối/offline.
- Client nhận dữ liệu thiếu field do schema mismatch.
- API trả 200 với `{"ok":false}` mà client coi là failure.
- CORS/network failure ngăn browser đọc response.

Với security:

- Browser-side CSP reports có thể liên quan XSS mitigation.
- Unexpected DOM markup từ untrusted content có thể là XSS sink dù server trả 200.
- Client errors tăng có thể do một HTML encoding change hoặc template rollout.
- Không tự thu full user input, DOM snapshots hay session tokens để debug.

Định nghĩa **user-perceived SLI** khi phù hợp và liên kết qua safe request/trace IDs. Không coi mọi browser exception là injection; extensions, browser compatibility và lỗi mạng tạo nhiễu.

## 52. Permission errors ở database không luôn thành HTTP 403

Một database `permission denied` có thể được application chuyển thành 500/503. Một API `403` có thể xuất hiện **trước khi truy vấn database**. Hai event khác nhau về nguồn.

Ví dụ:

```text
API authz Deny
   -> 403
   -> DB not called

DB role insufficient privilege
   -> SQLSTATE 42501
   -> application maps 500/503
```

Để biết hệ thống fail-closed:

1. Kiểm tra bảo vệ API: authn/authz decision.
2. Kiểm tra DB role/object action.
3. Xác nhận side effects/reads có diễn ra không.
4. Kiểm tra error-mapping code.
5. Không đếm DB denied access thành “người dùng bị từ chối” nếu source không biết end user.
6. Không cho error handler retry bằng admin DB role để hạ error count.

**Monitoring không được tạo động cơ khôi phục tỷ lệ 200 bằng cách bỏ quyền.**

## 53. High error rate do policy rollout: security vs availability

Một role/tenant policy update sai có thể làm `403` tăng mạnh. Cách xử lý:

- So sánh authz outcomes theo policy version và affected routes.
- Xác minh deploy/feature flag history.
- Kiểm tra một số principals/resources được phép với synthetic fixtures.
- Không nhảy ngay từ Deny sang Permit-all.
- Rollback về **last-known-good trusted policy** nếu có quy trình và kiểm soát version.
- Xác định quyền đã bị revoke có được phép khôi phục hay không.
- Bảo vệ audit trails cho policy changes.
- Thông báo ảnh hưởng đến user hợp lệ mà không tiết lộ resources của người khác.

**Sửa 403 regression bằng mở toàn bộ quyền là chuyển availability issue thành security incident.** Thiết kế runbook rollback/exception có scope và thời hạn.

## 54. False positives và false negatives trong injection detection

Một signal classifier có thể nói “suspicious” vì:

- Nhiều errors ở một route.
- SQL parser exceptions tăng.
- WAF rule matches.
- Unusual input rejection reasons.
- Query fingerprints mới.
- Export volume bất thường.

**False positive:** traffic/bug hợp lệ bị cho là attack, ví dụ người dùng tìm ký tự `'` trong tên sản phẩm.

**False negative:** injection thành công và trả HTTP 200; hoặc attacker dùng query shape đã quen thuộc; hoặc telemetry không được thu ở DB sink.

Để giảm sai số:

1. Có ground-truth fixtures từ code paths và regression tests.
2. Kết hợp nhiều nguồn độc lập.
3. Hạn chế dựa vào chuỗi payload.
4. Dùng suppression có phạm vi/thời hạn và audit.
5. Review detection sau incidents/release changes.
6. Không tự đưa source actor vào denylist vĩnh viễn chỉ vì một 5xx.
7. Đo precision/recall trên tập test có nhãn thật khi có thể, không tự bịa accuracy percentage từ production alerts không có xác nhận.
8. Giữ khả năng điều tra successful operations ngoài policy.

**Không có detector nào chỉ dựa vào error rate có thể chứng minh không còn injection.**

## 55. Phát hiện saturation/resource DoS đi cùng error rate

Một loại injection/resource abuse có thể gây:

- Regex backtracking kéo dài.
- Deep JSON/XML parsing.
- Template recursion/work explosion.
- NoSQL aggregation hoặc SQL query scan nặng.
- Command execution timeouts.
- Excessive LLM/tool call loops.
- Queue retry storms.

Trong nhiều trường hợp **latency/saturation tăng trước khi 5xx tăng**.

Đo:

- P95/P99 request durations theo route.
- Parser/validator durations.
- DB query latency/timeouts.
- CPU/memory/inflight requests.
- Worker queue depth/age.
- Thread/connection pool saturation.
- Retry counts/drops.
- Request body sizes (bounded histograms).
- Tool-call duration/budgets.

**Error rate bằng 0 không chứng minh an toàn tài nguyên** khi hệ thống vẫn đang chậm dần. Theo dõi latency và saturation song song với error metrics.

## 56. Case study 1: 500 tăng sau query-builder deployment

### 56.1. Bối cảnh

Một API tìm kiếm đơn hàng:

```text
GET /api/orders?sort=created_newest
```

Dịch vụ dùng server-owned sort allowlist và bind values cho tenant/filter. Sau một release, một code path mới dùng sort field chưa được map đúng, SQL parser từ chối statement.

Telemetry:

```text
15:00 deploy version R
15:05 5xx ratio orders.search: 0.2% -> 9%
15:06 db_errors_total{category="syntax"} rises
15:07 query fingerprint family differs from baseline
15:08 4xx validation rejects stable
```

### 56.2. Triệu chứng chưa đủ chứng minh injection

Một error rate 9% và SQL syntax errors tăng **không có nghĩa user đã kiểm soát SQL syntax**. Cần xác minh:

- New code path lấy `sort` từ đâu?
- Có allowlist server-owned không?
- Query SQL text được tạo từ constant fragments hay raw input?
- DB role có quyền ngoài phạm vi không?
- Có query thành công với shape ngoài policy không?
- Client input/schema có thay đổi không?
- DB migration có deploy đúng thứ tự không?

### 56.3. Hành động xử lý

1. Preserve deploy/metrics/DB audit slices.
2. Rollback hoặc sửa query builder nếu regression rõ.
3. Không thay prepared statements bằng raw SQL fallback.
4. Không bỏ tenant filters để giảm số lỗi.
5. Xác minh DB permissions và scoped queries.
6. Thêm regression tests cho mọi allowed sort keys và unknown keys.
7. Theo dõi 5xx, SQLSTATE categories và query fingerprint trở về baseline.
8. Viết postmortem về code review, release gating và error mapping.

**Lesson:** high error rate có thể phát hiện lỗi nguy hiểm trước khi bị khai thác, nhưng phân tích query construction mới phân biệt bug và injection.

## 57. Case study 2: validation rejects tăng nhưng guard hoạt động đúng

### 57.1. Bối cảnh

Một endpoint JSON nhận typed filter:

```json
{
  "status": "paid",
  "sort": "created_newest"
}
```

Backend reject unknown JSON keys và schema type errors trước DB.

Quan sát:

```text
400/422 ratio: 2% -> 28%
WAF blocks: tăng
DB query calls: ổn định
DB syntax errors: không tăng
Protected data access: không có bất thường được thấy
```

### 57.2. Các giả thuyết

- API probing từ automated sources.
- Mobile SDK rollout gửi field deprecated.
- WAF rule mới tạo false positives.
- Client gửi wrong content type.
- A/B experiment mismatch.
- Một bot thử cấu trúc filter không thuộc API DSL.

### 57.3. Kiểm chứng

- So sánh server-owned `reasonCode`.
- Xem client versions/deployment.
- Check traffic volume, unique trusted actors, region.
- Xác minh requests bị reject **trước DB side effects** qua instrumentation/test.
- Dùng bounded security logs và audit; không in raw JSON filters.
- Nếu do legitimate client, triển khai compatibility/versioning có schema rõ.
- Nếu nghi probing, tăng giám sát/rate limiting có policy và review.

**Lesson:** 4xx tăng có thể biểu hiện **phòng vệ đang từ chối input không hợp lệ**. Đừng nới schema thành “accept arbitrary operators” để hạ biểu đồ lỗi.

## 58. Case study 3: lỗi 503 do policy engine timeout

Một endpoint trả dữ liệu nhạy cảm yêu cầu policy Permit. Khi policy backend timeout:

```text
authz_decisions_total{decision="indeterminate"} increases
http_requests_total{status_class="5xx"} increases
db_query_calls for protected route stays low/zero
```

Hành vi **đúng về security**: không trả dữ liệu khi chưa có Permit. Hành vi **cần sửa về availability**: khôi phục policy dependency.

Runbook:

1. Kiểm tra 503 và Indeterminate trùng thời gian.
2. Xác minh protected queries không chạy ngoài scope.
3. Kiểm tra policy engine health, credentials, network, cache expiry.
4. Không bật global allow-all.
5. Nếu có trusted last-known-good policy, kích hoạt chỉ trong policy/version/TTL đã được phê duyệt.
6. Giữ public functions độc lập nếu có.
7. Reconcile operations có outcome unknown.
8. Sau recovery, recheck cache revocation và metrics.

**Một high 5xx rate có thể đi kèm fail-closed đúng**, trong khi vẫn là một availability incident nghiêm trọng.

## 59. Case study 4: scanner làm tăng 404 nhưng không tới sink

Một reverse proxy chặn một lượng lớn requests tìm đường dẫn không tồn tại. 404 tăng trên edge, nhưng backend requests và DB syntax errors không đổi.

Điều cần kiểm:

- Edge logs có source/proxy authenticity không?
- Rule/route nào tạo 404?
- Có traffic thực tới application interpreter không?
- Có site/tenant nào bị ảnh hưởng availability?
- Có rate-limit/edge protection được bật đúng không?
- Có false-positive do thay đổi path rewrite?
- Metrics edge có đang bị trộn với backend request denominator?
- Có request-target log forging hoặc raw high-cardinality labels không?

Nếu không có backend effects, có thể đó là **edge scanning đã được chặn**, không phải evidence database compromise.

**Không tự tăng severity chỉ vì count lớn**, nhưng giám sát tác động đến tài nguyên edge và hiệu quả của controls.

## 60. Runbook triage High error rate

Một trình tự thực dụng:

1. **Xác nhận chất lượng telemetry:** `up`, samples, counter resets, ingest lag, label changes.
2. **Khoanh phạm vi:** service, route, method, region, version, client.
3. **Tính cùng lúc:** error count, request volume, ratio, time windows, latency.
4. **Phân loại:** 4xx expected rejects, 5xx, authn/authz, DB, parser, dependency.
5. **Xác định impact:** user transactions, data access, export, write operations.
6. **Đối chiếu change events:** deploy, schema, WAF, policy, API version, credentials.
7. **Tương quan trace/log/audit:** dùng request/query family IDs, không raw secrets.
8. **Tìm root cause:** code path, parser boundary, authorization, sink behavior.
9. **Kiểm tra injection controls:** parameter binding, output encoding, strict DSL, argv, RLS.
10. **Contain an toàn:** route limit, rollback release, reduce permissions, isolate job, patch unsafe code.
11. **Không fail open:** không tắt validation/authz hoặc dùng admin fallback.
12. **Theo dõi hồi phục:** ratios, absolute counts, saturation, users affected, data safety.
13. **Bảo toàn evidence:** có thời gian/source/provenance và retention.
14. **Postmortem:** thiếu signals nào, test nào không bao phủ và alert có noisy không.

**Mục tiêu của triage là bảo vệ dữ liệu và khả dụng, không chỉ làm đường biểu đồ quay về màu xanh.**

## 61. Quyết định containment dựa trên nhiều chứng cứ

Khi có 5xx/validation rejects bất thường, có thể:

- Tăng rate limits theo **bounded, fair policy**.
- Đặt circuit breaker cho dependency tùy risk.
- Bật stricter typed validation đã được test nếu input policy thiếu.
- Tạm pause export/background job có nguy cơ.
- Rollback một release gây query errors.
- Giảm DB privileges bị cấp quá rộng.
- Bảo vệ authz/gateway policy khỏi bypass.
- Giữ static/public operations hoạt động khi private path fail closed.
- Điều tra account/network sources theo quyền và pháp lý.

Không nên:

- Tự block mọi người dùng cùng một IP NAT.
- Tắt authorization để giảm 403/503.
- Ghi raw request bodies vào public dashboard.
- Bật SQL concatenation fallback để giảm parser errors.
- Kill toàn bộ jobs không có kế hoạch trạng thái/compensation.
- Suy đoán “tấn công chắc chắn” dựa trên một ratio.
- Thay evidence bằng screenshot duy nhất của chart.

## 62. Unit test: counter tăng đúng status class

Ví dụ dùng một test-specific fake counter:

```javascript
const assert = require("node:assert/strict");

function statusClass(statusCode) {
  if (!Number.isInteger(statusCode) ||
      statusCode < 100 || statusCode > 599) {
    return "unknown";
  }

  return Math.floor(statusCode / 100) + "xx";
}

assert.equal(statusClass(200), "2xx");
assert.equal(statusClass(401), "4xx");
assert.equal(statusClass(422), "4xx");
assert.equal(statusClass(500), "5xx");
assert.equal(statusClass(503), "5xx");
assert.equal(statusClass(0), "unknown");
```

Ở production, cần kiểm tra:

- Chỉ đếm **một request hoàn tất** một lần.
- 404 unmatched route vào label hữu hạn.
- Timeout/disconnect có signal riêng, không biến thành 200 giả.
- Middleware không đếm double khi retry nội bộ.
- Actual framework status đúng metric outcome.
- Exception guard không nuốt lỗi để trả `200`.
- Không có raw path/user ID trong label.

**Một test hàm `statusClass` không chứng minh middleware/request lifecycle đúng; cần integration tests.**

## 63. PromQL regression test với synthetic counters

Trước khi triển khai alert:

1. Có một route nhận 1.000 requests/5m, 0 lỗi.
2. Có một route nhận 200 requests/5m, 20 lỗi.
3. Có một route chỉ nhận 2 requests, 1 lỗi.
4. Có một instance restart counter giữa window.
5. Một target biến mất trong 10 phút.
6. Một router thay route label nhưng semantics không đổi.
7. Một bot tạo 10.000 404 ở edge, không vào backend.
8. DB policy engine 503 ảnh hưởng route private.
9. Một request retry ba attempts, một operation success.
10. Một sample series bị chậm do scrape gap.

Assertions:

- Service-wide ratio là **weighted ratio**, không trung bình route ratios.
- Route 20/200 có ratio 10%.
- Route 1/2 không page availability nếu minimum volume gate áp, nhưng có thể hiện dashboard.
- Counter resets không tạo error rate âm.
- Missing telemetry được cảnh báo health, không giả 0%.
- Edge 404 không bị gộp vào backend 5xx SLI.
- Policy Indeterminate có separate alert classification.
- Query expression cho vector labels khớp đúng.

Dùng `promtool test rules` hoặc test framework tương thích trong **quy trình CI riêng** theo deployment; bài học không cần chạy shell production để chứng minh các công thức.

## 64. Integration test: security rejects không gọi database

Ví dụ mock-oriented Python test:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_invalid_filter_rejects_before_database(
    api_client,
    scoped_order_repo
):
    scoped_order_repo.search = AsyncMock()

    response = await api_client.post(
        "/api/orders/search",
        json={"filter": {"unexpected": "field"}}
    )

    assert response.status_code in (400, 422)
    scoped_order_repo.search.assert_not_awaited()
```

Fixtures `api_client` và `scoped_order_repo` do ứng dụng thực định nghĩa. Test cần kiểm cả:

- Counter `validation_rejections_total` tăng một lần với reasonCode đúng.
- HTTP metrics ghi đúng status class.
- Không có DB read/write hoặc job enqueue.
- Error response không echo raw nested filter.
- Log không có token/PII.
- Trace attributes không chứa filter content.
- Authorization không tự fallback khi policy dependency lỗi.

**Một 422 được đếm đúng chỉ có giá trị security khi nó thực sự chặn việc sử dụng input sai grammar.**

## 65. Test mã lỗi DB và không fallback SQL không an toàn

Một test kết hợp:

```text
Given:
  safe SQL builder or driver returns a syntax/permission error

Expect:
  database_error_total{category=known-bounded-code} increments
  request ends with bounded server error
  no dynamic SQL string-concatenation fallback
  no privileged connection retry
  transaction rolls back when required
  no raw SQL bind values in logs/metrics

Separate:
  client bad input rejected before SQL builder
```

Cần test cả trường hợp:

- Query parser error do code release mới.
- DB role permission denied.
- Connection unavailable.
- Transaction conflict/retryable code.
- Unknown vendor error code.
- String exception message dài/chứa secrets.
- DB audit event output và correlation.

**Không map mọi database exception sang “SQL injection attempt”.** Gắn error code từ trusted driver và phân loại hợp lý.

## 66. Chaos test: khi dependencies lỗi đồng thời

Trong staging được phép:

- Policy service timeout → private route 503, không DB query.
- DB unavailable → 5xx tăng, bounded retry, không admin fallback.
- WAF rule mới có false positives → edge blocks tăng; hậu kiểm client impact.
- Metrics exporter down → alert telemetry health.
- Log collector down → bounded buffer/drop metrics.
- Parser overload/corpus tài liệu quá lớn → body/depth limits, không treo vô hạn.
- Worker retry storm → queue/backoff limits và operation idempotency.
- Client disconnect → xác định có side effects hay không và metrics riêng.
- Một upstream trả malformed JSON → error response generic, không leak raw body.
- Concurrent deployment/counter reset → rules không phát false 5xx rate.

Assertions: side effects/security gates đúng, alerts fire theo policy, false positives được giới hạn, không mất logs chứa secrets và không tạo tải ngoài quota.

**Chaos testing phải có rate/size/time caps và môi trường test độc lập**; không bắn payload nguy hiểm vào production shared infrastructure.

## 67. Đo chất lượng detector và cải tiến sau sự cố

Một detector nên có:

- **Alert coverage:** có nhìn thấy tình huống đã biết cần bắt không?
- **Precision:** trong alerts đã xác minh, bao nhiêu là true positives?
- **Recall:** trong tập incidents/test có nhãn, bao nhiêu được phát hiện?
- **Time to detect/triage:** từ sự kiện đến hành động.
- **False positive burden:** alerts không actionable/đánh thức on-call sai.
- **False negative analysis:** incident nào không tạo error rate spike?
- **Operational cost:** series cardinality, storage, on-call workload.
- **Privacy risk:** log leakage, PII/credentials exposure.
- **Adversarial robustness:** attacker có thể tạo noise để che event hoặc khóa người dùng khác không?

Không thể tính recall production nếu không biết mọi incidents. Có thể dùng **labeled test scenarios và confirmed incidents** để ước lượng, đồng thời nêu hạn chế tập dữ liệu.

Đặt lịch review sau rule changes/framework upgrades; suppression không có thời hạn sẽ tạo blind spots.

## 68. Bài tập thực hành: phân loại một bảng tỷ lệ lỗi

Dữ liệu **giả định** trong một cửa sổ 5 phút:

| Route | Requests | 5xx | 4xx | Ghi chú |
|---|---:|---:|---:|---|
| `orders.search` | 2.000 | 100 | 80 | SQLSTATE syntax lỗi sau release |
| `documents.download` | 800 | 0 | 160 | Nhiều requests ID ngoài scope |
| `auth.login` | 5.000 | 10 | 1.000 | Token invalid và rate limits |
| `public.docs` | 20.000 | 20 | 600 | Crawler traffic |
| `admin.roles` | 10 | 1 | 2 | Policy engine chập chờn |

Các câu hỏi:

1. Route nào có **5xx ratio** cao nhất và impact nào lớn nhất?
2. 4xx ratio ở `documents.download` có nghĩa guard sai không?
3. Route `admin.roles` có cần được theo dõi khác vì volume thấp nhưng quyền cao?
4. Cần thêm các sources nào để biết SQL syntax errors do injection hay deploy bug?
5. Có thể gộp toàn bộ 4xx và 5xx vào một alert chung không?
6. Việc đếm login invalid-token là availability error hay abuse signal?
7. Nếu metrics exporter của một region mất, có được giả error count = 0 không?

Đáp án định hướng:

- `orders.search` có 100/2.000 = **5%** 5xx; cần review query builder/release ngay.
- `admin.roles` có 1/10 = **10%** 5xx nhưng sample rất nhỏ; availability alert cần volume policy, security-impact alert riêng nếu privilege control lỗi.
- `documents.download` 4xx = 20%; có thể do probing hoặc link/caller bug; kiểm tra authorization outcome, source, resource scopes và DB access.
- `auth.login` 4xx nhiều có thể expected rejects; phụ thuộc type 401/429 và user experience.
- `public.docs` lỗi có thể do crawler/invalid paths; không che private routes.
- SQLSTATE/DB audit, code change, fingerprints, auth decisions và safe request correlation giúp phân tích, không chỉ error ratio.
- Mất telemetry là **unknown/no data**, không phải “0 lỗi”.

## 69. Quy trình code review High error rate monitoring

1. **Xác định đúng goals:** availability SLO, security rejects, injection detection hay audit coverage.
2. **Inventory entrypoints:** HTTP, GraphQL, queue, websocket, webhooks, worker và DB.
3. **Inventory sources:** gateway, app, policy engine, DB, WAF, browser, tracing, logging.
4. **Phân loại errors:** 4xx, 5xx, expected rejects, parser, auth, query, dependency, timeouts.
5. **Kiểm numerator/denominator:** cùng scope, window, source, status semantics.
6. **Kiểm time series labels:** route IDs và bounded error classes; không raw inputs.
7. **Kiểm counter/histogram/gauge:** rates/increases, resets, scrape gaps.
8. **Kiểm no-data handling:** `up`, heartbeat, exporter/collector health.
9. **Kiểm low traffic:** minimum volume gate và security event exceptions.
10. **Kiểm SLO math:** bad-event definition, budget fraction, burn-rate windows.
11. **Kiểm client/batch semantics:** GraphQL 200-errors, retries, partial results.
12. **Kiểm tracing:** source identity, sampling policy, privacy and spans status.
13. **Kiểm DB audit/query fingerprints:** syntax/permission errors theo role và objects.
14. **Kiểm false positives:** release/client/WAF changes, time-of-day, synthetic traffic.
15. **Kiểm false negatives:** successful injection không tạo lỗi, gaps trong collector.
16. **Kiểm alert routing:** service vs security, severity, dedup và inhibition.
17. **Kiểm remediation paths:** không tắt validation/authz, không mở SQL/NoSQL fallback.
18. **Kiểm response privacy:** logs không lộ PII, tokens, raw SQL/payload.
19. **Kiểm regression tests:** metrics counters, PromQL, sampling, guard side effects.
20. **Kiểm operational ownership:** dashboards, on-call, runbooks, review cadence.

## 70. Checklist triển khai High error rate

- [ ] High error rate được định nghĩa thành count, per-second rate hoặc ratio có đơn vị rõ.
- [ ] HTTP 4xx và 5xx được theo dõi riêng; expected rejects không bị gộp tùy tiện.
- [ ] Có taxonomy validation/authn/authz/DB/parser/template/WAF/tool error theo nguồn.
- [ ] Mẫu số cùng scope/source/time window với numerator.
- [ ] Có monitoring theo service và theo route/action nhạy cảm.
- [ ] Low-traffic endpoints có ngưỡng/logic riêng.
- [ ] Minimum volume được áp cho alerts cần sample size đủ.
- [ ] High-severity events độc lập không bị minimum volume làm mất.
- [ ] SLO/error budget và “bad event” được định nghĩa đúng user experience.
- [ ] Burn-rate alerts có windows, severity và review ngưỡng rõ.
- [ ] Metrics dùng counter/histogram/gauge đúng và xử lý restarts/resets.
- [ ] Không xem absent series là zero errors.
- [ ] Có exporter/collector `up`, ingest lag và drop metrics.
- [ ] Route labels là templates/IDs, không raw path/query/user text.
- [ ] Không có raw token, SQL text, filenames, user IDs trong metric labels.
- [ ] SQLSTATE/query errors được map thành bounded semantic categories.
- [ ] Query fingerprints có baseline/release correlation, không được xem là bằng chứng khai thác.
- [ ] Validation rejects và policy denials có source và enforcement outcomes rõ.
- [ ] Authz Indeterminate tách khỏi Deny.
- [ ] Có evidence cho queries sau validation rejects (kỳ vọng none).
- [ ] WAF blocked traffic không bị double count với backend metrics.
- [ ] Client-side/GraphQL/batch logical errors được đo nếu SLI cần.
- [ ] Retry attempts và logical operation failures được phân biệt.
- [ ] Traces sampling không được dùng làm total request denominator khi thiếu model.
- [ ] Logs structured, redacted, bounded và có protected retention.
- [ ] Error telemetry không làm lộ PII/secret/raw payload.
- [ ] DB audit và application security events được tương quan với provenance.
- [ ] Alert routing có service/security owners và runbook.
- [ ] Có grouping/dedup/inhibition hợp lý; security-critical alerts không bị che.
- [ ] Có dashboard traffic volume, 4xx/5xx, latency, saturation, deployment markers.
- [ ] Có regression tests cho 2xx/4xx/5xx instrumentation.
- [ ] Có tests counter reset/no-data/low traffic/multi-region aggregation.
- [ ] Có tests cho PromQL alert expression với synthetic counters.
- [ ] Có negative tests cho invalid JSON/filter/URL input mà không gọi DB/tool.
- [ ] Có tests kiểm tra authz timeout không dẫn tới protected side effects.
- [ ] Có chaos tests giới hạn tài nguyên trên staging.
- [ ] Có cảnh báo bảo vệ chính monitoring pipeline.
- [ ] Có cách xác minh exploit thành công dù error rate không tăng.
- [ ] Có postmortem đánh giá false positives/false negatives sau sự cố.
- [ ] Khi xử lý alert không bỏ prepared statements, schema validation hay authorization.

## 71. Liên hệ với các nhóm injection

| Nhóm | High error rate có thể báo hiệu | Điều phải kiểm tra ngoài error count |
|---|---|---|
| **SQL injection** | Syntax/permission errors, query shape anomalies | Parameter binding, dynamic identifier allowlist, DB roles |
| **NoSQL injection** | Selector/operator/type failures | Server-built DSL, nested schema, tenant authorization |
| **OS command/argument injection** | Invalid argv, nonzero exits, timeouts | Fixed executable/argv, operand policy, process audit |
| **LDAP/XPath injection** | Malformed query/filter errors | Variable binding và query grammar separation |
| **SSTI/template injection** | Template compile/render failures | Trusted template source, data binding |
| **XSS/HTML injection** | CSP violations, browser errors | Contextual output encoding, DOM tests, successful responses |
| **CSS/URL/SSRF** | Invalid URL, egress denials, timeout spikes | URL parser, DNS/IP/hops policy, network egress |
| **CRLF/header injection** | Header syntax rejects | Structured header APIs, control-character validation |
| **CSV formula injection** | Export validator rejects | Formula-safe export rules; may not cause errors |
| **Deserialization/XML/XXE** | Parse/depth/DTD errors | Bounded parser, no unsafe object/XXE resolution |
| **Regex ReDoS** | Timeouts, high CPU, 5xx/504 | Regex engine/pattern safety and input budgets |
| **BOLA/mass assignment** | 403/404, invalid fields | Per-resource authorization, no unauthorized DB effects |
| **Prompt injection** | Tool policy denies, malformed tool arguments | Tool authorization, instruction/data separation |
| **Database audit** | Permission/role/query anomalies | DB role/object activity and evidence integrity |

**High error rate chỉ là một triệu chứng có thể gặp**. Một lỗ hổng được khai thác thành công có thể chạy dưới ngưỡng lỗi bình thường hoặc không lỗi; vì vậy preventive controls, audit và kiểm thử security boundaries luôn là điều kiện chính.

## 72. Tổng kết

**High error rate** là một tín hiệu vận hành và bảo mật quan trọng khi được định nghĩa đúng, đo đúng và đối chiếu với các nguồn phù hợp. Nó giúp phát hiện regression, quá tải, parser/query errors, sự cố policy dependencies và những hành vi có thể liên quan injection. Nhưng **không có phép suy luận “nhiều lỗi = đã bị injection”** và cũng không có phép suy luận “ít lỗi = không có lỗ hổng”.

Sáu nguyên tắc chính:

1. **Đo đúng tỷ lệ.** Chia lỗi cho requests cùng scope/time/source; xem cả absolute count, low-traffic và counter resets.
2. **Phân loại đúng lỗi.** 4xx do validation/authorization có thể là defense success; 5xx là availability signal; SQL/NoSQL/template errors cần root-cause review.
3. **Đo nhiều chiều.** Kết hợp logs/metrics/traces/audit, latency/saturation, policy outcomes và deployment markers.
4. **Bảo vệ telemetry.** Không dùng raw input/SQL/PII làm metrics labels hoặc log mặc định; theo dõi chính pipeline.
5. **Alert có ngữ cảnh.** Dùng minimum volume, multi-window, SLO burn rate và severity theo tài sản/capability, kết hợp phát hiện high-impact events độc lập.
6. **Phản ứng an toàn.** Không giảm error rate bằng cách tắt validation/authz, fallback sang unsafe queries, bỏ tenant filters hoặc cho phép tools chạy khi policy lỗi.

Một luồng thực tế là **định nghĩa error taxonomy → instrument bounded events → tính error ratios/volumes đúng → so sánh baseline/SLO → tương quan audit/traces/deploy → xác minh trust boundary và side effects → remediate without fail-open → regression tests**.

Mục tiêu của monitoring không phải làm dashboard luôn xanh, mà là **biết khi nào và vì sao hệ thống lệch khỏi hành vi bảo mật dự kiến**, có đủ bằng chứng để xử lý và không biến việc giảm lỗi thành một lỗ hổng injection mới.
