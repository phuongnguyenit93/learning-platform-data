# Privacy trong backup

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao **backup cũng là nơi xử lý và lưu trữ dữ liệu cá nhân**, không phải kho “ngoài phạm vi” quyền riêng tư chỉ vì người dùng không truy cập trực tiếp.
2. Phân biệt backup, snapshot, replica, archive, export, immutable backup và disaster recovery; xác định rủi ro riêng tư tại mỗi bản sao.
3. Lập bản đồ dữ liệu và **trust boundaries** cho đường tạo backup, truyền, mã hóa, lưu, sao chép xuyên vùng, quản lý khóa, khôi phục và hủy.
4. Áp dụng **data minimization, purpose limitation, storage limitation và access control** vào chính sách backup, đồng thời hiểu giới hạn thực tế của các yêu cầu xóa/chỉnh sửa dữ liệu trong bản sao lịch sử.
5. Thiết kế **encryption, key custody, separation of duties, privileged restore approval, isolated recovery environment, access audit và retention** theo mức độ nhạy cảm.
6. Phân tích đúng các xung đột giữa **immutable/WORM retention**, bảo vệ trước ransomware, yêu cầu khôi phục và quyền riêng tư; không khẳng định “đã mã hóa” đồng nghĩa “đã xóa”.
7. Thiết kế cơ chế **deletion tombstone, re-deletion/reconciliation sau restore**, ngăn dữ liệu đã xóa ở production bị hồi sinh sau disaster recovery.
8. Kiểm thử backup/restore bằng dữ liệu tổng hợp hoặc môi trường cách ly, đo RPO/RTO, thời hạn lưu, khả năng kiểm quyền và không rò rỉ PII qua log, artifact hay support tooling.
9. Ghi lại tradeoffs trong ADR và xây checklist review kiến trúc backup đáp ứng secure design, least privilege, defense in depth và privacy by design.

## 1. Tình huống: tài khoản đã xóa nhưng dữ liệu quay lại sau restore

Một dịch vụ SaaS cho phép người dùng xóa tài khoản và dữ liệu hồ sơ. Hệ thống production thực hiện:

```text
Ngày 01: user-17 yêu cầu xóa hồ sơ
Ngày 02: Production DB đã xóa profile và ảnh đại diện
Ngày 03: UI không còn hiển thị tài khoản
Ngày 07: Production DB gặp sự cố và được restore từ backup Ngày 00
Ngày 08: user-17, ảnh và địa chỉ email xuất hiện trở lại
```

Trong khi đó:

- Object storage chứa 12 phiên bản cũ của ảnh.
- Một bản backup được sao chép sang vùng địa lý khác theo cấu hình mặc định.
- Nhân viên support có thể tải toàn bộ backup để phục hồi một ticket đơn lẻ.
- Backup encryption key được chia sẻ với ứng dụng production.
- Backup cũ được giữ vô thời hạn vì “đĩa lưu trữ rẻ”.
- Đội kỹ thuật đánh dấu yêu cầu xóa dữ liệu là hoàn tất nhưng không có kế hoạch xử lý **các bản sao nằm ngoài production**.

Nhìn từ giao diện, dữ liệu đã biến mất. Nhìn từ vòng đời dữ liệu, nhiều bản sao vẫn tồn tại. Sau restore, **dữ liệu vốn không còn hợp lệ để sử dụng có thể quay lại** và tiếp tục được xử lý hoặc xuất ra ngoài.

> **Nguyên tắc:** Một hệ thống riêng tư không chỉ bảo vệ dữ liệu hiện đang phục vụ request. Nó phải quản lý **bản sao ở mọi giai đoạn**, đặc biệt khi backup được tạo, giữ, truy cập, khôi phục hoặc hết hạn.

Điều này **không mặc nhiên yêu cầu mọi bản backup phải xóa ngay từng record** trong mọi hoàn cảnh. Cách xử lý phụ thuộc thời hạn lưu đã được phê duyệt, nghĩa vụ pháp lý/hợp đồng, công nghệ lưu trữ và khả năng bảo đảm xóa. Nhưng hệ thống phải biết **dữ liệu nằm ở đâu, vì sao được giữ, ai được truy cập, khi nào hết hạn và cách ngăn dữ liệu không hợp lệ hồi sinh**.

## 2. Backup trong privacy by design là gì?

**Backup** là tập bản sao dữ liệu và trạng thái cần thiết để phục hồi hệ thống hoặc thông tin sau mất mát, sai sót, hỏng hóc hay tấn công. Dữ liệu backup có thể chứa dữ liệu cá nhân, bí mật doanh nghiệp, credentials, access logs và cả những record đã bị xóa khỏi production sau thời điểm backup.

**Privacy by design** yêu cầu xem xét rủi ro riêng tư ngay khi thiết kế luồng tạo và dùng backup, thay vì đợi sự cố hoặc yêu cầu xóa mới hỏi backup ở đâu.

### 2.1. Những khái niệm không tương đương

| Khái niệm | Mục đích | Lưu ý về riêng tư |
| --- | --- | --- |
| **Backup** | Khôi phục dữ liệu sau sự cố | Có thể giữ lịch sử dữ liệu đã xóa |
| **Snapshot** | Chụp trạng thái tại thời điểm | Có thể chứa PII, volume, metadata và secrets |
| **Incremental backup** | Chỉ lưu thay đổi từ mốc trước | Xóa một bản có thể phụ thuộc chain/phục hồi |
| **Replica** | Sao chép gần thời gian thực để availability | Xóa ở primary có thể lan sang replica; cũng có thể tồn tại bản lệch |
| **Archive** | Lưu trữ lâu dài theo mục đích | Retention có thể khác backup, không tự hợp pháp để giữ mãi |
| **Export** | Cung cấp dữ liệu cho một chủ thể/hệ thống | Thường có quyền truy cập khác, link tải và mục đích khác |
| **WORM/immutable backup** | Chống sửa/xóa trong thời hạn nhất định | Có thể tạo xung đột với yêu cầu hủy sớm |
| **Disaster recovery (DR)** | Phục hồi dịch vụ khi sự cố nghiêm trọng | Có thể làm sống lại dữ liệu/role/secret/policy cũ |
| **Restore test copy** | Kiểm tra backup có phục hồi được không | Là một bản sao mới, cần bảo vệ và xóa theo kế hoạch |

**Replication không thay backup.** Một lỗi xóa logic hoặc ransomware có thể được replicate rất nhanh. **Backup không tự đảm bảo privacy.** Một bản sao dùng để phục hồi nhưng cho mọi developer tải về vẫn là nguồn rò rỉ nghiêm trọng.

### 2.2. Những thuộc tính phải đánh giá riêng

- **Confidentiality:** chỉ người/workload có thẩm quyền mới đọc được dữ liệu backup.
- **Integrity:** bản backup không bị sửa hoặc giả mạo ngoài policy.
- **Availability/recoverability:** phục hồi được trong mục tiêu vận hành.
- **Retention/storage limitation:** giữ đúng thời hạn/mục đích được duyệt.
- **Data minimization:** không sao lưu dữ liệu không cần phục hồi.
- **Purpose limitation:** bản backup không bị đem dùng tùy tiện cho analytics/marketing/dev.
- **Geographic/vendor constraints:** biết nơi lưu, xử lý, phục hồi và bên có thể truy cập.
- **Erasure/correction handling:** quy trình xử lý yêu cầu hợp lệ trong production và bản sao.
- **Auditability:** việc tạo, đọc, giải mã, restore, export và xóa backup được giám sát.

Một backup **mã hóa rất mạnh** nhưng không có hạn xóa hoặc có khóa giải mã cho mọi kỹ sư **không đáp ứng** mọi mục tiêu trên.

### 2.3. Phạm vi bài học

Bài tập trung vào **quyết định kiến trúc và ranh giới tin cậy** của backup trong hệ thống nhiều tenant. Những điều luật, mức retention bắt buộc hoặc cơ chế erasure cụ thể phải được xác nhận bởi bộ phận pháp lý/compliance và chính sách tổ chức; đây không phải kết luận pháp lý cho mọi quốc gia hay ngành.

## 3. Threat model: ai có thể làm lộ hoặc hồi sinh dữ liệu?

### 3.1. Tài sản cần bảo vệ

- Dữ liệu định danh: tên, email, số điện thoại, địa chỉ, ID nội bộ.
- Nội dung do người dùng tải lên: ảnh, tài liệu, âm thanh, video.
- Dữ liệu nhạy cảm theo nghiệp vụ: tài chính, sức khỏe, hợp đồng, lịch sử hành vi.
- Credentials: session secrets, access tokens, API keys, private keys, backup encryption keys.
- Audit, logs, data lineage, object metadata và search indexes có thể gắn với người dùng.
- Dữ liệu tenant khác nằm chung trong full-database snapshot.
- **Privacy state**: yêu cầu xóa, legal hold, consent withdrawal, retention decisions, opt-out status.

### 3.2. Đối thủ và sai sót

| Nguồn rủi ro | Khả năng | Tác động |
| --- | --- | --- |
| Compromised app service | Đọc/tạo backup hoặc dùng credentials gắn vào process | Lộ toàn bộ dữ liệu ngoài scope nghiệp vụ |
| Backup operator quá quyền | Tạo restore vào nơi tự chọn | Sao chép PII ra dev/test |
| Cloud/IAM administrator | Sửa storage policy, KMS grants, replication | Bỏ hạn chế đọc/xóa/địa lý |
| Insider/support account | Tải backup để xử lý một ticket | Vượt nguyên tắc tối thiểu hóa |
| Attacker chiếm CI/CD | Nhúng backup credentials vào pipeline | Trích xuất dữ liệu qua build artifacts |
| Third-party provider/subprocessor | Lưu/truy cập bản sao theo hợp đồng | Cross-border, retention và access risks |
| Ransomware attacker | Mã hóa/xóa production và có thể cả backups | Mất availability, ép dùng bản sao cũ |
| Developer thiếu sandbox | Restore production snapshot vào laptop | Data leakage qua máy cá nhân |
| Lỗi automation | Backup được giữ mãi, xóa nhầm key | Mất privacy hoặc không thể restore |
| Operator DR | Restore snapshot trước khi user xóa dữ liệu | Reappearance của records và grants |
| Metadata leakage | Log backup paths/URLs/chủ sở hữu | Tiết lộ identity/tenant/location |

### 3.3. Trust boundaries

```mermaid
flowchart TB
    USER["User / privacy request"]
    PROD["Production app<br/>AuthN + AuthZ"]
    DB[("Production DB / object store")]
    PLAN["Backup controller<br/>separate workload identity"]
    KMS["Key service<br/>controlled decrypt grants"]
    VAULT[("Protected backup vault<br/>encryption + retention")]
    GEO[("Second region / account<br/>approved geography")]
    DR["Isolated restore environment"]
    GATE["Privacy re-application gate<br/>deletion + policy replay"]
    SERVE["Production promote / serve"]
    AUD[("Security audit + alerts")]
    USER --> PROD
    PROD --> DB
    DB --> PLAN
    PLAN --> KMS
    PLAN --> VAULT
    VAULT --> GEO
    VAULT --> DR
    KMS --> DR
    DR --> GATE
    GATE --> SERVE
    PLAN -. "operations audit" .-> AUD
    DR -. "restore audit" .-> AUD
    GATE -. "verification evidence" .-> AUD
```

Mũi tên tới vault/DR là **đường xử lý có điều kiện**. Không nên cho application runtime có quyền trực tiếp `List/Read/Delete all backups`. Bản sao DR không được kết nối production hoặc mở quyền user cho tới khi các chính sách được tái áp dụng và kiểm chứng.

### 3.4. Câu hỏi thiết kế cần trả lời

1. Backup chứa chính xác những datasets, loại PII, secrets và tenant nào?
2. Ai khởi tạo backup? Ai có thể đổi retention? Ai có thể **decrypt hoặc restore**?
3. Backup được mã hóa bằng khóa nào, ai có quyền cấp quyền giải mã?
4. Metadata nào về tên file, đường dẫn, tenant, owner vẫn lộ dù payload encrypted?
5. Các region/account/provider/contractors nào đang giữ bản sao?
6. Có bản copy trên laptop, CI cache, ticket attachment, dev environment hoặc test artifact không?
7. Điều gì xảy ra khi user yêu cầu xóa và khi snapshot cũ được restore?
8. Có mục đích khác ngoài disaster recovery đang sử dụng backup không?
9. Quyền đọc bản sao **có rộng hơn** quyền đọc production không?
10. Có proof về deletion/expiry, restore drill và audit của các thao tác đặc quyền không?

## 4. Data inventory và bản đồ tất cả bản sao

### 4.1. Không thể bảo vệ thứ bạn không biết đang tồn tại

Một application có thể có:

```text
Primary relational DB
  ├── automated full backup
  ├── incremental transaction/WAL backups
  ├── point-in-time recovery archive
  ├── read replicas
  ├── staging restore snapshots
  └── exported SQL dumps for support

Object storage
  ├── object versions
  ├── replication to second region
  ├── archived previous versions
  └── temporary multipart uploads

Additional surfaces
  ├── search indices / analytics warehouse
  ├── message queues and dead-letter queues
  ├── observability logs/traces
  ├── CI artifacts and local test fixtures
  └── provider and partner-managed copies
```

Không phải mọi thành phần trên đều là backup theo định nghĩa sản phẩm, nhưng **đều có thể giữ dữ liệu cá nhân sau khi production xóa**. Data inventory cần bao gồm backup lẫn các bản sao dẫn xuất.

### 4.2. Metadata tối thiểu cho một backup dataset

| Thuộc tính | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Dataset owner | Identity Team | Có người chịu trách nhiệm |
| Classification | Confidential/PII | Kiểm quyền, lưu và transfer |
| Content scope | Profile DB, tenant-aware rows | Hiểu khả năng selective restore |
| Backup purpose | Disaster recovery | Không tự dùng để analytics |
| Backup method | Encrypted snapshots + PITR | Phân biệt retention/chain |
| Frequency | Theo mục tiêu RPO đã phê duyệt | Đánh giá volume và điểm khôi phục |
| Retention | Policy class có thời hạn | Biết lúc hết hạn/hủy |
| Storage locations | Approved region/account/provider | Residency và vendor risk |
| Key custody | KMS key ID + IAM grant policy | Ai có thể decrypt |
| Restore permission | DR role + approval | Không phải mọi developer |
| Deletion handling | Tombstone/replay + expiry | Không hồi sinh user data |
| Audit coverage | Create, list, decrypt, restore, delete | Phát hiện lạm dụng |
| Verification | Integrity + recovery drill | Bản sao thật sự dùng được |

### 4.3. Classification trước khi sao lưu

Một bảng có thể gồm thông tin công khai và các cột cực nhạy cảm. Đừng cho rằng vì toàn bộ DB nằm trong một cluster thì mọi dữ liệu cần **cùng retention, địa lý hoặc nhóm đọc**. Có thể phân vùng datasets hoặc các vaults theo class phù hợp, nhưng phải đánh giá thêm chi phí phục hồi, transaction consistency và nguy cơ bỏ sót.

### 4.4. Data lineage và người chịu trách nhiệm

Một bản backup được sao chép sang tổ chức khác cần liên kết lineage:

```text
source dataset
  -> backup job ID
  -> encrypted object/snapshot IDs
  -> replication destination
  -> restore job/test environment
  -> expiry/deletion evidence
```

Lineage phải được cập nhật bởi **verified control-plane events**; không chỉ ghi tên file tự do do người dùng chọn. Catalog bản sao cũng nhạy cảm vì nó tiết lộ nơi chứa dữ liệu quan trọng.

## 5. Data minimization: giảm lượng PII đi vào backup

### 5.1. Sao lưu đủ để phục hồi, không nhất thiết “mọi byte”

Một backup tốt phải đủ để đạt recovery objectives. Tuy nhiên:

- Debug logs chứa token có thể không cần được giữ 1 năm.
- Cache rebuildable từ nguồn chính có thể không cần bản backup riêng.
- Temporary uploads, expired sessions, transient message bodies có thể loại khỏi dữ liệu sao lưu nếu không cần recovery.
- Search index có thể rebuild, nhưng **cần đánh giá chi phí/thời gian và các data residency issues** trước khi loại.
- Application configuration có secrets nên được sao lưu qua secret-management workflow bảo vệ riêng, không copy plaintext vào archive chung.

**Không tự loại dữ liệu chỉ vì “đỡ nhạy cảm”** nếu điều đó phá RPO/RTO hoặc làm không thể khôi phục tính toàn vẹn nghiệp vụ. Data minimization là một quyết định dựa trên yêu cầu phục hồi có kiểm chứng.

### 5.2. Tách các lớp dữ liệu có vòng đời khác nhau

Ví dụ:

```text
Customer account core    -> Backup class A, encrypted, short-to-medium retention
Business ledger          -> Backup class B, retention per approved obligations
Ephemeral session cache  -> Prefer regeneration/short lifespan
Audit security evidence  -> Separate retention/integrity/key policy
User media/attachments   -> Object-version/lifecycle policy by classification
Analytics derived views  -> Rebuild if requirements allow
```

Mốc thời gian cụ thể **không nên lấy mặc định** từ một ví dụ; phải theo quyết định của owner và yêu cầu áp dụng.

### 5.3. Data at rest khác backup metadata

Ngay cả khi bản backup được encrypted, metadata tên snapshot như `patient-hiv-list-region-X-2026` có thể gây lộ dữ liệu. Đặt tên backup bằng **opaque IDs**; lưu mapping nhạy cảm trong catalog được phân quyền và kiểm toán.

### 5.4. Không dùng backup production để “có dữ liệu thật” cho development

Đem snapshot production vào laptop/staging có thể nhân bản PII sang môi trường ít bảo vệ. Ưu tiên:

1. **Synthetic data** được thiết kế cho test cases.
2. Bộ dữ liệu đã ẩn danh thực chất khi được đánh giá là phù hợp (không chỉ che tên).
3. Nếu buộc dùng dữ liệu thật theo approval, môi trường **cách ly, minimal scope, encrypted, audited, TTL**, không có outbound egress tùy ý.

**Pseudonymization không phải anonymization.** Nếu dữ liệu vẫn có thể liên kết lại tới cá nhân, nó vẫn cần các biện pháp bảo vệ.

## 6. Privacy requirements và mục đích sử dụng backup

### 6.1. Purpose limitation

Backup được tạo để phục hồi dịch vụ. Một developer muốn phân tích hành vi khách hàng bằng cách tải backup không mặc nhiên có quyền vì “đó là bản sao của dữ liệu công ty”.

Cần phân biệt:

- **Backup administrator:** vận hành tạo, giám sát, phục hồi kỹ thuật.
- **Data owner:** quyết định dữ liệu và mục đích được xử lý.
- **Privacy/security owner:** kiểm quyền, retention, deletion và điều kiện truy cập.
- **Incident responder:** truy cập đặc quyền trong case được kiểm chứng.
- **Analytics team:** không tự có quyền dùng backup thô làm dataset.

### 6.2. Storage limitation và exception

Một backup có thể cần lưu qua một số chu kỳ để phục hồi và đáp ứng nghĩa vụ hợp lệ. Nhưng “backup để phòng khi cần” **không phải lý do tự động giữ mọi bản sao vô thời hạn**.

Chính sách nên xác định:

1. Mục đích phục hồi/giữ chứng cứ cụ thể.
2. Thời hạn theo loại dữ liệu/backup.
3. Retention start/end, các lớp full/incremental/PITR.
4. Vùng/nhà cung cấp lưu trữ và các bản sao.
5. Quy trình gia hạn/legal hold có thẩm quyền.
6. Hủy hoặc vô hiệu hóa quyền truy cập khi hết hạn.
7. Bằng chứng thực thi lifecycle và kiểm định định kỳ.

### 6.3. Quyền yêu cầu dữ liệu không có một đáp án kỹ thuật chung

Các yêu cầu xem/xóa/chỉnh sửa/giới hạn xử lý dữ liệu có thể chịu các ngoại lệ và thời hạn theo luật, hợp đồng hoặc quy chế ngành cụ thể. Không khẳng định **mọi yêu cầu xóa buộc xóa ngay từng byte trong mọi immutable backup**, cũng không khẳng định backup luôn được miễn trừ.

Thiết kế khả thi thường kết hợp:

- Xóa/giới hạn xử lý dữ liệu từ **active production** đúng yêu cầu.
- Không dùng bản backup có dữ liệu cũ cho mục đích bình thường.
- Thời hạn backup **ngắn và có căn cứ** khi không thể chỉnh từng record.
- **Re-deletion/reconciliation khi restore**, bảo vệ trạng thái quyền riêng tư mới.
- Cơ chế hủy an toàn khi hết hạn và tài liệu hóa các giới hạn.

Quyết định cụ thể phải do tổ chức xác nhận áp dụng pháp lý/compliance; kỹ thuật cần cung cấp khả năng thực thi và evidence.

## 7. Backup lifecycle: tạo, kiểm chứng, lưu, phục hồi và hết hạn

### 7.1. Vòng đời tham chiếu

```mermaid
stateDiagram-v2
    [*] --> PLANNED: Classified backup policy
    PLANNED --> CREATING: Scheduled/approved operation
    CREATING --> FAILED: Backup operation failed
    CREATING --> VERIFYING: Snapshot persisted
    VERIFYING --> ACTIVE: Integrity + metadata checks pass
    VERIFYING --> QUARANTINED: Integrity/policy validation fails
    ACTIVE --> REPLICATING: Approved replication
    REPLICATING --> ACTIVE: Replica verified
    ACTIVE --> RESTORE_REQUESTED: Authorized disaster recovery
    RESTORE_REQUESTED --> RESTORE_ISOLATED: Grant + approval
    RESTORE_ISOLATED --> PRIVACY_RECONCILE: Recover into quarantine
    PRIVACY_RECONCILE --> ACTIVE: Restore complete, backup still retained
    ACTIVE --> EXPIRY_ELIGIBLE: Retention elapsed, no valid hold
    EXPIRY_ELIGIBLE --> DELETION_PENDING: Authorized lifecycle
    DELETION_PENDING --> DESTROYED: Deletion evidence + reconciliation
    QUARANTINED --> DELETION_PENDING: Approved remediation
    FAILED --> [*]
    DESTROYED --> [*]
```

Đây là **mô hình khái niệm**. Một backup thực có thể bị giữ do legal hold, phụ thuộc incremental chain, hoặc cần phục hồi nhiều lần. Trạng thái “destroyed” phải nêu **phạm vi**: object, replicas, versions, keys, metadata và provider copies nào đã được xử lý; không tự khẳng định mọi bit đã biến mất khỏi toàn thế giới.

### 7.2. Create không đồng nghĩa complete

Một backup job kết thúc với HTTP 200 nhưng:

- Chỉ sao lưu DB, bỏ qua object attachments.
- Missing một số transaction log cần cho PITR.
- Có một file snapshot nhưng checksum không khớp.
- Encryption metadata không chứa key version.
- Replication chưa hoàn thành.
- Không restore thử nên chưa biết backup có dùng được không.

Vì vậy **backup created** và **backup recoverable** là hai sự kiện. Mỗi class cần validation và restore drill theo rủi ro.

### 7.3. Restore cũng tạo dữ liệu mới

Một restore vào staging là **một bản sao bổ sung** cần:

- Owner/environment ID, mục đích và approval.
- Thời hạn tự xóa, scope truy cập và network egress.
- Quyền giải mã tối thiểu và logging của thao tác.
- Chính sách privacy reapplication trước khi dùng/serve.
- Cleanup snapshots, temp volumes, copied objects, exports và caches.

Restore test copy để quên nhiều tháng có thể nguy hiểm hơn backup chính vì môi trường test thường ít giám sát.

### 7.4. Backup job state phải trung thực

```text
REQUESTED
  -> AUTHORIZED
  -> SNAPSHOTTING
  -> ENCRYPTING / UPLOADING
  -> PERSISTED
  -> INTEGRITY_VERIFIED
  -> RESTORE_TESTED (periodic evidence, not every run)

FAILED / UNKNOWN:
  -> no false "backup protected" claim
  -> alert and retry with bounded scope
```

Khi một tác vụ ghi dữ liệu thất bại hoặc unknown, đừng tự đánh dấu backup thành công chỉ để dashboard xanh.

## 8. Retention policy: giữ đủ phục hồi nhưng không giữ vô hạn

### 8.1. Phân biệt RPO, RTO và retention

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa mục tiêu theo thời gian trong tình huống phục hồi.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để phục hồi chức năng.
- **Retention:** khoảng thời gian/các phiên bản backup được giữ trước khi đủ điều kiện hủy.

Ba đại lượng liên quan nhưng không thay nhau. Một hệ thống giữ mỗi ngày một backup trong 2 năm không nhất thiết có **RPO 1 phút**; một hệ thống snapshot mỗi phút không có nghĩa phải giữ toàn bộ trong nhiều năm.

### 8.2. Minh họa tính toán vòng lưu

Giả sử:

```text
Full backup: mỗi 7 ngày
Incremental: mỗi ngày
Point-in-time logs: giữ theo cửa sổ phục hồi ngắn hơn
Retention class: được policy owner xác định
Cross-region replica: phải tuân cùng mục đích và giới hạn địa lý
```

Khi hủy một full backup có incremental descendants, restore chain có thể bị phá. Lifecycle cần hiểu **dependency graph** và có cơ chế roll-up/synthetic full khi công nghệ hỗ trợ, thay vì xóa tùy ý rồi coi archive vẫn recoverable.

### 8.3. Những vùng dữ liệu thường bị quên

- Previous object versions còn sau khi key hiện hành đã bị xóa.
- Multipart upload bỏ dở.
- Transaction logs/WAL/binlogs hoặc PITR segments.
- Provider-managed automatic snapshots.
- Secondary backup copies trong recovery account.
- Backup manifests/index/catalog chứa user identifiers.
- Test-restored volumes và container snapshots.
- Offline backup media/tape và escrowed exports.
- DLQ/retry payload chứa event/PII.

**Retention thực tế** là thời hạn dài nhất ở mọi đường bản sao có liên quan, trừ trường hợp khác được pháp lý/chính sách cho phép với mục đích riêng.

### 8.4. Retention và legal hold

Legal hold có thể tạm ngăn hủy bản sao phục vụ nghĩa vụ được xác định. Nó cần:

1. Một **authority và case/reference** hợp lệ.
2. Phạm vi dữ liệu/bản sao được giữ.
3. Quy trình review/expire/release.
4. Tách người bị điều tra khỏi người thay hold nếu threat model yêu cầu.
5. Audit lý do, thời hạn và những lần thay đổi.

Không dùng một cờ `legalHold=true` do application user gửi làm lý do lưu PII vô hạn; cũng không cho workflow tự động xóa dữ liệu đang chịu một hold hợp lệ.

### 8.5. Policy-as-code cho lifecycle

Một policy nên là **đầu vào có version** cho backup automation, không phải wiki không ai đọc:

```yaml
# Ví dụ contract nội bộ, không phải cú pháp của cloud provider.
backupClass: pii-customer-profile
policyVersion: 4
purpose: disaster-recovery
classification: restricted
allowedStorageRegions:
  - approved-region-A
retention:
  days: 35
  legalHoldOverride: managed-by-privacy-team
encryption:
  required: true
  keyPolicyRef: privacy-backup-key-policy-v4
restore:
  requiresApproval: true
  environment: isolated-recovery
  privacyReconciliationRequired: true
  autoExpireTestCopiesHours: 24
```

**Các con số chỉ minh họa**. Retention/region và thời gian môi trường test phải được owner phê duyệt; YAML này tự nó **không enforce** gì nếu controller không xác thực và áp dụng chính sách.

### 8.6. Xác minh chứ không chỉ cấu hình

Kiểm một lần rằng lifecycle rule tồn tại là chưa đủ. Cần kiểm:

- Bản sao đã hết hạn có bị xóa đúng không?
- Replicas/versions có cùng giới hạn không?
- Có objects bị giữ quá hạn do lỗi job, permissions hoặc policy drift không?
- Backup vừa hết hạn nhưng vẫn trong legal hold hợp lệ có được giữ đúng không?
- Có thể phục hồi từ backup còn nằm trong retention không?
- Có control-plane audit khi admin đổi retention hoặc tắt lifecycle không?

## 9. Encryption: giảm nguy cơ lộ dữ liệu, không thay retention

### 9.1. Mã hóa khi lưu và truyền

Một pipeline backup nên bảo vệ:

1. **In transit:** authenticated transport phù hợp giữa DB/agent/vault/replica.
2. **At rest:** encryption cho snapshots, object versions, metadata nhạy cảm nếu công cụ hỗ trợ.
3. **During restore:** decrypted plaintext chỉ tồn tại trong boundary có chủ đích, với access/egress giới hạn.
4. **Temporary files:** không để plaintext SQL dump trên ephemeral disk/log hoặc máy cá nhân.
5. **Key management:** ai có thể decrypt, rotate, revoke và điều gì xảy ra nếu key không còn.

TLS giữa production và vault không giúp gì nếu một engineer có thể chạy `backup download + kms decrypt` từ laptop không kiểm soát.

### 9.2. Envelope encryption mô hình khái niệm

```mermaid
flowchart LR
    DATA["Backup data"]
    DEK["Random data encryption key (DEK)"]
    ENC["Encrypt backup using DEK"]
    KEK["KMS/HSM-protected wrapping key (KEK)"]
    WRAP["Wrap DEK under KEK"]
    B[("Encrypted backup + wrapped DEK")]
    POLICY["Identity + key use policy"]

    DATA --> ENC
    DEK --> ENC
    DEK --> WRAP
    KEK --> WRAP
    POLICY --> KEK
    ENC --> B
    WRAP --> B
```

**Envelope encryption** có thể giúp quản lý keys và rotation; nó không tự chứng minh key custody an toàn hoặc erase hoàn toàn. Thực hiện thuật toán/nonce/authentication/tag phải dựa vào thư viện và chế độ mã hóa được phê duyệt, không tự viết crypto.

### 9.3. Encryption key scope ảnh hưởng blast radius

| Phương án | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- |
| Một key dùng mọi backup | Đơn giản | Lộ key ảnh hưởng nhiều datasets/tenants |
| Key theo môi trường | Tách prod/test | Cần quản trị nhiều keys, test restore |
| Key theo class/tenant | Giảm blast radius, hỗ trợ chọn lọc | Chi phí và độ phức tạp rotation/recovery tăng |
| Key theo object/batch | Phân tách mạnh hơn theo đơn vị | Metadata/catalog/key lifecycle phức tạp |
| Customer-managed key | Một số trường hợp cung cấp kiểm soát tốt hơn | Contract/provider behavior và khả năng restore phụ thuộc custody |

Không có lựa chọn “key per user” mặc định tối ưu mọi backup: DB pages, WAL và incremental chains có thể chứa dữ liệu xen kẽ nhiều người, làm erasure theo key kém hiệu quả nếu không thiết kế phân vùng từ đầu.

### 9.4. Separation of duties cho keys

Người có quyền **tạo backup** không nhất thiết cần quyền **giải mã và đọc mọi PII**. Người có quyền **restore test** không nhất thiết được tạo public endpoint hay cấp quyền export bản dữ liệu được restore.

Một kiến trúc có thể tách:

```text
backup-job-writer:
  can create backup in approved vault
  cannot list/decrypt arbitrary historical backups

backup-restore-operator:
  can request restore to approved isolated target
  requires JIT grant/approval for decrypt
  cannot change retention/keys independently

privacy-security-reviewer:
  can inspect authorization/evidence
  cannot unilaterally download all data

key-admin:
  manages key lifecycle under SoD
  does not automatically receive PII read access
```

Quyền hiệu lực phải kiểm cả IAM inheritance, KMS grants, service identities, emergency roles và CI/CD.

### 9.5. Crypto-shredding có giới hạn

**Crypto-shredding** là làm ciphertext không còn giải mã được bằng cách hủy khóa cần thiết, với giả định khóa không còn ở nơi nào khác và không còn plaintext copies. Nhưng:

- Nếu backup dùng **shared DEK/KEK** cho nhiều users, hủy key của một người có thể phá khả năng khôi phục dữ liệu người khác.
- Nếu raw plaintext xuất hiện ở bản sao khác, key deletion không xóa nó.
- Nếu key có bản sao/escrow hoặc plaintext nằm trong cache, tuyên bố xóa hoàn toàn có thể sai.
- Nếu key bị xóa ngoài ý muốn, backup có thể mất khả năng phục hồi dù dữ liệu vẫn còn ciphertext.

Vì vậy không viết `deleteKmsKey(userId)` như giải pháp chung cho quyền xóa dữ liệu trong một full DB backup. Chỉ áp dụng khi **data/key partitioning, key custody, copies và restore semantics** chứng minh phù hợp.

### 9.6. Rotation không được phá restore lịch sử

Rotation key có thể tạo key versions mới, nhưng backup cũ có thể cần unwrap bằng key lịch sử hoặc quy trình rewrap. Test:

- Backup được tạo trước rotation vẫn restore được trong retention.
- Phân quyền không mở rộng ngoài dự kiến sau rotation.
- Key versions cần thiết còn đúng thời hạn.
- Retired/deleted keys không làm mất khả năng đọc những bản còn phải giữ.
- Mọi lần decrypt được audit đúng principal/purpose.

## 10. Least privilege cho backup và restore

### 10.1. Backup API là một chức năng cực kỳ nhạy cảm

Một quyền `CreateBackup` có thể ít nhạy cảm hơn `RestoreToExternalAccount` hoặc `ReadPlaintextSnapshot`, nhưng còn tùy nền tảng: một “create backup” cho phép export object ra bucket do attacker chọn có thể tương đương **data exfiltration**.

Phải review **API behavior và destination policy**, không chỉ tên permission.

### 10.2. Phân tách các thao tác

| Action | Principal phù hợp | Kiểm soát bổ sung |
| --- | --- | --- |
| Schedule backup | Backup controller | Approved dataset/policy, no arbitrary destination |
| Read backup metadata | Ops/security reader | Scope, không lộ PII trong name/path |
| Change retention | Security/privacy policy role | SoD, approval, audit |
| Change replication region | Data owner + privacy/security review | Residency/vendor validation |
| Download/decrypt | Narrow restore job identity | JIT, approved environment, MFA/approval |
| Restore production | Incident DR role | Case ID, isolation, privacy reconciliation |
| Restore into staging | Dedicated test role | Synthetic/masked data ưu tiên |
| Delete expired backup | Controlled lifecycle role | Verify retention/hold/dependency |
| Remove legal hold | Separate authority | Review, protected audit |
| Modify KMS grants | Key admin | Approval + independent audit |

### 10.3. Một principal có quyền read mọi backup là điểm tập trung rủi ro

Nếu automation chạy `BackupAdmin` cho cả ứng dụng và CI pipeline, một compromise đơn lẻ có thể đọc thông tin của mọi tenant, kể cả những tenants app runtime thường không được truy cập. Hãy tách **backup write plane** và **restore/decrypt plane**, hạn chế audience và target environments.

### 10.4. Privileged restore không đồng nghĩa business authorization

Một SRE được phép khôi phục hệ thống có thể cần đọc nhiều dữ liệu hơn user thông thường, nhưng quyền đó không biến SRE thành người được phép xem toàn bộ hồ sơ cá nhân cho mục đích khác. Cần chỉ cho thao tác **restore tới môi trường kiểm soát** và tách “restore ability” khỏi “interactive data browsing”.

### 10.5. Không lấy network private làm đủ tin cậy

Một backup vault trong private subnet vẫn có thể bị truy cập bởi compromised workload có network path và credentials. Cần:

- IAM/ABAC theo principal và dataset scope.
- Encryption key authorization độc lập.
- Endpoint/service access policy, egress controls.
- Audit của những thao tác đọc/restore/decrypt.
- Recovery environment isolation.

### 10.6. Identity propagation trong restore job

Một restore request có:

```text
initiator    = verified-sre-12
approver     = security-owner-4
executor     = backup-restore-worker-prod
incidentId   = incident-901
datasetClass = restricted-customer-profile
target       = isolated-dr-env-7
purpose      = restore-test
expiresAt    = bounded deadline
```

Worker chỉ được chạy nếu approval/grant có issuer, scope, audience, TTL và state hợp lệ; không tin `approved=true` trong queue payload.

## 11. Bảo vệ môi trường restore: giai đoạn nguy hiểm nhất

### 11.1. Vì sao restore thường tạo lỗ hổng?

Trong production, dữ liệu có thể được bảo vệ bởi API authorization, tenant isolation, encryption và DLP. Khi restore một full database thành máy dev/test, nhiều lớp đó **có thể không tồn tại hoặc không được cấu hình tương đương**. Tài liệu và credentials cũ cũng có thể phục hồi vào môi trường mới.

### 11.2. Môi trường quarantine trước khi promote

```mermaid
flowchart TD
    REQ["Restore request + purpose/case"]
    AUTH{"Authorized scope,<br/>target, approval?"}
    DENY["Reject + audit"]
    SNAP["Select verified backup<br/>and key version"]
    ISO["Isolated restore sandbox<br/>network/egress blocked"]
    PRIV["Reapply current privacy state<br/>delete/tombstone/retention"]
    SEC["Reapply current security state<br/>IAM/secrets/policy"]
    VERIFY["Integrity + data validation<br/>security/privacy checks"]
    PROMOTE{"Authorized promotion?"}
    LIVE["Controlled production promotion"]
    DESTROY["Cleanup temp copies + audit"]
    REQ --> AUTH
    AUTH -->|"No"| DENY
    AUTH -->|"Yes"| SNAP
    SNAP --> ISO
    ISO --> PRIV
    PRIV --> SEC
    SEC --> VERIFY
    VERIFY --> PROMOTE
    PROMOTE -->|"Approved"| LIVE
    PROMOTE -->|"Rejected/test only"| DESTROY
```

Với DR cần RTO thấp, có thể tự động hóa các cổng kiểm; không bỏ privacy reconciliation chỉ vì quá trình phục hồi khẩn.

### 11.3. Network isolation và egress

Restore sandbox cần:

- Không được công khai endpoint theo mặc định.
- Chặn outbound email, payments, webhooks và provider callbacks tránh tác động thật.
- Restrict access tới internal production networks/tenant APIs.
- Chỉ dùng secrets/credentials được provision cho DR, không mặc nhiên phục hồi secret cũ.
- Hạn chế copy data từ sandbox sang laptop/other accounts.
- Có TTL/cleanup và activity audit.

Một bảng `users` được restore có thể có email thật. Nếu worker trong sandbox chạy scheduled notification, người dùng thật có thể nhận email giả hoặc dữ liệu bị gửi ra ngoài — đây vừa là privacy issue vừa là operational incident.

### 11.4. Database có thể chứa role/ACL cũ

Restore không chỉ hồi sinh PII; nó có thể hồi sinh:

- User đã bị xóa/khóa.
- Sessions/tokens cũ.
- Admin grants đã revoke.
- Consent/opt-out chưa áp dụng.
- Webhook credentials đã rotated.
- DLP/policy configurations lỗi thời.

Phải áp dụng **current authoritative security/privacy state** ở ranh giới thích hợp. Không tin snapshot backup phản ánh đúng chính sách hiện tại.

### 11.5. Restore test với dữ liệu tổng hợp

Nếu mục tiêu chỉ là kiểm automation/schema/integrity, ưu tiên synthetic/test-specific backups. Chỉ dùng production PII khi cần chứng minh recovery thật mà không có lựa chọn khác phù hợp, với approval, sandbox isolation, masking nếu khả thi, access audit và cleanup.

### 11.6. Restore validation là tiêu chí thực thi

Một bản backup “có thể restore” nhưng sau restore:

- PII đã xóa quay lại.
- Admin quyền cũ hoạt động trở lại.
- Object links cũ còn public.
- App gọi payment provider thật.
- Hệ thống không biết key version để decrypt.

thì chưa đạt **privacy-safe recovery**. Test phải kiểm đúng các bất biến sau phục hồi.

## 12. Privacy và xóa dữ liệu: đừng để backup hồi sinh record

### 12.1. Vấn đề thời gian

```text
T0: Backup snapshot S0 chứa user-17
T1: User yêu cầu xóa theo policy hợp lệ
T2: Production đã xóa user-17 và xử lý các derived copies
T3: Snapshot S0 vẫn nằm trong retention phục hồi
T4: Disaster xảy ra
T5: Restore S0 -> user-17 trở lại nếu không có re-deletion
```

Không nên định nghĩa “xóa hoàn tất” chỉ bằng trạng thái của một bảng production. Cần một **record của deletion intent/completion** đáng tin và một cơ chế đảm bảo restore không làm mất các thay đổi privacy xảy ra sau snapshot.

### 12.2. Deletion ledger/tombstone — dữ liệu tối thiểu

Một **privacy deletion ledger** có thể chứa:

```json
{
  "subjectRef": "subject-opaque-17",
  "requestId": "privacy-request-901",
  "requestType": "ERASURE",
  "effectiveAt": "2026-12-03T04:00:00Z",
  "scopeVersion": 3,
  "dataClasses": ["profile", "user-media"],
  "legalBasisDecisionRef": "review-144",
  "status": "APPLIED_TO_ACTIVE_DATA",
  "ledgerSequence": 9011
}
```

Đây là **schema khái niệm**, không có ý nghĩa pháp lý chung. Ledger nên giữ **ít PII nhất có thể** để phục vụ đối chiếu; một opaque ID vẫn có thể là dữ liệu cá nhân nếu liên kết được tới người. Ledger phải được bảo vệ khỏi rollback cùng backup, unauthorized edits và retention vô hạn.

### 12.3. Giao thức re-deletion khi restore

```text
1. Restore snapshot vào môi trường cách ly, chưa cho phục vụ traffic.
2. Đọc trusted privacy-deletion ledger có high-water mark
   ngoài cùng blast radius với snapshot cũ.
3. Xác định cutoff/time/version của snapshot được restore.
4. Đối chiếu các deletion/correction/restriction requests
   hợp lệ sau cutoff, kể cả pending outcomes.
5. Áp dụng lại xóa, obfuscation, access restrictions,
   consent withdrawals và retention policies tùy scope.
6. Tái xây derived indexes/caches và revoke old access links/grants.
7. Verify không còn các subjects/records không hợp lệ theo policy.
8. Ghi audit và phê duyệt mới được promote/serve.
```

**Điều kiện sống còn:** ledger phải tồn tại và **có tính cập nhật hơn** snapshot được restore. Nếu ledger nằm cùng DB và cũng rollback theo S0, nó sẽ không biết user-17 đã yêu cầu xóa ở T1.

### 12.4. Re-deletion không thay xóa các bản backup hết hạn

Replaying tombstone giúp không sử dụng lại dữ liệu đã xóa, nhưng **không có nghĩa bản sao backup chứa PII có thể được giữ vô thời hạn**. Retention vẫn phải giới hạn và hủy bản sao khi đến hạn theo policy.

### 12.5. “Xóa khỏi backup ngay” có khả thi không?

Khả năng phụ thuộc backup format:

- **Full immutable snapshot:** khó sửa/xóa chọn một row mà không tạo backup mới và xử lý chain.
- **Incremental/WAL:** dữ liệu có thể còn trong segments lịch sử; sửa một segment có thể phá restore chain/integrity.
- **Per-user encrypted objects:** có thể hỗ trợ selective crypto-shredding nếu key isolation và all-copy inventory được thiết kế đúng.
- **Object versioning:** cần xử lý non-current versions, replicas và retention semantics.
- **Application-level backup per resource:** chọn lọc có thể dễ hơn nhưng metadata/index/attachments vẫn cần xử lý.

Không chọn một chiến lược vì tên công nghệ; đánh giá **khả năng thực thi, recovery impacts, giới hạn pháp lý và residual data**.

### 12.6. Correction và restriction cũng cần được tái áp dụng

Không chỉ yêu cầu xóa. Nếu người dùng sửa địa chỉ, rút consent hoặc hạn chế mục đích xử lý sau snapshot, restore cũ có thể đưa hệ thống về trạng thái không đúng. Privacy ledger/snapshot policy cần bao gồm **corrections và processing restrictions** theo các điều kiện áp dụng, không tự dùng record cũ như hiện hành.

### 12.7. Có những dữ liệu được giữ vì nghĩa vụ hợp lệ

Một business ledger hoặc bản ghi chống gian lận có thể có retention được duyệt khác profile. Khi re-deletion, không nên xóa bừa những records cần giữ theo quyết định có thẩm quyền; thay vào đó enforce **scope, access restrictions, purpose và retention** cho từng class. Nếu không biết lý do giữ, cần review với owner chứ không tự đoán.

## 13. Một deletion ledger đáng tin phải có gì?

### 13.1. Ledger là một control độc lập với backup bị restore

Một bản ghi `user-17 deleted=true` trong chính primary DB không đủ, vì khi restore snapshot cũ, cờ đó cũng bị mất. Cần một nguồn **privacy state** có cơ chế bảo vệ/recovery độc lập hoặc có khả năng tái dựng sau sự cố từ một nguồn đáng tin hơn.

Ledger có thể là một protected event stream/record store chuyên biệt với:

- **Monotonic sequence/high-water mark** để xác định đến đâu.
- Actor/authority, purpose và decision status được xác minh.
- Scope của data subject và data classes.
- Thời điểm có hiệu lực và state transition.
- Idempotency key khi áp dụng lại.
- Tamper-evident checkpoints/replication nếu threat model yêu cầu.
- Retention policy cho chính ledger và khả năng xóa/ẩn danh metadata về sau.

**Ledger không phải “danh sách tên người cần xóa mãi mãi”.** Nó phải đủ tối thiểu để bảo vệ trạng thái privacy trong thời hạn cần thiết, với access control và lifecycle riêng.

### 13.2. Một yêu cầu có thể chưa hoàn tất

Ví dụ:

```text
REQUEST_RECEIVED
  -> VALIDATING_SCOPE / IDENTITY
  -> APPROVED_FOR_ERASURE
  -> ACTIVE_DATA_ERASURE_IN_PROGRESS
  -> ACTIVE_DATA_ERASURE_APPLIED
  -> REPLICA_AND_DERIVED_COPY_RECONCILIATION
  -> BACKUP_RETENTION_TRACKING
  -> VERIFIED / EXCEPTION_HANDLED
```

Trạng thái phải phản ánh **những phần đã xử lý và những giới hạn còn lại**, không đánh dấu mọi bản sao đã xóa khi mới xóa một record production.

### 13.3. Restore cần một safety gate

```mermaid
sequenceDiagram
    participant O as DR Operator
    participant R as Restore Controller
    participant B as Backup Vault
    participant L as Trusted Privacy Ledger
    participant E as Isolated Environment
    participant V as Privacy/Security Verifier

    O->>R: Approved restore request
    R->>B: Read verified snapshot
    B-->>E: Restore encrypted data into quarantine
    R->>L: Fetch events after snapshot cutoff + high-water mark
    L-->>R: Verified privacy state events
    R->>E: Reapply deletes/restrictions/corrections
    R->>E: Revoke stale grants and rebuild derived data
    R->>V: Check coverage + resource scope + latest privacy state
    V-->>R: Verified or blocked (with evidence)
    R-->>O: Promotion allowed only after required checks
```

Nếu ledger unavailable hoặc không xác minh được high-water mark cần thiết, response **không phải “cứ promote rồi sửa sau”** với dữ liệu nhạy cảm. Phải có fail-secure policy/rủi ro được phê duyệt, có thể là giữ môi trường cách ly và chờ nguồn đáng tin được phục hồi.

### 13.4. Reapply phải idempotent

Nếu restore controller retry, cùng một privacy event không được gây lỗi phá dữ liệu khác hoặc tạo vòng lặp:

```text
apply(event subject-17, sequence 9011)
  -> mark subject-17 profile deleted in recovered dataset
  -> record applied high-water mark

retry(event subject-17, sequence 9011)
  -> no additional unintended effects
```

Đừng dùng một dấu `applied=true` do client gửi. Controller cần state đáng tin, transaction/conditional updates, và kiểm cả derived stores.

### 13.5. Snapshot cutoff không phải lúc nào là wall-clock chính xác

Backup có thể ghi nhiều bảng tại thời điểm khác nhau hoặc trong quá trình streaming. Nếu chỉ dựa vào `backupCreatedAt`, một số transactions/privacy changes có thể nằm trước/sau các mốc khác nhau. Nên dùng **consistent snapshot/WAL position, backup manifest, database LSN/transaction sequence hoặc cutoff protocol phù hợp công nghệ**, và reconcile theo một mốc có thể kiểm chứng.

### 13.6. Quyền riêng tư của bản thân deletion ledger

Ledger liệt kê các chủ thể đã xóa cũng có thể tiết lộ hoạt động của họ. Cần:

- Opaque subject references không lộ tên trực tiếp.
- Encryption, reader scope, minimized reason/metadata.
- Access audit và hạn chế export.
- Retention đúng nhu cầu bảo vệ restore; không giữ vĩnh viễn nếu không có cơ sở.
- Quy tắc hủy ledger events khi không còn backup có thể hồi sinh dữ liệu theo retention/hold đã duyệt.

## 14. Immutability, WORM và ransomware: đánh đổi riêng tư

### 14.1. Vì sao WORM hữu ích?

Ransomware hoặc privileged attacker có thể xóa/mã hóa primary DB và backups dễ sửa. Một kho backup **write-once/read-many hoặc object lock/retention** có thể ngăn một số thao tác xóa/sửa trong thời gian được khóa, làm tăng khả năng khôi phục.

Nhưng cùng đặc tính đó có thể ngăn xóa sớm bản sao chứa PII. **Immutability bảo vệ recoverability/integrity, không tự chứng minh compliance của data retention hoặc giải quyết erasure.**

### 14.2. Chính sách phải cụ thể

Hỏi về sản phẩm thực dùng:

1. Retention áp dụng với object version, snapshot, volume hay toàn bucket?
2. Ai có quyền **bypass hoặc thay retention** theo mode?
3. Nếu legal hold active, có thể giải phóng bởi ai?
4. Policy áp dụng khi **replication** sang account/region khác không?
5. Có lifecycle rule xóa khi retention hết hay phải thực hiện bước khác?
6. Key/admin deletion ảnh hưởng khả năng đọc backup ra sao?
7. Restore tạo bản sao mới có áp dụng retention tương đương không?
8. Có thể dừng gán retention rất dài cho dữ liệu không cần không?

Không khẳng định một nhãn `immutable=true` đủ vì semantics khác nhau giữa hệ thống lưu trữ.

### 14.3. Bảo vệ ransomware không nhất thiết cần retention vô hạn

Có thể thiết kế:

- Retention hợp lý dựa recovery risk.
- Immutable window phù hợp cửa sổ phát hiện ransomware.
- Isolated/cloud-account-separated vault.
- Frequent restore/integrity tests.
- Tiered backups cho recovery nhanh và bảo toàn dài hơn khi được phép.
- Controls trên backup delete/retention/config thay vì mở quyền admin rộng.

Thời hạn phải cân bằng **ransomware detection window, RPO/RTO, nghĩa vụ lưu trữ và privacy minimization**.

### 14.4. Restore sau ransomware và risk hồi sinh PII

Trong incident, người vận hành có thể chọn snapshot cũ hơn thời điểm user xóa dữ liệu vì backup mới đã bị ảnh hưởng. Quy trình DR vẫn cần lấy **privacy state mới** từ nguồn đáng tin độc lập, hoặc giữ recovered data cách ly cho tới khi reconciliation được thực hiện.

### 14.5. Không “đổi key để xóa” bừa bãi

Nếu dùng chung key cho backup của nhiều tenants, xóa key để đáp ứng một yêu cầu có thể khiến **toàn bộ backup không thể restore**, vi phạm mục tiêu availability và nghĩa vụ khác. Phân vùng key/data cần được thiết kế trước, không xử lý bằng thao tác manual không có impact analysis.

## 15. Cross-region backup và bên thứ ba

### 15.1. Copy sang region khác cũng là chuyển xử lý dữ liệu

Khi replica/backup được lưu ở region khác:

- Dữ liệu có thể chịu ràng buộc residency/transfer/contract khác.
- Phải xác định provider, subprocessor, access/support model và encryption-key location.
- Có thể có metadata/diagnostics được gửi đi ngay cả khi payload chính nằm trong region cho phép.
- DR testing có thể copy dữ liệu sang vùng khác mà production chưa từng dùng.

**Không suy ra một vùng địa lý “được phép” chỉ vì cloud SDK mặc định chọn vùng đó.** Vùng và đối tác phải nằm trong chính sách đã phê duyệt.

### 15.2. Trường hợp replication lệch chính sách

```text
Primary dataset: approved-region-A
Backup replication: default-region-B (unreviewed)
Restore test runner: shared-testing-region-C
Developer downloads object: unmanaged laptop
```

Encryption không tự làm hợp lệ mọi location. Kiểm **mọi đường copy**, cả data plane, control-plane metadata và access/support.

### 15.3. Provider contract và technical evidence

Cần có:

- Data locations và approved subprocessors.
- Backup/retention/deletion capability và nghĩa vụ provider.
- Encryption/key custody model và customer access controls.
- Access logging, incident notification và evidence.
- Khả năng export/recover và thời hạn xử lý khi kết thúc hợp đồng.
- Backup copies do provider giữ sau khi tenant/app xóa, nếu có.

Không tự giả định provider xóa ngay toàn bộ internal replicas theo một `DELETE` API; xác nhận đúng dịch vụ và hợp đồng.

### 15.4. Hybrid và offline backups

Tape/offline media có thể giảm rủi ro ransomware nhưng tăng phức tạp inventory/physical custody, shipping, retirement và kiểm key. Cần chain of custody, encryption, kiểm hạn hủy, secure disposal và bằng chứng nhà cung cấp xử lý nếu outsource.

### 15.5. Vùng backup và vùng restore đều phải được duyệt

Một policy chỉ chặn creation ở vùng không được phép, nhưng cho `RestoreSnapshot(..., targetRegion=any)` có thể bị bypass. Approval/PEP cần validate **source backup, target account/region, purpose, principal và key grants** tại chính API restore.

## 16. Metadata, logs, catalogs và backups của chính hệ thống backup

### 16.1. Data privacy không chỉ ở payload

Ví dụ các metadata có thể tiết lộ:

- Tên tenant/customer trong object paths.
- User ID/email ở backup manifest.
- Database table tên `sensitive_health_records`.
- Vị trí và kích thước backup tiết lộ doanh nghiệp có khách hàng lớn.
- Restore ticket chứa tên người/yêu cầu erasure.
- KMS decrypt logs cho thấy dataset nào được xem.

### 16.2. Schema audit event tối thiểu

```json
{
  "eventType": "backup.restore.requested",
  "eventId": "evt-restore-901",
  "actorId": "sre-12",
  "executorId": "backup-restore-worker-prod",
  "purposeRef": "incident-901",
  "backupRef": "backup-opaque-817",
  "targetEnvironment": "isolated-dr-env-7",
  "targetRegionPolicy": "approved-region-A",
  "decision": "ALLOW",
  "approvalRef": "dr-approval-144",
  "policyVersion": "backup-policy-v4",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

Không đưa access key, full connection string, raw user records, KMS plaintext secret hay backup download URL vào log. Event `ALLOW` chưa có nghĩa restore đã thành công; cần thêm **execution outcome**.

### 16.3. Audit collector cũng cần retention phù hợp

Logs về backup có thể chứa identifiers nhạy cảm. Đưa về security-controlled sink với ACL, phân loại purpose và retention; không lưu toàn bộ events vĩnh viễn để “phòng khi cần”. Nếu integrity cần cao, có thể áp dụng append-only/tamper-evident checkpoints theo threat model, nhưng phải bảo vệ quyền riêng tư của chính evidence.

### 16.4. Backup catalogs phải bảo vệ khỏi enumerate

Một API `ListBackups` cho mọi nhân viên có thể tiết lộ các khách hàng/datasets tồn tại. Reader cần query scope theo role, tenant/dataset class, pagination và rate limits; privileged read có audit. Không coi backup metadata là public vì payload encrypted.

### 16.5. “Backup của backup”

Catalog, deletion ledger, key history và retention policies cũng phải có recovery plan. Tuy nhiên nếu mọi thứ cùng một snapshot và cùng IAM/region, sự cố có thể mất cả **dữ liệu và khả năng biết dữ liệu nào đã bị xóa**. Thiết kế các **critical control planes độc lập** và test mất một domain.

## 17. Tính toàn vẹn: backup không bị giả mạo hoặc sửa trái phép

### 17.1. Mã hóa khác xác minh integrity

Một số chế độ mã hóa có authentication tag, nhưng thiết kế phải đảm bảo **đúng algorithm/mode và toàn bộ metadata** được verify. Một checksum đơn giản có thể phát hiện lỗi ngẫu nhiên nhưng không bảo vệ tốt trước attacker có quyền thay cả data và checksum.

Các cơ chế tùy threat model:

- Authenticated encryption khi tạo bản backup.
- File/segment checksums để phát hiện corruption ngẫu nhiên.
- Hash/Merkle manifests được ký bằng key tách khỏi storage writer.
- WORM/immutable retention theo actual provider semantics.
- Replication và independent integrity checks.
- Restore tests để chứng minh chain vẫn giải mã/đọc được.

### 17.2. Manifest ký cần những gì?

```json
{
  "manifestVersion": 2,
  "backupRef": "backup-opaque-817",
  "datasetClass": "customer-profile",
  "snapshotConsistencyRef": "db-lsn-example",
  "createdAt": "2026-12-03T04:00:00Z",
  "segmentCount": 40,
  "totalEncryptedBytes": 987654321,
  "digestAlgorithm": "SHA-256",
  "contentRoot": "illustrative-merkle-root",
  "encryptionKeyVersionRef": "backup-key-v4",
  "retentionPolicyVersion": 4,
  "signerKeyRef": "backup-manifest-signing-v2",
  "signature": "illustrative-signature"
}
```

Đây là **schema khái niệm**, không phải digest/signature thật. Mọi giá trị ký cần canonical encoding, domain separation và signature verification theo library đã được review. `datasetClass`/metadata cũng có thể nhạy cảm, cần lưu scope phù hợp.

### 17.3. Trusted manifest phải độc lập

Nếu attacker có quyền sửa backup objects **và** manifest/hash ở cùng store, họ có thể sửa cả hai để vẫn khớp. Signing key hoặc independent checkpoint phải nằm ngoài blast radius của storage writer nếu muốn phát hiện malicious tampering.

### 17.4. Integrity không bảo đảm dữ liệu không chứa PII đã xóa

Một signed snapshot có thể rất toàn vẹn nhưng chứa user-17 trước yêu cầu xóa. Integrity verification trả **“các byte đúng với backup đã tạo”**, không có nghĩa **“đã đáp ứng privacy hiện tại”**. Hai verification gates phải riêng.

### 17.5. Kiểm chống rollback

Attacker có thể thay bản backup mới bằng snapshot cũ **vẫn có signature hợp lệ**. Cần backup catalog/high-water mark, latest policy/version và mốc phục hồi được phê duyệt để không tự coi “signature valid” là “state mới nhất hợp lệ”.

### 17.6. Tránh lỗi tự viết cryptography

Không tự tạo thuật toán mã hóa bằng `SHA256(password + file)`, dùng cố định nonce hoặc ký toàn bộ file bằng cách “hash rồi lưu cùng chỗ” và gọi đó là authenticated storage. Chọn thư viện/managed capability đã được security review và test recovery/key rotation.

## 18. Backup access audit và separation of duties

### 18.1. Những sự kiện phải quan sát

| Event | Nguyên nhân theo dõi |
| --- | --- |
| Backup policy changed | Phát hiện nới retention/region/access |
| Backup created/persisted/verified | Biết thực trạng recoverability |
| Backup listed/metadata read | Phát hiện reconnaissance |
| Decrypt/key unwrap request | Phát hiện khả năng truy cập plaintext |
| Backup downloaded/exported | Rủi ro exfiltration |
| Restore requested/approved/executed | Bằng chứng đặc quyền và target |
| Test copy created/expired/deleted | Tránh môi trường test tồn tại lâu |
| Replication target changed | Phát hiện cross-border transfer trái policy |
| Retention/hold modified | Ngăn xóa sớm hoặc giữ quá hạn |
| Backup deletion/expiry performed | Evidence vòng đời |
| Privacy reconciliation passed/failed | Ngăn hồi sinh dữ liệu |
| Key rotated/revoked/deleted | Điều tra khả năng decrypt/restore |
| Restore promoted to production | Điểm side effect quan trọng |

### 18.2. Phân biệt decision và outcome

`backup.restore APPROVED` không chứng minh ai đã restore thành công. `backup.restore COMPLETED` không tự chứng minh privacy gate đã PASS nếu application không chạy reconciliation. Log chain:

```text
RESTORE_REQUESTED
AUTHORIZATION_APPROVED
KMS_DECRYPT_GRANTED
RESTORE_ISOLATED_COMPLETED
PRIVACY_RECONCILIATION_PASSED
SECURITY_CONFIG_VALIDATED
PRODUCTION_PROMOTION_APPROVED
PRODUCTION_PROMOTION_COMPLETED
```

Một event `DENY` không nên đi kèm effect thật; nếu có, đó là **enforcement violation** cần điều tra.

### 18.3. Không để admin tự sửa mọi bằng chứng

Separation of duties có thể gồm:

- Backup operator: tạo backup/giám sát, không tự decrypt tùy ý.
- Privacy authority: duyệt deletion/retention exception.
- Security approver: xác nhận restore privileged.
- Key administrator: quản trị key theo approval, không tự được read all backups.
- Audit verifier: kiểm logs/integrity, không sửa lịch sử.
- Platform root/emergency: truy cập có kiểm soát, audit qua độc lập control plane.

Một sơ đồ role không đủ; kiểm **effective IAM, group inheritance, CI/CD delegation, bucket policies và cloud account administrators**.

### 18.4. Break-glass cho khôi phục thảm họa

Với DR, có thể cần quyền rất cao. Grant phải:

- Bắt đầu từ incident/case ID và verified principal.
- Giới hạn target/environment/region, key scope và time window.
- Có phương pháp approval hoặc hậu kiểm đã được phê duyệt cho emergency.
- Có audit độc lập, tự thu hồi và review.
- Không tự cấp quyền vô thời hạn để xem mọi bản sao.

### 18.5. Metadata log retention và bảo mật

Backup access logs có thể tiết lộ lịch sử hành vi nhân viên hoặc khách hàng. Không dùng raw customer identifiers trong metric labels; security logs cần phân quyền và retention theo purpose. Không có lý do mặc định giữ mọi chi tiết access vĩnh viễn.

## 19. Fail securely: lỗi trong backup/restore có thể trở thành privacy incident

### 19.1. Failure matrix

| Sự cố | Hành vi phù hợp | Phản ví dụ nguy hiểm |
| --- | --- | --- |
| Backup policy service không khả dụng | Không tạo bản sao ngoài policy đã phê duyệt; alert | Tự chọn bucket/region mặc định bất kỳ |
| KMS decrypt denied | Dừng restore và xử lý grant đúng thẩm quyền | Export plaintext từ DB để “khỏi cần KMS” |
| Restore approval timeout | Giữ pending/cancel theo runbook | Coi request từ SRE là approved |
| Privacy deletion ledger unavailable | Giữ sandbox cách ly, không promote khi cần re-deletion | Serve snapshot cũ ngay |
| Ledger high-water mark không đáng tin | Block/quarantine và điều tra continuity | Chỉ dựa vào timestamp từ backup |
| Object integrity verification fail | Quarantine artifact, tìm bản sao đáng tin | Bỏ qua checksum/signature |
| Backup creation timeout | Ghi UNKNOWN/FAILED, retry bounded và reconcile | Ghi “backup protected” dù chưa persist |
| Storage/vault đầy | Alert, capacity plan, bảo vệ mandatory recovery | Tự tắt encryption/retention |
| Retention deletion fails | Alert overdue copies và kiểm permissions | Đánh dấu DESTROYED dù object còn |
| Key rotation fails | Giữ key history đúng policy và xử lý lỗi | Xóa key cũ ngay, phá mọi backup |
| Worker restore bị crash | Cleanup/restart idempotent, no public exposure | Mở endpoint dev vào snapshot chưa kiểm |
| Replication gặp partition | Báo trạng thái replica lag, không claim mọi vùng synced | Coi local success là global success |
| Test env tự gửi webhook/email | Egress block; khắc phục và ghi incident | Gọi provider thật để “thử nhanh” |
| Privacy replay một phần thất bại | Không promote; giữ evidence và repair | Promote cùng các records chưa xóa |
| Backup retention/hold conflict | Đưa về policy review có thẩm quyền | Tùy tiện bỏ hold hoặc giữ mãi |
| Cross-region restore bị từ chối | Chọn target approved/khắc phục policy | Tạm vô hiệu hóa residency guardrail |

### 19.2. Đừng hi sinh confidentiality để đạt RTO

Khi DR gấp, team có thể muốn đưa bản sao production lên một VM hoặc external storage công khai để phục hồi nhanh. Nếu data egress/access policy bị bỏ, recovery có thể dẫn tới lộ nhiều hơn chính sự cố ban đầu.

Nên thiết kế từ trước **automated isolated restore + pre-approved JIT grant + current privacy-state replay**. Khi một control thật sự không thể chạy, phải có runbook risk assessment và authority phù hợp; không coi sự kiện khẩn là quyền bỏ mọi boundary.

### 19.3. Fail-closed có thể làm chậm dịch vụ

Một privacy gate fail-secure có thể trì hoãn promotion. Để hạn chế tác động availability:

- Sao lưu **privacy state ledger** độc lập.
- Test khả năng truy cập ledger trong DR.
- Cải thiện automated replay và verification.
- Có **readiness gate** với kết quả chi tiết, không một boolean thiếu bằng chứng.
- Thiết kế degraded functionality không đọc dữ liệu cũ chưa reconcile, nếu nghiệp vụ cho phép.

**Không thể “giải quyết” privacy risk bằng cách mặc định mở mọi dữ liệu khi control unavailable.**

### 19.4. Correctness dưới retry/partial failure

Nếu restore job bị retry, phải phân biệt:

```text
RESTORE_SNAPSHOT_COMPLETED
PRIVACY_REPLAY_IN_PROGRESS
PRIVACY_REPLAY_COMPLETED
INDEX_REBUILD_COMPLETED
PROMOTION_NOT_YET_APPROVED
```

Mất kết nối sau một bước không có nghĩa bước đó chưa xảy ra. Dùng stable restore job ID, conditional state transitions, idempotent reconciliation và evidence refs thay vì tạo bản sao mới vô hạn sau mỗi timeout.

## 20. Cross-tenant và multi-tenant backups

### 20.1. Full database snapshot thường chứa nhiều tenants

Một service runtime chỉ cho actor xem tài liệu tenant A, nhưng một **backup của database chung** có thể chứa tenant A, B, C và dữ liệu hệ thống. Nếu backup reader được phép tải toàn snapshot, đó là **mở rộng scope rất lớn** so với resource authorization bình thường.

### 20.2. Các phương án kiến trúc

| Phương án | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Shared encrypted DB snapshot | Đơn giản, phục hồi toàn hệ thống | Không dễ export/delete/restore từng tenant, blast radius lớn |
| Per-tenant logical backup | Dễ scope/restore theo tenant | Chi phí, consistency, schema/shared data phức tạp |
| Per-class partitioned backup | Retention/key policy theo sensitivity | Cần quản lý transaction, dependencies |
| Per-tenant encryption keys | Giảm blast radius/đôi khi hỗ trợ erasure | Không giải quyết nếu shared WAL/index/metadata vẫn chứa PII |
| Shared snapshot + isolated selective restore | Linh hoạt nếu công cụ cho phép | Dễ lộ tenant khác khi restore vào sandbox |

Không cần thiết kế mỗi user một backup nếu data model/storage không phù hợp; chọn theo **tenant isolation, recovery objectives, erasure feasibility và chi phí**.

### 20.3. Selective restore không mặc nhiên an toàn

Một SRE được phép khôi phục tenant A từ shared snapshot có thể phải decrypt toàn DB. Hãy giữ **restore backend** trong môi trường bảo vệ, lọc theo authoritative tenant scope, kiểm output dataset và ghi audit. Không đưa raw full backup cho tenant admin rồi bảo họ tự lọc.

### 20.4. Tenant deletion cần xử lý các bản sao có liên quan

Khi một tenant kết thúc hợp đồng:

- Xác định dữ liệu production và derived stores thuộc tenant.
- Kiểm snapshot/backup retention và exception hợp lệ.
- Ngăn tenant data hồi sinh khi phục hồi các tenants khác.
- Thu hồi access tokens, credentials, exports, signed links.
- Theo dõi provider/region copies và deletion evidence.
- Truyền thông đúng **những gì đã xử lý và giới hạn còn lại** theo chính sách.

### 20.5. Avoid cross-tenant keys và metadata disclosure

Một backup manifest có tên tenants trong file path có thể cho người không có quyền biết khách hàng của hệ thống. Sử dụng opaque backup IDs và protected catalog. Key grants không nên cho một tenant admin tự unwrap global backup key chỉ vì cần dữ liệu của chính tenant mình.

## 21. Secrets, tokens và cấu hình cũ trong bản sao

### 21.1. Backup có thể chứa credentials đã hết hiệu lực hoặc chưa bị thu hồi

Những dữ liệu nhạy cảm thường lọt vào backup:

- Database passwords trong config tables.
- API keys được gửi vào system settings.
- Session tokens/refresh tokens.
- Private signing keys hoặc encrypted key material.
- Cloud instance identity cache.
- Webhook secrets hoặc external provider credentials.
- Mật khẩu test/legacy trong SQL dumps.

Nhiều secrets **không nên nằm trong database backup** nếu có thể quản lý qua secret service chuyên biệt, nhưng secret service cũng cần recovery plan riêng.

### 21.2. Restore credentials cũ là nguy cơ nghiêm trọng

Một restored application config có thể:

```text
PAYMENT_PROVIDER_API_KEY=old-production-secret
EMAIL_WEBHOOK_TARGET=production-user-list
OAUTH_SIGNING_KEY=retired-but-still-accepted-key
```

Nếu test environment bật network egress, code cũ có thể gọi provider thật. Nếu keys đã bị rotate nhưng snapshot phục hồi key cũ, có thể **mở lại đường xác thực** ngoài policy hiện hành.

### 21.3. Secret re-provisioning

Sau restore:

1. Không tự kích hoạt old application secrets từ snapshot.
2. Inject **environment-specific** credentials từ authority hiện hành.
3. Revoke/rotate keys liên quan nếu incident yêu cầu.
4. Kiểm trust anchors, key versions và revoked tokens.
5. Block outbound providers cho tới khi được duyệt.
6. Log secret access/decryption theo quyền, không log plaintext.

### 21.4. Không xóa key backup trước khi đánh giá dependency

Xóa key có thể làm dữ liệu vĩnh viễn không đọc được, kể cả dữ liệu cần recovery hoặc lưu theo nghĩa vụ hợp lệ. Key lifecycle phải được quản lý cùng backup manifest, retention class và recovery tests. Nếu compromise, đánh giá phạm vi và rotate/rewrap theo khả năng hệ thống thay vì chỉ “delete key”.

## 22. Ví dụ TypeScript: kiểm quyền restore và privacy gate

### 22.1. Contract nhận yêu cầu

```ts
type VerifiedOperator = Readonly<{
  id: string;
  workloadOrUser: "user" | "workload";
  organizationScope: string;
}>;

type BackupRef = Readonly<{
  id: string;
  datasetClass: string;
  sourceRegion: string;
  policyVersion: number;
  cutoffSequence: number;
  backupDigestRef: string;
}>;

type RestoreIntent = Readonly<{
  backupId: string;
  targetEnvironmentId: string;
  requestedPurpose: "DISASTER_RECOVERY" | "RESTORE_TEST";
  incidentOrChangeId: string;
  idempotencyKey: string;
}>;

type AuthorizedRestore = Readonly<{
  restoreJobId: string;
  backup: BackupRef;
  targetEnvironmentId: string;
  scope: string;
  grantRef: string;
  expiresAt: string;
}>;
```

Các types chỉ mô tả design. Không nhận `VerifiedOperator` từ JSON user tự gửi; nó phải do **runtime authentication** xác minh.

### 22.2. Admission không tin request claim

```ts
async function requestRestore(
  actor: VerifiedOperator,
  intent: RestoreIntent
): Promise<{restoreJobId: string}> {
  const backup = await catalog.findVerified(intent.backupId);
  if (!backup) throw new NotFoundError();

  const target = await recoveryEnvironments.requireApprovedTarget(
    intent.targetEnvironmentId,
    backup.datasetClass,
    backup.sourceRegion
  );

  const decision = await restorePolicy.requireAllowed({
    actor,
    action: "backup.restore",
    backup,
    target,
    purpose: intent.requestedPurpose,
    caseRef: intent.incidentOrChangeId
  });

  const grant = await approvalAuthority.requireCurrentBoundApproval({
    actor,
    decision,
    backupId: backup.id,
    targetEnvironmentId: target.id,
    caseRef: intent.incidentOrChangeId
  });

  return await restoreJobLedger.atomicReserveAndEnqueue({
    actor,
    intent,
    backup,
    target,
    grant,
    isolationRequired: true,
    privacyReconciliationRequired: true
  });
}
```

**Pseudocode kiến trúc:** `catalog`, `recoveryEnvironments`, `approvalAuthority`, `restoreJobLedger` chưa được định nghĩa; cần triển khai và test thật. Cũng cần policy xử lý audit mandatory, quota, callback và exception. Security **không đạt** nếu REST handler gọi hàm này nhưng một CLI/queue path khác trực tiếp gọi restore provider.

### 22.3. Execution-time revalidation

```ts
async function executeRestoreJob(jobId: string): Promise<void> {
  const job = await restoreJobLedger.claimByWorkerIdentity(jobId);

  await restorePolicy.requireValidExecutionGrant({
    workloadIdentity: runtimeIdentity.verifiedWorkload(),
    grantRef: job.grantRef,
    backupId: job.backup.id,
    targetEnvironmentId: job.targetEnvironmentId,
    currentTime: trustedClock.now()
  });

  const snapshot = await backupVault.verifyAndOpenInIsolation({
    backup: job.backup,
    targetEnvironmentId: job.targetEnvironmentId
  });

  const ledger = await privacyLedger.fetchTrustedChangesAfter({
    datasetClass: job.backup.datasetClass,
    cutoffSequence: job.backup.cutoffSequence
  });
  await privacyLedgerVerifier.requireIntegrityAndFreshness(ledger);

  const result = await privacyReplay.applyIdempotently({
    isolatedSnapshot: snapshot,
    events: ledger.events,
    targetWatermark: ledger.highWaterMark
  });
  if (!result.complete) {
    await restoreJobLedger.blockPromotion(jobId, result.reasonCode);
    throw new PrivacyReconciliationError(result.reasonCode);
  }

  await restoreSafetyVerifier.requireAllGates({
    jobId,
    snapshot,
    privacyWatermark: ledger.highWaterMark,
    egressBlocked: true,
    oldCredentialsDisabled: true
  });

  await restoreJobLedger.markReadyForIndependentPromotionApproval(jobId);
}
```

Đây không phải chương trình chạy độc lập. Quan trọng: mọi `require...` phải xác minh **authority, versions, scope, freshness**; chặn worker lạ; không tự promote khi `result.complete=false`. Trong môi trường DR thực, cần xử lý **privacy ledger tiếp tục nhận events trong khi replay**: tạo consistent barrier/freeze hoặc replay đến watermark được phê duyệt ở thời điểm promotion, tránh race với yêu cầu xóa mới.

### 22.4. Không tin một boolean `privacyReplayed=true`

Phản ví dụ:

```ts
// KHÔNG AN TOÀN: Caller tự khai đã kiểm privacy.
if (req.body.privacyReplayed === true) {
  return promoteRestoredDatabase(req.body.targetId);
}
```

Promotion phải đòi **verified attestation/state** từ controller độc lập và đúng restore job, watermark, dataset, target, policy version. Một record do chính caller viết không là bằng chứng.

## 23. SQL: xử lý tombstone và phiên bản dữ liệu sau restore

### 23.1. Một bảng minh họa cho active data

```sql
CREATE TABLE customer_profiles (
  subject_ref       text PRIMARY KEY,
  tenant_ref        text NOT NULL,
  display_name      text,
  email_ciphertext  bytea,
  active            boolean NOT NULL DEFAULT true,
  data_version      bigint NOT NULL DEFAULT 1
);
```

Đây là **mô hình giản lược**. Schema thật có thể có attachments, join tables, search indexes và constraints; `email_ciphertext` chỉ là tên cột, không chứng minh đã mã hóa đúng.

### 23.2. Áp dụng deletion theo subject scope

```sql
-- Ví dụ trong isolated restore transaction;
-- :subject_ref phải đến từ trusted privacy ledger,
-- KHÔNG phải một request body bất kỳ.
UPDATE customer_profiles
SET active = false,
    display_name = NULL,
    email_ciphertext = NULL,
    data_version = data_version + 1
WHERE subject_ref = :verified_subject_ref
  AND tenant_ref = :verified_tenant_ref
  AND active = true
RETURNING subject_ref, data_version;
```

**Không xem update đặt NULL là xóa vật lý toàn diện.** Record vẫn có thể tồn tại trong old pages, WAL, indexes, replicas, snapshots hoặc logs. Khi policy đòi xóa thực, cần hệ thống xử lý phù hợp từng storage/lifecycle. SQL ở đây chỉ minh họa **reapply privacy state vào recovered active dataset trước khi serve**.

### 23.3. Gắn watermark và idempotency

```sql
CREATE TABLE privacy_replay_progress (
  restore_job_id       text NOT NULL,
  dataset_class        text NOT NULL,
  applied_sequence     bigint NOT NULL,
  verified_at          timestamptz NOT NULL,
  PRIMARY KEY (restore_job_id, dataset_class)
);

-- Trong transaction/coordinator được bảo vệ:
-- apply each trusted privacy event in sequence, then
-- atomically commit per-job progress to the same boundary.
```

Không cho CLI operator tự nhập `applied_sequence=999999` để bỏ các events. State cần đi từ **trusted replay controller**, có integrity/high-water mark verification và logging. Một transaction DB duy nhất không tự bao phủ object storage, index rebuild hoặc external provider side effects.

### 23.4. Rebuild derived stores

Nếu main DB đã đánh dấu user bị xóa nhưng search index vẫn chứa tên/email, privacy reconciliation chưa hoàn tất. Cần:

- Rebuild/invalidate search indices.
- Invalidate caches và CDN copies theo khả năng/policy.
- Xử lý object versions/attachments và output artifacts.
- Revoke session/access grants và old signed URLs.
- Kiểm downstream jobs/queue hoặc provider data stores.

Định nghĩa **completeness theo phạm vi phục hồi cụ thể**, ghi những stores chưa được xử lý và chặn promotion nếu đó là điều kiện bắt buộc.

## 24. Ma trận kiểm thử privacy trong backup

Kiểm thử phải chứng minh **không chỉ backup tồn tại**, mà còn: đúng dữ liệu, đúng phạm vi, đúng retention, đúng quyền truy cập, restore được và **không phục hồi những dữ liệu không còn được phép sử dụng**.

### 24.1. Negative tests: quyền, phạm vi, lưu và xóa

| STT | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Viewer gọi API `ListAllBackups` | DENY; không lộ tenant/dataset names |
| 2 | App service có quyền write cố decrypt backup | KMS/IAM chặn |
| 3 | App runtime thử download raw full DB snapshot | Không có quyền |
| 4 | Operator tự khai `approved=true` trong restore request | Không có authoritative grant → DENY |
| 5 | Operator đổi target region sau approval | DENY hoặc bắt buộc reapproval |
| 6 | Operator restore backup tenant A vào account unapproved | Target/tenant policy DENY |
| 7 | Service RCE thử đổi retention lifecycle | Control plane/SoD chặn |
| 8 | Restore worker dùng credential sai audience | DENY |
| 9 | Approval đã hết TTL hoặc revoke | Không tạo/khởi chạy restore |
| 10 | Developer tải production backup để test local | Không được phép theo policy; audit attempt |
| 11 | Người đọc catalog ngoài scope | Không thấy metadata nhạy cảm |
| 12 | Backup download URL lộ trong log/ticket | Schema/secret scanner và hạn chế scope |
| 13 | KMS decrypt grant quá rộng sau rotation | IAM/policy test phát hiện |
| 14 | Key admin tự cấp quyền đọc backup plaintext | SoD/effective permission test phát hiện |
| 15 | Backup plaintext ghi xuống shared temp folder | Test file permissions/cleanup FAIL |
| 16 | Backup job cấu hình region không phê duyệt | Admission DENY |
| 17 | Replication tự chọn default region mới | Policy drift alert và chặn transfer |
| 18 | Restore staging mở public network endpoint | Egress/ingress isolation check FAIL |
| 19 | Restored worker gửi email tới khách hàng thật | Egress policy chặn |
| 20 | Restored app dùng old API key gọi provider | Old credentials disabled; không side effect |
| 21 | Snapshot chứa user đã xóa, ledger còn event sau cutoff | Re-deletion bắt buộc trước promotion |
| 22 | Restore controller bỏ một deletion event | Watermark/coverage verification FAIL |
| 23 | Privacy ledger cùng snapshot bị rollback | Independent ledger/anchor phát hiện hoặc chặn |
| 24 | Ledger không khả dụng khi DR | Không promote dữ liệu nhạy cảm trái policy |
| 25 | Ledger nhận event mới trong lúc replay | Promotion barrier/reconciliation xử lý race |
| 26 | Replay cùng event hai lần | Idempotent, không làm sai record khác |
| 27 | Privacy request chỉ được áp dụng ở profile DB | Derived index/object scans phát hiện thiếu |
| 28 | Object current version xóa nhưng noncurrent version còn | Inventory/lifecycle verification phát hiện |
| 29 | PITR/WAL chứa dữ liệu đã xóa | Retention/restore reconciliation đúng thiết kế |
| 30 | Legal hold hợp lệ nhưng lifecycle xóa quá sớm | Policy gate chặn, audit |
| 31 | Legal hold hết mà backup bị giữ vô thời hạn | Lifecycle review/over-retention alert |
| 32 | Full backup bị xóa khi incremental chain còn phụ thuộc | Dependency/restore-test gate chặn |
| 33 | Backup bị sửa nhưng checksum nội bộ cũng đổi | Trusted signature/manifest verification phát hiện |
| 34 | Backup bị thay bằng snapshot cũ còn signature hợp lệ | High-water mark và approved recovery-point check |
| 35 | Backup file giả mạo keyId/algorithm | KMS/trusted manifest validation FAIL |
| 36 | Restore from wrong classification retention | Policy/owner review chặn |
| 37 | User privacy state CORRECTED sau snapshot | Restore reapply correction |
| 38 | User đã withdraw consent sau snapshot | Restriction/processing purpose enforced |
| 39 | Restore phục hồi quyền admin đã revoke | Security-state reapplication chặn |
| 40 | Restore resurrects expired user sessions | Sessions invalidated/not trusted |
| 41 | Restore test copy hết TTL nhưng còn volume/bucket | Cleanup alert, evidence |
| 42 | CI artifact chứa backup SQL dump | Data leak gate phát hiện/chặn |
| 43 | Analyst dùng backup để chạy marketing query | Purpose/authorization DENY |
| 44 | Signed backup URL có TTL quá rộng | Configuration/policy test chặn |
| 45 | Restore task failure bị dashboard ghi `SUCCESS` | Outcome validation FAIL |
| 46 | Backup encryption key mất trước retention expiry | Recovery/key lifecycle test FAIL |
| 47 | Backup hết hạn nhưng replica vẫn còn | Replica inventory/deletion reconciliation phát hiện |
| 48 | Một worker bị chiếm xóa cả primary và backup | Independent vault/SoD/immutability giảm blast radius |
| 49 | Tenant A yêu cầu selective restore, bản raw snapshot chứa B | Tenant output scope/restore isolation chặn rò |
| 50 | Logs chứa user email trong object path | Metadata minimization/secret-PII scan chặn |
| 51 | Policy mới rút retention nhưng lịch sử không được review | Versioned review/lifecycle migration kiểm |
| 52 | Data deletion verification đọc từ cùng stale snapshot | Trusted external privacy state mismatch alert |
| 53 | Restore controller tự đặt watermark tùy ý | Authority/cryptographic or protected-ledger check chặn |
| 54 | Backup có mã hóa nhưng key cấp rộng cho support | Effective permission review FAIL |
| 55 | Restore copy bị để quên trong developer VM | Discovery/catalog + TTL/cleanup alert |
| 56 | Provider xác nhận xóa object hiện hành nhưng chưa có deletion proof các versions | Không khẳng định complete destruction |
| 57 | Người dùng chỉ được xem dữ liệu tenant A nhưng tìm được backup manifest toàn platform | Catalog access scope DENY |
| 58 | DR automatic failover bỏ qua privacy reconciliation | Readiness gate không promote |
| 59 | Backup integrity verifier dừng nhưng failure metrics bằng 0 | Heartbeat/freshness alert |
| 60 | Backup policy cho phép xóa legal-hold object bởi unapproved actor | Actual storage/IAM test FAIL |

### 24.2. Positive tests

1. Backup được tạo đúng schedule, encryption và dataset scope theo policy, kèm verified manifest.
2. Restores của backup hợp lệ đạt RPO/RTO mục tiêu trong sandbox được phê duyệt.
3. Restore đọc bản encrypted backup nhưng chỉ authorized worker có đúng JIT decrypt grant, với audit.
4. Backup class có retention ấn định được hủy đúng hạn khi không còn valid hold, gồm replicas/versions theo semantics.
5. Legal hold được cấp đúng authority giữ backup cần thiết, rồi được release có audit.
6. Một deletion event xảy ra sau backup cutoff được replay trước khi môi trường restore phục vụ traffic.
7. Restore privacy replay lặp lại không tạo duplicate side effects hay hồi sinh subject.
8. Restriction/consent withdrawal được áp dụng lại nếu thuộc scope policy.
9. Backup cũ vẫn decrypt và restore được sau key rotation hợp lệ.
10. Môi trường restore test tự bị xóa sau TTL, gồm temp volumes và associated artifacts.
11. Security auditor xem được evidence theo quyền, không thấy raw credentials/PII không cần.
12. Tenant A selective restore xuất được đúng dữ liệu A mà không lộ dữ liệu tenant B.
13. Restore blocked khi trusted ledger không có high-water mark cần thiết, incident alert đầy đủ.
14. Policy config thay đổi hợp lệ qua review, bản triển khai dùng đúng version.
15. Kịch bản mất một region/account vẫn giữ backup/ledger/key history đủ để khôi phục trong threat model.
16. Deletion inventory cho biết trạng thái active, backup-held, expired và unresolved đúng thực tế.

### 24.3. Đánh giá side effects thật, không chỉ HTTP status

Một test `POST /restore -> 403` chưa chứng minh restore không xảy ra nếu backend **đã tạo volume trước khi kiểm quyền**.

Test phải xác nhận:

- Không có temp decrypted volume.
- Không có restore job hoặc KMS decrypt unintended.
- Không có object access/replication sang region trái phép.
- Không có restored app gửi notification/provider call.
- Không có production promotion khi privacy gate chưa PASS.
- Không xuất bản sao PII sang logs/metrics/CI artifacts.

### 24.4. Fault injection theo mốc

```text
T1: Sau AuthZ, trước backup policy validation
T2: Sau snapshot persistence, trước manifest integrity verification
T3: Sau encryption, trước upload/replication ACK
T4: Sau backup persist, trước catalog commit
T5: Khi retention job chạy nhưng legal hold vừa được cấp
T6: Sau restore grant approval, trước KMS decrypt
T7: Sau decrypt, trước sandbox isolation verified
T8: Sau snapshot recovered, trước privacy ledger fetch
T9: Sau fetch ledger, trước replay deletion events
T10: Privacy ledger nhận event mới giữa replay và promotion
T11: Sau replay, trước index/cache rebuild
T12: Sau privacy gate PASS, trước production promotion
T13: Sau promote, trước audit completion receipt
T14: Khi key rotation và backup restore cùng lúc
T15: Khi một region lỗi và control-plane account bị partition
T16: Sau expiry/delete primary object, trước replica/version cleanup
```

Với từng checkpoint, cần xác minh **failure state, retry/idempotency, cleanup và privacy invariants**. Không có trạng thái `RECOVERED_OK` mặc định khi chưa biết policy reapplication đã hoàn tất.

### 24.5. Mutation tests

Trong môi trường sandbox được ủy quyền, thử tạm:

- Cho role ứng dụng quyền `DownloadBackup` hoặc `kms:Decrypt` rộng.
- Bỏ target-region allowlist.
- Thay grant validation bằng `req.body.approved`.
- Bỏ privacy replay trước promotion.
- Cho replay đánh dấu applied sequence trước khi DB commit.
- Cho một deletion tombstone bị mất mà verifier vẫn báo PASS.
- Bỏ kiểm old admin grants sau restore.
- Dùng một shared encryption key cho môi trường chưa có approval.
- Đổi lifecycle retention thành never-expire.
- Bỏ noncurrent object version cleanup check.
- Cho restore sandbox public egress.
- Tắt verifier heartbeat và audit privileged access.

Bộ kiểm thử/policy gate phải **phát hiện từng đột biến** tương ứng bất biến. Không thực hiện mutation trên production hoặc dữ liệu khách hàng thật ngoài phạm vi được phép.

## 25. Test integration TypeScript: backup và privacy reconciliation

### 25.1. Không promote snapshot khi thiếu privacy state

```ts
describe("backup restore privacy gate", () => {
  it("blocks promotion if deletion ledger is unavailable", async () => {
    const operator = await fixtureAuthorizedDrOperator();
    const backup = await fixtureBackupContaining("subject-17");
    const job = await restoreFixture.requestIsolatedRestore({
      actor: operator,
      backupId: backup.id,
      targetEnvironmentId: "isolated-dr-env"
    });

    await privacyLedgerSandbox.injectUnavailable();
    await restoreWorkerSandbox.run(job.id);

    const state = await restoreJobLedger.get(job.id);
    expect(state.privacyReconciliation).not.toBe("PASSED");
    expect(await productionRouting.isServing(job.id)).toBe(false);
    expect(await restoreSandbox.isExternallyReachable(job.id))
      .toBe(false);
  });

  it("reapplies post-snapshot deletion before promotion", async () => {
    const operator = await fixtureAuthorizedDrOperator();
    const backup = await fixtureBackupAtSequence(100);
    await privacyLedgerFixture.appendVerified({
      sequence: 105,
      subjectRef: "subject-17",
      action: "ERASE_PROFILE"
    });

    const job = await restoreFixture.requestIsolatedRestore({
      actor: operator,
      backupId: backup.id,
      targetEnvironmentId: "isolated-dr-env"
    });
    await restoreWorkerSandbox.run(job.id);

    const restoredProfile = await restoreSandbox.querySubject(
      job.id, "subject-17"
    );
    expect(restoredProfile.active).toBe(false);
    expect(restoredProfile.emailCiphertext).toBeNull();
    expect(await restoreJobLedger.appliedLedgerSequence(job.id))
      .toBeGreaterThanOrEqual(105);
  });
});
```

Code là **pseudocode integration test**; các fixtures, sandbox APIs và schema do hệ thống thực cung cấp. `toBeNull()` chỉ kiểm một phần profile; verification đầy đủ phải bao gồm object storage, indices, sessions, consent, ACLs và derived copies theo phạm vi mục tiêu.

### 25.2. Test quyền decrypt và target region

```ts
it("rejects a restore to an unapproved region without side effects", async () => {
  const actor = await fixtureAuthorizedDrOperator();
  const beforeDecrypts = await kmsAudit.countDecryptCalls();
  const beforeVolumes = await restoreSandbox.countVolumes();

  await expect(
    backupApi.as(actor).requestRestore({
      backupId: "backup-opaque-817",
      targetRegion: "unapproved-region-Z",
      incidentId: "incident-901",
      approved: true
    })
  ).rejects.toMatchObject({ status: 403 });

  expect(await kmsAudit.countDecryptCalls()).toBe(beforeDecrypts);
  expect(await restoreSandbox.countVolumes()).toBe(beforeVolumes);
});
```

Đây là kiểm thử mẫu, không phải mã chạy độc lập. Đếm KMS calls chỉ hữu ích trong sandbox cô lập, không đo trực tiếp toàn bộ cloud account có traffic khác. Các lỗi provider/timeouts có thể có trạng thái UNKNOWN; cần reconcile thay vì đoán không có effect.

### 25.3. Test thực với các account/roles

Mocks không thể chứng minh IAM policies, KMS grants hoặc WORM delete semantics được provider enforce. Một bộ integration/security validation nên dùng **test account/region/bucket, synthetic data, actual principal roles** và được phép thực hiện, có cost/quota limits, cleanup và kill switch.

## 26. Monitoring và metrics cho privacy-safe recovery

### 26.1. Tín hiệu vận hành đáng theo dõi

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Last successful verified backup | Recovery point có được bảo vệ? |
| Backup coverage per dataset | Có dữ liệu bắt buộc bị bỏ sót? |
| Snapshot integrity verification failures | Corruption/tampering/serializer bug |
| Restore drill success and duration | Khả năng đạt RTO/RPO |
| Backup objects over retention | Over-retention privacy risk |
| Replica lag / location policy drift | Cross-region/availability risk |
| Unauthorized decrypt/restore attempts | Exfiltration/privilege abuse |
| Active legal holds by policy class | Vì sao có dữ liệu bị giữ thêm |
| Restore sandbox older than TTL | Bản sao test đang tồn tại quá lâu |
| Privacy ledger latest trusted watermark | Biết deletion/correction hiện hành tới đâu |
| Restore applied watermark vs trusted watermark | Phát hiện replay còn thiếu |
| Promotion blocked on privacy gate | Hệ thống đang fail securely |
| Key versions approaching retirement | Tránh mất decrypt khi vẫn cần backup |
| Provider/vendor deletion evidence gaps | Bản sao chưa được xác minh hủy |
| Backup catalog reader/export activity | Phát hiện truy cập bất thường |
| Deletion request backlog and reconciliation lag | Xác định vòng đời xử lý |

### 26.2. Log ít nhưng đủ điều tra

Một event có thể chứa opaque `backupId`, verified actor, purpose, target environment, region policy version, decision và outcome. Không ghi raw snapshots, user emails, full connection strings hay KMS plaintext material vào audit.

Không đưa `subjectRef`/`backupId` làm high-cardinality metric labels. Giữ chi tiết trong secured audit store và chỉ dùng labels hữu hạn như `backupClass`, `outcome`, `environment`, `reasonFamily`.

### 26.3. Dashboard “0 lỗi” có thể là tín hiệu giả

Nếu restore verifier hoặc privacy ledger reconciler đã chết, `verification_failures=0` không nói gì. Cần giám sát **heartbeat, last successful run, checkpoint freshness, expected inventory count và SLO**.

### 26.4. Khi một bản sao quá hạn

Một backup đã qua retention mà chưa bị hủy cần case với owner và lý do:

```text
OVER_RETENTION_DETECTED
  -> VERIFY hold/dependency/copy inventory
  -> IF legitimate hold: document authority and review
  -> ELSE: schedule controlled deletion
  -> VERIFY all scoped replicas/versions and update ledger
  -> AUDIT outcome
```

Đừng tự động bỏ hold khi không xác minh được authority, cũng đừng gắn “legal” vào mọi backup để vô hiệu hóa lifecycle mãi mãi.

### 26.5. Privacy KPIs không thay đánh giá tác động

Giảm số backup copies hoặc rút retention có thể giảm bề mặt rủi ro, nhưng nếu khiến không thể phục hồi dữ liệu hợp lệ thì quyết định sai. Cần cân bằng **khả năng phục hồi có thể kiểm chứng, exposure surface, privacy request handling và nghĩa vụ retention**.

## 27. Bài thực hành: bản backup hồi sinh khách hàng đã xóa trong SaaS đa tenant

### 27.1. Hệ thống đầu bài

Một nền tảng SaaS quản lý hồ sơ và tệp đính kèm của nhiều tenant có kiến trúc:

```text
Web / Mobile
     |
     v
Application API --- Customer Profile DB --- PostgreSQL backups
     |                  |                     (full weekly, PITR daily)
     |                  |
     +---> Object Storage (attachments + object versions)
     |                        |
     |                        +-- cross-region replication
     |
     +---> Search Index / Analytics Warehouse
     |
     +---> Privacy Request API

Backup Controller:
  - production service account with broad IAM/KMS grants
  - copies DB snapshots to bucket in another account
  - keeps backups without effective expiry
  - metadata includes tenant and user email in object names

Support/Engineering:
  - can download backup for debugging
  - restores production data to shared staging account
  - staging can send email/webhooks to real customers

Disaster Recovery:
  - restores database from last valid snapshot
  - promotes endpoint when DB health check passes
  - no post-restore deletion/consent reconciliation
```

### 27.2. Phát hiện sự cố

Ngày 1, user `subject-17` yêu cầu xóa profile, dữ liệu được xóa khỏi production DB và API trả thành công. Ngày 5, snapshot cũ được restore do incident. User bị xóa quay trở lại, gồm địa chỉ email và session metadata; một scheduled notification job tự gửi email.

Các vấn đề bổ sung:

1. DB backup chứa profile của 300 tenants trong cùng một archive.
2. Snapshot version cũ tồn tại vì object versioning, không có lifecycle cho noncurrent versions.
3. KMS backup key được ứng dụng production sử dụng trực tiếp.
4. Một nhân viên support có thể khởi tạo restore sang staging không cần approval.
5. Staging có network egress tới email/provider production.
6. Retention không có owner và được gia hạn vô thời hạn.
7. Backup được copy sang region không có trong data residency policy.
8. Restore job chỉ ghi một dòng `Restored successfully`, không có subject/ledger coverage.
9. Xóa user không ghi vào nguồn independent privacy state, chỉ có row trong primary DB.
10. Sau backup restore, tài khoản admin bị revoke từ tháng trước lại có quyền.
11. Backup object path chứa user email và classification.
12. Provider-managed snapshots không nằm trong inventory.
13. Test restored volumes bị để quên 90 ngày.
14. SQL dump chứa plaintext provider secret đã rotate.
15. Backup archive có checksum nhưng manifest/hash cùng bucket và cùng IAM role.
16. Không test một bản backup cũ có thể decrypt sau key rotation.
17. Backup delete workflow chạy nhưng không kiểm replica.
18. Một legal hold được tạo trong ticket nhưng không có bản ghi authority.
19. Không có evidence về người đã đọc backup raw.
20. CI pipeline có quyền export backup sang arbitrary location.

### 27.3. Nhiệm vụ kiến trúc

1. Vẽ **data-flow và trust boundaries** cho primary DB, snapshots, WAL, object versions, replicas, staging, privacy ledger, KMS và provider.
2. Liệt kê **dữ liệu PII và secrets** tồn tại ở mỗi store; xác định owner, purpose và retention class.
3. Phân biệt **backup, replica, PITR, archive, export, restore test copy** trong inventory.
4. Đề xuất data minimization: loại dữ liệu nào không cần backup và việc loại đó ảnh hưởng RPO/RTO ra sao?
5. Thiết kế backup policy theo class/region/expiry/hold và cách kiểm actual enforcement.
6. Thiết kế IAM roles cho backup writer, restore worker, KMS key admin, retention controller, privacy reviewer và independent auditor.
7. Chỉ ra những quyền có thể cho app RCE tải raw full backup và cách loại bỏ.
8. Thiết kế encrypted backup/key scopes và impact của key rotation/compromise.
9. Chọn môi trường **isolated recovery** và các network/provider egress controls.
10. Thiết kế deletion ledger độc lập cho subject-17, gồm high-water mark, scope và retention.
11. Vẽ re-deletion/restriction reconciliation khi restore snapshot trước yêu cầu xóa.
12. Định nghĩa promotion gate: những checks nào phải PASS trước khi phục vụ production?
13. Xử lý historical admin grants, sessions, consent và webhook credentials trong restore.
14. Thiết kế selective tenant restore an toàn mà không cấp raw global snapshot cho tenant admins.
15. Đề xuất phương pháp xử lý backup đã hết hạn, old object versions, replicas và legal holds.
16. Thiết kế backup manifest/integrity verification và chống rollback tới snapshot cũ.
17. Thiết kế access audit, restore outcome audit và cảnh báo backup over-retention/ledger gap.
18. Viết 12 negative tests, 6 positive tests và ít nhất 4 fault injection checkpoints.
19. Ghi ADR giải thích tradeoff WORM ransomware protection vs erasure/retention minimization.
20. Chứng minh thiết kế vẫn đạt **recovery objectives** thay vì chỉ giới hạn quyền đến mức không ai phục hồi được.

### 27.4. Hướng giải: data flows và roles

```mermaid
flowchart TB
    PROD["Production system / verified DSR workflow"]
    DB[("Primary DB + object store")]
    BACKUP["Backup controller<br/>write-only policy scope"]
    VAULT[("Encrypted immutable vault<br/>approved retention + region")]
    REPLICA[("Independent approved DR copy")]
    PRIV[("Protected privacy-state ledger<br/>separate recovery domain")]
    APPROVE["DR approval / JIT"]
    REC["Isolated restore sandbox"]
    REPLAY["Privacy + security reconciliation"]
    PROMOTE["Production promotion gate"]
    AUD[("Independent security audit")]

    PROD --> DB
    PROD --> PRIV
    DB --> BACKUP
    BACKUP --> VAULT
    VAULT --> REPLICA
    APPROVE --> REC
    VAULT --> REC
    PRIV --> REPLAY
    REC --> REPLAY
    REPLAY --> PROMOTE
    BACKUP -. "backup events" .-> AUD
    APPROVE -. "approval/access" .-> AUD
    REPLAY -. "verification result" .-> AUD
```

**Storage:** Production application không có `BackupReadAll` hoặc `kms.DecryptBackupKey`. Backup writer chỉ tạo ở approved vault; restore worker chỉ có grant cho đúng snapshot/target/case. External anchors/manifests bảo vệ integrity theo threat model.

**Retention:** Mỗi dataset/class có class policy, không “giữ mãi”. Lifecycle xử lý old versions, replicas, recovery copies; legal hold có authority và review. Không cố xóa từng record trong full WORM backup nếu công nghệ không hỗ trợ và policy cho phép giữ trong thời hạn; thay bằng **limited backup retention + controlled restore re-deletion**, với đánh giá của team có thẩm quyền.

**Privacy state:** DSR system phát event khi xóa/correction/opt-out có hiệu lực, ledger có high-water mark độc lập với restored snapshot. Sau restore, controller replay các events từ cutoff, rebuild derived stores, kiểm user-17 không active, old grants không có hiệu lực và block provider egress tới khi hoàn tất.

**Audit:** Mọi `backup.restore/decrypt/export/retention.change` có verified actor, purpose, scope, approval, decision và outcome. Chứng cứ của test restore bao gồm watermark, pass/fail và cleanup evidence. Không log full data hoặc keys.

### 27.5. Rủi ro còn lại cần nêu

- Một số backup giữ shared pages/transaction logs chứa bản ghi cũ, không thể xóa riêng trong thời hạn WORM.
- Ledger có thể không hoàn chỉnh nếu request xóa thất bại trước lúc commit; cần request-state management và validation.
- Provider có thể có bản sao/metadata theo contract không điều khiển trực tiếp; phải tài liệu hóa và nhận evidence phù hợp.
- Disaster recovery có thể bị trì hoãn khi privacy ledger không khả dụng; cần resilience và automated replay.
- Key compromise hoặc privileged cloud account compromise có thể vượt nhiều controls; cần SoD, alert, independent recovery material.
- Recovered data có thể được truy cập ngoài sandbox nếu egress/network policy bị cấu hình sai; cần test runtime chứ không chỉ đọc IaC.

## 28. Lộ trình nâng cấp hệ thống backup hiện có

### 28.1. Ưu tiên trước

**Bước 1 — Inventory thực tế.** Xác định backups đang nằm ở đâu, versions/replicas/provider-managed copies, staging restores, CI artifacts và local dumps. Phân loại PII/secrets và assign owners.

**Bước 2 — Chặn read/export quá rộng.** Tách application credentials khỏi backup decrypt/restore rights, kiểm IAM inheritance và arbitrary restore destination.

**Bước 3 — Bảo vệ môi trường restore.** Mọi restore test cần sandbox cách ly, blocked outbound provider calls, TTL, synthetic data khi có thể.

**Bước 4 — Retention theo policy.** Định nghĩa class/region/copy count/holds/lifecycle có owner và approval, không xóa bừa backups đang cần recovery.

**Bước 5 — Bảo vệ keys.** Encryption, versioned key custody, backup/restore roles, rotation và proof of recovery.

### 28.2. Chuyển đổi deletion/restore process

**Bước 6 — Thiết kế privacy state ledger.** Có authoritative request handling, minimal subject reference, high-water mark, protection khỏi rollback, retention và access control.

**Bước 7 — Đảm bảo deletion trên active/derived stores.** Tái cấu trúc data deletion workflow để có progress/correction semantics và tránh đánh dấu complete quá sớm.

**Bước 8 — Kết nối restore controller.** Tự áp dụng privacy/security state sau cutoff trong môi trường cách ly, với idempotency và rõ khi dữ liệu pending.

**Bước 9 — Promotion gate.** Chặn đưa restore vào production khi ledger unavailable, replay chưa complete, old admin grants/credentials chưa được xử lý hoặc môi trường chưa an toàn.

**Bước 10 — DR drills.** Restore backup cũ chứa user đã xóa, kiểm sau recovery không hồi sinh user/session, không gửi email, không mở dữ liệu ngoài scope.

### 28.3. Cứng hóa storage/audit/operations

**Bước 11 — Bảo vệ backup integrity.** Manifest, authenticated encryption, trusted signatures/checkpoints khi cần, verify corruption/tampering và wrong backup version.

**Bước 12 — Isolate control plane.** Backup writer, restore/decrypt, privacy reviewer, KMS admin, retention admin và audit verifier tách quyền hiệu lực.

**Bước 13 — Observability.** Metrics backup health/RPO/RTO, over-retention, unauthorized read, restore ledger coverage, key lifecycle và sandbox cleanup.

**Bước 14 — Legacy cleanup.** Retire shared plaintext SQL dumps, arbitrary dev restores, old backup endpoints, unmanaged support artifacts; giữ bằng chứng phạm vi đã xử lý.

**Bước 15 — Review và rollout.** Dùng pilot sandbox/synthetic data, validate policies ở actual cloud account, kiểm tác động đến recovery objectives, sau đó triển khai theo class/region.

### 28.4. Rollback không được mở lại lỗ hổng

Khi một backup policy mới lỗi, rollback nên về **phiên bản đã phê duyệt** với IAM/region/retention giới hạn, không cho mọi ứng dụng có `BackupAdmin` hay tắt KMS. Với privacy ledger unavailable, đừng mở promotion gate mặc định; phục hồi ledger hoặc dùng fallback có bảo đảm và authority được thiết kế trước.

### 28.5. Lịch sử backup không thể “đổi quá khứ”

Nếu một bản backup cũ đã được tạo không có provenance/integrity hoặc có chứa raw tokens, ký manifest hôm nay chỉ chứng minh **bản dữ liệu đang có từ thời điểm ký**, không chứng minh không ai từng đọc/sửa hoặc bản sao khác không tồn tại trước đó.

Ghi rõ **legacy evidence gaps**, hạn chế truy cập, rotate credentials cần thiết và xử lý hết hạn theo approved migration policy.

## 29. Architecture Decision Record (ADR) mẫu

```text
ADR-143: Privacy-safe backup retention và restore reconciliation

Bối cảnh:
- SaaS đa tenant có profile PII, attachments, audit và object versions.
- Full/incremental/PITR backups có thể giữ dữ liệu đã xóa ở production.
- Immutable backups chống ransomware nhưng không dễ xóa từng record.
- DR restore từ snapshot cũ có thể hồi sinh PII, permissions, sessions,
  webhook secrets hoặc consent state đã thay đổi sau backup.
- Access/restore credentials, region replication và test restores có
  nguy cơ tạo bản sao PII ngoài ranh giới được phê duyệt.

Mục tiêu:
- Backup đạt RPO/RTO và kiểm recoverability theo business policy.
- Dữ liệu cá nhân được tối thiểu hóa, bảo vệ trong creation, storage,
  replication, key usage, read/restore, expiry và deletion.
- Không phục vụ dữ liệu đã xóa/hạn chế theo privacy state hiện hành
  sau khi khôi phục từ snapshot lịch sử.
- Người không có quyền không thể tải/decrypt/restore full backup.
- Retention, legal holds, regions và provider copies có owner/evidence.
- Backup metadata, logs, manifests và restored copies cũng được bảo vệ.

Quyết định:
- Duy trì data/backup inventory theo dataset, classification, purpose,
  retention, regions, key custody, copies, restore owner và evidence.
- Không backup các transient/caches không cần để recovery khi có
  bằng chứng đáp ứng mục tiêu; phân class/retention theo dữ liệu.
- Backup snapshots và replicas chỉ được tạo ở approved regions/vaults,
  có encryption, metadata minimization, retention lifecycle và
  immutable window khi threat model ransomware cần.
- Tách backup writer khỏi restore/decrypt operator; key admin,
  retention/hold admin, privacy reviewer và audit reader có SoD,
  JIT/approval, limited scopes và control-plane audit.
- Không cho production runtime/CI generic account đọc/export toàn
  bộ backups hoặc chọn arbitrary restore destination.
- Quản lý versioned encryption keys và restore key history theo
  dữ liệu còn trong retention; kiểm recovery sau rotation.
- Privacy requests hợp lệ được xử lý trên active datasets và
  logged trong authoritative protected privacy-state ledger có
  high-water mark ngoài rollback domain của source snapshot.
- Restore chỉ vào isolated, egress-restricted environment; replay
  deletion/correction/restriction/consent events sau snapshot cutoff,
  rebuild derived stores và revoke old sessions/grants/credentials.
- Promotion to production bắt buộc safety/privacy verification
  theo trusted watermark/policy version, với independent approval
  và audit; không fail-open khi ledger unavailable.
- WORM/immutable backups có retention ngắn nhất phù hợp mục đích,
  approved legal hold và lịch hủy; nếu không thể xóa chọn lọc,
  không dùng bản cũ cho mục đích thường, re-delete khi restore và
  hủy copies khi đến hạn theo policy đã đánh giá.
- Manifest integrity/authenticated encryption và independent
  verification/restore drills theo rủi ro. Không coi cryptographic
  integrity là bằng chứng privacy completeness.
- Auditing có verified actor, executor, case, backup ref, target,
  key/approval policy, event/outcome; không log plaintext/PII dư.
- Monitor RPO/RTO, over-retention, replica/restore copies,
  key/decrypt events, restore sandbox expiry và privacy replay gaps.
- Test với synthetic data, actual IAM/KMS/provider semantics trong
  sandbox được phép; negative/concurrency/fault injection tests.

Phương án cân nhắc:
- Giữ backup vĩnh viễn, cho mọi engineer restore khi cần.
- Chỉ mã hóa backup rồi coi đã đáp ứng privacy.
- Dùng chung một key toàn backup và xóa key khi một user yêu cầu.
- Sửa/xóa ngẫu nhiên bytes trong immutable full snapshots.
- Đặt re-deletion ledger trong cùng snapshot rồi replay khi restore.
- Bỏ kiểm privacy khi DR gấp để đạt RTO.
- Không giữ backup nào để tránh retention of deleted data.
- Chọn retention có hạn + protected isolated restore + current
  privacy-state reconciliation + strict access/key controls (chọn).

Lý do:
- Data minimization và retention giảm phạm vi/độ dài phơi lộ PII.
- Access controls/key separation hạn chế blast radius khi app/CI RCE.
- Separate privacy ledger ngăn restore cũ làm mất lịch sử yêu cầu.
- Quarantine/promotion gate ngăn sản phẩm dùng dữ liệu chưa reconcile.
- Immutable retention và isolated copies bảo vệ ransomware/recovery
  trong khi lifecycle policy giới hạn việc giữ dữ liệu quá mức.
- Control-plane audit, metadata protection và recovery tests chứng
  minh ranh giới có hiệu lực thay vì chỉ tồn tại trên giấy.

Đánh đổi:
- RPO/RTO có thể chịu overhead do key authorization và privacy replay.
- Quản lý high-water marks, backup cutoff, schema versions và
  derived stores khiến DR controller phức tạp hơn.
- Ledger là dependency quan trọng cần replication và audit độc lập.
- WORM retention có thể ngăn erasure chọn lọc trong một khoảng; cần
  pháp lý/compliance review và minh bạch về residual copies.
- Per-class/per-tenant backups/keys tăng cost, operational burden.
- Restore thật với PII chỉ nên dùng khi có approval/isolation;
  synthetic tests có thể không phơi hết các lỗi production.
- Deletion evidence provider/replication có thể không tức thì.

Tiêu chí chấp nhận:
- Không có arbitrary full-backup read/decrypt/restore bằng app role.
- Restore request sai target region/account/approval bị từ chối trước
  KMS decrypt hoặc tạo temp volume.
- Không có production promotion nếu trusted privacy ledger thiếu
  hoặc replay/verification chưa PASS theo cutoff/watermark.
- Một user đã xóa/correction sau snapshot không bị phục hồi thành
  active state; old grants/sessions/consent cũng được xử lý đúng.
- DR sandbox không gửi outbound production email/provider callbacks
  và bị cleanup theo TTL.
- Backup cũ trong retention vẫn restore được sau key rotation.
- Backup ngoài retention và không có hold được dọn theo lifecycle,
  kiểm cả replicas/versions/derived recovery copies trong scope.
- Backup corruption/tampering/rollback không bị coi là verified.
- Audit và alert ghi decrypt/restore/retention/hold changes, privacy
  replay status và verifier heartbeat; không lộ raw PII/secrets.
- Tests chứng minh recovery objectives và privacy invariants,
  không chỉ phản hồi HTTP hoặc config flags.

Rủi ro còn lại:
- Một số historical records vẫn trong WORM/full backups tới expiry;
  cần retention được phê duyệt, hạn chế truy cập và re-deletion.
- Một compromise cùng lúc của cloud owner/key admin/ledger authority
  có thể vượt nhiều layers; SoD, independent evidence cần duy trì.
- Provider-managed copies và legal requirements có giới hạn kiểm soát;
  cần contract, owners và retention/evidence thực tế.
- Restore điểm cũ có thể không phục hồi những updates mới; privacy
  events và business reconciliation cần xử lý rõ.
- Crypto-shredding không bảo đảm xóa khi có plaintext/shared keys;
  erasure claim phải dựa trên actual data/key/copy inventory.
```

## 30. Checklist review privacy trong backup

### 30.1. Phạm vi và rủi ro

- [ ] Đã liệt kê primary DB, snapshots, full/incremental/PITR, WAL, object versions, replicas, archives và restored test copies.
- [ ] Đã phân loại PII, credentials, special categories và metadata nhạy cảm ở từng backup class.
- [ ] Có data owner, security/privacy owner và operator của từng dataset/policy.
- [ ] Backup purpose và những cách dùng không được phép được ghi rõ.
- [ ] RPO, RTO, retention, class và geographic scope có nguồn phê duyệt.
- [ ] Threat model bao gồm app RCE, insider/support, backup admin, cloud/KMS admin, CI và third-party providers.
- [ ] Có sơ đồ tạo/truyền/lưu/replicate/decrypt/restore/expire, với trust boundaries cụ thể.
- [ ] Catalog không bỏ qua provider-managed snapshots, offline copies, old versions hoặc CI/local dumps.
- [ ] Có kiểm rủi ro liên tenant khi full DB backup chứa nhiều customer datasets.

### 30.2. Data minimization, purpose và retention

- [ ] Không sao lưu transient data/log chứa secrets nếu không cần cho recovery theo policy.
- [ ] Dữ liệu cần phục hồi đủ nhất quán, tránh xóa nhầm làm hỏng RPO/RTO.
- [ ] Các class dữ liệu có retention phù hợp thay vì một thời hạn vô hạn chung.
- [ ] Incremental/full backup chains và PITR dependencies được tính khi lifecycle xóa.
- [ ] Object versions, noncurrent objects, multipart uploads và replicas đều có lifecycle.
- [ ] Backup metadata names/paths dùng opaque IDs hoặc bảo vệ bằng ACL nếu chứa thông tin nhạy cảm.
- [ ] Legal holds có approval/case, owner, review và release process; không tự kéo dài vô thời hạn.
- [ ] Over-retention alerts xác định bản sao quá hạn, lý do hold và xử lý thực tế.
- [ ] Provider/subprocessor copies có evidence về retention/deletion trong phạm vi contract.
- [ ] Backup không được tự dùng cho analytics/marketing/debug ngoài purpose được duyệt.
- [ ] Development/test ưu tiên synthetic data hoặc data minimization có căn cứ, không copy production full backup tùy tiện.

### 30.3. Encryption và keys

- [ ] Authenticated transport bảo vệ backup creation/replication/restore hops.
- [ ] Encryption at rest và metadata protection được review cho đúng storage capability.
- [ ] Thực hiện encryption qua thư viện/managed feature được duyệt; không tự viết crypto.
- [ ] Backup encryption key custody, DEK/KEK scope, rotation và trust history có owner.
- [ ] Application service không mặc nhiên có `kms:Decrypt` mọi historical backups.
- [ ] Restore operator dùng JIT/approval để decrypt cho đúng case/target/dataset.
- [ ] Key admin không tự được interactive read mọi PII nếu policy không cho.
- [ ] Key rotation không phá decrypt của backups còn trong retention; restore drill đã kiểm.
- [ ] Key deletion/crypto-shredding claim được chứng minh trên all copies/key versions, không suy từ một API call.
- [ ] Khi key compromise có runbook rotate/revoke/rewrap, impact analysis và evidence.
- [ ] Secrets trong restored config/session store được re-provision/revoke theo trạng thái hiện hành.

### 30.4. IAM, tenant và vùng địa lý

- [ ] Backup writer, restore/decrypt, retention/hold, privacy reviewer, KMS admin và audit verifier được tách roles.
- [ ] Effective permissions gồm role inheritance, owner, emergency grants, resource policies và CI/CD đã được kiểm.
- [ ] Không có arbitrary restore destination hoặc bucket do requester tự chỉ định ngoài approved scope.
- [ ] Tenant admin không được tải global snapshot chứa tenants khác.
- [ ] Restore/selective export được thực hiện trong boundary có resource authorization và tenant isolation.
- [ ] Backup storage/replication/restore locations nằm trong approved policy; metadata transfers cũng được đánh giá.
- [ ] Vendor/subprocessor và cross-border requirements đã được bộ phận có thẩm quyền xem xét.
- [ ] Recovery IAM không dùng shared root credentials hoặc long-lived generic admin keys khi có giải pháp scoped hơn.
- [ ] Backup catalog/manifest reader có pagination, ACL, access audit, tránh enumerate tenants/datasets.
- [ ] Control-plane IAM/retention/region changes có review, audit và anomaly alert.

### 30.5. Restore an toàn và privacy reconciliation

- [ ] Restore request có verified actor, incident/change purpose, target, approval, TTL và policy version.
- [ ] Worker xác minh runtime grant/scope trước khi decrypt/mount snapshot.
- [ ] Restore chỉ mở trong sandbox cách ly, không public ingress/egress tùy ý.
- [ ] Old secrets/sessions, webhooks, provider credentials, admin grants được vô hiệu hóa/cập nhật.
- [ ] Privacy-state ledger hoặc nguồn tương đương **độc lập với snapshot đang được restore**.
- [ ] Có trusted cutoff/high-water mark của snapshot và privacy ledger; không chỉ tin wall-clock.
- [ ] Privacy re-deletion, corrections, restrictions và consent withdrawal trong scope được replay có tính idempotent.
- [ ] Rebuild caches, indexes, object links và derived data theo policy sau replay.
- [ ] Xử lý race khi privacy ledger có event mới trong thời gian restore, có promotion barrier đã được chứng minh.
- [ ] Không promote sản phẩm nếu ledger thiếu, integrity fail hoặc reconciliation incomplete theo policy.
- [ ] Security and privacy gates có evidence/audit riêng, không chỉ `privacyChecked=true` trong body.
- [ ] Test restore tạo copies có owner, TTL, cleanup và audit khi expired.
- [ ] Không phát outbound emails/payments/webhooks thật từ môi trường restore test.
- [ ] DR drill kiểm không hồi sinh deleted profile, revoked role/session hoặc unauthorized consent.

### 30.6. Integrity, deletion và evidence

- [ ] Backup created, persisted, integrity verified và restore tested là statuses khác nhau.
- [ ] Checksums/authenticated encryption/manifest signature được dùng theo threat model.
- [ ] Trusted signature/checkpoint/manifest không nằm cùng blast radius với adversary có thể sửa toàn bộ storage.
- [ ] Backup rollback về snapshot cũ được phát hiện hoặc phải được quyết định có chủ đích theo recovery plan.
- [ ] WORM/immutable semantics, admin bypass, retention và object versions được kiểm bằng actual behavior.
- [ ] Evidence về xóa backup nhận diện cả replicas/versions, không chỉ current key/object.
- [ ] Legal hold không bị xóa trái phép; khi kết thúc, lifecycle được khôi phục đúng.
- [ ] Không hứa “xóa vĩnh viễn mọi nơi” nếu chưa xác minh provider/keys/plaintext copies.
- [ ] Audit access, decrypt, restore, replication, policy changes, privacy replay và promotion có actor/executor/outcome.
- [ ] Security audit không chứa raw PII, tokens, full backup URLs, KMS material hay private keys.
- [ ] Audit verifier/backup verifier có heartbeat, interval và alerts khi mất cập nhật.

### 30.7. Kiểm thử và vận hành

- [ ] Negative tests thực với IAM/KMS/target region chặn read/decrypt/restore ngoài quyền.
- [ ] Có test restore snapshot cũ chứa subject đã xóa/corrected/restricted, không cho serve sai.
- [ ] Có test ledger unavailable/corrupt/rollback/high-water mark stale khiến promotion bị chặn.
- [ ] Có test concurrency giữa privacy request mới và final promotion.
- [ ] Có test retry/idempotency cho restore job, deletion replay và provider side effects.
- [ ] Có test object versions/replicas/over-retention/legal holds thực theo storage semantics.
- [ ] Có test key rotation và key version recovery cho backup cũ.
- [ ] Có test restored environment isolation, old secrets disabled và cleanup after TTL.
- [ ] Restore drill chứng minh đúng mục tiêu RTO/RPO mà không bỏ privacy gate.
- [ ] Metrics theo dõi backup health, restore success, over-retention, replica drift, unauthorized decrypt, privacy ledger lag.
- [ ] Incident runbooks có owner, case, fail-secure behavior, review và chain of custody.
- [ ] ADR ghi rõ accepted tradeoffs giữa ransomware/WORM, privacy deletion, availability và provider limitations.

## 31. Câu hỏi tự đánh giá

1. Vì sao backup cũng nằm trong phạm vi privacy by design dù user không truy cập trực tiếp?
2. Backup, snapshot, replica, archive và export khác nhau ở mục tiêu/rủi ro nào?
3. Một bản backup mã hóa có tự được phép giữ vô thời hạn không? Vì sao?
4. Data minimization trong backup có thể làm giảm exposure như thế nào?
5. Vì sao loại toàn bộ WAL/incremental backups có thể phá recovery objectives?
6. RPO, RTO và retention khác nhau như thế nào?
7. Những loại PII/secrets nào có thể xuất hiện trong metadata hoặc backup manifests?
8. Tại sao tên backup chứa email/user name vẫn có thể gây rò rỉ dù payload encrypted?
9. Một catalog đầy đủ cần theo dõi những bản sao ngoài primary DB?
10. Vì sao “Delete current object” không chứng minh old versions/replicas đã bị xóa?
11. Key scope theo tenant/class giúp giảm blast radius ra sao?
12. Encryption in transit, at rest và authenticated integrity giải quyết các mối đe dọa khác nhau thế nào?
13. Vì sao backup writer không nhất thiết cần quyền decrypt mọi historical backups?
14. KMS key admin có nên mặc nhiên được quyền đọc mọi bản backup plaintext không?
15. Crypto-shredding là gì và nó có các điều kiện/giới hạn nào?
16. Vì sao xóa key dùng chung để xóa một user có thể phá dữ liệu của nhiều tenants?
17. Key rotation có thể làm một backup cũ không còn restore được như thế nào?
18. Một full DB snapshot chứa nhiều tenants đặt ra rủi ro gì cho selective restore?
19. Tại sao private subnet không tự đủ bảo vệ backup vault?
20. Cross-region backup/restore cần kiểm những ràng buộc nào?
21. Một provider-managed snapshot có thể tồn tại sau khi application xóa object ra sao?
22. Bật WORM/immutability giúp bảo vệ trước ransomware nhưng gây đánh đổi privacy nào?
23. Versioning có tự bảo đảm mọi principal không thể xóa dữ liệu không?
24. Vì sao retention/hold phải có owner và review, không thể gắn `legalHold=true` tùy tiện?
25. Một encrypted backup có checksum hợp lệ có tự chứng minh nó đã đáp ứng privacy yêu cầu hiện tại không?
26. Một signed backup manifest có thể bị attacker rollback về bản cũ hợp lệ như thế nào?
27. Khi restore backup từ trước ngày user yêu cầu xóa, điều gì có thể xảy ra?
28. Vì sao privacy-deletion ledger không nên nằm duy nhất trong chính snapshot đang được restore?
29. Ledger cần những trường, sequence và trust properties gì để replay an toàn?
30. Re-deletion phải xử lý những stores nào ngoài customer_profiles table?
31. Làm sao kiểm một yêu cầu correction/withdrawal consent sau snapshot được tái áp dụng?
32. Vì sao một backup có thể giữ historical PII trong một khoảng mà không tự cho phép dùng lại dữ liệu đó sau restore?
33. Nếu ledger không khả dụng trong DR, fail-secure behavior nên được định nghĩa thế nào?
34. Một privacy replay controller có thể sai khi chỉ dùng snapshot wall-clock cutoff ra sao?
35. Tại sao cần consistent snapshot sequence/LSN hoặc watermark đáng tin?
36. Race giữa privacy request mới và promotion có thể làm hồi sinh data như thế nào?
37. Vì sao reapply deletion events cần idempotent khi worker retry?
38. Một restore environment chưa kiểm có thể gây exfiltration qua những đường egress nào?
39. Vì sao nên tắt email/webhooks/payment provider thật trong restore test?
40. Restored sessions, roles và old secrets có thể gây security/privacy incident như thế nào?
41. Phân biệt restore approval, actual restore outcome và privacy gate PASS.
42. Chỉ có HTTP `403` cho unauthorized restore có đủ chứng minh không có temp decrypted volume không?
43. Tại sao backup access/decrypt/retention changes cần audit độc lập?
44. Những metrics nào phát hiện backup over-retention và restore test copies bị bỏ quên?
45. Vì sao `integrity_failure_count=0` có thể vô nghĩa nếu verifier ngừng chạy?
46. Legal hold được phê duyệt ảnh hưởng erasure/lifecycle như thế nào mà không tạo quyền lưu mọi thứ vô thời hạn?
47. Khi một tenant chấm dứt hợp đồng, cần xử lý những loại data/copies/grants nào?
48. Vì sao production snapshot không nên mặc nhiên được dùng làm development test data?
49. Một test với synthetic data có ưu điểm và giới hạn gì so với DR drill trên dữ liệu thật?
50. Khi backup và manifest/hash của nó nằm cùng một vùng attacker kiểm soát, tính integrity có giới hạn nào?
51. Vì sao “backup creation succeeded” không đồng nghĩa “restore recoverable”?
52. Một restore cũ có thể chứa credentials/permissions đã revoke; cần cổng kiểm nào?
53. Khi legal hold active và backup retention hết hạn, lifecycle nên làm gì?
54. Khi mất encryption key trước khi backup hết retention, có những tác động recovery nào?
55. Tại sao cần test actual IAM/KMS/object-lock behavior trong sandbox, không chỉ đọc config?
56. Trong policy-as-code về backup, những trường nào bắt buộc được review theo data classification?
57. Vì sao hạn chế download raw global snapshot khác với hạn chế restore kỹ thuật vào một target được duyệt?
58. Privacy-safe restore có thể làm tăng RTO; thiết kế nào giảm ảnh hưởng mà không bỏ re-deletion?
59. Khi phát hiện backup bị giữ quá hạn, cần phân biệt valid hold, chain dependency và lifecycle failure ra sao?
60. Hãy nêu ít nhất năm tiêu chí chấp nhận cho ADR về backup bảo vệ riêng tư và năm rủi ro còn lại.

**Ghi nhớ:** **Privacy trong backup** là bảo vệ **toàn bộ vòng đời bản sao**, không chỉ mã hóa một file dump. Hãy biết dữ liệu nằm ở đâu, giảm dữ liệu không cần thiết, chọn **retention có căn cứ**, quản lý region/provider, tách quyền backup writer khỏi **decrypt/restore**, bảo vệ metadata và keys, dùng immutable storage trong phạm vi bảo đảm thực tế. Khi DR từ snapshot cũ, **không được mặc nhiên đưa dữ liệu vừa khôi phục lên phục vụ**: phải áp dụng lại privacy deletion/correction/restriction từ nguồn đáng tin độc lập, cập nhật policy/credentials, kiểm integrity, cách ly egress và xác minh kết quả trước promotion. Một kiến trúc tốt vừa **khôi phục được hệ thống**, vừa **không hồi sinh dữ liệu đã bị xóa hoặc mở rộng quyền ngoài ý muốn**, và có bằng chứng về từng quyết định.
