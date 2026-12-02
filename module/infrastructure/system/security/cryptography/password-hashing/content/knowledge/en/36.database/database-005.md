# Backup password hash: bảo vệ bản sao credential và khôi phục không hồi sinh mật khẩu cũ

**Backup password hash** là việc sao lưu và khôi phục có kiểm soát những bản ghi dùng để xác minh mật khẩu: **thuật toán password KDF, salt, work factor, digest và metadata liên quan**. Chủ đề không chỉ trả lời “có nên sao lưu bảng password hash không?”, mà còn phải giải quyết hai vấn đề độc lập: **nếu bản backup bị lấy cắp, dữ liệu có thể bị dò đoán ngoại tuyến thế nào; và nếu phải khôi phục từ backup cũ, làm sao tránh đưa credential hoặc quyền truy cập đã bị thu hồi trở lại**.

Một tổ chức có thể lưu password hash rất đúng bằng Argon2id với salt CSPRNG riêng, nhưng vô tình để file SQL dump ở object storage không phân quyền. Kẻ tấn công sao chép dump ấy và thử mật khẩu trên phần cứng của họ; **rate limit đăng nhập và MFA không được gọi trong quá trình thử hash ngoại tuyến**. Ngược lại, tổ chức có thể mã hóa backup rất tốt nhưng khi khôi phục bản snapshot tuần trước lại **khôi phục password cũ, reset token từng được sử dụng hoặc cờ MFA trước khi được bật**. Đó là lỗi toàn vẹn trạng thái xác thực, khác với lỗi bí mật dữ liệu.

Bài thuộc chương **Database** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng tới cách lưu/xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2 và sử dụng salt, work factor, nâng cấp hash, bảo vệ đăng nhập. Bài này nối những kiến thức đó với **backup, disaster recovery (DR), point-in-time recovery (PITR), quản lý khóa mã hóa, kiểm soát truy cập và tính đúng của credential sau khôi phục**.

**Nguyên tắc trung tâm:** **password hash trong backup vẫn là dữ liệu bảo mật nhạy cảm**, dù salt không bí mật và password hash là một chiều. Backup phải được bảo vệ độc lập với database chạy thật; việc restore phải xác thực được **trạng thái credential và chính sách bảo mật mới nhất**, thay vì mặc định rằng một snapshot cũ là nguồn sự thật đủ để cấp quyền.

## 1. Sao lưu bảng credential có cần thiết không?

Nếu sản phẩm vẫn cho người dùng đăng nhập bằng mật khẩu, database phải có cách giữ hoặc khôi phục **bản ghi xác minh**. Đánh mất tất cả password hash có thể khiến mọi người dùng phải đặt lại mật khẩu qua một quy trình recovery rất tốn kém, hoặc gây gián đoạn dịch vụ. Vì thế **sao lưu credential đúng cách thường là một phần của kế hoạch phục hồi**, không phải một hành vi bị cấm.

Tuy nhiên, **không nên sao lưu plaintext password** để “phòng khi quên” hoặc dùng một khóa mã hóa chung để giải mã mật khẩu hàng loạt khi khôi phục. Thứ cần sao lưu là các **password hash một chiều với metadata**, cùng những bản ghi trạng thái liên quan được phép lưu theo chính sách.

| Loại dữ liệu | Có thể cần trong backup? | Mô hình bảo vệ |
|---|---|---|
| Password hash đã mã hóa format | **Có**, nếu cần khôi phục đăng nhập | Backup encryption, IAM, retention, chống sửa đổi |
| Salt, algorithm, KDF cost | **Có**, để verify đúng sau restore | Salt không cần bí mật, nhưng nằm trong backup nhạy cảm |
| Encoding policy, credential version | **Có**, để giữ tính tương thích và chống stale state | Schema/version có integrity và migration |
| Plaintext password | **Không** | Không được lưu trong DB để sao lưu |
| Pepper hoặc khóa mã hóa backup | **Không nên nằm cùng bản backup credential** | Tách quản lý khóa và quyền sử dụng |
| Reset token raw, OTP plaintext | **Không** | Thường lưu digest/HMAC hay trạng thái challenge phù hợp |
| Session/refresh token và MFA secret | Có thể thuộc các kho dữ liệu khác nhau, theo yêu cầu DR | Bảo vệ theo bản chất bí mật; khôi phục có chính sách riêng |
| Event thu hồi credential/session | **Cần bảo toàn hiệu lực** qua DR | Có thể yêu cầu control plane hoặc ledger độc lập với snapshot |

Không phải mọi hệ thống đều dùng cùng một layout. Có nơi credential nằm trong database giao dịch, có nơi trong dịch vụ danh tính chuyên biệt hoặc bên thứ ba. **Phải xác định nguồn sự thật thực tế và quyền khôi phục**, không mặc định file dump của ứng dụng là đủ.

## 2. Hai mục tiêu khác nhau: bí mật và toàn vẹn trạng thái

### 2.1. Bảo mật (*confidentiality*)

Kẻ tấn công có thể tìm thấy file backup trên bucket, máy kỹ sư, bản snapshot VM hoặc hệ thống hỗ trợ. Nếu backup chứa salted password hash, họ có thể thử mật khẩu ứng viên **ngoại tuyến**. Hash càng nhanh và mật khẩu càng phổ biến, rủi ro càng lớn.

Các lớp bảo vệ gồm **password KDF mạnh**, **mã hóa backup bằng khóa được quản lý độc lập**, **RBAC/least privilege**, chống rò rỉ khi truyền và retention hữu hạn. Những lớp này bổ sung nhau, không thay thế nhau.

### 2.2. Toàn vẹn và tính mới của trạng thái (*integrity/freshness*)

Kẻ tấn công hoặc quy trình vận hành sai có thể khiến bản credential **cũ** trở lại database. Ví dụ người dùng đổi mật khẩu sau khi nghi ngờ bị chiếm quyền; một tuần sau đội vận hành restore snapshot được tạo trước khi đổi.

Nếu ứng dụng chấp nhận hash cũ trong snapshot như trạng thái hiện hành, **mật khẩu bị thu hồi có thể được xác minh lại**. Nếu restore cả bảng session/MFA/recovery từ trước, tác động có thể rộng hơn.

Một backup có thể hoàn toàn **được mã hóa và còn nguyên vẹn**, nhưng **quá cũ cho quyết định xác thực hiện tại**. Chữ ký hoặc checksum chỉ chứng minh bản sao không bị thay đổi ngoài ý muốn; chúng **không chứng minh dữ liệu bên trong còn là trạng thái được phép cấp quyền**.

### 2.3. Khả dụng (*availability*)

Backup không giải quyết được nhu cầu khôi phục nếu không thể giải mã, không có định dạng/schema tương thích, thiếu key version, thiếu WAL/binlog hoặc quá chậm so với RTO. Cần diễn tập restore có kiểm soát, không chỉ đếm “backup job thành công”.

**Ba thuộc tính cần cùng đạt:** **confidentiality, integrity/freshness và recoverability**.

## 3. Những loại backup có thể chứa password hash

| Artifact | Nội dung điển hình | Rủi ro cần xem xét |
|---|---|---|
| **Full logical dump** | Bảng và dữ liệu ở mức SQL/record | Dễ đọc/trích xuất hash, dễ copy và chia sẻ nhầm |
| **Incremental/differential backup** | Phần dữ liệu thay đổi từ mốc trước | Phải quản lý đủ chuỗi backup và từng bản sao |
| **Database physical snapshot** | Page/data file của database | Có thể chứa hash, token và dữ liệu đã từng bị xóa trong page tùy công nghệ |
| **WAL/binlog/transaction log** | Các thay đổi cần để phục hồi theo thời điểm | Có thể lưu giá trị credential cũ/mới và các lần update |
| **Storage/volume snapshot** | Hình ảnh volume chứa DB hoặc file ứng dụng | Có thể gồm key material, file tạm hoặc artifact ngoài dự kiến |
| **VM/container backup** | Disk và cấu hình workload, tùy sản phẩm | Có thể chứa secret cấu hình, dump, logs và cached credential |
| **Read replica** | Bản sao trực tuyến có độ trễ | Không thay thế backup bất biến; xóa nhầm có thể lan truyền |
| **Export cho phân tích/hỗ trợ** | CSV/SQL/JSON được trích từ production | Có nguy cơ thiếu bảo vệ hơn backup chính thức |

**Replica không phải backup đầy đủ.** Nếu một lệnh xóa sai hoặc sự cố ransomware được đồng bộ sang replica, dữ liệu sai cũng lan truyền. Backup cần có khả năng phục hồi về điểm trước sự cố và **được bảo vệ khỏi thao tác của cùng tài khoản/hệ thống bị xâm nhập**.

### Dữ liệu credential có thể nằm ngoài bảng chính

Đừng chỉ kiểm tra `users.password_hash`. Salt/cost, challenge, session token, key-version metadata hoặc log thay đổi mật khẩu có thể nằm trong bảng khác, cache, WAL hoặc bộ dữ liệu analytic. Ngược lại, không nên **copy toàn bộ secret từ mọi service** vào một backup tổng hợp chỉ để “đủ dữ liệu”; càng tập trung nhiều secret trong một file, hậu quả khi lộ càng lớn.

## 4. Vì sao password hashing vẫn quan trọng khi backup đã mã hóa?

Hai lớp bảo vệ có mục tiêu khác nhau:

~~~text
        Backup artifact
        +----------------------------------------+
        | Encrypted full/incremental DB snapshot |
        |   password_hash + salt + parameters    |
        +----------------------------------------+
             |
             | Nếu backup encryption/key bị phá vỡ
             v
        Attacker obtains stored password hashes
             |
             | Thử ứng viên trên thiết bị riêng
             v
        Offline password guessing (KDF per guess)
~~~

**Mã hóa backup** giảm xác suất đối thủ đọc được hash từ một file bị sao chép trái phép. **Password KDF** tăng chi phí nếu họ đã có nội dung hash. Không thể thay cả hai lớp bằng chỉ một lớp.

### Một record phù hợp

~~~text
Credential record:
  algorithm: "argon2id"
  encoded_hash: "$argon2id$v=19$m=...$...$..."
  encoding_policy: "utf8_nfc_v1"
  credential_version: 42
~~~

Đây là format minh họa, không phải một chuỗi hash có thể verify. Với Argon2id, nhiều thư viện ghi version, memory cost, time cost, parallelism, salt và digest trong PHC string.

### So sánh các KDF khi bản backup bị lộ

| KDF | Ý nghĩa trong bản backup | Điểm phải lưu đúng |
|---|---|---|
| **Argon2id** | Memory-hard; thường phù hợp cho hệ thống mới khi khả thi | Salt, `m/t/p`, version, digest |
| **bcrypt** | Có work factor nhưng nhiều triển khai xử lý tối đa **72 byte** đầu vào | Salt, cost, prefix/version, encoding legacy |
| **scrypt** | Memory-hard với cấu hình CPU/RAM | Salt, `N/r/p`, `dkLen` |
| **PBKDF2-HMAC** | Tăng chi phí CPU qua số vòng lặp | Salt, PRF, iterations, `dkLen` |
| **SHA-256 trực tiếp** | Quá nhanh đối với mật khẩu do con người chọn | **Không dùng cho credential mới** |

Backup phải giữ **tham số KDF đã dùng**, không được suy từ policy hiện hành. Nếu khôi phục một bản ghi PBKDF2 cũ rồi xác minh bằng số iterations mới, mật khẩu hợp lệ có thể bị từ chối.

### Salt không phải khóa mã hóa backup

Salt là dữ liệu công khai đi kèm từng password hash; **không cần giữ bí mật để password verification hoạt động**. Không dùng salt làm encryption key hoặc coi salt đã che được thông tin trong backup. **Pepper**, nếu có, là bí mật server và có mô hình quản lý khác.

## 5. Threat model: ai có thể tiếp cận file backup?

Hãy xét không chỉ một hacker đã vào database, mà cả các vai trò và đường sao chép:

1. **Tài khoản cloud bị lộ:** có quyền list/read object backup hoặc tạo presigned URL.
2. **Quyền đọc backup quá rộng:** nhiều nhân viên hoặc công cụ CI có thể tải mọi bản sao.
3. **Nhà cung cấp/đối tác:** nhận bản dump để hỗ trợ rồi giữ quá thời hạn hoặc lưu thiếu mã hóa.
4. **Workstation kỹ sư:** có file SQL snapshot để debug, được đồng bộ vào ổ đĩa/backup cá nhân.
5. **Storage snapshot và bản sao offsite:** có vùng/lifecycle khác với bucket chính.
6. **Nhân viên nội bộ có quyền backup nhưng không nên có quyền đọc credential**.
7. **Ransomware:** đối thủ xóa, mã hóa hoặc làm hỏng cả database đang chạy lẫn backup online.
8. **Sự cố hệ thống:** backup được restore đúng file nhưng vào môi trường hoặc tenant sai.
9. **Lỗi tự động hóa:** kịch bản export toàn bộ `users` vào artifact CI/public logs.
10. **Network interception:** dữ liệu backup đi qua kết nối nội bộ không bảo vệ.

### Ma trận lớp bảo vệ

| Nguy cơ | Lớp phòng thủ chính | Không nên coi là đủ |
|---|---|---|
| Đánh cắp bản backup đã mã hóa | Encryption và quản lý khóa độc lập | Đặt password cho file ZIP rồi chia sẻ key cùng email |
| Lộ hash sau giải mã | Password KDF mạnh, salt riêng | MFA hoặc login rate limit |
| Nội bộ đọc dump vượt quyền | Least privilege, approval, audit | Chỉ ẩn link khỏi giao diện |
| Xóa/sửa backup để tống tiền | Immutability, versioning, tách quyền | Replica thông thường |
| Restore trạng thái credential cũ | Security-state reconciliation, epoch, event history | Chỉ kiểm tra checksum backup |
| Backup không thể giải mã | DR key recovery và restore drill | Chỉ kiểm tra có file backup |
| Lộ pepper cùng backup | Tách trust boundary và quyền KMS | Salt riêng từng account |

## 6. Mã hóa backup: bảo vệ từ lúc tạo tới lúc xóa

**Mã hóa ổ đĩa database production** không bảo đảm mọi file logical dump/export đã được mã hóa. Một công cụ có thể đọc dữ liệu đã giải mã rồi ghi ra file plaintext.

Mô hình mã hóa envelope phổ biến:

~~~text
Backup data
    |
    v
Random data-encryption key (DEK) cho backup hoặc nhóm backup
    |
    v
Authenticated encryption / storage encryption approved
    |
    +--> encrypted backup object

DEK được bảo vệ bởi KMS/key-encryption key (KEK)
    |
    +--> wrapped DEK + key version / metadata
~~~

Một hệ thống dùng dịch vụ mã hóa backup của nhà cung cấp có thể tự đảm trách nhiều phần. Điều cần xác minh là **khóa nào bảo vệ object, ai được gọi decrypt, key có được lưu cùng artifact không và quyền nào có thể sửa retention hoặc xóa khóa**.

### Yêu cầu bảo vệ

- **Encryption at rest:** toàn bộ backup, gồm snapshot/log/incremental, phải được mã hóa theo chính sách.
- **Encryption in transit:** truyền backup qua TLS hoặc kênh có bảo mật tương đương, xác minh đúng điểm nhận.
- **Separation of duties:** quyền đọc object không mặc nhiên đi kèm quyền giải mã; người có quyền tạo backup không nhất thiết được restore production.
- **Key version và metadata:** đủ dữ liệu để phục hồi sau rotation, không phải dựa vào khóa tạm không được lưu.
- **Authenticated integrity:** có kiểm tra chống sửa đổi, không chỉ mã hóa thiếu kiểm tra xác thực.
- **Key backup/recovery:** nếu mất KEK/KMS, backup có thể không dùng được; quyền khôi phục khóa phải được kiểm soát chặt.
- **Audit decrypt:** ghi ai, khi nào, vì sao đã đọc/giải mã artifact, không ghi nội dung secret.

**Không tự xây thuật toán mã hóa backup bằng cách XOR, base64 hoặc hash tên file.** Base64 và nén **không phải mã hóa**. Dùng chức năng mã hóa bảo vệ dữ liệu được kiểm chứng và được tổ chức cho phép.

### Không chia sẻ khóa cùng nơi lưu backup

Nếu backup được mã hóa nhưng **raw key** nằm trong cùng bucket hoặc trong một file `config.env` nằm cạnh snapshot, người đọc được cả hai sẽ giải mã được dữ liệu. Cần tách môi trường/kho khóa và quyền; tuy nhiên đừng tách đến mức **không ai có thể giải mã khi DR**. Phải có quy trình khôi phục khóa đã diễn tập và được audit.

## 7. Pepper, secret manager và khả năng restore

**Pepper** là bí mật có thể được tích hợp vào giao thức password hashing. Nó có thể giảm rủi ro khi **chỉ database hash bị lộ**, miễn là pepper được bảo vệ độc lập.

| Thành phần | Nên nằm trong backup credential? | Ghi chú |
|---|---|---|
| Salt | **Có** | Công khai, dùng lúc verify |
| Password hash + cost | **Có** | Dữ liệu nhạy cảm, bảo vệ backup |
| Pepper raw value | **Không** | Tách khỏi DB và đường sao lưu DB |
| Pepper key/version identifier | **Có thể cần** | Metadata không chứa khóa, dùng routing verifier |
| Khóa KMS/HSM không xuất thô | **Không** | Duy trì thông qua hạ tầng quản lý khóa và DR riêng |
| Recovery procedure cho key service | **Có**, nhưng tách quyền và lưu an toàn | Không đưa raw pepper vào runbook |

**Không thể verify hash cần pepper nếu đã mất vĩnh viễn pepper/key tương ứng**, trừ khi giao thức có cơ chế khác được thiết kế từ trước. Khi rotate, cần duy trì khả năng verify các credential dùng key version cũ theo chính sách hoặc buộc reset qua recovery hợp lệ.

### Lỗi DR thường gặp

~~~text
Backup credential: encrypted, còn nguyên.
Disaster: secret manager mất dữ liệu pepper version 2.
Restore DB: thành công.
Login: mọi hash dùng pepper v2 không thể xác minh.
~~~

Vì vậy backup credential và **khả năng khôi phục key service** là hai phụ thuộc phải được kiểm thử cùng nhau, nhưng **không có nghĩa bỏ pepper vào chính file backup DB**.

### Khi DB backup và pepper cùng bị lộ

Nếu người tấn công có cả hash và pepper, lớp bảo vệ bổ sung của pepper có thể giảm hoặc mất tác dụng. KDF vẫn quan trọng, nhưng cần đánh giá rotation/force reset và các bản sao hash lịch sử. **Không khẳng định một backup đã được mã hóa là an toàn khi cùng lúc quyền decrypt/key service cũng đã bị xâm nhập**.

## 8. Quyền truy cập: backup operator không đồng nghĩa credential reader

Một chính sách IAM/RBAC hiệu quả phân biệt các hành động:

| Vai trò khái niệm | Quyền có thể cần | Quyền không mặc định có |
|---|---|---|
| Backup job | Đọc snapshot từ nguồn được chỉ định, ghi object vào kho backup | Tải và giải mã tùy ý mọi backup lịch sử |
| Restore operator | Yêu cầu restore được phê duyệt, đọc đúng artifact | Tự chọn đích production không kiểm soát |
| Security approver | Xem metadata, phê duyệt việc giải mã/khôi phục rủi ro cao | Nhận raw password hoặc pepper |
| KMS key administrator | Quản lý vòng đời key theo quy trình | Tự đọc backup và giải mã dữ liệu người dùng |
| Application runtime | Verify password từ credential store | Liệt kê/tải mọi backup và decrypt key |
| Auditor | Xem log thao tác, policy và kết quả kiểm thử | Xem bản dump credential thật không cần thiết |

Trong thực tế quyền cloud không phải lúc nào phân tách hoàn hảo. Cần **kiểm tra quyền hiệu lực**, including role assumption, service account, inherited policies, resource policy, cross-account grants và đường cấp quyền tạm.

### Nên tách tài khoản quản trị backup

Nếu credential của một tài khoản cloud có thể **xóa database, xóa backup, đổi retention và hủy khóa KMS**, một sự cố với tài khoản đó có thể phá hủy cả production lẫn DR. Tách quyền giữa production workload, backup storage và key management làm giảm nguy cơ thất bại đồng thời.

Kết hợp:

- Nguyên tắc **least privilege** và cấp quyền có thời hạn.
- Phê duyệt hai người đối với restore có thể hồi phục credential cũ hoặc backup xuất khỏi miền tin cậy.
- Audit không thể sửa tùy tiện đối với tạo, đọc, decrypt, restore, export và delete.
- Giới hạn network access, egress, endpoint và khả năng tạo URL public.
- Kiểm soát bên thứ ba, nhân viên rời tổ chức và thu hồi quyền tạm.

## 9. Backup bất biến, offline và bảo vệ trước ransomware

**Backup immutable/WORM** hỗ trợ ngăn sửa hoặc xóa dữ liệu trong thời gian retention, kể cả khi một tài khoản có quyền ghi bị xâm nhập. Nhưng một cấu hình “immutable” chỉ có giá trị khi cơ chế giữ được thực thi thực tế và các tài khoản bị xâm nhập **không thể giảm retention hoặc phá hủy mọi key dùng để giải mã**.

Một kiến trúc có thể kết hợp:

- Bản sao backup ngắn hạn để khôi phục nhanh.
- Bản sao **độc lập về quyền** khỏi production.
- Bản sao offsite/khác vùng hoặc offline phù hợp mô hình đe dọa.
- Object versioning hoặc immutable retention được cấu hình và diễn tập.
- Key-management và key-recovery độc lập để ransomware không vừa mã hóa dữ liệu vừa phá key.
- Kiểm tra toàn vẹn định kỳ và diễn tập restore.

**Chống xóa backup không đồng nghĩa ngăn đối thủ đọc backup.** Immutability thiên về integrity/availability; vẫn cần encryption và IAM để bảo vệ confidentiality.

### 3-2-1 chỉ là nguyên tắc khởi đầu

Một quy tắc vận hành thường nhắc tới **3 bản sao, 2 loại phương tiện và 1 bản offsite**, nhưng số bản sao không bảo đảm an toàn nếu tất cả dùng chung tài khoản admin, cùng key và không có restore test. Hãy dùng nguyên tắc để thiết kế **đa dạng failure domain**, không biến nó thành một chứng nhận bảo mật.

## 10. Retention và “hash cũ không bao giờ biến mất ngay”

Đây là một điểm khó thường bị bỏ sót.

Giả sử mật khẩu của account được đổi tại thời điểm `T2`:

~~~text
T0: User sử dụng password P_old.
T1: Backup B1 chứa hash(P_old, salt_1, cost_1).
T2: User đổi sang P_new, DB lưu hash(P_new, salt_2, cost_2).
T3: Backup B2 chứa hash(P_new, salt_2, cost_2).
~~~

**B1 vẫn chứa hash của P_old** cho tới khi hết retention/được xử lý theo policy. Nếu B1 đã bị sao chép trái phép, việc đổi password tại T2 **không xóa bản sao trong tay đối thủ**. Nếu P_old được dùng lại ở dịch vụ khác, rủi ro vẫn tồn tại.

### Tác động đến nâng cấp KDF

Một ứng dụng đã di trú từ PBKDF2 iterations thấp sang Argon2id có thể tuyên bố **database live không còn hash cũ**. Nhưng các bản backup trước migration vẫn chứa hash với cost thấp. Cần:

- Đánh giá retention và quyền truy cập backup cũ.
- Bảo vệ backup cũ bằng encryption/IAM cho tới khi hết vòng đời.
- Có kế hoạch khi khôi phục từ backup chứa **thuật toán legacy**.
- Không gọi `Argon2id(oldHash)` rồi xem là đã chuyển đổi chuẩn của mật khẩu.
- Khi có bằng chứng old hash đã lộ, đánh giá **thay plaintext thật** thay vì chỉ rehash cùng password.

### Xóa tài khoản và bản backup lịch sử

Yêu cầu xóa dữ liệu có thể xung đột với backup immutable/retention. Cần chính sách pháp lý và kỹ thuật xác định:

- Khi nào dữ liệu bị xóa khỏi production.
- Những bản backup nào vẫn giữ trong thời gian giới hạn.
- Những bản backup ấy có bị tách khỏi hoạt động thông thường hay không.
- Cách tránh **phục hồi lại account đã bị xóa** khi restore.
- Có thể thực hiện xóa theo chu kỳ, crypto-erasure hoặc reconciliation sau restore đến mức nào.

**Không được hứa đã xóa mọi bản sao vĩnh viễn** nếu vẫn còn backup/replica/lưu trữ của nhà cung cấp. Đồng thời, không được xem retention là lý do giữ backup vô hạn. Cân bằng bằng chính sách có căn cứ, metadata và quy trình restore có kiểm soát.

## 11. Thiết kế pipeline backup bảo vệ credential

~~~mermaid
flowchart TD
    A["Credential authoritative database"] --> B["Consistent snapshot / PITR backup job"]
    B --> C["Encrypt + protect DEK via KMS"]
    C --> D["Versioned, private backup storage"]
    D --> E["Immutable/offsite copy theo policy"]
    C --> F["Signed manifest / integrity metadata"]
    F --> G["Catalog: time, schema, KDF formats, key versions"]
    D --> H["Controlled restore / isolated validation"]
    G --> H
    K["Independent security-event / revocation authority"] --> I["Credential/security reconciliation"]
    H --> I
    I --> J{"State safe to serve authentication?"}
    J -->|Có| L["Enable auth after epoch/token checks"]
    J -->|Không| M["Keep restricted; investigate/reset"]
~~~

**Điểm quan trọng ở cuối sơ đồ:** backup không được đưa trực tiếp tới cụm production rồi **mở login ngay**. Cần xác minh **tính toàn vẹn artifact** và **tính hiện hành của trạng thái xác thực**, đặc biệt nếu snapshot đã cũ.

### Một manifest tham khảo

~~~yaml
backup_id: sample-backup-2026-11-29
created_at: "2026-11-29T09:00:00Z"
source_cluster: auth-db-primary
schema_version: 14
snapshot_lsn: "<database-log-position>"
encrypted: true
encryption_key_version: "<approved-kms-key-version>"
manifest_signature_id: "<signer-version>"
contains_credential_records: true
contains_live_passwords: false
credential_algorithms:
  - argon2id
  - bcrypt
  - pbkdf2-hmac
retention_class: "<approved-retention-policy>"
~~~

Đây là **ví dụ định dạng**, không phải output của một công cụ cụ thể. Manifest không nên chứa raw password hash, pepper, khóa backup hoặc reset token. Những trường như `snapshot_lsn` cần lấy từ database trong cơ chế backup nhất quán, không tự chế từ timestamp.

## 12. Tính nhất quán snapshot và phục hồi theo thời điểm

Một ứng dụng có nhiều bảng:

~~~text
account_credentials
password_reset_challenges
account_security_state
sessions_or_refresh_tokens
security_events
~~~

Nếu từng bảng được xuất ở **những thời điểm khác nhau** mà không có cơ chế snapshot nhất quán, restore có thể tạo trạng thái mâu thuẫn:

- Hash đã đổi nhưng credential version chưa tăng.
- Reset token đã consumed trong bảng challenge nhưng account còn hash cũ.
- Account đánh dấu reset hoàn tất trong khi password hash chưa commit.
- Session epoch không khớp với credential version.

**Consistent snapshot** hoặc PITR theo cơ chế của database giúp lấy trạng thái transaction phù hợp ở một mốc. Tuy nhiên, tính nhất quán **bên trong database tại mốc cũ** vẫn không bảo đảm trạng thái đó được phép cấp quyền **ở thời điểm hiện tại**.

### RPO và RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian mà tổ chức chấp nhận.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

Ví dụ, một RPO 15 phút **không có nghĩa** được phép hồi sinh mọi password reset, session revocation hoặc force-lock trong 15 phút đó. Với thông tin xác thực, phải xác định **ràng buộc an toàn bổ sung**: các sự kiện thu hồi có cần được bảo toàn bất kể RPO của dữ liệu nghiệp vụ hay không?

Một thiết kế có thể chọn **RPO khác nhau cho dữ liệu nghiệp vụ và security control plane**, nhưng phải thật sự có cơ chế bảo đảm, không chỉ ghi trong tài liệu.

## 13. Rủi ro lớn nhất khi restore: hồi sinh mật khẩu đã bị thay

Xét trình tự:

~~~text
Ngày 1:
  backup chứa hash(P_old), credential_version=17

Ngày 3:
  người dùng nhận thấy ATO
  đổi sang P_new, version=18
  thu hồi refresh tokens và tăng security_epoch

Ngày 5:
  sự cố database; đội vận hành restore backup Ngày 1

Nếu auth service dùng snapshot nguyên trạng:
  P_old có thể verify đúng trở lại.
  Các token/reset challenge cũ có thể trở lại hiệu lực.
~~~

Đây là lỗi **rollback của trạng thái bảo mật**, không phải “thuật toán Argon2id bị bẻ”. Salt/work factor vẫn làm việc đúng trên hash được restore; chính **lựa chọn bản ghi cũ** mới gây ra lỗ hổng.

### Ba yêu cầu trước khi mở xác thực

1. **Không sử dụng credential cũ để cấp quyền** nếu đã biết có một phiên bản credential mới hơn hoặc đã có sự kiện thu hồi sau snapshot.
2. **Không kích hoạt lại token/recovery challenge đã dùng hoặc thu hồi**, kể cả khi backup cũ ghi `consumed=false`.
3. **Không chấp nhận phiên cũ** khi security epoch/revocation sau snapshot cần còn hiệu lực.

### Chỉ dùng `credential_version` trong snapshot có đủ không?

**Không.** Nếu chỉ restore database cũ, cả hash lẫn `credential_version` đều lùi về 17. Node xác thực nhìn thấy version 17 và không biết từng tồn tại version 18.

Cần một **nguồn thông tin đáng tin độc lập với snapshot đang khôi phục**, hoặc một quá trình replay/synchronization từ log/sự kiện được bảo toàn ở bên ngoài phạm vi rollback. Nếu không còn bằng chứng tin cậy, ứng dụng phải chọn **giới hạn quyền hoặc buộc recovery/reset**, không giả vờ biết credential cũ vẫn hợp lệ.

## 14. Security-event ledger hoặc high-water mark độc lập

Một mô hình có thể dùng **security-event ledger**, log append-only hoặc một store có failure domain khác để ghi **phiên bản bảo mật cao nhất đã được xác nhận** cho từng account:

~~~text
Credential DB backup (cũ):
  account_id = u-101
  credential_version = 17
  password_hash = hash(P_old)

Independent security authority:
  account_id = u-101
  latest_credential_version = 18
  latest_security_epoch = 24
  reset_tokens_revoked_through = ...
  account_state = RESET_REQUIRED / ACTIVE / DISABLED

Restore guard:
  restored.version < latest_credential_version
  => DO NOT accept restored hash for full authentication
~~~

**Độc lập** ở đây phải mang ý nghĩa thực: ledger/control plane không cùng bị rollback bởi lệnh restore database đó, có quyền quản lý riêng và có khả năng truy vết. Không thể đặt ledger trong **cùng snapshot** rồi gọi nó là nguồn độc lập.

### Một thiết kế đầy đủ hơn phải xét

- **Atomicity khi ghi credential và event:** không được có trường hợp DB commit password mới nhưng ledger vĩnh viễn không biết và vẫn xem phiên bản cũ hợp lệ.
- **Idempotency khi replay:** sự kiện có thể được nhận lại sau sự cố, không được làm trạng thái lùi.
- **Ordering/fencing:** multi-region phải có thứ tự hoặc cơ chế version tin cậy, không lấy timestamp của từng node làm nguồn sự thật duy nhất.
- **Revocation của token:** security epoch phải được các API downstream kiểm tra thực sự.
- **Xóa tài khoản:** event xóa/disable phải được áp dụng sau restore để tránh hồi sinh account.
- **Key version:** pepper và backup encryption keys có thể cần restore riêng theo chính sách.
- **Fail closed:** nếu không thể xác minh trạng thái mới nhất theo bảo đảm bắt buộc, không cấp full session dựa trên hash cũ.

Một mô hình ledger **không tự tạo ra** tính nhất quán nếu việc ghi giữa hai store không được thiết kế đúng. Có thể cần **single authoritative store với WAL/PITR được bảo vệ**, transactional outbox và cơ chế replay có xác nhận, hoặc một control plane mạnh hơn. Chọn kiến trúc phù hợp với RPO, RTO và mức rủi ro.

## 15. Không khôi phục reset token và MFA state một cách mù quáng

Password reset và MFA thường là nguồn rủi ro nặng hơn việc một hash cũ bị restore.

| Đối tượng khôi phục | Rủi ro nếu dùng snapshot cũ | Cách xử lý cần đánh giá |
|---|---|---|
| Password hash | Password đã thu hồi được verify lại | So version/ledger, có thể bắt reset |
| Reset token/challenge | Token từng consumed/revoked thành “unused” | Reconcile event hoặc **vô hiệu hóa toàn bộ token cũ** theo policy |
| Recovery code | Code đã dùng được sử dụng lại | Version/consume ledger hoặc bắt phát code mới |
| TOTP enrollment | Thiết bị đã thu hồi được chấp nhận lại | Reconcile factor state, reenrollment khi không chắc |
| Passkey/WebAuthn credential | Credential đã xóa khỏi account được restore | Kiểm tra nguồn sự thật của enrollment/revocation |
| Email/phone recovery | Kênh cũ do đối thủ kiểm soát được khôi phục | So thay đổi sau snapshot, hạn chế recovery |
| Refresh token/session | Token cũ được server chấp nhận lại | Security epoch, token revocation/rotation |
| Account disabled/locked | Account bị điều tra được mở lại | Reconcile trạng thái khóa/hạn chế truy cập |
| API key/service token | Secret đã rotate quay lại | Thu hồi và đồng bộ với key authority |

**Một chính sách đơn giản trong DR có thể là vô hiệu hóa mọi reset challenge đang tồn tại trong snapshot**, yêu cầu người dùng phát hành thử thách mới sau khi hệ thống an toàn. Đây là một lựa chọn có đánh đổi UX nhưng thường dễ kiểm soát hơn việc khôi phục những token có trạng thái tiêu thụ chưa đáng tin.

Với MFA và passkey, quyết định reenrollment/reset phải theo chính sách tài khoản và mức assurance; không tự động **tắt MFA** vì sự cố restore.

## 16. Quy trình restore an toàn theo từng giai đoạn

### Giai đoạn 0 — Cách ly và kiểm tra bản backup

Đừng mở endpoint login ngay khi DB được restore. Kiểm tra:

1. Artifact đến từ catalog/nguồn được phê duyệt.
2. Chữ ký/manifest và kiểm tra integrity hợp lệ.
3. Khóa giải mã đúng version, có log KMS và quyền được phê duyệt.
4. Backup khớp database/schema và chuỗi WAL/PITR cần thiết.
5. Môi trường phục hồi được cách ly, chưa cấp quyền production.

### Giai đoạn 1 — Phục hồi dữ liệu và schema

- Phục hồi snapshot cùng các log theo một **mốc nhất quán**.
- Kiểm tra integrity/schema migration của bảng credential, challenge, MFA và account state.
- Không tự sửa `algorithm`, `cost` hoặc `salt` chỉ để làm verifier cũ chạy được.
- Xác định các version/policy thực tế trong bản snapshot.

### Giai đoạn 2 — Đối soát trạng thái bảo mật

- Lấy security events/high-water marks từ nguồn đáng tin chưa bị rollback, hoặc replay log có đảm bảo.
- Phát hiện credential trong snapshot **cũ hơn** phiên bản đã commit cuối cùng.
- Vô hiệu/reset những challenge, session, factor state không thể chứng minh còn hợp lệ.
- Áp dụng lại lệnh disable/delete/revocation/force-reset và kênh recovery mới theo nguồn tin cậy.
- Nếu không có cơ sở xác minh, giữ **restricted mode** hoặc yêu cầu reset/reauth phù hợp thay vì cấp quyền dựa trên dữ liệu cũ.

### Giai đoạn 3 — Kiểm thử trong vùng cách ly

Thử với **tài khoản và mật khẩu tổng hợp**, không dùng plaintext người dùng:

- Hash Argon2id/bcrypt/scrypt/PBKDF2 có thể verify theo metadata cũ.
- Mật khẩu cũ đã thu hồi bị từ chối.
- MFA và account state được thực thi.
- Token reset đã consumed không thể replay.
- JWT/refresh token có epoch cũ bị từ chối ở downstream.

### Giai đoạn 4 — Mở dịch vụ có kiểm soát

Chỉ cho traffic xác thực khi security gate đạt tiêu chí, các instance đều có verifier tương thích và cơ chế session revocation còn hiệu lực. Ghi nhận bằng chứng kiểm thử, người phê duyệt và phạm vi còn hạn chế. Không xem “DB đã lên” là bằng chứng “đăng nhập đã an toàn”.

### Giai đoạn 5 — Theo dõi sau restore

Quan sát login failure, rehash migration, recovery volume, KMS errors, token revocation, replica lag và các dấu hiệu account takeover. Theo dõi **không log mật khẩu hoặc raw token**.

## 17. Sơ đồ quyết định restore credential

~~~mermaid
sequenceDiagram
    actor OP as Restore operator
    participant BK as Encrypted backup store
    participant KM as KMS / key authority
    participant DB as Isolated restored DB
    participant SEC as Independent security authority
    participant AUTH as Authentication service

    OP->>BK: Chọn artifact theo catalog
    BK-->>OP: Backup + signed manifest
    OP->>KM: Yêu cầu decrypt được phê duyệt
    KM-->>OP: Quyền giải mã phù hợp
    OP->>DB: Restore snapshot + PITR logs
    OP->>DB: Kiểm tra schema, hash format, integrity
    OP->>SEC: Đọc credential/security high-water marks
    SEC-->>OP: Trạng thái đã commit sau snapshot
    OP->>DB: Reconcile versions, reset tokens, MFA, revocations
    alt Không thể chứng minh trạng thái an toàn
        OP->>AUTH: Giữ restricted / fail closed
        AUTH-->>OP: Không cấp full session từ stale state
    else Gate và kiểm thử thành công
        OP->>AUTH: Mở auth với freshness/epoch enforcement
        AUTH-->>OP: Đã đáp ứng tiêu chí phục hồi
    end
~~~

Đây là **mô hình khái niệm**, không phải hướng dẫn chạy lệnh cho một database cụ thể. Ranh giới thực tế còn phụ thuộc cách triển khai KMS, lưu trữ event và giao thức session.

## 18. Mã giả: kiểm tra an toàn trước khi sử dụng credential phục hồi

Mục tiêu của mã giả là **ngăn stale credential được sử dụng như bằng chứng đăng nhập hiện hành**, không phải viết đầy đủ một hệ thống DR.

~~~text
function evaluateRestoredAccount(accountId, restored, securityAuthority):
    highWater = securityAuthority.getCommittedSecurityState(accountId)

    if highWater is UNAVAILABLE:
        return RESTRICT_AND_REQUIRE_APPROVED_RECOVERY

    if restored.accountWasDeletedButLedgerSaysDeleted(accountId, highWater):
        return DO_NOT_REACTIVATE_ACCOUNT

    if restored.credentialVersion < highWater.latestCredentialVersion:
        # Mật khẩu hash trong snapshot đã được thay sau thời điểm backup.
        # Không thể tái tạo plaintext mới chỉ bằng old hash.
        return RESET_REQUIRED_OR_RECOVER_NEWER_CREDENTIAL

    if restored.securityEpoch < highWater.latestSecurityEpoch:
        return RECONCILE_AND_REVOKE_STALE_SESSIONS

    if not challengeConsumptionStateCanBeProven():
        revokeAllPreRestoreRecoveryChallenges(accountId)

    if not mfaEnrollmentStateCanBeProven(accountId):
        return REQUIRE_APPROVED_FACTOR_RECOVERY

    if not validatedStoredHashFormatAndCost(restored.encodedHash):
        return REQUIRE_APPROVED_RECOVERY

    return ELIGIBLE_FOR_AUTHENTICATION_WITH_CURRENT_POLICY
~~~

**Cảnh báo:** không thể tùy tiện chuyển `RESET_REQUIRED_OR_RECOVER_NEWER_CREDENTIAL` thành “cho đăng nhập bằng hash cũ rồi đổi sau” nếu policy yêu cầu ngăn khai thác password bị thu hồi. Một số tài khoản có thể cần xác minh danh tính qua đường recovery độc lập, đôi khi không thể phục hồi ngay mà vẫn giữ được assurance.

### Cần bảo đảm atomicity của security authority

Nếu credential version 18 đã commit trong primary, nhưng event/ledger mới chỉ tới version 17 rồi sự cố xảy ra, **ledger thiếu thông tin có thể sai theo hướng nguy hiểm**. Phải thiết kế commit/event durability với transaction, log replication có đảm bảo hoặc quy trình reconcile đáng tin. Không dùng một cache bất đồng bộ có thể mất event làm bằng chứng duy nhất rằng phiên bản 17 vẫn an toàn.

## 19. SQL minh họa: version và trạng thái phục hồi

Một schema khái niệm:

~~~sql
-- Cấu trúc minh họa, không phải migration SQL sẵn dùng.
CREATE TABLE account_credentials (
  account_id           BIGINT PRIMARY KEY,
  password_hash        TEXT NOT NULL,
  encoding_policy_id   VARCHAR(64) NOT NULL,
  hash_policy_version  INTEGER NOT NULL,
  credential_version   BIGINT NOT NULL,
  password_changed_at  TIMESTAMP NOT NULL
);

CREATE TABLE account_security_state (
  account_id            BIGINT PRIMARY KEY,
  session_security_epoch BIGINT NOT NULL,
  reset_required        BOOLEAN NOT NULL DEFAULT FALSE,
  account_disabled      BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

Tăng version khi đổi password:

~~~sql
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    hash_policy_version = :new_policy_version,
    encoding_policy_id = :new_encoding_policy_id,
    credential_version = credential_version + 1,
    password_changed_at = :trusted_server_time
WHERE account_id = :account_id
  AND credential_version = :expected_version;
~~~

**Lưu ý:** hai bảng trong ví dụ ở **cùng database** sẽ bị rollback cùng nhau nếu restore snapshot cũ. Vì thế `credential_version`/`session_security_epoch` tại đây **chỉ giúp CAS trong vận hành bình thường**, **không tự ngăn restore rollback**. Cần các bằng chứng security high-water mark **được bảo toàn ngoài phạm vi restore** hoặc sự kiện được replay đáng tin.

### Version không thay thế mật khẩu

Không thể lấy một con số credential version lớn hơn rồi suy ra digest mới. Nếu dữ liệu hash version 18 thực sự mất nhưng ledger chỉ lưu “version cuối = 18”, ứng dụng **không thể tự tính hash của plaintext P_new**. Khi đó cần restore từ bản backup/log mới hơn có credential 18 hoặc **yêu cầu người dùng đặt password mới qua recovery hợp lệ**.

## 20. Mẫu bài thực hành: test restore bằng tài khoản giả

Trong một bài diễn tập, chỉ sử dụng **dữ liệu thử nghiệm**:

~~~text
Account demo:
  T0: hash(P_old), version=5, epoch=8
  T1: backup snapshot
  T2: đổi password thành P_new, version=6, epoch=9
  T3: thu hồi reset token cũ, refresh token cũ
  T4: restore snapshot T1 trong môi trường cô lập

Kỳ vọng:
  - Backup T1 có định dạng và salt/cost hợp lệ.
  - Reconciliation phát hiện restored version 5 < committed version 6.
  - Auth KHÔNG chấp nhận P_old để cấp full session.
  - Token trước T3 KHÔNG hồi sinh khi restore.
  - Nếu khôi phục được credential v6 từ log đáng tin:
       verify(P_new) đúng.
    Nếu không:
       account đi qua recovery/reset phù hợp.
~~~

### Ví dụ Python minh họa hash/verify trước và sau đổi

Đoạn code sau chỉ kiểm tra **hành vi password hashing với dữ liệu giả**, không thay hệ thống DR:

~~~python
from argon2 import PasswordHasher, Type, exceptions

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB; chỉ minh họa
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

demo_old_password = "example-old-password--NOT-REAL"
demo_new_password = "example-new-password--NOT-REAL"

# Bản ghi có thể tồn tại trong snapshot T1.
old_encoded_hash = hasher.hash(demo_old_password)

# Credential được tạo khi thay password ở T2.
new_encoded_hash = hasher.hash(demo_new_password)

assert old_encoded_hash != new_encoded_hash
assert hasher.verify(old_encoded_hash, demo_old_password)
assert hasher.verify(new_encoded_hash, demo_new_password)

try:
    hasher.verify(new_encoded_hash, demo_old_password)
except exceptions.VerifyMismatchError:
    pass
else:
    raise AssertionError("Old password unexpectedly accepted")

# Lưu ý: old_encoded_hash vẫn verify old password.
# Việc từ chối nó sau restore cần đến version/epoch/policy,
# không thể được bảo đảm chỉ bởi thuật toán Argon2id.
~~~

**Đừng chạy test trên mật khẩu người dùng thật hoặc xuất password hashes production vào báo cáo QA.** Test thành công của Argon2id chứng minh dữ liệu KDF được tạo/xác minh đúng; nó **không chứng minh backup được mã hóa đúng hoặc old credential không bị khôi phục trái phép**.

## 21. Sau restore: nâng cấp hash và xử lý legacy

Backup từ nhiều năm trước có thể chứa các hash cũ hơn policy hiện hành. Khi mở xác thực:

1. **Validate format, algorithm và cost** của từng loại record được hỗ trợ.
2. **Không tự đổi trường cost trong hash**; digest cũ không trở thành digest mới khi sửa metadata.
3. Nếu record còn được phép verify, dùng **salt/cost/encoding cũ để verify**.
4. Sau khi người dùng xác minh hợp lệ và đạt MFA/account policy, có thể **rehash từ plaintext vừa nhập đúng** với salt mới.
5. Dùng CAS/credential version để không ghi đè password reset diễn ra đồng thời.
6. Nếu hash cũ không đáng tin hoặc không còn được hỗ trợ, chuyển sang **reset/recovery an toàn**.
7. Không đưa verifier legacy trở lại vĩnh viễn chỉ vì backup quá cũ; có thời hạn và chính sách loại bỏ.

### Khác biệt giữa rehash và đổi plaintext

~~~text
Old: PBKDF2(P, oldSalt, oldIterations)
New: Argon2id(P, newSalt, currentParameters)
~~~

Đây là **rehash của cùng plaintext `P`**. Nếu hash PBKDF2 cũ đã bị lấy từ backup lộ, đối thủ vẫn có thể thử đoán từ bản sao đó. Khi có nguy cơ `P` đã bị biết, cần đánh giá **buộc đặt mật khẩu khác**, MFA và revocation; chỉ tăng KDF không loại bỏ bản sao cũ.

### Pepper key version và legacy restore

Không xóa ngay tất cả key/pepper version cũ nếu vẫn có backup hợp lệ có thể cần phục hồi, **nhưng cũng không giữ key cũ vô thời hạn không kiểm soát**. Cần một kế hoạch gắn retention, key lifecycle, migration và xử lý credential không thể verify sau DR. Key bị lộ hoặc bị thu hồi vì sự cố có thể **không được phép phục hồi** chỉ vì một snapshot cũ cần nó.

## 22. Tác động tới MFA, session và recovery

Trong nhiều hệ thống, backup credential chỉ là một phần nhỏ của hệ thống định danh. Một bản restore có thể ảnh hưởng:

- **MFA enrollment:** yếu tố mới được thêm sau snapshot có thể mất; yếu tố đã thu hồi có thể trở lại.
- **Passkey/WebAuthn:** credential public key/metadata có thể bị khôi phục về trạng thái cũ.
- **Session revocation:** access token/JWT tự chứa có thể tiếp tục hợp lệ nếu downstream không kiểm tra epoch.
- **Refresh token rotation:** token đã dùng hoặc thu hồi có thể trở lại nếu khôi phục trạng thái cũ.
- **Recovery email/phone:** kênh cũ có thể bị đối thủ kiểm soát.
- **Force-reset/account lock:** flag hạn chế đã bật sau backup có thể biến mất.

**MFA không được tự hủy chỉ vì restore DB**, và reset mật khẩu **không tự động vô hiệu** mọi session nếu hệ thống không có cơ chế token/epoch. Chính sách DR phải kiểm tra cả **đường xác thực chính và đường khôi phục**, vì kẻ tấn công thường tận dụng đường yếu hơn.

### Phiên đã phát ra và sự thật lịch sử

Một node đã phát session khi password cũ còn hợp lệ có thể giữ JWT ký đúng cho tới khi hết hạn. Sau restore, nếu hệ thống chỉ nhìn chữ ký, phiên ấy có thể được chấp nhận tiếp. Để bảo đảm revocation, downstream cần kiểm tra **security epoch, token revocation state hoặc một cơ chế được thiết kế tương đương**.

**Khôi phục session store mà không reconcile** có thể khiến phiên cũ được chấp nhận hoặc phiên hợp lệ bị mất, cả hai đều cần kịch bản rõ.

## 23. Đối phó việc lộ backup: khác với disaster recovery

**DR do lỗi phần cứng** và **sự cố lộ backup** không cùng một playbook.

### Nếu chỉ hệ thống bị hỏng, backup chưa bị lộ

Ưu tiên tính toàn vẹn artifact, khôi phục nhất quán, reconciliation trạng thái bảo mật, xác minh KMS/pepper, kiểm thử phiên và mở dịch vụ có kiểm soát.

### Nếu có bằng chứng backup bị truy cập trái phép

1. **Containment:** thu hồi public URL/quyền đọc, ngừng export tự động, lưu bằng chứng truy cập.
2. **Xác định phạm vi:** những backup nào, thời điểm nào, còn key decrypt có bị truy cập không, có bản sao tải về hay không.
3. **Phân loại dữ liệu:** salted hash/KDF params, pepper, recovery secrets, session tokens, PII, dữ liệu nghiệp vụ.
4. **Đánh giá rủi ro cracking:** thuật toán, cost, salt, tuổi credential, mức độ mạnh của password và thời gian đối thủ có bản sao.
5. **Thực hiện biện pháp:** chặn đường rò, rotate khóa/API token/pepper khi cần, đánh giá forced password reset, MFA và session revocation.
6. **Thông báo và tuân thủ:** theo nghĩa vụ áp dụng và bằng chứng; không nói “toàn bộ password plaintext đã lộ” chỉ vì thấy password hash.
7. **Khắc phục nguyên nhân:** IAM, KMS policy, object access, retention, pipeline và việc chia sẻ dump.
8. **Theo dõi hậu sự cố:** login bất thường, credential stuffing, key use, download log và reset abuse.

### Phân biệt ba mức sự cố

| Bằng chứng | Điều có thể kết luận | Hướng hành động |
|---|---|---|
| **Chỉ encrypted backup object bị sao chép**, key vẫn được bảo vệ theo bằng chứng | Có rủi ro dữ liệu nếu encryption/key bị phá về sau | Kiểm tra encryption/key/IAM, phạm vi, sự cố và nghĩa vụ |
| **Backup plaintext hoặc được giải mã bị lộ**, chứa salted password hashes | Đối thủ có thể thử đoán ngoại tuyến | Đánh giá KDF/cost/mật khẩu, rotation theo rủi ro, MFA |
| **Backup cùng khóa/pepper/token còn hiệu lực bị lộ** | Có thể có đường khai thác trực tiếp hoặc tăng khả năng cracking | Rotate/revoke theo loại secret, bảo vệ tài khoản và điều tra sâu |

Không có kết luận “mã hóa backup nên chắc chắn không sao” khi chưa biết key có bị lộ. Nhưng cũng không được khẳng định **mọi plaintext password đã bị lấy** chỉ từ thông tin “backup chứa password hash”.

## 24. Backup ở staging, CI và kênh hỗ trợ

Một lỗi phổ biến là bảo vệ backup trong production nhưng tạo **bản sao test ít được bảo vệ hơn**:

~~~text
Production DB:
  IAM chặt, encrypted backup, retention đúng

Developer staging:
  full production SQL dump
  truy cập bởi nhiều người
  được đính kèm vào ticket hoặc đưa lên laptop
~~~

Đây vẫn là bản sao dữ liệu credential thật. Nếu lộ, đối thủ có thể thử hash ngoại tuyến dù staging không có kết nối production.

**Ưu tiên dữ liệu tổng hợp** khi test schema, KDF và restore. Nếu có lý do đặc biệt cần dữ liệu thật, phải có phê duyệt, quyền tương đương mức nhạy cảm và cơ chế loại bỏ field khi có thể. Việc chỉ thay email/username mà **giữ nguyên password hash production** không loại bỏ rủi ro dò đoán mật khẩu.

### Làm sạch dữ liệu thử nghiệm

Một bộ fixture cho DR có thể sinh credential Argon2id/bcrypt/scrypt/PBKDF2 từ **mật khẩu giả** và cố tình đưa vài record legacy để kiểm thử migration. Không cần sao chép mật khẩu/hash của người dùng thực chỉ để kiểm tra code verify hoặc quá trình restore.

## 25. Quan sát và kiểm toán backup mà không lộ credential

| Metric/sự kiện | Mục đích | Không được ghi |
|---|---|---|
| Backup job succeeded/failed | Theo dõi tính sẵn sàng | Raw data của bảng credential |
| Backup age và last restorable point | Kiểm tra RPO | Password hashes chi tiết |
| Restore drill duration | Đo RTO thực tế | Reset token thật hoặc plaintext |
| Encryption/key version | Theo dõi khả năng decrypt | Raw KMS/pepper key |
| Backup integrity result | Phát hiện artifact hỏng/sửa | Secret trong payload |
| IAM access/decrypt audit | Điều tra ai đã đọc artifact | Nội dung người dùng |
| Restored credential version conflicts | Phát hiện stale state | Password của tài khoản |
| Reconciliation pending count | Xác định account cần recovery | Raw token/challenge |
| Immutable retention status | Kiểm tra chống xóa | Thông tin không cần thiết |
| Backup/KDF algorithm distribution | Ước lượng rủi ro legacy | Export toàn bộ hashes vào analytics |

**Không dùng toàn bộ encoded password hash làm label metric hoặc correlation ID.** Hash vẫn nhạy cảm vì có thể được dùng để đoán mật khẩu ngoại tuyến; telemetry nên giới hạn thuật toán, cost band, policy version và số liệu tổng hợp.

### Đừng nhầm checksum với bí mật

Một hash checksum của file backup dùng để phát hiện lỗi truyền hoặc sai dữ liệu **không tự cung cấp bảo mật**. Để chống sửa đổi bởi đối thủ có thể thay cả file và checksum, cần cơ chế xác thực integrity với khóa/chữ ký và trust boundary đúng, hoặc dịch vụ storage/backup bảo đảm được mức đó.

## 26. Mười hai tình huống thực hành

### A — Bucket chứa SQL dump để public

Một job tự động xuất bảng `account_credentials` dưới dạng SQL dump, ghi vào bucket mà ai biết URL cũng tải được. Database có Argon2id và salt riêng.

**Phân tích:** Argon2id làm việc đoán mật khẩu ngoại tuyến tốn tài nguyên nhưng **không xóa rủi ro bản backup bị lộ**. Thu hồi public access, điều tra tải về, đánh giá mức độ dữ liệu/thuật toán, bảo vệ đường export và thực hiện ứng phó theo bằng chứng.

### B — Encrypted backup và key cùng thư mục

Đội vận hành mã hóa backup nhưng lưu file chứa raw encryption key trong cùng thư mục, cùng quyền đọc.

**Phân tích:** Ai đọc được cả hai có thể giải mã. Tách khóa bằng KMS/envelope encryption, quyền decrypt độc lập và kiểm thử DR key recovery. Không coi base64 hoặc đổi tên key là kiểm soát.

### C — Restore làm mật khẩu cũ hoạt động trở lại

Người dùng đổi từ `P_old` sang `P_new` sau sự cố. Một ngày sau hệ thống restore backup cũ và `P_old` đăng nhập lại được.

**Phân tích:** Lỗi freshness/authorization. Restore cần security-event reconciliation hoặc buộc recovery khi không thể chứng minh credential còn hiệu lực, thay vì mở login ngay khi DB restore xong.

### D — Old reset token trở thành unused

Một reset token từng được tiêu thụ nhưng backup cũ có `consumed_at=NULL`. Sau restore, link cũ có thể được gửi lại và dùng lần nữa.

**Phân tích:** Cần high-water/revocation hoặc vô hiệu toàn bộ challenge được restore theo chính sách; kiểm tra TTL/single-use ở commit, không tin snapshot cũ.

### E — DB backup còn nhưng pepper đã bị xóa

DB có salted hash và metadata pepper version 3. Sau thảm họa, KMS không còn key 3.

**Phân tích:** Không thể verify những hash cần key đó nếu không có đường phục hồi được thiết kế. Cần DR key lifecycle độc lập và có thể buộc reset an toàn; không đặt raw pepper vào backup DB để giải quyết đơn giản.

### F — Bản backup cũ chứa bcrypt cost thấp

Database hiện tại đã chuyển sang Argon2id, nhưng bản snapshot từ vài tháng trước vẫn có bcrypt cost thấp.

**Phân tích:** Backup cũ cần mã hóa/IAM/retention nghiêm túc. Khi restore, không được coi nó đã đạt policy hiện hành; dùng legacy verifier có giới hạn hoặc yêu cầu reset, rehash chỉ từ plaintext hợp lệ.

### G — Delete account được phục hồi ngoài ý muốn

Người dùng đã đóng tài khoản và dữ liệu chính bị xóa. Restore backup trước thời điểm xóa đưa account trở lại.

**Phân tích:** Cần ledger/tombstone deletion hoặc quy trình post-restore reconciliation; phân biệt nghĩa vụ retention với quyền kích hoạt tài khoản. Không được tự cấp login chỉ vì dữ liệu tồn tại trong snapshot.

### H — Object storage immutable nhưng key bị phá

Backup không thể bị xóa trong 90 ngày, nhưng một tài khoản vận hành có thể hủy mọi key giải mã trước hạn.

**Phân tích:** Immutability của object chưa bảo đảm recoverability; key lifecycle và quyền hủy khóa là failure domain riêng. Có thể cần approval, key recovery và diễn tập.

### I — Snapshot từ staging bị tải về laptop

Một kỹ sư dùng bản copy production (bao gồm password hash) để thử upgrade schema, rồi đưa file lên ổ đồng bộ cá nhân.

**Phân tích:** Đó là một bản backup dữ liệu credential trong miền tin cậy yếu. Dùng dữ liệu tổng hợp hoặc môi trường được phê duyệt có quyền và retention; xóa/kiểm kê bản sao phát sinh.

### J — Restore đồng thời ở hai region

Region East và West cùng nhận lại các bản backup khác thời điểm, rồi cùng cấp quyền login.

**Phân tích:** Credential có thể bị split-brain và epoch lệch. Cần authoritative writer/fencing/quorum hoặc mô hình điều phối tương đương; không dùng last-write-wins theo timestamp node để quyết định password nào có hiệu lực.

### K — Backup báo thành công nhưng chưa restore thử

Dashboard hiển thị 100% backup success, nhưng ngày xảy ra sự cố, đội vận hành không có quyền KMS decrypt hoặc thiếu WAL cho PITR.

**Phân tích:** Backup success **không bằng restore readiness**. Phải kiểm thử giải mã, schema, chuỗi log, reconciliation và RTO/RPO thực tế trong môi trường cách ly.

### L — MFA bị vô hiệu sau restore

Tài khoản bật MFA từ tuần trước, nhưng snapshot cũ khôi phục trạng thái MFA disabled. Auth service cho đăng nhập chỉ bằng password.

**Phân tích:** Cần reconcile MFA enrollment/security policy với nguồn đáng tin; khi không chắc, hạn chế đăng nhập đầy đủ và dùng recovery có assurance phù hợp. Không được coi snapshot cũ là quyền tự động bỏ MFA.

## 27. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Full backup chứa credential | Có đủ encoded hash, salt/cost và metadata, không chứa plaintext |
| Tạo backup sau đổi mật khẩu | Có thể khôi phục credential mới theo restore point đúng |
| Logical dump/export | Được mã hóa hoặc bảo vệ tương xứng, không public |
| Backup incremental/WAL | Có trong catalog và được bảo vệ cùng mức nhạy cảm |
| Volume snapshot chứa file tạm | Được phân loại/kiểm tra để không lộ secret ngoài kế hoạch |
| Backup object bị truy cập trái phép | IAM/encryption/audit bảo vệ hoặc hỗ trợ điều tra |
| Quyền read object nhưng không decrypt | Không tự lấy được plaintext backup nếu thiết kế tách quyền |
| Quyền backup operator | Không tự được restore production hoặc xem raw key |
| Rotate backup encryption key | Backup theo key version cũ vẫn có kế hoạch khôi phục được phép |
| KMS không sẵn có khi DR | Không bỏ encryption/pepper, có runbook xử lý |
| Hủy key hoặc revoke key không có phê duyệt | Bị giới hạn theo quyền và quy trình |
| Snapshot immutable hết thời hạn | Không thể bị sửa/xóa trái phép trước retention |
| Restore artifact hỏng hoặc manifest sai | Bị từ chối trước khi phục vụ xác thực |
| Restore thiếu WAL hoặc schema không tương thích | Không tuyên bố DR hoàn tất |
| Password hash Argon2id từ backup | Verify đúng theo salt/m/t/p lưu |
| Password hash bcrypt/scrypt/PBKDF2 legacy | Verifier có giới hạn/cost bounds hoặc recovery có kiểm soát |
| Metadata cost bị sửa cực lớn | Không làm backend cấp phát RAM/CPU bất thường |
| Salt public nằm trong backup | Không bị đối xử như pepper; vẫn bảo vệ backup tổng thể |
| Tạo hash mới sau restore | Salt CSPRNG mới và policy KDF hiện hành |
| Verify hash đã lưu | Không sinh salt mới trong bước verify |
| Rehash old digest không có plaintext | Không được tính là migration chuẩn |
| Restore trước khi người dùng đổi password | Credential version cũ bị phát hiện, không cấp full session |
| Ledger/high-water mark cũng bị rollback | Cơ chế test phát hiện thiếu nguồn độc lập, fail closed |
| Event commit thất lạc khỏi ledger | Diễn tập consistency/handoff, không suy event async luôn đủ |
| Restore reset token đã consumed | Token không thể replay |
| Restore recovery code đã dùng | Không hồi sinh code |
| Restore MFA enrollment trước khi thay yếu tố | Không phục hồi yếu tố đã thu hồi như còn hợp lệ |
| Restore trạng thái account đã xóa/disable | Không mở tài khoản ngoài ý muốn |
| Session/JWT có epoch cũ | Bị từ chối theo revocation policy tại downstream |
| Access token ký hợp lệ nhưng đã bị thu hồi | Không chỉ dựa signature để bỏ qua state nếu policy cần revoke |
| Restore xong nhưng chưa reconciliation | Auth service vẫn hạn chế quyền/không cấp full session |
| Multi-region restore có hai bản credential | Authoritative writer/fencing tránh split-brain |
| Retention old backup chứa hash cũ | Có policy bảo vệ và xử lý vòng đời |
| Data deletion sau restore | Tombstone/reconciliation giữ hiệu lực xóa theo policy |
| Staging restore | Dùng dữ liệu giả; không xuất production hash tới môi trường yếu |
| Audit decrypt/download/restore | Ghi sự kiện cần thiết, không ghi password/hash đầy đủ |
| KDF/API verify sau restore | Vẫn có rate limit, MFA, input bounds và KDF concurrency |
| Backup integrity checksum | Không nhầm checksum công khai với authenticated integrity |
| RTO/RPO trong diễn tập | Đo được, kèm điều kiện security freshness |
| Phản ứng backup bị lộ | Có containment, scope, rotation/revocation và thông báo phù hợp |

**Kiểm thử cần dùng tài khoản và credential tổng hợp**, không yêu cầu người dùng gửi mật khẩu thật. Việc một test restore thành công chỉ đo đúng môi trường/thời điểm thử; cần lặp lại định kỳ sau thay đổi schema, KDF, KMS, session service hoặc chính sách retention.

## 28. Checklist triển khai và vận hành

- [ ] Chỉ sao lưu **password hash một chiều và metadata cần thiết**, không lưu plaintext password.
- [ ] Mọi credential mới dùng Argon2id/bcrypt/scrypt/PBKDF2 phù hợp, salt CSPRNG riêng và work factor đã benchmark.
- [ ] Backup giữ đủ algorithm/cost/salt/digest, encodingPolicyId và credential version để verify đúng.
- [ ] Có inventory full/incremental/PITR/WAL/snapshot/export và các kho có thể chứa credential.
- [ ] Phân biệt replica với backup có khả năng khôi phục trước sự cố.
- [ ] Backup được mã hóa at rest và in transit bằng cơ chế được phê duyệt.
- [ ] Khóa giải mã được quản lý riêng, có version/rotation/audit và quy trình DR.
- [ ] Không lưu raw backup key/pepper cùng file dump hoặc cấp decrypt rộng không cần thiết.
- [ ] IAM phân tách tạo backup, đọc object, decrypt, restore và quản trị khóa.
- [ ] Có phê duyệt/audit cho thao tác restore có khả năng thay đổi credential production.
- [ ] Kho backup có retention hữu hạn, bảo vệ chống xóa/sửa và failure domain tách khỏi production.
- [ ] Có backup offsite hoặc độc lập phù hợp và kiểm thử quyền/khả năng giải mã.
- [ ] Không lưu bản sao SQL dump chứa hash production trong CI logs, ticket, laptop hoặc staging thiếu bảo vệ.
- [ ] Manifest/metadata backup có kiểm tra integrity và schema/PITR position đáng tin.
- [ ] Có tiêu chí RPO/RTO **và** tiêu chí freshness/security-state riêng.
- [ ] Trước khi mở auth sau restore, đã kiểm tra trạng thái credential không cũ hơn sự kiện đã commit.
- [ ] Có security-event ledger/log/high-water mark **thực sự không bị rollback cùng snapshot**, hoặc quy trình hạn chế quyền khi thiếu bằng chứng.
- [ ] Giao thức ghi credential và security event không để mất sự kiện đã commit ngoài khả năng phát hiện.
- [ ] Không tin `credential_version` được restore từ cùng snapshot là đủ chứng minh “mới nhất”.
- [ ] Reset token/recovery code đã dùng hoặc thu hồi không thể hồi sinh sau restore.
- [ ] MFA enrollment, passkey, recovery email và account disable/delete được reconcile.
- [ ] Session/security epoch được mọi downstream API thực thi theo policy.
- [ ] Không cấp full session khi trạng thái bảo mật còn chưa được xác minh.
- [ ] Legacy KDF từ backup có verifier phù hợp/giới hạn, có lộ trình nâng cấp và reset an toàn.
- [ ] Không rehash từ old hash như plaintext; rehash chỉ từ mật khẩu hợp lệ hoặc password mới sau recovery.
- [ ] Có kế hoạch khi pepper/KMS key cũ không thể hoặc không được phép khôi phục.
- [ ] Đã phân tích backup lịch sử chứa hash cũ sau migration và sau khi thay mật khẩu.
- [ ] Có chính sách xóa/retention và reconciliation account đã bị xóa khi restore.
- [ ] Có runbook sự cố backup bị lộ, phân biệt encrypted object với hash plaintext hoặc key/pepper bị lộ.
- [ ] Có diễn tập restore cách ly với dữ liệu test, validate hash/MFA/session/epoch và RTO/RPO thực tế.
- [ ] Theo dõi backup age, restore drill, encryption status, KMS/decrypt audit và reconciliation failures không lộ secret.

## 29. Bài học rút ra

**Backup password hash** là một bài toán đồng thời về **mật mã, vận hành và tính nhất quán của quyền truy cập**. Password hash một chiều có salt và work factor mạnh là lớp phòng thủ khi đối thủ có được dữ liệu credential; backup encryption, quản lý khóa, quyền hạn chế và retention giảm khả năng đối thủ tiếp cận dữ liệu ấy. Nhưng **một bản backup hợp lệ không nhất thiết là trạng thái xác thực hợp lệ để đưa trở lại production**.

Khi một account đã đổi mật khẩu, thu hồi token, bật MFA hoặc bị vô hiệu hóa, **restore snapshot cũ phải bảo toàn hiệu lực những thay đổi bảo mật đã xảy ra sau snapshot**, bằng log/ledger có bảo đảm hoặc quy trình recovery hạn chế khi không đủ bằng chứng. Không thể giải quyết điều đó chỉ bằng salt mới, rehash, checksum hoặc replica.

**Kết luận:** Hãy **mã hóa và phân quyền backup chứa password hash**, quản lý key/pepper tách biệt, kiểm thử tính khôi phục thực tế và bảo vệ các bản backup lịch sử trước nguy cơ dò đoán ngoại tuyến. Khi restore, **không mở quyền xác thực từ credential stale**: phải đối soát credential version, reset challenge, MFA, session revocation và account state với nguồn sự thật có thẩm quyền. **Backup an toàn không chỉ là phục hồi dữ liệu được lưu, mà là phục hồi dữ liệu mà hệ thống vẫn được phép tin tưởng.**
