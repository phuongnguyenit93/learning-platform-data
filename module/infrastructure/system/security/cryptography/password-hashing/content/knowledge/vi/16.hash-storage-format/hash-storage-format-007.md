# Độ dài field database khi lưu password hash

## 1. Vì sao độ dài cột là một quyết định bảo mật?

Trong hệ thống đăng nhập, trường `password_hash` trong cơ sở dữ liệu **không nên chứa mật khẩu gốc**. Nó chứa một *password verifier* — dữ liệu để thư viện kiểm tra mật khẩu người dùng nhập. Với các thuật toán như **Argon2id, bcrypt, scrypt và PBKDF2**, một verifier thường cần kèm **thuật toán, salt ngẫu nhiên, tham số chi phí và kết quả dẫn xuất**.

Vì vậy, việc chọn kiểu và độ dài cột lưu trữ **không thể chỉ dựa trên** độ dài mật khẩu được phép nhập, số bit đầu ra của hàm băm hoặc tên thuật toán hiện dùng.

Một số lỗi thường xảy ra:

- Cột `CHAR(60)` đủ cho bcrypt nhưng **không đủ** khi chuyển sang một chuỗi Argon2id kiểu PHC.
- Cột `VARCHAR(64)` được thiết kế cho SHA-256 dạng hex, dẫn đến lỗi khi hệ thống thay bằng password KDF an toàn.
- Thư viện hoặc driver **cắt chuỗi hash** vì giới hạn độ dài, khiến người dùng không thể đăng nhập dù mật khẩu đúng.
- Định dạng lưu trữ **bỏ salt hoặc tham số cost**, buộc ứng dụng đoán cấu hình cũ và có nguy cơ xác minh sai.
- Cơ sở dữ liệu/ORM dùng kiểu, collation hoặc thao tác chuẩn hóa làm **thay đổi chuỗi verifier** vốn phải được bảo toàn nguyên vẹn.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chủ đề này kết nối **lưu hash an toàn**, **nâng cấp thuật toán/chi phí**, và **bảo vệ luồng đăng nhập**. Một password KDF mạnh vẫn trở nên khó vận hành nếu schema không lưu được đúng kết quả và metadata của nó.

> **Nguyên tắc:** Lưu **nguyên vẹn dữ liệu xác minh và tham số cần thiết**, chọn kích thước cột có dư địa nâng cấp, từ chối dữ liệu vượt giới hạn rõ ràng và kiểm tra đọc lại. **Không bao giờ cắt âm thầm** chuỗi password hash.

## 2. Phân biệt bốn loại độ dài dễ bị nhầm

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Độ dài mật khẩu người dùng** | 15 ký tự Unicode, 80 byte UTF-8 | Đầu vào bí mật trước khi băm; chịu chính sách mật khẩu và giới hạn thư viện |
| **Độ dài salt** | 16 byte = 128 bit | Salt ngẫu nhiên riêng mỗi lần tạo hash, thường được mã hóa để lưu |
| **Độ dài kết quả KDF** | 32 byte = 256 bit | Kết quả dẫn xuất nhị phân trước khi biểu diễn bằng hex/Base64 |
| **Độ dài trường DB** | 60, 97, 255, 512 hoặc 1024 ký tự | Dung lượng để lưu **toàn bộ định dạng verifier**, gồm tiền tố, cost, salt và hash nếu được đóng gói |

Hai ví dụ giúp thấy khác biệt:

1. bcrypt thông dụng xuất ra một chuỗi **60 ký tự ASCII**, dù mật khẩu người dùng có thể chỉ dài 12 ký tự.
2. Argon2id có thể xuất kết quả thô dài **32 byte**, nhưng chuỗi định dạng PHC chứa cả thuật toán, tham số, salt và kết quả nên có thể dài **khoảng 97 ký tự** với một cấu hình ví dụ.

Nói cách khác, **32 byte đầu ra không có nghĩa cột `VARCHAR(32)` là đủ**, và **digest SHA-256 64 ký tự hex không phải lý do để đặt cột password hash dài 64**.

### Byte, ký tự và bộ nhớ

Một hash được biểu diễn bằng chuỗi ASCII như `$argon2id$...` thường có **mỗi ký tự đúng một byte khi mã hóa UTF-8**. Tuy nhiên:

- `VARCHAR(n)` trong nhiều hệ quản trị tính giới hạn theo **số ký tự**, còn giới hạn theo byte có thể do encoding, kiểu dữ liệu hoặc engine quyết định.
- `CHAR(n)` có thể gây **đệm khoảng trắng** và hành vi so sánh đặc thù, không thuận tiện cho chuỗi hash độ dài biến đổi.
- Password Unicode có thể dài hơn khi tính theo byte UTF-8, nhưng đây là **vấn đề đầu vào trước KDF**; không nên lấy giới hạn byte của password làm độ dài cột verifier.
- Khi lưu dạng binary, phải dùng kiểu phù hợp như `BYTEA`/`VARBINARY` và biết chắc **metadata đặt ở đâu**; không tự thay chuỗi PHC bằng 32 byte digest rồi làm mất salt/cost.

## 3. Các định dạng có độ dài khác nhau thế nào?

### 3.1. bcrypt: thường cố định 60 ký tự

Chuỗi bcrypt theo định dạng phổ biến có cấu trúc:

~~~text
$2b$12$<22 ký tự mã hóa salt><31 ký tự mã hóa hash>
~~~

Đây là mẫu giải thích, **không phải hash hợp lệ**. Chuỗi thực của bcrypt truyền thống thường dài đúng **60 ký tự ASCII**. Phần `$2b$` cho biết biến thể, `12` là tham số cost, phần còn lại chứa salt và dữ liệu xác minh theo bảng mã riêng.

**Hệ quả:** cột `CHAR(60)` hoặc `VARCHAR(60)` có thể từng hoạt động cho các bản ghi bcrypt, nhưng không nên xem 60 là chuẩn chung cho toàn bộ đời sống của hệ thống.

### 3.2. Argon2id: chuỗi PHC có độ dài biến thiên

Một kết quả theo kiểu **PHC string format** trông như:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Các dấu `<...>` chỉ là vị trí thay thế trong ví dụ; khi tạo thật, thư viện sinh giá trị mã hóa tương ứng. Thông thường chuỗi gồm:

| Phần | Nội dung |
| --- | --- |
| `$argon2id` | Định danh biến thể thuật toán |
| `$v=19` | Phiên bản thuật toán trong cách biểu diễn |
| `$m=65536,t=3,p=1` | Tham số bộ nhớ, số lượt, song song |
| `$salt-base64` | Salt mã hóa dạng Base64 không padding theo định dạng được thư viện sử dụng |
| `$hash-base64` | Đầu ra dẫn xuất được mã hóa |

Với **salt 16 byte** và **hash thô 32 byte**:

- Salt Base64 **không padding** dài **22 ký tự**.
- Hash Base64 **không padding** dài **43 ký tự**.
- Nếu chuỗi tham số đúng như ví dụ `m=65536,t=3,p=1`, tổng độ dài chuỗi hoàn chỉnh sẽ là **97 ký tự ASCII**.

Con số 97 là **kết quả tính cho một cấu hình**, không phải độ dài cố định của Argon2id. Nếu độ dài salt/hash thay đổi, tham số có nhiều chữ số hơn, thư viện dùng biến thể biểu diễn khác, hoặc thêm metadata, kích thước sẽ khác.

Một công thức để ước lượng chiều dài khi dùng Base64 không padding cho chuỗi byte dài `n` là:

\[
L_{\text{b64-no-padding}}(n)=\left\lceil\frac{4n}{3}\right\rceil.
\]

Với cấu trúc Argon2id trên:

\[
L_{\text{stored}}=L_{\text{prefix-and-parameters}}
+L_{\text{salt-base64}}+L_{\text{hash-base64}}.
\]

Trong bài toán này, **phải đếm cả dấu phân cách và các trường tham số**, không chỉ số byte KDF trả về.

### 3.3. scrypt và PBKDF2: phụ thuộc định dạng mà ứng dụng chọn

Không có cơ sở để mặc định **mọi** thư viện scrypt hoặc PBKDF2 đều xuất ra cùng một chuỗi thống nhất dài cố định. Ví dụ:

~~~text
scrypt:   thuật toán/phiên bản + N,r,p + salt + output
PBKDF2:   PRF + số vòng lặp + salt + output
~~~

Một thư viện có thể dùng chuỗi dạng modular với các dấu `$`, thư viện khác có thể lưu dạng JSON hoặc nhiều cột nhị phân. Hex và Base64 làm độ dài khác nhau:

| Dữ liệu gốc | Hex | Base64 có padding | Base64 không padding |
| --- | ---: | ---: | ---: |
| Salt 16 byte | 32 ký tự | 24 ký tự | 22 ký tự |
| Hash 32 byte | 64 ký tự | 44 ký tự | 43 ký tự |
| Hash 64 byte | 128 ký tự | 88 ký tự | 86 ký tự |

Các con số chỉ là **độ dài mã hóa dữ liệu nhị phân**, chưa gồm tiền tố, tham số hoặc metadata. Trước khi định nghĩa schema, cần xác nhận thư viện mục tiêu trả về **định dạng thực tế** gì.

## 4. Nên chọn kiểu cột và độ dài bao nhiêu?

Không có một ngưỡng chiều dài bắt buộc chung cho tất cả thuật toán. Phương pháp đúng là **liệt kê các định dạng mà hệ thống hỗ trợ**, tính độ dài lớn nhất hợp lệ, thêm dư địa cho nâng cấp và đặt giới hạn phòng thủ có kiểm chứng.

Với ứng dụng dùng chuỗi ASCII tự mô tả (bcrypt, PHC Argon2id, định dạng scrypt/PBKDF2 có version), lựa chọn thực dụng có thể là:

- **`VARCHAR(512)` hoặc `VARCHAR(1024)`**: dễ đặt giới hạn rõ ràng khi một cột chứa toàn bộ chuỗi verifier. Đây là **ví dụ thiết kế**, không phải kích thước bắt buộc.
- **`TEXT` kèm ràng buộc độ dài hợp lý** trong hệ quản trị có kiểu TEXT và CHECK phù hợp: linh hoạt hơn khi cần mở rộng nhưng vẫn ngăn chuỗi bất thường quá lớn.
- **Tách metadata thành các cột riêng** nếu nhu cầu dữ liệu phức tạp; lúc đó cột hash nhị phân có thể dùng `BYTEA` hoặc `VARBINARY` và salt/thuật toán/cost được lưu riêng. Phải lưu đủ thông tin để verify.

| Hệ quản trị | Phương án minh họa | Điều cần lưu ý |
| --- | --- | --- |
| **PostgreSQL** | `TEXT` + `CHECK (octet_length(password_hash) <= 1024)` | Đảm bảo chuỗi không rỗng, lưu nguyên vẹn; kiểm tra byte riêng khi cần |
| **MySQL** | `VARCHAR(512)`/`VARCHAR(1024)`, cấu hình strict SQL mode | Tránh truncation trong non-strict mode; lưu ASCII hash nguyên dạng |
| **SQL Server** | `VARCHAR(512)`/`VARCHAR(1024)` | Không dùng `VARCHAR(60)` cố định nếu cần chuyển thuật toán; cân nhắc collation và kiểm tra DATALENGTH |
| **SQLite** | `TEXT` + `CHECK` kiểm tra độ dài | SQLite không thực thi giới hạn `VARCHAR(n)` như nhiều DB khác; phải kiểm tra ở ứng dụng/constraint |

**Lưu ý:** Không phải mọi cơ sở dữ liệu hỗ trợ cùng kiểu, cùng cú pháp hay cùng cách đếm. Các lựa chọn ở bảng là **mẫu thiết kế**, cần điều chỉnh theo phiên bản DB và chính sách tổ chức. Đừng thay đồng loạt cột thành TEXT vô hạn mà không có kiểm soát đầu vào hoặc kế hoạch xử lý dữ liệu bất thường.

### Vì sao không chỉ dùng `VARCHAR(255)`?

`VARCHAR(255)` có thể đủ cho **nhiều** định dạng bcrypt và Argon2id phổ biến, nhưng không phải lời bảo đảm dài hạn. Một định dạng verifier mới, salt/hash lớn hơn, thông số có thêm trường, hoặc cách đóng gói khác có thể vượt 255.

Hãy tính **max trên các thuật toán được hỗ trợ**, thay vì dựa vào “hash hôm nay chỉ khoảng 100 ký tự”. Ngược lại, không cần phân bổ hàng MB cho mỗi cột nếu ứng dụng chỉ chấp nhận verifier dài tối đa vài trăm byte. **Dư địa có giới hạn** là hợp lý.

## 5. Một mô hình lưu trữ: chuỗi tự mô tả

Phương án thường thuận tiện là một cột `password_hash` chứa **chuỗi được thư viện trả về**, cùng các cột quản lý trạng thái tài khoản ở bên ngoài.

~~~sql
-- Ví dụ dành cho PostgreSQL.
CREATE TABLE user_password_credentials (
    user_id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_state TEXT NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT password_hash_size_ok
        CHECK (octet_length(password_hash) BETWEEN 1 AND 1024)
);
~~~

Trong ví dụ này:

- `password_hash` chứa nguyên vẹn chuỗi Argon2id PHC hoặc chuỗi bcrypt nếu ứng dụng đang ở giai đoạn di chuyển.
- `credential_version` giúp cập nhật có điều kiện khi nâng cấp hash hoặc đổi mật khẩu cùng lúc.
- `password_state` là trạng thái nghiệp vụ; không nên để hash tự quyết định credential có bị vô hiệu hóa hay không.
- Kiểm tra `octet_length` đặt ngưỡng **byte**, tránh lưu verifier sai định dạng dài bất thường. Mốc 1024 là **ví dụ ngân sách dữ liệu**.

Đây chỉ là phần schema. Phía máy chủ vẫn phải **xác định thuật toán từ định dạng được cho phép**, kiểm tra độ hợp lệ và giới hạn cost trước khi chạy KDF; DB CHECK về độ dài **không chứng minh** hash hợp lệ hay đủ mạnh.

### Vì sao không đặt `CHAR(60)`?

`CHAR(60)` thường có ngữ nghĩa **chuỗi độ dài cố định**, có thể đệm khoảng trắng. Khi chuyển từ bcrypt sang Argon2id, cột có thể quá ngắn. Việc vô tình lưu chuỗi hash bị đệm/cắt hoặc cắt bỏ khoảng trắng “cho đẹp” là những sai lầm về bảo toàn dữ liệu. Với chuỗi hash có độ dài biến đổi, nên dùng kiểu biến độ dài và lưu đúng byte do thư viện xuất.

## 6. Mô hình khác: tách thuật toán, salt, cost và hash

Một ứng dụng cũng có thể dùng nhiều cột:

~~~sql
-- Ví dụ thiết kế PostgreSQL cho KDF có định dạng riêng.
CREATE TABLE password_verifier_parts (
    user_id BIGINT PRIMARY KEY,
    algorithm_id TEXT NOT NULL,
    format_version SMALLINT NOT NULL,
    salt BYTEA NOT NULL,
    derived_hash BYTEA NOT NULL,
    parameters_json JSONB NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    CONSTRAINT salt_size_ok CHECK (octet_length(salt) BETWEEN 16 AND 64),
    CONSTRAINT hash_size_ok CHECK (
        octet_length(derived_hash) BETWEEN 16 AND 128
    )
);
~~~

**Đây là schema minh họa, không phải tiêu chuẩn chung cho mọi KDF.** Các giới hạn dữ liệu nhị phân phụ thuộc thuật toán và định dạng mà ứng dụng thực sự hỗ trợ.

Ưu điểm của lưu tách: có thể quản lý thuật toán/phiên bản và một số truy vấn vận hành trên metadata mà không cần phân tích chuỗi. Nhược điểm:

- Dễ quên một tham số hoặc dùng lại cost hiện hành thay vì cost của bản ghi.
- Cần ánh xạ chính xác giữa thư viện và schema khi nâng cấp định dạng.
- Trường `parameters_json` không được sử dụng trực tiếp để yêu cầu cấp phát bộ nhớ không giới hạn: phải kiểm tra **allowlist và ngưỡng cost**.
- Việc tự chuẩn hóa định dạng/ghép chuỗi làm tăng trách nhiệm bảo trì so với lưu nguyên vẹn định dạng thư viện hỗ trợ.

Nếu dùng `pepper`, giá trị **pepper bí mật phải ở ngoài DB** (ví dụ secret manager/HSM); DB có thể lưu **pepper ID/phiên bản** để ứng dụng chọn khóa thích hợp. Không lưu thêm dữ liệu trung gian chưa được bảo vệ bằng pepper nếu điều đó cho phép attacker kiểm tra ứng viên mà không cần khóa.

## 7. Minh họa thực hành Python: tạo, lưu và đọc lại hash

Ví dụ dùng `argon2-cffi` và cơ sở dữ liệu SQLite **trong bộ nhớ**, không ghi file nào. Nó minh họa một quy tắc quan trọng: kiểm tra **độ dài chuỗi thực tế**, lưu nguyên văn và gọi `verify()` trên đúng giá trị đã đọc lại.

~~~python
# Cài đặt: python -m pip install argon2-cffi
import sqlite3
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MAX_VERIFIER_BYTES = 1024  # Chính sách minh họa.
hasher = PasswordHasher()


def validate_storable_hash(encoded_hash: str) -> None:
    # Các định dạng PHC/bcrypt thông dụng được mã hóa bằng ASCII.
    encoded = encoded_hash.encode("ascii")
    if not (1 <= len(encoded) <= MAX_VERIFIER_BYTES):
        raise ValueError("Verifier không vừa giới hạn lưu trữ")
    if "\x00" in encoded_hash:
        raise ValueError("Verifier chứa ký tự NUL bất thường")


connection = sqlite3.connect(":memory:")
connection.execute("""
    CREATE TABLE credentials (
        user_id INTEGER PRIMARY KEY,
        password_hash TEXT NOT NULL,
        CHECK(length(password_hash) BETWEEN 1 AND 1024)
    )
""")

# Mật khẩu chỉ phục vụ minh họa; không log bí mật trong sản phẩm.
demo_password = "day-la-passphrase-chi-dung-de-minh-hoa"
encoded_hash = hasher.hash(demo_password)
validate_storable_hash(encoded_hash)

connection.execute(
    "INSERT INTO credentials(user_id, password_hash) VALUES (?, ?)",
    (101, encoded_hash),
)
stored_hash = connection.execute(
    "SELECT password_hash FROM credentials WHERE user_id = ?",
    (101,),
).fetchone()[0]

# Kiểm tra lưu/đọc nguyên vẹn rồi xác minh bằng API thư viện.
assert stored_hash == encoded_hash
assert len(stored_hash.encode("ascii")) <= MAX_VERIFIER_BYTES
try:
    assert hasher.verify(stored_hash, demo_password)
except (VerificationError, InvalidHashError) as exc:
    raise AssertionError("Hash đọc từ DB không xác minh được") from exc

print("roundtrip_ok=True")
print("verifier_length_bytes=", len(stored_hash.encode("ascii")))
connection.close()
~~~

**Lưu ý về SQLite:** Điều kiện `length(password_hash)` đếm độ dài chuỗi văn bản; trong ví dụ, dữ liệu được kiểm tra là **ASCII**, nên số ký tự trùng số byte. Nếu DB hoặc định dạng lưu không bảo đảm ASCII, phải chọn cách kiểm tra byte tương ứng thay vì suy `length` là số byte.

Đây là ví dụ lưu trữ, chưa phải API đăng nhập hoàn chỉnh. Khi triển khai thực cần TLS, giới hạn tốc độ, kiểm soát kích thước input, kiểm tra trạng thái credential, xử lý MFA, quản lý phiên và cập nhật hash an toàn.

### Không nhầm độ dài password với độ dài hash

Một mật khẩu tiếng Việt có thể dài hơn 72 **byte UTF-8** dù chưa tới 72 ký tự; đây là giới hạn lịch sử quan trọng của nhiều triển khai **bcrypt**. Nó **khác hoàn toàn** với việc chuỗi hash bcrypt lưu trong DB thường dài 60 **ký tự ASCII**. Không dùng số 72 để định nghĩa độ dài cột password hash; cũng không dùng số 60 làm giới hạn mật khẩu người dùng.

## 8. Vì sao cắt hoặc thay đổi hash có thể gây sự cố xác minh?

Password verifier là dữ liệu có cấu trúc. Một ký tự bị thay đổi trong salt, cost, tên thuật toán hoặc kết quả băm có thể làm thư viện báo **định dạng không hợp lệ** hoặc **mật khẩu sai**.

| Lỗi lưu trữ | Ví dụ | Hệ quả thường gặp |
| --- | --- | --- |
| **Truncation** | Argon2id dài ~97 ký tự ghi vào `VARCHAR(60)` | Bản ghi bị từ chối hoặc cắt, không verify được |
| **Đệm khoảng trắng** | Dùng `CHAR(n)` và driver xử lý padding không nhất quán | Kết quả đọc có thể khác chuỗi do thư viện trả về |
| **Đổi chữ hoa/chữ thường** | Tự `lower()` cả hash, hoặc so sánh trong collation không phân biệt chữ hoa | Làm thay đổi dữ liệu Base64 và ý nghĩa verifier |
| **Xóa dấu phân cách** | Bỏ `$` hoặc ký tự `=` khi sanitize | Mất cấu trúc thuật toán/metadata |
| **Sai encoding** | Đổi bytes thành Unicode bằng codec không phù hợp | Lưu và đọc ra không khớp |
| **Thiếu cost/salt** | Chỉ lưu 32 byte hash Argon2id thô | Không đủ metadata để verify đúng và nâng cấp |
| **Nhầm định dạng** | Cố xác minh chuỗi bcrypt bằng hàm Argon2id | Lỗi xác minh hoặc fallback không an toàn |

Với MySQL ở cấu hình **không strict**, một số thao tác có thể đưa ra cảnh báo thay vì lỗi cho dữ liệu quá dài, dẫn tới cắt giá trị. Với các hệ quản trị khác, có thể trả lỗi ngay. **Không dựa vào một hành vi mặc định chưa kiểm tra**: bật kiểm tra nghiêm ngặt phù hợp, giám sát lỗi ghi và kiểm tra readback.

### Collation có liên quan không?

Có, vì Base64 và các định dạng password hash có thể **phân biệt chữ hoa/chữ thường**. Nếu dùng một truy vấn SQL để so chuỗi theo collation không phân biệt hoa/thường, kết quả có thể không phản ánh việc **hai chuỗi byte có giống hệt nhau** hay không.

Thông thường **không xác minh mật khẩu bằng SQL `WHERE password_hash = ...`**. Hãy lấy bản ghi theo ID tài khoản, rồi dùng **API `verify()` của thư viện** ở máy chủ. Nếu cần kiểm tra chính xác chuỗi lưu/đọc, nên dùng so sánh byte hoặc collation phù hợp; tránh chuẩn hóa, trim, sửa chữ hoặc format lại hash.

**Không tạo unique index trên `password_hash`** như thể hai tài khoản không được phép có cùng verifier. Salt riêng làm hash thường khác nhau ngay cả với cùng mật khẩu; chỉ mục này không đóng vai trò bảo mật và có thể gây hiểu nhầm về chính sách mật khẩu.

## 9. Chiến lược migration từ cột quá ngắn

Giả sử hệ thống trước đây chỉ lưu bcrypt trong `VARCHAR(60)`. Đội phát triển muốn dùng Argon2id. **Không thể chỉ đổi thuật toán trong code rồi hy vọng DB tự mở rộng**.

### Bước 1: Khảo sát metadata và độ dài, không đọc mật khẩu gốc

Cần xác định schema thực, kiểu cột, dữ liệu legacy và độ dài hiện có. Ví dụ truy vấn thống kê PostgreSQL:

~~~sql
SELECT
    count(*) AS total_credentials,
    max(octet_length(password_hash)) AS max_stored_bytes,
    min(octet_length(password_hash)) AS min_stored_bytes
FROM user_password_credentials;
~~~

Truy vấn này chỉ xuất **thống kê tổng hợp**. Không xuất password hash thật ra báo cáo hoặc log phân tích. Kiểm tra thêm thuật toán/phiên bản thông qua metadata đáng tin cậy ở ứng dụng để phân biệt bcrypt, Argon2id hoặc record cần sửa.

### Bước 2: Mở rộng schema trước khi ghi hash mới

Ví dụ minh họa PostgreSQL, khi đã phân tích loại cột và phương án migration:

~~~sql
ALTER TABLE user_password_credentials
    ALTER COLUMN password_hash TYPE TEXT;

ALTER TABLE user_password_credentials
    ADD CONSTRAINT password_hash_size_ok
    CHECK (octet_length(password_hash) BETWEEN 1 AND 1024);
~~~

Đây là ví dụ cú pháp; trên hệ thống đang hoạt động phải xem **khóa bảng, transaction, backfill, rollback và tác động migration theo phiên bản DB**. Nếu đã có constraint cùng tên hoặc bản ghi vượt giới hạn, cần xử lý trước. Với `CHAR(60)` có thể có giá trị đệm khoảng trắng: **không tự trim tất cả dữ liệu** mà phải hiểu cách cột/driver lưu và xác minh bản ghi cũ.

Trong hệ thống tải lớn có thể cần kỹ thuật **expand-and-contract**: thêm cột mới đủ dài, cập nhật ứng dụng có khả năng đọc hai dạng, ghi vào cột mới và di chuyển dữ liệu dần, rồi loại bỏ cột cũ sau khi hoàn tất. Chọn cách nào phụ thuộc yêu cầu uptime và hệ quản trị.

### Bước 3: Deploy theo thứ tự tương thích

1. **Expand schema**, thử lưu/đọc verifier dài bằng ứng dụng và driver thực tế.
2. Triển khai code có thể **verify cả định dạng legacy và định dạng mới**, được phân biệt rõ ràng theo scheme.
3. Chuyển tạo mật khẩu mới sang Argon2id (hoặc KDF đã chọn) với salt/cost phù hợp.
4. Với bản ghi cũ, **verify bằng thuật toán cũ**; sau khi xác minh thành công, tạo hash mới từ **mật khẩu người dùng vừa nhập**.
5. **Cập nhật có điều kiện** theo phiên bản để tránh ghi đè một lần đổi mật khẩu khác đang diễn ra.
6. Theo dõi số tài khoản còn legacy, lỗi xác minh/ghi DB và p95/p99 đăng nhập; có kế hoạch xử lý tài khoản không hoạt động.
7. Chỉ bỏ đường legacy và thu hẹp schema khi mọi dữ liệu và phiên bản ứng dụng đã sẵn sàng.

### Bước 4: Đề phòng cập nhật đua trạng thái

~~~sql
-- Minh họa cập nhật có điều kiện; tên cột phụ thuộc ứng dụng.
UPDATE user_password_credentials
SET password_hash = :new_hash,
    credential_version = credential_version + 1
WHERE user_id = :user_id
  AND credential_version = :observed_version
  AND password_hash = :observed_hash
  AND password_state = 'ACTIVE';
~~~

Ứng dụng phải kiểm tra **số dòng được cập nhật**. Nếu cập nhật 0 dòng, bản ghi có thể đã bị đổi/thu hồi: không được ghi đè hoặc cấp phiên dựa vào trạng thái cũ. Việc kiểm tra `password_hash = :observed_hash` ở DB phụ thuộc collation; ưu tiên dùng **version có tính nguyên tử**, và khi cần so hash trong SQL thì phải bảo đảm phép so đúng ngữ nghĩa exact/binary của hệ quản trị.

**Không nên lấy hash cũ rồi băm lại chuỗi hash đó** và coi là đã chuyển sang password hash mới của cùng mật khẩu. Với user có mật khẩu legacy, chỉ tạo verifier mới từ **mật khẩu đúng được cung cấp lại** hoặc dùng quy trình đặt lại an toàn.

## 10. Liên hệ độ dài field với work factor và tuổi thọ schema

Một định dạng password hash tự mô tả cho phép lưu **cost của mỗi bản ghi**. Khi nâng tham số, hash mới có thể hơi dài hơn do có thêm chữ số hoặc metadata. Tuy nhiên, tăng cost **không đồng nghĩa** hash tự tăng thành hàng nghìn ký tự.

| Yếu tố thay đổi | Có thể làm độ dài thay đổi? | Hướng xử lý |
| --- | --- | --- |
| bcrypt cost tăng từ 11 lên 12 | Định dạng truyền thống vẫn khoảng **60 ASCII** | Verify theo cost cũ; rehash khi thích hợp |
| Argon2id tăng `m` hoặc `t` | Số chữ số trong tham số có thể thay đổi | Đảm bảo cột chứa đủ tiền tố/metadata |
| Argon2id thay salt/hash output length | **Có** | Tính từ định dạng và độ dài byte rồi benchmark/thử lưu |
| Đổi sang định dạng PBKDF2/scrypt khác | **Có** | Lập ngân sách theo format của thư viện thực |
| Bổ sung thông tin `pepper_id`/scheme | Có nếu đóng gói vào verifier | Chừa headroom và quản lý version |
| Tăng độ dài mật khẩu người dùng | **Không trực tiếp quyết định** độ dài verifier | Xử lý chính sách input/giới hạn KDF riêng |

**Thiết kế bền vững** không đặt độ dài field theo một ví dụ hash duy nhất, cũng không tự cho phép một chuỗi dài không giới hạn được đẩy vào bộ xác minh. Cần hai kiểm soát độc lập: **ngân sách lưu trữ có dư địa** và **allowlist thuật toán/cost khi verify** để tránh dữ liệu lỗi hoặc độc hại làm cạn RAM/CPU.

## 11. Kiểm thử schema trước khi phát hành

Một bộ kiểm thử cần tạo password verifier thật bằng **đúng thư viện và cấu hình dự kiến**, ghi vào DB rồi đọc lại, so sánh **chính xác byte** và gọi `verify()`. Nên kiểm tra:

| Trường hợp thử | Kết quả mong đợi |
| --- | --- |
| bcrypt 60 ký tự | Ghi/đọc nguyên vẹn; xác minh đúng |
| Argon2id với salt 16 byte, hash 32 byte, nhiều bộ cost | Chuỗi PHC được lưu đầy đủ; xác minh theo metadata bản ghi |
| scrypt/PBKDF2 định dạng có version được hệ thống hỗ trợ | Salt và tham số không bị thiếu; verifier đúng sau readback |
| Chuỗi tại biên kích thước cột | Dữ liệu đúng giới hạn được xử lý theo policy; vượt giới hạn **bị từ chối rõ ràng** |
| Migration từ `VARCHAR(60)` | Không mất hash cũ; cột mới lưu được verifier dài |
| Thư viện/driver/ORM serialize và deserialize | Không lowercase, trim, escape hoặc thay Base64 ngoài ý muốn |
| Cơ sở dữ liệu collation không phân biệt hoa/thường | Việc so sánh verifier trong ứng dụng vẫn exact, không dùng SQL equality làm password verify |
| Dữ liệu chứa algorithm/cost ngoài allowlist | Không cấp phát tài nguyên KDF không giới hạn; xử lý lỗi có giám sát |
| Đăng nhập đúng rồi rehash đồng thời với đổi mật khẩu | Không ghi đè credential mới, không cấp phiên từ bản ghi đã bị thu hồi |
| Dữ liệu Unicode đầu vào | Chuẩn hóa nhất quán ở các bước tạo và xác minh; không nhầm byte password với độ dài cột hash |
| Lỗi ghi DB do field quá ngắn | Giao dịch thất bại rõ ràng, không để bản ghi bị cắt ở trạng thái xác thực được một phần |

**Không log các hash thật** chỉ để chứng minh readback. Trong test tự động, dùng tài khoản giả và báo độ dài, trạng thái xác minh, schema version; với production, báo thống kê tổng hợp và mã lỗi không chứa bí mật.

## 12. Những hiểu nhầm thường gặp

**“SHA-256 có 256 bit nên cột `VARCHAR(32)` là đủ.”** Sai. 32 là số byte digest nhị phân; dạng hex có 64 ký tự, còn password verifier chuyên dụng thường dài hơn vì chứa salt và cost. SHA-256 trực tiếp cũng không phù hợp để lưu mật khẩu.

**“bcrypt trả 60 ký tự thì mọi thuật toán khác cũng vậy.”** Sai. Argon2id PHC, scrypt và PBKDF2 có định dạng/metadata khác nhau.

**“Argon2id trả 32 byte, chỉ cần cột 32 byte.”** Sai nếu cột chứa cả chuỗi PHC. Nếu muốn lưu 32 byte raw, phải lưu salt, cost, version và thuật toán riêng và biết cách xác minh.

**“Nên chọn `CHAR(60)` vì nó tiết kiệm hơn.”** Không phù hợp nếu muốn đổi thuật toán; kiểu cố định còn có thể gây padding. Lựa chọn kiểu cột phải theo vòng đời của verifier.

**“`VARCHAR(255)` chắc chắn đủ cho mọi password hash.”** Không có đảm bảo đó. Nó đủ cho nhiều cấu hình thông dụng, nhưng schema nên dựa trên định dạng thực sự hỗ trợ và mức mở rộng dự kiến.

**“Cắt hash dài về 60 ký tự vẫn có thể xác minh bằng bcrypt.”** Sai. Một hash Argon2id bị cắt không trở thành hash bcrypt hợp lệ; mất metadata hoặc kết quả sẽ làm xác minh thất bại.

**“Muốn giảm dung lượng, có thể bỏ salt khỏi PHC string vì salt không bí mật.”** Sai. Salt công khai nhưng **cần thiết để tái tính và xác minh**; không có salt đã dùng thì thường không thể xác minh hash cũ.

**“DB đã có cột TEXT thì có thể chấp nhận mọi chuỗi verifier.”** Sai. Phải kiểm tra định dạng, phiên bản, giới hạn kích thước và cost để tránh lỗi/DoS.

**“Cột DB dài 1024 nghĩa là mật khẩu người dùng được nhập tối đa 1024 ký tự.”** Sai. Hai giới hạn độc lập: mật khẩu là dữ liệu đầu vào, verifier là kết quả xử lý KDF.

**“Chỉ cần chỉnh schema là hash legacy tự nâng cấp.”** Sai. Phải verify bằng thuật toán cũ rồi rehash từ mật khẩu đúng hoặc yêu cầu đặt lại.

## 13. Checklist thiết kế field password hash

- [ ] Liệt kê tất cả thuật toán và phiên bản hiện tại/dự kiến: Argon2id, bcrypt, scrypt, PBKDF2 và legacy.
- [ ] Xác nhận định dạng chuỗi hoặc nhị phân thực tế thư viện tạo ra; không ước đoán từ số bit digest.
- [ ] Tính độ dài gồm tiền tố, salt, cost, hash và metadata; phân biệt ASCII/UTF-8, hex và Base64.
- [ ] Chọn kiểu biến độ dài có **headroom** hợp lý, ví dụ `VARCHAR(512)`, `VARCHAR(1024)` hoặc `TEXT` có giới hạn.
- [ ] Không để DB, driver hoặc ORM cắt/lowercase/trim/format lại hash.
- [ ] Lưu đủ salt, thuật toán, phiên bản, tham số; xác minh bằng API mật mã của thư viện.
- [ ] Trên DB có collation đặc biệt, bảo đảm readback exact và không dùng SQL equality thay password verify.
- [ ] Chỉ chấp nhận algorithm/cost trong chính sách; giới hạn tài nguyên verify, nhất là Argon2id/scrypt.
- [ ] Test INSERT/SELECT round-trip và verify theo nhiều thuật toán và cấu hình, kể cả kích thước biên.
- [ ] Expand schema **trước** khi bắt đầu ghi verifier dài hơn; có migration tương thích với hash cũ.
- [ ] Rehash sau xác minh thành công và cập nhật có điều kiện để tránh ghi đè một lần đổi mật khẩu.
- [ ] Không ghi mật khẩu hoặc password hash vào log; bảo vệ DB/backup theo nguyên tắc quyền tối thiểu.
- [ ] Khi có sự cố rò hash, đánh giá thu hồi/đặt lại mật khẩu và phiên, không chỉ tăng độ dài cột.

## 14. Câu hỏi tự kiểm tra

1. **Vì sao `VARCHAR(60)` không phù hợp cho hệ thống sẽ dùng Argon2id?** Vì bcrypt thường có chuỗi 60 ký tự, còn Argon2id PHC chứa nhiều trường và thường dài hơn.
2. **Với salt 16 byte và hash 32 byte, Base64 không padding dài bao nhiêu ký tự?** Lần lượt 22 và 43, chưa kể metadata.
3. **Vì sao Argon2id có thể dài khoảng 97 ký tự dù đầu ra là 32 byte?** Vì phải lưu thêm tên thuật toán, phiên bản, tham số, salt mã hóa và các dấu phân cách.
4. **`CHAR(60)` và `VARCHAR(1024)` khác nhau về mục đích thiết kế như thế nào?** Loại đầu là cột độ dài cố định hợp với một format rất cụ thể; loại sau là cột biến độ dài có dư địa cho nhiều verifier.
5. **Salt có thể bỏ đi vì không bí mật không?** Không. Salt cần để xác minh cùng mật khẩu và phân biệt các bản ghi.
6. **Khi lưu raw scrypt hash 32 byte vào VARBINARY, còn cần lưu gì?** Ít nhất thuật toán, phiên bản, salt, N/r/p và các metadata xác minh cần thiết.
7. **Vì sao kiểm tra byte chính xác quan trọng hơn truy vấn SQL theo collation không phân biệt chữ hoa?** Vì các ký tự mã hóa trong hash có phân biệt hoa/thường; đối chiếu phải bảo toàn chuỗi thật và dùng API verify.
8. **Khi đổi bcrypt sang Argon2id, chỉ mở rộng DB schema đã đủ chưa?** Chưa. Phải có đường xác minh legacy, tạo hash mới từ mật khẩu đúng, cập nhật có điều kiện và bảo vệ đăng nhập.

**Ghi nhớ:** Độ dài field database phải phù hợp với **toàn bộ định dạng password verifier**, không phải độ dài mật khẩu hay số byte digest thô. bcrypt thường dùng 60 ký tự; Argon2id PHC và các định dạng scrypt/PBKDF2 có kích thước phụ thuộc tham số và cách mã hóa. Chọn schema có dư địa hợp lý, lưu nguyên vẹn salt/cost/version, kiểm tra readback và chuẩn bị migration trước khi nâng cấp thuật toán.
