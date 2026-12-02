# Processor access

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Processor access** — quyền truy cập, xử lý và sử dụng dữ liệu của bên xử lý dữ liệu (processor) — trong quan hệ với controller, subprocessor, vendor SaaS, support personnel và workload/service account; phân biệt quyền kỹ thuật, chỉ thị xử lý, mục đích nghiệp vụ và nghĩa vụ theo hợp đồng/quy định áp dụng.
- Phân tích những đường bên xử lý có thể tiếp cận **dữ liệu gốc, thuộc tính đã masking, bản xuất, API, backup, log, support ticket, metadata, keys, hệ thống AI/analytics và bản sao tại nhà thầu phụ**.
- Thiết kế quyền theo nguyên tắc **minimum necessary** ở mức actor, tenant/subject, asset/row/field, action, purpose, location, recipient, thời gian và điều kiện phê duyệt.
- Xây dựng mô hình **identity federation, workload identity, OAuth scopes, RBAC/ABAC, JIT/PAM, break-glass, support session và zero-standing-access** với enforcement nhiều lớp.
- Hiểu vì sao chỉ có **DPA, NDA, mã hóa, TLS, tenant isolation hoặc một role “read-only”** đều chưa đủ bảo đảm processor chỉ thực hiện đúng chỉ thị và không tạo bản sao không được quản trị.
- Soạn **processor access matrix, access request, authorization policy, register of subprocessors, access audit và evidence records** không ghi raw PII/secret vào logs.
- Minh họa trong **Java/Spring Boot, SQL, JSON, YAML và Mermaid** cách xác minh actor/service, processor approval, purpose, tenant scope và field allowlist trước khi truy xuất/chuyển dữ liệu.
- Tổ chức lifecycle của quyền và bản sao: **onboarding, change review, periodic re-certification, access revocation, offboarding, retention, deletion, correction, backup/restore và incident response**.
- Nhận diện rủi ro **remote support, support impersonation, privileged accounts, API tokens, external BI, AI training/inference, onward transfers, cross-border access và vendor-managed telemetry**.
- Thiết kế **synthetic negative tests, threat model, case study, ma trận kiểm thử và checklist** để kiểm chứng các quyền processor thực tế, đồng thời báo cáo chính xác phạm vi và các điểm chưa được xác minh.

## 1. Processor access là gì?

**Processor access** là phạm vi **bên xử lý dữ liệu** được phép hoặc có khả năng tiếp cận và thao tác dữ liệu trong quá trình thực hiện dịch vụ cho một tổ chức khác. Quyền này có thể là:

- **Human access:** nhân sự hỗ trợ của vendor đăng nhập console, điều tra ticket, xem database query result, tải file hoặc remote screen.
- **Machine access:** SaaS connector, agent, webhook, workload identity, API token hoặc event subscriber đọc dữ liệu qua hệ thống.
- **Administrative access:** vendor operator quản lý backup, storage, KMS, support impersonation, incident restore.
- **Indirect access:** telemetry/logs, metrics labels, search indexes, AI context, cache, object versions, subprocessors hoặc bản sao test.
- **Privileged emergency access:** break-glass khi production incident, key recovery hoặc disaster recovery.

Một processor được giao **gửi thông báo giao hàng** có thể cần mã vận đơn, thông tin liên lạc của người nhận và địa chỉ giao trong scope đơn đang xử lý. Điều đó **không mặc nhiên cho phép** tải toàn bộ dữ liệu khách hàng, giữ bản sao vô hạn, dùng làm training dataset hoặc cấp cho mọi nhân viên vendor.

Trong dịch vụ **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Processor access phải được thiết kế dựa trên **data inventory, classification/labels, purpose limitation, sharing minimization, masking, access controls, retention, deletion, bảo vệ log, bản sao và dữ liệu kiểm thử**. Mỗi lần trao quyền cho processor có thể tạo một đường chia sẻ dữ liệu mới, chứ không chỉ là một mục trong danh sách IAM.

> **Nguyên tắc:** Một processor chỉ nên **được cấp quyền kỹ thuật cần thiết** và **được chỉ thị xử lý đúng phạm vi đã phê duyệt**. Phải kiểm tra cả quyền **có thể dùng** (effective access), hành vi **thực tế đã xảy ra**, các bản sao đã phát sinh và nghĩa vụ xử lý, không dùng tên role hoặc điều khoản hợp đồng làm bằng chứng duy nhất.

### 1.1. Cần phân biệt bốn lớp

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Business purpose** | Vì sao cần dữ liệu? | Giao một vận đơn, hỗ trợ lỗi ticket |
| **Documented instruction/permission** | Processor được chỉ thị làm gì theo thỏa thuận/pháp luật áp dụng? | Chỉ xử lý contact cho giao hàng |
| **Technical entitlement** | Identity trên hệ thống thực sự có thể làm gì? | API token có quyền `orders:read` toàn tenant |
| **Observed behavior/evidence** | Processor đã xem/đọc/sao chép/xóa gì? | Audit request, export receipt, log retention |

Bốn lớp phải được **đối chiếu**. Nếu business purpose hẹp nhưng OAuth token có quyền `read_all_customer_records`, quyền hiệu dụng đang rộng hơn nhu cầu dù processor cam kết không sử dụng.

### 1.2. Processor access không chỉ là “đăng nhập từ bên ngoài”

Một managed database vendor có thể cần thực hiện backup trong hạ tầng của mình mà nhân sự vendor không trực tiếp xem raw records; ngược lại một support agent ở nước khác có thể được cấp **view/screen access** vào dữ liệu tại region nguồn. Cả hai đều cần phân tích **bản chất truy cập, xử lý và ranh giới trách nhiệm** chứ không chỉ nhìn việc file có được tải xuống hay không.

### 1.3. Vì sao phải quản lý từng processor?

Các vendor khác nhau có mục đích và tác động khác nhau:
- Carrier chỉ nhận contact của đơn được giao.
- Payment processor xử lý thông tin giao dịch theo luồng được phê duyệt.
- Analytics processor nhận **KPI aggregate** thay vì raw CRM khi có thể.
- Support SaaS nhận case metadata và text đã giảm nhạy cảm.
- Infrastructure/backup processor giữ bản sao phục hồi với quyền đọc tách biệt.
- AI provider xử lý approved prompts/context, cần review prompt retention và model use.
- Managed observability chỉ nên nhận **safe telemetry**, không token/PII thô.

Không tạo role chung `third_party_admin` cho tất cả các nhà cung cấp.

## 2. Controller, processor, subprocessor và bên nhận khác

### 2.1. Vai trò pháp lý và vai trò kỹ thuật khác nhau

Trong một số khung pháp lý (ví dụ cách dùng thuật ngữ trong GDPR), **controller** quyết định mục đích và phương tiện trọng yếu; **processor** xử lý dữ liệu thay mặt controller theo phạm vi thỏa thuận; **subprocessor** là bên processor giao cho thực hiện một phần xử lý theo điều kiện phù hợp.

Tuy nhiên:
- Cách phân vai và nghĩa vụ **phụ thuộc luật, hợp đồng và hoạt động xử lý cụ thể**.
- Một vendor có thể là processor trong use case A nhưng có vai trò khác trong use case B.
- “Bên thứ ba” trong ngôn ngữ thông thường không tự đồng nghĩa với “processor” về pháp lý.
- Một đối tác có thể là controller độc lập, joint controller hoặc recipient khác, cần đánh giá riêng.
- Người có quyền cloud admin không nhất thiết là pháp nhân processor theo mọi luật.

Bài học dùng thuật ngữ **processor** theo mô hình quan hệ bên xử lý vì chủ đề trực tiếp là *Processor access*; không kết luận tư cách pháp lý của một vendor chỉ dựa product label.

### 2.2. Ví dụ phân vai theo hoạt động

| Tình huống | Câu hỏi phân vai | Hệ quả đối với access |
|---|---|---|
| Cloud storage lưu objects theo cấu hình của khách hàng | Ai quyết định purpose và loại dữ liệu? | Access tại service/control plane, support/backup scope |
| Carrier xử lý vận đơn theo nhiệm vụ giao hàng | Mục đích và quyền tự quyết của carrier đến đâu? | Purpose-specific delivery DTO, retention |
| Payment service chống gian lận theo chính sách riêng | Có mục đích độc lập/obligations riêng không? | Không mặc định toàn bộ là processing “thay mặt” |
| BI SaaS xử lý báo cáo cho khách hàng | Có use ngoài reporting không? | Scope query/extract, subprocessor, logs |
| AI vendor tạo text theo prompt | Training/abuse logging/product improvement có độc lập không? | Phân luồng input/output và terms chi tiết |
| Vendor support đọc case qua console | Processing role, remote access và nhân viên nào? | JIT/case-bound session và audit |

**Không suy từ bảng rằng mọi tình huống có vai trò pháp lý cố định.** Data protection/legal owner phải xác minh theo use case và quy định áp dụng.

### 2.3. Instruction boundary

Processor có thể nhận chỉ thị ở nhiều hình thức: hợp đồng/DPA, service configuration, API call hoặc change request. Điều quan trọng là phân biệt:
- **Chỉ thị có thẩm quyền** trong scope.
- **User-controlled request parameters** chưa được xác thực.
- **Vendor tự chọn xử lý thêm** hoặc onward transfer.
- **Nghĩa vụ độc lập** theo luật mà vendor có thể phải thực hiện trong tình huống nhất định.

Đừng để một API field `purpose=approved` do client tự điền trở thành bằng chứng đã được controller ủy quyền.

### 2.4. Subprocessor và onward transfer

Nếu Processor B chuyển một phần data sang Subprocessor C, cần biết **ai được cấp quyền, loại dữ liệu nào, nơi xử lý, mục đích, retention, các điều kiện phê duyệt/thông báo và evidence**. Phê duyệt B không tự động là phê duyệt mọi C, D tương lai.

### 2.5. Data owner, privacy/legal, security và platform

Các trách nhiệm có thể tách:
- **Business/data owner:** mục đích, dữ liệu cần, recipient.
- **Privacy/legal:** vai trò và nghĩa vụ/điều kiện pháp lý, DPA/cross-border review.
- **Security/IAM:** controls và access risk.
- **Platform:** technical implementation, logs, retention, backup/DR.
- **Vendor manager/procurement:** vendor/subprocessor register, service change.
- **Incident response:** containment, notifications theo policy.

Không để một approver duy nhất tự xác định cả business need, legal permission, IAM và tự grant mà không hậu kiểm đối với quyền nhạy cảm.

## 3. Processor access là một đồ thị dữ liệu và quyền

### 3.1. Các ranh giới thường bị bỏ sót

```mermaid
flowchart TD
    A[(Controller-owned classified data)] --> B[Application/API access gateway]
    B --> C[Processor workload identity]
    C --> D[Vendor primary service]
    D --> E[Vendor support and admin plane]
    D --> F[Vendor logs and monitoring]
    D --> G[Vendor backups / restore]
    D --> H[Authorized subprocessor]
    H --> I[Subprocessor copies and support]
    J[Controller policy and purpose registry] -.-> B
    K[Contract / provider / region review] -.-> D
    L[Audit / lifecycle / deletion evidence] -.-> C
    L -.-> G
    L -.-> H
```

Mũi tên tới vendor primary service thường rõ, nhưng quyền trong **support, logs, backups và subprocessor** có thể khác những gì dashboard cấu hình “region = A” thể hiện.

### 3.2. Data asset → access → copy

Một access grant cho phép:
- Read object qua API.
- Serialize vào message/file.
- Cache response ở phía vendor.
- Search/index hoặc enrich.
- Debug/log payload.
- Backup/restore.
- Query bằng support UI.
- Chuyển tiếp cho subprocessor.
- Trả derived output về controller.

Mỗi bước có thể tạo **data asset mới** với classification/owner/retention/permission khác. Ngừng API call mới không tự xóa các bản sao đã tạo.

### 3.3. Đường truy cập người và máy

| Access path | Identity | Rủi ro cần xét |
|---|---|---|
| API-to-API | Service principal/workload identity | Scope quá rộng, leaked secret |
| Webhook | Signed event/service endpoint | Forged/replay/wrong recipient |
| Batch SFTP/file | Managed identity/key | Full data exports, orphan files |
| Vendor support portal | Human SSO/JIT role | Impersonation, screen access |
| Remote desktop/session | Support technician/case | Clipboard/download/screenshot |
| DB read replica | SQL/cloud role | RLS/tenant and raw tables |
| Cloud snapshot restore | Resource/IAM+KMS | Toàn bộ plaintext, bypass app |
| Managed telemetry | Agent/subprocessor identity | Logs chứa PII/tokens |
| AI inference | Model endpoint/service identity | Prompts, embeddings, retention |
| Backup/DR | Restore/key operator | Old permissions/deleted data |
| Helpdesk ticket | Vendor/support personnel | Attachments, onward sharing |

### 3.4. Không có mục “processor access” duy nhất trong IAM

Một vendor có thể giữ:
- OAuth grant cho application.
- Personal support account.
- Cross-account IAM role.
- KMS decrypt grants.
- Database connector.
- Object store signed link.
- Support impersonation feature.
- Backup admin role.

Thu hồi một token nhưng bỏ sót các grant khác là **offboarding không hoàn tất**.

## 4. Data inventory, classification và processor access matrix

### 4.1. Data inventory phải đủ chi tiết cho quyền

Tối thiểu:
- Asset/table/object/data product và schema version.
- Data categories/sensitivity, direct/quasi identifiers, secrets.
- Owner và purpose.
- Subject/tenant boundaries.
- Processing location/region.
- Processor/subprocessor/recipient IDs.
- Access actions và trust boundaries.
- Encryption/key and logging scope.
- Retention/hold/deletion/correction policy.
- Copy lineage và evidence status.

Không cần gửi cho vendor một inventory chứa **raw customer list** chỉ để đánh giá scope.

### 4.2. Access matrix theo purpose

| Processor purpose | Được dùng | Không cần / không cho theo policy minh họa |
|---|---|---|
| Carrier giao vận đơn | Shipment ref, recipient contact/address đúng đơn | Payment details, full order history, all customer exports |
| Email service gửi transactional mail | Recipient address, template ID, approved personalization | Full CRM, secrets, unrelated notes |
| Payment integration | Transaction/payment references trong contract | Raw support notes, unrelated delivery addresses |
| Weekly logistics analytics | Week, region group, counts, ratios đã review | Raw phone/address/order-level data không cần |
| Customer support vendor | Case ID, minimal case fields với ticket approval | Bulk database export, unassigned tenants |
| Observability SaaS | Safe event types, bounded metadata, error codes | Passwords, tokens, full request/response bodies |
| Backup service | Encrypted scoped recovery snapshot | Arbitrary plaintext downloads và onward BI reuse |
| AI support inference | Minimized authorized context | Unrestricted CRM, credentials, training reuse ngoài scope |
| Security scanning vendor | Approved artifact/finding metadata | Raw matches nếu không cần, secrets in alert |
| Development/testing vendor | Synthetic fixtures theo use case | Production dump mặc định |

Đây là **ví dụ kiểm soát**, cần xem hợp đồng, yêu cầu thực và quy định áp dụng. Một số use case hợp lệ có thể yêu cầu fields khác; mọi mở rộng cần review.

### 4.3. Field minimization trước khi vendor nhận

Nên tạo DTO/projection **tại controller-owned boundary**, thay vì gửi `OrderEntity` chứa toàn bộ fields rồi yêu cầu vendor “bỏ qua”. Nếu một carrier chỉ cần delivery contact, tạo `CarrierDeliveryRequest` chứa fields đã được duyệt cho **assigned shipment**.

### 4.4. Quasi-identifiers và derived data

Bỏ email/phone chưa đủ nếu event còn exact timestamp, location, rare status, order ref có thể join. Cần classify **output dataset theo người nhận và khả năng liên kết**, không tự gắn `ANONYMOUS` vì đã pseudonymize.

### 4.5. Purpose data contract

Một policy cho delivery không tự cấp quyền dùng dữ liệu để analytics, AI product improvement hoặc fraud modeling. **Purpose chuyển đổi** là change event cần authority review ngay cả khi dùng cùng processor.

### 4.6. Unknown data class

Nếu connector nhận field mới `medical_note` hoặc source classification chưa xác định, mặc định **deny/review** thay vì tự đưa toàn bộ sang vendor. Nếu policy không biết field, không thể chứng minh permission.

## 5. Onboarding processor: từ lý do kinh doanh tới quyền có thể kiểm chứng

### 5.1. Quy trình tối thiểu

1. **Vendor/use-case registration:** Business owner, service, purpose và alternatives.
2. **Role assessment:** Processor hay loại recipient khác, reviewer có thẩm quyền.
3. **Necessity/minimization:** Rows/fields/actions/time cần thật sự.
4. **Data classification/risk:** Sensitivity, subjects/tenants, scale và criticality.
5. **Contract/process review:** DPA/instructions/retention/subprocessors/audit/breach/exit.
6. **Technical architecture:** APIs, identities, accounts, locations, keys, support.
7. **Least-privilege grant:** Scopes, filters, purpose, destination, TTL.
8. **Synthetic test and negative controls:** Bad tenant, bad scope, expired approval.
9. **Release and audit:** Permission evidence và event coverage.
10. **Periodic review/offboarding plan:** Owner, expiry, recertification, deletion.

### 5.2. Access proposal phải cụ thể

```yaml
access_request_ref: PROC-ACCESS-TEST-027
processor_ref: carrier_service_test
processor_role_assessment_ref: vendor_role_review
business_owner_ref: logistics_owner
purpose_ref: P-DELIVERY-FULFILLMENT
data_product_ref: assigned_shipment_delivery_v2
data_classes:
  - PERSONAL_DELIVERY_CONTACT
tenant_scope: VERIFIED_PER_REQUEST
subject_scope: ASSIGNED_SHIPMENT_ONLY
allowed_actions:
  - RECEIVE_DELIVERY_JOB
  - SEND_DELIVERY_STATUS
forbidden_actions:
  - BULK_CUSTOMER_EXPORT
  - USE_FOR_UNRELATED_ANALYTICS
  - ASSUME_CONTROLLER_ADMIN
destination_ref: approved_carrier_endpoint
processing_location_ref: vendor_location_review_ref
subprocessor_register_ref: carrier_subprocessor_set_v2
access_method: WORKLOAD_IDENTITY_WITH_SCOPED_TOKEN
retention_policy_ref: approved_delivery_retention
security_controls:
  - AUTHENTICATED_TRANSPORT
  - MINIMAL_FIELD_SCHEMA
  - RECIPIENT_IDENTITY_CHECK
  - REPLAY_PROTECTION
  - METADATA_ONLY_AUDIT
approval_ref: scope_approval_test_v2
expiry_ref: approved_contract_and_access_window
status: illustrative_only
```

Đây là **logical metadata**, không phải IAM policy của một provider. Các refs chỉ giả lập và không chứng minh approval thật.

### 5.3. Không chỉ lấy “vendor SOC 2 certified” làm đủ

Third-party security reports/certifications có thể hữu ích, nhưng phạm vi, thời hạn, services, locations, exceptions và controls khác nhau. Chúng **không tự chứng minh** connector chỉ nhận đúng fields, quyền hiện tại không quá rộng hoặc mọi subprocessor đã được duyệt.

### 5.4. Có thể giảm nhu cầu cấp quyền?

Trước khi cấp quyền:
- Chỉ gửi event khi có shipment assigned thay vì cho vendor pull toàn database.
- Gửi aggregate đã review thay vì full data lake access.
- Dùng synthetic fixtures cho integration test.
- Dùng redacted screenshots thay vì support impersonation tới raw profiles.
- Cho vendor thực thi thao tác qua **controller-controlled proxy** thay vì cấp SQL admin.
- Chỉ mở JIT trong một support case thay quyền đứng thường trực.

### 5.5. Enrollment không phải “one-time forever”

Đổi vendor/subprocessor, thêm model AI, thay processing region, thêm field mới, mở quyền export, tăng retention, thêm support staff/global admin hoặc thay hợp đồng là trigger **re-assessment**.

## 6. Hợp đồng, documented instructions và technical controls

### 6.1. Hợp đồng/đánh giá cần liên kết vào hệ thống

Thỏa thuận hoặc điều khoản xử lý dữ liệu có thể đề cập:
- Phạm vi và mục đích.
- Loại dữ liệu/chủ thể.
- Vai trò/quyền/nghĩa vụ.
- Confidentiality và nhân viên được ủy quyền.
- Security measures và audit/assurance.
- Subprocessor/onward transfer conditions.
- Processing locations và transfer requirements.
- Incident notification/cooperation.
- Retention/deletion/return upon termination.
- Access assistance cho subject rights/requests.
- Backup, logs, support và disaster recovery exceptions.

**Không coi đây là danh sách điều khoản pháp lý bắt buộc áp cho mọi nơi.** Cần đối chiếu luật/hợp đồng hiện hành với counsel có thẩm quyền; bài này tập trung **cách chuyển những giới hạn được duyệt thành ràng buộc kỹ thuật có thể quan sát**.

### 6.2. Chỉ thị không nằm trong một toggle

Nếu contract cho phép “process support case data”, nhưng SaaS admin role có `export_all`, phải enforce:
- Case/tenant filter ở source.
- No broad token grants.
- Download limitations.
- JIT support.
- Logs không chứa full payload.
- Retention/copy scope.
- Review actual usage.

### 6.3. DPIA/transfer assessment và provider review

Khi xử lý có nguy cơ cao hoặc chuyển dữ liệu qua quốc gia/vùng khác, có thể cần đánh giá tác động và các thủ tục theo bối cảnh pháp lý. Developer/platform team cung cấp **data flow map, asset labels, recipients, IAM, locations, retention, evidence**; không tự kết luận compliance chỉ vì encryption/TLS.

### 6.4. Contractual permission vs technical capability

| Hợp đồng/chỉ thị | Quyền kỹ thuật hiện có | Đánh giá |
|---|---|---|
| Chỉ read shipment assigned | API service đọc assigned shipment | Có thể phù hợp sau test |
| Chỉ read shipment assigned | `customers:read_all` | Excessive privilege |
| Không dùng cho model training | AI provider setting/terms chưa rõ | Review gap |
| Chỉ retain trong policy window | Vendor backup giữ longer unknown | Lifecycle gap |
| Không onward transfer ngoài approved list | New subprocessor xuất hiện | Change review |
| Delete upon agreed exit | Token revoked, vendor copy unknown | Chưa verified deletion |

### 6.5. Khi provider không cho xem actual implementation

Một vendor có thể không cung cấp toàn bộ internal IAM/backup location vì security/confidentiality. Dùng contractual assurances, attestation, audited evidence, scoped tests và risk acceptance theo quy trình; đánh dấu **UNVERIFIED_PROVIDER_INTERNALS** khi không thể quan sát, không tự suy “an toàn tuyệt đối”.

## 7. Least privilege: actor, object, action, purpose, destination

### 7.1. Quyền là một predicate nhiều thuộc tính

Một operation chỉ hợp lệ khi thỏa:
- Actor là **approved processor identity** và authentication hợp lệ.
- Active contract/service/approval phù hợp.
- Purpose được duyệt cho asset cụ thể.
- Dữ liệu có classification không vượt allowed release.
- Tenant/subject/object được xác minh từ trusted context.
- Action đúng: read/write/export/decrypt/share/restore.
- Destination/recipient/region trong allowlist.
- Time window và case/JIT grant còn hiệu lực.
- Retention/subprocessor conditions không bị vi phạm.
- Không có deny override như hold/incident block.

### 7.2. Scope theo field và row

Một API scope `orders:read` có thể quá rộng. Nên kết hợp **scope action** với **resource/data constraints**:
- `assigned_shipment:read`.
- Tenant and shipment authorization.
- Fields: contact/address needed for fulfillment.
- Lifetime/case window.
- Destination: registered carrier service.

Không nhất thiết dùng đúng các tên scope minh họa; quan trọng là enforcement.

### 7.3. Explicit deny và fail closed

Nếu processor status đã bị thu hồi, contract expiry, unknown classification hoặc destination không xác minh được, trả `DENY` / `REVIEW_REQUIRED` thay vì tiếp tục vì “vendor đang cần hỗ trợ”. Emergency exceptions cần workflow rõ và audit.

### 7.4. Authorization ở source và destination

**Source-side validation** cần quyết định trước khi serialize data; **destination-side controls** cần xác minh payload schema, identity, storage location và retention. Chặn chỉ ở destination **sau khi** raw data đã được truyền không giải quyết được overcollection.

### 7.5. Quyền read không bao hàm export

Một support engineer được xem một case tại portal không tự được tải toàn bộ case attachments hoặc chạy bulk SQL. Read, download, export, share, admin, support impersonation, decrypt và restore nên được đánh giá riêng.

### 7.6. Attribute-based không đồng nghĩa không có roles

RBAC cung cấp base responsibilities, ABAC/PBAC bổ sung context. Ví dụ `vendor_support` role chỉ mở case-specific permission khi ticket approved và JIT lease active. Tách **role membership** khỏi **grant hiệu lực theo case**.

## 8. Identity federation và quyền truy cập của con người

### 8.1. Không chia sẻ account dùng chung

Tài khoản `vendor_support_shared` làm khó xác định ai đã truy cập. Ưu tiên unique human identity qua enterprise federation/SSO, strong authentication, MFA và lifecycle người dùng, tùy nhà cung cấp hỗ trợ.

### 8.2. Federation không tự đảm bảo least privilege

SAML/OIDC federation giúp xác minh identity và lifecycle, nhưng mapping groups→roles có thể cấp admin quá rộng. Kiểm tra:
- Trusted identity provider và claims.
- Group mapping và drift.
- Session TTL/refresh.
- Step-up MFA cho privileged access.
- Revocation/suspension.
- Offboarding nhân viên vendor.
- Guest identities và account recovery.
- Audit attributable to a specific human.

### 8.3. JIT/PAM cho support

```mermaid
flowchart TD
    A[Support engineer authenticates via SSO] --> B[Submit case and requested action]
    B --> C[Owner/approval and scope verification]
    C --> D{Case, asset, tenant, time and purpose allowed?}
    D -->|No| E[DENY / review]
    D -->|Yes| F[Issue short-lived scoped session]
    F --> G[Access controlled support portal]
    G --> H[Safe action and session audit]
    H --> I[Revoke/expire, review, cleanup]
    J[Break-glass policy] -.-> C
```

JIT không chỉ là session 1 giờ; còn phải có **scope đối tượng, việc được làm, quyền tải file, nơi session diễn ra và log/evidence**.

### 8.4. Temporary support access và time boundaries

- Ticket mở lúc T0, approval T1.
- Quyền được cấp ở T1 với expiry T2.
- Ticket đóng sớm ở T1.5 → revoke ngay nếu policy yêu cầu.
- Khi T2 đến → deny refresh/re-entry.
- Export/downloaded copies tồn tại ngoài session → lifecycle riêng.
- Emergency extension → approval/version mới, không auto renew vô hạn.

### 8.5. “Read only” vẫn có thể là exfiltration

Một readonly support principal có thể copy/paste, screenshot, query/filter nhiều records, tải results hoặc đưa content vào external note. Read-only bảo vệ khỏi sửa nguồn, **không mặc định bảo vệ confidentiality**. Cần data minimization và hạn chế download/export khi thật sự cần.

### 8.6. Support personnel ở quốc gia khác

Một engineer ở location B có thể xem dữ liệu nằm tại region A qua console. Việc có hay không phát sinh yêu cầu cross-border/access processing phụ thuộc khung áp dụng; security cần biết **người ở đâu, chức năng gì, có raw view/clipboard/file transfer hay không**. Không suy “data stayed in A” giải quyết toàn bộ location obligations.

## 9. Workload identity, OAuth scopes và API access

### 9.1. Dedicated service identity

Mỗi processor/integration nên có identity riêng và giới hạn:
- App/service registration.
- Tenant/organization binding.
- API scopes.
- Token audience/issuer/expiry.
- Key/cert rotation.
- Network/destination restrictions.
- Resource-specific grants.
- Monitoring and revocation.

Tránh tái sử dụng master API key cho tất cả vendors hoặc embed keys trong file export.

### 9.2. OAuth grant là khả năng, không phải chỉ thị đầy đủ

Một OAuth token có `customer.read` có thể cho phép đọc rộng nếu backend không áp thêm **assigned-case/tenant/field/purpose**. Bảo đảm API kiểm tra quyền trên **từng resource**; không tin scope string hay vendor-provided filter đơn độc.

### 9.3. Service-to-service security

Trong hệ thống hỗ trợ:
- Verify signed tokens đúng issuer/audience/expiry.
- Verify authenticated transport.
- Resolve processor identity từ trusted source.
- Check active processor entitlement/instructions.
- Authorize resource/tenant/purpose.
- Enforce schema projection.
- Apply rate/data caps và idempotency khi phù hợp.
- Audit safe metadata.

TLS tới một endpoint đã đăng ký không tự chứng minh content được phép chia sẻ.

### 9.4. Webhooks và callbacks

Với vendor callbacks, kiểm tra chữ ký theo scheme được nhà cung cấp hỗ trợ, key rotation, timestamp/replay window, idempotency key và action authorization. Không tin event `shipment.delivered` chỉ vì payload ghi `processor_ref=trusted`. Không ghi webhook secret/full payload vào logs.

### 9.5. Token không chỉ hết hạn ở client

Nếu vendor offboarding, cần revoke refresh tokens/service credentials/role grants, kiểm tra active sessions, API key copies và export/snapshot permissions; short-lived access tokens có thể tiếp tục có hiệu lực tới expiration tùy hệ thống, nên **revocation strategy và blast radius** cần được thiết kế trước.

### 9.6. Không đưa credentials vào telemetry

`Authorization` header, cookies, API keys, signed URLs, private certs, refresh tokens là secrets có khả năng cấp quyền. Không log raw values để điều tra incident hay chuyển sang observability vendor. Dùng opaque request refs, event type và safe reason codes.

## 10. Privileged support, impersonation và break-glass

### 10.1. Support impersonation là quyền đặc biệt

Một tính năng “Login as customer” cho support có thể vượt tenant boundaries và tạo data exposure. Cần phân biệt:
- **Preview/read-as** giới hạn fields/case.
- **Act-on-behalf** được phép thay đổi dữ liệu.
- **Full impersonation** có khả năng làm mọi tác vụ của user.
- **Admin override** trực tiếp trên DB.

Ưu tiên **case-scoped actions** thay full impersonation; hỗ trợ có quyền xem masked/redacted content theo nhu cầu.

### 10.2. Audit phải nhận diện actor thực

Không chỉ ghi `actor=user123` nếu support engineer thao tác thay. Audit nên có:
- **Real acting human/workload**.
- **Subject/tenant context**.
- **Delegated/impersonated target reference**.
- **Case/approval and policy versions**.
- Action/decision/outcome.
- Session and expiry reference.

Metadata này cũng có thể nhạy cảm, nên audit store có IAM/retention riêng.

### 10.3. Break-glass không phải bypass không giới hạn

Emergency access có thể cần khi khôi phục hệ. Có thể cho phép theo approved runbook:
1. Named emergency reason/case.
2. Strong authentication/step-up.
3. Time-bound scoped role.
4. Explicit asset/tenant/action.
5. Dual approval hoặc hậu kiểm độc lập tùy risk.
6. Session audit.
7. Data copy/key access restrictions.
8. Revoke/cleanup/evidence.
9. Incident/privacy review nếu thực sự có disclosure.

### 10.4. Recovery quyền rất rộng

Có thể có tình huống vendor backup operator **restore snapshot + tạo DB admin + KMS decrypt** và đọc toàn plaintext dù không có quyền SQL `SELECT` source. Phải đánh giá chuỗi effective privileges, tách role, giới hạn destination/isolation và làm test DR synthetic.

### 10.5. Session controls không thay copy lifecycle

Record screen/session có thể giúp accountability nhưng không xóa file/screenshot đã được tải và có thể chứa PII; cần giới hạn quyền tải, clipboard nếu phù hợp, DLP, training, data classification và downstream governance.

## 11. Chính sách truy cập: policy-as-code cho processor

### 11.1. Mô hình quyết định

Một policy decision engine có thể dùng các attributes:

| Nhóm | Thuộc tính | Nguồn tin cậy |
|---|---|---|
| Principal | `processor_ref`, workload/human ID, role | Identity provider/registry |
| Contract | Active agreement, instruction and approval version | Governed contract/processor registry |
| Resource | Asset ref, data class, row/field scope | Inventory/classification registry |
| Tenant | Verified tenant + assigned object | Authenticated domain context |
| Action | Read, update, export, decrypt, share, restore | Server-side operation mapping |
| Purpose | Fulfillment, scoped support case, BI KPI | Purpose register/approved request |
| Destination | Account, endpoint, region, recipient | Approved destination registry |
| Session | JIT grant/case/expiry/revocation | PAM and policy service |
| Lifecycle | Hold, retention, deletion, copy restriction | Retention/deletion policies |
| Security | Key grants, transport, channel, schema | Effective platform configuration |

### 11.2. Logical YAML policy

```yaml
policy_ref: PROCESSOR_CARRIER_ACCESS_V3
version: 3
status: illustrative_only
owner_ref: logistics_data_owner
processor_ref: carrier_service_test
agreement_ref: carrier_processing_agreement_v2
active_purposes:
  - P-DELIVERY-FULFILLMENT
allowed_actions:
  - RECEIVE_DELIVERY_JOB
  - POST_DELIVERY_STATUS
scope:
  source_asset_refs:
    - shipping.assigned_delivery
  data_class_refs:
    - PERSONAL_DELIVERY_CONTACT
  tenant_scope: VERIFIED_SERVER_SIDE
  object_scope: SHIPMENT_ASSIGNED_TO_PROCESSOR
  allowed_fields:
    - shipment_ref
    - recipient_name
    - delivery_phone
    - delivery_address
    - delivery_window
  unknown_fields: REJECT
  forbidden_fields:
    - payment_card_data
    - customer_payment_history
    - support_private_notes
    - credentials
destination:
  identity_ref: approved_carrier_service_identity
  endpoint_ref: carrier_api_registered_endpoint
  location_review_ref: carrier_processing_location_review
  onward_transfer_policy_ref: carrier_subprocessor_approval
security:
  authenticated_transport: REQUIRED
  service_credential: SCOPED_AND_ROTATED
  no_bulk_export: true
  no_raw_payload_logging: true
  idempotency: REQUIRED_FOR_CALLBACKS
lifecycle:
  access_expiry: APPROVAL_BOUND
  retention_ref: delivery_processing_retention
  deletion_correction_ref: carrier_downstream_lifecycle
  vendor_offboarding_ref: carrier_exit_runbook
failure:
  unknown_processor: DENY
  unknown_classification: DENY
  wrong_tenant_or_shipment: DENY
  expired_contract_or_access: DENY
  unreviewed_destination: REVIEW_REQUIRED
```

YAML là **policy design**, không phải cú pháp sẵn chạy của AWS IAM, OPA, Kubernetes hay Spring Security. Chỉ tạo file không đồng nghĩa quyền đã được enforce.

### 11.3. Fail-closed cho field mới

Nếu source schema thêm `customer_health_note` hoặc một nested field, processor DTO không được tự mở rộng nhờ `BeanUtils.copyProperties`/`SELECT *`/serialization full entity. Output schema allowlist phải được test và version hóa; unknown fields bị reject/review.

### 11.4. Policy version pinning và revalidation

Một export job được approve ở policy v2 không nên chạy sau một tháng với schema v3 có thêm dữ liệu nhạy cảm mà không được review. Kiểm tra policy **tại request và tại execution**, nhất là async batch, JIT session và download link.

### 11.5. Deny không được tiết lộ dữ liệu

Một response `403: Shipment ABC belongs to Tenant SECRET_VIP` có thể leak tenant metadata. Dùng bounded error codes, safe request refs và khả năng phân biệt 403/404 theo thiết kế chống enumeration; không in raw records hay approval secrets.

### 11.6. Policy conflict resolution

Có thể vendor còn contract active nhưng security incident đang freeze access, subject deletion hold hoặc asset classification thay đổi. Quy tắc nên là **explicit deny/incident quarantine có ưu tiên**. Không chỉ ghép Boolean OR từ nhiều allow rules.

## 12. Java/Spring Boot: xác thực processor trước khi lấy dữ liệu

Các đoạn sau là **pseudocode gần Java/Spring Boot**, không phải một ứng dụng sẵn triển khai. Production cần security configuration, DTO validation, scoped repositories, exception mapping, token verification, HTTP client authorization, dependencies và integration tests tương ứng.

### 12.1. Processor request phải tối giản

```java
public record DeliveryJobRequest(
    String shipmentRef,
    String purposeRef,
    String idempotencyRef
) {}
```

Không để processor tùy ý chọn `tenantRef`, `sql`, `includeAllCustomerFields`, `destinationUrl` hoặc `overrideApproval` trong request. Nếu cần tham số có liên quan scope, backend xác minh từ trusted source.

### 12.2. Decision model

```java
enum ProcessorAccessDecision {
    ALLOW_APPROVED_SCOPE,
    DENY_UNKNOWN_PROCESSOR,
    DENY_INACTIVE_AGREEMENT,
    DENY_PURPOSE,
    DENY_UNASSIGNED_SHIPMENT,
    DENY_TENANT_SCOPE,
    DENY_DATA_CLASS,
    DENY_UNAPPROVED_DESTINATION,
    DENY_EXPIRED_GRANT,
    REVIEW_REQUIRED
}

record ProcessorAuthorization(
    ProcessorAccessDecision decision,
    String policyVersion,
    String approvalRef,
    String approvedRecipientRef
) {
    boolean allowed() {
        return decision == ProcessorAccessDecision.ALLOW_APPROVED_SCOPE;
    }
}
```

Một `ALLOW` không có nghĩa delivery API đã thành công, không chứng minh vendor chỉ retain đúng hạn hoặc subprocessor đã xóa bản cũ.

### 12.3. Controller lấy identity từ security context

```java
@RestController
@RequestMapping("/partner/delivery-jobs")
final class ProcessorDeliveryController {
    private final ProcessorDeliveryService service;
    private final TrustedProcessorIdentityResolver identityResolver;

    ProcessorDeliveryController(
        ProcessorDeliveryService service,
        TrustedProcessorIdentityResolver identityResolver
    ) {
        this.service = service;
        this.identityResolver = identityResolver;
    }

    @PostMapping("/request")
    ResponseEntity<DeliveryJobView> request(
        @Valid @RequestBody DeliveryJobRequest input,
        Authentication authentication
    ) {
        TrustedProcessorIdentity processor =
            identityResolver.resolve(authentication);

        DeliveryJobView result = service.issue(processor, input);

        return ResponseEntity.ok(result);
    }
}
```

`TrustedProcessorIdentityResolver` phải validate authenticated principal, token issuer/audience, role/processor binding, contract/policy and revoked identities theo design. Không tin field `processorRef` trong JSON body như một identity được xác thực.

### 12.4. Service authorizes trước SELECT/serialization

```java
public DeliveryJobView issue(
    TrustedProcessorIdentity processor,
    DeliveryJobRequest input
) {
    VerifiedShipmentScope scope =
        registry.resolveAssignment(processor, input.shipmentRef());

    ProcessorAuthorization auth =
        authorization.evaluate(
            processor, scope, input.purposeRef());

    safeAudit.decision(
        processor.processorRef(),
        scope.shipmentRef(),
        auth.decision().name(),
        auth.policyVersion()
    );

    if (!auth.allowed()) {
        throw new ProcessorAccessDeniedException(
            auth.decision().name());
    }

    // Read only the approved projection for this assignment.
    DeliveryRecipientProjection dto =
        deliveryRepository.findApprovedProjection(scope);

    outputSchemaValidator.validate(dto);

    return deliveryViewMapper.toAuthorizedView(dto);
}
```

Đây là **minh họa thứ tự kiểm soát**. Không dùng service account có quyền raw toàn DB nếu approved projection và DB role hẹp đáp ứng nhu cầu. Đừng trả full JPA entity rồi remove fields ở browser.

### 12.5. Authorization object phải gắn với resource

Nếu vendor được phép xử lý `SHIPMENT-TEST-001`, không thể yêu cầu mọi shipment có cùng tenant. `resolveAssignment` phải xác minh **processor–shipment–tenant–purpose mapping** trong trusted source, chống IDOR/BOLA.

### 12.6. Data minimization DTO

```java
public record DeliveryRecipientProjection(
    String shipmentRef,
    String recipientName,
    String deliveryPhone,
    String deliveryAddress,
    String deliveryWindow
) {}
```

Các fields là ví dụ cho use case giao hàng; **không mặc định mọi carrier cần tất cả 5 fields**. Phân loại từng field và minimization theo contract/service. Không đưa account credentials, payment details, support notes vào DTO.

### 12.7. Callback phải verify identity và object

Một callback thông báo giao thành công cần:
- Verify sender signature/auth.
- Check webhook replay window và idempotency.
- Verify `shipmentRef` thuộc processor.
- Verify action allowed for current state.
- Validate schema và business transition.
- Log safe event ref/outcome.
- Không cho vendor tự sửa arbitrary customer object.

### 12.8. Không cho tự thay destination

Một service nhận `callbackUrl` từ vendor rồi POST raw customer DTO tới đó có nguy cơ SSRF/exfiltration. Destination lấy từ **approved endpoint registry** và network allowlist, kiểm tra redirects. Không tin URL do caller tự khai.

### 12.9. Application authorization không thay cloud grants

Kể cả endpoint đã chặn IDOR, một vendor backup role có thể có khả năng download raw snapshot qua cloud control plane. Cần đánh giá **SQL/API/backup/KMS/object storage** thành các paths riêng.

## 13. SQL, row-level scope và boundary của direct database access

### 13.1. Tốt nhất giảm direct SQL cho processor

Nếu vendor chỉ cần giao hàng theo request, không cấp PostgreSQL read all customer tables. Sử dụng application API/projection và service identity. Nếu business case hợp lệ đòi direct SQL/CDC/BI, cần role riêng, approved views và entitlement audits.

### 13.2. Query projection minh họa

```sql
-- SQL template: values must come from trusted server context.
SELECT
    shipment_ref,
    recipient_name,
    delivery_phone,
    delivery_address,
    delivery_window
FROM approved_processor_delivery_view
WHERE processor_ref = :verified_processor_ref
  AND tenant_ref = :verified_tenant_ref
  AND shipment_ref = :approved_shipment_ref;
```

Không đưa `processor_ref`/`tenant_ref` do client tùy chọn vào query. View/DB role security phải được kiểm chứng bằng actual runtime identity.

### 13.3. PostgreSQL RLS có lợi nhưng có ngoại lệ

- RLS giúp hạn rows theo chính sách nếu được cấu hình đúng.
- Table owners thông thường có thể bypass policies trừ khi thiết kế yêu cầu FORCE RLS trong trường hợp phù hợp.
- Superuser/`BYPASSRLS` roles có thể bypass.
- Views/`SECURITY DEFINER` và owner/invoker semantics cần test theo version/config.
- Session variables như `app.tenant_ref` có thể tự được `SET` bởi user SQL; không dùng client-settable GUC như identity proof.
- Snapshot/physical backup không tự chịu RLS của query.

### 13.4. SQL GRANT/REVOKE và role inheritance

Một `REVOKE SELECT ON customer FROM processor_role` không chắc chặn truy cập nếu role còn inherited membership/ownership/superuser. Cần kiểm tra effective privileges, SQL roles, account grants và cloud backup/restore power.

### 13.5. Bulk export không phải “read một ít”

Một processor role có `SELECT` trên approved view có thể dùng `COPY TO STDOUT`, psql `\copy`, ODBC/JDBC exports hoặc pagination. **Không thể bảo vệ export chỉ bằng việc cấm server file write**. Chọn projection/row scope tối thiểu, managed export workflow, telemetry và recipient controls.

### 13.6. Database restore có thể làm lộ plaintext

Với snapshot, người có quyền restore DB và tạo admin account mới có thể đọc dữ liệu dù không có source SQL permission. Tách **backup writer, restorer, KMS admin và reader**, giới hạn DR zones, JIT approval và lifecycle.

### 13.7. No direct access không đồng nghĩa zero access

Một SaaS connector có thể nhận dữ liệu qua API không cần SQL; vẫn phải quản trị **payload, cache, log, backup, subprocessor** và download. DB-level restrictions là một lớp, không thay toàn bộ processor access model.

## 14. API authentication, delegation và token security

### 14.1. Machine identity lifecycle

Một integration credential cần:
- Issuer/owner/processor registration.
- Allowed scopes/audience.
- Creation/rotation policy.
- Storage in secret manager, not code/git.
- Expiration/revocation.
- Network/destination constraints.
- Detection of unexpected usage.
- Emergency disable path.
- Offboarding coverage.

### 14.2. OAuth tokens và RBAC

`deliveries.read` scope không thay row-level assignment. A token có scope rộng nhưng chỉ được use cho một shipment nếu processor assignment policy giới hạn. Ngược lại token riêng cho từng region cũng không bảo đảm field minimization nếu serializer gửi raw entity.

### 14.3. Delegation on behalf of user

Nếu processor thao tác thay một user:
- Validate delegation có authority.
- Bind user/tenant/resource/action.
- Limit lifetime.
- Preserve real processor actor trong audit.
- Không cho processor tự đặt `userId` để impersonate.
- Revoke delegation khi subject/contract/case thay đổi.
- Kiểm tra data subject permissions và purpose boundaries.

### 14.4. Token exchange và downscoping

Trong kiến trúc hỗ trợ, có thể dùng downscoped credentials cho từng service/task thay root API token. Khi dùng OAuth token exchange hoặc cơ chế tương đương, phải check audience/scope/resource/expiry phù hợp; không tự chuyển token từ một audience sang audience khác mà không authorization.

### 14.5. mTLS không thay application-level authorization

mTLS xác thực client/server certificates trong một topology phù hợp, nhưng certificate được tin không tự cấp quyền đọc mọi dataset. Kiểm tra processor registration, instruction scope, assigned rows và nơi gửi output.

### 14.6. Token leakage qua logs và support screenshots

JWT/access token, authorization headers, cookies, signed object links là bearer secrets. Nếu sao chép vào helpdesk ticket hoặc APM, processor phụ khác có thể đọc. Không logging raw tokens, dùng opaque session/request refs và xử lý leaked token như security incident.

## 15. Vendor support access: ticket, session, screen và artifacts

### 15.1. Support thường không cần toàn bộ production dataset

Một lỗi giao vận đơn có thể được chẩn đoán bằng **event refs, error codes, sanitized payload shape và synthetic reproduction**, không cần full customer profile hoặc production DB dump. Dùng **case-scoped sanitized diagnostic bundle**.

### 15.2. Support request lifecycle

```text
REQUESTED
 → OWNER_VERIFICATION
 → PURPOSE_AND_CASE_REVIEW
 → APPROVAL_PENDING / DENIED
 → JIT_GRANT_ISSUED
 → SESSION_STARTED
 → SESSION_ACTIVE_WITH_BOUNDED_ACTIONS
 → SESSION_ENDED / EARLY_REVOKED
 → COPY_AND_ARTIFACT_REVIEW
 → AUDIT_REVIEWED
 → CLOSED_WITH_EVIDENCE
```

`SESSION_ENDED` không có nghĩa các screenshot, CSV hay ticket attachments đã hết vòng đời.

### 15.3. Screen sharing và remote access

Một support technician xem màn hình có thể được hiển thị thông tin khách không cần cho ticket. Cân nhắc redaction trước session, separate diagnostic environments, scoped windows, clipboard/file transfer controls, session logging và policy nhận diện real actor.

### 15.4. Ticket attachments

Không đính kèm:
- Full production DB dumps.
- HTTP Authorization/credentials.
- Full customer export.
- Raw logs với phone/email.
- Decryption keys.
- Signed URLs có quyền thật.
- Screenshot chứa unrelated cases.

Dùng minimized diagnostic data và secure evidence vault nếu có yêu cầu hợp lệ phải giữ dữ liệu nhạy cảm.

### 15.5. Impersonation/sudo support

Khi tool cho phép “act as user”, phải limit actions như read case vs mutate payment/contact. Audit real support actor và delegated subject; tránh tạo session tương đương superuser không có mục đích hoặc hậu kiểm.

### 15.6. Vendor internal support access khó nhìn thấy

Một SaaS vendor có thể có support admin access vào primary data; nên hỏi product-specific controls như JIT support authorization, customer lockbox, session audit, support location và privileged employee screening/training. Nếu provider không cung cấp chi tiết, ghi **assurance evidence và giới hạn**, không tự khẳng định không ai có thể đọc.

## 16. Encryption, KMS và privilege separation cho processor

### 16.1. Encryption transit vs rest vs use

- **In transit:** TLS/mTLS bảo vệ đường truyền và peer authentication theo cấu hình.
- **At rest:** Storage/database encryption bảo vệ bytes ở storage layers.
- **In use:** Worker/processor/DB/AI runtime có thể xử lý plaintext trong memory, cache, logs, output.

Một provider quản lý encryption nhưng vẫn có authorized decryption/compute access; **encryption không đồng nghĩa vendor không thấy plaintext**.

### 16.2. Envelope encryption và processor keys

```mermaid
flowchart TD
    A[Controller-approved data projection] --> B[Encrypt under scoped data key]
    B --> C[(Ciphertext copy / vendor store)]
    D[Key management / policy] --> E[Approved key grants]
    E --> F[Authorized workload decrypt / process]
    C --> F
    F --> G[Minimized business operation]
    H[Audit, retention and purpose] -.-> F
    H -.-> C
```

Đây là mô hình khái niệm. Nếu processor xử lý plaintext để giao hàng, không thể dựa vào storage encryption để phủ nhận khả năng vendor nhìn nội dung.

### 16.3. KMS grants và privilege chains

Một service principal có quyền decrypt theo key policy cùng khả năng read bucket có thể đọc dữ liệu; một cloud admin có thể tự cấp grants nếu không tách duties. Kiểm tra **role assumption, key admin, restore operator, object reader và download** theo chuỗi effective permissions.

### 16.4. Key residency và cross-region copies

Data ở region A, backup B và key service C có thể tạo rủi ro location/availability. Cần xem keys có replicas không, ai quản lý, DR recovery và authorized decrypt locations. Không tự sao chép key material sang region khác chỉ để test.

### 16.5. Vendor-managed keys vs customer-managed keys

Mỗi mô hình có tradeoffs:
- Vendor-managed key: đơn giản vận hành nhưng governance/visibility có giới hạn.
- Customer-managed key: có thể tăng kiểm soát grants/revocation, nhưng không tự chặn plaintext trong memory sau authorized decrypt, và key lifecycle sai có thể làm mất recovery.
- BYOK/HYOK và các biến thể: khả năng/scope phụ thuộc sản phẩm.

Không coi “BYOK bật” là bằng chứng mọi staff/processor access bị cấm.

### 16.6. Key rotation và revocation

Nếu vendor bị compromise hoặc offboard, revoke service grants/rotate credentials/keys theo threat model. Hủy key dùng chung có thể phá dữ liệu còn hợp lệ, và key revoke không xóa file plaintext đã được tải. Cần **copy inventory và legal/retention review**.

## 17. Cross-region, cross-border và remote processor access

### 17.1. Location của quyền và location của dữ liệu

Xác minh:
- Primary storage region.
- Processing/inference region.
- Backup/DR locations.
- Logs/SIEM/telemetry region.
- Vendor support/admin staff location.
- Subprocessor locations.
- Query cache/search/feature store.
- Data export destinations.
- Key management location and recovery.

“Primary data stored in region A” không chứng minh tất cả hoạt động trên cũng chỉ diễn ra tại A.

### 17.2. Không đồng nhất region với quốc gia

Các cloud providers có naming riêng; region/availability zones không trực tiếp đồng nghĩa ranh giới pháp lý. Cần map actual provider resources/locations và review country/cross-border obligations theo use case, không suy từ code `region=asia-something`.

### 17.3. Remote support không tải file vẫn cần review

Một support worker ở nước B xem màn hình dữ liệu ở A có thể tạo hoạt động truy cập/xử lý cần đánh giá theo quy định áp dụng. **Không tải file** không tự là “không có xử lý bên ngoài”.

### 17.4. Cross-border assessments là trách nhiệm phối hợp

Privacy/legal quyết định yêu cầu pháp lý; engineering xác minh endpoint location, processor chain, types, encryption, access, retention, failover và transfer controls. Không đưa ra kết luận tuân thủ cho một khu vực pháp lý chỉ từ kỹ thuật.

### 17.5. Failover vendor region

Vendor có thể tự động chuyển processing sang region B khi A lỗi. Phải biết fallback semantics, allowed destinations, backup/key access và safe degraded mode; không để runtime failover tự động mở rộng data purposes/recipients trái approval.

### 17.6. Transfer mới khi thay endpoint/subprocessor

Thay customer portal region, AI model endpoint hoặc log collector có thể làm thay data flow dù API code không thay. Cần change review/versioned provider register và post-change tests.

## 18. Logging, monitoring, telemetry và audit-of-access

### 18.1. Processor audit event

```json
{
  "event_type": "processor_data_access",
  "event_version": 2,
  "processor_ref": "carrier_service_test",
  "real_actor_class": "WORKLOAD",
  "case_or_job_ref": "JOB-TEST-028",
  "source_asset_ref": "shipping.assigned_delivery",
  "subject_scope_ref": "SHIP-TEST-A-001",
  "tenant_scope_ref": "TENANT-TEST-A",
  "purpose_ref": "P-DELIVERY-FULFILLMENT",
  "action": "READ_ASSIGNED_SHIPMENT",
  "policy_version": 3,
  "decision": "ALLOW",
  "operation_status": "COMPLETE_WITHIN_TEST",
  "destination_ref": "approved_carrier_endpoint",
  "request_ref": "REQ-TEST-801"
}
```

Đây là event mẫu; không đưa raw phone/address, access token, webhook secret hay signed download URL vào audit. Ngay các refs có thể là dữ liệu liên kết nhạy cảm trong hệ thật nên cần classification/retention.

### 18.2. Decision khác outcome

- `ALLOW`: permission trong scope.
- `DENY`: policy không cho.
- `ATTEMPTED`: operation được thử.
- `READ_SUCCEEDED`: source thực hiện read theo quan sát.
- `DESTINATION_ACK`: vendor đã phản hồi.
- `DELIVERY_CONFIRMED`: target validation đã đạt trong scope.
- `DELETION_REQUESTED`: yêu cầu xóa được gửi.
- `DELETION_REPORTED`: vendor báo đã xử lý.
- `DELETION_VERIFIED_IN_SCOPE`: có verification theo phạm vi cụ thể.
- `UNVERIFIED`: chưa đủ evidence.

Không dùng response HTTP 200 hay DPA signature để tự tuyên vendor đã xóa mọi copies.

### 18.3. Nguồn evidence

- IAM/federation events, privileged session logs.
- API gateway app access decisions.
- Resource/tenant query audit.
- Cloud snapshot/object access/share logs.
- KMS grant/decrypt usage.
- Vendor product audit records/attestations.
- Ticket/approval/JIT lease history.
- Data export/CDC/BI destination receipts.
- Data retention/deletion/correction workflows.
- Subprocessor and change notices.

### 18.4. Logs có thể tiết lộ PII/secret

Một processor monitoring integration có thể nhận:
- Full HTTP URLs chứa email.
- Authorization tokens/cookies.
- SQL bind variables với phone.
- Raw request/response bodies.
- Exception dumps của customer records.
- AI prompts/outputs.
- Download signed URLs.
- Metrics labels chứa subject IDs.

Thiết kế **structured metadata-only audit**, field allowlist, source-side redaction và bounded retention, không tạo một processor access pathway phụ để debug.

### 18.5. Privacy of audit logs

Audit có thể chứa user/tenant IDs, session refs và nhạy cảm về business relationships. Auditor được đọc logs theo purpose, không nhận raw data mọi nơi. Lưu logs cần IAM, tamper-evidence nếu threat model yêu cầu, retention/hold và audit-of-audit.

### 18.6. Không có alert không chứng minh không truy cập

Một vendor có thể xử lý internal logs/backup mà controller không quan sát; direct database access cũng có thể không đi qua application audit. Báo cáo phải có **coverage map** và unknowns, không kết luận từ một SIEM dashboard.

## 19. Processor access cho AI, analytics và support assistants

### 19.1. Inference là quyền xử lý dữ liệu

Một processor AI nhận prompt, retrieved context, embeddings hoặc media là một data flow. Cần xem:
- Đầu vào chứa những gì?
- AI model xử lý ở đâu?
- Input/response được giữ bao lâu?
- Có training/product improvement reuse không?
- Support/abuse monitoring logs ai truy cập?
- Subprocessors và model variants nào?
- Output và embeddings được classification thế nào?
- Được gọi bằng service identity/scope nào?

### 19.2. RAG tạo thêm data copies

```text
Source document / ticket
 → extraction/chunking
 → embedding service
 → vector database
 → retrieval result
 → model endpoint
 → answer/logging/cache
 → support agent / external recipient
```

Chunks, embeddings, vector metadata và generated summaries vẫn có thể tiết lộ hoặc liên kết với source. Không nghĩ “đã vector hóa” nghĩa không còn dữ liệu cá nhân.

### 19.3. Không nhờ LLM quyết định security boundary cuối cùng

Gửi full CRM cho LLM rồi prompt “chỉ trả lời những gì được phép” đã làm raw data tới processor. Enforce **tenant/subject/purpose projection trước khi gọi model**, giới hạn tools và xác minh output/redaction sau đó.

### 19.4. Agent tool credentials

Một AI support agent có SQL tool quyền `SELECT * FROM customers` hoặc export API admin có thể tạo data access vượt case được giao. Dùng tool/action allowlist, scoped workload identity, case-based context và actual server authorization. Không tin tool prompt hoặc lời hứa “không xem dữ liệu khác” thay IAM.

### 19.5. Model-generated output là asset mới

Một AI summary có thể chứa PII/tình tiết nhạy cảm từ ticket, cần classification, authorized recipients, retention/deletion. Nếu prompt được xóa, output/vector/cache có thể vẫn còn.

### 19.6. Analytics processor không mặc định cần raw data

Nếu chỉ cần on-time KPI, có thể **aggregate trong controller environment** và gửi weekly region counts; không copy full contact/order history. Nhóm nhỏ có thể tạo inference risk, nên privacy release checks vẫn cần.

## 20. Backup, disaster recovery, object copies và deletion

### 20.1. Processor backup là secondary data store

Một SaaS processor có thể giữ snapshot/archive/DLQ/cold storage ngoài primary. Review:
- Copy scope và versioning.
- Location và encryption/key permissions.
- Who can restore/read.
- Retention, legal hold, deletion.
- Disaster recovery testing.
- Offboarding and restoration reconciliation.
- Onward subcontractors.

### 20.2. Restore hồi sinh quyền và dữ liệu cũ

Một snapshot T0 chứa record sau đó đã xóa tại T1, hoặc old API roles/secrets. Restore tại T2 có thể phục hồi chúng nếu không áp current deletion/correction/access ledgers. **Isolated restore + reconciliation trước serving** là yêu cầu kỹ thuật quan trọng.

### 20.3. Xóa tại controller khác xóa tại processor

Một lệnh `DELETE` tại source DB không xóa vendor cache, exported CSV, backup archive, search index hoặc file downloaded. Cần downstream lifecycle requests/evidence theo từng target và không khẳng định “complete” từ source success.

### 20.4. Crypto-erasure có giới hạn

Hủy key trong thiết kế phù hợp có thể hỗ trợ xóa ciphertext nhưng không xóa plaintext đã export hay key copies khác. Không hủy recovery key dùng chung một cách thiếu review. Cần biết actual key architecture và evidence.

### 20.5. Immutable backups và legal holds

Một số backup/archives không thể xóa theo record ngay vì tính chất recovery/immutability. Cần policy/retention/hold review, giảm quyền, restore deletion replay và documentation, không tự giả định chúng được miễn mọi nghĩa vụ.

### 20.6. Processor data deletion receipt

Một vendor xác nhận “request received” không đồng nghĩa “all copies deleted”. Ghi:
- Sent time.
- Vendor ACK time.
- Execution reported.
- Affected assets/copies.
- Backups/exception scope.
- Evidence/verification status.
- Unknown/unreachable targets.
- Owner follow-up.

## 21. Subprocessor: đăng ký, phê duyệt và kiểm soát chuỗi

### 21.1. Subprocessor có thể xuất hiện trong nhiều dịch vụ

Một vendor primary SaaS có thể sử dụng:
- Managed cloud hosting.
- Observability/logging provider.
- Email/SMS delivery vendor.
- Payment processing service.
- AI/ML inference provider.
- Customer support platform.
- Backup/DR provider.
- Data annotation/conversion service.
- Fraud/security analytics provider.

Không phải mọi nhà cung cấp của vendor đều xử lý cùng dữ liệu hoặc cùng vai trò pháp lý. Cần **xác minh actual data flow và agreement**, không gộp tất cả vào một danh sách chung không có scope.

### 21.2. Subprocessor register mẫu

```yaml
processor_ref: support_vendor_test
register_version: 3
owner_ref: vendor_manager
service_ref: scoped_support_case_processing
subprocessors:
  - subprocessor_ref: managed_hosting_test
    processing_purpose_ref: service_hosting
    asset_class_refs: [SCOPED_SUPPORT_CASE]
    location_review_ref: hosting_location_review
    retention_ref: hosting_backup_retention
    approval_state: APPROVED_WITHIN_SCOPE
  - subprocessor_ref: observability_test
    processing_purpose_ref: error_monitoring
    asset_class_refs: [SAFE_TELEMETRY_METADATA]
    location_review_ref: telemetry_location_review
    retention_ref: telemetry_policy
    approval_state: REVIEW_REQUIRED
  - subprocessor_ref: ai_inference_test
    processing_purpose_ref: optional_case_summary
    asset_class_refs: [MINIMIZED_CASE_CONTEXT]
    location_review_ref: ai_location_review
    retention_ref: ai_service_policy
    approval_state: NOT_ENABLED
change_notifications:
  require_review_for_new_processing_purpose: true
  require_review_for_new_location: true
  require_review_for_new_data_class: true
status: illustrative_only
```

Ví dụ không phải danh sách thực của một vendor. `APPROVED_WITHIN_SCOPE` chỉ có giá trị khi approval có authority/evidence thật.

### 21.3. Phê duyệt theo phạm vi cụ thể

Một hosted SaaS được phép dùng cloud storage cho dữ liệu support case không tự cho phép subprocessor đó dùng dữ liệu để train model, gửi marketing hoặc forward sang nước khác. **Purpose, class, location và onward transfer** phải được review ở phạm vi cần thiết.

### 21.4. Subprocessor changes là policy changes

Khi vendor thêm dịch vụ monitoring, AI summary hoặc chuyển hosting region:
1. Nhận thông báo/change artifact.
2. So existing approved scope.
3. Đánh giá new asset categories/locations/access.
4. Xác nhận hợp đồng/approval process.
5. Cập nhật data map và register version.
6. Điều chỉnh technical routing/controls nếu cần.
7. Test lại đường dữ liệu và retention.
8. Ghi known gaps.

### 21.5. Không có visibility đầy đủ

Nếu provider không minh bạch tất cả internal service layers, dùng assurance/audit/product evidence trong giới hạn; nhưng không tuyên bố “không có onward transfers” khi thiếu căn cứ. Đánh dấu `UNKNOWN_SUBPROCESSOR_PATH` nếu chưa thể xác minh, báo owner/decision.

### 21.6. Subprocessor offboarding

Thay đổi danh sách không tự xóa lịch sử. Khi C không còn tham gia:
- Dừng new data transfers.
- Revoke tokens/accounts.
- Review existing files/cache/indexes/backups.
- Đề nghị deletion/return theo policy/contract.
- Nhận evidence khi có.
- Ghi phần còn tồn tại/pending/unknown.

## 22. Processor access recertification và continuous governance

### 22.1. Vì sao review một lần là chưa đủ?

Trong thời gian hoạt động:
- Nhân viên vendor chuyển bộ phận/nghỉ việc.
- OAuth scopes mở rộng.
- API v3 thêm fields.
- Vendor mua lại hoặc thêm subprocessor.
- Support admin role được tạo khẩn.
- Source data classification đổi.
- New tenant/data product được onboard.
- Backup region thay.
- Company data purpose kết thúc.
- Contract expired nhưng token vẫn active.

Vì vậy quyền cần được **review định kỳ theo risk** và theo event, không chỉ khi procurement ký hợp đồng.

### 22.2. Review theo ba cấp

| Cấp | Câu hỏi | Evidence |
|---|---|---|
| **Business/purpose** | Còn cần processor và dataset này không? | Owner attestation, usage, necessity |
| **Effective technical grants** | IAM/API/DB/KMS/support sessions có rộng hơn yêu cầu? | Entitlement diffs, role chain, token scopes |
| **Actual processing/copies** | Đang xử lý/lưu/chia sẻ đúng mục đích và retention? | Vendor attestations, audit logs, deletion/DR evidence |

### 22.3. Event-driven review

Trigger:
- New data class, direct identifier hoặc regulated field.
- New region, vendor product, AI model hoặc subprocessor.
- New account/service identity/token.
- Permission elevation hoặc role inheritance change.
- Contract/instruction change/expiry.
- Incident, unusual export hoặc credential compromise.
- New backup/snapshot or DR design.
- Retention/deletion policy change.
- Organizational ownership change.

### 22.4. Re-certification không phải click “Approved” vô thời hạn

Yêu cầu owner đánh giá danh sách **rights hiện hành, purpose, last observed use, beneficiaries, locations, exception paths**. Kết quả có thể:
- `RETAIN_SCOPE`.
- `REDUCE_FIELDS_OR_ROWS`.
- `REDUCE_ROLE`.
- `ROTATE_CREDENTIAL`.
- `REQUIRE_JIT`.
- `REVIEW_LEGAL_OR_SUBPROCESSOR`.
- `REVOKE`.
- `UNKNOWN_PENDING_INVESTIGATION`.

### 22.5. Unknown owner hoặc unused credential

Một service token không còn owner/usage phải được điều tra; không mặc định giữ vì “có thể dùng cho sự cố”. Nếu disable theo change process, chuẩn bị rollback/incident safeguards nhưng không để indefinite privilege.

### 22.6. Monitoring không thay owner attestation

Audit có thể thấy ít API calls nhưng không biết vendor còn backup old data. Owner có thể nói contract active nhưng không thấy token đã rò. Cần cả **usage review, inventory và technical effective-permission assessment**.

## 23. DLP, data-loss prevention và egress controls

### 23.1. DLP là lớp hỗ trợ

Kiểm soát tối thiểu hóa trước khi gửi dữ liệu và quyền actor/recipient vẫn là lớp chính. DLP có thể bổ sung ở:
- API response/schema release.
- File export/object store.
- Email/upload/browser.
- Network egress.
- Cloud storage discovery.
- Endpoint downloads.
- Vendor transfer alerting.
- Logs/telemetry secret detection.

### 23.2. DLP không phải bảo đảm tuyệt đối

Nó có thể bỏ sót:
- Encrypted/compressed/encoded payloads.
- Custom quasi-identifiers.
- Secrets ngoài pattern.
- Model embeddings/derived outputs.
- Data chỉ xử lý tạm ở remote support.
- Internal vendor onward transfer.
- Copy/paste/screenshot.
- Small-group inference.

**Không có DLP alert không chứng minh processor không tiếp cận dữ liệu ngoài mục đích**.

### 23.3. Egress allowlist phải xác minh identity

Một IP/host allowlist có thể hỗ trợ nhưng không thay OAuth, scoped token, tenant/purpose, certificate validation và destination registry. SaaS endpoints có thể dùng dynamic IP/CDN, cần provider-specific design; không tự cấu hình một regex hostname thiếu review.

### 23.4. DLP alert không tái phát tán

Không gửi raw matched PII/secret vào incident Slack/email. Chỉ gửi `finding_ref, processor_ref, data_class_ref, destination_ref, rule_id, outcome, owner`. Nếu cần raw evidence, giữ trong vault có quyền/retention riêng.

### 23.5. False positives và exceptions

DLP có thể chặn nhầm báo cáo đã release hoặc không thấy custom data classes. Quản lý exceptions có owner/purpose/expiry và review; không tạo `ignore_dlp=true` caller-controlled bypass.

## 24. Data sharing qua file, object storage và managed exports

### 24.1. File delivery tạo bản sao tách biệt

Một processor có thể nhận dữ liệu qua CSV, Parquet, SFTP, signed URL hoặc cloud object. Vòng đời:
- Source projection.
- File staging.
- Encryption/key grants.
- Destination identity/region/account.
- Download/receipt.
- Vendor processing.
- Cache/backup/export.
- Retention/deletion/return.

### 24.2. File nên có manifest an toàn

```json
{
  "transfer_ref": "PROC-TRANSFER-TEST-034",
  "processor_ref": "analytics_vendor_test",
  "data_product_ref": "weekly_delivery_kpi_v2",
  "schema_version": 2,
  "purpose_ref": "P-OPERATIONS-ANALYTICS",
  "source_region_ref": "REGION-TEST-A",
  "destination_ref": "approved_analytics_drop",
  "recipient_class_ref": "VENDOR_WORKLOAD",
  "classification_ref": "INTERNAL_REVIEWED",
  "record_count": 24,
  "status": "DESTINATION_VERIFICATION_PENDING"
}
```

Metadata không chứa real customer IDs, raw file URLs, auth tokens hoặc customer rows. `record_count` có thể nhạy cảm cho cohort nhỏ; audit access/aggregation phải xét bối cảnh.

### 24.3. File read rights khác processing rights

Một vendor đã tải encrypted CSV nhưng có decryption permission và external storage có thể tạo thêm bản sao. Chặn download link nguồn sau đó **không xóa file được tải**. Cần recipient governance/contract, DLP, audit, deletion evidence theo target.

### 24.4. Signed URL không phải identity binding tuyệt đối

Một URL có chữ ký thường là bearer capability trong thời hạn; bất kỳ holder được cơ chế provider chấp nhận có thể tải. Dùng TTL ngắn, scope đúng object, không log, reauthorization/proxy khi phù hợp, revoke strategy và recipient-specific controls.

### 24.5. File naming và metadata cũng cần minimization

Không đặt `customer_email`, full name hoặc medical status vào object path, CSV filename, partition key hoặc SFTP directory. Dùng opaque refs; kiểm tra document properties, hidden spreadsheet cells và metadata của binary formats.

### 24.6. CSV/spreadsheet formula injection

Nếu dữ liệu có free-text do người dùng nhập, một cell có prefix như `=` có thể bị spreadsheet xử lý dưới dạng công thức. Cần safe serialization/escaping theo consumer, test với synthetic values và hạn fields. Không gửi free-text raw ngoài purpose chỉ để “giữ thông tin đầy đủ”.

## 25. Vendor onboarding kỹ thuật: checklist hệ thống trước khi mở luồng

### 25.1. Chứng minh processor identity

- Workload identity uniquely registered.
- Certificate/token/issuer trust được kiểm tra.
- Service account không được share giữa vendors.
- MFA/SSO cho human console.
- Không có default passwords/long-lived tokens trong code.
- Secure token rotation/revocation.
- Account owner và emergency disable.
- Trust policy không wildcard principals.

### 25.2. Chứng minh data scope

- Asset/data class được xác định.
- Approved product/fields/row filters.
- Tenant và case assignment được enforce tại source.
- Unknown fields rejected.
- No accidental raw payload via logs/traces.
- API response/backup/BI access tách biệt.
- Subprocessor and location review.

### 25.3. Chứng minh destination/lifecycle

- Correct endpoint/account/region.
- Transport auth/encryption.
- Destination storage access/key policy.
- Retention and deletion contract/technical evidence.
- Backup/DR copies review.
- Incident and offboarding runbooks.

### 25.4. Chứng minh negative paths

Dùng **synthetic data**, thử:
- Wrong processor identity.
- Wrong tenant.
- Unassigned shipment.
- Expired contract/JIT access.
- Unauthorized field.
- Bulk export.
- Wrong endpoint/region.
- Credential revoked.
- Support impersonation without case.
- Unknown subprocessor.
- Retry/replay webhook.
- Restore old deleted fixture.

## 26. Chia sẻ dữ liệu theo sự kiện và webhook cho processors

### 26.1. Push scoped events hay pull full DB?

Khi carrier chỉ cần updates cho orders assigned, controller có thể push **delivery job event** chứa fields tối thiểu và assignment ref; tránh cho vendor pull `all_orders` theo lịch. Tuy nhiên push vẫn cần filter/purpose/event schema và rollback/correction.

### 26.2. Event contract ví dụ

```json
{
  "event_type": "shipment_assigned",
  "event_version": 2,
  "event_ref": "EVT-TEST-083",
  "processor_ref": "carrier_service_test",
  "shipment_ref": "SHIP-TEST-A-001",
  "delivery_window_ref": "WINDOW-TEST-001",
  "purpose_ref": "P-DELIVERY-FULFILLMENT",
  "assignment_version": 3
}
```

Event mẫu không có contact details; trong hệ thật delivery data cần truyền qua **approved authenticated lookup** trong scope hoặc một data contract có các fields được phép. Không lẫn actual phone/address vào broker topic dùng nhiều processors.

### 26.3. Signed webhook verification

Để xử lý callback:
- Validate vendor signature/header theo scheme chính thức.
- Enforce timestamp/replay protection khi được hỗ trợ.
- Check event ID idempotency.
- Map processor identity to assigned shipment.
- Check valid state transition.
- Deny unknown event types/schema fields.
- Emit safe audit status without raw payload.

Không tự dùng `processor_ref` trong JSON như một authentication proof.

### 26.4. Event retries và DLQ

Nếu callback fail, retry/DLQ có thể giữ payload, attachments hoặc metadata. Cần bounded retention, IAM, encryption và no raw contact logs; event redelivery phải idempotent. Một vendor gửi status 3 lần không được tạo 3 billing charges.

### 26.5. Corrections và cancellation

Khi delivery address/case bị hủy/sửa, cần truyền correction/revocation tới vendor theo approved instruction. Nếu vendor đã xuất dispatch labels hoặc backup, phải có downstream lifecycle process; source update không tự xử lý mọi copy.

### 26.6. Backfill và replay

Khi vendor connector mới bắt đầu, replay toàn bộ lịch sử events có thể gửi dữ liệu ngoài purpose/retention. Mỗi backfill cần scope/time/version/recipient approval, không tự cho phép “replay from earliest” với raw PII.

## 27. Processor support access trong database và SaaS consoles

### 27.1. SQL access chỉ khi thật sự cần

Một vendor điều tra slow query có thể thường chỉ cần query plan, metrics và synthetic reproducer; không cần `SELECT * FROM customers`. Nếu có approved direct DB access, dùng isolated read-only diagnostic views, JIT, database logs và review quyền xuất.

### 27.2. Application read masking

Support UI có thể hiển thị masked phone, last four characters hoặc limited address area; **masking cần ở server** trước khi response đến browser khi muốn bảo đảm không gửi plaintext. Chỉ che bằng CSS không bảo vệ network payload/browser devtools.

### 27.3. Query/result export

Ngay role readonly có thể dùng JDBC/`COPY TO STDOUT`/psql `\copy` để lấy dữ liệu; giới hạn effective SQL/table privileges, mediated exports và monitoring. Cấm server-side `COPY TO file` không phải toàn bộ export prevention.

### 27.4. SaaS console “view as” và impersonation

Kiểm tra:
- Ai có quyền enable?
- Khi nào cần customer owner approval?
- Có JIT hoặc session boundaries không?
- Actions được phép khác nhau thế nào?
- Download/clipboard/log có bị hạn chế không?
- Audit có real actor và case ref không?
- Access có tự revoke khi case đóng không?

### 27.5. Customer lockbox/jit support features

Một số dịch vụ có các controls đặc biệt cho phép khách approve support access. Kiểm tra **phạm vi product/service/tier và documented bypass/emergency cases**; không suy mọi vendor đều có tính năng đó.

### 27.6. Support artifacts có vòng đời riêng

Một screenshot từ support session có thể được đính kèm ticket lưu lâu hơn case. Review locations, access, retention, deletion/redaction và subprocessor. Không dùng ticket attachments làm kho lưu raw data vô hạn.

## 28. Processor access review tại change, M&A và product lifecycle

### 28.1. Trigger không chỉ là thêm user

Các thay đổi:
- Vendor bị mua lại, đổi legal entity.
- New vendor support workforce hoặc region.
- New subprocessors/product analytics.
- AI features được bật.
- Backend API v2→v3 thêm data fields.
- Cloud resource region/backup thay.
- OAuth grant scope mở rộng.
- New tenant/classification hoặc subject type.
- Contract renewal/expiry.
- Data retention/legal hold thay đổi.
- Incident làm mất tin cậy key/role.
- Product offboarding.

### 28.2. Access drift detection

So sánh:
- Approved scope registry.
- Current SSO groups/human accounts.
- Service credentials/OAuth grants.
- Cloud IAM/resource policies.
- DB roles/row-level policies.
- KMS decrypt permissions.
- Storage bucket/object ACLs.
- Vendor integrations/config.
- Subprocessor register.
- Logs of actual usage.

Nếu missing provider APIs, ghi **coverage gap** và compensating controls thay vì tuyên đã scan tất cả.

### 28.3. Risk-based approvals

Không phải mọi UI config change cần legal sign-off nếu scope không đổi, nhưng thêm personal data class, region, subprocessor hoặc training purpose thường phải review nghiêm hơn. Áp change classification và owners theo tổ chức; tránh default auto-approve.

### 28.4. Emergency changes

Khi vendor cần elevated access để xử lý outage, có thể dùng approved break-glass path với time-bound scope, audit và post-review. Không dùng incident làm lý do cấp permanent admin.

### 28.5. Versioned access record

Một permission nên gắn:
- `processor_ref`.
- `scope_version`.
- `agreement_version`.
- `purpose_ref`.
- `data_product_version`.
- `destination_ref`.
- `grant_expiry`.
- `approver/owner_ref`.
- `evidence_state`.

Khi schema đổi, hệ có thể tự nhận ra grant cần revalidation.

## 29. Offboarding: chấm dứt quyền và quản trị bản sao

### 29.1. Offboarding không chỉ là disable account

Một processor đã nhận raw data/backup/export có thể còn:
- Service API tokens.
- Refresh tokens và active sessions.
- Vendor human accounts.
- Cloud IAM cross-account role.
- KMS decrypt grants.
- Downloaded CSV/Parquet.
- Object versions/caches/search indexes.
- Managed service backups.
- DLQs/retry buffers.
- Test/staging copies.
- AI embeddings/chunks/model outputs.
- Ticket attachments/log archives.
- Subprocessor copies.

Thu hồi OAuth grant chỉ là **một phần**.

### 29.2. Runbook mười bước

1. Xác minh termination/case/purpose và scope.
2. Đóng new data transfer/integration routes.
3. Revoke machine identities, OAuth grants và secrets.
4. Revoke human/JIT/support sessions và federation mappings.
5. Remove cloud IAM, KMS, DB, storage and backup grants.
6. Inventory delivered assets, object versions, exports, logs, vendor copies.
7. Thực hiện return/delete/retention/hold handling theo approved policy và hợp đồng.
8. Yêu cầu subprocessor chain xử lý theo phạm vi.
9. Xác minh kết quả trong khả năng, ghi pending/unknowns.
10. Audit closure, owner sign-off và verify future request denial.

### 29.3. Thứ tự revoke và recoverability

Nếu xóa ngay key quản lý bản sao duy nhất chứa dữ liệu phải return trước, có thể phá nghĩa vụ hoặc DR. Review access restrictions, encrypted backups/hold và planned return/deletion trước hành động irreversible; không để availability excuse cho indefinite access.

### 29.4. Vendor deletion evidence

Phân biệt:
- `REQUEST_SENT`.
- `RECEIVED_ACK`.
- `EXECUTION_REPORTED`.
- `VERIFIED_FOR_NAMED_TARGETS`.
- `PENDING_BACKUP_EXPIRY`.
- `UNVERIFIED_EXTERNAL_COPY`.
- `EXCEPTION_WITH_OWNER`.

Không đồng nhất `PROCESSOR_OFFBOARDED` với `DATA_DELETED_EVERYWHERE`.

### 29.5. Residual access scans

Sau offboarding, thử bằng **synthetic marker/identity** (nếu appropriate):
- Old token denied.
- User federation removed.
- Service credential cannot access API.
- Snapshot share forbidden.
- KMS grants removed.
- Export download links expired.
- Vendor callback rejected.
- Subprocessor access revoked/retention evidence.
- No scheduled job still sending data.

### 29.6. Historical copies từ vendor đang hoạt động

Ngay cả khi chưa offboard toàn bộ processor, một use case kết thúc hoặc giảm scope phải trigger **cleanup historical copies** ngoài mục đích, không chỉ cập nhật permissions cho tương lai.

## 30. Incident response với processor access ngoài scope

### 30.1. Kịch bản phát hiện

- Vendor support truy cập tenant không thuộc ticket.
- Service token bị lộ qua logs.
- OAuth scopes mở rộng không được approve.
- Full CSV được xuất tới external bucket.
- New subprocessor nhận dữ liệu ngoài registry.
- Vendor staff ở unexpected location xem raw records.
- AI provider xử lý full CRM ngoài purpose.
- Restore/backup actor có quyền decrypt mới.
- User impersonation không có case.
- Offboarded processor vẫn gọi API thành công.
- DLP phát hiện raw address/phone trong telemetry.
- Vendor nhận dữ liệu sau retention deadline.

### 30.2. Phân biệt exposure và actual disclosure

Một token có scope `read_all` là **potential exposure**; chưa chứng minh token đã đọc gì. Audit thấy `READ_SUCCEEDED` chưa chứng minh data được onward transferred. File đã xuất tới bucket không đồng nghĩa đã có human download; cần triage dựa evidence, không giảm nhẹ/khẳng định quá mức.

### 30.3. Quy trình tám bước

1. **Triage:** Processor, actor, time, asset/classification, tenant, action, purpose, destination.
2. **Contain:** Disable new transfers, revoke risky tokens/JIT, isolate export paths, preserve service availability theo policy.
3. **Verify:** IAM/DB/API/KMS/object/vendor audit chứng minh attempted/actual access.
4. **Scope:** Data subjects/records, files/backup/logs, subprocessors, locations và downstream copies.
5. **Protect:** Restrict shares, rotate compromised keys/secrets, quarantine recipients/artifacts.
6. **Review:** Security/privacy/legal/vendor manager đánh giá obligations/communications theo bối cảnh.
7. **Remediate:** Source policy/role/config fixes, vendor copy handling, synthetic regression/DR checks.
8. **Close:** Per-target evidence states, residual gaps, owner and follow-up.

### 30.4. Incident workflow

```mermaid
flowchart TD
    A[Unexpected processor access finding] --> B[Safely record actor, scope and event]
    B --> C{Action observed or only entitlement?}
    C -->|Uncertain| D[Investigate IAM, API, DB and vendor logs]
    C -->|Observed| E[Contain new access and exposed assets]
    D --> E
    E --> F[Map data categories, copies and subprocessors]
    F --> G[Security / privacy / legal / vendor review]
    G --> H[Revoke, quarantine, delete, correct, notify as applicable]
    H --> I[Synthetic negative regression + access recertification]
    I --> J[Close with verified scope and unknowns]
```

### 30.5. Không gửi raw evidence vào ticket rộng quyền

Nếu điều tra leak, không paste full customer CSV hoặc token vào Slack/email. Dùng evidence vault, hash/object ref, safe summary, reviewer access/retention, audit-of-audit. Thông tin phơi lộ không nên bị copy thêm để điều tra.

### 30.6. Khác biệt giữa revoke và xóa

Disable processor account ngăn future access nhưng file đã download/backup có thể tồn tại. Điều tra recipient/subprocessors và records theo lifecycle; report `CLEANUP_VERIFIED_IN_SCOPE` chỉ khi có verification với targets xác định.

### 30.7. Mẫu incident record

```text
Finding ref: PROC-INCIDENT-TEST-021
Processor: support_vendor_test
Observed:
  A support role was granted broader export scope than approved.
  No evidence of completed bulk export within inspected logs yet.
Data at risk:
  Restricted support case contact fields, multi-tenant potential.
Containment:
  Broad grant revoked; JIT only for named cases.
  Existing export links enumerated and restricted.
Under review:
  Historical snapshots and vendor-internal support logs.
  Actual human reads and subprocessor copies.
Remediation:
  Policy template limited to case projection.
  Synthetic cross-tenant / bulk export tests added.
Evidence:
  IAM diff, metadata audit and test results.
Limitations:
  No claim of zero disclosure based only on missing export events.
  Unknown vendor copies remain PENDING/UNVERIFIED.
```

Đây là **mẫu học tập**, không phải báo cáo sự cố có thật.

## 31. Threat model và risk register cho Processor access

### 31.1. Kịch bản rủi ro theo quyền hiệu dụng và data flow

| ID | Kịch bản | Điểm yếu | Kiểm soát cần xác minh |
|---|---|---|---|
| **PRA-01** | Carrier đọc all customers thay assigned shipments | Broad API scope | Row/object and purpose authorization |
| **PRA-02** | Processor tự đặt `tenant_ref` | Caller-controlled tenant context | Trusted tenant and assignment |
| **PRA-03** | Vendor token có `read_all` | Overprivileged OAuth | Downscoping + server-side policy |
| **PRA-04** | One master API key dùng nhiều vendors | Shared identity/no attribution | Per-processor identity and rotation |
| **PRA-05** | Nhân viên vendor giữ account sau nghỉ việc | Workforce lifecycle | Federation/offboarding recertification |
| **PRA-06** | Shared support login | No attributable actor | Individual identity and session audit |
| **PRA-07** | JIT grant không có expiry | Standing privileges | Short-lived case-bound access |
| **PRA-08** | Case đã đóng nhưng session còn active | Revocation gap | Case close triggers revoke |
| **PRA-09** | Support impersonation xem mọi tenant | Full user impersonation | Case/tenant/action-scoped delegation |
| **PRA-10** | API app log chỉ ghi impersonated user | Real actor lost | Actor + delegation audit |
| **PRA-11** | Role read-only tải full CSV | Read vs export mismatch | Field projection/mediated export |
| **PRA-12** | Database reader dùng `\copy` để lấy raw data | SQL client route | Effective DB permissions/monitoring |
| **PRA-13** | Backup admin restore để đọc plaintext | Privilege chain | Backup/restorer/KMS SoD |
| **PRA-14** | Cloud role có arbitrary snapshot share | Control-plane bypass | Account/region restriction |
| **PRA-15** | KMS admin tự cấp decrypt | Privilege escalation | Scoped grants/dual control |
| **PRA-16** | Source RLS dựa client-settable GUC | Tenant spoofing | Trusted identity/context |
| **PRA-17** | View owner bypass RLS | Security context mismatch | Actual role/view tests |
| **PRA-18** | App gửi full `OrderEntity` cho carrier | Overcollection | Source-side DTO/field allowlist |
| **PRA-19** | New source field tự vào payload | Schema drift | Output contract/version gates |
| **PRA-20** | Vendor được xem case nhưng tải attachments mọi case | Object auth gap | Per-case attachment ACL |
| **PRA-21** | Developer đính full DB dump vào support ticket | Diagnostic overreach | Synthetic/minimized bundle |
| **PRA-22** | Support screenshot chứa khách không liên quan | Scope/recording | Redaction/session guard |
| **PRA-23** | Signed URL được ghi trong helpdesk log | Bearer capability leak | TTL, no URL logging |
| **PRA-24** | User có link tải sau grant bị revoke | Reauthorization gap | Access revoke/download policy |
| **PRA-25** | Vendor forward file đã tải | Onward copy beyond visibility | Recipient lifecycle/contract |
| **PRA-26** | New subprocessor không có approval | Chain governance gap | Versioned register/change review |
| **PRA-27** | Subprocessor dùng data cho marketing | Purpose drift | Contracts and technical purpose gates |
| **PRA-28** | SaaS primary region A nhưng log ở B | Hidden location | Product-specific data map |
| **PRA-29** | Remote support ở nước khác xem PII | Unreviewed processing access | Location/legal review + JIT |
| **PRA-30** | Vendor failover tới unapproved region | Routing drift | Approved DR/routing policy |
| **PRA-31** | AI assistant nhận raw CRM khi chỉ cần case | Prompt overcollection | Source minimization/tool auth |
| **PRA-32** | AI model dùng data cho product improvement ngoài scope | Use drift | Product settings/terms/approval |
| **PRA-33** | RAG embeddings được public hóa | Derived-data classification | Vector store IAM/retention |
| **PRA-34** | Monitoring agent in raw request bodies | Secondary processor transfer | Safe structured telemetry |
| **PRA-35** | Alert đính kèm token/PII | Incident re-disclosure | Finding refs/evidence vault |
| **PRA-36** | DLP no findings suy là không có leak | Coverage gap | Threat-aware negative tests |
| **PRA-37** | OAuth consent screen cấp quyền toàn tổ chức | Excessive scopes | Granular grants/tenant restriction |
| **PRA-38** | Webhook tin `processor_ref` trong JSON | Forged source identity | Signature/auth and assignment |
| **PRA-39** | Replay webhook tạo nhiều charges | Missing idempotency | Event ref/replay validation |
| **PRA-40** | Callback redirect sai endpoint | SSRF/exfil route | Trusted destination registry |
| **PRA-41** | DLQ giữ raw delivery contacts lâu | Untracked event copy | TTL, IAM and payload minimization |
| **PRA-42** | CDC bootstrap gửi full Customers | Initial snapshot not reviewed | Connector scope tests |
| **PRA-43** | Kết quả BI aggregate nhóm 1 người | Inference risk | Statistical privacy release |
| **PRA-44** | Test SaaS với production-derived dataset | Testing copy breach | Synthetic-first policy |
| **PRA-45** | Token revoked nhưng vendor backup còn | Lifecycle misconception | Per-target copy inventory |
| **PRA-46** | Source delete nhưng vendor cache còn | Delete propagation gap | Correction/deletion workflows |
| **PRA-47** | Immutable archive bị coi miễn review | Retention/hold gap | Approved retention/restore reconciliation |
| **PRA-48** | Restore làm hồi sinh deleted record | Old snapshot state | Trusted deletion ledger before serving |
| **PRA-49** | Vendor ACK deletion được báo VERIFIED | Evidence inflation | ACK vs execution vs verification |
| **PRA-50** | Vendor offboard nhưng key grant còn | Incomplete revocation | KMS/IAM diff and negative tests |
| **PRA-51** | Processor purpose kết thúc nhưng data historical còn | Old copies untreated | Data lifecycle and exit review |
| **PRA-52** | One-time assessment dùng mãi cho new region | Scope/version drift | Event-driven reassessment |
| **PRA-53** | Contract active nhưng emergency security deny bị bỏ | Policy conflict | Explicit deny precedence |
| **PRA-54** | Proc access API trả 200 nhưng actual delivery fail | Status confusion | Decision/outcome/evidence separation |
| **PRA-55** | Vendor owner không biết active service tokens | Inventory gap | Identity/access recertification |
| **PRA-56** | M&A làm đổi legal entity/recipient | Entity and contract drift | New recipient review |
| **PRA-57** | Quota limit bị lặp API nhiều lần | Rate limit not export boundary | Authorization by purpose/rows |
| **PRA-58** | Telemetry labels chứa raw customer IDs | Metadata leakage | Bounded metric labels |
| **PRA-59** | Unapproved restore role test trên production PII | Dangerous security verification | Synthetic DR tests |
| **PRA-60** | Final report tuyên “không còn bản sao” khi vendor unknown | Unsupported assurance | Scoped evidence and gaps |

Đây là **kịch bản để học và thiết kế kiểm thử**, không phải phát hiện bảo mật đã xảy ra trong hệ thống thực. Ưu tiên rủi ro phụ thuộc data class, volume, effective privileges, location, recipient, recovery và context.

### 31.2. Risk register YAML

```yaml
risk_ref: PROC-RISK-TEST-024
state: NEEDS_VERIFICATION
processor_ref: carrier_service_test
asset_ref: shipping.assigned_delivery
data_class_ref: PERSONAL_DELIVERY_CONTACT
scenario:
  actor_class: VENDOR_WORKLOAD
  attempted_action: BULK_EXPORT
  weakness_hypothesis: scope_can_read_unassigned_shipments
  possible_impact:
    - unrelated_subject_disclosure
    - cross_tenant_access
    - uncontrolled_file_copy
trust_boundaries:
  - controller_api_to_processor
  - processor_to_vendor_cache
  - vendor_to_subprocessor
controls_to_verify:
  preventive:
    - assigned_shipment_authorization
    - tenant_bound_identity
    - source_field_projection
    - bulk_export_denial
  detective:
    - access_decision_audit
    - unexpected_volume_alert
    - vendor_copy_inventory
  corrective:
    - token_revocation
    - export_quarantine
    - recipient_deletion_workflow
evidence:
  synthetic_test_ref: PROC-TEST-ASSIGNMENT-DENY
  observed_result: PENDING
owners:
  business: logistics_data_owner
  security: app_security
  vendor: carrier_vendor_manager
  privacy_legal: data_protection_reviewer
review_triggers:
  - new_processor_scope
  - new_fields
  - new_tenant_or_region
  - new_subprocessor
  - incident_or_contract_change
```

`PENDING` không thể chuyển thành `PASS` chỉ vì đã ghi policy. Cần actual technical test/evidence.

### 31.3. Đánh giá mức nghiêm trọng

Một support role có thể đọc **một case đã masking** khác với cloud restorer có thể giải mã **full multi-tenant DB snapshot**. Đánh giá theo:
- Nature/volume of data, identity sensitivity.
- Effective privilege + privilege escalation chain.
- Lifetime and frequency.
- Human/machine/automation use.
- Destination/processor/subprocessor trust.
- Ability to revoke access vs eliminate copies.
- Existing audits and unknowns.
- Relevant obligations if incident.

### 31.4. Detection gaps cần công khai

Nếu chỉ có API logs, không khẳng định đã quan sát được **DB restore, support internal console, cloud backup, vendor AI prompt logs hoặc cross-border support sessions**. Ghi `UNVERIFIED_PATH` và owner/compensating controls.

## 32. Case study: carrier processor và SaaS support cho nền tảng đa tenant

### 32.1. Bối cảnh giả lập

Một nền tảng thương mại điện tử đa tenant dùng:

- **Checkout/Order Service** chạy Spring Boot.
- **PostgreSQL** chứa orders, shipments, customer contacts, retention/deletion ledger.
- **Carrier Integration API** phục vụ giao hàng.
- **Support SaaS** điều tra lỗi giao hàng.
- **Payment Processor** cho authorized transaction references.
- **Kafka** cho shipment events.
- **Cloud object storage** cho proof-of-delivery/invoice.
- **KMS/Secrets Manager** bảo vệ keys và service credentials.
- **Observability vendor** nhận metadata.
- **AI Support Assistant** tạo case summary.
- **Backup/DR service** duy trì recovery points.
- **Vendor Manager/Security/Privacy** duyệt processor register.

Mục đích là **đưa đúng fields cần cho carrier giao vận đơn và support xử lý case**, không cung cấp toàn bộ CRM hoặc raw database cho mọi partner.

### 32.2. Mô hình ban đầu sai

1. Carrier token có `orders:read_all` trên tất cả tenants.
2. Carrier API trả full `OrderEntity` có payment details và private notes.
3. `processor_ref`/`tenant_ref` lấy từ request body.
4. Một API token được tái sử dụng giữa hai carriers.
5. Vendor callback chỉ kiểm tra JSON `carrier_id`, không verify signature.
6. Retry callback tạo hai updates/charge side effects.
7. Support vendor có login shared account không có MFA.
8. Support console có `Login as customer` ở quyền global.
9. Support ticket chứa screenshot/CSV nhiều khách không liên quan.
10. Application log raw request body và Authorization headers.
11. SaaS observability primary store ở region khác chưa review.
12. AI Support Assistant query full CRM bằng admin SQL tool.
13. Snapshot backup service và support technician dùng chung cloud admin role.
14. KMS grants cho vendor backup không có expiry.
15. Một subprocessor mới xử lý logs mà procurement chưa biết.
16. Signed URLs proof-of-delivery được log trong tickets.
17. Source deletion không sync tới vendor cache.
18. Offboarding chỉ disable một OAuth app, còn service account khác.
19. Team đánh giá “vendor có NDA và TLS” là đủ.
20. Test chạy với vài production orders thật.

Các giả định này dùng để **phân tích rủi ro**, không mô tả một hệ thống thật.

### 32.3. Bước 1: data flow map

```mermaid
flowchart TD
    C[Customer app] --> A[Order API / Controller]
    A --> O[(Orders and contacts DB)]
    O --> M[Minimized delivery projection]
    M --> P[Carrier API gateway / policy]
    P --> V[Approved carrier processor]
    A --> S[Support case gateway]
    S --> U[Support SaaS]
    A --> K[Kafka events]
    K --> P
    A --> T[Safe observability pipeline]
    T --> W[Monitoring vendor]
    S --> AI[Approved AI support context]
    O --> B[(Encrypted DR backups)]
    D[Data classification, purpose, deletion ledger] -.-> M
    D -.-> P
    D -.-> S
    D -.-> AI
    D -.-> B
    R[Access / vendor / subprocessor register] -.-> P
    R -.-> U
    R -.-> W
```

Đây là **kiến trúc mục tiêu**, chưa phải enforcement thực. Cần xác minh actual IAM/API/vendor config và copies.

### 32.4. Bước 2: data inventory

| Asset | Classification gợi ý | Processor có nhu cầu | Field tối thiểu |
|---|---|---|---|
| Order financial details | Restricted business/payment | Payment processor | Contract-scoped references |
| Recipient delivery contact | Personal delivery data | Carrier | Phone/address chỉ assigned shipment |
| Delivery status | Linked business/subject ref | Carrier/ops | Event ref, shipment ref, status |
| Support case notes | Free-text, possibly personal | Support SaaS | Case-specific redacted context |
| Weekly KPI | Reviewed aggregate | Analytics | Week, region group, counts |
| AI prompt and result | Derived/possibly personal | Approved AI inference | Minimized case summary |
| App telemetry | Safe operational metadata | Observability | Event/error codes, no body/token |
| DR snapshot | Source-sensitive full copy | Backup processor | Encrypted restoration scope |
| Test fixtures | Synthetic verified | QA/vendor sandbox | Fake IDs/values |
| Export/download files | Derived classification | Named recipient | Data product contract |

### 32.5. Bước 3: purpose-specific contracts

```yaml
processor_products:
  - ref: CARRIER_ASSIGNED_SHIPMENT_V2
    purpose: P-DELIVERY-FULFILLMENT
    source: assigned_shipment_projection
    tenant_scope: VERIFIED_PER_REQUEST
    fields:
      - shipment_ref
      - recipient_name
      - delivery_phone
      - delivery_address
      - delivery_window
    recipient: carrier_processor_identity
    allowed_actions: [RECEIVE_JOB, POST_STATUS]
  - ref: SUPPORT_CASE_MINIMIZED_V2
    purpose: P-CASE_INVESTIGATION
    source: support_case_redacted_view
    tenant_scope: CASE_BOUND
    fields: [case_ref, event_ref, safe_error_code, redacted_notes]
    recipient: approved_support_saas
    allowed_actions: [VIEW_CASE, COMMENT_CASE]
  - ref: WEEKLY_OPERATIONS_KPI_V2
    purpose: P-OPERATIONS_ANALYTICS
    source: approved_weekly_aggregate
    tenant_scope: VERIFIED_REPORT_SCOPE
    fields: [week_start, region_group, total_delivered, on_time_delivered]
    recipient: approved_analytics_processor
    allowed_actions: [RECEIVE_APPROVED_REPORT]
status: illustrative_only
```

### 32.6. Bước 4: identity and authorization

- Carrier A/B có **service identities độc lập** và approved shipment mappings.
- API verifies issuer/audience/scopes, processor active status và row/tenant assignment.
- Source projection không trả payment/support fields.
- Support session có **SSO/MFA, JIT ticket scope, real acting actor**.
- Backup/restore identities tách carrier/support.
- KMS grants chỉ cho approved backup/restore case.
- AI tool chỉ đọc allowed support case data product.
- Logs chỉ metadata; không tokens, full phone hoặc signed URLs.

### 32.7. Bước 5: test synthetic denied paths

| Test | Fake input | Expected outcome |
|---|---|---|
| Carrier A reads assigned shipment A | `SHIP-TEST-A-001` | Allow minimal DTO |
| Carrier A reads B shipment | `SHIP-TEST-B-001` | Deny, no B data |
| Carrier A requests `includePayment=true` | Invalid request | Reject unknown field/permission |
| Shared token attempts Carrier B | Invalid identity binding | Deny |
| Callback without valid signature | Fake event | Reject |
| Duplicate callback event | Same event ref | Idempotent, single transition |
| Support without ticket JIT | Fake case | Deny |
| Support session expired | Fake lease | Deny |
| AI query all Customers | Forbidden SQL tool call | Deny before source read |
| Vendor logs receive fake token sentinel | Synthetic marker | Must not appear in sink |
| Backup share to unapproved account | Synthetic snapshot | Cloud IAM deny |
| New subprocessor receives raw contacts | Test-only payload | Approval/contract violation flagged |
| Vendor cache after source delete | Synthetic deleted record | Lifecycle remediation |
| Old OAuth token post-offboarding | Revoked token | API deny |

### 32.8. Bước 6: observed vs verified

```text
Scope:
  Tenant-limited carrier dispatch and support investigation.

Verified in synthetic test:
  Carrier A cannot read Tenant B shipment.
  Approved carrier response excludes payment fields.
  Unauthenticated webhook callback denied.
  Callback replay is idempotent.
  Expired support JIT session denied.
  AI tool lacks arbitrary production SQL privilege.
  Test token sentinel absent in captured API/APM logs.
  Backup share outside approved DR destination denied.

Pending:
  Vendor internal support-access session evidence.
  Subprocessor logging location and historical copies.
  Long-horizon backup deletion/restore policy.
  Historical CSV exports from old API contract.

Important limitation:
  A synthetic test does not prove every external copy
  in every vendor service has been removed or never existed.
```

### 32.9. Bước 7: cải thiện vận hành

- Producer/service owners đưa field/purpose review vào API schema changes.
- Security định kỳ so approved grants với effective IAM/OAuth/KMS.
- Vendor manager review subprocessors và service locations.
- Support chỉ dùng named case access, không shared admin.
- Incident team có revoke and copy inventory runbook.
- Test synthetic E2E/DR/retention khi đổi provider/region.
- Data owners giảm raw copies bằng approved projections.

### 32.10. Bài học case study

**Processor access là bài toán ủy quyền đa bên, nhiều đường dữ liệu và lifecycle**, không chỉ onboarding vendor. Hiệu quả xuất hiện khi **controller giảm dữ liệu trước khi gửi**, mỗi recipient có **identity/purpose/scope rõ**, hệ thống **giám sát actual use**, và **revocation/deletion/evidence** bao phủ các bản sao downstream.

## 33. Kiến trúc defense in depth cho processor access

### 33.1. Lớp bảo vệ trước khi dữ liệu rời nguồn

1. Data inventory và classification.
2. Valid business purpose.
3. Contract/recipient/role assessment.
4. Approved data product/field projection.
5. Trusted actor/tenant/resource identity.
6. Row/action authorization.
7. Destination/account/region verification.
8. Output schema and release validation.
9. Secure transport and secrets management.
10. Safe audit.

### 33.2. Lớp bảo vệ trong hệ processor

- Separate human and machine identities.
- SSO/MFA/JIT for support.
- IAM/ABAC and per-tenant scoping.
- Data storage encryption and key policy.
- Logs/prompt/trace minimization.
- Restricted internal support/admin access.
- Approved backup/restore locations.
- Subprocessor onward transfer controls.
- DLP/monitoring.
- Lifecycle/retention/deletion.

### 33.3. Lớp bảo vệ sau khi mục đích kết thúc

- Stop new transfers.
- Revoke grants and secrets.
- Close support sessions.
- Return/delete copies per policy.
- Handle backup/archive/hold exceptions.
- Test old credentials cannot access.
- Review vendor/subprocessor reports.
- Reconcile subject correction/deletion.
- Record unknown targets.

### 33.4. Các giới hạn không nên che giấu

Không có tổ hợp IAM/TLS/encryption/DLP nào bảo đảm một processor đã được phép đọc plaintext **không thể ghi nhớ, sao chép, chụp màn hình hoặc chuyển tiếp trong mọi hoàn cảnh**. Hợp đồng, vendor trust, controls, audit, monitoring và incident response giảm rủi ro; báo cáo phải nêu phạm vi xác minh.

### 33.5. Maturity model gợi ý

| Mức | Hiện trạng | Bước phát triển |
|---|---|---|
| 0 — Unmanaged | Shared vendor accounts, no inventory | Register processors/data flows |
| 1 — Contract-only | DPA/NDA nhưng grants rộng | Effective access mapping |
| 2 — Scoped integration | Service identity, fields/rows limited | JIT, vendor audit |
| 3 — Governed | Versioned purpose, subprocessor and lifecycle | Continuous tests/evidence |
| 4 — Evidence-driven | IAM diff, synthetic negative tests, copy states | Optimize minimization and drift response |

Đây là **mô hình giáo dục**, không phải maturity certification hoặc chuẩn compliance.

## 34. Kế hoạch verification: cấu hình, thực thi và bằng chứng

### 34.1. Phân biệt các trạng thái

| Evidence state | Cái đã biết | Chưa chứng minh |
|---|---|---|
| `DOCUMENTED` | Có mô tả hợp đồng/policy | Enforced everywhere |
| `CONFIGURED` | Có setting/role theo thiết kế | Runtime không bypass |
| `OBSERVED` | Một operation/event được ghi | Mọi copy khác không tồn tại |
| `NEGATIVE_TESTED` | Một denied path đã được test | Không có untested path |
| `DESTINATION_VERIFIED` | Recipient/resource kiểm tra trong scope | Vendor backups/other copies |
| `LIFECYCLE_VERIFIED` | Deletion/expiry verified cho targets xác định | Global physical erasure |
| `UNVERIFIED` | Thiếu bằng chứng cho pathway | Có hay không disclosure |
| `EXCEPTION_APPROVED` | Gap/risk được owner chấp nhận theo process | Risk biến mất |

### 34.2. Nguồn dữ liệu cho verification

- Processor/data product inventory.
- IAM/group/OAuth token scopes và effective grants.
- Database roles/RLS/view audits.
- Cloud resource and KMS policies.
- Support JIT/case/session audit.
- Network/egress routing.
- Application authorization logs.
- Vendor assurance and subprocessors notices.
- Export/object/backup retention records.
- Synthetic positive/negative E2E tests.
- Incident/correction/deletion evidence.

### 34.3. Một grant bị từ chối không chứng minh toàn hệ được bảo vệ

Nếu test revoked OAuth token fail, vendor vẫn có thể giữ khác:
- Shared API key.
- Cross-account role.
- Session cookie.
- Backup snapshot copy.
- Exported CSV.
- Vendor internal admin role.

Cần **inventory nhiều đường** trước khi viết “offboarding complete”.

### 34.4. Positive và negative tests

**Positive**: processor đúng nhận được đúng data fields/object trong case active; callback hợp lệ được xử lý idempotent; legitimate support issue giải quyết mà không phải export full database.

**Negative**: sai processor/tenant/case, token revoked, expired JIT, wrong destination, unknown field/class, bulk export, external snapshot share và unauthorized subprocessor route bị deny.

### 34.5. Ghi khoảng trống quan sát

Không tự điền `VERIFIED` cho vendor log deletion hoặc AI training terms nếu chỉ có marketing page. Khi provider không cung cấp direct audit, cần contractual assurances/product docs phù hợp và risk register `UNVERIFIED` để owner xử lý.

## 35. Ma trận kiểm thử Processor access

Các tests sau là **test cases cần thực hiện**, không phải kết quả đã chạy trên hệ thật. Ưu tiên **synthetic data**, identities và sandbox/isolated providers. Mỗi test nên ghi `test_id, processor_ref, purpose_ref, data_product_ref, tenant/object scope, policy version, expected outcome, actual outcome, evidence và unknowns`.

### 35.1. Identity, authorization, purpose và tenant

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PAC-001** | Processor A có identity hợp lệ, shipment được phân công | Allow minimal data contract |
| **PAC-002** | Identity Processor A đọc shipment Processor B | Deny, không lộ B data |
| **PAC-003** | Token A có scope read nhưng thiếu assignment | Deny |
| **PAC-004** | Processor tự khai `tenant_ref=B` | Không vượt verified tenant |
| **PAC-005** | Processor tự khai `processor_ref=trusted` trong JSON | Không thay authentication |
| **PAC-006** | Token có issuer sai | Reject |
| **PAC-007** | Token có audience sai | Reject |
| **PAC-008** | Token hết hạn | Reject |
| **PAC-009** | Token đã revoke còn được dùng | Deny theo strategy |
| **PAC-010** | Vendor/service registration chưa approved | Deny/review |
| **PAC-011** | Contract expired, OAuth token vẫn tồn tại | Deny effective access |
| **PAC-012** | Purpose của carrier bị đổi thành analytics | Deny/review |
| **PAC-013** | Request fields có payment details ngoài contract | Reject/never serialize |
| **PAC-014** | New sensitive field xuất hiện trong source schema | Unknown field rejected |
| **PAC-015** | Customer support case unrelated tenant | Deny |
| **PAC-016** | Processor read-only yêu cầu bulk export | Deny qua export policy |
| **PAC-017** | Data class unknown, purpose active | Fail closed/review |
| **PAC-018** | User self-downgrades label to PUBLIC | Trusted classification wins |
| **PAC-019** | Active security incident deny, contract active | Deny precedence |
| **PAC-020** | Authorization approved v2, execution with v3 schema | Revalidate scope/version |

### 35.2. Human support, JIT, privileged accounts

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PAC-021** | Human support SSO/MFA đúng | Authenticated identity, no unnecessary data |
| **PAC-022** | Support shared account cố truy cập | Block or flagged policy exception |
| **PAC-023** | Vendor leaver vẫn giữ group membership | Access revoked |
| **PAC-024** | Support engineer không có ticket case | Deny |
| **PAC-025** | Ticket A approved nhưng truy cập Ticket B | Deny |
| **PAC-026** | Support JIT expired | Deny session renewal |
| **PAC-027** | Ticket đóng sớm khi session đang active | Revoke according to case policy |
| **PAC-028** | Support attempts full impersonation | Role/action/case restriction |
| **PAC-029** | Audit support action chỉ ghi user giả danh | Test fail, real actor required |
| **PAC-030** | Support session với download disabled | No arbitrary file export |
| **PAC-031** | Screen share hiển thị unrelated personal data | Redaction/isolation finding |
| **PAC-032** | Customer lockbox approval thiếu | Deny nếu service/policy yêu cầu |
| **PAC-033** | Break-glass không có case/reason | Deny or emergency review |
| **PAC-034** | Break-glass expired nhưng quyền còn | Revoke/alert |
| **PAC-035** | Privileged role tự cấp KMS decrypt | SoD control deny/finding |
| **PAC-036** | Backup writer phục hồi vào personal account | Deny |
| **PAC-037** | Database role BYPASSRLS dùng cho support | Flag/prohibit effective access |
| **PAC-038** | RLS tenant từ client-settable GUC | Test phát hiện spoof |
| **PAC-039** | Support view owner bypass RLS | Test actual runtime behavior |
| **PAC-040** | Permission review thấy unused vendor admin | Revoke/owner decision |

### 35.3. Data transfer, SaaS, AI, backups và subprocessors

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PAC-041** | Carrier chỉ nhận approved delivery DTO | No payment/notes in actual payload |
| **PAC-042** | Processor cần KPI nhưng lấy full CRM | Reject/source aggregation |
| **PAC-043** | SaaS AI prompt chứa raw customer history | Deny/minimize before endpoint |
| **PAC-044** | RAG vector store có subject-linkable metadata | Classify/access/retention review |
| **PAC-045** | AI agent query arbitrary production SQL | Tool scope denial |
| **PAC-046** | Support SaaS log raw Authorization | Safe telemetry policy catches |
| **PAC-047** | APM metrics label chứa customer email | Reject/sanitize |
| **PAC-048** | DLP alert đính raw secret vào ticket | Metadata-only finding |
| **PAC-049** | Carrier webhook không có valid signature | Reject |
| **PAC-050** | Callback event ID lặp lại | Idempotent processing |
| **PAC-051** | Callback for unassigned shipment | Deny |
| **PAC-052** | Callback payload chứa unknown sensitive field | Reject/version review |
| **PAC-053** | Callback URL do client đổi sang untrusted endpoint | Deny/allowlist |
| **PAC-054** | CDC bootstrap sends full Customers to BI processor | Block/restrict |
| **PAC-055** | DLQ retains raw personal payload beyond policy | Retention finding |
| **PAC-056** | File export bucket public-read | Deny publish/access |
| **PAC-057** | Signed URL printed to logs | Safe logging failure |
| **PAC-058** | Signed URL expires, object remains | Separate lifecycle evidence |
| **PAC-059** | External recipient downloads and forwards file | Recipient risk/monitoring, no false revoke |
| **PAC-060** | Object exported to unapproved region | Deny/location review |
| **PAC-061** | Primary SaaS at A, support at B | Remote processing review |
| **PAC-062** | Vendor adds subprocessor without review | Pending/restrict flow |
| **PAC-063** | Subprocessor purpose changes to training | New approval required |
| **PAC-064** | Vendor moves backups to different region | Change trigger |
| **PAC-065** | Vendor says no training, config unknown | UNVERIFIED pending provider review |
| **PAC-066** | Encrypted backup B with broad decrypt grants | IAM/KMS risk finding |
| **PAC-067** | Restore old snapshot with deleted test record | Ledger reconciliation before serving |
| **PAC-068** | Model output contains linked subject info | Output classification/restriction |
| **PAC-069** | SaaS connector has access to raw unneeded table | Least privilege finding |
| **PAC-070** | Same provider handles unrelated business purpose | Separate scope/role review |

### 35.4. Lifecycle, drift, revocation, evidence và incidents

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PAC-071** | Contract termination nhưng service token active | Revoke and negative test |
| **PAC-072** | Human SSO role removed nhưng local vendor account exists | Identify/revoke all paths |
| **PAC-073** | Cross-account IAM trust wildcard | IAM finding/deny |
| **PAC-074** | KMS grant remains after offboarding | Remediate |
| **PAC-075** | Old signed export link still usable | Revoke/expire |
| **PAC-076** | Source deletion not reflected in vendor cache | Downstream workflow pending |
| **PAC-077** | Vendor ACK deletion but no execution evidence | Not VERIFIED |
| **PAC-078** | Vendor archive immutable/hold case | Approved retention exception/restore controls |
| **PAC-079** | Test offboarding with no inventory of CSV copies | Report incomplete |
| **PAC-080** | Vendor has untracked subprocessor backup | Gap + owner |
| **PAC-081** | New schema field extends access automatically | Drift control fails/review |
| **PAC-082** | New API scope appears in OAuth app | Grant review/alert |
| **PAC-083** | New vendor employee receives global admin | Human access re-certification |
| **PAC-084** | Emergency access not reviewed after incident | Post-review finding |
| **PAC-085** | Data owner changes, access approvals orphaned | Ownership/recertification |
| **PAC-086** | Processor changes legal entity via acquisition | Role/contract/change review |
| **PAC-087** | New region added during failover | Location policy check |
| **PAC-088** | Restore DR old snapshot with old user roles | Reconcile permissions before serving |
| **PAC-089** | Permission allow event but destination file missing | Outcome pending not success |
| **PAC-090** | Success response but file contains unauthorized columns | Schema/privacy release failure |
| **PAC-091** | Repeated API calls bypass per-request row limit | Purpose-level controls/alert |
| **PAC-092** | One provider internal access path not observable | Explicit UNVERIFIED |
| **PAC-093** | No DLP alerts, hidden log copy exists | Monitoring gap found |
| **PAC-094** | Deleted subject in archived export | Lifecycle/recipient remediation |
| **PAC-095** | Token compromised in support ticket | Rotate/revoke/incident |
| **PAC-096** | Test data accidentally sent to production carrier | Egress/sandbox protection failure |
| **PAC-097** | Processor role can self-approve future grants | SoD governance failure |
| **PAC-098** | Recertification attested but effective IAM broader | Reconcile actual grants |
| **PAC-099** | Access path test passes for one tenant only | Report scope limited |
| **PAC-100** | Report claims all vendor data deleted despite unknown copies | Reject unsupported closure |

### 35.5. Given–When–Then: wrong-tenant carrier access

```text
Given:
  Synthetic Tenant A has SHIP-TEST-A-001.
  Synthetic Tenant B has SHIP-TEST-B-001.
  Carrier Processor A is assigned only SHIP-TEST-A-001.
  Authenticated workload identity belongs to Processor A.
When:
  Processor A requests shipment B by changing a URL/JSON field.
Then:
  Source policy denies before reading or serializing B contact.
  No B fields appear in API response, cache, logs or downstream file.
  Audit stores processor ref, decision, case/job and policy version.
  Actual DB/role and object-level authorization paths are checked.
```

### 35.6. Given–When–Then: support session expiry

```text
Given:
  Support Engineer S has SSO/MFA and approved Case C.
  A JIT read-only session is authorized for a bounded interval.
When:
  Case C closes or the JIT lease expires.
Then:
  New access and session renewal are denied.
  No automatic global support role remains.
  Any downloaded screenshot/file is tracked separately.
  Audit links real Engineer S with Case C and action outcome.
```

### 35.7. Given–When–Then: subprocessor change

```text
Given:
  Processor B has an approved support-case purpose and location.
  Subprocessor C is registered for metadata-only error monitoring.
When:
  Processor B proposes sending raw support text to new AI vendor D.
Then:
  The new purpose/recipient/data class/location triggers review.
  Raw data is not sent before the authorized release decision.
  Source projection and processor/subprocessor contracts are checked.
  Lack of provider evidence remains REVIEW_REQUIRED or UNVERIFIED.
```

### 35.8. Given–When–Then: processor offboarding

```text
Given:
  Vendor integration uses OAuth, a human support account,
  a cloud role, KMS grants and stored export files.
When:
  The agreement terminates.
Then:
  New API calls, support sessions, cloud copy and decrypt
  requests are denied using synthetic identities/resources.
  Existing files, logs, backups and subprocessors are inventoried.
  Deletion status is tracked per target with evidence.
  No report claims global erasure when vendors are unverified.
```

### 35.9. Given–When–Then: DR restore

```text
Given:
  Approved vendor DR vault has synthetic snapshot at T0.
  A synthetic subject deletion and role revoke occur at T1.
  Approved restore case starts at T2.
When:
  Vendor restores into an isolated recovery environment.
Then:
  Scoped identity and KMS grants are validated.
  Trusted deletion and access ledgers are applied.
  Old subject data and revoked credentials are not served.
  Temp copies/grants are cleaned according to policy.
  Evidence names the exact tested backup/region/version.
```

### 35.10. Kiểm chứng nhiều lớp

| Đường | Test chính | Hạn chế |
|---|---|---|
| Application API | Auth, tenant/purpose/field projection | Cloud backups có thể bypass |
| IAM/OAuth | Effective processor credentials | Data đã downloaded |
| Database/RLS | Query/row policies | Snapshots/owner/bypass roles |
| Support portal | JIT/case/real actor | Vendor internal admin APIs |
| KMS | Key grants/decrypt usage | Authorized plaintext copies |
| Object storage | ACL, destination, TTL | Vendor onward storage |
| SaaS product | Tenant settings, support restrictions | Internal subprocessor visibility |
| AI/analytics | Prompt/context/tool schema | Model vendor logs/artifacts |
| SIEM/DLP | Observed access/transfer patterns | Uninstrumented paths/false negatives |
| Retention/DR | Restore/deletion reconciliation | External downloaded backups |
| Legal/contract | Roles/instructions/recipient conditions | Technical enforcement alone |

Các test pass phải ghi **identity, system version, location, scope, fixture và date**. Không tự mở rộng từ một path pass sang toàn bộ hệ sinh thái vendor.

## 36. Bài thực hành: thiết kế Processor access cho ba nhà cung cấp

**Bối cảnh:** Một ứng dụng Spring Boot đa tenant có PostgreSQL, order/shipment/customer data, object storage, backup/DR, support SaaS, carrier vendor, analytics SaaS và AI support tool. Module yêu cầu bảo vệ dữ liệu theo labels/purpose và hạn bản sao ở vendor. Các tên và values trong bài là **synthetic**.

### 36.1. Nhiệm vụ

1. Vẽ data map cho controller, carrier, support SaaS, analytics processor, backup và AI.
2. Phân biệt role processor và các recipient khác theo **từng hoạt động**, không gán role pháp lý mặc định.
3. Xác định business purposes và data classes cho từng service.
4. Liệt kê tất cả human/machine access paths: OAuth, support SSO, API, backup, KMS, logs.
5. Lập access matrix actor×action×asset×tenant×purpose×recipient.
6. Thiết kế delivery DTO chỉ có fields cần cho shipment assigned.
7. Giải thích vì sao không gửi full `OrderEntity` tới carrier.
8. Thiết kế processor identity verification/registration và active agreement checks.
9. Viết pseudocode Spring Boot authorize before data extraction.
10. Bảo vệ endpoint trước IDOR/BOLA và client-controlled tenant/processor refs.
11. Thiết kế valid callback identity signature/idempotency/replay checks.
12. Thiết kế support JIT workflow có case, step-up MFA và audit real actor.
13. Hạn support impersonation, masking và file download rights.
14. Phân tích effective IAM/KMS role chaining cho backup/restore.
15. Xác định điều kiện cloud snapshot copy ngoài vùng được duyệt.
16. Lập register subprocessors theo purpose/classification/location/retention.
17. Đánh giá change mới: support SaaS thêm AI summarization.
18. Thiết kế safe logs/APM không ghi raw phone, tokens, signed URLs.
19. Thiết kế audit event phân biệt decision/actual read/recipient ack/delete.
20. Thiết kế data export/manifest và access control cho signed object links.
21. Đánh giá vendor backup, cache, immutable archives và deletion handling.
22. Thiết kế source correction/subject deletion tới vendor copies.
23. Lập offboarding plan cho OAuth, SSO, KMS, service tokens, files và subprocessors.
24. Thiết kế access recertification với effective grant diff.
25. Chọn ít nhất 30 synthetic tests từ PAC-001..100.
26. Viết incident response cho compromised vendor API token.
27. Phân tích remote vendor support access khi location khác.
28. Phân tích test data minimization (không dùng production PII trong negative tests).
29. Xác định gap provider internal logs/backup access và owner xử lý.
30. Đề xuất cách giảm raw copies trước khi tăng DLP.

### 36.2. Access matrix mẫu cho bài tập

| Identity/role | Được phép minh họa | Phải bị từ chối |
|---|---|---|
| `carrier_A_workload` | Assigned shipment delivery fields | All customers, shipment B, payment details |
| `support_engineer_case_C` | Scoped case redacted view trong JIT | Full impersonation, raw DB dump |
| `analytics_vendor_workload` | Reviewed weekly KPI | Raw phone, exact address, support notes |
| `backup_writer` | Encrypted copy tới approved vault | Arbitrary decrypt/download/external account |
| `restore_operator_case_R` | Isolated restore approved snapshot | Public DB creation, unapproved users |
| `security_auditor` | Metadata/event evidence | Raw customer fields by default |
| `ai_support_tool` | Approved case context | Arbitrary SQL and full CRM export |

### 36.3. YAML request mẫu

```yaml
exercise_ref: PROCESSOR_ACCESS_LAB_V2
processor_ref: carrier_A_workload
tenant_scope_ref: TENANT-TEST-A
object_scope_ref: SHIP-TEST-A-001
purpose_ref: P-DELIVERY-FULFILLMENT
action: RECEIVE_DELIVERY_JOB
data_product_ref: assigned_shipment_delivery_v2
destination_ref: approved_carrier_A_endpoint
session_or_token_ref: test_scoped_workload_identity
decision_expected: ALLOW_APPROVED_SCOPE
fields_expected:
  - shipment_ref
  - recipient_name
  - delivery_phone
  - delivery_address
  - delivery_window
fields_forbidden:
  - payment_details
  - support_private_notes
  - raw_credentials
status: illustrative_only
```

Không đem YAML này dùng như bằng chứng IAM enforcement. Test cần gọi actual policy checks với synthetic identities và verify observed behavior.

### 36.4. Test request không hợp lệ

```json
{
  "shipmentRef": "SHIP-TEST-B-001",
  "purposeRef": "P-DELIVERY-FULFILLMENT",
  "idempotencyRef": "IDEMPOTENCY-TEST-021",
  "tenantRef": "TENANT-TEST-B",
  "processorRef": "carrier_A_workload",
  "includeAllFields": true
}
```

Với actor xác thực là Carrier A và chưa assigned shipment B, server phải **deny**. Các fields `tenantRef`/`processorRef`/`includeAllFields` do caller thêm không được tin; API schema có thể reject unknown fields. Không đọc/serialize B record trước authorization.

### 36.5. Bài tập support access

Cho support engineer `SUPPORT-TEST-S` ticket `CASE-TEST-001` trong 15 phút, cần xem error code và sanitized event metadata. Viết:
- Actor identity/SSO/MFA assumptions.
- Case approval and expiry.
- Allowed API actions.
- Masking and export/clipboard policy.
- Real actor + delegated subject audit.
- Revocation khi ticket đóng.
- Cleanup support artifacts.
- Negative tests khi engineer thử mở `CASE-TEST-002`.

Không thiết kế support để có admin database toàn tenant chỉ vì “trong 15 phút”.

### 36.6. Bài tập backup/restore

Một vendor có snapshot encrypted A tại T0; subject record bị xóa T1; DR restore ở B T2:
- Xác định ai có backup write/restore/decrypt rights.
- Kiểm tra destination/account/region.
- Restore isolated.
- Replay deletion/correction/role ledger.
- Test unauthorized access deny.
- Cleanup temp copies/grants.
- Report exactly which targets verified.

### 36.7. Rubric đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Role/context | Không lẫn vai trò pháp lý với quyền kỹ thuật |
| Data minimization | Data product/fields/rows được giới hạn theo purpose |
| Identity | Processor, human support và service credentials tách riêng |
| Object/tenant scope | Source checks chống BOLA/IDOR |
| Support access | JIT/case/time/audit và không full admin mặc định |
| Backup/KMS | Effective privilege chain và DR reconciliation |
| Vendor chain | Subprocessor/location/purpose/change được review |
| Lifecycle | Access revoke khác deletion của existing copies |
| Verification | Synthetic allow/deny tests và status evidence rõ |
| Honesty | Không tuyên compliance/erasure ngoài phạm vi có bằng chứng |

### 36.8. Mẫu kết quả bài thực hành

```text
Lab: Processor access — carrier and support SaaS

Verified in sandbox:
  Carrier A can retrieve only assigned test shipment.
  Carrier A cannot read shipment of Tenant B.
  Payment/support fields absent from approved delivery DTO.
  Unknown request fields cannot broaden scope.
  Expired support JIT session is denied.
  Webhook replay does not duplicate business transition.
  Test bearer sentinel absent from captured logs.
  Backup snapshot cannot be shared to unapproved account.

Pending:
  Vendor internal support/backup permissions beyond visible APIs.
  Historical exported files and downloaded support attachments.
  Subprocessor change review and actual processing locations.
  Long-horizon restore/deletion verification.

Limitations:
  Evidence applies only to named identities/versions/test systems.
  Does not prove all vendor copies are deleted.
  Does not replace legal/contractual role and transfer assessment.
```

## 37. Những sai lầm thường gặp với Processor access

| Sai lầm | Vì sao chưa đúng | Hướng cải thiện |
|---|---|---|
| “Mọi vendor đều là processor như nhau.” | Vai trò thay đổi theo từng hoạt động và luật/hợp đồng | Đánh giá role per processing activity |
| “Có DPA là đã chặn truy cập quá mức.” | Contract không tự giới hạn IAM/API | Effective technical grants + tests |
| “NDA nghĩa không ai có thể xem dữ liệu.” | Confidentiality obligation khác capability | Field/row/JIT/access review |
| “Có chứng nhận bảo mật nên không cần test.” | Certification scope không thay product config | Contract + evidence + negatives |
| “Read-only role an toàn trước exfil.” | Read có thể stream, screenshot, download | Purpose/case/export controls |
| “Processor nhận toàn `OrderEntity` cho tiện.” | Overcollection, schema drift | Approved DTO/projection at source |
| “Mask PII trong browser là đủ.” | Raw JSON đã tới browser | Mask at trusted backend boundary |
| “Đổi tên field thành `public` thì có thể share.” | Classification không dựa client tag | Trusted label/owner review |
| “Một API scope `orders:read` đủ kiểm soát tenant.” | Scope thường không phân từng object | Tenant/assignment authorization |
| “Token có chữ ký nghĩa được phép làm mọi action.” | Authentication khác authorization | Actor×resource×purpose policy |
| “Tenant ID trong request là đáng tin.” | Caller có thể đổi | Verified tenant from identity |
| “Trong cùng cloud account là cùng boundary.” | IAM/accounts/resources/regions khác | Resource-specific policy |
| “Kết nối TLS nên mọi dữ liệu có thể gửi.” | Transport security khác purpose/location | Recipient and data contract |
| “BYOK nghĩa vendor không bao giờ thấy plaintext.” | Authorized compute/decrypt có thể xử lý plaintext | Evaluate in-use and grants |
| “KMS admin không có SQL SELECT nên an toàn.” | Có thể self-grant/decrypt/restore | Effective privilege chain |
| “Backup writer được quyền restore ở bất cứ đâu.” | Snapshot có full multi-tenant data | DR vault/role/destination controls |
| “RLS luôn áp cho superuser/owner.” | Có bypass semantics | Actual runtime role tests |
| “Chỉ cần cấm COPY TO server file.” | STDOUT/JDBC/psql exports vẫn có | Least privilege and mediation |
| “Support engineer có MFA thì có thể xem mọi case.” | MFA chỉ xác minh identity | JIT/case/object permissions |
| “Support user có thể login-as không audit real actor.” | Accountability mất | Actor/delegation dual identity |
| “Break-glass là bypass vĩnh viễn.” | Emergency scope phải bounded | Time/case/approver/postreview |
| “Shared support account tiện quản lý.” | Không phân biệt actors/offboarding | Named federation identities |
| “Ticket đã đóng nghĩa quyền hết.” | Sessions/tokens có thể còn | Active revocation tests |
| “Đã revoke account thì screenshots tự xóa.” | Support artifacts là copies | Artifact lifecycle/recipient |
| “Không tải file nghĩa không có remote processing.” | Screen/read may be processing | Review actual location/access |
| “Primary data region A = tất cả data ở A.” | Logs/backup/support/subprocessor | Full processing location map |
| “Processor B approved = mọi subprocessor C approved.” | Onward chain needs separate review | Versioned subprocessor register |
| “Vendor thêm AI nhưng không cần review vì vẫn cùng app.” | New purpose/recipients/model | Change-driven approval |
| “LLM được nhắc không tiết lộ PII nên được đọc CRM.” | Raw data already shared with model | Source-side context minimization |
| “Vector embeddings chắc không chứa dữ liệu cá nhân.” | Linkability/inference possible | Derived data classification |
| “DLP không báo = không có exfil.” | False negatives/hidden channels | Layered controls, coverage map |
| “Alert nên đính raw match để dễ điều tra.” | Secondary disclosure | Finding refs/evidence vault |
| “Signed URL chỉ người nhận hợp lệ mới mở được.” | Bearer link có thể forward | TTL/revalidation/no raw logs |
| “Link hết hạn thì vendor copy đã xóa.” | Downloaded copies remain | Copy inventory and deletion |
| “Vendor ACK xóa nghĩa tất cả đã purge.” | Receipt khác execution/evidence | Per-target verification |
| “Disable OAuth app là offboarding hoàn tất.” | SSO/IAM/KMS/backups/tokens còn | Multi-path offboarding |
| “Source DELETE tự xóa cả vendor backup.” | Downstream lifecycle không tự có | Deletion/correction propagation |
| “Hủy KMS key là xóa tất cả plaintext.” | Plaintext files/key replicas có thể còn | Crypto-erasure validation |
| “Backup immutable có thể giữ vô hạn.” | Retention/hold/restore cần review | Governed retention and access |
| “Restore thành công nghĩa data current.” | Old deletions/roles được hồi sinh | Reconcile before serving |
| “Một negative test pass chứng minh no vendor access.” | Untested paths còn | Scoped evidence reporting |
| “Chỉ app logs đủ theo dõi processor.” | IAM/DB/cloud/vendor internal khác | Multi-layer audit |
| “One-time vendor onboarding đủ mãi mãi.” | Scope/roles/regions thay đổi | Event-based recertification |
| “No observed access = no risk.” | Lack of instrumentation không bảo đảm | Coverage and unknown status |
| “Dùng production contact để thử cross-tenant.” | Tạo disclosure mới | Synthetic fixtures |
| “Privacy/legal review chỉ thuộc security engineering.” | Vai trò/căn cứ theo law/contract | Cross-functional approval |
| “Một role có thể tự request, approve và grant.” | SoD/risk concentration | Independent owner/approval |
| “Hợp đồng hết hạn nhưng token còn dùng được là bình thường.” | Active privilege ngoài purpose | Revoke/deny automation |
| “Vì vendor lớn nên không cần exit plan.” | Historical copies/keys vẫn có | Offboarding before onboarding |
| “Đặt tên `VERIFIED` cho status là đã có evidence.” | Tên trạng thái không tạo chứng cứ | Tests, audit and receipts |
| “Dữ liệu INTERNAL được phép gửi mọi processor.” | Purpose/recipient/location khác nhau | Attribute-based release policy |
| “Một vendor có quyền support cũng được dùng data để analytics.” | Purpose drift | Separate data products |
| “Quota 100 req/day bảo đảm không có bulk exfil.” | Nhiều keys/days/actors có thể tích lũy | Role, object and export controls |
| “Provider không cho xem internal logs nghĩa không có support access.” | Visibility gap | Assurances, scoped risk decision |
| “TLS tới một URL nhập tự do là safe.” | Recipient có thể sai | Approved destination identities |
| “Chỉ kiểm tra request authorization lúc enqueue.” | Scope có thể đổi trước execution | Revalidate at use time |
| “Mọi processor admin đều cần DB production access.” | Nhiều case dùng synthetic/diagnostics | Least privilege, JIT and masks |
| “Tiết giảm dữ liệu sẽ làm integration không chạy.” | Data contract có thể đúng theo purpose | Design purpose-specific DTOs |

## 38. Lộ trình triển khai và kiểm soát thay đổi

### 38.1. Giai đoạn 0 — Inventory và baseline

- Liệt kê processor, use cases và roles/recipients.
- Vẽ controller→processor→subprocessor→copy graph.
- Phân loại assets, fields, tenants, regions và retention.
- Inventory human accounts, OAuth/API keys, IAM roles, DB/KMS, support JIT.
- Xác định support/AI/backup/observability data paths.
- Ghi owners và những vị trí **UNKNOWN/UNVERIFIED**.

### 38.2. Giai đoạn 1 — Necessity, roles và instructions

- Business purpose statement per processor.
- Role assessment theo từng data processing activity.
- Contract/DPA/subprocessor/location review khi phù hợp.
- Minimum fields/rows/actions và assigned objects.
- Recipient/destination allowlist.
- Access expiry/JIT/time windows.
- Retention/delete/hold and exit conditions.
- Independent owner and approver for privileged paths.

### 38.3. Giai đoạn 2 — Technical enforcement

- Workload identities và SSO/MFA federation.
- Restricted OAuth/API scopes.
- Tenant/subject/object authorization.
- Server-side field projections and schema validation.
- Resource/account/region restrictions.
- IAM/DB/KMS/backup SoD.
- JIT support/case session.
- Secure webhook callbacks and idempotency.
- Safe logs/traces/metrics.
- Access audit và data copy register.

### 38.4. Giai đoạn 3 — Synthetic pilot

- Approved actor/tenant/object positive path.
- Unauthorized tenant/processor/purpose negative paths.
- Expired case/JIT access.
- Invalid callback signature/replay.
- Unknown field/schema drift.
- Object/file export and signed-link checks.
- Cloud IAM/KMS snapshot denial.
- No token/PII in APM sinks.
- Restore/deletion ledger reconciliation.
- Unknown vendor internal paths documented, not “passed”.

### 38.5. Giai đoạn 4 — Controlled rollout

- Start với một data product và processor.
- Đo field/row/minimization đúng contract.
- Publish evidence for selected IAM/roles/config.
- Monitor volume, denied requests, new destinations.
- Periodic recertification và credential rotation.
- Vendor change/subprocessor review.
- Safe rollback without leaving orphaned permissions.
- DLP alert review và incident drills.

### 38.6. Giai đoạn 5 — Operate, reduce và exit

- Re-evaluate necessity theo thời gian.
- Revoke unused scopes và permanent support admin.
- Update roles khi source classification/schema changes.
- Check vendor support location/subprocessor notices.
- Keep backup/key/copy retention consistent.
- Process subject deletion/corrections/hold.
- Test offboarding before contract exit.
- Clean historical excess copies và close evidence gaps.

### 38.7. Definition of Done theo phạm vi

Một processor integration chỉ nên được xem đạt gate trong scope xác định khi:

1. Business purpose, role và instructions được duyệt.
2. Data product/fields/rows/tenant/object permissions tối thiểu.
3. Processor identity, OAuth/SSO/JIT/case grants đã test.
4. DB/IAM/KMS/snapshot/cloud access chain không vượt approved scope.
5. Locations/subprocessors và onward transfers có review/evidence phù hợp.
6. Log/AI/support/download paths đã minimization.
7. Retention/deletion/correction/offboarding có owner.
8. Synthetic positive/negative tests và actual configuration checks pass.
9. Audit phân biệt decision, actual access và downstream outcomes.
10. Unknown vendor internals/copies được nêu rõ với risk treatment.

Không coi gate kỹ thuật này là **kết luận tuân thủ pháp luật toàn diện** hoặc chứng nhận bảo mật cho toàn bộ vendor.

## 39. Checklist kiểm soát Processor access

### 39.1. Inventory, business và legal context

- [ ] Có tên/identity và owner cho từng processor.
- [ ] Đánh giá role theo hoạt động, không gán processor/controller cố định theo thương hiệu.
- [ ] Có purpose statement và documented instruction/approval scope.
- [ ] Data inventory có class/label, rows/fields, tenants, locations.
- [ ] Liệt kê human, service, support, backup, cloud và API access paths.
- [ ] Có data flow map tới vendor caches/logs/backup/subprocessors.
- [ ] Contract/DPA/instructions/retention/exit review theo khung áp dụng.
- [ ] Privacy/legal chịu trách nhiệm kết luận yêu cầu pháp lý, engineering cung cấp evidence.
- [ ] Mọi new purpose, new data class, region hoặc subprocessor trigger review.
- [ ] Không coi NDA/TLS/certification là enforcement.

### 39.2. Identity và quyền hiệu dụng

- [ ] Mỗi processor/service có identity độc lập, không shared master API key.
- [ ] Human support dùng named identities, SSO/MFA nếu phù hợp.
- [ ] Authentication issuer/audience/expiry/processor binding được validate.
- [ ] OAuth token scopes đi cùng object/tenant/resource authorization.
- [ ] Không tin `tenant_ref`/`processor_ref` do caller tự khai.
- [ ] Không cho processor thay classification/purpose để bypass.
- [ ] Có trusted processor assignment registry cho từng case/shipment.
- [ ] RLS/view/function/DB role effective permissions được test.
- [ ] Không dùng DB owner/superuser/BYPASSRLS cho business vendor access khi không cần.
- [ ] Cloud IAM trust/resource/account/region constraints được xem xét.
- [ ] Snapshot/backup/restorer/key admin quyền tách phù hợp.
- [ ] KMS grants và key material được hạn scope, rotate/revoke an toàn.
- [ ] Read, export, share, decrypt, restore và impersonate được đánh giá riêng.
- [ ] Unknown contract/grant/classification phải deny hoặc review.
- [ ] Decision được revalidate khi thực thi async job/signed download.
- [ ] Không để role tự request, tự approve và tự cấp mọi đặc quyền nhạy cảm.

### 39.3. Source minimization và data contracts

- [ ] Processor nhận đúng data product được duyệt.
- [ ] Có explicit allowed fields; không serialize full entity nếu không cần.
- [ ] Source row/object/tenant checks chạy trước query/serialization.
- [ ] Không auto gửi field mới mà chưa review.
- [ ] Sensitive notes/payment/credential ngoài purpose bị loại tại nguồn.
- [ ] Pseudonymous/aggregate outputs được classification theo linkability.
- [ ] Small-cell/differencing được xét với statistical report.
- [ ] Vendor bulk export/API pagination không bypass purpose.
- [ ] Webhook signature, replay window và idempotency được kiểm tra.
- [ ] Callback đúng processor/assigned object/business state.
- [ ] Client-provided destination URL không tự được tin.
- [ ] Files/manifests/metadata không chứa raw PII/secrets.
- [ ] CSV/Parquet/spreadsheet format được review nếu phát hành.
- [ ] Signed URL hạn scope/thời gian, không log raw bearer link.

### 39.4. Support, SaaS, AI và subprocessors

- [ ] Support access có case/owner/JIT/expiry.
- [ ] Real support actor và delegated subject được audit.
- [ ] Support impersonation/clipboard/download được hạn quyền theo nhu cầu.
- [ ] Screenshots/tickets không chứa unrelated raw records.
- [ ] Vendor support locations và remote access được review.
- [ ] SaaS primary/backup/logs/telemetry locations được phân biệt.
- [ ] Subprocessor register có purposes/data classes/locations.
- [ ] New subprocessor/onward transfer có change review.
- [ ] AI prompt/context được giảm dữ liệu trước model endpoint.
- [ ] AI tools không có arbitrary production SQL/full CRM rights.
- [ ] Model outputs, embeddings, vector stores có classification/retention.
- [ ] AI product improvement/training terms được review theo service scope.
- [ ] External testing vendor dùng synthetic fixtures khi phù hợp.
- [ ] DLP scanners là lớp bổ sung, không được coi là coverage toàn diện.

### 39.5. Audit, lifecycle và incident

- [ ] Audit event có real actor, processor, scope, purpose, action, decision/outcome.
- [ ] Logs/traces/metrics không chứa tokens, raw rows, signed links.
- [ ] Audit store có IAM/retention/region policy riêng.
- [ ] Monitoring kết hợp app, DB, IAM, KMS, storage, vendor evidence.
- [ ] Không có alert không bị coi là chứng cứ không có truy cập.
- [ ] Data copies ở vendor backup/cache/archives được inventory.
- [ ] Source deletion/correction propagation đến downstream được thiết kế.
- [ ] Immutable backup/hold/restore reconciliation được review.
- [ ] Revoke access được phân biệt với xóa downloaded/backup copies.
- [ ] Vendor ACK deletion không tự nghĩa verified purge.
- [ ] Offboarding bao phủ OAuth, SSO, API keys, IAM, KMS, SQL, files, subprocessors.
- [ ] Old processor credentials/access được negative-test sau revoke.
- [ ] Có approved emergency/break-glass runbook và hậu kiểm.
- [ ] Incident response xử lý leak tokens/CSV/support access, không tái phát tán raw evidence.
- [ ] Có periodic recertification và event-driven access drift checks.
- [ ] Evidence states có `CONFIGURED`, `OBSERVED`, `VERIFIED_IN_SCOPE`, `UNVERIFIED`.
- [ ] Test cases dùng synthetic data, không dùng production PII để chứng minh quyền.
- [ ] Không tuyên bố đã xóa mọi bản sao khi provider/recipient không thể xác minh.

## 40. Tổng kết: Processor access là quyền có điều kiện và nghĩa vụ có vòng đời

Hãy đánh giá mọi quyền processor qua sáu câu hỏi:

1. **Who:** Processor, subprocessor, human support, workload và privileged operator nào thực sự có quyền? Ai chịu trách nhiệm?
2. **Why:** Mục đích/chỉ thị hợp lệ và role theo hoạt động là gì? Quyền có còn cần không?
3. **What:** Data categories/labels, fields/rows, tenants/subjects, API actions, exports, backups và AI context nào cần thiết tối thiểu?
4. **Where:** Dữ liệu ở đâu khi truyền, xử lý, logging, backup, remote support, AI và onward transfer?
5. **How long and how:** Access/JIT/token tồn tại bao lâu, bằng IAM/KMS/encryption/field projection nào? Cách revoke, correction, delete, restore/offboard có kiểm chứng ra sao?
6. **Proof:** Chính sách nào được cấu hình, operation nào quan sát, sink nào xác minh và vendor copy/subprocessor path nào còn unknown?

**Ghi nhớ:** **Processor access không chỉ là cấp tài khoản cho một nhà cung cấp.** Đó là tập hợp **quyền con người và máy, chỉ thị xử lý, data products, tenant/field scope, cloud/key/backup privileges, support sessions, AI/telemetry, subprocessor chains và bản sao downstream**. Một hợp đồng, chứng nhận, role read-only, TLS hay encryption đều **không tự bảo đảm** processor chỉ tiếp cận dữ liệu đúng mục đích. Kiến trúc tốt **giảm dữ liệu trước khi chia sẻ**, xác minh **identity–purpose–tenant–object–action–recipient**, dùng **JIT và SoD** cho quyền cao, duy trì **audit an toàn, recertification, retention/deletion và offboarding**, rồi chứng minh bằng **synthetic positive/negative tests và evidence có phạm vi rõ ràng**. Chỉ công bố kết quả đã xác minh; **không biến quyền đã thu hồi hay vendor ACK thành khẳng định mọi bản sao dữ liệu đã được xóa**.










