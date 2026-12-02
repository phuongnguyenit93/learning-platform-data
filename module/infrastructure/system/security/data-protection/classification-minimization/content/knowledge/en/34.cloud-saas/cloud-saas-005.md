# SaaS data map: lập bản đồ dữ liệu xuyên dịch vụ Cloud và SaaS

## 1. SaaS data map là gì?

**SaaS data map** là một bản đồ có cấu trúc mô tả **dữ liệu nào được thu thập, xử lý, lưu trữ, biến đổi và chia sẻ qua các dịch vụ Software-as-a-Service (SaaS)**; bản đồ liên kết **nguồn, tài sản dữ liệu, loại dữ liệu, người/chủ thể liên quan, mục đích, vai trò bên xử lý, luồng vào/ra, khu vực, quyền truy cập, bản sao, lịch giữ và đường xóa**. Nó không chỉ là danh sách các tài khoản SaaS đang trả phí.

Trong chương **Cloud và SaaS** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, SaaS data map là công cụ nối các hoạt động **kiểm kê, phân loại và gắn nhãn nhạy cảm, xác định mục đích và hạn mức sử dụng, masking, minimization, retention, deletion, bảo vệ log, bản sao, dữ liệu thử nghiệm** thành một cái nhìn xuyên nhà cung cấp. Một doanh nghiệp có thể tự kiểm soát dữ liệu trong ứng dụng của mình, nhưng sau khi đồng bộ qua CRM, helpdesk, marketing automation, analytics, AI assistant, cloud drive hoặc webhook của đối tác, **số nơi tồn tại dữ liệu, chủ thể có thể truy cập và trách nhiệm xóa** thường thay đổi đáng kể.

**Ví dụ:** một nền tảng bán hàng lưu đơn trong PostgreSQL; đồng bộ thông tin liên hệ sang CRM SaaS, tạo ticket ở helpdesk, gửi email bằng nền tảng marketing, chuyển event tới analytics và xuất CSV sang cloud drive. Nếu data map chỉ ghi **“PostgreSQL chứa customer data”**, hệ không biết **CRM có trường nào, ai có quyền export, webhooks tới đâu, attachment tồn tại ở vendor nào hoặc làm sao xóa bản copy khỏi SaaS**.

> **Nguyên tắc:** Mỗi đường dữ liệu cần trả lời được **dữ liệu gì, của ai, vì mục đích nào, theo điều kiện nào, từ đâu tới đâu, ai nhận, ở khu vực nào, qua cơ chế nào, giữ bao lâu, có bản sao gì và xóa/kiểm chứng thế nào**. Nếu một chiều chưa biết, ghi **UNKNOWN và owner cần xác minh**, không tự suy đoán từ nhãn “SaaS an toàn”.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **SaaS inventory, data map, data flow diagram, ROPA/processing record, data lineage và access map**.
2. Khảo sát **sanctioned SaaS, shadow SaaS, marketplace apps, connectors, OAuth grants, API keys, webhooks, exports và sub-processors**.
3. Thiết kế mô hình **app → tenant/account → data asset → data category/field → purpose → processing activity → flow → recipient → copy → lifecycle**.
4. Lập **purpose-to-field và sharing-minimization matrix** để phát hiện over-collection/over-sharing.
5. Xác định **bên quyết định mục đích, bên xử lý, bên nhận tiếp theo**, các vị trí lưu trữ/chuyển tiếp và giới hạn khả năng quan sát.
6. Theo dõi **SSO/SCIM, role/group, OAuth scopes, external sharing, service accounts, key access, DLP, CASB/SSPM** theo quyền và ranh giới.
7. Thiết kế **retention, deletion propagation, backups, exports, ticket attachments, logs, AI training/inference copies** xuyên SaaS.
8. Tạo **data map template YAML/JSON, ví dụ SQL, Java/ETL, Mermaid, kiểm thử Gherkin**, cùng runbook và KPI.
9. Quản trị **changes, evidence freshness, unknown flows và incident response** mà không giả định một bản đồ tĩnh luôn đúng.

## 2. Vì sao SaaS data map khó hơn sơ đồ hệ thống nội bộ?

Với một hệ tự phát triển, đội kỹ thuật thường có quyền đọc code, database schema và logs. Với SaaS, dữ liệu được xử lý qua **UI, automation rules, extensions, internal vendor services và sub-processors**; nhiều lớp không có source code hay telemetry chi tiết cho khách hàng. Cùng một bản ghi có thể đi qua **account của tổ chức, workspace thử nghiệm, integration account, vendor backup, external shared drive và máy nhân viên**.

| Câu hỏi | Khi tự quản ứng dụng | Khi dùng SaaS |
| --- | --- | --- |
| Ai thiết kế schema? | Có thể thấy migration/source. | Vendor schema và custom fields, plan/version thay đổi. |
| Ai kiểm soát database? | Đội vận hành/internal cloud. | Vendor; khách hàng có thể chỉ thấy UI/API/export. |
| Ai truy cập dữ liệu? | IAM/DB/API roles nội bộ. | SaaS roles, vendor admins, subcontractors, OAuth integrations. |
| Luồng dữ liệu? | API/events/DB logs có thể quan sát. | Native connectors, webhooks, email sync, browser extensions. |
| Nơi lưu? | Account/region đã cấu hình. | Region, backup, sub-processors, support access có thể khác. |
| Xóa? | Xây pipeline nội bộ. | API soft delete, recycle bin, vendor retention, backups và contract. |
| Evidence? | Query, audit và object versions. | Vendor documentation/contract, account settings, audit exports, attestations. |

### Đừng xem danh sách SaaS là data map

Một dòng **“CRM A – owner: Sales – 100 users”** chỉ là **app inventory**. Data map cần thêm **contacts.name/phone, origin từ checkout, mục đích sales follow-up, đối tượng được đồng bộ, role được đọc/export, workflow gửi marketing, region, retention và deletion path**.

### Không nhầm risk inventory với luồng dữ liệu

“App có SOC 2” hoặc “SaaS có encryption” là thông tin **control/evidence**, không mô tả **dữ liệu nào rời hệ, có cần thiết không, chuyển tới ai hay giữ bao lâu**. Chứng nhận vendor có ích nhưng không thay asset/field-level mapping.

## 3. Phân biệt các artifact quản trị

| Artifact | Trả lời câu hỏi | Đóng góp vào SaaS data map |
| --- | --- | --- |
| **SaaS application inventory** | Ứng dụng/workspace nào đang dùng, owner và hợp đồng? | Danh sách nodes, account/tenant refs. |
| **Data inventory/catalog** | Có những tài sản, trường và nhãn nào? | Data assets và data category registry. |
| **Data flow diagram (DFD)** | Dữ liệu đi từ đâu đến đâu qua ranh giới nào? | Flows, transform, recipients, interfaces. |
| **Processing record/ROPA** | Mục đích, bên xử lý, loại dữ liệu, đối tượng, retention? | Processing activities và governance decisions. |
| **Data lineage** | Dataset/field dẫn xuất từ nguồn nào, theo bước nào? | Provenance, deletion, quality impact. |
| **Identity/access map** | Actor/workload nào có quyền đọc/export/admin? | Access principals, OAuth scopes và risk. |
| **Copy/retention map** | Dữ liệu còn ở đâu và khi nào hết hạn? | Exports, recycle bins, backups, downstream. |
| **Vendor/subprocessor register** | Nhà cung cấp và bên nhận tiếp theo? | Recipient chain và trách nhiệm. |
| **Incident map** | Những assets/recipients nào có thể đã bị ảnh hưởng? | Impact analysis và notification paths. |

Một mô hình lý tưởng **liên kết các artifact bằng ID**, không buộc đội ngũ lặp nguyên văn mô tả của từng vendor trong hàng chục bảng. SaaS data map có thể là **graph/registry + views theo purpose, tenant, sensitivity, vendor, region hoặc retention**.

## 4. Một bản đồ cần ít nhất những chiều nào?

### 4.1. Từ business đến data element

1. **Business process:** checkout, support, recruitment, payroll, marketing, analytics.
2. **Processing activity/purpose:** lý do dùng dữ liệu, giới hạn sử dụng.
3. **Source asset:** hệ sinh dữ liệu và data owner.
4. **Subject/category:** khách, nhân viên, ứng viên, đối tác, người liên hệ của bên thứ ba.
5. **Field/data category:** email, phone, address, ticket body, contract PDF, telemetry, token.
6. **Classification:** Public/Internal/Confidential/Restricted hoặc nhãn nội bộ.
7. **Necessity:** required, conditional, derived, prohibited cho mỗi purpose.

### 4.2. Từ cloud boundary đến lifecycle

8. **SaaS application/workspace/tenant:** vendor, product, account ID, environment, sandbox.
9. **Integration/channel:** API, SCIM, OAuth, native connector, webhook, SFTP, CSV/email, browser.
10. **Recipient/controller/processor roles:** entity, contract, vendor access, onward sharing.
11. **Geography:** approved processing region, backup/support/subprocessor locations khi biết.
12. **Access principal:** user group, admin, service account, OAuth client, integration credential.
13. **Storage/derived copies:** CRM records, search, attachments, logs, exports, AI embedding, backups.
14. **Retention/deletion:** schedule, trigger, tombstone, restore guard, vendor acknowledgment.
15. **Evidence and freshness:** discovery source, timestamp, confidence, last review, unknowns.
16. **Change/incident ownership:** người phê duyệt, người vận hành, escalations và remediation.

### Ba mức chi tiết

| Mức | Câu trả lời | Khi sử dụng |
| --- | --- | --- |
| **L0 – hệ thống** | Hệ nào trao đổi dữ liệu với hệ nào? | Executive review, scoping ban đầu. |
| **L1 – asset/category** | Loại dữ liệu, purpose, recipient và region trên mỗi flow? | Privacy/security assessment, data owner review. |
| **L2 – field/record scope** | Field nào, row/tenant nào, retention và transform cụ thể? | Implement data minimization, DLP, DSAR/deletion và audit test. |

Không nhất thiết mọi flow đều vẽ **mỗi row cá nhân**, nhưng luồng chứa dữ liệu nhạy cảm/rủi ro cao phải có đủ **L2 schema/field contract và rules** để kiểm thử enforcement.

## 5. Sơ đồ tổng thể: hệ thống nguồn và SaaS downstream

~~~mermaid
flowchart LR
    U["Khách hàng / nhân viên"] --> APP["Ứng dụng nghiệp vụ"]
    APP --> DB[("DB nguồn nội bộ")]
    DB --> MAP["Approved data export / integration gateway"]
    MAP --> CRM[("CRM SaaS workspace")]
    MAP --> HELP[("Helpdesk SaaS")]
    MAP --> ANA[("Analytics SaaS")]
    MAP --> MAIL["Email / notification SaaS"]
    CRM --> AUTO["Native automation / marketplace app"]
    HELP --> TICKET[("Ticket attachments / search")]
    ANA --> BI[("Reports / exported dashboards")]
    AUTO --> EXT["Third-party recipient"]
    TICKET --> VBACK[("Vendor copies / backups")]
    BI --> SHARE["External shared link"]
    CRM -. "Config, audit, deletion" .-> GOV["Governance / SaaS data map"]
    HELP -. "Config, audit, deletion" .-> GOV
    ANA -. "Config, audit, deletion" .-> GOV
    MAIL -. "Config, audit, deletion" .-> GOV
    GOV --> POL[("Purpose, classification, access, retention policies")]
~~~

**Đường nét đứt không có nghĩa các SaaS tự cung cấp đầy đủ telemetry.** Mức quan sát có thể chỉ tới **API logs, vendor audit events, tenant configuration và tài liệu/hợp đồng**; vendor internal replication hoặc downstream downloads đôi khi chỉ biết dưới dạng **confirmed/declared/unknown**.

### Sơ đồ phải thể hiện copy ngoài API chính

Một integration có thể gửi **customer.email** tới CRM qua API, sau đó **user xuất CSV**, hoặc CRM gửi vào automation app qua marketplace. Nếu chỉ vẽ đường **APP → CRM**, sẽ bỏ các bản sao quan trọng trong đánh giá retention và incident.

## 6. Phạm vi: sanctioned SaaS, shadow IT và tenant phụ

SaaS data map ban đầu thường thiếu ứng dụng không có trong IT procurement:

- **Ứng dụng được phê duyệt:** CRM, HRIS, helpdesk, project management, cloud drive, sales engagement.
- **App do nhóm tự đăng ký:** workspace thử nghiệm với thẻ cá nhân; startup trial; freemium.
- **Marketplace extensions:** plugin CRM, browser extension, automation bots, calendar sync.
- **External identities:** user dùng email công ty trên dịch vụ bên ngoài; guest được mời vào workspace của vendor/partner.
- **Personal SaaS drive/email:** file xuất từ production được chia sẻ tới tài khoản cá nhân.
- **Service accounts:** integrations chạy không gắn với nhân viên hiện tại; API token cũ không được thu hồi.
- **AI SaaS:** chatbot, transcription, summarization, prompt log, document ingestion.
- **Subsidiary/partner workspaces:** cùng vendor nhưng thuộc tenant khác, governance khác.

### Không đòi quyền xem mọi tài khoản cá nhân

Discovery shadow SaaS phải tuân thủ **quyền truy cập, quy trình nhân sự, pháp luật và chính sách nội bộ**. Nguồn có thể là **approved procurement, IdP SSO/OAuth inventory, CASB/SSPM, managed network proxy, endpoint management, finance/vendor spend hoặc employee attestation** trong phạm vi được phép. Không tự giả định được phép đọc nội dung tài khoản riêng tư của nhân viên.

### Shadow SaaS chưa quan sát được không phải “không tồn tại”

Một mạng nội bộ không thấy traffic vì **mobile network hoặc direct cloud-to-cloud integration**. Data map phải có **coverage gap**, không kết luận “chỉ có 12 SaaS” nếu chỉ dựa vào SSO catalog. Cần nhiều nguồn discovery và ghi confidence.

## 7. Actor, bên xử lý và ranh giới trách nhiệm

Tổ chức có thể **quyết định mục đích và phương tiện xử lý** cho một quy trình, vendor xử lý theo hợp đồng; nhưng vai trò cụ thể (controller/processor/joint roles hoặc khái niệm tương đương) **phụ thuộc luật, hợp đồng, thực tế vận hành và dịch vụ**. Không suy một nhãn cố định cho toàn bộ vendor trong mọi activity.

| Thành phần | Câu hỏi cần ghi trên map |
| --- | --- |
| **Business/data owner** | Ai định nghĩa purpose, field necessity, retention và yêu cầu deletion? |
| **SaaS tenant admin** | Ai cấu hình RBAC, integrations, exports, guests và data residency? |
| **Vendor/service provider** | Vendor nhận trường gì, để làm gì, có quyền support access hay reuse gì? |
| **Subprocessor** | Bên tiếp theo tham gia lưu trữ/processing/AI/analytics/bảo trì ở đâu? |
| **Partner/recipient** | Ai nhận bản xuất/chia sẻ, có quyền onward sharing không? |
| **Individual user/guest** | User hoặc guest nào có thể view, download, export hay forward? |
| **Automation/workload** | Token nào đồng bộ dữ liệu, scope, identity, owner và expiry? |
| **Privacy/security/IT** | Ai duyệt change, kiểm thử, review vendor và xử lý sự cố? |

### Vendor contract không thay bản đồ thực tế

Hợp đồng có thể nói **data processed only for support**, nhưng một admin lại bật **AI summary integration** gửi ticket text tới provider khác. Cần **runtime configuration, discovery evidence và contract alignment**, không chỉ lưu link chính sách vendor.

### Thực tế xử lý có thể khác tài liệu

Một dịch vụ chỉ công bố “US region” cho primary storage, nhưng **support routing, CDN, diagnostics, backup hoặc subprocessor** có thể có điều kiện khác. Data map ghi **region theo từng activity/asset khi khả dụng**, và nơi không xác minh được thì ghi **declared/unknown**, không đoán địa chỉ datacenter.

## 8. Phân loại và data minimization qua SaaS

Mức phân loại **không hạ xuống chỉ vì dữ liệu đã sang SaaS hoặc được mã hóa**. Bản sao CRM có email/phone vẫn là dữ liệu cần kiểm soát; một report chỉ có tổng số đơn có thể có độ nhạy cảm thấp hơn nếu đã qua đánh giá small-cell/linkability.

| Data category | Ví dụ | Rủi ro khi sang SaaS | Hướng tối thiểu |
| --- | --- | --- | --- |
| **Contact PII** | Email, phone, home address. | Bulk export, marketing reuse, guest access. | Field allowlist theo use case; masking/restricted reveal. |
| **Customer behavior** | Clickstream, purchase history, churn risk. | Profiling, linkability, purpose creep. | Aggregate/short window, purpose/region separation. |
| **Free-text ticket** | Chat, notes, logs, attachment. | Secret/third-party PII ẩn trong nội dung. | Redaction, minimal context, restricted AI integrations. |
| **Payment/financial refs** | Payment token/reference, invoice. | Lộ dữ liệu giao dịch, correlation. | Chia ít reference cần thiết, không xuất raw secret. |
| **Employee/HR data** | Salary, evaluations, attendance. | Nội dung nhạy cảm, role/admin broad. | Separate HR tenant/scope và field-based access. |
| **Credentials/secrets** | OAuth token, API key, private key. | Vendor/plugin có thể thực hiện nhiều thao tác. | Secret manager/scoped credentials; không copy vào ticket. |
| **Operational metadata** | User activity, IP, ticket timestamps. | Có thể nhận diện người/nhóm. | Purpose-bound logs, short retention, restricted exports. |
| **Derived analytics/AI** | Embedding, sentiment, lead score. | Có thể suy thông tin và tái định danh. | Model/data lineage, output/scoring scope, retention. |

### Principle of “necessary at destination”

Không đủ để một field **cần tại nguồn**. SaaS destination phải chứng minh **vì sao nó cần field đó**. Helpdesk có thể cần **order_ref + issue category** thay vì **full payment card details**; hệ gửi email có thể cần **recipient contact + template ref** chứ không cần **toàn bộ hồ sơ mua hàng**.

### Data minimization bao gồm định dạng và tần suất

Một SaaS nhận **10.000 records mỗi giờ** qua full-sync có blast radius khác API **chỉ gửi record vừa thay đổi với vài field tối thiểu**. Map cần ghi **volume, frequency, batch size, full/delta strategy, retention và replay scope**.

## 9. Những đường dữ liệu SaaS thường bị bỏ sót

Một bản đồ đầy đủ phải khảo sát nhiều hơn REST APIs do đội phát triển viết.

| Channel | Điểm xuất phát | Dữ liệu và rủi ro | Evidence cần tìm |
| --- | --- | --- | --- |
| **Native SaaS connector** | Một tenant bật “Connect to CRM”. | Sync toàn danh bạ, default scopes rộng. | Connector inventory, scope/config, field mapping, lịch sync. |
| **OAuth delegated app** | User đồng ý truy cập mail/calendar/cloud drive. | Quyền đọc/lưu email, files, refresh tokens. | Consent/grant list, client ID, scopes, owner, expiration. |
| **API key/service account** | Backend hoặc automation script. | Đọc/export hàng loạt không gắn user cụ thể. | Token inventory, permission, job config, access logs. |
| **Webhook** | SaaS gửi event tới URL bên ngoài. | Payload đầy fields, retry/DLQ, URL cũ. | Event types, destination verification, delivery logs, secrets. |
| **ETL/ELT/reverse ETL** | Warehouse ↔ CRM/marketing. | Tái đưa PII đã tổng hợp về SaaS hoặc tạo vòng lặp. | Pipeline jobs, query fields, destination schema, schedules. |
| **CSV/spreadsheet export** | User nhấn Export. | File offline, email attachment, untracked copies. | Export permissions/audit, storage destination và retention. |
| **Email/calendar sync** | Inbox/event invite. | Contact, subject/body, attachments, invitees. | Sync consent, service configuration, recipients. |
| **Cloud drive link** | Public/guest sharing. | Một link phát tán toàn bộ file/directory. | Link ACL, external sharing policy, download logs nếu có. |
| **Browser extension/plugin** | Extension đọc nội dung SaaS trên trình duyệt. | Có thể nhìn dữ liệu đã render ngoài API audit. | Managed extension inventory, permissions và approval. |
| **SaaS AI assistant** | Copilot tóm tắt ticket, calendar, files. | Prompts, retrieved content, outputs, logs, model/vendor chain. | AI feature settings, recipient/processors, usage policy. |
| **Support escalation** | Vendor support receives diagnostics. | Logs, screenshots, temporary data extracts. | Support case evidence, scoped access, cleanup. |
| **Backup/import/migration** | Tenant export khi đổi SaaS. | Full historical records, labels, permissions có thể khác. | Copy manifest, migration owner, post-import deletion. |

### Event payload khác business object

Webhook **order.updated** có thể chứa **full customer address, phone, note** dù integration chỉ cần **order_ref + status**. Ghi **webhook event contract** và đo **actual outbound JSON**, không chỉ nhìn tên sự kiện.

### Vòng lặp dữ liệu

Nếu **CRM → warehouse → reverse ETL → CRM**, dữ liệu đã xóa ở CRM có thể được đưa trở lại bởi một warehouse snapshot cũ. Map phải thể hiện **hướng, identity mapping, version, sync schedule và deletion/replay guard** cho từng cạnh, không xem “đồng bộ hai chiều” là một mũi tên vô hại.

## 10. SSO, SCIM, RBAC và entitlement map

**SSO** kiểm soát đăng nhập, **SCIM** thường hỗ trợ provisioning/deprovisioning account, còn quyền xem/xuất dữ liệu phụ thuộc **role, groups, object permissions, business context và cấu hình riêng của SaaS**. Không được suy rằng đã bật SSO thì mọi dữ liệu đã có least privilege.

### Đơn vị quyền cần lập bản đồ

| Quyền/capability | Ví dụ | Rủi ro |
| --- | --- | --- |
| **View** | Sales agent đọc contact record. | Đọc thông tin ngoài phụ trách nếu role broad. |
| **Search/list** | Search toàn CRM. | Enumeration, bulk listing. |
| **Export/download** | Export tất cả contacts CSV. | Tạo bản sao offline và khó revoke. |
| **Share/invite guest** | Chia dashboard ra ngoài. | Recipient mới không qua purpose check. |
| **Delete/restore** | Xóa ticket hoặc khôi phục recycle bin. | Phá evidence/khôi phục data hết retention. |
| **Admin/configuration** | Bật integration hoặc đổi region. | Đổi data flow không cần code deploy. |
| **API/token management** | Tạo key, OAuth client. | Machine access dai dẳng. |
| **AI training/assist** | Cho phép assistant xử lý documents. | Mục đích, vendor/subprocessor và retention thay đổi. |
| **Support/vendor access** | Temporary support session. | Người ngoài tổ chức truy cập dữ liệu nhạy cảm. |

### Deprovision không đủ để xóa mọi copies

SCIM disable user có thể chặn sign-in mới nhưng **đã export CSV, tài khoản guest khác, token ứng dụng không gắn user hoặc dữ liệu trên thiết bị** vẫn có thể tồn tại. Data map cần cả **identity lifecycle** và **data lifecycle**; không biến một event deprovision thành bằng chứng erasure.

### Review effective permissions

Một SaaS có thể tính quyền qua **role mặc định, inherited team membership, workspace sharing, folder permissions, API clients và external collaborators**. Cần kiểm tra **effective access**, không chỉ danh sách roles trong policy. Nếu vendor API không trả đủ effective permissions, ghi giới hạn và dùng review/manual test có quyền.

## 11. OAuth consent, scopes và third-party apps

Một app marketplace có thể có **scope đọc email, contacts, drive files hoặc gửi message**; scope rộng là **khả năng truy cập**, không tự chứng minh app đã đọc một trường cụ thể, nhưng vẫn là **exposure cần quản trị**.

### Những thông tin cần ghi

~~~text
integration_ref
client_app_ref
grantor_type (user/admin/workload)
consenting_principal_ref
requested_scopes / effective_scopes
resource_tenant/workspace
approved_purpose_ref
allowed_data_categories
connected_vendor / recipient_ref
credential_owner / refresh_token_lifecycle
created_at / last_reviewed / expiry
last_observed_access / evidence_source
revocation_status / downstream_copy_follow_up
~~~

**Không lưu raw refresh tokens/access tokens** trong SaaS data map. Giữ **credential_ref và metadata** trong registry có quyền; key/secret ở vault chuyên dụng.

### Ba kiểm tra khác nhau

1. **Scope sufficiency:** integration có cần đúng scopes đã cấp không, có wildcard/offline access không?
2. **Data usage necessity:** kể cả scope cho phép đọc toàn contacts, workflow có thực sự chỉ lấy fields cần?
3. **Downstream recipients:** app đọc contacts rồi xuất sang một AI SaaS/warehouse khác không?

### Token revoke và copies

Thu hồi OAuth grant ngăn **lần đọc tiếp theo** theo cơ chế nền tảng, không tự xóa data đã cache hoặc upload tới third-party app. Incident/deletion cần **recipient mapping, contractual notice và verification** trong phạm vi có thể.

## 12. Data flow entry và exit: khai báo edge cụ thể

Một **data flow edge** mô tả một hướng chuyển dữ liệu giữa source và destination, gắn **processing activity, field/record contract, cơ chế, danh tính, location và lifecycle**.

| Thành phần cạnh | Giá trị minh họa | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **flow_ref** | flow-checkout-crm-demo | Có stable ID và version không? |
| **source_ref** | orders-api | Dữ liệu đi từ DB/query nào? |
| **destination_ref** | crm-production-workspace | Tenant/workspace chính xác nào? |
| **purpose_ref** | customer-order-follow-up | Có nằm trong activity được duyệt? |
| **fields** | customer_ref_token, email, order_status | Có field ẩn/dẫn xuất không? |
| **rows/tenant scope** | only verified tenant and eligible customers | Ai enforce? Có cross-tenant test? |
| **transform** | omit address, normalize status | Transform trước hay sau egress? |
| **channel** | REST API over TLS | Credential/endpoint được xác minh? |
| **frequency/volume** | changed records only | Có bulk replay hoặc nightly full-sync? |
| **processor/recipient** | vendor account and subprocessor refs | Contract/role/region có review? |
| **retention/deletion** | SaaS schedule and delete API capability | Có recycle bin, backup, restore? |
| **evidence/status** | config + API payload test + vendor statement | Độ tin cậy và last verified? |

### Không ghi trạng thái chỉ bằng yes/no

Map nên phân biệt **OBSERVED** (kiểm tra qua cấu hình/payload/log), **DECLARED** (vendor tài liệu hoặc owner xác nhận), **INFERRED** (phân tích có giới hạn), **UNKNOWN** và **DISABLED/RETIRED**. Một flow có trong tài liệu nhưng **không bật** trong account cụ thể không nên bị coi là active.

### Hướng dữ liệu phải tường minh

**Source → SaaS** khác **SaaS → source**, **SaaS → partner** hoặc **SaaS → AI provider**. Đồng bộ hai chiều có thể làm lộ **contact mới, tags hoặc email marketing preferences** trở lại hệ nguồn; mô tả thành **hai flow IDs** để kiểm tra quyền và xóa riêng.

## 13. Data map example: một đơn hàng đi qua nhiều SaaS

Giả sử có hệ thống đặt hàng đa tenant:

~~~text
tenant_ref, order_ref, customer_ref, email,
phone, delivery_address, order_status,
support_note, payment_reference, consent_prefs,
created_at, updated_at, deletion_version
~~~

### Ma trận flow cấp L1/L2

| Flow | Source → destination | Purpose | Fields hoặc data product tối thiểu | Rủi ro còn phải quản trị |
| --- | --- | --- | --- | --- |
| **F1** | Checkout API → CRM SaaS | Chăm sóc đơn đã đặt. | customer token, email theo điều kiện, order_ref/status. | CRM export, role rộng, custom fields. |
| **F2** | Order API → Helpdesk SaaS | Hỗ trợ ticket có case cụ thể. | order_ref/status, ticket_ref, safe issue category. | Raw notes/attachments, vendor AI summaries. |
| **F3** | Notification Service → Email SaaS | Gửi trạng thái đơn theo kênh được duyệt. | recipient email, template_ref, minimal template variables. | Provider logs, deliverability, sent email copy. |
| **F4** | Event aggregation → Analytics SaaS | Báo cáo số đơn theo ngày/khu vực. | date bucket, region bucket, count. | Small-group/differencing, dashboard export. |
| **F5** | CRM SaaS → Marketing automation | Chiến dịch đủ điều kiện riêng. | scoped segment membership, approved contact fields. | Purpose reuse, OAuth scope, unsubscribe state. |
| **F6** | Helpdesk SaaS → AI summarizer | Tóm tắt ticket khi đã được phê duyệt. | redacted task-specific text. | Vendor onward processing, prompts/logs/model retention. |
| **F7** | Analytics SaaS → cloud drive | Chia báo cáo nội bộ. | Approved aggregate report. | Link ACL/guest/downloaded copies. |
| **F8** | CRM SaaS → Backup/export | Recovery/migration hợp lệ. | Copy theo schedule/manifest. | Immutable window, file versions, restore stale data. |

**Không phải mọi flow ví dụ đều đã được cho phép.** Mỗi flow phải có processing basis/condition và reviewer theo tình huống. Chẳng hạn **F5** không tự được duyệt chỉ vì F1 dùng cùng email; **marketing** là mục đích khác **transactional order support**.

### Rủi ro tích lũy

Một customer email có thể nằm trong **CRM, helpdesk ticket, email provider, marketing list, analytics export, cloud drive và AI prompt logs**. Nếu nguồn chính xóa, cần **copy graph** để biết các target nào còn dữ liệu và có thể delete/notify/hold/expire theo scope.

## 14. Custom fields, attachments và unstructured SaaS content

SaaS thường cho phép tạo **custom field**, thêm **notes, attachments, rich-text, spreadsheet rows, uploaded images**. Những trường này thay đổi nhanh và dễ vượt data contract.

### Custom field drift

Ví dụ CRM ban đầu có **contact_ref, email, order_status**, sau đó Sales thêm trường **“internal_customer_risk_note”** chứa ghi chú tự do. Một connector **sync all fields** có thể đưa trường này tới marketing automation mà không có review. Map phải ghi:

1. **Field schema snapshot/version** của từng SaaS workspace.
2. **Owner và classification** cho custom field.
3. **Purpose-to-field mapping** và recipient nào được quyền đọc.
4. **Schema drift detection** từ API/export hoặc review có quyền.
5. **Default deny unknown fields** ở integration outbound.
6. **Change approval và regression** trước khi sync field mới.

### Attachments không giống metadata của ticket

Một ticket có title chung chung nhưng file đính kèm chứa **hóa đơn, ảnh giấy tờ, log tokens hoặc screenshot có PII**. Map cần phân biệt **attachment storage, preview/thumbnails, OCR/search indexing, download/export và retention**. Không hạ nhãn toàn ticket vì metadata hiển thị không nhạy cảm.

### Hidden data trong file

CSV/PDF/XLSX/Slides có thể có **hidden columns, comments, revisions, embedded objects, cached previews hoặc text layer**. “Xóa bằng overlay đen” trên PDF không chắc là redaction; kiểm tra cả **actual extracted content và embedded media** nếu quy trình cho phép.

## 15. SaaS AI, analytics và secondary processing

SaaS có thể tự thêm tính năng **AI summarization, sentiment, lead scoring, recommendation, transcription hoặc natural-language query**. Các tính năng này tạo **processing activity và derived assets** mới, không chỉ thêm một nút UI.

| Tính năng | Dữ liệu có thể vào | Copy/dẫn xuất có thể xuất hiện | Điều cần ghi |
| --- | --- | --- | --- |
| **Ticket summarization** | Message body, attachments, metadata. | Prompt, summary, model/vendor logs. | Recipient, retention, no unapproved training reuse. |
| **CRM lead scoring** | Contact, purchase/activity history. | Score, features, model outputs. | Purpose, fairness, profile scope, access. |
| **Call transcription** | Audio, voices, names, support details. | Transcript, diarization, snippets, training feedback. | Recording rights, audio/text lifecycle, region. |
| **Document search/RAG** | Files/chunks, ACLs, embeddings. | Vector index, cached retrieval, prompts. | Tenant/document ACL, deletion propagation. |
| **Analytics dashboards** | Transactions/events. | Derived aggregates, scheduled exports. | Row/field limits, small-group controls, link sharing. |
| **Vendor model improvement** | Inputs/outputs nếu dịch vụ có điều kiện đó. | Provider-held training candidates/artifacts. | Contract/config/version, data-use options verified. |

### Không suy về chính sách vendor từ tên sản phẩm

Một AI vendor hoặc một plan cụ thể có thể có **cấu hình retention và data usage khác nhau**, và chính sách có thể đổi. SaaS data map ghi **evidence link/source/date, account-level settings, contract, current feature enablement và unknowns**; không nói chắc vendor huấn luyện hay không huấn luyện nếu chưa xác minh.

### Analytics retention khác nguồn

Nếu raw order events được giữ 30 ngày ở nguồn nhưng analytics SaaS giữ event-level history nhiều năm, việc xóa ở nguồn không tự sửa tình trạng này. Phải có **destination retention và derived copy review**, không chỉ source retention.

## 16. Geography, residency và cross-border flow

**Data residency** là chiều lưu/xử lý tại vị trí; **cross-border transfer** và **vai trò bên xử lý** cần đánh giá theo điều kiện thực tế, không thể kết luận chỉ từ country code hoặc nhãn cloud.

### Các location cần phân biệt

| Loại location | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Primary storage region** | Account chọn region X. | Không tự phản ánh nơi backup/support/AI xử lý. |
| **Backup/DR region** | Vendor backup bản copy ở zone/region khác. | Retention, encryption/key, restore and deletion. |
| **Processing/runtime** | Compute xử lý request/inference ở nơi khác. | Cần purpose và transfer assessment. |
| **CDN/caching** | File previews/access logs theo location. | Có thể phát sinh transient copies. |
| **Vendor support access** | Staff/support processor truy cập từ location khác. | Role, case, time-bounded access. |
| **Subprocessor** | Email delivery/transcription/analytics service. | Contract, onward access và retention. |
| **External recipient** | Partner download file ở khu vực khác. | Copy ngoài điều khiển trực tiếp. |

### Ghi evidence và uncertainty

Nếu vendor cam kết **primary data ở Region A** nhưng không công bố location của diagnostic logs, đừng gán logs tự động vào A. Ghi **declared Region A cho primary; diagnostic location UNKNOWN, owner yêu cầu xác minh**. Encryption giảm rủi ro đọc trái phép nhưng không tự chứng minh mọi điều kiện địa lý/contract.

### Một trường có thể có nhiều vùng

Ví dụ **contact_email** được lưu tại CRM region A, gửi sang email service ở B, giao tới recipient ngoài tổ chức ở C và ghi event metadata ở D. Map cần nhiều **flow edges và storage copies**, không ép toàn bộ thành một thuộc tính **vendor.region** duy nhất.

## 17. Copy registry: dữ liệu tồn tại ngoài record chính

Trong SaaS, cùng một data element có thể có các bản sao dưới **record chính, audit/event logs, search index, recycle bin, attachment, scheduled export, vendor backup, partner download và AI-derived output**. Data map chỉ hoàn chỉnh khi nhận diện được **ít nhất các loại copy có khả năng làm tăng retention hoặc mở rộng người nhận**.

| Copy type | Cơ chế hình thành | Ai kiểm soát | Khả năng xóa/kiểm chứng |
| --- | --- | --- | --- |
| **Primary SaaS record** | API create/sync hoặc nhập UI. | Tenant admin + vendor semantics. | API/UI delete và target readback khi có quyền. |
| **Soft-delete/recycle bin** | SaaS giữ record sau xóa. | Cấu hình SaaS và vendor policy. | Purge sau expiry hoặc admin recovery; cần biết window. |
| **Vendor search/index** | Full-text search, analytics, preview. | Thường vendor quản trị. | API search và cam kết/index lifecycle; physical status có thể không quan sát. |
| **Attachment/thumbnail** | Uploaded file, OCR, preview. | Vendor/object storage. | File delete, preview/versions theo support policy. |
| **Audit/diagnostic log** | Access/events, application troubleshooting. | Vendor và tenant settings. | Retention riêng; không giả có thể xóa từng user trong mọi log. |
| **Exported CSV/PDF** | User download hoặc scheduled report. | Tenant/user/recipient, có thể offline. | Managed copy delete vs downloaded copy unknown. |
| **Backup/DR** | Snapshot/replication theo vendor. | Vendor và contract. | Expiry, restore guard, evidence thường gián tiếp. |
| **Marketplace app copy** | Integration lấy dữ liệu qua OAuth. | Third-party app. | Revocation ngăn đọc mới; downstream deletion riêng. |
| **Email/calendar copy** | Notification, invitations, email sync. | Provider và recipient. | Không mặc định xóa bản đã gửi trên thiết bị. |
| **AI/analytics derivative** | Embedding, summary, profile score. | Vendor/subprocessor hoặc tenant. | Lineage, model artifact/feature retention, review. |
| **Temporary processing copy** | Worker queue, retry, DLQ, staging. | Vendor/integration operator. | TTL, privacy contract và cleanup evidence. |

### Copy map gắn với source lineage

Nếu **customer_ref=opaque-42** xuất sang CRM, tiếp tục export PDF, rồi file nằm trong cloud drive có guest link, phải biết **source asset → CRM data entity → export artifact → cloud drive file → recipient grant**. Không cần chứa raw contact trong registry, nhưng cần refs và mapping có quyền để tìm ảnh hưởng khi có deletion hoặc incident.

### Không khẳng định vendor có xóa từng backup record

Nhiều dịch vụ backup theo snapshot/retention, không hỗ trợ xóa đúng một field/record khỏi mọi immutable version ngay. Map ghi **source deletion, restricted vendor copies, backup expiry và restore reconciliation** riêng, với **method và mức bằng chứng** tương ứng.

## 18. Retention trong SaaS: nhiều lịch giữ chồng nhau

Retention phải xét **business purpose, contract, data category, destination copy, legal/operational obligation, hold và khả năng cấu hình SaaS**. Một cấu hình “keep forever” có thể làm dữ liệu tồn tại lâu hơn cả khi nguồn đã hết mục đích.

| Tài sản | Trigger | Câu hỏi owner phải giải đáp |
| --- | --- | --- |
| **CRM contact record** | Kết thúc quan hệ hoặc mục đích sử dụng. | Có legal/contract needs khác không? Xóa/archive/pseudonymize thế nào? |
| **Helpdesk ticket** | Case closed và hết thời hạn có căn cứ. | Notes, attachments, internal comments, search có scope gì? |
| **Marketing audience** | Unsubscribe, campaign completion, ineligibility. | Preference/restriction record khác raw marketing profile? |
| **Analytics event** | Bounded history/aggregation availability. | Event-level IDs cần giữ hay có thể aggregate? |
| **SaaS AI prompt/summary** | Inference processing/usage logs. | Retention/data-use settings và copy/model chain? |
| **Export/report file** | Purpose hoặc session kết thúc. | Link expiry, managed object purge và downloaded copies khác nhau. |
| **Vendor audit** | Security/compliance evidence. | Có thể giữ metadata hẹp; không giữ raw content vô căn cứ. |
| **Backup/snapshot** | Recovery retention window. | Restore anti-resurrection và immutable expiry. |
| **SaaS sandbox** | Experiment/migration hoàn thành. | Sandbox có production clone/real PII không? |

### “Gỡ tích hợp” không tự xóa dữ liệu

Khi tắt CRM connector, **records đã sync** có thể vẫn nằm trong CRM, workspace của partner, backup và exports. Decommission cần **copy inventory, current retention, deletion workflow và recipient follow-up**, không dừng ở tắt API key.

### Retention thực thi phải đo được

Ghi **policy_ref, eligibility trigger, configured SaaS TTL nếu có, actual last purge, limitation và owner**. Nếu SaaS không có retention granularity cần thiết, đánh giá **cách giảm dữ liệu ở nguồn, hạn thời gian upload, staged deletion API, alternative service hoặc contract control** thay vì đoán rằng vendor tự xóa đúng hạn.

## 19. Data deletion/DSAR xuyên SaaS và giới hạn

Yêu cầu của chủ thể dữ liệu hoặc event retention hết hạn có thể yêu cầu **search, restrict, correct, export hoặc delete** ở các SaaS downstream. Các nghĩa vụ cụ thể phụ thuộc bối cảnh và quy định áp dụng; data map phải cung cấp **đường tìm mục tiêu và cơ chế đối soát**, không tự xác nhận một quyền pháp lý áp dụng đồng nhất cho mọi hoạt động.

### Quy trình đi từ map tới deletion

1. **Xác minh yêu cầu và scope**: subject/tenant, data category, purpose, identity, action.
2. **Tra source-to-destination lineage**: SaaS tenants, records, attachments, exports và recipients liên quan.
3. **Kiểm tra retention/hold** theo từng target; giữ đúng phạm vi cần giữ không phải quyền sử dụng mới.
4. **Lập immutable deletion manifest**: record refs, vendor account, action, versions và owner.
5. **Thực hiện API/UI/vendor workflow** theo role, tránh bulk delete bằng ID tùy tiện.
6. **Ghi outcomes từng target**: delete accepted, logical nonservable, physical purge nếu có evidence, deferred hoặc unknown.
7. **Gửi downstream notices** tới marketplace apps/partners khi contract/process yêu cầu.
8. **Ngăn replay/resync** tái tạo record từ warehouse, queue hoặc backup cũ.
9. **Giám sát SLA/retry**, escalate các vendor không hỗ trợ delete hoặc không phản hồi.
10. **Báo cáo trung thực** phạm vi đã xác minh và còn pending/unknown, không giả “erased everywhere”.

~~~mermaid
flowchart TD
    REQ["Verified deletion/correction/retention trigger"] --> OWN["Data owner + purpose/hold decision"]
    OWN --> MAP["SaaS data map: source and downstream lineage"]
    MAP --> MAN["Scoped immutable target manifest"]
    MAN --> CRM["CRM SaaS record and recycle bin"]
    MAN --> SUP["Helpdesk ticket and attachments"]
    MAN --> AN["Analytics or AI derivative"]
    MAN --> EXT["Marketplace app / external recipient"]
    MAN --> BK["Vendor backups / restore restrictions"]
    CRM --> REC[("Per-target outcome ledger")]
    SUP --> REC
    AN --> REC
    EXT --> REC
    BK --> REC
    REC --> REV{"All required outcomes reconciled?"}
    REV -- "No" --> PEND["Pending, unknown, hold or escalation"]
    REV -- "Yes" --> DONE["Scoped outcome with evidence and limits"]
~~~

### Sync resurrection

Một CRM record bị xóa ở đích có thể được **reverse ETL** khôi phục ngay trong đêm từ warehouse cũ. Phải map **sync ownership và delete tombstone/version**, chặn job cũ dùng stale approval, reconcile subject identity mapping. Không được chỉ retry API DELETE vô hạn nếu nguyên nhân là một writer khác tiếp tục recreate.

### Legal hold và archive

Một record cần giữ cho case/obligation hợp lệ có thể được **cô lập khỏi marketing/training/export** mà chưa physical-delete. Phân biệt **hạn sử dụng theo purpose, giữ có căn cứ và xóa khỏi bản sao không cần**; không để hold trở thành trường “do_not_delete=true” vô hạn không có owner/review.

## 20. Data subject mapping và identity resolution có kiểm soát

Một cá nhân có thể có **customer_ref ở ứng dụng, contact_id ở CRM, requester_id ở helpdesk, member_id ở marketing SaaS và email alias ở workspace**. Map cần kết nối các references đủ để thực hiện deletion/correction/access requests, nhưng không nên tạo một bảng **cross-service universal identity** ai cũng đọc được.

| Trường | Mục đích |
| --- | --- |
| **source_subject_ref** | Opaque internal ID được xác thực ở nguồn. |
| **destination_subject_ref** | Vendor record/user/contact ID, theo tenant/workspace. |
| **tenant/workspace_ref** | Tránh ID colliding giữa SaaS accounts. |
| **mapping_method** | Trusted API response, vendor ID link, verified user match. |
| **confidence/status** | VERIFIED, AMBIGUOUS, STALE, UNKNOWN. |
| **purpose/data category** | Không tạo join đa mục đích nếu không cần. |
| **last_sync/version** | Đối soát update, delete, merge/split contacts. |
| **access/retention** | Chỉ workflow có quyền truy map trong khoảng cần. |

### Email không phải primary key ổn định

Email có thể đổi, tái sử dụng, dùng chung hoặc chứa aliases; đối sánh xóa bằng **email string** có thể **xóa nhầm người khác**. Cần **trusted vendor IDs, account/tenant, matching evidence và conflict handling**. Nếu mapping không chắc, dừng destructive action và review, không đoán theo tên giống nhau.

### Mapping là dữ liệu nhạy cảm

Một registry nối nhiều dịch vụ có thể tiết lộ toàn bộ hoạt động của người dùng. **Encrypt, restrict access, audit, retention và access reviews**, không để nó trở thành bảng “mọi email/phone của cả công ty” dành cho tất cả engineers.

## 21. DLP, CASB, SSPM và evidence không đồng nhất

**DLP** tìm/kiểm soát dữ liệu nhạy cảm tại các điểm truyền/lưu phù hợp; **CASB** có thể cung cấp quan sát/kiểm soát giữa users và cloud apps theo năng lực sản phẩm; **SSPM** hỗ trợ phát hiện drift/misconfiguration của SaaS settings. Các thuật ngữ này mô tả **nhóm chức năng**, không bảo đảm một công cụ nhìn thấy mọi SaaS flow.

| Lớp kiểm soát | Tín hiệu hữu ích cho map | Giới hạn |
| --- | --- | --- |
| **IdP/SSO logs** | App access và account/user identities. | Không thấy mọi server-to-server flow hoặc nội dung data. |
| **OAuth grant inventory** | Third-party apps và scopes. | Scope không chứng minh actual accessed fields. |
| **CASB/managed network** | Cloud traffic và sanctioned/unsanctioned usage trong visibility scope. | Không thấy direct cloud-to-cloud, encrypted content hoặc personal networks đầy đủ. |
| **SSPM** | SaaS misconfig/permissions/public links và settings drift. | Coverage thay đổi theo vendor/API và account plan. |
| **DLP** | PII/secret policy findings, block/quarantine actions. | False positive/negative, unscannable file, unsupported channels. |
| **Vendor audit/API** | Exports, grants, config, sharing events khi hỗ trợ. | Log retention, missing data fields và hạn chế subscription. |
| **ETL catalog** | Source/destination jobs, schema/field lineage. | Manual user exports hoặc marketplace app ngoài pipeline. |
| **Contracts/vendor evidence** | Subprocessors, stated retention/region và obligations. | Không chứng minh runtime account config/behavior hoàn toàn. |

### Hai thuộc tính không nên trộn

- **Observed data flow:** có evidence event/payload/field chuyển qua đường cụ thể.
- **Potential access:** integration được cấp scope nhưng chưa thấy dùng quyền đó.

Map có thể giữ cả hai để đánh giá **actual sharing và possible blast radius**, nhưng không khai một quyền OAuth broad như bằng chứng 100% records đã rời hệ.

### DLP phải bảo vệ cả đường API và file

Một tổ chức bật DLP chỉ trên email nhưng CRM **API exports, webhooks, cloud drive share links** vẫn có thể truyền dữ liệu. Coverage map phải ghi **channel được inspect, unsupported/unscannable flows và fallback behavior**, không báo “DLP enabled” như một tiêu chí toàn cục.

## 22. Confidence, evidence và freshness của SaaS data map

Vì một phần SaaS nằm ngoài quyền kỹ thuật trực tiếp, data map cần ghi **mức chắc chắn** cho từng fact. Không được ghi như một sự thật đã xác minh nếu chỉ có tài liệu tổng quát của vendor.

| Level | Bằng chứng | Ví dụ |
| --- | --- | --- |
| **OBSERVED** | Runtime/audit/config evidence cho workspace đúng scope. | Export event thật hoặc config field mapping đã kiểm tra. |
| **TESTED** | Controlled synthetic transaction chạy qua actual connector. | Marker giả xuất đúng các fields, không có phone. |
| **DECLARED** | Vendor/contract/owner statement có source/version/date. | Vendor nói backup expires theo lịch cụ thể. |
| **INFERRED** | Suy luận có nêu giả định. | SSO scope cho thấy app có thể truy cập contact. |
| **UNKNOWN** | Chưa đủ evidence. | Region của diagnostics hoặc offline downloads chưa xác minh. |
| **NOT_APPLICABLE** | Có cơ sở cho thấy không thuộc activity/target. | SaaS không sử dụng AI feature trong account này, có config evidence. |

### Độ mới của evidence

Một screenshot role settings **6 tháng trước** có thể không còn đúng khi vendor nâng cấp tính năng hoặc team bật connector mới. Mỗi fact nên có **observed_at, last_verified_at, review_due, evidence_owner, version/config checksum và risk tier**; activity high-risk/fast-changing cần review thường xuyên hơn.

### Không ghi raw secrets/evidence quá mức

Lưu **evidence_ref** tới kho được bảo vệ, không nhúng full CSV, access token, customer email hoặc ảnh admin console chứa PII vào bản đồ chung. Metadata và sơ đồ có thể tiết lộ topology/recipient/processing; cũng cần classification và quyền.

## 23. Data map vận hành: discovery → verify → approve → monitor

~~~mermaid
flowchart LR
    D["Discover sanctioned/unsanctioned SaaS"] --> I["Inventory app, workspace and integrations"]
    I --> F["Map source, fields, purpose and recipients"]
    F --> C["Classify, assign owner and assess necessity"]
    C --> E["Collect observed/tested/declared evidence"]
    E --> P{"Approved or remediation needed?"}
    P -- "Approved" --> BASE[("Versioned SaaS data map")]
    P -- "Remediate" --> FIX["Remove excess fields/access or change channel"]
    FIX --> E
    BASE --> MON["Monitor changes, new grants, exports and drift"]
    MON --> DEL["Retention, deletion and incident reconciliation"]
    DEL --> BASE
    MON -. "Change triggers" .-> F
~~~

### Người chịu trách nhiệm

**App owner** xác nhận account/settings; **data owner** xác nhận purpose/field necessity; **security** review integration, IAM, DLP; **privacy/legal/contract owner** review conditions/recipients theo bối cảnh; **platform/IT** thực thi jobs/SSO; **vendor management** xử lý evidence/contract gaps. Một “data map owner” không thể thay toàn bộ người ra quyết định theo field/purpose.

### Thời điểm phải cập nhật

SaaS mới hoặc tenant mới, OAuth grant mới, field mới, vendor AI toggle, change region, custom automation, onboarding/termination vendor, data flow volume spike, retention config change, partner export, data breach/DSAR, backup restore và thay đổi hợp đồng.

### Ngừng flow không xóa lịch sử có ích

Khi integration nghỉ, thay status thành **RETIRED** với **effective time, revocation, copy/deletion outcomes và evidence**; không xóa mọi dòng flow khỏi data map ngay vì sẽ mất lineage để xử lý sự cố hoặc deletion từ trước đó. Bản lịch sử cũng cần retention riêng, không giữ raw data.

## 24. SaaS map như một graph có khả năng truy vấn

Một mô hình graph thường gồm:

~~~text
BusinessProcess -> Purpose -> ProcessingActivity
SourceAsset -> DataCategory -> DataField
ProcessingActivity -> Flow -> SaaSWorkspace
Flow -> Recipient / Subprocessor
Flow -> CredentialScope / Channel / Region
SaaSWorkspace -> StoredCopy / DerivedArtifact
StoredCopy -> RetentionSchedule / DeletionMethod
DataField -> Classification
DataField -> NecessityDecision
Flow -> Evidence / Approval / Owner / Version
SubjectRef -> SourceRecordRef -> VendorRecordRef
DeletionDecision -> AffectedFlow / Copy / ModelArtifact
~~~

### Graph queries hữu ích

1. **Impact by field:** tất cả SaaS/recipients nhận **customer_phone**.
2. **Impact by purpose:** các luồng marketing dùng dữ liệu ban đầu thu cho support.
3. **Impact by vendor:** những field/tenants có thể bị ảnh hưởng nếu vendor X gặp sự cố.
4. **Retention gaps:** copies không có schedule/owner hoặc không có deletion method.
5. **Region gaps:** flows chứa Confidential data nhưng destination region UNKNOWN.
6. **OAuth exposure:** apps có contact.read rộng nhưng không có owner/review.
7. **DSAR:** tìm vendor record refs và target outcomes của subject/tenant đã xác minh.
8. **Reconciliation:** tìm các sync jobs có thể đưa deleted records trở lại.
9. **Audit freshness:** facts high-risk đã quá review due.
10. **AI data reuse:** SaaS feature/document nào tạo embeddings/prompts/training copies.

### Không cần graph database để bắt đầu

Một hệ dùng **YAML/CSV registry hoặc các bảng quan hệ có IDs ổn định** vẫn có thể trả lời nhiều truy vấn. Quan trọng là **semantic consistency, evidence, lifecycle và field-level edges**, không phải chọn graph DB vì có nhiều sơ đồ.

## 25. YAML template: một SaaS data map có thể review

Một bản SaaS data map dùng được phải **định danh app/workspace, source/destination, owner, purpose, data fields, row scope, channel, recipients, region, copies, retention, deletion và evidence**. YAML dưới đây là **data contract/governance record minh họa**, không phải cấu hình API vendor và không tự enforce runtime.

~~~yaml
map_ref: saas-map-order-operations-demo
map_version: 4
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud và SaaS
topic: SaaS data map
status: APPROVED_FOR_SCOPED_PROCESSING
governance:
  business_process_ref: order_customer_support
  data_owner_ref: order_data_owner
  app_owner_ref: customer_operations_platform
  security_owner_ref: data_protection_security
  vendor_contract_owner_ref: procurement_and_privacy
  policy_ref: purpose_bound_saas_transfer:v3
  default_decision: deny
source:
  asset_ref: orders-primary
  platform_ref: order-service
  tenant_scope: from_verified_workload_identity
  data_categories:
    - customer_contact
    - transactional_order_status
  classification: Confidential
destination:
  saas_app_ref: approved_crm_service
  vendor_ref: approved_crm_vendor
  workspace_ref: crm-tenant-production-demo
  environment: production
  processing_location_ref: approved_account_region_ref
  storage_location_evidence_ref: vendor-account-config-demo
  subprocessor_register_ref: contract-subprocessor-list-demo
processing_activity:
  ref: customer_order_followup
  purpose: customer_support_for_current_orders
  lawful_or_other_processing_condition_ref: reviewed_business_context
  prohibited_uses:
    - unrelated_marketing_campaign
    - unapproved_model_training
    - broad_external_directory_export
transfer:
  flow_ref: flow-order-crm-demo
  direction: source_to_saas
  channel: authenticated_rest_api
  trusted_workload_ref: approved-order-crm-sync
  credential_ref: managed-oauth-client-demo
  credential_scopes:
    - approved_contact_write
  destination_endpoint_ref: verified-crm-api-endpoint
  frequency: changed_records_only
  volume_guard_ref: scoped_batch_limits
  record_scope: approved_eligible_tenant_and_customer_rows
  source_field_allowlist:
    - customer_ref_token
    - contact_email
    - order_ref
    - order_status
  destination_field_allowlist:
    - external_customer_ref
    - email_for_order_followup
    - latest_order_ref
    - latest_order_status
  transformations:
    - replace_raw_customer_id_with_scoped_token
    - exclude_free_text_and_payment_data
    - restrict_to_verified_processing_eligibility
    - reject_unknown_source_or_custom_fields
  excluded_fields:
    - contact_phone
    - delivery_address
    - support_note
    - payment_reference
    - session_token
security:
  require_tenant_and_object_authorization: true
  verify_current_purpose_and_recipient: true
  require_transport_authentication_and_tls: true
  prevent_unauthorized_bulk_export: true
  apply_dlp_on_supported_egress_paths: true
  prohibit_raw_payloads_in_logs: true
  classify_destination_copy: Confidential
copies:
  - copy_ref: crm-active-records
    owner_ref: crm_app_owner
    retention_ref: approved_crm_retention_schedule
    deletion_method_ref: authenticated_vendor_record_delete
  - copy_ref: crm-audit-and-recycle
    owner_ref: crm_vendor_and_tenant_owner
    retention_ref: reviewed_vendor_lifecycle
    deletion_method_ref: vendor_declared_lifecycle
  - copy_ref: export-and-downstream
    owner_ref: crm_app_owner
    retention_ref: require_per_export_manifest
    deletion_method_ref: managed_copy_or_recipient_followup
deletion:
  maintain_source_to_vendor_id_mapping: true
  require_current_hold_and_retention_review: true
  prevent_stale_sync_resurrection: true
  require_target_outcome_tracking: true
  do_not_claim_offline_erasure_without_evidence: true
evidence:
  flow_status: OBSERVED
  last_verified_at: "2026-11-30T08:00:00Z"
  observed_payload_test_ref: synthetic-field-contract-test-demo
  vendor_data_processing_evidence_ref: reviewed-contract-demo
  unknowns:
    - provider_diagnostic_log_region_pending_confirmation
  next_review_ref: risk_based_review_schedule
review_triggers:
  - new_custom_field_or_connector
  - oauth_scope_change
  - new_vendor_ai_feature
  - new_subprocessor_or_region
  - retention_or_deletion_rule_change
  - unusual_exports_or_incident
~~~

### Vì sao YAML này chưa đủ?

**Một map entry chỉ là thiết kế và kết quả kiểm tra tại thời điểm nhất định.** Muốn áp dụng phải có **source-side query projection, API gateway/connector enforcement, OAuth scope restriction, SaaS configuration, DLP, deletion workflows và audit**. Các giá trị trong ví dụ là **định danh giả**, không khẳng định vendor cụ thể có tất cả APIs này.

### Versioned map

Khi field mới được thêm, map_version tăng và trạng thái chuyển **REVIEW_REQUIRED** nếu ảnh hưởng purpose/sensitivity/recipient. Không nên sửa một file đã được approve mà không ghi **effective time, reviewer, diff của fields/flows và evidence**, vì sẽ làm mất thông tin cần điều tra sự cố lịch sử.

## 26. JSON: flow edge và evidence record

Một cấu trúc JSON có thể đưa vào catalog/API để dashboard, kiểm thử và incident tool dùng chung refs.

~~~json
{
  "schema": "SaasDataFlow:v2",
  "flow_ref": "saas-flow-demo-042",
  "flow_version": 3,
  "source_asset_ref": "orders-primary",
  "source_tenant_scope_ref": "verified-tenant-policy",
  "destination_app_ref": "approved-helpdesk",
  "destination_workspace_ref": "helpdesk-prod-demo",
  "processing_purpose_ref": "case_resolution",
  "data_categories": [
    "order_status",
    "support_case_reference"
  ],
  "field_contract": {
    "allowed_fields": [
      "order_ref",
      "order_status",
      "ticket_ref"
    ],
    "prohibited_fields": [
      "payment_reference",
      "full_delivery_address",
      "authentication_secret"
    ],
    "unknown_fields": "REJECT"
  },
  "channel": "rest_api",
  "direction": "source_to_saas",
  "recipient_ref": "approved-helpdesk-tenant",
  "processing_location_ref": "reviewed-location-ref",
  "classification": "Confidential",
  "retention_ref": "helpdesk-case-schedule",
  "downstream_copy_refs": [
    "ticket-attachments-if-approved",
    "vendor-recycle-and-backup"
  ],
  "last_verified_evidence": {
    "method": "TESTED",
    "evidence_ref": "safe-test-event-demo-017",
    "observed_at": "2026-11-30T08:00:00Z",
    "known_gaps": [
      "offline-agent-downloads-not-fully-observable"
    ]
  },
  "deletion_propagation_ref": "helpdesk-delete-workflow-v2",
  "state": "ACTIVE_APPROVED"
}
~~~

### Dạng “fact” không phải toàn bộ payload

JSON này giữ **metadata về field contract**, không giữ data rows; bản map không nên chứa email/phone hay transcript thật để “minh họa”. **Vendor IDs/refs** vẫn có thể nhạy cảm; cần access control, integrity, encryption và retention.

### Evidence và trạng thái không được nhầm

**state=ACTIVE_APPROVED** biểu thị quyết định governance cho một flow; **last_verified_evidence.method=TESTED** biểu thị evidence cụ thể. Không suy rằng mọi execution trong tương lai đều luôn tuân thủ; cần runtime controls và drift checks.

## 27. CSV/Spreadsheet template cho khảo sát thủ công ban đầu

Khi chưa có catalog automation, có thể bắt đầu bằng **một bảng có stable IDs**, nhưng phải giữ khả năng mô tả nhiều flow/copy cho một app.

| Cột | Ví dụ | Bắt buộc? |
| --- | --- | --- |
| **app_ref** | crm-prod-demo | Có |
| **app_owner** | customer-operations-owner | Có |
| **workspace_ref** | crm-tenant-demo | Có |
| **flow_ref** | flow-order-crm-demo | Có |
| **source_asset_ref** | order-service | Có |
| **destination_ref** | crm-production | Có |
| **purpose_ref** | order-followup | Có |
| **subject_types** | customers | Có |
| **categories/fields** | email, order_ref, status | Có, theo sensitivity |
| **classification** | Confidential | Có |
| **tenant/row scope** | eligible orders only | Có |
| **channel/credential_ref** | scoped OAuth API | Có |
| **recipient/subprocessor** | vendor_ref/list_ref | Có hoặc UNKNOWN |
| **region_ref** | approved-region-ref | Có hoặc UNKNOWN |
| **frequency/volume** | delta sync hourly | Nên có |
| **copy_ref/retention_ref** | crm-records, schedule-ref | Có |
| **deletion_method/ref** | API + vendor backup expiry | Có hoặc UNKNOWN |
| **evidence/status/time** | TESTED / date / link | Có |
| **owner/review_due** | named role / review schedule | Có |

### Tránh một dòng quá nhiều thông tin

Nếu một app có **F1: contacts vào CRM** và **F2: leads từ CRM ra marketing**, đừng nhét hai hướng vào cùng một ô mô tả. Tách thành **flow rows**; copies và roles nhiều-nhiều nên chuyển sang bảng/registry con có refs.

### Sơ đồ và bảng phải đối chiếu được

Nếu Mermaid thể hiện mũi tên CRM → AI mà bảng không có flow_ref/purpose/recipient/retention, đó là **map gap**. Có thể dùng kiểm thử yêu cầu mỗi graph edge có entry và mỗi entry active có ít nhất một đường evidence.

## 28. SQL: schema registry quan hệ để lưu SaaS data map

Ví dụ dưới đây dùng cú pháp gần PostgreSQL để biểu diễn metadata; **không phải migration chạy sẵn** và không chứa dữ liệu khách hàng thô.

~~~sql
CREATE TABLE saas_apps (
    app_ref VARCHAR(120) PRIMARY KEY,
    vendor_ref VARCHAR(120) NOT NULL,
    app_owner_ref VARCHAR(120) NOT NULL,
    sanctioned_state VARCHAR(30) NOT NULL,
    classification_floor VARCHAR(30),
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (sanctioned_state IN (
      'APPROVED', 'REVIEW_REQUIRED', 'UNSANCTIONED',
      'RETIRED', 'UNKNOWN'
    ))
);

CREATE TABLE saas_workspaces (
    workspace_ref VARCHAR(120) PRIMARY KEY,
    app_ref VARCHAR(120) NOT NULL REFERENCES saas_apps(app_ref),
    environment_ref VARCHAR(50) NOT NULL,
    account_owner_ref VARCHAR(120) NOT NULL,
    configured_region_ref VARCHAR(120),
    lifecycle_state VARCHAR(30) NOT NULL
);

CREATE TABLE saas_data_flows (
    flow_ref VARCHAR(120) PRIMARY KEY,
    flow_version BIGINT NOT NULL,
    source_asset_ref VARCHAR(150) NOT NULL,
    destination_workspace_ref VARCHAR(120)
        NOT NULL REFERENCES saas_workspaces(workspace_ref),
    purpose_ref VARCHAR(120) NOT NULL,
    source_tenant_scope_ref VARCHAR(120) NOT NULL,
    channel_ref VARCHAR(80) NOT NULL,
    recipient_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(60) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    evidence_state VARCHAR(32) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    last_verified_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ,
    CHECK (evidence_state IN (
      'OBSERVED', 'TESTED', 'DECLARED',
      'INFERRED', 'UNKNOWN', 'NOT_APPLICABLE'
    )),
    CHECK (lifecycle_state IN (
      'DRAFT', 'ACTIVE_APPROVED', 'REVIEW_REQUIRED',
      'BLOCKED', 'RETIRED'
    ))
);

CREATE TABLE saas_flow_fields (
    flow_ref VARCHAR(120) NOT NULL REFERENCES saas_data_flows(flow_ref),
    field_ref VARCHAR(120) NOT NULL,
    field_classification_ref VARCHAR(60) NOT NULL,
    necessity VARCHAR(20) NOT NULL,
    transform_ref VARCHAR(120),
    PRIMARY KEY (flow_ref, field_ref),
    CHECK (necessity IN (
      'REQUIRED', 'CONDITIONAL',
      'DERIVED', 'PROHIBITED'
    ))
);

CREATE TABLE saas_copies (
    copy_ref VARCHAR(120) PRIMARY KEY,
    parent_flow_ref VARCHAR(120) REFERENCES saas_data_flows(flow_ref),
    parent_copy_ref VARCHAR(120),
    copy_owner_ref VARCHAR(120) NOT NULL,
    copy_type VARCHAR(80) NOT NULL,
    recipient_ref VARCHAR(120),
    classification_ref VARCHAR(60) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    deletion_method_ref VARCHAR(120),
    evidence_state VARCHAR(32) NOT NULL
);

CREATE TABLE saas_flow_evidence (
    evidence_ref VARCHAR(120) PRIMARY KEY,
    flow_ref VARCHAR(120) NOT NULL REFERENCES saas_data_flows(flow_ref),
    method VARCHAR(30) NOT NULL,
    source_document_ref VARCHAR(200) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    known_gap_code VARCHAR(120)
);
~~~

### Ghi rõ điều không có trong schema ví dụ

Cần bổ sung **workspace tenant uniqueness, many-to-many recipients/subprocessors, current row authorization, field registry, subject mapping, approvals, evidence integrity, immutable version history, indexes và per-target deletion outcomes** theo hệ thống thực. **source_asset_ref** không nhất thiết là SaaS workspace, nên không gán FK nhầm mọi asset vào bảng saas_workspaces.

### Nguồn không tự giải quyết business authorization

Một user có quyền SELECT trên **saas_data_flows** có thể nhìn **vendor topology/regions**; quyền đọc catalog phải tách khỏi quyền xem **subject-to-vendor ID mapping hoặc raw payload samples**. Tối thiểu hóa thông tin ngay trong chính data map.

## 29. SQL: các truy vấn quản trị hữu ích

### 29.1. Field nhạy cảm được chia đến đâu?

~~~sql
SELECT
    f.field_ref,
    d.flow_ref,
    d.destination_workspace_ref,
    d.purpose_ref,
    d.recipient_ref,
    d.evidence_state
FROM saas_flow_fields AS f
JOIN saas_data_flows AS d
  ON d.flow_ref = f.flow_ref
WHERE f.field_ref = :reviewed_field_ref
  AND d.lifecycle_state = 'ACTIVE_APPROVED';
~~~

Đây là **impact search metadata**, không phải khẳng định mọi rows của field đều đã được gửi. Cần execution evidence/scope nếu muốn đánh giá số bản ghi thật đã đi qua.

### 29.2. Unknown region hoặc evidence cũ

~~~sql
SELECT
    flow_ref,
    destination_workspace_ref,
    classification_ref,
    evidence_state,
    last_verified_at,
    review_due_at
FROM saas_data_flows
WHERE lifecycle_state = 'ACTIVE_APPROVED'
  AND (
    evidence_state = 'UNKNOWN'
    OR last_verified_at IS NULL
    OR review_due_at < :trusted_now
  );
~~~

Region cần một query **LEFT JOIN workspace/processing-location facts** hoặc field-specific flow location registry; không suy location chỉ từ destination_workspace_ref khi workflow dùng nhiều vendors.

### 29.3. Copies thiếu đường xóa hoặc retention

~~~sql
SELECT
    copy_ref,
    parent_flow_ref,
    copy_type,
    recipient_ref,
    retention_ref,
    deletion_method_ref,
    evidence_state
FROM saas_copies
WHERE deletion_method_ref IS NULL
   OR evidence_state = 'UNKNOWN';
~~~

Một copy có **deletion_method_ref** vẫn có thể chưa xóa thành công; cần actual outcome records. Query chỉ giúp **tìm gap để review**, không chứng minh compliance.

### 29.4. Không xóa metadata khi ngừng flow

~~~sql
UPDATE saas_data_flows
SET lifecycle_state = 'RETIRED',
    review_due_at = :retirement_review_at
WHERE flow_ref = :approved_flow_ref
  AND lifecycle_state IN ('ACTIVE_APPROVED', 'BLOCKED');
~~~

Lệnh metadata này **không vô hiệu OAuth token, webhook hoặc xóa downstream copies**. Decommission workflow phải thực thi các tác vụ thực tế và ghi evidence.

## 30. Java/Spring Boot: thực thi data contract trước SaaS egress

Một SaaS connector nên nhận **business event/reference và approved flow_ref**, không nhận tùy ý **tenant_override, destination_url, arbitrary fields, OAuth token hoặc approved=true** từ client. Quyền truy cập thật được xác minh ở backend theo **actor/workload, tenant, purpose, current recipient, field allowlist và record eligibility**.

### DTO minh họa

~~~java
package com.example.saasmap;

public record SyncOrderStatusRequest(
    String orderRef,
    String approvedFlowRef
) {}

public record SaaSTransferReceipt(
    String transferRef,
    String flowRef,
    String state,
    String correlationRef
) {}

// This is the only payload class allowed for this specific purpose.
public record MinimalCrmOrderPayload(
    String externalCustomerRef,
    String emailForOrderFollowup,
    String latestOrderRef,
    String latestOrderStatus
) {}
~~~

**MinimalCrmOrderPayload không có full order entity, shipping address, support notes hoặc payment reference**. Nếu phone trở nên cần cho một use case hợp lệ, thay đổi **purpose/contract/DTO với review**, không chấp nhận query parameter **fields=*** từ caller.

### Application service

~~~java
package com.example.saasmap;

import org.springframework.stereotype.Service;

@Service
public class ScopedSaaSExportService {

    private final SaaSFlowPolicy policy;
    private final ApprovedFlowRegistry flows;
    private final ScopedOrderProjectionRepository orders;
    private final ProtectedCrmConnector connector;
    private final SafeSaaSTransferLedger audit;

    public ScopedSaaSExportService(
        SaaSFlowPolicy policy,
        ApprovedFlowRegistry flows,
        ScopedOrderProjectionRepository orders,
        ProtectedCrmConnector connector,
        SafeSaaSTransferLedger audit
    ) {
        this.policy = policy;
        this.flows = flows;
        this.orders = orders;
        this.connector = connector;
        this.audit = audit;
    }

    public SaaSTransferReceipt transfer(
        TrustedWorkloadIdentity workload,
        SyncOrderStatusRequest request
    ) {
        // Resolve source, destination, purpose, tenant and field contract.
        VerifiedFlowScope scope = policy.requireCurrentScope(
            workload, request.approvedFlowRef(), request.orderRef()
        );
        ApprovedSaaSFlow flow =
            flows.requireActiveVersion(scope);

        // The repository selects only approved fields and authorized rows.
        ScopedMinimalOrder order =
            orders.requireAuthorizedMinimalOrder(scope);

        MinimalCrmOrderPayload payload =
            new MinimalCrmOrderPayload(
                order.externalCustomerRef(),
                order.emailForFollowup(),
                order.orderRef(),
                order.orderStatus()
            );

        // No raw client-supplied URL, token, tenant or arbitrary field list.
        policy.requireFieldsRecipientChannelAndVolume(
            scope, flow, payload
        );

        SaaSTransferReceipt receipt =
            connector.enqueueOrSendIdempotently(
                flow, scope, payload
            );

        audit.recordSafeMetadataOnly(
            scope, receipt.transferRef(), receipt.state()
        );
        return receipt;
    }
}
~~~

**Code minh họa, không biên dịch độc lập:** TrustedWorkloadIdentity, SaaSFlowPolicy, ApprovedFlowRegistry, ScopedOrderProjectionRepository, ProtectedCrmConnector, SafeSaaSTransferLedger, VerifiedFlowScope, ApprovedSaaSFlow và ScopedMinimalOrder là abstractions cần implementation. Trong hệ thực, phải xử lý **transaction/outbox, idempotency, circuit breaker, retry, current policy revalidation ở execution, authn/TLS, OAuth credential vault, audit reliability và rate/volume limits**.

### Vì sao chỉ kiểm tra trước enqueue chưa đủ?

Nếu connector nhận một job vào 10:00 nhưng **purpose/recipient/tenant quyền bị thu hồi** lúc 10:05 và worker chạy 10:10, worker không được dùng một approval cũ vô hạn. Cần kiểm tra lại **current flow version, row eligibility và destination identity** trước egress, hoặc thiết kế **immutable approved manifest + validity window** có ràng buộc thời điểm và revocation.

### Không log payload ở nhánh lỗi

Một HTTP client exception có thể chứa **request body, Authorization header hoặc signed URL** nếu logging cấu hình sai. Dùng **safe error code, flow_ref, transfer_ref, HTTP class và retry status**, không ghi raw CRM contact ở logs/trace. Trường hợp cần forensic detail phải qua kho/quyền/retention riêng.

## 31. Pseudocode: tự động phát hiện SaaS flows mà không thu thêm dữ liệu thô

Discovery có thể phối hợp **IdP/OAuth grants, app inventory, vendor API, integration catalog, proxy/CASB, audit events và owner attestation**, nhưng thông tin từ từng nguồn có **coverage khác nhau**.

~~~python
# Pseudocode minh họa; không phải script chạy trong module.
def reconcile_saas_data_map(trusted_inventory_sources, current_registry):
    candidates = discovery.collect_approved_metadata_sources(
        trusted_inventory_sources
    )

    for app_candidate in candidates:
        app = registry.resolve_app_workspace(
            app_candidate.vendor_ref,
            app_candidate.workspace_ref,
        )

        # Do not infer that a broad OAuth grant means every field was sent.
        potential_access = scopes.resolve_effective_potential_access(
            app_candidate.oauth_grants
        )
        observed_flows = evidence.extract_scoped_flow_metadata(
            app_candidate.audit_events,
            app_candidate.connector_configuration,
        )

        registry.record_potential_access_separately(
            app, potential_access
        )

        for flow in observed_flows:
            owner = registry.require_accountable_owner_or_flag_unknown(app)
            contract = policies.find_approved_purpose_field_contract(flow)
            status = risk.review_flow_without_raw_payloads(
                flow, contract, owner
            )

            registry.upsert_versioned_flow_fact(
                app_ref=app.ref,
                source_ref=flow.source_ref,
                destination_ref=flow.destination_ref,
                purpose_ref=contract.purpose_ref if contract else None,
                data_categories=flow.safe_field_categories,
                evidence_method=flow.evidence_method,
                observed_at=flow.observed_at,
                status=status,
            )

            if status != "ACTIVE_APPROVED":
                remediation.notify_owner_with_safe_metadata(
                    app, flow, status
                )

    drift.compare_effective_config_with_versioned_map(current_registry)
    retention.enqueue_review_for_aged_or_unknown_evidence()
    audit.record_safe_reconciliation_summary()
~~~

### Giới hạn của automation

- **Không có source 100% toàn diện:** browser extensions, personal devices, manual downloads và cloud-to-cloud traffic có thể không được quan sát.
- **Vendor API có rate limits/schema drift:** retry có backoff và không tự quét tất cả raw SaaS records.
- **DLP detector có false positives/negatives:** metadata discovery không chứng minh content hoàn toàn sạch.
- **OAuth scope là potential access**, không phải actual per-record transfer.
- **Owner review cần thiết:** automation không thể quyết định mục đích hợp pháp hay nghĩa vụ contract chỉ bằng tên field.
- **Privacy of telemetry:** IdP/user activity map cũng có dữ liệu cá nhân, cần quyền và thời hạn giữ.

### Không bắt đầu bằng export tất cả SaaS data

Để lập data map, ưu tiên **metadata APIs, schema, field mappings, counters và synthetic test payloads**. Không dump toàn bộ CRM/helpdesk/HR records vào một data lake “phục vụ inventory”, vì điều đó tạo ra **một bản sao nhạy cảm mới** trái mục đích minimization.

## 32. Data map change management và field drift

SaaS có thay đổi **config bằng giao diện**, nhiều khi không qua deployment repository. Chính vì vậy data map cần **review triggers và continuous checks**.

| Change trigger | Thay đổi có thể phát sinh | Phản ứng |
| --- | --- | --- |
| **New SaaS workspace** | Một bản copy/region/role set mới. | Assign owner, classify flows, approve hoặc restrict. |
| **New custom field** | Tăng PII hoặc free text trong export. | Default exclude, field review, integration contract test. |
| **New OAuth grant** | Third-party app có quyền mới. | Review scopes/recipient/purpose, revoke nếu chưa duyệt. |
| **Webhook target change** | Dữ liệu gửi sang endpoint không xác minh. | Verify endpoint/contract, disable flow nếu không hợp lệ. |
| **SaaS AI feature toggled** | Ticket/doc dữ liệu đi tới model/vendor chain. | Review purpose, retention, recipients và output copies. |
| **Vendor subprocessor changed** | Bên xử lý/region mới. | Contract/privacy/security review theo scope. |
| **New export/dashboard** | Report link ngoài tổ chức. | Field/row/small-cell checks, guest/access controls. |
| **Role/guest policy changed** | Data xem/export được nhiều hơn. | Effective access diff và high-impact approval. |
| **Retention config changed** | Data giữ ngắn/dài hơn. | Owner/hold review, copy and deletion impact. |
| **SaaS migration/termination** | Full historical export và import. | Transfer manifest, purge old tenant, revalidate rights. |
| **Incident/deletion request** | Cần biết tất cả downstream copies. | Query map, reconcile outcomes, freeze evidence. |

### Change lifecycle

1. **Detect:** config diff, schema change, new connector, owner attestation hoặc incident.
2. **Classify:** data categories, recipient/location, threat/impact.
3. **Compare to approved contract:** fields/rows/purpose/permissions/retention.
4. **Authorize/remediate:** exclude fields, narrow scope, disable flow, adjust controls.
5. **Test:** synthetic marker/contract test và actual effective permissions nếu có.
6. **Publish version:** map_version, effective_at, reviewer, evidence refs, known gaps.
7. **Monitor:** run-time drift, unexpected egress, change frequency.

### Không tự sửa map để “hợp thức hóa” flow trái policy

Nếu phát hiện một connector tự gửi **customer_address** ra marketing SaaS, không cập nhật YAML **allowed_fields += address** rồi gọi là xong. Cần **đánh giá necessity, authority và xử lý dữ liệu đã xuất**, sau đó mới phê duyệt thay đổi hoặc rollback.

## 33. Vendor onboarding và offboarding dựa trên data map

### Onboarding checklist theo flow

1. Xác định **purpose và business owner**, dự kiến dữ liệu/đối tượng/fields.
2. Đánh giá **vendor/subprocessor/country/contract** theo phạm vi thực.
3. Kiểm tra **SaaS tenant/account**, plan features, support access và retention.
4. Thiết kế **minimal data contract** và row/tenant authorization.
5. Chọn integration qua **scoped OAuth/API** thay vì export CSV hoặc key admin toàn quyền nếu không cần.
6. Bật **SSO/SCIM/role/export/guest restrictions**, key rotation, audit, DLP nơi hỗ trợ.
7. Test **actual fields, destination, identity, log masking và deletion behavior** bằng fixture giả.
8. Tạo **copy/recipient registry**, retention schedule và backup/restore constraints.
9. Publish **versioned map** với owner, evidence và follow-up gaps.

### Offboarding/decommission

1. Ngừng **future ingestion/egress**, disable connectors, revoke OAuth/token/webhook.
2. Kiểm kê **records, attachments, exports, AI derivatives, logs, guest links và vendor copies**.
3. Đối chiếu **retention/hold/contract**; không phá dữ liệu cần giữ đúng scope.
4. Lập **deletion/export/portability plan** có manifest và identity mapping.
5. Thực thi **vendor deletion API/console/support workflow** theo account có quyền.
6. Nhận **per-target confirmation** hoặc vendor evidence; ghi unknown.
7. Quản lý **backups, recycle bins và restore restrictions** cho bản vendor còn trong window.
8. Đóng access/certificates, account subscriptions và privileges.
9. Giữ metadata map/hồ sơ quyết định theo retention cần thiết; không giữ raw exported CSV như audit.

### Cẩn trọng khi chuyển SaaS

Migration có thể **đổi schema, field names, IDs, consent/preference flags và retention semantics**. Không được coi full export từ vendor A và full import sang vendor B là trung lập: đây là **một luồng data mới** cần necessity/recipient/location checks và xử lý **leftover migration copies**.

## 34. Incident response: SaaS data map là impact engine

Khi phát hiện **OAuth token bị lộ, public sharing link, CRM export bất thường hoặc SaaS AI integration ngoài chính sách**, map giúp xác định **source categories, tenants, recipients, copies và scope có thể bị ảnh hưởng**.

### Runbook ví dụ: marketplace app đọc contact trái phép

1. **Contain:** xác định app/client ID, grantor, scopes; disable/revoke token theo authority.
2. **Preserve evidence:** giữ OAuth/audit/config metadata có kiểm soát, không in full contacts vào ticket.
3. **Resolve scope:** workspace/tenant, fields thực tế hoặc có thể truy cập, timestamps, download/transfer evidence.
4. **Map downstream:** app vendor/subprocessors, exports, external recipients, cached copies.
5. **Classify impact:** sensitivity, number/category of subjects, purpose, regions, known/unknown.
6. **Correct controls:** narrow scopes, remove unsafe connector, field mapping, recipient allowlist và worker identity.
7. **Deletion/notification:** liên hệ vendor/recipient qua đúng contract/process; track outcomes.
8. **Reconcile:** ngăn sync loops/replay re-create copies hoặc reuse stale credentials.
9. **Review obligations:** privacy/legal/security owner quyết định bước thông báo/giữ evidence theo quy định và hợp đồng thực tế.
10. **Update map and tests:** bổ sung đường phát hiện, evidence gaps và regression checks.

### Phân biệt chứng cứ và giả định

Nếu một OAuth app có **contacts.read** từ tháng trước nhưng audit chỉ thấy ba API calls, không kết luận nó đã **download tất cả contacts**; đồng thời không tự giới hạn ảnh hưởng chỉ ba records nếu vendor logs thiếu. Báo **observed scope, maximum potential scope, uncertainty và evidence needed**.

### Không làm lộ thêm dữ liệu khi điều tra

Một incident ticket đính kèm **full CRM export** để “minh họa” làm tăng diện tiếp xúc. Ưu tiên **count/ranges/opaque IDs/safe evidence refs**, với raw forensic samples ở kho restricted nếu có căn cứ và approval.

## 35. Risk scoring và ưu tiên remediation

Một SaaS data map có thể có hàng trăm flows. Ưu tiên review theo **tác động thực tế**, tránh chỉ dựa tên vendor hoặc số lượng users.

| Dimension | Câu hỏi |
| --- | --- |
| **Data sensitivity** | Confidential/Restricted, free-text/secret, employee/customer/third-party data? |
| **Volume and aggregation** | Một contact hay hàng triệu records? Liên kết nhiều hệ/tenant không? |
| **Access breadth** | Vai trò users, export permission, guest links, broad OAuth grants? |
| **Recipient trust and geography** | Vendor/subprocessor ngoài hợp đồng, unknown region, onward sharing? |
| **Purpose fit** | Có contract field-level và authority hiện hành không? |
| **Detection coverage** | Có audit/DLP/API logs không? Bao nhiêu đường UNKNOWN? |
| **Retention/deletion ability** | Có schedule, delete API, backup expiry, external outcome tracking không? |
| **Exposure frequency** | Batch export hàng ngày hay event tối thiểu? |
| **Control-plane changeability** | User có thể bật export/app/AI tự do không? |
| **Business criticality** | Tắt flow có ảnh hưởng support/order không? Có phương án chuyển đổi? |

### Không cho risk score vượt hard prohibition

Một flow bị cấm theo policy hoặc không có quyền dùng dữ liệu **không được phép chỉ vì điểm risk score thấp hoặc đã được mã hóa**. Score là công cụ **xếp ưu tiên remediation**, còn quyết định **allow/deny** dựa vào authority/purpose/data protection conditions.

### Ví dụ nhóm xử lý

- **High priority:** SaaS AI connector đọc full support tickets có PII, recipient và retention UNKNOWN.
- **High priority:** OAuth client có contact export toàn tổ chức nhưng không owner/active review.
- **Medium priority:** scheduled dashboard export có aggregate nhưng small-group checks chưa rõ.
- **Lower priority sau xác minh:** internal report chỉ có tổng số đã được duyệt, giới hạn recipients và retention, flow tested.

Đây chỉ là **gợi ý định tính**, không phải phân loại rủi ro tự động cho mọi tổ chức. Cần owner/risk assessment có dữ kiện cụ thể.

## 36. KPI và dashboard theo dõi SaaS data map

Một số liệu **“100% SaaS đã kiểm kê”** có thể gây hiểu lầm khi chỉ dựa trên IdP catalog. Đo lường phải ghi **denominator, discovery sources, coverage limitations, evidence freshness và purpose/field completeness**.

| KPI | Ý nghĩa | Điều không nên suy |
| --- | --- | --- |
| **Discovered SaaS coverage** | Tỷ lệ apps/workspaces đã xác định trong universe kiểm kê. | Không có shadow apps ngoài nguồn quan sát. |
| **Owner assignment coverage** | SaaS/flows có business/data/app owner. | Owner đã phê duyệt mọi field/purpose. |
| **Purpose mapping coverage** | Active flows có purpose_ref và approval. | Runtime thực tế luôn theo đúng purpose. |
| **Field-level contract coverage** | Flows nhạy cảm có allowlist và schema version. | Vendor internal data usage hoàn toàn quan sát. |
| **Tenant/row scope coverage** | Flows có trusted row/tenant authorization rules. | Không có IDOR nếu chưa kiểm thử. |
| **Observed vs declared flows** | Tỷ lệ facts TESTED/OBSERVED và DECLARED/INFERRED. | Declared facts sai; chỉ là mức evidence khác. |
| **Evidence freshness** | High-risk flows còn trong review window. | Config không đổi sau lần kiểm tra cuối. |
| **Unowned OAuth grants** | Third-party apps thiếu owner hoặc expiry/review. | Mọi app có grant đã đọc được tất cả data. |
| **External sharing exposure** | Links/guest exports không có scope/retention. | Download logs luôn cho biết mọi offline copies. |
| **Region/subprocessor unknown rate** | Flows thiếu location/processor chain evidence. | Mọi UNKNOWN là vi phạm; cần triage và làm rõ. |
| **Copy retention coverage** | Managed copies có schedule/owner/deletion method. | Từng copy thực tế đã xóa đúng hạn. |
| **Deletion propagation outcomes** | DSAR/retention targets được reconcile. | Ack của SaaS chứng minh xóa mọi backup/offline copy. |
| **SaaS DLP channel coverage** | API, email, export, drive link được kiểm soát theo kênh. | Một DLP tool bao phủ mọi channel/vendor. |
| **Schema drift response** | Phát hiện field mới và review trước egress. | Tất cả unsanctioned scripts cũng đã ngừng. |
| **Incident impact resolution** | Flows/copies affected có evidence/owner. | Không có copy ngoài inventory. |

### Công thức có mẫu số xác định

~~~text
purpose_mapping_coverage =
  active_discovered_flows_with_current_purpose_review
  / active_discovered_flows_in_scope

field_contract_coverage =
  sensitive_active_flows_with_versioned_allowlist_and_runtime_test
  / sensitive_active_flows_discovered

retention_owner_coverage =
  discovered_managed_copies_with_owner_schedule_and_delete_method
  / discovered_managed_copies

recent_evidence_coverage =
  high_risk_active_flows_with_valid_evidence_in_review_window
  / high_risk_active_flows_discovered

deletion_target_reconciliation =
  required_saas_targets_with_scoped_outcome_or_valid_defer
  / required_saas_targets_from_approved_deletion_manifests
~~~

Khi denominator bằng 0, dùng **NO_DATA/NOT_APPLICABLE**, không mặc định 100%. Một KPI chỉ dựa **đã được phát hiện** phải luôn đi kèm **discovery coverage/unknown sources**; nếu chưa có visibility vào third-party exports, kết quả chỉ đúng trong phạm vi quan sát.

### Dashboard không cần raw customer list

Dashboard governance có thể dùng **app_ref, purpose_ref, classification tier, counts, timestamps, review_due, owner và evidence links**. Tránh hiện **emails, phone, full ticket content, access tokens hoặc unredacted sample payloads** cho mọi reviewer.

## 37. Ma trận kiểm thử SaaS data map

Kiểm thử phải chứng minh **map mô tả đúng thực tế hiện tại** và **các policy có điểm thực thi**. Dùng synthetic markers/fixtures, không xuất dữ liệu production thật chỉ để xác nhận integration.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **App discovery** | SaaS đã dùng nhưng ngoài SSO catalog. | Nguồn bổ sung phát hiện hoặc ghi coverage gap. |
| **Shadow SaaS** | Nhóm dùng trial có account riêng. | Flag unknown/unsanctioned, assign owner, không suy hợp lệ. |
| **Duplicate workspace** | Cùng vendor có prod và sandbox accounts. | Tách workspace refs, environments và recipients. |
| **Vendor account collision** | IDs trùng ở hai tenants. | Mapping gắn tenant/workspace, không trộn records. |
| **Orphan integration** | API key còn active nhưng nhân viên owner đã rời. | Alert/assign owner/revoke theo process. |
| **Broad OAuth grant** | App có contact read-all scope. | Potential exposure được ghi riêng khỏi observed flow. |
| **OAuth grant revoked** | App bị revoke nhưng đã sync dữ liệu. | Token disabled; downstream copies vẫn được follow-up. |
| **SCIM disable** | Nhân viên bị offboard. | Account access giảm; không claim exported files deleted. |
| **Unauthorized tenant** | Connector yêu cầu record tenant khác. | Deny trước source query/egress; no downstream write. |
| **Wrong destination** | Job đổi SaaS workspace hoặc URL. | Recipient/endpoint verification deny. |
| **Unapproved purpose** | Dùng order contact cho marketing. | Deny nếu không có purpose review/eligibility. |
| **Unexpected field** | CRM custom field thêm health note. | Contract test fail; unknown field không xuất. |
| **Full-entity payload** | Webhook gửi support_note ngoài field allowlist. | Detect/block/remediate theo policy, not auto-approve. |
| **Nested JSON** | PII nằm trong nested payload. | Schema/field scanner phát hiện theo path. |
| **Null/omitted semantics** | Field nhạy cảm xuất dưới dạng empty/placeholder. | Contract nêu omitted/masked semantics đúng. |
| **Wrong timestamp window** | Sync record đã hết điều kiện xử lý. | Row/time eligibility chặn. |
| **Unapproved full resync** | Connector chuyển delta thành full export. | Volume/scope guards và review trigger. |
| **Consent/processing change** | Customer không còn đủ điều kiện cho một purpose. | Current eligibility recheck; data map cập nhật. |
| **Webhook retry** | Lỗi mạng làm event gửi lặp. | Idempotency, no duplicate/shadow copy outside scope. |
| **Out-of-order event** | Old event ghi lại deleted CRM record. | Version/tombstone guard, no resurrection. |
| **Reverse ETL** | Data warehouse tái tạo contact đã xóa. | Reconciliation/source deletion guard. |
| **External sharing link** | Dashboard được share public. | Sharing policy/DLP/audit nhận diện và chặn/triage. |
| **Email attachment** | User export contacts rồi gửi qua email. | Map egress coverage hoặc gap, incident/retention workflow. |
| **Browser extension** | Extension được cấp quyền đọc SaaS UI. | Inventory/review capabilities; không giả 100% content visibility. |
| **Unscannable file** | Encrypted archive/file parser không hỗ trợ. | UNKNOWN/hold/review, không tự báo safe. |
| **DLP false positive** | Product code bị nhận là PII. | Tuning hẹp với regression tests, không tắt policy toàn kênh. |
| **DLP false negative** | PII biến thể không bị phát hiện. | Fixture regression, control layering và residual-risk report. |
| **Region unknown** | Vendor không cung cấp diagnostics region. | Map ghi UNKNOWN, owner follow-up, không đoán. |
| **Cross-border vendor change** | Subprocessor/location mới. | Contract/privacy/security review trước flow change nếu cần. |
| **Vendor AI feature** | Ticket summarizer bật mặc định sau update. | Review new purpose/copy/recipient trước sử dụng. |
| **AI training reuse** | SaaS vendor dùng raw input cho purpose khác. | Account/contract review và control; không tự suy settings. |
| **Attachment leak** | Ticket title bình thường, file chứa token giả. | Attachment classification/redaction riêng, exclude khỏi AI/export nếu chưa duyệt. |
| **Hidden spreadsheet column** | File export có cột customer phone bị ẩn. | Actual content inspection/test phát hiện. |
| **Recycle bin** | CRM API delete nhưng record còn recoverable. | Outcome phân biệt nonservable vs retention pending. |
| **Vendor backup** | SaaS chưa hỗ trợ purge từng record. | Backup expiry + restore reconciliation được ghi, không all erased. |
| **Recipient offline copy** | CSV đã tải khỏi cloud drive. | Revoke link khác physical deletion; external unknown/report limits. |
| **DSAR identity ambiguity** | Email alias trùng contact IDs. | Hold destructive action, verified mapping và review. |
| **Legal hold** | Ticket còn nghĩa vụ giữ độc lập. | Restrict use theo purpose, deferred đúng scope. |
| **SaaS offboarding** | App/connector bị tắt nhưng records còn. | Copy deletion/contract follow-up không bị bỏ qua. |
| **Restore stale grant** | SaaS sandbox restore config cũ với guest access. | Apply current IAM/recipient policy trước egress. |
| **Evidence drift** | Last check cũ, vendor thêm feature mới. | Review_due alert, evidence không tự remains TESTED indefinitely. |
| **Missing owner** | Flow active không có app/data owner. | REVIEW_REQUIRED/escalation, không coi compliant. |
| **Incident access** | OAuth app có scope rộng nhưng ít log. | Report observed/potential/unknown distinct. |
| **Sensitive audit sample** | Raw phone xuất hiện trong map evidence/logs. | Fail test, safe evidence refs và cleanup. |
| **Sandbox prod clone** | SaaS sandbox chứa production PII thật. | Risk review, masking/synthetic, retention/cleanup. |
| **Untracked SaaS export** | File xuất ra account khác không có copy_ref. | Discovery gap và remediation; không 100% coverage. |
| **Terminated vendor** | Old API key và copy còn sau offboard. | Revoke, delete where eligible, track backup/partner status. |

### Các tầng test nên có

- **Configuration test:** SaaS effective role, field mapping, webhook/AI settings, OAuth scopes.
- **Synthetic integration test:** marker giả đi qua source → SaaS đúng fields, no unapproved payload.
- **Metadata reconciliation test:** IdP/CASB/SSPM/vendor API/evidence links đối chiếu.
- **Lifecycle test:** record delete, recycle bin, restore, reverse-sync, export follow-up.
- **Privacy/security test:** negative authorization, PII scanner, cross-tenant, recipient và retention.
- **Human/vendor review:** nơi account API thiếu visibility về backup/internal processing.

### Negative side effects

Với request bị từ chối, kiểm tra không có **read ngoài tenant, SaaS create/update, webhook publish, export file, audit raw data hoặc external AI job**. Một service trả 403 **sau khi đã ghi vào SaaS** vẫn là lỗi bảo mật dù response là deny.

## 38. Gherkin: tiêu chí nghiệm thu SaaS data map và field controls

~~~gherkin
Feature: Versioned and verifiable SaaS data flows

  Scenario: A SaaS connector exports only approved fields
    Given an approved order follow-up flow allows order reference and status
    And the source record also contains address and payment reference
    When the trusted connector builds the outbound request
    Then the actual outbound payload contains only the contract fields
    And unauthorized fields are not serialized or logged

  Scenario: A connector cannot cross tenant boundaries
    Given workload A is authorized for tenant A only
    And tenant B has orders in the same source database
    When workload A requests synchronization of tenant B records
    Then no tenant B data is read into the outbound dataset
    And no destination SaaS write is made

  Scenario: An unknown custom field requires review
    Given the SaaS source adds a new free-text custom field
    And the approved data contract has not changed
    When a scheduled synchronization job executes
    Then the unapproved field is excluded or the job is held
    And an owner review is recorded

  Scenario: A broad OAuth grant is potential access, not observed transfer
    Given a third-party app has a read-all contacts scope
    But no reliable transfer evidence is available
    When the SaaS inventory is reconciled
    Then potential access is recorded separately from observed flows
    And the actual data transfer status remains unknown

  Scenario: An old webhook cannot resurrect a deleted SaaS record
    Given a customer record was legitimately deleted for a purpose
    And current deletion state is recorded independently
    When a stale source event is retried by an integration
    Then the connector checks the current eligibility and version
    And the record is not recreated against the deletion decision

  Scenario: Disabling a connector does not assert downstream erasure
    Given a CRM connector previously synchronized customer contacts
    When an administrator disables its OAuth credentials
    Then future authorized reads through those credentials are blocked
    And existing SaaS copies remain in the deletion or retention workflow

  Scenario: A SaaS AI feature creates an additional processing edge
    Given a helpdesk tenant enables automatic ticket summarization
    When the flow inventory evaluates the new configuration
    Then the AI recipient and purpose must be reviewed
    And prompts, outputs and derived copies receive lifecycle mapping

  Scenario: Unknown vendor diagnostic locations remain explicit
    Given the vendor confirms primary storage location
    But diagnostic log location has not been verified
    When the SaaS data map is published
    Then primary storage records its declared location
    And diagnostic log location is marked unknown

  Scenario: A deletion request is reconciled across known SaaS copies
    Given a verified request affects a CRM record, helpdesk ticket and export
    When the deletion coordinator queries the data map
    Then each target receives a scoped action or valid retention deferral
    And outcomes are recorded separately
    And offline copies without evidence are not marked physically erased

  Scenario: Vendor recycle bin state is not physical purge
    Given a SaaS API accepts deletion of a contact record
    But the record remains recoverable in a recycle bin
    When deletion results are reported
    Then the outcome distinguishes logical non-servability from purge
    And the remaining retention window is tracked

  Scenario: A shared dashboard does not bypass row and field policy
    Given a report contains sensitive customer-level data
    And a user proposes an external public link
    When the sharing policy evaluates the request
    Then the flow is denied or transformed to an approved data product
    And no unauthorized customer rows are exported

  Scenario: Saas offboarding includes copy and credential cleanup
    Given a vendor account is approved for retirement
    When its integrations and workspace are decommissioned
    Then active credentials and sync jobs are revoked or disabled
    And managed data copies and downstream obligations are reconciled
    And the historical flow map remains available under its own schedule

  Scenario: A new SaaS fact never becomes observed without evidence
    Given a vendor document declares a retention policy
    But the exact tenant setting has not been tested
    When the map evidence record is created
    Then the evidence is labeled declared
    And its source, date and known gaps are retained

  Scenario: Data mapping uses safe synthetic test payloads
    Given a synthetic test record contains a distinctive fake marker
    When integration discovery and audit validation run
    Then the marker can verify intended routing in the controlled test
    And raw user data is not copied to the map or general evidence logs
~~~

**Gherkin chỉ là acceptance criteria minh họa, không phải bằng chứng test đã chạy**. Hệ thực cần fixtures, API access, controlled vendor test tenants, policy stubs, test identities và per-target evidence. Vendor capabilities có thể khác; đánh dấu gap thay vì tạo assertion không thể quan sát.

## 39. Tình huống xuyên suốt: customer data trên sáu dịch vụ SaaS

### 39.1. Bối cảnh

Một nền tảng bán hàng đa tenant có data source:

~~~text
tenant_ref, customer_ref, order_ref, order_status,
contact_email, contact_phone, delivery_address,
support_note, issue_category, payment_reference,
marketing_preference, location_code, updated_at,
retention_ref, deletion_version
~~~

Sáu SaaS/đích liên quan:

1. **CRM** nhận thông tin phục vụ quan hệ khách và trạng thái đơn.
2. **Helpdesk** nhận ticket, mô tả sự cố và file đính kèm.
3. **Email SaaS** gửi transactional notification.
4. **Marketing automation** có audience synchronization.
5. **Analytics SaaS** nhận events/metrics và tạo dashboards.
6. **AI summarization SaaS** tóm tắt ticket nếu được bật có điều kiện.

Ngoài ra có **cloud drive report exports**, **marketplace automation app**, **vendor backup/recycle bins**, SSO/SCIM/OAuth grants và một **warehouse reverse ETL** đồng bộ trạng thái về CRM.

### 39.2. Data map ban đầu bị thiếu gì?

Ban đầu nhóm chỉ ghi:

~~~text
App        Vendor       Data
CRM        Vendor A     Customer data
Helpdesk   Vendor B     Tickets
Marketing  Vendor C     Contacts
Analytics  Vendor D     Events
~~~

Danh sách này **không đủ** để xác minh purpose-to-field, quyền, downstream recipients, region, backups, exports hoặc deletion. Không thấy **email SaaS**, **AI summarization**, **marketplace app**, **cloud drive** và **warehouse reverse ETL**; cũng không biết CRM nhận raw phone/address hay chỉ email/order_ref.

### 39.3. Lập bản đồ theo flow IDs

| ID | Hướng | Mục đích | Fields/transform | Owner/evidence và gap |
| --- | --- | --- | --- | --- |
| **F-01** | Order API → CRM | Theo dõi đơn hiện hành. | Token khách, email có điều kiện, order_ref/status. | App owner, test payload; kiểm tra custom fields. |
| **F-02** | Support API → Helpdesk | Xử lý ticket có case cụ thể. | Ticket ref, safe issue category, order ref/status, redacted note nếu cần. | Support owner; attachment/OCR cần review. |
| **F-03** | Notification → Email SaaS | Thông báo giao dịch. | Recipient address, template ref, minimal variables. | Messaging owner; sent email và provider retention. |
| **F-04** | CRM → Marketing SaaS | Campaign theo đủ điều kiện. | Approved segment + contact theo preference. | Marketing owner; processing basis/opt-out. |
| **F-05** | Aggregator → Analytics SaaS | Báo cáo vận hành. | Grouped date/region/count. | Analytics owner; small-group/export review. |
| **F-06** | Helpdesk → AI Summarizer | Tóm tắt ticket để hỗ trợ case. | Redacted text, scoped case ref. | Pending review nếu feature mới bật. |
| **F-07** | Analytics → Cloud Drive | Chia báo cáo nội bộ. | Aggregate report. | Data owner; external link/guest scope. |
| **F-08** | CRM → Marketplace App | Automation giữa hệ. | Unknown until scopes/payload tested. | REVIEW_REQUIRED; possible broad contact read. |
| **F-09** | Warehouse → CRM | Re-sync contact status. | Only eligible current values and tombstones. | Data platform owner; tránh data resurrection. |
| **F-10** | Vendor tenant → backup/recycle | Recovery/lifecycle. | SaaS records theo lịch/contract. | Vendor statement; physical erase method unknown. |

**Không được xem F-06/F-08 đã duyệt** khi chỉ biết feature hoặc OAuth client tồn tại. Map phân biệt **POTENTIAL, ACTIVE_OBSERVED, DECLARED và REVIEW_REQUIRED** trên facts liên quan; app-level sanctioned không thay approval cho từng purpose.

### 39.4. Các nguy cơ bị che bởi bản đồ đơn giản

| Tình huống | Điều bị bỏ sót | Tác động |
| --- | --- | --- |
| **CRM contact.export = true cho nhiều users** | Offline CSV từ sales agents. | Bản copies không thể revoke bằng API xóa contact. |
| **Helpdesk attachment là hóa đơn thật** | Nội dung nhạy cảm trong PDF/OCR. | AI summarizer hoặc vendor support thấy field không cần. |
| **Marketing SaaS nhận contact qua CRM native connector** | Dùng lại email cho purpose khác. | Purpose creep nếu thiếu review/eligibility. |
| **Analytics report có link chia công khai** | Report rời authorized viewers. | Small groups/IDs có thể bị tiết lộ. |
| **OAuth app có broad contacts.read** | Potential access rộng và owner không rõ. | Cần review/revoke, chưa đủ bằng chứng actual download. |
| **Vendor AI feature mới tự bật** | Thêm processing/recipient/retention mới. | Contract/gap thay đổi không qua code deploy. |
| **Warehouse full resync hằng đêm** | Tái tạo CRM record đã xóa. | Deletion không bền vững, sync loop. |
| **CRM recycle bin và immutable backup** | Record không còn UI nhưng vẫn recoverable. | Không thể claim physical erasure mọi target. |

### 39.5. Sơ đồ với điểm enforcement

~~~mermaid
flowchart TD
    BUS["Approved business purposes"] --> PDP["Purpose/tenant/field policy"]
    DB[("Orders and support sources")] --> PEP["Trusted extraction / minimization PEP"]
    PDP --> PEP
    PEP --> CRM[("CRM SaaS")]
    PEP --> HELP[("Helpdesk SaaS")]
    PEP --> EMAIL["Transactional email SaaS"]
    PEP --> AGG["Aggregation and small-group checks"]
    AGG --> ANA[("Analytics SaaS")]
    CRM --> MKT["Marketing connector with separate eligibility"]
    CRM --> OAUTH["Marketplace OAuth app"]
    HELP --> AI["AI feature, separate purpose review"]
    ANA --> DRIVE["Report export and share ACL"]
    W[("Warehouse older snapshot")] --> REV["Reverse ETL with current deletion guard"]
    REV --> CRM
    CRM --> COPY[("Copies, recycle bin, backups")]
    HELP --> COPY
    EMAIL --> COPY
    DEL[("Current deletion and consent/purpose state")] --> PEP
    DEL --> REV
    COPY -. "Outcomes/evidence" .-> MAP[("SaaS data map and audit")]
    OAUTH -. "Scopes / unknown actual reads" .-> MAP
    AI -. "Recipient and retention" .-> MAP
~~~

**PDP/PEP là logic thiết kế**, không hứa vendor tự hỗ trợ mọi field/row controls. Nếu **CRM → marketing** là native vendor connector mà không thể áp source-side PEP, cần **restrict destination access/config, minimize data persisted in CRM, disable unsupported connector hoặc thay workflow** theo risk/contract; không vẽ PEP rồi coi kiểm soát đã tồn tại.

### 39.6. Sự kiện xóa: một khách đã hết mục đích

Giả sử customer **C-DEMO-042** có yêu cầu xóa/hạn sử dụng theo điều kiện được duyệt. Ngoài source DB, map truy ra **CRM contact, helpdesk ticket, analytics event copy, marketing audience membership, email provider logs, AI summary và CSV export**.

Trình tự hợp lý:

1. Verify **subject, tenant, action và purpose**; kiểm tra retention/hold theo từng activity.
2. Tìm **vendor record IDs** qua scoped mapping; không match chỉ theo email khi còn mơ hồ.
3. Chặn **new sync/reverse ETL, future marketing/AI use** trái điều kiện.
4. Lập **deletion manifest** cho CRM/helpdesk/marketing/analytics/AI/export targets.
5. Thực thi delete/restrict/expire theo **vendor API/UI/contract** đã xác minh.
6. Ghi **target outcomes**; một SaaS API 202 là accepted, chưa chắc physical purge.
7. Đối soát **recycle bin, backup windows, downloaded CSV và external recipients** theo mức kiểm soát.
8. Test **replay từ warehouse** không tạo lại contact, kiểm tra stale queue/job và vendor restore.
9. Báo **completed for verified managed targets / pending / unknown** trung thực.

### 39.7. Vendor không công bố nơi lưu diagnostic logs

Nếu Primary ở region X đã được xác minh, nhưng vendor không cho biết diagnostic processing location, bản đồ giữ **diagnostic_location=UNKNOWN, evidence=DECLARED/REQUESTED_INFO, owner và due date**. Không điền region X cho mọi bản copy. Quyết định sử dụng flow nhạy cảm tiếp hay không phải qua **risk/privacy/vendor review** theo mức chấp nhận được.

### 39.8. Bài học quan trọng

Một SaaS data map tốt cho phép trả lời **cụ thể**: customer phone có đi tới AI không, OAuth app nào có thể đọc CRM, marketing use có khác transactional support không, ai đã export report, nếu xóa record thì vendor/copy nào còn pending, và trường hợp mất vendor sẽ ảnh hưởng data categories/tenants nào. Nó không hứa kiểm soát các bản sao vượt thẩm quyền mà không có evidence.

## 40. Bài tập thực hành: lập SaaS data map cho hệ thống quản lý nhân sự

### 40.1. Đề bài

Một tổ chức dùng:

- **HRIS SaaS** để quản lý nhân viên và hồ sơ.
- **Payroll SaaS** để chi trả lương.
- **Recruiting/ATS SaaS** để xử lý ứng viên.
- **Document signing SaaS** cho hợp đồng.
- **Cloud drive SaaS** để lưu bản ký.
- **Email/calendar SaaS** cho lịch phỏng vấn.
- **AI transcription SaaS** được một nhóm thử nghiệm cho buổi phỏng vấn.
- **Analytics SaaS** cho báo cáo nhân lực.
- **Automation platform** dùng OAuth để đồng bộ HRIS → payroll và ATS → drive.
- **Backup/retention service** do vendor quản trị, có sandbox HRIS và external auditors.

Các categories gồm:

~~~text
employee_ref, candidate_ref, legal_name,
work_email, personal_email, phone, residential_address,
salary, bank_reference, contract_file_ref,
recruitment_note, interview_transcript, job_role,
employment_status, department, join_date, termination_date,
manager_ref, consent_or_processing_state, retention_ref
~~~

Thiết kế ban đầu:

~~~text
1. Một bảng ghi tên SaaS và số tài khoản, không có field map.
2. HRIS tự gửi full profile cho payroll, kể cả recruitment notes.
3. ATS sync toàn resume/interview notes vào cloud drive public folder.
4. AI transcription trial nhận full interview audio nhưng không ai review vendor.
5. OAuth integration được cấp read-all HRIS; owner đã nghỉ việc.
6. Payroll admin có thể export toàn bộ bảng lương, không có audit rõ.
7. Một app marketing/recruiting dùng lại candidate emails sau khi tuyển xong.
8. Sandbox HRIS được clone từ production và để mở cho developers.
9. HRIS xóa employee trên UI rồi coi cả payroll/drive/email đã xóa.
10. Contract và data residency chỉ ghi tên vendor, không ghi region theo flow.
11. Bản resume cũ vẫn còn trong attachments/recycle bin/backup.
12. DLP chỉ chạy outbound email; SaaS API/webhook không được đo coverage.
~~~

### 40.2. Yêu cầu người học

1. Xác định **danh sách app/workspace**, sanctioned/unsanctioned và owner, phân biệt sandbox/prod.
2. Vẽ **L0 diagram** toàn bộ HRIS, payroll, ATS, e-sign, drive, AI, email, analytics và automation.
3. Phân rã thành **L1 flows** có source, destination, purpose, data categories, subject types và region.
4. Chọn ít nhất **ba flows nhạy cảm để lập L2 field contracts** với allowlist, row/tenant scope và transform.
5. Thiết kế **purpose-to-field matrix** cho payroll processing, recruitment, e-sign, workforce aggregate analytics và AI transcription.
6. Xác định trường **không cần** gửi sang payroll và giải thích lý do.
7. Kiểm kê **OAuth scopes, workload owners, SSO/SCIM, exports và guest links**.
8. Phân biệt **potential OAuth access** với **observed data transfer**.
9. Thiết kế **vendor/subprocessor/region evidence** và chỗ đánh dấu UNKNOWN.
10. Đề xuất **data classification** cho salary, bank ref, resume, interview audio và HR analytics.
11. Đề xuất **annotation/transcription privacy**: consent/purpose, recipient, redaction và retention theo bối cảnh.
12. Thiết kế **copy registry** gồm attachments, drive revisions, recycle bin, interview transcripts, vendor backup và downloaded exports.
13. Tạo **YAML/JSON map entry** cho HRIS → payroll và ATS → AI service.
14. Viết **SQL schema/query** tìm flows nhận bank_reference hoặc thiếu retention owner.
15. Xây **pseudocode discovery** từ IdP/OAuth, HRIS/ATS configurations, export logs, contracts và owner review.
16. Thiết kế **SCIM/offboarding** để chặn login nhưng vẫn xử lý downstream copies.
17. Đề xuất **retention/deletion** cho ứng viên không được tuyển, nhân viên nghỉ việc và lawful hold; không đặt một thời hạn pháp lý chung nếu chưa có căn cứ.
18. Xây **identity matching** giữa employee_ref/candidate_ref/vendor_record_ref, tránh xóa theo email string không xác minh.
19. Thiết kế **deletion/DSAR workflow** với per-target outcomes và chống restore/sync resurrection.
20. Đưa ra **DLP/CASB/SSPM coverage matrix** kèm unsupported paths.
21. Lập **ít nhất 15 test cases**: wrong department/tenant, new custom field, broad OAuth, unscannable file, public folder, stale evidence, AI training reuse, backup restore.
22. Viết **incident runbook** khi một public drive link chứa contracts bị chia sẻ ra ngoài.
23. Định nghĩa **KPI** cho owner/purpose/field contract/region/evidence freshness/copy retention/deletion coverage.
24. Nêu **những điều chưa thể xác minh chỉ từ SaaS API** và cách ghi UNKNOWN cùng owner.

### 40.3. Gợi ý purpose-to-field cho một số luồng

| Luồng | Fields cần hoặc có điều kiện | Fields không nên tự gửi |
| --- | --- | --- |
| **HRIS → payroll** | Verified employee ref, payroll period, approved pay components và payout reference theo hợp đồng/quyền. | Interview transcript, unrelated recruiting notes, full HR support comments. |
| **ATS → interview scheduling** | Candidate contact/calendar time và job ref tối thiểu. | Bank reference, full candidate history và private assessments không cần. |
| **HRIS → aggregate analytics** | Department/time buckets, headcount counts với disclosure control. | Raw salary/addresses/direct IDs nếu không cần cho report. |
| **E-sign → drive** | Approved final contract và status/ref. | Extra draft versions hoặc entire HRIS record. |
| **ATS → AI transcription** | Audio/metadata chỉ khi purpose và vendor được phép. | Tự động gửi mọi interview recording không review. |

### 40.4. Đầu ra kỳ vọng

Người học nộp **app/workspace inventory, Mermaid flow map, field-level contract table, recipient/subprocessor register, evidence matrix, retention/copy registry, YAML/JSON examples, SQL queries, DSAR runbook, 15+ test cases và dashboard KPIs**. Bài đạt khi chứng minh được **luồng nào đã quan sát, luồng nào mới là potential, dữ liệu nào có quyền xuất và nếu xóa/thu hồi thì các bản sao được quản trị đến đâu**.

## 41. Anti-pattern khi xây dựng SaaS data map

| Anti-pattern | Vì sao nguy hiểm | Hướng đúng |
| --- | --- | --- |
| **Một bảng chỉ ghi tên vendor.** | Không biết data, purpose, recipient, copies. | App/workspace/flow/field registry với stable refs. |
| **Mỗi vendor chỉ có một region.** | Primary, backup, support, subprocessor khác location. | Region theo activity/copy, evidence/UNKNOWN. |
| **Có SSO là đã least privilege.** | Effective roles, guests, OAuth apps vẫn rộng. | SSO + RBAC/object/field/export reviews. |
| **SCIM deprovision = data erased.** | External CSV, backups, shared records vẫn còn. | Identity lifecycle khác data deletion. |
| **OAuth scope = actual download.** | Potential access bị nhầm observed transfer. | Separate observed vs potential, evidence. |
| **Không có SSO log nghĩa là không có SaaS.** | Shadow accounts/direct cloud-to-cloud flows. | Multi-source discovery và coverage gaps. |
| **Bất kỳ SaaS có chứng nhận đều được phép nhận PII.** | Certification không thay purpose/field/recipient. | Specific processing + data contract review. |
| **Public data được phép dùng cho mọi AI training.** | Source terms/rights và xử lý có thể giới hạn. | Provenance, purpose và data-use conditions. |
| **Vendor DPA = mọi processing activity đã được duyệt.** | Account có thể bật tính năng/recipient mới. | Contract + runtime settings/flow review. |
| **Encryption làm data thành Public.** | Recipient có key vẫn đọc, impact vẫn còn. | Duy trì classification theo sensitivity. |
| **Chỉ kiểm kê DB nội bộ.** | SaaS exports, helpdesk/marketing/AI copies bị bỏ sót. | Map source → SaaS → downstream copies. |
| **Sync full entity cho tiện.** | Gửi fields không cần, kể cả secret/free-text. | Source-side projection và field allowlist. |
| **Drop PII ở CRM sau khi gửi full JSON.** | Raw data đã rời trust boundary. | Minimize trước egress. |
| **Chỉ map một chiều cho sync hai chiều.** | Reverse ETL có thể đẩy stale data về nguồn. | Hai flow IDs, deletion/version guards. |
| **Webhook event name thay field contract.** | OrderUpdated có thể chứa full customer. | Actual nested payload schema testing. |
| **Coi webhook queue/retry không lưu data.** | DLQ/staging có thể chứa payload. | Copy registry và TTL/ACL. |
| **Cho phép arbitrary destination URL.** | SSRF/exfiltration tới recipient không duyệt. | Trusted endpoint/recipient registry, network controls. |
| **Client tự truyền approved=true.** | Quyền tự khai có thể bypass policy. | Server-derived policy decision/manifest. |
| **Một OAuth token cho mọi tenant.** | Blast radius, cross-tenant reads. | Scoped workload identity và tenant authorization. |
| **Quyền xem = quyền export.** | Bulk offline copies không có retention. | Separate view/download/export/share permissions. |
| **Ai có workspace admin cũng được xem mọi PII.** | Insider exposure quá mức. | SoD/JIT support và data access boundaries. |
| **Không ghi custom fields.** | New notes/PII đi theo auto-sync. | Schema drift detection, default exclude. |
| **Không đọc attachment vì title không nhạy cảm.** | PDF/ảnh chứa thông tin ngoài schema. | Attachment classification và safe content checks. |
| **Giấu cột spreadsheet rồi gọi redacted.** | Hidden column/metadata vẫn xuất. | Actual file content validation. |
| **SaaS AI chỉ là một toggle UI.** | Thêm vendor/prompt/embedding/model copies. | New purpose/recipient/retention map. |
| **Một data-use setting áp mọi vendor plans.** | Plan/contract/config có thể khác. | Evidence theo account/service/version/date. |
| **Chỉ có DLP trên email là đủ.** | API/webhook/drive exports ngoài coverage. | Channel-by-channel DLP map. |
| **DLP detection pass = không còn PII.** | False negatives/unscannable content. | Multiple controls, test fixtures, unknown state. |
| **Tắt toàn bộ DLP rule vì false positive.** | Tạo bypass rộng. | Hẹp theo scope và regression testing. |
| **Không xem subprocessor chain.** | Dữ liệu có thể rời vendor chính. | Recipient/contract/evidence registry. |
| **Đoán region từ trụ sở vendor.** | Nơi xử lý/lưu có thể khác. | Actual declared/observed facts và UNKNOWN. |
| **Vendor backup tự xóa ngay khi record delete.** | Immutable snapshots hoặc recycle bin còn data. | Logical vs physical status, expiry/restore guard. |
| **Token revoke = mọi bản sao đã xóa.** | Data đã được download/cache ngoài. | Downstream deletion follow-up. |
| **Link expiry = physical erasure.** | Object hoặc offline copy vẫn còn. | Access revocation và copy deletion riêng. |
| **Tắt integration và xóa dòng flow khỏi map.** | Mất lineage, ảnh hưởng incident/DSAR. | RETIRED + historical evidence/retention. |
| **Xóa vendor record chỉ theo email string.** | Alias/tái sử dụng dẫn đến delete nhầm. | Tenant/vendor IDs, verified mapping. |
| **Không chặn reverse-sync sau deletion.** | Record đã xóa tái xuất hiện. | Version/tombstone/current eligibility guard. |
| **Legal hold cho phép reuse trong marketing.** | Retention không trao training/sharing rights. | Hold và purpose/access tách biệt. |
| **Export CRM để lập data map.** | Tạo thêm một kho raw PII không cần. | Metadata/schema/synthetic tests. |
| **Audit evidence chứa full customer record.** | Rò dữ liệu qua governance catalog. | Safe refs, restricted evidence store. |
| **Một screenshot cũ luôn là evidence hiện hành.** | SaaS config/feature thay đổi nhanh. | Review window, drift monitor và versioning. |
| **UNKNOWN được tính PASS.** | Ẩn lỗ hổng vendor/region/export. | Track owner, confidence, follow-up. |
| **Có một dashboard nhưng không có owner.** | Cảnh báo không ai xử lý, stale map. | RACI, review cadence và escalations. |
| **Dùng risk score để hợp thức hóa flow bị cấm.** | Lấn át hard purpose/privacy prohibition. | Separate allow/deny và risk prioritization. |

## 42. Checklist xây dựng SaaS data map có thể kiểm chứng

### A. Xác định phạm vi và quyền sở hữu

1. **Có danh sách sanctioned SaaS và workspace/account ID chưa?**
2. **Đã khảo sát shadow apps, trials, subaccounts, guest workspaces trong phạm vi được phép chưa?**
3. **Mỗi app/flow có business owner, data owner, app operator và vendor contract owner chưa?**
4. **Production, sandbox, development và personal workspaces được phân biệt chưa?**
5. **Có định danh source assets và business processes/purposes không?**
6. **Bản đồ phân biệt L0/L1/L2 và ưu tiên field-level cho high-risk flows không?**
7. **Đã phân loại subjects: customers, employees, candidates, vendors, third parties chưa?**
8. **Có taxonomy nhãn Public/Internal/Confidential/Restricted hoặc hệ nhãn phù hợp không?**
9. **Data map itself có IAM/encryption/retention do chứa metadata nhạy cảm không?**

### B. Mục đích, dữ liệu và luồng

10. **Mỗi flow có source, destination, direction, channel và stable flow_ref chưa?**
11. **Có processing purpose/condition được review theo activity, không chỉ app-level không?**
12. **Có purpose-to-field matrix và allowlist tại điểm egress không?**
13. **Có row/tenant/object eligibility và volume/time limits không?**
14. **Có xử lý data categories/fields dẫn xuất và free-text/media/attachments không?**
15. **New custom fields và nested payloads bị default exclude/chặn review chưa?**
16. **Webhook/API/export/ETL/reverse ETL/email/calendar/drive/AI flows được khảo sát chưa?**
17. **SaaS-to-SaaS và cloud-to-cloud flows có được ghi riêng không?**
18. **Có tách potential access từ actual observed transfer không?**
19. **Có transform trước khi raw data rời source/trusted zone không?**
20. **Có đánh giá aggregate impact, small-group/linkability và derived scores không?**
21. **Có thể thay raw PII bằng token/aggregate/restricted service action không?**

### C. Quyền, vendor và location

22. **SSO/SCIM, effective SaaS roles, guests, export/download/share permissions được review chưa?**
23. **OAuth grants, API keys, service accounts có owner/scope/review/expiry không?**
24. **Đối tác/marketplace apps có recipient identity và purpose được phê duyệt không?**
25. **Có subprocessor/contract review cho từng processing chain không?**
26. **Primary, backup, support, AI/diagnostics processing locations được ghi riêng chưa?**
27. **Region/recipient UNKNOWN có owner và next action thay vì tự điền giả không?**
28. **Endpoint/transport credentials được xác minh và secret không nằm trong map không?**
29. **DLP/CASB/SSPM coverage được ghi theo channel và vendor limitations không?**
30. **Có kiểm soát export/download/bulk sync, không chỉ read-only UI không?**
31. **Vendor AI feature và data-use settings có evidence theo plan/account/version không?**

### D. Copies, retention và deletion

32. **Primary records, attachments, search, logs, recycle bins, exports và backups có copy registry không?**
33. **Mỗi copy có owner, classification, retention_ref và deletion method/limitation không?**
34. **Có xử lý offline downloads, public links, partner copies theo mức quan sát thực tế không?**
35. **SaaS retention có khớp mục đích/lịch đã duyệt và hold không?**
36. **Có tách source delete, SaaS logical delete, physical purge, backup expiry và recipient ack không?**
37. **Có verified subject-to-vendor IDs để xử lý DSAR/deletion/correction không?**
38. **Identity matching có chống alias/email collision và deletion nhầm không?**
39. **Reverse ETL, queue replay, restore có chặn data resurrection không?**
40. **Khi tắt OAuth/SCIM/integration, các copies cũ vẫn được theo dõi không?**
41. **Vendor decommission có migration exports, credential revoke, copy cleanup và retained evidence không?**
42. **SaaS sandbox chứa production clone có được mask/restrict và expire không?**

### E. Evidence, testing và operation

43. **Mỗi fact có evidence method OBSERVED/TESTED/DECLARED/INFERRED/UNKNOWN không?**
44. **Có observed_at, last_reviewed, review_due và evidence owner không?**
45. **Data map có field contract/schema version và approval history không?**
46. **Có tests synthetic cho actual outbound fields, tenant, destination và logs không?**
47. **Có test negative side effects trước mọi SaaS egress không?**
48. **Có kiểm thử OAuth broad grant, nested PII, webhook retry, sync resurrection và bad export không?**
49. **DLP false positive/false negative/unscannable cases được xem xét chưa?**
50. **Đã ghi known unknowns/coverage gaps thay vì coi mọi vendor là fully observed chưa?**
51. **Có runbook incident/DSAR và vendor escalation theo affected flows/copies không?**
52. **Có KPI purpose/field/row coverage, copy retention, evidence freshness và unresolved gaps không?**
53. **New vendor, new AI feature, new field, change region/contract có trigger review không?**
54. **Map snapshots và retired flows có retention riêng không để hỗ trợ incident lịch sử?**
55. **Mọi data map/evidence export có bảo vệ metadata và không chứa raw keys/customer payload không?**

## 43. Tổng kết

**SaaS data map** là một **bản đồ mục đích và luồng dữ liệu xuyên các ranh giới ứng dụng, vendor, tài khoản, tenant, region và bản sao**. Một app inventory cho biết **đang dùng SaaS nào**; data map đầy đủ hơn cho biết **dữ liệu nào đi vào, được biến đổi, ai có thể truy cập hoặc xuất, rời sang bên nhận nào, tồn tại dưới dạng nào, trong bao lâu và xóa/đối soát ra sao**.

Trong chương **Cloud và SaaS**, cần bắt đầu từ **business process và purpose-to-field**, đi tới **source/destination flow edges** (API, OAuth, webhook, native connector, ETL, CSV, email, drive, AI), rồi gắn **classification, tenant/row scope, recipient/subprocessor, geographic handling, effective permissions, copy registry, retention và deletion**. Hãy giữ **OBSERVED/TESTED khác DECLARED/INFERRED/UNKNOWN** và theo dõi evidence freshness; SaaS do bên thứ ba quản trị nên không phải mọi dữ liệu đều có thể kiểm tra tận nơi.

Một SaaS data map không tự bảo vệ dữ liệu nếu connector vẫn gửi **SELECT * payload**, user vẫn export contacts không kiểm soát, AI feature tự lấy support notes hoặc vendor copy sống lâu ngoài retention. Bản đồ phải kết nối tới **source-side minimization, IAM/SSO/OAuth, DLP, contract/recipient review, schema drift monitoring, deletion propagation và restore anti-resurrection**; map entry phải có owner và tests thực tế.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, giá trị quan trọng nhất là khả năng **chứng minh và cải thiện việc chỉ chia sẻ/giữ đúng dữ liệu cần, đúng người nhận, đúng mục đích và đúng thời hạn**, kể cả khi dữ liệu đã đi qua CRM, helpdesk, analytics, AI SaaS, marketplace apps hoặc backup. Khi một vùng xử lý, recipient copy hay physical deletion chưa được xác minh, ghi **PARTIAL/UNKNOWN kèm owner, evidence gap và kế hoạch xử lý**, không tuyên bố kiểm soát tuyệt đối ngoài phạm vi thực tế.
