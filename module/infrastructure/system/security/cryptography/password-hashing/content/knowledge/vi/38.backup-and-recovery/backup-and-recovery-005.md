# Rotation backup: xoay vòng bản sao lưu an toàn cho hệ thống password hashing

## 1. Rotation backup là gì?

**Rotation backup** là chính sách tạo, luân chuyển, giữ lại và loại bỏ các bản sao lưu theo lịch hoặc theo sự kiện, để hệ thống có thể phục hồi sau lỗi, ransomware, xóa nhầm, hỏng dữ liệu hoặc sự cố hạ tầng. Một chu kỳ backup rotation xác định **bản nào được tạo, bản nào được giữ, bản nào chuyển sang kho lưu trữ dài hạn, bản nào hết hạn và cách chứng minh có thể khôi phục**.

Với hệ thống xác thực mật khẩu, backup rotation có ý nghĩa đặc biệt. Database credential thường chứa password hash record, salt, tham số KDF và metadata tài khoản. Dù không lưu password dạng rõ, những record này vẫn có thể bị dùng để **dò đoán ngoại tuyến** nếu bản sao lưu bị đánh cắp. Ngoài ra, hệ thống có thể phụ thuộc pepper, khóa mã hóa backup, khóa ký token, trạng thái MFA, recovery code, audit log và phiên đăng nhập. Khôi phục sai thứ tự có thể làm sống lại mật khẩu cũ, token đã dùng hoặc factor đã bị thu hồi.

Bài **“Rotation backup”** thuộc chương **Backup và khôi phục** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Trong phạm vi này, backup rotation phải bảo vệ **cả credential records lẫn các khóa và trạng thái cần thiết để khôi phục dịch vụ đúng cách**.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **backup rotation**, **key rotation**, **password hash migration** và **session/token rotation**.
- Lập lịch full/incremental backup, PITR, retention, archive và bản sao immutable/offline.
- Bảo vệ backup chứa Argon2id/bcrypt/scrypt/PBKDF2 records bằng mã hóa, phân quyền và kiểm soát bản sao.
- Quản lý quan hệ giữa backup encryption key, KMS/KEK, data encryption key và pepper version.
- Phục hồi database cùng audit events, MFA/recovery state và session policy mà không làm sống lại credential đã bị thu hồi.
- Đặt RPO/RTO, kiểm tra restore, diễn tập mất khóa và xử lý bản backup hết hạn.
- Xây dựng runbook, kiểm thử và bằng chứng cho mỗi chu kỳ backup rotation.

## 2. Bốn loại rotation không được nhầm lẫn

| Hoạt động | Đối tượng được thay đổi | Mục tiêu | Có cần password rõ không? |
| --- | --- | --- | --- |
| **Backup rotation** | Các bản backup, snapshot, archive, media và lịch retention. | Có các điểm phục hồi an toàn, đủ thời gian và có thể kiểm tra. | **Không.** |
| **Backup encryption key rotation** | Khóa mã hóa backup hoặc khóa bọc DEK (KEK). | Giảm thời gian sử dụng khóa, xử lý compromise và quản lý vòng đời mã hóa. | **Không**, nhưng cần khả năng giải mã bản backup cũ. |
| **Pepper rotation** | Pepper/key version dùng trong thiết kế password verifier có pepper. | Thay khóa bí mật bổ sung bảo vệ password hash. | **Thường cần password gốc** để tạo verifier mới; phụ thuộc kiến trúc. |
| **Password hash migration** | Thuật toán, phiên bản hoặc cost trong credential record. | Nâng Argon2id/scrypt/bcrypt/PBKDF2 profile. | **Có**, thường tại login/đổi/reset password hợp lệ. |
| **Session/token rotation** | Session ID, refresh token, signing key hoặc authentication epoch. | Thu hồi và giới hạn thời gian sống của quyền truy cập. | **Không nhất thiết**, nhưng cần xác thực và policy phiên. |

**Backup rotation không tự động nâng cấp password hash.** Tạo một bản backup mới của database bcrypt cũ vẫn là backup của record bcrypt cũ. Tương tự, xoay khóa mã hóa backup không đồng nghĩa đã xoay pepper, và rehash password không làm bản backup cũ biến mất.

## 3. Vì sao backup credential database vẫn rất nhạy cảm?

Một credential record có thể chứa dạng PHC/MCF hoặc schema tương đương:

- Tên thuật toán và phiên bản, ví dụ Argon2id hoặc bcrypt.
- Tham số memory/time/parallelism hoặc cost/iterations.
- Salt ngẫu nhiên.
- Digest/password verifier.
- Metadata profile, pepper key ID hoặc password version nếu ứng dụng dùng.

**Salt không phải bí mật**, nhưng toàn bộ record vẫn nhạy cảm vì kẻ tấn công có thể lấy record và thử các password ứng viên ngoại tuyến. Việc database chính có quyền truy cập nghiêm ngặt không bảo vệ được bản dump đã được tải xuống laptop, bucket archive hoặc tài khoản backup dùng chung.

Các loại dữ liệu liên quan cũng cần được phân loại:

| Dữ liệu trong hoặc cạnh hệ thống xác thực | Mức nhạy cảm | Lưu ý backup |
| --- | --- | --- |
| Password hash record Argon2id/bcrypt/scrypt/PBKDF2 | **Cao** | Mã hóa backup, giới hạn người đọc và retention. |
| Salt và KDF parameters | Không phải bí mật độc lập, nhưng thuộc credential record | Không tách khỏi record rồi công khai; bảo vệ bản ghi tổng thể. |
| Pepper hoặc HMAC key | **Bí mật cấp hệ thống** | Không lưu plaintext cùng backup DB; quản lý riêng qua KMS/HSM/secret manager. |
| Backup encryption key / DEK / KEK | **Bí mật mã hóa** | Có quy trình khôi phục khóa riêng và quyền dual control phù hợp. |
| TOTP seed, recovery codes, reset-token verifier | **Cao** | Backup theo cùng phân loại secret; bảo vệ trạng thái used/revoked. |
| Session signing key, refresh-token verifier | **Cao** | Khôi phục phải phối hợp session revocation và key version. |
| Audit events về password reset, MFA revoke, account lock | Nhạy cảm theo quyền riêng tư và an ninh | Cần integrity, retention và khả năng replay/reconcile. |
| Log ứng dụng | Có thể chứa bí mật nếu cấu hình sai | Không giả định log đã sạch; kiểm tra policy trước khi archive. |
| User profile và dữ liệu định danh | Nhạy cảm theo chính sách dữ liệu | Phân quyền, mã hóa và retention theo mục đích. |

**Backup chứa password hash không phải backup “vô hại” chỉ vì hệ thống không lưu plaintext.** Hãy áp dụng kiểm soát tương xứng với dữ liệu credential.

## 4. Mô hình 3-2-1-1-0 và các lớp bảo vệ backup

Một cách diễn đạt phổ biến cho chiến lược backup là:

- **3 bản dữ liệu:** dữ liệu production và ít nhất hai bản sao.
- **2 loại phương tiện hoặc miền lưu trữ khác nhau:** tránh một lỗi làm mất tất cả bản sao.
- **1 bản ở vị trí tách biệt/off-site:** giảm rủi ro sự cố tại một địa điểm.
- **1 bản offline hoặc immutable:** hạn chế ransomware và xóa trái phép.
- **0 lỗi chưa được phát hiện trong kiểm tra khôi phục:** backup phải được kiểm tra tính toàn vẹn và phục hồi, không chỉ kiểm tra job báo thành công.

Đây là **mô hình tham khảo**, không phải quy tắc bắt buộc giống nhau cho mọi tổ chức. Một hệ thống cloud có thể dùng nhiều account/region và immutable object storage thay cho băng từ offline, nhưng cần chứng minh các miền lỗi và quyền quản trị thực sự tách biệt.

### Sơ đồ kiến trúc khái quát

~~~mermaid
flowchart TD
    A["Production credential DB"] --> B["Snapshot / full + incremental / WAL"]
    B --> C["Encrypt with backup data key"]
    C --> D["Primary backup vault"]
    C --> E["Separate account / region"]
    C --> F["Immutable or offline copy"]
    G["KMS/HSM key hierarchy"] --> C
    H["Backup catalog + manifest"] --> D
    H --> E
    H --> F
    D --> I["Restore test in isolated environment"]
    E --> I
    F --> I
    I --> J["Integrity + credential + auth-flow validation"]
~~~

### Không đặt mọi bản sao trong cùng một trust boundary

Nếu production administrator có quyền xóa database, backup, KMS key và audit logs bằng cùng một tài khoản, ransomware hoặc tài khoản quản trị bị chiếm có thể phá hủy tất cả. Cần xem xét:

- Tách backup account/project/subscription khỏi production.
- Quyền tạo backup khác quyền xóa hoặc thay đổi retention.
- Immutable retention/Object Lock có bảo vệ trước cả người quản trị thông thường.
- Bản sao off-site/offline có credentials và đường truy cập riêng.
- MFA mạnh, approval nhiều người và audit cho hành động xóa/restore.
- Bản backup không được tự động mount vào production như ổ đĩa có quyền ghi.

## 5. Lập lịch backup rotation và retention

Không có một lịch backup duy nhất phù hợp mọi hệ thống. Lịch phải xuất phát từ **RPO**, **RTO**, tốc độ thay đổi dữ liệu, chi phí, yêu cầu pháp lý và khả năng phục hồi thực tế.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về trạng thái hoạt động.
- **Retention:** thời gian giữ từng bản backup hoặc lớp archive.
- **Expiration/deletion:** thời điểm bản backup hết hiệu lực và được xóa theo policy.
- **Legal hold:** ngoại lệ giữ dữ liệu theo nghĩa vụ pháp lý/điều tra đã được phê duyệt.

### Ví dụ lịch minh họa

| Loại bản sao | Lịch minh họa | Retention minh họa | Mục đích |
| --- | --- | --- | --- |
| Transaction log/WAL/binlog | Liên tục hoặc theo chu kỳ ngắn | Đủ để đáp ứng RPO | Point-in-time recovery. |
| Incremental backup | Hàng ngày | 14–30 ngày | Khôi phục nhanh tới điểm gần đây. |
| Full backup | Hàng tuần | 4–8 tuần | Điểm khôi phục độc lập theo chu kỳ. |
| Archive backup | Hàng tháng | Theo yêu cầu dữ liệu/pháp lý | Phục hồi dài hạn hoặc audit. |
| Immutable copy | Theo mỗi chu kỳ backup quan trọng | Theo chính sách chống ransomware | Bảo vệ trước xóa/ghi đè. |

Các mốc trên **chỉ là ví dụ để thiết kế**, không phải khuyến nghị retention chung. Với credential database, lưu quá lâu làm tăng thời gian kẻ tấn công có thể lấy được các hash yếu cũ; lưu quá ngắn có thể không đáp ứng điều tra, pháp lý hoặc khôi phục. Chủ sở hữu dữ liệu và security/legal cần phê duyệt thời hạn.

### Lập lịch phải tính cả dependency

Một bản backup database có thể không đủ nếu để phục hồi dịch vụ cần thêm:

- Schema/version ứng dụng tương thích.
- KMS key hoặc phiên bản khóa có thể giải mã backup.
- Pepper key ID và đường truy cập key version còn hợp lệ.
- Audit events phát sinh sau thời điểm snapshot.
- Trạng thái MFA, recovery code, session và authentication epoch.
- Cấu hình KDF writer/reader và allowlist legacy.
- DNS, certificates, network policy, secret manager permissions.
- Runbook và danh sách người có quyền phê duyệt restore.

Hãy ghi các dependency này trong **backup catalog/restore manifest**. Không đưa giá trị bí mật vào manifest.

## 6. Backup consistency: snapshot phải phản ánh một trạng thái có thể phục hồi

Hệ thống xác thực thường có nhiều kho dữ liệu. Nếu snapshot credential DB tại thời điểm A, audit log tại thời điểm B, MFA store tại thời điểm C và session state tại thời điểm D, việc phục hồi từng phần có thể tạo ra một trạng thái không nhất quán.

Ví dụ:

1. Người dùng đổi password lúc 10:05.
2. Credential DB có hash mới và password version mới.
3. Session store thu hồi refresh token cũ.
4. MFA store cập nhật factor sau khi người dùng thay thiết bị.
5. Backup credential DB lấy ở 10:00 nhưng backup MFA/session lấy ở 10:10.

Sau restore, database có thể trở về password cũ trong khi session/factor phản ánh trạng thái mới. Đây không chỉ là lỗi dữ liệu; nó có thể tạo ra **đường xác thực không đúng với lịch sử người dùng**.

### Chọn chiến lược nhất quán

| Cách backup | Đặc điểm | Điều cần kiểm soát |
| --- | --- | --- |
| Database-native snapshot/backup | Có cơ chế nhất quán theo transaction của DB. | Phiên bản DB, transaction/WAL và thời điểm snapshot. |
| Point-in-time recovery (PITR) | Phục hồi từ base backup rồi phát lại transaction log đến một mốc. | Tính liên tục của WAL/binlog, timeline và target timestamp. |
| Snapshot nhiều datastore | Chụp nhiều dịch vụ trong một khoảng thời gian. | Không mặc nhiên atomic xuyên hệ thống; cần event reconciliation. |
| Backup theo event log | Khôi phục snapshot rồi áp dụng sự kiện sau snapshot. | Event phải bền vững, có thứ tự/version và khả năng replay idempotent. |
| Export ứng dụng | Lưu dữ liệu qua API/exporter. | Phải đảm bảo không bỏ sót record, metadata và ràng buộc giao dịch. |

**Không giả định snapshot đồng thời ở nhiều dịch vụ là một giao dịch toàn cục.** Nếu kiến trúc cần phục hồi xuyên nhiều kho, thiết kế một mốc nhất quán hoặc một quy trình reconcile rõ ràng.

## 7. Backup encryption: mã hóa bản sao và quản lý khóa

Backup của credential database cần được mã hóa trong quá trình truyền và khi lưu trữ. Một mô hình thường gặp là **envelope encryption**:

1. Tạo một **data encryption key (DEK)** cho bản backup hoặc nhóm backup.
2. Mã hóa dữ liệu backup bằng DEK với thuật toán AEAD phù hợp.
3. Dùng **key encryption key (KEK)** được quản lý trong KMS/HSM để bọc (wrap) DEK.
4. Lưu ciphertext, wrapped DEK, key ID/version và metadata không bí mật trong manifest.
5. Khi restore, người được cấp quyền dùng KMS/HSM để unwrap DEK rồi giải mã backup.

~~~mermaid
flowchart TD
    A["Credential DB snapshot"] --> B["Backup encryption process"]
    C["DEK riêng cho backup"] --> B
    B --> D["Encrypted backup object"]
    E["KMS/HSM KEK version"] --> F["Wrap DEK"]
    C --> F
    F --> G["Wrapped DEK + key ID/version"]
    D --> H["Backup vault + manifest"]
    G --> H
    H --> I["Authorized restore workflow"]
    I --> J["KMS unwrap with approval"]
    J --> K["Decrypt and validate in isolation"]
~~~

### Điều không được làm

- Không lưu plaintext DEK/KEK trong cùng bucket, database dump hoặc file manifest.
- Không hard-code key vào script backup, container image, repository hay CI variables không được bảo vệ.
- Không dùng cùng một khóa cho backup encryption, pepper, session signing và các mục đích khác chỉ để giảm số lượng khóa.
- Không cho tài khoản backup writer quyền đọc pepper nếu nó chỉ cần mã hóa ciphertext.
- Không log plaintext key, wrapped secret response hoặc lệnh chứa khóa.
- Không mặc định KMS key “có sẵn mãi mãi”; key disable, deletion schedule, region outage hoặc policy thay đổi có thể làm backup không giải mã được.

**Mã hóa backup không thay thế quyền truy cập và tính toàn vẹn.** Cần kiểm tra checksum/signature/manifest, xác thực nguồn backup, chống thay thế bản sao và kiểm soát ai được phép restore vào production.

## 8. Phân biệt backup encryption key rotation và backup rotation

Đây là hai quy trình có liên quan nhưng độc lập.

| Việc thay đổi | Ví dụ | Ảnh hưởng đến bản backup đã tồn tại |
| --- | --- | --- |
| **Backup rotation** | Tạo full backup mới, hết hạn bản cũ theo retention. | Thêm/bỏ các bản sao theo lịch. |
| **KEK rotation** | Chuyển từ KMS key version K1 sang K2 để bọc DEK. | Bản cũ có thể vẫn cần K1 để unwrap DEK, trừ khi DEK được rewrap. |
| **DEK rotation** | Tạo data key mới cho backup tiếp theo hoặc mã hóa lại dữ liệu. | Ciphertext cũ vẫn cần DEK cũ hoặc một quy trình chuyển đổi. |
| **Re-encryption/rewrap** | Giải mã/giữ DEK và bọc lại bằng KEK mới, hoặc mã hóa lại backup. | Phải kiểm tra khả năng giải mã và integrity sau chuyển đổi. |
| **Retention expiration** | Xóa bản backup đã hết hạn. | Có thể là điều kiện để ngừng giữ key version cũ nếu không còn dữ liệu nào cần key đó. |

### Ví dụ vòng đời key

Giả sử các backup tháng 1–3 dùng DEK được bọc bởi KEK version K1; từ tháng 4, backup mới dùng K2.

- Nếu backup cũ **chưa rewrap**, restore vẫn cần K1.
- Nếu K1 bị disable hoặc destroy trước khi các bản cũ hết retention, tổ chức có thể **mất khả năng giải mã backup**.
- Có thể rewrap DEK cũ sang K2 nếu KMS/kiến trúc hỗ trợ, nhưng phải kiểm thử và cập nhật manifest.
- Một số KMS quản lý version nội bộ và không cho export key material. Khi đó, cần bảo đảm key version cũ vẫn có thể được dùng theo policy, hoặc thực hiện quy trình re-encryption/rewrap được nhà cung cấp hỗ trợ.
- Không xóa key chỉ vì đã tạo một key mới; phải đối chiếu **mọi bản backup, replica, archive và legal hold** còn phụ thuộc vào key đó.

### Key lifecycle matrix

| Key | Dùng để | Backup/recovery cần gì? | Khi rotate |
| --- | --- | --- | --- |
| Backup KEK | Bọc DEK | Giữ quyền unwrap cho mọi bản còn retention hoặc rewrap trước. | Tạo version mới, kiểm thử restore cũ/mới. |
| Backup DEK | Mã hóa một backup hoặc nhóm backup | Lưu wrapped DEK và metadata bên cạnh ciphertext theo thiết kế. | Dùng DEK mới cho bản backup mới; xử lý bản cũ theo retention. |
| Pepper | Bổ sung bảo vệ verifier | Key version cũ có thể cần để verify credential legacy. | Rehash theo login/đổi password hoặc quy trình rotate riêng. |
| Session signing key | Ký token/phiên | Quyết định token nào còn hợp lệ sau restore. | Key ID, thời gian overlap, revoke và session epoch. |
| TOTP encryption key (nếu mã hóa seed at rest) | Bảo vệ seed trong DB | Khôi phục key version có thể giải mã record đã backup. | Re-encrypt seed hoặc giữ version cũ theo migration. |

## 9. Pepper và backup: đừng gộp khóa bí mật vào database dump

Một số kiến trúc sử dụng **pepper** hoặc HMAC key ngoài database để bổ sung lớp bảo vệ password verifier. Ví dụ, ứng dụng có thể dùng HMAC với pepper sau KDF hoặc một cấu trúc đã được thư viện/thiết kế bảo mật phê duyệt. Cách triển khai cụ thể quyết định cách verify và rotate; không tự nối chuỗi pepper vào password mà không có thiết kế rõ.

### Backup phải giữ được khả năng xác minh mà không lộ pepper

- Credential database backup có thể lưu **pepper_key_id/version** nếu kiến trúc cần.
- Pepper material được quản lý riêng trong KMS/HSM/secret manager; **không đính kèm plaintext pepper vào DB backup**.
- Quy trình disaster recovery phải xác minh service identity có thể truy cập key version phù hợp.
- Nếu KMS/HSM có replication/backup riêng, kiểm tra RPO/RTO, quyền khôi phục, vùng dự phòng và người phê duyệt.
- Không copy pepper vào bucket backup cùng quyền truy cập rộng chỉ vì muốn “đảm bảo đủ file”.
- Nếu key không exportable, phải có kế hoạch phục hồi qua KMS/HSM hoặc nhà cung cấp, không tự tạo một pepper mới rồi kỳ vọng hash cũ verify được.

### Pepper rotation khác backup rotation

Nếu credential record cũ gắn với pepper version K1, tạo K2 **không tự làm record cũ sử dụng K2**. Tùy thiết kế, verifier cần K1 cho tới khi record được chuyển đổi. Nếu K1 bị mất trước khi chuyển đổi, người dùng có thể không đăng nhập được bằng password đúng.

Rehash on login có thể giúp chuyển record khi người dùng cung cấp password gốc hợp lệ. Tuy nhiên, tài khoản không hoạt động có thể chưa chuyển. Cần lựa chọn giữa giữ key legacy có kiểm soát, yêu cầu reset/recovery cho nhóm còn lại hoặc một quy trình chuyển đổi được thiết kế riêng. **Không xóa K1 chỉ vì backup key K2 đã được rotate.**

## 10. Restore có thể làm sống lại mật khẩu cũ và trạng thái đã bị thu hồi

Đây là rủi ro đặc thù rất quan trọng của hệ thống xác thực.

Ví dụ:

1. Backup database tại 09:00 lưu hash của password cũ.
2. Người dùng đổi password lúc 10:00; hash mới được lưu.
3. Account bị phát hiện compromise và reset/revoke session lúc 10:15.
4. Sự cố database xảy ra lúc 10:30.
5. Tổ chức restore snapshot 09:00.

Nếu chỉ restore credential DB, hệ thống có thể quay lại **hash password cũ**. Nếu không đối chiếu các sự kiện sau 09:00, password cũ có thể xác thực trở lại. Tương tự, recovery code đã dùng, TOTP time-step đã tiêu thụ, MFA factor bị gỡ, account bị khóa hoặc session đã thu hồi có thể bị khôi phục thành trạng thái cũ.

### Trạng thái cần reconcile sau restore

| Trạng thái | Nguy cơ khi phục hồi snapshot cũ | Kiểm soát cần thiết |
| --- | --- | --- |
| Password hash/password version | Mật khẩu cũ được chấp nhận lại. | Replay audit/event log sau snapshot; reset bắt buộc cho nhóm không thể chứng minh trạng thái mới. |
| Account disabled/compromised | Account đã khóa bị mở lại. | Reconcile trạng thái account và incident actions. |
| Session/refresh token revocation | Token đã thu hồi có thể hoạt động lại nếu state bị rollback. | Tăng authentication epoch, revoke session hoặc rotate signing key theo thiết kế. |
| Pending MFA challenge | Challenge hết hạn hoặc đã hoàn tất có thể xuất hiện lại. | Hủy pending flows trước restore, tạo challenge mới sau khi xác minh. |
| TOTP replay marker | Một mã đã dùng có thể được chấp nhận lại. | Khôi phục marker hoặc tăng MFA epoch/re-enroll theo policy. |
| Recovery/backup code | Code đã dùng có thể trở thành chưa dùng. | Reconcile consume events; nếu không bảo đảm, thu hồi và phát hành bộ mới. |
| Password reset token | Token đã dùng/hết hạn có thể được phục hồi. | Thu hồi token cũ và tạo flow mới. |
| Rate-limit/lockout state | Counter bị reset, cho phép nhiều lượt thử hơn. | Khởi động limiter ở trạng thái bảo thủ và áp dụng source/global limits. |
| Pepper/key version | Verifier cũ không còn key hoặc dùng sai key. | Khôi phục đúng key version, không fallback bỏ pepper. |
| KDF policy | Writer/reader có thể trở về profile yếu hoặc không tương thích. | Áp lại policy hiện hành sau restore; không tin config cũ từ snapshot. |

### Nguồn sự thật sau snapshot

Một quy trình an toàn có thể giữ **audit/event log append-only** hoặc hệ thống ghi nhận thay đổi credential độc lập với snapshot chính. Khi restore:

1. Xác định chính xác thời điểm snapshot/PITR.
2. Thu thập các sự kiện bảo mật đáng tin cậy phát sinh sau mốc đó.
3. Reconcile password reset/change, account disable, MFA factor change, token consume/revoke và incident actions.
4. Kiểm tra thứ tự, version và tính idempotent của từng sự kiện.
5. Không replay event không xác minh được nguồn hoặc thứ tự.
6. Nếu không thể chứng minh trạng thái credential mới nhất, **thu hồi phiên và yêu cầu reset/recovery có kiểm soát** thay vì âm thầm chấp nhận trạng thái cũ.

Audit log dùng để reconcile phải có integrity, quyền ghi/đọc tách biệt, retention đủ và bản backup riêng. Nếu audit event cũng bị rollback hoặc bị kẻ tấn công sửa, nó không thể làm nguồn sự thật đáng tin.

## 11. Khôi phục đồng bộ database, audit, MFA và session

Một thứ tự phục hồi khái quát:

~~~mermaid
flowchart TD
    A["Declare incident + isolate restore environment"] --> B["Select verified backup and timestamp"]
    B --> C["Restore credential DB + schema"]
    C --> D["Restore/recover KMS access and key versions"]
    D --> E["Validate hash format, pepper IDs and integrity"]
    E --> F["Replay trusted audit/security events after snapshot"]
    F --> G["Reconcile account/password/MFA/recovery state"]
    G --> H["Advance auth epoch or revoke stale sessions"]
    H --> I["Initialize conservative rate limits"]
    I --> J["Apply current KDF and security policy"]
    J --> K["Run authentication tests in isolation"]
    K --> L{"Security and integrity checks pass?"}
    L -- "No" --> M["Keep service isolated; investigate or require reset"]
    L -- "Yes" --> N["Controlled traffic restore and monitoring"]
~~~

Đây là thứ tự khái quát; thực tế có thể cần khôi phục KMS access trước khi giải mã DB backup, hoặc cần phục hồi schema/secret manager trước. Runbook phải xác định dependency chính xác.

### Session và token sau restore

Nếu session state nằm trong database/Redis riêng, đừng giả định nó đã đồng bộ với credential DB. Có thể chọn:

- Thu hồi toàn bộ session sau restore và yêu cầu đăng nhập lại.
- Tăng một **global authentication epoch** để token cũ không còn hợp lệ nếu hệ thống kiểm tra epoch.
- Rotate session signing key khi có lý do bảo mật và có kế hoạch xử lý token đang lưu hành.
- Thu hồi refresh tokens/pending MFA/recovery challenges đã tồn tại trước hoặc trong khoảng không chắc chắn.

Không phải mọi restore đều bắt buộc rotate mọi signing key. Quyết định dựa trên **khóa có bị lộ hay không, trạng thái token có thể reconcile được không và thiết kế xác minh session**. Tránh rotate khóa một cách mù quáng khiến mọi dịch vụ không thể xác minh token mới/cũ.

## 12. RPO/RTO cho credential và các dependency

RPO/RTO của password hashing không nên chỉ tính thời gian database. Một dịch vụ có thể khôi phục database trong 30 phút nhưng mất nhiều giờ để khôi phục KMS, pepper, MFA seed hoặc audit state.

| Thành phần | Câu hỏi RPO | Câu hỏi RTO |
| --- | --- | --- |
| Credential database | Chấp nhận mất tối đa bao nhiêu lần đổi password/reset? | Bao lâu để restore và validate hash records? |
| Audit/security event store | Có thể mất các sự kiện revoke/reset sau snapshot không? | Bao lâu để replay/reconcile? |
| KMS/HSM/secret manager | Có thể mất key version hoặc metadata nào? | Bao lâu để khôi phục quyền unwrap/pepper access? |
| MFA state | Có thể mất enrollment/replay/used-code state không? | Bao lâu để khôi phục hoặc buộc re-enrollment an toàn? |
| Session/refresh state | Có thể phục hồi session đã revoke không? | Bao lâu để revoke/advance epoch và cấp lại session? |
| Backup catalog/manifest | Có thể mất thông tin vị trí/key ID/checksum không? | Bao lâu để tìm đúng bản backup và xác minh chain? |
| Application config | Có thể khôi phục nhầm writer/reader profile cũ không? | Bao lâu để triển khai config tương thích và policy hiện hành? |

**RPO bằng 0** không thể chỉ tuyên bố từ việc bật replication; cần xác định phạm vi giao dịch, acknowledgement, failover semantics và sự kiện nào đã bền vững. **RTO đạt** phải được chứng minh bằng restore drill có đo thời gian thực.

## 13. Ví dụ cấu hình backup rotation

Ví dụ YAML sau mô tả một policy giả định. Các giá trị chỉ để minh họa cấu trúc; tổ chức phải điều chỉnh theo RPO/RTO, yêu cầu pháp lý, quy mô và nhà cung cấp lưu trữ.

~~~yaml
backup_policy:
  name: credential-store-prod
  classification: restricted
  schedule:
    transaction_logs: continuous
    incremental: daily
    full: weekly
    archive: monthly

  retention:
    incremental_days: 21
    full_weeks: 8
    archive_months: 12
    legal_hold: external_approval_required

  copies:
    primary_vault: separate_backup_account
    offsite_copy: separate_region
    immutable_copy: enabled
    offline_copy: required_for_critical_tier

  encryption:
    mode: envelope
    dek_scope: per_backup
    kek_reference: kms/backup-key/versioned
    plaintext_key_in_manifest: false

  restore:
    test_frequency: quarterly
    isolated_environment: required
    verify_integrity: true
    reconcile_security_events: required
    invalidate_stale_sessions: true

  credential_controls:
    password_hash_records_classification: restricted
    pepper_material_in_database_backup: false
    preserve_legacy_key_versions_until_migration_or_expiry: true
~~~

### Cách đọc policy

- **classification: restricted** là phân loại nội bộ giả định; cần map với taxonomy thực của tổ chức.
- **transaction_logs: continuous** không tự đảm bảo RPO bằng 0; phải xác nhận việc thu thập, replication và restore log.
- **immutable_copy: enabled** cần kiểm tra retention lock thực sự không thể bị xóa bởi quyền production thông thường.
- **kek_reference** chỉ là định danh tham chiếu; **không chứa key material**.
- **pepper_material_in_database_backup: false** thể hiện pepper được quản lý riêng, không đính kèm plaintext vào DB dump.
- **preserve_legacy_key_versions_until_migration_or_expiry** phải được cụ thể hóa bằng inventory bản backup và credential record còn phụ thuộc key.

## 14. Manifest: ghi metadata phục hồi, không ghi secret

Một backup manifest có thể ghi:

~~~json
{
  "backup_id": "credential-prod-2026-11-29T010000Z",
  "dataset": "credential-store",
  "snapshot_time_utc": "2026-11-29T01:00:00Z",
  "database_schema_version": "schema-v12",
  "application_compatibility": ["auth-reader-v7", "auth-reader-v8"],
  "backup_format": "encrypted-snapshot-v3",
  "encryption": {
    "algorithm": "approved-aead-profile",
    "kek_id": "backup-kek",
    "kek_version": "v4",
    "wrapped_dek_present": true
  },
  "integrity": {
    "checksum_algorithm": "sha256",
    "manifest_signature_present": true
  },
  "recovery_dependencies": [
    "credential-db",
    "security-audit-events",
    "kms-access",
    "mfa-state"
  ]
}
~~~

Các ID, thời gian và phiên bản trong JSON là **dữ liệu giả lập**. Manifest không chứa password hash, salt, pepper, DEK plaintext, recovery token hay dữ liệu định danh cá nhân.

Manifest nên được ký hoặc bảo vệ integrity theo thiết kế, lưu độc lập đủ để tìm backup, và không được tin chỉ vì nằm cạnh file backup. Nếu attacker thay ciphertext, checksum/manifest và chữ ký cần giúp phát hiện thay đổi. Checksum không thay thế chữ ký xác thực nguồn khi attacker có thể thay cả file và checksum.

## 15. Quy trình backup rotation theo chu kỳ

Một chu kỳ có thể chia thành các bước sau:

1. **Preflight:** kiểm tra DB health, dung lượng, replication lag, KMS access, backup quota, thời gian retention và trạng thái incident.
2. **Chọn consistency point:** xác định snapshot transaction boundary, WAL/binlog position hoặc mốc export.
3. **Tạo backup:** full/incremental/PITR theo lịch; không đưa password rõ vào job metadata hoặc command-line arguments.
4. **Mã hóa:** dùng DEK phù hợp; bọc DEK bằng KEK version được phê duyệt.
5. **Kiểm tra integrity:** checksum, signature, catalog entry, object size và hoàn tất upload.
6. **Tạo các bản sao:** vault chính, vùng riêng và immutable/offline theo tier.
7. **Kiểm tra restore:** chọn bản mới và một bản cũ trong retention, phục hồi cô lập và kiểm tra dependencies.
8. **Xác nhận retention:** chỉ hết hạn bản cũ khi bản mới đã được xác minh và policy cho phép.
9. **Audit:** ghi kết quả, version, thời gian, người/role thực hiện, cảnh báo và ngoại lệ.
10. **Dọn dẹp:** xóa bản hết hạn theo policy, xác minh replica/export/cache liên quan và ghi nhận việc xóa.

**Không xóa bản backup cũ ngay sau khi upload bản mới.** Bản mới có thể bị hỏng, thiếu transaction log, sai key reference hoặc không tương thích. Hãy có ít nhất một điểm phục hồi đã được xác minh theo chính sách trước khi retire bản trước.

## 16. Restore drill: chứng minh có thể phục hồi

Backup job báo **SUCCESS** chỉ chứng minh một quy trình đã báo thành công, không chứng minh dữ liệu có thể giải mã, parse và dùng để xác thực.

### Bài kiểm tra restore tối thiểu

- Chọn một backup trong chu kỳ mới nhất và một backup trong retention cũ.
- Xác minh manifest, chữ ký/checksum và nguồn tạo.
- Khôi phục vào môi trường **cô lập**, không route traffic người dùng thật.
- Xác nhận KMS/HSM có thể unwrap DEK và decrypt dữ liệu.
- Xác nhận schema và application reader tương thích.
- Kiểm tra credential records theo từng scheme: Argon2id, bcrypt, scrypt, PBKDF2.
- Dùng tài khoản test và password giả để xác minh đúng/sai; không lấy password thật từ production.
- Kiểm tra pepper key ID/version nếu hệ thống sử dụng pepper.
- Replay security events sau snapshot và xác minh password reset, account disable, MFA revoke, recovery consume.
- Thu hồi session/pending flow cũ theo policy.
- Đo RPO/RTO thực tế và ghi lại mọi thao tác thủ công.
- Hủy dữ liệu test sau drill theo quy trình, tránh để credential copy tồn tại lâu.

### Restore test theo từng lớp

| Lớp | Kiểm tra | PASS khi |
| --- | --- | --- |
| File/object | Tồn tại, kích thước, checksum/signature. | Khớp manifest và xác thực nguồn. |
| Encryption | DEK unwrap và backup decrypt. | Dùng đúng key ID/version, không dùng key dự phòng trái phép. |
| Database | Schema, indexes, constraints và transaction consistency. | DB khởi động và query đúng. |
| Credential | Hash format, salt, cost, version, pepper references. | Reader hỗ trợ mọi profile còn trong scope. |
| Security state | Audit, account status, MFA, recovery và token revocation. | Trạng thái sau snapshot được reconcile. |
| Application | Login test, password mismatch, MFA và reset flow. | Không bypass policy, không resurrect credential đã revoke. |
| Performance | Restore time, KDF latency và resource usage. | Đạt RTO/SLO đã phê duyệt. |
| Access control | Ai có thể đọc/restore/export. | Đúng role, có audit và separation of duties. |

## 17. Khi restore thất bại: phân loại đúng, không hạ bảo mật để chạy lại

| Triệu chứng | Nguyên nhân cần điều tra | Hướng xử lý |
| --- | --- | --- |
| Không giải mã được backup | KEK version thiếu/disabled, wrapped DEK hỏng, quyền KMS sai. | Khôi phục quyền/key version hoặc rewrap theo quy trình; không dùng key tùy tiện. |
| Checksum/signature sai | Upload hỏng, object bị sửa hoặc manifest không khớp. | Cô lập bản lỗi, thử bản sao khác đã xác minh và điều tra integrity. |
| Database restore thành công nhưng login lỗi | Reader version, schema hoặc KDF profile không tương thích. | Dùng reader tương thích, validate record; không fallback sang SHA nhanh. |
| Pepper key không truy cập được | Secret manager/KMS outage hoặc version đã bị xóa. | Fail closed; phục hồi đúng key version hoặc reset theo policy. |
| Password cũ hoạt động sau restore | Snapshot cũ làm sống lại hash trước reset. | Dừng mở traffic, reconcile audit/security events, reset/epoch nếu cần. |
| Recovery code đã dùng lại được | Trạng thái consume bị rollback. | Thu hồi/reissue code và kiểm tra transaction/event log. |
| TOTP replay có thể thành công | Marker/time-step đã dùng bị mất. | Reconcile state hoặc re-enroll/rotate factor theo policy. |
| Session đã revoke vẫn dùng được | Session store/auth epoch cũ được khôi phục. | Revoke/advance epoch hoặc rotate signing key theo kiến trúc. |
| KDF latency/RSS tăng bất thường | Profile writer/reader hoặc concurrency khác production. | Áp lại policy hiện hành, giới hạn KDF và benchmark. |
| Backup mới thiếu WAL/binlog | Chain incremental/PITR không đầy đủ. | Chọn target time hợp lệ hoặc full backup khác; không tuyên bố đạt RPO. |

**Không bao giờ hạ KDF xuống SHA-256/MD5 nhanh, tắt MFA, bỏ pepper hoặc chấp nhận token đã dùng chỉ để “khôi phục dịch vụ nhanh”.** Nếu chưa thể phục hồi một trạng thái an toàn, giữ dịch vụ ở chế độ cô lập/giới hạn và dùng quy trình reset/recovery được phê duyệt.

## 18. Xóa backup, crypto-erasure và giới hạn retention

Backup rotation cuối cùng cần loại bỏ bản hết hạn. Nhưng “xóa file” có thể không đồng nghĩa mọi bản sao đã biến mất:

- Object storage có versioning, replica, lifecycle transition hoặc soft-delete.
- Snapshot có thể tham chiếu block chung với bản khác.
- Backup có thể nằm trong archive/offline media và cần quy trình thu hồi riêng.
- Export, cache, queue, support attachment và máy cá nhân có thể còn bản copy.
- Legal hold hoặc yêu cầu điều tra có thể ngăn xóa ngay.

**Crypto-erasure** là cách làm dữ liệu không thể giải mã bằng cách hủy khóa mã hóa cần thiết, khi thiết kế mã hóa và key lifecycle hỗ trợ điều đó. Nó chỉ đáng tin khi:

- Mọi bản sao của dữ liệu đều được mã hóa bằng khóa/key hierarchy đã xác định.
- Không còn bản plaintext, DEK hoặc bản sao khóa ở nơi khác.
- Khóa bị hủy thực sự theo semantics của KMS/HSM và có bằng chứng/audit.
- Không có bản backup khác còn dùng chung key mà tổ chức vẫn cần khôi phục.

Không dùng crypto-erasure một cách tùy tiện cho **pepper** hoặc key đang bảo vệ credential records còn hoạt động. Hủy pepper có thể khiến password hợp lệ không verify được; hủy KEK có thể khiến backup còn retention không giải mã được.

### Checklist hết hạn

- Kiểm tra backup ID, thời điểm, dataset, retention và legal hold.
- Xác minh có bản thay thế/điểm phục hồi khác đã test.
- Kiểm tra mọi replica, archive, offline copy và export thuộc scope.
- Thực hiện deletion bằng role được phép, có dual control nếu cần.
- Ghi audit về đối tượng và kết quả xóa, không ghi secret.
- Xác minh lifecycle/soft-delete/versioning theo khả năng của nền tảng.
- Nếu dùng crypto-erasure, kiểm tra key dependency và bằng chứng key destruction.
- Không xóa key version cũ trước khi toàn bộ backup phụ thuộc nó hết retention hoặc đã được chuyển đổi an toàn.

## 19. Tình huống thực hành

**Tình huống A — Backup database thành công nhưng bucket có quyền public.** File dump chứa Argon2id PHC records, salt và account metadata.

*Phân tích:* Hash vẫn có thể bị dò đoán ngoại tuyến. Cần chặn public access, cô lập bản sao, đánh giá ai đã truy cập/tải xuống, xử lý credential exposure theo incident policy và kiểm tra mọi replica/export. Tăng work factor không thu hồi bản dump đã lộ.

**Tình huống B — Rotate KEK rồi xóa key version cũ ngay.** Backup tháng trước vẫn có DEK được bọc bằng version cũ.

*Phân tích:* Không thể unwrap DEK nên không restore được. Phải giữ version cũ cho tới khi mọi bản cũ hết retention hoặc đã được rewrap/re-encrypt và restore test thành công.

**Tình huống C — Xoay pepper nhưng chỉ backup database.** DB có **pepper_key_id=K1**; secret manager chỉ còn K2 sau sự cố.

*Phân tích:* Hash cũ có thể không verify được. Cần key version lifecycle, backup/recovery KMS/HSM độc lập, kế hoạch chuyển record khi có password gốc và reset/recovery cho tài khoản còn legacy. Không tạo pepper mới rồi giả định tương đương K1.

**Tình huống D — Restore snapshot trước khi người dùng đổi mật khẩu.** Password cũ hoạt động lại dù reset đã được xác nhận.

*Phân tích:* Restore cần replay audit events hoặc dùng nguồn trạng thái độc lập để áp lại password reset. Nếu không chứng minh được trạng thái mới nhất, revoke session và yêu cầu reset có kiểm soát trước khi mở dịch vụ.

**Tình huống E — Recovery code đã dùng nhưng backup cũ đánh dấu unused.** Người dùng hoặc attacker thử dùng lại code sau restore.

*Phân tích:* Reconcile consume events và thu hồi/reissue bộ recovery code nếu không bảo đảm được trạng thái. Cần giao dịch consume atomically và backup audit state đủ tin cậy.

**Tình huống F — Backup DB và MFA store lệch thời điểm.** Credential DB phản ánh password mới, MFA store phản ánh factor cũ.

*Phân tích:* Không mở traffic ngay khi từng DB riêng lẻ khởi động. Chọn consistency point, replay event log hoặc buộc re-enrollment/step-up theo policy; test toàn bộ auth flow.

**Tình huống G — Immutable backup bị mã hóa bởi ransomware.** Object lock giữ nguyên ciphertext nhưng key hoặc manifest đã bị thay/không thể dùng.

*Phân tích:* Immutability bảo vệ object khỏi xóa/ghi đè theo một số threat model, không đảm bảo nguồn backup sạch hay key/manifest còn đáng tin. Giữ bản copy tách biệt, integrity manifest được bảo vệ, key access độc lập và restore drill.

**Tình huống H — Full backup mới báo success nhưng thiếu transaction logs.** Tổ chức cần phục hồi tới thời điểm ngay trước password reset hàng loạt.

*Phân tích:* Không thể tuyên bố PITR đạt nếu WAL/binlog chain bị đứt. Chọn target time hợp lệ, restore từ backup khác và ghi nhận RPO thực tế; sửa kiểm tra chain để phát hiện trước sự cố.

**Tình huống I — Backup restore xong nhưng bản app cũ chỉ hiểu bcrypt.** Database đã có một số Argon2id records do rehash-on-login.

*Phân tích:* Phải triển khai reader tương thích trước khi mở login. Không sửa prefix/parameters của PHC record và không fallback sang hash nhanh. Rollback code phải giữ khả năng verify mọi record đã ghi.

**Tình huống J — Backup archive chứa log có password do lỗi debug.** Nhóm cho rằng log không thuộc credential database nên không cần xử lý.

*Phân tích:* Log có thể chứa plaintext password/token. Phân loại lại backup, giới hạn quyền, đánh giá exposure, xử lý secret đã lộ và sửa pipeline logging; retention của log cũng là một phần backup rotation.

**Tình huống K — KMS region chính mất kết nối.** Backup vault ở region dự phòng vẫn còn nhưng restore role không có quyền unwrap.

*Phân tích:* Phải diễn tập cross-region key access, quyền IAM, approval và key availability. Không đặt plaintext KEK trong bucket dự phòng để né KMS outage.

**Tình huống L — Khôi phục snapshot làm reset limiter.** Bộ đếm online guessing trở về 0 dù có nhiều lần thử ngay trước sự cố.

*Phân tích:* Sau restore, khởi tạo rate limiter với policy bảo thủ, source/global budget và cooldown nếu cần; không coi counter mất đi là bằng chứng không có tấn công. Giữ metric/audit độc lập để phục hồi tín hiệu khi có thể.

## 20. Ma trận kiểm thử backup rotation và recovery

| Kiểm thử | Kết quả mong muốn |
| --- | --- |
| Full backup credential DB | Backup được mã hóa, manifest/checksum được tạo và catalog ghi nhận. |
| Incremental/PITR chain | Có thể phục hồi tới các mốc hợp lệ; thiếu log được phát hiện. |
| Restore backup mới nhất | Decrypt, schema và credential records hoạt động trong môi trường cô lập. |
| Restore backup cũ còn retention | Key version cũ vẫn có thể unwrap DEK hoặc bản đã được rewrap. |
| KMS key rotation | Backup trước/sau rotation đều restore được trong cửa sổ hỗ trợ. |
| Pepper version cũ | Verifier có thể truy cập đúng key version hoặc account được đưa vào recovery plan. |
| Password reset sau snapshot | Không làm password cũ hoạt động lại sau reconciliation. |
| Account disable/compromise event | Account không bị mở lại khi restore snapshot cũ. |
| Recovery code consume | Code đã dùng không trở lại trạng thái chưa dùng. |
| TOTP replay marker | Mã đã được chấp nhận không thể replay ngoài policy. |
| Session revocation | Session/token cũ bị vô hiệu hóa hoặc authentication epoch được nâng theo policy. |
| Backup object tampering | Checksum/signature/manifest validation phát hiện thay đổi. |
| Immutable retention | Role production thông thường không xóa/ghi đè bản được khóa. |
| Cross-region restore | Quyền KMS, network, schema và key version hoạt động theo runbook. |
| Backup account compromise drill | Có bản sao tách biệt và quy trình phục hồi độc lập. |
| RPO/RTO measurement | Có thời gian đo thực tế và dữ liệu mất được xác định. |
| Log backup canary | Không có password/token giả trong log archive. |
| Expiration/deletion | Xóa đúng retention/legal hold, audit ghi nhận, replica được xử lý. |
| Restore app compatibility | Reader hỗ trợ mọi KDF profile còn tồn tại. |
| Restore after KDF policy upgrade | Writer áp profile hiện hành; reader vẫn verify legacy hợp lệ. |

## 21. Checklist vận hành

- [ ] Xác định credential database, audit, MFA, recovery, session, KMS và config là các dependency phục hồi.
- [ ] Phân loại password hash records là dữ liệu nhạy cảm dù không có plaintext password.
- [ ] Có lịch full/incremental/PITR/archive và retention được chủ sở hữu dữ liệu phê duyệt.
- [ ] Xác định RPO/RTO cho từng dependency, không chỉ database chính.
- [ ] Duy trì bản sao tách biệt account/region và immutable/offline phù hợp threat model.
- [ ] Backup được mã hóa khi truyền và lưu; manifest không chứa plaintext key.
- [ ] Envelope encryption có DEK/KEK/key ID/version và quy trình unwrap được kiểm thử.
- [ ] Không lưu pepper plaintext cùng database backup; có KMS/HSM/secret manager recovery plan.
- [ ] Giữ key version cũ cho tới khi mọi backup/credential còn phụ thuộc được chuyển đổi hoặc hết hạn.
- [ ] Backup catalog có timestamp, schema version, format, integrity metadata và dependency list.
- [ ] Không giả định snapshot nhiều datastore là một giao dịch toàn cục.
- [ ] Có audit/event source độc lập đủ tin cậy để reconcile password reset, account disable, MFA/recovery và token revocation.
- [ ] Restore snapshot cũ không làm sống lại password, recovery code, TOTP step, factor hoặc session đã thu hồi.
- [ ] Sau restore, áp dụng KDF writer policy hiện hành và reader tương thích mọi record hợp lệ còn tồn tại.
- [ ] Có quy trình thu hồi session/advance authentication epoch khi trạng thái token không chắc chắn.
- [ ] Rate limiter được khởi tạo theo chính sách bảo thủ sau restore; không để counter rollback tạo cửa sổ thử vô hạn.
- [ ] Restore drill định kỳ trong môi trường cô lập với password/token giả.
- [ ] Kiểm tra checksum/signature, decrypt, schema, credential verify, MFA, recovery và performance.
- [ ] Đo RPO/RTO thực tế; ghi lại lỗi, thao tác thủ công, người phê duyệt và remediation.
- [ ] Quy trình hết hạn/xóa xét replica, archive, immutable copy, legal hold và crypto-erasure.
- [ ] Có runbook cho mất KMS, pepper, backup vault, WAL chain, integrity failure và credential rollback.
- [ ] Log/telemetry của backup job không chứa password, hash record đầy đủ, pepper, DEK hoặc token.

## 22. Ghi nhớ

**Rotation backup không chỉ là tạo bản sao mới rồi xóa bản cũ.** Với hệ thống password hashing, backup chứa credential verifier vẫn có giá trị cho dò đoán ngoại tuyến; backup encryption key, pepper và trạng thái MFA/session có vòng đời riêng; restore một snapshot cũ có thể làm sống lại mật khẩu, recovery code hoặc token đã bị thu hồi.

Một quy trình đáng tin cần **retention có phê duyệt, bản sao tách biệt/immutable, mã hóa với key version có thể phục hồi, manifest/integrity, audit reconciliation và restore drill thực tế**. Khi khôi phục, chỉ mở dịch vụ sau khi đã kiểm tra hash formats, key access, trạng thái password/MFA/recovery/session và áp lại policy hiện hành. Backup chỉ có giá trị khi **khôi phục được đúng dữ liệu, đúng quyền và đúng trạng thái bảo mật**.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDF, salt, pepper, work factor và migration.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — vòng đời, quyền truy cập và rotation bí mật.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — tránh đưa secret vào log và bảo vệ log.
- NIST, [SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — quản lý vòng đời khóa, key version và bảo vệ key material.
- NIST, [SP 800-34 Rev. 1: Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) — kế hoạch dự phòng, RPO/RTO và phục hồi.
- NIST, [SP 800-209: Security Guidelines for Storage Infrastructure](https://csrc.nist.gov/pubs/sp/800/209/final) — bảo vệ hạ tầng lưu trữ và backup.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id và tham số password KDF.
- PostgreSQL, [Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) — base backup, WAL và PITR.
- AWS, [Backup and recovery approaches](https://docs.aws.amazon.com/prescriptive-guidance/latest/backup-recovery/) — các mô hình backup/recovery cloud; áp dụng theo kiến trúc nhà cung cấp thực tế.
