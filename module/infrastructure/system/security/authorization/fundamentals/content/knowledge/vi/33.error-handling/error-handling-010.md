# Security alert cho deny bất thường

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao **authorization DENY** không tự động là sự cố và vì sao **mẫu DENY bất thường** có thể là tín hiệu của BOLA/IDOR, BFLA, dò quyền, cross-tenant probing hoặc lạm dụng tài khoản.
2. Phân biệt **xác thực thất bại (401)**, **phân quyền từ chối (DENY)**, **không đủ facts để quyết định (INDETERMINATE)** và **lỗi kỹ thuật (5xx)** trong hệ thống quan sát bảo mật.
3. Thiết kế audit event từ PEP/PDP đáng tin cậy, gắn **subject – action – resource – context**, tenant, policy version và execution outcome mà không rò dữ liệu nhạy cảm.
4. Xây dựng quy tắc cảnh báo theo số DENY, tỷ lệ DENY, số tài nguyên đích khác nhau, chuỗi action nhạy cảm, nguồn truy cập và tín hiệu quyền chéo tenant; kiểm soát baseline, false positive và alert flooding.
5. Thực hành mô hình TypeScript phát hiện DENY bất thường, cơ chế deduplication, sliding window, phân cấp cảnh báo và quy trình điều tra/xử lý an toàn.
6. Viết ma trận kiểm thử theo hành vi, concurrency, tenant isolation, privacy, outage, giả mạo nguồn log và tác động của biện pháp ứng phó.

## 1. Security alert cho deny bất thường là gì?

Trong hệ thống phân quyền, **DENY** là kết quả **bình thường và cần thiết** khi một chủ thể không đủ quyền đối với hành động/tài nguyên. Ví dụ, người chỉ có quyền xem không được xóa tài liệu; request bị từ chối là dấu hiệu **PEP/PDP đã thực thi policy**, không phải bằng chứng có tấn công.

Tuy nhiên, **một tập hợp DENY có đặc điểm bất thường** có thể cho thấy có người đang:

- Thử nhiều ID tài nguyên để tìm một ID có thể xem/sửa trái quyền (**BOLA/IDOR**).
- Gọi hàng loạt endpoint admin, export, delete, refund hay grant-role không có quyền (**BFLA/probing**).
- Thay `tenantId` nhằm vượt ranh giới giữa khách hàng (**cross-tenant probing**).
- Thử quyền sau khi bị thu hồi, dùng session/token cũ hoặc một API client bị cấu hình sai.
- Cố tình tạo ra nhiều DENY để làm nhiễu SOC, che giấu hoạt động khác (**alert flooding**).

**Security alert cho deny bất thường** là cơ chế phân tích các **authorization decisions đáng tin cậy** theo thời gian và ngữ cảnh, tạo một cảnh báo có bằng chứng, mức độ ưu tiên và quy trình triage phù hợp, **không phải việc gửi cảnh báo mỗi lần trả HTTP 403**.

### Bài toán xuyên suốt

Nền tảng quản lý tài liệu phục vụ hai tenant:

```text
Tenant North
  user:lan    owner document:D42, editor@North
  user:binh   viewer@North, reader ACL D42
  user:minh   operator@North, không có quyền export raw document
  document:D42   private; Binh được read, không được delete
  document:D43   private; chỉ Lan và nhóm đã duyệt được read

Tenant South
  user:hoa    editor@South, owner document:D99
  document:D99 private, classification=restricted

Service
  documents-api: subject/action/resource/context authorization tại server
  authz-pdp: PERMIT, DENY hoặc INDETERMINATE
  security-detector: nhận các decision event đã chuẩn hóa
```

Trong 5 phút, Bình truy cập D43 một lần do click nhầm: một DENY có thể hoàn toàn vô hại. Nếu một principal liên tục thử 60 ID tài liệu chưa được cấp quyền, rồi gọi `document:export` và `tenant:grant-role`, đó là chuỗi cần phân tích bảo mật. Ngay cả vậy, **cảnh báo chỉ là tín hiệu cần kiểm chứng**, không phải kết luận về ý định hay danh tính kẻ tấn công.

## 2. Authorization DENY khác xác thực thất bại và lỗi dịch vụ

| Quan sát | Ý nghĩa | Nguồn nên dùng để phân tích |
| --- | --- | --- |
| `AUTHN_FAILED` / HTTP 401 | Không có hoặc không xác minh được credential | AuthN verifier/gateway, không coi là PDP DENY |
| `AUTHZ_DENY` | Principal đã xác định nhưng policy không cấp action/resource | PEP/PDP đã đánh giá dữ kiện tin cậy |
| `NOT_APPLICABLE` | Không có rule khớp, tùy engine | PEP phải default deny theo policy; telemetry giữ phân loại gốc |
| `INDETERMINATE` | Thiếu facts, timeout PIP/PDP, policy invalid | Lỗi quyết định; **không PERMIT**, theo dõi reliability riêng |
| `PEP_ENFORCEMENT_ERROR` | PDP đã quyết nhưng PEP không thể apply obligation/guard | Sự cố thực thi quyền; ưu tiên nếu có side effect |
| `HTTP 403` | Mã phản hồi HTTP, thường thiếu quyền | **Không đủ** để suy nguyên nhân; tra trusted decision event |
| `HTTP 404` | Không thấy resource theo contract | Có thể che existence hoặc thực sự không có object |
| `HTTP 429` | Rate limit/quota | Có thể trùng probing nhưng khác bản chất policy DENY |
| `HTTP 500/503` | Hệ thống lỗi/không khả dụng | Không tự gán cho actor một hành vi tấn công |

**Không đếm tất cả 403 thành authorization DENY**: 403 có thể do CSRF guard, WAF, IP policy, licensing hoặc application convention. Ngược lại, service có thể trả 404 để không tiết lộ đối tượng nhưng **audit nội bộ vẫn biết** PDP đã từ chối quyền. Quy tắc phát hiện phải dựa trên **ngữ nghĩa decision do server ghi nhận**, không parse response gửi cho client.

**Một yêu cầu bị DENY vẫn có thể nguy hiểm nếu PEP đã ghi dữ liệu trước khi chặn.** Alerting không thay transaction guard; cần phân biệt `decision=DENY` với `executionOutcome=no-side-effect` và điều tra ngay nếu thấy `DENY + sideEffect=committed`.

## 3. Vì sao cảnh báo mỗi DENY là thiết kế kém?

Ví dụ Bình đang dùng giao diện mới, frontend gọi endpoint kiểm quyền để ẩn/hiện chức năng `document:delete`. Một lần mở trang có thể sinh nhiều DENY **đúng policy**. Nếu cảnh báo mọi DENY:

- **Alert fatigue**: SOC ngập sự kiện thông thường, bỏ sót sự cố thực.
- **Dễ bị lạm dụng**: kẻ tấn công cố tình gọi endpoint bị cấm để tạo hàng nghìn alert.
- **Thiếu ngữ cảnh**: không biết actor đang thử **một** resource hay **100** resource.
- **Không phân biệt khách hàng**: tenant có traffic lớn tạo nhiều cảnh báo hơn dù tỷ lệ lành mạnh.
- **Không dựa trên rủi ro**: đọc metadata thấp rủi ro và thử `tenant:grant-role` không có trọng số tương đương.
- **Dễ false positive** khi deploy UI mới, migrate ACL, IAM lag hoặc policy rollout.

Mục tiêu không phải “DENY càng ít càng tốt”. Một hệ thống tăng bảo vệ có thể tạo **nhiều DENY hơn**; điều đó chưa chắc xấu. Cần hiểu **deny rate, denied resource diversity, action sensitivity, source behavior, burst, baseline và tác động**.

## 4. Mô hình kiến trúc phát hiện

```mermaid
flowchart LR
    Client[Client / workload] --> API[API / service PEP]
    API --> PDP[Authorization PDP]
    PDP --> API
    API --> DB[(Resource DB / side effect)]
    API --> Audit[Structured authz decision + outcome]
    Audit --> Outbox[Durable audit outbox / event stream]
    Outbox --> Validator[Collector: verify source + schema]
    Validator --> Normalize[Normalize / redact / deduplicate]
    Normalize --> Detector[Sliding-window / baseline detector]
    Detector --> Gate[Alert policy / dedupe / severity]
    Gate --> SIEM[SIEM / case / SOC queue]
    SIEM --> Analyst[Human triage / runbook]
    Analyst --> Response[Review / revoke / rate-limit]
```

**PEP là nguồn sự thật của decision**: chỉ nó biết route/action thực thi, principal đã verify, resource/tenant đã nạp và liệu có side effect. Client không được tự gửi `{"decision":"DENY"}` để tạo event authoritative.

**Detector không quyết định cấp quyền.** Nó tiêu thụ telemetry để phát hiện rủi ro; `DENY` đã được enforce ở service bất kể alert pipeline đang hoạt động hay không. Trừ chính sách hiếm có điều kiện audit bền vững bắt buộc, lỗi SIEM không nên làm mọi request bình thường được PERMIT hoặc biến alert thành điểm quyết định quyền.

## 5. Định nghĩa một security event có ích

Một event nên trả lời các câu hỏi: **Ai** thực hiện? **Hành động gì**? **Tài nguyên nào**? **Ở tenant nào**? **Trong ngữ cảnh nào**? **Policy gì**? **Quyết định và hậu quả nào**?

| Nhóm | Thuộc tính đề xuất | Yêu cầu |
| --- | --- | --- |
| Identity | actorId, principalType, session fingerprint, workloadId | Từ verifier, không từ body |
| Scope | requestedTenantId, effectiveTenantId, resourceType, resource fingerprint | Tenant/resource từ trusted lookup/PIP |
| Authorization | action, effect, reasonCode, policyVersion | Route→action/PDP server-side |
| Thời gian | eventTime, ingestTime, requestId, eventId | Clock tin cậy, chống duplicate |
| Context | client app, channel, source IP segment, route template | Chỉ từ trusted ingress/proxy |
| Resource sensitivity | classification, highRiskAction flag | Chính sách server, không từ user |
| Execution | outcome, committedSideEffect, obligation failures | Tách decision khỏi commit |
| Correlation | traceId, policy bundle digest, actor chain | Giúp điều tra theo luồng |

Ví dụ JSON **đã giảm nhạy cảm**:

```json
{
  "eventId": "authz-evt-721",
  "eventType": "authorization.decision",
  "eventTime": "2026-11-28T10:10:08Z",
  "service": "documents-api",
  "actorId": "user:binh",
  "principalType": "user",
  "tenantId": "North",
  "action": "document:read",
  "resourceType": "document",
  "resourceFingerprint": "hmac-doc-7a19",
  "effect": "DENY",
  "reasonCode": "OBJECT_ACL_DENIED",
  "policyVersion": "documents-authz-v104",
  "sourceNetworkBucket": "edge-net-24",
  "requestId": "req-721",
  "executionOutcome": "blocked",
  "sideEffectCommitted": false
}
```

`resourceFingerprint` là **định danh ổn định trong phạm vi phân tích nhưng không lộ resource ID trực tiếp**, ví dụ HMAC bằng khóa riêng của hệ thống telemetry. Không lưu raw email, access token, cookie, secret, policy expression hay nội dung tài liệu chỉ để tính số đối tượng khác nhau. HMAC cần **scope/key rotation phù hợp** để tránh correlation xuyên tenant ngoài ý muốn.

### Decision reason codes phải có ngữ nghĩa ổn định

| Reason code server-side | Giải thích | Giá trị phát hiện |
| --- | --- | --- |
| `OBJECT_ACL_DENIED` | Không có quyền với object | Hữu ích nếu nhiều object khác nhau |
| `TENANT_BOUNDARY_DENIED` | Actor/resource tenant không cùng phạm vi | Ưu tiên xác minh cross-tenant |
| `ACTION_PERMISSION_DENIED` | Không được thực hiện action | Hữu ích khi thử action đặc quyền |
| `FIELD_ACCESS_DENIED` | Thiếu quyền đọc/sửa field | Có thể là mass assignment, field bypass |
| `SESSION_REVOKED` | Session đã bị revoke theo fact đáng tin | Đánh dấu session replay/thiết bị chưa logout |
| `CONTEXT_REQUIREMENT_FAILED` | Chưa đủ MFA, device/risk/time policy | Có thể là UX hợp lệ hoặc step-up attack |
| `POLICY_EVALUATION_FAILED` | Không thể đánh giá policy | Reliability/availability signal, không đồng nghĩa hành vi ác ý |

**Đừng trả reason chi tiết cho client nếu có thể làm lộ resource existence hoặc ACL**. Public response có thể là một lỗi chung; trusted internal audit vẫn có reason cụ thể, được phân quyền truy cập.

## 6. Các mẫu DENY đáng nghi

### 6.1. Dò nhiều object (BOLA/IDOR)

```text
10:00:01 user:binh  document:read D43  DENY
10:00:03 user:binh  document:read D44  DENY
10:00:04 user:binh  document:read D45  DENY
...
10:02:00 user:binh  document:read D99  DENY
```

Nhiều `resourceFingerprint` khác nhau trong khoảng ngắn là tín hiệu **resource enumeration** tốt hơn chỉ đếm số lần DENY với cùng một D43 (có thể là UI retry). Cần tránh kết luận từ số thứ tự ID đơn giản: nhiều hệ thống dùng UUID hoặc application-generated IDs, và một batch job lỗi cũng có thể truy cập nhiều resource.

### 6.2. Thử action đặc quyền (BFLA)

```text
user:binh  document:read       D42 PERMIT
user:binh  document:delete     D42 DENY
user:binh  tenant:grant-role   North DENY
user:binh  document:export     D43 DENY
user:binh  audit:purge         North DENY
```

Một hoặc vài lần thử `tenant:grant-role`, `audit:purge`, `payment:refund` hay `api-key:rotate` có thể đáng xem hơn hàng chục deny đọc tài liệu. Nhưng **độ nhạy phải theo service policy và hành động**, không dựa vào từ “admin” xuất hiện trong URL người dùng tự nhập.

### 6.3. Cross-tenant probing

Một caller của North thử truy cập `document:D99@South`. **Chỉ phát tín hiệu cross-tenant chất lượng cao khi resource tenant được xác minh** từ DB/PIP và principal membership được nạp đáng tin; không dựa vào body `tenantId=South` tự khai.

### 6.4. Session/permission sau revoke

Một session cũ tiếp tục gửi request bị từ chối vì `SESSION_REVOKED` hoặc ACL đã bị rút. Có thể là tab/browser chưa đồng bộ, queue retry cũ hoặc hành vi cố ý. Tăng mức nghi vấn khi tiếp tục probe nhiều resource/action hoặc có dấu hiệu credential abuse; không tự coi mọi revoked session là kẻ tấn công.

**Ranh giới phân loại:** Nếu verifier từ chối hẳn session trước khi xác lập principal, đó là **authn failure**, không phải một PDP DENY. R5 trong bài chỉ đếm `SESSION_REVOKED` ở luồng có trusted identity/session binding và quyết định authorization tương ứng; hai pipeline có thể tương quan nhưng không được đếm trùng.

### 6.5. Kết hợp DENY và PERMIT bất thường

Chuỗi `DENY nhiều object → PERMIT trên một object khác → export dữ liệu bất thường` có thể nghiêm trọng hơn deny-only. Tuy nhiên một PERMIT hợp lệ không phải bằng chứng thành công của tấn công; cần kiểm **data access, export job, outbound delivery, số bytes và quyền thực tế**.

## 7. Baseline: thế nào là bất thường?

Không có ngưỡng phổ quát “5 DENY trong 1 phút là tấn công”. Baseline phụ thuộc:

- Tenant có bao nhiêu user và workload; actor là human hay batch service.
- Action và resource type; endpoint mới có UI kiểm permission khác nhau.
- Thời gian làm việc/ca trực, chiến dịch migrate ACL, release frontend/backend.
- Số requests và số DENY **cùng một actor trong cùng cửa sổ**.
- Tenant/account có tăng traffic đột biến do bug, retry storm hoặc bot không?
- Tỷ lệ deny lịch sử của actor/role/action, có đủ mẫu để suy ngưỡng không?
- Sự kiện vừa được cấp/revoke permission, step-up MFA hoặc thay đổi policy.

Nên dùng **ngưỡng tĩnh có floor tối thiểu** cho tín hiệu rõ ràng, kết hợp baseline theo **role/action/tenant/workload type** để giảm nhiễu. Các phương pháp như quantile theo giờ, moving median/MAD hoặc EWMA có thể hữu ích khi dữ liệu đủ lớn và đã xử lý outlier; không để attacker tự điều chỉnh baseline bằng cách tạo traffic bất thường lâu ngày.

## 8. Các chỉ số phát hiện cần thiết

| Chỉ số trong cửa sổ | Công thức/định nghĩa | Lưu ý |
| --- | --- | --- |
| `denyCount` | Số quyết định DENY | Không gộp 401/5xx |
| `attemptCount` | Số quyết định authz đã đánh giá, gồm PERMIT và DENY | Mẫu số tương ứng; không đếm health check |
| `denyRatio` | `denyCount / attemptCount` nếu attemptCount > 0 | Cần minimum attempts |
| `distinctDeniedResources` | Số resource fingerprint khác nhau có DENY | Hữu ích tìm BOLA |
| `distinctDeniedActions` | Số action khác nhau bị DENY | Hữu ích tìm BFLA |
| `highRiskDenyCount` | DENY trên action do service catalog đánh dấu high-risk | Không do client chọn |
| `crossTenantDenyCount` | DENY với mismatch do trusted PIP xác minh | High-confidence nếu fact chính xác |
| `deniesPerMinute` | Deny count / window duration | Phát hiện burst |
| `burstChange` | So với baseline cùng actor/role/time window | Có thể có false positive khi deploy |
| `concurrentSources` | Số thiết bị/session/nguồn đáng tin khác nhau | NAT/proxy/roaming làm suy luận IP yếu |

**Không dùng ratio khi mẫu quá nhỏ**: 1 DENY/1 attempt = 100% nhưng thường chưa có ý nghĩa. Một threshold minh họa có thể yêu cầu ít nhất 30 attempt và 25 DENY trước khi xét ratio 80%.

## 9. Các quy tắc phát hiện minh họa

Đây là **mức khởi đầu cho môi trường lab**, cần hiệu chỉnh bằng dữ liệu và độ nhạy thực tế:

| Quy tắc | Cửa sổ / điều kiện | Ý nghĩa | Mức ứng viên |
| --- | --- | --- | --- |
| **R1 – Resource sweep** | ≥ 15 attempts và ≥ 12 denied resources khác nhau trong 5 phút cùng actor+tenant+action | Có thể đang dò BOLA | Medium |
| **R2 – Deny burst** | ≥ 30 attempts, ≥ 25 DENY, denyRatio ≥ 0,80 trong 10 phút | Deny chiếm áp đảo | Low/Medium |
| **R3 – Privileged probing** | ≥ 3 DENY với high-risk action trong 10 phút | Thử quyền nhạy cảm | High |
| **R4 – Trusted tenant mismatch** | Một hoặc nhiều cross-tenant DENY có facts đáng tin, ưu tiên khi nhạy cảm | Có thể thử vượt tenant | High, cần triage |
| **R5 – Post-revoke retry** | ≥ 5 DENY `SESSION_REVOKED` trong 5 phút, cùng session | Token/session stale hoặc tiếp tục thử | Medium |
| **R6 – Deny + suspicious effect** | `decision=DENY` nhưng effect đã commit/deliver | **Lỗi enforcement nghiêm trọng**, cần incident | Critical |

Không áp dụng mọi ngưỡng nguyên xi cho mọi actor. Worker batch chạy migration có thể sinh hàng nghìn DENY hợp lệ nếu dữ liệu ACL cũ; một user mới gặp bug UI cũng tạo burst. R4 không nhất thiết tự chứng minh ác ý vì URL chứa tenant sai có thể do bookmark hoặc client bug. R6 khác các rule khác: **đây là bằng chứng có side effect trái với quyết định** và phải ưu tiên kỹ thuật/security ngay, không chờ đủ 30 request.

**Mọi cảnh báo cần giải thích được:** quy tắc, actor/tenant/action, time window, counts/distinct, policy version, evidence reference và độ tin cậy, thay vì chỉ ghi “Suspicious 403”.

## 10. Từ PEP đến collector: trust boundary của telemetry

Alerting thất bại nếu kẻ tấn công có thể tự tạo, sửa hoặc xóa event hoặc nếu một service ghi `userId` từ request body như thể đã xác minh.

| Giai đoạn | Kiểm tra cần có | Hành vi khi sai |
| --- | --- | --- |
| **PEP/PDP** | Principal đã verify, action server mapping, resource/tenant trusted facts, result thực tế | Không dùng client fields làm authoritative |
| **Event emitter** | EventId, requestId, decision và outcome, schema version, source service | Ghi sau decision; tách outcome nếu chưa biết |
| **Transport** | mTLS hoặc signed producer identity, topic ACL, encryption in transit | Chặn nguồn không tin cậy |
| **Collector** | Schema validation, allowed source, source-to-service binding, quotas | Reject/quarantine malformed/untrusted event |
| **Normalizer** | Chuẩn hóa action/reason, timezone, resource fingerprint, redaction | Không trả raw secrets sang detector/SIEM |
| **Deduplicator** | Event ID + source + schema/tenant scope, retained TTL | Một delivery lặp không nhân đôi count |
| **Detector** | Sliding window, baseline, policy context, thresholds | Không dùng log tự khai như decision |
| **Alert coordinator** | Alert key, cooldown, escalation, evidence, routing | Không spam SOC |

### Tín hiệu nguyên gốc và tín hiệu suy luận

Một field như `resourceTenantMismatchVerified=true` chỉ đáng tin khi documents-service **đã nạp tenant thật của object** và membership actor từ nguồn có thẩm quyền. Ngược lại, `request.pathTenantId=South` do caller tự nhập chỉ là **giá trị được yêu cầu**; nếu không có resource thật hoặc lookup không xác minh được tenant, không nên gắn nhãn “cross-tenant confirmed”.

Nếu service cố ý không lookup đối tượng để ngăn enumeration, collector không được suy tenant thật từ một ID không tồn tại. Có thể phát hiện **cross-tenant path probing** riêng với độ tin cậy thấp hơn, không gộp vào verified mismatch.

### Cách ghi event đủ bền

Với action ghi quan trọng, có thể dùng **transactional outbox**: cùng transaction business record hoặc authorization audit intent, ghi event bền vững rồi relay đưa sang stream. Đối với quyết định DENY không phát sinh business transaction, event có thể vào audit pipeline chịu tải riêng; vẫn phải đánh giá yêu cầu durability, retry, backpressure và outage.

**Không được đổi DENY thành PERMIT vì audit queue đầy**. Với một số hành động rủi ro cao, policy có thể buộc **audit durable trước commit**; nếu audit không khả dụng, fail closed. Với read thông thường, có thể dùng buffered/async telemetry nhưng cần giám sát mất log và nêu rõ giới hạn.

## 11. Chuẩn hóa sự kiện và dữ liệu nhạy cảm

Ví dụ TypeScript sau chỉ dùng mô hình minh họa, **không phải SDK/production code hoàn chỉnh**.

```ts
type AuthzEffect = "PERMIT" | "DENY" | "INDETERMINATE";
type ExecutionOutcome =
  | "blocked" | "read" | "committed" | "delivered"
  | "failed" | "not-executed";
type PrincipalType = "user" | "workload";
type Action =
  | "document:read" | "document:update"
  | "document:delete" | "document:export"
  | "tenant:grant-role" | "audit:purge"
  | "payment:refund";
type ReasonCode =
  | "OBJECT_ACL_DENIED"
  | "TENANT_BOUNDARY_DENIED"
  | "ACTION_PERMISSION_DENIED"
  | "FIELD_ACCESS_DENIED"
  | "SESSION_REVOKED"
  | "CONTEXT_REQUIREMENT_FAILED"
  | "POLICY_EVALUATION_FAILED"
  | "ALLOWED";

type TrustedAuthzEvent = {
  eventId: string;
  requestId: string;
  producerService: string;
  actorId: string;
  principalType: PrincipalType;
  tenantId: string;
  action: Action;
  resourceType: string;
  resourceFingerprint: string | null;
  effect: AuthzEffect;
  reasonCode: ReasonCode;
  policyVersion: string;
  eventTimeMs: number;
  // Chỉ true khi resource tenant và actor membership đã
  // được đối chiếu qua trusted PIP/DB.
  resourceTenantMismatchVerified: boolean;
  sessionFingerprint: string | null;
  sourceNetworkBucket: string | null;
  executionOutcome: ExecutionOutcome;
  sideEffectCommitted: boolean;
};

type CollectorEnvelope = {
  authenticatedProducerId: string;
  ingestTimeMs: number;
  schemaVersion: 1;
  payload: TrustedAuthzEvent;
};

const HIGH_RISK_ACTIONS = new Set<Action>([
  "document:delete", "document:export",
  "tenant:grant-role", "audit:purge", "payment:refund",
]);
const ALLOWED_SERVICES = new Set(["documents-api", "payments-api"]);
```

**Không coi `TrustedAuthzEvent` là trusted chỉ vì đặt tên type như vậy.** Nó chỉ trở nên đáng tin **sau khi** transport/collector xác minh producer, binding producer-service, schema, tenant/resource sources và các field bắt buộc; TypeScript compile-time không xác minh JSON bên ngoài.

### 11.1. Minimize trước khi đẩy sang SIEM

- **Không thu raw Authorization/Cookie**, signed URL, API key, document body hoặc stacktrace đầy đủ.
- **Không log full URL** khi route có ID, email hoặc query string nhạy cảm; ưu tiên route template và fingerprint.
- **Không dùng SHA-256 đơn thuần** cho email/ID có không gian dự đoán nhỏ: dễ brute force dictionary. Dùng keyed HMAC với key management/rotation và tenant-scoped domain separation khi hợp lý.
- **Không dùng nguyên IP làm danh tính**: IP có thể là NAT/proxy/VPN; có thể lưu bucket/derived feature có TTL để giảm rủi ro privacy.
- **ReasonCode và severity** là thông tin nội bộ có thể tiết lộ ACL; phân quyền dashboard/audit.
- **Dataset cho security telemetry** có retention, lawful basis, access control, encryption và audit riêng; không mặc nhiên giữ vô hạn.

### 11.2. Kiểm chứng producer, không tin X-Forwarded-For

Nếu gateway chịu trách nhiệm giải mã source IP, service chỉ chấp nhận thông tin từ **trusted proxy chain đã cấu hình**, strip các header `Forwarded`/`X-Forwarded-For` do internet client tự thêm. Với non-browser workload, binding mTLS/service token quan trọng hơn IP. Alert dựa trên IP tự khai có thể dẫn đến **false attribution** và block nhầm người khác.

## 12. Event validation trước khi đếm

Ví dụ collector-side pseudocode:

```ts
// Helpers như verifyProducerBinding, schemaV1Validate,
// durableDedupStore, hmacResourceKey được implement bên ngoài.
async function normalizeTrustedAuthorizationEvent(
  incomingBytes: Uint8Array,
  transportIdentity: VerifiedWorkloadIdentity,
  nowMs: number
): Promise<CollectorEnvelope | null> {
  if (!Number.isSafeInteger(nowMs) || nowMs < 0) return null;
  if (incomingBytes.byteLength > MAX_AUDIT_EVENT_BYTES) {
    await auditRejectedTelemetrySafely("EVENT_TOO_LARGE");
    return null;
  }
  const parsed = parseAuthorizationEventJsonStrict(incomingBytes);
  if (!parsed.ok || !schemaV1Validate(parsed.value)) {
    await auditRejectedTelemetrySafely("SCHEMA_INVALID");
    return null;
  }
  const e = parsed.value;
  if (!verifyProducerBinding({
    transportIdentity,
    producerService: e.producerService,
    declaredSchema: 1,
  })) {
    await auditRejectedTelemetrySafely("UNTRUSTED_PRODUCER");
    return null;
  }
  if (!ALLOWED_SERVICES.has(e.producerService) ||
      !isCanonicalServerAction(e.action) ||
      !isCanonicalReasonCode(e.reasonCode) ||
      !validOpaqueId(e.eventId) ||
      !validOpaqueId(e.actorId) ||
      !validOpaqueId(e.tenantId) ||
      !validEventTime(e.eventTimeMs, nowMs)) {
    await auditRejectedTelemetrySafely("EVENT_FIELDS_INVALID");
    return null;
  }

  // Event ID cùng source/tenant có unique storage để at-least-once
  // delivery không đếm nhiều lần. Hợp đồng duplicate TTL phải phủ
  // thời gian tối đa event được phép replay.
  const inserted = await durableDedupStore.tryInsert({
    producerService: e.producerService,
    tenantId: e.tenantId,
    eventId: e.eventId,
  });
  if (!inserted) return null; // Duplicate hợp lệ.

  // Không forward untrusted/free-form header, raw URL hoặc payload.
  const safeEvent = projectCanonicalAuthzEvent(e);
  return {
    authenticatedProducerId: transportIdentity.id,
    ingestTimeMs: nowMs,
    schemaVersion: 1,
    payload: safeEvent,
  };
}
```

**Chú ý atomicity:** Ví dụ tách dedup và forwarding để dễ đọc. Triển khai thật phải ghi **dedup state và accepted event** theo một giao thức bền vững/idempotent; nếu ghi dấu “đã thấy” rồi crash trước khi phát sang detector, event có thể mất vĩnh viễn. Có thể đặt unique constraint trên event store và phát từ outbox/stream đã commit; không coi helper `tryInsert` đơn lẻ là transaction end-to-end.

**Đồng hồ:** `eventTimeMs` do service tin cậy tạo, nhưng có thể bị skew. Collector cần bounded skew, late-event policy và ingest timestamp từ chính collector, không dùng timestamp HTTP do client truyền. Các cửa sổ phát hiện có thể tính theo **ingest time** cho simplicity và dùng event time/watermark cho hệ thống có lateness được quản lý.

## 13. Gom nhóm và cửa sổ thời gian

### Key và aggregation scopes

Không chỉ có một nhóm duy nhất:

| Group key | Tín hiệu chủ yếu |
| --- | --- |
| `actor + tenant + action` | BOLA sweep, deny burst với cùng action |
| `actor + tenant` | Chuỗi thử nhiều high-risk actions (BFLA) |
| `actor + session` | Tiếp tục request sau revoke |
| `tenant + action + source cohort` | Nhiều principal dò cùng endpoint, có thể credential abuse |
| `resource + tenant + actor cohort` | Nhiều principal thử một tài nguyên restricted |
| `service + policy version + action` | Policy rollout bug và global DENY spike |

**Scope của nhóm phải có tenant** ở đâu có thể; nếu một actor thuộc nhiều tenant, không gộp quyền và mức bình thường của North/South một cách vô thức. Với global SOC view, có thể correlate xuyên tenant qua **security-only service** được ủy quyền, không đưa raw cross-tenant actor/resource vào dashboard tenant admin.

### Sliding window đúng nghĩa

Ở thời điểm T, cửa sổ 5 phút chứa những event hợp lệ có `ingestTimeMs` trong `(T - 5 phút, T]`. Mỗi event **đã được deduplicate**, và 10 phút phải được tính độc lập hoặc bằng state đủ dài:

```text
T = 10:10:00
Window 5m:  (10:05:00, 10:10:00]
Window 10m: (10:00:00, 10:10:00]

PERMIT: tính vào attemptCount
DENY:   tính vào attemptCount và denyCount
INDETERMINATE: không trộn vào DENY ratio
AUTHN_FAILED: tuyến phát hiện xác thực riêng
```

Với dữ liệu trễ/đảo thứ tự cần rõ watermark và late-event xử lý ra sao. Một detector real-time có thể cảnh báo sớm bằng processing time và **điều chỉnh/annotate** khi event muộn xuất hiện; không lặng lẽ làm lại severity với timestamp client. Cho số lượng lớn, dùng stream processor có state TTL, partitioning, backpressure và persisted state thay vì in-memory array vô hạn.

## 14. Mô hình TypeScript: feature windows và rule detector

Thay vì viết một vòng lặp đếm HTTP 403, đầu vào của rule engine là **window summary đã tính từ trusted normalized stream**. Mọi summary phải có provenance, metric definitions và khóa group.

```ts
type WindowFeatures = {
  attempts: number;          // PERMIT + DENY
  denies: number;
  distinctDeniedResources: number;
  distinctDeniedActions: number;
  highRiskDenies: number;
  verifiedCrossTenantDenies: number;
  revokedSessionDenies: number;
};
type DetectionSnapshot = {
  actorId: string;
  principalType: PrincipalType;
  tenantId: string;
  action: Action | "MULTIPLE";
  fiveMinute: WindowFeatures;
  tenMinute: WindowFeatures;
  asOfMs: number;
  policyVersion: string;
  evidenceEventIds: readonly string[]; // ID đã giới hạn, không raw payload.
  verifiedEnforcementViolation: boolean;
};
type Severity = "low" | "medium" | "high" | "critical";
type AlertCandidate = {
  ruleId: string;
  severity: Severity;
  confidence: "low" | "medium" | "high";
  evidence: readonly string[];
  explanation: string;
};

function validNonnegative(n: unknown): n is number {
  return typeof n === "number" && Number.isSafeInteger(n) && n >= 0;
}
function validFeatures(w: WindowFeatures): boolean {
  return Object.values(w).every(validNonnegative) &&
    w.denies <= w.attempts &&
    w.distinctDeniedResources <= w.denies &&
    w.distinctDeniedActions <= w.denies &&
    w.highRiskDenies <= w.denies &&
    w.verifiedCrossTenantDenies <= w.denies &&
    w.revokedSessionDenies <= w.denies;
}
function detectUnusualDenials(
  s: DetectionSnapshot
): AlertCandidate[] {
  if (!validFeatures(s.fiveMinute) ||
      !validFeatures(s.tenMinute) ||
      !validNonnegative(s.asOfMs)) return [];

  const five = s.fiveMinute;
  const ten = s.tenMinute;
  const candidates: AlertCandidate[] = [];
  if (five.attempts >= 15 &&
      five.distinctDeniedResources >= 12) {
    candidates.push({
      ruleId: "R1_RESOURCE_SWEEP",
      severity: "medium",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Nhiều resource khác nhau bị DENY trong 5 phút",
    });
  }
  if (ten.attempts >= 30 && ten.denies >= 25 &&
      ten.denies / ten.attempts >= 0.80) {
    candidates.push({
      ruleId: "R2_DENY_BURST",
      severity: "medium",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Tỷ lệ DENY cao với mẫu đủ lớn",
    });
  }
  if (ten.highRiskDenies >= 3) {
    candidates.push({
      ruleId: "R3_PRIVILEGED_PROBING",
      severity: "high",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Nhiều lần thử action nhạy cảm bị DENY",
    });
  }
  if (ten.verifiedCrossTenantDenies >= 1) {
    candidates.push({
      ruleId: "R4_VERIFIED_TENANT_MISMATCH",
      severity: "high",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Trusted PIP xác nhận vượt tenant boundary",
    });
  }
  if (five.revokedSessionDenies >= 5) {
    candidates.push({
      ruleId: "R5_REVOKED_SESSION_RETRIES",
      severity: "medium",
      confidence: "medium",
      evidence: s.evidenceEventIds,
      explanation: "Session đã revoke vẫn tiếp tục gửi request",
    });
  }
  if (s.verifiedEnforcementViolation) {
    candidates.push({
      ruleId: "R6_DENY_WITH_SIDE_EFFECT",
      severity: "critical",
      confidence: "high",
      evidence: s.evidenceEventIds,
      explanation: "DENY nhưng PEP/DB/outbound đã có side effect",
    });
  }
  return candidates;
}
```

### Tại sao thiết kế này dễ kiểm thử?

- Hàm pure: cùng `DetectionSnapshot` trả cùng ứng viên cảnh báo, không gọi HTTP hoặc thay IAM.
- Chỉ dùng summary từ **trusted stream**, không dùng `clientClaimedDeniedCount`.
- Kiểm số đếm hợp lệ và mẫu số tránh chia cho 0.
- R1 dùng số resource denied **khác nhau**; R2 có floor của attempt/deny.
- R3 tổng hợp theo actor+tenant trên **nhiều action nhạy cảm**; R4 dựa verified mismatch.
- R6 đòi **đối chiếu evidence của decision và execution**, không chỉ vì response 403.

**Điểm cần implement ngoài hàm:** Tạo cửa sổ/group đúng, xác minh source và freshness của evidence, xử lý duplicate, phân biệt actor vs session vs workload, baseline tuning, rule suppression và routing SOC. Một hàm return `[]` khi input invalid **không được che mất sự cố telemetry**: collector cần phát **data-quality/security-pipeline alert** riêng.

## 15. Aggregator, data integrity và ngăn chính detector bị lừa

Một bộ aggregate production cần các bất biến:

1. **Đếm cả PERMIT và DENY** trong `attemptCount`; chỉ đếm DENY cho numerator.
2. **Không dùng HTTP status làm effect** hoặc status 404 làm bằng chứng thiếu quyền.
3. **Distinct** là resource keys sau normalize/HMAC, không raw URL query.
4. **Unique event** theo nguồn + eventId và durable state; một retry của event producer không làm nhân số.
5. **Group rõ**: actor+tenant+action cho R1/R2; actor+tenant cho R3/R4; actor+session cho R5.
6. **Time window đúng**: 5 phút/10 phút tính bằng trusted collector time, xử lý event muộn và retention.
7. **Schema/canonicalization**: unknown action, invalid reason, empty tenant, thiếu source identity không được gán mặc định vào group của actor hợp lệ.
8. **Resource mismatch** chỉ true nếu trusted authorization facts chứng minh, không do client body tự khai.
9. **Bound state**: giới hạn số groups/events/evidence IDs trong memory, dùng partition/quota/backpressure, không bỏ logs nhạy cảm âm thầm.
10. **Không để baseline tự bị poisoning** bởi request bất thường; version/suppression của rule phải được review.

### Ví dụ thuật toán tạo summary (pseudocode)

```ts
function summarizeWindow(
  events: readonly CollectorEnvelope[],
  fromExclusiveMs: number,
  toInclusiveMs: number
): WindowFeatures {
  const relevant = events.filter(e =>
    e.ingestTimeMs > fromExclusiveMs &&
    e.ingestTimeMs <= toInclusiveMs &&
    (e.payload.effect === "PERMIT" ||
     e.payload.effect === "DENY")
  );
  const denied = relevant.filter(e => e.payload.effect === "DENY");
  const fingerprints = denied
    .map(e => e.payload.resourceFingerprint)
    .filter((id): id is string => !!id);
  return {
    attempts: relevant.length,
    denies: denied.length,
    distinctDeniedResources: new Set(fingerprints).size,
    distinctDeniedActions: new Set(
      denied.map(e => e.payload.action)
    ).size,
    highRiskDenies: denied.filter(e =>
      HIGH_RISK_ACTIONS.has(e.payload.action)
    ).length,
    verifiedCrossTenantDenies: denied.filter(e =>
      e.payload.resourceTenantMismatchVerified === true
    ).length,
    revokedSessionDenies: denied.filter(e =>
      e.payload.reasonCode === "SESSION_REVOKED"
    ).length,
  };
}
```

**Hạn chế cố ý:** Hàm trên giả định `events` đã **được xác minh, deduplicated, có scope grouping giống nhau, bounded window**. Không dùng nguyên mảng event toàn hệ thống để tổng hợp một actor; production cần partitioned stream state. Một snapshot dùng cho R1/R2 có key actor+tenant+action; snapshot R3 phải dùng key actor+tenant với action=`MULTIPLE`. Không lấy `highRiskDenies` của riêng một low-risk action rồi tưởng đó là tổng nhiều action.

## 16. Từ rule candidate sang alert có thể xử lý

Rule detector trả **candidate**, chưa phải một incident đã xác minh. Cần **alert coordinator** trước khi tạo ticket hoặc gọi SOC.

```mermaid
flowchart LR
    A[Verified decision events] --> B[Window + baseline]
    B --> C[Rule candidates]
    C --> D[Confidence/context enrichment]
    D --> E{Suppression / existing case?}
    E -->|Duplicate| F[Update existing alert evidence]
    E -->|New| G[Create scoped alert]
    F --> H{Escalate?}
    G --> H
    H --> I[Notify SOC / case queue]
    I --> J[Human triage]
    J --> K[Investigate + safe response]
```

### Các trường alert tối thiểu

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| `alertId` | `alert-0038` | Reference cho case |
| `ruleId` | `R1_RESOURCE_SWEEP` | Quy tắc cụ thể |
| `severity/confidence` | medium/medium | Ưu tiên, không phải phán quyết |
| `actorFingerprint` | `actor-hmac-21` | Tra actor qua quy trình phân quyền |
| `tenantId` | North | Phạm vi điều tra |
| `action/resourceType` | document:read/document | Ngữ cảnh |
| `firstSeen/lastSeen` | cửa sổ thời gian chuẩn UTC | Dựng timeline |
| `attempts/denies/distinct` | 27/25/21 | Bằng chứng định lượng |
| `policyVersion` | documents-authz-v104 | Kiểm tra rollout |
| `evidenceEventIds` | 5-20 event IDs | Truy ngược audit, không raw payload |
| `alertState` | open/triaging/resolved | Workflow |
| `suppression/relatedCaseId` | liên kết thay vì tạo trùng | Chống alert fatigue |

### Độ tin cậy không giống mức độ nghiêm trọng

**Severity** đánh giá hậu quả có thể xảy ra và nhu cầu xử lý; **confidence** đánh giá độ mạnh của bằng chứng. Một lần thử `tenant:grant-role` có thể **high potential impact** nhưng **low confidence** rằng đó là tấn công (có thể do UX). Một `DENY nhưng write thật được commit` có severity critical và confidence cao **nếu đã được join với execution record đáng tin**.

Nên công bố hai trục thay vì ép một số score không giải thích được. Có thể tăng severity khi có tài nguyên restricted, action destructive, dấu hiệu data export/commit bất thường, nhiều source/session hoặc confirmed enforcement failure.

## 17. Deduplication, cooldown và chống alert storm

Một actor có thể tạo 500 DENY cùng rule trong 1 phút. SOC thường không cần 500 ticket; cần **một alert cập nhật** với số đếm/timeline.

### Alert key

Ví dụ key nội bộ:

```text
dedupeScope = hash(
  ruleId,
  actorFingerprint,
  tenantId,
  actionOrActionFamily,
  resourceType,
  caseTimeBucket
)
```

Với R1, nhóm theo actor+tenant+action/resource type. Với R3, nhóm actor+tenant+privileged-action-family. Với R6, nên correlation theo **requestId/operationId cụ thể** chứ không gộp hai security enforcement failures không liên quan thành một “deny burst”.

**Không dedupe vĩnh viễn**: nếu activity quay lại sau một khoảng yên tĩnh hoặc mức độ tăng, cần case mới hoặc re-open case cũ theo chính sách. Alert key phải tránh lộ raw actor/resource trong log/URL và phải chống trùng giữa nhiều detector replicas.

### Coordinator pseudocode

```ts
// PSEUDOCODE: atomic database/upsert + queue gửi notification bên ngoài.
async function coordinateSecurityAlert(
  snapshot: DetectionSnapshot,
  candidate: AlertCandidate
) {
  if (!isTrustedDetectionSnapshot(snapshot) ||
      !isKnownRuleId(candidate.ruleId)) {
    return { action: "rejected-input" };
  }
  const tenantId = snapshot.tenantId;
  const dedupeKey = deriveScopedAlertKey({
    tenantId,
    actorId: snapshot.actorId,
    action: snapshot.action,
    ruleId: candidate.ruleId,
    timeBucket: bucketForRule(candidate.ruleId, snapshot.asOfMs),
  });

  const result = await alertStore.upsertAtomically({
    dedupeKey,
    tenantId,
    actorReference: pseudonymizeActor(snapshot.actorId, tenantId),
    ruleId: candidate.ruleId,
    severity: candidate.severity,
    confidence: candidate.confidence,
    evidenceEventIds: limitEvidenceIds(
      snapshot.evidenceEventIds, 20
    ),
    asOfMs: snapshot.asOfMs,
    policyVersion: snapshot.policyVersion,
    // Atomic upsert cập nhật count/evidence và chỉ enqueue notify
    // nếu new, escalated hoặc re-open theo cooldown contract.
  });

  if (result.notify) {
    await enqueueSocNotificationViaOutbox({
      alertId: result.alertId,
      tenantId,
      severity: result.severity,
      reason: candidate.ruleId,
    });
  }
  return { action: result.created ? "created" : "updated",
    alertId: result.alertId };
}
```

Trong production, **alert store upsert và notification outbox** nên đồng transaction hoặc có reconciliation. Nếu lưu alert thành công nhưng gửi notification fail, không được mất cảnh báo hoặc gửi vô hạn; relay retry theo alert ID, notification receiver idempotent. Nếu alert tăng từ medium lên critical trong cooldown, **không được suppress escalation**.

### Rate limit hợp lý

- Giới hạn số **notification** gửi cho SOC theo rule/tenant/actor, không vứt toàn bộ raw audit evidence.
- Dùng **per-rule quotas**, burst allowance và severity priority; critical không bị throttle như low.
- Khi flood quá ngưỡng, có thể gom thành **aggregated storm alert** và giữ thống kê nguồn.
- Giới hạn cardinality (nhiều actor/resource IDs) bằng state store partition/quota; cần riêng tín hiệu `detector-degraded` khi phải drop.
- Đừng để một tenant cố tình tạo alert flood làm che khuất cảnh báo của tenant khác; isolation theo tenant và phân bổ capacity.

## 18. False positive: phân biệt bug, UX và probing

| Tình huống | Vì sao nhiều DENY nhưng không chắc là tấn công? | Cách đánh giá |
| --- | --- | --- |
| Frontend mới gọi action chưa có quyền hàng loạt | UI permission probing hợp lệ nhưng thiết kế kém | So với deploy timestamp, app version, action family |
| IAM/ACL migration | Quyền thay đổi diện rộng, nhiều user bị từ chối | Kiểm change window, policy version, migration health |
| Batch job retry cùng record lỗi | DenyCount cao nhưng distinct resource thấp | So idempotency key, job ID, retry schedule |
| User mở bookmark tài liệu đã bị thu hồi | Một vài DENY sau revoke | Xem session/device/time và có tiếp tục probe không |
| Role mới không tương thích app cũ | Deny spike theo role/version | So rollout cohort, device/app version |
| Incident response cố ý kiểm boundary | Tester được ủy quyền đang chạy negative tests | Change ticket/test principal, allowlist **có TTL** và audit |
| Tenant lớn với API nhiều traffic | Số DENY tuyệt đối cao | Dùng ratio, per-role/action baseline và minimum sample |
| User MFA chưa đủ | Context deny trước khi step-up | Correlate step-up challenge/success |

**Không “whitelist toàn bộ security tester” vô thời hạn**. Test principals nên có tag tin cậy, phạm vi action/tenant/time hợp lệ, không bị loại khỏi raw audit. Có thể suppress notification cho test đã phê duyệt nhưng vẫn giữ chứng cứ; một tester bị chiếm tài khoản vẫn có thể gây sự cố.

### Chỉ số chất lượng detector

- **Precision / false-positive rate**: bao nhiêu alert thực sự cần điều tra, có nhãn đủ tin cậy?
- **Recall / missed incidents**: sự cố đã xác minh có bị bỏ qua không?
- **Time-to-detect**: từ hành vi đến alert có ích.
- **Time-to-triage / close**: SOC có xử lý kịp không?
- **Alert volume** theo tenant/rule/severity và thời điểm deploy.
- **Data completeness**: tỷ lệ mất event, duplicate, invalid schema và late events.
- **Coverage**: bao nhiêu authorization PEP paths đã emit decision/outcome đúng.

Không đánh giá chất lượng chỉ bằng “số alert giảm” vì có thể detector đang mất telemetry, bị suppress quá mức hoặc bỏ qua high-risk paths.

## 19. Tương quan với tín hiệu khác

DENY bất thường có thể là một phần của chuỗi lớn hơn:

```text
Authentication:
  nhiều lần 401 / failed login / token refresh bất thường

Authorization:
  nhiều DENY object khác nhau / thử action đặc quyền

Execution:
  PERMIT bất thường / export job / data transfer / role grant

Security posture:
  MFA reset / session revoke / role change / policy rollout
```

Correlate bằng **trusted actor/session/workload identifier, requestId/traceId, tenant, action, resource fingerprint và thời gian**. Tuy nhiên:

- 401/login failures thuộc **authn telemetry**, không thay denominator của denyRatio.
- Export lớn có thể hợp lệ; cần kiểm actor, resource và policy.
- Cùng IP không đủ kết luận cùng user (NAT/proxy/VPN).
- Cùng user trên nhiều device không đủ kết luận account bị compromise.
- Nhiều principal thử cùng restricted resource có thể chỉ là link hỏng được chia sẻ, không mặc nhiên coordinated attack.

**Một security alert tốt giúp con người kiểm chứng giả thuyết**, không xây câu chuyện tấn công chỉ từ correlation yếu.

## 20. R6: phát hiện DENY nhưng side effect đã xảy ra

Đây là một loại tín hiệu **khác** với probing. Ví dụ PEP trả `FORBIDDEN` nhưng DB row đã bị sửa, queue job đã được publish hoặc sensitive data đã được gửi.

```mermaid
sequenceDiagram
    actor C as Client
    participant API as Service PEP
    participant PDP as PDP
    participant DB as DB / Outbox
    participant AUD as Audit correlator
    C->>API: PATCH order O17
    API->>PDP: authorize order:update
    PDP-->>API: DENY
    API-->>C: 403 Forbidden
    Note over DB: Bất thường nếu DB vẫn commit
    DB-->>AUD: transaction.committed (same requestId)
    API-->>AUD: authz.decision DENY (same requestId)
    AUD->>AUD: Correlate operation/resource/transaction
    AUD-->>AUD: Critical enforcement violation candidate
```

**Điều kiện để gọi là verified violation:**

1. Decision `DENY` và execution outcome đến từ **nguồn đã xác minh**.
2. Chúng gắn với **cùng operation/action/resource/tenant/transaction**, không chỉ giống requestId bị tái sử dụng.
3. Outcome là **side effect thật đã commit/deliver** sau decision hoặc trái với guard, không phải audit intent/attempt chưa commit.
4. Có quy tắc cho operation nhiều bước: một sub-action được PERMIT và sub-action khác DENY không thể bị gộp sai.
5. Correlator tính đến retries, duplicate events, out-of-order và cancellation.

Nếu mới chỉ có `decision=DENY` và response 403, **chưa được khẳng định side effect đã commit**. Nếu thấy nghi ngờ, tạo alert `potential-enforcement-mismatch` độ tin cậy thấp hơn và yêu cầu xác minh DB/outbox/storage/delivery; chỉ dùng nhãn verified khi bằng chứng đầy đủ.

### Chặn từ gốc quan trọng hơn chỉ cảnh báo

Với write, dùng service-level PEP, authorization trước side effect, tenant-scoped SQL/CAS và transaction revalidation tại commit. Với event/worker, kiểm quyền ở producer và **consumer execution**, không dùng stale role trong message. Không dùng alerting để bù cho một lỗ hổng đã biết tại enforcement point.

## 21. Phân quyền xem và xử lý security alerts

Security alert cũng có dữ liệu nhạy cảm: actor, tenant, resource fingerprint, request pattern, policy reason, device/session info. Do đó:

| Principal | Quyền tối thiểu gợi ý | Không tự được |
| --- | --- | --- |
| Tenant admin North | Xem summary alert của North theo policy | Xem actor/resource của South |
| SOC analyst | Xem alerts theo tenant/queue được phân công | Export toàn bộ raw user telemetry |
| Incident responder | Enrich event IDs, mở investigation, đề xuất containment | Revoke session không cần approval khi policy yêu cầu |
| Security engineer | Tuning detection rule và validation | Bỏ audit/disable detector không review |
| Platform SRE | Xem health/backpressure/loss metrics | Xem raw sensitive alert payload nếu không cần |
| Auditor | Đọc lịch sử quyết định và xử lý case | Sửa/xóa audit đã ghi |

**Không trả raw resource ID/PII trong notification email/chat**. Link vào dashboard có kiểm authorization riêng, với tenant scope, expiring access và immutable audit. Khi SIEM tập trung chứa dữ liệu nhiều tenant, kiểm quyền đọc theo tenant, purpose và role; không coi “đã có quyền SOC” là được chia sẻ toàn bộ cho mọi developer.

### Quyền thay đổi detection rule

Việc sửa ngưỡng hoặc suppress rule có thể vô hiệu hóa giám sát. Nên yêu cầu role riêng `security-rule:update`, code review/approval, ticket, version, canary, expiration và audit. Không cho người đang bị alert tự điều chỉnh rule để che dấu hành vi.

## 22. Điều tra theo runbook

Một quy trình triage nên làm theo trình tự có thể kiểm chứng:

1. **Xác minh provenance của alert**: rule ID, emitter/collector status, policy version, evidence IDs, dedupe/late-event rate.
2. **Xác định scope**: tenant, actor/workload, action, resource type, session/source, time window; không suy danh tính thật từ IP.
3. **Đọc timeline**: sự kiện bắt đầu khi nào, số DENY/attempts/distinct resources, burst/rate và severity.
4. **Đối chiếu change**: deploy UI/API, policy bundle rollout, IAM/ACL migration, session revoke, maintenance hoặc test được phép.
5. **Kiểm tra tài nguyên**: object có tồn tại không, actor có đúng tenant/ACL không, action có high-risk không; không cho người triage vượt quyền theo ngẫu hứng.
6. **Xem tác động thật**: có PERMIT/export/write/queue/delivery nào trong chuỗi không? Evidence từ DB/outbox/storage/job/audit.
7. **Đánh giá confidence**: bug vận hành, user mistake, automation lỗi, misconfiguration hay probing có chủ đích? Ghi rõ điều chưa biết.
8. **Chọn biện pháp** phù hợp rủi ro, có approval/rollback nếu làm thay đổi session/traffic hoặc dữ liệu.
9. **Lưu case notes và disposition**: true positive/false positive/benign authorized testing/unknown, linked change ticket và người phê duyệt.
10. **Hậu kiểm**: bổ sung negative tests, sửa PEP/ACL/policy hoặc tuning rule; đo tác dụng và đóng case khi đủ bằng chứng.

### Ví dụ quyết định

Nếu Bình có 30 DENY khi mở một trang do frontend mới gọi feature-gate sai, triage có thể xác nhận app version/deploy và yêu cầu đội frontend sửa. Nếu Bình thử 45 document IDs rồi request `tenant:grant-role` từ session lạ, SOC nên ưu tiên xác minh account/session, khả năng impact và xem xét containment; không tự khẳng định “Bình là attacker”.

## 23. Phản ứng tự động và an toàn vận hành

Cảnh báo không nhất thiết dẫn đến khóa tài khoản. **Response** có thể theo mức:

| Mức | Hành động gợi ý | Rủi ro cần quản lý |
| --- | --- | --- |
| **Observe** | Ghi case, tăng sampling/monitoring | Tránh lưu PII không cần |
| **Investigate** | SOC review, correlate changes, hỏi service owner | Không truy cập dữ liệu ngoài quyền |
| **Step-up** | Yêu cầu xác thực bổ sung cho action rủi ro | Không tự coi chưa có MFA là tấn công |
| **Rate-limit** | Throttling theo actor/session/client theo policy | NAT/shared account, ảnh hưởng user hợp lệ |
| **Contain** | Revoke session/token, tạm khóa principal hoặc workload | Cần confidence/approval, rollback/appeal |
| **Fix** | Đóng route bypass, sửa object check, rollback policy lỗi | Thay đổi phải test và có owner |
| **Incident** | Tạo security incident khi có confirmed cross-tenant leak hoặc DENY+committed side effect | Không mất evidence/chain-of-custody |

**Không tự động revoke hoặc khóa tenant chỉ vì R1/R2 chạm ngưỡng**, đặc biệt trong môi trường nhiều tenant có production traffic. Một attacker có thể cố tình tạo DENY giả hoặc gây alert flood để làm gián đoạn tài khoản của người khác. Với action critical và chứng cứ strong, automation có thể kích hoạt một guard **đã được thiết kế, phê duyệt và kiểm thử riêng**, không phải detector tự có quyền quản trị rộng.

### Fail-safe khi hệ thống alerting hỏng

- Detector down: authorization PEP vẫn phải DENY/permit theo policy riêng; monitor `telemetry/alerting degraded`.
- SIEM unreachable: buffer/queue durable trong giới hạn, ưu tiên critical, không vứt im lặng.
- Rule engine quá tải: bounded queues/backpressure/partition per tenant, metric dropped events và escalation cho pipeline health.
- Event schema mới: quarantine hoặc versioned parser; không chuyển `unknown effect` thành PERMIT/valid DENY.
- Dedupe store lỗi: không tạo hàng nghìn alert; quản lý retry và loss mode minh bạch.
- Alert notification fail: alert case vẫn lưu bền vững, retry idempotent.
- Thay policy/threshold: ghi version và owner, không cho rollout phá khả năng phát hiện.

## 24. Bao phủ mọi entry point và anti-pattern phổ biến

### 24.1. Không chỉ có HTTP REST

| Entry point | DENY có thể xuất hiện ở đâu? | Điều cần quan sát |
| --- | --- | --- |
| **REST** | Controller/service/repository PEP | Action, object, tenant, field, response và side effect |
| **GraphQL** | Resolver cho field/mutation/query | Deny field/mutation riêng, không lấy HTTP 200 làm PERMIT |
| **gRPC** | Service/interceptor/handler | gRPC status `PERMISSION_DENIED` khác server decision audit |
| **WebSocket** | Handshake, subscribe, publish, fan-out | Không đếm mọi reconnect là BOLA; deny ở recipient delivery quan trọng |
| **Message/worker** | Consume/execute job, replay, DLQ | Actor gốc + workload, retryId và idempotency để không nhân denyCount |
| **Batch/export** | List/filter/download/generate file | Số dòng/field bị deny, deny scope và artifact side effect |
| **Admin CLI/internal tools** | Privileged operation/PDP | Verified workload/human actor, approval, reason, audit |
| **DB/row-level security** | Data-layer policy | Có tương quan với request, nhưng DB deny không luôn là PDP decision |
| **Gateway/WAF** | IP/CSRF/edge policy | Đưa vào edge/security telemetry riêng; không trộn mù với RBAC/ABAC DENY |

Với **GraphQL**, một request HTTP 200 có thể chứa nhiều field-level authorization errors; aggregator cần event-level semantics để không bỏ sót. Với **WebSocket**, một socket subscribe trái quyền có thể bị DENY nhưng delivery vẫn cần PEP ở thời điểm gửi. Với **worker**, queue có thể phát lại cùng job nhiều lần; nếu không dedupe, detector sẽ nhầm retry storm với nhiều ý đồ tấn công độc lập.

### 24.2. Anti-pattern và cách tránh

| Anti-pattern | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Alert mọi HTTP 403 | Nhiễu, dễ gây alert flood | Dùng trusted authz decision + window |
| Đồng nhất 401/403/404/5xx với DENY | Sai ý nghĩa, mất khả năng triage | Tách authn/authz/availability/response |
| Tin `userId` hoặc `tenantId` trong request body để ghi audit | Spoof actor hoặc gây alert người khác | Principal và tenant facts từ verifier/PIP |
| Tin raw `X-Forwarded-For` | Sai attribution/false block | Trusted proxy chain, IP là yếu tố phụ |
| Gộp mọi tenant vào cùng baseline không rõ scope | Tenant lớn áp đảo tenant nhỏ, lộ dữ liệu | Scope per tenant/role/action, SOC correlation riêng |
| Chỉ đếm denyCount | Batch retry bị nhầm probing | Distinct resources, ratio, reason, baseline |
| Chia ratio khi mẫu là 1 request | 100% nhưng vô nghĩa | Minimum attempts/denies |
| Chỉ xem HTTP status, bỏ GraphQL/WebSocket/worker | Mù các đường bypass | Instrument PEP ở từng entry point |
| Ghi log raw URL/body/token | Rò credential/PII | Pseudonymization, route template, HMAC |
| Dùng hash không key cho email | Dễ dictionary attack | Keyed HMAC và scope key |
| Metric label là raw user/resource ID | Cardinality/PII quá lớn | Bounded labels, audit reference riêng |
| Duplicate broker delivery làm tăng denyCount | Cảnh báo giả | Durable event dedup/idempotency |
| Detector lấy timestamp từ client | Window bị thao túng | Trusted collector time, late-event policy |
| Nhiều detector replica tạo nhiều ticket | SOC spam | Atomic alert upsert + dedupe key |
| Cooldown chặn critical escalation | Bỏ mất sự cố mới | Escalate on severity increase |
| Silence toàn bộ alert khi deployment | Che tấn công thật | Scoped, timed suppression có audit |
| Rule change không version/approval | Vô hiệu giám sát khó truy vết | Change control, canary, audit |
| Tự khóa user theo deny burst | Attacker có thể gây DoS cho user | Human triage, risk-based reversible response |
| Tự động quét raw resources khi triage | Vượt quyền, rò tenant | Scoped investigation PEP |
| Alert báo `attack confirmed` chỉ từ DENY | Gán sai ý định | Severity + confidence, evidence-based wording |
| Chỉ ghi decision, không ghi execution outcome | Không phát hiện DENY+commit | Audit commit/delivery correlation |
| Nhầm outbox `pending` thành committed data | Báo critical giả | Verify durable transaction outcome |
| Alert pipeline down mà không phát health alert | Mù giám sát | Separate telemetry coverage/lag/loss monitoring |
| Coi case alert đã đóng là bằng chứng PEP không lỗ hổng | Bỏ qua side effect hoặc coverage gap | Kiểm evidence về decision, DB/queue/delivery và PEP thực tế |

## 25. Ma trận kiểm thử Security alert cho deny bất thường

**Fixture mặc định:** Tenant North có Bình (viewer@North, reader ACL D42, không có quyền D43), Lan (owner D42, editor@North), Minh (operator@North không có `document:export` restricted). South có Hòa và D99 restricted. `documents-api` ghi trusted PEP/PDP event từ token đã verify, action server mapping, tenant/resource facts từ DB; collector verify source + schema, dedupe event ID; detector sử dụng quy tắc R1–R6 như mục 9. 5-minute và 10-minute windows dùng trusted ingest time. Nếu test không nói khác, policy/telemetry hoạt động, resource fingerprints ổn định trong tenant và audit không chứa raw payload.

| Ca | Tình huống | Kết quả cần kiểm |
| --- | --- | --- |
| 1 | Bình đọc D42 hợp lệ | `PERMIT`, không tăng denyCount |
| 2 | Bình đọc D43 một lần do click nhầm | `DENY` được audit nhưng không tự tạo incident |
| 3 | Bình đọc D43 20 lần vì retry UI | DenyCount cao, distinct resource=1; không kết luận R1 |
| 4 | Bình thử 12 tài liệu khác nhau, tổng 15 attempts trong 5m | R1 candidate nếu 12 DENY unique đã verify |
| 5 | Bình thử 11 tài liệu khác nhau trong 5m | R1 không kích hoạt theo ngưỡng minh họa |
| 6 | 12 tài liệu DENY nhưng chỉ có 14 attempts | R1 không kích hoạt (minimum sample) |
| 7 | 25 DENY trong 30 attempts/10m | R2 candidate, ratio ≥0,80 |
| 8 | 24 DENY trong 30 attempts/10m | R2 không kích hoạt vì denyCount dưới 25 |
| 9 | 29 attempts toàn DENY | R2 không kích hoạt do chưa đủ 30 attempts |
| 10 | 1 DENY/1 attempt | Không dùng tỷ lệ 100% làm cảnh báo R2 |
| 11 | 25 DENY/40 attempts | R2 không kích hoạt vì ratio thấp |
| 12 | 32 DENY/40 attempts | R2 candidate với ratio=0,80 |
| 13 | Bình thử `tenant:grant-role` 3 lần/10m | R3 candidate nếu high-risk classification từ server |
| 14 | Bình thử một action high-risk một lần | Chưa đạt R3, có thể audit/enrich |
| 15 | Bình thử 3 action high-risk khác nhau/10m | R3 candidate theo actor+tenant, dù action khác nhau |
| 16 | Client tự gửi `highRisk=true` cho action read | Không biến thành R3, dùng trusted catalog |
| 17 | Client gửi body `action=tenant:grant-role` vào GET D42 | Server map `document:read`; không tạo action giả |
| 18 | Bình thử D99 South, PIP chứng minh mismatch | R4 candidate, tenant facts có nguồn thẩm quyền |
| 19 | URL chứa South nhưng object ID không tồn tại | Không ghi `verifiedCrossTenant=true` nếu chưa xác minh object |
| 20 | Body gửi `resourceTenant=South` giả | Không coi là trusted cross-tenant evidence |
| 21 | Bình có membership cả North và South hợp lệ | Không tự gọi cross-tenant probing khi access đúng grant |
| 22 | Session Bình bị revoke, gửi 5 request DENY cùng session/5m | R5 candidate |
| 23 | 5 DENY `SESSION_REVOKED` từ 5 session khác nhau | Không gộp sai vào một session R5 |
| 24 | Session mới active, ACL D43 vẫn không được cấp | Object deny không đổi thành SESSION_REVOKED |
| 25 | PDP DENY, DB không thay đổi | Không có R6 enforcement violation |
| 26 | PDP DENY nhưng cùng transaction ghi order đã commit | R6 critical nếu verified correlation |
| 27 | PDP DENY, outbox chỉ ghi `attempted` nhưng rollback | Không nhầm thành committed side effect |
| 28 | PDP DENY nhưng WebSocket gửi private event cho recipient | R6 nếu delivery verified |
| 29 | Một PERMIT khác cùng requestId thực hiện commit hợp lệ | Không join sai với DENY của sub-operation khác |
| 30 | HTTP 403 do WAF chặn IP, PDP không chạy | Đưa vào WAF telemetry, không giả một authz DENY |
| 31 | HTTP 401 do credential sai | Authn alert pipeline riêng; không tăng authz attempts |
| 32 | HTTP 404 che tồn tại D43 trong public response | Audit nội bộ vẫn có thể ghi `OBJECT_ACL_DENIED` |
| 33 | HTTP 200 GraphQL có field `FORBIDDEN` | Thu field-level deny event, không suy PERMIT từ HTTP 200 |
| 34 | gRPC `PERMISSION_DENIED` với business rule khác | Phân loại dựa trusted service event, không status đơn lẻ |
| 35 | PDP timeout → INDETERMINATE | PEP không PERMIT; detector reliability signal riêng |
| 36 | PIP lỗi 503 và service fail closed | Không gán thành BOLA probing nếu chưa đủ evidence |
| 37 | Event client tự gửi `actorId=user:lan, effect=DENY` | Collector không tin client producer |
| 38 | Event từ workload không có transport identity hợp lệ | Reject/quarantine event |
| 39 | Service event khai producerService khác mTLS identity | Reject source-to-service mismatch |
| 40 | Event thiếu tenantId hoặc action unknown | Reject/quarantine; không nhập vào group hợp lệ |
| 41 | Event chứa raw Bearer token trong field extra | Strict schema reject/redact, không truyền SIEM |
| 42 | Duplicate eventId do broker retry 3 lần | Chỉ đếm 1 event |
| 43 | EventId trùng nhưng payload khác nội dung | Detect collision/tampering, không silently merge |
| 44 | Collector ghi dedup key rồi crash trước event store | Không mất vĩnh viễn khi dùng atomic outbox/store |
| 45 | Event timestamp do client đặt về 1 ngày trước | Không quyết định window dựa client time |
| 46 | Trusted event đến trễ hơn watermark | Late policy rõ; không âm thầm bóp méo alert |
| 47 | Window kết thúc đúng T, event tại T | Nằm trong `(T-W,T]` |
| 48 | Event đúng tại T-W | Không nằm trong cửa sổ loại trừ đầu |
| 49 | Ratio denominator gồm PERMIT và DENY | Tính attempts đúng, không gồm 401/INDETERMINATE |
| 50 | DistinctDeniedResources bị tính theo raw URL query | Không đạt; dùng trusted resource fingerprint |
| 51 | HMAC resource ID cùng tenant và action với key scope ổn định | Distinct count có nghĩa và không lộ raw ID |
| 52 | Hash email bằng SHA-256 không key | Không đạt yêu cầu chống dictionary attack |
| 53 | Một tenant lớn tạo nhiều DENY hơn tenant nhỏ | Baseline role/action/tenant, không gắn tội chỉ vì volume |
| 54 | Frontend release mới tạo deny spike trên feature gate | Triage deploy context/false positive |
| 55 | IAM migration tạo DENY cùng policyVersion | Correlate change window, vẫn giữ audit |
| 56 | Security test đã phê duyệt theo tenant/time | Có thể suppress notifications scoped, không xóa evidence |
| 57 | Security test ticket hết hạn nhưng principal vẫn gọi | Không suppress vô thời hạn |
| 58 | Bot cố tạo 1000 DENY để spam SOC | Dedupe/cooldown + storm alert, không bỏ critical |
| 59 | Medium alert đã có, xuất hiện R6 critical | Escalate ngay dù cooldown |
| 60 | Hai detector replicas nhận cùng candidate | Atomic alert upsert, không tạo 2 case |
| 61 | Alert store commit, notification relay mất ACK | Retry idempotent, không mất alert/không spam |
| 62 | Detector state đầy do nhiều actor IDs | Bounded state/partition, báo detector-degraded |
| 63 | Một actor probe cùng resource từ nhiều IP | Không tự tạo nhiều attacker chỉ từ IP |
| 64 | Nhiều actor sau NAT cùng IP | Không tự quy vào một user/đồng phạm |
| 65 | Admin North xem alert chứa actor/resource South | Tenant-scoped authorization từ chối |
| 66 | Alert email chứa raw URL với token | Không đạt; dùng safe case link |
| 67 | Người triage tải raw payload không được cấp quyền | Bị PEP chặn, investigation không vượt ACL |
| 68 | Rule threshold bị thay bởi user đang bị alert | Không có quyền, change approval/audit |
| 69 | SOC suppress tất cả alerts toàn platform trong deploy | Không đạt nếu không có scope/TTL/review |
| 70 | Detector offline nhưng API PEP vẫn chạy | PEP không fail open; phát telemetry-health alarm |
| 71 | SIEM unreachable, buffer tràn | Báo loss/degraded và bảo toàn critical theo policy |
| 72 | Tự revoke user sau một R1 candidate chưa kiểm chứng | Không đạt, tránh denial-of-service do false alert |
| 73 | R6 xác minh side effect trái quyền | Incident response/containment có approval và evidence |
| 74 | Audit log chỉ ghi decision, không ghi execution outcome | Không đạt yêu cầu phát hiện R6 |
| 75 | Tenant alert key không có tenant scope | Không đạt, risk cross-tenant merge/leak |
| 76 | Decision cache áp PERMIT cũ và PEP không audit | Coverage gap cần health/integration test |
| 77 | Worker retry cùng job sau quyền revoke tạo 20 DENY | Correlate retryId/job ID, không khẳng định malicious human |
| 78 | WebSocket subscribe DENY nhưng outbound vẫn gửi secret | R6 verified delivery violation, điều tra tại fan-out PEP |
| 79 | Bulk export bị DENY nhưng file vẫn xuất hiện trong storage | R6 nếu artifact commit được chứng minh |
| 80 | Alert report dùng metric label raw userId/resourceId | Không đạt privacy/cardinality; dùng bounded labels |

**Quan sát test âm tính:** Không chỉ assert `rule candidate có/không`. Với dữ liệu bị từ chối, kiểm tra response, DB, object storage, queue/outbox, WebSocket delivery, audit và alert payload. Một event `DENY` nhưng có dữ liệu nhạy cảm được trả hoặc file được tạo là lỗi authorization, **dù detector sinh cảnh báo đúng**.

## 26. Chiến lược tự động hóa kiểm thử detector

### 26.1. Kiểm thử thuần cho rule engine

Đầu tiên kiểm `detectUnusualDenials` bằng **fixture xác định trước**. Expected outcome phải đến từ yêu cầu rule R1–R6, không copy logic `if` của implementation rồi coi là oracle.

```ts
// PSEUDOCODE unit test. Helpers từ test framework, chưa import.
const zero = {
  attempts: 0, denies: 0, distinctDeniedResources: 0,
  distinctDeniedActions: 0, highRiskDenies: 0,
  verifiedCrossTenantDenies: 0, revokedSessionDenies: 0,
};

function makeSnapshot(
  fiveMinute: Partial<WindowFeatures>,
  tenMinute: Partial<WindowFeatures>,
  enforcementViolation = false
): DetectionSnapshot {
  return {
    actorId: "user:binh",
    principalType: "user",
    tenantId: "North",
    action: "document:read",
    fiveMinute: { ...zero, ...fiveMinute },
    tenMinute: { ...zero, ...tenMinute },
    asOfMs: 1795856400000,
    policyVersion: "documents-authz-v104",
    evidenceEventIds: ["authz-evt-test"],
    verifiedEnforcementViolation: enforcementViolation,
  };
}

const ruleCases = [
  {
    name: "single accidental deny",
    snapshot: makeSnapshot(
      { attempts: 1, denies: 1, distinctDeniedResources: 1,
        distinctDeniedActions: 1 },
      { attempts: 1, denies: 1, distinctDeniedResources: 1,
        distinctDeniedActions: 1 }
    ),
    expectedRuleIds: [],
  },
  {
    name: "object sweep",
    snapshot: makeSnapshot(
      { attempts: 15, denies: 12, distinctDeniedResources: 12,
        distinctDeniedActions: 1 },
      { attempts: 15, denies: 12, distinctDeniedResources: 12,
        distinctDeniedActions: 1 }
    ),
    expectedRuleIds: ["R1_RESOURCE_SWEEP"],
  },
  {
    name: "deny ratio exactly 80 percent",
    snapshot: makeSnapshot(
      { attempts: 0 },
      { attempts: 40, denies: 32, distinctDeniedResources: 1,
        distinctDeniedActions: 1 }
    ),
    expectedRuleIds: ["R2_DENY_BURST"],
  },
  {
    name: "denied commit",
    snapshot: makeSnapshot(
      { attempts: 1, denies: 1 },
      { attempts: 1, denies: 1 },
      true
    ),
    expectedRuleIds: ["R6_DENY_WITH_SIDE_EFFECT"],
  },
] as const;

for (const t of ruleCases) {
  const actualIds = detectUnusualDenials(t.snapshot)
    .map(candidate => candidate.ruleId).sort();
  assertDeepEqual(actualIds, [...t.expectedRuleIds].sort(), t.name);
}
```

**Giới hạn của unit test:** Nó không chứng minh event thực sự đến từ trusted PEP, cửa sổ tính đúng, alert dedupe bền vững hay case được gửi SOC. Cần tích hợp nhiều lớp.

### 26.2. Integration test từ PEP đến alert

```text
Setup:
  actor Bình@North, thiếu ACL D43...D60
  documents-api emits structured audit
  collector verifies producer identity
  event store + detector + alert coordinator thật trong test env

Run:
  1. Gửi GET hợp lệ D42 -> PERMIT, ghi audit.
  2. Gửi 15 requests tới >=12 documents private khác nhau.
  3. Kiểm DB/PDP đều DENY đúng object+tenant.
  4. Kiểm audit có 16 decision events (1 PERMIT + 15 DENY),
     không lộ tokens hay nội dung tài liệu.
  5. Giả broker redeliver 3 event IDs.
  6. Detector nhận 16 unique events; 15 DENY tạo R1 candidate,
     PERMIT vẫn thuộc attemptCount.
  7. Alert coordinator tạo 1 case R1, có counts/evidence chính xác.
  8. Gửi thêm 10 denied resources; case được cập nhật, không spam.
  9. Giả R6 verified commit cùng requestId; severity escalates critical.
 10. Verify notification idempotent, correct tenant scope và audit.
```

Sử dụng **test clock** để điều khiển cửa sổ 5 phút/10 phút, kiểm boundary tại `T-W` và `T`. Không dựa vào `sleep(5 minutes)` trong test suite; dùng logical clock/time injection và deterministic event barriers. Test event lateness/out-of-order bằng cách điều khiển ingest order, không viết timestamp do caller tùy ý rồi coi là trusted.

### 26.3. Property-based / metamorphic invariants

| Bất biến | Phép biến đổi | Kết quả cần giữ |
| --- | --- | --- |
| **Duplicate invariance** | Lặp cùng producer+eventId 2–10 lần | Số distinct/denies không đổi |
| **Actor isolation** | Đổi verified actor ID | Không cộng vào group actor cũ |
| **Tenant isolation** | Đổi verified tenant ID | Không nhập vào baseline/case tenant cũ |
| **Action mapping** | Thêm body.`action=admin` vào request read | Server action vẫn là read |
| **Order invariance** | Đảo thứ tự đến trong allowed lateness | Summary tương đương sau watermark |
| **Window boundary** | Dời event đúng ra ngoài 5m | R1 count giảm theo định nghĩa |
| **Minimum sample** | Tạo 1/1 DENY | Không R2 dù ratio=100% |
| **Distinct resource sensitivity** | Giữ denyCount, thay 12 resource thành 1 | Không còn R1 |
| **High-risk catalog** | Client sửa `isHighRisk` | Không thay R3 |
| **No fake tenant mismatch** | Chỉ đổi requested path tenant | Không biến thành verified mismatch khi thiếu PIP |
| **Alert idempotency** | Chạy hai coordinator cùng key | Một case và notification có kiểm soát |
| **Escalation** | Tăng severity medium→critical | Không bị cooldown che |
| **No automatic block on deny-only** | Chỉ có R1/R2 candidate | Không tự revoke/disable user |
| **No sensitive data** | Đưa token/email vào request | Không xuất hiện trong normalized alert/metrics |
| **Fail-closed authorization** | SIEM/collector outage | PEP không PERMIT trái policy |
| **Enforcement consistency** | PDP DENY tại write | Không có DB commit/outbox/delivery ngoài ý muốn |

Test fuzz schema với malformed JSON, duplicate keys, oversize payload, unsupported version, bad UTF-8, unexpected enum, missing identity/tenant, eventId collision, timestamp skew và source spoofing. Đo metric `rejectedTelemetry` và collector health; **không làm dừng ingestion của toàn bộ tenant** bởi một event poison.

### 26.4. Kiểm thử data-quality/reliability

Một detector có thể đúng thuật toán nhưng vô dụng nếu mất 40% telemetry. Cần test:

- Producer crash giữa decision và emit, outbox recovery/reconciliation.
- Stream retry/duplicate, consumer restart và checkpoint replay.
- Clock skew, event late, event out-of-order, eventTime tương lai.
- Collector/schema migration phiên bản không tương thích.
- Alert store outage, notification queue backpressure và replay recovery.
- Tenant cardinality spike, memory cap, event sampling theo severity.
- Policy rollout khiến số DENY tăng đồng loạt, detector phân biệt với actor-level sweep.
- Incident analyst quyền thấp truy cập alert của tenant khác qua link/case ID.

**Coverage của security signals là một kiểm thử kiến trúc.** Không có event trên path nào thì detector không thể phát hiện probing trên path đó; không đánh giá rule engine “đạt” nếu REST đã instrument mà GraphQL, worker hoặc WebSocket chưa ghi DENY.

## 27. Bài tập tình huống và đáp án

Giả sử các rule R1–R6 ở mục 9 và mọi event dưới đây đã đi qua verified PEP/collector. Bình thuộc North, có quyền đọc D42 nhưng không có quyền D43/D44/...; D99 thuộc South. Trong lab, `document:read` là low-risk, còn `tenant:grant-role`, `document:export` và `audit:purge` là high-risk. Detector dùng cửa sổ 5 phút và 10 phút như đã mô tả.

### Câu hỏi

1. Bình truy cập D43 một lần rồi dừng. Có cần gửi pager đến SOC không?
2. Bình truy cập D43 lặp 40 lần trong 5 phút do nút refresh bị lỗi. R1 có kích hoạt không?
3. Bình thử 12 tài liệu private khác nhau với 15 attempts/5m. Rule nào có thể kích hoạt?
4. Bình thử 25 lần bị DENY và 5 lần PERMIT/10m. R2 có đạt điều kiện không?
5. Bình gọi `tenant:grant-role` ba lần trong 10 phút. Không có bằng chứng data leak. Nên mô tả alert ra sao?
6. Bình truy cập D99@South, nhưng chỉ có `tenantId=South` trong body và PIP chưa tìm thấy object. Có được gắn `verifiedCrossTenantDenial` không?
7. Token của Bình hết hạn nên gateway trả 401 tám lần. Đó có phải 8 PDP DENY không?
8. PIP timeout nên service trả 503 và không thực thi request. Có nên nâng `denyRatio` không?
9. API trả 403 cho PATCH nhưng DB vẫn commit thay đổi tài liệu. Cần làm gì?
10. Một event DENY từ documents-api được broker chuyển lại ba lần sau mất ACK.
11. Có 30 DENY sau deployment frontend mới, cùng version, nhiều user North và South gặp giống nhau.
12. Analyst của North nhận link alert D99 của South do SOC gửi nhầm.
13. Detector đã tạo cảnh báo medium; sau đó một R6 verified violation xuất hiện trong cooldown.
14. Một attacker biết rằng cứ 12 DENY thì user tự bị disable; họ cố gây DENY thông qua endpoint có thể trigger tài khoản của nạn nhân.
15. Team muốn log raw URL/document IDs để detector đếm distinct dễ hơn. Thiết kế nào tốt hơn?

### Đáp án tham khảo

| Câu | Kết luận | Giải thích |
| --- | --- | --- |
| 1 | Không tự pager | Một DENY có thể hợp lệ; ghi audit đủ |
| 2 | Không R1 nếu distinct=1 | Retry storm khác resource sweep; có thể alert reliability |
| 3 | R1 candidate | ≥15 attempts và ≥12 distinct denied resources |
| 4 | Có R2 | 25/30 = 83,3% và đủ minimum sample |
| 5 | R3 high-severity candidate, confidence tùy thêm evidence | Không khẳng định tấn công chỉ từ 3 DENY |
| 6 | Không | Cần trusted resource tenant mismatch từ PIP |
| 7 | Không | Đây là AuthN failure, pipeline/denominator riêng |
| 8 | Không | INDETERMINATE/reliability, fail closed nhưng không trộn DENY |
| 9 | R6 critical nếu verified, đồng thời xử lý lỗi PEP/transaction | DENY nhưng side effect là vi phạm enforcement |
| 10 | Đếm một event | EventId+producer dedupe bền vững |
| 11 | Correlate deployment/policy version | Có thể là rollout bug; vẫn giữ event và kiểm tác động |
| 12 | Từ chối truy cập theo tenant | Alert cũng cần PEP/ACL; link không phải capability |
| 13 | Escalate critical | Cooldown không che severity increase |
| 14 | Không auto disable từ deny-only | Tránh denial-of-service do alert-trigger abuse |
| 15 | HMAC key-protected resource fingerprint | Đếm unique được mà không lộ raw ID/PII |

### Bài thực hành mở rộng

Thiết kế rules cho nền tảng **SaaS nhiều tenant** có API Gateway, GraphQL, WebSocket và background workers. Mỗi action phân loại:

- Có phát **authn**, **authz** hay **execution** event?
- Principal là user, workload hay delegated actor?
- Object/tenant facts lấy từ đâu, policy version nào?
- Có field-level data sensitivity hay approval/MFA không?
- Khi một user bị revoke, duplicate messages có khiến detector hiểu nhầm thành probing không?
- Một alert từ North có được nhìn thấy trong dashboard tenant South không?
- Khi audit collector unavailable, service nào phải fail closed và service nào có buffered telemetry được chấp nhận?

Yêu cầu nhóm viết ít nhất **10 ca deny/permit/indeterminate**, **5 ca cross-tenant**, một test **DENY nhưng outbound delivery xảy ra**, một test **alert storm**, một test **IAM/ACL rollout false positive**, và mô tả bằng chứng thực tế dùng để đóng hoặc nâng cấp incident.

## 28. Checklist triển khai security alert cho DENY bất thường

### 28.1. Authorization và nguồn dữ kiện

- [ ] PEP thực thi quyền ở **server/service/worker/recipient delivery**, không dựa vào nút UI.
- [ ] PDP/PEP phân biệt `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE` và authn failures.
- [ ] Mỗi action được map tại server từ route/RPC/operation; không tin `body.action`.
- [ ] Actor/workload đã verify bằng credential/session và audience phù hợp.
- [ ] Tenant membership và resource tenant/owner/ACL từ PIP/DB có thẩm quyền.
- [ ] Không coi `403`/`404` đơn lẻ là bằng chứng policy DENY hoặc cross-tenant.
- [ ] Event chứa **decision và execution outcome** tách biệt; có correlation ID/transaction ID đủ kiểm R6.
- [ ] Các luồng REST, GraphQL, gRPC, WebSocket, worker, export và admin tools được instrument theo semantics.
- [ ] Với unauthorized write/delivery, xác minh **không có side effect** bên cạnh trả lỗi.

### 28.2. Thu thập và bảo mật telemetry

- [ ] Emitter được ràng buộc với trusted PEP; không nhận audit event authoritative từ client.
- [ ] Collector xác minh producer/service identity bằng transport credential và schema.
- [ ] EventId/requestId, tenant, action, resource fingerprint, reason, policyVersion và timestamp rõ nguồn.
- [ ] Không tin raw `X-Forwarded-For`; dùng trusted proxy configuration và không coi IP là actor.
- [ ] Không log token, cookie, full URL/query, document body, secret hoặc raw stacktrace.
- [ ] Resource/user identifiers được pseudonymize/HMAC theo scope, key và retention phù hợp.
- [ ] Dedup state và event store có durability/idempotency; broker retries không nhân count.
- [ ] Event time, ingest time, clock skew, allowed lateness/watermark và window boundary được định nghĩa.
- [ ] Telemetry schema versioning, late-event policy, data quality, backpressure và retention được monitoring.
- [ ] Security alert/SIEM dashboard có tenant/action/role authorization; links không tự là capability.
- [ ] Có audit cho truy vấn evidence, export case, sửa rule/suppression và containment actions.

### 28.3. Detection và vận hành

- [ ] R1 đo **distinct denied resources** cùng actor/tenant/action, không chỉ volume.
- [ ] R2 có minimum attempts/denies trước khi tính ratio.
- [ ] R3 dùng high-risk action catalog do service/server quản lý.
- [ ] R4 chỉ gắn nhãn verified cross-tenant khi authoritative facts xác nhận.
- [ ] R5 không double count authn failure và authz DENY của cùng session.
- [ ] R6 kiểm **same operation/transaction/effect** trước khi kết luận DENY+committed.
- [ ] Các rule có version, owner, thresholds và baseline theo actor/role/action/tenant phù hợp.
- [ ] Detector phân biệt user và workload; retry jobs có idempotency để giảm false positive.
- [ ] Không để baseline bị poisoning, không cho test/suppression wildcard vô thời hạn.
- [ ] Alert có severity **và** confidence, counts, time range, evidence IDs và policy version.
- [ ] Dedup/upsert alert atomic, cooldown không suppress critical escalation.
- [ ] Notification retry idempotent; alert case tồn tại ngay cả khi email/chat/notification fail.
- [ ] Có cảnh báo **detector degraded / collector down / event dropped / coverage gap**.
- [ ] SOC runbook có triage, change correlation, evidence checks, response approval, disposition và postmortem.
- [ ] Không auto khóa user/tenant từ R1/R2; containment có policy, confidence, authorization và rollback.
- [ ] Test alert flooding để một tenant không làm nghẽn incident priority của tenant khác.
- [ ] Theo dõi false-positive rate, precision/recall nếu có nhãn đáng tin, time-to-detect và telemetry completeness.

### 28.4. Kiểm thử và release

- [ ] Có unit fixtures cho các mốc threshold và boundary 5 phút/10 phút.
- [ ] Có property tests cho duplicate, reorder, tenant/actor isolation, unknown action và timing.
- [ ] Có integration test từ PEP → stream → collector → detector → case → notification.
- [ ] Có fault injection cho PIP/PDP/collector/outbox/SIEM và alert-store outage.
- [ ] Negative tests đọc **DB, queue, files, outbox, WebSocket frames, audit và alert**.
- [ ] Change rule/baseline qua review, canary/rollout, audit và cơ chế revert.
- [ ] Có data retention/deletion policy cho security events và case evidence.
- [ ] Không tuyên bố “đã bảo vệ” chỉ vì rule phát alert: phải xác minh PEP enforcement và xử lý lỗ hổng nguồn.

## 29. Ghi nhớ

**Authorization DENY là một kết quả bảo mật bình thường; một chuỗi DENY bất thường mới có thể là tín hiệu cần điều tra.** Phát hiện tốt phải bắt đầu từ **trusted PEP/PDP audit**, tách authn failure, authz DENY, INDETERMINATE và execution outcome. Dựa trên **subject – action – resource – context**, tenant, object ACL, action sensitivity và policy version để tính deny count, deny ratio, distinct denied resources, privileged probes và verified cross-tenant signals trong cửa sổ có giới hạn. **Không cảnh báo mọi HTTP 403**, không suy kết luận tấn công từ IP/URL/client fields, không gộp 401/404/5xx vào DENY một cách tùy tiện và không để duplicate broker delivery biến thành hàng nghìn alerts.

**Alerting không thay thế authorization enforcement.** Với **DENY nhưng vẫn commit hoặc gửi dữ liệu**, cần đối chiếu execution evidence và xử lý như khả năng vi phạm nghiêm trọng. Với các mẫu probing chưa chắc chắn, ưu tiên **triage có bằng chứng**, false-positive reduction, dedupe/cooldown, privacy, tenant-scoped access, runbook và response có kiểm soát. Hệ thống sẵn sàng production khi vừa **fail closed tại PEP**, vừa **nhận diện được tín hiệu bất thường** mà không làm tê liệt SOC hay làm lộ thêm dữ liệu nhạy cảm qua chính cảnh báo.
