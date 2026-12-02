# Encryption backup cho dữ liệu password verifier

## 1. Vì sao backup cơ sở dữ liệu xác thực cần mã hóa?

Backup giúp khôi phục dịch vụ sau lỗi phần cứng, thao tác xóa nhầm, ransomware, hỏng dữ liệu hoặc sự cố ở một vùng triển khai. Nhưng backup của hệ thống xác thực thường chứa **password verifier**, email/identifier, trạng thái MFA, reset metadata, session-related data và đôi khi cả thông tin phân quyền. Nếu bản sao này bị đánh cắp, kẻ tấn công có thể mang dữ liệu ra khỏi hệ thống và phân tích **ngoại tuyến** mà không bị rate limit của login API.

Bài **“Encryption backup”** thuộc chương **Backup và khôi phục** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh **Argon2id, bcrypt, scrypt, PBKDF2**; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Điểm cần hiểu ngay từ đầu:

- **Password hashing** là phép biến đổi một chiều có chủ đích, dùng để xác minh password ứng viên. Verifier nên dùng KDF chuyên dụng có salt và work factor, ví dụ Argon2id.
- **Backup encryption** bảo vệ bản sao dữ liệu khi lưu trữ; nếu muốn bảo vệ dữ liệu trên đường truyền, pipeline còn cần TLS hoặc mã hóa end-to-end trước khi upload. Đây là lớp kiểm soát truy cập và bảo mật dữ liệu khác với KDF.
- Mã hóa backup **không thay thế** password hashing an toàn; password hashing **không thay thế** mã hóa backup.
- Khi backup được giải mã để restore, các verifier lại có thể được truy cập như dữ liệu trong DB. Cần bảo vệ cả khóa, quyền restore và môi trường khôi phục.

> **Nguyên tắc:** Mã hóa mọi bản backup chứa credential data bằng cơ chế đã được quản lý, giữ khóa giải mã tách khỏi bản backup, giới hạn quyền đọc/restore, kiểm tra tính toàn vẹn và thường xuyên diễn tập khôi phục. Đồng thời tiếp tục dùng password KDF chậm/memory-hard phù hợp cho từng verifier.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định dữ liệu nhạy cảm trong full backup, snapshot, WAL/transaction log, replica, export và bản sao DR.
2. Phân biệt **encryption at rest**, **encryption in transit**, password hashing và mã hóa application-level.
3. Thiết kế **envelope encryption** với data encryption key (DEK) và key encryption key (KEK) do KMS/HSM quản lý.
4. Chọn authenticated encryption phù hợp, hiểu vai trò nonce, tag, AAD và quản lý khóa.
5. Thiết kế vòng đời key, rotation, key disable/revoke và khả năng giải mã các backup lịch sử.
6. Bảo vệ backup khỏi xóa/sửa trái phép bằng immutable/offline copies, integrity checks và quyền tối thiểu.
7. Khôi phục có kiểm soát mà không làm lùi credential epoch, hồi sinh mật khẩu đã reset hoặc mở lại verifier legacy.
8. Xác định RPO/RTO, kiểm tra restore, giám sát và xử lý sự cố rò rỉ backup/key.

## 2. Threat model: những gì backup có thể làm lộ?

Một backup không chỉ chứa bảng `users`. Nó có thể chứa cả schema, index, dữ liệu phụ trợ và lịch sử thay đổi. Phạm vi cần kiểm kê:

| Thành phần | Dữ liệu có thể có | Rủi ro nếu bị lộ |
| --- | --- | --- |
| **Full database backup** | User identifiers, password verifier, salt, KDF metadata, MFA state, reset state | Dò password ngoại tuyến, chiếm tài khoản nếu mật khẩu yếu/tái sử dụng |
| **Incremental/differential backup** | Các row thay đổi, verifier mới/cũ, trạng thái account | Lộ credential vừa reset hoặc lịch sử nhạy cảm |
| **WAL/redo/binlog** | Giá trị cột thay đổi, statement hoặc transaction metadata tùy cấu hình | Có thể tái dựng verifier hoặc dữ liệu credential đã cập nhật |
| **Volume/storage snapshot** | Toàn bộ DB files, cache, temp hoặc page data | Rò dữ liệu ngoài phạm vi export thông thường |
| **Read replica/DR replica** | Bản sao gần như đầy đủ của DB | Mở rộng số nơi cần bảo vệ |
| **Logical export/CSV/ETL** | Bảng hoặc cột được trích xuất | Dễ bị tải về laptop, analytics hoặc object storage rộng quyền |
| **Application/config backup** | DB connection config, key IDs, secret references, có thể có secret bị cấu hình sai | Kết hợp với DB backup có thể giúp giải mã hoặc truy cập hệ thống |
| **Support/debug dump** | SQL dumps, diagnostic bundles, crash data | Verifier và dữ liệu cá nhân đi ra ngoài backup platform |
| **Password history** | Verifier cũ theo nhiều thuật toán/cost | Tăng lượng vật liệu có thể thử offline |

### 2.1. Đối phương có thể làm gì sau khi lấy backup?

Nếu backup chứa password verifier, kẻ tấn công có thể:

1. Phân tích định dạng và nhận biết Argon2id, bcrypt, scrypt, PBKDF2 hoặc hash nhanh legacy.
2. Thử password phổ biến, từ điển, biến thể và password đã rò rỉ từ dịch vụ khác.
3. Chạy phép tính KDF trên GPU/CPU/máy riêng mà không bị login rate limit, lockout hoặc MFA challenge của hệ thống.
4. Ưu tiên tài khoản có verifier dùng hash nhanh, salt yếu, cost thấp hoặc không có salt.
5. Dùng password tìm được để thử **credential stuffing** ở các dịch vụ khác nếu người dùng tái sử dụng mật khẩu.

Argon2id có memory cost và work factor phù hợp làm tăng chi phí đoán offline, nhưng không biến password yếu thành bí mật tuyệt đối. **Mã hóa backup** bổ sung một lớp ngăn attacker đọc verifier khi chưa có quyền/khóa giải mã.

### 2.2. Mã hóa backup không xóa rủi ro sau khi restore

Khi backup được giải mã để restore, DB cần hoạt động và ứng dụng phải truy cập dữ liệu. Nếu môi trường restore không được cô lập, dùng quyền quá rộng hoặc giữ bản DB tạm lâu dài, dữ liệu lại có thể bị lộ. Vì vậy threat model phải bao gồm **backup creation → transfer → storage → key access → restore → cleanup**.

## 3. Phân biệt password hashing, backup encryption và transport encryption

| Cơ chế | Mục đích | Có thể giải mã ngược? | Ví dụ |
| --- | --- | --- | --- |
| **Password hashing/KDF** | Xác minh password ứng viên | Không có phép giải mã để lấy password gốc | Argon2id, bcrypt, scrypt, PBKDF2 |
| **Backup encryption** | Bảo vệ file/bản sao DB khỏi người không có khóa | Có, khi được cấp khóa hợp lệ | AES-256-GCM hoặc cơ chế managed backup encryption |
| **Encryption in transit** | Bảo vệ dữ liệu trên đường truyền | Endpoint có thể đọc sau khi TLS kết thúc | TLS giữa DB, backup agent, object storage |
| **Application-level encryption** | Bảo vệ một số field ngay cả khi DB/storage được truy cập | Có qua service/key có quyền | Envelope encryption cho token hoặc field đặc biệt |
| **Digital signature/MAC** | Xác thực nguồn gốc/toàn vẹn dữ liệu | Không phải mã hóa | HMAC hoặc chữ ký số cho manifest |

Một password verifier được tạo bằng Argon2id **không được mã hóa để ứng dụng “giải mã” lấy lại password**. Khi backup, ứng dụng hoặc backup platform mã hóa file/volume/stream chứa verifier. Khi restore, giải mã backup trả lại **verifier**, không trả lại mật khẩu rõ.

### 3.1. Mô hình nhiều lớp

```mermaid
flowchart TD
    A["User password"] --> B["Argon2id + unique salt + approved cost"]
    B --> C["Password verifier stored in credential DB"]
    C --> D["DB backup / snapshot / WAL"]
    D --> E["Backup encryption with DEK"]
    E --> F["DEK wrapped by KMS/HSM KEK"]
    F --> G["Encrypted backup object"]
    G --> H["Restore authorization + key access"]
    H --> I["Decrypt backup into isolated restore environment"]
    I --> J["Restore verifier DB; still one-way password verifier"]
```

**Không có bước nào chuyển password verifier trở lại password gốc.** Việc xác minh đăng nhập sau restore vẫn chạy đúng password KDF trên candidate do người dùng cung cấp.

### 3.2. Ba lớp mã hóa backup thường gặp

| Cách triển khai | Dữ liệu được mã hóa ở đâu? | Bảo vệ tốt trước | Giới hạn chính |
| --- | --- | --- | --- |
| **Storage/server-side encryption (SSE)** | Storage service hoặc volume mã hóa khi ghi xuống media | Mất cắp media, truy cập trực tiếp tầng lưu trữ thấp | Principal có quyền đọc object qua API thường vẫn nhận plaintext; không tự bảo vệ trước credential bị chiếm |
| **Database/backup-native encryption** | DB engine hoặc backup tool mã hóa file/stream trước khi ghi | Người chỉ đọc file backup hoặc object mà không có key | Phải quản lý key/version và tương thích công cụ restore |
| **Client-side/envelope encryption** | Backup agent mã hóa trước khi gửi ciphertext tới storage | Storage account/object reader không có quyền KMS unwrap | Backup process vẫn xử lý plaintext và DEK; cần thiết kế nonce, manifest, restore và key lifecycle |

Các lớp này có thể được kết hợp, nhưng cần ghi rõ **lớp nào đang bảo vệ threat nào**. SSE thường là baseline hữu ích; client-side/envelope encryption tạo ranh giới khác khi tổ chức muốn tách quyền đọc storage khỏi quyền giải mã. Mã hóa hai lần không tự động làm hệ thống an toàn gấp đôi và có thể làm restore/key rotation phức tạp nếu không có runbook.

**TLS vẫn là một lớp riêng:** SSE ở đích không chứng minh file được bảo vệ trên đường truyền từ DB tới backup service. Dùng TLS cho các chặng truyền, hoặc mã hóa client-side trước khi ciphertext rời khỏi vùng tin cậy.

## 4. Dữ liệu nào phải được mã hóa trong backup?

Chính sách nên dựa trên **phân loại dữ liệu và khả năng tái dựng**, không chỉ tên file có chữ “backup”.

### 4.1. Phạm vi tối thiểu cho hệ thống xác thực

- **Credential tables:** current verifier, format, salt/cost nếu lưu riêng, policy version, key reference, revision/epoch.
- **Password history:** verifier cũ, timestamp và metadata chính sách.
- **Account recovery:** reset token state, recovery code verifier, recovery contact và audit cần thiết.
- **MFA:** secret TOTP, recovery codes, thiết bị/trạng thái authenticator, key reference.
- **Session/security state:** refresh-token hashes, revocation state, credential epoch, security stamp.
- **Identity/profile:** email, phone, user identifiers, account state, liên kết SSO/passkey.
- **Transaction logs:** WAL, redo, binlog, CDC và transaction archives có thể chứa giá trị cột.
- **Configuration/metadata:** schema, backup manifest, key IDs, policy version; kiểm tra để không chứa secret thô.

### 4.2. Đừng quên dữ liệu phát sinh ngoài full backup

Một số hệ thống mã hóa full backup nhưng để **WAL archive hoặc logical export** ở bucket khác không mã hóa. Một số hệ thống snapshot volume nhưng không mã hóa thư mục temporary export hoặc support bundle. Kiểm kê phải liệt kê:

| Nguồn | Kiểm tra |
| --- | --- |
| Full backup | Encryption enabled, key ID, retention, access policy |
| Incremental/differential | Cùng mức bảo vệ như full backup; dependency tới base backup |
| WAL/redo/binlog archive | Có thể replay và chứa credential updates; mã hóa, integrity và quyền riêng |
| Snapshot volume | Encryption key, account/project, cross-region copy |
| Export thủ công | Quy trình phê duyệt, mã hóa file, TTL, xóa sau sử dụng |
| Replication/CDC | TLS, auth, storage encryption, retention và DLQ |
| Local staging | Disk encryption, quyền thư mục, cleanup và tránh temp file lâu dài |
| Backup catalog/manifest | Không chứa key material; vẫn hạn chế vì lộ topology/metadata |

### 4.3. Backup của password history có thể nhạy cảm hơn current verifier

Password history thường giữ verifier của nhiều mật khẩu trước. Một backup cũ có thể chứa **mật khẩu cũ mà người dùng vẫn tái sử dụng ở nơi khác**, hoặc verifier legacy yếu hơn current policy. Đừng nghĩ history chỉ phục vụ chính sách nội bộ nên ít nhạy cảm. Phải áp dụng cùng hoặc cao hơn mức bảo vệ backup credential DB và retention rõ ràng.

## 5. Envelope encryption: mô hình khuyến nghị

Một mô hình phổ biến là **envelope encryption**:

- **DEK (Data Encryption Key):** khóa dữ liệu được tạo ngẫu nhiên để mã hóa một backup object hoặc một phần dữ liệu.
- **KEK (Key Encryption Key):** khóa quản lý ở KMS/HSM dùng để wrap/unwrap DEK.
- **Ciphertext:** backup đã được mã hóa bằng DEK.
- **Wrapped DEK:** DEK đã được mã hóa/bọc bởi KEK, được lưu cùng metadata của object.
- **Manifest:** mô tả format, algorithm, nonce, tag, wrapped key reference, checksum và version — không chứa plaintext key.

```mermaid
sequenceDiagram
    participant B as Backup service
    participant K as KMS/HSM
    participant S as Backup storage
    B->>K: GenerateDataKey / wrap DEK under KEK
    K-->>B: Plaintext DEK (quyền hạn có kiểm soát) + Wrapped DEK
    B->>B: AEAD encrypt backup using DEK
    B->>S: Ciphertext + wrapped DEK + manifest
    Note over B,S: Không ghi plaintext DEK vào log hoặc disk tạm
    S-->>B: Encrypted backup khi restore
    B->>K: Unwrap DEK theo quyền restore
    K-->>B: Plaintext DEK có thời hạn trong memory
    B->>B: Authenticate/decrypt và kiểm tra manifest
    B->>B: Cleanup DEK/buffer theo khả năng runtime
```

**Lưu ý:** KMS thường có API sinh data key trả cả plaintext DEK và bản wrapped; hoặc cung cấp thao tác encrypt/decrypt tùy sản phẩm. Trong trường hợp plaintext DEK được trả về ứng dụng, process có thể truy cập khóa trong RAM. Envelope encryption giảm nhu cầu lưu key lâu dài cùng dữ liệu nhưng không tự làm ứng dụng “không bao giờ thấy khóa”.

### 5.1. Tại sao không dùng một khóa tĩnh nhúng trong script backup?

Nếu khóa nằm trong script, image, repo hoặc file config cùng nơi với backup, attacker có thể lấy cả **ciphertext và key**. Envelope encryption giúp tách **quyền tạo/giải mã DEK** khỏi quyền đọc object storage; KMS có thể áp policy theo workload identity, environment và hành động.

### 5.2. Một backup object nên có những thành phần nào?

| Thành phần | Mục đích | Nhạy cảm |
| --- | --- | --- |
| Ciphertext file/stream | Nội dung DB đã mã hóa | Có, nhưng không đọc được nếu AEAD và key được bảo vệ đúng |
| Wrapped DEK | Cho phép unwrap DEK theo KEK | Nhạy cảm, không phải plaintext key |
| KMS key ID/version | Xác định key dùng để wrap | Thường không phải bí mật, nhưng hạn chế lộ metadata |
| Nonce/IV | Đầu vào cần để giải mã AEAD | Thường không bí mật, phải duy nhất theo yêu cầu algorithm |
| Authentication tag | Xác minh ciphertext/AAD | Không phải key |
| AAD/context | Gắn ciphertext với backup ID/tenant/version | Không cần bí mật nhưng cần xác thực |
| Manifest/checksum | Kiểm tra cấu trúc và integrity | Có thể lộ topology/metadata; ký hoặc MAC nếu cần |
| Backup timestamp/sequence | Phục hồi đúng chuỗi | Nhạy cảm vận hành |

## 6. Chọn authenticated encryption

Backup thường cần **confidentiality và integrity/authenticity**. Một lựa chọn phổ biến là **AES-256-GCM** (AEAD) với nonce duy nhất dưới cùng một key, hoặc một AEAD đã được tổ chức/phần mềm backup phê duyệt. Không tự thiết kế cipher mode hoặc tự ghép AES-CBC + hash theo cách không có kiểm chứng.

### 6.1. AES-GCM và các khái niệm cần hiểu

- **Key:** khóa mã hóa dữ liệu; không hard-code, không ghi log.
- **Nonce/IV:** với GCM phải tuân thủ yêu cầu duy nhất dưới cùng key; tái sử dụng nonce có thể làm lộ dữ liệu và phá tính toàn vẹn.
- **Ciphertext:** dữ liệu đã mã hóa.
- **Authentication tag:** tag xác minh ciphertext và AAD; tag sai phải khiến giải mã thất bại.
- **AAD (Additional Authenticated Data):** metadata được xác thực nhưng không mã hóa, ví dụ backup ID, tenant ID, schema version, object sequence.

### 6.2. Không giải mã một phần dữ liệu trước khi xác minh tag

Với AEAD, ứng dụng cần dùng API đúng cách để chỉ sử dụng plaintext **sau khi xác minh tag thành công**. Một số API streaming có thể trả ra plaintext tạm trước khi final tag được xác nhận; không được parse, restore hoặc đưa dữ liệu đó vào production trước khi kiểm tra authentication cuối cùng.

### 6.3. Ví dụ manifest

```json
{
  "format_version": 2,
  "backup_id": "demo-backup-2026-11-29-001",
  "database_scope": "credential-store",
  "created_at": "2026-11-29T00:00:00Z",
  "cipher": "AES-256-GCM",
  "kek_key_id": "kms-backup-key-v4",
  "wrapped_dek": "<base64-wrapped-key>",
  "nonce": "<base64-unique-nonce>",
  "tag": "<base64-authentication-tag>",
  "schema_version": 12,
  "sequence": 1042
}
```

Các giá trị ở trên là **placeholder minh họa**, không phải key, nonce hay backup có thật. Trong thiết kế thực tế, manifest cần canonical encoding/serialization để AAD có giá trị ổn định; không tự xây canonicalization thiếu kiểm thử. Nếu manifest có thể bị sửa, xác thực manifest bằng AEAD AAD hoặc chữ ký/MAC riêng theo thiết kế.

### 6.4. AAD ngăn tráo backup giữa tenant hoặc môi trường

Ví dụ dùng AAD gắn `backup_id`, `tenant_id`, `database_scope`, `schema_version` và `sequence`. Nếu attacker tráo ciphertext của tenant A sang vị trí tenant B, restore B phải kiểm tra AAD/context và từ chối. AAD không bí mật, nhưng nếu thay đổi thì tag phải không còn hợp lệ.

## 7. Không tự viết hệ thống mã hóa backup nếu nền tảng đã hỗ trợ

Ưu tiên **managed database backup encryption** hoặc cơ chế backup encryption được vendor/organization hỗ trợ, đã có quy trình KMS, rotation, restore và audit. Tự xây wrapper crypto có thể tạo lỗi:

- Nonce GCM tái sử dụng sau process restart hoặc clone worker;
- Key ghi ra disk/log khi crash;
- Tag không được xác minh trước restore;
- Manifest và ciphertext bị tráo thứ tự/tenant;
- Chunk encryption streaming thiếu sequence/AAD binding;
- Key rotation làm backup cũ không thể giải mã;
- Script restore cho phép người không đủ quyền gọi KMS decrypt.

Nếu phải tự xây, cần thư viện crypto uy tín, protocol/version được review, test vectors, key management, threat model và quy trình xử lý lỗi. **Không dùng code demo bên dưới làm backup encryption production.**

## 8. Quyền KMS/HSM và tách biệt khóa

### 8.1. Tách vai trò

Không nên để cùng một danh tính có toàn quyền:

1. Đọc mọi backup object;
2. Gọi KMS decrypt mọi key;
3. Xóa backup/retention;
4. Thay đổi audit log hoặc key policy.

Một mô hình phân vai:

| Vai trò | Quyền nên có | Quyền cần hạn chế |
| --- | --- | --- |
| **Backup writer** | Đọc DB backup stream, generate data key, ghi ciphertext/manifest | KMS decrypt backup lịch sử, xóa retention, thay key policy |
| **Restore operator** | Yêu cầu restore qua quy trình phê duyệt, đọc backup được cấp scope, unwrap key cần thiết | Sửa/xóa backup nguồn, quản trị KEK |
| **KMS key administrator** | Quản lý policy/rotation/disable theo quy trình | Đọc DB/backup plaintext |
| **Storage administrator** | Quản lý object lifecycle/replication | Không tự động có KMS decrypt |
| **Security auditor** | Đọc audit/key-use logs, kiểm tra controls | Không cần plaintext credential data |
| **Application runtime** | Truy cập credential DB theo nghiệp vụ | Không cần quyền giải mã backup |

Đây là phân tách trách nhiệm tham khảo; quyền thật phụ thuộc cloud/on-prem platform và mô hình vận hành.

### 8.2. Least privilege cho KMS

- Writer chỉ được **generate/wrap** key theo backup scope/policy cần thiết.
- Restore workload chỉ được **unwrap/decrypt** cho môi trường restore và khoảng thời gian được duyệt.
- Không cho developer laptop hoặc CI job thường ngày có quyền decrypt production backup.
- Dùng workload identity/role thay vì access key dài hạn nhúng trong file.
- Giới hạn theo key, account/project, environment, region, backup tag và operation.
- Audit ai/role nào gọi encrypt/decrypt, lúc nào, từ workload nào và backup scope nào.
- Cảnh báo khi decrypt xảy ra ngoài cửa sổ restore đã phê duyệt hoặc từ principal bất thường.

### 8.3. Không đặt key và backup trong cùng security domain

Nếu object storage admin có thể tải ciphertext và cùng lúc đọc key từ bucket/config/secret file, mã hóa không còn ranh giới hiệu quả. Tách quyền **storage** khỏi quyền **KMS key use**, bảo vệ KMS policy và audit độc lập. Nếu backup account bị chiếm, attacker không nên mặc nhiên có quyền decrypt mọi backup.

## 9. Key lifecycle: tạo, sử dụng, rotation, disable và recovery

Backup có thể phải giữ nhiều năm, nên **khả năng giải mã trong tương lai** là một yêu cầu quan trọng như bảo mật hiện tại.

### 9.1. Vòng đời key

1. **Create:** KMS/HSM tạo KEK theo thuật toán/chuẩn được phê duyệt, có owner và purpose rõ.
2. **Use:** DEK mới được sinh theo từng backup object hoặc phạm vi được thiết kế; encrypt backup bằng AEAD.
3. **Wrap:** KEK bọc DEK; backup lưu ciphertext và wrapped DEK.
4. **Rotate:** thay KEK theo policy, risk, vendor support và yêu cầu tuân thủ.
5. **Retain old key version:** nếu backup lịch sử vẫn cần key cũ để unwrap, không xóa version đó trước khi có phương án rewrap/re-encrypt và kiểm chứng restore.
6. **Disable/revoke:** khóa có thể bị vô hiệu khi nghi compromise, nhưng phải có kế hoạch khôi phục/đánh giá phạm vi.
7. **Destroy:** chỉ hủy vĩnh viễn khi đã qua retention, có approval và đã chứng minh không còn backup hợp lệ cần giải mã bằng key đó.

### 9.2. Rotation không nhất thiết phải mã hóa lại mọi terabyte ngay lập tức

Với envelope encryption, có thể **rewrap DEK** từ KEK cũ sang KEK mới mà không cần giải mã/re-encrypt toàn bộ backup payload, nếu platform hỗ trợ và protocol cho phép. Nhưng thao tác rewrap cần kiểm soát:

- Wrapped DEK hiện tại đúng và thuộc backup ID/tenant tương ứng;
- KEK mới đã sẵn sàng và restore test thành công;
- Manifest được cập nhật atomically/phiên bản hóa;
- Có audit và rollback rewrap an toàn;
- Bản backup cũ vẫn có một bản restore được chứng minh trước khi hủy wrapper/key cũ.

Rewrap không làm thay đổi ciphertext data; nó thay cách bảo vệ DEK. Nếu key compromise có thể đã làm lộ DEK hoặc plaintext, chỉ rewrap không thể “thu hồi” thông tin attacker đã biết. Cần đánh giá **re-encrypt từ nguồn tin cậy**, rotation và incident response.

### 9.3. Không xóa KEK cũ chỉ vì đã tạo KEK mới

Nếu backup ngày trước lưu DEK được wrap bởi K1, restore vẫn cần K1 hoặc một bản DEK đã được rewrap đúng sang K2. **Key destruction không thể hoàn tác**. Hủy K1 trước khi xác minh toàn bộ backup retention có thể khiến dữ liệu không thể khôi phục.

### 9.4. Recovery khi KMS/HSM mất khả dụng

Runbook phải mô tả:

- KMS region/account outage: có key replica/DR được thiết kế và policy rõ không?
- HSM appliance hỏng: backup key material/cluster quorum theo vendor và kiểm soát dual control ra sao?
- Principal/role bị xóa: ai có quyền khôi phục identity/policy?
- KEK bị disable do false positive: quy trình phê duyệt re-enable thế nào?
- Key compromise thật: cách tạo key mới, re-encrypt/re-wrap, đánh giá backup bị lộ và rotate credential ra sao?

**Không giữ plaintext KEK trong file offline chung với backup** chỉ để “phòng KMS chết”. Recovery material cần được quản lý bằng quy trình riêng, tách quyền, dual control, kiểm tra định kỳ và audit.

## 10. Rotation của password hashing policy không giống rotation của backup key

Hai vòng đời thường bị gộp nhầm:

| Thao tác | Đối tượng | Cách xử lý |
| --- | --- | --- |
| **Rotate KEK** | Khóa mã hóa DEK của backup | KMS rotation/rewrap/re-encrypt; bảo đảm backup lịch sử vẫn restore |
| **Rotate DEK** | Khóa dữ liệu của từng backup object/scope | Sinh DEK mới cho backup mới hoặc re-encrypt theo policy |
| **Rotate pepper** | Secret tham gia password verification | Scheme/version, rehash-on-login hoặc reset, key access |
| **Upgrade Argon2id cost** | Work factor của password verifier | Verify hash cũ theo stored params, rehash sau MATCH |
| **Rotate TLS certificate** | Kênh truyền backup/DB | Certificate lifecycle, trust, rollout |

Thay KEK không nâng cost Argon2id. Tăng cost Argon2id không bảo vệ file backup bị tải xuống. Đổi pepper không tự mã hóa backup. **Mỗi lớp phải có mục tiêu và kiểm thử riêng.**

## 11. Encryption in transit và bảo vệ pipeline backup

Backup encryption at rest không bảo vệ được dữ liệu khi đang truyền nếu pipeline gửi file plaintext qua mạng. Sử dụng **TLS** hoặc kênh truyền được phê duyệt giữa:

- DB/backup agent → backup coordinator;
- Backup coordinator → object storage;
- Region chính → region DR;
- Backup archive → offline/vault storage;
- Restore storage → isolated restore environment;
- KMS/HSM client → key management service.

### 11.1. Kiểm tra TLS đúng cách

- Xác minh certificate chain, hostname và trust policy; không tắt certificate verification để “fix lỗi backup”.
- Không đưa token, credential hoặc secret query parameter vào URL dễ bị log.
- Dùng workload identity/short-lived credentials nếu platform hỗ trợ.
- Cấu hình timeout/retry có backoff, tránh tạo nhiều bản export trùng hoặc upload dở dang.
- Với file lớn, dùng upload multipart theo protocol hỗ trợ; kiểm tra object hoàn tất, checksum và manifest trước khi đánh dấu backup thành công.

### 11.2. Backup pipeline không được ghi plaintext ra staging

Một lỗi phổ biến là dump DB vào `/tmp/credential.sql`, sau đó mới chạy lệnh mã hóa. Nếu host bị snapshot, malware hoặc người dùng local có quyền đọc, plaintext đã tồn tại. Ưu tiên **streaming encryption**, volume tạm đã mã hóa, quyền thư mục tối thiểu và cleanup có kiểm chứng. Tuy nhiên, streaming vẫn phải xác thực tag/integrity trước khi restore/consume.

### 11.3. Các bản sao phụ phải cùng mức bảo vệ

Nếu pipeline có retry queue, multipart temporary object, failed upload, local spool, DLQ hoặc diagnostic archive, cần policy cho từng nơi. **Không để bản upload lỗi ở bucket staging không mã hóa** trong khi bucket final được bảo vệ tốt.

## 12. Integrity, authenticity và chống rollback backup

Mã hóa có thể cung cấp authenticity nếu dùng AEAD đúng cách, nhưng hệ thống còn phải bảo vệ **manifest, thứ tự backup, chuỗi incremental và nguồn gốc**.

### 12.1. Kiểm tra manifest và sequence

Manifest nên gắn:

- Backup ID duy nhất;
- Database/tenant/scope;
- Timestamp và **sequence/LSN** phù hợp với DB;
- Schema version và backup format version;
- Cipher/algorithm, nonce, tag;
- Wrapped DEK và KMS key reference;
- Checksum/chunk metadata;
- Base backup ID cho incremental/differential;
- Tình trạng hoàn tất và nguồn tạo.

Không chỉ dựa timestamp do host cung cấp vì clock skew hoặc thao túng. Sequence/LSN do database/backup system có authority cung cấp giúp chứng minh thứ tự hơn.

### 12.2. Chống tráo file và rollback

Một backup hợp lệ về tag vẫn có thể là **backup cũ**. AEAD xác thực nội dung nhưng không tự chứng minh đây là snapshot mới nhất cần phục hồi. Cần:

- Signed/MACed manifest hoặc metadata được xác thực bởi backup control plane;
- Catalog lưu sequence/retention và audit ngoài storage domain nếu threat model yêu cầu;
- Kiểm tra chain base/incremental và không trộn file của các tenant/database khác;
- Quy trình xác nhận **mốc restore** với owner trước khi promote;
- Sau restore, reconcile password changes, credential epoch, revoked sessions và reset-token state từ nguồn tin cậy.

### 12.3. Hash/checksum không phải lúc nào cũng chứng minh nguồn gốc

Checksum SHA-256 có thể phát hiện hỏng ngẫu nhiên nếu giá trị kỳ vọng được bảo vệ, nhưng attacker có quyền sửa cả file và checksum có thể tính lại. Để chống sửa trái phép, dùng **AEAD tag, MAC hoặc chữ ký** và bảo vệ khóa/manifest riêng.

## 13. Immutable, offline và cross-account copies

Encryption là một lớp; backup còn cần chống **xóa hoặc sửa** do ransomware, tài khoản admin bị chiếm hay thao tác nhầm.

### 13.1. Immutable/WORM storage

- Object lock/WORM hoặc immutable retention ngăn xóa/sửa trước hạn theo policy.
- Backup writer không nên có quyền rút ngắn retention hoặc xóa object đã ghi.
- Storage admin và KMS admin nên tách vai trò.
- Retention cần đủ dài để phát hiện corruption/compromise nhưng không giữ dữ liệu lâu hơn nghĩa vụ cần thiết.
- Có quy trình legal hold/retention exception với audit.

### 13.2. Offline hoặc logically isolated copy

Một bản sao offline/air-gapped hoặc account/project khác giúp chống kẻ tấn công kiểm soát môi trường production và xóa mọi backup online. Cần kiểm soát:

- Tài khoản lưu trữ riêng, không dùng chung admin credentials với production;
- Credential truy cập ngắn hạn và approval cho restore;
- Kiểm kê bản sao, checksum/manifest và thời gian đồng bộ;
- Test restore định kỳ từ bản sao thực sự độc lập, không chỉ bản online gần nhất;
- Bảo vệ KEK/DR key trong một miền quản trị khác nhưng vẫn có khả năng khôi phục.

### 13.3. Immutable không có nghĩa luôn đúng

Backup immutable có thể lưu một bản đã bị attacker sửa **trước thời điểm backup**, hoặc lưu dữ liệu đã bị hỏng. Cần phát hiện bất thường, kiểm tra integrity, malware/ransomware indicators và có nhiều điểm phục hồi theo thời gian. **Một bản sao bất biến của dữ liệu đã bị compromise vẫn là dữ liệu compromise.**

## 14. Quyền đọc, retention và data minimization

### 14.1. Least privilege

Không phải mọi DBA, developer hoặc support engineer đều cần tải backup credential DB về máy cá nhân. Phân quyền:

- Ai được **tạo** backup;
- Ai được liệt kê metadata;
- Ai được tải ciphertext;
- Ai được yêu cầu KMS unwrap/decrypt;
- Ai được restore vào môi trường cô lập;
- Ai được promote restore thành production;
- Ai được xóa/hủy theo retention;
- Ai được đọc audit.

Các thao tác nhạy cảm nên có **approval/dual control** theo mức độ rủi ro, đặc biệt restore credential data và key destruction.

### 14.2. Retention hợp lý

Giữ backup vô thời hạn làm tăng lượng verifier lịch sử có thể bị dò offline nếu bị lộ. Xóa quá sớm lại làm mất khả năng phục hồi/đáp ứng nghĩa vụ. Chính sách cần:

- Full/incremental/WAL retention;
- Password history retention riêng;
- Backup immutability/legal hold;
- Expiration của object staging và failed uploads;
- KMS key retention tương ứng với backup còn cần restore;
- Xử lý secure deletion theo khả năng storage và chính sách;
- Quy trình xác nhận backup hết hạn không còn bị giữ ở replication/versioning/archive.

### 14.3. Data minimization trước backup

Nếu một cột debug/export không cần phục hồi, đừng mặc định đưa nó vào mọi archive. Tuy nhiên **không loại password verifier hoặc credential state thiết yếu** rồi giả định hệ thống có thể đăng nhập sau restore. Thiết kế restore phải biết dữ liệu nào bắt buộc, dữ liệu nào có thể tái tạo an toàn.

## 15. Quy trình tạo backup được mã hóa

Một quy trình tham khảo:

1. Xác định **backup scope**, database, tenant, schema version, point-in-time/LSN và retention.
2. Xác thực workload identity và quyền đọc dữ liệu; dùng snapshot/backup API nhất quán của DB.
3. Yêu cầu KMS tạo DEK hoặc wrap DEK theo KEK được phê duyệt.
4. Stream dữ liệu qua **AEAD encryption**; gắn AAD với backup ID, scope, schema version và sequence.
5. Upload ciphertext, wrapped DEK và manifest tới storage được mã hóa/immutable.
6. Kiểm tra completion, checksum/tag, sequence và catalog record.
7. Ghi audit **không chứa password, verifier, plaintext DEK hoặc key material**.
8. Cleanup staging/temp file và key buffer theo khả năng runtime; xác minh không còn object upload lỗi chưa bảo vệ.
9. Đưa backup vào inventory/retention và chạy kiểm tra restore theo lịch.

### 15.1. Pseudocode minh họa

```text
PSEUDOCODE — không phải lệnh backup production:

backup = database.consistent_snapshot(scope="credential-store")
metadata = {
    backup_id, tenant, schema_version, sequence, created_at
}

dek, wrapped_dek = kms.generate_data_key(
    key_id=approved_backup_kek,
    encryption_context=metadata
)

nonce = secure_unique_nonce_for_this_key_use()
ciphertext, tag = aead_encrypt_stream(
    key=dek,
    nonce=nonce,
    plaintext=backup.stream,
    aad=canonical(metadata)
)

manifest = authenticated_manifest(
    metadata, cipher, nonce, tag, wrapped_dek, checksums
)

storage.put_immutable(ciphertext, manifest)
catalog.record_committed_backup(manifest_reference)
audit.record("backup.completed", safe_metadata_only)

cleanup_plaintext_staging_and_key_buffers_best_effort()
```

**Không copy pseudocode này vào production như một crypto implementation.** Cần API cụ thể của DB/KMS/storage, kiểm soát nonce uniqueness, chunk sequencing, tag verification, manifest signing, crash consistency và key lifecycle. Dùng managed backup encryption nếu đáp ứng threat model.

## 16. Khôi phục backup an toàn

Restore là thao tác có quyền cao. Không nên cho operator giải mã một bản backup trực tiếp vào production chỉ vì decrypt thành công.

### 16.1. Các bước restore

1. **Phê duyệt:** xác định incident/change, backup ID, tenant/database, point-in-time, người yêu cầu và người phê duyệt.
2. **Chọn nguồn:** kiểm tra manifest, sequence, chain incremental, nguồn gốc và integrity.
3. **Xác minh key:** key ID/version còn khả dụng; workload restore có đúng quyền unwrap.
4. **Cô lập:** restore vào environment/network tách biệt, không public login và không kết nối email/SMS provider thật.
5. **Giải mã:** xác minh AEAD tag/manifest trước khi sử dụng plaintext.
6. **Kiểm tra DB:** schema, migration version, referential integrity, row counts và application consistency.
7. **Đánh giá credential:** current verifier format/cost, password history, MFA/recovery state, credential epoch và reset/revocation sau mốc backup.
8. **Reconcile:** áp lại các thay đổi credential/security state không được phép lùi, hoặc yêu cầu recovery/reset khi không thể chứng minh trạng thái hiện hành.
9. **Kiểm thử ứng dụng:** login giả, MFA, session, password reset, key availability, audit và các luồng quan trọng.
10. **Promote có kiểm soát:** chỉ chuyển traffic sau sign-off, monitoring và kế hoạch rollback.
11. **Cleanup:** xóa/expire dữ liệu restore tạm, thu hồi role/temporary key access, ghi audit và đóng incident/change.

### 16.2. Không để restore gửi email/reset thật

Trong restore test, hệ thống có thể chứa user thật, reset token chưa hết hạn, MFA state hoặc notification outbox. Nếu môi trường test kết nối production SMTP/SMS/webhook, nó có thể gửi thông báo giả hoặc làm reset token có hiệu lực ngoài dự kiến. **Tắt side effects**, dùng sink giả và cách ly mạng cho đến khi xác minh xong.

### 16.3. Restore không được hồi sinh credential đã bị thu hồi

Ví dụ:

- Backup tại T1 lưu password P1 và `credential_epoch=5`.
- Người dùng reset sang P2 ở T2; hệ thống tăng epoch lên 6 và thu hồi session cũ.
- Sự cố ở T3 khiến DB được restore về T1.

Nếu ứng dụng dùng ngay DB đã restore, **P1 có thể trở lại hợp lệ** và session/revocation state có thể lùi. Đây là lỗi rollback security state, dù backup hoàn toàn hợp lệ và decrypt đúng.

Giải pháp cần một nguồn trạng thái tin cậy hơn snapshot cũ: transaction/event ledger được bảo vệ, identity/security control plane, revocation registry hoặc quy trình buộc reset/re-authentication cho phạm vi bị ảnh hưởng. Không có nguồn mới hơn thì không thể giả định biết chính xác mọi credential change sau T1; phải xử lý theo **fail-safe recovery policy**.

## 17. RPO, RTO và khả năng giải mã backup lịch sử

- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian có thể chấp nhận, ví dụ khôi phục tới mốc gần nhất trong giới hạn được định nghĩa.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để dịch vụ trở lại hoạt động.
- **Restore success rate:** tỷ lệ các lần diễn tập restore hoàn thành đúng yêu cầu.
- **Key recovery readiness:** khả năng lấy được key/permission cần thiết trong điều kiện disaster, không chỉ trong giờ làm việc bình thường.

### 17.1. Backup có mã hóa nhưng không có key = không khôi phục được

Nếu KEK bị xóa hoặc không còn quyền unwrap, ciphertext có thể vẫn nguyên vẹn nhưng **không thể restore**. Kế hoạch backup phải lưu metadata key ID/version, chủ sở hữu, vùng, recovery dependency và thời gian retention.

### 17.2. RPO không chỉ phụ thuộc tần suất backup

Nếu full backup mỗi đêm và WAL archive liên tục, RPO có thể tốt hơn full backup-only, nhưng chỉ khi WAL được lưu **đầy đủ, nhất quán, mã hóa và có thể replay**. Nếu thiếu một segment, PITR tới một số mốc có thể không thực hiện được.

### 17.3. RTO có thể bị chi phối bởi KMS và key approval

Trong disaster, quy trình dual control hoặc người giữ recovery role có thể không sẵn sàng. Cần diễn tập:

- Người được phân quyền có thể truy cập KMS trong DR region;
- Policy/identity có thể khôi phục nếu production identity provider lỗi;
- KMS rate limits/quotas đủ cho số backup cần unwrap;
- Thời gian rehydrate object, decrypt, restore DB và replay WAL;
- Kiểm tra tính toàn vẹn và reconcile credential state.

**Đừng chỉ đo thời gian tải file** rồi tuyên bố RTO đạt.

## 18. Incident response khi backup hoặc key bị lộ

### 18.1. Phân loại sự cố

| Tình huống | Ý nghĩa | Hành động trọng tâm |
| --- | --- | --- |
| Chỉ lộ ciphertext, key được bảo vệ và AEAD đúng | Có rủi ro metadata/retention; plaintext chưa được chứng minh lộ | Thu hồi quyền storage, điều tra access, xác nhận key/audit |
| Lộ ciphertext + wrapped DEK nhưng KEK chưa bị truy cập | Attacker cần thêm key authority | Điều tra KMS permissions/logs, hạn chế principal |
| Principal trái phép gọi KMS decrypt/unwrap | Có khả năng DEK/plaintext đã lộ | Disable/revoke principal, điều tra scope/backup/time |
| Lộ plaintext DB backup | Verifier và PII có thể bị trích xuất | Incident credential data, đánh giá offline cracking/reuse |
| Lộ KEK/key material | Có thể giải mã nhiều backup được wrap bằng key | Key compromise response, rewrap/re-encrypt, đánh giá backup lịch sử |
| Lộ backup cũ chứa SHA-1/MD5/low-cost verifier | Rủi ro dò offline cao | Đánh giá reset/rotate credentials và reuse ở dịch vụ khác |
| Backup bị xóa/sửa/ransomware | Mất tính sẵn sàng hoặc integrity | Chuyển sang immutable/offline copy, xác minh manifest |

### 18.2. Checklist ứng phó

1. Bảo toàn audit logs, backup catalog, KMS key-use events và identity events.
2. Xác định **backup IDs, schema/data scope, thời gian, tenant, key versions và principals** bị ảnh hưởng.
3. Thu hồi access/storage credentials và KMS permissions nghi bị lạm dụng; tránh disable key một cách thiếu kế hoạch làm mất khả năng restore hợp lệ.
4. Đánh giá ciphertext-only hay plaintext/DEK/KEK thực sự bị lộ; không tự kết luận an toàn chỉ vì object có tên `encrypted`.
5. Đánh giá password verifier algorithms/costs trong snapshot, số account và password reuse risk.
6. Xem xét yêu cầu reset password, rotate pepper, revoke sessions/refresh tokens và thông báo theo mức độ ảnh hưởng.
7. Tạo backup mới bằng key/policy sạch từ nguồn tin cậy; test restore trước khi retire key cũ.
8. Rà soát staging, logs, ETL, DLQ, exports và bản sao phụ; xóa/expire theo incident/legal policy.
9. Ghi lại quyết định, evidence, owner, recovery result và lessons learned.

**Rotate key không thu hồi thông tin attacker đã giải mã trước đó.** Nếu plaintext backup đã bị lấy, re-encrypt bản hiện tại không làm password verifier cũ biến mất khỏi tay đối phương; cần đánh giá credential response riêng.

## 19. Kiểm thử và diễn tập backup encryption

### 19.1. Test matrix

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Backup writer tạo full backup | Ciphertext được lưu, manifest hợp lệ, key được wrap |
| Backup writer không có KMS permission | Fail an toàn; không ghi plaintext fallback |
| Object bị sửa một byte | AEAD tag/integrity check thất bại |
| Sai nonce/tag/AAD | Restore bị từ chối trước khi dùng plaintext |
| Tráo backup giữa tenant | AAD/manifest binding phát hiện sai scope |
| Restore dùng key version cũ còn hợp lệ | Giải mã/restore thành công trong isolated environment |
| KEK bị disable | Restore báo lỗi rõ; quy trình recovery/approval được kích hoạt |
| KEK bị destroy quá sớm | Readiness test phải phát hiện trước khi production key destruction |
| Multipart upload bị gián đoạn | Object incomplete không được đánh dấu backup completed |
| WAL thiếu segment | PITR dừng ở mốc hợp lệ, không tuyên bố restore tới target sai |
| Backup chứa hash legacy | Inventory ghi nhận format/cost, dữ liệu vẫn được bảo vệ mã hóa |
| Restore DB snapshot cũ hơn password reset | Reconcile epoch/revocation; không hồi sinh password/session cũ |
| Restore test có outbox/reset token | Không gửi notification/reset side effect thật |
| Backup object bị xóa bởi admin | Immutable retention hoặc offline copy bảo vệ |
| Key-use từ principal lạ | Audit/alert và incident workflow được kích hoạt |
| Backup hết retention | Lifecycle cleanup và key retention được xử lý nhất quán |

### 19.2. Restore drill định kỳ

Một chương trình tốt không chỉ tạo backup hằng ngày. Cần **khôi phục thật**:

- Chọn một backup từ storage độc lập/immutable;
- Lấy key theo đúng quy trình role/approval, không dùng key cá nhân của developer;
- Restore vào môi trường cách ly;
- Xác minh tag, manifest, schema, WAL chain, row counts và ứng dụng;
- Kiểm tra đăng nhập bằng account test, MFA, reset flow và credential epoch;
- Đo thời gian từ yêu cầu tới dịch vụ usable;
- Ghi lại những bước manual, key access delays và lỗi chưa tự động hóa;
- Cleanup dữ liệu restore và temporary permissions.

Diễn tập phải bao gồm **backup lịch sử đã dùng KEK cũ**, không chỉ backup mới nhất. Nếu key rotation đã diễn ra nhưng restore drill chỉ dùng backup mới, hệ thống có thể phát hiện quá muộn rằng bản cũ không thể giải mã.

### 19.3. Kiểm tra khôi phục theo failure domain

Thử ít nhất các tình huống:

1. Production account bị mất quyền;
2. Primary region/KMS region unavailable;
3. Object storage account bị khóa hoặc xóa;
4. Một KEK bị disable;
5. Credential control plane không sẵn sàng;
6. Backup catalog hỏng nhưng object còn;
7. Restore vào environment sạch từ offline copy.

Không cần thử phá hủy production để kiểm chứng. Dùng môi trường DR/test, key và dataset giả được kiểm soát.

## 20. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ Argon2id là đủ nên không mã hóa backup | Kẻ lấy DB backup vẫn dò offline | Dùng KDF mạnh **và** backup encryption |
| Nghĩ backup AES-256 làm password storage an toàn | DB live/verifier export khác vẫn có thể lộ | Password KDF riêng + backup controls |
| Lưu KEK cạnh ciphertext trong bucket | Ai đọc backup có thể lấy cả khóa | KMS/HSM, tách domain và quyền |
| Hard-code DEK trong script | Secret bị commit/log/copy | Generate/wrap qua key management |
| Tái sử dụng nonce GCM | Phá confidentiality/integrity | Nonce lifecycle đúng, dùng thư viện/platform đã kiểm chứng |
| Chấp nhận plaintext trước khi xác thực AEAD tag | Dữ liệu giả mạo có thể được xử lý | Chỉ consume sau authentication thành công |
| Mã hóa full backup nhưng bỏ WAL/export | Verifier thay đổi vẫn lộ ở nơi phụ | Inventory mọi bản sao và log |
| Chỉ checksum SHA-256 không có trust anchor | Attacker có thể sửa cả file lẫn checksum | AEAD/MAC/signature + protected manifest |
| Dùng cùng principal đọc storage và KMS decrypt | Chiếm một role có thể lấy plaintext | Separation of duties, least privilege |
| Xóa KEK cũ ngay sau rotation | Backup lịch sử không giải mã được | Rewrap/re-encrypt + restore test trước destroy |
| Rewrap khi key đã compromise mà không điều tra | Không thu hồi thông tin đã lộ | Incident response, re-encrypt từ nguồn sạch |
| Restore trực tiếp production để thử | Side effects, reset/session và notification sai | Isolated restore, sink giả, sign-off |
| Restore snapshot cũ mà không reconcile epoch | Password cũ/session đã revoke sống lại | Reconcile security state hoặc recovery/reset |
| Giữ backup vô thời hạn | Tăng lượng verifier và PII có thể lộ | Retention/legal hold có owner |
| Tải backup production về laptop dev | Tạo bản sao khó kiểm soát | Test data giả, restore workspace cô lập |
| Log plaintext DEK/credential verifier | Tạo secret archive ngoài policy | Safe audit metadata, redact tại nguồn |
| Coi upload thành công là backup usable | Object/manifest/WAL/key có thể thiếu | Verify completion và restore drill |
| Chỉ test backup mới sau key rotation | Backup cũ có thể mất khả năng restore | Test nhiều key version/lịch sử |

## 21. Bài tập tình huống kèm lời giải

### Bài 1 — Có Argon2id rồi có cần mã hóa backup?

**Đề:** DB lưu toàn bộ password verifier bằng Argon2id, team cho rằng backup có thể để plaintext trong bucket nội bộ. Nhận định đúng không?

**Lời giải:** Không. Kẻ có bản backup có thể dò password offline mà không bị rate limit login. Argon2id làm tăng cost nhưng không thay backup encryption, storage access control, immutable copy và audit.

### Bài 2 — Backup đã mã hóa nhưng key ở cùng bucket

**Đề:** Ciphertext và file `backup.key` nằm cạnh nhau trong cùng object bucket, cùng quyền đọc. Lớp mã hóa bảo vệ được gì?

**Lời giải:** Rất ít trước attacker có quyền đọc bucket; họ lấy cả ciphertext và key. Tách key qua KMS/HSM, policy độc lập và workload identity; audit key use.

### Bài 3 — Rotate KEK

**Đề:** Team tạo K2 rồi xóa K1 ngay. Backup từ tháng trước vẫn chứa DEK wrapped bằng K1. Có restore được không?

**Lời giải:** Không nếu không có bản DEK được rewrap hoặc K1 còn khả dụng. Phải inventory backup còn retention, rewrap/re-encrypt theo protocol, test restore lịch sử rồi mới retire K1.

### Bài 4 — Rotate pepper và backup key

**Đề:** Khi thay KMS key bảo vệ backup, kỹ sư cũng thay pepper version trong password verifier. Có cần không?

**Lời giải:** Không tự động. KEK bảo vệ DEK của backup; pepper tham gia scheme password verification. Hai vòng đời độc lập, có thể cùng thay đổi theo kế hoạch nhưng phải có migration và test riêng.

### Bài 5 — Backup bị sửa một byte

**Đề:** File giải mã được một phần rồi parser báo lỗi tag. Có thể dùng phần plaintext trước lỗi để restore không?

**Lời giải:** Không. Với AEAD, phải xác minh tag thành công trước khi consume plaintext. Dữ liệu chưa được authenticate phải bỏ; khôi phục từ backup khác có integrity hợp lệ.

### Bài 6 — Checksum bị thay cùng file

**Đề:** Object có SHA-256 checksum, attacker sửa file và tính lại checksum. Vì sao không phát hiện?

**Lời giải:** Checksum không có secret/key hoặc trust anchor thì attacker có thể tính lại. Dùng AEAD tag/MAC/chữ ký và bảo vệ manifest/catalog ngoài quyền sửa object.

### Bài 7 — Restore backup trước reset

**Đề:** Backup chứa P1/epoch 4, người dùng reset thành P2/epoch 5 sau backup. Restore bản cũ rồi login P1 thành công. Lỗi ở đâu?

**Lời giải:** Khôi phục **security state lỗi thời**. Phải reconcile credential epoch/revocation từ nguồn đáng tin cậy hơn hoặc yêu cầu reset/recovery cho phạm vi không thể chứng minh; không promote restore ngay.

### Bài 8 — Chỉ mã hóa full backup

**Đề:** Full backup AES-GCM, nhưng WAL archive và failed export ở bucket plaintext. Có đáp ứng encryption backup không?

**Lời giải:** Không. WAL/export có thể chứa credential updates và verifier. Inventory toàn bộ full/incremental/WAL/snapshot/staging/replica/DLQ và áp cùng mức bảo vệ.

### Bài 9 — KMS outage

**Đề:** KMS tạm ngừng, script chuyển sang ghi dump plaintext để bảo đảm backup chạy đúng giờ. Hợp lý không?

**Lời giải:** Không. Không fallback plaintext. Báo backup failure/late, dùng DR/key recovery được phê duyệt, giữ dữ liệu nguồn và alert; không hy sinh confidentiality để đạt lịch.

### Bài 10 — KMS decrypt từ laptop

**Đề:** Developer có quyền đọc bucket và decrypt mọi production backup từ laptop để debug login. Rủi ro?

**Lời giải:** Quyền quá rộng và tạo đường exfiltration. Chỉ cấp restore role qua approval, scope, TTL, môi trường cô lập; dev thường dùng synthetic data hoặc bản đã giảm thiểu theo policy.

### Bài 11 — Immutable copy chứa dữ liệu đã nhiễm

**Đề:** Ransomware đã thay đổi dữ liệu DB trước backup, sau đó backup được lock immutable. Bản backup có an toàn để restore không?

**Lời giải:** Immutable bảo vệ khỏi sửa/xóa sau khi ghi, không chứng minh dữ liệu sạch trước đó. Cần nhiều restore points, anomaly/malware checks, integrity và incident timeline.

### Bài 12 — Rewrap sau compromise

**Đề:** K1 có thể đã bị attacker dùng để decrypt backup. Team chỉ rewrap DEK bằng K2 và kết luận dữ liệu cũ an toàn. Đúng không?

**Lời giải:** Không. Attacker có thể đã giữ plaintext/DEK. Rewrap chỉ đổi cách bọc DEK hiện tại, không thu hồi thông tin đã biết. Phải đánh giá phạm vi lộ, tạo bản backup sạch/re-encrypt và xử lý credential exposure.

### Bài 13 — WAL thiếu segment

**Đề:** Full backup thành công nhưng một WAL segment trong chuỗi PITR bị mất. Có thể báo khôi phục tới thời điểm mới nhất không?

**Lời giải:** Không. PITR chỉ tới mốc có chuỗi WAL hợp lệ. Phải xác định recovery point thực tế, RPO và thông báo rõ phần dữ liệu sau đó có thể mất.

### Bài 14 — Restore test gửi email thật

**Đề:** Restore staging có reset token/outbox và kết nối production email provider; khi app khởi động, hàng nghìn email được gửi. Làm sao tránh?

**Lời giải:** Isolate network và tắt side effects; dùng mail sink giả, không gọi SMS/webhook thật. Reconcile/disable token và outbox theo runbook trước khi mở ứng dụng.

### Bài 15 — KDF cũ trong backup

**Đề:** Current DB dùng Argon2id, backup 2 năm trước còn SHA-1 trực tiếp. Có cần xử lý không nếu không ai dùng SHA-1 login nữa?

**Lời giải:** Có. Backup cũ vẫn chứa verifier có thể bị dò offline. Áp dụng encryption/access/retention, đánh giá password reuse và credential exposure; việc đóng legacy reader không xóa dữ liệu backup.

### Bài 16 — Key destruction

**Đề:** Backup hết hạn theo catalog nhưng object versioning/archive vẫn giữ object, team hủy KEK. Có an toàn?

**Lời giải:** Chưa chắc. Phải kiểm tra mọi version/replica/archive/legal hold còn tồn tại và nhu cầu restore; key destruction là không thể đảo ngược. Catalog entry bị xóa không chứng minh mọi bản sao đã hết.

### Bài 17 — RTO đạt nhưng key approval chậm

**Đề:** File restore chỉ mất 10 phút nhưng KMS recovery role cần người phê duyệt mất 8 giờ. RTO có đạt không?

**Lời giải:** Không nếu RTO đo từ lúc incident tới dịch vụ hoạt động. Key access/approval, decrypt, DB restore, WAL replay, validation và promote đều nằm trong recovery timeline.

## 22. Checklist triển khai encryption backup

- [ ] Đã lập inventory full/incremental backup, WAL/redo/binlog, snapshot, replica, CDC, export, staging, DLQ và backup catalog.
- [ ] Credential DB, password history, MFA/recovery và session security state được phân loại nhạy cảm.
- [ ] Password verifier vẫn dùng KDF phù hợp (Argon2id/bcrypt/scrypt/PBKDF2 theo policy), salt riêng và cost được benchmark.
- [ ] Backup encryption được bật cho cả storage at rest và pipeline/in-transit theo threat model.
- [ ] Dùng AEAD/managed backup encryption được phê duyệt; tag/manifest được xác minh trước khi dùng plaintext.
- [ ] DEK/KEK được quản lý bằng KMS/HSM; không hard-code hoặc lưu key material cạnh ciphertext.
- [ ] AAD/manifest gắn backup ID, scope/tenant, schema version và sequence; chống tráo file/tenant.
- [ ] Nonce/IV lifecycle đúng với algorithm; không tái sử dụng nonce GCM dưới cùng key.
- [ ] Backup writer và restore operator có quyền riêng; storage admin không mặc nhiên có KMS decrypt.
- [ ] KMS workload identity, least privilege, TTL, audit và alert decrypt bất thường đã được cấu hình.
- [ ] Key rotation/rewrap giữ khả năng restore backup lịch sử; không hủy KEK cũ trước khi test và hết retention.
- [ ] Có quy trình KMS/HSM outage, key disable/compromise và dual-control recovery.
- [ ] Có immutable/WORM và offline/cross-account copy tách biệt production.
- [ ] Retention cho full/incremental/WAL/history/staging/replica và key được định nghĩa đồng bộ.
- [ ] Restore chạy ở môi trường cô lập; AEAD/integrity, schema, WAL, app và credential state được kiểm tra.
- [ ] DR reconcile credential epoch, password reset, session revocation và token state; không hồi sinh password cũ.
- [ ] Restore test tắt email/SMS/webhook thật và cleanup dữ liệu tạm sau khi hoàn tất.
- [ ] Có RPO/RTO đo từ đầu tới cuối, bao gồm KMS approval, decrypt, replay và promote.
- [ ] Audit/log/metrics không chứa plaintext password, encoded verifier, DEK, KEK, pepper, token hoặc raw DB dump.
- [ ] Incident response phân biệt ciphertext-only, plaintext, DEK/KEK compromise và credential exposure.
- [ ] Restore drill định kỳ bao gồm backup cũ sau nhiều lần key rotation và nguồn offline/immutable.

**Tiêu chí hoàn thành:** Bạn thiết kế được quy trình **encryption backup** bảo vệ dữ liệu password verifier từ lúc tạo tới khi hết retention: phân loại đủ bản sao và log, mã hóa bằng cơ chế authenticated encryption/envelope encryption, quản lý DEK/KEK tách biệt, giữ khả năng restore lịch sử sau rotation, bảo vệ integrity/immutability, khôi phục trong môi trường cô lập và reconcile credential state để **không làm sống lại mật khẩu hoặc phiên đã bị thu hồi**. Bạn cũng phân biệt rõ backup encryption với password KDF: cả hai đều cần, nhưng giải quyết hai rủi ro khác nhau.

### Tài liệu tham khảo

- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): lựa chọn thuật toán mã hóa, quản lý khóa và dữ liệu lưu trữ.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): vòng đời key, rotation, backup/recovery và phân quyền.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, pepper, work factor và migration.
- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): khuyến nghị quản lý key và vòng đời cryptographic key.
- [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final): Galois/Counter Mode (GCM), nonce và authenticated encryption.
- [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning, backup, recovery và kiểm thử.
- [PostgreSQL — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): base backup, WAL archive và PITR.
- [AWS KMS — Envelope encryption](https://docs.aws.amazon.com/kms/latest/developerguide/kms-cryptography.html): mô hình data key và key encryption.
- [Google Cloud — Customer-managed encryption keys](https://cloud.google.com/kms/docs/cmek): quản lý khóa do khách hàng kiểm soát cho dữ liệu lưu trữ.
- [Azure Storage encryption](https://learn.microsoft.com/azure/storage/common/storage-service-encryption): mã hóa dữ liệu lưu trữ và key management.
