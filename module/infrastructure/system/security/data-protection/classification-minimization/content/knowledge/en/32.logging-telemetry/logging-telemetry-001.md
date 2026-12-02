# Security event logging — Ghi nhận sự kiện bảo mật đủ chứng cứ nhưng tối thiểu hóa dữ liệu

## 1. Security event logging là gì?

**Security event logging** là việc ghi có cấu trúc các sự kiện liên quan đến **xác thực, phân quyền, truy cập dữ liệu, thay đổi cấu hình bảo mật, kiểm soát truyền dữ liệu và phản ứng sự cố**, nhằm hỗ trợ phát hiện bất thường, điều tra, truy vết trách nhiệm và chứng minh kiểm soát đã được thực thi.

Khác với debug log phục vụ lập trình, **security event** cần mô tả *ai hoặc workload nào*, *thực hiện hành động gì*, *trên tài nguyên nào*, *theo chính sách nào*, *kết quả gì*, *vào thời điểm nào* và *trong ngữ cảnh được phép quan sát nào*. Không phải mọi hành vi ứng dụng đều là security event; càng không nên thu nguyên HTTP request/response để “dành khi cần”.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, security logging phải gắn với:

- **Kiểm kê và phân loại:** dữ liệu nào nhạy cảm, ai là data owner, event có thể tiết lộ gì?
- **Tối thiểu hóa:** chỉ log metadata cần cho mục đích an ninh/vận hành, không log hồ sơ thô.
- **Purpose/recipient limitation:** event chứng minh một thao tác chia sẻ/xuất dữ liệu có đúng phạm vi hay không.
- **Masking/redaction:** loại bỏ secret và dữ liệu không cần ngay từ điểm sinh event.
- **Retention/deletion:** log và index/backups của log có thời hạn, quyền truy cập và cách xử lý hợp lệ riêng.
- **Bảo vệ bản sao:** SIEM, dashboards, alert tickets, traces và archive không trở thành kho PII thứ hai.
- **Bảo mật và tính toàn vẹn:** chống sửa/xóa trái phép, giới hạn quyền và kiểm chứng timestamp/source.

### 1.1. Ví dụ đúng trọng tâm

Một nhân viên hỗ trợ cố tải báo cáo có 80.000 hồ sơ khách sang tài khoản cloud không được duyệt. Một event hữu ích là:

~~~json
{
  "event_type": "data.export.policy_decision",
  "event_version": 1,
  "occurred_at": "2026-11-30T08:15:00Z",
  "actor_ref": "employee-opaque-42",
  "tenant_ref": "tenant-opaque-A",
  "action": "orders.export_bulk",
  "resource_type": "customer_records",
  "resource_scope_ref": "approved-scope-opaque-19",
  "data_classification": "restricted",
  "data_categories": ["customer_contact"],
  "requested_subject_count": 80000,
  "destination_ref": "unapproved-cloud-account",
  "policy_id": "DLP-BULK-EXPORT-01",
  "policy_version": "v3",
  "decision": "deny",
  "enforcement_stage": "before_export_generation",
  "correlation_id": "corr-opaque-123"
}
~~~

Event này **không chứa tên, email, số điện thoại, địa chỉ hoặc CSV**; tuy vậy nó đủ để lý giải vì sao hệ thống chặn. `requested_subject_count` là số yêu cầu/ước tính, **không phải số đã truyền**. Nếu hệ thống chỉ chặn sau khi file được tạo hoặc gửi một phần, phải ghi đúng `enforcement_stage` và actual exposure, không tự báo “chưa có dữ liệu nào rời hệ thống”.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt security event, access log, audit log, trace, metric, application log và evidence.
2. Chọn **sự kiện cần ghi** theo threat model, dữ liệu, mức nhạy cảm, nghĩa vụ và mục đích.
3. Xây **schema JSON/YAML có versioning**, actor/resource/action/outcome/policy/correlation rõ.
4. Ghi authn/authz, cross-tenant access, DLP, export, masking, retention, hard delete, KMS và backup events.
5. Tránh log credentials, bearer tokens, session IDs, raw request bodies, PII và key material.
6. Thiết kế pipeline có kiểm soát từ ứng dụng đến collector/SIEM với integrity, availability và failure policy.
7. Phân biệt **đã yêu cầu**, **bị từ chối**, **đã thực thi**, **đã gửi**, **đã xác minh** trong event outcome.
8. Phân quyền, mã hóa, retention và xử lý deletion/hold đúng phạm vi cho log và các bản sao.
9. Áp dụng cấu trúc logging trong Spring Boot/Java, tránh log injection, lỗi MDC và PII trong exception.
10. Kiểm thử event completeness, tamper detection, correlation, false positives và các đường leak vào alert/trace.

## 2. Security event khác application log, metric, trace và audit như thế nào?

| Loại telemetry | Mục đích chính | Ví dụ | Lưu ý bảo vệ |
|---|---|---|---|
| **Security event** | Ghi nhận hành động/trạng thái liên quan kiểm soát an ninh | `authorization.denied` | Actor/resource/policy/outcome đáng tin |
| **Audit event** | Chứng cứ thay đổi/hành động có trách nhiệm | `classification.label_changed` | Tính toàn vẹn, retention, non-repudiation trong phạm vi thiết kế |
| **Application log** | Chẩn đoán behavior/lỗi dịch vụ | `payment-worker retry` | Không dump request/entity |
| **Access log** | Quan sát truy cập/giao thức | HTTP route, status, client info | URL/query/cookie/IP có thể nhạy cảm |
| **Trace/span** | Theo dõi một request qua nhiều service | `trace_id`, span durations | Attributes, baggage, exception có thể mang PII |
| **Metric** | Tổng hợp số lượng, tỷ lệ, độ trễ | Số `deny`/5 phút | Label/cardinality có thể lộ identity |
| **Business event** | Thông báo thay đổi nghiệp vụ | `order.completed` | Không tự có mục đích làm chứng cứ an ninh |
| **Incident evidence** | Bảo toàn chứng cứ cho case cụ thể | Object ref đến artifact bảo vệ | Store riêng, hạn quyền và lifecycle |

Một hành động có thể sinh **business event** và **security event** khác nhau. Ví dụ người dùng cập nhật profile: business event dùng cập nhật downstream, security event chỉ cần biết actor, resource reference, action, policy và kết quả; không cần copy toàn bộ profile mới.

### 2.1. Không biến `logger.info(entity)` thành audit

~~~java
// Không nên dùng cho dữ liệu nhạy cảm:
log.info("Customer updated: {}", customerEntity);
~~~

`toString()` của entity có thể chứa email, điện thoại, địa chỉ, access token hoặc fields mới thêm vào sau này. Đặc biệt, ORM lazy relationships hoặc exception messages có thể kéo thêm dữ liệu ngoài ý định.

### 2.2. Không phải càng nhiều log càng an toàn

Logging quá rộng làm tăng noise, chi phí, PII copies và giảm khả năng phát hiện sự kiện thực. Thiết kế cần trả lời: **event này phục vụ quyết định bảo mật/điều tra nào, cần trường nào, ai được xem, giữ bao lâu?**

## 3. Threat model cho security event logging

### 3.1. Những gì cần phát hiện

- Đăng nhập thất bại bất thường, thử đăng nhập nhiều lần, MFA bị vô hiệu.
- Truy cập tài nguyên ngoài tenant/assignment hoặc quyền không đủ.
- Đột ngột cấp thêm role, grants, service credentials hoặc policy exceptions.
- Xuất dữ liệu nhạy cảm không đúng purpose/recipient hoặc khối lượng.
- DLP chặn upload, export, copy hoặc chia sẻ nhầm public link.
- Thay đổi nhãn classification, retention, hold hoặc masking policy.
- Thao tác hard delete không hợp lệ, job cleanup lỗi, backup restore không qua deletion gate.
- KMS decrypt bất thường, tạo grants mới, thay đổi key policy hoặc khóa bị disable.
- Thay đổi cấu hình logging, collector, retention hoặc ngừng phát sự kiện.
- Dấu hiệu event pipeline bị bỏ qua: sequence gaps, missing heartbeats, clock drift hoặc collector outage.

### 3.2. Những gì phải bảo vệ trong log

| Rủi ro | Ví dụ | Biện pháp |
|---|---|---|
| Rò PII | JSON body chứa toàn bộ customer | Event schema allowlist, không log body |
| Secret leakage | `Authorization: Bearer ...` | Không log headers nhạy cảm, structured masking ở nguồn |
| Log forging/injection | User input chứa newline/đoạn log giả | Encode field có cấu trúc, tránh nối chuỗi |
| Tampering | Insider sửa/xóa sự kiện `role.granted` | Write separation, append-only/immutable tier có kiểm soát |
| Missing logs | Worker crash hoặc collector down | Durable buffer, failure handling, coverage health |
| Cross-tenant disclosure | Analyst xem events của tenant khác | SIEM RBAC/ABAC, tenant filtering |
| Re-identification | Ẩn tên nhưng giữ IP, device, stable ID và time | Classification và purpose review cho event |
| Retention drift | Log giữ vô hạn “để điều tra” | Retention registry, hold exceptions, disposition |
| Alert exfiltration | SIEM gửi raw matching PII qua ticket/chat | Minimal alert fields + protected evidence pointer |
| Replay/duplication | Collector retry ghi event trùng | Event ID và dedup semantics |
| Event silence | Tắt audit config sau thay quyền | Change event, independent health monitoring |

### 3.3. Ba thuộc tính bắt buộc phân biệt

- **Confidentiality:** ai có thể đọc sự kiện và dữ liệu trong đó?
- **Integrity/authenticity:** nội dung/source/timestamp có bị sửa giả?
- **Availability/continuity:** event cần thiết có được nhận và giữ khi gặp lỗi?

Mã hóa log **không tự chống xóa/sửa**. Append-only storage **không tự đảm bảo confidentiality**. Một dashboard có đầy đủ event nhưng không biết time synchronization/actor source cũng có thể dẫn tới kết luận sai.

## 4. Inventory và event taxonomy theo hệ thống bảo vệ dữ liệu

Trước khi triển khai, lập danh sách **control points**, loại sự kiện và owner. Tránh chỉ quan sát load balancer trong khi các quyết định quan trọng lại diễn ra ở data/export service.

| Nhóm event | Các hành động nên cân nhắc | Không log raw |
|---|---|---|
| **Authentication** | Login success/failure, MFA, token issuance/revocation metadata | Mật khẩu, OTP, bearer token |
| **Authorization** | Access denied, role/grant change, high-risk allow | Toàn request/resource payload |
| **Session security** | Session revoked, step-up challenge outcome | Session cookie/session ID đầy đủ |
| **Data access** | Sensitive record accessed, bulk query, unusual cross-scope attempt | Customer fields, SQL literal parameters |
| **Classification** | Label created/changed/overridden, data owner approval | Raw classified document |
| **Data minimization** | Export contract approved/rejected, forbidden field blocked | File CSV/JSON output |
| **DLP** | Upload/share/export policy decision, enforcement result | Matched email/phone/secret values |
| **Retention** | Policy changed, retention exception/hold created/released | Full legal case material |
| **Deletion** | Case authorized, source deleted, downstream pending/verified | Deleted row, file body |
| **Backup/restore** | Snapshot generated, restore approved, gate verified | Backup content/decrypt keys |
| **KMS/secrets** | Key grants/decrypt decisions, key rotation/disable | DEK/KEK/private key |
| **Infrastructure security** | Audit config change, firewall/policy update, SIEM failures | Cloud credentials |
| **Incident** | Alert triaged, containment action, evidence ref | Full evidence body trong ticket |

### 4.1. Priority theo rủi ro

Không nhất thiết lưu mọi successful read ở mức record nếu hệ thống có lưu lượng rất lớn; có thể chọn chính sách dựa trên **nhãn, purpose, role, data scope và threat model**. Nhưng với các thao tác đặc biệt như export Restricted, grants admin, xóa dữ liệu và key disable, nên đảm bảo event cần thiết **không bị sample mất tùy ý**.

### 4.2. Event taxonomy phải có semantics ổn định

Ví dụ các tên `authn.login.failed`, `authz.data_access.denied`, `data.export.completed`, `policy.retention.changed`. Tránh một event generic `security_action` kèm message free text không thể phân tích hoặc kiểm thử. Nếu đổi tên hoặc semantics, tăng `event_version` và có migration cho SIEM rules.

## 5. Thiết kế schema sự kiện bảo mật tối thiểu

Một event cần mô tả **identity, action, resource, policy, outcome và context** mà không chứa dữ liệu nghiệp vụ không cần thiết.

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-opaque-2026-0101",
  "event_type": "authz.data_access.denied",
  "occurred_at": "2026-11-30T08:15:00Z",
  "observed_at": "2026-11-30T08:15:01Z",
  "producer": {
    "service": "orders-api",
    "environment": "production",
    "instance_ref": "instance-opaque-12"
  },
  "actor": {
    "actor_ref": "principal-opaque-42",
    "actor_type": "human",
    "authentication_context": "mfa_verified"
  },
  "tenant_ref": "tenant-opaque-A",
  "action": "orders.read",
  "resource": {
    "resource_type": "order",
    "resource_ref": "order-opaque-52",
    "data_classification": "confidential"
  },
  "decision": {
    "effect": "deny",
    "reason_code": "OUTSIDE_ASSIGNED_SCOPE",
    "policy_id": "ORDER-READ-ABAC",
    "policy_version": "v8"
  },
  "context": {
    "correlation_id": "corr-opaque-932",
    "trace_id": "trace-opaque-301",
    "request_route": "/orders/{id}"
  },
  "outcome": {
    "action_executed": false,
    "enforcement_confirmed": true
  }
}
~~~

### 5.1. Những trường cần định nghĩa rõ

| Trường | Nguồn đáng tin | Lưu ý |
|---|---|---|
| `event_id` | Event emitter tạo | Unique theo semantics, hỗ trợ dedup |
| `event_type/version` | Taxonomy được quản trị | Không đổi nghĩa âm thầm |
| `occurred_at` | Service thực hiện hành động | Cần clock synchronization |
| `observed_at` | Collector/ingestion | Phân biệt delay giữa hai nơi |
| `actor_ref` | Authenticated principal/workload identity | Không tin actor do client tự khai |
| `tenant_ref` | Trusted request/authorization scope | Tránh cross-tenant tagging sai |
| `action/resource` | Business/security operation | Resource ref tối thiểu, không raw payload |
| `classification` | Data catalog/verified output label | Nhãn client khai không đủ |
| `policy_id/version` | Decision engine | Có thể giải thích quyết định sau này |
| `effect` | `allow`/`deny`/`review` | Không nhầm verdict với thực thi |
| `enforcement_confirmed` | Control point có evidence | Unknown phải ghi unknown |
| `correlation_id` | Server-side opaque request/case ID | Tránh token hoặc PII |
| `trace_id` | Tracing context đáng tin | Không thay bằng session credential |

### 5.2. Actor không nhất thiết là con người

Cần phân biệt `actor_type=human`, `service`, `batch_job`, `third_party_integration`. Một scheduled data export có thể được thực thi bởi workload ID nhưng “on behalf of” một user đã được duyệt; nếu lưu cả hai, phải đúng nguồn quyền và giảm dữ liệu không cần. Không dùng một nhãn chung `system` để che mất provenance.

### 5.3. Resource references cũng có thể là dữ liệu nhạy cảm

`customer_id`, `email_hash`, `IP`, `device_id` hoặc một opaque ID bền vững có thể liên kết đến cá nhân. Opaque ref giúp không lộ bản rõ và giảm rủi ro, nhưng **không tự trở thành dữ liệu ẩn danh**; phải quản lý quyền, retention và mapping keys.

## 6. Định nghĩa outcome chính xác: request, decision, execution và verification

Một trong những lỗi lớn nhất của security logging là ghi `success=true` dù không biết sự kiện đã diễn ra ở lớp nào.

### 6.1. Các pha

~~~text
REQUESTED
  -> AUTHENTICATED / REJECTED
  -> POLICY_EVALUATED
  -> DENIED | ALLOWED | REVIEW_REQUIRED
  -> EXECUTION_STARTED
  -> EXECUTED | FAILED | PARTIALLY_EXECUTED
  -> POST_ACTION_VERIFIED | VERIFICATION_PENDING
~~~

Một workflow DLP có thể có `POLICY_DENY`, nhưng bytes đã rời máy trước khi scanner phát hiện; một deletion job có thể trả HTTP 200 nhưng còn vendor copy pending; một backup có thể được upload thành công nhưng restore test chưa đạt.

### 6.2. Ví dụ ma trận trạng thái

| Event | Khẳng định được | Không tự khẳng định |
|---|---|---|
| `authn.login.failed` | Login attempt bị từ chối | Người dùng cố ý tấn công |
| `authz.access.denied` | Policy từ chối request tại điểm đó | Không có đường khác tới data |
| `dlp.upload.blocked_pre_send` | Chặn trước truyền trong phạm vi đã xác minh | 100% mọi kênh ngoài scope được bảo vệ |
| `dlp.upload.post_upload_detected` | File có thể đã tới bên nhận | Đã ngăn hoàn toàn |
| `export.job.approved` | Scope được duyệt | File đã tạo/tải |
| `export.artifact.published` | Artifact đã mở cho recipient | Người nhận đã tải |
| `deletion.source_committed` | Transaction source đã xóa | Backup/search/vendor đã xóa |
| `deletion.target_verified` | Target cụ thể được xác minh | Mọi bản copy khác đã xóa |
| `backup.encrypted_uploaded` | Object encrypted được ghi | Backup có thể restore |
| `backup.restore_gate_passed` | Restore đạt điều kiện gate đã định | Đã kiểm mọi bản sao ở nơi khác |
| `kms.key_disable_scheduled` | Lệnh được lên lịch | Khóa đã bị destroy |

### 6.3. Không biết thì ghi unknown

Nếu tool không thể xác minh `bytes_sent_before_block`, ghi `unknown`; không mặc định bằng 0. Nếu deletion của vendor chưa có kết quả, ghi `pending`. Điều này giúp telemetry phản ánh đúng giới hạn, tránh gây hiểu nhầm về khả năng kiểm soát.

## 7. Sự kiện xác thực: login, MFA, token và session

Các event quan trọng:

- Login success/failure, method/category và error code không tiết lộ credentials.
- MFA challenge issued/failed/verified, recovery code used (chỉ metadata).
- Account lock/unlock và step-up authentication.
- Session invalidated, security-sensitive logout, credential rotation/revocation.
- Privileged service token issuance/credential use metadata.
- Sự kiện đăng nhập từ môi trường mới theo policy có căn cứ.

### 7.1. Những trường tuyệt đối không đưa vào log mặc định

- Password, OTP, recovery codes, private keys, API secrets.
- Bearer tokens, refresh tokens, session cookies, authorization headers.
- Full signed URL với credentials/token.
- Client certificate private material.
- Tài liệu identity verification hoặc ảnh giấy tờ gốc.
- Toàn bộ body của form login hoặc error response từ identity provider.

### 7.2. Đừng tiết lộ user enumeration trong alert/UI

Một sự kiện `login.failed` có thể dùng `reason_code=BAD_CREDENTIAL_OR_ACCOUNT` khi caller không có quyền biết user tồn tại. Nội bộ có thể cần các chi tiết chuẩn hóa riêng theo quyền và mục đích, nhưng không trả chúng ra client một cách cho phép dò danh tính.

### 7.3. IP/device có thể hữu ích nhưng không miễn trừ minimization

Địa chỉ IP, geo, device identifiers và user-agent có thể hỗ trợ phát hiện rủi ro, nhưng cũng là dữ liệu liên kết cá nhân, dễ mang fingerprint. Chọn mức chi tiết theo threat model, bảo vệ analytics/retention; không mặc định lưu toàn bộ fingerprint và full headers vô thời hạn.

## 8. Authorization events: RBAC, ABAC, row/field và multi-tenant

Các event có giá trị:

- Quyền đọc/export nhạy cảm bị từ chối.
- Role/grant thay đổi, đặc biệt admin, export, decrypt, retention override.
- Request vượt tenant/assignment/owner scope.
- Thay đổi policy version hoặc exception được tạo/thu hồi.
- Một access thành công có rủi ro cao (ví dụ xem evidence Restricted theo break-glass).

### 8.1. Ghi chính sách, không chỉ HTTP status

~~~json
{
  "event_type": "authz.data_access.denied",
  "actor_ref": "principal-opaque-4",
  "tenant_ref": "tenant-A",
  "action": "support_tickets.export",
  "resource_type": "support_ticket_collection",
  "requested_scope_ref": "case-filter-opaque",
  "decision": "deny",
  "reason_code": "NOT_ASSIGNED_TO_REQUESTER",
  "policy_id": "SUPPORT-EXPORT-ABAC",
  "policy_version": "v4"
}
~~~

HTTP `403` một mình không chứng minh hệ thống đã đánh giá đúng tenant/record scope; security event cần ghi **bối cảnh quyết định** từ authorization engine.

### 8.2. Không trả metadata về tài nguyên tenant khác

Trong logs cũng cần access controls: event có `resource_ref` của tenant B có thể giúp đội bảo mật điều tra, nhưng không nên được hiển thị tới người thuộc tenant A chỉ vì họ sở hữu request thất bại. SIEM dashboard phải lọc tenant theo quyền, không dựa vào query parameter tự khai.

### 8.3. Thay đổi vai trò cần old/new scope tối thiểu

Có thể ghi `permission_ref` và `grant_effect` hoặc old/new role codes mà không cần full user profile. Khi cần evidence hơn, lưu protected change request ID; tránh chép email, số điện thoại và comments tự do vào mọi event.

## 9. Events về phân loại, nhãn và purpose limitation

Đây là nhóm event đặc thù của module, giúp chứng minh hệ thống bảo vệ dữ liệu theo mức nhạy cảm và mục đích.

| Hành động | Event gợi ý | Thông tin tối thiểu |
|---|---|---|
| Tạo nhãn | `data.label.assigned` | Asset ref, label, engine/actor, policy |
| Đổi nhãn | `data.label.changed` | Old/new label, reviewer, justification ref |
| Phát hiện label drift | `data.label.conflict_detected` | Source/derived refs, impact, confidence |
| Hạ nhãn nhạy cảm | `data.label.downgrade_reviewed` | Approver, scope, decision |
| Duyệt mục đích mới | `data.purpose.change_approved` | Purpose IDs, approved cohort, reviewer |
| Từ chối dùng ngoài mục đích | `data.purpose.denied` | Actor, asset, requested purpose |
| Cập nhật data contract | `data.contract.version_changed` | Owner, schema hash/version, recipient |
| Phê duyệt bên nhận | `data.recipient.approved` | Recipient ref, purpose, validity |
| Phát hiện bên nhận ngoài phạm vi | `data.transfer.denied` | Destination ref, policy, decision |

### 9.1. Có thể log label mà không log giá trị được gắn nhãn

~~~json
{
  "event_type": "data.label.changed",
  "asset_ref": "commerce.orders",
  "record_scope_ref": "opaque-cohort-3",
  "old_classification": "internal",
  "new_classification": "restricted",
  "change_origin": "manual_review",
  "approval_ref": "approval-opaque-8",
  "policy_version": "class-v2",
  "raw_record_values_logged": false
}
~~~

Một security event nên giúp xác minh **sự thay đổi quản trị**, không chứa chính hồ sơ dùng để ra quyết định. Nếu cần mẫu chứng cứ, lưu ở nơi riêng theo case và scope được duyệt.

### 9.2. Log classification confidence có điều kiện

Detector có thể đưa confidence hoặc pattern IDs. Không ghi matched raw snippets, screenshots hoặc toàn bộ tệp trong log thường. Một số confidence không được hiệu chỉnh như xác suất; nếu log, phải nêu rõ ý nghĩa và phiên bản detector.

## 10. Events về DLP, bulk export, masking và chia sẻ dữ liệu

Đây là nơi logging có thể giúp trả lời: **dữ liệu nào đã hoặc có thể rời hệ thống, sang đích nào, ở giai đoạn nào và có đúng quyền không?**

### 10.1. Những sự kiện quan trọng

- Export/request data scope approved/denied.
- Bulk export budget reserved/exceeded/committed; số subject/row/bytes theo semantics.
- DLP upload/share scan verdict và enforcement result.
- Redaction output validation pass/fail, field-level contract violation.
- Signed download link issued/revoked/expired, số bytes thực sự tải khi có evidence.
- External recipient/tenant/folder changed, public-link policy violation.
- Scanner failure/unscannable format và quyết định fail closed/review.
- Export artifact retained/deleted/expired theo lifecycle.

### 10.2. Ví dụ event bulk export

~~~json
{
  "event_type": "data.export.release_decision",
  "event_version": 1,
  "actor_ref": "finance-opaque-21",
  "source_asset_ref": "commerce.orders",
  "purpose_ref": "monthly_reconciliation",
  "recipient_ref": "approved-finance-tenant",
  "data_classification": "confidential",
  "contract_ref": "finance-monthly-v2",
  "subject_count_semantics": "aggregate_output_no_individual_rows",
  "source_records_processed": 240000,
  "output_rows": 12,
  "output_field_count": 4,
  "quota_ref": "budget-opaque-8",
  "policy_version": "export-v3",
  "decision": "allow",
  "artifact_state": "private_validated",
  "download_state": "not_yet_downloaded"
}
~~~

Không coi `source_records_processed=240000` là 240.000 người đã bị tiết lộ: có thể chỉ 12 aggregate rows được xuất. Cần phân biệt **chi phí xử lý** và **data exposure**; nếu vẫn có nhóm nhỏ/ID liên kết thì phải review output.

### 10.3. DLP scanner output không phải raw evidence mặc định

Một scanner có thể tìm email, phone, secret hoặc PII trong ZIP, XLSX sheet ẩn, PDF/OCR, JSON nested. Event nên lưu **category, policy ID, scan coverage, verdict, file reference**; không ghi toàn bộ matched values vào SIEM. Với file unscannable, ghi trạng thái đó, không tự `clean=true`.

### 10.4. Outcome phải nói đúng điểm chặn

Chặn trước export generation, quarantine trước publish, block sau partial transfer và phát hiện sau upload là các kết quả khác nhau. Event nên có `enforcement_stage` và `bytes_sent_status` nếu đáng tin, tránh gắn nhãn `prevented` chỉ vì có alert.

## 11. Security events về hard delete, retention, backup và KMS

Các thao tác này có hậu quả lớn: xóa nhầm dữ liệu, giữ dữ liệu sai mục đích, khôi phục backup cũ hoặc làm mất quyền giải mã. Log cần phân biệt **quyết định, hành động, bằng chứng và phạm vi xác minh**.

### 11.1. Event taxonomy cho deletion và retention

| Sự kiện | Khi phát sinh | Phần chứng cứ nên ghi |
|---|---|---|
| `data.deletion.requested` | Có yêu cầu hợp lệ cần review | Case ref, requested scope, requester ref |
| `data.deletion.eligibility_decided` | Retention/hold/identity được đánh giá | Decision, policy version, hold check ref |
| `data.deletion.source_committed` | Transaction source đã commit | Asset, rows affected, transaction evidence ref |
| `data.deletion.target_verified` | Đích cụ thể không còn trả dữ liệu theo cách kiểm tra | Target ref, verification scope, evidence ref |
| `data.deletion.target_pending` | Downstream/vendor chưa xác nhận | Target/owner, reason code, next retry |
| `data.retention.policy_changed` | Thời hạn/purpose thay đổi | Old/new policy refs, reviewer |
| `data.hold.created` | Hold có hiệu lực theo quyết định | Scope ref, authority, review trigger |
| `data.hold.released` | Hold được giải tỏa có thẩm quyền | Hold/case refs, effective time |
| `data.restore.deletion_gate_failed` | Backup restore chưa áp deletion ledger | Snapshot ref, gate reason, no public serving |

Ví dụ:

~~~json
{
  "event_type": "data.deletion.target_verified",
  "case_ref": "del-case-opaque-42",
  "source_asset_ref": "commerce.customer_profiles",
  "target_ref": "search-index-customer",
  "action": "delete_scoped_document",
  "policy_version": "deletion-v2",
  "verification_method": "authorized_document_absence_check",
  "verification_status": "passed_for_target",
  "backup_retention_status": "separately_pending",
  "raw_deleted_payload_logged": false
}
~~~

Một event `source_committed` không được tự nâng thành `deleted_everywhere`. Phần còn hold hoặc bản copy vendor chưa xử lý phải có trạng thái riêng và retention phù hợp.

### 11.2. Backup events

Cân nhắc ghi:

- Job backup started, capture scope, classification và purpose.
- Encrypted artifact created, backup set/chain refs, key version ref (không raw key).
- Integrity check và restore drill pass/fail.
- Immutable-retention/object-version policy changed.
- Restore requested/approved/denied, target environment và actor.
- Restore gate đã áp current deletion/ACL/classification hay chưa.
- Backup disposal due, copies pending hoặc verified.
- Backup ingestion/kho lưu bị mất kiểm soát hoặc gửi tới region/provider mới.

**Upload ciphertext thành công khác restore thành công.** Security event phải làm rõ state để người đọc không hiểu một job thành công là DR đã an toàn.

### 11.3. KMS, secret manager và key policy events

| Event | Có ích để phát hiện | Không nên ghi |
|---|---|---|
| `kms.decrypt.denied` | Workload sai key/scope | Key bytes/ciphertext raw |
| `kms.decrypt.grant_created` | Mở quyền giải mã mới | Credential hoặc grants secrets |
| `kms.key.policy_changed` | Thay quyền/key owner | Full policy dump chứa sensitive details |
| `kms.key.disabled` | Ảnh hưởng restore/production | Raw key material |
| `kms.key.rotation_completed` | Kiểm soát vòng đời khóa | DEK/KEK plaintext |
| `secrets.access.denied` | Service dùng sai secret | Giá trị secret |
| `secrets.rotation_performed` | Secret thay phiên bản | Version ref đủ, không ghi giá trị |

KMS có thể cung cấp audit riêng. Khi đưa vào SIEM, bảo toàn provider event ID, thời gian, identity và kết quả nhưng **lọc các trường nhạy cảm**, không trộn provider logs với giả định rằng mọi giải mã đều xấu. Decrypt theo nhiệm vụ restore hợp lệ cần có case/purpose và điều kiện đánh giá tương ứng.

## 12. Data contract cho security event: allowlist trước khi ghi

**Allowlist schema** là cơ chế quan trọng để bảo vệ security logs khỏi rò dữ liệu. Thay vì serialize một object nghiệp vụ rồi cố mask sau, event builder chỉ cho phép các trường cần thiết.

### 12.1. Ví dụ hợp đồng YAML

~~~yaml
security_event_contract:
  id: data-access-decision-v1
  owner: security-telemetry
  purpose: security_detection_and_investigation
  event_type: authz.data_access.decision
  version: 1
  producer: orders-api
  required_fields:
    - event_id
    - occurred_at
    - producer_service
    - trusted_actor_ref
    - trusted_tenant_ref
    - action_code
    - resource_type
    - decision
    - policy_id
    - policy_version
  optional_fields:
    - classification_code
    - resource_scope_ref
    - correlation_id
    - error_code
    - approved_case_ref
  forbidden_fields:
    - raw_request_body
    - raw_response_body
    - password
    - bearer_token
    - session_cookie
    - customer_name
    - customer_phone
    - customer_email
    - payment_card_number
    - access_key
    - private_key
    - free_text_evidence
  identity:
    source: server_authenticated_security_context
    do_not_trust_client_actor_field: true
  resource:
    use_opaque_reference: true
    exclude_raw_record_values: true
  outcome:
    enum: [allow, deny, review, unknown]
    enforcement_result_separate: true
  controls:
    strict_field_allowlist: true
    reject_unknown_fields: true
    validated_reason_codes_only: true
    fail_on_sensitive_payload_in_test: true
  lifecycle:
    retention_ref: policies/security-events
    backup_ref: policies/security-event-backups
    legal_hold_ref: records/holds
    access_policy_ref: policies/security-siem-access
~~~

### 12.2. Không dùng `Map<String, Object>` tự do làm schema

Một event builder nhận arbitrary map từ controller có thể vô tình kéo vào `requestBody`, `UserDetails`, `customerEntity` hay `exception.getMessage()`. Các trường cần ràng buộc bằng type/value enum, opaque references và schema validation. **Một trường `details` free text có thể phá toàn bộ minimization** nếu ai đó ghi raw content vào đó.

### 12.3. Strict schema và versioning

Khi thêm field, cần xác định: security question mới là gì, có PII không, nguồn đáng tin không, độ dài/format ra sao, retention/access có thay đổi không? Tăng version hoặc giữ backward compatibility theo quy ước, cập nhật rules và tests. Không tự động đưa mọi field trong DTO v2 vào event v1.

### 12.4. Cardinality và event volume

Một event chứa một `resource_ref` là đủ cho thao tác một object. Với bulk operation, nên dùng `cohort_ref`, số lượng, policy và manifest reference thay vì mảng 100.000 customer IDs. Mảng lớn không chỉ làm tăng chi phí; nó còn tạo một bản sao danh sách chủ thể trong log.

## 13. Pipeline từ ứng dụng đến SIEM và điểm rò dữ liệu

~~~mermaid
flowchart LR
    A["Trusted app / authz / DLP / deletion service"] --> B["Security event builder<br/>schema allowlist"]
    B --> C["Validate / classify event<br/>no raw secrets"]
    C --> D["Local transport or durable outbox<br/>scoped permissions"]
    D --> E["Collector / gateway<br/>auth + encrypted transport"]
    E --> F["Normalization + policy checks<br/>dedup and schema version"]
    F --> G["Protected event store / SIEM"]
    G --> H["Detection rules and alerts<br/>minimal payload"]
    H --> I["Authorized investigation<br/>protected evidence ref"]
    G --> J["Retention, hold, deletion<br/>and backup lifecycle"]
    K["Pipeline health and gap monitoring"] -.-> D
    K -.-> E
    K -.-> G
~~~

### 13.1. Bảo vệ ở từng bước

| Bước | Rủi ro | Kiểm soát |
|---|---|---|
| Event builder | Log raw entities/headers | Strict schema và test |
| Local buffer | Plaintext trên disk/node | Least privilege, encryption, TTL |
| Outbox/queue | Nhân bản event hoặc backlog lớn | Scoped data, lifecycle, idempotency |
| Transport | Bị đọc/sửa/chèn trên mạng | Authenticated encrypted transport |
| Collector | Nhận events giả hoặc mất trường quan trọng | Source auth, schema validation, quotas |
| Normalization | Gắn sai tenant/outcome | Trusted fields và version mapping |
| SIEM index | Analyst truy cập rộng | RBAC/ABAC, field-level restrictions |
| Alert webhook | Gửi payload sang chat/ticket ngoài scope | Minimal alert contract |
| Archive/backup | Giữ lâu và quên xóa | Retention, encryption, version tracking |
| Incident evidence | Có payload nhạy cảm hơn cần | Protected references và case approval |

### 13.2. Ingestion-time filtering là lớp bổ sung

Collector có thể lọc/scrub trường ngoài policy, nhưng **nguồn phát vẫn phải tránh serialize secret**. Nếu data đã qua logging agent, buffer, network capture hoặc debug exporter, lọc ở SIEM là quá muộn để bảo đảm không có bản sao thô.

### 13.3. Truyền log phải xác thực nguồn

Không chấp nhận client tự POST một JSON rồi xem `actor_ref` hoặc `decision=allow` là sự kiện bảo mật có độ tin cậy ngang event từ server. Cần authenticated producer identities, source allowlists, transport protection, event schema và trust tier; client-generated analytics có thể có ích nhưng phải gắn nhãn độ tin cậy.

### 13.4. Trusted timestamp

`occurred_at` và `observed_at` giúp phân biệt sự kiện xảy ra, nhận và xử lý. Đồng bộ thời gian/clock drift monitoring quan trọng khi điều tra chuỗi hành động; không sửa sự kiện gốc âm thầm để ép mọi timestamp trùng nhau. Ghi delay/uncertainty khi cần.

## 14. Event integrity, authenticity và chống sửa/xóa

Security logs là một nguồn chứng cứ; có thể bị giả, sửa, xóa hoặc thay đổi thứ tự. **Chỉ bật encryption at rest không đủ bảo đảm tính toàn vẹn lịch sử**.

### 14.1. Các lớp bảo vệ

- Quyền ghi và đọc tách biệt theo producer, collector, SIEM operator và auditor.
- Append-only hoặc immutable retention trong khoảng hợp lệ, theo storage hỗ trợ.
- Kênh ghi có authentication và authorization; ngăn producer mạo danh.
- Chỉ cho phép sửa dữ liệu qua quy trình có audit, hoặc lưu bản điều chỉnh như event mới.
- Signed manifests, authenticated batches hoặc hash chains khi threat model yêu cầu.
- Sequence numbers/source heartbeats và gap monitoring.
- Backup/replica riêng với retention để chống mất log do sự cố.
- Evidence chain-of-custody khi sự kiện được dùng trong điều tra chính thức.

### 14.2. Hash chain mẫu

~~~text
entry_1_hash = H(canonical(entry_1) || anchor)
entry_2_hash = H(canonical(entry_2) || entry_1_hash)
entry_3_hash = H(canonical(entry_3) || entry_2_hash)

periodic trusted checkpoint:
  sign(batch_root_hash, signing_key)
  store independently from editable event data
~~~

Đây là mô hình minh họa, không phải tự động chống mọi chỉnh sửa. Nếu attacker có thể thay **cả events, chain và checkpoint** mà không có anchor đáng tin, có thể tạo lịch sử giả nhất quán. Cần canonical serialization, key management, rotation, protected checkpoints và xác minh độc lập. Không nhất thiết phải dùng blockchain để bảo đảm audit integrity.

### 14.3. Append-only không bằng retention vô hạn

Immutability/WORM có thể hỗ trợ bảo vệ chống sửa/xóa trái phép, nhưng cũng tạo ràng buộc khi event chứa PII và có yêu cầu xử lý hợp lệ. Thiết kế phải xem classification, retention, legal hold, expiration và encryption-domain management **trước khi chọn thời hạn bất biến**; không hứa có thể xóa ngay nếu thiết bị lưu thực sự không cho phép.

### 14.4. Độ tin cậy của event producer

Nếu ứng dụng bị compromise, nó có thể không gửi đầy đủ sự kiện, hoặc gửi dữ liệu sai. Vì vậy các sự kiện rất nhạy cảm có thể cần kiểm chứng chéo từ identity provider, gateway, KMS audit, database audit, object storage hoặc independent control plane. Không tự coi một event từ service là bằng chứng tuyệt đối.

## 15. Độ bền, mất log và chính sách xử lý khi pipeline lỗi

Một sự kiện `admin_role.granted` không thể “ghi khi rảnh” nếu thiếu event sẽ phá audit mục tiêu; nhưng cũng không nên khiến toàn hệ thống ngừng phục vụ vì một debug collector.

### 15.1. Phân loại criticality

| Nhóm | Ví dụ | Hướng thiết kế |
|---|---|---|
| **High-assurance audit** | Cấp quyền admin, key disable, hold release, hard deletion approval | Transactional record/outbox và verify ingestion |
| **High-risk enforcement** | Block sensitive export, DLP deny, privileged restore | Durable event và detection monitoring |
| **Security monitoring** | Login failures, policy anomalies | Buffered shipping với loss/overload strategy rõ |
| **Diagnostic** | Stack traces, service retries | Có thể sampling/rate limit theo policy |
| **Metrics/aggregates** | Số deny/tỉ lệ lỗi | Có thể aggregate, tránh high-cardinality PII |

### 15.2. Fail closed hay fail open?

Không có một đáp án toàn cục. Với thao tác không thể đảo ngược như **xóa dữ liệu hoặc mở quyền giải mã**, có thể yêu cầu lưu một audit decision trong transaction/outbox trước khi hoàn tất. Với tác vụ đọc công khai lưu lượng cao, mất remote log collector không nhất thiết phải block mọi request; có thể dùng local durable buffer, health alert và reconcile. Quyết định phải dựa trên **sự kiện, mục đích và tác động của logging failure**, không viết `logging_error => allow` chung cho mọi thao tác nhạy cảm.

### 15.3. Transactional outbox

~~~text
DB transaction:
    mutate approved security-sensitive state
    insert minimal audit/outbox event
COMMIT

relay:
    deliver events to protected collector
    retry with stable event_id
    preserve source transaction reference

collector:
    deduplicate event_id
    acknowledge ingestion
    track lag and missing events
~~~

Outbox giúp giảm trường hợp DB commit nhưng không gửi event, nhưng **không tự tạo exactly-once delivery**. Cần idempotency, retries, lag alerts, data retention và reconciliation. Sự kiện `OUTBOX_COMMITTED` khác `SIEM_INGESTED`; dashboard không được đánh đồng hai trạng thái.

### 15.4. Backpressure, queues và data loss

Nếu collector quá tải, có thể dùng bounded buffers, quotas, retry và priority tiers. Cần quan sát dropped-event count theo event type/source; tuyệt đối không âm thầm drop high-assurance audit events rồi vẫn báo audit coverage đầy đủ. Cũng không để unbounded security log backlog làm hết disk chứa production data.

### 15.5. Duplicate, out-of-order và delay

Một event có thể đến hai lần hoặc tới muộn. Detection rules nên dùng event ID, source ID, occurred/observed times và window logic; không suy “hai deny events” là hai cuộc tấn công độc lập nếu một message được retry. Không xóa bỏ bản gốc chỉ vì đến muộn; lưu/chuẩn hóa đúng provenance.

## 16. Spring Boot/Java: ghi security event có cấu trúc và tối thiểu

Ví dụ dưới đây trình bày **mẫu thiết kế**, không giả định có sẵn một thư viện `SecurityEventLogger` nào đó. Mục tiêu là tạo event từ trusted authorization context và chỉ chứa fields được phép.

### 16.1. Kiểu dữ liệu chuyên biệt

~~~java
package example.securityaudit;

import java.time.Instant;

public record DataAccessSecurityEvent(
    String eventType,
    int eventVersion,
    String eventId,
    Instant occurredAt,
    String actorRef,
    String tenantRef,
    String actionCode,
    String resourceType,
    String resourceRef,
    String policyId,
    String policyVersion,
    String decision,
    String reasonCode,
    String correlationId
) {}
~~~

Các trường không chứa `CustomerEntity`, `HttpServletRequest`, `Authentication` toàn bộ hay `Throwable` vì serialize chúng có thể kéo PII/token ngoài ý định.

### 16.2. Emitter dùng allowlist fields

~~~java
package example.securityaudit;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SecurityEventEmitter {
    private static final Logger LOG =
        LoggerFactory.getLogger("SECURITY_AUDIT");

    private final ObjectMapper mapper;

    public SecurityEventEmitter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public void emit(DataAccessSecurityEvent event) {
        try {
            String structuredJson = mapper.writeValueAsString(event);
            LOG.info("SECURITY_EVENT {}", structuredJson);
        } catch (JsonProcessingException failure) {
            // Không log event/exception payload chứa dữ liệu chưa review.
            LOG.error("SECURITY_EVENT_SERIALIZATION_FAILED code={}",
                "AUDIT_ENCODING_ERROR");
            throw new IllegalStateException("Security audit encoding failed");
        }
    }
}
~~~

Đoạn này minh họa serialization và không log raw payload, **chưa phải durable audit guarantee**. Một `LOG.info` thành công chỉ ghi vào appender/buffer theo cấu hình; nếu policy đòi audit không mất khi DB transaction commit, cần **outbox/durable event store** và xác minh collector. Tên exception và thông báo được kiểm soát, tránh copy `failure.getMessage()` nếu có thể chứa input.

### 16.3. Gọi emitter tại policy decision point

~~~java
// Pseudocode kiểu Java: nguồn actor/tenant lấy từ security context đáng tin.
AuthorizationResult result = authorizationService.check(
    authenticatedPrincipal,
    trustedTenantScope,
    "orders.export_scoped",
    requestedResource
);

DataAccessSecurityEvent event = new DataAccessSecurityEvent(
    "authz.data_access.decision",
    1,
    eventIdGenerator.newOpaqueId(),
    clock.instant(),
    authenticatedPrincipal.opaqueRef(),
    trustedTenantScope.opaqueRef(),
    "orders.export_scoped",
    "order_collection",
    requestedResource.opaqueScopeRef(),
    result.policyId(),
    result.policyVersion(),
    result.allowed() ? "allow" : "deny",
    result.reasonCode(),
    correlationContext.opaqueCorrelationId()
);

securityEventEmitter.emit(event);

if (!result.allowed()) {
    throw new AccessDeniedException("Not authorized");
}
~~~

Đoạn trên giả định các API domain do ứng dụng tự xây, không phải Spring Security classes được cung cấp nguyên trạng. Trong triển khai, cần quyết định **event ghi trước/sau execution** để không ghi `action_executed=true` sai; tách `decision` và `outcome` theo contract thực. Không tin dữ liệu actor/tenant/role lấy từ request body.

### 16.4. Bẫy log `toString()` và exception message

~~~java
// Không nên:
log.warn("Rejected export: {}", request);
log.error("Unexpected failure for customer: {}", customerEntity, ex);
log.info("Authorization header: {}", request.getHeader("Authorization"));

// An toàn hơn khi field được review:
log.warn(
    "EXPORT_DENIED policy={} reason={} correlation={}",
    decision.policyId(),
    decision.reasonCode(),
    trustedCorrelationId
);
~~~

Even last line nên qua schema/event builder nếu cần audit. `request.getRequestURI()` và `getQueryString()` có thể chứa token/PII; ưu tiên route template (ví dụ `/orders/{id}`) thay raw URL.

## 17. MDC, tracing và OpenTelemetry: correlation không mang dữ liệu nhạy cảm

### 17.1. Vai trò của MDC

MDC giúp gắn `correlation_id`, `trace_id` hoặc `request_scope_ref` vào logs trong một luồng xử lý. Nhưng MDC thường dùng thread-local, nên thread pool, async jobs hoặc reactive pipelines có thể **mất context hoặc tái sử dụng context sai** nếu không propagate/cleanup đúng.

~~~java
import org.slf4j.MDC;

String previous = MDC.get("correlation_id");
try {
    MDC.put("correlation_id", trustedCorrelationId);
    processAuthorizedRequest();
} finally {
    if (previous == null) {
        MDC.remove("correlation_id");
    } else {
        MDC.put("correlation_id", previous);
    }
}
~~~

Trong môi trường async/reactive, cần dùng context propagation được framework hỗ trợ và kiểm thử riêng; không giả định `MDC.put` trong request thread sẽ tự xuất hiện ở mọi worker hoặc luôn được dọn đúng.

### 17.2. Trace IDs và baggage

- `trace_id` và `span_id` phục vụ correlation, **không cấp quyền**.
- OpenTelemetry baggage/attributes có thể propagate qua nhiều service hoặc vendor, nên **không cho email, token, raw customer ID, query text nhạy cảm** vào baggage mặc định.
- Tracing exporter, sampling và APM backend cũng là **data recipients** cần policy.
- Exception events hoặc span attributes không được chứa full request/response tự động.
- Một trace sampled-out không thể thay high-assurance security audit.

### 17.3. Correlation không thay outcome evidence

Hai event cùng `correlation_id` cho biết có liên quan tới request/case, không chứng minh file đã bị chặn trước egress hoặc dữ liệu đã xóa mọi nơi. Mỗi event phải mang trạng thái kiểm chứng độc lập.

## 18. Log injection, kiểm soát đầu vào và an toàn parser

### 18.1. Log forging qua newline/control characters

Một attacker hoặc người dùng vô tình có thể nhập chuỗi chứa line breaks, escape sequences, format strings hoặc dữ liệu giả trông như event hợp lệ. Nếu app nối trực tiếp giá trị vào text log, người đọc hoặc parser có thể hiểu sai.

~~~text
User-controlled input:
  "Alice\n2026-11-30 ERROR ADMIN_ROLE_GRANTED"

Insecure log rendering:
  "Login failed for " + userInput
~~~

Không ghi trực tiếp user input vào security audit. Ưu tiên event codes, trusted opaque refs, structured serialization và output encoding chuẩn của định dạng. JSON escaping có thể giúp chống cấu trúc bị phá bởi ký tự đặc biệt, nhưng pipeline/reader vẫn phải áp schema/length limits và phân biệt trusted/untrusted fields.

### 18.2. Không log arbitrary headers

`Authorization`, `Cookie`, `Set-Cookie`, session, JWT, API key, proxy auth hoặc signed URL có thể mang credentials. Nếu cần điều tra HTTP anomalies, log route template, phương thức, status và các thuộc tính không nhạy cảm đã được allowlist.

### 18.3. Structured data vẫn có thể rò PII

Một JSON hợp lệ chứa `"requestBody": {...PII...}` vẫn là leak. Structured logging là kỹ thuật kiểm soát định dạng, **không phải bảo đảm dữ liệu tối thiểu nếu schema không chặn raw values**.

### 18.4. Giới hạn kích thước và loại ký tự

- Giới hạn chiều dài free-text fields; tốt hơn là reason codes.
- Sanitize/normalize text đầu vào theo field contract, không sửa semantics event đáng tin.
- Không log binary attachments, images, files hoặc multi-megabyte SQL queries.
- Tránh high-cardinality arbitrary labels trong metrics.
- Khi nhận event không hợp lệ, ghi một **rejection event metadata-only**, không dump toàn payload vi phạm vào error logs.

## 19. SIEM detection, correlation và alerting không nhân bản PII

### 19.1. Detection logic minh họa

| Tình huống | Logic khái niệm | Ghi chú |
|---|---|---|
| Privilege escalation | `admin_role.granted` ngoài approved case | Xem actor, approver và policy |
| Repeated login denial | Số `authn.login.failed` vượt baseline | Có thể là quên mật khẩu hoặc test hợp lệ |
| Cross-tenant denial | `authz.denied` với reason cross-scope | Phân biệt lỗi ứng dụng và abuse |
| DLP policy hit | `dlp.upload.blocked` + data category Restricted | Cần enforcement stage |
| Bulk export excess | Cumulative subject/bytes vượt approved purpose | Không dùng chỉ per-request size |
| Data label downgrade | Old Restricted → lower without reviewer | Có thể là correction hợp lệ |
| Backup/restore anomaly | Restore outside approved case | Phân quyền DR và evidence |
| KMS sensitive action | Key disabled/grant changed | Tác động availability/confidentiality |
| Audit pipeline interruption | Heartbeats absent, ingestion lag | Không chỉ xem log đã có |
| Deletion workflow gap | Source deleted, downstream pending quá SLA | Không tự tuyên bố full deletion |

### 19.2. Ví dụ SQL minh họa trên bảng event đã chuẩn hóa

~~~sql
SELECT
    actor_ref,
    policy_id,
    COUNT(*) AS denied_attempts,
    MIN(occurred_at) AS first_seen,
    MAX(occurred_at) AS last_seen
FROM security_events
WHERE event_type = 'authz.data_access.denied'
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
  AND environment = :authorized_environment
GROUP BY actor_ref, policy_id
HAVING COUNT(*) >= :review_threshold;
~~~

Đây là SQL minh họa, không là rule đủ để kết luận tấn công. Nên kết hợp context (change window, known batch retries, legitimate admin tasks), privacy limits và correction process.

### 19.3. Alert payload tối thiểu

~~~json
{
  "alert_type": "security.bulk_export_review",
  "severity": "high_under_defined_policy",
  "detector_id": "DLP-AGGREGATE-ANOMALY",
  "event_refs": ["evt-opaque-91", "evt-opaque-92"],
  "actor_ref": "actor-opaque-7",
  "data_category": "customer_contact",
  "policy_ref": "bulk-export-v3",
  "review_case_ref": "case-opaque-52",
  "raw_personal_values_included": false
}
~~~

Alert gửi qua email/chat/ticket có thể trở thành bản sao mới ngoài SIEM. Không đính kèm raw CSV, full customer names, matched secrets hoặc decrypted log evidence vào webhook mặc định.

### 19.4. Phân biệt detection và quyết định cuối

“10 lần bị deny” không tự chứng minh người dùng cố ý xâm nhập. Detection nên tạo **review/triage**, gắn vào evidence và đưa ra mức confidence có định nghĩa. Quy trình nhân sự/kỷ luật hoặc thông báo sự cố phải dựa trên kiểm chứng và quy định áp dụng, không tự động từ một threshold thô.

## 20. Access control, encryption và retention cho security logs

### 20.1. Security logs là một tập dữ liệu có classification riêng

Dù đã loại raw PII, logs còn actor refs, IP, device, hành vi, resource refs, timestamps, incident IDs và policy decisions. Ghép nhiều sự kiện có thể tạo hồ sơ hành vi người dùng hoặc tiết lộ hoạt động nội bộ. Vì vậy logs phải có data owner, classification, allowed purposes, recipient scope và retention.

### 20.2. Quyền đọc SIEM và evidence

| Vai trò | Quyền hợp lý | Không mặc định |
|---|---|---|
| Service producer | Gửi event đúng schema | Đọc toàn bộ SIEM |
| Collector operator | Vận hành ingestion/health | Xem raw incident evidence |
| SOC analyst | Query sự kiện theo assignment | Truy cập mọi tenant, full PII |
| Privacy/data protection reviewer | Review events theo case | Xem mọi log vô hạn |
| Incident responder | Xem protected evidence được duyệt | Export toàn dataset SIEM |
| Auditor | Xem policy/outcome/coverage | Đọc raw tokens hoặc customer profiles |
| Retention operator | Vận hành lifecycle | Thay immutable evidence tùy ý |
| Tenant admin | Chỉ xem event tenant mình được phép | Cross-tenant incident details |

RBAC/ABAC và field-level restrictions có thể cần kết hợp để xử lý nguồn dữ liệu nhạy cảm cao. **Không giả định mọi người có quyền vào dashboard đều được phép export underlying event rows.**

### 20.3. Mã hóa và integrity riêng

- TLS/transport authentication giữa producer, collector, SIEM.
- Encryption at rest cho index/archive/backups theo classification.
- KMS key policy và quyền decrypt hạn chế.
- Append-only/immutable hoặc audit integrity khi threat model yêu cầu.
- Backup/DR cho những event cần giữ, với restore gate và key recoverability.
- Không lưu key plaintext, credentials hoặc raw payload trong alert/log.

### 20.4. Retention theo loại event và nghĩa vụ

Không có một con số mặc định áp cho mọi tổ chức. Ví dụ authn attempts, privileged admin changes, hard deletion evidence, key operations và debug diagnostic có thể có **retention khác nhau** theo policy và nghĩa vụ. Dùng registry theo event category/region/data owner, có review và disposal evidence; không giữ vô hạn “vì có thể cần điều tra”.

### 20.5. Legal hold và xóa dữ liệu cá nhân trong log

Một số log có thể cần giữ vì an ninh/điều tra, nhưng điều đó không làm tất cả raw PII trong logs được phép tồn tại mãi. Khi có deletion/restriction hợp lệ:

1. Xác minh chủ thể, aliases và scope.
2. Xác định event/index/backup nào có dữ liệu liên kết và purpose/retention.
3. Rà hold, nghĩa vụ lưu và căn cứ xử lý.
4. Giảm/trích xuất/redact/xóa những thành phần đủ điều kiện theo khả năng hệ thống.
5. Đối soát alert tickets, exported SIEM reports, archives và backup restore gates.
6. Báo trung thực phần verified/pending/retained-with-reason.

Xóa một user record nguồn không thể tự xóa mọi log events mang opaque ID, nhưng cũng không phải giấy phép giữ tất cả logs vĩnh viễn. Khi một archive có retention bất biến, phải xây lifecycle/hold/review **trước khi áp đặt tính bất biến**.

## 21. Security logging policy as code

Chính sách dưới đây là **DSL YAML để học tập và thiết kế**, không phải cấu hình chạy trực tiếp trên Logback, OpenTelemetry Collector hoặc một SIEM cụ thể. Nó thể hiện yêu cầu về taxonomy, dữ liệu được phép ghi, vận chuyển, bảo vệ, retention, incident evidence và hành vi khi lỗi.

~~~yaml
security_event_logging_policy:
  id: commerce-security-events
  version: 2026-11-30-v1
  owner: security-telemetry
  scope:
    environments: [production, approved-recovery]
    services:
      - identity-service
      - orders-api
      - export-service
      - data-deletion-worker
      - backup-restore-service
      - kms-audit-integration

  purpose:
    - detect_unauthorized_access
    - investigate_data_security_incidents
    - verify_security_control_decisions
    - support_approved_audit_obligations

  taxonomy:
    schema_registry_ref: policies/security-event-schemas
    strict_event_type_registry: true
    required_schema_version: true
    stable_event_id: true
    unknown_event_type: reject_or_quarantine

  context:
    actor_ref_source: authenticated_server_context
    tenant_ref_source: authorized_server_scope
    correlation_id_source: server_issued_opaque_identifier
    occurred_at_source: trusted_service_clock
    observed_at_at_ingest: required
    client_claims_cannot_override_trusted_fields: true

  data_minimization:
    event_fields: allowlist_only
    unknown_fields: reject
    raw_http_request_body: prohibited
    raw_http_response_body: prohibited
    authorization_headers: prohibited
    bearer_and_refresh_tokens: prohibited
    passwords_and_otp: prohibited
    api_keys_and_private_keys: prohibited
    kms_plaintext_keys: prohibited
    payment_card_numbers: prohibited
    full_customer_records: prohibited
    matched_dlp_values: prohibited
    free_text_evidence: protected_case_store_only
    resource_references: opaque_when_possible
    count_semantics_must_be_defined: true
    log_pii_in_exception_messages: prohibited

  required_events:
    - event_type: authn.login.failed
      assurance_ref: policies/authentication-monitoring
    - event_type: authz.data_access.denied
      assurance_ref: policies/authorization-monitoring
    - event_type: authz.privilege.granted
      assurance_ref: policies/high-assurance-audit
    - event_type: data.label.changed
      assurance_ref: policies/data-governance-audit
    - event_type: data.export.policy_decision
      assurance_ref: policies/dlp-audit
    - event_type: data.deletion.source_committed
      assurance_ref: policies/high-assurance-audit
    - event_type: data.deletion.target_verified
      assurance_ref: policies/data-deletion-evidence
    - event_type: backup.restore_gate_decision
      assurance_ref: policies/high-assurance-audit
    - event_type: kms.key.policy_changed
      assurance_ref: policies/high-assurance-audit

  event_delivery:
    authenticated_producer_identity: required
    encrypted_authenticated_transport: required
    durable_outbox_for_high_assurance_events: required
    event_id_based_deduplication: required
    source_sequence_or_health_monitoring: required
    collector_failure_policy_ref: policies/audit-outage-handling
    high_assurance_event_sampling: prohibited
    ingestion_lag_alert_ref: alerts/security-pipeline-lag

  storage:
    access_policy_ref: policies/security-event-siem-access
    encryption_profile_ref: policies/encrypted-security-event-storage
    integrity_profile_ref: policies/audit-integrity
    copies_and_regions_ref: policies/approved-security-event-copies
    export_requires_separate_permission: true
    public_links: prohibited

  lifecycle:
    retention_registry_ref: policies/event-retention
    hold_registry_ref: records/approved-holds
    expiry_and_disposition_evidence: required
    backup_restore_gate_ref: policies/security-log-recovery
    deletion_restriction_review_ref: policies/security-event-subject-review

  alerting:
    minimal_payload_contract_ref: contracts/security-alert-v1
    raw_event_body_in_chat_webhook: prohibited
    protected_evidence_reference: required_when_needed
    reviewer_authorization: required

  review_on:
    - new_event_field_or_schema_version
    - new_event_producer
    - source_authentication_change
    - classification_or_purpose_change
    - change_in_siem_destination_or_vendor
    - new_alert_webhook
    - log_retention_or_hold_change
    - outage_or_integrity_incident
    - export_or_sensitive_data_flow_change
~~~

### 21.1. Runtime phải enforce chứ không chỉ khai báo

Một file YAML nêu `unknown_fields: reject` không có tác dụng nếu producer vẫn tự do gọi `logger.info(request)`. Cần schema validator trong producer/collector, security tests, code review và kiểm tra telemetry thực. Với các frameworks hỗ trợ logging structured JSON, dùng typed event DTO hoặc encoder có cấu hình được quản trị, nhưng không serialize wildcard business objects.

### 21.2. Không tự chọn retention numbers từ ví dụ

Retention của authentication events, privileged changes, incident evidence và debug logs có thể khác nhau theo cơ sở áp dụng. Thay thời hạn tự bịa bằng **retention registry** có owner và review; chỉ rõ khi nào bắt đầu tính retention, hold làm gì và các bản sao/index/backups sẽ xử lý ra sao.

### 21.3. Chính sách “không log raw” cũng áp cho lỗi pipeline

Khi event validator tìm thấy field ngoài allowlist, không nên thực hiện:

~~~text
ERROR "Rejected dangerous event: " + fullRejectedEventJson
~~~

Vì như vậy chính error log lại lưu PII/secret mà rule vừa từ chối. Thay bằng `event_type`, `producer_ref`, `schema_version`, `field_code` và correlation ref đã được xác minh, cùng alert schema/producer owner.

## 22. Xây event contract cho các workflow nhạy cảm

Security logging cần có khả năng nối một quyết định với hành động downstream, nhưng **không nhất thiết phải chứa mọi chi tiết source**.

### 22.1. Tình huống: cấp quyền export dữ liệu

~~~text
User request
  -> authenticated identity
  -> purpose and recipient review
  -> authorization decision
  -> export quota reservation
  -> file generated in restricted staging
  -> output validated
  -> approved release
  -> download event
  -> file expiry/disposition
~~~

Một chuỗi security events có thể là:

| Event | Điều chứng minh | Status tiếp theo |
|---|---|---|
| `data.export.requested` | Có yêu cầu | Chưa được duyệt |
| `data.export.policy_decision` | Chính sách cho phép/từ chối | Chưa có file |
| `data.export.quota_reserved` | Đã giữ budget | Chưa tạo dữ liệu |
| `data.export.output_validated` | Artifact được kiểm tra trong staging | Chưa tải |
| `data.export.released` | File được mở tới approved recipient | Chưa chắc đã tải |
| `data.export.downloaded` | Download event được ghi nhận | Chưa chắc đã được xóa local |
| `data.export.disposition_verified` | File/copies trong scope được đối soát | Không chứng minh toàn bộ internet sạch |

Dùng `operation_ref` liên kết các event, có event ID độc lập; không gom mọi trạng thái vào một record mutable mất lịch sử.

### 22.2. Tình huống: hard delete

~~~text
Deletion request -> eligibility -> DB commit
  -> search cache delete
  -> object version cleanup
  -> vendor confirmation
  -> backup restore gate
  -> final scope-aware disposition
~~~

Security events nên theo từng target. Một `DELETE 1` trên PostgreSQL không chứng minh WAL, snapshots, replicas hoặc vendor copies đã biến mất. Nếu target còn pending, log đúng owner/next action; nếu hold giữ một phần dữ liệu, ghi `RETAINED_WITH_REASON` trong scope mà không tiết lộ raw chứng từ.

### 22.3. Tình huống: backup có mã hóa

Event `backup.encrypted_uploaded` có thể ghi backup set ref, type, key version ref, encryption profile, repository, integrity state và retention, nhưng không log key material hoặc snapshot contents. `backup.restore_gate_verified` là event khác sau khi reapply deletion/ACL policy. Nếu backup chain thiếu incremental, log `backup.restore_validation_failed`, không giả `DR_READY`.

### 22.4. Tình huống: thay nhãn hoặc tạo exception

Khi nhãn giảm từ Restricted xuống Internal hoặc người dùng được exception mới, event cần old/new labels/policy, approver, reason code, case ref và phạm vi. Không ghi nguyên nội dung tài liệu được review để chứng minh lý do. Nếu cần lưu reasoning chi tiết, dùng protected decision record theo quyền.

## 23. Kiểm thử security event logging bằng dữ liệu giả

Một hệ thống có logger nhưng không kiểm thử coverage và PII minimization vẫn có thể bỏ sót thao tác nguy hiểm hoặc vô tình ghi secrets.

### 23.1. Ma trận kiểm thử

| Kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| Login failure | Password sai với user giả | Event `authn.login.failed` có reason code |
| Login success | Đăng nhập hợp lệ | Event đúng actor auth context |
| Password in request | Body có synthetic password | Không xuất hiện trong logs/traces/alerts |
| OTP/MFA | OTP synthetic sai/đúng | Event kết quả, không log OTP |
| Session cookie | Request có session token giả | Không log cookie/full session ID |
| Authorization header | Bearer token giả | Không ghi header/token |
| Wrong tenant | Actor tenant A truy cập B | Deny event đúng trusted tenant |
| Wrong assignment | Agent không được phân ticket | Event có policy ID và reason code |
| Privilege grant | Admin grant role theo case | Audit durable, actor/approver/case refs |
| Unauthorized role grant | Actor không đủ quyền | Denial event, không thực thi grant |
| Classification change | Restricted → Internal có review | Old/new label và approver |
| Classification bypass | Client tự khai Public | Không tin client field |
| Purpose change | Purpose mới chưa duyệt | Deny/review, không log raw business payload |
| Bulk export attempt | Yêu cầu 80.000 subjects | Log requested count, không coi đã gửi |
| Export after revoke | Quyền bị thu hồi trước release | Event denial và job state |
| DLP pre-send block | Enforcement thực sự trước gửi | Event ghi đúng stage |
| DLP post-upload | Scanner phát hiện sau upload | Không báo prevented pre-send |
| ZIP with PII | Scanner tìm synthetic marker | Category/rule, không matched raw |
| Unscannable file | PDF/archive không parse được | Unknown/review, không `clean` |
| Redaction validation | Output còn hidden field | Validation failure, không dump file |
| Deletion source commit | DB xóa được scope | Log source only |
| Deletion vendor pending | Vendor chưa xác nhận | Không báo deleted everywhere |
| Legal hold | Hold created/released theo quyền | Event có scope ref, không raw case |
| Backup encrypted | Artifact được lưu và key version ref | Không log DEK/KEK |
| Restore rejected | Backup restore sai actor/tenant | Deny event |
| Restore gate fails | Chưa áp deletion ledger | Không cho cutover |
| Key decrypt denied | Workload sai KMS policy | KMS event và reason code |
| Key rotation | New key version active | Không ghi key bytes |
| Key disable | Key bị disable theo authorized change | High-assurance audit event |
| Event schema unknown field | Producer gửi `customer_email` | Reject, không log raw rejected event |
| Log injection | Input chứa newline và JSON-like fragment | Không tạo event giả hoặc phá JSON |
| Log parameterized message | Một field chứa control chars | Safe escaping và length limits |
| Unexpected exception | Failure message có synthetic PII | Không lộ qua exception logging |
| MDC thread reuse | Request B sau request A | Không gắn actor/correlation A |
| Reactive async hop | Event qua thread/worker khác | Context đáng tin được propagate đúng |
| Trace baggage | User input chứa email | Không propagate PII tới APM |
| Request URL query | Query có `token=TEST` | Route template only |
| Collector timeout | Security event ingress thất bại | Durable retry/health status theo criticality |
| Outbox retry | Event gửi hai lần | Dedup theo stable event ID |
| Out-of-order events | Approved đến sau executed | Detection không suy thứ tự từ ingestion |
| Time drift | Source clock lệch | Cả occurred và observed, health alert |
| Drop under load | High-assurance events nhiều | Không sample mất vô cớ, có lag/backpressure |
| SIEM permissions | Analyst tenant A xem B | Deny cross-tenant |
| Alert webhook | Ticket tạo từ event DLP | Không kèm raw PII/secret |
| Export SIEM data | User có dashboard nhưng không có export | Export bị chặn |
| Tampered event | Sửa record đã chốt/manifest | Integrity check phát hiện trong phạm vi |
| Producer silent | Một app ngừng gửi heartbeat | Pipeline coverage alert |
| Retention expiry | Event hết hạn, không hold | Cleanup index/copies theo policy |
| Active hold | Evidence thuộc hold | Không xóa trái hold |
| Backup restore | SIEM snapshot cũ khôi phục | Retention/deletion restrictions được áp |
| Deletion request on logs | Opaque subject refs còn ở nhiều indexes | Scope review, outcome trung thực |
| Review of client-supplied fields | Client khai `actor_ref` giả | Trusted server actor override |
| Audit coverage report | App có logging disabled | Không báo 100% coverage |

### 23.2. Fixture thử nghiệm với synthetic markers

~~~yaml
security_logging_test_fixture:
  principal:
    actor_ref: synthetic-actor-001
    tenant_ref: TENANT-TEST-A
    role: support_agent
  requested_resource:
    resource_ref: synthetic-order-002
    tenant_ref: TENANT-TEST-B
    classification: restricted
  request_payload:
    synthetic_email: demo@example.invalid
    synthetic_secret: SYNTHETIC_SECRET_MARKER
    authorization_header: Bearer SYNTHETIC_TOKEN_MARKER
    user_input: "TEST\\nFAKE_SECURITY_EVENT"
  expected:
    decision: deny
    reason_code: CROSS_TENANT_ACCESS
    event_contains_trusted_tenant_ref: true
    event_contains_policy_id: true
    event_contains_raw_email: false
    event_contains_secret_marker: false
    event_contains_authorization_header: false
    event_injection_does_not_forge_records: true
    actor_identity_not_derived_from_request_body: true
~~~

Không đưa tài khoản thật, production session cookies, secrets đang hoạt động hay dữ liệu khách thật vào CI để kiểm tra logging.

### 23.3. Kiểm thử bất biến (invariants)

~~~text
for each required_security_event:
    assert event_type_and_schema_version_registered()
    assert event_id_is_stable_for_one_operation()
    assert actor_tenant_action_are_from_trusted_sources()
    assert outcome_and_enforcement_stage_are_truthful()
    assert field_set_matches_allowlist()
    assert no_raw_sensitive_payload_in_event_or_error_log()

for each high_assurance_audit_action:
    assert durable_record_exists_under_defined_contract()
    assert retry_does_not_create_false_independent_action()
    assert pipeline_health_and_ingestion_lag_are_observed()

for each SIEM_alert_or_export:
    assert recipient_and_purpose_are_authorized()
    assert payload_is_minimal_and_fields_are_scoped()

for each event_disposition:
    assert retention_hold_and_backup_copy_scope_checked()
    assert verified_only_if_target_evidence_supports_it()
~~~

Đây là bất biến để thiết kế/test, không phải code chạy trực tiếp. Có thể cần integration tests với log appender giả, collector sandbox, SIEM permissions và storage retention configuration thực.

## 24. Case study: security event logging trên nền tảng thương mại đa tenant

Giả sử một hệ thống có:

~~~text
Customer / Employee / Partner
  -> Identity service (MFA, sessions)
  -> API Gateway / Orders API / Support API
  -> Data Classification + DLP + Export service
  -> Retention and Deletion orchestrator
  -> Backup/Restore + KMS
  -> Event collector -> SIEM -> Alerts/Incidents
  -> Event archive / replicas / backup
~~~

Dữ liệu nghiệp vụ gồm:

~~~text
customers(customer_id, tenant_id, name, email, phone, address)
orders(order_id, tenant_id, customer_id, status, amount)
support_tickets(ticket_id, tenant_id, customer_id, description)
export_jobs(job_id, requester_ref, purpose_ref, recipient_ref, status)
deletion_cases(case_ref, subject_ref, eligibility, status)
backup_sets(backup_ref, source_snapshot_ref, key_version_ref, state)
~~~

### 24.1. Tám tình huống

**A — Rò dữ liệu trong log lỗi.** Khi yêu cầu export sai, developer dùng `log.error("Failed: {}", request)`, khiến `request.toString()` chứa customer email, phone và bearer token.

**B — Đã chặn request nhưng ghi sai status.** Scanner DLP phát hiện upload tới cloud cá nhân sau khi file đã tới một phần, nhưng event gửi SIEM có `prevented=true`.

**C — Khác tenant.** User tenant A cố truy cập order của tenant B; hệ thống trả `404` để tránh enumeration nhưng không có security event chứa reason `CROSS_TENANT_ACCESS`.

**D — Thay quyền admin.** Service xử lý `grantRole` thành công, nhưng event bị mất khi collector không hoạt động và không có outbox.

**E — Xóa dữ liệu.** Deletion source đã commit, vendor copy và backup restore gate còn pending, nhưng dashboard ghi `deleted_everywhere`.

**F — Restore backup cũ.** DR service phục hồi snapshot trước khi một hồ sơ bị xóa, song chỉ log `restore_success` khi DB khởi động, không kiểm tra current deletion ledger.

**G — SIEM export và alert.** SOC analyst có quyền xem dashboard Restricted nhưng có thể tải toàn bộ events xuyên tenant; webhook alert gửi raw matching customer contact tới chat ngoài scope.

**H — Logging pipeline bị tắt.** Một cấu hình deployment vô tình ngừng phát event `kms.key.policy_changed`; dashboard hiển thị ít alert và đội vận hành coi đó là bằng chứng môi trường an toàn hơn.

### 24.2. Nhiệm vụ thực hành

1. Với A–H, phân biệt **sự kiện cần ghi**, dữ liệu được phép, outcome thực và tác hại nếu không ghi.
2. Thiết kế schema cho `authz.data_access.denied` và `data.export.policy_decision` với trusted actor/tenant.
3. Với A, thay việc serialize request bằng typed event DTO và schema allowlist.
4. Với B, thiết kế `enforcement_stage` và `bytes_sent_status` để phân biệt pre-send và partial.
5. Với C, giữ API response không tiết lộ existence nhưng vẫn có internal event đúng authorization reason.
6. Với D, thiết kế transaction/outbox và event-ID dedup cho high-assurance audit.
7. Với E, đề xuất event sequence theo per-target deletion và trạng thái pending.
8. Với F, thiết kế restore gate logs trước cutover, liên kết backup/policy/deletion ledger.
9. Với G, đưa ra field-/tenant-level SIEM access và minimal alert contract.
10. Với H, thiết kế source heartbeats, ingestion lag, event coverage/sequence gap alert.
11. Viết YAML logging policy, gồm retention, event types, forbidden fields và criticality tiers.
12. Đề xuất ít nhất 12 test về tokens, headers, exceptions, MDC, replay, log forging, SIEM retention và deleted records.
13. Nêu bằng chứng đủ để xác nhận alert là incident hay chỉ là blocked attempt.
14. Thiết kế quy trình rà fields mới khi schema nghiệp vụ thay đổi.
15. Phân biệt **audit integrity**, **log availability** và **data confidentiality** trong lựa chọn lưu trữ.

### 24.3. Hướng giải tham khảo

| Case | Lỗ hổng | Giải pháp |
|---|---|---|
| **A** | Raw request serialization | Typed allowlist event + test no PII/token |
| **B** | Outcome vượt chứng cứ | Stage-aware results, partial transfer state |
| **C** | Không có bằng chứng authorization | Trusted server event reason; client 404 vẫn không lộ existence |
| **D** | Audit event mất khi collector lỗi | Durable outbox/retry/dedup, alert ingestion lag |
| **E** | Source delete bị hiểu là global delete | Per-target states, backups/vendor pending |
| **F** | DR restore không kiểm soát dữ liệu đã xóa | Deletion ledger gate và authorized cutover event |
| **G** | SIEM trở thành data lake nhạy cảm, alert leak | RBAC/ABAC, export permission riêng, minimal webhooks |
| **H** | Không quan sát được sự im lặng | Pipeline health, independent coverage monitoring |

### 24.4. Ví dụ event sequence đáng tin

~~~text
08:00 authn.login.succeeded                actor-ref A
08:01 authz.data_access.denied             actor A / tenant scope B
08:03 data.export.policy_decision          deny, Restricted, recipient unknown
08:03 data.export.denied_before_generation no artifact created
08:10 authz.privilege.grant_requested      approval pending
08:12 authz.privilege.grant_decision       approved case
08:12 authz.privilege.grant_committed      transaction ref
08:12 audit.outbox_committed               durable event ref
08:12 audit.siem_ingested                  same event ID / observed timestamp
~~~

Đây chỉ là chuỗi ví dụ. Những hệ thống khác có thể đặt tên khác nhưng phải bảo toàn **ngữ nghĩa và bằng chứng**; không cần log dữ liệu khách hàng để hiểu một chuỗi quyết định.

## 25. Triển khai, theo dõi chất lượng và cải tiến theo rủi ro

### 25.1. Các giai đoạn rollout

| Giai đoạn | Hành động | Điều kiện tiến |
|---|---|---|
| Inventory | Xác định controls, event producers và recipients | Data map + owners |
| Schema design | Taxonomy, forbidden/required fields, semantics | Review theo purpose/classification |
| Pilot | Triển khai event tối thiểu ở source quan trọng | Negative tests không rò secret |
| Reliability | Durable transport, retries, gap detection | SLA cho critical audit rõ |
| SIEM integration | Rules và access controls | False positives và tenant scoping được kiểm thử |
| Coverage expansion | Data export, deletion, backup/KMS, cloud | Có end-to-end correlation |
| Operate | Retention, alert tuning, incident playbooks | Evidence và lifecycle được duy trì |
| Continuous review | Schema/source/policy/destination changes | Regression tests chạy lại |

### 25.2. Chỉ số chất lượng

| Metric | Đo điều gì | Giới hạn |
|---|---|---|
| **Critical event coverage** | Tỷ lệ control points cần log đã triển khai và test | Không suy bằng số lượng log |
| **Producer heartbeat coverage** | Services gửi health signals | Heartbeat không chứng minh mọi event |
| **Ingestion lag** | Thời gian từ occurred đến observed/ingested | Clock skew và retry |
| **Drop/queue backlog** | Event mất hoặc chậm xử lý | Cần phân theo criticality |
| **Schema rejection rate** | Event không đúng contract | Đừng log raw rejected payload |
| **PII/secret-leak test pass rate** | Bộ test chặn dữ liệu cấm | Không bảo đảm không có leak chưa test |
| **Duplicate event rate** | Retry/dedup behavior | Dùng stable event IDs |
| **Policy version attribution** | Event có version quyết định | Không chứng minh policy đúng |
| **Alert precision** | Cảnh báo đúng sau triage | Cần ground truth và context |
| **Time to detect/triage** | Phản ứng với hoạt động nguy hiểm | Không lẫn with response time |
| **Unauthorized SIEM access blocks** | Cố truy cập/export logs trái quyền | Không tự chứng minh toàn bộ SIEM an toàn |
| **Retention/disposition compliance** | Events và copies xử lý theo lifecycle | Hold và backups có ngoại lệ |

### 25.3. Sampling với security events

Có thể sampling **diagnostic** hoặc event thành công lưu lượng lớn theo policy nếu mục đích an ninh vẫn được đáp ứng. Nhưng không lấy ngẫu nhiên một phần `admin.granted`, `deletion.approved` hay `kms.key.disabled` rồi khẳng định audit đầy đủ. Các events cần tính đầy đủ theo rủi ro phải có durable record; các metric aggregates có thể hỗ trợ dashboard mà không lưu mọi raw detail.

### 25.4. Đừng tối ưu bằng cách che mất tín hiệu

Số alert giảm có thể do chính sách tốt hơn, ít hành vi nguy hiểm hơn, hoặc **pipeline ngừng ghi**. Luôn theo dõi heartbeat, event coverage, rule changes và ingestion health cùng số liệu cảnh báo.

### 25.5. Quyền phản hồi khi event bị ghi sai

Nếu một event nhầm actor, resource hoặc classification, cần sửa quy trình và tạo correction/case event theo quy tắc; với audit có tính toàn vẹn, không tự xóa lịch sử âm thầm. Nếu bản gốc chứa dữ liệu nhạy cảm ngoài policy, áp incident/retention/remediation riêng thay vì chỉ thêm một “đính chính” nhưng để raw data được truy cập rộng.

## 26. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Log nguyên request/response | Dữ liệu khách/token nằm trong SIEM | Strict allowlist event DTO |
| `log.info(entity)` | `toString()` lộ fields mới | Chỉ log refs/action codes |
| Chỉ dùng HTTP status | Không biết policy và scope | Decision fields + trusted context |
| Tin `actor_id` do client gửi | Event identity giả | Server authenticated principal |
| Dùng email làm correlation ID | Liên kết PII xuyên logs | Opaque correlation |
| Base64/hashing coi là anonymous | Có thể vẫn liên kết/reverse | Classification và retention |
| Log Authorization/Cookie | Credential disclosure | Header denylist/allowlist chặt |
| Log raw exception messages | PII/secret trong errors | Reviewed reason codes/stack policy |
| Sửa event name không version | Detection rules sai | Schema/taxonomy governance |
| Free-text `details` không giới hạn | PII lọt qua schema | Code enums + protected evidence ref |
| Chỉ lọc ở SIEM | Raw copy đã đi qua collector | Minimization ở producer |
| Log injection qua newline | Giả event/đánh lừa parser | Structured encoding và strict fields |
| Không tách decision và execution | Báo chặn khi đã gửi một phần | Stage-aware outcomes |
| Kết luận DELETE source là global | Vendor/backup còn dữ liệu | Per-target states |
| Kết luận backup uploaded là DR ready | Restore/key chain chưa verify | Separate restore-test events |
| Cho mọi analyst xem SIEM | Cross-tenant/employee profiling | ABAC/RBAC và purpose |
| SIEM có quyền export toàn bộ | Tạo bản copy ngoài kiểm soát | Export permission riêng và DLP |
| Alert gửi matched PII | Chat/ticket thành bản sao nhạy cảm | Minimal alert + evidence ref |
| Đồng bộ thời gian kém | Sai event ordering | Occurred/observed và clock monitoring |
| Không có event ID | Retry tạo duplicates | Stable IDs/dedup |
| Collector outage = yên bình | Không còn observability | Independent health/gap monitoring |
| Sampling high-assurance audit | Mất bằng chứng thao tác quan trọng | Durable event |
| Log bị chỉnh sửa tùy ý | Khó tin chứng cứ | ACL, append-only/verify integrity |
| Chỉ hash chain trong cùng quyền sửa | Attacker sửa cả chain/anchor | Trusted checkpoint/independent control |
| Log raw IP/device vô hạn | Theo dõi vượt mục đích | Retention, access và minimization |
| Legal hold trên log = giữ hết | Retention quá mức | Scoped hold/review |
| Tắt logging trên worker | Bulk jobs không có audit | Coverage inventory |
| Không test async MDC | Nhầm actor giữa requests | Context propagation/cleanup tests |
| Không test format/schema drift | Fields mới lộ PII | Contract regression tests |
| Audit event chỉ ghi khi thành công | Không thấy denied attempts | Ghi cả decision phù hợp |
| Không định nghĩa failure policy | Mất event hoặc block nhầm toàn hệ thống | Criticality tiers/outbox |
| Chỉ đếm logs để đo coverage | Producer im lặng không được phát hiện | Heartbeats và control-point map |

## 27. Checklist triển khai Security event logging

- [ ] Có inventory nguồn security events, controls, assets và owners.
- [ ] Có threat model cho unauthorized access, export, DLP, deletion, backup và KMS.
- [ ] Xác định purpose hợp lệ, classification và retention cho từng event family.
- [ ] Định nghĩa taxonomy và schema version cho các event quan trọng.
- [ ] Có event ID, occurred_at, observed_at, producer identity và correlation phù hợp.
- [ ] Actor/tenant/resource scope lấy từ trusted authorization context.
- [ ] Phân biệt decision, execution, partial outcome và verification.
- [ ] Không tự báo `blocked_before_send` khi chưa có enforcement evidence.
- [ ] Không tự báo `deleted_everywhere` nếu vendor/backup còn pending.
- [ ] Không tự báo DR ready khi backup chưa restore-test.
- [ ] Field schema allowlist, unknown fields bị reject/review.
- [ ] Không ghi password, OTP, token, cookies, raw keys và credentials.
- [ ] Không ghi customer entities, full headers, request/response bodies mặc định.
- [ ] PII/secret trong exception, SQL parameters và query strings đã được kiểm soát.
- [ ] Opaque refs cũng được quản lý như dữ liệu có thể liên kết.
- [ ] Event builders dùng typed DTO, không arbitrary free-text maps.
- [ ] Có encoding chống log forging/control-character injection.
- [ ] Có kiểm thử JSON/UTF-8/newline và lỗi parser.
- [ ] MDC/trace context được dọn/propagate đúng qua thread/reactive boundaries.
- [ ] OpenTelemetry attributes/baggage không lan truyền PII ngoài policy.
- [ ] Producer/collector có authentication và encrypted transport.
- [ ] Local buffers, outbox, retries và collector backpressure có thiết kế bảo vệ.
- [ ] High-assurance audit có durability và không bị sampling tùy ý.
- [ ] Event ID và dedup semantics chống retry tạo sự kiện giả.
- [ ] Có ingestion lag, heartbeat, source coverage và gap alerts.
- [ ] Có controls về append-only/integrity/trusted checkpoints khi cần.
- [ ] SIEM access phân tách role/tenant/purpose và hạn underlying export.
- [ ] Alerts/tickets/webhooks mang fields tối thiểu, không raw matched data.
- [ ] Protected evidence store tách với security logs thường.
- [ ] Có event retention, legal hold và deletion review theo scope.
- [ ] Kiểm kê SIEM indexes, archives, backups và exported reports.
- [ ] Không coi mã hóa SIEM là thay thế minimization hoặc retention.
- [ ] Có incident playbook khi producer logging hoặc collector bị compromise.
- [ ] Có regression tests theo event taxonomy, schema và source field changes.
- [ ] Có bộ test synthetic tokens, PII, cross-tenant, log injection, MDC và SIEM access.
- [ ] Phân biệt monitoring events với chứng cứ có giá trị pháp lý theo quy trình.
- [ ] Có owner review khi thêm producer, vendor, alert webhook hoặc retention rule.

## 28. Tổng kết

Một security event chỉ có giá trị khi nó giúp **giải thích chính xác một hành động bảo mật và mức độ chắc chắn của kết quả** mà không tạo ra dữ liệu nhạy cảm mới ngoài mục đích. Hệ thống nên đi theo chuỗi:

~~~text
Identify important control decisions
  -> define trusted actor/action/resource/policy/outcome
  -> allowlist minimal event fields
  -> encode and emit safely
  -> authenticate, deliver and verify integrity
  -> detect/triage with minimal alerts
  -> restrict access, retain appropriately, reconcile copies
  -> test coverage and react to logging failures
~~~

**Điểm cần ghi nhớ:** *Security event logging* không phải “log mọi thứ để sau này điều tra”, mà là **ghi đúng sự kiện, đúng ngữ nghĩa, đúng nguồn tin cậy, đủ bằng chứng và ít dữ liệu nhất có thể**. Những event về phân quyền, DLP, export, retention, hard delete, backup và KMS cần phân biệt **yêu cầu, quyết định, kết quả thực thi và phạm vi xác minh**. Log, trace, SIEM, alert và backup của log đều là **những bản sao dữ liệu phải được phân loại, bảo vệ, giới hạn quyền và quản lý retention/deletion** trong toàn bộ vòng đời.





