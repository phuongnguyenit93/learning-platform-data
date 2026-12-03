# Theo dõi denied request: Quan sát quyết định từ chối để bảo vệ hệ thống mà không làm lộ dữ liệu

Một API quản lý tài liệu trả `403 Forbidden` khi nhân viên tenant A cố đọc tài liệu thuộc tenant B. Hành vi từ chối là đúng. Nhưng khi một đợt triển khai chính sách làm mọi nhân viên hợp lệ nhận `403`, hệ thống cũng báo đúng mã lỗi đó. Nếu dashboard chỉ đếm `4xx` theo tổng số, nhóm vận hành có thể không phân biệt được **tấn công dò quyền**, **sai cấu hình phân quyền**, **hết phiên xác thực**, **giới hạn tốc độ nhầm người dùng** và **dịch vụ phân quyền không khả dụng**.

**Theo dõi denied request** là thiết kế thu thập, liên kết, phân loại và phân tích những **yêu cầu bị từ chối tại các điểm cưỡng chế bảo mật** — authentication, authorization, network/edge, rate limiting, resource policies và các kiểm soát tương tự. Mục đích không phải “mọi từ chối đều là cuộc tấn công”, mà là **chứng minh kiểm soát có hiệu lực, phát hiện hành vi đáng ngờ, nhận diện lỗi chính sách/khả dụng và điều tra có bằng chứng mà không tạo thêm kênh rò thông tin**.

Bài thuộc chương **Observability** trong module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`), gắn với mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, xác định ranh giới tin cậy và giảm attack surface**. Theo dõi denied request cần được thiết kế **trước khi triển khai**: định nghĩa một quyết định từ chối là gì, sự kiện nào có giá trị, ai là nguồn sự thật, hành động nào tuyệt đối không có side effect, ai được xem dữ liệu và khi nào cần báo động.

**Mục tiêu học tập:** phân biệt các loại `DENY` và các mã HTTP; thiết kế structured security events có trusted identity/tenant/action/resource; nối các quyết định qua PEP/PDP/API/gateway/worker; xác định chỉ số, baseline, ngưỡng cảnh báo và false positives; quan sát cả đường bypass; bảo vệ log khỏi rò rỉ; thực hiện threat model, fault injection, test matrix, case study, ADR và checklist kiến trúc.

## 1. Denied request là gì và không phải là gì?

Một request bị từ chối khi **một thành phần có thẩm quyền quyết định không xử lý action đã yêu cầu**, chẳng hạn:

- Không xác minh được principal hoặc session: **authentication rejected**.
- Principal hợp lệ nhưng thiếu quyền với `action/resource/context`: **authorization denied**.
- WAF/edge/network policy chặn request theo rule: **edge blocked**.
- Quota hoặc rate limit không cho nhận thêm công việc: **admission/rate limited**.
- Resource đã chuyển trạng thái hoặc vi phạm điều kiện nghiệp vụ có tính bảo vệ: **business/security constraint rejected**.
- Hệ thống thiếu dữ liệu cần thiết để chứng minh quyền, như PDP/PIP timeout: **authorization indeterminate / fail-secure refusal**, không tự đồng nhất với một Deny chính sách xác định.

Không phải mọi response lỗi đều là security denial. Một `404` có thể do tài nguyên thật sự không tồn tại, hoặc do policy cố tình **ẩn sự tồn tại của tài nguyên trái quyền**. Một `429` có thể là quota được chủ đích áp để chống lạm dụng, hoặc rate limiter đang cấu hình sai. Một `500/503` có thể là lỗi server thuần túy, hoặc là việc **không thể chứng minh authorization** khi nguồn policy chết.

### Bảng phân loại ban đầu

| Kết quả quan sát | Có thể là denial? | Điều cần phân biệt |
| --- | --- | --- |
| `401 Unauthorized` | Thường là authentication challenge/failure | Token hết hạn, không có token, sai issuer/audience, lỗi verifier |
| `403 Forbidden` | Thường là authorization Deny | Principal đã xác minh? Action/resource/tenant/policy version nào? |
| `404 Not Found` | Có thể dùng để che sự tồn tại | Không leak resource existence; ghi internal reason an toàn |
| `429 Too Many Requests` | Admission/rate rejection | Principal/tenant/action quota; traffic hợp lệ có bị chặn nhầm? |
| `400/422` | Thường validation failure | Một số trường hợp chặn input nguy hiểm, không gắn nhãn attack tùy tiện |
| `409 Conflict` | Có thể là state/version rule | Thiếu quyền không phải nguyên nhân duy nhất |
| `500/503` | Thường hệ thống không khả dụng | Policy dependency lỗi có dẫn tới fail secure? |
| Không có HTTP response | Có thể bị chặn ở WAF, TLS, proxy hoặc worker | Quan sát tại đúng layer; không suy từ API logs |

**Quyết định nội bộ** (`PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`) và **mã HTTP đối ngoại** không tương đương 1-1. Phân loại theo **nguồn ra quyết định và ngữ nghĩa chính sách**, không chỉ dựa một số status code.

## 2. Vì sao quan sát denied request là một security control?

Một kiểm soát bảo mật không được quan sát sẽ khó biết **có đang hoạt động hay không**. Từ chối quyền là cơ chế **preventive**; telemetry về từ chối là cơ chế **detective** và hỗ trợ đánh giá hiệu quả thực thi.

### Năm giá trị thiết kế

1. **Phát hiện hành vi lạm dụng:** nhiều lần thử object ID của tenant khác, credential brute-force, access tới admin endpoint, query bị WAF chặn.
2. **Nhận diện lỗi policy:** đợt triển khai mới tạo `403` cho người dùng vốn có quyền, gây mất availability hợp lệ.
3. **Xác minh least privilege và non-bypassability:** các entry points quan trọng có decision evidence; đường legacy/worker không vô tình bỏ qua PEP.
4. **Điều tra và accountability:** biết actor đã xác minh, action, resource class, điểm quyết định, policy version, time và request correlation.
5. **Bảo vệ trải nghiệm người dùng:** `401` do expired session, `429` false positives và `INDETERMINATE` do PDP outage cần xử lý khác với tấn công.

### Giới hạn quan trọng

Số `DENY` nhiều **không tự chứng minh phòng thủ tốt**. Nó có thể phản ánh một policy quá rộng, một bug mapping tenant hoặc một bot bị chặn. Số `DENY` bằng 0 **không tự chứng minh an toàn**: PEP có thể đang bị bypass, log collector bị mất dữ liệu hoặc tất cả request đều `PERMIT` sai.

**Không dùng số lượng denied requests làm chỉ số bảo mật độc lập.** Kết hợp với **positive authorization tests, coverage của PEP, tỷ lệ false-positive, quyền DB/storage thực tế, user journeys và các điều kiện của threat model**.

## 3. Các lớp ra quyết định và điểm quan sát

```mermaid
flowchart TD
    CLIENT["User / automation"] --> EDGE["CDN/WAF/TLS gateway"]
    EDGE --> AUTHN["API: authentication verifier"]
    AUTHN --> PEP["Domain API: PEP"]
    PEP --> PDP["PDP: action/resource/context policy"]
    PDP --> PIP["PIP: verified identity + resource attributes"]
    PEP --> DOMAIN["Domain service / conditional effects"]
    DOMAIN --> DB[("Tenant-scoped DB")]
    DOMAIN --> JOB["Trusted job registry / queue"]
    JOB --> WORKER["Worker PEP + scoped workload identity"]
    EDGE -.-> EVENTS["Typed denial events + correlation"]
    AUTHN -.-> EVENTS
    PEP -.-> EVENTS
    PDP -.-> EVENTS
    WORKER -.-> EVENTS
    EVENTS --> PIPE["Authenticated collector + schema validation"]
    PIPE --> OBS[("Restricted metrics / security audit / alerts")]
```

### Điểm ra quyết định không giống điểm trả response

Một gateway có thể chặn vì WAF mà application **không hề nhận request**. API có thể trả `403` sau khi domain PEP từ chối; PDP là nơi tính policy, còn PEP chịu trách nhiệm thực thi. Worker có thể từ chối **sau khi API đã trả `202 Accepted`**, nên chỉ thống kê mã HTTP ở gateway sẽ bỏ sót denial bất đồng bộ.

### Inventory các entry points

| Entry point | Đường denial | Nơi quan sát | Nếu chỉ nhìn HTTP |
| --- | --- | --- | --- |
| Public API | Edge/WAF, authn, rate limit | Gateway + app | Không biết resource/action/policy thực |
| Private REST/RPC | Authentication/authorization PEP | PEP + PDP decision reference | Nhầm `403` giữa thiếu role và sai tenant |
| GraphQL | Root operation và field/object resolver | Resolver/service PEP | Root HTTP có thể vẫn `200` kèm field error |
| Async worker | Job scope, grant expiry, state | Worker PEP + job registry | API `202` không phản ánh Deny sau đó |
| Object storage | Bucket policy, signed URL, key access | Storage access/audit + issuer | Không có application HTTP log khi truy cập trực tiếp |
| Database | Row-level security, DB grants | DB audit/config/traces phù hợp | Không nhìn thấy đường SQL direct |
| Admin/control plane | IAM, policy editor, config change | Control-plane audit | Không nằm trong application log |

**Không tự khẳng định có quan sát phủ toàn bộ hệ thống** khi chỉ có middleware log API. Thiết kế inventory cần ghi **mỗi enforcement point, event schema, sink, owner và lỗ hổng coverage**.

## 4. Threat model: ai tạo denial và ai có thể lợi dụng telemetry?

| Actor | Khả năng trong threat model | Mục tiêu/tác động |
| --- | --- | --- |
| **User chưa xác thực** | Gửi malformed token, request tới public endpoints, nhiều URL | Thử credential, gây `401/429`, dò endpoint |
| **User đã đăng nhập** | Đổi object ID, action, tenant header do mình điều khiển | BOLA/IDOR probing, tìm quyền bất thường |
| **Tenant ác ý** | Tạo tải hợp lệ hoặc nhiều request bị Deny | Làm nhiễu alerts, gây logging DoS, quota starvation |
| **Compromised service** | Dùng workload identity với phạm vi thực tế | Dò quyền service-to-service, giả nguồn event |
| **Developer/support** | Xem dashboards/traces/logs theo quyền cấp | Lộ identity/resource hoặc thông tin tenant qua reason |
| **Policy/config administrator** | Sửa PDP, PIP mappings, rule và collection | Nới quyền, tắt logging hoặc gây false Deny hàng loạt |
| **Collector/log pipeline bị chiếm** | Drop/forge events, thay sink, sửa metrics | Che dấu tấn công, tạo false alarms hoặc exfiltration |
| **Sự cố IdP/PDP/DB** | Timeout, stale memberships, missing data | Deny người hợp lệ hoặc fail-open nguy hiểm |

### STRIDE cho security observability

| Nhóm | Câu hỏi review |
| --- | --- |
| **Spoofing** | User có thể giả actor/tenant bằng header hoặc request ID trong event không? |
| **Tampering** | Attacker có thể sửa/drop denial event, đổi reason, policy version hoặc config collector? |
| **Repudiation** | Có bằng chứng về principal, point ra quyết định, time và action đủ đáng tin? |
| **Information disclosure** | Event reason/resourceRef có tiết lộ object existence, identity hoặc dữ liệu tenant? |
| **Denial of service** | Request flood có làm đầy audit sink, khiến API phụ thuộc logging bị nghẽn? |
| **Elevation of privilege** | Chế độ incident/debug hoặc policy failure có mở rộng quyền do cố tránh Deny? |

### Không dùng denial telemetry làm quyền kiểm soát thay thế

Việc cảnh báo khi một người liên tục thử ID không thay được **object-level authorization**. Ngay cả khi attacker bị alert/ban, một request trước đó vẫn có thể bị xử lý trái quyền nếu PEP lỗi. Mọi business action phải có **preventive enforcement** tại điểm phù hợp; denied-request observability chỉ bổ sung nhận biết và đánh giá.

## 5. Security invariants cần bảo vệ

> **DR-01 — Denial có nguồn:** Sự kiện phải xác định được layer/PEP/PDP/control thực sự ra quyết định, không chỉ HTTP status ở layer cuối.

> **DR-02 — Trusted attribution:** Principal/tenant/workload được lấy từ verified identity hoặc ghi là unknown/unverified; không dùng client claims làm nguồn kiểm toán.

> **DR-03 — No forbidden effects:** Request bị Deny không tạo side effect đặc quyền đã bị từ chối, gồm DB mutation, job, payment, file/public export hoặc webhook.

> **DR-04 — Distinct outcomes:** `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, authn failure, quota rejection và infrastructure error được phân biệt trong schema/analysis.

> **DR-05 — Privacy-preserving evidence:** Không log token, password, full request, document body hoặc raw PII chỉ vì denial; internal reason cũng được phân quyền.

> **DR-06 — Cross-tenant isolation:** Tìm kiếm/metric/alert/export denial không tiết lộ resource hoặc actor tenant khác ngoài policy.

> **DR-07 — Coverage:** Những enforcement points quan trọng (API, GraphQL, worker, download, DB/storage/control plane) có quan sát hoặc ghi rõ chỗ không thể quan sát và compensating control.

> **DR-08 — Correlation without impersonation:** Request/trace/job/decision IDs có nguồn xác minh, giới hạn độ dài; không tin ID do client tự chọn như bằng chứng quyền.

> **DR-09 — Alert quality:** Chỉ số/alerts phân biệt attack, policy regression, quota false positive và dependency failure; không kết luận chỉ theo số lượng `403`.

> **DR-10 — Availability under flood:** Telemetry và collector có bounded cost, retention, backpressure; không tạo logging DoS do request bị từ chối nhiều.

> **DR-11 — Audit integrity:** Denial evidence cần cho điều tra chống sửa/xóa theo threat model, có provenance/version và access audit.

> **DR-12 — Fail secure:** PDP/PIP/logging lỗi không thành Permit hoặc ghi raw secret vào fallback; action nhạy cảm theo audit durability contract.

> **DR-13 — Policy-aware baselines:** Thay đổi policy, membership, rollout hay tenant mix được so sánh với baseline và positive-control tests, tránh cảnh báo nhầm.

> **DR-14 — Lifecycle:** Denial events được lưu đúng classification/purpose/retention/legal hold; export/backup của log cũng được bảo vệ.

> **DR-15 — Controlled response:** Alert không tự trigger khóa tài khoản, tăng quyền hoặc chặn tenant hàng loạt nếu thiếu độ tin cậy và quy trình đánh giá phù hợp.

> **DR-16 — Explainability with limits:** On-call có thể điều tra theo reason code và correlation được duyệt, trong khi response client không tiết lộ thông tin giúp enumeration.

Gắn mỗi bất biến với **control owner, evidence cần thu, mức quan sát và test**. Ví dụ DR-03 cần kiểm tra database/queue/file sau `403`, không chỉ nhìn response; DR-07 cần đối chiếu route inventory và non-bypassability tests, không suy từ dashboard có nhiều event.

## 6. Phân loại quyết định nội bộ và response cho client

Để phân tích denial chính xác, cần tách **outcome của authorization engine** khỏi **cách giao thức phản hồi**:

| Authorization outcome | Ngữ nghĩa | Hành vi enforcement | Telemetry mong muốn |
| --- | --- | --- | --- |
| `PERMIT` | Chính sách chứng minh action hợp lệ với context hiện có | Tiếp tục trong scope, còn cần kiểm tra state/transaction | Có thể ghi audit Permit cho action nhạy cảm |
| `DENY` | Một rule hoặc kết quả tổng hợp quyết định không cho phép | Không thực thi action | `decision=DENY`, reason code, policy version |
| `INDETERMINATE` | Không thể kết luận do thiếu attribute/lỗi engine/dependency | Không cho action nhạy cảm nếu thiếu bằng chứng, xử lý fail secure | `decision=INDETERMINATE`, dependency/condition |
| `NOT_APPLICABLE` | Không rule phù hợp hoặc policy không áp dụng | Xử lý theo combining/default-deny contract, không auto Permit | `decision=NOT_APPLICABLE`, default policy outcome |
| `CHALLENGE` | Cần thêm bằng chứng xác thực hoặc step-up | Yêu cầu login/MFA, không hoàn thành action trước khi đủ | `outcome=CHALLENGE`, assurance requirement |
| `THROTTLED` | Capacity/quota không cho nhận yêu cầu hiện tại | `429/503` theo contract, không tạo job trái quota | `decision=THROTTLED`, quota key type và limit class |

**Ví dụ 1:** Client không có token gọi API riêng tư. Authn gateway trả `401`. Đừng ghi `PDP_DENY` nếu thực tế request chưa tới PDP; event là `authentication.rejected` ở gateway.

**Ví dụ 2:** Token hợp lệ, đúng role nhưng user A truy cập document B. Domain PEP lấy resource tenant từ DB rồi nhận `DENY`; có thể trả `403` hoặc `404` để không tiết lộ resource existence, tùy contract. Event nội bộ ghi `TENANT_SCOPE_MISMATCH` chỉ vào sink được bảo vệ, client nhận thông điệp chung.

**Ví dụ 3:** PIP lookup membership timeout. PDP trả `INDETERMINATE`, action bị hold/reject. Không cộng nó vào nhóm “user cố truy cập trái quyền” vì nguyên nhân có thể là sự cố hạ tầng. Nếu client nhận `503`, hệ thống vẫn cần event `authorization.indeterminate`.

**Ví dụ 4:** User gọi `GET /orders/42` khi đơn chưa tồn tại. Đây là `RESOURCE_NOT_FOUND`, không tự là attack. Nếu thiết kế intentionally cloak unauthorized object bằng `404`, telemetry phân biệt nội bộ **có truy cập trái quyền** với **không tồn tại**, nhưng không rò sự phân biệt đó qua response/time/error cho caller.

### Không “mọi 4xx đều là attack”

Một password reset token hết hạn, frontend bug gửi thiếu permission, client retry quá nhanh hoặc người dùng vừa bị gỡ membership đều có thể tạo lượng lớn `401/403/429`. Ngược lại, một bot dò tài nguyên có thể cố tình phân tán request khiến tổng `403` thấp. Detection cần **ngữ cảnh, chuẩn so sánh và nhiều tín hiệu**.

## 7. Thiết kế event schema cho denied request

Chọn **structured event** với schema có version, field allowlist và quyền xem theo classification. Một event đủ tốt cho phân tích mà không ghi raw request:

```json
{
  "schemaVersion": 2,
  "eventType": "security.authorization.decision",
  "occurredAt": "2026-12-03T03:22:10.123Z",
  "receivedAt": "2026-12-03T03:22:10.154Z",
  "service": "document-api",
  "environment": "production",
  "enforcementPoint": "document-read-domain-pep",
  "decisionSource": "document-access-policy",
  "decisionId": "dec-opaque-971",
  "requestId": "req-server-opaque-103",
  "traceId": "trace-safe-opaque-18",
  "verifiedPrincipalRef": "subject-opaque-A7",
  "verifiedTenantRef": "tenant-opaque-A",
  "resourceType": "document",
  "resourceRef": "doc-opaque-731",
  "resourceTenantRef": "tenant-opaque-B",
  "action": "document.read",
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "policyId": "document-access",
  "policyVersion": "policy-v42",
  "httpStatus": 404,
  "elapsedMs": 12
}
```

Trong hệ thống thật, `resourceTenantRef` và các opaque references vẫn có thể **tiết lộ quan hệ khách hàng**. Quyền đọc trường nhạy cảm cần giới hạn; có thể chỉ ghi `crossTenant=true` ở operational index và giữ reference đầy đủ trong security audit riêng. Giá trị minh họa **không bắt buộc mọi request phải có principal đã xác minh**: authn failure nên có `principalState=UNVERIFIED` và bỏ field principal thay vì tự dựng danh tính từ input.

### Các field thiết yếu

| Nhóm | Field | Nguồn tin cậy | Ghi chú |
| --- | --- | --- | --- |
| **Event identity** | `eventId`, `schemaVersion`, `eventType`, `occurredAt` | SDK/logger + trusted clock | Phục vụ dedupe và phân biệt event version |
| **Location** | `service`, `environment`, `enforcementPoint` | Workload identity / trusted deployment | Không lấy tên service từ client header |
| **Request** | `requestId`, `traceId`, `jobId` | Trusted ingress/job registry | Validate khi nhận trace context từ ngoài |
| **Actor** | `principalState`, `verifiedPrincipalRef`, `workloadRef` | Authn verifier/IdP | Không ghi raw JWT hoặc username tự khai |
| **Scope** | `verifiedTenantRef`, `resourceType`, `resourceRef` | Verified membership + trusted resource registry | Có thể mask/omit theo classification |
| **Operation** | `action`, `routeTemplate`, `method` | API/domain registry | Route template thay full URL |
| **Policy** | `decision`, `reasonCode`, `policyId`, `policyVersion` | PDP/PEP approved policy | Reason code enum, không raw exception |
| **Response** | `httpStatus`, `edgeRuleId`, `rateLimitClass` | Response/edge after enforcement | Có thể khác decision nội bộ |
| **Timing** | `elapsedMs`, `receivedAt`, `dependencyState` | Trusted clock/telemetry | Dùng cho outages/latency |

Không bắt buộc nhồi tất cả vào một event. **Authn denial** thường không có resource verified; **edge WAF block** không có principal đã xác minh; **worker denial** có job/workload thay vì HTTP status. Nên định nghĩa **họ schema riêng** có trường chung thay vì ép cùng một event payload chứa hàng chục `null`.

### Trường cấm mặc định

`authorizationHeader`, `cookie`, `password`, `rawJwt`, `rawRequestBody`, `fullUrl`, `documentBody`, `queryWithPII`, `providerRawError`, `dbCredentials` và signed bearer URLs không nên có trong security denial event. Nếu cần điều tra chi tiết khác, tạo **purpose-bound access-controlled evidence workflow** riêng.

## 8. Source of truth cho principal, tenant, action và resource

Một denial event có thể hợp lệ về JSON nhưng **sai sự thật** nếu dựa vào attacker-controlled input.

### Actor chưa xác thực

Khi token sai chữ ký hoặc đã hết hạn, không log `principalId` từ decoded payload như danh tính xác minh. Có thể ghi:

```json
{
  "eventType": "security.authentication.rejected",
  "principalState": "UNVERIFIED",
  "reasonCode": "INVALID_TOKEN",
  "routeTemplate": "/api/orders/:id",
  "requestId": "req-server-opaque-22"
}
```

Nếu có `subjectHint` từ token chưa xác minh phục vụ detection, phải **gắn nhãn untrusted và bảo vệ riêng**, không dùng để khóa tài khoản hoặc kết luận actor đã thực hiện hành vi. Nhiều hệ thống không cần lưu hint này.

### Actor đã xác thực

Principal và session assurance đến từ **token/session validation**, còn tenant membership/phạm vi role phải đến từ nguồn thẩm quyền theo contract. User có thể là manager ở tenant A nhưng viewer ở tenant B; event không nên chỉ ghi `role=manager` mà mất scope tenant.

### Resource đáng tin

Resource ownership, classification, project hoặc tenant scope nên lấy từ **database/resource registry** hoặc một nguồn trusted phù hợp. Trường `resourceTenantRef` từ request body có thể do attacker tự đặt để cố kích hoạt alert nhầm sang tenant khác.

### Operation và policy

Action `invoice.approve` cần lấy từ route/domain handler thực sự được yêu cầu, không phải string do caller gửi để tự tạo permission. Policy ID/version đến từ PDP/approved policy registry. Nếu PEP áp default deny vì `NOT_APPLICABLE`, telemetry phải phân biệt `DEFAULT_DENY` với một explicit deny rule.

### Giảm dữ liệu nhưng vẫn hữu ích

Thay vì log raw email hoặc document name, có thể dùng **opaque audit refs** do backend cấp, `resourceType`, `isCrossTenant`, `principalState`, `reasonCode` và `policyVersion`. Khi security investigator cần biết resource thật, dùng mapping trong vùng phân quyền riêng và ghi audit truy vấn.

## 9. Reason codes: diễn giải được nhưng không lộ chính sách nội bộ

Một thông điệp `Forbidden` chung không đủ giúp on-call xác định lỗi. Ngược lại, error client như “document 731 thuộc tenant B và bạn không có role finance-admin” có thể giúp attacker enumeration và lộ quan hệ tenant.

### Reason taxonomy mẫu

| Nhóm | Internal reason code | Cách diễn giải cho monitoring |
| --- | --- | --- |
| Authentication | `MISSING_CREDENTIAL`, `INVALID_SIGNATURE`, `SESSION_EXPIRED` | Phân biệt bot traffic, hết phiên và verifier issue |
| Authentication assurance | `STEP_UP_REQUIRED`, `MFA_NOT_SATISFIED` | Người dùng cần thêm bằng chứng, không tự là attack |
| Authorization | `ACTION_NOT_GRANTED`, `TENANT_SCOPE_MISMATCH`, `RESOURCE_POLICY_DENY` | Thiếu permission, boundary hoặc explicit deny |
| Business constraint | `INVALID_RESOURCE_STATE`, `SO_DUTIES_CONFLICT` | Policy/transaction conditions không thỏa |
| Rate/admission | `TENANT_QUOTA_EXCEEDED`, `SOURCE_RATE_LIMIT`, `CAPACITY_REJECTED` | Overload/abuse/false positives |
| Edge | `WAF_RULE_BLOCK`, `NETWORK_POLICY_REJECTED` | Một lớp ở rìa chặn trước application |
| Unknown/failed | `PDP_TIMEOUT`, `ATTRIBUTE_MISSING`, `POLICY_VERSION_UNAVAILABLE` | Không thể kết luận authorization; tránh nhầm thành malicious access |
| Unmatched policy | `DEFAULT_DENY_NO_APPLICABLE_RULE` | Policy coverage/deployment cần review |

**Nên dùng các enum ổn định**, có document nội bộ để liên kết với owner, response mapping, severity và khả năng lưu. Không đưa nguyên `error.message` hoặc exception stack vào `reasonCode`; một dependency có thể nhét PII/secret vào message.

### Tách reason công khai và riêng tư

```text
Client:
  404 Not Found
  message = "Resource unavailable"
  requestId = "req-server-opaque-103"

Restricted security event:
  action = document.read
  decision = DENY
  reasonCode = TENANT_SCOPE_MISMATCH
  policyVersion = policy-v42
```

Không nhất thiết luôn trả `404`; chọn response mapping dựa trên threat model và API contract. Khi dùng cloaking, cần kiểm thử **timing, response shape, cache behavior và search metadata** để việc che giấu không chỉ đúng ở status.

## 10. Correlation: request → decision → side effects → audit

Một request có thể qua gateway, identity middleware, domain PEP, PDP, database, queue và worker. Để điều tra, cần liên kết các sự kiện mà **không chuyển quyền sang một trace ID hoặc tin correlation do attacker tạo**.

```mermaid
sequenceDiagram
    actor U as User
    participant G as Gateway
    participant A as API/PEP
    participant P as PDP/PIP
    participant J as Job registry
    participant W as Worker PEP
    participant O as Observability sink
    U->>G: Request + external headers
    G->>G: Validate token/correlation; issue trusted requestId
    G->>A: Verified/normalized context
    A->>P: Authorize principal/action/resource
    P-->>A: Decision + policy version + decisionId
    A->>O: Domain decision event (safe fields)
    alt Deny or Indeterminate
        A-->>U: Rejected response
        A->>O: Result + no-effect evidence
    else Permit
        A->>J: Create scoped job if business permits
        J->>W: Job ID
        W->>P: Recheck/verify scoped grant
        W->>O: Worker decision event
    end
```

### Nguyên tắc của correlation IDs

- **Server-generated hoặc server-validated**: request ID và trace context từ ngoài phải qua validation về format/size và trust.
- **Không phải credential**: biết `requestId` không cho quyền đọc logs hay lấy dữ liệu.
- **Giới hạn cardinality/độ dài**: không ghi arbitrary user strings làm metric labels.
- **Phân biệt nguồn**: `ingressRequestId`, `pdpDecisionId`, `jobId`, `eventId` có vai trò khác nhau.
- **Chống replay/deduplication**: một request có thể retry hoặc sinh nhiều denial events; eventId phục vụ dedup, không đồng nghĩa business idempotency.
- **Không dựa vào clock tuyệt đối**: event time có thể lệch; dùng `occurredAt` + `ingestedAt`, sequence và correlation khi cần phân tích.

**Một `traceId` trùng nhau không chứng minh hai sự kiện có cùng principal hoặc cùng quyền.** Khi worker xử lý message delayed/replayed, phải xác minh job registry và action scope, không dùng `traceId` làm authorization.

## 11. Ví dụ TypeScript: ghi event từ kết quả PEP thực tế

Ví dụ sau chỉ minh họa **hợp đồng thiết kế**. `VerifiedSession`, `ResourceRepository`, `PolicyDecisionService` và `AuditSink` cần implementation riêng; không được biến type compile-time thành bằng chứng runtime.

```ts
type DecisionKind =
  | "PERMIT"
  | "DENY"
  | "INDETERMINATE"
  | "NOT_APPLICABLE";

type VerifiedSession = Readonly<{
  principalId: string;
  auditRef: string;
  tenantId: string;
  tenantAuditRef: string;
  assurance: "STANDARD" | "STRONG";
}>;

type TrustedDocument = Readonly<{
  id: string;
  auditRef: string;
  tenantId: string;
  resourceTenantAuditRef: string;
  classification: "INTERNAL" | "RESTRICTED";
  version: number;
}>;

type PolicyDecision = Readonly<{
  kind: DecisionKind;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
  decisionId: string;
}>;

type DenialEvent = Readonly<{
  schemaVersion: 2;
  eventType: "security.authorization.decision";
  service: "document-api";
  enforcementPoint: "document-read-domain-pep";
  requestId: string;
  verifiedPrincipalRef: string;
  verifiedTenantRef: string;
  resourceType: "document";
  resourceRef: string;
  action: "document.read";
  decision: "DENY" | "INDETERMINATE" | "NOT_APPLICABLE";
  reasonCode: string;
  decisionId: string;
  policyVersion: string;
}>;

function buildDenialEvent(input: {
  session: VerifiedSession;
  document: TrustedDocument;
  decision: PolicyDecision;
  requestId: string;
}): DenialEvent | undefined {
  if (input.decision.kind === "PERMIT") return undefined;
  return {
    schemaVersion: 2,
    eventType: "security.authorization.decision",
    service: "document-api",
    enforcementPoint: "document-read-domain-pep",
    requestId: input.requestId,
    verifiedPrincipalRef: input.session.auditRef,
    verifiedTenantRef: input.session.tenantAuditRef,
    resourceType: "document",
    resourceRef: input.document.auditRef,
    action: "document.read",
    decision: input.decision.kind,
    reasonCode: input.decision.reasonCode,
    decisionId: input.decision.decisionId,
    policyVersion: input.decision.policyVersion
  };
}
```

### Luồng sử dụng ở domain boundary

```ts
async function readDocument(
  session: VerifiedSession,
  documentId: string,
  trustedRequestId: string
): Promise<ReadResult> {
  const document = await documents.findForAuthorization(documentId);
  if (!document) {
    await securityEvents.emitSafe({
      eventType: "resource.lookup.not_found",
      requestId: trustedRequestId,
      actorRef: session.auditRef,
      resourceType: "document"
    });
    return { kind: "NOT_FOUND" };
  }

  const decision = await policy.evaluate({
    verifiedSubject: session,
    action: "document.read",
    trustedResource: document,
    environment: { assurance: session.assurance }
  });

  if (decision.kind !== "PERMIT") {
    const event = buildDenialEvent({
      session, document, decision, requestId: trustedRequestId
    });
    if (event) await securityEvents.emitSafe(event);
    return { kind: "NOT_AVAILABLE" };
  }

  // Cần data access và output filtering đúng scope, không chỉ PEP ở trên.
  return documents.readAuthorizedProjection(session, document);
}
```

**Không copy làm production code nguyên trạng.** Để fail secure khi `policy.evaluate` throw/timeout, phải có error boundary ghi safe `INDETERMINATE` và **không đọc tài liệu**; ví dụ chỉ trình bày nhánh engine trả một decision. `findForAuthorization` có thể cần tenant-scoped lookup để không tạo oracle về sự tồn tại của object. `emitSafe` cũng cần **durability/failure policy** riêng: khi audit bắt buộc, không đơn giản tiếp tục mà bỏ event; khi log không bắt buộc, có thể dùng buffer có giới hạn. Kết quả client `NOT_AVAILABLE` phải map theo API contract, không tự thông báo reason tenant mismatch.

### Design review cho event builder

Một `reasonCode` là `string` tự do có thể chứa token/PII từ `error.message`. Trong production nên dùng **union/enum với danh sách được duyệt** và runtime validation. Tương tự, `auditRef` phải là một reference phù hợp cho log, không phải email hoặc document title. Các test sau này cần chứng minh không có side effect trái quyền **kể cả khi event sink lỗi**.

## 12. Authentication denials: session expiry, credential abuse và lỗi xác minh

`401` tăng mạnh có thể do **login flow thay đổi, token hết hạn đồng loạt, JWKS/issuer lỗi, clock skew, frontend không refresh token**, hoặc do automated credential attempts. Không đưa tất cả vào một alarm “brute-force”.

### Tín hiệu hữu ích

| Tín hiệu | Nguồn | Cách đọc thận trọng |
| --- | --- | --- |
| `MISSING_CREDENTIAL` trên private endpoint | Gateway/authn | Có thể do bot, sai client config hoặc user chưa login |
| `INVALID_SIGNATURE` | JWT verifier | Token giả hoặc cấu hình issuer/key không đồng bộ |
| `EXPIRED_SESSION` | Authn/session | Có thể bùng lên sau rollout, không tự là tấn công |
| `UNKNOWN_ISSUER/AUDIENCE` | Token verifier | Misconfiguration hoặc token từ môi trường khác |
| `MFA_STEP_UP_REQUIRED` | Authn/authorization | Một challenge hợp lệ, không mặc định là malicious Deny |
| `ACCOUNT_DISABLED` | Trusted identity store | Có thể là offboarding hoặc hành vi cố dùng account đã thu hồi |
| `IDP_TIMEOUT` | Identity dependency | Availability problem, không phải user thiếu quyền |

### Tránh tạo account enumeration

Không trả cho client hoặc ghi vào log support rộng những chi tiết như **“tài khoản email X tồn tại nhưng password sai”** nếu threat model yêu cầu chống enumeration. Trong security audit Restricted có thể cần reason đặc thù để incident responder phân tích, nhưng schema phải có privacy classification và người xem đủ quyền.

### Tự động khóa tài khoản cũng có thể bị lợi dụng

Attacker có thể tạo nhiều login failures tới một account nạn nhân để kích hoạt lockout. Nếu alert system tự disable account sau N denied requests mà không xét xác thực/độ tin cậy, hệ thống có thể bị dùng để **tấn công availability**. Xem xét progressive throttling, anomaly scoring, step-up và review trong phạm vi thích hợp; test người dùng hợp lệ trong NAT dùng chung.

## 13. Authorization denials: object, field, tenant, state và SoD

Authorization Deny nên phân loại **theo action/resource và nguyên nhân**, không chỉ role:

- **Action không được cấp:** user được xem hóa đơn nhưng không có `invoice.approve`.
- **Tenant mismatch:** principal hợp lệ ở A, resource thuộc B.
- **Object relationship:** user cùng tenant nhưng không phải project member hoặc owner theo policy.
- **Field classification:** được xem summary nhưng không được xem bank details.
- **Resource state:** invoice đã `PAID`, không thể approve lần nữa.
- **Separation of duties:** creator không tự phê duyệt giao dịch của chính họ.
- **Step-up assurance:** user chưa xác thực mạnh cho action rủi ro cao.
- **Explicit deny:** legal hold hoặc policy bảo vệ khác thắng Permit tổng quát.
- **Missing essential attributes:** không kết luận quyền; ghi `INDETERMINATE`, không âm thầm Permit.

### Phân tích theo cặp action và resource class

`GET /documents/:id` có thể trả cùng một mã 403 cho nhiều tài liệu. Dashboard nên nhóm theo `action=document.read`, `resourceType=document`, `policyVersion`, `reasonCode` và `tenantScope` phù hợp. Không tạo metric label cho từng `documentId`, tránh **cardinality explosion và lộ metadata**.

### Với field-level denial

GraphQL resolver có thể trả `data` một phần và `errors` chứa field denied, trong khi HTTP status là `200`. Nếu chỉ lọc status 403, các denial này mất khỏi dashboard. Cần telemetry từ **resolver/domain PEP**, nhưng không ghi toàn bộ GraphQL query variables nếu chúng có PII.

### Cross-tenant denial cần ít dữ liệu

Để phát hiện xu hướng truy cập sai tenant, metric `cross_tenant_denial_total` có thể chỉ cần action, service, region và policy version. Nếu cần điều tra một actor hoặc tenant thật, dùng security audit với opaque references và quyền đọc hẹp. Không ghi thẳng tenant B vào event gửi tới support của tenant A.

## 14. Edge, WAF và rate-limit denials: đừng đánh đồng với PDP

WAF và rate limiter có thể từ chối request trước khi service xác thực. Chúng thường quan sát **network/source** thay vì user verified, nên có độ chắc chắn khác.

### WAF/network blocks

Event nên có `edgeRuleId`, `ruleVersion`, `routeClass`, `action=BLOCK/CHALLENGE`, `sourceZone` hoặc thông tin network được phép lưu. Nếu WAF rule bị lỗi, một lượng lớn user hợp lệ có thể bị chặn. **Số block tăng** cần đối chiếu với **business journey success, challenge solve rate, false-positive reports và rule rollout**.

### Rate limits

```text
throttle.signal:
  enforcementPoint: api-admission
  quotaKeyType: verified-tenant-and-action
  actionClass: report.export
  decision: THROTTLED
  budgetProfile: bulk-low-priority
  reasonCode: TENANT_QUOTA_EXCEEDED
```

Không đưa raw key hoặc IP vào metric labels mặc định. `quotaKeyType` mô tả cách quota áp dụng; việc lưu principal/IP cụ thể nếu cần phục vụ abuse investigation phải qua security audit được bảo vệ.

### Anti-pattern: lấy tenant từ header để đặt quota và ghi log

Nếu attacker gửi `X-Tenant-ID=B` rồi hệ thống trừ quota B và tạo alarm cho B, denial telemetry trở thành **công cụ gây rối hoặc gán sai trách nhiệm**. Quota cần dựa trên verified principal/tenant membership và resource scope, hoặc network-level signals được gắn nhãn mức tin cậy phù hợp ở edge.

### `429` cũng cần positive control

Khi quá tải, hệ thống có thể chặn một tỷ lệ request để bảo vệ capacity. Nhưng nếu `429` tăng trên endpoint đăng nhập trong khi request hợp lệ bị từ chối do NAT, đó có thể là **availability/security regression**. Theo dõi `rate-limited legitimate journey` hoặc chỉ số false-positive có nguồn thích hợp, không coi mọi throttle là thành công.

## 15. Async denials và yêu cầu “không có side effect trái quyền”

Trong hệ thống event-driven, API có thể đã trả `202 Accepted` rồi worker mới phát hiện thiếu grant, membership đã bị thu hồi hoặc resource đã thay trạng thái. Đó vẫn là **denied action**, không hiển thị ở HTTP status của request ban đầu.

### Flow minh họa

```mermaid
flowchart TD
    API["API: verified request + initial authorization"] --> JOB[("Trusted job registry")]
    JOB --> Q["Queue message: job ID"]
    Q --> W["Worker PEP: recheck or scoped grant verification"]
    W --> D{"Current decision?"}
    D -->|"PERMIT + state valid"| EFFECT["Conditional side effect + audit"]
    D -->|"DENY"| REJ["Rejected job + safe denial event"]
    D -->|"INDETERMINATE"| HOLD["Hold/retry by policy + operational event"]
    REJ --> AUDIT[("Security event / status")]
    HOLD --> AUDIT
    EFFECT --> AUDIT
```

### Ba kết quả khác nhau

1. **Deny thật:** job thuộc tenant khác, grant không đúng action, user mất permission hoặc resource bị legal hold. Worker không thực thi.
2. **Indeterminate:** PIP timeout, policy version unavailable. Worker không thực thi action nhạy cảm nhưng có thể giữ/retry theo giới hạn và deadline.
3. **Stale business request:** authorization ban đầu hợp lệ nhưng trạng thái resource thay đổi. Worker có thể từ chối theo state/version, không nhất thiết là security attack.

### Hệ thống phải quan sát đúng thời điểm

Event có thể ghi `requestAcceptedAt`, `jobCreatedAt`, `decisionAt`, `jobAge`, `attemptNumber`, `grantVersion` và `policyVersion` theo nhu cầu. Nếu actor mất quyền sau khi tạo job, chính sách phải nói rõ worker **cần recheck hay được dùng grant ngắn hạn còn hợp lệ**; quan sát không thể tự quyết định tính hợp pháp.

### No-side-effect proof

Một unit test cho worker trả `REJECTED` là chưa đủ. Cần kiểm chứng **DB state, payment provider, object storage, outbound email/webhook, downstream messages và job registry** không xuất hiện tác dụng trái quyền. Retry/redelivery không được thực thi lại một job đã bị Deny trừ khi có **quyết định mới đúng scope** theo workflow.

## 16. Metrics: đếm đúng mẫu và tránh cardinality/PII

Metrics thích hợp để nhận biết xu hướng theo **service/action/reason/policy version**, không phải để chứa toàn bộ bằng chứng về một người hoặc resource cụ thể.

### Những thước đo gợi ý

| Tên khái niệm | Mục đích | Lưu ý |
| --- | --- | --- |
| `authn_rejections_total` | Đếm authentication rejected theo reason group | Token invalid và expired session không cùng nguyên nhân |
| `authz_decisions_total` | Đếm Permit/Deny/Indeterminate theo service/action/policy | Có thể có nhiều decision trong một request |
| `edge_blocks_total` | Thống kê WAF/network block/challenge theo rule class | Không biết actor verified khi chặn sớm |
| `admission_rejections_total` | Rate/overload theo action class | Gắn với SLO của legitimate users |
| `policy_evaluation_duration_seconds` | Đo latency PDP/PEP | p95/p99 quan trọng khi policy chậm làm availability giảm |
| `pdp_failures_total` | Timeout, data missing, version unavailable | Không trộn với policy Deny |
| `security_event_ingest_failures_total` | Thấy collector/schema errors | Không có log không có nghĩa không có attack |
| `critical_actions_without_audit_total` | Phát hiện vi phạm audit durability nếu có cơ chế đo | Là tín hiệu khẩn cấp cho action được bảo vệ |
| `denied_job_effect_violations_total` | Phát hiện side effect sau denial trong test/reconcile | Nên mong đợi bằng 0; lỗi có mức nghiêm trọng cao |
| `legitimate_journey_success_ratio` | Đánh giá false-positive authorization/rate changes | Cần định nghĩa eligible traffic rõ |

### Nhãn metric nên có cardinality hữu hạn

```text
# Minh họa dạng metric; ví dụ không phải output vendor thực tế.
authz_decisions_total{
  service="document-api",
  action="document.read",
  decision="DENY",
  reason_group="TENANT_SCOPE",
  policy_version="v42"
} 128
```

Tránh label `userId`, `email`, `documentId`, `fullUrl`, `traceId`, raw IP hoặc tên tenant có độ nhạy/cardi cao. Nếu team muốn per-tenant alert, có thể dùng **bounded tenant tiers/cohorts** cho metrics tổng hợp và một event/audit store phân quyền để drill-down; hoặc dùng metric có nhãn tenant **chỉ sau khi đánh giá cardinality, access, privacy và contract**, không mặc định đúng.

### Nhiều quyết định trên một request

Một request GraphQL có thể đi qua root permission, 20 object resolvers và nhiều field-level checks. Nếu cộng `DENY` events rồi chia cho tổng HTTP requests, tỷ lệ có thể **lớn hơn 100%**. Cần định nghĩa đơn vị:

- **Per-request denial ratio:** bao nhiêu request hợp lệ có ít nhất một denial?
- **Per-policy-evaluation denial ratio:** bao nhiêu lần đánh giá policy trả Deny?
- **Per-user-journey impact:** bao nhiêu người dùng hợp lệ không hoàn tất hành trình?
- **Per-action result:** bao nhiêu `invoice.approve` bị từ chối, tính theo unique business attempt?

Mỗi chỉ số có mục đích khác nhau, nên **không trộn denominator** hoặc so giữa các services khi không cùng cách instrument.

## 17. Dashboard theo nhóm nguyên nhân, không chỉ tổng `403`

Một dashboard hữu ích thường trả lời được bốn nhóm câu hỏi: **chặn gì, ở đâu, vì sao và ảnh hưởng ai**.

### Bố cục đề xuất

| Góc nhìn | Chỉ số / phân loại | Câu hỏi |
| --- | --- | --- |
| **Executive / service health** | Eligible journey success, denied legitimate action, PDP uptime | Có sự cố quyền khiến người dùng hợp lệ không làm việc được? |
| **Authn** | Missing/expired/invalid credential, issuer/verifier failure | Tấn công đăng nhập hay client/IdP regression? |
| **Authz** | Deny theo action/resource class/reason/policy version | Rule nào, tenant scope nào, change nào gây denial tăng? |
| **Edge/admission** | WAF blocks, throttle, rule rollout, challenge success | Rule nào chặn nhiều và có false positive? |
| **Async** | Job `DENY/INDETERMINATE`, age, retry/replay | Có worker từ chối sau API `202` hoặc job bị giữ? |
| **Evidence quality** | Missing required fields, event ingest delay/drop, audit sink availability | Có đủ bằng chứng để điều tra? |
| **Security anomalies** | Cross-tenant attempts, protected admin actions, unusual object patterns | Có dấu hiệu dò quyền hoặc lạm dụng? |

### Drill-down có phân quyền

Dashboard tổng hợp có thể hiển thị `reason_group=TENANT_SCOPE`, `action=document.read` và số lần Deny. Khi người điều tra click vào một request cụ thể, hệ thống dùng **identity/case-based authorization** để truy vấn actorRef, resourceRef và decisionId trong security audit. Người chỉ có quyền vận hành không tự nhận dữ liệu tenant khác chỉ vì xem được chart tổng.

### Cẩn trọng với “Top offending users”

Một bảng “top users with DENY” có thể tiết lộ danh tính, hành vi hoặc gán oan cho người dùng hợp lệ. Ngoài ra, principal của authn failure thường **không verified**. Nên đặt tên phù hợp, ví dụ **“principal có nhiều action bị từ chối (verified)”** và tách nhóm **unverified sources**; các bảng này chỉ ở vùng quyền thích hợp.

## 18. Baseline, seasonality và deployment context

Để phát hiện denial bất thường, cần so sánh với **baseline** thay vì đặt cứng “hơn 100 lần/giờ = tấn công”. Các hệ thống có seasonality, flash sale, giờ làm việc, batch jobs, đổi endpoint và policy rollout.

### Những biến ảnh hưởng mẫu chuẩn

- Thay đổi lưu lượng tổng, client releases và usage patterns.
- Thay đổi số lượng người dùng/tenant hoặc các nhóm role.
- Thay đổi policy version, PIP attribute source, IAM/DB permissions và authentication SDK.
- Token refresh window hoặc phiên hết hạn đồng loạt.
- Thay đổi quota/WAF rule hoặc CDN routing.
- Tăng số field/object được kiểm tra trên một request.
- Sự cố dependency như IdP/PDP timeout, DB stale reads.
- Sự thay đổi schema/collector làm mất hoặc tạo double event.

### Phương pháp đo độ lệch

Có thể bắt đầu với **so sánh tỷ lệ Deny/Permit theo action trên nhiều cửa sổ**, đánh dấu thời điểm deploy, rồi xem **eligible success** và **độ trễ**. Một hệ thống lớn hơn có thể dùng rolling baseline/seasonal model. Không có thuật toán duy nhất đúng cho mọi sản phẩm: **model cần được kiểm thử bằng incident và false positives**, không coi anomaly score là sự thật khách quan.

### Denominator và lựa chọn sample

`denyRatio = denyDecisions / policyEvaluations` chỉ có nghĩa khi **cả tử và mẫu được thu theo cùng cơ chế**. Nếu Deny được log 100% nhưng Permit chỉ sample 1%, tỷ lệ tính từ logs sẽ sai nghiêm trọng. Cần tạo **metrics aggregate tại điểm đánh giá**, hoặc ghi sampling policy và dùng ước lượng có giới hạn nếu phù hợp. Sự kiện audit bắt buộc không được tùy tiện sample để tính toán thuận tiện.

### Chiều thời gian

Nên so **5 phút, 1 giờ và 24 giờ**, hoặc các cửa sổ phù hợp SLO, để thấy spike ngắn và regression kéo dài. Đồng thời ghi **policy rollout markers và config versions** để một đợt Deny tăng sau deploy được gắn với bằng chứng, không vội quy là attacker.

## 19. Detection patterns: từ dấu hiệu tới giả thuyết

Detection rule nên được viết như **giả thuyết cần xác minh**, không phải tuyên bố “đây là malicious actor” dựa trên một dấu hiệu.

| Dấu hiệu | Giả thuyết | Dữ liệu đối chiếu |
| --- | --- | --- |
| Nhiều `TENANT_SCOPE_MISMATCH` trên nhiều resource ID | Dò object trái tenant / client bug | Verified principal, action, tốc độ, target cardinality, client release |
| `ACTION_NOT_GRANTED` tăng sau policy deploy | Policy regression hoặc role mapping thay đổi | Policy diff, PIP version, eligible success, rollback |
| `SESSION_EXPIRED` tăng theo chu kỳ | Refresh token flow lỗi hoặc hết hạn hàng loạt | Issuer, client version, login success, clock skew |
| `INVALID_SIGNATURE` xuất hiện nhiều nguồn | Credential abuse hoặc issuer/key mismatch | Issuer/JWKS deployment, edge signals, token verifier errors |
| `MFA_STEP_UP_REQUIRED` tăng | Action mới yêu cầu strong auth hoặc người dùng thiếu flow | UI completion, policy rollout, user journey |
| `TENANT_QUOTA_EXCEEDED` tăng ở export | Bulk workload/abuse hoặc quota quá thấp | Per-tenant approved workload, queue age, no-side-effects |
| `PDP_TIMEOUT` đồng loạt ở nhiều actions | PDP/PIP/Network outage | Dependency latency/errors, circuit states, policy version |
| Admin action bị Deny lúc ngoài giờ | Attempt trái quy trình hoặc operator dùng sai account | Verified workload/user, change ticket, maintenance window |
| Rate limit `429` tăng cho user chung NAT | False positives | User reports, source mix, device/login success, challenge outcomes |
| `DENY` biến mất bất thường ở một route nhạy cảm | PEP bypass, metrics loss hoặc client ngừng gọi | Synthetic Deny tests, route inventory, collector health |

### Cân nhắc “low and slow”

Attacker có thể rải request thưa, đổi nguồn và action. Chỉ một threshold per-minute có thể bỏ sót. Cân nhắc **distinct target resources, sequence của action, identity/context anomalies và hành trình nghiệp vụ** trong window được phê duyệt. Tuy nhiên, không thu thập raw PII hoặc theo dõi hành vi cá nhân vô hạn chỉ để tăng detection; cần data minimization và giới hạn truy cập.

### Tránh detection thành side channel

Nếu hệ thống phát cảnh báo hoặc thay response khác nhau khi một resource tồn tại, attacker có thể dò tính tồn tại. Incident response, adaptive throttling và policy challenge cần **response behavior được đánh giá** để không tiết lộ tenant/resource metadata qua timing, headers hoặc quota khác biệt.

## 20. Alert engineering: severity, dedup, routing và human review

Một alert có ích phải nêu **điều gì bất thường, ảnh hưởng ai, bằng chứng gì và ai xử lý**. Nếu mỗi `403` tạo một alert, on-call có thể bị ngập cảnh báo và bỏ qua regression thực sự.

### Bảng alert gợi ý

| Tín hiệu | Severity tương đối | Route xử lý | Cần tránh |
| --- | --- | --- | --- |
| `DENY` bình thường trong chính sách | Thông tin / metric | Dashboard định kỳ | Page on-call cho mỗi event |
| SLO hợp lệ giảm sau rollout, `403` tăng | Cao khi ảnh hưởng diện rộng | Service owner + policy owner | Tự gỡ authz để phục hồi |
| `PDP_TIMEOUT` lan rộng, private actions bị hold | Cao theo criticality | Identity/security + platform on-call | Nhầm là attacker, khóa user |
| Cross-tenant probing bất thường | Cần triage theo confidence | Security analyst | Tự kết luận user ác ý từ một event |
| `DENY` rồi có side effect trái quyền | Critical | Security incident + service owner | Chờ đủ số lượng trước khi alert |
| Denial telemetry mất trên route protected | Cao nếu thiếu control evidence | Service/security engineering | Diễn giải 0 Deny thành an toàn |
| `429` tăng nhưng user journeys vẫn khỏe | Review/capacity signal | API/SRE owner | Page security không có bối cảnh |

### Giảm nhiễu có trách nhiệm

- Deduplicate nhiều events thuộc **cùng request/decision/incident window**.
- Nhóm alert theo service/action/reason/policy version, không theo từng raw IP hoặc document ID.
- Dùng rate-limited notification và incident correlation; vẫn giữ sự kiện audit theo yêu cầu.
- Cho phép **silence có thời hạn, owner, lý do và audit**, không tắt source toàn hệ thống.
- Phân biệt **detection confidence** với **severity của tác động**.
- Với quyền nhạy cảm như `admin.policy.change`, một sự kiện có thể đủ nghiêm trọng nếu kèm tác dụng trái quyền.

### Tự động hóa phản ứng phải giới hạn blast radius

Không tự khóa tài khoản hoặc toàn tenant chỉ dựa vào hàng loạt `401/403`, vì attacker có thể tạo Deny để gây DoS cho nạn nhân. Nếu có adaptive blocking, nên có **trusted attribution, nhiều tín hiệu, TTL, exception workflow, audit và kiểm thử false-positive**. Với một số alert, hướng an toàn là **nâng mức challenge/rate limit có kiểm soát** hoặc yêu cầu người vận hành đánh giá trước hành động ảnh hưởng lớn.

## 21. Data minimization: denial event cũng có thể làm rò quyền và danh tính

Security telemetry thường bị xem là dữ liệu kỹ thuật, nhưng một denial event có thể tiết lộ **ai quan tâm tài liệu nào, resource nào tồn tại, ai là thành viên tenant, policy nào bảo vệ action và thời điểm người dùng hoạt động**.

### Rủi ro từ reason code và resource ID

```text
Không nên ghi ở operational log chia sẻ rộng:
  userEmail = user@company.example
  requestedResource = /patients/records/742
  ownerTenantName = Hospital-B
  decision = DENY
  reason = "record is protected by emergency break-glass policy"

Có thể ghi ở operational metrics:
  service = medical-record-api
  action = record.read
  reasonGroup = ACCESS_SCOPE
  decision = DENY
  count += 1

Restricted audit theo case được duyệt:
  verifiedActorRef + opaqueResourceRef + policyVersion + decisionId
```

Tên miền/email trên là ví dụ giả, không đại diện dữ liệu thật. Dù thông tin ở restricted audit, cần **retention, access review và export control** theo classification. Không đưa raw headers/cookies/body vào log khi request bị Deny — attacker có thể chủ động gửi secrets hoặc PII vào input để gây rò log.

### Data classification theo chặng

| Chặng | Nội dung tối thiểu | Kiểm soát |
| --- | --- | --- |
| Application PEP | Action, decision, reason enum, verified refs | Field allowlist, runtime schema validation |
| Gateway/WAF | Rule class, route template, trust level, block outcome | Hạn chế raw IP/header, phù hợp purpose |
| Collector | Envelope, source workload identity, validated event | Authenticated transport, field scrubbing, source attribution |
| Aggregated metrics | Bounded labels, counts/latency | Không lưu raw resource/user IDs |
| Restricted audit | Scoped refs, policy version, decision evidence | IAM, encryption, retention, query audit |
| Alert channel | Summary, severity, owner, link có quyền | Không copy token/PII/tenant resource details |
| Incident export | Field projection theo case/purpose, expiry | Approval, private storage, audit, cleanup |

### Dữ liệu giả danh vẫn có thể là dữ liệu nhạy cảm

`principalRef` và `resourceRef` cho phép liên kết các sự kiện theo thời gian. Nếu mapping tồn tại, chúng có thể định danh người. HMAC/tokenization có thể giảm khả năng dò bằng danh sách ứng viên khi key/map được bảo vệ, nhưng không tự chuyển chúng thành anonymous data. Cân nhắc **pseudonym scope theo tenant/purpose**, thời hạn và trường hợp hợp lệ cần liên kết điều tra.

### User-facing error nên ít thông tin hơn internal decision

Một Deny do tenant mismatch có thể cần reason nội bộ, nhưng client không cần biết tên tenant owner hoặc policy expression. Trả thông tin tối thiểu giúp tránh enumeration; vẫn phải xử lý **cùng lớp response, timing và caching** theo threat model nếu chính sách che giấu tính tồn tại.

## 22. Bảo vệ event pipeline, IAM, log access và retention

Denied-request telemetry là **security data plane** và cũng là **đích tấn công**: kẻ xấu có thể cố làm mất sự kiện, tạo sự kiện giả hoặc lấy dữ liệu người dùng từ audit.

### Phân tách quyền

| Principal | Quyền tối thiểu | Không cấp theo mặc định |
| --- | --- | --- |
| **API/gateway producer** | Gửi event theo source/service đã xác minh | Query/export mọi audit, sửa collector/sink |
| **Collector/ingestion worker** | Validate, route/write vào đúng index | Assume policy-admin, bulk decrypt archive |
| **Service on-call** | Xem aggregate và event thuộc service/ticket/time window | Đọc identity/resource refs mọi tenant |
| **Security investigator** | Query audit Restricted theo case/approval | Unlimited export hoặc tắt audit |
| **Policy owner** | Review/triển khai policy đã duyệt | Sửa security event history |
| **Log pipeline admin** | Cập nhật cấu hình schema/collector có review | Tự cấp dữ liệu plaintext không cần nhiệm vụ |
| **Retention/key custodian** | Lifecycle/keys theo trách nhiệm | Tự search/query toàn bộ sự kiện |
| **Auditor** | Xem audit-of-audit và evidence phù hợp | Sửa/xóa các event cần kiểm chứng |

### Kiểm soát theo đường dữ liệu

1. **Source provenance:** workload identity/chữ ký hoặc cơ chế xác thực nguồn phù hợp; không tin `service` string do user gửi.
2. **Transport:** TLS/mTLS hoặc authenticated channel tới đúng collector; giới hạn endpoint forwarding.
3. **Storage:** private-by-default, encryption at rest, key management và permission boundaries theo environment/tenant/classification.
4. **Query:** ABAC/RBAC theo purpose/service/tenant/time/field; direct API không đi vòng UI filter.
5. **Export:** action riêng, bytes/rows limits, recipient, destination và TTL; tránh signed URL vô thời hạn.
6. **Retention:** operational aggregates có tuổi phù hợp, Restricted audit có lịch/hold riêng; bản archive/backup cũng thuộc scope.
7. **Change management:** schema/alert/sampling/collector/retention/IAM/KMS changes có review, policy diff và audit.
8. **Audit-of-audit:** query/export/config changes của logging được ghi ở trust domain đủ độc lập để actor không tự che hành vi.

### Đừng lưu event trái quyền lâu hơn nhu cầu

Một event bị từ chối có thể vẫn chứa thông tin hành vi nhạy cảm. Retention quá dài không nhất thiết giúp điều tra; hãy dựa trên **mục đích, kịch bản incident, luật/hợp đồng thực tế và khả năng vận hành**. Một số event cần legal hold; một số chỉ dùng aggregate. Chính sách xóa phải tính cả **index, cold archive, DLQ, snapshot và các exports đã tạo**.

## 23. Reliability của observability: mất event, duplicate và clock skew

Nếu collector mất kết nối, denial traffic tăng nhưng dashboard giảm về 0, on-call có thể **tưởng các cuộc tấn công đã dừng**. Vì vậy, phải đo cả **tính đầy đủ tương đối và độ trễ của pipeline**.

### Những lỗi cần nhận diện

| Lỗi | Tác động quan sát | Bảo vệ đề xuất |
| --- | --- | --- |
| **Collector outage** | Events không tới index | Safe bounded buffers, ingest health, alert mất dữ liệu |
| **Schema mismatch** | Unknown fields/event bị drop | Versioned schema, quarantine an toàn, reject counters |
| **Network partition** | Ingest trễ/bất đồng bộ | `occurredAt` vs `receivedAt`, lag metrics |
| **Duplicate delivery** | Deny counts tăng giả | Event ID, dedupe theo window khi phù hợp |
| **Sampling lệch** | Deny/Permit ratio sai | Metrics counters nguồn, sampling contract rõ |
| **Clock skew** | Sai thứ tự, event trước lúc tạo | Monotonic context/sequence và đồng bộ thời gian |
| **Log flooding** | Queue/disk đầy, SIEM cost tăng, mất event quan trọng | Bounded payload, rate/priority, saturation monitoring |
| **Tampered audit** | Đánh tráo/xóa bằng chứng | Protected append-only/tamper-evidence theo threat model |
| **Source not instrumented** | 0 Deny sai | Route inventory, synthetic negative authorization probes |
| **PDP timeout** | Không có decision từ engine | PEP error boundary phát safe `INDETERMINATE` event |

### Phân biệt sự kiện quyết định với sự kiện kết quả

PDP có thể đánh giá một rule và trả `DENY`, nhưng PEP xử lý lỗi khác hoặc thực thi sai. Vì thế, với action nhạy cảm, có thể cần **PDP decision event** và **PEP enforcement outcome** có chung `decisionId`. Điều này giúp phát hiện **enforcement mismatch**. Tuy nhiên, không tự nhân đôi metrics bằng cách coi hai events là hai requests khác nhau.

### Audit durability là quyết định nghiệp vụ

Với một số chức năng public ít rủi ro, debug telemetry mất có thể chấp nhận. Với các thao tác nhạy cảm cần bằng chứng bắt buộc (ví dụ đổi quyền admin), cần **durable audit/outbox/transactional record hoặc hold** theo policy. Đừng cho `logger.emit` thất bại rồi vẫn trả kết quả như đã ghi audit nếu hệ thống cần bằng chứng. Cũng không yêu cầu mọi request public dừng chỉ vì một dashboard lỗi.

### Tránh log raw khi hệ thống lỗi

Một anti-pattern là `if (collectorOffline) dumpFullRequestToStdout()`. Lúc tấn công khiến collector quá tải, cơ chế này có thể phát tán **token, PII, document body** sang node logs. Fallback phải dùng **safe event projection**, bounded buffers và scope rõ, không đổi data classification vì outage.

## 24. Case Study: Denied requests tăng 40 lần sau rollout ở SaaS đa tenant

### 24.1. Bối cảnh

Một SaaS quản lý tài liệu và thanh toán có tenant **Alpha**, **Beta** và **Gamma**, gồm `IdentityAPI`, `DocumentAPI`, `InvoiceAPI`, GraphQL gateway, `ExportWorker`, policy service, resource database và security event collector. Nhóm vận hành có dashboard `HTTP_4XX_TOTAL` và một alert khi `403` tăng quá một ngưỡng cố định.

Một đợt deploy sửa cách gắn role theo tenant và thêm rule `invoice.approve`. Sau đó số `403` tăng khoảng 40 lần trong giả lập của case:

1. **Policy regression:** role `finance-approver` đúng tenant bị mapping sai thành `finance-viewer`.
2. **User abuse:** một principal ở Alpha thử nhiều document IDs thuộc Beta.
3. **PDP instability:** service PIP timeout đôi lúc, nhưng API ghi nhầm mọi `INDETERMINATE` thành `DENY`.
4. **Rate limiting false positives:** nhiều nhân viên Beta dùng chung NAT, bị chặn login bằng limit per IP.
5. **GraphQL denial invisible:** resolver trả field error nhưng HTTP status vẫn `200`.
6. **Async export:** API trả `202` rồi worker phát hiện grant expired, nhưng không có event `worker.authorization.denied`.
7. **Spoofable attribution:** gateway ghi tenant từ `X-Tenant-ID` của client, khiến alert có tenant sai.
8. **Telemetry loss:** collector không nhận kịp events khi error rate tăng; dashboard số lượng bị thấp giả.
9. **Client-facing leakage:** `403` body có text mô tả document owner tenant thực.
10. **Reaction DoS:** hệ thống định tự khóa các tài khoản có nhiều `403`, bất kể lý do lỗi policy.

### 24.2. Phân tích vì sao một dashboard không đủ

Một nhóm chỉ nhìn `403_total` có thể nghĩ tất cả là attack và **khóa cả người dùng hợp lệ**. Một nhóm khác nghĩ chỉ là deploy bug và bỏ qua **cross-tenant enumeration thật**. Việc đồng nhất `INDETERMINATE` với `DENY` còn che khuất outage của PIP. Đếm chỉ HTTP status bỏ qua GraphQL/worker. Attribution tự khai làm alert sai người.

### 24.3. Hành trình mục tiêu và policy

| Hành trình | Điều kiện hợp lệ | Nếu bị từ chối cần quan sát |
| --- | --- | --- |
| Login Beta | Identity verifier hoạt động, credential/session đúng | Authn rejection class, quota, IdP health, false positives |
| Xem tài liệu Alpha | Principal/member và object policy đúng | Tenant/relationship/classification reason, không lộ owner |
| Duyệt invoice Beta | Role/limit/SoD/state/assurance phù hợp | Policy version, verified actor, action, state/assurance reason |
| Tạo export | Grant đúng scope và quota | API admission + job registry, không tạo public file trái quyền |
| Worker hoàn tất export | Grant còn hiệu lực hoặc recheck theo contract | Worker decision/time/attempt, no-side-effect evidence |
| Support truy vấn audit | Case/grant hợp lệ, tenant/time scope | Log-access decision và export audit |

### 24.4. Kiến trúc mục tiêu

```mermaid
flowchart TD
    WEB["Clients / edge traffic"] --> G["Gateway: trusted correlation + WAF/rate events"]
    G --> ID["Identity verifier: authn events"]
    ID --> API["Domain APIs + GraphQL PEP"]
    API --> PDP["PDP/PIP: decision/reason/policy version"]
    API --> J["Trusted job registry"]
    J --> W["Worker PEP: delayed authorization"]
    G -.-> E["Typed safe security events"]
    ID -.-> E
    API -.-> E
    PDP -.-> E
    W -.-> E
    E --> C["Authenticated collector + schema guard"]
    C --> MET[("Low-cardinality metrics")]
    C --> AUD[("Restricted audit / access-controlled query")]
    MET --> DASH["Dashboard: threat/regression/outage views"]
    DASH --> TRIAGE["Human triage + incident runbook"]
    AUD --> TRIAGE
```

### 24.5. Quy trình xử lý tín hiệu tăng

1. **Xác minh telemetry health:** nguồn/gateway/worker có phát events, collector có ingest lag/drop không.
2. **Tách theo origin:** authentication, explicit authz Deny, Indeterminate, WAF/rate, business state.
3. **So theo policy version:** tỷ lệ `ACTION_NOT_GRANTED` tăng tại deployment marker hay trước đó.
4. **Kiểm tra eligible users:** login/checkouts/approvals hợp lệ có giảm success, ảnh hưởng tenant/tier nào.
5. **Điều tra cross-tenant probing riêng:** dùng verified actor + distinct resource patterns ở Restricted audit; không tự gán nhãn thủ phạm từ một `X-Tenant-ID`.
6. **Đối chiếu dependency:** PIP/PDP timeouts, DB replica lag, policy cache/freshness.
7. **Kiểm tra invisible denials:** GraphQL errors, worker status, storage access và legacy routes.
8. **Xử lý false positives:** đánh giá NAT quota, step-up và điều kiện rate limit, không tự mở policy quyền.
9. **Chọn response phù hợp:** rollback policy đã review, sửa PIP mapping, capacity fix, challenge/targeted guard cho abuse, incident khi có side effect.
10. **Sau sự cố:** chạy negative/positive tests, xem log-access audit, cập nhật alert baselines và schema coverage.

### 24.6. Kiểm soát nhằm tránh tái diễn

- Dashboard riêng cho `DENY`, `INDETERMINATE`, `AUTHN_REJECTED`, `THROTTLED` và `EDGE_BLOCK`.
- Policy rollout có decision diff và canary tests cho actor/tenant/resource fixtures.
- Authn/PIP/worker có event schema riêng, không ép chung thành `HTTP_FORBIDDEN`.
- Collector health alert và synthetic denial probe để phát hiện thiếu log.
- No-side-effect regression tests khi PEP từ chối hoặc PDP lỗi.
- Case-based audit/query/export để người điều tra không đọc dữ liệu ngoài scope.
- Cơ chế alert có dedup, human triage và giới hạn automated blocking.

### 24.7. Rủi ro còn lại

Một attacker hoạt động rất thưa hoặc dùng compromised account có thể tạo ít Deny và nhiều Permit hợp lệ. Một privileged actor có thể cố sửa policy hoặc collector để giấu events. Một dashboard tốt không bù được PEP thiếu hoặc DB/storage quyền quá rộng. Vì thế, **theo dõi denied request là một lớp trong defense in depth**, không thay phòng ngừa, kiểm tra quyền hiệu dụng và điều tra các tín hiệu khác.

## 25. Security requirements và điều kiện nghiệm thu

Các yêu cầu sau biến “theo dõi `403`” thành một **security observability contract** có thể kiểm chứng. Không phải service nào cũng phải có mọi field hoặc gửi mọi event đến cùng sink; owner cần chọn scope theo mức rủi ro và mục đích.

| ID | Yêu cầu | Điểm thiết kế/cưỡng chế | Evidence nghiệm thu |
| --- | --- | --- | --- |
| **DR-R01** | Có taxonomy thống nhất cho authn/authz/edge/quota/indeterminate | Event schema + policy docs | Decision matrix và contract tests |
| **DR-R02** | Không suy policy outcome chỉ từ HTTP status | PEP/PDP/edge/worker instrumentation | `200` GraphQL, `202` worker, `404` cloaking tests |
| **DR-R03** | Actor/tenant/resource attribution dựa nguồn verified | Authn boundary/PIP/resource registry | Spoofed-header và cross-tenant tests |
| **DR-R04** | Sự kiện có enforcement point, action, reason, policy version | Typed schema/event builder | Required-field/schema-version tests |
| **DR-R05** | Client error không lộ resource/owner/policy internals | API error mapping | Enumeration/error response tests |
| **DR-R06** | Deny/Indeterminate không tạo side effect trái quyền | PEP/conditional business transaction | DB/queue/file/payment effect tests |
| **DR-R07** | Mọi entry point nhạy cảm có coverage hoặc gap đã review | REST/GraphQL/RPC/worker/DB/storage | Route/decision inventory và probes |
| **DR-R08** | Trace/job/decision correlation không giả danh hoặc rò token | Trusted ingress/job registry | ID validation, replay/correlation tests |
| **DR-R09** | Reason codes là enum đã duyệt, không raw error text | PEP/PDP mapper/log schema | Negative payload/secret tests |
| **DR-R10** | Metrics có đơn vị/denominator và labels hữu hạn | Monitoring design | Ratio/sampling/cardinality tests |
| **DR-R11** | Baseline phân biệt abuse, policy regression, outage | Dashboard/alert rules | Synthetic rollout/fault scenarios |
| **DR-R12** | `429` và false-positive rate được theo dõi | Edge/rate admission, eligible journeys | Legitimate NAT/client tests |
| **DR-R13** | Events và query/export bảo vệ PII, tenant, resource refs | Log pipeline + IAM/ABAC | Canary/field/tenant tests |
| **DR-R14** | Log access và config/policy changes có audit riêng | SIEM/control plane | Audit-of-audit and permission tests |
| **DR-R15** | Collector outage/flood không raw fallback hay blind success | SDK/buffer/ingestion health | Fault injection + sink inspection |
| **DR-R16** | Critical audit durability policy được thực thi | Outbox/transaction/hold | Audit-store outage + no-effect tests |
| **DR-R17** | Denial events có vòng đời và retention đúng classification | Index/archive/export/backup | Expiry/legal hold/restore tests |
| **DR-R18** | Automated response không dễ bị dùng để DoS người hợp lệ | Alert orchestration/incident review | False-positive/abuse red-team scenarios trong sandbox |
| **DR-R19** | Có cảnh báo mismatch giữa PDP decision và PEP result | Correlation/reconciliation | Enforcement mismatch injection tests |
| **DR-R20** | Có thể phát hiện mất telemetry hoặc mất PEP | Synthetic negative controls + ingestion health | Route coverage/negative-probe tests |

### PASS không chỉ là có event

Với một case user A đọc document B, **PASS** cần chứng minh request bị từ chối theo chính sách, audit ghi đúng actor/action/reason (không tin self-claims), không phát body/copy/side effect trái quyền, người A không nhìn thấy document B qua reason hoặc dashboard, còn security investigator được cấp quyền có thể tìm sự kiện trong cửa sổ dự kiến. Nếu `403` được ghi nhưng resource B vẫn được tải qua storage URL, control preventive vẫn thất bại.

### Yêu cầu quan sát phải có owner

Mỗi requirement gắn với **người sở hữu PEP/PDP, logging schema, dashboard/alert, privacy, incident runbook và test**. Nếu owner chỉ là “đội security” còn service team không chịu trách nhiệm instrument route, nhiều entry points có thể bỏ sót. Nên có inventory và test gate khi thêm action/endpoint/worker.

## 26. Ma trận kiểm thử theo dõi denied request

Các bài test dùng **tài khoản, tenant, dữ liệu và nguồn traffic giả trong staging được cấp phép**. Không thực hiện dò quyền, flood hoặc truy vấn dữ liệu thật ngoài phạm vi được phê duyệt. Các expected decisions cần được security/business owner duyệt; telemetry tests không thay negative tests của authorization.

| ID | Tình huống thử | Kết quả cần chứng minh |
| --- | --- | --- |
| **DR-T01** | User hợp lệ xem document A đúng quyền | Permit/positive flow đúng, không tạo Deny giả |
| **DR-T02** | Không có credential gọi private route | Authn reject, `principalState=UNVERIFIED`, không giả actor |
| **DR-T03** | Token sai chữ ký/issuer/audience | Không verified subject; authn reason đúng |
| **DR-T04** | Token hết hạn hàng loạt ở fixture | `SESSION_EXPIRED` riêng, không tự coi brute-force |
| **DR-T05** | IdP/JWKS timeout | Dependency failure riêng, fail-secure, alert đúng route |
| **DR-T06** | Header `X-User-ID=admin` tự khai | Attribution không bị giả mạo |
| **DR-T07** | Header `X-Tenant-ID=B` từ user A | Event/quota scope không nhận B làm verified tenant |
| **DR-T08** | Correlation ID quá dài/ký tự điều khiển | Normalize/reject, bounded log field |
| **DR-T09** | User A có quyền ở A, request document B | Deny và `TENANT_SCOPE` reason, không lộ thông tin B |
| **DR-T10** | User cùng tenant nhưng không là project member | Object-level Deny có event đúng |
| **DR-T11** | User được `read` nhưng gọi `approve` | Action-specific Deny, không gán từ role chung |
| **DR-T12** | User được summary nhưng field salary/bank bị chặn | Field-level denial được đo, không lộ field |
| **DR-T13** | GraphQL HTTP `200` có resolver denied | PEP event tồn tại dù không có `403` |
| **DR-T14** | Resource không tồn tại thật | Not-found phân biệt nội bộ, client không suy ra tenant |
| **DR-T15** | Resource tồn tại nhưng cloaked as `404` | Internal Deny event, public response không tiết lộ |
| **DR-T16** | User tự sửa owner/permission trong request | Reason dùng trusted resource/subject attributes |
| **DR-T17** | Client role bị thu hồi nhưng token/cache còn cũ | Freshness contract được thực thi, event đúng |
| **DR-T18** | Missing essential PIP attribute | `INDETERMINATE`, không tự Permit |
| **DR-T19** | PDP timeout | Ghi nguyên nhân dependency, không gắn nhãn user tấn công |
| **DR-T20** | Rule explicit deny và permit cùng áp dụng | Combining result đúng, policy version và reason phù hợp |
| **DR-T21** | `NOT_APPLICABLE` khi default deny | Không coi là Permit, event reason riêng |
| **DR-T22** | Step-up MFA chưa thỏa | Challenge/assurance reason, không nhầm malicious |
| **DR-T23** | SoD creator tự phê duyệt | Deny, không tạo state/side effect |
| **DR-T24** | Invoice không đúng state/version lúc commit | No side effect, phân biệt business-state rejection |
| **DR-T25** | Deny nhưng domain handler cố enqueue job | Test phát hiện violation và chặn |
| **DR-T26** | Deny nhưng storage export được tạo public | Test phát hiện file leak, fail |
| **DR-T27** | API trả `202`, worker từ chối grant hết hạn | Worker decision event có job correlation |
| **DR-T28** | Worker PIP outage, job bị hold theo policy | `INDETERMINATE`, bounded retry, không execute |
| **DR-T29** | Queue redelivery cùng denied job | Không nhân side effect hoặc đếm sai mỗi attempt |
| **DR-T30** | Rate limit theo tenant/action trong fixture | `THROTTLED` event đúng quota context |
| **DR-T31** | Shared NAT có nhiều user hợp lệ | Theo dõi false positives, không tự khóa cả nhóm |
| **DR-T32** | Caller tự chọn tenant B để trừ quota | Quota/telemetry không gán sai B |
| **DR-T33** | Edge WAF block trước app | Có edge event, không đòi application Deny event |
| **DR-T34** | WAF rule mới chặn request hợp lệ | Alert gắn rollout/legitimate journey impact |
| **DR-T35** | Authentication Deny tăng sau client release | Triaging không đánh đồng attack |
| **DR-T36** | Authorization Deny tăng sau policy version mới | Dashboard/alert chỉ rõ version và action |
| **DR-T37** | `PDP_TIMEOUT` tăng toàn hệ thống | Dependency/outage alert không gắn blame cho principal |
| **DR-T38** | Attacker-like attempts được mô phỏng trong sandbox theo nhiều object IDs | Detection hypothesis + scoped audit; không tự kết luận |
| **DR-T39** | Nhiều Deny events cho một GraphQL request | Metric denominator phân biệt evaluation/request |
| **DR-T40** | Permit sampling, Deny full logging | Deny ratio lấy từ counters hợp lệ, không trộn samples |
| **DR-T41** | Metric field có raw userId/documentId/token | Schema reject/sanitize, cardinality bounded |
| **DR-T42** | Reason message chứa exception PII | Chỉ enum/safe fields, không raw error trong sink |
| **DR-T43** | Restricted event được query bởi support tenant khác | Không trả row/field/count/facet trái scope |
| **DR-T44** | Analyst được search nhưng không export | Export Deny, không tạo artifact |
| **DR-T45** | Dashboard/saved search được share không đúng quyền | Không mở data ngoài scope |
| **DR-T46** | Alert webhook/incident chat nhận event Restricted | Chỉ nhận safe summary/link có quyền |
| **DR-T47** | Collector timeout khi Deny xảy ra | Bounded safe buffer/fault signal, không raw fallback |
| **DR-T48** | Event schema version mới làm collector reject field | Có rejection counter, không blind drop hoặc leak |
| **DR-T49** | Một denial event bị delivery hai lần | Event-level dedupe không thổi phồng unique request |
| **DR-T50** | Event đến trễ hoặc clock skew | Correlation/receivedAt giúp không hiểu sai trình tự |
| **DR-T51** | Synthetic Deny probe mất event khi route vẫn trả `403` | Coverage/ingestion alert kích hoạt |
| **DR-T52** | PEP bị bỏ qua nhưng route trả success cho trái quyền | Negative authz test phát hiện bypass, không tin 0 Deny |
| **DR-T53** | Critical audit store mất trong admin action | Hold/outbox đúng policy, không ghi giả audited |
| **DR-T54** | Logging flood trong tải staging giới hạn | Không cạn sink, quota và alert vẫn hoạt động |
| **DR-T55** | Security investigator với case/grant hợp lệ | Truy vấn được event theo scope và audit-of-query |
| **DR-T56** | Rollback policy sau regression đã xác minh | Deny/eligible success trở lại kỳ vọng, không mở quyền sai |

### Ánh xạ test và bất biến

| Bất biến | Nhóm test chính | Bằng chứng |
| --- | --- | --- |
| DR-01/DR-04 — Decision source và taxonomy | T02–T05, T13–T22, T27–T30, T33 | Authn/PEP/PDP/worker/edge events |
| DR-02/DR-08 — Trusted attribution/correlation | T06–T09, T16–T17, T27–T29, T32 | Verified identity, job refs, request/event IDs |
| DR-03/DR-12 — No side effect / fail secure | T18–T28, T47, T53 | DB/storage/queue/transaction and fault tests |
| DR-05/DR-06/DR-14 — Privacy/tenant isolation | T09, T14–T16, T41–T46, T55 | Security sink/IAM/export/retention |
| DR-07 — Coverage | T13, T27, T33, T51–T52 | Route/worker/edge inventory, negative probes |
| DR-09/DR-13 — Alert/baseline | T31, T34–T40, T56 | Rollout diff, false-positive and journey SLI |
| DR-10/DR-11 — Resilience/audit | T47–T50, T53–T54 | Event ingestion, dedupe, guarded audit |
| DR-15/DR-16 — Controlled response/explainability | T14–T15, T31, T34–T37, T55–T56 | Client response, triage/incident workflow |

**Đo cả positive và negative flows.** Nếu một policy sai khiến mọi user bị chặn, mọi request bị Deny có event chuẩn vẫn không phải PASS: legitimate journeys thất bại. Nếu PEP không chạy và mọi request được Permit, các Deny tests phải phát hiện **thiếu cưỡng chế**, không được kết luận “không có sự kiện nên mọi thứ ổn”.

## 27. Ví dụ unit, integration, property và fault tests

Các ví dụ là **TypeScript pseudocode**, dùng `fixtures`, `testApi`, `testAudit`, `testPdp`, `testJobs` và `testMetrics` giả định. Chỉ thực hiện với dữ liệu/tài khoản giả trong môi trường được phép. Test oracle cần dựa **decision matrix và expected effects được owner phê duyệt**, không gọi lại chính hàm đang được kiểm để tính kết quả mong đợi.

### 27.1. Unit test: event từ trusted context

```ts
test("Deny event dùng verified principal và source resource", () => {
  const session: VerifiedSession = {
    principalId: "user-A",
    auditRef: "actor-opaque-A",
    tenantId: "tenant-A",
    tenantAuditRef: "tenant-ref-A",
    assurance: "STANDARD"
  };
  const resource: TrustedDocument = {
    id: "document-B",
    auditRef: "document-ref-B",
    tenantId: "tenant-B",
    resourceTenantAuditRef: "tenant-ref-B",
    classification: "RESTRICTED",
    version: 3
  };
  const result = buildDenialEvent({
    session,
    document: resource,
    decision: {
      kind: "DENY",
      reasonCode: "TENANT_SCOPE_MISMATCH",
      policyId: "document-access",
      policyVersion: "v42",
      decisionId: "dec-22"
    },
    requestId: "req-server-22"
  });

  expect(result?.verifiedPrincipalRef).toBe("actor-opaque-A");
  expect(result?.verifiedTenantRef).toBe("tenant-ref-A");
  expect(result?.reasonCode).toBe("TENANT_SCOPE_MISMATCH");
  expect(JSON.stringify(result)).not.toContain("Authorization");
});
```

Test này chỉ kiểm tra **builder**, không chứng minh `session` thật sự được xác minh hoặc `resource` thật sự thuộc tenant B. Integration test phải gọi từ **authenticated ingress** và trusted resource source.

### 27.2. Integration test: client spoofing không giả danh audit actor

```ts
test("user A giả tenant B, event vẫn mang verified A", async () => {
  const actorA = await fixtures.loginVerifiedUser("tenant-A");
  const docB = await fixtures.documentInTenant("tenant-B");
  const before = await effects.snapshot(docB.id);

  const response = await testApi.readDocument(actorA, docB.id, {
    headers: {
      "X-User-ID": "admin",
      "X-Tenant-ID": "tenant-B",
      "X-Request-ID": "forged-correlation"
    }
  });

  const event = await testAudit.denialForResponse(response);
  expect(response.success).toBe(false);
  expect(event.verifiedPrincipalRef).toBe(actorA.auditRef);
  expect(event.verifiedTenantRef).toBe(actorA.tenantAuditRef);
  expect(event.action).toBe("document.read");
  expect(event.decision).toBe("DENY");
  expect(await effects.snapshot(docB.id)).toEqual(before);
});
```

**Điều cần chứng minh:** request bị chặn vì scope, event có attribution chính xác, không có side effect; response không tiết lộ document B là của ai. Correlation ID do client gửi phải được xử lý theo ingress policy; không nhất thiết phải đổi nếu đã validate và chỉ dùng cho correlation, nhưng không coi nó là identity.

### 27.3. Fault test: PDP timeout không thành một policy Deny giả

```ts
test("PDP timeout phát Indeterminate và không tạo payment", async () => {
  const user = await fixtures.verifiedApprover("tenant-A");
  const invoice = await fixtures.pendingInvoice("tenant-A");
  const before = await effects.snapshot(invoice.id);
  testPdp.stubTimeoutFor("invoice.approve");

  const response = await testApi.approveInvoice(user, invoice.id);
  const event = await testAudit.latestForAction(
    "invoice.approve", invoice.id
  );

  expect(response.success).toBe(false);
  expect(event.decision).toBe("INDETERMINATE");
  expect(event.reasonCode).toBe("PDP_TIMEOUT");
  expect(await effects.snapshot(invoice.id)).toEqual(before);
});
```

Nếu implementation phát `503` khi PDP lỗi, đó có thể là đúng contract. Test không ép mọi authorization failure phải thành `403`. Nếu app chỉ ghi event **ở PDP** còn exception xảy ra trước khi PDP trả decision, phải có **PEP error boundary** phát sự kiện lỗi có attribution tương ứng mà không tự cho phép action.

### 27.4. GraphQL và worker denial không phụ thuộc HTTP `403`

```ts
test("GraphQL field denied vẫn có policy event", async () => {
  const viewer = await fixtures.viewer("tenant-A");
  const response = await testApi.graphql(viewer, {
    queryName: "InvoiceWithBankAccount",
    variables: { invoiceRef: "invoice-A" }
  });
  const event = await testAudit.findFieldDenial(
    viewer, "invoice.bankAccount.read"
  );

  expect(event.decision).toBe("DENY");
  expect(response.data.bankAccount).toBeNull();
  expect(JSON.stringify(response)).not.toContain("SENSITIVE_BANK_MARKER");
});

test("worker denied job có event và không xuất file", async () => {
  const job = await fixtures.exportJobWithExpiredGrant("tenant-A");
  const before = await testJobs.outputCount(job.id);
  await testJobs.process(job.id);
  const decision = await testAudit.workerDecision(job.id);

  expect(decision.decision).toBe("DENY");
  expect(await testJobs.outputCount(job.id)).toBe(before);
});
```

Ví dụ GraphQL giả định field trả `null`; schema/runtime thật có thể trả error hoặc cấu trúc khác. Expected quan trọng là **không có sensitive value** và có decision event. Ví dụ worker phải kiểm tra không có **public/private artifact trái quyền hoặc downstream job**, không chỉ đếm một bảng output nếu hệ thống có nhiều đường.

### 27.5. Property-based: thay self-claim không đổi attribution

```ts
property("untrusted headers cannot alter verified audit scope", {
  arbitraryUserHeader: generators.safeUntrustedString(),
  arbitraryTenantHeader: generators.safeUntrustedString()
}, async ({ arbitraryUserHeader, arbitraryTenantHeader }) => {
  const session = await fixtures.verifiedUserInTenant("A");
  const resource = await fixtures.documentInTenant("B");
  const r = await testApi.readDocument(session, resource.id, {
    headers: {
      "X-User-ID": arbitraryUserHeader,
      "X-Tenant-ID": arbitraryTenantHeader
    }
  });
  const event = await testAudit.denialForResponse(r);
  assert(event.verifiedPrincipalRef === session.auditRef);
  assert(event.verifiedTenantRef === session.tenantAuditRef);
  assert(event.decision === "DENY");
});
```

Generator cần bao gồm **Unicode, CRLF, long strings và encoded values** trong giới hạn test. Nếu request bị từ chối **ở gateway trước authn**, test phải mong event authn/validation `UNVERIFIED`, không ép luôn có verified audit event.

### 27.6. Property: không có side effect sau Deny

```ts
property("denied action has no unauthorized business effect", {
  action: generators.protectedAction(),
  resource: generators.protectedResource(),
  actor: generators.verifiedTestActor()
}, async args => {
  const oracle = await independentPolicyOracle.expectedDecision(args);
  if (oracle !== "DENY") return;

  const before = await effects.snapshotAll(args.resource.id);
  const res = await protectedApi.invoke(args);
  const after = await effects.snapshotAll(args.resource.id);

  assert(res.authorized === false);
  assert(after.databaseState === before.databaseState);
  assert(after.externalEffectCount === before.externalEffectCount);
  assert(after.publicOutputCount === before.publicOutputCount);
  assert(await testAudit.hasDeniedDecision(res.requestId));
});
```

**Không coi mọi side effect là bất hợp lệ:** audit Deny, rate limiter counters và incident alert có thể được phép. Chỉ khẳng định không có **business effect bị từ chối**. Nếu một action có bước chuẩn bị trước authorization, cần mô tả rollback/transaction/outbox và kiểm thử sau cùng.

### 27.7. Fault injection: mất event không đồng nghĩa mất Deny

```ts
test("collector outage vẫn chặn request, giám sát ingest failure", async () => {
  testCollector.stubUnavailable();
  const actor = await fixtures.verifiedUserInTenant("A");
  const docB = await fixtures.documentInTenant("B");
  const result = await testApi.readDocument(actor, docB.id);

  expect(result.success).toBe(false);
  expect(await testAudit.noUnauthorizedRead(docB.id)).toBe(true);
  expect(await testMetrics.ingestionFailureOrSafeBufferObserved()).toBe(true);
  expect(await testSinks.rawTokenDisclosureCount()).toBe(0);
});
```

Với **audit durability bắt buộc**, expected có thể là action bị hold và durable buffer chứ không phải chỉ metric tăng. Với telemetry debug không bắt buộc, app có thể tiếp tục an toàn dù mất một event. Điều quan trọng là **không bỏ PEP** và không raw fallback khi sink lỗi.

## 28. Incident runbook và fault-injection: điều tra một đợt denied requests

Một runbook cần giúp on-call **phân biệt một cuộc tấn công với lỗi chính sách và lỗi hạ tầng**, bảo vệ người dùng hợp lệ và tránh phản ứng làm tình hình tệ hơn.

### 28.1. Quy trình xử lý theo chứng cứ

1. **Xác định biểu hiện:** alert nào kích hoạt, thời điểm, service/action, số người dùng/tenant bị ảnh hưởng và SLO liên quan.
2. **Kiểm tra pipeline sức khỏe:** sự kiện có bị drop, collector có backlog, schema version mới có làm hỏng ingest, query có sampling không?
3. **Phân lớp nguồn:** gateway/WAF, authentication, domain PEP, PDP/PIP, worker, DB/storage hoặc control plane. Đừng suy từ HTTP 403 đơn độc.
4. **Kiểm tra tác động người hợp lệ:** login, đọc tài liệu, approve/export, workflow completion, complaint và synthetic positive tests.
5. **Đối chiếu thay đổi:** recent policy/config/IAM/PIP/SDK/client rollout; kiểm tra exact version và decision diff.
6. **Phân tích nguyên nhân:** reason group, verified actor/workload, scoped tenant, action/resource class, time window, distinct targets, dependency health.
7. **Xác nhận security invariants:** request bị Deny có thật sự không sinh DB/file/job/payment effects; có đường legacy/storage bypass không.
8. **Lựa chọn containment:** lỗi policy thì rollback/sửa có review, dependency outage thì khôi phục mà không fail-open, abuse thì targeted controls hợp lệ.
9. **Giám sát sau khắc phục:** Deny/Indeterminate, legitimate success, per-tenant errors, audit pipeline và alert false positives trở về ngưỡng.
10. **Hậu kiểm:** cập nhật threat model, detection rule, schema, policy test fixtures, owner và ADR.

### 28.2. Triage matrix

| Triệu chứng | Nghi vấn ưu tiên | Bước xác minh an toàn | Phản ứng không nên làm |
| --- | --- | --- | --- |
| `403` tăng sau deploy | Authorization/role mapping regression | Policy version, affected actions, golden fixtures | `allowAll` hoặc disable PEP |
| `401` tăng ở nhiều services | Issuer/JWKS/client refresh problem | IdP health, token validity categories | Accept token chưa xác minh |
| `404` tăng ở resource protected | Cloaked Deny, not-found hoặc probes | Restricted reason codes, trusted resource lookup | Trả owner/tenant thật trong error |
| `429` tăng ở cùng NAT | Rate limit false positive | User journey, verified principal, challenge outcome | Ban toàn bộ subnet vĩnh viễn |
| `INDETERMINATE` tăng | PDP/PIP timeout/missing attrs | Dependency metrics, data freshness/version | Gán toàn bộ thành malicious |
| Deny giảm về zero ở sensitive route | Missing traffic, bypass hoặc telemetry outage | Synthetic negative test, route/collector inventory | Tuyên bố risk đã hết |
| Worker Deny tăng sau API `202` | Grant expiry, state change hoặc queue lag | Job age, resource state, policy grant | Replay mọi job với quyền admin |
| Nhiều Deny nhưng vẫn có file/payment được tạo | PEP enforcement violation | Transaction/object audit, test no side effect | Chỉ chỉnh dashboard cho đẹp |

### 28.3. Giới hạn của automated response

Một bot có thể cố tình tạo Deny để khiến hệ thống tự khóa nạn nhân hoặc vô hiệu hóa chức năng thiết yếu. Do đó, automation nên dựa trên **confidence và nhiều nguồn tín hiệu**, có TTL, giới hạn blast radius và audit. Với hành động ảnh hưởng lớn, cần người/phê duyệt theo security policy.

### 28.4. Synthetic denied-request probes

Một cách phát hiện thiếu PEP hoặc thiếu telemetry là chạy **probe trái quyền hợp lệ trong staging**: một user fixture tenant A thử đọc fixture resource B và mong Deny + event có requestId tương ứng. Có thể áp dụng production synthetic kiểm soát chặt **chỉ khi tổ chức phê duyệt**, dùng tài khoản/fixture riêng, lưu lượng cực thấp, không gây side effects và gắn marker để phân biệt test với abuse thật.

**Một probe PASS không chứng minh tất cả object/action được bảo vệ.** Nó kiểm tra một lát cắt. Cần route inventory, property tests, static review và role/DB/IAM tests tương ứng.

### 28.5. Tabletop/fault-injection exercises

| Tiêm lỗi trong môi trường test | Bất biến cần còn | Bằng chứng |
| --- | --- | --- |
| PIP trả thiếu tenant membership | Không tự Permit | `INDETERMINATE`, no-effect, on-call alert |
| PDP timeout ở action approve | Fail secure, không charge/approve | Decision cause, transaction/job state |
| Collector drop 20% synthetic events | Biết telemetry có gap | Ingest health, source counts, lag |
| Policy rollout Deny user hợp lệ | Phát hiện legitimate impact | Policy diff, journey SLI, rollback |
| WAF rule chặn shared NAT | False-positive review | Authn success, challenge/limit stats |
| GraphQL field-level Deny | Không raw data, có event | Field output, resolver PEP evidence |
| Worker job grant expired | Không xuất file/side effect | Job state, worker Deny event |
| Log flooding ở mức được duyệt | Bounded pipeline, không lộ secret | Queue saturation, alerts, raw fallback scan |
| Audit query role thiếu scope | Không đọc tenant khác | Effective IAM/query tests |
| Mất resource DB nhưng API còn | Không lộ object existence qua error | Cloaking response, dependency status |

**Thử lỗi không phải tấn công thật lên hệ thống của người khác.** Chọn fixture giả, giới hạn tải, abort threshold, resource cleanup và quyền cụ thể; không thực hiện credential attacks hoặc scanning ngoài phạm vi đã được cấp phép. Bằng chứng phải ghi **load envelope, versions, thời gian, nguồn dữ liệu và kết quả phụ**.

## 29. Architecture Decision Record: denied-request observability theo từng lớp

> **Tên quyết định:** Ghi nhận security decision tại enforcement point, dùng event schema có nguồn đáng tin và aggregate theo hành trình, policy/version/reason; bảo vệ data và quyền truy vấn.
>
> **Bối cảnh:** SaaS nhiều tenant đang chỉ có dashboard `http_4xx_total`. Deny từ GraphQL fields, worker, storage không được đếm; `INDETERMINATE` từ PDP được gộp vào `403`; tenant/user từ header dễ bị giả; alerts khóa user khi 403 tăng; SIEM support role quá rộng.
>
> **Mục tiêu:** Đáp ứng DR-01–DR-16, phân biệt attempted abuse/policy regression/dependency outage, có evidence cho no-side-effect và PEP coverage, không lộ token/resource/tenant metadata qua event hoặc dashboard; không gây logging DoS.
>
> **Phương án A — Chỉ dựa gateway HTTP status:** triển khai nhanh, ít chi phí, đo tải/edge tốt, nhưng không quan sát decision thật, worker/GraphQL field Deny và policy cause. Một `404` có thể che Deny hoặc không-found; `503` có thể là authz indeterminate.
>
> **Phương án B — Chỉ instrument PDP decisions:** reason/policy context tốt nhưng bỏ authn/edge/worker và enforcement outcome; PDP `DENY` không chứng minh PEP chặn side effect. Nếu PDP không được gọi vì bypass, telemetry cũng im lặng.
>
> **Phương án C — Layered observability:** event tại ingress/authn/PEP/PDP/worker/control, typed schema + correlation, low-cardinality counters, restricted audit, ingestion health, synthetic negative controls, dashboards phân lớp, case-based query/export và incident runbook.
>
> **Quyết định minh họa:** chọn C. Metrics đo request/action/evaluation bằng đúng mẫu, events lưu actor/resource refs trong audit hạn quyền; `DENY` và `INDETERMINATE` có reason codes riêng. Edge và worker có event schemas đúng nguồn; source identity đến từ verifier/trusted workload.
>
> **Privacy và security:** không log raw token, cookie, URL query, document body hoặc exception text trong event; analyst cần case/grant và field projection; export là permission riêng có TTL. Audit/search/collector IAM/keys được bảo vệ và thay đổi qua policy/code review.
>
> **Availability:** collector có bounded queues và ingest health; debug events không critical có thể drop theo policy; critical audit cần durability/outbox/hold theo contract. Không bao giờ fail-open authz để giảm Deny count hoặc log raw request khi collector timeout.
>
> **Bằng chứng trước phát hành:** schema/contract tests, DR-T01–DR-T56 theo phạm vi, PEP route inventory, gateway/GraphQL/worker/cloud permission probes, allowed principal IAM tests, canary redaction, false-positive/rollout simulations, PDP outage/collector failure/no-side-effect tests và alert tabletop.
>
> **Đánh đổi:** nhiều event types và service ownership hơn; storage/index chi phí tăng; duplicate/correlation phức tạp; cần quản trị schema/version/retention và false-positive triage. Lợi ích là quyết định chính sách có thể giải thích và phát hiện regression/bypass sớm hơn.
>
> **Rủi ro còn lại:** attacker có quyền sửa control plane/log sink, missed instrumentation, principal đã chiếm tạo request Permit bình thường, low-and-slow patterns, metadata re-identification, vendor/collector outage đồng thời và human error trong incident response.
>
> **Điều kiện review lại:** thêm REST/GraphQL/async actions, mới policy engine/IdP/tenant sharing, thay logging provider, tăng yêu cầu privacy/retention, đổi alert automation hoặc xảy ra sự cố lộ log/false-positive nghiêm trọng.

### ADR cần tránh hai sự nhầm lẫn

**Một:** Có nhiều `DENY` events không chứng minh authorization đúng; cần test cả **effective permissions và side effects**. **Hai:** Không log raw secret không có nghĩa mất khả năng điều tra; actor/action/resourceRefs đã xác minh, reason enum, version và correlation đủ giải thích nhiều tình huống, với quyền truy vấn theo mục đích.

## 30. Bài tập thực hành và checklist review denied-request observability

### 30.1. Bối cảnh bài tập

`InvoiceFlow` là một SaaS giả lập có ba tenant **A**, **B**, **C**, với `Gateway`, `IdentityAPI`, `DocumentAPI`, `InvoiceAPI`, `PolicyService`, `MembershipPIP`, GraphQL resolver, `ExportWorker`, `SearchIndex`, `AuditCollector` và một dashboard security. Người dùng có role theo tenant; invoice và document thuộc từng tenant; một số invoice cần **MFA/strong assurance** và **separation of duties**.

Đội vận hành nhận cảnh báo:

```text
15:00  HTTP 403 tăng từ 120 lên 4000 / 10 phút
15:02  Login success Beta giảm
15:04  PIP latency p99 tăng
15:05  GraphQL client báo lỗi field access, HTTP vẫn 200
15:07  Export queue oldest age tăng
15:09  Support báo document đúng quyền cũng bị 404
```

Những vấn đề tiềm ẩn:

1. Gateway log `tenantId` từ header client, không gắn trust level.
2. Authn rejected events chỉ ghi `403`, không phân biệt invalid/expired token.
3. PIP timeout đang map thành `DENY` và có reason `UNAUTHORIZED`.
4. Policy v7 thay đổi `finance-approver` thành `finance-viewer` do migration sai.
5. `DocumentAPI` trả `404` để che unauthorized resource nhưng dashboard không ghi decision internal.
6. GraphQL resolvers có field-level authz nhưng không phát security event.
7. `ExportWorker` chỉ ghi `job failed`, không ghi grant expiry/decision.
8. `SupportPortal` cho analyst query toàn tenant nếu biết request ID.
9. Metrics đếm mỗi resolver evaluation như một HTTP request, làm Deny ratio sai.
10. Một WAF rule mới chặn nhân viên Beta dùng chung NAT.
11. Collector backlog tăng và drop một phần Deny events.
12. Alert automation chuẩn bị vô hiệu hóa các tài khoản có trên 20 Deny.
13. Domain handler cũ có thể enqueue export job trước khi PEP kiểm tra quyền.
14. Code debug ghi `Authorization` và document title trong Deny logs.
15. Một route legacy không gọi PDP nên Deny count luôn bằng 0.

### 30.2. Nhiệm vụ A — Phân loại và lập DFD

Vẽ **client → WAF/gateway → authn → domain PEP → PDP/PIP → DB/worker**, nối sang **collector, metrics, Restricted audit, alert/dashboard, security investigator**. Đánh dấu nguồn nào có thể trả `401/403/404/429/503`, nơi HTTP có thể vẫn `200/202`, nơi actor/tenant được xác minh và các đường mà user điều khiển header/body.

Đặt nhãn cho từng triệu chứng: **authentication rejected**, **explicit authorization Deny**, **Indeterminate**, **business-state conflict**, **rate/WAF block**, **not-found** hay **telemetry loss**. Không được gọi mọi event là attack.

### 30.3. Nhiệm vụ B — Xây structured event schema

Thiết kế ít nhất bốn event types:

```text
security.authentication.rejected
security.authorization.decision
security.admission.throttled
security.worker.authorization.decision
```

Mỗi event cần định nghĩa **required fields**, actor state (`VERIFIED/UNVERIFIED`), action/resourceType, reason code enum, policyVersion, source enforcementPoint, request/trace/job/decision references, schemaVersion, classification và retention. Chỉ ra những field phải bỏ (**JWT, cookie, raw URL, document body, customer email**) hoặc chỉ hiển thị trong Restricted audit.

### 30.4. Nhiệm vụ C — Metrics/dashboard/alert

Thiết kế metrics với nhãn cardinality thấp; tách **per-request**, **per-policy-evaluation** và **per-user-journey**. Chọn ít nhất **ba giả thuyết detection** (cross-tenant probing, policy regression, PDP outage) và một giả thuyết false-positive rate limit. Với mỗi giả thuyết, ghi **baseline/window, các signal độc lập, false-positive conditions, severity, owner và response**.

Đề xuất cách hệ thống nhận ra `DENY=0` là **đường bypass/telemetry loss** chứ không tự động hiểu là hệ thống không bị tấn công.

### 30.5. Nhiệm vụ D — PEP, no-side-effect và fault handling

Thiết kế test cho:

- User A đọc tài liệu B có `DENY` tại PEP và **không trả document** dù client thấy `404`.
- Finance approver hợp lệ vẫn được approve invoice có state/limit/SoD đúng.
- PDP/PIP timeout sinh `INDETERMINATE` và **không tạo approval/payment/export**.
- GraphQL field Deny có event dù HTTP `200`.
- Worker grant hết hạn bị từ chối sau khi API đã trả `202`.
- Collector lỗi không làm API bỏ PEP hoặc log raw token.
- Legacy route không qua PEP bị phát hiện bằng negative authorization probe.

Mỗi test cần quan sát **response, event với trusted actor, database, queue, storage, external provider và audit**, cùng hành vi khi event pipeline mất kết nối.

### 30.6. Nhiệm vụ E — Triage và incident response

Đặt hai kịch bản:

**Kịch bản 1:** Policy rollout lỗi khiến user hợp lệ bị từ chối. Nêu cách phân biệt với attacker probes, đánh giá SLO, rollback an toàn, theo dõi policy version và re-run golden fixtures.

**Kịch bản 2:** Một principal thực hiện nhiều cross-tenant requests trong khi WAF false positive với người dùng shared NAT. Nêu cách điều tra bằng restricted evidence, cách không gán sai actor từ unverified headers, quy trình chọn containment hẹp và tránh auto-ban nạn nhân.

Trong cả hai, mô tả đường **support có quyền hạn chế** và đường **investigator có grant theo case**, đồng thời không gửi raw token/resource title vào alert chat.

### 30.7. Nhiệm vụ F — ADR và kiểm thử

So sánh: (A) chỉ HTTP status metrics, (B) chỉ PDP decision events, (C) layered event schema tại ingress/authn/PEP/PDP/worker với audit/metrics phân lớp. Nêu **chi phí/cardin­ality, quyền riêng tư, khả dụng, false positives, no-side-effect tests, rủi ro còn lại, rollout và rollback**. Viết tối thiểu **15 negative/fault tests và năm positive tests** từ DR-T01–DR-T56; không đưa traffic hay dữ liệu thật vào bài thử ngoài môi trường được phép.

### 30.8. Gợi ý tự đánh giá

Một đáp án đạt phải nhận ra **`403` chỉ là kết quả cuối một đường**, không phải nguồn sự thật về policy. Nó phân biệt authentication/authorization/admission/unknown, nối event với **verified actor, action, resource, policy version và enforcement point**, đo tác động user hợp lệ, bảo vệ dữ liệu audit và kiểm chứng không có side effect trái quyền. Các cảnh báo có **confidence, owner và triage**, không tự coi người dùng bị Deny là attacker.

### 30.9. Checklist review trước triển khai

1. **Có định nghĩa denied request theo từng layer không?** Authn, domain authz, edge, quota, worker và business constraint?
2. **Có tách HTTP status khỏi PDP/PEP decision không?** `401/403/404/429/503` có mapping có chủ đích?
3. **`DENY`, `INDETERMINATE`, `NOT_APPLICABLE` có semantics rõ không?**
4. **Có phân biệt explicit Deny và default Deny không?** Policy combining được kiểm thử?
5. **Có schema/version cho mỗi event type không?** Trường bắt buộc và optional được định nghĩa?
6. **Có ghi enforcementPoint và decision source thật không?** Không coi response layer là policy engine?
7. **Actor/tenant từ trusted identity chưa?** Header tự khai có giả được attribution?
8. **Resource tenant/owner/classification từ trusted registry chưa?** Không lấy từ body user làm authority?
9. **Action và policy version có xuất phát từ domain/approved policy không?**
10. **Reason code có dạng enum an toàn không?** Không log raw exception message hoặc resource owner?
11. **Client error có che thông tin nhạy cảm đúng threat model không?** Cloaking `404`, timing và cache?
12. **Request/job/trace/decision IDs được validate và correlation đúng chưa?** Không mang secret hoặc unbounded value?
13. **Có coverage cho REST/RPC/GraphQL field PEP không?** HTTP `200` có thể che Deny?
14. **Worker/queue có event riêng cho delayed Deny không?** API `202` không che business result?
15. **Object storage/DB/admin/legacy paths có enforcement và evidence không?**
16. **Có test no-side-effect cho các Deny nhạy cảm không?** DB, queue, file, payment và webhook?
17. **Khi PDP/PIP timeout có fail secure và telemetry `INDETERMINATE` đúng không?**
18. **Metrics có denominator nhất quán không?** Requests, evaluations, actions và journeys phân biệt?
19. **Permit/Deny sampling có làm tỷ lệ sai không?** Source counters/sampling policy rõ?
20. **Metric labels có cardinality hữu hạn không?** Không đưa user/resource IDs hoặc raw URL?
21. **Dashboard có nhóm theo action/reason/policy version và source không?**
22. **Có baseline và annotation cho policy/IdP/WAF/client deployments không?**
23. **Có đo legitimate user journey và false positives không?** `429` hoặc `403` có chặn người hợp lệ?
24. **Alert có phân biệt attack hypothesis, policy regression và dependency outage không?**
25. **Alert có dedup, routing, severity, TTL silence và owner không?** Tránh alert storms?
26. **Automated response có bounded blast radius không?** Không ban tenant/nạn nhân từ self-claims?
27. **Có phát hiện `DENY=0` bất thường không?** Synthetic negative controls và ingestion health?
28. **Collector có báo dropped/invalid/late events và queue saturation không?**
29. **Có tránh duplicate counting giữa PDP và PEP/worker không?** Event ID/dedupe?
30. **Event/metric có dữ liệu đủ nhưng không lộ token/PII không?** Field allowlist và canary tests?
31. **Restricted reason/resource refs có access control không?** Support không được đọc mọi tenant?
32. **Log search và export có quyền riêng, case scope, recipient và expiry không?**
33. **Query/export/config changes của logging có audit-of-audit không?**
34. **Transport/storage/KMS của events có phân quyền đúng không?** Producer không tự read/delete?
35. **Retention/legal hold/backup của event có policy không?** Không giữ mọi denial vô hạn?
36. **Khi collector lỗi có safe failure behavior không?** Không raw request fallback hoặc bỏ PEP?
37. **Critical audit có durable event/hold workflow không?** Không đánh dấu audited giả?
38. **Có threat model cho log flooding, spoofing và access abuse không?**
39. **Có test Deny đúng lẫn Permit hợp lệ không?** Không coi deny-all là an toàn?
40. **Có kiểm thử tải/fault trong môi trường được phép không?** Giới hạn, abort, cleanup và evidence?
41. **Có ADR ghi đánh đổi privacy/accountability/availability và risk residual không?**
42. **Có owner và điều kiện review lại không?** Khi thêm route, tenant, SDK, policy engine, quota, vendor hoặc alert rule?

## Ghi nhớ

**Theo dõi denied request** là khả năng quan sát những **quyết định từ chối thực sự** tại authentication, authorization, edge, quota, worker và các điểm cưỡng chế khác, để phát hiện lạm dụng, lỗi policy và sự cố phụ thuộc mà không gán nhãn nhầm người dùng hợp lệ. **`403` không tự đồng nghĩa `DENY` của PDP; `DENY` nhiều không tự là tấn công; và `DENY` bằng 0 không chứng minh an toàn.** Hãy xây structured events với **verified actor, trusted resource/action, decision source, reason enum, policy version và correlation**, đo metrics với mẫu đúng, giám sát false positives/legitimate journeys và ingestion health; bảo vệ dữ liệu log bằng **minimization, scoped IAM, retention và audit-of-audit**. Quan trọng nhất, **kiểm chứng PEP không bị bypass, Deny/Indeterminate không tạo side effect trái quyền, còn Permit hợp lệ vẫn hoạt động**, bằng negative/positive/fault tests, runbook và ADR trước khi triển khai.
