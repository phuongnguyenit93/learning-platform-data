# Replica và read-only

**Replica và read-only** trong cơ sở dữ liệu của hệ thống xác thực là chủ đề về cách **nhân bản password record** và tổ chức các thao tác đọc mà vẫn bảo đảm **mật khẩu đã đổi/đặt lại thực sự bị thu hồi**, không cấp phiên từ dữ liệu quá cũ và không làm mất khả năng nâng cấp password hash. Read replica có thể giúp mở rộng năng lực đọc, tăng tính sẵn sàng và tách quyền của ứng dụng, nhưng **không tự bảo đảm nhất quán tại thời điểm quyết định quyền truy cập**.

Bài thuộc chương **Database** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi module gồm lưu và xác minh mật khẩu bằng **Argon2id, bcrypt, scrypt, PBKDF2**, salt riêng, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập trước nguy cơ dò đoán ngoại tuyến. Khi đưa password hash vào hệ thống có **primary database**, **read replica**, bộ đệm và nhiều vùng triển khai, cần thêm cách thiết kế đúng về **replication lag, read consistency, cập nhật có điều kiện, phiên đăng nhập và bí mật trong bản sao dữ liệu**.

> **Nguyên tắc:** một replica có thể chứa đúng cấu trúc password hash nhưng vẫn **không chứa trạng thái credential mới nhất**. Đối với thao tác xác thực hoặc cấp quyền cần biết ngay rằng mật khẩu/MFA đã bị thu hồi, hãy dùng **nguồn trạng thái có bảo đảm nhất quán phù hợp** (thường là primary/authoritative store), hoặc một giao thức xác nhận credential version/revocation đủ mạnh. Không xem cờ `read_only=true` hoặc thời gian trễ replica “thường rất thấp” là bằng chứng xác thực an toàn.

## 1. Primary, read replica và read-only thực chất là gì?

Một thiết kế cơ sở dữ liệu phổ biến có:

- **Primary/writer:** nơi nhận các thay đổi có thẩm quyền, ví dụ tạo password hash, đổi mật khẩu, tăng `credential_version`, thu hồi authenticator hoặc cập nhật metadata.
- **Read replica:** bản sao dùng để phục vụ truy vấn đọc; có thể nhận thay đổi từ primary qua cơ chế **đồng bộ hoặc bất đồng bộ**, tùy hệ quản trị và cấu hình.
- **Read-only connection/role:** kết nối hoặc người dùng DB được giới hạn thao tác ghi. Giới hạn này là **quyền truy cập**, không phải một lời bảo đảm rằng dữ liệu luôn mới.
- **Authoritative credential state:** trạng thái hiện hành mà hệ thống phải dựa vào khi đưa ra quyết định xác thực. Thường được quản lý ở writer, nhưng kiến trúc có thể dùng hệ thống nhất quán mạnh hoặc quy tắc đồng thuận khác.

```mermaid
flowchart TD
    U["Client"] --> L["Login / auth service"]
    L --> P[("Primary DB / authoritative credential store")]
    P -->|"Replication (có thể trễ)"| R1[("Read replica A")]
    P -->|"Replication (có thể trễ)"| R2[("Read replica B")]
    S["Signup / password reset / credential change"] --> P
    L -.->|"Một số read workload"| R1
    L -.->|"Một số read workload"| R2
    L --> K["Password KDF verifier"]
    L --> V["Session / revocation state"]
```

**Điểm quan trọng:** mật khẩu do người dùng nhập **không cần được ghi vào database** để verify. Auth service đọc **password record** gồm encoded hash, thuật toán, salt/cost và metadata; KDF chạy trong dịch vụ xác thực hoặc một thành phần được kiểm soát, rồi quyết định có khớp không. Password hash là phép dẫn xuất **một chiều**, không phải ciphertext để giải mã lấy password gốc.

### Hai loại “chỉ đọc” không nên đánh đồng

| Khái niệm | Điều bảo đảm | Điều **không** bảo đảm |
| --- | --- | --- |
| DB connection có quyền `SELECT` | App không thể trực tiếp `UPDATE` qua vai trò ấy | Bản ghi mới nhất, dữ liệu không bị lộ nếu account bị chiếm |
| Physical/logical read replica | Có bản sao dữ liệu theo cơ chế replication | Luôn bắt kịp primary trong mọi thời điểm |
| Transaction `READ ONLY` | Không ghi qua transaction theo quy tắc DB | Snapshot mới nhất hoặc linearizable read |
| Cache có TTL | Dữ liệu có thể được dùng lại trong một khoảng thời gian | Thu hồi password/MFA có hiệu lực tức thì |
| Primary read theo consistency contract | Có thể cung cấp trạng thái có thẩm quyền theo cách triển khai | Không tự giải quyết race giữa verify và cấp session |

Hãy phân biệt **quyền được đọc**, **độ mới của dữ liệu** và **tính nguyên tử của quyết định cấp quyền** — chúng là ba thuộc tính khác nhau.

## 2. Tại sao replica lag là nguy cơ bảo mật trong xác thực?

Ở replication bất đồng bộ, primary có thể xác nhận transaction đã commit **trước khi replica áp dụng transaction đó**. Do vậy, trong một khoảng thời gian, primary và replica có thể chứa hai phiên bản khác nhau của password record.

Giả sử một tài khoản ban đầu có password hash `H_old`. Người dùng vừa đặt lại mật khẩu thành công, writer đã ghi `H_new`, nhưng replica chưa theo kịp:

```text
Thời điểm     Primary (writer)            Read replica
---------     ----------------            -----------------
t0            password_hash = H_old        H_old
t1 RESET      password_hash = H_new        H_old  (chưa áp log)
t2 LOGIN      H_new                        H_old  (đang trễ)
t3            H_new                        H_new  (đã bắt kịp)
```

Nếu request login tại `t2` đọc replica và người tấn công đưa **password cũ**, KDF có thể xác minh khớp `H_old` và cấp phiên dù password đó vừa bị thu hồi ở primary. **Verifier không bị lỗi mật mã**: nó đã kiểm tra đúng một hash có thật, nhưng lại là **bản ghi lỗi thời**.

Đây là lý do **replication lag không chỉ ảnh hưởng trải nghiệm** (“vừa đổi password xong phải đợi một lúc”) mà còn có thể tạo **cửa sổ tiếp nhận credential đã bị thay thế**.

### Phân biệt hai chiều lỗi

| Request và nơi đọc | Hệ quả có thể xảy ra |
| --- | --- |
| User nhập **mật khẩu mới** khi replica vẫn có `H_old` | Bị từ chối dù mật khẩu mới đúng; lỗi availability/UX |
| Kẻ đã biết **mật khẩu cũ** nhập khi replica vẫn có `H_old` | Có thể được cấp phiên trái ý định thu hồi; **rủi ro an toàn** |
| User reset MFA, replica giữ trạng thái MFA cũ | Có thể chấp nhận authenticator đã bị thu hồi hoặc từ chối authenticator mới |
| Admin khóa tài khoản ở primary, replica chưa cập nhật | Có thể cấp phiên cho tài khoản đáng ra bị khóa |
| Rehash thay cost nhưng password không đổi | Có thể dùng record KDF cũ lâu hơn; thường là vấn đề tiến độ migration, không nhất thiết thay đổi bí mật |

**Không dùng độ trễ trung bình hoặc replica lag dưới một ngưỡng quan sát** như chứng minh tuyệt đối rằng không thể xảy ra stale read. Những phép đo thường có độ trễ cập nhật, sampling, network partition và sự kiện failover.

## 3. Phân loại dữ liệu xác thực theo mức nhất quán cần thiết

Không phải mọi `SELECT` của auth service đều cần đọc primary. Thay vì cấm toàn bộ replica, hãy phân loại **tác động nếu đọc một phiên bản cũ**.

| Dữ liệu hoặc hành động | Mức nhạy cảm với stale read | Lựa chọn thiết kế |
| --- | --- | --- |
| Tên hiển thị, ảnh đại diện, nội dung không nhạy cảm | Thường thấp | Có thể dùng replica/cache có TTL phù hợp |
| Danh sách thiết bị chỉ để hiển thị | Tùy ngữ cảnh | Replica có thể được phép nếu không dùng để cấp quyền |
| Password hash khi login | **Cao** nếu password vừa đổi/reset | Ưu tiên authoritative read hoặc phải có **freshness/revocation gate** đủ mạnh |
| `credential_version`, cờ locked/disabled | **Rất cao** | Đọc từ nguồn đủ nhất quán khi cấp phiên/quyền |
| MFA factors và trạng thái thu hồi | **Cao** | Không dựa vào bản sao trễ để chấp nhận yếu tố đã xóa |
| Raw reset token đã tiêu thụ | **Rất cao** | Kiểm tra và dùng một lần bằng transaction nguyên tử ở nguồn có thẩm quyền |
| Đổi mật khẩu/đổi email recovery | **Rất cao** | Ghi ở authoritative writer, kiểm tra policy và transaction |
| Kiểm kê thuật toán/cost để làm dashboard | Thường thấp | Replica hoặc batch phù hợp, có chú thích độ trễ |
| Phân tích tỷ lệ rehash và tải | Thường thấp | Read-only analytics replica nếu phân quyền/bảo vệ dữ liệu đúng |

**Một gợi ý kiến trúc thực dụng:** ưu tiên **primary/authoritative credential store trên đường xác thực**; dùng replica cho truy vấn ít nhạy cảm với độ mới hoặc phân tích. Nếu mục tiêu scale đòi dùng replica để xác minh, phải thiết kế **một giao thức kiểm chứng phiên bản credential** chứ không chỉ thay endpoint kết nối DB.

### Những quyết định cần tính nhất quán mạnh

Đặc biệt chú ý các sự kiện **mất quyền**: password reset, password change, xóa passkey, gỡ MFA, disable account, phát hiện tài khoản bị chiếm, thu hồi session. Với các sự kiện này, **không chấp nhận trạng thái cũ** thường quan trọng hơn giảm độ trễ đọc vài mili-giây.

## 4. Password record nên lưu những gì để nhiều node verify được?

Một password record có cấu trúc tự mô tả giúp các node đọc cùng một ý nghĩa, kể cả khi default cost/thuật toán thay đổi.

| Field | Ví dụ | Mục đích |
| --- | --- | --- |
| `account_id` | ID nội bộ | Khóa liên kết record với tài khoản |
| `password_hash` | PHC Argon2id hoặc encoded bcrypt | Tag, salt, tham số được thư viện hỗ trợ |
| `scheme` | `argon2id` / `bcrypt` / `scrypt` / `pbkdf2-hmac-sha256` | Chọn verifier |
| `text_profile` | `nfc-utf8-v1`, `raw-utf8-v1` | Tái tạo đúng byte mật khẩu |
| `hash_policy_id` | `argon2id-v4` | Chọn lộ trình rehash/không downgrade |
| `password_record_version` | Số nguyên tăng khi record đổi | CAS giữa rehash và reset |
| `credential_version` | Số nguyên tăng khi bí mật/quyền liên quan thay đổi | Thu hồi/kiểm tra phiên cũ |
| `credential_changed_at` | Timestamp server | Audit và chính sách độ mới, **không thay version** |
| `pepper_key_id` (nếu có) | Tham chiếu key được quản lý | Chọn đúng secret trong KMS/HSM |

Với Argon2id, PHC thường chứa `argon2id`, version, `m/t/p`, salt và tag. bcrypt encoded hash chứa prefix, cost, salt và output. Với scrypt/PBKDF2 tự quản, có thể cần các cột `N/r/p` hoặc `iterations/PRF/salt/digest` riêng, hoặc record format đã version hóa.

### SQL minh họa với metadata và version

```sql
-- PSEUDOCODE DDL kiểu PostgreSQL, điều chỉnh theo schema/DB thật.
CREATE TABLE account_credentials (
    account_id              BIGINT PRIMARY KEY,
    password_scheme         TEXT NOT NULL,
    password_hash           TEXT NOT NULL,
    text_profile            TEXT NOT NULL,
    hash_policy_id          TEXT NOT NULL,
    password_record_version BIGINT NOT NULL DEFAULT 1,
    credential_version      BIGINT NOT NULL DEFAULT 1,
    credential_changed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    pepper_key_id           TEXT NULL
);
```

Đây chỉ là **mẫu lưu trữ**: chưa gồm các ràng buộc miền giá trị, khóa ngoại, lifecycle MFA, locks và chính sách tenant. Không phải mọi KDF đều lưu được toàn bộ metadata trong **một** chuỗi `password_hash`; nếu dùng nhiều scheme phải có **adapter lưu/đọc** rõ. Các giá trị cost từ record cần được **kiểm tra trước khi chạy KDF**, không xem DB là nguồn input vô hạn đáng tin.

**Tránh duplicate metadata xung đột:** nếu `password_scheme='bcrypt'` nhưng `password_hash` có prefix `$argon2id$`, verifier nên **từ chối record không nhất quán**, không thử cả hai để chọn nhánh “có vẻ đúng”.

## 5. Vì sao password hashing không cần replica để “phân phối plaintext”?

Server thường thực hiện:

```text
Candidate password (input tạm thời)
      |
      v
Theo text profile: Unicode -> UTF-8
      |
      v
Password KDF.verify(candidate, stored encoded hash)
      |
      v
MATCH / MISMATCH / TECHNICAL ERROR
```

Password hash **một chiều**, khác với mã hóa có thể giải mã; không có lý do gửi password plaintext sang database hoặc nhân bản plaintext giữa các replica. Auth service chỉ cần đọc **stored record** để kiểm tra, rồi xóa buffer mật khẩu ứng viên do nó sở hữu khi không còn cần.

**Salt** là ngẫu nhiên riêng cho mỗi hash do **CSPRNG** sinh ra và thường được lưu cùng encoded hash; nó **không phải secret** và không cần đồng bộ kiểu “một salt toàn cluster”. **Pepper**, nếu dùng, là secret phía server và nên ở KMS/HSM/secret manager, **không lưu chung với password hash** trên primary/replica.

### Replication tăng bề mặt lộ password hash

Một bản dump từ primary hay read replica đều có thể chứa:

- PHC Argon2id/bcrypt, salt, cost và tag;
- Bản ghi scrypt/PBKDF2 với salt, iterations/`N/r/p` và digest;
- Metadata tài khoản, tên đăng nhập, lịch sử phiên bản;
- Cờ MFA/recovery khác nếu schema nhân bản cùng database.

Attacker có thể lấy hash từ **bất kỳ bản sao nào** để dò đoán ngoại tuyến trên máy riêng. **Read-only không làm password hash không thể bị trích xuất.** Do đó:

- Áp dụng quyền tối thiểu, TLS, phân đoạn mạng và giám sát trên **mọi replica**, không chỉ writer.
- Mã hóa lưu trữ/backup phù hợp; bảo vệ truy cập snapshot và log replication.
- Không tạo thêm analytics replica chứa credential nếu nghiệp vụ không cần.
- Không log plaintext password, raw reset token, pepper hay toàn bộ encoded hash ở những hệ thống tập trung log.
- Dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt/cost phù hợp để **giảm hiệu quả offline guessing**, nhưng vẫn phải bảo vệ dữ liệu hash khỏi bị lấy.

**Rate limiting API không làm attacker thử bản hash đã trích từ replica chậm lại**: lúc ấy phép thử chạy ngoại tuyến ngoài hệ thống.

## 6. Ba chiến lược đọc password record và đánh đổi

### Phương án A — Đọc authoritative store khi xác thực

Mọi request login đọc record từ primary/nguồn có thẩm quyền; password reset/change cập nhật cùng nguồn đó.

**Ưu điểm:** mô hình dễ hiểu, giảm rủi ro stale read của replica, dễ kết hợp kiểm tra account status/credential version tại điểm quyết định. **Chi phí:** tăng read load vào writer, ảnh hưởng latency cross-region, cần capacity/availability và thiết kế giao dịch.

**Caveat:** chỉ đọc primary lúc đầu **chưa tự loại race** nếu reset xảy ra **sau lần đọc nhưng trước khi phát hành session**. Có thể phải kiểm tra credential version tại điểm commit/cấp quyền, dùng locking/transaction phù hợp và/hoặc yêu cầu version check khi session được sử dụng.

### Phương án B — Verify từ replica, rồi kiểm tra authoritative version

Auth service đọc record từ replica, chạy KDF và **trước khi cấp session** xác nhận account/credential hiện hành từ nguồn có thẩm quyền. Nó chỉ chấp nhận kết quả nếu hash/record version vừa xác minh **vẫn là trạng thái hợp lệ**.

**Ưu điểm:** một phần truy vấn record có thể ở replica. **Chi phí:** vẫn cần một authoritative check trong login; có thể phải verify lại nếu replica stale; phức tạp hơn về race, timeouts và consistency contract.

**Cảnh báo:** chỉ kiểm tra `credential_version` bằng một read không nguyên tử rồi lập tức cấp token vẫn có **TOCTOU** (*time-of-check to time-of-use*) nếu credential đổi ngay sau check. Cần định nghĩa điểm tuyến tính hóa, kiểm soát issuance, hoặc xác minh version/revocation tại các request dùng session theo policy.

### Phương án C — Chỉ dùng replica, dựa vào lag nhỏ hoặc TTL

Đơn giản và rẻ hơn về writer load nhưng **không cung cấp bảo đảm thu hồi ngay**. Một password đã bị thay vẫn có thể được chấp nhận trong cửa sổ replication lag, kể cả khi lag bình thường rất nhỏ.

Phương án này chỉ có thể chấp nhận nếu sản phẩm **đánh giá rõ mức rủi ro, tuyên bố consistency model và kiểm soát bổ sung** tương ứng; không nên mặc định cho hệ thống có tài khoản nhạy cảm, quyền quản trị hoặc cam kết reset/revocation tức thời.

| Phương án | Độ đơn giản | Bảo đảm khi vừa reset password | Lưu ý |
| --- | --- | --- | --- |
| Primary authoritative read | Tương đối cao | Tốt hơn khi kết hợp issuance/version control | Phải xử lý race sau read |
| Replica + authoritative gate | Thấp hơn | Có thể mạnh nếu giao thức gate đúng | Vẫn có primary check và TOCTOU |
| Replica thuần, dựa vào lag/TTL | Cao về triển khai ban đầu | Không có bảo đảm thu hồi ngay | Dễ tạo cửa sổ chấp nhận password cũ |

## 7. Read-only verifier và các thao tác ghi đi kèm login

Một login không phải lúc nào cũng là thao tác chỉ đọc:

- **Rate limiting/failed-attempt counters:** cần cập nhật trạng thái giới hạn thử ở nguồn/Redis có cơ chế đủ nhất quán.
- **Account lock/unlock:** thay đổi trạng thái tài khoản nhạy cảm.
- **Rehash on login:** sau khi verify đúng, có thể ghi hash mới với salt/cost hiện hành.
- **Last login / risk signals:** có thể ghi audit hoặc metadata hoạt động.
- **MFA challenge state:** tạo và tiêu thụ một challenge, OTP/recovery code có thể cần chống replay bằng ghi nguyên tử.
- **Session issuance/refresh token:** có thể ghi vào session store, cần liên kết với credential version.

Một kết nối read-only **không thể thực hiện những tác vụ ghi** đó trên replica. Thiết kế nên **phân tách đường đọc và đường ghi**, thay vì cho read-only service âm thầm bỏ qua kiểm soát.

```mermaid
flowchart TD
    A["Request login"] --> B["Rate-limit/admission control"]
    B --> C["Đọc credential đủ mới"]
    C --> D["Password KDF.verify"]
    D -->|"Sai"| E["Ghi sự kiện / counters theo policy"]
    D -->|"Đúng"| F["Kiểm tra MFA, trạng thái và credential version"]
    F --> G{"Có rehash được phép?"}
    G -->|"Có"| H["Writer: CAS rehash"]
    G -->|"Không"| I["Session issuance gate"]
    H --> I
    I --> J["Cấp phiên theo assurance/scope"]
```

**Không dùng lỗi `UPDATE on read-only replica` làm lý do bỏ qua lockout, MFA, CAS hoặc session revocation.** Nếu một tác vụ bắt buộc cần ghi mà writer không khả dụng, xử lý theo degraded/fail policy rõ ràng, không giả vờ cập nhật đã thành công.

### Rehash không có nghĩa phải giữ mật khẩu trong replica

Auth service verify bằng password ứng viên đang nằm **tạm** trong RAM. Nếu record cũ cần nâng, có thể tạo **hash mới từ ứng viên đã verify** trên auth service, rồi gửi **chỉ encoded hash và metadata** qua writer để CAS update. Không gửi plaintext password vào job queue/broker, không để database thực hiện `hash(password)` bằng cách lưu plaintext trước.

## 8. Cập nhật có điều kiện: bảo vệ reset khỏi rehash cũ

Một request login có thể verify hash cũ đúng trong lúc một request reset password đang thay đổi credential. Nếu rehash ghi mà không kiểm tra phiên bản, nó có thể ghi đè mật khẩu mới.

```text
t0 Login A đọc H_old, record_version=7
t1 Login A verify H_old đúng, bắt đầu tạo H_upgrade
t2 Reset B ghi H_reset, record_version=8, COMMIT
t3 Login A ghi H_upgrade mà không kiểm tra record_version
   => H_reset bị ghi đè, user mất password mới
```

**Dùng compare-and-swap (CAS) tại writer**:

```sql
-- PSEUDOCODE SQL dùng tham số đã bind, không nội suy SQL chuỗi.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = :new_scheme,
    text_profile = :new_text_profile,
    hash_policy_id = :new_policy,
    password_record_version = password_record_version + 1
WHERE account_id = :account_id
  AND password_record_version = :version_read_before_verify
  AND password_hash = :hash_read_before_verify;

-- Chỉ khi row_count=1 thì rehash commit.
-- Nếu row_count=0, KHÔNG retry ghi đè H_upgrade bằng cách bỏ điều kiện.
```

**Phân biệt hai số phiên bản:**

1. `password_record_version` tăng khi serialized password record đổi, kể cả thay salt/cost trong rehash; hỗ trợ CAS.
2. `credential_version` tăng khi bí mật xác thực, phương thức hoặc trạng thái thu hồi thay đổi và **có thể** dùng để vô hiệu hóa session cũ. Chỉ rehash cùng password sang KDF mới **không nhất thiết** phải vô hiệu hóa mọi phiên.

Mọi luồng `change_password`/`reset_password` cũng phải cập nhật version theo cùng hợp đồng. Nếu reset không tăng revision, CAS của login vẫn có nguy cơ không phát hiện một số thay đổi. Với trường hợp reset đã commit giữa verify và issuance, cần kiểm tra `credential_version`/trạng thái quyền tại điểm phát hành session theo consistency contract đã chọn.

### Không downgrade do read replica chứa policy cũ

Nếu replica chưa áp dụng rehash lên Argon2id cost cao, một node có thể thấy record cost cũ và tạo lại một hash mới **yếu hơn** theo policy chưa đồng bộ. Cần dùng **transition allowlist** và kiểm tra record/version hiện tại tại writer trước commit; CAS sẽ từ chối nếu writer đã giữ bản mạnh hơn.

Không chỉ dùng `hasher.check_needs_rehash` so với default cục bộ; trong rolling deployment, node cũ có thể coi record mới “khác cấu hình” rồi cố hạ cost. Thứ tự chuyển policy phải là **quyết định của tổ chức**, không suy từ riêng chỉ số `m` hay `iterations`.

## 9. Kiểm tra phiên bản credential và cấp session: tránh TOCTOU

Đọc password hash mới nhất không phải điều kiện duy nhất để bảo vệ xác thực. Một user có thể reset mật khẩu **ngay sau khi** server verify nhưng **trước khi** server cấp access token/cookie.

```text
t0  Auth A đọc H_old ở primary (credential_version=10)
t1  Auth A verify password cũ đúng
t2  Reset B commit H_new (credential_version=11)
t3  Auth A phát full session dựa trên version=10
```

Không có replica lag trong kịch bản trên, nhưng **lỗi TOCTOU vẫn xảy ra** nếu hệ thống không có hợp đồng kiểm soát version/transaction.

### Xác định điểm ra quyết định

Một mô hình có thể:

1. Thực hiện KDF ngoài transaction dài để tránh giữ lock trong lúc dùng CPU/RAM.
2. Trước khi cấp session, đọc/khóa trạng thái credential hiện hành bằng một transaction ở authoritative store và **so version/hash đã được verify**.
3. Nếu trạng thái đã đổi, **không cấp session dựa trên kết quả cũ**; yêu cầu xác thực lại theo record mới.
4. Nếu còn hiệu lực và đã hoàn thành mọi yếu tố MFA bắt buộc, tạo **session record** gắn `credential_version` theo transaction/giao thức phát hành đã được thiết kế.
5. Tại các điểm sử dụng session quan trọng, kiểm tra session chưa bị thu hồi và **credential version còn hiệu lực** theo consistency contract, không chỉ tin chữ ký JWT tự xác nhận.

**Không suy rằng một lần kiểm tra version rồi phát JWT là đủ bảo đảm thu hồi tức thì.** Password reset vẫn có thể commit ngay sau khi JWT được ký; nếu API chỉ kiểm tra chữ ký và `exp` mà không tham chiếu version/revocation, token cũ có thể còn hiệu lực đến khi hết hạn.

### Thiết kế session theo mức rủi ro

| Cách quản lý | Tác động | Giới hạn |
| --- | --- | --- |
| Opaque session ID, dữ liệu server-side | Có thể thu hồi và kiểm tra version tập trung | Phải kiểm soát nhất quán của session store |
| Signed JWT tự chứa, TTL dài | Giảm truy vấn trạng thái | Khó thu hồi ngay nếu API chỉ kiểm tra chữ ký và expiry |
| JWT TTL ngắn + refresh token ở server | Giảm thời gian token tự chứa còn sống | Không bảo đảm tức thì cho access token chưa hết hạn |
| JWT/session có `credential_version` và server đối chiếu version tại thao tác nhạy cảm | Giảm quyền của token cũ sau reset | Nguồn version phải đủ mới; cache stale vẫn nguy hiểm |
| Session binding + server-side revocation/epoch | Kiểm soát chi tiết hơn | Cần thiết kế transactional/replication của chính trạng thái thu hồi |

Không có một cơ chế áp dụng mọi sản phẩm. Mục tiêu là **đưa ra cam kết thu hồi rõ**: tức thì, gần tức thì với cửa sổ đã định, hay chỉ tại lần refresh. Với tài khoản admin, thiết lập lại mật khẩu do nghi bị chiếm hoặc thao tác nhạy cảm, cửa sổ chấp nhận token cũ có thể là rủi ro lớn.

### Khi nào increment `credential_version`?

Thường cân nhắc khi password thực sự được đổi/reset, MFA/passkey bị thu hồi, tài khoản bị disable hoặc sự kiện an toàn làm mất hiệu lực credential/phiên. **Rehash thay đổi cách lưu cùng password** có thể chỉ tăng `password_record_version`, không cần thay `credential_version` nếu policy không muốn thu hồi phiên. Hai loại version có mục tiêu khác nhau.

## 10. Mã giả Python: verify rồi kiểm tra authoritative state

Ví dụ sau cho thấy **ràng buộc dữ liệu và quyền**, không phải toàn bộ API chạy độc lập. Nó giả định một abstraction database có transaction và một verifier chuyên dụng; mọi hàm `db`, `tx`, `session_store`, `kdf` đều cần được triển khai đúng đặc tính hệ thống thực tế.

```python
# PSEUDOCODE: KHÔNG phải endpoint có thể deploy nguyên văn.
async def login_password_step(identifier: str, candidate: str, deps):
    # 1. Guard rẻ trước KDF, áp dụng cả identifier không tồn tại.
    await deps.rate_limiter.check_login_budget(identifier)
    await deps.input_policy.validate(candidate)

    # 2. Đọc credential từ nguồn có thẩm quyền.
    # Có thể đọc replica nếu sau đó dùng freshness gate tương đương.
    record = await deps.db.read_authoritative_credential(identifier)

    # Không trả "user not found" công khai. Nếu dùng dummy KDF để
    # giảm enumeration qua timing, nó cũng phải qua admission control.
    await deps.kdf_slots.acquire()
    try:
        if record is None:
            await deps.kdf.verify_dummy_candidate(candidate)
            return deps.public_auth_failure()

        # Validate scheme, cost, size, salt/tag, text profile TRƯỚC KDF.
        deps.policy.validate_record_before_kdf(record)
        matched = await deps.kdf.verify(candidate, record)
    finally:
        deps.kdf_slots.release()
        # Dọn buffer owned nếu có, không lưu candidate vào job/log.

    if not matched:
        await deps.rate_limiter.record_failure(identifier)
        return deps.public_auth_failure()

    # 3. Transaction quyết định: record/user phải còn hiệu lực.
    async with deps.db.authoritative_transaction() as tx:
        current = await tx.get_credential_for_update(record.account_id)
        if (
            current.password_record_version
            != record.password_record_version
            or current.credential_version != record.credential_version
            or current.disabled
        ):
            return deps.public_auth_failure()

        # Chỉ tạo trạng thái "password verified"; MFA chưa hoàn tất.
        partial_session = await tx.insert_partial_auth_session(
            account_id=current.account_id,
            credential_version=current.credential_version,
            scope="password_step_only",
        )

    # 4. Chỉ dùng session tạm để tiếp tục MFA. Không cấp full session.
    return deps.start_mfa_or_finish_policy(partial_session)
```

**Những giới hạn của mã giả:**

- Chưa có implementation kiểm tra password hash **Argon2id/bcrypt/scrypt/PBKDF2**; việc đó phải dùng verifier phù hợp, salt/cost của record và giới hạn tài nguyên.
- `verify_dummy_candidate()` có thể giúp giảm chênh lệch thời gian giữa identifier thật/giả, nhưng không làm endpoint constant-time. Nó tốn KDF slot và không nên thành nguồn DoS.
- `rate_limiter` phải có cơ chế state/counter đủ tin cậy giữa nhiều node. Không được tạo limit khác có thể quan sát dựa trên sự tồn tại tài khoản.
- Transaction trên là **hợp đồng mong muốn**, không bảo đảm mọi DB driver tự cho `get_credential_for_update` hay `insert_partial_auth_session` nguyên tử. Phải dùng transaction isolation/locking thích hợp.
- `partial_session` chỉ xác nhận bước password; việc nâng lên full session phải yêu cầu **MFA và kiểm tra credential version/thu hồi lại** tại điểm chuyển trạng thái.
- Nếu session store nằm ngoài DB authoritative, không có transaction phân tán tự động. Cần outbox, commit protocol hoặc kiểm tra version khi sử dụng session để tránh phát quyền từ trạng thái chưa commit.
- Nếu password thay đổi **sau khi transaction hoàn tất**, phải có chính sách thu hồi và enforcement cho những session vừa cấp; transaction của một login không ngăn credential được thay mãi mãi.

### Vì sao không giữ transaction lock trong lúc Argon2id?

Argon2id có thể dùng hàng chục MiB RAM và mất nhiều thời gian hơn thao tác DB thông thường. Giữ row lock trong lúc KDF sẽ làm password reset/change của cùng tài khoản bị chặn và tăng nguy cơ lock contention/DoS. Một cách thường có ích là **verify ngoài transaction**, rồi **recheck phiên bản trong transaction ngắn** trước khi tạo trạng thái quyền. Cần đánh giá toàn bộ race và consistency của session store.

## 11. Rate limiting và lockout không thể dựa vào read replica cũ

Password KDF làm phép thử ngoại tuyến đắt hơn, nhưng chống brute force **trực tuyến** vẫn cần rate limit, MFA/passkey, phát hiện credential stuffing và kiểm soát trạng thái.

Một thiết kế sai thường có:

```text
Auth A đọc failed_attempts=3 từ replica
Auth B đọc failed_attempts=3 từ replica
A và B đều cho phép thêm 2 lần
Hạn mức thực tế bị vượt vì replica chưa nhận các UPDATE mới.
```

Trường `failed_attempts` đọc từ replica **không đủ làm bộ đếm giới hạn số lượt thử nguyên tử**. Cần dùng một rate limiter có thao tác increment/check đủ nhất quán, hoặc hệ thống có cơ chế reservation/quotas rõ. Có thể dùng Redis script/transaction, DB conditional update hoặc dịch vụ rate limit chuyên dụng, nhưng cần xem xét phân tán, failover và lỗi hạ tầng.

### Những loại counter cần phân biệt

| Loại state | Yêu cầu | Vì sao replica đơn thuần có thể không đủ |
| --- | --- | --- |
| Rate limit theo IP/nguồn | Hạn mức/burst chia sẻ hoặc phân bổ theo instance | Nhiều node có thể cho cùng nguồn nhân số lượt thử |
| Rate limit theo identifier | Không tạo account enumeration, chống spraying | Counter bị trễ có thể cấp lượt ngoài policy |
| Lockout/risk hold | Trạng thái khóa có hiệu lực trong quyết định login | Replica chậm có thể thấy tài khoản chưa bị khóa |
| MFA OTP attempt budget | Hạn mức chặt, tránh brute force mã ngắn | Hai node có thể cùng chấp nhận số lần thử vượt trần |
| Recovery code sử dụng một lần | Atomic consume/collision control | Replica cũ có thể coi code đã dùng là chưa dùng |

**Không dựa hoàn toàn vào khóa cứng account** như biện pháp duy nhất: attacker có thể cố tình làm nạn nhân bị khóa. Rate limit nên kết hợp nhiều tín hiệu và quy tắc không tiết lộ account existence.

### Khi rate limiter lỗi

Đừng mặc định “Redis timeout thì cho mọi request chạy KDF không giới hạn”. Cần một **degraded mode có trần tài nguyên** và quyết định rõ cho từng tác vụ; những hành động rủi ro cao có thể phải từ chối tạm thời. Không biến lỗi hạ tầng thành bypass MFA hoặc bỏ qua cập nhật token one-time.

## 12. MFA, recovery token và các phép dùng một lần

Tài khoản có password hash mạnh vẫn có thể bị chiếm qua **đường recovery yếu**. Những token và yếu tố MFA thường cần trạng thái **dùng một lần** hoặc **thu hồi kịp thời**.

### Ví dụ: reset token dùng một lần

Thiết kế có thể lưu **digest/HMAC của reset token entropy cao**, purpose, TTL và trạng thái đã sử dụng. Khi user gửi token, server phải **xác minh và tiêu thụ nguyên tử** ở authoritative store.

```sql
-- PSEUDOCODE: xác minh token/purpose/account bên ngoài hoặc trong
-- transaction phù hợp; điều kiện expiry theo đồng hồ DB đáng tin cậy.
UPDATE password_reset_tokens
SET consumed_at = now()
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND expires_at > now();

-- Chỉ cho chuyển bước reset nếu đúng 1 row đã được cập nhật.
-- Việc đổi password_hash và tăng credential_version phải cùng
-- transaction/consistency contract với consume token.
```

**Không đọc `consumed_at IS NULL` từ replica rồi cho phép reset mà không có điều kiện ghi nguyên tử.** Hai request ở hai node có thể cùng thấy token “chưa dùng”; nếu chỉ cập nhật sau, token có thể được chấp nhận nhiều lần.

Với mã TOTP, quy tắc replay/đếm thử và cửa sổ thời gian cần được đồng bộ theo chính sách; với recovery code, việc đánh dấu đã dùng cũng cần nguyên tử. Với WebAuthn/passkey, verifier phải kiểm tra challenge, RP ID, origin, chữ ký và cờ UP/UV theo policy; **challenge state** và danh sách credential đã thu hồi không nên dựa vào replica chậm khi cấp quyền.

### Reset password có nên tự bỏ MFA?

**Không mặc định.** Reset password có thể chỉ thay bí mật password và tăng `credential_version`/thu hồi phiên liên quan. Nếu người dùng mất MFA thật sự, cần quy trình phục hồi riêng với assurance phù hợp; không dùng một token email reset để tự động gỡ tất cả passkey/MFA. Việc ghi các thay đổi này nên được ràng buộc transaction và audit.

## 13. Quyền đọc replica: read-only không có nghĩa vô hại

Một account DB chỉ có `SELECT` không thể sửa hash qua kết nối đó, nhưng nếu bị chiếm, nó vẫn có thể **đọc và trích xuất tất cả password hash được phép thấy**. Đây là dữ liệu có giá trị cho tấn công dò đoán ngoại tuyến, bất kể KDF có salt.

### Tối thiểu hóa quyền truy cập

- Phân biệt **auth verifier role** được đọc đúng những trường credential cần thiết với **writer role** cho đổi/reset/rehash.
- Không cấp quyền đọc bảng credential cho reporting/BI khi không cần. Tạo **view/replica đã loại bỏ credential** cho analytics nếu phù hợp.
- Không dùng một DB superuser chung cho mọi auth pod; tránh credential dùng chung cả read và write mà không có lý do.
- Nếu hệ DB hỗ trợ, dùng view, column privileges, row-level security hoặc service boundary để giới hạn dữ liệu. **Không giả định RLS chỉ dựa trên tên role là đủ** khi ứng dụng có quyền bypass.
- Bảo vệ replication account, backup service, CDC connector và monitoring agent — chúng có thể đọc lượng dữ liệu lớn hơn một request app.
- Áp TLS/mTLS cho kênh ứng dụng–database và primary–replica theo năng lực nền tảng; hạn chế mạng/IP và quản lý certificate.
- Bảo vệ connection string, secret DB, IAM credentials và vòng đời rotation; không log câu SQL có mật khẩu ứng viên hoặc raw token.

### SQL minh họa chia vai trò

```sql
-- Ví dụ ý tưởng phân quyền kiểu PostgreSQL.
-- Hãy đánh giá schema/table owner/default privileges thật.
CREATE ROLE auth_reader NOLOGIN;
CREATE ROLE auth_writer NOLOGIN;

GRANT USAGE ON SCHEMA auth TO auth_reader, auth_writer;
GRANT SELECT ON auth.account_credentials TO auth_reader;
GRANT SELECT, UPDATE ON auth.account_credentials TO auth_writer;

-- Role ứng dụng riêng được gán quyền qua cơ chế vận hành phù hợp.
-- Không cấp auth_reader quyền update chỉ để rehash dễ hơn.
```

**Giới hạn:** cấp `UPDATE` toàn bảng cho writer role trong ví dụ chỉ minh họa. Production có thể hạn chế thêm bằng stored procedure, service boundary, row/column permission và audit. Một connection dùng reader role tới **primary** vẫn là read-only về quyền, nhưng đọc primary có thể cung cấp độ mới khác so với connection reader role tới **replica**.

### Đừng đưa credential vào log replication/CDC downstream không cần thiết

Các thay đổi hash có thể xuất hiện trong **WAL/binlog, logical replication, CDC events, snapshots và backup**. Tùy cơ chế DB, giá trị cũ/mới có thể lưu trong log hoặc stream. Đừng tự gửi những stream này vào hệ phân tích/queue có quyền đọc rộng hoặc retention dài. Cần policy cho **mã hóa, quyền truy cập, mục đích sao chép, TTL và xóa bản sao**.

**Không sao chép pepper cùng hash để “đủ dữ liệu verify trên replica”.** Pepper là secret phía server, quản lý qua hệ thống key độc lập; database read replica không nên trở thành kho pepper.

## 14. KDF, encoding và cấu hình giữa nhiều node

Một DB replica có thể sao chép **đúng encoded hash** nhưng node đọc nó vẫn verify khác nếu dùng sai thư viện hoặc pipeline đầu vào.

| Nhóm metadata/policy | Rủi ro không đồng nhất | Kiểm soát |
| --- | --- | --- |
| Argon2id `m/t/p`, PHC version | Node không hiểu `$argon2id$v=19...` hoặc không giới hạn RAM | Verifier allowlist, version compatibility, cost bounds |
| bcrypt prefix/cost | Node mới/cũ khác cách xử lý input 72 byte | Test prefix, legacy profile, không cắt mật khẩu mới âm thầm |
| scrypt `N/r/p/dklen` | Node đọc record custom sai schema/giới hạn | Metadata có version, validate trước KDF |
| PBKDF2 PRF/iterations | Node dùng current default thay rounds của record | Đọc PRF/iterations từ record, không so raw hash tùy tiện |
| Unicode normalization | Node A NFC, B raw UTF-8 | `text_profile` per-record, test vector xuyên nền tảng |
| Pepper key strategy | Một node dùng key v2, node khác không có | Cấp quyền KMS/secret và key ID theo record |
| Current creation policy | Một node còn tạo cost thấp | Verifier-first rollout, policy epoch, chống downgrade |

### Ví dụ không nên làm

```python
# ANTI-PATTERN: gọi current policy để tạo hash mới rồi so raw string.
new_hash = argon2_current.hash(password_candidate)
if new_hash == stored_hash:
    login_success()
```

Vì salt mới được sinh ở mỗi lần `hash()`, hai encoded hash có thể khác ngay cả khi password đúng. Phải dùng **verifier đúng thuật toán** và metadata salt/cost của **stored record**, ví dụ `PasswordHasher.verify(stored_phc, candidate)` với Argon2id.

Khi đổi thuật toán, **không thể “decrypt” bản hash cũ** để có password gốc; chỉ sau verify thành công mới có thể rehash từ password ứng viên. Nếu replica có bản ghi legacy, migration cần **writer CAS** và không được hạ cost theo config của node cũ.

## 15. Failover và multi-region: không phải cứ promote replica là an toàn

Khi primary gặp sự cố, hệ quản trị có thể **promote** một replica thành writer mới. Nhưng nếu replica được promote **chưa áp dụng mọi transaction đã được primary cũ xác nhận**, trạng thái credential sau failover có thể **lùi lại**.

### Ví dụ nguy hiểm

```text
Primary A đã commit:
  t1: User reset password -> H_new; credential_version = 42
  t2: A bị mất kết nối / ngừng hoạt động

Replica B đang trễ, mới có:
  H_old; credential_version = 41

Failover promote B làm primary mới:
  trạng thái sau failover tạm/quyết định = H_old, version 41
```

Nếu coi B là trạng thái có thẩm quyền ngay và cấp quyền cho password cũ, một sự kiện reset đã **được xác nhận thành công trước lỗi** có thể bị mất hiệu lực. Đây không chỉ là vấn đề “độ trễ lúc login”, mà liên quan **RPO — dữ liệu có thể mất khi failover** — và mức cam kết thu hồi credential.

### Các câu hỏi trước khi chọn topology

1. Replication là **bất đồng bộ, đồng bộ theo một số replica, quorum hay đồng thuận mạnh**? Mỗi lựa chọn bảo đảm gì khi failover?
2. Sau khi primary báo commit, có thể mất transaction khi promote replica không? RPO đã công bố là bao nhiêu?
3. Ai được phép chọn writer mới? Có cơ chế **fencing** để ngăn primary cũ tiếp tục nhận ghi (*split brain*)?
4. Session/revocation state và credential version có được khôi phục **cùng thứ tự** với password hash không?
5. Có cần temporarily **từ chối hành động nhạy cảm** sau failover cho tới khi dữ liệu credential được reconcile không?
6. Hệ thống có thể phát hiện **version regression** hoặc người dùng báo reset đã hoàn tất nhưng writer mới không có thay đổi đó không?

**Replication “synchronous” không tự đồng nghĩa với linearizable read ở mọi replica.** Cần xem chính xác cơ chế ack, snapshot isolation, routing, read consistency và failover semantics của DB/cluster được triển khai. Tránh suy tính chất từ một tên cấu hình chung chung.

### Trong active-active nhiều writer

Hai vùng cho phép ghi đồng thời có thể tạo hai lần đổi password xung đột. Dùng quy tắc “last write wins” theo timestamp máy chủ **không nhất thiết đủ an toàn** cho credential vì clock skew, mất cập nhật và thứ tự thu hồi. Cần một **nguồn quyết định có thẩm quyền**, conflict resolution được thiết kế cho credential, version/epoch đơn điệu theo hợp đồng và ràng buộc session. Không để mỗi vùng độc lập chấp nhận credential đã bị thu hồi ở vùng khác.

## 16. Cache, CDC và analytics replica có vai trò khác nhau

Ngoài read replica truyền thống, password record có thể xuất hiện trong cache hoặc pipeline dữ liệu.

| Thành phần | Dùng cho việc gì? | Rủi ro khi chứa credential |
| --- | --- | --- |
| Read replica của DB | Scale SELECT, chịu tải phân tích/đọc | Stale credential, quyền SELECT lấy được hash |
| Redis/cache ở auth service | Giảm lookup lặp lại, lưu session/rate limits | TTL cache password hash có thể cho verify bản cũ |
| CDC event stream | Đồng bộ dữ liệu sang service khác | Tạo bản sao hash trên broker/DLQ/log rất lâu |
| Search index/analytics DB | Báo cáo account/đăng nhập | Không cần password hash; rò qua quyền của BI |
| Backup/snapshot | Khôi phục thảm họa | Có đầy đủ hash và metadata từ thời điểm lịch sử |
| Audit store | Ghi sự kiện thay đổi credential | Nên lưu event type/version, không raw password hash |

### Có nên cache password hash để login nhanh?

Chỉ nên nếu có **consistency/revocation contract đủ mạnh**. Một TTL ngắn không tự giải quyết việc một password đã reset **vẫn có thể được kiểm tra bằng hash cũ** trong cache. Một cơ chế versioned cache hoặc invalidation event qua message bus cũng có thể trễ/mất event. Nếu security policy đòi thu hồi ngay, cache phải được kiểm chứng tại authoritative version hoặc tránh dùng làm nguồn quyết định.

**Không dùng CDN hoặc edge cache công khai cho password record.** Giảm DB read cost không đáng để tăng vùng phân phối hash ra các hệ thống không cần giữ credential.

### Read replica cho báo cáo có thể loại bỏ credential

Nếu mục đích là dashboard số người dùng theo thuật toán hoặc tiến độ migration, có thể xuất **dữ liệu tổng hợp** như `scheme`, `hash_policy_id` và số lượng record theo nhóm, thay vì sao chép toàn bộ `password_hash` cho bộ phận BI. Cần đánh giá quyền truy cập, giữ bí mật định danh và độ trễ thống kê, nhưng phần lớn báo cáo không cần raw hash.

## 17. Khi replica không sẵn sàng hoặc không cập nhật: lựa chọn fail-safe

Không phải mọi sự cố đều cần phản hồi giống nhau. Quan trọng là **không biến lỗi availability thành bypass security**.

| Sự cố | Phản ứng sai | Phương án cần thiết kế |
| --- | --- | --- |
| Read replica timeout | Tự coi `password_hash=NULL` là password hợp lệ | Chuyển sang authoritative read nếu được phép, hoặc tạm không phục vụ |
| Replica lag vượt ngưỡng | Vẫn dùng dữ liệu cũ để cấp phiên | Ngăn phát quyền từ stale state; chọn writer/strong consistency path |
| Primary không sẵn sàng để kiểm tra version | Cấp JWT dài hạn chỉ vì replica match | Fail closed cho cấp quyền đòi xác minh version |
| KMS/pepper không sẵn sàng | Bỏ pepper khỏi phép kiểm tra | Fail closed, báo lỗi kỹ thuật không tiết lộ account |
| Rate limiter lỗi | Chạy KDF vô hạn trên replica | Degraded mode có request/KDF budget hoặc từ chối |
| Password record format không tương thích | Thử SHA-256 hoặc nhiều thuật toán tới khi match | Từ chối, ghi event, hướng xử lý migration/reset |
| Failover làm mất một password reset đã commit | Coi version lùi là bình thường | Reconcile, xem RPO/fencing và chính sách xử lý credential |
| Replica chỉ read-only khi cần rehash | Bỏ qua kiểm tra version rồi UPDATE primary không điều kiện | Rehash với writer CAS hoặc hoãn rehash không nguy hại |

### Cách thiết kế degraded mode

**Đối với đăng nhập nhạy cảm:** nếu không thể biết credential hiện hành còn hợp lệ, không cấp full session chỉ dựa vào stale replica. Có thể hiển thị một lỗi dịch vụ tạm thời, có retry an toàn và không tiết lộ tài khoản tồn tại.

**Đối với thao tác không nhạy cảm:** truy vấn hồ sơ hiển thị, danh sách công khai hoặc báo cáo có thể tiếp tục dùng dữ liệu stale với chỉ dẫn phù hợp.

**Đối với rehash:** đây thường là một thao tác nâng cấp lưu trữ, có thể **hoãn** khi writer unavailable, miễn là xác minh và cấp quyền vẫn đáp ứng các yêu cầu an toàn. Không để thất bại rehash biến password đúng thành session không được kiểm soát.

**Đối với reset/recovery:** nếu không thể tiêu thụ token một lần, cập nhật credential version và thu hồi session một cách đáng tin, phải tạm dừng thao tác — không gửi thông báo “đặt lại thành công” khi transaction chưa commit.

## 18. Giám sát replication và tính đúng đắn của xác thực

Theo dõi replica lag là cần thiết nhưng **chưa đủ**. Hệ thống nên quan sát cả **sự phù hợp của quyết định authentication với trạng thái credential hiện hành**.

| Metric/event minh họa | Điều cần biết | Lưu ý bảo mật |
| --- | --- | --- |
| `db_replica_replay_lag_seconds{region,replica}` | Độ trễ apply log/replication | Giá trị quan sát, không chứng nhận freshness tuyệt đối |
| `credential_stale_read_rejected_total` | Số lần version/hash trên replica khác writer | Không gắn username làm metric label |
| `credential_version_regression_total` | Thấy version lùi sau failover/reconciliation | Cần điều tra mất transaction |
| `password_reset_committed_total` | Reset đã ghi thành công tại writer | Không đếm request chưa commit là thành công |
| `auth_session_rejected_old_epoch_total` | Session bị từ chối do credential version cũ | Kiểm tra revocation enforcement |
| `auth_password_rehash_cas_conflict_total` | Record đổi trước khi rehash commit | Không tự coi mọi conflict là tấn công |
| `auth_password_verify_duration_ms{scheme,policy}` | KDF latency theo profile | Không ghi raw hash hoặc password |
| `auth_kdf_inflight` / `auth_kdf_queue_depth` | Nguy cơ CPU/RAM DoS | Giữ label cardinality thấp |
| `auth_db_connection_errors{role}` | Lỗi primary/replica/read-only route | Không đưa connection string/secret vào log |
| `auth_recovery_token_consume_conflict_total` | Phát hiện token one-time bị thử lại | Audit có quyền truy cập phù hợp |

### Alert cần mang ý nghĩa hành động

- Replica lag vượt cửa sổ được policy cho phép **và auth vẫn định dùng nó** → chuyển route hoặc ngăn cấp session.
- Nhiều stale credential read xuất hiện sau deploy → kiểm tra read routing, invalidation và transaction.
- Session vẫn được dùng sau password reset dù version cũ → kiểm tra API enforcement và consistency của revocation store.
- Sau failover xuất hiện `credential_version` giảm → điều tra mất cập nhật/replication topology.
- CAS conflict rehash tăng → xem đồng thời reset, retry loop và load; không retry ghi đè vô điều kiện.
- Credential table xuất hiện trong CDC/BI sink mới → kiểm tra data minimization và quyền truy cập.
- KDF error, OOM hoặc timeout tăng → giảm concurrency/queue theo capacity, **không tự hạ cost của hash mới**.

**Không log** mật khẩu ứng viên, toàn bộ encoded hash, pepper, OTP, reset token, access token hay cookie. Một audit event như `PASSWORD_RESET_COMMITTED`, `PASSWORD_HASH_REHASH_SKIPPED_CONFLICT` hoặc `AUTH_STALE_CREDENTIAL_REJECTED` có thể đủ cho điều tra, kèm correlation ID và policy version với quyền truy cập chặt.

### “Replica đang lag 0 giây” có chứng minh an toàn không?

Không chắc. Metric có thể bị làm tròn, lấy mẫu, chậm cập nhật hoặc không phản ánh trực tiếp transaction cụ thể. Nếu cần chắc chắn một password reset đã áp lên nơi đọc, phải có **causal consistency/commit position/LSN/GTID hoặc contract tương đương được DB hỗ trợ**, và kiểm tra đúng semantics. Đừng tự suy một công thức “ngủ 1 giây rồi đọc lại là chắc chắn đủ mới”.

## 19. Ma trận kiểm thử ở cấp database và toàn luồng

Một chương trình kiểm thử nên **cố ý tạo replica lag** trong môi trường được phép, chứ không chỉ kiểm tra happy path khi mọi node gần như đồng bộ.

| Trường hợp | Kỳ vọng bảo mật |
| --- | --- |
| Signup tạo Argon2id mới với salt CSPRNG | Encoded record đúng profile; không lưu plaintext |
| Verify Argon2id bằng hash từ primary | Dùng salt/cost trong PHC, không tạo hash mới để so |
| Read replica đã đồng bộ | Kết quả verify như primary cho cùng record |
| Reset commit tại primary, replica còn `H_old` | Password cũ **không** tạo full session trái với policy |
| Reset commit, replica chưa có `H_new` | Password mới không bị báo sai một cách bí ẩn nếu có đường authoritative |
| Reset token được gửi hai lần đồng thời từ hai node | Chỉ một lần tiêu thụ thành công; không reset hai lần |
| Hai login cùng rehash record cũ | CAS chỉ cho commit đúng trạng thái, không cập nhật mù |
| Rehash đua với reset | Rehash không ghi đè hash mới từ reset |
| Reset đua với session issuance | Session dựa trên version cũ bị từ chối/thu hồi theo contract |
| Node có read-only DB role thử UPDATE | Thất bại; xử lý tách writer, không bỏ qua kiểm soát |
| Replica failover nhưng thiếu transaction reset | Không tự cấp quyền cũ; RPO/reconciliation được kiểm tra |
| Primary tạm không sẵn sàng cho version gate | Không cấp full session chỉ từ stale replica |
| Redis rate limiter outage | Không cho vô hạn KDF theo fail-open |
| MFA factor bị xóa ở writer, replica chưa cập nhật | Không chấp nhận factor đã bị thu hồi |
| Recovery code đã dùng nhưng replica còn bản cũ | Không thể sử dụng lần nữa |
| Bcrypt password vượt 72 byte trên record legacy | Xử lý theo profile đã xác định, không rehash bừa |
| Unicode `é` dạng composed/decomposed | Byte đúng policy record, không khác giữa node |
| PBKDF2 iterations hoặc scrypt N/r/p cực lớn | Reject trước KDF, không cạn CPU/RAM |
| Replica bị cấp quyền cho analytics role | Dashboard không thể đọc raw credential khi không cần |
| CDC snapshot/backup có password hash | Quyền, mã hóa và retention được kiểm soát |
| Password reset ngay trước failover | Kiểm tra không lùi credential version theo cam kết |
| JWT đã phát trước reset | Enforcement revocation/version theo chính sách, không tin chữ ký đơn thuần |

### Cách tổ chức thử nghiệm

1. Tạo **hai tài khoản giả**, dùng mật khẩu ngẫu nhiên test riêng, không dùng tài khoản production.
2. Cấu hình **replication lag có kiểm soát** hoặc một fake/stub replica trả phiên bản cũ.
3. Tạo reset/change tại writer và đồng thời gửi login bằng **password cũ/mới** tới các auth node.
4. Assert **không có session được cấp trái policy**; nếu hệ thống trả lỗi tạm thời, kiểm tra đúng nhánh.
5. Thử rehash, lockout, OTP/recovery token consume, session revocation và failover.
6. Đo KDF concurrency/RSS dưới tải, tránh biến test thành DoS tới hệ thống thật.
7. Kiểm tra log, metric và backup test **không chứa plaintext/token/pepper**.

**Một unit test chứng minh `bcrypt.checkpw()` hoặc `argon2.verify()` trả True không đủ.** Cần test **thời điểm đọc record, phiên bản credential và giao dịch cấp quyền**, vì sai sót thường nằm ngoài phép mật mã.

## 20. Tình huống thực hành: “Đã đổi mật khẩu nhưng password cũ vẫn vào được”

**Bối cảnh giả định:** một dịch vụ SaaS có một primary PostgreSQL và ba read replicas đặt ở những vùng khác nhau. Nhóm backend chọn Argon2id `m=65536 KiB, t=3, p=1` cho password mới; một số tài khoản legacy vẫn có bcrypt/PBKDF2. Toàn bộ login chạy:

```text
GET account credential from nearest read replica
    -> Verify password with stored hash
    -> Issue JWT access token for 60 minutes
    -> Log "login success"
```

Đổi mật khẩu chạy:

```text
Verify current password / recovery token
    -> UPDATE primary password_hash = H_new
    -> Send "Your password has been changed"
```

Không có `credential_version`, API chỉ kiểm tra chữ ký và thời hạn JWT; rehash sau login dùng `UPDATE` vô điều kiện vào primary.

### Diễn biến

1. Chủ tài khoản nghi ngờ mật khẩu bị lộ, lập tức đặt lại password. Primary commit `H_new`, email thông báo đã gửi.
2. Replica ở vùng B trễ 20 giây, vẫn giữ `H_old`.
3. Người biết password cũ đăng nhập qua vùng B. Server verify đúng `H_old` bằng Argon2id và cấp JWT 60 phút.
4. Sau vài giây replica bắt kịp, nhưng JWT đã phát vẫn được API chấp nhận tới khi hết hạn.
5. Một login hợp lệ khác gặp record legacy và rehash từ `H_old` rồi ghi vào primary **sau khi reset**, vô tình ghi đè `H_new`.
6. Nhóm hỗ trợ chỉ nhìn metric `db_replica_lag_seconds` trung bình rất nhỏ và kết luận “không thể có vấn đề bảo mật”.

### Phân tích đúng nguyên nhân

| Hiện tượng | Sai sót chính | Không phải nguyên nhân |
| --- | --- | --- |
| Password cũ match sau reset | Đọc replica chứa **credential stale** | Argon2id “tính sai hash” |
| JWT tiếp tục dùng sau replica bắt kịp | Không kiểm soát **credential version/session revocation** | Salt ngẫu nhiên của password hash |
| Rehash ghi đè mật khẩu mới | Thiếu **CAS** và transaction version | Sử dụng bcrypt/PBKDF2 legacy tự thân |
| Metric lag trung bình thấp nhưng có lỗ hổng | Không đo **transaction-specific freshness** | Thiếu thêm thời gian `sleep()` cố định |
| Analytics replica cũng giữ password hash | Tối thiểu hóa dữ liệu/phân quyền chưa tốt | Không dùng TLS giữa browser và server |

**Điểm then chốt:** cả Argon2id và salt đều hoạt động đúng. Rủi ro xuất hiện vì hệ thống **dùng dữ liệu lỗi thời để cấp quyền** và không kiểm tra trạng thái thu hồi của phiên.

### Kế hoạch cải tiến theo mức ưu tiên

**Bước 1 — Đóng cửa sổ chấp nhận password cũ.** Đưa credential reads của login về nguồn có thẩm quyền hoặc yêu cầu freshness gate có thể xác nhận **record vừa verify vẫn còn hợp lệ** trước khi tạo phiên.

**Bước 2 — Kiểm soát transaction lúc phát session.** Verify KDF ngoài transaction nặng, recheck record/credential version bằng transaction ngắn khi xác nhận password step, và dùng quy tắc thu hồi phiên sau reset. Nếu JWT tự chứa, chọn cơ chế revocation/version check hoặc TTL/quy tắc phù hợp rủi ro; không hứa thu hồi tức thì khi thực tế chỉ chờ JWT hết hạn.

**Bước 3 — Chặn rehash race.** Mọi password reset/change tăng `password_record_version` và `credential_version` theo policy. Rehash dùng `WHERE password_record_version=:old` và kiểm tra row count; nếu conflict, không ghi đè hash mới.

**Bước 4 — Chống lạm dụng login.** Rate limit phân tán trước KDF, hạn chế Argon2id in-flight/RAM, MFA/passkey và phản hồi không lộ sự tồn tại tài khoản.

**Bước 5 — Tách dữ liệu và quyền DB.** Auth reader chỉ được đọc credential khi cần; report/BI nhận thống kê đã loại bỏ raw hash; replica, WAL, CDC và backup có quyền/mã hóa/retention phù hợp. Pepper nếu có nằm trong KMS/HSM, không trong replica.

**Bước 6 — Đo kết quả đúng.** Test với replica lag chủ động, reset và login đồng thời, failover, JWT còn hạn, KMS/Redis outage, Unicode/legacy cost. Ghi metric `stale_credential_rejected` và `session_old_version_denied` để nhìn **an toàn thực tế**, không chỉ độ trễ trung bình của replication.

### Câu hỏi phân tích tình huống

1. Nếu replica bắt kịp sau 20 giây nhưng JWT có TTL 60 phút, mức phơi lộ tiềm năng kéo dài bao lâu?
2. Tăng `memory_cost` Argon2id có giải quyết được việc password cũ vẫn được chấp nhận từ replica không?
3. Điều kiện nào phải kiểm tra khi login rehash cạnh tranh với reset?
4. Tại sao một read-only DB role không chứng minh truy vấn credential là đủ mới?
5. Có thể cho reporting đọc metadata `hash_policy_id` mà không đọc `password_hash` không?
6. Khi primary outage, ứng dụng nên làm gì nếu không kiểm chứng được việc credential mới nhất đã bị thu hồi?

## 21. Những ngộ nhận phổ biến

**“Replica read-only nên an toàn hơn cho login.”** Nó có thể giảm quyền ghi, nhưng **không bảo đảm dữ liệu mới nhất**, và vẫn có thể làm lộ password hash cho người chiếm quyền SELECT.

**“Nếu replica lag chỉ vài mili-giây thì password cũ không bao giờ được chấp nhận.”** Không. Dù cửa sổ nhỏ, reset có thể xảy ra đúng lúc; còn failover/partition có thể gây trễ hoặc mất cập nhật lớn hơn.

**“KDF verify True nghĩa là user hiện tại chắc chắn được quyền login.”** Không. Nó chỉ cho biết ứng viên khớp **record được cung cấp**; phải kiểm tra trạng thái account, MFA, credential version và revocation.

**“Tất cả password hash phải ở primary vì replica không hash được.”** Không. KDF có thể chạy ở auth service từ record đọc được; vấn đề chính là **tính đúng đắn của record và quyết định cấp quyền**, không phải replica thiếu khả năng tính hash.

**“Read replica không có quyền UPDATE nên app khỏi phải nghĩ tới rehash.”** Không. Rehash là thay đổi lưu trữ hợp lệ sau verify; phải gửi conditional update tới writer hoặc hoãn theo policy.

**“Thay default KDF trên server sẽ tự tăng cost hash ở replica.”** Không. Cost cũ nằm trong password record; chỉ rehash sau verify đúng hoặc đặt lại mật khẩu mới tạo record cost mới.

**“Replica chứa hash khác là do salt mỗi node khác nhau.”** Không nhất thiết. Salt riêng làm **các lần tạo hash mới khác nhau**; một replica của cùng record phải phản ánh bản ghi tương ứng theo replication, trừ khi nó đang ở version cũ.

**“Pepper là salt và có thể replicate chung trong DB.”** Sai. Salt thường không bí mật; pepper là secret nên quản lý riêng và giới hạn quyền.

**“Chỉ cần `credential_version` trong JWT là đã thu hồi tức thì.”** Không. Nếu API không kiểm tra version hiện hành hoặc chỉ dùng bản cache stale, JWT cũ vẫn có thể được chấp nhận.

**“Đọc primary một lần ở đầu login loại mọi race với reset.”** Không. Reset vẫn có thể xảy ra sau read, trước khi cấp session; cần transaction/version/revocation contract.

**“CAS conflict là mật khẩu không hợp lệ.”** Không. Mật khẩu có thể đã match record trước đó; CAS conflict chỉ cho biết record đã thay đổi trong lúc xử lý, nên không được ghi đè.

**“Sao lưu replica là ít nhạy cảm hơn sao lưu primary.”** Không. Snapshot có password hash và metadata có thể hỗ trợ tấn công offline tương tự.

**“Rate limiting trên replica bằng `failed_attempts` là global.”** Không. Bản sao có thể đọc counter lỗi thời, nhiều node cấp thừa lượt thử.

**“Đổi password sẽ tự vô hiệu hóa token do hệ thống đã ký.”** Không. Token tự chứa có thể còn hợp lệ trừ khi có TTL/revocation/version enforcement phù hợp.

**“Replication synchronous luôn bảo đảm mọi SELECT ở mọi node tuyến tính hóa.”** Không thể khẳng định chung; phụ thuộc consistency semantics của topology, read routing, transaction isolation và failover.

**“Bỏ qua MFA khi writer/KMS lỗi là cách duy trì dịch vụ.”** Không. Nếu bằng chứng cần thiết không thể xác minh, phải xử lý lỗi an toàn thay vì hạ mức xác thực.

## 22. Checklist thiết kế và câu hỏi tự kiểm tra

### Checklist trước khi dùng replica cho password authentication

- [ ] Đã phân biệt **primary/writer**, read replica, DB read-only role và authoritative credential state?
- [ ] Mô tả được **replication mode, lag, commit/ack semantics, RPO/RTO và failover** của topology?
- [ ] Xác định được hành động nào **không chịu được stale read**: login sau reset, disable account, MFA recovery, revoke session?
- [ ] Login dùng **authoritative read hoặc freshness/revocation gate đủ mạnh**, không chỉ dựa vào TTL/lag trung bình?
- [ ] Thiết kế chống **TOCTOU giữa password verify và session issuance**, cả khi đọc primary?
- [ ] Session được gắn và/hoặc kiểm tra `credential_version`/revocation theo cam kết thu hồi đã công bố?
- [ ] Password record có scheme/version, salt/cost/tag, text profile, hash policy và record/credential versions phù hợp?
- [ ] KDF dùng salt/cost của **stored record**, không tạo salt mới để verify; bản ghi mới có salt CSPRNG riêng?
- [ ] Tham số Argon2id, bcrypt, scrypt, PBKDF2 từ record được validate trước phép KDF?
- [ ] Bcrypt legacy 72 **byte** và Unicode normalization được xử lý theo profile, không cắt hoặc đổi byte tùy tiện?
- [ ] Rehash chỉ sau verify thành công, gửi **encoded hash mới** tới writer bằng CAS; không giữ plaintext trong queue?
- [ ] Reset/change credential tăng version đúng và không bị rehash cũ ghi đè?
- [ ] Rate limiting, lockout, OTP/recovery token one-time dùng bộ đếm/transaction đủ nhất quán, không chỉ replica stale?
- [ ] Pepper/KMS được quản lý độc lập khỏi database và có quyền truy cập đúng trên các auth node?
- [ ] Read-only role áp dụng least privilege, analytics/reporting không có quyền đọc raw hash khi không cần?
- [ ] Replica, WAL/binlog, CDC, snapshot, backup và log collector được bảo vệ như tài sản chứa credential?
- [ ] Có degraded/fail policy khi primary, replica, rate limiter hoặc KMS không khả dụng; không cấp quyền vì bypass?
- [ ] Khi failover, đã kiểm thử mất transaction, version regression, fencing và stale credential?
- [ ] Có monitor replica lag **và** stale credential/session-version rejects, CAS conflict, audit commit?
- [ ] Đã kiểm thử concurrent reset/login/MFA, JWT còn hạn, read replicas trễ và multi-region partition?

### Câu hỏi tự kiểm tra

1. Sự khác nhau giữa một kết nối DB có quyền read-only và một read replica là gì?
2. Vì sao đọc password hash từ replica có thể chấp nhận **mật khẩu cũ** ngay sau reset?
3. Tại sao password hash Argon2id đúng và salt CSPRNG không tự khắc phục lỗi stale read?
4. Một xác minh KDF thành công chứng minh điều gì và **không chứng minh** điều gì về quyền hiện tại?
5. Trong những trường hợp nào báo cáo/thống kê có thể dùng replica mà không cần authoritative read?
6. Tại sao tăng `failed_attempts` qua replica không bảo đảm giới hạn số lượt thử trên toàn cluster?
7. Vì sao cần CAS khi login rehash đồng thời với password reset?
8. `password_record_version` và `credential_version` nên phục vụ những mục tiêu khác nhau nào?
9. Đọc primary lúc đầu login có loại bỏ mọi race với reset trước khi cấp JWT không?
10. Với access token tự chứa, cần thêm cơ chế gì nếu muốn thu hồi quyền ngay sau password reset?
11. Token reset/recovery code one-time cần được kiểm tra và tiêu thụ ở nguồn dữ liệu nào? Vì sao?
12. Khi một read replica được promote nhưng thiếu transaction reset đã commit, rủi ro bảo mật là gì?
13. “Synchronous replication” có phải tự động bảo đảm mọi read ở mọi replica đều linearizable không?
14. Tại sao việc có nhiều bản sao password hash làm tăng phạm vi cần bảo vệ trước offline cracking?
15. Read-only DB role có thể đọc được toàn bộ `password_hash` thì nguy cơ gì vẫn còn?
16. Tại sao pepper không nên được nhân bản trong DB cùng salt và encoded hash?
17. Nếu primary không khả dụng để xác nhận credential version, có nên chỉ dựa trên stale replica để cấp full session admin không?
18. Khi KDF verifier chạy trên auth service, nó cần những metadata nào từ password record cũ?
19. Những test nào cần thực hiện để chứng minh password cũ không tạo session khi replica bị lag chủ động?
20. Trong tình huống JWT TTL 60 phút và replica stale 20 giây, vì sao hậu quả có thể kéo dài hơn 20 giây?

**Ghi nhớ:** **read replica là bản sao dữ liệu, không phải bằng chứng credential hiện hành.** Password hashing bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2** với salt CSPRNG riêng và cost phù hợp bảo vệ trước dò đoán ngoại tuyến; nó **không** tự ngăn password cũ được chấp nhận từ bản ghi lỗi thời. Khi dùng replica/read-only trong hệ thống xác thực, hãy chọn **consistency contract rõ ràng**, xác minh và thu hồi session theo credential version, kiểm soát CAS khi rehash/reset, bảo vệ token one-time bằng giao dịch nguyên tử, giới hạn quyền truy cập mọi bản sao hash và kiểm thử failover/replication lag. Kết hợp rate limiting, MFA/passkey, audit và xử lý lỗi an toàn để bảo vệ toàn bộ vòng đời đăng nhập.
