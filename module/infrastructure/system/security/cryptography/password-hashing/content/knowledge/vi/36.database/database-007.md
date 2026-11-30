# Migration schema cho cơ sở dữ liệu lưu password verifier

## 1. Vì sao thay đổi schema mật khẩu khó hơn thêm một cột?

**Migration schema** là quá trình thay đổi cấu trúc dữ liệu lưu trữ — bảng, cột, constraint, index, format và quan hệ — theo lộ trình cho phép ứng dụng **đọc, ghi và xác minh đúng** trong lúc nhiều phiên bản code cùng chạy. Khi dữ liệu được thay đổi là **password verifier**, một migration thiếu kiểm soát có thể gây ra hậu quả lớn hơn lỗi truy vấn thông thường: người dùng mất khả năng đăng nhập, mật khẩu vừa được reset bị khôi phục, hash bị ghi xuống thuật toán yếu, hoặc dữ liệu mật mã bị sao chép vào log, backup không an toàn.

Bài **“Migration schema”** thuộc chương **Database** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu module là nắm cách lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2** và thực hành salt, cost, nâng cấp hash, bảo vệ luồng đăng nhập.

Giả sử một bảng ban đầu chỉ có cột:

```text
users(id, email, password_hash)
```

Một vài tài khoản lưu bcrypt, một số bản ghi lâu đời hơn là PBKDF2 với cost ở cột khác. Thiết kế mới muốn lưu encoded verifier tự mô tả, có `verifier_format`, `policy_version`, `verifier_revision` và `credential_epoch`. Nếu xóa `password_hash` trước khi các phiên bản Auth API cũ được dừng, hệ thống có thể mất khả năng xác minh. Nếu ứng dụng copy mọi hash cũ sang một cột có tên `argon2id_hash` và coi chúng đã được nâng cấp, đó là **sai về mật mã**.

> **Nguyên tắc:** Migration schema có thể **di chuyển nguyên vẹn password verifier cũ và metadata của nó**, nhưng **không thể tự biến bcrypt/PBKDF2 thành Argon2id của mật khẩu gốc** khi không biết mật khẩu rõ. Chuyển thuật toán cần verify một mật khẩu được cung cấp hợp lệ rồi rehash, hoặc reset/đặt mật khẩu mới qua quy trình đã xác minh quyền.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **schema migration**, **format migration**, **algorithm migration** và **password rotation/reset**.
2. Thiết kế schema giữ được thuật toán, salt, tham số KDF, digest, phiên bản chính sách, phiên bản pepper và trạng thái credential.
3. Thực hiện chuỗi **expand → backfill → switch → contract** để tránh downtime và hỗ trợ rolling deploy.
4. Viết migration SQL có thể chạy theo batch, kiểm soát khóa/transaction và **không đưa password/verifier vào log**.
5. Áp dụng **single-writer policy**, **CAS**, phiên bản credential và transaction khi login/rehash/change/reset.
6. Đánh giá dữ liệu password history, backup, replica, cache và sự khác biệt giữa các service.
7. Thiết kế rollback/recovery **không tái kích hoạt mật khẩu cũ** hoặc hạ chuẩn KDF.
8. Lập test matrix, metric, điều kiện go/no-go và runbook migration có bằng chứng.

## 2. Bốn loại migration không thể đánh đồng

| Loại | Ví dụ | Có cần mật khẩu rõ để làm? | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Schema** | Thêm cột `verifier_format`, `credential_epoch` | **Không**, nếu chỉ thêm/đổi cấu trúc | Phải tương thích với phiên bản service đang chạy |
| **Format** | Chuyển một record PBKDF2 có trường rời rạc sang chuỗi tự mô tả **vẫn cùng PBKDF2, salt, cost, digest** | Có thể **không**, nếu tái biểu diễn chính xác mọi metadata | Parser/encoding/PRF/dklen phải bảo toàn; không phát sinh password mới |
| **Algorithm/KDF** | bcrypt → Argon2id, hoặc PBKDF2 cost cũ → cost mới | **Có** mật khẩu ứng viên đã verify hoặc mật khẩu mới qua reset | Phải sinh salt mới và KDF lại; không hash hash cũ |
| **Credential rotation** | Người dùng đổi/reset mật khẩu từ P1 sang P2 | **Có** mật khẩu mới từ quy trình được ủy quyền | Cần epoch, history, token/session revocation và audit |

Điểm dễ nhầm: một migration SQL thay `verifier_format='argon2id'` cho mọi record **không** nâng được bcrypt thành Argon2id. Nó chỉ dán **nhãn sai** lên dữ liệu và có thể làm đăng nhập thất bại. Tương tự, đổi `iterations=200000` thành `iterations=600000` trong cột mà không tính lại PBKDF2 làm verifier không còn khớp với password.

### 2.1. Phân biệt password verifier với mật khẩu

Một **verifier** dùng để xác minh ứng viên và thường lưu được:

- Tên thuật toán/variant: Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC-SHA-256.
- **Salt** ngẫu nhiên riêng cho verifier: thường **không bí mật**.
- **Work factor**: Argon2id `m/t/p`; bcrypt cost; scrypt `N/r/p`; PBKDF2 iterations và PRF.
- Digest/derived key và format/encoding chuẩn.
- Nếu hệ thống dùng **pepper**: tham chiếu key version/scheme, **không** lưu key material cạnh verifier.

Verifier **vẫn là dữ liệu nhạy cảm**: khi bị trích xuất, đối phương có thể thử mật khẩu ngoại tuyến. Vì vậy migration không nên xuất password hash đầy đủ ra log, metrics, issue tracker hoặc hệ thống ETL rộng quyền, dù chuỗi hash không phải plaintext.

### 2.2. Không phải mọi trường `password_hash` đều có cùng format

| Dữ liệu đang lưu | Ví dụ cấu trúc | Cần chú ý khi chuyển schema |
| --- | --- | --- |
| Argon2id PHC | `$argon2id$v=19$m=...,t=...,p=...$salt$digest` | Metadata thuật toán/cost đã ở trong chuỗi |
| bcrypt modular crypt | `$2b$12$...` | Prefix/cost/salt được mã hóa; behavior legacy giới hạn 72 byte tùy thư viện |
| PBKDF2 tùy biến | `pbkdf2-sha256$iterations$salt$key` | Đây là **format minh họa**; tổ chức có thể có format khác |
| scrypt tùy biến | `scrypt$N$r$p$salt$key` | Cần biết encoding và giới hạn RAM/CPU |
| Hash nhanh legacy | SHA-1/MD5 trực tiếp, có thể thiếu salt | Rủi ro dò đoán cao; cần kế hoạch đóng và reset sớm |

**Không suy đoán algorithm chỉ từ chiều dài một chuỗi hex**. Một migration nên dựa vào **nguồn metadata đáng tin, schema legacy đã tài liệu hóa và test vectors**. Bản ghi không phân loại được phải vào nhóm `UNKNOWN/REQUIRES_RECOVERY`, không thử ngẫu nhiên nhiều thuật toán.

## 3. Đặc điểm bất biến của schema đích

Trước khi viết DDL, nên mô tả những điều **phải luôn đúng**:

1. **Không lưu plaintext password** ở bảng mới, bảng tạm, dead-letter queue, audit hay file migration.
2. **Mỗi tài khoản có đúng một current password credential có authority**, hoặc password login được vô hiệu hóa rõ ràng; không có hai cột hiện hành tự cạnh tranh.
3. Verifier **đủ metadata để verify chính xác** với thuật toán, salt và cost đã dùng.
4. Chỉ thư viện/adapter và **algorithm allowlist** được phê duyệt mới được xử lý format; client không được chọn kiểu hash.
5. **Mọi writer** chỉ tạo format và cost theo policy hiện hành, không ghi lại bcrypt/PBKDF2 yếu vì rollout chậm.
6. Rehash sau `MATCH` được ghi **có điều kiện** theo snapshot/version; không phục hồi mật khẩu cũ sau reset đồng thời.
7. **Thay đổi mật khẩu** và **chỉ thay biểu diễn hash** là hai sự kiện khác nhau về thu hồi phiên.
8. Luồng reset token, password history và sự kiện thu hồi phiên phải có **ranh giới giao dịch** được thiết kế rõ.
9. Một service reader không hiểu format mới **không được phép nhận tài khoản đã ghi format mới**.
10. Những dữ liệu lưu cũ, bản sao lưu, DR và history phải có **retention/recovery** riêng, không được coi đã biến mất khi drop column.

### 3.1. Một authority không có nghĩa một bảng duy nhất

Có thể đặt password verifier trong `users`, `account_credentials` hoặc kho credential tách biệt. Điều quan trọng là xác định rõ service/bảng nào **có quyền quyết định current verifier** và transaction nào làm thay đổi nó.

Nếu hệ thống hỗ trợ **passkeys, SSO và password**, không nên bắt mọi user row có password hash `NOT NULL`. Tài khoản không có password credential là trạng thái hợp lệ, và schema/constraint phải mô tả chính xác điều đó.

## 4. Ví dụ thiết kế schema trước và sau

Một schema legacy minh họa trong PostgreSQL:

```sql
-- SCHEMA GIẢ ĐỊNH TRƯỚC MIGRATION
CREATE TABLE account_credentials (
    user_id BIGINT PRIMARY KEY,
    legacy_hash TEXT,
    legacy_scheme TEXT,
    password_login_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    password_changed_at TIMESTAMPTZ
);
```

Đây là **mô hình mô phỏng** để giải thích, không phải khuyến nghị dùng bảng legacy này khi thiết kế mới. Bản ghi `legacy_hash` có thể chứa bcrypt string, PBKDF2 verifier riêng hoặc dữ liệu khác; `legacy_scheme` là nguồn phân loại được lưu bởi hệ thống, **phải được kiểm tra tính đúng đắn** trước khi dựa vào.

Schema đích có các trường sau:

| Field | Loại dữ liệu gợi ý | Ý nghĩa |
| --- | --- | --- |
| `user_id` | BIGINT/UUID | Định danh tài khoản trong nội bộ, khóa chính |
| `password_login_enabled` | BOOLEAN | Tài khoản có cho dùng password login hay không |
| `encoded_verifier` | TEXT | Verifier duy nhất, chứa hoặc đi kèm đầy đủ metadata cần verify |
| `verifier_format` | TEXT/VARCHAR | ID format do server xác định, gồm variant/version |
| `hash_policy_version` | TEXT | Phiên bản policy được dùng khi ghi verifier |
| `pepper_scheme_version` | TEXT nullable | Tham chiếu scheme/khóa pepper; **không** phải key material |
| `verifier_revision` | BIGINT | CAS và phát hiện ghi đồng thời vào verifier |
| `credential_epoch` | BIGINT | Phiên bản quyền xác thực dùng cho revocation/session policy |
| `password_changed_at` | TIMESTAMPTZ | Lần đặt/đổi/reset mật khẩu, không tự cập nhật khi chỉ rehash |
| `last_rehashed_at` | TIMESTAMPTZ | Lần đổi biểu diễn/cost của cùng mật khẩu |

### 4.1. Vì sao cần `verifier_revision` và `credential_epoch` riêng?

- **`verifier_revision`** tăng khi current verifier được ghi lại, gồm rehash sau login và đổi/reset mật khẩu. Đây là điều kiện **CAS** để tránh ghi đè.
- **`credential_epoch`** tăng khi trạng thái cho phép đăng nhập bằng credential **thực sự thay đổi** — ví dụ password change/reset/vô hiệu password login — theo policy của hệ thống. Phiên/token có thể gắn epoch để áp dụng revocation.

Một lần rehash bcrypt → Argon2id **cùng mật khẩu** thường chỉ cần tăng revision, **không cần** tăng epoch/hủy tất cả phiên. Một lần reset P1 → P2 có thể vẫn dùng Argon2id nhưng phải làm epoch tăng để phiên được đánh giá đúng theo chính sách thu hồi. Các hệ thống khác có thể đặt tên counter khác; invariant mới là điều cần giữ.

### 4.2. Salt và cost nằm ở đâu?

**Argon2id PHC** và bcrypt modular crypt thường lưu cost/salt trong encoded verifier. Với PBKDF2/scrypt tự định nghĩa, metadata có thể là **các cột riêng** hoặc một encoded string có version; chỉ cần một contract rõ ràng.

Không tách salt ra rồi **loại bỏ** nó khỏi cả record và string. Không để parser chỉ dựa vào default `cost` của service vì default có thể thay đổi giữa lần tạo và lần verify.

## 5. Quy trình zero-downtime: expand → backfill → switch → contract

Không nên chạy một lệnh `ALTER TABLE DROP COLUMN legacy_hash` rồi deploy Auth API mới. Một thay đổi an toàn hơn chia thành các pha:

```mermaid
flowchart TD
    A["Đánh giá schema, dữ liệu và mọi reader/writer"] --> B["EXPAND: thêm cột mới nullable, reader tương thích"]
    B --> C["Deploy reader hiểu schema mới và format legacy"]
    C --> D{"Mọi reader/region/DR đã tương thích?"}
    D -- "Chưa" --> E["Không bật writer mới; kiểm tra coverage"]
    E --> D
    D -- "Rồi" --> F["SWITCH: writer chỉ ghi current schema + policy"]
    F --> G["BACKFILL metadata/legacy verifier có kiểm soát"]
    G --> H["Rehash-on-login hoặc reset để chuyển thuật toán"]
    H --> I["Inventory dữ liệu chưa chuyển và recovery"]
    I --> J{"Đủ điều kiện contract?"}
    J -- "Chưa" --> I
    J -- "Rồi" --> K["Cutoff legacy login, khóa write cũ"]
    K --> L["CONTRACT: validate constraints, gỡ cột/code cũ"]
    L --> M["Theo dõi backup/DR/history và ngăn regression"]
```

**Backfill và switch** có thể được sắp xếp khác nhau ở từng hệ thống, nhưng phải giữ bất biến: không có reader cũ không hiểu dữ liệu mới đang được phép xử lý credential mới, không có writer cũ tiếp tục ghi dữ liệu ở cột cũ sau khi đã chọn source of truth mới.

### 5.1. Pha EXPAND

**Mở rộng schema trước**, giữ các cột cũ và thêm metadata/cột mới theo cách ứng dụng cũ vẫn chạy được. Thử trên bản dữ liệu gần production về số lượng/kích thước, nhưng **không cần copy mật khẩu thật vào môi trường test**.

### 5.2. Pha BACKFILL

Chuyển **nguyên vẹn verifier cũ** và metadata đáng tin vào vị trí lưu mới; cập nhật các counter/version mặc định **theo semantics đã định nghĩa**. Không thực hiện một KDF “nâng cấp” trong SQL khi không có password rõ. Những record thiếu metadata phải được phân loại, không gán nhãn bừa.

### 5.3. Pha SWITCH

Tất cả writer đăng ký, đổi/reset, admin-recovery, import và batch **ghi format/policy hiện hành**. Auth reader chọn source of truth mới. Bất kỳ writer legacy nào sau mốc switch là **regression**.

### 5.4. Pha CONTRACT

Sau khi có bằng chứng reader/writer cũ đã rời traffic và dữ liệu được xử lý:

- Bật constraint phù hợp với mô hình password login hiện tại.
- Dừng legacy login sau khi hoàn thành kế hoạch recovery.
- Gỡ cột/adapter/dependency cũ khi không còn use case hợp lệ.
- Xác nhận hành vi backup restore/DR và retention; không nói “hash cũ đã biến mất” nếu backup/history còn giữ.

## 6. PostgreSQL: mở rộng schema theo hướng ít rủi ro

Các lệnh dưới đây là **SQL minh họa** cho PostgreSQL, **không phải script production hoàn chỉnh**. Tên bảng/cột, quyền, PostgreSQL version, lock timeout, replication và workload thật phải được kiểm tra trước khi áp dụng.

### 6.1. Thêm cột nullable

```sql
-- EXPAND: cho phép ứng dụng cũ chưa biết các cột mới vẫn chạy.
ALTER TABLE account_credentials
    ADD COLUMN IF NOT EXISTS encoded_verifier TEXT,
    ADD COLUMN IF NOT EXISTS verifier_format TEXT,
    ADD COLUMN IF NOT EXISTS hash_policy_version TEXT,
    ADD COLUMN IF NOT EXISTS pepper_scheme_version TEXT,
    ADD COLUMN IF NOT EXISTS verifier_revision BIGINT,
    ADD COLUMN IF NOT EXISTS credential_epoch BIGINT,
    ADD COLUMN IF NOT EXISTS last_rehashed_at TIMESTAMPTZ;
```

**Vì sao ban đầu nullable?** Những row cũ chưa được backfill; nếu thêm `NOT NULL` ngay có thể khiến DDL thất bại, khóa bảng lâu hoặc làm hỏng luồng ghi còn triển khai cũ. Sau khi backfill và kiểm chứng mới bổ sung constraint cần thiết.

**`IF NOT EXISTS` không xác minh cột đang tồn tại có đúng kiểu/semantics.** Nếu một môi trường có `verifier_revision TEXT` do drift, chỉ bỏ qua khi cột tồn tại không làm schema tương thích. Migration pipeline vẫn phải kiểm tra schema version/catalog và fail khi cấu trúc khác dự kiến.

### 6.2. Bổ sung ràng buộc dạng cặp

```sql
-- Đảm bảo verifier và format được thiết lập hoặc bỏ trống cùng nhau.
-- NOT VALID cho phép kiểm tra dữ liệu cũ riêng; constraint vẫn
-- được áp dụng cho INSERT/UPDATE mới theo semantics PostgreSQL.
ALTER TABLE account_credentials
ADD CONSTRAINT verifier_format_pair_ck
CHECK (
    (encoded_verifier IS NULL AND verifier_format IS NULL)
    OR
    (encoded_verifier IS NOT NULL AND verifier_format IS NOT NULL)
) NOT VALID;

-- Chạy VALIDATE ở một giai đoạn khác sau khi xem tác động lock/tải.
ALTER TABLE account_credentials
VALIDATE CONSTRAINT verifier_format_pair_ck;
```

Không nên bật `CHECK` yêu cầu mọi user phải có password nếu hệ thống cho phép SSO/passkey-only. Cần thêm kiểm tra phù hợp với `password_login_enabled`, trạng thái credential và dữ liệu thực tế.

**Lưu ý:** `NOT VALID` trên PostgreSQL cho phép hoãn quét xác minh **row tồn tại trước đó**, nhưng **không có nghĩa bỏ kiểm soát dữ liệu được ghi từ thời điểm constraint được thêm**. Một migration backfill phải luôn tạo cặp trường hợp lệ.

### 6.3. Khi nào đặt `NOT NULL`?

Chỉ khi hệ thống đã kiểm tra dữ liệu:

```sql
-- Kiểm tra trước, không phải một điều kiện Go/No-Go duy nhất.
SELECT COUNT(*) AS missing_format
FROM account_credentials
WHERE encoded_verifier IS NOT NULL
  AND verifier_format IS NULL;

SELECT COUNT(*) AS missing_current_password
FROM account_credentials
WHERE password_login_enabled
  AND (encoded_verifier IS NULL OR verifier_format IS NULL);
```

Nếu **mọi account đều bắt buộc** có verifier, có thể tiến tới `NOT NULL` cho các cột liên quan sau khi đã kiểm thử và tính đến lock/version. Nếu password login là tùy chọn, dùng **constraint có điều kiện** thay vì `encoded_verifier NOT NULL` cho mọi row.

```sql
-- Chỉ áp dụng sau khi mọi account bật password login đã được backfill.
ALTER TABLE account_credentials
ADD CONSTRAINT password_login_requires_verifier_ck
CHECK (
    NOT password_login_enabled
    OR (encoded_verifier IS NOT NULL AND verifier_format IS NOT NULL)
) NOT VALID;

-- Dùng riêng bước để validate sau khi inventory dữ liệu đạt.
ALTER TABLE account_credentials
VALIDATE CONSTRAINT password_login_requires_verifier_ck;
```

Phải quyết định trạng thái khi **tạm vô hiệu hóa** password login, xóa password credential và bật lại. Constraint chỉ kiểm tra hình dạng bản ghi, không tự chứng minh verifier đúng thuật toán, cost hoặc quyền.

## 7. Backfill không có plaintext: sao chép verifier, không “rehash”

Trong hệ thống legacy, thường đã có dữ liệu:

```text
user_id = 17
legacy_scheme = "bcrypt-2b-legacy"
legacy_hash = "$2b$12$..."  # Đây là placeholder minh họa.
```

Migration schema có thể chuyển **string verifier nguyên vẹn** vào `encoded_verifier` và điền `verifier_format='bcrypt-2b-legacy'`. Sau đó, adapter mới phải **verify bằng bcrypt** cho tới khi một password ứng viên hợp lệ được cung cấp và có điều kiện nâng cấp.

### 7.1. Backfill theo batch và row lock

```sql
-- SQL PostgreSQL MINH HỌA trong một transaction mỗi batch.
-- legacy_scheme phải đến từ metadata đã kiểm chứng, không phải
-- nội dung do user/client gửi và không được đoán từ length hash.
WITH batch AS (
    SELECT user_id
    FROM account_credentials
    WHERE encoded_verifier IS NULL
      AND legacy_hash IS NOT NULL
      AND legacy_scheme IN ('bcrypt-2b-legacy', 'pbkdf2-sha256-v1')
    ORDER BY user_id
    FOR UPDATE SKIP LOCKED
    LIMIT 500
)
UPDATE account_credentials AS c
SET encoded_verifier = c.legacy_hash,
    verifier_format = c.legacy_scheme,
    verifier_revision = COALESCE(c.verifier_revision, 1),
    credential_epoch = COALESCE(c.credential_epoch, 1),
    hash_policy_version = COALESCE(
        c.hash_policy_version, 'legacy-import-v1'
    )
FROM batch
WHERE c.user_id = batch.user_id
  AND c.encoded_verifier IS NULL
RETURNING c.user_id;
```

**Đây không phải chương trình hoàn chỉnh**: không có scheduler, throttling, metrics, xử lý ngoại lệ, phân quyền hay xác minh bản ghi. Mục đích của `LIMIT` và `SKIP LOCKED` là cho thấy cách xử lý các batch nhỏ, hạn chế giữ lock lâu và cho phép worker tránh chờ những hàng đang bị xử lý — **không bảo đảm tuyệt đối không có lock/tác động hiệu năng**.

**Quan trọng về tính đúng đắn:**

1. `COALESCE(..., 1)` chỉ là **mốc khởi tạo minh họa** nếu hệ thống chưa từng có counter. Nếu có revision/epoch thực ở kho cũ, phải **giữ phiên bản đúng**, không đặt lại thấp hơn rồi làm sống lại credential/session.
2. Nguồn `legacy_scheme` phải đúng với **thuật toán, pre-hash, salt, encoding và cost** của dữ liệu. Nếu metadata chưa đáng tin, cần một pha phân loại được kiểm toán.
3. Khi có **write đồng thời**, thiết kế phải bảo đảm người dùng đổi/reset không bị job copy legacy **ghi đè** bằng snapshot cũ. Row lock + điều kiện `encoded_verifier IS NULL` là một lớp; còn phải khóa các **writer cũ** và có CAS/transaction ở application.
4. Không in ra `legacy_hash` hoặc `encoded_verifier` trong `RETURNING`, job logs hoặc report. Trong ví dụ chỉ trả `user_id`, bản ghi sản xuất phải có giới hạn quyền truy cập ID.
5. Nếu job chết giữa chừng, chạy lại batch cần **idempotent**. Không dùng “đã xử lý 500 rows” để suy ra transaction đã commit thành công.
6. Không chạy batch quá mạnh làm tăng replica lag, transaction bloat, WAL và latency login; phải đo tải.

### 7.2. Không backfill format bằng suy đoán tùy tiện

Một công cụ có thể đọc prefix `$2b$` và suy ra “bcrypt”. Điều đó đôi khi hữu ích **để kiểm tra**, nhưng chưa đủ nếu legacy pipeline đã **pre-hash**, pepper, normalize Unicode hay encode theo cách riêng. Cần xác nhận **scheme đầy đủ**, không chỉ primitive KDF.

Với row không phân loại được:

```text
unknown legacy format
    -> record lỗi phân loại nội bộ (không log raw hash)
    -> không tạo Argon2id giả
    -> không thử hàng loạt thuật toán yếu
    -> phân tích test vectors / migration metadata được cấp quyền
    -> nếu không thể verify an toàn: recovery/reset có xác minh
```

### 7.3. Backfill không thay thế rehash-on-login

Sau batch, có thể:

```text
encoded_verifier = "$2b$12$..."
verifier_format  = "bcrypt-2b-legacy"
```

Điều này là **schema mới, algorithm vẫn cũ**. Chỉ sau khi người dùng nhập mật khẩu đúng và adapter `bcrypt.checkpw` trả MATCH, service mới có thể:

```text
current_password_input + fresh_random_salt + approved_argon2id_policy
    -> new Argon2id verifier
    -> CAS update encoded_verifier / format / revision
```

Mật khẩu rõ **không được** gửi vào queue để chạy job rehash lâu sau request, trừ khi kiến trúc có phương pháp quản lý secret chuyên biệt đã được phê duyệt. Thực tế, rehash thường được làm trong một phạm vi xử lý tin cậy ngay khi candidate hợp lệ còn được cung cấp.

## 8. Dual-reader/single-writer và thời điểm chuyển nguồn sự thật

### 8.1. Reader trong giai đoạn chuyển tiếp

Một reader có thể hỗ trợ:

```text
if encoded_verifier is present:
    require verifier_format is present and valid
    verify with exact stored format, salt and cost
else if legacy_hash is present AND transition policy permits:
    verify with exact legacy scheme and bounded parameters
else:
    controlled ERROR / recovery
```

**Không fallback sang `legacy_hash` khi `encoded_verifier` có mặt nhưng malformed**. Nếu làm vậy, một lỗi ghi mới hoặc sự cố sửa dữ liệu có thể khiến mật khẩu **đã bị thay thế** vẫn tiếp tục được chấp nhận qua trường cũ.

Trường cũ chỉ là **đường tạm dành cho row chưa được chuyển cấu trúc**, và phải có mốc đóng rõ. Khi chuyển sang source of truth mới, nên loại đường đọc field cũ khỏi login và có biện pháp phát hiện rollback code.

### 8.2. Writer phải được chuyển đồng bộ

Để tránh **hai nguồn sự thật**, có hai cách kiểm soát phổ biến:

- **Credential writer API duy nhất:** chỉ một service được quyền ghi encoded verifier; admin/import/reset gọi API đó.
- **Nhiều writer có policy cưỡng chế tại DB/service:** mọi thao tác phải cùng format policy, schema và CAS, không writer nào được ghi `legacy_hash` khi đã switch.

**Không dùng dual-write theo kiểu “ghi cả hash mới và hash cũ” cho cùng một mật khẩu mới** như giải pháp mặc định: nó kéo dài việc giữ thuật toán yếu, có thể làm mật khẩu mới bị bảo vệ bởi hash kém mạnh trong cột cũ, và tạo nguy cơ các node đọc các giá trị khác nhau. Nếu kiến trúc có giai đoạn tương thích đặc biệt, cần chứng minh rõ threat model và thời hạn; ưu tiên **deploy reader mới trước khi phát hành writer format mới**.

### 8.3. Ma trận triển khai

| Reader/Writer | Chỉ hiểu cột legacy | Hiểu cả schema mới | Chỉ đọc schema mới |
| --- | --- | --- | --- |
| **Legacy writer còn active** | Bình thường trong hệ thống cũ | Chuyển tiếp có giới hạn, chưa đạt mục tiêu | **Không an toàn** nếu writer ghi vào cột đã bị bỏ |
| **Writer chỉ ghi schema mới nhưng verifier vẫn legacy format** | **Có thể lỗi** do old reader bỏ qua cột mới | Có thể hoạt động khi các reader tương thích | Phù hợp nếu new reader còn hỗ trợ legacy format |
| **Writer ghi Argon2id hiện hành** | **Không tương thích** | An toàn nếu mọi reader thật sự hiểu Argon2id | Trạng thái đích |

Sơ đồ nhấn mạnh sự khác biệt giữa **vị trí cột** và **định dạng KDF**. Có trường hợp reader biết Argon2id nhưng **không biết cột mới**, hoặc biết cột mới nhưng **chưa hiểu scheme Argon2id**. Cả hai đều phải được kiểm tra.

## 9. Rehash-on-login: cập nhật có điều kiện

Nếu account đang lưu bcrypt hợp lệ, luồng login cần:

1. Rate limit và giới hạn tài nguyên trước khi KDF.
2. Đọc current verifier từ **credential authority** với revision/epoch, không tin client.
3. Verify candidate bằng **bcrypt với salt/cost đã lưu**.
4. Nếu `MATCH`, kiểm tra policy có cho rehash sang Argon2id hiện hành không.
5. Tạo verifier mới với **salt mới**; kiểm tra version/revision đã đọc trước khi ghi.
6. Nếu CAS thất bại, **không ghi đè** và đánh giá lại trạng thái đăng nhập/session.
7. Hoàn tất MFA/account policy/session theo quy trình độc lập; MATCH chỉ là một yếu tố.

### 9.1. PostgreSQL CAS khi chuyển verifier

```sql
-- PSEUDOCODE SQL: new_verifier đã được tạo từ candidate MATCH.
UPDATE account_credentials
SET encoded_verifier = :new_argon2id_verifier,
    verifier_format = 'argon2id-phc-v19',
    hash_policy_version = :target_policy_version,
    verifier_revision = verifier_revision + 1,
    last_rehashed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision
  AND credential_epoch = :observed_epoch
  AND verifier_format = :observed_format;

-- 1 row: rehash thành công.
-- 0 row: conflict hoặc record thay đổi; KHÔNG retry ghi đè mù quáng.
-- Không tăng credential_epoch chỉ vì đổi format/cost cùng password.
```

**Không giữ transaction/row lock lâu trong lúc chạy Argon2id** nếu có thể thực hiện KDF ngoài transaction rồi CAS ngắn. Đồng thời phải giới hạn **RAM và số KDF đồng thời** vì một lần login có thể tốn **verify cũ + hash mới**.

### 9.2. Race mà CAS phải ngăn

```mermaid
sequenceDiagram
    participant A as Login/Rehash
    participant B as Password Reset
    participant DB as Credential DB
    A->>DB: Read verifier revision=12, epoch=5
    DB-->>A: Legacy bcrypt verifier
    Note over A: Verify candidate MATCH; tạo Argon2id
    B->>DB: Reset hợp lệ: revision=13, epoch=6
    DB-->>B: Commit OK
    A->>DB: CAS expected revision=12, epoch=5
    DB-->>A: 0 rows: conflict
    Note over A: Không phục hồi mật khẩu cũ
    A->>DB: Recheck credential_epoch/current state
    DB-->>A: epoch=6
    Note over A: Yêu cầu xác thực lại theo policy
```

Nếu chỉ chạy:

```sql
-- PHẢN VÍ DỤ — KHÔNG DÙNG:
UPDATE account_credentials
SET encoded_verifier = :new_hash
WHERE user_id = :user_id;
```

thì A có thể **khôi phục mật khẩu cũ** sau khi B reset thành công. Một lỗi race nhỏ trong migration có thể phá vỡ cam kết thu hồi credential và làm người dùng mất niềm tin.

## 10. Đổi/reset mật khẩu: transaction không giống rehash

**Rehash** thay đổi cách **biểu diễn một mật khẩu đã chứng minh đúng**. **Change/reset** tạo một credential mới theo quyền đã xác minh, có thể cần cập nhật history, token và session.

### 10.1. Ví dụ transaction khái niệm

```text
BEGIN TRANSACTION
    1. Lock hoặc CAS current credential và credential_epoch.
    2. Xác nhận quyền đổi/reset và reset token còn hợp lệ,
       chưa dùng, còn TTL; xác minh current password nếu policy yêu cầu.
    3. Kiểm tra candidate mới: length/blocklist/reuse theo policy,
       dùng verifier history đúng KDF scheme.
    4. Ghi Argon2id verifier mới + salt mới + format/policy version.
    5. Tăng verifier_revision và credential_epoch.
    6. Chuyển previous verifier vào password_history theo retention.
    7. Consume reset token trong cùng transactional boundary (nếu reset).
    8. Tạo outbox event cho session revocation và thông báo bảo mật.
COMMIT

SAU COMMIT
    - Consumer xử lý outbox idempotent, có retry/reconcile.
    - Chỉ công bố trạng thái thu hồi hoàn tất theo guarantee thực tế.
```

Đây là **thiết kế logic**, không phải khuyến nghị chạy KDF Argon2id **trong khi giữ database lock dài**. Có thể làm kiểm tra KDF đắt tiền ngoài transaction, rồi **revalidate** token, credential revision, state và các điều kiện có thể thay đổi trước commit. Không được coi kết quả kiểm tra trước transaction là đủ nếu đối tượng đã đổi trong lúc chờ.

### 10.2. SQL transaction tối giản có điều kiện

```sql
-- PSEUDOCODE SQL trong transaction có quyền được xác minh.
UPDATE account_credentials
SET encoded_verifier = :new_verifier,
    verifier_format = :new_format,
    hash_policy_version = :policy_version,
    verifier_revision = verifier_revision + 1,
    credential_epoch = credential_epoch + 1,
    password_changed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision;

-- Nếu updated rows != 1: rollback/revalidate; không
-- consume reset token, không phát session hoặc audit thành công.

-- Trong cùng transaction, quản lý:
-- previous verifier -> password_history
-- reset token -> consumed, với điều kiện unused/TTL hợp lệ
-- security_outbox -> event revocation/notification
-- COMMIT khi tất cả các bước bắt buộc thành công
```

**Chỉ phần SQL này không phải flow reset an toàn hoàn chỉnh**: cần kiểm soát token, reauthentication/MFA, điều kiện lịch sử, uniqueness, rollback nếu thiếu bước và chống account enumeration. Không phát email “đổi mật khẩu thành công” trước transaction commit.

### 10.3. Hai counter có ý nghĩa khác nhau

| Thao tác | verifier_revision | credential_epoch | Password history | Reset token |
| --- | --- | --- | --- | --- |
| Rehash bcrypt → Argon2id, cùng password | Tăng | Thường giữ | Không thêm mật khẩu mới chỉ vì rehash | Không liên quan |
| Tăng cost Argon2id | Tăng | Thường giữ | Không tạo lần đổi password mới | Không liên quan |
| User đổi password | Tăng | Tăng | Lưu verifier cũ theo policy | Không nhất thiết có |
| Reset bằng token hợp lệ | Tăng | Tăng | Lưu verifier cũ nếu policy yêu cầu | Consume **atomically** |
| Vô hiệu hóa password login | Có thể tăng | Tăng hoặc counter security-state riêng | Áp dụng retention | Thu hồi/giới hạn theo policy |

Đừng dùng `last_rehashed_at` thay `password_changed_at` khi thông báo ngày người dùng đổi password; một thao tác nâng cấp cost ở backend **không phải** hành vi người dùng đổi credential.

## 11. Schema password history và chống reuse

Nếu chính sách yêu cầu không dùng lại N mật khẩu trước, bảng `password_history` cũng phải đủ metadata để verify từng verifier theo thuật toán đã được dùng tại thời điểm tạo. Không lưu **SHA-256(password)** nhanh để so sánh reuse; không lưu plaintext.

### 11.1. Bảng minh họa

```sql
CREATE TABLE password_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    verifier_format TEXT NOT NULL,
    encoded_verifier TEXT NOT NULL,
    hash_policy_version TEXT,
    pepper_scheme_version TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Tùy schema/DB thực có thể thêm:
-- FOREIGN KEY user_id REFERENCES account_credentials(user_id)
-- index user_id, created_at DESC
-- retention/partitioning/cleanup theo chính sách
```

Trong production, **foreign key, phân quyền, index, retention và cascade** cần được thiết kế tương ứng với quy định dữ liệu. Đây là schema minh họa; không bắt mọi hệ thống phải có password history vì chính sách reuse có thể khác nhau và retention có rủi ro lưu nhiều verifier cũ.

### 11.2. Xác minh reuse qua nhiều format

Khi user đề xuất mật khẩu mới:

1. So với **current verifier** bằng đúng library verify.
2. Với N verifier history còn hiệu lực, dispatch theo **stored format**, salt, cost và pepper scheme tương ứng.
3. Nếu một verifier khớp, từ chối reuse theo policy và trả lỗi an toàn.
4. Nếu library không hỗ trợ hoặc KMS thiếu key, **không coi là “không trùng”**; xử lý `ERROR` với recovery/operational path.
5. Cân nhắc chi phí **N+1 lần KDF** và giới hạn concurrency để tránh DoS.

Sau khi current đã chuyển Argon2id, history có thể vẫn là bcrypt/PBKDF2. Tắt adapter legacy trong **login** không có nghĩa history tự không cần nữa. Cần quyết định rõ **history-only adapter** có thời hạn hoặc retention được phê duyệt, tránh bỏ qua reuse một cách âm thầm.

## 12. Index, constraint và hiệu năng migration

### 12.1. Không index mật khẩu hoặc raw verifier để “tối ưu login”

Login thường tìm tài khoản bằng **identifier đã chuẩn hóa và có index riêng**, sau đó lấy verifier theo primary key/user ID. Không cần index trên `encoded_verifier` hoặc plaintext password.

- Không tạo unique index cho hash như bằng chứng hai mật khẩu khác nhau: **salt riêng** khiến cùng password có verifier khác nhau.
- Không index prefix/digest để tìm “những ai có cùng password”.
- Không đưa verifier/pepper vào full-text index, materialized view hoặc hệ thống tìm kiếm.
- Nếu cần inventory nhanh theo `verifier_format`, cân nhắc index theo format/bucket **chỉ khi có lợi thực tế**; metrics có thể tổng hợp từ DB có quyền phù hợp.

### 12.2. DDL không phải luôn “online” chỉ vì một câu lệnh

Trong PostgreSQL, các thao tác schema có loại khóa và chi phí khác nhau:

- Thêm cột nullable thường nhẹ hơn rewrite toàn bộ bảng, nhưng **vẫn cần lock ngắn** và có thể chờ transaction lâu.
- Backfill nhiều row tạo WAL, update churn, vacuum pressure và **replication lag**.
- `VALIDATE CONSTRAINT` có thể quét bảng và cần thời gian/khóa phù hợp, dù thường cho phép nhiều tác vụ đồng thời hơn một số dạng DDL khác.
- `SET NOT NULL`, đổi kiểu cột, `DROP COLUMN` và index creation có những chi phí/lock riêng theo phiên bản DB và schema.
- `CREATE INDEX CONCURRENTLY` (PostgreSQL) thường hữu ích với index lớn để giảm chặn write, nhưng có giới hạn: **không chạy trong transaction block thông thường**, có trạng thái thất bại cần xử lý.

**Đừng đưa mọi DDL/backfill/index/contract vào một transaction khổng lồ** chỉ để “atomic”. Một migration hàng triệu row cần phân pha, lock timeout, retry/backoff, giám sát và rollback tương ứng.

### 12.3. Ví dụ index metadata có điều kiện

```sql
-- Nếu inventory thường xuyên lọc theo format và benchmark cho thấy cần.
-- Chạy như một bước riêng, không nằm trong transaction block.
CREATE INDEX CONCURRENTLY IF NOT EXISTS
    idx_credentials_format_for_inventory
ON account_credentials (verifier_format)
WHERE password_login_enabled;
```

Index không làm password hashing nhanh hơn. Nó chỉ hỗ trợ một số truy vấn metadata; mỗi index bổ sung **chi phí ghi và dung lượng**, đặc biệt khi backfill/update hàng loạt. Chỉ tạo nếu cần theo kế hoạch DB performance.

## 13. Schema version và tương thích nhiều service

Một migration zero-downtime phải xét đồng thời:

- Service login **có thể đọc** cột mới và old verifier.
- Service reset/đổi mật khẩu **có thể ghi** schema mới, format mới và tăng version đúng.
- Worker/admin/import **không ghi** cột legacy sau switch.
- Replica, region DR, rollback binary **đọc được** mọi current verifier có thể gặp.
- API/session service **hiểu** `credential_epoch` nếu đó là contract thu hồi mới.
- Consumer outbox **hiểu event schema** và xử lý duplicate/out-of-order.

```mermaid
flowchart LR
    A["Legacy app: đọc/ghi legacy_hash"] --> B["Expand schema: thêm encoded_verifier nullable"]
    B --> C["Deploy reader: hiểu old/new columns"]
    C --> D["Tất cả reader/DR đã sẵn sàng"]
    D --> E["Chuyển writer: chỉ encoded_verifier"]
    E --> F["Backfill và rehash khi có password hợp lệ"]
    F --> G["Reader chỉ tin current encoded_verifier"]
    G --> H["Contract schema: drop legacy_hash khi đủ điều kiện"]
```

### 13.1. Lý do không được rollback binary quá cũ

Nếu bản service cũ chỉ đọc `legacy_hash`, nhưng người dùng đã reset mật khẩu và bản mới chỉ ghi `encoded_verifier`, rollback service về bản cũ có thể:

- Cho user không đăng nhập được vì không tìm thấy hash;
- **Tệ hơn**, vẫn nhận `legacy_hash` chưa xóa và **chấp nhận mật khẩu cũ đã bị reset**.

Do đó **reader cũ không tương thích phải rời khỏi đường xử lý trước khi chuyển writer**. Một rollout rollback an toàn cần binary **đọc được schema/format hiện tại**, không phải chỉ “bản cũ từng chạy ổn”.

### 13.2. Tính nhất quán đa vùng và CAS

CAS dựa trên `verifier_revision` chỉ bảo vệ khi các ghi được thực hiện qua **nguồn authority cung cấp thứ tự đáng tin cậy**. Nếu hai region dùng primary riêng rồi đồng bộ kiểu eventual last-write-wins, cả hai có thể cùng CAS thành công ở bản local và khi hội tụ **khôi phục credential đã thu hồi**.

Một số lựa chọn an toàn hơn theo kiến trúc:

1. Single primary hoặc per-user home region cho credential writes, có **fencing** khi failover.
2. Database có conditional writes/transaction với **semantics nhất quán mạnh** phù hợp.
3. Kiểm tra current **credential_epoch** từ authority khi phát hành session nếu không thể chấp nhận stale verification.
4. Event revocation có idempotency, monotonic epoch và reconciliation; không chỉ dựa vào “event đã publish”.

Đây là vấn đề **tính đúng đắn của credential trong phân tán**, không giải quyết bằng thêm cột `updated_at` rồi chọn bản có đồng hồ lớn nhất.

## 14. Migration của pepper/key version

**Pepper** là secret bổ sung, khác salt. Nếu schema mới có `pepper_scheme_version`, trường này chỉ được chứa **định danh/version không bí mật**, không phải pepper bytes hoặc khóa HMAC.

### 14.1. Điều gì xảy ra khi quay vòng pepper?

| Tình huống | Đọc/xác minh | Ghi mới |
| --- | --- | --- |
| Giai đoạn K1 → K2 | Có thể cần reader biết scheme/key K1 và K2 | Chỉ K2 khi mọi reader cần thiết sẵn sàng |
| KMS không khả dụng | `ERROR/UNAVAILABLE`; không bỏ pepper | Không tự rơi về scheme yếu |
| Chỉ một số account còn K1 | Dựa vào inventory và recovery/re-hash | K2 cho password mới |
| K1 trong password history/backup | Quyết định key retention và adapter riêng | Không dùng K1 để tạo verifier mới |
| Sau cutoff K1 | Không xác minh login bằng K1; recovery hợp lệ | Chỉ K2 |

Nếu scheme dùng **HMAC trước/sau KDF**, adapter phải áp dụng **đúng thứ tự được sử dụng lúc tạo**. Chuyển field key ID mà không chuyển verifier tương ứng có thể làm mật khẩu không khớp hoặc gây downgrade.

**KMS/HSM không tự xóa mọi secret khỏi RAM của ứng dụng.** Nó phụ thuộc cách API materialize key và dữ liệu đầu vào/đầu ra; cần đánh giá riêng về quyền/debugger/memory dump.

## 15. Backup, replica, CDC và restore schema cũ

Không thể gọi một migration là hoàn tất chỉ vì production primary đã đổi schema. Verifier cũ có thể còn trong:

- Snapshot DB hoặc backup định kỳ;
- Read replica chưa cập nhật;
- CDC stream, change logs, data warehouse và export;
- Password history, dead-letter queue, cache;
- Bản sao phục vụ disaster recovery và môi trường thử nghiệm có dữ liệu nhạy cảm;
- Dump/diagnostic được thu trong lúc migration.

### 15.1. Tại sao backup cũ vẫn có rủi ro?

Một backup lưu verifier bcrypt cost thấp hoặc SHA-1/PBKDF2 legacy có thể bị đối phương dùng để **dò mật khẩu ngoại tuyến**, dù DB hiện hành dùng Argon2id. Đóng reader legacy trong production **không làm dữ liệu trong backup biến mất**. Phải áp dụng mã hóa, kiểm soát tải xuống, retention và kế hoạch xóa phù hợp.

### 15.2. Restore có thể “làm sống lại” mật khẩu

Nếu hôm qua user có P1, hôm nay đổi sang P2, restore snapshot hôm qua rồi dùng luôn cho login có thể khiến **P1 lại hợp lệ**, bất kể P1/P2 đều dùng Argon2id. Đây là lỗi **rollback credential state**, không chỉ lỗi thuật toán.

Runbook DR cần:

1. Xác định mốc backup, các sự kiện đổi/reset/revocation sau mốc đó.
2. Reconcile những credential/epoch/token không được phép lùi; nếu không có nguồn sự thật mới hơn, cân nhắc yêu cầu **reset/recovery** theo policy.
3. Kiểm tra schema version của image/DB sau restore; không bật lại parser/writer legacy chỉ vì snapshot cũ.
4. Kiểm thử account có passkey/SSO, password history, session và MFA chứ không chỉ một lần login mẫu.
5. Bảo vệ bản backup như dữ liệu nhạy cảm, không upload nguyên snapshot chứa verifier cho support.

**Chỉ khôi phục DB về trạng thái giao dịch hợp lệ không chứng minh trạng thái bảo mật là trạng thái mới nhất.**

## 16. Observability và bằng chứng hoàn thành migration

### 16.1. Metric có ích

| Metric / sự kiện | Dùng để làm gì? | Không được kèm |
| --- | --- | --- |
| `schema_migration_phase` | Expand/backfill/switch/contract theo vùng | Connection string có password |
| `credential_backfill_processed_total` | Số row commit theo batch/format | Encoded verifier raw |
| `credential_backfill_failed_total` | Format unknown, metadata thiếu, DB error | Password và raw hash |
| `credential_current_format_count` | Inventory current verifier theo format | Email/user ID trong metric labels |
| `credential_writer_policy_version` | Phát hiện service còn ghi format cũ | Pepper material |
| `auth_password_verify_outcome` | MATCH/MISMATCH/ERROR theo nhóm thuật toán | Candidate, hash, OTP |
| `auth_rehash_cas_conflict_total` | Race khi rehash/change/reset | Token hoặc PHC string |
| `credential_epoch_propagation_lag` | Đo độ trễ event/revocation | Session token |
| `db_migration_lock_wait_ms` | Theo dõi DDL/backfill chờ lock | Full SQL bind values nhạy cảm |
| `db_replica_lag_ms` | Ảnh hưởng backfill và nguy cơ stale read | Raw DB rows |
| `auth_legacy_after_cutoff_total` | Code/data legacy còn được sử dụng | Account identifier trong labels |

**Không dùng việc `legacy_verify_success=0` trong bảy ngày làm bằng chứng đã hết record legacy.** Có tài khoản dormant, tài khoản không dùng password login thường xuyên, vùng DR và worker cũ chưa hoạt động.

### 16.2. Bằng chứng cần trước CONTRACT

1. Mọi service có thể nhận login/read credential **đọc được schema/format hiện hành**.
2. Mọi writer đã **ngừng ghi schema/format legacy**, gồm admin/import/worker/DR.
3. Inventory current verifier rõ format nào còn lại, trạng thái login, lỗi phân loại và đường recovery.
4. Backfill đã commit đầy đủ; không có batch mất trạng thái hoặc record bị overwrite sai.
5. Các constraint mới **đã validate** trên dữ liệu tương ứng, không chỉ chạy DDL thành công.
6. Password history và parser cũ đã có quyết định riêng về retention.
7. Backup/CDC/ETL/DR đã được kiểm kê; không tự nhận mọi dữ liệu legacy đã bị xóa.
8. Rollback binary/DB không phục hồi mật khẩu hoặc session đã thu hồi.
9. Metric/alert KDF latency, error, rate limit, replica lag và CAS conflict trong ngưỡng được duyệt.
10. Có owner phê duyệt go/no-go và ngày cắt, không chỉ “script chạy xong”.

## 17. Bảo vệ dữ liệu và quyền khi chạy migration

Một migration service thường có quyền DB cao; chính đặc quyền này tạo thêm bề mặt tấn công.

### 17.1. Quyền tối thiểu và tài khoản riêng

- Tách role **schema migrator** (DDL) và **backfill worker** (cập nhật các trường được phép) nếu khả thi.
- App runtime không nên có quyền `ALTER TABLE`, `DROP TABLE` hoặc đọc toàn bộ backup.
- Backfill không cần tải plaintext mật khẩu; nó chỉ xử lý verifier và metadata của bản ghi cần chuyển.
- Mọi truy cập dữ liệu credentials phải qua TLS, authentication, audit và kiểm soát truy vấn đúng quyền.
- Quản lý secret DB connection bằng secret manager; không đưa vào command-line args, file script commit vào Git, notebook hoặc debug logs.

### 17.2. Logging khi DDL/backfill lỗi

SQL logger, APM và exception stack có thể vô tình capture **bind parameters** gồm `legacy_hash`, `encoded_verifier` hoặc reset token. Cần cấu hình field allowlist và chính sách redaction **tại nguồn**, không trông chờ người hỗ trợ xóa thủ công.

Một backfill job nên ghi:

```json
{
  "migration_id": "credential-schema-expand-v2",
  "batch_id": "batch-0042",
  "rows_updated": 500,
  "legacy_format_family": "bcrypt",
  "status": "committed",
  "duration_ms_bucket": "100-250"
}
```

Không cần log nguyên `password_hash`, salt, pepper, mật khẩu rõ hoặc số thẻ/account identifier nhạy cảm. Với sự kiện ở đây, `duration_ms_bucket` và thông tin batch là **mẫu giả**, không phải số đo thực.

### 17.3. Không tạo kho mật khẩu thứ hai ở staging

Để kiểm thử migration, dùng **verifier giả được tạo từ mật khẩu giả**, schema mẫu và workload tổng hợp. Nếu cần phân tích lỗi format trên dữ liệu production, phải có quy trình cấp quyền và cô lập dữ liệu; không copy nguyên DB credential vào môi trường dev cá nhân chỉ vì “password đã hash”.

## 18. Phương án rollback mà không hạ bảo mật

### 18.1. Rollback code và rollback dữ liệu khác nhau

| Vấn đề phát hiện | Điều có thể rollback | Điều cần tránh |
| --- | --- | --- |
| UI reset/đổi password bị lỗi | UI/frontend hoặc flow có khả năng tương thích | Bật lại password cũ như workaround |
| Backfill worker quá tải DB | **Dừng/throttle worker**, giữ dữ liệu đã commit | Phục hồi backup cũ vô điều kiện |
| Auth reader mới có bug parser | Deploy/hotfix **reader vẫn hiểu format đã ghi** | Rollback về binary chỉ đọc cột legacy |
| Writer mới gây lỗi | Tạm ngừng writer mới và khôi phục chức năng có cùng policy | Ghi password mới thành bcrypt yếu |
| Constraint quá sớm chặn luồng hợp lệ | Điều chỉnh migration/constraint theo phê duyệt | Xóa mọi kiểm soát verifier vĩnh viễn |
| KMS pepper version chưa sẵn | Fix quyền/key availability; recovery khi cần | Bỏ pepper/HMAC hoặc dùng key sai |
| DB restore gặp credential_epoch cũ | Reconciliation/recovery có kiểm soát | Cấp session theo epoch và password đã bị thu hồi |

Không nên “rollback dữ liệu” bằng cách copy ngược `legacy_hash` sang current cho những account **đã đổi/reset**. Nếu phải hoàn tác schema, chỉ làm trên cơ sở **giữ đúng current credential state** và biết binary nào có thể đọc những record đã tạo.

### 18.2. Mốc không thể quay lại dễ dàng

Một khi writer đã tạo **Argon2id current verifier** mà reader cũ không hiểu, việc phục hồi image cũ sẽ không còn tương thích. Một khi user đã đổi P1 → P2, **không có quyền tự khôi phục P1** để “giải quyết migration”.

Vì vậy trước switch phải chuẩn bị **rollback forward-compatible**: giữ reader mới hoặc hotfix reader mới, bảo vệ DB version, và dùng recovery đã xác minh nếu một nhóm tài khoản không thể đăng nhập.

## 19. Kiểm thử migration schema

### 19.1. Ma trận chức năng và tương thích

| Kịch bản | Kết quả cần đạt |
| --- | --- |
| App cũ chạy sau pha EXPAND, trước SWITCH | Không vỡ vì cột mới nullable/constraint quá sớm |
| New reader đọc row legacy chưa backfill | Xác minh bằng scheme cũ **chỉ khi transition cho phép** |
| New reader đọc row đã backfill nhưng còn bcrypt | Verify đúng bcrypt và stored params, chưa gọi đó là Argon2id |
| New writer tạo password mới | Chỉ ghi target format + salt/cost được duyệt |
| Job backfill chạy lặp hai lần | Idempotent, không ghi đè current verifier đã thay đổi |
| Backfill đụng password reset đồng thời | Row lock/CAS, reset không bị phục hồi |
| Một row thiếu format nhưng có verifier | `INVALID_VERIFIER`, không thử fallback mù |
| Một row không có password nhưng SSO enabled | Schema/constraint cho phép trạng thái không password |
| Reader cũ thấy row đã chuyển cột/format | Rollout phải **chặn tình huống** trước SWITCH |
| Argon2id PHC `m/t/p` bất thường | Không cấp RAM/CPU vượt bounds khi verify |
| Bcrypt legacy với input vượt 72 byte | Hành vi tương thích đúng thư viện/version legacy đã lưu |
| PBKDF2/scrypt record với encoding lạ | Parser phản hồi lỗi nội bộ, không coi là mismatch |
| Password history còn bcrypt sau cutoff | Không bỏ qua reuse một cách âm thầm |
| Password reset token đã dùng hoặc hết hạn | Không commit verifier mới/epoch/outbox |
| Rehash match nhưng CAS conflict | Không ghi đè password mới, revalidate auth |
| Sau migration, restore backup cũ | Không tái chấp nhận credential/token đã thu hồi |
| Region DR chạy image cũ | Bị chặn bởi compatibility gate trước khi nhận traffic |
| KMS outage khi cần pepper legacy | Fail-safe; không bỏ pepper hoặc chọn scheme yếu |
| DDL constraint bắt buộc chưa phù hợp dữ liệu | Phát hiện trước VALIDATE/NOT NULL |
| Log/APM trong quá trình backfill | Không chứa plaintext, verifier raw, pepper hoặc token |

### 19.2. Kiểm thử tải và lỗi

- Chạy backfill batch trên dataset lớn **không có dữ liệu người dùng thật**, đo lock wait, WAL, replica lag, transaction duration và throughput.
- Gây gián đoạn giữa batch: restart job, failover DB, mất mạng, retry cùng batch; xác minh **idempotency**.
- Song song login, rehash-on-login, reset token, password history insert; kiểm tra **revision/epoch** và transaction outcome.
- Kiểm tra rolling deploy khi chỉ một phần Pod sẵn sàng; **writer không được bật trước reader coverage**.
- Chạy KDF theo tải dự kiến để tránh CPU/RAM exhaustion khi verify + rehash đồng thời.
- Thử event outbox đến trễ/lặp/sai thứ tự; cache epoch không được ghi lùi.
- Thử những DDL có lock trên bảng lớn ở môi trường production-like để lập kế hoạch thời điểm, timeout và rollback.
- Kiểm tra cleanup/retention và điều kiện loại bỏ legacy adapter, không chỉ tỉ lệ `rows_updated`.

### 19.3. Ví dụ tiêu chí Go/No-Go

| Câu hỏi | GO nếu | NO-GO nếu |
| --- | --- | --- |
| Reader đã hiểu schema mới? | Mọi node có thể nhận traffic, gồm DR, đã sẵn sàng | Còn binary chỉ biết cột/format cũ |
| Writer legacy còn chạy? | Không, có bằng chứng từ mọi flow | Import/admin/reset vẫn ghi legacy |
| Backfill còn lỗi không? | Đã xử lý/classify, có recovery | Lỗi unknown được gán nhãn format tùy tiện |
| CAS/epoch đã kiểm thử? | Đổi/reset đồng thời không bị ghi đè | Có race phục hồi P1 sau P2 |
| Constraint đã tương thích với SSO/passkey? | Có schema truth table và dữ liệu validate | `NOT NULL` khiến account hợp lệ không ghi được |
| Có kế hoạch rollback không downgrade? | Binary vẫn đọc current verifier, recovery sẵn sàng | Phải bật lại bcrypt/SHA-1 yếu hoặc restore snapshot cũ |
| Dữ liệu backup/history đã kiểm kê? | Có retention và owner phê duyệt | Coi drop column là xóa sạch verifier |
| Monitoring đã đủ? | Có format, errors, batch, locks, KDF và replica metrics | Chỉ log password/hash để debug |

## 20. Những lỗi thiết kế thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Thêm cột `argon2id_hash` rồi copy bcrypt vào | Gắn tên thuật toán sai cho dữ liệu | Dùng `encoded_verifier` + `verifier_format` đúng |
| Cập nhật `iterations`/Argon2id cost bằng SQL | Không tính lại KDF, verifier sai | Rehash khi có password hợp lệ |
| Hash lại chuỗi bcrypt cũ thành Argon2id | Là hash của **hash cũ**, không phải password gốc | Verify bcrypt rồi rehash candidate hoặc reset |
| DROP cột legacy ngay sau deploy một Pod mới | Service khác chưa đọc được schema mới | Expand, rollout reader, switch, contract |
| Writer mới chạy khi old reader vẫn có traffic | Login tùy node; có thể nhận password cũ | Compatibility gate/reader coverage |
| Dual-write hash mới và hash legacy vô thời hạn | Nhiều nguồn sự thật, kéo dài lưu hash yếu | Single-writer và cutoff có thời hạn |
| Encoded verifier lỗi thì fallback đọc cột legacy | Có thể phục hồi password đã reset | Chỉ fallback khi **chưa backfill**, theo policy |
| Backfill một transaction hàng triệu row | Lock/WAL/replica lag và rollback quá lớn | Batches, retry/idempotency, đo tải |
| Gán `credential_epoch=1` cho mọi row bất kể history | Có thể ghi lùi trạng thái đã thu hồi | Giữ semantic counter hiện tại, reconcile |
| Rehash update không `WHERE revision` | Race khiến password cũ sống lại | CAS/revalidation |
| Rehash tăng epoch như password change | Thu hồi session không cần thiết | Tách verifier revision và credential epoch |
| Reset commit hash trước token hoặc event không kiểm soát | Double-use token, state phân tán | Transaction/outbox, single-use token |
| `NOT NULL` toàn bảng khi có SSO-only | Account không có password credential bị lỗi | Conditional constraint theo policy |
| Dùng `legacy_hash` cho source of truth mãi mãi | Các node có thể đọc trạng thái khác | Một current verifier authority |
| Index raw hash để “tìm password trùng” | Salt khiến hash khác; tăng bề mặt lộ | Index identifier; reuse check bằng KDF verify |
| Dump DB credential vào staging để test | Tạo bản sao nhạy cảm | Dữ liệu giả và quyền kiểm soát |
| Log raw PHC/bcrypt hash mỗi batch | Tạo kho verifier cho tấn công offline | Log format family, count, batch ID |
| Rollback DB snapshot sau reset mà không reconcile | Hồi sinh credential đã thu hồi | DR plan theo epoch và nguồn sự thật |
| Chỉ quan sát metric `backfill_done=100%` | Có thể còn dormant/history/backup/writer cũ | Inventory nhiều nguồn + evidence |
| Gỡ bcrypt toàn bộ khi password history còn dùng | Bypass reuse hoặc gây lỗi đổi password | History-only adapter/retention riêng |

## 21. Bài tập tình huống kèm lời giải

### Bài 1 — Copy bcrypt vào cột Argon2id

**Đề:** Một migration chạy `UPDATE users SET argon2id_hash = password_hash` khi `password_hash` là bcrypt. Có phải đã hoàn thành nâng thuật toán?

**Lời giải:** Không. Chỉ đổi chỗ chứa bcrypt string. Cột mới nên dùng tên trung lập và `verifier_format='bcrypt-legacy'` đúng. Để chuyển KDF, phải verify password người dùng và rehash hoặc reset theo quyền hợp lệ.

### Bài 2 — Thêm `NOT NULL` quá sớm

**Đề:** DB có 40% row chưa backfill, trong đó có account chỉ dùng SSO. Kỹ sư đặt `encoded_verifier NOT NULL` ngay. Rủi ro?

**Lời giải:** Migration/ghi dữ liệu có thể thất bại hoặc chặn account hợp lệ. Expand cột nullable, backfill theo trạng thái, dùng constraint điều kiện `password_login_enabled` hoặc mô hình credential tách biệt rồi validate.

### Bài 3 — Hai bản service cùng chạy

**Đề:** Reader A hiểu schema mới, B chỉ đọc `legacy_hash`. Writer A bắt đầu ghi Argon2id vào `encoded_verifier`. Người dùng login qua B gặp gì?

**Lời giải:** B có thể không thấy mật khẩu mới hoặc chấp nhận hash cũ nếu còn trong cột legacy. Trước switch, phải deploy reader tương thích đến **mọi node/DR** có thể gặp account mới và loại reader cũ khỏi traffic.

### Bài 4 — Backfill đụng password reset

**Đề:** Job backfill đọc legacy verifier P1. Người dùng reset sang P2. Sau đó job ghi snapshot P1 vào cột mới. Điều cần có?

**Lời giải:** Row locks/CAS, điều kiện current verifier chưa thay đổi và single-writer authority. Không được ghi đè P2; reset và migration phải có thứ tự transaction rõ và kiểm tra version.

### Bài 5 — Đổi cost bằng SQL

**Đề:** Bản ghi PBKDF2 lưu 200.000 iterations, policy đích yêu cầu 600.000. Dev đổi trường iterations thành 600.000 mà không biết mật khẩu gốc. Hậu quả?

**Lời giải:** PBKDF2 verify dùng sai số vòng, password đúng sẽ không khớp. Chỉ dùng thông số cũ để verify, rồi tạo verifier mới từ mật khẩu được cung cấp đúng và salt mới.

### Bài 6 — Rehash làm logout hàng loạt

**Đề:** Service tăng `credential_epoch` khi tự động nâng Argon2id cost, khiến session bị thu hồi mỗi lần login. Sửa?

**Lời giải:** Phân biệt `verifier_revision` dùng CAS với `credential_epoch` dùng cho thay đổi quyền xác thực. Chỉ rehash cùng password thường tăng revision; không vô cớ tăng epoch.

### Bài 7 — Password reset sau rehash

**Đề:** Request A verify bcrypt P1; B reset P1 sang P2 và commit; A cố update verifier Argon2id của P1. Vì sao cần CAS?

**Lời giải:** Nếu update không điều kiện, P1 sống lại sau reset. A phải CAS theo snapshot revision/epoch; conflict thì không ghi, revalidate trạng thái trước khi tạo session.

### Bài 8 — Account không còn password login

**Đề:** Một số người dùng chỉ dùng passkey, không lưu password verifier. DBA muốn mọi row có `encoded_verifier NOT NULL`. Có phù hợp?

**Lời giải:** Không nếu password credential là tùy chọn. Schema phải thể hiện rõ `password_login_enabled=false`/credential type và dùng constraint thích hợp; không tạo password hash giả để lấp `NOT NULL`.

### Bài 9 — History còn PBKDF2

**Đề:** Current đã là Argon2id nhưng password_history còn PBKDF2. Nhóm xóa mọi PBKDF2 parser, khi đổi mật khẩu bỏ qua history lỗi. Nguy cơ?

**Lời giải:** Policy reuse bị bypass. Phải có history-only verifier với resource bounds trong thời gian retention, hoặc thay đổi retention theo phê duyệt và công bố giới hạn.

### Bài 10 — Batch migration và replica lag

**Đề:** Một SQL transaction cập nhật 10 triệu row, replica lag tăng mạnh và login timeout. Nên cải tiến?

**Lời giải:** Chạy batch nhỏ, có idempotency/retry, kiểm soát WAL, lock duration, queue, replication lag, vacuum và tốc độ job. Benchmark production-like, không kéo KDF/DB tới trạng thái cạn tài nguyên.

### Bài 11 — Schema metadata sai

**Đề:** Một row có `encoded_verifier` nhưng `verifier_format` rỗng. Reader tự chuyển sang đọc `legacy_hash` và đăng nhập được bằng P1 cũ. Sai ở đâu?

**Lời giải:** Có verifier mới nhưng malformed phải là **ERROR/recovery**, không fallback xuống legacy vì có thể khôi phục mật khẩu đã bị thay thế. Thêm pair constraint và chính sách xác minh server-side.

### Bài 12 — Rollback image cũ

**Đề:** Sau khi 20% account đã chuyển sang Argon2id ở schema mới, SRE rollback Auth API về image chỉ hiểu cột cũ. Đây có phải rollback an toàn?

**Lời giải:** Không. Image cũ không còn tương thích, có thể từ chối P2 hoặc chấp nhận P1 cũ. Rollback UI/hotfix bằng binary vẫn hiểu format mới; giữ source of truth và recovery có kiểm soát.

### Bài 13 — PostgreSQL `NOT VALID`

**Đề:** DBA thêm constraint `CHECK (...) NOT VALID` và nghĩ các row mới không bị kiểm tra cho tới khi `VALIDATE CONSTRAINT`. Đúng không?

**Lời giải:** Không. Trong PostgreSQL, `NOT VALID` cho phép hoãn kiểm tra các row **đã tồn tại**; `INSERT/UPDATE` mới vẫn phải thỏa constraint. Backfill sau khi thêm constraint phải ghi cặp trường hợp lệ.

### Bài 14 — Key pepper nằm trong DB

**Đề:** Để dễ migration, người viết script đề xuất thêm `pepper TEXT` vào mỗi row và lưu key hiện hành. Vì sao nguy hiểm?

**Lời giải:** Lưu key cùng verifier xóa nhiều lợi ích tách pepper khỏi DB. Chỉ lưu **key/scheme version không bí mật**; key material ở secret manager/KMS/HSM theo policy, có kế hoạch rotation/recovery.

### Bài 15 — DR restore trước ngày reset

**Đề:** Backup có verifier P1/epoch 5, primary trước incident có P2/epoch 6. DR restore backup rồi cấp session với P1. Sửa như thế nào?

**Lời giải:** Cần reconcile trạng thái credential và revocation/epoch mới hơn snapshot, hoặc yêu cầu reset an toàn khi không thể chứng minh trạng thái hiện hành. Restore DB hợp lệ về mặt kỹ thuật không có nghĩa hợp lệ về mặt bảo mật.

### Bài 16 — Log migration chứa hash

**Đề:** Worker ghi `user_id, legacy_hash, new_verifier` cho mọi row nhằm debug. Lợi ích có xứng rủi ro không?

**Lời giải:** Không. Đây là kho verifier nhạy cảm có thể bị sao chép để tấn công offline. Chỉ ghi batch ID, format family, row count, error category và latency; debug trên dữ liệu giả.

### Bài 17 — Zero legacy traffic

**Đề:** Trong 90 ngày không có lần verify bcrypt thành công. Có thể xóa cột legacy và parser ngay không?

**Lời giải:** Không đủ bằng chứng. Có account dormant, history, replica, DR, worker cũ hoặc record chưa backfill. Cần inventory current verifiers, readiness recovery, dependency và retention trước CONTRACT.

## 22. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã kiểm kê **schema legacy, format ID, thuật toán, salt, cost, encoding, pepper scheme** trên mọi loại record.
- [ ] Phân biệt rõ **schema move**, **format re-encoding**, **KDF rehash** và **password change/reset**.
- [ ] Đã chốt schema đích cho account có/không có password login, tránh ép `NOT NULL` sai.
- [ ] Encoded verifier lưu được thuật toán/salt/cost chính xác; client không tự chọn verify algorithm.
- [ ] Chỉ có **một current credential source of truth**, không giữ hai cột password hiện hành cạnh tranh.
- [ ] Pha EXPAND thêm cột nullable và constraint theo kế hoạch phù hợp với old code.
- [ ] Mọi reader/region/DR **đã hiểu schema/format mới trước SWITCH writer**.
- [ ] Mọi writer đăng ký, đổi/reset, import/admin và batch chỉ tạo verifier theo policy mới.
- [ ] Backfill chuyển **nguyên verifier và metadata đúng**, không băm hash cũ hay đổi cost bằng SQL.
- [ ] Backfill theo batch có retry/idempotency, giám sát lock/WAL/replica lag và không log raw verifier.
- [ ] Unknown/malformed verifier được đánh dấu lỗi an toàn, không fallback xuống legacy một cách mù quáng.
- [ ] Argon2id/bcrypt/scrypt/PBKDF2 được verify với **stored parameters**, có resource bounds và KDF concurrency limits.
- [ ] Rehash-on-login dùng salt mới sau MATCH và **CAS theo revision/epoch**, tránh khôi phục password đã reset.
- [ ] Đổi/reset mật khẩu tăng epoch, quản lý previous verifier/history, reset token và outbox theo transactional guarantee.
- [ ] Password history nếu tồn tại có format/retention rõ và không bypass reuse khi parser legacy không có.
- [ ] Pepper chỉ lưu **key version/scheme reference**, không key material trong DB.
- [ ] Không index plaintext/raw verifier để “tìm mật khẩu trùng”; index identifier và metadata khi thực sự cần.
- [ ] Constraint được validate sau backfill; DDL được kiểm soát lock/version và không gom migration lớn vào một transaction.
- [ ] Rollback code/DB **không downgrade** thuật toán hay hồi sinh credential/token đã thu hồi.
- [ ] Cache/replica/session dùng freshness, CAS, epoch và event idempotency phù hợp với multi-region threat model.
- [ ] Backup/CDC/ETL/DR/history được kiểm kê, mã hóa, giới hạn quyền và có retention.
- [ ] Metrics/audit chỉ chứa format, count, policy, outcome, batch/latency; **không password, verifier, pepper, token**.
- [ ] Test đầy đủ rolling deploy, backfill retry, concurrent change/reset, SSO-only, KMS lỗi, stale replica, restore backup.
- [ ] Go/no-go và CONTRACT dựa trên **bằng chứng coverage dữ liệu/service, recovery readiness, constraint, rollback và quan sát vận hành**.
- [ ] Sau migration có regression test ngăn legacy writer/schema reader quay lại do deploy/rollback mới.

**Tiêu chí hoàn thành:** Bạn thiết kế được migration schema cho password hashing **không làm mất quyền truy cập hoặc hạ bảo mật**: mở rộng cột/constraint tương thích, backfill nguyên verifier và metadata mà không cần plaintext, dùng reader/writer có thứ tự triển khai, chỉ rehash khi mật khẩu đã được xác minh, ghi có CAS và transaction cho đổi/reset, kiểm soát history/pepper/backup/DR, rồi đóng schema cũ bằng chứng rõ ràng — **không nhầm việc đổi cấu trúc DB với việc đã nâng thuật toán KDF**.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper, work factor và nâng cấp verifier.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác minh, reauthentication, lỗi trung tính, rate limiting.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset token, single-use và recovery.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): phiên/token và revocation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): phân quyền, pepper/KMS và rotation.
- [PostgreSQL — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html): constraint `NOT VALID/VALIDATE`, thao tác DDL và locks.
- [PostgreSQL — CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html): `CONCURRENTLY` và yêu cầu transaction riêng.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): lock modes và ảnh hưởng tới workload.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash`, `verify`, `check_needs_rehash`.
- [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html): mô hình expand-contract cho các thay đổi tương thích nhiều phiên bản.
