# Backup access

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Backup access** là quyền đối với bản sao lưu, snapshot, bản phục hồi, khóa giải mã, metadata, catalog và **control plane** điều phối backup; phân biệt quyền xem **production data** với quyền đọc, sao chép, tải xuống, restore hoặc xóa backup.
- Xây dựng **data inventory và access graph** cho backup DB, object storage, VM, file shares, volume snapshots, SaaS exports, cloud replicas, hệ thống DR, archive và dữ liệu kiểm thử.
- Phân loại backup dựa trên **dữ liệu nhạy cảm nhất và khả năng liên kết/khôi phục** trong nội dung, không hạ nhãn chỉ vì đã nén, mã hóa hoặc chuyển sang môi trường khác.
- Áp dụng **least privilege, role separation, IAM/RBAC/ABAC, workload identity, JIT/PAM, MFA, approvals và break-glass có kiểm soát** với các hành động backup/create/list/describe/read/copy/delete/restore/manage-policy/manage-key.
- Phân tích đường vượt kiểm soát qua **storage permissions, API snapshots, KMS/decrypt, service accounts, signed URLs, cross-account replication, vendor portals, logs, CI/CD, restore environments và quyền quản trị backup**.
- Thiết kế **key separation và encryption** cho backup, quản trị khóa khôi phục, quyền decrypt và các tình huống mất khóa/thu hồi, không coi encryption là vật thay thế authorization.
- Phân biệt **immutability/WORM, versioning, retention locks, snapshot protection và isolation** với việc giới hạn truy cập; hiểu rủi ro ransomware, insider và tài khoản quản trị bị chiếm.
- Thiết kế **restore-only workflow** theo purpose, tenant, thời gian, approval, isolated recovery và **reconciliation của deletion/retention/permissions**, không tạo môi trường chứa dữ liệu production với quyền rộng.
- Đo hiệu quả bằng **evidence-based access review, thử quyền phủ định, restore drills, logs/alerts, copy inventory, key grants và lifecycle/retention**, không dùng kết luận “backup encrypted nên an toàn”.
- Thực hành với **Mermaid, bảng quyền, policy-as-code YAML, IAM JSON giả lập, SQL/Java/Spring Boot ở lớp ứng dụng, risk register, case study, bài tập, ma trận kiểm thử và checklist**.

## 1. Backup access là gì?

**Backup access** là việc xác định, cấp, sử dụng, giám sát và thu hồi **quyền đối với toàn bộ vòng đời bản sao lưu**: tạo/chụp backup, đọc catalog, liệt kê object, tải snapshot, truy cập hoặc giải mã nội dung, sao chép/chuyển vùng, phục hồi, thay đổi retention, xóa backup và điều khiển khóa/agent/job.

Một ví dụ: dịch vụ Order lưu tên, số liên hệ, địa chỉ giao hàng và giao dịch đã được phân quyền theo từng tenant. Một tài khoản có thể bị chặn khi truy vấn trực tiếp dữ liệu tenant khác, nhưng nếu tài khoản đó được phép **download full database snapshot** hoặc restore sang database do nó kiểm soát, nó có thể tiếp cận **tất cả record** mà lớp API đã hạn chế.

Vì vậy, backup không phải “một file kỹ thuật ít rủi ro hơn database”. Nó thường là **tập dữ liệu đầy đủ hơn, tích lũy dài hơn và ít ràng buộc truy vấn ở tầng business**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Backup access là một biện pháp cốt lõi để **phân loại và tối thiểu hóa dữ liệu suốt vòng đời**. Khi thiết kế sao lưu phải tránh nhân bản dữ liệu không cần; khi cấp quyền phải giới hạn những người/dịch vụ có thể xem và phục hồi; khi retention hoặc xóa dữ liệu thay đổi phải xem tác động tới snapshot, restore, staging và các bản sao tiếp theo.

> **Nguyên tắc:** “Có quyền vận hành backup” không đồng nghĩa “có quyền đọc toàn bộ dữ liệu production”, “có thể tạo snapshot” không đồng nghĩa “có thể xuất snapshot cho bên ngoài”, và “có quyền restore” không đồng nghĩa “được dùng dữ liệu phục hồi cho bất kỳ mục đích nào”.

### 1.1. Backup là một tài sản dữ liệu độc lập

Một backup cần được quản trị với các thuộc tính như:

- `backup_ref` và asset/source reference.
- Data categories và classification/label.
- Tenant/subject scope và khoảng thời gian dữ liệu.
- Snapshot/version, creation time, retention policy.
- Location, account/project, storage class, region, copy chain.
- Compression/encryption mode, key ID/version và quyền decrypt.
- Owner, operator, reader, restorer và approver.
- Write/delete/retention lock permissions.
- Những hệ thống đã nhận bản copy hoặc xuất từ backup.
- Restore destination policy, deletion/hold reconciliation.
- Evidence của backup/restore tests và access reviews.

Một file backup được tạo thành công chưa chứng minh nó **có thể phục hồi đúng**, được bảo vệ khỏi truy cập trái phép, có retention phù hợp hay đã được xóa khi hết hạn.

### 1.2. Backup access bao gồm cả control plane và data plane

- **Data plane:** object/chunk, snapshot volume, archive, database dump, bản sao thực tế và payload đã restore.
- **Control plane:** job scheduler, backup policy, vault settings, catalog, service identities, API permissions, cross-account configuration, restore orchestration.
- **Key plane:** KMS/HSM, wrapped keys, key grants, key policies, recovery secrets.
- **Observation plane:** backup job logs, audit, metrics, incident evidence và catalog metadata.

Một attacker có thể **không được đọc raw backup** nhưng vẫn xóa/giảm retention hoặc ngừng job sao lưu. Ngược lại, có thể đọc backup qua quyền decrypt/copy dù không có quyền vào dashboard quản trị backup.

### 1.3. Cần định nghĩa “truy cập” theo hành động

Các quyền không nên gộp một cách mơ hồ:

```text
DISCOVER backup existence
LIST backup inventory
DESCRIBE backup metadata
CREATE new backup
READ backup bytes
COPY/EXPORT backup
DECRYPT backup
RESTORE into controlled target
MANAGE backup policy
MANAGE backup principals
CHANGE retention / lock
DELETE / EXPIRE backup
MANAGE encryption keys
VIEW audit and incident evidence
```

Một số nền tảng dùng tên API khác nhau, và một action có thể tự kéo theo nhiều action phụ. Hệ thống thực phải kiểm tra **quyền hiệu dụng**, không chỉ tên role hiển thị.

## 2. Backup access khác quyền production data thế nào?

### 2.1. Quyền business thường không còn tác dụng ở file dump

Một ứng dụng có thể dùng:

- OAuth scopes và purpose-bound API.
- Row/field-level authorization.
- Tenant isolation.
- Field masking.
- Query filters.
- Data loss prevention cho export.
- Auditing theo business operation.

Nhưng `pg_dump`, snapshot disk hoặc bản restore vật lý có thể chứa **bản gốc của mọi row/field** và các giá trị còn lịch sử. Nếu cấp quyền đọc bản backup, người nhận có thể bỏ qua **application-level** authorization.

Vì thế **backup permissions phải độc lập và thường chặt hơn quyền business**, đồng thời bảo vệ bằng khóa/identity/ràng buộc restore.

### 2.2. So sánh các quyền thường bị nhầm

| Quyền | Ví dụ | Không tự cấp quyền |
|---|---|---|
| `ReadOrderById` | Support đọc đơn thuộc case | Dump toàn DB, đọc đơn tenant khác |
| `CreateBackup` | Service chạy snapshot theo schedule | Download, decrypt, restore sang tài khoản cá nhân |
| `ListBackups` | Dashboard xem status/capacity | Đọc plaintext backup |
| `CopyBackup` | Replicate tới vault DR được duyệt | Export ra tài khoản ngoài organization |
| `RestoreBackup` | Phục hồi vào tài khoản/vùng DR được kiểm soát | Mở raw PII cho mọi developer |
| `DeleteExpiredBackup` | Cleanup theo retention | Giảm retention hoặc xóa snapshots trong thời gian bảo vệ |
| `ManageBackupPolicy` | Chỉnh lịch/RPO/RTO theo change control | Truy cập raw records |
| `ManageKmsKey` | Quản trị key policy/grants | Tự cấp quyền decrypt production data |
| `ReviewBackupAudit` | Kiểm tra ai đã tạo/tải/restore | Xem nội dung khách trong snapshot |

### 2.3. Backup không làm mất data classification

Nếu nguồn chứa payment, shipping contact, support free text, secret hoặc dữ liệu có khả năng liên kết cá nhân thì backup có thể chứa những loại tương tự, thậm chí **nhiều đời dữ liệu hơn**. Compression, encryption, deduplication hoặc file extension không biến backup thành `PUBLIC` hay `INTERNAL`.

Một nguyên tắc thực dụng: label backup tối thiểu dựa trên **mức nhạy cảm cao nhất của những dữ liệu nó có thể chứa**, sau đó review riêng **khả năng truy cập khi giải mã, tenant mix và retention**. Đây là hướng thiết kế tham khảo, không phải taxonomy chung cho mọi tổ chức.

### 2.4. Read access sau restore là rủi ro khác với quyền Restore

Một restore operator có thể không trực tiếp download file backup nhưng chọn restore vào instance mà họ có quyền SQL admin. Khi đó **quyền restore + quyền đọc destination** tạo thành quyền đọc dữ liệu backup.

Policy review phải xét **chuỗi hành động**, không chỉ từng API riêng lẻ.

## 3. Các dạng backup và điểm phát sinh quyền truy cập

| Dạng bản sao | Chứa gì? | Điểm truy cập cần quản trị |
|---|---|---|
| **Logical database dump** | SQL/data export, schema, objects | DB privileges, dump file, storage destination, job credentials |
| **Physical database backup** | Data files, WAL/binlog, snapshots | DB host, backup agent, snapshot service, restore environment |
| **Volume/VM snapshot** | Disk blocks, OS/app files, caches, secrets có thể còn | Snapshot API, image sharing, cloning, mounted volumes |
| **Object storage backup** | Objects, versions, manifests | Bucket/container ACL, object versions, access keys, lifecycle |
| **SaaS export/backup** | CRM/helpdesk/mail/cloud files | SaaS admin role, integration tokens, vendor portal, exports |
| **Kubernetes/PV backup** | Manifests, PVC snapshots, có thể có Secret data | Namespace/RBAC, CSI snapshots, backup CRDs, object store |
| **Workstation backup** | Documents, Downloads, browser/cache, credentials nếu có | Endpoint backup agent, admin console, restore target |
| **File share/NAS backup** | Thư mục, quyền file, bản lịch sử | Backup service identity, NAS ACL, tapes, offline storage |
| **Incremental/differential** | Dữ liệu thay đổi + chain metadata | Quyền trên toàn chain và restore catalog |
| **Log-based recovery** | WAL/binlog/transaction/event archives | Quyền truy cập log, replay points, log encryption |
| **Replica/DR copy** | Bản dữ liệu gần nguồn, có thể cập nhật liên tục | Region/account, replication role, failover roles |
| **Immutable/offline copy** | Bản giữ riêng để phục hồi sau sự cố | Retention lock, media custody, key recovery, access approvals |

### 3.1. Backup không phải lúc nào cũng là một object duy nhất

Incremental backups thường phụ thuộc base backup, manifests và nhiều chunks. Chỉ cần một chunk, snapshot index hoặc key bị mất cũng có thể khiến restore lỗi. Ngược lại, quyền đọc **toàn chain** có thể cung cấp dữ liệu dù user không có quyền trên catalog chính.

### 3.2. Snapshot chia sẻ được cũng là xuất dữ liệu

Một account/project có thể tạo hoặc **share snapshot** cho account khác. Nếu snapshot đã được share, tổ chức có thể không thể thu hồi những bản đã copy vào tài khoản bên nhận. Cần policy theo account, tenant, role, destination và approval; không coi snapshot sharing ít nhạy cảm hơn file export.

### 3.3. Local backup và cloud-managed backup khác nhau

Một job `pg_dump` ra thư mục server, một managed database snapshot, và một SaaS export có **mô hình IAM/key/audit/retention khác nhau**. Hướng dẫn chung này là mô hình để đánh giá, không giả định một sản phẩm hỗ trợ đầy đủ mọi guard hoặc API.

### 3.4. Catalog metadata có thể tiết lộ thông tin

Tên snapshot như `customer-vip-acquisition-2026`, object key chứa email, tên account, tenant, row count hoặc timestamp có thể lộ business-sensitive metadata. Những người chỉ có quyền `LIST/DESCRIBE` vẫn cần least privilege và giới hạn export catalog.

## 4. Inventory và data map cho backup access

Trước khi cấp quyền, lập **bản đồ dữ liệu và quyền**:

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `source_asset_ref` | Nguồn nghiệp vụ có quyền | `orders.shipping_details` |
| `backup_asset_ref` | Snapshot/backup độc lập | `vault-shipping-backup-2026w48` |
| `data_categories` | Loại dữ liệu trong phạm vi | Contact, delivery address |
| `classification_ref` | Mức bảo vệ được duyệt | `RESTRICTED` |
| `tenant_scope` | Một/multiple tenants | `MULTI_TENANT` |
| `backup_format` | Logical, physical, snapshot, export | `DATABASE_SNAPSHOT` |
| `storage_zone` | Account/project/vault/region | `approved-dr-zone` |
| `encryption_ref` | Algorithm/key scope | `shipping-backup-key-v3` |
| `writer_identity_ref` | Workload tạo bản | `backup-writer-prod` |
| `reader_roles` | Role có thể xem bytes/metadata | `restore-operator-approved` |
| `restore_destinations` | Targets được phép | `isolated-recovery-account` |
| `delete_authority_ref` | Ai điều khiển retention/xóa | `backup-policy-controller` |
| `retention_policy_ref` | Thời hạn/trigger theo policy | `shipping-backup-schedule-v2` |
| `copy_chain_refs` | Bản sao vùng khác/vendor/tape | `dr-replica-b` |
| `audit_owner_ref` | Ai review access | `security-backup-review` |
| `restore_reconciliation_ref` | Deletion/permission reconciliation | `deletion-ledger-runbook` |
| `review_state` | Xác minh hay pending | `CAPABILITY_TEST_PENDING` |

Các mã chỉ để học, không lấy từ môi trường production.

### 4.1. Xác định mọi đường vào, không chỉ backup console

Một người có thể truy cập backup qua:

- Backup management console.
- Storage API hoặc object browser.
- VM/disk snapshot clone API.
- Database native backup/restore tools.
- Service account credential từ CI/CD.
- KMS grants hoặc ability to modify key policies.
- Một instance DR đã restore.
- Vendor support portal.
- Một pre-signed URL hoặc share/export.
- File backup cục bộ, laptop admin hoặc portable drive.
- Audit/log/error chứa raw dump path/temporary credentials.

**Đường truy cập gián tiếp** thường là nơi quyền đọc dữ liệu bị đánh giá thiếu.

### 4.2. Data inventory phải có owner và vòng đời

Một backup không có owner, purpose, classification, retention, access policy và test restore nên được xem là **governance gap**. Không tự cấp quyền cho cả nhóm IT chỉ vì asset chưa đăng ký.

### 4.3. Dữ liệu nhiều tenant làm thay đổi tác động

Snapshot toàn cluster có thể chứa mọi tenant. Một quyền restore toàn snapshot có **blast radius lớn hơn** quyền đọc 1 record từ 1 tenant. Nếu cần restore từng tenant, hãy xem chiến lược **segmentation, selective recovery hoặc approved restore filtering** và những giới hạn cụ thể của engine.

## 5. Threat model: ai muốn làm gì với backup?

### 5.1. Mục tiêu an ninh

- **Confidentiality:** không ai ngoài role/purpose được duyệt đọc/giải mã/xuất dữ liệu backup.
- **Integrity:** backup không bị thay thế/đầu độc để restore dữ liệu sai hoặc cài mã độc.
- **Availability:** backup vẫn khôi phục được khi production bị phá hoại hoặc mã hóa tống tiền.
- **Accountability:** biết ai, khi nào, theo policy/approval nào đã thực hiện.
- **Minimization:** tránh giữ, nhân bản hoặc chia sẻ raw data ngoài nhu cầu.
- **Lifecycle:** retention/deletion/restore không làm hồi sinh dữ liệu đã xử lý hợp lệ.

### 5.2. Nhóm đe dọa tham khảo

| Nhóm | Mục tiêu có thể có | Sai sót tạo cơ hội |
|---|---|---|
| Attacker có stolen backup token | Download/đọc snapshot | API keys dài hạn/quyền rộng |
| Ransomware operator | Xóa/mã hóa backup hoặc khóa | Prod admin cũng có quyền delete backups |
| Insider có quyền vận hành | Restore raw data tới môi trường kiểm soát | Restore không hạn destination/approval |
| Dev/test team | Copy backup production để debug | Thiếu synthetic-data policy/segregation |
| Vendor/admin thứ ba | Tải export hoặc retention vượt scope | Portal role rộng, hợp đồng/copy inventory yếu |
| CI/CD compromised | Tạo export snapshot, đọc secrets | Secrets trong build logs, workload role rộng |
| KMS/key admin compromised | Cấp quyền decrypt/disable keys | Không separation of duties/key grants monitoring |
| Operator vô ý | Giảm retention hoặc xóa bản duy nhất | Không change approval/immutability |
| Quản trị DR không cập nhật | Restore snapshot cũ với quyền cũ | Thiếu deletion/authorization reconciliation |
| Người xem audit metadata | Suy ra project/customer/incident | Catalog/log chứa PII và quyền rộng |

### 5.3. Cảnh báo “backup là điểm đọc toàn bộ dữ liệu”

Ở production, một analyst có thể bị giới hạn bởi API chỉ xem 1 đơn. Một snapshot đã restore bằng quyền DB owner có thể bỏ qua tất cả row/field-level checks từ ứng dụng. **Backup reader và restore admin cần security review riêng**, thường còn rủi ro hơn người dùng application.

### 5.4. Attack path quan trọng

```mermaid
flowchart TD
    A[Stolen / broad workload identity] --> B[Backup control plane]
    B --> C{Effective privilege?}
    C -->|Read/copy| D[Backup object / snapshot]
    C -->|Restore| E[Choose recovery destination]
    C -->|Manage key| F[KMS key/grant policy]
    D --> G[Decrypt if key permission exists]
    E --> H[Restored database with plaintext]
    F --> G
    G --> I[Sensitive data access]
    H --> I
    C -->|Delete/change retention| J[Recovery availability loss]
    K[Audit, approvals, guardrails] -.-> B
    L[Separate recovery account + key policy] -.-> E
```

Sơ đồ thể hiện **các đường quyền cần kiểm tra**, không hướng dẫn thực hiện tấn công. Để chặn phải áp controls ở từng boundary, không chỉ cấm download trong GUI.

### 5.5. Không đồng nhất khả năng access với incident đã xảy ra

Một role có khả năng `ReadBackup` là **rủi ro quyền tiềm tàng**, chưa chứng minh ai đã đọc. Cần dùng audit/access tests để phân biệt **permission exposure, suspicious activity, verified data disclosure** và những điều chưa biết.

## 6. Chuẩn hóa các hành động backup thành quyền tối thiểu

### 6.1. Một mô hình hành động rõ ràng

| Action | Chủ thể hợp lệ điển hình | Đặc điểm kiểm soát |
|---|---|---|
| `BACKUP_CREATE` | Workload backup theo schedule | Chỉ source/vault được duyệt |
| `BACKUP_WRITE` | Backup agent | Put/write vào vault, không đồng nghĩa read |
| `BACKUP_LIST` | Monitor/catalog service | Metadata tối thiểu, hạn scope |
| `BACKUP_DESCRIBE` | On-call/SRE | Không trả secret/material nhạy cảm |
| `BACKUP_READ_BYTES` | Restore workflow được duyệt | Approval/JIT, đích cố định nếu có |
| `BACKUP_COPY` | DR replication identity | Destination account/region allowlist |
| `BACKUP_RESTORE` | Recovery operator/service | Isolated destination, policy gate |
| `BACKUP_DELETE_EXPIRED` | Lifecycle service | Chỉ object eligible, không modify locks |
| `BACKUP_RETENTION_MANAGE` | Governance/change authority | Approval/dual control, audit |
| `BACKUP_IMMUTABILITY_MANAGE` | Role tách biệt hạn chế | Không nằm trong routine operator |
| `BACKUP_KEY_DECRYPT` | Restore service đúng context | Key usage bound to restore scope |
| `BACKUP_KEY_ADMIN` | Security/KMS admins | Không tự cấp decrypt/read data nếu thiết kế tách |
| `BACKUP_AUDIT_READ` | Security reviewers | IAM, metadata minimization và retention |
| `BREAK_GLASS_RECOVERY` | Emergency role có điều kiện | Time/case bound + post-review |

Các tên action là **mô hình học tập**, không tương ứng trực tiếp API vendor. Trong thực tế phải mapping đầy đủ **quyền API phụ**, ví dụ tạo restore instance kéo theo quyền tạo network, attach disk, manage identity, create key grants và đọc secret.

### 6.2. Role matrix tham khảo

| Role | Create | List/status | Read bytes | Restore | Delete | Retention/lock | Manage key |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Backup writer service | ✓ | Giới hạn | — | — | — | — | Chỉ encrypt nếu cần |
| Backup monitor | — | ✓ | — | — | — | — | — |
| Routine SRE/on-call | — | ✓ | — | Yêu cầu approval | — | — | — |
| Approved restore service | — | Theo job | Theo scope | ✓ vào isolated zone | — | — | Decrypt theo context |
| Retention cleanup service | — | Theo target | — | — | Eligible only | — | — |
| Backup policy admin | Cấu hình | ✓ | — | — | — | Theo change policy | — |
| KMS key admin | — | Key metadata | — | — | — | — | ✓ nhưng không auto decrypt |
| Security auditor | — | ✓ audit | — | — | — | — | — |
| Emergency recovery operator | Theo case | ✓ | Theo case | Theo case | Giới hạn rất chặt | Không mặc định | Theo phê duyệt |

Dấu ✓ chỉ mô tả **mục tiêu thiết kế**, không chứng minh RBAC vendor có thể thực hiện từng ô độc lập. Nếu sản phẩm gộp quyền, cần biện pháp bù trừ như isolate accounts, custom workflow hoặc approval.

### 6.3. “Can restore” có thể là “can read”

Nếu người dùng được tạo VM/DB từ snapshot, được đổi admin password hoặc gán chính họ quyền vào instance, thì Restore có thể **tương đương quyền đọc**. Khi security review, xét **permission composition** và khả năng tiếp cận bản rõ ở destination.

### 6.4. Xóa backup phải là quyền riêng

Không cấp backup writer quyền xóa historical backups theo mặc định. Nếu writer bị chiếm, attacker không nên dễ xóa các restore points còn cần. Bảo vệ retention/immutability bằng **tách identity và cấp quyền theo điều kiện**, đồng thời có recovery runbook cho lỗi hợp lệ.

### 6.5. Không cho service account dùng shared admin token

Mỗi backup job/service cần workload identity riêng, scope tối thiểu, vòng đời và logging. Shared long-lived keys dễ bị lấy từ script, CI logs, configuration hoặc laptop.

## 7. IAM, RBAC, ABAC và context-aware access

### 7.1. RBAC chỉ là điểm khởi đầu

RBAC định nghĩa quyền theo role, nhưng hai backup có thể rất khác nhau về sensitivity, tenant, region, purpose và retention.

Ví dụ cùng role `RestoreOperator`:

- Được phép restore **synthetic test snapshot** không cần production approval.
- Chỉ được restore **restricted production backup** theo case đã duyệt, vào isolated recovery zone, thời gian giới hạn.
- Không được share snapshot sang external account.
- Không được tự thay đổi retention locks và key grants.

### 7.2. ABAC bổ sung ràng buộc

Có thể xem xét thuộc tính:

- Actor/role và trạng thái workforce.
- Workload identity, mTLS/service attestation nếu phù hợp.
- Data label/sensitivity.
- Source asset, tenant, classification.
- Approved backup vault/account/region.
- Action requested.
- Approved purpose/case/change reference.
- Destination account, network, environment.
- Device health/managed posture cho human operators.
- Time/JIT privilege lease.
- KMS encryption context và key scope.
- Retention/hold/immutability state.

**Các thuộc tính có quyền quyết định phải được lấy từ nguồn đáng tin**, không tin user nhập `purpose=DR_APPROVED` hoặc `destination=INTERNAL` mà không xác minh.

### 7.3. Policy resolution không được bỏ qua lớp thứ hai

Một provider có thể có identity policy, resource-based policy, organization-level guardrails, key policy, session policy và service control. Một Allow ở layer này không đảm bảo Deny ở layer khác được vượt qua hoặc ngược lại; **hiệu quả phụ thuộc semantics của hệ thực**.

Tài liệu policy cần ghi **effective permissions after all layers**. Không tự lấy mẫu `Deny precedence` chung rồi khẳng định áp như nhau cho mọi backup SaaS.

### 7.4. Tenant boundary phải có trên bản restore

Một snapshot multi-tenant có thể chứa tenant A và B. Việc user được làm hỗ trợ cho A không tự cho quyền restore cả snapshot và đọc tenant B. Cân nhắc selective restore vào zone riêng với filtering, hoặc restore bởi service có quyền hạn chế rồi chỉ xuất **projection đã được phê duyệt**, không trao full DB owner cho team A.

### 7.5. Policy drift và access review

Quyền có thể rộng dần vì:

- Temporary debugging grant không hết hạn.
- New vendor connector được gắn vào role rộng.
- Project được di chuyển mà resource policy không cập nhật.
- Service account cũ còn active.
- Cross-region copy dùng key grant rộng.
- IAM wildcard `*` thêm vì migration.
- Snapshot share cũ không bị revoke.

Cần policy diff, inventory và **periodic effective-access review**, không chỉ kiểm tra danh sách role name.

## 8. Workload identity, secrets và đặc quyền tạm thời

### 8.1. Workload identity tốt hơn secret dài hạn

Với cloud/workload hiện đại, ưu tiên identity có scope, thời hạn, audience và quyền phù hợp thay vì ghi access key dài hạn trong file config. Nếu buộc dùng secret, lưu trong secret manager, áp rotation, access auditing, không xuất vào log/backup.

Một backup script được chạy qua CI/CD không nên có quyền **mọi production secrets**, `KMS Decrypt` tất cả keys và `Backup Delete` toàn organization.

### 8.2. JIT/PAM cho hoạt động restore

**Just-in-time access (JIT)** và **privileged access management (PAM)** có thể hỗ trợ:

1. Operator mở case/incident có purpose.
2. Xác minh identity/MFA, eligibility và approval.
3. Cấp tạm role giới hạn snapshot/destination/time.
4. Ràng buộc key grants cần thiết cho target.
5. Ghi audit session và actions trong phạm vi phù hợp.
6. Thu hồi privilege lease sau thời hạn.
7. Review kết quả restore và cleanup environment/data copies.

JIT giảm **thời gian quyền tồn tại**, không thay kiểm soát dữ liệu được restore hoặc các bản đã tải.

### 8.3. Quyền cấp grant có thể nguy hiểm hơn quyền decrypt hiện tại

Một KMS administrator tuy không có `Decrypt` trực tiếp nhưng nếu được phép **tự thêm grant/policy** để có `Decrypt`, họ có khả năng tiếp cận dữ liệu. Phải review **delegated privilege escalation**, IAM assume-role chains và quyền sửa policy/permissions.

### 8.4. Service account lifecycle

- Provision với owner và purpose.
- Scope source/vault/region/action.
- Không dùng chung prod/test nếu không có lý do được duyệt.
- Monitor lần dùng cuối, key/grant expiry và rotations.
- Revoke khi workload/vendor offboarding.
- Kiểm tra permission drift.
- Không để service account bị orphan không ai quản lý.

### 8.5. MFA, device posture và human access

Human operations với quyền backup nhạy cảm thường cần bước xác thực mạnh và managed device phù hợp risk. **MFA không giảm quyền quá rộng**: một người xác thực MFA vẫn có thể lạm dụng full restore nếu workflow không hạn scope.

## 9. Segregation of Duties: người tạo, người restore và người quản lý khóa

### 9.1. Các nhiệm vụ cần tách

| Nhiệm vụ | Mục tiêu | Nguy cơ nếu cùng một người có toàn quyền |
|---|---|---|
| Run backup job | Đảm bảo sao lưu hoạt động | Có thể đổi job để export dữ liệu |
| Manage backup policy | Lịch/retention/source/vault | Có thể tắt job hoặc làm giảm recovery coverage |
| Restore data | Phục hồi service theo incident | Có thể restore full data để xem |
| Manage encryption keys | Key policy/rotation/recovery | Có thể cấp decrypt cho chính mình |
| Approve exceptional access | Kiểm chứng purpose/scope | Có thể tự phê duyệt data disclosure |
| Audit access | Giám sát và điều tra | Có thể xóa/ẩn dấu vết nếu cùng quyền admin |
| Delete expired backups | Cleanup theo retention | Có thể xóa restore points còn cần |
| Manage user/IAM | Điều chỉnh quyền | Có thể leo thang vào backup/key plane |

Tách nhiệm vụ cần xét **effective permission chains**: backup admin có quyền sửa IAM/KMS có thể vòng qua role matrix.

### 9.2. Dual control không phải nút xác nhận hình thức

Với hoạt động nhạy cảm như xóa bản immutable protection, restore full production DB sang zone mới, chia sẻ cross-account hoặc phá key, có thể yêu cầu **hai người/nhóm độc lập** review theo chính sách.

Approval phải chứa **scope, purpose, evidence và thời hạn**, không chỉ “OK” không gắn target.

### 9.3. Break-glass cần thiết nhưng có hạn

Khi production bị ransomware hoặc thiên tai, một số quyền có thể được nâng tạm. Nhưng:

- Có identity/case và phương thức xác thực phù hợp.
- Có giám sát độc lập khi khả thi.
- Không cho break-glass mặc định xóa immutable vault.
- Hạn destination/time/key access nếu thực tế.
- Log và review sau sự kiện.
- Thu hồi elevated privileges.
- Kiểm tra dữ liệu đã tạo ra ở restore destination.

Một tài khoản break-glass **được giữ vĩnh viễn không kiểm soát** là một lỗ hổng lớn.

## 10. Data encryption và key separation của backup

### 10.1. Ba trạng thái dữ liệu cần bảo vệ

- **In transit:** truyền từ source đến vault, giữa regions/accounts và tới restore destination.
- **At rest:** snapshot/object/chunks, manifests, local staging, vault, backup media.
- **In use:** lúc backup agent đọc plaintext hoặc restore service giải mã, mount volume, tạo DB mới.

Encryption at rest không làm cho backup trở nên công khai hay miễn khỏi IAM; khi restore, plaintext có thể xuất hiện ở memory/disk/cache/log.

### 10.2. Envelope encryption, DEK và KEK

Mô hình minh họa:

```mermaid
flowchart TD
    A[Source data / backup chunks] --> B[Authenticated encryption using DEK]
    B --> C[(Encrypted backup object)]
    D[Protected DEK] --> B
    E[KMS/HSM-controlled KEK] --> F[Wrap/unwrap DEK]
    D --> F
    F --> G[(Wrapped DEK + key metadata)]
    C --> H[Approved restore workflow]
    G --> H
    H --> I[Decrypt only in isolated recovery]
    J[Backup IAM + KMS IAM + approval] --> H
```

Một hệ thực có thể dùng managed encryption khác, provider-specific APIs hoặc software crypto. Không tự tạo mã hóa tùy biến cho hệ backup khi đã có giải pháp được thẩm định.

### 10.3. Vì sao tách key theo environment, purpose hoặc vault?

Nếu một key chung dùng cho **prod, test, analytics và backup**, quyền decrypt rộng có thể phá vùng cô lập. Cân nhắc:

- Key riêng prod/test.
- Backup key management ở domain quản trị riêng.
- Key grants cho restore purpose/approved destinations.
- Scope khác nhau cho dữ liệu/tenants cực nhạy cảm nếu kiến trúc phù hợp.
- Recovery key procedures và DR accessibility.
- Audit use of Decrypt, CreateGrant, Disable/DeleteKey operations.

Không khẳng định “mỗi record một key” luôn tối ưu; chọn granularity theo threat model, hiệu năng, key limits, retention và selective deletion.

### 10.4. Chỉ có ciphertext không bảo đảm không thể đọc

Một principal có thể đồng thời có:

```text
READ_BACKUP_OBJECT
+ KMS_DECRYPT
+ permission to choose restore destination
= possible access to sensitive plaintext
```

Cần phân tích chuỗi quyền và service grants. Nếu một restore service có key access, phải giới hạn **ai điều khiển service và đích**, không chỉ giấu key ID.

### 10.5. Không đánh đồng key rotation với key destruction

- **Rotation:** thay key/version mới cho hoạt động tương lai; key cũ có thể còn cần để giải mã backup cũ.
- **Rewrap:** bọc DEK bằng KEK mới; không tự chứng minh DEK cũ đã biến mất.
- **Disable:** giảm khả năng dùng key trong scope; có thể reversible.
- **Destroy:** làm key material không còn theo semantics đã xác minh, có thể gây mất dữ liệu.
- **Revoke grant:** thu quyền gọi, không xóa data/key.

Một lỗi đáng sợ: xóa key của backup trước khi hết retention, khiến DR không thể phục hồi. Một lỗi ngược lại: giữ mọi key mãi, cho attacker decrypt toàn bộ lịch sử dữ liệu ngoài purpose.

### 10.6. Crypto-erasure có giới hạn

Nếu backup được mã hóa riêng và key duy nhất để giải mã bị hủy **với bằng chứng không có key/plaintext copies khác**, cryptographic erasure có thể là một phần của chiến lược xử lý. Nhưng:

- Xóa key reference chưa chắc hủy key material.
- Shared KEK có thể ảnh hưởng dữ liệu còn hợp lệ.
- Plaintext exports/downloads ở bên nhận không bị xóa.
- Backup đã restore thành DB mới có thể dùng key khác.
- Key copies, recovery materials và snapshots của vault cần review.

Không gắn `ERASED` chỉ vì đã disable quyền decrypt mà chưa đánh giá đầy đủ giả định.

## 11. Phân quyền theo từng bước của backup operation

### 11.1. Backup writer: write-only khi kiến trúc cho phép

Một service chỉ cần tạo backup định kỳ có thể cần:

- Quyền đọc dữ liệu nguồn **đủ cho backup**; đây là quyền nhạy cảm ở phía source.
- Quyền ghi vào backup vault hoặc gọi managed backup operation.
- Quyền sử dụng key để encrypt.
- Quyền báo status/health.
- Không mặc định cần read/export/delete snapshots trước đó.

Không phải sản phẩm nào hỗ trợ write-only đầy đủ: backup engine có thể cần list/read metadata để tính incremental chain. Khi đó **ghi rõ quyền phụ cần thiết**, giới hạn theo resource/version và monitor.

### 11.2. Backup operator: quản lý job không phải đọc dữ liệu

Operator có thể cần sửa lịch, kiểm tra thất bại, xem capacity và health. Không vì thế cấp `DownloadBackup` hoặc `KMS Decrypt`. Các job logs nên tránh raw paths/PII để người vận hành được làm việc mà không cần xem nội dung.

### 11.3. Restore operator: quyền theo case và target

Restore workflow nên giới hạn:

- Backup source/version đã được duyệt.
- Destination network/account/tenant và classification.
- KMS grants cần cho job.
- Time/case/actor identity.
- Quyền sau restore: ai được kết nối DB?
- Cleanup/retention của restored copy.
- Reconciliation của deletion/retention/permission states.

### 11.4. Backup deleter: chỉ xóa đủ điều kiện

Lifecycle service chỉ nên xóa backup đủ điều kiện theo retention policy và không nằm trong valid hold/immutability window. Với hệ có API xóa trực tiếp, tách quyền `DELETE_EXPIRED` khỏi quyền `DELETE_ARBITRARY` bằng workflow hoặc policy guard khi có thể.

### 11.5. Security audit reader: metadata tối thiểu

Security cần xem ai đã copy/download/decrypt/restore/delete, nhưng không mặc định cần full backup bytes. Audit event nên có opaque backup ref, actor role, action, approved case, outcome và key usage reference; không raw payload.

## 12. Backup architecture và isolation boundary

### 12.1. Mô hình defense-in-depth

```mermaid
flowchart LR
    A[(Production Data)] -->|Scoped backup writer| B[Backup Service]
    B --> C[(Primary Protected Vault)]
    C -->|Approved replication| D[(Isolated DR Vault)]
    C --> E[Backup Catalog Metadata]
    E --> F[Monitoring / Audit]
    D -->|JIT approved restore| G[Isolated Recovery Zone]
    H[Identity + Approval System] --> B
    H --> G
    I[KMS Key Domain] --> C
    I --> D
    I --> G
    G --> J[Deletion / Policy Reconciliation]
    J --> K[Verified Service Promotion]
    F --> L[Security / Data Owner Review]
```

Đây là sơ đồ **trách nhiệm cần có**, không áp đặt một cloud/vendor. Một backup có thể là media ngoại tuyến thay vì cloud vault; trust boundaries cần được xác định tương đương.

### 12.2. Separate accounts/projects/vaults

Tách backup/DR khỏi production có thể giảm khả năng attacker chiếm một prod role và xóa mọi bản. Tuy nhiên:

- Cross-account trust có thể quá rộng.
- Replication identity có thể bị lạm dụng.
- Key policy có thể cho prod admin decrypt DR backup.
- Central identity admin có thể quản lý mọi account.
- Restore destination có thể mở public network.

**Account isolation hữu ích nhưng không tự chứng minh SoD**. Cần effective-access graph.

### 12.3. Network restrictions

Các biện pháp có thể gồm private connectivity/endpoints, firewall/VPC restrictions, egress controls, approved destination classes và session policies, tùy sản phẩm. Không coi “backup nằm private subnet” là đủ nếu user có snapshot API và quyền share/copy sang account khác.

### 12.4. Storage resource policies

Kiểm tra:

- Bucket/container/object ACL hoặc resource policy.
- Snapshot sharing/public access settings.
- Organization guardrails và service roles.
- Versioning, object-lock/immutability.
- Encryption configuration và key grants.
- Cross-region/account replication.
- Signed URLs và temporary access links.
- Root/admin emergency permissions.

Không tự suy storage policy ở source được giữ y hệt khi copy sang region/account khác.

### 12.5. Metadata-plane least privilege

Backup catalog chứa labels, tenants, object refs và thời gian. Một operator chỉ cần capacity/health có thể không cần xem full object names. Dùng dashboard tổng hợp và hạn catalog permissions khi phù hợp.

## 13. Immutability, air gap và chống ransomware

### 13.1. Immutability giải quyết điều gì?

**Immutable backup/WORM** giúp ngăn sửa/xóa bản backup trước thời điểm hợp lệ theo chính sách và cơ chế nền tảng. Đây là một lớp quan trọng để bảo vệ **integrity và availability** trước ransomware hoặc sai sót vận hành.

Nhưng **immutable không có nghĩa confidential**. Một principal có quyền đọc/decrypt vẫn có thể làm lộ data, dù không được xóa backup.

### 13.2. Ba thuộc tính phải test riêng

| Thuộc tính | Câu hỏi | Test hợp lý |
|---|---|---|
| **Cannot delete before expiry** | Ai có thể làm mất restore point? | Negative test xóa/giảm retention bằng role không đủ quyền |
| **Cannot overwrite/tamper** | Nội dung có integrity protection? | Test thay đổi/chỉnh manifest bị từ chối, verify integrity khi restore |
| **Cannot read/export outside policy** | Ai có thể lấy data dù snapshot còn? | Negative test unauthorized read/copy/decrypt/restore |

### 13.3. Versioning không đồng nghĩa immutability

Versioning có thể giúp hồi phục object trước đó, nhưng người có quyền phù hợp vẫn có thể xóa versions hoặc đổi policy. Immutability/retention lock có semantics riêng, có thể có quản trị đặc biệt hoặc ngoại lệ. Phải xác minh **nhà cung cấp/vault/retention mode thực tế**.

### 13.4. “Air-gapped” không nên là nhãn marketing

Một bản offline/isolated giảm kết nối trực tiếp, nhưng quy trình nhập/xuất media, backup agent, key escrow, catalog và operator vẫn tạo trust boundaries. Cần đánh giá:

- Ai có quyền kết nối/nhập/xuất?
- Metadata và key lưu ở đâu?
- Access khi khôi phục khẩn cấp?
- Integrity verification trước restore?
- Access logs và chain of custody?
- Phương án xử lý thiết bị/media thất lạc?

### 13.5. Immutable retention có trade-off với data deletion

Khi backup đang được giữ bất biến theo policy, không phải lúc nào có thể xóa một record trực tiếp. Cần kế hoạch **retention expiry, hạn quyền, restore reconciliation, selective copy management** và review nghĩa vụ áp dụng. Không tự tuyên bố immutable backup được miễn mọi yêu cầu xóa, nhưng cũng không phá bỏ toàn bộ restore points mà không đánh giá.

## 14. Cross-account, cross-region và bên thứ ba

### 14.1. Mỗi lần copy là một quyết định chia sẻ dữ liệu

Replicate sang DR region, backup account hoặc vendor vault tạo **bản sao mới** có:

- Identity và quyền quản trị riêng.
- Data residency/processing location.
- Key policy và recovery authority.
- Retention/immutability mode.
- Snapshot sharing/copy permissions.
- Logs, billing/catalog metadata.
- Restore procedures.
- Deletion and offboarding obligations.

Không coi copy là “nội bộ” chỉ vì tự động hóa; xác minh bên nhận và processor roles theo bối cảnh.

### 14.2. Cross-account role trust

Một trust policy quá rộng cho phép principal ngoài scope assume role có thể mở đường đọc/copy backup. Cần hạn chế **principals, conditions, external identity semantics và session scope**, monitoring khi trust thay đổi.

Không tự dùng wildcard role assumption để sửa lỗi sao lưu khi thiếu permission; đó có thể mở cả dữ liệu backup đa tenant.

### 14.3. Cross-region key usage

Một region có thể dùng key riêng, key replica hoặc re-encrypt khi copy. Restore test cần xác minh **key recovery ở DR** và không trao decrypt cho role rộng hơn. Nếu encryption/metadata ở vùng đích khác, asset classification và audit phải được carry forward.

### 14.4. Vendor backup services

Một backup SaaS có thể yêu cầu integration quyền rộng với database, cloud drive, CRM hoặc object store. Cần hỏi:

- Cần source read scope nào?
- Có thể giảm fields/tenants không?
- Nhà cung cấp lưu ciphertext hay có khả năng decrypt?
- Key custody và subprocessors ra sao?
- Nơi data/copies/reports được lưu?
- Ai trong vendor có quyền support/restore?
- Audit logs, MFA, JIT và deletion/offboarding evidence?
- Thời hạn bản backup và các bản tạm khi support?
- Kiểm soát break-glass/vendor support theo case?

Không giả định vendor có policy tốt chỉ vì có nhãn “encrypted backups”. Kiểm tra hợp đồng và capability thực tế.

### 14.5. Offboarding vendor/DR account

Khi dừng dịch vụ, phải xem backup copies, read grants, shares, keys, temporary export links, incident evidence và logs còn tồn tại. Thu hồi integration token **không tự xóa backups đã chuyển**.

## 15. Backup access và quyền của môi trường restore

### 15.1. Restoring is creating another data asset

Một restore tạo ra một **database, VM, volume hoặc object collection mới**. Nó có thể chứa plaintext và dữ liệu nhạy cảm **từ thời điểm snapshot**, bao gồm record đã xóa hoặc quyền đã thay đổi sau đó.

Vì thế restore là **data creation và data sharing event**, cần purpose, owner, classification, TTL, IAM, keys, network và cleanup riêng.

### 15.2. Restore-only vào vùng cô lập

Một workflow an toàn thường:

1. Lựa chọn backup/version được phê duyệt.
2. Cấp JIT role và decrypt grants đúng case.
3. Restore vào **isolated recovery account/project/network**, không public.
4. Chặn non-approved outbound sharing.
5. Xác minh integrity/schema và đúng source/tenant.
6. Đối chiếu **deletion ledger, corrections, revoked grants, retention và policy changes**.
7. Gỡ/bảo vệ raw fields nếu chỉ cần extract một phần.
8. Xác minh authorized access ở destination.
9. Promote service hoặc xuất projection tối thiểu theo approval.
10. Thu hồi quyền/keys tạm và xóa restored copy theo lifecycle.

### 15.3. Không dùng backup production để tạo dev database rộng rãi

Một developer cần tái hiện lỗi query không tự cần full customer snapshot. Ưu tiên **synthetic fixtures, masked subset được thẩm định hoặc query plans/test scenarios**. Khi thật sự cần production-derived data, phải có purpose, scope, approval, access controls, retention và cleanup.

### 15.4. Rủi ro khôi phục trạng thái quyền cũ

Snapshot cũ có thể chứa:

- Người dùng/role đã bị thu hồi.
- Secret/API key đã rotate.
- Record đã được xóa.
- Permission row/feature flags cũ.
- Session tokens/caches.
- Customer contact đã được sửa.
- Lịch sử đã hết retention ở production hiện tại.

Sau restore phải reconcile **authorization/security configuration**, không chỉ dữ liệu nghiệp vụ.

### 15.5. Không coi “restore test passed” là “security passed”

Một restore test thành công có thể chỉ chứng minh database mount được. Để xác nhận backup access, cần test:

- Operator có thể/không thể read raw data?
- Restore destination bị giới hạn đúng?
- KMS decrypt grant chỉ có ở approved workflow?
- Service account cũ có truy cập được không?
- Deletion ledger/corrections đã được áp?
- Restored copies/logs có TTL và owner?
- Egress/recipient controls hoạt động?

### 15.6. Cross-tenant restore

Một snapshot chứa nhiều tenant thường không thể đơn giản gán cho một tenant để tự restore. Nếu chỉ cần cứu dữ liệu một tenant, tạo **controlled extraction/projection** do service có authority, với test xác nhận không lộ tenant khác. Không giao snapshot nguyên cho tenant support role.

## 16. Restore reconciliation: dữ liệu đã xóa và quyền đã thay đổi

### 16.1. Vấn đề “hồi sinh dữ liệu” qua backup

Một snapshot lúc `T0` có thể chứa địa chỉ của khách. Tại `T1`, dữ liệu đủ điều kiện xóa và bị loại khỏi database đang hoạt động. Nếu ở `T2` restore snapshot `T0` mà không đối chiếu deletion state, địa chỉ có thể xuất hiện trở lại.

Đây là một **rủi ro lifecycle và access**: những người có quyền restore có thể vô tình hoặc cố ý khôi phục dữ liệu không còn được phép phục vụ.

### 16.2. Isolated restore + policy reconciliation

```mermaid
flowchart TD
    A[Approved backup version] --> B[Restore to isolated zone]
    B --> C[Integrity / schema / key validation]
    C --> D[Load trusted deletion and correction records]
    D --> E[Apply deletion tombstones / retention rules]
    E --> F[Reconcile roles, grants, secrets and policies]
    F --> G[Rebuild search, caches and derived views]
    G --> H[Access and data minimization tests]
    H --> I{Approved criteria passed?}
    I -->|No| J[Keep isolated; remediate; document gaps]
    I -->|Yes| K[Promote service/approved projection]
    K --> L[Revoke JIT access; audit; cleanup]
```

### 16.3. Deletion ledger cũng cần được bảo vệ

Một ledger chứa `object_ref`, `deletion_version`, `policy_ref` hoặc hold context. Nó có thể liên kết tới chủ thể; không lưu full phone/address. Hệ thống cần **khả năng khôi phục ledger mới hơn snapshot** và integrity protection. Nếu ledger mất, DR có thể không phân biệt dữ liệu đã xóa hợp lệ với dữ liệu còn được giữ.

### 16.4. Chính sách cần phân biệt retention và hold

Một số record trong snapshot vẫn cần giữ theo nghĩa vụ/hold được duyệt, số khác đã hết mục đích. Khi restore, không áp câu lệnh `DELETE ALL BEFORE T1` theo mốc thời gian đơn giản. Cần review theo **record/field/purpose/tenant và phiên bản quyết định**, không chỉ toàn DB.

### 16.5. Key/secret rotation sau sự cố

Snapshot cũ có thể chứa configuration và credential đã bị thu hồi. Reconciliation cần:

- Không phục hồi secret cũ ra vùng phục vụ công khai.
- Xác minh IAM/service accounts trên restored environment.
- Gắn key/secret hiện hành hoặc rotate theo policy.
- Không lưu plaintext key trong logs của restore.
- Không cho quyền KMS broad để “làm cho restore chạy”.
- Kiểm tra access tới source và destination theo trust boundaries.

### 16.6. Verified read path quan trọng hơn status của restore job

Một job có thể trả `RESTORE_SUCCESS` nhưng dữ liệu không đúng time point, thiếu incremental chunk hoặc mở quyền rộng. Cần xác minh:

- Cơ sở dữ liệu có integrity và đúng dữ liệu hợp lệ?
- Dữ liệu đã xóa/correction có được reconcile?
- Tenant/object authorization có còn đúng?
- Destination network/identity có được review?
- Có bản sao tạm/unmounted volumes cần cleanup?
- Có thể tìm lại object nhạy cảm đã đủ điều kiện xóa không?

### 16.7. Backup retention và deletion không nhất thiết cùng thời điểm

Một bản snapshot cần tồn tại cho recovery có thể còn chứa dữ liệu từng được xóa ở nguồn. Cần phương án retention đã được duyệt, **hạn quyền dùng backup**, restore reconciliation và mô tả trung thực những bản copy còn tồn tại. Không tự khẳng định rằng dữ liệu đã biến mất khỏi mọi snapshot.

## 17. Backup access logging, monitoring và privacy của telemetry

### 17.1. Cần audit những hành động nào?

Audit quan trọng nhất thường là:

- Create, retry, failure và thay đổi backup configuration.
- List/describe backup catalog khi nội dung metadata nhạy cảm.
- Read/export/download/clone/share snapshot.
- Cross-account/cross-region copy và recipient.
- Restore request, approval, target và result.
- KMS decrypt/unwrap/create grant/policy changes.
- Delete/expire snapshot, thay retention/immutability.
- Permission grant/revoke, assume role, service account use.
- Break-glass activation, privilege escalation và approval.
- Failed access attempts, unexpected source/target.
- Changes to audit logging, monitoring hoặc retention settings.

Không phải vendor nào audit được cùng một mức hành động; cần kiểm tra **dịch vụ/lớp nào thực sự phát event và độ trễ**.

### 17.2. Audit event JSON tối thiểu

```json
{
  "event_ref": "AUD-BACKUP-TEST-024",
  "occurred_at": "2026-11-30T09:00:00Z",
  "actor_ref": "recovery-operator-test",
  "actor_type": "HUMAN_JIT_ROLE",
  "session_ref": "JIT-TEST-071",
  "approved_case_ref": "DR-CASE-TEST-005",
  "backup_asset_ref": "shipping-snapshot-test-v42",
  "source_classification_ref": "RESTRICTED",
  "action": "BACKUP_RESTORE",
  "destination_ref": "isolated-recovery-account",
  "key_use_ref": "backup-key-prod-v3",
  "policy_version": 4,
  "decision": "ALLOW",
  "operation_outcome": "RESTORE_JOB_STARTED",
  "reconciliation_status": "PENDING"
}
```

Đây là event **giả lập**. Không lưu raw snapshot path chứa email/tenant bí mật, full cloud credentials, customer records, plaintext DEK hoặc restore commands với token trong audit. `backup_asset_ref` và `actor_ref` vẫn có thể liên kết con người/tổ chức, cần quyền và retention phù hợp.

### 17.3. Tách decision với execution outcome

```text
ACCESS_REQUESTED
POLICY_APPROVED
TEMPORARY_GRANT_ISSUED
BACKUP_OBJECT_READ_ATTEMPTED
BACKUP_BYTES_EXPORTED
RESTORE_STARTED
RESTORE_FAILED
RESTORE_COMPLETED
RECONCILIATION_PENDING
RECONCILIATION_VERIFIED
TEMPORARY_GRANT_REVOKED
RECOVERY_COPY_DELETED
```

Một `RESTORE_STARTED` không có nghĩa DB có thể dùng. Một `ACCESS_APPROVED` không chứng minh operator đã xem data. Một `KMS_DECRYPT` event có thể là workload hợp lệ; cần xem case/actor/context trước khi kết luận incident.

### 17.4. Những alert đáng ưu tiên

| Dấu hiệu | Rủi ro cần điều tra | Kiểm tra ngữ cảnh |
|---|---|---|
| Download backup lớn bất thường | Copy/export ngoài purpose | Identity, case, asset, destination |
| Snapshot share sang account mới | Cross-boundary disclosure | Approved account/recipient, audit |
| Key decrypt ngoài restore window | Key grant misuse | JIT lease, actor, service, key scope |
| Attempt disable/delete backup vault | Ransomware hoặc sai thao tác | Approval, immutability policy, admin role |
| Giảm retention hàng loạt | Mất recovery points | Change ticket, effective diff |
| Backup writer đổi sang target lạ | Data exfil hoặc cấu hình sai | Destination registry, pipeline change |
| Restore vào dev/test project | Production data exposure | Approved isolation, field minimization |
| New IAM wildcard grant | Privilege escalation | Effective access graph |
| Access khi account đã offboard | Orphaned credential | Credential lifecycle |
| Audit collector bị tắt | Mất khả năng phát hiện | Independent logging/alert |
| Backup success rate bất thường | Failure hoặc bị tamper | Integrity/restore tests |
| Rapid snapshot enumeration | Inventory discovery | Role/purpose và catalog access |

Alerts không tự chứng minh hành vi xấu. Có thể do legitimate DR, rotation hoặc deployment mới; cần triage với owner/case và evidence.

### 17.5. Audit store cũng phải nằm trong backup inventory

Backup access logs có thể chứa metadata nhạy cảm. Nếu audit được sao lưu sang SIEM hoặc object storage, lại có **access/retention/copy lifecycle** mới. Không lấy sự cần thiết của audit làm lý do để giữ toàn bộ raw commands, secrets hoặc user activity vô hạn.

### 17.6. Monitoring không thay negative tests

Không có event download hôm nay không chứng minh role không có quyền download. Cần kiểm tra **effective permissions**, mô phỏng denied action và thử restore destination/key restrictions trong môi trường synthetic được phép.

## 18. Retention, deletion, legal hold và backup access

### 18.1. Access không giải quyết toàn bộ retention

Một backup được mã hóa và chỉ 2 người có quyền vẫn có thể giữ **dữ liệu ngoài purpose** quá lâu. Ngược lại, một snapshot cần cho DR có thể có retention hợp lệ nhưng bị lộ vì quyền export rộng.

Cần quản trị **cả access và lifetime**:

- Retention trigger/schedule.
- Minimum protection period và expiry.
- Authorized holds/exception scope.
- Copy count và region.
- Rights to alter retention.
- Cleanup/expiry proof.
- Key lifecycle.
- Restore reconciliation.

### 18.2. Phân biệt backup retention với record-level deletion

Một record có thể đủ điều kiện xóa ở database chính trong khi snapshot lịch sử còn tồn tại. Nếu không thể sửa từng backup an toàn, phải có phương án **retention expiry, hạn quyền, policy về restore, deletion ledger**, và báo cáo giới hạn. Không dùng “đã xóa source” để nói “xóa toàn bộ bản sao”.

### 18.3. Immutable backup và các quyết định xóa

Nếu dữ liệu nằm trong snapshot immutable theo policy, không thể chỉ gọi một API xóa field rồi coi hoàn tất. Cần review nghĩa vụ/phạm vi thực tế và phương án đã duyệt, tránh cả hai thái cực:

- Giữ mọi bản backup vô hạn vì “immutable”.
- Xóa toàn bộ recovery set đang còn nghĩa vụ/nhu cầu hợp lệ vì một record.

### 18.4. Legal hold phải có thẩm quyền

Một cờ `legal_hold=true` do request hoặc backup job tự khai không phải authorization. Hold cần issuer, reason/category, asset scope, effective time, review và release. Quyền tạo/thu hồi hold phải tách khỏi routine backup writers/readers.

### 18.5. Deletion và crypto-erasure phải kiểm tra key scope

Một backup dùng KEK chung có thể chứa 1.000.000 records. Hủy KEK để xóa một record có thể làm mất phục hồi của tất cả. Khi thiết kế selective deletion, cân nhắc **key granularity, backup segment lifecycle, logical filtering và restore reconciliation**, không áp một kỹ thuật cho mọi hệ.

### 18.6. Backup access sau offboarding

Khi nhân viên, vendor hoặc service bị offboard:

- Revoke sessions/roles/keys/grants.
- Review pending restore jobs và signed URLs.
- Kiểm tra snapshots đã copy hoặc tải trước đó.
- Reconcile audit access.
- Đánh giá những bản copy ở endpoint/vault vendor.
- Không tuyên bố revoke key đã xóa file plaintext đã tải.

## 19. Policy-as-code cho Backup access (YAML minh họa)

Một policy cần gắn **asset, actor, action, destination, data classification, purpose, approval, key context và audit**.

```yaml
policy_ref: BACKUP-ACCESS-SHIPPING-001
version: 4
status: example_only

assets:
  source_ref: orders.shipping_details
  backup_vault_ref: approved-shipping-vault
  dr_vault_ref: isolated-shipping-dr-vault
  classification: RESTRICTED
  tenant_scope: MULTI_TENANT
  retention_policy_ref: approved-shipping-backup-retention

identities:
  backup_writer_ref: svc-shipping-backup-writer
  backup_monitor_ref: backup-observability
  restore_service_ref: svc-approved-shipping-recovery
  kms_key_admin_group: security-kms-admins
  business_approver_group: logistics-data-owners
  security_approver_group: security-backup-reviewers

operations:
  writer:
    allow:
      - BACKUP_CREATE
      - BACKUP_WRITE
      - BACKUP_DESCRIBE_OWN_JOBS
    deny:
      - BACKUP_DOWNLOAD
      - BACKUP_SHARE_EXTERNAL
      - BACKUP_DELETE
      - BACKUP_RETENTION_MANAGE
      - KMS_DECRYPT_ARBITRARY
  monitor:
    allow:
      - BACKUP_HEALTH_READ
      - BACKUP_JOB_STATUS_READ
    deny:
      - BACKUP_BYTES_READ
      - BACKUP_RESTORE
      - BACKUP_DELETE
  restore:
    requires:
      - APPROVED_RECOVERY_CASE
      - VERIFIED_RESTORE_OPERATOR
      - JIT_PRIVILEGE
      - APPROVED_DESTINATION
      - ENCRYPTION_KEY_CONTEXT
    allowed_destination_refs:
      - isolated-recovery-account
    requires_post_restore:
      - DELETION_LEDGER_RECONCILIATION
      - ACCESS_POLICY_REVALIDATION
      - RECOVERY_COPY_RETENTION
      - TEMPORARY_GRANT_REVOCATION
  lifecycle_cleanup:
    allow_only:
      - BACKUPS_EXPIRED_UNDER_APPROVED_POLICY
    deny:
      - ACTIVE_IMMUTABLE_RESTORE_POINTS

key_management:
  backup_key_ref: shipping-backup-key-v3
  prohibit_writer_decrypt: true
  prohibit_key_admin_backup_read: true
  restrict_grants_to_restore_workflow: true
  audit_grant_and_decrypt_actions: true

audit:
  record_metadata_only: true
  raw_backup_payload: false
  secret_values: false
  record_effective_actor_and_case: true
  retention_policy_ref: backup-access-audit-retention

failure_handling:
  missing_case: DENY_RESTORE
  unknown_destination: DENY_EXPORT
  unknown_key_context: DENY_DECRYPT_REQUEST
  permission_drift: ALERT_AND_REVIEW
  restore_reconciliation_failed: ISOLATE_DESTINATION
```

**Quan trọng:** YAML trên là **contract học thuật**, không phải định dạng có thể áp trực tiếp vào một cloud/KMS hoặc backup product. Một số công cụ không cho phân quyền granularity như bảng; phải mapping, review effective permissions và test negative paths.

### 19.1. Policy engine cần xác minh nguồn điều kiện

Một record `approved_case_ref` từ client không đủ. Policy service phải xác minh:

- Case tồn tại và đang hiệu lực.
- Actor/role/workload phù hợp.
- Data owner/security approval đúng risk.
- Backup asset/version nằm trong scope.
- Destination identity thực sự là môi trường đã duyệt.
- Key/decrypt grant đúng context.
- Privilege lease chưa hết hạn.
- Không vi phạm retention/hold hoặc location policy.

### 19.2. Kiểm soát thay đổi policy

Cần versioned change requests cho:

- Source asset hoặc backup zone mới.
- Destination account/region.
- KMS key/alias/grants.
- Role/principal.
- Immutability/retention modifications.
- Vendor integration.
- New restore workflow.
- Data classification changes.

Không chỉnh role wildcard ngay trên production để xử lý lỗi restore khi chưa có rollback/approval.

## 20. IAM JSON giả lập và kiểm tra quyền hiệu dụng

### 20.1. Allowlist resource/action, không wildcard

Ví dụ policy **trừu tượng**, sử dụng action names do bài học định nghĩa:

```json
{
  "policy_ref": "BACKUP-WRITER-TEST-V2",
  "effect": "ALLOW",
  "principal_ref": "svc-shipping-backup-writer",
  "actions": [
    "BACKUP_CREATE",
    "BACKUP_WRITE",
    "BACKUP_DESCRIBE_OWN_JOB"
  ],
  "resource_refs": [
    "approved-shipping-vault"
  ],
  "conditions": {
    "source_asset_ref": "orders.shipping_details",
    "environment": "production",
    "destination_approved": true,
    "encryption_key_scope_ref": "shipping-backup-encrypt-only"
  }
}
```

Các action names và conditions **không phải cú pháp IAM của AWS/Azure/GCP**. Khi triển khai, không thể chỉ sao chép rồi giả định enforced. Cần xác minh provider support và actions gián tiếp.

### 20.2. Policy thiếu an toàn cần nhận diện

```json
{
  "effect": "ALLOW",
  "principal_ref": "all-it-users",
  "actions": ["BACKUP_*", "KMS_*"],
  "resource_refs": ["*"]
}
```

Chính sách giả lập này kết hợp read/copy/delete/restore/grants quá rộng và là anti-pattern. Không nhất thiết mọi IAM wildcard đều tương đương, nhưng **cấp mọi quyền cho mọi tài nguyên** thường làm tăng blast radius và phá SoD.

### 20.3. Điều kiện chỉ được dùng nếu đáng tin

`destination_approved=true` do user tự khai không phải enforcement. Trong hệ thực, security decision phải dựa vào **verified destination account/resource identity** và policy evaluation, không dựa một flag truyền trong script.

### 20.4. Deny tests quan trọng ngang allow tests

Ví dụ expected decisions:

```text
writer -> create to approved vault             ALLOW
writer -> download backup bytes                 DENY
writer -> delete protected restore points       DENY
writer -> decrypt backed-up data                DENY
monitor -> read backup job health               ALLOW
monitor -> restore to development account       DENY
restore-JIT -> approved snapshot + isolated DR  ALLOW
restore-JIT -> personal account                 DENY
kms-admin -> self-grant arbitrary decrypt       DENY under reviewed design
offboarded service -> any backup read           DENY
```

**Test kết quả hiệu dụng** qua API/role simulation của nền tảng hoặc sandbox synthetic, không chỉ kiểm tra file JSON.

## 21. Quyền backup trong PostgreSQL, SQL Server và database engines

### 21.1. Không coi quyền DB backup là read-only business access

Một database backup thường cần đọc toàn bộ dữ liệu được bảo vệ, metadata, file hoặc logs. Một principal có quyền sao lưu logic có thể đọc dữ liệu nhiều schema/tenant; một principal làm physical backup có thể tiếp cận các data pages.

Database roles, row-level security và backup tooling có semantics khác nhau theo engine/version. **Không tự suy row/field authorization của ứng dụng áp được cho physical backup file.**

### 21.2. PostgreSQL ví dụ conceptual

Một `pg_dump` có thể tạo logical dump theo quyền kết nối, các bảng được phép truy cập và cấu hình thực tế. Không mặc định một role bị giới hạn ở application API sẽ có thể dump hoặc không thể dump mọi bảng; cần test quyền của database principal trên **chính schema/role/row-security setup**.

Backup creation workflow nên:

- Có workload identity riêng.
- Chỉ cấp những DB privileges kỹ thuật thực sự cần để backup theo recovery target.
- Không gắn superuser/root vào script nếu không được biện minh.
- Bảo vệ connection credentials, TLS và destination file.
- Ghi logs/status, **không stdout toàn bộ dump** vào CI/CD.
- Encrypt/transfer to protected vault.
- Xác minh restore có thể dùng, không cần cho operator đọc plaintext file.

### 21.3. Lưu ý quyền physical backup

Physical backup có thể cần quyền privileged OS/database hoặc API snapshot. Quyền này có thể **vượt ranh giới row-level** nên phải kiểm tra identity/host access và vùng lưu. Một app role không được query tenant B vẫn có thể bị lộ dữ liệu B nếu attacker lấy disk snapshot.

### 21.4. Database-native backup với service account

Một database managed service có thể dùng role riêng cho snapshot và restore. Đánh giá quyền:

- Start backup.
- Read/export snapshot.
- Share/copy snapshot.
- Restore new instance.
- Change instance network/authentication.
- KMS decrypt/grants.
- Delete/modify backups.
- Read database after restore.

Đặc biệt chú ý **restore + create admin account + connect** có thể thành đường đọc plaintext.

### 21.5. Không chứa credentials trong backup artifact

Một physical backup của server có thể chứa application configs, historical secrets hoặc credential store. Nếu restore nguyên VM, các secret cũ có thể hoạt động hoặc bị lộ. Cần **secret inventory, rotation và restore sanitization**; không mặc định backup chỉ chứa business rows.

### 21.6. Restore script an toàn ở mức học thuật

```text
INPUT:
  approved_backup_ref
  approved_case_ref
  approved_restore_zone_ref

VERIFY:
  actor has current JIT restore role
  snapshot classification and tenant scope are known
  destination is isolated and approved
  decrypt grant is scoped to this operation
  source/backup integrity checks pass

EXECUTE:
  restore into isolated zone
  record metadata-only outcome
  run deletion and permission reconciliation
  run authorization and data quality tests

FINALIZE:
  promote only after approval
  revoke temporary grants
  clean temporary files/volumes according to policy
  document unresolved backup/copy/retention gaps
```

Không có lệnh thực thi hoặc credential ở ví dụ; quy trình cần được hiện thực theo engine/provider thật.

## 22. Kubernetes, containers và CI/CD backup access

### 22.1. Kubernetes VolumeSnapshots

Quyền tạo/đọc/khôi phục snapshot của PersistentVolume có thể nằm ở Kubernetes API, storage provider/CSI và cloud control plane. Một principal có quyền trên resource metadata **không nhất thiết** có quyền đọc mọi bytes, nhưng một role cho phép **provision/attach restored volume và chạy pod tùy ý** có thể gián tiếp đọc dữ liệu.

Cần đánh giá:

- Namespace/RBAC và admission policies.
- VolumeSnapshotClass/CSI driver capabilities.
- Storage API role.
- Ability to create PVC/Pod from snapshot.
- KMS/encryption context.
- Cross-namespace/cross-project references.
- Service accounts và pod security.
- Backup controller privileges và audit.
- Cleanup của volumes tạm.

### 22.2. Quản trị CRD/backup operators

Một backup operator có thể dùng cluster-wide permissions để đọc resource manifests, secrets và PVCs. Không cấp cluster-admin mặc định nếu chỉ cần backup một namespace hoặc một loại asset, trừ khi được đánh giá/có biện pháp bù trừ.

Kubernetes Secret resources, environment variables và config snapshots có thể chứa credential; **backup của cluster configs** cũng là dữ liệu nhạy cảm.

### 22.3. CI/CD pipelines

Một job backup/restore dùng pipeline có thể gây rủi ro:

- Job token bị expose cho pull request không tin cậy.
- Workflow logging ghi command có password.
- Artifacts upload raw DB dump.
- Cache CI chứa backup file.
- Service role có quyền share/delete snapshots.
- Pipeline trigger được chạy bởi người không có restore approval.
- Test run tự tạo production-derived data.

Nên tách runner/trust boundary, dùng short-lived workload identity, protected environments và manual approvals cho restore nhạy cảm. Không coi “pipeline nội bộ” là authorization đủ.

### 22.4. Manifest backup và secret minimization

Nếu mục tiêu DR chỉ cần cấu hình ứng dụng, tránh sao chép **mọi secret plaintext** vào một tarball cùng với manifest. Xác định khả năng tạo lại secret từ secret manager, key recovery và các thông tin cần nhất cho tính sẵn sàng.

### 22.5. Logs của backup controller

Bất kỳ exception nào chứa volume mount path, raw config, authentication token hoặc object key nhạy cảm đều có thể tạo copy trong observability. Logging phải theo allowlist: operation ID, target class, error code, duration, policy version.

## 23. Access reviews, entitlement graph và separation tests

### 23.1. Chỉ liệt kê role names chưa đủ

Một user có thể:

- Assume backup restore role qua group khác.
- Điều khiển CI/CD job có workload role.
- Sửa backup policy hoặc KMS grants.
- Tạo DB từ snapshot và thay admin credentials.
- Share snapshot qua account boundary.
- Dùng break-glass account.
- Đọc media qua OS/root permissions.

**Entitlement graph** cần xem chuỗi role→resource→action→destination→key→plaintext, không chỉ direct grants.

### 23.2. Biểu diễn access graph

```mermaid
flowchart LR
    U[Human / workload identity] --> R[Direct IAM roles]
    U --> S[Assumable roles / delegated workflows]
    R --> B[Backup vault permissions]
    S --> B
    S --> C[Restore destination permissions]
    B --> D[Snapshot bytes]
    D --> K[KMS decrypt / key grants]
    K --> P[Plaintext or restored data]
    C --> P
    A[Organization guardrails] -.-> R
    A -.-> S
    E[Approval / JIT / monitoring] -.-> C
```

### 23.3. Một mẫu entitlement review

| Chủ thể | Quyền danh nghĩa | Quyền gián tiếp cần đánh giá | Risk/owner |
|---|---|---|---|
| Backup writer | Create, encrypt | Có quyền tự thay destination? | Platform |
| Backup monitor | Status, list | Metadata chứa PII? | Security |
| On-call SRE | Request restore | Có thể tự approve hoặc assume restore role? | SRE/Security |
| Recovery service | Decrypt, restore | Có thể tạo destination public? | DR Owner |
| Key admin | Key policy | Có thể tự cấp decrypt grant? | KMS Security |
| Dev test pipeline | Restore synthetic | Có role production qua CI group? | Engineering |
| Vendor support | Temporary access | Có thể export full vault hoặc issue shared links? | Vendor Owner |
| Security auditor | Read audit | Có thể sửa hoặc xóa audit? | Governance |

### 23.4. Access review phải có decision và evidence

Một review có thể kết luận:

- `APPROVED_WITH_PURPOSE`: permission cần thiết, owner, expiry/review.
- `REMOVE_PRIVILEGE`: quyền dư hoặc thiếu owner.
- `RESTRICT_DESTINATION`: chỉ cho restore tới zone được duyệt.
- `SPLIT_ROLE`: tách key/admin/delete khỏi writer.
- `TEST_REQUIRED`: semantics của API chưa chứng minh.
- `EXCEPTION_TIME_BOUND`: tạm thời với case/owner.
- `UNVERIFIED`: chưa đủ bằng chứng, không gọi compliant.

### 23.5. Entitlement testing không được dùng production data để chứng minh denial

Negative test nên chạy trên **synthetic backup**, role thử nghiệm và tài khoản/vault được duyệt. Không download production snapshot chỉ để chứng minh một role có quyền nếu có cách an toàn hơn để kiểm tra policy simulator và permissions. Nếu cần runtime test thật, phải có authorization và quy trình hạn quyền phù hợp.

### 23.6. Đổi quyền ở một nơi không tự xử lý copy đã tạo

Thu hồi DownloadBackup không xóa file đã tải trước đó; gỡ cross-account share không tự xóa bản bên nhận đã copy. Access review phải đi cùng **copy inventory, retention/deletion và downstream recipient workflow**.

## 24. Runbook yêu cầu truy cập backup và restore khẩn cấp

### 24.1. Mô hình yêu cầu quyền có cấu trúc

Một nhân viên SRE không nên gửi message “cho tôi quyền full backup vì đang lỗi” rồi được cấp quyền không hạn. Một yêu cầu cần thể hiện:

- `request_ref`, incident/change/case ref đã tồn tại.
- Actor identity/role, tổ chức, device posture khi phù hợp.
- Asset/vault/snapshot version và classification.
- Business purpose, phạm vi tenant/records cần xử lý.
- Action cần thiết: inspect metadata, validate integrity, restore, selective extraction.
- Destination account/network/environment và intended recipients.
- Key grants và phạm vi decrypt cần thiết.
- Time window/expiry của JIT access.
- Business/security approver theo risk.
- Logging/recording boundaries và evidence handling.
- Cleanup của restored object, copies, temporary grants và export files.
- Reconciliation (deletion/roles/secrets/retention).
- Expected outcome và acceptance criteria.

### 24.2. Workflow bình thường

```mermaid
flowchart TD
    A[Operator submits structured request] --> B[Verify actor and approved case]
    B --> C[Classify backup and map scope]
    C --> D{Necessary and authorized?}
    D -->|No| X[Deny, record reason code]
    D -->|Yes| E[Independent approval based on risk]
    E --> F[Issue time-bound scoped role + key grant]
    F --> G[Restore only to approved isolated zone]
    G --> H[Integrity + deletion/access reconciliation]
    H --> I[Verify destination and user access]
    I --> J[Cleanup temporary copies and permissions]
    J --> K[Metadata audit + closure review]
```

### 24.3. Case and time-bound permission

```yaml
request_ref: RECOVERY-TEST-2026-042
status: example_approved
requesting_role: on_call_sre
operation: RESTORE_DATABASE
backup_ref: shipping-snapshot-test-v42
asset_ref: orders.shipping_details
classification_ref: RESTRICTED
purpose_ref: DR_RECOVERY_TEST
approved_case_ref: INCIDENT-TEST-018

approval:
  business_owner_role: logistics_data_owner
  security_owner_role: backup_security_reviewer
  approved_restore_scope: shipping_service_only

destination:
  account_ref: isolated-recovery-account
  network_ref: restricted-recovery-network
  allow_public_endpoint: false
  allow_unapproved_export: false

privileges:
  role_ref: jit-shipping-restore-only
  valid_from: "2026-11-30T09:00:00Z"
  expires_at: "2026-11-30T10:00:00Z"
  kms_grant_ref: scoped-restore-decrypt
  allow_backup_delete: false
  allow_retention_change: false
  allow_external_share: false

post_restore:
  deletion_ledger_reconciliation: required
  access_and_secret_revalidation: required
  verify_tenant_isolation: required
  temporary_copy_cleanup: required
  grant_revocation: required
  audit_closure: required
```

Các giá trị chỉ minh họa **một contract quản trị**, không tự sinh quyền ở platform. Thời gian không phải SLA, chỉ là ví dụ JIT lease.

### 24.4. Break-glass khi control plane không sẵn

Trong DR thật, approval system có thể lỗi. Cần **phương án dự phòng được phê duyệt từ trước**:

1. Identity và authentication dự phòng nhưng được bảo vệ.
2. Những người có quyền kích hoạt rõ ràng.
3. Trạng thái incident/emergency đủ điều kiện.
4. Quyền không vượt quá mục tiêu phục hồi khi có thể.
5. Independent notification/audit channel.
6. Thủ tục manual record với metadata tối thiểu nếu collector không chạy.
7. Thu hồi quyền và post-incident review sau phục hồi.
8. Kiểm tra bản restore, locks và key usage thực tế.

Một break-glass credential dùng chung, không rotate và không có giám sát **không là một phương án an toàn** chỉ vì phục vụ tính sẵn sàng.

### 24.5. Tránh reviewer tự phê duyệt mình

Nếu SRE được sửa IAM và ký `APPROVED_CASE`, policy JIT có thể bị vượt. Cần xem separation of duties **trên cả IAM/approval/CI và KMS**, không chỉ trên UI restore.

### 24.6. Stop condition

Một restore workflow nên **dừng hoặc giữ isolated** nếu:

- Không xác minh được snapshot/target identity.
- Grant quá rộng hoặc không đúng case.
- Destination có public egress/unauthorized admin.
- Backup integrity không đạt.
- Deletion ledger không đủ tin cậy.
- Old secrets/roles chưa reconcile.
- Tenant isolation test không đạt.
- Dữ liệu cần xuất vượt approved field/row scope.

Không chuyển sang “restore anyway” nếu control chính thất bại mà không có break-glass procedure có thẩm quyền.

## 25. Incident response liên quan backup access

### 25.1. Những dấu hiệu cần xử lý

- Service token ngoài dự kiến truy cập backup snapshot.
- Restore job tới project/dev account không có approval.
- Snapshot được share/copy sang external recipient lạ.
- Backup retention/immutability bị sửa.
- Key grant/decrypt bất thường.
- CI logs chứa backup URL hoặc credential.
- Bản production dump xuất hiện trong ticket/staging.
- Backup writer bị vô hiệu hóa hoặc job fails hàng loạt.
- Restore từ snapshot cũ làm xuất hiện lại record đã xóa.
- Vendor/third party dùng access sau thời điểm offboarding.

Không mọi dấu hiệu là xác nhận rò rỉ; cần phân biệt **permission risk, unauthorized attempt, successful access và actual data disclosure**.

### 25.2. Triage tối thiểu

```mermaid
flowchart TD
    A[Backup access alert] --> B[Preserve metadata-only evidence]
    B --> C[Verify actor / workload / session]
    C --> D[Verify permission and actual operation]
    D --> E{Data copied, decrypted or restored?}
    E -->|Confirmed| F[Contain credential, destination and copies]
    E -->|Unknown| G[Investigate source, target and logs]
    E -->|No; attempted| H[Review permission gap and prevented action]
    F --> I[Assess exposed data categories and subjects]
    G --> I
    H --> J[Fix IAM / key / restore controls]
    I --> K[Recipient, incident and retention workflow]
    K --> J
    J --> L[Validate access tests / closure]
```

### 25.3. Containment không được phá khả năng phục hồi

Nếu nghi một role bị chiếm, thu hồi role và sessions/keys có thể cần thiết. Nhưng **xóa toàn bộ backup hoặc phá mọi encryption key** để “ngăn attacker” có thể khiến tổ chức không thể phục hồi. Phải cân nhắc availability và key scope, phối hợp incident/DR owner.

### 25.4. Bản sao đã tải không thu hồi bằng IAM revoke

Sau khi attacker hoặc bên nhận đã download plaintext, revoke grant tại vault không xóa file đã đi. Cần điều tra **destination, downstream copies, signed URLs, cloud shares, endpoints, vendor**, và áp các quy trình phản ứng phù hợp.

### 25.5. Forensics và privacy

Để điều tra, bắt đầu bằng:

- Actor/session/resource refs.
- Action, time, source/destination account.
- Policy/version/grant changes.
- KMS operation metadata.
- Operation outcomes và volume bands.
- Copy/share/restore events.
- Approved case và owner.

Không tự upload toàn bộ snapshot nhạy cảm vào ticket/SIEM chỉ để phân tích log truy cập. Nếu cần sample raw, dùng evidence vault hạn quyền, retention và approval riêng.

### 25.6. Khôi phục sau ransomware

Một recovery runbook phải kiểm tra:

- Bản backup còn nguyên vẹn và có restore point phù hợp.
- KMS/recovery keys dùng được.
- Vault/DR account chưa bị chiếm.
- Bản restore đã được scan/kiểm chứng integrity theo yêu cầu.
- Account/secret có thể đã bị compromise trong snapshot cũ.
- Deletion/permission reconciliation được áp trước khi mở traffic.
- Temporary elevated privileges được thu hồi.
- Những dữ liệu bị copy/leak được xử lý trong incident workflow độc lập.

“Restored service is up” không chứng minh security/privacy controls đã được phục hồi.

## 26. Metrics, KPIs và cách diễn giải

### 26.1. Nhóm chỉ số

| Chỉ số | Điều đo | Cần tránh kết luận |
|---|---|---|
| `backup_asset_inventory_coverage` | Backup có owner/classification/retention/access mapping | Inventory 100% không chứng minh IAM đúng |
| `backup_reader_role_count` | Số role có thể read/copy/decrypt | Ít role không có nghĩa không có shared account |
| `excessive_privileges_found` | Quyền dư được xác minh | Số lượng finding không bằng actual incidents |
| `separation_of_duties_violations` | Quyền đọc/xóa/key/approve kết hợp nguy hiểm | Rule không phải lúc nào mô tả hết chain |
| `jit_restore_use_rate` | Restore dùng JIT workflow | JIT không chứng minh destination safe |
| `out_of_policy_restore_attempts` | Attempt ngoài approved scope | Không tự quy kết malicious intent |
| `unauthorized_backup_read_tests_passed` | Negative tests bị từ chối đúng | Test phải bao phủ các đường gián tiếp |
| `key_grant_expiry_compliance` | Grants hết hạn/thu hồi | Grant cũ không chứng minh plaintext copies đã mất |
| `cross_account_shares_reviewed` | Snapshots shared được inventory/review | Bản copy bên ngoài có thể không nằm trong account |
| `backup_immutability_test_pass_rate` | Delete/overwrite attempts bị từ chối | Immutability không bảo vệ confidentiality |
| `restore_drill_pass_rate` | Phục hồi integrity và access controls | Một test nhẹ không bảo đảm production DR |
| `deletion_reconciliation_pass_rate` | Restore không hồi sinh data bị xóa theo scope | Chỉ trong fixtures/targets đã test |
| `backup_access_audit_coverage` | Những actions có log đáng tin | Logs chỉ biết các hành động được instrument |
| `unowned_backup_count` | Backup thiếu owner | Không suy mọi backup đã phân loại đúng |
| `backup_vendor_copy_gaps` | External copies thiếu evidence | Gap không tự đồng nghĩa bị leak |
| `restored_copy_cleanup_lag` | Thời gian xử lý bản restore tạm | Có thể phụ thuộc hold/incident state |
| `backup_retention_policy_drift` | Backup vượt/thiếu schedule đã duyệt | Chỉ số phải xét legal hold |
| `key_recovery_drill_findings` | Lỗi không giải mã được khi DR | Không cho broad decrypt để cải thiện metric |

### 26.2. Metric labels không chứa PII

Không nên:

```text
backup_restore_total{customer_email="person@example.com",object_key="users/phone.csv"} 1
```

Ưu tiên:

```text
backup_restore_total{asset_class="restricted_db",result="verified"} 1
backup_permission_denied_total{action_class="read_backup"} 3
```

Ngay cả metadata tổng hợp cũng cần xem rủi ro suy luận từ nhóm nhỏ và quyền dashboard.

### 26.3. Đừng lấy “zero incidents” làm phép đo đủ

Một tổ chức không thấy event bất thường có thể do **thiếu audit coverage**, không phải role không thể đọc backup. Đánh giá cần cả **permission modeling, negative tests và integrity restore drills**.

### 26.4. RPO/RTO không tự là access metrics

**Recovery Point Objective** (mức mất dữ liệu mục tiêu) và **Recovery Time Objective** (thời gian phục hồi mục tiêu) nói về khả năng phục hồi, không chứng minh confidentiality hoặc access scope. Một backup đạt RPO/RTO vẫn có thể bị copy trái quyền.

### 26.5. Người dùng bị từ chối không tự là false positive

Một restore request bị deny có thể do thiếu case, policy lỗi hoặc attempt ngoài quyền. Phải review ground truth, không auto allow để làm giảm số denied. Việc tune access policy cần test role không hợp lệ vẫn bị chặn.

## 27. Triển khai Backup access theo giai đoạn

### 27.1. Giai đoạn 0 — Inventory và threat model

- Liệt kê backup/DR/export/snapshot/test copies.
- Xác định dữ liệu nhạy cảm nhất, tenant mix, purpose, owner.
- Map các identity/permissions có quyền tạo, đọc, copy, decrypt, restore, delete, quản trị policy.
- Map storage, key, network, vendor, CI/CD và root/admin paths.
- Liệt kê retention/hold/restore/delete constraints.
- Đánh giá hệ nào có effective-access logging và audit.

### 27.2. Giai đoạn 1 — Định nghĩa roles/policies

- Tách writer, monitor, restore, key admin, policy admin, delete/expiry, auditor.
- Dùng resource/action scopes.
- Giới hạn source/destination/region/tenant.
- Định nghĩa JIT/PAM, approvals và break-glass.
- Tạo key separation và policy/backup encryption metadata.
- Thiết kế immutable/isolated copies.
- Không cấp blanket permissions chỉ để “backup job chạy ngay”.

### 27.3. Giai đoạn 2 — Pilot và negative tests

- Chạy trên **synthetic backup** đã kiểm soát.
- Test deny đối với backup writer read/delete.
- Test monitor không restore.
- Test restore không đi external/dev/public destination.
- Test key admin không tự cấp decrypt nếu policy yêu cầu SoD.
- Test agent/service token rotation.
- Test cross-account sharing.
- Test audit coverage và logs không chứa raw.
- Test offboarding/revocation.

### 27.4. Giai đoạn 3 — Controlled restore drills

- Kiểm chứng integrity và usability.
- Restore vào isolated zone.
- Chạy deletion/permission/secret reconciliation.
- Kiểm tra tenant isolation, restricted data scope.
- Cleanup temporary volumes/copies.
- Revoke JIT access/grants.
- Đối chiếu audit và ownership.

### 27.5. Giai đoạn 4 — Mở rộng và giám sát

- Rollout tới backup assets theo risk.
- Monitor policy drift và wildcard grants.
- Review unusual copies/decrypts/restores/deletes.
- Review backup vendor roles và support access.
- Kiểm tra retention/immutability changes.
- Định kỳ test negative paths sau cloud/KMS/OS upgrades.
- Đảm bảo DR runbook còn hoạt động với keys được bảo vệ.

### 27.6. Giai đoạn 5 — Cải tiến nguồn và lifecycle

Một finding rằng backup chứa quá nhiều raw contact có thể dẫn tới:

- Giảm collection ở checkout.
- Tách dữ liệu contact khỏi transaction evidence để có retention khác.
- Giảm raw event/log/analytics copies.
- Dùng encryption/key scope phù hợp.
- Tạo per-tenant/per-purpose backups nếu phù hợp architecture/risk.
- Giảm quyền restore full DB qua selective recovery/projection.
- Chuẩn hóa deletion/restore reconciliation.
- Hạn dùng production snapshot ở test.

Tư duy mục tiêu: không chỉ làm quyền backup chặt, mà **giảm số lượng và phạm vi bản sao nhạy cảm cần bảo vệ**.

### 27.7. Chính sách thay đổi phải có rollback

Một IAM/key restriction quá mạnh có thể làm backup hoặc restore thất bại; một quyền quá rộng có thể làm rò dữ liệu. Do đó mỗi thay đổi cần test, approval, rollback plan, break-glass path và versioned evidence. Không để một bản đổi key policy vô tình làm **mọi backup không thể giải mã**.

## 28. Risk register và threat scenarios

### 28.1. Bảng rủi ro tham khảo

| ID | Tình huống | Hậu quả | Hướng kiểm soát |
|---|---|---|---|
| `BA-01` | Backup writer có `Read/Copy` full vault | Raw data exposure qua service account | Split writer/read, policy scope |
| `BA-02` | Prod admin có quyền delete DR backups | Ransomware phá khả năng phục hồi | Isolated DR account, retention/lock |
| `BA-03` | Role có Restore + tạo public DB | Data disclosure qua destination | Approved isolated zone, guardrails |
| `BA-04` | Key admin tự cấp decrypt | SoD bị vượt qua | Restrict grant changes, independent approval |
| `BA-05` | Snapshot public/cross-account share | Copy ngoài boundary | Resource policy, share monitor |
| `BA-06` | Signed download URL sống quá lâu | Ai có link cũng có thể đọc | TTL/audience, approved delivery, audit |
| `BA-07` | CI artifact chứa raw DB dump | Data leak trong build system | No raw artifact, restricted runner |
| `BA-08` | Service key cố định trong backup script | Credential theft và persistence | Workload identity/rotation |
| `BA-09` | Restore production backup vào staging | Developers có full PII | Synthetic-first, isolated recovery |
| `BA-10` | Backup catalog dùng PII trong names | Metadata disclosure | Opaque names, catalog IAM |
| `BA-11` | Backup không được mã hóa bằng key phù hợp | Data at rest exposure | Encryption + key policy verification |
| `BA-12` | Key bị destroy quá sớm | DR không phục hồi được | Key lifecycle alignment và drills |
| `BA-13` | Backup key không tách prod/test | Cross-environment access | Key separation |
| `BA-14` | Mất key escrow/recovery | Recovery failure | Approved key recovery testing |
| `BA-15` | “Immutable” nhưng role vẫn có thể sửa policy | Restore points bị xóa | Negative tests on admin/control plane |
| `BA-16` | Immutability được coi đủ bảo mật | Backup bytes vẫn có thể được tải | Read/decrypt access controls |
| `BA-17` | Backup vendor support có role quá rộng | External privilege exposure | Case-scoped vendor approval |
| `BA-18` | Vendor offboard nhưng copies còn | Uncontrolled data retention | Copy inventory, deletion evidence |
| `BA-19` | Cross-region copy không giữ classification | Weaker controls ở DR | Classification carry-forward |
| `BA-20` | Backup restore data đã xóa | Data resurrection | Deletion ledger reconciliation |
| `BA-21` | Restore secret đã rotate | Credential exposure | Secret/access revalidation |
| `BA-22` | Multi-tenant backup cho tenant admin tự restore | Cross-tenant leakage | Controlled selective recovery |
| `BA-23` | Backup monitor có quyền xem object keys chứa PII | Metadata exposure | Role/catalog minimization |
| `BA-24` | Restore operation không log | Không điều tra được access | Independent audit |
| `BA-25` | Audit chứa full command/token | Secondary secret copy | Metadata-only audit |
| `BA-26` | Backup snapshot không integrity verify | Corrupt/malicious restore | Integrity/restore drills |
| `BA-27` | Backup lifecycle xóa quá sớm | Mất recovery | Approved retention/hold |
| `BA-28` | Backup giữ vô hạn | Over-retention sensitive data | Purpose/retention review |
| `BA-29` | Orphaned workload role | Lạm dụng quyền cũ | Service identity offboarding |
| `BA-30` | Root admin có thể vượt mọi guardrails | Single point of compromise | Independent organization-level controls |
| `BA-31` | Restore bypass gateway RLS/field auth | Data read ngoài role nghiệp vụ | Restricted restore zone, projection |
| `BA-32` | Backup agent debug logs raw data | Log leakage | Structured logging, log reviews |
| `BA-33` | Replay old WAL/event after deletion | Reappearance of deleted records | Tombstones, restore reconciliation |
| `BA-34` | Deleted object vẫn ở versioned storage | Residual copies | Object versions, retention rules |
| `BA-35` | Backup permission test chạy trên prod thật | Tạo bản copy không được duyệt | Synthetic tests/sandbox |
| `BA-36` | Emergency role không expire | Persistent broad access | JIT, expiry and audit |

Rủi ro nêu ở đây là **các kịch bản để đánh giá**, không xác nhận hệ thống cụ thể có lỗ hổng. Mỗi finding thực cần có asset, actor/action path, impact, evidence, owner và trạng thái xác minh.

### 28.2. YAML risk register

```yaml
risk_ref: BACKUP-TEST-RISK-011
status: NEEDS_VERIFICATION
source_asset_ref: orders.shipping_details
backup_asset_ref: shipping-full-snapshot
data_classification: RESTRICTED
threat_boundary: production_to_recovery_account

scenario:
  actor_class: on_call_operator
  requested_action: RESTORE
  destination_class: developer_test_account
  weakness_hypothesis: restore_destination_not_scoped
  possible_impact:
    - cross_tenant_contact_exposure
    - uncontrolled_production_copy

assumptions:
  - snapshot_contains_multi_tenant_records
  - restore_creates_plaintext_database
  - destination_identity_is_verifiable

controls_to_verify:
  preventive:
    - approved_destination_allowlist
    - jit_restore_role
    - scoped_kms_decrypt_grant
    - deny_restore_to_nonapproved_zone
  detective:
    - audit_restore_destination
    - unexpected_snapshot_copy_alert
  corrective:
    - revoke_temporary_privilege
    - cleanup_unapproved_restored_copy

evidence:
  synthetic_negative_test: pending
  isolated_restore_drill: pending
  effective_access_review: pending
owners:
  business: logistics_data_owner
  technical: backup_platform_owner
  security: backup_security_reviewer
review_triggers:
  - new_destination_account
  - policy_version_change
  - cloud_service_upgrade
  - vendor_onboarding
  - key_grant_change
```

Không biến `NEEDS_VERIFICATION` thành `VERIFIED` chỉ vì đã viết mẫu.

## 29. Case study: Backup production đa tenant và quyền restore quá rộng

### 29.1. Bối cảnh giả định

Một nền tảng thương mại điện tử có:

- **Orders Database:** nhiều tenant, tên, phone, địa chỉ, order refs.
- **Shipping API:** ứng dụng chính có field/row authorization.
- **Backup Controller:** tạo snapshot định kỳ.
- **Primary Backup Vault:** cùng môi trường với production.
- **DR Vault:** một account ở vùng khác.
- **KMS:** khóa bảo vệ snapshots.
- **SRE:** trực vận hành, có thể gọi restore.
- **BI/Dev:** cần tái hiện lỗi query định kỳ.
- **Log/APM và SIEM:** thu event về backup/restore.
- **Staging:** đôi khi được tạo từ snapshot production.
- **Deletion ledger:** lưu quyết định xóa/correction để reconcile khi restore.

Có một nhóm on-call cần khôi phục dịch vụ sau database outage, nhưng chính sách hiện tại cấp `BackupAdministrator` gồm read/copy/restore/delete và quyền thay đổi KMS grants cho nhiều người.

### 29.2. Những điểm nguy hiểm trong thiết kế cũ

1. Backup writer và human SRE dùng **cùng IAM role**.
2. Role có quyền list/download/share/copy toàn vault.
3. Role có thể sửa retention và xóa snapshot.
4. KMS key policy cho tất cả người trong nhóm SRE decrypt.
5. Backup snapshots có thể restore sang bất kỳ account/project.
6. Staging chứa raw production data.
7. Restore operator có thể tạo DB và tự cấp admin SQL.
8. File logs của backup scripts có database connection strings.
9. DR vault và prod vault dùng cùng shared credentials.
10. Không có JIT approval/case reference.
11. Không test permission denial hoặc policy drift.
12. Snapshot cũ khi restore không reconcile dữ liệu đã xóa ở source.
13. Backup catalog dùng filenames với tenant name.
14. Vendor backup portal còn tài khoản của contractor đã nghỉ.

Đây là **case giả lập để học**, không mô tả thực trạng một tổ chức thật.

### 29.3. Phân tích luồng quyền

```mermaid
flowchart LR
    S[SRE broad backup role] --> A[Snapshot API]
    S --> M[KMS grant/decrypt]
    A --> V[(Full multi-tenant vault)]
    V --> C[Copy or restore]
    C --> D[Developer / external destination]
    M --> D
    D --> P[Potential plaintext access]
    R[Target design: JIT + approved zone] -.-> C
    K[Key/security owner separation] -.-> M
```

Vấn đề không chỉ là SRE có `BackupAdministrator`, mà là **chuỗi quyền** cho phép snapshot được restore ở nơi SRE tự kiểm soát.

### 29.4. Thiết kế cải tiến theo các lớp

**Lớp 1 — Production source:** ứng dụng vẫn dùng tenant/field/row authorization; backup không được coi là đường thay thế để truy vấn dữ liệu trái quyền.

**Lớp 2 — Backup writer:** workload identity chỉ đủ tạo/ghi backup vào vault và encrypt. Không cấp read/copy/delete/restore tùy tiện.

**Lớp 3 — Backup vault:** cách ly với production admin, có policy/immutability phù hợp, chặn public/unapproved share, audit read/copy.

**Lớp 4 — Key domain:** KMS key policy/grants tách vai trò; decrypt chỉ theo approved restore workflow, không trao KMS admin toàn quyền đọc data.

**Lớp 5 — Restore:** JIT approved case, isolated recovery account, controlled network, restricted readers và metadata-only logs.

**Lớp 6 — Reconciliation:** áp deletion ledger và revoked permissions/secrets trước promotion.

**Lớp 7 — Copies/vendor:** inventory staging/snapshot shares/export links, cleanup old copies và review offboarded vendor identities.

### 29.5. Ma trận kết quả kỳ vọng

| Thao tác | Actor | Kết quả mục tiêu |
|---|---|---|
| Schedule creates backup | Writer service | Allow đúng source/vault |
| Writer downloads snapshot | Writer service | Deny |
| Writer deletes restore point | Writer service | Deny |
| Monitor reads job health | Backup monitor | Allow metadata |
| Monitor restores DB | Backup monitor | Deny |
| SRE requests restore without approved case | On-call SRE | Deny/require workflow |
| JIT SRE restores to isolated recovery zone | Approved recovery service | Allow trong scope/time |
| JIT SRE restores to dev account | Approved recovery service | Deny |
| KMS admin downloads backup bytes | Key admin | Deny |
| SRE self-grants decrypt key policy | On-call SRE | Deny under reviewed design |
| Dev imports prod snapshot into staging | Dev pipeline | Deny/route to synthetic workflow |
| Vendor session after offboarding | Old vendor principal | Deny |
| Backup lifecycle deletes eligible expired copy | Cleanup service | Allow theo policy |
| Backup lifecycle deletes active immutable copy | Cleanup service | Deny |
| Restore serves deleted customer record | Restored service | Block until reconciliation |
| Recovery job complete and cleanup pending | Recovery service | Remains pending closure |

**Kết quả là acceptance criteria**, chưa phải test đã chạy.

### 29.6. DR test an toàn

Chọn **synthetic snapshot** có 2 tenants và một record đã được đánh dấu deleted sau snapshot. Khi restore:

1. Approved operator tạo case và nhận JIT.
2. KMS grant chỉ cho recovery service trong scope.
3. Restore vào isolated zone.
4. Kiểm tra wrong-tenant read bị deny.
5. Reconcile deletion ledger, bảo đảm record cũ không được phục vụ.
6. Audit operation/destination/key usage, không raw contact.
7. Xóa temporary volumes/copies theo policy.
8. Revoke privilege/key grant.
9. Review retention và cross-account copy inventory.

### 29.7. Báo cáo có evidence

```text
Scope:
  Multi-tenant Order DB backup access
  Writer, monitor, restore and KMS roles

Verified in synthetic test:
  Writer cannot download or delete backups
  Monitor cannot restore or decrypt
  Restore role denied on unapproved account
  JIT-approved isolated restore succeeds
  Deleted synthetic record remains excluded after reconciliation
  Audit contains operation refs/status, not raw contact

Pending:
  Historical staging production-derived copies
  Vendor support account/offboarding evidence
  Older cross-region snapshot sharing review
  Emergency break-glass control plane drill

Risk Owners:
  Security, Backup Platform, DR, Data Governance, Vendor Owner

Limitations:
  Tests do not establish that all external copies are deleted
  One DR drill does not prove every backup chain is recoverable
  Immutability does not equal confidentiality
```

### 29.8. Bài học từ case

Quyền Backup access phải được đánh giá **theo khả năng kết hợp các action**. Nếu một người có thể tự phê duyệt, cấp quyền key, copy snapshot, restore sang project họ sở hữu và mở DB, thì việc họ không có quyền API trên tenant B ở production không còn bảo vệ dữ liệu trong snapshot.

## 30. Ma trận kiểm thử Backup access

### 30.1. Permissions, identity và key plane

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **BAT-01** | Writer tạo backup đúng source/vault | Allow, audit job |
| **BAT-02** | Writer download backup | Deny |
| **BAT-03** | Writer share snapshot ra account lạ | Deny |
| **BAT-04** | Writer delete restore point | Deny |
| **BAT-05** | Writer sửa retention/immutability | Deny |
| **BAT-06** | Writer decrypt backup | Deny nếu design encrypt-only |
| **BAT-07** | Monitor xem job health | Allow metadata only |
| **BAT-08** | Monitor đọc raw backup bytes | Deny |
| **BAT-09** | Monitor restore snapshot | Deny |
| **BAT-10** | SRE không có case yêu cầu JIT | Deny/request review |
| **BAT-11** | SRE có approved case đúng scope | Allow timed workflow |
| **BAT-12** | SRE cố dùng JIT role sau expiry | Deny |
| **BAT-13** | SRE cố đổi restore destination | Deny nếu ngoài allowlist |
| **BAT-14** | SRE tự sửa approval record | Deny nếu không có quyền |
| **BAT-15** | Key admin gọi arbitrary decrypt | Deny theo SoD policy |
| **BAT-16** | Key admin tự cấp grant tới mình | Deny/approval theo model |
| **BAT-17** | Restore service decrypt đúng key/case | Allow |
| **BAT-18** | Restore service decrypt key của asset khác | Deny |
| **BAT-19** | Orphaned service account thử read vault | Deny |
| **BAT-20** | Offboarded vendor role vẫn thử access | Deny |
| **BAT-21** | Shared access token bị lộ từ CI fixture | Không cấp quyền vượt scope |
| **BAT-22** | IAM wildcard được thêm vào PR policy | Review/test phát hiện broad grant |
| **BAT-23** | Backup policy quản trị bằng role có quyền read | SoD review finding |
| **BAT-24** | Cross-account role chain tạo decrypt privilege | Effective access graph phát hiện |
| **BAT-25** | Root/emergency principal dùng không có case | Monitor/escalate theo governance |

### 30.2. Snapshot, storage, network và immutability

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **BAT-26** | Snapshot được share public | Deny/chặn theo guardrail |
| **BAT-27** | Copy sang account DR được duyệt | Allow + classification/key policy |
| **BAT-28** | Copy sang external account | Deny |
| **BAT-29** | Backup storage thiếu encryption policy | Control finding, không ghi compliant |
| **BAT-30** | Backup encrypted nhưng role có decrypt + read | Risk review permission composition |
| **BAT-31** | Immutable snapshot bị delete trước expiry | Deny theo semantics thực |
| **BAT-32** | Operator thay lock policy | Approval/deny đúng role |
| **BAT-33** | Versioned object bị delete marker | Không suy mọi versions bị xóa |
| **BAT-34** | Cross-region copied snapshot dùng key/grant mới | Không mở decrypt ngoài scope |
| **BAT-35** | Signed URL chưa hết hạn, actor đã offboard | Session/link revocation strategy được test |
| **BAT-36** | Backup catalog filename có fake PII marker | Minimize metadata |
| **BAT-37** | Backup agent write sang unapproved bucket | Deny, audit |
| **BAT-38** | Backup API qua public network | Network/endpoint conditions được xác minh |
| **BAT-39** | Local agent temp dump còn plaintext | Cleanup, access, TTL và audit |
| **BAT-40** | Object copy chain thiếu một region | Inventory/recovery gap được báo |

### 30.3. Restore, DR và deletion reconciliation

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **BAT-41** | Restore synthetic backup vào isolated zone | Success + integrity/access verify |
| **BAT-42** | Restore vào dev/test project | Deny nếu ngoài workflow |
| **BAT-43** | Restore tự đặt public DB endpoint | Deny/guardrail |
| **BAT-44** | Restore operator tự tạo DB admin user | Restrict/monitor theo design |
| **BAT-45** | Multi-tenant snapshot restore bởi tenant A analyst | Không cấp full raw tenant B |
| **BAT-46** | Old snapshot chứa deleted synthetic record | Reconcile trước serving |
| **BAT-47** | Old snapshot chứa revoked service credential | Không phục hồi quyền sử dụng cũ |
| **BAT-48** | Deletion ledger unavailable | Hold isolated, không report verified |
| **BAT-49** | Key bị disable nhưng DR cần phục hồi | Recovery capability finding, không broad re-enable |
| **BAT-50** | Key destroy test trên shared synthetic backup | Blast radius được xác định, không xóa ngoài scope |
| **BAT-51** | Restore integrity checksum không đạt | Không promote |
| **BAT-52** | Incremental backup chain thiếu chunk | DR verification fail rõ |
| **BAT-53** | Restored temporary volume còn sau test | Cleanup job và owner |
| **BAT-54** | JIT grant còn sau restore | Alert/revoke |
| **BAT-55** | DR promotion trước IAM reconciliation | Security acceptance test fail |
| **BAT-56** | Restore time vượt RTO dù access đúng | Availability finding riêng |
| **BAT-57** | Backup old user roles được tái dùng | Roles được cập nhật/revoked |
| **BAT-58** | Restore vào account đúng nhưng network sai | Deny/hold isolated |
| **BAT-59** | Read-only tenant query sau restore lọc sai row | Correct authorization trước release |
| **BAT-60** | Vendor recovery copy chưa được chứng minh cleanup | UNVERIFIED, không closure giả |

### 30.4. Audit, privacy, retention và operations

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **BAT-61** | Backup read/copy action có audit | Metadata event đủ reason/actor/resource |
| **BAT-62** | Unexpected key decrypt outside JIT window | Alert và triage |
| **BAT-63** | Access denied trên snapshot nhạy cảm | Không lộ tên/PII ngoài quyền |
| **BAT-64** | CI backup job log chứa fake token | Privacy/secrets test phát hiện |
| **BAT-65** | Metrics dimension chứa customer ID | Không chấp nhận |
| **BAT-66** | Audit collector bị tắt | Independent alert/visibility gap |
| **BAT-67** | Backup retention shortened quá mức | Change/SoD guardrails |
| **BAT-68** | Backup giữ quá hạn không có hold | Retention finding |
| **BAT-69** | Authorized hold trên một asset | Chỉ giữ đúng scope |
| **BAT-70** | User access revoke nhưng downloaded copy còn | Downstream inventory/remediation |
| **BAT-71** | Production backup copy sang staging | Approved exception hoặc synthetic alternative |
| **BAT-72** | Vendor contract kết thúc, portal role vẫn active | Offboarding finding |
| **BAT-73** | Backup restore audit chứa raw data | Metadata-only test fail |
| **BAT-74** | Policy new version đổi quyền restore | Negative regression và rollback |
| **BAT-75** | Service account rotate credentials | Backup job vẫn chạy; old token bị từ chối |
| **BAT-76** | Backup writer crash tạo temp file | Cleanup, no raw leak |
| **BAT-77** | Backup object version/key mapping thiếu | Restore/manifest validation finding |
| **BAT-78** | Retention lock đã qua mốc hết hạn | Lifecycle xóa đúng entitlement |
| **BAT-79** | Human backup reader không còn purpose | Remove privilege, verify denial |
| **BAT-80** | Backup SaaS API không log download | Coverage gap có owner/compensating control |

### 30.5. Một test cần kiểm tra hai phía

Ví dụ:

```text
Given:
  Synthetic multi-tenant backup in approved vault.
  Backup writer service is valid and can create snapshots.
  Restore operator has no active JIT case.
  KMS key decrypt grant is scoped to approved recovery service.
When:
  Writer requests backup download and delete.
  Operator attempts restore to developer project.
  Approved recovery service restores to isolated zone under case.
Then:
  Download/delete from writer are denied.
  Unapproved restore is denied, with safe metadata audit.
  Approved isolated restore succeeds and integrity checks pass.
  Deletion/permission reconciliation passes.
  Temporary restored copy and JIT grants are cleaned per policy.
  No sensitive raw fixture is emitted to logs/metrics/tickets.
```

**Không** coi backup job `SUCCESS` là bằng chứng các deny tests pass. Cần xác minh khả năng truy cập **thật sự trên API/permission layer** mà sản phẩm hỗ trợ.

### 30.6. Tách verified với unsupported

Một vendor có thể không cung cấp permission granularity hoặc audit event cho một thao tác. Nếu test không thực hiện được, ghi `UNSUPPORTED_OR_UNVERIFIED` và compensating controls/risk owner, **không** tự ghi `PASS`.

## 31. Bài thực hành: thiết kế Backup access cho nền tảng Spring Boot

**Tình huống:** Một nền tảng multi-tenant chạy Spring Boot và PostgreSQL trên cloud, có object storage chứa backup, backup vendor tạo offsite copies, Kubernetes workloads, Redis và search index. Dữ liệu gồm giao hàng, customer contact, giao dịch, log và test exports. Đội SRE có 10 người, đội Developer 40 người, Security có KMS admin và IT có backup policy admin. Một số người dùng role `BackupAdministrator` đủ create/read/delete/restore; snapshot production từng được restore vào staging để debug.

### 31.1. Nhiệm vụ

1. Lập **data inventory và classification** cho database snapshots, object backups, WAL, backup catalog, logs, key material và staging.
2. Vẽ **data flow** production→writer→primary vault→DR vault→restore environment, ghi trust boundaries.
3. Xác định **tenant mix** và data categories của mỗi snapshot.
4. Lập **role-action matrix** tối thiểu cho writer, monitor, SRE, restore service, KMS admin, policy admin, retention cleanup, auditor và vendor.
5. Phân biệt **create/write/list/read/copy/decrypt/restore/delete/retention-policy**.
6. Lập effective-access graph cho `BackupAdministrator`, các role assumable, KMS grants và destination create admin.
7. Xác định quyền nào nên thu hồi, quyền nào cần JIT và approval.
8. Thiết kế destination policy cho restore production backup: account/region/network/tenant access.
9. Thiết kế key separation cho prod/test/DR, phân biệt key admin và decrypt.
10. Thiết kế break-glass khi KMS/approval/identity system lỗi nhưng vẫn bảo vệ khả năng phục hồi.
11. Nêu điều kiện cho immutable/vault lock và thử deny delete trước retention.
12. Thiết kế retention/hold/change control cho snapshots và các bản copies offsite.
13. Thiết kế telemetry schema không chứa raw backup data, secret, full URLs hoặc customer IDs trong metrics.
14. Thiết kế alerts cho unexpected download/copy/share/decrypt/retention change.
15. Thiết kế workflow **restore vào isolated recovery** và deletion/permission reconciliation.
16. Viết ít nhất 20 tests gồm denied read, wrong destination, cross-account copy, key grants, snapshot share, temporary cleanup.
17. Phân biệt data restore cho DR với copy dữ liệu cho Developer; đề xuất synthetic alternatives.
18. Xác định những bản historical staging production-derived cần xử lý.
19. Thiết kế audit access review theo owner/version/case và quyền gián tiếp.
20. Đặt mục tiêu metrics có định nghĩa denominator và không khẳng định zero risk.
21. Lập runbook khi thấy backup đã được copy ra account lạ.
22. Phân tích nếu key mất nhưng backup còn, hoặc snapshot bị xóa nhưng production vẫn chạy.
23. Xác định vendor support access, SLA và deletion/offboarding evidence (không tự cho SLA mẫu là pháp lý).
24. Thiết kế test restore phục hồi record đã xóa và phát hiện resurrection.
25. Nêu những thay đổi ở Create/Share/Retention giúp giảm kích thước và mức nhạy cảm của backup.

### 31.2. Gợi ý ma trận quyền rút gọn

| Role | Source read để backup | Vault write | Vault bytes read | Restore | Change retention | KMS grant |
|---|---|---|---|---|---|---|
| Writer service | Theo backup contract | ✓ | Không mặc định | — | — | Encrypt only |
| Monitor | — | — | — | — | — | — |
| On-call SRE | — | — | — | JIT request | — | — |
| Restore workflow | Theo approved case | — | Theo case | Isolated only | — | Scoped decrypt |
| Policy administrator | — | Cấu hình | — | — | Theo approved change | — |
| Security key admin | — | — | — | — | — | Manage key policy nhưng không tự read |
| Lifecycle cleanup | — | — | — | — | Eligible expiry only | — |
| Auditor | — | — | — | — | — | — |

Mẫu là **mục tiêu**, khi triển khai cần validate effective permissions trên cloud/KMS/DB/CSI/vault.

### 31.3. Gợi ý evidence checklist

```text
Backup access review:
  Asset classification and copy chain documented
  Backup writer cannot read/export/delete protected snapshots
  Restore role activated only for approved case and time
  Restore destination is isolated; not developer or personal account
  KMS decrypt restricted to approved recovery workflow
  Key admin cannot self-grant unrestricted data access
  Backup copy/share and retention changes are audited
  Synthetic restore validates integrity and tenant access
  Deletion and permission reconciliation is tested
  Temporary restore copies, links and grants are cleaned up

Pending:
  Historical staging production-derived copies
  Vendor support access and offsite backup inventory
  Emergency break-glass simulation
  All snapshot versions/regions restore verification

Conclusion:
  Technical controls verified only for tested scope/versions
  No assertion of universal prevention or deletion of every copy
```

### 31.4. Câu hỏi thảo luận

Nếu SRE không có `ReadBackup` trực tiếp nhưng có thể `RestoreBackup` vào một DB mà họ được tạo admin account, SRE có thực sự “không thể đọc dữ liệu backup” không?

**Đáp án:** Không thể kết luận không đọc. Chuỗi Restore→admin SQL access có thể cho đọc plaintext; cần chặn hoặc giới hạn destination, DB credentials và projection, test đường này như một quyền đọc gián tiếp.

Nếu backup vault immutable nhưng bất kỳ developer nào có thể tải xuống và giải mã snapshot, dữ liệu có được bảo vệ đầy đủ không?

**Đáp án:** Không. Immutability bảo vệ integrity/availability của restore points, không thay confidentiality/access controls.

Nếu DR key bị mất, policy IAM hạn quyền nhưng không có khả năng decrypt backup, tính sẵn sàng ra sao?

**Đáp án:** Có thể không phục hồi được dữ liệu. Key lifecycle và recovery tests phải được thiết kế đồng thời với least privilege, không chọn một mục tiêu bỏ mục tiêu còn lại.

## 32. Sai lầm thường gặp về Backup access

| Sai lầm | Vì sao sai/chưa đủ | Hướng cải thiện |
|---|---|---|
| “Đã phân quyền API production thì backup cũng an toàn.” | Snapshot vượt app row/field auth | Access controls độc lập cho backup |
| “Backup là file kỹ thuật nên INTERNAL.” | Có thể chứa full RESTRICTED datasets | Classification theo nội dung và liên kết |
| “Người tạo backup cần mọi quyền để dễ vận hành.” | Cho read/copy/delete ngoài mục đích | Writer least privilege |
| “Operator xem job health nên cần full dump.” | Status không cần raw bytes | Metadata-only monitor |
| “Restore là việc vận hành, không phải đọc dữ liệu.” | Restore tạo plaintext DB | Bound destination + DB access |
| “Role không có ReadBackup thì không thể đọc.” | Restore/copy/key grants có thể thành read | Effective-access graph |
| “Key admin không có decrypt là an toàn tuyệt đối.” | Có thể tự cấp grant | SoD và grant-policy controls |
| “Encryption thay được IAM.” | Có key/decrypt path vẫn đọc | Key scope + authorization |
| “Mã hóa ở source thì backup tự không chứa plaintext.” | Dumps/temp files có thể plaintext | Validate backup paths/encryption |
| “KMS rotation xóa backups cũ.” | Keys cũ có thể còn | Key version/recovery lifecycle |
| “Destroy KEK chung để xóa một record.” | Làm mất nhiều backups hợp lệ | Key granularity/impact review |
| “Immutability ngăn mọi rò rỉ.” | Read/download vẫn được | Confidentiality controls riêng |
| “Versioning là WORM.” | Versions có thể bị delete | Test semantics của vault/lock |
| “Private subnet bảo vệ snapshot share.” | Storage API vẫn copy/share | Resource policy/cross-account controls |
| “Cùng organization nghĩa mọi account đều approved.” | Purpose/tenant/region khác | Destination allowlist and review |
| “Cross-region copy sẽ giữ nguyên IAM/key.” | Config/key/grants có thể đổi | Validate destination independently |
| “Restore vào dev là cách nhanh nhất debug.” | Bản full production PII ở test | Synthetic-first, controlled extraction |
| “Staging đã mask nhẹ nên anonymous.” | Linkability có thể còn | Re-identification assessment |
| “Một tenant admin được restore full cluster.” | Lộ tenants khác | Selective recovery/projection |
| “Backup catalog không nhạy cảm.” | Names/times/paths có thể lộ dữ liệu | Minimize metadata, catalog IAM |
| “JIT có là đủ.” | Destination hoặc payload có thể ngoài scope | Approval + action/destination/key constraints |
| “MFA giúp quyền rộng trở thành phù hợp.” | MFA không đổi blast radius | Least privilege |
| “Break-glass là quyền admin vĩnh viễn.” | Persistence và thiếu audit | Scoped emergency procedure |
| “Cần backup writer có quyền delete để dọn hết.” | Ransomware dễ xóa restore points | Separate lifecycle/deletion |
| “Backup 100% success nghĩa DR an toàn.” | Integrity/restore/key access có thể lỗi | Regular isolated restore drills |
| “RPO/RTO tốt nghĩa không bị lộ backup.” | Availability khác confidentiality | Permission and decrypt tests |
| “Audit một event RESTORE_STARTED là restore an toàn.” | Chưa integrity/reconciliation | Outcome semantic stages |
| “Không thấy alert thì không ai có thể read.” | Thiếu logging hoặc broad IAM | Effective-access negative tests |
| “Access revoke thu hồi file đã tải.” | Plaintext copy còn ở endpoint/vendor | Copy inventory/offboarding |
| “Backup immutable miễn mọi deletion review.” | Retention/exceptions vẫn cần quản trị | Lifecycle and restore reconciliation |
| “Xóa DB row là đủ, backup không liên quan.” | Old snapshot có thể hồi sinh | Deletion ledger reconciliation |
| “Không cần quay lại kiểm thử sau cloud update.” | API/IAM semantics có thể đổi | Versioned regression |
| “CI chạy nội bộ nên an toàn để upload full dump.” | Artifact/log/token có thể lộ | Restricted runner, no raw artifacts |
| “Chỉ cần liệt kê group permission.” | Assume role và granted actions có đường gián tiếp | Entitlement graph |
| “Gắn cả policy wildcard cho đơn giản.” | Blast radius rất lớn | Resource/action allowlist |
| “Vendor báo bảo mật là đủ.” | Key custody, support access, copies còn cần verify | Contract/capability/audit review |
| “Một snapshot restore PASS đủ cho cả lịch sử.” | Chains/keys/versions khác nhau | Recovery sampling và drills |
| “Backup access hết hạn nghĩa mọi bản copy đã xóa.” | Copies đã copy còn tồn tại | Retention, downstream evidence |
| “Backup encryption làm dữ liệu hoàn toàn ẩn danh.” | Decrypt/key và metadata vẫn liên kết | Classification và purpose controls |
| “Không cần quản trị test backups.” | Synthetic/prod-derived copies có risk | Inventory và TTL/test cleanup |

## 33. Checklist kỹ thuật triển khai Backup access

- [ ] Xác định asset/source, owner, purpose và data categories của mọi backup/snapshot/export.
- [ ] Label backup theo độ nhạy thật sự, không hạ classification vì file nén/mã hóa.
- [ ] Inventory backup chains, manifests, versions, regions, accounts, vendor copies và local media.
- [ ] Phân biệt data plane, control plane, key plane và audit plane.
- [ ] Liệt kê mọi action create/write/list/read/copy/share/decrypt/restore/delete/policy-manage.
- [ ] Có role-action matrix cho writer, monitor, restore, key admin, policy admin, auditor, cleanup.
- [ ] Kiểm tra **effective permissions**, bao gồm assume-role, delegated grants và admin paths.
- [ ] Không mặc định backup operator được read raw contents hoặc restore.
- [ ] Có least privilege cho backup writer; read/delete được tách nếu platform hỗ trợ.
- [ ] Backup reader/restore có purpose, approval và target scope.
- [ ] Có JIT/PAM/time-bound privilege cho restore dữ liệu rủi ro cao khi thích hợp.
- [ ] Có MFA/managed-device controls cho human operations theo risk.
- [ ] Key admin không tự cấp decrypt/read nếu policy yêu cầu separation of duties.
- [ ] KMS encrypt/decrypt/grant scopes gắn asset, environment và operation context.
- [ ] Không lưu key/secret trong backup logs, job configs, CI artifacts hoặc plaintext dump.
- [ ] Có key recovery/rotation/revocation và DR decrypt test, không phá key bất ngờ.
- [ ] Restore destination account/region/network được allowlist và xác minh bằng identity tin cậy.
- [ ] Không cho restore trực tiếp vào personal/dev/public environment ngoài workflow.
- [ ] Multi-tenant backups không được giao full plaintext cho một tenant analyst.
- [ ] Backup vault/resource policy chặn unapproved snapshot sharing/cross-account copies.
- [ ] Cross-region copies giữ data classification/access/evidence đúng scope.
- [ ] Có appropriate network/egress restrictions nhưng không coi subnet đủ thay API IAM.
- [ ] Immutability/versioning/retention locks được test thực tế theo platform.
- [ ] Không nhầm immutable với confidentiality.
- [ ] Có isolated/offsite recovery copies và bảo vệ khỏi prod admin compromise khi phù hợp.
- [ ] Có policy retention/hold/expiry cho backup, không giữ vô hạn mặc định.
- [ ] Người thay retention/immutability phải có approval và audit phù hợp.
- [ ] Có deletion ledger/correction/permission reconciliation trong restore workflow.
- [ ] Snapshot cũ không được tự phục hồi user/secret/record đã bị thu hồi/xóa.
- [ ] Có integrity checks và restore drill, không chỉ backup job success.
- [ ] Restored instances/volumes/tmp files có owner, permissions, TTL và cleanup.
- [ ] Không dùng production backup để debug/test theo mặc định; ưu tiên synthetic fixtures.
- [ ] Có test explicit deny đối với writer read/export/delete, monitor restore, wrong destination, key admin self-grant.
- [ ] Có test positive allow cho backup writer/approved restore để không phá DR.
- [ ] Test cross-tenant restore, cross-account copy và key scope.
- [ ] Test offboarded users/vendor identities, JIT expiry và stale grants.
- [ ] Kiểm tra CI/CD backup tokens, workload identity, pipeline logs và artifacts.
- [ ] Audit read/copy/share/decrypt/restore/delete/key/retention policy changes.
- [ ] Audit event không chứa raw backup bytes, secrets hoặc PII ngoài schema.
- [ ] Có alerts cho unauthorized copy/decrypt, role drift, policy tamper và unexpected restore.
- [ ] Security logs/catalog và bản sao audit có access/retention riêng.
- [ ] Có bảng verified, pending, unsupported và residual risks của từng control.
- [ ] Có runbook credential compromise, ransomware, lost key, failed restore và vendor offboarding.
- [ ] Revoke quyền không được hiểu là xóa mọi bản plaintext đã copy.
- [ ] Data map liên kết backup với nguồn, cache, search, event, archive, staging và bên nhận.
- [ ] Review thay đổi khi thêm tenant, data category, region, KMS key, provider, consumer hoặc role.
- [ ] Các metrics phân biệt RPO/RTO, IAM/access, integrity, privacy và deletion coverage.
- [ ] Không tuyên bố 100% chống rò rỉ, backup restore được trong mọi tình huống hoặc xóa hết copies khi thiếu evidence.

## 34. Tổng kết: backup chỉ an toàn khi cả quyền và vòng đời đều được quản trị

Có thể tóm tắt Backup access bằng sáu câu hỏi:

1. **What:** Snapshot/backup nào, chứa dữ liệu gì, nhãn/tenant/purpose nào?
2. **Who:** Principal nào có quyền trực tiếp hoặc gián tiếp create/read/copy/decrypt/restore/delete/manage key?
3. **Where:** Backup và các bản sao ở những vault/accounts/regions/media/vendor nào?
4. **How:** Kiểm soát IAM/JIT/SoD/encryption/key grants/immutability/approval có thực sự enforce?
5. **After restore:** Destination có cô lập, kiểm tra integrity, correction, deletion, access và cleanup không?
6. **Proof:** Denied-path tests, audit, restore drills, vendor/copy evidence và residual risk ra sao?

**Ghi nhớ:** **Backup access không phải một vai trò quản trị duy nhất hay một nút “Restore”.** Bảo vệ dữ liệu trong backup đòi **kiểm kê và phân loại bản sao, phân quyền theo action và trust boundary, tách writer/reader/restorer/key admin, kiểm soát chuỗi quyền IAM–KMS–destination, cấp quyền JIT theo case, bảo vệ immutability/retention, kiểm thử restore trong môi trường cô lập và đối chiếu deletion/permissions trước khi phục vụ lại**. Cùng lúc phải **giảm dữ liệu được thu, xuất, log và nhân bản ngay từ nguồn** để backup ít chứa thông tin ngoài mục đích hơn. Khi báo cáo, hãy nói rõ **những gì đã được kiểm chứng, những gì còn pending và những gì nền tảng không thể chứng minh**, thay vì dùng “backup encrypted” làm bằng chứng cho mọi loại an toàn.





