# Encryption at rest: mã hóa dữ liệu lưu trữ trong hệ thống mật khẩu

## 1. Encryption at rest giải quyết vấn đề gì?

Trong chương **Database**, bài **“Encryption at rest”** tập trung vào việc bảo vệ dữ liệu khi nó **đang được lưu trên đĩa, volume, snapshot, bản sao lưu hoặc các phương tiện lưu trữ lâu dài**, thay vì chỉ bảo vệ dữ liệu khi gửi qua mạng.

Một hệ thống xác thực thường lưu nhiều loại dữ liệu: **password hash**, salt, thông số KDF, thông tin tài khoản, trạng thái phiên, dữ liệu recovery, audit và đôi khi cả khóa hoặc secret thuộc ứng dụng. Nếu ổ đĩa bị lấy cắp, snapshot bị chia sẻ sai hoặc backup bị sao chép trái phép, kẻ tấn công có thể đọc được file lưu trữ. **Encryption at rest** nhằm làm cho những byte đã mã hóa không thể đọc được nếu người lấy dữ liệu **không có khóa giải mã phù hợp**.

Tuy nhiên, bài học quan trọng nhất trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** là: **mã hóa dữ liệu khi lưu trữ không thay thế việc lưu mật khẩu bằng password hashing chuyên dụng**. Module này hướng dẫn lưu và xác minh password trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt, work factor và bảo vệ luồng đăng nhập.

Một database có mã hóa toàn đĩa vẫn có thể phục vụ câu lệnh `SELECT password_hash` cho một ứng dụng hoặc tài khoản DB có quyền đọc. Nếu bản sao **đã giải mã** của password hashes bị lấy đi, đối thủ vẫn có thể thử đoán ngoại tuyến dựa trên scheme, salt và cost của từng record. Hai lớp bảo vệ phải được đánh giá riêng.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **encryption at rest**, **encryption in transit**, **encryption in use** và **password hashing**.
2. Giải thích lớp mã hóa ổ đĩa/volume, TDE của database, mã hóa backup và mã hóa trường ở ứng dụng.
3. Lập threat model cho ổ đĩa, snapshot, backup, read replica, database export và tài khoản DB bị chiếm.
4. Nhận biết trường hợp **TDE bảo vệ được** và trường hợp TDE **không ngăn được truy vấn SQL hợp lệ nhưng trái mục đích**.
5. Hiểu khái niệm **AEAD, key encryption key (KEK), data encryption key (DEK), envelope encryption**.
6. Áp dụng nguyên tắc quản lý nonce, AAD, authentication tag và khóa phiên bản mà không tự chế thuật toán.
7. Thiết kế quyền KMS/HSM, rotation, rewrap, re-encryption và khôi phục sau sự cố.
8. Kiểm tra điểm rò rỉ ở transaction logs/WAL, temporary files, crash dumps, exports và telemetry.
9. Phân biệt **salt công khai**, **pepper bí mật** và **khóa mã hóa** trong hệ thống xác thực.
10. Xây dựng checklist, test matrix và chỉ số để chứng minh bảo vệ thực sự, không chỉ đánh dấu một checkbox “encryption enabled”.

### 1.2. Một tình huống khởi đầu

Giả sử một nền tảng chạy PostgreSQL trên volume được mã hóa. Ứng dụng lưu:

```text
user_id, email, password_hash, password_scheme, created_at

42, user@example.test,
$argon2id$...,
argon2id,
2026-11-01T10:00:00Z
```

Dòng dữ liệu là **minh họa**, không phải credential thật. Volume encryption giúp người ngoài không đọc thẳng các block của ổ đĩa đã mã hóa khi họ chỉ có file/thiết bị ở trạng thái khóa. Nhưng khi database chạy bình thường, ứng dụng được cấp quyền có thể truy vấn và nhận **password hash đã được database giải mã ở tầng lưu trữ**. Password hash vẫn phải có salt riêng, cost phù hợp và được xác minh bằng KDF chuyên dụng.

## 2. Phân biệt dữ liệu nghỉ, truyền tải, sử dụng và dẫn xuất mật khẩu

| Cơ chế | Đối tượng/ranh giới | Bảo vệ trước | Không tự bảo vệ trước |
|---|---|---|---|
| **Encryption at rest** | Byte trên disk, volume, database file, snapshot, backup | Mất phương tiện lưu trữ hoặc bản sao ciphertext không có key | SQL query qua DB đang mở, app bị chiếm, key bị lộ |
| **Encryption in transit** | Dữ liệu từ client đến server hoặc giữa các service | Nghe lén/sửa đổi lưu lượng trên đường truyền khi TLS được cấu hình đúng | Endpoint thu thập plaintext, log, malware |
| **Encryption in use** | Dữ liệu trong quá trình xử lý, có thể gồm confidential computing chuyên biệt | Một số threat model liên quan memory/host, tùy công nghệ | Không tự động bảo vệ mọi memory access hoặc code bị chiếm |
| **Password hashing** | Password verifier lưu trong credential store | Hạn chế tốc độ đoán offline khi hash DB bị lộ | Password bị phishing, plaintext trong runtime, token bị lấy |
| **MFA / passkey** | Xác thực bổ sung hoặc khóa công khai theo RP | Nhiều dạng account takeover từ password đơn lẻ | SQL injection đọc DB, lộ stored data, token/session theft |
| **Token hashing/secret management** | Reset token, API token, key material | Lộ verifier token, quyền truy cập secret tùy thiết kế | Sai cách phát hành, log, TTL và thu hồi |

**At rest không có nghĩa “dữ liệu trong mọi tình huống đều ở dạng mã hóa”.** Khi database đã được mở khóa để phục vụ truy vấn, một số tầng mã hóa như TDE có thể giải mã các trang dữ liệu một cách trong suốt trước khi ứng dụng đọc kết quả.

### 2.1. Password hashing không phải encryption

**Mã hóa thông thường** có một khóa và thao tác giải mã. **Password hashing** được thiết kế để từ password ứng viên tạo/verifiy một kết quả dẫn xuất **một chiều** có chi phí, không cần và không được cung cấp chức năng “giải mã mật khẩu”.

Ví dụ sai:

```text
# KHÔNG NÊN LƯU PASSWORD NGƯỜI DÙNG NHƯ SAU
password_ciphertext = AES_Encrypt(database_key, plaintext_password)
# Login: AES_Decrypt(...) -> so sánh password gốc
```

Nếu khóa bị lộ, rất nhiều mật khẩu có thể bị giải mã trực tiếp. Password hash đúng chuẩn không có khóa giải mã plaintext; đối thủ phải **đoán ứng viên** và trả chi phí KDF tương ứng.

Ví dụ đúng về mô hình:

```text
Khi đặt password:
  hash_record = PasswordKDF.hash(
      password,
      fresh_random_salt,
      approved_cost
  )
  database.store(hash_record)

Khi login:
  record = database.get_password_hash(user_id)
  ok = PasswordKDF.verify(record, candidate_password)
  nếu ok: tiếp tục account/MFA/session policy
```

Trong triển khai thật, dùng API `hash`/`verify` của thư viện được bảo trì. Không tự ghép salt, thuật toán hay so sánh digest bằng mã tự viết khi thư viện cung cấp chức năng an toàn hơn.

### 2.2. Có thể mã hóa database chứa password hash không?

**Có.** Password hash + salt/cost và thông tin tài khoản vẫn là dữ liệu cần bảo vệ. Database encryption at rest bổ sung một lớp chống việc mất disk, backup hoặc snapshot ở trạng thái ciphertext.

Nhưng không được vì đã bật TDE mà chuyển sang `SHA256(password)` hoặc plaintext. **Layered defense:** password KDF bảo vệ khi **stored verifier đã bị lấy ở dạng sử dụng được**, còn encryption at rest bảo vệ khi **chỉ phương tiện lưu trữ bị lấy mà khóa không bị lấy**.

## 3. Threat model: kẻ tấn công nắm được thứ gì?

Để đánh giá hiệu quả encryption at rest, không chỉ hỏi “đã bật AES-256 chưa?”, mà phải xác định **dữ liệu đối thủ có** và **khóa giải mã có nằm trong phạm vi bị chiếm hay không**.

### 3.1. Ma trận kịch bản

| Tình huống | Kẻ tấn công có gì? | Encryption at rest có ích? | Lớp bảo vệ khác vẫn cần |
|---|---|---|---|
| Mất ổ SSD tháo khỏi server đã tắt | Ciphertext block, không có key và không còn phiên mở khóa | **Rất hữu ích** nếu khóa được quản lý tách biệt | Xóa key, boot policy, backup security |
| Lộ bản snapshot chỉ gồm ciphertext | Snapshot encrypted không có quyền KMS | **Hữu ích** nếu key/policy không lộ | IAM, KMS, audit |
| Backup được export thành file plaintext | Dữ liệu đã được DB giải mã trước khi export | **Không đủ**; TDE của volume nguồn không bao phủ file mới | Mã hóa backup/export riêng |
| SQL injection trên DB đang chạy | Khả năng thực thi truy vấn và đọc kết quả | **Thường không ngăn được** khi DB đã tự giải mã | Parameterized queries, least privilege, app-level auth |
| DB account có quyền `SELECT` bị lộ | Truy vấn dữ liệu qua DB | **Không đủ** đối với TDE | DB IAM, row-level access, application-layer field encryption nếu phù hợp |
| App server bị chiếm và có quyền KMS decrypt | SQL results cùng quyền xin giải mã | **Hạn chế**, tùy tách quyền/bảo vệ key | Isolation, KMS policy, segmentation, monitoring |
| Object storage backup lộ nhưng backup riêng đã mã hóa | Ciphertext và không có backup DEK/KEK | **Có ích** | Phân quyền key, retention, integrity |
| Full core dump của Auth service bị lộ | Có thể chứa plaintext password, token và key trong RAM | **Không tự ngăn được** | Secret lifetime, crash policy, reporter allowlist |
| Khóa mã hóa và ciphertext cùng bị lộ | Đối thủ có cả dữ liệu và cách giải mã | **Có thể thất bại hoàn toàn** đối với dữ liệu ấy | Key separation, rotation, incident response |
| DB dump chứa password hash đã giải mã | Scheme, salt/cost và digest | TDE nguồn **không chặn offline cracking** | Argon2id/bcrypt/scrypt/PBKDF2, password quality, MFA |

### 3.2. Kẻ có quyền truy vấn khác kẻ có file đĩa

Đây là sự phân biệt quan trọng:

- **Storage thief:** lấy block/snapshot/file vật lý; không nhất thiết có quyền điều hành DB. Volume/TDE thường bảo vệ tốt nếu key không ở cùng phạm vi.
- **Authorized-but-compromised DB session:** truy vấn thông qua database đang hoạt động. TDE có thể giải mã trong suốt và trả dữ liệu cho session đó.
- **Application compromise:** mã độc trong process có thể thấy dữ liệu sau khi giải mã, hoặc gọi KMS bằng danh tính của service nếu service có quyền.
- **Key management compromise:** ảnh hưởng toàn bộ phạm vi dữ liệu dưới key và có thể kéo dài qua nhiều bản backup.

**Tuyên bố “TDE bảo vệ trước SQL injection” thường sai ranh giới.** TDE không tự sửa query injection, phân quyền ứng dụng hay truy cập DB hợp lệ.

### 3.3. Tại sao lại cần nhiều lớp?

Mỗi lớp bảo vệ có thể thất bại trong những điều kiện khác nhau:

```mermaid
flowchart TD
    A["Dữ liệu người dùng/password verifier"]
    B["Password KDF + salt riêng và cost"]
    C["DB access control + query an toàn"]
    D["Encryption at rest: volume/TDE/backup"]
    E["KMS/HSM + chính sách khóa"]
    F["IAM, logging tối thiểu, monitoring"]
    G["Snapshot hoặc ổ đĩa bị lấy"]
    H["SQL injection/DB credential bị lấy"]
    I["App/key compromise"]
    A --> B
    A --> C
    A --> D --> E
    C --> F
    D -. "Chống đọc block nếu không có key" .-> G
    C -. "Giảm quyền đọc DB" .-> H
    E -. "Giảm phạm vi và quyền key" .-> I
```

Sơ đồ biểu thị các **lớp phòng vệ**, không phải một chuỗi biến đổi trong đó password hash được “mã hóa nhiều lớp” theo thứ tự bắt buộc. Kiến trúc thực tế có thể kết hợp chúng ở nhiều tầng khác nhau.

## 4. Ba cấp độ encryption at rest thường gặp

### 4.1. Full-disk / block-volume encryption

Cơ chế này mã hóa **block lưu trữ** ở tầng ổ đĩa/volume. Ví dụ điển hình là volume encryption do hệ điều hành hoặc nền tảng cloud quản lý.

**Ưu điểm:**

- Ít thay đổi code và schema database.
- Bao phủ nhiều file dữ liệu đặt trên cùng volume.
- Thường thuận tiện cho backup/snapshot tích hợp với nền tảng nếu cấu hình đúng.
- Giúp bảo vệ dữ liệu khi thiết bị lưu trữ bị tháo hoặc snapshot ở dạng ciphertext bị lấy.

**Giới hạn:**

- Khi volume đã mount/unlock, process có quyền đọc filesystem thường thấy byte plaintext.
- Không tự phân biệt người được phép đọc cột `email` và cột nhạy cảm khác.
- Không tự bảo đảm các bản dump/export/backup lưu **ngoài volume** cũng được mã hóa.
- Không bảo vệ khi key hoặc quyền unlock volume bị chiếm.

### 4.2. Transparent Data Encryption (TDE) của database

TDE là tên thường dùng cho chức năng mã hóa file hoặc page ở tầng database, tùy engine/edition và sản phẩm. Cách hiện thực không giống nhau giữa các hệ CSDL; không nên khẳng định mọi PostgreSQL/MySQL/SQL Server/Oracle/cloud managed database dùng cùng API hoặc cùng phạm vi file.

**Đặc trưng thường gặp:**

- Engine ghi dữ liệu lên đĩa ở dạng đã mã hóa và đọc/giải mã trong quá trình phục vụ truy vấn.
- Ứng dụng có thể dùng SQL gần như không đổi.
- Có cơ chế quản lý master key, database encryption key hoặc tích hợp KMS.
- Một số engine bảo vệ data files, log hoặc temporary files khác nhau; phải kiểm tra documentation/version.

**Ranh giới:** sau khi engine giải mã page để thực thi query, user/session có quyền vẫn có thể nhận plaintext của cột được truy vấn. TDE **không thay row-level authorization hoặc chống SQL injection**.

### 4.3. Application-level / field-level encryption

Ứng dụng mã hóa **giá trị của một số trường** trước khi đưa vào database. Ví dụ cột `recovery_contact`, một document nhạy cảm hoặc thông tin cá nhân đặc biệt có thể được bảo vệ bằng AEAD do ứng dụng kiểm soát.

**Ưu điểm tiềm năng:**

- Database hoặc người có quyền `SELECT` nhưng **không có quyền decrypt** có thể chỉ thấy ciphertext.
- Có thể dùng key per tenant, per data class hoặc per record để giảm phạm vi ảnh hưởng.
- Có thể tách quyền operator DB và quyền đọc dữ liệu gốc, nếu hạ tầng khóa thực sự phân tách.

**Chi phí và giới hạn:**

- Ứng dụng phải quản lý key, encryption metadata, lỗi giải mã, schema và rotation.
- Truy vấn tìm kiếm, sort, index, uniqueness và aggregation trên ciphertext có thể khó hoặc mất chức năng.
- Ứng dụng hoặc worker được phép giải mã vẫn có thể bị xâm nhập.
- Phần mềm thứ ba/analytics cần quyền đọc dữ liệu sẽ đòi hỏi thiết kế phân quyền kỹ hơn.
- Không nên dùng nó để **mã hóa có thể đảo ngược mật khẩu tài khoản** thay password KDF.

### 4.4. So sánh nhanh

| Tiêu chí | Volume encryption | TDE | Application field-level encryption |
|---|---|---|---|
| Tầng triển khai | OS/cloud block storage | Database engine/managed DB | Application/service |
| Thay code ứng dụng | Thường rất ít | Thường ít | Nhiều hơn, cần schema và key handling |
| Giữ SQL query bình thường | Có | Thường có | Có hạn chế cho field ciphertext |
| Bảo vệ khi mất raw disk | Có nếu key không lộ | Có nếu phạm vi đúng | Có cho field được mã hóa |
| Bảo vệ trước DB `SELECT` trái phép | Không | Thường không | Có thể, nếu DB actor không có decrypt key |
| Key management | OS/cloud/storage platform | DB/KMS/hệ thống quản lý key | App + KMS/HSM/secret management |
| Vấn đề rotation | Volume/key lifecycle | DB master/data key lifecycle | DEK/KEK version và data migration |
| Phụ thuộc phân quyền ứng dụng | Vẫn cần | Vẫn cần | Rất cần, nhất là decrypt path |

Không nhất thiết phải chọn **chính xác một** cấp độ. Nhiều hệ thống dùng volume/TDE cho toàn kho và field encryption cho một số cột rủi ro cao. Nhưng lớp bổ sung phải có lợi ích tương xứng với complexity và khả năng vận hành.

## 5. Những nơi dễ bị bỏ sót ngoài bảng dữ liệu chính

Một database không chỉ có một file table data. Khi triển khai, cần lập bản đồ những bản sao có thể sinh ra:

- **Write-ahead log (WAL), redo/transaction log:** có thể chứa hình thức biểu diễn dữ liệu khác hoặc ghi lại thay đổi, tùy engine.
- **Temporary files:** sort/hash join/spill ra disk, query temp table hoặc index build.
- **Database exports:** `pg_dump`, logical backup, CSV export, admin UI download, data warehouse sync.
- **Snapshots và read replicas:** được tạo ở region, account hoặc tenant khác.
- **Backup incremental/full và log shipping:** có lifetime dài, rotation/key khác nguồn.
- **Change data capture (CDC):** một stream message có thể chứa giá trị cột đã giải mã.
- **Application logs/APM:** ORM debug, SQL bind parameters, exception context.
- **Crash dumps/heap snapshots:** có thể chứa plaintext password ứng viên, bearer token hoặc DEK trong memory.
- **Object storage và attachment:** data exports đính kèm ticket, báo cáo điều tra.
- **Caches/search indexes:** Redis, full-text search, OLAP hoặc cache application có thể giữ bản sao plaintext.
- **Staging/test:** dữ liệu production được copy để tái hiện lỗi, nhưng khóa/quyền yếu hơn.

### 5.1. Mã hóa “source DB” không đồng nghĩa mọi bản sao được bảo vệ

Nếu volume chính được mã hóa nhưng lệnh export sinh file `users.csv` **ở dạng rõ**, file mới không tự nhận bảo vệ từ volume ban đầu khi được chuyển sang nơi khác.

Ngược lại, backup application-level được mã hóa riêng bằng key có thể tiếp tục bảo vệ dữ liệu dù rời khỏi storage gốc. Luôn kiểm tra **định dạng cuối cùng của dữ liệu ở điểm lưu trữ/nhận**.

### 5.2. Snapshot và quyền KMS phải đi cùng nhau

Một snapshot đã mã hóa chỉ hữu ích nếu đối thủ lấy snapshot **không đồng thời được phép sử dụng key giải mã**. Nếu policy cho cả một role quyền `snapshot:read` và `kms:decrypt` trên cùng tập khóa, ranh giới bảo vệ có thể yếu hơn kỳ vọng.

Cần audit quyền copy/share snapshot, restore, decrypt, key grants, key aliases, backup operators và cross-account/region replication. KMS key name hoặc “customer-managed” không tự bảo đảm đúng least privilege.

## 6. KMS, HSM và ranh giới của khóa

### 6.1. Bốn khái niệm không nên trộn lẫn

- **Plaintext:** dữ liệu gốc trước khi mã hóa.
- **Data encryption key (DEK):** khóa đối xứng dùng để mã hóa trực tiếp dữ liệu, ví dụ qua AES-GCM.
- **Key encryption key (KEK):** khóa dùng để wrap/encrypt DEK.
- **Key Management Service (KMS):** dịch vụ cung cấp quyền, audit, lifecycle và thao tác quản lý khóa; có thể dựa vào HSM tùy nhà cung cấp/kiểu key.

**HSM** là phần cứng/chức năng bảo vệ khóa và thực hiện phép mật mã theo chính sách. Nhưng không phải cứ gọi API HSM/KMS nghĩa là plaintext DEK **không bao giờ** vào memory ứng dụng: một số mô hình envelope encryption cho ứng dụng lấy DEK plaintext để mã hóa cục bộ.

### 6.2. Ai được phép decrypt?

Cần thiết kế danh tính riêng:

1. **Database engine/storage:** có quyền truy cập key cho TDE hoặc volume khi cần khởi động/đọc.
2. **Auth service:** có quyền xem password hash cho verify; thông thường **không cần giải mã mật khẩu gốc**.
3. **Profile/recovery service:** chỉ decrypt trường cụ thể khi có authorization.
4. **Backup/restore job:** quyền mã hóa, sao lưu, khôi phục theo phạm vi; không mặc định decrypt mọi dữ liệu production.
5. **DB administrator:** vận hành schema/backup; nếu có field encryption và tách key tốt, có thể không có decrypt permission của field dữ liệu nhạy cảm.
6. **Security operations:** có quyền audit/rotation được kiểm soát, không cần đọc plaintext hàng loạt.

Tách **quyền đọc ciphertext** khỏi **quyền gọi decrypt** là giá trị lớn của một số thiết kế field-level encryption. Nhưng nếu ứng dụng bị chiếm có cả hai quyền, kẻ tấn công có thể khai thác khả năng giải mã của ứng dụng.

### 6.3. Không lưu khóa cạnh ciphertext thiếu phân tách

Mô hình sau tự triệt tiêu mục tiêu tách khóa:

```text
users table:
  encrypted_recovery_data
  encryption_key_plaintext  <-- cùng DB và cùng backup!
```

Một người lấy backup có cả dữ liệu lẫn key. DEK có thể được lưu **đã wrap** bằng KEK nằm ở KMS/HSM với chính sách truy cập tách biệt; ciphertext và wrapped DEK có thể nằm gần nhau, nhưng **KEK nguyên bản** không được nằm cùng dump dữ liệu.

### 6.4. Salt, pepper và encryption key là ba vai trò khác nhau

| Thành phần | Có phải bí mật? | Dùng cho việc gì? |
|---|---|---|
| **Salt** của password KDF | Thông thường **không** | Làm mỗi verifier độc lập, giảm precomputation/cross-account optimization |
| **Pepper** của cơ chế password | **Có** | Bổ sung secret server-side nếu thiết kế áp dụng |
| **DEK** | **Có** | Mã hóa/giải mã data field hoặc object |
| **KEK** | **Có** | Bảo vệ DEK và vận hành key lifecycle |
| **Authentication tag** của AEAD | Không cần giữ bí mật | Kiểm tra tính toàn vẹn/xác thực ciphertext |
| **Nonce/IV** của AEAD | Thường không cần bí mật | Đảm bảo thuật toán hoạt động an toàn với quy tắc uniqueness |

**Không đặt salt trong KMS** để “bảo mật hơn”; salt của password hash không phải key. Ngược lại, không đặt pepper/KMS credential trong cột `salt` và nghĩ rằng đó là một secret đúng cách.

## 7. Mã hóa có xác thực: vì sao AEAD quan trọng?

Khi xây **field-level encryption**, việc giữ bí mật dữ liệu chưa đủ; ứng dụng còn phải phát hiện dữ liệu bị **sửa đổi** trong DB, backup hoặc trên đường lưu trữ.

Một lớp mã hóa thông dụng trong ứng dụng hiện đại là **Authenticated Encryption with Associated Data (AEAD)**, ví dụ **AES-GCM** hoặc **ChaCha20-Poly1305** từ thư viện đã được đánh giá.

### 7.1. Các thành phần của một record AEAD

```text
plaintext
  + DEK (secret)
  + nonce (theo quy tắc thuật toán, không tái dùng nguy hiểm)
  + AAD (metadata cần ràng buộc, không mã hóa)
      |
      v
Authenticated Encryption
      |
      +--> ciphertext
      +--> authentication tag

Storage có thể chứa: key_id + nonce + ciphertext + tag + AAD context
```

- **Ciphertext:** dữ liệu đã được mã hóa.
- **Tag:** dùng để phát hiện thay đổi ciphertext/AAD/key/nonce sai; giải mã thất bại nếu xác thực không thành công.
- **Nonce:** trong AES-GCM thường dùng nonce 96 bit theo một chiến lược đảm bảo **không trùng dưới cùng key**.
- **AAD (Additional Authenticated Data):** thông tin không cần bí mật nhưng phải được ràng buộc với ciphertext, ví dụ `tenant_id`, `record_id`, `field_name`, schema version.
- **Key ID/version:** cho phép chọn đúng key khi decrypt và hỗ trợ rotation; bản thân key ID không phải key.

### 7.2. Nonce reuse có thể phá bảo mật

**Tái sử dụng cùng nonce với cùng key trong AES-GCM là lỗi nghiêm trọng.** Nó có thể phá tính bí mật và tính toàn vẹn của dữ liệu dưới các điều kiện nhất định. Không tạo nonce từ timestamp có độ phân giải thấp, `user_id % 1000` hoặc bộ đếm được reset sau restart mà không có thiết kế chống trùng.

Với nonce ngẫu nhiên 96 bit, vẫn cần đánh giá **ngân sách số lần mã hóa trên một key**, xác suất collision và hướng dẫn thư viện/chuẩn. Đối với workload lớn, chiến lược nonce/counter hoặc key rotation cần được thiết kế riêng; không nói “random 12 byte luôn an toàn vô hạn”.

### 7.3. AAD ngăn tráo ciphertext giữa các hàng/cột

Ví dụ nếu hai record dùng cùng key và cấu trúc, kẻ có quyền sửa DB có thể cố sao chép ciphertext từ tài khoản A sang tài khoản B. Nếu AAD ràng buộc `tenant_id`, `record_id` và `field_name`, việc đem ciphertext sang vị trí khác sẽ khiến xác minh tag **thất bại** khi decrypt theo AAD mong đợi.

**AAD phải được tạo từ ngữ cảnh đáng tin** của record được truy xuất, không lấy từ một field tùy ý do attacker gửi rồi mặc nhiên coi là chuẩn. Không phải mọi metadata đều cần AAD; lựa chọn phải theo threat model và lifecycle của row (ví dụ đổi primary key có thể làm dữ liệu không decrypt được nếu chưa re-encrypt).

### 7.4. Không tự thiết kế “AES + SHA-256” tùy tiện

Đừng tự nối `AES-CTR(plaintext)` rồi `SHA256(ciphertext)` để tạo “tag”: một digest không khóa không thể xác thực dữ liệu như MAC/AEAD đúng chuẩn.

Hãy dùng thư viện có AEAD được bảo trì, xác minh return của decrypt, từ chối ciphertext/tag malformed và phân loại lỗi mà không log plaintext/key/ciphertext dài không cần thiết.

## 8. Envelope encryption: dùng DEK để mã hóa dữ liệu và KEK để bảo vệ DEK

**Envelope encryption** thường được dùng khi ứng dụng cần mã hóa một field hoặc object nhưng không muốn đưa plaintext encryption key vào database.

### 8.1. Quy trình mã hóa

1. Ứng dụng hoặc KMS tạo một **DEK ngẫu nhiên** theo thuật toán/độ dài được phê duyệt.
2. Dữ liệu được mã hóa bằng DEK, thường qua AEAD.
3. DEK được **wrap/encrypt** dưới một KEK được quản lý trong KMS/HSM.
4. Database lưu **ciphertext + nonce/tag + wrapped DEK + key ID + metadata**, không lưu plaintext DEK.
5. Khi cần đọc, ứng dụng có quyền gọi KMS unwrap DEK, giải mã AEAD và kiểm tra tag/AAD.
6. Plaintext DEK tồn tại trong memory ứng dụng trong cửa sổ giải mã; cần giảm lifetime, copy và quyền truy cập.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant K as KMS/Key service
    participant DB as Database
    A->>K: Sinh/ủy quyền DEK và wrap dưới KEK
    K-->>A: DEK plaintext tạm + wrapped DEK
    A->>A: AEAD encrypt dữ liệu với nonce + AAD
    A->>DB: Lưu ciphertext/tag/nonce/wrapped DEK/key ID
    DB-->>A: Commit thành công
    Note over A,K: Quyền dùng KEK tách khỏi quyền đọc DB
    A->>DB: Đọc ciphertext và metadata
    DB-->>A: Ciphertext + wrapped DEK
    A->>K: Yêu cầu unwrap theo quyền và context
    K-->>A: DEK plaintext tạm nếu được phép
    A->>A: AEAD decrypt và verify tag/AAD
```

Đây là **một mô hình**, không phải một API chuẩn duy nhất. Một số KMS cung cấp **GenerateDataKey** trả về cả plaintext DEK và encrypted DEK, một số có API `encrypt/decrypt` với quy tắc payload riêng. Thiết kế phải theo provider/runtime thực tế.

### 8.2. Nên dùng một DEK cho bao nhiêu dữ liệu?

Có nhiều chiến lược:

- **Một DEK cho từng record/object:** phạm vi key hẹp, dễ quản lý nonce trong một số thiết kế, nhưng metadata và KMS operations có thể lớn.
- **Một DEK cho tenant hoặc nhóm dữ liệu:** giảm overhead, nhưng nếu DEK lộ thì nhiều record bị ảnh hưởng; nonce uniqueness và rotation phải được quản lý nghiêm ngặt.
- **Một DEK theo phiên/batch:** cân bằng overhead và blast radius; yêu cầu kế hoạch khóa/nonce/kết thúc batch.
- **Key derivation dưới secret master:** có thể phù hợp trong thiết kế được thẩm định, nhưng không tự tạo scheme KDF cho encryption key khi chưa hiểu miền sử dụng.

Với AES-GCM, dùng DEK riêng cho từng record và thực hiện một lần mã hóa trên mỗi DEK có thể đơn giản hóa quản lý nonce uniqueness. Tuy nhiên re-encrypt, cập nhật field và retry vẫn cần tạo DEK/nonce đúng quy tắc, không tái sử dụng một cặp key+nonce khi encrypt lại nội dung khác.

### 8.3. Key caching có đánh đổi

Nếu mỗi lần đọc cần gọi KMS, hệ thống có thể chịu latency/cost và phụ thuộc availability. Một số ứng dụng cache DEK đã unwrap trong memory với TTL nhỏ. Điều này giảm KMS load nhưng làm tăng **lifetime của plaintext key trong process**, nguy cơ heap/crash dump và khả năng decryption khi ứng dụng bị xâm nhập.

Không có quy tắc “cache DEK luôn sai” hoặc “cache DEK luôn tốt”. Cần xác định threat model, TTL, giới hạn số key, isolation và khả năng revoke trên KMS **có hiệu lực với key đã cache hay không**.

## 9. Thực hành Python: mã hóa một trường bằng AES-GCM và KMS giả định

Ví dụ dưới đây minh họa **phân tách DEK/KEK**, dùng AEAD có nonce và AAD. Nó **không tạo KMS thật**, không lưu database thật và không dùng password/credential production. Các hàm `wrap_key` và `unwrap_key` là giao diện trừu tượng phải được triển khai bằng KMS/HSM được phê duyệt.

```python
# Python minh họa cấu trúc, yêu cầu thư viện "cryptography".
# Không sao chép thẳng thành endpoint production.
import base64
import json
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_ID = "kms://example/production/customer-data/v3"
SCHEMA_VERSION = 1

def b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")

def b64d(value: str) -> bytes:
    return base64.b64decode(value, validate=True)

def make_aad(tenant_id: str, record_id: str) -> bytes:
    # Canonical encoding phải được version hóa và cố định.
    fields = {
        "field": "recovery_contact",
        "record_id": record_id,
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
    }
    return json.dumps(
        fields, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")

def encrypt_recovery_contact(
    plaintext: bytes,
    *,
    tenant_id: str,
    record_id: str,
    kms
) -> dict:
    if len(plaintext) > 16_384:
        raise ValueError("Input exceeds approved field limit")

    # Một DEK ngẫu nhiên riêng cho record này.
    dek = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)  # 96-bit nonce; đúng một encrypt/DEK.
    aad = make_aad(tenant_id, record_id)
    ciphertext_and_tag = AESGCM(dek).encrypt(
        nonce, plaintext, aad
    )

    # KMS phải kiểm tra quyền, key ID và encryption context.
    # Không lưu plaintext DEK vào database hoặc log.
    wrapped_dek = kms.wrap_key(
        key_id=KEY_ID,
        key_bytes=dek,
        encryption_context={
            "tenant_id": tenant_id,
            "purpose": "recovery_contact",
        }
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "key_id": KEY_ID,
        "wrapped_dek_b64": b64e(wrapped_dek),
        "nonce_b64": b64e(nonce),
        "ciphertext_b64": b64e(ciphertext_and_tag),
    }

def decrypt_recovery_contact(
    stored: dict,
    *,
    tenant_id: str,
    record_id: str,
    kms
) -> bytes:
    # Authorization cho tenant/record phải xảy ra TRƯỚC bước này.
    if stored["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported encrypted record format")
    if stored["key_id"] != KEY_ID:
        # Production có key registry/version được phê duyệt.
        raise ValueError("Key ID outside approved policy")

    dek = kms.unwrap_key(
        key_id=stored["key_id"],
        wrapped_key=b64d(stored["wrapped_dek_b64"]),
        encryption_context={
            "tenant_id": tenant_id,
            "purpose": "recovery_contact",
        }
    )
    plaintext = AESGCM(dek).decrypt(
        b64d(stored["nonce_b64"]),
        b64d(stored["ciphertext_b64"]),
        make_aad(tenant_id, record_id),
    )
    return plaintext

# Không print plaintext, DEK, wrapped key hay token.
# Không có KMS adapter ở đây: code là một hợp đồng thiết kế.
```

### 9.1. Vì sao ví dụ dùng AAD ràng buộc record?

`tenant_id`, `record_id`, tên trường và schema version được đưa vào AAD khi encrypt. Khi decrypt, ứng dụng tạo lại AAD từ **ngữ cảnh record đã được xác thực**. Nếu ciphertext của người A bị sao chép sang record B mà `record_id` khác, giải mã với AAD của B sẽ thất bại.

**Nhưng:** AAD không tự thực hiện authorization. Nếu server cho attacker chọn `tenant_id` hoặc `record_id` rồi dùng chúng để truy xuất dữ liệu không thuộc quyền, cần có **kiểm tra quyền độc lập** trước khi gọi KMS. Tag hợp lệ không chứng minh người gọi được phép xem plaintext.

### 9.2. Vì sao hàm mã hóa chỉ nhận bytes?

Một secret hoặc trường dữ liệu cần encoding rõ ràng. Nếu một service mã hóa UTF-8 nhưng service khác cố giải mã như UTF-16 hoặc tự `trim`, dữ liệu có thể biến đổi ngoài ý muốn. Nên xác định một encoding/schema version và test compatibility.

### 9.3. Những giới hạn của mã minh họa

- Mã chưa có KMS thật, DB transaction, retry và parser limit đầy đủ.
- `KEY_ID` cố định chỉ để minh họa; production cần key registry và hỗ trợ record có key version cũ.
- `os.urandom(12)` là nonce ngẫu nhiên 96 bit; vì mỗi record dùng **DEK mới và một lần encrypt**, ví dụ tránh tái dùng key+nonce. Với reuse một DEK cho nhiều record phải có chiến lược nonce riêng.
- KMS `wrap_key` có thể trả lỗi sau khi AES đã mã hóa; không nên lưu record ở trạng thái thiếu wrapped key. Transaction và retry phải được xử lý.
- DEK plaintext xuất hiện trong memory và có thể còn trong bản sao runtime; Python không bảo đảm zeroization. Không chụp raw heap dump từ service nhạy cảm.
- KMS adapter phải ràng buộc `encryption_context` cả khi wrap và unwrap, đồng thời kiểm soát quyền.
- Không cho người dùng tự cung cấp arbitrary `key_id`/KMS ARN khiến ứng dụng dùng key ngoài policy.
- Giải mã gặp tag sai phải **fail closed**, không trả dữ liệu bị sửa hay fallback sang plaintext.
- Không log raw exception/locals/đối tượng `stored` khi decrypt lỗi.
- Phạm vi được minh họa là **trường recovery contact**, không phải mật khẩu tài khoản.

### 9.4. Vì sao không mã hóa mật khẩu tài khoản theo mẫu này?

Nếu trường `plaintext` ở ví dụ là mật khẩu người dùng và backend lưu ciphertext có thể decrypt, key KMS bị lộ có thể làm lộ **tất cả password nguyên văn** được lưu theo key đó. Đó không phải thiết kế password verification phù hợp.

Đối với mật khẩu đăng nhập, sử dụng **Argon2id/bcrypt/scrypt/PBKDF2** có salt riêng và cost đã benchmark. Envelope encryption phù hợp hơn cho **dữ liệu mà nghiệp vụ thật sự cần lấy lại nguyên văn**, chẳng hạn contact details hoặc tài liệu, sau khi đã đánh giá quyền và khả năng truy vấn.

## 10. Index, search và phân tích dữ liệu bị ảnh hưởng như thế nào?

Mã hóa field-level có thể làm thay đổi đáng kể chức năng database.

### 10.1. Ciphertext không giữ được phép so sánh plaintext

Với AEAD và nonce ngẫu nhiên, cùng một plaintext được mã hóa nhiều lần thường cho ciphertext **khác nhau**. Điều này tốt cho việc tránh lộ **equality pattern**, nhưng khiến những truy vấn như:

```sql
-- Truy vấn plaintext không hoạt động trực tiếp trên
-- recovery_contact_ciphertext đã mã hóa AEAD.
SELECT user_id
FROM accounts
WHERE recovery_contact_ciphertext = :email_plaintext;
```

không có ý nghĩa như so sánh email nguyên bản. Không thể lấy ciphertext đã mã hóa bằng nonce mới rồi so equality để tìm row cũ.

### 10.2. Các phương án tùy yêu cầu tìm kiếm

- **Giải mã sau khi lọc tập row nhỏ** bằng tenant/account ID đã được xác minh; thích hợp khi không cần search toàn bộ dữ liệu.
- **Blind index** như HMAC với key riêng trên giá trị đã chuẩn hóa: hỗ trợ so khớp trong một số thiết kế, nhưng có rủi ro lộ equality/frequency và cần quản lý index key, normalization, rotation.
- **Tách metadata tối thiểu không nhạy cảm** để lọc trước khi decrypt nếu được phép.
- **Dùng một dịch vụ tìm kiếm được cấp quyền và bảo vệ tương đương** nếu yêu cầu truy vấn phức tạp, tránh tạo search index plaintext không kiểm soát.

**Deterministic encryption** cho kết quả lặp đối với cùng plaintext có thể hỗ trợ equality search nhưng **lộ mẫu trùng lặp**; với dữ liệu ít giá trị khả dĩ như trạng thái giới tính, mã vùng hoặc flag, tần suất có thể tiết lộ nhiều thông tin. Không dùng deterministic encryption như “AES-GCM với nonce cố định”: đây là thiết kế nguy hiểm.

### 10.3. Blind index không phải mật mã miễn phí

Một HMAC index hỗ trợ equality query, nhưng:

- Phải giữ key bí mật riêng khỏi DB.
- Cần chuẩn hóa đầu vào nhất quán, có version.
- Không bảo vệ hoàn toàn khỏi phân tích tần suất và metadata.
- Key rotation có thể yêu cầu xây dựng lại index.
- Không phù hợp để tự động hóa lookup password yếu bằng cách lưu `HMAC(password)` làm index trong analytics.

Quyết định thêm index mới nên được security và data engineering đánh giá. Không lưu plaintext copy “để query nhanh hơn” rồi tuyên bố dữ liệu đã mã hóa at rest.

### 10.4. Phân quyền giải mã có thể thay đổi ứng dụng

Nếu một worker chỉ cần kiểm tra sự tồn tại của account, đừng cấp quyền giải mã hồ sơ PII đầy đủ. Nếu một report cần dữ liệu thống kê, hãy cân nhắc aggregate/minimization trước khi decrypt hàng triệu record.

**Decrypt privilege** phải gắn với business purpose, account/tenant authorization và audit. Đưa ciphertext vào DB không tự biến mọi lệnh `decrypt_all()` thành hành vi hợp lệ.

## 11. Key lifecycle: tạo, cấp quyền, xoay vòng và hủy

### 11.1. Vòng đời một key

```mermaid
flowchart TD
    A["Tạo key trong KMS/HSM theo chính sách"]
    B["Gắn key ID, owner, scope, algorithm"]
    C["Cấp quyền encrypt/decrypt theo service identity"]
    D["Encrypt/unwrap với audit và context"]
    E["Theo dõi usage, phát hiện hành vi bất thường"]
    F{"Cần rotate/revoke?"}
    G["Tạo key version mới, đổi default cho ghi mới"]
    H["Rewrap DEK hoặc re-encrypt dữ liệu khi cần"]
    I["Kiểm tra restore, replica và legacy decrypt"]
    J["Disable key cũ theo kế hoạch"]
    K["Destroy key khi hết retention và đã xác minh"]
    A --> B --> C --> D --> E --> F
    F -- "Chưa" --> D
    F -- "Có" --> G --> H --> I --> J --> K
```

Không nên xóa key cũ ngay khi đổi key alias nếu vẫn còn backup, snapshot hoặc record chỉ decrypt được bằng key cũ. Việc hủy key có thể làm dữ liệu **không thể khôi phục**.

### 11.2. Rewrap DEK khác re-encrypt data

- **Rewrap:** giải bọc hoặc chuyển đổi **wrapped DEK** từ KEK cũ sang KEK mới, giữ nguyên plaintext DEK và ciphertext của data field. Thường nhẹ hơn và có thể dùng provider key re-encryption API.
- **Re-encrypt:** giải mã data rồi mã hóa lại bằng **DEK mới/nonce mới**, cập nhật ciphertext và metadata. Chi phí IO/CPU và phạm vi truy cập plaintext lớn hơn.
- **Rotate key material trong KMS:** tùy provider có thể là đổi version KEK trong backend và vẫn hỗ trợ decrypt ciphertext cũ; không đồng nghĩa đã thay DEK của mọi row.

Nếu **DEK plaintext** đã bị lộ, chỉ rewrap DEK dưới KEK mới **không làm DEK cũ bí mật trở lại**. Phải xem xét re-encrypt dữ liệu với DEK mới và đánh giá cả bản snapshot cũ đã lộ.

Nếu **KEK bị nghi lộ**, cần đánh giá mức kẻ tấn công có thể dùng KEK đó giải mã wrapped DEK hiện hữu, có nắm database snapshot hay không, cũng như chính sách rotate/revoke.

### 11.3. Khi restore dữ liệu từ backup cũ

Một backup ciphertext từ hai năm trước có thể dùng key version không còn là key mặc định. Disaster recovery phải có kế hoạch:

- Lưu giữ **khả năng decrypt** những version vẫn nằm trong retention hợp lệ.
- Giới hạn IAM của restore environment; không chia sẻ quyền production rộng.
- Xác minh key alias/region/account và wrapped DEK metadata đầy đủ.
- Test restore định kỳ bằng dữ liệu synthetic hoặc môi trường được phép.
- Sau restore, không tự bật API nhạy cảm trước khi kiểm tra quyền và session state.

Không thiết kế rotation mà chỉ test “encrypt/decrypt bản ghi vừa tạo”. Hệ thống phải **đọc được dữ liệu lịch sử** trong thời hạn cần giữ.

### 11.4. Hủy key là hành động rủi ro cao

Khi key bị hủy thực sự, ciphertext có thể trở thành không thể giải mã. Đây có thể là chủ đích khi xóa dữ liệu theo thiết kế *crypto-shredding*, nhưng không nên coi xóa key là cách xóa pháp lý/tuyệt đối trong mọi trường hợp.

Cần xem các bản sao plaintext đã được export, logs, caches, backup có key khác, bản sao DEK trong memory và chính sách retention. Hủy key trong KMS không xóa những bản plaintext đã được tạo bên ngoài KMS.

## 12. Encryption at rest cho backup, snapshot và disaster recovery

### 12.1. Những loại backup khác nhau

| Kiểu sao lưu | Điều cần xác minh |
|---|---|
| **Physical snapshot** | Snapshot ở dạng ciphertext? Key nào giải mã? Ai có quyền restore/copy/share? |
| **Logical SQL export** | File đầu ra có plaintext sau khi DB đọc dữ liệu không? Có lớp backup encryption riêng không? |
| **Continuous WAL/PITR archive** | Log được mã hóa ở đâu? Có giữ key đủ lâu cho restore tại thời điểm bất kỳ? |
| **Cross-region replication** | Key region khác, trust account, grants và failover policy |
| **Read replica** | Disk/TDE của replica có bật không? Ai có DB credentials? |
| **Data warehouse/CDC sink** | Dữ liệu đã được giải mã trước khi stream? Encryption/privacy của sink? |
| **Developer support snapshot** | Có dùng real production data không, key và retention có tương xứng không? |

Một **logical dump** được tạo qua SQL có thể chứa password hash, email hoặc recovery metadata **ở dạng rõ trong file dump**, dù underlying disk TDE luôn bật. Do đó phải mã hóa file backup/export ở một tầng phù hợp và quản lý key riêng.

### 12.2. Đừng nhầm encrypted backup với verified restore

Một backup được mã hóa nhưng không restore được là rủi ro availability. Cần kiểm thử cả:

1. Đọc/giải mã backup bằng key đúng.
2. Khôi phục database nhất quán về một thời điểm đã chọn.
3. Kiểm tra role/grants, kết nối DB và ứng dụng.
4. Xác minh password hash được preserve nguyên vẹn, gồm scheme/salt/cost.
5. Kiểm thử login synthetic bằng `verify`, không dùng password thật.
6. Kiểm tra rotation: backup cũ vẫn restore được sau thay key.
7. Kiểm tra KMS outage và quy trình khôi phục thay thế đã phê duyệt.

### 12.3. Blast radius của backup key

Nếu nhiều backup/tenant dùng cùng một KEK có quyền rộng, một lần lộ quyền KMS có thể cho phép đọc nhiều năm dữ liệu. Có thể phân vùng key theo tenant, môi trường, region hoặc data class để giảm phạm vi thiệt hại, với đánh đổi tăng complexity, cost và số bản key phải quản lý.

Không dùng **development key** để mã hóa backup production hoặc gửi backup production sang môi trường test có quyền giải mã lỏng hơn.

## 13. Password database: cần mã hóa gì và vẫn phải hash gì?

### 13.1. Bảng credential mẫu

Một thiết kế cơ bản có thể lưu:

```sql
-- Cấu trúc minh họa, không áp đặt schema cho mọi DB.
CREATE TABLE password_credentials (
    user_id BIGINT PRIMARY KEY,
    scheme VARCHAR(32) NOT NULL,
    encoded_hash TEXT NOT NULL,
    profile_version INTEGER NOT NULL,
    credential_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

`encoded_hash` tự mô tả hoặc các cột metadata phải đủ để verify bằng **salt và cost đã tạo record**. Khi đặt password mới, dùng salt riêng mới và profile KDF được phê duyệt.

Volume/TDE có thể mã hóa **physical storage** chứa bảng này. Kẻ lấy raw disk không có key khó đọc nội dung. Nhưng Auth service với quyền DB vẫn đọc được encoded hashes để verify, và dump logical có thể chứa chúng. Password hash cần **đủ mạnh độc lập với TDE**.

### 13.2. Có nên mã hóa thêm toàn bộ encoded password hash ở application layer?

Có thể có tổ chức muốn mã hóa stored hash thêm một lớp vì threat model cụ thể. Nhưng phải cân nhắc:

- Auth service cần **decrypt encoded hash trước khi verify**; ứng dụng bị chiếm hoặc có quyền decrypt vẫn đọc được hash.
- Mỗi login cần KMS call hoặc key cache, thêm latency, availability dependency và key lifecycle.
- Một sự cố KMS có thể khiến toàn bộ user **không thể login**, dù password DB vẫn hoạt động.
- Nếu key bị lộ cùng DB dump, lớp mã hóa thêm có thể mất giá trị.
- Cấu hình sai có thể làm mất khả năng nâng hash, reset hoặc khôi phục backup.
- Trong nhiều hệ thống, TDE + password KDF đúng chuẩn + quyền DB chặt mang lại cân bằng tốt hơn so với custom field encryption cho hash.

**Không khẳng định field-encrypt password hash luôn sai**, nhưng nó phải có threat model, review, backup/rotation và benchmark rõ. Không dùng một lớp AES tự viết để che việc password hash còn là MD5 hoặc SHA-1 nhanh.

### 13.3. Pepper có cùng vai trò với key mã hóa DB không?

Không. Pepper là bí mật server-side có thể tham gia quá trình tạo/verify password verifier; key TDE/DEK dùng để mã hóa dữ liệu lưu trữ. Chúng có **quyền, mục đích và vòng đời** khác nhau, không nên dùng chung một secret “cho tiện”.

Nếu đã dùng pepper, cần đánh giá nó có được bảo vệ riêng khỏi hash database hay không, có xuất hiện trong crash dump không, và có thể rotate mà không khóa toàn bộ user không. Pepper vẫn **không thay** salt riêng và KDF cost.

### 13.4. Đừng lưu mật khẩu bằng AES vì muốn “lấy lại cho người dùng”

Một hệ thống cung cấp tính năng **“xem lại mật khẩu hiện tại”** ở backend thường cho thấy mật khẩu có thể được giải mã hoặc lưu rõ. Điều này làm tăng rủi ro lộ nhiều mật khẩu khi key/admin account bị chiếm.

Luồng phù hợp là **đặt lại password** sau khi xác minh quyền, tạo hash mới với salt/cost mới, không gửi hoặc hiển thị password hiện tại từ database. Nếu người dùng muốn lưu password của chính họ, đó là vai trò của **password manager/vault** thiết kế cho người dùng, không phải tính năng giải mã password của Auth service.

## 14. Luồng đọc/ghi phải giữ ranh giới rõ ràng

### 14.1. Khi ghi dữ liệu

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Application
    participant K as KMS
    participant DB as Database/TDE
    U->>A: Dữ liệu nhạy cảm qua TLS
    A->>A: Authorization, validation, data minimization
    A->>K: Xin DEK/wrap hoặc encrypt theo policy
    K-->>A: Key material/handle theo hợp đồng
    A->>A: AEAD encrypt (nonce + AAD + tag)
    A->>DB: Ghi ciphertext + metadata
    DB->>DB: TDE/volume encrypt khi ghi storage
    DB-->>A: Commit result
```

Nếu là **password mới**, thay bước AEAD encrypt dữ liệu cần lưu bằng **password KDF hash + salt/cost mới**; không cần dùng application AEAD để lưu password có thể giải mã.

### 14.2. Khi đọc dữ liệu

1. Xác minh danh tính và **quyền xem đúng record/field** trước.
2. Truy vấn ciphertext với quyền DB tối thiểu.
3. Kiểm tra metadata version, key ID, nonce/tag/AAD format.
4. Xin unwrap/decrypt từ KMS theo service identity và context phù hợp.
5. Verify AEAD tag trước khi sử dụng plaintext.
6. Dùng plaintext trong phạm vi nghiệp vụ nhỏ nhất; không log/ghi queue ngoài.
7. Ghi audit ở mức event code, identity và purpose cần thiết, không ghi secret.

### 14.3. Khi giải mã thất bại

Một lỗi authentication tag có thể do ciphertext bị sửa, sai key/nonce/AAD, record bị tráo hoặc corruption. Không trả dữ liệu đã giải mã một phần, không thử fallback sang plaintext.

Không log `plaintext`, raw key hay toàn bộ object đã chứa secret để “dễ debug”. Có thể ghi `DECRYPT_TAG_INVALID`, `KEY_UNAVAILABLE`, `FORMAT_UNSUPPORTED`, record correlation ID đã phân quyền và key version (không có key material). Phân loại lỗi còn phục vụ incident detection, nhưng response cho người dùng không nên lộ key/tenant existence.

### 14.4. Transaction và retry

Nếu ứng dụng mã hóa dữ liệu rồi ghi DB thất bại, retry có thể dùng lại ciphertext **không đổi** khi nghiệp vụ cho phép. Nếu **mã hóa lại nội dung khác**, phải bảo đảm không tái sử dụng cặp key+nonce cũ.

Khi update một field đã mã hóa, nên dùng **credential/data version** hoặc transaction để tránh lost update, xử lý key rotation đồng thời và không ghi metadata của một version với ciphertext của version khác.

## 15. Hệ thống phân tán: phân quyền key theo service, tenant và môi trường

### 15.1. Không cấp `kms:decrypt` cho mọi người chỉ vì app dùng encryption

Cần tách:

- Service được phép **encrypt** dữ liệu mới.
- Service được phép **decrypt** một class/tenant/field cụ thể.
- Backup job được phép **copy ciphertext** nhưng không nhất thiết decrypt.
- Key administrator được phép rotate/quản trị policy nhưng không nhất thiết xem plaintext data.
- Auditor được phép đọc metadata/audit, không được xem key hoặc decrypted record.

Nhiều nền tảng hỗ trợ service account, role và **encryption context**. Sử dụng chúng để ràng buộc hành động với `tenant_id`, `data_class`, `purpose` theo hỗ trợ thật của nhà cung cấp; không tự coi encryption context là một lớp authorization độc lập đủ mạnh.

### 15.2. Tách môi trường development, staging, production

Production key và production ciphertext không nên được đưa tới dev/staging thiếu kiểm soát chỉ vì muốn debug. Nếu phải test migration/restore, ưu tiên dữ liệu **synthetic** và key riêng; nếu có data production đã ẩn danh thì vẫn phải đánh giá khả năng tái nhận diện và phạm vi key.

Không cho service development mượn quyền decrypt production qua shared KMS role. Tách account/project, key policy, logs, backup retention và operator permissions theo mức bảo vệ.

### 15.3. Multi-tenant và blast radius

Một lỗi authorization ở tầng ứng dụng có thể dẫn đến data leak dù ciphertext được mã hóa AEAD đúng. Phải xác minh **tenant binding** trước đọc/ghi; AAD có thể hỗ trợ ngăn tráo ciphertext nhưng không thay access control.

Có thể chia key theo tenant hoặc data class để giới hạn số record bị ảnh hưởng khi một key/role lộ. Tuy vậy điều này tăng số lượng key, API calls và khả năng lỗi restore/rotation. Chọn phân vùng dựa trên threat model và khả năng vận hành, không dùng “mỗi record một KMS key” như mặc định duy nhất.

### 15.4. KMS outage và khả năng đăng nhập

Khi KMS tạm thời không sẵn sàng:

- Volume/TDE đã mở có thể tiếp tục hoạt động trong một thời gian hoặc có thể bị ảnh hưởng lúc restart, tùy engine/provider; **không được giả định** luôn giống nhau.
- Application field decrypt có thể thất bại nếu không có DEK hợp lệ được cache.
- Backup restore hoặc key rotation có thể bị chặn.
- Nếu password hash bị mã hóa ở field layer và **mỗi verify cần decrypt**, login cũng có thể bị ảnh hưởng.

Không giải quyết outage bằng cách **ghi plaintext thay vì ciphertext** hoặc **bỏ password verification**. Cần chính sách fail closed, retry hữu hạn, circuit breaker phù hợp và runbook khôi phục khóa đã kiểm thử.

## 16. Khi dữ liệu bị lộ: encryption at rest giảm rủi ro đến mức nào?

Một quyết định về sự cố không thể chỉ dựa vào câu “database đã bật encryption”. Cần xác định **tập dữ liệu bị lộ là ciphertext hay plaintext**, key có bị chiếm và những truy cập nào thực sự xảy ra.

### 16.1. Phân loại hiện vật bị lấy

| Hiện vật bị lộ | Câu hỏi điều tra | Nguy cơ cần đánh giá |
|---|---|---|
| Raw encrypted volume snapshot | Snapshot có thực sự ở dạng ciphertext? Đối thủ có key grant không? | Rủi ro thấp hơn nếu key còn tách biệt, nhưng metadata cũng có thể nhạy cảm |
| Logical DB dump sau khi engine decrypt | Dump chứa `password_hash`, PII hoặc token gì? | Offline password guessing, lộ PII và credential metadata |
| Encrypted field values + wrapped DEKs | Có quyền unwrap hoặc KEK bị lộ không? | Phạm vi theo key, tenant, AAD, KMS grants |
| Database read-only account | DB engine có trả plaintext dưới TDE không? | TDE thường không ngăn đọc các cột được cấp quyền |
| KMS credentials/service identity | Quyền decrypt với key nào? Có dữ liệu ciphertext đi kèm không? | Có thể giải mã hàng loạt, tùy policy |
| Backup file không mã hóa | Được export từ DB ở dạng gì và lưu tại đâu? | Có thể lộ toàn bộ dữ liệu đã giải mã |
| Process dump/heap snapshot | Có DEK, password ứng viên, bearer token trong RAM? | Rò rỉ runtime nằm ngoài phạm vi at-rest |
| Encryption audit log | Có request và key ID/access pattern nào bất thường? | Tín hiệu xác minh và khoanh vùng, không thay bằng chứng đầy đủ |

### 16.2. Ví dụ đánh giá theo hai trường hợp

**Trường hợp A — ổ đĩa mã hóa bị lấy, key còn an toàn:** đối thủ chỉ có ciphertext từ volume, không có KEK/DEK hoặc môi trường mở khóa tương ứng. Layer at-rest có thể ngăn đọc dữ liệu lưu trữ, nếu thuật toán/cấu hình/quyền đúng. Vẫn phải kiểm tra có bản plaintext export hoặc core dump nào đi kèm không.

**Trường hợp B — SQL injection lấy logical export:** đối thủ có dữ liệu mà database trả về sau TDE, bao gồm encoded password hashes. Lúc này TDE **không chặn được** dữ liệu export, đối thủ có thể thực hiện offline guessing và khai thác PII. Password KDF, MFA/passkeys, chống lạm dụng và quy trình sự cố mới là lớp tiếp theo.

### 16.3. Hash database bị lộ thì phải làm gì?

Nếu dump chứa password hashes ở dạng sử dụng được:

1. Xác định scheme, salt/cost/version và số account bị ảnh hưởng.
2. Đánh giá thuật toán nhanh/legacy, mật khẩu yếu và dữ liệu đã có thể bị đối thủ đoán.
3. Phối hợp incident response, mật khẩu cần đặt lại, MFA/passkey và phát hiện credential stuffing.
4. Thu hồi session/refresh token theo threat model, nhất là nếu có token đi kèm.
5. Nâng KDF profile cho credential mới và thực hiện verify-then-rehash/reset có kiểm soát.
6. Kiểm tra backup snapshot cũ: rehash record hiện tại **không xóa bản dump đối thủ đã lấy**.
7. Không ghi hoặc gửi full password hashes cho các hệ thống analytics để “điều tra nhanh”.

Với plaintext password, mức rủi ro khác và có thể nghiêm trọng hơn; **không dùng lý luận “KDF rất chậm” để giảm mức độ của plaintext leak**.

## 17. Thiết kế quyền và bằng chứng kiểm soát để kiểm toán

### 17.1. Bản đồ kiểm soát cần chứng minh

Một quy trình review nên yêu cầu bằng chứng cho:

- Những database/volumes/backups **đang bật mã hóa thật**.
- Algorithm/key management được nhà cung cấp hỗ trợ và cấu hình theo chính sách.
- KMS key owner, key policy, grants, người có quyền decrypt/rotate/delete.
- Snapshot/export/replica/CDC có cùng cấp bảo vệ.
- Audit về create snapshot, restore, decrypt, key policy changes, object access.
- Khả năng key rotation và backup restore đã được diễn tập.
- Các exception: môi trường nào chưa mã hóa và thời hạn khắc phục.
- Trạng thái password KDF ở mức scheme/cost/salt/legacy account count.
- Bằng chứng logs/crash reporters không xuất password, token hoặc raw DEK.

Một screenshot có dòng “Encryption: Enabled” là **tín hiệu cấu hình**, không phải bằng chứng đầy đủ rằng mọi copy đã được mã hóa hoặc key access đã được giới hạn.

### 17.2. Chú ý tách nhiệm vụ

Nếu cùng một role có thể **export plaintext dữ liệu, decrypt toàn bộ ciphertext và disable audit**, tác động khi role bị chiếm sẽ rất lớn. Có thể phân tách:

- Data operator quản lý DB availability, không có quyền decrypt field PII hàng loạt.
- Key administrator quản lý lifecycle nhưng không có quyền đọc dữ liệu trong DB.
- Application identity decrypt theo tenant/purpose.
- Security auditor kiểm tra policy và access events, không được dùng secret.

**Tách quyền** có thể bị phá nếu app role được cấp quá rộng hoặc mọi người cùng có quyền impersonate app role. Cần kiểm tra quyền gián tiếp và workload identity, không chỉ danh sách user được gán role trực tiếp.

### 17.3. Tương quan audit nhưng không log bí mật

Ghi các sự kiện:

```text
ENCRYPTION_KEY_CREATED
KMS_DECRYPT_ALLOWED
KMS_DECRYPT_DENIED
KEY_POLICY_CHANGED
BACKUP_SNAPSHOT_CREATED
SNAPSHOT_SHARED
DATA_EXPORT_STARTED
DATA_EXPORT_COMPLETED
RESTORE_VALIDATION_PASSED
KEY_ROTATION_STARTED
KEY_ROTATION_COMPLETED
TAG_VERIFICATION_FAILED
```

Các event dùng **key ID, purpose, principal/role và correlation ID** ở mức cần thiết, không chứa plaintext password, raw DEK, refresh token hoặc full SQL data. Audit dữ liệu nhạy cảm phải có phân quyền, retention và chống sửa đổi phù hợp.

### 17.4. Không nhầm compliance checklist với độ an toàn tuyệt đối

Một yêu cầu tuân thủ có thể đòi at-rest encryption, nhưng không vì thế mà bỏ qua threat model: một SQL injection đã trả plaintext không tự biến mất bởi một compliance checkbox. Đánh giá kết quả phải kết hợp **cấu hình, quyền, kiểm thử thực tế và lớp password hashing**.

## 18. Hiệu năng và availability khi bật encryption

Mã hóa dữ liệu có chi phí CPU/IO/KMS, tùy tầng triển khai và khả năng hardware acceleration. Nhiều cloud volume/database hỗ trợ encryption với overhead nhỏ trong workload thường gặp, nhưng không nên khẳng định mọi nơi bằng 0.

### 18.1. Các nguồn chi phí

| Tầng | Nguồn overhead có thể có | Cách đo |
|---|---|---|
| Volume encryption | Crypto trên IO path, block access, key mount/unlock | Latency/IOPS throughput trước–sau theo tải |
| TDE | DB page encryption, cache/read/write/log behavior | Query p95/p99, checkpoint, WAL, CPU, restart |
| Field AEAD | Encrypt/decrypt mỗi record, data conversion | Độ trễ request theo kích thước payload |
| Envelope encryption | Xin/unwrap DEK, KMS quota/network calls | KMS latency, error, throttle, key cache hit |
| Key rotation | Rewrap/re-encrypt, IO, KMS/API quota | Job progress, DB locks, CPU, throughput |
| Restore backup | Decrypt backup, tải key lịch sử, data copy | RTO/RPO thực tế, restore success |
| KDF password | Argon2id/bcrypt/scrypt/PBKDF2 trước login | KDF RAM/CPU p95/p99, concurrency và queue |

**Password KDF** và **data encryption** có mục đích khác nhau. Nếu password login bị chậm khi bật field encryption cho thông tin người dùng, cần tách độ trễ KDF, DB read, KMS unwrap và session issuance để biết bottleneck thực.

### 18.2. KMS unavailable phải xử lý thế nào?

- Không chuyển thành **ghi plaintext** nếu KMS/field encryption bị lỗi.
- Không tự cho phép đọc field đã mã hóa mà không xác minh tag.
- Không cấp session khi đường password verify không thể hoàn thành theo chính sách.
- Có retry có giới hạn, backoff/jitter, circuit breaker và thông báo tạm thời phù hợp.
- Giữ việc kiểm soát slot/queue để tránh retry storm làm KMS và Auth service quá tải.
- Không cấp quyền `kms:decrypt` rộng hơn chỉ để “khắc phục lỗi”.

Một số workload có thể tiếp tục phục vụ tính năng **không cần decrypt** trong outage. Điều này phải được định nghĩa theo business capability, không gọi “fail open” cho đường đọc data nhạy cảm.

### 18.3. Key rotation lớn có thể gây write amplification

Nếu đổi DEK và re-encrypt hàng triệu row, database phải đọc ciphertext, giải mã, mã hóa lại và ghi phiên bản mới. Có thể phát sinh WAL/replication lag, lock contention, IOPS và KMS call spike.

Dùng **bounded concurrency, batch size, checkpoint, idempotency và CAS/version** để điều tiết tải. Không để rotation job làm nghẽn login/password reset. Tách mục tiêu **rewrap KEK** khỏi **re-encrypt toàn bộ data** trước khi quyết định chi phí.

### 18.4. Chỉ số để theo dõi

- Tỷ lệ field đã được mã hóa theo schema version.
- Tỷ lệ truy cập key/decrypt được cho phép và bị từ chối.
- KMS request latency, throttle và outage.
- AEAD tag failure rate, phân biệt lỗi data với lỗi key.
- Backup encryption coverage và tỷ lệ restore drill thành công.
- Số trường hợp export/replica không nằm trong chính sách.
- KDF/credential profile coverage, đặc biệt legacy password hashes còn được đăng nhập.
- Latency p95/p99 login, recovery và read/write nhạy cảm.
- Số lần key rotation thất bại, rewrap pending, key cũ còn dữ liệu phụ thuộc.

## 19. Migration: từ database không mã hóa sang encryption at rest

Một hệ thống đã hoạt động có thể cần nâng từ **plaintext storage** sang volume/TDE hoặc field-level encryption. Không nên làm thay đổi hàng loạt dữ liệu production mà không có kế hoạch backup/restore.

### 19.1. Quy trình chuẩn bị

1. **Kiểm kê** table, files, WAL, snapshots, backups, exports, CDC, read replicas.
2. **Phân loại data**: password hash, PII, reset token, encrypted fields, audit.
3. **Chốt threat model** và tầng encryption cần bật.
4. **Tạo key/role/KMS policy** ở môi trường phù hợp, test decrypt permissions.
5. **Test restore** và chiến lược rotation trên dữ liệu synthetic.
6. **Benchmark** IO/CPU/KMS quotas và sự thay đổi latency.
7. **Lập kế hoạch rollout** theo instance/volume/table hoặc cohort, có rollback hợp lệ.
8. **Kiểm tra mọi data path** trong lúc migration: old/new node, replica, export và app version.

### 19.2. Bật TDE/volume có thể cần thao tác hạ tầng

Một số engine/provider cho phép bật mã hóa bằng cách tạo volume/snapshot mới và migrate, một số có tính năng TDE được quản lý với quy trình riêng. Không tự đưa ra lệnh SQL hoặc cấu hình chung cho mọi database.

**Trước khi thao tác**, cần kiểm tra tài liệu và phiên bản của DB/OS/cloud hiện tại, có kế hoạch downtime/rollback, tính tương thích của backup và phương thức di trú. Việc đổi khóa hoặc thay volume ở production cần được thực hiện bởi nhóm có quyền vận hành phù hợp.

### 19.3. Field-level encryption migration

Nếu một cột trước đó lưu plaintext:

```text
Trạng thái cũ:
  recovery_contact_plaintext

Trạng thái chuyển:
  recovery_contact_plaintext (chỉ đọc migration có kiểm soát)
  recovery_contact_ciphertext
  encryption_key_id / wrapped_dek / nonce / schema_version

Trạng thái mới:
  chỉ ciphertext + metadata; xóa plaintext theo chính sách
```

Một lộ trình có thể:

1. Tạo schema mới.
2. Deploy code có thể đọc cả format cũ/mới nhưng **ghi mới chỉ format encrypted**.
3. Batch re-encrypt bản ghi cũ theo quota, với key/nonce mới và AAD đã được định nghĩa.
4. Cập nhật có điều kiện để tránh ghi đè thay đổi đồng thời.
5. Kiểm thử đọc/ghi, replay, rollback và AEAD tag verification.
6. Chỉ đóng đường đọc plaintext khi mọi record active đã nâng hoặc đã có trạng thái xử lý.
7. Xóa plaintext column, backup/export chứa plaintext theo retention, và audit những nơi chưa thể xóa.

**Cảnh báo:** drop cột plaintext không bảo đảm bản plaintext đã biến mất khỏi WAL, snapshot, bản sao lưu hoặc storage pages cũ. Cần chính sách xóa, retention và quản lý media/backup phù hợp.

### 19.4. Migration encryption không thay migration password hash

Nếu password hash legacy vẫn là MD5/SHA-1 nhanh, bật TDE **không làm stored verifier trở thành Argon2id**. Hai kế hoạch có thể song song, nhưng cần tách:

- **Migrate storage encryption:** bảo vệ byte trên disk và các bản copy.
- **Migrate password KDF:** thay cách tạo và verify hash từ password hợp lệ hoặc reset, có salt/cost mới.
- **Migrate recovery/session:** điều chỉnh token, MFA/passkeys và khả năng thu hồi theo threat model.

Nếu chỉ bật TDE mà bỏ KDF, một logical SQL dump vẫn có thể bị dò offline với chi phí của hash cũ.

## 20. Case study: “Đã bật TDE” nhưng vẫn lộ password hash

Một dịch vụ giả định chạy DB quan hệ managed cloud với:

- TDE/volume encryption đã bật cho primary database.
- Bảng `password_credentials` còn nhiều bcrypt cost thấp và một số `SHA256(password)` legacy.
- Auth service truy cập DB bằng tài khoản quá rộng, có quyền đọc cả tài khoản và bảng recovery.
- Một endpoint có SQL injection làm xuất được dữ liệu từ database đang hoạt động.
- Đội hỗ trợ tạo logical backup để điều tra rồi tải CSV lên object storage chưa bật mã hóa/ACL phù hợp.
- Nhóm vận hành tin rằng “TDE đã bảo vệ toàn bộ DB” và không ưu tiên điều tra nguy cơ offline guessing.

### 20.1. Nguyên nhân gốc

**Sai lầm 1 — nhầm lớp bảo vệ:** TDE bảo vệ block trên disk, không ngăn DB giải mã dữ liệu cho câu SQL được thực thi.

**Sai lầm 2 — quyền DB quá rộng:** ứng dụng có thể đọc nhiều hơn dữ liệu cần dùng cho một request.

**Sai lầm 3 — legacy password hashing:** `SHA256(password)` không có work factor, nên đối thủ có logical dump có thể đoán offline nhanh.

**Sai lầm 4 — export không được quản lý:** file CSV chứa dữ liệu đã được giải mã, lại được đưa ra nơi không có encryption/key policy/retention tương xứng.

**Sai lầm 5 — thiếu inventory:** không xác định export, backups và object storage cũng là nơi giữ dữ liệu cần bảo vệ.

### 20.2. Các bước khắc phục

1. Vá SQL injection bằng **parameterized queries**, review data-access layer và kiểm thử đầu vào.
2. Giảm DB privileges theo account và service; tách quyền đọc credential khỏi nghiệp vụ khác.
3. Chặn công cụ export tự do; quản lý logical backups với encryption/IAM/retention riêng.
4. Điều tra phạm vi dump bị lộ; đánh giá password scheme/cost và dữ liệu PII.
5. Chuyển hash legacy sang KDF chuyên dụng bằng verify-then-rehash hoặc reset được kiểm soát, không tự “bọc” digest cũ rồi coi đã di trú sạch.
6. Chọn target KDF profile theo benchmark CPU/RAM và bảo vệ KDF concurrency.
7. Kiểm tra MFA/passkeys, password reset, account takeover và session revocation.
8. Kiểm tra TDE, snapshot, cross-region backup và các role có quyền KMS decrypt.
9. Đo coverage cả **password KDF** lẫn **encryption at rest**, không gộp chúng thành một điểm.

### 20.3. Kết quả mong muốn

Đội vận hành phải trả lời được hai câu riêng biệt:

- Nếu kẻ tấn công chỉ lấy **raw disk/snapshot encrypted**, họ có key để đọc nội dung không?
- Nếu kẻ tấn công lấy **logical password hash dump**, mức chi phí dò đoán offline của từng verifier là gì và lớp bảo vệ login/recovery còn lại ra sao?

Nếu hai câu có câu trả lời khác nhau, đó là bình thường: **hai loại công nghệ giải quyết hai threat model khác nhau**.

## 21. Ma trận kiểm thử và xác minh

### 21.1. Kiểm thử at-rest encryption

| Kiểm thử | Kỳ vọng an toàn |
|---|---|
| Volume được tháo/mất key | Không thể đọc dữ liệu từ ciphertext bằng đường khôi phục trái phép |
| Snapshot được copy sang account khác | Không thể restore/decrypt khi thiếu key grant phù hợp |
| Logical SQL export | File đầu ra được phân loại/mã hóa riêng; không dựa vào TDE nguồn |
| Read replica/cross-region | Encryption policy và key permission ở đúng vùng/account |
| Backup theo lịch/PITR | WAL/log và snapshots thuộc phạm vi mã hóa, restore test thành công |
| Database crash/log/temporary files | Không xuất plaintext vào kho ngoài phạm vi kiểm soát |
| KMS key bị disabled trong môi trường test | Hệ thống fail theo thiết kế, không ghi plaintext fallback |
| Key rotation qua nhiều version | Data cũ vẫn decrypt được đúng thời hạn; key mới dùng cho ghi mới |
| Record AEAD bị sửa ciphertext/tag | Decrypt fail, không trả dữ liệu |
| Record bị tráo `tenant_id`/`record_id` | AAD/authorization ngăn cross-tenant substitution |
| Nonce generation/retry | Không reuse nguy hiểm key+nonce; metadata nhất quán |
| Data migration backfill | Không còn plaintext active/đường đọc plaintext không được phê duyệt |
| Read/write performance | p95/p99, KMS/DB latency và retry trong guardrail |
| KMS audit | Có thể xác định principal, action, scope; không log raw key |
| Restore backup key cũ | Khôi phục thành công ở sandbox được phép với quyền tối thiểu |

### 21.2. Kiểm thử password hashing và authentication

| Kiểm thử | Kỳ vọng |
|---|---|
| Password mới | KDF chuyên dụng + salt riêng + cost đã phê duyệt |
| Password cũ | Verify bằng salt/cost đã lưu, rehash khi đủ điều kiện |
| Hash record malformed | Fail an toàn, không chấp nhận thông số KDF ngoài policy |
| DB dump giả định bị lộ | KDF còn chống offline guessing theo giả định được công bố |
| Đổi/reset password | Xác minh quyền, tạo hash mới, revocation theo chính sách |
| SQL injection synthetic | Không cho lấy nhiều hơn quyền, dùng query parameter |
| KMS/TDE outage | Không bỏ qua password verification hoặc mở plaintext fallback |
| Export/logging | Không ghi plaintext password, pepper, JWT, reset token hay full hash |
| Browser/mobile | TLS, không gửi secret vào analytics/session replay |
| Session after password change | Token được từ chối theo auth epoch/expiry/revocation đã thiết kế |

### 21.3. Vì sao không thử với credential thật?

Dùng **dữ liệu synthetic** và tài khoản test. Đừng xuất password hash của người dùng hoặc tạo dump production gửi cho vendor chỉ để chứng minh mã hóa. Một thử nghiệm bảo mật làm phát tán credential thật có thể tạo sự cố mới.

Kiểm chứng nên ưu tiên điều kiện có thể quan sát **mà không cần biết mật khẩu nguyên văn**: metadata scheme/salt/cost, quyền KMS, audit, file encryption state, synthetic restore và kết quả KDF verify trên credential giả.

### 21.4. Không thể chứng minh tất cả nguy cơ chỉ bằng “không thấy plaintext trong một snapshot”

Một phép grep không tìm thấy password trong ciphertext có thể là dấu hiệu mong đợi, nhưng không chứng minh:

- Khóa không bị lộ hoặc cấp quyền sai.
- Logical export/CDC không có bản plaintext khác.
- KMS key rotation sẽ giữ dữ liệu đọc được.
- TDE ngăn SQL injection.
- Password hashes có đủ work factor.
- Crash dump không chứa token/password.

Phải kiểm tra **end-to-end control plane, data plane và vòng đời bản sao**.

## 22. Những nhầm lẫn phổ biến

| Nhầm lẫn | Giải thích đúng |
|---|---|
| “Bật TDE thì không cần bcrypt/Argon2id” | TDE bảo vệ storage; password KDF bảo vệ verifier khỏi dò offline |
| “Encryption at rest ngăn SQL injection” | SQL trên DB đang mở thường nhận dữ liệu đã giải mã |
| “AES-256 cho password tốt hơn password hash” | Nếu có thể decrypt password, key lộ có thể lộ hàng loạt plaintext |
| “Salt chính là encryption key” | Salt không cần bí mật; key/pepper phải bảo vệ riêng |
| “Có KMS là khóa không vào RAM” | Envelope encryption có thể nhận plaintext DEK trong process |
| “Key ở cùng DB là ổn vì database đã mã hóa” | Người lấy DB và key có thể giải mã |
| “Mọi backup tự mã hóa vì source DB bật TDE” | Logical export có thể là plaintext, cần bảo vệ riêng |
| “Full disk encryption bảo vệ khi máy đang unlock” | Process có quyền đọc có thể thấy plaintext file |
| “Một minidump không thể chứa DEK/token” | Vùng nhớ được chụp có thể chứa key và secret |
| “Cùng nonce AES-GCM dùng lại không sao” | Nonce reuse dưới cùng key có thể phá bí mật/toàn vẹn |
| “Authentication tag là hash của plaintext” | AEAD tag phải được tạo/xác minh theo thuật toán và key đúng |
| “AAD không cần server authorization” | AAD ràng buộc context, không quyết định quyền truy cập |
| “Mã hóa ngẫu nhiên vẫn search equality trực tiếp” | Ciphertext thay đổi theo nonce; cần thiết kế query khác |
| “Deterministic encryption không rò thông tin” | Có thể lộ equality/frequency, đặc biệt miền giá trị nhỏ |
| “Rewrap DEK là đổi cả DEK đã lộ” | Rewrap chỉ thay lớp bảo vệ key; DEK lộ cần đánh giá re-encrypt |
| “Rotate KEK xong có thể hủy key cũ ngay” | Backup/record cũ có thể không decrypt được |
| “Xóa cột plaintext xóa hết bản sao” | WAL/snapshot/backup/export có thể vẫn chứa plaintext |
| “Key được gọi là customer-managed luôn an toàn hơn” | IAM, grants, rotation, backup và blast radius quyết định thực tế |
| “Mọi data class cần một key chung cho đơn giản” | Key chung làm tăng blast radius; tách theo rủi ro có thể phù hợp |
| “Passkey làm database encryption không cần thiết” | PII, session/recovery data và backup vẫn cần bảo vệ |

## 23. Checklist triển khai và câu hỏi tự kiểm tra

### 23.1. Checklist threat model và thiết kế

- [ ] Đã xác định tài sản cần bảo vệ: password hash, PII, recovery metadata, session tokens và backup.
- [ ] Phân biệt storage thief, DB SQL reader, app compromise và KMS key compromise.
- [ ] Chọn volume/TDE/field encryption dựa trên threat model, không chỉ tính năng có sẵn.
- [ ] Mọi password credential dùng Argon2id/bcrypt/scrypt/PBKDF2 với salt/cost được phê duyệt; không lưu password bằng mã hóa có thể đảo ngược.
- [ ] Đã lập bản đồ WAL/logs, temporary files, snapshots, logical exports, CDC, replicas và analytics.
- [ ] Quyền DB và decrypt được tách theo service/tenant/data class khi cần.
- [ ] KEK/DEK được bảo vệ và quản lý key ID/version đúng; không lưu plaintext key cùng dữ liệu.
- [ ] Nếu dùng AEAD, thuật toán từ thư viện chuẩn, nonce unique theo key, tag được verify, AAD ràng buộc ngữ cảnh cần thiết.
- [ ] Không sử dụng AES-GCM với nonce cố định để tạo deterministic encryption.
- [ ] Có thiết kế index/search cho field ciphertext, đánh giá equality/frequency leakage.
- [ ] Có response an toàn khi decrypt/tag/KMS lỗi, không plaintext fallback.

### 23.2. Checklist vận hành

- [ ] TDE/volume encryption thực sự bật ở primary, backup, replica và region theo policy.
- [ ] Logical export được mã hóa riêng và không tải lên bucket công khai.
- [ ] KMS grants, key administrators, decrypt callers và snapshot sharing được audit định kỳ.
- [ ] Key rotation phân biệt KEK rewrap với DEK re-encryption; không hủy key cũ quá sớm.
- [ ] Backup restore và PITR được diễn tập với key version cũ trên môi trường được phép.
- [ ] Đo p95/p99 KMS, DB, decrypt và password KDF riêng biệt.
- [ ] Migration dùng version/CAS và bounded concurrency; không gây sập Auth service.
- [ ] Logs/APM/crash reports không chứa password ứng viên, raw DEK, pepper, token hay full hash.
- [ ] Có cảnh báo decrypt bất thường, key policy change, snapshot share và export trái phép.
- [ ] Có runbook cho KMS outage, key compromise, ciphertext corruption và database dump leak.
- [ ] Data retention và backup lifecycle giải quyết bản sao plaintext cũ sau migration.
- [ ] Test đầy đủ với synthetic credentials, không dùng dump production chưa được phê duyệt.

### 23.3. Câu hỏi tự kiểm tra

1. Encryption at rest bảo vệ trước loại kẻ tấn công nào và không bảo vệ trước loại nào?
2. Vì sao một database bật TDE vẫn có thể trả password hashes qua câu SQL `SELECT`?
3. Password hashing khác encryption thông thường thế nào về khả năng đảo ngược?
4. Vì sao password mới phải dùng KDF chuyên dụng dù toàn volume đã mã hóa?
5. Sự khác biệt giữa volume encryption, TDE và field-level encryption là gì?
6. Một logical SQL dump có tự được mã hóa khi primary DB bật TDE không?
7. KEK, DEK và wrapped DEK có vai trò khác nhau như thế nào?
8. Vì sao không được lưu plaintext DEK/KEK trong cùng backup với ciphertext?
9. Một KMS có thể trả plaintext DEK cho ứng dụng không? Điều đó tạo rủi ro gì với memory dump?
10. AEAD giải quyết thêm vấn đề gì so với mã hóa chỉ giữ bí mật?
11. Nonce AES-GCM tái sử dụng dưới cùng key nguy hiểm như thế nào?
12. AAD có thể giúp ngăn tráo ciphertext giữa các tenant/row ra sao?
13. Vì sao AAD không thay thế authorization theo tài khoản?
14. Mã hóa field bằng nonce ngẫu nhiên ảnh hưởng tới equality search thế nào?
15. Blind index có những giới hạn và rủi ro gì?
16. Rewrap DEK khác re-encrypt data như thế nào?
17. Nếu plaintext DEK từng bị lộ, chỉ đổi KEK có đủ không?
18. Vì sao không thể hủy key cũ ngay sau rotation nếu backup cũ vẫn cần restore?
19. Khi KMS unavailable, những cách fallback nào là không an toàn?
20. Vì sao xóa cột plaintext chưa bảo đảm dữ liệu đã biến mất khỏi WAL và snapshot?
21. Password salt, pepper và data encryption key có mục đích và độ bí mật khác nhau ra sao?
22. Khi database dump đã giải mã bị lộ, các lớp bảo vệ nào còn quan trọng nhất?
23. Làm thế nào phân biệt account-level password hash coverage và encrypted-storage coverage?
24. Những nguồn rò rỉ nào còn tồn tại ngoài encrypted data files?
25. Làm thế nào kiểm thử encryption at rest mà không phải phát tán password/hash thật?

**Ghi nhớ:** **Encryption at rest và password hashing là hai lớp bảo vệ độc lập nhưng bổ sung cho nhau.** Volume/TDE và mã hóa backup giúp bảo vệ dữ liệu khi phương tiện lưu trữ hoặc bản sao ciphertext bị lấy mà khóa không bị lộ; field-level AEAD có thể bảo vệ thêm một số trường trước người chỉ có quyền đọc database nhưng không có quyền decrypt. Tuy vậy, SQL injection, ứng dụng bị chiếm, export plaintext, core dump và key compromise vẫn cần các phòng vệ riêng. Password tài khoản phải được lưu bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt riêng và cost phù hợp**, không lưu bằng encryption có thể giải mã. Kết quả an toàn phụ thuộc **quản lý khóa, quyền truy cập, bản sao lưu, khôi phục, rotation, giám sát và kiểm thử thực tế**, chứ không chỉ vào việc đánh dấu “encryption enabled”.
