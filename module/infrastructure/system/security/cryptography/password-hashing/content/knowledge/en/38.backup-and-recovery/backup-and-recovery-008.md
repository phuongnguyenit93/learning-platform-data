# Kiểm tra hash sau restore: xác minh tính toàn vẹn và khả năng đăng nhập sau khôi phục

## 1. Vì sao database đã restore nhưng xác thực vẫn có thể hỏng?

Một nền tảng học tập gặp sự cố lưu trữ và phải phục hồi database từ backup lúc 02:00. Bảng tài khoản, password hash và salt đều xuất hiện đầy đủ sau restore. Tuy nhiên người dùng vẫn không đăng nhập được: một số bản ghi Argon2id bị cắt do schema cũ, dịch vụ không truy cập được pepper trong KMS, hoặc phiên bản ứng dụng DR không còn hỗ trợ format bcrypt lịch sử.

Một tình huống khác còn nguy hiểm hơn: backup được tạo trước khi người dùng đổi mật khẩu. Khi khôi phục, verifier cũ quay lại database và mật khẩu cũ có thể được chấp nhận trở lại. Reset token đã dùng hoặc session đã thu hồi cũng có thể sống lại nếu các bảng liên quan được phục hồi từ snapshot cũ.

Vì vậy, **kiểm tra hash sau restore** không chỉ là đếm số hàng trong bảng credential. Cần xác nhận:

1. Backup đúng nguồn, toàn vẹn, xác thực được và giải mã được bằng khóa phù hợp.
2. Schema và dữ liệu verifier được phục hồi đầy đủ, không bị cắt, biến đổi encoding hoặc lệch metadata.
3. Ứng dụng có thể đọc và verify những format lịch sử được phép: Argon2id, bcrypt, scrypt và PBKDF2.
4. Pepper/KMS, phiên bản secret và dependency mật mã tương thích với dữ liệu đã phục hồi.
5. Luồng đăng nhập, MFA, reset và session giữ đúng trạng thái sau thời điểm restore.
6. Các tác dụng phụ như email, SMS, webhook và thông báo không bị kích hoạt ngoài ý muốn trong môi trường thử nghiệm.

Bài **“Kiểm tra hash sau restore”** thuộc chương **Backup và khôi phục** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mô-đun tập trung vào lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

**Điểm cốt lõi:** một hash có cấu trúc hợp lệ chỉ chứng minh nó có thể được parse theo format; nó **không chứng minh** mật khẩu người dùng vẫn khớp. Muốn kiểm tra khả năng xác minh thực tế, cần credential canary hoặc fixture tổng hợp có password thử nghiệm được quản lý riêng.

## 2. Ba câu hỏi khác nhau khi kiểm tra password hash sau restore

Không gộp mọi phép kiểm tra vào một khái niệm “hash OK”.

| Loại kiểm tra | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| **Backup integrity/authenticity** | Backup có đúng artifact đã được tạo và không bị thay thế/sửa? | Chữ ký hoặc MAC của manifest, checksum, AEAD authentication, provenance |
| **Verifier structure/metadata** | Bản ghi hash có đủ trường, đúng format, cost nằm trong giới hạn và không bị cắt? | Parser chính thức, schema constraints, thống kê metadata, kiểm tra định dạng |
| **Password verification behavior** | Ứng dụng có xác minh đúng password ứng viên theo format lịch sử? | Canary credential hoặc fixture tổng hợp có password biết trước, verify bằng đúng library |

Checksum của file backup không chứng minh backup được tạo từ database đáng tin nếu attacker có thể thay cả file lẫn checksum. Tương tự, parse thành công một chuỗi PHC không chứng minh digest chưa bị sửa. **Tính toàn vẹn của backup và tính đúng của verifier là hai lớp riêng.**

### 2.1. Những điều không thể suy ra chỉ từ database dump

- Không thể lấy password gốc từ Argon2id/bcrypt/scrypt/PBKDF2 hash.
- Không thể xác nhận mọi mật khẩu người dùng bằng cách verify lại nếu không có password ứng viên hợp lệ.
- Không thể kết luận hash đã an toàn chỉ vì có salt hoặc chuỗi trông giống PHC/MCF.
- Không thể biết pepper đang dùng có khôi phục được chỉ bằng `pepper_key_id`; phải kiểm tra quyền truy cập KMS và key version.
- Không thể kết luận session/token đã bị thu hồi vẫn hợp lệ sau restore nếu không xem xét trạng thái phiên và sự kiện bảo mật phát sinh sau backup.

Không brute-force hash để kiểm tra backup. Không dùng danh sách mật khẩu phổ biến để thử trên dữ liệu người dùng thật. Các phép kiểm tra phải dựa trên **metadata, fixture tổng hợp và canary được phê duyệt**.

## 3. Threat model: backup password hash vẫn là dữ liệu nhạy cảm

Password hash là verifier một chiều, nhưng kẻ có bản dump có thể thử mật khẩu ngoại tuyến bằng phần cứng riêng. Rate limiting của endpoint đăng nhập không bảo vệ được bản backup đã bị sao chép.

| Rủi ro | Ví dụ | Kiểm soát cần có |
| --- | --- | --- |
| Backup bị đọc trộm | Snapshot database được tải xuống máy cá nhân | Mã hóa backup, phân quyền, audit download, retention |
| Backup bị thay thế | Attacker thay file backup và checksum cùng lúc | Manifest ký/MAC bằng khóa được bảo vệ riêng, provenance |
| Backup bị hỏng | File bị cắt, block mất, object storage lỗi | Checksum, kiểm tra kích thước, restore drill |
| Restore sai phiên bản | Code mới đọc dữ liệu cũ không đúng format | Versioned schema, fixture legacy, compatibility matrix |
| Thiếu pepper | Database được restore nhưng KMS key version không sẵn | Backup/khôi phục secret riêng, kiểm tra key availability |
| KDF metadata độc hại | `m`, `t`, `N` hoặc iterations bị đặt quá lớn | Allowlist profile, bounds trước khi chạy KDF |
| Rollback credential | Password cũ hoặc reset token đã dùng sống lại | Credential version/epoch, event log và session invalidation |
| Rò rỉ trong restore test | Hash/password canary bị ghi vào log hoặc gửi ra SaaS | Môi trường cô lập, dữ liệu synthetic, log allowlist |
| Tác dụng phụ ngoài ý muốn | Restore test gửi email reset thật | Chặn egress, tắt worker/webhook, fake provider |

**Mã hóa backup không thay password hashing.** Nếu attacker có cả backup đã giải mã và pepper/key liên quan, rủi ro dò đoán ngoại tuyến tăng đáng kể. Ngược lại, một database được mã hóa at-rest vẫn cần KDF phù hợp vì ứng dụng phải giải mã dữ liệu khi vận hành và bản dump có thể bị lộ ở một lớp khác.

## 4. Chuẩn bị artifact backup: xác thực trước khi restore

Trước khi chạy restore, xác định chính xác artifact, thời điểm, nguồn, phiên bản schema và dependency liên quan.

### 4.1. Manifest backup nên mô tả gì?

| Trường | Mục đích |
| --- | --- |
| `backup_id` | Định danh duy nhất của bản backup |
| `source_environment` | Production/staging/region/cluster nguồn |
| `created_at_utc` | Thời điểm snapshot bắt đầu/kết thúc |
| `database_name` và scope | Database/schema/table được backup |
| `schema_version` | Phiên bản migration/schema |
| `application_release` | Phiên bản ứng dụng tạo hoặc quản lý dữ liệu |
| `crypto_profile_registry_version` | Danh sách profile verifier được hỗ trợ tại thời điểm tạo |
| `object_size` và checksum | Phát hiện file bị cắt hoặc thay đổi |
| `encryption_key_id` | Định danh khóa mã hóa backup, không phải key material |
| `manifest_signature` hoặc MAC | Xác thực manifest từ nguồn tin cậy |
| `restore_point` / WAL range | Xác định điểm phục hồi và tính nhất quán giao dịch |

Manifest là metadata, không nên chứa password hash, password, pepper hoặc token. Chữ ký/MAC cần được bảo vệ tách khỏi quyền ghi artifact; nếu cùng một principal có thể sửa backup và tạo chữ ký mới, lớp xác thực mất ý nghĩa.

### 4.2. Checksum khác chữ ký

- **Checksum/hash file** như SHA-256 phát hiện thay đổi ngẫu nhiên khi giá trị tham chiếu được bảo vệ.
- **MAC/chữ ký số** cung cấp bằng chứng xác thực nguồn tạo khi khóa ký được quản lý độc lập.
- **AEAD authentication tag** xác minh tính xác thực/toàn vẹn ciphertext theo khóa và associated data; vẫn cần quản lý key và provenance.

Không ghi checksum vào cùng một thư mục có quyền sửa giống backup rồi coi đó là bằng chứng chống attacker. Lưu manifest/chữ ký ở hệ thống có quyền ghi riêng, audit và retention phù hợp.

### 4.3. Kiểm tra mã hóa và khóa backup

Trước restore:

1. Xác nhận `encryption_key_id` tồn tại và principal khôi phục được cấp quyền đúng phạm vi.
2. Thử giải mã/kiểm tra authentication tag bằng quy trình được phê duyệt.
3. Không xuất khóa mã hóa backup ra log hoặc file tạm không bảo vệ.
4. Kiểm tra rotation/retention: khóa cũ có còn được giữ theo chính sách để giải mã backup cũ không?
5. Ghi lại ai đã truy cập artifact và thời điểm nào.

Khóa mã hóa backup và **pepper dùng trong password hashing là hai loại secret khác nhau**. Đừng mặc định khôi phục được một khóa thì có thể verify mọi password hash.

## 5. Restore trong môi trường cô lập trước khi đưa dịch vụ trở lại

Không nên thử nghiệm restore production backup trên một môi trường có thể gửi email, SMS, webhook, push notification hoặc kết nối tới dịch vụ thật.

### 5.1. Isolation checklist

- Dùng cluster/database đích riêng, network segment riêng và danh tính dịch vụ giới hạn.
- Chặn outbound network theo mặc định; chỉ mở endpoint cần thiết cho artifact, KMS và telemetry nội bộ đã duyệt.
- Tắt scheduler, email/SMS worker, webhook, event consumer và background jobs có tác dụng phụ.
- Dùng provider giả lập cho reset email, MFA delivery và notification.
- Không cho người dùng thật hoặc nhân viên sử dụng tài khoản production đăng nhập vào môi trường restore test.
- Bảo vệ snapshot, log, terminal output và báo cáo; không đưa verifier đầy đủ vào ticket.
- Đặt thời hạn cho môi trường thử nghiệm và xóa artifact theo quy trình sau khi kiểm tra.

### 5.2. Vì sao không nên kết nối restore test với production?

Một bản backup có thể chứa reset token chưa hết hạn, queued jobs chưa được xử lý, webhook event hoặc session còn hiệu lực ở thời điểm snapshot. Nếu môi trường test kết nối tới provider thật, việc khởi động worker có thể gửi lại thông báo, tiêu thụ token, tạo giao dịch hoặc phát hành session không mong muốn.

**Tách biệt network và danh tính** là lớp bảo vệ quan trọng. Chỉ đặt `APP_ENV=test` không đủ nếu credentials production vẫn có sẵn trong biến môi trường.

## 6. Kiểm tra schema và dữ liệu credential sau restore

Trước khi chạy bất kỳ KDF đắt tiền nào, xác minh schema và dữ liệu cơ bản:

1. Các bảng credential, account và metadata tồn tại đúng phiên bản.
2. Primary key/foreign key và quan hệ account–credential không bị mất.
3. Verifier không bị cắt, null ngoài dự kiến hoặc chuyển encoding.
4. Scheme/profile ID khớp prefix/format và registry server.
5. Cost parameters thuộc allowlist đã phê duyệt.
6. Input policy version, pepper key ID và timestamp còn nguyên.
7. Không có bản ghi credential mồ côi, trùng hoặc nhiều verifier hoạt động trái chính sách.

### 6.1. Truy vấn tổng hợp, không xuất verifier

Ví dụ SQL PostgreSQL (tên bảng/cột cần điều chỉnh theo schema thực tế):

```sql
-- Đếm bản ghi theo profile; không trả password hash.
SELECT scheme_id, input_policy_version, COUNT(*) AS total
FROM password_credentials
GROUP BY scheme_id, input_policy_version
ORDER BY total DESC;

-- Phát hiện các trường bắt buộc bị thiếu.
SELECT
    COUNT(*) FILTER (WHERE verifier IS NULL) AS missing_verifier,
    COUNT(*) FILTER (WHERE scheme_id IS NULL OR scheme_id = '') AS missing_scheme,
    COUNT(*) FILTER (
        WHERE input_policy_version IS NULL OR input_policy_version = ''
    ) AS missing_input_policy,
    COUNT(*) FILTER (WHERE password_secret_version < 1) AS bad_secret_version,
    COUNT(*) FILTER (WHERE hash_revision < 1) AS bad_hash_revision
FROM password_credentials;

-- Kiểm tra verifier vượt trần kỹ thuật; chỉ trả số lượng.
SELECT COUNT(*) AS oversized_records
FROM password_credentials
WHERE octet_length(verifier) > 1024;
```

Các ngưỡng `1024`, tên bảng và cột chỉ là ví dụ. **Không áp một trần cố định nếu format hợp lệ của hệ thống dài hơn**. Trước khi dùng truy vấn, đối chiếu schema thực tế và kiểm thử trên môi trường cô lập.

### 6.2. Kiểm tra quan hệ account–credential

```sql
-- Credential không có account tương ứng.
SELECT COUNT(*) AS orphan_credentials
FROM password_credentials pc
LEFT JOIN accounts a ON a.account_id = pc.account_id
WHERE a.account_id IS NULL;

-- Account có trạng thái yêu cầu password nhưng không có credential.
-- Điều kiện này phụ thuộc mô hình account thực tế.
SELECT COUNT(*) AS missing_required_credentials
FROM accounts a
LEFT JOIN password_credentials pc ON pc.account_id = a.account_id
WHERE a.password_auth_enabled = TRUE
  AND pc.account_id IS NULL;
```

Nếu ứng dụng hỗ trợ SSO/passkey-only, không được coi mọi account không có password credential là lỗi. Query phải phản ánh **mô hình xác thực thật**, không ép tạo mật khẩu mặc định.

### 6.3. Kiểm tra không làm biến đổi verifier

Các chuỗi PHC/MCF có thể phân biệt hoa/thường và encoding. Không chạy `LOWER()`, `TRIM()`, Unicode normalization hoặc chuyển collation lên verifier. Nếu dữ liệu được xuất/nhập qua CSV hoặc spreadsheet, cần kiểm tra nguy cơ tự chuyển kiểu, cắt chuỗi, loại ký tự `$`, `+`, `/` hoặc biến đổi dấu cách.

## 7. Xác minh format và giới hạn cost trước khi chạy KDF

Một restore có thể chứa hash cũ hoặc dữ liệu bị sửa. Đừng gọi KDF trực tiếp trên mọi chuỗi chỉ vì chúng nằm trong cột `verifier`.

### 7.1. Allowlist profile

| Profile | Metadata cần đọc | Điều cần kiểm tra |
| --- | --- | --- |
| Argon2id PHC | Variant, version, `m/t/p`, salt, digest | Phiên bản hỗ trợ, kích thước, memory/time/parallelism trong bounds |
| bcrypt | Prefix/variant, cost, payload | Variant được thư viện hỗ trợ, cost nằm trong tập profile legacy cho phép |
| scrypt | `N/r/p`, salt, output length | Tham số hợp lệ, memory cap và giới hạn concurrency |
| PBKDF2 | PRF, iterations, salt, digest length | PRF được phép, iterations có bounds, output length đúng |
| Unknown/ambiguous | Không đủ provenance | Không tự đoán thuật toán hoặc chạy thử nhiều verifier |

**Giới hạn cost là yêu cầu availability và security.** Một chuỗi Argon2id có `m` cực lớn có thể khiến tiến trình hết RAM; PBKDF2 iterations cực cao có thể giữ CPU lâu; scrypt `N/r/p` không hợp lệ hoặc quá lớn có thể gây cạn tài nguyên. Chỉ profile do server phê duyệt mới được phép verify.

### 7.2. Parser chính thức và validation ứng dụng

- Dùng parser/verify API được thư viện cung cấp, không tự triển khai Argon2/bcrypt/scrypt.
- Đọc metadata theo format/version đã xác định và so với allowlist.
- Đặt giới hạn tổng số phép KDF chạy đồng thời khi quét/canary.
- Không để dữ liệu trong backup tự quyết định số RAM/CPU không giới hạn.
- Nếu record malformed, ghi mã lỗi nội bộ và xử lý theo recovery; không fallback bằng cách thử MD5/SHA-1 hoặc nhiều cách encoding.

### 7.3. Kiểm tra hash không đồng nghĩa kiểm tra password

Parser có thể xác nhận chuỗi Argon2id có cấu trúc đúng, salt và digest decode được. Nhưng nếu digest bị sửa một byte mà vẫn đúng độ dài, parser vẫn có thể chấp nhận format. **Chỉ phép verify với password ứng viên đã biết mới xác nhận cặp password–verifier hoạt động.** Với người dùng thật, ta không biết password và không nên cố đoán.

## 8. Canary credential và fixture tổng hợp: kiểm tra verify thực tế

Để kiểm tra ứng dụng sau restore có thể verify password đúng, cần dữ liệu thử nghiệm được thiết kế từ trước.

### 8.1. Canary account nên có đặc điểm gì?

- Là tài khoản kỹ thuật/synthetic, không thuộc người dùng thật và không có quyền học tập/quản trị.
- Được đánh dấu riêng và bị chặn đăng nhập công khai hoặc chỉ cho phép kiểm tra qua harness nội bộ.
- Có password thử nghiệm ngẫu nhiên, không dùng ở bất kỳ dịch vụ thật nào.
- Password canary được giữ trong secret store dành cho test/DR, **không nằm trong backup database cùng verifier**.
- Hash canary được tạo bằng các profile hiện hành; nếu cần kiểm tra legacy, fixture lịch sử riêng được tạo từ phiên bản thư viện cũ.
- Sau restore, chỉ harness có quyền mới được verify; không in password hoặc hash ra output.
- Có quy trình rotate/revoke canary và bảo vệ nó khỏi bị dùng như tài khoản backdoor.

Không tạo một tài khoản admin có mật khẩu biết trước làm canary. Không đặt password canary giống nhau ở production, staging và DR.

### 8.2. Canary kiểm tra được điều gì?

| Kết quả | Bằng chứng |
| --- | --- |
| Password canary đúng verify thành công | Library, parser, schema, encoding và verifier canary tương thích |
| Password canary sai verify thất bại | Negative verification hoạt động |
| Canary legacy verify được | Adapter hỗ trợ fixture/format lịch sử tương ứng |
| KMS/pepper canary hoạt động | Quyền truy cập key version và đường tích hợp đã kiểm tra |
| Canary sau khi restore thất bại | Có regression về artifact, schema, dependency, input policy hoặc secret |

Canary **không chứng minh tất cả password người dùng đúng**; nó chỉ là smoke test có kiểm soát. Kết hợp nó với inventory metadata, fixture lịch sử và restore drill.

### 8.3. Ví dụ Python: verify canary bằng Argon2id

Đoạn mã minh họa sử dụng `argon2-cffi`. `CANARY_PASSWORD` phải được đọc từ secret store trong môi trường cô lập; không hardcode vào repository hoặc log.

```python
import os
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher()


def verify_restored_canary(stored_verifier: str, canary_password: str) -> bool:
    # Caller phải xác thực format/profile và cost bounds từ registry
    # trước khi gọi verify; không chạy KDF trên metadata tùy ý trong backup.
    try:
        return hasher.verify(stored_verifier, canary_password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Ghi reason code ở caller; không log verifier hoặc password.
        return False


def run_canary_check(restored_record: dict[str, str]) -> None:
    canary_password = os.environ["DR_CANARY_PASSWORD"]
    ok = verify_restored_canary(
        restored_record["verifier"],
        canary_password,
    )
    if not ok:
        raise RuntimeError("RESTORE_CANARY_VERIFY_FAILED")
```

Ví dụ không hoàn chỉnh cho production: secret store có thể cung cấp password qua API thay vì environment variable; cần giới hạn quyền, thời gian sống và tránh dump process environment. Caller chỉ nên ghi `RESTORE_CANARY_VERIFY_FAILED` và mã lần chạy, không in biến `restored_record`.

### 8.4. Fixture lịch sử cho bcrypt, scrypt và PBKDF2

Canary hiện hành chỉ kiểm tra profile hiện hành. Nếu production có verifier legacy, hãy tạo **fixture synthetic** bằng đúng phiên bản thư viện từng tạo hash:

| Fixture | Thành phần | Kiểm tra |
| --- | --- | --- |
| `legacy_bcrypt_v1` | Hash bcrypt tạo bằng library/version cũ | Verify đúng/sai, prefix/cost và input byte policy |
| `legacy_scrypt_v1` | Salt, `N/r/p`, digest và format cũ | Verify với memory cap |
| `legacy_pbkdf2_v1` | PRF, iterations, salt, digest length | Verify đúng tham số lịch sử |
| `legacy_unicode_raw_v0` | Password Unicode dùng raw UTF-8 | Không tự chuyển sang NFC khi verify |
| `legacy_bcrypt_long_input` | Input từng vượt 72 byte theo hành vi cũ | Kiểm tra compatibility có giới hạn, không cắt ngầm hash mới |

Không lấy hash của người dùng thật làm fixture. Một password hash vẫn có thể bị dò ngoại tuyến nếu được đưa vào repository công khai hoặc CI artifact.

## 9. Pepper, KMS và các secret phải phục hồi đồng bộ

Nếu password hashing dùng pepper, database chỉ chứa hash/verifier và **key ID/version**. Pepper thật được quản lý ngoài database, thường qua KMS/HSM/secret manager.

### 9.1. Điều gì xảy ra nếu backup database mới hơn secret backup?

```text
Database snapshot:
  account A -> pepper_key_id = password-pepper-v3

KMS recovery:
  chỉ khôi phục được key v1 và v2

Kết quả:
  không thể thực hiện đúng công thức verify cho account A.
```

Không giải quyết bằng cách bỏ pepper rồi thử password trực tiếp với hash. Điều đó thay đổi giao thức và có thể tạo bypass. Cần có kế hoạch **backup/retention/restore key version** phù hợp, hoặc quy trình recovery/reset đã xác minh cho những account không thể verify.

### 9.2. Ma trận phục hồi secret

| Thành phần | Nơi quản lý | Cần kiểm tra sau restore |
| --- | --- | --- |
| Backup encryption key | KMS/HSM/key vault | Giải mã artifact và xác thực tag |
| Password pepper | KMS/HSM/secret manager | Key ID/version lịch sử còn dùng được và service có quyền |
| Token signing key | Secret manager/KMS | Có thể verify token/rotation; cân nhắc vô hiệu token cũ |
| Session signing/encryption key | KMS/secret store | Không làm sống lại session đã thu hồi |
| TOTP encryption key | KMS/HSM | Có thể giải mã seed theo policy; không log seed |
| TLS/private keys | PKI/secret manager | Chứng thư/khóa phù hợp môi trường khôi phục |

Không nhất thiết tất cả key phải dùng cùng một backup domain. Tách quyền và tách quy trình khôi phục có thể giảm blast radius, nhưng phải đảm bảo **tính nhất quán giữa DB snapshot và các key version mà dữ liệu phụ thuộc**.

### 9.3. KMS outage phải fail closed

Nếu KMS chưa sẵn sàng, password verifier phụ thuộc pepper không thể xác minh theo đúng thiết kế. Có thể trả trạng thái dịch vụ tạm thời không khả dụng và tiếp tục khôi phục KMS; **không bỏ pepper, không dùng key mới thay cho key cũ nếu công thức không tương thích, không cấp login**.

## 10. Rủi ro rollback credential sau khi restore snapshot cũ

Đây là phần dễ bị bỏ sót khi kiểm tra “hash có verify được không”.

Giả sử backup lúc 02:00 chứa hash của password cũ. Đến 09:00, người dùng phát hiện password bị lộ, đổi mật khẩu và thu hồi mọi session. Đến 10:00, hệ thống restore backup 02:00. Nếu chỉ phục hồi bảng password credential, hash cũ quay lại; **mật khẩu đã bị thu hồi có thể được chấp nhận lại**.

Tương tự, snapshot cũ có thể làm sống lại:

- Reset token đã dùng hoặc đã bị thu hồi.
- Session/refresh token bị revoke sau thời điểm backup.
- MFA recovery code đã sử dụng.
- Trạng thái `must_reset_password`, cờ compromise hoặc credential version cũ.
- Quyền truy cập vừa bị thu hồi.

### 10.1. Restore có thể làm lùi trạng thái bảo mật

Backup phục hồi dữ liệu tại một thời điểm; nó không tự biết các sự kiện bảo mật đã xảy ra sau đó. Nếu restore cả bảng credential và session từ snapshot cũ, cần xử lý **credential rollback** như một phần của DR.

### 10.2. Biện pháp giảm rủi ro

1. Duy trì **security event log/credential change ledger** ở miền lưu trữ được bảo vệ riêng hoặc có thể replay sau restore.
2. Dùng một **credential epoch/version đơn điệu** nằm ngoài phạm vi rollback của database chính, nếu kiến trúc cho phép; sau restore, từ chối credential/session có epoch cũ.
3. Nếu không thể chứng minh trạng thái thu hồi sau backup đã được phục hồi, **vô hiệu hóa session và refresh token** có thể bị ảnh hưởng.
4. Thu hồi/reset token và recovery code dựa trên trạng thái đáng tin cậy; không để token đã dùng sống lại.
5. Xác định tài khoản có password change/reset/compromise trong khoảng từ backup tới sự cố; áp dụng reset/step-up phù hợp.
6. Với trường hợp không có event ledger đủ tin cậy, cân nhắc **buộc xác thực lại hoặc reset credential theo phạm vi rủi ro** trước khi mở dịch vụ.

Không phải mọi restore đều cần reset toàn bộ mật khẩu. Phạm vi phụ thuộc RPO, nguồn audit độc lập, khả năng replay sự kiện và bằng chứng tính toàn vẹn. Nhưng nếu không thể chứng minh credential revocation đã được giữ, **không được tuyên bố trạng thái bảo mật đã phục hồi đầy đủ**.

### 10.3. Không chỉ kiểm tra `password_hash`

| Dữ liệu | Nguy cơ khi rollback | Kiểm tra/khôi phục |
| --- | --- | --- |
| Password verifier | Password cũ được chấp nhận lại | Credential epoch/change ledger, reset theo rủi ro |
| `password_secret_version` | Session cũ tưởng vẫn hợp lệ | Đối chiếu version đơn điệu ngoài DB hoặc invalidate session |
| Session/refresh token | Session đã revoke sống lại | Revoke toàn bộ hoặc theo epoch/time window |
| Reset token | Token đã dùng sống lại | Invalidate token cũ, tạo token mới qua flow hợp lệ |
| Recovery codes | Code đã sử dụng được chấp nhận lại | Rotate/revoke và yêu cầu người dùng tạo bộ mới khi cần |
| MFA state | Thiết bị đã gỡ/thêm bị rollback | Reconcile enrollment/recovery events |
| Account status/roles | Account bị khóa hoặc quyền bị thu hồi sống lại | Replay audit/security events và rà soát quyền |
| Pepper key ID | Record trỏ tới key không còn sẵn | Restore đúng key version hoặc recovery đã xác minh |

## 11. Quy trình kiểm tra sau restore theo từng giai đoạn

```mermaid
flowchart TD
    A["Chọn backup + manifest đã xác thực"] --> B["Kiểm tra checksum/chữ ký và giải mã"]
    B --> C["Restore vào môi trường cô lập"]
    C --> D["Kiểm tra schema, row counts và quan hệ"]
    D --> E["Kiểm tra verifier format/metadata/cost bounds"]
    E --> F["Khôi phục và kiểm tra pepper/KMS/key versions"]
    F --> G["Verify canary và fixture synthetic"]
    G --> H["Đối chiếu credential events sau backup"]
    H --> I["Reconcile session, reset token, MFA và revocation"]
    I --> J["Smoke test login/MFA/reset không có side effect"]
    J --> K{"Tất cả guardrail đạt?"}
    K -->|Không| L["Giữ hệ thống cô lập; xử lý blocker"]
    K -->|Có| M["Phê duyệt mở dịch vụ theo runbook"]
```

### 11.1. Stage A — Artifact và nguồn gốc

- Chọn đúng backup ID, source, thời điểm và restore point.
- Kiểm tra chữ ký/MAC của manifest, checksum và kích thước.
- Xác nhận backup giải mã được bằng key version đã phê duyệt.
- Ghi audit người thực hiện, thời gian và artifact ID.

### 11.2. Stage B — Restore và schema

- Restore vào database/cluster riêng.
- Áp dụng schema migration đúng thứ tự; tránh tự chạy migration production mới trên dữ liệu cũ mà chưa kiểm thử.
- Kiểm tra row count, quan hệ account–credential, null/truncated records và profile distribution.
- Kiểm tra collation/encoding; không biến đổi verifier.

### 11.3. Stage C — Crypto compatibility

- Xác nhận registry profile tương thích với mọi format cần verify.
- Kiểm tra parser và cost bounds trước KDF.
- Kiểm tra quyền KMS và pepper key version.
- Verify canary hiện hành và fixture lịch sử tổng hợp.
- Đo CPU/RAM/latency và concurrency khi chạy smoke test.

### 11.4. Stage D — Credential freshness và auth state

- Replay/đối chiếu sự kiện password change/reset/compromise sau backup.
- Đối chiếu credential epoch/version.
- Vô hiệu hóa session/refresh token không thể chứng minh còn hợp lệ.
- Kiểm tra reset token/recovery code one-time state.
- Kiểm tra MFA enrollment/revocation và quyền account.

### 11.5. Stage E — End-to-end và phê duyệt

- Smoke test đăng nhập canary, sai password, MFA, reset và đổi password.
- Đảm bảo email/SMS/webhook vẫn dùng fake provider trong DR test.
- Kiểm tra response không lộ account existence hoặc exception.
- Xác nhận metrics/log không chứa password/verifier/token/pepper.
- Ghi kết quả, blocker, RPO/RTO đạt được và người phê duyệt mở dịch vụ.

## 12. RPO, RTO và ưu tiên phục hồi cho credential

**RPO** (*Recovery Point Objective*) là mức mất dữ liệu theo thời gian chấp nhận được; **RTO** (*Recovery Time Objective*) là thời gian mục tiêu để phục hồi dịch vụ. Hai mục tiêu này cần gắn với dữ liệu xác thực:

| Dữ liệu | Câu hỏi RPO/RTO |
| --- | --- |
| Password credential | Nếu mất password change sau snapshot, password cũ có thể sống lại không? |
| Credential change ledger | Có thể replay mọi sự kiện sau backup trong thời gian mục tiêu không? |
| Pepper/KMS | Key version cũ có sẵn trong RTO không? |
| Session/revocation | Có thể vô hiệu session cũ nhanh chóng không? |
| Reset/MFA state | Có thể ngăn token/code đã dùng bị dùng lại không? |
| Application/crypto registry | Có bản build tương thích để verify mọi hash trong backup không? |

Một RTO nhanh nhưng phục hồi bằng cách **bỏ pepper hoặc chấp nhận mọi hash** là không đạt yêu cầu bảo mật. Ngược lại, quy trình kiểm tra quá lâu có thể kéo dài outage; cần chuẩn bị canary, fixture, backup manifest và runbook trước sự cố.

### 12.1. Ma trận dependency cần phục hồi

| Thành phần | Phụ thuộc | Bằng chứng sẵn sàng |
| --- | --- | --- |
| Database backup | Encryption key, storage, schema version | Manifest xác thực và restore thành công |
| Password verifier | Crypto library/provider, profile registry, input policy | Fixture/canary verify đúng |
| Pepper | KMS key version, IAM, network | Test key access trong môi trường cô lập |
| MFA secrets | KMS encryption key, provider config | Test challenge bằng account synthetic |
| Session/revocation | Signing keys, epoch/event ledger | Session cũ bị vô hiệu đúng chính sách |
| Reset delivery | Email/SMS provider, template, rate limit | Fake provider và one-time token test |
| Application | Image, config, dependencies | Build có provenance và compatibility test |

## 13. Tương thích từng thuật toán sau restore

### 13.1. Argon2id

- Định dạng PHC có thể chứa variant, version, `m`, `t`, `p`, salt và digest.
- Cần đúng thư viện/parser hỗ trợ version đã dùng; không tự viết parser sơ sài.
- Validate memory/time/parallelism bounds **trước khi chạy** để hash bị sửa không gây DoS.
- Test canary đúng/sai và fixture được tạo từ version lịch sử.
- Kiểm tra profile mới có thể verify hash cũ; không tự rehash mọi account trong quá trình restore.

### 13.2. bcrypt

- Kiểm tra prefix/variant và cost lịch sử.
- Nhiều triển khai bcrypt có giới hạn **72 byte**, không phải 72 ký tự; behavior giữa các phiên bản có thể khác (cắt ngầm hoặc từ chối).
- Fixture cần có Unicode, input dài và đúng input policy từng phát hành.
- Không cắt password mới âm thầm để “làm canary pass”.

### 13.3. scrypt

- Lưu/đọc đúng `N`, `r`, `p`, salt, output length và serialization version.
- Kiểm tra memory cap; scrypt có thể chiếm RAM lớn tùy tham số.
- Giới hạn số phép verify đồng thời trong smoke test và sau khi mở dịch vụ.

### 13.4. PBKDF2

- Xác định đúng PRF (ví dụ HMAC-SHA256), iterations, salt và digest length.
- Verify theo tham số lịch sử, không thay bằng iterations mặc định mới.
- Với format tự mô tả theo framework, dùng adapter đúng framework/version.

### 13.5. Legacy hash nhanh hoặc không rõ nguồn gốc

Nếu backup chứa MD5/SHA-1 hoặc công thức tự chế:

- Không coi đây là cấu hình được chấp nhận cho hash mới.
- Không thử nhiều công thức tùy ý để tìm một cái khớp.
- Nếu có provenance đủ tin cậy và policy cho phép, chỉ giữ verifier legacy có kiểm soát trong lộ trình chuyển đổi.
- Nếu format không rõ hoặc có bằng chứng compromise, dùng recovery/reset đã xác minh thay vì đoán thuật toán.
- Chỉ rehash sang KDF mới khi có **password ứng viên đã verify**, không rehash digest cũ.

## 14. Ví dụ inventory và canary harness

### 14.1. SQL chỉ trả profile counts

```sql
SELECT
    scheme_id,
    input_policy_version,
    COUNT(*) AS credential_count,
    MIN(hash_updated_at) AS oldest_hash_update,
    MAX(hash_updated_at) AS newest_hash_update
FROM password_credentials
GROUP BY scheme_id, input_policy_version
ORDER BY credential_count DESC;
```

Không thêm `verifier`, `salt`, `digest`, email hoặc password vào báo cáo. Timestamp có thể làm lộ thông tin vận hành; giới hạn người xem và retention.

### 14.2. Python: smoke test không in secret

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class CanaryResult:
    name: str
    passed: bool
    reason_code: str


def check_argon2id_canary(
    stored_verifier: str,
    canary_password: str,
    *,
    hasher: PasswordHasher,
) -> CanaryResult:
    try:
        hasher.verify(stored_verifier, canary_password)
        return CanaryResult("argon2id_current", True, "VERIFY_OK")
    except VerifyMismatchError:
        return CanaryResult("argon2id_current", False, "PASSWORD_MISMATCH")
    except (InvalidHashError, VerificationError):
        return CanaryResult("argon2id_current", False, "VERIFIER_INVALID")


def assert_restore_canary(result: CanaryResult) -> None:
    if not result.passed:
        # Không đưa password/verifier vào exception.
        raise RuntimeError(f"RESTORE_CANARY_FAILED:{result.reason_code}")
```

Caller phải lấy `stored_verifier` từ database đã restore và `canary_password` từ secret store test. Không serialize object record hoặc dataclass có secret; `CanaryResult` chỉ chứa tên profile, boolean và reason code.

### 14.3. Test âm tính

Canary không chỉ kiểm tra password đúng:

```python
def test_canary_wrong_password_is_rejected(
    restored_verifier: str,
    hasher: PasswordHasher,
) -> None:
    try:
        hasher.verify(restored_verifier, "Definitely-wrong-test-password")
    except VerifyMismatchError:
        return
    raise AssertionError("Negative password verification did not reject")
```

Đây là test harness minh họa; password sai phải là dữ liệu tổng hợp. Không dùng account người dùng thật để thử password sai.

### 14.4. Vì sao không chạy verify với mọi user?

Không có password của từng người, không thể verify digest. Chạy KDF trên hash không có candidate cũng không xác minh được password. Một batch parser có thể kiểm tra **cấu trúc/metadata** của tất cả record, nhưng cần giới hạn CPU/RAM và không biến nó thành brute-force.

## 15. Lỗi thường gặp khi kiểm tra sau restore

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Chỉ đếm số hàng và kết luận login hoạt động | Không kiểm tra verifier, KMS, schema hoặc auth flow | Kết hợp structural audit, canary và end-to-end test |
| So sánh hash với chuỗi trước backup | Salt có thể khác; hash có thể hợp lệ nhưng nội dung đã đổi | Dùng checksum/signature backup và canary verify |
| Parse PHC thành công rồi coi password đúng | Parse không xác nhận password | Verify bằng candidate canary có kiểm soát |
| Dùng password người dùng thật để test | Tăng bề mặt lộ và có thể gây lockout | Synthetic fixture/canary |
| Dump toàn bộ hash ra CSV | Cho phép dò đoán ngoại tuyến và tạo bản sao khó quản lý | Báo cáo tổng hợp metadata |
| Restore backup DB nhưng quên pepper/KMS | Không thể xác minh credential phụ thuộc pepper | Khôi phục key version và quyền KMS |
| Bỏ pepper khi KMS lỗi | Thay đổi giao thức, có thể bypass | Fail closed và khôi phục secret |
| Không kiểm tra KDF cost | Hash độc hại/metadata sai có thể gây OOM | Allowlist và bounds trước KDF |
| Dùng library mới nhưng bỏ test hash cũ | Có thể mất tương thích bcrypt/PBKDF2/scrypt | Fixture lịch sử và compatibility matrix |
| Bật worker trong restore test | Có thể gửi email/SMS/webhook thật | Isolate network, fake provider |
| Restore cả session từ snapshot cũ | Session đã revoke có thể sống lại | Invalidate hoặc reconcile theo epoch/event ledger |
| Không replay password change sau backup | Password cũ có thể hợp lệ trở lại | Credential change ledger và recovery policy |
| Ghi log canary password/hash | Biến bài test thành nguồn lộ secret | Output reason code, không in input/verifier |
| Chạy batch KDF không giới hạn | Cạn CPU/RAM và kéo dài outage | Semaphore, quota và bounded queue |
| Tự rehash toàn bộ sau restore | Không có password ứng viên; có thể phá format | Rehash-on-login hoặc reset hợp lệ |
| Sửa cost trong metadata để “nâng cấp” | Digest không được tính lại | Verify password rồi tạo hash mới |

## 16. Kiểm thử backup và restore cho password credential

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| BR-01 | Manifest có chữ ký hợp lệ | Artifact được xác thực nguồn và integrity |
| BR-02 | Checksum không khớp | Dừng restore, không dùng artifact hỏng |
| BR-03 | Manifest bị thay nhưng chữ ký không hợp lệ | Từ chối artifact |
| BR-04 | Backup ciphertext bị cắt | Giải mã/authentication thất bại |
| BR-05 | Backup key version cũ | Có thể giải mã theo quyền được duyệt |
| BR-06 | Restore vào môi trường cô lập | Không kết nối provider production ngoài phạm vi |
| BR-07 | Schema version cũ | Migration theo thứ tự được kiểm thử |
| BR-08 | Credential row count và quan hệ | Đạt đối chiếu theo manifest/source |
| BR-09 | Verifier bị cắt/oversized | Phát hiện qua audit, không chạy KDF |
| BR-10 | Scheme ID không khớp prefix | Từ chối record và phát hiện corruption |
| BR-11 | Argon2id PHC legacy | Parser và fixture verify thành công |
| BR-12 | Argon2id cost vượt bounds | Bị chặn trước khi cấp phát RAM |
| BR-13 | bcrypt prefix/cost lịch sử | Verify đúng theo library/variant được hỗ trợ |
| BR-14 | bcrypt input legacy trên 72 byte | Hành vi đúng input policy đã phát hành |
| BR-15 | scrypt N/r/p legacy | Verify trong memory cap |
| BR-16 | PBKDF2 PRF/iterations legacy | Verify đúng salt/cost lịch sử |
| BR-17 | Hash MD5/SHA-1 cũ | Không dùng làm profile tạo mới; xử lý theo migration policy |
| BR-18 | Format unknown/ambiguous | Không đoán thuật toán, có recovery path |
| BR-19 | Canary Argon2id đúng password | Verify thành công, không log secret |
| BR-20 | Canary Argon2id sai password | Verify thất bại |
| BR-21 | Canary legacy bcrypt/PBKDF2/scrypt | Adapter tương ứng hoạt động |
| BR-22 | Canary secret store không sẵn | Restore check fail rõ ràng, không hardcode fallback |
| BR-23 | Pepper key version được khôi phục | Verify canary pepper thành công |
| BR-24 | Pepper KMS unavailable | Không bỏ pepper hoặc cấp login |
| BR-25 | Password đổi sau thời điểm backup | Password cũ không sống lại sau reconcile |
| BR-26 | Reset token đã dùng sau backup | Token không được tái sử dụng |
| BR-27 | Session đã revoke sau backup | Session bị invalidate/reconcile |
| BR-28 | MFA enrollment/recovery thay đổi sau backup | Trạng thái được replay hoặc recovery theo policy |
| BR-29 | Credential epoch ngoài DB cao hơn snapshot | Record/session epoch cũ bị từ chối |
| BR-30 | Restore test bật worker | Fake provider được dùng; không gửi thông báo thật |
| BR-31 | KDF smoke test nhiều profile | CPU/RAM/concurrency trong guardrail |
| BR-32 | Log/trace của restore harness | Không có password, verifier, pepper, token hoặc OTP |
| BR-33 | Inventory query | Chỉ trả counts/profile buckets |
| BR-34 | Rollback app version | Bản ứng dụng đọc được mọi format đã ghi |
| BR-35 | Backup cũ được restore lại lần nữa | Credential revocation/replay policy vẫn được áp dụng |
| BR-36 | Mở dịch vụ sau DR | MFA, rate limit, session policy và error handling đạt smoke test |

### 16.1. Ma trận bằng chứng sign-off

| Gate | Evidence bắt buộc | Người/nhóm xác nhận |
| --- | --- | --- |
| Artifact | Manifest, signature/checksum, backup ID | Backup/platform owner |
| Restore | Log restore đã redacted, schema version, row counts | DBA/DB reliability |
| Crypto | Profile inventory, parser audit, canary/fixture results | Auth/security owner |
| Secrets | KMS key IDs, quyền truy cập, pepper canary | Secrets/KMS owner |
| Credential freshness | Event replay, epoch, reset/session invalidation | Identity/security owner |
| Isolation | Egress rules, fake providers, worker state | Platform/SRE |
| Go-live | Smoke tests, RPO/RTO, blockers, rollback plan | Incident commander/service owner |

Không đánh dấu “password hashes healthy” chỉ vì database đã online. Sign-off cần bằng chứng **verify behavior, secret availability và credential freshness**.

## 17. Case study: backup hợp lệ nhưng người dùng không đăng nhập được

Một nền tảng học tập phục hồi database sau lỗi lưu trữ. Backup manifest hợp lệ, checksum đúng, restore hoàn tất. Dashboard chỉ báo:

```text
accounts restored: 1,200,000
password_credentials restored: 1,198,400
database status: healthy
```

Sau khi mở dịch vụ, nhiều người dùng báo password đúng nhưng không đăng nhập được. Nhóm vận hành xem xét ba khả năng:

1. Một đợt migration trước sự cố đã chuyển hash sang Argon2id profile mới nhưng ứng dụng DR chỉ hỗ trợ bcrypt/PBKDF2.
2. Database snapshot chứa `pepper_key_id=v4`, trong khi KMS recovery chỉ có key v1–v3.
3. Backup được tạo trước đợt reset mật khẩu sau một incident; trạng thái credential/session chưa được replay.

### 17.1. Điều tra theo bằng chứng

- **Không yêu cầu người dùng gửi mật khẩu hoặc hash** qua support ticket.
- Kiểm tra profile distribution và lỗi verifier theo mã tổng hợp, không export password hash.
- Kiểm tra KMS key version/quyền bằng canary synthetic.
- So sánh restore point với credential change ledger và security events sau thời điểm backup.
- Chạy fixture lịch sử bằng chính library/build DR.
- Xác nhận session/reset token đã revoke không bị hồi sinh.

### 17.2. Hướng khắc phục

Nếu thiếu library compatibility, triển khai image đã kiểm thử có reader cho các format cần thiết. Nếu thiếu pepper key, khôi phục đúng key version theo quy trình KMS; nếu không thể, thực hiện reset/recovery đã xác minh cho nhóm bị ảnh hưởng, không bỏ pepper.

Nếu snapshot làm lùi password state, replay event ledger/credential epoch và invalidate session/token cũ. Nếu không có bằng chứng đủ tin cậy, áp biện pháp bảo vệ theo phạm vi rủi ro trước khi mở dịch vụ.

Sau cùng, chạy lại canary, MFA, reset, session và log-leak tests; cập nhật RPO/RTO và tài liệu backup secret để lần sau không lặp lại sự cố.

### 17.3. Câu hỏi thảo luận

1. Checksum đúng có chứng minh backup không bị attacker thay thế không? Cần thêm bằng chứng nào?
2. Vì sao parser Argon2id thành công chưa chứng minh password đúng?
3. Có thể verify mọi hash người dùng mà không biết password của họ không?
4. Nếu DB được restore nhưng pepper key version bị thiếu, ứng dụng nên xử lý ra sao?
5. Vì sao restore snapshot cũ có thể làm password cũ hoặc reset token đã dùng sống lại?
6. Credential epoch nên nằm ở đâu để không bị rollback cùng database?
7. Vì sao không nên chạy KDF trên toàn bộ bảng credential chỉ để “kiểm tra hash”?
8. Canary account cần được cô lập và giữ password ở đâu?
9. Tại sao restore test cần chặn email/SMS/webhook outbound?
10. Những điều kiện nào phải đạt trước khi phê duyệt mở lại dịch vụ?

## 18. Runbook và checklist sau restore

### 18.1. Runbook ngắn

1. Chọn artifact theo backup ID/restore point; xác thực manifest, checksum/chữ ký và mã hóa.
2. Restore vào môi trường cô lập; tắt worker và outbound side effects.
3. Kiểm tra schema, row counts, quan hệ, verifier length/format và metadata.
4. Validate profile allowlist/cost bounds; không gọi KDF trên dữ liệu bất thường.
5. Khôi phục KMS/pepper và kiểm tra key version bằng canary.
6. Chạy fixture lịch sử và canary đúng/sai cho Argon2id/bcrypt/scrypt/PBKDF2.
7. Replay credential change/security events sau backup; kiểm tra epoch, password reset, MFA, session và revocation.
8. Smoke test login/MFA/reset/rehash bằng dữ liệu synthetic; xác minh log không có secret.
9. Đánh giá CPU/RAM/latency, RPO/RTO, blockers và rollback compatibility.
10. Chỉ mở dịch vụ khi các owner có bằng chứng sign-off; theo dõi tăng cường sau go-live.

### 18.2. Checklist

- [ ] Artifact đúng backup ID, nguồn, thời điểm, schema version và restore point.
- [ ] Manifest được xác thực bằng chữ ký/MAC hoặc cơ chế tin cậy tương đương; checksum hợp lệ.
- [ ] Backup được giải mã bằng key version được phê duyệt; không log key material.
- [ ] Restore test chạy trong môi trường cô lập, outbound side effects bị chặn.
- [ ] Schema, row counts, foreign keys và quan hệ account–credential được kiểm tra.
- [ ] Verifier không bị cắt, đổi encoding/collation hoặc bị biến đổi bởi export/import.
- [ ] Scheme/profile ID khớp format; parser chính thức và cost bounds được kiểm tra.
- [ ] Không thử brute-force, không dùng mật khẩu người dùng thật làm test và không xuất verifier hàng loạt.
- [ ] Canary synthetic đúng/sai verify được bằng library/build dự kiến.
- [ ] Fixture lịch sử kiểm tra được bcrypt, scrypt, PBKDF2 và Argon2id theo version cần hỗ trợ.
- [ ] Pepper/KMS key versions và quyền truy cập đã được phục hồi/kiểm tra.
- [ ] Credential change ledger/epoch sau backup đã được replay hoặc có biện pháp thay thế.
- [ ] Session, refresh token, reset token, recovery code và MFA state không bị hồi sinh trái phép.
- [ ] Rehash/restore test có giới hạn CPU/RAM/concurrency; không chạy batch KDF không kiểm soát.
- [ ] Log, trace, metrics không chứa password, full verifier, pepper, OTP, reset/session token.
- [ ] Login, MFA, password reset/change và session revocation smoke test đạt.
- [ ] RPO/RTO và các blocker được ghi lại; có người chịu trách nhiệm sign-off.
- [ ] Backup/restore drill định kỳ, có retention và quy trình xóa môi trường test.

**Điểm cần nhớ:** kiểm tra hash sau restore phải chứng minh được **artifact đáng tin, dữ liệu verifier còn nguyên, ứng dụng verify được các profile cần hỗ trợ, pepper/key version sẵn sàng và trạng thái credential chưa bị rollback**. Dùng inventory metadata và parser để kiểm tra cấu trúc; dùng canary/fixture synthetic để kiểm tra password verification thật; không brute-force hay xuất hash người dùng. Một bản backup có thể khôi phục database hoàn hảo nhưng vẫn làm sống lại password cũ, reset token hoặc session đã thu hồi. Vì vậy, **credential freshness, KMS/pepper, MFA, session revocation và security event replay là một phần của quy trình DR**, bên cạnh Argon2id/bcrypt/scrypt/PBKDF2, salt và work factor.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF, salt, work factor, pepper và nâng cấp password hash.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — quản lý key/secret, quyền truy cập, rotation và vòng đời.
- OWASP, [Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) — phân quyền, bảo vệ database và dữ liệu nhạy cảm.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — không ghi password, token và dữ liệu xác thực vào log.
- NIST, [SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/final) — kế hoạch contingency, backup, restore, RTO/RPO và kiểm thử.
- NIST, [SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — quản lý vòng đời và bảo vệ khóa mật mã.
- PostgreSQL, [Backup and Restore](https://www.postgresql.org/docs/current/backup.html) — chiến lược backup/restore và consistency.
- PostgreSQL, [Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) — WAL, restore point và PITR.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — tạo và verify Argon2id verifier.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id và tham số.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt và tham số chi phí.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, xác thực và quản lý authenticator.
