# Xóa backup hết hạn: bảo vệ password verifier trong toàn bộ vòng đời sao lưu

**Chương:** Backup và khôi phục  
**Chủ đề:** Xóa backup hết hạn  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao backup database chứa password verifier vẫn là **tài sản xác thực nhạy cảm**, dù không lưu plaintext password.
2. Phân biệt **hết hạn theo retention policy**, đủ điều kiện xóa, bị giữ bởi legal/security hold và thực sự đã xóa khỏi các lớp lưu trữ.
3. Lập bản đồ phụ thuộc giữa full backup, incremental backup, snapshot, replica, archive, object version, backup catalog và bản sao disaster recovery trước khi xóa.
4. Thiết kế quy trình xóa backup có kiểm soát, tránh xóa nhầm **restore point duy nhất** hoặc phá vỡ RPO/RTO.
5. Hiểu giới hạn của deletion API, object lifecycle, immutable/WORM storage, crypto-erasure và secure deletion trên SSD/cloud storage.
6. Bảo vệ password verifier, salt, pepper, KDF metadata, audit logs và key material trong backup, trong lúc retention và sau khi xóa.
7. Tạo bằng chứng kiểm toán về quyết định xóa mà **không đưa password hash, pepper hoặc dữ liệu credential vào audit log**.
8. Kiểm thử retention, legal hold, dependency chain, restore, deletion và incident response bằng dữ liệu giả.

## 1. Vì sao backup hết hạn là vấn đề bảo mật của password hashing?

Một database xác thực có thể lưu:

- Encoded verifier của Argon2id.
- Bcrypt string và cost.
- Salt, KDF parameters và derived digest.
- Metadata scheme/version, input profile và credential revision.
- Account state, MFA enrollment metadata và session/security versions.

Một password verifier không phải ciphertext để giải mã, nhưng người có bản sao verifier có thể thực hiện **offline password guessing**. Họ không cần gọi login API, nên rate limit và lockout ở server không giới hạn được các phép thử trên máy riêng.

Backup thường sao chép chính dữ liệu đó:

~~~text
Primary credential database
  ├─ Full backup
  ├─ Incremental backup
  ├─ Snapshot
  ├─ Cross-region copy
  ├─ Archive tier
  ├─ Disaster recovery copy
  └─ Restore test copy
~~~

Nếu chỉ xóa account hoặc password verifier khỏi primary, những bản sao trước đó có thể vẫn chứa verifier cũ. Ngược lại, xóa backup không đúng cách có thể làm mất khả năng phục hồi dữ liệu sau ransomware, corruption hoặc lỗi triển khai.

Vì vậy cần cân bằng hai yêu cầu:

- **Giữ backup đủ lâu và đủ độc lập** để phục hồi theo chính sách vận hành.
- **Xóa backup khi hết mục đích lưu giữ**, giảm lượng credential material còn tồn tại và bề mặt bị lộ.

> Backup hết hạn cần được xử lý theo một quy trình có thể kiểm chứng: xác định retention, kiểm tra hold và dependency, xác nhận restore coverage, xóa đúng bản sao, rồi lưu bằng chứng không chứa secrets.

### Hash trong backup vẫn hỗ trợ offline guessing

Giả sử database hiện tại dùng Argon2id với salt riêng và work factor phù hợp. Backup của tuần trước có thể chứa:

~~~text
account_id
password_scheme = bcrypt
password_verifier = [encoded verifier cũ]
credential_revision = 17
updated_at = [thời điểm]
~~~

Người dùng có thể đã đổi password sau thời điểm backup. Nếu backup bị lộ, attacker vẫn có thể thử đoán password cũ. Nếu password được tái sử dụng ở dịch vụ khác, tác động có thể vượt ra ngoài hệ thống ban đầu.

**Không nên coi backup cũ vô hại chỉ vì password đã được đổi trên primary.** Một verifier lịch sử vẫn có giá trị tấn công cho tới khi bản sao được bảo vệ hoặc hết vòng đời.

## 2. Phân biệt hết hạn, đủ điều kiện xóa và đã xóa

Ba trạng thái này không giống nhau:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Active retention** | Vẫn nằm trong thời hạn lưu giữ | Giữ và bảo vệ |
| **Expired by policy** | Đã qua thời điểm retention thông thường | Đưa vào kiểm tra eligibility |
| **On hold** | Có legal hold, security incident hold hoặc yêu cầu bảo toàn | Không xóa theo lifecycle thông thường |
| **Dependency protected** | Là thành phần cần thiết cho restore chain hoặc DR point còn hiệu lực | Giữ cho tới khi dependency được thay thế |
| **Eligible for deletion** | Hết retention, không hold và không còn dependency bắt buộc | Có thể đưa vào quy trình xóa |
| **Deletion requested** | Đã có quyết định và yêu cầu xóa | Chờ provider/worker xử lý |
| **Deletion in progress** | Đang xóa object/version/replica/index theo phạm vi | Theo dõi tiến độ |
| **Deletion confirmed at configured layer** | Hệ thống lưu trữ xác nhận trạng thái đã xóa theo semantics của nó | Lưu bằng chứng và giới hạn tuyên bố |
| **Residual copy under separate retention** | Còn bản sao trong backup khác, archive hoặc legal hold | Tiếp tục quản lý theo retention tương ứng |

Một object có trường ngày hết hạn **không tự động có nghĩa có thể xóa ngay**. Nó có thể đang được giữ bởi legal hold, là full backup cha của một incremental chain, hoặc là bản sao DR duy nhất đáp ứng RPO.

Tương tự, API trả thành công khi yêu cầu xóa một object không nhất thiết chứng minh mọi bản sao vật lý, replica, cache, archive và backup của provider đã bị xóa tức thì.

### Nguyên tắc quan trọng

- **Expired** là kết quả tính toán theo policy.
- **Eligible** là kết quả kiểm tra hold/dependency/restore coverage.
- **Deleted** phải được xác định theo semantics và bằng chứng của từng storage layer.

Không gộp ba trạng thái thành một cờ Boolean kiểu expired=true rồi xóa ngay.

## 3. Backup chứa những gì trong hệ password hashing?

Một bản backup database có thể chứa nhiều loại dữ liệu khác nhau:

| Thành phần | Có thể xuất hiện trong backup? | Mối quan tâm |
| --- | --- | --- |
| Password verifier | Có | Offline guessing nếu bị lộ |
| Salt | Có | Không bí mật, nhưng đi cùng verifier |
| Argon2id m/t/p và version | Có | Hỗ trợ verify và phân tích cost |
| bcrypt prefix/cost | Có | Cho biết scheme/chi phí legacy |
| scrypt N/r/p hoặc PBKDF2 PRF/iterations | Có | Metadata cần để verify |
| Unicode input profile | Có | Cần để xác minh password cũ nhất quán |
| Pepper secret | Không nên nằm trong credential DB backup | Là secret ngoài DB, cần quản lý riêng |
| Pepper key ID | Có thể | Chỉ là metadata tham chiếu key |
| MFA recovery code verifier | Có thể | Có thể là authenticator material nhạy cảm |
| Reset token verifier/state | Có thể | Cần bảo vệ chống replay |
| Session/revocation state | Có thể | Khôi phục cũ có thể làm phiên đã thu hồi sống lại |
| Account PII | Có | Privacy, retention và quyền truy cập |
| Audit events | Có thể | Cần giữ theo retention riêng, không mang secrets |

### Tách pepper khỏi backup database

Pepper là secret được quản lý ngoài database, ví dụ qua secret manager, KMS hoặc HSM. Không đưa raw pepper vào cùng backup chứa password verifiers. Nếu pepper được lưu trong một backup hệ thống secrets riêng, backup đó có **retention, ACL, encryption và deletion workflow riêng**.

Nếu backup DB bị lộ nhưng pepper vẫn an toàn, một số sơ đồ pepper được thiết kế tốt có thể giảm khả năng offline guessing. Nhưng không được coi pepper là lý do giảm work factor hoặc log password hash. Nếu cả DB backup và pepper backup cùng bị lộ, lớp bảo vệ bổ sung đó có thể mất tác dụng.

## 4. Lập inventory trước khi xóa

Không thể xóa an toàn nếu không biết backup nào đang tồn tại và chúng phụ thuộc vào nhau ra sao.

Một inventory hữu ích có thể có:

~~~text
backup_id
dataset_id
source_system
backup_type
created_at_utc
retention_until_utc
storage_location
storage_class
encryption_key_reference
parent_backup_id
dependency_set
replica_locations
object_version_ids
immutable_until_utc
legal_hold_state
security_hold_state
restore_validation_state
deletion_state
~~~

Các trường trên là mô hình minh họa, không phải schema chuẩn bắt buộc.

### Inventory cần bao phủ

- Full backups.
- Incremental/differential backups.
- Database snapshots và volume snapshots.
- Cross-region/cross-account copies.
- Object versions và delete markers.
- Archive/cold storage.
- Backup catalogs và indexes.
- DR copies và recovery vaults.
- Export files do support/admin tạo.
- Restore-test copies và temporary staging environments.
- Backup của logs, queues và secret-management systems nếu có.

### Không chỉ tìm tên file

Một backup có thể nằm dưới object key, snapshot ID, database recovery point, vault recovery point hoặc version ID. Tên file và ngày tạo không đủ để xác định toàn bộ bản sao.

Inventory phải được đồng bộ từ **backup catalog và storage provider metadata**, có timestamp cập nhật, owner và nguồn dữ liệu rõ. Nếu catalog không đáng tin hoặc thiếu vùng, không tự kết luận đã tìm đủ.

### Phân loại dữ liệu trước khi xóa

Có thể gắn nhãn theo dataset:

- **AUTH_CREDENTIALS:** password verifiers và account security state.
- **AUTH_AUDIT:** sự kiện xác thực đã giảm dữ liệu nhạy cảm.
- **SECRETS:** pepper/key material và secret metadata.
- **APPLICATION_DATA:** dữ liệu ứng dụng khác.
- **ANALYTICS:** dữ liệu tổng hợp/đã giảm định danh.

Việc phân loại giúp áp dụng retention và quyền truy cập khác nhau. Không đưa password hash vào analytics chỉ để giữ lịch sử; nếu cần audit migration, lưu **scheme/policy/revision/outcome**, không cần verifier.

## 5. Xác định retention policy

Retention policy nên xác định rõ:

- **Dataset nào** được sao lưu.
- Backup được tạo theo lịch nào.
- Giữ bao nhiêu recovery points.
- Retention thông thường và archive retention.
- Legal/security hold có thể tạm dừng xóa ra sao.
- Bản sao cross-region/cross-account có thời hạn riêng không.
- Khi nào backup trở thành eligible for deletion.
- Ai phê duyệt ngoại lệ.
- Bằng chứng xóa được giữ bao lâu.
- Khi nào cần restore test trước khi loại bỏ một recovery point.

### Ví dụ policy minh họa

~~~yaml
dataset: auth-credential-db
timezone: UTC
schedule:
  daily: enabled
  weekly: enabled
  monthly: enabled
retention:
  daily_days: 14
  weekly_weeks: 8
  monthly_months: 12
holds:
  legal_hold_blocks_deletion: true
  security_incident_hold_blocks_deletion: true
deletion:
  require_dependency_check: true
  require_restore_coverage: true
  require_audit_record: true
  require_approval_for_manual_delete: true
~~~

Các thời hạn chỉ là **giá trị ví dụ**, không phải khuyến nghị pháp lý hay thời hạn chuẩn cho mọi tổ chức. Retention phải được xác định theo RPO/RTO, nghĩa vụ hợp đồng, quy định áp dụng, threat model và chi phí vận hành.

### Retention không nên chỉ dựa trên ngày tạo

Một backup được tạo ngày X có thể được giữ tới ngày Y. Nhưng nếu có legal hold hoặc security incident hold phát sinh trong thời gian đó, policy có thể cần **đóng băng việc xóa**. Một backup cũ cũng có thể là dependency của recovery point mới hơn.

Do đó eligibility cần được tính tại thời điểm xóa, không chỉ tại thời điểm lập lịch.

## 6. Full, incremental và differential: dependency chain quyết định thứ tự xóa

Một số hệ thống backup không tạo mỗi recovery point thành một object độc lập.

~~~text
Full backup F1
  ├─ Incremental I1
  │    └─ Incremental I2
  │         └─ Incremental I3
  └─ Recovery point cần F1 + I1 + I2 + I3
~~~

Nếu xóa F1 hoặc I2 khi recovery point còn phụ thuộc vào chúng, restore có thể không thực hiện được.

### Phân biệt loại backup

| Loại | Nội dung | Hệ quả khi xóa |
| --- | --- | --- |
| **Full** | Một bản đầy đủ tại thời điểm backup | Có thể là gốc của nhiều incremental chains |
| **Incremental** | Chỉ phần thay đổi từ một điểm trước | Có thể cần tất cả parent trong chain |
| **Differential** | Thay đổi kể từ full backup gần nhất | Cần full backup gốc |
| **Snapshot** | Trạng thái tại một thời điểm, có thể dùng copy-on-write | Có thể chia sẻ block với snapshot khác |
| **Continuous log/WAL archive** | Log để phục hồi tới thời điểm cụ thể | Cần giữ đoạn log phủ recovery window |
| **Export/archive** | Một bản độc lập hoặc gói dữ liệu | Cần biết định dạng, key và metadata đi kèm |

### Xóa theo dependency, không theo thứ tự thời gian đơn giản

Một cách tiếp cận:

1. Xác định tất cả recovery points còn trong retention.
2. Dựng dependency graph giữa full, incremental, WAL/log và snapshot.
3. Đánh dấu các node được recovery point còn hiệu lực tham chiếu.
4. Đánh dấu node bị hold.
5. Chỉ chọn các node không còn được tham chiếu và đủ điều kiện xóa.
6. Xác minh sau xóa rằng các recovery points còn lại vẫn có thể restore.

Không xóa parent chỉ vì parent đã qua thời hạn riêng nếu child còn phụ thuộc và policy không có cơ chế materialize/compact chain an toàn.

### Ví dụ

~~~text
F1: hết retention thông thường
I1: còn retention 5 ngày và phụ thuộc F1
I2: còn retention 2 ngày và phụ thuộc I1

Không thể xóa F1 ngay nếu I1/I2 chưa được thay thế
bằng recovery point độc lập hoặc chain mới.
~~~

Nếu hệ thống hỗ trợ synthetic full hoặc consolidation, cần xác nhận operation đã hoàn tất và restore test thành công trước khi xóa các thành phần nguồn.

## 7. Kiểm tra restore coverage và RPO/RTO trước deletion

**Xóa backup quá sớm** có thể khiến hệ thống không đáp ứng mục tiêu khôi phục.

- **RPO (Recovery Point Objective):** mức dữ liệu mất tối đa tổ chức chấp nhận.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

Backup hết hạn về mặt retention nhưng nếu xóa nó làm mất recovery coverage cho khoảng thời gian cần thiết, việc xóa chưa chắc đủ điều kiện.

### Các câu hỏi cần trả lời

1. Sau khi xóa, còn ít nhất một recovery point hợp lệ trong từng khoảng policy yêu cầu không?
2. Có full backup độc lập hoặc chain incremental đầy đủ không?
3. WAL/transaction logs có đủ để replay đến thời điểm cần không?
4. Các encryption keys cần để restore có còn khả dụng?
5. Backup catalog và metadata restore có còn tồn tại?
6. Restore đã được test gần đây chưa?
7. Bản sao DR ở region/account độc lập có đáp ứng mục tiêu?
8. Việc xóa có ảnh hưởng legal hold hoặc incident investigation?
9. Có bản sao nào bị quên trong archive, object version hoặc temporary restore environment?

### Không dùng “backup mới hơn” làm bằng chứng duy nhất

Một backup mới hơn có thể bị corruption, thiếu WAL, không tương thích schema hoặc không giải mã được do key đã bị xóa. Trước khi xóa recovery point cũ, cần **bằng chứng restore coverage** theo chính sách của hệ thống.

Không nhất thiết restore từng backup trước khi xóa. Nhưng cần có quy trình test đại diện, kiểm tra integrity và xác minh các dependency quan trọng.

## 8. Legal hold và security incident hold

Có thể có những trường hợp dữ liệu đã hết retention thông thường nhưng không được xóa vì:

- Yêu cầu bảo toàn chứng cứ trong litigation.
- Điều tra sự cố bảo mật.
- Yêu cầu kiểm toán hoặc hợp đồng.
- Quy trình điều tra gian lận.
- Nghĩa vụ lưu giữ được xác định bởi tổ chức/pháp chế.

### Hold phải là trạng thái rõ ràng

Một hold record có thể gồm:

~~~text
hold_id
dataset_id
backup_id hoặc scope
hold_type
created_at
created_by
approved_by
reason_code
review_due_at
released_at
release_authority
~~~

Không lưu password hash hoặc dữ liệu credential nguyên dạng trong metadata của hold. Chỉ lưu reference tới backup và lý do/authority theo chính sách.

### Kiểm tra hold tại hai thời điểm

- Khi lập kế hoạch xóa.
- Ngay trước khi thực hiện thao tác xóa.

Vì hold có thể được thêm sau khi job đã được lên lịch. Một job có thể tính eligibility lúc 02:00 nhưng tới 02:10 mới xóa; nếu legal hold xuất hiện lúc 02:05, worker phải **kiểm tra lại** trước khi commit.

### Không tự gỡ hold

Chỉ người/quy trình có thẩm quyền mới được release hold. Lifecycle rule tự động không được bỏ qua hold state chỉ vì object đã quá ngày retention.

## 9. Object storage: xóa object có thể chưa xóa mọi version

Một số object stores hỗ trợ versioning. Khi bật versioning, thao tác delete thông thường có thể chỉ tạo **delete marker** hoặc làm version hiện hành không còn hiển thị; các phiên bản trước vẫn tồn tại.

~~~text
Object key: auth-backup-2026-01-01

Version v1: full backup chứa credential verifier
Version v2: metadata update
Delete marker: object không còn hiện ở list mặc định

Nhưng v1/v2 vẫn có thể tồn tại và khôi phục được
cho tới khi các version đó được xóa theo semantics của provider.
~~~

### Những thành phần phải kiểm tra

- Current object version.
- Noncurrent object versions.
- Delete markers.
- Replicated objects ở region/account khác.
- Lifecycle transition tới archive tier.
- Object lock/retention lock.
- Legal hold của từng object/version.
- Multipart upload chưa hoàn tất.
- Inventory reports và backup catalog.
- Temporary restore copies hoặc export.

### Lifecycle rule không tự hiểu mọi dependency nghiệp vụ

Lifecycle rule thường áp dụng theo prefix, tag, age hoặc storage class. Nếu chỉ cấu hình “xóa sau N ngày” mà không kiểm tra dependency, hold và restore coverage, có thể xóa recovery point cần thiết.

Dùng lifecycle automation cho các dataset có **retention đơn giản và dependency đã được quản lý**, còn các backup chain/security-sensitive cần eligibility engine hoặc approval flow phù hợp.

### Không khẳng định object đã biến mất vật lý ngay lập tức

Provider có thể dùng replication, erasure coding, cache hoặc storage layers nội bộ. API delete thường xác nhận trạng thái logic theo hợp đồng dịch vụ; nó không nhất thiết cung cấp bằng chứng mọi physical block đã bị ghi đè ngay lập tức.

Tài liệu deletion evidence cần nói rõ **provider xác nhận điều gì**, không tuyên bố secure erase vật lý nếu không có guarantee tương ứng.

## 10. Immutable backup, WORM và ransomware protection

Backup immutable hoặc WORM (Write Once Read Many) giúp ngăn sửa/xóa trong một khoảng thời gian đã cấu hình. Điều này có ích khi ransomware hoặc attacker có quyền quản trị hệ thống chính tìm cách xóa backup.

Nhưng immutable retention có một hệ quả: **backup không thể bị xóa sớm theo yêu cầu thông thường** trong thời gian lock.

### Tách mục đích

- **Ransomware protection:** giữ bản sao không bị sửa/xóa bởi attacker trong thời gian bảo vệ.
- **Retention compliance:** giữ dữ liệu trong khoảng thời gian policy yêu cầu.
- **Data minimization/deletion:** loại bỏ khi mục đích lưu giữ kết thúc và không còn hold.

Các mục tiêu có thể xung đột. Thiết kế phải chọn thời hạn và cơ chế lock phù hợp, không đặt lock vô hạn một cách tùy tiện.

### Trước khi bật immutable retention

- Chọn thời gian lock theo RPO, threat model và nghĩa vụ lưu trữ.
- Kiểm tra ai có quyền tạo, gia hạn, rút ngắn hoặc gỡ lock.
- Hiểu chế độ compliance/governance của provider và khả năng override.
- Đảm bảo legal hold không bị nhầm với retention lock.
- Test lifecycle sau khi lock hết hạn.
- Có kế hoạch xóa object/version sau thời hạn bảo vệ.
- Không lưu pepper trong cùng backup chỉ vì backup immutable.

### Không cố bypass lock

Nếu backup đang immutable hoặc có legal hold, không tìm cách lách để xóa. Xác minh chính sách, người phê duyệt và điều kiện release. Trong môi trường thực tế, thao tác xóa trái lock có thể làm mất bằng chứng, vi phạm nghĩa vụ hoặc phá vỡ khả năng khôi phục.

## 11. Crypto-erasure: xóa khóa có thể làm dữ liệu không thể giải mã

Một số hệ thống mã hóa backup bằng **data encryption key (DEK)** riêng cho dataset hoặc backup, rồi bảo vệ DEK bằng key encryption key (KEK) ở KMS/HSM.

~~~text
Backup ciphertext
  └─ encrypted with DEK
       └─ DEK wrapped by KEK in KMS/HSM
~~~

**Crypto-erasure** là cách làm dữ liệu đã mã hóa không còn khả năng giải mã bằng cách hủy tất cả bản sao khóa cần thiết, theo một thiết kế đã được đánh giá.

Đây không phải phép màu và không áp dụng được nếu backup không được mã hóa đúng hoặc khóa còn bản sao ở nơi khác.

### Điều kiện cần xác minh

1. Backup được mã hóa bằng **key đủ riêng biệt** cho dataset hoặc phạm vi cần xóa.
2. Tất cả bản sao ciphertext đều phụ thuộc vào key đó.
3. Không còn raw DEK trong logs, memory dumps, config, local files hoặc export.
4. Không còn bản sao DEK được backup riêng hoặc wrapped ở một key hierarchy khác mà vẫn có thể phục hồi.
5. KEK/key material có thể được hủy theo quy trình KMS/HSM và semantics thực tế.
6. Có kiểm soát dual approval, audit và recovery impact.
7. Key deletion không làm mất khả năng restore các dataset khác còn hiệu lực.

### Shared key khiến crypto-erasure phức tạp

Nếu một KEK dùng chung cho hàng nghìn backup, hủy KEK có thể làm mất quyền giải mã tất cả chúng. Nếu chỉ xóa một wrapped DEK nhưng DEK có bản sao khác, dữ liệu vẫn có thể giải mã.

Thiết kế thuận lợi cho crypto-erasure thường dùng **key scope rõ và key riêng theo backup/dataset**, với wrapping hierarchy có thể quản lý. Nhưng tăng số lượng key cũng làm tăng chi phí quản trị, rotation và recovery.

### Key deletion cũng cần retention riêng

Nếu key backup/escrow được giữ lâu hơn ciphertext, xóa ciphertext không nhất thiết là crypto-erasure. Nếu key bị hủy quá sớm, backup còn retention hợp lệ có thể không restore được.

**Không xóa KEK/DEK chỉ vì một backup đã hết hạn** nếu key đó còn cần cho backup khác hoặc recovery point đang giữ. Hãy kiểm tra key-to-object dependency trước.

## 12. Giới hạn của secure delete trên SSD, cloud và distributed storage

Một lệnh delete thông thường có thể chỉ đánh dấu object hoặc block không còn được tham chiếu. Với SSD, wear leveling, garbage collection và remapped blocks khiến việc ghi đè cùng vị trí vật lý không đơn giản như ổ đĩa cũ.

Cloud storage có thể sử dụng replication và erasure coding nội bộ; khách hàng thường không trực tiếp kiểm soát physical media.

### Nên diễn đạt bằng chứng chính xác

| Cách xóa | Có thể khẳng định gì? | Không nên khẳng định gì nếu thiếu guarantee |
| --- | --- | --- |
| Delete API thành công | Provider chấp nhận xóa object theo API contract | Mọi physical block đã bị ghi đè ngay |
| Xóa mọi object versions | Các version được liệt kê và xử lý đã bị xóa theo semantics | Không còn replica/archive nội bộ ngoài phạm vi hợp đồng |
| Lifecycle expiration | Object đủ điều kiện và lifecycle worker đã xử lý theo policy | Xóa tức thì ở tất cả storage tiers |
| Hủy unique encryption key | Dữ liệu phụ thuộc key đó không thể giải mã bằng các bản key còn lại, nếu thiết kế đúng | Mọi dữ liệu plaintext/cache/dump khác cũng đã biến mất |
| Media sanitization do provider xác nhận | Mức xử lý theo chứng nhận/hợp đồng provider | Tự suy ra mức độ từ tên nút Delete |
| Xóa file trên filesystem | File path không còn được truy cập theo filesystem | Các block cũ chắc chắn bị ghi đè |

### SSD và media vật lý

Nếu tổ chức tự quản lý ổ lưu trữ, cần dùng quy trình sanitization được phê duyệt cho loại media, firmware và thiết bị cụ thể. Không mặc định ghi đè file một lần hay nhiều lần là đủ trên SSD.

Với cloud-managed media, dựa trên **provider documentation/attestation và hợp đồng**. Không tự đưa ra tuyên bố vật lý vượt quá những gì provider xác nhận.

## 13. Xóa bản sao theo phạm vi đầy đủ

Một yêu cầu xóa backup có thể cần xử lý nhiều bản sao logic:

~~~text
Backup ID B-2026-001
  ├─ Primary object version
  ├─ Noncurrent object version
  ├─ Cross-region replica
  ├─ Archive copy
  ├─ Backup catalog entry
  ├─ Restore staging copy
  ├─ Export file
  └─ Search/index metadata
~~~

Không phải mọi hệ thống có đủ tất cả các lớp trên, nhưng inventory cần trả lời bản sao nào tồn tại và bản nào nằm ngoài phạm vi.

### Xóa metadata và xóa dữ liệu khác nhau

- Xóa catalog entry có thể chỉ làm mất khả năng tìm thấy backup; object vẫn còn.
- Xóa object có thể để lại catalog entry stale.
- Xóa current version có thể để lại noncurrent version.
- Xóa bản primary có thể không xóa cross-region copy.
- Xóa snapshot có thể không xóa backup export độc lập.
- Xóa index không đồng nghĩa xóa source data.

Quy trình nên dùng **backup_id và copy/version IDs** làm định danh, không chỉ dựa trên tên hoặc prefix.

### Kiểm tra mọi nơi có thể giữ bản sao

- Backup vault.
- Object storage buckets.
- Snapshot service.
- Replication destinations.
- Archive/cold storage.
- DR account/project.
- Restore/test account.
- CI/CD artifacts nếu từng xuất backup test.
- Local admin exports.
- Vendor-managed backup service.
- Data warehouse hoặc analytics nếu đã copy nhầm credential records.

Nếu không có quyền truy cập một lớp lưu trữ hoặc vendor không cung cấp bằng chứng, ghi rõ **phạm vi chưa xác minh**, không tuyên bố xóa hoàn toàn.

## 14. Backup deletion workflow: kiểm tra trước, xóa, xác minh sau

Một quy trình an toàn nên có các trạng thái:

~~~text
DISCOVERED
  ↓
RETENTION_EXPIRED
  ↓
HOLD_CHECKED
  ↓
DEPENDENCIES_CHECKED
  ↓
RESTORE_COVERAGE_CONFIRMED
  ↓
APPROVED_FOR_DELETION
  ↓
DELETION_REQUESTED
  ↓
DELETION_IN_PROGRESS
  ↓
PROVIDER_CONFIRMATION_RECEIVED
  ↓
REPLICA_AND_VERSION_CHECKED
  ↓
DELETION_RECONCILED
~~~

Nếu bất kỳ điều kiện bắt buộc nào thất bại, chuyển sang **BLOCKED / REVIEW_REQUIRED**, không cố tiếp tục.

### Bước 1 — Discover

Lấy inventory từ backup catalog, provider APIs và bản sao được quản lý. Ghi thời điểm inventory và nguồn.

### Bước 2 — Evaluate retention

Tính expiry theo UTC, policy version, dataset class và hold. Tránh dùng đồng hồ client hoặc timezone địa phương không thống nhất.

### Bước 3 — Check holds

Kiểm tra legal hold/security hold ngay trước khi xóa. Nếu trạng thái hold không truy cập được hoặc không chắc chắn, **không xóa**.

### Bước 4 — Check dependency

Xác định full/incremental/WAL/snapshot chains và mọi recovery point còn hiệu lực. Nếu dependency graph thiếu, dừng.

### Bước 5 — Confirm restore coverage

Xác minh còn recovery point thay thế đáp ứng RPO/RTO và encryption keys/metadata vẫn có thể phục hồi.

### Bước 6 — Approve

Với credential backups hoặc thao tác xóa thủ công, yêu cầu người/phê duyệt theo policy. Tách người tạo retention policy, người yêu cầu và người thực hiện khi rủi ro cần dual control.

### Bước 7 — Delete

Xóa đúng object/version/copy IDs theo provider API và quyền tối thiểu. Không dùng prefix wildcard rộng nếu chưa có manifest xác nhận.

### Bước 8 — Verify

Kiểm tra object versions, replicas, archive states, catalog references và các bản sao ngoài vùng. Xác nhận theo semantics từng provider.

### Bước 9 — Reconcile

Cập nhật deletion state và lưu bằng chứng. Nếu một copy thất bại, giữ trạng thái **PARTIAL**, retry có kiểm soát hoặc chuyển incident; không đánh dấu toàn bộ backup đã xóa.

## 15. Pseudocode: eligibility check và dry-run

Đoạn dưới là **pseudocode minh họa**, không gọi API cloud và không xóa file. Mục tiêu là thể hiện các điều kiện phải qua trước khi một backup trở thành eligible.

~~~python
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, timezone

class DeletionDecision(Enum):
    KEEP_RETENTION = "keep_retention"
    BLOCKED_BY_HOLD = "blocked_by_hold"
    BLOCKED_BY_DEPENDENCY = "blocked_by_dependency"
    BLOCKED_BY_RESTORE_COVERAGE = "blocked_by_restore_coverage"
    REVIEW_REQUIRED = "review_required"
    ELIGIBLE = "eligible"

@dataclass(frozen=True)
class BackupRecord:
    backup_id: str
    retention_until: datetime
    legal_hold: bool
    security_hold: bool
    has_live_dependents: bool
    restore_coverage_confirmed: bool
    inventory_complete: bool

def assess_deletion(record: BackupRecord, now: datetime):
    if now.tzinfo is None:
        raise ValueError("Use timezone-aware UTC timestamps")

    if not record.inventory_complete:
        return DeletionDecision.REVIEW_REQUIRED

    if record.legal_hold or record.security_hold:
        return DeletionDecision.BLOCKED_BY_HOLD

    if now.astimezone(timezone.utc) < record.retention_until.astimezone(timezone.utc):
        return DeletionDecision.KEEP_RETENTION

    if record.has_live_dependents:
        return DeletionDecision.BLOCKED_BY_DEPENDENCY

    if not record.restore_coverage_confirmed:
        return DeletionDecision.BLOCKED_BY_RESTORE_COVERAGE

    return DeletionDecision.ELIGIBLE

# Chỉ đánh giá record giả; không thực hiện thao tác xóa.
fixture = BackupRecord(
    backup_id="fixture-auth-backup-001",
    retention_until=datetime(2025, 1, 1, tzinfo=timezone.utc),
    legal_hold=False,
    security_hold=False,
    has_live_dependents=False,
    restore_coverage_confirmed=True,
    inventory_complete=True,
)

decision = assess_deletion(
    fixture,
    datetime(2026, 1, 1, tzinfo=timezone.utc),
)
assert decision is DeletionDecision.ELIGIBLE
~~~

### Vì sao pseudocode chưa có lệnh delete?

Eligibility là **quyết định nghiệp vụ**, còn xóa thực tế phụ thuộc provider, object versions, replication và legal hold. Không nên nhét toàn bộ quyền xóa cloud vào hàm đánh giá đơn giản.

Một implementation thực tế cần tách:

- **Inventory provider adapter:** liệt kê tất cả copies/versions.
- **Retention policy evaluator:** tính expiry/holds.
- **Dependency graph:** kiểm tra chain.
- **Approval service:** ghi nhận quyền phê duyệt.
- **Deletion executor:** xóa đúng identifiers.
- **Verifier/reconciler:** xác nhận trạng thái sau xóa.
- **Audit sink:** ghi metadata không chứa credential.

## 16. Dry-run và manifest trước khi thực hiện

Trước khi xóa hàng loạt, tạo manifest bất biến hoặc được kiểm soát:

~~~json
{
  "job_id": "retention-job-fixture-2026-001",
  "policy_version": "backup-retention-v3",
  "generated_at_utc": "2026-01-15T02:00:00Z",
  "mode": "dry_run",
  "candidate_count": 2,
  "eligible_count": 1,
  "blocked_by_hold_count": 1,
  "items": [
    {
      "backup_id": "fixture-auth-001",
      "decision": "eligible",
      "copy_count": 3
    },
    {
      "backup_id": "fixture-auth-002",
      "decision": "blocked_by_hold",
      "copy_count": 2
    }
  ]
}
~~~

Các ID và thời gian trong ví dụ là giả. Manifest **không cần liệt kê password hash, salt, pepper, raw account rows hoặc dữ liệu backup**.

### Review manifest

- Candidate count có hợp lý với inventory?
- Mọi copy/version có được nhận diện?
- Có legal/security hold mới phát sinh?
- Dependency graph có đầy đủ?
- Restore coverage có chứng cứ?
- Storage location/account/region có đúng?
- Có wildcard hoặc prefix match quá rộng?
- Job có đang dùng policy version hiện hành?
- Có ai đã thay đổi retention/hold sau khi manifest được tạo?
- Manifest có hết hạn và cần tính lại eligibility không?

### Revalidation ngay trước delete

Dry-run lúc 02:00 không đủ để xóa lúc 10:00 nếu state đã thay đổi. Trước mỗi batch hoặc từng item theo rủi ro:

1. Đọc lại hold state.
2. Đọc lại dependency state.
3. Kiểm tra object/version IDs.
4. Xác minh quyền và approval còn hiệu lực.
5. Xác nhận provider target đúng.
6. Chỉ sau đó mới gọi deletion executor.

Nếu inventory thay đổi, manifest cũ cần được **reconcile hoặc regenerate**.

## 17. Xóa backup và các bản sao incremental/archive

Một số tình huống đặc biệt:

### Backup chain được compact

Nếu full/incremental chain được compact thành full backup mới, cần xác nhận:

- Full backup mới hoàn tất và integrity check thành công.
- Restore test theo quy trình được yêu cầu.
- Metadata/catalog tham chiếu đúng chain mới.
- RPO/RTO vẫn đáp ứng.
- Không có recovery point nào còn cần chain cũ.
- Hold không cấm xóa bản nguồn.

Chỉ sau đó mới đánh dấu các thành phần cũ eligible.

### Archive tier có thời gian phục hồi dài

Archive/cold storage có thể có thời gian retrieval hoặc chi phí khác. Đừng coi một archive object là recovery point có thể dùng ngay nếu RTO yêu cầu khôi phục nhanh hơn.

Nếu archive đã hết retention, xóa theo provider semantics; nếu vẫn được giữ, bảo vệ key, ACL và inventory giống backup nóng.

### Object versioning và replication

Cần xác định delete operation có áp dụng cho:

- Current version.
- Noncurrent versions.
- Delete marker.
- Replication destination.
- Version ở account/region khác.
- Archive copy và lifecycle pending state.

Một lần delete ở bucket nguồn có thể không tự xóa tất cả các phiên bản và replicas tùy provider/config. Đọc semantics cụ thể và xác minh.

## 18. Encryption at rest và key lifecycle

Backup nên được mã hóa khi lưu và truyền, nhưng encryption không thay thế password KDF. Nếu attacker lấy được cả ciphertext và key, password verifiers vẫn có thể bị trích xuất và đoán offline.

### Key hierarchy minh họa

~~~text
KMS/HSM KEK
  └─ wraps dataset DEK
       └─ encrypts backup object
            └─ contains password verifier records
~~~

### Tách các loại key

- **DEK:** mã hóa dữ liệu backup.
- **KEK:** bảo vệ DEK.
- **Pepper/HMAC key:** tham gia sơ đồ bảo vệ password verifier nếu hệ thống dùng.
- **TLS key/certificate:** bảo vệ đường truyền.
- **Signing key:** xác minh manifest/integrity nếu được dùng.

Không dùng một key chung cho mọi mục đích chỉ để đơn giản hóa. Cần domain separation và key purpose rõ.

### Xóa key không thay cho xóa mọi secret khác

Crypto-erasure chỉ có thể áp dụng nếu backup thực sự phụ thuộc vào key bị hủy và không còn bản sao key khác. Nó không xóa plaintext trong:

- Temporary restore directories.
- Application memory/core dumps.
- Export files.
- Unencrypted logs.
- Support attachments.
- Other backups encrypted under a different key.

Nếu backup có password verifier mà một bản plaintext export khác còn tồn tại, hủy key của backup không giải quyết bản export đó.

## 19. Pepper backup và recovery cần chính sách riêng

Nếu dùng pepper, ứng dụng có thể cần pepper key để verify password. Khóa đó thường được quản lý trong KMS/HSM/secret manager, có backup/recovery policy riêng.

### Cân bằng giữa availability và secrecy

- Nếu pepper bị mất, login có thể không xác minh được các verifier phụ thuộc key.
- Nếu pepper được backup không kiểm soát, một DB dump và key backup cùng bị lộ có thể làm mất lớp bảo vệ bổ sung.
- Nếu xóa pepper key trước khi migration hoàn tất, các account còn dùng key đó có thể không đăng nhập được.
- Nếu giữ key quá lâu sau khi không còn verifier phụ thuộc, phạm vi secret exposure kéo dài không cần thiết.

### Key inventory

~~~text
pepper_key_id
purpose = password-verifier-pepper
created_at
active_for_create
allowed_for_verify
rotation_state
dependent_credential_count_bucket
backup_reference
retirement_eligibility
hold_state
~~~

Đây là metadata quản lý, không chứa raw key. Việc xóa/retire key phải kiểm tra **credential dependencies** và backup/restore obligations.

### Không đưa pepper vào credential backup

Nếu một backup database chứa raw pepper, tách key khỏi DB không còn tác dụng. Nếu cần backup key cho disaster recovery, lưu trong hệ thống key-management riêng, với access approvals, encryption, dual control và retention khác.

## 20. Khôi phục từ backup: kiểm tra security state trước khi mở traffic

Một backup có thể phục hồi dữ liệu ứng dụng nhưng chứa:

- Password verifier trước lần đổi password gần nhất.
- MFA factors đã bị thu hồi.
- Session epoch cũ.
- Reset tokens chưa đánh dấu used.
- Account chưa disabled.
- KDF scheme cũ hoặc policy version đã sunset.

Vì thế **restore thành công về mặt database không tự động có nghĩa có thể mở authentication traffic**.

### Restore checklist

1. Restore vào môi trường cô lập, chưa nhận login production.
2. Xác minh backup integrity và chain completeness.
3. Xác minh encryption keys/KMS access và không lấy pepper từ DB backup.
4. Kiểm tra schema/library compatibility cho Argon2id/bcrypt/scrypt/PBKDF2 verifiers.
5. Reconcile password secret versions, MFA factor versions và session revocation state với security events đáng tin cậy sau backup.
6. Xử lý reset/recovery tokens có thể đã được tiêu thụ sau thời điểm backup.
7. Xác định tài khoản bị ảnh hưởng bởi lost credential changes.
8. Kiểm tra account disabled/suspended state và security holds.
9. Chạy test login/password change/MFA/session revocation bằng fixtures giả.
10. Chỉ mở traffic sau approval theo DR runbook.

### Vì sao backup cũ có thể làm sống lại password cũ?

Nếu backup chụp trước password change, verifier cũ vẫn nằm trong bản phục hồi. Nếu hệ thống mở login mà không reconcile security versions, password cũ có thể xác minh thành công.

Đây là lý do **security event log/outbox và revocation state** cần có retention/recovery design phù hợp, không chỉ lưu credential table.

Không dùng log chứa password hash làm nguồn tái tạo credential. Event chỉ nên chứa version/outcome/metadata cần thiết.

## 21. Xóa backup hết hạn có thể ảnh hưởng điều tra sự cố

Nếu một backup đang được sử dụng làm bằng chứng trong incident response, xóa theo lifecycle thông thường có thể phá hủy evidence.

Một **security incident hold** nên có:

- Scope account/dataset/backup IDs rõ.
- Người yêu cầu và người phê duyệt.
- Lý do và mã sự cố, không chứa verifier.
- Thời điểm review.
- Quy trình release hold.
- Audit về mọi thay đổi.

Không tự giữ mọi backup vô thời hạn chỉ vì “có thể hữu ích điều tra”. Việc giữ lâu cũng tăng lượng credential material, privacy exposure và chi phí. Hold cần **phạm vi và thời hạn review** rõ ràng.

### Nếu backup có password hash lộ

Nếu một backup bị truy cập trái phép, cần đánh giá:

- Scheme và work factor trong backup.
- Password quality/reuse risk.
- Pepper có bị lộ cùng không.
- Backup có account/security state nhạy cảm khác không.
- Bản sao có ở region/archive/vendor nào.
- Credential changes sau thời điểm backup.
- Có cần password reset/session revocation theo incident policy.

Không chỉ xóa backup bị lộ rồi giả định attacker không có bản sao. Deletion không thể thu hồi dữ liệu đã exfiltrate; **incident response và giảm tác động** vẫn cần thiết.

## 22. Audit deletion: bằng chứng không được chứa password hash

Quy trình xóa cần có audit để chứng minh quyết định và trạng thái. Nhưng audit không được tạo thêm một kho verifier.

Một deletion event có thể gồm:

~~~json
{
  "event_type": "BACKUP_DELETION_CONFIRMED",
  "job_id": "retention-job-2026-001",
  "backup_id": "backup-inventory-id",
  "dataset_class": "AUTH_CREDENTIALS",
  "policy_version": "backup-retention-v3",
  "decision": "eligible",
  "copy_count_expected": 3,
  "copy_count_confirmed": 3,
  "provider_confirmation": "confirmed",
  "timestamp_utc": "2026-01-15T03:10:00Z",
  "actor": "retention-worker-role"
}
~~~

Các trường là ví dụ. Không cần log:

- Password verifier.
- Salt hoặc derived digest.
- Pepper/DEK/KEK raw values.
- Backup content.
- Account password records.
- Reset/session tokens.

### Bằng chứng cần liên kết được với thao tác

Có thể giữ:

- Backup ID/object version IDs.
- Retention policy version.
- Hold/dependency eligibility result.
- Approval reference.
- Deletion request/operation ID.
- Provider response/status.
- Replica/archive reconciliation status.
- Timestamp và worker identity.
- Exception/retry state.

Nếu cần checksum để xác nhận object identity, chỉ dùng **object integrity metadata** được policy phê duyệt; không tự tạo checksum của password verifier hay nội dung nhạy cảm rồi ghi log.

### Không tuyên bố quá mức

Nếu provider chỉ xác nhận object version không còn truy cập được qua API, event nên ghi đúng trạng thái đó. Nếu còn archive copy hoặc provider không cung cấp physical sanitization evidence, audit phải nêu phạm vi chưa xác minh.

## 23. Phân quyền cho retention/deletion worker

Một retention worker không nên có quyền đọc toàn bộ password rows nếu chỉ cần xóa backup objects.

### Least privilege

- Worker đọc metadata catalog và policy.
- Worker kiểm tra hold/dependency qua API phù hợp.
- Worker chỉ được xóa đúng backup/version IDs đã được phê duyệt.
- Worker không được query hoặc export password verifier.
- KMS quyền xóa key tách biệt với quyền xóa object.
- Manual override cần approval và audit.
- Các role tạo backup, phê duyệt deletion và thực thi deletion nên được tách theo mức rủi ro.

### Tách quyền key deletion và object deletion

Xóa object và hủy key có tác động khác nhau. Nếu một worker có thể xóa mọi backup và mọi KEK, compromise worker có thể phá hủy khả năng phục hồi toàn bộ tổ chức.

Cân nhắc:

- Dual control cho key retirement.
- Separate role/approval cho crypto-erasure.
- Immutable backup lock.
- Rate limit và batch-size cap.
- Deletion allowlist theo dataset/account/region.
- Alert khi số lượng xóa vượt baseline.

Không cấp quyền quản trị storage rộng chỉ để một script retention chạy thuận tiện.

## 24. Xử lý lỗi và retry idempotent

Một batch deletion có thể gặp:

- Provider timeout sau khi đã nhận yêu cầu.
- Một replica đã xóa, một replica còn pending.
- Object lock chưa hết hạn.
- Legal hold vừa được thêm.
- Catalog stale.
- Dependency graph không truy cập được.
- KMS key chưa tới thời điểm có thể hủy.
- API throttling.
- Network partition.

### Trạng thái nên phân biệt

| Kết quả | Hành vi |
| --- | --- |
| **ELIGIBLE** | Có thể chuyển sang approval/deletion |
| **BLOCKED_HOLD** | Dừng và giữ object |
| **BLOCKED_DEPENDENCY** | Không xóa, kiểm tra chain |
| **BLOCKED_RESTORE_COVERAGE** | Không xóa |
| **PROVIDER_PENDING** | Theo dõi operation, không giả định hoàn tất |
| **PARTIAL_COPIES_REMAIN** | Reconcile các copies còn lại |
| **RETRYABLE_ERROR** | Retry có backoff, dùng cùng operation identity nếu API hỗ trợ |
| **PERMANENT_ERROR** | Chuyển manual review/incident |
| **CONFIRMED_WITHIN_SCOPE** | Provider xác nhận theo phạm vi đã định nghĩa |

### Idempotency

- Mỗi job/item có ID ổn định.
- Ghi nhận operation ID từ provider.
- Retry không được vô tình chọn một backup khác do wildcard/prefix thay đổi.
- Trước retry, kiểm tra lại hold và eligibility.
- Nếu object đã bị xóa, xác minh ID và state trước khi đánh dấu success.
- Nếu một phần copies còn tồn tại, không đánh dấu backup hoàn tất.
- Không xóa lại key chỉ vì retry object delete.

Một timeout không chứng minh provider đã rollback. Có thể provider đã thực hiện xóa nhưng response bị mất; phải reconcile bằng operation status hoặc inventory, không chạy một lệnh xóa rộng khác.

## 25. Bài thực hành: lập deletion manifest cho backup giả

Giả sử inventory chứa:

| Backup ID | Loại | Retention | Hold | Dependency | Restore coverage |
| --- | --- | --- | --- | --- | --- |
| B-A | Full | Hết hạn | Không | I-A1 còn phụ thuộc | Có |
| B-B | Full | Hết hạn | Legal hold | Không | Có |
| B-C | Snapshot độc lập | Hết hạn | Không | Không | Có |
| B-D | Incremental | Hết hạn | Không | Không rõ | Chưa xác nhận |
| B-E | Full | Chưa hết hạn | Không | Không | Có |

### Phân loại

- **B-A:** chưa eligible vì incremental I-A1 còn phụ thuộc.
- **B-B:** blocked bởi legal hold.
- **B-C:** có thể eligible nếu inventory, approval và provider versions đã xác minh.
- **B-D:** review required; dependency và restore coverage không rõ.
- **B-E:** giữ theo retention.

### Manifest kết quả minh họa

~~~json
{
  "job_id": "dry-run-example",
  "items": [
    {"backup_id": "B-A", "decision": "BLOCKED_DEPENDENCY"},
    {"backup_id": "B-B", "decision": "BLOCKED_HOLD"},
    {"backup_id": "B-C", "decision": "ELIGIBLE"},
    {"backup_id": "B-D", "decision": "REVIEW_REQUIRED"},
    {"backup_id": "B-E", "decision": "KEEP_RETENTION"}
  ]
}
~~~

**Không xóa cả batch chỉ vì đa số item eligible.** Mỗi backup phải có quyết định riêng, và eligibility cần được revalidate ngay trước deletion.

## 26. Kiểm thử retention, deletion và restore

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Backup còn trong retention | Không xóa |
| Backup hết retention, không hold/dependency, coverage đủ | Được đánh giá eligible |
| Legal hold đang active | Chặn xóa |
| Security incident hold mới thêm sau dry-run | Revalidate và chặn xóa |
| Hold service không khả dụng | Review/block, không fail open |
| Full backup có incremental child còn hiệu lực | Không xóa parent |
| Incremental chain thiếu metadata | Review required |
| Synthetic full chưa hoàn tất | Giữ source chain |
| Restore coverage không được xác nhận | Không xóa recovery point |
| Object versioning bật | Xử lý current và noncurrent versions theo policy |
| Delete marker còn tồn tại | Không nhầm với xóa mọi version |
| Cross-region replica chưa xử lý | Trạng thái partial |
| Archive copy còn tồn tại | Không tuyên bố xóa toàn bộ |
| Object lock chưa hết hạn | Không bypass lock |
| KMS key dùng chung với backup khác | Không hủy key |
| DEK có wrapped copy khác | Không tuyên bố crypto-erasure |
| Backup không mã hóa | Không áp dụng crypto-erasure |
| Provider delete API timeout | Reconcile operation trước retry |
| Provider trả pending | Không đánh dấu confirmed |
| Một trong ba copies xóa thất bại | PARTIAL_COPIES_REMAIN |
| Job retry cùng backup ID | Idempotent, không xóa nhầm |
| Wildcard/prefix match nhiều hơn manifest | Dừng và review |
| Catalog stale | Rebuild/reconcile inventory |
| Backup catalog entry xóa nhưng object còn | Phát hiện mismatch |
| Object xóa nhưng catalog còn stale | Reconcile metadata |
| Pepper backup còn tồn tại | Giữ key theo dependencies, không tuyên bố secret đã xóa |
| Credential DB restore từ backup cũ | Reconcile password/MFA/session versions |
| Restore thiếu WAL/log chain | Không mở production traffic |
| Password reset sau backup time | Password cũ không được chấp nhận sau restore |
| MFA factor bị thu hồi sau backup | Không hồi sinh factor cũ |
| Session epoch cũ được restore | Reconcile/revoke trước khi mở traffic |
| Audit deletion event | Không chứa password hash/pepper |
| Retention worker không có quyền đọc DB rows | Vẫn xóa được bằng metadata/API tối thiểu |
| Unauthorized deletion attempt | Bị chặn và audit |
| Batch size vượt cap | Throttle/approval |
| Restore test trong môi trường cô lập | Không lộ verifier vào log/trace |
| Backup export vào support ticket | Phát hiện và ngăn chặn theo policy |

## 27. Runbook khi deletion làm hỏng recovery coverage

Nếu phát hiện đã xóa một backup mà recovery chain cần nó:

1. **Dừng batch/job** liên quan để tránh xóa thêm dependencies.
2. Xác định backup IDs, parent/child chain và các bản sao còn lại.
3. Kiểm tra archive, cross-region copies, object versions, vault và provider recovery options.
4. Không tạo bản ghi catalog giả để đánh dấu backup còn tồn tại.
5. Nếu còn một bản copy hợp lệ, phục hồi metadata/chain theo quy trình đã được kiểm thử.
6. Đánh giá RPO/RTO và thông báo đội vận hành/DR.
7. Nếu không còn restore point đủ yêu cầu, kích hoạt incident/continuity plan.
8. Nếu credential database phải restore từ backup cũ, reconcile security state trước khi mở auth.
9. Điều tra vì sao dependency checker bỏ sót.
10. Bổ sung test ngăn tái diễn và cập nhật deletion approval criteria.

Không hứa phục hồi được dữ liệu đã xóa vĩnh viễn. Phải dựa vào copies thực tế và provider recovery capability.

## 28. Runbook khi backup chứa password verifier bị lộ

Nếu backup hoặc archive chứa credential database bị truy cập trái phép:

- Xác định bản backup, thời điểm chụp và vùng dữ liệu.
- Xác định scheme distribution: Argon2id, bcrypt, scrypt, PBKDF2.
- Đánh giá work factor, password quality/reuse risk và pepper status.
- Xác định attacker có thể lấy key hoặc export khác không.
- Xác định account password changes sau thời điểm backup; hash cũ vẫn có thể hỗ trợ guessing.
- Kiểm tra dấu hiệu offline cracking không thể trực tiếp quan sát, và online credential stuffing sau đó.
- Cân nhắc reset password/step-up/session revocation theo mức độ phơi nhiễm và policy.
- Xử lý bản sao backup/replicas/archives theo incident hold, không xóa evidence trước khi được phép.
- Không paste verifier vào SIEM/chat/email để chứng minh sự cố.
- Không tuyên bố xóa backup sẽ thu hồi bản đã exfiltrate.
- Ghi incident evidence bằng backup ID, scheme/cost bucket và scope, không raw credential.

**Xóa backup là quản lý bản sao trong quyền kiểm soát của tổ chức; nó không thu hồi dữ liệu attacker đã lấy.**

## 29. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Xóa ngay khi ngày retention qua | Có thể phá dependency/hold | Eligibility check đầy đủ |
| Xóa full backup khi incremental còn phụ thuộc | Restore chain hỏng | Dependency graph và consolidation |
| Xóa object hiện hành rồi coi mọi version mất | Noncurrent versions còn | Xóa/verify mọi version trong scope |
| Xóa bucket source nhưng quên replica | Bản sao còn tồn tại | Inventory cross-region/account |
| Xóa catalog entry thay vì object | Dữ liệu vẫn còn nhưng khó tìm | Phân biệt metadata và source data |
| Lifecycle rule chỉ dựa age | Bỏ qua hold/dependency | Policy engine/hold checks |
| Xóa legal hold vì hết retention | Mất evidence hoặc vi phạm | Chỉ authority được release |
| Xóa immutable object bằng cách bypass | Phá kiểm soát WORM | Chờ lock hết hạn/theo governance |
| Crypto-erase với shared KEK | Làm mất backup khác | Key dependency mapping |
| Xóa wrapped DEK nhưng còn raw copy | Dữ liệu vẫn giải mã được | Key inventory và all-copy check |
| Gọi delete API là secure physical erase | Tuyên bố quá mức | Mô tả đúng provider semantics |
| Ghi đè file SSD rồi coi sạch | Wear leveling/remapped blocks | Sanitization policy theo media/provider |
| Xóa backup mới nhất mà chưa restore test | Không phát hiện backup lỗi | Restore coverage evidence |
| Restore backup cũ rồi mở auth ngay | Password/MFA/session state cũ sống lại | Reconcile security state |
| Xóa pepper key trước migration | User không thể verify | Key dependency/retirement check |
| Backup chung raw pepper với DB | Một dump lộ cả hai lớp | Tách secret manager/KMS |
| Log backup content/checksum password hash | Tạo thêm bản sao nhạy cảm | Audit metadata tối thiểu |
| Job timeout rồi retry wildcard | Xóa nhầm hoặc lặp side effect | Stable IDs/idempotent reconcile |
| Dựa trên inventory cũ | Miss hold/copy mới | Revalidate trước deletion |
| Retention vô hạn “để phòng” | Tăng exposure và chi phí | Retention có mục đích/review |
| Xóa mọi backup khi có incident | Phá bằng chứng và DR | Security hold + controlled cleanup |
| Xem password hash cũ vô hại sau password change | Offline guessing vẫn có thể | Bảo vệ backup đến hết vòng đời |
| Coi replica là backup | Có thể bị xóa/sửa cùng production | Backup độc lập và recovery tests |
| Không lưu deletion evidence | Không chứng minh được thao tác | Audit IDs/status/provider response |

## 30. Bài tập tình huống

Một nền tảng có credential database dùng Argon2id cho account mới, bcrypt/PBKDF2 cho legacy. Backup được tạo hàng ngày, có full backup tuần, incremental hằng ngày, cross-region copies và object versioning. Một số backup được khóa immutable. Pepper nằm trong KMS riêng.

Nhóm vận hành muốn xóa một backup full đã quá retention thông thường.

### Dữ liệu giả

- **F-01:** full backup, đã hết retention.
- **I-01:** incremental còn 3 ngày retention, phụ thuộc F-01.
- **I-02:** incremental đã hết retention, phụ thuộc I-01.
- **F-02:** full backup mới, restore test chưa hoàn tất.
- **F-03:** full backup hết retention, đang có security incident hold.
- **F-04:** full backup độc lập, không hold, dependency rỗng, restore coverage đã xác nhận.
- **F-05:** full backup có object lock chưa hết hạn.

### Câu hỏi 1. Có thể xóa F-01 không?

**Gợi ý:** Chưa. I-01 còn retention và phụ thuộc F-01; I-02 cũng thuộc chain. Cần consolidation/materialize hoặc đợi dependencies hết hiệu lực.

### Câu hỏi 2. Có thể xóa F-02 vì nó mới hơn không?

**Gợi ý:** Không nên dựa vào ngày tạo. Restore test chưa hoàn tất, nên restore coverage chưa được xác nhận.

### Câu hỏi 3. F-03 đã hết retention nhưng sao không xóa?

**Gợi ý:** Security incident hold đang active; chỉ authority phù hợp mới được release.

### Câu hỏi 4. F-04 có thể trở thành eligible không?

**Gợi ý:** Có, nếu inventory đủ, hold/dependency revalidate, object versions/copies được xác định, approval và provider semantics được đáp ứng.

### Câu hỏi 5. F-05 có thể bypass object lock không?

**Gợi ý:** Không. Giữ theo immutable retention và quy trình governance.

### Câu hỏi 6. Nếu xóa current object version của F-04, có đủ chưa?

**Gợi ý:** Chưa chắc. Cần kiểm tra noncurrent versions, delete markers, cross-region replicas, archive copies và restore staging copies.

### Câu hỏi 7. Có thể hủy KMS KEK dùng chung cho F-04 và các backup còn hiệu lực để crypto-erase F-04 không?

**Gợi ý:** Không. Hủy shared KEK có thể làm mất khả năng giải mã các backup khác. Phải có key scope riêng và dependency mapping.

### Câu hỏi 8. Nếu backup DB bị lộ, xóa object có ngăn attacker offline guess không?

**Gợi ý:** Không thu hồi bản đã exfiltrate. Cần incident assessment, password reset/session action nếu phù hợp và bảo vệ các bản còn trong quyền kiểm soát.

### Câu hỏi 9. Nếu restore từ F-04 nhưng nó được tạo trước lần đổi password gần nhất, có mở login ngay không?

**Gợi ý:** Không. Reconcile password secret version, MFA factor version, session revocation và reset-token state trước khi nhận traffic.

### Câu hỏi 10. Audit xóa F-04 nên chứa gì?

**Gợi ý:** Backup ID, policy version, eligibility decision, approval, copy/version counts, provider operation/status và timestamp. Không chứa password hash, salt, pepper hay nội dung backup.

## 31. Câu hỏi tự kiểm tra

**1. Vì sao backup chứa password verifier vẫn nhạy cảm?**  
Vì verifier cùng salt/parameters có thể hỗ trợ offline password guessing.

**2. Hết retention có đồng nghĩa được xóa ngay không?**  
Không. Cần kiểm tra hold, dependency, restore coverage và approval.

**3. Vì sao không xóa full backup khi incremental child còn phụ thuộc?**  
Vì recovery chain có thể không còn restore được.

**4. Delete marker có nghĩa mọi object version đã bị xóa không?**  
Không. Noncurrent versions có thể còn.

**5. Immutable/WORM backup có thể bị xóa sớm theo lifecycle thông thường không?**  
Không nên bypass lock; phải tuân theo semantics và governance.

**6. Crypto-erasure cần điều kiện gì?**  
Dữ liệu phải phụ thuộc vào key được hủy, mọi bản sao key cần thiết phải bị xử lý và không còn bản plaintext/copy ngoài phạm vi.

**7. Có thể hủy một KEK dùng chung cho nhiều backup để xóa một backup không?**  
Không, nếu sẽ phá giải mã các backup còn cần.

**8. Delete API thành công có chứng minh physical blocks bị ghi đè tức thì không?**  
Không. Chỉ khẳng định trạng thái theo provider contract.

**9. Vì sao cần revalidate legal hold trước khi xóa?**  
Hold có thể phát sinh sau khi dry-run hoặc khi job đang chờ.

**10. Vì sao deletion manifest không nên chứa password hash?**  
Manifest chỉ cần IDs và metadata để điều phối, không cần credential material.

**11. Backup mới hơn có chắc chắn restore được không?**  
Không. Có thể corrupt, thiếu log chain hoặc không giải mã được.

**12. Restore backup cũ có thể làm password cũ hoạt động lại không?**  
Có, nếu security state sau thời điểm backup chưa được reconcile.

**13. Xóa backup đã bị exfiltrate có thu hồi bản attacker đang giữ không?**  
Không. Cần incident response và giảm tác động.

**14. Pepper nên được backup chung với credential database không?**  
Không. Quản lý key riêng trong KMS/HSM/secret manager và policy riêng.

**15. Audit deletion cần ghi gì?**  
Backup ID, policy/approval, provider status, copy scope và timestamp; không ghi verifier hoặc secrets.

**16. Vì sao retention worker không cần quyền SELECT password hash?**  
Nó chỉ cần inventory/metadata và quyền xóa backup objects được duyệt; least privilege giảm blast radius.

## Ghi nhớ cốt lõi

**Xóa backup hết hạn là một quyết định về retention, dependency, recovery và bảo vệ credential material — không chỉ là gọi một lệnh delete.** Backup có thể chứa password verifier Argon2id/bcrypt/scrypt/PBKDF2 vẫn hỗ trợ offline guessing, kể cả sau khi password trên primary đã đổi. Trước khi xóa, phải kiểm tra **retention, legal/security hold, dependency chain, object versions, replicas, archive và restore coverage**; sau đó xóa đúng bản sao, xác minh theo semantics của provider và ghi audit không chứa hash/pepper. **Crypto-erasure** chỉ có ý nghĩa khi mọi bản sao key phụ thuộc đã được xử lý và không còn plaintext/copy ngoài phạm vi. Khi restore, phải reconcile password, MFA, reset-token và session versions trước khi mở authentication traffic. Giữ backup đủ để đáp ứng RPO/RTO, nhưng không lưu vô hạn: **retention có mục đích, deletion có kiểm chứng và key management tách biệt** giúp giảm cả nguy cơ mất dữ liệu lẫn bề mặt lộ password verifier.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper và work factor.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — bảo vệ dữ liệu lưu trữ, key management và lựa chọn mã hóa.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời secret, rotation, phân quyền và lưu trữ key.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — không log password, token và dữ liệu nhạy cảm.
- [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — khái niệm và phương pháp sanitization media; áp dụng theo loại thiết bị và phạm vi kiểm soát.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — quản lý vòng đời và bảo vệ khóa mật mã.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/final) — lập kế hoạch dự phòng, backup và phục hồi.
- [CISA — StopRansomware Guide](https://www.cisa.gov/stopransomware/ransomware-guide) — bảo vệ backup, khả năng phục hồi và phòng chống ransomware.
- [AWS S3 — Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html) — semantics xóa object version trong bucket versioned.
- [AWS S3 — Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) — retention mode và legal hold cho object.
- [Google Cloud Storage — Object Versioning](https://cloud.google.com/storage/docs/object-versioning) — quản lý noncurrent object versions.
- [Azure Blob Storage — Immutable storage](https://learn.microsoft.com/azure/storage/blobs/immutable-storage-overview) — immutable storage và retention policy.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — password KDF Argon2id và parameters.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt và tham số N/r/p.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC và metadata.
