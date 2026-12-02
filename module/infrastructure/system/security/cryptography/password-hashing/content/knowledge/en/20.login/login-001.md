# Đọc password hash trong luồng đăng nhập an toàn

## 1. “Đọc password hash” thực sự là thao tác gì?

Trong chương **Đăng nhập**, bài **“Đọc password hash”** tập trung vào một bước rất cụ thể của xác thực bằng mật khẩu: **sau khi nhận định danh tài khoản, dịch vụ xác thực lấy đúng bản ghi password hash đã lưu để kiểm tra mật khẩu người dùng vừa nhập**.

Ở bước này hệ thống **không đọc lại mật khẩu gốc**: password hashing là cơ chế một chiều. Dữ liệu đọc từ kho credential là kết quả password KDF cùng thông tin cần thiết để xác minh, thường gồm thuật toán, phiên bản, salt và cost. Hash được giữ ở phía server và đưa vào **verifier của thư viện được tin cậy**, không trả về cho trình duyệt.

Đây là một phần của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, với mục tiêu lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh **Argon2id, bcrypt, scrypt, PBKDF2**; thực hành salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

Sau bài học, bạn có thể:

- Mô tả vị trí của thao tác đọc password hash trong toàn bộ pipeline đăng nhập.
- Thiết kế truy vấn credential **đúng tài khoản, có tham số, tối thiểu quyền và không rò rỉ dữ liệu**.
- Phân biệt **chuỗi hash tự mô tả** với schema có nhiều cột algorithm/salt/cost/digest.
- Kiểm tra scheme, định dạng, tham số và tính tương thích trước khi gọi password KDF.
- Xử lý tài khoản không tồn tại, bị khóa, hash hỏng, DB lỗi và sự thay đổi credential đồng thời.
- Kết nối bước đọc hash với verify, MFA, quản lý phiên và rehash sau đăng nhập thành công.
- Kiểm thử bảo mật và quan sát hệ thống mà **không log mật khẩu hoặc hash đầy đủ**.

## 2. Toàn bộ luồng login: password hash nằm ở đâu?

Một đăng nhập bằng mật khẩu có thể được mô hình hóa như sau:

```mermaid
flowchart TD
    A["Client gửi định danh + mật khẩu qua TLS"]
    B["Kiểm tra request và chính sách chống lạm dụng"]
    C["Chuẩn hóa định danh theo chính sách"]
    D["Đọc credential của đúng tài khoản"]
    E{"Đọc được bản ghi?"}
    F["Dùng hash giả lập đã chuẩn bị trước nếu phù hợp"]
    G["Kiểm tra scheme, cost, salt và cấu trúc hash"]
    H["Verify mật khẩu ứng viên bằng password KDF"]
    I{"Mật khẩu khớp và tài khoản hợp lệ?"}
    J["Thực hiện MFA / kiểm tra rủi ro"]
    K["Tạo phiên an toàn và cân nhắc rehash"]
    L["Phản hồi thất bại chung / giảm tải có kiểm soát"]
    A --> B --> C --> D --> E
    E -- "Không có tài khoản" --> F --> G
    E -- "Có bản ghi" --> G
    G --> H --> I
    I -- "Không" --> L
    I -- "Có" --> J --> K
```

Sơ đồ là **mô hình kiến trúc**, không quy định một thứ tự duy nhất cho mọi hệ thống. Ví dụ, hệ thống có thể cần lấy slot từ KDF pool trước khi tra cứu hoặc sau khi kiểm tra một số metadata. Mục tiêu là bảo đảm việc đọc hash, xác minh và cấp phiên được thực hiện đúng các ranh giới trách nhiệm.

**Điểm cốt lõi:** bước đọc credential **không chứng minh người dùng biết mật khẩu**. Nó chỉ lấy được dữ liệu cần thiết để xác minh. Phải có kết quả `verify` hợp lệ và hoàn tất các yếu tố bổ sung mới được cấp quyền truy cập.

### 2.1. Điều gì được đọc?

Tùy scheme và framework, một bản ghi có thể chứa:

```text
account_id          = internal identifier
login_key           = normalized lookup key
password_hash       = encoded hash or opaque credential string
credential_version  = version for safe conditional update
account_status      = active / disabled / recovery-required / ...
```

Nếu chuỗi hash chưa tự lưu đầy đủ thuật toán và tham số, có thể cần các trường riêng như `algorithm`, `iterations`, `N/r/p`, `salt`, `digest`, `pepper_key_version` (nếu dùng pepper theo một scheme đã thiết kế). Các trường phải đi cùng **đúng một credential**.

**Không đọc mật khẩu plaintext:** không có phép giải mã password hash tiêu chuẩn để khôi phục mật khẩu đã lưu. Nếu một hệ thống có thể “đọc mật khẩu” từ một cột DB, đó là tín hiệu cần điều tra nghiêm trọng vì cột ấy có thể chứa plaintext hoặc dạng mã hóa đảo ngược được.

### 2.2. Ai được quyền đọc password hash?

Nên chỉ có **dịch vụ xác thực** và các quy trình quản trị bảo mật được phân quyền, kiểm toán mới được đọc credential material. Hash không phải bí mật tương đương mật khẩu rõ, nhưng vẫn là **dữ liệu nhạy cảm**: khi bị đánh cắp, đối thủ có thể tiến hành dò đoán ngoại tuyến bằng phần cứng riêng.

Không cấp quyền đọc password hash cho frontend, báo cáo BI, công cụ support mặc định, API profile người dùng hoặc hệ thống phân tích hành vi. Ngay cả tài khoản quản trị có quyền xem thông tin người dùng cũng không nhất thiết cần đọc hash.

## 3. Thiết kế schema lưu password hash

### 3.1. Chuỗi self-describing và metadata riêng

Hai cách thiết kế phổ biến:

| Cách lưu | Ví dụ logic | Ưu điểm | Điểm cần lưu ý |
|---|---|---|---|
| **Chuỗi hash tự mô tả** | `$argon2id$...` hoặc `$2b$...` | Thường mang version, cost, salt, digest trong một giá trị; thư viện verify trực tiếp | Phải kiểm tra parser, giới hạn cost và độ tương thích |
| **Nhiều cột có version** | `scheme`, `iterations`, `salt`, `digest` | Dễ quản lý một số format PBKDF2/scrypt tùy framework | Không được trộn trường từ nhiều phiên bản hoặc nhiều tài khoản |
| **Scheme do framework quản lý** | Một chuỗi/record với prefix và quy tắc serialize riêng | Giảm code tự viết | Phải hiểu cách thư viện đọc format, giữ tương thích qua phiên bản |

Ví dụ cấu trúc **Argon2id PHC** (chỉ minh họa cú pháp, các giá trị trong dấu `<...>` không phải hash hợp lệ):

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded-salt>$<encoded-digest>
```

Trong định dạng này, `m` thường là memory cost (KiB), `t` là time cost, `p` là parallelism, còn salt và digest đã được mã hóa. Khi đọc, **không chỉ lấy phần digest cuối** rồi bỏ metadata: verifier cần mọi thành phần để tính lại đúng.

Một chuỗi bcrypt có thể bắt đầu bằng `$2b$...` và mang cost cùng salt/digest theo format của bcrypt. Định dạng `$2a$`, `$2y$` hoặc biến thể khác cần thư viện hỗ trợ tương thích tương ứng.

Với **scrypt** hoặc **PBKDF2**, cách serialize phụ thuộc thư viện/framework. Không giả định rằng mọi bản ghi đều có một prefix được mọi thư viện hiểu. Nếu tự quản lý, cần lưu đủ profile, version, salt, digest và thuật toán PRF/HMAC (với PBKDF2).

### 3.2. Một schema SQL minh họa

```sql
-- Chỉ minh họa thiết kế; không phải migration cần chạy production.
CREATE TABLE user_credentials (
    user_id            BIGINT PRIMARY KEY,
    login_key          VARCHAR(320) NOT NULL UNIQUE,
    password_hash      TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    account_status     VARCHAR(32) NOT NULL DEFAULT 'active',
    updated_at         TIMESTAMP NOT NULL
);
```

Với thiết kế này, `password_hash` chứa **chuỗi tự mô tả** từ một thư viện phù hợp. Đối với schema nhiều cột, cần ràng buộc tương ứng và cơ chế đọc nhất quán.

Độ dài `login_key` và các ràng buộc trên bảng chỉ là **ví dụ**, không thay chính sách định danh thực tế; cơ sở dữ liệu và định dạng email/username có quy tắc khác nhau. Không suy ra `login_key` luôn là email hoặc bắt buộc viết thường toàn bộ.

### 3.3. Phiên bản credential có tác dụng gì?

`credential_version` không phải `argon2id version`. Đây là số phiên bản **bản ghi ứng dụng**, thường tăng khi đổi mật khẩu hoặc cập nhật credential. Nó cho phép:

- Biết bản ghi đã thay đổi từ lúc login bắt đầu hay chưa.
- Thực hiện **compare-and-swap** khi rehash, tránh ghi đè một lần đổi mật khẩu đồng thời.
- Theo dõi an toàn quá trình migration mà không phụ thuộc vào chuỗi hash nguyên vẹn.

Một số hệ thống dùng giá trị hash cũ để cập nhật có điều kiện thay vì version. Version rõ ràng thường giúp tách biệt logic ứng dụng và biểu diễn password hash.

## 4. Truy vấn đúng tài khoản bằng định danh đã chuẩn hóa

### 4.1. Chuẩn hóa không đồng nghĩa tự sửa mật khẩu

Thông thường hệ thống có thể chuẩn hóa **định danh tra cứu** (login key) theo một quy tắc đã thống nhất khi đăng ký. Nhưng **không nên tự ý chuẩn hóa hoặc trim mật khẩu** chỉ vì login key được chuẩn hóa. Đây là hai loại dữ liệu và hai chính sách khác nhau.

Ví dụ, với một loại username mà hệ thống **đã xác định** là không phân biệt hoa/thường, có thể lưu một `login_key` chuẩn và dùng nó để tra cứu. Với email, Unicode hoặc nhà cung cấp danh tính khác, quy tắc cần được xác định bằng chính sách sản phẩm và tránh tạo trùng hoặc gộp sai tài khoản.

Quan trọng là: **quy tắc tạo login key ở đăng ký, đổi identifier và login phải giống nhau**.

### 4.2. Dùng truy vấn có tham số, không nối SQL

Ví dụ truy vấn:

```sql
SELECT
    user_id,
    password_hash,
    credential_version,
    account_status
FROM user_credentials
WHERE login_key = :login_key
LIMIT 1;
```

Dấu `:login_key` là tham số do thư viện DB binding truyền vào. Không tạo SQL bằng cách nối trực tiếp chuỗi user nhập.

```python
# MÃ GIẢ SAI — có nguy cơ SQL injection
sql = "SELECT password_hash FROM user_credentials WHERE login_key = '" \
      + login_key + "'"
```

```python
# Ví dụ DB-API với SQLite cho mục đích minh họa.
# Trong PostgreSQL/MySQL, cú pháp placeholder phụ thuộc driver.
row = conn.execute(
    """
    SELECT user_id, password_hash, credential_version, account_status
    FROM user_credentials
    WHERE login_key = ?
    LIMIT 1
    """,
    (login_key,),
).fetchone()
```

**Không dùng `SELECT *`** nếu endpoint chỉ cần các trường phục vụ xác thực. Hạn chế dữ liệu đọc giúp giảm bề mặt lộ thông tin trong bộ nhớ, ORM object và telemetry. Tránh trả hash trong JSON, GraphQL, user profile hoặc response header.

### 4.3. Kiểm tra phạm vi tenant và kho danh tính

Trong hệ thống đa tenant, `login_key` có thể chỉ duy nhất **trong một tenant**, không phải trên toàn nền tảng. Khi ấy truy vấn phải gắn `tenant_id` (hoặc định danh kho danh tính) lấy từ **ngữ cảnh được xác nhận**, không từ thông tin client tùy ý.

Ví dụ logic:

```sql
SELECT user_id, password_hash, credential_version, account_status
FROM user_credentials
WHERE tenant_id = :trusted_tenant_id
  AND login_key = :login_key
LIMIT 1;
```

Nếu schema có thể chứa nhiều credential hoặc nhiều phương thức xác thực cho một tài khoản, còn phải chọn **đúng bản ghi password credential hiện hành**. Không lấy nhầm hash của API token, mã khôi phục, mật khẩu cũ trong lịch sử hoặc tài khoản khác.

## 5. Phân quyền truy cập: hash không được xuất khỏi ranh giới xác thực

### 5.1. Nguyên tắc quyền tối thiểu

Dịch vụ nên dùng identity/DB role với quyền cần thiết:

- Đọc các cột credential cần cho xác minh.
- Cập nhật credential chỉ qua luồng đăng ký, đổi mật khẩu, reset hoặc rehash đã được kiểm soát.
- Không cấp quyền liệt kê hoặc xuất toàn bộ hash cho các dịch vụ không liên quan.
- Bảo vệ backup, snapshot, data warehouse, bản sao staging và log DB theo mức nhạy cảm tương ứng.
- Giám sát và kiểm toán các thao tác truy cập bất thường, đặc biệt **đọc hàng loạt**.

Ở một số kiến trúc, quyền ghi thay đổi credential được tách khỏi tiến trình chỉ đọc/verify. Nếu dịch vụ login cần rehash, có thể yêu cầu một thành phần writer có kiểm soát thay vì cấp quyền cập nhật tự do cho mọi tiến trình.

### 5.2. Bảo vệ dữ liệu khi truyền và lưu

Đường kết nối từ client đến dịch vụ cần TLS; đường kết nối từ Auth service đến DB cũng cần bảo vệ phù hợp với môi trường, kể cả trong mạng nội bộ. Mã hóa dữ liệu lưu trữ, quyền truy cập hạ tầng và quản lý secret là lớp phòng vệ bổ sung.

**Mã hóa database at-rest không thay thế password KDF**: nếu DB và quyền giải mã bị xâm phạm hoặc ứng dụng đã giải mã dữ liệu khi đọc, kẻ tấn công vẫn có thể lấy hash và dò đoán ngoại tuyến.

**Không đưa hash vào hệ thống log** qua các nguồn gián tiếp như SQL debug, dump ORM object, trace tag, exception message, APM breadcrumb, error report hoặc snapshot kiểm thử.

### 5.3. Có nên cache password hash?

Cache credential đôi khi giảm độ trễ DB nhưng tạo thêm **bản sao dữ liệu nhạy cảm**, tăng độ phức tạp khi người dùng đổi mật khẩu, vô hiệu hóa tài khoản hoặc thu hồi phiên.

Nếu kiến trúc dùng cache, phải xác định:

- Chỉ thành phần xác thực được quyền truy cập cache.
- Mã hóa, cách ly mạng, TTL, chính sách xóa và giới hạn dữ liệu.
- Cơ chế invalidation khi thay credential/account status.
- Không đưa password hash vào cache phía trình duyệt hoặc CDN công khai.
- Khi cache không đồng bộ với DB, **không xác minh bằng hash đã bị thay** hoặc cấp quyền ngoài chính sách.

Với nhiều hệ thống, một truy vấn DB có chỉ mục và pool kết nối đủ khả năng phục vụ là lựa chọn đơn giản hơn việc cache password hash.

## 6. Đọc bản ghi không có nghĩa là tin mọi metadata

Một chuỗi password hash tự mô tả có thể cung cấp **thuật toán và cost gốc** để verifier hoạt động. Tuy nhiên, bản ghi có thể bị lỗi dữ liệu, là format cũ không còn được hỗ trợ hoặc đã bị can thiệp.

Trước khi chạy KDF cần kiểm tra:

1. **Scheme/variant:** thuộc danh sách được hỗ trợ, không bị lựa chọn tùy ý qua request.
2. **Phiên bản:** parser và verifier có hiểu định dạng này không?
3. **Chi phí:** nằm trong tập profile được phép, bao gồm những profile legacy đã phê duyệt.
4. **Kích thước:** chuỗi hash, salt và digest ở ngưỡng hợp lý để tránh cấp phát bất thường.
5. **Encoding:** dữ liệu có thể được parser chuẩn của thư viện đọc không?
6. **Ranh giới tài khoản:** record đúng tài khoản, tenant, phiên bản credential và phương thức xác thực?
7. **Tài nguyên:** request được cấp slot KDF và không làm quá ngân sách CPU/RAM?

### 6.1. Không tin cost quá lớn chỉ vì nằm trong DB

Ví dụ một PHC string Argon2id có thể chứa `m` (memory cost), `t` (time cost) và `p` (parallelism). Nếu các trường quá lớn so với máy chủ, việc gọi verify ngay có thể dẫn tới tiêu thụ bộ nhớ, CPU hoặc thời gian bất thường.

Scrypt với `N/r/p` hoặc PBKDF2 với số iterations cực lớn cũng có rủi ro tương tự. Nên có một **bộ parser/allowlist theo chính sách** để quyết định những profile nào được phép thực thi; không để client chỉ định cấu hình KDF.

**Đồng thời, không chặn mọi hash cũ chỉ vì cost khác policy mới.** Khi nâng cấp, phải còn đường verify profile legacy an toàn hoặc cung cấp luồng đặt lại mật khẩu.

### 6.2. Không tự chọn verifier dựa vào độ dài hex

Một chuỗi 32 ký tự hex có thể là MD5, NT hash hoặc dữ liệu khác. Nó không đủ để quyết định verifier. Tương tự, một prefix nhận diện được chưa chứng minh bản ghi hợp lệ.

Hãy lưu hoặc xác định thuật toán dựa trên **metadata đáng tin và định dạng thư viện đã xác minh**. Không triển khai “thử SHA-1, nếu không khớp thì thử MD5, nếu vẫn không khớp thì thử bcrypt” theo input người dùng; đó là đường hạ cấp có nguy cơ gây nhầm lẫn và tăng bề mặt tấn công.

### 6.3. Phân biệt read failure với password mismatch

- **Not found:** không có tài khoản/credential đang hoạt động ứng với login key.
- **Malformed credential:** có record nhưng hash thiếu trường, sai encoding hoặc format.
- **Unsupported scheme:** record sử dụng thuật toán/phiên bản không nằm trong chính sách cho phép.
- **Resource policy failure:** cost vượt giới hạn an toàn.
- **Database failure:** timeout, mất kết nối hoặc lỗi truy vấn.
- **Password mismatch:** **sau** khi verifier đã tính thành công trên record hợp lệ và xác nhận mật khẩu không khớp.

Các trạng thái này nên được phân loại **trong telemetry nội bộ**. Trước client công khai, thông báo cần tránh tiết lộ sự tồn tại tài khoản hoặc chi tiết credential; **không bao giờ** biến lỗi DB, parse hoặc KDF thành “đăng nhập thành công”.

## 7. Từ password hash đã đọc đến phép verify đúng

Khi tạo hash mới, thư viện sinh salt ngẫu nhiên riêng và dùng cost hiện hành. Khi xác minh **hash đã lưu**, hệ thống phải dùng lại **salt và cost trong record đó**, với password vừa nhập.

Về mặt ý tưởng:

```text
stored = read_credential(account)
candidate_digest = KDF(
    password_entered,
    stored.salt,
    stored.algorithm,
    stored.cost,
)
password_matches = safe_compare(candidate_digest, stored.digest)
```

Trong production, **ưu tiên API `verify` của thư viện** thay vì tự parse hoặc so byte với Argon2id/bcrypt.

| Thuật toán | Dữ liệu cần đọc | Cách verify phù hợp |
|---|---|---|
| **Argon2id** | Chuỗi PHC chứa variant/version/m/t/p/salt/digest | `PasswordHasher.verify(stored_hash, password)` trong thư viện phù hợp |
| **bcrypt** | Chuỗi có variant/cost/salt/digest | `bcrypt.checkpw(password_bytes, stored_hash_bytes)` hoặc wrapper đã được kiểm thử |
| **scrypt** | N/r/p, salt, derived key, version/scheme | Dùng verifier framework hoặc dẫn xuất lại theo metadata được kiểm tra và so digest an toàn |
| **PBKDF2** | PRF/HMAC, iterations, salt, digest, version | Dùng verifier framework hoặc `pbkdf2_hmac` với cost/salt cũ, `compare_digest` cho digest byte |

Salt thường **không bí mật**. Thư viện có thể lấy nó trực tiếp từ chuỗi hash. Không sinh salt mới lúc verify, vì sẽ tạo một digest khác.

### 7.1. Bcrypt và mật khẩu UTF-8 dài

Nhiều triển khai bcrypt có giới hạn đầu vào **72 byte**, không phải 72 ký tự. Một số bản cũ cắt ngầm, bản khác trả lỗi. Khi đọc hash legacy, phải biết **chính sách encoding và thư viện đã dùng khi tạo**; nếu verifier cũ chỉ xác minh 72 byte đầu, kết quả khớp **không chứng minh phần suffix dài ban đầu**. Di trú sang một KDF không cắt ngầm cần đường đặt mật khẩu mới hoặc xác minh bổ sung phù hợp, không tự tin cậy các byte chưa được kiểm tra.

### 7.2. Pepper (nếu có) không nằm cùng loại dữ liệu với salt

Nếu một credential scheme sử dụng pepper, bí mật pepper cần được giữ **ngoài kho hash**, chẳng hạn dịch vụ quản lý khóa. Bản ghi có thể có **key version** nhưng không chứa khóa pepper. Khi verify, ứng dụng phải áp dụng đúng scheme đã được thiết kế, quản lý sự cố/rotation và giữ tương thích phiên bản. Không tự thêm/bỏ pepper hoặc nối chuỗi theo một cách chưa được đánh giá.

## 8. Ví dụ SQL và Python: lấy hash ở phía server, verify bằng Argon2id

Ví dụ dưới đây mô phỏng một kho credential SQLite **trong bộ nhớ** và API `argon2-cffi`. Nó chỉ trả kết quả **bước xác minh mật khẩu**, không tự cấp session hoặc bỏ qua MFA. Trong sản phẩm thật, cần kết nối DB/pool, anti-abuse, quản lý lỗi, worker KDF, MFA và policy account đầy đủ.

Điểm được minh họa:

- Định danh đã được chuyển thành `login_key` theo chính sách.
- Truy vấn DB bằng **placeholder**, không nối SQL.
- Chỉ đọc các trường phục vụ verify.
- Hash được giữ trong service và không đưa vào response/log.
- Hash không có tài khoản được thay bằng **dummy hash tạo trước** để giảm chênh lệch công việc.
- Chuỗi PHC được giới hạn độ dài và **kiểm tra profile được phép** trước khi verify.
- Kết quả xác minh mật khẩu **không tự đồng nghĩa xác thực tài khoản hoàn tất**.

```python
import sqlite3
from argon2 import PasswordHasher, extract_parameters
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Chỉ minh họa API. Production phải có profile được phê duyệt và benchmark.
MEMORY_KIB = 32 * 1024
TIME_COST = 2
PARALLELISM = 1

hasher = PasswordHasher(
    time_cost=TIME_COST,
    memory_cost=MEMORY_KIB,
    parallelism=PARALLELISM,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Tạo sẵn khi khởi tạo service, không tạo mỗi lần user không tồn tại.
DUMMY_HASH = hasher.hash("dummy-password-not-a-real-account")

QUERY = """
SELECT user_id, password_hash, credential_version, account_status
FROM user_credentials
WHERE login_key = ?
LIMIT 1
"""

def supported_profile(encoded_hash: str) -> bool:
    # Cần hạn chế input trước khi parser thực hiện công việc.
    if not isinstance(encoded_hash, str):
        return False
    if len(encoded_hash) > 512 or not encoded_hash.startswith("$argon2id$"):
        return False

    try:
        params = extract_parameters(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        return False

    # Ví dụ chỉ cho phép một profile. Dự án thật có thể duy trì
    # allowlist các profile legacy đã được phê duyệt.
    return (
        params.type == Type.ID
        and params.version == 19
        and params.memory_cost == MEMORY_KIB
        and params.time_cost == TIME_COST
        and params.parallelism == PARALLELISM
        and params.salt_len == 16
        and params.hash_len == 32
    )

def verify_password_step(conn, login_key: str, password: str) -> bool:
    # Chỉ là bước password. Không cấp phiên ở hàm này.
    if not isinstance(login_key, str) or not isinstance(password, str):
        return False
    if len(login_key) > 320 or len(password.encode("utf-8")) > 2048:
        return False

    # Lỗi DB phải được báo an toàn lên tầng service, không nuốt như mismatch.
    row = conn.execute(QUERY, (login_key,)).fetchone()

    # Tránh đường không có tài khoản bỏ qua hoàn toàn password KDF.
    encoded_hash = row["password_hash"] if row is not None else DUMMY_HASH

    if not supported_profile(encoded_hash):
        # Record sai format là lỗi dữ liệu, không phải xác minh thành công.
        return False

    try:
        matched = hasher.verify(encoded_hash, password)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError):
        # Production: phát telemetry kỹ thuật an toàn tại tầng service.
        return False

    # Ngay cả khi password vô tình khớp dummy, không cấp quyền cho user giả.
    if row is None or not matched:
        return False
    if row["account_status"] != "active":
        return False

    # Password step đúng. Tầng gọi còn phải làm MFA/risk/session.
    return True


conn = sqlite3.connect(":memory:")
conn.row_factory = sqlite3.Row
conn.execute("""
CREATE TABLE user_credentials (
    user_id INTEGER PRIMARY KEY,
    login_key TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    credential_version INTEGER NOT NULL,
    account_status TEXT NOT NULL
)
""")

example_hash = hasher.hash("password-chi-la-vi-du")
conn.execute(
    "INSERT INTO user_credentials VALUES (?, ?, ?, ?, ?)",
    (101, "demo-account", example_hash, 1, "active"),
)
conn.commit()

assert verify_password_step(conn, "demo-account", "password-chi-la-vi-du")
assert not verify_password_step(conn, "demo-account", "sai-mat-khau")
assert not verify_password_step(conn, "khong-ton-tai", "password-chi-la-vi-du")
conn.close()
```

### 8.1. Phạm vi và giới hạn của mẫu code

Đây là **ví dụ giáo dục** với một profile duy nhất, không phải thư viện xác thực hoàn chỉnh. Một dịch vụ thật cần:

- **Chuẩn hóa login key** bằng một cơ chế đồng nhất trong đăng ký và login; ví dụ dùng `demo-account` đã được chuẩn hóa từ trước.
- Dùng DB connection pool, timeout, retry có giới hạn và transaction policy đúng hệ DB.
- **Không tự đánh dấu lỗi record là “sai mật khẩu” trong telemetry**: cần phân loại nguyên nhân nội bộ nhưng trả phản hồi công khai an toàn.
- Đưa phép KDF vào một **worker pool** với concurrency và memory limit phù hợp. Dummy hash cũng tiêu thụ CPU/RAM.
- Hỗ trợ thêm **legacy profile được duyệt** nếu hệ thống đã có bản ghi cost cũ; không thay allowlist bằng “chấp nhận mọi tham số”.
- Hoàn tất account policy, MFA, quản lý session, kiểm tra rủi ro và chính sách recovery.
- Có bước rehash sau xác minh thành công nếu record dùng tham số cần nâng cấp.
- Xử lý không đồng bộ credential đã thay trong lúc request đang chạy, nhất là trước khi cấp quyền.
- Không coi một dòng `return True` trong hàm password step là quyền đăng nhập hoàn chỉnh.

**Đặc biệt về lỗi DB:** trong mẫu code, exception từ `conn.execute` được truyền lên tầng gọi để xử lý thành lỗi dịch vụ có kiểm soát, thay vì coi là mật khẩu không đúng. Trong production, không đưa stack trace hoặc câu truy vấn có dữ liệu nhạy cảm ra HTTP response.

### 8.2. Vì sao không chạy KDF sau khi vừa tìm thấy hash?

Nếu có một bản ghi `password_hash` không hợp lệ, không phải cứ đọc được string là có thể đưa ngay vào thư viện. Với Argon2id, metadata `memory_cost` lớn ngoài chính sách có thể gây áp lực RAM; với scrypt, `N/r/p` có thể gây lỗi memory; với PBKDF2, số vòng quá lớn gây CPU exhaustion.

Vì vậy validation và admission control phải xảy ra **trước** khi tiêu thụ tài nguyên lớn. Việc kiểm tra bằng parser chuẩn và allowlist profile là một phần của bước chuyển từ **đọc** sang **xác minh**.

## 9. Tài khoản không tồn tại và chống user enumeration

Nếu ứng dụng trả lỗi ngay khi không tìm thấy `login_key`, trong khi tài khoản có thật phải chạy Argon2id/scrypt/bcrypt/PBKDF2 đắt tiền, thời gian phản hồi có thể khác nhau rõ rệt. Đối thủ có thể sử dụng tín hiệu này để đoán **tài khoản tồn tại**, dù nội dung trả về giống nhau.

Một hướng thiết kế là sử dụng **dummy hash đã tạo sẵn**, đưa đường “không tồn tại” qua một phép verify có chi phí phù hợp. Tuy nhiên:

- Dummy hash phải được tạo trước và có scheme/cost rõ ràng; không tạo `hash(password)` ngẫu nhiên mới ở mỗi request.
- Không có phép verify dummy nào khiến tài khoản không tồn tại được đăng nhập, ngay cả khi ứng viên tình cờ khớp giá trị dummy.
- Độ trễ tra DB (hit/miss), cache, hash legacy, trạng thái account, MFA và hạ tầng vẫn có thể khác.
- Dummy KDF **làm tăng tải** khi bot thử nhiều username không tồn tại, nên phải đi qua anti-abuse và giới hạn đồng thời.
- Nên xem xét cùng với thông báo lỗi chung, status/header/body và các luồng đặt lại mật khẩu.

**Không coi dummy hash là bằng chứng toàn bộ endpoint constant-time.** Mục tiêu là giảm một kênh rò rỉ quan sát được theo mô hình đe dọa; phải thử nghiệm với request giả lập ở nhiều trạng thái.

### 9.1. Tài khoản bị vô hiệu hóa hoặc có MFA

Không dùng trạng thái tài khoản để làm lộ dữ liệu nhạy cảm trước khi kiểm tra quyền. Ví dụ, ở màn hình login công khai, thông báo “đây là tài khoản administrator đang bị khóa” có thể tiết lộ thông tin không cần thiết.

Nhưng cũng không cấp phiên chỉ vì password đúng: nếu tài khoản không đủ điều kiện, MFA chưa hoàn tất hoặc rủi ro yêu cầu step-up, vẫn phải tuân thủ chính sách. Thông điệp gửi người dùng cần cân bằng **không liệt kê tài khoản** và **trải nghiệm khôi phục an toàn**.

## 10. Đọc hash đúng, nhưng tài khoản đã đổi mật khẩu đồng thời?

### 10.1. Bản ghi là một snapshot tại thời điểm truy vấn

Giả sử request A bắt đầu login và đọc `credential_version=7`. Trong lúc KDF đang chạy, người dùng hoàn tất đổi mật khẩu ở request B, tăng version lên 8.

Nếu A vẫn cấp phiên dựa trên mật khẩu cũ, kết quả có thể trái với chính sách mong muốn (chẳng hạn thay mật khẩu được yêu cầu **vô hiệu hóa ngay xác thực bằng mật khẩu cũ**). Cách xử lý phụ thuộc thiết kế account/session của hệ thống.

Các cơ chế có thể cân nhắc:

- Đọc hoặc kiểm tra lại version/account status trước khi cấp phiên khi chính sách cần.
- Gắn phiên với epoch/version xác thực để hệ thống có thể thu hồi sau thay đổi credential.
- Khi rehash, cập nhật **có điều kiện** để không ghi đè credential mới.
- Chọn mô hình transaction hoặc optimistic concurrency phù hợp; không giữ transaction DB dài xuyên suốt một phép KDF tốn thời gian nếu không có lý do.

### 10.2. Ví dụ compare-and-swap khi rehash

Sau khi người dùng **được xác minh hợp lệ** và policy cho phép rehash, dùng mật khẩu vừa nhập để tạo hash **mới với salt mới**, sau đó ghi có điều kiện:

```sql
-- Ví dụ: chỉ cập nhật nếu credential chưa đổi trong lúc login.
UPDATE user_credentials
SET password_hash = :new_hash,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :old_credential_version;
```

Ứng dụng phải kiểm tra **số hàng cập nhật**. Nếu kết quả là 0, bản ghi đã đổi hoặc không còn hợp lệ; không tự ghi đè lần nữa. Nhánh này cần được kiểm tra theo chính sách login/session của sản phẩm.

**Không rehash bằng cách đưa digest cũ vào Argon2id rồi tuyên bố tương đương rehash từ password.** Muốn có password hash mới đúng nghĩa, cần mật khẩu mới/được xác minh với độ tin cậy phù hợp, hoặc quy trình reset được bảo vệ.

### 10.3. Lưu ý với bcrypt legacy

Khi di trú từ bcrypt từng **cắt ngầm đầu vào dài quá 72 byte**, một lần verify khớp có thể chỉ chứng minh tiền tố, không chứng minh phần suffix. Do đó, không nên tự động dùng toàn bộ password ứng viên dài để tạo một scheme mới rồi coi mọi byte đã được xác minh; cần đường step-up hoặc đặt mật khẩu mới theo đánh giá rủi ro.

## 11. KDF có cost cao và bảo vệ tài nguyên sau bước đọc

Đọc một string từ DB thường rẻ hơn việc kiểm tra password hash bằng KDF chậm. Khi triển khai, cần tính cả **hai giới hạn khác nhau**:

1. **Giới hạn đọc credential:** pool kết nối, timeout truy vấn, index, chống query flooding, tenant isolation.
2. **Giới hạn KDF:** CPU/RAM per verify, số tác vụ đồng thời, bounded queue/backpressure, cost profile được phép.

| KDF | Chi phí và rủi ro chính | Khi đọc record phải chú ý |
|---|---|---|
| **Argon2id** | RAM, băng thông bộ nhớ, CPU và thời gian | `m/t/p`, PHC version, memory ceiling, slot KDF |
| **scrypt** | N/r/p, RAM và CPU | Profile N/r/p được phép, overhead, `maxmem` nếu dùng API hỗ trợ |
| **bcrypt** | CPU với cost tăng theo lũy thừa | Variant, cost, giới hạn input thường 72 byte |
| **PBKDF2** | CPU và iterations | PRF/HMAC, iterations, salt, length; giới hạn số vòng |

Giới hạn đồng thời phải tính theo **tài nguyên chung thực tế**. Nếu pod có 4 process, mỗi process cho chạy 8 KDF đồng thời, tổng có thể tới 32. Đặc biệt với Argon2id/scrypt, phần bộ nhớ thuật toán của nhiều tác vụ cộng dồn có thể làm container OOM.

Khi HTTP request bị hủy nhưng KDF native vẫn đang chạy, không trả permit vào pool quá sớm. Permit cần gắn với **vòng đời công việc thực sự**, không chỉ vòng đời request.

## 12. Không tiết lộ hash qua log, API, trace hoặc cache

Một số đường lộ dữ liệu không rõ ràng ngay khi viết code:

| Đường rò rỉ | Ví dụ lỗi | Biện pháp |
|---|---|---|
| **HTTP response** | API profile dùng `SELECT *` rồi serialize cả `password_hash` | DTO/serializer allowlist chỉ trường công khai |
| **SQL logging** | Log statement và bind parameter chứa credential hash | Tắt/redact trường nhạy cảm, kiểm soát mức log |
| **ORM debug** | `repr(user)` hoặc dump object khi lỗi | Đánh dấu field nhạy cảm, dùng error logging có cấu trúc |
| **APM/tracing** | Gắn `password_hash` vào span attribute | Chỉ gửi scheme group, status, latency và mã lỗi tổng hợp |
| **Cache** | Hash được lưu trong cache không có kiểm soát quyền | Tránh cache không cần thiết; nếu có, giới hạn quyền/TTL/invalidation |
| **Backup/staging** | Copy DB thật sang môi trường phát triển | Dùng dữ liệu giả lập, quyền và lưu trữ được kiểm toán |
| **Support tool** | Nhân viên hỗ trợ có thể xem hash hoặc xuất hàng loạt | Chỉ hiển thị metadata được phép; không có raw credential |
| **Error page** | Thông báo exception chứa hash/SQL input | Phản hồi chung; telemetry nội bộ được làm sạch |

Hash không được coi là nội dung có thể công khai chỉ vì không giải mã được trực tiếp. Bản sao hash vẫn có thể được dùng cho các phép dò đoán ngoại tuyến.

### 12.1. Có thể log những gì?

Các chỉ số vận hành ít rủi ro hơn gồm:

- `credential_lookup_latency`, số lần lookup thành công/thất bại (dưới dạng số đếm tổng hợp).
- `password_verify_latency`, `kdf_queue_depth`, `kdf_active`.
- Nhóm thuật toán/cost **được tổng hợp** (không lưu hash raw).
- Lỗi parser/scheme không hỗ trợ, DB timeout và memory pressure (không kèm mật khẩu).
- Tỷ lệ rehash và migration theo phiên bản, lượng credential legacy còn lại.

Cần kiểm soát **cardinality và quyền riêng tư**: không gắn email/user ID/hash vào từng nhãn metric có thể truy cập rộng. Nếu cần điều tra từng sự kiện, dùng audit trail được phân quyền và giữ dữ liệu tối thiểu.

## 13. Những trường hợp lỗi cần fail closed

Một hệ thống xác thực nên quy định rõ phản ứng an toàn:

| Sự kiện | Xử lý mong muốn |
|---|---|
| Không tìm thấy tài khoản | Không cấp phiên; trả phản hồi chung và cân nhắc đường dummy |
| Password hash là null/rỗng | Không chuyển sang mật khẩu mặc định; lỗi dữ liệu hoặc recovery có kiểm soát |
| Prefix/scheme không hỗ trợ | Không tự fallback sang MD5/SHA-1; dùng luồng khôi phục/di trú |
| Hash quá dài hoặc sai encoding | Không parse vô hạn; lỗi có kiểm soát, ghi telemetry an toàn |
| Cost quá cao ngoài chính sách | Không chạy KDF với tài nguyên bất thường; xử lý lỗi tài nguyên |
| DB timeout hoặc mất kết nối | Không coi như verify thành công; phản hồi thất bại/lỗi dịch vụ phù hợp |
| KDF worker pool hết slot | Backpressure/timeout, không cấp phiên chỉ vì quá tải |
| Account bị vô hiệu hóa | Không cấp phiên dù password khớp; xử lý theo policy |
| MFA chưa hoàn tất | Không cấp phiên đã xác thực đầy đủ; giữ trạng thái challenge được bảo vệ |
| Credential đổi khi request đang chạy | Không ghi đè hash mới; xem lại policy cấp phiên |
| Rehash thất bại sau verify | Xử lý theo chính sách transaction; không làm sai dữ liệu credential hoặc cấp quyền ngoài policy |

**Fail closed** nghĩa là không biến điều kiện bất thường thành cấp quyền, **không** nghĩa là mọi lỗi phải được gộp thành “mật khẩu sai” trong log. Vận hành cần biết khác biệt giữa user nhập sai, dữ liệu hỏng và sự cố hạ tầng.

## 14. Tình huống thực hành: API trả nhầm password_hash

Một ứng dụng có endpoint profile trả toàn bộ ORM entity:

```python
# MÃ GIẢ SAI
def get_profile(user):
    return serialize(user)  # password_hash vô tình đi kèm
```

Trong cùng hệ thống, endpoint login dùng câu truy vấn:

```sql
SELECT * FROM user_credentials WHERE login_key = :login_key;
```

và ở trường hợp không tìm thấy tài khoản thì trả ngay, còn trường hợp tìm thấy sẽ verify Argon2id.

### Phân tích các lỗi

1. **Dữ liệu nhạy cảm bị xuất sang client:** hash không phải mật khẩu rõ nhưng hỗ trợ dò đoán ngoại tuyến.
2. **Quyền đọc không được giới hạn:** đường profile có thể đọc credential mà không cần.
3. **Quá nhiều cột trong query:** `SELECT *` tăng khả năng ORM object hoặc log vô tình chứa trường nhạy cảm.
4. **Timing khác nhau:** đường không có tài khoản bỏ qua KDF, tạo rủi ro liệt kê tài khoản.
5. **Có thể thiếu kiểm tra profile:** nếu parse Argon2id theo cost từ bản ghi mà không giới hạn, một record lỗi có thể gây quá tải.

### Hướng sửa

- Tách hoặc cô lập phần credential khỏi entity public profile; chỉ Auth service đọc hash.
- Dùng projection/DTO allowlist: response profile chỉ gồm những trường công khai cần thiết.
- Dùng truy vấn có tham số, chỉ lấy cột phục vụ xác thực.
- Đánh giá dummy hash tạo trước để giảm khác biệt timing, nhưng có admission control để tránh DoS.
- Kiểm tra scheme/cost/record trước KDF, giới hạn worker pool, rate limit và backpressure.
- Sau verify thành công, vẫn thực hiện account policy, MFA và session management.
- Kiểm tra log, trace, cache, backup để biết hash có từng bị lộ; nếu đã lộ, xử lý sự cố bảo mật, không chỉ sửa DTO.

**Câu hỏi tình huống:** Nếu hash từng xuất ra phía client, việc đổi code ngày hôm nay có làm bản sao cũ của hash biến mất không? **Không.** Phải đánh giá phạm vi rò rỉ, thời điểm, cost của hash, rủi ro mật khẩu bị đoán và các biện pháp ứng phó phù hợp.

## 15. Bộ kiểm thử tối thiểu cho thao tác đọc hash

Khi xây dựng luồng xác thực, nên dùng **tài khoản thử nghiệm** với các trạng thái chủ động tạo sẵn. Không dùng credential thật để xuất báo cáo hoặc thử thay đổi scheme.

| Kiểm thử | Kỳ vọng |
|---|---|
| Login key hợp lệ, password đúng | Đọc đúng credential, verify thành công; chưa cấp phiên nếu còn MFA |
| Login key hợp lệ, password sai | Trả lỗi chung, không ghi password/hash |
| Login key không tồn tại | Không cấp quyền, không lộ trạng thái qua thông báo hoặc chênh lệch timing dễ tránh |
| Input chứa ký tự SQL đặc biệt | Truy vấn có tham số, không thay đổi cú pháp SQL hoặc chọn nhầm account |
| Hai tenant có cùng login key | Luôn chọn đúng tenant đã được xác nhận |
| Hash sai format/sai version | Fail closed, phân loại lỗi nội bộ, không tự fallback scheme yếu |
| Hash có cost ngoài trần | Không cấp phát quá ngân sách; lỗi có kiểm soát |
| DB timeout, pool hết kết nối | Không coi như password sai trong telemetry, không cấp phiên |
| Tài khoản disabled/locked | Password đúng vẫn không được cấp phiên ngoài policy |
| Đổi password đồng thời với login | Kiểm tra chính sách version/epoch và CAS |
| Rehash ngay sau verify | Salt mới, cập nhật có điều kiện, giữ tương thích rollback |
| HTTP timeout trong lúc KDF chạy | Permit được trả khi KDF thật sự hoàn tất |
| User profile và support API | Không response hoặc log `password_hash` |
| Phần lớn user đang dùng hash legacy | Verifier đúng profile được duyệt; migration không khóa tài khoản hàng loạt |
| Load test và bot traffic giả lập | CPU/RAM, KDF queue và độ trễ giữ trong giới hạn thiết kế |

### Những metric nên theo dõi

Để xử lý hiệu năng và rủi ro xác thực, nên tách **DB lookup latency** với **KDF verify latency**, cũng như queue wait và toàn API p95/p99. Một hệ thống có lookup nhanh nhưng KDF queue dài cần xử lý khác một hệ thống DB index kém hoặc pool kết nối cạn.

Khi điều chỉnh cost Argon2id/scrypt, phải nhìn memory peak cùng số tác vụ đồng thời. Với bcrypt/PBKDF2, giám sát CPU/throughput cũng quan trọng. Các số đo cần được xem dưới tải thật và tình huống suy giảm, không chọn cost theo laptop phát triển.

## 16. Checklist triển khai và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Password hash chỉ được đọc ở ranh giới **Auth service** hoặc thành phần được phân quyền; không trả raw hash cho client/profile/support mặc định.
- [ ] Query lookup có tham số và dùng đúng login key/tenant/credential hiện hành.
- [ ] Không dùng `SELECT *` khi chỉ cần các cột phục vụ xác thực.
- [ ] Đã thống nhất chuẩn hóa **định danh**; không tự ý sửa Unicode/trim **mật khẩu**.
- [ ] Hash lưu đủ scheme, version, cost, salt, digest hoặc format tự mô tả được thư viện hỗ trợ.
- [ ] Trước KDF có kiểm tra cấu trúc, độ dài và allowlist profile legacy được phép.
- [ ] Password được verify bằng **salt/cost đã lưu**, không sinh salt mới khi xác minh.
- [ ] Không tự chọn verifier theo độ dài hex hoặc thử fallback xuống thuật toán yếu.
- [ ] Đường tài khoản không tồn tại giảm rủi ro enumeration, có anti-abuse và ngân sách dummy KDF nếu dùng.
- [ ] DB lỗi, hash lỗi, cost quá cao và tài nguyên cạn được xử lý fail closed.
- [ ] Đã phân quyền DB, bảo vệ backup/cache/trace và không log password/hash/token.
- [ ] Đã kiểm tra trạng thái account, MFA và chính sách phiên trước khi cấp quyền.
- [ ] Có cách kiểm tra credential version và rehash qua compare-and-swap.
- [ ] KDF worker pool, memory/CPU budget, bounded queue và cancellation đã được thử dưới tải.
- [ ] Đã chuẩn bị canary/rollback cho scheme mới và kế hoạch migration hash yếu.

**Câu hỏi tự kiểm tra:**

1. Đọc password hash có nghĩa đọc được mật khẩu gốc từ DB không? Vì sao?
2. Tại sao hash vẫn là dữ liệu nhạy cảm nếu không thể giải mã thành mật khẩu?
3. Vì sao query login cần dùng placeholder và lựa chọn tối thiểu cột?
4. Tình huống đa tenant có thể lấy nhầm credential như thế nào nếu thiếu tenant scope?
5. Khác biệt giữa password hash tự mô tả và schema lưu riêng salt/iterations là gì?
6. Sau khi đọc hash Argon2id, vì sao không nên đưa ngay `m/t/p` bất kỳ vào verifier?
7. Tại sao không sinh salt mới khi verify nhưng phải sinh salt mới khi rehash?
8. Đối với một account không tồn tại, dummy hash giải quyết vấn đề gì và làm phát sinh chi phí nào?
9. Lỗi DB và password mismatch nên giống hay khác nhau ở HTTP response và telemetry nội bộ?
10. Nếu mật khẩu được đổi khi một login đang verify hash cũ, ứng dụng cần kiểm soát gì?
11. Vì sao một rehash an toàn phải dùng cập nhật có điều kiện?
12. Khi chuyển từ bcrypt sang Argon2id, vấn đề giới hạn 72 byte của bcrypt cũ ảnh hưởng gì?
13. Những vị trí nào ngoài SQL query có thể làm lộ password hash?
14. Một endpoint chỉ dùng KDF rất mạnh nhưng không chống bot và không có concurrency limit sẽ gặp nguy cơ gì?

**Ghi nhớ:** “Đọc password hash” là **truy xuất đúng credential nhạy cảm để xác minh phía server**, không phải đọc lại mật khẩu. Làm đúng bước này đòi hỏi query có tham số và phạm vi tài khoản/tenant chính xác, phân quyền tối thiểu, không rò rỉ hash qua API/log, kiểm tra metadata/cost trước khi tiêu thụ KDF và xử lý lỗi fail closed. Chỉ sau khi verifier xác nhận password ứng viên khớp theo **salt, thuật toán và cost của bản ghi đã lưu**, hệ thống mới được tiếp tục chính sách MFA/rủi ro và cấp phiên; rehash nếu cần là một thao tác **tạo hash mới với salt mới**, được cập nhật có điều kiện.
