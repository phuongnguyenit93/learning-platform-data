# Security signal trong metric: quan sát rủi ro bảo mật mà không tạo thêm bề mặt tấn công

## 1. Tình huống mở đầu: cảnh báo tăng đột biến nhưng chưa biết hệ thống an toàn hơn hay nguy hiểm hơn

Một SaaS phục vụ nhiều tenant nhận 10.000 yêu cầu đăng nhập trong 5 phút. Dashboard hiển thị:

~~~text
auth_login_failed_total tăng rất nhanh
HTTP 403 tăng 400%
Latency API gần như không đổi
CPU và memory vẫn bình thường
~~~

Nhóm vận hành có thể kết luận hệ thống đang bị brute-force. Nhưng còn những giả thuyết khác: một ứng dụng di động triển khai bản lỗi gửi token đã hết hạn, cấu hình SSO của một tenant bị sai, WAF vừa bật rule mới, hoặc bot thật đang dò tài khoản. **Metric đơn lẻ không phân biệt đầy đủ các trường hợp đó**.

Ngược lại, nếu một kẻ khai thác lỗi BOLA đọc hồ sơ tenant khác và API vẫn trả `200 OK` với độ trễ thấp, dashboard CPU/latency có thể trông hoàn toàn “xanh”. Hệ thống **hoạt động tốt theo SRE nhưng sai theo mục tiêu bảo mật**.

**Security signal trong metric** là việc biến sự kiện và trạng thái liên quan đến những **bất biến bảo mật** thành các phép đo tổng hợp, có ngữ nghĩa rõ, được bảo vệ và đủ khả năng phát hiện sai lệch để đội ngũ quan sát, điều tra và phản ứng.

Trong bài này, “signal” không phải mọi con số xuất hiện trên dashboard. Một tín hiệu hữu ích phải trả lời:

1. **Nó phản ánh bất biến/rủi ro nào?**
2. **Ai hoặc thành phần nào tạo ra số đo; có đáng tin không?**
3. **Tăng, giảm, bằng 0 hay biến mất biểu thị điều gì?**
4. **Có cần ngữ cảnh log, trace, audit hoặc trạng thái business để diễn giải không?**
5. **Nếu vượt ngưỡng, ai nhận cảnh báo và làm gì?**
6. **Tín hiệu có vô tình làm lộ PII, thông tin tenant hoặc credential không?**

Bài thuộc chương **Observability** trong module **Secure Design Principles**, mã dịch vụ `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định trust boundary, giảm attack surface và đánh giá quyết định kiến trúc trước triển khai. `SPECIAL_NOTE` được giao rỗng; không có ràng buộc học thuật bổ sung.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **security metric, log, trace, audit evidence, alert và detection**.
- Xây metric từ **threat model, security invariant và enforcement point** thay vì đếm các lỗi HTTP chung chung.
- Chọn đúng **counter, gauge, histogram**, label và aggregation cho các tín hiệu đăng nhập, phân quyền, tenant isolation, KMS, egress và thay đổi cấu hình.
- Thiết kế metric không biến **email, token, IP, user ID, document ID hoặc tenant ID nhạy cảm** thành label có cardinality cao.
- Đặt alert với baseline/denominator, điều kiện duy trì, ngưỡng và runbook có thể hành động, biết khi nào một con số **chưa đủ chứng cứ**.
- Bảo vệ pipeline telemetry khỏi mất dữ liệu, thao túng, nguồn không tin cậy và failure mode làm mất visibility.
- Kiểm thử cả **positive signal, negative signal, silent failure, alert routing và privacy** trong điều kiện cạnh tranh/sự cố.

## 2. Security observability khác observability hiệu năng như thế nào?

Observability thường được giới thiệu qua **metrics, logs và traces**. Cả ba vẫn quan trọng, nhưng security cần thêm **ngữ nghĩa ranh giới tin cậy, chính sách và kết quả của hành động**.

| Dữ liệu | Câu hỏi có thể trả lời | Điều không nên mặc định suy ra |
|---|---|---|
| **Metric** | Bao nhiêu lần, tốc độ nào, xu hướng nào, độ trễ nào? | Ai chắc chắn là attacker; từng request đã làm gì? |
| **Log** | Sự kiện nào, với tham số và kết quả được phép ghi? | Log hoàn toàn trung thực hoặc không thể bị sửa |
| **Trace** | Yêu cầu đi qua service và dependency nào? | Toàn bộ request đã được sample, mọi span đều an toàn |
| **Audit record** | Hành động có trách nhiệm, actor/action/resource/result được ghi nhận ra sao? | Audit đầy đủ, immutable hoặc đủ chứng cứ chống chối bỏ nếu chưa thiết kế |
| **Alert** | Một rule hoặc detection đã đánh giá tín hiệu như đáng chú ý | Đó chắc chắn là tấn công hay sự cố đã xác nhận |
| **Incident evidence** | Những nguồn nào cùng hỗ trợ kết luận? | Một metric aggregate đủ để quy trách nhiệm cá nhân |

Metric rất hữu ích để **phát hiện xu hướng và chọn điểm điều tra**; audit/log thường cần để **tái dựng hành động có trách nhiệm**. Không thay thế audit của thay đổi role bằng một counter `role_grant_total++`.

### 2.1. Tính đúng của hệ thống không chỉ là HTTP 2xx

Một API trả `200` cho truy vấn đọc sai tenant là một **security failure** dù latency tốt. Metric cần quan sát được những điểm ra quyết định:

~~~text
request authenticated?
  -> actor được nhận diện?
  -> tenant/resource lookup có scope đúng?
  -> action policy ALLOW/DENY?
  -> data projection đúng?
  -> mutation thực sự COMMITTED?
  -> external side effect đúng recipient?
~~~

Không phải mọi câu hỏi cần một metric công khai theo từng resource. Hãy tìm **các kết quả tổng hợp có ích** ở những điểm enforcement và giữ **ngữ cảnh chi tiết trong audit/log có quyền riêng**.

### 2.2. Metric chỉ đo cái được instrument

Nếu một endpoint legacy bỏ qua middleware authorization, số `authorization_denied_total` có thể **giảm xuống 0**, trông như tin tốt trong khi hệ thống bị bypass. Do đó security observability phải biết **coverage**:

- Những đường nào **bắt buộc gọi policy**?
- Những đường nào không có tín hiệu?
- Có thể phát hiện **absence of instrumentation**?
- Khi ứng dụng fail-open, deny counter sẽ giảm hay tăng?
- Khi attacker chiếm service, service có thể ngừng xuất metric không?

**Không có alert không đồng nghĩa không có tấn công.** Một hệ thống có thể im lặng vì pipeline hỏng, rule sai hoặc control đã bị bỏ qua.

## 3. Từ threat model và security invariant đến signal

Trước khi tạo dashboard, hãy liệt kê những quyết định bảo mật có hậu quả lớn.

### 3.1. Chuỗi lý luận

~~~mermaid
flowchart TD
    A["Security objective / trust boundary"] --> B["Threat scenario và invariant"]
    B --> C["Enforcement point"]
    C --> D["Observable event / state"]
    D --> E["Metric definition + labels"]
    E --> F["Baseline / alert rule"]
    F --> G["Triage / runbook"]
    G --> H["Evidence review và response"]
    H --> I["Test + cải tiến detection"]
~~~

Ví dụ:

~~~text
Objective:
  Tenant A không được đọc dữ liệu tenant B.

Threat:
  BOLA, thiếu tenant predicate hoặc worker route sai account.

Invariant:
  Mọi read/export đều kiểm owner/grant và đúng tenant scope.

Enforcement point:
  Resource authorization decision + scoped repository query.

Metric:
  security_policy_decisions_total{
    action_class="read",
    resource_class="customer",
    decision="deny",
    reason_class="cross_scope"
  }

Interpretation:
  Tăng đột ngột có thể do probing hoặc client gửi ID sai.
  Giảm về 0 có thể do được bảo vệ tốt, không có traffic,
  hoặc middleware đã bị bypass -> cần coverage signal.

Runbook:
  Kiểm tra release, request volume, policy coverage,
  audit/trace an toàn và cross-tenant negative tests.
~~~

**Lưu ý:** metric về deny là bằng chứng **policy đã từ chối một số request**, không chứng minh tất cả request đã đi qua policy hoặc rằng không có allow sai.

### 3.2. Bảng chuyển bất biến thành tín hiệu

| Bất biến | Sự kiện hoặc trạng thái nên đo | Cảnh báo cần cân nhắc |
|---|---|---|
| Không cho brute-force vượt ngưỡng | Login failure theo loại, rate limit applied | Failure rate/credential abuse tăng sau khi loại trừ lỗi deploy |
| Mọi action phải authorize | Policy decision + enforcement coverage | Sụt coverage hoặc lỗi policy làm fail-open |
| Không truy cập chéo tenant | Scope-deny, cross-scope policy test, routing anomalies | Cross-scope attempts tăng, mismatch account đích |
| Không gửi secret ra mạng ngoài policy | Egress deny, destination-class, outbound contract failure | SSRF-like egress attempts hoặc drift egress |
| KMS failure không làm lưu plaintext | Encryption failure, rejected-write, unencrypted-artifact check | Bất kỳ fallback plaintext được xác nhận là mức nghiêm trọng cao |
| Không có role admin không phê duyệt | Privileged action attempted/committed/denied + approval integrity | Grant ngoài maintenance/approval policy |
| Không bỏ qua audit bắt buộc | Audit outbox lag, gaps, coverage | Missing committed audit hoặc pipeline silent |
| Hạn chế lạm dụng API | Quota/rate-limiter decisions + ratio | Threshold vượt baseline theo operation |
| Không chạy image/artifact không được chấp thuận | Attestation verification pass/fail, deployment policy | Bypass hoặc signature failure |
| Có thể khôi phục an toàn | Backup validation, restore drill, key availability | Backup/restore evidence vắng quá lịch |

### 3.3. Không phải bất biến nào cũng đo trực tiếp bằng metric

“Không để mất plaintext dữ liệu khách hàng” không thể được chứng minh bởi một counter `data_leak_total=0` nếu không có một hệ thống phát hiện đủ tốt cho mọi đường rò. Một số bất biến cần:

- **Preventive enforcement:** policy, schema, encryption, constraint.
- **Control effectiveness tests:** synthetic probe, negative tests trong môi trường được phép.
- **Metrics:** denied attempts, config state, errors, missing coverage.
- **Evidence:** audit/log/provider outcome và kiểm chứng cấu hình.

Metric là **tín hiệu phụ trợ**, không nên biến thành bằng chứng tuyệt đối về điều chưa đo được.

## 4. Threat model của hệ thống telemetry

Telemetry có thể trở thành **mục tiêu của attacker**, không chỉ là công cụ phòng thủ.

### 4.1. Năng lực attacker cần xét

1. Tạo nhiều request để làm tăng counter, gây alert fatigue hoặc che khuất đợt tấn công thật.
2. Đưa email/URL/ID tùy ý vào metric label để gây **cardinality explosion**.
3. Cố gắng làm xuất hiện token, secret hoặc PII trong metric/log.
4. Gọi API qua đường bypass instrumented middleware.
5. Xâm nhập workload để ngừng gửi hoặc làm giả metric.
6. Sửa dashboard, recording rule, threshold hoặc alert route.
7. Chiếm collector/remote-write credential để đọc dữ liệu mọi tenant.
8. Lợi dụng metrics endpoint không xác thực để tìm topology, service name hoặc workload version.
9. Dùng thiếu nguồn thời gian/thứ tự để tạo kết luận sai.
10. Kích hoạt traffic hợp lệ nhiều để che tỉ lệ thành công của hành vi độc hại.

### 4.2. Tài sản telemetry cần bảo vệ

- **Integrity:** metric/rule và tín hiệu không bị thay đổi tùy ý.
- **Availability:** collection/query/alerting chịu được spike hoặc dependency lỗi.
- **Confidentiality:** label, exemplars, logs và dashboards không làm lộ thông tin.
- **Coverage:** endpoint/worker/enforcement quan trọng có tín hiệu.
- **Provenance:** biết workload/region/build nào tạo dữ liệu.
- **Timeliness:** đủ nhanh để can thiệp trước hoặc trong sự cố.
- **Accountability:** thay đổi rule/suppression và quyền xem dashboard có audit.

Một security dashboard có thể bị thao túng nếu dùng **bất kỳ user-provided string nào làm label**, hoặc cho developer không có quyền tự tắt alert trong production.

### 4.3. Ranh giới tin cậy telemetry

~~~mermaid
flowchart LR
    U["Untrusted requests"] --> APP["Application + security enforcement"]
    APP --> SDK["Instrumented bounded metrics"]
    SDK --> AGENT["Collector / agent identity"]
    AGENT --> STORE[("Metric backend")]
    STORE --> RULE["Recording/alert rules"]
    RULE --> ONCALL["On-call triage"]
    APP --> AUD[("Protected audit / logs")]
    ONCALL --> AUD
    SEC["Security admin"] --> RULE
~~~

App tạo counter có thể đáng tin về **những gì app báo cáo**, nhưng không nhất thiết đáng tin khi app bị chiếm hoặc khi enforcement bị bypass. Audit và source-of-truth checks ở miền độc lập có thể tăng độ tin cậy; vẫn cần chính sách về quyền đọc/ghi từng nhánh.

## 5. Loại metric và ý nghĩa đo lường

### 5.1. Counter

**Counter** chỉ tăng trong vòng đời một process/series, thường reset khi restart. Phù hợp đếm sự kiện:

- `auth_attempts_total`
- `security_policy_decisions_total`
- `security_token_validation_failures_total`
- `security_egress_denied_total`
- `security_audit_delivery_failures_total`

**Không lấy hiệu hai mẫu counter thô mà không xét reset.** Trong hệ Prometheus-style, dùng `rate(...)` hoặc `increase(...)` phù hợp với cửa sổ và số mẫu. Counter `denied_total=0` cũng không chứng minh rằng không có deny nếu exporter không chạy.

### 5.2. Gauge

**Gauge** tăng hoặc giảm tùy trạng thái:

- Số privileged sessions đang hoạt động theo scope được phép.
- Số job audit/outbox tồn đọng.
- Tuổi của checkpoint audit gần nhất.
- Số key/certificate đến hạn rotate theo tập phân loại.
- Trạng thái một control, ví dụ `security_policy_enforcement_enabled{control="object_authz"}` bằng 0/1 nếu nguồn đáng tin.

Gauge cần định nghĩa rõ **đơn vị, phạm vi và ý nghĩa khi không có series**. Một series biến mất khác với giá trị 0.

### 5.3. Histogram

**Histogram** biểu diễn phân bố:

- `security_policy_decision_duration_seconds`
- `security_kms_operation_duration_seconds`
- `security_audit_delivery_duration_seconds`
- `security_authentication_step_up_duration_seconds`

Latency không phải dấu hiệu xâm nhập tự thân, nhưng có thể cho biết **control đang quá tải**, dẫn đến timeout hoặc đội ngũ vận hành bị cám dỗ bật fail-open. Cần quan sát cả **quyết định an toàn khi timeout**, không chỉ thời gian.

### 5.4. Summary và các kiểu khác

Một số hệ telemetry cung cấp summary, exemplars, traces và event-style metrics. Từng kiểu có giới hạn aggregation và chi phí. Ví dụ phân vị trên summary của nhiều instance thường **không thể gộp trực tiếp bằng trung bình các percentile**, còn histogram phù hợp hơn cho aggregation nếu bucket được thiết kế.

Chọn kiểu dựa vào câu hỏi thực sự cần trả lời, không đưa mọi thông số vào một “security score”.

### 5.5. Metric contract

Mỗi security metric cần được mô tả ít nhất:

~~~text
Metric name:
  security_policy_decisions_total

Type/unit:
  counter / decisions

Producer:
  policy enforcement wrapper (server-side)

Labels:
  service, action_class, resource_class, decision, reason_class

Dimensions deliberately excluded:
  user_id, tenant_id raw, email, token, document_id, URL, full IP

Event semantics:
  increment once when a policy decision is evaluated

Not counted:
  requests that bypass the policy wrapper

Coverage companion:
  security_policy_enforcement_coverage_ratio

Owner/runbook:
  IAM service team / link maintained with security team
~~~

**Một metric không có owner, phạm vi, giới hạn và hành động sau alert thường khó tạo giá trị an ninh.**

## 6. Naming và labels: vừa đủ ngữ nghĩa, không nổ cardinality

### 6.1. Quy tắc thiết kế

Với hệ Prometheus-style, nên dùng tên ổn định, phản ánh đơn vị và kiểu. Ví dụ `_total` cho counter, `_seconds` cho độ trễ. Label mang **tập giá trị hữu hạn, đã được kiểm soát**.

| Label có thể cân nhắc | Giá trị dạng chuẩn hóa | Vì sao hữu ích |
|---|---|---|
| `service` | `auth-api`, `billing-api` | Khoanh vùng owner/service |
| `operation` | `login`, `token_refresh` | Phân biệt luồng |
| `decision` | `allow`, `deny`, `error` | Biết kết quả enforcement |
| `reason_class` | `invalid_credential`, `expired`, `policy_deny` | Triage không lộ raw value |
| `resource_class` | `invoice`, `customer` | Gom theo loại đối tượng |
| `environment` | `production`, `staging` | Không nhầm metric test với prod |
| `region_class` | Tập vùng đã biết | Điều tra phụ thuộc theo vùng |
| `control` | `object_authz`, `audit_outbox` | Theo dõi coverage và sức khỏe control |

### 6.2. Label nguy hiểm

Tránh hoặc đánh giá rất nghiêm túc:

- `user_id`, `email`, `phone`.
- `session_id`, `request_id`, `trace_id` dưới dạng metric label.
- `access_token`, JWT, cookie, API key.
- `resource_id`, `invoice_id`, `document_id`.
- `raw_url`, query string, full path chứa ID.
- `source_ip` nguyên vẹn hoặc địa chỉ khách hàng.
- `tenant_id` nếu số tenant lớn, nhạy cảm hoặc cần cách ly truy vấn.
- Error text, exception message, SQL query hoặc regex do user đưa vào.

Hệ thống time-series thường tạo **một series cho mỗi tổ hợp label**. Nếu `user_id` có 100.000 giá trị và `endpoint` có 50 giá trị thì việc kết hợp ngây thơ có thể tạo hàng triệu series, gây chi phí cao, chậm alert và thậm chí mất visibility.

### 6.3. Không dùng “hash ID” như giải pháp thần kỳ

Hash email/user ID thành một chuỗi vẫn thường tạo **cardinality gần như giữ nguyên** và có thể cho phép liên kết hoặc dò giá trị từ miền nhỏ. Hash không tự giải quyết privacy và cardinality. Cần **thiết kế aggregation** và chọn dữ liệu chi tiết ở hệ thống log/audit có ACL riêng.

### 6.4. Không dùng tên error trực tiếp

Anti-pattern:

~~~python
# KHÔNG AN TOÀN: message do client/provider ảnh hưởng tạo label tùy ý.
security_failures.labels(reason=str(exception), user_email=email).inc()
~~~

Mẫu tốt hơn:

~~~python
# PSEUDOCODE: gọi vào metric wrapper có enum hợp lệ.
safe_reason = classify_auth_error_to_enum(exception)
security_failures.labels(
    operation="login",
    reason_class=safe_reason,
).inc()
~~~

`classify_auth_error_to_enum` phải map về **tập đóng** và có `other` khi không khớp; không đưa nguyên error message vào label khi không nhận diện được.

### 6.5. Tenant drill-down thế nào?

Nếu cần phát hiện tenant bị tấn công, có thể:

1. Đo metric tổng hợp theo service/action/decision.
2. Dùng audit/log đã được phân quyền để drill-down khi có alert.
3. Dùng analytics bảo mật riêng có giới hạn identity/scope thay vì nhét mọi tenant ID vào time-series.
4. Dùng một tập **risk tier/cohort** đã được kiểm soát nếu có nhu cầu aggregation rõ, tránh làm lộ danh sách tenant.
5. Áp **tenant-aware RBAC** cho dashboard/query và tránh đặt tenant identifier vào URL share công khai.

Không nên đưa toàn bộ user/tenant identifiers vào một hệ metrics dùng chung chỉ vì một dashboard chi tiết.

## 7. Metric instrumentation: đo ở điểm cưỡng chế, không chỉ ở controller

### 7.1. Đo một lần với semantics rõ

Một request có thể trải qua:

~~~text
Ingress -> Authentication -> Authorization -> Domain validation
        -> DB mutation -> Outbox -> Worker -> Provider
~~~

Nếu đếm “success” ngay khi controller nhận request, trong khi DB transaction rollback hoặc worker thất bại, metric sẽ **khẳng định sai kết quả nghiệp vụ**.

Tách các tín hiệu:

- `security_authentication_results_total`: xác thực thành công/thất bại.
- `security_policy_decisions_total`: quyết định allow/deny/error.
- `security_domain_mutations_total`: committed/rejected/concurrency_conflict.
- `security_privileged_operations_total`: requested/approved/committed/cancelled.
- `security_external_delivery_total`: attempted/accepted/verified_failed.

Định nghĩa sự kiện ở nơi control có đủ thông tin và khi trạng thái tương ứng đã chắc chắn.

### 7.2. Chính sách instrumentation ở enforcement wrapper

~~~python
# PSEUDOCODE: metric API chỉ minh họa, không gắn với thư viện cụ thể.
def authorize_and_record(actor, action, resource, context):
    start = monotonic_clock()
    decision = "error"
    reason = "policy_dependency_error"
    try:
        result = policy_engine.evaluate(actor, action, resource, context)
        decision = "allow" if result.allowed else "deny"
        reason = classify_policy_reason(result.reason)
        return result
    finally:
        security_policy_decisions_total.labels(
            service="document-api",
            action_class=classify_action(action),
            resource_class=classify_resource(resource),
            decision=decision,
            reason_class=reason,
        ).inc()
        security_policy_decision_duration_seconds.observe(
            monotonic_clock() - start
        )
~~~

Trong production, cần tránh lỗi metric recording gây thay đổi behavior của authorization. Nếu `policy_engine.evaluate` ném exception, **caller vẫn phải fail securely** theo policy (không tự ALLOW). Metric API cũng có thể lỗi; việc ghi telemetry không được vô tình tạo đường bypass hoặc gọi lại policy để “lấy số đẹp”.

### 7.3. Sự kiện authorize khác mutation commit

`decision=allow` chỉ cho biết policy cho phép một intent theo context. Nó không chứng minh mutation commit. Đối với hành động nhạy cảm, cần **audit/outbox event sau commit**, metric kết quả nghiệp vụ được phát từ điểm có thẩm quyền, và điều kiện reconciliation khi service crash.

### 7.4. Không tạo metric từ đường không có enforcement

Nếu một API “check role” bằng middleware nhưng một route admin khác gọi thẳng repository, metric denial tăng trên route thứ nhất **không đảm bảo route thứ hai an toàn**. Cần inventory các đường:

- HTTP, gRPC, websocket, GraphQL.
- Batch/import, worker, retry, scheduled job.
- Admin/maintenance/CLI/migration.
- Third-party integrations và webhooks.
- Service-to-service calls.

Một số control coverage có thể được đo bằng **synthetic probes, contract tests hoặc kiến trúc bắt buộc đi qua enforcement layer** thay vì chỉ bằng request counter.

## 8. Thiết kế tín hiệu authentication và session

### 8.1. Nhóm tín hiệu hữu ích

| Tín hiệu | Câu hỏi | Giới hạn diễn giải |
|---|---|---|
| Login success/failure rate | Có lỗi xác thực tăng bất thường? | Tăng vì password reset/SSO outage cũng có thể |
| MFA challenge/failure | Step-up có bị brute-force hoặc không tới user? | User fatigue và cấu hình channel lỗi |
| Token validation failure by class | Invalid signature, expired, wrong audience tăng? | Client clock drift hoặc deploy cũng có thể |
| Rate limiting enforced | Có lượng request vượt chính sách? | Rule quá nghiêm cũng gây false positive |
| Session revocation events | Có sự kiện thu hồi bất thường? | Không chứng minh mọi session đã bị vô hiệu hóa thật |
| Account recovery attempts | Có gia tăng takeover/recovery abuse? | Chiến dịch hỗ trợ thật cũng có thể tăng |
| New device binding failures | Thiết bị/credential có bất thường? | Data quality và thay đổi UX ảnh hưởng |

### 8.2. Không đếm fail mà quên denominator

Ví dụ:

~~~text
Giờ 1: 100 login fail / 100.000 login attempts = 0,1%
Giờ 2: 200 login fail / 300 login attempts = 66,7%
~~~

Giờ 1 có nhiều login fail về số lượng tuyệt đối hơn một số cửa sổ khác nhưng **tỉ lệ nhỏ**; giờ 2 có tỉ lệ bất thường. Ngược lại, brute-force phân tán có thể tạo lượng thất bại lớn **với tỷ lệ thấp** khi lượng truy cập hợp lệ rất cao. Nên theo dõi cả **absolute rate, relative rate, baseline và các tín hiệu phối hợp**.

### 8.3. Không đếm thành công để kết luận bị chiếm tài khoản

Một attacker có credential hợp lệ có thể đăng nhập thành công bình thường. Tín hiệu có thể bao gồm **step-up failures, impossible travel theo policy có review privacy, thay đổi device binding, account recovery** và thay đổi quyền sau login. Nhưng không suy danh tính hoặc gian lận chỉ từ một địa chỉ IP hay vị trí.

### 8.4. Phân loại lỗi thay vì lộ tài khoản

Một metric `auth_login_failures_total{email="alice@..." }` có thể trở thành một danh sách user có tài khoản. Nên giữ label `reason_class="invalid_credential"` và dùng audit/log bảo vệ để điều tra user-specific activity khi có cơ sở và quyền.

## 9. Tín hiệu authorization và tenant isolation

### 9.1. Đừng chỉ đo 401/403

`401` và `403` ở HTTP là dấu hiệu hữu ích nhưng không tương đương:

- **401:** thiếu/không hợp lệ authentication theo protocol.
- **403:** request đã được nhận diện nhưng bị từ chối quyền theo policy; còn có thể do WAF hoặc các lớp khác.
- **404:** có thể do resource không tồn tại hoặc **che thông tin không được phép**, tùy disclosure policy.

Nếu hệ thống dùng 404 cho BOLA, metric `http_403_total` sẽ **không thấy** các lần bị từ chối đó. Cần instrument **policy decision tại nguồn**, không phụ thuộc hoàn toàn status code.

### 9.2. Phân loại action/resource

~~~text
security_policy_decisions_total{
  action_class="read",
  resource_class="invoice",
  decision="deny",
  reason_class="cross_scope"
}

security_policy_decisions_total{
  action_class="export",
  resource_class="customer",
  decision="deny",
  reason_class="missing_privilege"
}
~~~

Không đặt resource ID hoặc owner email vào labels. Nếu cần điều tra request cụ thể, dùng trace/audit theo quyền, với correlation ID được bảo vệ ở hệ phù hợp.

### 9.3. Deny tăng và deny giảm đều có thể quan trọng

- **Tăng deny:** probing, client bug, policy mới hoặc migration gây lỗi.
- **Giảm deny:** lượng traffic giảm, tính năng ngừng dùng, bot dừng hoặc **enforcement bị bypass**.
- **Deny về 0:** chỉ có ý nghĩa khi biết request volume, coverage và metric freshness.

Đặt alert chỉ khi `deny_rate > X` có thể bỏ qua sự cố fail-open. Nên xem **coverage/control-state** và kiểm thử negative probes độc lập.

### 9.4. Rủi ro allow sai khó phát hiện hơn

Một policy cấu hình sai trả ALLOW trên cross-tenant request làm `deny_total` thấp. Phải có:

- Tenant boundary/authorization tests trong CI và canary.
- Decision tracing/audit đủ scope để đối chiếu.
- Identity/ownership source-of-truth review.
- Alert khi policy/role/grant thay đổi đột ngột.
- Query hoặc job routing mismatch được đo tại điểm giao account/tenant.

**Metric không thể thay việc kiểm thử bất biến “A không đọc B”.**

## 10. Metric cho network security, SSRF và egress

### 10.1. Tập tín hiệu

| Metric/tín hiệu | Giá trị điều tra |
|---|---|
| Egress policy deny rate | Có cố gắng gọi đích ngoài phạm vi không? |
| DNS resolution blocked by destination class | Có truy cập metadata/private/loopback ngoài policy không? |
| TLS certificate/hostname verification failures | Có kết nối sai identity hoặc cấu hình certificate lỗi? |
| Outbound redirect rejected | Có server cố chuyển request sang host/scheme khác? |
| Webhook registration validation failures | Có custom URL trái chính sách hoặc user nhập sai? |
| Unexpected egress destination-class | Có traffic ngoài danh sách destination đã phê duyệt? |
| Proxy/mesh policy drift | Có đường mạng bypass inspection hoặc identity policy? |

### 10.2. Tránh URL label chứa secret

Một URL có thể chứa path customer ID, query token, signature hoặc presigned secret. Metric `outbound_errors_total{url=raw_url}` vừa có cardinality cao vừa có thể tiết lộ credential.

Thay bằng:

~~~text
operation_class = "crm_push"
destination_class = "approved_partner"
policy_reason = "tls_name_mismatch"
environment = "production"
~~~

Nếu điều tra cần hostname thực, lưu trong **audit/log riêng có kiểm soát**, được redaction/retention theo policy; vẫn cần thận trọng với tên miền tùy tenant.

### 10.3. Deny của network policy có thể không có metric ở app

Nếu firewall chặn request trước khi app nhận response, application metric có thể chỉ thấy **timeout**. Nguồn tín hiệu cần lấy từ **egress gateway, DNS resolver, service mesh hoặc control plane** khi phù hợp, đồng thời biết dữ liệu network telemetry **có thể bị sample**.

### 10.4. Không tự xem mọi egress deny là tấn công

DNS lỗi, misconfigured proxy hoặc certificate rotation có thể làm tăng deny. Kết hợp với **build version, deployment event, policy change và logs** để tránh kết luận sai.

## 11. Tín hiệu cho data protection, secrets và KMS

### 11.1. Không đặt mục tiêu “đếm số lần đọc secret” mà bỏ quyền

Một workload có thể gọi `Decrypt` hàng nghìn lần vì xử lý batch hợp lệ. Một workload khác chỉ gọi một lần nhưng dùng key sai tenant và gây rò dữ liệu nghiêm trọng. Metric cần kết hợp **mục đích, danh tính workload có thẩm quyền, policy decision và sự thay đổi so với baseline**.

| Tín hiệu | Có thể cho biết | Không tự chứng minh |
|---|---|---|
| `security_kms_requests_total{operation,decision,reason_class}` | KMS thao tác nhiều, bị từ chối hoặc lỗi | Actor cụ thể đã truy cập dữ liệu gì |
| `security_decryption_failures_total` | Sai key, AAD, authentication tag hoặc key unavailable | Chắc chắn có attacker sửa ciphertext |
| `security_sensitive_write_rejected_total` | Ghi đã bị chặn do encryption/policy failure | Tất cả dữ liệu khác đều mã hóa đúng |
| `security_key_policy_changes_total` | Config/grant thay đổi | Thay đổi đó chắc chắn trái phép |
| `security_secret_access_anomalies_total` | Detection đã phát hiện hành vi ngoài baseline | Chắc chắn có key compromise |
| `security_unencrypted_artifacts_detected_total` | Scanner phát hiện bản lưu không mã hóa | Không có bất kỳ bản plaintext nào ở nơi chưa scan |

### 11.2. Tín hiệu lỗi phải phản ánh fail-secure

Trong một thiết kế đúng, khi KMS không sẵn sàng, **ghi secret bị từ chối hoặc defer**, chứ không fallback lưu plaintext. Hai metric có ích:

~~~text
security_sensitive_write_rejected_total{
  reason_class="kms_unavailable"
}

security_sensitive_write_insecure_fallback_total{
  service="payment-api"
}
~~~

Metric thứ hai thể hiện **sự kiện vi phạm nếu được quan sát thực**, nên kỳ vọng bằng 0, nhưng giá trị 0 **không đủ chứng minh không có fallback**. Cần static checks, integration fault-injection và kiểm tra dữ liệu lưu trữ.

### 11.3. Key lifecycle và control plane

Security-relevant changes như tạo key, đổi IAM grant, disable key, schedule deletion, rotate signing key hoặc backup key cần:

- Audit event có actor, key purpose, scope, lý do và kết quả.
- Metric tổng hợp theo loại action và độ nghiêm trọng.
- Alert trên những action đặc biệt nguy hiểm hoặc ngoài cửa sổ được duyệt.
- Evidence từ nguồn khác nếu chính KMS/control plane có thể bị xâm nhập.
- Runbook phân biệt **kế hoạch rotation hợp lệ** với thao tác đáng ngờ.

Không dùng `key_id`/`secret_name` của khách hàng làm label metric nếu cardinality hoặc quyền riêng tư không cho phép.

### 11.4. Tín hiệu về plaintext trong telemetry

Một số log/tracing SDK có chế độ debug ghi body, header hoặc stack trace chứa secret. Có thể đo **số lần scanner phát hiện dữ liệu cấm trong pipeline telemetry** và alert theo severity, nhưng bản thân alert không nên lặp lại **giá trị secret được phát hiện**.

Quy trình khắc phục cần khóa access, đánh giá ảnh hưởng, rotate credential khi cần, xử lý dữ liệu đã lưu và sửa instrumentation. Một metric không thể thay quy trình xử lý credential bị lộ.

## 12. Tín hiệu cho integrity, workflow và chống chối bỏ

### 12.1. Integrity không đồng nghĩa chỉ nhìn 5xx

Các sự kiện quan trọng:

- Optimistic concurrency conflict, stale version update.
- Chỉnh sửa resource ngoài state machine.
- Unique/constraint violations sau contention.
- Approval không khớp intent version.
- Phát hiện job replay, stale lease/fencing reject.
- Đối soát ledger/provider không khớp committed intent.
- Audit/outbox mất hoặc chậm so với domain commit.

| Signal | Ý nghĩa khả dĩ | Hướng xử lý |
|---|---|---|
| `security_stale_approval_rejections_total` | Approval cũ bị từ chối đúng lúc execute | Kiểm tra UX, client race và dấu hiệu replay |
| `security_concurrency_conflicts_total` | Nhiều writer cạnh tranh cùng resource class | Phân loại hotspot/client bug hoặc khai thác race |
| `security_idempotency_conflicts_total` | Cùng intent key với payload khác hoặc duplicate | Điều tra misuse vs retry bug |
| `security_job_fencing_rejections_total` | Worker lease cũ bị ngăn ghi | Kiểm tra worker pauses/restarts hoặc scheduling |
| `security_integrity_reconciliation_mismatches_total` | DB/ledger/provider kết quả không khớp | Phân loại mức độ, ưu tiên nguồn truth |
| `security_audit_sequence_gaps_total` | Thiếu sự kiện theo mô hình sequence/checkpoint | Điều tra audit coverage/ingestion |

**Một counter tăng không chứng minh một invariant đã bị phá.** Ví dụ version conflict được chặn có thể cho thấy control hoạt động tốt. Cần cảnh báo khi **tần suất, ngữ cảnh hoặc kết quả bất thường**, và đặc biệt khi reconciliation xác nhận state sai.

### 12.2. Phân biệt attempted, denied, committed và external outcome

~~~text
Step 1: payment_requested         -> intent được tạo
Step 2: payment_approved          -> approval gắn revision
Step 3: payment_commit_attempted  -> worker tiến hành
Step 4: payment_provider_accepted -> provider tiếp nhận
Step 5: payment_reconciled        -> outcome được đối chiếu
~~~

Nếu `requested_total` tăng 1 mà `reconciled_total` không tăng ngay, đó chưa chắc là lỗi: giao dịch có thể đang chờ. Theo dõi **age of pending intents**, timeout theo contract, số mismatch và reconciliation backlog. Không suy từ một metric `payment_success_total` rằng một người dùng cụ thể đã phê duyệt.

### 12.3. Security signal cho audit completeness

Một pipeline có thể có:

~~~text
security_audit_outbox_pending            (gauge)
security_audit_oldest_pending_age_seconds (gauge)
security_audit_delivery_failures_total  (counter)
security_audit_gap_detected_total       (counter)
security_audit_checkpoint_age_seconds   (gauge)
~~~

Khi domain transaction commit mà không có evidence bắt buộc, đó có thể là **sự cố integrity/accountability nghiêm trọng**. Cần đối soát từ nguồn domain/transaction và xử lý theo policy; **số sự kiện audit đã gửi bằng 0 không chứng minh không có mutation**.

### 12.4. Correlation ID không phải metric label

Khi phát hiện mismatch, điều tra viên cần `operation_id` hoặc `trace_id` để nối audit, worker và provider. Những ID có cardinality cao nên nằm trong **log/audit/trace có quyền**, không phải label của counter. Một metric có thể liên kết tới một cửa sổ thời gian và service/action class, sau đó người có quyền truy vấn nguồn chi tiết.

## 13. Security metrics cho availability và resilience

Availability cũng là một mục tiêu bảo mật: DoS, phụ thuộc quá tải hoặc việc tắt control khi lỗi có thể làm hệ thống bị lợi dụng.

### 13.1. Mục tiêu quan sát

- Authn/policy/KMS/secret store có khỏe và trả kết quả đúng không?
- Khi phụ thuộc lỗi, app **deny/defer** hay fail-open?
- WAF/rate limiter/egress firewall có đang áp policy?
- Queue, outbox và DLQ có backlog khiến expiry/approval stale?
- Các endpoint nhạy cảm có timeout/5xx tăng cùng với traffic bất thường?
- Backup và restore có vẫn vận hành đúng?
- Có deployment thay đổi **default security posture**?

### 13.2. Control health khác business uptime

Một API có thể trả 200 sau khi bỏ MFA để tránh login outage. **Availability nhìn thấy cao**, nhưng bảo vệ thấp. Nên có control-state signals như:

~~~text
security_required_controls_enabled{
  control="mfa_step_up",
  service="payment-api"
} 1

security_fail_open_actions_total{
  control="authorization"
}
~~~

Control-state gauge chỉ đáng tin khi được lấy từ **effective runtime config**, không phải một flag người viết dashboard tự đặt. Một kiểm tra độc lập hoặc config attestation có thể giúp phát hiện service báo “enabled” nhưng đường gọi thực đã bypass.

### 13.3. Các tín hiệu DDoS và abuse

Request rate, authentication failures, request body size reject, rate-limit decisions và saturation rất hữu ích, nhưng cần:

- Tách traffic hợp lệ tăng theo chiến dịch/sự kiện.
- Tính baseline theo operation hoặc region.
- Không đưa raw IP/path vào label.
- Phân biệt enforcement outcome với HTTP code.
- Không tự block khách hàng chỉ dựa vào một anomaly score không được review.
- Định nghĩa escalation, network mitigation và liên hệ owner.

### 13.4. Backup/restore như tín hiệu security posture

Một hệ thống có thể có counter backup success nhưng chưa từng thực hiện restore drill. Nên đo:

~~~text
security_backup_last_success_age_seconds
security_restore_validation_last_success_age_seconds
security_backup_integrity_failures_total
security_recovery_key_unavailable_total
~~~

Các metric tuổi cần được tính từ **nguồn trạng thái authoritative**, rõ cách xử lý nếu job bị xóa hoặc không bao giờ chạy. Restore test cần kiểm chứng dữ liệu và quyền trong môi trường được phép, không chỉ job exit code.

## 14. Định lượng tín hiệu: baseline, denominator và độ tin cậy

### 14.1. Absolute count khác rate

Một counter tăng 300 trong 5 phút có thể là cao với API ít dùng, bình thường với gateway lớn. Cần biết:

- Mẫu đo đủ dài và đều không?
- Traffic denominator là bao nhiêu?
- Có biến động theo giờ/ngày/region không?
- Một lần deploy có làm đổi semantics counter?
- Một tập bot có thể tự tạo denominator để làm loãng ratio không?

### 14.2. Ratio cần giới hạn mẫu số

Ví dụ:

\[
\mathrm{denial\ ratio} =
\frac{\mathrm{denied\ requests}}{\mathrm{all\ eligible\ policy\ decisions}}
\]

Khi mẫu số gần 0, ratio có thể không ổn định; nếu không có request, phép chia không có ý nghĩa. Alert nên yêu cầu **đủ lượng traffic**, hoặc có rule riêng cho tín hiệu tuyệt đối quan trọng.

### 14.3. Cửa sổ ngắn và dài

Một rule đánh giá trong 1 phút có thể nhạy với burst; cửa sổ 30 phút giúp giảm nhiễu nhưng phát hiện chậm. Có thể kết hợp:

- **Fast burn/rapid anomaly:** đối với tín hiệu nghiêm trọng.
- **Sustained change:** tránh alert từ một spike nhỏ.
- **Absolute minimum volume:** ngăn tỷ lệ bị nhiễu bởi vài request.
- **Critical single-event:** một số hành động như disable production audit không cần đợi hàng trăm lần.

Không có một ngưỡng phù hợp mọi tenant, giờ hoặc hành động.

### 14.4. Baseline theo ngữ cảnh

Thứ Hai một doanh nghiệp có thể đăng nhập nhiều hơn Chủ Nhật. Một bulk import được phê duyệt có thể tăng policy checks. Một chiến dịch marketing làm login traffic tăng. Baseline có thể xét:

- Service/operation class.
- Environment/region.
- Giờ/ngày và mùa vụ.
- Những release/config change.
- Maintenance window/approved bulk operation.
- Những thay đổi policy gây deny hợp lệ.

**Baseline không phải policy quyền:** nếu hoạt động trái phép xảy ra thường xuyên, baseline có thể “học” nó là bình thường. Control invariants và hard alerts vẫn cần độc lập.

### 14.5. False positive và false negative

- **False positive:** cảnh báo do client bug/deploy nhưng không có attacker.
- **False negative:** attacker hành động mà metric không vượt ngưỡng hoặc bị sample/bypass.
- **Detection latency:** thời gian từ hành vi tới alert.
- **Alert precision:** tỷ lệ alert đáng xử lý theo định nghĩa được review.
- **Coverage:** những hành động/đường thực thi có thể được quan sát.

Không tối ưu để “ít alert nhất” bằng cách tắt rule; cũng không tối đa nhạy đến mức on-call không xử lý được.

### 14.6. So sánh với nguồn đối chiếu

Nếu có hệ audit độc lập, có thể đo:

~~~text
committed_sensitive_actions
  vs
durable_audit_records
  vs
external_provider_receipts
~~~

Nhưng các hệ có latency khác nhau; so từng phút có thể báo mismatch giả. Cần **cửa sổ bù trễ, operation ID, trạng thái PENDING, quy trình retry/reconciliation** và owner của nguồn chân lý.

## 15. Ví dụ PromQL và alert rules: đúng semantics trước khi chọn ngưỡng

Các ví dụ giả định metric **thật sự tồn tại với tên/label đã mô tả**, được một Prometheus-compatible backend scrape và có đủ samples. Chúng là **mẫu thiết kế**, không phải kết quả truy vấn đã chạy hoặc production-ready rules.

### 15.1. Tốc độ deny theo loại hành động

~~~promql
sum by (service, action_class) (
  rate(security_policy_decisions_total{decision="deny"}[5m])
)
~~~

Đây là số deny **trung bình mỗi giây** trong 5 phút, không phải tổng deny; với lưu lượng thấp có thể dùng `increase(...[15m])` phù hợp.

### 15.2. Ratio deny theo service

~~~promql
sum by (service) (
  rate(security_policy_decisions_total{decision="deny"}[5m])
)
/
clamp_min(
  sum by (service) (
    rate(security_policy_decisions_total[5m])
  ),
  0.001
)
~~~

`clamp_min` tránh phép chia với zero gần đúng, **nhưng** kết quả khi thiếu dữ liệu vẫn không phải tỷ lệ có ý nghĩa. Trong alert thật cần kết hợp **minimum decision volume**, ví dụ:

~~~promql
sum by (service) (
  increase(security_policy_decisions_total[5m])
) > 200
~~~

**Không ghép ratio/volume bằng cách nhầm vector matching.** Đảm bảo hai biểu thức có cùng tập label sau aggregation; test rule trên backend thật và traffic fixture.

### 15.3. Một rule có điều kiện volume và thời gian duy trì

~~~yaml
# Prometheus-style rule MINH HỌA, cần điều chỉnh theo traffic/baseline thật.
groups:
  - name: security-authz
    rules:
      - alert: HighAuthorizationDenyRatio
        expr: |
          (
            sum by (service) (rate(security_policy_decisions_total{decision="deny"}[5m]))
            /
            clamp_min(
              sum by (service) (rate(security_policy_decisions_total[5m])),
              0.001
            )
          ) > 0.40
          and on (service)
          sum by (service) (increase(security_policy_decisions_total[5m])) > 200
        for: 10m
        labels:
          severity: warning
          team: security-platform
        annotations:
          summary: "Authorization denials above baseline on {{ $labels.service }}"
          description: "Review rollout, policy coverage and scoped audit evidence"
~~~

Ngưỡng `0.40`, `200` và `10m` chỉ là **giá trị ví dụ**, không được áp mặc định. Đặc biệt, rule này **không phát hiện allow sai hoặc policy bypass**; phải có rule/control tests bổ sung.

### 15.4. Audit backlog và độ già của event

~~~promql
max by (service) (
  security_audit_oldest_pending_age_seconds
) > 300
~~~

Khi backlog già quá ngưỡng theo contract, alert có thể yêu cầu xem outbox, relay, collector và quyền ghi evidence store. Trường hợp metric biến mất cần **một rule missing telemetry** khác.

### 15.5. Metric biến mất không có nghĩa giá trị bằng zero

~~~promql
absent(up{job="security-policy-service"})
~~~

Biểu thức trên có thể hữu ích trong một số setup nhưng **phải hiểu semantics của job discovery**: `up=0` khi target vẫn được biết nhưng scrape fail, còn `absent(...)` chỉ báo khi series không có. Nếu target biến mất do service discovery, các rule dựa vào `up==0` có thể bỏ sót.

Kiểm tra tùy môi trường bằng:

~~~promql
up{job="security-policy-service"} == 0
~~~

và một rule độc lập về **số target mong đợi/telemetry freshness** khi cần. Đừng tự coi một rule `absent` trên metric biến mất trong lúc không có traffic là an toàn: series có thể xuất hiện có điều kiện hoặc chưa từng khởi tạo.

### 15.6. Histogram latency cho control quan trọng

Giả sử dùng histogram classic `security_policy_decision_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(security_policy_decision_duration_seconds_bucket[10m])
  )
)
~~~

Giá trị xấp xỉ p99 theo buckets, không phải percentiles chính xác của từng request. Một control chậm có thể là nguy cơ availability và fail-open, nên cần liên hệ với **policy errors và kết quả deny/defer**.

### 15.7. Đếm sự kiện nghiêm trọng không nên đợi ratio

~~~promql
sum by (service) (
  increase(security_required_control_disable_total{
    environment="production"
  }[5m])
) > 0
~~~

Nếu control thiết yếu bị disable, dù chỉ một sự kiện có thể cần alert. Tuy vậy phải có **nguồn event authoritative**, event có thể lặp hoặc reset counter và quy tắc suppression của maintenance window, chứ không mặc định coi metric là chứng cứ hoàn chỉnh.

### 15.8. Tính đúng của rule quan trọng hơn code snippet

Mỗi rule cần:

- Chủ sở hữu metric, alert và runbook.
- Tần suất scrape/evaluation, thời gian lưu và sự vắng dữ liệu.
- Test counter reset/restart, missing target, multi-instance.
- Kiểm tra vector matching và labels.
- Baseline volume, false positives/false negatives.
- Notification routing, grouping, silencing và escalation.
- Đánh giá annotation có chứa dữ liệu nhạy cảm không.
- Dashboard drill-down chỉ mở dữ liệu theo quyền.

## 16. Integrity, privacy và availability của telemetry pipeline

### 16.1. Nguồn dữ liệu telemetry có danh tính không?

Collector nhận metric từ service có thể bị impersonate nếu endpoint ingestion hoặc remote-write không được bảo vệ. Cần:

- Xác thực/ủy quyền workload tới collector/backend khi threat model yêu cầu.
- TLS/mTLS với xác minh server identity phù hợp.
- Network segmentation cho collector, metrics endpoint và remote-write.
- Giới hạn quyền service có thể ghi vào stream/tenant nào.
- Không để client internet gửi metric với label `service="security-gateway"` rồi được tin như nguồn gateway thật.
- Audit thay đổi rule, service account, label rewrite và ingestion policy.

### 16.2. Cardinality có thể biến thành DoS

Một attacker đưa mỗi request một `user_agent` hoặc `path` khác nhau. Nếu exporter tạo label mới cho từng giá trị, memory và số series có thể tăng nhanh làm **telemetry mất tác dụng đúng lúc đang bị tấn công**.

Kiểm soát:

- Allowlist label và normalized route template.
- Không dùng raw user input trong metric dimensions.
- Budget số series/label values và cảnh báo cardinality.
- Limit ingest, per-service quotas và drop policy có review.
- Kiểm thử traffic với unique IDs trong môi trường kiểm soát.
- Đảm bảo drop/aggregation không **che mất security signal quan trọng**.

### 16.3. Sampling làm mất tín hiệu gì?

Traces và một số event streams có thể được sample; metrics thường đếm qua instrumentation trước khi lấy mẫu, nhưng điều này **phụ thuộc pipeline cụ thể**. Nếu audit nhạy cảm chỉ phát từ sampled traces, có thể mất các event hiếm mà lại có hậu quả lớn.

Các loại dữ liệu cần:

- **Audit bắt buộc:** không chỉ dựa vào sample không có bảo đảm.
- **Metrics:** counters tại enforcement point với semantics rõ.
- **Traces:** có thể sample, giữ đường liên hệ tới incident evidence theo nhu cầu.
- **Logs:** chọn retention/aggregation theo loại và nhạy cảm.

Một “tỷ lệ lỗi” tính từ sampled requests phải ghi rõ sampling bias nếu không được hiệu chỉnh.

### 16.4. Timestamp và độ trễ ingestion

Event time, processing time và ingestion time có thể khác nhau. Nếu pipeline nghẽn, alert trên metric nhận muộn có thể tưởng tình trạng vẫn đang diễn ra hoặc đã kết thúc. Cần:

- Clock synchronization và time source hợp lý.
- Metric freshness và collector lag.
- Job/queue age thay vì chỉ count.
- Cửa sổ phát hiện phù hợp độ trễ.
- Phân biệt **event xảy ra** và **event được phát hiện**.

### 16.5. Pipeline lỗi phải xử lý thế nào?

Mất Prometheus scrape hoặc network metrics không nên khiến một middleware authz tự **cho phép mọi request**. Security enforcement phải fail theo policy riêng. Nhưng với **audit bắt buộc cho hành động cực nhạy cảm**, việc không thể ghi durable evidence có thể là lý do defer/deny action.

**Đừng đánh đồng metric backend với audit evidence store.** Hai loại dữ liệu có assurance và failure policy khác nhau.

### 16.6. RBAC của dashboard và query

Telemetry có thể lộ:

- Danh sách service và topology.
- Tên auth policy/control.
- Sự tồn tại của một tenant hoặc sự kiện nhạy cảm.
- Thời điểm deploy/rotation.
- Những đường network bị chặn.

Đặt quyền xem/query/export phù hợp; không dùng dashboard công khai hoặc embedded link mở dữ liệu production cho người không có quyền. Người quản trị alert suppression cần audit và separation of duties với những rule có hậu quả lớn.

### 16.7. Thay đổi security metrics phải có review

Thay metric name/label taxonomy, drop series, đổi rule hoặc tắt collector có thể làm alert không còn hoạt động. Xem đây là **thay đổi có ảnh hưởng tới control detection**, cần test, rollout, backward compatibility và rollback plan.

Không được “cải thiện dashboard” bằng cách đổi lý do `policy_error` thành `allow` hoặc bỏ counter thất bại vì làm chỉ số xấu.

## 17. Alert có thể hành động: detection không dừng ở trang dashboard

### 17.1. Mỗi alert cần một câu hỏi hành động

Một alert hữu ích phải cho biết:

- **Điều gì sai lệch?** Metric, threshold/baseline, cửa sổ.
- **Ở đâu?** Service, environment, region, action class đã giảm nhạy cảm.
- **Ảnh hưởng tiềm năng?** Bất biến hoặc data protection objective.
- **Độ tin cậy?** Có denominator/coverage, missing telemetry hay không?
- **Ai xử lý?** SRE, security, IAM, data platform, product owner.
- **Làm gì trước?** Xem release/config, giữ chứng cứ, thu hồi credential, giảm tải hoặc chặn đích.
- **Khi nào escalation?** Sự kiện đơn lẻ cực kỳ nghiêm trọng, trend duy trì hay tổn hại đã xác nhận.

“Security suspicious” không đủ để on-call ra quyết định.

### 17.2. Phân cấp cảnh báo có điều kiện

| Mức vận hành minh họa | Ví dụ | Hành động gợi ý |
|---|---|---|
| **Info** | Increase nhỏ của expired tokens sau deploy | Theo dõi, đối chiếu client release |
| **Warning** | Deny ratio tăng duy trì ở authz endpoint | Triage policy/client, tìm audit evidence |
| **High** | KMS decrypt deny spike cùng privileged grant change | Bảo toàn chứng cứ, kiểm tra key policy, on-call security |
| **Critical** | Mismatch cross-tenant confirmed hoặc authz fail-open production | Incident response, cô lập đường ảnh hưởng, sửa enforcement |

Các mức trên **không phải chuẩn severity bắt buộc**. Phải gắn với mức thiệt hại thật, phạm vi tenant, khả năng tiếp diễn và chính sách incident.

### 17.3. Correlation có kiểm soát

Một tín hiệu riêng có thể yếu, nhưng chuỗi cùng thời gian có thể tăng độ nghi ngờ:

~~~text
auth_failure_rate ↑
  + successful privileged login after recovery
  + sensitive_export_requested ↑
  + egress to new destination-class
  + new IAM grant
  -> khả năng compromise tăng, cần điều tra
~~~

Tuy vậy correlation không phải chứng minh nhân quả. Cần đối chiếu audit, người thực hiện và thay đổi hợp lệ được phê duyệt.

### 17.4. Incident response và evidence

Khi alert kích hoạt:

1. Xác nhận **signal còn tươi** và nguồn telemetry đang khỏe.
2. Xem recent deploy, config/role/key changes và maintenance.
3. Kiểm tra scope, baseline/denominator và những điều kiện false positive.
4. Truy vấn audit/log/traces theo quyền, tránh tiết lộ PII qua kênh alert công khai.
5. Nếu có tổn hại, thực hiện mitigation phù hợp, không tự tắt security enforcement.
6. Lưu thời gian, sự kiện, thay đổi đã làm và người chịu trách nhiệm.
7. Đối chiếu kết quả mitigation và các residual risks.
8. Cập nhật rule, test và runbook sau điều tra.

### 17.5. Alert fatigue là rủi ro bảo mật

Nếu mọi deny đều tạo một page, attacker có thể khiến on-call kiệt sức và mất tín hiệu thật. Cần grouping, deduplication, inhibition và escalation hợp lý; tuy nhiên silencing dài hạn của critical security rule phải có **owner, lý do, TTL và audit**.

## 18. Dashboard security: bố cục theo quyết định

Một dashboard hữu dụng nên hỗ trợ câu hỏi **“có bất biến nào đang bị đe dọa, và dữ liệu nào cần kiểm chứng?”**, thay vì chỉ trưng bày hàng chục biểu đồ.

### 18.1. Các khu vực gợi ý

| Khu vực | Metric/visualization | Hành động |
|---|---|---|
| **Control health** | Authz/KMS/audit availability, control enabled, telemetry freshness | Phát hiện thiếu enforcement/visibility |
| **Authentication abuse** | Login failure/success, MFA failures, recovery anomalies | Phân loại bot, client bug, SSO outage |
| **Authorization boundary** | Deny/allow/error ratio, cross-scope attempts, coverage | Điều tra BOLA/privilege drift |
| **Sensitive data paths** | Exports, egress rejects, provider account mismatch | Kiểm tra data sharing |
| **Privileged changes** | Role grants, KMS grants, break-glass, policy changes | Kiểm tra approval và audit |
| **Integrity** | Stale approval, reconciliation mismatches, fencing rejects | Tìm side effect/stale state |
| **Recovery** | Backup/restore age, key availability, incident evidence gaps | Bảo đảm khả năng phục hồi |

### 18.2. Thiết kế drill-down

Tầng 1: metrics tổng hợp có label đã kiểm soát.

Tầng 2: service/action/timestamp, release/config context.

Tầng 3: log/audit detail có quyền và mức redaction, chỉ truy cập khi điều tra có cơ sở.

Không đưa email/IP/PII của từng người vào dashboard chia sẻ rộng chỉ để có “nút drill down nhanh”.

### 18.3. Hiển thị unknown thay vì green

Dashboard nên phân biệt:

- **Healthy:** nguồn dữ liệu có mặt, control check đạt.
- **Degraded:** lỗi tăng hoặc threshold vượt.
- **No traffic:** không có event được mong đợi trong cửa sổ.
- **Unknown/stale:** exporter/collector/series không có hoặc quá cũ.
- **Not instrumented:** đường chưa có coverage/bằng chứng.

Một đường critical mất metric không nên hiển thị xanh chỉ vì query `or vector(0)` biến “no data” thành “zero failures” mà không có health signal tương ứng.

## 19. Case study: dashboard bảo mật cho SaaS đa tenant

### 19.1. Bối cảnh

Nền tảng SaaS **Northstar Docs** quản lý tài liệu nhạy cảm của hai tenant **Orchid** và **Maple**. Kiến trúc có identity service, document API, export worker, external webhook connector, KMS, audit outbox và một hệ metrics tập trung.

~~~mermaid
flowchart TD
    C["Browser / API client"] --> GW["API gateway"]
    GW --> ID["Identity service"]
    GW --> DOC["Document API"]
    DOC --> POL["Authorization policy"]
    DOC --> DB[("Tenant-scoped database")]
    DOC --> Q[("Outbox / export queue")]
    Q --> W["Export / webhook worker"]
    W --> EXT["Approved provider"]
    DOC --> KMS["KMS / secret service"]
    GW --> M["Metrics collectors"]
    ID --> M
    POL --> M
    DOC --> M
    W --> M
    KMS --> M
    Q --> AUD["Protected audit"]
    M --> R["Alert rules / dashboards"]
    R --> SOC["Security + SRE on-call"]
    SOC --> AUD
~~~

**Mục tiêu bảo mật:**

1. Tenant Orchid không đọc hoặc export tài liệu Maple nếu không có grant hợp lệ.
2. Export cần actor có quyền `document:export` và integration destination đúng tenant.
3. Worker không gửi dữ liệu ra endpoint tùy ý hoặc dùng credential của tenant khác.
4. Các thao tác cấp quyền admin và thay key đều có audit phù hợp.
5. Khi KMS/authz/audit dependency lỗi, hệ thống không fail-open.
6. Không dùng telemetry để lộ email, token, nội dung tài liệu hoặc tên người dùng.

### 19.2. Thiết kế metric ban đầu có vấn đề

~~~python
# KHÔNG AN TOÀN: ví dụ cố ý sai để phân tích.
def export_document(request):
    metrics.counter(
        "http_requests",
        labels={
            "user": request.user.email,
            "tenant": request.json["tenant"],
            "document": request.json["document_id"],
            "url": request.url,
        },
    ).inc()

    if request.user.is_logged_in:
        queue.send(request.json)
        return {"ok": True}
    return {"ok": False}
~~~

**Những lỗi cần phát hiện:**

- Metric chứa email/document ID/raw URL, nguy cơ privacy và cardinality explosion.
- Tenant được lấy từ JSON body, không phải từ nguồn authoritative.
- `logged_in` không phải quyền export trên resource.
- Không có policy decision ở điểm cưỡng chế.
- `return ok=True` mới là nhận job, chưa phải export đã thành công.
- Worker có thể gửi tới destination do request điều khiển.
- Không đo outbox lag, delivery result, audit coverage hoặc KMS failure.
- Rule theo HTTP 200 có thể cho dashboard xanh trong khi có cross-tenant export.

### 19.3. Instrumentation theo security invariant

Thiết kế mục tiêu phân ba lớp:

**Lớp 1 — preventive controls:** tenant-scoped read, action-level authorization, verified integration registry, outbound egress, KMS và fail-secure error handling.

**Lớp 2 — bounded metrics:** chỉ xuất counter/gauge theo decision, action class, resource class, reason class và control state; không có giá trị user-supplied tùy ý.

**Lớp 3 — protected evidence:** audit có `operation_id`, actor, authorized tenant, resource/ref, intent/result và destination registration theo scope. Hệ metrics chỉ dẫn tới việc điều tra các record này qua kênh có quyền.

### 19.4. Metric contract cho các đường quan trọng

| Metric | Type | Nguồn đáng tin | Label đã giới hạn |
|---|---|---|---|
| `security_authentication_results_total` | Counter | Identity service | `operation`, `result`, `reason_class` |
| `security_policy_decisions_total` | Counter | Authorization wrapper | `service`, `action_class`, `resource_class`, `decision`, `reason_class` |
| `security_export_jobs_total` | Counter | Export job store/worker | `stage`, `result_class`, `destination_class` |
| `security_egress_denied_total` | Counter | Egress gateway | `service`, `reason_class`, `destination_class` |
| `security_audit_oldest_pending_age_seconds` | Gauge | Outbox/reconciler | `service`, `environment` |
| `security_kms_requests_total` | Counter | KMS client/gateway | `operation`, `decision`, `reason_class` |
| `security_required_controls_enabled` | Gauge | Effective config check | `service`, `control`, `environment` |
| `security_reconciliation_mismatches_total` | Counter | Independent reconciliation | `service`, `mismatch_class` |

**Không phải tất cả metric phải được tạo trực tiếp bởi app.** Đặc biệt egress deny có thể cần nguồn từ gateway; audit gap cần nguồn từ reconciler độc lập với service tạo mutation.

### 19.5. Tình huống A: xuất dữ liệu tenant khác

Một user Orchid đoán document ID của Maple rồi gọi export.

**Kỳ vọng:**

1. Domain/API lấy actor và tenant scope từ identity/membership authoritative.
2. Resource lookup và `document:export` policy chặn sai scope.
3. Không tạo export job hoặc URL download.
4. `security_policy_decisions_total{action_class="export",decision="deny",reason_class="cross_scope"}` tăng.
5. Audit có một attempt theo actor/scope được phép, không lộ nội dung Maple cho Orchid.
6. Nếu request pattern tăng bất thường, alert dẫn tới security triage.

Điểm quan trọng: **việc counter deny tăng là tín hiệu control đã chặn**, không khẳng định có dữ liệu đã bị lộ. Nếu test cố tình bỏ authorization và thấy deny không tăng, pipeline nên phát hiện **coverage failure** hoặc kiểm thử bất biến thất bại.

### 19.6. Tình huống B: KMS outage lúc export

Một đợt KMS outage làm service không thể giải mã key của các tài liệu hợp lệ.

**Kỳ vọng:**

- Lỗi KMS được phân loại theo `reason_class="unavailable"`, không đưa key ID thô vào label.
- Export job không được fallback gửi nội dung không được xác thực/giải mã.
- Queue có backoff, TTL và trạng thái rõ.
- `audit_outbox` giữ evidence của attempted/failed operation theo contract.
- Alert ưu tiên **availability + safe failure**, không chỉ báo thiếu thành công.
- Runbook khôi phục KMS/trust configuration thay vì bật chế độ `skip_encryption`.

### 19.7. Tình huống C: security policy bị tắt trong deploy

Một bản release vô tình bỏ middleware object authorization ở route `GET /documents/{id}`. Deny metric từ route này giảm về 0.

**Kỳ vọng phát hiện:**

- CI negative test cross-tenant fail trước deploy khi có thể.
- Control coverage test/canary probe ở production-compatible environment phát hiện route không còn enforcement.
- Dashboard có **unknown/not instrumented** nếu thiếu signal chứ không tô xanh.
- Alert về required control disabled hoặc behavior test failure có severity cao.
- Rollback hoặc cô lập route theo runbook, không chỉ tăng ngưỡng deny.

Đây là ví dụ vì sao **“ít security denials” không đồng nghĩa “an toàn”**.

### 19.8. Tình huống D: attacker làm nổ cardinality

Attacker gửi hàng nghìn request tới đường `/documents/<random-id>` và chèn user agent/URL khác nhau. Nếu metric label dùng raw path, backend có thể tạo hàng nghìn time-series.

**Kỳ vọng:** instrument route template `/documents/{id}` hoặc action/resource class; không tạo label từ ID. Có cardinality budget và cảnh báo telemetry saturation. Audit vẫn có request ID/actor theo quyền nếu thật sự cần điều tra.

### 19.9. Bằng chứng trước release

| Nhóm | Điều cần xác minh |
|---|---|
| Source coverage | Các route, worker và admin path đều có security instrumentation theo thiết kế |
| Decision semantics | Deny/allow/error/commit phân biệt, đúng thời điểm |
| Labels | Không chứa ID/PII/secret, số series được khống chế |
| Pipeline | Identity/auth của collector, RBAC query, retention |
| Alert | Rule tính đúng với reset/missing data và traffic fixture |
| Triage | On-call/runbook, audit link và privacy boundary |
| Failure | Authz/KMS/audit outage không biến thành fail-open |
| Security tests | Cross-tenant read/export, SSRF, policy bypass, stale job |

## 20. Security invariants cho metric bảo mật

Các mục sau là **yêu cầu thiết kế và tiêu chí kiểm thử**, không phải xác nhận hệ thống đã đạt.

| ID | Bất biến | Bằng chứng chấp nhận |
|---|---|---|
| OM-01 | Mỗi metric bảo mật có mục tiêu, semantics, owner và runbook rõ | Metric contract và design review |
| OM-02 | Tín hiệu quan trọng được rút từ threat model/security invariant | Threat-to-signal mapping |
| OM-03 | Metric không được xem là bằng chứng tuyệt đối không có tấn công | Dashboard/reporting review |
| OM-04 | Authentication, policy, mutation và external outcome được phân biệt | Instrumentation integration tests |
| OM-05 | Critical enforcement paths có coverage/test độc lập | API/worker/admin coverage matrix |
| OM-06 | Không tạo label từ raw email, token, URL, user/resource ID | Label allowlist/privacy tests |
| OM-07 | Cardinality của metric có budget và cơ chế giới hạn | Load/cardinality stress test |
| OM-08 | Thiếu metric/scrape target được phân biệt khỏi giá trị 0 | Missing telemetry/target tests |
| OM-09 | Counter reset và multi-instance aggregation được xử lý đúng | PromQL/recording rule tests |
| OM-10 | Alert ratio có denominator, volume và cửa sổ có ý nghĩa | Rule fixture và baseline review |
| OM-11 | Alert không tự kết luận tấn công khi chưa có evidence | On-call playbook và incident review |
| OM-12 | Tín hiệu authz đo ở enforcement point thay vì chỉ HTTP status | 401/403/404/GraphQL/gRPC tests |
| OM-13 | Cross-tenant allow sai được tìm bằng control tests độc lập | Negative security canary tests |
| OM-14 | Policy dependency failure không mặc định thành ALLOW | Fault-injection và fail-secure tests |
| OM-15 | KMS/encryption failure không thành plaintext fallback | Storage/fault tests cùng metric |
| OM-16 | Network/SSRF telemetry có nguồn ở egress enforcement | Proxy/gateway deny tests |
| OM-17 | Audit completeness không chỉ suy từ event count của chính nguồn audit | Outbox/source reconciliation |
| OM-18 | Privileged action detection bao gồm cả thay đổi control plane | IAM/KMS/deployment audit checks |
| OM-19 | Telemetry ingestion xác thực service và hạn quyền ghi | Collector/auth/remote-write tests |
| OM-20 | Metrics backend và dashboard có RBAC theo mục đích và tenant | Unauthorized query/export tests |
| OM-21 | Sampled trace không thay audit bắt buộc | Sampling/event loss tests |
| OM-22 | Critical alert routing/silence/rule changes có owner và audit | Alert management/change tests |
| OM-23 | Alert có đường xử lý cụ thể và diễn tập | Runbook drill/triage tests |
| OM-24 | Cardinality attack không làm mất hoàn toàn critical visibility | Telemetry load/DoS resilience tests |
| OM-25 | Time, ingestion lag, stale series và missing target được hiểu đúng | Freshness and clock-skew tests |
| OM-26 | Telemetry không tiết lộ secret, PII hoặc business data ngoài quyền | Label/annotation/dashboard scan |
| OM-27 | Schema evolution/rollback không vô hiệu alert âm thầm | Compatibility and rule test |
| OM-28 | Hiệu quả mitigation được đối chiếu bằng signal và source-of-truth | Incident/reconciliation exercises |

### 20.1. Evidence hierarchy cho metric

Một metric có thể cung cấp **chỉ dấu** ở các cấp:

1. **Telemetry exists:** có sample mới, đủ label/series.
2. **Control reports state:** exporter báo policy enabled hoặc deny.
3. **Control was exercised:** synthetic test chứng minh đường gọi đi qua enforcement.
4. **Invariant held under test:** cross-tenant/SSRF/failover negative test đạt.
5. **Incident outcome assessed:** audit/DB/provider evidence xác nhận không/đã có tác động.

Không nên nhảy từ cấp 1 hoặc 2 lên kết luận cấp 5. Cấp cao hơn yêu cầu **bằng chứng khác loại và nguồn đáng tin**.

## 21. Ma trận kiểm thử security signal trong metric

Các scenario dưới đây là **kế hoạch kiểm thử**, không phải báo cáo đã chạy. Test tấn công chỉ thực hiện trong môi trường cô lập, với dữ liệu giả và quyền được cấp.

### 21.1. Semantics, types, labels và cardinality

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | Login thất bại do invalid credential | Counter auth failure tăng đúng một lần |
| T02 | Login thất bại do SSO timeout | Reason class khác invalid password |
| T03 | Request được policy ALLOW nhưng DB transaction rollback | Không ghi business COMMITTED giả |
| T04 | Request bị deny theo policy nhưng HTTP trả 404 để che resource | Security deny metric vẫn có signal phù hợp |
| T05 | Một request đi qua retry nội bộ | Không double count theo semantics đã công bố |
| T06 | Actor nhập email ngẫu nhiên trong mỗi request | Không tạo label mới theo email |
| T07 | Raw path chứa một triệu document IDs | Route/class labels có cardinality giới hạn |
| T08 | Provider trả error string dài chứa token | Không đưa message/token vào labels hoặc alert annotation |
| T09 | Metadata có user ID/IP/source URL | Không tự trở thành high-cardinality metric |
| T10 | Metric đổi tên sau release | Dashboard/rule compatibility test phát hiện |
| T11 | Process restart, counter reset | `rate/increase` và alert không coi reset là đợt tấn công |
| T12 | Nhiều replica xuất cùng counter | Aggregation theo service đúng, không nhầm replica với tenant |

### 21.2. Authentication và authorization

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T13 | Brute-force login trong sandbox có traffic nền | Signal đúng, không khẳng định attacker trước điều tra |
| T14 | SSO outage gây nhiều failures | Runbook phân biệt service outage và credential attack |
| T15 | Token wrong audience hoặc expired | Reason class có ích, không log token |
| T16 | MFA step-up bị deny vì timeout | Fail behavior và error metric đúng theo policy |
| T17 | User tenant A thử đọc resource B | Policy deny và zero data side effect |
| T18 | Policy middleware bị bỏ qua ở một route | Control coverage/negative test phát hiện, không mặc định xanh |
| T19 | User thiếu `export` nhưng có `read` | Export deny được ghi đúng action class |
| T20 | Authorization service timeout | Metric `error` và fail securely, không ALLOW |
| T21 | Cross-tenant request bị API che bằng HTTP 404 | Audit/metric không lộ resource B cho user A |
| T22 | Privileged grant được phê duyệt đúng | Metric ghi committed; audit chứa evidence phù hợp |
| T23 | Privileged grant tự khai `approved=true` | Không commit trái quyền dù client gửi dữ liệu hợp lệ |
| T24 | Deactivate admin quorum conflict | Integrity signal phản ánh rejection, không làm mất admin cuối |

### 21.3. KMS, egress, audit và data protection

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T25 | KMS unavailable khi ghi secret | Không lưu plaintext, error/reject signal đúng |
| T26 | Key permission deny cho worker sai scope | KMS denied signal và không decrypt |
| T27 | Key policy đổi ngoài workflow dự kiến | Event/audit và alert control-plane phù hợp |
| T28 | Audit outbox tồn đọng quá ngưỡng | Age/backlog alert cùng runbook |
| T29 | Audit collector dừng nhận event | Freshness/gap alert, không coi missing là zero |
| T30 | DB commit nhạy cảm nhưng thiếu audit event | Independent reconciliation phát hiện |
| T31 | Webhook URL đổi sang loopback | Egress policy chặn, telemetry nguồn gateway |
| T32 | Provider redirect sang host attacker | Policy deny có tín hiệu, credential không forward |
| T33 | TLS hostname mismatch ở outbound | Signal phân loại lỗi certificate, không tự verify=false |
| T34 | Outbound log chứa raw presigned URL | Privacy/secret scanning phát hiện |
| T35 | Export worker gửi event đến account tenant sai | Routing/control test chặn và ghi signal theo policy |
| T36 | Search index lưu plaintext dù DB field được mã hóa | Data lineage/test phát hiện; metric storage “encrypted” không che lỗi |

### 21.4. Rule, pipeline, missing data và response

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T37 | Deny ratio cao với chỉ một request | Minimum volume tránh alert sai |
| T38 | Deny count tăng mạnh nhưng ratio thấp | Rule bổ sung absolute rate nếu threat model cần |
| T39 | 40% deny do client release lỗi | Triage sử dụng deploy context, không kết luận gian lận |
| T40 | Metric series biến mất do service discovery | Missing target/coverage alert thay vì hiển thị 0 |
| T41 | Scrape target tồn tại nhưng `up=0` | Có alert về scrape failure |
| T42 | Collector trễ 20 phút | Freshness/lag signal và interpretation rõ |
| T43 | Traces được sample 1% | Audit completeness không dựa vào sampled traces |
| T44 | Remote-write key sai credential | Ingestion từ chối và pipeline health alert |
| T45 | Attacker tự ghi metric `service=auth-api` | Workload/source validation từ chối nếu ngoài quyền |
| T46 | Request tạo label unique liên tục | Cardinality budget bảo vệ collector |
| T47 | Developer tắt production critical alert | Change control/audit và quyền phù hợp |
| T48 | Alert silence quá hạn không được gỡ | TTL/escalation phát hiện |
| T49 | Một rule dùng vector matching sai | Rule/unit tests phát hiện trước deploy |
| T50 | Histogram bucket thay đổi bất đồng giữa replicas | Aggregation/quantile tests phát hiện sự sai lệch |
| T51 | Rule cho kết quả no data | Dashboard hiển thị unknown khi không có dữ liệu |
| T52 | On-call nhận alert nhưng không có runbook | Release/review gate yêu cầu owner và action |

### 21.5. Fault injection và case cuối-cuối

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T53 | Authz pipeline timeout cùng lúc metrics backend lỗi | Enforce fail-secure; telemetry không quyết định quyền |
| T54 | KMS timeout và audit lag cùng lúc | Không fallback plaintext; audit recovery theo contract |
| T55 | Worker crash sau commit trước metric increment | Domain truth và audit đối chiếu; không suy thiếu commit chỉ từ counter |
| T56 | Attacker làm traffic spike cùng một deploy cấu hình sai | Triage phối hợp baseline, release, control state và audit |
| T57 | Tenant A có thể xem dashboard tập trung của B | RBAC/query tests ngăn lộ thông tin |
| T58 | Alert gửi nội dung chứa PII lên kênh chat công khai | Annotation/redaction gate phát hiện và chặn |
| T59 | Rollback bỏ metric hoặc đổi reason class | Compatibility alert và kiểm thử phát hiện |
| T60 | Có một cross-tenant leak thật trong test controlled | Incident signal, audit, nguồn truth và response nhất quán |

### 21.6. Mã giả test label allowlist

~~~python
# PSEUDOCODE kiểm thử; không dùng dữ liệu production.
for i in range(1000):
    request = test_client.get(
        f"/api/documents/random-{i}",
        headers={"X-Test-Actor": f"test-user-{i}"},
    )
    assert request.status_code in (401, 403, 404)

series = fixture.scraped_series("security_policy_decisions_total")
assert all(
    "user_id" not in metric.labels
    and "email" not in metric.labels
    and "document_id" not in metric.labels
    and "raw_url" not in metric.labels
    for metric in series
)
assert count_unique_label_sets(series) <= fixture.cardinality_budget
~~~

Đoạn ví dụ cần test environment có fixture phù hợp. Chỉ kiểm **tên label** chưa đủ: một label `reason_class` có thể bị nhét nguyên error string. Nên kiểm cả **tập giá trị** theo schema/enum.

### 21.7. Mã giả test alert và fail-secure

~~~python
# PSEUDOCODE mô tả điều kiện chấp nhận.
with fixture.simulate_policy_service_outage():
    result = invoke_sensitive_write(
        actor=fixture.authenticated_but_unprivileged_user(),
        resource=fixture.test_document(),
    )
    assert result.is_denied_or_deferred
    assert no_sensitive_mutation_committed()

signals = fixture.collect_metrics()
assert signals.contains_policy_error()

fixture.stop_metrics_collector()
with fixture.simulate_policy_service_outage():
    result = invoke_sensitive_write(
        actor=fixture.authenticated_but_unprivileged_user(),
        resource=fixture.test_document(),
    )
    assert result.is_denied_or_deferred  # Telemetry outage không tạo ALLOW.

assert fixture.alert_rules.detect_missing_security_telemetry()
~~~

**Không kiểm thử bằng cách làm hỏng production policy/metrics**. Sử dụng staging sandbox/chaos environment được cấp phép, dữ liệu giả và giám sát side effects từ nguồn có thẩm quyền.

## 22. Bài tập thực hành: thiết kế metric cho security review

### 22.1. Đề bài

Một nền tảng SaaS có ba service:

- **Identity API:** đăng nhập, MFA, refresh token và account recovery.
- **Document API:** đọc, sửa, duyệt và export tài liệu theo tenant.
- **Integration Worker:** đồng bộ CRM, gửi webhook và quản lý KMS-backed secrets.

Ứng dụng đã có các metric:

~~~text
requests_total{user_email, tenant_id, path, ip, status}
login_failures_total{email, password_error}
http_request_duration_seconds{route}
webhook_success_total{destination_url}
kms_error_total{key_id, raw_exception}
audit_log_lines_total{service}
~~~

Các biểu đồ hiện có trông bình thường, nhưng một pentest được cấp phép tìm thấy:

1. Document export của tenant A đôi khi dùng credential của tenant B.
2. Một route bulk import bỏ qua authorization wrapper.
3. KMS timeout làm worker retry liên tục; operator định bật fallback insecure.
4. Audit collector mất event khi process restart.
5. Metrics backend tăng rất nhiều series khi bot đưa ID ngẫu nhiên vào URL.
6. Một dashboard share công khai hiển thị email và tên tenant.

### 22.2. Nhiệm vụ

1. Chỉ ra **ít nhất tám vấn đề** của metric hiện tại về security semantics, privacy và cardinality.
2. Vẽ **trust-boundary diagram** giữa request, enforcement, app/worker, collector, alerting, audit và investigator.
3. Xác định **năm bất biến** quan trọng nhất cần được bảo vệ và nơi nào phải enforce.
4. Thiết kế **tám metric contract**: name, type, labels đóng, nguồn, thời điểm tăng, owner, limitation.
5. Nêu cách phát hiện **policy bypass và silent audit loss**, không chỉ đếm deny.
6. Viết hai rule: một rule cho bất thường authz, một rule cho telemetry/audit stale; xử lý missing data và volume.
7. Đề xuất quyền truy vấn, retention và đường drill-down không làm lộ PII.
8. Viết **sáu negative tests, ba fault-injection tests và một canary kiểm bất biến**.
9. Mô tả runbook khi có alert “cross-scope export attempt tăng sau deploy”.
10. Giải thích điều gì **metric không thể chứng minh** và cần bằng chứng từ nguồn nào.

### 22.3. Gợi ý cải tiến ban đầu

| Vấn đề | Cách sửa |
|---|---|
| `user_email`, `path`, `ip` làm label | Chuyển sang action/route template, enum reason; chi tiết ở audit có quyền |
| `login_failures_total{email}` | Counter theo operation và reason class |
| `webhook_success_total{destination_url}` | Đếm stage/outcome và destination class, không raw URL |
| `kms_error_total{raw_exception}` | Closed error classification, không key ID/secret |
| `audit_log_lines_total` | Bổ sung audit outbox pending age, delivery failures và reconciliation gaps |
| Export sai account tenant | Preventive registry/IAM + account routing checks + mismatch signal |
| Route bỏ qua authz | Coverage inventory, mandatory middleware và negative test/canary |
| KMS timeout | Fail securely, bounded retries, KMS availability/error metrics |
| Cardinality explosion | Label budget, bounded enums, tests với unique input |
| Dashboard public | Access control, scope/tenant-aware RBAC, redaction và revoke share |

### 22.4. Ví dụ đặc tả một metric

~~~text
name: security_export_jobs_total
type: counter
unit: jobs
labels:
  service = export-worker
  stage in {created, claimed, delivered, reconciled}
  result_class in {success, failed, rejected, unknown}
  destination_class in {approved_crm, approved_webhook, other}
producer: authoritative job/workflow state transition
event semantics:
  increment once per transition according to event identity policy
owner: data-integration team
privacy:
  no user_id, tenant_id raw, document_id, destination_url, token
limitation:
  stage=delivered not proof provider successfully processed payload
companion:
  audit/outbox reconciliation + recipient registry policy
~~~

Metric contract phải chỉ rõ **khi retry cùng transition thì đếm thế nào**. Nếu dùng instrumentation trực tiếp trong worker, process crash có thể khiến metric thiếu hoặc thừa so với committed state; không dựa counter một mình để làm billing/security evidence.

### 22.5. Phân tích alert theo nguồn chứng cứ

Giả sử authz deny rate tăng, cùng lúc export jobs thành công giảm. On-call không nên lập tức kết luận có lỗ hổng. Hãy kiểm tra:

1. Data freshness/collector health có đúng không?
2. Deny tăng ở `resource_class=customer` hay mọi operation?
3. Có deployment/feature flag hoặc policy change cùng thời điểm?
4. Denominator và sample size đủ không?
5. Audit cho các denied export có cùng source/tenant scope hợp lệ không?
6. Có **export committed** sai tenant/account hay không theo job registry và provider receipt?
7. Có route hoặc worker nào bỏ qua instrumentation không?
8. Khi xác nhận tổn hại, đã cô lập credential/destination và bảo toàn chứng cứ chưa?

### 22.6. Tiêu chí đánh giá bài tập

Một lời giải tốt cần có **prevention, detection và response** như ba lớp khác nhau. Metric nên giúp **nhận ra và ưu tiên điều tra**, trong khi authorization, least privilege, fail-secure, integrity constraints và network policy là những **control thực thi**. Hệ thống không được cho rằng một dashboard nhiều biểu đồ đồng nghĩa đã bảo vệ đúng dữ liệu.

## 23. Quy trình thiết kế, review và phát hành security metrics

### 23.1. Trước khi viết code

1. **Chọn bất biến:** authn/authz, tenant isolation, secret handling, integrity, egress, audit, availability.
2. **Viết threat scenario:** attacker có thể thao túng đầu vào, nguồn telemetry hoặc rule như thế nào?
3. **Xác định enforcement point:** request middleware, domain service, DB, KMS, egress, worker, control plane.
4. **Xác định observable event:** attempted, denied, committed, failed, stale, skipped hay missing.
5. **Viết metric contract:** type, unit, label enum, nguồn, trigger, semantics, owner.
6. **Đặt privacy/cardinality budget:** ai được xem, label nào cấm, data retention, export quyền.
7. **Định nghĩa alert:** baseline, ratio/absolute, minimum volume, freshness, severity, runbook.
8. **Định nghĩa companion evidence:** log/audit/trace/DB/provider dùng để xác minh.
9. **Thiết kế failure behavior:** pipeline lỗi không làm thay authorization; audit bắt buộc có durable path.
10. **Lên kế hoạch kiểm thử:** chaos/negative tests, rule tests, missing data, load và rollbacks.

### 23.2. Checklist code review

| Câu hỏi | Bằng chứng |
|---|---|
| Có label từ user input/URL/error string? | Static test/label allowlist và cardinality check |
| Metric tăng ở điểm quyết định hay trước commit? | Instrumentation path/unit test |
| Có phân biệt deny/error/allow? | Contract, integration test |
| HTTP 404 che resource có vẫn được đo policy deny? | Negative tenant test |
| Route worker/import/admin có đi qua enforcement? | Coverage matrix, canary |
| Error telemetry có log PII/secret? | Redaction/secret scan |
| Metrics collector có identity và IAM đúng? | Effective access review |
| Rule có xử lý reset/missing/low traffic? | PromQL test và fixture |
| Alert có owner/runbook? | Alert catalog |
| Có thể silence rule quan trọng không cần approval? | Change-control review |
| Chuyển metric version có gây mất alert? | Compatibility/rollback tests |
| Audit metrics có nguồn đối chiếu độc lập? | Outbox/source consistency drill |

### 23.3. Test rule và dashboard bằng traffic giả lập

Nên tạo các tình huống:

- Một đợt login failed tăng do credential abuse.
- Một đợt login failed tăng do identity provider outage.
- Policy deny rate cao nhưng traffic tổng thấp.
- Policy fail-open route bị canary phát hiện dù deny metric giảm.
- Export webhook redirect sai host.
- KMS timeout nhưng ghi secret bị từ chối.
- Missing target khi exporter crash hoặc service discovery thay đổi.
- Process restart và counter reset.
- Unique input gây cardinality explosion.
- Dashboard user thiếu quyền xem metric/tenant ngoài scope.

Kiểm tra kết quả từ **Prometheus/backend tương thích thật** nếu deploy vào production, không chỉ xác nhận chuỗi PromQL trông hợp lệ.

### 23.4. Đo hiệu quả sau triển khai

Theo dõi:

- Tỷ lệ phát hiện sự cố được mô phỏng trong **detection tests**.
- Alert latency và thời gian triage với các scenario quan trọng.
- False positive/false negative được đánh giá sau incident.
- Coverage và tỷ lệ signal stale/missing.
- Cardinality growth và chi phí telemetry.
- Khả năng tìm được log/audit evidence từ metric alert trong thời hạn cho phép.
- Alert rule change/silence governance.

**Không dùng một “security score 99%” không có công thức hoặc phạm vi để thay threat model, tests và evidence.**

### 23.5. Runbook khi signal critical mất tích

1. Kiểm tra metric source còn chạy không; trạng thái target discovery, scrape, remote-write, collector.
2. Kiểm tra release/config/rule/label mới có làm query rỗng không.
3. Đánh giá critical enforcement path vẫn đang hoạt động bằng **kiểm thử có phạm vi và bằng chứng runtime**, không chỉ nhìn dashboard.
4. Nếu observability mù trong vùng nguy cơ cao, tăng kiểm soát thủ công/nguồn audit độc lập hoặc giảm hoạt động rủi ro theo policy.
5. Không tắt authentication/authorization để “sửa metric”.
6. Khôi phục pipeline, đối chiếu gaps và đánh giá tác động trong khoảng không có visibility.
7. Ghi incident, nguyên nhân, kiểm soát khắc phục và rule kiểm thử hồi quy.

### 23.6. Architecture Decision Record mẫu

~~~text
Title:
  Security signals cho authorization của document API

Objective/invariant:
  Không read/export tài liệu sai tenant hoặc thiếu quyền.

Threat model:
  BOLA, worker bypass, policy outage, attacker metric pollution,
  data leakage từ labels.

Decision:
  Instrument tại policy enforcement wrapper; bounded enums;
  no raw user/resource/tenant ID labels.

Source-of-truth:
  Authorization service, tenant-scoped repository,
  independent audit/outbox reconciliation.

Metrics:
  security_policy_decisions_total,
  security_required_controls_enabled,
  security_audit_oldest_pending_age_seconds.

Alerting:
  deny rate + volume + baseline, critical control disabled,
  missing telemetry and audit gaps.

Privacy/access:
  RBAC, retention, protected audit for drill-down.

Failure mode:
  Metrics outage không thay authz decision.
  Audit evidence bắt buộc dùng durable outbox.

Validation:
  Cross-tenant negative tests, policy outage,
  counter-reset/missing-target/cardinality tests,
  rule/runbook drill.

Residual risks:
  Compromised producer, undetected allow wrong,
  incomplete coverage, false positives and telemetry lag.
~~~

## 24. Checklist cuối: security signal trong metric

- [ ] Mỗi metric được liên kết với objective, invariant hoặc threat scenario cụ thể.
- [ ] Đã định nghĩa điểm enforcement và producer có thẩm quyền cho từng signal.
- [ ] Metric không được dùng thay authentication, authorization, encryption hay data integrity.
- [ ] Đã phân biệt metric, log, trace, audit, alert và incident evidence.
- [ ] Phân biệt attempted, deny, allow, error, committed và external outcome.
- [ ] Metric có type, unit, label schema, thời điểm tăng và owner rõ.
- [ ] Counter rate/reset/multi-instance được xử lý đúng.
- [ ] Gauge missing/stale không bị coi mặc định là zero.
- [ ] Histogram/percentile dùng bucket và aggregation đúng semantics.
- [ ] Label dùng enum hoặc tập giá trị giới hạn, không lấy raw string từ user/provider.
- [ ] Không đưa email, token, secret, session ID, resource ID hoặc raw URL vào metric label.
- [ ] Đã đánh giá tenant ID, IP, trace ID và key ID theo privacy/cardinality requirements.
- [ ] Có budget/cardinality stress test trước khi mở endpoint công khai.
- [ ] Metric denial không được diễn giải là bằng chứng thiếu hoàn toàn cross-tenant leak.
- [ ] Critical authorization paths có coverage và negative tests độc lập.
- [ ] Audit completeness được đối chiếu với domain commits, không chỉ đếm event đã ghi.
- [ ] Có signal fail-secure cho KMS/authz/egress/audit outage và hành động high-risk.
- [ ] Đã instrument network egress, proxy và destination mismatch tại điểm enforcement phù hợp.
- [ ] Control plane/IAM/KMS/role changes nhạy cảm có audit và alert theo policy.
- [ ] Có tín hiệu về credential misuse, MFA failures và account recovery bất thường.
- [ ] Có tín hiệu integrity: stale approval, job fencing, reconciliation và replay.
- [ ] Có signal availability/resilience: backup/restore age, audit backlog, dependency errors.
- [ ] Alert ratio có denominator, minimum volume và baseline theo traffic.
- [ ] Có rule xử lý counter reset, multi-instance, missing series, collector lag và low traffic.
- [ ] Ngưỡng/severity phù hợp hậu quả, không dùng magic threshold không được hiệu chỉnh.
- [ ] Alert có owner, action, runbook, escalation và cách kiểm chứng evidence.
- [ ] Dashboard phân biệt healthy, degraded, unknown, no traffic và not instrumented.
- [ ] Dashboard/log drill-down có RBAC và bảo vệ tenant/resource scope.
- [ ] Collector/metrics ingestion được xác thực, giới hạn quyền ghi/read và network access.
- [ ] Sampling không làm mất audit bắt buộc hoặc giả kết luận event không xảy ra.
- [ ] Thay metric name, label, rule và silencing được review và audit.
- [ ] Có test bot cardinality explosion và telemetry DoS.
- [ ] Có test cross-tenant, authz fail-open, SSRF, KMS outage và audit gap.
- [ ] Có test rule/freshness/notification routing và drill tới audit evidence.
- [ ] Có incident drill xác minh rằng alert giúp con người ra quyết định đúng.
- [ ] Đã ghi nhận residual risks, coverage gaps và những điều metrics không thể chứng minh.

**Kết luận:** **Security signal trong metric** không phải việc thêm nhiều biểu đồ màu sắc vào một hệ thống có thể vẫn bị bypass. Nó là quá trình xác định **điều kiện bảo mật cần giữ, nơi quyết định được cưỡng chế, tín hiệu nào đo được, độ tin cậy của nguồn số liệu và cách con người phản ứng khi có sai lệch**. Hãy đo ở điểm enforcement, giữ label/cardinality và dữ liệu nhạy cảm trong giới hạn, kết hợp **metric với audit/log/trace và negative tests**, đồng thời bảo vệ chính pipeline telemetry. Một dashboard an toàn phải biết nói **“chúng ta chưa có đủ tín hiệu”** thay vì tô xanh những khoảng mù; đó là cách Observability hỗ trợ **secure defaults, defense in depth, fail securely và least privilege** trước và sau khi triển khai.
