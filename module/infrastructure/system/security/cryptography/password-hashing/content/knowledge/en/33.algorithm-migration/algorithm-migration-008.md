# Đóng định dạng cũ khi migration thuật toán password hashing

## 1. “Đóng định dạng cũ” nghĩa là gì?

Khi một hệ thống nâng cấp cách lưu mật khẩu từ **MD5/SHA-1 trực tiếp, PBKDF2 hoặc bcrypt đời cũ** sang một phương án hiện hành như **Argon2id** (hoặc thuật toán khác được tổ chức phê duyệt), thường có một khoảng thời gian nhiều **định dạng password verifier** cùng tồn tại. Hệ thống cần đọc được bản cũ để xác minh người dùng, nhưng mọi mật khẩu mới phải được ghi bằng chuẩn mới. Vấn đề khó xuất hiện ở bước cuối: **khi nào có thể dừng chấp nhận định dạng cũ mà không gây mất truy cập, không làm mất dữ liệu và không mở lại lỗ hổng?**

Đây chính là chủ đề **“Đóng định dạng cũ”** thuộc chương **Migration thuật toán** trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu của module là lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

**Đóng định dạng cũ** (*retiring/decommissioning a legacy verifier format*) là tập hợp những thay đổi có kiểm soát để:

1. **Không còn tạo** verifier mới theo thuật toán/format legacy ở bất kỳ luồng ghi nào.
2. **Không còn chấp nhận xác minh đăng nhập** bằng định dạng legacy sau mốc đóng, trừ một cơ chế chuyển tiếp đã được phê duyệt rõ ràng.
3. Xử lý những tài khoản **chưa được di trú**, đặc biệt là tài khoản lâu không đăng nhập, bằng recovery/reset hoặc kế hoạch khác được phê duyệt.
4. **Loại bỏ code path, dependency và cấu hình hỗ trợ legacy** theo một rollout có bằng chứng.
5. Kiểm soát vật liệu legacy còn trong **password history, backup, bản sao, snapshot, hệ thống phân tích và log**, không tuyên bố đã xóa sạch nếu chưa thực sự được chứng minh.

> **Tách hai quyết định:** “Không tạo hash cũ nữa” có thể thực hiện **trước** “không verify hash cũ nữa”. Và “không còn verify hash cũ trong login” **không đồng nghĩa** mọi dấu vết verifier cũ đã biến mất khỏi lưu trữ hoặc bản sao lưu.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **định dạng verifier**, **thuật toán KDF**, **version**, **work factor**, **chính sách chấp nhận** và **dữ liệu legacy còn tồn**.
- Thiết kế giai đoạn **dual-reader/single-writer**: đọc bản cũ có kiểm soát nhưng chỉ ghi định dạng đích.
- Định nghĩa tiêu chí sẵn sàng đóng legacy dựa trên **số lượng bản ghi, mức độ sử dụng, kế hoạch recovery và bằng chứng triển khai**.
- Xử lý tài khoản không đăng nhập lâu mà **không biết mật khẩu rõ**, không được “nâng cost” bằng cách sửa hoặc băm lại verifier cũ.
- Xây **gate verify theo chính sách server-side**: quyết định `VERIFY_CURRENT/VERIFY_LEGACY/RESET_REQUIRED/INVALID_VERIFIER` trước khi chạy KDF, sau đó tách kết quả `MATCH/MISMATCH/ERROR`.
- Thực hiện rehash có **version/CAS**, tránh khôi phục mật khẩu cũ do race với đổi/reset mật khẩu.
- Lập kế hoạch rollback, giám sát, retention và ứng phó sau mốc đóng mà **không tự động downgrade bảo mật**.
- Thiết kế checklist, bài kiểm thử và bài tập kiểm chứng giai đoạn đóng.

## 2. “Format” và “algorithm” không phải là một

**Algorithm** xác định phép tính để tạo/verify mật khẩu: Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC-SHA-256. **Format** xác định cách một verifier được mã hóa và lưu trữ: prefix, version, salt, cost, digest, cách encode và đôi khi metadata key/pepper.

Ví dụ:

| Bản ghi | Thuật toán | Dữ liệu để verify | Điều cần chú ý khi đóng |
| --- | --- | --- | --- |
| `$argon2id$v=19$m=...,t=...,p=...$...` | Argon2id | PHC chứa version, `m/t/p`, salt và digest | Format/param được phép phải có giới hạn tài nguyên |
| `$2b$12$...` | bcrypt | Cost và salt nhúng trong chuỗi | Các prefix và hành vi legacy với **72 byte** đầu vào |
| `pbkdf2_sha256$iterations$salt$key` | PBKDF2-HMAC-SHA-256 | PRF, iterations, salt và derived key | Chuỗi minh họa riêng, không phải một format chung cho mọi thư viện |
| `scrypt$N$r$p$salt$key` | scrypt | `N/r/p`, salt, key và encoding | Có thể nhiều phiên bản record khác nhau cùng thuật toán |
| `sha1_hex_without_salt` | SHA-1 trực tiếp | Fast digest | **Không phù hợp** để lưu password verifier mới |

Các chuỗi ở bảng là **ví dụ cấu trúc**, không phải tất cả đều là verifier parse được nguyên văn. Một ứng dụng có thể có **hai định dạng legacy khác nhau dùng cùng PBKDF2**, ví dụ một định dạng dùng salt hex, một dùng Base64, hoặc một định dạng lưu iterations ở cột tách biệt. Khi “đóng định dạng cũ”, phải biết chính xác **format ID/version** chứ không chỉ nhóm thuật toán.

### 2.1. Những khác biệt thường bị bỏ sót

- **Nâng cost trong cùng thuật toán:** PBKDF2 100.000 iterations → 600.000 iterations hoặc Argon2id thay `m/t/p`. Đây là **migration chính sách tham số**, có thể vẫn cùng format.
- **Thay thuật toán:** bcrypt → Argon2id. Đây là **migration thuật toán** và thường đổi format.
- **Đổi cách mã hóa/verifier wrapper:** PBKDF2 salt hex → PBKDF2 salt Base64; thêm version field; di trú từ chuỗi tùy biến sang PHC. Thuật toán có thể không đổi nhưng parser cũ vẫn cần đóng.
- **Đổi pepper/key version:** có thể ảnh hưởng khả năng verify dù thuật toán và encoded string không đổi; cần kế hoạch key rotation riêng.
- **Đổi xử lý mật khẩu đầu vào:** UTF-8, Unicode normalization, legacy bcrypt 72-byte hoặc pre-hash. Nếu migration không giữ đúng hợp đồng cũ khi verify, người dùng có thể không đăng nhập được dù nhập đúng mật khẩu.

**Đóng định dạng** là **một quyết định chấp nhận và vòng đời lưu trữ**, không phải phép biến đổi byte trực tiếp giữa hai chuỗi hash.

## 3. Vì sao không thể chuyển hàng loạt hash cũ thành hash mới?

Một verifier như `bcrypt(password, salt, cost)` hoặc `PBKDF2(password, salt, iterations)` là **kết quả một chiều**. Từ đó hệ thống **không có mật khẩu rõ** để tạo `Argon2id(password, fresh_salt, new_cost)`.

Không được viết:

```text
new_hash = Argon2id(old_bcrypt_hash)
new_hash = Argon2id(old_pbkdf2_digest)
new_hash = edit(old_phc_string, "m=65536,t=3,p=1")
```

Các cách trên **không tạo một Argon2id verifier của mật khẩu gốc**. Chúng tạo verifier của *chuỗi hash cũ* hoặc làm hỏng metadata. Nếu muốn làm một thiết kế hash nhiều lớp đặc thù, cần ghi rõ protocol và threat model riêng; **không coi nó là di trú chuẩn từ bcrypt/PBKDF2 sang Argon2id**.

### 3.1. Ba cách có thể đưa tài khoản về chuẩn mới

1. **Rehash-on-login:** người dùng cung cấp mật khẩu đúng; verifier legacy được thư viện cũ xác minh với salt/cost đã lưu; ứng dụng tạo verifier **mới từ mật khẩu rõ vừa xác minh** và ghi có điều kiện.
2. **Đổi/reset mật khẩu:** sau khi chứng minh quyền đổi/reset theo quy trình an toàn, người dùng chọn mật khẩu mới; ứng dụng tạo verifier mới bằng thuật toán hiện hành và salt mới, đồng thời xử lý reset token/session đúng transaction.
3. **Chuyển cơ chế xác thực:** tài khoản có thể dùng passkey/SSO hoặc phương thức đã được tổ chức chấp nhận. Khi bỏ password login cho tài khoản đó, có thể đóng verifier legacy theo mô hình **disable password credential**, không giả vờ đã rehash mật khẩu không có trong bộ nhớ.

Nếu tài khoản **không hoạt động nhiều năm**, không có cách an toàn phổ quát để tự rehash từ verifier lưu trữ. Hệ thống phải giữ legacy verifier tới thời hạn chuyển tiếp hoặc **đưa tài khoản vào quy trình khôi phục được phê duyệt** trước khi cho dùng password login tiếp.

### 3.2. Password history cũng có bản cũ

Một tài khoản có thể đã có **current verifier Argon2id** nhưng `password_history` vẫn chứa bcrypt/PBKDF2 legacy. Tắt mã xác minh legacy trong **login** khác với việc bỏ logic **kiểm tra password reuse** với verifier lịch sử. Cần quyết định riêng:

- Giữ một adapter legacy có quyền dùng **chỉ cho password-history check** trong thời gian retention;
- Kết thúc retention của history cũ theo chính sách và chấp nhận giới hạn kiểm tra reuse;
- Hoặc thiết kế recovery/migration khác được phê duyệt.

Không được để lỗi `unsupported history verifier` biến thành “mật khẩu mới không trùng lịch sử”, vì như vậy có thể làm sai chính sách reuse. Ngược lại, giữ mã cũ vô hạn chỉ để đọc các verifier lịch sử quá hạn cũng làm tăng bề mặt legacy.

## 4. Tách hai điểm đóng: không ghi mới và không xác minh nữa

Một mẫu migration an toàn là **dual-reader/single-writer** trong giai đoạn chuyển tiếp:

```text
Giai đoạn chuyển tiếp
---------------------
READ / VERIFY:
    Argon2id hiện hành  -> được phép
    bcrypt/PBKDF2 cũ    -> được phép theo legacy allowlist và cost bounds
    format không biết   -> lỗi có kiểm soát

WRITE / HASH mới:
    Chỉ Argon2id theo chính sách hiện hành, salt mới
```

Ở mốc đóng:

```text
Giai đoạn đóng
-------------
READ / VERIFY:
    Argon2id hiện hành  -> được phép
    bcrypt/PBKDF2 cũ    -> KHÔNG được dùng để login; recovery/reset
    format không biết   -> lỗi có kiểm soát

WRITE / HASH mới:
    Chỉ Argon2id theo chính sách hiện hành, salt mới
```

**Chú ý:** tên Argon2id ở đây là ví dụ đích phổ biến; nếu hệ thống có yêu cầu tuân thủ hoặc hạ tầng khác, thuật toán đích có thể là **scrypt hoặc PBKDF2 được phê duyệt**, với salt/cost tương ứng. Cơ chế đóng format cũ **không phụ thuộc duy nhất vào Argon2id**.

### 4.1. Không được phụ thuộc vào cờ do client cung cấp

Client không được gửi `allow_legacy=true`, `algorithm=sha1`, `skip_migration=true` hoặc một prefix “đặc biệt” để mở bộ xác minh cũ. Quyết định chấp nhận được lấy từ:

- **Verifier/format ID** đang lưu ở storage do server quản lý;
- **Chính sách rollout phiên bản** tại auth service;
- **Trạng thái credential** của tài khoản và deadline di trú;
- **Quy trình recovery đã chứng minh quyền**.

Cả hiện tượng “user tự thêm prefix vào password để ép legacy mode” lẫn “HTTP request chỉ định thuật toán verify” đều phải bị chặn.

## 5. Inventory: chỉ đóng khi biết còn gì đang được sử dụng

Việc đầu tiên không phải xóa code bcrypt hay parser PBKDF2, mà là **đo số lượng verifier còn phụ thuộc vào mỗi format**.

| Loại dữ liệu | Câu hỏi cần trả lời | Cách thu an toàn |
| --- | --- | --- |
| **Current password verifier** | Bao nhiêu tài khoản còn format cũ? Bao nhiêu tài khoản đang active? | Aggregate theo format ID/version từ DB đã phân quyền |
| **Password history** | Bao nhiêu bản cũ cần verify để chống reuse? Thời hạn giữ? | Aggregate theo format + retention policy |
| **Reset/password change** | Có luồng nào còn **ghi** verifier cũ không? | Telemetry nội bộ `hash_created_format` và test tích hợp |
| **Import/onboarding** | Worker batch, admin tool hoặc hệ thống cũ còn tạo hash legacy không? | Kiểm thử tất cả đường ghi và code version đang chạy |
| **Backup/replica/snapshot** | Có những bản sao nào chứa verifier legacy? | Inventory metadata backup và retention; không quét raw secrets ra báo cáo |
| **Dịch vụ phụ thuộc** | Có service hoặc cron job vẫn gọi verifier cũ? | Dependency inventory, tracing event cho format family |
| **Tài khoản không hoạt động** | Ai chưa có cơ hội rehash-on-login? | Age bucket, số lượng và kênh recovery đã kiểm chứng |
| **Pepper/key version** | Format cũ phụ thuộc khóa nào? Có thể gỡ key khi nào? | Metadata version và runbook KMS, không xuất key material |

### 5.1. SQL đếm theo format — chỉ dùng cho môi trường được cấp phép

Schema minh họa giả định có cột `verifier_format` được cập nhật nhất quán:

```sql
-- Mẫu aggregate; thay bảng/cột theo schema thật.
SELECT verifier_format, COUNT(*) AS accounts
FROM users
WHERE password_login_enabled = TRUE
GROUP BY verifier_format
ORDER BY verifier_format;

-- Phân loại không hoạt động; timestamp và định nghĩa active
-- phải được phê duyệt, không xuất account ID trong báo cáo.
SELECT verifier_format,
       CASE
           WHEN last_successful_password_login_at IS NULL THEN 'never'
           WHEN last_successful_password_login_at < :cutoff THEN 'dormant'
           ELSE 'recent'
       END AS activity_bucket,
       COUNT(*) AS accounts
FROM users
WHERE password_login_enabled = TRUE
GROUP BY verifier_format,
         CASE
             WHEN last_successful_password_login_at IS NULL THEN 'never'
             WHEN last_successful_password_login_at < :cutoff THEN 'dormant'
             ELSE 'recent'
         END;
```

Đây là **truy vấn ví dụ**, không có mục đích chạy lên production trực tiếp. `last_successful_password_login_at` khác `last_login_at` nếu hệ thống có SSO/passkeys; tài khoản lâu không đăng nhập bằng mật khẩu **không nhất thiết là inactive**. Ngoài ra, record `password_login_enabled=false` có thể vẫn chứa verifier legacy tồn tại trong DB/backup nhưng không còn được dùng cho login: cần **đếm riêng bề mặt lưu trữ**.

### 5.2. Không chỉ nhìn vào traffic gần đây

Nếu 30 ngày không có một request verify bcrypt thành công, điều đó **không chứng minh** không còn tài khoản bcrypt. Có thể:

- Người dùng ít đăng nhập hoặc đang nghỉ dài hạn;
- Một account có password login bị vô hiệu hóa tạm;
- Worker batch chưa chạy hoặc một vùng triển khai chưa nhận phiên bản mới;
- Login theo SSO/passkey che khuất credential mật khẩu cũ;
- Mã code legacy vẫn có trong bản image dự phòng hoặc hệ thống DR.

Để đóng, cần kết hợp **inventory dữ liệu, lượng sử dụng, khả năng recovery, trạng thái deployment và tiêu chí rủi ro**. **Không dùng mỗi log không có sự kiện** làm bằng chứng duy nhất.

## 6. Định nghĩa trạng thái migration rõ ràng

Một state machine giúp tránh việc các nhóm vận hành hiểu khác nhau về “đã migrate”.

| Trạng thái | Ghi mới | Verify login legacy | Dữ liệu legacy còn | Mục tiêu |
| --- | --- | --- | --- | --- |
| `LEGACY_ACTIVE` | Có thể còn cũ | Có | Có | Chỉ dùng khi chưa bắt đầu; cần chấm dứt sớm |
| `NEW_WRITES_ONLY` | **Chỉ định dạng mới** | Có theo allowlist | Có | Đóng mọi đường ghi legacy |
| `DRAINING_LEGACY` | Chỉ định dạng mới | Có, tạm thời, có deadline | Giảm dần | Rehash-on-login, đổi/reset, xử lý dormant |
| `CUTOFF_ENFORCED` | Chỉ định dạng mới | **Không cho login legacy** | Có thể còn | Redirect về verified recovery/reset |
| `FORMAT_CLOSED` | Chỉ định dạng mới | Không; code/flag cũ được gỡ | Có thể còn trong backup/history | Đóng code path + giám sát |
| `RETENTION_COMPLETE` | Chỉ định dạng mới | Không | Đã xử lý dữ liệu theo retention | Xác nhận phạm vi xóa/backup, không suy đoán |

**CUTOFF_ENFORCED khác FORMAT_CLOSED.** Có thể dừng việc chấp nhận legacy ở policy gate nhưng vẫn cần một phiên bản code có parser/telemetry để phân loại và hướng người dùng tới recovery. Khi không còn phụ thuộc hợp lệ, mới gỡ hoàn toàn thư viện/adapter cũ. **FORMAT_CLOSED cũng khác RETENTION_COMPLETE** vì backup không nhất thiết đã hết hạn.

### 6.1. Sơ đồ vòng đời

```mermaid
flowchart TD
    A["Kiểm kê format/cost/usage và đặt target"] --> B["Đóng tất cả đường GHI legacy"]
    B --> C["Dual-reader / single-writer"]
    C --> D["Rehash-on-login sau MATCH; CAS"]
    D --> E["Đổi/reset có quyền; xử lý dormant accounts"]
    E --> F{"Đạt tiêu chí cutoff?"}
    F -- "Chưa" --> G["Đo lại coverage, sửa writer/reader, recovery"]
    G --> E
    F -- "Có" --> H["CUTOFF: legacy password login bị từ chối"]
    H --> I["Canary, metrics, kiểm thử recovery/DR"]
    I --> J{"Bất thường?"}
    J -- "Có" --> K["Dừng rollout/khôi phục service an toàn, không downgrade âm thầm"]
    K --> I
    J -- "Không" --> L["Gỡ legacy adapter, dependency, key theo điều kiện"]
    L --> M["Xử lý history, backups và retention"]
```

### 6.2. “Đã đóng” phải được mô tả bằng bằng chứng

Một tuyên bố kiểm soát được:

> “Từ phiên bản triển khai X, tất cả password verifier mới là Argon2id policy P. Kể từ cutoff C, login không chạy bcrypt/PBKDF2 legacy; tài khoản chưa chuyển được yêu cầu xác minh recovery. Legacy code và những khóa chỉ phục vụ login cũ đã được gỡ ở release Y. Verifier cũ trong backup còn giữ đến thời hạn retention R.”

Câu này tốt hơn “đã xóa hết bcrypt” khi thực tế chỉ tắt một flag ở một service hoặc vẫn còn bản sao dữ liệu ở backup.

## 7. Chốt định dạng đích và chính sách chấp nhận

Định dạng mới cần đủ thông tin để **verify chính xác khi policy thay đổi lần nữa**:

- **Thuật toán/variant và version**, ví dụ Argon2id version 19.
- **Salt độc lập**, đủ ngẫu nhiên, duy trì trong encoded verifier.
- **Tham số cost**: Argon2id `m/t/p`, bcrypt cost, scrypt `N/r/p`, PBKDF2 PRF/iterations.
- **Digest/derived key** và encoding được thư viện hỗ trợ.
- **Policy version** hoặc metadata migration cần thiết nếu hệ thống có nhiều giai đoạn.
- **Pepper/key version** nếu scheme dùng secret bên ngoài; không lưu key material cùng verifier.

Không hard-code số cost từ tài liệu như cấu hình bảo đảm an toàn cho mọi hạ tầng. Ví dụ Argon2id với `m=65536 KiB, t=3, p=1` là cấu hình minh họa cho phép hiểu bản ghi; lựa chọn production cần theo khuyến cáo được duyệt, benchmark **p95/p99 và RAM/concurrency**, đặc biệt với login volume cao.

### 7.1. Khi policy mới thay đổi trong quá trình đóng

Nếu tổ chức đã chuyển bcrypt → Argon2id nhưng lại tăng `m/t/p` trước cutoff, cần phân biệt:

- **Định dạng đã mới** nhưng **cost chưa đạt**: có thể tiếp tục `check_needs_rehash` trong cùng Argon2id.
- **Định dạng cũ**: còn phụ thuộc verifier legacy.
- **Verifier lỗi/không parse được**: không tự xem như “cũ” rồi chạy fallback yếu.

Quá nhiều thay đổi đồng thời làm khó debug. Nên có **policy version rõ ràng**, rollout/metrics theo từng thay đổi và phương án khôi phục. Không dùng cost của **policy mới** để verify verifier cũ; thư viện cần đọc **cost đã lưu**.

## 8. Dual-reader/single-writer an toàn ở giai đoạn draining

**Bất biến 1:** tất cả luồng ghi credential — đăng ký, đổi/reset, admin-recovery, batch/import, flow từ hệ thống cũ — phải sinh **format hiện hành**, không còn writer legacy.

**Bất biến 2:** khi còn verify legacy trong thời gian chuyển tiếp, chỉ cho phép **algorithm và format ID thuộc allowlist**, kèm kiểm tra cost/length/encoding. Không cho client chọn thuật toán.

**Bất biến 3:** **rehash-on-login** chỉ chạy sau khi `verify` với verifier cũ thực sự khớp. Không được sinh salt mới rồi so hai encoded hash và không được băm lại bản hash cũ.

**Bất biến 4:** khi phiên bản credential đã đổi, rehash nền **không được ghi đè** mật khẩu mới với verifier từ mật khẩu cũ.

**Bất biến 5:** `verify` khớp mới là **một yếu tố**; MFA/step-up, account policy và session issuance vẫn cần hoàn tất. Rehash không phải bằng chứng login thành công.

### 8.1. Luồng request minh họa

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Auth service
    participant DB as Credential store
    U->>S: Password candidate qua HTTPS
    Note over S: Early throttling + KDF concurrency gate
    S->>DB: Lấy verifier + credential_version
    DB-->>S: Snapshot có format ID
    alt Format hiện hành
        Note over S: Verify Argon2id với cost/salt đã lưu
    else Format legacy còn trong allowlist chuyển tiếp
        Note over S: Verify legacy đúng scheme với cost bounds
        opt Candidate MATCH
            Note over S: Hash mới từ candidate + salt mới
            S->>DB: CAS theo credential_version/snapshot
            DB-->>S: Updated hoặc conflict
        end
    else Format đã đóng / không hỗ trợ
        Note over S: Không verify legacy password; recovery theo policy
    end
    Note over S: MFA/policy và session; không báo success sớm
    S-->>U: Kết quả công khai an toàn
```

### 8.2. Những trường hợp verifier legacy đặc biệt

| Legacy format | Vấn đề di trú | Cách xử lý khi còn trong thời gian cho phép |
| --- | --- | --- |
| **bcrypt** `$2a$/$2b$` | Cost và phiên bản; một số thư viện cũ chỉ dùng 72 byte | Dùng `checkpw` theo contract phiên bản cũ; không truncate tùy tiện |
| **PBKDF2** | PRF, iterations, salt/dklen và encoding khác nhau | Dẫn xuất đúng tham số record, dùng phép so digest an toàn |
| **scrypt** | `N/r/p`, memory, format record riêng | Validate bounds trước KDF; dùng đúng tham số cũ |
| **Fast SHA-1/MD5 trực tiếp** | Dò đoán offline rất nhanh, có thể thiếu salt | Chỉ hỗ trợ chuyển tiếp ngắn nếu được phê duyệt, ưu tiên reset và đóng sớm |
| **Argon2id cost thấp** | Thuật toán đúng nhưng cost policy cũ | `verify` theo stored params, rehash sau match |
| **Pepper phiên bản cũ** | Cần key cũ đúng scheme | KMS/version kiểm soát, không bỏ pepper khi lỗi |

Trong các tình huống legacy rất yếu, việc tiếp tục hỗ trợ verify có thể là **nguy cơ được chấp nhận tạm thời**; có hệ thống nên yêu cầu reset ngay thay vì kéo dài giai đoạn draining. Tiêu chí này cần quyết định theo **mức độ rủi ro và nghĩa vụ an toàn**, không vì mục tiêu tỉ lệ migration đẹp.

## 9. Mã Python minh họa: cổng chấp nhận định dạng theo trạng thái

Ví dụ dưới đây **không thực hiện password KDF**, mà xây một **policy gate** trước khi gọi thư viện `verify`. Nó giúp phân biệt `format` hiện hành, legacy chỉ được phép ở giai đoạn chuyển tiếp, format đã đóng và metadata lỗi. Trong hệ thống thật phải có parser tin cậy cho encoded verifier, kiểm tra resource bounds và quản lý quyền đọc DB.

```python
from dataclasses import dataclass
from enum import Enum


class MigrationMode(str, Enum):
    TRANSITION = "transition"
    CUTOFF = "cutoff"


class GateDecision(str, Enum):
    VERIFY_CURRENT = "verify_current"
    VERIFY_LEGACY = "verify_legacy"
    RESET_REQUIRED = "reset_required"
    INVALID_VERIFIER = "invalid_verifier"


@dataclass(frozen=True)
class VerifierRecord:
    # Các trường lấy từ DB do server quản lý, KHÔNG lấy từ client.
    format_id: str
    encoded_verifier: str
    credential_version: int


CURRENT_FORMAT = "argon2id-phc-v19"
LEGACY_FORMATS = frozenset({
    "bcrypt-2b-legacy",
    "pbkdf2-sha256-v1",
    "scrypt-v1",
})


def decide_verifier_gate(
    record: VerifierRecord, mode: MigrationMode
) -> GateDecision:
    if not isinstance(record, VerifierRecord):
        return GateDecision.INVALID_VERIFIER
    if (not isinstance(record.format_id, str)
            or not isinstance(record.encoded_verifier, str)
            or not isinstance(record.credential_version, int)
            or isinstance(record.credential_version, bool)
            or record.credential_version < 1):
        return GateDecision.INVALID_VERIFIER
    if len(record.encoded_verifier) > 512:
        return GateDecision.INVALID_VERIFIER
    if not isinstance(mode, MigrationMode):
        return GateDecision.INVALID_VERIFIER

    if record.format_id == CURRENT_FORMAT:
        # Chưa verify ở đây: chỉ quyết định có thể dùng current adapter.
        if not record.encoded_verifier.startswith("$argon2id$v=19$"):
            return GateDecision.INVALID_VERIFIER
        return GateDecision.VERIFY_CURRENT

    if record.format_id in LEGACY_FORMATS:
        if mode == MigrationMode.TRANSITION:
            return GateDecision.VERIFY_LEGACY
        return GateDecision.RESET_REQUIRED

    return GateDecision.INVALID_VERIFIER
```

**Điều quan trọng về ranh giới của code:**

1. `VERIFY_CURRENT` chỉ có nghĩa là **được phép gọi** Argon2id verifier; chưa có bất kỳ kết luận mật khẩu khớp.
2. `VERIFY_LEGACY` chỉ có trong `TRANSITION`; production cần giới hạn ai được gọi, thời hạn policy, strict parser và cost bounds.
3. `RESET_REQUIRED` **không phải mismatch**: tài khoản cần một recovery flow đã xác minh, không bị mở lại verifier cũ.
4. `INVALID_VERIFIER` không được tự động cho đăng nhập hoặc cho bypass; cần điều tra/đường hỗ trợ theo quyền.
5. `startswith` và giới hạn độ dài trong ví dụ **không đủ thay parser KDF**: chưa xác minh Base64, salt, digest, `m/t/p`, bcrypt cost, PBKDF2 iterations hoặc scheme pepper.
6. Các string `format_id` là **metadata minh họa**; hệ thống thật cần ghi định dạng chính xác, kể cả legacy pre-hash và Unicode normalization nếu có.

### 9.1. Unit test chỉ đánh giá policy, không dùng mật khẩu thật

```python
current = VerifierRecord(
    format_id="argon2id-phc-v19",
    encoded_verifier="$argon2id$v=19$EXAMPLE_PLACEHOLDER_NOT_A_HASH",
    credential_version=10,
)
legacy = VerifierRecord(
    format_id="bcrypt-2b-legacy",
    encoded_verifier="$2b$EXAMPLE_PLACEHOLDER_NOT_A_HASH",
    credential_version=3,
)
unknown = VerifierRecord(
    format_id="unrecognized-fast-digest",
    encoded_verifier="EXAMPLE_NOT_A_VERIFIER",
    credential_version=2,
)

assert decide_verifier_gate(
    current, MigrationMode.TRANSITION
) == GateDecision.VERIFY_CURRENT
assert decide_verifier_gate(
    current, MigrationMode.CUTOFF
) == GateDecision.VERIFY_CURRENT
assert decide_verifier_gate(
    legacy, MigrationMode.TRANSITION
) == GateDecision.VERIFY_LEGACY
assert decide_verifier_gate(
    legacy, MigrationMode.CUTOFF
) == GateDecision.RESET_REQUIRED
assert decide_verifier_gate(
    unknown, MigrationMode.TRANSITION
) == GateDecision.INVALID_VERIFIER
```

Chuỗi `EXAMPLE_PLACEHOLDER_NOT_A_HASH` cố tình **không hợp lệ**. Test trên chỉ kiểm tra logic policy gate, **không được dùng để chứng minh việc verify KDF hoặc parser đã an toàn**. Kiểm thử Argon2id/bcrypt/PBKDF2/scrypt thực phải dùng những **verifier giả được sinh bởi thư viện thật** và mẫu legacy được tổ chức phê duyệt.

### 9.2. Mã giả ghép gate, verifier và recovery

```text
PSEUDOCODE — không phải endpoint hoàn chỉnh:

flow  = load_authorized_login_flow(request)
check_early_rate_limit_and_kdf_capacity(flow)
record = credential_store.load_by_identifier(request.identifier)

if record is None:
    verify_controlled_dummy_kdf_under_limits(request.password)
    return generic_login_failure()

decision = decide_verifier_gate(record, server_migration_mode)

if decision == VERIFY_CURRENT:
    outcome = verify_argon2id_with_limits(
        record.encoded_verifier, request.password
    )
elif decision == VERIFY_LEGACY:
    outcome = verify_exact_legacy_scheme_with_limits(
        record.format_id, record.encoded_verifier, request.password
    )
elif decision == RESET_REQUIRED:
    # Không verify legacy, không tiết lộ account/format với
    # những chủ thể chưa được xác minh.
    register_recovery_requirement_for_authorized_flow(flow)
    return generic_login_failure_with_safe_recovery_options()
else:
    audit_safe_error("invalid_verifier")
    return generic_login_failure_or_controlled_error()

if outcome == MISMATCH:
    return generic_login_failure()
if outcome == ERROR:
    return safe_failure_and_internal_alert()

assert outcome == MATCH

if decision == VERIFY_LEGACY:
    replacement = hash_password_with_current_policy(request.password)
    changed = credential_store.compare_and_swap(
        user_id=record.user_id,
        expected_version=record.credential_version,
        replacement=replacement,
    )
    if not changed:
        # Có thể đã đổi/reset mật khẩu đồng thời.
        return revalidate_current_credential_state_safely()

continue_with_mfa_account_policy_and_session_commit()
```

**Đừng trả cho người lạ thông báo “tài khoản này vẫn dùng bcrypt”.** Việc phân loại format/recovery là dữ liệu nội bộ; công khai loại KDF hoặc sự tồn tại của tài khoản có thể dẫn tới **account enumeration** và leak thông tin security posture. Người dùng hợp lệ có thể được hướng dẫn reset qua kênh đã chứng minh quyền mà không tiết lộ dữ liệu không được phép.

## 10. Rehash-on-login phải có giao dịch và chính sách xung đột

Giả sử:

1. A đăng nhập với mật khẩu legacy và đã verify thành công.
2. A tạo hash mới theo Argon2id nhưng chưa ghi DB.
3. B reset mật khẩu theo token hợp lệ, ghi current verifier mới.
4. A cố ghi lại verifier từ mật khẩu **cũ**.

Nếu A dùng `UPDATE users SET password_hash = :replacement` không có điều kiện, hệ thống có thể **làm sống lại mật khẩu cũ** sau khi B đã reset.

### 10.1. Dùng credential_version/CAS

```sql
-- Pseudocode SQL minh họa; việc tạo hash đã ở application layer.
UPDATE users
SET password_hash = :new_argon2id_verifier,
    verifier_format = 'argon2id-phc-v19',
    credential_version = credential_version + 1
WHERE id = :account_id
  AND credential_version = :observed_credential_version
  AND verifier_format = :observed_format;

-- Chỉ 1 row updated => migration CAS thành công.
-- 0 row updated => có xung đột hoặc thay đổi credential;
-- không ghi đè, tải lại và áp dụng quyết định session theo policy.
```

Để bảo đảm tính nhất quán, cập nhật **format ID và verifier trong cùng transaction**. Nếu bảng password history, reset token hoặc audit/outbox nằm trong transaction khác, cần thiết kế **atomicity/reconciliation** tương ứng.

### 10.2. Rehash nên xảy ra vào thời điểm nào?

Có thể rehash **ngay sau verify thành công** hoặc gắn vào flow login phù hợp, nhưng phải quản lý:

- Chi phí **hai lần KDF** (verify cũ + hash mới), memory peak, timeout và lượng request đồng thời.
- Không làm lệch logic MFA/step-up: **password matched không phải session issued**.
- Không rehash liên tục nếu CAS fail; có thể giới hạn retry hoặc xử lý theo job/session policy.
- Không đưa **mật khẩu rõ** vào queue/bus để “rehash bất đồng bộ lúc rảnh” vì sẽ tạo nơi lưu secret mới.
- Không thay verifier cũ nếu kết quả verify **MISMATCH/ERROR** hoặc quyền truy cập đã bị thu hồi.
- Nếu trạng thái credential thay đổi khi flow đang chạy, **revalidate** trước khi cấp session.

Nếu muốn tận dụng deferred processing, chỉ truyền **metadata không chứa plaintext**; thực tế rehash từ password rõ phải hoàn tất khi giá trị đang được giữ hợp lệ trong một phạm vi tin cậy.

## 11. Tài khoản chưa đăng nhập: kế hoạch recovery thay vì ép rehash giả

**Dormant accounts** là nguyên nhân chính khiến tỉ lệ migration không tự đạt 100% bằng rehash-on-login.

| Nhóm | Rủi ro | Hướng xử lý có thể phê duyệt |
| --- | --- | --- |
| Tài khoản ít đăng nhập nhưng có email recovery đã xác minh | Legacy hash nằm lâu | Gửi thông báo hướng dẫn an toàn, yêu cầu reset khi quay lại |
| Tài khoản mất quyền truy cập email/số điện thoại | Có thể bị khóa ngoài sau cutoff | Quy trình account recovery có assurance phù hợp, không chỉ dựa thông tin công khai |
| Tài khoản có passkey/SSO | Password credential có thể không cần nữa | Có thể **tắt phương thức password login**, sau khi xác nhận không ảnh hưởng recovery |
| Tài khoản máy/service legacy | Có thể không dùng form tương tác | Di trú credential machine theo phương thức riêng (service identity/API keys), không gửi mật khẩu plaintext qua email |
| Tài khoản bị khóa/tạm ngưng | Chưa thể rehash-on-login | Giữ chính sách suspension, cho recovery chỉ khi đủ quyền |
| Tài khoản không có kênh recovery đáng tin | Mốc cutoff gây mất truy cập | Quyết định rủi ro/UX/pháp lý, có hỗ trợ đặc thù nếu phù hợp |

**Không gửi mật khẩu tạm thời bằng email dạng rõ** như cách di trú hàng loạt. Hãy dùng **reset token CSPRNG, TTL, single-use, HTTPS và chống enumeration**, sau đó cho người dùng đặt mật khẩu mới đã kiểm tra policy và lưu bằng KDF hiện hành.

### 11.1. Recovery không được thành đường tắt yếu

Việc đóng legacy không nên khiến tổ chức thay phương pháp an toàn bằng “xác minh qua ngày sinh/họ tên” hoặc một OTP không được bảo vệ. Cơ chế recovery có thể bị kẻ tấn công nhắm tới vì là **đường thay thế cho đăng nhập**.

- Kiểm soát số lần yêu cầu reset, tốc độ gửi mã/email và thử token;
- Chỉ dùng **kênh recovery đã được xác minh** và chính sách step-up khi cần;
- Không tiết lộ tài khoản tồn tại trong phản hồi công khai;
- Không consume reset token trước khi password mới đạt policy và transaction commit thành công;
- Thu hồi phiên cũ, phát thông báo sau commit và audit an toàn;
- Hỗ trợ trường hợp người dùng không còn kênh recovery bằng quy trình được đánh giá rủi ro, không bypass legacy verifier.

### 11.2. Tỷ lệ hoàn thành không phải chỉ tiêu duy nhất

Mức `legacy_count = 0` là một tín hiệu rất mạnh **nếu truy vấn bao phủ toàn bộ credential stores đang active và consistency đã được chứng minh**. Nhưng nếu cutoff dự kiến khi vẫn còn bản ghi cũ, phải có **quyết định được phê duyệt**: những account đó chuyển sang `RESET_REQUIRED`, được thông báo và có đường recovery hỗ trợ.

Không âm thầm xem `legacy_count > 0` thành “migration thất bại nên cho login cũ mãi mãi”. Và không báo “100% đã di trú” nếu thực chất chỉ **100% request gần đây** đã dùng format mới.

## 12. Checklist readiness trước mốc cutoff

### 12.1. Bằng chứng về dữ liệu và code

1. **Mọi writer** đã được xác nhận chỉ tạo verifier đích: registration, password change/reset, admin tools, import jobs, worker cũ và DR deployment.
2. **Inventory đầy đủ** current credential theo format/version/cost và tình trạng password login. Không dựa hoàn toàn vào chỉ số traffic.
3. **Những account còn legacy** có đường recovery rõ ràng, số lượng/nhóm rủi ro và phê duyệt.
4. **Password history** đã có quyết định riêng về legacy verify và retention.
5. **Algorithm allowlist** có thể tắt legacy mà không ảnh hưởng Argon2id/current hoặc MFA/session.
6. **Cost bounds** được kiểm tra trước KDF, không để verifier cũ với tham số vô lý gây DoS.
7. **Format parser** không nhầm unrecognized/malformed thành legacy được phép.
8. **Kế hoạch rollback** không mặc định bật lại thuật toán không an toàn.

### 12.2. Bằng chứng về vận hành

1. SLO đăng nhập, KDF p50/p95/p99, memory peak và tỉ lệ lỗi theo format đã được đo.
2. Telemetry phân biệt `legacy_verify_attempt`, `legacy_verify_success`, `rehash_cas_success`, `legacy_cutoff_denied`, `recovery_started/completed`.
3. Canary/feature rollout có khả năng **dừng triển khai** khi thấy lỗi tăng; không cần public toggles cho legacy.
4. Kênh hỗ trợ/khôi phục đủ năng lực xử lý nhóm người dùng không hoạt động.
5. Đã kiểm thử multi-region, replica lag, failover, deploy rollback và phiên bản app cũ.
6. Báo cáo tác động bảo mật và quyền riêng tư, retention backup, khóa pepper/KMS và phụ thuộc bên thứ ba.

### 12.3. Bảng quyết định go/no-go minh họa

| Câu hỏi | Go khi | No-go khi |
| --- | --- | --- |
| Còn writer legacy không? | **Không**, có bằng chứng ở mọi đường ghi | Có job hoặc phiên bản app còn ghi cũ |
| Còn current legacy không? | **Không** hoặc còn với recovery đã phê duyệt và được hỗ trợ | Không biết còn bao nhiêu hoặc không có đường recovery |
| Đã kiểm soát history chưa? | Có policy riêng và adapter/retention rõ ràng | Tắt login adapter làm history check lặng lẽ bỏ qua |
| Đã thử trên DR/region khác chưa? | Có test cho image/config đang chạy thực tế | Chỉ test ở một pod staging |
| Rollback có làm yếu auth không? | Có kế hoạch bảo đảm cutoff/fail-closed | Kế hoạch dựa trên bật lại SHA-1/MD5 vô thời hạn |
| Người dùng có bị lộ account status không? | Error/recovery response phù hợp chống enumeration | Response hiển thị algorithm/format hoặc account tồn tại |
| Có đủ observability không? | Có số đếm, latency, lỗi không chứa secret | Chỉ dựa vào log đầy đủ password/hash |

**Go/no-go phải là quyết định của chủ sở hữu rủi ro được phân quyền**, có bằng chứng và thời điểm cụ thể. Các bảng là khuôn tham khảo, không tự động phê duyệt cho production.

## 13. Runbook rollout: đóng theo pha, không tắt tất cả trong một lần

### Pha A — Chuẩn hóa và khóa đường ghi legacy

- Chốt scheme/format đích và policy version, chuẩn hóa thư viện được duyệt.
- Đưa mọi luồng tạo hash về **single writer**; kiểm thử cả luồng phụ như import, reset/admin recovery.
- Thêm metric format **trên thao tác ghi thành công**, không đo chỉ từ code branch được gọi.
- Gắn cảnh báo nếu phát hiện **new legacy writes**. Mọi phát sinh mới sau mốc khóa writer là regression.

### Pha B — Dẫn lưu tài khoản legacy

- Verify legacy **chỉ trong allowlist có kiểm soát**, với deadline và cost bounds.
- Sau MATCH tạo verifier hiện hành, salt mới, ghi CAS với `credential_version`.
- Cho reset/đổi mật khẩu sử dụng hoàn toàn scheme mới.
- Giữ MFA, rate limit, account enumeration protection, giới hạn KDF pool.
- Đo account coverage và phân loại dormant; không chỉ đo tổng số lần verify.

### Pha C — Đối thoại với nhóm chưa di trú

- Chuẩn bị kênh recovery chính thức; hướng dẫn người dùng **không gửi mật khẩu cho support**.
- Với một số loại tài khoản, cân nhắc passkey/SSO thay password login theo policy.
- Đảm bảo người dùng đã được thông tin về cutoff một cách an toàn, không tiết lộ account status qua API public.
- Đánh giá tải cao dự kiến của reset, email/OTP provider và hỗ trợ khi nhiều người quay lại cùng lúc.

### Pha D — Bật cutoff gate có kiểm soát

- Triển khai policy từ **server**, theo canary/nhóm có điều kiện được phê duyệt.
- Login bằng định dạng hiện hành vẫn hoạt động; legacy được chuyển về **recovery**, không được verify.
- Giám sát lỗi đăng nhập, `legacy_cutoff_denied`, recovery completion, support tickets và KDF resource.
- Nếu có incident, dừng rollout và xử lý theo kế hoạch; **không mở lại legacy bằng client flag**.

### Pha E — Gỡ legacy code và kiểm soát tồn dư

- Khi không còn dependency được phép, loại bỏ legacy adapter khỏi login, dependency và cấu hình chỉ phục vụ xác minh cũ.
- Tách quyết định gỡ **history verifier**, khóa pepper đời cũ và phương thức recovery theo nhu cầu/retention thực.
- Quét **đường ghi chưa đóng** bằng kiểm thử hồi quy; kiểm tra image/rollout/region/DR.
- Áp dụng quy trình dữ liệu/backup retention; đánh giá việc còn giữ legacy verifier nhưng **không còn active**.
- Bổ sung regression test để **không tái xuất legacy format** trong bản release sau.

### 13.1. Đừng cắt library quá sớm

Nếu chỉ **xóa thư viện bcrypt** khi database còn nhiều account bcrypt và chưa có recovery, ứng dụng có thể trả lỗi hàng loạt. Tốt hơn là trước hết **đóng chính sách chấp nhận**, đo tác động và bảo đảm recovery; khi vận hành ổn mới gỡ code phụ thuộc. **Gỡ thư viện** còn cần chú ý các tính năng khác như password-history check có thể đang dùng adapter bcrypt.

## 14. Rollback và feature flags: tránh sống lại đường yếu

Một kế hoạch triển khai tốt cần đường lui, nhưng **không phải rollback nào cũng hợp lệ về bảo mật**.

### 14.1. Những loại rollback khác nhau

| Hành động | Có thể chấp nhận khi | Rủi ro |
| --- | --- | --- |
| Rollback UI/recovery wizard bị lỗi | Không đổi chính sách server-side, chỉ sửa UX | Người dùng có thể cần hỗ trợ tạm thời |
| Rollback parser/current verifier adapter lỗi | Phiên bản quay lại vẫn **chặn legacy** và verify current đúng | Mất tương thích với format mới nếu code cũ quá cũ |
| Tạm dừng rollout cutoff thêm vùng | Chưa áp cutoff ở vùng đó, được phê duyệt và có kiểm soát | Kéo dài giai đoạn có legacy verify |
| **Bật lại MD5/SHA-1/bcrypt yếu** sau cutoff | Chỉ khi có đánh giá ngoại lệ nghiêm ngặt theo chính sách tổ chức, không mặc định | **Downgrade** và kéo dài bề mặt tấn công |
| Phục hồi snapshot DB cũ | Chỉ với kiểm soát version/credential, rollback và reconciliation được duyệt | Có thể **phục hồi hash cũ, reset token cũ hoặc quyền truy cập đã thu hồi** |

**Điều cấm:** Nếu user đã đổi/reset mật khẩu, khôi phục database snapshot rồi vô tình khiến **mật khẩu cũ lại hợp lệ** là vi phạm quan trọng. Phương án DR phải xét credential version, revoked tokens, session state và dữ liệu mới hơn snapshot.

### 14.2. Đóng bằng policy version bất biến theo mốc

Để tránh một admin vô tình bật `allow_legacy=true` trên production, có thể thiết kế:

- **Policy version** được kiểm soát, phê duyệt, triển khai theo IaC hoặc quy trình change management.
- Thời điểm cutoff ghi rõ trong tài liệu/runbook và hiện trong audit cấu hình.
- Rule không cho cấu hình lùi về trạng thái chấp nhận weak format nếu thiếu **quy trình ngoại lệ**.
- CI/QA kiểm thử format legacy bị từ chối sau mốc đóng, kể cả khi feature flag hoặc cấu hình lỗi.
- Bất kỳ ngoại lệ nào phải có scope, TTL, giám sát và kế hoạch loại bỏ; **không được client tự kích hoạt**.

Mục tiêu là giữ **rollback vận hành** nhưng tránh **rollback bảo mật** như một thói quen.

## 15. Backup, password history, dữ liệu phân tán và vòng đời lưu trữ

Sau khi tắt legacy login, những bản sao cũ có thể còn trong:

- Backup theo lịch hoặc snapshot bất biến;
- Database replica lâu chưa đồng bộ, CDC/event store hoặc môi trường DR;
- Export phục vụ support hoặc analytics;
- Password history theo retention;
- Cache/queue và log vô tình ghi encoded verifier;
- Artifact kiểm thử, dump hoặc bản copy thủ công.

**Không nên hứa “đã xóa hoàn toàn verifier cũ” nếu chưa có inventory những vị trí này**. Đồng thời, không nên dùng việc còn backup cũ làm lý do mở lại verifier legacy trong login.

### 15.1. Legacy verifier trong backup có nguy cơ gì?

Nếu backup bị lấy cắp, đối phương có thể tiến hành **dò đoán ngoại tuyến** ngay cả khi hệ thống production không còn dùng hash cũ. Một verifier SHA-1/MD5 trực tiếp hoặc PBKDF2/bcrypt cost thấp có thể bị thử nhanh hơn target Argon2id. Nếu mật khẩu cũ vẫn được dùng ở dịch vụ khác, nguy cơ **credential stuffing** còn tồn tại.

Giảm rủi ro bằng:

1. Quyền truy cập tối thiểu, mã hóa backup, audit download và retention phù hợp.
2. Xóa/expire bản sao theo lịch được phê duyệt; không can thiệp làm hỏng nghĩa vụ bảo tồn dữ liệu nếu có.
3. Không restore backup cũ thành production mà **bật lại format cũ** không kiểm soát.
4. Có quy trình khôi phục **password reset/credential-state reconciliation** sau restore nếu dữ liệu bị lùi thời điểm.
5. Xử lý incident tùy mức độ lộ vật liệu legacy; không coi “định dạng đã đóng” là hết nguy cơ dữ liệu cũ.

### 15.2. Password history và chính sách chống reuse

Với `HISTORY_LIMIT=N`, chính sách có thể yêu cầu so mật khẩu mới với current và N verifier đã dùng trước đó. Nếu history còn format cũ mà bạn gỡ adapter, **không được âm thầm bỏ bước verify**.

Các lựa chọn phải được quyết định rõ:

- Duy trì một **history-only legacy verifier** giới hạn theo retention, không thể gọi từ login và có resource bounds;
- Kết thúc giữ history legacy theo chính sách đã phê duyệt và xác nhận phạm vi bảo vệ reuse giảm đi;
- Thiết kế bước xác minh/recovery khác.

Cần kiểm thử rằng **login đã đóng** không thể gọi adapter history như một đường vòng để xác minh mật khẩu trực tuyến.

### 15.3. Bản sao “chỉ để rollback” có thể thành nợ bảo mật

Nếu cố giữ thư viện/secret/DB snapshot cũ vô thời hạn “để khi cần bật lại”, hệ thống vẫn duy trì bề mặt yếu và tăng chi phí rà soát bảo mật. Hãy đặt **ngày loại bỏ cụ thể**, người phụ trách và bằng chứng đã gỡ; nếu phải giữ lâu theo quy định, giảm quyền và cô lập bản sao.

## 16. Monitoring và audit sau mốc đóng

Một chương trình migration không kết thúc ở deploy cuối; cần **phát hiện đường cũ quay lại**.

| Metric/event gợi ý | Mục đích | Không ghi |
| --- | --- | --- |
| `credential.verifier_format.inventory` | Tổng current records theo format/version và activity bucket | Verifier raw, password, email trong label |
| `credential.hash_created` | Phát hiện bất kỳ **writer legacy** nào sau policy mới | Hash mới, salt, pepper |
| `auth.password.legacy_verify_attempt` | Đo phụ thuộc legacy khi còn transition | Mật khẩu/encoded hash |
| `auth.password.rehash_completed` | Đo số account đã chuyển sau MATCH | Candidate hoặc kết quả trung gian KDF |
| `auth.password.rehash_conflict` | Phát hiện CAS/race | Raw candidate, reset token |
| `auth.password.legacy_cutoff_denied` | Đo account bị chặn vì format đã đóng | Tiết lộ format/account ra client |
| `auth.recovery.started/completed` | Đánh giá UX/sẵn sàng sau cutoff | OTP/token và dữ liệu nhạy cảm |
| `deployment.legacy_adapter_present` | Theo dõi container image/runtime còn chứa code cũ | Config secret/credential |

**Metrics có labels là nơi dễ rò dữ liệu** nếu đưa `user_id`, `email`, `password`, verifier hoặc `pepper_version` nhạy cảm vào mọi series. Dùng nhóm format/policy và aggregate, kết hợp event audit có quyền đọc riêng khi cần điều tra.

### 16.1. Alert quan trọng

- **Legacy writer detected after cutoff of writes:** cần xử lý như regression nghiêm trọng.
- **Unexpected legacy verify after reader cutoff:** có thể code path/region/instance chưa được đóng.
- **Unknown verifier format tăng:** có thể migration parser lỗi hoặc storage bị ghi sai.
- **Password reset completion giảm/abandonment tăng:** nhóm dormant chưa có recovery khả dụng.
- **Rehash CAS conflict tăng:** có race hoặc thay đổi credential đồng thời bất thường.
- **KDF p99/RAM tăng:** verify + rehash trong draining làm vượt ngân sách resource.
- **DR deploy/recovery cho phép format cũ:** hệ thống backup/rollback đã làm sống lại legacy.

**Không tự coi mọi event legacy là tấn công.** Nó có thể bắt nguồn từ account không hoạt động, dữ liệu chưa được di trú hoặc một deployment cũ; cần điều tra đúng ngữ cảnh.

## 17. Kiểm thử hồi quy sau khi đóng định dạng

### 17.1. Ma trận kiểm thử chức năng

| Test | Khi còn TRANSITION | Sau CUTOFF |
| --- | --- | --- |
| Current Argon2id password đúng | Verify + MFA/policy | **Vẫn được** verify + MFA/policy |
| Current Argon2id password sai | Mismatch | Mismatch |
| Legacy bcrypt/PBKDF2 đúng | Có thể verify, rehash theo allowlist | **Không được verify để login**, điều hướng recovery an toàn |
| Legacy bcrypt/PBKDF2 sai | Mismatch theo policy | Không chạy legacy KDF; không lộ format |
| Unknown/malformed hash | Internal error và recovery | Internal error và recovery, không fallback |
| Account không tồn tại | Phản hồi chung, kiểm soát timing | Phản hồi chung, kiểm soát timing |
| Account có legacy, reset hợp lệ | Mật khẩu mới tạo target verifier | Mật khẩu mới tạo target verifier |
| Password đổi trong lúc rehash | CAS conflict, không ghi đè | Vẫn bảo vệ version/credential |
| MFA thất bại sau MATCH | Không cấp session | Không cấp session |
| Legacy writer từ job/import cũ | **Test phải chặn ngay** | Test phải chặn ngay |
| Password history legacy | Policy reuse rõ ràng | Không được bypass reuse âm thầm |
| Restore backup hoặc DR | Đúng format policy được phê duyệt | Không tái mở legacy verify |

### 17.2. Kiểm thử abuse và tài nguyên

- Chuỗi PHC có `m/t/p` cực lớn, PBKDF2 iterations vô lý, bcrypt cost không trong allowlist hoặc scrypt `N/r/p` quá cao: **không chạy KDF** trước khi giới hạn cost/format.
- Tài khoản không tồn tại và tài khoản còn legacy sau cutoff: thông báo công khai không cho đối phương khẳng định account tồn tại hay format đang dùng.
- Một client gửi `algorithm=md5`, `allow_legacy=true` hoặc header bất thường: **không thay đổi server policy**.
- Hàng trăm login đồng thời và rehash-on-login trong transition: rate limiting, queue/backpressure và memory/CPU không bị cạn.
- Reset token đã dùng, quá hạn hoặc bị phát lại: không tạo verifier mới và không ghi history sai.
- Account có legacy pepper/KMS outage: không bỏ pepper, không coi lỗi thành mismatch.
- Ngôn ngữ/Unicode khác nhau và bcrypt legacy với trên 72 byte: có test theo behavior đã lưu, không tự cắt/normalize.
- Multi-region/CDN/cache/config cũ: policy cutoff áp dụng đồng nhất và không có node nào chấp nhận hash legacy.

### 17.3. Kiểm thử “không có code path legacy”

Sau khi gỡ library/adapter, test nên xác nhận:

1. Build/artifact production không còn dependency hoặc đường gọi legacy **cho login**.
2. Các luồng password history (nếu còn adapter riêng) không gọi được qua login.
3. Tất cả image/region/DR đã triển khai chính sách phù hợp; phiên bản cũ không được quay lại vô tình.
4. Không có writer nào tạo legacy string, kể cả công cụ hỗ trợ/batch.
5. Policy gate chặn legacy record và hướng đến recovery; không crash hoặc trả raw format.
6. Các bản backup cũ có quy trình restore an toàn; không khiến mật khẩu đã đổi trở lại hợp lệ.

## 18. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| “Đã tạo Argon2id cho user mới, vậy đóng bcrypt ngay.” | Người dùng cũ chưa di trú có thể mất truy cập | Inventory, draining, recovery, cutoff có kiểm soát |
| “Chỉ nhìn 7 ngày không có login bcrypt.” | Tài khoản dormant vẫn còn hash cũ | Aggregate current records, history và backup |
| “Rehash hàng loạt bằng `Argon2id(bcrypt_hash)`.” | Không phải verifier của mật khẩu gốc | Rehash sau MATCH hoặc reset hợp lệ |
| “Tắt writer bằng frontend flag.” | API/worker khác vẫn có thể ghi cũ | Khóa **mọi server-side writer** và test |
| “Algorithm client gửi được dùng để chọn verifier.” | Có thể ép downgrade hoặc mở oracle | Dispatch từ trusted storage và allowlist |
| “Format lỗi thì thử SHA-1/MD5 cho chắc.” | Fallback làm sống lại đường yếu | Internal error/recovery, không thử thuật toán ngoài policy |
| “Tắt login legacy là đã xóa hash khỏi backup.” | Backup/history vẫn có vật liệu dò offline | Retention/inventory/restore controls riêng |
| “Gỡ bcrypt adapter thì reuse history vẫn tự hoạt động.” | Có thể bỏ qua kiểm tra với hash cũ | History-only plan hoặc retention được duyệt |
| “Mọi account chưa migrate đều phải reset bằng câu hỏi bảo mật.” | Recovery yếu mở đường chiếm tài khoản | Kênh xác minh và risk-based recovery phù hợp |
| “Rehash thành công thì phát session ngay.” | Bỏ MFA/account policy | Session chỉ sau mọi yếu tố và commit |
| “Rehash không cần version lock.” | Race có thể phục hồi mật khẩu cũ | CAS/recheck theo credential_version |
| “Cần rollback thì bật legacy verify mãi mãi.” | Tiếp tục bề mặt yếu vô hạn | Rollback vận hành, không downgrade mặc định |
| “Restore DB cũ không cần làm gì thêm.” | Password cũ/reset token cũ có thể sống lại | DR/credential-state reconciliation |
| “Count legacy=0 tức dữ liệu cũ biến mất.” | Các bản history, backup và copy còn | Tách active login khỏi retention |
| “Chỉ tăng Argon2id cost là xong migration.” | Vẫn có format/parser/legacy dependencies | Đánh giá reader, writer, dữ liệu, recovery và rollout |
| “Log verifier đầy đủ để rà soát migration.” | Tạo kho password hash dễ bị thử offline | Audit format/version/aggregate, không lưu raw hash |
| “Mọi thuật toán đích đều phải là Argon2id ở mọi nơi.” | Có môi trường đặc thù/tuân thủ | Dùng thuật toán được phê duyệt theo threat model |

## 19. Bài tập tình huống và lời giải

### Bài 1 — Dừng ghi trước hay dừng đọc trước?

**Đề:** Hệ thống còn 15% account dùng bcrypt. Nhóm muốn xóa bcrypt verifier ngay nhưng ứng dụng đăng ký mới vẫn tạo bcrypt ở một job import. Thứ tự đúng?

**Lời giải:** Đầu tiên phải đóng **mọi đường ghi legacy**; sau đó cho phép reader cũ có kiểm soát trong giai đoạn draining, rehash/reset và đo coverage; chỉ đóng reader khi có cutoff/recovery phù hợp. Nếu writer còn tạo bcrypt, legacy count sẽ tiếp tục tăng và migration không thể hoàn tất.

### Bài 2 — Hai hash giống mật khẩu nhưng khác salt

**Đề:** Người dùng nhập đúng mật khẩu cũ; ứng dụng `Argon2id(candidate)` rồi so với bcrypt string trong DB. Vì sao luôn sai?

**Lời giải:** Không cùng thuật toán, salt và format. Verify candidate bằng **bcrypt verifier cũ và metadata cũ**; nếu MATCH, tạo một **Argon2id verifier mới từ candidate** với salt/cost mới, update CAS.

### Bài 3 — Tài khoản dormant

**Đề:** Sau 90 ngày không có lượt verify PBKDF2, DB vẫn chứa hàng chục nghìn PBKDF2 current verifiers. Có thể tuyên bố migration 100% không?

**Lời giải:** **Không.** Chỉ có bằng chứng không có traffic trong cửa sổ quan sát. Phải kiểm kê DB current records, phân loại dormant và chuẩn bị recovery/reset hoặc phương án khác; nếu cutoff trong khi còn legacy, ghi rõ những account **chưa di trú**.

### Bài 4 — Đóng login nhưng history còn bcrypt

**Đề:** Current tất cả account đã là Argon2id nhưng password history còn bcrypt. Xóa mọi hàm bcrypt, khi đổi mật khẩu hệ thống catch lỗi và xem là không trùng. Vấn đề?

**Lời giải:** Chính sách chống reuse có thể bị **bypass**. Cần quyết định history-only legacy adapter có giới hạn, hoặc retention được duyệt với tác động policy rõ; không biến unsupported history thành mismatch.

### Bài 5 — Race với password reset

**Đề:** Request A verify bcrypt rồi chuẩn bị ghi Argon2id. Request B reset mật khẩu thành công trước. A ghi đè mật khẩu cũ lên DB. Cần thay đổi gì?

**Lời giải:** Thêm `credential_version/CAS` hoặc điều kiện so snapshot; nếu version thay đổi thì **không ghi** và revalidate policy/session. Không để rehash cũ phục hồi password vừa bị reset.

### Bài 6 — Rollback sau cutoff

**Đề:** Sau cutoff, một bug UI khiến một số người không thấy trang recovery. Nhóm đề xuất bật lại SHA-1 login cho mọi người trong một tuần. Có nên không?

**Lời giải:** Không phải lựa chọn mặc định. Ưu tiên sửa/rollback **UI và recovery flow** trong khi **server vẫn chặn SHA-1**. Mọi ngoại lệ mở lại định dạng yếu (nếu tổ chức thậm chí cho phép) phải có đánh giá rủi ro, scope và thời hạn, không để một flag công khai bật rộng.

### Bài 7 — Restore backup cũ

**Đề:** DR restore snapshot trước ngày đổi mật khẩu, khiến verifier cũ trở lại trong DB. Tại sao nguy hiểm ngay cả khi algorithm vẫn là Argon2id?

**Lời giải:** Vấn đề là **credential state rollback**, không chỉ thuật toán. Mật khẩu đã bị thay đổi/thu hồi có thể sống lại; reset token hoặc session state cũng có thể bị lùi. Cần reconciliation, policy xác thực lại/reset và bảo vệ phiên theo plan DR.

### Bài 8 — Format cũ với cost bất thường

**Đề:** DB có PBKDF2 record lưu iterations lớn bất thường. Có nên verify để xem mật khẩu đúng rồi mới quyết định cutoff?

**Lời giải:** Không nếu vượt **resource bounds** được phê duyệt. Validate format/cost **trước** KDF; đưa record vào error/recovery theo policy. Không để metadata khiến service bị DoS.

### Bài 9 — Legacy pepper key

**Đề:** Phần lớn account đã chuyển, nhưng một số credential legacy phụ thuộc pepper version `K0`. Đội muốn xóa `K0` ngay để “đóng định dạng”. Cần cân nhắc gì?

**Lời giải:** Xóa `K0` khiến những credential còn dùng key đó **không verify được**, và history/backup có thể còn phụ thuộc. Cần inventory theo scheme/key version, cutoff/recovery, retention và kế hoạch rotation, không xóa hoặc giữ key mãi mà không đánh giá.

### Bài 10 — Chỉ đo successful logins

**Đề:** Dashboard `legacy_successful_logins=0` trong 30 ngày nhưng error count `unsupported_format` tăng. Có đủ điều kiện gỡ parser không?

**Lời giải:** Chưa. Error tăng có thể là sự cố parsing, account dormant quay lại hoặc drift triển khai. Cần đối chiếu inventory DB, error category, coverage, recovery và phiên bản code thực tế; thành công bằng 0 không chứng minh reader không cần.

### Bài 11 — Unknown format

**Đề:** Một record có prefix không biết. Adapter thử lần lượt MD5, SHA-1, PBKDF2 rồi bcrypt để “cứu user”. Hậu quả?

**Lời giải:** Có thể tạo **fallback downgrade**, bỏ qua phân loại format và tăng bề mặt thử nghiệm. Chỉ dispatch theo metadata/format thuộc allowlist và scheme được xác nhận; unknown => internal error/recovery, không thử bừa.

### Bài 12 — Mốc cutoff nhưng chưa migrate 100%

**Đề:** Một tổ chức phải tắt verifier SHA-1 trực tiếp vào ngày C vì rủi ro, nhưng 0,3% tài khoản chưa quay lại. Có nên giữ SHA-1 login đến khi đạt 100%?

**Lời giải:** Không nhất thiết, nhất là với format yếu. Sau khi đánh giá tác động và chuẩn bị kênh khôi phục đủ an toàn, có thể **CUTOFF_ENFORCED**: không cho SHA-1 login, tài khoản còn lại phải reset/khôi phục. Báo cáo chính xác “đã đóng reader, còn n account cần recovery”, không gọi đó là đã rehash tất cả.

### Bài 13 — DR image cũ

**Đề:** Production chính đã đóng bcrypt nhưng một cụm DR còn image trước migration, vẫn cho login bcrypt. Hệ thống “đã đóng định dạng cũ” chưa?

**Lời giải:** Chưa trọn vẹn. Phải kiểm soát **mọi vùng triển khai có thể nhận traffic**, gồm DR/failover, worker batch, rollout rollback; xác minh cutoff gate, image version và policy trên từng vùng được phép hoạt động.

### Bài 14 — Phân loại verifier trong telemetry

**Đề:** Muốn đo còn bao nhiêu bcrypt/PBKDF2, engineer đề xuất gửi toàn bộ `password_hash` và `email` vào analytics. Có cần không?

**Lời giải:** **Không.** Aggregate `format_id`, policy version, activity bucket và count ở hệ thống được phân quyền; telemetry không lưu plaintext, verifier, salt/pepper hay dữ liệu định danh thừa.

## 20. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã liệt kê đầy đủ **algorithm, format/version, cost, encoding, pepper scheme** của mọi verifier đang dùng.
- [ ] Đã thống nhất **định dạng đích** và chính sách salt/cost, có benchmark CPU/RAM và giới hạn concurrent KDF.
- [ ] Tất cả luồng **ghi mới** chỉ dùng target format; có alert cho bất kỳ legacy writer nào.
- [ ] Có inventory **current credential** theo format, không chỉ success log hoặc traffic ngắn hạn.
- [ ] Có inventory **password history**, backup/replica/DR và key version còn phụ thuộc legacy.
- [ ] Trong transition, legacy verifier chỉ được gọi từ adapter **allowlist, cost-bounded, server-side**, không từ flags của client.
- [ ] Có trạng thái `MATCH`, `MISMATCH`, `INVALID_VERIFIER`, `RESET_REQUIRED` riêng về mặt nội bộ.
- [ ] Rehash chỉ sau MATCH với mật khẩu rõ vừa chứng minh đúng; **salt mới, policy mới**, không hash hash cũ.
- [ ] Rehash dùng **CAS/credential_version** tránh hồi sinh mật khẩu cũ sau đổi/reset đồng thời.
- [ ] Không coi KDF match là login succeeded trước MFA/account policy/session commit.
- [ ] Dormant accounts có kế hoạch recovery với token CSPRNG/TTL/single-use và chống account enumeration.
- [ ] Sau cutoff, **legacy password login không được verify**; account còn legacy nhận đường recovery theo chính sách.
- [ ] Không bỏ qua password reuse policy nếu history verifier cũ không còn được hỗ trợ.
- [ ] Rollback/deploy/DR không tự kích hoạt lại SHA-1/MD5/bcrypt yếu hoặc phục hồi credential đã thu hồi.
- [ ] Đã kiểm soát feature flag, quyền thay policy, thời điểm cutoff và quy trình ngoại lệ có scope/TTL nếu có.
- [ ] Code/dependency legacy được gỡ sau khi không còn use case được phép; các reader history riêng được cô lập.
- [ ] Backup/retention được kiểm soát: mã hóa, quyền truy cập, lịch hết hạn, restore policy và bằng chứng xóa khi áp dụng.
- [ ] Metrics/audit chỉ lưu format/policy/outcome aggregate; không log password, verifier, pepper, OTP, reset/session token.
- [ ] Kiểm thử login current đúng/sai, legacy sau cutoff, unknown format, invalid cost, dormant recovery, concurrency và rollback.
- [ ] Có runbook go/no-go, canary, alert, escalation và người phê duyệt cuối cùng; có bằng chứng closure trên mọi region/image.
- [ ] Báo cáo tiến độ phân biệt rõ **không ghi legacy**, **không verify legacy**, **không còn current legacy**, **không còn legacy data lưu trữ**.

**Tiêu chí hoàn thành:** Bạn thiết kế được cách **đóng định dạng password verifier cũ** mà không đánh đồng “đã dùng hash mới cho tài khoản mới” với “đã kết thúc migration”: khóa writer cũ, dùng dual-reader/single-writer trong thời gian chuyển tiếp, rehash-on-login an toàn với CAS hoặc cho reset đáng tin cậy, xử lý tài khoản không hoạt động, chốt cutoff gate, gỡ reader/dependency khi đủ bằng chứng, duy trì bảo vệ password history/backup/DR và **không cho downgrade hay account enumeration** trong giai đoạn đóng.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt/cost, pepper và nâng cấp verifier.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ đăng nhập, reauthentication, lỗi trung tính và chống enumeration.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset token, TTL, single-use, chống abuse và khôi phục an toàn.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): bảo vệ khi mật khẩu bị tái sử dụng hoặc đã lộ.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu xác thực/password verifier và quy tắc đối phó bí mật bị lộ.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash`, `verify`, `check_needs_rehash` và migration cost.
- [Python hashlib](https://docs.python.org/3/library/hashlib.html): `pbkdf2_hmac` và `scrypt` (tham số verify đúng record).
- [pyca/bcrypt](https://github.com/pyca/bcrypt): xác minh legacy bcrypt và tương thích phiên bản.
