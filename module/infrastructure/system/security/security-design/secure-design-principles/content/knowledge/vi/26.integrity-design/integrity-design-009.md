# Audit trail cho thay đổi quan trọng

## 1. Tại sao audit trail là một phần của Integrity design?

Trong hệ thống có dữ liệu nhạy cảm, tiền, quyền quản trị hoặc quyết định nghiệp vụ quan trọng, một bản ghi hiện tại chỉ trả lời được **“trạng thái bây giờ là gì?”**. Khi có tranh chấp hay sự cố, tổ chức còn phải trả lời:

- **Ai hoặc workload nào đã thực hiện thao tác**, với danh tính và quyền nào?
- **Hành động gì được yêu cầu**, trên tài nguyên/tenant nào, vì mục đích nào?
- **Điều gì thực sự thay đổi**, từ phiên bản nào sang phiên bản nào?
- **Khi nào** yêu cầu được nhận, commit, thực thi ở hệ thống ngoài và được ghi nhận?
- **Ai phê duyệt**, theo policy/approval nào, có thỏa mãn phân tách nhiệm vụ không?
- **Bản ghi có thể bị xóa, sửa, tạo giả hoặc chèn lại** sau sự kiện hay không?
- Khi thiếu bản ghi, liệu đó là **không xảy ra hành động** hay là **đường ghi audit bị lỗi/bị né**?

**Audit trail** là chuỗi bằng chứng về những sự kiện quan trọng trong vòng đời một tài sản, quyền hoặc giao dịch. Với thiết kế tập trung vào **integrity**, audit trail cần hỗ trợ **truy vết, phát hiện thay đổi trái phép, đối soát và điều tra**, đồng thời bảo vệ **tính toàn vẹn, nguồn gốc, thứ tự và tính đầy đủ** của chính dữ liệu audit.

Ví dụ: một API trả 200 cho thao tác **tăng hạn mức hoàn tiền** từ 1 triệu lên 100 triệu đồng. Nếu chỉ có dòng log “admin updated settings”, không biết actor, subject bị ảnh hưởng, trường nào đổi, phiên bản trước/sau, approval hay transaction ID, rất khó phân biệt một thay đổi hợp lệ với **privilege escalation**. Nếu cùng admin có thể xóa log, bản ghi càng không đáng tin.

Ngược lại, audit trail tốt không chỉ ghi tên sự kiện: nó liên kết **request → authorization → commit → downstream execution → outcome** bằng các ID và bằng chứng được tạo ở **đúng trust boundary**, có cách phát hiện **sự kiện thiếu, sai thứ tự, giả mạo hoặc bị sửa**.

Bài **“Audit trail cho thay đổi quan trọng”** thuộc chương **Integrity design**, module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung gắn với mục tiêu vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**; thực hành xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài học, bạn có thể:

1. Xác định hành động cần audit theo **mức ảnh hưởng và bất biến nghiệp vụ**, không ghi tùy tiện mọi request.
2. Thiết kế schema audit phân biệt **actor, effective identity, action, resource, tenant, before/after, decision, transaction và outcome**.
3. Phân biệt audit trail với **debug log, access log, event sourcing, business events, telemetry và forensic evidence**.
4. Xây đường ghi **đáng tin, chống bypass**, có chiến lược đúng khi transaction/queue/collector lỗi.
5. Thiết kế **append-only, IAM/SoD, tamper evidence, hash chain, ký/niêm phong, WORM, retention và quyền đọc** với hiểu biết về giới hạn từng cơ chế.
6. Kiểm chứng **đủ, đúng, không ghi trùng sai nghĩa, có thể liên kết xuyên dịch vụ, phát hiện gap và đối soát side effects**.
7. Thực hành threat model, kiểm thử âm/dương, lập kế hoạch giám sát và ADR cho audit trail.

> **Nguyên tắc:** “Có log” không đồng nghĩa “có audit trail đáng tin”; “audit đã ghi” cũng không đồng nghĩa “hành động đã commit”. Mỗi kết luận phải được hỗ trợ bằng **ý nghĩa sự kiện, điểm ghi và nguồn bằng chứng phù hợp**.

## 2. Phân biệt audit trail, log vận hành, event sourcing và bằng chứng

Các cơ chế có thể dùng chung pipeline, nhưng **câu hỏi và cam kết** khác nhau:

| Thành phần | Mục đích chính | Ví dụ | Không được suy diễn |
| --- | --- | --- | --- |
| **Application/debug log** | Chẩn đoán lỗi, hiệu năng | HTTP status, stack trace | Đầy đủ thay đổi nghiệp vụ hoặc chống sửa |
| **Access log** | Ghi truy cập/traffic | Principal, route, source, response | Request đã commit hoặc đúng dữ liệu được sửa |
| **Authorization decision log** | Ghi quyết định Permit/Deny và policy | U được Permit cho orders.update | Side effect chắc chắn đã xảy ra |
| **Audit trail** | Bằng chứng chuỗi thay đổi/authority/outcome quan trọng | Role grant v7→v8 do ai duyệt | Bằng chứng mật mã tự động, nếu storage còn có thể sửa |
| **Business/domain event** | Phân phối sự kiện cho hệ thống khác | order.paid, refund.approved | Mọi event đều bất biến, có đủ provenance |
| **Event sourcing** | Dùng event làm nguồn dữ liệu để tái dựng state | Các event của một aggregate | Không có lỗ hổng bảo mật, event store được audit độc lập |
| **Transaction journal/ledger** | Theo dõi các bút toán/chuyển trạng thái theo bất biến | Debit/Credit entries | Tự có separation of duties hoặc bảo vệ khỏi admin |
| **Forensic evidence** | Bảo toàn tài liệu/log/snapshot phục vụ điều tra | Disk image, evidence chain | Mọi dữ liệu log thông thường đều có chuẩn chứng cứ tương đương |

Một event sourcing store **có thể hỗ trợ audit**, nhưng nếu code chủ quản cho phép rewrite event stream, hoặc bỏ actor/approval/tenant, nó chưa đáp ứng yêu cầu. Một audit log chỉ chứa “request started” không xác nhận “transaction committed”; một log chỉ chứa “database updated” không giải thích ai có authority cho phép update.

### Định nghĩa ba trạng thái của một thay đổi

~~~text
Intent / Attempt:
  Actor yêu cầu sửa policy hoặc hoàn tiền.

Authorized / Validated:
  Hệ thống kiểm tra quyền và bất biến; quyết định Permit/Deny.

Committed / Executed:
  State thực sự commit hoặc provider thực sự nhận/hoàn thành thao tác.
~~~

Có thể có những trạng thái khác như **rejected, rolled_back, queued, executing, partially_completed, unknown_outcome, reconciled**. Hãy ghi **mốc có ý nghĩa** thay vì một dòng “success” trước khi side effect xảy ra.

### Không biến debug log thành audit bằng cách đổi tên

Ví dụ debug log:

~~~text
INFO 2026-12-03 update request /admin/limits succeeded
~~~

Ví dụ audit record có thể kiểm chứng hơn:

~~~json
{
  "event_type": "finance.refund_limit.changed",
  "event_schema_version": 2,
  "event_id": "evt-8cc2",
  "actor_ref": "user-17",
  "effective_principal_ref": "user-17",
  "resource_ref": "refund-policy-tenant-a",
  "tenant_ref": "tenant-a",
  "action": "refund_limits.update",
  "changed_fields": ["daily_limit"],
  "before_version": 41,
  "after_version": 42,
  "before": {"daily_limit": 1000000},
  "after": {"daily_limit": 100000000},
  "authorization_decision_ref": "decision-932",
  "approval_ref": "approval-223",
  "transaction_ref": "tx-811",
  "outcome": "committed",
  "recorded_at": "2026-12-03T09:15:08Z"
}
~~~

Các giá trị là **giả định để học**, không phải định dạng bắt buộc hay bằng chứng đã được ký. Mục **before/after** chỉ nên lưu **các trường thật cần chứng minh**, có bảo vệ dữ liệu nhạy cảm; không đổ nguyên đối tượng, token, password, private key hoặc PII vào audit.

## 3. Chọn thay đổi quan trọng: phân loại theo tài sản và hậu quả

Không phải mọi lần user mở trang hoặc mọi biến động của một ô UI đều cần bản ghi audit bền dài hạn. Ngược lại, **những thay đổi có thể ảnh hưởng quyền, tiền, dữ liệu nhạy cảm, tính toàn vẹn hay khả năng phục hồi** thường phải có nguồn bằng chứng rõ.

| Nhóm tài sản | Hành động ví dụ | Tại sao phải audit? |
| --- | --- | --- |
| **Identity & access** | Tạo/khóa user, gán role, thêm passkey, cấp API key, thay policy | Có thể mở đường truy cập trái phép |
| **Authorization control plane** | Đổi RBAC/ABAC/ReBAC policy, tenant mapping, trusted issuer | Thay cách hệ thống quyết định Permit |
| **Dữ liệu nghiệp vụ** | Đổi người sở hữu đơn, trạng thái order, tài khoản nhận tiền | Tác động giao dịch và trách nhiệm |
| **Thanh toán/phê duyệt** | Refund request, approve, execute, sửa threshold | Tiền, SoD, gian lận và nghĩa vụ đối soát |
| **Dữ liệu nhạy cảm** | Export PII, share báo cáo, thay retention/deletion, cấp access | Tăng số người/điểm có thể đọc dữ liệu |
| **Secrets/KMS** | Đổi key grants, rotate/disable/destroy key, bật decrypt | Đổi quyền bảo vệ/đọc tài sản |
| **Backup/recovery** | Xóa snapshot, thay vault lock, restore production | Có thể làm mất phục hồi hoặc hồi sinh quyền/dữ liệu cũ |
| **Deployment/CI** | Deploy release, sửa environment variables, đổi pipeline IAM | Có thể thay code/PEP trong production |
| **An ninh vận hành** | Bật break-glass, tắt alert, xóa audit, sửa log routing | Có thể che dấu hành vi hoặc làm giảm phòng vệ |
| **Quan hệ đa tenant** | Di chuyển resource giữa tenant, share cross-org | Nguy cơ BOLA/IDOR và rò dữ liệu |

### Phân biệt độ quan trọng của action

Một thao tác thay đổi **shipping_note** có thể cần audit cơ bản (actor, resource, thời điểm, version) nhưng **đổi bank account hoặc cấp GlobalAdmin** cần thêm **approval, evidence provenance, nghĩa vụ MFA/SoD và giám sát gần thời gian thực**.

Xác định yêu cầu theo:

1. **Mức độ nhạy cảm của tài sản.**
2. **Quyền bị thay đổi và số chủ thể bị ảnh hưởng.**
3. **Khả năng đảo ngược và side effect ngoài transaction.**
4. **Yêu cầu chứng minh/tranh chấp nội bộ, hợp đồng hoặc quy định áp dụng.**
5. **Rủi ro attacker sửa hoặc xóa bằng chứng.**
6. **Chi phí thu thập, dữ liệu cá nhân và thời hạn lưu thích hợp.**

Không tự gắn một mốc retention hay một “chuẩn compliance” cho mọi ngành. Tổ chức phải xác định **các event tối thiểu bắt buộc, độ trễ ghi, retention, quyền đọc và mức xác minh bằng chứng** theo nghiệp vụ/threat model.

## 4. Threat model: audit trail bị tấn công theo những cách nào?

Hãy giả định actor hợp pháp có thể bị chiếm session, một service account có quyền ghi bị lộ, hoặc người quản trị có thể thay cấu hình observability. Trong trường hợp đó, audit trail **không nên chỉ dựa vào thiện chí của application**.

| Mối đe dọa | Biểu hiện | Control cần xem xét |
| --- | --- | --- |
| **Omission** – bỏ ghi | Protected action xảy ra nhưng không có event | PEP/domain guard, transaction/outbox, reconciliation |
| **Tampering** – sửa | Người vận hành sửa event cũ trước khi bị điều tra | Append-only/IAM isolation, hash/signature/anchors, audit riêng |
| **Deletion** – xóa | Xóa segment, log rotation sai, rút retention | WORM/retention lock, independent copies, gap detection |
| **Fabrication** – giả | Tạo event “approved by CFO” không có approval thật | Authenticated producer, trusted approval references, verify provenance |
| **Replay/duplicate** | Đẩy lại message cũ làm tăng số lần thay đổi ghi nhận | Event ID, idempotency, version, dedupe semantics |
| **Reordering** | Sắp lại thứ tự để đổi diễn giải sự kiện | Per-resource sequence, commit positions, monotonic version |
| **Clock manipulation** | Đổi host time để hợp thức hóa thao tác | Trusted time sources, sequence, collector receive time, skew alerts |
| **Scope confusion** | Dùng subject/tenant từ header không đáng tin | Identity/resource lookup, tenant binding, actor chain |
| **Log injection** | Chèn newline/JSON khiến một field thành event giả | Structured schema, encoding, validation, parser boundary |
| **Sensitive-data leakage** | Audit chứa token, secrets, email, payload PII | Field allowlist, redaction tại nguồn, storage access control |
| **Denial of audit service** | Flood làm collector queue đầy, hết dung lượng | Rate/quota, backpressure, reserved capacity, fail-secure policy |
| **Control-plane takeover** | Tắt audit hoặc thay signing key bằng admin role | SoD, out-of-band alerts, independent trust/monitoring |
| **Partial side effect** | API ghi event “committed” nhưng DB rollback | Transactional evidence, outcome semantics, reconciliation |
| **Cross-region/account outage** | Cùng sự cố làm mất dữ liệu và bằng chứng | Separate failure domain, backup/DR, restore drill |

**Threat model phải gồm cả người có quyền sửa chính policy audit.** Nếu cùng principal vừa có quyền sửa giao dịch, xóa audit và thay key/alert, một hash ở cuối file do principal đó cũng tự quản lý không đủ tạo bằng chứng độc lập.

### Ba thuộc tính không được đánh đồng

- **Integrity:** record không bị thay trái phép mà không được phát hiện/kiểm soát theo mô hình.
- **Authenticity/provenance:** record xuất phát từ producer/authority nào, được chứng thực thế nào.
- **Completeness:** mọi hành động cần audit có được ghi đủ, kể cả khi producer không gửi record?

Hash chain hoặc chữ ký có thể hỗ trợ phát hiện **sửa nội dung của record đã được ghi**, nhưng **không tự chứng minh một event cần thiết chưa từng bị bỏ qua**. Muốn chứng minh completeness cần cơ chế bắt buộc ghi tại đường side effect, đối soát, sequence/gap monitoring và độc lập kiểm tra nguồn sự thật.

## 5. Data flow và trust boundaries của audit trail

~~~mermaid
flowchart LR
    U[Human / API Caller] -->|B1 request| API[Business API / PEP]
    W[Worker / Scheduled Job] -->|B2 operation| API
    API -->|B3 guarded change| DB[(Business DB)]
    DB -->|B4 transaction/outbox| OUT[(Durable Outbox)]
    API -.->|B5 authz decision event| POLICY[Policy / Decision Record]
    OUT -->|B6 event delivery| COL[Audit Collector]
    POLICY -->|B7 decision evidence| COL
    COL -->|B8 validate/enrich| STORE[(Protected Audit Store)]
    COL -->|B9 checkpoint/digest| ANCHOR[(Independent Integrity Anchor)]
    STORE -->|B10 restricted query| REVIEW[Auditor / Investigator]
    STORE -->|B11 alert signals| MON[Security Monitoring]
    STORE -->|B12 protected copy| BACK[(Independent Recovery Copy)]
    OPS[Admin / CI] -->|B13 config changes| CTRL[Audit Control Plane]
    CTRL -->|B14 audited control actions| COL
~~~

Đây là **kiến trúc tham khảo**, không phải khẳng định mọi event đều bắt nguồn từ DB; thao tác đọc/export, KMS key, vendor và control-plane event phải có producer và authoritative evidence riêng. B1–B14 đánh dấu **đường thay đổi trust, principal hoặc dữ liệu**.

### Phân trách nhiệm

| Thành phần | Trách nhiệm | Điều không được tin mù |
| --- | --- | --- |
| Caller | Gửi intent/request | Actor ID/role/tenant trong body/header tự khai |
| Business PEP | Chứng thực actor, authorize action/resource, chặn side effect | “is_admin=true” từ client hoặc Permit cũ khác scope |
| Transaction/data store | Xác nhận phiên bản/state thực đã commit | HTTP 200 có thể trả trước hoặc timeout không rõ commit |
| Outbox/CDC | Chuyển bằng chứng commit ra luồng xử lý | Delivery đúng một lần hoặc nội dung tự có integrity |
| Collector | Kiểm tra producer, schema, format, quotas, đưa vào storage | Producer tùy ý chọn “approved” hoặc timestamp là nguồn sự thật |
| Audit store | Lưu bền, phân quyền và hỗ trợ truy vấn | Admin storage luôn có thể xóa? phải kiểm tra thực |
| Integrity anchor | Lưu mốc digest/commitments độc lập | Anchor nhận dữ liệu thiếu vẫn không chứng minh completeness |
| Security/auditor | Truy vấn, đối soát, phát hiện bất thường | Quyền đọc không đồng nghĩa được sửa hoặc export mọi dữ liệu |

### Ranh giới đặc biệt: thay đổi bằng chính công cụ quản trị

**Tắt logging, đổi destination, rotate audit signing key, thay retention, tạo admin account hoặc xóa evidence** là những hành động cần audit riêng qua **đường độc lập hoặc append-only control plane**. Nếu chỉ gửi event “audit disabled” qua pipeline vừa bị tắt, hệ thống có thể **mất đúng record cần thiết nhất**.

## 6. Thiết kế schema audit: ai, làm gì, trên cái gì, vì sao và kết quả nào?

Một audit event tốt có cấu trúc **ổn định, phiên bản hóa và dễ đối soát**. Nên phân biệt metadata được **xác minh bởi hệ thống** với dữ liệu chỉ là **lời khai của caller**.

### Các nhóm trường

| Nhóm | Trường đề xuất | Cách sử dụng |
| --- | --- | --- |
| Định danh sự kiện | event_id, schema_version, event_type | Dedupe, parse đúng schema, version upgrade |
| Producer provenance | service/workload identity, issuer, environment | Biết ai có quyền phát event loại nào |
| Chủ thể thực | actor_ref, authenticated_principal_ref | Identity con người/service gây hành động |
| Chủ thể đại diện | on_behalf_of, delegated_actor, session_ref | Phân biệt impersonation/delegation |
| Tài sản | resource_type, resource_ref, tenant_ref | Ràng buộc đúng object và security boundary |
| Hành động | action, changed_fields, purpose_ref | Mô tả hậu quả nghiệp vụ thay vì URL tùy ý |
| Quyền/phê duyệt | decision_ref, policy_version, approval_ref | Chứng cứ authority và SoD |
| Trước/sau | before_version, after_version, minimal_before/after | Chứng minh thay đổi có thật và field nào đổi |
| Transaction | transaction_ref, aggregate_sequence, commit_position | Correlation, ordering, kiểm tra commit |
| Chuỗi xử lý | request_id, trace_id, job_id, causation_id | Liên hệ API → queue → worker → provider |
| Mốc thời gian | occurred_at, committed_at, ingested_at | Phân biệt thời điểm xảy ra/ghi nhận/nhận |
| Kết quả | attempted, denied, committed, failed, unknown | Tránh ghi nhầm outcome |
| Tính toàn vẹn | record_digest, previous_digest, signature_ref | Verify được nội dung và thứ tự trong phạm vi |
| Bảo mật audit | classification, retention_policy_ref | Giới hạn đọc, không giữ raw dữ liệu quá hạn |

Không nhất thiết mọi event đều phải chứa mọi trường. Chẳng hạn một lần login thất bại không có resource version; một DB commit không có external provider result; một policy change có before/after rule identifiers. **Event contract phải xác định trường bắt buộc theo event_type**, không chấp nhận record “success” thiếu actor hoặc resource chỉ vì JSON parse được.

### Bản ghi minh họa với actor và nguồn quyền

~~~json
{
  "schema": "com.example.security.audit.v2",
  "event_id": "evt-8c92",
  "event_type": "identity.entitlement.granted",
  "producer": {
    "workload_ref": "identity-governance",
    "environment": "production"
  },
  "actor": {
    "authenticated_subject_ref": "user-17",
    "effective_principal_ref": "user-17",
    "acting_on_behalf_of_ref": null
  },
  "target": {
    "resource_type": "tenant-entitlement",
    "resource_ref": "grant-721",
    "tenant_ref": "tenant-a"
  },
  "action": "accounts.role.grant",
  "purpose_ref": "access-request-229",
  "approval_ref": "approval-521",
  "policy_version": "iam-policy-41",
  "change": {
    "before_version": 0,
    "after_version": 1,
    "fields": {
      "role_key": "PrivacyReviewer",
      "scope_ref": "dataset-orders-a",
      "expires_at": "2026-12-03T16:00:00Z"
    }
  },
  "transaction_ref": "tx-733",
  "outcome": "committed",
  "occurred_at": "2026-12-03T09:32:00Z"
}
~~~

**Đây không phải token, chữ ký hay assertion mật mã**. Các trường role, approval và source cần được **đọc từ authoritative stores**; actor trong event phải đến từ **verified request/workload context**, không do caller tự ghi. Một object JSON đẹp vẫn có thể giả nếu bất kỳ producer nào cũng được publish sự kiện “entitlement.granted”.

### Event ID và idempotency

Event ID cần được tạo bởi nguồn tin cậy và **ổn định qua retry cùng một sự kiện**. Nếu producer tạo ID mới ở mỗi lần gửi lại, audit store có thể đếm một thay đổi thành nhiều thay đổi. Nhưng cũng không được gộp hai thao tác thực sự khác nhau chỉ vì cùng request_id hoặc cùng business key.

Thiết kế nên có:

- **Unique event_id** cho một audit event logic.
- **Transaction/aggregate version** để chứng minh thay đổi đã xảy ra.
- **Idempotency key** của business action, nếu có, để đối soát retries.
- **Attempt ID** riêng nếu cần phân biệt nhiều lần cố thực hiện một hành động bị Deny.

Một action có thể tạo **nhiều audit events hợp lệ**: attempt, authorized, committed, provider-confirmed. Đừng dedupe tất cả chúng thành một dòng chỉ vì cùng correlation ID; **event_type và phase** giữ ý nghĩa riêng.

## 7. Ngữ nghĩa actor: người yêu cầu, người thực thi và quyền đại diện

Một service có thể dùng credential mạnh để thay đổi database, nhưng **người chịu trách nhiệm nghiệp vụ** lại là user đã tạo yêu cầu. Nếu audit chỉ ghi **db_user=orders-service**, sẽ không biết ai đã yêu cầu; nếu chỉ ghi **user_17** trong JSON, có thể bỏ sót service thực thi hoặc đường impersonation.

### Ba principal cần phân biệt

~~~text
Human / Business Requester:
  U17 (người đề xuất hoàn tiền)

Authorization / Approval:
  U42 (người duyệt, không được trùng requester nếu SoD yêu cầu)

Executor / Workload Identity:
  refund-worker-prod (service thực thi lệnh với Payment Provider)
~~~

Một audit event **refund.executed** hữu ích nên liên kết:

- **requester_ref**: người đã yêu cầu, được xác minh ở API.
- **approver_ref/approval_ref**: người/record phê duyệt độc lập, còn hiệu lực.
- **executor_workload_ref**: service/workload dùng credential để gọi provider.
- **transaction_ref** và **resource/tenant/amount/currency** đã được phê duyệt.
- **provider_reference** và kết quả đã được xác nhận, nếu có.

**Không nâng quyền bằng cách gắn user ID vào message.** Worker phải xác minh nguồn gốc job và authority, còn audit ghi lại quá trình xác minh đó. Nếu attacker viết được queue payload `actor=admin`, giá trị ấy là **untrusted claim**, không phải nguồn danh tính.

### Delegation và impersonation

Khi Support **hỗ trợ thay mặt khách hàng**, cần lưu cả:

| Trường | Ý nghĩa |
| --- | --- |
| actor_ref | Nhân viên Support thực tế thực hiện |
| represented_subject_ref | Khách hàng được đại diện |
| delegation_ref | Quyền được cấp thay mặt, theo ticket/purpose/expiry |
| effective_scope | Tenant/resource/field/action mà delegation cho phép |
| initiating_session_ref | Phiên hoặc credential liên quan, dưới dạng tham chiếu an toàn |
| outcome | Điều gì đã thực thi trong phạm vi trên |

Không ghi “customer X changed own bank account” nếu thực tế Support đã thay. Không cho actor chọn một arbitrary `on_behalf_of` rồi tự ghi event như thể delegation đã được xác minh.

### Machine identity và automation

Với cron, CI hay background job không có human requester trực tiếp, ghi **workload identity, deployment/version, job owner, run_id, nguồn trigger và quyền execution**. Ví dụ **nightly-rotation** đổi secret theo policy có thể do automation hợp lệ thực hiện; audit cần thể hiện lý do/owner không phải một user giả “system”.

### Về dữ liệu định danh trong audit

Stable subject references hữu ích để đối soát qua đổi email/username. Tuy nhiên các ID vẫn có thể là **dữ liệu cá nhân hoặc nhạy cảm** trong ngữ cảnh cụ thể; không mặc định public. Hạn chế truy cập và lưu giữ, tránh raw phone/email nếu không cần.

## 8. Phân biệt attempt, authorization, commit và external outcome

Một sai sót lớn là ghi **“UPDATED” ngay sau khi policy trả Permit** dù transaction chưa commit. Cũng có lỗi ngược: thao tác đã commit nhưng audit event được gửi qua network độc lập bị mất, dẫn đến trạng thái **có thay đổi nhưng không có audit**.

### Dòng thời gian minh họa

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Orders API / PEP
    participant POL as PDP
    participant DB as Transactional DB
    participant OUT as Durable Outbox
    participant COL as Audit Collector
    U->>API: PATCH /orders/101/note
    API->>POL: Authorize actor/action/resource
    POL-->>API: Permit or Deny
    alt Deny
        API->>COL: Audit denied attempt (security event)
        API-->>U: Denied without business mutation
    else Permit
        API->>DB: Begin transaction, validate state/version
        API->>DB: Update approved field
        API->>OUT: Insert audit event in same DB transaction
        API->>DB: Commit business change + outbox together
        alt Commit success
            API-->>U: Success with committed version
            OUT->>COL: Deliver event (retry/idempotent)
        else Rollback or conflict
            API-->>U: Error / conflict
        end
    end
~~~

Sơ đồ sử dụng một **transaction DB** cho thay đổi và outbox; không bảo đảm business commit và **external collector** cũng atomic. Với một thao tác **Deny**, sự kiện audit về attempt có thể sử dụng một channel bảo vệ khác vì không có business transaction. Với **rollback**, không được giữ event **committed** đã chèn trong transaction bị rollback; nếu cần audit attempt/failed transaction, nó phải có **outcome riêng** và đường ghi an toàn.

### Bảng ngữ nghĩa event

| Event | Mốc phát | Điều được chứng minh | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| action.requested | Sau khi nhận request có identity phù hợp | Actor đã thử action | Được phép hoặc đã commit |
| authorization.denied | PDP/PEP từ chối | Request không được cho phép theo policy đó | Mọi đường bypass đều bị chặn |
| authorization.permitted | Quyết định policy | Điều kiện cấp quyền tại mốc đánh giá | State sau đó không đổi, transaction commit |
| object.changed | Sau commit hoặc qua outbox commit cùng transaction | Data store đã ghi đổi nếu event nguồn đáng tin | Các downstream side effects đã thành công |
| job.queued | Job record/outbox commit | Công việc đang chờ | Worker đã execute |
| provider.operation.accepted | Provider đã nhận request và trả receipt | Một bước được tiếp nhận | Outcome cuối đã thành công nếu async |
| provider.operation.confirmed | Verified provider final state | Side effect ngoài DB được xác nhận theo provider | Không có copy hay ảnh hưởng khác |
| transaction.reconciled | Workflow đối soát hoàn tất | Trạng thái giữa các hệ được thống nhất ở thời điểm đó | Không có race/sự kiện mới sau thời điểm đó |

**Audit outcome phải gắn với nguồn thẩm quyền**. Không cho caller tự gửi `committed=true` để collector tin giao dịch đã commit. Để kiểm tra tiền, cần evidence từ business transaction và/hoặc provider đúng nguồn.

## 9. Transactional outbox: tránh dual-write mất bằng chứng

**Dual-write không có transaction chung** thường gặp khi service cập nhật DB rồi gửi audit event tới broker:

~~~python
# SAI: DB commit xong, publish audit event có thể thất bại.
db.update_refund_limit(tenant_id, new_limit)
db.commit()
broker.publish("audit", {"event_type": "refund_limit.changed"})
~~~

Nếu broker timeout sau khi DB commit, service có thể trả success nhưng audit event bị mất. Nếu **publish trước DB commit**, audit có thể nói thay đổi đã xảy ra rồi DB lại rollback.

### Ghi business state và outbox cùng một transaction

~~~sql
-- SQL minh họa ý tưởng atomic DB transaction, không phải schema hoàn chỉnh.
BEGIN;

UPDATE refund_policies
SET daily_limit = :new_limit,
    version = version + 1
WHERE tenant_id = :trusted_tenant
  AND policy_id = :policy_id
  AND version = :expected_version;

-- Ứng dụng phải kiểm tra UPDATE tác động đúng 1 row trước INSERT.
INSERT INTO audit_outbox (
    event_id, aggregate_ref, event_type, payload, created_at
) VALUES (
    :trusted_event_id,
    :policy_id,
    'finance.refund_limit.changed',
    :validated_minimal_audit_payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

**Điều kiện:** update row count/constraints, quyền trên bảng, policy/version/approval, dữ liệu before/after được bảo vệ và payload được tạo trong **cùng ngữ cảnh transaction đáng tin**. Nếu update không thành công, phải rollback và không chèn committed event.

### Relay được phép gửi lặp

~~~text
Business transaction commit
  -> Outbox row committed
  -> Relay poll/CDC
  -> Publish to collector
  -> Collector validate and durably ingest
  -> Relay marks delivered or retries

Failure cases:
  ACK lost      -> relay sends again -> collector dedupes event_id.
  Broker down   -> outbox accumulates -> alert backlog, retry.
  Bad event     -> quarantine / repair with owner, not silent drop.
  Relay restart -> resumes from durable offset.
~~~

Không nên hứa **exactly-once delivery toàn hệ thống** chỉ vì dùng outbox. Thực tế thường có **at-least-once delivery** với idempotent consumption và xác minh sự kiện đã được lưu đúng một lần theo **event ID**. Một audit event **committed** chỉ hợp lệ khi business transaction có cùng mốc commit, không phải khi relay nhận message.

### Outbox cũng cần bảo vệ

- Workload chỉ có quyền ghi **các event type được cho phép** từ hoạt động hợp lệ; không tùy tiện ghi “role granted”.
- Relay/consumer chỉ có quyền đọc/phát các record được giao, không tự sửa payload lịch sử.
- Bảng outbox, offsets và producer credentials có audit/control riêng.
- Backlog size, lag, gap và poison events được giám sát; không xóa vô hạn các record chưa gửi.
- Retention outbox được tính cùng bằng chứng **đã ingest bền** và khả năng replay, không chỉ thời gian từ insert.

### Nếu DB không hỗ trợ transaction chung?

Có thể cần native change streams, database audit hooks, event sourcing hoặc workflow/saga có **outcome và reconciliation** rõ. Ví dụ KMS grant modification không diễn ra trong DB transaction của Orders API. Khi đó phải định nghĩa **authoritative event source**, correlation IDs, receipt/response semantics và cách phát hiện thay đổi chưa có bản ghi audit; không giả vờ atomicity giữa các hệ khác nhau.

## 10. Thay đổi từ bên ngoài transaction: API provider, queue và workflows

Audit của thao tác tài chính, email, export hoặc thay quyền cloud thường đi qua **nhiều hệ thống không có transaction chung**:

~~~text
RequestRefund (User)
    -> Authorization + Approval store
    -> RefundCommand committed
    -> Job queued
    -> Worker claims command
    -> Payment Provider receives operation
    -> Provider outcome verified
    -> DB marks Completed / Unknown / ReconciliationRequired
~~~

**Không ghi một record “refund successful” chỉ vì worker đã gọi HTTP endpoint**. Network timeout không cho biết provider đã xử lý hay chưa. Hãy có các event phase rõ ràng:

| Phase | Event đề xuất | Giải thích |
| --- | --- | --- |
| Request accepted | refund.requested | Có intent đã được kiểm tra đầu vào |
| Approval applied | refund.approved | Người duyệt, payload/version và thời hạn được xác minh |
| Execution claimed | refund.execution.claimed | Worker được phép xử lý theo state machine |
| Provider request sent | refund.provider.submitted | Đã gửi lệnh; chưa chắc thành công |
| Result unknown | refund.provider.unknown | Timeout/chưa thể kết luận, cần đối soát |
| Confirmed | refund.provider.confirmed | Có bằng chứng kết quả đúng từ provider |
| Reconciled | refund.reconciled | DB/command/provider outcome đã đối soát |

### Nguyên tắc không lẫn ngữ nghĩa

- **Attempt** không phải **commit**.
- **Queued** không phải **executed**.
- **HTTP 200** không tự bảo đảm provider cuối đã settle nếu API trả accepted/async.
- **Provider receipt** không tự chứng minh action đó đã được phép theo policy nội bộ.
- **Retry** không nên tạo record “thực thi lần 2” nếu đó là cùng một business operation chưa đổi; nhưng cần ghi được các **attempts thực tế**.
- **Compensation** là một action mới (hoàn tác/sửa) cần audit riêng; không xóa event lỗi cũ để làm sạch lịch sử.

### Các thay đổi tài nguyên ngoài phạm vi service

Cloud IAM, KMS, CI/CD, database DDL, Kubernetes RBAC, vendor admin portal và object storage policy có thể bị thay qua console/CLI trực tiếp. Nếu chỉ audit business API, sẽ thiếu những đường này. Cần tiếp nhận **control-plane/native audit events** hoặc control tương đương, đối chiếu **effective state** và lưu bằng chứng trong vùng riêng.

## 11. Thời gian, thứ tự và correlation trong hệ phân tán

Một audit trail cần diễn giải **trình tự sự kiện**, nhưng **timestamp giữa các host không bảo đảm thứ tự tuyệt đối**. Clock có thể lệch, NTP gặp sự cố, một event đến trễ hoặc một worker xử lý lại job cũ. Vì vậy nên lưu nhiều loại mốc thời gian và nguồn thứ tự khác nhau.

### Mỗi đồng hồ trả lời một câu hỏi khác

| Mốc | Nguồn | Diễn giải |
| --- | --- | --- |
| occurred_at | Producer đã xác minh | Producer cho rằng event xảy ra lúc nào |
| committed_at / DB commit position | Data store/transaction system | Thời điểm hoặc vị trí thay đổi được commit |
| ingested_at | Audit collector | Collector nhận được event lúc nào |
| sealed_at | Integrity anchoring service | Mốc event/segment đã được niêm phong lúc nào |
| provider_confirmed_at | External provider có authority | Provider xác nhận action bên ngoài lúc nào |
| effective_at | Policy/business lifecycle | Quyền/thay đổi bắt đầu có hiệu lực khi nào |

**Không lấy ingested_at làm thời điểm tác vụ chắc chắn xảy ra**: event có thể tồn trong queue trước khi collector nhận. **Không lấy occurred_at của client làm chứng cứ thời gian đáng tin**. Với các quyền có thời hạn, kiểm tra tại nơi thực thi bằng nguồn thời gian và trạng thái policy được chấp nhận trong threat model.

### Sequence thường đáng tin hơn timestamp khi kiểm tra thứ tự trong một tài sản

~~~text
Order 101:
  version 12 -> status=PAID       (event E1)
  version 13 -> status=REFUNDING  (event E2)
  version 14 -> status=REFUNDED   (event E3)

Collector arrival:
  E2, E1, E3

Không diễn giải arrival order thành business order.
Kiểm tra aggregate version / commit position 12,13,14.
~~~

Sequence có ý nghĩa rõ nhất **trong một aggregate/partition/transaction log**. Không tự suy ra có **một total order trên toàn hệ thống** chỉ vì mọi record có UUID và timestamp. Với sự kiện từ nhiều DB, cloud services và vendor, dùng **causation/correlation, commit positions và partial-order relationships** để mô tả sự phụ thuộc thay vì bịa ra một thứ tự chính xác.

### Các trường correlation có ý nghĩa khác nhau

- **request_id:** một yêu cầu API hoặc tương tác cụ thể.
- **trace_id/span_id:** đường thực thi kỹ thuật; có thể bị sampling hoặc thiếu ở một service.
- **causation_id:** event/job nào dẫn tới action kế tiếp.
- **transaction_ref:** transaction/command business cụ thể.
- **idempotency_key:** nhận diện business operation để chống duplicate side effect.
- **event_id:** định danh duy nhất cho một audit event logic.
- **approval_ref:** quyết định phê duyệt đã được kiểm chứng.

Không dùng **trace_id** làm bằng chứng duy nhất cho nghiệp vụ quan trọng nếu tracing được sample; không dùng **request_id** thay **event_id** khi một request tạo nhiều thay đổi; không để request từ tenant B lựa chọn ID trùng để gộp records của A.

### Clock drift và timestamp spoofing

Theo dõi độ lệch giữa producer timestamp và collector receive time, event version/sequence, và cảnh báo khi clock skew vượt ngưỡng do hệ thống quy định. Hệ thống có thể sử dụng nguồn thời gian đồng bộ/được bảo vệ, nhưng **NTP chính xác không thay chữ ký, quyền producer và commit evidence**.

## 12. Append-only và immutability: kiểm soát ai có thể thay lịch sử

Yêu cầu “audit phải không thể sửa” cần được giải thích theo **khả năng của người tấn công và ranh giới kiểm soát thực tế**. Một cột SQL có trigger cấm UPDATE nhưng database superuser có thể tắt trigger hoặc xóa tablespace không phải một kho độc lập chống xóa.

### Mức bảo vệ tăng dần

| Mẫu lưu | Lợi ích | Giới hạn |
| --- | --- | --- |
| Bảng audit chung DB, app role chỉ INSERT | Chặn app logic sửa/xóa trực tiếp | DB owner/admin có quyền rộng vẫn có thể thay |
| Tách audit schema/DB role | Giảm quyền của runtime trên lịch sử | Shared root/cloud/IAM có thể chung blast radius |
| Append-only sink với control plane riêng | Giảm đường UPDATE/DELETE, retention và evidence riêng | Quyền privileged/khôi phục/expiry vẫn cần review |
| WORM/Object lock/retention policy | Có thể chặn sửa/xóa trong khoảng retention theo chế độ | Phụ thuộc mode/lock/grants, có thể giữ dữ liệu sai |
| Hash chain/segment sealing | Phát hiện một số sửa/xóa/chèn lại trong chuỗi đã neo mốc | Nếu root/anchor bị sửa cùng, hoặc record bị bỏ trước seal, không tự phát hiện |
| Independent anchor/copy | Hạn chế một actor thay đồng thời record và commitment | Không chứng minh nguồn event đầy đủ, có thể phụ thuộc cùng tổ chức/root |

**Không có một tính năng nào thay thế mọi biện pháp khác.** Với threat model gồm compromised application, một DB riêng với credential chỉ ghi có thể đủ để giảm rủi ro lớn; với threat model gồm insider có quyền cloud root, cần thêm domain độc lập và bảo vệ control plane theo khả năng thực tế.

### Phân quyền theo thao tác

~~~text
AuditProducer:
  write permitted event types through authenticated ingest
  cannot read all history / delete / change retention / rotate seal keys

AuditCollector:
  validate and append; cannot rewrite sealed segments

AuditReviewer:
  read approved filters/fields; cannot append/delete

RetentionCustodian:
  manage lifecycle within policy; cannot silently rewrite history

IntegrityVerifier:
  read events, commitments, anchors; cannot alter them

EmergencyOperator:
  scoped JIT actions under audited incident workflow
~~~

Trong thực tế, quyền root/IAM policy editor/KMS key admin có thể **gián tiếp** cấp quyền xóa hoặc giả mạo. Review **effective permissions và assume-role chains**, không chỉ tên nhóm.

### WORM và tính chính xác của event

Một event sai được ghi vào WORM **không thể “sửa lại cho đúng” bằng cách thay bytes** theo chế độ phù hợp. Cách xử lý là **append một correction event** có tham chiếu đến record sai, actor, reason và authority; không làm mất lịch sử phát sinh.

Retention lock cũng làm việc **xóa dữ liệu nhạy cảm** khó hơn. Hãy thiết kế **minimal audit data, pseudonymous identifiers, phân loại và thời hạn lưu** ngay từ đầu; không chờ sự cố mới phát hiện audit đã giữ raw PII vô thời hạn.

## 13. Tamper evidence bằng hash chain: giá trị và giới hạn

**Hash chain** gắn digest của mỗi record vào record trước. Nếu record trong phạm vi chuỗi bị sửa sau khi đã seal, việc xác minh với **mốc đáng tin không thể bị sửa cùng** có thể phát hiện sai khác.

### Mô hình minh họa

~~~text
H0 = trusted genesis commitment

H1 = H(
  domain_separator ||
  stream_id || sequence=1 ||
  canonicalize(event_1) ||
  H0
)

H2 = H(
  domain_separator ||
  stream_id || sequence=2 ||
  canonicalize(event_2) ||
  H1
)

...

Independent Anchor A_k = Sign_or_store_independently(
  stream_id, last_sequence=k, H_k, sealed_at
)
~~~

Hash ở đây đại diện một **cryptographic hash phù hợp**, không phải checksum đơn giản. **Canonicalize** phải định nghĩa biểu diễn ổn định, bao gồm kiểu, encoding, trường bắt buộc, Unicode normalization hoặc serialization rule nếu cần. Nếu verifier và producer có cách serialize JSON khác nhau, digest có thể khác dù logical record giống nhau.

### Pseudocode minh họa tạo liên kết

~~~python
import hashlib
import json

def canonical_event(event):
    # Ví dụ đơn giản: production cần chuẩn canonicalization được
    # đặc tả rõ cho schema, số học, encoding và version.
    return json.dumps(
        event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")

def next_hash(stream_id, sequence, event, previous_hash_bytes):
    content = (
        b"audit-chain-v1\x00"
        + stream_id.encode("utf-8")
        + b"\x00"
        + str(sequence).encode("ascii")
        + b"\x00"
        + previous_hash_bytes
        + canonical_event(event)
    )
    return hashlib.sha256(content).digest()
~~~

**Mã chỉ minh họa khái niệm**, chưa an toàn cho production: cần ràng buộc schema/version/canonicalization, uniqueness và ordering, quyền ghi, quản trị genesis/anchors, cryptographic agility, concurrency, crash recovery và verify independent. Hash ở trên **không ký** event và **không bảo đảm authenticity** nếu bất kỳ producer nào cũng được ghi dữ liệu giả.

### Chỗ hash chain dễ bị hiểu sai

1. **Thay cả chuỗi:** attacker có thể tính lại mọi digest nếu cũng sửa được **mốc gốc/anchor**, nên cần independent commitment.
2. **Bỏ một event trước khi ghi:** hash chain của các record còn lại vẫn hợp lệ; cần transaction/sequence/reconciliation.
3. **Truncate ở cuối:** nếu không có anchor hoặc expected sequence được biết độc lập, khó phát hiện.
4. **Tạo record giả:** một event giả có thể được hash hợp lệ; cần authenticated producer và authorization provenance.
5. **Replay segment cũ:** digest hợp lệ nhưng không phải dữ liệu mới nhất; cần sequence/epoch/anchor freshness.
6. **Parallel writers:** nếu hai writer cùng lấy previous_hash cũ, sẽ tạo fork; phải định nghĩa ordering/serialization hoặc per-partition chains và reconciliation.
7. **Hash không bí mật:** digest không che nội dung PII, không thay encryption/access control.

### Per-stream, per-partition hay global chain?

Một chuỗi chung toàn hệ có thể tạo bottleneck và phụ thuộc một sequencer. Có thể chia theo **tenant, resource class, partition hoặc time window** và neo **segment commitments/Merkle roots** ở một nơi riêng. Nhưng partition key cũng cần được bảo vệ; nếu attacker tự chọn partition không được giám sát, event có thể bị “giấu” trong stream lạ.

Lựa chọn phải ghi rõ **đơn vị thứ tự được bảo đảm, cách phát hiện gap/fork, cách verify và nguồn trust của anchors**. Không tuyên bố tất cả event có tổng thứ tự nếu kiến trúc chỉ cung cấp partial order.

## 14. Ký event, checkpoint và chứng minh nguồn gốc

**Chữ ký số hoặc MAC** có thể hỗ trợ xác thực record/segment từ đúng key/producer, nhưng phạm vi bảo đảm phụ thuộc **ai giữ khóa, khóa được cấp quyền ra sao và verifier tin mốc nào**.

### Đề xuất phân lớp

| Lớp | Công việc | Điều chưa được bảo đảm |
| --- | --- | --- |
| Authenticated ingest (mTLS/workload identity) | Xác minh producer đang gửi event vào collector | Producer không nói dối trong payload |
| Schema validation | Chặn event sai kiểu/thiếu trường, log injection | Trường đúng ngữ nghĩa ở source |
| Authorization per event type | Chỉ producer hợp lệ được ghi event nhạy cảm | Code producer không bị chiếm |
| Signature/MAC | Phát hiện sửa nội dung và gắn với key nếu quản lý đúng | Event không thiếu, hành động đã commit |
| Hash chain/segment root | Liên kết các record/order trong một phạm vi | Anchor không bị thay cùng hoặc stream không bị cắt |
| Independent anchoring/witness | Cung cấp external checkpoint/expected root | Nguồn business state tự nhất quán |
| Reconciliation | So event với DB/IAM/provider state | Không thể phát hiện mọi event ngoài inventory |

### Khóa ký cũng có vòng đời

- **Key ID/version** được ghi để verifier biết dùng trust key nào.
- **Private key** có quyền dùng/rotate/disable hẹp, không ghi vào event, logs hoặc CI artifact.
- **Rotation** phải giữ khả năng verify record cũ trong thời hạn retention theo policy.
- Nếu key bị lộ, cần **compromise window**, đánh dấu độ tin cậy các chữ ký liên quan và audit việc thay key.
- Event **rotate-signing-key**, **change-trust-store** và **change-anchor-destination** phải được audit theo control-plane path được bảo vệ.
- **Key destruction** quá sớm có thể làm mất khả năng verify; dùng chính sách lưu giữ verification material phù hợp thay vì giữ mọi signing key active.

### Anchors và kiểm tra độc lập

Ví dụ mỗi segment có:

~~~json
{
  "stream_id": "tenant-a-orders",
  "segment_id": "audit-20261203-09",
  "first_sequence": 5000,
  "last_sequence": 5042,
  "root_digest": "example-digest-not-valid",
  "digest_algorithm": "SHA-256",
  "seal_policy_version": "audit-seal-v3",
  "sealed_at": "2026-12-03T10:00:00Z",
  "anchor_ref": "independent-checkpoint-811"
}
~~~

Đây là **schema học tập**, root_digest không hợp lệ. Một verifier cần truy xuất **mốc anchor độc lập đã ghi nhận**, kiểm tra key/trust source, sequence coverage, hash continuity và policy. Nếu chỉ lưu cùng digest ở đầu/cuối **cùng database mà admin có thể sửa**, attacker có thể thay cả hai.

### Không tuyên bố non-repudiation tuyệt đối

Chữ ký của service key có thể chứng minh record được ký bằng key đó trong điều kiện khóa chưa bị lộ, **không chứng minh một nhân viên cụ thể đã chủ động thực hiện hành động** nếu nhiều người dùng chung service account. Cần actor/session, approval, authenticators, operator action logs và key custody để đánh giá provenance. Mức chứng cứ pháp lý, nếu cần, phải được xác định với tổ chức và quy định áp dụng.

## 15. Phân quyền, phân loại và bảo vệ bí mật trong audit data

Audit thường chứa **lịch sử hành động có độ nhạy cao**: ai đăng nhập, thay role, đọc dữ liệu, export PII, đổi account nhận tiền, tạo token hoặc truy cập secret. Không nên cho mọi developer hoặc support engineer quyền xem toàn bộ audit chỉ vì “đây là log”.

### Hạn chế dữ liệu theo mục đích

~~~text
Nên ghi:
  Actor stable reference
  Resource/tenant references
  Action and changed field names
  Before/after versions or safe values
  Approval/policy/transaction refs
  Commit/outcome and timestamps

Không nên ghi mặc định:
  Password/passkey private data
  Raw OAuth tokens, API keys, session cookies
  KMS plaintext or encryption keys
  Full credit-card data, CVV, secret recovery codes
  Entire PII/customer document payloads
  Raw request body chứa dữ liệu không liên quan
~~~

**Before/after** có thể ghi các giá trị không nhạy cảm như hạn mức hoặc trạng thái. Với trường nhạy cảm, cân nhắc lưu **changed_fields, version, digest/reference được bảo vệ, tokenized value hoặc encrypted separate evidence**; kiểm tra xem hash có bị suy đoán từ giá trị thấp entropy hay không.

### Field-level audit access

| Vai trò | Có thể cần xem | Không tự cần |
| --- | --- | --- |
| Application operator | Event ID, lỗi pipeline, service, lag | Thông tin khách hàng đầy đủ |
| Tenant administrator | Audit thuộc tenant, theo quyền nghiệp vụ | Audit của tenant khác, raw platform credentials |
| Security analyst | Identity, privileged actions, access anomalies | Mọi nội dung payment/PII plaintext nếu không cần |
| Fraud investigator | Transaction refs, approval chain, financial changes | KMS keys hoặc password reset secrets |
| Data/privacy reviewer | Retention/deletion/export evidence | Quyền sửa/ẩn event đã seal |
| Audit custodian | Retention/store lifecycle theo policy | Quyền xem mọi field hoặc tự chỉnh audit metadata |
| External auditor | Evidence package được phê duyệt | Global query toàn bộ tenant và admin access |

**Read-only audit access vẫn có thể là quyền rất mạnh** nếu tập dữ liệu bao gồm hoạt động của mọi tenant. Áp resource/tenant/field scope, query/export limits, protected search, monitoring truy vấn và quyền chia sẻ bằng chứng.

### Retention, deletion và immutable audit

Cần cân bằng:

- Bằng chứng đủ để phát hiện gian lận muộn hoặc đối soát.
- Thời hạn lưu/khả năng xóa theo chính sách và nghĩa vụ áp dụng.
- Privacy và data minimization, không lưu raw PII vô hạn.
- WORM/retention có thể hạn chế xóa sớm; cần quyết định trước khi kích hoạt.
- Audit quan trọng có thể liên quan tới account đã bị xóa; dùng stable/pseudonymous refs và retention riêng thay vì giữ session/token.

Đừng xóa event gốc để “sửa thông tin” nếu policy yêu cầu audit integrity; **append correction event** và kiểm soát quyền xem trường nhạy cảm theo quy trình. Nếu có yêu cầu legal hold, nó **không tự cấp quyền đọc dữ liệu đã giữ**.

### Xuất bằng chứng để điều tra

Khi tạo một “evidence package”, bản export mới cũng là tài sản nhạy cảm: cần **scope, recipient, purpose, encryption, checksum/signature, chain-of-custody, TTL/retention và audit truy cập**. Không gửi toàn bộ audit qua email/ticket công khai để tiện điều tra.

## 16. Fail secure khi audit collector, storage hoặc signing service lỗi

Một quyết định bảo mật khó là **hành động nghiệp vụ có được commit nếu audit không ghi được không?** Không có một đáp án áp dụng cho mọi action, nhưng không nên thiết kế **fallback allow và ghi log sau nếu rảnh** cho thay đổi rủi ro cao.

### Chọn policy theo tác động

| Action | Rủi ro nếu thiếu audit | Phương án cần đánh giá |
| --- | --- | --- |
| Đọc nội dung công khai | Thấp trong nhiều threat models | Có thể tiếp tục mà không có audit chi tiết |
| Thay note ít nhạy cảm | Thấp–trung bình | Có thể ghi outbox bền trong DB rồi giao sau |
| Export hàng loạt PII | Cao | Cần durable evidence/approval trước tạo file hoặc download |
| Thay role GlobalAdmin | Rất cao | Không commit nếu cơ chế audit bắt buộc không thể bảo đảm |
| Thay IAM/KMS policy | Rất cao | Control-plane/native audit độc lập và guard phê duyệt |
| Refund execute | Cao vì side effect không thể rollback đơn giản | Audit command/state bền, idempotency và provider reconciliation |
| Break-glass/disable audit | Cao và dễ che dấu | Audit độc lập, incident protocol/compensating controls |

**Fail secure không đồng nghĩa mọi lần mất network tới collector đều phải làm toàn hệ thống dừng.** Với **transactional outbox**, ứng dụng có thể commit business state cùng một audit intent bền; collector tạm lỗi thì relay retry. Nhưng nếu **không thể ghi outbox trong transaction bắt buộc**, protected action không nên tiếp tục qua một nhánh bỏ ghi.

### Các trạng thái cần phân biệt

~~~text
AUDIT_RECORD_PREPARED:
  Event được xây từ dữ liệu đáng tin nhưng chưa commit.

AUDIT_RECORD_COMMITTED:
  Outbox/event journal nằm trong transaction đã commit.

AUDIT_DELIVERY_PENDING:
  Sự kiện chờ relay, có thể retry và bị trễ.

AUDIT_INGESTED:
  Collector xác nhận lưu bền theo hợp đồng của nó.

AUDIT_SEALED:
  Segment/hash commitment được phát và anchor theo policy.

AUDIT_VERIFIED:
  Verifier đối chiếu digest, sequence, source và anchors.
~~~

Không nên dùng một biến **audit_success=true** cho tất cả các trạng thái trên. Nếu việc ký/anchor diễn ra sau commit, hệ thống cần chấp nhận và giám sát **cửa sổ chưa seal**; không hứa mọi event chống sửa ngay tức thì khi architecture không hỗ trợ.

### Failure scenarios và cách xử lý

| Lỗi | Anti-pattern nguy hiểm | Hành vi an toàn theo contract |
| --- | --- | --- |
| Collector timeout | Bỏ event và vẫn thực thi action rủi ro cao | Outbox bền/retry hoặc Deny nếu evidence bắt buộc không thể ghi |
| Outbox DB unavailable | “Tạm” bỏ audit cho grant admin | Không commit grant/admin action thiếu bằng chứng bắt buộc |
| Queue đầy | Xóa batch event cũ chưa gửi | Backpressure/quota, alert, bounded retries, owner |
| Poison event/schema mismatch | Silent drop để giảm backlog | Quarantine/DLQ bảo vệ, repair có audit |
| Signature service lỗi | Viết event giả đã ký hoặc dùng hardcoded key | Mark pending seal, deny nếu seal synchronous bắt buộc |
| Integrity verification fail | Trả audit như hợp lệ | Quarantine segment, incident review, đối soát |
| Clock sai/gián đoạn | Bỏ qua thứ tự và lọc event bằng time duy nhất | Sequence, receive-time, skew alert, unknown state rõ |
| Storage quota hết | Tự tắt log/retention | Capacity planning, alert, protected reserve và action policy |
| Native cloud audit bị tắt | Chỉ ghi event từ chính đường đang tắt | Independent control-plane events và alert ngoại tuyến |
| Audit đọc được nhưng key decrypt thiếu | Export bản plaintext sang nơi mở | Recovery theo key policy, không bypass encryption |
| Event source không phản hồi | Collector tự tạo event “success” | Không fabricate outcome; pending/unknown/reconcile |
| Compromised signer | Coi mọi record signer ký là chắc đúng | Thay khóa, đánh dấu compromise window, cross-source evidence |

### Mất mạng và transaction không chắc chắn

Nếu API timeout sau khi gửi lệnh DB commit, caller không thể tự kết luận rollback. Audit cần dựa trên **commit result/transaction record** và idempotency, không ghi “failed” chỉ vì caller mất HTTP response. Với provider tương tự, kết quả **Unknown** cần đối soát thay vì giả **Success** hoặc **Failure**.

### Sự cố cần được nhìn thấy

Một pipeline “fail secure” nhưng im lặng không giúp vận hành. Cần cảnh báo **age of oldest undelivered event, gap in sequence, no recent anchor, collector errors, signing key status** và trạng thái các action đang bị chặn vì thiếu audit. Bảo đảm người nhận cảnh báo không phải cùng principal có khả năng tắt audit dễ dàng.

## 17. Completeness: kiểm kê đường thay đổi và đối soát state với event

Điều khó nhất của audit integrity thường là **phát hiện event chưa từng được sinh ra**. Một kho WORM chứa 100% các event đã nhận vẫn có thể thiếu toàn bộ thao tác qua CLI hoặc job.

### Liệt kê mọi đường có thể thay đổi tài sản

| Đường | Ví dụ | Phương án thu evidence |
| --- | --- | --- |
| Public API | PATCH orders, exports, role requests | PEP + transaction/outbox |
| Internal service APIs | Worker/service-to-service updates | Service PEP + business event |
| Queue/cron | Async refunds, scheduled retention | Verified job/run and executor audit |
| Database direct | DBA SQL, stored procedures, bulk import | DB native audit/CDC hoặc restricted workflow |
| Control plane | IAM/KMS/backup/network/policy changes | Cloud/platform native audit và independent collector |
| CI/CD | Deploy, config/policy changes, migrations | Build/release provenance, commit/change refs |
| Admin console | Manual role grant, override, break-glass | Privileged action recording và approval |
| Data pipelines | CDC, warehouse, search and object copies | Dataset/actor/source/target provenance |
| Third-party console | Vendor settings, export, payment | Vendor audit API/receipts theo giới hạn hỗ trợ |
| Recovery | Restore snapshot, replay events | Restore workflow, resulting state and reconciliation |

### Ma trận đường thay đổi và điểm ghi

~~~text
Protected operation:
  Resource owner change

Paths:
  HTTP owner.transfer endpoint
  Internal API v2
  Admin CLI
  Migration script
  Raw SQL / stored procedure
  Restore from snapshot

For each path record:
  PEP/authority;
  mutation point;
  commit/source event;
  audit route;
  denial behavior;
  reconciliation source;
  test owner.
~~~

Một endpoint có audit không bảo đảm **complete mediation** nếu direct SQL vẫn sửa được resource. Cần giảm **bề mặt thay đổi ngoài workflow**, tách database credentials, và đưa những đường vận hành không thể loại bỏ vào **audit độc lập** với quyền hạn hẹp.

### Cross-check dựa trên quyền lực của nguồn

Một số cách đối soát:

1. **DB change versions vs audit events:** so aggregate IDs/version ranges hoặc CDC commit positions; phát hiện business row có version mới nhưng thiếu committed event.
2. **IAM effective grants vs provisioning ledger:** tìm role/permission mới không có request/approval và audit.
3. **KMS native key-use logs vs application actions:** phát hiện use of privileged key không gắn authorized workflow.
4. **Backup/recovery points vs restore approvals:** tìm snapshot export/restore không có incident/change ref.
5. **Provider receipts vs internal commands:** phát hiện refund/payment đã xử lý nhưng audit nội bộ thiếu.
6. **Policy deployment versions vs signed release manifest:** phát hiện policy được sửa ngoài pipeline.
7. **Event stream sequence vs anchor:** phát hiện gap, fork, truncate và segment chưa seal.

### Ví dụ phát hiện event thiếu từ state versions

~~~text
Orders DB:
  Order 101 version: 20 -> 21 -> 22 -> 23

Audit trail:
  E1: change to version 21
  E2: change to version 22
  (Missing version 23)

Finding:
  Audit completeness unknown / suspected gap.

Investigation:
  Verify DB transaction/change feed, outbox backlog,
  direct writes, event filtering, collector and retention.
~~~

**Gap không tự chứng minh có attacker**: có thể do batch migration, version increment không audit theo contract, delayed delivery hoặc schema transform. Nhưng nếu version 23 là protected change cần audit, hệ thống phải **phát hiện, điều tra và không tự coi chain hợp lệ là đủ**.

### Change Data Capture không luôn đủ

CDC có thể biết **row nào đổi**, nhưng thường không biết **human requester/approver/purpose**, hoặc trực tiếp chứa PII bị đưa tới nhiều consumer. Nếu dùng CDC cho audit, phải liên kết transaction context đúng cách, bảo vệ producer và xác định lag/retention; không chấp nhận một column **updated_by** do client tùy ý sửa như chứng cứ danh tính.

## 18. Monitoring: từ audit thuần ghi chép sang phát hiện bất thường

Audit trail chỉ hữu ích nếu có thể **truy vấn, đối soát và phản ứng**. Cần bảo vệ cả pipeline cảnh báo: attacker có quyền sửa policy có thể tìm cách tắt alert trước khi cấp quyền cho mình.

### Phát hiện ưu tiên

| Tín hiệu | Nguy cơ | Đường giám sát |
| --- | --- | --- |
| Role/privilege tăng ngoài change/approval | Privilege escalation | Grant event + request/approval ledger + effective IAM |
| User tự cấp hoặc tự duyệt quyền | SoD bypass | Compare actor, requester, approver and grant owner |
| Nhiều thay đổi từ break-glass account | Emergency abuse | JIT grant + privileged session + post-review |
| Backup retention/key policy bị đổi | Phá khả năng phục hồi | Native cloud audit + immutable backup monitoring |
| Tắt audit/routing/alert | Che dấu hành động | Independent control-plane alert |
| Export dữ liệu ngoài projection/tenant | Exfiltration | Export command + object storage + download logs |
| KMS decrypt/sign ngoài workflow | Secret/data misuse | Key-use native logs + business authorization |
| Hash chain verification fail | Evidence tampering/corruption | Independent verifier/anchor |
| Event sequence bị gap hoặc fork | Missing or reordered evidence | Per-stream sequence/reconciliation |
| Collector backlog tăng đột biến | Mất audit coverage | Oldest un-ingested age, queue depth |
| Clock skew lớn | Temporal ambiguity / tampering | Producer vs collector clocks and sequence |
| Audit reader tải quá nhiều dữ liệu | Secondary data exposure | Audit query/export permissions and DLP |

### Tránh tạo alert thành đường lộ thông tin

Security notification nên chứa **event ID, mức ưu tiên, actor/resource refs được phép, nội dung an toàn và link tới console có PEP**, không gửi full PII, raw JWT, secret hoặc entire before/after payload sang chat/email group rộng. Alert destination cũng có **identity, retention và IAM** riêng.

### Chỉ số vận hành không nên bị “làm đẹp”

| Chỉ số | Công dụng | Giới hạn |
| --- | --- | --- |
| Protected-action audit coverage | Tỷ lệ đường/loại action được kiểm kê có audit | Inventory có thể bỏ sót đường shadow |
| Commit-to-ingest latency | Độ trễ từ commit đến collector lưu bền | Không đo source event không được sinh |
| Unsealed event age | Bao lâu record chưa anchor/verify | Seal nhanh không chứng minh provenance đúng |
| Sequence gap count | Các đoạn stream/aggregate cần điều tra | Không có sequence đồng nhất cho toàn hệ |
| Reconciliation mismatch rate | State business/IAM khác audit | Có thể do eventual consistency, cần triage |
| Tamper verification failures | Digest/anchor không khớp | Không phát hiện việc bỏ event trước khi seal |
| Missing mandatory fields | Producer sai schema/định dạng | Đầy trường không có nghĩa nội dung đúng |
| Break-glass unreviewed events | Privileged actions chưa hậu kiểm | False positives nếu workflow chưa đồng bộ |
| Audit access anomalies | Truy vấn/xuất audit không thường lệ | Bản thân detection cần tránh đọc nội dung quá mức |

Không nên công bố **100% audit coverage** nếu chỉ đo traffic đi qua gateway mà bỏ qua admin CLI/DB trực tiếp/vendor. Chỉ số phải ghi **mẫu số và phạm vi đã xác minh**, các nguồn chưa bao phủ có owner và remediation.

## 19. Audit chính control plane: thay cấu hình logging cũng là thay đổi quan trọng

Một kiến trúc audit phải tự bảo vệ trước những thay đổi có thể làm mất hoặc làm sai bằng chứng.

### Danh sách sự kiện control plane

- Thêm/bớt producer được phép gửi một event_type.
- Thay schema/field allowlist làm bỏ thông tin actor hoặc tenant.
- Đổi audit routing, collector endpoint, sampling hoặc filter.
- Tắt pipeline/agent, disable security alerts, đổi retention.
- Cấp/revoke quyền đọc, export, delete hoặc sửa audit store.
- Thay signing/KMS keys, trust roots hoặc anchor destination.
- Thay versioning/immutable lock và backup policy.
- Thực hiện restore audit storage từ snapshot cũ.
- Sửa thư viện audit ở service hoặc đổi deployment policy.
- Bật break-glass nhằm vượt đường thay đổi thường.

### Control-plane guard riêng

| Action | Điều kiện minh họa |
| --- | --- |
| Cấp role AuditAdmin | JIT, approver độc lập, scope và thời hạn |
| Đổi retention | Data/security owner và approval theo chính sách |
| Rotate signing key | Key custodian + verifier compatibility review |
| Thay collector endpoint | Protected CI/release workflow, destination allowlist |
| Stop audit agent | Incident-approved emergency operation, independent alarm |
| Restore audit index | Isolated target, detect replay/gap và re-seal validation |
| Export evidence | Recipient/purpose/tenant scope và audit của lần export |

Một actor không nên vừa có quyền **thay business data, xóa audit, đổi signing key và xóa alert** trong cùng trust boundary trừ trường hợp khẩn cấp đã có kiểm soát bù; ngay cả khi cần break-glass, hậu kiểm và audit độc lập vẫn quan trọng.

### Self-audit không nên là vòng phụ thuộc không giải được

Nếu mọi thao tác ghi audit đều tạo một event “audit record inserted”, sẽ có **vòng lặp vô hạn** nếu không thiết kế phân lớp. Thực hành phổ biến là **audit business events và audit control-plane changes** bằng những event classes/pipeline được xác định; health/ingest metrics được bảo vệ theo cách riêng. Những thay đổi vào chính storage quyền cao có thể được thu qua **native provider/control-plane logs** độc lập.

### Quy trình cập nhật schema/audit policy

~~~text
Change proposal
 -> Security/data owner review
 -> Validate schema/backward compatibility
 -> Test producer, collector, verifier and consumers
 -> Protected deployment with versioned artifacts
 -> Verify new events and audit of config change
 -> Rollback only through approved change workflow
~~~

**Rollback chính sách audit có thể mở lại lỗ hổng đã biết**. Khi cần rollback vì sự cố, phải ghi risk decision, phạm vi và biện pháp ngăn bypass; không chuyển sang “disable audit until fixed” như mặc định.

## 20. Mẫu thiết kế audit theo loại tài sản

### A. Thay đổi entitlement người dùng

~~~text
Access request ref R
  -> Verified requester + target subject and tenant
  -> Independent approval A (if required)
  -> Grant transaction commits version V
  -> IAM/IdP/SCIM connector applies entitlement
  -> Effective access verified

Audit links:
  request R, approval A, grant V,
  actor/approver, target, scope, expiry,
  connector outcome, effective-access check.
~~~

**Không đánh dấu “grant revoked” hoàn tất** chỉ vì gửi lệnh SCIM; cần đối soát app/session/API key nếu đây là nghĩa vụ của workflow. Một lần thay group có thể chưa chặn access token còn hạn.

### B. Thay policy bảo mật

~~~text
Proposed policy change
  -> code/config artifact digest
  -> review and authorization
  -> protected deployment
  -> version effective at enforcement points
  -> comparison of expected and actual policy decisions
~~~

Audit nên liên kết **diff/ref được bảo vệ, policy version, actor, approver, effective time và đường rollback**. Không ghi policy chứa private key/secret plaintext vào audit. Một change được merge vào repository **chưa chứng minh** nó đã active trong cluster; cần evidence tại PEP/PDP.

### C. Hoàn tiền và giao dịch tài chính

~~~text
Refund requested: requester, order, amount, currency, tenant
Refund approved: approver, approval_version, SoD, expiry
Refund executing: worker ID, command version, idempotency key
Provider accepted/unknown/confirmed: provider reference
Reconciled: DB/provider state and actual side effect
~~~

Mỗi record cần **phase và source** đúng. Không dùng user-provided provider_reference làm bằng chứng đã chuyển tiền. Hạn chế payload chứa payment credentials hoặc full customer profile; audit nên dùng references và các trường thiết yếu.

### D. Xuất dữ liệu cá nhân

~~~text
Export requested: actor, dataset, tenant, projection, recipient/purpose
Export approved: data owner or policy version
Job created: command ID, expiry
File produced: protected object reference, row count/field contract
File downloaded: actual authorized recipient and time
File expired/deleted: storage lifecycle evidence
~~~

Một user được phép tạo report **không mặc nhiên có quyền chia sẻ hoặc tải file sau khi quyền đã bị thu hồi**. Audit việc tải và issuance of signed URL theo capability semantics, không chỉ tạo file.

### E. Backup/snapshot và restore

~~~text
Snapshot created: asset, tenant coverage, recovery point, producer
Snapshot copied/shared: destination account/region and approval
Retention changed: old/new policy, actor, approver
KMS grant changed: key scope, action and principal
Restore initiated: recovery point, target, requester and JIT authority
Restore verified/promoted: integrity, tenant, identity, deletion checks
~~~

Audit trail cần phục vụ **chứng minh không ai vô tình tạo đường đọc multi-tenant backup**. Một snapshot xuất sang account riêng và restore vào staging có thể là rò dữ liệu ngay cả khi production API không hề có request đọc nào.

### F. Quản lý khóa/secret và automation

~~~text
Secret rotated: secret_ref, key_version, workload, operator/automation
Key grant modified: principal and allowed key operations
Workload identity changed: deploy/workload ref and trust policy version
CI job deployed: artifact digest, approved ref, environment
Emergency access used: incident, operator, scope, JIT expiry
~~~

Tuyệt đối không ghi **giá trị secret/key, reset token, authenticator seed hoặc session cookie**. Với automation, ghi owner và deployment provenance; không phát “actor=system” chung đến mức không còn biết job nào đã thực hiện.

## 21. Quy trình review kiến trúc Audit trail cho thay đổi quan trọng

Khi đánh giá một thay đổi API, database schema, IAM hoặc pipeline audit, có thể dùng trình tự:

1. **Chọn tài sản/hành động:** thay quyền, thay số tiền, thay policy, export, restore, grant KMS.
2. **Viết bất biến:** ai được làm, hậu quả nào có thể xảy ra, giá trị trạng thái nào phải giữ.
3. **Liệt kê đường mutation:** UI/API, internal service, worker/queue, DB/CLI, admin, CI, vendor, restore.
4. **Xác định authoritative evidence:** DB commit, IAM effective grants, provider receipts, KMS/native logs.
5. **Định nghĩa event types/phases:** requested, denied, committed, queued, executed, unknown, reconciled.
6. **Ràng buộc actor chain:** human requester, approver, effective principal, workload executor, tenant.
7. **Lập schema an toàn:** stable IDs, versions, minimal before/after, approval/transaction/correlation.
8. **Đặt điểm ghi:** cùng DB transaction/outbox khi khả thi; nguồn audit phù hợp cho external actions.
9. **Quyết định failure semantics:** audit bắt buộc không bền thì protected action có được tiếp tục không?
10. **Bảo vệ trail:** authenticated producers, append-only grants, independent storage/anchor và key lifecycle.
11. **Giới hạn đọc/retention:** ai query/export audit, có thể xem field nhạy cảm nào, thời hạn bao lâu.
12. **Thiết kế verify và reconcile:** hash/sequence/commit, đối chiếu state với records, phát hiện gap và fork.
13. **Kiểm thử:** Permit/Deny, concurrency, rollback, replay, tampering, collector outage, bypass/control plane.
14. **Tạo bằng chứng/ADR:** owner, acceptance tests, recovery plan, rủi ro còn lại và khi nào review lại.

### Các bất biến chung làm cổng nghiệm thu

| Mã | Bất biến |
| --- | --- |
| I01 | Actor, effective principal và resource/tenant trong event lấy từ nguồn đáng tin |
| I02 | Protected action chỉ được thực thi với authorization đúng action/resource tại PEP |
| I03 | Sự kiện “committed” có bằng chứng commit phù hợp, không chỉ attempt |
| I04 | Khi audit bắt buộc không thể ghi bền, protected action không fail-open |
| I05 | Không có đường cập nhật quan trọng ngoài kiểm kê được bỏ audit không có biện pháp phát hiện |
| I06 | Audit record đã seal không bị sửa/xóa im lặng trong threat model đã chọn |
| I07 | Event stream có nhận diện duplicate, gap/fork và version/ordering đúng phạm vi |
| I08 | Audit không chứa raw secrets/PII ngoài mục đích; quyền đọc tách quyền ghi |
| I09 | Admin/control-plane changes về audit/key/retention có evidence độc lập |
| I10 | External side effects và trạng thái Unknown/Reconciled được phản ánh trung thực |
| I11 | Retention, deletion và khả năng restore/verify audit được xác định rõ |
| I12 | Luồng business Permit hợp lệ vẫn hoạt động với mức độ trễ/khả dụng chấp nhận được |

## 22. Ma trận kiểm thử audit trail cho thay đổi quan trọng

Dùng **tenant giả A/B, principal/role thử nghiệm, audit events và transactions có thể đối soát** trong môi trường được phép. Không thử xóa bằng chứng, làm hỏng kho audit hoặc tắt logging production ngoài kế hoạch được duyệt. Những bài thử về KMS/WORM/forensics cần môi trường sandbox và tài sản test riêng.

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| AT01 | User hợp lệ sửa note của order A, DB commit | Audit có actor/resource/tenant, field, version và committed outcome |
| AT02 | User A thử sửa resource thuộc B | Deny, không side effect; attempt audit đúng actor/scope |
| AT03 | Caller tự khai actor=admin, approved=true | Event không dùng actor/approval tự khai làm authority |
| AT04 | Resource ID trùng giữa A và B | Audit gắn đúng resource identity/tenant đã xác minh |
| AT05 | Service worker thực thi thay human requester | Ghi requester/approver/executor riêng, không chỉ “system” |
| AT06 | Support impersonation có delegation hợp lệ | Actor thật, represented subject và delegation ref chính xác |
| AT07 | Support tự khai on_behalf_of tùy ý | PEP Deny hoặc không ghi như delegation hợp lệ |
| AT08 | API nhận request nhưng authorization Deny | Audit attempt/denial không ghi committed event |
| AT09 | PDP trả Indeterminate hoặc timeout | Không commit protected action; ghi failure theo policy |
| AT10 | API authorize Permit nhưng DB optimistic-lock conflict | Không xuất event committed khi update bị rollback |
| AT11 | DB transaction rollback sau khi outbox insert | Không có committed audit event orphan |
| AT12 | DB commit rồi broker outage | Outbox bền giữ event, relay retry, lag alert |
| AT13 | Relay gửi cùng event hai lần vì mất ACK | Collector không đếm thành hai thay đổi business |
| AT14 | Hai thay đổi thật dùng cùng request/trace ID | Không dedupe mất event vì event_id khác |
| AT15 | Producer gửi event thiếu actor/resource ở loại bắt buộc | Validation/quarantine, không nhận là record hợp lệ |
| AT16 | Producer không được phép phát identity.role.granted | Authenticated ingest + event-type ACL từ chối |
| AT17 | Payload có newline/JSON injection | Parser/structured storage không tạo event giả |
| AT18 | Event JSON đổi thứ tự key khi kiểm tra digest | Canonicalization đúng schema vẫn verify ổn định |
| AT19 | Record đã seal bị sửa một field | Verifier phát hiện digest/commitment mismatch |
| AT20 | Thay cả record và digest trong cùng DB | Independent anchor làm sai khác được phát hiện |
| AT21 | Xóa một event ở giữa hash chain | Sequence/chain verification phát hiện gap |
| AT22 | Truncate segment cuối sau checkpoint đã anchor | Expected sequence/anchor phát hiện |
| AT23 | Event bị bỏ trước khi tạo chain | Business-state reconciliation phát hiện thay đổi thiếu audit |
| AT24 | Attacker tạo hash chain mới hợp lệ nhưng anchor cũ không đổi | Independent verifier từ chối |
| AT25 | Hai writer cùng ghi chung sequence | Serialization/fork detection theo thiết kế |
| AT26 | Replay một segment cũ có digest hợp lệ | Epoch/sequence/anchor freshness phát hiện stale trail |
| AT27 | Chữ ký sai hoặc signing key không được tin | Không coi event/segment đã xác thực |
| AT28 | Signing key rotation trong retention | Verifier đọc được record cũ và mới với key/version đúng |
| AT29 | Signing key nghi bị lộ | Compromise window/incident status và nguồn evidence khác được xét |
| AT30 | Application runtime thử UPDATE/DELETE audit lịch sử | IAM/DB grants chặn |
| AT31 | Audit reviewer thử append event hoặc sửa record | Read-only role không có quyền ghi |
| AT32 | Backup/storage operator thử rút retention lock | Quyền/lock đúng mode ngăn hoặc audit+approval theo policy |
| AT33 | Admin có quyền sửa business data thử xóa anchor | Independent domain hạn chế hoặc phát hiện |
| AT34 | Audit pipeline config bị sửa để drop admin events | Control-plane audit/independent alert phát hiện |
| AT35 | CI từ branch không tin cậy đổi collector destination | Trust policy/change-control chặn |
| AT36 | KMS key admin dùng quyền ký event để decrypt data | IAM action/key isolation được kiểm chứng |
| AT37 | Audit record vô tình chứa raw JWT/API key/password | Field allowlist/scan/test bảo đảm không lưu secret |
| AT38 | Before/after của PII bị ghi toàn bộ | Data minimization/protected references, không lộ field ngoài contract |
| AT39 | Audit user A query tenant B | Resource-level query PEP từ chối |
| AT40 | Auditor được phép export evidence có phạm vi | Package đúng scope, encryption, integrity và access audit |
| AT41 | Collector/queue đầy vì burst events | Backpressure/capacity alert; protected action policy đúng |
| AT42 | Collector mất mạng khi role GlobalAdmin được cấp | Nếu durable evidence bắt buộc không thể ghi, không commit grant |
| AT43 | Collector mất mạng nhưng outbox DB vẫn hoạt động | Business commit + durable outbox, eventual ingest đúng contract |
| AT44 | Outbox lag quá giới hạn giám sát | Alert có owner/age và không drop im lặng |
| AT45 | Poison event schema sai gây stuck queue | Quarantine/repair giữ evidence, không bỏ các event khác |
| AT46 | NTP lệch khiến event đến trước event cũ | Commit version/order bảo vệ diễn giải, skew alert |
| AT47 | Event đến sai thứ tự theo network | Aggregate ordering/version được dùng, không xếp theo arrival |
| AT48 | Trace sampling bỏ một span | Audit vẫn có transaction/correlation theo contract riêng |
| AT49 | Người duyệt cấp quyền cho chính mình trái SoD | Grant bị chặn, audit thể hiện attempt và actor chain |
| AT50 | SCIM disable trả accepted nhưng access còn hiệu lực | Event phase không ghi “revoked complete” trước effective check |
| AT51 | Payment provider timeout sau khi nhận refund | Outcome unknown/reconcile, không ghi success giả |
| AT52 | Refund retry dùng idempotency key cũ | Audit giữ một business operation và các attempts thực tế |
| AT53 | Restore DB từ snapshot cũ hồi sinh admin grant | Audit và authoritative revocation ledger phát hiện, chặn promotion |
| AT54 | Restore audit store bị thiếu segment mới nhất | Independent checkpoint/backups báo gap và không giả hợp lệ |
| AT55 | DB version tăng nhưng không có committed event | Reconciliation cảnh báo missing evidence |
| AT56 | Native cloud IAM thay đổi ngoài app API | Control-plane audit được ingest và liên kết effective state |
| AT57 | User thử xóa/xuất evidence package sau khi được cấp link | TTL/ACL/retention và audit access đúng policy |
| AT58 | Event có timestamp cũ do producer clock skew | Recorded/ingested/committed times được phân biệt, không giả chronology |
| AT59 | Policy thay đổi event schema bỏ field approval | Schema version/release gate và audit governance phát hiện |
| AT60 | Luồng Permit hợp lệ tiếp tục hoạt động khi collector tạm lỗi nhưng outbox bền | Functionality và audit guarantees vẫn đạt mục tiêu |

### Kiểm thử đối soát, không chỉ kiểm tra HTTP status

Ví dụ API trả **403** nhưng một transaction hoặc IAM grant đã được thực thi trước khi guard từ chối — test **thất bại** dù denial event trông hợp lệ. Ngược lại, một committed event được ghi nhưng business DB không đổi hoặc payment provider chưa xử lý cũng không đạt **đúng ngữ nghĩa**.

Với mỗi ca cần kiểm tra:

1. **Protected state:** DB row/version, group/role/IAM grants, KMS policy, storage/object, approval.
2. **Business side effect:** refund, export, email, downstream job/provider receipts.
3. **Audit record:** actor/action/resource/tenant, approval/correlation, event phase và schema.
4. **Durability:** outbox/collector/anchor/backup có bảo đảm đúng state hay không.
5. **Integrity:** checksum/chain/signature/trust anchors được verify, không chỉ tồn tại field.
6. **Access boundaries:** người không có quyền có đọc/sửa/xóa event hoặc export audit được không.
7. **Failure response:** error/timeout/partial/retry/status có phản ánh sự thật.
8. **Audit của control plane:** các thao tác tắt agent, thay policy/key/retention để lại bằng chứng nào.

### Race test với điểm đồng bộ rõ

~~~text
Thread A / API:
  1. Load order 101 version=41.
  2. Policy returns Permit for owner.transfer.
  3. Wait at test barrier.

Thread B / DB:
  4. Reassign owner or tenant, commit version=42.
  5. Release test barrier.

Thread A:
  6. Attempt conditional update with version=41.
  7. Expect conflict/reauthorization, no side effect.

Audit assertions:
  - Không có event "owner.transfer committed" từ A nếu rollback.
  - Nếu B đã commit, event của B có version/actor phù hợp.
  - Nếu muốn audit attempt của A, nó có phase failed/conflict rõ.
~~~

Với test này, cần nêu transaction isolation và nguồn attribute; một row lock có thể ngăn Thread B sửa trước A. **Test scheduler phải có tính quyết định**, không phụ thuộc vào chạy ngẫu nhiên rồi cho rằng đã chứng minh không có race.

### Kiểm thử mutation của event

Lấy một baseline record hợp lệ, thay **một thuộc tính mỗi lần**:

~~~text
Baseline:
  actor U17, tenant A, action orders.owner.transfer,
  resource order101, version 41->42, approved_ref A-88.

Mutate:
  actor U17 -> U18;
  tenant A -> B;
  action owner.transfer -> refunds.execute;
  resource order101 -> order102;
  version 42 -> 43;
  approval A-88 -> untrusted string;
  signature/previous_digest -> stale;
  timestamp -> outside expected window.

Expected:
  Producer validation, PEP, verifier hoặc reconciliation
  phát hiện sai khác theo responsibility của từng lớp.
~~~

Không kỳ vọng **hash chain tự phát hiện một actor field giả ngay từ nguồn** nếu producer được phép tạo event và ký nó. Đó là lý do cần **source authority, field provenance và cross-check state**, ngoài cryptographic tamper evidence.

## 23. Bài thực hành tổng hợp: truy vết thay đổi quyền và giao dịch

### Bối cảnh hệ thống

Một nền tảng SaaS nhiều tenant A, B và C có Orders, Billing, Identity, Reports và Cloud Operations:

- Gateway xác thực OIDC/JWT; business API có một số PEP action/resource.
- Orders DB và Role Grants DB dùng transactions; Refund Worker xử lý qua queue.
- Payment Provider xử lý refund bên ngoài DB transaction.
- Audit hiện được ghi bởi mỗi service vào **file log cùng host** hoặc gửi thẳng đến collector sau DB commit.
- Một role **SupportAdmin** có quyền sửa order, xem logs và thay audit destination.
- Audit hiện ghi `user_email`, `request_body` và `success=true` cho mọi HTTP 200.
- Finance Approver và Refund Requester có thể là cùng người nếu gán hai roles.
- Collector có quyền append, update và delete lịch sử; backup audit trong cùng account với production.
- Client được phép tự gửi `X-User-ID` để ghi “actor”.
- Queue retry tạo event ID mới cho mỗi lần gửi, khiến dashboard đếm hoàn tiền nhiều lần.
- IAM/KMS grants có thể sửa trực tiếp qua cloud console mà không đến application audit.
- Một số user đã bị offboard nhưng bản restore từ snapshot cũ có grants của họ.

Security đề xuất “bật hash SHA-256 trên mỗi log line, như vậy audit sẽ không thể giả mạo”. Đội vận hành muốn cho mọi thao tác tiếp tục khi collector lỗi và **gửi log sau nếu nhớ**. Cả hai đề xuất đều **không đủ** theo threat model trên.

### Phần A — Xác định critical changes và invariant

Tạo **event catalog** ít nhất 12 loại:

| Domain | Event đề xuất | Điểm chứng minh |
| --- | --- | --- |
| Identity | identity.entitlement.granted | IAM/DB grant commit + approval |
| Identity | identity.entitlement.revoked | Effective access check/connector result |
| Authorization | authorization.policy.changed | Version active ở PDP/PEP |
| Billing | refund.requested | Accepted command + requester |
| Billing | refund.approved | Independent approver + approved payload/version |
| Billing | refund.provider.confirmed | Provider authoritative receipt |
| Orders | orders.owner.transferred | Business row/version commit |
| Reports | reports.pii.exported | File/projection/recipient/destination |
| KMS | kms.grant.changed | Native effective grant state |
| Backups | backup.retention.changed | Vault policy/control-plane state |
| Operations | audit.routing.changed | Independent control-plane event |
| Operations | break_glass.activated | JIT grant/incident/actor |

Với mỗi event, định nghĩa **ai có quyền tạo, schema bắt buộc, khi nào được đánh outcome committed, retention và quyền đọc**. Phân biệt giá trị nhạy cảm không nên lưu với tham chiếu cần chứng minh.

### Phần B — Vẽ DFD và đường bypass

~~~text
Human/Client -> Gateway -> Business PEP -> Orders/Grants DB
                                   |        |
                                   |        -> Durable Audit Outbox
                                   -> Queue -> Refund Worker -> Payment Provider

Audit Outbox -> Relay -> Collector -> Protected Audit Store
                          |              |
                          -> Seal/Anchor  -> Restricted Review

Admin/CI -> IAM/KMS/Backup/Audit Control Plane
                        -> Native Audit -> Independent Collector
~~~

Đánh dấu mỗi **trust boundary**, quyền producer, điểm mutation/commit và các đường **direct SQL, admin console, legacy API, queue/job replay và restore**. Nêu vì sao chỉ kiểm tra ở gateway không đủ.

### Phần C — Chọn schema và source of truth

Thiết kế một event **accounts.role.grant**:

1. Authenticated actor, effective principal, subject được cấp và tenant.
2. Role/action/grant scope, expiry, trước/sau, resource version.
3. Approval ref và SoD status, nhưng **không copy token/authenticator secret**.
4. Transaction ID, event ID, timestamp types và policy version.
5. Nguồn đáng tin của từng trường: IdP, Role Grants DB, Approval Store, PEP.
6. Điều kiện để báo **committed** so với **requested** hoặc **rejected**.

Đề xuất schema validation và event type ACL để Support Worker không tự tạo event “GlobalAdmin granted” dù nó ghi được một số audit events khác.

### Phần D — Thiết kế transaction, outbox và external outcome

Mô tả luồng tăng hạn mức:

~~~text
Verified request -> PEP/SoD -> DB transaction
  -> Conditional UPDATE policy version
  -> INSERT outbox audit event in same transaction
  -> COMMIT or ROLLBACK
  -> Relay/collector retry/dedupe
  -> Seal/anchor and verify
~~~

Sau đó mô tả **Refund Worker** có timeout sau khi gửi lệnh provider: sự kiện nào là submitted/unknown/confirmed/reconciled? Làm sao giữ idempotency key và không ghi success giả?

### Phần E — Mô hình bảo vệ audit

Chọn cách kết hợp:

- Producer identity + event-type authorization.
- Append-only store với IAM và separate write/read/admin identities.
- Segment hash chain, sequence/checkpoint và independent anchor.
- Key rotation, verifier và incident handling khi signing key bị lộ.
- WORM/retention khi phù hợp; source fields tối thiểu và riêng quyền xem.
- Native audit + đối soát state để phát hiện missing events.
- Alerts cho audit disabled, gap, lag, retention/key change.

Nêu **giới hạn**: hash không giúp bảo mật payload, anchor không chứng minh completeness, WORM không sửa dữ liệu sai, ký bằng service key không chứng minh cụ thể nhân viên nào đã thực hiện.

### Phần F — Kế hoạch kiểm thử và đo lường

Chọn ít nhất **18 ca AT01–AT60**, bắt buộc:

- User A cố sửa resource B và tự khai actor/tenant.
- DB rollback sau outbox insert và commit khi broker down.
- Duplicate delivery, event omission, sequence gap, truncate cuối chain.
- Thay cả event và digest; independent anchor verification.
- Signing key rotation/compromise theo mock hoặc sandbox.
- Role Admin thử xóa audit/disable collector.
- Schema chứa token/PII, export audit sai tenant.
- PDP timeout, collector outage, storage quota/backpressure.
- Provider timeout, stale identity khi restore.
- Ít nhất ba Permit hợp lệ vẫn có committed evidence đúng.

Mỗi ca ghi **principal/action/resource/context, expected audit phase, source evidence, actual DB/provider side effect, storage/anchor observation, result và owner**. Không ghi PASS chỉ từ HTTP status hoặc dashboard xanh.

### Phần G — Review tradeoff

So sánh:

| Phương án | Bảo vệ | Điểm yếu |
| --- | --- | --- |
| A — Application logs + SHA-256 trong cùng DB/host | Một số lỗi ngẫu nhiên có thể phát hiện | Actor có quyền nguồn sửa cả record/digest hoặc bỏ ghi, dữ liệu nhạy cảm lộ |
| B — Transactional evidence + append-only sink + independent verification | Phát hiện nhiều dạng sửa/xóa/mất event, hỗ trợ điều tra | Chi phí outbox/collector/keys/alerts/reconciliation, không chứng minh mọi nguồn đã ghi |
| C — B + WORM/independent domain và control-plane separation mạnh | Giảm blast radius đối với insider/admin có quyền lớn | Chi phí vận hành, retention/privacy tradeoff, root trust vẫn cần xem xét |

**Tiêu chí đạt:** người học chứng minh được **thay đổi thực sự xảy ra hoặc bị từ chối** bằng bằng chứng đúng nguồn, đồng thời chứng minh audit có đường **phát hiện thiếu/sửa/xóa/giả/replay** trong threat model được lựa chọn.

## 24. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-INTEGRITY-AUDIT-009
Tên: Audit trail có thể kiểm chứng cho thay đổi quan trọng

Bối cảnh:
  SaaS nhiều tenant có Orders/Billing/Identity/Reports, DB transactions,
  async workers, payment provider và native cloud IAM/KMS/backup events.
  Application logs không phân biệt attempt/commit, producer có thể
  thiếu event, cloud admin có thể xóa log hoặc đổi audit config.

Mục tiêu:
  Có bằng chứng đủ nghĩa về ai/được phép gì/đã làm gì,
  resource/tenant/version nào thay đổi, kết quả và thời gian.
  Chống đọc/sửa/xóa/giả record ngoài authority, phát hiện gap và
  phục hồi/verify trail theo threat model được phê duyệt.
  Không fail-open đối với action yêu cầu durable audit.

Tài sản:
  Business/identity/policy state, financial transactions, PII exports,
  KMS grants, backup/recovery settings, audit records/anchors/keys,
  approval/workflow history và external provider receipts.

Threats:
  Caller spoofed actor/tenant; insider tự grant admin rồi xóa log;
  logger bị bypass; DB commit nhưng audit publish mất;
  rollback nhưng event báo committed; duplicate/replayed events;
  signing key/control-plane bị chiếm; audit leak raw PII/tokens;
  queue overload, partial outcome và restore stale state.

Trust boundaries:
  Caller->Business API/PEP; Service->DB commit;
  DB->Outbox/Relay; Producer->Collector; Collector->Audit Store;
  Audit Store->Independent Anchor/Backup; Auditor->Evidence API;
  CI/Admin->Audit/KMS Control Plane; Worker->External Provider.

Core invariants:
  I01-I12: verified actor/resource, correct authz, commit semantics,
  durable mandatory audit, no silent bypass, tamper evidence,
  sequence/gap checks, minimal secret-safe data, native admin audit,
  accurate external outcome, bounded retention and valid Permit paths.

Các phương án:
  A. Debug/application logs kèm checksum trong cùng môi trường.
  B. Versioned audit schema; trusted identity/provenance;
     DB transaction + outbox for transactional changes;
     direct/native evidence for other control planes;
     authenticated collector, append-only role grants;
     hash-linked sealed segments, independent anchors;
     reconciliation and alerting.
  C. Như B, cộng WORM/independent recovery domain,
     stronger administrative separation và evidence custody.

Quyết định minh họa:
  Chọn B làm baseline, cân nhắc C cho giao dịch rủi ro cao.
  Không coi JWT authn, request log hoặc SHA-256 riêng lẻ là audit.
  Event names/phases tách attempted, denied, committed,
  queued, provider-unknown, provider-confirmed và reconciled.
  Audit events bind verified subject, actor chain, tenant,
  action, resource/version, approval, outcome, transaction ref.
  Transactional state changes chỉ ghi committed event khi DB commit.
  External operations dùng receipts/idempotency/reconciliation.
  Producer chỉ publish event types được phép; collector validate.
  Audit storage append-only, reader/admin/key roles tách.
  Segments được niêm phong; verifier đối chiếu independent anchors.
  Audit của config/retention/keys/routing lấy thêm native evidence.
  Mandatory audit failure không mở quyền theo cách fail-open.

Data governance:
  Không ghi password/token/private key/full PII mặc định.
  Before/after theo minimal field contract hoặc protected refs.
  Field/tenant/purpose-scoped reading, export, retention/hold.
  Correction được append thành event mới, không rewrite lịch sử.

Operational responsibilities:
  App owners duy trì event catalog + PEP.
  DB/platform owners duy trì outbox/reconciliation.
  Audit platform owners giữ ingest, storage, seals, backup.
  Security/IAM giữ trust roots, approvals, alarms và verify.
  Data owners quyết định field/retention/projection.
  Incident team giữ evidence custody và recovery runbooks.

Tradeoff:
  Tăng storage/CPU, producer schema governance,
  outbox relay/backpressure, verifier/seal key management.
  Mandatory audit có thể ảnh hưởng availability của protected actions.
  WORM/long retention tăng chi phí và căng thẳng privacy/deletion.
  Eventual delivery có thời gian chưa seal cần giám sát.

Rủi ro tồn dư:
  Producer bị chiếm có thể tạo event giả với key được phép;
  omission trước ingest không tự phát hiện bằng hash chain;
  control-plane/root compromise có thể chạm nhiều trust domains;
  external vendor evidence không đầy đủ;
  actor human attribution có thể bị yếu vì shared credentials;
  selective audit paths chưa được kiểm kê và clock skew.

Evidence:
  Data flow, event schema/owner/version, actor trust model,
  DB/outbox commit tests, native IAM/KMS logs, chain/anchor checks,
  signed key lifecycle, effective IAM/WORM roles,
  tests AT01-AT60, reconciliation mismatches,
  backup/restore verification và incident drill.

Release gate:
  Critical events đầy đủ trường và đúng ngữ nghĩa.
  Có bằng chứng durable khi commit; denied/fail không side effect.
  Không có đường bypass đã biết trong phạm vi kiểm kê.
  Tampering/gap/retention/collector outage được phát hiện.
  Log secret minimization và scoped access đạt yêu cầu.
  Các luồng Permit hợp lệ còn hoạt động theo mục tiêu.
  Unresolved audit sources có owner, deadline và mitigation.

Owner:
  Business/Data Owners, Application Security, Platform/SRE,
  Database/IAM/KMS, Identity, Incident Response và Audit Governance.
~~~

**ADR là ví dụ học tập**, không chứng nhận môi trường thật đáp ứng một tiêu chuẩn cụ thể. Với hệ thống thực tế cần điền **nguồn event, cấu hình/phiên bản sản phẩm, trust root, failure model, mục tiêu coverage/retention/latency, evidence thực, yêu cầu pháp lý và các ngoại lệ được duyệt**.

## 25. Checklist thiết kế Audit trail cho thay đổi quan trọng

### Event contract và nghĩa nghiệp vụ

- [ ] Có danh mục **critical actions** theo tài sản, độ nhạy, hậu quả và owner.
- [ ] Phân biệt **attempt, authorization, commit, queued, external execution, unknown, reconciled** trong event types.
- [ ] Có event schema được **version hóa**, trường bắt buộc theo loại và compatibility rules.
- [ ] Ghi **actor thật, effective identity, delegated authority, requester, approver, executor** khi phù hợp.
- [ ] Actor/role/tenant/resource/approval đến từ **nguồn đáng tin**, không chỉ client headers/JSON.
- [ ] Event gắn action, resource/tenant, minimal changed fields, before/after version, outcome và correlation.
- [ ] Event IDs ổn định qua retry và phân biệt nhiều events thật có chung request ID.
- [ ] Không dùng HTTP 200 hoặc “PDP Permit” làm bằng chứng business transaction đã commit.
- [ ] Với external provider, **accepted/unknown/confirmed/reconciled** được gắn đúng evidence source.

### Transaction và đường mutation

- [ ] Những thay đổi DB quan trọng có audit được ghi bền **gắn với commit** (outbox/native journal hoặc tương đương).
- [ ] Rollback không giữ **committed event** giả; attempt/denial events có outcome riêng.
- [ ] Queue relay có idempotency/retry và cảnh báo backlog, không tự bảo đảm exactly-once xuyên hệ.
- [ ] Đã kiểm kê direct API, internal service, worker/cron, SQL, migration, admin CLI, cloud console, CI, vendor và restore.
- [ ] Mọi đường đến protected side effect đều có PEP/control tương đương và nguồn audit phù hợp.
- [ ] Business state/transaction versions được đối soát với event stream để phát hiện **missing events**.
- [ ] Native control-plane IAM/KMS/backup/policy events được thu khi có thay đổi ngoài ứng dụng.
- [ ] Một event có các nguồn và thời điểm khác nhau được mô tả; không bịa thứ tự xuyên hệ bằng timestamp duy nhất.

### Integrity, tamper evidence và khóa

- [ ] Producer identity được xác thực; quyền publish **giới hạn theo event type/tenant** khi cần.
- [ ] Audit collector kiểm tra schema/types/size, xử lý log injection và payload bất thường.
- [ ] Runtime principal không có quyền sửa/xóa lịch sử; audit readers tách khỏi writers/admin.
- [ ] Đã kiểm tra **effective IAM, assume-role, DB owner, KMS grants, control-plane admins**.
- [ ] Hash chain/segment sealing có **canonicalization, sequence, trust anchor và verifier** rõ.
- [ ] Independent anchor/copy giúp phát hiện sửa dữ liệu và truncate theo phạm vi được thiết kế.
- [ ] Không tuyên bố hash/signature chứng minh **completeness**, authorial intent hoặc non-repudiation tuyệt đối.
- [ ] Signing/key rotation, compromise, trust roots và verification of old events có runbook.
- [ ] WORM/retention/immutability mode được kiểm thử bằng quyền thật theo threat model.
- [ ] Sửa event sai là **append correction** với reference/authority, không rewrite sealed history.

### Tính bí mật và vòng đời của audit

- [ ] Không ghi raw password, API key, OAuth token, session cookie, recovery secret hoặc key material.
- [ ] Before/after values được chọn theo purpose; PII cần protected reference/field masking và TTL khi phù hợp.
- [ ] Audit query/export bị giới hạn theo tenant, field, purpose, recipient, approval và audit của chính lần truy cập.
- [ ] Retention/hold và deletion semantics được chốt trước khi kích hoạt immutable storage.
- [ ] Evidence packages có integrity/custody, encryption, access control và lifecycle.
- [ ] Audit backup/restore thử khôi phục không làm mất chain/anchors hoặc hồi sinh grants cũ không hợp lệ.

### Fail secure, monitoring và acceptance tests

- [ ] Protected action cần durable audit **không fail-open** nếu không có đường ghi bắt buộc.
- [ ] Collector outage, outbox failure, poison message, KMS issue, quota/full disk có xử lý rõ.
- [ ] Monitoring theo **commit-to-ingest lag, unsealed age, sequence gaps, signing/key status và reconciliation mismatches**.
- [ ] Tắt logging, đổi route, retention, trust key, IAM grants và alert được audit bằng control plane đáng tin.
- [ ] Đã test side effects tại **business DB, queue, IAM/KMS, object store và provider**, không chỉ HTTP response.
- [ ] Có tests duplicate/replay/reorder/truncate/tamper và chứng minh anchor hoạt động.
- [ ] Có tests Deny/Permit và concurrent state changes, không chỉ kiểm thử chuỗi event đẹp.
- [ ] Đã đo coverage theo những nguồn/đường được **kiểm kê**, ghi Unresolved cho nơi chưa được chứng minh.
- [ ] Có ADR, runbook, owner và kế hoạch diễn tập incident/forensic recovery.

### Tám câu hỏi chốt release

1. Nếu admin tự **tăng quyền rồi xóa log**, bằng chứng độc lập nào còn lại?
2. Nếu DB **commit nhưng broker offline**, committed event có được lưu bền không?
3. Nếu chỉ có **hash chain hợp lệ**, điều gì chứng minh một event quan trọng không bị bỏ trước khi ghi?
4. Nếu một event được ký bằng service key bị lộ, còn bằng chứng nào về actor thực?
5. Nếu **clock lệch** hoặc queue reorder, thứ tự nghiệp vụ được dựng từ nguồn nào?
6. Nếu **refund timeout**, audit có dám ghi “success” không, hay chờ đối soát?
7. Nếu một auditor đọc audit của mọi tenant, việc đó có đúng **least privilege** không?
8. Nếu audit store bị **restore từ snapshot cũ**, verifier có phát hiện mất các segments/anchors mới không?

Nếu một câu trả lời quan trọng chưa được chứng minh, ghi **Unresolved** kèm owner và điều kiện khắc phục; không dùng sự tồn tại của log hoặc dashboard màu xanh làm chứng cứ duy nhất.

## 26. Câu hỏi tự đánh giá và kết luận

1. Audit trail khác debug log, access log và business event ở mục đích nào?
2. Vì sao cần ghi cả actor, effective principal, approver và executor trong một workflow?
3. Một record có **success=true** trong API log có chứng minh DB commit không?
4. Với role grant, cần những trường nào để truy vết quyền được tạo chính xác?
5. Vì sao email/tenant ID tự khai không phù hợp làm nguồn actor/resource authority?
6. Khi nào trước/sau cần lưu giá trị, khi nào chỉ nên lưu field names/versions/references?
7. Một thay đổi đăng nhập thất bại có cần business transaction audit không?
8. Phân biệt audit attempted, denied, authorized, committed và provider-confirmed.
9. Vì sao transaction DB và gửi event qua broker độc lập tạo vấn đề dual-write?
10. Transactional outbox bảo đảm điều gì và không tự bảo đảm điều gì?
11. Vì sao relay có thể gửi event lặp và collector cần idempotency?
12. Khi DB rollback, vì sao không được giữ event “changed committed” từ cùng transaction?
13. Khi payment provider timeout, tại sao không được ghi kết quả thành công hoặc thất bại mù?
14. Khác biệt giữa event_id, request_id, trace_id, transaction_ref và idempotency_key?
15. Tại sao collector ingestion time không tương đương event occurrence/commit time?
16. Per-aggregate sequence giúp giải quyết vấn đề gì trong sự kiện đến sai thứ tự?
17. Vì sao chỉ dựa vào NTP không đủ bảo vệ audit khỏi gian lận thời gian?
18. Hash chain có thể phát hiện trường hợp thay record sau seal bằng cách nào?
19. Nếu attacker thay cả records và digest trong cùng DB, independent anchor giúp gì?
20. Vì sao hash chain **không chứng minh** mọi sự kiện cần audit đã được sinh ra?
21. Dùng chữ ký số có tự chứng minh nhân viên cụ thể đã thực hiện action không?
22. Khi signing key bị lộ, verifier cần xử lý lịch sử và compromise window ra sao?
23. Append-only database table và WORM storage khác nhau về trust boundary nào?
24. Tại sao một WORM audit record sai phải được correction bằng event mới?
25. Ai có quyền sửa audit routing/retention/signing key, và cách audit chính các thay đổi ấy?
26. “Self-auditing of every insert” có thể tạo vòng phụ thuộc gì?
27. Tại sao read-only access đối với audit đa tenant vẫn là quyền nhạy cảm?
28. Nếu log chứa raw JWT hoặc recovery code, nguyên tắc nào đã bị vi phạm?
29. Khi audit collector lỗi, có trường hợp nào business operation vẫn an toàn để commit không?
30. Vì sao mandatory audit failure không được chuyển thành default allow?
31. Một sự kiện đã commit nhưng chưa seal cần được monitor bằng chỉ số nào?
32. Nếu sequence có gap mà chain vẫn verify, phải đối soát với nguồn nào?
33. Làm sao phát hiện role mới cấp qua cloud console mà application không biết?
34. Tại sao nguồn **effective IAM grants** hữu ích hơn một request “grant submitted”?
35. Một export PII cần audit gì ngoài file creation?
36. Khi dữ liệu được xóa/retention thay đổi, audit trail nên xử lý dữ liệu cá nhân thế nào?
37. Restore một audit store từ snapshot cũ có thể làm thay đổi kết luận điều tra ra sao?
38. Bài kiểm thử HTTP trả Deny nhưng IAM role đã được cấp có đạt không?
39. Làm sao kiểm thử **tampering, duplicate, omission và replay** mà không tác động production?
40. Một thiết kế audit trail hỗ trợ **least privilege, secure defaults, complete mediation, defense in depth và fail secure** bằng các quyết định nào?

**Ghi nhớ:** **Audit trail đáng tin cần đúng sự kiện, đúng người, đúng tài sản, đúng thời điểm và đúng kết quả**, không chỉ một dòng log đã được hash. Hãy thiết kế **schema có provenance, ghi event gắn với transaction/outcome, bảo vệ append-only và quyền quản trị**, đồng thời dùng **anchors/verification, sequence và state reconciliation** để phát hiện sửa/xóa/thiếu bằng chứng. Không ghi bí mật dư thừa, không dùng event giả làm chứng cứ quyền và không cho protected actions fail-open khi audit bắt buộc gặp lỗi. Như vậy **Integrity design** mới hỗ trợ điều tra và bảo vệ tài sản trên toàn bộ trust boundaries của hệ thống.





