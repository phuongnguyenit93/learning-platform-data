# Vendor audit – Kiểm toán nhà cung cấp theo dữ liệu, quyền và bằng chứng thực tế

**Vendor audit** trong quản trị bảo vệ dữ liệu là hoạt động đánh giá có phạm vi, bằng chứng và kết luận đối với một **nhà cung cấp, đối tác, nhà thầu, nền tảng SaaS, cloud provider, đơn vị xử lý dữ liệu phụ hoặc công cụ tích hợp** đang hoặc sẽ **nhận, lưu, truy cập, xử lý, truyền tiếp, sao lưu hay xóa dữ liệu** thay mặt hoặc cùng với một tổ chức. Khác với việc hỏi “vendor có chứng chỉ bảo mật không?”, audit phải xác định **dữ liệu gì đi qua vendor, tại sao cần, ai và hệ thống nào có thể đọc, quyền hạn và mục đích thực tế, những bản sao nào tồn tại, rủi ro tồn dư nào được chấp nhận và làm thế nào kiểm chứng các cam kết**.

Ví dụ, doanh nghiệp thuê một SaaS để hỗ trợ chăm sóc khách hàng. SaaS chỉ cần ticketRef, trạng thái, nội dung đã được duyệt và contact relay phục vụ xử lý ticket. Nếu connector mặc định đồng bộ toàn CustomerProfile, notes, location, payment metadata và document links, một bảng questionnaire “đã mã hóa dữ liệu at rest” không chứng minh rằng việc chia sẻ là **tối thiểu, đúng mục đích** hoặc rằng bản sao trong export, log, AI feature và backup được xử lý đúng vòng đời.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Third-party**, bài **Vendor audit** gắn trực tiếp với **data inventory, classification và labeling, mục đích và phạm vi chia sẻ, masking/tokenization, hạn chế thu thập và quyền truy cập, retention, deletion, backup/copies, logs, dữ liệu test và việc chuyển dữ liệu cho subprocessors**. Người học cần chuyển từ “vendor tự tuyên bố” sang **auditable data-flow controls** và có khả năng đưa ra quyết định **APPROVE / APPROVE_WITH_CONDITIONS / RESTRICT / REJECT / SUSPEND** theo bối cảnh.

> **Nguyên tắc trung tâm:** đánh giá vendor dựa trên **luồng dữ liệu thực, mục đích và người nhận cụ thể, quyền có hiệu lực và bằng chứng có thể kiểm tra**. Chứng chỉ, hợp đồng và câu trả lời khảo sát là **các lớp bằng chứng khác nhau**; không lớp nào một mình chứng minh rằng dữ liệu đang được tối thiểu, không có shadow copies hay đã bị xóa hoàn toàn. Khi không đủ bằng chứng, ghi rõ **UNKNOWN, NOT_VERIFIED, PARTIAL_COVERAGE hoặc EXCEPTION**, không tự nâng thành PASS.

## 1. Vendor audit là gì và không phải là gì?

Một cuộc kiểm toán vendor trả lời: **“Quan hệ xử lý dữ liệu này có phù hợp và đang vận hành đúng phạm vi được phép không?”**. Nó có thể thực hiện ở nhiều thời điểm: trước khi ký hợp đồng, trước một integration, định kỳ theo rủi ro, sau thay đổi material và khi kết thúc hợp tác.

| Hoạt động | Trả lời chính | Không tự chứng minh |
| --- | --- | --- |
| **Vendor selection / procurement** | Có nên mua dịch vụ này? | Mọi tính năng và luồng data đã được kiểm soát. |
| **Security due diligence** | Vendor tuyên bố/có bằng chứng về controls nào? | Chính connector của tổ chức dùng đúng quyền/field. |
| **Privacy / data-sharing assessment** | Dữ liệu nào, purpose, roles, recipient, onward sharing? | Implementation đang chạy đúng những ràng buộc đó. |
| **Contract / DPA review** | Trách nhiệm, thông báo, assistance, subprocessors và disposition được thống nhất ra sao? | Vendor đã thực hiện mọi cam kết tại thời điểm audit. |
| **Technical integration audit** | OAuth scopes, payloads, ACL, data region, logs và exports thực thế nào? | Vendor internal storage/processes không còn copy khác. |
| **Evidence review** | Báo cáo/attestation/test/log/cấu hình hỗ trợ claim nào? | Mọi hệ thống/period/region/feature đều nằm trong scope. |
| **Continuous monitoring** | Có drift, incident, new subprocessor, retention exception? | Không có thay đổi bên ngoài những nguồn quan sát. |
| **Exit / offboarding audit** | Access revoke, data return, deletion/copy handling và evidence? | Bản sao của bên thứ ba đã vật lý biến mất nếu không có proof tương ứng. |

### Audit không có nghĩa truy cập trái phép

Kiểm toán không cho phép tự scan hệ thống vendor, cố bypass login, truy cập data của tenant khác hoặc lấy bảng log của vendor không được cấp phép. Mỗi kiểm chứng kỹ thuật cần **scope, môi trường thử, dữ liệu synthetic, người chịu trách nhiệm và quyền được chấp thuận**. Với hệ thống vendor không thể tự kiểm tra, dùng bằng chứng phù hợp và ghi hạn chế thay vì tự khẳng định đã verify nội bộ.

### Bản chất “đúng vendor” nhưng “sai data sharing”

Một nhà cung cấp có quy trình an ninh trưởng thành vẫn có thể nhận quá nhiều trường dữ liệu vì connector tích hợp sai. **Audit supplier controls và audit integration-specific data flow là hai lớp bắt buộc kết hợp**, không thay thế nhau.

## 2. Vì sao Vendor audit đặc biệt quan trọng trong data minimization?

Khi dữ liệu ra khỏi boundary trực tiếp, tổ chức có thể mất bớt khả năng quan sát và điều khiển **bản sao, thời hạn lưu, quyền nội bộ vendor, các bên xử lý tiếp và quá trình phục hồi từ backup**. Một lần chia sẻ thừa có thể tạo nhiều downstream copies ngay cả khi API nguồn sau đó đã sửa.

| Rủi ro | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Over-sharing** | Full Customer object thay vì ticket summary | Vendor nhận PII không cần. |
| **Over-broad access** | OAuth token đọc mọi contact/list | Blast radius cao, dễ sai mục đích. |
| **Shadow processing** | Tính năng AI analysis bật theo mặc định | Dữ liệu chảy qua workflow/subprocessor mới. |
| **Untracked copies** | Logs, export CSV, cache, backups, DLQ | Không biết xóa/sửa ở đâu. |
| **Onward transfer** | Vendor thuê thêm support/analytics providers | Recipient mới nhận dữ liệu mà chưa review. |
| **Region drift** | Backup/telemetry/remote support ở region khác | Mâu thuẫn data-location restriction. |
| **Tenant isolation failure** | Vendor workspace chia sẻ nhầm ticket | Lộ dữ liệu chéo khách hàng. |
| **Weak deletion proof** | Vendor chỉ trả “we deleted it” | Không biết production/derived/backup scope. |
| **Excessive retention** | Data còn vì trial/debugging/default analytics | Tiếp tục xử lý sau khi mục đích kết thúc. |
| **Opaque incident reporting** | Không biết category/tenants/time affected | Khó đánh giá và phản ứng đúng phạm vi. |

### Phân loại nguồn không biến mất tại vendor

Nếu nguồn là CONFIDENTIAL, một file CSV upload sang vendor vẫn chứa dữ liệu ấy. **Mã hóa trong transit hoặc lưu ở nhà cung cấp có chứng chỉ** không tự hạ nhãn dữ liệu. Một output đã giảm field/aggregate có thể đánh giá riêng, nhưng **bản gốc, mapping, logs và backup** phải giữ classification phù hợp.

## 3. Những loại vendor và quan hệ dữ liệu cần audit

Vendor có thể đóng nhiều vai trò và khả năng xử lý dữ liệu không đồng nhất:

| Loại | Luồng dữ liệu minh họa | Điểm cần audit |
| --- | --- | --- |
| **Cloud infrastructure** | VM, object storage, managed DB, backup | IAM, region, encryption/key, snapshots, logging, support access. |
| **SaaS business platform** | CRM, ticketing, HR, marketing | Data fields, workspaces, sharing, exports, feature flags, retention. |
| **Payment service** | Payment instrument/token, transaction status | Token boundaries, PCI-related scope khi áp dụng, logs, refunds, data retention. |
| **Messaging provider** | Email/SMS/push recipient và content | Template minimization, test mode, delivery logs, downstream routes. |
| **Analytics/observability** | Events, traces, errors, IP/device IDs | Raw payload capture, identifier labels, region, replay, vendor SDK defaults. |
| **AI/ML provider** | Prompts, attachments, tool results, embeddings | Model access, storage/training controls, retention, tools, subprocessing. |
| **Data enrichment provider** | Hashes, contact records, scores | Linkability, secondary use, matching, lawful scope và deletion. |
| **BPO/support contractor** | Staff remote access to tickets/docs | Human access, scope, audit, exports, devices, offboarding. |
| **Security scanning service** | Source, secrets, artifacts, DLP findings | Scanner trở thành recipient của dữ liệu/credentials. |
| **Backup/DR vendor** | Full DB snapshots, replicas, WAL | Restore-point classification, key scope, deletion, ransomware recovery. |

### Vendor khác subprocessor

Một vendor mà doanh nghiệp ký hợp đồng có thể thuê những bên khác để thực hiện một phần xử lý. **Subprocessor** không phải mọi đối tác của vendor theo nghĩa chung; vai trò, hợp đồng và dữ liệu thực cần xác định theo quan hệ và quy định áp dụng. Audit phải có **danh sách onward recipients có liên quan đến data flow cụ thể**, không chỉ sơ đồ tổ chức chung.

### Không đánh đồng processor/controller trong mọi trường hợp

Trách nhiệm pháp lý phụ thuộc **ai quyết định mục đích/phương tiện xử lý, thỏa thuận và pháp luật áp dụng**; vendor có thể xử lý theo chỉ dẫn cho một use case nhưng có vai trò khác đối với dữ liệu riêng của họ. Bài học đưa ra **khung audit kỹ thuật và governance**, không khẳng định một mô hình trách nhiệm pháp lý áp dụng cho mọi khu vực.

## 4. Audit unit: một quan hệ vendor không phải một nhãn PASS chung

Đơn vị kiểm toán hữu ích nên là **vendor + service/feature + integration/tenant/workspace + data category + purpose + recipient + region + thời điểm/contract version**.

~~~text
vendorAuditScope = {
  vendorRef: "support-saas-vendor",
  serviceRef: "ticketing-workspace",
  integrationRef: "crm-support-sync@3",
  tenantScopeRef: "commerce-production",
  purposeRefs: ["CUSTOMER_SUPPORT"],
  sourceDatasetRefs: ["support_ticket", "customer_contact_projection"],
  dataCategoryRefs: ["CONTACT", "SUPPORT_FREE_TEXT"],
  recipientRefs: ["support-saas-tenant", "approved-subprocessors"],
  regionRestrictionRef: "approved-data-region-policy",
  auditPeriodRef: "2026-q4",
  decisionRef: "vendor-audit-opaque-45"
}
~~~

Một báo cáo vendor của năm trước có thể chỉ áp cho **dịch vụ lưu trữ**, không gồm tính năng AI mới bật sau đó. Không tái sử dụng PASS trên toàn vendor cho mọi feature, region hoặc recipient.

### Cần version hóa

- **Data contract version**: field/path nào được phép sync.
- **Integration config version**: OAuth scopes, workspace, API endpoint, feature flag.
- **Vendor service/version**: những controls/regions/features nào có trong scope.
- **Policy/risk version**: label taxonomy, data purpose và handling restrictions.
- **Evidence period**: chứng cứ kiểm tra thời điểm nào, có còn hiệu lực cho scope hiện tại?

## 5. Data classification là đầu vào trọng yếu

Vendor audit không thể quyết định chia sẻ nếu chưa biết **dữ liệu là gì và nhạy cảm ra sao**. Cần nối label với business meaning, khả năng liên kết, owner, mục đích, record class, retention và quyền sử dụng.

| Data category | Ví dụ | Câu hỏi kiểm toán |
| --- | --- | --- |
| **CONTACT** | email, phone, support relay | Vendor có thực cần raw contact không? Có relay/token thay thế? |
| **IDENTITY** | document number, document image/ref | Ai được đọc/download, có copy/thumbnail không? |
| **LOCATION** | full shipping address, GPS | Chỉ cần region hay full precise location? |
| **PAYMENT** | payment instrument ref, billing details | Có token scope đúng? Không log PAN/secret ngoài xử lý được duyệt? |
| **AUTH_SECRET** | API key, OAuth token, session | Credential có dùng đúng scope, vault, rotation và không vào logs? |
| **SUPPORT_FREE_TEXT** | tickets, chat transcripts | PII/secrets trong notes, attachments, AI indexing? |
| **INFERRED_PROFILE** | fraud score, predictive segment | Recipient có purpose rõ và được phép nhận inference? |
| **LINKABLE_IDENTIFIER** | customerRef, deviceId, hashed email | Có thể join ngược ra cá nhân với vendor data? |
| **OPERATIONAL** | orderStatus, retryCount | Có cần linked person/tenant ID không? |
| **DERIVED_DATA** | aggregate report, embeddings | Có risk reidentification/membership/secondary use? |

### Nhãn mức độ không thay chính sách chi tiết

Giả sử organization dùng PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED. Một record RESTRICTED có thể yêu cầu stricter access, nhưng **không suy region hoặc retention từ nhãn** nếu không có policy riêng. Hai datasets cùng nhãn CONFIDENTIAL có thể khác nhau về **mục đích, legal hold, onward transfer và thời hạn**.

### Một field link có thể có sức mạnh như nội dung

documentRef, presigned URL hoặc signed download token có thể cho phép vendor truy xuất nội dung nhạy cảm. Không gọi chúng “metadata vô hại” nếu là **capability hoặc lookup key**. Cần audit cả **dereference API/permissions, expiry và logs**.

## 6. Trách nhiệm, owner và mô hình RACI của Vendor audit

Vendor audit cần rõ **ai quyết định nghiệp vụ, ai cung cấp chứng cứ, ai xác minh kỹ thuật, ai chấp nhận rủi ro tồn dư và ai theo dõi điều kiện sau phê duyệt**.

| Vai trò | Trách nhiệm minh họa |
| --- | --- |
| **Business sponsor** | Lý do cần vendor, tiêu chí thành công, purpose/necessity và ngân sách. |
| **Data owner** | Phân loại nguồn, mức field tối thiểu, recipients, retention/record classes. |
| **Privacy/legal** | DPA/terms, role mapping, transfer restrictions/requirements áp dụng và quyền của subject. |
| **Security/vendor risk** | Threat model, control mapping, evidence quality, finding và risk treatment. |
| **Integration owner/engineering** | API field projection, OAuth scopes, feature flags, logging, tests và rollback. |
| **Identity/IAM owner** | Principal, least privilege, tenant scoping, admin/vendor support access. |
| **Procurement/contract manager** | Thỏa thuận, subcontracting, audit rights, exit và commercial dependencies. |
| **Compliance/internal audit** | Kiểm tra độc lập theo charter, traceability và closure evidence khi áp dụng. |
| **Vendor control owner** | Chứng cứ/cấu hình/nhân sự/training/retention và incident response. |
| **Risk acceptor có thẩm quyền** | Chấp thuận tồn dư có thời hạn, giới hạn và điều kiện theo governance. |

### Separation of duties

Một integration developer không nên có quyền **tự hạ sensitivity của payload rồi tự ký audit PASS** cho chính connector đó. Không phải mọi quyết định cần hội đồng lớn, nhưng **rủi ro cao, ngoại lệ lâu dài hoặc phát dữ liệu raw RESTRICTED** cần cơ chế owner/reviewer độc lập phù hợp tổ chức.

## 7. Bản đồ luồng dữ liệu và copy lineage

Trước khi đánh giá controls, vẽ **source → transform/projection → egress → vendor ingress/storage → internal tools/subprocessors → outputs/copies → deletion/return**.

~~~mermaid
flowchart TD
    SRC["Classified SoR: customer/ticket/order"] --> N["Purpose + field necessity decision"]
    N --> PROJ["Narrow projection / masking / relay"]
    PROJ --> API["Connector, OAuth scope, egress gateway"]
    API --> V["Vendor ingestion + tenant/workspace"]
    V --> DB["Vendor primary store and indexes"]
    V --> LOG["Vendor logs, traces, DLQ, support tools"]
    DB --> AI["Optional AI/analytics processing"]
    DB --> EXP["Vendor export, webhook or downstream SaaS"]
    DB --> BK["Backup, replica, archive"]
    AI --> SUB["Approved AI or analytics subprocessor"]
    LOG --> LIFE["Retention + access + disposition evidence"]
    EXP --> LIFE
    BK --> LIFE
    SUB --> LIFE
    R["Data inventory, labels, contract/recipient registry"] --> N
    R --> LIFE
    LIFE --> OFF["Exit, return, revoke, delete/reconcile"]
~~~

### Đừng để “Vendor SaaS” là một hộp đen duy nhất

Một hệ thống có thể xử lý dữ liệu ở **search index, knowledge base, ticket attachments, customer portal, AI summaries, audit logs, cold storage, export tools và backup**. Nếu vendor chưa cung cấp sơ đồ/capability, ghi phần thiếu là **EVIDENCE_GAP** và hạn chế data fields/features trong lúc chờ.

### Mapping nguồn và bản dẫn xuất

| Source | Recipient/use case | Derived/copies cần kiểm |
| --- | --- | --- |
| customer.contactEmail | Support SaaS – liên hệ chủ động nếu được duyệt | Search index, notification logs, agent export, CRM sync. |
| support.message | Support SaaS – giải quyết ticket | AI summary, attachment preview, audit/history, analytics vendor. |
| order.status | Merchant webhook – trạng thái | Retry, dead-letter queue, broker replay, vendor logs. |
| paymentRef | Payment processor – fulfillment | Ledger, settlement reports, chargeback/support. |
| identityDocRef | Verification provider | Media previews, OCR text, human review, backup và result callbacks. |

### Copy lineage không cần lưu dữ liệu thật

Data map nên ghi **opaque datasetRef/fieldRef/copyRef, category, version, owner, policy, region và lifecycle state**; không biến công cụ kiểm kê thành kho chứa toàn customer emails hoặc raw payload.

## 8. Xác định field necessity trước khi gửi questionnaire

Một audit hiệu quả bắt đầu bằng câu hỏi **“Tại sao vendor cần field này?”**, không phải “vendor có chống lộ field này tốt không?”.

| Field ứng viên | CRM support use case | Quyết định thử nghiệm |
| --- | --- | --- |
| ticketRef | Liên kết ticket | Giữ opaque reference. |
| status, priority | Phân luồng/tác vụ | Có khi cần, theo contract. |
| contactEmail | Liên hệ khách | Ưu tiên relay hoặc scoped contact khi thực sự cần. |
| deliveryAddress | Không cần xử lý ticket trạng thái chung | Omit; riêng carrier workflow phải review khác. |
| paymentToken | Không phục vụ support | Prohibit. |
| identityDocumentRef | Không phục vụ ticket thường | Prohibit, case-scoped exception nếu có. |
| freeTextTicket | Có thể cần, nhưng chứa thông tin không định trước | Field classification, redaction/permissions/retention. |
| internalFraudRiskScore | Không thuộc support thông thường | Không export. |
| tenantRef/customerRef | Phục vụ lookup/isolation | Dùng opaque scoped refs, không làm auth proof. |

**Không nên đi từ “vendor có khả năng lưu dữ liệu nhạy cảm” đến “có thể gửi dữ liệu nhạy cảm”.** Nếu chưa có approved purpose/necessary field list, hoãn connection hoặc chỉ sử dụng synthetic/minimal data để thử nghiệm.

## 9. Audit khác audit vendor chung: scope theo data actions

Cùng một principal/recipient có thể được cấp quyền **READ_STATUS** nhưng không được **EXPORT_CONTACT_LIST, REPROCESS_ALL_TICKETS hoặc RUN_AI_SUMMARY_ON_RAW_DOCS**.

| Action | Rủi ro đặc biệt | Điều cần xác minh |
| --- | --- | --- |
| **INGEST** | Thu quá nhiều trường hoặc toàn bản ghi | Payload schema allowlist và source projection. |
| **READ/SEARCH** | Vendor agents có thể đọc raw PII | Role, tenant/record scope, field masking. |
| **EDIT/CORRECT** | Vendor giữ bản sai hoặc overwrites source | SoR/correction sync và event order. |
| **EXPORT** | Bulk download ngoài mục đích | Approval/volume/recipient và logs. |
| **SYNC** | Tự động copy toàn dataset theo lịch | Incremental projection, filters, scope changes. |
| **SHARE/INVITE** | External collaboration/workspace access | Guest permissions và link expiry. |
| **AI_PROCESS** | Prompt/chunk đến model/subprocessor | Opt-in/feature controls, labels và telemetry. |
| **BACKUP/RESTORE** | Historical sensitive data tồn tại lại | Retention, restore isolation/current decisions. |
| **DELETE/RETURN** | Copies không được quản lý | Per-copy state, holds, proof và vendor constraints. |

### Một service account không có “quyền mục đích” mặc định

OAuth token có scope API đúng kỹ thuật vẫn có thể cho phép **đọc fields/records không cần** cho workflow đã duyệt. Audit phải kiểm **actual fields, row filters, recipient permissions và effective access**, không dừng ở scope name có chữ read.

## 10. Vòng đời kiểm toán: trước hợp đồng, triển khai, vận hành, thay đổi, thoát

**Vendor audit không phải checklist làm một lần vào lúc mua dịch vụ.** Cần những điểm kiểm soát có thời điểm rõ:

| Giai đoạn | Câu hỏi | Đầu ra mong đợi |
| --- | --- | --- |
| **Discovery/shortlist** | Vendor cần dữ liệu nào; có thể thay bằng công cụ ít dữ liệu hơn? | Inventory, necessity matrix, preliminary risk tier. |
| **Due diligence** | Có controls, roles, subprocessors và evidence gì? | Evidence register, gaps, findings/conditions. |
| **Contract approval** | Scope, onward sharing, retention, incident/exit terms có rõ? | Approved terms/attachments, owner decision. |
| **Technical onboarding** | Configuration và payload có đúng approved scope? | Scoped credentials, synthetic tests, egress field checks. |
| **Go-live gate** | Đã kiểm chứng critical controls/contract version chưa? | APPROVE/CONDITIONAL/RESTRICT/REJECT decision. |
| **Operate/monitor** | Tăng fields, quyền, feature, recipient hay region? | Drift alerts, periodic evidence refresh, issue tracking. |
| **Material change** | New AI feature, acquisition, subprocessor, incident, new category? | Event-triggered reassessment với changed scope. |
| **Offboarding** | Thu hồi quyền, return data, xử lý copies và holds? | Exit checklist, disposal evidence, unresolved scope. |

### Gắn việc chuyển trạng thái với điều kiện

Ví dụ, **APPROVED_FOR_SANDBOX** không cho phép production data tự chạy qua connector. **APPROVED_WITH_CONDITIONS** chỉ hợp lệ khi điều kiện được gắn với action cụ thể và được enforce; không phải một nhãn “xanh” chung. Một vendor có thể **được duyệt cho order-status events nhưng bị RESTRICT đối với contact exports**.

## 11. Risk tiering: phân nhóm theo exposure và năng lực kiểm soát

Mức độ kiểm toán nên phụ thuộc **mức nhạy cảm của dữ liệu, khả năng truy cập, lượng dữ liệu, độc quyền/thiết yếu, onward transfers và mức thiếu chứng cứ**, không chỉ chi phí hợp đồng hoặc danh tiếng vendor.

### Các chiều risk

| Chiều | Câu hỏi |
| --- | --- |
| **Data sensitivity** | Có RESTRICTED identity, auth secrets, sensitive free text hay derived inference không? |
| **Population/volume** | Bao nhiêu subjects/tenants/records; có thể bulk export không? |
| **Privilege/action** | Vendor chỉ nhận event trạng thái, hay có read/write/admin/export rights? |
| **Purpose/secondary use** | Phục vụ một flow hay có reuse cho analytics/model training? |
| **Data exposure duration** | Dữ liệu ephemeral hay có backup, long retention và restores? |
| **Recipient/subprocessors** | Có nhiều nhân viên, guest access, downstream vendors không? |
| **Residency/transfer** | Region và access từ xa có phù hợp restriction không? |
| **Isolation and reversibility** | Tenant boundaries, masking, pseudonymization, keys có hiệu lực? |
| **Criticality/availability** | Sự cố vendor có chặn nghiệp vụ hoặc deletion/restore không? |
| **Evidence confidence** | Evidence có kiểm chứng, đúng scope, mới và đủ coverage? |

### Tầng đánh giá minh họa

| Tier | Quan hệ điển hình | Audit effort |
| --- | --- | --- |
| **LOW** | Status webhook không có PII, recipient scoped và TTL ngắn | Baseline security/privacy + payload proof. |
| **MODERATE** | SaaS nhận contact theo purpose hẹp | Questionnaire, config/field tests, retention/subprocessors evidence. |
| **HIGH** | SaaS lưu free-text ticket, attachments và nhiều agents | Deep scope review, controls tests, subprocessors/backup/incident/exit evidence. |
| **CRITICAL** | Vendor xử lý raw identity/secret hoặc bulk customer data, có critical access | Governance/independent review, deeper assurance, strict go-live and continuous controls. |

**Tên tier chỉ là ví dụ; không mặc định áp một công thức điểm hoặc một chu kỳ kiểm toán cho mọi ngành.** Một quan hệ LOW có **known leak** vẫn cần xử lý incident; HIGH không nhất thiết bị reject nếu controls/risks phù hợp và được duyệt.

### Risk exposure không được tính bằng “có chứng chỉ = trừ mọi điểm”

Một báo cáo audit độc lập có thể nâng độ tin cậy về một số controls, nhưng nếu connector gửi **full identity records sai mục đích**, evidence vendor không làm biến mất over-sharing. **Risk treatment có thể cần giảm dữ liệu thay vì chỉ tăng controls.**

## 12. Mô hình inherent risk, control effectiveness và residual risk

**Inherent risk** là rủi ro của data flow khi chưa xét các controls giảm thiểu cụ thể. **Control effectiveness** đánh giá hiệu quả kiểm soát thực tế; **residual risk** là phần còn lại sau khi kiểm chứng chúng.

~~~text
Data-flow inherent risk:
  sensitive category + volume + allowed actions + recipient/copy spread

Controls and evidence:
  field projection + tenant isolation + scoped identity + encryption
  + data use/retention + subprocessor restrictions + monitoring

Residual risk assessment:
  risk after applying only controls with evidence for the current scope

Decision:
  APPROVE | APPROVE_WITH_CONDITIONS | RESTRICT | REJECT | SUSPEND
~~~

### Đừng đánh đồng điểm số với quyết định pháp lý

Một ma trận likelihood × impact có thể giúp xếp ưu tiên nhưng **không xác nhận việc chia sẻ là hợp lệ**. Nếu purpose không được phép hoặc không có căn cứ xử lý cần thiết, **không lấy điểm rủi ro thấp để tự mở data flow**. Tương tự, một critical control “bắt buộc” có thể là **go/no-go**, không cho bù bằng nhiều control phụ.

### Ví dụ finding

Audit phát hiện vendor hỗ trợ IP allowlisting, TLS và encryption-at-rest; nhưng OAuth connector đang có **read-all-contacts** và vendor AI add-on dùng transcript ngoài approved purpose. Kết luận hợp lý có thể là **SUSPEND việc sync free text hoặc RESTRICT xuống ticket metadata**, trong khi khắc phục scopes và xác nhận feature/recipient. Không cần chấm “vendor hoàn toàn thất bại” cho mọi use case.

## 13. Evidence taxonomy: assertion, configuration, observation, independent report

Không phải bằng chứng nào cũng chứng minh cùng điều. Cần ghi **claim, source, timeframe, scope, trust level, validity và limitations**.

| Evidence type | Ví dụ | Chứng minh tốt điều gì | Hạn chế |
| --- | --- | --- | --- |
| **Self-attestation** | Vendor questionnaire/letter | Tuyên bố chính thức, owner và cam kết | Có thể thiếu chi tiết hoặc chưa kiểm chứng. |
| **Contractual commitment** | DPA, data schedule, SOW | Nghĩa vụ và quyền theo thỏa thuận | Không chứng minh triển khai runtime. |
| **Independent assurance** | SOC report, ISO audit/certification | Controls trong scope/period được đánh giá | Có ngoại lệ, carve-outs, CUECs và scope limits. |
| **Configuration evidence** | Screenshot/API settings export | Một cấu hình tại thời điểm chụp | Có thể đổi; không tự chứng minh runtime. |
| **Technical test** | Synthetic tenant/field export test | Hiệu lực ở paths/roles đã thử | Không kiểm vendor backups/internal workflow. |
| **Access/flow logs** | Connector events, delivery metadata | Hành động/thời điểm/recipient quan sát được | Thiếu log không đồng nghĩa chưa từng có access. |
| **Data inventory/lineage** | Vendor architecture and copy map | Declared processing locations/flows | Có thể stale hoặc thiếu shadow copies. |
| **Deletion evidence** | Job result, provider letter, storage lifecycle report | Một bước disposition theo scope | Không mặc định chứng minh mọi backup vật lý bị xóa. |
| **Incident/postmortem** | Timeline, affected categories, remediation | Khả năng phản ứng và cải tiến | Có thể thiếu visibility hoặc chưa đóng findings. |

### Evidence grading theo coverage

Có thể ghi **OBSERVED, INDEPENDENTLY_ASSESSED, VENDOR_ATTESTED, CONFIGURED_NOT_TESTED, NOT_VERIFIED, UNSUPPORTED** theo từng claim. Một claim được vendor attested không nên được trình bày như kỹ sư đã kiểm tra trực tiếp bên trong vendor.

### Đúng scope quan trọng hơn file PDF dài

Báo cáo bảo đảm của cloud provider cho vùng data center không tự bao gồm **application SaaS, khách hàng misconfiguration, AI feature, contractor access hoặc connector của doanh nghiệp**. Audit cần map từng claim tới **service, environment, control owner, period và data assets**.

## 14. Cách đọc SOC/ISO và third-party assurance report

Những tài liệu như **SOC 2 reports, ISO 27001 certification/audit statements và penetration-test summaries** có thể hỗ trợ đánh giá, nhưng cần đọc **scope, trust-service/control criteria, observation period, exceptions, subservice organizations và customer responsibilities**.

### Những câu hỏi kiểm chứng

1. Tài liệu có bao gồm **đúng pháp nhân/vendor, sản phẩm, dịch vụ, region và feature** được dùng không?
2. Kỳ đánh giá kết thúc khi nào? Có **bridge letter/changes** hoặc audit mới không?
3. Có **qualified opinion, exceptions, deviations hoặc management responses** cần treatment không?
4. Subservice organization nào được **carve out** hay included theo cách nào?
5. Có **Complementary User Entity Controls** hoặc cấu hình khách hàng phải thực hiện?
6. Evidence đề cập đến **privacy, retention, encryption, logical access** hay chỉ một nhóm controls?
7. Có chứng minh **xóa từng customer record**, hạn payload hoặc tenant isolation với connector cụ thể không?
8. Ai được phép đọc/tải báo cáo? Có NDA hoặc giới hạn phân phối làm audit evidence store cần phân quyền không?

### Không khẳng định “có ISO = đáp ứng mọi quyền riêng tư”

Chứng chỉ và báo cáo có thể phản ánh **hệ thống quản lý hoặc controls trong một scope xác định**; chúng **không tự xác nhận legal basis, minimization cho từng field, hay vendor chưa có access ngoài purpose**. Tương tự, một pentest summary không thay review DPA/retention/offboarding.

### Evidence freshness

Đặt **reviewDueAt hoặc reviewTrigger** theo tier và thay đổi thực tế. Một báo cáo còn trong kỳ hiệu lực hình thức nhưng vendor vừa bật subprocessor/AI feature mới vẫn cần **impact review**; không chờ kỳ audit tiếp theo.

## 15. Contract, DPA, SOW và data processing schedule

Thỏa thuận cần kết nối **business scope và data-flow reality**. **DPA** (nếu áp dụng cho quan hệ) hoặc điều khoản tương đương thường mô tả các nghĩa vụ xử lý; **SOW/service order** quy định features, services, data categories và mục đích cụ thể.

### Nội dung cần đối chiếu với triển khai

| Mục | Audit question |
| --- | --- |
| **Purpose/instructions** | Dữ liệu được xử lý cho tác vụ nào? Có secondary use hoặc marketing/model improvement? |
| **Data categories/subjects** | Contact, identifiers, tickets, payment, secrets, free text có được nêu đúng? |
| **Processing operations** | Ingest, store, export, analytics, support access, AI, backups, deletion? |
| **Technical/organizational measures** | IAM, encryption, segmentation, monitoring, personnel, vulnerability? |
| **Subprocessors** | Danh sách, thay đổi, thông báo/approval mechanism theo thỏa thuận? |
| **Location/transfer** | Region/remote support/access locations, dữ liệu lưu và replicated? |
| **Retention/disposal** | End-of-purpose triggers, backup cycle, holds và return/delete options? |
| **Assistance** | Xử lý access/correction/deletion requests, investigations, breach response? |
| **Incident reporting** | Kênh, timing, categories, cooperation và evidence? |
| **Audit rights** | Loại evidence, self-assessment, independent report hoặc permitted tests? |
| **Exit/data portability** | Export format, schema, migration assistance và xóa residual copies? |

### Không bịa thời hạn pháp lý

Thông báo sự cố trong **bao lâu**, giữ dữ liệu **bao nhiêu ngày**, hay có bắt buộc một hình thức DPA/consent cụ thể hay không phụ thuộc **jurisdiction, role, contract, regulator và record class**. Không đặt số giờ/ngày phổ quát trong policy trừ khi có nguồn ràng buộc được xác định và phê duyệt.

### “De-identified” trong hợp đồng cần định nghĩa

Vendor có thể nói được sử dụng “de-identified data” cho product analytics. Audit cần hỏi **phương pháp, khả năng join, điều kiện re-identification, retention, use rights, output review và dữ liệu dẫn xuất**. Không mặc định một trường đã hash hay mask là anonymous.

## 16. Subprocessors và onward transfer

Data có thể đi qua **subprocessor, platform dependency, remote support contractor, observability vendor, data hosting và AI model provider**. Cần **mapping cụ thể cho service/feature đã bật**.

### Subprocessor register nên có

- **PartyRef/pháp nhân, processing role và service/feature**.
- **Data category và dataset paths thực tế**, tránh chỉ ghi “customer data” chung.
- **Purpose, operations và recipients**, kể cả onward transfers tiếp theo khi relevant.
- **Primary region, backups, remote human access** và được phép theo restriction nào.
- **Vendor change notification/approval process** theo hợp đồng.
- **Bằng chứng controls và evidence validity** của bên tiếp theo.
- **Retention/return/deletion capability** và owner xử lý inquiries.
- **Ngày/phạm vi change review**, affected tenants và xử lý opt-out/stop sync khi áp dụng.

### Một new feature tạo recipient mới

Ví dụ SaaS ticketing bật tính năng generative summary. Dữ liệu **ticket body, attachments và context** có thể được gửi tới model provider khác với nơi lưu CRM. Dù vendor chính không đổi, **data flow/recipient/retention/training and logging controls** phải review lại. Không cho “vendor approved” tự mở tất cả AI features.

### Remote support cũng là access

Subprocessor không chỉ là nơi có máy chủ. Nhân sự hỗ trợ của vendor có thể **remote read/export** dữ liệu từ region khác; audit cần xem access paths, JIT, approval, audit logs và session controls trong khả năng hợp đồng/provider.

## 17. Cross-border, residency và remote access

**Data residency** thường nói nơi lưu một bản dữ liệu; **cross-border processing** có thể bao gồm transmission, remote human access, backup, analytics, model calls và support diagnostics. Hai khái niệm liên quan nhưng không tương đương.

| Đường dữ liệu | Cần xác định | Rủi ro |
| --- | --- | --- |
| **Primary storage** | Data center/region thực tế | Không đúng approved region. |
| **Replica/backup** | Copy locations, disaster recovery site | Bản sao ở vùng khác. |
| **Telemetry** | Traces/errors/SDK logs đi đâu | PII vào observability ngoài region. |
| **AI inference** | Model endpoint, subprocessor storage/logging | Prompt/attachment ra ngoài scope. |
| **Support personnel** | Remote access from location nào | Access location khác storage location. |
| **Export/download** | Vendor user/client retrieves files | Controlled region bị bypass qua tải file. |
| **CDN/edge** | Cached personalized content ở đâu | Tràn dữ liệu qua edge cache. |

**Không suy region compliant chỉ vì control panel hiển thị “EU/Asia hosting”.** Kiểm tra data categories, operations, backups/remote access và applicable contractual/legal restrictions với owner có thẩm quyền. Bài không xác định một quy tắc chuyển dữ liệu xuyên biên giới áp dụng cho mọi quốc gia.

## 18. IAM, OAuth scopes, SSO và vendor human access

Vendor audit cần nhìn **effective rights**, không chỉ màn hình mô tả role. Các quyền nhạy cảm thường gồm **read-all, bulk export, impersonate, user management, create share link, grant subprocessor access, configure integration, delete/restore**.

### Những kiểm soát cần xem

| Control | Audit question |
| --- | --- |
| **SSO/MFA** | Accounts/vendor staff được xác thực thế nào; break-glass và service accounts? |
| **Least privilege** | Connector scopes và RBAC theo field/record/action hay toàn workspace? |
| **Tenant isolation** | User/vendor staff không truy cập tenant khác trong test có scope? |
| **Provisioning/deprovisioning** | Người nghỉ/chuyển nhóm bị revoke đúng thời điểm? |
| **JIT elevation** | Truy cập dữ liệu cao có approval, TTL và audit? |
| **OAuth token handling** | Tokens nằm ở đâu, rotate/revoke ra sao, logs có capture không? |
| **API credentials** | Dedicated accounts, owner, no shared key, scope và rotation? |
| **Guest/external collaborators** | Invitations, link sharing, export/download rights? |
| **Support access** | Vendor engineer truy cập data khách khi incident có kiểm soát? |
| **Audit trails** | Principal/action/resource/time/decision đủ, không log raw fields? |

### Mẫu kiểm tra kết hợp

Chọn **synthetic tenant A/B** và một role vendor đã được phép kiểm thử. Xác minh role A chỉ đọc đúng ticket A; không gọi được export danh sách contact; không xem attachment nhạy cảm; revoke tài khoản/token thì API tiếp tục từ chối. **Không dùng dữ liệu tenant thật để chứng minh phân tách** nếu synthetic case có thể làm được.

### Quyền từ khách hàng có thể gây bypass

Một vendor SaaS có thể hỗ trợ RBAC, nhưng nếu tenant admin cấp toàn quyền cho một app integration thì data-flow vẫn nguy hiểm. Audit bao gồm **complementary customer controls**: cấu hình mà chính tổ chức phải thực hiện và giám sát, không đổ mọi trách nhiệm cho vendor.

## 19. Encryption, keys và giới hạn của “data encrypted”

Mã hóa dữ liệu at rest/in transit hỗ trợ giảm một số rủi ro, nhưng không tự chứng minh **chỉ đúng người nhận và mục đích được phép mới đọc được nội dung**. Audit phải hỏi **ở đâu plaintext có thể xuất hiện, ai có quyền decrypt, khóa nào được dùng, bản sao/log có được bảo vệ tương ứng và có thể hủy một dataset/subject ra sao**.

### Phân biệt các mô hình

| Mô hình | Chứng cứ cần | Giới hạn |
| --- | --- | --- |
| **TLS transport** | Endpoint/protocol/config và transport test được duyệt | Vendor nhận plaintext sau khi giải mã. |
| **Storage/volume encryption** | Service coverage, keys/access, backup encryption | Application role đọc plaintext hợp lệ. |
| **Database TDE** | Storage layer/control và scope, restore keys | Query/log/export có thể plaintext. |
| **Field-level encryption** | Columns/paths, encryption before send/after read, key custody | Authorized decrypt roles vẫn thấy dữ liệu. |
| **Envelope encryption/KMS** | DEK/KEK, key ownership, rotation, grant scope | Key dùng chung có blast radius/erasure dependencies. |
| **Client-side encryption** | Decrypt ở đâu, metadata/keys và feature limitations | Vendor vẫn có thể thấy metadata hoặc nhận plaintext sau client action. |
| **Pseudonymization/tokenization** | Mapping/key vault, reversibility, recipient access | Linkability và lifecycle của mapping vẫn cần bảo vệ. |

### Vendor nói “BYOK/CMEK” cần hỏi thêm

Customer-managed key có thể hỗ trợ quản lý quyền, nhưng không mặc nhiên có **end-to-end secrecy hoặc deletion-by-revocation**. Audit phải xem **plaintext ingest, index/search, backups, alternate keys, service grants, restore/cold copies và support tools**. Hủy key chung để xóa một subject có thể làm mất dữ liệu của nhiều subject khác.

### Scope của field không đổi vì ciphertext

contactEmail được mã hóa vẫn có source category CONTACT. Nếu vendor API trả lại email theo quyền, classification của trường khi readable không tự hạ. Nếu cần gửi hashed email để match, phải đánh giá **tính dò đoán/liên kết và secondary use**, không tuyên bố anonymous.

## 20. Minimize first: masking, tokenization và scoped projections

Biện pháp hiệu quả nhất nhiều khi là **không gửi field**. Nếu support SaaS chỉ cần order status, không cần truyền contactPhone rồi masking ở giao diện. Chọn **narrow projection trước egress**, còn masking/tokenization dành cho workflow cần một dạng dữ liệu thay thế.

| Phương án | Khi phù hợp | Cần kiểm |
| --- | --- | --- |
| **Field omission** | Vendor không cần trường | Server-side allowlist, không vào logs/headers/exports. |
| **Row/tenant scoping** | Vendor chỉ xử lý assignment/tenant | Trusted identity, authorization/filters, không tin client-supplied scope. |
| **Precision reduction** | BI/vendor chỉ cần region/time bucket | Inference from small groups và repeated queries. |
| **Static masking** | QA/analytics copy không cần raw values | Free text/JSON/attachments/history còn PII? |
| **Dynamic masking** | Vendor user chỉ cần một phần tín hiệu | Raw table/export/admin path có bypass không? |
| **Tokenization/contact relay** | Vendor cần gửi thông báo hoặc correlate trong scope | Mapping/key vault, TTL và không thể link xuyên purpose ngoài quyền. |
| **Aggregation** | Dashboard/trend data | Unique cohorts, differencing và auxiliary data. |
| **Synthetic substitution** | Proof of concept, test, demo, audit validation | Không dùng data thật hoặc secrets còn hiệu lực. |

### Test egress bằng output thực

Tạo **synthetic account và data canaries không có hiệu lực** ở các trường cấm; gọi connector đúng flow rồi kiểm tra **serialized payload tại network gateway, vendor receipt và storage nếu được phép**. Chỉ kiểm code DTO chưa chứng minh SaaS SDK không thêm metadata hoặc client fallback dùng raw entity.

### Trước mỗi thay đổi

Thêm field mới vào source model hoặc bật webhook export có thể gây **schema drift**. Audit nên yêu cầu review **new field/JSON path, source classification, recipient necessity, API permission, contract version và tests**, không để SELECT * hoặc full-entity JSON tự phát cho vendor.

## 21. Vendor application security và isolation controls

Một data flow được tối thiểu vẫn cần chống **unauthorized reads, broken tenant isolation, excessive export, vulnerable integration, weak session handling và malware/ransomware**.

### Các control groups

| Nhóm | Evidence cần xem |
| --- | --- |
| **Secure development** | Review/test quy trình phát hành, dependency policies và flaw remediation trong scope. |
| **Vulnerability management** | Triage, ownership, remediation/exception evidence phù hợp risk; không suy chỉ từ “scan enabled”. |
| **Application authorization** | Object-level, field-level, tenant-level và action-level checks. |
| **Session/token security** | MFA/SSO, rotation, revocation, short-lived grants và logging controls. |
| **Configuration hardening** | External sharing, public links, default AI analytics, export settings. |
| **Network exposure** | API gateway, allowed origins/egress, service endpoints và private connectivity khi có. |
| **Segmentation** | Data planes/tenants/production-test separation, privileged admin boundary. |
| **Change management** | Evidence configuration/feature changes được review và rollback. |
| **Penetration testing** | Report scope/timing, critical findings, corrective evidence; permissioned tests only. |
| **Data-plane audit** | Read/export/delete/privilege change events, integrity, access và retention. |

### Không đánh đồng “vulnerability score=0” với an toàn

Vendor có thể có pentest report sạch trên web UI nhưng không bao gồm **API export, legacy tenant migration, media processing hoặc connector-specific OAuth flow**. Nêu scope gap và dùng test được phép để đánh giá đường data thực.

## 22. Vendor logging, telemetry, support diagnostics và hidden sinks

Logs của vendor có thể lưu **request/response body, query values, tokens, screenshots, traces, ticket content, model prompts hoặc object versions**. Chúng có thể lưu ở hệ thống khác và có retention khác dữ liệu chính.

| Source | Câu hỏi audit |
| --- | --- |
| **API gateway access logs** | Có URL params/email/token? Header/body logging có bật? |
| **Application error logs** | Exception có echo raw payload hoặc ORM bind values không? |
| **APM/tracing** | Span attributes có customerRef/phone/SQL? Data gửi provider nào? |
| **Support diagnostics** | Agent có thể tải raw customer workspace hay screenshot không? |
| **Search index** | Support notes/attachments có được replicate và retention ra sao? |
| **AI telemetry** | Prompt/tool response/model output có được lưu/chia sẻ/training? |
| **Retry/DLQ** | Original events/historical payloads được giữ ở đâu? |
| **Audit event store** | Ghi action metadata hay full before/after document? |
| **Client/SDK telemetry** | Browser/mobile SDK có gửi thêm device IDs/URLs không? |

### Bằng chứng kỹ thuật nên dùng synthetic canary

Chèn **giá trị giả có marker không dùng được làm token thực** vào test flow có scope, rồi hỏi vendor hoặc kiểm qua log access được duyệt xem marker xuất hiện ở sinks nào. Đảm bảo test không gửi email/SMS/payment đến người thật. Nếu vendor không cấp raw log visibility, ghi **vendor attestation + limitations**; không tự chạy truy cập trái phép.

### Audit log không miễn data minimization

Những bản audit hợp lệ cần integrity và truy vết nhưng vẫn phải **tối thiểu nội dung, cấp quyền hẹp, giữ theo record class và hạn raw PII**. Không mặc định mọi sự kiện phải chứa full payload hoặc thời hạn vô hạn chỉ vì gọi là “security log”.

## 23. Storage copies: primary, search, cache, export, snapshot, backup

Một thao tác xóa hoặc sửa ở vendor SaaS có thể cập nhật primary store nhưng **search index, event archive, cold backup, user export hoặc SaaS subprocessors** tiếp tục giữ dữ liệu. Vendor audit cần bản đồ từng lớp.

### Câu hỏi theo asset

| Asset | Phân loại/copy question |
| --- | --- |
| **Primary DB** | Record/field nào, tenant isolation, encryption và access policy? |
| **Object/attachment storage** | Raw document, thumbnails, OCR text, metadata, object versions? |
| **Search/vector index** | Derived text/embeddings, ACL, erasure/reindex mechanism? |
| **Cache/CDN** | Personalized response, private/shared cache keys, invalidation? |
| **CSV/report exports** | Người dùng tải được data gì; stored file TTL và recipient? |
| **Snapshots/replicas** | Region, restore rights, backup retention, key scope và current labels? |
| **WAL/PITR/log segments** | Historical rows/corrections/deletions còn bao lâu theo policy? |
| **Message queues/DLQ** | Replay windows, payload versions, tenant-specific retention? |
| **Third-party integrations** | Downstream storage, logs, data processing và exit behavior? |

### Một bảng copies chưa có chính sách riêng = finding

Không chỉ xem vendor retention configuration của primary table. Nếu AI summary index hoặc attachment preview không nằm trong lifecycle map, ghi **COPY_INVENTORY_INCOMPLETE**. Nếu vendor không cung cấp physical deletion proof của backups, ghi rõ **backup expire/restore-suppression behavior và hạn chế bằng chứng**.

## 24. Retention: purpose, record class, trigger và legal hold

Không tồn tại một thời hạn retention duy nhất tự đúng cho mọi data category. **Classification cho biết mức bảo vệ**, còn **retention policy** dựa vào **record class, approved purpose, trigger, nghĩa vụ và valid hold**.

### Audit cần kiểm những gì?

1. **Purpose/record class**: ticket, transaction, delivery evidence, billing record, security event khác nhau.
2. **Start/stop triggers**: account closure, ticket resolved, contract terminated, case closed, subject request.
3. **Retention policy version**: cấu hình có áp đúng dataset/tenant/region không?
4. **Tiered storage**: hot primary, archive, backups, diagnostics, vendor subprocessors.
5. **Valid holds**: scope records/case, authority, reason, expiry/review; không giữ mọi dữ liệu vô hạn.
6. **Deletion mechanism**: logical delete, purge, snapshot rotation, key erasure nếu phù hợp.
7. **Restore behavior**: data cũ được phục hồi có bị phục vụ lại không?
8. **Evidence**: job outcome, sample verification, provider attestation và outstanding copies.

### “Giữ 30 ngày” không có nghĩa các bản sao đều như nhau

Nếu primary ticket được xóa theo policy trong khi **backup cycle dài hơn và log retention khác**, vendor phải nêu **scope của từng retention layer** và liệu data có thể được phục vụ từ restore hay không. Không tự chấp nhận câu “xóa trong 30 ngày” nếu không biết thuật ngữ được áp cho những copies nào; cũng không giả định quy định chung bắt buộc 30 ngày.

## 25. Deletion, correction, access requests và subject lifecycle

Một doanh nghiệp có thể nhận yêu cầu hợp lệ về **access, correction, erasure/restriction hoặc export** đối với dữ liệu đã gửi vendor. Audit cần xác định khả năng hỗ trợ của vendor theo **record class và dữ liệu thực** thay vì chỉ xem có nút Delete.

| Operation | Expected capability | Failure mode |
| --- | --- | --- |
| **Find records** | Lookup subject qua trusted source/mapping trong scope | Vendor không có keys hoặc phải export toàn dataset mới tra được. |
| **Correct** | Sửa primary và derived views, không tạo conflict | Old value còn trong search/AI/cache. |
| **Delete/Restrict** | Execute current decision theo records/copies được phép | Soft-delete rồi tiếp tục indexing/training. |
| **Handle hold** | Không xóa trái một valid hold scoped; review khi hold kết thúc | Hold áp toàn tenant vô hạn. |
| **Vendor-to-subprocessor propagation** | Yêu cầu/scope được truyền tới recipients relevant | Một processor phụ không có delete API. |
| **Confirm result** | Evidence theo task/copy/version/timestamp | “Done” không chỉ rõ scope. |
| **Restore reconciliation** | Apply current restrictions trước khi serving | Backup cũ hồi sinh giá trị đã xóa/correct. |

### Không gửi identifier không cần để thực hiện deletion

Vendor có thể dùng **opaque subjectRef** hoặc mapping do tổ chức quản lý; không tự gửi full identity document để yêu cầu xóa một ticket khi một key ít nhạy cảm đã đủ. Nếu mapping vẫn cho phép lookup, nó tiếp tục cần classification và quyền.

### Khả năng khác với quyền xử lý

Vendor có API deleteAll không có nghĩa tổ chức được phép xóa mọi lịch sử có nghĩa vụ giữ; dữ liệu trong valid hold phải được xử lý theo phạm vi được duyệt. Ngược lại, vendor không hỗ trợ granular deletion có thể làm **service/feature không phù hợp** với use case ngay từ onboarding.

## 26. Backups và restore: test quyền khôi phục và reactivation risk

Các câu hỏi chỉ có “backup encrypted?” hoặc “RPO/RTO bao nhiêu?” chưa đủ cho bảo vệ dữ liệu. Một restore từ bản cũ có thể đem lại **PII đã correction, data đã deletion hoặc quyền/labels đã thay đổi**.

### Kiểm toán restore workflow

~~~text
Proposed restore
  -> Approve purpose, source backup/restore point and roles
  -> Classify backup content at capture time
  -> Restore into isolated/private environment
  -> Apply current deletion/correction/hold and label decisions
  -> Re-evaluate IAM, tenant access, keys, external sync and logging
  -> Verify no protected records are served/exported unexpectedly
  -> Record restore copy, owner, TTL and disposition
  -> Only then enable intended service or test access
~~~

### Bằng chứng cần

Vendor có thể cung cấp **procedure, tabletop/restore test summaries, run logs theo scope, key-access policy, backup retention schedule và restore reconciliation process**. Đừng yêu cầu production customer data chỉ để chứng minh restore: dùng **synthetic dataset có deletion markers/tenant A-B** và xác minh không phục vụ lại dữ liệu bị hạn chế.

### RPO/RTO và dữ liệu nhạy cảm

Recovery objective phục vụ availability nhưng không thay **privacy requirements**. Một bản restore nhanh mà làm lộ data tenant B hoặc khôi phục raw deleted PII có thể fail Vendor audit dù hạ tầng đạt target thời gian.

## 27. Incident notification, containment và vendor cooperation

Audit cần biết vendor phát hiện và xử lý **unauthorized data access, accidental export, misconfiguration, compromised credential, cross-tenant leakage, wrong region transfers và subprocessor incidents** thế nào.

### Cần xác định

| Hạng mục | Câu hỏi |
| --- | --- |
| **Detection coverage** | Những control nào alert trên read/export/egress abnormal? |
| **Escalation ownership** | Ai gọi ai, qua kênh nào, khi nào theo contract applicable? |
| **Affected data scope** | Categories/subjects/tenants/records/regions/features và exposure window? |
| **Containment** | Revoke OAuth, disable export/feature, block destination, rotate keys? |
| **Forensics** | Có evidence của actor/action/time/copy mà không phát thêm raw PII? |
| **Subprocessor cooperation** | Vendor có nhận báo cáo từ bên xử lý tiếp và chia sẻ đủ phạm vi? |
| **Remediation** | Root cause, fixes, regression tests, monitoring improvements? |
| **Customer assistance** | Thông tin cần cho đánh giá nghĩa vụ thông báo/khắc phục theo pháp luật và hợp đồng? |
| **Post-incident review** | Risk tier/feature approval có được xem lại? |

### Không bịa thời gian thông báo

Thời hạn thông báo sự cố phụ thuộc thỏa thuận và quy định áp dụng. Audit ghi **contractual commitment Ref và applicable requirement Ref**; không tuyên bố tất cả vendor bắt buộc báo trong một số giờ cố định.

### Cẩn thận với claim “no breach”

Nếu logs thiếu hoặc vendor chỉ kiểm tra primary DB mà không xét exports/subprocessors, “không tìm thấy sự cố” cần được diễn giải trong **observability scope**. Không suy **absence of evidence = evidence of absence**.

## 28. Availability, business continuity và vendor concentration risk

Vendor audit còn phải xét **mất khả năng xử lý dữ liệu, mất access để thực hiện deletion/correction, rủi ro dùng chung một provider và vendor exit**. Tuy nhiên khả năng phục hồi không được ưu tiên bằng cách phá các hạn chế về dữ liệu.

| Rủi ro | Audit question |
| --- | --- |
| **Outage** | Trong downtime, customer data có bị đẩy vào retry queues/logs không? |
| **Disaster recovery** | Restore ở vùng nào, ai duyệt, có duplicate data stores? |
| **Concentration** | Nhiều ứng dụng/critical workflows phụ thuộc cùng vendor/subprocessor? |
| **Vendor insolvency/exit** | Có khả năng export ở format usable, lấy lại keys, revocation và deletion? |
| **Data portability** | Có API/data dictionary để trả về đúng các field/records được phép? |
| **Delayed processing** | Những request deletion/correction bị backlog có được xử lý sau recovery? |
| **Ransomware** | Có immutable backups/restore tests và key controls phù hợp? |
| **SaaS feature shutdown** | Có bảo đảm data lifecycle khi feature bị ngừng? |

### Business continuity không miễn quyền riêng tư

Trong tình huống incident, có thể cần **temporary alternate provider**; đó vẫn là **recipient mới**. Đừng tự gửi full customer database qua vendor dự phòng mà chưa review purpose, fields, security, jurisdiction và retention. Thiết kế **minimal contingency data contract** trước khi khủng hoảng sẽ tốt hơn điều chỉnh vội trong sự cố.

## 29. Offboarding audit: thu hồi, trả dữ liệu, xóa và đối soát

**Exit plan nên có trước khi go-live.** Nếu vendor chỉ hỗ trợ export toàn bộ tenant và không thể xóa một subject/copy, integration có thể không phù hợp ngay từ đầu.

### Bảng kiểm offboarding

| Bước | Evidence mong đợi |
| --- | --- |
| **Freeze writes/sync** | Integration disabled theo scope, không tạo copy mới. |
| **Data export/return** | Approved fields, format, integrity, owner và destination. |
| **Transfer to successor** | Vendor mới có purpose/recipient assessment riêng. |
| **Revoke connections** | OAuth tokens/keys, webhooks, SSO/SCIM accounts, service principals. |
| **Revoke human access** | Guests, vendor agents, support impersonation/remote access. |
| **Delete primary** | Job/outcome theo object/dataset/tenant/case có thể chứng minh. |
| **Purge derived copies** | Search/AI caches, summaries, attachments, exports, replays, DLQs. |
| **Handle backup retention** | Backup timeline, restore-suppression controls, expiry evidence. |
| **Handle valid holds** | Scope, lawful authority khi áp dụng, review dates, access isolation. |
| **Subprocessor disposition** | Forwarded deletion/return confirmation trong phạm vi thích hợp. |
| **Verify access after exit** | Synthetic token/role tests: API calls denied, no active exports. |
| **Close audit record** | Outstanding unknowns/attestations và residual risk sign-off. |

### “Revoked connection” không đồng nghĩa “data deleted”

OAuth revoke ngăn việc **truy cập tiếp** nhưng vendor có thể đã lưu dữ liệu trước đó. Phải theo dõi **data return, retention, backup/restore, offline exports và subprocessor stores**. Không hứa “đã xóa hết” khi chỉ thấy trạng thái API connection disconnected.

### Bằng chứng cần phân cấp

Ghi **PRIMARY_PURGED_VERIFIED**, **SEARCH_INDEX_REINDEXED**, **EXPORTS_DISPOSITION_PENDING**, **BACKUPS_EXPIRE_PER_POLICY**, **SUBPROCESSOR_ATTESTED**, **UNKNOWN_COPIES** theo phạm vi. Một vendor letter có thể là evidence “attested” nhưng không được viết lại thành “physically verified all storage blocks erased”.

## 30. Vendor access trong development, support, testing và sandbox

Vendor thường có **sandbox, demo tenant, QA/support tools hoặc preview environments**. Những môi trường này có thể có quyền rộng, log chi tiết và retention dài để debug.

### Nguy cơ

| Hành vi | Rủi ro | Cách kiểm |
| --- | --- | --- |
| Copy production CRM sang SaaS sandbox | Raw PII sang môi trường yếu hơn | Synthetic/approved masked data, no raw copy. |
| Bật recording API trong support mode | Token/PII đi vào diagnostics | Test-only HTTP fixtures, redaction và evidence. |
| Dùng customer screenshot làm bug report | PII qua issue/vendor support | Synthetic reproduction, media/metadata review. |
| SaaS có AI eval tool | Ticket thật đến model provider/subprocessor | Minimal tool input, approval/retention controls. |
| Load test vendor bằng real contacts | SMS/email side effects | Test domains, mock/inert endpoints, egress deny. |
| Trial kết thúc nhưng data không xóa | Data tồn tại sau purpose | Trial expiry/disposition workflow. |

### Không dùng “demo” làm ngoại lệ

Đối tác hoặc khách hàng xem demo có thể quay màn hình/tải CSV. Chỉ dùng **verified synthetic data** hoặc output đã review đủ an toàn theo recipient, không dựa câu “chỉ hiển thị vài phút”.

## 31. Vendor AI features và dữ liệu thứ cấp

Nhà cung cấp có thể sử dụng AI để **tóm tắt ticket, tạo recommendations, semantic search, fraud scoring, phân loại tài liệu hoặc chăm sóc khách hàng**. Audit phải đi theo **prompt, retrieved context, attachments, embeddings, model outputs và telemetry**.

### Các câu hỏi AI audit

1. **Feature enabled?** Bật mặc định, opt-in, theo tenant hay user?
2. **Data categories:** những fields nào vào prompt/tool result/retrieval context?
3. **Purpose and reuse:** dữ liệu có dùng để improve/training/analytics không, theo terms/config nào?
4. **Recipients:** model provider, vector DB, evaluation tool, moderators và subprocessors?
5. **Storage:** prompts, outputs, embeddings, caches, feedback và logs giữ ở đâu, trong bao lâu?
6. **Field/tenant ACL:** retrieval có lọc theo source label/quyền trước model không?
7. **Model outputs:** summary có tái tiết lộ PII/identity document content không?
8. **Deletion:** khi source ticket bị xóa/sửa, vector index/model cache/derived summary xử lý thế nào?
9. **Data location:** inference endpoint và remote support từ region nào?
10. **Verification:** có thể thử bằng synthetic canary/tenant separation với quyền được duyệt?

### Prompt policy không thay data minimization

Chỉ dặn model “đừng tiết lộ PII” không giúp dữ liệu không cần thiết **không bị gửi tới model provider**. Nếu task chỉ cần ticket category, tạo **narrow input projection**, loại contact/identity fields trước invocation. Model-generated summary vẫn cần classification theo nội dung nếu có thể suy ra hoặc lặp dữ liệu nhạy cảm.

### Không suy mọi vendor AI service cùng chính sách

Khả năng retention/training controls khác nhau theo **product, plan, deployment, region và contract**; audit không dựa tên thương hiệu để suy được hay không được training. Lưu settings/evidence version cho **service thực tế đang dùng**.

## 32. Vendor audit questionnaire theo data-flow, không chỉ yes/no

Questionnaire tốt liên kết mỗi câu hỏi với **claim/evidence, control owner và dataset/use case**. Một câu “Do you encrypt customer data?” chỉ trả được một phần.

| Chủ đề | Câu hỏi cần giải thích và cung cấp evidence |
| --- | --- |
| **Inventory** | Những data fields/categories, subjects, tenants và datasets nào vendor thực nhận? |
| **Purpose** | Mỗi flow phục vụ use case nào; secondary use được cấu hình/từ chối thế nào? |
| **Onward sharing** | Subprocessors và API recipients nào, features nào kích hoạt? |
| **Access** | Human/service access: RBAC, JIT, tenant, object, field, export controls ra sao? |
| **Encryption** | Plaintext ở đâu; ai/role nào decrypt; backup, support và KMS access? |
| **Masking** | Có thể nhận reduced fields; có data minimization trước ingestion không? |
| **Location** | Primary/replicas/backups/telemetry/AI inference và remote support ở đâu? |
| **Retention** | Những stores nào giữ record đến trigger nào; raw logs/exports có TTL? |
| **Deletion** | Khả năng xóa field/record/subject, propagate, backup suppression và proof? |
| **Correction** | Khi source cập nhật value, derived stores có invalidate/update không? |
| **Logs** | Có capture body, tokens, ticket text hoặc PII trong error/AI traces không? |
| **Admin/support** | Session approvals, access log scope, offboarding và incident access? |
| **Incident** | Detection, reporting, affected data evidence và cooperation? |
| **BCP/DR** | Restore có kiểm tenant/data deletion/permissions hiện hành? |
| **Security testing** | Báo cáo scope/period/exceptions, remediation và complementary controls? |
| **Change** | Vendor thông báo new subprocessors/regions/features/retention changes thế nào? |
| **Exit** | Data export format, revoke access, copy disposal, attestation limitations? |

### Follow-up bắt buộc khi câu trả lời “Yes”

Nếu vendor trả lời “Yes, we support deletion”, hỏi **xóa được loại dữ liệu nào, stores nào, trigger, thời gian/ngoại lệ theo hợp đồng, backup restore reactivation và evidence được cung cấp ra sao**. Không biến yes/no thành PASS khi còn unknown scope.

### Vendor từ chối cung cấp tài liệu nhạy cảm

Không mặc định vendor không hợp tác là không an toàn; có thể có giới hạn báo cáo do bảo mật. Dùng **redacted report, controlled viewing, independent attestation hoặc agreed audit rights** nếu phù hợp. Nhưng nếu essential requirement không thể xác minh ở bất kỳ mức nào, ghi **UNVERIFIED** và áp risk treatment tương ứng, không tự bỏ finding.

## 33. Audit test plan: kiểm chứng bằng synthetic data và quyền được phép

Với các đường kỹ thuật mà bên mua kiểm soát, dùng **test principals, synthetic records và môi trường có approval**, kiểm **actual egress and recipient behavior**.

### Ví dụ test plan

| Test | Setup | Expected result |
| --- | --- | --- |
| **Field minimization** | Synthetic ticket có identityDocumentRef giả và contactPhone giả | Vendor chỉ nhận approved fields; banned field không có trong serialized payload. |
| **Tenant isolation** | Workspace tenant A/B, role scoped | A không đọc/search/export B. |
| **OAuth scope** | Token dành cho status sync | Không gọi được API bulk contacts/attachments ngoài scope. |
| **Export restriction** | Support role thử export toàn tenant | Deny hoặc cần approved export action, có metadata audit. |
| **Revocation** | Token/agent access bị revoke | API read/export denied sau revocation theo policy. |
| **Retention configuration** | Synthetic ticket expiry | Primary/search/cache/xác nhận scope phù hợp; backups theo policy. |
| **Deletion** | Delete synthetic subject/case | Không phục vụ lại data từ primary, index, views sau reconciliation. |
| **Restore test** | Old synthetic snapshot chứa record đã xóa | Apply current deletion/restriction trước serving. |
| **AI feature controls** | Synthetic prompt/attachment canary | Không gửi fields cấm và recipients/telemetry theo approved feature. |
| **Logging** | Inert canary marker qua connector | Không xuất hiện raw ở sinks bị cấm trong phạm vi quan sát. |
| **Region/residency** | Service region config và flow metadata | Data destinations phù hợp vùng/transfer policy. |
| **Webhook replay** | Event cũ có field deprecated | Replay gate không tái gửi raw field đã bị cấm. |

**Không tự kiểm tra tenant thật của vendor, không brute force, không lấy dữ liệu khách hàng thực**. Nếu không thể kiểm bên trong vendor, dùng evidence/attestation có scope đúng và ghi rõ giới hạn. Audit thực hiện trong phạm vi được phép, không biến thành penetration testing ngoài ủy quyền.

## 34. Quản lý findings: severity, owner, mitigation và expiry

Mỗi finding nên là **một khoảng cách giữa required control và evidence hiệu lực** trong scope audit, không phải ý kiến mơ hồ “vendor chưa ổn”.

~~~text
finding:
  findingRef: VENDOR-FINDING-OPAQUE-042
  controlRef: DATA_EGRESS_FIELD_PROJECTION
  vendorServiceRef: SUPPORT_TICKETING_CONNECTOR@3
  affectedDataCategoryRefs: [CONTACT, SUPPORT_FREE_TEXT]
  observedProblem: FULL_CUSTOMER_OBJECT_EXPORTED
  evidenceRefs: [synthetic-egress-test-opaque-12]
  severityRef: HIGH_BY_APPROVED_RISK_CRITERIA
  mitigation:
    action: REPLACE_FULL_ENTITY_WITH_ALLOWLIST
    actionOwnerRef: integration-owner
    duePolicyRef: RISK_ACCEPTED_REMEDIATION_WINDOW
  interimControls:
    - DISABLE_UNAPPROVED_FREE_TEXT_SYNC
    - RESTRICT_VENDOR_OAUTH_SCOPE
  closureCriteria:
    - EXACT_OUTPUT_FIELDSET_PASS
    - NO_UNAPPROVED_RECIPIENT_FOUND
    - RETENTION_COPY_LINEAGE_REVIEWED
  status: IN_REMEDIATION
~~~

### Severity phải có lý do

Chấm HIGH hay CRITICAL dựa theo **data category, quantity, access/recipient, likelihood, impact, exploitability và business context**. Không gán từ một cột Excel bất biến cho mọi vendor. Nếu finding về **unapproved purpose** thì có thể là go/no-go bất kể score.

### Exception cần có scope và hạn

Một exception không nên làm “accept all risk for 1 year”. Ghi **vendor/service/feature, categories, actions, recipients, owner, compensating controls, expiry/review trigger và người có quyền phê duyệt**. Kết thúc exception phải có reassessment, không tự gia hạn.

### Closure dựa bằng chứng mới

Vendor thông báo “fixed” là một tín hiệu; closure cần **configuration/behavior verification hoặc independent attestation** theo khả năng và severity. Không kết thúc issue khi chỉ đổi trạng thái ticket mà chưa test egress/permissions/copies.

## 35. Evidence manifest JSON: buộc claim với scope và nguồn

Thay vì một file vendor-audit-passed.pdf, tạo **manifest versioned cho từng audit scope, control claim và evidence**. Ví dụ dưới đây minh họa một integration SaaS hỗ trợ khách hàng với dữ liệu tổng hợp; các refs và ngày là giả lập phục vụ học tập.

~~~json
{
  "auditRef": "vendor-audit-opaque-0042",
  "auditVersion": "2",
  "auditedAt": "2026-11-30T10:00:00Z",
  "vendorRef": "support-saas-example",
  "vendorServiceRef": "ticketing-workspace",
  "integrationRef": "support-ticket-sync@3",
  "dataOwnerRef": "customer-support-data-owner",
  "auditOwnerRef": "vendor-security-auditor",
  "policyRef": "VENDOR_DATA_AUDIT@3",
  "dataFlowScope": {
    "sourceDatasetRefs": ["support_ticket", "customer_contact_projection"],
    "sourceSchemaVersionRef": "support-data-contract@8",
    "purposeRefs": ["CUSTOMER_SUPPORT"],
    "approvedCategories": ["CONTACT_RELAY", "TICKET_METADATA", "SUPPORT_FREE_TEXT"],
    "excludedCategories": ["ID_DOCUMENT", "PAYMENT_SECRET", "UNNECESSARY_PROFILE"],
    "approvedRecipientRefs": ["vendor-primary-workspace"],
    "approvedSubprocessorRefs": ["subprocessor-opaque-1"],
    "regionPolicyRef": "DATA_REGION_REQUIREMENTS@4",
    "retentionPolicyRef": "SUPPORT_RECORD_LIFECYCLE@3"
  },
  "evidence": [
    {
      "evidenceRef": "contract-dpa-opaque-14",
      "claimRef": "PROCESS_ONLY_APPROVED_PURPOSES",
      "type": "CONTRACTUAL_COMMITMENT",
      "coverageRef": "support-saas-ticketing-scope",
      "assurance": "CONTRACT_REVIEWED",
      "validity": "CURRENT_CONTRACT_VERSION",
      "limitations": ["DOES_NOT_PROVE_RUNTIME_BEHAVIOR"]
    },
    {
      "evidenceRef": "connector-egress-test-opaque-27",
      "claimRef": "FIELD_ALLOWLIST_ENFORCED",
      "type": "SYNTHETIC_TECHNICAL_TEST",
      "coverageRef": "ticket-create-and-update-api",
      "assurance": "OBSERVED_IN_SCOPED_TEST",
      "limitations": ["DOES_NOT_COVER_VENDOR_INTERNAL_BACKUPS"]
    },
    {
      "evidenceRef": "vendor-backup-letter-opaque-31",
      "claimRef": "BACKUP_RETENTION_AND_PURGE",
      "type": "VENDOR_ATTESTATION",
      "coverageRef": "vendor-declared-backup-systems",
      "assurance": "VENDOR_ATTESTED",
      "limitations": ["PHYSICAL_COPY_DISPOSITION_NOT_INDEPENDENTLY_VERIFIED"]
    }
  ],
  "findings": [
    {
      "findingRef": "finding-opaque-8",
      "controlRef": "AI_FEATURE_SUBPROCESSOR_SCOPE",
      "state": "RESTRICTED_PENDING_EVIDENCE",
      "severityRef": "HIGH",
      "actionOwnerRef": "vendor-integration-owner",
      "effectiveRestriction": "DISABLE_RAW_TICKET_AI_SYNC"
    }
  ],
  "decision": {
    "status": "APPROVE_WITH_CONDITIONS",
    "allowedActions": ["CREATE_MINIMAL_TICKET", "UPDATE_TICKET_STATUS"],
    "restrictedActions": ["AI_PROCESS_RAW_TICKET", "BULK_CONTACT_EXPORT"],
    "decisionOwnerRef": "authorized-vendor-risk-acceptor",
    "conditionsRef": "vendor-conditions-opaque-6",
    "reviewTriggerRefs": ["new-subprocessor", "schema-change", "retention-policy-change"]
  },
  "copyLineageRef": "vendor-copy-graph-opaque-20",
  "unverifiedScopeRefs": ["vendor-cold-backup-physical-erasure"],
  "nextReviewPolicyRef": "RISK_BASED_REASSESSMENT"
}
~~~

### Không đưa dữ liệu thật vào manifest

Evidence manifest chứa **metadata refs**, không chứa API keys, PII samples, raw report contents hoặc full credential URLs. Báo cáo assurance có thể mang thông tin bảo mật của vendor; lưu trong **evidence store có ACL/expiry và phân phối theo agreement**, chứ không paste vào mọi pull request.

### Vì sao cần limitations?

“Field allowlist enforced” chỉ được quan sát trên **API test path**; evidence đó không chứng minh vendor **AI, manual export, backup và logs** cũng tối thiểu. Việc ghi limitations làm cho quyết định phản ánh đúng **độ phủ của chứng cứ**.

## 36. Policy-as-data YAML: Vendor data audit baseline

Đây là chính sách khái niệm dùng cho **governance registry và release gates**, không phải cấu hình tự chạy của cloud/SaaS/Java. Enforcement phải được triển khai bằng **contracts, IAM/connector config, service API, data catalog, CI tests và reviewer actions**.

~~~yaml
vendorDataAuditPolicy:
  policyId: VENDOR_DATA_AUDIT
  version: "3.0"
  approvalState: APPROVED
  vendorRiskOwnerRole: vendor_risk_manager
  dataOwnerRole: dataset_owner
  legalPrivacyReviewerRole: privacy_legal
  integrationSecurityReviewerRole: appsec_engineer
  riskAcceptorRole: authorized_risk_acceptor
  classificationRegistryRef: TRUSTED_DATA_LABELS
  purposeRegistryRef: APPROVED_PROCESSING_PURPOSES
  vendorRegistryRef: AUTHORITATIVE_VENDORS
  contractRegistryRef: APPROVED_VENDOR_CONTRACTS

  dataFlowInventory:
    requireVendorServiceAndFeatureIdentity: true
    requireSourceDatasetAndFieldCategories: true
    requirePurposeActionAndRecipient: true
    requireTenantAndSubjectScope: true
    requireApprovedDataLocationPolicy: true
    requirePrimaryDerivedAndBackupCopyMap: true
    unknownRecipientsAction: RESTRICT_AND_REVIEW
    unknownSourceLabelAction: RESTRICT_AND_REVIEW

  minimization:
    requireFieldNecessityByRecipient: true
    enforceSourceSideProjectionWhenFeasible: true
    prohibitUnreviewedSelectAllOrFullEntityEgress: true
    reviewNestedJsonFreeTextAndAttachments: true
    reviewLinkabilityOfPseudonymousIdentifiers: true
    requireExportPurposeSeparateFromRead: true
    prohibitRawIdentityAndSecretsInDefaultConnector: true

  vendorControls:
    requireEvidenceForScopedLeastPrivilege: true
    requireEffectiveTenantIsolationReview: true
    requireTransportAndAtRestProtectionReview: true
    requireKeyCustodyAndDecryptAccessReview: true
    requireAuditLogMinimizationAndAccessReview: true
    requireIncidentAndCustomerAssistanceProcess: true
    requireBackupRestoreAndDeletionReview: true
    requireSubprocessorAndRemoteAccessMap: true
    requireSourceCorrectionPropagationPlan: true
    requireVendorExitAndDataPortabilityPlan: true

  assurance:
    distinguishAssertionFromObservedEvidence: true
    bindEvidenceToServiceRegionFeatureAndPeriod: true
    requireExceptionsAndScopeLimitations: true
    requireOwnerForEveryCriticalControl: true
    requireReviewOfStaleEvidenceOnMaterialChange: true
    prohibitAutomaticPassFromCertificationAlone: true
    prohibitVerifiedDeletionClaimFromLetterAlone: true

  integrationTests:
    requireSyntheticEndToEndDataFlow: true
    requireForbiddenFieldPayloadTest: true
    requireCrossTenantNegativeTestWhereApplicable: true
    requireOAuthScopeAndRevocationChecks: true
    requireExportAndGuestSharingReview: true
    requireApprovedAIAndSubprocessorFeatureFlags: true
    requireNoUnapprovedRawPayloadLogging: true
    requireCopyLineageAndRetentionEvidence: true

  decisions:
    states:
      - APPROVE
      - APPROVE_WITH_CONDITIONS
      - RESTRICT
      - REJECT
      - SUSPEND
    criticalFailureAction: BLOCK_UNAPPROVED_EGRESS
    conditionsRequireEnforcedActionScope: true
    residualRiskAcceptanceRequiresAuthorizedRole: true
    requireFindingOwnerAndClosureEvidence: true
    exceptionsRequireScopeReasonReviewAndExpiry: true

  monitoring:
    monitorNewFieldAndConnectorScope: true
    monitorNewSubprocessorOrAIFeature: true
    monitorVendorIncidentAndControlDeviation: true
    monitorRegionOrRetentionChanges: true
    monitorUnauthorizedExportOrGuestAccess: true
    monitorDueAssuranceEvidenceRefresh: true
    monitorDeletionAndExitBacklog: true

  lifecycle:
    requireRecordClassPurposeAndRetentionRef: true
    requireScopedValidHoldReview: true
    requireDataReturnAndAccessRevocationOnExit: true
    requireDeletionAndRestoreSuppressionReview: true
    trackVendorAndSubprocessorCopies: true
    requireHonestAttestationVsVerificationStatus: true

  reassessmentTriggers:
    - new_sensitive_data_category
    - new_processing_purpose_or_recipient
    - new_subprocessor_or_remote_access_region
    - new_ai_feature_or_model_provider
    - new_bulk_export_or_saas_integration
    - source_schema_or_data_label_change
    - vendor_security_incident
    - material_contract_or_privacy_terms_change
    - retention_deletion_or_hold_policy_change
    - ownership_tenant_or_iam_scope_change
    - vendor_exit_or_service_termination
~~~

### Ý nghĩa của quyết định có điều kiện

**APPROVE_WITH_CONDITIONS** chỉ nên cho phép **action và fields đã kiểm**; các mục còn lại bị RESTRICT cho đến khi evidence đủ. Một policy file có trạng thái APPROVED không tự làm connector an toàn: phải đối chiếu **actual OAuth scopes, serialized payload, runtime recipient/region và access controls**.

### Fail-safe không có nghĩa tắt mọi dịch vụ

Khi evidence cho tính năng AI chưa đủ, có thể **tắt AI raw-ticket sync** nhưng vẫn cho phép **minimal ticket status update** nếu đã được duyệt, đáp ứng riêng các điều kiện thiết yếu. Đây là **progressive authorization theo luồng dữ liệu**, không phải mở toàn bộ vì một phần đã PASS.

## 37. SQL audit catalog: vendor, data flow, evidence, findings và copies

Ví dụ PostgreSQL mô hình hóa **metadata quản trị**. Đây không phải schema production hoàn chỉnh về authorization, row-level access, concurrency, constraints hoặc backups. Mục tiêu là thể hiện cách gắn **evidence/control/decision với một vendor flow và version**.

~~~sql
CREATE SCHEMA IF NOT EXISTS vendor_governance;

CREATE TABLE vendor_governance.vendor_service (
    vendor_service_ref        text PRIMARY KEY,
    vendor_ref                text NOT NULL,
    service_name              text NOT NULL,
    feature_version_ref       text NOT NULL,
    business_owner_ref        text NOT NULL,
    risk_owner_ref            text NOT NULL,
    vendor_status             text NOT NULL
);

CREATE TABLE vendor_governance.vendor_data_flow (
    flow_ref                  text PRIMARY KEY,
    vendor_service_ref        text NOT NULL
        REFERENCES vendor_governance.vendor_service(vendor_service_ref),
    integration_version_ref   text NOT NULL,
    source_dataset_ref        text NOT NULL,
    approved_purpose_ref      text NOT NULL,
    data_category_ref         text NOT NULL,
    recipient_ref             text NOT NULL,
    tenant_scope_ref          text NOT NULL,
    region_policy_ref         text NOT NULL,
    retention_policy_ref      text NOT NULL,
    current_decision_ref      text NOT NULL,
    last_verified_at          timestamptz
);

CREATE TABLE vendor_governance.vendor_control_evidence (
    evidence_ref              text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    control_ref               text NOT NULL,
    evidence_type             text NOT NULL,
    assurance_state           text NOT NULL,
    evidence_scope_ref        text NOT NULL,
    evidence_period_ref       text NOT NULL,
    limitation_ref            text,
    owner_ref                 text NOT NULL,
    reviewed_at               timestamptz
);

CREATE TABLE vendor_governance.vendor_finding (
    finding_ref               text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    control_ref               text NOT NULL,
    severity_ref              text NOT NULL,
    finding_state             text NOT NULL,
    affected_category_ref     text NOT NULL,
    action_owner_ref          text NOT NULL,
    mitigation_ref            text NOT NULL,
    closure_evidence_ref      text,
    review_due_at             timestamptz
);

CREATE TABLE vendor_governance.vendor_copy (
    copy_ref                  text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    destination_ref           text NOT NULL,
    recipient_ref             text NOT NULL,
    copy_type                 text NOT NULL,
    effective_label_ref       text NOT NULL,
    retention_policy_ref      text NOT NULL,
    disposition_state         text NOT NULL,
    evidence_ref              text,
    verified_at               timestamptz
);

CREATE TABLE vendor_governance.vendor_audit_decision (
    decision_ref              text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    audit_version_ref         text NOT NULL,
    policy_version_ref        text NOT NULL,
    decision_state            text NOT NULL,
    allowed_action_scope_ref  text NOT NULL,
    condition_ref             text,
    decision_owner_ref        text NOT NULL,
    decision_reason_ref       text NOT NULL,
    decided_at                timestamptz NOT NULL
);
~~~

### Schema mở rộng theo mô hình dữ liệu thật

Một flow có thể xử lý nhiều data categories/recipients; trong thực tế có thể tách thành **mapping tables** thay vì nhân nhiều dòng hoặc ghi một string danh sách. Cần thêm **vendor_subprocessor, finding_history, review_schedule, immutable audit logs và authorization** theo yêu cầu. Đừng để reporting user SELECT toàn evidence stores không cần thiết.

### Tính nhạy cảm của evidence catalog

Chi tiết vendor có vulnerabilities/roles/keys hoặc control gaps là thông tin nhạy cảm của cả hai bên. Lưu **opaque identifiers/evidence refs** và áp **need-to-know, audit access, retention** phù hợp; không chèn report raw hoặc secrets vào bảng metadata.

## 38. SQL truy vấn audit gap, stale evidence và offboarding backlog

~~~sql
-- Data flows chưa có bằng chứng kiểm soát đã kiểm tra.
SELECT
    f.flow_ref,
    f.vendor_service_ref,
    f.data_category_ref,
    f.current_decision_ref
FROM vendor_governance.vendor_data_flow AS f
WHERE NOT EXISTS (
    SELECT 1
    FROM vendor_governance.vendor_control_evidence AS e
    WHERE e.flow_ref = f.flow_ref
      AND e.assurance_state IN (
          'OBSERVED_IN_SCOPED_TEST',
          'INDEPENDENTLY_ASSESSED',
          'VENDOR_ATTESTED'
      )
);

-- Evidences chưa được review hoặc chỉ là cấu hình chưa được test.
SELECT
    flow_ref,
    control_ref,
    evidence_ref,
    assurance_state,
    evidence_scope_ref,
    reviewed_at
FROM vendor_governance.vendor_control_evidence
WHERE reviewed_at IS NULL
   OR assurance_state IN (
       'NOT_VERIFIED',
       'CONFIGURED_NOT_TESTED',
       'UNSUPPORTED'
   );

-- Critical/high findings chưa đóng có bằng chứng phù hợp.
SELECT
    flow_ref,
    finding_ref,
    control_ref,
    severity_ref,
    finding_state,
    action_owner_ref
FROM vendor_governance.vendor_finding
WHERE severity_ref IN ('CRITICAL', 'HIGH')
  AND (
       finding_state <> 'VERIFIED_CLOSED'
       OR closure_evidence_ref IS NULL
  );

-- Copies chưa có disposition confirmation theo scope.
SELECT
    flow_ref,
    copy_ref,
    destination_ref,
    copy_type,
    disposition_state,
    verified_at
FROM vendor_governance.vendor_copy
WHERE disposition_state IN (
    'UNKNOWN',
    'PENDING',
    'PARTIAL',
    'PROVIDER_ATTESTED_ONLY'
)
   OR verified_at IS NULL;

-- Flows chưa được đối chiếu runtime kể từ khi được đăng ký.
SELECT flow_ref, vendor_service_ref, integration_version_ref
FROM vendor_governance.vendor_data_flow
WHERE last_verified_at IS NULL;
~~~

### SQL report không tự kết luận compliance

Không có rows trong query “evidence gap” không chứng minh **control đúng ở mọi nơi**; nó chỉ có nghĩa catalog chứa ít nhất một evidence ở các states đã liệt kê. Cần kiểm **claim-to-evidence mapping theo control, coverage và thời điểm**, không lấy một SOC report để thay evidence toàn bộ controls.

### Không dùng query “age > 90 ngày = stale” không có policy

Thời gian tái đánh giá theo **risk tier, contract, feature change, incident và review policy**. Dùng **reviewDueAt được owner xác nhận** hoặc trigger-driven reassessment; các ngưỡng ví dụ không phải nghĩa vụ mặc định.

## 39. Mã giả: đánh giá Vendor audit theo data-flow và control evidence

~~~text
function evaluateVendorDataFlow(flowRef, requestedActions, actor):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_VENDOR_AUDIT", flowRef)

    flow = trustedDataFlowRegistry.resolve(flowRef)
    vendor = trustedVendorRegistry.resolve(flow.vendorServiceRef)
    if flow is null or vendor is null:
        return RESTRICT("VENDOR_OR_DATA_FLOW_UNKNOWN")

    source = trustedDataCatalog.getCurrentClassification(
        flow.sourceDatasetRefs, flow.sourceSchemaVersionRefs
    )
    purpose = trustedPurposeRegistry.resolveApproved(flow.purposeRefs)
    recipients = trustedRecipientRegistry.resolve(
        flow.vendorRef, flow.subprocessorRefs, flow.regionPolicyRef
    )
    if source.incomplete or purpose.unapproved or recipients.unknown:
        return RESTRICT_AND_REVIEW("DATA_CONTEXT_UNVERIFIED")

    permittedFieldScope = trustedNecessityRegistry.getApprovedProjection(
        flow, purpose, source.dataCategories, recipients
    )
    if permittedFieldScope.isEmptyForRequestedActions:
        return REJECT("NO_NECESSARY_DATA_FIELDS")

    agreement = trustedContractRegistry.getCurrent(flow.contractRef)
    if not agreement.covers(flow.actionsAndDataScope):
        return RESTRICT("CONTRACT_SCOPE_NOT_APPROVED")

    controls = trustedControlRegistry.requiredFor(
        source.classifications, requestedActions,
        flow.tenantPopulation, recipients, vendor.serviceCriticality
    )
    evidence = trustedEvidenceRegistry.getForExactScope(
        flow, vendor.featureVersion, controls
    )
    findings = trustedAuditVerifier.evaluate(
        controls, evidence, syntheticTestResults = flow.testRefs
    )

    if findings.containsUnresolvedGoNoGoControl:
        trustedAuditTrail.recordMetadataOnly(flowRef, "RESTRICT", findings.refs)
        return RESTRICT_WITH_ACTIONS_BLOCKED(findings.restrictedActions)

    allowedActions = intersect(
        requestedActions,
        flow.approvedActionScope,
        contractScope(agreement),
        fieldAndRecipientPolicy(permittedFieldScope, recipients),
        controls.verifiedAllowedActionScope
    )

    residual = trustedRiskModel.assess(
        source, recipients, findings, evidence.coverage
    )
    if not trustedRiskAuthority.canAccept(actor, residual, flow):
        return PENDING_AUTHORIZED_REVIEW("RISK_ACCEPTANCE_REQUIRED")

    decision = trustedAuditRegistry.persistVersionedDecision(
        flowRef, allowedActions, residual,
        findings, evidence.refs, conditions = controls.requiredConditions
    )
    if not decision.persistedAndAudited:
        return RESTRICT("AUDIT_DECISION_PERSIST_FAILED")

    return APPROVAL_ONLY_FOR_SCOPED_ACTIONS(decision.ref)
~~~

### Không chuyển UNKNOWN thành APPROVE

Một trường source chưa phân loại, vendor feature mới chưa có subprocessor mapping hoặc retention của AI summary không rõ **không tự được phép xử lý raw data**. Có thể duyệt **subset đã verify** trong khi giữ feature/action còn lại ở trạng thái RESTRICT; đó là **quyết định theo hành động**, không phải vendor-level bypass.

### Không dùng mô hình điểm để hợp pháp hóa mục đích không được duyệt

Risk score chỉ giúp đánh giá phần tồn dư **sau các điều kiện hợp lệ**. Khi purpose, recipient hoặc contract không được duyệt, không cho qua chỉ vì TLS/mã hóa tốt hoặc vendor có assurance report nổi tiếng.

## 40. Sơ đồ go-live gate và continuous audit

~~~mermaid
flowchart TD
    REQ["Vendor/service/feature request"] --> INVENT["Inventory data, purpose, recipients and copies"]
    INVENT --> CLASS["Source classification + field necessity"]
    CLASS --> RISK["Risk tier + mandatory controls"]
    RISK --> CONTRACT["Contract, DPA/terms, subprocessors and regions"]
    CONTRACT --> EVID["Scope/period-specific evidence and limitations"]
    EVID --> TECH["Synthetic integration tests: payload, IAM, exports, logs"]
    TECH --> DEC{"Required controls and purpose verified?"}
    DEC -->|No| REST["Restrict/reject sensitive actions; assign findings"]
    DEC -->|Yes| ACC{"Residual risk accepted for exact scope?"}
    ACC -->|No| REST
    ACC -->|Yes| DEPLOY["Enable only approved features and fieldsets"]
    DEPLOY --> MON["Monitor schema, OAuth, recipients, vendor events and copies"]
    MON --> CHANGE{"Material change or finding?"}
    CHANGE -->|Yes| RISK
    CHANGE -->|No| MON
    REST --> FIX["Remediation + fresh evidence + reviewed exception"]
    FIX --> EVID
    MON --> EXIT["Exit/return/delete/revoke when purpose ends"]
    EXIT --> PROOF["Per-copy disposition evidence and unresolved scope"]
~~~

### Ba bước không thể gộp

**Design approval** xác nhận lý do/mục đích/bộ trường tối thiểu; **configuration deployment** đưa scopes/policies vào đúng integration; **runtime verification** chứng minh payload, quyền, copy và recipients trong phạm vi thực sự hoạt động đúng. Không báo go-live audit PASS chỉ vì hợp đồng ký xong hoặc OAuth connection thành công.

### Review luôn là theo scope

Nếu connector chỉ có quyền tạo ticket metadata, có thể cho go-live trong scope đó sau khi hoàn tất kiểm chứng, đồng thời **giữ bulk export, AI transcript processing và raw document upload ở trạng thái blocked** cho tới khi có quyết định riêng.

## 41. Continuous monitoring: khi vendor thay đổi sau audit

Audit có hiệu lực phụ thuộc **version của data flow, quyền, vendor feature và evidence**. Một thay đổi nhỏ như thêm column, mở GraphQL field hoặc bật webhook mới có thể làm payload đi ra ngoài khác hợp đồng.

### Trigger và reaction

| Trigger | Rủi ro | Cách phản ứng |
| --- | --- | --- |
| **New source field** | SELECT * hoặc serializer tự xuất cột nhạy cảm | CI contract/field-set gate, reclassify before egress. |
| **OAuth permission expansion** | Vendor đọc rộng hơn use case | Block/review scopes và principals. |
| **New vendor subprocessor** | Recipient/region/retention thay | Risk/legal/privacy impact review. |
| **AI feature enabled** | Prompts/attachments đến model | Feature gate, data-flow/contract update. |
| **New data region** | Replica/support/telemetry location khác | Revalidate restriction/evidence. |
| **Vendor acquisition/restructure** | Processing entity/contract/control changes | Reassess roles, agreements và subprocessors. |
| **Incident/advisory** | Unusual access/copy exposure | Contain relevant actions, request scoped evidence. |
| **Retention settings changed** | Dữ liệu giữ lâu hoặc thiếu xóa | Compare with record-class policy, disable unapproved options. |
| **Vendor staff/export privilege change** | Access mở rộng | IAM review, JIT/role tests. |
| **Data owner/purpose changed** | Existing processing không còn cần | Reduce fields/recipient, revise retention/offboard. |
| **Contract/assurance expired** | Evidence không còn đúng scope/period | Conditional restriction/refresh per risk tier. |
| **Vendor exit initiated** | Old copies và user access còn | Offboarding/disposition tracking. |

### Automation không thay approval

CI hay audit bot có thể **phát hiện schema drift, credential scope thay đổi, evidence đến hạn, new subprocessor hoặc data export bất thường**; nhưng quyết định **hạ nhãn, mở recipient mới hoặc chấp nhận residual risk** cần governance được ủy quyền. Không cho bot tự chuyển UNKNOWN thành APPROVE vì không thấy finding.

### Kiểm soát “scope creep”

Mỗi feature mới nên trả lời lại: **chúng ta còn cần data này không, bộ field ít hơn có đủ không, subprocessor nào nhận, retention/AI processing có thay và có thể tắt riêng tính năng không?** Đây là cách Vendor audit giúp data minimization liên tục, thay vì tăng controls sau khi đã gửi thừa.

## 42. Metrics/KRI cho chương trình Vendor audit

Đo **độ bao phủ data flow, chất lượng bằng chứng, khả năng thực thi controls và lifecycle**, không chỉ số vendor “đã gửi questionnaire”.

| Metric/KRI | Ý nghĩa | Dấu hiệu điều tra |
| --- | --- | --- |
| **Vendor flow inventory coverage** | Vendor integrations có source/feature/purpose/recipient | Shadow SaaS, unowned OAuth app. |
| **Field necessity approval coverage** | Trường thực gửi có reason/owner | Full-entity export, undefined purpose. |
| **Unknown subprocessor/region count** | Onward flows chưa được verify | Data-sharing boundary bị bỏ qua. |
| **Evidence coverage per critical control** | Control có evidence đúng scope/period | SOC report không bao gồm feature. |
| **Vendor-attested-only control share** | Các kết luận chưa có kiểm chứng trực tiếp | Assurance gap cần risk treatment. |
| **Critical findings open** | Go/no-go controls chưa đóng | Sensitive egress vẫn hoạt động. |
| **Excessive OAuth scopes** | Integration có quyền ngoài nhiệm vụ | Least privilege drift. |
| **Forbidden field egress findings** | Actual payload chứa field không duyệt | Serializer/schema/connector drift. |
| **Cross-tenant negative test pass** | Không đọc tenant khác trong các paths đã kiểm | Isolation regression. |
| **Raw payload telemetry findings** | Logs/APM/vendor capture PII/secret | Data copies ngoài primary. |
| **Unapproved AI feature activity** | Prompt/attachment đi tới model ngoài scope | Shadow processing. |
| **Vendor export volumes by category** | Bulk data disclosure surface | Action/recipient misuse. |
| **Copy lineage completeness** | Backups, indexes, DLQ, exports, subprocessor copies | Retention/deletion gap. |
| **Deletion/disposition backlog** | Copies hết purpose chưa xử lý/attested | Vendor cannot purge/hold confusion. |
| **Access revoke verification rate** | Tokens/accounts đã bị vô hiệu thật | Offboarding incomplete. |
| **Evidence refresh overdue** | Reports/config/conditions stale | Existing approval không còn đúng state. |
| **Review trigger response** | Material changes được đánh giá lại | New feature bật trước approval. |
| **Incident cooperation completeness** | Vendor cung cấp data categories/time/affected scope | Không đủ thông tin phản ứng. |
| **Residual risk exceptions aging** | Ngoại lệ kéo dài hoặc mở rộng | Risk acceptance creep. |

### Không biến metrics thành kho PII

Tạo labels theo **vendorRef, serviceRef, dataCategoryRef, controlRef, decisionRef, outcome, severity và time window**; tránh metric labels là email, customer phone hay raw document IDs. Audit reports có thể chứa security posture của vendor nên cần **ACL và retention riêng**.

### “100% vendor audited” không đủ

Một vendor được đánh giá từ năm trước với **feature/region/contract đã đổi** không thể tự giữ PASS cho mọi flow. KPI nên phân biệt **active verified scope, conditional scope, unverified critical controls và outstanding copies**, chứ không chỉ check có report PDF.

## 43. Ma trận kiểm thử Vendor audit theo tình huống

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Vendor SaaS chỉ cần ticket status | Output không chứa address/payment/identity fields. |
| Connector sử dụng SELECT * / full entity | Detect over-sharing, gate/restrict egress. |
| Source thêm identityNumber | Contract/field review bắt trước khi publish. |
| JSON nested path mới xuất hiện trong metadata | UNKNOWN_FIELD/REVIEW_REQUIRED, không auto pass. |
| Vendor có ISO certificate nhưng AI add-on chưa được audit | Không duyệt AI raw-data flow chỉ từ certificate. |
| SOC report không gồm service/region đang dùng | Evidence scope gap được ghi và xử lý. |
| Vendor questionnaire trả “encrypt=true” | Không suy tenant isolation/retention đã PASS. |
| OAuth token chỉ dùng status nhưng có contacts.read.all | Finding excessive permission và remediation. |
| Role user A query tenant B | Deny, log metadata-only; test bằng synthetic records. |
| Vendor support engineer tải toàn bộ workspace | JIT/approval/export scope review. |
| Vendor guest invitation public link | Restrict/treat external sharing theo approved purpose. |
| Admin revoke OAuth token | API calls và sync tiếp tục bị deny sau revoke. |
| Human account deprovision | Không còn read/export ở affected workspaces. |
| Key quản lý bởi khách hàng nhưng app decrypt rộng | Không hạ classification, review KMS grants. |
| Field đã hash email và vendor join với own dataset | Linkability risk review, không auto anonymous. |
| Synthetic canary trong HTTP payload cấm | Không xuất ở vendor receipt/logs trong test scope. |
| Vendor request log chứa bearer header | Raw-token logging finding và remediation. |
| Free text support note có ID document link | Content/attachment classification và controls. |
| Vendor có AI summary mặc định bật | New purpose/recipient/retention review trước send. |
| Model provider/subprocessor mới được thêm | Trigger material change review. |
| External analytics kết nối với CRM | Không có onward export ngoài approved data categories. |
| Vendor data center đúng region, logs sang region khác | Residency/cross-border gap không được bỏ qua. |
| Remote support access từ vùng khác | Review human access location và applicable restrictions. |
| Backup được mã hóa nhưng restore cũ chứa deleted record | Restore current-policy reconciliation test. |
| Vendor soft-delete primary ticket | Không báo all-copies deleted. |
| Search index vẫn trả deleted contact | Deletion/derived copy finding. |
| DLQ/replay giữ event v1 với raw fields | Apply version-aware retention/suppression. |
| Vendor không hỗ trợ granular subject deletion | Critical functional fit review, không mặc định approve. |
| Valid hold áp một case | Chỉ giữ records đúng scope, không giữ toàn tenant vô hạn. |
| Vendor letter “all data deleted” thiếu backup scope | Attested only, limitations còn ghi. |
| Exit đã revoke SSO nhưng export files còn | Offboarding chưa complete, copy backlog. |
| Vendor outage tạo manual CSV workaround | New sharing path cần review/action scope. |
| Vendor incident không có affected record count | Evidence gap và incident cooperation assessment. |
| Repeated reports không có data owner | Không có approval có thẩm quyền cho field necessity. |
| Audit findings high chưa có closure evidence | Không chuyển VERIFIED_CLOSED. |
| Reviewer cấp exception không expiry | Exception governance fail. |
| Partner bulk export trong khi chỉ có READ | Deny/approve EXPORT riêng. |
| CI tests chạy với production PII | Yêu cầu synthetic data và isolation. |
| Vendor pen-test summary ở sản phẩm khác | Không dùng làm evidence cho integration này. |
| Audit report được public share link | Evidence confidentiality finding. |
| Active integration version khác audit manifest | Approval stale, require reassessment. |
| Contract chấm dứt nhưng SaaS trial giữ records | Offboarding/retention finding. |

### Cách tổ chức bộ test

**Governance tests:** ownership, purpose, classification, evidence coverage, risk sign-off. **Technical integration:** payload allowlist, auth/tenant, scopes, errors, logs, export, cache, AI and region. **Lifecycle tests:** correction/delete, backup/restore suppression, offboarding, subprocessor/copy evidence. **Negative tests** phải chủ động kiểm role bị deny và field bị cấm, không chỉ chứng minh approved action chạy thành công.

### Phạm vi không thể quan sát phải được nêu

Ví dụ tổ chức có thể test **connector egress và SaaS APIs** nhưng không truy cập vendor cold storage. Kết luận nên nêu **technical observation cho egress/roles**, **attestation/independent evidence cho internal backups**, và **UNKNOWN nếu thiếu bằng chứng**. Không claim kiểm thử end-to-end toàn bộ vendor chỉ vì synthetic API test PASS.

## 44. Bài tập tình huống: Vendor audit cho nền tảng CRM/support SaaS

Một doanh nghiệp thương mại điện tử sử dụng Spring Boot và PostgreSQL để quản lý nhiều tenant, tích hợp một **CRM/support SaaS (Vendor A)** cho ticket khách hàng. Vendor A có cloud hosting, AI summary add-on, analytics service và một số subprocessors. Bộ phận kinh doanh muốn bật tính năng mới để rút ngắn thời gian xử lý ticket.

### Hạ tầng và data map hiện tại

~~~text
Source systems:
  customer_profile:
    tenantRef, customerRef, contactEmail, contactPhone,
    deliveryAddress, preferences, identityDocumentRef
  orders:
    orderRef, customerRef, status, total, paymentRef,
    internalRiskScore, supportNote
  support_ticket:
    ticketRef, customerRef, category, status, message,
    attachmentRefs, assignedAgentRef, createdAt

Current data labels:
  order.status: INTERNAL / linkable via orderRef
  contactEmail, contactPhone: CONFIDENTIAL
  deliveryAddress: CONFIDENTIAL
  identityDocumentRef: RESTRICTED
  support.message: CONFIDENTIAL / free text; may contain more
  paymentRef: CONFIDENTIAL / linkable payment reference
  internalRiskScore: CONFIDENTIAL / inferred profile

Approved purposes:
  SUPPORT_TICKET_MANAGEMENT
  ORDER_STATUS_REPLY
  CUSTOMER_CONTACT_WHEN_REQUIRED

Proposed integration:
  source: Spring Boot support service
  destination: Vendor A ticketing workspace
  adapter: OAuth API integration
  intended fields:
    ticketRef, category, status, message,
    optional contact relay, order status
  implemented payload:
    full CustomerEntity + OrderEntity + TicketEntity
  OAuth scope:
    contacts.read.all, tickets.read.write, reports.export
  vendor workspace:
    agents across multiple teams
    default external share links enabled

Vendor A products/features:
  ticketing primary data store
  search index and attachment previews
  event activity logs and support diagnostics
  analytics dashboard with CSV export
  optional AI ticket-summary add-on
  backups and regional replicas

Subprocessors and locations:
  B: cloud hosting for primary store
  C: AI model inference for summaries
  D: observability and logging
  primary store: approved region R1
  vendor docs mention remote support region R2
  AI C feature region not yet verified
  logging D retention and region unclear

Documents and evidence:
  vendor security questionnaire states encryption=true
  assurance report covers Vendor A platform but excludes AI add-on
  DPA covers core support SaaS
  subprocessor list was last refreshed before AI feature introduction
  delete API docs describe soft-delete for tickets
  vendor says backups expire according to internal schedule
  no tested procedure for correction/deletion of AI summaries

Observed technical behavior:
  integration serializes full entities to JSON
  test tenant A role can query a cross-tenant ticket by guessed ref
  error telemetry includes synthetic contactPhone marker
  AI toggle is on in default vendor test workspace
  CSV export allows agents to download full contact list
  old webhook retries retain raw ticket messages

Lifecycle events:
  a customer contact correction and deletion request is approved
  vendor claims ticket deleted, but search index shows old summary
  vendor plans to migrate AI processing to another model partner
  business wants to expand sync to identityDocumentRef
  contract renewal and possible vendor exit in next period

Initial proposed decision:
  APPROVE ALL: vendor has encryption and a security report
  ship full entities to reduce development work
  let vendor set default retention
  mark deletion complete when API returns 200
  review new AI partner at next annual audit
~~~

### Yêu cầu thực hành

1. Xây **vendor data-flow inventory** cho source, approved purpose, fields, actions, recipients, regions, vendors B/C/D và copies.
2. Phân loại **source fields và effective payload**, nêu rủi ro của customerRef, contact relay, free text và documentRef.
3. Đánh giá **full-entity serialization, OAuth contacts.read.all/reports.export và agent CSV export** so với necessity.
4. Chỉ rõ **bằng chứng questionnaire, assurance report và DPA** hỗ trợ những controls nào, còn gaps nào.
5. Thiết kế **synthetic tenant A/B test** để xác minh object/tenant-level permissions và egress allowlist.
6. Xem xét việc AI add-on mở **purpose/recipient/region/retention/copy graph** mới; xác định go-live gate.
7. Thiết kế **subprocessor register** có scope cho Vendor B/C/D và remote support.
8. Đánh giá **vendor logs, search index, attachment previews, webhook retries và backups** như những copy độc lập.
9. Xây **correction/deletion workflow** phù hợp primary, index, AI summary, backup và hold.
10. Phân biệt **tính năng được phép tiếp tục** và **tính năng phải RESTRICT/SUSPEND** khi evidence chưa đủ.
11. Lập **finding/owner/severity/condition/closure evidence** cho ít nhất năm vấn đề.
12. Đề xuất **risk-based monitoring và trigger review** thay vì chờ một kỳ audit cố định.
13. Thiết kế **offboarding/contract renewal plan**: return, revoke, deletion, subprocessor và evidence.
14. Xác định các **đường có khả năng rò dữ liệu qua log/exports/AI** cần contain ngay.
15. Viết báo cáo kiểm toán không quá khẳng định: phân biệt **OBSERVED, ATTESTED, UNKNOWN, NOT_VERIFIED**.

## 45. Hướng giải tham khảo cho tình huống

### Bước 1 – Định nghĩa audit scope theo từng luồng

Chia ra: **ticket create/update**, **order-status response**, **contact relay**, **ticket attachment upload**, **AI summary processing**, **CSV export**, **analytics/logging**, **deletion/restore**. Không đưa mọi chức năng vào một quyết định APPROVE chung.

Audit unit gắn **sourceSchemaVersion, Vendor A service/feature version, tenant/workspace, Vendor B/C/D, data category/recipient/region và contract evidence**. Mỗi luồng có own finding/decision và **copy lineage**.

### Bước 2 – Sửa source egress trước khi tăng control vendor

Không gửi full CustomerEntity/OrderEntity/TicketEntity. Tạo **SupportTicketSyncDTO** chỉ chứa ticketRef, category, status, message đã qua owner review và optional contact relay; order-status path chỉ gửi status/approved orderRef. **identityDocumentRef, paymentRef, internalRiskScore, fullAddress** bị cấm theo mục đích ticket thường. Nếu free text thật sự cần, phải đánh giá field/category và khả năng PII/secret trong nội dung.

Thiết kế **explicit projection ở SQL/service mapper**, không SELECT *; **schema/contract tests** phát hiện fields mới trước release. Nếu business sau này cần identityDocumentRef, đó là **new high-risk data flow** phải có purpose/recipient/technical controls/evidence riêng, không tự add field.

### Bước 3 – Thu hẹp IAM và tenant isolation

Thay OAuth read-all-contacts/reports.export bằng **scopes tối thiểu có thể** mà provider hỗ trợ; nếu provider không có quyền đủ hẹp, cân nhắc **scoped API proxy/alternate design hoặc vendor fit review**, không cấp quyền rộng mà thiếu compensating controls. Giới hạn vendor agents theo team/assigned tickets, chặn external share links không duyệt, kiểm role membership/export.

Synthetic tenant A/B test đã thấy cross-tenant access, đây là **serious authorization finding**; hạn/tạm dừng những action liên quan, phối hợp vendor khắc phục và test lại bằng test identities trước khi mở data nhạy cảm. Không dùng production data trong thử nghiệm.

### Bước 4 – Phân biệt bằng chứng vendor với controls thực

**Encryption self-attestation** hỗ trợ claim về encryption nhưng không chứng minh tenant isolation, data minimization, region hoặc xóa. **Assurance report** chỉ bao phủ core platform theo phạm vi, **không chứng minh AI add-on**. **DPA core support** cần đối chiếu với AI use, secondary processing, Vendor C/D và retention; nếu chưa bao gồm, không suy nó tự hợp thức hóa mọi luồng mới.

Ghi **assurance source, period, service/feature exclusions, deviations và customer responsibility**. Những gì chưa test hoặc chưa có evidence phải ghi **NOT_VERIFIED/UNKNOWN**, không PASS.

### Bước 5 – Dừng hoặc hạn chế các luồng rủi ro cao

Một quyết định tham khảo là **RESTRICT/SUSPEND full-entity sync và cross-tenant data access** cho đến khi khắc phục. **RESTRICT AI raw-ticket summary và identityDocumentRef sync** vì purpose/subprocessor/region/retention/technical path chưa được duyệt. Có thể **APPROVE_WITH_CONDITIONS một ticket metadata-only flow** khi đã xác minh object/tenant enforcement, connector allowlist, quyền và đúng terms; nếu chưa verify điều kiện thiết yếu thì chưa go-live.

### Bước 6 – Đóng gaps ở vendor copies và subprocessors

Map Vendor B/C/D theo **data fields/categories, purpose, processing location, remote access, contract/notification mechanism, retention và deletion capability**. Kiểm raw ticket trong **search index, attachment preview, AI prompt/output, observability D, webhook retry/DLQ, CSV exports, cold backup**. Primary deletion chưa đủ nếu các copies vẫn có thể được search/phục vụ.

### Bước 7 – Xử lý correction/deletion có kết quả trung thực

Khi contact bị sửa/xóa theo quyết định có thẩm quyền, propagation phải tìm đúng records ở Vendor A và các downstream copies, áp **current restriction/correction** cho index/AI summary/exports có thể update; backup/hold theo vòng đời riêng và restore suppression khi cần. Vendor delete API trả 200 chỉ chứng minh **request được phản hồi theo API semantics**, chưa phải evidence đã xóa mọi copy. Ghi **PENDING_VENDOR_ATTESTATION/PARTIAL_VERIFIED/UNKNOWN_BACKUP_SCOPE** khi phù hợp.

### Bước 8 – Kiểm soát logs và sự cố có thể đã xảy ra

Synthetic phone marker trong telemetry cho thấy **payload data có đường đi tới log/observability**; yêu cầu containment, giảm raw capture, xét data region/vendor D/retention và quét các bản log liên quan theo quyền. Không đưa raw contact vào audit ticket. Việc user A đọc ticket B từ synthetic test là **control failure**, cần đánh giá có khả năng ảnh hưởng dữ liệu thật và trigger incident process theo evidence.

### Bước 9 – Bằng chứng hoàn thành và quyết định

Để mở ticket status flow, cần **approved field contract, revised scopes/roles, tenant negative tests PASS, vendor terms/recipient map, verified egress, log sanitization test, export controls và copy/retention plan**. Những câu trả lời của vendor chưa thể tự kiểm cần **assurance state và limitations**; residual risk nếu có phải được chấp nhận đúng thẩm quyền/scope/hạn.

### Bước 10 – Continuous review và exit plan

Tạo triggers cho **new source field, vendor AI partner, retention/location change, OAuth expansion, incident và subject requests**. Chuẩn bị **export/return có contract, revoke OAuth/SSO/guest, xóa primary/index/exports và đối soát backup/subprocessor copies** khi kết thúc hợp tác. Không chờ hợp đồng hết hạn mới phát hiện vendor không có cơ chế trả/xóa dữ liệu.

### Báo cáo ra quyết định ví dụ

| Luồng/action | Decision tham khảo | Điều kiện/giới hạn |
| --- | --- | --- |
| **Ticket metadata-only sync** | CONDITIONAL | Chỉ sau IAM/tenant/payload checks, không nhận raw profile. |
| **Order-status update** | CONDITIONAL | Narrow fields, scoped record/recipient, no full entity. |
| **Raw full-entity customer sync** | RESTRICT | Thay mapper/source projection và review necessity. |
| **Bulk contact CSV export** | RESTRICT | Cấp EXPORT riêng, volume/approval/audit/recipient. |
| **AI summary trên raw tickets** | SUSPEND/RESTRICT | Vendor C/region/purpose/training/retention and ACL gap. |
| **IdentityDocumentRef sharing** | REJECT for current purpose | Phải tạo request/purpose khác nếu có căn cứ. |
| **Cross-tenant ticket read** | BLOCK until fixed | Verify root cause và negative tests. |
| **Primary ticket deletion** | PARTIAL evidence | Không đồng nghĩa search/AI/backups đã xóa. |

Đây là **hướng giải thiết kế**, không phải quyết định pháp lý hoặc security acceptance cho một vendor có thật. Người có thẩm quyền cần đánh giá **evidence thực và obligations applicable** trước khi dùng trong sản phẩm.

## 46. Anti-pattern và sai lầm phổ biến trong Vendor audit

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Vendor có chứng chỉ nên APPROVE mọi feature | Scope của chứng chỉ có giới hạn | Map service/feature/period và customer controls. |
| Questionnaire toàn “Yes” là bằng chứng | Self-attestation không chứng minh runtime | Yêu cầu evidence/case-specific tests. |
| Chỉ audit một lần lúc procurement | Data flow, feature, region và terms có thể thay | Event-driven/periodic monitoring theo risk. |
| Audit theo brand thay vì integration | Cùng vendor có nhiều sản phẩm/recipients | Scope theo service, workspace, feature và flow. |
| Không xác định data owner | Không ai phê duyệt field necessity | Gắn owner, purpose, action và evidence. |
| Data classification chỉ ở cấp database | Field RESTRICTED trong bảng hỗn hợp bị bỏ qua | Field/JSON/record class inventory. |
| “Mã hóa” là đủ để chia sẻ mọi dữ liệu | Vendor vẫn có plaintext/decrypt | Minimize first + IAM/key/recipient review. |
| Chỉ xét contract mà không test payload | SDK/serializer vẫn gửi full entity | Synthetic egress và exact field-set tests. |
| OAuth scope read-all cho tiện | Access nhiều hơn tác vụ cần | Least privilege/scoped proxy/vendor-fit review. |
| Role có READ thì có EXPORT | Bulk export có rủi ro khác | Action-specific export controls. |
| Được đọc một ticket nên được đọc tenant | Tenant/record ownership không được enforce | Negative tenant tests, scoped role. |
| Client-supplied tenantRef là trusted | Người gọi có thể giả mạo | Server-side trusted authorization. |
| Hash contactEmail nghĩa là anonymous | Dễ dò/link với vendor dataset | Linkability/privacy risk review. |
| UI masking đã bảo vệ primary store | Admin/exports/backups còn raw | Source minimization + effective access tests. |
| Data ở approved region là mọi processing ở đó | Logs/AI/remote access/backup có thể khác | Map mọi access/copy location. |
| SaaS vendor được duyệt tức AI add-on được duyệt | Model provider/purpose/retention mới | Separate feature & subprocessor review. |
| Chỉ giữ danh sách vendor, bỏ subprocessors | Onward data recipients không được đánh giá | Versioned onward sharing register. |
| Vendor staff support không tính là data transfer | Remote access là một processing path | Human access/location/JIT review. |
| Không có incident log = không incident | Có thể thiếu visibility | Evidence coverage/limitations rõ. |
| DPA có điều khoản delete = data đã xóa | Contract không chứng minh execution | Per-store deletion and attestation evidence. |
| API delete 200 = all copies gone | Search, cache, backup, DLQ vẫn còn | Copy-level lifecycle & restore suppression. |
| Revoke OAuth xong là offboard xong | Vendor có historical data/exports | Return/delete/backup/subprocessor workflow. |
| Giữ backup vô hạn “để an toàn” | Vượt mục đích và tăng rủi ro | Record-class retention, scoped holds. |
| Xóa full backup để xóa một subject | Có thể phá recovery/records khác | Scoped decision and backup reconciliation. |
| Audit logs luôn được giữ vô hạn | Logs có PII/secret và copies | Minimized event schema, approved retention. |
| Ping vendor không thấy trả lời thì auto PASS | Critical gaps vẫn tồn tại | UNKNOWN/RESTRICT và assigned follow-up. |
| Self-scanning vendor không xin phép | Có thể trái ủy quyền/thỏa thuận | Permissioned synthetic tests and attestation. |
| Use production customer samples để audit | Tạo egress/leak mới | Synthetic canaries và controlled evidence. |
| Đưa SOC report vào public issue | Có thể lộ security posture/vendor confidential | Restricted evidence store. |
| Chỉ xem score, bỏ mandatory control failures | Critical purpose/tenant gap bị “bù điểm” | Go/no-go controls independent from score. |
| APPROVE_WITH_CONDITIONS nhưng không enforce | Raw actions vẫn chạy | Feature/action scopes và technical gate. |
| Một exception dùng cho mọi tenant | Risk acceptance quá rộng | Principal/service/category/expiry-specific. |
| Finding closed vì vendor nói fixed | Không có test/control evidence mới | Closure criteria và retest/attestation. |
| Data map chỉ có primary DB | Search/AI/telemetry/backups bị bỏ sót | Derived copy lineage and retention. |
| Source correction không đến vendor AI summary | Old information tiếp tục được phục vụ | Propagation and reindexing/deletion plan. |
| Chỉ định một chu kỳ audit bất biến | Material change xảy ra bất cứ lúc nào | Risk-based + event-triggered review. |
| Không có exit plan trước go-live | Vendor có thể khóa dữ liệu hoặc không hỗ trợ purge | Test data portability/deletion early. |
| Vendor support test là permission to pentest | Có thể vượt phạm vi cho phép | Written test authorization/scope. |
| Không biết physical backup erasure nhưng báo verified | Đánh đồng attestation với observation | Separate evidence state and limitations. |
| Security pass = legal basis pass | Hai nhóm quyết định khác nhau | Privacy/legal review theo applicable purpose. |
| Chỉ dùng tên vendor trong metrics | Không theo service/data flow/feature drift | Opaque flowRefs và per-control coverage. |

## 47. Checklist tự đánh giá cho một Vendor audit

- Tôi xác định đúng **vendor, pháp nhân, service, feature, tenant, integration và phiên bản** cần audit?
- Tôi phân biệt **vendor audit, security due diligence, DPA review, technical integration test và exit audit**?
- Tôi đã lập **source→projection→vendor→subprocessor→copy→deletion data map**?
- Tôi xác định **data categories, sensitivity, linkability, purpose, record class và owner**?
- Tôi hiểu phân loại **field và free text/attachment** thay vì chỉ gắn nhãn toàn database?
- Tôi chứng minh **từng field cần thiết với task/recipient**, không chấp nhận full entity vì dễ tích hợp?
- Tôi đã xét **precision, population, volume, time window và recipient** của data sharing?
- Một field documentRef/presigned link có được xem là **khả năng truy cập nội dung nhạy cảm**?
- Tôi kiểm tra **READ, SEARCH, EXPORT, SHARE, AI_PROCESS, BACKUP, DELETE** như những actions khác nhau?
- Tôi có **field contract version và allowed output paths** cho API/webhook/ETL?
- Tôi có **owner phê duyệt purpose và data necessity** độc lập với developer integration?
- Tôi biết **liên hệ giữa risk tier, inherent risk, controls/evidence và residual risk**?
- Tôi không dùng **một điểm thấp** để bù cho unapproved purpose hoặc mandatory control fail?
- Tôi hiểu **SOC/ISO/pentest report** có service, period, exception và CUEC/scope limitations?
- Tôi phân biệt **VENDOR_ATTESTED, OBSERVED, INDEPENDENTLY_ASSESSED, NOT_VERIFIED**?
- Tôi không biến một self-attestation **encryption=true** thành PASS cho mọi data controls?
- DPA/SOW/terms đã nêu đúng **categories, processing operations, purpose, recipient, onward sharing, incident, exit**?
- Tôi không bịa **thời hạn thông báo/retention pháp lý chung** nếu chưa rõ jurisdiction/contract?
- Tôi có **subprocessor inventory** cho những flows/features đang hoạt động?
- Khi có new AI add-on/model provider, tôi có **reassessment purpose/region/retention/recipient**?
- Tôi đã xét **primary/backup/telemetry/AI/remote support locations**, không chỉ hosting region?
- IAM/OAuth có **least privilege, tenant isolation, field/action-level restrictions và revoke**?
- Tôi đã thử **synthetic tenant A/B** và denied roles trong phạm vi được phép?
- Tôi biết **vendor có RBAC** nhưng customer connector có thể cấp scopes quá rộng?
- Tôi đã kiểm **KMS/key custody, decrypt grants, backups, plaintext logs**, không chỉ TLS?
- Tôi ưu tiên **omit/project** trước khi gửi; masking/tokenization không tự hạ source classification?
- Tôi có kiểm **headers, URLs, free text, attachments, JSON paths và serializer drift**?
- Tôi biết **log/APM/error tracking/search index/AI transcript/DLQ** là bản sao dữ liệu?
- Tôi đã kiểm **raw response logging, debugging, webhook retry và DLQ retention**?
- Vendor có **data map cho primary, derived, search, cache, exports, backups, versions và subprocessors**?
- Retention dựa **record class/purpose/trigger/valid hold**, không chỉ sensitivity level?
- Vendor có thể hỗ trợ **access/correction/deletion/restriction** đúng record scope?
- Tôi hiểu **delete API success** không tự xác minh mọi backup/copy đã xóa?
- Restore process có **apply current deletion/correction/labels/access restrictions** trước phục vụ?
- Có **incident response/cooperation process** và thông tin affected data scope phù hợp?
- Tôi không suy **absence of logs = no access**?
- Business continuity/vendor fallback có **narrow data contracts**, không chia full DB khi khẩn cấp?
- Offboarding có **data return, credential/SSO revoke, copy disposition và subprocessor follow-up**?
- Evidence manifest ghi **claim, exact service/feature/period, evidence type, assurance và limitations**?
- Audit finding có **controlRef, affected categories, severity, owner, action, closure evidence**?
- Một **APPROVE_WITH_CONDITIONS** có quyền được giới hạn và enforced ở runtime?
- Critical UNKNOWN gây **RESTRICT/REVIEW**, không mặc định PASS?
- Review triggers bao gồm **new field, scope, AI, subprocessor, region, incident, retention và contract change**?
- Tôi có metrics theo **flows/field necessity/evidence coverage/permission drift/copy backlog**, không chỉ số PDF audit?
- Tôi không gửi **PII, secrets hoặc confidential vendor reports** vào test/log/issue không được duyệt?
- Tôi có thể chỉ ra **điều đã quan sát, điều vendor attested, phần còn UNKNOWN** trong report cuối?
- Tôi có thể giải thích **vì sao một vendor được phép xử lý status metadata nhưng không được phép nhận raw identity documents**?

## 48. Kết quả học tập và bộ hồ sơ Vendor audit tối thiểu

Một nhóm triển khai Vendor audit phục vụ **Security Data Protection – Classification & Minimization** nên có ít nhất bốn nhóm artifact:

1. **Vendor data-flow inventory và field necessity matrix:** vendor/service/feature, source category và labels, purpose/action, fields/records, tenants, recipients/subprocessors/regions, copy lineage.
2. **Contract/assurance/evidence register:** DPA/SOW, control requirements, independent assurance scope, configuration/technical test results, claims/limitations, evidence review periods.
3. **Policy/decision/finding records:** risk tier/inherent và residual risk, go/no-go controls, APPROVE/CONDITIONAL/RESTRICT/REJECT/SUSPEND scope, owners, remediation/exception/expiry và closure evidence.
4. **Runtime/lifecycle/exit verification:** actual egress payload, IAM/OAuth roles, data location/log/AI/backup, retention/correction/deletion/restore tests, continuous monitoring, data return và offboarding disposition.

Nếu thiếu **(1)**, không biết vendor thực sự nhận gì; nếu thiếu **(2)**, dễ suy một chứng chỉ đáp ứng mọi control; nếu thiếu **(3)**, findings không chuyển thành giới hạn quyền thực tế; nếu thiếu **(4)**, dữ liệu có thể tiếp tục tồn tại hoặc bị dùng sai sau khi policy và hợp đồng đã được duyệt.

### Kết quả học tập mong đợi

Người học có thể **xác định phạm vi Vendor audit theo từng luồng dữ liệu**, đọc và đối chiếu classification với purpose/recipient, vẽ lineage qua vendor và subprocessors, đánh giá **necessity/minimization, IAM, encryption, masking, telemetry, region, retention, deletion, backup/restore, incident response và offboarding**, phân biệt **tự khai, hợp đồng, báo cáo bảo đảm và test kỹ thuật**, đồng thời xây dựng **policy YAML, evidence manifest JSON, SQL audit catalog, decision pseudocode, Mermaid approval workflow, ma trận kiểm thử, metrics/KRI và case study** để đưa ra kết luận có bằng chứng và giới hạn rõ ràng.

**Kết luận:** Vendor audit không phải việc điền bảng câu hỏi một lần hoặc sưu tầm chứng chỉ. Nó là một **vòng kiểm soát dữ liệu theo quan hệ và thời điểm**, bắt đầu bằng **giảm tối đa dữ liệu cần gửi**, tiếp tục bằng **kiểm chứng quyền, mục đích, bên nhận, các bản sao và bằng chứng**, và kết thúc bằng **theo dõi thay đổi, xử lý nghĩa vụ vòng đời và offboarding có thể đối soát**. Mỗi luồng cần trả lời được: **đúng dữ liệu, đúng người nhận, đúng mục đích, đúng phạm vi và đúng thời hạn có thể kiểm chứng**.
