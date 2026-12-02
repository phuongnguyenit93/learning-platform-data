# Deletion confirmation — Xác nhận xóa dữ liệu từ bên thứ ba có phạm vi và bằng chứng

## 1. Deletion confirmation là gì?

**Deletion confirmation** là quá trình **thu nhận, kiểm tra, đối chiếu và lưu bằng chứng cho biết một bên thứ ba đã xử lý yêu cầu xóa hoặc hạn chế dữ liệu đến mức nào**, trên những tập dữ liệu, bản sao, bên nhận và thời điểm được xác định. Trọng tâm không chỉ là “gửi email yêu cầu xóa”, mà còn là **ai có thẩm quyền xác nhận, họ xác nhận hành động nào, phần nào còn lưu hợp lệ, những nhà thầu phụ nào đã xử lý và tổ chức có thể tuyên bố điều gì dựa trên bằng chứng đó**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, nội dung này tiếp nối chuỗi **kiểm kê → phân loại → xác định mục đích và bên nhận → giới hạn dữ liệu chia sẻ → retention → xóa → xác minh và audit**. Bên thứ ba có thể là nhà cung cấp SaaS, cloud service, đối tác xử lý thanh toán, marketing, hỗ trợ khách hàng, analytics, AI, email/SMS hoặc nhà thầu phụ. Một bộ dữ liệu được chuyển tới họ có thể đã phát sinh **bản sao trong production, exports, search indexes, cache, backups, logs, sandbox và các hệ thống tiếp nhận tiếp theo**.

Ví dụ hệ thống thương mại điện tử giả định:

~~~text
Customer data at primary application
  -> Support SaaS (ticket / attachment)
  -> Marketing automation provider (contact / segment)
  -> Delivery partner (address / shipment)
  -> Analytics vendor (event / profile)
  -> SaaS/cloud subprocessors (backup / search / logs)
~~~

Khi một mục đích xử lý kết thúc hoặc xuất hiện yêu cầu xóa hợp lệ, **xóa dữ liệu ở hệ thống gốc không tự xóa dữ liệu đã được chia sẻ**. Hệ thống cần yêu cầu từng recipient xử lý theo phạm vi được duyệt, kiểm tra phản hồi, theo dõi ngoại lệ và tránh thông báo quá mức cho chủ thể dữ liệu.

### 1.1. Các câu hỏi học viên cần trả lời

- Bên thứ ba nào đã thực sự nhận dữ liệu và nhận những trường nào?
- Họ xử lý dữ liệu với vai trò gì, theo mục đích và thỏa thuận nào?
- Yêu cầu xóa áp dụng cho record, subject, tenant, dataset, account hay toàn hợp đồng?
- “Deleted” trong API/UI/email của nhà cung cấp có nghĩa gì?
- Làm sao xác định backup, recycle bin, exports, cache, logs và subprocessors?
- Thế nào là bằng chứng đủ cho một kết luận được giới hạn đúng phạm vi?
- Xử lý ra sao khi vendor trả `202 Accepted`, timeout, từ chối, hoặc chỉ xác nhận receipt?
- Ai chịu trách nhiệm theo dõi SLA, retention/legal hold và kết quả chưa thể xác minh?
- Làm sao lưu evidence tối thiểu mà không tạo thêm một kho PII?
- Làm sao ngăn hệ thống tích hợp tự đồng bộ dữ liệu trở lại sau khi đã xóa?

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt acknowledgement, logical deletion, provider-declared completion và scoped verification.
2. Lập data/recipient inventory liên kết bản sao ở bên thứ ba, trong hợp đồng và các subprocessors.
3. Xây yêu cầu xóa có định danh, thẩm quyền, data scope và reason code an toàn.
4. Định nghĩa evidence và ngôn ngữ báo cáo không vượt quá những gì đã được xác minh.
5. Thiết kế vòng đời yêu cầu bất đồng bộ, webhook, polling, retry và idempotency.
6. Đánh giá retention, legal hold, backup expiration và khả năng khôi phục dữ liệu.
7. Thiết kế certificate/receipt và integrity/authentication controls cho confirmations.
8. Xây runbook xử lý phản hồi thiếu, không nhất quán, từ chối hoặc không đúng phạm vi.
9. Tích hợp xác nhận xóa vào audit/privacy workflow và data deletion ledger.
10. Kiểm thử toàn bộ quy trình với SaaS, cloud, messaging, exports và tình huống đa tenant.

## 2. Xác nhận đã nhận yêu cầu khác xác nhận đã xóa

Các hệ thống thường sử dụng từ “complete” theo nhiều nghĩa. Nếu không định nghĩa, dashboard có thể đưa ra kết luận sai.

| Mức độ | Ví dụ bằng chứng | Điều hợp lý để kết luận | Điều chưa được chứng minh |
|---|---|---|---|
| `REQUEST_PREPARED` | Case nội bộ có target | Đã lập yêu cầu | Vendor đã nhận |
| `REQUEST_SENT` | Outbound delivery attempt | Hệ thống đã gửi | Bên nhận xử lý |
| `DELIVERY_ACKNOWLEDGED` | HTTP response, email receipt | Bên nhận tiếp nhận theo contract | Bắt đầu xóa |
| `PROCESSING` | Vendor job status | Job đang tiến hành | Mọi copy đã xóa |
| `ACTIVE_RECORD_NOT_VISIBLE` | API/UI không trả record | Record không thấy qua đường kiểm tra này | Recycle bin/backups đã xóa |
| `PROVIDER_DELETE_CONFIRMED` | Vendor confirmation rõ scope/semantics | Vendor tuyên bố đạt mức theo terms | Từng physical byte đã bị ghi đè |
| `COPY_RETENTION_GOVERNED` | Backup/hold policy + restore restriction | Một bản sao còn lưu có kiểm soát | Bản sao đã bị xóa |
| `SUBPROCESSOR_CONFIRMATION_PENDING` | Vendor chưa có downstream receipt | Chain chưa khép kín | Mọi bên nhận đều đã xóa |
| `VERIFIED_FOR_DECLARED_SCOPE` | Đối chiếu targets + evidence | Các mục tiêu trong scope đã được giải quyết theo policy | Không có unknown copies ngoài inventory |
| `NOT_VERIFIABLE` | Không có quyền/tài liệu/chức năng kiểm tra | Tồn tại khoảng trống bằng chứng | Đã xóa thành công |

### 2.1. HTTP `200`/`204` và `202` không tự chứng minh physical erasure

Một API có thể trả `204 No Content` vì record bị soft-delete hoặc không còn hiển thị cho tenant hiện tại; `202 Accepted` có thể chỉ là yêu cầu đang trong queue. **Semantics phải lấy từ contract của API cụ thể** và được kiểm chứng với trạng thái provider, chứ không suy chỉ từ status code.

### 2.2. Xóa bản ghi đang hoạt động khác purge backup

Vendor có thể xóa ngay active contact trong SaaS nhưng vẫn giữ backups theo chu kỳ recovery đã duyệt. Một xác nhận cần nói rõ: **active dataset, recycle bin, derived data, vendor-managed backups, subprocessors** và phần nào ngoài quyền quan sát. Không dùng câu “đã xóa vĩnh viễn mọi bản sao” nếu có ngoại lệ hoặc chưa đủ bằng chứng.

### 2.3. Xác nhận của nhà cung cấp là bằng chứng trong một phạm vi

Một email hoặc certificate có thể là evidence về cam kết và thao tác vận hành của provider. Nó **không tự là phép đo forensic trên mọi thiết bị lưu trữ**. Tổ chức nên mô tả cấp độ xác minh và nguồn, không gắn nhãn “zero bytes exist” chỉ vì vendor gửi PDF.

## 3. Những bên tham gia và phân định trách nhiệm

### 3.1. Bên kiểm soát, bên xử lý và recipient không phải tên gọi thay thế cho nhau

Trong các khung pháp lý và hợp đồng khác nhau, nghĩa vụ tùy vai trò và mục đích cụ thể. Một **controller/data owner** quyết định mục đích và phương tiện xử lý chủ chốt; **processor/service provider** xử lý theo phạm vi được giao; một bên nhận dữ liệu độc lập có thể có căn cứ/retention của riêng họ. Không mặc định mọi vendor là processor hoặc mọi loại dữ liệu có cùng cơ sở xóa.

### 3.2. Ma trận trách nhiệm thực thi

| Vai trò | Công việc |
|---|---|
| Data owner / business owner | Xác định dữ liệu còn cần, purpose và recipient scope |
| Privacy/records reviewer | Xác minh căn cứ xóa, retention, hold, ngoại lệ và thông tin cung cấp |
| Vendor management/procurement | Nắm contract, DPA, subprocessors, hỗ trợ escalation |
| Integration owner | Mapping remote IDs, API semantics, ngừng đồng bộ tái tạo |
| Security/platform team | Xác minh identity, signed callbacks, credentials và audit |
| Deletion orchestrator | Quản lý case/manifest, request, retry, reconciliation |
| Vendor/recipient | Thực hiện theo nghĩa vụ, trả status/evidence và phối hợp downstream |
| Subprocessor | Thực thi trong phạm vi họ nhận, theo luồng hợp đồng |
| Auditor | Kiểm tra khả năng truy vết và độ chính xác của kết luận |

### 3.3. Shared responsibility không là lý do đóng case sớm

“Tôi đã yêu cầu vendor, phần còn lại là trách nhiệm họ” không đủ nếu mục đích của case là xác minh deletion. Chủ sở hữu tích hợp vẫn cần theo dõi acknowledgement, scope, thời hạn, ngoại lệ, subprocessors và báo cáo tình trạng chờ.

### 3.4. Controller-to-controller transfers cần xử lý riêng

Một recipient độc lập có thể có obligations và legitimate processing purposes riêng; yêu cầu xóa của bên gửi không mặc định xóa tất cả dữ liệu trong mọi mục đích của bên nhận. Cần contract, thẩm quyền, phân tách dữ liệu do bên gửi cung cấp và dữ liệu bên nhận tự tạo, cùng quyết định của privacy/legal owner. Không khẳng định quyền tuyệt đối khi bối cảnh pháp lý chưa được xác minh.

## 4. Data map và recipient inventory trước khi yêu cầu xóa

### 4.1. Có ít nhất hai đồ thị

1. **Dữ liệu:** source asset → fields/subjects → exports/transforms → remote record IDs.
2. **Bên nhận:** internal service → vendor → subprocessor → regional replica/backup/analytics sink.

Nếu chỉ có tên nhà cung cấp trong hợp đồng mà không có data flows, không đủ xác định dữ liệu cần xóa.

~~~mermaid
flowchart TD
  A["Source data catalog"] --> B["Approved integration contract"]
  B --> C["SaaS contact/ticket"]
  B --> D["Payment / delivery processor"]
  B --> E["Analytics / AI provider"]
  C --> F["Vendor search/cache"]
  C --> G["Vendor subprocessor"]
  D --> H["Transaction evidence / retained records"]
  E --> I["Derived events / datasets"]
  C --> J["Vendor backups"]
  E --> K["Vendor logs/archives"]
  G --> L["Subprocessor backup"]
~~~

### 4.2. Bản ghi recipient inventory

| Trường | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| `recipient_ref` | `support-saas-opaque` | Định danh chính xác đối tác |
| `role_ref` | Processor theo DPA cụ thể | Xác định workflow hợp đồng |
| `integration_owner` | `customer-support-team` | Người chịu trách nhiệm |
| `data_categories` | Contact, tickets, attachments | Phạm vi yêu cầu |
| `approved_purposes` | Ticket resolution | Eligibility |
| `remote_namespace` | Workspace/tenant ID được xác minh | Ngăn xóa sai tenant |
| `remote_record_ref` | Opaque contact/ticket reference | Xóa đúng đối tượng |
| `recipient_regions` | Theo dữ liệu hợp đồng | Quy định bản sao |
| `subprocessors_ref` | Approved chain/version | Tìm downstream copies |
| `retention_terms_ref` | DPA/retention schedule | Ngoại lệ và kỳ hạn |
| `deletion_api_contract_ref` | API version/semantics | Thực thi/verify |
| `confirmation_method` | Poll/status/email/signed receipt | Evidence |
| `last_data_flow_event` | Timestamp/sync ref | Ngăn dữ liệu tái xuất hiện |
| `external_exports_ref` | Data/recipient copy registry | Tránh bỏ sót downloads |

### 4.3. Không chỉ kiểm kê các vendors đang dùng

Một vendor đã offboard có thể còn data theo retention hoặc backup. Các bản export cũ qua CSV, SFTP, email, shared folder, marketplace connector hoặc tài khoản support khác vẫn là data recipients. Kiểm kê phải có **historical integrations** và “unknown recipients need review”.

### 4.4. Dữ liệu không nhất thiết chỉ nằm ở primary workspace

Một contact có thể được đồng bộ sang support SaaS rồi xuất sang BI, marketing, ticket attachment và audit log. Xóa primary contact không chứng minh những bản khác đã xóa. Hệ thống cần map **logical resource và derived copies**.

## 5. Phân loại scope: xóa cái gì, ở đâu, vì sao?

Một yêu cầu xóa có thể vì chủ thể dữ liệu, end-of-purpose, retention expiry, contractual offboarding, security incident hoặc data correction. Mỗi lý do có scope và exemptions khác nhau.

### 5.1. Các trục scope

- **Subject:** cá nhân, tài khoản, profile, verified aliases.
- **Tenant:** khách hàng doanh nghiệp/workspace hoặc project tương ứng.
- **Record:** contact, ticket, order, attachment, campaign entry.
- **Data category/field:** email, phone, address, interaction text, event metadata.
- **Purpose:** support, analytics, delivery, fraud, billing, research.
- **Recipient:** vendor, subprocessor, partner cụ thể.
- **Time/version:** records được đồng bộ trong giai đoạn nào, phiên bản nào.
- **Action:** delete, purge, restrict access, anonymize, cease processing hoặc hold/review.
- **Retention exception:** nghĩa vụ lưu, security audit, backups, legal hold.

### 5.2. Tối thiểu hóa phạm vi trong yêu cầu

Một yêu cầu “remove marketing contact” không được biến thành “delete all vendor account” nếu SaaS đó còn giữ ticket hợp lệ hoặc records của nhiều tenants. Ngược lại, xóa một contact khỏi active campaign không đủ nếu purpose kết thúc và có segment exports cũ.

### 5.3. Identity mapping và aliases

Không gửi đơn giản “xóa mọi record khớp email” khi email có thể được tái sử dụng, có nhiều accounts hoặc ghi nhận sai. Cần verified mapping giữa **trusted internal subject, vendor tenant/workspace, remote IDs và ownership**. Để tránh lộ PII, dùng opaque references hoặc privacy-safe mapping theo contract; chỉ gửi raw identifier nếu thật sự cần và được phê duyệt.

### 5.4. Multi-subject records

Một support ticket có thể nhắc tới hai người, một invoice có dữ liệu giao dịch của khách và nhân viên, một shared document có nhiều chủ sở hữu. Xóa toàn record có thể làm mất dữ liệu hợp lệ của người khác; giữ nguyên cũng có thể làm dữ liệu quá scope. Cần review **selective redaction, partial deletion, restricted retention** và thẩm quyền nghiệp vụ.

## 6. Khi nào phải xóa, khi nào chỉ hạn chế?

### 6.1. Decision matrix

| Tình huống | Quyết định sơ bộ | Điều cần xác minh |
|---|---|---|
| Hết mục đích, hết retention, không hold | Delete eligible copies | Scope, downstream, evidence |
| Có active legal hold | Retain restricted scope | Hold owner, review/expiry |
| Vendor backup trong DR retention | Controlled retention + restore gate | Backup terms, access, expiry |
| Processor chỉ có delete soft | Review purge workflow/terms | UI hidden ≠ purge |
| Data còn phục vụ một purpose được phép | Partial/restrict/retain | Legal basis/need-to-know |
| Không rõ remote record mapping | Pause + verify identity | Không xóa theo email đoán |
| Contract không có deletion mechanism | Escalate/mitigate | Alternative and accountability |
| Subprocessor chậm xác nhận | Pending downstream | Owner, deadline, follow-up |
| Vendor đóng tài khoản nhưng export tồn tại | Copy-specific cleanup | Recipients và backup policies |
| Bị phát hiện chia sẻ trái phép | Contain + incident response | Không phá evidence đang hold |

### 6.2. Không tự quyết định giữ vĩnh viễn vì “có backup”

Backup có thể không hỗ trợ xóa chọn lọc ngay, nhưng cần **thời hạn, quyền hạn chế, restore gate và disposition theo policy**. Không biến “backup khó xóa” thành retention vô hạn không review.

### 6.3. Không xóa chứng cứ trái thẩm quyền

Một dữ liệu đang có nghĩa vụ lưu/case hold không được tự xóa để đóng yêu cầu. Đánh dấu phần giữ `RETAINED_WITH_REASON` và giới hạn sử dụng ngoài mục đích. Hold có thể chỉ áp một tập record, không phải mọi dữ liệu cùng vendor.

## 7. Hợp đồng, DPA và cam kết xác nhận xóa

### 7.1. Nội dung kỹ thuật cần biết trước khi tích hợp

Một điều khoản “data shall be deleted when requested” là chưa đủ cho vận hành. Cần yêu cầu/kiểm tra:

| Điều khoản/vận hành | Câu hỏi |
|---|---|
| Scope và định danh | Xóa theo account, subject, record, field hay tenant? |
| API/UI semantics | Soft-delete, disable, archive, purge, async job? |
| Active data timelines | Khoảng thời gian xử lý theo terms là gì? |
| Backup retention | Có giữ bản backup, expiry, restoration restrictions? |
| Logs/security records | Trường nào được giữ và vì sao? |
| Subprocessors | Ai nhận dữ liệu, ai phải xác nhận? |
| Data return/export | Export đã tạo hoặc bàn giao xử lý thế nào? |
| Termination/offboarding | Điều gì xảy ra khi kết thúc hợp đồng? |
| Confirmation content | Scope, method, timestamp, status, signer, exceptions? |
| Verification rights | API checks, documentation, audit/assurance reports? |
| Dispute/escalation | Khi không xóa kịp hoặc sai scope, ai chịu trách nhiệm? |
| Security incident | Token leak/data exposure khác normal deletion ra sao? |
| Regions/data transfer | Cross-region backup hay provider routing có điều kiện gì? |
| Change notification | Provider thay retention, subprocessor, API semantics có báo? |

### 7.2. Không tự bịa thời hạn tuân thủ

Các mốc ngày trong ví dụ là **placeholder thiết kế**, không phải SLA hoặc yêu cầu pháp luật mặc định. Thời hạn thực phải xuất phát từ **nghĩa vụ áp dụng, DPA/hợp đồng, vendor terms và policy** được người có thẩm quyền xác nhận.

### 7.3. Bên nhận độc lập có thể cần quy trình khác

DPA với một processor khác nghĩa vụ của đối tác là controller độc lập. Không dùng cùng một biểu mẫu “we instruct you to erase everything” cho mọi quan hệ. Nếu không rõ vai trò, cần owner/legal review thay vì cố định trong code.

### 7.4. Những thay đổi của vendor có thể phá khả năng xác nhận

Vendor đổi API từ synchronous delete sang asynchronous job, thay recycle bin semantics, mở thêm subprocessor hay region có thể khiến existing confirmation pipeline báo sai. Cần versioned contracts và review trigger, không coi tài liệu tích hợp viết một lần là đủ.

## 8. Một yêu cầu xóa chuẩn cần chứa gì?

### 8.1. Bản ghi yêu cầu nội bộ

~~~yaml
third_party_deletion_request:
  case_ref: DEL-OPAQUE-0042
  requested_at: 2026-11-30T08:00:00Z
  source: authorized_privacy_or_retention_workflow
  authorization_ref: verified-decision-42
  data_owner_ref: customer-data-owner
  controller_or_recipient_role_ref: approved-vendor-relation
  policy_version: third-party-deletion-v3

  subject_scope:
    tenant_ref: tenant-opaque-A
    subject_ref: subject-opaque-42
    verified_alias_mapping_ref: protected/aliases-42
    remote_workspace_ref: support-workspace-A

  recipient_scope:
    recipient_ref: support-saas-opaque
    contract_ref: dpa-support-v4
    integration_ref: integration-opaque-A
    remote_record_refs:
      - contact-opaque-42
      - ticket-opaque-424

  action:
    purpose_ref: support_case_purpose_ended
    categories: [contact_profile, approved_ticket_data]
    approved_operations: [delete_eligible_active, reconcile_copies]
    retention_hold_review_ref: hold-review-42

  evidence:
    response_contract_ref: vendor-deletion-confirmation-v2
    receipt_store_ref: protected/receipts-42
    raw_customer_payload_in_logs: false

  controls:
    stop_reimport_before_delete: true
    revalidate_scope_before_execution: true
    stable_idempotency_key_ref: delete-case-vendor-target-42
    async_status_tracking: required
~~~

Đây là YAML minh họa cho **mô hình dữ liệu nội bộ**, không phải payload chung dùng được với mọi SaaS. Mỗi vendor adapter cần ánh xạ sang schema/API được nhà cung cấp công bố, và không xuất các internal policy refs nếu họ không cần.

### 8.2. Request gửi vendor chỉ nên chứa trường cần thiết

Các trường có thể là **vendor tenant/workspace, remote record ID, operation type, approved case ref, idempotency key, callback route**. Không gửi nguyên hồ sơ khách, lý do nhạy cảm, toàn bộ lịch sử thanh toán hoặc notes chỉ để chứng minh cần xóa.

### 8.3. Bảo vệ endpoint và credential

Dùng destination-scoped credentials, TLS, audience/scope đúng, rate limits và least privilege. Không gửi bearer token/secret trong email hoặc ticket. Nếu callback webhook, xác thực provider, chữ ký/secret tùy contract, chống replay và mapping case ID.

### 8.4. Stop re-ingestion trước khi yêu cầu xóa

Một CRM contact có thể được xóa ở SaaS nhưng import job hôm sau lại tạo contact từ upstream. Deletion plan cần cập nhật **source sync flags, suppression/tombstone, replay barrier và purpose state** để không phát sinh lại dữ liệu trái quyết định hiện hành. Không giữ suppression registry vô hạn ngoài policy mà không review.

## 9. Confirmation receipt phải xác nhận được điều gì?

### 9.1. Các trường quan trọng trong receipt

| Field | Vai trò |
|---|---|
| `confirmation_ref` | ID không thể nhầm với operation khác |
| `request_ref/case_ref` | Correlation với approved request |
| `recipient_identity` | Nhà cung cấp/workspace thực |
| `remote_scope_ref` | Remote resource IDs/tenant và categories |
| `action_semantics` | Soft delete, purge, restrict, anonymize hoặc controlled retention |
| `decision/status` | Completed/partial/pending/rejected |
| `effective_at` | Thời điểm hiệu lực theo contract |
| `confirmed_at` | Thời điểm provider phát hành xác nhận |
| `verification_method` | API state, operation report, vendor attestation, audit |
| `backup_retention` | Phần còn giữ, expiry/policy |
| `subprocessor_status` | Chain completed/pending/not applicable/unknown |
| `exceptions` | Hold/records/operational constraints |
| `signer/issuer_ref` | Nguồn xác nhận đáng tin |
| `integrity/authentication` | Signature/hash hoặc protected transport |
| `contract_version` | Diễn giải kết quả chính xác |
| `evidence_reference` | Protected link/ref, không raw dataset |

### 9.2. Định dạng JSON minh họa

~~~json
{
  "confirmation_ref": "vendor-confirmation-opaque-42",
  "request_ref": "vendor-delete-job-42",
  "case_ref": "DEL-OPAQUE-0042",
  "recipient_ref": "support-saas-opaque",
  "workspace_ref": "support-workspace-A",
  "scope": {
    "remote_record_refs": ["contact-opaque-42", "ticket-opaque-424"],
    "data_categories": ["contact_profile", "ticket_data"]
  },
  "action": "delete_eligible_active_records",
  "status": "partially_confirmed",
  "effective_at": "2026-11-30T08:40:00Z",
  "confirmed_at": "2026-11-30T08:44:10Z",
  "verification_method": "provider_api_and_signed_receipt",
  "active_records": "not_visible_to_authorized_workspace",
  "backups": {
    "status": "retained_under_documented_recovery_policy",
    "policy_ref": "provider-backup-retention-v2",
    "expiration_confirmation": "pending"
  },
  "subprocessors": {
    "status": "confirmation_pending",
    "outstanding_refs": ["subprocessor-opaque-X"]
  },
  "exceptions": [],
  "issuer_ref": "approved-provider-identity",
  "evidence_ref": "protected/confirmation-evidence-42"
}
~~~

JSON này mô tả **một trạng thái chưa hoàn toàn xong**. Không chuyển `partially_confirmed` thành “deleted everywhere” khi backups hoặc subprocessors vẫn pending.

### 9.3. Receipt và certificate không tự bảo đảm tính xác thực

PDF/email/API response có thể bị giả mạo, sai mapping, ký bởi người không có thẩm quyền hoặc lấy từ một workspace khác. Cần **verify sender, API credential, signature/integrity, source, request ref, recipient account, scope và timestamps** theo contract. Chỉ vì file có tiêu đề “Certificate of Deletion” không chứng minh nó đúng yêu cầu.


## 10. Thiết kế vòng đời yêu cầu và trạng thái xác nhận

Một bên thứ ba có thể trả kết quả trong vài giây hoặc qua một job kéo dài. Không sử dụng một cột boolean `deleted=true` duy nhất cho mọi targets.

### 10.1. State machine per recipient/target

~~~mermaid
flowchart TD
  A["Authorized deletion case"] --> B["Resolve recipient, scope, contract"]
  B --> C["Stop approved re-sync paths"]
  C --> D["Send idempotent vendor request"]
  D --> E{"Accepted by provider?"}
  E -->|"No"| F["Review rejection or retry policy"]
  E -->|"Yes"| G["Await job status / callback"]
  G --> H["Authenticate and correlate confirmation"]
  H --> I["Check reported scope and operation"]
  I --> J["Reconcile active data, backups, subprocessors"]
  J --> K{"All required targets resolved?"}
  K -->|"No"| L["Partial / pending / exception with owner"]
  K -->|"Yes"| M["Close for declared scope"]
  L --> N["Scheduled follow-up, escalation, review"]
  N --> G
~~~

### 10.2. Trạng thái nên có nghĩa hẹp, kiểm tra được

| State | Ý nghĩa chính xác | Tránh suy luận |
|---|---|---|
| `NEW` | Case mới được ghi, chưa phê duyệt | “Vendor đang xử lý” |
| `SCOPE_VERIFIED` | Identity, tenant, purpose được duyệt | Dữ liệu đã xóa |
| `VENDOR_REQUEST_SUBMITTED` | Có outbound attempt và correlation | Vendor đã nhận |
| `VENDOR_REQUEST_ACKNOWLEDGED` | Vendor nhận theo contract | Job đã hoàn thành |
| `VENDOR_PROCESSING` | Job đang chạy | Không còn active data |
| `VENDOR_REJECTED` | Bên nhận không chấp nhận theo error | Không có cách khắc phục |
| `VENDOR_REPORTED_COMPLETED` | Vendor báo completed theo semantics | Bản sao chưa nêu đã xóa |
| `ACTIVE_ABSENCE_VERIFIED` | Authorized read không thấy target | Backups/exports đã hết |
| `SUBPROCESSOR_PENDING` | Downstream chain chưa xác nhận | Tất cả recipient đã xóa |
| `RETENTION_EXCEPTION` | Giữ có lý do/hiệu lực hợp lệ | Deleted |
| `EVIDENCE_INSUFFICIENT` | Không đủ xác thực hoặc scope | Success |
| `PARTIAL_CLOSED_WITH_EXCEPTIONS` | Có decision được duyệt cho targets | “All deleted everywhere” |
| `VERIFIED_FOR_SCOPE` | Required targets đạt kết quả phù hợp policy | Unknown copies bên ngoài inventory không có |

### 10.3. Trạng thái cấp case phải tổng hợp đúng

Nếu 3 vendors trả confirmed, 1 vendor pending, 1 backup retained-with-reason, tổng thể **không được chuyển thành `all_deleted`**. Có thể đánh dấu `PARTIALLY_VERIFIED` hoặc `CLOSED_WITH_DOCUMENTED_RETENTION` chỉ khi tất cả ngoại lệ và pending đã được xử lý theo chính sách đóng case. Trường hợp pending chưa đến hạn phải có owner/tác vụ theo dõi.

### 10.4. “Failed” là kết quả cần mô tả rõ

Một vendor báo 404 có thể có nghĩa remote record không tồn tại, namespace sai, bị ẩn do quyền, hoặc xóa trước đó. Không tự suy success từ mọi 404. Cần đối chiếu remote mapping, identity và operation history trước khi xác nhận absence.

## 11. Xác minh response/webhook từ nhà cung cấp

### 11.1. Webhook không tự đáng tin

Một attacker có thể gửi HTTP POST tới callback endpoint với JSON `{"status":"deleted"}`. Backend không được cập nhật completion từ body chưa xác thực. Cần **trusted provider identity, signature/mTLS hoặc authentication phù hợp contract, chống replay và mapping job/tenant/target**.

### 11.2. Các bước xử lý webhook

~~~text
Receive vendor webhook
  -> enforce TLS, transport and request budget
  -> identify expected recipient integration
  -> verify signature/authentication on original message bytes
  -> validate timestamp/nonce/replay window as contract requires
  -> parse schema, version and allowed fields
  -> match request/job/workspace/target to a known approved case
  -> verify legal status transition and idempotency
  -> store raw evidence in protected vault only if necessary
  -> append privacy-safe status event
  -> schedule independent reconciliation if required
~~~

Nếu provider dùng scheme ký khác, thực thi chính xác theo tài liệu của provider; không bịa header signature hoặc algorithm chung. **Verify trước khi tin nội dung**, đồng thời tránh log raw webhook bodies chứa PII.

### 11.3. Signature đúng chưa chắc scope đúng

Một event ký hợp lệ có thể thuộc **workspace B**, trong khi case của tenant A. Đối chiếu `case_ref`, `operation_ref`, remote workspace, resource ID, action và contract version. Không chỉ check `status=completed`.

### 11.4. Replay, duplicate và out-of-order

- Vendor có thể gửi cùng event nhiều lần.
- Webhook “completed” có thể đến trước status “processing” do retry/network.
- Vendor có thể thay job attempt ID khi retry.
- Một event cũ từ case khác có thể có cùng remote contact ref.
- Một record có thể được tạo lại sau delete do sync job.

Lưu event IDs/sequence hoặc version theo contract; state transition **monotonic có điều kiện** và reject stale callbacks. Không coi event timestamp từ client chưa xác thực là sự thật tuyệt đối.

### 11.5. Chỉ nên công bố endpoints cần thiết

Webhook endpoint không nên có administrative delete rights; nó chỉ xác minh và ghi trạng thái hoặc xếp tác vụ reconciliation. Credential đã lộ phải được rotate, events sai bị cô lập, evidence được giữ tối thiểu cho điều tra.

## 12. Polling trạng thái và reconciliation khi API bất đồng bộ

Không phải vendor nào cũng có webhook. Một số cung cấp job status API, audit logs, deletion exports hoặc chỉ manual ticket.

### 12.1. Polling strategy

1. Gửi request với idempotency reference nếu provider hỗ trợ.
2. Lưu operation ID và effective contract semantics.
3. Poll ở cadence/budget được phép; áp rate limits/backoff.
4. Validate response tenant/workspace/job ID và status version.
5. Khi báo completed, thực hiện authorized **read-after-delete** nếu API cho phép.
6. Kiểm tra recycle bin, other copies, export registry và backup terms.
7. Ghi pending exceptions với owner và kỳ review.
8. Không poll vô hạn: có escalation khi deadline hoặc retry budget vượt ngưỡng.

### 12.2. Timeout: không biết đã xóa hay chưa

~~~text
DELETE request sent
  -> network timeout
  -> provider may have executed deletion
  -> do not blindly submit broader request
  -> query operation ID or remote state
  -> retry with same stable key if safe
  -> otherwise mark UNKNOWN_NEEDS_RECONCILIATION
~~~

Nếu API không hỗ trợ idempotency, cần adapter quản lý job state và kiểm tra request history. Không biến timeout thành `SUCCESS` hoặc `FAILED` mà không có evidence.

### 12.3. Eventual consistency và caches

Vendor có thể trả completed nhưng search index/cache vẫn có data trong khoảng propagation. Ngược lại, read API có thể không thấy contact vì permission/filter, không phải purge. Verification phải dựa trên **đường phục vụ được phê duyệt, data model và consistency contract**, với trạng thái pending nếu chưa đủ.

### 12.4. Reconciliation độc lập

Đối soát không chỉ đọc status job mà còn so **manifest với observed target set**, receipt, logical absence, vendor backup status và downstream confirmations. Nếu discovered copy mới, mở target/review mới thay vì thay bằng lời nói “cũng đã xóa”.

## 13. Vendor adapters: không có một API delete chung

Mỗi nhà cung cấp có cách định danh, status, entitlement và retention khác nhau. Thiết kế adapters để **phân biệt dữ liệu chung của case với logic provider-specific**.

### 13.1. Interface ở mức ý tưởng

~~~java
// Java-style pseudocode, không phải thư viện có sẵn.
interface RecipientDeletionAdapter {
    ValidatedRemoteScope resolveScope(AuthorizedDeletionCase deletionCase);

    SubmissionReceipt submit(
        ValidatedRemoteScope remoteScope,
        String idempotencyKey
    );

    ProviderOperationStatus getOperationStatus(
        String operationRef,
        ValidatedRemoteScope remoteScope
    );

    TargetVerification verify(
        ValidatedRemoteScope remoteScope,
        DeletionEvidenceContract contract
    );

    RetentionAndSubprocessorStatus listKnownExceptions(
        ValidatedRemoteScope remoteScope
    );
}
~~~

`ValidatedRemoteScope` cần chứa trusted tenant/workspace/record IDs, không chỉ một email nhận từ request. Adapter không tự quyết định legal basis hoặc rộng quyền deletion; đó là phần của authorized case và policy.

### 13.2. Kiểm soát credentials per destination

Một marketing SaaS token không được dùng để gọi CRM vendor hoặc xóa tài nguyên của tenant khác. Mỗi adapter dùng scopes/audience hợp lệ, giữ secrets trong secret manager, không log signed URLs/token, có rotation và hạn quyền.

### 13.3. Đừng viết generic retry mà bỏ qua semantics

Một số delete APIs idempotent, một số tạo asynchronous jobs mới, một số chuyển record vào recycle bin hoặc không chấp nhận repeated request. Retry phải được thiết kế trên **provider contract**, không phải wrapper `while(!success) deleteAgain()`.

### 13.4. Adapter phải có tests cho version drift

Khi vendor thay endpoint, error code, JSON schema, response status hoặc retention terms, hệ thống có thể báo sai “completed”. Lưu contract version, có synthetic integration tests/sandbox và alert khi response unknown, không silent-success.

## 14. Stop re-import và ngăn dữ liệu tái xuất hiện

### 14.1. Những luồng tái tạo records

| Luồng | Cơ chế hồi sinh | Kiểm soát |
|---|---|---|
| Scheduled CRM sync | Source contact được sync lại | Suppression/tombstone theo purpose |
| CDC replay | Old event update được xử lý trễ | Version-aware deletion barrier |
| ETL/warehouse backfill | Historical events tạo lại profile | Apply current deletion/retention decisions |
| SaaS restore | Provider phục hồi backup cũ | Provider restore controls + reapply deletes |
| Manual CSV upload | Operator import file cũ | Import validation, permissions, audit |
| Retry queue | Message cũ chứa profile payload | Consumer reauthorization |
| External partner | Recipient tiếp tục gửi dữ liệu | Contract notifications và source gating |

### 14.2. Cleanup confirmation phải có phần “no re-creation”

Một vendor báo active delete success chưa đủ nếu integration vẫn đẩy lại record. Dựng **deletion ledger/suppression controls** trong các hệ được phép, lưu identity refs tối thiểu và version/event checkpoint để chặn updates cũ; xem retention của ledger theo replay/restore windows thay vì giữ vô thời hạn.

### 14.3. Suppression registry cũng là dữ liệu cần quản trị

Một danh sách “không được recontact” có thể là mục đích hợp lệ trong một số mô hình, nhưng vẫn là dữ liệu liên quan cá nhân. Cần classification, access, retention và chính sách không dùng để profiling ngoài purpose.

### 14.4. Không xóa nguồn identity map quá sớm

Nếu xóa mapping internal→vendor trước khi nhận confirmations, có thể mất remote IDs để kiểm tra copies. Lưu **protected minimal mapping có thời hạn** phục vụ deletion reconciliation, thay vì giữ raw hồ sơ đầy đủ.

## 15. Soft delete, recycle bin và purge

### 15.1. Các nghĩa thường bị trộn

- **Deactivate/suspend:** record còn nhưng không dùng như trước.
- **Archive:** di chuyển khỏi active UI, vẫn còn lưu.
- **Soft delete:** gắn tombstone/`deleted_at`, có thể khôi phục.
- **Trash/recycle bin:** tạm ẩn cho tới purge/retention.
- **Hard delete/logical purge:** active store loại record theo semantics API.
- **Backup expiration:** bản backup dần hết hạn/được xử lý theo policy.
- **Physical media sanitization:** thuộc storage backend/asset lifecycle, không tự kiểm chứng chỉ bằng API.
- **Crypto-erasure:** mất khả năng decrypt trong phạm vi khóa đã review, không xử lý mọi plaintext copy.

### 15.2. Verification checklist cho vendor có recycle bin

1. Khi gọi delete, record chuyển state nào?
2. Có thể khôi phục trong bao lâu?
3. Ai có quyền restore hoặc purge?
4. Contact có còn trong API/reporting/search?
5. Attachments/events có cascade không?
6. Có exports/caches tồn tại độc lập không?
7. Backups và logs xử lý theo policy nào?
8. Thời điểm completion được định nghĩa ra sao?
9. Có confirmation cho subprocessors không?
10. Có bằng chứng đầy đủ cho từng phạm vi đã yêu cầu không?

### 15.3. “Không thấy” không bằng “không tồn tại”

Một API trả 404 có thể do token thiếu quyền, workspace sai, record archived hoặc filter default che deleted rows. Khi đọc sau xóa, dùng đúng authorized identity/context, kiểm tra error semantics và kết hợp provider status/receipt.

## 16. Backups, snapshots và restore gates của bên thứ ba

### 16.1. Retention của backups có thể khác active data

Nhiều vendors quản lý backups riêng nhằm phục hồi dịch vụ. Thỏa thuận cần làm rõ **backup retention, isolation, user-facing access, restore testing, reapply deletion và thời hạn xóa/expiry**. Nếu không hỗ trợ selective purge, có thể giữ dữ liệu ở backup đúng chính sách và chặn serving lại, nhưng không được báo đã xóa khỏi backup.

### 16.2. Restore gate

~~~mermaid
flowchart TD
  A["Vendor backup restore"] --> B["Isolated recovery environment"]
  B --> C["Load current deletion/retention/hold decisions"]
  C --> D["Reapply eligible deletes, access restrictions, tombstones"]
  D --> E["Rebuild caches, search and derivatives under policy"]
  E --> F{"Validation passed?"}
  F -->|"No"| G["Quarantine and review"]
  F -->|"Yes"| H["Controlled production cutover"]
~~~

Khi hợp đồng không cho khách hàng kiểm chứng restore process trực tiếp, cần **provider documentation, audit/assurance evidence và confirmation ở mức có thể**. Không tự tuyên bố restore gate đã chạy chỉ vì có dòng trong policy.

### 16.3. Vendor phải phân biệt bản backup bị giữ và active data

Một receipt hợp lý có thể ghi `active_deleted=true` nhưng `backup_retained_under_policy=true`, kèm expiry/review schedule và trách nhiệm không phục vụ dữ liệu khi khôi phục. Hệ thống của người yêu cầu không nên ép nó thành một boolean chung.

### 16.4. Hold và DR cần giữ đúng scope

Một vendor có legal hold cho một ticket không nhất thiết được giữ mọi marketing event của cùng subject. Nếu vendor không hỗ trợ field-level purge, cần documented technical limitation, controls và owner review — không im lặng bỏ qua.

## 17. Subprocessor chain và propagated deletion

### 17.1. Bên nhận đầu tiên có thể không là nơi cuối

Support SaaS có thể dùng cloud storage, search, analytics, content delivery, email notifications và monitoring subprocessors. Một vendor certificate chỉ xác nhận chính vendor đã xóa active record có thể **không nói gì về các bên tiếp theo**, hoặc có thể bao gồm subprocessors theo terms. Phải hiểu phạm vi thật của confirmation.

### 17.2. Ba mô hình bằng chứng

| Mô hình | Đặc điểm | Điều cần xác minh |
|---|---|---|
| Direct confirmations | Subprocessor trả receipt riêng | Nguồn, scope, data mapping, chain completeness |
| Vendor attests downstream | Vendor xác nhận đã phối hợp subprocessors | Terms, loại copy, exceptions |
| Contractual assurance | DPA quy định deletion khi end-of-purpose | Không tự là case-specific proof |
| No visibility | Không có chain status | Gap, owner, escalation |

### 17.3. Không gọi subprocessor trực tiếp nếu không có quyền

Một tổ chức có thể không có quan hệ API/hợp đồng với subprocessor. Việc tự gửi lệnh xóa có thể sai thẩm quyền hoặc bỏ qua vendor governance. Theo contract, yêu cầu vendor chịu trách nhiệm downstream và cung cấp bằng chứng phù hợp. Nếu có đường trực tiếp được duyệt, tách workflow riêng.

### 17.4. Thay danh sách subprocessors là review trigger

Nếu vendor thêm một subprocessor mới hoặc thay data region, deletion inventory và evidence semantics có thể đổi. Lưu bản version của chain, update data maps và đánh giá liệu older receipts đã bao gồm recipients tại thời điểm data transfer hay chưa.

## 18. Logs, security records và exports tại bên thứ ba

### 18.1. Không phải mọi copy là contact record

Một marketing SaaS có thể giữ event logs, segments, audit trails và interaction histories. Một support SaaS có ticket conversations và attachments; payment provider có transaction records; AI provider có prompt/response logs theo terms. Xóa contact record là **một phần** trong data lifecycle.

### 18.2. Retention cho logs có thể có purpose riêng

Security/fraud/audit logs có thể được giữ có căn cứ, nhưng không vì vậy giữ raw payload, token hoặc khách hàng contact details vô hạn. Vendor phải có data categories, purpose, restrictions và expiry rõ; bên yêu cầu ghi lại `RETAINED_WITH_REASON`, không nói mọi data đã xóa.

### 18.3. Exports có thể không bị purge khi source bị xóa

Ví dụ nhân viên support đã tải CSV, BI provider đã export report qua SFTP, hoặc third-party tool đã lấy webhook payload. Những bản này có recipient/retention riêng. Deletion request nên bao gồm **known export copies** và quyền yêu cầu downstream processors theo contract.

### 18.4. Bản sao offline ngoài quyền kiểm soát không có bảo đảm tuyệt đối

Thu hồi shared link hoặc tài khoản SaaS không thu hồi một file người nhận đã tải về máy. Có thể áp chính sách tổ chức/contractual obligations, endpoint controls và follow-up; nhưng không khẳng định mọi offline device đã bị xóa khi chưa có evidence.

## 19. Cấp độ bằng chứng và assurance model

Thay vì chỉ có “certificate attached” hoặc “not attached”, tổ chức nên phân loại **nguồn, khả năng xác thực và độ bao phủ** của evidence.

### 19.1. Thang đo minh họa (không phải tiêu chuẩn pháp lý)

| Cấp độ nội bộ | Ví dụ | Giới hạn |
|---|---|---|
| A0 — Requested | Outbound request log | Chỉ biết đã yêu cầu |
| A1 — Acknowledged | Vendor đã nhận request | Chưa chứng minh execution |
| A2 — Operational result | Job completed theo API | Phụ thuộc semantics |
| A3 — Scoped observable absence | Authorized query không thấy record | Không thấy trong view đang kiểm |
| A4 — Provider attestation | Receipt có scope, ký xác thực, exceptions | Là khẳng định của vendor |
| A5 — Additional independent assurance | Kết hợp audit/technical test/contract review | Không chứng minh mọi physical byte |

**Không cộng cấp độ như điểm số chứng minh tuyệt đối.** Một A4 receipt về active contact không tốt hơn một A3 verification về object versions cho mọi use case: **độ bao phủ target và semantics** quan trọng hơn tên cấp độ.

### 19.2. Ma trận coverage

Một case có thể có bằng chứng mạnh cho active CRM contact, nhưng không có gì cho exports, subprocessors hoặc backups. Nên báo:

~~~text
Target                    Evidence                     Status
Support contact active    API status + vendor receipt  Verified for active scope
Ticket attachment         No independent check         Pending
CRM recycle bin           Provider purge report        Vendor-confirmed
Reporting export          Recipient not confirmed      Pending
Vendor backup             Documented DR retention      Retained under policy
Subprocessor chain        Vendor summary, 1 unknown    Partial
~~~

### 19.3. Evidence nên được lưu tối thiểu

Chỉ lưu `case_ref`, `recipient_ref`, `target_ref`, action, contract/version, timestamps, method, result, limitations, protected pointer và integrity metadata. Không đính kèm raw deleted profile, full access token, signed URLs hoặc personal messages để “chứng minh đã xóa”.


## 20. Policy as code cho yêu cầu và xác nhận xóa

Một chương trình quản trị bên thứ ba cần cấu trúc policy rõ để privacy owner, integration owner và security cùng review được **scope, quyền, retention, evidence, retries và lời kết luận được phép đưa ra**.

~~~yaml
third_party_deletion_confirmation_policy:
  policy_id: vendor-deletion-confirmation-v3
  owner: privacy-security-and-vendor-governance
  version: 2026-11-30-v1

  prerequisites:
    verified_requester_and_subject_scope: true
    authorized_data_owner_decision: true
    active_purpose_and_retention_review: true
    legal_hold_review: true
    recipient_inventory_and_remote_mapping: true
    recipient_role_and_contract_review: true
    no_implicit_cross_tenant_deletion: true

  request:
    default_action: delete_only_eligible_data
    raw_customer_profile_in_request: prohibited
    use_opaque_refs_when_supported: true
    remote_workspace_must_be_verified: true
    stable_idempotency_key: true
    stop_unapproved_resync_before_submission: true

  vendors:
    support_saas:
      contract_ref: contracts/support-dpa-v4
      operation_ref: adapters/support-deletion-v2
      required_confirmation:
        - request_and_scope
        - active_data_semantics
        - attachments_and_exports_scope
        - retention_exceptions
        - subprocessor_scope_or_explicit_gap
      signed_webhook_ref: webhooks/provider-signing-contract
      read_after_delete: when_supported_and_authorized
      unknown_api_result: reconcile_not_success
    analytics_saas:
      contract_ref: contracts/analytics-processing-v3
      operation_ref: adapters/analytics-deletion-v1
      required_confirmation:
        - event_and_profile_scope
        - downstream_dataset_handling
        - backup_retention
      confirmation_method: approved_provider_ticket_or_api
      downstream_copies: must_be_reviewed
    independent_recipient:
      role_review: required
      no_unilateral_assumption_of_delete_authority: true

  verification:
    approval_must_match_execution_scope: true
    webhook_identity_and_integrity_check: required
    remote_tenant_and_operation_match: required
    evidence_semantics_and_version_recorded: true
    provider_receipt_not_equal_physical_wipe: true
    per_target_status_required: true
    unknown_target_state: not_verifiable
    pending_subprocessor: do_not_claim_full_completion

  retention:
    backup_retained: record_policy_and_restore_gate
    legal_hold: retain_with_reason_and_review_owner
    deletion_ledger: minimum_necessary_with_expiry_review
    evidence_ref: policies/deletion-evidence-retention
    raw_deleted_payload_in_audit: prohibited

  monitoring:
    pending_confirmation_owner: required
    retry_budget_ref: operations/vendor-delete-retry
    deadline_ref: agreements/recipient-specific-terms
    evidence_integrity_check: required
    escalations: vendor_management_privacy_security

  reports:
    distinguish_sent_acknowledged_verified: true
    list_outstanding_targets_and_exceptions: true
    completion_claim_scope_must_match_evidence: true
    no_unqualified_erased_everywhere_claim: true

  review_on:
    - vendor_api_or_contract_version_change
    - new_recipient_or_subprocessor
    - new_export_or_sync_flow
    - retention_or_hold_change
    - vendor_account_or_region_change
    - lost_or_invalid_confirmation
    - restore_or_reimport_test_failure
~~~

Đây là **DSL kiến trúc minh họa**, không tự thực thi ở bất cứ SaaS nào. Cần policy engine/workflow cùng vendor-specific adapters và IAM thực. Những keys trong YAML không được xem là quyền xóa chỉ vì đã điền giá trị.

### 20.1. Rule precedence

Một approved operation không được vượt **hard deny** như wrong tenant, active hold hoặc missing authorization. Nếu vendor báo có thể purge nhưng case không đủ điều kiện thì không gọi. Nếu evidence không đủ, chọn `PENDING/REVIEW` thay vì tự gán verified.

### 20.2. Có ngoại lệ chính thức, không có “silent skip”

Một vendor không cung cấp API cho selective deletion cần ticket/contractual review, hạn quyền và retention decision. Không bỏ qua vendor khỏi scope hay tự chuyển sang `NOT_APPLICABLE` vì khó thực hiện.

### 20.3. Chính sách trên bản đồ dữ liệu mới là điều kiện cần

Nếu một integration mới không có trong catalog, policy không tự tìm ra recipient đã nhận dữ liệu. Nên đưa registration vào quy trình triển khai integration và kiểm toán egress data flows; dữ liệu ra khỏi tổ chức cần recipient lifecycle ngay từ đầu.

## 21. Luồng điều phối với Spring Boot và API vendor

### 21.1. Architecture flow

~~~mermaid
flowchart LR
  A["Verified deletion request"] --> B["Policy & scope decision"]
  B --> C["Recipient/record registry"]
  C --> D["Deletion outbox/jobs"]
  D --> E["Vendor adapter A"]
  D --> F["Vendor adapter B"]
  E --> G["API status / signed webhook"]
  F --> H["Ticket / provider receipt"]
  G --> I["Authentication and scope validation"]
  H --> I
  I --> J["Per-target deletion ledger"]
  J --> K["Reconciliation and retry"]
  K --> L["Scoped completion / pending report"]
~~~

### 21.2. Quan hệ bảng dữ liệu minh họa

~~~sql
-- Pseudocode DDL PostgreSQL; cần chuẩn hóa, migration và access controls.
CREATE TABLE deletion_cases (
    case_ref text PRIMARY KEY,
    verified_tenant_ref text NOT NULL,
    subject_ref text NOT NULL,
    purpose_ref text NOT NULL,
    policy_version text NOT NULL,
    authorization_ref text NOT NULL,
    state text NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE TABLE vendor_deletion_targets (
    target_ref text PRIMARY KEY,
    case_ref text NOT NULL REFERENCES deletion_cases(case_ref),
    recipient_ref text NOT NULL,
    remote_workspace_ref text NOT NULL,
    remote_record_ref text NOT NULL,
    required_action text NOT NULL,
    contract_version text NOT NULL,
    expected_remote_version text,
    status text NOT NULL,
    last_operation_ref text,
    updated_at timestamptz NOT NULL
);

CREATE TABLE vendor_deletion_receipts (
    receipt_ref text PRIMARY KEY,
    target_ref text NOT NULL REFERENCES vendor_deletion_targets(target_ref),
    issuer_ref text NOT NULL,
    verification_method text NOT NULL,
    declared_scope_ref text NOT NULL,
    provider_status text NOT NULL,
    evidence_protected_ref text NOT NULL,
    confirmed_at timestamptz NOT NULL
);
~~~

Các `subject_ref`, `remote_record_ref` là identifiers có thể liên kết người; cần encryption/access, purpose và retention. Không lưu raw email, phone, ticket text hoặc credentials mặc định trong bảng. Ràng buộc unique/idempotency trên `case_ref + target/ref + action + policy_version` cần thiết kế thêm theo hệ thật.

### 21.3. Pseudocode điều phối submission

~~~java
// Java-like pseudocode, không phải production SDK.
DeletionCase submitAuthorizedDeletion(VerifiedDeletionRequest request) {
    AuthorizedScope scope = authorization.verifyAndResolve(request);
    RetentionDecision retention = retentionPolicy.evaluate(scope);

    if (retention.unknown() || retention.hasBlockingHold()) {
        return caseRegistry.createReviewCase(scope, retention);
    }

    List<ValidatedRecipientTarget> targets =
        recipientRegistry.resolveKnownCopies(scope);

    if (targets.stream().anyMatch(ValidatedRecipientTarget::criticalMappingGap)) {
        return caseRegistry.createReviewCase(scope, "INVENTORY_GAP");
    }

    syncBarrier.applyApprovedSuppression(scope);

    DeletionCase deletionCase =
        caseRegistry.persistMinimalCaseAndTargets(scope, targets);

    outbox.enqueueTargets(deletionCase.caseRef(), targets);
    return deletionCase;
}
~~~

`VerifiedDeletionRequest`, `syncBarrier` và các services là abstractions giả. Trên hệ thực, cần transaction/outbox consistency, access, testing khi policy/holds thay đổi và retention của suppression ledger.

### 21.4. Tách submission khỏi completion

REST endpoint của khách có thể trả case reference sau khi yêu cầu được phê duyệt/queued. Không trả “deleted” ngay khi `outbox.enqueueTargets` thành công. Client có thể xem progression theo trạng thái được phép công bố, không lộ vendor internal IDs hoặc chi tiết dữ liệu tenant khác.

## 22. Xác minh receipt trong code và quản lý trạng thái

### 22.1. Pseudocode callback validation

~~~java
// Pseudocode: signing schemes and webhook schema are vendor-specific.
void onVendorDeletionCallback(RawWebhookRequest request) {
    VendorIntegration integration =
        trustedEndpointRegistry.resolve(request.targetEndpoint());

    verifiedWebhookService.verifyOriginalBytesAndHeaders(
        integration.signingContract(),
        request.rawBody(),
        request.headers()
    );

    CallbackEvent event =
        integration.adapter().parseAndValidateSchema(request.rawBody());

    if (replayLedger.hasProcessed(integration.id(), event.eventId())) {
        return;
    }

    VendorDeletionTarget target =
        targetRegistry.findByOperationRef(event.operationRef());

    if (!target.recipientRef().equals(integration.recipientRef())
        || !target.remoteWorkspaceRef().equals(event.workspaceRef())
        || !target.expectedAction().equals(event.action())
        || !target.approvedRemoteScope().covers(event.scope())) {
        securityAudit.recordMismatchWithoutRawValues(target, event);
        throw new SecurityException("Unmatched deletion confirmation");
    }

    statusService.applyAuthorizedMonotonicTransition(
        target,
        event,
        integration.confirmationSemantics()
    );
    replayLedger.recordProcessed(integration.id(), event.eventId());

    reconciliationQueue.schedule(target.targetRef());
}
~~~

**Thứ tự xử lý thực tế phải atomic/idempotent**: nếu ghi status thành công nhưng lưu replay marker thất bại, duplicate callbacks cần vẫn an toàn. Mã chỉ mô tả logic. Không log callback body, signing secret, raw remote customer IDs hoặc exception chứa PII.

### 22.2. Phân biệt event authenticity và provider claim

Webhook ký hợp lệ chứng minh event đến từ nguồn được cấu hình và chưa bị sửa theo scheme, **không tự chứng minh vendor đã xóa mọi copy**. Cần kiểm tra claims và evidence theo contract cùng target-level verification.

### 22.3. Inconsistent statuses

Nếu vendor báo `completed` rồi `failed` cho cùng operation, không chỉ ghi đè state bằng event mới nhất. So operation version, event sequencing và business semantics; đặt `RECONCILIATION_REQUIRED` khi mâu thuẫn. Có thể một downstream task mới fail sau khi active record đã deleted: phải giữ cả hai trạng thái riêng.

### 22.4. Không tự downgrade denial bằng retry

Nếu vendor trả `403 Forbidden` vì credential thiếu scope, không fallback dùng account admin có quyền rộng mà chưa được phê duyệt. Raise integration error, fix scoped permission/contract, kiểm tra case và audit.

## 23. Deadlines, escalation và theo dõi dài hạn

### 23.1. Deadline là thuộc tính của obligation, không tự suy từ 30 ngày

Một case có thời hạn theo luật áp dụng, hợp đồng, vendor SLA, business policy hoặc các điều kiện riêng. Hệ thống nên lưu `deadline_ref` và `effective_due_at` đã được owner xác nhận, không hardcode một con số chung cho mọi jurisdiction và vendor.

### 23.2. Monitoring metrics

| Metric | Ý nghĩa | Cần tránh |
|---|---|---|
| Vendor requests submitted | Số submissions | Không phải số deletes |
| Acknowledged rate | Vendor có phản hồi nhận | Không phải verified rate |
| Active deletion verified | Targets active absent được kiểm tra | Không bao gồm backups |
| Confirmation latency | Từ approval/request đến status định nghĩa | Không so vendor khác semantics bừa bãi |
| Outstanding subprocessors | Chain chưa resolved | Không cộng nhầm với active records |
| Backup retention exceptions | Copies còn theo policy | Không gọi deleted |
| Invalid/forged callbacks | Security monitoring | Không log raw evidence |
| Re-ingestion after delete | Sync/replay tái tạo data | Phân biệt approved new records |
| Not-verifiable targets | Contract/capability gap | Không ẩn bằng close case |
| Wrong-tenant attempts | Các hành động bị deny | Không lộ identity qua metric labels |
| Evidence completeness | Targets có method/receipt/status | Receipt không tự bảo đảm đủ |

### 23.3. Escalation ladder

1. Integration owner kiểm tra API/status và mapping.
2. Vendor operations/support cung cấp job state/confirmation.
3. Vendor management dùng thỏa thuận support/contract.
4. Privacy/records owner đánh giá impact, obligations, ngoại lệ.
5. Security/incident team tham gia nếu có exposure/unauthorized access.
6. Leadership/governance review nếu vendor không đáp ứng controls hoặc phải thay kiến trúc.

### 23.4. Auto-closure có điều kiện

Chỉ tự động đóng khi **mọi required target** có evidence đủ theo contract và không có unknown critical copy, hold/restriction được ghi đúng. Nếu provider chưa hỗ trợ xác nhận subprocessors, case không nên “thành công giả”; phải có policy quyết định liệu attestation của vendor có đủ và diễn giải giới hạn đó.

### 23.5. Ongoing checks có ích ở những trường hợp cụ thể

Một vendor có backup expiration trong tương lai hoặc confirmation còn pending cần follow-up có owner và deadline đã duyệt. Tránh poll vô hạn hoặc nhắc liên tục không theo SLA; đặt trigger gắn với **chưa hoàn tất một dependency cụ thể**.

## 24. Privacy-safe evidence vault và chain of custody

### 24.1. Bằng chứng phải đáng tin nhưng không chứa raw data thừa

Một certificate có thể tiết lộ email/name/remote IDs, đôi khi bản export trước khi xóa. Evidence vault cần **least privilege, encryption, immutable audit/retention phù hợp, access monitoring và protected references**. Không đính kèm raw customer row vào Slack/Jira chỉ để chứng minh vendor đã thao tác.

### 24.2. Integrity và provenance

- Ghi vendor identity/issuer, receipt ID, contract version và source channel.
- Verify signature/authentication theo vendor scheme.
- Ghi thời điểm received, validated, effective và confirmed.
- Lưu digest/hash của receipt khi phù hợp, nhưng hiểu hash không làm raw receipt anonymous.
- Giữ evidence store reference và verification outcome.
- Tách quyền đọc case status khỏi quyền đọc complete receipts.
- Có process chỉnh sửa/revoke false receipt và audit corrections.

### 24.3. Chain of custody và giới hạn

Một receipt PDF được tải về, gửi email, upload ticket rồi copy vào Drive có thể có nhiều representations. Khi audit, cần bản evidence canonical, integrity check và lịch sử người đọc/chỉnh, không phát tán nhiều copies. Không cố “bất biến vĩnh viễn” cho mọi evidence nếu retention có giới hạn; thiết kế legal hold/expiry.

### 24.4. Mẫu event sau xác minh

~~~yaml
deletion_confirmation_audit_event:
  event_ref: EVT-DEL-VERIFY-42
  case_ref: DEL-OPAQUE-0042
  target_ref: support-contact-opaque-42
  recipient_ref: support-saas-opaque
  issuer_ref: approved-provider-identity
  action: verify_provider_deletion_receipt
  policy_version: vendor-deletion-confirmation-v3
  contract_version: vendor-api-v2
  provider_result: active_records_deleted
  local_verification: authorized_read_absence
  backup_state: controlled_retention
  downstream_state: confirmation_pending
  case_status: partially_verified
  evidence_protected_ref: protected/receipt-42
  raw_customer_data_in_audit: false
  signing_secret_logged: false
~~~

### 24.5. Privacy response khác internal evidence

Báo cáo cho subject/data owner có thể chỉ cần trạng thái tóm tắt, các ngoại lệ liên quan và cách liên hệ. Internal evidence vault có thể chứa IDs và vendor receipt cần kiểm toán. Không đưa remote workspace secrets, account routing hay dữ liệu người khác vào privacy response.

## 25. Thông báo kết quả một cách chính xác

### 25.1. Ví dụ phrasing nên dùng khi bằng chứng đầy đủ một phần

> “Đã xác nhận xóa bản ghi đang hoạt động trong hệ thống hỗ trợ theo phạm vi yêu cầu. Một số bản sao lưu còn được giữ trong thời hạn khôi phục đã được phê duyệt và có kiểm soát truy cập/khôi phục. Xác nhận của một nhà thầu phụ đang được đối soát.”

Chỉ dùng khi các mệnh đề đúng với evidence của case thực tế, không sao chép câu này tự động cho mọi vendor.

### 25.2. Ví dụ phrasing không nên dùng

- “Tất cả dữ liệu đã biến mất vĩnh viễn khỏi Internet.”
- “Nhà cung cấp trả 200 nên đã xóa mọi backup.”
- “Không thấy trong giao diện nên không còn bản nào.”
- “Vì có certificate nên việc xóa chắc chắn được chứng minh trên mọi phần cứng.”
- “Các subprocessors cũng đã xóa” khi vendor chỉ xác nhận họ đã nhận yêu cầu.
- “No personal data retained” khi đang giữ audit/transaction records có lý do.

### 25.3. Giao diện trạng thái

| Trạng thái hiển thị | Điều kiện |
|---|---|
| Đang xác minh yêu cầu | Identity/purpose/authorization chưa hoàn tất |
| Đã chuyển yêu cầu cho bên nhận | Có submitted request |
| Bên nhận đang xử lý | Có acknowledged/processing evidence |
| Đã xác nhận xóa trong phạm vi đã nêu | Required scoped targets satisfied |
| Có dữ liệu được giữ theo nghĩa vụ | Held/retained scope với lý do |
| Đang chờ xác nhận bổ sung | Pending vendor/subprocessor/backup expiry |
| Cần kiểm tra bổ sung | Identity/copy/evidence gap |
| Không thể xác minh một phần | Contract/capability limitation rõ |

### 25.4. Phân biệt completed workflow và all-data-erased

Một workflow có thể **đóng về mặt quản trị** khi đã có quyết định và owner cho mọi ngoại lệ được phép, dù backup vẫn trong retention. Trạng thái đóng không đồng nghĩa mọi bytes đã xóa. API/report nên có trường `case_closure_state` riêng với `active_delete_state`, `retained_copy_state` và `outstanding_confirmation_count`.

## 26. Vendor offboarding và termination deletion

Khi kết thúc hợp đồng, mục tiêu có thể rộng hơn xóa một chủ thể: **toàn tenant/account data, exports, integration credentials, backups và hệ thống phụ trợ**.

### 26.1. Quy trình offboarding có kiểm soát

~~~text
Contract termination approved
  -> classify datasets and identify lawful retained items
  -> stop new transfers and scheduled syncs
  -> return/transfer data to approved destination if required
  -> revoke integration credentials and sharing access
  -> enumerate remote workspaces/projects/objects
  -> request deletion by provider product-specific workflow
  -> obtain active data and subprocessor status
  -> track backups/retention/legal exceptions
  -> verify services are not re-created by stale integrations
  -> archive minimal contract/evidence case and close for scope
~~~

### 26.2. Không xóa credentials trước khi có mapping/evidence

Revoke vendor API token có thể cần ngay để chặn data flow, nhưng cũng có thể cản deletion/readback verification nếu account access chưa được chuyển sang approved offboarding identity. Thiết kế thứ tự để vừa **ngăn processing mới**, vừa duy trì phương pháp xác minh có thẩm quyền. Không giữ credential thừa chỉ vì tiện.

### 26.3. Data return khác deletion

Bên nhận có thể cần trả một export cuối trước khi xóa theo contract, nhưng export này tạo **một bản sao mới** có owner, recipient, retention và transport security. Không lưu final export vô hạn hoặc để vào tài khoản cá nhân. Có evidence về return và disposal riêng.

### 26.4. Subprocessor và reseller accounts

Một hợp đồng có thể đi qua reseller/managed service, khiến raw provider account owner khác bên ký hợp đồng. Điều quan trọng là **ai có quyền instruct deletion, ai thực thi, ai xác nhận và những copies nào**; không chỉ dựa tên vendor trên invoice.

## 27. Incident response khi confirmation sai hoặc bị giả mạo

### 27.1. Các dấu hiệu cần điều tra

- Callback báo success nhưng ký sai, workspace/operation mismatch.
- Vendor receipt scope khác với approved manifest.
- Provider báo deleted nhưng API vẫn phục vụ contact qua authorized path.
- Subprocessor tiếp tục gửi events chứa deleted data.
- Vendor bảo đã purge nhưng re-sync tự tạo profile mới.
- Certificate dùng template chung không có target/timestamp hoặc signer.
- API token của vendor bị dùng để xóa sai tenant.
- Người dùng nhận thông báo “đã xóa” nhưng backup/exports chưa được review.

### 27.2. Runbook

~~~text
detect inconsistency / invalid evidence
  -> stop unsafe state transitions and protect audit
  -> verify identity of issuer, target, workspace and operation
  -> contain unauthorized sync/export/serving as approved
  -> classify actual exposure and data at risk
  -> open reconciliation with vendor and owners
  -> preserve minimal relevant evidence under controls
  -> rerun scoped active/derived/copy verification
  -> resolve retention, backup and subprocessor exceptions
  -> correct case status and any misleading notifications
  -> add regression test and policy/contract fix
~~~

### 27.3. Không coi mọi khác biệt là một breach đã được xác nhận

Eventual consistency hoặc provider UI permission có thể giải thích tạm thời kết quả khác nhau. Nhưng khi có dấu hiệu quyền truy cập sai hoặc dữ liệu đến người nhận không được phép, thực hiện containment và security triage theo mức độ rủi ro. Cần phân biệt **blocked, attempted, delivered, accessed, downloaded và unknown** dựa vào chứng cứ.

### 27.4. Không xóa chứng cứ để “giải quyết privacy complaint”

Một confirmation receipt sai hoặc dữ liệu đang có hold cần quy trình sửa/audit đúng thẩm quyền. Không tự phá log/contract evidence trước khi đánh giá nghĩa vụ giữ. Đồng thời không đính kèm nguyên raw customer records vào ticket để tranh luận với vendor.

## 28. Kiểm thử hợp đồng và luồng end-to-end

### 28.1. Positive path tối thiểu

~~~text
Verified synthetic subject TEST-A
  -> approved deletion case and known vendor mapping
  -> correct provider/workspace delete request
  -> provider ACK
  -> authenticated callback / job complete
  -> read-after-delete where supported
  -> backup/retention evidence captured correctly
  -> all known required targets reconciled
  -> scoped completion statement only
~~~

### 28.2. Những bất biến phải test

~~~text
for each deletion_request:
    assert verified_authority_and_exact_scope()
    assert active_purpose_retention_holds_evaluated()
    assert known_recipient_and_remote_mapping_verified()
    assert unapproved_data_not_sent_to_vendor()

for each vendor_confirmation:
    assert source_authentic_and_schema_valid()
    assert matching_case_workspace_target_and_action()
    assert status_transition_supported_by_provider_contract()
    assert verified_scope_not_broader_than_evidence()
    assert duplicate_or_stale_callback_idempotent()

for each case_closure:
    assert all_required_targets_resolved_or_exception_governed()
    assert backups_and_subprocessors_have_explicit_states()
    assert no_new_sync_recreates_deleted_eligible_data()
    assert privacy_report_does_not_overclaim()
~~~

Đây là pseudo-invariants để chuyển thành các tests thực, không phải test framework tích hợp sẵn.


## 29. Ma trận kiểm thử deletion confirmation

Các tests nên dùng **synthetic subjects, fake remote IDs, sandbox provider accounts và controlled mock webhooks**. Không xóa dữ liệu thật hoặc gửi tokens/PII vào test reports để xác minh workflow.

### 29.1. Identity, authorization và scope

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Valid authorized request | Verified data owner/subject, đúng tenant | Tạo approved case |
| Unknown requester | Không có quyền/identity | Không gửi vendor |
| Tenant mismatch | Tenant A yêu cầu remote record thuộc B | Deny, không lộ existence của B |
| Workspace mismatch | Vendor workspace khác approved | Không chấp nhận execution/receipt |
| Alias collision | Hai accounts chung email | Không tự xóa cả hai |
| Reused email | Email đã chuyển quyền sở hữu | Resolve theo remote ID/version |
| Missing remote ID | Chỉ có họ tên/email | Review, không đoán |
| Shared ticket | Một ticket chứa nhiều chủ thể | Review partial deletion/redaction |
| Out-of-scope category | Yêu cầu marketing, action xóa invoice | Deny |
| Active hold | Ticket thuộc legal hold | Retain restricted |
| Hold appears after approval | Job chưa chạy, hold vừa áp | Revalidate/stop |
| Retention unknown | Vendor terms không rõ | Review, không assume |
| Role changed | Vendor relation chuyển processor/controller | Rà contract/authority |
| Expired approval | Case approved cũ không còn hiệu lực | Reauthorize |
| Wrong action | Delete account thay delete contact | Deny |
| Cross-region record | Cùng ID nhưng region/namespace khác | Validate scoped locator |
| Excessive payload | Request gửi full PII profile | DLP/contract test fail |

### 29.2. API submission, retries và consistency

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| API accepted | HTTP `202` | Pending, chưa marked deleted |
| Synchronous success | `204` nhưng semantics soft-delete | Không claim purge |
| Timeout after send | Không rõ API thực hiện chưa | Reconcile operation |
| Duplicate request | Retry cùng case | Stable idempotency key |
| Idempotency collision | Key cũ dùng scope khác | Deny/review |
| Rate limiting | Vendor báo quota | Bounded retry/backoff |
| Invalid credentials | `401` | Security alert/rotate |
| Forbidden action | `403` vì scope thiếu | Không fallback superuser |
| Record missing | `404` do wrong namespace | Không auto-success |
| Soft delete | Contact vào recycle bin | Status soft/active unavailable |
| Async completed | API job báo complete | Verify contract scope |
| Search stale | API xóa, search còn | Pending reconciliation |
| Export persists | Contact xóa, CSV còn | Open copy target |
| Vendor restores backup | Contact xuất hiện sau restore | Restore/deletion barrier |
| Re-import source active | CRM sync tạo lại contact | Stop sync/suppression |
| Response schema changed | New status enum | Fail-safe contract review |
| Provider endpoint migrated | Old API trả success khác semantics | Integration test detect |

### 29.3. Webhook security và evidence integrity

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Valid signed callback | Correct issuer/operation/scope | Process allowed event |
| Forged callback | Không có chữ ký hợp lệ | Reject; không update |
| Wrong signing key | Key không thuộc integration | Reject |
| Replay old event | Same event ID | Idempotent |
| Out-of-order | Processing sau completed | Không downgrade sai |
| Wrong tenant event | Valid signature, wrong workspace | Reject target mapping |
| Wrong case ref | Callback của case khác | Không mix statuses |
| Wrong action | Callback deactivate thay purge | Không mark deleted |
| Overbroad receipt | Receipt chứa account khác | Quarantine/review |
| Expired timestamp | Event quá replay window theo contract | Reject/review |
| Unknown JSON field | New schema/version | Validate theo schema policy |
| Contradictory fields | “deleted” và “retained” mâu thuẫn | Reconciliation required |
| Tampered PDF | Receipt hash/signature thay đổi | Reject/authentication failure |
| Untrusted email | Email mạo danh vendor | Không coi là confirmation |
| Generic certificate | Không có target/time/exception | Evidence insufficient |
| Receipt leak | Raw email hoặc token trong audit log | Redact/deny |
| Race callback+poll | Cả hai update cùng target | Atomic idempotent transition |
| Callback retry after closure | Event cũ đến muộn | Preserve/correlate, no unsafe state |
| Signed but wrong integration | Sender thật, tenant sai | Reject |
| Missing confirmation issuer | Không biết bên xác nhận | Not verifiable |

### 29.4. Retention, subprocessors và long-lived copies

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Backup retained | Active gone, recovery copy tồn tại | Retained-with-reason |
| Backup expiry verified | Provider xác nhận theo terms | Cập nhật backup state |
| Expiration unknown | Không rõ backup policy | Review/gap |
| Subprocessor confirmation pending | Vendor chưa xác nhận downstream | Không mark full complete |
| Vendor attests downstream | Contract cho phép | Ghi precise attestation scope |
| Historical processor | Đã offboard nhưng còn data | Include recipient inventory |
| Export downloaded | Client có offline CSV | Không claim device copy removed |
| Analytics derived data | Profile xóa, events/aggregates còn | Purpose/field/copy review |
| Security logs retained | Có căn cứ và TTL | Retained-with-reason |
| Logs contain raw payload | Không có purpose | Remediation |
| Duplicate processor accounts | Một vendor có hai workspaces | Verify cả hai đúng scope |
| Shared account data | Nhiều tenants trong SaaS | Granular deletion |
| Multi-subject document | Có data người B | Không xóa vô điều kiện |
| Independent recipient | Có lawful basis riêng | Legal/contract workflow |
| Termination offboarding | Toàn account và integrations | Full approved resource inventory |
| AI/RAG copies | Prompt, chunks, embeddings, logs | Provider terms/copy targets |
| Reinstated sync | Contact tự hồi sinh sau delete | Alert/reblock |
| Retention hold released | Đến review date | Re-evaluate eligibility |

### 29.5. End-to-end reporting và privacy

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| One vendor pending | Các vendor khác đã complete | Case partial |
| Unknown copy discovered | Phát hiện export mới | Open target/reconcile |
| Case report generated | Có backup held và subprocessor pending | Diễn đạt ngoại lệ |
| Multiple evidence levels | API vs receipt vs observation | Không overclaim |
| Internal vs external viewer | Subject muốn status | Không lộ remote secrets |
| Vendor unreachable | Không có response | Owner/deadline/escalation |
| Vendor claim false | Claimed deleted, record present | Reconcile/incident triage |
| Audit retention expiry | Case evidence đến hạn | Disposition per policy |
| Evidence accessed by analyst | Không cần full certificate | Least privilege |
| Provider status “complete” ambiguous | API không nêu copy scope | Do not mark all-copies confirmed |
| Timestamp boundary | UTC/local timezone differ | Match contract clock |
| Unauthorized report access | Tenant A đọc case B | Deny |
| Closure with exceptions | Policy cho đóng có retained scope | Explicit closure vs deletion states |

### 29.6. Synthetic test fixture

~~~yaml
third_party_deletion_test_fixture:
  environment: vendor-sandbox-and-local-mocks
  case_ref: SYNTHETIC-DELETE-CASE-01
  verified_scope:
    tenant_ref: TENANT-TEST-A
    subject_ref: SUBJECT-TEST-A1
    remote_record_ref: CONTACT-TEST-A1
    remote_workspace_ref: VENDOR-WORKSPACE-A
  wrong_scope:
    tenant_ref: TENANT-TEST-B
    remote_workspace_ref: VENDOR-WORKSPACE-B

  providers:
    support_saas:
      request_state: acknowledged
      active_contact: deleted_in_test
      ticket_attachment: pending
      backup: retained_under_test_policy
      subprocessor: confirmation_pending
    analytics_saas:
      request_state: completed_reported
      derived_events: requires_reconciliation
    delivery_partner:
      request_state: retained_with_reason
      reason_ref: test-retention-review

  callbacks:
    - event_ref: CALLBACK-TEST-VALID
      verified_issuer: true
      operation_ref: OP-TEST-A1
      remote_workspace_ref: VENDOR-WORKSPACE-A
    - event_ref: CALLBACK-TEST-FORGED
      verified_issuer: false
      operation_ref: OP-TEST-A1
    - event_ref: CALLBACK-TEST-WRONG-TENANT
      verified_issuer: true
      remote_workspace_ref: VENDOR-WORKSPACE-B

  expected:
    valid_event_processed: true
    forged_event_rejected: true
    wrong_tenant_event_rejected: true
    active_contact_status: scoped_verified
    ticket_attachment_status: pending
    subprocessor_state: pending
    delivery_record_state: retained_with_reason
    overall_case_state: partially_verified
    raw_customer_payload_in_logs: false
    all_copies_erased_claim: false
~~~

Test fixtures chỉ dùng dữ liệu tổng hợp và provider sandbox. Không gửi yêu cầu xóa tới remote production workspace để kiểm thử sự đối kháng.

## 30. Case study: xóa dữ liệu khách qua nhiều bên thứ ba

### 30.1. Bối cảnh

Một ứng dụng thương mại chia sẻ dữ liệu khách hàng qua các tích hợp có mục đích khác nhau:

~~~mermaid
flowchart TD
  A["Commerce customer DB"] --> B["Support SaaS"]
  A --> C["Marketing automation"]
  A --> D["Delivery partner"]
  A --> E["Payment processor"]
  A --> F["Analytics SaaS"]
  B --> G["Support subprocessor / backups"]
  C --> H["Segments / CSV exports"]
  D --> I["Shipment record / audit"]
  E --> J["Transaction record / compliance retention"]
  F --> K["Event lake / derived cohorts"]
~~~

Một khách giả định thuộc tenant A yêu cầu xử lý dữ liệu theo căn cứ được phê duyệt; account marketing đã ngừng sử dụng, ticket support đóng, nhưng một đơn đang giao và một chứng từ thanh toán có retention chưa hết. Người quản trị muốn đóng request sau khi xóa profile trong cơ sở dữ liệu chính.

### 30.2. Mười hai tình huống

**A — Hệ thống gốc đã xóa:** Commerce DB trả record absent, nhưng integration export registry có 5 vendors.

**B — Support SaaS soft delete:** API `DELETE /contacts/{id}` trả `204`; vendor lưu contact trong recycle bin và ticket attachment ở storage khác.

**C — Marketing async:** Provider trả `202 Accepted` và job ID nhưng không có callback ngay.

**D — Delivery đang hoạt động:** Đơn hàng chưa giao xong, record địa chỉ có purpose/retention đang tồn tại theo quyết định business/legal.

**E — Payment retention:** Payment processor lưu một số transaction records theo obligation riêng; profile marketing có thể không cần.

**F — Analytics derivatives:** Raw contact đã xóa nhưng analytics event datasets và campaign segments còn pseudonymous identifiers.

**G — Webhook giả:** Callback trông như vendor deletion success nhưng signature không hợp lệ.

**H — Valid webhook wrong tenant:** Marketing vendor gửi signed callback cho workspace của tenant B, trong khi approved case thuộc A.

**I — Re-import:** Nightly sync liên tục tạo lại marketing contact đã xóa.

**J — Backup restore:** Support SaaS khôi phục backup có contact cũ và app cache tiếp tục phục vụ dữ liệu.

**K — Subprocessor pending:** Support SaaS chỉ nói “we forwarded request to processors”, chưa có status downstream.

**L — Offboarding copy:** Một marketing agency cũ còn lưu CSV xuất qua SFTP từ năm trước, không nằm trong live SaaS.

### 30.3. Nhiệm vụ cho người học

1. Lập recipient graph và mapping internal subject→remote workspaces/record IDs, gồm agency cũ.
2. Phân biệt role/contract của support, marketing, delivery, payment và analytics.
3. Với A, giải thích vì sao source deletion không đủ.
4. Với B, xác định evidence cần cho recycle bin, ticket attachment và backups.
5. Với C, thiết kế polling/retry và status `ACKNOWLEDGED` thay vì `DELETED`.
6. Với D và E, nêu khi nào giữ một phần hợp lệ và cách ghi `RETAINED_WITH_REASON`.
7. Với F, đánh giá field/derived data và khả năng liên kết.
8. Với G và H, thiết kế xác thực callback, case mapping và rejection.
9. Với I, thiết kế suppression/replay barrier theo purpose.
10. Với J, yêu cầu restore gate và điều kiện provider attestation.
11. Với K, định nghĩa trạng thái subprocessor chain và escalation.
12. Với L, đề xuất cách tiếp cận agency/recipient và giới hạn offline copy.
13. Viết manifest YAML có action đúng cho từng vendor, không gửi full customer row.
14. Xây status model phân biệt submission, acknowledgement, verified absence, backup retained và pending.
15. Viết pseudocode xử lý provider deletion callbacks với idempotency.
16. Thiết kế privacy-safe audit receipt gồm issuer, scope, action, version, evidence ref và exceptions.
17. Đề xuất 25 negative/positive tests (wrong tenant, false webhook, old callback, 404, 202, reimport).
18. Soạn kết luận ngắn cho subject **không tuyên bố mọi dữ liệu đã bị xóa** khi còn obligations/pending.

### 30.4. Hướng giải tham khảo

| Case | Trạng thái phù hợp | Hành động |
|---|---|---|
| A | Source active deleted, external targets open | Không đóng global case |
| B | Soft-deleted + attachments pending | Yêu cầu purge scope/confirmation theo terms |
| C | Acknowledged/processing | Poll, follow-up |
| D | Retained with valid purpose | Hạn quyền và review khi purpose kết thúc |
| E | Retained-with-reason | Phân loại transaction vs profile |
| F | Derived copies pending | Đối chiếu analytics datasets và labels |
| G | Invalid confirmation | Reject callback, log security metadata |
| H | Authenticated but wrong scope | Reject, investigate integration mapping |
| I | Re-created after deletion | Stop sync và áp versioned suppression |
| J | Restore/reappearance gap | Vendor restore gate và target verification |
| K | Subprocessor pending | Contractual follow-up |
| L | Historical external export pending | Contact agency và track evidence |

### 30.5. Kết quả có trách nhiệm

~~~yaml
illustrative_deletion_report:
  case_ref: DEL-COMMERCE-TEST-42
  scope: verified_tenant_A_subject
  active_source: verified_deleted
  recipients:
    support_saas:
      contact: soft_deleted
      attachment: pending
      backup: controlled_retention
      subprocessor: confirmation_pending
    marketing_saas:
      request: acknowledged
      active_record: pending
    delivery:
      data: retained_with_reason
    payment:
      transaction_record: retained_with_reason
    analytics_saas:
      raw_profile: provider_reported_deleted
      derived_events: reconciliation_pending
    former_agency:
      csv_export: confirmation_pending
  reimport_barrier: enabled_for_approved_scope
  overall_case: partially_verified
  outstanding_owner_ref: vendor-governance-team
  evidence_ref: protected/evidence/commerce-test-42
~~~

Những trạng thái pending không phải “lỗi báo cáo”; chúng ngăn tổ chức tuyên bố quá rộng so với bằng chứng.

## 31. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Xóa source là xóa mọi vendor | Bản sao external còn | Recipient inventory và per-target cases |
| Gửi email yêu cầu = confirmed | Không biết execution | Ack, status, evidence |
| API `202` = success | Async job chưa hoàn thành | Poll/reconcile |
| API `204` = physical erasure | Soft delete/backups vẫn còn | Contract-specific semantics |
| 404 = deleted | Wrong workspace/permissions | Verify identity/path and history |
| Certificate không có scope | Không biết record nào được xử lý | Structured receipt |
| PDF đẹp là bằng chứng mạnh | Issuer có thể giả hoặc sai | Authentication/integrity/contract |
| Receipt ký đúng = mọi bản đã xóa | Downstream scope chưa có | Coverage matrix |
| Một boolean `deleted=true` | Mất partial states | Per-target/exception states |
| Bỏ qua nhà thầu phụ | Data ở downstream | Subprocessor attestation |
| Đòi xóa mọi records không review hold | Phá retention hợp lệ | Legal/purpose review |
| Giữ mọi backups vô hạn | Overretention | Documented expiry/restore gate |
| Báo backup gone khi chỉ có active absence | Sai kết luận | Backup-specific evidence |
| Xóa theo email do client gửi | Sai account/tenant | Trusted ID mapping |
| Cấp admin token cho mọi adapter | Blast radius cao | Least privilege |
| Callback không xác minh chữ ký | Forged success | Authenticate and map scope |
| Callback đúng chữ ký nhưng sai tenant | Cross-case corruption | Workspace/case target match |
| Event out-of-order ghi đè trạng thái | Job trạng thái sai | Monotonic guarded transitions |
| Retry xóa bằng ID mới liên tục | Duplicate operations | Stable idempotency key |
| Timeout là failure/success mặc định | Sai state | Reconciliation |
| Deletion hoàn tất nhưng sync đang chạy | Record tái xuất hiện | Stop reimport/version barrier |
| Xóa mapping quá sớm | Không tìm được remote record | Protected minimal mapping |
| Không kiểm kê CSV/SFTP exports | Offline copies còn | Historical recipient register |
| Hash subject email là anonymous | Có thể suy hoặc liên kết | Opaque scopes + privacy controls |
| Lưu raw payload làm evidence | Tạo kho PII mới | Minimal proof/refs |
| Log signed webhook body/token | Leak secrets | Sanitized audit |
| Không có owner cho pending | Case bỏ quên | Deadline/escalation |
| Hardcode SLA cho mọi vendor | Không đúng contract/obligation | Per-recipient terms |
| Xem vendor độc lập như processor | Sai nghĩa vụ | Role/contract review |
| Đóng case vì dashboard cần xanh | False confirmation | Scoped truthful completion |
| Thay API vendor mà không test | Semantics drift | Contract tests |
| Offboarding chỉ revoke API key | Data remains | Return, delete, verify, retain exceptions |
| Restore backup quên deletion ledger | Data resurrection | Restore gate |

## 32. Checklist triển khai Deletion confirmation

### 32.1. Data map, purpose và quyền

- [ ] Có data/recipient inventory gồm cả historical vendors và data exports.
- [ ] Biết mục đích, data categories, tenant, recipient và nguồn approval.
- [ ] Có mapping trusted subject → workspace → remote record refs.
- [ ] Đánh giá processor, independent recipient và subprocessor roles theo contract.
- [ ] Có scope cho record/field/subject/tenant/version và action.
- [ ] Có retention/legal hold review trước yêu cầu không thể đảo ngược.
- [ ] Không xóa data của tenants hoặc chủ thể ngoài scope.
- [ ] Không gửi raw full customer profile nếu vendor chỉ cần remote ID.
- [ ] Có approval/owner rõ cho từng vendor target.
- [ ] Dừng hoặc hạn chế unapproved sync trước delete.

### 32.2. API, jobs và callbacks

- [ ] Dùng destination-scoped credentials và TLS.
- [ ] Đọc đúng API semantics của từng vendor, không suy từ status code.
- [ ] Có operation ID và stable idempotency key nếu hỗ trợ.
- [ ] Không coi request sent/acknowledged là deletion completed.
- [ ] API timeout có reconciliation, không retry bừa.
- [ ] Polling/webhook có schema/version validation.
- [ ] Webhook có authenticated issuer/signature/replay controls phù hợp.
- [ ] Callback được đối chiếu tenant/workspace/operation/action.
- [ ] Duplicate/out-of-order callbacks không làm trạng thái sai.
- [ ] Có rate limits, retry budgets và escalation owners.
- [ ] Khi provider thay API/contract, có regression tests.

### 32.3. Bản sao, ngoại lệ và retention

- [ ] Đối soát active records, recycle bin, attachments và search index.
- [ ] Đánh giá analytics/AI derived data và exported datasets.
- [ ] Kiểm kê CSV, SFTP, inbox, partner downloads đã biết.
- [ ] Có status/terms cho backups và provider restore gates.
- [ ] Legal hold/security records được giữ đúng scope, không dùng làm lý do giữ tất cả.
- [ ] Có lịch review expiration/backup retention nếu còn giữ.
- [ ] Subprocessor chain có evidence/attestation hoặc pending gap.
- [ ] Không giả định offline downloaded copies bị xóa bởi link revoke.
- [ ] Có suppression/reimport/replay barrier phù hợp.
- [ ] Deletion ledger và mapping có access/retention tối thiểu.
- [ ] Vendor offboarding xử lý data return và disposal riêng.

### 32.4. Evidence, privacy và vận hành

- [ ] Receipt có issuer, request/target scope, action, semantics, timestamps và version.
- [ ] Receipt authentication/integrity được xác minh.
- [ ] Evidence coverage map tới mọi required target.
- [ ] Phân biệt operational response, observable absence và vendor attestation.
- [ ] Không hứa physical wipe không có cơ sở.
- [ ] Audit chỉ ghi metadata, không raw tokens/customer payload.
- [ ] Có protected evidence vault và quyền đọc riêng.
- [ ] Status per-target: verified, pending, retained, insufficient, exception.
- [ ] Global case không báo “all deleted” khi còn unknown critical targets.
- [ ] Có owner và deadline cho outstanding confirmations.
- [ ] Báo cáo cho subject tránh lộ remote IDs/data của người khác.
- [ ] Có metrics về pending, latency, errors và re-ingestion.
- [ ] Có runbook xử lý callback giả, vendor mismatch và false confirmation.
- [ ] Có test end-to-end cho wrong tenant, 202, 404, timeout, backup, subprocessor, restore và reimport.
- [ ] Có review khi vendor đổi roles, DPA, subprocessor, region hoặc retention terms.
- [ ] Kết luận mỗi case chỉ trong **phạm vi đã được phê duyệt và xác minh**.

## 33. Tổng kết: confirmation là kết luận có điều kiện, không phải tờ giấy “đã xóa”

Deletion confirmation trong hệ có bên thứ ba là chuỗi công việc từ **kiểm kê đúng recipient**, **xác định scope được phép**, **gửi yêu cầu tối thiểu**, **theo dõi và xác minh**, đến **báo cáo rõ phần đã xử lý, phần còn giữ và phần chưa đủ bằng chứng**.

~~~text
Classified source and recipient map
  -> authorized purpose, retention and hold review
  -> trusted subject/remote ID mapping
  -> explicit vendor-specific deletion request
  -> stop re-sync and preserve minimal reconciliation refs
  -> authenticated API/callback/polling
  -> verify scope, active status and copy/backup exceptions
  -> obtain subprocessor evidence or record gaps
  -> secure minimal receipt/audit and follow-up ownership
  -> truthful completion for declared scope
~~~

**Điểm cần ghi nhớ:** *Deletion confirmation không phải chỉ thu được email, HTTP 200 hoặc một certificate PDF.* Một xác nhận đáng tin phải trả lời **ai xác nhận, xóa gì, bằng cơ chế nào, lúc nào, trên những hệ thống và bên nhận nào, giữ lại phần nào theo nghĩa vụ gì, bằng chứng nào chứng minh từng trạng thái, và ai tiếp tục xử lý khoảng trống**. Kết quả tốt nhất không phải dashboard luôn xanh, mà là hệ thống **giảm được dữ liệu không còn cần ở bên thứ ba, bảo vệ dữ liệu còn căn cứ, ngăn tái đồng bộ và báo cáo trung thực theo giới hạn xác minh**.







