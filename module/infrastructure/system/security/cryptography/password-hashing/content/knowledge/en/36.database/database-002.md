# Column type và độ dài: thiết kế cột database để lưu password verifier an toàn

Khi thiết kế bảng tài khoản, một lựa chọn tưởng như nhỏ — `password_hash VARCHAR(60)` hay `password_hash TEXT` — có thể quyết định việc hệ thống **có xác minh được mật khẩu sau khi nâng cấp thuật toán hay không**. Một cột được tạo từ thời bcrypt có thể chỉ đủ chỗ cho chuỗi hash dài 60 ký tự, nhưng sau khi chuyển sang Argon2id, bản ghi mới thường dài hơn. Nếu driver, ORM, migration hoặc database cắt chuỗi, người dùng có thể không đăng nhập được; nếu ứng dụng lặng lẽ thử lại bằng thuật toán yếu, lỗi dữ liệu có thể trở thành lỗi bảo mật.

Trong hệ thống password hashing, thứ lưu ở CSDL nên là **password verifier**: kết quả của thuật toán chuyên dụng như **Argon2id, bcrypt, scrypt hoặc PBKDF2**, cùng salt, chi phí tính toán và metadata cần thiết. Đây **không phải mật khẩu bản rõ**, cũng không phải ciphertext có thể giải mã để lấy lại mật khẩu. Các lớp **rate limiting, MFA, bảo vệ luồng reset và kiểm soát phiên** vẫn cần thiết dù thiết kế cột đã đúng.

Bài **“Column type và độ dài”** thuộc chương **Database** tập trung vào cách chọn kiểu dữ liệu, giới hạn kích thước, collation, encoding, ràng buộc, index và migration schema để lưu verifier lâu dài. Mục tiêu là vừa **không làm hỏng hash**, vừa **không cho dữ liệu sai hoặc tham số độc hại tiêu tốn CPU/RAM vô hạn**, đồng thời giữ khả năng nâng cấp work factor và thuật toán.

## 1. Chính xác thì cột phải lưu gì?

Trước khi chọn `VARCHAR` hay `TEXT`, cần xác định **hợp đồng dữ liệu** giữa thư viện hash và tầng database.

| Dữ liệu | Có nên lưu trong cột verifier? | Vì sao |
| --- | --- | --- |
| Mật khẩu người dùng bản rõ | **Không** | Có thể bị đọc trực tiếp khi lộ CSDL/backup |
| SHA-256 trực tiếp của mật khẩu | **Không cho thiết kế mới** | Quá nhanh cho dò đoán ngoại tuyến, không phải password KDF thích hợp |
| Chỉ digest Argon2id không có salt/cost | **Không nên** | Khó hoặc không thể verify/nâng cấp nếu metadata bị thiếu |
| Encoded verifier Argon2id kiểu PHC | **Có, thường ưu tiên** | Tự mô tả thuật toán, salt, chi phí và digest |
| Encoded verifier bcrypt | **Có nếu hỗ trợ bcrypt** | Format thường chứa variant, cost, salt và kết quả |
| Record scrypt/PBKDF2 có version, salt, cost và digest | **Có** | Cần định dạng rõ vì API thấp cấp không tự cung cấp format chung |
| Pepper hoặc khóa HMAC bí mật | **Không lưu cạnh verifier** | Pepper phải tách khỏi CSDL, được quản lý trong secret manager/HSM |
| Mã MFA, reset token, refresh token | **Không nhét vào cột verifier** | Những bí mật này có mục đích và vòng đời độc lập |

Một **encoded verifier** là chuỗi có thể đọc bởi thư viện hoặc wrapper được phê duyệt; ứng dụng đưa chuỗi đó vào hàm `verify(stored, candidate)`. **Không so mật khẩu ứng viên với nội dung cột bằng SQL**, không tạo lại một hash với salt mới rồi dùng `=` để so.

### Một cột tự mô tả hay nhiều cột metadata?

Có hai hướng hợp lệ:

- **Một cột encoded verifier**: nhận toàn bộ chuỗi PHC hoặc format được chuẩn hóa của thư viện; đây thường là cách dễ dùng với API cấp cao và thuận lợi khi rehash.
- **Nhiều cột có version rõ ràng**: lưu `algorithm`, `salt`, `cost`, `digest`, `encoding_version` riêng, nếu hệ thống dùng primitive cấp thấp hoặc có ràng buộc tích hợp. Phải bảo đảm cập nhật nguyên tử và không trộn metadata của hai lần hash.

Với hệ thống mới dùng Argon2id, **ưu tiên một encoded verifier tự mô tả**, kết hợp trường `credential_version` để quản lý cập nhật cạnh tranh. Với dữ liệu legacy hỗn hợp, có thể cần thêm `scheme` hoặc bản ghi version riêng để định tuyến hàm xác minh.

## 2. Độ dài từng loại password verifier

Không có một độ dài cố định cho mọi thuật toán.

| Thuật toán/format | Kích thước thường gặp | Vì sao có thể thay đổi? |
| --- | --- | --- |
| **bcrypt encoded hash** | Thường **60 ký tự ASCII** cho nhiều variant chuẩn | Format/version thư viện; wrapper hoặc metadata bổ sung có thể khác |
| **Argon2id PHC string** | Ví dụ **97 ký tự ASCII** với salt 16 byte, digest 32 byte, `m=65536,t=3,p=1` | Độ dài salt/digest, số chữ số cost/version, cách encode |
| **scrypt** | **Không có một chiều dài encoded chung** cho mọi thư viện | Có implementation trả raw bytes, có wrapper format riêng/PHC-like |
| **PBKDF2** | **Không có một chiều dài encoded chung** | PRF, iterations, salt length, dkLen, base64/hex và format framework |
| **Dữ liệu legacy/wrapper** | Có thể lớn hơn đáng kể | Scheme prefix, key ID, pepper version, JSON/envelope hoặc metadata khác |

Ví dụ một Argon2id PHC string có cấu trúc:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Đây chỉ là **mẫu định dạng**; chuỗi giữa dấu ngoặc nhọn là placeholder, không phải bản ghi hash hợp lệ.

Nếu salt dài **16 byte** được biểu diễn bằng Base64 **không padding**, nó có **22 ký tự**. Digest dài **32 byte** có **43 ký tự**. Với phần prefix và chữ số cost ở trên, tổng chiều dài minh họa là **97 ký tự**. Nhưng thay salt, digest hoặc tăng số chữ số tham số sẽ thay đổi tổng dài.

**Bcrypt 60 ký tự không phải lý do chọn `VARCHAR(60)` cho cả hệ thống password hashing.** Nó làm schema phụ thuộc cứng vào một format hiện tại và gây rủi ro trong migration.

### Vì sao cần lưu cả cost, salt và algorithm?

Trong lúc đăng ký, ví dụ:

\[
V=\operatorname{Argon2id}(P,\mathrm{salt},m,t,p).
\]

Khi đăng nhập, thư viện phải tính theo **salt và tham số đã tạo `V`**, không dùng m/t/p mặc định mới. Nếu CSDL chỉ giữ digest mà mất salt/cost, việc thay đổi tham số trong tương lai có thể làm những account cũ không verify được.

Salt **không cần được giấu**; cần ngẫu nhiên, độc lập cho từng verifier và lưu nhất quán. Pepper (nếu có) là bí mật khác, không lưu trong cùng row như một giá trị có thể đọc được bởi người truy cập database.

## 3. Độ dài ký tự khác độ dài byte

Khái niệm “độ dài” có thể là:

- **Số ký tự** theo định nghĩa của database hoặc ngôn ngữ.
- **Số byte** được lưu trong encoding thực tế.
- **Dung lượng tối đa của kiểu cột**, có thể tính theo byte, code unit hoặc ký tự tùy hệ quản trị.
- **Kích thước bản ghi toàn hàng**, gồm metadata và overhead lưu trữ.

| Ví dụ | Độ dài ký tự | Độ dài byte UTF-8 |
| --- | ---: | ---: |
| `argon2id` | 8 | 8 |
| `$2b$12$...` với toàn ASCII | Bằng số ký tự | Bằng số ký tự |
| `mật khẩu` | 8 ký tự Unicode theo cách đếm codepoint | Nhiều hơn 8 byte |
| Emoji hoặc ký tự ngoài ASCII | Tùy chuỗi/grapheme | Có thể 4 byte cho một Unicode codepoint UTF-8 |

Encoded hash PHC và bcrypt dùng **bảng ký tự ASCII**, nên trong format thông thường **một ký tự tương ứng một byte**. Mật khẩu **đầu vào** có thể chứa Unicode và dùng nhiều byte; **không dùng cùng giới hạn byte cho password input và verifier output**.

### Bảng so sánh cách DB hiểu kiểu cột

| Database | Kiểu phổ biến | Điểm cần nhớ |
| --- | --- | --- |
| **PostgreSQL** | `VARCHAR(n)`, `TEXT`, `BYTEA` | `VARCHAR(n)` giới hạn số ký tự; `TEXT` không có n cố định; `octet_length()` đo byte |
| **MySQL/MariaDB** | `VARCHAR(n)`, `TEXT`, `VARBINARY(n)` | `VARCHAR(n)` biểu diễn số ký tự theo charset, giới hạn byte/row vẫn tồn tại; `VARBINARY(n)` tính bằng byte |
| **SQLite** | `TEXT`, `BLOB`, khai báo `VARCHAR(n)` | Trong bảng thường, `VARCHAR(n)` **không tự cưỡng chế** giới hạn n; cần `CHECK` hoặc validation |
| **SQL Server** | `VARCHAR(n)`, `NVARCHAR(n)`, `VARBINARY(n)` | Đơn vị giới hạn khác nhau tùy kiểu/encoding; `NVARCHAR(n)` liên quan UTF-16 code units |

**Thiết kế schema phải dựa trên quy tắc của DB thật**, không suy rằng `VARCHAR(255)` có cùng giới hạn byte và cùng collation trên mọi hệ.

## 4. Chọn TEXT, VARCHAR hay VARBINARY?

Không có một kiểu duy nhất tối ưu mọi môi trường. Nên hỏi: verifier được lưu dưới dạng **chuỗi ASCII có format** hay **byte nhị phân thô**?

| Lựa chọn | Phù hợp khi | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| **TEXT + CHECK byte length** | PostgreSQL, lưu encoded PHC/bcrypt/PBKDF2 | Linh hoạt nâng thuật toán; không bị khóa vào 60/255 ký tự | Phải có validation/size cap và kiểm soát dữ liệu |
| **VARCHAR(512/1024) đã kiểm tra** | Hệ thống dùng format đã xác định và hạn chế kích thước | Schema thể hiện giới hạn; dễ tích hợp ORM | `n` có thể là ký tự; cần kiểm tra collation và migration |
| **VARBINARY(512/1024)** | Muốn lưu **byte ASCII đã encode** hoặc record nhị phân với so sánh byte-exact | Không chịu ảnh hưởng collation; giới hạn theo byte | Driver/ORM phải encode/decode nhất quán, tránh dữ liệu nhị phân không hợp lệ |
| **BINARY(n) cố định** | Record nhị phân thực sự có độ dài tuyệt đối cố định | Cột có độ dài cố định | Có thể padding, không hợp với PHC độ dài thay đổi; **thường không phù hợp** |
| **Chỉ lưu raw digest trong cột cố định** | Hệ thống đã thiết kế metadata tách riêng, có test format | Có thể tiết kiệm một ít dung lượng | Không được làm mất salt/cost/version; tăng độ phức tạp |

**Khuyến nghị mang tính thiết kế:** dùng **encoded verifier nguyên vẹn** từ thư viện; trên PostgreSQL có thể dùng `TEXT` với `CHECK octet_length`, trên MySQL có thể chọn `VARBINARY` để giữ phép so sánh byte-exact hoặc `VARCHAR` với collation đã đánh giá. Kích thước ví dụ **512 hoặc 1024 byte** là **giới hạn vận hành để cân nhắc**, không phải chuẩn bắt buộc hay bảo đảm đủ cho mọi định dạng trong tương lai.

### Vì sao không cứ chọn TEXT không giới hạn?

`TEXT` giúp tránh cắt hash hợp lệ, nhưng không có nghĩa ứng dụng được phép nhận một record dài hàng chục megabyte và truyền thẳng vào thư viện KDF. Một verifier bất thường có thể làm parser tiêu tốn tài nguyên hoặc chứa tham số được sửa thành cost rất lớn.

Do đó, **độ dài cột**, **giới hạn kích thước dữ liệu của ứng dụng** và **allowlist cost/format trước KDF** là ba lớp khác nhau:

1. Cột lưu đúng mọi format đã phê duyệt.
2. Tầng ghi/đọc loại dữ liệu không đúng loại, không đúng encoding và vượt giới hạn.
3. Tầng verify chỉ cho chạy thuật toán, phiên bản, salt/digest length và work factor nằm trong chính sách.

Đừng chọn một cột không giới hạn rồi coi đó là thay thế kiểm tra bảo mật.

## 5. Ví dụ PostgreSQL: TEXT với ràng buộc byte length

Ví dụ một bảng credential riêng cho các account có **mật khẩu local**. Những tài khoản SSO/passwordless có thể **không có row** trong bảng này; không cần tạo một hash rỗng để lấp cột.

```sql
-- PostgreSQL: schema minh họa, giả định accounts(id) dùng UUID.
CREATE TABLE local_password_credentials (
    account_id UUID PRIMARY KEY REFERENCES accounts(id),
    password_verifier TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1
        CHECK (credential_version >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT password_verifier_octets CHECK (
        octet_length(password_verifier) BETWEEN 1 AND 1024
    )
);
```

**Ý nghĩa:**

- `TEXT` cho phép phát triển định dạng mà không phụ thuộc vào `VARCHAR(60)`.
- `octet_length()` đặt **giới hạn byte thực tế**, không chỉ số ký tự.
- `NOT NULL` và giới hạn tối thiểu tránh record trống trong bảng chỉ chứa password credential.
- `credential_version` phục vụ CAS khi đổi/reset mật khẩu hoặc rehash sau login.
- `account_id` là khóa tra cứu; **không tạo index trên chính password verifier chỉ để phục vụ login**.

Khi cần đổi cost hoặc thuật toán, ứng dụng tạo encoded verifier mới từ **mật khẩu đã được xác minh đúng hoặc mật khẩu mới trong quy trình reset**, rồi cập nhật cột cùng version trong một transaction phù hợp.

### TEXT có làm DB lưu mọi hash ngoài hàng không?

Không nên kết luận chỉ từ tên kiểu `TEXT`. PostgreSQL có cơ chế lưu trữ và nén/TOAST theo kích thước row và thuộc tính cột; với verifier ngắn, việc dùng `TEXT` không đồng nghĩa mọi giá trị phải được lưu tách ra khỏi hàng. **Đo hiệu quả schema trên workload thật**, không chọn `CHAR(60)` để tối ưu trên một giả định không được kiểm chứng.

### Có cần index password_verifier?

Thông thường **không**. Đăng nhập tìm account theo một **định danh ổn định đã được chuẩn hóa** (ví dụ username/email key trong bảng account), lấy verifier rồi chạy KDF ở tầng ứng dụng. Index trên toàn chuỗi hash làm tăng footprint và không giúp kiểm tra password đúng/sai.

Nếu cần tìm các verifier legacy để báo cáo, hãy dùng metadata như `scheme`/`policy_version` hoặc quét tổng hợp theo quy trình được phép; không thu thập hash vào một hệ thống phân tích chỉ để thống kê.

## 6. Ví dụ MySQL: VARCHAR và VARBINARY có đánh đổi khác nhau

MySQL thường có collation **không phân biệt chữ hoa/thường hoặc dấu** cho chuỗi text. Trong khi đó, các ký tự ở digest Base64/PHC/bcrypt **phân biệt chính xác byte và chữ hoa/thường**.

Nếu verifier dùng trong một điều kiện SQL bằng phép so chuỗi (ví dụ thao tác CAS) và cột có collation không phân biệt chữ hoa/thường, hai chuỗi **khác byte** có thể được xem là bằng nhau. Điều này có thể khiến ràng buộc so sánh verifier hoạt động không như mong muốn.

### Lựa chọn A: VARBINARY cho encoded verifier

```sql
-- MySQL/InnoDB: ví dụ account_id BIGINT phù hợp schema hiện có.
-- Ứng dụng chuyển encoded verifier ASCII thành bytes trước khi ghi
-- và decode ASCII chính xác khi đọc để đưa vào password KDF API.
CREATE TABLE local_password_credentials (
    account_id BIGINT UNSIGNED NOT NULL,
    password_verifier VARBINARY(1024) NOT NULL,
    credential_version BIGINT UNSIGNED NOT NULL DEFAULT 1,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (account_id)
) ENGINE=InnoDB;
```

Ưu điểm của `VARBINARY`:

- Giữ **byte-exact**; không áp dụng collation text.
- Giới hạn `1024` được hiểu là **byte**.
- Phù hợp với PHC/bcrypt/PBKDF2 record sau khi ứng dụng encode ASCII có kiểm tra.

Nhược điểm: ORM/driver có thể trả về `bytes` thay vì `str`. Phải **decode ASCII nghiêm ngặt**; không tự dùng `decode(errors="ignore")` hoặc sửa chuỗi hash theo Unicode normalization. Cũng phải kiểm tra hệ thống có bật SQL strict mode và xử lý vượt giới hạn bằng lỗi chứ không cắt dữ liệu im lặng.

### Lựa chọn B: VARCHAR với charset/collation được xét kỹ

```sql
-- MySQL: phương án text nếu ứng dụng/driver muốn lưu ASCII string.
-- Chọn charset/collation sau khi kiểm tra khả năng tương thích.
CREATE TABLE local_password_credentials_text (
    account_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    password_verifier VARCHAR(1024)
        CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    credential_version BIGINT UNSIGNED NOT NULL DEFAULT 1
) ENGINE=InnoDB;
```

`ascii_bin` giúp phân biệt các chữ cái theo collation nhị phân của bộ ký tự ASCII, nhưng **không được đồng nhất mọi quy tắc so sánh chuỗi với so sánh byte hoàn toàn**, nhất là các vấn đề padding/trailing-space tùy collation/phiên bản. Nếu hệ thống cần CAS dựa vào chính chuỗi verifier, có thể dùng **`VARBINARY` hoặc `credential_version`** để tránh phụ thuộc vào collation text.

**Không thay đổi collation toàn database chỉ để sửa một cột verifier** nếu việc đó ảnh hưởng email, username, tìm kiếm hoặc unique index của các trường khác. Chọn type/collation cho **cột này** theo đặc tính exactness và test trên phiên bản MySQL/MariaDB thật.

## 7. SQLite và hệ thống kiểu dữ liệu linh hoạt

Ở SQLite, khai báo `VARCHAR(60)` trong bảng thông thường **không có nghĩa giá trị dài hơn 60 ký tự sẽ tự bị từ chối**. SQLite dùng type affinity, và chiều dài khai báo của `VARCHAR(n)` không cưỡng chế giống nhiều hệ khác.

Một lựa chọn là dùng `TEXT` kèm kiểm tra loại dữ liệu và byte length:

```sql
-- SQLite: schema demo; cần chọn cách diễn đạt theo version thực.
CREATE TABLE local_password_credentials (
    account_id INTEGER PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    credential_version INTEGER NOT NULL DEFAULT 1,
    CHECK (typeof(password_verifier) = 'text'),
    CHECK (length(CAST(password_verifier AS BLOB)) BETWEEN 1 AND 1024),
    CHECK (credential_version >= 1)
);
```

Vì encoded verifier được kỳ vọng là **ASCII**, byte length và ký tự phải tương ứng. Dù vậy, ứng dụng vẫn nên kiểm tra `encode("ascii")`; ràng buộc byte length không xác nhận chuỗi là PHC/bcrypt hợp lệ.

Nếu dùng SQLite **STRICT tables** trên phiên bản hỗ trợ, có thể có thêm kiểm soát kiểu dữ liệu, nhưng vẫn cần giới hạn chiều dài và validation riêng. Không tự giả định mọi tùy chọn SQLite đều giống PostgreSQL/MySQL.

## 8. Collation và case sensitivity: nguy cơ khó nhìn thấy

Password verifier là **dữ liệu encoded chính xác**, không phải chuỗi văn bản để so khớp ngôn ngữ tự nhiên.

Giả sử hai digest Base64 chỉ khác chữ hoa/thường:

```text
...$aBcD12xy
...$AbCd12xy
```

Chúng **khác byte** và có thể đại diện cho những kết quả mật mã khác nhau. Một collation case-insensitive có thể đánh giá chúng bằng nhau trong một phép so sánh SQL, tùy DB/cấu hình.

### Tác động vận hành

1. **Không dùng `WHERE password_verifier = :candidate` để xác minh mật khẩu**; luôn đọc verifier rồi gọi password KDF verify.
2. **Khi CAS bằng verifier cũ**, cột/biểu thức phải có so sánh chính xác hoặc ưu tiên CAS theo `credential_version` đã được tăng nhất quán.
3. **Không tự lower-case hash**, normalize, trim hay “chuẩn hóa” encoded verifier.
4. **Không dùng chỉ mục/tìm kiếm full-text** trên password verifier.
5. **Không chọn collation cho hash dựa trên collation email**; hai loại dữ liệu có mục đích khác nhau.

PostgreSQL `TEXT` với so sánh thông thường có cơ chế khác MySQL và có thể bị ảnh hưởng bởi lựa chọn collation đặc biệt. **Không khẳng định mọi text comparison của mọi DB đều byte-exact**. Nếu có CAS hoặc bộ lọc dựa trên giá trị hash, hãy kiểm chứng kết quả dưới collation thực tế của schema.

### Vì sao ưu tiên CAS theo version?

Khi rehash diễn ra đồng thời với đổi/reset mật khẩu, `credential_version` giúp phát hiện bản ghi đã thay đổi mà không cần dựa vào việc so toàn bộ verifier:

```sql
-- Pseudocode: tất cả đường ghi credential đều phải tăng version.
UPDATE local_password_credentials
SET password_verifier = :new_encoded_verifier,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :version_observed_during_verify;
```

Nếu cập nhật **0 hàng**, không ghi đè cưỡng bức: mật khẩu có thể đã được đổi trên thiết bị khác. Sau khi verify một mật khẩu cũ, **không cấp session dựa vào bản ghi đã stale** nếu tài khoản đã reset trong lúc đó.

## 9. Bản ghi tự mô tả và metadata bổ sung

Encoded verifier Argon2id thường chứa thuật toán, phiên bản, salt, cost và digest. Tuy nhiên, có thể cần metadata ngoài chuỗi để điều phối migration:

| Trường | Khi hữu ích | Điều phải tránh |
| --- | --- | --- |
| `password_verifier` | Luôn cần với local password | Không sửa nội dung bằng thủ thuật string/SQL |
| `credential_version` | Rehash-on-login, đổi/reset cạnh tranh | Không bỏ tăng version ở bất kỳ đường ghi nào |
| `scheme` | Database chứa legacy PBKDF2/bcrypt/Argon2id khác format | Không để nhãn scheme và thực tế verifier mâu thuẫn |
| `policy_version` | Theo dõi chuẩn hóa Unicode, cost và rollout | Không coi nhãn là bằng chứng bảo mật nếu chưa kiểm tra hash |
| `pepper_key_id` | Rotation có kiểm soát khi có pepper | **Không lưu pepper secret** vào DB |
| `updated_at` | Theo dõi biến động và audit | Không dùng timestamp thay thế CAS version nếu cần nguyên tử |
| `needs_reset` / trạng thái riêng | Đánh dấu tài khoản phải recovery an toàn | Không mở đường bypass xác thực |

Không nên tạo thêm cột chỉ để chứa **salt lặp lại** hoặc cost đã nằm trong PHC, trừ khi hệ thống có nhu cầu và đảm bảo **một nguồn sự thật**. Dữ liệu metadata trùng nhau dễ bị lệch sau migration hoặc sửa tay.

### Một bảng hay nhiều bảng?

Với ứng dụng có SSO/passwordless và mật khẩu local, tách **bảng credential local** khỏi bảng account có thể làm rõ chính sách `NOT NULL`. Nếu dùng một bảng `users` duy nhất, `password_verifier NULL` có thể có ý nghĩa “tài khoản không có local password”, khác hoàn toàn chuỗi rỗng hoặc hash hỏng. Quy tắc đăng nhập phải phân biệt rõ:

- `NULL`: không có credential local, theo thiết kế account.
- Chuỗi rỗng: thường là **dữ liệu lỗi** và không được coi như một hash hợp lệ.
- Chuỗi encoded đúng format: có thể thử xác minh theo allowlist.
- Format không nhận diện: xử lý `AUTH_UNAVAILABLE` hoặc recovery, không mặc định là password sai.

**Không chuyển các tài khoản SSO thành mật khẩu rỗng** để thỏa mãn schema.

## 10. Tính chiều dài dựa trên thư viện thật, không dựa vào phỏng đoán

Một bộ kiểm thử cần tạo **verifier mẫu với đúng phiên bản thư viện và tham số sản xuất dự kiến**, sau đó đo số **byte ASCII** thực tế.

Ví dụ Python dùng `argon2-cffi`:

```python
from argon2 import PasswordHasher, Type


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: chỉ là profile minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

password = "Passphrase kiểm thử, không dùng trên tài khoản thật"
encoded_verifier = hasher.hash(password)

encoded_bytes = encoded_verifier.encode("ascii", errors="strict")

assert encoded_verifier.startswith("$argon2id$")
assert hasher.verify(encoded_verifier, password)
assert len(encoded_bytes) <= 1024

# Với PHC v=19, m=65536,t=3,p=1, salt=16, digest=32
# đầu ra thường có 97 byte ASCII; hãy đo thực tế mỗi build.
print({
    "format": "argon2id",
    "verifier_length_bytes": len(encoded_bytes),
    "maximum_column_bytes": 1024,
})

# Chỉ in LENGTH của verifier tổng hợp, không in password/hash
# của người dùng thật vào log hay metrics.
```

**Chiều dài 97 là của profile trên**, không phải một hằng số bảo mật bất biến. Nếu library thay salt length, digest length, format hoặc version, **test phải phát hiện sự khác biệt** và nhóm phát triển xem xét lại schema trước khi ghi production.

### Công thức Base64 không padding

Với một chuỗi nhị phân `n` byte, số ký tự Base64 **không padding** là:

\[
\left\lceil \frac{4n}{3}\right\rceil.
\]

Do đó salt 16 byte cần 22 ký tự và digest 32 byte cần 43 ký tự. Cộng thêm prefix, dấu phân tách, số chữ số tham số và những metadata khác để có độ dài encoded verifier.

**Không dùng công thức này áp đặt cho bcrypt hoặc mọi format scrypt/PBKDF2.** Bcrypt có alphabet/format riêng; PBKDF2 có thể dùng hex, Base64 có padding hoặc format của framework. Hãy dùng **output thật của thư viện được phê duyệt** làm nguồn để test length.

## 11. Python: validate encoding, độ dài và profile trước verify

DB constraint chỉ là **một hàng rào**. Khi đọc credential, ứng dụng cần biết record có đúng loại và thuộc profile được phép sử dụng hay không trước khi chạy KDF tốn RAM/CPU.

Ví dụ dưới đây **chỉ hỗ trợ** Argon2id PHC v=19 với salt 16 byte, digest 32 byte, có ba bộ tham số đã được đánh giá. Nó không phải parser PHC tổng quát và **không được dùng để từ chối tùy tiện verifier hợp lệ thuộc format khác của hệ thống thật**.

```python
import re
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


MAX_VERIFIER_BYTES = 1024
ALLOWED_ARGON2_PROFILES = {
    (32768, 2, 1),     # Ví dụ legacy
    (65536, 3, 1),     # Ví dụ baseline
    (131072, 3, 1),    # Ví dụ canary đã được hỗ trợ đọc
}

# Chỉ một tập con định dạng PHC do ứng dụng này ghi.
ARGON2_PATTERN = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]{0,7}),"
    r"t=([1-9][0-9]{0,2}),p=([1-9][0-9]{0,2})"
    r"\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}"
)


class CheckStatus(str, Enum):
    MATCH = "password_match_pending_other_factors"
    MISMATCH = "password_mismatch"
    UNAVAILABLE = "hash_unavailable"


@dataclass(frozen=True)
class ValidatedVerifier:
    text: str
    memory_kib: int
    passes: int
    lanes: int


def validate_argon2_record(raw: str | bytes) -> ValidatedVerifier:
    if isinstance(raw, bytes):
        if not 1 <= len(raw) <= MAX_VERIFIER_BYTES:
            raise ValueError("Invalid encoded verifier byte length")
        text = raw.decode("ascii", errors="strict")
    elif isinstance(raw, str):
        encoded = raw.encode("ascii", errors="strict")
        if not 1 <= len(encoded) <= MAX_VERIFIER_BYTES:
            raise ValueError("Invalid encoded verifier byte length")
        text = raw
    else:
        raise TypeError("Unsupported verifier type")

    match = ARGON2_PATTERN.fullmatch(text)
    if match is None:
        raise ValueError("Unsupported PHC layout")

    profile = tuple(map(int, match.groups()))
    if profile not in ALLOWED_ARGON2_PROFILES:
        raise ValueError("KDF profile is not approved")

    return ValidatedVerifier(text, *profile)


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_password(candidate: str, raw: str | bytes) -> CheckStatus:
    # Tầng HTTP và admission control phải giới hạn input bytes,
    # rate limit và số phép KDF đồng thời trước hàm này.
    if not isinstance(candidate, str):
        return CheckStatus.UNAVAILABLE

    try:
        verifier = validate_argon2_record(raw)
    except (TypeError, ValueError, UnicodeError):
        return CheckStatus.UNAVAILABLE

    try:
        matched = hasher.verify(verifier.text, candidate)
    except VerifyMismatchError:
        return CheckStatus.MISMATCH
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return CheckStatus.UNAVAILABLE

    return CheckStatus.MATCH if matched else CheckStatus.MISMATCH


# Bản ghi thử nghiệm tổng hợp.
test_password = "Mật khẩu kiểm thử có dấu"
record = hasher.hash(test_password)

assert verify_password(test_password, record) is CheckStatus.MATCH
assert verify_password("password sai", record) is CheckStatus.MISMATCH
assert verify_password(test_password, record.encode("ascii")) is CheckStatus.MATCH

# Sửa tham số cost => phải bị từ chối trước khi chạy KDF.
tampered = record.replace("m=65536", "m=99999999")
assert verify_password(test_password, tampered) is CheckStatus.UNAVAILABLE
```

### Giới hạn của parser minh họa

Nó chỉ chấp nhận **một định dạng từ một nhóm salt/digest/profile cụ thể**. Các PHC string khác có thể vẫn hợp lệ theo thuật toán nhưng không thuộc chính sách của hệ thống này. Với production:

- Dùng thư viện/parser đã được đánh giá, hỗ trợ các record **đang tồn tại** trong CSDL.
- Validate tất cả thuật toán, variant, version, cost và giới hạn tổng tài nguyên; không chỉ dựa vào regex.
- Phân biệt `MISMATCH` với `UNAVAILABLE`, không tính lỗi record hoặc RAM thành mật khẩu sai.
- Kiểm thử giới hạn byte trước khi parse, đồng thời xác nhận salt/digest encoding canonical nếu yêu cầu.
- Có **KDF concurrency cap**: profile có trong allowlist không tự đồng nghĩa server còn RAM để chạy nó.

**Không log `raw`, `record` hoặc `candidate` để debug parser.** Có thể log một request ID, mã lỗi an toàn, policy version và cost bucket tổng hợp trong phạm vi quyền truy cập phù hợp.

## 12. Truncation: dữ liệu bị cắt có thể khóa người dùng

Một nguy cơ trực tiếp là column/schema quá ngắn hoặc middleware tự cắt:

```text
Thư viện tạo:    $argon2id$v=19$m=65536,t=3,p=1$...$...
ORM chỉ nhận:    60 ký tự đầu
Database lưu:    chuỗi chưa có đủ salt/digest hoặc metadata
Khi đăng nhập:   parser báo invalid/missing data
```

Nếu verifier bị cắt sau khi tạo:

- **Không thể “bù” phần còn thiếu** từ những ký tự còn lại, trừ khi có bản copy nguyên vẹn được bảo vệ.
- Thử lại với hash bị cắt không phải verify đúng.
- Nếu dữ liệu cũ đã bị hỏng, có thể phải **khôi phục từ bản sao hợp lệ** hoặc cho người dùng **đặt lại mật khẩu** qua quy trình xác thực.
- Không được bỏ lỗi và chấp nhận mật khẩu hoặc thay bằng SHA-256 nhanh.

### Truncation có thể xảy ra ở những tầng nào?

| Tầng | Ví dụ lỗi | Cách phát hiện |
| --- | --- | --- |
| **Schema** | `VARCHAR(60)` trong lúc writer tạo PHC dài hơn | Migration/test trước rollout |
| **ORM model** | Khai báo max length khác database | Kiểm tra model, validation và migration |
| **Driver/parameter binding** | Chuyển đổi charset/bytes sai hoặc giới hạn buffer | Round-trip test với verifier thật |
| **SQL mode** | Cắt hoặc cảnh báo thay vì raise lỗi ở một cấu hình | Bật chế độ nghiêm ngặt phù hợp; test khi vượt giới hạn |
| **Import/ETL/CSV** | Chuỗi có ký tự `$` hoặc dấu phân tách bị sửa | Round-trip fixtures, checksums của fixture tổng hợp |
| **API serialization** | Cắt field khi chuyển qua service khác | Test JSON/binary encoding nhất quán |
| **Manual migration** | `LEFT(password_hash, 60)` để “giữ tương thích” | Cấm sửa dữ liệu mật mã theo chuỗi tùy tiện |

**Không cho phép “lưu thành công nhưng bị cắt”.** Đối với verifier, kết quả nên là **nguyên vẹn hoặc lỗi rõ ràng**; đừng dùng `truncate=True` hay tương đương.

## 13. Đổi schema mà không làm gián đoạn xác thực

Giả sử hệ thống đang có:

```sql
-- PostgreSQL, trạng thái cũ của ví dụ
-- users.password_verifier VARCHAR(60)
```

Muốn chuyển sang Argon2id, không nên bắt đầu bằng việc bật writer Argon2id rồi mới mở rộng cột.

### Chiến lược expand → deploy → write → verify → contract

1. **Inventory:** đo số lượng, min/max và phân bố độ dài verifier theo scheme; xác nhận có record không hợp lệ/truncated hay không.
2. **Expand schema:** mở rộng cột thành `TEXT` hoặc `VARCHAR` đủ lớn, thêm giới hạn byte với phương án tương thích legacy.
3. **Triển khai read/verify support:** các instance hiện hành và phiên bản có thể rollback phải đọc được bcrypt legacy và Argon2id mới.
4. **Đo round-trip:** ghi và đọc lại fixture tổng hợp với salt/cost/digest dự kiến; so **byte-exact**.
5. **Bật writer mới theo canary:** đăng ký/reset/rehash tạo Argon2id; quan sát write errors, verify errors và latency.
6. **Rehash-on-login:** khi password cũ verify đúng, tạo hash mới từ password ấy, CAS update và tăng credential version.
7. **Đánh giá rollback:** không quay về binary chỉ đọc `VARCHAR(60)`/bcrypt nếu đã có record PHC mới.
8. **Contract cẩn thận:** chỉ xóa cột/format legacy sau khi có kế hoạch cho tài khoản chưa nâng cấp và backup cũ.

### Ví dụ mở rộng cột trong PostgreSQL

```sql
-- Ví dụ thay đổi kiểu cột sau khi đã đánh giá lock,
-- độ lớn bảng, downtime và cơ chế migration của tổ chức.
ALTER TABLE users
  ALTER COLUMN password_verifier TYPE TEXT;

-- Có thể triển khai CHECK constraint theo pha nếu bảng lớn.
ALTER TABLE users
  ADD CONSTRAINT users_password_verifier_length CHECK (
    password_verifier IS NULL
    OR octet_length(password_verifier) BETWEEN 1 AND 1024
  ) NOT VALID;

-- Chỉ validate sau khi đã kiểm tra dữ liệu cũ.
ALTER TABLE users
  VALIDATE CONSTRAINT users_password_verifier_length;
```

Vì `users` có thể chứa tài khoản SSO, ví dụ cho phép `NULL`; với bảng local credentials riêng có thể dùng `NOT NULL`. **Không chạy migration DDL trực tiếp trên bảng production lớn khi chưa ước lượng khóa, tải và phương án rollback.** Dù đổi `VARCHAR` sang `TEXT` trong PostgreSQL thường có thể tránh viết lại toàn bộ dữ liệu trong một số trường hợp, vẫn có lock và tác động vận hành phải được kiểm chứng.

### MySQL khi thay từ VARCHAR sang VARBINARY

Chuyển text sang binary cần kiểm tra **byte thực tế**:

- Encoded verifier hiện tại có hoàn toàn ASCII không?
- Driver sẽ tiếp tục truyền và nhận `bytes` đúng như contract mới không?
- Cấu hình charset/collation có từng sửa dữ liệu không?
- Bảng lớn có cần online schema change hoặc thời gian bảo trì không?
- Nếu có instance cũ cùng chạy, chúng có đọc được loại cột mới không?

**Không cho rằng `ALTER TABLE ... VARBINARY` tự động sửa mọi lỗi collation hoặc dữ liệu đã bị cắt trong quá khứ.** Cần thử nghiệm bằng fixture và đọc lại toàn bộ byte.

## 14. Đo dữ liệu hiện trạng trước khi migration schema

Điều tra độ dài verifier có thể dùng query **tổng hợp** mà không xuất từng hash.

PostgreSQL:

```sql
-- Chỉ báo cáo thống kê, không SELECT verifier đầy đủ.
SELECT
    COUNT(*) AS total_local_credentials,
    MIN(octet_length(password_verifier)) AS min_bytes,
    MAX(octet_length(password_verifier)) AS max_bytes,
    AVG(octet_length(password_verifier)) AS avg_bytes
FROM local_password_credentials;
```

MySQL:

```sql
SELECT
    COUNT(*) AS total_local_credentials,
    MIN(OCTET_LENGTH(password_verifier)) AS min_bytes,
    MAX(OCTET_LENGTH(password_verifier)) AS max_bytes,
    AVG(OCTET_LENGTH(password_verifier)) AS avg_bytes
FROM local_password_credentials;
```

SQLite:

```sql
SELECT
    COUNT(*) AS total_local_credentials,
    MIN(length(CAST(password_verifier AS BLOB))) AS min_bytes,
    MAX(length(CAST(password_verifier AS BLOB))) AS max_bytes
FROM local_password_credentials;
```

Những query này không đưa password verifier từng account ra màn hình, nhưng **thống kê cũng cần phân quyền và giới hạn công bố khi nhóm rất nhỏ**. Nếu cần tìm record lỗi cụ thể để khắc phục, dùng công cụ điều tra có kiểm soát, không dump toàn bộ hash vào ticket hoặc spreadsheet.

### Đếm theo scheme có đáng tin không?

Nếu bảng có `scheme` được server quản lý, có thể nhóm thống kê theo thuật toán để lập kế hoạch capacity/migration. Tuy nhiên, scheme bị ghi sai có thể không phản ánh format thực. Cần kiểm tra tính nhất quán bằng quy trình an toàn, không dùng việc “không có dòng lỗi” để suy tự động rằng mọi bản ghi có thể verify.

## 15. Kết nối với rehash-on-login và CAS

Khi tăng work factor hoặc đổi bcrypt/PBKDF2 sang Argon2id, cột phải đủ chỗ **trước khi** rehash tạo record mới.

```mermaid
flowchart TD
    A[Đăng nhập nhận candidate password] --> B[Lookup account theo ID/email canonical]
    B --> C[Đọc encoded verifier + credential_version]
    C --> D[Validate format, bytes và KDF cost allowlist]
    D --> E{Record hợp lệ và đủ capacity?}
    E -->|Không| F[AUTH_UNAVAILABLE / recovery theo policy]
    E -->|Có| G[Password KDF verify theo salt/cost đã lưu]
    G --> H{Password khớp?}
    H -->|Không| I[AUTH_FAILED chung]
    H -->|Có| J{Được phê duyệt rehash?}
    J -->|Không| K[Tiếp tục MFA, session policy]
    J -->|Có| L[Tạo encoded hash mới, salt mới]
    L --> M[Kiểm tra byte length rồi CAS update]
    M --> N{CAS thành công?}
    N -->|Có| K
    N -->|Không| O[Stale credential; kiểm tra lại trước cấp phiên]
```

**Không hash lại chuỗi hash cũ rồi coi đó là hash của mật khẩu gốc.** Rehash chuẩn cần mật khẩu ứng viên đã được verify đúng; nếu account không hoạt động và phải bỏ legacy, dùng luồng đặt lại mật khẩu được xác minh.

**Không dùng `check_needs_rehash()` làm điều kiện duy nhất** để ghi hash theo cost hiện tại: khi rollback tham số, “khác cấu hình” không đồng nghĩa verifier cũ yếu hơn. Policy nâng cấp phải độc lập để tránh tự downgrade.

### Một UPDATE an toàn cần kiểm tra gì?

- Password đã được verify đúng với phiên bản credential được đọc.
- Hash mới được thư viện tạo và đã kiểm tra định dạng/độ dài.
- Dữ liệu DB được ghi **nguyên tử** cùng `credential_version`.
- Nếu CAS thất bại, không ghi đè credential mới từ reset/đổi mật khẩu.
- Khi cấp session, không dựa vào một credential version đã bị thay đổi trong lúc xác thực; vẫn hoàn thành MFA.

## 16. Schema constraints không thay thế kiểm tra bảo mật

Ví dụ `CHECK octet_length(password_verifier) <= 1024` chỉ ngăn record quá dài. Nó **không** xác minh:

- Chuỗi thuộc Argon2id v=19 hoặc bcrypt variant nằm trong allowlist.
- Salt được tạo bằng CSPRNG và không trùng có chủ đích.
- Work factor nằm trong chính sách tài nguyên đã đo.
- Password đã được xác minh đúng trước khi rehash.
- Pepper có key version đúng và còn trong secret manager.
- Chuỗi không bị lỗi logic dù vẫn có độ dài hợp lệ.
- Thư viện KDF có đủ RAM/CPU khi chạy dưới tải.

Không nên cố đưa **toàn bộ parser PHC và chính sách Argon2id** vào SQL CHECK bằng một regex phức tạp nếu điều đó khó duy trì hoặc gây khác biệt giữa database và thư viện. Có thể dùng **DB constraint cho loại/độ dài cơ bản**, còn parser thư viện và allowlist ở tầng dịch vụ cho chính sách bảo mật chi tiết.

### Dữ liệu hợp lệ về độ dài nhưng không thể verify

Một record có thể dài đúng 97 byte nhưng có chữ số cost bị đổi hoặc digest bị sửa. Độ dài chính xác không chứng minh tính hợp lệ. Khi gặp lỗi:

- **Mismatch:** mật khẩu ứng viên không khớp verifier hợp lệ.
- **Malformed/unsupported:** record không thể xác minh an toàn; cần điều tra/recovery, không giả làm mismatch.
- **Out of resources:** không đủ bộ nhớ/CPU/pepper; không được coi là mật khẩu sai hoặc cho đăng nhập.

Không tăng bộ đếm sai mật khẩu chỉ vì DB lưu một record hỏng.

## 17. Unicode và byte limit của mật khẩu khác hash output

Một lỗi phổ biến là đồng nhất:

```text
max password bytes       = 1024
max encoded verifier     = 1024
```

Dù hai giá trị tình cờ giống nhau, **chúng là hai chính sách độc lập**. Giới hạn input password nhằm tránh chuỗi quá dài gây tiêu tốn tài nguyên, còn giới hạn verifier nhằm bảo vệ schema, parser và công suất KDF.

### Mật khẩu Unicode

Khi người dùng nhập một passphrase có dấu tiếng Việt, byte UTF-8 có thể dài hơn số ký tự. Nếu ứng dụng chọn chuẩn hóa NFC trước khi tạo hash, phải áp dụng nhất quán khi verify theo **input policy version**; đừng tự chuyển NFC/NFKC hoặc trim sau khi đã có hàng triệu record.

### Bcrypt legacy 72 byte

Nhiều implementation bcrypt có giới hạn lịch sử **72 byte** cho password input. Phiên bản khác nhau có thể cắt hoặc từ chối input quá dài. Đây là **giới hạn mật khẩu đưa vào bcrypt**, **không phải** chiều dài của encoded bcrypt verifier (thường 60 ký tự ASCII). Không được trộn hai con số.

Trong migration sang Argon2id, phải kiểm thử cả dữ liệu legacy có Unicode và mật khẩu vượt 72 byte theo hành vi cũ, không tự cắt mật khẩu mới hoặc silently normalize để làm vừa một giới hạn cũ.

## 18. Security posture của database và backup

Dù chỉ lưu hash, CSDL password verifier vẫn là **dữ liệu nhạy cảm**. Nếu đối thủ lấy được dump, họ có thể thử đoán ngoại tuyến dựa trên salt/metadata/cost đã lưu.

Các lớp bảo vệ cần đi kèm:

| Lớp | Mục tiêu |
| --- | --- |
| **Least privilege** | Chỉ service xác thực và nhân sự được ủy quyền có quyền đọc verifier |
| **Tách role** | Service thông thường không cần đọc password verifier nếu không làm xác thực |
| **TLS giữa dịch vụ và DB** | Bảo vệ dữ liệu truyền qua mạng |
| **Encryption at rest / backup** | Giảm một số rủi ro với ổ lưu và bản backup |
| **Retention và snapshot inventory** | Biết còn bản hash legacy nào trong backup |
| **Kiểm toán truy cập** | Phát hiện đọc hàng loạt credential trái phép |
| **Không export full hash vào analytics** | Hạn chế tạo các bản sao mật mã ngoài DB |
| **Secret manager/HSM cho pepper** | Tách khóa bí mật khỏi kho verifier |

**Mã hóa CSDL khi lưu không thay thế password hashing.** Trong một số dạng xâm nhập, đối thủ có quyền truy cập dữ liệu ở tầng ứng dụng đã giải mã và vẫn lấy được verifier. Vì vậy phải có KDF chuyên dụng, salt riêng và work factor phù hợp.

Không lưu pepper, reset token bản rõ hay session token vào cột password verifier chỉ vì “có sẵn chỗ”. Mỗi loại secret có vòng đời và cơ chế thu hồi khác nhau.

## 19. Quan sát chất lượng schema mà không lộ hash

Một dashboard migration có thể theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `password_verifier_length_bytes_max` | Độ dài lớn nhất được lưu trong tập được phép theo dõi |
| `password_verifier_length_distribution` | Nhận biết tăng độ dài khi triển khai Argon2id/format mới |
| `credential_scheme_count` | Số account theo thuật toán/cost policy |
| `credential_write_rejected_total` | Số lần schema/validator từ chối verifier |
| `password_verify_invalid_format_total` | Phát hiện parser/encoding/migration lỗi |
| `password_verify_resource_error_total` | Phát hiện KDF thiếu CPU/RAM hoặc lỗi runtime |
| `password_rehash_cas_conflict_total` | Phát hiện cập nhật cạnh tranh với reset/đổi password |
| `login_p95_p99` | Theo dõi ảnh hưởng chi phí KDF đến người dùng |
| `database_error_by_column` | Phân biệt lỗi schema với mismatch thực |

**Không log giá trị encoded verifier đầy đủ** để debug `VARCHAR too short`. Log tên field, policy version, số byte dự kiến và mã lỗi an toàn. Không dùng password thật để tạo fixture kiểm thử.

Khi thống kê số record lỗi, phải báo cáo theo phạm vi/tập mẫu rõ ràng. Một lỗi write bị reject **không có nghĩa** tài khoản đã được tạo thành công; transaction đăng ký/đổi mật khẩu cần rollback và thông báo phù hợp.

## 20. Ma trận kiểm thử column type và độ dài

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Bcrypt encoded hash 60 ký tự | Lưu/đọc nguyên vẹn nếu hệ thống hỗ trợ bcrypt |
| Argon2id PHC profile hiện hành | Lưu/đọc byte-exact với salt/digest đầy đủ |
| Argon2id có cost nhiều chữ số hơn | Cột đủ chỗ hoặc từ chối rõ trước write |
| Salt/hash length thay đổi có chủ đích | Schema test phát hiện độ dài mới và xác nhận giới hạn |
| PBKDF2/scrypt wrapper hợp lệ | Không giả định mọi record chỉ dài 60/97 ký tự |
| Record 1.024 byte nếu policy cho phép | Lưu và đọc nguyên vẹn |
| Record 1.025 byte | Bị từ chối rõ, **không cắt** còn 1.024 byte |
| Raw bytes không phải ASCII với parser PHC | Từ chối, không decode bỏ lỗi |
| MySQL collation không phân biệt chữ hoa | Không sử dụng nó cho so sánh byte-exact verifier |
| MySQL VARBINARY round-trip | Byte trả về trùng byte đầu vào; ORM không tự chuyển Unicode |
| SQLite `VARCHAR(60)` | Test chứng minh n khai báo không phải validation thực |
| PostgreSQL `TEXT` với CHECK | Giới hạn bằng `octet_length()` đúng theo chính sách |
| Bản ghi PHC malformed nhưng độ dài đúng | Parser/verify phân loại unavailable, không fail-open |
| PHC khai báo memory cost cực lớn | Từ chối trước KDF, không gây OOM |
| Salt bị sửa hoặc digest bị cắt | Không đăng nhập thành công, có kênh recovery hợp lệ |
| Rehash legacy sang Argon2id | Cột chứa hash mới, CAS tăng version |
| Rehash đồng thời reset password | Không ghi đè mật khẩu mới |
| Rollback sau khi viết Argon2id mới | Phiên bản/tuyến rollback vẫn verify được record mới |
| SSO/passwordless không có local credential | Không tạo chuỗi hash rỗng giả |
| Kiểm tra log và backup | Không rò plaintext/pepper/token/full verifier qua telemetry |
| KDF chịu tải đồng thời | RAM/CPU và hàng đợi nằm trong ngân sách đã benchmark |

### Test round-trip phải so sánh byte

Khi tạo một verifier **tổng hợp**, nên:

1. Encode thành ASCII bytes nếu schema dùng `VARBINARY`, hoặc giữ `str` ASCII nếu dùng `TEXT/VARCHAR`.
2. Ghi qua **đúng driver/ORM path** của production vào môi trường thử nghiệm.
3. Đọc lại bằng đúng application stack.
4. So sánh **byte-exact** với verifier ban đầu.
5. Gọi `verify` với mật khẩu fixture đúng và sai.
6. Lặp lại sau migration schema, nâng dependency và rollback.

**Không lấy thành công của một `INSERT` làm bằng chứng dữ liệu không bị cắt**. Cần đọc lại và xác minh.

## 21. Sai lầm phổ biến khi thiết kế cột verifier

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `VARCHAR(60)` vì bcrypt luôn dài 60 | Không đủ khi chuyển sang Argon2id hoặc wrapper | Thiết kế theo các format đang và sẽ hỗ trợ |
| Lưu chỉ raw digest, bỏ salt/cost | Không thể verify hoặc migrate dễ dàng | Lưu encoded verifier tự mô tả |
| Chọn `CHAR(255)` cho PHC | Có padding và giả định length cố định | Dùng type độ dài biến thiên hoặc byte storage |
| Chọn `TEXT` rồi không kiểm soát length | Record sai/lớn tiêu tốn tài nguyên | Byte cap ở DB và app, cost allowlist |
| Nhầm `VARCHAR(n)` là n byte trên mọi DB | Lỗi schema và encoding | Hiểu quy tắc DB, đo `octet_length` |
| Dùng cột case-insensitive để CAS hash | Có thể xem hai verifier khác byte là bằng nhau | CAS version, binary type/collation được kiểm thử |
| Tự `lowercase`/`trim` encoded hash | Đổi dữ liệu mật mã, verify thất bại | Lưu byte nguyên vẹn |
| Cắt verifier trước khi insert | Người dùng không đăng nhập được | Reject lỗi rõ ràng, không truncate |
| Coi SQLite `VARCHAR(60)` có enforcement | Test khác production, dữ liệu sai không bị chặn | CHECK/validation riêng |
| Ghi verifier mới trước khi mở rộng schema | Write failure hoặc data corruption | Expand schema và verify support trước |
| Rollback về binary không đọc PHC mới | Người đã nâng cấp mất khả năng đăng nhập | Verify-before-write rollout |
| So sánh password với cột bằng SQL | Sai bản chất password KDF, thiếu salt/metadata | Lookup account rồi dùng thư viện verify |
| Tạo index trên toàn verifier để “tăng tốc login” | Tăng overhead, không giúp verify | Index theo account ID/email canonical |
| Thêm pepper vào cột verifier | Pepper bị lộ cùng DB | Secret manager/HSM và key version |
| Nhầm 72 byte input bcrypt với 60 ký tự output | Giới hạn sai và migration lỗi | Phân biệt input byte policy với encoded hash length |
| Coi hash malformed là password sai | Che lỗi, khóa nhầm account | Phân loại lỗi record và recovery an toàn |
| In full hash ra log khi lỗi | Tăng phạm vi dữ liệu bị lộ offline | Chỉ log metadata an toàn |
| Dùng `credential_version` nhưng quên tăng khi reset | CAS không phát hiện thay đổi | Mọi đường ghi phải tăng version nguyên tử |

## 22. Bài tập tình huống

### Tình huống A — Cột bcrypt 60 ký tự

Ứng dụng trước đây dùng bcrypt và có cột `password_hash VARCHAR(60)`. Sau khi bật Argon2id, nhiều tài khoản mới không đăng nhập được.

**Câu hỏi:** Nên kiểm tra và sửa theo trình tự nào?

**Gợi ý trả lời:** Xác định chuỗi PHC được tạo và số byte thực tế, kiểm tra ORM/driver/SQL mode và cột có cắt dữ liệu không. Mở rộng schema, xác nhận round-trip byte-exact rồi mới bật writer Argon2id; record đã hỏng cần phục hồi bản nguyên vẹn hoặc reset hợp lệ.

### Tình huống B — Cột TEXT có nghĩa “không cần giới hạn”?

Một nhóm chuyển verifier sang `TEXT` và cho mọi record đi thẳng vào thư viện Argon2id mà không kiểm tra cost.

**Câu hỏi:** Vẫn còn rủi ro nào?

**Gợi ý trả lời:** Record có thể có memory cost rất lớn hoặc malformed, gây DoS trước khi xác minh. Cần max byte length, parser/allowlist thuật toán/chi phí và giới hạn concurrency trước KDF.

### Tình huống C — MySQL và collation

Hệ thống MySQL có cột hash dùng collation case-insensitive. Khi CAS so sánh verifier cũ, hai chuỗi khác nhau chỉ bởi chữ hoa/thường có thể được xử lý như bằng nhau.

**Câu hỏi:** Vì sao nguy hiểm?

**Gợi ý trả lời:** Encoded digest phân biệt byte; collation text có thể làm CAS sai. Dùng `credential_version` được tăng ở mọi đường ghi hoặc `VARBINARY`/phép so sánh byte-exact đã được kiểm chứng.

### Tình huống D — 1024 ký tự có phải 1024 byte?

Một cột `VARCHAR(1024)` và một `VARBINARY(1024)` được nhóm phát triển xem là giống hệt nhau.

**Câu hỏi:** Điểm khác biệt?

**Gợi ý trả lời:** `VARCHAR` có khái niệm ký tự và charset/collation, `VARBINARY` tính bằng byte và so sánh binary. Với PHC ASCII chiều dài thường trùng, nhưng DB/driver/khả năng CAS khác. Phải kiểm chứng loại cột thực tế.

### Tình huống E — SQLite không báo lỗi khi ghi dài

Một môi trường test dùng SQLite `VARCHAR(60)` vẫn ghi được PHC Argon2id gần 100 ký tự. Trên MySQL production, record bị từ chối.

**Câu hỏi:** Vì sao khác nhau?

**Gợi ý trả lời:** SQLite thường không cưỡng chế `n` của `VARCHAR(n)`. Schema/test cần có CHECK/validation độc lập và chạy integration test trên DB cùng loại với production.

### Tình huống F — Thêm salt ở cột riêng rồi mất metadata

Một migration chỉ giữ raw Argon2id digest và xóa trường m/t/p với lý do “đã có salt riêng”.

**Câu hỏi:** Tác động?

**Gợi ý trả lời:** Verify cần đúng salt, cost và thuật toán/phiên bản đã dùng. Nếu mất metadata, có thể không xác minh được; ưu tiên encoded verifier tự mô tả hoặc schema metadata có tính nguyên tử.

### Tình huống G — CAS rehash và reset

Request A vừa verify bcrypt và đang tính Argon2id. Request B đặt mật khẩu mới, nhưng A ghi hash sau đó vào cột đã mở rộng mà không kiểm tra version.

**Câu hỏi:** Schema mới đã đủ an toàn chưa?

**Gợi ý trả lời:** Chưa. Cần CAS trên `credential_version` và kiểm tra bản ghi không đổi; không để A khôi phục mật khẩu cũ hoặc cấp phiên theo credential stale.

### Tình huống H — Log để điều tra VARCHAR quá ngắn

Khi database báo lỗi `Data too long`, lập trình viên ghi toàn bộ encoded verifier và mật khẩu người dùng vào log để debug.

**Câu hỏi:** Nên thay thế bằng gì?

**Gợi ý trả lời:** Log mã lỗi, số byte của verifier, tên cột, scheme/policy version và request ID an toàn; dùng hash **tổng hợp** ở staging để tái hiện. Không log plaintext password, pepper hoặc verifier production đầy đủ.

## 23. Checklist chốt schema password verifier

1. **Xác định đúng dữ liệu:** cột lưu encoded password verifier, không lưu mật khẩu bản rõ hoặc encryption key.
2. **Chọn thuật toán có thể nâng cấp:** Argon2id/scrypt/bcrypt/PBKDF2 theo policy, salt riêng và work factor đã benchmark.
3. **Ưu tiên format tự mô tả:** algorithm/version/cost/salt/digest, tránh raw digest không có metadata.
4. **Đo chiều dài đầu ra thật:** dùng thư viện/phiên bản/format được phê duyệt với fixture tổng hợp.
5. **Thiết kế headroom:** TEXT/CHECK hoặc VARCHAR/VARBINARY đủ cho các format hiện có và dự kiến; 512/1024 chỉ là ví dụ.
6. **Phân biệt byte và ký tự:** PostgreSQL `octet_length`, MySQL `OCTET_LENGTH`, SQLite `length(CAST(... AS BLOB))`.
7. **Kiểm tra collation/encoding:** bảo toàn ASCII verifier byte-exact, không lower/trim/normalize.
8. **Không chọn CHAR cố định:** tránh padding/giới hạn do format dài biến thiên.
9. **Ràng buộc ở DB:** NULL/empty semantics rõ, giới hạn byte phù hợp và credential_version có giá trị hợp lệ.
10. **Validate ở service:** allowlist algorithm/version/cost/salt/hash length trước khi chạy KDF; giới hạn input.
11. **Kiểm thử trên DB thật:** driver/ORM round-trip, strict SQL mode, case sensitivity và oversized write.
12. **Không index full verifier:** index theo account ID/định danh canonical, không verify password bằng SQL equality.
13. **Tách pepper/token:** pepper ở secret manager/HSM, reset/session token theo bảng và vòng đời riêng.
14. **Expand-before-write:** mở rộng schema và triển khai reader tương thích trước khi bật format mới.
15. **Rehash đúng thời điểm:** chỉ sau verify đúng hoặc reset có xác thực, tạo salt mới và CAS update.
16. **Rollback tương thích:** code có thể rollback vẫn đọc được verifier đã ghi trong canary.
17. **Xử lý malformed rõ ràng:** invalid hash/resource failure không phải password mismatch; không fail-open.
18. **Bảo vệ CSDL/backup:** least privilege, truyền/mã hóa phù hợp, audit và kiểm kê legacy backups.
19. **Metric không lộ bí mật:** length distribution, scheme count, write rejection và KDF errors tổng hợp.
20. **Review định kỳ:** sau nâng library, thay salt/hash length, đổi work factor, chuyển DB hoặc bổ sung thuật toán.

**Một cột password verifier tốt phải bảo toàn chính xác dữ liệu mật mã và đủ linh hoạt để tồn tại qua nhiều thế hệ thuật toán.** Đừng khóa thiết kế vào `VARCHAR(60)` chỉ vì đang dùng bcrypt; hãy chọn kiểu lưu phù hợp với encoded verifier, đo **byte length** và kiểm chứng **round-trip byte-exact** trên database thật. Đồng thời, giới hạn độ dài/cost trước KDF, bảo vệ collation và CAS, triển khai schema theo hướng **expand-before-write** và chỉ rehash sau xác minh hợp lệ. Các chi tiết database này không thay thế Argon2id, salt và rate limiting; chúng giúp những biện pháp đó **tiếp tục hoạt động chính xác khi dữ liệu, thư viện và hạ tầng thay đổi**.
