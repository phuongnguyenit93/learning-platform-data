# Retention backup

Backup giúp khôi phục dịch vụ sau lỗi phần cứng, thao tác nhầm, hỏng dữ liệu hoặc sự cố bảo mật. Nhưng một bản backup của hệ thống xác thực cũng có thể chứa **password hash, salt, metadata thuật toán, tài khoản đã bị khóa, token còn hiệu lực ở thời điểm chụp và nhiều dữ liệu cá nhân khác**. Nếu giữ bản backup quá lâu, sao chép không kiểm soát hoặc không xóa đúng hạn, tổ chức có thể duy trì một kho dữ liệu nhạy cảm ngay cả khi database chính đã được sửa và credential đã được nâng cấp.

Bài **“Retention backup”** thuộc chương **Backup và khôi phục** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Nội dung tập trung vào việc thiết kế vòng đời lưu giữ backup cho hệ thống quản lý mật khẩu: xác định phạm vi dữ liệu, mục tiêu RPO/RTO, thời hạn lưu, mã hóa backup, quản lý khóa và pepper, xử lý bản sao bất biến, xóa hết hạn, kiểm thử restore, tránh hồi sinh credential đã thu hồi và ứng phó khi backup bị lộ.

> **Nguyên tắc:** Backup cần đủ mới để khôi phục dịch vụ, đủ cũ để có điểm phục hồi khi dữ liệu hỏng, nhưng chỉ được giữ trong **thời hạn có mục đích và được phê duyệt**. Backup password hash vẫn là dữ liệu nhạy cảm có thể bị dò đoán ngoại tuyến. Mã hóa backup, kiểm soát truy cập, retention và quy trình restore đều là một phần của bảo vệ mật khẩu.

## 1. Retention backup là gì?

**Backup retention** là chính sách xác định:

- Dữ liệu nào được đưa vào backup.
- Tạo backup theo tần suất nào và giữ bao lâu.
- Có bao nhiêu bản full, incremental, snapshot hoặc archive.
- Backup được lưu ở đâu, ai có thể truy cập và bằng khóa nào.
- Khi hết hạn, bản backup và mọi bản sao được xử lý thế nào.
- Khi restore, làm sao đảm bảo trạng thái xác thực mới nhất không bị đảo ngược.

Retention khác với **backup frequency** và **recovery objective**:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Backup frequency | Bao lâu tạo một điểm backup? | Snapshot hằng ngày, WAL liên tục |
| Retention period | Giữ mỗi điểm backup trong bao lâu? | Giữ snapshot hằng ngày trong 14 ngày |
| RPO (Recovery Point Objective) | Có thể chấp nhận mất bao nhiêu dữ liệu mới nhất? | Tối đa 15 phút dữ liệu |
| RTO (Recovery Time Objective) | Dịch vụ cần phục hồi trong bao lâu? | Mục tiêu 2 giờ |
| Legal/security hold | Có lý do được phê duyệt để giữ lâu hơn không? | Điều tra sự cố theo phạm vi và thời hạn xác định |

Các số liệu ví dụ chỉ minh họa cách lập chính sách, **không phải thời hạn bắt buộc cho mọi tổ chức**. Thời gian giữ thực tế phải xuất phát từ yêu cầu phục hồi, quy định áp dụng, hợp đồng, phân loại dữ liệu, chi phí và mức độ rủi ro.

### 1.1. Vì sao retention quan trọng với password hashing?

Giả sử một account đã được nâng từ bcrypt cost thấp sang Argon2id. Database hiện tại chỉ còn Argon2id. Tuy nhiên, một snapshot tạo trước migration vẫn có thể chứa:

- Bản bcrypt cũ và salt tương ứng.
- Metadata cost yếu hơn.
- Bản ghi account đã bị xóa hoặc vô hiệu hóa.
- Password hash trước khi người dùng reset sau một sự cố.
- Token/session metadata đã hết hiệu lực ở hệ thống hiện tại.

Nếu snapshot cũ bị đánh cắp, đối thủ vẫn có thể thử đoán password từ **hash lịch sử**. Việc database hiện tại đã rehash không làm thay đổi bản backup đã tạo trước đó.

### 1.2. Retention không phải là “giữ mọi thứ mãi mãi”

Giữ backup vô thời hạn làm tăng:

- Số bản sao chứa password hash và dữ liệu cá nhân.
- Thời gian một bản hash yếu còn tồn tại trong phạm vi tổ chức kiểm soát.
- Số hệ thống, tài khoản dịch vụ và nhà cung cấp có khả năng truy cập.
- Chi phí mã hóa, lưu trữ, kiểm kê, kiểm thử restore và xử lý yêu cầu xóa.
- Độ phức tạp khi cần chứng minh dữ liệu đã hết hạn được xử lý đúng.

Ngược lại, retention quá ngắn có thể làm mất điểm phục hồi trước khi phát hiện hỏng dữ liệu hoặc ransomware. Mục tiêu là **giữ đủ cho nhu cầu đã xác định**, không kéo dài tùy tiện.

## 2. Những dữ liệu nào nằm trong backup của hệ thống xác thực?

Một backup database xác thực không chỉ chứa bảng user. Cần lập inventory theo từng nguồn:

| Thành phần | Dữ liệu có thể chứa | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Credential table | Encoded Argon2id/bcrypt/scrypt/PBKDF2 hash, salt, cost | Dò đoán mật khẩu ngoại tuyến |
| Account table | Email, username, trạng thái, profile, MFA enrollment metadata | PII, account enumeration, thông tin bảo mật |
| Credential history | Hash cũ, thời điểm đổi/reset, credential version | Khôi phục password cũ hoặc lộ lịch sử |
| Reset/invitation table | Token digest, purpose, expiry, consumed/revoked state | Replay nếu restore trạng thái cũ |
| Session/refresh-token store | Session IDs, token digest, expiry, revocation metadata | Hồi sinh phiên hoặc token đã thu hồi |
| Audit/security event | Login failures, password change, account disable, MFA changes | Rò dữ liệu định danh hoặc trạng thái bảo mật |
| Database WAL/binlog | Các thay đổi credential và transaction | Có thể chứa dữ liệu trước/sau khi thay đổi |
| Search/cache snapshot | Account status, credential metadata, limiter state | Dữ liệu cũ hoặc thiếu nhất quán |
| Configuration backup | Hash policy, pepper key references, KMS key IDs | Lộ cấu hình hoặc mất khả năng giải mã |
| Application/log archive | Request/error events, debug logs | Có thể chứa secret nếu logging sai |

### 2.1. Backup không được chứa password bản rõ

Trong thiết kế đúng:

- Mật khẩu chỉ tồn tại tạm thời trong bộ nhớ khi hash/verify.
- Database lưu encoded password hash có scheme, salt và tham số.
- Backup chứa bản sao của dữ liệu database đó, do vậy vẫn chứa **password hash**.
- Backup không được biến thành nơi lưu password bản rõ, file export CSV có password hoặc request body debug.

**Không bao giờ tạo một bản backup “dễ phục hồi” bằng cách lưu thêm mật khẩu gốc.** Nếu ứng dụng cần người dùng truy cập lại, dùng quy trình xác minh/đặt lại mật khẩu; không giải mã password.

### 2.2. Salt và pepper trong backup

**Salt** thường được lưu cùng encoded hash, ví dụ trong chuỗi PHC Argon2id. Nó không phải khóa bí mật. Khi backup credential table, salt cũng nằm trong bản backup và cần được bảo vệ cùng hash.

**Pepper** (nếu ứng dụng dùng) là một bí mật bổ sung ngoài database, thường được quản lý trong KMS/HSM hoặc secret manager. Backup database không tự bảo đảm có pepper; ngược lại, backup config có thể chứa **tham chiếu key ID** chứ không nên chứa plaintext pepper.

Khi khôi phục, cần bảo đảm:

- Đúng phiên bản pepper/key cần thiết vẫn có thể được truy cập theo quyền được phê duyệt.
- Khóa không bị xóa trước khi những backup còn retention hết hạn hoặc được chuyển đổi.
- Pepper được backup/escrow theo quy trình riêng nếu kiến trúc cần khả năng phục hồi.
- Không gộp pepper vào cùng file backup database dưới dạng plaintext.

Mất pepper có thể khiến hệ thống **không xác minh được** các credential phụ thuộc vào nó; vì vậy key lifecycle phải khớp với backup retention. Nhưng giữ pepper quá lâu hoặc cấp quyền rộng cũng làm tăng phạm vi ảnh hưởng.

## 3. Vòng đời backup và các bản sao

Một backup thường đi qua nhiều lớp lưu trữ:

```mermaid
flowchart TD
    A[Production credential database] --> B[Snapshot / logical backup]
    A --> C[WAL / binlog / PITR archive]
    B --> D[Encrypted backup object]
    C --> D
    D --> E[Primary backup region]
    D --> F[Cross-region copy]
    D --> G[Immutable / offline archive]
    E --> H[Lifecycle expiration]
    F --> H
    G --> H
    H --> I[Delete / crypto-erase theo policy]
    D --> J[Restore environment]
    J --> K[Reconcile credential revocations]
    K --> L[Validate and return to service]
```

Retention phải tính cả **mọi bản sao**: snapshot, incremental chain, WAL, replica backup, archive, object version, export thủ công và bản copy của nhà cung cấp. Xóa object trong một bucket không có nghĩa các bản sao ở region khác hoặc backup vault đã hết hạn.

### 3.1. Backup full, incremental và point-in-time recovery

| Kiểu | Mục đích | Ảnh hưởng tới retention |
| --- | --- | --- |
| Full backup | Một điểm dữ liệu đầy đủ | Có thể là điểm gốc cho chuỗi incremental |
| Incremental backup | Chỉ lưu phần thay đổi kể từ điểm trước | Phải giữ đủ chuỗi để restore |
| Differential backup | Thay đổi kể từ full gần nhất | Cần full gốc và differential phù hợp |
| WAL/binlog archive | Phát lại transaction để phục hồi đến một thời điểm | Retention phải bao phủ khoảng PITR được cam kết |
| Snapshot storage | Điểm ảnh chụp volume/database | Cần kiểm tra copy, version và chính sách xóa |
| Logical export | Dữ liệu được xuất thành dump/records | Có thể chứa dữ liệu nhạy cảm dễ đọc nếu không mã hóa |

Không thể xóa tùy ý một incremental nằm giữa chuỗi nếu các bản sau phụ thuộc vào nó. Công cụ backup cần quản lý **dependency graph** và chỉ xóa khi điểm restore còn lại vẫn đầy đủ.

### 3.2. Backup database và WAL phải nhất quán

Nếu credential table được snapshot ở thời điểm A nhưng WAL được ghép từ một mốc không tương thích, restore có thể tạo ra trạng thái không nhất quán. Cần dùng cơ chế backup/PITR của database đã được hỗ trợ, kiểm tra checkpoint/LSN hoặc transaction marker tương ứng, và thử restore định kỳ.

Đối với hệ thống auth, tính nhất quán quan trọng vì một transaction có thể đồng thời:

- Thay password hash.
- Tăng `credential_version`.
- Thu hồi reset token hoặc invitation.
- Ghi audit/outbox event.
- Cập nhật trạng thái account.

Restore chỉ một bảng credential mà không khôi phục hoặc đối soát các bảng trạng thái liên quan có thể tạo ra **đường xác thực sai**.

## 4. Xác định retention từ RPO, RTO và rủi ro

Không chọn retention chỉ vì “storage rẻ” hoặc “hệ thống khác giữ 90 ngày”. Bắt đầu bằng các câu hỏi:

1. Nếu database bị xóa hoặc mã hóa, cần quay lại thời điểm nào?
2. Mất tối đa bao nhiêu transaction credential là chấp nhận được?
3. Mất bao lâu để restore database, WAL và các phụ thuộc?
4. Bao lâu mới phát hiện một lỗi dữ liệu âm thầm?
5. Có yêu cầu pháp lý, hợp đồng hoặc legal hold nào áp dụng?
6. Dữ liệu nào cần giữ để điều tra, dữ liệu nào không còn mục đích?
7. Các backup có được sao chép sang vùng/nhà cung cấp khác không?

### 4.1. RPO và tần suất backup

RPO là lượng dữ liệu mới nhất có thể chấp nhận mất khi xảy ra sự cố.

| Nhu cầu minh họa | Cơ chế có thể cân nhắc |
| --- | --- |
| RPO 24 giờ | Backup hằng ngày có thể đủ nếu workload và rủi ro phù hợp |
| RPO 1 giờ | Snapshot/log backup thường xuyên hơn |
| RPO 15 phút | WAL/binlog/PITR liên tục hoặc chu kỳ ngắn |
| RPO gần 0 | Replication đồng bộ hoặc kiến trúc HA phù hợp; backup vẫn cần thiết |

Replication không thay thế backup: xóa nhầm hoặc dữ liệu bị sửa trái phép có thể được replicate sang node khác. Cần điểm phục hồi độc lập.

### 4.2. RTO và khả năng phục hồi

RTO là thời gian mục tiêu để dịch vụ trở lại trạng thái hoạt động. Backup có retention dài nhưng không có hướng dẫn restore, khóa giải mã hoặc tài nguyên để chạy database thì **không đáp ứng RTO**.

RTO cần tính cả:

- Cấp phát hạ tầng và quyền truy cập khôi phục.
- Lấy backup và giải mã.
- Restore full/incremental/WAL.
- Khôi phục key references, pepper và cấu hình hash policy.
- Đối soát credential revocation và account state.
- Kiểm thử login, password reset, MFA và session behavior.
- Chuyển traffic và giám sát sau phục hồi.

### 4.3. Ví dụ retention tiers

Bảng sau là **một ví dụ thiết kế để thảo luận**, không phải lịch bắt buộc:

| Loại điểm phục hồi | Tần suất ví dụ | Thời hạn ví dụ | Mục đích |
| --- | --- | --- | --- |
| PITR/WAL | Liên tục | 7 ngày | Khôi phục transaction gần thời điểm lỗi |
| Daily snapshot | Mỗi ngày | 14 ngày | Phục hồi nhanh trong vận hành |
| Weekly full | Mỗi tuần | 8 tuần | Có điểm phục hồi xa hơn |
| Monthly archive | Mỗi tháng | Theo yêu cầu đã phê duyệt | Điều tra/tuân thủ nếu có căn cứ |
| Incident hold | Khi có sự cố được phê duyệt | Theo quyết định hold | Bảo toàn bằng chứng trong phạm vi xác định |

Retention của từng lớp phải được tính **cùng dependency**. Nếu WAL chỉ giữ 7 ngày nhưng daily snapshot cần PITR 14 ngày thì thiết kế không nhất quán. Nếu monthly archive chứa credential cũ, phải có lý do rõ ràng và quyền truy cập chặt hơn.

### 4.4. Retention theo phân loại dữ liệu

Có thể phân lớp:

- **Operational backup:** phục vụ khôi phục thường xuyên, retention ngắn và tự động.
- **Disaster recovery copy:** phục vụ sự cố vùng/nhà cung cấp, được mã hóa và kiểm soát độc lập.
- **Long-term archive:** chỉ giữ khi có mục đích được phê duyệt, giới hạn quyền và theo dõi truy cập.
- **Legal/security hold:** ngoại lệ có owner, lý do, phạm vi, thời hạn xem xét và quy trình giải phóng hold.

Không dùng nhãn “compliance” chung chung để giữ mọi backup vô thời hạn. Ghi rõ **quy định/yêu cầu nào**, dữ liệu nào, ai phê duyệt và khi nào rà soát lại.

## 5. Thiết kế chính sách retention cụ thể

Một chính sách tốt có thể trả lời được **ai chịu trách nhiệm, điều gì được giữ, trong bao lâu và điều gì xảy ra khi hết hạn**.

### 5.1. Các trường cần định nghĩa

| Trường chính sách | Ý nghĩa |
| --- | --- |
| `backup_class` | Full, incremental, WAL/PITR, archive, DR copy |
| `data_scope` | Database/table/object và loại dữ liệu |
| `created_at` | Thời điểm backup được tạo |
| `expires_at` | Thời điểm hết hạn theo retention |
| `retention_policy_id` | Phiên bản chính sách áp dụng |
| `encryption_key_id` | Tham chiếu khóa mã hóa backup |
| `immutable_until` | Hạn bất biến nếu có |
| `legal_hold_id` | Tham chiếu hold được phê duyệt nếu có |
| `replica_locations` | Danh sách vị trí copy/region/vault |
| `restore_point_id` | ID điểm phục hồi và dependency |
| `integrity_status` | Kết quả kiểm tra checksum/manifest |
| `deletion_status` | Pending, expired, deleted, crypto-erased hoặc hold |

Không đưa password hash, salt, token hay dữ liệu người dùng vào **metadata catalog** của backup nếu không cần. Catalog nên mô tả backup và vị trí, không sao chép nội dung credential.

### 5.2. Ví dụ policy dạng YAML

Đây là **ví dụ minh họa**, không phải cấu hình đã triển khai:

```yaml
backup_policy:
  policy_id: auth-database-retention-v1
  scope:
    - credential_database
    - auth_metadata
    - transaction_log_archive
  encryption:
    at_rest: required
    envelope_encryption: required
    key_reference: managed-kms-key-id
  recovery:
    rpo_target: 15m
    rto_target: 2h
  retention:
    transaction_logs: 7d
    daily_snapshots: 14d
    weekly_snapshots: 8w
    long_term_archive: approved-exception-only
  expiration:
    automatic: true
    include_replicas: true
    include_object_versions: true
  restore:
    require_integrity_check: true
    require_credential_reconciliation: true
    require_security_signoff: true
```

Các giá trị `15m`, `2h`, `7d`, `14d` và `8w` chỉ là ví dụ. Mỗi tổ chức cần kiểm tra rằng chuỗi incremental, WAL, replica và archive thật sự đáp ứng được RPO/RTO cùng retention.

### 5.3. Owner và phê duyệt

Ít nhất cần xác định:

- **Data owner:** phân loại dữ liệu và mục đích giữ.
- **Service owner:** yêu cầu phục hồi và mức độ ưu tiên.
- **Backup/platform owner:** triển khai lifecycle và kiểm tra restore.
- **Security owner:** mã hóa, access control, incident response.
- **Compliance/legal owner:** xác nhận yêu cầu hold hoặc thời hạn pháp lý nếu áp dụng.

Một người không nên tự cấp quyền rộng để vừa đọc backup chứa password hash, vừa thay đổi retention, vừa xóa audit trail mà không có kiểm soát độc lập.

## 6. Mã hóa backup và quản lý khóa

Password hash có salt và work factor vẫn là dữ liệu có giá trị đối với đối thủ. Backup cần được mã hóa **trước khi ghi vào storage không tin cậy** và bảo vệ trong quá trình truyền.

### 6.1. Envelope encryption

Một mô hình thường dùng:

1. Tạo một **Data Encryption Key (DEK)** ngẫu nhiên cho backup hoặc đối tượng backup.
2. Mã hóa nội dung backup bằng thuật toán AEAD phù hợp.
3. Dùng **Key Encryption Key (KEK)** được quản lý trong KMS/HSM để bọc DEK.
4. Lưu ciphertext, wrapped DEK, key ID và metadata cần thiết.
5. Khi restore, principal được phê duyệt yêu cầu KMS unwrap DEK rồi giải mã và kiểm tra integrity.

```mermaid
flowchart TD
    A[Database backup bytes] --> B[Generate random DEK]
    B --> C[AEAD encrypt backup]
    D[KMS/HSM KEK] --> E[Wrap DEK]
    B --> E
    C --> F[Ciphertext + authenticated metadata]
    E --> F
    F --> G[Backup storage / replicas]
    G --> H[Authorized restore workflow]
    H --> I[KMS unwrap DEK]
    I --> J[AEAD decrypt + integrity verify]
    J --> K[Isolated restore environment]
```

### 6.2. Mã hóa không thay thế retention và access control

Nếu một tài khoản dịch vụ có quyền đọc backup **và** giải mã DEK, kẻ tấn công chiếm tài khoản đó có thể lấy plaintext backup. Vì vậy cần:

- Tách quyền đọc object khỏi quyền sử dụng KMS key khi phù hợp.
- Giới hạn principal, role, network path và thời gian cấp quyền restore.
- Dùng MFA/approval cho thao tác nhạy cảm.
- Audit mọi lần đọc backup, unwrap key, restore và thay đổi policy.
- Bảo vệ bản sao ở region khác và backup offline tương đương.
- Không để key plaintext nằm cạnh backup hoặc trong file cấu hình.

**Mã hóa at rest** giúp bảo vệ khi storage bị lấy cắp mà không có khóa; nó không ngăn người đã có quyền giải mã hoặc ứng dụng restore hợp lệ đọc dữ liệu.

### 6.3. Rotation và key retention

Đổi KEK không nhất thiết phải mã hóa lại toàn bộ backup nếu thiết kế envelope encryption cho phép **rewrap DEK**. Nhưng phải xác minh metadata và bản sao cũ được xử lý nhất quán.

Một quy tắc quan trọng: **không xóa khóa giải mã khi backup còn retention và vẫn cần restore**. Nếu xóa key quá sớm, backup vẫn tồn tại nhưng không thể khôi phục. Nếu giữ key vô thời hạn, dữ liệu backup đã hết hạn có thể tiếp tục được giải mã. Key lifecycle cần gắn với backup lifecycle và ngoại lệ hold.

### 6.4. Backup key khác pepper

| Khóa | Mục đích | Nơi quản lý |
| --- | --- | --- |
| Backup DEK | Mã hóa nội dung backup | Sinh riêng cho backup/object, được bọc bởi KEK |
| Backup KEK | Bọc/giải bọc DEK | KMS/HSM với quyền hạn chế |
| Password pepper | Bí mật bổ sung trong password verification nếu ứng dụng dùng | Secret manager/KMS/HSM, tách khỏi credential DB |
| TLS private key | Bảo vệ kết nối | PKI/secret management riêng |

Không tái sử dụng cùng một key cho tất cả mục đích. Backup encryption key không tự thay thế pepper; pepper không phải khóa để giải mã backup. Mất mỗi loại khóa tạo ra hậu quả phục hồi khác nhau.

## 7. Pepper và khả năng phục hồi credential

Một số hệ thống áp dụng pepper như một bí mật bổ sung ngoài salt. Nếu thiết kế dùng pepper:

- Không lưu pepper trong cùng database chứa password hash.
- Xác định rõ key ID/version được dùng cho mỗi credential.
- Có chính sách rotation và cách verify record cũ.
- Có phương án backup/escrow được kiểm soát để khôi phục khi KMS/HSM gặp sự cố.
- Chỉ cấp quyền sử dụng pepper cho auth service cần thiết, không cấp cho mọi worker backup.

### 7.1. Nếu mất pepper thì sao?

Nếu pepper là đầu vào bắt buộc của phép xác minh và không còn key tương ứng, ứng dụng có thể **không verify được** password hash phụ thuộc vào pepper. Backup database đầy đủ nhưng thiếu pepper không nhất thiết đủ để phục hồi khả năng đăng nhập.

Không giải quyết bằng cách bỏ pepper rồi thử password như thể record không dùng pepper. Phải biết scheme/key version của record và thực hiện recovery/migration được thiết kế trước.

### 7.2. Nếu pepper bị lộ thì sao?

Phạm vi ảnh hưởng phụ thuộc cách kết hợp pepper với KDF, việc attacker có cả database hay không, và khả năng thu hồi key. Cần đánh giá credential record, rotate key theo thiết kế, xác định account cần đổi password và theo dõi login bất thường. **Chỉ đổi key tham chiếu** mà không hiểu format record có thể khiến tất cả user không đăng nhập được.

### 7.3. Khóa bị xóa và backup hết hạn

Nếu backup cũ hết retention, mọi bản sao được xử lý đúng và không còn mục đích phục hồi, key riêng của backup có thể được đưa vào quy trình hủy theo chính sách. Nhưng nếu cùng một KEK bảo vệ nhiều backup còn hiệu lực, không được xóa key chung chỉ vì một bản đã hết hạn.

## 8. Retention của hash yếu và hash lịch sử

Đây là phần quan trọng riêng với password hashing.

Giả sử hệ thống chuyển các tài khoản từ PBKDF2 iterations thấp hoặc bcrypt cost cũ sang Argon2id. Database hiện tại đã cập nhật, nhưng:

```text
T0: Backup B0 chứa hash legacy H0
T1: User đăng nhập đúng, rehash thành H1 (Argon2id)
T2: Database chính chỉ còn H1
T3: Backup B0 vẫn còn trong retention
T4: B0 được sao chép sang DR vault và archive
T5: B0 bị xóa ở primary bucket nhưng copy DR chưa hết hạn
```

**H0 vẫn tồn tại trong B0 và các bản sao** cho đến khi lifecycle của tất cả bản copy xử lý xong. Nếu B0 bị lấy, đối thủ có thể dò H0 ngoại tuyến bằng tham số cũ.

### 8.1. Điều retention có thể và không thể làm

| Hành động | Tác dụng |
| --- | --- |
| Rehash account trong database chính | Tăng bảo vệ cho record hiện tại; không sửa backup đã chụp |
| Giảm retention backup cũ theo policy hợp lệ | Giảm thời gian và số bản sao hash legacy còn tồn tại |
| Xóa một bản object ở primary | Không bảo đảm xóa replica, version, archive hoặc immutable copy |
| Mã hóa backup và giới hạn key | Giảm rủi ro khi storage bị truy cập trái phép |
| Hủy key mã hóa riêng cho backup | Có thể làm ciphertext không thể giải mã nếu không còn key copy; cần kiểm chứng thiết kế |
| Buộc đổi password sau sự cố lộ backup | Giảm nguy cơ dùng password đã bị đoán/lộ trong tương lai |

### 8.2. Không kéo dài backup legacy không có mục đích

Khi một đợt migration hoàn tất:

1. Đánh dấu policy/profile legacy đã ngừng tạo hash mới.
2. Theo dõi số account còn record legacy trong database chính.
3. Xác định backup nào còn chứa record legacy và ngày hết hạn tương ứng.
4. Không tự sửa nội dung backup bất biến; giữ nguyên tính toàn vẹn và để lifecycle xử lý.
5. Nếu có sự cố bảo mật, đánh giá có cần reset/rotate credential hay không; không chờ backup hết hạn để giảm nguy cơ cho user.
6. Khi hết retention, xác nhận bản sao và dependency liên quan đã được xóa/crypto-erased theo thiết kế.

Không tạo bản backup mới vô thời hạn chỉ để giữ lại lịch sử hash yếu. Nếu cần audit, có thể giữ **metadata migration aggregate** hoặc sự kiện không chứa encoded hash/password, theo policy riêng.

### 8.3. Retention không thay thế incident response

Nếu backup chứa hash yếu bị truy cập trái phép, attacker có thể giữ một bản copy ngoài quyền kiểm soát của tổ chức. Xóa backup hiện tại không xóa được bản đã bị lấy. Phải đánh giá:

- Backup có chứa password hash nào, scheme/cost ra sao?
- Có chứa pepper hoặc tài liệu cấu hình hỗ trợ cracking không?
- Backup có bị giải mã hoặc khóa giải mã bị truy cập không?
- Tài khoản nào bị ảnh hưởng và password có bị tái sử dụng không?
- Có cần bắt buộc reset, thu hồi session/refresh token và tăng MFA không?

## 9. Khi hết hạn: xóa, immutable backup và legal hold

Retention policy chỉ có ý nghĩa khi **hết hạn dẫn đến hành động được kiểm soát**.

### 9.1. Các trạng thái vòng đời

```text
CREATED
  -> ENCRYPTED
  -> VERIFIED
  -> ACTIVE_RETENTION
  -> EXPIRED
  -> DELETE_PENDING
  -> DELETED / CRYPTO_ERASED

Ngoại lệ:
  ACTIVE_RETENTION -> LEGAL_HOLD
  LEGAL_HOLD -> REVIEWED_RELEASE -> EXPIRED
```

Trạng thái cần được ghi trong catalog/metadata, có audit. Không sửa nội dung backup để đánh dấu hết hạn; trạng thái lifecycle nằm ở hệ thống quản lý backup.

### 9.2. Immutable/WORM backup

Backup bất biến (immutable/WORM) giúp chống xóa/sửa trái phép trong một khoảng thời gian. Điều đó có nghĩa hệ thống **cố ý không cho xóa sớm** trước ngày hết hạn hoặc trước khi hold được giải phóng theo quyền phù hợp.

Ưu điểm:

- Giảm nguy cơ ransomware hoặc tài khoản bị chiếm xóa mọi điểm phục hồi.
- Bảo vệ tính toàn vẹn của bằng chứng trong thời gian được phê duyệt.
- Tạo ranh giới chống sửa/xóa do thao tác nhầm.

Đánh đổi:

- Không thể tùy ý xóa một backup có dữ liệu cá nhân ngay khi có yêu cầu.
- Backup có hash yếu hoặc credential đã thu hồi có thể còn tồn tại đến hết thời gian lock.
- Cần xác định retention/immutability **trước khi ghi**, không chọn thời hạn dài vô hạn.

Immutable không đồng nghĩa mã hóa, và mã hóa không đồng nghĩa immutable. Hai kiểm soát bảo vệ hai thuộc tính khác nhau.

### 9.3. Object versioning và bản sao ẩn

Khi xóa một object, storage có thể chỉ tạo delete marker trong khi version cũ vẫn tồn tại. Cần kiểm tra:

- Version history của object.
- Replication destination và backlog.
- Archive/cold storage.
- Snapshot của volume hoặc backup catalog.
- Bản export tải về của operator.
- Backup của log/telemetry chứa cùng dữ liệu.
- Cache hoặc temporary restore workspace.

Retention job phải xử lý dependency theo đúng semantics của nền tảng, không chỉ gọi một thao tác delete cho tên object hiện tại.

### 9.4. Crypto-erasure

Trong một thiết kế phù hợp, hủy khóa riêng bảo vệ một backup có thể làm ciphertext không còn giải mã được. Nhưng chỉ có thể gọi đó là **crypto-erasure** khi:

- Mỗi backup hoặc nhóm dữ liệu có khóa được phân tách đủ để xóa mục tiêu.
- Không còn wrapped key, replica, escrow hoặc bản export của khóa có thể khôi phục.
- Thuật toán mã hóa và metadata được thiết kế đúng.
- Việc hủy key được xác nhận/audit theo quy trình.
- Không có bản plaintext đã restore hoặc copy ngoài phạm vi.

Nếu nhiều backup dùng chung một KEK, hủy KEK có thể phá khả năng phục hồi của tất cả. Nếu backup đã giải mã ra file tạm, hủy key không xóa file plaintext đó.

### 9.5. Legal/security hold

Hold là ngoại lệ có phạm vi và owner. Cần ghi:

- Lý do và căn cứ phê duyệt.
- Backup/object/period cụ thể bị giữ.
- Người chịu trách nhiệm và nhóm có quyền truy cập.
- Ngày bắt đầu, lịch review và điều kiện giải phóng.
- Các yêu cầu bảo toàn integrity/evidence.
- Cách quay lại lifecycle xóa khi hold kết thúc.

Không dùng hold để trì hoãn mọi thao tác xóa mà không có thời hạn rà soát.

## 10. Restore có thể hồi sinh credential đã bị thu hồi

Một snapshot cũ có thể khôi phục **password hash cũ**, reset token chưa dùng, account đã bị disable, MFA state cũ hoặc session chưa bị revoke. Đây là rủi ro đặc thù của hệ thống xác thực.

### 10.1. Ví dụ khôi phục lùi trạng thái

```text
Ngày 01:
  password hash = H_old
  credential_version = 4
  reset token R chưa dùng
  account = ACTIVE

Ngày 10:
  user reset password -> H_new
  credential_version = 5
  R bị consume
  session cũ bị revoke

Ngày 12:
  Restore snapshot ngày 01

Trạng thái nguy hiểm nếu không reconcile:
  H_old trở lại
  version quay về 4
  R có thể trông như chưa dùng
  account/session state cũ được phục hồi
```

Nếu chỉ kiểm tra database đã chạy, dịch vụ có thể chấp nhận password cũ hoặc reset token đã bị tiêu thụ. Restore cần **đối soát sự kiện bảo mật sau điểm backup** trước khi mở lại traffic.

### 10.2. Dùng security event ledger hoặc nguồn trạng thái mới hơn

Một kiến trúc có thể lưu các sự kiện quan trọng ở một hệ thống append-only hoặc kho được bảo vệ độc lập:

- Password changed/reset và credential version mới.
- Account disabled/deleted/locked.
- Reset token/invitation consumed hoặc revoked.
- Session/refresh-token revocation epoch.
- MFA reset/enrollment change.
- Pepper/key version changes.

Khi restore snapshot cũ, replay hoặc đối soát các sự kiện sau snapshot theo một quy trình có thể kiểm chứng. Nguồn ledger này cũng cần backup, retention và quyền truy cập; không giả định chỉ cần một log thường là đủ tin cậy.

### 10.3. Credential epoch và session invalidation

Một account có thể giữ trường `credential_version` tăng đơn điệu khi password thay đổi. Session/token có thể gắn với version/epoch tại lúc phát hành; khi kiểm tra session, server so với version hiện tại theo kiến trúc.

Sau restore, cần bảo đảm version/epoch **không bị lùi** so với nguồn trạng thái có thẩm quyền. Có thể dùng:

- Security event ledger đã bảo vệ.
- Version counter ở kho độc lập với snapshot được restore.
- Global/session revocation epoch tăng sau recovery.
- Thu hồi tất cả session/refresh token và buộc xác thực lại nếu không thể chứng minh tính liên tục.

Không dựa vào một counter trong cùng snapshot cũ để phát hiện chính snapshot đó đã lùi thời gian.

### 10.4. Reset token và invitation phải được đối soát

Một reset token hoặc invitation token được tiêu thụ sau snapshot có thể xuất hiện lại như chưa dùng khi restore. Nếu endpoint chỉ kiểm tra `consumed_at IS NULL` trong database vừa restore, token có thể bị replay.

Các biện pháp:

- Lưu trạng thái consume/revoke trong nguồn có tính bền vững và phục hồi nhất quán.
- Tăng generation/version của credential và ràng buộc token với generation lúc phát hành.
- Sau recovery, vô hiệu hóa token có trạng thái không thể xác định.
- Thu hồi mọi token/session thuộc khoảng thời gian có nguy cơ bị rollback.
- Không phát full session cho tới khi reconciliation hoàn tất.

## 11. Quy trình restore an toàn cho hệ thống password hashing

Restore không kết thúc ở việc database báo “healthy”. Cần một **recovery gate** trước khi mở lưu lượng xác thực.

```mermaid
flowchart TD
    A[Declare recovery event] --> B[Chọn restore point đã xác minh]
    B --> C[Kiểm tra manifest, checksum, backup key]
    C --> D[Restore vào môi trường cô lập]
    D --> E[Replay WAL / xác minh transaction consistency]
    E --> F[Khôi phục key references và pepper access]
    F --> G[Reconcile password changes / revocations]
    G --> H[Invalidate sessions và reset tokens không chắc chắn]
    H --> I[Kiểm tra hash format, account state, MFA]
    I --> J[Security sign-off và functional smoke tests]
    J --> K[Chuyển traffic có kiểm soát]
```

### 11.1. Các bước thực tế

1. **Kích hoạt quy trình recovery:** ghi nhận incident/change ID, owner, phạm vi và người phê duyệt.
2. **Chọn restore point:** dựa trên thời điểm lỗi, RPO, tình trạng integrity và nguồn backup độc lập.
3. **Xác minh backup:** manifest, checksum/authentication tag, chữ ký nếu có, key ID và dependency của incremental/WAL.
4. **Restore cô lập:** không cho user traffic hoặc outbound email/token flow chạy tự động từ dữ liệu chưa được kiểm tra.
5. **Phát lại transaction:** đưa database tới điểm nhất quán theo PITR.
6. **Khôi phục key access:** xác minh KMS/KEK/pepper version theo quyền phê duyệt; không xuất key ra file tạm.
7. **Đối soát bảo mật:** áp dụng password reset, account disable, token consume/revoke, MFA và session revocation xảy ra sau snapshot.
8. **Kiểm tra credential:** scheme/format/cost allowlist, PHC string không bị cắt, metadata và input profile phù hợp.
9. **Kiểm thử chức năng:** login test account, password mismatch, reset, MFA, session revocation, rate limiting và rehash-on-login.
10. **Mở traffic:** theo canary/region, theo dõi error rate, latency, unexpected successful logins và audit.

### 11.2. Không gửi email hoặc token từ dữ liệu restore một cách tự động

Một outbox table trong backup cũ có thể chứa event “gửi reset link” chưa xử lý. Nếu worker khởi động ngay sau restore, nó có thể gửi lại email hoặc token đã hết hạn/đã bị thu hồi.

Trước khi bật worker:

- Reconcile outbox event theo operation ID và trạng thái đã gửi.
- Kiểm tra expiry/purpose/generation của token.
- Loại bỏ hoặc vô hiệu hóa các side effect không chắc chắn.
- Đảm bảo retry idempotent và không phát lại credential cũ.

### 11.3. Khôi phục pepper và backup encryption keys

Restore phải xác minh hai lớp khóa khác nhau:

- **Backup key:** cần để giải mã file backup.
- **Pepper key:** cần nếu password verification được thiết kế phụ thuộc pepper.

Không thể suy rằng giải mã được backup nghĩa là password verify sẽ chạy được. Cũng không thể bỏ qua pepper khi key service unavailable rồi thử password theo cách khác. Nếu thiếu key, dừng tại recovery gate và dùng quy trình key recovery đã được phê duyệt.

## 12. Integrity, authenticity và kiểm thử backup

Một file backup tồn tại không có nghĩa nó là bản backup tốt. Cần kiểm tra cả **tính toàn vẹn, tính xác thực, khả năng giải mã và khả năng restore**.

### 12.1. Integrity checks

- Dùng checksum/manifest để phát hiện corruption trong truyền và lưu trữ.
- Dùng AEAD authenticated encryption để phát hiện ciphertext hoặc metadata bị sửa.
- Ký manifest hoặc dùng cơ chế xác thực độc lập nếu threat model yêu cầu.
- Kiểm tra chuỗi incremental/WAL có đầy đủ và đúng thứ tự.
- Theo dõi kết quả integrity check trong catalog, không chỉ trong log rời rạc.

Checksum không phải cơ chế chống sửa có chủ đích nếu attacker có thể thay cả dữ liệu lẫn checksum. Cần **authentication/integrity key** được bảo vệ riêng theo threat model.

### 12.2. Restore drill

Thực hiện phục hồi thử nghiệm định kỳ:

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Lấy đúng restore point | Manifest/ID, thời gian và dependency khớp |
| Giải mã backup | Key access hợp lệ, authenticated decrypt thành công |
| Restore database | Schema, index, transaction consistency hợp lệ |
| Credential records | Encoded hash không bị cắt, metadata được giữ nguyên |
| Pepper access | Version cần thiết dùng được qua KMS/HSM theo quyền |
| Password verify | Test credential giả khớp/không khớp đúng |
| Revocation reconciliation | Password reset, account disable và token revoke không bị hồi sinh |
| Session state | Session cũ được xử lý theo recovery policy |
| Retention | Backup test và dữ liệu tạm được xóa theo lifecycle |
| RTO/RPO | Kết quả thực tế được đo và so với mục tiêu |

### 12.3. Không dùng password thật trong restore drill

Dùng tài khoản và password test được tạo riêng. Không yêu cầu nhân viên gửi mật khẩu production, không export credential thật để “kiểm tra login”, và không đưa encoded hash production vào một môi trường test thiếu kiểm soát.

### 12.4. Tần suất kiểm thử

Tần suất phụ thuộc mức độ quan trọng, tốc độ thay đổi hệ thống, RPO/RTO và yêu cầu quản trị. Cần kiểm tra:

- Backup job thành công và kích thước hợp lý.
- Integrity/manifest.
- Khả năng giải mã với key lifecycle hiện tại.
- Full restore và PITR.
- Quy trình đối soát credential/revocation.
- Khả năng khôi phục trong môi trường region khác.

Một báo cáo “backup job succeeded” **không thay thế restore test**.

## 13. Retention, deletion và yêu cầu xóa dữ liệu

Khi người dùng xóa account hoặc yêu cầu xóa dữ liệu, database chính có thể xử lý ngay, nhưng backup vẫn còn trong thời hạn lưu. Chính sách cần mô tả minh bạch:

- Dữ liệu trong backup có bị xóa ngay hay chờ backup hết retention?
- Có thể xóa riêng record khỏi backup bất biến hay không?
- Khi restore một backup còn dữ liệu đã xóa, hệ thống áp dụng tombstone/deletion ledger nào?
- Khi hết hạn, các bản sao, object version, WAL và archive được xử lý thế nào?
- Legal hold nào có thể làm trì hoãn xóa và ai phê duyệt?

### 13.1. Restore phải tôn trọng deletion tombstone

Nếu account đã bị xóa sau thời điểm backup, restore snapshot cũ có thể đưa account trở lại. Một **deletion ledger/tombstone** độc lập hoặc sự kiện xóa có thẩm quyền có thể được áp dụng sau restore để bảo đảm account không được phục hồi ngoài ý muốn.

Không coi việc xóa khỏi primary database là đủ khi có nhiều snapshot cũ. Cần kiểm tra các bản backup có thể được restore và bảo đảm quy trình restore sẽ **áp dụng lại các quyết định xóa hợp lệ**.

### 13.2. Không hứa xóa ngay khi storage bất biến không cho phép

Nếu immutable retention buộc object tồn tại đến ngày nhất định, không nên hứa rằng một bản backup đã biến mất ngay khi xóa account. Cần diễn đạt đúng chính sách lưu giữ và giới hạn truy cập, đồng thời thực hiện deletion ở hệ thống đang hoạt động và các bản sao không bị lock theo quy định.

### 13.3. Xóa dữ liệu tạm sau restore

Môi trường restore thường tạo thêm:

- Database tạm và volume snapshot.
- File dump đã giải mã.
- WAL staging và scratch storage.
- Local cache/index.
- Test account/credential.
- Log của recovery tooling.

Các bản plaintext tạm này cần quyền truy cập hạn chế và **thời hạn xóa ngắn, rõ ràng**. Đừng để bản restore test trở thành một backup ngoài chính sách.

## 14. Backup retention và các loại password KDF

Retention không thay đổi cách verify của từng thuật toán, nhưng ảnh hưởng **thời gian hash cũ còn được lưu** và khả năng phục hồi.

| Thuật toán | Metadata thường gặp trong backup | Rủi ro nếu backup cũ bị lộ |
| --- | --- | --- |
| **Argon2id** | PHC string, version, `m/t/p`, salt, digest | Dò offline theo cost đã lưu |
| **bcrypt** | Prefix/version, cost, salt, digest | Dò offline; lưu ý lịch sử 72-byte behavior |
| **scrypt** | `N/r/p`, salt, `dklen`, digest, scheme format | Dò offline và nguy cơ cost metadata bị lạm dụng khi restore |
| **PBKDF2-HMAC** | PRF, iterations, salt, digest length | Dò offline theo iterations/PRF lịch sử |
| **MD5/SHA-1/raw SHA-256 legacy** | Scheme marker, salt nếu có, digest | Có thể bị dò rất nhanh; cần ưu tiên đánh giá sự cố/migration |

### 14.1. Backup không nâng cấp hash

Backup là một **ảnh chụp dữ liệu tại thời điểm tạo**, không phải một lần chạy password KDF. Nếu snapshot giữ `m=32768,t=2` thì restore sẽ đưa chính record với tham số đó trở lại, trừ khi một migration/reconciliation sau restore thay đổi nó.

Không sửa trực tiếp hash trong file backup để thay tham số. Giữ nguyên integrity của backup, restore theo quy trình, rồi nâng cấp credential từ password đã xác minh hoặc yêu cầu reset.

### 14.2. Đừng giảm retention một cách phá vỡ khả năng phục hồi

Khi phát hiện hash legacy yếu, giảm retention có thể giảm số bản sao tồn tại lâu, nhưng nếu xóa điểm restore cần thiết trước khi có điểm thay thế và restore test, tổ chức có thể mất khả năng phục hồi. Cần:

1. Tạo và xác minh backup mới theo policy.
2. Kiểm tra incremental/WAL dependency.
3. Chuyển traffic hoặc vận hành theo kế hoạch.
4. Chỉ sau khi điểm mới được chấp nhận mới để lifecycle hết hạn bản cũ.
5. Xử lý credential compromise riêng nếu hash cũ đã bị truy cập.

## 15. Monitoring và audit cho retention

Theo dõi backup lifecycle bằng metric và sự kiện có **schema hữu hạn**.

### 15.1. Metrics nên có

| Metric | Ý nghĩa |
| --- | --- |
| `backup_job_success_total` / failure | Tỷ lệ backup hoàn tất |
| `backup_age_seconds` | Tuổi của điểm phục hồi mới nhất |
| `backup_size_bytes` | Dung lượng theo backup class |
| `backup_restore_test_duration_seconds` | Thời gian restore drill |
| `backup_integrity_failure_total` | Lỗi checksum/authentication/manifest |
| `backup_expired_pending_delete` | Số object đã hết hạn nhưng chưa xử lý |
| `backup_replica_lag_seconds` | Độ trễ copy sang vùng khác |
| `backup_key_unavailable_total` | Không thể truy cập key cần cho restore |
| `backup_restore_reconciliation_conflict_total` | Xung đột credential/revocation khi restore |
| `backup_legal_hold_count` | Số hold còn hiệu lực, theo loại/owner được kiểm soát |

Không dùng email, username, password hash, salt hoặc token làm metric labels. Chỉ xuất backup ID/restore point ID nếu cần trong audit log có quyền truy cập và cardinality được quản lý; metrics nên tổng hợp theo class/region/outcome.

### 15.2. Audit events

Ví dụ sự kiện giả:

```json
{
  "event": "backup.retention.expiration",
  "backup_class": "daily_snapshot",
  "outcome": "deleted",
  "policy_id": "auth-database-retention-v1",
  "region": "example-region",
  "correlation_id": "example-operation-204"
}
```

Audit cần ghi:

- Ai tạo, đọc, restore, xóa hoặc đặt hold.
- Principal/role và approval reference.
- Backup class, policy ID, thời điểm và kết quả.
- KMS unwrap/rewrap và key lifecycle event.
- Integrity/restore result.

**Không ghi nội dung backup, password hash, pepper hoặc khóa giải mã** vào audit event. Bảo vệ audit log khỏi bị sửa/xóa cùng với backup.

### 15.3. Cảnh báo nên có

- Không có backup thành công trong khoảng thời gian vượt RPO.
- Backup mới nhất quá cũ hoặc WAL gap.
- Integrity check thất bại.
- Key cần cho restore sắp bị disable/xóa.
- Backup đã hết hạn nhưng còn replica/version.
- Restore drill vượt RTO.
- Tỷ lệ record legacy hoặc credential state bất thường sau restore.
- Nhiều lần đọc backup hoặc unwrap key ngoài lịch/role đã phê duyệt.

## 16. Nếu backup chứa password hash bị lộ

Backup breach có thể làm lộ hash dù production database vẫn an toàn. Nếu backup được mã hóa tốt và attacker chỉ lấy ciphertext mà không có key, đánh giá khác với trường hợp backup đã giải mã hoặc key bị lộ.

### 16.1. Phân loại tình huống

| Tình huống | Rủi ro ban đầu |
| --- | --- |
| Chỉ lộ ciphertext, chưa có key và integrity còn tốt | Cần đánh giá key separation, KMS access và khả năng attacker lấy key |
| Lộ plaintext backup chứa Argon2id/bcrypt/scrypt/PBKDF2 hashes | Có thể dò mật khẩu ngoại tuyến |
| Lộ backup chứa MD5/SHA-1/raw SHA-256 password hashes | Nguy cơ dò nhanh hơn đáng kể |
| Lộ cả database và pepper/key material | Phạm vi ảnh hưởng tăng; đánh giá theo scheme thực tế |
| Lộ file dump restore đã giải mã | Tương đương lộ dữ liệu trong dump, kể cả PII và credential hash |
| Lộ log/request body trong backup | Có thể lộ password/token bản rõ, cần xử lý như secret compromise |

### 16.2. Các bước ứng phó

1. **Ngăn truy cập tiếp:** thu hồi quyền public/share, khóa principal hoặc đường dẫn bị lạm dụng.
2. **Bảo toàn bằng chứng:** giữ audit/access log cần thiết theo quy trình; không ghi thêm secret vào ticket.
3. **Xác định bản backup:** phạm vi, thời điểm, retention, region, object versions, ciphertext/plaintext và key access.
4. **Xác định dữ liệu:** hash scheme/cost, PII, reset/session tokens, pepper references và log payload.
5. **Đánh giá nguy cơ offline:** password KDF, số account, mật khẩu đã lộ/tái sử dụng và khả năng key bị lấy.
6. **Thu hồi/đổi credential khi cần:** reset password, revoke session/refresh token, token khôi phục, API key hoặc pepper theo kế hoạch.
7. **Kiểm soát bản sao:** hạn chế truy cập, expire/purge theo retention và legal hold; xác minh bản replica/archive.
8. **Giám sát sau sự cố:** login bất thường, credential stuffing, reset requests và truy cập backup.
9. **Thông báo và báo cáo:** theo nghĩa vụ nội bộ/pháp lý/hợp đồng nếu áp dụng.
10. **Khắc phục nguyên nhân:** policy access, KMS, lifecycle, logging, restore drill và quyền operator.

Không khẳng định xóa backup hiện tại sẽ thu hồi bản copy attacker đã lấy. Nếu password bản rõ đã lộ, **rehash cùng password không đủ**; cần đổi bí mật.

## 17. Những lỗi thường gặp trong retention và recovery

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Giữ mọi backup vô thời hạn | Tăng kho hash/PII và phạm vi sự cố | Retention có mục đích, owner và expiry |
| Xóa backup quá sớm | Không còn điểm phục hồi sạch | Gắn retention với RPO/RTO, restore test và dependency |
| Chỉ xóa primary object | Replica/version/archive vẫn còn | Lifecycle bao gồm mọi bản sao |
| Backup DB nhưng bỏ WAL hoặc metadata cần thiết | Không PITR được hoặc restore sai | Quản lý backup chain và manifest |
| Backup plaintext để tiện restore | Storage breach làm lộ hash/PII trực tiếp | Envelope encryption và key separation |
| Lưu pepper cạnh database backup | Một lần lộ có thể lấy cả DB và pepper | Quản lý pepper riêng |
| Xóa KEK khi backup còn hạn | Không thể giải mã/restore | Key retention khớp backup retention |
| Giữ key chung vô hạn | Backup hết hạn vẫn có thể được giải mã | Key separation, rotation và lifecycle |
| Coi backup immutable là đã được mã hóa | Dữ liệu vẫn có thể đọc được | Encryption và immutability là hai kiểm soát |
| Restore snapshot cũ mà không reconcile | Password cũ, token đã dùng hoặc account disabled có thể sống lại | Security ledger, version/epoch, revoke session |
| Khởi động outbox worker ngay sau restore | Gửi lại email/token cũ hoặc side effect trùng | Reconcile outbox trước khi worker hoạt động |
| Chỉ kiểm tra backup job succeeded | Không biết restore có hoạt động | Restore drills và kiểm tra end-to-end |
| Rehash hash trong file backup | Hỏng integrity, không có password gốc | Giữ backup nguyên vẹn; migrate sau verify/reset |
| Nghĩ rehash hiện tại sửa mọi backup cũ | Snapshot trước migration vẫn có hash yếu | Retention và incident response riêng |
| Không xóa restore workspace | Plaintext dump tồn tại ngoài lifecycle | Xóa staging/temp data có kiểm soát |
| Dùng legal hold không có owner/expiry review | Ngoại lệ retention vô hạn | Hold có scope, approval và review date |
| Log backup ID/secret quá chi tiết | Tạo thêm đường rò | Audit schema tối thiểu và quyền hạn chế |

## 18. Bài tập tình huống

### Tình huống A: hash đã nâng cấp nhưng backup vẫn giữ bcrypt cũ

Ứng dụng chuyển account sang Argon2id. Nhóm vận hành thấy database hiện tại không còn bcrypt nên cho rằng nguy cơ hash cũ đã biến mất, nhưng snapshot tháng trước vẫn còn.

**Phân tích:** Snapshot vẫn chứa bcrypt hash và salt/cost lịch sử. Cần inventory backup và replica, giữ trong retention đã phê duyệt, kiểm soát key/access và xử lý hết hạn đúng lifecycle. Nếu backup đã bị lộ, đánh giá reset password; rehash trong DB không sửa bản copy.

### Tình huống B: giữ backup 10 năm “để phòng”

Không có yêu cầu pháp lý hoặc recovery objective nào yêu cầu 10 năm, nhưng mọi snapshot credential đều được archive vô thời hạn.

**Phân tích:** Retention cần gắn với mục đích. Phân loại operational, DR, archive và legal hold; xác định expiry, owner và xử lý mọi replica. Không lấy khả năng storage làm lý do giữ credential data mãi mãi.

### Tình huống C: restore database sau password reset

Người dùng reset mật khẩu ngày 10. Ngày 12 hệ thống restore snapshot ngày 01, đưa hash cũ và reset token chưa dùng trở lại.

**Phân tích:** Restore phải reconcile sự kiện password change/token consume sau snapshot, tăng credential epoch hoặc áp dụng revocation ledger, invalidate session/token không chắc chắn trước khi mở traffic.

### Tình huống D: KMS key bị xóa trước backup expiry

Một job dọn khóa xóa KEK sau 90 ngày, trong khi monthly archive vẫn giữ 1 năm.

**Phân tích:** Backup còn tồn tại nhưng không thể giải mã. Key lifecycle phải bao phủ mọi backup cần restore; nếu rewrap/rotation, kiểm tra bản copy và metadata trước khi hủy key cũ.

### Tình huống E: immutable backup chứa account đã bị xóa

Người dùng xóa account; database chính đã xóa nhưng WORM backup còn 30 ngày.

**Phân tích:** Không hứa rằng backup đã bị xóa ngay nếu retention lock không cho phép. Hạn chế truy cập, thực hiện deletion ở primary, áp dụng tombstone sau restore và để lifecycle hết hạn object/copy đúng policy.

### Tình huống F: backup job xanh nhưng restore thất bại

Dashboard báo backup thành công hằng đêm, nhưng lần diễn tập restore không có pepper key tương ứng.

**Phân tích:** Backup job success không chứng minh phục hồi xác thực được. Kiểm tra key lifecycle, pepper recovery và quyền KMS trong restore drill; không bỏ pepper để cho login tiếp tục.

### Tình huống G: backup chỉ được xóa ở một region

Một object hết hạn đã bị xóa ở bucket chính nhưng cross-region replica và object version vẫn tồn tại.

**Phân tích:** Retention phải bao phủ version, replica, archive và dependency. Xác minh deletion status ở mọi location; không đánh dấu hoàn tất chỉ từ một bucket.

### Tình huống H: restore phát lại email reset

Outbox snapshot có event chưa gửi. Sau restore, worker chạy và gửi link reset cũ dù token đã bị consume sau snapshot.

**Phân tích:** Tạm dừng side-effect workers, reconcile operation ID/token state và chỉ bật lại sau khi loại event hết hạn/đã xử lý. Đảm bảo idempotency không phát lại credential cũ.

### Tình huống I: file dump plaintext trong thư mục tạm

Backup mã hóa an toàn, nhưng operator giải mã ra file SQL trong thư mục chung để kiểm tra rồi quên xóa.

**Phân tích:** Plaintext restore workspace là một bản sao nhạy cảm mới. Dùng môi trường cô lập, quyền hạn chế, mã hóa volume, thời hạn ngắn và xác minh xóa sau restore.

### Tình huống J: backup chứa hash MD5 bị lộ

Một archive cũ bị truy cập trái phép. Database hiện tại đã dùng Argon2id, nhưng archive chứa password MD5 của một số account.

**Phân tích:** Bản hash MD5 vẫn có thể bị dò nhanh. Xác định account/credential bị ảnh hưởng, yêu cầu reset/đổi password theo risk assessment, thu hồi session và xử lý archive/replica; không cho rằng Argon2id hiện tại bảo vệ bản copy cũ.

## 19. Ma trận kiểm thử retention và recovery

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Backup tạo mới | Manifest, timestamp, policy ID và encryption metadata đầy đủ |
| Backup bị sửa/corrupt | Integrity/authentication check thất bại, không restore mù quáng |
| Backup hết hạn | Lifecycle xử lý primary, replica, version và archive theo policy |
| WAL chain thiếu đoạn | Restore bị chặn hoặc chọn restore point hợp lệ khác |
| KMS key unavailable | Recovery dừng an toàn, cảnh báo; không dùng key khác tùy tiện |
| Pepper key unavailable | Không bỏ pepper; chuyển qua quy trình key recovery |
| Restore snapshot cũ | Password change/revoke/token consume sau snapshot được reconcile |
| Account đã disable/xóa | Không tự active lại khi mở traffic |
| Reset token đã dùng | Không xuất hiện như token chưa dùng |
| Session cũ | Bị revoke hoặc buộc reauthenticate theo policy |
| Outbox event cũ | Không gửi lại reset/activation message đã xử lý |
| Credential PHC string | Không bị cắt, format/cost allowlist hợp lệ |
| Legacy hash trong backup | Không tự sửa; retention và incident policy áp dụng |
| Restore workspace | File plaintext tạm được bảo vệ và xóa theo thời hạn |
| Legal hold | Chỉ giữ đúng scope, owner và thời hạn review |
| Key rotation | Backup còn hạn vẫn giải mã được bằng key path được duyệt |
| Crypto-erasure | Xác nhận không còn wrapped key/replica/escrow ngoài phạm vi |
| Restore drill | Đo được RPO/RTO và hoàn tất auth smoke tests |
| Backup breach drill | Quy trình phân loại ciphertext/plaintext và credential response hoạt động |

### 19.1. Pseudocode kiểm tra recovery gate

```text
GIVEN snapshot S được restore vào môi trường cô lập
AND S chứa credential_version = 4
AND security ledger ghi nhận password reset đã commit version = 5
WHEN recovery reconciliation chạy
THEN credential không được lùi về version 4
AND reset token đã consume không được dùng lại
AND session thuộc epoch cũ bị revoke hoặc yêu cầu xác thực lại
AND traffic chỉ được mở sau khi kiểm tra account/MFA/credential đạt
```

### 19.2. Pseudocode kiểm tra retention

```text
GIVEN backup B hết hạn theo policy P
AND B có primary object, replica, object versions và WAL dependency
WHEN lifecycle expiration xử lý
THEN chỉ xóa khi dependency graph cho phép
AND tất cả bản sao thuộc scope được xử lý hoặc ghi nhận trạng thái hold
AND key chỉ bị hủy khi không còn backup cần giải mã
AND audit lưu kết quả mà không chứa backup contents/secrets
```

## 20. Checklist triển khai Retention backup

- [ ] Inventory mọi nguồn backup: credential DB, account metadata, WAL/binlog, snapshots, logs, exports, replica và archive.
- [ ] Xác định backup có chứa password hash, salt, token digest, session metadata, PII hoặc legacy scheme nào.
- [ ] Không lưu mật khẩu bản rõ vào backup; không tạo export plaintext để thuận tiện phục hồi.
- [ ] Định nghĩa **RPO/RTO** và tần suất backup phù hợp với khả năng phục hồi thật.
- [ ] Có retention theo backup class, purpose, owner, expiry, policy ID và legal/security hold.
- [ ] Thời hạn của full/incremental/WAL/PITR được thiết kế nhất quán theo dependency.
- [ ] Mã hóa backup trước storage và trên đường truyền; dùng envelope encryption/AEAD khi phù hợp.
- [ ] Tách quyền đọc backup, giải mã backup và quản trị retention; audit các thao tác nhạy cảm.
- [ ] Quản lý backup DEK/KEK riêng với **password pepper** và TLS keys.
- [ ] Không xóa KMS/pepper key khi backup hoặc credential còn cần key đó để phục hồi/verify.
- [ ] Có kế hoạch rotation/rewrap và kiểm thử các bản backup cũ sau khi thay key.
- [ ] Retention expiration bao gồm primary, replica, object version, archive, WAL và export.
- [ ] Immutable/WORM có thời hạn, scope và owner; không nhầm immutability với encryption.
- [ ] Legal/security hold có approval, phạm vi, lịch review và điều kiện release.
- [ ] Không sửa encoded hash/cost trong file backup; rehash chỉ từ password đã verify hoặc qua reset.
- [ ] Có quy trình restore cô lập, integrity verification, WAL replay và security reconciliation.
- [ ] Restore không hồi sinh password cũ, account đã disable, reset/invitation token đã consume hoặc session đã revoke.
- [ ] Có credential version/epoch hoặc security ledger độc lập để phát hiện trạng thái bị rollback.
- [ ] Tạm dừng outbox/notification workers cho tới khi reconciliation hoàn tất.
- [ ] Có restore drill định kỳ, đo RPO/RTO, kiểm tra pepper/KMS và auth smoke tests bằng account giả.
- [ ] Xóa restore workspace, dump plaintext, staging và cache theo lifecycle ngắn, được xác minh.
- [ ] Metrics/audit không chứa password, hash, salt, pepper, token hoặc nội dung backup.
- [ ] Có incident response khi backup ciphertext, plaintext hash hoặc request-body secret bị lộ.
- [ ] Nếu backup lộ password bản rõ, yêu cầu đổi bí mật; rehash cùng password không đủ.

**Kết luận:** **Retention backup** trong hệ thống password hashing phải cân bằng khả năng phục hồi với thời gian tồn tại của dữ liệu xác thực nhạy cảm. Một backup an toàn cần **thời hạn rõ ràng, mã hóa và quản lý khóa đúng, kiểm soát mọi bản sao, kiểm tra integrity và restore định kỳ**. Đặc biệt, restore snapshot cũ phải đối soát password change, token consume, account disable và session revocation để không hồi sinh credential đã thu hồi. Khi kết hợp retention có mục đích với **Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, pepper/key lifecycle và recovery gate**, tổ chức vừa có thể khôi phục dịch vụ vừa duy trì tính đúng đắn và an toàn của luồng xác thực.
