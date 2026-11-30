# Không giải mã hash: xác minh mật khẩu đúng cách

## 1. Xác minh mật khẩu không phải là khôi phục mật khẩu

Một người dùng đăng nhập với mật khẩu `p`. Trong database, hệ thống chỉ lưu một **password hash** đã được tạo khi đăng ký hoặc đổi mật khẩu. Để biết người dùng nhập đúng hay sai, ứng dụng **không giải mã hash thành mật khẩu cũ** rồi đem hai chuỗi đi so sánh. Thay vào đó, ứng dụng dùng **mật khẩu vừa nhập làm ứng viên**, thực hiện phép xác minh tương ứng với thuật toán, salt và chi phí đã lưu.

Ví dụ:

```text
Đăng ký:
  password = "mot-passphrase-du-dai"
  stored   = Argon2id.hash(password)  # Thư viện tự sinh salt
  DATABASE LƯU stored, KHÔNG lưu password.

Đăng nhập:
  candidate = mật khẩu người dùng vừa nhập
  result    = Argon2id.verify(stored, candidate)
  Nếu đúng: tiếp tục MFA và tạo phiên theo chính sách.
  Nếu sai:  từ chối bằng thông báo chung.
```

Chủ đề **“Không giải mã hash”** thuộc chương **Xác minh mật khẩu**, mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Bài học giúp phân biệt password hashing với mã hóa thông thường, hiểu cơ chế kiểm tra ứng viên, xử lý salt/work factor, sử dụng API verify an toàn và thiết kế luồng đăng nhập, đổi/reset, nâng cấp hash trước rủi ro dò đoán ngoại tuyến.

**Thông điệp chính:** password hash được thiết kế để **kiểm tra một ứng viên** chứ không phải để **khôi phục một bí mật**. Nếu sản phẩm có chức năng “gửi lại mật khẩu hiện tại”, cần xem lại thiết kế lưu trữ: một hệ thống chỉ giữ password hash đúng cách **không thể biết mật khẩu rõ để gửi lại**.

## 2. Phân biệt hash, mã hóa và mã xác thực

Những khái niệm này đều dùng mật mã nhưng có mục đích khác nhau.

| Cơ chế | Có khóa bí mật để đảo ngược dữ liệu? | Cách sử dụng liên quan mật khẩu |
| --- | --- | --- |
| **Mã hóa đối xứng (encryption)** | Có khóa giải mã; người có khóa phù hợp có thể khôi phục dữ liệu rõ | Hữu ích cho dữ liệu cần đọc lại; **không nên dùng để lưu mật khẩu nhằm xác minh đăng nhập** |
| **Hàm băm mật mã nhanh (SHA-256, SHA-512)** | Không có phép giải mã tương ứng | Hữu ích cho tính toàn vẹn và các cấu trúc mật mã khác; **quá nhanh khi dùng trực tiếp để lưu mật khẩu** |
| **Password hashing (Argon2id, bcrypt, scrypt)** | Không có phép giải mã; xác minh bằng ứng viên và hash đã lưu | Có salt, tham số chi phí nhằm tăng giá phải trả cho mỗi phép đoán ngoại tuyến |
| **PBKDF2-HMAC** | Là KDF dẫn xuất kết quả từ mật khẩu, salt, số vòng và PRF; không có phép giải mã mật khẩu | Có thể dùng xác minh mật khẩu nếu lưu verifier, dùng salt riêng và iterations phù hợp |
| **HMAC có khóa** | Là cơ chế MAC để kiểm tra thông điệp với khóa bí mật; không phải mã hóa có thể giải mã | Có thể xuất hiện trong PBKDF2 hoặc một thiết kế pepper được đánh giá; **không tự thay thế password KDF** |

Phát biểu “hash một chiều” **không có nghĩa** từ một hash không thể tìm được *bất kỳ* đầu vào nào phù hợp. Nếu mật khẩu là `123456`, kẻ tấn công có thể thử `123456`, tính phép băm tương ứng rồi nhận ra kết quả khớp. Họ **không giải mã** thuật toán; họ **đoán và kiểm tra**.

Với một hash đích, về nguyên tắc có thể tồn tại nhiều chuỗi đầu vào được xác minh như nhau do đặc tính không gian đầu ra hữu hạn hoặc do cách triển khai xử lý đầu vào. Điều này không thay đổi quy trình: để đăng nhập, kẻ tấn công cần **một chuỗi được hệ thống chấp nhận**, không nhất thiết biết chính xác chuỗi ban đầu.

### Vì sao không dùng mã hóa để giữ mật khẩu?

Giả sử database chứa `Encrypt(password, app_key)`. Nếu kẻ tấn công chiếm được cả dữ liệu và khóa giải mã, họ có thể lấy ngay mật khẩu rõ, không cần trả chi phí dò đoán theo từng ứng viên. Với password hashing được cấu hình đúng, lộ database vẫn là sự cố nghiêm trọng nhưng kẻ tấn công thường cần **thử từng mật khẩu ứng viên**.

Mã hóa vẫn phù hợp với dữ liệu ứng dụng cần **phục hồi để sử dụng**; mật khẩu đăng nhập không có yêu cầu đó. Khi người dùng quên mật khẩu, cần **đặt lại**, không phải **giải mã**.

## 3. Thuật toán verify thực hiện những gì?

Password hash chuẩn thường chứa đủ metadata để kiểm tra mật khẩu từng được tạo bởi một cấu hình cụ thể: tên thuật toán, phiên bản, cost, salt và kết quả xác minh.

Ví dụ minh họa một chuỗi định dạng PHC của Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=1$[salt-base64]$[digest-base64]
```

**Đây là mẫu cấu trúc, không phải hash hợp lệ.** Trong đó:

- `argon2id`: thuật toán password hashing.
- `v=19`: phiên bản Argon2 tương ứng.
- `m=65536`: chi phí bộ nhớ theo KiB, khoảng 64 MiB cho toàn bộ phép hash.
- `t=3`: số lượt xử lý.
- `p=1`: số lane song song của phép hash.
- Phần salt: dữ liệu ngẫu nhiên của lần tạo hash; **không cần bí mật**.
- Phần digest: kết quả được lưu để đối chiếu.

Khi người dùng nhập một mật khẩu ứng viên, API verify của thư viện có thể đọc **các tham số bên trong hash đã lưu** để kiểm tra. Điều này khác với việc lấy mật khẩu rồi băm bằng **cấu hình mới nhất** và so hai chuỗi hash toàn phần: salt ngẫu nhiên khác nhau khiến hai lần tạo hash của cùng một mật khẩu **thường cho chuỗi khác nhau**.

### Sơ đồ đăng ký và đăng nhập

```mermaid
flowchart TD
    A["Đăng ký: người dùng đặt mật khẩu"] --> B["Kiểm tra chính sách mật khẩu mới"]
    B --> C["Thư viện tạo salt + password hash với cost hiện tại"]
    C --> D[("Database lưu hash và metadata")]
    E["Đăng nhập: nhập mật khẩu ứng viên"] --> F["Lấy bản ghi theo tài khoản"]
    D --> F
    F --> G["API verify dùng thuật toán, salt, cost đã lưu"]
    G --> H{"Mật khẩu hợp lệ?"}
    H -->|Không| I["Từ chối chung, ghi log an toàn, giới hạn thử"]
    H -->|Có| J{"Hash có cần nâng cấp?"}
    J -->|Có| K["Tạo hash mới từ mật khẩu vừa xác minh và salt mới"]
    K --> L["Cập nhật an toàn nếu hash cũ chưa đổi"]
    J -->|Không| M["Tiếp tục chính sách MFA/session"]
    L --> M
```

### Pseudocode đúng và sai

**Không nên làm:**

```python
# Mã phản ví dụ: không chạy trong hệ thống thật.
original = decrypt(stored_password_hash)  # Không có decrypt cho Argon2id
if original == candidate:
    grant_session()

# Cũng sai với thuật toán có salt mới mỗi lần hash:
if argon2.hash(candidate) == stored_password_hash:
    grant_session()
```

**Mô hình đúng:**

```python
if argon2.verify(stored_password_hash, candidate):
    continue_to_mfa_and_session_policy()
else:
    reject_authentication()
```

Mã trên minh họa luồng ý tưởng; phần xử lý lỗi hash sai cấu trúc, giới hạn thử và chống lộ thông tin phải được triển khai đầy đủ khi đưa vào sản phẩm.

## 4. Vì sao cần salt và work factor dù không giải mã?

Một ứng dụng dùng hash mật mã nhanh vẫn “không giải mã”, nhưng điều đó **chưa đủ** để bảo vệ mật khẩu. Cần tính đến kẻ tấn công đã lấy được bản sao database và có thể thử mật khẩu **ngoại tuyến (offline)** trên máy của họ.

| Lớp bảo vệ | Vai trò trong bài toán xác minh | Điều nó không làm được |
| --- | --- | --- |
| **Salt ngẫu nhiên riêng từng hash** | Tách các bản ghi, hạn chế so sánh mật khẩu trùng và tái sử dụng bảng hash tính sẵn | Không làm SHA-256 trực tiếp trở thành password hashing chậm |
| **Work factor** | Tăng CPU, số vòng và/hoặc RAM mỗi lần thử một ứng viên | Không biến mật khẩu phổ biến thành chuỗi khó đoán |
| **Mật khẩu đủ mạnh, không tái sử dụng** | Giảm khả năng ứng viên nằm đầu danh sách thử | Không thay thế cách lưu và xác minh đúng |
| **Pepper ngoài database (tùy chọn)** | Tạo lớp bí mật bổ sung khi chỉ hash bị lộ, pepper vẫn an toàn | Không thay thế salt/work factor; có rủi ro quản lý và mất khóa |
| **MFA, rate limit, bảo vệ phiên** | Hạn chế chiếm tài khoản thông qua luồng đăng nhập trực tuyến | Không trực tiếp ngăn kẻ tấn công thử hash trên bản dump |

Ví dụ với hai tài khoản cùng đặt một mật khẩu:

```text
stored_A = Argon2id(password, salt_A, m, t, p)
stored_B = Argon2id(password, salt_B, m, t, p)

salt_A khác salt_B
=> stored_A thường khác stored_B
=> verify(candidate, stored_A) vẫn cần đọc salt_A
```

Vì thế, **không** thể lấy một hash mới với salt mới rồi so sánh trực tiếp với chuỗi đã lưu để kết luận mật khẩu sai. Hãy dùng API `verify()`, hoặc với PBKDF2 có định dạng tự quản lý được kiểm tra kỹ, dẫn xuất lại với **salt và iterations cũ** rồi so kết quả bằng hàm so sánh an toàn.

### So sánh lựa chọn thuật toán

| Thuật toán | Cách xác minh | Đặc tính và lưu ý |
| --- | --- | --- |
| **Argon2id** | API verify đọc salt và `m,t,p` từ hash | Memory-hard; thường ưu tiên cho hệ thống mới nếu khả dụng |
| **scrypt** | Dẫn xuất lại bằng salt và `N,r,p` đã lưu; so verifier an toàn | Memory-hard; cần kiểm soát giới hạn RAM và input |
| **bcrypt** | API `checkpw()` đọc salt/cost từ hash | Dùng phổ biến ở hệ thống cũ; nhiều triển khai có giới hạn đầu vào **72 byte** |
| **PBKDF2-HMAC-SHA256** | Tính lại với salt, PRF và iterations lịch sử; `compare_digest` | Tăng chi phí CPU nhưng không memory-hard như Argon2id/scrypt |
| **SHA-256 trực tiếp** | Có thể tính và so kết quả, nhưng **không nên dùng lưu mật khẩu** | Quá nhanh trước dò đoán ngoại tuyến dù có thêm salt |

Không có cùng một mức work factor áp dụng cho mọi thuật toán. Mỗi cấu hình phải được lựa chọn theo khuyến nghị bảo mật đang được duy trì, **benchmark với phần cứng và tải đồng thời**, rồi lưu tham số để các hash cũ vẫn được xác minh.

## 5. Thực hành Python: verify bằng Argon2id, không bao giờ decrypt

Trong ví dụ dưới đây, `argon2-cffi` là thư viện chuyên dụng. Nó tạo salt ngẫu nhiên khi hash và đọc metadata lịch sử khi verify. Tham số chỉ mang tính minh họa; dịch vụ thật cần benchmark trước khi sử dụng.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB; cần benchmark khi triển khai
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def register_password(new_password: str) -> str:
    # Trước đó phải kiểm tra password policy: độ dài, blocklist,
    # mật khẩu yếu/đã lộ. Không log mật khẩu.
    return hasher.hash(new_password)


def verify_and_propose_upgrade(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        # Không decrypt. Thư viện đọc salt và tham số từ stored_hash.
        hasher.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Chỉ chạy sau khi xác minh thành công.
    if hasher.check_needs_rehash(stored_hash):
        # Tạo hash mới với salt ngẫu nhiên và cost hiện hành.
        return True, hasher.hash(candidate_password)

    return True, None
```

Ví dụ gọi:

```python
stored = register_password("Passphrase-Rieng-Cho-ViDu!")

ok, new_hash = verify_and_propose_upgrade(
    stored, "Passphrase-Rieng-Cho-ViDu!"
)
assert ok

wrong, _ = verify_and_propose_upgrade(stored, "mat-khau-sai")
assert not wrong

stored_again = register_password("Passphrase-Rieng-Cho-ViDu!")
assert stored != stored_again  # Thường khác vì salt ngẫu nhiên.
assert verify_and_propose_upgrade(stored_again, "Passphrase-Rieng-Cho-ViDu!")[0]
```

**Tại sao kết quả hash mới khác hash cũ dù cùng mật khẩu?** Mỗi lần tạo hash có salt ngẫu nhiên riêng. Phép verify **không lấy hai chuỗi hash toàn phần ra so trực tiếp**, mà dùng dữ liệu có trong hash cũ để kiểm tra đúng đầu vào ứng viên.

### Áp dụng kết quả vào hệ thống thực

- Khi hàm trả `(False, None)`: không cấp phiên; hiển thị lỗi đăng nhập chung, ghi sự kiện bảo mật ở mức vừa đủ và áp dụng giới hạn thử.
- Khi trả `(True, None)`: mật khẩu hợp lệ; vẫn cần kiểm tra MFA, trạng thái tài khoản, rủi ro phiên và các chính sách khác.
- Khi trả `(True, new_hash)`: mật khẩu hợp lệ; backend lưu hash mới **bằng cập nhật có điều kiện** (giá trị hash chưa bị thay đổi từ lúc đọc) hoặc transaction phù hợp. Sau đó tiếp tục các bước xác thực bổ sung.
- Nếu hash lưu trữ hỏng hoặc thuật toán không được hỗ trợ, không tự thử hàng loạt cấu hình không rõ nguồn gốc. Xử lý qua kênh hỗ trợ/reset đã xác minh.

Hàm minh họa chưa bao gồm database, kiểm soát đồng thời, rate limit, MFA hoặc quản lý session. Một số lớp ứng dụng cần phân biệt **lỗi hạ tầng** với **mật khẩu sai** để theo dõi nội bộ, đồng thời giữ phản hồi bên ngoài không làm lộ thông tin tài khoản.

## 6. Khi phải tự dẫn xuất để kiểm tra: ví dụ PBKDF2

Một API password hashing chuyên dụng thường tích hợp verify. Trong trường hợp dùng **PBKDF2-HMAC-SHA256**, ứng dụng có thể lưu metadata và tính lại khóa dẫn xuất từ ứng viên để so sánh.

```python
import hashlib
import hmac
import secrets

ITERATIONS = 600_000  # Chỉ minh họa, chọn theo hướng dẫn và benchmark
DERIVED_BYTES = 32


def create_pbkdf2_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=DERIVED_BYTES,
    )
    return {
        "algorithm": "pbkdf2_hmac_sha256",
        "iterations": ITERATIONS,
        "salt": salt.hex(),
        "digest": digest.hex(),
    }


def verify_pbkdf2_record(
    candidate: str, record: dict[str, object]
) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        # Hệ thống thật cần danh sách cấu hình legacy được hỗ trợ
        # và giới hạn tài nguyên rõ ràng, không tin input từ client.
        if not (100_000 <= iterations <= 2_000_000):
            return False

        salt = bytes.fromhex(str(record["salt"]))
        expected = bytes.fromhex(str(record["digest"]))
        if len(salt) != 16 or len(expected) != DERIVED_BYTES:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            candidate.encode("utf-8"),
            salt,
            iterations,
            dklen=DERIVED_BYTES,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

`hmac.compare_digest()` giúp tránh kiểu so byte thủ công rồi dừng ngay ở vị trí khác biệt; nó **không** biến PBKDF2 thành mã hóa hay loại bỏ những kênh rò rỉ thời gian khác của toàn API.

Đây là minh họa tập trung vào **quy trình verify**. Định dạng hex, ngưỡng iterations và cách biểu diễn bản ghi không phải cấu hình hoàn chỉnh cho sản xuất. Nên dùng thư viện/định dạng password hashing đáng tin cậy, kiểm soát metadata chặt chẽ và duy trì khả năng xác minh các cấu hình lịch sử đã phát hành.

## 7. Những cách hiểu sai và lỗi triển khai

| Câu nói hoặc đoạn xử lý | Vì sao sai hoặc thiếu? | Cách tiếp cận đúng |
| --- | --- | --- |
| “Giải mã Argon2id hash ra mật khẩu để so.” | Password hash không có phép giải mã tương ứng | `verify(stored_hash, candidate)` |
| “Băm lại ứng viên bằng salt mới rồi so hai chuỗi hash.” | Salt mới làm chuỗi hash khác ngay cả khi mật khẩu đúng | Verify với salt và tham số **đã lưu** |
| “Hash mật khẩu hai lần thì có thể giải ngược nếu biết thuật toán.” | Không; các phép hash không trở thành mã hóa có thể đảo ngược | Phân biệt khả năng **đoán thử** với **giải mã** |
| “Salt có trong database nên bị lộ salt là mất hết an toàn.” | Salt được thiết kế để có thể công khai | Bảo vệ bằng KDF có cost phù hợp và mật khẩu khó đoán |
| “SHA-256 không giải mã được, vậy đủ an toàn để lưu mật khẩu.” | Một hash nhanh vẫn cho phép thử rất nhiều ứng viên ngoại tuyến | Argon2id/scrypt/bcrypt/PBKDF2 với cấu hình phù hợp |
| “Nếu verify đúng thì cấp session ngay.” | Còn MFA, trạng thái tài khoản, chính sách phiên và kiểm soát rủi ro | Tách xác minh mật khẩu khỏi **hoàn tất xác thực** |
| “Nếu thư viện trả lỗi verify thì reset toàn bộ tài khoản ngay.” | Có thể chỉ là sai mật khẩu hoặc hash lỗi; không nên phá tài khoản vì một lỗi đơn lẻ | Phân loại lỗi nội bộ, thông báo chung và reset qua kênh xác minh khi cần |
| “Khi nâng cost, sửa trực tiếp `t`/`iterations` trong hash cũ.” | Hash mới phải được tính từ mật khẩu đã biết; sửa metadata sẽ làm verify sai | Rehash **sau đăng nhập đúng** hoặc sau reset |
| “MFA và rate limit ngăn người có dump thử mật khẩu ngoại tuyến.” | Kẻ tấn công không cần gọi API để thử bản dump | Dùng KDF mạnh, salt riêng, mật khẩu khó đoán **và** phòng vệ online |

### Không được biến một bước xác minh thành hệ thống khôi phục

Một số sản phẩm cũ gửi email “Mật khẩu hiện tại của bạn là…” hoặc cho quản trị viên xem mật khẩu gốc. Để làm như vậy, sản phẩm thường đã giữ bản mật khẩu có thể đọc lại, tức là **thay đổi hẳn mô hình rủi ro**. Chức năng phù hợp hơn là tạo một phiên **đặt lại mật khẩu** qua token ngẫu nhiên, hạn sử dụng ngắn, dùng một lần và kênh đã xác minh. Không tiết lộ liệu email có tồn tại trong hệ thống chỉ qua phản hồi reset.

## 8. Xử lý tài khoản cũ, đầu vào Unicode và nâng cấp hash

Không phải mọi bản ghi đều dùng thuật toán hoặc cost hiện tại. Một ứng dụng lâu năm có thể có bcrypt cost cũ, PBKDF2-HMAC-SHA256 với iterations thấp, scrypt với tham số trước đây hoặc SHA-256 tự chế. Muốn nâng cấp mà không khóa người dùng:

1. **Nhận diện định dạng đáng tin cậy** từ metadata hoặc tiền tố hash cũ đã được hệ thống phát hành. Không để client quyết định thuật toán.
2. **Xác minh ứng viên bằng chính thuật toán, salt, work factor và quy tắc input lịch sử**. Không áp tiêu chí tạo mật khẩu mới để từ chối mật khẩu cũ trước verify.
3. **Chỉ sau khi verify thành công**, băm lại mật khẩu người dùng vừa nhập bằng thuật toán/cost hiện tại và salt mới.
4. **Cập nhật nguyên tử hoặc có điều kiện** theo giá trị hash cũ, tránh ghi đè một lần đổi mật khẩu đồng thời.
5. Với tài khoản không đăng nhập lâu ngày, áp dụng kế hoạch **đặt lại mật khẩu có xác minh** nếu cần ngừng thuật toán cũ.

```mermaid
flowchart TD
    A["Nhận mật khẩu đăng nhập"] --> B["Đọc loại hash và metadata lịch sử"]
    B --> C{"Thuật toán cũ hay mới?"}
    C -->|Cũ| D["Verify bằng bộ xác minh legacy được kiểm soát"]
    C -->|Mới| E["Verify với thư viện hiện tại"]
    D --> F{"Mật khẩu đúng?"}
    E --> F
    F -->|Không| G["Từ chối chung, ghi sự kiện và giới hạn thử"]
    F -->|Có| H{"Cần nâng cấp hash?"}
    H -->|Có| I["Tạo hash mới bằng mật khẩu vừa xác minh"]
    I --> J["Salt mới, cost/thuật toán hiện hành"]
    J --> K["Lưu bằng cập nhật có điều kiện"]
    H -->|Không| L["Không đổi hash"]
    K --> M["MFA và hoàn tất chính sách đăng nhập"]
    L --> M
```

### Vì sao không thể nâng hash cũ mà không có mật khẩu?

Giả sử cơ sở dữ liệu chỉ giữ `bcrypt_hash` cũ. Để tạo đúng một hash Argon2id của **mật khẩu gốc**, ứng dụng cần chính mật khẩu đó ở đầu vào. Nó **không thể** lấy `bcrypt_hash` rồi “dịch” sang `Argon2id(password)`. Việc tính `Argon2id(bcrypt_hash)` tạo một verifier cho chuỗi bcrypt hash, **khác với** verifier của mật khẩu gốc; nếu hash cũ đã lộ, kẻ tấn công có thể dùng nó như một đầu vào trung gian.

### Các trường hợp tương thích cần chú ý

- **Unicode:** biểu diễn UTF-8, normalization (nếu có), khoảng trắng và ký tự kết hợp phải được xử lý nhất quán. Không tự ý `trim()`, chuyển lowercase hay xóa dấu mật khẩu.
- **bcrypt truyền thống:** nhiều thư viện có giới hạn 72 **byte**, không phải 72 ký tự; có phiên bản âm thầm cắt đầu vào, có phiên bản báo lỗi. Xác minh legacy phải hiểu đúng hành vi lúc hash được tạo.
- **Pepper:** nếu verifier cũ dùng pepper bí mật bên ngoài database, cần xác minh bằng đúng phiên bản khóa; không được fallback bỏ pepper khi kho bí mật lỗi. Xoay vòng cần kế hoạch vì không thể đổi khóa cho hash cũ khi chưa có mật khẩu.
- **Metadata bất thường:** không chấp nhận iterations/cost quá lớn không được hệ thống phát hành, tránh dữ liệu lỗi gây cạn tài nguyên. Không tự thử nhiều biến thể không giới hạn để tìm một phép verify nào đó trả True.

## 9. Thiết kế luồng đăng nhập an toàn

Xác minh mật khẩu đúng là điều kiện **cần**, nhưng chưa phải điều kiện **đủ** để cấp phiên.

### 9.1. Những bước nên có

```text
Nhận request đăng nhập qua TLS
  -> kiểm soát kích thước input và chống lạm dụng
  -> tra cứu tài khoản theo định danh, tránh lộ tồn tại
  -> kiểm tra mật khẩu với verifier/metadata tương ứng
  -> áp dụng giới hạn thử, phân tích tín hiệu rủi ro
  -> nếu hợp lệ: xem xét rehash + trạng thái tài khoản
  -> hoàn tất MFA / các yêu cầu step-up
  -> tạo session an toàn, cookie bảo vệ, kiểm soát timeout
  -> ghi audit event không chứa mật khẩu/hash/pepper
```

### 9.2. Lỗi thông báo và timing

Không trả về thông báo khác nhau kiểu “email không tồn tại” và “sai mật khẩu” nếu chúng giúp kẻ tấn công liệt kê tài khoản. Dùng phản hồi chung như “Thông tin đăng nhập không hợp lệ” nhưng vẫn phân biệt sự cố hệ thống trong log nội bộ.

Khi tài khoản không tồn tại, hệ thống có thể cân nhắc phép xác minh với **dummy hash hợp lệ** để giảm chênh lệch thời gian rõ rệt, nhưng điều này phải được **đo và giới hạn tài nguyên**: không được tạo một đường khiến bot ép máy chủ tiêu tốn KDF không giới hạn. Thời gian đồng đều tuyệt đối giữa mọi tình huống không phải mục tiêu khả thi đơn giản; quan trọng là thiết kế giảm lộ thông tin trên toàn luồng.

API verify cần xử lý an toàn dữ liệu sai cấu trúc và thư viện lỗi; không được phản hồi stack trace, hash đầy đủ, mật khẩu thử hoặc secret trong lỗi HTTP/log.

### 9.3. Rate limit, MFA và phòng chống DoS

Với **tấn công online**, rate limit theo nhiều tín hiệu, giám sát đăng nhập bất thường, cơ chế trì hoãn hoặc bước xác thực tăng cường giúp giảm thử hàng loạt. Với **tấn công offline**, tác dụng trực tiếp đến từ password hashing có chi phí phù hợp, salt riêng và chất lượng mật khẩu.

Argon2id/scrypt có thể tiêu tốn RAM đáng kể cho mỗi lượt verify. Vì vậy cần giới hạn số phép KDF chạy đồng thời, benchmark độ trễ và bộ nhớ ở tải cao điểm; không giảm cost bất thường chỉ vì server đang bận. MFA, đặc biệt phương thức chống phishing khi phù hợp, giúp giảm rủi ro truy cập trái phép ngay cả khi mật khẩu đã bị lộ.

## 10. Checklist kiểm thử và bài tập

### Các ca kiểm thử tối thiểu

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| V-01 | Đăng ký hai lần bằng cùng mật khẩu | Hai hash thường khác nhau do salt riêng; cả hai verify đúng |
| V-02 | Đăng nhập với mật khẩu đúng | Verify thành công, nhưng **chưa tự cấp phiên nếu còn MFA** |
| V-03 | Đăng nhập với mật khẩu sai | Verify thất bại; không cấp phiên, không lộ hash hoặc thông tin tài khoản |
| V-04 | Đổi mật khẩu | Hash mới với salt mới; mật khẩu cũ không còn được chấp nhận sau cập nhật |
| V-05 | Hash có cost cũ | Verify bằng cost cũ; chỉ sau khi đúng mới đề xuất rehash |
| V-06 | Hash sai định dạng/thuật toán lạ | Từ chối an toàn, không thực hiện công việc vô hạn hoặc tiết lộ lỗi nội bộ |
| V-07 | Mật khẩu Unicode, dấu cách | Cách mã hóa nhất quán; không tự trim/cắt gây sai lệch |
| V-08 | bcrypt legacy với đầu vào quá 72 byte | Hành vi tương thích được kiểm chứng; không âm thầm khóa người dùng |
| V-09 | Hai yêu cầu đồng thời đổi/reset và rehash | Không để rehash cũ ghi đè hash mới |
| V-10 | Bot gửi nhiều lần đăng nhập sai | Rate limit/quota KDF có hiệu lực; không gây cạn CPU/RAM |
| V-11 | Người dùng quên mật khẩu | Quy trình reset, không gửi lại hoặc “giải mã” mật khẩu cũ |
| V-12 | Pepper/KMS tạm không khả dụng | Không bỏ qua pepper, không cấp phiên khi xác minh chưa hoàn tất |

### Bài tập tình huống

Một nhóm phát triển đang chuyển từ `SHA256(salt || password)` sang Argon2id. Họ đưa ra ba đề xuất:

**A.** “Vì hash không giải mã được nên dùng SHA-256 có salt như hiện tại là đủ.”

**B.** “Ở đăng nhập, gọi `Argon2id.hash(candidate)` rồi so chuỗi kết quả với `stored_hash`; nếu khác nghĩa là sai.”

**C.** “Với bản ghi cũ, verify bằng thuật toán và salt lịch sử; nếu đúng, tạo hash Argon2id với salt mới, cập nhật có điều kiện và tiếp tục MFA.”

Hãy chỉ ra đề xuất nào phù hợp và giải thích:

1. Vì sao A chưa bảo vệ tốt trước dò đoán ngoại tuyến?
2. Vì sao B sẽ thường thất bại ngay cả khi người dùng nhập đúng mật khẩu?
3. Vì sao C cần giữ bộ xác minh legacy tạm thời, và khi nào có thể ngừng hỗ trợ?
4. Nếu hash cũ đã bị lộ và mật khẩu đã bị kẻ tấn công đoán ra, rehash có làm mật khẩu đó bí mật trở lại không?
5. Vì sao verify đúng mới chỉ là một phần của quy trình hoàn tất xác thực?

**Gợi ý:** phương án **C** là hướng chuyển đổi đúng. SHA-256 với salt vẫn quá nhanh, còn gọi `hash()` thường sinh salt mới nên không thể so thẳng chuỗi với hash đã lưu. Chỉ xác minh đúng mới cho phép tạo hash mới từ mật khẩu thực, còn MFA/rate limit/session bảo vệ các đường tấn công khác. Nếu mật khẩu đã bị lộ, cần đánh giá reset/đổi mật khẩu và ứng phó sự cố; chỉ rehash không thay đổi bí mật đã mất.

### Câu hỏi tự kiểm tra

1. Khi đăng nhập, hệ thống dùng những thông tin nào từ chuỗi Argon2id hash đã lưu?
2. Vì sao “hash không thể giải mã” không có nghĩa “kẻ tấn công không thể đoán mật khẩu”?
3. Vì sao salt ngẫu nhiên khiến hai lần gọi `hash(password)` thường trả chuỗi khác nhau?
4. Argon2id `verify()` khác PBKDF2 tự dẫn xuất và `compare_digest()` ở tầng API như thế nào?
5. Có thể chỉ sửa `iterations` hoặc `m,t,p` trong metadata rồi gọi là nâng cấp hash không?
6. Vì sao không nên biến việc “quên mật khẩu” thành “xem lại mật khẩu cũ”?
7. Khi verify đúng nhưng MFA chưa hoàn tất, ứng dụng có được cấp session đầy đủ ngay không?
8. Rate limit bảo vệ trường hợp nào, và trường hợp nào cần công việc CPU/RAM của password KDF?

**Điểm cần nhớ:** **không giải mã hash để xác minh mật khẩu**. Hệ thống phải dùng mật khẩu ứng viên với **thuật toán, salt và tham số đã lưu**, đối chiếu qua API verify hoặc so verifier an toàn, rồi tiếp tục quy trình xác thực. Bảo vệ tốt trước dò đoán ngoại tuyến cần password hashing chuyên dụng, salt riêng, cost được benchmark, mật khẩu khó đoán và nâng cấp hash có kiểm soát; hệ thống đăng nhập còn cần MFA, rate limit, khôi phục và quản lý session an toàn.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password hashing, salt, work factor, pepper và nâng cấp thuật toán.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác minh thông tin đăng nhập, thông báo lỗi, phòng chống lạm dụng và MFA.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — cơ chế Argon2 và các tham số cấu hình.
- IETF, [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — cấu trúc PBKDF2 và xác minh kết quả dẫn xuất.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu xác thực và lưu trữ mật khẩu.
