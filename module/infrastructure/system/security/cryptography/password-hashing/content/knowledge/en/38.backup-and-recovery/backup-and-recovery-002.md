# Quyền truy cập backup

**Quyền truy cập backup** là việc xác định **ai hoặc thành phần nào được tạo, đọc, tải xuống, giải mã, sao chép, khôi phục, xóa và thay đổi chính sách lưu giữ bản sao lưu**. Với hệ thống xác thực, backup thường chứa password hash, salt, tham số KDF, metadata tài khoản, trạng thái MFA, reset/recovery token và các dữ liệu có thể hỗ trợ chiếm quyền nếu bị lộ hoặc bị khôi phục sai thời điểm. Vì vậy, bảo vệ backup là một phần của bảo vệ **toàn bộ vòng đời mật khẩu**, không chỉ là công việc vận hành lưu trữ.

Bài thuộc chương **Backup và khôi phục** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**, phân biệt password hashing một chiều với mã hóa có thể giải mã, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Backup làm tăng số nơi password hash tồn tại: ngoài primary database còn có snapshot, bản dump, WAL/binlog, object storage, bản sao đa vùng, bản backup của nhà cung cấp và bản phục hồi tạm.

> **Nguyên tắc:** mọi bản backup có password hash phải được coi là **tài sản chứa dữ liệu xác thực nhạy cảm**. Áp dụng least privilege, mã hóa, tách quyền đọc/giải mã/khôi phục, bảo vệ khóa ở miền quản trị độc lập, ghi audit không thể tùy tiện sửa và kiểm thử phục hồi trong môi trường cô lập. Một bản sao “read-only”, “immutable” hoặc “đã mã hóa” vẫn cần kiểm soát quyền truy cập phù hợp.

## 1. Vì sao backup của database xác thực nhạy cảm?

Ứng dụng không nên lưu mật khẩu người dùng dạng rõ. Thay vào đó, khi tạo hoặc đổi mật khẩu, server dẫn xuất password hash bằng KDF có salt ngẫu nhiên:

```text
Password plaintext (chỉ tồn tại tạm trong luồng xử lý)
        |
        v
Argon2id / bcrypt / scrypt / PBKDF2
        + salt riêng từ CSPRNG
        + cost/parameters
        |
        v
Encoded password hash + metadata
        |
        v
Primary database
        |
        +--> Snapshot / dump
        +--> WAL / binlog / PITR archive
        +--> Read replica / region copy
        +--> Object storage / backup vendor
        +--> Restore staging / DR environment
```

Password hash **không phải plaintext**, nhưng cũng không phải dữ liệu công khai. Nếu attacker lấy được hash và metadata, họ có thể thử mật khẩu trên máy riêng mà không cần gọi login API. Salt ngăn các bản ghi giống password tạo cùng hash và chống một số dạng tiền tính; cost của KDF làm mỗi ứng viên tốn CPU/RAM hơn. **Rate limiting ở ứng dụng không làm chậm việc dò đoán trên bản backup đã bị đánh cắp**.

### Những gì có thể nằm trong backup

| Dữ liệu | Vì sao nhạy cảm? | Cách bảo vệ |
| --- | --- | --- |
| **Password hash** Argon2id/bcrypt/scrypt/PBKDF2 | Có thể bị dò đoán ngoại tuyến | Hạn chế quyền đọc, mã hóa backup, audit export/restore |
| **Salt và KDF parameters** | Hỗ trợ verifier tái tạo phép dẫn xuất; thường không bí mật nhưng đi cùng hash | Giữ nguyên tính toàn vẹn, không công khai toàn bộ record |
| **Username/email/account metadata** | Hỗ trợ nhắm mục tiêu, credential stuffing, phishing | Phân loại dữ liệu, giới hạn trường và người đọc |
| **MFA seed/recovery code digest** | Có thể liên quan trực tiếp tới yếu tố xác thực | Mã hóa/secret store riêng, quyền hẹp, trạng thái one-time |
| **Password reset token/session data** | Token còn hiệu lực có thể cấp quyền | Hạn chế lưu plaintext token, bảo vệ TTL/consume state |
| **Pepper hoặc secret key** | Lộ có thể ảnh hưởng nhiều tài khoản | Không trộn vào backup DB; quản lý bằng KMS/HSM/secret manager |
| **Credential version/revocation state** | Cần để xác định mật khẩu/phiên đã bị thu hồi | Backup nhất quán, phục hồi và reconcile đúng thời điểm |
| **WAL/binlog/CDC** | Có thể chứa giá trị cũ/mới của password record | Quyền riêng, mã hóa, retention và audit như backup chính |

**Phân biệt salt và pepper:** salt thường không bí mật và được lưu cùng hash để verifier dùng lại; pepper là secret phía server nếu kiến trúc có sử dụng, phải được bảo vệ độc lập. Không đưa raw pepper vào bản dump database chỉ để “khôi phục được tất cả trong một file”.

## 2. Threat model: ai có thể lấy hoặc thay đổi backup?

Không chỉ attacker bên ngoài mới là rủi ro. Backup thường đi qua nhiều tài khoản dịch vụ và nhóm vận hành hơn database production.

| Đối tượng/sự cố | Khả năng gây hại | Kiểm soát cần có |
| --- | --- | --- |
| Attacker chiếm cloud account | List/download/delete snapshot, đổi retention, xóa bản sao | MFA mạnh, IAM least privilege, organization guardrails, immutable copy |
| Nhân viên có quyền vận hành quá rộng | Đọc hoặc xuất credential data ngoài nhiệm vụ | Tách nhiệm vụ, JIT access, approval, audit |
| Ransomware chiếm production credentials | Xóa backup online hoặc mã hóa cả bản sao | Backup account riêng, immutable/WORM, offline/isolated copy |
| Backup vendor/support account bị xâm phạm | Truy cập hoặc khôi phục dữ liệu khách hàng | Contract, tenant isolation, encryption/key ownership, access review |
| Lộ presigned URL / link download | Người không có IAM trực tiếp vẫn tải được backup | TTL ngắn, scope object cụ thể, log và revoke |
| Kẻ tấn công sửa backup/manifest | Khôi phục dữ liệu giả, bỏ sót bản mới hoặc hạ trạng thái credential | Integrity verification, signed manifest, immutable audit |
| Insider có quyền xóa audit | Che giấu việc export hoặc restore | Audit sink tách account/role, retention chống sửa |
| Restore nhầm snapshot cũ | Đưa password hash cũ, account đã khóa hoặc token đã dùng trở lại | Restore staging, WAL/PITR, reconciliation và kiểm tra credential version |
| Khóa KMS bị xóa/mất quyền | Không thể giải mã backup khi DR | Key lifecycle, backup/recovery plan cho key, kiểm thử định kỳ |

**Mô hình đe dọa phải bao gồm cả confidentiality, integrity và availability**:

- *Confidentiality:* ai đọc/download/giải mã được backup?
- *Integrity:* ai có thể thay đổi object, manifest, retention hoặc nội dung được khôi phục?
- *Availability:* ai có thể xóa, khóa, làm mất khóa hoặc phá hủy các bản sao cần cho DR?

Một policy chỉ nói “backup được mã hóa” mới giải quyết một phần confidentiality khi dữ liệu đang lưu. Nó không trả lời ai có quyền lấy ciphertext, ai có quyền gọi KMS decrypt, ai có thể thay đổi retention hoặc khôi phục dữ liệu cũ.

## 3. Phân loại quyền: tạo, đọc, giải mã, khôi phục và xóa

Không nên gom mọi hành động backup vào một quyền kiểu `backup_admin`. Mỗi hành động có tác động khác nhau và có thể được phân vai.

| Hành động | Ý nghĩa | Mức quyền nên tách |
| --- | --- | --- |
| **Create/write backup** | Tạo snapshot, dump, archive hoặc upload object | Backup writer/service identity |
| **List metadata** | Xem tên, thời điểm, size, trạng thái job | Backup operator có scope hẹp |
| **Read/download object** | Lấy ciphertext hoặc dữ liệu backup | Restore operator được cấp quyền theo nhiệm vụ |
| **Decrypt/use key** | Giải mã nội dung backup | KMS decrypt role riêng, JIT/approval |
| **Restore** | Ghi dữ liệu từ backup vào một môi trường | Restore operator + DB target role |
| **Delete/expire** | Xóa object hoặc thay đổi retention | Retention administrator, kiểm soát kép |
| **Change lifecycle/Object Lock** | Đặt hoặc gỡ chính sách bất biến | Security/storage administrator độc lập |
| **Audit/read logs** | Điều tra ai đã làm gì | Auditor/security role, không mặc định quyền decrypt |
| **Manage keys/policies** | Tạo/rotate/disable KMS key, policy | Key administrator riêng |

### Nguyên tắc tách nhiệm vụ

Một người hoặc service identity không nên mặc định đồng thời:

1. Tạo backup;
2. Tải và giải mã mọi backup;
3. Xóa bản sao/đổi retention;
4. Quản lý khóa giải mã;
5. Xóa audit ghi lại những hành động đó.

Tách các quyền giúp giảm rủi ro khi một credential bị lộ hoặc một người dùng nội bộ lạm quyền. **Tách quyền không nhất thiết phải tạo thật nhiều tài khoản con**; có thể dùng role theo nhiệm vụ, session ngắn hạn, approval và phạm vi tài nguyên.

### Ví dụ ma trận quyền

| Vai trò | Create | List metadata | Download | Decrypt | Restore | Delete/retention | Read audit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Backup service | Có, đúng bucket/prefix | Giới hạn | Không | Không hoặc chỉ theo thiết kế client-side | Không | Không | Không |
| Backup operator | Theo job | Có | Không mặc định | Không | Không | Không | Theo phạm vi |
| Restore operator | Không | Có | Có, theo case | Qua approval/KMS role | Có ở staging/target được chỉ định | Không | Có |
| Key administrator | Không | Metadata key | Không | Quản lý policy, không tự động đọc DB | Không | Quản lý key lifecycle | Có |
| Retention administrator | Không | Có | Không | Không | Không | Có, kiểm soát kép | Có |
| Security auditor | Không | Có | Không mặc định | Không mặc định | Không | Không | Có, read-only |
| Application runtime | Không | Không | Không | Không | Không | Không | Không |

Ma trận này là **mẫu tham khảo**, cần điều chỉnh theo kiến trúc và trách nhiệm thực tế. Một service backup có thể cần đọc database để tạo snapshot, nhưng không vì thế mà cần quyền download tất cả backup đã lưu hoặc giải mã bản backup cũ.

## 4. Least privilege cho backup service và người vận hành

Least privilege nghĩa là mỗi identity chỉ có **quyền, tài nguyên, thời gian và phạm vi dữ liệu cần cho nhiệm vụ**.

### Với service identity

- Dùng identity riêng cho backup job, không dùng credential DB superuser hoặc cloud administrator.
- Giới hạn bucket/container, prefix, database/schema, region và loại object.
- Nếu service chỉ upload ciphertext, không cấp quyền list/read/delete toàn bucket.
- Tách quyền ghi backup mới khỏi quyền thay đổi retention hoặc xóa bản sao cũ.
- Dùng workload identity/short-lived credential thay cho access key dài hạn nếu nền tảng hỗ trợ.
- Hạn chế network egress và endpoint mà backup agent được phép kết nối.
- Không để application runtime dùng chung identity với backup/restore operator.

### Với con người

- Yêu cầu MFA chống phishing hoặc phương thức mạnh cho tài khoản quản trị cloud/backup.
- Cấp quyền theo **Just-in-Time (JIT)** cho một case, một backup, một môi trường và một khoảng thời gian.
- Approval/dual control cho download dữ liệu credential, decrypt, restore production và xóa/giảm retention.
- Review quyền định kỳ; thu hồi quyền của nhân sự chuyển nhóm/nghỉ việc và tài khoản khẩn cấp không còn cần.
- Dùng thiết bị quản trị và mạng được kiểm soát; hạn chế download ra laptop cá nhân.
- Tách người yêu cầu restore, người phê duyệt và người thực hiện khi rủi ro cao.

### Read-only không phải đồng nghĩa với an toàn

Role chỉ có `GET`/`SELECT` có thể **đọc toàn bộ password hash** và tải hàng triệu record. Nó không sửa database, nhưng có thể tạo điều kiện cho offline cracking. Vì vậy, quyền đọc backup cũng phải được xem là **quyền truy cập credential material**.

## 5. Mã hóa backup và quản lý khóa độc lập

Backup database chứa password hash nên được mã hóa **trong lúc truyền và khi lưu**. Cần phân biệt mã hóa lớp lưu trữ với việc quản lý khóa có thể giải mã nội dung.

### Mã hóa khi truyền và khi lưu

- **In transit:** dùng TLS cho đường DB-to-backup, backup agent-to-object storage, replication và restore download; xác thực endpoint và certificate theo nền tảng.
- **At rest:** dùng mã hóa storage/object/database backup theo cơ chế nền tảng; với yêu cầu cao có thể dùng envelope encryption hoặc client-side encryption.
- **Integrity:** kiểm tra checksum/chữ ký manifest và tính toàn vẹn object; mã hóa không tự chứng minh backup đến từ nguồn hợp lệ.
- **Access to decrypt:** quyền KMS decrypt cần được kiểm soát riêng với quyền list/download ciphertext.
- **Key lifecycle:** có rotation, disable/revoke, recovery và kiểm thử khôi phục khóa; không xóa key version khi backup còn cần đọc.

### Envelope encryption (mô hình khái quát)

```mermaid
flowchart TD
    D["Backup plaintext trong pipeline được kiểm soát"] --> DEK["Tạo Data Encryption Key (DEK)"]
    DEK --> ENC["Mã hóa backup bằng DEK"]
    DEK --> WRAP["KMS/HSM wrap DEK bằng KEK"]
    ENC --> OBJ[("Encrypted backup object")]
    WRAP --> META[("Wrapped DEK + key ID + manifest")]
    OBJ --> REST["Restore operator có approval"]
    META --> REST
    REST --> KMS["KMS kiểm tra IAM / policy / audit"]
    KMS --> DEK2["Unwrap DEK"]
    DEK2 --> DEC["Giải mã vào isolated restore environment"]
```

DEK dùng để mã hóa dữ liệu backup; KEK trong KMS/HSM bảo vệ DEK. **Không lưu raw DEK hoặc KEK cạnh backup**. Manifest chỉ chứa key ID/version và wrapped DEK theo thiết kế. Khi restore, người vận hành cần đúng quyền KMS và quyền trên object.

### Không nhầm ba loại khóa

| Loại khóa | Dùng để làm gì? | Có nên nằm trong DB backup? |
| --- | --- | --- |
| **Backup encryption key/KEK** | Giải mã bản backup | Không lưu raw key; lưu key ID/wrapped DEK theo cơ chế |
| **Pepper** | Secret bổ sung trong password hashing nếu kiến trúc sử dụng | Không; quản lý độc lập |
| **Application/session signing key** | Ký token/session hoặc xác thực nội bộ | Không đưa raw key vào DB dump; backup key riêng theo policy |

**Mất KEK hoặc pepper có thể gây hậu quả khác nhau:** mất KEK có thể khiến backup không thể giải mã; mất pepper có thể khiến password record dùng pepper không thể verify hoặc yêu cầu reset. Kế hoạch DR phải xử lý cả hai **mà không đặt chúng cùng một chỗ với database backup**.

### Key rotation không được phá khả năng restore

Nếu backup ngày hôm qua được mã hóa bằng key version K1, còn hôm nay hệ thống đã chuyển K2, restore vẫn cần khả năng dùng K1 theo policy. Giữ key cũ trong thời hạn backup còn được giữ, giới hạn quyền sử dụng và audit. Không xóa/disable key version cũ chỉ vì current key đã rotate nếu chưa kiểm tra toàn bộ backup phụ thuộc vào nó.

**Không nên dùng một key duy nhất cho tất cả tenant, mọi loại backup và mọi môi trường nếu có thể phân tách phù hợp.** Scope key nên theo mức rủi ro, tenant/region và mục đích; tránh cấu hình làm một quyền KMS mở toàn bộ dữ liệu.

## 6. Immutable, WORM và offline backup

Backup có thể bị ransomware xóa hoặc sửa nếu attacker chiếm được credential của production. Các cơ chế **immutability/WORM/Object Lock** có thể bảo vệ object khỏi bị thay đổi/xóa trong thời hạn đã đặt.

| Cơ chế | Lợi ích | Giới hạn cần hiểu |
| --- | --- | --- |
| Versioning | Giữ nhiều phiên bản object | Người có quyền cao vẫn có thể xóa version nếu không có retention lock |
| WORM/Object Lock | Ngăn xóa/sửa object trong thời gian khóa theo policy | Không ngăn người có quyền đọc/download; không bảo đảm backup hợp lệ |
| Offline/air-gapped copy | Giảm đường tấn công từ production network | Cần quản lý thiết bị, quy trình truy cập và kiểm tra định kỳ |
| Cross-account/cross-region copy | Tách failure domain | Nếu cùng IAM/control plane bị chiếm, nhiều bản sao vẫn có thể bị ảnh hưởng |
| Backup vault có policy độc lập | Tách quyền retention/xóa khỏi production | Cần kiểm thử quyền và quy trình break-glass |

**Immutable không đồng nghĩa confidential.** Một object bị khóa không xóa được vẫn có thể bị người có quyền đọc tải xuống. WORM bảo vệ **integrity/availability**, còn IAM, encryption và audit bảo vệ **confidentiality**.

### Quyền thay đổi retention đặc biệt nhạy cảm

Attacker có thể không xóa backup trực tiếp mà:

1. Giảm thời hạn retention;
2. Tắt Object Lock;
3. Xóa lifecycle rule;
4. Tắt replication;
5. Xóa key mã hóa;
6. Chờ backup tự hết hạn rồi triển khai ransomware.

Vì vậy, quyền sửa retention/immutability/key policy phải tách khỏi quyền backup writer, có approval, audit và cảnh báo. Với nền tảng hỗ trợ organization-level guardrails, SCP hoặc vault lock, cân nhắc áp dụng để một admin cấp thấp không tự gỡ bảo vệ.

## 7. Phạm vi backup: snapshot, dump, WAL, CDC và replica

“Backup database” có thể gồm nhiều loại artifact, mỗi loại có quyền truy cập và rủi ro riêng.

| Artifact | Nội dung có thể có | Quyền cần chú ý |
| --- | --- | --- |
| Full DB snapshot | Password hash, salt, user metadata, MFA state | Snapshot list/copy/restore/decrypt |
| Logical dump | Các row được export, có thể chứa credential fields | Quyền export, file download, temporary storage |
| WAL/binlog | Thay đổi cũ/mới của credential, transaction metadata | Replication archive read, replay và retention |
| PITR archive | Full backup + log giao dịch theo thời gian | Quyền chọn điểm khôi phục và replay |
| Read replica snapshot | Bản sao của credential table | Quyền snapshot và dữ liệu có thể trễ |
| CDC stream/DLQ | Event thay đổi password hash, account state | Broker ACL, consumer, dead-letter access |
| App config backup | DB connection, KMS key ID, endpoint, secret reference | Secret store và config repository |
| KMS/secret recovery material | Khóa hoặc thông tin phục hồi khóa | Custodian, HSM policy, dual control |

### Không cần sao lưu mọi dữ liệu cùng một cách

Password hash có thể cần phục hồi cùng account state, nhưng raw pepper, token tạm, session cache và reset challenge có **lifecycle khác nhau**. Hãy quyết định:

- Trường nào phải backup để phục hồi tài khoản;
- Trường nào nên **không** đưa vào backup hoặc chỉ giữ digest;
- Trường nào cần lưu trữ ở secret manager riêng;
- Trường nào hết hạn và phải bị loại khỏi snapshot/export;
- Trường nào cần restore cùng transaction log để giữ đúng thứ tự thay đổi.

### Replica không thay thế backup

Replica thường phản ánh thay đổi xóa/sửa từ primary; nếu ransomware xóa bảng hoặc attacker xóa credential, replica có thể **sao chép chính sự cố đó**. Backup có retention/immutability và failure domain riêng là cần thiết để phục hồi. Ngược lại, backup cũ không phải bản sao đủ mới cho quyết định xác thực; restore cần xử lý dữ liệu giao dịch phát sinh sau thời điểm backup.

## 8. Phân quyền trên storage, database và backup vault

Kiểm soát truy cập cần áp dụng từ lúc tạo backup đến lúc lưu, tải, giải mã và xóa.

### Các lớp cần bảo vệ

1. **Database:** role backup chỉ đọc hoặc snapshot permission cần thiết; không dùng tài khoản superuser rộng nếu không bắt buộc.
2. **Backup agent:** workload identity riêng, scope đúng database/bucket/region.
3. **Object storage/vault:** private access, bucket policy, block public access, prefix/tenant isolation, versioning/retention.
4. **KMS/HSM:** tách decrypt/encrypt và key administration theo policy, audit mọi thao tác.
5. **Network:** private endpoint, TLS/mTLS, allowlist và egress control.
6. **Restore target:** môi trường cách ly, quyền DB writer chỉ cấp khi restore thực sự cần.
7. **Logs/audit:** lưu ở account/project độc lập, role ứng dụng không có quyền sửa/xóa.

### Quyền list cũng có giá trị

Ngay cả khi người dùng không thể download object, quyền list bucket có thể tiết lộ:

- Tên tenant, database hoặc môi trường;
- Thời gian snapshot và lịch backup;
- Tên file có thể chứa thông tin hệ thống;
- Số lượng bản sao và vị trí region;
- Pattern có thể giúp attacker nhắm mục tiêu.

Chỉ cấp quyền list metadata cho nhóm cần theo dõi job; không cấp toàn bộ namespace nếu chỉ cần trạng thái một backup.

### Tách account/project

Một kiến trúc thường có ích là lưu backup ở **backup account/project riêng** với production, có policy quản trị riêng và đường truy cập được phê duyệt. Tách account giảm rủi ro khi production IAM bị chiếm, nhưng phải kiểm tra trust relationship, cross-account role, replication target và quyền KMS để không vô tình tạo một đường bypass.

## 9. Quy trình cấp quyền download/decrypt backup

Download một backup chứa password hash nên là **một thao tác có mục đích cụ thể**, không phải quyền thường trực cho mọi developer.

Một quy trình tham khảo:

1. Người yêu cầu nêu **incident/change ticket**, database/tenant, thời điểm backup, mục đích và môi trường đích.
2. Hệ thống kiểm tra người yêu cầu có vai trò phù hợp và hoàn thành MFA.
3. Một approver độc lập xác nhận phạm vi và thời hạn.
4. Cấp quyền JIT tới **một object hoặc một backup set cụ thể**, không mở toàn bucket.
5. Nếu cần giải mã, cấp KMS decrypt quyền tạm thời và có scope; có thể yêu cầu dual control với dữ liệu đặc biệt nhạy cảm.
6. Download vào workstation/restore environment được quản lý; hạn chế local copy, USB, sync client và shell history.
7. Audit ghi identity, ticket, object ID, key ID, thời gian, source, action và kết quả — **không ghi nội dung backup hay secret**.
8. Khi hoàn thành, thu hồi session/role, xóa staging theo retention, xác minh artifact tạm không còn được chia sẻ.

### Presigned URL và link tạm

Presigned URL có thể cho phép download mà không cấp credential storage lâu dài, nhưng bản thân URL thường là **bearer capability**: ai có URL trong thời hạn và scope phù hợp có thể sử dụng. Vì vậy:

- TTL ngắn và object scope cụ thể;
- Không gửi URL qua chat/email công khai hoặc đưa vào log;
- Không để URL trong query string bị ghi vào referrer/analytics nếu có thể tránh;
- Có thể revoke bằng cách vô hiệu credential/policy hoặc object theo cơ chế nền tảng;
- Không coi việc URL hết hạn là đã xóa bản copy đã tải.

## 10. Audit: biết ai đã đọc, giải mã, restore và thay retention

Audit backup cần ghi **hành động và danh tính**, không sao chép nội dung dữ liệu nhạy cảm vào log.

| Sự kiện cần audit | Trường nên ghi | Không ghi |
| --- | --- | --- |
| Tạo backup | Job ID, source, target, timestamp, status, policy | Plaintext hoặc toàn bộ row |
| List/download | Principal, object ID, ticket, source network, result | Presigned URL đầy đủ, content |
| KMS decrypt/unwrap | Principal, key ID, context, thời điểm, result | Raw key/DEK/secret |
| Restore | Operator, approver, backup ID, target, recovery point, status | Password candidate hoặc raw hash |
| Thay retention/Object Lock | Ai đổi, giá trị trước/sau, approval, reason | Secret credential |
| Xóa backup | Object/version, retention check, approver, result | Nội dung backup |
| Thay key policy/disable key | Key ID, policy diff, principal, approval | Material khóa |
| Break-glass | Người dùng, lý do, thời hạn, ticket, actions | Token/session secret |

**Audit phải tách failure domain** khỏi tài khoản có thể xóa backup. Nếu một cloud admin có thể vừa xóa snapshot vừa xóa log chứng minh hành động đó, audit không còn là nguồn bằng chứng độc lập.

### Cảnh báo nên cân nhắc

- Download backup credential lớn hoặc ngoài khung giờ vận hành;
- Nhiều object được list/đọc trong thời gian ngắn;
- Một identity mới gọi KMS decrypt hoặc unwrap DEK;
- Thay retention, tắt Object Lock, xóa vault hoặc tắt replication;
- Tạo presigned URL với TTL dài bất thường;
- Restore vào môi trường production hoặc tài khoản cloud chưa từng dùng;
- Tải backup về thiết bị không quản lý;
- Audit logging bị disable hoặc sink không nhận sự kiện.

Không phải mọi lần backup job đọc dữ liệu đều là bất thường; alert phải phân biệt service identity theo lịch với thao tác con người và hành vi ngoài baseline.

## 11. Retention, xóa và quyền được khôi phục

Backup càng được giữ lâu, password hash cũ càng tồn tại lâu trong nhiều bản sao. Điều này có thể tạo rủi ro ngay cả khi password record hiện tại đã được nâng từ bcrypt cost thấp sang Argon2id.

### Lập retention theo mục đích

| Loại bản sao | Mục đích | Cân nhắc retention |
| --- | --- | --- |
| Daily/weekly full backup | Khôi phục lỗi dữ liệu/vận hành | Theo RPO/RTO và chính sách dữ liệu |
| PITR/WAL/binlog | Khôi phục tới thời điểm giao dịch | Giữ đủ dài để phục hồi, nhưng giới hạn quyền và vòng đời |
| Immutable ransomware copy | Phục hồi khi production bị xóa/mã hóa | Lock theo threat model, không kéo dài vô hạn |
| Monthly/archive | Yêu cầu lưu trữ dài hạn | Phân loại dữ liệu và quyền truy cập chặt hơn |
| Temporary restore copy | Kiểm tra hoặc staging | Xóa sau thời hạn case, có xác minh |
| Export phục vụ điều tra | Phục vụ incident cụ thể | Approval, custody, expiry và xóa an toàn |

Không nên giữ mọi snapshot “vĩnh viễn để phòng khi cần”. Cần xác định mục đích, người sở hữu, thời gian, vùng lưu và cách xóa.

### Xóa một password hash hiện tại không xóa mọi bản sao cũ

Khi user xóa tài khoản hoặc đổi password, hash cũ có thể vẫn nằm trong:

- Full backup còn retention;
- WAL/binlog hoặc PITR archive;
- Snapshot read replica;
- Object version trước;
- CDC topic, DLQ, analytics export;
- Backup vendor và restore staging.

Phải có **data lifecycle map** để biết bản sao nào tồn tại và khi nào hết hạn. Một số backup immutable không thể xóa từng row ngay; khi đó cần retention được phê duyệt, hạn chế quyền, mã hóa và quy trình không khôi phục dữ liệu đã bị xóa theo cách trái policy.

### Cryptographic erasure: dùng đúng giới hạn

Nếu mỗi backup object hoặc nhóm dữ liệu được mã hóa bằng DEK riêng, xóa/disable key có thể khiến ciphertext không thể giải mã. Tuy nhiên, đây là **biện pháp quản lý vòng đời khóa**, không phải nút “xóa dữ liệu” tuyệt đối:

- Có thể còn bản sao plaintext đã được restore/download;
- Wrapped DEK hoặc key version có thể còn ở nơi khác;
- Key có thể được backup/escrow theo DR;
- Xóa key nhầm có thể phá khả năng phục hồi hợp pháp;
- Cần chứng minh mọi đường sử dụng key đã bị vô hiệu hóa theo thiết kế.

Không xóa key chỉ để đáp ứng một yêu cầu xóa dữ liệu nếu chưa đánh giá tác động backup/DR và quy trình pháp lý.

## 12. Backup consistency và credential version

Một backup tốt cần **tính nhất quán nội bộ**: password hash, account status, MFA state, reset token consume state và credential version phải phản ánh một trạng thái transaction có thể khôi phục.

### Ví dụ backup không nhất quán

```text
Transaction đổi mật khẩu:
  UPDATE password_hash = H_new
  UPDATE credential_version = 21
  COMMIT

Snapshot không nhất quán:
  password_hash = H_new
  credential_version = 20

Hoặc:
  password_hash = H_old
  credential_version = 21
```

Nếu restore một tổ hợp như vậy, session validation, audit và chính sách thu hồi có thể không còn ý nghĩa. Hãy dùng cơ chế snapshot/backup nhất quán của DB, transaction log phù hợp và quy trình kiểm tra schema/foreign key/record version.

### Snapshot và point-in-time recovery

Một backup full ở thời điểm T cùng WAL/binlog sau T có thể hỗ trợ PITR tới một transaction boundary. Khi restore:

1. Chọn full backup và log theo đúng chain;
2. Xác minh checksum/manifest, source, timeline/LSN/GTID theo DB;
3. Restore vào môi trường cách ly;
4. Replay transaction log tới **điểm phục hồi được phê duyệt**;
5. Kiểm tra credential state và các transaction reset/disable/revoke;
6. Chỉ chuyển sang production khi đã reconcile dữ liệu cần thiết.

Không khẳng định “snapshot 02:00 là trạng thái đúng” nếu có password reset lúc 02:01 và recovery point dừng trước transaction đó.

## 13. Restore backup cũ có thể khôi phục credential đã bị thu hồi

Một backup cũ không chỉ có password hash cũ; nó có thể chứa:

- Tài khoản đã bị disable;
- Password hash trước lần reset;
- MFA factor đã bị gỡ/thu hồi;
- Recovery code đã tiêu thụ nhưng trong backup vẫn là “chưa dùng”;
- Session/revocation epoch cũ;
- Reset token còn trạng thái pending dù thực tế đã được tiêu thụ.

Vì vậy, **restore không đồng nghĩa đưa ngay database trở lại phục vụ đăng nhập**.

### Kịch bản

```text
T0: Backup ghi H_old, credential_version=7
T1: User reset password -> H_new, credential_version=8
T2: User revoke MFA factor -> version=9
T3: DB lỗi, đội vận hành restore backup T0
T4: Nếu mở login ngay: H_old và MFA cũ có thể được chấp nhận
```

Để tránh khôi phục quyền đã bị thu hồi:

- Restore trong **staging/isolation**, chưa nhận traffic người dùng;
- Replay WAL/PITR tới recovery point đủ mới nếu chain còn nguyên;
- Reconcile sự kiện password reset, account disable, MFA revoke, session revoke từ nguồn audit/credential event có độ tin cậy phù hợp;
- Nếu không chứng minh được trạng thái credential mới nhất, cân nhắc **bắt buộc reset password, re-enroll MFA hoặc thu hồi toàn bộ session** cho nhóm bị ảnh hưởng;
- Không khôi phục reset token/recovery code đã tiêu thụ thành trạng thái có thể dùng lại;
- Kiểm tra version đơn điệu hoặc recovery epoch trước khi mở login.

### Recovery epoch / revocation watermark

Một hệ thống có thể duy trì một **epoch hoặc watermark khôi phục** ở nguồn có thẩm quyền độc lập với backup DB chính, để phát hiện database được restore về trạng thái cũ. Khi mở dịch vụ, nó so trạng thái đã restore với epoch/revocation events được lưu bền vững.

Đây là một pattern kiến trúc, không phải trường chuẩn bắt buộc. Cần đảm bảo nguồn watermark **không bị rollback cùng backup**, có integrity, được backup/DR riêng và có quy trình khi chính nguồn này không khả dụng. Không dùng timestamp máy cục bộ đơn giản làm bằng chứng duy nhất.

## 14. Quy trình restore an toàn theo từng giai đoạn

Một restore credential database có thể được chia thành các giai đoạn có checkpoint:

```mermaid
flowchart TD
    A["Incident / restore request"] --> B["Xác định scope, owner, RPO/RTO"]
    B --> C["Approval + JIT backup/KMS access"]
    C --> D["Chọn backup, manifest, key version"]
    D --> E["Verify integrity + decrypt trong isolation"]
    E --> F["Restore staging, chưa public traffic"]
    F --> G["Replay WAL/PITR và validate schema"]
    G --> H["Reconcile password reset, MFA, disable, revocation"]
    H --> I["Rotate/revoke secret hoặc reset account bị ảnh hưởng"]
    I --> J["Smoke/security tests + approval cutover"]
    J --> K["Mở traffic có giám sát"]
    K --> L["Revoke JIT role, dọn staging, close audit"]
```

### Checklist từng giai đoạn

**Trước restore**

- Xác định incident, người chịu trách nhiệm, database/tenant, vùng và recovery point;
- Xác nhận approval, JIT identity, key version và quyền cần thiết;
- Kiểm tra backup manifest, checksum/chữ ký, object lock, nguồn và chain WAL;
- Xác nhận môi trường đích là staging/isolated và không có đường truy cập công khai.

**Trong restore**

- Giải mã trong vùng có kiểm soát, hạn chế bản copy tạm;
- Giữ log công cụ không chứa password hash/raw token;
- Restore với role DB đúng scope, không dùng superuser nếu không cần;
- Replay log theo đúng thứ tự và ghi nhận recovery point;
- Kiểm tra số bảng, row counts, constraints và tính nhất quán credential.

**Trước khi mở traffic**

- Kiểm tra mọi account disabled/locked, password reset, MFA revoke và recovery token consume;
- Xác nhận verifier hỗ trợ toàn bộ scheme hiện có: Argon2id, bcrypt, scrypt, PBKDF2;
- Kiểm tra pepper key/KMS version cần thiết vẫn có thể sử dụng;
- Kiểm tra cost/salt/PHC record không bị truncate hoặc đổi encoding;
- Thu hồi session/token cũ hoặc enforce credential version theo policy;
- Chạy test login giả, reset giả, MFA giả và recovery flow;
- Được approver xác nhận cutover.

**Sau restore**

- Thu hồi role JIT, temporary credentials và presigned URL;
- Dọn staging/export theo retention, xác minh không còn share link;
- Theo dõi login failure, account recovery, KDF errors, stale credential rejects;
- Lưu audit, recovery point, người phê duyệt, checksum và kết quả test.

## 15. Quyền truy cập backup và quyền truy cập KMS phải phối hợp nhưng không gộp

Để giải mã một backup đã mã hóa, người thực hiện thường cần **cả quyền đọc object lẫn quyền dùng key**. Nếu hai quyền được cấp cùng một role dài hạn, một lần chiếm role có thể lấy cả dữ liệu lẫn khả năng giải mã.

| Tình huống | Backup storage permission | KMS permission | Kết quả mong muốn |
| --- | --- | --- | --- |
| Backup writer tạo object | Write đúng bucket/prefix | Encrypt/wrap đúng key | Không có quyền download/decrypt mọi bản cũ |
| Operator xem trạng thái job | List metadata hạn chế | Không cần decrypt | Không đọc nội dung |
| Restore operator được duyệt | Get đúng object | Decrypt đúng key/context, thời hạn ngắn | Restore đúng case |
| Auditor xem lịch sử | Read audit | Không cần decrypt | Điều tra mà không đọc credential |
| Key administrator rotate policy | Không mặc định Get backup | Quản lý key lifecycle/policy | Không tự có quyền xem backup |
| Application runtime | Không có quyền backup object | Không có quyền backup decrypt | Chỉ truy cập runtime secrets cần thiết |

**Tách quyền không làm mất nhu cầu phối hợp:** restore có thể cần hai người/role cùng phê duyệt. Hệ thống phải audit cả việc cấp quyền storage và việc KMS unwrap/decrypt, với correlation ID để liên kết hai hành động.

### Encryption context / associated data

Một số KMS/envelope schemes hỗ trợ ràng buộc metadata như environment, tenant, backup ID hoặc purpose vào thao tác mã hóa/giải mã. Điều này giúp giảm khả năng dùng key/DEK sai ngữ cảnh. Metadata phải được xác thực, canonicalize và không chứa bí mật; **không tự chế encryption context rồi giả định mọi KMS có cùng semantics**.

## 16. Break-glass: quyền khẩn cấp có kiểm soát

Khi primary database, IAM hoặc control plane gặp sự cố, đội vận hành có thể cần quyền khẩn cấp để truy cập backup. Nếu break-glass không được thiết kế trước, người vận hành có thể dùng tài khoản admin dùng chung, tải backup về máy cá nhân và bỏ qua audit.

### Thiết kế break-glass

- Tài khoản khẩn cấp riêng, không dùng hàng ngày, có MFA mạnh và credential được bảo vệ.
- Quy trình kích hoạt yêu cầu incident ID, lý do, phạm vi, người phê duyệt nếu điều kiện cho phép.
- Cấp quyền **tạm thời**, scope backup cụ thể và key cụ thể; tự động hết hạn.
- Nếu cần bỏ qua một approval trong sự cố thật, phải có **post-incident review** và alert ngay.
- Ghi audit ra nơi độc lập; thông báo cho security/on-call khi sử dụng.
- Không cho phép break-glass tự xóa audit hoặc gỡ immutable retention mà không có kiểm soát bổ sung.
- Sau sự cố, rotate/revoke credential khẩn cấp, kiểm tra hoạt động, đóng session và đánh giá bản sao tạm.

**Break-glass không phải “superuser không kiểm soát”.** Mục tiêu là khôi phục dịch vụ khi đường bình thường hỏng nhưng vẫn duy trì dấu vết, phạm vi và trách nhiệm.

## 17. Ví dụ policy phân quyền: minh họa, không phải cấu hình copy-paste

Ví dụ JSON giả lập cách giới hạn backup writer vào một prefix và chỉ cho restore role đọc một object theo scope. Cú pháp thật phụ thuộc cloud provider/storage/KMS:

```json
{
  "role": "backup-writer",
  "allow": [
    {
      "action": ["object:create", "object:multipart-upload"],
      "resource": "backup-vault/auth-prod/daily/*"
    }
  ],
  "deny": [
    "object:delete",
    "object:retention:change",
    "key:decrypt",
    "key:policy:change"
  ],
  "credential": {
    "type": "workload-identity",
    "lifetime": "short"
  }
}
```

Đây là **mô tả quyền ở dạng khái niệm**, không phải IAM policy hợp lệ cho AWS/Azure/GCP hoặc một vendor cụ thể. Trong production cần kiểm tra **implicit deny/explicit deny**, quyền inherited, bucket policy, cross-account trust, service control policy, KMS grant và role chaining. Một policy allow không chứng minh các policy khác không mở thêm quyền.

### Pseudocode kiểm tra yêu cầu restore

```python
def authorize_backup_restore(request, principal, policy, audit):
    # PSEUDOCODE: các adapter IAM/KMS/audit phải triển khai thật.
    if not principal.mfa_verified:
        return False
    if not principal.has_role("restore-operator"):
        return False
    if not request.incident_id or not request.approval_id:
        return False
    if request.environment not in policy.allowed_restore_targets:
        return False
    if request.backup_id not in policy.approved_backup_ids:
        return False
    if request.expires_at <= policy.current_time():
        return False

    # Cấp quyền ngắn hạn; không log URL/secret/key material.
    grant = policy.issue_jit_grant(
        principal=principal.id,
        backup_id=request.backup_id,
        target=request.environment,
        ttl_seconds=policy.max_jit_ttl,
    )
    audit.record(
        event="BACKUP_RESTORE_AUTHORIZED",
        principal_ref=principal.audit_ref,
        incident_id=request.incident_id,
        backup_id=request.backup_id,
        target=request.environment,
        grant_ref=grant.id,
    )
    return grant
```

Đoạn mã chỉ minh họa **các điều kiện kiểm soát**, không phải code có thể triển khai. Nó chưa kiểm tra chữ ký approval, trạng thái incident, IAM policy thực tế, KMS encryption context, race giữa grant và expiry, hay việc thu hồi sau restore. Những phần đó cần được thực hiện trong hệ thống quản lý danh tính/quyền và audit phù hợp.

## 18. Backup của password hash: bảo vệ offline cracking

Nếu backup bị đánh cắp, attacker có thể lấy password hash cùng salt/cost và thử mật khẩu **ngoại tuyến**. Hãy đánh giá theo KDF:

| KDF | Metadata thường có | Tác động khi backup lộ |
| --- | --- | --- |
| **Argon2id** | PHC version, `m/t/p`, salt, tag | Memory-hard, cost cao hơn cho mỗi ứng viên nếu cấu hình phù hợp |
| **bcrypt** | Prefix, cost, salt, encoded output | Tăng chi phí CPU theo cost; chú ý lịch sử giới hạn 72 byte |
| **scrypt** | `N/r/p`, salt, `dklen`, digest | Memory-hard; attacker cần bộ nhớ/công việc tương ứng |
| **PBKDF2-HMAC** | PRF, iterations, salt, `dklen`, digest | Tăng công việc HMAC lặp, không memory-hard như Argon2id |

**Không có thuật toán nào khiến một backup hash bị lộ trở thành vô hại.** Password yếu hoặc tái sử dụng vẫn có thể bị đoán, đặc biệt với scheme/cost cũ. Rate limiting trên login server không giới hạn số ứng viên attacker thử trên bản dump.

### Không hạ cost để backup nhỏ hơn

Password hash thường có kích thước nhỏ; thay đổi cost chủ yếu ảnh hưởng **chi phí tính toán**, không phải cách nén backup đáng kể. Không được giảm Argon2id memory/time cost, bcrypt rounds hoặc PBKDF2 iterations chỉ để tăng tốc backup hay giảm size object.

### Không rehash backup bằng cách hash encoded hash

Nếu muốn chuyển một record bcrypt cũ sang Argon2id, không thể lấy `$2b$...` rồi gọi Argon2id hash trên chuỗi đó và tuyên bố đã nâng mật khẩu người dùng. Phải có **mật khẩu ứng viên đã xác minh thành công** hoặc dùng quy trình reset có xác minh quyền. Backup không chứa plaintext để batch rehash hợp lệ.

### Pepper có giúp nếu backup DB lộ?

Pepper được quản lý riêng có thể thêm một lớp bảo vệ trong một sơ đồ đã được đánh giá. Nhưng:

- Nếu attacker lấy được cả backup và pepper, lợi ích bổ sung đó mất đi;
- Nếu backup chứa pepper, việc tách secret đã thất bại;
- Nếu KMS quyền decrypt quá rộng, một compromise có thể lấy cả hai miền;
- Nếu pepper mất, có thể không verify được hash cũ và phải phục hồi key hoặc reset.

Vì vậy, **tách backup encryption key và password pepper**, giới hạn principal, key policy và audit. Không dùng một secret duy nhất cho mọi mục đích.

## 19. Xử lý sự cố: backup credential bị tải trái phép

Khi phát hiện backup có password hash bị truy cập/download trái phép, đừng chỉ xóa object hoặc rotate access key rồi kết luận đã xử lý. Attacker có thể đã giữ bản copy và đang dò đoán ngoại tuyến.

### Quy trình phản ứng tham khảo

1. **Khoanh vùng:** xác định object/version, tenant, thời điểm, principal, presigned URL, KMS decrypt events và vùng dữ liệu.
2. **Bảo toàn bằng chứng:** giữ audit log ở nơi độc lập, metadata, hash/checksum, network events; tránh sửa/xóa artifact cần điều tra.
3. **Chặn đường truy cập:** revoke session/role/URL, disable credential bị lộ, sửa IAM/KMS/bucket policy theo quy trình có kiểm soát.
4. **Xác định nội dung:** password hash, salt/cost, MFA state, token, PII, pepper/key material hoặc dữ liệu khác có bị lấy không?
5. **Đánh giá khả năng cracking:** scheme/cost cũ, password yếu/reuse, phạm vi tài khoản, liệu attacker có lấy được pepper hoặc key giải mã không.
6. **Ứng phó credential:** cân nhắc bắt buộc reset với nhóm hash yếu/nguy cơ cao, revoke session, re-enroll MFA nếu secret tương ứng lộ, tăng giám sát đăng nhập.
7. **Khắc phục nguyên nhân:** least privilege, JIT, backup account isolation, retention/immutable, KMS separation, audit coverage.
8. **Kiểm tra bản sao phụ:** replica snapshot, WAL/CDC, vendor, local restore staging, exports và backup thứ cấp.
9. **Thông báo/đánh giá nghĩa vụ:** theo policy nội bộ, hợp đồng và yêu cầu pháp lý áp dụng.
10. **Xác nhận phục hồi:** kiểm tra không còn role/URL bị lộ, audit đầy đủ và DR vẫn khôi phục được sau thay đổi.

### Nếu chỉ có password hash bị lộ

Không tự động khẳng định mọi tài khoản đều đã bị chiếm. Nhưng cũng không xem hash là vô hại:

- Xác định tỷ lệ record dùng KDF/cost yếu hoặc deprecated;
- Đánh giá mật khẩu người dùng có entropy thấp/tái sử dụng không;
- Dùng login telemetry để phát hiện credential stuffing, nhưng hiểu attacker có thể crack offline mà chưa login;
- Cân nhắc reset có mục tiêu hoặc toàn bộ theo mức độ sự cố;
- Đảm bảo MFA/passkey và session revocation đang hoạt động.

**Nếu pepper/key material hoặc backup encryption key cũng bị lộ**, đánh giá lại phạm vi và khả năng truy cập dữ liệu; đây có thể là sự cố nghiêm trọng hơn chỉ lộ ciphertext/hash.

## 20. Tình huống thực hành: backup vault bị chiếm quyền đọc

**Bối cảnh giả định:** một công ty có database primary lưu password hash Argon2id và một số tài khoản legacy bcrypt/PBKDF2. Backup hằng ngày được upload vào object storage trong cùng cloud account với production. Một role của developer có quyền `ListBucket` và `GetObject` trên toàn bộ vault; bucket đã bật mã hóa mặc định nhưng role này cũng có quyền KMS decrypt. Backup writer có quyền delete object và thay lifecycle policy.

Một access key bị lộ trong môi trường phát triển. Attacker:

1. List toàn bộ backup object và tìm file database;
2. Download snapshot và decrypt bằng KMS permission;
3. Lấy password hash, salt, KDF parameters và email;
4. Dò đoán mật khẩu offline trên máy riêng;
5. Trong lúc che giấu hành vi, xóa một số bản backup gần nhất và giảm retention.

Đội vận hành chỉ thấy “bucket encryption enabled” và ban đầu nghĩ dữ liệu không thể đọc nếu không có key.

### Những kiểm soát đã thiếu

| Thiếu sót | Tác động |
| --- | --- |
| Developer role có quyền Get toàn vault | Một credential bị lộ có thể lấy nhiều tenant/backup |
| Quyền KMS decrypt gộp với quyền object read | Attacker có cả ciphertext và khả năng giải mã |
| Backup account chung production | Chiếm production IAM mở đường tới bản sao |
| Writer được delete/đổi retention | Ransomware/attacker có thể phá khả năng phục hồi |
| Không có audit sink độc lập | Có thể xóa/che dấu sự kiện trong cùng miền quyền |
| Không có JIT/approval | Download không gắn với incident/case |
| Legacy hash tồn tại lâu | Bản dump có thể dễ crack hơn |

### Kế hoạch khắc phục

**Bước 1 — Thu hồi và bảo toàn:** revoke access key/session, preserve cloud audit, object versions, KMS events và các dấu vết. Không xóa backup bị truy cập trước khi điều tra hoàn tất.

**Bước 2 — Tách backup account:** chuyển vault sang account/project riêng, thiết lập cross-account trust scope hẹp và không cho production admin tự xóa retention.

**Bước 3 — Tách quyền:** backup writer chỉ upload, restore operator có JIT Get/decrypt theo object, key admin quản lý KMS riêng, retention admin có dual control, auditor đọc log độc lập.

**Bước 4 — Immutable copy:** bật versioning/Object Lock hoặc cơ chế tương đương, giữ bản offline/isolated; alert mọi thay đổi lifecycle, retention, replication và key policy.

**Bước 5 — Đánh giá credential exposure:** xác định hash/KDF/cost, pepper/key exposure, tài khoản có rủi ro cao; reset/rotate/revoke session theo mức ảnh hưởng, không dựa vào rate limit như biện pháp chống crack offline.

**Bước 6 — Kiểm tra DR:** restore thử từ vault mới, xác minh KMS key version, WAL/PITR chain, credential version, MFA state và khả năng đăng nhập trên staging.

**Bước 7 — Theo dõi:** monitor object downloads, KMS decrypt, JIT grants, stale credentials, login anomalies và số lượng hash legacy.

### Câu hỏi thảo luận

1. Mã hóa mặc định của bucket đã bảo vệ dữ liệu trước role có cả `GetObject` và `kms:Decrypt` chưa?
2. Vì sao read-only/Get-only role vẫn có thể tạo sự cố offline cracking?
3. Quyền nào cần tách giữa backup writer, restore operator, key administrator và retention administrator?
4. Nếu attacker đã tải backup, revoke URL/credential có xóa bản copy của attacker không?
5. Nếu backup bị lộ chỉ chứa hash bcrypt cost thấp, tại sao vẫn phải đánh giá reset/session chứ không chỉ tăng cost hiện tại?
6. Vì sao backup account riêng và immutable copy cần đi kèm audit sink độc lập?

## 21. Những ngộ nhận thường gặp

**“Backup chỉ là dữ liệu cũ, ít nhạy cảm hơn production.”** Sai. Nó có thể chứa password hash, MFA/recovery state và token ở thời điểm lịch sử.

**“Read-only role không thể gây hại.”** Sai. Quyền đọc/download hash cho phép dò đoán ngoại tuyến.

**“Bucket đã mã hóa nên người có quyền GetObject không thể đọc.”** Không nhất thiết. Nếu principal có thể dùng KMS decrypt hoặc service tự giải mã, ciphertext có thể trở thành plaintext.

**“Immutable backup không thể bị attacker lấy.”** Sai. Immutability chủ yếu ngăn sửa/xóa trong retention, không tự ngăn đọc/download.

**“Replica là backup.”** Không. Replica có thể sao chép xóa/sửa sai từ primary; backup có retention/failure domain và khả năng khôi phục riêng.

**“Có backup là có DR.”** Không. Cần kiểm thử restore, key recovery, WAL/PITR, consistency, RPO/RTO và quyền truy cập thực tế.

**“Chỉ cần một người có quyền backup_admin để xử lý nhanh.”** Điều này tập trung quyền create/read/decrypt/delete/retention vào một principal, tăng blast radius.

**“Có thể backup raw pepper cùng database để restore đơn giản.”** Sai. Pepper cần được quản lý độc lập; đưa nó vào dump làm mất lợi ích tách secret.

**“Mật khẩu đã được rehash hiện tại thì hash yếu trong backup cũ không còn nguy hiểm.”** Sai. Attacker giữ bản backup cũ vẫn có thể crack nó; có thể cần reset password nếu rủi ro yêu cầu.

**“Có thể batch rehash toàn bộ backup chỉ bằng cách hash chuỗi hash cũ.”** Sai. KDF mới phải nhận mật khẩu gốc đã xác minh hoặc mật khẩu mới qua reset.

**“Restore snapshot cũ rồi mở login ngay là an toàn.”** Sai. Password reset, disable, MFA revoke, recovery token consume và session version có thể bị rollback.

**“Độ trễ replication thấp nghĩa là không cần WAL/PITR.”** Sai. Cần phục hồi đến transaction boundary phù hợp và kiểm tra recovery point.

**“Xóa object nghĩa là mọi bản copy đã biến mất.”** Sai. Có thể còn version, snapshot, WAL, CDC, vendor copy, local export và backup thứ cấp.

**“Xóa KMS key là cách xóa backup đơn giản.”** Rủi ro. Có thể còn plaintext/dek khác hoặc làm mất khả năng DR hợp pháp; cần quy trình cryptographic erasure được đánh giá.

**“Audit log trong cùng bucket là đủ.”** Nếu principal xóa bucket cũng xóa audit, bằng chứng không độc lập.

**“Rate limiting login ngăn crack hash từ backup.”** Sai. Dò đoán diễn ra offline; cần KDF/cost/mật khẩu đủ mạnh và bảo vệ backup.

## 22. Checklist, câu hỏi tự kiểm tra và thực hành

### Checklist quyền truy cập backup

- [ ] Đã phân loại backup chứa password hash, salt, cost, MFA/recovery state và metadata là **credential-sensitive**?
- [ ] Có inventory cho full snapshot, logical dump, WAL/binlog, PITR, replica snapshot, CDC, object version, vendor và restore staging?
- [ ] Backup writer, operator, restore operator, KMS/key admin, retention admin và auditor được **tách quyền**?
- [ ] Service identity dùng workload/short-lived credential, scope đúng bucket/prefix/database/region?
- [ ] Con người dùng MFA mạnh, JIT access, ticket, approval và dual control cho download/decrypt/restore/delete nhạy cảm?
- [ ] Read-only/Get-only role vẫn được xem là quyền đọc credential material và được giới hạn?
- [ ] Backup được mã hóa in transit/at rest; quyền decrypt tách khỏi quyền đọc object?
- [ ] KEK/DEK và pepper được phân biệt, quản lý độc lập; key version cũ còn dùng được khi backup còn retention?
- [ ] Có versioning, immutable/WORM/offline hoặc failure domain riêng; production identity không tự gỡ mọi bảo vệ?
- [ ] Quyền thay retention, xóa version, disable replication và key policy có approval/audit?
- [ ] Bucket/vault không public, có private endpoint/network scope, TLS và tenant isolation?
- [ ] Presigned URL scope một object, TTL ngắn, không lộ qua log/chat/referrer?
- [ ] Audit log ghi principal/object/key/action/result/ticket và nằm ngoài quyền xóa của backup admin?
- [ ] Alert download/decrypt bất thường, thay retention, KMS decrypt, restore production và audit disabled?
- [ ] Retention có mục đích, thời hạn, data lifecycle map và xử lý các bản copy/WAL/CDC/snapshot?
- [ ] Restore luôn bắt đầu trong môi trường cô lập, xác minh integrity/manifest, replay WAL/PITR và kiểm tra schema?
- [ ] Trước cutover đã reconcile password reset, disable account, MFA revoke, one-time token và session/credential version?
- [ ] Có quy trình xử lý trường hợp restore cũ làm sống lại credential đã bị thu hồi?
- [ ] Backup không lưu plaintext password; pepper không được đóng gói cùng password hash trong DB dump?
- [ ] Đã kiểm thử key recovery/rotation, KMS outage, failover, RPO/RTO và restore end-to-end?
- [ ] Nếu backup bị lộ, có incident plan đánh giá offline cracking, reset password, revoke session và thông báo phù hợp?

### Câu hỏi tự kiểm tra

1. Vì sao password hash không phải plaintext nhưng vẫn cần được bảo vệ như dữ liệu xác thực nhạy cảm trong backup?
2. Read-only/Get-only backup role có thể tạo nguy cơ nào khi database dump bị tải xuống?
3. Khác nhau giữa quyền đọc ciphertext và quyền KMS decrypt là gì?
4. Tại sao backup encryption key/KEK và password pepper không nên được lưu chung với password hash?
5. Immutable/WORM bảo vệ thuộc tính nào, và không tự bảo vệ thuộc tính nào?
6. Những loại artifact nào ngoài full DB snapshot có thể chứa password hash hoặc credential state?
7. Vì sao replica không thay thế backup độc lập khi ransomware xóa dữ liệu primary?
8. Một backup có `H_new` nhưng `credential_version` cũ có thể tạo vấn đề gì khi restore?
9. Vì sao password reset đã commit sau recovery point cần được replay/reconcile trước khi mở login?
10. `password_record_version` và `credential_version` có thể hỗ trợ những mục tiêu khác nhau nào?
11. Khi rehash sau login, vì sao phải dùng mật khẩu ứng viên đã verify và CAS vào writer thay vì hash chuỗi hash cũ?
12. Nếu backup được mã hóa bằng KMS key version K1, tại sao không thể xóa K1 ngay sau khi rotate sang K2?
13. Presigned URL là bearer capability; những rủi ro nào còn tồn tại sau khi URL hết hạn?
14. Tại sao audit sink phải tách khỏi quyền xóa backup?
15. Những trạng thái nào cần reconcile sau khi restore: password reset, account disable, MFA, recovery token, session?
16. Vì sao restore trong staging/isolation trước khi cutover giúp giảm rủi ro?
17. Nếu attacker đã tải backup, revoke IAM credential có làm mất bản copy họ đã giữ không?
18. Rate limiting API có ngăn attacker thử Argon2id/bcrypt/PBKDF2 hash trên máy riêng không?
19. Khi nào có thể dùng cryptographic erasure và những bản plaintext nào có thể khiến thao tác đó không đủ?
20. Những metric/audit event nào chứng minh backup được đọc/giải mã/restore bởi đúng principal và đúng case?

### Bài thực hành thiết kế quyền

Giả sử một dịch vụ có:

- Một primary DB chứa password record Argon2id và một nhóm bcrypt legacy;
- Hai read replicas;
- Backup full mỗi ngày, WAL archive mỗi 5 phút;
- Object storage ở backup account riêng;
- KMS có key version K1 và K2;
- Một nhóm SRE vận hành và một nhóm Security audit.

Hãy thiết kế:

1. Role cho backup writer chỉ có quyền tạo backup;
2. Role cho restore operator chỉ đọc một backup set và dùng KMS decrypt trong một khoảng JIT;
3. Role key administrator không tự động đọc backup;
4. Role retention administrator không tự xóa audit;
5. Audit event cho download, decrypt, restore, retention change và key rotation;
6. Quy trình restore tới recovery point sau password reset gần nhất;
7. Quy tắc nếu không xác minh được credential version/MFA state mới nhất;
8. Kịch bản khi backup bị lộ và nhóm bcrypt legacy có cost thấp;
9. Test chứng minh không có plaintext password/pepper trong dump hoặc audit;
10. RPO/RTO, approval và điều kiện cutover về production.

**Ghi nhớ:** quyền truy cập backup là một phần của kiểm soát credential. Một bản backup có password hash có thể bị dùng để **dò đoán ngoại tuyến**; read-only, encryption at rest và immutable chỉ giải quyết những phần khác nhau của rủi ro. Hãy tách quyền tạo/đọc/giải mã/restore/xóa, quản lý KMS và pepper độc lập, bảo vệ snapshot/WAL/CDC/backup thứ cấp, audit ở failure domain riêng và giới hạn retention. Khi khôi phục, dùng staging, kiểm tra integrity, replay log và reconcile **password reset, MFA, recovery token, credential version và session revocation** trước khi mở traffic. Kết hợp với **Argon2id, bcrypt, scrypt, PBKDF2** có salt/cost phù hợp, MFA/passkey, rate limiting và quy trình ứng phó sự cố để bảo vệ toàn bộ vòng đời tài khoản.
