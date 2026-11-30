# Backup hash: sao lưu password hash và khôi phục credential an toàn

Một hệ thống xác thực cần giữ lại **password hash cùng metadata cần thiết** để xác minh người dùng sau khi họ đăng nhập lại. Khi database hỏng, bị xóa nhầm hoặc phải chuyển vùng, bản backup có thể là cách duy nhất để phục hồi những bản ghi ấy. Nhưng backup credential cũng tạo ra một bản sao dữ liệu có thể bị đánh cắp để **dò đoán mật khẩu ngoại tuyến**, hoặc được khôi phục sai thời điểm khiến trạng thái xác thực không còn đúng.

Trong bài này, **backup hash** có nghĩa là **sao lưu các bản ghi password hash và dữ liệu liên quan để phục hồi dịch vụ xác thực**. Cần phân biệt rõ:

- **Password hash:** kết quả của password KDF như Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC, được dùng để xác minh mật khẩu.
- **Backup checksum/hash:** dấu kiểm tra toàn vẹn của file backup, thường dùng để phát hiện file bị hỏng hoặc thay đổi.
- **Backup encryption:** mã hóa file backup để người không có quyền khóa không đọc được nội dung.

Ba thứ này có vai trò khác nhau. **Checksum không mã hóa backup; mã hóa backup không thay thế password KDF; password hash không chứng minh file backup nguyên vẹn.**

Bài thuộc chương **Backup và khôi phục** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu chung của module là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, sử dụng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Bài tập trung vào **cách chuẩn bị, bảo vệ, kiểm tra và khôi phục backup chứa password hash** trong một vòng đời vận hành thực tế.

**Nguyên tắc cốt lõi:** backup phải giữ đủ dữ liệu để verifier có thể dùng đúng thuật toán, salt, cost và encoding policy đã tạo hash; đồng thời artifact phải được mã hóa, phân quyền, kiểm tra toàn vẹn, lưu theo retention và thử khôi phục định kỳ. **Không sao lưu plaintext password, không chia sẻ backup hash như dữ liệu debug thông thường và không mở đăng nhập ngay sau khi restore nếu chưa kiểm tra trạng thái credential.**

## 1. Password hash nào cần được sao lưu?

Password hash là một bản ghi xác minh, không chỉ là một chuỗi digest rời rạc. Một verifier có thể cần:

- **Tên thuật toán và phiên bản định dạng:** ví dụ Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC.
- **Salt:** giá trị ngẫu nhiên riêng cho lần tạo hash, thường được lưu cùng hash.
- **Tham số KDF:** memory/time/parallelism, bcrypt cost, scrypt `N/r/p`, hoặc PBKDF2 PRF/iterations/derived-key length.
- **Digest:** đầu ra KDF được lưu.
- **Encoding/normalization policy:** quy tắc chuyển password Unicode thành byte, nếu hệ thống version hóa chính sách này.
- **Thông tin phiên bản khóa pepper:** chỉ là định danh/version cần thiết cho verifier, không phải raw pepper.
- **Credential version và trạng thái liên quan:** dùng để đồng bộ thay đổi, phát hiện record cũ và điều phối khôi phục.

Ví dụ record khái niệm:

~~~json
{
  "account_id": "demo-104",
  "encoded_password_hash": "$argon2id$v=19$m=65536,t=3,p=1$...",
  "encoding_policy_id": "utf8_nfc_v1",
  "hash_policy_version": 4,
  "credential_version": 27,
  "pepper_key_version": "pepper-v3"
}
~~~

Đây là dữ liệu minh họa, không phải credential thật hay một chuỗi Argon2id hoàn chỉnh. Với PHC string, thuật toán, một số tham số, salt và digest thường nằm trong encoded hash; metadata bổ sung như encoding policy hoặc credential version có thể nằm ở các cột riêng.

### Vì sao không thể chỉ backup digest?

Nếu chỉ sao lưu `digest` mà không có salt/thuật toán/tham số, hệ thống có thể không biết cách xác minh về sau. Ví dụ:

| Bản ghi | Thông tin bị thiếu | Hậu quả |
|---|---|---|
| Chỉ có digest hex | Không biết KDF/format | Không chọn được verifier đúng |
| Có digest + thuật toán, thiếu salt | Không tái tạo được phép tính cũ | Credential không thể verify bình thường |
| Có salt nhưng thiếu cost | Không biết tham số đã dùng | Có thể verify sai hoặc dùng cost không tương thích |
| Có hash nhưng thiếu encoding policy | Unicode/byte input có thể khác lúc tạo | Người dùng hợp lệ bị từ chối sau restore |
| Có hash và cost nhưng thiếu pepper version | Không biết key/protocol nào cần dùng | Không thể verify record có pepper |

**Không được “điền” tham số còn thiếu bằng policy hiện hành rồi giả định hash cũ tương thích.** Một thay đổi cost không thể sửa bằng cách sửa metadata trong record; digest cũ được tính theo tham số cũ.

## 2. Phân biệt password hash, checksum backup và mã hóa backup

| Cơ chế | Mục đích | Có thể đọc lại dữ liệu gốc? | Khi nào dùng? |
|---|---|---|---|
| **Password KDF** | Xác minh mật khẩu, tăng chi phí đoán ngoại tuyến | Không giải mã ngược password | Lưu credential |
| **Checksum/hash file** | Phát hiện lỗi hoặc thay đổi file | Không khôi phục file từ digest | Kiểm tra truyền/lưu trữ |
| **MAC/chữ ký số** | Xác thực nguồn gốc/toàn vẹn theo khóa hoặc danh tính ký | Không mã hóa nội dung | Xác minh manifest/artifact |
| **Mã hóa backup** | Giữ bí mật nội dung backup | Có thể giải mã khi có khóa hợp lệ | Bảo vệ artifact khi lưu/truyền |
| **Nén** | Giảm kích thước | Không bảo mật | Tối ưu lưu trữ/truyền |
| **Base64** | Biểu diễn byte thành text | Có thể decode dễ dàng | Tương thích định dạng, không phải bảo mật |

Ví dụ: tính SHA-256 của file backup giúp phát hiện một số lỗi truyền nếu giá trị tham chiếu được tin cậy. Nhưng nếu kẻ tấn công có thể thay **cả file lẫn checksum**, checksum không chứng minh nguồn gốc. Dùng chữ ký hoặc MAC với khóa được bảo vệ, hay dịch vụ lưu trữ có integrity guarantee được kiểm chứng.

**Không dùng SHA-256 của backup thay cho mã hóa backup.** Nếu file dump chứa password hash, checksum công khai không ngăn ai đọc hash và thử mật khẩu offline.

## 3. Phạm vi backup: cần lấy gì và loại trừ gì?

Một backup tốt phải đủ để khôi phục dữ liệu cần thiết, nhưng không gom thêm secret không liên quan.

| Thành phần | Cách xử lý thường gặp | Lý do |
|---|---|---|
| Password hash + salt + KDF metadata | Backup như dữ liệu credential nhạy cảm | Cần để verify sau restore |
| Credential version/hash policy version | Backup đồng bộ với credential | Phát hiện version và tương thích |
| Encoding policy ID | Backup cùng credential | Giữ đúng cách chuẩn bị byte |
| Pepper raw value | **Không đặt trong backup DB** | Đây là bí mật server, tách khỏi hash store |
| Pepper key version/reference | Lưu identifier nếu cần | Định tuyến verifier tới key đúng |
| Backup encryption key/DEK raw | Không ghi cạnh artifact | Nếu cùng lộ thì mã hóa mất tác dụng |
| Reset token raw | Không backup như plaintext secret | Có thể lưu digest/trạng thái challenge theo thiết kế |
| Session/refresh token | Đánh giá riêng; thường có chiến lược phục hồi/revocation riêng | Restore token cũ có thể hồi sinh quyền |
| MFA seed/recovery code | Nếu cần DR, bảo vệ như secret riêng | Không cùng mức phân loại với salt |
| Application logs/traces | Không gom toàn bộ vào backup credential | Có thể chứa plaintext/token nếu logging sai |
| Temporary dump/export | Chỉ tạo khi cần, bảo vệ và xóa theo policy | Tránh thêm bản sao ngoài kiểm soát |

**Backup không phải lý do để lưu thêm plaintext password.** Ứng dụng không được giữ password để “phòng khi cần khôi phục”; password KDF được thiết kế để verifier không cần lưu lại plaintext.

### Tối thiểu hóa phạm vi

- Chỉ đưa các bảng/collection cần phục hồi vào artifact phù hợp.
- Không xuất nguyên request, debug state hoặc environment secrets cùng dump credential.
- Tách backup database khỏi backup cấu hình/khóa ứng dụng.
- Xác định các bảng có liên hệ với credential: account state, MFA enrollment, reset challenge, session/revocation, policy metadata.
- Kiểm tra các log giao dịch/WAL/binlog vì chúng có thể chứa giá trị cũ và mới của credential.

Tách artifact không có nghĩa là restore từng bảng tùy tiện. **Dữ liệu phải được chụp tại một điểm nhất quán**, hoặc có cơ chế replay/reconciliation bảo đảm trạng thái.

## 4. Các loại backup và rủi ro với password hash

| Loại | Nội dung | Lợi ích | Điểm cần kiểm soát |
|---|---|---|---|
| **Full logical backup** | Export bảng/record theo schema | Dễ kiểm tra và di chuyển | File có thể đọc được trực tiếp sau giải mã |
| **Full physical snapshot** | Page/file của database hoặc volume | Phục hồi nhanh theo cơ chế nhà cung cấp | Cần tương thích phiên bản, encryption và consistency |
| **Incremental backup** | Chỉ thay đổi kể từ mốc backup | Tiết kiệm dung lượng/thời gian | Cần đầy đủ chuỗi base + incremental |
| **Differential backup** | Thay đổi từ full backup gần nhất | Restore thường ít bước hơn incremental chain dài | Kích thước tăng theo thời gian |
| **WAL/binlog/PITR** | Log thay đổi để phục hồi đến mốc | Khôi phục gần thời điểm sự cố | Log cũng chứa cập nhật password hash/token |
| **Replica** | Bản sao dữ liệu đang hoạt động | Tăng khả năng đọc/failover | Lỗi xóa/sửa có thể lan truyền; có lag |
| **Export phục vụ hỗ trợ** | CSV/SQL/JSON theo nhu cầu | Tiện debug/migration | Dễ bị chia sẻ ngoài quy trình backup chính thức |

**Replica không thay thế backup độc lập.** Một câu lệnh xóa sai, ransomware hoặc update phá hỏng dữ liệu có thể được replicate. Backup cần có khả năng phục hồi về thời điểm trước lỗi và có failure domain/quyền khác với production.

### Full, incremental và PITR phải ghép đúng

Một restore incremental cần đúng base backup và toàn bộ các phần tăng dần tiếp theo. Một restore PITR cần log liên tục tới vị trí/thời gian được chọn. Thiếu một segment có thể làm dữ liệu credential không khôi phục được hoặc khôi phục tới mốc sớm hơn dự kiến.

Không chọn mốc PITR chỉ theo thời gian gần nhất nếu mốc đó nằm **sau một thay đổi xấu** như xóa account, ghi hash lỗi hoặc sự cố bảo mật. Cần xác định thời điểm cuối cùng có trạng thái được tin cậy.

## 5. Snapshot nhất quán giữa hash và metadata

Giả sử credential được lưu ở nhiều bảng:

~~~text
account_credentials:
  password_hash
  encoding_policy_id
  credential_version

account_security_state:
  reset_required
  account_disabled
  security_epoch

password_reset_challenges:
  token_digest
  expires_at
  consumed_at
~~~

Nếu export từng bảng vào các thời điểm khác nhau, restore có thể tạo trạng thái mâu thuẫn:

- Password hash mới nhưng credential version cũ.
- Token đã tiêu thụ nhưng bản backup challenge vẫn ghi chưa dùng.
- Cờ force reset đã bật nhưng snapshot state cũ ghi false.
- Hash được tạo theo encoding policy mới nhưng metadata lại là policy cũ.

Vì thế phải sử dụng **consistent snapshot** hoặc cơ chế transaction/log backup đảm bảo tất cả record có liên hệ được phục hồi về cùng một điểm nhất quán.

### Một transaction thay đổi credential

~~~text
Verify current password / authorize reset
    |
    v
Generate new KDF hash (fresh salt)
    |
    v
Atomic database transaction:
  - replace encoded password hash
  - increment credential_version
  - update password_changed_at
  - update reset/security state
  - append durable event/outbox
    |
    v
Commit
~~~

**Chỉ backup hash mà bỏ metadata/version** có thể làm mất ngữ nghĩa của transaction. Ngược lại, chỉ backup security state mà không có hash tương ứng cũng không đủ để khôi phục đăng nhập.

## 6. Password KDF và metadata phải sống cùng backup

### Argon2id

Một encoded hash dạng PHC có thể chứa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Thông tin ví dụ gồm thuật toán, version, memory cost, time cost, parallelism, salt và digest. Tham số chỉ là minh họa, không phải cấu hình production mặc định. Khi backup, giữ nguyên chuỗi/record; **không sửa cost để “nâng cấp” backup**.

### bcrypt

Chuỗi bcrypt thường chứa prefix/version, cost, salt và digest. Nhiều implementation truyền thống chỉ sử dụng **72 byte đầu** của password. Nếu khôi phục hash cũ, phải dùng verifier tương thích với hành vi tạo hash lúc đầu; không tự thay quy tắc byte ở bước restore.

### scrypt

Record tự quản lý có thể cần `N`, `r`, `p`, `dkLen`, salt và digest. Nếu thiếu tham số, verifier không biết cách tái tạo phép tính cũ. Tham số cần được validate trước khi chạy để tránh record bị sửa ép node cấp phát RAM quá lớn.

### PBKDF2-HMAC

Record cần PRF (ví dụ HMAC-SHA-256), số iterations, salt và độ dài đầu ra. Không verify record cũ bằng iterations mới chỉ vì policy hiện hành đã tăng.

### Bảng kiểm tra tương thích

| Trường | Backup cần bảo toàn | Khi restore |
|---|---|---|
| Algorithm | Tên/định dạng chính xác | Chọn verifier được allowlist |
| Version | Version format/KDF | Hỗ trợ phiên bản cũ theo kế hoạch |
| Salt | Byte đầy đủ, không bị cắt | Dùng đúng salt cũ khi verify |
| Cost/parameters | Tất cả trường của KDF | Dùng tham số stored, validate bounds |
| Digest | Byte đầy đủ, không bị đổi encoding | So sánh qua API verify/timing-safe |
| Encoding policy | ID và version | Chuẩn bị candidate đúng policy |
| Pepper version | Identifier cần thiết | Dùng key version còn được phép |
| Credential version | Số version đã commit | Đối soát freshness sau restore |

**Salt công khai không cần mã hóa riêng như khóa**, nhưng khi nằm trong credential database backup, nó vẫn thuộc artifact nhạy cảm cần kiểm soát. Không dùng salt thay cho pepper hoặc backup encryption key.

## 7. Backup encryption và quản lý khóa

Một file SQL dump sau khi tạo thường chứa dữ liệu đã được database giải mã. Encryption-at-rest của ổ đĩa nguồn **không tự động mã hóa file export** nếu công cụ dump ghi ra một file plaintext.

### Mô hình envelope encryption

~~~mermaid
flowchart TD
    A["Database snapshot / dump"] --> B["Backup job"]
    B --> C["Generate or obtain DEK"]
    C --> D["Authenticated encryption"]
    D --> E["Encrypted backup object"]
    C --> F["Wrap DEK with KMS/KEK"]
    F --> G["Store wrapped DEK + key version"]
    E --> H["Private versioned backup storage"]
    G --> H
    H --> I["Approved restore identity"]
    I --> J["KMS decrypt authorization"]
    J --> K["Restore in isolated environment"]
~~~

Trong mô hình này, **DEK** bảo vệ dữ liệu backup; **KEK/KMS key** bảo vệ DEK. Tên gọi và chi tiết có thể khác tùy nền tảng, nhưng ranh giới quan trọng là **raw key không nằm cạnh artifact và quyền decrypt được quản lý riêng**.

### Kiểm soát tối thiểu

- Mã hóa backup **at rest** và **in transit**.
- Dùng cơ chế authenticated encryption hoặc dịch vụ backup có integrity guarantee được kiểm chứng.
- Tách quyền đọc object, decrypt key, quản trị retention và restore.
- Version hóa key và giữ đủ khả năng khôi phục trong thời gian backup còn được retention.
- Audit thao tác đọc/tải/decrypt/restore, không log nội dung credential.
- Hạn chế public URL, link chia sẻ không thời hạn và cross-account grants.
- Có quy trình thu hồi key khi bị lộ và xử lý backup không còn decrypt được.

**Không đặt raw DEK, KEK hoặc pepper trong cùng thư mục/bucket với backup password hash.** Nếu người đọc lấy được cả file và key, mã hóa không còn là rào cản.

### Backup encryption không thay thế password KDF

Nếu đối thủ chỉ lấy được ciphertext backup và không có key, encryption bảo vệ nội dung. Nếu key bị lộ hoặc backup bị giải mã nhầm rồi chia sẻ, đối thủ có thể có hash. Lúc ấy **Argon2id/bcrypt/scrypt/PBKDF2 với salt và work factor đúng** là lớp phòng thủ tiếp theo.

## 8. Phân quyền và separation of duties

Không phải ai vận hành backup cũng cần đọc được password hash hoặc giải mã mọi bản sao.

| Vai trò | Quyền hợp lý theo nhu cầu | Không mặc nhiên có |
|---|---|---|
| Backup service account | Đọc nguồn được chỉ định, ghi artifact vào kho backup | Tải/giải mã mọi backup lịch sử |
| Storage administrator | Quản lý lifecycle/object storage theo policy | Quyền dùng KMS decrypt |
| Restore operator | Yêu cầu restore vào môi trường được duyệt | Tự mở auth production hoặc xuất dump |
| KMS/key administrator | Quản lý key policy/version | Đọc dữ liệu credential tùy ý |
| Application runtime | Verify credential theo quyền runtime | List/download backup |
| Security auditor | Xem audit, policy, kết quả diễn tập | Xem plaintext hoặc hash thật không cần thiết |

Trong cloud, phải kiểm tra **quyền hiệu lực**, bao gồm role assumption, service account, resource policy, inherited permission, cross-account access và quyền tạo presigned URL. Việc giao diện không hiển thị nút download không có nghĩa API/IAM không cho tải.

### Phê duyệt hai người

Đối với thao tác nhạy cảm như restore credential vào production, giải mã bản backup cũ hoặc export ra ngoài miền tin cậy, có thể yêu cầu **dual control**: một người yêu cầu, một người phê duyệt. Cơ chế này giảm rủi ro thao tác đơn lẻ và hỗ trợ audit; nó không thay thế least privilege hay kỹ thuật integrity.

## 9. Immutability, offsite và chống ransomware

Backup password hash phải chống cả **đọc trái phép** lẫn **xóa/sửa trái phép**.

- **Encryption + IAM** bảo vệ bí mật nội dung.
- **Immutable/WORM retention** hạn chế sửa/xóa trong thời hạn.
- **Versioning** giúp quay lại bản trước khi có thao tác phá hoại.
- **Offsite/khác failure domain** giúp phục hồi khi vùng production bị ảnh hưởng.
- **Offline hoặc tài khoản tách biệt** giảm nguy cơ ransomware chiếm luôn quyền backup.
- **Restore drill** chứng minh dữ liệu và khóa thực sự dùng được.

Replica đồng bộ không thay thế bản backup bất biến: lỗi xóa credential có thể lan sang replica. Một object được đặt retention lock nhưng **key giải mã bị hủy** vẫn có thể không phục hồi được. Do đó cần bảo vệ cả object lifecycle và key lifecycle.

### 3-2-1 là điểm bắt đầu

Quy tắc thường được gọi là **3 bản sao, 2 loại phương tiện, 1 bản offsite** giúp suy nghĩ về failure domain. Nhưng nếu cả ba bản sao cùng dùng một tài khoản admin, cùng key và không restore test, con số 3 không bảo đảm an toàn. Điều quan trọng là **tách quyền, tách vùng lỗi và kiểm chứng khả năng phục hồi**.

## 10. Retention và backup lịch sử

Hash cũ không biến mất khỏi mọi backup ngay khi người dùng đổi password:

~~~text
T0: Backup B1 lưu hash(P_old, salt_1, cost_1).
T1: Người dùng đổi password thành P_new.
T2: Database live lưu hash(P_new, salt_2, cost_2).
T3: Backup B2 lưu hash(P_new, salt_2, cost_2).

B1 vẫn có thể tồn tại trong retention và chứa hash(P_old).
~~~

Nếu B1 đã bị sao chép trước T1, đổi mật khẩu trong database live **không xóa bản sao của hash cũ**. Nếu P_old bị crack hoặc được dùng lại ở nơi khác, nguy cơ vẫn còn.

### Retention phải có mục đích

| Nhóm backup | Mục đích | Cần xác định |
|---|---|---|
| Ngắn hạn | Khôi phục lỗi vận hành gần đây | Số ngày, tần suất, chi phí |
| PITR/WAL | Khôi phục tới mốc trước sự cố | Thời gian giữ log liên tục |
| Dài hạn/tuân thủ | Yêu cầu pháp lý/nghiệp vụ có căn cứ | Thời hạn, quyền truy cập, xóa |
| Bản immutable/offsite | Chống ransomware/sự cố vùng | Lock period, key recovery, người phê duyệt |
| Export hỗ trợ | Điều tra/migration đặc biệt | TTL ngắn, nơi lưu, người nhận và xóa |

Không giữ credential backup vô thời hạn chỉ vì dung lượng rẻ. Cũng không xóa backup lịch sử trước khi biết nó còn là thành phần duy nhất của chuỗi PITR hoặc nghĩa vụ retention. Lịch xóa phải được phối hợp với database log, object version, backup catalog và key lifecycle.

### Yêu cầu xóa tài khoản

Khi người dùng xóa account, backup cũ có thể vẫn giữ record theo retention được phép. Cần cơ chế **tombstone/deletion event hoặc reconciliation sau restore** để account đã xóa không tự hoạt động lại. Không tuyên bố “mọi bản sao đã xóa ngay” nếu còn snapshot/backup được giữ hợp lệ; đồng thời phải có lịch hết hạn rõ ràng.

## 11. Quy trình tạo backup hash

Một pipeline thực tế có thể gồm:

1. **Xác định nguồn có thẩm quyền:** database primary hoặc cơ chế snapshot được hỗ trợ.
2. **Chốt mốc nhất quán:** transaction snapshot, LSN/SCN hoặc checkpoint phù hợp database.
3. **Xác định phạm vi:** credential hash và metadata, security state cần phục hồi; loại trừ plaintext và secret không liên quan.
4. **Tạo artifact:** logical/physical/incremental/PITR theo RPO/RTO.
5. **Mã hóa:** bảo vệ file trước khi rời miền tin cậy của database.
6. **Tạo manifest:** backup ID, thời gian, schema, log position, key version, retention, checksum/signature reference.
7. **Ghi vào kho riêng:** private storage, IAM tối thiểu, immutable/versioning theo policy.
8. **Kiểm tra tự động:** kích thước, integrity, trạng thái encryption, catalog và thông báo lỗi.
9. **Kiểm kê bản sao:** export tạm, cache, local temp, artifact mirror và bản offsite.
10. **Đặt lịch restore drill:** xác minh không chỉ file tồn tại mà còn giải mã, restore và verify credential được.

### Sơ đồ pipeline

~~~mermaid
flowchart TD
    A["Credential DB / transaction source"] --> B["Consistent snapshot point"]
    B --> C["Export selected credential data + metadata"]
    C --> D["Encrypt with approved backup key"]
    D --> E["Compute integrity manifest / signature"]
    E --> F["Private versioned storage"]
    F --> G["Immutable/offsite copy"]
    F --> H["Automated validation"]
    H --> I["Catalog + alert + restore drill schedule"]
~~~

Không nên tạo một file SQL plaintext trong thư mục tạm rồi để job khác “mã hóa sau” mà không có bảo vệ filesystem. Nếu công cụ bắt buộc tạo file trung gian, cần phân quyền chặt, mã hóa volume, thời gian tồn tại ngắn, dọn file khi lỗi và không để core/heap dump chứa dữ liệu không cần thiết.

## 12. Manifest và checksum của backup

Manifest nên giúp xác định artifact nào được tạo, từ nguồn nào, tại thời điểm nào và cần thành phần nào để phục hồi.

~~~yaml
backup_id: auth-credential-backup-demo-001
created_at: "2026-11-29T08:00:00Z"
source: credential-primary
backup_type: full
schema_version: 12
snapshot_position: "<database-native-log-position>"
encrypted: true
encryption_key_version: "backup-kek-v4"
integrity_algorithm: "sha256"
integrity_value: "<digest-of-encrypted-artifact>"
signature_key_id: "backup-signing-key-v2"
contains_password_hashes: true
contains_plaintext_passwords: false
retention_policy: "credential-backup-standard"
~~~

Đây là ví dụ minh họa. Manifest không nên chứa password hash, pepper, DEK raw hoặc token reset. Trường `integrity_value` là checksum ví dụ; để chống kẻ tấn công thay cả artifact và manifest, cần **chữ ký/MAC được bảo vệ bằng khóa độc lập** hoặc dịch vụ storage có integrity guarantee phù hợp.

### Tại sao hash của backup không phải password hash?

Checksum của backup thường tính trên **toàn bộ byte file**, không dùng salt/cost của password KDF. Nó phục vụ kiểm tra artifact. Không dùng checksum file làm credential verifier, và không dùng password KDF để thay thế cơ chế integrity của backup.

## 13. Quy trình restore: xác minh trước, mở auth sau

Restore backup chứa credential phải diễn ra qua một vùng cách ly hoặc quy trình kiểm soát tương đương.

### Giai đoạn 1 — Chọn và xác minh artifact

- Chọn backup theo catalog và mốc phục hồi được phê duyệt.
- Kiểm tra chữ ký/manifest/integrity trước khi giải mã.
- Xác minh nguồn, schema, key version, chuỗi incremental/WAL/PITR đầy đủ.
- Kiểm tra ai yêu cầu, ai phê duyệt, môi trường đích và phạm vi dữ liệu.

### Giai đoạn 2 — Giải mã và phục hồi cô lập

- Dùng restore identity được cấp quyền tạm thời.
- Giải mã bằng KMS/key version phù hợp; không export raw key ra file.
- Restore vào môi trường không nhận traffic login production.
- Chạy schema validation và kiểm tra dữ liệu credential có cấu trúc hợp lệ.

### Giai đoạn 3 — Kiểm tra password hash

- Xác định thuật toán/format có trong backup.
- Kiểm tra metadata, salt/digest length và cost bounds.
- Xác nhận verifier phiên bản đang triển khai có thể đọc những format đó.
- Test verify với **tài khoản tổng hợp**, không cần thu plaintext của người dùng.
- Không sửa tham số trong encoded hash và không tạo hash mới từ digest cũ.

### Giai đoạn 4 — Đối soát trạng thái bảo mật

- Xem xét credential version, password reset, MFA, session revocation, account disable/delete và recovery state.
- Áp dụng sự kiện đã commit sau mốc snapshot từ nguồn có thẩm quyền hoặc quy trình replay được kiểm chứng.
- Nếu không chứng minh được trạng thái hiện hành, giữ restricted mode hoặc yêu cầu recovery/reset theo policy.
- Không kích hoạt reset token, recovery code hay session cũ chỉ vì chúng còn trong snapshot.

### Giai đoạn 5 — Mở dịch vụ và giám sát

Chỉ mở traffic xác thực sau khi có bằng chứng restore/integrity/security gates đạt. Theo dõi login failure, KDF latency, MFA/recovery, KMS, replica lag và các lỗi credential. Không log raw password/hash/token trong quá trình kiểm tra.

~~~mermaid
flowchart TD
    A["Chọn backup đã phê duyệt"] --> B["Verify manifest / signature / integrity"]
    B --> C{"Artifact hợp lệ?"}
    C -->|Không| X["Dừng restore, điều tra"]
    C -->|Có| D["Decrypt bằng quyền KMS tạm thời"]
    D --> E["Restore vào môi trường cách ly"]
    E --> F["Kiểm tra schema + KDF formats/cost bounds"]
    F --> G["Reconcile security state mới nhất"]
    G --> H{"Tất cả security gates đạt?"}
    H -->|Không| I["Restricted mode / recovery / reset"]
    H -->|Có| J["Mở auth có kiểm soát"]
    J --> K["Monitor và audit sau restore"]
~~~

**Database lên trạng thái healthy không đồng nghĩa authentication đã sẵn sàng.** Hash có thể verify đúng nhưng thuộc một mật khẩu đã bị thu hồi sau mốc backup; điều đó phải được xử lý trước khi cấp quyền.

## 14. Credential freshness sau restore

Một backup có thể **nguyên vẹn nhưng cũ**. Ví dụ:

~~~text
T0: Backup lưu password_hash(P_old), credential_version=10.
T1: Người dùng phát hiện account bị chiếm và đổi sang P_new, version=11.
T2: Một reset token cũ và refresh token bị thu hồi.
T3: Database phải restore về T0.
~~~

Nếu auth service dùng snapshot T0 như trạng thái hiện hành, `P_old` có thể verify thành công và token đã thu hồi có thể được chấp nhận lại. Salt/KDF không sai; **điểm sai là trạng thái credential đã lùi**.

### Cần nguồn thông tin sau snapshot

Một trường `credential_version` được backup cùng hash **không đủ tự chứng minh nó mới nhất**, vì cả hai bị rollback cùng nhau. Cần một nguồn sự thật độc lập với snapshot được restore, hoặc log/security event được bảo toàn và replay có bảo đảm.

Các lựa chọn kiến trúc có thể gồm:

- Security-event ledger append-only trong failure domain khác.
- Control plane có high-water mark/version đã commit và có quy trình đồng bộ đáng tin.
- WAL/PITR được bảo vệ và có thể phục hồi tới mốc sau thay đổi credential.
- Reconciliation với dịch vụ identity/session authority.
- Restricted mode/forced recovery khi không còn bằng chứng đủ tin cậy.

**Không đặt high-water mark trong cùng backup rồi gọi nó là độc lập.** Cũng không dùng cache/event bất đồng bộ có thể mất làm nguồn duy nhất để khẳng định reset đã xảy ra.

### Trạng thái cần đối soát

| Trạng thái | Rủi ro khi snapshot cũ được restore | Guard cần có |
|---|---|---|
| Password hash | Mật khẩu đã thay có thể quay lại | Credential version/high-water mark |
| Reset token | Token đã dùng trở thành unused | Consume/revoke ledger hoặc vô hiệu challenge cũ |
| Recovery code | Code đã dùng được dùng lại | Trạng thái consume có nguồn tin cậy |
| MFA factor | Factor đã thu hồi được khôi phục | Reconcile enrollment/revocation |
| Account disable/delete | Account bị mở lại | Tombstone/deletion/security event |
| Session/refresh token | Phiên cũ được chấp nhận | Security epoch/revocation enforcement |
| Pepper/key version | Verifier không có key hoặc khôi phục key bị thu hồi | Key lifecycle/DR riêng |

Không phải bài backup nào cũng cần xây ledger phân tán riêng. Nhưng hệ thống phải có **cách bảo toàn hoặc xác minh các sự kiện bảo mật xảy ra sau mốc backup**. Nếu không, phải giảm quyền hoặc yêu cầu recovery thay vì giả vờ trạng thái cũ là mới nhất.

## 15. Khôi phục hash không phải rehash

**Restore** là đưa lại đúng bản ghi đã được sao lưu, theo schema và mốc thời gian đã chọn. **Rehash** là tạo password hash mới từ plaintext hợp lệ với salt mới và tham số mới.

~~~text
RESTORE:
  recover exact stored hash + metadata from backup
  verify according to the original algorithm/parameters

REHASH:
  user supplies password
  verify old hash successfully
  create new KDF hash with fresh salt/current policy
  atomically update credential
~~~

Không thể chuyển `PBKDF2(password)` trong backup thành `Argon2id(password)` chỉ từ digest PBKDF2. Nếu người dùng đăng nhập thành công sau restore, hệ thống có thể rehash theo policy mới **nếu trạng thái credential vẫn hiện hành** và policy cho phép.

### Không rehash hàng loạt bằng cách băm digest

Đoạn sau không phải migration chuẩn:

~~~text
newHash = Argon2id(oldPasswordHash, freshSalt, currentParams)
~~~

Nó tạo hash của **digest cũ**, không phải plaintext password. Một giao thức bọc hai lớp có thể được thiết kế trong trường hợp đặc thù, nhưng verifier vẫn phải giữ logic/metadata legacy và bản sao old hash bị lộ trước đó vẫn có thể bị tấn công. Không gọi cách này là chuyển đổi credential hoàn tất.

## 16. Ví dụ Python: tạo và kiểm tra credential trong restore drill

Ví dụ dưới đây dùng mật khẩu giả để chứng minh một bản ghi Argon2id có thể được verify sau khi dữ liệu hash/metadata được phục hồi. Nó **không thực hiện mã hóa file backup, không truy cập KMS và không thay thế restore runbook**.

~~~python
from argon2 import PasswordHasher, Type, exceptions

# Cấu hình chỉ để minh họa; phải benchmark và phê duyệt cho môi trường thật.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

demo_password = "synthetic-demo-password-only"

# Credential tạo trong môi trường test trước khi backup.
encoded_hash_before_backup = hasher.hash(demo_password)

# Mô phỏng việc encoded hash được phục hồi nguyên vẹn.
restored_encoded_hash = str(encoded_hash_before_backup)

try:
    valid = hasher.verify(restored_encoded_hash, demo_password)
except (exceptions.VerifyMismatchError,
        exceptions.VerificationError,
        exceptions.InvalidHashError):
    valid = False

assert valid

# Mật khẩu sai phải không được xác minh.
try:
    hasher.verify(restored_encoded_hash, "incorrect-demo-password")
except exceptions.VerifyMismatchError:
    pass
else:
    raise AssertionError("Unexpected password verification success")

# Restore không tự tạo hash mới; rehash là thao tác riêng.
needs_upgrade = hasher.check_needs_rehash(restored_encoded_hash)
print("restore_verify_ok =", valid)
print("needs_upgrade =", needs_upgrade)
~~~

**Giới hạn của ví dụ:** nó chỉ kiểm tra một encoded hash trên một runtime tương thích. Restore thực tế còn cần kiểm tra backup encryption/integrity, schema, KMS key availability, format của nhiều thế hệ hash, credential freshness, MFA/session state và khả năng chạy xuyên node/region.

### Kiểm tra các thuật toán legacy

Nếu backup chứa bcrypt/PBKDF2/scrypt, cần verifier tương thích với record đã lưu. Test nên bao gồm:

- Một hash cũ hợp lệ và mật khẩu giả tương ứng.
- Mật khẩu sai.
- Format hỏng/thiếu trường.
- Cost ngoài allowlist.
- Unicode/byte policy legacy.
- Hành vi bcrypt 72 byte.

Không chuyển tất cả record legacy thành Argon2id bằng cách chỉ chạy script đọc backup. Rehash chỉ sau khi có plaintext đã xác minh hoặc mật khẩu mới qua recovery hợp lệ.

## 17. SQL minh họa: lưu đủ metadata để backup và verify

Một schema khái niệm:

~~~sql
CREATE TABLE account_credentials (
    account_id             BIGINT PRIMARY KEY,
    encoded_password_hash  TEXT NOT NULL,
    encoding_policy_id     VARCHAR(64) NOT NULL,
    hash_policy_version    INTEGER NOT NULL,
    credential_version     BIGINT NOT NULL,
    password_changed_at    TIMESTAMP NOT NULL
);

CREATE TABLE account_security_state (
    account_id              BIGINT PRIMARY KEY,
    security_epoch           BIGINT NOT NULL,
    reset_required           BOOLEAN NOT NULL DEFAULT FALSE,
    account_disabled         BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

Đây là schema ví dụ, không phải migration SQL sẵn dùng. Backup phải chụp dữ liệu có liên hệ tại cùng mốc nhất quán. Khi thay password, một update có điều kiện có thể dùng:

~~~sql
UPDATE account_credentials
SET encoded_password_hash = :new_hash,
    encoding_policy_id = :encoding_policy,
    hash_policy_version = :hash_policy,
    credential_version = credential_version + 1,
    password_changed_at = :trusted_server_time
WHERE account_id = :account_id
  AND credential_version = :expected_version;
~~~

**CAS bảo vệ thay đổi bình thường**, nhưng nếu restore cả hai bảng từ cùng snapshot cũ, version và epoch cũng lùi. Vì vậy restore cần nguồn security state độc lập hoặc log replay có bảo đảm; không dựa riêng vào version trong backup.

## 18. Restore drill: bài thực hành theo kịch bản

Tạo một môi trường test cô lập và các tài khoản tổng hợp:

~~~text
Account A:
  T0: Argon2id hash(P_old), credential_version=10, epoch=20
  T1: Backup snapshot B1
  T2: Change password -> hash(P_new), version=11
  T3: Revoke old sessions/reset challenges, epoch=21
  T4: Restore B1 in isolated environment

Expected:
  - B1 integrity and decrypt succeed.
  - Hash format and KDF metadata are readable.
  - Reconciliation detects restored version 10 < committed version 11.
  - P_old is NOT accepted for full authentication.
  - Old reset/recovery/session state is not reactivated.
  - If newer credential cannot be recovered from trusted logs:
      account enters approved recovery/reset path.
~~~

### Các câu hỏi phải trả lời trong diễn tập

1. File backup nằm ở đâu và ai có thể tải?
2. Ai có quyền decrypt, key version nào được sử dụng?
3. Snapshot/PITR phục hồi tới mốc chính xác nào?
4. Có đủ WAL/binlog để hoàn tất chuỗi không?
5. Mọi format password hash trong backup có verifier tương thích không?
6. Encoding policy và pepper key version còn khả dụng không?
7. Credential version/security epoch có thể đối chiếu với nguồn sau snapshot không?
8. Reset token/MFA/session/account deletion đã được reconcile chưa?
9. Test login và recovery đã chạy với dữ liệu tổng hợp chưa?
10. Ai phê duyệt mở auth và ai theo dõi sau restore?

**Không dùng password người dùng thật để kiểm thử restore.** Dùng fixture tổng hợp có thể tái tạo chính xác KDF, Unicode và trạng thái credential mà không phát sinh thêm bản sao secret.

## 19. Runbook khi backup chứa password hash bị lộ

Lộ backup đã giải mã hoặc lộ quyền decrypt là sự cố dữ liệu credential, ngay cả khi không có bằng chứng plaintext password đã lộ.

### Bước 1 — Containment

- Thu hồi public access/presigned URL và quyền đọc không phù hợp.
- Dừng pipeline export tự động đang tạo artifact ngoài kiểm soát.
- Giữ audit log/bằng chứng truy cập theo quy trình incident.
- Không xóa dấu vết trước khi ghi nhận phạm vi; đồng thời ngăn truy cập tiếp.

### Bước 2 — Xác định phạm vi

- Backup ID, loại backup, thời điểm và retention.
- File đã được giải mã hay chỉ ciphertext bị sao chép?
- Key/KMS/pepper có bị truy cập không?
- Có bản download, object version, workstation hoặc ticket copy không?
- Credential thuộc nhóm account nào, thuật toán/cost nào?

### Bước 3 — Đánh giá hậu quả

| Tình trạng bằng chứng | Ý nghĩa |
|---|---|
| Chỉ encrypted object bị sao chép, key chưa có dấu hiệu bị lộ | Cần điều tra key/IAM và khả năng giải mã; chưa kết luận hash đã lộ |
| Backup plaintext/đã decrypt bị lấy | Attacker có thể thử password hash ngoại tuyến |
| Backup và pepper/key bị lộ | Lớp bảo vệ bổ sung có thể mất tác dụng |
| Có raw reset/session/MFA secrets | Có thể có đường chiếm quyền trực tiếp, cần revoke/rotate theo loại |

### Bước 4 — Ứng phó

- Đánh giá KDF, salt, work factor, tuổi credential và nguy cơ mật khẩu đã bị crack.
- Rotate/revoke key/token thực sự bị lộ.
- Cân nhắc buộc đổi password khi hash yếu hoặc plaintext có khả năng bị biết.
- Bảo đảm MFA và thu hồi phiên theo rủi ro.
- Thông báo theo nghĩa vụ và bằng chứng; không khẳng định mọi password plaintext đã lộ chỉ từ việc backup chứa hash.

### Bước 5 — Khắc phục lâu dài

- Tách quyền storage/KMS/restore.
- Sửa encryption, retention, immutability và audit.
- Dọn bản sao phụ theo chính sách, kiểm tra cả object version/backup mirror.
- Diễn tập lại restore và incident response.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
|---|---|---|
| Nghĩ password hash không nhạy cảm vì không giải mã được | Backup có thể bị dùng để dò đoán offline | Phân loại như credential nhạy cảm |
| Chỉ backup digest | Mất salt/cost/algorithm cần verify | Lưu encoded hash và metadata đầy đủ |
| Chỉ tính SHA-256 của backup rồi để file public | Checksum không mã hóa | Encrypt artifact và phân quyền |
| Dùng ZIP/base64 thay encryption | Nội dung vẫn đọc được | Dùng encryption được kiểm chứng |
| Đặt backup key cạnh file | Ai có cả hai giải mã được | Tách KMS/key và storage permissions |
| Dùng replica thay backup | Xóa/sửa có thể lan truyền | Backup độc lập/immutable/offsite |
| Backup các bảng ở các thời điểm khác nhau | Hash, version và state lệch nhau | Consistent snapshot/PITR |
| Bỏ metadata encoding/pepper version | Không verify được record sau restore | Version hóa metadata cần thiết |
| Tự đổi cost trong backup | Digest không còn khớp | Giữ cost cũ; rehash từ plaintext hợp lệ |
| Restore rồi mở login ngay | Credential stale hoặc token cũ có thể sống lại | Isolated restore + reconciliation |
| Tin credential_version trong snapshot là mới nhất | Snapshot có thể rollback chính version | Dùng security authority/log độc lập |
| Rehash digest cũ thành Argon2id | Hash mới của digest, không phải password | Rehash sau verify hoặc reset |
| Chia sẻ dump trong ticket/laptop | Tạo bản sao ngoài kiểm soát | Dữ liệu giả hoặc kênh được phê duyệt |
| Giữ backup vô thời hạn | Mở rộng cửa sổ lộ hash lịch sử | Retention có mục đích và xóa theo policy |
| Xóa backup mà quên WAL/key | Chuỗi restore không dùng được | Catalog và kiểm tra phụ thuộc |
| Coi backup job success là DR ready | Có thể thiếu key/log/schema | Restore drill thực tế |
| Bỏ pepper khi KMS lỗi | Hạ bảo mật âm thầm | Fail closed/quy trình dự phòng phê duyệt |
| Tuyên bố mọi account bị lộ khi có dump | Kết luận quá mức | Phân loại theo artifact và bằng chứng |

## 21. Mười tình huống thực hành

### Tình huống A — Backup chỉ có hash và salt

Một nhóm xuất `password_hash` và `salt` nhưng bỏ thuật toán và work factor vì cho rằng mọi tài khoản đều dùng Argon2id hiện hành.

**Phân tích:** Record legacy có thể dùng bcrypt/PBKDF2/scrypt hoặc Argon2id cost cũ. Backup phải giữ định dạng tự mô tả/schema và version; không suy thuật toán theo policy hiện tại.

### Tình huống B — Checksum bị nhầm là mã hóa

File dump có SHA-256 checksum nhưng object storage cho phép mọi người tải.

**Phân tích:** Người tải có thể đọc password hash và thử ngoại tuyến. Cần mã hóa backup, IAM và audit; checksum chỉ hỗ trợ phát hiện lỗi/thay đổi theo trust model.

### Tình huống C — Mã hóa volume nhưng export plaintext

Database disk encryption đang bật, nhưng công cụ dump ghi SQL plaintext vào thư mục tạm rồi upload.

**Phân tích:** Encryption-at-rest của source disk không bảo vệ file export nếu file không được mã hóa riêng. Cần bảo vệ temp storage, mã hóa trước khi rời miền tin cậy và dọn artifact.

### Tình huống D — Restore backup trước khi đổi password

Người dùng đổi password sau sự cố, nhưng DR restore bản cũ. Password cũ hoạt động trở lại.

**Phân tích:** Cần freshness/security-event reconciliation hoặc recovery/reset. Checksum backup hợp lệ không chứng minh credential còn hiện hành.

### Tình huống E — Pepper không có trong DR

Backup record cần pepper key version 5, nhưng KMS key đã bị xóa không theo kế hoạch.

**Phân tích:** DB restore được nhưng verifier không hoạt động. Key lifecycle/DR phải được kiểm thử cùng credential backup; không đặt raw pepper vào DB backup để né vấn đề.

### Tình huống F — WAL thiếu một đoạn

Full backup thành công nhưng một segment log bị mất; PITR dừng trước một loạt password reset.

**Phân tích:** Restore tới mốc cũ hơn dự kiến và có thể hồi sinh credential. Phải xác định last restorable point, đối soát security events và không mở auth theo mốc không đủ tin cậy.

### Tình huống G — Backup cũ có bcrypt 72-byte behavior

Sau restore, thư viện mới xử lý password dài khác với thư viện cũ.

**Phân tích:** Phải test legacy behavior theo byte, không chỉ theo số ký tự. Nếu không thể xác minh chắc chắn, dùng recovery/reset thay vì âm thầm cắt hoặc prehash.

### Tình huống H — Snapshot restore phục hồi MFA disabled

Account đã bật MFA sau backup nhưng trạng thái cũ ghi disabled.

**Phân tích:** Reconcile enrollment và policy mới nhất. Không tự hạ yêu cầu MFA vì snapshot cũ.

### Tình huống I — Staging nhận full production dump

Nhóm dev copy database thật để test backup restore, rồi chia sẻ file trong workspace rộng.

**Phân tích:** Password hash vẫn có thể bị dò ngoại tuyến. Dùng fixture tổng hợp; nếu buộc dùng dữ liệu thật thì quyền/retention/encryption phải tương đương mức nhạy cảm.

### Tình huống J — Backup immutable nhưng không decrypt được

Artifact được giữ đúng retention nhưng key KMS đã bị hủy.

**Phân tích:** Immutability chỉ bảo vệ object khỏi sửa/xóa; không đảm bảo recoverability. Cần key version/recovery và restore drill.

## 22. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Backup chứa password hash | Có salt, algorithm, cost, digest và metadata cần thiết |
| Backup có plaintext password | Bị phát hiện là vi phạm phạm vi |
| Backup checksum | Phát hiện lỗi byte theo thiết kế; không bị coi là encryption |
| Manifest bị thay đổi | Signature/MAC/integrity validation phát hiện |
| Backup object bị đọc không quyền | IAM từ chối |
| User đọc object nhưng không có decrypt permission | Không giải mã được nếu quyền được tách đúng |
| Backup truyền qua mạng | TLS/kênh bảo vệ được xác minh |
| Raw DEK/pepper trong bucket | Không xuất hiện |
| KMS key rotation | Artifact còn retention có quy trình decrypt hợp lệ |
| KMS key bị revoke | Restore không tự bypass key policy |
| Full + incremental chain | Restore đúng thứ tự, phát hiện thiếu phần |
| PITR/WAL | Phục hồi đúng log position đã công bố |
| Replica bị xóa nhầm đồng bộ | Backup độc lập còn phục hồi được |
| Snapshot nhất quán | Hash, credential version và security state khớp transaction point |
| Argon2id record restore | Verify theo m/t/p/salt đã lưu |
| bcrypt record restore | Verify theo prefix/cost/salt và legacy byte policy |
| scrypt record restore | Có N/r/p/dkLen/salt |
| PBKDF2 record restore | Có PRF/iterations/salt/dkLen |
| Record thiếu metadata | Không tự đoán cost/algorithm |
| Record cost bất thường | Bị chặn trước KDF resource allocation |
| Encoding policy legacy | Verify theo đúng policy record |
| Pepper key version | Verifier tìm được key version được phép |
| Restore hash cũ sau password reset | Freshness guard ngăn cấp full auth từ stale credential |
| Reset token đã dùng | Không thể replay sau restore |
| MFA đã bật sau snapshot | Không bị tắt do snapshot cũ |
| Session đã revoke | Không được downstream chấp nhận trái policy |
| Account đã xóa/disable | Không tự kích hoạt lại |
| Restore không có security ledger | Restricted/recovery mode theo policy |
| Restore drill trong isolated environment | Không dùng plaintext người dùng thật |
| Legacy rehash sau login hợp lệ | Tạo hash mới với salt mới và CAS |
| Rehash từ digest cũ | Không được xem là migration chuẩn |
| Backup retention expiry | Xóa/version expiry đúng policy, không phá chuỗi còn cần |
| Restore manifest sai schema | Dừng trước khi mở auth |
| Backup job success nhưng key thiếu | Dashboard không báo DR-ready |
| Restore drill đo RTO/RPO | Ghi kết quả và điều kiện security freshness |
| Incident backup leak | Có containment, scope, key/token rotation và đánh giá password reset |

Kiểm thử phải sử dụng **tài khoản và mật khẩu giả**. Không lấy password hash production đưa vào test report, ticket hoặc analytics. Test restore thành công trên một phiên bản database không chứng minh các phiên bản KDF/library khác vẫn tương thích; cần kiểm tra khi nâng cấp schema/runtime.

## 23. Checklist vận hành backup hash

- [ ] Password hash được phân loại là dữ liệu credential nhạy cảm.
- [ ] Không lưu hoặc backup plaintext password.
- [ ] Backup giữ đủ algorithm, format/version, salt, cost, digest và encoding policy.
- [ ] Pepper raw value và backup encryption key được tách khỏi database backup.
- [ ] Đã xác định mọi artifact có thể chứa credential: logical dump, physical snapshot, WAL/binlog, incremental, export và volume.
- [ ] Có consistent snapshot/PITR point để hash và metadata không lệch transaction.
- [ ] Backup được mã hóa at rest và in transit.
- [ ] Integrity manifest được xác thực; checksum không bị nhầm là mã hóa hoặc chữ ký.
- [ ] KMS/key version và quyền decrypt được quản lý riêng, có quy trình DR.
- [ ] IAM tách backup, storage, decrypt, restore và audit.
- [ ] Có immutable/offsite/failure-domain separation theo threat model.
- [ ] Retention có mục đích, thời hạn và quy trình xử lý bản sao lịch sử.
- [ ] Không để backup production trong CI artifact, ticket, chat hoặc workstation thiếu bảo vệ.
- [ ] Có catalog ghi backup ID, source, schema, log position, encryption key version và retention.
- [ ] Đã diễn tập restore cả full/incremental/PITR chain và xác minh RTO/RPO.
- [ ] Restore bắt đầu trong môi trường cách ly, không mở auth ngay.
- [ ] Verifier tương thích với mọi thuật toán/cost trong backup và có bounds.
- [ ] Không sửa cost hoặc rehash digest cũ trong lúc restore.
- [ ] Credential freshness, reset token, MFA, session revocation và account deletion được đối soát.
- [ ] Có nguồn security state không bị rollback cùng snapshot, hoặc restricted recovery khi thiếu bằng chứng.
- [ ] Backup/key loss được xem là lỗi recoverability và có runbook riêng.
- [ ] Backup leak có playbook phân biệt ciphertext, plaintext hash, pepper và token bị lộ.
- [ ] Metrics/audit không chứa password, raw token, pepper hoặc encoded hash không cần thiết.
- [ ] Restore drill dùng dữ liệu tổng hợp, kiểm tra sau thay đổi KDF/schema/KMS.

## 24. Kết luận

**Backup hash** là một phần thiết yếu của khả năng phục hồi dịch vụ xác thực, nhưng bản sao password hash cũng là mục tiêu có giá trị cho tấn công dò đoán ngoại tuyến. Backup cần giữ **đúng encoded hash và metadata** để verifier tái tạo phép tính; không lưu plaintext password, không nhầm checksum với mã hóa và không đặt pepper/backup key cạnh artifact. Các lớp **password KDF mạnh, backup encryption, IAM, key management, immutable retention và audit** bổ sung nhau để giảm rủi ro.

Khi restore, phải kiểm tra **integrity, schema, KDF compatibility và trạng thái bảo mật mới nhất** trước khi mở đăng nhập. Một snapshot cũ có thể khôi phục hash đúng về mặt toán học nhưng sai về mặt quyền truy cập vì password đã đổi, reset token đã dùng, MFA đã bật hoặc session đã bị thu hồi sau mốc backup. Credential version nằm trong cùng snapshot không tự chứng minh tính mới; cần log/security authority được bảo toàn hoặc recovery hạn chế khi thiếu bằng chứng.

**Kết luận:** Hãy sao lưu password hash như **dữ liệu xác thực nhạy cảm**, mã hóa và phân quyền backup, giữ đầy đủ salt/cost/metadata, quản lý pepper và khóa độc lập, kiểm thử restore thường xuyên. **Chỉ mở xác thực sau khi đã xác minh artifact và đối soát trạng thái credential**, để việc khôi phục dữ liệu không vô tình khôi phục cả mật khẩu hoặc quyền truy cập đã bị thu hồi.
